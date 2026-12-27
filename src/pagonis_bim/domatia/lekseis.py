"""Λέξεις-κλειδιά ονομάτων χώρων και η ΜΙΑ σύγκριση κειμένου χωρίς τόνους (ΔΩΜ-03, ΠΡΟΣΒ-01).

Λεξιλόγιο ονομάτων χώρων του γραφείου, χωρίς πηγή."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

# Υγροί χώροι (στεγάνωση): λουτρό, WC, μπάνιο, τουαλέτα, ντους (απόφαση συντονιστή, χωρίς πηγή στο repo).
# Το σκέτο «ΔΩΜΑΤΙΟ», το «ΥΠΝΟΔΩΜΑΤΙΟ» και η «ΚΟΥΖΙΝΑ» ΔΕΝ είναι υγροί χώροι.
YGRA = ("ΛΟΥΤΡΟ", "WC", "ΜΠΑΝΙΟ", "ΤΟΥΑΛΕΤΑ", "ΝΤΟΥΣ")
YPNOS = ("ΥΠΝΟ", "ΔΩΜΑΤΙΟ")

# Ρόλοι χώρων στον έλεγχο πρόσβασης: (ρίζες του ρόλου, λέξεις που επιτρέπονται δίπλα τους). Μια λέξη που δεν είναι
# εδώ ακυρώνει τον ρόλο: «ΑΠΟΘΗΚΗ ΦΡΕΑΤΙΟΥ» δεν είναι φρεάτιο, «ΣΑΛΟΝΙ ΕΙΣΟΔΟΣ» δεν είναι κοινόχρηστος.
# «$» στο τέλος = ολόκληρη λέξη: το «ΔΩΜΑ» (δώμα) δεν ταιριάζει στο «ΔΩΜΑΤΙΟ».
Rolos = tuple[tuple[str, ...], tuple[str, ...]]
FREATIO: Rolos = (
    ("ΦΡΕΑΤ",),
    ("ΑΕΡΙΣΜ", "ΕΞΑΕΡΙΣΜ", "ΦΩΤΙΣΜ", "ΑΝΕΛΚΥΣΤ", "ΑΣΑΝΣΕΡ", "ΚΑΠΝΟΔΟΧ", "ΕΓΚΑΤΑΣΤΑΣΕΩΝ", "ΥΔΡΑΥΛΙΚ"),
)
KOINOXRISTOS: Rolos = (
    ("ΚΟΙΝΟΧΡ", "ΚΛΙΜΑΚ", "ΣΚΑΛ", "ΠΛΑΤΥΣΚΑΛ", "ΕΙΣΟΔ", "ΠΡΟΘΑΛ", "ΔΙΑΔΡΟΜ", "ΧΩΛ", "ΧΟΛ$", "HALL"),
    ("ΚΥΡΙ", "ΚΕΝΤΡΙΚ", "ΑΝΕΛΚΥΣΤ", "ΑΣΑΝΣΕΡ", "ΤΑΡΑΤΣΑΣ", "ΔΩΜΑΤΟΣ"),
)
EXOTERIKOS: Rolos = (
    ("ΕΞΩΣΤ", "ΜΠΑΛΚΟΝ", "ΗΜΙΥΠΑΙΘΡ", "ΤΕΡΑΣΑ", "ΒΕΡΑΝΤ", "ΤΑΡΑΤΣ", "ΔΩΜΑ$"),
    ("ΚΟΙΝΟΧΡ", "ΣΤΕΓΑΣΜΕΝ", "ΑΝΟΙΧΤ", "ΑΝΟΙΚΤ", "ΑΚΑΛΥΠΤ"),
)
# κοινόχρηστος ή κλιμακοστάσιο ακόμη και μέσα σε ακίνητο (ο «ΔΙΑΔΡΟΜΟΣ» και το «ΧΩΛ» εκεί είναι του διαμερίσματος)
KOINO_PANTOU = ("ΚΟΙΝΟΧΡ", "ΚΛΙΜΑΚ", "ΣΚΑΛ")
# ολόκληρες λέξεις (όχι ρίζες) που δεν αλλάζουν κανέναν ρόλο
OUDETERES = (
    *("ΚΤΙΡΙΟΥ", "ΚΤΗΡΙΟΥ", "ΠΟΛΥΚΑΤΟΙΚΙΑΣ", "ΟΡΟΦΟΥ", "ΙΣΟΓΕΙΟΥ", "ΥΠΟΓΕΙΟΥ"),
    *("ΚΑΙ", "ΤΟΥ", "ΤΗΣ", "ΧΩΡΟΣ", "ΧΩΡΟΙ", "ΧΩΡΟΥ"),
)


def kleidi(keimeno: str) -> str:
    """Κείμενο για σύγκριση: χωρίς τόνους, χωρίς κενά στις άκρες, πεζά."""
    return "".join(c for c in unicodedata.normalize("NFD", keimeno.strip()) if not unicodedata.combining(c)).casefold()


def exei(onoma: str, lekseis: tuple[str, ...]) -> bool:
    """Περιέχει το όνομα κάποια από τις λέξεις (ή ρίζες), χωρίς διάκριση τόνων και κεφαλαίων. «$» στο τέλος = μόνο ως
    ολόκληρη λέξη: το «ΧΟΛ» δεν ταιριάζει στη «ΣΧΟΛΗ»."""
    k = kleidi(onoma)
    olokliri = {f"{x}$" for x in re.split(r"[\W\d_]+", k) if x}
    return any(kleidi(x) in (olokliri if x.endswith("$") else k) for x in lekseis)


def exei_rolo(keimeno: str, rolos: Rolos) -> bool:
    """Η ΜΙΑ απόφαση για τον ρόλο ενός χώρου: **όλο** το κείμενο της ετικέτας ανήκει στον ρόλο. Κάθε λέξη αρχίζει από
    ρίζα του ρόλου ή είναι επιτρεπτή δίπλα του, και μία τουλάχιστον είναι ρίζα του ρόλου."""
    rizes, epitrepta = (tuple(kleidi(x) for x in r) for r in rolos)
    oudeteres = {kleidi(x) for x in OUDETERES}
    ola = [x for x in re.split(r"[\W\d_]+", kleidi(keimeno).replace(".", "")) if x]
    lexeis = [x for x in ola if len(x) > 1]
    if len(ola) - len(lexeis) > 1:  # ένα μόνο γράμμα είναι αρίθμηση («Α»)· περισσότερα είναι συντομογραφία («W/C»)
        return False
    einai = [x.startswith(rizes) or f"{x}$" in rizes for x in lexeis]
    return any(einai) and all(
        r or x in oudeteres or x.startswith(epitrepta) for x, r in zip(lexeis, einai, strict=True)
    )


def thelei_toixo(etiketes: Iterable[str], ektos_akinitou: bool) -> bool:
    """Κάποια ετικέτα είναι υγρός χώρος, υπνοδωμάτιο ή κοινόχρηστος: χωρίζεται πάντα με τοίχο από τον διπλανό του, άρα
    όπου το μοντέλο δεν έχει τοίχο δεν αποδεικνύεται πέρασμα (ADR-0008)."""
    return any(
        exei(e, (*YGRA, *YPNOS, *KOINO_PANTOU))
        or exei(re.sub(r"[\W_]+", "", e), YGRA)  # «W.C.»
        or (ektos_akinitou and exei_rolo(e, KOINOXRISTOS))
        for e in etiketes
    )
