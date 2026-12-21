"""ΕΠΙΠ-01 φάση 1: έπιπλα και προτεινόμενα φρεάτια της προμελέτης (DXF) → ΝΕΟ IFC με ένδειξη πρότασης.

* Κάθε INSERT του DXF με γραμμή στον πίνακα (``pinakas.py``) → ``IfcFurniture`` / ``IfcSanitaryTerminal``: θέση και
  στροφή από το INSERT, κάτοψη από τα όρια του block (κλίμακα του INSERT), σχηματικό ύψος από τον πίνακα. Μπαίνει
  στο ``IfcSpace`` του ορόφου που περιέχει το σημείο εισαγωγής (``IfcRelContainedInSpatialStructure``· ο όροφος
  προκύπτει από τη σύνθεση του χώρου)· χωρίς χώρο → στον όροφο και στην αναφορά (``xoris_xoro``).
* Κλειστή πολυγραμμή ή block σε layer / όνομα φρεατίου → ένα ``IfcSpace`` (USERDEFINED, ObjectType «Φρεάτιο») ανά
  όροφο, από τον όροφο της κάτοψης ως τον τελευταίο, και ``IfcOpeningElement`` (``IfcRelVoidsElement``) σε κάθε
  ``IfcSlab`` που διαπερνά (επικάλυψη κάτοψης με τα όρια της πλάκας, πλάκα πάνω από τη στάθμη της κάτοψης).
* Σε κάθε νέο στοιχείο: ``PGN_Meleti.Katastasi`` = ``PROTASI`` και ``PGN_Meleti.Pigi`` = όνομα DXF + md5.
* Block χωρίς γραμμή στον πίνακα → ``agnosta`` στην αναφορά (πλήθος ανά όνομα), ποτέ σιωπηλά.

Το IFC εισόδου μόνο διαβάζεται· GlobalId ντετερμινιστικά (uuid5 από είδος, όνομα, θέση στο εκατοστό, όροφο).
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from importlib import resources
from itertools import pairwise
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.placement
import ifcopenshell.util.unit as uun
from ezdxf import bbox
from ezdxf.entities.insert import Insert
from ezdxf.entities.lwpolyline import LWPolyline
from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError
from ezdxf.math import Vec3
from jsonschema import Draft202012Validator
from shapely import Point, Polygon, unary_union

from .pinakas import einai_freatio, vres

PROSARMOGEAS = "pagonis_bim.epipla 1.0"
EKDOSI_SXHMATOS = 1
SXHMA = "epipla.schema.json"
PSET = "PGN_Meleti"
PROTASI = "PROTASI"
MONADES = {"mm": 0.001, "cm": 0.01, "m": 1.0}
_INSUNITS = {4: 0.001, 5: 0.01, 6: 1.0}
_NS = uuid.UUID("5d1f0c7a-2b8e-4c39-a6f1-0e7a3b9c0075")  # ΕΠΙΠ-01: χώρος ονομάτων για τα GlobalId
_YPSOS_OROFOU = 3.0  # m, μόνο για τελευταίο όροφο χωρίς επόμενο και χωρίς προηγούμενο


@dataclass(frozen=True)
class Apotelesma:
    arxeio: Path
    anafora: dict[str, Any]

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def sxhma() -> dict[str, Any]:
    keimeno = resources.files("pagonis_bim.epipla").joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    d: dict[str, Any] = json.loads(keimeno)
    return d


def _guid(*kleidia: object) -> str:
    return str(ifcopenshell.guid.compress(uuid.uuid5(_NS, "/".join(map(str, kleidia))).hex))


def _monada(doc: Any, monada: str | None) -> float:
    if monada is not None:
        return MONADES[monada]
    kodikos = int(doc.header.get("$INSUNITS", 0))
    if kodikos not in _INSUNITS:
        raise ValueError(f"άγνωστη μονάδα του DXF ($INSUNITS={kodikos}): δώσε --monada-dxf mm|cm|m")
    return _INSUNITS[kodikos]


def _gonies(ins: Insert) -> tuple[tuple[float, float, float, float], list[tuple[float, float]]] | None:
    """Όρια του block σε συντεταγμένες του INSERT (κλίμακα, χωρίς στροφή) και οι 4 γωνίες στον κόσμο."""
    blk = ins.block()
    if blk is None:
        return None
    oria = bbox.extents(blk, fast=True)
    if not oria.has_data:
        return None
    vasi = blk.block.dxf.base_point if blk.block is not None else Vec3()
    sx, sy = float(ins.dxf.xscale), float(ins.dxf.yscale)
    xs = sorted(((oria.extmin.x - vasi.x) * sx, (oria.extmax.x - vasi.x) * sx))
    ys = sorted(((oria.extmin.y - vasi.y) * sy, (oria.extmax.y - vasi.y) * sy))
    m = ins.matrix44()
    kosmos = [
        (float(p.x), float(p.y))
        for p in m.transform_vertices(
            Vec3(x, y, 0) for x, y in ((xs[0], ys[0]), (xs[1], ys[0]), (xs[1], ys[1]), (xs[0], ys[1]))
        )
    ]
    return (xs[0], ys[0], xs[1], ys[1]), kosmos


def _sxhma_ifc(f: Any) -> tuple[Any, Any]:
    ctx = next(
        (c for c in f.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier == "Body"),
        None,
    ) or next(c for c in f.by_type("IfcGeometricRepresentationContext") if c.ContextType == "Model")
    return ctx, f.createIfcDirection((0.0, 0.0, 1.0))


def _stereo(f: Any, ctx: Any, kato: Any, simeia: list[tuple[float, float]], z0: float, ypsos: float) -> Any:
    pts = [f.createIfcCartesianPoint((float(x), float(y))) for x, y in [*simeia, simeia[0]]]
    profil = f.createIfcArbitraryClosedProfileDef("AREA", None, f.createIfcPolyline(pts))
    thesi = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, float(z0))))
    solid = f.createIfcExtrudedAreaSolid(profil, thesi, kato, float(ypsos))
    return f.createIfcProductDefinitionShape(
        None, None, [f.createIfcShapeRepresentation(ctx, "Body", "SweptSolid", [solid])]
    )


def _topothetisi(f: Any, x: float, y: float, z: float, gonia: float = 0.0) -> Any:
    a = math.radians(gonia)
    axonas = f.createIfcAxis2Placement3D(
        f.createIfcCartesianPoint((float(x), float(y), float(z))),
        f.createIfcDirection((0.0, 0.0, 1.0)),
        f.createIfcDirection((round(math.cos(a), 12), round(math.sin(a), 12), 0.0)),
    )
    return f.createIfcLocalPlacement(None, axonas)


def _pset(f: Any, el: Any, pigi: str, block: str) -> None:
    ps = ifcopenshell.api.pset.add_pset(f, product=el, name=PSET)
    ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"Katastasi": PROTASI, "Pigi": pigi, "Block": block})


def _kato(stoixeio: Any) -> Any:
    """Κάτοψη (ένωση των προβολών των τριγώνων) σε μέτρα· None χωρίς γεωμετρία."""
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    try:
        sh: Any = ifcopenshell.geom.create_shape(s, stoixeio)
    except RuntimeError:
        return None
    v = sh.geometry.verts
    tri = sh.geometry.faces
    polys = []
    for i in range(0, len(tri), 3):
        p = Polygon([(v[3 * k], v[3 * k + 1]) for k in tri[i : i + 3]])
        if p.area > 1e-9:
            polys.append(p)
    return unary_union(polys) if polys else None


def _oria_z(stoixeio: Any) -> tuple[Polygon, float, float] | None:
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    try:
        sh: Any = ifcopenshell.geom.create_shape(s, stoixeio)
        v = sh.geometry.verts
    except RuntimeError:
        return None
    xs, ys, zs = v[0::3], v[1::3], v[2::3]
    return Polygon([(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]), min(zs), max(zs)


def _orofoi(f: Any, kl_m: float) -> list[tuple[Any, float]]:
    def z(o: Any) -> float:
        return (
            float(ifcopenshell.util.placement.get_local_placement(o.ObjectPlacement)[2][3]) * kl_m
            if o.ObjectPlacement
            else 0.0
        )

    return sorted(((o, z(o)) for o in f.by_type("IfcBuildingStorey")), key=lambda t: (t[1], str(t[0].GlobalId)))


def _ypsi(orofoi: list[tuple[Any, float]]) -> list[float]:
    zs = [z for _, z in orofoi]
    ypsi = [b - a for a, b in pairwise(zs)]
    return [*ypsi, ypsi[-1] if ypsi else _YPSOS_OROFOU]


def _epilogi_orofou(orofoi: list[tuple[Any, float]], onoma: str | None) -> int:
    if onoma is None:
        if len(orofoi) != 1:
            onomata = ", ".join(str(o.Name) for o, _ in orofoi) or "κανένας"
            raise ValueError(f"δώσε --orofos (όροφοι στο IFC: {onomata})")
        return 0
    for i, (o, _) in enumerate(orofoi):
        if onoma in (o.Name, o.GlobalId):
            return i
    raise ValueError(f"δεν υπάρχει όροφος «{onoma}» στο IFC")


def epipla(
    dxf: Path, eisodos: Path, fakelos: Path, *, orofos: str | None = None, monada_dxf: str | None = None
) -> Apotelesma:
    """Διαβάζει DXF και IFC (μόνο ανάγνωση) και γράφει ΝΕΟ IFC στον φάκελο εξόδου."""
    dxf, eisodos, fakelos = Path(dxf), Path(eisodos), Path(fakelos)
    for p in (dxf, eisodos):
        if not p.is_file():
            raise FileNotFoundError(f"δεν υπάρχει το αρχείο: {p}")
    if any(meros.lower() == "public" for meros in fakelos.resolve().parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «public»: {fakelos}")
    exodos = fakelos / f"{eisodos.stem}_epipla.ifc"
    if exodos.resolve() == eisodos.resolve():
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    try:
        doc = readfile(str(dxf))
    except (OSError, DXFError) as e:
        raise ValueError(f"το DXF δεν διαβάζεται: {dxf} ({e})") from e
    md5 = hashlib.md5(dxf.read_bytes(), usedforsecurity=False).hexdigest()
    pigi = f"{dxf.name} md5:{md5}"
    k_dxf = _monada(doc, monada_dxf)

    f = ifcopenshell.open(str(eisodos))
    n0 = max((e.id() for e in f), default=0)
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    orofoi = _orofoi(f, kl_m)
    i0 = _epilogi_orofou(orofoi, orofos)
    ypsi = _ypsi(orofoi)
    st, z_st = orofoi[i0]
    ctx, kato = _sxhma_ifc(f)
    xoroi: list[tuple[Any, Any]] = []
    xoroi_ifc: list[Any] = sorted(f.by_type("IfcSpace"), key=lambda e: str(e.GlobalId))
    for sp in xoroi_ifc:
        if sp.Decomposes and sp.Decomposes[0].RelatingObject == st and (k := _kato(sp)) is not None:
            xoroi.append((sp, k))

    msp = doc.modelspace()
    eisagoges = sorted(
        (e for e in msp.query("INSERT") if isinstance(e, Insert)),
        key=lambda e: (e.dxf.name, round(e.dxf.insert.x, 6), round(e.dxf.insert.y, 6), e.dxf.handle),
    )
    agnosta: Counter[str] = Counter()
    epipla_: list[dict[str, Any]] = []
    ana_xoro: dict[str, Counter[str]] = defaultdict(Counter)
    freatia_kato: list[tuple[str, list[tuple[float, float]]]] = []
    xrisi: Counter[str] = Counter()
    for ins in eisagoges:
        onoma = str(ins.dxf.name)
        gonies = _gonies(ins)
        if einai_freatio(onoma) or einai_freatio(str(ins.dxf.layer)):
            if gonies is not None:
                freatia_kato.append((onoma, [(x * k_dxf, y * k_dxf) for x, y in gonies[1]]))
            continue
        grammi = vres(onoma)
        if grammi is None or gonies is None:
            agnosta[onoma] += 1
            continue
        x, y = float(ins.dxf.insert.x) * k_dxf, float(ins.dxf.insert.y) * k_dxf
        gonia = float(ins.dxf.rotation) % 360.0
        xoros = next((sp for sp, k in xoroi if k.buffer(1e-6).contains(Point(x, y))), None)
        kleidi = (grammi.klasi, onoma, round(x, 2), round(y, 2), st.GlobalId)
        xrisi[str(kleidi)] += 1
        el = ifcopenshell.api.root.create_entity(f, ifc_class=grammi.klasi, name=onoma, predefined_type=grammi.typos)
        el.GlobalId = _guid(*kleidi, xrisi[str(kleidi)])
        if grammi.object_type:
            el.ObjectType = grammi.object_type
        x0, y0, x1, y1 = (v * k_dxf / kl_m for v in gonies[0])
        el.ObjectPlacement = _topothetisi(f, x / kl_m, y / kl_m, z_st / kl_m, gonia)
        el.Representation = _stereo(f, ctx, kato, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 0.0, grammi.ypsos_m / kl_m)
        ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=xoros or st)
        _pset(f, el, pigi, onoma)
        onoma_xorou = str(xoros.Name or xoros.GlobalId) if xoros is not None else None
        ana_xoro[onoma_xorou or "—"][grammi.klasi] += 1
        epipla_.append(
            {
                "global_id": el.GlobalId,
                "block": onoma,
                "grammi": grammi.kodikos,
                "klasi": grammi.klasi,
                "typos": grammi.typos,
                "xoros": onoma_xorou,
                "x_m": round(x, 4) + 0.0,
                "y_m": round(y, 4) + 0.0,
                "gonia": round(gonia, 4) + 0.0,
            }
        )

    for pl in msp.query("LWPOLYLINE"):
        if isinstance(pl, LWPolyline) and pl.closed and einai_freatio(str(pl.dxf.layer)):
            simeia = [(float(p[0]) * k_dxf, float(p[1]) * k_dxf) for p in pl.get_points("xy")]
            freatia_kato.append((str(pl.dxf.layer), simeia))
    freatia = [
        _freatio(f, ctx, kato, onoma, simeia, orofoi[i0:], ypsi[i0:], kl_m, pigi)
        for onoma, simeia in sorted(freatia_kato)
    ]

    _statheres_sxeseis(f, n0, md5)
    fakelos.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    anafora: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "dxf": {"arxeio": dxf.name, "md5": md5, "monada_m": k_dxf},
        "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
        "orofos": str(st.Name or st.GlobalId),
        "epipla": sorted(epipla_, key=lambda e: e["global_id"]),
        "xoris_xoro": sorted(e["global_id"] for e in epipla_ if e["xoros"] is None),
        "ana_xoro": {k: dict(sorted(v.items())) for k, v in sorted(ana_xoro.items())},
        "agnosta": [{"block": k, "plithos": n} for k, n in sorted(agnosta.items())],
        "freatia": freatia,
        "exodos": {"arxeio": exodos.name, "sha256": _sha(exodos)},
    }
    lathi = sorted(str(e.message) for e in Draft202012Validator(sxhma()).iter_errors(anafora))
    if lathi:
        raise ValueError("η αναφορά δεν περνά το σχήμα: " + "; ".join(lathi))
    return Apotelesma(arxeio=exodos, anafora=anafora)


def _statheres_sxeseis(f: Any, n0: float, md5: str) -> None:
    """Οι σχέσεις και τα pset που φτιάχνει το ifcopenshell.api παίρνουν τυχαίο GlobalId· εδώ γίνεται σταθερό
    (ίδια είσοδος → ίδιο αρχείο byte προς byte). Τα αντικείμενα (έπιπλα, χώροι, ανοίγματα) έχουν ήδη δικό τους."""
    nea = sorted(
        (e for e in f.by_type("IfcRoot") if e.id() > n0 and not e.is_a("IfcObjectDefinition")), key=lambda e: e.id()
    )
    for i, e in enumerate(nea):
        e.GlobalId = _guid("sxesi", md5, e.is_a(), i)
    # το api κρατά τα RelatedObjects / RelatedElements ως σύνολο: σταθερή σειρά όπου μπήκε κάτι νέο
    zeygi = (("IfcRelAggregates", "RelatedObjects"), ("IfcRelContainedInSpatialStructure", "RelatedElements"))
    for typos, pedio in zeygi:
        for rel in f.by_type(typos):
            meli = list(getattr(rel, pedio))
            if any(m.id() > n0 for m in meli):
                setattr(rel, pedio, sorted(meli, key=lambda m: m.id()))


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _freatio(
    f: Any,
    ctx: Any,
    kato: Any,
    onoma: str,
    simeia: list[tuple[float, float]],
    orofoi: list[tuple[Any, float]],
    ypsi: list[float],
    kl_m: float,
    pigi: str,
) -> dict[str, Any]:
    kat = Polygon(simeia)
    if not kat.exterior.is_ccw:
        simeia = simeia[::-1]
    cx, cy = round(kat.centroid.x, 2), round(kat.centroid.y, 2)
    topika = [(x / kl_m, y / kl_m) for x, y in simeia]
    xoroi = []
    for (o, z), h in zip(orofoi, ypsi, strict=True):
        sp = ifcopenshell.api.root.create_entity(
            f, ifc_class="IfcSpace", name=f"Φρεάτιο {onoma}", predefined_type="USERDEFINED"
        )
        sp.GlobalId = _guid("freatio", onoma, cx, cy, o.GlobalId)
        sp.ObjectType = "Φρεάτιο"
        sp.ObjectPlacement = _topothetisi(f, 0.0, 0.0, 0.0)
        sp.Representation = _stereo(f, ctx, kato, topika, z / kl_m, h / kl_m)
        ifcopenshell.api.aggregate.assign_object(f, products=[sp], relating_object=o)
        _pset(f, sp, pigi, onoma)
        xoroi.append(sp.GlobalId)
    z0, z1 = orofoi[0][1], orofoi[-1][1] + ypsi[-1]
    anoigmata = []
    for plaka in sorted(f.by_type("IfcSlab"), key=lambda e: str(e.GlobalId)):
        oria = _oria_z(plaka)
        kato_pl = _kato(plaka)
        if oria is None or kato_pl is None or kato_pl.intersection(kat).area < 1e-6:
            continue
        if oria[2] <= z0 + 0.01 or oria[1] >= z1 - 0.01:
            continue
        an = ifcopenshell.api.root.create_entity(
            f, ifc_class="IfcOpeningElement", name=f"Φρεάτιο {onoma}", predefined_type="OPENING"
        )
        an.GlobalId = _guid("anoigma", onoma, cx, cy, plaka.GlobalId)
        an.ObjectPlacement = _topothetisi(f, 0.0, 0.0, 0.0)
        an.Representation = _stereo(f, ctx, kato, topika, (oria[1] - 0.01) / kl_m, (oria[2] - oria[1] + 0.02) / kl_m)
        f.createIfcRelVoidsElement(_guid("voids", an.GlobalId), None, None, None, plaka, an)
        _pset(f, an, pigi, onoma)
        anoigmata.append(plaka.GlobalId)
    return {
        "onoma": onoma,
        "kentro_m": [cx + 0.0, cy + 0.0],
        "embado_m2": round(kat.area, 4) + 0.0,
        "xoroi": xoroi,
        "plakes": anoigmata,
    }
