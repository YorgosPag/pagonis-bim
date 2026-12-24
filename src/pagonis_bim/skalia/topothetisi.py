"""Τοποθέτηση των σκαλιών του ευθέος σκέλους μέσα στο περίγραμμα και DXF πρότασης (ΣΚΑΛ-01, φάση 4)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ezdxf.filemanagement import new as dxf_new
from shapely.geometry import Polygon

from .lysi import Diataxi
from .perigramma import POLLAPLASIASTES, Perigramma

STROMA_PROTASI = "SKALA_PROTASI"
STROMA_PERIGRAMMA = "SKALA_PERIGRAMMA"
_INSUNITS = {"m": 6, "cm": 5, "mm": 4}
_ANOCHI = 1e-6  # m²
YPSOS_KEIMENOU = 0.08  # ύψος αρίθμησης πατημάτων στο DXF πρότασης, m· χωρίς πηγή (ΠΑΡ-01, #366)


@dataclass(frozen=True)
class Patima:
    arithmos: int  # 1 = πρώτο πάτημα από το κάτω δάπεδο
    gonies: tuple[tuple[float, float], ...]  # 4 γωνίες, m
    ektos: float  # εμβαδόν που βγαίνει εκτός του περιγράμματος, m²


def topothetise(perigramma: Perigramma, diataxi: Diataxi) -> list[Patima]:
    """Βάζει τα (ρίχτια − 1) πατήματα το ένα μετά το άλλο κατά τη μεγάλη πλευρά, από την πρώτη γωνία του ορθογωνίου.

    Το πλάτος του σκέλους είναι ολόκληρο το πλάτος του ορθογωνίου. Αν το περίγραμμα δεν είναι ορθογώνιο, το κάθε
    πάτημα αναφέρει πόσο εμβαδόν του βγαίνει εκτός (`ektos`)· ο μηχανικός αποφασίζει, δεν αλλάζει τίποτα μόνο του.
    """
    if len(perigramma.gonies) != 4 or not perigramma.polygono:
        raise ValueError("το περίγραμμα δεν έχει γωνίες ορθογωνίου (δημιουργήθηκε χωρίς apo_simeia)")
    (x0, y0), (x1, y1), (_x2, _y2), (x3, y3) = perigramma.gonies
    u = ((x1 - x0) / perigramma.mikos, (y1 - y0) / perigramma.mikos)  # μοναδιαίο κατά το μήκος
    v = ((x3 - x0) / perigramma.platos, (y3 - y0) / perigramma.platos)  # κατά το πλάτος
    poly = Polygon(perigramma.polygono)
    g = diataxi.patima
    apotelesma: list[Patima] = []
    for i in range(diataxi.rixtia - 1):
        s0, s1, w = i * g, (i + 1) * g, perigramma.platos
        gonies = tuple(
            (x0 + u[0] * s + v[0] * t, y0 + u[1] * s + v[1] * t) for s, t in ((s0, 0.0), (s1, 0.0), (s1, w), (s0, w))
        )
        ektos = Polygon(gonies).difference(poly).area
        apotelesma.append(Patima(i + 1, gonies, ektos if ektos > _ANOCHI else 0.0))
    return apotelesma


def grapse_dxf(
    arxeio: Path,
    perigramma: Perigramma,
    patimata: list[Patima],
    monada: str = "m",
    *,
    ypsos_keimenou: float = YPSOS_KEIMENOU,
) -> None:
    """Γράφει ΝΕΟ DXF πρότασης (το αρχικό δεν πειράζεται): περίγραμμα και αριθμημένα πατήματα, στη μονάδα εισόδου."""
    if ypsos_keimenou <= 0:
        raise ValueError("ypsos_keimenou πρέπει να είναι θετικό")
    k = POLLAPLASIASTES[monada]
    doc = dxf_new("R2010")
    doc.header["$INSUNITS"] = _INSUNITS[monada]
    doc.layers.add(STROMA_PERIGRAMMA, color=8)
    doc.layers.add(STROMA_PROTASI, color=3)
    msp = doc.modelspace()
    msp.add_lwpolyline(
        [(x / k, y / k) for x, y in perigramma.polygono], close=True, dxfattribs={"layer": STROMA_PERIGRAMMA}
    )
    for p in patimata:
        msp.add_lwpolyline([(x / k, y / k) for x, y in p.gonies], close=True, dxfattribs={"layer": STROMA_PROTASI})
        kx = sum(x for x, _ in p.gonies) / len(p.gonies) / k
        ky = sum(y for _, y in p.gonies) / len(p.gonies) / k
        msp.add_text(
            str(p.arithmos), height=ypsos_keimenou / k, dxfattribs={"layer": STROMA_PROTASI, "insert": (kx, ky)}
        )
    arxeio.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(arxeio))
