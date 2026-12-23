"""Εφαρμογή αιτημάτων μετακίνησης σε νέο IFC (ΜΕΤ-01, #305), πάνω στα κοινά modules `entoles_koina`.

Ροή: αίτημα `{entoli: "metakinisi", guid, parametroi: {dx, dy, dz} (m), themaId}` → θέμα BCF υποχρεωτικό (απόφαση 4)
→ έλεγχος φέροντος → μέγεθος (απόφαση 3: πάνω από το όριο επιβεβαίωσης περιμένει `parametroi.epivevaiosi`) →
ενώσεις τοίχων (απόφαση 1, `enoseis`) → μετακίνηση με `ifcopenshell.api.geometry.edit_object_placement`, ΜΑΖΙ με
ανοίγματα και κουφώματα του τοίχου → χώροι: περίγραμμα, ποσότητες, όρια (απόφαση 2, `xoroi`) → έλεγχος διαφορών
(ίδια GlobalId, μετακινήθηκαν ΜΟΝΟ τα αναμενόμενα κατά ακριβώς το διάνυσμα) → νέο BCF.

Οι ακριβείς τιμές έρχονται ΜΟΝΟ από το JSON του αιτήματος· η περιγραφή του θέματος είναι για άνθρωπο και, αν
διαφέρει, γράφεται προειδοποίηση.
"""

from __future__ import annotations

import json
import re
import uuid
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
from . import enoseis, xoroi

PERIGRAFI_RE = re.compile(r"d([xyz])\s*=\s*(-?\d+(?:[.,]\d+)?)", re.IGNORECASE)


def parametroi() -> dict[str, Any]:
    return fortose_parametrous(Path(__file__).parent / "parametroi.json")


@dataclass
class Apotelesma:
    ifc_sha256: str
    metakinithikan: list[dict[str, Any]] = field(default_factory=list)
    thelei_apofasi: list[dict[str, str]] = field(default_factory=list)
    aporrifthikan: list[dict[str, str]] = field(default_factory=list)
    anamoni_epivevaiosis: list[dict[str, Any]] = field(default_factory=list)
    enoseis: list[dict[str, Any]] = field(default_factory=list)
    xoroi: list[dict[str, Any]] = field(default_factory=list)
    proeidopoiiseis: list[str] = field(default_factory=list)
    themata_xoris_aitima: list[str] = field(default_factory=list)
    eurimata: list[str] = field(default_factory=list)

    def anafora(self) -> dict[str, Any]:
        return {
            "ifc_sha256": self.ifc_sha256,
            "metakinithikan": self.metakinithikan,
            "thelei_apofasi_giorgou_i_statikou": self.thelei_apofasi,
            "aporrifthikan": self.aporrifthikan,
            "anamoni_epivevaiosis": self.anamoni_epivevaiosis,
            "enoseis": self.enoseis,
            "xoroi": self.xoroi,
            "proeidopoiiseis": self.proeidopoiiseis,
            "themata_xoris_aitima": self.themata_xoris_aitima,
            "eurimata": self.eurimata,
        }


def diavase_aitimata(arxeio: Path) -> list[Aitima]:
    """Λίστα αιτημάτων JSON (το σχήμα της σελίδας / του Blender)· μόνο όσα έχουν `entoli` = «metakinisi»."""
    d = json.loads(Path(arxeio).read_text(encoding="utf-8"))
    if not isinstance(d, list):
        raise ValueError("το αρχείο αιτημάτων πρέπει να είναι λίστα")
    onoma = parametroi()["ONOMA_ENTOLIS"]
    return [a for a in (Aitima.apo_dict(x) for x in d) if a.entoli == onoma]


def _diadistasi(a: Aitima) -> np.ndarray:
    """Το διάνυσμα (m) από το JSON· κανένα όριο μεγέθους εδώ (απόφαση 3: μόνο επιβεβαίωση)."""
    try:
        v = np.array([float(a.parametroi[k]) for k in ("dx", "dy", "dz")])
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"αίτημα {a.guid}: χρειάζονται αριθμητικά dx, dy, dz (m)") from e
    if not np.all(np.isfinite(v)):
        raise ValueError(f"αίτημα {a.guid}: μη πεπερασμένη μετακίνηση")
    return v


def _arithmos(x: float) -> str:
    return "0" if abs(x) < 5e-4 else f"{x:.2f}".replace(".", ",")


def perigrafi(v: np.ndarray) -> str:
    """Περιγραφή για άνθρωπο, π.χ. «Μετακίνηση dx=0,10 dy=0 dz=0 m»."""
    return "Μετακίνηση " + " ".join(f"d{k}={_arithmos(float(x))}" for k, x in zip("xyz", v, strict=True)) + " m"


def _einai_metakinisi(th: bcf.Thema, etiketa: str) -> bool:
    return th.tipos == etiketa or etiketa in th.etiketes


def _proeidopoiiseis(a: Aitima, th: bcf.Thema, v: np.ndarray, anoxi: float) -> list[str]:
    """Η περιγραφή του θέματος σε σύγκριση με το JSON (μετρά πάντα το JSON) και το GUID στα Components."""
    out: list[str] = []
    for k, timi in PERIGRAFI_RE.findall(th.perigrafi):
        json_timi = float(v["xyz".index(k.lower())])
        if abs(float(timi.replace(",", ".")) - json_timi) > max(anoxi, 5e-4):
            out.append(
                f"ΠΡΟΕΙΔ-ΠΕΡΙΓΡΑΦΗ: θέμα {th.guid}: η περιγραφή γράφει d{k.lower()}={timi}, το JSON "
                f"{json_timi:g} m· ισχύει το JSON"
            )
    if th.guids_stoixeion and a.guid not in th.guids_stoixeion:
        out.append(f"ΠΡΟΕΙΔ-COMPONENTS: θέμα {th.guid}: το {a.guid} δεν είναι στα Components του viewpoint")
    return out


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


def _thema_id(*kleidia: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "pagonis-bim/metakinisi/" + "/".join(kleidia)))


def efarmose(
    ifc: Path,
    aitimata: list[Aitima],
    ifc_exodos: Path,
    ekdosi: str,
    bcf_arxeio: Path | None = None,
    bcf_exodos: Path | None = None,
    anafora: Path | None = None,
) -> Apotelesma:
    """Νέο IFC με τα επιτρεπτά στοιχεία μετακινημένα + νέο BCF. Ποτέ πάνω σε υπάρχον αρχείο."""
    ifc = Path(ifc)
    if (bcf_arxeio is None) != (bcf_exodos is None):
        raise ValueError("το BCF εισόδου και εξόδου δίνονται μαζί")
    par = parametroi()
    if bool(par["apaitoumeno_thema"]) and bcf_arxeio is None:
        raise ValueError("κάθε μετακίνηση χρειάζεται θέμα BCF (απόφαση 4, #305): δώστε --bcf και --bcf-exodos")
    elegxos_eisodou(ifc, Path(bcf_arxeio) if bcf_arxeio else ifc, ekdosi, [ifc_exodos, bcf_exodos, anafora])
    f = ifcopenshell.open(str(ifc))
    k = float(uunit.calculate_unit_scale(f))
    ap = Apotelesma(ifc_sha256=sha256(ifc))
    anoxi = float(par["anoxi_theseis_m"])
    etiketa = str(par["etiketa_metakinisis"])
    themata = {th.guid: th for th in bcf.diavase(bcf_arxeio)} if bcf_arxeio is not None else {}
    prin = {str(e.GlobalId): _pinakas_si(f, e) for e in f.by_type("IfcProduct") if e.ObjectPlacement is not None}
    ypopsifia: dict[str, np.ndarray] = {}  # guid → διάνυσμα (m)
    aitia: dict[str, list[str]] = {}  # guid στοιχείου → θέματα BCF
    sxolia: dict[str, list[str]] = {}  # θέμα → σχόλια
    katastaseis: dict[str, str] = {}
    nea: list[bcf.NeoThema] = []

    def thelei(el: Any, guid: str, logos: str) -> None:
        ap.thelei_apofasi.append(
            {"globalid": guid, "klasi": str(el.is_a()), "onoma": str(el.Name or ""), "logos": logos}
        )

    for a in aitimata:
        v = _diadistasi(a)
        th = themata.get(a.thema_id) if a.thema_id else None
        if bool(par["apaitoumeno_thema"]):
            logos_thematos = ""
            if not a.thema_id:
                logos_thematos = "ΧΩΡΙΣ-ΘΕΜΑ: το αίτημα δεν έχει themaId"
            elif th is None:
                logos_thematos = f"ΧΩΡΙΣ-ΘΕΜΑ: το θέμα {a.thema_id} δεν υπάρχει στο BCF"
            elif not _einai_metakinisi(th, etiketa):
                logos_thematos = f"ΧΩΡΙΣ-ΘΕΜΑ: το θέμα {a.thema_id} δεν είναι τύπου / ετικέτας «{etiketa}»"
            if logos_thematos:
                ap.aporrifthikan.append({"globalid": a.guid, "themaId": a.thema_id, "logos": logos_thematos})
                continue
        if th is not None:
            ap.proeidopoiiseis.extend(_proeidopoiiseis(a, th, v, anoxi))
        try:
            el = f.by_guid(a.guid)
        except RuntimeError:
            el = None
        if el is None:
            ap.thelei_apofasi.append({"globalid": a.guid, "logos": "ΑΓΝΩΣΤΟ-GUID: δεν υπάρχει στο IFC"})
            continue
        logos = logos_aporripsis(el, par)
        if logos is None and not bool(par["enoseis_aftomata"]) and _enoseis(el):
            logos = "ΕΝΩΣΗ-ΤΟΙΧΟΥ: υπάρχει IfcRelConnectsPathElements και η αυτόματη ενημέρωση είναι ανενεργή"
        if logos is None and a.guid in ypopsifia:
            logos = "ΔΙΠΛΟ-ΑΙΤΗΜΑ: το στοιχείο έχει ήδη αίτημα μετακίνησης"
        if logos is not None:
            thelei(el, a.guid, logos)
            continue
        megethos = float(np.linalg.norm(v))
        if megethos > float(par["orio_epivevaiosis_m"]) and a.parametroi.get("epivevaiosi") is not True:
            ap.anamoni_epivevaiosis.append(
                {"globalid": a.guid, "themaId": a.thema_id, "megethos_m": megethos, "dx_dy_dz": [float(x) for x in v]}
            )
            if a.thema_id in themata:
                katastaseis[a.thema_id] = str(par["katastasi_epivevaiosis"])
                sxolia.setdefault(a.thema_id, []).append(
                    f"σίγουρα {_arithmos(megethos)} m; ({perigrafi(v)} για το {a.guid}, πάνω από το όριο "
                    f"επιβεβαίωσης {par['orio_epivevaiosis_m']} m)· για εφαρμογή: parametroi.epivevaiosi = true"
                )
            continue
        ypopsifia[a.guid] = v
        if a.thema_id:
            aitia.setdefault(a.guid, []).append(a.thema_id)

    # ενώσεις τοίχων (απόφαση 1)
    prosarmoges: list[enoseis.Prosarmogi] = []
    if bool(par["enoseis_aftomata"]):
        prosarmoges, apotyxies = enoseis.lyse(f, ypopsifia, prin, k, par)
        for g, apt in sorted(apotyxies.items()):
            del ypopsifia[g]
            el = f.by_guid(g)
            thelei(el, g, f"ΕΝΩΣΗ-ΤΟΙΧΟΥ: {apt.logos}")
            for tid in aitia.pop(g, []):
                neo = _thema_id(tid, g, ekdosi, "enosi")
                nea.append(
                    bcf.NeoThema(
                        guid=neo,
                        titlos=f"Ένωση τοίχου: θέλει απόφαση ({el.Name or g})",
                        tipos=etiketa,
                        katastasi=str(par["katastasi_apofasis"]),
                        perigrafi=f"Δεν εφαρμόστηκε: {apt.logos}. Αίτημα θέματος {tid}.",
                        guids_stoixeion=[g, *apt.geitones],
                        sxetika=[tid],
                    )
                )
                katastaseis[tid] = str(par["katastasi_apofasis"])
                sxolia.setdefault(tid, []).append(f"δεν εφαρμόστηκε στο {ekdosi}: {apt.logos} (βλ. θέμα {neo})")
    for p in prosarmoges:
        ap.enoseis.append({"toixos": p.guid, "akri": p.akri, "metatopisi_m": p.t, "logo_tou": p.apo})

    anamenomeni: dict[str, np.ndarray] = {}
    for g, v in ypopsifia.items():
        anamenomeni[g] = v
        for x in _filoxenoumena(f.by_guid(g)):  # τα φιλοξενούμενα ακολουθούν το ίδιο διάνυσμα
            anamenomeni.setdefault(str(x.GlobalId), v)

    # χώροι (απόφαση 2): σχέδιο με τη γεωμετρία ΠΡΙΝ από κάθε αλλαγή
    allages_xoron: list[xoroi.Allagi] = []
    emvada_prin: dict[str, float] = {}
    if bool(par["xoroi_aftomata"]) and ypopsifia:
        toixoi = xoroi.ixni_toixon(f, ypopsifia, prin)
        allages_xoron, eur = xoroi.sxediase(f, toixoi, prin, k, float(par["anoxi_orion_xorou_m"]))
        ap.eurimata.extend(eur)
        emvada_prin = xoroi.emvada(f, [a.xoros for a in allages_xoron])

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
    enoseis.efarmose_prosarmoges(f, prosarmoges, prin, k)
    xoroi.efarmose(f, allages_xoron)
    if allages_xoron:
        xoroi_allagis = list({a.xoros.id(): a.xoros for a in allages_xoron}.values())
        emvada_meta = xoroi.emvada(f, xoroi_allagis)
        xoroi.ananeose_qto(f, xoroi_allagis)
        for sp in sorted(xoroi_allagis, key=lambda x: str(x.GlobalId)):
            g = str(sp.GlobalId)
            ap.xoroi.append(
                {
                    "globalid": g,
                    "onoma": str(sp.Name or ""),
                    "emvado_prin_m2": emvada_prin.get(g),
                    "emvado_meta_m2": emvada_meta.get(g),
                }
            )
    if bool(par["xoroi_aftomata"]) and anamenomeni:
        ap.eurimata.extend(xoroi.ananeose_oria(f, float(par["anoxi_orion_xor01_m"])))
    meta = {str(e.GlobalId): _pinakas_si(f, e) for e in f.by_type("IfcProduct") if e.ObjectPlacement is not None}
    _elegxos_diaforon(prin, meta, anamenomeni, anoxi, guids(f))
    if anamenomeni:
        f.write(str(ifc_exodos))

    # BCF (απόφαση 4)
    me_aitima = {a.thema_id for a in aitimata if a.thema_id}
    ap.themata_xoris_aitima = sorted(
        g for g, th in themata.items() if _einai_metakinisi(th, etiketa) and g not in me_aitima
    )
    for g, tids in sorted(aitia.items()):
        for tid in tids:
            if tid not in themata:
                ap.eurimata.append(f"MET-ΘΕΜΑ: το θέμα {tid} δεν υπάρχει στο BCF")
                continue
            sxolia.setdefault(tid, []).append(
                f"εφαρμόστηκε στο {ekdosi}: μετακινήθηκε το {g} ({perigrafi(anamenomeni[g])})"
            )
    if bcf_arxeio is not None and bcf_exodos is not None and (sxolia or nea):
        allages = {tid: (themata[tid].markup, "\n".join(sx)) for tid, sx in sorted(sxolia.items()) if tid in themata}
        bcf.grapse(
            bcf_arxeio,
            bcf_exodos,
            allages,
            par["katastasi_meta"],
            par["syggrafeas_sxoliou"],
            katastaseis=katastaseis,
            nea=nea,
        )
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
