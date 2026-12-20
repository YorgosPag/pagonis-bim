"""ΦΩΤ-02 φάση 1: πίνακας φωτιστικών από ``IfcLightFixture`` / ``IfcLightFixtureType`` (JSON + CSV + Markdown).

Μία γραμμή ανά φωτιστικό και μία σύνοψη ανά όροφο και τύπο (πλήθος, συνολική ισχύς). Πηγές τιμών (IFC 4.3):

* ισχύς: ``Pset_LightFixtureTypeCommon.TotalWattage`` (W)· πλήθος λαμπτήρων: ``NumberOfSources``·
* IP / IK: ``Pset_ElectricalDeviceCommon.IP_Code`` / ``IK_Code``·
* φωτεινή ροή (lm) και θερμοκρασία χρώματος (K): ``IfcLightSourceGoniometric`` στη γεωμετρία του στοιχείου ή του
  τύπου (``LuminousFlux``, ``ColourTemperature``), όπως τη γράφουν DIALux / Relux / Revit.

Οι ιδιότητες του στοιχείου υπερισχύουν του τύπου. Ό,τι λείπει μένει κενό και γράφεται στις αναφορές (``FOT-LEIPEI``),
και το IDS του έργου (D08) το δείχνει· ποτέ εικασία ή χειροποίητο αρχείο (Κ-099). Ίδιο IFC ⇒ ίδια bytes.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uunit
import numpy as np
from jsonschema import Draft202012Validator

from ..dedomena3d.stathmes import orofos_tou

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.fotistika 1.0"
ARXEIO = "fotistika.json"
SXHMA = "fotistika.schema.json"
_APAGOREYMENOS_FAKELOS = "public"
STILES: tuple[str, ...] = (
    "kodikos",
    "typos",
    "orofos",
    "xoros",
    "isxys_w",
    "lamptires",
    "roi_lm",
    "thermokrasia_k",
    "ip",
    "ik",
    "global_id",
)
_YPOXREOTIKA = ("isxys_w", "roi_lm", "ip")  # ΦΩΤ-02: ισχύς, ροή, IP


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


def _hash(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _arithmos(x: Any) -> float | None:
    return None if x is None or isinstance(x, bool) else round(float(x), 3) + 0.0


def _keimeno(x: Any) -> str | None:
    return None if x is None or x == "" else str(x)


def phges_fotos(el: Any) -> list[Any]:
    """Τα ``IfcLightSourceGoniometric`` της γεωμετρίας του στοιχείου, αλλιώς του τύπου (RepresentationMaps)."""
    reps: list[Any] = []
    if el.Representation is not None:
        reps.extend(el.Representation.Representations)
    pigies = [i for r in reps for i in r.Items if i.is_a("IfcLightSourceGoniometric")]
    if pigies:
        return pigies
    typos = uel.get_type(el)
    for rm in getattr(typos, "RepresentationMaps", None) or []:
        pigies.extend(i for i in rm.MappedRepresentation.Items if i.is_a("IfcLightSourceGoniometric"))
    return pigies


def phges_me_metasximatismo(el: Any, anafores: list[str] | None = None) -> list[tuple[Any, Any]]:
    """Όπως ``phges_fotos``, αλλά κάθε πηγή με τον πίνακα 4×4 από τον χώρο της αναπαράστασης προς το στοιχείο.

    Πηγή στο ίδιο το στοιχείο: μοναδιαίος. Πηγή στον τύπο (RepresentationMaps): ``MappingTarget`` του
    ``IfcMappedItem`` του στοιχείου × αντίστροφο ``MappingOrigin`` (η αρχή της αναπαράστασης πάει στον στόχο),
    μία φορά **ανά** ``IfcMappedItem`` που δείχνει στο ίδιο map. ``MappingTarget`` που δεν είναι
    ``IfcCartesianTransformationOperator3D`` ⇒ αναφορά ``FOT-MAPPING-2D`` στο ``anafores`` και η πηγή του
    ``IfcMappedItem`` δεν μετρά (ποτέ εικασία θέσης).
    """
    ap: list[tuple[Any, Any]] = []
    reps: list[Any] = [] if el.Representation is None else list(el.Representation.Representations)
    ap.extend((i, np.eye(4)) for r in reps for i in r.Items if i.is_a("IfcLightSourceGoniometric"))
    if ap:
        return ap
    mapped = [i for r in reps for i in r.Items if i.is_a("IfcMappedItem")]
    typos = uel.get_type(el)
    for rm in getattr(typos, "RepresentationMaps", None) or []:
        pigies = [i for i in rm.MappedRepresentation.Items if i.is_a("IfcLightSourceGoniometric")]
        if not pigies:
            continue
        m_origin = np.linalg.inv(np.array(upl.get_axis2placement(rm.MappingOrigin), dtype=float))
        dika_tou = [mi for mi in mapped if mi.MappingSource == rm]
        if not dika_tou:  # ο τύπος χωρίς IfcMappedItem στο στοιχείο: μόνο το MappingOrigin
            ap.extend((i, m_origin) for i in pigies)
            continue
        for mi in dika_tou:
            stoxos = mi.MappingTarget
            if not stoxos.is_a("IfcCartesianTransformationOperator3D"):
                if anafores is not None:
                    anafores.append(
                        f"FOT-MAPPING-2D {el.GlobalId}: MappingTarget {stoxos.is_a()} του IfcMappedItem "
                        f"#{mi.id()} (όχι 3D), η πηγή του δεν υπολογίστηκε"
                    )
                continue
            m = np.array(upl.get_cartesiantransformationoperator3d(stoxos), dtype=float) @ m_origin
            ap.extend((i, m) for i in pigies)
    return ap


def _xoros(el: Any) -> str | None:
    """Χώρος: χωρική ένταξη ή αναφορά σε IfcSpace (π.χ. εξώστης)."""
    for rel in [*(getattr(el, "ContainedInStructure", ()) or ()), *(getattr(el, "ReferencedInStructures", ()) or ())]:
        s = rel.RelatingStructure
        if s.is_a("IfcSpace"):
            return str(s.LongName or s.Name or s.GlobalId)
    return None


def _grammi(el: Any, anafores: list[str], klimaka_isxyos: float = 1.0) -> dict[str, Any]:
    psets = uel.get_psets(el)  # του τύπου + του στοιχείου (το στοιχείο υπερισχύει)
    fot = psets.get("Pset_LightFixtureTypeCommon", {})
    hl = psets.get("Pset_ElectricalDeviceCommon", {})
    pigies = phges_fotos(el)
    roi = [float(p.LuminousFlux) for p in pigies if getattr(p, "LuminousFlux", None) is not None]
    temp = sorted({float(p.ColourTemperature) for p in pigies if getattr(p, "ColourTemperature", None) is not None})
    typos = uel.get_type(el)
    orofos = orofos_tou(el)
    g: dict[str, Any] = {
        "global_id": el.GlobalId,
        "kodikos": _keimeno(getattr(el, "Tag", None)) or _keimeno(el.Name),
        "typos": None if typos is None else _keimeno(typos.Name) or typos.GlobalId,
        "orofos": None if orofos is None else _keimeno(orofos.Name) or orofos.GlobalId,
        "xoros": _xoros(el),
        "isxys_w": _arithmos(None if fot.get("TotalWattage") is None else float(fot["TotalWattage"]) * klimaka_isxyos),
        "lamptires": None if fot.get("NumberOfSources") is None else int(fot["NumberOfSources"]),
        "roi_lm": _arithmos(sum(roi)) if roi else None,
        "thermokrasia_k": _arithmos(temp[0]) if len(temp) == 1 else None,
        "ip": _keimeno(hl.get("IP_Code")),
        "ik": _keimeno(hl.get("IK_Code")),
    }
    if len(temp) > 1:
        anafores.append(f"FOT-THERMOKRASIA {el.GlobalId}: διαφορετικές θερμοκρασίες χρώματος {temp}")
    kena = [k for k in _YPOXREOTIKA if g[k] is None]
    if kena:
        anafores.append(f"FOT-LEIPEI {el.GlobalId}: κενά πεδία {', '.join(kena)}")
    return g


def _synopsi(lista: list[dict[str, Any]]) -> list[dict[str, Any]]:
    omades: dict[tuple[str, str], dict[str, Any]] = {}
    for g in lista:
        k = (str(g["orofos"] or "—"), str(g["typos"] or "—"))
        o = omades.setdefault(k, {"orofos": k[0], "typos": k[1], "plithos": 0, "isxys_w": None, "xoris_isxy": 0})
        o["plithos"] += 1
        if g["isxys_w"] is None:
            o["xoris_isxy"] += 1
        else:
            o["isxys_w"] = round((o["isxys_w"] or 0.0) + g["isxys_w"], 3) + 0.0
    return [omades[k] for k in sorted(omades)]


def exagogi(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει τον πίνακα. Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    anafores: list[str] = []
    stoixeia: list[Any] = sorted(f.by_type("IfcLightFixture"), key=lambda e: str(e.GlobalId))
    if not stoixeia:
        anafores.append("FOT-XORIS: το IFC δεν έχει IfcLightFixture")
    # TotalWattage είναι IfcPowerMeasure στη μονάδα ισχύος του έργου (π.χ. kW)· οι αναφορές είναι σε W
    klimaka = float(uunit.calculate_unit_scale(f, "POWERUNIT"))
    lista = [_grammi(e, anafores, klimaka) for e in stoixeia]
    lista.sort(key=lambda g: (str(g["orofos"]), str(g["typos"]), str(g["kodikos"]), g["global_id"]))
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "md5": _hash(ifc, "md5"),
            "sha256": _hash(ifc, "sha256"),
            "sxhma": str(f.schema_identifier),
            "anatheorisi": anatheorisi,
        },
        "stiles": list(STILES),
        "fotistika": lista,
        "synopsi": _synopsi(lista),
        "anafores": sorted(set(anafores)),
    }
    lathi = epikyrosi(dedomena)
    if lathi:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:5]))
    periexomeno = (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode(
        "utf-8"
    )
    return Apotelesma(dedomena=dedomena, periexomeno=periexomeno)


def _keli(x: Any) -> str:
    if x is None:
        return ""
    if isinstance(x, float):
        return f"{x:.3f}".rstrip("0").rstrip(".")
    return str(x)


def _asfalis(keli: str) -> str:
    """OWASP CSV Injection: κελί που αρχίζει με = + - @ tab ή CR παίρνει μπροστά «'»."""
    return "'" + keli if keli[:1] in ("=", "+", "-", "@", "\t", "\r") else keli


def csv_bytes(a: Apotelesma) -> bytes:
    """CSV UTF-8 με BOM (για το Excel), κενό κελί = λείπει από το IFC."""
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(STILES)
    for g in a.dedomena["fotistika"]:
        w.writerow([_asfalis(_keli(g[k])) if isinstance(g[k], str) else _keli(g[k]) for k in STILES])
    return b"\xef\xbb\xbf" + s.getvalue().encode("utf-8")


def _md_keli(x: Any) -> str:
    return (_keli(x) or "—").replace("|", "\\|").replace("\n", " ")


def md_bytes(a: Apotelesma) -> bytes:
    """Σύνοψη ανά όροφο και τύπο + πλήρης πίνακας, για το PR και την εκτύπωση (PDF από τη σελίδα)."""
    d = a.dedomena
    out = [
        "# Πίνακας φωτιστικών από το IFC (ΦΩΤ-02)",
        "",
        f"Πηγή: `{d['pigi_ifc']['arxeio']}` · sha256 `{d['pigi_ifc']['sha256']}`"
        + (f" · αναθεώρηση {d['pigi_ifc']['anatheorisi']}" if d["pigi_ifc"]["anatheorisi"] else ""),
        "",
        "## Ανά όροφο και τύπο",
        "",
        "| Όροφος | Τύπος | Πλήθος | Ισχύς (W) | Χωρίς ισχύ |",
        "|---|---|---|---|---|",
    ]
    for o in d["synopsi"]:
        out.append(
            f"| {_md_keli(o['orofos'])} | {_md_keli(o['typos'])} | {o['plithos']} | {_md_keli(o['isxys_w'])} | "
            f"{o['xoris_isxy']} |"
        )
    out += ["", "## Φωτιστικά", "", "| " + " | ".join(STILES) + " |", "|" + "---|" * len(STILES)]
    for g in d["fotistika"]:
        out.append("| " + " | ".join(_md_keli(g[k]) for k in STILES) + " |")
    out += [""] + [f"- {x}" for x in d["anafores"]]
    return ("\n".join(out) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, CSV, Markdown και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena = []
    for onoma, periexomeno in ((ARXEIO, a.periexomeno), ("fotistika.csv", csv_bytes(a)), ("fotistika.md", md_bytes(a))):
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        grammena.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [*grammena, athroisma]
