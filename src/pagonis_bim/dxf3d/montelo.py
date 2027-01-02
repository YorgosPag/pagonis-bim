# mypy: disallow-untyped-calls=False
"""Ανάγνωση του IFC (μόνο ανάγνωση) για το τρισδιάστατο DXF: στοιχεία, όροφοι, υλικά, Pset, χρώμα και σχήμα.

Ο τοίχος διαβάζεται ολόκληρος, χωρίς να αφαιρεθούν τα ανοίγματά του: κάθε άνοιγμα είναι δική του οντότητα, ώστε να
μετακινείται χωρίς να ξανασχεδιαστεί ο τοίχος."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun

from ..katopseis.ifc import Orofos, _einai_meros, _meri, _thesi
from ..plegma import etoima_trigona, plegmata
from ..symfiliosi.geometria import Plegma
from . import sxima
from .emfanisi import KRYFA, Emfanisi

ANOIGMA = "IfcOpeningElement"
KOUFOMATA = ("IfcDoor", "IfcWindow")
SKELETOS = ("IfcMember", "IfcPlate")  # κάσα, φύλλα και τζάμια ενός κουφώματος, χωρίς ρολό και εξαρτήματα
XORIS_LAYER = "κλάση IFC"
DIKO_LAYER = "δικό του, παγωμένο"
XORIS = ("IfcVirtualElement",)
ME_PAXOS = (
    *("IfcWall", "IfcSlab", "IfcRoof", "IfcCovering", "IfcPlate", "IfcBeam", "IfcColumn", "IfcMember"),
    *("IfcCurtainWall", "IfcFooting", ANOIGMA, *KOUFOMATA),
)
PSETS = ("Pset_*Common",)  # φέρον, εξωτερικό, πυραντίσταση, U: όσα δεν φαίνονται στο σχήμα
PAXOS_QTO = ("Width", "Depth", "Thickness")


@dataclass
class Stoixeio:
    gid: str
    klasi: str
    onoma: str | None
    layer: str
    layer_pigi: str  # "IfcPresentationLayerAssignment" ή "κλάση IFC"
    orofos: str | None
    podia: float | None
    idio: dict[str, Any]
    psets: dict[str, dict[str, Any]]
    emfanisi: Emfanisi | None  # χρώμα και διαφάνεια της επιφάνειας
    prismata: tuple[sxima.Prisma, ...]  # κενό: κεκλιμένο σχήμα, γράφεται ως πλέγμα
    plegma: Plegma


@dataclass
class Montelo:
    arxeio: Path
    sxima_ifc: str
    orofoi: list[Orofos]
    stoixeia: list[Stoixeio]
    f: Any = None  # το ανοιγμένο IFC
    meri: dict[str, int] = field(default_factory=dict)  # μέρη άλλου στοιχείου ανά κλάση: δεν βγαίνουν χωριστά
    evrimata: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))


def _yliko(e: Any) -> tuple[str | None, float | None]:
    """(όνομα υλικού όπως στο IFC, άθροισμα στρώσεων σε μονάδες αρχείου)· πολλά υλικά χωρίζονται με « + »."""
    m = uel.get_material(e, should_skip_usage=True)
    if m is None:
        return None, None
    if m.is_a("IfcMaterialLayerSet"):
        o = [x.Material.Name for x in m.MaterialLayers if x.Material]
        return " + ".join(o) or None, sum(float(x.LayerThickness) for x in m.MaterialLayers)
    return " + ".join(dict.fromkeys(str(x.Name) for x in uel.get_materials(e))) or None, None


def onoma_ylikou(e: Any) -> str | None:
    return _yliko(e)[0]


def _xroma_styl(styl: Any) -> Emfanisi | None:
    for s in styl:
        if s.is_a("IfcPresentationStyleAssignment"):
            c = _xroma_styl(s.Styles)
            if c is not None:
                return c
        for r in s.Styles if s.is_a("IfcSurfaceStyle") else ():
            if r.is_a("IfcSurfaceStyleShading"):
                k = r.SurfaceColour
                rgb = sum(round(255 * float(x)) << n for x, n in ((k.Red, 16), (k.Green, 8), (k.Blue, 0)))
                return Emfanisi(rgb, float(getattr(r, "Transparency", None) or 0.0))
    return None


def xroma(e: Any) -> Emfanisi | None:
    """Το χρώμα της επιφάνειας όπως στο μοντέλο: του σχήματος, αλλιώς του υλικού."""
    for r in e.Representation.Representations if getattr(e, "Representation", None) else ():
        for i in r.Items:
            q = i.MappingSource.MappedRepresentation.Items if i.is_a("IfcMappedItem") else (i,)
            for x in (i, *q):
                for s in getattr(x, "StyledByItem", None) or ():
                    c = _xroma_styl(s.Styles)
                    if c is not None:
                        return c
    for m in uel.get_materials(e):
        for d in m.HasRepresentation or ():
            for r in d.Representations:
                for s in r.Items:
                    c = _xroma_styl(s.Styles) if s.is_a("IfcStyledItem") else None
                    if c is not None:
                        return c
    return None


def emfanisi(e: Any, meri: list[Any], egkekrimena: Mapping[str, Emfanisi]) -> Emfanisi | None:
    """Το εγκεκριμένο χρώμα του στοιχείου, αλλιώς το συχνότερο των μερών του, αλλιώς του IFC."""

    def egk(x: Any) -> Emfanisi:  # το αρχείο χρωμάτων δεν λέει διαφάνεια: μένει του IFC
        c = xroma(x)
        return Emfanisi(egkekrimena[x.GlobalId].rgb, c.diafaneia if c else 0.0)

    if e.GlobalId in egkekrimena:
        return egk(e)
    n = Counter(egk(m) for m in meri if m.GlobalId in egkekrimena)
    if n:
        return n.most_common(1)[0][0]
    return next((c for x in (e, *meri) if (c := xroma(x)) is not None), None)


def _layers(f: Any) -> dict[int, list[str]]:
    r: dict[int, list[str]] = defaultdict(list)
    for lay in f.by_type("IfcPresentationLayerAssignment"):
        for x in lay.AssignedItems:
            r[x.id()].append(str(lay.Name))
    return r


def onomata_layer(e: Any, layers: dict[int, list[str]]) -> list[str]:
    """Τα ονόματα των layers του στοιχείου στο IFC, από την αναπαράσταση ή τα σχήματά της."""
    o: list[str] = []
    for r in e.Representation.Representations if getattr(e, "Representation", None) else ():
        for x in (r, *r.Items):
            o += layers.get(x.id(), [])
    return list(dict.fromkeys(o))


def _orofos(e: Any) -> Any:
    c = uel.get_container(e, ifc_class="IfcBuildingStorey")
    p = e
    while c is None and p is not None:  # χώρος μέσα σε χώρο, ή χώρος απευθείας στον όροφο
        p = uel.get_aggregate(p)
        c = p if p is not None and p.is_a("IfcBuildingStorey") else None
    if c is None and e.is_a(ANOIGMA) and e.VoidsElements:
        c = _orofos(e.VoidsElements[0].RelatingBuildingElement)
    return c


def _psets(e: Any) -> dict[str, dict[str, Any]]:
    return {k: {a: b for a, b in v.items() if a != "id"} for k, v in uel.get_psets(e).items()}


def _metra(v: Any, klimaka: float) -> float | None:
    return round(float(v) * klimaka, 6) if v is not None else None


def _paxos(psets: dict[str, dict[str, Any]], stroseis: float | None, klimaka: float) -> float | None:
    if stroseis:
        return stroseis * klimaka
    for k, d in psets.items():
        for x in PAXOS_QTO if k.startswith("Qto_") else ():
            if isinstance(d.get(x), int | float):
                return float(d[x]) * klimaka
    return None


def diavase(
    arxeio: Path,
    nimata: int | None = None,
    psets_dxf: Sequence[str] = PSETS,
    egkekrimena: Mapping[str, Emfanisi] | None = None,
) -> Montelo:
    """`psets_dxf`: μοτίβα ονομάτων των Pset που γράφονται στο DXF. Τα άλλα μένουν στο IFC, με κλειδί τον GlobalId.
    `egkekrimena`: εγκεκριμένο χρώμα ανά GlobalId, προηγείται από του IFC."""
    f = ifcopenshell.open(str(arxeio))
    klimaka = float(uun.calculate_unit_scale(f))
    st_ifc = f.by_type("IfcBuildingStorey")
    zo = {s.id(): float(_thesi(s, klimaka)[2, 3]) for s in st_ifc}
    mo = Montelo(
        Path(arxeio),
        str(f.schema_identifier),
        sorted((Orofos(str(s.Name), zo[s.id()]) for s in st_ifc), key=lambda o: (o.z, o.onoma)),
        [],
        f,
    )
    ev, layers = mo.evrimata, _layers(f)
    lista = [
        e
        for e in (*f.by_type("IfcElement"), *f.by_type("IfcSpace"))
        if not any(e.is_a(k) for k in XORIS) and (e.is_a(ANOIGMA) or not e.is_a("IfcFeatureElement"))
        if not (e.is_a("IfcElement") and _einai_meros(e))
    ]
    mo.meri = dict(sorted(Counter(e.is_a() for e in f.by_type("IfcElement") if _einai_meros(e)).items()))
    meri = {e.id(): _meri(e) if e.is_a("IfcElement") else [] for e in lista}
    ola_ta_meri = [*lista, *(m for q in meri.values() for m in q)]
    pl = etoima_trigona(
        f, ola_ta_meri, xoris_anoigmata=True
    )  # έτοιμα τρίγωνα χωρίς τριγωνιστή: σε αναλυτικό μοντέλο λεπτά αντί για ώρα
    pl |= plegmata(f, [e for e in ola_ta_meri if e.id() not in pl], nimata=nimata, xoris_anoigmata=True)
    gids: dict[str, int] = defaultdict(int)
    for e in sorted(lista, key=lambda e: str(e.GlobalId)):
        ti = f"{e.is_a()} «{e.Name or ''}» {e.GlobalId}"
        gids[e.GlobalId] += 1
        ola = [(x, pl[x.id()]) for x in (e, *meri[e.id()]) if x.id() in pl]
        if not ola:
            ev["χωρίς γεωμετρία"].append(ti)
            continue
        prs: tuple[sxima.Prisma, ...] = ()
        if any(e.is_a(k) for k in KOUFOMATA):
            s = [p for x, p in ola if any(x.is_a(k) for k in SKELETOS)] or [p for _, p in ola]
            plegma = sxima.mazi(s)
            k = sxima.kouti(plegma, _thesi(e, klimaka))
            prs = (k,) if k else ()
        else:
            plegma = sxima.mazi([p for _, p in ola])
            k = sxima.prisma(plegma) if len(ola) == 1 else None
            prs = (k,) if k else sxima.stoiva([p for _, p in ola])
        st = _orofos(e)
        if st is None:
            ev["χωρίς όροφο"].append(ti)
        yliko, stroseis = _yliko(e)
        if yliko is None:
            yliko = " + ".join(dict.fromkeys(y for m in meri[e.id()] if (y := _yliko(m)[0]))) or None
        if yliko is None and not (e.is_a(ANOIGMA) or e.is_a("IfcSpace")):
            ev["χωρίς υλικό"].append(ti)
        psets = _psets(e)
        z = plegma[0][plegma[1]][:, :, 2]
        z0, z1 = float(z.min()), float(z.max())
        exei_paxos = any(e.is_a(k) for k in ME_PAXOS)
        pax, pigi = _paxos(psets, stroseis, klimaka) if exei_paxos else None, "IFC"
        if pax is None and exei_paxos and prs:
            g = max((k for x in prs for k in x.perigrammata), key=lambda k: float(k.area))
            pax, pigi = sxima.paxos(g, z1 - z0), "σχήμα"
        if pax is None and exei_paxos:
            ev["χωρίς πάχος"].append(ti)
        me_podia = e.is_a(ANOIGMA) or any(e.is_a(k) for k in KOUFOMATA)
        podia = z0 - zo[st.id()] if me_podia and st is not None else None
        onomata = onomata_layer(e, layers)
        if len(onomata) > 1:
            ev["πολλά layers στο IFC, κρατήθηκε το πρώτο"].append(f"{ti}: {', '.join(onomata)}")
        typos = uel.get_type(e)
        patera = (
            e.VoidsElements[0].RelatingBuildingElement.GlobalId
            if e.is_a(ANOIGMA) and e.VoidsElements
            else e.FillsVoids[0].RelatingOpeningElement.GlobalId
            if getattr(e, "FillsVoids", None)
            else None
        )
        kryfo = next((k for k in KRYFA if e.is_a(k)), None)
        if kryfo:
            layer, layer_pigi = kryfo, DIKO_LAYER
        else:
            layer, layer_pigi = (onomata[0], "IfcPresentationLayerAssignment") if onomata else (e.is_a(), XORIS_LAYER)
        idio = {
            "GlobalId": e.GlobalId,
            "IfcClass": e.is_a(),
            "Name": e.Name,
            "Description": e.Description,
            "ObjectType": e.ObjectType,
            "PredefinedType": uel.get_predefined_type(e),
            "Tag": getattr(e, "Tag", None),
            "OperationType": getattr(e, "OperationType", None),
            **{k: _metra(getattr(e, k, None), klimaka) for k in ("OverallWidth", "OverallHeight")},
            "LongName": getattr(e, "LongName", None),
            "IfcLayer": onomata[0] if kryfo and onomata else None,
            "Type": typos.Name if typos is not None else None,
            "Material": yliko,
            "Storey": str(st.Name) if st is not None else None,
            "HostGlobalId": patera,
            "Height": round(z1 - z0, 6),
            "SillHeight": None if podia is None else round(podia, 6) + 0.0,
            "Thickness": None if pax is None else round(pax, 6),
            "ThicknessSource": None if pax is None else pigi,
        }
        mo.stoixeia.append(
            Stoixeio(
                gid=e.GlobalId,
                klasi=e.is_a(),
                onoma=e.Name,
                layer=layer,
                layer_pigi=layer_pigi,
                orofos=idio["Storey"],
                podia=podia,
                idio=idio,
                psets={k: v for k, v in psets.items() if any(fnmatchcase(k, m) for m in psets_dxf)},
                emfanisi=None if kryfo else emfanisi(e, meri[e.id()], egkekrimena or {}),
                prismata=prs,
                plegma=plegma,
            )
        )
    ev["διπλός GlobalId"] += [f"{g} × {n}" for g, n in gids.items() if n > 1]
    return mo
