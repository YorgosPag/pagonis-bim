"""Χώροι στη μετακίνηση (ΜΕΤ-01 απόφαση 2, #305): όρια και ποσότητες ξαναϋπολογίζονται αυτόματα (ΧΩΡ-01).

1. **Σχέδιο** (πριν από κάθε αλλαγή): για κάθε IfcSpace με σώμα `IfcExtrudedAreaSolid` (οριζόντιο προφίλ), κάθε ακμή
   του περιγράμματος που είναι παράλληλη με τοίχο που μετακινείται και βρίσκεται πάνω στο ίχνος του (μέσα στην
   ανοχή) μετατοπίζεται κατά την κάθετη συνιστώσα του διανύσματος. Οι νέες κορυφές βγαίνουν από την τομή των
   (μετατοπισμένων ή όχι) γειτονικών ακμών, άρα οι γειτονικοί τοίχοι που μάκρυναν / κόντυναν ακολουθούνται χωρίς
   ειδική περίπτωση.
2. **Εφαρμογή**: νέο προφίλ (`geometria.neo_profil`)· η τοποθέτηση του χώρου δεν αλλάζει.
3. **Ποσότητες**: `Qto_SpaceBaseQuantities` ξαναϋπολογίζεται (ΧΩΡ-01, `xoroi_qto.ypologismos`) για τους χώρους που
   άλλαξαν· εμβαδόν πριν → μετά στην αναφορά.
4. **Όρια 1ου επιπέδου**: αν υπάρχουν (ΧΩΡ-01, `xoroi_oria.oria`), σβήνονται και ξαναγράφονται για όλο το μοντέλο με τα
   ίδια ντετερμινιστικά GlobalId. Όρια 2ου επιπέδου ή με γεωμετρία σύνδεσης → εύρημα, δεν αλλάζουν.

Χώρος με άλλη γεωμετρία (π.χ. τρίγωνα) που ακουμπά τοίχο που μετακινείται → εύρημα `XOR-ΜΕΤ`, δεν αλλάζει.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import ifcopenshell.api
import numpy as np
from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry

from ..xoroi_oria import oria
from ..xoroi_qto import ypologismos
from .geometria import Adynato, monadiko, neo_profil, simeia_profil, thesi

PARALLILI = 0.999
MIKRO = 1e-9
ELAXISTO_KOINO_M = 0.10


@dataclass
class Allagi:
    xoros: Any
    solid: Any
    simeia: list[tuple[float, float]]  # νέες κορυφές, στο επίπεδο του προφίλ (μονάδες αρχείου)


@dataclass
class Toixos:
    guid: str
    ixnos: BaseGeometry  # ίχνος σε κόσμο (m), ΠΡΙΝ από τη μετακίνηση
    d: np.ndarray  # οριζόντιος άξονας
    vh: np.ndarray  # οριζόντιο διάνυσμα μετακίνησης (m)


def ixni_toixon(f: Any, kinoumena: dict[str, np.ndarray], prin: dict[str, np.ndarray]) -> list[Toixos]:
    """Τα ίχνη των τοίχων που μετακινούνται, όπως είναι ΠΡΙΝ από κάθε αλλαγή."""
    toixoi = [
        f.by_guid(g)
        for g in sorted(kinoumena)
        if f.by_guid(g).is_a("IfcWall") and getattr(f.by_guid(g), "Representation", None) is not None
    ]
    sx = oria._sxhmata(f, toixoi, kato=False)
    out: list[Toixos] = []
    for el in toixoi:
        s = sx.get(el.id())
        g = str(el.GlobalId)
        v = kinoumena[g]
        vh = np.array([v[0], v[1]])
        if s is None or float(np.linalg.norm(vh)) < MIKRO:
            continue
        d = prin[g][:2, 0]
        if float(np.linalg.norm(d)) < MIKRO:
            continue
        out.append(Toixos(g, s.ixnos, d / np.linalg.norm(d), vh))
    return out


def _kosmos(f: Any, sp: Any, solid: Any, prin: dict[str, np.ndarray], k: float) -> np.ndarray:
    """Μήτρα επίπεδο προφίλ (σε m) → κόσμος (m)."""
    p = thesi(solid.Position).copy()
    p[:3, 3] *= k
    w: np.ndarray = prin[str(sp.GlobalId)] @ p
    return w


def _metatopisi_akmon(pts: np.ndarray, toixoi: list[Toixos], anoxi: float) -> tuple[np.ndarray, list[str]]:
    """Μετατόπιση (κατά την κάθετή της) κάθε ακμής i → i+1· και οι τοίχοι που την προκάλεσαν."""
    n = len(pts)
    s = np.zeros(n)
    aities: list[str] = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        e = b - a
        mikos = float(np.linalg.norm(e))
        if mikos < MIKRO:
            continue
        e /= mikos
        nor = np.array([-e[1], e[0]])
        akmi = LineString([a, b])
        timi: float | None = None
        for t in toixoi:
            if abs(float(e @ t.d)) < PARALLILI or not t.ixnos.buffer(anoxi).contains(akmi):
                continue
            si = float(t.vh @ nor)
            if timi is not None and abs(si - timi) > MIKRO:
                raise Adynato("ακμή πάνω σε δύο τοίχους που μετακινούνται διαφορετικά")
            timi = si
            aities.append(t.guid)
        s[i] = timi or 0.0
    return s, aities


def _nees_koryfes(pts: np.ndarray, s: np.ndarray) -> np.ndarray:
    n = len(pts)
    out = pts.copy()
    for i in range(n):
        ia = (i - 1) % n  # ακμή ia → i
        if abs(s[ia]) < MIKRO and abs(s[i]) < MIKRO:
            continue
        na = _kathetos(pts[ia], pts[i])
        nb = _kathetos(pts[i], pts[(i + 1) % n])
        A = np.array([na, nb])
        rhs = np.array([na @ pts[i] + s[ia], nb @ pts[i] + s[i]])
        if abs(float(np.linalg.det(A))) < 1e-9:
            if abs(s[ia] - s[i]) > MIKRO:
                raise Adynato("συγγραμμικές ακμές με διαφορετική μετατόπιση")
            out[i] = pts[i] + s[i] * nb
        else:
            out[i] = np.linalg.solve(A, rhs)
    return out


def _kathetos(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    e = b - a
    e = e / max(float(np.linalg.norm(e)), MIKRO)
    return np.array([-e[1], e[0]])


def sxediase(
    f: Any, toixoi: list[Toixos], prin: dict[str, np.ndarray], k: float, anoxi: float
) -> tuple[list[Allagi], list[str]]:
    """Οι αλλαγές προφίλ χώρων και τα ευρήματα (χώροι που ακουμπούν τοίχο αλλά δεν αλλάζουν με βεβαιότητα)."""
    allages: list[Allagi] = []
    eurimata: list[str] = []
    if not toixoi:
        return allages, eurimata
    alloi: list[Any] = []
    for sp in sorted(f.by_type("IfcSpace"), key=lambda x: str(x.GlobalId)):
        pds = getattr(sp, "Representation", None)
        if pds is None or str(sp.GlobalId) not in prin:
            continue
        soma = [it for r in pds.Representations if r.RepresentationIdentifier == "Body" for it in r.Items]
        try:
            dikes: list[Allagi] = []
            if not soma or any(not it.is_a("IfcExtrudedAreaSolid") for it in soma):
                raise Adynato("σώμα χωρίς μόνο IfcExtrudedAreaSolid")
            for solid in soma:
                w = _kosmos(f, sp, solid, prin, k)
                if abs(float(w[2, 0])) > 1e-6 or abs(float(w[2, 1])) > 1e-6:
                    raise Adynato("μη οριζόντιο προφίλ")
                pts_p = np.array(simeia_profil(solid.SweptArea, me_kena=True)) * k
                pts = np.array([(w @ np.array([x, y, 0.0, 1.0]))[:2] for x, y in pts_p])
                s, aities = _metatopisi_akmon(pts, toixoi, anoxi)
                if not aities:
                    if _akoumpa(pts, toixoi, anoxi):
                        raise Adynato("ακουμπά τοίχο που μετακινείται χωρίς ακμή πάνω στο ίχνος του")
                    continue
                nea = _nees_koryfes(pts, s)
                if not Polygon(nea).is_valid or Polygon(nea).area < MIKRO:
                    raise Adynato("το νέο περίγραμμα δεν είναι έγκυρο πολύγωνο")
                if not monadiko(f, solid) or not monadiko(f, solid.SweptArea):
                    raise Adynato("κοινό στερεό ή προφίλ με άλλο στοιχείο")
                wi = np.linalg.inv(w)
                z0 = float((w @ np.array([0.0, 0.0, 0.0, 1.0]))[2])
                simeia = [tuple((wi @ np.array([x, y, z0, 1.0]))[:2] / k) for x, y in nea]
                dikes.append(Allagi(sp, solid, [(float(a), float(b)) for a, b in simeia]))
            allages.extend(dikes)
        except Adynato as e:
            if soma and all(it.is_a("IfcExtrudedAreaSolid") for it in soma):
                eurimata.append(f"XOR-ΜΕΤ: ο χώρος {sp.GlobalId} δεν προσαρμόστηκε ({e})")
            else:
                alloi.append(sp)
    sx = oria._sxhmata(f, alloi, kato=True)
    for sp in alloi:
        x = sx.get(sp.id())
        if x is not None and _akoumpa(None, toixoi, anoxi, x.ixnos):
            eurimata.append(
                f"XOR-ΜΕΤ: ο χώρος {sp.GlobalId} ακουμπά τοίχο που μετακινείται· η γεωμετρία του δεν υποστηρίζεται"
            )
    return allages, eurimata


def _akoumpa(pts: np.ndarray | None, toixoi: list[Toixos], anoxi: float, sxima: BaseGeometry | None = None) -> bool:
    g = sxima if sxima is not None else Polygon(pts)
    return any(float(g.boundary.intersection(t.ixnos.buffer(anoxi)).length) >= ELAXISTO_KOINO_M for t in toixoi)


def efarmose(f: Any, allages: list[Allagi]) -> None:
    for a in allages:
        a.solid.SweptArea = neo_profil(f, a.solid.SweptArea, a.simeia)


def emvada(f: Any, xoroi: list[Any]) -> dict[str, float]:
    """Εμβαδόν κάτω όψης (m²) ανά GlobalId, από τη γεωμετρία (ΧΩΡ-01 `metra`)."""
    geo = ypologismos._geometries(f, xoroi)
    out: dict[str, float] = {}
    for sp in xoroi:
        g = geo.get(sp.id())
        m = ypologismos.metra(g.verts, g.faces) if g is not None else None
        if m is not None:
            out[str(sp.GlobalId)] = float(m["emvado"])
    return out


def ananeose_qto(f: Any, xoroi: list[Any]) -> None:
    tm = ypologismos.ypologise(f, xoroi)
    for sp in xoroi:
        if sp.id() in tm:
            ypologismos.enimerose_qto(f, sp, tm[sp.id()])


def ananeose_oria(f: Any, anoxi: float) -> list[str]:
    """Ξαναγράφει τα όρια 1ου επιπέδου του ΧΩΡ-01, μόνο αν υπάρχουν ήδη και είναι όλα δικής του μορφής."""
    rels = list(f.by_type("IfcRelSpaceBoundary"))
    if not rels:
        return []
    if any(
        not r.is_a("IfcRelSpaceBoundary1stLevel") or r.is_a("IfcRelSpaceBoundary2ndLevel") or r.ConnectionGeometry
        for r in rels
    ):
        return ["XOR-ΜΕΤ-ΟΡΙΑ: υπάρχουν όρια 2ου επιπέδου ή με γεωμετρία σύνδεσης· δεν ξαναϋπολογίστηκαν"]
    eikonika = {
        r.RelatedBuildingElement.id(): r.RelatedBuildingElement
        for r in rels
        if r.RelatedBuildingElement is not None and r.RelatedBuildingElement.is_a("IfcVirtualElement")
    }
    for r in rels:
        f.remove(r)
    for ve in eikonika.values():
        ifcopenshell.api.run("root.remove_product", f, product=ve)
    oria.dimiourgise_oria(f, anoxi)  # τα ευρήματά του αφορούν δεδομένα του μοντέλου, όχι τη μετακίνηση
    return []
