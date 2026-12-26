# mypy: disallow-untyped-calls=False
"""ΡΟΛΟ-ΠΑΡ-04 (#505): παραμετρικό ρολό στο IFC: πρώτο, τυπικό και τερματικό φυλλαράκι, πλήθος από το ύψος.

Τρέχει μετά το `rola-domi` (γονέας → ρολό → κόμβος κουρτίνας → φυλλαράκια), πριν ή μετά το `rola-arthrosi`.
Για κάθε ρολό (`IfcShadingDevice` με μέρος-κόμβο ΚΟΥΡΤΙΝΑ που έχει φυλλαράκια):

* **Παράμετροι** (ΠΑΡ-01): μετρημένες από τα σημερινά φυλλαράκια (κατώτερο = τερματικό, ανώτερο = πρώτο, τα ενδιάμεσα
  = τυπικά, διάμεσοι), εκτός αν δοθούν στις ρυθμίσεις. Πλάτος των οδηγών από τα μέρη ΟΔΗΓΟΣ. Γράφονται στο
  `PAGONIS_Rolo` ενός `IfcShadingDeviceType` SHUTTER (ένας τύπος ανά σύνολο παραμέτρων και πλάτος φυλλαρακιού),
  που ανατίθεται στο ρολό με `IfcRelDefinesByType`.
* **Ύψος H** = από τη γραμμή τυλίγματος (κάτω έδρα του κουτιού, όπως στο `rola-arthrosi`) ως το κάτω άκρο του
  ανοίγματος: η οπή που γεμίζει το κούφωμα (`FillsVoids`), αλλιώς η γεωμετρία του κουφώματος-γονέα. Το κάτω άκρο των
  οδηγών είναι έλεγχος: διαφορά πάνω από `anoxi_anoigmatos` γράφεται ως εύρημα. Χωρίς οπή και γεωμετρία κουφώματος,
  το ρολό παραλείπεται με λόγο (τίποτα δεν μαντεύεται).
* **Πλήθος** τυπικών n = max(0, ⌈(H − hF − hB)/p − 1e-6⌉): ίδιο με το `kourtinaTyligmatos` της σελίδας
  (pagonis-elegxoi `public/v3/arthroseis.js`). Το ρολό σχεδιάζεται **εντελώς κατεβασμένο**: τερματικό στο κάτω άκρο
  του ανοίγματος, τυπικά ανά p από z0 + hB, πρώτο στο z0 + hB + n·p (ό,τι περισσεύει μπαίνει στο κουτί).
  Τα τυπικά είναι `IfcMappedItem` ενός `IfcRepresentationMap` του τύπου· πρώτο και τερματικό έχουν δική τους διατομή.
* **Άρθρωση**: αν ο κόμβος έχει ήδη `PAGONIS_Arthrosi` ROLL, το `UpperLimit` γίνεται H και το `DefaultValue` η
  σημερινή θέση της κουρτίνας ((κάτω κουρτίνας − z0) / H, στο 0..1). Αλλιώς τα βγάζει το `rola-arthrosi` από το νέο,
  κατεβασμένο ρολό· η σημερινή θέση γράφεται στην αναφορά (για το `--proepilogi`). Αρνητικό όριο δεν γράφεται ποτέ.

Τα παλιά φυλλαράκια σβήνονται και τα νέα παίρνουν το υλικό, το στιλ (`IfcStyledItem`) και το layer του κατώτερου
τυπικού· αν δεν έχει, δεν προστίθεται τίποτα. Pset που είχαν τα παλιά χάνονται και γράφονται στην αναφορά
(`chamena_pset`, με προειδοποίηση). Ρολό που έχει ήδη τύπο παραλείπεται με λόγο.

Έξοδος: ποτέ το ίδιο αρχείο με την είσοδο, ποτέ κάτω από `public`, άρνηση αν υπάρχει έξοδος ή
αναφορά (`<όνομα>.rola_parametriko.json`), εκτός με `antikatastasi=True`. GlobalId ντετερμινιστικά (uuid5).
"""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import uuid
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.geom as _geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.representation as urep
import ifcopenshell.util.unit as uun
import numpy as np

from .. import arthrosi_koina as ak
from ..glb_arthroseis.arthroseis import KOURTINA_OBJECTTYPE, PSET_ROLO
from ..glb_arthroseis.arthroseis import PSET as PSET_ARTHROSI
from ..ifc_koina import guid_apo, sha256_arxeiou
from ..rola_arthrosi.rola import korifes_stoixeiou
from ..toixoi.xorismos import Apotelesma

PROSARMOGEAS = "pagonis_bim.rola_parametriko 1.0"
PSET = PSET_ROLO
_NS = uuid.UUID("3b8d6f0e-5a1c-4e27-9c40-0505c0de0505")  # ΡΟΛΟ-ΠΑΡ-04: χώρος ονομάτων για τα GlobalId
_ANOXI = 1e-6  # ίδια ανοχή με το `kourtinaTyligmatos` (διαίρεση που βγαίνει ακριβώς)
MIKI = ("SlatHeight", "SlatThickness", "SlatPitch", "GuideWidth", "FirstSlatHeight", "BottomBarHeight")
DIATOMES = ("SlatProfile", "FirstSlatProfile", "BottomBarProfile")
PEDIA_PSET = (*MIKI, *DIATOMES, "DepthDirection")


@dataclass(frozen=True)
class Rythmiseis:
    """Παράμετροι (ΠΑΡ-01). None = μέτρηση από τα σημερινά φυλλαράκια· τιμή = υπερισχύει (μέτρα)."""

    slat_height: float | None = None
    slat_thickness: float | None = None
    slat_pitch: float | None = None
    first_height: float | None = None
    bottom_height: float | None = None
    guide_width: float | None = None
    # διατομές [[βάθος, ύψος], …] σε μέτρα· δίνουν και το ύψος / πάχος τους (η έκτασή τους)
    slat_profile: tuple[tuple[float, float], ...] | None = None
    first_profile: tuple[tuple[float, float], ...] | None = None
    bottom_profile: tuple[tuple[float, float], ...] | None = None
    # «χωρίς πηγή»: πλάτος οδηγού όταν το ρολό δεν έχει μέρη ΟΔΗΓΟΣ
    guide_width_xoris_odigo: float = 0.025
    # «χωρίς πηγή»: διαφορά πηγών του κάτω άκρου του ανοίγματος (οπή / κούφωμα / οδηγοί) που γράφεται ως εύρημα
    anoxi_anoigmatos: float = 0.01
    # όριο της σελίδας (`rolo_parametriko.js`): πάνω από τόσα τυπικά το ρολό παραλείπεται
    megisto: int = 2000
    # φορά του βάθους: προς τα έξω (από το κούφωμα προς την κουρτίνα)· True = η αντίθετη («χωρίς πηγή»)
    antistrofi_vathous: bool = False
    kourtina_objecttype: str = KOURTINA_OBJECTTYPE
    kouti_objecttype: str = "ΚΟΥΤΙ"
    odigos_objecttype: str = "ΟΔΗΓΟΣ"
    fyllo_objecttype: str = "ΦΥΛΛΑΡΑΚΙ"
    onoma_typou: str = "Ρολό παραμετρικό p{p_mm:g} h{h_mm:g}"
    onoma_fyllou: str = "{komvos} · {eidos}"
    pigi: str = "χωρίς πηγή"

    def elegxos(self) -> None:
        for onoma in ("slat_height", "slat_thickness", "slat_pitch", "first_height", "bottom_height", "guide_width"):
            v = getattr(self, onoma)
            if v is not None and not (isinstance(v, int | float) and math.isfinite(v) and v > 0):
                raise ValueError(f"{onoma}: θετικός αριθμός σε μέτρα, όχι «{v}»")
        for onoma in ("slat_profile", "first_profile", "bottom_profile"):
            d = getattr(self, onoma)
            if d is not None:
                _ektasi(d, onoma)
        if not (self.guide_width_xoris_odigo > 0 and self.anoxi_anoigmatos >= 0 and self.megisto > 0):
            raise ValueError("guide_width_xoris_odigo, megisto θετικά· anoxi_anoigmatos ≥ 0")
        try:
            self.onoma_typou.format(p_mm=55, h_mm=50)
            self.onoma_fyllou.format(komvos="Κ", eidos="τυπικό 1")
        except (KeyError, IndexError, ValueError) as e:
            raise ValueError(f"άκυρο πρότυπο ονόματος: {e}") from e


def fortose_rythmiseis(p: Path | None, **allages: Any) -> Rythmiseis:
    """Προεπιλογές ← JSON ← ορίσματα CLI (όσα δεν είναι None)."""
    d = ak.dedomena_rythmiseon(p, Rythmiseis, allages)
    for k in ("slat_profile", "first_profile", "bottom_profile"):
        if d.get(k) is not None:
            d[k] = tuple(tuple(float(x) for x in q) for q in d[k])
    r = Rythmiseis(**d)
    r.elegxos()
    return r


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: `<όνομα>.rola_parametriko.json`."""
    return ak.arxeio_anaforas(exodos, "rola_parametriko")


def plithos_typikon(H: float, proto: float, termatiko: float, vima: float) -> int:
    """Πλήθος τυπικών για ύψος H (μέτρα): ίδιο με το `kourtinaTyligmatos` της σελίδας για τιμή 0 (κλειστό)."""
    return max(0, math.ceil((H - proto - termatiko) / vima - _ANOXI))


def _ektasi(d: Any, onoma: str) -> tuple[float, float]:
    """(πάχος, ύψος) μιας διατομής [[βάθος, ύψος], …]· ValueError αν δεν είναι κλειστή διατομή."""
    if not isinstance(d, list | tuple) or len(d) < 3 or not all(isinstance(q, list | tuple) and len(q) == 2 for q in d):
        raise ValueError(f"{onoma}: διατομή [[βάθος, ύψος], …] με τουλάχιστον 3 σημεία")
    a = np.asarray(d, dtype=float)
    t, h = float(np.ptp(a[:, 0])), float(np.ptp(a[:, 1]))
    if t <= 0 or h <= 0:
        raise ValueError(f"{onoma}: η διατομή δεν έχει έκταση")
    return t, h


def _kanoniki(d: Any) -> list[list[float]]:
    """Διατομή με το βάθος κεντραρισμένο στο 0 και το ύψος από το 0 (όπως τη σχεδιάζει η σελίδα)."""
    a = np.asarray(d, dtype=float)
    a[:, 0] -= (a[:, 0].min() + a[:, 0].max()) / 2.0
    a[:, 1] -= a[:, 1].min()
    return [[round(float(x), 6), round(float(y), 6)] for x, y in a]


def _orthogonio(t: float, h: float) -> list[list[float]]:
    return _kanoniki([[-t / 2, 0.0], [t / 2, 0.0], [t / 2, h], [-t / 2, h]])


def _ot(e: Any) -> str:
    return str(getattr(e, "ObjectType", None) or "").strip()


def _diamesos(x: list[float]) -> float:
    return float(np.median(np.asarray(x, dtype=float)))


@dataclass
class _Fyllo:
    e: Any
    z: float  # κάτω ακμή (μ.)
    h: float  # ύψος
    t: float  # πάχος (βάθος)
    wc: float  # κέντρο βάθους
    u0: float  # αρχή κατά το πλάτος
    platos: float


def _metrisi(
    vs: list[np.ndarray[Any, Any]], kentro_koufomatos: np.ndarray[Any, Any] | None, antistrofi: bool
) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any], str]:
    """(u, w, πηγή): οριζόντια κατεύθυνση του πλάτους (κύρια συνιστώσα) και του βάθους (+Z × u), με το βάθος προς τα
    έξω: από το κέντρο του κουφώματος προς την κουρτίνα, αν το κούφωμα έχει γεωμετρία. `antistrofi` τα γυρίζει."""
    xy = np.vstack([v[:, :2] for v in vs])
    kentro = xy.mean(0)
    _, vec = np.linalg.eigh((xy - kentro).T @ (xy - kentro))
    u = vec[:, -1]
    if u[0] < -1e-9 or (abs(u[0]) <= 1e-9 and u[1] < 0):
        u = -u
    w = np.array([-u[1], u[0]])
    pigi = "χωρίς πηγή (+Z × πλάτος· το κούφωμα δεν έχει γεωμετρία)"
    if kentro_koufomatos is not None and abs(float((kentro - kentro_koufomatos) @ w)) > 1e-6:
        pigi = "γεωμετρία: από το κέντρο του κουφώματος προς την κουρτίνα"
        if float((kentro - kentro_koufomatos) @ w) < 0:
            u, w = -u, -w
    if antistrofi:
        u, w = -u, -w
        pigi += " · αντιστροφή από τις ρυθμίσεις"
    return u, w, pigi


def _platoi_odigou(pu: np.ndarray[Any, Any], kentro: float) -> list[float]:
    """Πλάτη (μ.) των οδηγών ενός στοιχείου ΟΔΗΓΟΣ, από τις προβολές των κορυφών του στο πλάτος του ρολού.

    Ένας πλευρικός οδηγός μένει στη μία πλευρά του κέντρου της κουρτίνας. Στοιχείο με κορυφές και στις δύο πλευρές
    περιέχει και τους δύο οδηγούς: μετριέται κάθε πλευρά χωριστά, όχι όλο το πλάτος του ρολού. Αν κάποια πλευρά δεν
    έχει πλάτος, δεν είναι ζεύγος οδηγών και δεν μετριέται τίποτα."""
    plevres = [x for x in (pu[pu < kentro], pu[pu >= kentro]) if x.size]
    platoi = [float(np.ptp(x)) for x in plevres]
    return platoi if min(platoi) > _ANOXI else []


def _fyllo(e: Any, v: np.ndarray[Any, Any], u: np.ndarray[Any, Any], w: np.ndarray[Any, Any]) -> _Fyllo:
    pu, pw, z = v[:, :2] @ u, v[:, :2] @ w, v[:, 2]
    return _Fyllo(
        e,
        float(z.min()),
        float(np.ptp(z)),
        float(np.ptp(pw)),
        float((pw.min() + pw.max()) / 2),
        float(pu.min()),
        float(np.ptp(pu)),
    )


def _plaisio(f: Any) -> Any:
    ctx = urep.get_context(f, "Model", "Body", "MODEL_VIEW") or urep.get_context(f, "Model", "Body")
    return ctx or next(iter(f.by_type("IfcGeometricRepresentationContext")), None)


def _stereo(f: Any, diatomi: list[list[float]], platos: float, k: float) -> Any:
    """IfcExtrudedAreaSolid: διατομή στο επίπεδο (Y = βάθος, Z = ύψος), εξώθηση κατά +X (το πλάτος)· μονάδα αρχείου."""
    simeia = [f.createIfcCartesianPoint((float(x) / k, float(y) / k)) for x, y in diatomi]
    profil = f.createIfcArbitraryClosedProfileDef("AREA", None, f.createIfcPolyline([*simeia, simeia[0]]))
    thesi = f.createIfcAxis2Placement3D(
        f.createIfcCartesianPoint((0.0, 0.0, 0.0)),
        f.createIfcDirection((1.0, 0.0, 0.0)),
        f.createIfcDirection((0.0, 1.0, 0.0)),
    )
    return f.createIfcExtrudedAreaSolid(profil, thesi, f.createIfcDirection((0.0, 0.0, 1.0)), round(platos / k, 6))


def _lista(f: Any, onoma: str, times: list[float], tp: str) -> Any:
    return f.create_entity(
        "IfcPropertyListValue", Name=onoma, ListValues=[f.create_entity(tp, float(x)) for x in times]
    )


def _korifes_trigonon(e: Any, k: float) -> np.ndarray[Any, Any] | None:
    """Κορυφές (μ., κόσμος) στοιχείου που το Body του είναι μόνο ``IfcTriangulatedFaceSet``· αλλιώς None.

    Τα σημεία είναι ήδη στο αρχείο: ίδιο αποτέλεσμα με τον πυρήνα γεωμετρίας, που σε πυκνά πλέγματα αργεί λεπτά."""
    rep = getattr(e, "Representation", None)
    body = [x for x in getattr(rep, "Representations", None) or [] if x.RepresentationIdentifier == "Body"]
    if len(body) != 1 or not body[0].Items or getattr(e, "HasOpenings", None):
        return None
    vs: list[np.ndarray[Any, Any]] = []
    for it in body[0].Items:
        if not it.is_a("IfcTriangulatedFaceSet") or getattr(it, "PnIndex", None):
            return None
        v = np.asarray(it.Coordinates.CoordList, dtype=np.float64).reshape(-1, 3)
        vs.append(v[np.unique(np.asarray(it.CoordIndex, dtype=np.int64)) - 1])
    M = np.asarray(upl.get_local_placement(e.ObjectPlacement), dtype=np.float64)
    ap: np.ndarray[Any, Any] = (np.vstack(vs) @ M[:3, :3].T + M[:3, 3]) * k
    return ap


def _korifes_koufomatos(goneas: Any, rolo: Any, korifes: Any) -> tuple[np.ndarray[Any, Any] | None, str]:
    """(κορυφές, πηγή) του κουφώματος: δική του γεωμετρία, αλλιώς των μερών του (IfcRelAggregates).

    Στο IFC η γεωμετρία ενός συναρμολογημένου κουφώματος επιτρέπεται να ανήκει μόνο στα μέρη του. Τα σκίαστρα
    (το ίδιο το ρολό, άλλο ρολό στο ίδιο κούφωμα) δεν μετρούν: δεν ορίζουν το άνοιγμα."""
    if goneas is None:
        return None, ""
    v = korifes(goneas)
    if v is not None:
        return v, f"κούφωμα {goneas.GlobalId}"
    vs: list[np.ndarray[Any, Any]] = []
    seira = list(uel.get_parts(goneas) or [])
    while seira:
        m = seira.pop()
        if m == rolo or m.is_a("IfcShadingDevice"):
            continue
        vm = korifes(m)
        if vm is not None:
            vs.append(vm)
        seira.extend(uel.get_parts(m) or [])
    return (np.vstack(vs), f"μέρη κουφώματος {goneas.GlobalId}") if vs else (None, "")


def _anoigma(
    goneas: Any, koufoma: tuple[np.ndarray[Any, Any] | None, str], korifes: Any, odigoi: list[Any], anoxi: float
) -> tuple[float | None, str, list[str], dict[str, float]]:
    """Κάτω άκρο του ανοίγματος (μ.): (z, πηγή, ευρήματα, όλες οι πηγές). Οπή → κούφωμα· οι οδηγοί μόνο έλεγχος."""
    piges: dict[str, float] = {}
    for rel in getattr(goneas, "FillsVoids", None) or []:
        v = korifes(rel.RelatingOpeningElement)
        if v is not None:
            piges.setdefault(f"οπή {rel.RelatingOpeningElement.GlobalId}", float(v[:, 2].min()))
    vg, pigi_g = koufoma
    if vg is not None:
        piges[pigi_g] = float(vg[:, 2].min())
    vo = [korifes(o) for o in odigoi]
    vo_ok = [x for x in vo if x is not None]
    elegxos = {"οδηγοί": float(min(x[:, 2].min() for x in vo_ok))} if vo_ok else {}
    if not piges:
        return None, "", [], elegxos
    pigi, z = next(iter(piges.items()))
    evrimata = [
        f"κάτω άκρο: {p} {x:.4f} μ. ≠ {pigi} {z:.4f} μ. (διαφορά {abs(x - z) * 1000:.1f} χιλ. > {anoxi * 1000:g} χιλ.)"
        for p, x in {**piges, **elegxos}.items()
        if abs(x - z) > anoxi
    ]
    return z, pigi, evrimata, {**piges, **elegxos}


def _emfanisi(e: Any) -> tuple[list[Any], list[Any]]:
    """(διαφορετικά σύνολα στιλ, layers) του σώματος `Body`, και μέσα από `IfcMappedItem`, με σταθερή σειρά."""
    stil: dict[str, Any] = {}
    layers: dict[int, Any] = {}
    seira = [x for x in (e.Representation.Representations if e.Representation else ())]
    seira = [x for x in seira if x.RepresentationIdentifier == "Body"]
    while seira:
        rep = seira.pop(0)
        for la in rep.LayerAssignments or ():
            layers[la.id()] = la
        for item in rep.Items:
            for la in item.LayerAssignment or ():
                layers[la.id()] = la
            for si in item.StyledByItem or ():
                stil.setdefault(_ypografi(si.Styles), si.Styles)
            if item.is_a("IfcMappedItem"):
                seira.append(item.MappingSource.MappedRepresentation)
    return [stil[x] for x in sorted(stil)], [layers[x] for x in sorted(layers)]


def _ypografi(styles: Any) -> str:
    """Περιεχόμενο των στιλ χωρίς αριθμούς STEP: ίδια εμφάνιση → ίδιο κείμενο."""
    return json.dumps([x.get_info(include_identifier=False, recursive=True) for x in styles], default=str)


def _se_layers(layers: list[Any], reps: list[Any]) -> None:
    for la in layers:
        la.AssignedItems = [*la.AssignedItems, *reps]


def _chamena_pset(fylla: list[Any]) -> list[dict[str, Any]]:
    """Δικά τους Pset / Qto των φυλλαρακιών που θα σβηστούν (όχι όσα έρχονται από τύπο)."""
    out: list[dict[str, Any]] = []
    for e in fylla:
        ps = uel.get_psets(e, should_inherit=False)
        if ps:
            idiotites = {n: sorted(x for x in ps[n] if x != "id") for n in sorted(ps)}
            out.append({"gid": e.GlobalId, "onoma": e.Name, "pset": idiotites})
    return out


def _arthrosi_komvou(komvos: Any) -> tuple[Any, dict[str, Any]] | None:
    """(IfcPropertySet, {Όνομα: ιδιότητα}) του `PAGONIS_Arthrosi` του κόμβου, αν υπάρχει."""
    ps = uel.get_psets(komvos, should_inherit=False).get(PSET_ARTHROSI)
    if not ps:
        return None
    pset = komvos.file.by_id(ps["id"])
    return pset, {p.Name: p for p in pset.HasProperties}


def efarmose(eisodos: Path, exodos: Path, r: Rythmiseis | None = None, *, antikatastasi: bool = False) -> Apotelesma:
    """Παραμετρικό ρολό (πρώτο / τυπικά / τερματικό, πλήθος από το ύψος του ανοίγματος) σε νέο IFC."""
    r = r or Rythmiseis()
    r.elegxos()
    eisodos, exodos = Path(eisodos), Path(exodos)
    ak.elegxos_exodou(eisodos, exodos, arxeio_anaforas(exodos), antikatastasi)
    f = ifcopenshell.open(str(eisodos))
    k = float(uun.calculate_unit_scale(f))  # μονάδα μήκους του αρχείου → μέτρα
    rythm = _geom.settings()
    rythm.set("use-world-coords", True)
    kor: dict[int, np.ndarray[Any, Any] | None] = {}

    def korifes(e: Any) -> np.ndarray[Any, Any] | None:
        if e.id() not in kor:
            v = _korifes_trigonon(e, k)
            kor[e.id()] = korifes_stoixeiou(rythm, e) if v is None else v
        return kor[e.id()]

    ctx = _plaisio(f)
    rola: list[dict[str, Any]] = []
    paraleipseis: list[dict[str, Any]] = []
    typoi: dict[str, Any] = {}
    sxeseis: dict[str, list[Any]] = {}

    komvoi: list[Any] = [
        e
        for e in f.by_type("IfcShadingDevice")
        if _ot(e) == r.kourtina_objecttype and getattr(e, "PredefinedType", None) == "USERDEFINED"
    ]
    for komvos in sorted(komvoi, key=lambda x: x.GlobalId):
        rolo = uel.get_aggregate(komvos)
        kl: dict[str, Any] = {"gid": getattr(rolo, "GlobalId", None), "onoma": getattr(rolo, "Name", None)}
        kl["komvos"] = komvos.GlobalId

        def para(logos: str, kl: dict[str, Any] = kl) -> None:
            paraleipseis.append({**kl, "logos": logos})

        if rolo is None or not rolo.is_a("IfcShadingDevice"):
            para("ο κόμβος κουρτίνας δεν είναι μέρος IfcShadingDevice (τρέξε πρώτα rola-domi)")
            continue
        yparxon: Any = uel.get_type(rolo)
        if yparxon is not None:
            exei = PSET in uel.get_psets(yparxon)
            para(
                f"το ρολό έχει ήδη τύπο {yparxon.Name or yparxon.GlobalId}"
                + (f" με {PSET}" if exei else "")
                + ": δεν αλλάζει"
            )
            continue
        fylla_e = sorted(uel.get_parts(komvos) or [], key=lambda x: x.GlobalId)
        meri = uel.get_parts(rolo) or []
        koutia = [m for m in meri if _ot(m) == r.kouti_objecttype]
        odigoi = [m for m in meri if _ot(m) == r.odigos_objecttype]
        if len(koutia) != 1:
            para(f"{len(koutia)} κουτιά (θέλει ακριβώς ένα, ObjectType «{r.kouti_objecttype}»)")
            continue
        vs = [korifes(x) for x in fylla_e]
        vk = korifes(koutia[0])
        if len(fylla_e) < 3 or vk is None or any(v is None for v in vs):
            para(f"θέλει κουτί με γεωμετρία και ≥ 3 φυλλαράκια με γεωμετρία (βρέθηκαν {len(fylla_e)})")
            continue
        vs_ok = [v for v in vs if v is not None]
        z_grammi = float(vk[:, 2].min())
        goneas = uel.get_aggregate(rolo)
        koufoma = _korifes_koufomatos(goneas, rolo, korifes)
        z0, pigi_z0, evrimata, piges_z0 = _anoigma(goneas, koufoma, korifes, odigoi, r.anoxi_anoigmatos)
        if z0 is None:
            para("χωρίς οπή ή γεωμετρία κουφώματος-γονέα (ούτε στα μέρη του): άγνωστο το κάτω άκρο του ανοίγματος")
            continue
        H = z_grammi - z0
        if H <= _ANOXI:
            para(f"το κάτω άκρο του ανοίγματος ({pigi_z0}) δεν είναι κάτω από τη γραμμή τυλίγματος")
            continue

        vg = koufoma[0]
        u, w, pigi_vathous = _metrisi(vs_ok, None if vg is None else vg[:, :2].mean(0), r.antistrofi_vathous)
        fl = sorted((_fyllo(e, v, u, w) for e, v in zip(fylla_e, vs_ok, strict=True)), key=lambda x: x.z)
        termatiko_m, proto_m, typika_m = fl[0], fl[-1], fl[1:-1]
        bimata = [b.z - a.z for a, b in itertools.pairwise(typika_m)]
        pig: dict[str, str] = {}

        def timi(onoma: str, rythmisi: Any, metrisi: float, pigi_metrisis: str, pig: dict[str, str] = pig) -> float:
            if rythmisi is not None:
                pig[onoma] = "ρυθμίσεις"
                return float(rythmisi)
            pig[onoma] = pigi_metrisis
            return metrisi

        diat: dict[str, list[list[float]]] = {}
        par: dict[str, float] = {}
        for onoma_h, onoma_d, rh, rd, metr in (
            ("SlatHeight", "SlatProfile", r.slat_height, r.slat_profile, typika_m),
            ("FirstSlatHeight", "FirstSlatProfile", r.first_height, r.first_profile, [proto_m]),
            ("BottomBarHeight", "BottomBarProfile", r.bottom_height, r.bottom_profile, [termatiko_m]),
        ):
            if rd is not None:
                t_d, h_d = _ektasi(rd, onoma_d)
                par[onoma_h], diat[onoma_d] = h_d, _kanoniki(rd)
                pig[onoma_h] = pig[onoma_d] = "ρυθμίσεις (διατομή)"
                if onoma_d == "SlatProfile":
                    par["SlatThickness"], pig["SlatThickness"] = t_d, "ρυθμίσεις (διατομή)"
                continue
            h = timi(onoma_h, rh, _diamesos([x.h for x in metr]), "μέτρηση (διάμεσος)")
            t = (
                timi("SlatThickness", r.slat_thickness, _diamesos([x.t for x in metr]), "μέτρηση (διάμεσος)")
                if onoma_d == "SlatProfile"
                else _diamesos([x.t for x in metr])
            )
            if onoma_d == "SlatProfile":
                par["SlatThickness"] = t
            par[onoma_h], diat[onoma_d] = h, _orthogonio(t, h)
            pig[onoma_d] = "ορθογώνιο από τη μέτρηση" if rh is None else "ορθογώνιο (ρυθμίσεις)"
        par["SlatPitch"] = timi(
            "SlatPitch",
            r.slat_pitch,
            _diamesos(bimata) if bimata else par["SlatHeight"],
            "μέτρηση (διάμεσος διαφοράς κάτω ακμών)" if bimata else "χωρίς πηγή (ένα τυπικό: βήμα = ύψος)",
        )
        pu_kourtinas = np.concatenate([v[:, :2] @ u for v in vs_ok])
        kentro_u = float((pu_kourtinas.min() + pu_kourtinas.max()) / 2)
        platoi_od = [
            x for v in (korifes(o) for o in odigoi) if v is not None for x in _platoi_odigou(v[:, :2] @ u, kentro_u)
        ]
        if r.guide_width is not None:
            par["GuideWidth"], pig["GuideWidth"] = float(r.guide_width), "ρυθμίσεις"
        elif platoi_od:
            par["GuideWidth"], pig["GuideWidth"] = _diamesos(platoi_od), "μέτρηση οδηγών (διάμεσος)"
        else:
            par["GuideWidth"], pig["GuideWidth"] = r.guide_width_xoris_odigo, f"{r.pigi} (χωρίς μετρήσιμα μέρη ΟΔΗΓΟΣ)"
        pig["DepthDirection"] = pigi_vathous
        par = {kk: round(v, 6) for kk, v in par.items()}
        p, hS, hF, hB = par["SlatPitch"], par["SlatHeight"], par["FirstSlatHeight"], par["BottomBarHeight"]
        n = plithos_typikon(H, hF, hB, p)
        if n > r.megisto:
            para(f"{n} τυπικά φυλλαράκια > όριο {r.megisto}")
            continue
        proeid: list[str] = []
        if hF + hB > H:
            proeid.append(f"ύψος ανοίγματος {H:.4f} μ. < πρώτο + τερματικό {hF + hB:.4f} μ.: κανένα τυπικό")

        # βάθος σε τοπικό σύστημα του ρολού (ανεξάρτητο από τον προσανατολισμό του)
        M_rolo = np.array(upl.get_local_placement(rolo.ObjectPlacement), dtype=float)
        w_top = np.linalg.inv(M_rolo[:3, :3]) @ np.array([w[0], w[1], 0.0])
        w_top = w_top / np.linalg.norm(w_top)
        dd = [round(float(x), 9) + 0.0 for x in w_top]
        platos = round(_diamesos([x.platos for x in typika_m]), 6)

        stil, layers = _emfanisi(typika_m[0].e)
        if len(stil) > 1:
            proeid.append(f"το κατώτερο τυπικό έχει {len(stil)} διαφορετικά στιλ: κρατήθηκε ένα")
        chamena = _chamena_pset(fylla_e)
        if chamena:
            onomata = sorted({n for x in chamena for n in x["pset"]})
            proeid.append(f"{len(chamena)} παλιά φυλλαράκια είχαν δικά τους Pset που χάθηκαν: {', '.join(onomata)}")

        # τύπος: ένας ανά σύνολο παραμέτρων, πλάτος και εμφάνιση (το στιλ και το layer μπαίνουν στο κοινό σώμα του)
        emfanisi = [_ypografi(stil[0]) if stil else None, sorted(la.Name for la in layers)]
        kleidi = json.dumps([par, diat, dd, platos, *([emfanisi] if stil or layers else [])], sort_keys=True)
        hs = hashlib.sha256(kleidi.encode()).hexdigest()
        if hs not in typoi:
            gt = guid_apo(_NS, hs, "typos")
            t_e = ifcopenshell.api.root.create_entity(
                f,
                ifc_class="IfcShadingDeviceType",
                name=r.onoma_typou.format(p_mm=round(p * 1000, 3), h_mm=round(hS * 1000, 3)),
                predefined_type="SHUTTER",
            )
            t_e.GlobalId = gt
            idiotites = [ak.mia(f, nm, par[nm] / k, "IfcLengthMeasure") for nm in MIKI]
            idiotites += [_lista(f, nm, [x / k for q in diat[nm] for x in q], "IfcLengthMeasure") for nm in DIATOMES]
            idiotites.append(_lista(f, "DepthDirection", dd, "IfcReal"))
            pset = f.create_entity(
                "IfcPropertySet", GlobalId=guid_apo(_NS, gt, "pset"), Name=PSET, HasProperties=idiotites
            )
            t_e.HasPropertySets = [*(t_e.HasPropertySets or []), pset]
            soma = _stereo(f, diat["SlatProfile"], platos, k)
            if stil:
                f.createIfcStyledItem(soma, stil[0], None)
            rep = f.createIfcShapeRepresentation(ctx, "Body", "SweptSolid", [soma])
            _se_layers(layers, [rep])
            xartis = f.createIfcRepresentationMap(
                f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0))), rep
            )
            t_e.RepresentationMaps = [xartis]
            typoi[hs] = t_e
        t_e = typoi[hs]
        sxeseis.setdefault(hs, []).append(rolo)
        xartis = t_e.RepresentationMaps[0]

        # νέα φυλλαράκια, εντελώς κατεβασμένα: (είδος, κλειδί GUID, κάτω ακμή, διατομή, αρχή & πλάτος)
        nea_spec: list[tuple[str, str, float, list[list[float]] | None, float, float]] = [
            ("τερματικό", "termatiko", z0, diat["BottomBarProfile"], termatiko_m.u0, termatiko_m.platos)
        ]
        u0_typ = _diamesos([x.u0 for x in typika_m])
        for i in range(n):
            nea_spec.append((f"τυπικό {i + 1}", f"typiko/{i + 1}", z0 + hB + i * p, None, u0_typ, platos))
        if H - hB - n * p > p * _ANOXI:  # όπως το `fainetai` της σελίδας: το πρώτο φαίνεται μόνο κάτω από τη γραμμή
            nea_spec.append(("πρώτο", "proto", z0 + hB + n * p, diat["FirstSlatProfile"], proto_m.u0, proto_m.platos))
        wc = _diamesos([x.wc for x in typika_m])
        yliko = uel.get_material(typika_m[0].e, should_inherit=False)
        nea: list[Any] = []
        for eidos, kl_g, z, d, u0, pl in nea_spec:
            e = ifcopenshell.api.root.create_entity(
                f,
                ifc_class="IfcShadingDevice",
                name=r.onoma_fyllou.format(komvos=komvos.Name or "", eidos=eidos),
            )
            e.GlobalId = guid_apo(_NS, komvos.GlobalId, kl_g)
            e.PredefinedType = "USERDEFINED"
            e.ObjectType = r.fyllo_objecttype
            if d is None:
                arxi = f.createIfcCartesianPoint((0.0, 0.0, 0.0))
                item = f.createIfcMappedItem(
                    xartis, f.createIfcCartesianTransformationOperator3D(None, None, arxi, 1.0, None)
                )
                rep = f.createIfcShapeRepresentation(ctx, "Body", "MappedRepresentation", [item])
            else:
                soma = _stereo(f, d, pl, k)
                if stil:
                    f.createIfcStyledItem(soma, stil[0], None)
                rep = f.createIfcShapeRepresentation(ctx, "Body", "SweptSolid", [soma])
            e.Representation = f.createIfcProductDefinitionShape(None, None, [rep])
            nea.append((e, z, u0))
        _se_layers(layers, [x[0].Representation.Representations[0] for x in nea])
        _syndese(f, [x[0] for x in nea], komvos)
        for e, z, u0 in nea:
            M = np.eye(4)
            M[:3, 0] = [u[0], u[1], 0.0]
            M[:3, 1] = [w[0], w[1], 0.0]
            M[:3, 2] = [0.0, 0.0, 1.0]
            M[:2, 3] = u * u0 + w * wc
            M[2, 3] = z
            ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=M, is_si=True)
        if yliko is not None:
            f.create_entity(
                "IfcRelAssociatesMaterial",
                GlobalId=guid_apo(_NS, komvos.GlobalId, "yliko"),
                RelatedObjects=[x[0] for x in nea],
                RelatingMaterial=yliko,
            )
        palia = [x.GlobalId for x in fylla_e]
        for x in fylla_e:
            ifcopenshell.api.root.remove_product(f, product=x)
        # το API βάζει τα μέρη σε set: σταθερή σειρά, ώστε ίδια είσοδος να δίνει ίδιο αρχείο
        for rel in komvos.IsDecomposedBy:
            rel.RelatedObjects = sorted(rel.RelatedObjects, key=lambda x: x.GlobalId)
        for la in layers:
            la.AssignedItems = sorted(la.AssignedItems, key=lambda x: x.id())

        thesi = min(1.0, max(0.0, (termatiko_m.z - z0) / H))
        arthrosi: dict[str, Any] = {"thesi_simera": round(thesi, 6)}
        ar = _arthrosi_komvou(komvos)
        if ar is None:
            arthrosi["simeiosi"] = (
                f"ο κόμβος δεν έχει {PSET_ARTHROSI}: το rola-arthrosi θα βγάλει UpperLimit = H από το νέο ρολό·"
                f" για τη σημερινή θέση: --proepilogi {round(thesi, 6)}"
            )
        else:
            _, props = ar
            jt = getattr(props.get("JointType"), "NominalValue", None)
            if jt is None or jt.wrappedValue != "ROLL" or "UpperLimit" not in props:
                evrimata.append(f"{PSET_ARTHROSI} του κόμβου δεν είναι ROLL με UpperLimit: δεν άλλαξε")
            else:
                prin = {
                    nm: float(props[nm].NominalValue.wrappedValue) * (k if nm != "DefaultValue" else 1.0)
                    for nm in ("LowerLimit", "UpperLimit", "DefaultValue")
                    if nm in props and props[nm].NominalValue is not None
                }
                props["UpperLimit"].NominalValue = f.create_entity("IfcLengthMeasure", round(H / k, 6))
                if "LowerLimit" in props:
                    props["LowerLimit"].NominalValue = f.create_entity("IfcLengthMeasure", 0.0)
                if "DefaultValue" in props:
                    props["DefaultValue"].NominalValue = f.create_entity("IfcNormalisedRatioMeasure", round(thesi, 6))
                arthrosi["prin_m"] = {kk: round(v, 6) for kk, v in prin.items()}
                arthrosi["meta_m"] = {"LowerLimit": 0.0, "UpperLimit": round(H, 6), "DefaultValue": round(thesi, 6)}
        rola.append(
            {
                **kl,
                "typos": t_e.GlobalId,
                "H_m": round(H, 6),
                "z_grammis_m": round(z_grammi, 6),
                "kato_anoigmatos": {"z_m": round(z0, 6), "pigi": pigi_z0},
                "piges_kato_m": {kk: round(v, 6) for kk, v in piges_z0.items()},
                "parametroi_m": par,
                "diatomes_m": diat,
                "DepthDirection_topiko": dd,
                "platos_m": platos,
                "piges": pig,
                "typika": n,
                "fyllarakia_prin": len(palia),
                "fyllarakia_meta": len(nea),
                "palia": palia,
                "chamena_pset": chamena,
                "emfanisi": {
                    "stil": [getattr(x, "Name", None) or x.is_a() for x in stil[0]] if stil else [],
                    "layers": [la.Name for la in layers],
                },
                "nea": [x[0].GlobalId for x in nea],
                "arthrosi": arthrosi,
                "evrimata": evrimata,
                "proeidopoiiseis": proeid,
            }
        )

    for hs, ro in sxeseis.items():
        f.create_entity(
            "IfcRelDefinesByType",
            GlobalId=guid_apo(_NS, typoi[hs].GlobalId, "rel"),
            RelatedObjects=ro,
            RelatingType=typoi[hs],
        )
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    anafora: dict[str, Any] = {
        "v": 1,
        "ergaleio": f"{PROSARMOGEAS} (ΡΟΛΟ-ΠΑΡ-04, #505)",
        "eisodos": {"arxeio": eisodos.name, "sha256": sha256_arxeiou(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": sha256_arxeiou(exodos)},
        "rythmiseis": {fl.name: getattr(r, fl.name) for fl in fields(r)} | {"pigi": r.pigi},
        "synopsi": {
            "rola": len(rola),
            "typoi": len(typoi),
            "paraleipsi": len(paraleipseis),
            "evrimata": sum(len(x["evrimata"]) for x in rola),
            "proeidopoiiseis": sum(len(x["proeidopoiiseis"]) for x in rola),
        },
        "rola": rola,
        "paraleipseis": paraleipseis,
    }
    return Apotelesma(exodos, anafora)


def _syndese(f: Any, meri: list[Any], komvos: Any) -> None:
    """IfcRelAggregates κόμβος → νέα φυλλαράκια· νέα σχέση παίρνει ντετερμινιστικό GlobalId."""
    prin = {x.id() for x in getattr(komvos, "IsDecomposedBy", None) or []}
    rel = ifcopenshell.api.aggregate.assign_object(f, products=meri, relating_object=komvos)
    if rel is not None and rel.id() not in prin:
        rel.GlobalId = guid_apo(_NS, komvos.GlobalId, "rel")
