"""ΣΧΕ-02Β: σύμβολο πόρτας στην κάτοψη ανά κλίμακα (Κ-082, EN ISO 7519 / ISO 128-2), μόνο από το IFC (Κ-099).

Λεπτομέρεια όπως τα Detail Level του Revit:
- 1:20, 1:50 (λεπτομερές): κάσα (IfcDoorLiningProperties), περβάζια (Casing*), φύλλο ορθογώνιο με πάχος PanelDepth.
- 1:100 (μεσαίο): παρειές ανοίγματος, φύλλο ως απλή γραμμή, τόξο.
- 1:200 (απλό): μόνο παρειές ανοίγματος και τόξο.
Το φύλλο σχεδιάζεται ανοιχτό στις 90°· το τόξο είναι πάντα λεπτή γραμμή.

Τοπικό σύστημα της πόρτας όπως το Bonsai / IfcOpenShell (`add_door_representation`): x κατά μήκος του τοίχου
(0 … OverallWidth), y μέσα στο πάχος (0 … LiningDepth), η πόρτα ανοίγει προς +y. Στο *_LEFT ο μεντεσές είναι αριστερά
(κοιτώντας προς +y), στο *_RIGHT δεξιά. Ό,τι λείπει από το IFC γράφεται στις αναφορές· ποτέ εικασία.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from ezdxf import options as ezdxf_options  # type: ignore[attr-defined]  # δημόσιο API
from ezdxf.filemanagement import new as neo_dxf
from jsonschema import Draft202012Validator

from ..tomi.ekdosi import GUID_STATHERO, IOULIANI_SFRAGIDA, NARROW, PACHI_ANA_KLIMAKA, WIDE

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.koufomata.symvola 1.0"
SXHMA = "symvola.schema.json"
LAYER = "A-DOOR"
LAYER_TOXOU = "A-DOOR-SWNG"
GONIA_ANOIGMATOS = 90.0  # μοίρες· το IFC 4.3 δεν ορίζει γωνία ανοίγματος για το σύμβολο
TMIMATA_TOXOU = 24
ANOXI_PACHOUS_M = 0.001  # έλεγχος: πάχος φύλλου στο σχέδιο = PanelDepth ±1 χλστ.
_APAGOREYMENOS_FAKELOS = "public"
# ISO 128-2 (σειρά 0,13 … 1,0 mm)· 1:50 και 1:100 από την ΤΟΜ-02 (ekdosi.PACHI_ANA_KLIMAKA)
PACHI: dict[int, dict[str, int]] = {
    20: {NARROW: 35, WIDE: 70},
    **{k: {NARROW: v[NARROW], WIDE: v[WIDE]} for k, v in PACHI_ANA_KLIMAKA.items()},
    200: {NARROW: 13, WIDE: 25},
}
MONES = ("SINGLE_SWING_LEFT", "SINGLE_SWING_RIGHT")
DIPLIS_FORAS = ("DOUBLE_SWING_LEFT", "DOUBLE_SWING_RIGHT")
DIFYLLES = ("DOUBLE_DOOR_SINGLE_SWING", "DOUBLE_DOOR_DOUBLE_SWING")


def leptomereia(klimaka: int) -> str:
    """leptomeres (≤1:50) · meso (1:100) · aplo (≥1:200)· ValueError για κλίμακα χωρίς πάχη γραμμών."""
    if klimaka not in PACHI:
        raise ValueError(f"κλίμακα 1:{klimaka} χωρίς πάχη γραμμών· επιτρέπονται: " + ", ".join(f"1:{k}" for k in PACHI))
    return "leptomeres" if klimaka <= 50 else ("meso" if klimaka <= 100 else "aplo")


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


def _m(x: float) -> float:
    return round(float(x), 4) + 0.0


def _idiotites(el: Any, klasi: str) -> list[Any]:
    """Τα IfcDoor*Properties του στοιχείου· αλλιώς του τύπου (ποτέ και τα δύο)."""
    apo_stoixeio = [
        r.RelatingPropertyDefinition
        for r in getattr(el, "IsDefinedBy", ()) or ()
        if hasattr(r, "RelatingPropertyDefinition") and r.RelatingPropertyDefinition.is_a(klasi)
    ]
    if apo_stoixeio:
        return apo_stoixeio
    typos = uel.get_type(el)
    return [p for p in (getattr(typos, "HasPropertySets", None) or []) if p is not None and p.is_a(klasi)]


def _orthogonio(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _toxo(cx: float, cy: float, r: float, apo: float, eos: float) -> list[tuple[float, float]]:
    return [
        (
            cx + r * math.cos(math.radians(apo + (eos - apo) * i / TMIMATA_TOXOU)),
            cy + r * math.sin(math.radians(apo + (eos - apo) * i / TMIMATA_TOXOU)),
        )
        for i in range(TMIMATA_TOXOU + 1)
    ]


def _katoptro(simeia: list[tuple[float, float]], x_axonas: float) -> list[tuple[float, float]]:
    return [(2 * x_axonas - x, y) for x, y in simeia]


def _katoptro_y(simeia: list[tuple[float, float]], y_axonas: float) -> list[tuple[float, float]]:
    return [(x, 2 * y_axonas - y) for x, y in simeia]


def _fyllo(
    x_men: float, y0: float, platos: float, pachos: float | None, lept: str, gonia: float
) -> list[tuple[str, bool, list[tuple[float, float]]]]:
    """Φύλλο (μεντεσές αριστερά στο x_men) ανοιχτό κατά «gonia» και τόξο φοράς, σε τοπικές συντεταγμένες."""
    a = math.radians(gonia)
    akri = (x_men + platos * math.cos(a), y0 + platos * math.sin(a))
    out: list[tuple[str, bool, list[tuple[float, float]]]] = [("toxo", False, _toxo(x_men, y0, platos, 0.0, gonia))]
    if lept == "leptomeres" and pachos is not None:
        nx, ny = -math.sin(a) * pachos, math.cos(a) * pachos  # κάθετο στο φύλλο, προς την πλευρά του μεντεσέ
        out.append(("fyllo", True, [(x_men, y0), akri, (akri[0] - nx, akri[1] - ny), (x_men - nx, y0 - ny)]))
    elif lept != "aplo":
        out.append(("fyllo", False, [(x_men, y0), akri]))
    return out


def _symvolo(el: Any, kl_m: float, klimaka: int, anafores: list[str]) -> dict[str, Any] | None:
    gid = str(el.GlobalId)
    lept = leptomereia(klimaka)
    op = getattr(el, "OperationType", None)
    W = getattr(el, "OverallWidth", None)
    if W is None:
        anafores.append(f"SYMVOLO-LEIPEI {gid}: OverallWidth (καμία γεωμετρία συμβόλου)")
        return None
    W = float(W)
    lining = next(iter(_idiotites(el, "IfcDoorLiningProperties")), None)
    panels = _idiotites(el, "IfcDoorPanelProperties")

    def lin(onoma: str) -> float | None:
        v = getattr(lining, onoma, None) if lining is not None else None
        return None if v is None else float(v)

    ld = lin("LiningDepth")
    if ld is None:
        anafores.append(f"SYMVOLO-LEIPEI {gid}: IfcDoorLiningProperties.LiningDepth (βάθος ανοίγματος = 0)")
    ld = ld or 0.0
    lt, off_x = lin("LiningThickness"), lin("LiningToPanelOffsetX")
    off_x = off_x if off_x is not None else (lt or 0.0)
    anoigma = W - 2 * off_x
    grammes: list[tuple[str, bool, list[tuple[float, float]]]] = [
        ("anoigma", False, [(0.0, 0.0), (0.0, ld)]),
        ("anoigma", False, [(W, 0.0), (W, ld)]),
    ]
    if lept == "leptomeres":
        if lt is None:
            anafores.append(f"SYMVOLO-LEIPEI {gid}: IfcDoorLiningProperties.LiningThickness (χωρίς κάσα)")
        else:
            grammes += [("kasa", True, _orthogonio(0.0, 0.0, lt, ld)), ("kasa", True, _orthogonio(W - lt, 0.0, W, ld))]
        ct, cd = lin("CasingThickness"), lin("CasingDepth")
        if ct and cd:
            for y0, y1 in ((-cd, 0.0), (ld, ld + cd)):
                grammes += [("pervazi", True, _orthogonio(-ct + (lt or 0.0), y0, lt or 0.0, y1))]
                grammes += [("pervazi", True, _orthogonio(W - (lt or 0.0), y0, W + ct - (lt or 0.0), y1))]
    pachos = next((float(p.PanelDepth) for p in panels if getattr(p, "PanelDepth", None) is not None), None)
    if pachos is None and lept == "leptomeres":
        anafores.append(f"SYMVOLO-LEIPEI {gid}: IfcDoorPanelProperties.PanelDepth (φύλλο ως απλή γραμμή)")
    logos = next((float(p.PanelWidth) for p in panels if getattr(p, "PanelWidth", None) is not None), None)
    if op in MONES or op in DIPLIS_FORAS:
        fylla = [(0.0 if op.endswith("LEFT") else 1.0, anoigma * (logos or 1.0))]
    elif op in DIFYLLES:
        fylla = [(0.0, anoigma * (logos or 0.5)), (1.0, anoigma * (1 - (logos or 0.5)))]
    else:
        anafores.append(f"SYMVOLO-AGNOSTO {gid}: OperationType {op} (μόνο οι παρειές του ανοίγματος)")
        fylla = []
    for plevra, platos in fylla:
        meri = _fyllo(off_x, ld, platos, pachos, lept, GONIA_ANOIGMATOS)
        if "DOUBLE_SWING" in str(op):
            meri += [(e, k, _katoptro_y(s, ld / 2)) for e, k, s in meri]
        if plevra:
            meri = [(e, k, _katoptro(s, W / 2)) for e, k, s in meri]
        grammes += meri
    if not getattr(el, "ObjectPlacement", None):
        anafores.append(f"SYMVOLO-LEIPEI {gid}: ObjectPlacement (σύμβολο στην αρχή των αξόνων)")
        M = np.eye(4)
    else:
        M = upl.get_local_placement(el.ObjectPlacement)

    def kosmos(p: tuple[float, float]) -> list[float]:
        v = M @ np.array([p[0], p[1], 0.0, 1.0])
        return [_m(v[0] * kl_m), _m(v[1] * kl_m)]

    return {
        "global_id": gid,
        "kodikos": getattr(el, "Tag", None) or getattr(el, "Name", None),
        "operation_type": op,
        "pachos_fyllou_m": None if pachos is None else _m(pachos * kl_m),
        "grammes": [
            {
                "eidos": e,
                "kleisti": k,
                "pachos": PACHI[klimaka][NARROW if e == "toxo" else WIDE],
                "simeia": [kosmos(p) for p in s],
            }
            for e, k, s in grammes
        ],
    }


def pachos_fyllou_sxediou(symvolo: dict[str, Any]) -> float | None:
    """Η μικρή πλευρά του (πρώτου) ορθογωνίου φύλλου, όπως σχεδιάστηκε· None αν το φύλλο είναι απλή γραμμή."""
    for g in symvolo["grammes"]:
        if g["eidos"] == "fyllo" and g["kleisti"]:
            (ax, ay), (bx, by), (cx, cy) = g["simeia"][:3]
            return min(math.hypot(bx - ax, by - ay), math.hypot(cx - bx, cy - by))
    return None


def exagogi(ifc: Path, klimaka: int = 50, anatheorisi: str | None = None) -> Apotelesma:
    """Σύμβολα όλων των IfcDoor στην κλίμακα· έλεγχος πάχους φύλλου = PanelDepth ±1 χλστ. Τίποτα δεν γράφεται εδώ."""
    lept = leptomereia(klimaka)
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    anafores: list[str] = []
    portes = sorted(f.by_type("IfcDoor"), key=lambda e: str(e.GlobalId))
    if not portes:
        anafores.append("SYMVOLO-XORIS: το IFC δεν έχει IfcDoor")
    symvola = [s for s in (_symvolo(e, kl_m, klimaka, anafores) for e in portes) if s is not None]
    for s in symvola:
        sxedio = pachos_fyllou_sxediou(s)
        if sxedio is not None and abs(sxedio - s["pachos_fyllou_m"]) > ANOXI_PACHOUS_M:
            anafores.append(f"SYMVOLO-PACHOS {s['global_id']}: φύλλο {sxedio:.4f} m ≠ PanelDepth")
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "sha256": hashlib.sha256(ifc.read_bytes()).hexdigest(),
            "anatheorisi": anatheorisi,
        },
        "klimaka": klimaka,
        "leptomereia": lept,
        "gonia_anoigmatos": GONIA_ANOIGMATOS,
        "symvola": symvola,
        "anafores": sorted(set(anafores)),
    }
    evrimata = epikyrosi(dedomena)
    if evrimata:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(evrimata[:5]))
    keimeno = json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n"
    return Apotelesma(dedomena=dedomena, periexomeno=keimeno.encode("utf-8"))


def _oria(a: Apotelesma) -> tuple[float, float, float, float]:
    xy = [p for s in a.dedomena["symvola"] for g in s["grammes"] for p in g["simeia"]] or [[0.0, 0.0]]
    return min(p[0] for p in xy), min(p[1] for p in xy), max(p[0] for p in xy), max(p[1] for p in xy)


def svg_bytes(a: Apotelesma) -> bytes:
    """SVG σε χιλιοστά χαρτιού (1 m = 1000/κλίμακα mm), πάχος γραμμής κατά ISO 128-2."""
    k = a.dedomena["klimaka"]
    x0, y0, x1, y1 = _oria(a)
    s = 1000.0 / k
    perithorio = 5.0
    w, h = (x1 - x0) * s + 2 * perithorio, (y1 - y0) * s + 2 * perithorio

    def tr(p: list[float]) -> str:
        return f"{(p[0] - x0) * s + perithorio:.3f},{(y1 - p[1]) * s + perithorio:.3f}"

    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}mm" height="{h:.3f}mm" viewBox="0 0 {w:.3f} {h:.3f}">',
        f"<title>Σύμβολα πορτών 1:{k}</title>",
    ]
    for sym in a.dedomena["symvola"]:
        out.append(f'<g id="{sym["global_id"]}">')
        for g in sym["grammes"]:
            etiketa = "polygon" if g["kleisti"] else "polyline"
            out.append(
                f'<{etiketa} class="{g["eidos"]}" points="{" ".join(tr(p) for p in g["simeia"])}" fill="none" '
                f'stroke="#000000" stroke-width="{g["pachos"] / 100:.2f}"/>'
            )
        out.append("</g>")
    out.append("</svg>")
    return ("\n".join(out) + "\n").encode("utf-8")


def dxf_bytes(a: Apotelesma) -> bytes:
    """DXF R2018 (μέτρα): layer A-DOOR για ανοίγματα / κάσα / φύλλο, A-DOOR-SWNG (λεπτό) για τα τόξα."""
    k = a.dedomena["klimaka"]
    palio = ezdxf_options.write_fixed_meta_data_for_testing
    ezdxf_options.write_fixed_meta_data_for_testing = True
    try:
        doc = neo_dxf("R2018", setup=False)
        doc.units = 6
        for kleidi in ("$TDCREATE", "$TDUCREATE", "$TDUPDATE", "$TDUUPDATE"):
            doc.header[kleidi] = IOULIANI_SFRAGIDA
        doc.header["$FINGERPRINTGUID"] = GUID_STATHERO
        doc.header["$VERSIONGUID"] = GUID_STATHERO
        doc.layers.add(LAYER, color=4, lineweight=PACHI[k][WIDE])
        doc.layers.add(LAYER_TOXOU, color=4, lineweight=PACHI[k][NARROW])
        msp = doc.modelspace()
        for sym in a.dedomena["symvola"]:
            for g in sym["grammes"]:
                layer = LAYER_TOXOU if g["eidos"] == "toxo" else LAYER
                msp.add_lwpolyline([tuple(p) for p in g["simeia"]], close=g["kleisti"], dxfattribs={"layer": layer})
        stream = io.StringIO()
        doc.write(stream)
        return stream.getvalue().encode("utf-8")
    finally:
        ezdxf_options.write_fixed_meta_data_for_testing = palio


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει symvola_1-<κ>.json / .svg / .dxf και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    vasi = f"symvola_1-{a.dedomena['klimaka']}"
    grammena = []
    for onoma, periexomeno in (
        (f"{vasi}.json", a.periexomeno),
        (f"{vasi}.svg", svg_bytes(a)),
        (f"{vasi}.dxf", dxf_bytes(a)),
    ):
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        grammena.append(p)
    athroisma = fakelos / f"{vasi}.json.sha256"
    athroisma.write_bytes(f"{a.sha256}  {vasi}.json\n".encode("ascii"))
    return [*grammena, athroisma]
