"""Κοινός έλεγχος φέροντος για κάθε εντολή αλλαγής του IFC (ΔΙΑΓ-01, ΜΕΤ-01): φέροντα ⇒ μόνο αίτημα προς Γιώργο.

Το `par` έχει τα κλειδιά `aporriptomenes_klaseis`, `epitrepomenes_klaseis`, `lexeis_feronta`
(ΠΑΡ-01: κάθε εντολή έχει τα δικά της). Προαιρετικό `amfivolo_koufomata` (προεπιλογή true)
κάνει τον τοίχο με κουφώματα αμφίβολο· η μετακίνηση το βάζει false γιατί τα κουφώματα ακολουθούν."""

from __future__ import annotations

from typing import Any

import ifcopenshell.util.element as uel


def loadbearing(el: Any) -> bool | None:
    """Τιμή `LoadBearing` από οποιοδήποτε `Pset_*Common`· None αν λείπει· True αν έστω ένα True."""
    timi: bool | None = None
    for onoma, ps in uel.get_psets(el).items():
        v = ps.get("LoadBearing") if onoma.startswith("Pset_") and onoma.endswith("Common") else None
        if v is True:
            return True
        if v is False:
            timi = False
    return timi


def logos_aporripsis(el: Any, par: dict[str, Any]) -> str | None:
    """Λόγος για να ΜΗ διαγραφεί, ή None αν επιτρέπεται."""
    klasi = str(el.is_a())
    if any(el.is_a(k) for k in par["aporriptomenes_klaseis"]):
        return f"ΦΕΡΟΝ-ΚΛΑΣΗ: {klasi} αποκλείεται πάντα"
    if not any(el.is_a(k) for k in par["epitrepomenes_klaseis"]):
        return f"ΜΗ-ΕΠΙΤΡΕΠΤΗ-ΚΛΑΣΗ: {klasi}"
    lb = loadbearing(el)
    if lb is True:
        return "ΦΕΡΟΝ: LoadBearing = true"
    if lb is None:
        return "ΑΜΦΙΒΟΛΟ: λείπει το LoadBearing"
    # στατικό σύστημα: αναλυτικό μέλος που αναφέρεται στο στοιχείο ή ομάδα με ένδειξη φέροντος
    if any(
        r.is_a("IfcRelAssignsToProduct") and any(o.is_a("IfcStructuralItem") for o in r.RelatedObjects)
        for r in (getattr(el, "ReferencedBy", None) or ())
    ):
        return "ΣΤΑΤΙΚΟ-ΣΥΣΤΗΜΑ: υπάρχει αναλυτικό μέλος"
    ονομα = str(el.Name or "").upper()
    ομαδες = [
        str(r.RelatingGroup.Name or "").upper()
        for r in (getattr(el, "HasAssignments", None) or ())
        if r.is_a("IfcRelAssignsToGroup")
    ]
    if any(lex in t for lex in par["lexeis_feronta"] for t in (ονομα, *ομαδες)):
        return "ΑΜΦΙΒΟΛΟ: ένδειξη φέροντος στο όνομα ή στην ομάδα"
    if par.get("amfivolo_koufomata", True) and any(
        getattr(o, "HasFillings", None) for r in (el.HasOpenings or ()) for o in (r.RelatedOpeningElement,)
    ):
        return "ΑΜΦΙΒΟΛΟ: έχει κουφώματα στις οπές του"
    if getattr(el, "IsDecomposedBy", None):
        return "ΑΜΦΙΒΟΛΟ: έχει υποστοιχεία"
    return None
