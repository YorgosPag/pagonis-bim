"""Σε ποιο layer της σελίδας πάει ένα στοιχείο που στο IFC δεν έχει ή έχει γενικό layer.

Ίδιος κανόνας με την ένωση των δύο κτιρίων στην πλήρη παραγωγή του 3D, ώστε το αλλαγμένο στοιχείο να μένει στο layer που
έχει και στη ζωντανή έκδοση. Διαφορετικά θα χανόταν ή θα εμφανιζόταν με άλλο διακόπτη."""

from __future__ import annotations

from collections.abc import Mapping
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


SKALES = ("ΠΑΤΗΜΑ", "ΡΙΧΤΙ", "ΚΟΛΛΑ_ΣΚΑΛΑΣ", "ΚΕΝΟ_ΣΚΑΛΑΣ", "ΑΝΤΙΟΛΙΣΘΗΤΙΚΗ")
TOIXOI_KLIMAKOSTASIOU = ("ΓΥΨΟΣΟΒΑΣ_ΚΛΙΜΑΚΟΣΤΑΣΙΟΥ", "ΑΡΜΟΣ_ΕΛΑΦΡΟΥ_ΤΟΙΧΟΥ")
DOMA = "RF"


def layer_xoris_epipeda(o: Mapping[str, Any], eidos: str | None) -> str:
    """Το layer όταν ολόκληρο το IFC δεν γράφει κανένα layer. Ίδιος κανόνας, με την ίδια σειρά, με το βήμα που
    ετοιμάζει ένα τέτοιο IFC για την πλήρη παραγωγή. `eidos`: το ObjectType, μόνο για USERDEFINED."""
    klasi, _, typos = str(o["ifc"]).partition(".")
    n, mat = str(o["n"]), str(o["mat"])
    petrovamvakas = mat == "ΜΟΝ_ΠΕΤΡΟΒΑΜΒΑΚΑΣ"
    kanones = (
        (mat.startswith(("ΚΟΥΦ_", "ΤΖΑΜΙ_")), KOUFOMATA),
        (mat.startswith(THYRES), "ΤΟΙΧΟΠΟΙΙΕΣ"),
        (klasi in ("IfcPipeFitting", "IfcPipeSegment", "IfcWasteTerminal"), "ΥΔΡΟΡΡΟΕΣ"),
        (klasi == "IfcRailing", "ΚΑΓΚΕΛΑ"),
        (klasi == "IfcStairFlight" or any(x in n for x in SKALES), "ΣΚΑΛΕΣ"),
        (eidos in ("ΠΟΔΙΑ", "ΚΑΤΩΚΑΣΙ"), KOUFOMATA),
        (eidos == "COPING" or typos == "MOLDING" or mat == "ΤΟΙΧ_ΧΡΩΜΑ_ΕΞΩΣΤΩΝ", "ΕΞΩΣΤΕΣ"),
        (any(x in n for x in TOIXOI_KLIMAKOSTASIOU), "ΤΟΙΧΟΠΟΙΙΕΣ"),
        (typos in ("INSULATION", "MEMBRANE") and not petrovamvakas, "ΣΤΕΓΗ"),
        (typos == "ROOF" or (typos == "PARAPET" and o.get("orofos_ifc") == DOMA), "ΣΤΕΓΗ"),
        (petrovamvakas or mat == "ΜΟΝ_ETICS_EPS_ΣΟΒΑΣ", "ΘΕΡΜΟΠΡΟΣΟΨΗ"),
        (mat == "ΦΕΡ_ΣΕΝΑΖ", "ΣΕΝΑΖ_ΠΡΕΚΙΑ"),
        (klasi == "IfcCovering", "ΔΑΠΕΔΑ"),
        (mat == "ΦΕΡ_ΣΚΥΡΟΔΕΜΑ", "ΦΕΡΩΝ"),
    )
    return next((ly for isxyei, ly in kanones if isxyei), "ΤΟΙΧΟΠΟΙΙΕΣ")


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


def efarmose(m: dict[str, Any], xromata: dict[str, Any], eidi: Mapping[str, str | None] | None = None) -> None:
    """Αλλάζει το layer όπου χρειάζεται και συμπληρώνει τον πίνακα `layers`. `xromata`: ο πίνακας του παραγωγού.
    `eidi`: GlobalId → ObjectType, μόνο για IFC που δεν γράφει κανένα layer."""
    for o in m["objs"]:
        if eidi is not None:
            o["ly"] = layer_xoris_epipeda(o, eidi[o["gid"]])
        o["ly"] = layer(o)
        if o["ly"] not in m["layers"]:
            col = xromata.get(o["ly"]) or XROMATA.get(o["ly"])
            m["layers"][o["ly"]] = {"col": None if col is None else list(col), "view": True, "render": True}
