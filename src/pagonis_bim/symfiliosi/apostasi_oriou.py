"""Απόσταση έρκερ, εξωστών και διακοσμητικών από το όριο του οικοπέδου (ADR-0019). Για κάθε έργο.

Ν. 5306/2026 (ΦΕΚ Α' 88/2026) άρθρο 211: το 1 μ. ισχύει μέσα στις αποστάσεις Δ ή δ (παρ. 1 διακοσμητικά, παρ. 3 ανοιχτοί
εξώστες, παρ. 5δ έρκερ). Όπου το κτίριο εφάπτεται στο όριο, τα ίδια στοιχεία μπορούν να εφάπτονται ή να απέχουν λιγότερο
από 1 μ. (παρ. 11). Κάθε πλευρά του οικοπέδου κρίνεται χωριστά, στο κομμάτι της απέναντι από το στοιχείο, με τον τοίχο
του ίδιου ορόφου χωρίς τις προεξοχές του. Οι πλευρές προς τον δρόμο έχουν άλλους κανόνες και δεν κρίνονται εδώ.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import substring, unary_union

from .geometria import kommatia

PIGI = "FEK-A-88-2026"
ANOXI = 0.001  # μ., αριθμητική ανοχή
ANOXI_KENOU = 5 * ANOXI  # μ., μήκος πλευράς που δεν μετρά ως κενό ή ως κομμάτι απέναντι
ANOXI_PROSOPOU = 0.01  # μ., απόκλιση της γραμμής προσώπου από την πλευρά του οικοπέδου
ANAGNOSI = "ανάγνωση του γραφείου"

PROEPILOGES: dict[str, float] = {
    "ORIO_MIN_M": 1.00,  # ν. 5306/2026 άρθρο 211 παρ. 1, 3 και 5δ
    "ORIO_EFAPTETAI_MAX_M": 0.10,  # ως πού ο τοίχος «εφάπτεται» (πάχος μόνωσης)· ανάγνωση του γραφείου, όχι νόμος
    "ORIO_EPAFI_MIN_M": 0.50,  # ελάχιστο μήκος τοίχου δίπλα στο όριο για να λογιστεί επαφή (χωρίς πηγή)
}
DROMOS = "πλευρά προς δρόμο: οι κανόνες της δεν ελέγχονται εδώ"
PARAGRAFOS = {"erker": "5δ", "exostis": "3", "diakosmitiko": "1"}
KEIMENO_211_11 = (
    "Σε περιπτώσεις κτιρίων που εφάπτονται στα όρια του οικοπέδου όλα τα παραπάνω στοιχεία του παρόντος δύνανται να "
    "εφάπτονται στα όρια ή να έχουν απόσταση μικρότερη του ενός (1) μ. από αυτά."
)


@dataclass(frozen=True)
class Apostasi:
    """Η κρίση ενός στοιχείου. `katastasi`: ok, fail ή den_elegxthike (κοντά μόνο σε πλευρά δρόμου).

    `apostasi`: μ. ως το όριο που έκρινε το αποτέλεσμα· `dromos`: μ. ως την πλευρά δρόμου, όταν είναι κάτω από το όριο.
    """

    katastasi: str
    apostasi: float
    kanonas: str
    toixos: float | None = None  # μ. ως το όριο ο τοίχος, στην πλευρά που έκρινε το αποτέλεσμα
    simeiosi: str = ""
    dromos: float | None = None


def plevres(oikopedo: Any) -> list[Any]:
    """Οι πλευρές του οικοπέδου ως ευθείες· συνευθειακές κορυφές ενώνονται."""
    pts = [(x, y) for x, y, *_ in orient(oikopedo).exterior.coords][:-1]
    n = len(pts)

    def gonia(i: int) -> bool:
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        return bool(LineString([a, c]).distance(Point(b)) > ANOXI)

    korifes = [pts[i] for i in range(n) if gonia(i)]
    return [LineString([p, korifes[(i + 1) % len(korifes)]]) for i, p in enumerate(korifes)]


def _einai_dromos(plevra: Any, prosopa: Sequence[Any]) -> bool:
    return any(g.buffer(ANOXI_PROSOPOU).covers(plevra) for g in prosopa)


def _diastima(plevra: Any, g: Any) -> tuple[float, float]:
    """Από πού ως πού απλώνεται ένα σχήμα κατά μήκος της πλευράς (προβολή, άρα το βάθος δεν μετρά)."""
    s = [plevra.project(Point(c)) for c in g.exterior.coords]
    return min(s), max(s)


def _provallei_pros(stoixeio: Any, toixos: Any, plevra: Any, anoxi: float) -> bool:
    """Αν το στοιχείο βγαίνει από τοίχο που κοιτά την πλευρά: το μήκος που ακουμπά στον τοίχο είναι παράλληλο σε αυτήν.

    Αλλιώς βγαίνει από την όψη δίπλα, π.χ. εξώστης στην πρόσοψη που φτάνει ως το πλαϊνό όριο.
    """
    (ax, ay), (bx, by) = plevra.coords
    ux, uy = (bx - ax) / plevra.length, (by - ay) / plevra.length
    epafi = stoixeio.exterior.intersection(toixos.buffer(anoxi))
    parallila = katheta = 0.0
    for g in getattr(epafi, "geoms", [epafi]):
        if g.geom_type != "LineString":
            continue
        for (x0, y0, *_), (x1, y1, *_) in zip(g.coords, g.coords[1:], strict=False):
            parallila += abs((x1 - x0) * ux + (y1 - y0) * uy)
            katheta += abs((x1 - x0) * uy - (y1 - y0) * ux)
    return parallila >= katheta


def _enose(diastimata: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    """Διαστήματα που επικαλύπτονται ή ακουμπούν γίνονται ένα."""
    out: list[tuple[float, float]] = []
    for a, b in sorted(diastimata):
        if out and a <= out[-1][1] + ANOXI:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def _kena(a: float, b: float, epafes: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    """Τα κομμάτια του [a, b] που δεν τα καλύπτει καμία από τις ταξινομημένες `epafes`."""
    out = []
    for c, d in [*epafes, (b, b)]:
        if min(c, b) - a > ANOXI:
            out.append((a, min(c, b)))
        a = max(a, d)
    return out


def _apenanti(plevra: Any, a: float, b: float, toixos: Any) -> Any:
    """Ο τοίχος που είναι κάθετα απέναντι στο κομμάτι [a, b] της πλευράς."""
    peri = min(2 * ANOXI, (b - a) / 4)  # ο τοίχος του διπλανού κομματιού ακουμπά στα άκρα και δεν μετρά
    lorida = substring(plevra, a + peri, b - peri).buffer(plevra.hausdorff_distance(toixos), cap_style="flat")
    return toixos.intersection(lorida)


def _apostasi_apenanti(plevra: Any, a: float, b: float, toixos: Any) -> float:
    """Πόσο απέχει από την πλευρά ο τοίχος απέναντι στο κομμάτι [a, b]."""
    apenanti = _apenanti(plevra, a, b, toixos)
    return float(plevra.distance(toixos if apenanti.is_empty else apenanti))


def _krisi_plevras(stoixeio: Any, toixos: Any, plevra: Any, p: Mapping[str, float]) -> tuple[bool, float, bool]:
    """Αν ο τοίχος εφάπτεται στο κομμάτι της πλευράς απέναντι από το στοιχείο, πόσα μ. απέχει εκεί, και αν η κρίση
    είναι ανάγνωση του γραφείου (τοίχος σε εσοχή πίσω από το στοιχείο, ή στοιχείο απέναντι από κορυφή)."""
    anoxi = p["ORIO_EFAPTETAI_MAX_M"] + 2 * ANOXI  # το `toixos` είναι ήδη κομμένο κατά ANOXI γύρω από το στοιχείο
    zoni = plevra.buffer(anoxi, cap_style="flat")
    epafes = _enose([_diastima(plevra, g) for g in kommatia(toixos.intersection(zoni))])
    a, b = _diastima(plevra, stoixeio)
    kena = _kena(a, b, epafes)
    korifi = b - a <= ANOXI_KENOU  # όλο το στοιχείο πέφτει έξω από το άκρο: η πλευρά δεν έχει κομμάτι απέναντί του
    if not korifi and _provallei_pros(stoixeio, toixos, plevra, anoxi):
        # ο τοίχος πίσω από το στοιχείο εφάπτεται σε όλο το πλάτος του· αλλιώς είναι σε εσοχή
        if sum(d - c for c, d in kena) <= ANOXI_KENOU:
            return True, _apostasi_apenanti(plevra, a, b, toixos), False
        return False, min(_apostasi_apenanti(plevra, c, d, toixos) for c, d in kena), False
    # το στοιχείο είναι δίπλα στον τοίχο ή απέναντι από κορυφή: μετρά ο τοίχος που φτάνει ως εκεί
    esoxi = any(_apenanti(plevra, c, d, toixos).area > ANOXI for c, d in kena)
    mikos = sum(d - c for c, d in epafes if c <= b + anoxi and d >= a - anoxi)
    komati = substring(plevra, max(a - anoxi, 0), min(b + anoxi, plevra.length))
    return mikos >= p["ORIO_EPAFI_MIN_M"] - ANOXI, float(komati.distance(toixos)), korifi or esoxi


def elegxos(
    stoixeio: Any,
    eidos: str,
    ktirio: Any,
    oikopedo: Any,
    proexoxes: Sequence[Any] = (),
    parametroi: Mapping[str, float] | None = None,
    prosopa: Sequence[Any] = (),
) -> Apostasi:
    """Κρίνει ένα στοιχείο. `ktirio`: κλειστό περίγραμμα του ίδιου ορόφου· `proexoxes`: τα έρκερ του.

    `prosopa`: οι γραμμές του οικοπέδου προς δρόμο. Η καθεμία καλύπτει μία ή περισσότερες ολόκληρες πλευρές, αλλιώς
    ValueError. Αυτές οι πλευρές δεν κρίνονται και το αποτέλεσμα το γράφει.
    """
    p = {**PROEPILOGES, **(parametroi or {})}
    par = PARAGRAFOS[eidos]
    toixos = ktirio.difference(unary_union([stoixeio, *proexoxes]).buffer(ANOXI)) if not ktirio.is_empty else Polygon()
    oles = plevres(oikopedo)
    if any(not any(_einai_dromos(pl, [g]) for pl in oles) for g in prosopa):
        raise ValueError("γραμμή προσώπου που δεν καλύπτει καμία ολόκληρη πλευρά του οικοπέδου")
    dromoi = [pl for pl in oles if _einai_dromos(pl, prosopa)]
    orio = p["ORIO_MIN_M"] - ANOXI
    dromos = min((d for d in (float(pl.distance(stoixeio)) for pl in dromoi) if d < orio), default=None)
    kontines = sorted(((float(pl.distance(stoixeio)), pl) for pl in oles if pl not in dromoi), key=lambda x: x[0])
    konta = [(d, pl) for d, pl in kontines if d < orio]
    if konta and toixos.is_empty:
        simeiosi = "δεν βρέθηκε τοίχος του ορόφου"
        return Apostasi("fail", konta[0][0], f"211 παρ. {par}", simeiosi=simeiosi, dromos=dromos)
    apo_toixo = []
    anagnosi = False
    for d, pl in konta:
        efaptetai, t, a = _krisi_plevras(stoixeio, toixos, pl, p)
        if not efaptetai:
            return Apostasi("fail", d, f"211 παρ. {par}", t, dromos=dromos)
        apo_toixo.append(t)
        anagnosi = anagnosi or a
    if dromos is not None:
        return Apostasi("den_elegxthike", dromos, f"211 παρ. {par}", simeiosi=DROMOS, dromos=dromos)
    if konta:
        simeiosi = ANAGNOSI if anagnosi or apo_toixo[0] > ANOXI else ""
        return Apostasi("ok", konta[0][0], "211 παρ. 11", apo_toixo[0], simeiosi)
    return Apostasi("ok", kontines[0][0] if kontines else math.inf, f"211 παρ. {par}")


def keimeno(a: Apostasi, orio_min: float = PROEPILOGES["ORIO_MIN_M"]) -> str:
    """Μία πρόταση για την αναφορά."""

    def m(v: float) -> str:
        return f"{v:.2f}".replace(".", ",")

    if a.katastasi == "den_elegxthike":
        return f"Απόσταση από την πλευρά του δρόμου {m(a.apostasi)} μ. Δεν ελέγχθηκε ({a.simeiosi})"
    if math.isinf(a.apostasi):
        return f"Όλες οι πλευρές του οικοπέδου είναι προς δρόμο ({a.kanonas})"
    arxi = f"Απόσταση από το όριο {m(a.apostasi)} μ."
    if a.kanonas.endswith("11") and a.toixos is not None:
        telos = f"Το κτίριο εφάπτεται στο όριο (τοίχος στα {m(a.toixos)} μ.), άρα επιτρέπεται κάτω από {m(orio_min)} μ."
        return f"{arxi} {telos} ({a.kanonas}" + (f"· {a.simeiosi})" if a.simeiosi else ")")
    if a.katastasi == "ok":
        return f"{arxi} ({a.kanonas}: τουλάχιστον {m(orio_min)})"
    if a.toixos is None:
        return f"{arxi} Θέλει τουλάχιστον {m(orio_min)} μ. ({a.kanonas}· {a.simeiosi})"
    return f"{arxi} Το κτίριο αφήνει {m(a.toixos)} μ., άρα θέλει τουλάχιστον {m(orio_min)} μ. ({a.kanonas})"
