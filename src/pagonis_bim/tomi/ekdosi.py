"""ΤΟΜ-02.1 / 02.2: έξοδοι της τομής — DXF R2018 (ezdxf) και SVG (δικός μας κώδικας).

Ντετερμινιστικά: καμία ώρα, σταθερή σειρά.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

from ezdxf import options as ezdxf_options  # type: ignore[attr-defined]  # δημόσιο API
from ezdxf.document import Drawing
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.lldxf import const
from shapely.geometry import LineString, Polygon

from .pinakas import GEMISMA_GKRI, GEMISMA_MAVRO

STYLE_KEIMENOU = "GR-ARIAL"
GRAMMATOSEIRA = "arial.ttf"
YPSOS_KEIMENOU_MM = 2.5  # στο χαρτί
IOULIANI_SFRAGIDA = 2461041.0  # σταθερή «ώρα» στην κεφαλίδα (2026-12-18)
GUID_STATHERO = "{00000000-0000-0000-0000-000000000000}"

# ISO 128-2: κλάση πάχους γραμμής → πάχος σε 1/100 mm ανά κλίμακα (Narrow / Wide / Extra wide)
NARROW, WIDE, EXTRA = "N", "W", "X"
PACHI_ANA_KLIMAKA: dict[int, dict[str, int]] = {
    100: {NARROW: 18, WIDE: 35, EXTRA: 70},
    50: {NARROW: 25, WIDE: 50, EXTRA: 100},
}


# ISO 128-2, τύπος γραμμής 04.1 (μακριά παύλα – τελεία): μοτίβο σε mm χαρτιού (παύλα, κενό, τελεία, κενό)·
# στο DXF κλιμακώνεται σε μέτρα κόσμου, στο SVG μένει σε mm. Layer → όνομα τύπου και μοτίβο.
TYPOS_ISO_04_1 = ("ISO04", (24.0, -3.0, 0.0, -3.0))
TYPOI_GRAMMIS: dict[str, tuple[str, tuple[float, ...]]] = {"A-GRID": TYPOS_ISO_04_1}


KLEISTA_LAYERS = frozenset({"A-GRID-IDEN"})  # layers με κύκλους: οι δακτύλιοι τους γράφονται κλειστές LWPOLYLINE


def pachos(klasi: str, klimaka: int) -> int:
    """Πάχος γραμμής σε 1/100 mm για κλάση και κλίμακα· ValueError για κλίμακα εκτός 1:50 / 1:100."""
    if klimaka not in PACHI_ANA_KLIMAKA:
        raise ValueError(
            f"κλίμακα 1:{klimaka} χωρίς πάχη γραμμών (ISO 128-2)· επιτρέπονται: "
            + ", ".join(f"1:{k}" for k in sorted(PACHI_ANA_KLIMAKA))
        )
    return PACHI_ANA_KLIMAKA[klimaka][klasi]


# (ACI, κλάση πάχους) ανά layer· τα S-BEAM, S-SLAB, A-FLOR-HRAL, A-ROOF, A-FLOR-OTLN δεν υπάρχουν ακόμη στο PROTYPO
XARAKTIRISTIKA: dict[str, tuple[int, str]] = {
    "S-COLS": (1, EXTRA),
    "S-WALL": (1, EXTRA),
    "S-BEAM": (1, EXTRA),
    "S-SLAB": (1, EXTRA),
    "A-WALL-EXTR": (7, WIDE),
    "A-WALL-PRTY": (7, WIDE),
    "A-WALL-INTR": (7, WIDE),
    "A-WALL-INSL": (7, NARROW),
    "A-GLAZ": (4, NARROW),
    "A-DOOR": (4, NARROW),
    "A-FLOR-BALC": (3, NARROW),
    "A-FLOR-HRAL": (3, NARROW),
    "A-FLOR-STRS": (3, NARROW),
    "A-ROOF": (7, WIDE),
    "A-FLOR-OTLN": (3, NARROW),
    "A-ANNO-ELEV": (6, NARROW),
    "A-SECT-MBND": (8, NARROW),  # ΤΟΜ-02.2: ό,τι φαίνεται πίσω από την τομή (συνεχής)
    "A-WALL-PATT": (252, NARROW),
    "A-ANNO-DIMS": (6, NARROW),  # ΣΧΕ-01: διαστάσεις αναπτυγμάτων
    "A-ANNO-TTLB": (7, NARROW),  # ΤΟΜ-02.3: τίτλος τομής
    "A-GRID": (1, NARROW),  # ΤΟΜ-02.3: άξονες κανάβου από το IfcGrid (μακριά παύλα – τελεία)
    "A-GRID-IDEN": (1, NARROW),  # ΤΟΜ-02.3: κύκλοι και ετικέτες κανάβου (συνεχής)
    "A-ANNO-IDEN": (7, NARROW),  # ΤΟΜ-02.3: ετικέτες κουφωμάτων από τον τύπο
    "A-ANNO-EQPM": (5, NARROW),  # ΣΧΕ-01: εξοπλισμός στα αναπτύγματα
}
APLO_PATT = (15, NARROW)  # <layer>-PATT (μαύρο γέμισμα)
AGNOSTO = (2, NARROW)  # A-ANNO-UNKN-<κλάση>
EPILOGES_SVG = {GEMISMA_MAVRO: "#000000", GEMISMA_GKRI: "#b4b4b4"}


def xaraktiristika(layer: str, klimaka: int) -> tuple[int, int]:
    """(ACI, πάχος σε 1/100 mm) του layer στην κλίμακα."""
    aci, klasi = XARAKTIRISTIKA.get(layer) or (APLO_PATT if layer.endswith("-PATT") else AGNOSTO)
    return aci, pachos(klasi, klimaka)


@dataclass
class Zichnos:
    """Ό,τι σχεδιάζεται, με σταθερή σειρά (layer, GlobalId)."""

    klimaka: int
    grammes: list[tuple[str, str, Polygon]] = field(default_factory=list)  # (layer, guid, πολύγωνο)
    gemismata: list[tuple[str, str, Polygon, str]] = field(default_factory=list)  # + είδος γεμίσματος
    keimena: list[tuple[str, float, float, str]] = field(default_factory=list)  # (layer, x, y, κείμενο)
    sumvola: list[tuple[str, float, float]] = field(default_factory=list)  # σύμβολο στάθμης (layer, x, y)
    akmes: list[tuple[str, LineString]] = field(default_factory=list)  # ανοιχτές γραμμές «πίσω» (layer, γραμμή)
    ypsi_mm: dict[str, float] = field(default_factory=dict)  # layer → ύψος κειμένου (mm χαρτιού), αν δεν είναι το κοινό

    def ypsos_keimenou(self, layer: str) -> float:
        """Ύψος κειμένου του layer σε μέτρα κόσμου."""
        return self.ypsi_mm.get(layer, YPSOS_KEIMENOU_MM) / 1000 * self.klimaka

    def taxinomisi(self) -> None:
        self.grammes.sort(key=lambda t: (t[0], t[1], t[2].bounds))
        self.gemismata.sort(key=lambda t: (t[0], t[1], t[2].bounds))
        self.keimena.sort()
        self.sumvola.sort()
        self.akmes.sort(key=lambda t: (t[0], tuple(t[1].coords)))

    def layers(self) -> list[str]:
        return sorted(
            {t[0] for t in self.grammes}
            | {t[0] for t in self.gemismata}
            | {t[0] for t in self.keimena}
            | {t[0] for t in self.akmes}
        )


def _koryfes(p: Polygon) -> list[list[tuple[float, float]]]:
    return [list(p.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in p.interiors]


def _ypsos_keimenou(klimaka: int) -> float:
    return YPSOS_KEIMENOU_MM / 1000 * klimaka


def dxf_bytes(z: Zichnos) -> bytes:
    """DXF R2018 με σταθερά μεταδεδομένα (ίδια είσοδος ⇒ ίδια bytes)."""
    palio = ezdxf_options.write_fixed_meta_data_for_testing
    ezdxf_options.write_fixed_meta_data_for_testing = True
    try:
        return _dxf_bytes(z)
    finally:
        ezdxf_options.write_fixed_meta_data_for_testing = palio


def _dxf_bytes(z: Zichnos) -> bytes:
    z.taxinomisi()
    doc: Drawing = neo_dxf("R2018", setup=False)
    doc.units = 6  # $INSUNITS = μέτρα
    for kleidi in ("$TDCREATE", "$TDUCREATE", "$TDUPDATE", "$TDUUPDATE"):
        doc.header[kleidi] = IOULIANI_SFRAGIDA
    doc.header["$FINGERPRINTGUID"] = GUID_STATHERO
    doc.header["$VERSIONGUID"] = GUID_STATHERO
    doc.styles.add(STYLE_KEIMENOU, font=GRAMMATOSEIRA)
    for onoma in z.layers():
        aci, lw = xaraktiristika(onoma, z.klimaka)
        typos = TYPOI_GRAMMIS.get(onoma)
        if typos is not None and typos[0] not in doc.linetypes:
            k = z.klimaka / 1000
            doc.linetypes.add(
                typos[0], pattern=[round(sum(abs(m) for m in typos[1]) * k, 6), *(round(m * k, 6) for m in typos[1])]
            )
        doc.layers.add(onoma, color=aci, lineweight=lw, linetype=typos[0] if typos else "Continuous")
    msp = doc.modelspace()
    seira = []
    for layer, _guid, p, _eidos in z.gemismata:
        h = msp.add_hatch(dxfattribs={"layer": layer})
        h.set_solid_fill(color=const.BYLAYER)  # το προεπιλεγμένο χρώμα 7 θα έσπαγε το ByLayer (ΤΟΜ-02.4, E02)
        for i, koryfes in enumerate(_koryfes(p)):
            h.paths.add_polyline_path(
                koryfes, is_closed=True, flags=const.BOUNDARY_PATH_EXTERNAL if i == 0 else const.BOUNDARY_PATH_DEFAULT
            )
        seira.append(h.dxf.handle)
    msp.set_redraw_order((handle, f"{i + 1:X}") for i, handle in enumerate(seira))  # γεμίσματα πάντα πίσω
    for layer, g in z.akmes:
        koryfes = list(g.coords)
        kleisti = layer in KLEISTA_LAYERS and len(koryfes) > 3 and koryfes[0] == koryfes[-1]  # Κ-036: κύκλος ⇒ κλειστή
        msp.add_lwpolyline(
            koryfes[:-1] if kleisti else koryfes,
            close=kleisti,
            dxfattribs={"layer": layer, "color": const.BYLAYER},
        )
    for layer, _guid, p in z.grammes:
        for koryfes in _koryfes(p):
            msp.add_lwpolyline(koryfes, close=True, dxfattribs={"layer": layer, "color": const.BYLAYER})
    ypsos = _ypsos_keimenou(z.klimaka)
    for layer, x, y in z.sumvola:  # τρίγωνο στάθμης (πάνω-κάτω ± μισό ύψος κειμένου)
        a = ypsos * 0.6
        msp.add_lwpolyline([(x, y), (x - a, y + a), (x + a, y + a)], close=True, dxfattribs={"layer": layer})
        msp.add_line((x - a * 1.5, y), (x + a * 1.5, y), dxfattribs={"layer": layer})
    for layer, x, y, keimeno in z.keimena:
        t = msp.add_text(
            keimeno, dxfattribs={"layer": layer, "style": STYLE_KEIMENOU, "height": z.ypsos_keimenou(layer)}
        )
        t.set_placement((x, y))
    stream = io.StringIO()
    doc.write(stream)
    return stream.getvalue().encode("utf-8")


def _arithmos(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".") if x else "0"


def svg_bytes(z: Zichnos, titlos: str) -> bytes:
    """SVG σε χιλιοστά χαρτιού (μέτρα × 1000 / κλίμακα), άξονας y προς τα πάνω."""
    z.taxinomisi()
    f = 1000.0 / z.klimaka
    simeia = [(x, y) for _, _, p in z.grammes for x, y in p.exterior.coords]
    simeia += [(x, y) for _, x, y in z.sumvola]
    simeia += [(x, y) for _, g in z.akmes for x, y in g.coords]
    if not simeia:
        simeia = [(0.0, 0.0), (1.0, 1.0)]
    xs, ys = [s[0] for s in simeia], [s[1] for s in simeia]
    pad = 1.5
    x0, x1, y0, y1 = min(xs) - pad, max(xs) + pad + 1.5, min(ys) - pad, max(ys) + pad

    def tr(x: float, y: float) -> str:
        return f"{_arithmos((x - x0) * f)},{_arithmos((y1 - y) * f)}"

    def monopati(p: Polygon) -> str:
        return " ".join("M" + " L".join(tr(x, y) for x, y in k) + " Z" for k in _koryfes(p))

    w, h = (x1 - x0) * f, (y1 - y0) * f
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_arithmos(w)}mm" height="{_arithmos(h)}mm" '
        f'viewBox="0 0 {_arithmos(w)} {_arithmos(h)}">',
        f"<title>{_ekfrasi(titlos)}</title>",
        f'<rect width="{_arithmos(w)}" height="{_arithmos(h)}" fill="#ffffff"/>',
    ]
    for layer, guid, p, eidos in z.gemismata:
        out.append(
            f'<path d="{monopati(p)}" fill="{EPILOGES_SVG[eidos]}" fill-rule="evenodd" '
            f'data-layer="{layer}" data-guid="{guid}"/>'
        )
    for layer, g in z.akmes:
        lw = xaraktiristika(layer, z.klimaka)[1] / 100
        typos = TYPOI_GRAMMIS.get(layer)
        dash = f' stroke-dasharray="{" ".join(_arithmos(max(abs(m), 0.5)) for m in typos[1])}"' if typos else ""
        out.append(
            f'<path d="M{" L".join(tr(x, y) for x, y in g.coords)}" fill="none" stroke="#000000" '
            f'stroke-width="{_arithmos(lw)}"{dash} data-layer="{layer}"/>'
        )
    for layer, guid, p in z.grammes:
        lw = xaraktiristika(layer, z.klimaka)[1] / 100
        out.append(
            f'<path d="{monopati(p)}" fill="none" stroke="#000000" stroke-width="{_arithmos(lw)}" '
            f'data-layer="{layer}" data-guid="{guid}"/>'
        )
    for layer, x, y in z.sumvola:
        a = _ypsos_keimenou(z.klimaka) * 0.6
        out.append(
            f'<path d="M{tr(x, y)} L{tr(x - a, y + a)} L{tr(x + a, y + a)} Z" fill="none" stroke="#000000" '
            f'stroke-width="0.18" data-layer="{layer}"/>'
        )
    for layer, x, y, keimeno in z.keimena:
        out.append(
            f'<text x="{tr(x, y).split(",")[0]}" y="{tr(x, y).split(",")[1]}" font-family="Arial" '
            f'font-size="{_arithmos(z.ypsos_keimenou(layer) * f)}" data-layer="{layer}">{_ekfrasi(keimeno)}</text>'
        )
    out.append("</svg>")
    return ("\n".join(out) + "\n").encode("utf-8")


def _ekfrasi(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
