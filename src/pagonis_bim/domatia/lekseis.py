"""Λέξεις-κλειδιά ονομάτων χώρων και η ΜΙΑ σύγκριση κειμένου χωρίς τόνους (ΔΩΜ-03, ΠΡΟΣΒ-01).

Λεξιλόγιο ονομάτων χώρων του γραφείου, χωρίς πηγή."""

from __future__ import annotations

import unicodedata

# Υγροί χώροι (στεγάνωση): λουτρό, WC, μπάνιο, τουαλέτα, ντους (απόφαση συντονιστή, χωρίς πηγή στο repo).
# Το σκέτο «ΔΩΜΑΤΙΟ», το «ΥΠΝΟΔΩΜΑΤΙΟ» και η «ΚΟΥΖΙΝΑ» ΔΕΝ είναι υγροί χώροι.
YGRA = ("ΛΟΥΤΡΟ", "WC", "ΜΠΑΝΙΟ", "ΤΟΥΑΛΕΤΑ", "ΝΤΟΥΣ")


def kleidi(keimeno: str) -> str:
    """Κείμενο για σύγκριση: χωρίς τόνους, χωρίς κενά στις άκρες, πεζά."""
    return "".join(c for c in unicodedata.normalize("NFD", keimeno.strip()) if not unicodedata.combining(c)).casefold()


def exei(onoma: str, lekseis: tuple[str, ...]) -> bool:
    """Περιέχει το όνομα κάποια από τις λέξεις (ή ρίζες), χωρίς διάκριση τόνων και κεφαλαίων."""
    k = kleidi(onoma)
    return any(kleidi(x) in k for x in lekseis)
