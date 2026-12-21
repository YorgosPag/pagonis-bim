"""ΤΟΙΧ-ΣΠΑΣΙΜΟ: τύπος (IfcWallType) σε κάθε τοίχο-μέρος που βγήκε από το χωρισμό των ενιαίων ζωνών.

Δουλεύει σε ΑΝΤΙΓΡΑΦΟ του IFC εξόδου των εντολών ``toixoi`` / ``toixoi-spasimo``: για κάθε ομάδα τοίχου
(``IfcRelAggregates`` «ΤΟΙΧ-01» ή «ΤΟΙΧ-02») που το όνομά της ταιριάζει σε γνωστό πρότυπο, δημιουργεί (μία φορά)
``IfcWallType`` με ντετερμινιστικό GlobalId και δένει με ``IfcRelDefinesByType`` τα μέρη που δεν έχουν ήδη τύπο (τα
μέρη του ΤΟΙΧ-02 κρατούν τον τύπο του τοίχου-γονέα). Γεωμετρία, υλικά, ιδιότητες, όροφος δεν αλλάζουν. Ομάδα που δεν
ταιριάζει σε πρότυπο δεν αγγίζεται· γράφεται στην αναφορά (ποτέ εικασία).
"""

from __future__ import annotations

import re
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.guid

_NS = uuid.UUID("0b7e3c1e-6f0a-4a43-9d51-7d0c6a1b0109")

# (κανονική έκφραση στο όνομα της ομάδας, όνομα τύπου)
PROTYPA: tuple[tuple[str, str], ...] = (
    (r"^ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10(_|$)", "Εσωτερικός 10"),
    (r"^ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_25(_|$)", "Εσωτερικός 25"),
    (r"^ΣΤΗΘΑΙΟ(_|$)", "Στηθαίο"),
    (r"^ΤΟΙΧΟΠΟΙΙΑ_ΕΡΚΕΡ(_|$)", "Έρκερ"),
    (r"^ΤΟΙΧΟΠΟΙΙΑ_ΣΥΜΠΛΗΡΩΣΗ(_|$)", "Συμπλήρωση"),
    (r"^ΤΟΙΧΟΣ(_|$)", "Τοίχος"),
    (r"^ΤΟΙΧΕΙΟ(_|$)", "Τοιχείο"),
)
OMADES = ("ΤΟΙΧ-01", "ΤΟΙΧ-02")


def onoma_typou(onoma: str) -> str | None:
    for re_, typos in PROTYPA:
        if re.search(re_, onoma):
            return typos
    return None


def _guid(kleidi: str) -> str:
    return str(ifcopenshell.guid.compress(uuid.uuid5(_NS, kleidi).hex))


def _yparxon(f: Any, gid: str) -> Any:
    try:
        return f.by_guid(gid)
    except RuntimeError:
        return None


def orise_typous(eisodos: Path, exodos: Path) -> dict[str, Any]:
    """Γράφει ΝΕΟ IFC με IfcWallType στα μέρη των ομάδων· επιστρέφει την αναφορά."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    if exodos.resolve() == eisodos.resolve():
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    f = ifcopenshell.open(str(eisodos))
    omades = [r for r in f.by_type("IfcRelAggregates") if r.Name in OMADES and r.RelatingObject.is_a("IfcWall")]
    typoi: dict[str, Any] = {}
    meri: dict[str, list[Any]] = defaultdict(list)
    adiagnosta: list[dict[str, Any]] = []
    for r in sorted(omades, key=lambda x: str(x.RelatingObject.GlobalId)):
        omada = r.RelatingObject
        xoris = [m for m in r.RelatedObjects if m.is_a("IfcWall") and not m.IsTypedBy]
        if not xoris:
            continue
        t = onoma_typou(str(omada.Name or ""))
        if t is None:
            adiagnosta.append({"global_id": omada.GlobalId, "onoma": omada.Name, "meri": len(r.RelatedObjects)})
            continue
        if t not in typoi:
            typoi[t] = _yparxon(f, _guid(t)) or f.create_entity(
                "IfcWallType", GlobalId=_guid(t), Name=t, PredefinedType="NOTDEFINED", ElementType=t
            )
        meri[t].extend(xoris)
    for t, ms in meri.items():
        sxesi = _yparxon(f, _guid(f"rel/{t}"))
        if ms and sxesi is not None:  # δεύτερο πέρασμα (π.χ. μετά το ΤΟΙΧ-02): ίδιος τύπος, ίδια σχέση
            sxesi.RelatedObjects = [*sxesi.RelatedObjects, *ms]
        elif ms:
            f.create_entity(
                "IfcRelDefinesByType",
                GlobalId=_guid(f"rel/{t}"),
                Name="ΤΟΙΧ-ΣΠΑΣΙΜΟ",
                RelatedObjects=ms,
                RelatingType=typoi[t],
            )
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    return {
        "typoi": {t: len(ms) for t, ms in sorted(meri.items())},
        "omades_xoris_typo": adiagnosta,
    }
