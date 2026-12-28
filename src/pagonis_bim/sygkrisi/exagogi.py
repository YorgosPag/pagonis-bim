"""ΕΚΔ-01: σύγκριση δύο IFC κατά GlobalId → sygkrisi.json (νέο / διαγράφηκε / άλλαξε + είδος αλλαγής).

Συγκρίνονται τα IfcElement (εκτός IfcFeatureElement / ανοίγματα) και τα IfcSpace. Η γεωμετρία
υπολογίζεται με όλους τους πυρήνες (το αποτύπωμα ανά στοιχείο, άρα ο ντετερμινισμός, μένει ίδιος).
Η γεωμετρία συγκρίνει τριγωνισμό: επανεξαγωγή που τριγωνίζει αλλιώς το ίδιο σχήμα δείχνει «geometria». Τότε το
`idio_perigramma` λέει ότι οι γωνίες έμειναν στη θέση τους (diafores.py). Απλό κείμενο ανά όροφο: keimeno.py.
Αποτύπωμα ανά στοιχείο (sha256): γεωμετρία (τοπική, μέτρα, στρογγύλευση 1 mm, ανεξάρτητη από σειρά κορυφών),
τοποθέτηση (πίνακας θέσης στον κόσμο), ιδιότητες (Pset/Qto + βασικά γνωρίσματα, ταξινομημένα), υλικά.
Ίδια είσοδος ⇒ ίδια bytes (καμία ώρα εκτέλεσης). Το IFC μένει πάντα μόνο για ανάγνωση.
"""

from __future__ import annotations

import hashlib
import json
import multiprocessing
from collections import Counter
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from jsonschema import Draft202012Validator
from numpy.typing import NDArray

from .diafores import Sxima, allages, idio_perigramma, sxima
from .keimeno import keimeno
from .opes import elegxos

EKDOSI_SXHMATOS = 3
PROSARMOGEAS = "pagonis_bim.sygkrisi 2.0"
ARXEIO = "sygkrisi.json"
ARXEIO_KEIMENOU = "ti_allaxe.txt"
SXHMA = "sygkrisi.schema.json"
_APAGOREYMENOS_FAKELOS = "public"
_EIDI = ("geometria", "idiotites", "topothetisi", "ylika")
_AMESA = ("klasi", "layer", "orofos")  # συγκρίνονται όπως είναι, χωρίς αποτύπωμα
_XORIS = "XORIS-GEOMETRIA"


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


def _json(x: object) -> bytes:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False).encode("utf-8")


def _sha(x: object) -> str:
    return hashlib.sha256(_json(x)).hexdigest()


def _se_bytes(dedomena: object) -> bytes:
    return _json(dedomena) + b"\n"


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _orofos(el: Any) -> str | None:
    o: Any = el
    for _ in range(8):
        if o is None:
            return None
        if o.is_a("IfcBuildingStorey"):
            return str(o.Name) if o.Name else None
        o = uel.get_container(o) or uel.get_aggregate(o)
    return None


def _geometries(f: Any, stoixeia: list[Any], nimata: int | None) -> dict[int, tuple[str, Sxima]]:
    """sha256 της τοπικής γεωμετρίας ανά step id (τρίγωνα, ακέραια χιλιοστά, ταξινομημένα) και οι μετρήσεις της."""
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    ap: dict[int, tuple[str, Sxima]] = {}
    if not lista:
        return ap
    rythmiseis = ifcopenshell.geom.settings()
    rythmiseis.set("use-world-coords", False)
    it = ifcopenshell.geom.iterator(rythmiseis, f, nimata or max(1, multiprocessing.cpu_count()), include=lista)
    if it.initialize():
        while True:
            forma = it.get()
            g = forma.geometry
            v = [round(float(x) * 1000) for x in g.verts]
            korifes = [tuple(v[3 * i : 3 * i + 3]) for i in range(len(v) // 3)]
            tr = sorted(tuple(sorted(korifes[j] for j in g.faces[3 * k : 3 * k + 3])) for k in range(len(g.faces) // 3))
            if tr:
                k = np.array(g.verts, dtype=float).reshape(-1, 3)
                thesi = np.array(forma.transformation.matrix, dtype=float).reshape(4, 4).T
                ap[forma.id] = (_sha(tr), sxima(k, np.array(g.faces, dtype=np.int64).reshape(-1, 3), thesi))
            if not it.next():
                break
    return ap


def _thesi(el: Any, kl_m: float) -> NDArray[np.float64]:
    p = getattr(el, "ObjectPlacement", None)
    m = np.eye(4) if p is None else np.array(upl.get_local_placement(p), dtype=float)
    m[:3, 3] *= kl_m
    return m


def _topothetisi(el: Any, m: NDArray[np.float64]) -> str:
    if getattr(el, "ObjectPlacement", None) is None:
        return _sha(_XORIS)
    return _sha([[round(float(m[r][c]), 6 if c < 3 else 3) + 0.0 for c in range(4)] for r in range(3)])


def _tixaia(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): _tixaia(v) for k, v in x.items() if k != "id"}
    if isinstance(x, (list, tuple)):
        return [_tixaia(v) for v in x]
    if isinstance(x, float):
        return round(x, 6) + 0.0
    if isinstance(x, (str, int, bool)) or x is None:
        return x
    return str(x)


def _idiotites(gnorismata: dict[str, Any], psets: dict[str, Any]) -> str:
    return _sha([gnorismata, psets])


def _gnorismata(el: Any) -> dict[str, Any]:
    k = ("Name", "ObjectType", "PredefinedType", "Tag", "Description")
    return dict(_tixaia({x: getattr(el, x, None) for x in k}))


def _layer(el: Any, layers: dict[int, str]) -> str | None:
    """Τα layers του IFC (IfcPresentationLayerAssignment), της αναπαράστασης ή των σχημάτων της."""
    an = getattr(el, "Representation", None)
    o = {layers[x.id()] for r in (an.Representations if an else ()) for x in (r, *r.Items) if x.id() in layers}
    return " + ".join(sorted(o)) or None


def _goneas(el: Any) -> Any:
    """Το στοιχείο που αποτελείται από αυτό (κούφωμα για το φύλλο του), όχι ο όροφος ή ο χώρος."""
    g = uel.get_aggregate(el) or uel.get_nest(el)
    return g if g is not None and g.is_a("IfcElement") else None


def _ylika(el: Any) -> tuple[str, list[str]]:
    """(αποτύπωμα, ονόματα με το πάχος της κάθε στρώσης)."""
    yl = uel.get_material(el, should_skip_usage=True)
    if yl is None:
        return _sha(None), []
    strosis = [
        [getattr(s.Material, "Name", None), round(float(s.LayerThickness or 0), 6)]
        for ls in ([yl.ForLayerSet] if yl.is_a("IfcMaterialLayerSetUsage") else [yl])
        for s in (getattr(ls, "MaterialLayers", None) or ())
    ]
    onomata = sorted(m.Name or "" for m in uel.get_materials(el))
    return _sha([onomata, strosis]), [f"{n or ''} {p:g}" for n, p in strosis] or onomata


def _stoixeia_sygkrisis(f: Any) -> list[Any]:
    """Στοιχεία και χώροι· τα ανοίγματα (IfcFeatureElement) όχι: η αλλαγή τους φαίνεται στον τοίχο-φορέα."""
    stoixeia = [e for e in f.by_type("IfcElement") if not e.is_a("IfcFeatureElement")]
    xoroi = [e for e in f.by_type("IfcSpace")]
    return [*stoixeia, *xoroi]


def _apotypomata(f: Any, nimata: int | None) -> tuple[dict[str, dict[str, Any]], list[str]]:
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    stoixeia = sorted(
        (e for e in _stoixeia_sygkrisis(f) if getattr(e, "GlobalId", None)), key=lambda e: str(e.GlobalId)
    )
    geo = _geometries(f, stoixeia, nimata)
    layers = {x.id(): str(a.Name) for a in f.by_type("IfcPresentationLayerAssignment") for x in a.AssignedItems}
    anafores: list[str] = []
    ap: dict[str, dict[str, Any]] = {}
    for e in stoixeia:
        gid = str(e.GlobalId)
        if gid in ap:
            anafores.append(f"SYGKRISI-DIPLO-GUID {gid}: χρησιμοποιείται το πρώτο στοιχείο")
            continue
        if e.id() not in geo and getattr(e, "Representation", None) is not None:
            anafores.append(f"SYGKRISI-XORIS-SXHMA {gid}: η γεωμετρία δεν υπολογίστηκε")
        thesi, gonea = _thesi(e, kl_m), _goneas(e)
        gnorismata, psets = _gnorismata(e), _tixaia(uel.get_psets(e))
        ylika_sha, ylika = _ylika(e)
        g = geo.get(e.id())
        ap[gid] = {
            "klasi": e.is_a(),
            "onoma": str(e.Name) if getattr(e, "Name", None) else None,
            "orofos": _orofos(e),
            "layer": _layer(e, layers),
            "goneas": str(gonea.GlobalId) if gonea is not None else None,
            "goneas_onoma": str(gonea.Name) if gonea is not None and gonea.Name else None,
            "thesi": thesi,
            "sxima": g[1] if g else None,
            "ylika": ylika,
            "idiotites": gnorismata | {f"{p}.{k}": v for p, d in psets.items() for k, v in d.items()},
            "hash": {
                "geometria": g[0] if g else _sha(_XORIS),
                "idiotites": _idiotites(gnorismata, psets),
                "topothetisi": _topothetisi(e, thesi),
                "ylika": ylika_sha,
            },
        }
    return ap, anafores


def _orofoi(*arxeia: Any) -> list[str]:
    """Ονόματα ορόφων από κάτω προς τα πάνω· αν μια στάθμη άλλαξε, ισχύει του νέου μοντέλου."""
    z: dict[str, float] = {}
    for f in arxeia:
        kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
        z |= {str(o.Name): float(_thesi(o, kl_m)[2, 3]) for o in f.by_type("IfcBuildingStorey") if o.Name}
    return sorted(z, key=lambda o: (z[o], o))


def _pigi(arxeio: Path, f: Any) -> dict[str, Any]:
    return {
        "arxeio": arxeio.name,
        "bytes": arxeio.stat().st_size,
        "md5": _md(arxeio, "md5"),
        "sha256": _md(arxeio, "sha256"),
        "sxhma": str(f.schema_identifier),
    }


def exagogi(palio: Path, neo: Path, nimata: int | None = None) -> Apotelesma:
    """Συγκρίνει δύο IFC κατά GlobalId. Τίποτα δεν γράφεται εδώ."""
    palio, neo = Path(palio), Path(neo)
    for arx in (palio, neo):
        if not arx.is_file():
            raise FileNotFoundError(f"δεν υπάρχει το IFC: {arx}")
    fp, fn = ifcopenshell.open(str(palio)), ifcopenshell.open(str(neo))
    ap, anafores_p = _apotypomata(fp, nimata)
    an, anafores_n = _apotypomata(fn, nimata)
    stoixeia: list[dict[str, Any]] = []
    adiallaktes = 0
    for gid in sorted(set(ap) | set(an)):
        p, n = ap.get(gid), an.get(gid)
        if p is None or n is None:
            kat = "neo" if p is None else "diagrafike"
            kyrio: dict[str, Any] = n if n is not None else p  # type: ignore[assignment]
            eidi: list[str] = []
            al: list[dict[str, Any]] = []
            idio = None
            opes: list[dict[str, str]] = []
        else:
            eidi = [k for k in _EIDI if p["hash"][k] != n["hash"][k]] + [k for k in _AMESA if p[k] != n[k]]
            if not eidi:
                adiallaktes += 1
                continue
            kat, kyrio = "allaxe", n
            al = allages(p, n, eidi)
            idio = idio_perigramma(p["sxima"], n["sxima"]) if {"geometria", "topothetisi"} & set(eidi) else None
            opes = elegxos(al, p["sxima"], n["sxima"])
        stoixeia.append(
            {
                "global_id": gid,
                "katastasi": kat,
                "klasi": kyrio["klasi"],
                "onoma": kyrio["onoma"],
                "orofos": kyrio["orofos"],
                "goneas": kyrio["goneas"],
                "goneas_onoma": kyrio["goneas_onoma"],
                "eidi_allagis": eidi,
                "allages": al,
                "idio_perigramma": idio,
                "opes": opes,
                "prin": None if p is None else p["hash"],
                "meta": None if n is None else n["hash"],
            }
        )
    ana: Counter[tuple[str, str, str]] = Counter((str(s["orofos"] or ""), s["klasi"], s["katastasi"]) for s in stoixeia)
    orofoi = {(o, k) for (o, k, _) in ana}
    ana_orofo_klasi = [
        {
            "orofos": o or None,
            "klasi": k,
            "neo": ana[(o, k, "neo")],
            "diagrafike": ana[(o, k, "diagrafike")],
            "allaxe": ana[(o, k, "allaxe")],
        }
        for o, k in sorted(orofoi)
    ]
    sy = Counter(s["katastasi"] for s in stoixeia)
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_palio": _pigi(palio, fp),
        "pigi_neo": _pigi(neo, fn),
        "synopsi": {
            "neo": sy["neo"],
            "diagrafike": sy["diagrafike"],
            "allaxe": sy["allaxe"],
            "adiallaktes": adiallaktes,
        },
        "orofoi": _orofoi(fp, fn),
        "ana_orofo_klasi": ana_orofo_klasi,
        "stoixeia": stoixeia,
        "anafores": sorted({*(f"[παλιό] {a}" for a in anafores_p), *(f"[νέο] {a}" for a in anafores_n)}),
    }
    evrimata = epikyrosi(dedomena)
    if evrimata:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(evrimata[:5]))
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena))


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει το JSON, το .sha256 του και το απλό κείμενο. Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(a.periexomeno)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    k = fakelos / ARXEIO_KEIMENOU
    k.write_text(keimeno(a.dedomena), encoding="utf-8", newline="\n")
    return [p, athroisma, k]
