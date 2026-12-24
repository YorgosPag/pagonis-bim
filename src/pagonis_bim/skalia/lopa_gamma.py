"""Σκάλα Γ με λοξά σκαλιά στη στροφή μέσα σε πολύγωνο (ΣΚΑΛ-01, φάση 7).

Το περίγραμμα (πολύγωνο Γ με 6 ορθές γωνίες) είναι δεδομένο και δεν μεγαλώνει ποτέ. Η γωνία του Γ (τετράγωνο
w2 × w1) γεμίζει με `n` λοξά σκαλιά: κυκλικοί τομείς 90°/n γύρω από την εσωτερική γωνία (κέντρο), με εσωτερική
ακτίνα `r` (στύλος). Πριν και μετά βρίσκονται ευθέα σκέλη, ένα σε κάθε βραχίονα. Κανόνες: ΦΕΚ Β΄ 3985/2023, άρθρο 11
παρ. 4, πίνακας τύπου ΙΙΙ, σελ. 41037 (πάτημα ≥ 0,25 στα 0,60 από την εσωτερική πλευρά, εσωτερικό ≥ 0,07, 2Υ+Π).

Πάτημα i = 1 … a: πρώτο σκέλος· a+1 … a+n: λοξά σκαλιά· a+n+1 … a+n+b: δεύτερο σκέλος (a+n+b = ρίχτια − 1).
Η περίσσεια μήκους των βραχιόνων μένει ως δάπεδο (αρχή / τέλος της σκάλας)· ποτέ μεγαλύτερο περίγραμμα.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import MultiPolygon, Polygon, box

from .kanonismos import KANONES, Kanones, Skalopati, apaitise_entaxei
from .lopa import diapason_aktinas
from .perigramma import Perigramma
from .platoskalo import _gamma
from .topothetisi import Patima

TMIMATA_TOXOU = 12  # ανάλυση σχεδίασης του τόξου κάθε λοξού πατήματος, χωρίς πηγή (ΠΑΡ-01, #366)


@dataclass(frozen=True)
class AktinaLopou:
    """Μέση ακτίνα λοξού σκαλιού στον κόσμο: φορά προς τα έξω, φορά ανόδου και μήκος ως το περίγραμμα."""

    arithmos: int
    exo: tuple[float, float]  # από το κέντρο στροφής προς το εξωτερικό
    anodos: tuple[float, float]  # φορά ανόδου πάνω στο λοξό
    mikos: float  # από το κέντρο στροφής ως το περίγραμμα, m


@dataclass(frozen=True)
class DiataxiGammaLopa:
    rixtia: int  # συνολικά
    a: int  # ευθέα πατήματα πρώτου σκέλους
    n_lopa: int  # λοξά σκαλιά
    b: int  # ευθέα πατήματα δεύτερου σκέλους
    ypsos: float
    patima: float  # ευθέα πατήματα
    r_esoteriko: float  # εσωτερική ακτίνα λοξών (στύλος), m
    patima_lopon: float  # πάτημα λοξών στα 0,60 από την εσωτερική πλευρά, m
    patimata: tuple[Patima, ...]  # 1 … N−1
    skalia: tuple[Skalopati, ...]
    kentro: tuple[float, float] = (0.0, 0.0)  # κέντρο στροφής (εσωτερική γωνία του Γ) στον κόσμο
    aktines: tuple[AktinaLopou, ...] = ()


@dataclass(frozen=True)
class LysiGammaLopa:
    diataxi: DiataxiGammaLopa | None
    eidopoiisi: str | None


def _kalyteri(
    ypsos: float, n_lopa: int, lx: float, ly: float, w_min: float, kanones: Kanones
) -> tuple[float, int, int, int, float, float, float] | None:
    """Επιστρέφει (βαθμός, N, a, b, h, g, r) για το καλύτερο πλήθος ριχτιών και μοίρασμα σε σκέλη."""
    theta = math.radians(90.0) / n_lopa
    kalyteri: tuple[float, int, int, int, float, float, float] | None = None
    n_min = max(n_lopa + 3, -int(-ypsos // kanones.ypsos_max))
    for n_rix in range(n_min, int(ypsos // kanones.ypsos_min) + 1):
        h = ypsos / n_rix
        if not kanones.ypsos_min <= h <= kanones.ypsos_max:
            continue
        g_lo = max(kanones.patima_min, kanones.diplo_ypsos_synolo_min - 2 * h)
        g_hi = kanones.diplo_ypsos_synolo_max - 2 * h
        dia = diapason_aktinas(ypsos=h, n=n_lopa, gonia_moires=90.0, kanones=kanones)
        if g_lo > g_hi or dia is None:
            continue
        r_hi = min(dia.megisti, w_min - kanones.patima_apo_esoterikh)  # η γραμμή βάδισης μένει μέσα στο τετράγωνο
        if r_hi < dia.elaxisti:
            continue
        r_ideal = (kanones.stoxos_synolo - 2 * h) / theta - kanones.patima_apo_esoterikh
        r = min(r_hi, max(dia.elaxisti, r_ideal))
        pl = (r + kanones.patima_apo_esoterikh) * theta
        for a in range(1, n_rix - n_lopa - 1):
            b = n_rix - 1 - n_lopa - a
            if b < 1:
                continue
            g_max = min(g_hi, lx / a, ly / b)
            if g_max < g_lo:
                continue
            g = min(g_max, max(g_lo, kanones.stoxos_synolo - 2 * h))
            vathmos = abs(2 * h + g - kanones.stoxos_synolo) + abs(2 * h + pl - kanones.stoxos_synolo)
            if kalyteri is None or vathmos < kalyteri[0] - 1e-12:
                kalyteri = (vathmos, n_rix, a, b, h, g, r)
    return kalyteri


def _tomeas(
    kentro: tuple[float, float], r: float, f0: float, f1: float, w2: float, w1: float, tmimata: int
) -> tuple[tuple[float, float], ...]:
    """Λοξό σκαλί: δακτυλιοειδής τομέας (ακτίνες r … μεγάλη) από γωνία f0 σε f1, κομμένος στο τετράγωνο w2 × w1."""
    cx, cy = kentro
    big = 2 * math.hypot(w1, w2)
    arc = [f0 + (f1 - f0) * k / tmimata for k in range(tmimata + 1)]
    inner = [(cx + r * math.cos(f), cy + r * math.sin(f)) for f in arc] if r > 0 else [kentro]
    outer = [(cx + big * math.cos(f), cy + big * math.sin(f)) for f in reversed(arc)]
    sector = Polygon(inner + outer)
    kommeno = sector.intersection(box(0.0, 0.0, w2, w1))
    if isinstance(kommeno, MultiPolygon):
        kommeno = max(kommeno.geoms, key=lambda p: p.area)
    return tuple((x, y) for x, y in list(kommeno.exterior.coords)[:-1])


def _patimata(
    w1: float, w2: float, a: int, n_lopa: int, b: int, g: float, r: float, tmimata: int
) -> list[tuple[int, tuple[tuple[float, float], ...]]]:
    """Πατήματα στο κανονικό σύστημα: πρώτο σκέλος κατά +x από τη γωνία (w2, w1), δεύτερο κατά +y."""
    orth: list[tuple[int, tuple[tuple[float, float], ...]]] = []
    for i in range(1, a + 1):
        x0 = w2 + (a - i) * g
        orth.append((i, ((x0, 0.0), (x0 + g, 0.0), (x0 + g, w1), (x0, w1))))
    theta = math.pi / 2 / n_lopa
    for j in range(n_lopa):
        orth.append(
            (a + 1 + j, _tomeas((w2, w1), r, -math.pi / 2 - j * theta, -math.pi / 2 - (j + 1) * theta, w2, w1, tmimata))
        )
    for m in range(1, b + 1):
        y0 = w1 + (m - 1) * g
        orth.append((a + n_lopa + m, ((0.0, y0), (w2, y0), (w2, y0 + g), (0.0, y0 + g))))
    return orth


def lyse_gamma_lopa(
    perigramma: Perigramma,
    ypsos_orofou: float,
    n_lopa: int | None = None,
    kanones: Kanones = KANONES,
    *,
    tmimata_toxou: int = TMIMATA_TOXOU,
) -> LysiGammaLopa:
    """Σκάλα Γ με λοξά σκαλιά στη γωνία. `n_lopa=None`: δοκιμάζει 3, 4, 2 λοξά και κρατά την καλύτερη λύση.

    `tmimata_toxou`: ευθύγραμμα τμήματα του τόξου κάθε λοξού πατήματος (μόνο ανάλυση σχεδίασης).
    """
    if tmimata_toxou < 1:
        raise ValueError("tmimata_toxou ≥ 1")
    if ypsos_orofou <= 0:
        raise ValueError("ypsos_orofou πρέπει να είναι θετικό")
    if n_lopa is not None and n_lopa < 1:
        raise ValueError("n_lopa ≥ 1")
    g = _gamma(perigramma)
    if min(g.wx, g.wy) < kanones.platos_min:
        return LysiGammaLopa(
            None,
            f"το πλάτος {min(g.wx, g.wy):.3f} m ενός βραχίονα είναι μικρότερο από το ελάχιστο {kanones.platos_min} m",
        )
    epiloges = []
    for k, n in enumerate((n_lopa,) if n_lopa is not None else (3, 4, 2)):
        for foros, (lx, ly) in enumerate(((g.lx, g.ly), (g.ly, g.lx))):
            lysi = _kalyteri(ypsos_orofou, n, lx, ly, min(g.wx, g.wy), kanones)
            if lysi is not None:
                epiloges.append((lysi[0], k, foros, n, lysi))
    if not epiloges:
        return LysiGammaLopa(
            None,
            f"η σκάλα Γ με λοξά σκαλιά δεν χωράει στο περίγραμμα που έδωσε ο μηχανικός: βραχίονες {g.lx:.3f} m και "
            f"{g.ly:.3f} m (πλάτη {g.wx:.3f} / {g.wy:.3f} m) για ύψος {ypsos_orofou:.3f} m",
        )
    _v, _k, foros, n, (_b, n_rix, a, b, h, gp, r) = min(epiloges, key=lambda e: (e[0], e[1], e[2]))
    w1, w2 = (g.wx, g.wy) if foros == 0 else (g.wy, g.wx)
    (ox, oy), ex, ey = g.pros_kosmo

    def se_kosmo(x: float, y: float) -> tuple[float, float]:
        if foros == 1:  # αντιστροφή x↔y
            x, y = y, x
        return (ox + x * ex[0] + y * ey[0], oy + x * ex[1] + y * ey[1])

    patimata = [
        Patima(arithmos, tuple(se_kosmo(x, y) for x, y in gonies), 0.0)
        for arithmos, gonies in _patimata(w1, w2, a, n, b, gp, r, tmimata_toxou)
    ]
    theta = math.pi / 2 / n
    kentro = se_kosmo(w2, w1)
    aktines = []
    for j in range(n):
        f = -math.pi / 2 - (j + 0.5) * theta
        c, sn = math.cos(f), math.sin(f)
        exo = se_kosmo(w2 + c, w1 + sn)
        anodos = se_kosmo(w2 + sn, w1 - c)  # η γωνία μειώνεται: εφαπτομένη (sin φ, −cos φ)
        aktines.append(
            AktinaLopou(
                a + 1 + j,
                (exo[0] - kentro[0], exo[1] - kentro[1]),
                (anodos[0] - kentro[0], anodos[1] - kentro[1]),
                min(w2 / abs(c) if c else math.inf, w1 / abs(sn) if sn else math.inf),
            )
        )
    pl = (r + kanones.patima_apo_esoterikh) * theta
    skalia = tuple(
        [Skalopati(h, gp)] * a + [Skalopati(h, pl, r * theta)] * n + [Skalopati(h, gp)] * b,
    )
    apaitise_entaxei(list(skalia), kanones)
    return LysiGammaLopa(
        DiataxiGammaLopa(n_rix, a, n, b, h, gp, r, pl, tuple(patimata), skalia, kentro, tuple(aktines)), None
    )
