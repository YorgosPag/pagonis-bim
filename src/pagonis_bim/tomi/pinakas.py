"""ΤΟΜ-02.1: ΕΝΑΣ πίνακας (κλάση IFC + PredefinedType → layer Κ-036) και ένας πίνακας υλικών → γέμισμα.

Ό,τι δεν είναι στον πίνακα δεν πετιέται σιωπηλά: ή είναι στη ρητή λίστα παραλείψεων (με αιτία, μετριέται στο JSON)
ή πάει στο `A-ANNO-UNKN-<κλάση>` και στην αναφορά.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import ifcopenshell.util.element as ue

TOIXOS = "@TOIXOS"  # οικογένεια A-WALL: εξωτερικός / εσωτερικός 25 / εσωτερικός 10 (IsExternal ή πάχος)
MONOSI = "@MONOSI"  # επένδυση: A-WALL-INSL μόνο αν το υλικό είναι μόνωση
KATHETO_TOIXOU = "A-WALL-EXTR"
OLO = "*"

PACHOS_ESOTERIKOU = 0.15  # μέτρα: ως αυτό = A-WALL-INTR (10), πάνω από αυτό = A-WALL-PRTY (25)

# (κλάση IFC, PredefinedType ή «*», layer) — η πρώτη γραμμή που ταιριάζει νικά· τεστ για ΚΑΘΕ γραμμή.
PINAKAS: tuple[tuple[str, str, str], ...] = (
    ("IfcColumn", OLO, "S-COLS"),
    ("IfcWall", "SHEAR", "S-WALL"),
    ("IfcWall", "RETAININGWALL", "S-WALL"),
    ("IfcWall", "PARAPET", "A-FLOR-HRAL"),
    ("IfcWall", "PARTITIONING", "A-WALL-INTR"),
    ("IfcWall", OLO, TOIXOS),
    ("IfcBeam", OLO, "S-BEAM"),
    ("IfcSlab", "ROOF", "A-ROOF"),
    ("IfcSlab", OLO, "S-SLAB"),
    ("IfcRoof", OLO, "A-ROOF"),
    ("IfcRailing", OLO, "A-FLOR-HRAL"),
    ("IfcStair", OLO, "A-FLOR-STRS"),
    ("IfcStairFlight", OLO, "A-FLOR-STRS"),
    ("IfcWindow", OLO, "A-GLAZ"),
    ("IfcDoor", OLO, "A-DOOR"),
    ("IfcCovering", "INSULATION", "A-WALL-INSL"),
    ("IfcCovering", "CLADDING", MONOSI),
    ("IfcCovering", "FLOORING", "A-FLOR-OTLN"),  # NCS: περίγραμμα δαπέδου (ΤΟΜ-02.1β)
)

# στοιχείο που ανήκει (aggregate) σε έναν από αυτούς παίρνει το layer του γονέα (λαμπάδες, κάσα, σκαλιά…)
GONEIS = ("IfcStair", "IfcStairFlight", "IfcWindow", "IfcDoor", "IfcRailing", "IfcRoof")

# ρητή λίστα παραλείψεων (κλάση → αιτία)· πρώτη ταίριαση με is_a
PARALEIPSEIS: tuple[tuple[str, str], ...] = (
    ("IfcDiscreteAccessory", "μικροεξάρτημα (Κ-082 §6)"),
    ("IfcDistributionElement", "εγκατάσταση (όχι αρχιτεκτονική τομή)"),
    ("IfcVirtualElement", "εικονικό στοιχείο (χωρίς σώμα)"),
    ("IfcOpeningElement", "άνοιγμα (αφαιρείται από το στοιχείο)"),
    ("IfcFeatureElement", "στοιχείο γνωρίσματος (όχι σώμα)"),
)

GEMISMA_MAVRO = "mavro"
GEMISMA_GKRI = "gkri"
GEMISMA_XORIS = "xoris"
GEMISMA_AGNOSTO = "agnosto"

# κατηγορία υλικού (IfcMaterial.Category) → γέμισμα. Κλειδί: πεζά ΚΑΙ πρόθεμα του γραφείου πριν το «_».
_MAVRO = {"concrete", "steel", "φερ"}  # ISO 128-3: λεπτές τομές (και χαλύβδινες διατομές) μαύρες
_GKRI = {"block", "brick", "stone", "masonry", "τοιχ"}
_XORIS = {
    "aluminium",
    "aluminum",
    "wood",
    "glass",
    "gypsum",
    "plastic",
    "insulation",
    "μον",
    "μετ",
    "κουφ",
    "δαπ",
    "λιθ",
    "υαλ",
    "υδρ",
    "θυρ",
    "φωτ",
}
GEMISMA_LAYER_GKRI = "A-WALL-PATT"
YLIKA_MONOSIS = {"insulation", "μον"}


@dataclass(frozen=True)
class Katigoria:
    """Αποτέλεσμα ταξινόμησης στοιχείου: layer (ή σύμβολο @…), ή παράλειψη με αιτία, ή άγνωστο."""

    layer: str | None = None
    paraleipsi: str | None = None
    agnosto: str | None = None


def _typos(e: Any) -> str | None:
    t = ue.get_predefined_type(e)
    return str(t) if t else None


def _taxinomisi_pinaka(e: Any) -> str | None:
    t = _typos(e)
    for klasi, typos, layer in PINAKAS:
        if e.is_a(klasi) and typos in (OLO, t):
            return layer
    return None


def taxinomisi(e: Any) -> Katigoria:
    for klasi, aitia in PARALEIPSEIS:
        if e.is_a(klasi):
            return Katigoria(paraleipsi=aitia)
    goneas = ue.get_aggregate(e)
    while goneas is not None:
        if goneas.is_a() in GONEIS:
            return taxinomisi(goneas)
        goneas = ue.get_aggregate(goneas)
    layer = _taxinomisi_pinaka(e)
    if layer is None:
        return Katigoria(agnosto=e.is_a())
    return Katigoria(layer=layer)


def _kleidi_ylikou(kategoria: str | None) -> str | None:
    if not kategoria:
        return None
    k = kategoria.strip().casefold()
    return k.split("_", 1)[0] if "_" in k else k


def kategories_ylikon(e: Any) -> list[str | None]:
    """Οι κατηγορίες (Category) όλων των υλικών του στοιχείου (και των στρώσεων)· [] αν δεν έχει υλικό."""
    return [_kleidi_ylikou(getattr(m, "Category", None)) for m in ue.get_materials(e)]


def gemisma(e: Any) -> str:
    """mavro (σκυρόδεμα) > gkri (τοιχοποιία) > xoris (γνωστό υλικό χωρίς γέμισμα) · αλλιώς agnosto (και χωρίς υλικό)."""
    kat = kategories_ylikon(e)
    if not kat:
        return GEMISMA_AGNOSTO
    if any(k in _MAVRO for k in kat if k):
        return GEMISMA_MAVRO
    if any(k in _GKRI for k in kat if k):
        return GEMISMA_GKRI
    if all(k in _XORIS for k in kat if k) and all(kat):
        return GEMISMA_XORIS
    return GEMISMA_AGNOSTO


def einai_monosi(e: Any) -> bool:
    return any(k in YLIKA_MONOSIS for k in kategories_ylikon(e) if k)


def thelei_gemisma(layer: str) -> bool:
    """Γέμισμα έχουν οι φέροντες (S-) και οι τοίχοι· πόρτες, κουφώματα, κλίμακες, κάγκελα όχι."""
    return layer.startswith(("S-", "A-WALL-"))


def layer_gemismatos(layer: str, eidos: str) -> str | None:
    """Layer του γεμίσματος: τοιχοποιία → A-WALL-PATT· σκυρόδεμα → `<layer>-PATT`."""
    if eidos == GEMISMA_GKRI:
        return GEMISMA_LAYER_GKRI
    if eidos == GEMISMA_MAVRO:
        return f"{layer}-PATT"
    return None


def ekfrasi_toixou(e: Any, pachos: float) -> tuple[str, bool]:
    """Layer τοίχου της οικογένειας A-WALL και αν το IsExternal έλειπε (τότε αποφασίζει το πάχος)."""
    exo = ue.get_pset(e, "Pset_WallCommon", "IsExternal")
    if exo is True:
        return KATHETO_TOIXOU, False
    elleipei = exo is None
    if exo is False or elleipei:
        return ("A-WALL-INTR" if pachos <= PACHOS_ESOTERIKOU else "A-WALL-PRTY"), elleipei
    return "A-WALL-PRTY", False
