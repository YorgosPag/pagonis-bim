"""ΣΧΕ-02: πίνακας κουφωμάτων από IfcDoor / IfcWindow (JSON + CSV + DXF πίνακα + SVG + HTML εκτύπωσης για PDF).

Κάθε τιμή που λείπει από το IFC μένει κενή (null / κενό κελί) και γράφεται στις αναφορές· ποτέ εικασία.
Μήκη σε μέτρα (κλίμακα από το IfcUnitAssignment). Ίδιο IFC ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης).
Σύμβολα ανά κλίμακα (Κ-082) δεν ανήκουν σε αυτή τη φάση (ΣΧΕ-02Β, κοινή μηχανή με το ΤΟΜ-02).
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
import ifcopenshell.util.unit as uun
from ezdxf import options as ezdxf_options  # type: ignore[attr-defined]  # δημόσιο API
from ezdxf.filemanagement import new as neo_dxf
from jsonschema import Draft202012Validator

from ..tomi.ekdosi import GRAMMATOSEIRA, GUID_STATHERO, IOULIANI_SFRAGIDA, STYLE_KEIMENOU

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.koufomata 1.0"
ARXEIO = "koufomata.json"
SXHMA = "koufomata.schema.json"
LAYER_PINAKA = "A-ANNO-TEXT"  # κείμενο σχολίων/πινάκων (Κ-036)
LAYER_GRAMMES = "A-ANNO-TABL"
_APAGOREYMENOS_FAKELOS = "public"
STILES: tuple[str, ...] = (
    "kodikos",
    "typos",
    "orofos",
    "xoros",
    "platos_m",
    "ypsos_m",
    "podia_m",
    "prekoi_m",
    "fylla",
    "operation_type",
    "fora",
    "yliko_plaisiou",
    "yalopinakas",
    "uw_w_m2k",
    "diarroi_en12207",
    "global_id",
)
_YALI = ("glaz", "glass", "υαλ", "τζάμι", "τζαμ")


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


def _se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode("utf-8")


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _m(x: float) -> float:
    """Στο χιλιοστό."""
    return round(float(x), 3) + 0.0


def _orofos(el: Any) -> Any | None:
    o: Any = el
    for _ in range(8):
        if o is None or o.is_a("IfcBuildingStorey"):
            return o
        nxt = uel.get_container(o) or uel.get_aggregate(o)
        o = nxt if nxt is not None else (_tixos_anoigmatos(o) if o is el else None)
    return None


def _tixos_anoigmatos(el: Any) -> Any | None:
    """Κούφωμα χωρίς άμεσο container: μέσω FillsVoids → IfcOpeningElement → VoidsElements → τοίχος."""
    for r in getattr(el, "FillsVoids", ()) or ():
        for v in getattr(r.RelatingOpeningElement, "VoidsElements", ()) or ():
            return v.RelatingBuildingElement
    return None


def _xoros(el: Any) -> str | None:
    onomata = sorted(
        str(r.RelatingSpace.Name)
        for r in getattr(el, "ProvidesBoundaries", ()) or ()
        if r.RelatingSpace is not None and r.RelatingSpace.Name
    )
    return onomata[0] if onomata else None


def _fylla(el: Any, klasi: str) -> int | None:
    """Φύλλα: τα δικά του του στοιχείου (override)· αλλιώς του τύπου. Ποτέ άθροισμα και των δύο."""
    onoma = f"{klasi}PanelProperties"
    typos = uel.get_type(el)
    apo_stoixeio = [
        r.RelatingPropertyDefinition
        for r in getattr(el, "IsDefinedBy", ()) or ()
        if hasattr(r, "RelatingPropertyDefinition")
    ]
    apo_typo = list(getattr(typos, "HasPropertySets", None) or []) if typos is not None else []
    for lista in (apo_stoixeio, apo_typo):
        n = sum(1 for p in lista if p is not None and p.is_a(onoma))
        if n:
            return n
    return None


def _z_stathmis(orofos: Any) -> float | None:
    """Απόλυτο z του ορόφου (θέση του), αλλιώς το Elevation· σε μονάδες του αρχείου."""
    if getattr(orofos, "ObjectPlacement", None) is not None:
        return float(upl.get_local_placement(orofos.ObjectPlacement)[2][3])
    return None if orofos.Elevation is None else float(orofos.Elevation)


def _fora(operation_type: str | None) -> str | None:
    if operation_type and operation_type.endswith("_LEFT"):
        return "aristera"
    if operation_type and operation_type.endswith("_RIGHT"):
        return "dexia"
    return None


def _ylika(el: Any) -> tuple[str | None, str | None]:
    """(υλικό πλαισίου, υαλοπίνακας) από τα υλικά του στοιχείου· υαλοπίνακας = υλικό με ένδειξη τζαμιού."""
    onomata: list[tuple[str, str]] = []
    for m in uel.get_materials(el):
        if getattr(m, "Name", None):
            onomata.append((str(m.Name), str(getattr(m, "Category", "") or "")))
    yali = next((n for n, k in onomata if any(s in (n + " " + k).lower() for s in _YALI)), None)
    plaisio = next((n for n, _ in onomata if n != yali), None)
    return plaisio, yali


_PSET_KOINO = {"IfcDoor": "Pset_DoorCommon", "IfcWindow": "Pset_WindowCommon"}
_ONOMATA_EN12207 = ("AirTightnessClass", "EN12207Class", "AirPermeabilityClass")


def _thermikes(el: Any, klasi: str) -> tuple[float | None, str | None]:
    """(Uw, κλάση διαρροής αέρα EN 12207) από τα Pset του στοιχείου (και του τύπου)· ποτέ εικασία.

    Uw = ThermalTransmittance του Pset_DoorCommon / Pset_WindowCommon (W/m²K). Η κλάση EN 12207 δεν έχει
    τυποποιημένη ιδιότητα στο IFC 4.3: διαβάζεται από AirTightnessClass / EN12207Class / AirPermeabilityClass σε
    οποιοδήποτε Pset (χωρίς πηγή· προσωρινό ως τη συμπλήρωση από το γραφείο).
    """
    psets: dict[str, dict[str, Any]] = uel.get_psets(el)
    uw = psets.get(_PSET_KOINO[klasi], {}).get("ThermalTransmittance")
    klasi_en: str | None = None
    for onoma_pset in sorted(psets):
        for onoma in _ONOMATA_EN12207:
            timi = psets[onoma_pset].get(onoma)
            if timi not in (None, ""):
                klasi_en = str(timi)
                break
        if klasi_en:
            break
    return (None if not isinstance(uw, (int, float)) or isinstance(uw, bool) else round(float(uw), 3)), klasi_en


def _grammi(el: Any, kl_m: float, anafores: list[str]) -> dict[str, Any]:
    klasi = "IfcDoor" if el.is_a("IfcDoor") else "IfcWindow"
    typos = uel.get_type(el)
    orofos = _orofos(el)
    platos = getattr(el, "OverallWidth", None)
    ypsos = getattr(el, "OverallHeight", None)
    podia = prekoi = None
    z_or = None if orofos is None else _z_stathmis(orofos)
    if getattr(el, "ObjectPlacement", None) is not None and z_or is not None:
        z = float(upl.get_local_placement(el.ObjectPlacement)[2][3])
        podia = _m((z - z_or) * kl_m)
        if ypsos is not None:
            prekoi = _m(podia + float(ypsos) * kl_m)
    operation = getattr(el, "OperationType", None) if klasi == "IfcDoor" else getattr(el, "PartitioningType", None)
    operation = None if operation in (None, "NOTDEFINED", "USERDEFINED") else str(operation)
    plaisio, yali = _ylika(el)
    uw, en12207 = _thermikes(el, klasi)
    g = {
        "global_id": el.GlobalId,
        "klasi": klasi,
        "kodikos": getattr(el, "Tag", None) or getattr(el, "Name", None),
        "typos": getattr(typos, "Name", None) if typos is not None else None,
        "orofos": None if orofos is None else (orofos.Name or None),
        "xoros": _xoros(el),
        "platos_m": None if platos is None else _m(float(platos) * kl_m),
        "ypsos_m": None if ypsos is None else _m(float(ypsos) * kl_m),
        "podia_m": podia,
        "prekoi_m": prekoi,
        "fylla": _fylla(el, "IfcDoor" if klasi == "IfcDoor" else "IfcWindow"),
        "operation_type": operation,
        "fora": _fora(operation),
        "yliko_plaisiou": plaisio,
        "yalopinakas": yali,
        "uw_w_m2k": uw,
        "diarroi_en12207": en12207,
    }
    kena = sorted(k for k, v in g.items() if v is None)
    if kena:
        anafores.append(f"KOUFOMA-LEIPEI {el.GlobalId}: κενά πεδία {', '.join(kena)}")
    return g


def exagogi(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει το αποτέλεσμα. Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    anafores: list[str] = []
    stoixeia = sorted([*f.by_type("IfcDoor"), *f.by_type("IfcWindow")], key=lambda e: str(e.GlobalId))
    if not stoixeia:
        anafores.append("KOUFOMA-XORIS: το IFC δεν έχει IfcDoor ή IfcWindow")
    lista = [_grammi(e, kl_m, anafores) for e in stoixeia]
    lista.sort(key=lambda g: (str(g["orofos"]), g["klasi"], str(g["kodikos"]), g["global_id"]))
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "md5": _md(ifc, "md5"),
            "sha256": _md(ifc, "sha256"),
            "sxhma": str(f.schema_identifier),
            "anatheorisi": anatheorisi,
        },
        "stiles": list(STILES),
        "koufomata": lista,
        "anafores": sorted(set(anafores)),
    }
    evrimata = epikyrosi(dedomena)
    if evrimata:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(evrimata[:5]))
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena))


def _keli(x: Any) -> str:
    return "" if x is None else (f"{x:.3f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x))


def _asfalis(keli: str) -> str:
    """OWASP CSV Injection: κελί που αρχίζει με = + - @ tab ή CR παίρνει μπροστά «'» (μόνο στο CSV)."""
    return "'" + keli if keli[:1] in ("=", "+", "-", "@", "\t", "\r") else keli


def csv_bytes(a: Apotelesma) -> bytes:
    """CSV UTF-8 με BOM (για το Excel), κενό κελί = λείπει από το IFC."""
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\r\n")  # RFC 4180: CRLF
    w.writerow(STILES)
    for g in a.dedomena["koufomata"]:
        w.writerow([_asfalis(_keli(g[k])) if isinstance(g[k], str) else _keli(g[k]) for k in STILES])
    return b"\xef\xbb\xbf" + s.getvalue().encode("utf-8")


def _grammes_pinaka(a: Apotelesma) -> list[list[str]]:
    return [list(STILES)] + [[_keli(g[k]) for k in STILES] for g in a.dedomena["koufomata"]]


_PLATOS_STILIS = 0.035  # m στο σχέδιο (1:1), πίνακας σε m
_YPSOS_GRAMMIS = 0.008


def dxf_bytes(a: Apotelesma) -> bytes:
    """DXF R2018 του πίνακα: πλέγμα γραμμών + κείμενο (στυλ GR-ARIAL), ίδια είσοδος ⇒ ίδια bytes."""
    palio = ezdxf_options.write_fixed_meta_data_for_testing
    ezdxf_options.write_fixed_meta_data_for_testing = True
    try:
        doc = neo_dxf("R2018", setup=False)
        doc.units = 6
        for kleidi in ("$TDCREATE", "$TDUCREATE", "$TDUPDATE", "$TDUUPDATE"):
            doc.header[kleidi] = IOULIANI_SFRAGIDA
        doc.header["$FINGERPRINTGUID"] = GUID_STATHERO
        doc.header["$VERSIONGUID"] = GUID_STATHERO
        doc.styles.add(STYLE_KEIMENOU, font=GRAMMATOSEIRA)
        doc.layers.add(LAYER_PINAKA, color=7)
        doc.layers.add(LAYER_GRAMMES, color=8)
        msp = doc.modelspace()
        grammes = _grammes_pinaka(a)
        platoi = [max(len(r[i]) for r in grammes) * 0.006 + 0.02 for i in range(len(STILES))]
        ypsos_g = _YPSOS_GRAMMIS
        x_oria = [0.0]
        for p in platoi:
            x_oria.append(x_oria[-1] + p)
        y_synolo = ypsos_g * len(grammes)
        for i in range(len(grammes) + 1):
            y = -i * ypsos_g
            msp.add_line((0, y), (x_oria[-1], y), dxfattribs={"layer": LAYER_GRAMMES})
        for x in x_oria:
            msp.add_line((x, 0), (x, -y_synolo), dxfattribs={"layer": LAYER_GRAMMES})
        for j, row in enumerate(grammes):
            for i, keli in enumerate(row):
                if keli:
                    t = msp.add_text(
                        keli, dxfattribs={"layer": LAYER_PINAKA, "style": STYLE_KEIMENOU, "height": ypsos_g * 0.6}
                    )
                    t.set_placement((x_oria[i] + 0.005, -(j + 1) * ypsos_g + ypsos_g * 0.2))
        stream = io.StringIO()
        doc.write(stream)
        return stream.getvalue().encode("utf-8")
    finally:
        ezdxf_options.write_fixed_meta_data_for_testing = palio


def _ekfrasi(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg_bytes(a: Apotelesma, titlos: str) -> bytes:
    """SVG προεπισκόπηση του πίνακα (μονάδα = 1 χαρακτήρας ≈ 6 px)."""
    grammes = _grammes_pinaka(a)
    plat = [max(len(r[i]) for r in grammes) * 6 + 12 for i in range(len(STILES))]
    h = 18
    w = sum(plat)
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h * len(grammes)}" '
        f'viewBox="0 0 {w} {h * len(grammes)}">',
        f"<title>{_ekfrasi(titlos)}</title>",
        f'<rect width="{w}" height="{h * len(grammes)}" fill="#ffffff"/>',
    ]
    for j, row in enumerate(grammes):
        x = 0
        for i, keli in enumerate(row):
            out.append(f'<rect x="{x}" y="{j * h}" width="{plat[i]}" height="{h}" fill="none" stroke="#999999"/>')
            if keli:
                out.append(
                    f'<text x="{x + 4}" y="{j * h + 13}" font-family="Arial" font-size="11"'
                    f"{' font-weight="bold"' if j == 0 else ''}>{_ekfrasi(keli)}</text>"
                )
            x += plat[i]
    out.append("</svg>")
    return ("\n".join(out) + "\n").encode("utf-8")


KEFALIDES_HTML: dict[str, str] = {
    "kodikos": "Κωδικός",
    "typos": "Τύπος",
    "orofos": "Όροφος",
    "xoros": "Χώρος",
    "platos_m": "Πλάτος (m)",
    "ypsos_m": "Ύψος (m)",
    "podia_m": "Ποδιά (m)",
    "prekoi_m": "Πρέκι (m)",
    "fylla": "Φύλλα",
    "operation_type": "Λειτουργία",
    "fora": "Φορά",
    "yliko_plaisiou": "Υλικό πλαισίου",
    "yalopinakas": "Υαλοπίνακας",
    "uw_w_m2k": "Uw (W/m²K)",
    "diarroi_en12207": "EN 12207",
    "global_id": "GlobalId",
}

_HTML_STYL = """@page { size: A4 landscape; margin: 12mm; }
body { font-family: Arial, "DejaVu Sans", sans-serif; font-size: 8pt; color: #000; }
h1 { font-size: 12pt; margin: 0 0 2mm; } h2 { font-size: 10pt; margin: 4mm 0 2mm; }
p { margin: 0 0 2mm; } table { border-collapse: collapse; width: 100%; }
th, td { border: 0.2mm solid #000; padding: 0.6mm 1mm; text-align: left; vertical-align: top; }
th { background: #e6e6e6; } td.n { text-align: right; }
thead { display: table-header-group; } tr { break-inside: avoid; }
section.orofos { break-before: page; }"""

_ONOMA_KLASIS = {"IfcDoor": "Πόρτες", "IfcWindow": "Παράθυρα"}


def _html_keli(x: Any) -> str:
    keli = html.escape(_keli(x) or "—")
    arithmos = isinstance(x, int | float) and not isinstance(x, bool)
    return f'<td class="n">{keli}</td>' if arithmos else f"<td>{keli}</td>"


def _html_pinakas(kefalides: list[str], grammes: list[list[Any]]) -> list[str]:
    out = ["<table>", "<thead><tr>" + "".join(f"<th>{html.escape(k)}</th>" for k in kefalides) + "</tr></thead>"]
    out += ["<tbody>", *("<tr>" + "".join(_html_keli(x) for x in g) + "</tr>" for g in grammes), "</tbody></table>"]
    return out


def html_bytes(a: Apotelesma) -> bytes:
    """Σελίδα εκτύπωσης A4 οριζόντια για PDF (το «PDF» του #65), μόνο με τη βιβλιοθήκη της Python.

    Σύνοψη ανά όροφο (πόρτες / παράθυρα), αναφορές, μετά ένας πίνακας ανά όροφο σε νέα σελίδα με επανάληψη κεφαλίδας.
    Κενό κελί = λείπει από το IFC («—»). Το PDF βγαίνει χωρίς οθόνη με τον Edge των Windows (εντολή στο README),
    όπως ο πίνακας φωτιστικών (ΦΩΤ-02)· καμία νέα εξάρτηση. Ίδιο IFC ⇒ ίδια bytes.
    """
    d = a.dedomena
    pigi = d["pigi_ifc"]
    ypotitlos = f"Πηγή: {pigi['arxeio']} · sha256 {pigi['sha256']}" + (
        f" · αναθεώρηση {pigi['anatheorisi']}" if pigi["anatheorisi"] else ""
    )
    titlos = "Πίνακας κουφωμάτων από το IFC (ΣΧΕ-02)"
    orofoi: dict[str, list[dict[str, Any]]] = {}
    for g in d["koufomata"]:
        orofoi.setdefault(str(g["orofos"] or "—"), []).append(g)
    synopsi = [
        [
            orofos,
            sum(1 for g in lista if g["klasi"] == "IfcDoor"),
            sum(1 for g in lista if g["klasi"] == "IfcWindow"),
            len(lista),
        ]
        for orofos, lista in sorted(orofoi.items())
    ]
    out = [
        "<!DOCTYPE html>",
        '<html lang="el">',
        '<head><meta charset="utf-8">',
        f"<title>{html.escape(titlos)}</title>",
        f"<style>\n{_HTML_STYL}\n</style></head>",
        "<body>",
        f"<h1>{html.escape(titlos)}</h1>",
        f"<p>{html.escape(ypotitlos)}</p>",
        "<h2>Ανά όροφο</h2>",
        *_html_pinakas(["Όροφος", _ONOMA_KLASIS["IfcDoor"], _ONOMA_KLASIS["IfcWindow"], "Σύνολο"], synopsi),
    ]
    if d["anafores"]:
        out += ["<h2>Αναφορές</h2>", "<ul>", *(f"<li>{html.escape(x)}</li>" for x in d["anafores"]), "</ul>"]
    for orofos in sorted(orofoi):
        out += [
            '<section class="orofos">',
            f"<h1>{html.escape(titlos)}</h1>",
            f"<p>{html.escape(ypotitlos)}</p>",
            f"<h2>Όροφος {html.escape(orofos)}</h2>",
            *_html_pinakas([KEFALIDES_HTML[k] for k in STILES], [[g[k] for k in STILES] for g in orofoi[orofos]]),
            "</section>",
        ]
    out += ["</body>", "</html>"]
    return ("\n".join(out) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, CSV, DXF, SVG, HTML (για PDF) και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    arxeia = {
        ARXEIO: a.periexomeno,
        "koufomata.csv": csv_bytes(a),
        "koufomata.dxf": dxf_bytes(a),
        "koufomata.svg": svg_bytes(a, "Πίνακας κουφωμάτων"),
        "koufomata.html": html_bytes(a),
    }
    grammena = []
    for onoma, periexomeno in arxeia.items():
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        grammena.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [*grammena, athroisma]
