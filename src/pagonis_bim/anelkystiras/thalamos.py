# mypy: disallow-untyped-calls=False
"""Γεννήτορας IFC ανελκυστήρα (ΑΝΕΛ-01 φάση 2, #348): ο επιλεγμένος τύπος μπαίνει στο φρεάτιο που μετρήθηκε.

Έξοδος = **νέο, ξεχωριστό IFC** (ποτέ αλλαγή του IFC του έργου). Περιέχει:

- ``IfcTransportElement`` (ELEVATOR) με ``IfcTransportElementType`` (όνομα = id τύπου του καταλόγου), στον όροφο της
  κατώτερης στάσης, με ``ObjectPlacement`` στο κέντρο του δαπέδου του θαλάμου στην κατώτερη στάση και σώμα το δάπεδο
  του θαλάμου: έτσι γίνεται feature στο 3D και εκεί φτάνει το ``arth`` (#435)· ``PAG_Anelkystiras`` (τύπος, πηγή
  κατασκευαστή, παράμετροι που χρησιμοποιήθηκαν, μέτρηση φρεατίου).
- μέρη με ``IfcRelAggregates``: θάλαμος (οροφή, 3 τοιχώματα, μέτωπο με πόρτα ``IfcDoor`` και υπέρθυρο),
  μπουτονιέρα, καθρέφτης (``PAG_Anelkystiras.Meros`` = ``THALAMOS`` ώστε το GLB να τα μαζέψει σε έναν κόμβο που
  κινείται κατακόρυφα).
- δύο ράγες οδηγοί ``IfcMember`` σε όλο το ύψος του φρεατίου (``Meros`` = ``RAGA``), **nested** (``IfcRelNests``) στον
  ανελκυστήρα, όχι μέρη του aggregate: η σχέση μένει στο IFC, αλλά ο ``goneas`` του GLB (μόνο aggregate) δεν τις βάζει
  στα κινούμενα μέρη του θαλάμου (ΚΙΝ-06, #435).
- ``PAGONIS_Arthrosi`` στον ανελκυστήρα (ΚΙΝ-06, #435): ``PRISMATIC`` σε άξονα +Z από την αρχή του (κέντρο του
  δαπέδου του θαλάμου), όρια από την κατώτερη (0) ως την ανώτερη στάση, ``Stops`` = οι στάθμες των στάσεων
  (IfcLengthMeasure, Z του κόσμου). Με λιγότερες από δύο διακριτές στάθμες δεν γράφεται (εύρημα με τον λόγο).
- ένας ``IfcBuildingStorey`` ανά στάση (στάθμη = κάτω πλευρά θύρας)· η στάση του θαλάμου = η κατώτερη.

Η τοποθέτηση είναι παραμετρική από τη μέτρηση: το κέντρο και η πλευρά της θύρας προέρχονται από το ``Freatio``, ο
θάλαμος κολλά στον τοίχο της θύρας με κενό κατωφλίου, οι ράγες μπαίνουν στα πλάγια του θαλάμου. Οι τιμές σχεδίασης
είναι παράμετροι (``parametroi.json``, ΠΑΡ-01)· ό,τι δεν χωρά βγαίνει ως εύρημα. Γεωμετρία ``IfcTriangulatedFaceSet``
(μόνο αυτή περνά στο 3D της σελίδας)· στάσεις ταξινομημένες κατά στάθμη. Συντεταγμένες αρχείου σε m· οι
τιμές των Pset σε mm. GlobalId ντετερμινιστικά (ίδια είσοδος ⇒ ίδιο IFC εκτός από την επικεφαλίδα).
"""

from __future__ import annotations

import itertools
import uuid
from dataclasses import dataclass, field
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.nest
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.api.unit
import ifcopenshell.guid
import ifcopenshell.ifcopenshell_wrapper
import ifcopenshell.util.element
import numpy as np

from .freatio import Freatio, Stasi
from .katalogos import Typos

PSET = "PAG_Anelkystiras"
PSET_ARTHROSI = "PAGONIS_Arthrosi"  # docs/psets/PAGONIS_Arthrosi.md
# ΠΑΡ-01: πηγή των ορίων pit / headroom. Οι αριθμοί έρχονται από τον κατάλογο του κατασκευαστή (pit_min_mm,
# headroom_min_mm ανά ύψος θαλάμου)· ο κατάλογος δεν έχει επαληθευτεί ακόμη με το PDF (ADR-0002).
PIGI_ORION = (
    "EN 81-20/50 (κάτω και άνω χώρος φρεατίου) · τιμές: κατάλογος κατασκευαστή, μη επαληθευμένες με PDF (ADR-0002)"
)
PROSARMOGEAS = "pagonis_bim.anelkystiras 1.0"
_ROLOS = {
    "οροφή": "CARCEILING",
    "πίσω τοίχωμα": "CARWALL",
    "πλάγιο τοίχωμα": "CARWALL",
    "μέτωπο": "CARFRONT",
    "υπέρθυρο": "CARFRONT",
    "μπουτονιέρα": "CAROPERATINGPANEL",
    "καθρέφτης": "CARMIRROR",
}
_NS = uuid.UUID("3c8e1d52-7a4b-4f60-9b2e-6d1c0a48f348")  # ΑΝΕΛ-01: χώρος ονομάτων για τα GlobalId


@dataclass
class Apotelesma:
    ifc: Any
    evrimata: list[str] = field(default_factory=list)
    meri: dict[str, int] = field(default_factory=dict)
    thesi: dict[str, Any] = field(default_factory=dict)


# κουτί: κορυφές 0–3 κάτω, 4–7 πάνω (αριστερόστροφα από πάνω)· κάθε τρίγωνο με κάθετο προς τα έξω
_TRIGONA = (
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
)  # fmt: skip


class _Xtistis:
    """Τοποθετεί ορθογώνια κουτιά σε συντεταγμένες **κόσμου** (m) με ανταλλαγή αξόνων: ``a`` = ο άξονας κάθετος στον
    τοίχο της θύρας, ``b`` = ο άξονας κατά μήκος του."""

    def __init__(self, f: Any, ctx: Any, a: int) -> None:
        self.f, self.ctx, self.a, self.b = f, ctx, a, 1 - a

    def soma(self, lo: list[float], hi: list[float]) -> Any:
        """Κλειστό ορθογώνιο ``IfcTriangulatedFaceSet`` από το ``lo`` ως το ``hi`` (τοπικές συντεταγμένες, m), με τα
        τρίγωνα προς τα έξω. Τρίγωνα και όχι extrusion: μόνο αυτά περνούν στο 3D της σελίδας (ifc_se_montelo3d)."""
        v = [
            (x, y, z)
            for z in (lo[2], hi[2])
            for x, y in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))
        ]
        fs = self.f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=self.f.create_entity("IfcCartesianPointList3D", CoordList=v),
            Closed=True,
            CoordIndex=[(a + 1, b + 1, c + 1) for a, b, c in _TRIGONA],
        )
        return self.f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=self.ctx,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )

    def oria(
        self, ia: tuple[float, float], ib: tuple[float, float], iz: tuple[float, float]
    ) -> tuple[list[float], list[float]]:
        lo = [0.0, 0.0, iz[0]]
        hi = [0.0, 0.0, iz[1]]
        lo[self.a], hi[self.a] = min(ia), max(ia)
        lo[self.b], hi[self.b] = min(ib), max(ib)
        return lo, hi

    def kouti(
        self, cls: str, onoma: str, ia: tuple[float, float], ib: tuple[float, float], iz: tuple[float, float]
    ) -> Any:
        lo, hi = self.oria(ia, ib, iz)
        e = ifcopenshell.api.root.create_entity(self.f, ifc_class=cls, name=onoma)
        rep = self.soma([0.0, 0.0, 0.0], [h - x for x, h in zip(lo, hi, strict=True)])
        ifcopenshell.api.geometry.assign_representation(self.f, product=e, representation=rep)
        m = np.eye(4)
        m[0, 3], m[1, 3], m[2, 3] = lo
        ifcopenshell.api.geometry.edit_object_placement(self.f, product=e, matrix=m)
        return e


def _pset(f: Any, e: Any, onoma: str, timai: dict[str, Any]) -> None:
    ifcopenshell.api.pset.edit_pset(f, pset=ifcopenshell.api.pset.add_pset(f, product=e, name=onoma), properties=timai)


def _mm(x: float) -> float:
    return round(x, 1)


def _mia(f: Any, onoma: str, v: Any, tp: str) -> Any:
    return f.create_entity("IfcPropertySingleValue", Name=onoma, NominalValue=f.create_entity(tp, v))


def _lista(f: Any, onoma: str, v: list[float], tp: str) -> Any:
    return f.create_entity("IfcPropertyListValue", Name=onoma, ListValues=[f.create_entity(tp, float(x)) for x in v])


def _stathmi_m(st: Stasi) -> float:
    """Στάθμη στάσης σε m, στρογγυλεμένη στο 0,1 mm όπως όλες οι μετρήσεις (ίδια για τη γεωμετρία και τα Stops)."""
    return round(st.stathmi_mm, 1) / 1000.0


def _arthrosi(f: Any, lift: Any, staseis_m: list[float], leitourgia: str) -> None:
    """``PAGONIS_Arthrosi`` του θαλάμου: PRISMATIC σε +Z, LowerLimit 0 (κατώτερη στάση, εκεί χτίζεται ο θάλαμος),
    UpperLimit = διαδρομή ως την ανώτερη στάση, ``Stops`` = στάθμες κόσμου (μονάδα του αρχείου = m).
    ``AxisLocation`` στο τοπικό σύστημα του ανελκυστήρα: η αρχή του (κέντρο του δαπέδου στην κατώτερη στάση)."""
    idiotites = [
        _mia(f, "JointType", "PRISMATIC", "IfcLabel"),
        _lista(f, "AxisLocation", [0.0, 0.0, 0.0], "IfcReal"),
        _lista(f, "AxisDirection", [0.0, 0.0, 1.0], "IfcReal"),
        _mia(f, "LowerLimit", 0.0, "IfcLengthMeasure"),
        _mia(f, "UpperLimit", staseis_m[-1] - staseis_m[0], "IfcLengthMeasure"),
        _mia(f, "DefaultValue", 0.0, "IfcNormalisedRatioMeasure"),
        _mia(f, "Mode", leitourgia, "IfcLabel"),
        _lista(f, "Stops", staseis_m, "IfcLengthMeasure"),
    ]
    pset = f.create_entity(
        "IfcPropertySet", GlobalId=ifcopenshell.guid.new(), Name=PSET_ARTHROSI, HasProperties=idiotites
    )
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=[lift],
        RelatingPropertyDefinition=pset,
    )


def _tropoi_portas(schema: str) -> set[str]:
    """Οι τυποποιημένοι τρόποι λειτουργίας πόρτας του σχήματος (``IfcDoorTypeOperationEnum`` χωρίς USERDEFINED /
    NOTDEFINED): μόνο αυτοί περνούν το A01 του ``ids/ARTHROSEIS.ids`` χωρίς ``PAGONIS_Arthrosi``."""
    enum = ifcopenshell.ifcopenshell_wrapper.schema_by_name(schema).declaration_by_name("IfcDoorTypeOperationEnum")
    tropoi = enum.as_enumeration_type()
    if tropoi is None:  # pragma: no cover - το σχήμα του IFC 4.3 το έχει πάντα
        raise RuntimeError(f"το σχήμα {schema} δεν έχει IfcDoorTypeOperationEnum")
    return set(tropoi.enumeration_items()) - {"USERDEFINED", "NOTDEFINED"}


def elegxos_arthrosis(lift: Any) -> list[str]:
    """Τα σφάλματα της ``PAGONIS_Arthrosi`` ενός ανελκυστήρα που **δεν** πιάνει το IDS (A07: το IDS 1.0 δεν ελέγχει
    τιμές λίστας): κατακόρυφος άξονας +Z, ``Stops`` αύξουσες, ``LowerLimit`` 0, ``UpperLimit`` = διαδρομή,
    ``DefaultValue`` 0 (ο θάλαμος χτίζεται στην κατώτερη στάση, ``anelkystiras.js`` του pagonis-elegxoi)."""
    ps = ifcopenshell.util.element.get_psets(lift).get(PSET_ARTHROSI)
    if ps is None:
        return [f"χωρίς {PSET_ARTHROSI}"]
    lathi: list[str] = []
    if ps.get("JointType") != "PRISMATIC":
        lathi.append(f"JointType {ps.get('JointType')!r}: θέλει PRISMATIC")
    axonas = ps.get("AxisDirection")
    if axonas is None or len(axonas) != 3 or any(abs(a - b) > 1e-9 for a, b in zip(axonas, (0, 0, 1), strict=True)):
        lathi.append(f"AxisDirection {axonas}: θέλει κατακόρυφο (0, 0, 1)")
    stops = ps.get("Stops") or []
    if len(stops) < 2 or any(b <= a for a, b in itertools.pairwise(stops)):
        lathi.append(f"Stops {stops}: θέλει τουλάχιστον δύο στάθμες σε αύξουσα σειρά")
    elif ps.get("UpperLimit") is None:
        lathi.append(f"λείπει το UpperLimit: θέλει τη διαδρομή {stops[-1] - stops[0]}")
    elif abs(ps["UpperLimit"] - (stops[-1] - stops[0])) > 1e-6:
        lathi.append(f"UpperLimit {ps['UpperLimit']}: θέλει τη διαδρομή {stops[-1] - stops[0]}")
    if ps.get("LowerLimit") != 0.0:
        lathi.append(f"LowerLimit {ps.get('LowerLimit')}: θέλει 0 (κατώτερη στάση)")
    if ps.get("DefaultValue") != 0.0:
        lathi.append(f"DefaultValue {ps.get('DefaultValue')}: θέλει 0 (ο θάλαμος είναι χτισμένος στην κατώτερη στάση)")
    return [f"{PSET_ARTHROSI}: {x}" for x in lathi]


def elegxos_portas(porta: Any, tropoi: set[str]) -> list[str]:
    """Σφάλμα όταν ο τρόπος λειτουργίας (``OperationType``) της πόρτας του θαλάμου, όπως γράφτηκε στο IFC, λείπει ή δεν
    είναι τυποποιημένος (``tropoi``): χωρίς αυτόν η πόρτα δεν έχει άρθρωση να κινηθεί."""
    if porta.OperationType in tropoi:
        return []
    return [f"πόρτα θαλάμου: OperationType {porta.OperationType!r}, θέλει τυποποιημένο τρόπο λειτουργίας"]


def elegxoi_orion(fr: Freatio, t: Typos) -> list[dict[str, Any]]:
    """Έλεγχοι pit / headroom του φρεατίου έναντι των ελαχίστων του τύπου (mm). Κάθε εγγραφή: ``kritirio``,
    ``timi_mm`` (μέτρηση), ``orio_mm`` (ελάχιστο καταλόγου), ``ok``, ``pigi``.
    Χωρίς μέτρηση ⇒ ``timi_mm`` None, ok False."""
    ekt = []
    for kritirio, timi, orio in (("pit", fr.pit_mm, t.pit_min), ("headroom", fr.headroom_mm, t.headroom_min)):
        ekt.append(
            {
                "kritirio": kritirio,
                "timi_mm": None if timi is None else _mm(timi),
                "orio_mm": float(orio),
                "ok": timi is not None and timi >= orio,
                "pigi": PIGI_ORION,
            }
        )
    return ekt


def evrimata_orion(orion: list[dict[str, Any]], typos_id: str) -> list[str]:
    """Ευρήματα με πηγή για τους ελέγχους ``elegxoi_orion`` που απέτυχαν· χωρίς μέτρηση το μήνυμα το λέει ρητά."""
    ev: list[str] = []
    for og in orion:
        if og["ok"]:
            continue
        if og["timi_mm"] is None:
            ev.append(
                f"{og['kritirio']}: η μέτρηση λείπει (ελάχιστο {og['orio_mm']:.0f} mm του τύπου {typos_id}, "
                f"{PIGI_ORION})"
            )
        else:
            ev.append(
                f"{og['kritirio']}: μέτρηση {og['timi_mm']} mm < ελάχιστο {og['orio_mm']:.0f} mm "
                f"του τύπου {typos_id} ({PIGI_ORION})"
            )
    return ev


def ftiaxe(fr: Freatio, t: Typos, par: dict[str, Any]) -> Apotelesma:
    """Νέο IFC με τον ανελκυστήρα τύπου ``t`` στο φρεάτιο ``fr``· ``par`` = τιμές του ``parametroi.json``.
    ValueError αν το φρεάτιο δεν έχει στάσεις ή ο τύπος δεν χωρά στη μέτρηση (W, D)."""
    if not fr.staseis:
        raise ValueError("το φρεάτιο δεν έχει στάσεις")
    staseis = sorted(fr.staseis, key=lambda st: st.stathmi_mm)  # αύξουσες, όποια κι αν είναι η σειρά της μέτρησης
    if t.freatio_w > fr.W_mm or t.freatio_d > fr.D_mm:
        raise ValueError(
            f"ο τύπος {t.id} ({t.freatio_w}×{t.freatio_d}) δεν χωρά στο φρεάτιο {fr.W_mm:.0f}×{fr.D_mm:.0f} mm"
        )
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    if par["porta_leitourgia"] not in _tropoi_portas(f.schema_identifier):
        raise ValueError(
            f"porta_leitourgia {par['porta_leitourgia']!r}: θέλει τυποποιημένο IfcDoorTypeOperationEnum του IFC 4.3"
            " (όχι USERDEFINED / NOTDEFINED, A01 του ARTHROSEIS.ids)"
        )
    f.header.file_name.time_stamp = "2026-01-01T00:00:00"
    f.header.file_name.preprocessor_version = PROSARMOGEAS
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="Ανελκυστήρας")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    topos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="Οικόπεδο")
    ifcopenshell.api.aggregate.assign_object(f, products=[topos], relating_object=ergo)
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="Κτίριο")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=topos)
    orofoi: dict[str, Any] = {}
    for st in staseis:  # κατά αύξουσα στάθμη· δύο στάσεις του ίδιου ορόφου κρατούν την πρώτη
        if st.orofos not in orofoi:
            o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=st.orofos)
            o.Elevation = st.stathmi_mm / 1000.0
            ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
            orofoi[st.orofos] = o

    # --- γεωμετρία σε m ---------------------------------------------------------------------------------------
    a = 0 if fr.pleura_portas[1] == "X" else 1
    s = +1.0 if fr.pleura_portas[0] == "-" else -1.0  # προς τα πού εκτείνεται το φρεάτιο από τον τοίχο της θύρας
    k = 1.0 / 1000.0
    ca, cb = fr.kentro_mm[a] * k, fr.kentro_mm[1 - a] * k
    tixos_porta = ca - s * fr.D_mm * k / 2  # η επίπεδη όψη του τοίχου της θύρας (πλευρά φρεατίου)
    z0 = _stathmi_m(staseis[0])  # κατώτερη στάση: εκεί χτίζεται ο θάλαμος
    keno = par["keno_katofliou_mm"] * k
    pax = par["thalamos_pachos_toichou_mm"] * k
    wc, dc, ch = t.thalamos_w * k, t.thalamos_d * k, par["ypsos_thalamou_mm"] * k
    front = tixos_porta + s * keno
    back = front + s * dc
    ia_full = (front, back)
    ib_full = (cb - wc / 2, cb + wc / 2)
    z_dap = (z0, z0 + pax)
    z_oro = (z0 + pax + ch, z0 + 2 * pax + ch)
    x = _Xtistis(f, ctx, a)
    evrimata: list[str] = []
    meri: list[Any] = []

    def thalamos(
        cls: str, onoma: str, ia: tuple[float, float], ib: tuple[float, float], iz: tuple[float, float]
    ) -> Any:
        e = x.kouti(cls, onoma, ia, ib, iz)
        if cls == "IfcBuildingElementProxy":
            e.PredefinedType, e.ObjectType = "USERDEFINED", _ROLOS.get(onoma.split(" · ")[1].rstrip(" 12"), "CARPART")
        _pset(f, e, PSET, {"Meros": "THALAMOS"})
        meri.append(e)
        return e

    thalamos("IfcBuildingElementProxy", "Θάλαμος · οροφή", ia_full, ib_full, z_oro)
    thalamos("IfcBuildingElementProxy", "Θάλαμος · πίσω τοίχωμα", (back - s * pax, back), ib_full, (z_dap[1], z_oro[0]))
    for i, (lo, hi) in enumerate(((ib_full[0], ib_full[0] + pax), (ib_full[1] - pax, ib_full[1]))):
        thalamos(
            "IfcBuildingElementProxy", f"Θάλαμος · πλάγιο τοίχωμα {i + 1}", ia_full, (lo, hi), (z_dap[1], z_oro[0])
        )
    # μέτωπο: πόρτα στο κέντρο, τοιχώματα δεξιά / αριστερά, υπέρθυρο από πάνω
    pw = min(t.porta * k, wc - 2 * pax)
    if pw < t.porta * k:
        evrimata.append(f"η πόρτα {t.porta} mm δεν χωρά στο μέτωπο του θαλάμου: μπήκε {pw / k:.0f} mm")
    ph = min(par["portas_ypsos_mm"] * k, ch)
    ia_met = (front, front + s * pax)
    z_p = (z_dap[1], z_dap[1] + ph)
    porta = thalamos("IfcDoor", "Θάλαμος · πόρτα", ia_met, (cb - pw / 2, cb + pw / 2), z_p)
    porta.OverallWidth, porta.OverallHeight = pw, ph  # μονάδα μήκους αρχείου = m
    porta.PredefinedType, porta.OperationType = "DOOR", par["porta_leitourgia"]  # A01 του ARTHROSEIS.ids (#440)
    evrimata += elegxos_portas(porta, _tropoi_portas(f.schema_identifier))  # αυτοέλεγχος του γραμμένου στοιχείου
    if (wc - pw) / 2 - pax > 0:
        for i, (lo, hi) in enumerate(((ib_full[0], cb - pw / 2), (cb + pw / 2, ib_full[1]))):
            thalamos("IfcBuildingElementProxy", f"Θάλαμος · μέτωπο {i + 1}", ia_met, (lo, hi), (z_dap[1], z_oro[0]))
    if z_p[1] < z_oro[0]:
        thalamos("IfcBuildingElementProxy", "Θάλαμος · υπέρθυρο", ia_met, ib_full, (z_p[1], z_oro[0]))
    # μπουτονιέρα στο πλάγιο τοίχωμα 2, καθρέφτης στο πίσω
    mp = par["mpoutoniera_pachos_mm"] * k
    mz = z_dap[1] + par["mpoutoniera_ypsos_mm"] * k
    ma = front + s * par["mpoutoniera_apo_portas_mm"] * k
    mw = par["mpoutoniera_platos_mm"] * k
    thalamos(
        "IfcBuildingElementProxy",
        "Θάλαμος · μπουτονιέρα",
        (ma, ma + s * mw),
        (ib_full[1] - pax - mp, ib_full[1] - pax),
        (mz, min(mz + par["mpoutoniera_ypsos_plakas_mm"] * k, z_oro[0])),
    )
    kw = min(par["kathreftis_platos_mm"] * k, wc - 2 * pax)
    kp = par["kathreftis_pachos_mm"] * k
    kz = z_dap[1] + par["kathreftis_ypsos_arxi_mm"] * k
    thalamos(
        "IfcBuildingElementProxy",
        "Θάλαμος · καθρέφτης",
        (back - s * (pax + kp), back - s * pax),
        (cb - kw / 2, cb + kw / 2),
        (kz, min(kz + par["kathreftis_ypsos_mm"] * k, z_oro[0])),
    )
    # ράγες οδηγοί: στα πλάγια του θαλάμου, στο μέσο του βάθους του, από το pit ως την οροφή του φρεατίου
    rp, rv = par["reil_platos_mm"] * k, par["reil_vathos_mm"] * k
    plagio_keno = (fr.W_mm * k - wc) / 2
    if plagio_keno < rv:
        evrimata.append(f"το πλάγιο κενό {plagio_keno / k:.0f} mm δεν χωρά τη ράγα βάθους {rv / k:.0f} mm")
    z_kato = z0 - (fr.pit_mm or 0.0) * k
    z_pano = _stathmi_m(staseis[-1]) + (fr.headroom_mm or 0.0) * k
    mesi = (front + back) / 2
    ragez = []
    for i, ib in enumerate(((ib_full[0] - rv, ib_full[0]), (ib_full[1], ib_full[1] + rv))):
        r = x.kouti("IfcMember", f"Ράγα οδηγός {i + 1}", (mesi - rp / 2, mesi + rp / 2), ib, (z_kato, z_pano))
        r.PredefinedType, r.ObjectType = "USERDEFINED", "GUIDERAIL"
        _pset(f, r, PSET, {"Meros": "RAGA"})
        ragez.append(r)

    # --- το στοιχείο, ο τύπος, τα Pset -------------------------------------------------------------------------
    lift = ifcopenshell.api.root.create_entity(
        f, ifc_class="IfcTransportElement", name="Ανελκυστήρας", predefined_type="ELEVATOR"
    )
    # ο ίδιος ο ανελκυστήρας έχει θέση και σώμα, ώστε να γίνει feature στο 3D (εκεί πάει το `arth`, #435): θέση το
    # κέντρο του δαπέδου στην κατώτερη στάση, σώμα το δάπεδο του θαλάμου (κάτω άκρο = στάθμη της στάσης)
    simeio = [0.0, 0.0, z0]
    simeio[a], simeio[1 - a] = (front + back) / 2, cb
    m_lift = np.eye(4)
    m_lift[:3, 3] = simeio
    ifcopenshell.api.geometry.edit_object_placement(f, product=lift, matrix=m_lift)
    lo, hi = x.oria(ia_full, ib_full, z_dap)
    soma = x.soma([v - c for v, c in zip(lo, simeio, strict=True)], [v - c for v, c in zip(hi, simeio, strict=True)])
    ifcopenshell.api.geometry.assign_representation(f, product=lift, representation=soma)
    typ = ifcopenshell.api.root.create_entity(
        f, ifc_class="IfcTransportElementType", name=t.id, predefined_type="ELEVATOR"
    )
    ifcopenshell.api.type.assign_type(f, related_objects=[lift], relating_type=typ)
    lift.PredefinedType = "ELEVATOR"  # assign_type το καθαρίζει
    for m in meri:  # ένα-ένα: η assign_object με λίστα περνά από set (τυχαία σειρά)
        ifcopenshell.api.aggregate.assign_object(f, products=[m], relating_object=lift)
    for r in ragez:  # nested, όχι aggregate: δεν κινούνται με τον θάλαμο (ΚΙΝ-06)
        ifcopenshell.api.nest.assign_object(f, related_objects=[r], relating_object=lift)
    ifcopenshell.api.spatial.assign_container(f, products=[lift], relating_structure=orofoi[staseis[0].orofos])
    for o in orofoi.values():  # οι υπόλοιποι όροφοι: αναφορά (ο ανελκυστήρας τους εξυπηρετεί)
        if o is not orofoi[staseis[0].orofos]:
            ifcopenshell.api.spatial.reference_structure(f, products=[lift], relating_structure=o)
    _pset(f, typ, "Pset_ManufacturerTypeInformation", {"Manufacturer": t.kataskevastis, "ModelLabel": t.oikogeneia})
    xoris = {  # ό,τι δεν μετρήθηκε δεν γράφεται (ποτέ 0)· το εύρημα το λέει ήδη η επιλογή
        "EN81_70_Typos": t.en81_70,
        "Pit_mm": None if fr.pit_mm is None else _mm(fr.pit_mm),
        "Headroom_mm": None if fr.headroom_mm is None else _mm(fr.headroom_mm),
    }
    idiotites_pag: dict[str, Any] = {
        "TyposId": t.id,
        "Kataskevastis": t.kataskevastis,
        "PigiKataskevasti": t.pigi_url,
        "Fortio_kg": t.fortio_kg,
        "Atoma": t.atoma,
        "Thalamos_W_mm": t.thalamos_w,
        "Thalamos_D_mm": t.thalamos_d,
        "Porta_mm": t.porta,
        "Taxytita_ms": t.taxytita_ms,
        "Freatio_W_mm": _mm(fr.W_mm),
        "Freatio_D_mm": _mm(fr.D_mm),
        "Diadromi_mm": _mm(fr.diadromi_mm),
        "Staseis": len(fr.staseis),
        "PleuraPortas": fr.pleura_portas,
        "YpsosThalamou_mm": _mm(ch / k),
        "KenoKatofliou_mm": _mm(keno / k),
        "Reil_mm": f"{par['reil_platos_mm']}x{par['reil_vathos_mm']}",
        "Pit_Min_mm": float(t.pit_min),
        "Headroom_Min_mm": float(t.headroom_min),
        "PigiOrion": PIGI_ORION,
        "Prosarmogeas": PROSARMOGEAS,
        **{kl: v for kl, v in xoris.items() if v is not None},
    }
    _pset(f, lift, PSET, idiotites_pag)
    _pset(f, lift, "Pset_TransportElementCommon", {"CapacityPeople": t.atoma, "CapacityWeight": float(t.fortio_kg)})
    _pset(f, lift, "Pset_TransportElementElevator", {"ClearWidth": wc, "ClearDepth": dc, "ClearHeight": ch})
    stathmes: list[float] = []
    for st in staseis:  # διακριτές στάθμες (m), αύξουσες· δύο στάσεις στην ίδια στάθμη = μία
        z = _stathmi_m(st)
        if not stathmes or z - stathmes[-1] > 1e-6:
            stathmes.append(z)
    if len(stathmes) >= 2:
        _arthrosi(f, lift, stathmes, par["arthrosi_leitourgia"])
        evrimata += elegxos_arthrosis(lift)  # αυτοέλεγχος: ό,τι δεν ελέγχει το IDS (τιμές λίστας)
    else:
        evrimata.append(f"μία μόνο στάθμη στάσης: ο θάλαμος δεν κινείται, χωρίς {PSET_ARTHROSI}")
    orion = elegxoi_orion(fr, t)
    evrimata += evrimata_orion(orion, t.id)
    for r in (*f.by_type("IfcRelAggregates"), *f.by_type("IfcRelDefinesByType"), *f.by_type("IfcRelNests")):
        r.RelatedObjects = tuple(sorted(r.RelatedObjects, key=lambda e: e.id()))
    for r in f.by_type("IfcRelContainedInSpatialStructure"):
        r.RelatedElements = tuple(sorted(r.RelatedElements, key=lambda e: e.id()))
    ua = f.by_type("IfcUnitAssignment")[0]
    ua.Units = tuple(sorted(ua.Units, key=lambda e: e.id()))  # το assign_unit τις βγάζει από set
    # ντετερμινιστικά GlobalId (όλα τα IfcRoot, με τη σειρά δημιουργίας)
    for i, e in enumerate(sorted(f.by_type("IfcRoot"), key=lambda e: e.id())):
        e.GlobalId = str(
            ifcopenshell.guid.compress(
                uuid.uuid5(_NS, f"{t.id}/{fr.kentro_mm}/{fr.W_mm}x{fr.D_mm}/{i}/{e.is_a()}/{e.Name}").hex
            )
        )
    return Apotelesma(
        f,
        evrimata,
        {"thalamos": len(meri), "ragez": len(ragez)},
        {
            "orion": orion,
            "front_mm": _mm(front / k),
            "back_mm": _mm(back / k),
            "kentro_mm": [_mm(ca / k), _mm(cb / k)],
            "z_kato_mm": _mm(z_kato / k),
            "z_pano_mm": _mm(z_pano / k),
            "axonas_portas": "XY"[a],
        },
    )
