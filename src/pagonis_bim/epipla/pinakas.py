"""ΕΠΙΠ-01: ο ΕΝΑΣ πίνακας αντιστοίχισης block του DXF → κλάση / τύπος IFC 4.3 (όπως ο πίνακας layers του ΤΟΜ-02).

Το όνομα του block κανονικοποιείται (κεφαλαία, χωρίς τόνους, μόνο γράμματα και ψηφία) και η ΠΡΩΤΗ γραμμή με κλειδί
που περιέχεται σε αυτό κερδίζει: οι ειδικές γραμμές (είδη υγιεινής, κουζίνα) μπαίνουν πριν από τις γενικές. Block
χωρίς γραμμή ⇒ «άγνωστο» στην αναφορά, ποτέ σιωπηλά. Νέα γραμμή = PR με τεστ (tests/test_epipla.py).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Grammi:
    kodikos: str
    kleidia: tuple[str, ...]
    klasi: str
    typos: str
    object_type: str | None
    ypsos_m: float  # σχηματικό ύψος του κουτιού (προμελέτη)


PINAKAS: tuple[Grammi, ...] = (
    # το έπιπλο που φέρει τον νιπτήρα είναι έπιπλο, όχι είδος υγιεινής: πριν από τη γραμμή του νιπτήρα
    Grammi(
        "epiplo_niptira",
        ("ΕΠΙΠΛΟΝΙΠΤΗΡ", "EPIPLONIPTIR", "VANITY"),
        "IfcFurniture",
        "USERDEFINED",
        "Έπιπλο νιπτήρα",
        0.82,
    ),
    Grammi("neroxytis", ("ΝΕΡΟΧΥΤ", "NEROXYT", "SINK"), "IfcSanitaryTerminal", "SINK", None, 0.90),
    Grammi("niptiras", ("ΝΙΠΤΗΡ", "NIPTIR", "WASHBASIN", "LAVABO"), "IfcSanitaryTerminal", "WASHHANDBASIN", None, 0.85),
    Grammi("lekani", ("ΛΕΚΑΝ", "LEKAN", "TOILET", "WC"), "IfcSanitaryTerminal", "TOILETPAN", None, 0.40),
    Grammi("mpinte", ("ΜΠΙΝΤΕ", "MPINTE", "BIDET"), "IfcSanitaryTerminal", "BIDET", None, 0.40),
    Grammi("ntouziera", ("ΝΤΟΥΖ", "NTOUZ", "SHOWER"), "IfcSanitaryTerminal", "SHOWER", None, 0.10),
    Grammi("mpaniera", ("ΜΠΑΝΙΕΡ", "MPANIER", "BATHTUB"), "IfcSanitaryTerminal", "BATH", None, 0.55),
    Grammi("kouzina", ("ΚΟΥΖΙΝ", "KOUZIN", "KITCHEN"), "IfcFurniture", "USERDEFINED", "Κουζίνα", 0.90),
    Grammi("krevati", ("ΚΡΕΒΑΤ", "KREVAT", "BED"), "IfcFurniture", "BED", None, 0.50),
    Grammi("ntoulapa", ("ΝΤΟΥΛΑΠ", "NTOULAP", "WARDROBE"), "IfcFurniture", "USERDEFINED", "Ντουλάπα", 2.40),
    Grammi("kanapes", ("ΚΑΝΑΠΕ", "KANAPE", "SOFA"), "IfcFurniture", "SOFA", None, 0.85),
    Grammi("trapezi", ("ΤΡΑΠΕΖ", "TRAPEZ", "TABLE"), "IfcFurniture", "TABLE", None, 0.75),
    Grammi("karekla", ("ΚΑΡΕΚΛ", "KAREKL", "CHAIR"), "IfcFurniture", "CHAIR", None, 0.90),
    Grammi("grafeio", ("ΓΡΑΦΕΙ", "GRAFEI", "DESK"), "IfcFurniture", "DESK", None, 0.75),
)

# προτεινόμενα φρεάτια: layer ή block που περιέχει ένα από αυτά (π.χ. «ΦΡΕΑΤΙΟ_ΣΤ-Λ3»)
FREATIO: tuple[str, ...] = ("ΦΡΕΑΤ", "FREAT", "SHAFT")


def kanoniko(onoma: str) -> str:
    """Κεφαλαία, χωρίς τόνους / διαλυτικά, μόνο γράμματα και ψηφία."""
    xoris = "".join(c for c in unicodedata.normalize("NFD", onoma) if not unicodedata.combining(c))
    return "".join(c for c in xoris.upper() if c.isalnum())


# ολόκληρες αγγλικές λέξεις: ταιριάζουν μόνο ως ξεχωριστή λέξη του ονόματος (BED ≠ BEDSIDE, CHAIR ≠ ARMCHAIR)·
# τα ελληνικά / λατινογραφημένα θέματα (ΝΕΡΟΧΥΤ, KREVAT…) ταιριάζουν ως υποσυμβολοσειρά
ANGLIKES_LEXEIS: frozenset[str] = frozenset(
    {
        "SINK", "WASHBASIN", "LAVABO", "TOILET", "WC", "BIDET", "SHOWER", "BATHTUB", "KITCHEN", "VANITY",
        "BED", "WARDROBE", "SOFA", "TABLE", "CHAIR", "DESK", "SHAFT",
    }
)  # fmt: skip


def _lexeis(onoma: str) -> set[str]:
    xoris = "".join(c for c in unicodedata.normalize("NFD", onoma) if not unicodedata.combining(c))
    return {w.upper() for w in re.findall(r"[^\W\d_]+", xoris)}


def _tairiazei(kleidi: str, kanoniki: str, lexeis: set[str]) -> bool:
    return kleidi in lexeis if kleidi in ANGLIKES_LEXEIS else kleidi in kanoniki


def vres(onoma: str) -> Grammi | None:
    k, lx = kanoniko(onoma), _lexeis(onoma)
    return next((g for g in PINAKAS if any(_tairiazei(kl, k, lx) for kl in g.kleidia)), None)


def einai_freatio(onoma: str) -> bool:
    k, lx = kanoniko(onoma), _lexeis(onoma)
    return any(_tairiazei(kl, k, lx) for kl in FREATIO)
