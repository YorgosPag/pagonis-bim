"""Εγγραφή της κάτοψης σε DXF (R2018, μέτρα) με το πρότυπο στρώσεων των προκαταρκτικών κατόψεων του γραφείου."""

from __future__ import annotations

from pathlib import Path

from ezdxf import const
from ezdxf.enums import TextEntityAlignment
from ezdxf.filemanagement import new as neo_dxf

from . import sxedio as sx
from .diagrammiseis import orismos

# όνομα: (χρώμα ACI, τύπος γραμμής, πάχος σε 1/100 χιλ.) — ίδια με τις προκαταρκτικές κατόψεις
STROSEIS: dict[str, tuple[int, str, int]] = {
    "A-WALL": (7, "Continuous", 35),
    "A-WALL-INTR": (7, "Continuous", 35),
    "A-WALL-PATT": (252, "Continuous", 18),
    "A-WALL-PATT-50": (252, "Continuous", 18),
    "A-WALL-INSU": (7, "Continuous", 18),
    "S-COLS": (1, "Continuous", 35),
    "S-COLS-PATT": (15, "Continuous", 18),
    "S-COLS-PATT-50": (15, "Continuous", 18),
    "A-DOOR": (4, "Continuous", 18),
    "A-DOOR-SWNG": (4, "Continuous", 18),
    "A-GLAZ-SILL": (3, "Continuous", 18),
    "A-FLOR-BALC": (3, "Continuous", 18),
    "A-FLOR-STRS": (3, "Continuous", 18),
    "A-FLOR-STRS-OTLN": (3, "Continuous", 18),
    "A-FLOR-OVHD": (2, "ISO128-02.1", 18),
    "A-FLOR-HRAL": (3, "Continuous", 18),
    "A-FLOR-OPEN": (3, "Continuous", 18),
    "A-EQPM": (8, "Continuous", 18),
    "A-FURN": (8, "ISO128-07.1", 18),
    "A-AREA": (6, "Continuous", 18),
    "A-AREA-IDEN": (6, "Continuous", 18),
    "G-ANNO-TITL": (9, "Continuous", 18),
}

# ISO 128-2 (μοτίβα για 1:100, σε μονάδες σχεδίου· το $LTSCALE 0,1 τα φέρνει σε μέτρα όπως στις προκαταρκτικές)
TYPOI_GRAMMON: dict[str, tuple[str, list[float]]] = {
    "ISO128-02.1": ("ISO 128-2 02 dashed narrow", [2.7, 2.16, -0.54]),
    "ISO128-07.1": ("ISO 128-2 07 dotted narrow", [0.54, 0.0, -0.54]),
}

# στρώση: (όνομα διαγράμμισης, υλικό του πίνακα)
GEMISMATA_50: dict[str, tuple[str, str]] = {
    "A-WALL-PATT": ("PGH-TOUVLO", "touvlo"),
    "S-COLS-PATT": ("PGH-SKYRODEMA", "skyr"),
}
MONADES_ANA_MM_50 = 0.05  # μέτρα του σχεδίου για 1 mm χαρτιού σε 1:50
STYL = "GR-ARIAL"


def grapse(k: sx.Katopsi, arxeio: Path, titlos: str) -> None:
    """Γράφει την κάτοψη `k` στο `arxeio` (νέο αρχείο· τον έλεγχο αντικατάστασης τον κάνει ο καλών)."""
    d = neo_dxf("R2018")
    d.header["$INSUNITS"] = 6  # μέτρα
    d.header["$MEASUREMENT"] = 1
    d.header["$LTSCALE"] = 0.1
    for onoma, (perigrafi, pavles) in TYPOI_GRAMMON.items():
        if onoma not in d.linetypes:
            d.linetypes.add(onoma, pattern=pavles, description=perigrafi)
    d.styles.add(STYL, font="arial.ttf")
    for onoma, (xroma, typos, pachos) in STROSEIS.items():
        d.layers.add(onoma, color=xroma, linetype=typos, lineweight=pachos)
    msp = d.modelspace()

    for gm in k.gemismata:
        motivo_50 = GEMISMATA_50.get(gm.stroma)
        stromata: list[tuple[str, tuple[str, str] | None]] = [(gm.stroma, None)]
        if motivo_50 is not None:
            stromata.append((gm.stroma + "-50", motivo_50))
        for stroma, motivo in stromata:
            h = msp.add_hatch(color=256, dxfattribs={"layer": stroma})
            if motivo is not None:
                h.set_pattern_fill(
                    motivo[0], color=256, pattern_type=2, definition=orismos(motivo[1], MONADES_ANA_MM_50)
                )
            for j, r in enumerate((gm.g.exterior, *gm.g.interiors)):
                c = [(float(x), float(y)) for x, y in r.coords][:-1]
                simaia = const.BOUNDARY_PATH_EXTERNAL | const.BOUNDARY_PATH_OUTERMOST if j == 0 else 0
                h.paths.add_polyline_path(c, is_closed=True, flags=simaia)
    for gr in k.grammes:
        if len(gr.simeia) == 2 and not gr.kleisti:
            msp.add_line(gr.simeia[0], gr.simeia[1], dxfattribs={"layer": gr.stroma})
        else:
            msp.add_lwpolyline(gr.simeia, close=gr.kleisti, dxfattribs={"layer": gr.stroma})
    for t in k.toxa:
        msp.add_arc(t.kentro, t.aktina, t.arxi, t.telos, dxfattribs={"layer": t.stroma})
    for kt in k.keimena:
        msp.add_text(kt.keimeno, height=kt.ypsos, dxfattribs={"layer": kt.stroma, "style": STYL}).set_placement(
            kt.thesi, align=TextEntityAlignment.MIDDLE_CENTER
        )
    oria = k.oria()
    if oria is not None:
        msp.add_text(titlos, height=0.35, dxfattribs={"layer": "G-ANNO-TITL", "style": STYL}).set_placement(
            (oria[0], oria[1] - 1.0)
        )
    d.saveas(str(arxeio))
