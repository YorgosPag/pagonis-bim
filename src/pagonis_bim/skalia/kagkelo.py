"""Θέσεις ορθοστατών κάγκελου σκάλας (ΣΚΑΛ-01, φάση 6, κανόνας Κ-107 του συντονιστή).

Κανόνας Κ-107 (γενικός κανόνας του Γιώργου): ο ορθοστάτης στηρίζεται **πάνω στο πάτημα** ή **πλάι στο σόκορο**
(στην πλευρά του πατήματος), και πάνω στο πάτημα μόνο αν το πλάτος το επιτρέπει: το ελεύθερο πλάτος μετά τους
ορθοστάτες πρέπει να μένει τουλάχιστον ίσο με το ελάχιστο πλάτος σκάλας (`Kanones.platos_min`, ΦΕΚ Β΄ 3985/2023).
Αλλιώς ο ορθοστάτης πάει πλάι στο σόκορο, **έξω** από το πάτημα (το περίγραμμα του πατήματος δεν αλλάζει· η θέση
βγαίνει εκτός του πολυγώνου και αναφέρεται ως τέτοια).

Οι αριθμοί σχεδιασμού (πλάτος ορθοστάτη, κάθε πόσα πατήματα) είναι παράμετροι της μελέτης, όχι κανόνες του ΦΕΚ.
Πλευρά «αριστερά/δεξιά» = ως προς τη φορά ανόδου. Στο πλατύσκαλο μπαίνουν ορθοστάτες και για τις δύο φορές κίνησης
(εισόδου και εξόδου), χωρίς διπλότυπα.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from ezdxf.filemanagement import readfile
from shapely.geometry import LineString, Point, Polygon

from .kanonismos import KANONES, Kanones
from .perigramma import POLLAPLASIASTES
from .topothetisi import Patima

STROMA_KAGKELO = "SKALA_KAGKELO"
PLEURES = ("aristera", "dexia")
PLATOS_STYLOU = 0.05  # πλάτος (διάμετρος) ορθοστάτη, m· χωρίς πηγή (ΠΑΡ-01, #366)
ANOXI_AKMIS = 1e-6  # m· δύο πατήματα «ακουμπούν» αν απέχουν ως τόσο (κοινή ακμή)· αριθμητική ανοχή, χωρίς πηγή
_EPIPEDO_DEDOMENO_M = 0.05  # δύο θέσεις πιο κοντά από αυτό θεωρούνται η ίδια


@dataclass(frozen=True)
class Stylos:
    patima: int  # αριθμός πατήματος
    pleura: str  # aristera | dexia
    thesi: tuple[float, float]  # κέντρο ορθοστάτη σε m
    stirixi: str  # "epano" (πάνω στο πάτημα) | "plai" (πλάι στο σόκορο, έξω από το πάτημα)


def _kentro(p: Patima) -> tuple[float, float]:
    n = len(p.gonies)
    return (sum(x for x, _ in p.gonies) / n, sum(y for _, y in p.gonies) / n)


def _monada(dx: float, dy: float) -> tuple[float, float]:
    m = math.hypot(dx, dy)
    if m <= 0:
        raise ValueError("δύο διαδοχικά πατήματα με το ίδιο κέντρο")
    return (dx / m, dy / m)


def koini_akmi(p: Patima, q: Patima, anoxi: float = ANOXI_AKMIS) -> LineString | None:
    """Η ακμή του `p` που ακουμπά το `q` (το άνοιγμα ανάμεσά τους)· None αν δεν ακουμπούν."""
    zoni = Polygon(q.gonies).buffer(anoxi)
    kalyteri: LineString | None = None
    n = len(p.gonies)
    for k in range(n):
        tmima = LineString([p.gonies[k], p.gonies[(k + 1) % n]]).intersection(zoni)
        if (
            isinstance(tmima, LineString)
            and tmima.length > anoxi
            and (kalyteri is None or tmima.length > kalyteri.length)
        ):
            kalyteri = tmima
    return kalyteri


def fora_pros(p: Patima, q: Patima) -> tuple[float, float] | None:
    """Φορά κάθετη στην κοινή ακμή των `p` και `q`, από το `p` προς το `q` (φορά κίνησης)· None αν δεν ακουμπούν."""
    akmi = koini_akmi(p, q)
    if akmi is None:
        return None
    (x0, y0), (x1, y1) = akmi.coords[0], akmi.coords[-1]
    d = _monada(-(y1 - y0), x1 - x0)
    cp, cq = _kentro(p), _kentro(q)
    return d if d[0] * (cq[0] - cp[0]) + d[1] * (cq[1] - cp[1]) > 0 else (-d[0], -d[1])


def _sto_anoigma(thesi: tuple[float, float], anoigmata: list[LineString], platos_stylou: float) -> bool:
    """Ο ορθοστάτης κάθεται μέσα στο άνοιγμα προς γειτονικό πάτημα (όχι στις άκρες του) και κόβει το πέρασμα."""
    for a in anoigmata:
        t = a.project(Point(thesi))
        if Point(thesi).distance(a) < platos_stylou and platos_stylou / 2 <= t <= a.length - platos_stylou / 2:
            return True
    return False


def _epilexe(n: int, plateia: set[int], kathe: int) -> set[int]:
    """Δείκτες πατημάτων με ορθοστάτη: αρχή και τέλος κάθε σκέλους, κάθε `kathe` ενδιάμεσα, όλα τα πλατύσκαλα."""
    epilogi: set[int] = set(plateia)
    i = 0
    while i < n:
        if i in plateia:
            i += 1
            continue
        j = i
        while j + 1 < n and (j + 1) not in plateia:
            j += 1
        epilogi.update({i, j})
        epilogi.update(range(i, j + 1, kathe))
        i = j + 1
    return epilogi


def kagkelo(
    patimata: list[Patima],
    *,
    plateia: set[int] | None = None,
    pleures: tuple[str, ...] = PLEURES,
    kathe: int = 2,
    platos_stylou: float = PLATOS_STYLOU,
    kanones: Kanones = KANONES,
    fora: tuple[float, float] | None = None,
) -> list[Stylos]:
    """Θέσεις ορθοστατών για τα `patimata` (σε σειρά ανόδου). `plateia` = αριθμοί πατημάτων που είναι πλατύσκαλα.

    `fora` = φορά ανόδου, μόνο για σκέλος με ένα πάτημα (εκεί δεν ορίζεται από γειτονικά πατήματα).
    """
    if kathe < 1:
        raise ValueError("kathe πρέπει να είναι τουλάχιστον 1")
    if platos_stylou <= 0:
        raise ValueError("platos_stylou πρέπει να είναι θετικό")
    for s in pleures:
        if s not in PLEURES:
            raise ValueError(f"άγνωστη πλευρά κάγκελου: {s} (aristera | dexia)")
    if not patimata or not pleures:
        return []
    plat = plateia or set()
    kentra = [_kentro(p) for p in patimata]
    n = len(patimata)
    deikta_plateion = {i for i, p in enumerate(patimata) if p.arithmos in plat}
    epilegmena = _epilexe(n, deikta_plateion, kathe)
    apotelesma: list[Stylos] = []
    for i in sorted(epilegmena):
        p = patimata[i]
        kat: list[tuple[float, float]] = []
        anoigmata: list[LineString] = []
        if i in deikta_plateion:
            # το κέντρο του πλατύσκαλου δεν είναι πάνω στον άξονα της εξόδου: οι φορές είναι των γειτονικών σκελών
            if i > 0:
                kat.append(_monada(kentra[i][0] - kentra[i - 1][0], kentra[i][1] - kentra[i - 1][1]))
            if i + 2 < n:
                kat.append(_monada(kentra[i + 2][0] - kentra[i + 1][0], kentra[i + 2][1] - kentra[i + 1][1]))
            elif i + 1 < n and (f := fora_pros(p, patimata[i + 1])) is not None:
                kat.append(f)  # δεύτερο σκέλος με ένα πάτημα (k2 = 2): η φορά από την κοινή ακμή (#366)
            # κανένας ορθοστάτης μέσα στο άνοιγμα εισόδου ή εξόδου του πλατύσκαλου (#366)
            for j in (i - 1, i + 1):
                if 0 <= j < n and (akmi := koini_akmi(p, patimata[j])) is not None:
                    anoigmata.append(akmi)
        elif i + 1 < n:
            kat.append(_monada(kentra[i + 1][0] - kentra[i][0], kentra[i + 1][1] - kentra[i][1]))
        elif i > 0:
            kat.append(_monada(kentra[i][0] - kentra[i - 1][0], kentra[i][1] - kentra[i - 1][1]))
        if not kat and fora is not None:
            kat.append(_monada(*fora))
        if not kat:
            raise ValueError("ένα μόνο πάτημα: δεν ορίζεται φορά ανόδου")
        for d in kat:
            lat = (-d[1], d[0])  # αριστερά ως προς τη φορά
            ts = [(x - kentra[i][0]) * lat[0] + (y - kentra[i][1]) * lat[1] for x, y in p.gonies]
            platos = max(ts) - min(ts)
            epano = platos - len(pleures) * platos_stylou >= kanones.platos_min - 1e-9
            for pleura in pleures:
                simeio = 1.0 if pleura == "aristera" else -1.0
                akri = max(ts) if pleura == "aristera" else min(ts)
                t = akri - simeio * platos_stylou / 2 if epano else akri + simeio * platos_stylou / 2
                nea = (kentra[i][0] + t * lat[0], kentra[i][1] + t * lat[1])
                if any(s.patima == p.arithmos and math.dist(s.thesi, nea) < _EPIPEDO_DEDOMENO_M for s in apotelesma):
                    continue
                if _sto_anoigma(nea, anoigmata, platos_stylou):
                    continue
                apotelesma.append(Stylos(p.arithmos, pleura, nea, "epano" if epano else "plai"))
    return apotelesma


def prosthes_dxf(arxeio: Path, stuloi: list[Stylos], platos_stylou: float, monada: str = "m") -> None:
    """Προσθέτει τους ορθοστάτες (κύκλοι, στρώμα `SKALA_KAGKELO`) σε ΗΔΗ γραμμένο DXF πρότασης (δικό μας ΝΕΟ αρχείο)."""
    k = POLLAPLASIASTES[monada]
    doc = readfile(str(arxeio))
    if STROMA_KAGKELO not in doc.layers:
        doc.layers.add(STROMA_KAGKELO, color=1)
    msp = doc.modelspace()
    for s in stuloi:
        msp.add_circle((s.thesi[0] / k, s.thesi[1] / k), platos_stylou / 2 / k, dxfattribs={"layer": STROMA_KAGKELO})
    doc.saveas(str(arxeio))
