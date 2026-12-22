"""Λοξά σκαλιά (στροφή με βεντάλια γύρω από κέντρο): έλεγχος κατά τον πίνακα τύπου ΙΙΙ, ΦΕΚ Β΄ 3985/2023, σελ. 41037.

Μοντέλο: κάθε λοξό σκαλί είναι κυκλικός τομέας γωνίας θ = γωνία_στροφής / n με κέντρο στη γωνία της στροφής·
η εσωτερική πλευρά έχει ακτίνα `r_esoteriko` (0 = κορυφή χωρίς πλάτος). Πάτημα στην εσωτερική πλευρά = r·θ,
πάτημα στα 0,60 m από αυτήν = (r + 0,60)·θ (τόξο).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .kanonismos import KANONES, Kanones, Skalopati


@dataclass(frozen=True)
class DiapasonAktinas:
    elaxisti: float  # μικρότερη εσωτερική ακτίνα που τηρεί τα κάτω όρια (m)
    megisti: float  # μεγαλύτερη που τηρεί το 2Υ+Π ≤ ανώτατο (m)


def skalopatia_lopon(
    *, ypsos: float, n: int, gonia_moires: float, r_esoteriko: float, kanones: Kanones = KANONES
) -> list[Skalopati]:
    """Τα `n` λοξά σκαλιά μιας στροφής `gonia_moires` (π.χ. 90) με εσωτερική ακτίνα `r_esoteriko` (m)."""
    if n < 1 or ypsos <= 0 or not 0 < gonia_moires <= 180 or r_esoteriko < 0:
        raise ValueError("n ≥ 1, ypsos > 0, 0 < gonia ≤ 180°, r_esoteriko ≥ 0")
    theta = math.radians(gonia_moires) / n
    patima = (r_esoteriko + kanones.patima_apo_esoterikh) * theta
    return [Skalopati(ypsos, patima, r_esoteriko * theta) for _ in range(n)]


def diapason_aktinas(
    *, ypsos: float, n: int, gonia_moires: float, kanones: Kanones = KANONES
) -> DiapasonAktinas | None:
    """Εσωτερικές ακτίνες που τηρούν πάτημα, εσωτερικό πάτημα και 2Υ+Π για `n` λοξά σκαλιά· `None` αν καμία."""
    if n < 1 or ypsos <= 0 or not 0 < gonia_moires <= 180:
        raise ValueError("n ≥ 1, ypsos > 0, 0 < gonia ≤ 180°")
    theta = math.radians(gonia_moires) / n
    d = kanones.patima_apo_esoterikh
    r_min = max(
        kanones.esoteriko_min / theta,
        kanones.patima_min / theta - d,
        (kanones.diplo_ypsos_synolo_min - 2 * ypsos) / theta - d,
        0.0,
    )
    r_max = (kanones.diplo_ypsos_synolo_max - 2 * ypsos) / theta - d
    return DiapasonAktinas(r_min, r_max) if r_min <= r_max else None
