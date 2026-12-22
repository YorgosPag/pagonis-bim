"""Ποια IfcSpace / IfcZone / IfcVirtualElement είναι δωμάτια (ΔΩΜ-01 / ΔΩΜ-02) και όχι ακίνητα (ΔΩΜ-02, #264).

Τα δωμάτια μπαίνουν στο IFC ως `IfcSpace` με `ObjectType` «ΔΩΜΑΤΙΟ». Όσα μετρούν τους χώρους των ακινήτων
(`emvada`, `katopseis`, η σελίδα 3D από τον μετατροπέα `vendor/claude_bim/ifc_se_montelo3d.py`) πρέπει να τα
αγνοούν, αλλιώς τα εμβαδά / οι ετικέτες μετρούν δύο φορές. Ελαφρύ module (μόνο ifcopenshell), για να το
εισάγουν χωρίς το βαρύ πακέτο `domatia`.

`xoris_domatia(src, dst)`: αντίγραφο του IFC χωρίς δωμάτια, ζώνες δωματίων και γραμμές διαχωρισμού, για εργαλεία
που δεν αλλάζουν εδώ (ο μετατροπέας της σελίδας 3D στο `vendor/`). Το αρχικό IFC δεν αλλάζει.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell

OBJECTTYPE_DOMATIOU = "ΔΩΜΑΤΙΟ"
OBJECTTYPE_ZONIS = "ΔΩΜΑΤΙΑ_ΑΚΙΝΗΤΟΥ"
ONOMA_ZONIS_KOINOXRISTON = "ΚΟΙΝΟΧΡΗΣΤΑ"  # μία ζώνη για τα δωμάτια χωρίς ακίνητο (όπως η «Common» σε Revit/ArchiCAD)
OBJECTTYPE_GRAMMIS = "ΓΡΑΜΜΗ_ΔΙΑΧΩΡΙΣΜΟΥ"


def einai_domatio(e: Any) -> bool:
    return bool(e.is_a("IfcSpace") and e.ObjectType == OBJECTTYPE_DOMATIOU)


def einai_zoni_domation(e: Any) -> bool:
    return bool(e.is_a("IfcZone") and e.ObjectType == OBJECTTYPE_ZONIS)


def einai_grammi_diaxorismou(e: Any) -> bool:
    return bool(e.is_a("IfcVirtualElement") and e.ObjectType == OBJECTTYPE_GRAMMIS)


def xoroi_akiniton(f: Any) -> list[Any]:
    """Όλα τα IfcSpace του αρχείου εκτός από τα δωμάτια."""
    return [s for s in f.by_type("IfcSpace") if not einai_domatio(s)]


def xoris_domatia(src: Path, dst: Path) -> dict[str, int]:
    """Γράφει στο `dst` το `src` χωρίς δωμάτια, ζώνες δωματίων και γραμμές διαχωρισμού (με τις σχέσεις τους).
    Επιστρέφει τι αφαιρέθηκε. Το `src` μόνο διαβάζεται."""
    src, dst = Path(src), Path(dst)
    if src.resolve() == dst.resolve():
        raise ValueError("το αντίγραφο δεν γράφεται πάνω στο αρχικό IFC")
    f = ifcopenshell.open(str(src))
    domatia: list[Any] = [s for s in f.by_type("IfcSpace") if einai_domatio(s)]
    zones: list[Any] = [z for z in f.by_type("IfcZone") if einai_zoni_domation(z)]
    grammes: list[Any] = [v for v in f.by_type("IfcVirtualElement") if einai_grammi_diaxorismou(v)]
    fevgoun = {e.id() for e in (*domatia, *zones, *grammes)}
    sxeseis = 0
    for r in list(f.by_type("IfcRelationship")):
        if not _afora(r, fevgoun):
            continue
        sxeseis += _katharise(f, r, fevgoun)
    for e in (*grammes, *domatia, *zones):
        f.remove(e)
    dst.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(dst))
    return {"domatia": len(domatia), "zones": len(zones), "grammes_diaxorismou": len(grammes), "sxeseis": sxeseis}


def _afora(r: Any, fevgoun: set[int]) -> bool:
    for v in r:
        for x in v if isinstance(v, tuple) else (v,):
            if isinstance(x, ifcopenshell.entity_instance) and x.id() in fevgoun:
                return True
    return False


def _katharise(f: Any, r: Any, fevgoun: set[int]) -> int:
    """Βγάζει τα δωμάτια από μια σχέση· αν η σχέση μένει χωρίς νόημα (ενικό άκρο ή κενή λίστα), τη σβήνει."""
    info = r.get_info(include_identifier=False, recursive=False)
    for k, v in info.items():
        if isinstance(v, ifcopenshell.entity_instance) and v.id() in fevgoun:
            f.remove(r)
            return 1
        if isinstance(v, tuple) and any(isinstance(x, ifcopenshell.entity_instance) and x.id() in fevgoun for x in v):
            meinoun = tuple(x for x in v if not (isinstance(x, ifcopenshell.entity_instance) and x.id() in fevgoun))
            if not meinoun:
                f.remove(r)
                return 1
            setattr(r, k, meinoun)
    return 0
