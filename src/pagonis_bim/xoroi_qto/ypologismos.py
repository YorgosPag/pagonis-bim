"""Υπολογισμός και γραφή του `Qto_SpaceBaseQuantities` (ΧΩΡ-01 φάση 1, #241).

Μέγεθος | Πηγή (γεωμετρία του IfcSpace, συντεταγμένες κόσμου)
--- | ---
NetFloorArea | ένωση των τριγώνων της κάτω όψης· ορισμός ΕΜΒ-01 `katharo_xorou_din277`
GrossFloorArea | ίσο με το NetFloorArea (το στερεό του χώρου είναι ήδη το καθαρό)
NetPerimeter | μήκος του ορίου της κάτω όψης (εξωτερικό και τυχόν οπές)
Height | μέγιστο − ελάχιστο z του στερεού
NetVolume | όγκος του κλειστού πλέγματος· αν δεν είναι κλειστό, NetFloorArea × Height
GrossVolume | ίσο με το NetVolume (ίδιος λόγος με το GrossFloorArea)

Χώρος που έχει ήδη `Qto_SpaceBaseQuantities` δεν αλλάζει (αναφέρεται ως `ΗΔΗ`)· χώρος χωρίς γεωμετρία ή χωρίς κάτω όψη
αναφέρεται ως `XOR-QTO-ΧΩΡΙΣ-ΓΕΩΜΕΤΡΙΑ`. Οι τιμές γράφονται στις μονάδες του αρχείου.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

QTO = "Qto_SpaceBaseQuantities"
ANOCHI_KATO_OPSI = 0.99  # |nz| από την οποία μια όψη θεωρείται οριζόντια (ίδια με το ΕΜΒ-01)
ELAXISTO_EMVADO_M2 = 1e-9


def guid(*kleidia: object) -> str:
    """GlobalId από σταθερά κλειδιά (ίδια είσοδος → ίδιο αρχείο)."""
    return str(ifcopenshell.guid.compress(hashlib.md5("|".join(map(str, kleidia)).encode("utf-8")).hexdigest()))


@dataclass
class Apotelesma:
    ifc_sha256: str
    xoroi: list[dict[str, Any]] = field(default_factory=list)

    def anafora(self) -> dict[str, Any]:
        return {"ifc_sha256": self.ifc_sha256, "xoroi": self.xoroi}


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for kommati in iter(lambda: fh.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _poso(k: float) -> float:
    return round(float(k), 6) + 0.0


def metra(verts: Any, faces: Any) -> dict[str, float] | None:
    """Μεγέθη σε m / m² / m³ από πλέγμα τριγώνων (κόσμος, μέτρα). None αν δεν υπάρχει κάτω όψη."""
    k = np.asarray(verts, dtype=float).reshape(-1, 3)
    t = np.asarray(faces, dtype=int).reshape(-1, 3)
    if not len(t):
        return None
    a, b, c = k[t[:, 0]], k[t[:, 1]], k[t[:, 2]]
    n = np.cross(b - a, c - a)
    emv = np.linalg.norm(n, axis=1)
    kato = (n[:, 2] / np.where(emv > 0, emv, 1.0)) < -ANOCHI_KATO_OPSI
    tr_kato = [
        Polygon(np.stack([x, y, z])[:, :2]) for x, y, z, kt, e in zip(a, b, c, kato, emv, strict=True) if kt and e > 0
    ]
    tr_kato = [p for p in tr_kato if p.area > 0]
    if not tr_kato:
        return None
    # ένωση με μικρή διόγκωση ώστε οι κοινές πλευρές των τριγώνων να κλείνουν (και αφαίρεση ύστερα)
    d = 1e-7
    union = unary_union([p.buffer(d, join_style=2) for p in tr_kato]).buffer(-d, join_style=2)
    emvado = float(union.area)
    if emvado < ELAXISTO_EMVADO_M2:
        return None
    perimetros = float(union.boundary.length)
    ypsos = float(k[:, 2].max() - k[:, 2].min())
    # όγκος κλειστού πλέγματος (θεώρημα απόκλισης)· κλειστό ⇒ κάθε ακμή εμφανίζεται δύο φορές
    akmes: dict[tuple[int, int], int] = {}
    for tri in t:
        for i in range(3):
            u, w = int(tri[i]), int(tri[(i + 1) % 3])
            ak = (u, w) if u < w else (w, u)
            akmes[ak] = akmes.get(ak, 0) + 1
    kleisto = all(v == 2 for v in akmes.values())
    ogkos = abs(float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)) if kleisto else emvado * ypsos
    return {
        "emvado": emvado,
        "perimetros": perimetros,
        "ypsos": ypsos,
        "ogkos": ogkos,
        "kleisto": float(kleisto),
    }


def _geometries(f: Any, xoroi: list[Any]) -> dict[int, Any]:
    ap: dict[int, Any] = {}
    if not xoroi:
        return ap
    r = ifcopenshell.geom.settings()  # type: ignore[no-untyped-call]
    r.set("use-world-coords", True)
    it = ifcopenshell.geom.iterator(r, f, 4, include=xoroi)
    if it.initialize():
        while True:
            forma = it.get()  # type: ignore[no-untyped-call]
            ap[forma.id] = forma.geometry
            if not it.next():
                break
    return ap


def _yparxei_qto(sp: Any) -> bool:
    return QTO in uel.get_psets(sp, qtos_only=True)


def ypologise(f: Any, xoroi: list[Any] | None = None) -> dict[int, dict[str, float]]:
    """Υπολογισμός σε μονάδες αρχείου: `{id χώρου: μεγέθη}` μόνο για όσους υπολογίστηκαν. Χωρίς `xoroi`: όσοι έχουν
    γεωμετρία και δεν έχουν ήδη Qto· με `xoroi`: αυτοί, ακόμη κι αν έχουν (επαναϋπολογισμός, π.χ. μετακίνηση)."""
    kl = float(uun.calculate_unit_scale(f))  # μονάδα αρχείου → m
    kl2 = float(uun.calculate_unit_scale(f, "AREAUNIT"))
    kl3 = float(uun.calculate_unit_scale(f, "VOLUMEUNIT"))
    if xoroi is None:
        xoroi = [s for s in f.by_type("IfcSpace") if getattr(s, "Representation", None) is not None]
        xoroi = [s for s in xoroi if not _yparxei_qto(s)]
    geo = _geometries(f, xoroi)
    out: dict[int, dict[str, float]] = {}
    for sp in xoroi:
        g = geo.get(sp.id())
        m = metra(g.verts, g.faces) if g is not None else None
        if m is None:
            continue
        out[sp.id()] = {
            "NetFloorArea": m["emvado"] / kl2,
            "GrossFloorArea": m["emvado"] / kl2,
            "NetPerimeter": m["perimetros"] / kl,
            "Height": m["ypsos"] / kl,
            "NetVolume": m["ogkos"] / kl3,
            "GrossVolume": m["ogkos"] / kl3,
        }
    return out


_TYPOI = {
    "NetFloorArea": ("IfcQuantityArea", "AreaValue"),
    "GrossFloorArea": ("IfcQuantityArea", "AreaValue"),
    "NetPerimeter": ("IfcQuantityLength", "LengthValue"),
    "Height": ("IfcQuantityLength", "LengthValue"),
    "NetVolume": ("IfcQuantityVolume", "VolumeValue"),
    "GrossVolume": ("IfcQuantityVolume", "VolumeValue"),
}


def _grapse_qto(f: Any, sp: Any, tm: dict[str, float]) -> None:
    q = [f.create_entity(tipos, **{"Name": onoma, pedio: _poso(tm[onoma])}) for onoma, (tipos, pedio) in _TYPOI.items()]
    eq = f.create_entity("IfcElementQuantity", GlobalId=guid(sp.GlobalId, QTO), Name=QTO, Quantities=q)
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=guid(sp.GlobalId, QTO, "rel"),
        RelatedObjects=[sp],
        RelatingPropertyDefinition=eq,
    )


def enimerose_qto(f: Any, sp: Any, tm: dict[str, float]) -> None:
    """Νέες τιμές στο `Qto_SpaceBaseQuantities` του χώρου (μόνο τα μεγέθη του ΧΩΡ-01)· αν δεν υπάρχει, το γράφει."""
    for r in getattr(sp, "IsDefinedBy", None) or ():
        eq = getattr(r, "RelatingPropertyDefinition", None)
        if eq is None or not eq.is_a("IfcElementQuantity") or eq.Name != QTO:
            continue
        for q in eq.Quantities:
            if q.Name in _TYPOI and q.is_a() == _TYPOI[q.Name][0]:
                setattr(q, _TYPOI[q.Name][1], _poso(tm[q.Name]))
        return
    _grapse_qto(f, sp, tm)


def grapse(ifc: Path, ifc_exodos: Path, anafora: Path | None = None) -> Apotelesma:
    """Νέο IFC με το Qto στους χώρους που δεν το έχουν. Ποτέ πάνω στην είσοδο ή σε υπάρχον αρχείο."""
    ifc, ifc_exodos = Path(ifc), Path(ifc_exodos)
    if not ifc.is_file():
        raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
    for p in (ifc_exodos, anafora):
        if p is not None and (p.exists() or p.resolve() == ifc.resolve()):
            raise ValueError(f"δεν γράφεται πάνω σε υπάρχον αρχείο: {p}")
    f = ifcopenshell.open(str(ifc))
    tm = ypologise(f)
    ap = Apotelesma(ifc_sha256=_sha256(ifc))
    sp: Any
    for sp in sorted(f.by_type("IfcSpace"), key=lambda s: str(s.GlobalId)):
        if _yparxei_qto(sp):
            ap.xoroi.append({"globalid": sp.GlobalId, "onoma": sp.Name, "katastasi": "ΗΔΗ"})
        elif sp.id() in tm:
            _grapse_qto(f, sp, tm[sp.id()])
            ap.xoroi.append({"globalid": sp.GlobalId, "onoma": sp.Name, "katastasi": "ΓΡΑΦΗΚΕ", **tm[sp.id()]})
        else:
            ap.xoroi.append({"globalid": sp.GlobalId, "onoma": sp.Name, "katastasi": "XOR-QTO-ΧΩΡΙΣ-ΓΕΩΜΕΤΡΙΑ"})
    f.write(str(ifc_exodos))
    if anafora is not None:
        anafora.write_text(json.dumps(ap.anafora(), ensure_ascii=False, indent=2), encoding="utf-8")
    return ap
