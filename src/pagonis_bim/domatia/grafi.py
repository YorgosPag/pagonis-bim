# mypy: disallow-untyped-calls=False
"""Τα δωμάτια ως IfcSpace σε ανοιχτό IFC και το αποτύπωμα του ΝΟΚ (ΔΩΜ-01, #262).

Μοτίβο IFC 4.3 (όπως Revit / ArchiCAD «Room» → IfcSpace):

- κάθε δωμάτιο: `IfcSpace`, `PredefinedType` INTERNAL, `CompositionType` ELEMENT, `ObjectType` «ΔΩΜΑΤΙΟ»,
  `Name` = αριθμός, `LongName` = όνομα· σώμα `SweptSolid` (`IfcExtrudedAreaSolid` από το δάπεδο ως την οροφή)·
  `Qto_SpaceBaseQuantities` (NetFloorArea, GrossFloorArea, Height, NetPerimeter, GrossPerimeter, NetVolume)·
  `Pset_SpaceCommon` (Reference, Category από την `katigoria()`, IsExternal)· `PGH_Δωμάτιο` (ακίνητο, ετικέτα DWG, πηγή,
  κατάσταση ΥΠΟΨΗΦΙΟ)· σε κρυφή στρώση `ΧΩΡΟΙ_ΔΩΜΑΤΙΩΝ`.
- χωρική δομή: **νέο** `IfcRelAggregates` ανά όροφο (όροφος → δωμάτια). Τα υπάρχοντα relations δεν αγγίζονται.
- ομαδοποίηση ανά ακίνητο: **νέα** `IfcZone` (ObjectType «ΔΩΜΑΤΙΑ_ΑΚΙΝΗΤΟΥ») με νέο `IfcRelAssignsToGroup`.
  Όχι aggregation κάτω από τον χώρο του ακινήτου: θα ήθελε `CompositionType` COMPLEX στους χώρους του ΝΟΚ (αλλαγή
  τους) και ELEMENT κάτω από ELEMENT δεν είναι σωστή ιεραρχία· η IfcZone είναι η ομάδα χώρων του IFC 4.3, και ένα
  IfcSpace μπορεί να ανήκει σε πολλές ζώνες.

Γραμμές διαχωρισμού (ΔΩΜ-02, #264, όπως οι «Room Separation Lines» του Revit): κάθε γραμμή είναι
`IfcVirtualElement` με `PredefinedType` BOUNDARY (IFC 4.3), αναπαράσταση «Axis» / «Curve2D» στο επίπεδο του ορόφου,
μέσα στον όροφο (νέο `IfcRelContainedInSpatialStructure`) και σε κρυφή στρώση `ΔΙΑΧΩΡΙΣΜΟΙ_ΔΩΜΑΤΙΩΝ`. Για κάθε
δωμάτιο που χωρίζει: `IfcRelSpaceBoundary` (VIRTUAL, INTERNAL) με τη γραμμή ως `IfcConnectionCurveGeometry`.
Κανένας ψεύτικος τοίχος.

Τα GlobalId όλων των νέων οντοτήτων βγαίνουν ντετερμινιστικά από (sha256 πηγής, όροφος, αριθμός).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from typing import Any

import ifcopenshell
import ifcopenshell.guid
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import numpy as np

from ..symfiliosi.geometria import kommatia
from ..xoroi_domation import (
    OBJECTTYPE_DOMATIOU,
    OBJECTTYPE_GRAMMIS,
    OBJECTTYPE_ZONIS,
    ONOMA_ZONIS_KOINOXRISTON,
    einai_domatio,
    einai_zoni_domation,
)
from .diaxorismos import GrammiDiaxorismou
from .katigoria import einai_exoterikos, katigoria
from .perioxes import Domatio

STROSI = "ΧΩΡΟΙ_ΔΩΜΑΤΙΩΝ"
STROSI_GRAMMON = "ΔΙΑΧΩΡΙΣΜΟΙ_ΔΩΜΑΤΙΩΝ"
PSET = "PGH_Δωμάτιο"
PSET_COMMON = "Pset_SpaceCommon"
QTO = "Qto_SpaceBaseQuantities"
KATASTASI = "ΥΠΟΨΗΦΙΟ"


def guid(*kleidia: object) -> str:
    """GlobalId από σταθερά κλειδιά (ίδια είσοδος → ίδιο αρχείο)."""
    return str(ifcopenshell.guid.compress(hashlib.md5("|".join(map(str, kleidia)).encode("utf-8")).hexdigest()))


# ------------------------------------------------------------------ αποτύπωμα ΝΟΚ (για την απόδειξη «ΝΟΚ αμετάβλητο»)


def _seira(x: Any, vathos: int = 0) -> Any:
    """Πλήρης σειριοποίηση οντότητας (θετικά γνωρίσματα, αναδρομικά), χωρίς τα #id του αρχείου."""
    if isinstance(x, ifcopenshell.entity_instance):
        if vathos > 40:
            return x.is_a()
        return [x.is_a(), [_seira(x[i], vathos + 1) for i in range(len(x))]]
    if isinstance(x, (list, tuple)):
        return [_seira(a, vathos + 1) for a in x]
    if isinstance(x, float):
        return round(x, 9)
    return x


def _stroseis(e: Any) -> list[str]:
    ap: list[str] = []
    if e.Representation is not None:
        for r in e.Representation.Representations:
            ap += [str(s.Name) for s in getattr(r, "LayerAssignments", ()) or ()]
            for it in r.Items:
                ap += [str(s.Name) for s in getattr(it, "LayerAssignments", ()) or ()]
    return sorted(ap)


def _psets(e: Any) -> dict[str, Any]:
    """Οι ιδιότητες / ποσότητες χωρίς τα #id του αρχείου."""
    return {n: {k: v for k, v in d.items() if k != "id"} for n, d in uel.get_psets(e).items()}


def apotyposma_nok(f: Any) -> tuple[str, int, int]:
    """(sha256, πλήθος χώρων, πλήθος ζωνών) όλων των IfcSpace / IfcZone **εκτός** από τα δωμάτια και τις ζώνες τους:
    γνωρίσματα, ιδιότητες / ποσότητες, τοποθέτηση, σώμα (πλήρως), ιεραρχία, ζώνες, στρώσεις."""
    xoroi = []
    for s in f.by_type("IfcSpace"):
        if einai_domatio(s):
            continue
        xoroi.append(
            {
                "gid": s.GlobalId,
                "attr": _seira(s)[1][2:],  # χωρίς GlobalId / OwnerHistory (το GlobalId είναι κλειδί)
                "psets": _psets(s),
                "topos": np.round(upl.get_local_placement(s.ObjectPlacement), 6).tolist()
                if s.ObjectPlacement
                else None,
                "mesa_se": getattr(uel.get_aggregate(s) or uel.get_container(s), "GlobalId", None),
                "zones": sorted(
                    r.RelatingGroup.GlobalId
                    for r in s.HasAssignments or ()
                    if r.is_a("IfcRelAssignsToGroup") and not einai_zoni_domation(r.RelatingGroup)
                ),
                "stroseis": _stroseis(s),
            }
        )
    zones = []
    for z in f.by_type("IfcZone"):
        if einai_zoni_domation(z):
            continue
        meli = sorted(o.GlobalId for r in z.IsGroupedBy or () for o in r.RelatedObjects if not einai_domatio(o))
        zones.append({"gid": z.GlobalId, "attr": _seira(z)[1][2:], "psets": _psets(z), "meli": meli})
    xoroi.sort(key=lambda d: d["gid"])
    zones.sort(key=lambda d: d["gid"])
    keimeno = json.dumps({"xoroi": xoroi, "zones": zones}, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(keimeno.encode("utf-8")).hexdigest(), len(xoroi), len(zones)


# ------------------------------------------------------------------ εγγραφή


def _context_body(f: Any) -> Any:
    for c in f.by_type("IfcGeometricRepresentationSubContext"):
        if c.ContextIdentifier == "Body":
            return c
    for c in f.by_type("IfcGeometricRepresentationContext"):
        if c.ContextType == "Model":
            return c
    raise ValueError("το IFC δεν έχει πλαίσιο αναπαράστασης Model / Body")


def _polyline(f: Any, coords: Iterable[tuple[float, float]]) -> Any:
    c = [tuple(map(float, p)) for p in coords]
    if c[0] != c[-1]:
        c.append(c[0])
    return f.create_entity("IfcPolyline", Points=[f.create_entity("IfcCartesianPoint", Coordinates=p) for p in c])


def _profil(f: Any, poly: Any, metatropi: Any) -> Any:
    ext = _polyline(f, [metatropi(x, y) for x, y in poly.exterior.coords])
    if not poly.interiors:
        return f.create_entity("IfcArbitraryClosedProfileDef", ProfileType="AREA", OuterCurve=ext)
    inner = [_polyline(f, [metatropi(x, y) for x, y in i.coords]) for i in poly.interiors]
    return f.create_entity("IfcArbitraryProfileDefWithVoids", ProfileType="AREA", OuterCurve=ext, InnerCurves=inner)


def _metatropi_orofou(storey: Any, k: float) -> tuple[Any, float]:
    """(κόσμος m → τοπικά του ορόφου σε μονάδες αρχείου, στάθμη ορόφου σε m). Μόνο στροφή γύρω από z."""
    M = upl.get_local_placement(storey.ObjectPlacement) if storey.ObjectPlacement else np.eye(4)
    if not np.allclose(M[2, :3], [0, 0, 1]) or not np.allclose(M[:2, 2], 0):
        raise ValueError(f"ο όροφος {storey.Name} έχει κεκλιμένη τοποθέτηση· δεν υποστηρίζεται")
    Mi = np.linalg.inv(M)

    def metatropi(x: float, y: float) -> tuple[float, float]:
        v = Mi @ np.array([x / k, y / k, 0.0, 1.0])
        return round(float(v[0]), 3), round(float(v[1]), 3)

    return metatropi, float(M[2, 3]) * k


def _timi(f: Any, tipos: str, v: Any) -> Any:
    return f.create_entity(tipos, v)


def _pset(f: Any, gid: str, onoma: str, idiotites: dict[str, tuple[str, Any]], antikeimena: list[Any]) -> None:
    props = [
        f.create_entity("IfcPropertySingleValue", Name=n, NominalValue=_timi(f, t, v))
        for n, (t, v) in idiotites.items()
        if v is not None
    ]
    ps = f.create_entity("IfcPropertySet", GlobalId=guid(gid, onoma), Name=onoma, HasProperties=props)
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=guid(gid, onoma, "rel"),
        RelatedObjects=antikeimena,
        RelatingPropertyDefinition=ps,
    )


def _qto(f: Any, gid: str, sp: Any, emvado: float, ypsos_arxeiou: float, perimetros: float, ogkos: float) -> None:
    """`Qto_SpaceBaseQuantities`: εμβαδά, ύψος, περίμετρος (μονάδα μήκους αρχείου) και καθαρός όγκος (εμβαδό × ύψος)."""
    q = [
        f.create_entity("IfcQuantityArea", Name="NetFloorArea", AreaValue=round(emvado, 4)),
        f.create_entity("IfcQuantityArea", Name="GrossFloorArea", AreaValue=round(emvado, 4)),
        f.create_entity("IfcQuantityLength", Name="Height", LengthValue=round(ypsos_arxeiou, 1)),
        f.create_entity("IfcQuantityLength", Name="NetPerimeter", LengthValue=round(perimetros, 3)),
        f.create_entity("IfcQuantityLength", Name="GrossPerimeter", LengthValue=round(perimetros, 3)),
        f.create_entity("IfcQuantityVolume", Name="NetVolume", VolumeValue=round(ogkos, 4)),
    ]
    eq = f.create_entity("IfcElementQuantity", GlobalId=guid(gid, QTO), Name=QTO, Quantities=q)
    f.create_entity(
        "IfcRelDefinesByProperties", GlobalId=guid(gid, QTO, "rel"), RelatedObjects=[sp], RelatingPropertyDefinition=eq
    )


def _context(f: Any, identifier: str) -> Any:
    for c in f.by_type("IfcGeometricRepresentationSubContext"):
        if c.ContextIdentifier == identifier:
            return c
    return _context_body(f)


def _eikoniko(f: Any, **kw: Any) -> Any:
    """`IfcVirtualElement` με `PredefinedType` BOUNDARY όπου το σχήμα το έχει (IFC 4.3), αλλιώς χωρίς."""
    try:
        return f.create_entity("IfcVirtualElement", PredefinedType="BOUNDARY", **kw)
    except AttributeError:
        return f.create_entity("IfcVirtualElement", **kw)


def _grapse_grammes(
    f: Any, grammes: list[GrammiDiaxorismou], xoroi: dict[int, Any], orofoi: dict[str, Any], sha_pigis: str, k: float
) -> None:
    """Οι γραμμές διαχωρισμού ως `IfcVirtualElement` + `IfcRelSpaceBoundary` προς τα δωμάτια που χωρίζουν."""
    axis = _context(f, "Axis")
    reps: list[Any] = []
    ana_orofo: dict[str, list[Any]] = {}
    metritis: dict[str, int] = {}
    for g in grammes:
        st = orofoi[g.orofos]
        metatropi, _ = _metatropi_orofou(st, k)
        metritis[g.orofos] = metritis.get(g.orofos, 0) + 1
        aa = metritis[g.orofos]
        gid = guid(sha_pigis, g.orofos, "diaxorismos", aa)
        coords = [metatropi(x, y) for x, y in g.geom.coords]
        kampyli = f.create_entity(
            "IfcPolyline", Points=[f.create_entity("IfcCartesianPoint", Coordinates=c) for c in coords]
        )
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=axis,
            RepresentationIdentifier="Axis",
            RepresentationType="Curve2D",
            Items=[kampyli],
        )
        reps.append(rep)
        ve = _eikoniko(
            f,
            GlobalId=gid,
            Name=f"ΔΙΑΧΩΡΙΣΜΟΣ {g.orofos}-{aa:02d}",
            Description=f"Γραμμή διαχωρισμού δωματίων ({g.eidos}) από την κάτοψη DWG· όχι τοίχος",
            ObjectType=OBJECTTYPE_GRAMMIS,
            ObjectPlacement=f.create_entity(
                "IfcLocalPlacement",
                PlacementRelTo=st.ObjectPlacement,
                RelativePlacement=f.create_entity(
                    "IfcAxis2Placement3D",
                    Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)),
                ),
            ),
            Representation=f.create_entity("IfcProductDefinitionShape", Representations=[rep]),
        )
        ana_orofo.setdefault(g.orofos, []).append(ve)
        for d in g.domatia:
            sp = xoroi.get(id(d))
            if sp is None:
                continue
            f.create_entity(
                "IfcRelSpaceBoundary",
                GlobalId=guid(gid, d.arithmos, "boundary"),
                RelatingSpace=sp,
                RelatedBuildingElement=ve,
                ConnectionGeometry=f.create_entity("IfcConnectionCurveGeometry", CurveOnRelatingElement=kampyli),
                PhysicalOrVirtualBoundary="VIRTUAL",
                InternalOrExternalBoundary="INTERNAL",
            )
    for on, stoixeia in ana_orofo.items():
        f.create_entity(
            "IfcRelContainedInSpatialStructure",
            GlobalId=guid(sha_pigis, on, "diaxorismoi"),
            Name="ΓΡΑΜΜΕΣ ΔΙΑΧΩΡΙΣΜΟΥ",
            RelatedElements=stoixeia,
            RelatingStructure=orofoi[on],
        )
    if reps:
        f.create_entity(
            "IfcPresentationLayerWithStyle",
            Name=STROSI_GRAMMON,
            Description="Γραμμές διαχωρισμού δωματίων (ΔΩΜ-02): κρυφή στρώση, μόνο όρια χώρων",
            AssignedItems=reps,
            LayerOn=False,
            LayerFrozen=False,
            LayerBlocked=False,
            LayerStyles=[],
        )


def arnisi_an_exei_domatia(f: Any) -> None:
    """Σταματά αν το ανοιχτό IFC έχει ήδη δωμάτια (π.χ. δόθηκε το υποψήφιο αντί για το αρχικό)."""
    if any(einai_domatio(s) for s in f.by_type("IfcSpace")):
        raise ValueError("το IFC έχει ήδη δωμάτια (IfcSpace «ΔΩΜΑΤΙΟ»)· τρέξε την εντολή στο αρχικό IFC")


def grapse(
    f: Any,
    domatia: list[Domatio],
    *,
    sha_pigis: str,
    pigi: str,
    klimaka: float,
    grammes: list[GrammiDiaxorismou] | None = None,
) -> dict[str, list[Any]]:
    """Προσθέτει τα δωμάτια (και τις γραμμές διαχωρισμού) στο ανοιχτό IFC `f` (νέες οντότητες μόνο).
    Επιστρέφει όροφο → IfcSpace.

    `klimaka`: μονάδα μήκους του αρχείου σε m. Εμβαδά σε m² (μονάδα εμβαδού του αρχείου), ύψος σε μονάδες μήκους."""
    arnisi_an_exei_domatia(f)
    k = klimaka
    body = _context_body(f)
    orofoi = {str(s.Name): s for s in f.by_type("IfcBuildingStorey")}
    aposyrsi = f.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0))
    arxi = f.create_entity(
        "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
    )
    ana_orofo: dict[str, list[Any]] = {}
    ana_akinito: dict[str, list[Any]] = {}
    reps: list[Any] = []
    ana_id: dict[int, Any] = {}
    for d in domatia:
        st = orofoi[d.orofos]
        metatropi, z_orofou = _metatropi_orofou(st, k)
        gid = guid(sha_pigis, d.orofos, d.arithmos)
        topos = f.create_entity(
            "IfcLocalPlacement",
            PlacementRelTo=st.ObjectPlacement,
            RelativePlacement=f.create_entity(
                "IfcAxis2Placement3D",
                Location=f.create_entity(
                    "IfcCartesianPoint", Coordinates=(0.0, 0.0, round((d.dapedo - z_orofou) / k, 1))
                ),
            ),
        )
        ypsos = round(d.ypsos / k, 1)
        stera = [
            f.create_entity(
                "IfcExtrudedAreaSolid",
                SweptArea=_profil(f, p, metatropi),
                Position=arxi,
                ExtrudedDirection=aposyrsi,
                Depth=ypsos,
            )
            for p in kommatia(d.poly)
        ]
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=body,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=stera,
        )
        reps.append(rep)
        sp = f.create_entity(
            "IfcSpace",
            GlobalId=gid,
            Name=d.arithmos,
            ObjectType=OBJECTTYPE_DOMATIOU,
            ObjectPlacement=topos,
            Representation=f.create_entity("IfcProductDefinitionShape", Representations=[rep]),
            LongName=d.onoma,
            CompositionType="ELEMENT",
            PredefinedType="INTERNAL",
        )
        _qto(f, gid, sp, d.emvado, ypsos, float(d.poly.length) / k, d.emvado * d.ypsos)
        _pset(
            f,
            gid,
            PSET_COMMON,
            {
                "Reference": ("IfcIdentifier", d.arithmos),
                "Category": ("IfcLabel", katigoria(d.onoma)[0]),
                "IsExternal": ("IfcBoolean", einai_exoterikos(d.onoma)),
            },
            [sp],
        )
        _pset(
            f,
            gid,
            PSET,
            {
                "Κωδικός_ακινήτου": ("IfcIdentifier", d.akinito),
                "Ετικέτα_DWG": ("IfcLabel", " / ".join(d.etiketes) if d.etiketes else "χωρίς ετικέτα"),
                "Πηγή_ύψους": ("IfcLabel", d.pigi_ypsous or None),
                "Πηγή_ονόματος": ("IfcLabel", d.pigi or None),
                "Πρόταση_ονόματος": ("IfcLabel", d.protasi or None),
                "Αιτιολόγηση": ("IfcText", d.aitiologia or None),
                "Έγκριση": ("IfcLabel", d.egkrisi or None),
                "Πηγή": ("IfcText", pigi),
                "Κατάσταση": ("IfcLabel", KATASTASI),
            },
            [sp],
        )
        ana_orofo.setdefault(d.orofos, []).append(sp)
        ana_id[id(d)] = sp
        ana_akinito.setdefault(d.akinito or ONOMA_ZONIS_KOINOXRISTON, []).append(sp)

    for on, xoroi in ana_orofo.items():
        f.create_entity(
            "IfcRelAggregates",
            GlobalId=guid(sha_pigis, on, "aggregates"),
            Name="ΔΩΜΑΤΙΑ",
            RelatingObject=orofoi[on],
            RelatedObjects=xoroi,
        )
    for kod, xoroi in sorted(ana_akinito.items()):
        koino = kod == ONOMA_ZONIS_KOINOXRISTON
        z = f.create_entity(
            "IfcZone",
            GlobalId=guid(sha_pigis, kod, "zone"),
            Name=kod if koino else f"ΔΩΜΑΤΙΑ {kod}",
            ObjectType=OBJECTTYPE_ZONIS,
            LongName="Κοινόχρηστα δωμάτια (χωρίς ακίνητο)" if koino else f"Δωμάτια του ακινήτου {kod}",
        )
        f.create_entity(
            "IfcRelAssignsToGroup", GlobalId=guid(sha_pigis, kod, "group"), RelatedObjects=xoroi, RelatingGroup=z
        )
    if reps:
        f.create_entity(
            "IfcPresentationLayerWithStyle",
            Name=STROSI,
            Description="Δωμάτια (ΔΩΜ-01): κρυφή στρώση, για να μην κρύβουν την κάτοψη",
            AssignedItems=reps,
            LayerOn=False,
            LayerFrozen=False,
            LayerBlocked=False,
            LayerStyles=[],
        )
    if grammes:
        _grapse_grammes(f, grammes, ana_id, orofoi, sha_pigis, k)
    return ana_orofo
