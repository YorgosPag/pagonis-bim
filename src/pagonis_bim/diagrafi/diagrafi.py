"""Εφαρμογή αιτημάτων διαγραφής από θέματα BCF σε νέο IFC (ΔΙΑΓ-01, #302).

Ροή: θέματα με ετικέτα/τύπο «Διαγραφή» → για κάθε GUID στοιχείου έλεγχος ότι ΔΕΝ είναι φέρον → διαγραφή όλων μαζί με
`ifcopenshell.api.root.remove_product` σε ΝΕΟ αρχείο (το προηγούμενο v δεν αλλάζει) → έλεγχος διαφορών (λείπουν ακριβώς
τα αναμενόμενα GlobalId, τίποτα δεν προστέθηκε) → νέο BCF με σχόλιο «εφαρμόστηκε στο vN» και κατάσταση «Προς έλεγχο».
Ό,τι είναι φέρον ή αμφίβολο δεν αγγίζεται και μπαίνει στη λίστα «θέλει απόφαση Γιώργου / στατικού».
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api

from ..entoles_koina import bcf
from ..entoles_koina.aitima import fortose_parametrous
from ..entoles_koina.anatheorisi import elegxos_diaforon, elegxos_eisodou, guids, sha256
from ..entoles_koina.feron import logos_aporripsis


def parametroi() -> dict[str, Any]:
    return fortose_parametrous(Path(__file__).parent / "parametroi.json")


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


def efarmose(
    ifc: Path, bcf_arxeio: Path, ifc_exodos: Path, bcf_exodos: Path, ekdosi: str, anafora: Path | None = None
) -> Apotelesma:
    """Νέο IFC χωρίς τα επιτρεπτά στοιχεία των αιτημάτων + νέο BCF. Ποτέ πάνω σε υπάρχον αρχείο."""
    ifc, bcf_arxeio = Path(ifc), Path(bcf_arxeio)
    elegxos_eisodou(ifc, bcf_arxeio, ekdosi, [ifc_exodos, bcf_exodos, anafora])
    par = parametroi()
    f = ifcopenshell.open(str(ifc))
    ap = Apotelesma(ifc_sha256=sha256(ifc))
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
        logos = logos_aporripsis(el, par)
        if logos is None:
            epitrepta[g] = el
        else:
            ap.thelei_apofasi.append(
                {"globalid": g, "klasi": str(el.is_a()), "onoma": str(el.Name or ""), "logos": logos}
            )
    anamenomena = set(epitrepta)
    for el in epitrepta.values():
        anamenomena |= {str(r.RelatedOpeningElement.GlobalId) for r in (el.HasOpenings or ())}
    prin = guids(f)
    for g, el in sorted(epitrepta.items()):
        ap.diagrafikan.append({"globalid": g, "klasi": str(el.is_a()), "onoma": str(el.Name or "")})
        ifcopenshell.api.run("root.remove_product", f, product=el)
    meta = guids(f)
    elegxos_diaforon(prin, meta, anamenomena, set(epitrepta))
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
