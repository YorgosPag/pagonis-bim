"""Εφαρμογή αιτημάτων μετακίνησης σε νέο IFC (ΜΕΤ-01, #305), πάνω στα κοινά modules `entoles_koina`.

Ροή: αίτημα `{entoli: "metakinisi", guid, parametroi: {dx, dy, dz} (m), themaId}` → έλεγχος φέροντος → μετακίνηση με
`ifcopenshell.api.geometry.edit_object_placement`, ΜΑΖΙ με τα στοιχεία που φιλοξενούνται (ανοίγματα και κουφώματα του
τοίχου) → έλεγχος διαφορών (ίδια GlobalId, μετακινήθηκαν ΜΟΝΟ τα αναμενόμενα κατά ακριβώς το διάνυσμα) → νέο BCF
με «εφαρμόστηκε στο vN» και κατάσταση «Προς έλεγχο» για τα θέματα με `themaId`.

Δεν γίνεται ακόμα (ανοιχτά ερωτήματα στο #305): ενημέρωση ενώσεων τοίχων (`IfcRelConnectsPathElements`) και
επαναϋπολογισμός ορίων / ποσοτήτων χώρων. Στοιχείο με ένωση τοίχου ΔΕΝ μετακινείται· μπαίνει στα «θέλει απόφαση».
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.util.placement as uplace
import ifcopenshell.util.unit as uunit
import numpy as np

from ..entoles_koina import bcf
from ..entoles_koina.aitima import Aitima, fortose_parametrous
from ..entoles_koina.anatheorisi import elegxos_eisodou, guids, sha256
from ..entoles_koina.feron import logos_aporripsis


def parametroi() -> dict[str, Any]:
    return fortose_parametrous(Path(__file__).parent / "parametroi.json")


@dataclass
class Apotelesma:
    ifc_sha256: str
    metakinithikan: list[dict[str, Any]] = field(default_factory=list)
    thelei_apofasi: list[dict[str, str]] = field(default_factory=list)
    eurimata: list[str] = field(default_factory=list)

    def anafora(self) -> dict[str, Any]:
        return {
            "ifc_sha256": self.ifc_sha256,
            "metakinithikan": self.metakinithikan,
            "thelei_apofasi_giorgou_i_statikou": self.thelei_apofasi,
            "eurimata": self.eurimata,
        }


def diavase_aitimata(arxeio: Path) -> list[Aitima]:
    """Λίστα αιτημάτων JSON (το σχήμα της σελίδας / του Blender)· μόνο όσα έχουν `entoli` = «metakinisi»."""
    d = json.loads(Path(arxeio).read_text(encoding="utf-8"))
    if not isinstance(d, list):
        raise ValueError("το αρχείο αιτημάτων πρέπει να είναι λίστα")
    onoma = parametroi()["ONOMA_ENTOLIS"]
    return [a for a in (Aitima.apo_dict(x) for x in d) if a.entoli == onoma]


def _diadistasi(a: Aitima, megisti: float) -> np.ndarray:
    try:
        v = np.array([float(a.parametroi[k]) for k in ("dx", "dy", "dz")])
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"αίτημα {a.guid}: χρειάζονται αριθμητικά dx, dy, dz (m)") from e
    if not np.all(np.isfinite(v)) or float(np.linalg.norm(v)) > megisti:
        raise ValueError(f"αίτημα {a.guid}: μετακίνηση εκτός ορίου ({megisti} m)")
    return v


def _pinakas_si(f: Any, el: Any) -> np.ndarray:
    m = np.array(uplace.get_local_placement(el.ObjectPlacement), dtype=float)
    m[:3, 3] *= uunit.calculate_unit_scale(f)
    return m


def _filoxenoumena(el: Any) -> list[Any]:
    """Ανοίγματα του στοιχείου και κουφώματα που τα γεμίζουν (IfcRelVoidsElement / IfcRelFillsElement)."""
    out: list[Any] = []
    for r in getattr(el, "HasOpenings", None) or ():
        op = r.RelatedOpeningElement
        out.append(op)
        out.extend(fr.RelatedBuildingElement for fr in (getattr(op, "HasFillings", None) or ()))
    return out


def _vathos(el: Any) -> int:
    """Πόσες τοποθετήσεις-γονείς έχει το στοιχείο (PlacementRelTo)."""
    n, pl = 0, el.ObjectPlacement
    while pl is not None and getattr(pl, "PlacementRelTo", None) is not None:
        n, pl = n + 1, pl.PlacementRelTo
    return n


def _enoseis(el: Any) -> list[str]:
    return [
        str(r.RelatedElement.GlobalId if r.RelatingElement == el else r.RelatingElement.GlobalId)
        for r in [*(getattr(el, "ConnectedTo", None) or ()), *(getattr(el, "ConnectedFrom", None) or ())]
        if r.is_a("IfcRelConnectsPathElements")
    ]


def efarmose(
    ifc: Path,
    aitimata: list[Aitima],
    ifc_exodos: Path,
    ekdosi: str,
    bcf_arxeio: Path | None = None,
    bcf_exodos: Path | None = None,
    anafora: Path | None = None,
) -> Apotelesma:
    """Νέο IFC με τα επιτρεπτά στοιχεία μετακινημένα + (προαιρετικά) νέο BCF. Ποτέ πάνω σε υπάρχον αρχείο."""
    ifc = Path(ifc)
    if (bcf_arxeio is None) != (bcf_exodos is None):
        raise ValueError("το BCF εισόδου και εξόδου δίνονται μαζί")
    elegxos_eisodou(ifc, Path(bcf_arxeio) if bcf_arxeio else ifc, ekdosi, [ifc_exodos, bcf_exodos, anafora])
    par = parametroi()
    f = ifcopenshell.open(str(ifc))
    ap = Apotelesma(ifc_sha256=sha256(ifc))
    anoxi = float(par["anoxi_theseis_m"])
    prin = {str(e.GlobalId): _pinakas_si(f, e) for e in f.by_type("IfcProduct") if e.ObjectPlacement is not None}
    anamenomeni: dict[str, np.ndarray] = {}  # guid → διάνυσμα (m)
    aitia: dict[str, list[str]] = {}  # guid στοιχείου → θέματα BCF
    for a in aitimata:
        v = _diadistasi(a, float(par["megisti_metakinisi_m"]))
        try:
            el = f.by_guid(a.guid)
        except RuntimeError:
            el = None
        if el is None:
            ap.thelei_apofasi.append({"globalid": a.guid, "logos": "ΑΓΝΩΣΤΟ-GUID: δεν υπάρχει στο IFC"})
            continue
        logos = logos_aporripsis(el, par)
        if logos is None and _enoseis(el):
            logos = "ΕΝΩΣΗ-ΤΟΙΧΟΥ: υπάρχει IfcRelConnectsPathElements (η ενημέρωσή της δεν έχει οριστεί ακόμα)"
        if logos is None and a.guid in anamenomeni:
            logos = "ΔΙΠΛΟ-ΑΙΤΗΜΑ: το στοιχείο έχει ήδη αίτημα μετακίνησης"
        if logos is not None:
            ap.thelei_apofasi.append(
                {"globalid": a.guid, "klasi": str(el.is_a()), "onoma": str(el.Name or ""), "logos": logos}
            )
            continue
        anamenomeni[a.guid] = v
        if a.thema_id:
            aitia.setdefault(a.guid, []).append(a.thema_id)
        for k in _filoxenoumena(el):  # τα φιλοξενούμενα ακολουθούν το ίδιο διάνυσμα
            anamenomeni.setdefault(str(k.GlobalId), v)
    # γονείς πρώτα: η τοποθέτηση μπορεί να είναι σχετική με τον τοίχο (PlacementRelTo), οπότε η μετακίνηση του γονέα
    # μετακινεί ήδη τα παιδιά· η ρητή απόλυτη μήτρα του παιδιού μετά τη διορθώνει, ανεξάρτητα από τη σειρά των GUID.
    for g, v in sorted(anamenomeni.items(), key=lambda kv: (_vathos(f.by_guid(kv[0])), kv[0])):
        el = f.by_guid(g)
        m = prin[g].copy()
        m[:3, 3] += v
        ifcopenshell.api.run("geometry.edit_object_placement", f, product=el, matrix=m, is_si=True)
        ap.metakinithikan.append(
            {"globalid": g, "klasi": str(el.is_a()), "onoma": str(el.Name or ""), "dx_dy_dz": [float(x) for x in v]}
        )
    meta = {str(e.GlobalId): _pinakas_si(f, e) for e in f.by_type("IfcProduct") if e.ObjectPlacement is not None}
    _elegxos_diaforon(prin, meta, anamenomeni, anoxi, guids(f))
    if anamenomeni:
        f.write(str(ifc_exodos))
    if anamenomeni and bcf_arxeio is not None and bcf_exodos is not None:
        themata = {th.guid: th for th in bcf.diavase(bcf_arxeio)}
        allages: dict[str, tuple[str, str]] = {}
        for g, tids in sorted(aitia.items()):
            for tid in tids:
                if tid not in themata:
                    ap.eurimata.append(f"MET-ΘΕΜΑ: το θέμα {tid} δεν υπάρχει στο BCF")
                    continue
                markup, keimeno = allages.get(tid, (themata[tid].markup, ""))
                allages[tid] = (
                    markup,
                    (keimeno + "\n" if keimeno else "") + f"εφαρμόστηκε στο {ekdosi}: μετακινήθηκε το {g}",
                )
        bcf.grapse(bcf_arxeio, bcf_exodos, allages, par["katastasi_meta"], par["syggrafeas_sxoliou"])
    if anafora is not None:
        anafora.write_text(json.dumps(ap.anafora(), ensure_ascii=False, indent=2), encoding="utf-8")
    return ap


def _elegxos_diaforon(
    prin: dict[str, np.ndarray],
    meta: dict[str, np.ndarray],
    anamenomeni: dict[str, np.ndarray],
    anoxi: float,
    g_meta: set[str],
) -> None:
    """Ίδια GlobalId· μετακινήθηκαν ακριβώς τα αναμενόμενα, κατά το αναμενόμενο διάνυσμα, και μόνο μεταφορά."""
    if set(prin) != set(meta) or g_meta < set(prin):
        raise ValueError("ο έλεγχος διαφορών απέτυχε: άλλαξε το σύνολο των στοιχείων")
    for g, m0 in prin.items():
        m1 = meta[g]
        v = anamenomeni.get(g, np.zeros(3))
        anamenomeno = m0.copy()
        anamenomeno[:3, 3] += v
        if float(np.max(np.abs(m1 - anamenomeno))) > anoxi:
            raise ValueError(f"ο έλεγχος διαφορών απέτυχε: το {g} δεν είναι εκεί που αναμενόταν")
