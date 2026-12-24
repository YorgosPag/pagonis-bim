"""Λύτης ευθέος σκέλους: το περίγραμμα (μήκος × πλάτος) είναι δεδομένο, δεν μεγαλώνει ποτέ."""

from __future__ import annotations

from dataclasses import dataclass

from .kanonismos import KANONES, Kanones, Skalopati, apaitise_entaxei

_IDEAL_SYNOLO = 0.63  # μέσο του 2Υ+Π 0,60–0,66


@dataclass(frozen=True)
class Diataxi:
    rixtia: int
    ypsos: float
    patima: float
    mikos_skalas: float  # (ρίχτια − 1) πατήματα
    skalia: tuple[Skalopati, ...]


@dataclass(frozen=True)
class Lysi:
    diataxi: Diataxi | None
    ypologismeno_mikos_elaxisto: float | None  # μικρότερο μήκος που θα χωρούσε σκέλος, αν δεν υπάρχει λύση
    eidopoiisi: str | None


def lyse(*, ypsos_orofou: float, mikos: float, platos: float, kanones: Kanones = KANONES) -> Lysi:
    """Ευθύ σκέλος από `ypsos_orofou` (δάπεδο σε δάπεδο, m) μέσα σε `mikos` × `platos`.

    Δοκιμάζει κάθε αριθμό ριχτιών με ύψος μέσα στα όρια, παίρνει το πάτημα που ταιριάζει στο 2Υ+Π και χωράει στο μήκος
    και διαλέγει τη λύση με 2Υ+Π κοντά στο 0,63. Αν δεν χωράει, δίνει ειδοποίηση με το μήκος που λείπει (ποτέ
    μεγαλύτερο περίγραμμα ως λύση).
    """
    if min(ypsos_orofou, mikos, platos) <= 0:
        raise ValueError("ypsos_orofou, mikos και platos πρέπει να είναι θετικά")
    if platos < kanones.platos_min:
        return Lysi(None, None, f"το πλάτος {platos:.3f} m είναι μικρότερο από το ελάχιστο {kanones.platos_min} m")
    n_min = max(2, -int(-ypsos_orofou // kanones.ypsos_max))
    n_max = int(ypsos_orofou // kanones.ypsos_min)
    ypoloipo_mikos: float | None = None
    kalyteri: tuple[float, Diataxi] | None = None
    for n in range(n_min, n_max + 1):
        h = ypsos_orofou / n
        if not kanones.ypsos_min <= h <= kanones.ypsos_max:
            continue
        g_lo = max(kanones.patima_min, kanones.diplo_ypsos_synolo_min - 2 * h)
        g_hi = kanones.diplo_ypsos_synolo_max - 2 * h
        if g_lo > g_hi:
            continue
        mikos_lo = (n - 1) * g_lo
        ypoloipo_mikos = mikos_lo if ypoloipo_mikos is None else min(ypoloipo_mikos, mikos_lo)
        if mikos_lo > mikos:
            continue
        g = min(g_hi, mikos / (n - 1), max(g_lo, _IDEAL_SYNOLO - 2 * h))
        d = Diataxi(n, h, g, (n - 1) * g, tuple(Skalopati(h, g) for _ in range(n)))
        vathmos = abs(2 * h + g - _IDEAL_SYNOLO)
        if kalyteri is None or vathmos < kalyteri[0]:
            kalyteri = (vathmos, d)
    if kalyteri is not None:
        apaitise_entaxei(list(kalyteri[1].skalia), kanones)
        return Lysi(kalyteri[1], None, None)
    if ypoloipo_mikos is None:
        return Lysi(None, None, "δεν υπάρχει αριθμός ριχτιών που να τηρεί ύψος και 2Υ+Π για αυτό το ύψος ορόφου")
    return Lysi(
        None,
        ypoloipo_mikos,
        f"η σκάλα δεν χωράει στο περίγραμμα που έδωσε ο μηχανικός: μήκος {mikos:.3f} m, χρειάζονται τουλάχιστον "
        f"{ypoloipo_mikos:.3f} m (λείπουν {ypoloipo_mikos - mikos:.3f} m) για ευθύ σκέλος",
    )
