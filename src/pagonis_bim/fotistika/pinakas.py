"""ΦΩΤ-02 φάση 1: πίνακας φωτιστικών από ``IfcLightFixture`` / ``IfcLightFixtureType`` (JSON + CSV + MD + HTML).

Μία γραμμή ανά φωτιστικό και μία σύνοψη ανά όροφο και τύπο (πλήθος, συνολική ισχύς). Πηγές τιμών (IFC 4.3):

* ισχύς: ``Pset_LightFixtureTypeCommon.TotalWattage`` (W)· πλήθος λαμπτήρων: ``NumberOfSources``·
* IP / IK: ``Pset_ElectricalDeviceCommon.IP_Code`` / ``IK_Code``·
* φωτεινή ροή (lm) και θερμοκρασία χρώματος (K): ``IfcLightSourceGoniometric`` στη γεωμετρία του στοιχείου ή του
  τύπου (``LuminousFlux``, ``ColourTemperature``), όπως τη γράφουν DIALux / Relux / Revit.

Οι ιδιότητες του στοιχείου υπερισχύουν του τύπου. Ό,τι λείπει μένει κενό και γράφεται στις αναφορές (``FOT-LEIPEI``)·
ποτέ εικασία ή χειροποίητο αρχείο (Κ-099). Ισχύ και IP τα ελέγχει και το IDS του έργου (D08). Τη φωτεινή ροή μόνο το
``FOT-LEIPEI``, γιατί το IDS 1.0 δεν έχει όψη (facet) για αντικείμενα γεωμετρίας (``IfcLightSourceGoniometric``).
Ίδιο IFC ⇒ ίδια bytes.
"""

from __future__ import annotations

import csv
import hashlib
import html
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
_KEFALIDES_HTML = (  # ίδια σειρά με τις STILES, με μονάδες για την εκτύπωση
    "Κωδικός",
    "Τύπος",
    "Όροφος",
    "Χώρος",
    "Ισχύς (W)",
    "Λαμπτήρες",
    "Ροή (lm)",
    "Θερμ. χρώματος (K)",
    "IP",
    "IK",
    "GlobalId",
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
    ``IfcMappedItem`` του στοιχείου × αντίστροφο ``MappingOrigin`` (η αρχή της αναπαράστασης πάει στον στόχο).
    Πολλά ``IfcMappedItem`` στο ίδιο map δίνουν μία πηγή το καθένα. ``MappingTarget`` που δεν είναι
    ``IfcCartesianTransformationOperator3D`` (π.χ. 2D) δεν εφαρμόζεται και καταγράφεται ως ``FOT-MAPPING-2D``.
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
        m0 = np.linalg.inv(np.array(upl.get_axis2placement(rm.MappingOrigin), dtype=float))
        pinakes = []
        for mi in (x for x in mapped if x.MappingSource == rm):
            if mi.MappingTarget.is_a("IfcCartesianTransformationOperator3D"):
                pinakes.append(np.array(upl.get_cartesiantransformationoperator3d(mi.MappingTarget), dtype=float) @ m0)
            else:
                pinakes.append(m0)
                if anafores is not None:
                    anafores.append(
                        f"FOT-MAPPING-2D {el.GlobalId}: MappingTarget {mi.MappingTarget.is_a()} "
                        "(όχι 3D), δεν εφαρμόστηκε ο μετασχηματισμός"
                    )
        for m in pinakes or [m0]:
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
    """Σύνοψη ανά όροφο και τύπο + πλήρης πίνακας, για το PR (το PDF βγαίνει από το ``html_bytes``)."""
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


_HTML_STYL = """@page { size: A4 landscape; margin: 12mm; }
body { font-family: Arial, "DejaVu Sans", sans-serif; font-size: 8pt; color: #000; }
h1 { font-size: 12pt; margin: 0 0 2mm; } h2 { font-size: 10pt; margin: 4mm 0 2mm; }
p { margin: 0 0 2mm; } table { border-collapse: collapse; width: 100%; }
th, td { border: 0.2mm solid #000; padding: 0.6mm 1mm; text-align: left; vertical-align: top; }
th { background: #e6e6e6; } td.n { text-align: right; }
thead { display: table-header-group; } tr { break-inside: avoid; }
section.orofos { break-before: page; }"""


def _html_keli(x: Any) -> str:
    keli = html.escape(_keli(x) or "—")
    return (
        f'<td class="n">{keli}</td>' if isinstance(x, int | float) and not isinstance(x, bool) else f"<td>{keli}</td>"
    )


def _html_pinakas(kefalides: list[str], grammes: list[list[Any]]) -> list[str]:
    out = ["<table>", "<thead><tr>" + "".join(f"<th>{html.escape(k)}</th>" for k in kefalides) + "</tr></thead>"]
    out += ["<tbody>", *("<tr>" + "".join(_html_keli(x) for x in g) + "</tr>" for g in grammes), "</tbody></table>"]
    return out


def html_bytes(a: Apotelesma) -> bytes:
    """Σελίδα εκτύπωσης A4 οριζόντια για PDF (#109 «CSV + PDF ανά όροφο»), μόνο με τη βιβλιοθήκη της Python.

    Σύνοψη ανά όροφο και τύπο, μετά ένας πίνακας ανά όροφο σε νέα σελίδα, με επανάληψη κεφαλίδας. Το PDF βγαίνει
    χωρίς οθόνη με τον Edge των Windows (εντολή στο README)· καμία νέα εξάρτηση. Ίδιο IFC ⇒ ίδια bytes.
    """
    d = a.dedomena
    pigi = d["pigi_ifc"]
    ypotitlos = f"Πηγή: {pigi['arxeio']} · sha256 {pigi['sha256']}" + (
        f" · αναθεώρηση {pigi['anatheorisi']}" if pigi["anatheorisi"] else ""
    )
    titlos = "Πίνακας φωτιστικών από το IFC (ΦΩΤ-02)"
    out = [
        "<!DOCTYPE html>",
        '<html lang="el">',
        '<head><meta charset="utf-8">',
        f"<title>{html.escape(titlos)}</title>",
        f"<style>\n{_HTML_STYL}\n</style></head>",
        "<body>",
        f"<h1>{html.escape(titlos)}</h1>",
        f"<p>{html.escape(ypotitlos)}</p>",
        "<h2>Ανά όροφο και τύπο</h2>",
        *_html_pinakas(
            ["Όροφος", "Τύπος", "Πλήθος", "Ισχύς (W)", "Χωρίς ισχύ"],
            [[o["orofos"], o["typos"], o["plithos"], o["isxys_w"], o["xoris_isxy"]] for o in d["synopsi"]],
        ),
    ]
    if d["anafores"]:
        out += ["<h2>Αναφορές</h2>", "<ul>", *(f"<li>{html.escape(x)}</li>" for x in d["anafores"]), "</ul>"]
    orofoi: dict[str, list[dict[str, Any]]] = {}
    for g in d["fotistika"]:
        orofoi.setdefault(str(g["orofos"] or "—"), []).append(g)
    for orofos in sorted(orofoi):
        out += [
            '<section class="orofos">',
            f"<h1>{html.escape(titlos)}</h1>",
            f"<p>{html.escape(ypotitlos)}</p>",
            f"<h2>Όροφος {html.escape(orofos)}</h2>",
            *_html_pinakas(list(_KEFALIDES_HTML), [[g[k] for k in STILES] for g in orofoi[orofos]]),
            "</section>",
        ]
    out += ["</body>", "</html>"]
    return ("\n".join(out) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, CSV, Markdown, HTML (για PDF) και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena = []
    for onoma, periexomeno in (
        (ARXEIO, a.periexomeno),
        ("fotistika.csv", csv_bytes(a)),
        ("fotistika.md", md_bytes(a)),
        ("fotistika.html", html_bytes(a)),
    ):
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        grammena.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [*grammena, athroisma]
