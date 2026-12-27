"""Κατηγορία χρήσης δωματίου από το όνομά του (ΧΩΡ-01 φάση α, #241).

Καθαρή συνάρτηση, χωρίς IFC: `katigoria(onoma)` → (κατηγορία, υγρός χώρος). Η κατηγορία πάει στο
`Pset_SpaceCommon.Category` (φάση β). Κλειστή λίστα· ό,τι δεν αναγνωρίζεται γίνεται `ΛΟΙΠΑ` και το
επιστρέφει η `agnosta()` για την αναφορά, χωρίς εικασίες. Η σημαία «υγρός χώρος» έρχεται από τη σταθερά
`YGRA` του `lekseis.py` (μία πηγή, όχι αντίγραφο).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from .lekseis import YGRA

DIAMONI = "ΔΙΑΜΟΝΗ"
YPNODOMATIO = "ΥΠΝΟΔΩΜΑΤΙΟ"
LOUTRO = "ΛΟΥΤΡΟ/WC"
KOUZINA = "ΚΟΥΖΙΝΑ"
KYKLOFORIA = "ΚΥΚΛΟΦΟΡΙΑ"
APOTHIKI = "ΑΠΟΘΗΚΗ"
LOIPA = "ΛΟΙΠΑ"

KATIGORIES = (DIAMONI, YPNODOMATIO, LOUTRO, KOUZINA, KYKLOFORIA, APOTHIKI, LOIPA)

# Σειρά σημαντική: το πρώτο που ταιριάζει κερδίζει («ΥΠΝΟΔΩΜΑΤΙΟ» πριν από «ΔΩΜΑΤΙΟ»,
# «ΚΟΥΖΙΝΑ – ΣΑΛΟΝΙ» = κουζίνα με ανοιχτή κάτοψη). Προεπιλογή της παραμέτρου `oroi` (ΠΑΡ-01, #366)·
# λεξιλόγιο ονομάτων χώρων του γραφείου, χωρίς πηγή.
Oroi = tuple[tuple[str, tuple[str, ...]], ...]
OROI: tuple[tuple[str, tuple[str, ...]], ...] = (
    (YPNODOMATIO, ("ΥΠΝΟ",)),
    (LOUTRO, YGRA),  # μία πηγή με τη σημαία «υγρός χώρος» (και το ΝΤΟΥΣ, #366)
    (KOUZINA, ("ΚΟΥΖΙΝΑ",)),
    (DIAMONI, ("ΣΑΛΟΝΙ", "ΤΡΑΠΕΖΑΡΙΑ", "ΣΑΛΟΤΡΑΠΕΖΑΡΙΑ", "ΔΙΑΜΟΝΗ", "ΓΡΑΦΕΙΟ")),
    (KYKLOFORIA, ("ΔΙΑΔΡΟΜΟΣ", "ΧΩΛ", "ΕΙΣΟΔΟΣ", "ΥΠΟΔΟΧΗ")),
    (APOTHIKI, ("ΑΠΟΘΗΚΗ", "ΑΠΟΘΗΚΕΥΣΗ", "ΛΕΒΗΤΟΣΤΕΓΗ")),
    (YPNODOMATIO, ("ΔΩΜΑΤΙΟ",)),  # σκέτο «ΔΩΜΑΤΙΟ» = χώρος ύπνου/διαμονής· τελευταίο, να μην κλέβει άλλα ονόματα
)


def _kanonika(onoma: str) -> str:
    """Κεφαλαία χωρίς τόνους (και χωρίς τελικό ς → σ δεν χρειάζεται: τα κλειδιά είναι ρίζες)."""
    d = unicodedata.normalize("NFD", onoma.strip().upper())
    return "".join(c for c in d if not unicodedata.combining(c))


def _elegxe_orous(oroi: Oroi) -> None:
    agnostes = sorted({kat for kat, _ in oroi} - set(KATIGORIES))
    if agnostes:
        raise ValueError(f"άγνωστη κατηγορία {agnostes}: επιτρέπονται μόνο οι KATIGORIES {KATIGORIES}")


def _eidos(onoma: str, oroi: Oroi) -> str:
    k = _kanonika(onoma)
    for kat, lexeis in oroi:
        if any(_kanonika(x) in k for x in lexeis):
            return kat
    return LOIPA


def einai_ygro(onoma: str) -> bool:
    k = _kanonika(onoma)
    return any(_kanonika(y) in k for y in YGRA)


# Εξωτερικοί χώροι (IsExternal = True): ρίζες χωρίς τόνους· το «ΔΩΜΑ» (δώμα) μόνο ως ολόκληρη λέξη, γιατί
# αλλιώς ταιριάζει στο «ΔΩΜΑΤΙΟ».
_EXOTERIKA = ("ΕΞΩΣΤ", "ΜΠΑΛΚΟΝ", "ΗΜΙΥΠΑΙΘΡ", "ΤΕΡΑΣΑ", "ΒΕΡΑΝΤΑ")
_EXOTERIKES_LEXEIS = ("ΔΩΜΑ",)
# μόνο ως πρώτη λέξη: η «ΑΠΟΘΗΚΗ ΤΑΡΑΤΣΑΣ» και το «ΚΛΙΜΑΚΟΣΤΑΣΙΟ ΤΑΡΑΤΣΑΣ» είναι κλειστοί χώροι
_EXOTERIKES_PROTES = ("ΤΑΡΑΤΣΑ",)


def einai_exoterikos(onoma: str | None) -> bool:
    """Ημιυπαίθριος, εξώστης, δώμα (κατά το όνομα) → αληθές· κάθε άλλο ή κενό όνομα → ψευδές."""
    if not onoma or not onoma.strip():
        return False
    k = _kanonika(onoma)
    lexeis = [x for x in re.split(r"[^A-ZΑ-Ω0-9]+", k) if x]
    return (
        any(r in k for r in _EXOTERIKA)
        or any(w in lexeis for w in _EXOTERIKES_LEXEIS)
        or lexeis[:1] == [*_EXOTERIKES_PROTES]
    )


def katigoria(onoma: str | None, *, oroi: Oroi = OROI) -> tuple[str, bool]:
    """(κατηγορία από τη `KATIGORIES`, υγρός χώρος). Κενό ή άγνωστο όνομα → («ΛΟΙΠΑ», ψευδές).

    `oroi`: (κατηγορία, λέξεις-κλειδιά) με σειρά προτεραιότητας· προεπιλογή `OROI`.
    """
    _elegxe_orous(oroi)
    if not onoma or not onoma.strip():
        return LOIPA, False
    return _eidos(onoma, oroi), einai_ygro(onoma)


def agnosta(onomata: Iterable[str | None], *, oroi: Oroi = OROI) -> list[str]:
    """Τα ονόματα που έπεσαν στα `ΛΟΙΠΑ` (μοναδικά, ταξινομημένα), για την αναφορά."""
    return sorted({o.strip() for o in onomata if o and o.strip() and katigoria(o, oroi=oroi)[0] == LOIPA})
