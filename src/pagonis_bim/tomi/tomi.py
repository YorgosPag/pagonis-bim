"""ΤΟΜ-02.1: τομή IFC σε DXF — γεωμετρία από το ifcopenshell.geom (συντεταγμένες κόσμου, αφαίρεση ανοιγμάτων),
τομή τριγώνων με numpy, κλειστά πολύγωνα με shapely, layers Κ-036, γέμισμα από την κατηγορία υλικού, στάθμες ορόφων.

Έξοδος (σχήμα `sxhmata/tomi_apotelesma.schema.json`): tomi_<όνομα>.dxf · .svg · .json · .json.sha256.
Ίδιο IFC + ίδιος ορισμός ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης).
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as ue
import ifcopenshell.util.placement as placement
import ifcopenshell.util.unit as uu
import numpy as np
from jsonschema import Draft202012Validator

from . import geometria as geo
from . import pinakas as pk
from .ekdosi import NARROW, Zichnos, dxf_bytes, pachos, svg_bytes
from .orismos import Orismos, pigi_bytes, se_bytes

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.tomi 1.0"
SXHMA = "tomi_apotelesma.schema.json"
LAYER_STAXMIS = "A-ANNO-ELEV"
LAYER_AGNOSTOU = "A-ANNO-UNKN-"
_APAGOREYMENOS_FAKELOS = "public"


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


class Apotelesma:
    """Τα δεδομένα και τα bytes των τεσσάρων αρχείων, έτοιμα για εγγραφή."""

    def __init__(self, onoma: str, dedomena: dict[str, Any], dxf: bytes, svg: bytes) -> None:
        self.onoma = onoma
        self.dedomena = dedomena
        self.dxf = dxf
        self.svg = svg
        self.json = se_bytes(dedomena)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.json).hexdigest()

    @property
    def basi(self) -> str:
        return f"tomi_{_ekatharisi(self.onoma)}"


def _ekatharisi(onoma: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in onoma) or "tomi"


def _kimeno_staxmis(sxetiko: float) -> str:
    if abs(sxetiko) < 0.005:
        return "±0,00"
    return f"{sxetiko:+.2f}".replace(".", ",")


def _ypsos_orofou(o: Any, monada: float) -> float:
    """Z του ορόφου στον κόσμο: Elevation (ως προς το κτίριο) + κατακόρυφη θέση του IfcBuilding (ObjectPlacement)."""
    gonea = ue.get_aggregate(o)
    while gonea is not None and not gonea.is_a("IfcBuilding"):
        gonea = ue.get_aggregate(gonea)
    z_ktiriou = 0.0
    if gonea is not None and gonea.ObjectPlacement is not None:
        z_ktiriou = float(placement.get_local_placement(gonea.ObjectPlacement)[2][3]) * monada
    return float(o.Elevation) * monada + z_ktiriou


def _orofoi_kosmou(f: Any) -> list[tuple[Any, float]]:
    monada = uu.calculate_unit_scale(f)
    return [(o, _ypsos_orofou(o, monada)) for o in f.by_type("IfcBuildingStorey") if o.Elevation is not None]


def _staxmes(f: Any, ymin: float, ymax: float) -> list[tuple[Any, float]]:
    orofoi = _orofoi_kosmou(f)
    orofoi.sort(key=lambda t: (t[1], t[0].GlobalId))
    return [t for t in orofoi if ymin - 1e-6 <= t[1] <= ymax + 1e-6] if orofoi else []


def _mideniki_stathmi(f: Any) -> float:
    """±0,00 = δάπεδο ισογείου: ο χαμηλότερος όροφος με Elevation ≥ 0 (αλλιώς ο χαμηλότερος)."""
    ypsa = sorted(y for _o, y in _orofoi_kosmou(f))
    if not ypsa:
        return 0.0
    return next((y for y in ypsa if y >= -1e-6), ypsa[0])


def _pigi_ifc(ifc: Path) -> dict[str, Any]:
    return pigi_bytes(ifc.read_bytes(), ifc.name)


def tome(ifc: Path, orismos: Orismos, pigi_orismou: dict[str, Any] | None = None) -> Apotelesma:
    """Κάνει την τομή. FileNotFoundError / ValueError για λάθη εισόδου."""
    pachos(NARROW, orismos.klimaka)  # κλίμακα χωρίς πάχη γραμμών ⇒ ValueError πριν από κάθε δουλειά
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    try:
        f = ifcopenshell.open(str(ifc))
    except (RuntimeError, ifcopenshell.Error) as ex:
        raise ValueError(f"το IFC δεν διαβάζεται: {ifc} ({ex})") from ex

    n = orismos.direction
    loc = orismos.location
    plithos_montelou: Counter[str] = Counter()
    paraleipseis: dict[str, dict[str, Any]] = {}
    agnosta_montelo: Counter[str] = Counter()
    stoixeia_proc: list[Any] = []
    taxinomiseis: dict[int, pk.Katigoria] = {}
    stoixeia_ifc: list[Any] = sorted(
        (x for x in f.by_type("IfcElement") if not x.is_a("IfcFeatureElement")),
        key=lambda x: x.GlobalId,
    )
    for e in stoixeia_ifc:
        k = pk.taxinomisi(e)
        taxinomiseis[e.id()] = k
        if k.paraleipsi is not None:
            d = paraleipseis.setdefault(e.is_a(), {"plithos": 0, "aitia": k.paraleipsi})
            d["plithos"] += 1
        elif k.agnosto is not None:
            agnosta_montelo[k.agnosto] += 1
        plithos_montelou[e.is_a()] += 1
        if k.paraleipsi is None and e.Representation is not None:
            stoixeia_proc.append(e)

    rows: dict[str, tuple[Any, Any, np.ndarray[Any, Any]]] = {}
    epestrafisan: set[str] = set()
    if stoixeia_proc:
        ry = ifcopenshell.geom.settings()
        ry.set("use-world-coords", True)
        it = ifcopenshell.geom.iterator(ry, f, max(1, os.cpu_count() or 1), include=stoixeia_proc)
        if it.initialize():
            while True:
                s = it.get()
                el: Any = f.by_id(s.id)
                epestrafisan.add(el.GlobalId)
                koryfes = np.asarray(s.geometry.verts, dtype=np.float64).reshape(-1, 3)
                trigona = np.asarray(s.geometry.faces, dtype=np.int64).reshape(-1, 3)
                if len(koryfes) and len(trigona):
                    tm = geo.tmimata_tomis(koryfes, trigona, loc, n)
                    g = geo.polygona_apo_tmimata(tm)
                    if g is not None:
                        g2 = geo.kopi_oriou(g, orismos.oria)
                        if g2 is not None:
                            rows[el.GlobalId] = (el, g2, koryfes)
                if not it.next():
                    break

    xoris_geometria = len({s.GlobalId for s in stoixeia_proc} - epestrafisan)
    z = Zichnos(klimaka=orismos.klimaka)
    stoixeia: dict[str, dict[str, Any]] = {}
    elleipei_isexternal = 0
    agnosta_tememena: Counter[str] = Counter()
    xoris_ylika: Counter[str] = Counter()
    for guid in sorted(rows):
        e, g, koryfes = rows[guid]
        k = taxinomiseis[e.id()]
        layer = k.layer
        if k.agnosto is not None:
            layer = LAYER_AGNOSTOU + k.agnosto
            agnosta_tememena[k.agnosto] += 1
        elif layer == pk.TOIXOS:
            layer, elleipei = pk.ekfrasi_toixou(e, geo.pachos_kataskevis(koryfes))
            elleipei_isexternal += int(elleipei)
        elif layer == pk.MONOSI:
            if pk.einai_monosi(e):
                layer = "A-WALL-INSL"
            else:
                layer = LAYER_AGNOSTOU + e.is_a()
                agnosta_tememena[e.is_a()] += 1
                agnosta_montelo[e.is_a()] += 0
        assert layer is not None
        eidos = pk.GEMISMA_XORIS
        if k.agnosto is None and pk.thelei_gemisma(layer):
            eidos = pk.gemisma(e)
            if eidos == pk.GEMISMA_AGNOSTO:
                xoris_ylika[e.is_a()] += 1
        emvado = 0.0
        for p in geo.polygona(g):
            z.grammes.append((layer, guid, p))
            emvado += p.area
            lg = pk.layer_gemismatos(layer, eidos)
            if lg is not None:
                z.gemismata.append((lg, guid, p, eidos))
        stoixeia[guid] = {
            "klasi": e.is_a(),
            "onoma": e.Name,
            "layer": layer,
            "gemisma": eidos,
            "emvado_tomis_m2": round(emvado, 6),
        }

    staxmes_dedomena: list[dict[str, Any]] = []
    if z.grammes:
        bs = [p.bounds for _, _, p in z.grammes]
        ymin, ymax = min(b[1] for b in bs), max(b[3] for b in bs)
        xmin = min(b[0] for b in bs)
        miden = _mideniki_stathmi(f)
        for o, y in _staxmes(f, ymin, ymax):
            keimeno = _kimeno_staxmis(y - miden)
            z.sumvola.append((LAYER_STAXMIS, xmin - 1.0, y))
            z.keimena.append((LAYER_STAXMIS, xmin - 0.8, y + 0.05, keimeno))
            staxmes_dedomena.append(
                {"onoma": o.Name, "ypsometro_m": round(y, 6), "sxetiko_m": round(y - miden, 6), "keimeno": keimeno}
            )

    anafores: list[dict[str, Any]] = []
    if elleipei_isexternal:
        anafores.append(
            {
                "kodikos": "ELLEIPEI-ISEXTERNAL",
                "plithos": elleipei_isexternal,
                "keimeno": "Τοίχοι χωρίς Pset_WallCommon.IsExternal: το layer βγήκε από το πάχος "
                "(≤ 0,15 μ. = A-WALL-INTR, "
                "αλλιώς A-WALL-PRTY)· ο εξωτερικός τοίχος δεν αναγνωρίζεται χωρίς IsExternal.",
            }
        )
    if xoris_ylika:
        anafores.append(
            {
                "kodikos": "AGNOSTO-YLIKO",
                "plithos": sum(xoris_ylika.values()),
                "keimeno": "Στοιχεία που θέλουν γέμισμα αλλά το υλικό τους (Category) λείπει ή δεν είναι στον πίνακα: "
                + ", ".join(f"{k} ×{v}" for k, v in sorted(xoris_ylika.items())),
            }
        )
    if xoris_geometria:
        anafores.append(
            {
                "kodikos": "XORIS-GEOMETRIA",
                "plithos": xoris_geometria,
                "keimeno": (
                    "Στοιχεία με αναπαράσταση από την οποία το ifcopenshell δεν έδωσε γεωμετρία (δεν σχεδιάζονται)."
                ),
            }
        )
    anafores.append(
        {
            "kodikos": "A-FLOR-BALC",
            "plithos": 0,
            "keimeno": "Το A-FLOR-BALC δεν έχει πηγή στο IFC 4.3: δεν δημιουργείται (δεν υπάρχει αντίστοιχη κλάση).",
        }
    )

    layers: dict[str, dict[str, int]] = {}
    for layer, _g, _p in z.grammes:
        layers.setdefault(layer, {"grammes": 0, "gemismata": 0, "keimena": 0})["grammes"] += 1
    for layer, _g, _p, _e in z.gemismata:
        layers.setdefault(layer, {"grammes": 0, "gemismata": 0, "keimena": 0})["gemismata"] += 1
    for layer, _x, _y, _t in z.keimena:
        layers.setdefault(layer, {"grammes": 0, "gemismata": 0, "keimena": 0})["keimena"] += 1
    agnosta = {
        k: {"sto_montelo": agnosta_montelo[k], "tememena": agnosta_tememena.get(k, 0)} for k in sorted(agnosta_montelo)
    }

    dxf = dxf_bytes(z)
    svg = svg_bytes(z, f"Τομή {orismos.onoma}")
    basi = f"tomi_{_ekatharisi(orismos.onoma)}"
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": _pigi_ifc(ifc),
        "pigi_orismou": pigi_orismou or pigi_bytes(orismos.bytes(), None),
        "orismos": orismos.se_dict(),
        "exodos": {
            "dxf": {"onoma": basi + ".dxf", "bytes": len(dxf), "sha256": hashlib.sha256(dxf).hexdigest()},
            "svg": {"onoma": basi + ".svg", "bytes": len(svg), "sha256": hashlib.sha256(svg).hexdigest()},
        },
        "layers": {k: layers[k] for k in sorted(layers)},
        "stoixeia": stoixeia,
        "staxmes": staxmes_dedomena,
        "agnosta": agnosta,
        "paraleipseis": {k: paraleipseis[k] for k in sorted(paraleipseis)},
        "anafores": anafores,
    }
    evrimata = epikyrosi(dedomena)
    if evrimata:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(evrimata[:5]))
    return Apotelesma(orismos.onoma, dedomena, dxf, svg)


def grapse(ap: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει DXF, SVG, JSON και .sha256 (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    arxeio_json = fakelos / f"{ap.basi}.json"
    grammena = [fakelos / f"{ap.basi}.dxf", fakelos / f"{ap.basi}.svg", arxeio_json]
    grammena[0].write_bytes(ap.dxf)
    grammena[1].write_bytes(ap.svg)
    arxeio_json.write_bytes(ap.json)
    sha = fakelos / f"{ap.basi}.json.sha256"
    sha.write_bytes(f"{ap.sha256}  {arxeio_json.name}\n".encode("ascii"))
    return [*grammena, sha]
