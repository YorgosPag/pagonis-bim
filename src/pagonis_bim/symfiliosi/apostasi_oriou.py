"""Απόσταση έρκερ, εξωστών και διακοσμητικών από το όριο του οικοπέδου (ADR-0019). Για κάθε έργο.

Ν. 5306/2026 (ΦΕΚ Α' 88/2026) άρθρο 211: το 1 μ. ισχύει μέσα στις αποστάσεις Δ ή δ (παρ. 1 διακοσμητικά, παρ. 3 ανοιχτοί
εξώστες, παρ. 5δ έρκερ). Όπου το κτίριο εφάπτεται στο όριο, τα ίδια στοιχεία μπορούν να εφάπτονται ή να απέχουν λιγότερο
από 1 μ. (παρ. 11). Κάθε πλευρά του οικοπέδου κρίνεται χωριστά, με τον τοίχο του ίδιου ορόφου χωρίς τις προεξοχές του.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from .geometria import kommatia

PIGI = "FEK-A-88-2026"
ANOXI = 0.001  # μ., αριθμητική ανοχή
ANAGNOSI = "ανάγνωση του γραφείου"

PROEPILOGES: dict[str, float] = {
    "ORIO_MIN_M": 1.00,  # ν. 5306/2026 άρθρο 211 παρ. 1, 3 και 5δ
    "ORIO_EFAPTETAI_MAX_M": 0.10,  # ως πού ο τοίχος «εφάπτεται» (πάχος μόνωσης)· ανάγνωση του γραφείου, όχι νόμος
    "ORIO_EPAFI_MIN_M": 0.50,  # ελάχιστο μήκος τοίχου δίπλα στο όριο για να λογιστεί επαφή (χωρίς πηγή)
}
PARAGRAFOS = {"erker": "5δ", "exostis": "3", "diakosmitiko": "1"}
KEIMENO_211_11 = (
    "Σε περιπτώσεις κτιρίων που εφάπτονται στα όρια του οικοπέδου όλα τα παραπάνω στοιχεία του παρόντος δύνανται να "
    "εφάπτονται στα όρια ή να έχουν απόσταση μικρότερη του ενός (1) μ. από αυτά."
)


@dataclass(frozen=True)
class Apostasi:
    """Η κρίση ενός στοιχείου. `katastasi`: ok ή fail· `apostasi`: μ. ως το κοντινότερο όριο."""

    katastasi: str
    apostasi: float
    kanonas: str
    toixos: float | None = None  # μ. ως το όριο ο τοίχος, στην πλευρά που έκρινε το αποτέλεσμα
    simeiosi: str = ""


def plevres(oikopedo: Any) -> list[Any]:
    """Οι πλευρές του οικοπέδου ως ευθείες· συνευθειακές κορυφές ενώνονται."""
    pts = [(x, y) for x, y, *_ in orient(oikopedo).exterior.coords][:-1]
    n = len(pts)

    def gonia(i: int) -> bool:
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        return bool(LineString([a, c]).distance(Point(b)) > ANOXI)

    korifes = [pts[i] for i in range(n) if gonia(i)]
    return [LineString([p, korifes[(i + 1) % len(korifes)]]) for i, p in enumerate(korifes)]


def _efaptetai(toixos: Any, plevra: Any, p: Mapping[str, float]) -> bool:
    """Μετρά πόσο μήκος της πλευράς έχει δίπλα του τοίχο (προβολή πάνω στην πλευρά, άρα το βάθος δεν μετρά)."""
    zoni = plevra.buffer(p["ORIO_EFAPTETAI_MAX_M"] + ANOXI, cap_style="flat")
    provoles = []
    for g in kommatia(toixos.intersection(zoni)):
        s = [plevra.project(Point(c)) for c in g.exterior.coords]
        provoles.append(LineString([(min(s), 0), (max(s), 0)]))
    return bool(unary_union(provoles).length >= p["ORIO_EPAFI_MIN_M"] - ANOXI)


def elegxos(
    stoixeio: Any,
    eidos: str,
    ktirio: Any,
    oikopedo: Any,
    proexoxes: Sequence[Any] = (),
    parametroi: Mapping[str, float] | None = None,
) -> Apostasi:
    """Κρίνει ένα στοιχείο. `ktirio`: κλειστό περίγραμμα του ίδιου ορόφου· `proexoxes`: τα έρκερ του."""
    p = {**PROEPILOGES, **(parametroi or {})}
    par = PARAGRAFOS[eidos]
    toixos = ktirio.difference(unary_union([stoixeio, *proexoxes]).buffer(ANOXI)) if not ktirio.is_empty else Polygon()
    kontines = sorted(
        ((pl.distance(stoixeio), pl) for pl in plevres(oikopedo)),
        key=lambda x: x[0],
    )
    apostasi = kontines[0][0]
    konta = [(d, pl) for d, pl in kontines if d < p["ORIO_MIN_M"] - ANOXI]
    if not konta:
        return Apostasi("ok", apostasi, f"211 παρ. {par}")
    if toixos.is_empty:
        return Apostasi("fail", apostasi, f"211 παρ. {par}", simeiosi="δεν βρέθηκε τοίχος του ορόφου")
    for d, pl in konta:
        if not _efaptetai(toixos, pl, p):
            return Apostasi("fail", d, f"211 παρ. {par}", pl.distance(toixos))
    d, pl = konta[0]
    apo_toixo = pl.distance(toixos)
    simeiosi = "" if apo_toixo <= ANOXI else ANAGNOSI
    return Apostasi("ok", d, "211 παρ. 11", apo_toixo, simeiosi)


def keimeno(a: Apostasi, orio_min: float = PROEPILOGES["ORIO_MIN_M"]) -> str:
    """Μία πρόταση για την αναφορά."""

    def m(v: float) -> str:
        return f"{v:.2f}".replace(".", ",")

    arxi = f"Απόσταση από το όριο {m(a.apostasi)} μ."
    if a.kanonas.endswith("11") and a.toixos is not None:
        telos = f"Το κτίριο εφάπτεται στο όριο (τοίχος στα {m(a.toixos)} μ.), άρα επιτρέπεται κάτω από {m(orio_min)} μ."
        return f"{arxi} {telos} ({a.kanonas}" + (f"· {a.simeiosi})" if a.simeiosi else ")")
    if a.katastasi == "ok":
        return f"{arxi} ({a.kanonas}: τουλάχιστον {m(orio_min)})"
    if a.toixos is None:
        return f"{arxi} Θέλει τουλάχιστον {m(orio_min)} μ. ({a.kanonas}· {a.simeiosi})"
    return f"{arxi} Το κτίριο αφήνει {m(a.toixos)} μ., άρα θέλει τουλάχιστον {m(orio_min)} μ. ({a.kanonas})"
