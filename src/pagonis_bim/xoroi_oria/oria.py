"""Όρια χώρων 1ου επιπέδου (IFC4 `IfcRelSpaceBoundary1stLevel`, όπως Revit / «Generate space boundaries» του Bonsai).

Για κάθε IfcSpace μία σχέση για κάθε στοιχείο που τον οριοθετεί:

| Στοιχείο | Κριτήριο (γεωμετρία σε συντεταγμένες κόσμου, ανοχή `anoxi`) |
|---|---|
| IfcWall, IfcDoor, IfcWindow | επικάλυψη υψών, κοινό μήκος ίχνους-περιγράμματος ≥ 0,10 m, όχι μέσα στον χώρο |
| IfcSlab | δάπεδο: άνω όψη στην κάτω στάθμη του χώρου· οροφή: κάτω όψη στην άνω στάθμη (και επικάλυψη ίχνους) |

`PhysicalOrVirtualBoundary`: PHYSICAL για στοιχείο. VIRTUAL μόνο όπου δύο χώροι της ίδιας στάθμης συνορεύουν χωρίς τοίχο
(ανοιχτό μήκος ≥ 0,30 m)· μία σχέση ανά χώρο, χωρίς `RelatedBuildingElement`. `InternalOrExternalBoundary` από το
`IsExternal` του στοιχείου· όπου δεν υπάρχει → NOTDEFINED και εύρημα `XOR-ORIO-ADIORISTO`.
Τα όρια 2ου επιπέδου δεν δημιουργούνται. Η γεωμετρία δεν αλλάζει· υπάρχοντα όρια δεν πειράζονται.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import numpy as np
from shapely.geometry import MultiPoint, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from ..domatia.grafi import guid

KLASEIS_KATAKORYFA = ("IfcWall", "IfcDoor", "IfcWindow")
KLASEIS = (*KLASEIS_KATAKORYFA, "IfcSlab")
ANOXI_M = 0.10
ELAXISTO_KOINO_M = 0.10
ELAXISTO_ANOIKTO_M = 0.30
NZ_ORIZONTIA = 0.99
MIKRO = 1e-7


@dataclass
class Apotelesma:
    ifc_sha256: str
    oria: list[dict[str, str]] = field(default_factory=list)
    eurimata: list[str] = field(default_factory=list)

    def anafora(self) -> dict[str, Any]:
        return {"ifc_sha256": self.ifc_sha256, "oria": self.oria, "eurimata": self.eurimata}


@dataclass
class _Sxima:
    ifxos: Any
    ixnos: BaseGeometry
    zmin: float
    zmax: float


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for kommati in iter(lambda: fh.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _ixnos(verts: Any, faces: Any, *, kato: bool) -> BaseGeometry | None:
    """Ίχνος (ένωση οριζόντιων τριγώνων· `kato`: μόνο κάτω όψη). Αλλιώς κυρτό περίβλημα των κορυφών."""
    k = np.asarray(verts, dtype=float).reshape(-1, 3)
    t = np.asarray(faces, dtype=int).reshape(-1, 3)
    a, b, c = k[t[:, 0]], k[t[:, 1]], k[t[:, 2]]
    n = np.cross(b - a, c - a)
    emv = np.linalg.norm(n, axis=1)
    nz = n[:, 2] / np.where(emv > 0, emv, 1.0)
    ok = (nz < -NZ_ORIZONTIA) if kato else (np.abs(nz) > NZ_ORIZONTIA)
    tr = [Polygon(np.stack([p, q, r])[:, :2]) for p, q, r, o in zip(a, b, c, ok, strict=True) if o]
    tr = [p for p in tr if p.area > 0]
    if tr:
        g: BaseGeometry = unary_union([p.buffer(MIKRO, join_style=2) for p in tr]).buffer(-MIKRO, join_style=2)
        return g if not g.is_empty else None
    if kato:
        return None
    h: BaseGeometry = MultiPoint(k[:, :2]).convex_hull
    return h if h.area > 0 else None


def _sxhmata(f: Any, stoixeia: list[Any], *, kato: bool) -> dict[int, _Sxima]:
    ap: dict[int, _Sxima] = {}
    if not stoixeia:
        return ap
    r = ifcopenshell.geom.settings()  # type: ignore[no-untyped-call]
    r.set("use-world-coords", True)
    it = ifcopenshell.geom.iterator(r, f, 4, include=stoixeia)
    if not it.initialize():
        return ap
    ids = {s.id(): s for s in stoixeia}
    while True:
        forma = it.get()  # type: ignore[no-untyped-call]
        g = forma.geometry
        ix = _ixnos(g.verts, g.faces, kato=kato)
        z = np.asarray(g.verts, dtype=float).reshape(-1, 3)[:, 2]
        if ix is not None and len(z):
            ap[forma.id] = _Sxima(ids[forma.id], ix, float(z.min()), float(z.max()))
        if not it.next():
            break
    return ap


def _einai_ektos(el: Any) -> bool | None:
    for pset in uel.get_psets(el).values():
        v = pset.get("IsExternal")
        if isinstance(v, bool):
            return v
    return None


def _katakoryfo(x: _Sxima, sp: _Sxima, anoxi: float) -> bool:
    if min(x.zmax, sp.zmax) - max(x.zmin, sp.zmin) < anoxi:
        return False
    if x.ixnos.distance(sp.ixnos) > anoxi:
        return False
    if x.ixnos.intersection(sp.ixnos).area > 0.25 * x.ixnos.area:
        return False  # βρίσκεται μέσα στον χώρο (π.χ. υποστύλωμα)
    return float(sp.ixnos.boundary.intersection(x.ixnos.buffer(anoxi)).length) >= ELAXISTO_KOINO_M


def _orofos_i_dapedo(x: _Sxima, sp: _Sxima, anoxi: float) -> bool:
    if x.ixnos.intersection(sp.ixnos).area < 0.01:
        return False
    return abs(x.zmax - sp.zmin) <= anoxi or abs(x.zmin - sp.zmax) <= anoxi


def grapse(ifc: Path, ifc_exodos: Path, anafora: Path | None = None, anoxi: float = ANOXI_M) -> Apotelesma:
    """Νέο IFC με `IfcRelSpaceBoundary1stLevel`. Ποτέ πάνω στην είσοδο ή σε υπάρχον αρχείο."""
    ifc, ifc_exodos = Path(ifc), Path(ifc_exodos)
    if not ifc.is_file():
        raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
    for p in (ifc_exodos, anafora):
        if p is not None and (p.exists() or p.resolve() == ifc.resolve()):
            raise ValueError(f"δεν γράφεται πάνω σε υπάρχον αρχείο: {p}")
    f = ifcopenshell.open(str(ifc))
    if f.schema == "IFC2X3":
        raise ValueError("το σχήμα IFC2X3 δεν έχει IfcRelSpaceBoundary1stLevel")
    if anoxi <= 0:
        raise ValueError("η ανοχή πρέπει να είναι θετική (μέτρα)")
    ap = Apotelesma(ifc_sha256=_sha256(ifc))
    ap.oria, ap.eurimata = dimiourgise_oria(f, anoxi)
    f.write(str(ifc_exodos))
    if anafora is not None:
        anafora.write_text(json.dumps(ap.anafora(), ensure_ascii=False, indent=2), encoding="utf-8")
    return ap


def dimiourgise_oria(f: Any, anoxi: float = ANOXI_M) -> tuple[list[dict[str, str]], list[str]]:
    """Γράφει στο ανοιχτό `f` τα όρια 1ου επιπέδου όλων των χώρων· (εγγραφές, ευρήματα). Κοινό με τη μετακίνηση."""
    if f.by_type("IfcRelSpaceBoundary"):
        # τα GlobalId είναι σταθερά (ίδια είσοδος → ίδιο GUID): δεύτερο τρέξιμο θα έδινε διπλά GlobalId (#366)
        raise ValueError("το IFC έχει ήδη όρια χώρων (IfcRelSpaceBoundary)· τρέξε την εντολή στο αρχικό IFC")
    oria: list[dict[str, str]] = []
    eurimata: list[str] = []
    xoroi: list[Any] = sorted(f.by_type("IfcSpace"), key=lambda s: str(s.GlobalId))
    sx = _sxhmata(f, xoroi, kato=True)
    stoixeia = [e for k in KLASEIS for e in f.by_type(k) if getattr(e, "Representation", None) is not None]
    st = _sxhmata(f, sorted(stoixeia, key=lambda e: str(e.GlobalId)), kato=False)
    ordered = sorted(st.values(), key=lambda s: str(s.ifxos.GlobalId))
    toixoi = [s.ixnos for s in ordered if s.ifxos.is_a("IfcWall")]
    for sp in (sx[s.id()] for s in xoroi if s.id() in sx):
        for x in ordered:
            katakoryfo = x.ifxos.is_a() in KLASEIS_KATAKORYFA
            if not (_katakoryfo(x, sp, anoxi) if katakoryfo else _orofos_i_dapedo(x, sp, anoxi)):
                continue
            ektos = _einai_ektos(x.ifxos)
            ep = "NOTDEFINED" if ektos is None else ("EXTERNAL" if ektos else "INTERNAL")
            if ektos is None:
                eurimata.append(f"XOR-ORIO-ADIORISTO: {x.ifxos.GlobalId} χωρίς IsExternal (χώρος {sp.ifxos.GlobalId})")
            _rel(f, sp.ifxos, x.ifxos, "PHYSICAL", ep)
            oria.append(_eggrafi(sp.ifxos, x.ifxos, "PHYSICAL", ep))
    oria.extend(_eikonika(f, xoroi, sx, toixoi, anoxi))
    for s in xoroi:
        if s.id() not in sx:
            eurimata.append(f"XOR-ORIO-ΧΩΡΙΣ-ΓΕΩΜΕΤΡΙΑ: IfcSpace {s.GlobalId} χωρίς κάτω όψη· χωρίς όριο")
    return oria, eurimata


def _eggrafi(sp: Any, el: Any | None, fysiko: str, ep: str) -> dict[str, str]:
    return {
        "xoros": str(sp.GlobalId),
        "stoixeio": "" if el is None else str(el.GlobalId),
        "klasi": "" if el is None else str(el.is_a()),
        "physical_or_virtual": fysiko,
        "internal_or_external": ep,
    }


def _rel(f: Any, sp: Any, el: Any | None, fysiko: str, ep: str, kleidi: str = "") -> None:
    f.create_entity(
        "IfcRelSpaceBoundary1stLevel",
        GlobalId=guid(sp.GlobalId, "" if el is None else el.GlobalId, kleidi, "rsb1"),
        RelatingSpace=sp,
        RelatedBuildingElement=el,
        PhysicalOrVirtualBoundary=fysiko,
        InternalOrExternalBoundary=ep,
    )


def _eikonika(
    f: Any, xoroi: list[Any], sx: dict[int, _Sxima], toixoi: list[BaseGeometry], anoxi: float
) -> list[dict[str, str]]:
    """VIRTUAL: κοινό όριο δύο χώρων της ίδιας στάθμης που δεν καλύπτεται από τοίχο."""
    ap: list[dict[str, str]] = []
    xt = unary_union(toixoi).buffer(anoxi) if toixoi else None
    zoi = [sx[s.id()] for s in xoroi if s.id() in sx]
    for i, a in enumerate(zoi):
        for b in zoi[i + 1 :]:
            if min(a.zmax, b.zmax) - max(a.zmin, b.zmin) < anoxi or a.ixnos.distance(b.ixnos) > anoxi:
                continue
            koino = a.ixnos.boundary.intersection(b.ixnos.buffer(anoxi))
            anoikto = koino if xt is None else koino.difference(xt)
            if float(anoikto.length) < ELAXISTO_ANOIKTO_M:
                continue
            ve = _eikoniko_stoixeio(f, a.ifxos, b.ifxos)
            for p, q in ((a, b), (b, a)):
                _rel(f, p.ifxos, ve, "VIRTUAL", "INTERNAL", str(q.ifxos.GlobalId))
                ap.append(_eggrafi(p.ifxos, ve, "VIRTUAL", "INTERNAL") | {"geitonikos_xoros": str(q.ifxos.GlobalId)})
    return ap


def _eikoniko_stoixeio(f: Any, a: Any, b: Any) -> Any:
    """Ένα IfcVirtualElement ανά ζεύγος χώρων (IFC4: υποχρεωτικό στο RelatedBuildingElement των VIRTUAL ορίων),
    σταθερό GlobalId από τα δύο GlobalId ταξινομημένα, περιεχόμενο στον όροφο του χώρου."""
    g1, g2 = sorted((str(a.GlobalId), str(b.GlobalId)))
    ve = f.create_entity("IfcVirtualElement", GlobalId=guid(g1, g2, "virtual"), Name="Εικονικό όριο χώρων")
    orofos = uel.get_aggregate(a) or uel.get_aggregate(b) or uel.get_container(a) or uel.get_container(b)
    if orofos is not None:
        f.create_entity(
            "IfcRelContainedInSpatialStructure",
            GlobalId=guid(g1, g2, "virtual/rel"),
            RelatedElements=[ve],
            RelatingStructure=orofos,
        )
    return ve
