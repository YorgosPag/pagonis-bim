"""IFC από τρισδιάστατο DXF χωρίς αρχικό IFC: το μοντέλο στήνεται ολόκληρο από το σχέδιο (ΡΟΗ-3D-08).

Τα μέτρα βγαίνουν μόνο από τη γεωμετρία. Από τα κρυφά στοιχεία, όπου υπάρχουν, έρχονται ταυτότητα, είδος, όνομα, υλικό
και ιδιότητες. Ό,τι λείπει παίρνει προεπιλογή και γράφεται στο «επιβεβαίωσε». Στο τέλος το νέο IFC εξάγεται ξανά και
συγκρίνεται με το σχέδιο: αν κάτι διαφέρει, δεν γράφεται αρχείο."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.pset as ups
import numpy as np
from ezdxf import colors, units
from ezdxf.entities.lwpolyline import LWPolyline
from ezdxf.enums import InsertUnits
from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError
from ezdxf.math import Matrix44
from shapely.geometry import LineString

from ..dxf3d.eisodos import EPIVEVAIOSE, LEIPEI, ROLOI, _orofos, _stathmes, elegxe, rolos
from ..dxf3d.emfanisi import KRYFA, OUDETERO
from ..dxf3d.montelo import ANOIGMA, KOUFOMATA
from ..dxf3d.taftotita import (
    ANTIGRAFO,
    ARXIKO,
    METAKINIMENO,
    NEO,
    Antikeimeno,
    allaxe_ypsometro,
    allo_megethos,
    taftotites,
    thesi,
)
from ..dxf3d.theasi import arnisou_theasi
from ..dxf3d.xdata import idiotites
from ..ifc_koina import guid_apo
from ..katopseis.ifc import sha256
from .efarmogi import Efarmogi
from .geitonia import ogkos_tomis
from .roi import NS, _titlos, elegxos_epistrofis, klasi_stoixeiou, simeiosi_statikou
from .sxima import Apotypoma, Pinakas, Soma, apotypoma, simeia, soma

SXIMA = "IFC4"
KLASI_ROLOU = {
    "τοίχοι": "IfcWall",
    "κολόνες": "IfcColumn",
    "πλάκες": "IfcSlab",
    "πόρτες": "IfcDoor",
    "παράθυρα": "IfcWindow",
    "σκάλες": "IfcStair",
}
KOVONTAI = ("IfcWall", "IfcSlab", "IfcRoof", "IfcCovering", "IfcPlate")  # όπου ψάχνεται ο φορέας ενός ανοίγματος
KEIMENA = ("Name", "Description", "ObjectType", "Tag", "LongName")
APARITHMISEIS = ("PredefinedType", "OperationType")
ME_PROEPILOGI = ("xoris_stoixeia", "pigi", "diplos_kodikos")  # «λείπει» που εδώ έχει απάντηση
ANOXI_THESIS = 1e-3  # m: τόσο διαφορετικά μετακινήθηκαν δύο στοιχεία για να γραφτεί· επιλογή μας


@dataclass(frozen=True)
class Proepiloges:
    """Για σχήμα χωρίς ύψος στο σχέδιο. Όλα σε m, δική μας επιλογή, χωρίς πηγή."""

    ypsos_orofou: float = 3.0  # για τον τελευταίο όροφο· οι άλλοι φτάνουν ως τον επόμενο
    paxos_plakas: float = 0.2
    ypsos_portas: float = 2.2
    ypsos_parathyrou: float = 1.4
    podia_parathyrou: float = 0.9

    def __post_init__(self) -> None:
        if min(asdict(self).values()) <= 0:
            raise ValueError(f"οι προεπιλογές ύψους είναι θετικές: {self}")


PROEPILOGES = Proepiloges()


@dataclass
class _Stoixeio:
    a: Antikeimeno
    klasi: str
    gid: str
    orofos: str
    s: Soma
    ap: Apotypoma
    e: Any = None


class _Miden:
    def __init__(self, sha: str, sxima: str, onoma: str, orofoi: Mapping[str, float], nimata: int | None) -> None:
        self.sxima = "IFC4X3" if sxima.startswith("IFC4X3") else SXIMA
        self.f = ifcopenshell.file(schema="IFC4X3" if self.sxima == "IFC4X3" else "IFC4")
        self.sha, self.nimata = sha, nimata
        self.an: dict[str, list[dict[str, Any]]] = {"epivevaiose": [], "statikos_elegxos": []}
        self.empodia: list[str] = []
        self.perimeno: dict[str, Any] = {}
        self.vasi: dict[str, Any] = {}
        self.templates = ups.get_template(self.sxima)
        self._ylika: dict[str, Any] = {}
        self._styl: dict[tuple[int, float], Any] = {}
        self._layers: dict[str, list[Any]] = defaultdict(list)
        self._ana_yliko: dict[str, list[Any]] = defaultdict(list)
        self._typoi: dict[tuple[str, str], str | None] = {}
        self._skeletos(onoma, orofoi)
        self.ef = Efarmogi(self.f)

    def gid(self, *kleidi: str) -> str:
        return guid_apo(NS, self.sha, "/".join(kleidi))

    def _skeletos(self, onoma: str, orofoi: Mapping[str, float]) -> None:
        n = self.f.create_entity
        m = n("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE")
        t = [m, n("IfcSIUnit", UnitType="AREAUNIT", Name="SQUARE_METRE")]
        t += [n("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE")]
        t += [n("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN")]
        arxi = n("IfcAxis2Placement3D", Location=n("IfcCartesianPoint", (0.0, 0.0, 0.0)))
        c = n(
            "IfcGeometricRepresentationContext",
            ContextType="Model",
            CoordinateSpaceDimension=3,
            Precision=1e-5,
            WorldCoordinateSystem=arxi,
        )
        self.soma_ctx = n(
            "IfcGeometricRepresentationSubContext",
            ContextIdentifier="Body",
            ContextType="Model",
            ParentContext=c,
            TargetView="MODEL_VIEW",
        )
        ergo = n(
            "IfcProject",
            GlobalId=self.gid("ergo"),
            Name=onoma,
            RepresentationContexts=[c],
            UnitsInContext=n("IfcUnitAssignment", t),
        )

        def xoros(klasi: str, name: str, goneas: Any, z: float = 0.0, **k: Any) -> Any:
            r = n("IfcAxis2Placement3D", Location=n("IfcCartesianPoint", (0.0, 0.0, z)))
            p = n("IfcLocalPlacement", PlacementRelTo=goneas, RelativePlacement=r)
            return n(
                klasi, GlobalId=self.gid(klasi, name), Name=name, ObjectPlacement=p, CompositionType="ELEMENT", **k
            )

        topos = xoros("IfcSite", "Οικόπεδο", None)
        ktirio = xoros("IfcBuilding", onoma, topos.ObjectPlacement)
        self.orofoi = {
            o: xoros("IfcBuildingStorey", o, ktirio.ObjectPlacement, z, Elevation=z)
            for o, z in sorted(orofoi.items(), key=lambda x: x[1])
        }
        for k, (g, paidia) in enumerate(((ergo, [topos]), (topos, [ktirio]), (ktirio, list(self.orofoi.values())))):
            self._rel("IfcRelAggregates", f"domi{k}", RelatingObject=g, RelatedObjects=paidia)

    def _rel(self, klasi: str, kleidi: str, **k: Any) -> Any:
        return self.f.create_entity(klasi, GlobalId=self.gid(klasi, kleidi), **k)

    def grapse(self, kentro: str, x: _Stoixeio, ti: str, *, empodio: bool = False) -> None:
        titlos = {"GlobalId": x.gid, "IfcClass": x.klasi, "Name": x.a.idio.get("Name"), "Storey": x.orofos}
        self.an[kentro].append({**titlos, "handle": x.a.handle, "ti": ti})
        if empodio:
            self.empodia.append(f"{x.klasi} «{x.a.idio.get('Name') or x.a.handle}» {x.gid}: {ti}")

    # --- στοιχεία -----------------------------------------------------------------------------------------------

    def stise(self, x: _Stoixeio) -> None:
        o, i = self.orofoi[x.orofos], x.a.idio
        x.e = self.ef.neo_stoixeio(x.klasi, x.gid, x.s, o, self.soma_ctx, _axones(x))
        for k in KEIMENA:
            if i.get(k) is not None and hasattr(x.e, k):
                setattr(x.e, k, str(i[k]))
        for k in APARITHMISEIS:
            if i.get(k) is not None and hasattr(x.e, k):
                self._aparithmisi(x, k, str(i[k]))
        if x.klasi in KOUFOMATA:
            p = _pleura(x.ap)
            x.e.OverallWidth, x.e.OverallHeight = round(p, 6), round(x.ap.z1 - x.ap.z0, 6)
        items = x.e.Representation.Representations[0].Items
        if x.klasi not in KRYFA and (st := self._xroma(x.a.ontotita)) is not None:
            for q in items:
                self.f.create_entity("IfcStyledItem", Item=q, Styles=[st])
        layer = i.get("IfcLayer") if x.klasi in KRYFA else x.a.layer
        if layer and layer != x.klasi:
            self._layers[str(layer)].append(x.e.Representation.Representations[0])
        if i.get("Material"):
            self._ana_yliko[str(i["Material"])].append(x.e)
        for onoma, d in idiotites(x.a.ontotita).items():
            self._pset(x, onoma, d)
        self.perimeno[x.gid] = _orthogonio(x) if x.klasi in KOUFOMATA else x.a.ontotita

    def _aparithmisi(self, x: _Stoixeio, k: str, v: str) -> None:
        try:
            setattr(x.e, k, v)
        except (RuntimeError, ValueError, TypeError):  # δεν είναι τιμή της απαρίθμησης: δικός του τύπος του μοντέλου
            if k == "PredefinedType" and x.e.ObjectType in (None, v):
                x.e.PredefinedType, x.e.ObjectType = "USERDEFINED", v
            else:
                self.grapse("epivevaiose", x, f"{k} «{v}» δεν υπάρχει στο {self.sxima}, έμεινε κενό")

    def _xroma(self, e: Any) -> Any:
        rgb = _rgb(e)
        if rgb is None or rgb == OUDETERO:
            return None
        k = (rgb, round(float(e.transparency), 2))
        if k not in self._styl:
            n = self.f.create_entity
            c = n("IfcColourRgb", None, *(((rgb >> b) & 255) / 255 for b in (16, 8, 0)))
            r = n("IfcSurfaceStyleRendering", SurfaceColour=c, Transparency=k[1], ReflectanceMethod="NOTDEFINED")
            self._styl[k] = n("IfcSurfaceStyle", Name=f"{rgb:06X}", Side="BOTH", Styles=[r])
        return self._styl[k]

    def _typos_timis(self, pset: str, onoma: str, v: Any) -> str:
        if (pset, onoma) not in self._typoi:
            t = self.templates.get_by_name(pset)
            q = [p for p in t.HasPropertyTemplates if p.Name == onoma] if t is not None else []
            ena = q and q[0].is_a("IfcSimplePropertyTemplate") and q[0].TemplateType == "P_SINGLEVALUE"
            self._typoi[pset, onoma] = q[0].PrimaryMeasureType if ena else None
        genikos = {bool: "IfcBoolean", int: "IfcInteger", float: "IfcReal"}.get(type(v), "IfcText")
        return self._typoi[pset, onoma] or genikos

    def _pset(self, x: _Stoixeio, onoma: str, d: Mapping[str, Any]) -> None:
        n, q = self.f.create_entity, []
        for k, v in d.items():
            try:
                timi = n(self._typos_timis(onoma, k, v), v)
            except (RuntimeError, ValueError, TypeError):
                timi = n("IfcText", str(v))
            q.append(n("IfcPropertySingleValue", Name=k, NominalValue=timi))
        if q:
            p = self._rel("IfcPropertySet", f"{x.gid}/{onoma}", Name=onoma, HasProperties=q)
            k = f"{x.gid}/{onoma}"
            self._rel("IfcRelDefinesByProperties", k, RelatedObjects=[x.e], RelatingPropertyDefinition=p)

    def ston_orofo(self, ola: Iterable[_Stoixeio]) -> None:
        mesa: dict[str, list[Any]] = defaultdict(list)
        xoroi: dict[str, list[Any]] = defaultdict(list)
        for x in ola:
            if x.klasi != ANOIGMA:
                (xoroi if x.klasi == "IfcSpace" else mesa)[x.orofos].append(x.e)
        for o, q in mesa.items():
            self._rel(*("IfcRelContainedInSpatialStructure", o), RelatedElements=q, RelatingStructure=self.orofoi[o])
        for o, q in xoroi.items():
            self._rel("IfcRelAggregates", f"xoroi/{o}", RelatingObject=self.orofoi[o], RelatedObjects=q)

    def koina(self) -> None:
        for onoma, q in self._layers.items():
            self.f.create_entity("IfcPresentationLayerAssignment", Name=onoma, AssignedItems=q)
        for onoma, q in self._ana_yliko.items():
            m = [self._yliko(y) for y in dict.fromkeys(onoma.split(" + "))]
            y = m[0] if len(m) == 1 else self.f.create_entity("IfcMaterialList", m)
            self._rel("IfcRelAssociatesMaterial", onoma, RelatedObjects=q, RelatingMaterial=y)

    def _yliko(self, onoma: str) -> Any:
        if onoma not in self._ylika:
            self._ylika[onoma] = self.f.create_entity("IfcMaterial", Name=onoma)
        return self._ylika[onoma]

    # --- ανοίγματα ----------------------------------------------------------------------------------------------

    def anoigmata(self, ola: list[_Stoixeio]) -> None:
        ana = {x.gid: x for x in ola}
        kovontai = [x for x in ola if any(x.e.is_a(k) for k in KOVONTAI)]
        an = [x for x in ola if x.klasi == ANOIGMA]
        for x in an:
            h = ana.get(str(x.a.idio.get("HostGlobalId"))) if x.a.katastasi != ANTIGRAFO else None
            opos_prin = h is not None and all(y.a.katastasi == ARXIKO and not allo_megethos(y.a) for y in (x, h))
            if h is not None and opos_prin and ogkos_tomis(x.ap, h.ap) <= 1e-6:
                ti = f"δεν κόβει τίποτα, και έτσι ήταν στην εξαγωγή: {_titlos(h.e)}. Ίσως η οπή είναι ήδη στο σχήμα του"
                self.grapse("epivevaiose", x, ti)
            elif h is None or ogkos_tomis(x.ap, h.ap) <= 1e-6:
                v, i = max(((ogkos_tomis(x.ap, y.ap), i) for i, y in enumerate(kovontai)), default=(0.0, 0))
                if v <= 1e-6:
                    self.grapse("epivevaiose", x, "άνοιγμα που δεν πέφτει πάνω σε τοίχο ή πλάκα", empodio=True)
                    continue
                h = kovontai[i]
                self.grapse("epivevaiose", x, f"κόβει από τη θέση του: {_titlos(h.e)}")
            elif _allios(x.a, h.a):
                self.grapse("epivevaiose", x, f"δεν μετακινήθηκε μαζί με: {_titlos(h.e)}")
            self.ef.kopse(h.e, x.e, self.gid("kovei", x.gid))
        gemata: set[str] = set()
        for x in [x for x in ola if x.klasi in KOUFOMATA]:
            o = ana.get(str(x.a.idio.get("HostGlobalId"))) if x.a.katastasi != ANTIGRAFO else None
            if o is not None and _allios(x.a, o.a):
                ti = f"μετακινήθηκε χωρίς το άνοιγμά του «{o.a.idio.get('Name') or o.gid}», θέλει διόρθωση στο σχέδιο"
                self.grapse("epivevaiose", x, ti, empodio=True)
            if o is None and x.a.katastasi in (ARXIKO, METAKINIMENO) and x.a.idio.get("HostGlobalId") is None:
                self.grapse("epivevaiose", x, "δεν είχε άνοιγμα ούτε στην εξαγωγή, δεν κόπηκε τίποτα")
                continue
            if o is None:
                v, i = max(((ogkos_tomis(x.ap, y.ap), i) for i, y in enumerate(an)), default=(0.0, 0))
                o = an[i] if v > 1e-6 and an[i].gid not in gemata else self._neo_anoigma(x, kovontai, ola)
                if o is None:
                    ti = "κούφωμα χωρίς άνοιγμα, και δεν πέφτει πάνω σε τοίχο"
                    self.grapse("epivevaiose", x, ti, empodio=x.a.katastasi != ARXIKO)
                    continue
            gemata.add(o.gid)
            self.ef.gemise(o.e, x.e, self.gid("gemizei", x.gid))

    def _neo_anoigma(self, x: _Stoixeio, kovontai: list[_Stoixeio], ola: list[_Stoixeio]) -> _Stoixeio | None:
        """Κούφωμα χωρίς δικό του άνοιγμα στο σχέδιο: κόβεται ο τοίχος στο πλάτος και στο ύψος του κουφώματος."""
        v, i = max(((ogkos_tomis(x.ap, y.ap), i) for i, y in enumerate(kovontai)), default=(0.0, 0))
        if v <= 1e-6:
            return None
        h = kovontai[i]
        a, b, plevra = _axonas(x.ap)
        t = LineString([a, b]).buffer(2 * plevra + 1.0, cap_style="flat").intersection(h.ap.katopsi)
        k = t.minimum_rotated_rectangle
        if k.geom_type != "Polygon":
            return None
        ap = Apotypoma(k, x.ap.z0, x.ap.z1)
        s = Soma(prismata=((k, x.ap.z0, x.ap.z1),))
        y = _Stoixeio(Antikeimeno(_polygrammi(ap), {}, None), ANOIGMA, self.gid("anoigma", x.gid), h.orofos, s, ap)
        y.e = self.ef.neo_stoixeio(ANOIGMA, y.gid, s, self.orofoi[h.orofos], self.soma_ctx, _axones(y))
        self.perimeno[y.gid] = y.a.ontotita
        self.ef.kopse(h.e, y.e, self.gid("kovei", y.gid))
        self.grapse("epivevaiose", x, f"δεν είχε άνοιγμα στο σχέδιο, κόπηκε στο μέτρο του: {_titlos(h.e)}")
        return y


def _allios(a: Antikeimeno, b: Antikeimeno) -> bool:
    """Δύο στοιχεία που ήταν μαζί στην εξαγωγή και μετακινήθηκαν διαφορετικά."""

    def kinisi(x: Antikeimeno) -> Pinakas | None:
        p = str(x.idio.get("OriginalPosition", "")).split()
        if x.thesi is None or len(p) != 3 or x.katastasi == ANTIGRAFO:
            return None
        r: Pinakas = np.array(x.thesi, dtype=np.float64) - np.array([float(y) for y in p])
        return r

    p, q = kinisi(a), kinisi(b)
    if p is None or q is None or (a.katastasi == ARXIKO and b.katastasi == ARXIKO):
        return False
    return bool(np.abs(p - q).max() > ANOXI_THESIS)


def _axonas(a: Apotypoma) -> tuple[tuple[float, float], tuple[float, float], float]:
    """Ο μακρύς άξονας του ορθογωνίου της κάτοψης (αρχή, τέλος) και η μικρή πλευρά του."""
    q = np.array(a.katopsi.minimum_rotated_rectangle.exterior.coords)[:, :2]
    p, r = np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[1])
    if p < r:
        q, p, r = np.roll(q[:-1], -1, axis=0), r, p
    m, n = (q[0] + q[3 % len(q)]) / 2, (q[1] + q[2]) / 2
    return (float(m[0]), float(m[1])), (float(n[0]), float(n[1])), float(r)


def _pleura(a: Apotypoma) -> float:
    p, q, _ = _axonas(a)
    return float(np.linalg.norm(np.subtract(q, p)))


def _axones(x: _Stoixeio) -> Pinakas:
    """Θέση του στοιχείου: κάτω, στην πρώτη κορυφή, με τον x στον μακρύ άξονά του. Το κούφωμα τη χρειάζεται."""
    m = np.eye(4)
    if x.ap.katopsi.minimum_rotated_rectangle.geom_type == "Polygon":
        p, q, _ = _axonas(x.ap)
        d = np.subtract(q, p) / np.linalg.norm(np.subtract(q, p))
        m[:2, 0], m[:2, 1] = d, (-d[1], d[0])
        m[:2, 3] = p
    v = simeia(x.a.ontotita)
    assert v is not None
    if x.klasi not in KOUFOMATA:
        m[:2, 3] = v[0, :2]
    m[2, 3] = x.ap.z0
    return m


def _polygrammi(a: Apotypoma) -> Any:
    e = LWPolyline.new(dxfattribs={"elevation": a.z0, "thickness": a.z1 - a.z0})
    e.set_points(list(a.katopsi.exterior.coords)[:-1], format="xy")
    e.closed = True
    return e


def _orthogonio(x: _Stoixeio) -> Any:
    """Το `dxf-3d` γράφει κάθε κούφωμα ως ορθογώνιο: με αυτό το συγκρίνει ο αυτοέλεγχος."""
    return _polygrammi(Apotypoma(x.ap.katopsi.minimum_rotated_rectangle, x.ap.z0, x.ap.z1))


def _rgb(e: Any) -> int | None:
    y = e.doc.layers.get(e.dxf.layer) if e.doc is not None and e.dxf.layer in e.doc.layers else None
    if e.dxf.hasattr("true_color"):
        return int(e.dxf.true_color)
    c = int(e.dxf.get("color", 256))
    if c == 256 and y is not None:
        if y.dxf.hasattr("true_color"):
            return int(y.dxf.true_color)
        c = abs(int(y.dxf.color))
    return int(colors.rgb2int(colors.aci2rgb(c))) if 0 < c < 256 else None


def _xoris_ypsos(x: Antikeimeno, klasi: str, stathmi: float, epomeni: float | None, p: Proepiloges) -> str | None:
    """Δίνει ύψος σε περίγραμμα που δεν έχει. Επιστρέφει τι υπέθεσε, ή None αν δεν χρειάστηκε."""
    e = x.ontotita
    if e.dxftype() != "LWPOLYLINE" or abs(float(e.dxf.thickness)) > 1e-9:
        return None
    ypsos = p.ypsos_orofou if epomeni is None else epomeni - stathmi
    z0, h = {
        "IfcWall": (0.0, ypsos),
        "IfcColumn": (0.0, ypsos),
        "IfcSlab": (-p.paxos_plakas, p.paxos_plakas),
        "IfcDoor": (0.0, p.ypsos_portas),
        "IfcWindow": (p.podia_parathyrou, p.ypsos_parathyrou),
    }.get(klasi, (0.0, 0.0))
    if h <= 0:
        return None
    e.dxf.elevation = float(e.dxf.elevation) + z0
    e.dxf.thickness = h
    t = f"δεν έχει ύψος στο σχέδιο, μπήκε {h:.2f} m"
    return (t + (f" με ποδιά {z0:.2f} m" if z0 > 0 else "")).replace(".", ",")


def _diavase(
    dxf: Path, roloi: Mapping[str, Sequence[str]], orofoi: Mapping[str, float]
) -> tuple[Any, float, list[Antikeimeno], list[dict[str, Any]]]:
    try:
        d = readfile(dxf)
    except DXFError as e:
        raise ValueError(f"{dxf.name}: δεν διαβάστηκε: {e}") from e
    arnisou_theasi(d, dxf.name)
    if not d.units:
        raise ValueError(f"{dxf.name}: δεν γράφει μονάδα σχεδίου (INSUNITS)")
    k = float(units.conversion_factor(InsertUnits(d.units), InsertUnits.Meters))
    r = elegxe([dxf], roloi=roloi, orofoi={dxf.name: next(iter(orofoi))} if orofoi else None)
    agnooun = {*ME_PROEPILOGI, *(("orofos",) if orofoi else ())}
    if leipei := [e for e in r["evrimata"] if e["eidos"] == LEIPEI and e["kodikos"] not in agnooun]:
        t = "\n  ".join(
            f"{e['orofos'] or 'όλο το αρχείο'}: {e['keimeno']}"
            + (f" ({', '.join(e['stoixeia'][:8])})" if e["stoixeia"] else "")
            for e in leipei
        )
        raise ValueError(f"{dxf.name}: ο έλεγχος εισόδου βρήκε ότι λείπουν:\n  {t}")
    ola = taftotites(d.modelspace()).ola
    if abs(k - 1) > 1e-12:
        if any(a.gid for a in ola):
            raise ValueError(f"{dxf.name}: έχει κρυφά στοιχεία σε m, αλλά η μονάδα του είναι {units.decode(d.units)}")
        for a in ola:
            a.ontotita.transform(Matrix44.scale(k))
            a.thesi = thesi(a.ontotita)
    return d, k, ola, [e for e in r["evrimata"] if e["eidos"] == EPIVEVAIOSE or e["kodikos"] == "xoris_stoixeia"]


def _stathmes_orofon(
    ola: list[Antikeimeno], orofoi: Mapping[str, float], dxf: Path
) -> tuple[dict[str, float], list[str]]:
    vrethikan = {o: round(z, 4) + 0.0 for z, o in _stathmes(ola)}
    r = {**vrethikan, **orofoi}
    if not r:
        raise ValueError(f"{dxf.name}: δεν γράφει ορόφους, δώσε τους με --orofos ΟΝΟΜΑ=ΣΤΑΘΜΗ")
    sosta = {str(a.idio["Storey"]) for a in ola if a.idio.get("SillHeight") is not None and a.idio.get("Storey")}
    ek = [f"όροφος «{o}»: στάθμη {z:.2f} m, από τη μεσαία αρχή των στοιχείων του".replace(".", ",")
          for o, z in vrethikan.items() if o not in sosta and o not in orofoi]  # fmt: skip
    return r, ek


def stise_apo_miden(
    dxf: Path,
    exodos: Path,
    *,
    orofoi: Mapping[str, float] | None = None,
    agnoise: Sequence[str] = (),
    proepiloges: Proepiloges = PROEPILOGES,
    nimata: int | None = None,
    roloi: Mapping[str, Sequence[str]] = ROLOI,
) -> dict[str, Any]:
    """Γράφει το νέο IFC και δίπλα του την αναφορά (.json, .txt). Ποτέ πάνω σε αρχείο που υπάρχει.
    `orofoi`: όνομα → στάθμη σε m, για σχέδιο που δεν γράφει ορόφους. `agnoise`: layers που δεν είναι στοιχεία."""
    exodoi = [exodos, *(exodos.with_name(f"{exodos.stem}_apo_dxf{x}") for x in (".json", ".txt"))]
    if exodos.suffix.lower() != ".ifc":
        raise ValueError(f"η έξοδος πρέπει να είναι .ifc, όχι «{exodos.name}»")
    if y := [p.name for p in exodoi if p.exists()]:
        raise ValueError(f"υπάρχουν ήδη: {', '.join(y)}. Δεν γράφω πάνω σε αρχείο που υπάρχει")
    sha = sha256(dxf)
    d, _, ola, eisodos = _diavase(dxf, roloi, orofoi or {})
    if x := sorted(set(agnoise) - {a.layer for a in ola}):
        raise ValueError(f"--agnoise για layer που δεν υπάρχει: {', '.join(x)}")
    stathmes, ektimiseis = _stathmes_orofon(ola, orofoi or {}, dxf)
    sxima = str(dict(d.header.custom_vars.properties).get("IFC schema") or SXIMA)
    r = _Miden(sha, sxima, dxf.stem, stathmes, nimata)

    seira = sorted((z, o) for o, z in stathmes.items())
    gnosta: dict[str, set[str]] = defaultdict(set)
    for a in ola:
        if a.idio.get("IfcClass"):
            gnosta[a.layer].add(str(a.idio["IfcClass"]))
    stoixeia: list[_Stoixeio] = []
    agnosta: list[dict[str, str]] = []
    for a in ola:
        if a.gid is None and a.layer in agnoise:
            continue
        klasi = _klasi(a, gnosta, roloi, r.f.schema_identifier)
        orofos = _orofos(a, seira, None) or seira[0][1]
        if orofos not in stathmes:
            raise ValueError(f"άγνωστος όροφος «{orofos}» στο {a.handle}")
        e, logos = a.ontotita, None
        epomeni = next((z for z, _ in seira if z > stathmes[orofos] + 1e-6), None)
        ypothesi = _xoris_ypsos(a, klasi, stathmes[orofos], epomeni, proepiloges) if klasi else None
        s = soma(e) if klasi and e.dxftype() in ("LWPOLYLINE", "INSERT", "MESH") else None
        t = apotypoma(e) if s is not None else None
        if klasi is None:
            logos = "το layer δεν λέει ποιο είδος στοιχείου είναι"
        elif s is None or t is None or not (s.prismata or s.plegma):
            logos = "το σχήμα δεν κλείνει, έχει καμπύλη, δεν είναι όρθιο ή δεν έχει ύψος"
        if logos:
            agnosta.append({"handle": a.handle, "layer": a.layer, "typos": e.dxftype(), "ti": logos})
            continue
        assert klasi and s and t
        kratiseto = a.gid is not None and a.katastasi in (ARXIKO, METAKINIMENO)
        x_ = _Stoixeio(a, klasi, str(a.gid) if kratiseto else r.gid("neo", a.handle), orofos, s, t)
        stoixeia.append(x_)
        r.stise(x_)
        if ypothesi:
            r.grapse("epivevaiose", x_, ypothesi)
        if a.katastasi == ANTIGRAFO:
            r.grapse("epivevaiose", x_, f"αντίγραφο του {a.gid}, πήρε νέο κωδικό")
    if not stoixeia:
        raise ValueError(f"{dxf.name}: κανένα σχήμα δεν έγινε στοιχείο")
    r.anoigmata(stoixeia)
    r.ston_orofo(stoixeia)
    r.koina()
    me_istoria = any(x.a.gid for x in stoixeia)
    for x_ in stoixeia:
        a = x_.a
        allaxe = me_istoria and (a.katastasi != ARXIKO or allo_megethos(a))
        if allaxe and (sim := simeiosi_statikou(x_.e)) is not None:
            r.grapse("statikos_elegxos", x_, f"{_ti_egine(a)}, θέλει στατικό έλεγχο{sim}")
    if agnosta:
        n = Counter(q["layer"] for q in agnosta)
        r.empodia.append("σχήματα που δεν έγιναν στοιχεία: " + ", ".join(f"«{y}» × {k}" for y, k in sorted(n.items())))

    exodos.parent.mkdir(parents=True, exist_ok=True)
    tmp = exodos.with_name(exodos.stem + ".tmp.ifc")
    try:
        r.f.write(str(tmp))
        elegxos_epistrofis(tmp, r.perimeno, r.vasi, nimata)
        an = {
            "ekdosi": 1,
            "dxf": {"arxeio": dxf.name, "sha256": sha},
            "neo_ifc": {"arxeio": exodos.name, "sha256": sha256(tmp), "sxima": r.f.schema_identifier},
            "proepiloges": asdict(proepiloges),  # δική μας επιλογή, χωρίς πηγή
            "egkrisimo": not r.empodia,
            "empodia": r.empodia,
            "orofoi": stathmes,
            "ektimiseis_orofon": ektimiseis,
            "stithikan": dict(sorted(Counter(x.klasi for x in stoixeia).items())),
            "nea_anoigmata": len(r.perimeno) - len(stoixeia),
            "kratisan_kodiko": sum(x.a.katastasi in (ARXIKO, METAKINIMENO) for x in stoixeia),
            "polla_somata": sum(len(x.s.prismata) > 1 for x in stoixeia),
            "xoris_typo": sum(x.a.idio.get("Type") is not None for x in stoixeia),
            "polla_ylika": sum(" + " in str(x.a.idio.get("Material") or "") for x in stoixeia),
            **r.an,
            "agnosta": agnosta,
            "elegxos_eisodou": eisodos,
        }
        tmp.rename(exodos)
    finally:
        tmp.unlink(missing_ok=True)
    exodoi[1].write_text(json.dumps(an, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    exodoi[2].write_text(keimeno_miden(an), encoding="utf-8", newline="\n")
    return an


def _ti_egine(a: Antikeimeno) -> str:
    if a.katastasi in (NEO, ANTIGRAFO):
        return "νέο στοιχείο" if a.katastasi == NEO else "νέο αντίγραφο"
    return "άλλαξε σχήμα" if allo_megethos(a) else "άλλαξε όροφο ή ύψος" if allaxe_ypsometro(a) else "μετακινήθηκε"


def _klasi(
    a: Antikeimeno, gnosta: Mapping[str, set[str]], roloi: Mapping[str, Sequence[str]], sxima: str
) -> str | None:
    if k := a.idio.get("IfcClass"):
        return str(k)
    q = gnosta.get(a.layer) or set()
    if len(q) == 1:
        return next(iter(q))
    if klasi_stoixeiou(sxima, a.layer) or a.layer == "IfcSpace":
        return a.layer
    return KLASI_ROLOU.get(rolos(a, roloi) or "") if not q else None


def keimeno_miden(an: Mapping[str, Any]) -> str:
    n = sum(an["stithikan"].values())
    g = [
        f"IFC από DXF, από το μηδέν: {an['neo_ifc']['arxeio']}",
        f"από {an['dxf']['arxeio']}, χωρίς αρχικό IFC",
        "Εγκρίσιμο: " + ("ναι, μετά τις επιβεβαιώσεις" if an["egkrisimo"] else "ΟΧΙ, πριν απαντηθούν:"),
        *(f"  - {x}" for x in an["empodia"]),
        "",
        f"Στήθηκαν {n} στοιχεία, {an['kratisan_kodiko']} με τον κωδικό που είχαν",
        *(f"  - {k} × {v}" for k, v in an["stithikan"].items()),
        "",
        "Όροφοι: " + ", ".join(f"{o} στο {z:.2f} m".replace(".", ",") for o, z in an["orofoi"].items()),
        *(f"  - επιβεβαίωσε: {x}" for x in an["ektimiseis_orofon"]),
    ]
    den = [
        (an["polla_somata"], "έχουν πολλά σώματα: τα μέρη τους δεν είναι χωριστά στοιχεία"),
        (an["xoris_typo"], "είχαν τύπο στο παλιό μοντέλο: δεν ξαναστήθηκε"),
        (an["polla_ylika"], "έχουν πολλά υλικά: κρατήθηκαν τα ονόματα, όχι το πάχος κάθε στρώσης"),
    ]
    if any(k for k, _ in den):
        g += ["", "Όσα δεν γράφει το σχέδιο", *(f"  - {k} {t}" for k, t in den if k)]
    for k, titlos in (("epivevaiose", "Επιβεβαίωσε"), ("statikos_elegxos", "Θέλουν στατικό έλεγχο")):
        if an[k]:
            g += ["", f"{titlos}: {len(an[k])}"]
            g += [f"  - {x['Storey']} · {x['IfcClass']} «{x['Name'] or x['handle']}»: {x['ti']}" for x in an[k]]
    if an["agnosta"]:
        g += ["", f"Σχήματα που δεν έγιναν στοιχεία: {len(an['agnosta'])} (αν δεν είναι στοιχεία: --agnoise LAYER)"]
        m = Counter((x["layer"], x["ti"]) for x in an["agnosta"])
        g += [f"  - layer «{y}» × {k}: {ti}" for (y, ti), k in sorted(m.items())]
    if an["elegxos_eisodou"]:
        g += ["", "Από τον έλεγχο εισόδου"]
        g += [f"  - {e['orofos'] or 'όλο το αρχείο'}: {e['keimeno']}" for e in an["elegxos_eisodou"]]
    return "\n".join(g) + "\n"


__all__ = ["PROEPILOGES", "Proepiloges", "keimeno_miden", "stise_apo_miden"]
