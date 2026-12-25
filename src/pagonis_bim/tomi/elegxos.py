"""ΤΟΜ-02.4: έλεγχος πριν από την έκδοση της τομής (ΠΡΟΔΙΑΓΡΑΦΕΣ_ΠΡΟΤΥΠΟΥ_ΑΡ §6 σε κώδικα).

Διαβάζει ΜΟΝΟ τα αρχεία της τομής (`tomi_<όνομα>.dxf` + `.json`) και, για τους ελέγχους 5 και 6, το IFC (μόνο ανάγνωση).
Κάθε σφάλμα είναι ΣΤΟΠ. Η αναφορά δεν έχει ώρα εκτέλεσης: ίδια είσοδος ⇒ ίδια bytes.
"""

from __future__ import annotations

import hashlib
import io
import json
from collections.abc import Callable
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ezdxf
import ezdxf.filemanagement
import ifcopenshell
import numpy as np
from ezdxf.entities import PolylinePath
from ezdxf.lldxf.const import DXFError
from jsonschema import Draft202012Validator

from ..dedomena3d.stathmes import mideniki_stathmi, orofoi_kosmou
from ..plegma import plegmata as plegmata_ifc
from . import geometria as geo
from . import pinakas as pk
from .ekdosi import XARAKTIRISTIKA
from .tomi import LAYER_AGNOSTOU, LAYER_STAXMIS, epikyrosi

EKDOSI_SXHMATOS = 1
SXHMA = "tomi_elegxos.schema.json"
ANOXI_STAXMIS_M = 0.001  # ±1 χιλ. (προδιαγραφή ΤΟΜ-02.4)
ANOXI_EPIPEDOU_M = 1e-6  # κορυφή στο επίπεδο δεν μετρά ως «κόβει»
STYLE_ARXI = "GR-"
EIDI_DXF = frozenset({"LWPOLYLINE", "HATCH", "TEXT", "LINE"})
_KLIMAKA_AKRIVEIAS = 1_000_000  # συντεταγμένες σε μm για τη σύγκριση περιγραμμάτων

ELEGXOI: tuple[tuple[str, str], ...] = (
    ("E01", "ακεραιότητα: σχήμα JSON, sha256 των αρχείων, IFC της πηγής"),
    ("E02", "όλα ByLayer, μόνο γνωστά layers, κανένα A-ANNO-UNKN-*, κανένα άδειο layer"),
    ("E03", "κλειστά HATCH με περίγραμμα ίδιο με την πολυγραμμή"),
    ("E04", "κείμενα μόνο σε στυλ GR-*"),
    ("E05", "στάθμες ίσες με τα Elevation του IFC (±1 χιλ.)"),
    ("E06", "κάθε στοιχείο που κόβει το επίπεδο υπάρχει στην τομή"),
)


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi_anaforas(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def gnosto_layer(layer: str) -> bool:
    """Γνωστό = στον πίνακα χαρακτηριστικών ή `<γνωστό>-PATT`· ποτέ `A-ANNO-UNKN-*`."""
    if layer.startswith(LAYER_AGNOSTOU):
        return False
    return layer in XARAKTIRISTIKA or (layer.endswith("-PATT") and layer[: -len("-PATT")] in XARAKTIRISTIKA)


def _kleidi(koryfes: list[tuple[float, float]]) -> tuple[tuple[int, int], ...]:
    return tuple(sorted((round(x * _KLIMAKA_AKRIVEIAS), round(y * _KLIMAKA_AKRIVEIAS)) for x, y in koryfes))


def _sfalma(keimeno: str, **ekstra: Any) -> dict[str, Any]:
    return {"keimeno": keimeno, **ekstra}


def e01(
    ap: dict[str, Any],
    json_b: bytes,
    dxf_b: bytes,
    svg_b: bytes | None,
    sha_arxeio: str | None,
    ifc_sha: str | None,
) -> list[Any]:
    s = [_sfalma(f"σχήμα αποτελέσματος τομής: {m}") for m in epikyrosi(ap)]
    ex = ap.get("exodos", {})
    if ex.get("dxf", {}).get("sha256") != _sha256(dxf_b):
        s.append(_sfalma("το sha256 του DXF δεν ταιριάζει με το JSON"))
    if svg_b is not None and ex.get("svg", {}).get("sha256") != _sha256(svg_b):
        s.append(_sfalma("το sha256 του SVG δεν ταιριάζει με το JSON"))
    if sha_arxeio is None:
        s.append(_sfalma("λείπει το αρχείο .json.sha256"))
    elif sha_arxeio != _sha256(json_b):
        s.append(_sfalma("το .json.sha256 δεν ταιριάζει με το JSON"))
    if ifc_sha is not None and ifc_sha != ap.get("pigi_ifc", {}).get("sha256"):
        s.append(_sfalma("το IFC που δόθηκε δεν είναι η πηγή της τομής (άλλο sha256)"))
    return s


def e02(doc: Any, msp: Any) -> list[Any]:
    s: list[Any] = []
    if doc.units != 6:
        s.append(_sfalma(f"$INSUNITS = {doc.units}, αναμενόταν 6 (μέτρα)"))
    xrisimopoiithikan: set[str] = set()
    for e in msp:
        layer = e.dxf.layer
        xrisimopoiithikan.add(layer)
        pou = {"eidos": e.dxftype(), "layer": layer}
        if e.dxftype() not in EIDI_DXF:
            s.append(_sfalma("άγνωστο είδος οντότητας", **pou))
        if not gnosto_layer(layer):
            s.append(_sfalma("άγνωστο layer ή A-ANNO-UNKN-*", **pou))
        if (
            e.dxf.get("color", 256) != 256
            or e.dxf.get("lineweight", -1) != -1
            or e.dxf.get("linetype", "BYLAYER") != "BYLAYER"
        ):
            s.append(_sfalma("ιδιότητα που δεν είναι ByLayer (χρώμα / πάχος / τύπος γραμμής)", **pou))
    for lay in doc.layers:
        if lay.dxf.name not in ("0", "Defpoints") and lay.dxf.name not in xrisimopoiithikan:
            s.append(_sfalma("άδειο layer", eidos="LAYER", layer=lay.dxf.name))
    return s


def e03(msp: Any) -> list[Any]:
    """Το HATCH ζει σε δικό του layer (`…-PATT`)· το περίγραμμά του είναι πολυγραμμή σε οποιοδήποτε άλλο layer."""
    perigrammata: set[Any] = {
        _kleidi([(p[0], p[1]) for p in e.get_points("xy")]) for e in msp.query("LWPOLYLINE") if e.closed
    }
    s: list[Any] = []
    for h in msp.query("HATCH"):
        pou = {"eidos": "HATCH", "layer": h.dxf.layer}
        if not h.dxf.solid_fill:
            s.append(_sfalma("το HATCH δεν είναι συμπαγές", **pou))
        if not h.paths:
            s.append(_sfalma("HATCH χωρίς περίγραμμα", **pou))
        for p in h.paths:
            if not isinstance(p, PolylinePath) or not p.is_closed:
                s.append(_sfalma("περίγραμμα HATCH όχι κλειστή πολυγραμμή", **pou))
            elif _kleidi([(v[0], v[1]) for v in p.vertices]) not in perigrammata:
                s.append(_sfalma("το περίγραμμα του HATCH δεν υπάρχει ως κλειστή πολυγραμμή", **pou))
    return s


def e04(msp: Any) -> list[Any]:
    return [
        _sfalma("κείμενο εκτός στυλ GR-*", eidos="TEXT", layer=t.dxf.layer, stil=t.dxf.style)
        for t in msp.query("TEXT MTEXT")
        if not str(t.dxf.style).startswith(STYLE_ARXI)
    ]


def _oria_y(msp: Any, ap: dict[str, Any]) -> tuple[float, float] | None:
    kopsimo = {s["layer"] for s in ap["stoixeia"].values()}
    ys = [p[1] for e in msp.query("LWPOLYLINE") if e.dxf.layer in kopsimo for p in e.get_points("xy")]
    return (min(ys), max(ys)) if ys else None


def e05(ap: dict[str, Any], msp: Any, f: Any) -> list[Any]:
    s: list[Any] = []
    orofoi = orofoi_kosmou(f) or []
    miden = mideniki_stathmi(f)
    for st in ap["staxmes"]:
        if not any(abs(y - st["ypsometro_m"]) <= ANOXI_STAXMIS_M for _o, y in orofoi):
            s.append(
                _sfalma("στάθμη χωρίς όροφο IFC με ίδιο Elevation", onoma=st["onoma"], ypsometro_m=st["ypsometro_m"])
            )
        elif abs((st["ypsometro_m"] - miden) - st["sxetiko_m"]) > ANOXI_STAXMIS_M:
            s.append(_sfalma("η σχετική στάθμη δεν είναι ±0,00 = δάπεδο ισογείου", onoma=st["onoma"]))
    oria = _oria_y(msp, ap)
    if oria is not None:
        gnostes = [st["ypsometro_m"] for st in ap["staxmes"]]
        for o, y in orofoi:
            if oria[0] - ANOXI_STAXMIS_M <= y <= oria[1] + ANOXI_STAXMIS_M and not any(
                abs(y - g) <= ANOXI_STAXMIS_M for g in gnostes
            ):
                s.append(
                    _sfalma(
                        "όροφος που κόβεται από την τομή λείπει από τις στάθμες", onoma=o.Name, ypsometro_m=round(y, 6)
                    )
                )
    sto_dxf = sorted(t.dxf.text for t in msp.query("TEXT") if t.dxf.layer == LAYER_STAXMIS)
    if sto_dxf != sorted(st["keimeno"] for st in ap["staxmes"]):
        s.append(_sfalma("τα κείμενα στάθμης του DXF δεν ταιριάζουν με το JSON"))
    return s


def e06(ap: dict[str, Any], f: Any) -> list[Any]:
    """Στοιχείο «κόβει» αν έχει κορυφές και στις δύο πλευρές του επιπέδου (και μέσα στα όρια, αν υπάρχουν)."""
    p = ap["orismos"]["epipedo"]
    loc = np.array([p["location"][k] for k in "xyz"])
    n = tuple(p["direction"][k] for k in "xyz")
    oria = ap["orismos"].get("oria")
    ra = np.asarray(geo.dexia(n))
    stoixeia = [
        e
        for e in sorted(f.by_type("IfcElement"), key=lambda x: x.GlobalId)
        if not e.is_a("IfcFeatureElement") and e.Representation is not None and pk.taxinomisi(e).paraleipsi is None
    ]
    s: list[Any] = []
    for step_id, (koryfes, _trigona) in plegmata_ifc(f, stoixeia, kai_kena=True).items():
        if not len(koryfes):
            continue
        d = (koryfes - loc) @ np.asarray(n)
        if not (d.max() > ANOXI_EPIPEDOU_M and d.min() < -ANOXI_EPIPEDOU_M):
            continue
        if oria is not None:
            x = (koryfes - loc) @ ra
            if x.max() < oria["min"] or x.min() > oria["max"]:
                continue
        e = f.by_id(step_id)
        if e.GlobalId not in ap["stoixeia"]:
            s.append(_sfalma("στοιχείο που κόβει το επίπεδο λείπει από την τομή", guid=e.GlobalId, klasi=e.is_a()))
    return s


def _apotelesma(kodikos: str, titlos: str, sfalmata: list[Any] | None) -> dict[str, Any]:
    if sfalmata is None:
        return {"kodikos": kodikos, "titlos": titlos, "katastasi": "den-etrexe", "sfalmata": []}
    return {
        "kodikos": kodikos,
        "titlos": titlos,
        "katastasi": "stop" if sfalmata else "ok",
        "sfalmata": sorted(sfalmata, key=lambda t: json.dumps(t, sort_keys=True, ensure_ascii=False)),
    }


def elegxos_tomis(fakelos: Path, basi: str, ifc: Path | None = None) -> dict[str, Any]:
    """Ελέγχει την τομή `<fakelos>/<basi>.{dxf,json}`. FileNotFoundError / ValueError για λάθη εισόδου."""
    fakelos = Path(fakelos)
    arxeio_json, arxeio_dxf = fakelos / f"{basi}.json", fakelos / f"{basi}.dxf"
    for a in (arxeio_json, arxeio_dxf):
        if not a.is_file():
            raise FileNotFoundError(f"λείπει το αρχείο της τομής: {a}")
    try:
        ap = json.loads(arxeio_json.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as ex:
        raise ValueError(f"το JSON της τομής δεν διαβάζεται: {arxeio_json} ({ex})") from ex
    if not isinstance(ap, dict):
        raise ValueError(f"το JSON της τομής πρέπει να είναι αντικείμενο: {arxeio_json}")
    dxf_b = arxeio_dxf.read_bytes()
    try:
        # newline=None: DXF με CRLF (Windows / AutoCAD) αλλιώς διαβάζεται ως άδειο σχέδιο και περνά ψευδώς
        doc = ezdxf.filemanagement.read(io.StringIO(dxf_b.decode("utf-8"), newline=None))
    except (UnicodeDecodeError, DXFError) as ex:
        raise ValueError(f"το DXF δεν διαβάζεται: {arxeio_dxf} ({ex})") from ex
    msp = doc.modelspace()
    svg = fakelos / f"{basi}.svg"
    sha = fakelos / f"{basi}.json.sha256"
    sha_keimeno = sha.read_text(encoding="ascii").split() if sha.is_file() else []
    sha_arxeio = sha_keimeno[0] if sha_keimeno else None
    ifc_sha = _sha256(Path(ifc).read_bytes()) if ifc is not None else None
    f: Any = None
    if ifc is not None:
        if not Path(ifc).is_file():
            raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
        try:
            f = ifcopenshell.open(str(ifc))
        except (RuntimeError, ifcopenshell.Error) as ex:
            raise ValueError(f"το IFC δεν διαβάζεται: {ifc} ({ex})") from ex
    egkyro_json = not epikyrosi(ap)  # οι έλεγχοι E05 / E06 θέλουν έγκυρο JSON
    kryfo = egkyro_json
    e01_s = e01(ap, arxeio_json.read_bytes(), dxf_b, svg.read_bytes() if svg.is_file() else None, sha_arxeio, ifc_sha)
    synartiseis: list[tuple[str, Callable[[], list[Any] | None]]] = [
        ("E01", lambda: e01_s),
        ("E02", lambda: e02(doc, msp)),
        ("E03", lambda: e03(msp)),
        ("E04", lambda: e04(msp)),
        ("E05", lambda: e05(ap, msp, f) if f is not None and kryfo else None),
        ("E06", lambda: e06(ap, f) if f is not None and kryfo else None),
    ]
    elegxoi = [_apotelesma(k, dict(ELEGXOI)[k], run()) for k, run in synartiseis]
    stop = sum(len(e["sfalmata"]) for e in elegxoi)
    den_etrexan = [e["kodikos"] for e in elegxoi if e["katastasi"] == "den-etrexe"]
    apotelesma = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "tomi": {
            "json": {"onoma": arxeio_json.name, "sha256": _sha256(arxeio_json.read_bytes())},
            "dxf": {"onoma": arxeio_dxf.name, "sha256": _sha256(dxf_b)},
        },
        "elegxoi": elegxoi,
        "synolo": {"sfalmata": stop, "den_etrexan": den_etrexan, "egkyro": stop == 0 and not den_etrexan},
    }
    evrimata = epikyrosi_anaforas(apotelesma)
    if evrimata:
        raise ValueError("η αναφορά ελέγχου δεν ταιριάζει στο σχήμα: " + "; ".join(evrimata[:5]))
    return apotelesma
