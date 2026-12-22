"""Εφαρμογή αιτημάτων διαγραφής από θέματα BCF σε νέο IFC (ΔΙΑΓ-01, #302).

Ροή: θέματα με ετικέτα/τύπο «Διαγραφή» → για κάθε GUID στοιχείου έλεγχος ότι ΔΕΝ είναι φέρον → διαγραφή όλων μαζί με
`ifcopenshell.api.root.remove_product` σε ΝΕΟ αρχείο (το προηγούμενο v δεν αλλάζει) → έλεγχος διαφορών (λείπουν ακριβώς
τα αναμενόμενα GlobalId, τίποτα δεν προστέθηκε) → νέο BCF με σχόλιο «εφαρμόστηκε στο vN» και κατάσταση «Προς έλεγχο».
Ό,τι είναι φέρον ή αμφίβολο δεν αγγίζεται και μπαίνει στη λίστα «θέλει απόφαση Γιώργου / στατικού».
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.util.element as uel

from . import bcf


def parametroi() -> dict[str, Any]:
    d: dict[str, dict[str, Any]] = json.loads((Path(__file__).parent / "parametroi.json").read_text(encoding="utf-8"))
    return {k: v["timi"] for k, v in d.items()}


@dataclass
class Apotelesma:
    ifc_sha256: str
    diagrafikan: list[dict[str, str]] = field(default_factory=list)
    thelei_apofasi: list[dict[str, str]] = field(default_factory=list)
    eurimata: list[str] = field(default_factory=list)

    def anafora(self) -> dict[str, Any]:
        return {
            "ifc_sha256": self.ifc_sha256,
            "diagrafikan": self.diagrafikan,
            "thelei_apofasi_giorgou_i_statikou": self.thelei_apofasi,
            "eurimata": self.eurimata,
        }


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for k in iter(lambda: fh.read(1 << 20), b""):
            h.update(k)
    return h.hexdigest()


def _loadbearing(el: Any) -> bool | None:
    """Τιμή `LoadBearing` από οποιοδήποτε `Pset_*Common`· None αν λείπει· True αν έστω ένα True."""
    timi: bool | None = None
    for onoma, ps in uel.get_psets(el).items():
        v = ps.get("LoadBearing") if onoma.startswith("Pset_") and onoma.endswith("Common") else None
        if v is True:
            return True
        if v is False:
            timi = False
    return timi


def _logos_aporripsis(f: Any, el: Any, par: dict[str, Any]) -> str | None:
    """Λόγος για να ΜΗ διαγραφεί, ή None αν επιτρέπεται."""
    klasi = str(el.is_a())
    if any(el.is_a(k) for k in par["aporriptomenes_klaseis"]):
        return f"ΦΕΡΟΝ-ΚΛΑΣΗ: {klasi} αποκλείεται πάντα"
    if not any(el.is_a(k) for k in par["epitrepomenes_klaseis"]):
        return f"ΜΗ-ΕΠΙΤΡΕΠΤΗ-ΚΛΑΣΗ: {klasi}"
    lb = _loadbearing(el)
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
    if any(getattr(o, "HasFillings", None) for r in (el.HasOpenings or ()) for o in (r.RelatedOpeningElement,)):
        return "ΑΜΦΙΒΟΛΟ: έχει κουφώματα στις οπές του"
    if getattr(el, "IsDecomposedBy", None):
        return "ΑΜΦΙΒΟΛΟ: έχει υποστοιχεία"
    return None


def _guids(f: Any) -> set[str]:
    """GlobalId των προϊόντων (τα Pset / σχέσεις του στοιχείου φεύγουν μαζί του και δεν μετρούν)."""
    return {str(e.GlobalId) for e in f.by_type("IfcProduct") if getattr(e, "GlobalId", None)}


def efarmose(
    ifc: Path, bcf_arxeio: Path, ifc_exodos: Path, bcf_exodos: Path, ekdosi: str, anafora: Path | None = None
) -> Apotelesma:
    """Νέο IFC χωρίς τα επιτρεπτά στοιχεία των αιτημάτων + νέο BCF. Ποτέ πάνω σε υπάρχον αρχείο."""
    ifc, bcf_arxeio = Path(ifc), Path(bcf_arxeio)
    if not ifc.is_file():
        raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
    if not bcf_arxeio.is_file():
        raise ValueError(f"δεν βρέθηκε το BCF: {bcf_arxeio}")
    if not ekdosi.strip():
        raise ValueError("λείπει η ετικέτα της νέας έκδοσης (π.χ. v17)")
    for p in (ifc_exodos, bcf_exodos, anafora):
        if p is not None and (p.exists() or p.resolve() in (ifc.resolve(), bcf_arxeio.resolve())):
            raise ValueError(f"δεν γράφεται πάνω σε υπάρχον αρχείο: {p}")
    par = parametroi()
    f = ifcopenshell.open(str(ifc))
    ap = Apotelesma(ifc_sha256=_sha256(ifc))
    zita: dict[str, list[bcf.Thema]] = {}
    for th in bcf.diavase(bcf_arxeio):
        if par["etiketa_diagrafis"] in (th.tipos, *th.etiketes):
            for g in th.guids_stoixeion:
                zita.setdefault(g, []).append(th)
            if not th.guids_stoixeion:
                ap.eurimata.append(f"DIAG-XORIS-GUID: το θέμα {th.guid} δεν έχει στοιχείο στο viewpoint")
    epitrepta: dict[str, Any] = {}
    for g in sorted(zita):
        try:
            el = f.by_guid(g)
        except RuntimeError:
            el = None
        if el is None:
            ap.thelei_apofasi.append({"globalid": g, "logos": "ΑΓΝΩΣΤΟ-GUID: δεν υπάρχει στο IFC"})
            continue
        logos = _logos_aporripsis(f, el, par)
        if logos is None:
            epitrepta[g] = el
        else:
            ap.thelei_apofasi.append(
                {"globalid": g, "klasi": str(el.is_a()), "onoma": str(el.Name or ""), "logos": logos}
            )
    anamenomena = set(epitrepta)
    for el in epitrepta.values():
        anamenomena |= {str(r.RelatedOpeningElement.GlobalId) for r in (el.HasOpenings or ())}
    prin = _guids(f)
    for g, el in sorted(epitrepta.items()):
        ap.diagrafikan.append({"globalid": g, "klasi": str(el.is_a()), "onoma": str(el.Name or "")})
        ifcopenshell.api.run("root.remove_product", f, product=el)
    meta = _guids(f)
    lipoun, nea = prin - meta, meta - prin
    if nea or not (set(epitrepta) <= lipoun <= anamenomena):
        raise ValueError(
            f"ο έλεγχος διαφορών απέτυχε: λείπουν {sorted(lipoun - anamenomena)}, προστέθηκαν {sorted(nea)}, "
            f"δεν διαγράφηκαν {sorted(set(epitrepta) - lipoun)}"
        )
    if epitrepta:
        f.write(str(ifc_exodos))
        allages: dict[str, tuple[str, str]] = {}
        for g in sorted(epitrepta):
            for th in zita[g]:
                m, t = allages.get(th.guid, (th.markup, ""))
                allages[th.guid] = (m, (t + "\n" if t else "") + f"εφαρμόστηκε στο {ekdosi}: διαγράφηκε το {g}")
        bcf.grapse(bcf_arxeio, bcf_exodos, allages, par["katastasi_meta"], par["syggrafeas_sxoliou"])
    if anafora is not None:
        anafora.write_text(json.dumps(ap.anafora(), ensure_ascii=False, indent=2), encoding="utf-8")
    return ap
