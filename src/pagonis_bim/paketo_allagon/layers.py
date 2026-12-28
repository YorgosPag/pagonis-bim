"""Σε ποιο layer της σελίδας πάει ένα στοιχείο που στο IFC δεν έχει ή έχει γενικό layer.

Ίδιος κανόνας με την ένωση των δύο κτιρίων στην πλήρη παραγωγή του 3D, ώστε το αλλαγμένο στοιχείο να μένει στο layer που
έχει και στη ζωντανή έκδοση. Διαφορετικά θα χανόταν ή θα εμφανιζόταν με άλλο διακόπτη."""

from __future__ import annotations

from typing import Any

KENO = "-"
KOUFOMATA = "ΚΟΥΦΩΜΑΤΑ"
THYRES = "ΘΥΡ_"  # υλικό πόρτας· το IFC τη γράφει και στις τοιχοποιίες
ANTI_GIA_THYRES = (KENO, "ΤΟΙΧΟΠΟΙΙΕΣ")
PERIFRAKSI = "ΠΕΡΙΦΡΑΞΗ"
PERIFRAKSI_KLASEIS = {"IfcWall": "ΤΟΙΧΙΑ", "IfcDoor": "ΠΥΛΕΣ"}
PERIFRAKSI_ALLO = "ΚΑΓΚΕΛΑ"

# Στοιχείο χωρίς layer, με τη σειρά: (κλάσεις IFC, αρχές υλικού, αρχές ονόματος, κομμάτι ονόματος) → layer
KANONES: tuple[tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...], str | None, str], ...] = (
    (("IfcPipeFitting", "IfcPipeSegment", "IfcWasteTerminal"), (), (), None, "ΥΔΡΟΡΡΟΕΣ"),
    ((), ("ΚΟΥΦ_", "ΤΖΑΜΙ_", "ΑΡΜΟΣ_ΚΟΥΦ"), (), "ΠΟΔΙΑ", KOUFOMATA),
    (("IfcRailing",), ("ΜΕΤ_ΚΑΓΚΕΛΑ",), (), None, "ΚΑΓΚΕΛΑ"),
    (("IfcSlab",), (), (), None, "ΦΕΡΩΝ"),
    (("IfcSanitaryTerminal",), (), ("ΛΕΚΑΝΗ", "ΝΙΠΤΗΡΑΣ", "ΝΤΟΥΖΙΕΡΑ"), None, "ΕΙΔΗ_ΥΓΙΕΙΝΗΣ"),
    (("IfcElectricAppliance",), (), ("ΠΛΥΝΤΗΡΙΟ", "ΣΤΕΓΝΩΤΗΡΙΟ", "ΨΥΓΕΙΟ"), None, "ΣΥΣΚΕΥΕΣ"),
    (("IfcFurniture", "IfcFurnishingElement"), (), ("ΝΤΟΥΛΑΠΑ", "ΡΑΦΙΑ", "ΚΟΥΖ_"), None, "ΕΠΙΠΛΑ"),
)
# Χρώμα (0–1) για layers που δεν ξέρει ο παραγωγός, όπως στη ζωντανή έκδοση
XROMATA = {
    "ΕΠΙΠΛΑ": (0.62, 0.47, 0.33),
    "ΕΙΔΗ_ΥΓΙΕΙΝΗΣ": (0.88, 0.91, 0.93),
    "ΣΥΣΚΕΥΕΣ": (0.75, 0.77, 0.8),
    "ΠΕΡΙΦΡΑΞΗ_ΤΟΙΧΙΑ": (0.62, 0.62, 0.6),
    "ΠΕΡΙΦΡΑΞΗ_ΚΑΓΚΕΛΑ": (0.42, 0.55, 0.62),
    "ΠΕΡΙΦΡΑΞΗ_ΠΥΛΕΣ": (0.3, 0.42, 0.5),
}


def layer(o: dict[str, Any]) -> str:
    """Το layer της σελίδας για ένα στοιχείο του `montelo_3d.json`."""
    ly, onoma, yliko, klasi = str(o["ly"]), str(o["n"]), str(o["mat"]), str(o["ifc"]).split(".")[0]
    if ly == PERIFRAKSI:
        return f"{PERIFRAKSI}_{PERIFRAKSI_KLASEIS.get(klasi, PERIFRAKSI_ALLO)}"
    if ly in ANTI_GIA_THYRES and yliko.startswith(THYRES):
        return KOUFOMATA
    if ly != KENO:
        return ly
    for klaseis, ylika, arxes, kommati, neo in KANONES:
        if (
            klasi in klaseis
            or yliko.startswith(ylika)
            or onoma.startswith(arxes)
            or (kommati is not None and kommati in onoma)
        ):
            return neo
    return KENO


def efarmose(m: dict[str, Any], xromata: dict[str, Any]) -> None:
    """Αλλάζει το layer όπου χρειάζεται και συμπληρώνει τον πίνακα `layers`. `xromata`: ο πίνακας του παραγωγού."""
    for o in m["objs"]:
        o["ly"] = layer(o)
        if o["ly"] not in m["layers"]:
            col = xromata.get(o["ly"]) or XROMATA.get(o["ly"])
            m["layers"][o["ly"]] = {"col": None if col is None else list(col), "view": True, "render": True}
