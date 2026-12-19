"""ΕΚΔ-01: σύγκριση δύο IFC κατά GlobalId → sygkrisi.json (νέο / διαγράφηκε / άλλαξε + είδος αλλαγής).

Συγκρίνονται τα IfcElement (εκτός IfcFeatureElement / ανοίγματα) και τα IfcSpace. Η γεωμετρία
υπολογίζεται με όλους τους πυρήνες (το αποτύπωμα ανά στοιχείο, άρα ο ντετερμινισμός, μένει ίδιος).
Γνωστός περιορισμός: η γεωμετρία συγκρίνει τριγωνισμό· επανεξαγωγή που τριγωνίζει αλλιώς το ίδιο σχήμα
(άλλη διαγώνιος σε τετράπλευρο) δείχνει «geometria» χωρίς πραγματική αλλαγή.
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
from jsonschema import Draft202012Validator

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.sygkrisi 1.0"
ARXEIO = "sygkrisi.json"
SXHMA = "sygkrisi.schema.json"
_APAGOREYMENOS_FAKELOS = "public"
_EIDI = ("geometria", "idiotites", "topothetisi", "ylika")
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


def _geometries(f: Any, stoixeia: list[Any]) -> dict[int, str]:
    """sha256 της τοπικής γεωμετρίας ανά step id (τρίγωνα, ακέραια χιλιοστά, ταξινομημένα)."""
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    ap: dict[int, str] = {}
    if not lista:
        return ap
    rythmiseis = ifcopenshell.geom.settings()
    rythmiseis.set("use-world-coords", False)
    it = ifcopenshell.geom.iterator(rythmiseis, f, max(1, multiprocessing.cpu_count()), include=lista)
    if it.initialize():
        while True:
            forma = it.get()
            g = forma.geometry
            v = [round(float(x) * 1000) for x in g.verts]
            korifes = [tuple(v[3 * i : 3 * i + 3]) for i in range(len(v) // 3)]
            tr = sorted(tuple(sorted(korifes[j] for j in g.faces[3 * k : 3 * k + 3])) for k in range(len(g.faces) // 3))
            ap[forma.id] = _sha(tr)
            if not it.next():
                break
    return ap


def _topothetisi(el: Any, kl_m: float) -> str:
    p = getattr(el, "ObjectPlacement", None)
    if p is None:
        return _sha(_XORIS)
    m = upl.get_local_placement(p)
    return _sha(
        [
            [round(float(m[r][c]) * (kl_m if c == 3 else 1.0), 6 if c < 3 else 3) + 0.0 for c in range(4)]
            for r in range(3)
        ]
    )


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


def _idiotites(el: Any) -> str:
    gnorismata = {k: getattr(el, k, None) for k in ("Name", "ObjectType", "PredefinedType", "Tag", "Description")}
    return _sha([_tixaia(gnorismata), _tixaia(uel.get_psets(el))])


def _ylika(el: Any) -> str:
    yl = uel.get_material(el, should_skip_usage=True)
    if yl is None:
        return _sha(None)
    strosis = [
        [getattr(s.Material, "Name", None), round(float(s.LayerThickness or 0), 6)]
        for ls in ([yl.ForLayerSet] if yl.is_a("IfcMaterialLayerSetUsage") else [yl])
        for s in (getattr(ls, "MaterialLayers", None) or ())
    ]
    return _sha([sorted(m.Name or "" for m in uel.get_materials(el)), strosis])


def _stoixeia_sygkrisis(f: Any) -> list[Any]:
    """Στοιχεία και χώροι· τα ανοίγματα (IfcFeatureElement) όχι: η αλλαγή τους φαίνεται στον τοίχο-φορέα."""
    stoixeia = [e for e in f.by_type("IfcElement") if not e.is_a("IfcFeatureElement")]
    xoroi = [e for e in f.by_type("IfcSpace")]
    return [*stoixeia, *xoroi]


def _apotypomata(f: Any) -> tuple[dict[str, dict[str, Any]], list[str]]:
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    stoixeia = sorted(
        (e for e in _stoixeia_sygkrisis(f) if getattr(e, "GlobalId", None)), key=lambda e: str(e.GlobalId)
    )
    geo = _geometries(f, stoixeia)
    anafores: list[str] = []
    ap: dict[str, dict[str, Any]] = {}
    for e in stoixeia:
        gid = str(e.GlobalId)
        if gid in ap:
            anafores.append(f"SYGKRISI-DIPLO-GUID {gid}: χρησιμοποιείται το πρώτο στοιχείο")
            continue
        if e.id() not in geo and getattr(e, "Representation", None) is not None:
            anafores.append(f"SYGKRISI-XORIS-SXHMA {gid}: η γεωμετρία δεν υπολογίστηκε")
        ap[gid] = {
            "klasi": e.is_a(),
            "onoma": str(e.Name) if getattr(e, "Name", None) else None,
            "orofos": _orofos(e),
            "hash": {
                "geometria": geo.get(e.id(), _sha(_XORIS)),
                "idiotites": _idiotites(e),
                "topothetisi": _topothetisi(e, kl_m),
                "ylika": _ylika(e),
            },
        }
    return ap, anafores


def _pigi(arxeio: Path, f: Any) -> dict[str, Any]:
    return {
        "arxeio": arxeio.name,
        "bytes": arxeio.stat().st_size,
        "md5": _md(arxeio, "md5"),
        "sha256": _md(arxeio, "sha256"),
        "sxhma": str(f.schema_identifier),
    }


def exagogi(palio: Path, neo: Path) -> Apotelesma:
    """Συγκρίνει δύο IFC κατά GlobalId. Τίποτα δεν γράφεται εδώ."""
    palio, neo = Path(palio), Path(neo)
    for arx in (palio, neo):
        if not arx.is_file():
            raise FileNotFoundError(f"δεν υπάρχει το IFC: {arx}")
    fp, fn = ifcopenshell.open(str(palio)), ifcopenshell.open(str(neo))
    ap, anafores_p = _apotypomata(fp)
    an, anafores_n = _apotypomata(fn)
    stoixeia: list[dict[str, Any]] = []
    adiallaktes = 0
    for gid in sorted(set(ap) | set(an)):
        p, n = ap.get(gid), an.get(gid)
        if p is None or n is None:
            kat = "neo" if p is None else "diagrafike"
            kyrio: dict[str, Any] = n if n is not None else p  # type: ignore[assignment]
            eidi: list[str] = []
        else:
            eidi = [k for k in _EIDI if p["hash"][k] != n["hash"][k]]
            if not eidi:
                adiallaktes += 1
                continue
            kat, kyrio = "allaxe", n
        stoixeia.append(
            {
                "global_id": gid,
                "katastasi": kat,
                "klasi": kyrio["klasi"],
                "onoma": kyrio["onoma"],
                "orofos": kyrio["orofos"],
                "eidi_allagis": eidi,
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
        "ana_orofo_klasi": ana_orofo_klasi,
        "stoixeia": stoixeia,
        "anafores": sorted({*(f"[παλιό] {a}" for a in anafores_p), *(f"[νέο] {a}" for a in anafores_n)}),
    }
    evrimata = epikyrosi(dedomena)
    if evrimata:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(evrimata[:5]))
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena))


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει το JSON και το .sha256 του (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(a.periexomeno)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [p, athroisma]
