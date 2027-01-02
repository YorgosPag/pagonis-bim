"""Στρογγυλοποίηση μεριδίων με άθροισμα ακριβώς N: μέθοδος μεγαλύτερου υπολοίπου (Hamilton).

Μοιράζονται ακέραιες μονάδες. Με δεκαδικά ψηφία δ η μονάδα είναι το 1/10^δ, άρα μοιράζονται N · 10^δ μονάδες.

Όλα γίνονται με κλάσματα (`Fraction`), ώστε η σύγκριση των υπολοίπων και η ισοβαθμία να μην εξαρτώνται από
σφάλματα κινητής υποδιαστολής.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Meridio:
    varos: Fraction
    akrives: Fraction  # N · W / ΣW, χωρίς στρογγυλοποίηση
    akeraio: int  # το ακέραιο μέρος
    ypoloipo: Fraction  # το δεκαδικό μέρος
    teliko: int  # ακέραιο, συν ένα αν πήρε μονάδα από τη μοιρασιά των υπολοίπων


def monades(n: int, dekadika: int) -> int:
    """Πόσες ακέραιες μονάδες μοιράζονται για σύνολο `n` με τόσα δεκαδικά ψηφία."""
    return n * int(10**dekadika)


def se_meridio(plithos: int, dekadika: int) -> int | float:
    """Ακέραιες μονάδες → μερίδιο. Χωρίς δεκαδικά μένει ακέραιος· αλλιώς ο πλησιέστερος float (45,3 → 45.3)."""
    return plithos if dekadika == 0 else plithos / monades(1, dekadika)


def grafi(meridio: int | float, dekadika: int) -> str:
    """Μερίδιο με σταθερά δεκαδικά και ελληνική υποδιαστολή: 45.3 → «45,30»."""
    return f"{meridio:.{dekadika}f}".replace(".", ",")


def megalytero_ypoloipo(vari: Mapping[str, Fraction], n: int) -> dict[str, Meridio]:
    """Μοιράζει `n` μονάδες ανάλογα με τα βάρη. Ισοβαθμία υπολοίπων: αύξουσα αλφαβητική σειρά κωδικού.

    Μηδενικό βάρος παίρνει πάντα 0. ValueError για κενό πίνακα, αρνητικό βάρος, μηδενικό άθροισμα ή n < 1.
    """
    if n < 1:
        raise ValueError(f"το σύνολο των μεριδίων πρέπει να είναι θετικός ακέραιος, όχι {n}")
    if not vari:
        raise ValueError("κανένα βάρος: δεν υπάρχει ιδιοκτησία για να πάρει χιλιοστά")
    arnitika = sorted(k for k, w in vari.items() if w < 0)
    if arnitika:
        raise ValueError(f"αρνητικό βάρος: {', '.join(arnitika)}")
    synolo = sum(vari.values(), Fraction(0))
    if synolo == 0:
        raise ValueError("όλα τα βάρη είναι μηδέν: τα χιλιοστά δεν ορίζονται")
    akrivi = {k: n * w / synolo for k, w in vari.items()}
    akeraia = {k: a.numerator // a.denominator for k, a in akrivi.items()}
    leipoun = n - sum(akeraia.values())
    seira = sorted(vari, key=lambda k: (akeraia[k] - akrivi[k], k))
    pairnoun = set(seira[:leipoun])  # όσα λείπουν είναι πάντα λιγότερα από τα μη μηδενικά υπόλοιπα
    return {
        k: Meridio(vari[k], akrivi[k], akeraia[k], akrivi[k] - akeraia[k], akeraia[k] + (k in pairnoun)) for k in vari
    }
