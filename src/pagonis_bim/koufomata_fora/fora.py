# mypy: disallow-untyped-calls=False
"""ΚΙΝ-03 (#413, φάση 1): φορά ανοίγματος και τρόπος λειτουργίας των κουφωμάτων, σε ΝΕΟ IFC.

Το IFC 4.3 ορίζει τη φορά ως το **+Y του `ObjectPlacement`** του IfcDoor / IfcWindow και την πλευρά (LEFT / RIGHT)
όπως κοιτάς προς +Y (IfcDoorTypeOperationEnum, IfcWindow). Για κάθε κούφωμα η φορά αποφασίζεται με αυτή τη σειρά:

1. ρητή εξαίρεση ανά GlobalId στις ρυθμίσεις (`exaireseis`: `mesa` / `exo` / `+y` / `-y`)· υπερισχύει όλων·
2. εξωτερικό κούφωμα (`Pset_*Common.IsExternal`, αλλιώς IfcSpace μόνο από τη μία πλευρά ή εξωτερικός χώρος από την
   άλλη): παράμετρος `fora_exoterikon` (προεπιλογή `mesa`, «χωρίς πηγή»: το ρολό είναι έξω, άρα φύλλο που ανοίγει
   έξω το χτυπά). Χερούλι / μεντεσέδες είναι **έλεγχος**: διαφωνία ⇒ γραμμή `diafonia` στην αναφορά·
3. εσωτερικό κούφωμα: από τη γεωμετρία χερουλιού / μεντεσέ, με το `koufomata.apografi.analyse` (μία υλοποίηση)·
4. τίποτα από αυτά ⇒ δεν γράφεται τίποτα, παράλειψη με λόγο.

Αν το +Y δεν δείχνει στη φορά, το πλαίσιο στρέφεται 90° / 180° / 270° γύρω από το τοπικό Z· η κάτω αριστερή γωνία
του τοπικού ορθογωνίου κρατά τις ίδιες τοπικές συντεταγμένες (μένει δεξιόστροφο). Η δική του γεωμετρία
(IfcMappedItem) και τα παιδιά του (PlacementRelTo) παίρνουν την αντίστροφη: κανένα σημείο δεν κινείται στον κόσμο.

Τρόπος λειτουργίας (IFC4X3_ADD2), πάντα στο στοιχείο (το IDS `ARTHROSEIS` A01 / A02 ελέγχει το στοιχείο· ο τύπος
μένει ως έχει, γιατί ένας τύπος συνήθως καλύπτει και αριστερές και δεξιές πόρτες):
* IfcDoor.OperationType από το `leitourgia_geometrias` με όλα τα ανοιγόμενα φύλλα στη φορά που αποφασίστηκε·
* IfcWindow.PartitioningType· ανά φύλλο `Pset_WindowPanelProperties` (OperationType, PanelPosition)·
* πόρτες: ανά φύλλο `Pset_DoorPanelProperties` (PanelOperation, PanelPosition, PanelWidth)·
* τα Pset φύλλων στο ίδιο το κούφωμα όταν έχει ένα φύλλο, αλλιώς στα IfcPlate (τζάμια) κάθε φύλλου.
Κούφωμα που έχει ήδη τρόπο λειτουργίας (στο στοιχείο ή στον τύπο) δεν αλλάζει καθόλου (ούτε στροφή) και αναφέρεται.
Κανένα `PAGONIS_Arthrosi`: εδώ φτάνει το πρότυπο (`docs/psets/PAGONIS_Arthrosi.md`).

Έξοδος: ποτέ το ίδιο αρχείο με την είσοδο, ποτέ κάτω από `public`, άρνηση αν υπάρχει ήδη έξοδος ή αναφορά
(`<όνομα>.koufomata_fora.json`), εκτός με `antikatastasi=True`. GlobalId ντετερμινιστικά (uuid5).
"""

from __future__ import annotations

import json
import math
import uuid
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from shapely.geometry import Point

from ..domatia.katigoria import einai_exoterikos
from ..glb_arthroseis.arthroseis import PSET as PSET_ARTHROSI
from ..ifc_koina import guid_apo, sha256_arxeiou
from ..koufomata.apografi import (
    Koufoma,
    _einai_omada,
    _leitourgia_ifc,
    _meri,
    _onoma_orofou,
    _onoma_xorou,
    analyse,
    leitourgia_fyllon,
    leitourgia_geometrias,
)
from ..plegma import plegmata
from ..symfiliosi.geometria import apotyposa
from ..toixoi.xorismos import Apotelesma

PROSARMOGEAS = "pagonis_bim.koufomata_fora 1.0"
_APAGOREYMENOS_FAKELOS = "public"
_NS = uuid.UUID("8f3c1d52-6a47-4b9e-b0d4-0413c0de0413")  # ΚΙΝ-03: χώρος ονομάτων για τα GlobalId
_TIMES_FORAS = ("mesa", "exo")
_TIMES_EXAIRESIS = ("mesa", "exo", "+y", "-y")
_MI_GRAPSIMA = ("NOTDEFINED", "USERDEFINED", "")


@dataclass(frozen=True)
class Rythmiseis:
    """Παράμετροι (ΠΑΡ-01), όλες «χωρίς πηγή»· αλλάζουν από το αρχείο ρυθμίσεων του έργου (JSON) ή το CLI."""

    # φορά των εξωτερικών κουφωμάτων: mesa (προς τον εσωτερικό χώρο) / exo
    fora_exoterikon: str = "mesa"
    # ρητές εξαιρέσεις: GlobalId → mesa / exo / +y (όπως είναι σήμερα το +Y) / -y (ανάποδα)
    exaireseis: tuple[tuple[str, str], ...] = ()
    # απόσταση (μ.) από την παρειά του κουφώματος ως το σημείο που ψάχνει IfcSpace σε κάθε πλευρά
    apostasi_xorou: float = 0.35
    # μέγιστη γωνία (μοίρες) ανάμεσα στο +Y και την κάθετο του τοίχου / στο τοπικό Z και την κατακόρυφο
    anoxi_gonias: float = 10.0
    # ανοχή (μ.) κατά μήκος του τοίχου για να ανήκει ένα IfcPlate (τζάμι) σε φύλλο
    anoxi_fyllou: float = 0.02
    pigi: str = field(default="χωρίς πηγή")

    def elegxos(self) -> None:
        if self.fora_exoterikon not in _TIMES_FORAS:
            raise ValueError(f"fora_exoterikon: {self.fora_exoterikon!r} (επιτρέπονται {list(_TIMES_FORAS)})")
        for gid, v in self.exaireseis:
            if v not in _TIMES_EXAIRESIS:
                raise ValueError(f"exaireseis[{gid}]: {v!r} (επιτρέπονται {list(_TIMES_EXAIRESIS)})")
        if not 0.0 < self.apostasi_xorou <= 3.0:
            raise ValueError(f"apostasi_xorou εκτός (0, 3] μ.: {self.apostasi_xorou}")
        if not 0.0 < self.anoxi_gonias < 45.0:
            raise ValueError(f"anoxi_gonias εκτός (0, 45) μοίρες: {self.anoxi_gonias}")
        if not 0.0 <= self.anoxi_fyllou <= 0.2:
            raise ValueError(f"anoxi_fyllou εκτός [0, 0,2] μ.: {self.anoxi_fyllou}")


def fortose_rythmiseis(p: Path | None, **allages: Any) -> Rythmiseis:
    """Προεπιλογές ← αρχείο ρυθμίσεων (JSON, προαιρετικό) ← ορίσματα CLI (όσα δεν είναι None)."""
    d: dict[str, Any] = {}
    if p is not None:
        d = dict(json.loads(Path(p).read_text(encoding="utf-8")))
        agnosta = set(d) - {f.name for f in fields(Rythmiseis)}
        if agnosta:
            raise ValueError(f"άγνωστα κλειδιά στις ρυθμίσεις: {sorted(agnosta)}")
    d.update({k: v for k, v in allages.items() if v is not None})
    if "exaireseis" in d:
        ex = d["exaireseis"]
        d["exaireseis"] = tuple(sorted((str(k), str(v)) for k, v in (ex.items() if isinstance(ex, dict) else ex)))
    r = Rythmiseis(**d)
    r.elegxos()
    return r


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: `<όνομα>.koufomata_fora.json`."""
    return exodos.with_name(exodos.name + ".koufomata_fora.json")


def _elegxos_exodou(eisodos: Path, exodos: Path, antikatastasi: bool) -> None:
    pliris = exodos.resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {pliris}")
    if eisodos.resolve() == pliris or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    if not antikatastasi:
        for p in (exodos, arxeio_anaforas(exodos)):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


def _guid(vasi: str, kleidi: str) -> str:
    return guid_apo(_NS, vasi, kleidi)


# ---------------------------------------------------------------------------------------------------------------
# Πλευρές: εσωτερικός / εξωτερικός χώρος
# ---------------------------------------------------------------------------------------------------------------


def _is_external(e: Any) -> bool | None:
    """`IsExternal` από το Pset_DoorCommon / Pset_WindowCommon (του στοιχείου ή του τύπου)· None αν λείπει."""
    onoma = "Pset_DoorCommon" if e.is_a("IfcDoor") else "Pset_WindowCommon"
    v = uel.get_psets(e).get(onoma, {}).get("IsExternal")
    return bool(v) if isinstance(v, bool) else None


def _xoros_exoterikos(x: Any) -> bool:
    v = uel.get_psets(x).get("Pset_SpaceCommon", {}).get("IsExternal")
    return bool(v) if isinstance(v, bool) else einai_exoterikos(_onoma_xorou(x))


@dataclass
class Pleures:
    """Ο χώρος σε κάθε πλευρά (±1 κατά το `n` του `analyse`): (όνομα, εξωτερικός) ή None."""

    xoroi: dict[int, tuple[str, bool] | None]

    @property
    def mesa(self) -> int | None:
        """Η πλευρά του εσωτερικού χώρου, όταν η άλλη είναι κενή ή εξωτερική· None αν δεν ξεχωρίζει."""
        es = [s for s in (1, -1) if (x := self.xoroi.get(s)) is not None and not x[1]]
        return es[0] if len(es) == 1 else None

    @property
    def esoteriko(self) -> bool:
        return all((x := self.xoroi.get(s)) is not None and not x[1] for s in (1, -1))


def _pleures(k: Koufoma, xoroi: list[tuple[Any, Any]], r: Rythmiseis) -> Pleures:
    res: dict[int, tuple[str, bool] | None] = {}
    for s in (1, -1):
        p = Point(k.kosmos(0.0, s * (k.vathos / 2 + r.apostasi_xorou)))
        res[s] = next(((_onoma_xorou(x), _xoros_exoterikos(x)) for x, g in xoroi if g.contains(p)), None)
    return Pleures(res)


# ---------------------------------------------------------------------------------------------------------------
# Στροφή του πλαισίου κατά πολλαπλάσιο των 90° χωρίς μετακίνηση στον κόσμο
# ---------------------------------------------------------------------------------------------------------------


def _strofi(moires: int, xy: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
    """T: στροφή `moires` (πολλαπλάσιο του 90) γύρω από το Z· παλιές τοπικές = T · νέες τοπικές. Η ελάχιστη γωνία του
    τοπικού ορθογωνίου των σημείων `xy` (N × 2) έχει τις ίδιες συντεταγμένες πριν και μετά."""
    c, s = ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))[moires // 90 % 4]
    r = np.array([[c, -s], [s, c]])
    b = xy.min(axis=0) - (xy @ r).min(axis=0)  # xy @ r = (r⁻¹ · xyᵀ)ᵀ
    t = np.eye(4)
    t[:2, :2] = r
    t[:2, 3] = -r @ b
    return t + 0.0  # χωρίς −0.0


def _antistrofi(t: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
    """Αντίστροφος στερεού μετασχηματισμού, με ακριβείς συντελεστές στροφής."""
    res = np.eye(4)
    res[:3, :3] = t[:3, :3].T
    res[:3, 3] = -t[:3, :3].T @ t[:3, 3]
    return res + 0.0


def _a2p(f: Any, m: np.ndarray[Any, Any]) -> Any:
    def kat(v: Any) -> Any:
        return f.create_entity("IfcDirection", DirectionRatios=[float(x) for x in v])

    return f.create_entity(
        "IfcAxis2Placement3D",
        Location=f.create_entity("IfcCartesianPoint", Coordinates=[float(x) for x in m[:3, 3]]),
        Axis=kat(m[:3, 2]),
        RefDirection=kat(m[:3, 0]),
    )


# 2D αναπαραστάσεις (κάτοψη): τελεστής 2D, όχι 3D (IFC 4.3 IfcMappedItem: ίδια διάσταση με το περιεχόμενο)
_TYPOI_2D = {"Curve2D", "Annotation2D"}


def _einai_2d(rep: Any) -> bool:
    ctx = rep.ContextOfItems
    return rep.RepresentationType in _TYPOI_2D or (ctx is not None and ctx.ContextType == "Plan")


def _stripse(f: Any, e: Any, t: np.ndarray[Any, Any]) -> list[dict[str, Any]]:
    """Πλαίσιο → πλαίσιο·T, γεωμετρία → T⁻¹·p (IfcMappedItem), παιδιά → T⁻¹·L: τίποτα δεν κινείται στον κόσμο.
    Οι 2D αναπαραστάσεις παίρνουν τελεστή 2D. Επιστρέφει όσα δεν άλλαξαν, με λόγο (παιδιά χωρίς IfcLocalPlacement)."""
    lp = e.ObjectPlacement
    a = upl.get_axis2placement(lp.RelativePlacement)
    lp.RelativePlacement = _a2p(f, a @ t)
    g = _antistrofi(t)
    paraleipseis: list[dict[str, Any]] = []
    for p in list(lp.ReferencedByPlacements or []):
        if p.is_a("IfcLocalPlacement"):
            p.RelativePlacement = _a2p(f, g @ upl.get_axis2placement(p.RelativePlacement))
        else:
            for x in p.PlacesObject or []:
                paraleipseis.append(
                    {"gid": x.GlobalId, "logos": f"παιδί με {p.is_a()} αντί για IfcLocalPlacement: δεν στράφηκε"}
                )
    pds = e.Representation
    if pds is None:
        return paraleipseis

    def kat(*v: float) -> Any:
        return f.create_entity("IfcDirection", DirectionRatios=list(v))

    nea = []
    for rep in pds.Representations or []:
        arxi = [float(g[0, 3]), float(g[1, 3])]
        ax1, ax2 = [float(v) for v in g[:2, 0]], [float(v) for v in g[:2, 1]]
        if _einai_2d(rep):
            telestis = f.create_entity(
                "IfcCartesianTransformationOperator2D",
                Axis1=kat(*ax1),
                Axis2=kat(*ax2),
                LocalOrigin=f.create_entity("IfcCartesianPoint", Coordinates=arxi),
                Scale=1.0,
            )
            proel = f.create_entity(
                "IfcAxis2Placement2D", Location=f.create_entity("IfcCartesianPoint", Coordinates=[0.0, 0.0])
            )
        else:
            telestis = f.create_entity(
                "IfcCartesianTransformationOperator3D",
                Axis1=kat(*ax1, 0.0),
                Axis2=kat(*ax2, 0.0),
                LocalOrigin=f.create_entity("IfcCartesianPoint", Coordinates=[*arxi, 0.0]),
                Scale=1.0,
                Axis3=kat(0.0, 0.0, 1.0),
            )
            proel = _a2p(f, np.eye(4))
        xartis = f.create_entity(
            "IfcRepresentationMap",
            MappingOrigin=proel,
            MappedRepresentation=rep,
        )
        nea.append(
            f.create_entity(
                "IfcShapeRepresentation",
                ContextOfItems=rep.ContextOfItems,
                RepresentationIdentifier=rep.RepresentationIdentifier,
                RepresentationType="MappedRepresentation",
                Items=[f.create_entity("IfcMappedItem", MappingSource=xartis, MappingTarget=telestis)],
            )
        )
    if len(pds.ShapeOfProduct or []) > 1:
        e.Representation = f.create_entity("IfcProductDefinitionShape", Representations=nea)
    else:
        pds.Representations = nea
    return paraleipseis


# ---------------------------------------------------------------------------------------------------------------
# Pset φύλλων
# ---------------------------------------------------------------------------------------------------------------


def _grapse_pset(f: Any, stoxos: Any, onoma: str, idiotites: dict[str, Any]) -> None:
    """Με το `pset.edit_pset`, που ακολουθεί το πρότυπο του IFC 4.3: PanelOperation / PanelPosition / OperationType
    είναι P_ENUMERATEDVALUE ⇒ IfcPropertyEnumeratedValue (έλεγχος PSE001 του buildingSMART)· το `edit_pset` το φτιάχνει
    μόνο όταν η τιμή δίνεται ως λίστα. GlobalId uuid5."""
    pset = ifcopenshell.api.pset.add_pset(f, product=stoxos, name=onoma)
    ifcopenshell.api.pset.edit_pset(f, pset=pset, properties=idiotites)
    pset.GlobalId = _guid(stoxos.GlobalId, onoma)
    for rel in pset.DefinesOccurrence or ():
        rel.GlobalId = _guid(stoxos.GlobalId, onoma + "/rel")


def _theseis(kentra: list[float]) -> list[str]:
    """PanelPosition από τα κέντρα των φύλλων κατά τον άξονα «αριστερά» (κοιτώντας προς +Y)."""
    if len(kentra) == 1:
        return ["MIDDLE"]
    seira = sorted(range(len(kentra)), key=lambda i: -kentra[i])
    th = ["MIDDLE"] * len(kentra)
    th[seira[0]], th[seira[-1]] = "LEFT", "RIGHT"
    return th


# ---------------------------------------------------------------------------------------------------------------
# Εφαρμογή
# ---------------------------------------------------------------------------------------------------------------


def _kentra_plakon(e: Any, k: Koufoma, pl: dict[int, Any]) -> list[tuple[Any, float]]:
    """Τα IfcPlate του κουφώματος με το κέντρο τους κατά u (από τα πλέγματα, πριν από κάθε αλλαγή)."""
    res = []
    for p in _meri(e):
        if p is e or not p.is_a("IfcPlate") or p.id() not in pl:
            continue
        pu = (pl[p.id()][0][:, :2] - np.array(k.kentro)) @ np.array(k.u)
        res.append((p, (float(pu.min()) + float(pu.max())) / 2))
    return sorted(res, key=lambda t: t[0].GlobalId)


def _fora_geometrias(k: Koufoma) -> set[int]:
    return {f.pleura for f in k.energa if f.pleura is not None and f.menteses is not None}


def efarmose(eisodos: Path, exodos: Path, r: Rythmiseis | None = None, *, antikatastasi: bool = False) -> Apotelesma:
    """Γράφει φορά (+Y του ObjectPlacement) και τρόπο λειτουργίας στα κουφώματα, σε νέο IFC· επιστρέφει την αναφορά."""
    r = r or Rythmiseis()
    r.elegxos()
    eisodos, exodos = Path(eisodos), Path(exodos)
    _elegxos_exodou(eisodos, exodos, antikatastasi)
    f = ifcopenshell.open(str(eisodos))
    if not str(f.schema).upper().startswith("IFC4"):
        raise ValueError(f"σχήμα {f.schema}: χρειάζεται IFC4 / IFC4X3 (PartitioningType, Pset_*PanelProperties)")
    kl = float(uun.calculate_unit_scale(f))  # μονάδα μήκους του αρχείου → μέτρα
    exaireseis = dict(r.exaireseis)
    koufomata = sorted([*f.by_type("IfcDoor"), *f.by_type("IfcWindow")], key=lambda e: e.GlobalId)
    xoroi_ifc = f.by_type("IfcSpace")
    meri = {p.id(): p for e in koufomata for p in _meri(e)}
    pl = plegmata(f, [*meri.values(), *xoroi_ifc], nimata=1)
    xoroi_orofou: dict[str, list[tuple[Any, Any]]] = {}
    for x in xoroi_ifc:
        if x.id() in pl:
            xoroi_orofou.setdefault(_onoma_orofou(x), []).append((x, apotyposa(pl[x.id()])))
    cos_anoxi = math.cos(math.radians(r.anoxi_gonias))

    grammes: list[dict[str, Any]] = []
    for e in koufomata:
        g: dict[str, Any] = {"gid": e.GlobalId, "klasi": e.is_a(), "onoma": e.Name}
        grammes.append(g)

        def para(logos: str, g: dict[str, Any] = g) -> None:
            g.update(katastasi="paraleipsi", logos=logos)

        if _einai_omada(e):
            para("ομάδα κουφωμάτων: καταγράφονται τα μέρη της")
            continue
        yparxei = _leitourgia_ifc(e)
        if yparxei:
            g.update(katastasi="yparxei", leitourgia=yparxei, logos="έχει ήδη τρόπο λειτουργίας: δεν αλλάζει")
            continue
        k = analyse(e, pl)
        if k is None:
            para("χωρίς γεωμετρία")
            continue
        if not k.fylla:
            para("κανένα φύλλο στη γεωμετρία: ούτε φορά ούτε τρόπος λειτουργίας")
            continue
        lp = e.ObjectPlacement
        if lp is None or not lp.is_a("IfcLocalPlacement") or not lp.RelativePlacement.is_a("IfcAxis2Placement3D"):
            para("χωρίς IfcLocalPlacement με IfcAxis2Placement3D")
            continue
        if len(lp.PlacesObject or []) > 1:
            para("το ObjectPlacement είναι κοινό με άλλα στοιχεία")
            continue
        if PSET_ARTHROSI in uel.get_psets(e, psets_only=True):
            para(f"έχει {PSET_ARTHROSI} στο ίδιο το κούφωμα (τοπικές συντεταγμένες): δεν στρέφεται")
            continue
        m = np.array(upl.get_local_placement(lp), dtype=float)
        y = m[:3, 1] / np.linalg.norm(m[:3, 1])
        z = m[:3, 2] / np.linalg.norm(m[:3, 2])
        if z[2] < cos_anoxi:
            para("το τοπικό Z δεν είναι κατακόρυφο")
            continue
        c = float(y[0] * k.n[0] + y[1] * k.n[1])
        cu = float(y[0] * k.u[0] + y[1] * k.u[1])
        if max(abs(c), abs(cu)) < cos_anoxi:
            para("το +Y δεν είναι ούτε κάθετο ούτε παράλληλο στον τοίχο")
            continue

        pl_ = _pleures(k, xoroi_orofou.get(k.orofos, []), r)
        mesa = pl_.mesa
        ext = _is_external(e)
        geo = _fora_geometrias(k)
        s: int | None = None
        if e.GlobalId in exaireseis:
            v = exaireseis[e.GlobalId]
            g["pigi_foras"] = f"εξαίρεση ({v})"
            if v in ("+y", "-y") and abs(c) < cos_anoxi:
                para(f"εξαίρεση «{v}» αλλά το +Y είναι παράλληλο στον τοίχο: δώσε mesa / exo")
                continue
            if v in ("+y", "-y"):
                s = (1 if c > 0 else -1) * (1 if v == "+y" else -1)
            elif mesa is not None:
                s = mesa if v == "mesa" else -mesa
            else:
                para(f"εξαίρεση «{v}» αλλά δεν ξεχωρίζει εσωτερικός χώρος")
                continue
        elif ext is True or (ext is None and mesa is not None and not pl_.esoteriko):
            g["pigi_foras"] = "εξωτερικό (IsExternal)" if ext else "εξωτερικό (IfcSpace)"
            if mesa is None:
                para("εξωτερικό χωρίς εσωτερικό χώρο δίπλα του")
                continue
            s = mesa if r.fora_exoterikon == "mesa" else -mesa
            if geo and geo != {s}:
                g["diafonia"] = f"χερούλι / μεντεσέδες δείχνουν φορά {'αντίθετη' if geo == {-s} else 'ασυνεπή'}"
        elif ext is False or pl_.esoteriko:
            g["pigi_foras"] = "εσωτερικό (γεωμετρία)"
            if len(geo) != 1:
                para("εσωτερικό χωρίς χερούλι / μεντεσέ" if not geo else "τα φύλλα ανοίγουν σε αντίθετες πλευρές")
                continue
            s = next(iter(geo))
        else:
            para("δεν είναι γνωστό αν είναι εξωτερικό (χωρίς IsExternal και χωρίς IfcSpace)")
            continue

        # γωνία από το +Y ως τη φορά s·n, στο πλησιέστερο πολλαπλάσιο των 90° (η απόκλιση είναι μέσα στην ανοχή)
        gonia = math.degrees(math.atan2(s * (y[0] * k.n[1] - y[1] * k.n[0]), s * c))
        moires = round(gonia / 90) * 90 % 360
        cs, sn = ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))[moires // 90]
        # φορά = το τελικό +Y του πλαισίου (οριζόντιο, μοναδιαίο): αυτό διαβάζει το GLB (φάση 2)
        yo = np.array([cs * y[0] - sn * y[1], sn * y[0] + cs * y[1]]) / float(np.linalg.norm(y[:2]))
        fora = (float(yo[0]), float(yo[1]))
        g["fora"] = [round(fora[0], 6) + 0.0, round(fora[1], 6) + 0.0, 0.0]
        g["xoroi"] = {"+n" if a > 0 else "-n": (x[0] if x else None) for a, x in pl_.xoroi.items()}
        if moires:
            kor = np.vstack([pl[p.id()][0] for p in _meri(e) if p.id() in pl])
            m_si = m.copy()
            m_si[:3, 3] *= kl
            topika = (np.linalg.inv(m_si) @ np.c_[kor, np.ones(len(kor))].T).T
            if para_ := _stripse(f, e, _strofi(moires, topika[:, :2] / kl)):
                g["paraleipseis"] = para_
        g["strofi"] = bool(moires)
        g["strofi_moires"] = moires

        k2 = replace(k, fylla=[replace(x, pleura=s) if not x.stathero else x for x in k.fylla])
        geo_op = leitourgia_geometrias(k2)
        if e.is_a("IfcDoor"):
            if geo_op in _MI_GRAPSIMA:
                g["leitourgia"] = None
                g["paratirisi"] = f"OperationType δεν βγαίνει από τη γεωμετρία ({geo_op})"
            else:
                e.OperationType = geo_op
                g["leitourgia"] = geo_op
        elif geo_op in _MI_GRAPSIMA:
            g["leitourgia"] = None
            g["paratirisi"] = f"PartitioningType δεν βγαίνει από τη γεωμετρία ({geo_op})"
        else:
            e.PartitioningType = geo_op
            g["leitourgia"] = geo_op
        exo = mesa is not None and s == -mesa
        g["fylla"] = _pset_fyllon(f, e, k2, fora, _kentra_plakon(e, k, pl), r, exo=exo)
        g["katastasi"] = "grafike"

    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    # εξαιρέσεις που δεν εφαρμόστηκαν: το κούφωμα σταμάτησε πριν από αυτές, ή το GlobalId δεν είναι κούφωμα του IFC
    for gr in grammes:
        if gr["gid"] in exaireseis and "pigi_foras" not in gr:
            gr["exairesi_agnoithike"] = exaireseis[gr["gid"]]
    xoris_koufoma = sorted(set(exaireseis) - {gr["gid"] for gr in grammes})
    plithos: dict[str, int] = {}
    for gr in grammes:
        plithos[gr["katastasi"]] = plithos.get(gr["katastasi"], 0) + 1
    anafora: dict[str, Any] = {
        "v": 1,
        "ergaleio": f"{PROSARMOGEAS} (ΚΙΝ-03, #413)",
        "eisodos": {"arxeio": eisodos.name, "sha256": sha256_arxeiou(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": sha256_arxeiou(exodos)},
        "rythmiseis": {**asdict(r), "exaireseis": dict(r.exaireseis)},
        "synopsi": {
            "koufomata": len(grammes),
            "grafike": plithos.get("grafike", 0),
            "strofi": sum(1 for x in grammes if x.get("strofi")),
            "me_leitourgia": sum(1 for x in grammes if x.get("katastasi") == "grafike" and x.get("leitourgia")),
            "yparxei": plithos.get("yparxei", 0),
            "paraleipsi": plithos.get("paraleipsi", 0),
            "diafonies": sum(1 for x in grammes if "diafonia" in x),
            "exaireseis_agnoithikan": sum(1 for x in grammes if "exairesi_agnoithike" in x) + len(xoris_koufoma),
        },
        "exaireseis_xoris_koufoma": xoris_koufoma,
        "koufomata": grammes,
    }
    return Apotelesma(exodos, anafora)


_XERI_ANTISTROFI = {"SIDEHUNGLEFTHAND": "SIDEHUNGRIGHTHAND", "SIDEHUNGRIGHTHAND": "SIDEHUNGLEFTHAND"}


def _pset_fyllon(
    f: Any,
    e: Any,
    k: Koufoma,
    fora: tuple[float, float],
    kentra_plakon: list[tuple[Any, float]],
    r: Rythmiseis,
    *,
    exo: bool = False,
) -> list[dict[str, Any]]:
    """Pset_DoorPanelProperties / Pset_WindowPanelProperties ανά φύλλο· στο κούφωμα αν έχει ένα φύλλο, αλλιώς στα
    IfcPlate (τζάμια) του φύλλου (`kentra_plakon`: IfcPlate → κέντρο κατά u). Φύλλο χωρίς τρόπο ή χωρίς IfcPlate
    δεν παίρνει Pset (γράφεται ο λόγος).

    Παράθυρο που ανοίγει προς τα έξω (`exo`): το `leitourgia_fyllon` δίνει το χέρι κατά DIN 107, δηλαδή όπως φαίνεται
    από την πλευρά της φοράς (έξω). Το IfcWindowPanelOperationEnum ορίζει το χέρι όπως φαίνεται από μέσα, άρα το χέρι
    αντιστρέφεται: DIN «links» προς τα έξω = SIDEHUNGRIGHTHAND."""
    porta = e.is_a("IfcDoor")
    onoma = "Pset_DoorPanelProperties" if porta else "Pset_WindowPanelProperties"
    aristera = (-fora[1], fora[0])
    ua = k.u[0] * aristera[0] + k.u[1] * aristera[1]
    theseis = _theseis([ua * (x.u0 + x.u1) / 2 for x in k.fylla])
    ops = leitourgia_fyllon(k)
    if exo and not porta:
        ops = [_XERI_ANTISTROFI.get(op, op) for op in ops]
    res: list[dict[str, Any]] = []
    for x, thesi, op in zip(k.fylla, theseis, ops, strict=True):
        gr: dict[str, Any] = {"thesi": thesi, "leitourgia": op}
        res.append(gr)
        if porta:
            leit = "FIXEDPANEL" if x.stathero else ("SWINGING" if op.startswith("SWINGING") else "")
        else:
            leit = "" if op in _MI_GRAPSIMA else op
        if not leit:
            gr["logos"] = "χωρίς τρόπο λειτουργίας από τη γεωμετρία"
            continue
        if len(k.fylla) == 1:
            stoxoi = [e]
        else:
            stoxoi = [p for p, uc in kentra_plakon if x.u0 - r.anoxi_fyllou <= uc <= x.u1 + r.anoxi_fyllou]
        if not stoxoi:
            gr["logos"] = "πολύφυλλο χωρίς IfcPlate στο φύλλο: χωρίς Pset"
            continue
        for st in stoxoi:
            if onoma in uel.get_psets(st, psets_only=True):
                continue
            idiotites: dict[str, Any] = {}
            if porta:
                idiotites["PanelOperation"] = [leit]
                idiotites["PanelPosition"] = [thesi]
                if k.katharo > 0:
                    idiotites["PanelWidth"] = round(min(1.0, max(0.0, x.platos / k.katharo)), 6)
            else:
                idiotites["OperationType"] = [leit]
                idiotites["PanelPosition"] = [thesi]
            _grapse_pset(f, st, onoma, idiotites)
        gr["stoxoi"] = [st.GlobalId for st in stoxoi]
    return res
