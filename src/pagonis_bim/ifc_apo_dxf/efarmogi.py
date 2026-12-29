"""Οι αλλαγές πάνω στο αντίγραφο του IFC: θέσεις, νέα σώματα, αντίγραφα, νέα στοιχεία, σβήσιμο.

Ό,τι δεν αναφέρεται εδώ δεν αγγίζεται: υλικά, ιδιότητες, τύποι, ομάδες και GlobalId μένουν όπως ήταν."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

import ifcopenshell.api.root
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np

from ..dxf3d.montelo import ANOIGMA, KOUFOMATA
from .sxima import Pinakas, Soma, akinito

NeoGid = Callable[[str], str]
_KOINA = ["IfcRepresentationContext", "IfcMaterialDefinition", "IfcPresentationStyle", "IfcOwnerHistory"]


def _kathara(x: Any) -> float:
    """Χωρίς τον θόρυβο των πράξεων: 4.15 και όχι 4.1499999999999."""
    return round(float(x), 9) + 0.0


class Efarmogi:
    def __init__(self, f: Any) -> None:
        self.f = f
        self.k = float(uun.calculate_unit_scale(f))
        self.oh = next(iter(f.by_type("IfcOwnerHistory")), None)

    # --- θέσεις -------------------------------------------------------------------------------------------------

    def kosmos(self, thesi: Any) -> Pinakas:
        """Πίνακας στον κόσμο, με τη μετατόπιση σε μέτρα."""
        m = np.eye(4) if thesi is None else np.array(upl.get_local_placement(thesi), dtype=np.float64)
        m[:3, 3] *= self.k
        return m

    def _axones(self, m: Pinakas) -> Any:
        def dieft(v: Pinakas) -> Any:
            return self.f.create_entity("IfcDirection", tuple(_kathara(x) for x in v / np.linalg.norm(v)))

        return self.f.create_entity(
            "IfcAxis2Placement3D",
            Location=self.f.create_entity("IfcCartesianPoint", tuple(_kathara(x / self.k) for x in m[:3, 3])),
            Axis=dieft(m[:3, 2]),
            RefDirection=dieft(m[:3, 0]),
        )

    def neo_thesi(self, goneas: Any, kosmos: Pinakas) -> Any:
        """Τοποθέτηση σχετική με τη θέση `goneas`, ώστε στον κόσμο να βγαίνει ο πίνακας `kosmos`."""
        return self.f.create_entity(
            "IfcLocalPlacement",
            PlacementRelTo=goneas,
            RelativePlacement=self._axones(np.linalg.inv(self.kosmos(goneas)) @ kosmos),
        )

    def metakinise(self, kiniseis: Mapping[str, Pinakas]) -> None:
        """`kiniseis`: GlobalId → πίνακας, για κάθε στοιχείο με δική του οντότητα στο σχέδιο. Τα μέρη ακολουθούν τον
        γονέα τους. Στοιχείο με δική του οντότητα πάει εκεί που λέει το σχέδιο, όχι όπου το πάει ο τοίχος του."""
        mnimi: dict[int, Pinakas] = {}

        def tou(p: Any) -> Pinakas:
            if p.id() not in mnimi:
                g = goneas_mesa(p)
                mnimi[p.id()] = kiniseis[p.GlobalId] if p.GlobalId in kiniseis else np.eye(4) if g is None else tou(g)
            return mnimi[p.id()]

        palia: dict[int, Pinakas] = {}
        nea: dict[int, Pinakas] = {}
        theseis = [x for x in self.f.by_type("IfcLocalPlacement")]
        for x in theseis:
            palia[x.id()] = self.kosmos(x)
            t = [tou(p) for p in x.PlacesObject]
            if any(np.abs(q - t[0]).max() > 1e-9 for q in t[1:]):
                raise ValueError(f"μία τοποθέτηση (#{x.id()}) ανήκει σε στοιχεία που μετακινήθηκαν αλλιώς")
            nea[x.id()] = t[0] @ palia[x.id()] if t and not akinito(t[0]) else palia[x.id()]
        for x in theseis:
            g = x.PlacementRelTo
            gp = palia[g.id()] if g is not None and g.id() in palia else np.eye(4)
            gn = nea[g.id()] if g is not None and g.id() in nea else np.eye(4)
            if akinito(np.linalg.inv(gp) @ gn) and nea[x.id()] is palia[x.id()]:
                continue
            topiko = np.linalg.inv(gn) @ nea[x.id()]
            if np.abs(topiko - np.linalg.inv(gp) @ palia[x.id()]).max() <= 1e-9:
                continue
            paliofili = x.RelativePlacement
            x.RelativePlacement = self._axones(topiko)
            if not self.f.get_total_inverses(paliofili):
                uel.remove_deep2(self.f, paliofili)

    # --- σώματα -------------------------------------------------------------------------------------------------

    def logos_oxi_neo_soma(self, e: Any) -> str | None:
        if any(e.is_a(k) for k in KOUFOMATA):
            return "κούφωμα με άλλο μέγεθος θέλει άλλο τύπο κουφώματος"
        if any(getattr(m, "Representation", None) for m in meri(e)):
            return "αποτελείται από μέρη, και δεν ξέρουμε ποιο άλλαξε"
        r: list[Any] = list(e.Representation.Representations) if e.Representation else []
        if len(r) != 1 or r[0].RepresentationIdentifier != "Body":
            return "έχει πολλές αναπαραστάσεις"
        if self.f.get_total_inverses(r[0]) > 1 + len(r[0].LayerAssignments) or len(e.Representation.ShapeOfProduct) > 1:
            return "το σχήμα του το μοιράζονται και άλλα στοιχεία"
        if any(i.is_a("IfcMappedItem") for i in r[0].Items):
            return "το σχήμα του έρχεται από τύπο"
        return None

    def _antikeimena(self, s: Soma, w: Pinakas) -> tuple[str, list[Any]]:
        """Τα αντικείμενα του σώματος στις τοπικές συντεταγμένες του στοιχείου που στέκεται στο `w`."""
        f, k, inv = self.f, self.k, np.linalg.inv(w)
        if s.plegma is not None:
            v = (s.plegma[0] @ inv[:3, :3].T + inv[:3, 3]) / k
            c = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(map(_kathara, x)) for x in v])
            t = [tuple(int(i) + 1 for i in x) for x in s.plegma[1]]
            return "Tessellation", [f.create_entity("IfcTriangulatedFaceSet", Coordinates=c, CoordIndex=t)]
        r = []
        for g, z0, z1 in s.prismata:
            arxi = np.array([*g.exterior.coords[0][:2], z0])

            def grammi(c: Any, arxi: Pinakas = arxi) -> Any:
                p = [(_kathara((x - arxi[0]) / k), _kathara((y - arxi[1]) / k)) for x, y, *_ in list(c.coords)[:-1]]
                q = [f.create_entity("IfcCartesianPoint", x) for x in p]
                return f.create_entity("IfcPolyline", [*q, q[0]])

            mesa = [grammi(i) for i in g.interiors]
            profil = f.create_entity(
                "IfcArbitraryProfileDefWithVoids" if mesa else "IfcArbitraryClosedProfileDef",
                ProfileType="AREA",
                OuterCurve=grammi(g.exterior),
                **({"InnerCurves": mesa} if mesa else {}),
            )
            m = np.eye(4)
            m[:3, 3] = arxi
            r.append(
                f.create_entity(
                    "IfcExtrudedAreaSolid",
                    SweptArea=profil,
                    Position=self._axones(inv @ m),
                    ExtrudedDirection=f.create_entity("IfcDirection", (0.0, 0.0, 1.0)),
                    Depth=_kathara((z1 - z0) / k),
                )
            )
        return "SweptSolid", r

    def neo_soma(self, e: Any, s: Soma) -> list[str]:
        """Νέο σώμα, ίδιος GlobalId και ίδια όψη. Επιστρέφει όσα Qto σβήστηκαν: μετρούσαν το παλιό σχήμα."""
        f, r = self.f, e.Representation.Representations[0]
        palia = list(r.Items)
        styl = next((t.Styles for i in palia for t in i.StyledByItem), None)
        eidos, nea = self._antikeimena(s, self.kosmos(e.ObjectPlacement))
        for i in nea if styl else ():
            f.create_entity("IfcStyledItem", Item=i, Styles=styl)
        for y in f.by_type("IfcPresentationLayerAssignment"):
            if any(a in palia for a in y.AssignedItems):
                y.AssignedItems = [*(a for a in y.AssignedItems if a not in palia), *nea]
        r.Items, r.RepresentationType = nea, eidos
        for i in palia:
            for t in list(i.StyledByItem):
                f.remove(t)
            if not f.get_total_inverses(i):
                uel.remove_deep2(f, i)
        return self._svise_qto(e)

    def _svise_qto(self, e: Any) -> list[str]:
        r = []
        for x in list(e.IsDefinedBy):
            p = x.RelatingPropertyDefinition if x.is_a("IfcRelDefinesByProperties") else None
            if p is None or not p.is_a("IfcElementQuantity"):
                continue
            r.append(str(p.Name))
            if len(x.RelatedObjects) > 1:
                x.RelatedObjects = [o for o in x.RelatedObjects if o != e]
            else:
                self.f.remove(x)
                if not self.f.get_total_inverses(p):
                    uel.remove_deep2(self.f, p)
        return r

    # --- νέα στοιχεία και αντίγραφα -----------------------------------------------------------------------------

    def _rel(self, klasi: str, gid: str, **kw: Any) -> Any:
        return self.f.create_entity(klasi, GlobalId=gid, OwnerHistory=self.oh, **kw)

    def ston_orofo(self, e: Any, orofos: Any, gid: str) -> None:
        palio = next(iter(getattr(e, "ContainedInStructure", None) or ()), None)
        if palio is not None:
            if palio.RelatingStructure == orofos:
                return
            if len(palio.RelatedElements) > 1:
                palio.RelatedElements = [x for x in palio.RelatedElements if x != e]
            else:
                self.f.remove(palio)
        r = next(iter(orofos.ContainsElements), None)
        if r is not None:
            r.RelatedElements = [*r.RelatedElements, e]
        else:
            self._rel("IfcRelContainedInSpatialStructure", gid, RelatedElements=[e], RelatingStructure=orofos)

    def neo_stoixeio(
        self, klasi: str, gid: str, s: Soma, goneas: Any, context: Any, thesi: Pinakas | None = None
    ) -> Any:
        """Στοιχείο που σχεδιάστηκε από την αρχή: μόνο κλάση και σχήμα, τα άλλα τα συμπληρώνει ο αρχιτέκτονας."""
        g = goneas.ObjectPlacement
        w = self.kosmos(g) if thesi is None else thesi
        eidos, i = self._antikeimena(s, w)
        r = self.f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=context,
            RepresentationIdentifier="Body",
            RepresentationType=eidos,
            Items=i,
        )
        return self.f.create_entity(
            klasi,
            GlobalId=gid,
            OwnerHistory=self.oh,
            ObjectPlacement=self.neo_thesi(g, w),
            Representation=self.f.create_entity("IfcProductDefinitionShape", Representations=[r]),
        )

    def antigrafo(self, e: Any, neo: NeoGid, kinisi: Pinakas, goneas: Any) -> Any:
        """Αντίγραφο με δικό του GlobalId, ίδια υλικά, ιδιότητες, τύπο και μέρη, στη θέση `kinisi` · αρχική.
        `goneas`: το στοιχείο ή ο όροφος όπου μετριέται η θέση του. Ανοίγματα και κουφώματα δεν αντιγράφονται μαζί."""
        f = self.f
        a = {k: v for k, v in e.get_info(recursive=False).items() if k not in ("id", "type", "GlobalId")}
        a["ObjectPlacement"] = self.neo_thesi(goneas.ObjectPlacement, kinisi @ self.kosmos(e.ObjectPlacement))
        a["Representation"] = self._antigrafo_sximatos(e.Representation) if e.Representation else None
        n = f.create_entity(e.is_a(), GlobalId=neo(e.GlobalId), **a)
        for x in getattr(e, "HasAssociations", None) or ():
            x.RelatedObjects = [*x.RelatedObjects, n]
        for x in getattr(e, "IsTypedBy", None) or ():
            x.RelatedObjects = [*x.RelatedObjects, n]
        for x in getattr(e, "IsDefinedBy", None) or ():
            if x.is_a("IfcRelDefinesByProperties"):
                p = uel.copy_deep(f, x.RelatingPropertyDefinition, exclude=["IfcOwnerHistory"])
                p.GlobalId = neo(f"{e.GlobalId}/{x.RelatingPropertyDefinition.GlobalId}")
                gid = neo(f"{e.GlobalId}/{x.GlobalId}")
                self._rel("IfcRelDefinesByProperties", gid, RelatedObjects=[n], RelatingPropertyDefinition=p)
        amesa = [m for r in getattr(e, "IsDecomposedBy", None) or () for m in r.RelatedObjects]
        if amesa:
            nea = [self.antigrafo(m, neo, kinisi, n) for m in amesa]
            self._rel("IfcRelAggregates", neo(f"{e.GlobalId}/meri"), RelatingObject=n, RelatedObjects=nea)
        return n

    def _antigrafo_sximatos(self, sx: Any) -> Any:
        f, q = self.f, []
        for r in sx.Representations:
            i = []
            for x in r.Items:
                y = uel.copy_deep(f, x, exclude=[*_KOINA, "IfcRepresentationMap"])
                for t in x.StyledByItem:
                    f.create_entity("IfcStyledItem", Item=y, Styles=t.Styles, Name=t.Name)
                for lay in x.LayerAssignment:
                    lay.AssignedItems = [*lay.AssignedItems, y]
                i.append(y)
            n = f.create_entity(
                "IfcShapeRepresentation", r.ContextOfItems, r.RepresentationIdentifier, r.RepresentationType, i
            )
            for lay in r.LayerAssignments:
                lay.AssignedItems = [*lay.AssignedItems, n]
            q.append(n)
        return f.create_entity("IfcProductDefinitionShape", sx.Name, sx.Description, q)

    def kopse(self, forea: Any, anoigma: Any, gid: str) -> None:
        self._rel("IfcRelVoidsElement", gid, RelatingBuildingElement=forea, RelatedOpeningElement=anoigma)

    def gemise(self, anoigma: Any, koufoma: Any, gid: str) -> None:
        self._rel("IfcRelFillsElement", gid, RelatingOpeningElement=anoigma, RelatedBuildingElement=koufoma)

    def svise(self, e: Any) -> None:
        for m in [m for r in getattr(e, "IsDecomposedBy", None) or () for m in r.RelatedObjects]:
            self.svise(m)
        ifcopenshell.api.root.remove_product(self.f, product=e)


def meri(e: Any) -> list[Any]:
    """Τα στοιχεία από όπου αποτελείται. Τα ανοίγματα δεν είναι μέρη του."""
    q = [m for r in getattr(e, "IsDecomposedBy", None) or () for m in r.RelatedObjects]
    return [x for m in q for x in (m, *meri(m))]


def goneas_mesa(p: Any) -> Any:
    """Πού ανήκει ένα στοιχείο που δεν έχει δική του οντότητα στο σχέδιο: σύνολο, σύνδεση ή ο φορέας του ανοίγματος."""
    if p.is_a("IfcElement") or p.is_a("IfcPort"):
        for r in getattr(p, "Decomposes", None) or ():
            if r.RelatingObject.is_a("IfcElement"):
                return r.RelatingObject
        for r in getattr(p, "Nests", None) or ():
            if r.RelatingObject.is_a("IfcElement"):
                return r.RelatingObject
        for r in getattr(p, "ContainedIn", None) or ():  # θύρα δικτύου σε IFC2X3 τρόπο σύνδεσης
            return r.RelatedElement
    if p.is_a(ANOIGMA) and p.VoidsElements:
        return p.VoidsElements[0].RelatingBuildingElement
    return None
