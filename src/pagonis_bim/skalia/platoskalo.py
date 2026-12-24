"""Σκάλα σχήματος Γ με πλατύσκαλο μέσα σε πολύγωνο (ΣΚΑΛ-01, φάση 5).

Το περίγραμμα (πολύγωνο Γ με 6 ορθές γωνίες) είναι δεδομένο και δεν μεγαλώνει ποτέ. Η σκάλα έχει δύο ευθέα σκέλη,
ένα σε κάθε βραχίονα, και πλατύσκαλο στη γωνία της στροφής (το πλατύσκαλο είναι το πάτημα με αριθμό k1· δεν υπάρχουν
λοξά σκαλιά). Το πλατύσκαλο παίρνει ολόκληρη την περιοχή της γωνίας και την τυχόν περίσσεια μήκους του πρώτου
βραχίονα· η περίσσεια του δεύτερου βραχίονα μένει ως δάπεδο του πάνω ορόφου.

Πάτημα i = 1 … k1−1: πρώτο σκέλος· πάτημα k1: πλατύσκαλο· πάτημα k1+1 … N−1: δεύτερο σκέλος (N = ρίχτια συνολικά).
Το κάτω όριο διαστάσεων του πλατύσκαλου είναι το ελάχιστο πλάτος σκάλας `platos_min` (γεωμετρική προϋπόθεση της
στροφής, όχι χωριστός κανόνας του ΦΕΚ).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import Point, Polygon

from .kanonismos import KANONES, Kanones, Skalopati, apaitise_entaxei
from .perigramma import Perigramma
from .topothetisi import Patima

_IDEAL_SYNOLO = 0.63
_ANOCHI_M = 1e-3  # ανοχή ορθότητας ακμών, m
_ANOCHI_M2 = 1e-6


@dataclass(frozen=True)
class DiataxiGamma:
    rixtia: int  # συνολικά
    k1: int  # ρίχτια πρώτου σκέλους (μέχρι το πλατύσκαλο)
    k2: int  # ρίχτια δεύτερου σκέλους
    ypsos: float
    patima: float
    platoskalo: tuple[float, float]  # διαστάσεις πλατύσκαλου κατά τα δύο σκέλη, m
    patimata: tuple[Patima, ...]  # 1 … N−1· το k1 είναι το πλατύσκαλο
    skalia: tuple[Skalopati, ...]


@dataclass(frozen=True)
class LysiGamma:
    diataxi: DiataxiGamma | None
    eidopoiisi: str | None


@dataclass(frozen=True)
class _Gamma:
    """Το περίγραμμα Γ σε κανονικό σύστημα: γωνία στροφής στο (0,0), βραχίονες κατά +x (μήκος lx) και +y (ly)."""

    lx: float  # μήκος βραχίονα κατά x από την εσωτερική γωνία μέχρι την άκρη
    ly: float
    wx: float  # πλάτος του βραχίονα κατά x (κατά y)
    wy: float  # πλάτος του βραχίονα κατά y (κατά x)
    pros_kosmo: tuple[tuple[float, float], tuple[float, float], tuple[float, float]]  # αρχή, ex, ey


def _gamma(perigramma: Perigramma) -> _Gamma:
    pts = perigramma.polygono
    if len(pts) != 6:
        raise ValueError(f"το περίγραμμα Γ θέλει 6 κορυφές, βρέθηκαν {len(pts)}")
    (ax, ay), (bx, by) = pts[0], pts[1]
    mk = math.hypot(bx - ax, by - ay)
    if mk <= 0:
        raise ValueError("μηδενική πρώτη ακμή")
    u = ((bx - ax) / mk, (by - ay) / mk)
    v = (-u[1], u[0])
    loc = [((x - ax) * u[0] + (y - ay) * u[1], (x - ax) * v[0] + (y - ay) * v[1]) for x, y in pts]
    for i in range(6):
        (x0, y0), (x1, y1) = loc[i], loc[(i + 1) % 6]
        if abs(x1 - x0) > _ANOCHI_M and abs(y1 - y0) > _ANOCHI_M:
            raise ValueError("το περίγραμμα δεν είναι ορθογώνιο Γ (υπάρχει πλάγια ακμή)")
    xs, ys = [p[0] for p in loc], [p[1] for p in loc]
    bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    poly = Polygon(loc)
    if not poly.is_valid:
        raise ValueError("το περίγραμμα δεν είναι έγκυρο πολύγωνο")
    mesa = [p for p in loc if bx0 + _ANOCHI_M < p[0] < bx1 - _ANOCHI_M and by0 + _ANOCHI_M < p[1] < by1 - _ANOCHI_M]
    if len(mesa) != 1:
        raise ValueError("το περίγραμμα δεν έχει σχήμα Γ (μία εσωτερική γωνία 270°)")
    rx, ry = mesa[0]
    kena = [
        (cx, cy)
        for cx in (bx0, bx1)
        for cy in (by0, by1)
        if not poly.buffer(_ANOCHI_M).intersects(Point(cx, cy).buffer(_ANOCHI_M))
    ]
    if len(kena) != 1:
        raise ValueError("το περίγραμμα δεν έχει σχήμα Γ (η γωνία του πλαισίου που λείπει δεν είναι μία)")
    kx, ky = kena[0]
    cx, cy = (bx0 if kx == bx1 else bx1), (by0 if ky == by1 else by1)
    sx, sy = (1.0 if kx > cx else -1.0), (1.0 if ky > cy else -1.0)
    wy, wx = sx * (rx - cx), sy * (ry - cy)  # πλάτος βραχίονα κατά x = βάθος της γωνίας κατά y, και αντίστροφα
    lx, ly = sx * (kx - cx) - wy, sy * (ky - cy) - wx
    if min(wx, wy, lx, ly) <= _ANOCHI_M:
        raise ValueError("το περίγραμμα Γ έχει μηδενικές διαστάσεις")
    # κανονικό (x', y') → κόσμος: p = a + (cx + sx x')·u + (cy + sy y')·v
    ex = (sx * u[0], sx * u[1])
    ey = (sy * v[0], sy * v[1])
    arxi = (ax + cx * u[0] + cy * v[0], ay + cx * u[1] + cy * v[1])
    return _Gamma(lx, ly, wx, wy, (arxi, ex, ey))


def _lysi_seira(ypsos: float, lx: float, ly: float, kanones: Kanones) -> tuple[float, int, int, float, float] | None:
    """Πρώτο σκέλος κατά x (από την άκρη lx προς τη γωνία), δεύτερο κατά y. Επιστρέφει (βαθμός, k1, k2, h, g)."""
    kalyteri: tuple[float, int, int, float, float] | None = None
    n_min = max(4, -int(-ypsos // kanones.ypsos_max))
    n_max = int(ypsos // kanones.ypsos_min)
    for n in range(n_min, n_max + 1):
        h = ypsos / n
        if not kanones.ypsos_min <= h <= kanones.ypsos_max:
            continue
        g_lo = max(kanones.patima_min, kanones.diplo_ypsos_synolo_min - 2 * h)
        g_hi = kanones.diplo_ypsos_synolo_max - 2 * h
        if g_lo > g_hi:
            continue
        for k1 in range(2, n - 1):
            k2 = n - k1
            # τα πατήματα κάθε σκέλους χωράνε στο μήκος του βραχίονά του (το πλατύσκαλο παίρνει τη γωνία + περίσσεια)
            g_max = min(g_hi, lx / (k1 - 1), ly / (k2 - 1))
            if g_max < g_lo:
                continue
            g = min(g_max, max(g_lo, _IDEAL_SYNOLO - 2 * h))
            vathmos = abs(2 * h + g - _IDEAL_SYNOLO)
            if kalyteri is None or vathmos < kalyteri[0] - 1e-12:
                kalyteri = (vathmos, k1, k2, h, g)
    return kalyteri


def lyse_gamma(perigramma: Perigramma, ypsos_orofou: float, kanones: Kanones = KANONES) -> LysiGamma:
    """Σκάλα Γ μέσα στο `perigramma` (πολύγωνο Γ). Δοκιμάζει και τις δύο φορές διαδρομής και κρατά την καλύτερη."""
    if ypsos_orofou <= 0:
        raise ValueError("ypsos_orofou πρέπει να είναι θετικό")
    g = _gamma(perigramma)
    if min(g.wx, g.wy) < kanones.platos_min:
        return LysiGamma(
            None,
            f"το πλάτος {min(g.wx, g.wy):.3f} m ενός βραχίονα είναι μικρότερο από το ελάχιστο {kanones.platos_min} m",
        )
    # φορά 1: πρώτο σκέλος στον βραχίονα x (μήκος lx), δεύτερο στον y· φορά 2: αντίστροφα
    epiloges = []
    for foros, (lx, ly) in enumerate(((g.lx, g.ly), (g.ly, g.lx))):
        r = _lysi_seira(ypsos_orofou, lx, ly, kanones)
        if r is not None:
            epiloges.append((r[0], foros, r))
    if not epiloges:
        return LysiGamma(
            None,
            f"η σκάλα Γ δεν χωράει στο περίγραμμα που έδωσε ο μηχανικός: βραχίονες {g.lx:.3f} m και {g.ly:.3f} m "
            f"(πλάτη {g.wx:.3f} / {g.wy:.3f} m) για ύψος {ypsos_orofou:.3f} m",
        )
    _vathmos, foros, (_b, k1, k2, h, gp) = min(epiloges, key=lambda e: (e[0], e[1]))
    patimata = _patimata(g, foros, k1, k2, gp)
    skalia = tuple(Skalopati(h, gp) for _ in range(k1 + k2 - 1))
    apaitise_entaxei(list(skalia), kanones)
    return LysiGamma(DiataxiGamma(k1 + k2, k1, k2, h, gp, _plat_diastaseis(g, foros, k1, gp), patimata, skalia), None)


def _plat_diastaseis(g: _Gamma, foros: int, k1: int, gp: float) -> tuple[float, float]:
    lx1 = g.lx if foros == 0 else g.ly  # μήκος βραχίονα του πρώτου σκέλους
    w1, w2 = (g.wx, g.wy) if foros == 0 else (g.wy, g.wx)
    # κατά το πρώτο σκέλος: ολόκληρη η γωνία + περίσσεια· κατά το δεύτερο: το πλάτος του πρώτου βραχίονα
    return (w2 + (lx1 - (k1 - 1) * gp), w1)


def _patimata(g: _Gamma, foros: int, k1: int, k2: int, gp: float) -> tuple[Patima, ...]:
    """Γωνίες πατημάτων σε κόσμο. Κανονικό σύστημα φοράς 1: σκέλος 1 κατά x, σκέλος 2 κατά y· φορά 2: αντιστροφή x↔y."""
    # διαστάσεις στο κανονικό σύστημα του «πρώτου σκέλους κατά x»
    lx1, ly2 = (g.lx, g.ly) if foros == 0 else (g.ly, g.lx)
    w1, w2 = (g.wx, g.wy) if foros == 0 else (g.wy, g.wx)
    xmax = w2 + lx1
    orth: list[tuple[int, list[tuple[float, float]]]] = []
    for i in range(1, k1):  # σκέλος 1: από την άκρη xmax προς τη γωνία
        a, b = xmax - i * gp, xmax - (i - 1) * gp
        orth.append((i, [(a, 0.0), (b, 0.0), (b, w1), (a, w1)]))
    orth.append((k1, [(0.0, 0.0), (xmax - (k1 - 1) * gp, 0.0), (xmax - (k1 - 1) * gp, w1), (0.0, w1)]))
    for j in range(1, k2):  # σκέλος 2: από το πλατύσκαλο προς τα πάνω κατά y, πλάτος w2
        a, b = w1 + (j - 1) * gp, w1 + j * gp
        orth.append((k1 + j, [(0.0, a), (w2, a), (w2, b), (0.0, b)]))
    assert ly2 >= (k2 - 1) * gp - 1e-9
    (ox, oy), ex, ey = g.pros_kosmo
    apotelesma: list[Patima] = []
    for arithmos, gonies in orth:
        if foros == 1:  # αντιστροφή x↔y
            gonies = [(y, x) for x, y in gonies]
        kosmos = tuple((ox + x * ex[0] + y * ey[0], oy + x * ex[1] + y * ey[1]) for x, y in gonies)
        apotelesma.append(Patima(arithmos, kosmos, 0.0))
    return tuple(apotelesma)
