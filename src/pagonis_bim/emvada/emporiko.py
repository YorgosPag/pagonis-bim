"""ΕΜΒ-02α: εμπορικό εμβαδό Κ-083 ανά όροφο, από οριζόντια τομή του IFC (κόσμος, μέτρα).

Ανά ``IfcBuildingStorey`` με στάθμη (FFL της ΣΤΑΘ-01):

1. Τομή στο ``FFL + YPSOS_TOMIS_M`` (1,10 μ., ίδιο με το H της ``TOMI`` των σεναρίων ΝΟΚ του Claude) των στοιχείων
   κελύφους (``KELYFOS``, χωρίς αφαίρεση ανοιγμάτων, ώστε τα κουφώματα να μη σπάνε το περίγραμμα) και των κλειστών
   ``IfcSpace``, και χωριστά των στοιχείων θερμοπρόσοψης (``einai_monosi`` του ΘΚΕ-01 ή «ΠΥΡΟΦΡΑΓΜ» στο όνομα).
2. Βάση = ένωση κελύφους + κλειστών χώρων με γεμισμένες τρύπες. Κάθε πλευρά του εξωτερικού ορίου της βάσης ελέγχεται
   σε λωρίδα ``LOURIDA_ELEGXOU_M`` προς τα έξω: όπου δεν την καλύπτει θερμοπρόσοψη ⇒ εφεδρεία ``EMPORIKO_ETICS_M``
   (Κ-083 σημ. 2), με προέκταση στις γωνίες, και γραμμή στην αναφορά (όροφος, GlobalId του πλησιέστερου τοίχου, μήκος).
3. Εμπορικό = εμβαδό του εξωτερικού ορίου της ένωσης βάση + θερμοπρόσοψη + εφεδρείες (Κ-083 σημ. 1, 3)· δίπλα, η
   σταθερή λωρίδα των 10 εκ. γύρω από τη βάση και η διαφορά (Κ-083 σημ. 5).

Ανοιχτοί χώροι (ημιυπαίθριοι, εξώστες) δεν μετρούν (Κ-083 σημ. 4): ``IfcSpace`` με PredefinedType EXTERNAL,
``Pset_SpaceCommon.IsExternal`` = True ή όνομα με λέξη του ``LEXEIS_ANOIXTOU``.
Όρια φάσης 1: μοιρασιά ανά ακίνητο (ΕΜΒ-02β)· εσωτερικά αίθρια μετρούν μέσα στο περίγραμμα· σε κυρτή γωνία ανάμεσα σε
εφεδρεία και λεπτότερη θερμοπρόσοψη η εφεδρεία κρατά τα 10 εκ. (προς τα πάνω, και αναφέρεται).
"""

from __future__ import annotations

import unicodedata
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import numpy as np
from shapely import Polygon, unary_union
from shapely.geometry.base import BaseGeometry
from shapely.geometry.polygon import orient
from shapely.ops import polygonize

from ..dedomena3d.stathmes import orofoi_kosmou
from ..keluphos.elegxos import einai_monosi

YPSOS_TOMIS_M = 1.10
EMPORIKO_ETICS_M = 0.10  # Κ-083 σημ. 2 (EMPORIKO.ETICS_CM = 10)
LOURIDA_ELEGXOU_M = 0.02
ELAXISTO_KENO_M = 0.02  # απόφαση Γιώργου: ελάχιστο κενό 2 εκ.
KELYFOS = ("IfcWall", "IfcColumn", "IfcCurtainWall")
LEXEIS_ANOIXTOU = ("ΗΜΙΥΠΑΙΘΡ", "ΕΞΩΣΤ", "ΜΠΑΛΚΟΝ", "BALCON", "LOGGIA", "TERRACE")
_STROGGYLO = 7  # συντεταγμένες τομής στο 0,1 μm, ώστε οι κοινές ακμές να δίνουν ίδια σημεία


def _keno() -> BaseGeometry:
    return Polygon()


def tomi_plegmatos(k: np.ndarray[Any, Any], t: np.ndarray[Any, Any], h: float) -> BaseGeometry:
    """Οριζόντια τομή κλειστού πλέγματος (κορυφές k (n,3), τρίγωνα t (m,3)) στο z = h· άρτιο-περιττό για τις τρύπες."""
    if not len(t):
        return _keno()
    z = k[:, 2] - h
    z[np.abs(z) < 1e-9] = 1e-9
    tri, zt = k[t], z[t]
    tmimata: list[list[tuple[float, float]]] = []
    for i in np.nonzero((zt.min(axis=1) < 0) & (zt.max(axis=1) > 0))[0]:
        simeia = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if zt[i, a] * zt[i, b] < 0:
                pa, pb, za, zb = tri[i, a], tri[i, b], zt[i, a], zt[i, b]
                if tuple(pa) > tuple(pb):  # ίδια σειρά από όποιο τρίγωνο κι αν έρθει η ακμή
                    pa, pb, za, zb = pb, pa, zb, za
                p = pa + (pb - pa) * (za / (za - zb))
                simeia.append((round(float(p[0]), _STROGGYLO), round(float(p[1]), _STROGGYLO)))
        if len(simeia) == 2 and simeia[0] != simeia[1]:
            tmimata.append(simeia)
    opseis = [p for p in polygonize(tmimata) if p.area > 0]
    sympages = [
        p
        for p in opseis
        if sum(Polygon(q.exterior).contains(p.representative_point()) for q in opseis if q is not p) % 2 == 0
    ]
    return unary_union(sympages) if sympages else _keno()


def _gemise(g: BaseGeometry) -> BaseGeometry:
    """Γεμίζει τις τρύπες: μένει μόνο το εξωτερικό όριο κάθε πολυγώνου."""
    kommatia = getattr(g, "geoms", [g])
    return unary_union([Polygon(p.exterior) for p in kommatia if isinstance(p, Polygon) and not p.is_empty])


def anoixtos(x: Any) -> bool:
    if getattr(x, "PredefinedType", None) == "EXTERNAL":
        return True
    if uel.get_pset(x, "Pset_SpaceCommon", "IsExternal") is True:
        return True
    keimeno = " ".join(str(getattr(x, a, None) or "") for a in ("Name", "LongName", "ObjectType"))
    keimeno = "".join(c for c in unicodedata.normalize("NFD", keimeno.upper()) if not unicodedata.combining(c))
    return any(lexi in keimeno for lexi in LEXEIS_ANOIXTOU)


def _thermoprosopsi(el: Any) -> bool:
    return einai_monosi(el) or "ΠΥΡΟΦΡΑΓΜ" in str(getattr(el, "Name", None) or "").upper()


def _plegmata(f: Any, stoixeia: list[Any]) -> dict[str, tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]]:
    ap: dict[str, tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]] = {}
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    if not lista:
        return ap
    geom: Any = ifcopenshell.geom
    s = geom.settings()
    s.set("use-world-coords", True)
    s.set("disable-opening-subtractions", True)
    it = geom.iterator(s, f, 1, include=lista)
    if it.initialize():
        while True:
            sx = it.get()
            g = sx.geometry
            ap[sx.guid] = (
                np.array(g.verts, dtype=float).reshape(-1, 3),
                np.array(g.faces, dtype=int).reshape(-1, 3),
            )
            if not it.next():
                break
    return ap


def _plevres(vasi: BaseGeometry) -> list[tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]]:
    """Πλευρές (a, b) των εξωτερικών ορίων, αριστερόστροφα: το έξω είναι δεξιά της φοράς."""
    ap = []
    for p in getattr(vasi, "geoms", [vasi]):
        if not isinstance(p, Polygon) or p.is_empty:
            continue
        # simplify: τα συγγραμμικά σημεία των τριγώνων ενώνονται, ώστε κάθε πλευρά να ελέγχεται ολόκληρη
        k = np.array(orient(p.simplify(1e-6), 1.0).exterior.coords, dtype=float)
        ap += [(k[i], k[i + 1]) for i in range(len(k) - 1) if np.linalg.norm(k[i + 1] - k[i]) > 1e-3]
    return ap


Dianysma = np.ndarray[Any, Any]


def _orthogonio(a: Dianysma, u: Dianysma, n: Dianysma, t0: float, t1: float, d: float) -> Polygon:
    """Ορθογώνιο πάνω στην ευθεία a + u·t, από t0 ως t1, με πλάτος d προς τη μεριά n."""
    return Polygon([a + u * t0, a + u * t1, a + u * t1 + n * d, a + u * t0 + n * d])


def _efedreies(
    vasi: BaseGeometry, monosi: BaseGeometry, tomes: dict[str, BaseGeometry]
) -> tuple[list[Polygon], list[tuple[str | None, float]]]:
    """Λωρίδες εφεδρείας όπου η εξωτερική παρειά της βάσης δεν έχει θερμοπρόσοψη, και (GlobalId, μήκος) ανά τμήμα."""
    lorides: list[Polygon] = []
    grammes: list[tuple[str | None, float]] = []
    for a, b in _plevres(vasi):
        mikos = float(np.linalg.norm(b - a))
        u = (b - a) / mikos
        n = np.array([u[1], -u[0]])
        lorida = _orthogonio(a, u, n, 0.0, mikos, LOURIDA_ELEGXOU_M)
        akalypto = lorida.difference(monosi).difference(vasi)
        for kom in getattr(akalypto, "geoms", [akalypto]):
            if kom.is_empty or kom.area <= 0:
                continue
            tt = (np.array(kom.exterior.coords, dtype=float) - a) @ u
            t0, t1 = max(0.0, float(tt.min())), min(mikos, float(tt.max()))
            if t1 - t0 < ELAXISTO_KENO_M:
                continue
            e0 = t0 - (EMPORIKO_ETICS_M if t0 <= 1e-3 else 0.0)
            e1 = t1 + (EMPORIKO_ETICS_M if t1 >= mikos - 1e-3 else 0.0)
            lorides.append(_orthogonio(a, u, n, e0, e1, EMPORIKO_ETICS_M))
            meso = _orthogonio(a, u, n, t0, t1, 1e-3).centroid
            kontinos = min(tomes, key=lambda g: (round(tomes[g].distance(meso), 6), g)) if tomes else None
            grammes.append((kontinos, round(t1 - t0, 2) + 0.0))
    return lorides, grammes


def ana_orofo(f: Any, anafores: list[str]) -> list[dict[str, Any]]:
    """Εμπορικό Κ-083 ανά όροφο με στάθμη· γραμμές εφεδρείας και κενών στη λίστα αναφορών."""
    orofoi = orofoi_kosmou(f)
    if not orofoi:
        return []
    kelyfos = sorted({e for k in KELYFOS for e in f.by_type(k)}, key=lambda e: e.GlobalId)
    monoseis = [e for e in f.by_type("IfcElement") if _thermoprosopsi(e)]
    monoseis_id = {e.GlobalId for e in monoseis}
    kelyfos = [e for e in kelyfos if e.GlobalId not in monoseis_id]
    xoroi = [x for x in f.by_type("IfcSpace") if not anoixtos(x)]
    anoixtoi = [x for x in f.by_type("IfcSpace") if anoixtos(x)]
    plegmata = _plegmata(f, kelyfos + monoseis + xoroi + anoixtoi)
    ap = []
    for orofos, ffl in orofoi:
        h = ffl + YPSOS_TOMIS_M
        tomes = {g: tomi_plegmatos(k, t, h) for g, (k, t) in sorted(plegmata.items())}
        toixoi = {e.GlobalId: tomes[e.GlobalId] for e in kelyfos if not tomes.get(e.GlobalId, _keno()).is_empty}
        vasi = _gemise(unary_union(list(toixoi.values()) + [tomes.get(x.GlobalId, _keno()) for x in xoroi]))
        # Κ-083 σημ. 4: ο ανοιχτός χώρος (εξώστης, ημιυπαίθριος) αφαιρείται ΜΕΤΑ το γέμισμα των οπών,
        # ώστε να μην μπαίνει στο εμπορικό όταν τον περικλείουν τοίχοι ή στηθαίο πάνω από το ύψος τομής
        anoixto = unary_union([tomes.get(x.GlobalId, _keno()) for x in anoixtoi])
        onoma = orofos.Name or orofos.GlobalId
        if vasi.is_empty:
            anafores.append(f"EMVADA-EMPORIKO-KENO {onoma}: κανένα στοιχείο κελύφους στο ύψος τομής {h:.2f} μ.")
            ap.append(
                {
                    "orofos": onoma,
                    "global_id": orofos.GlobalId,
                    "stathmi_m": round(ffl, 3) + 0.0,
                    "ypsos_tomis_m": round(h, 3) + 0.0,
                    "emporiko_k083": {"orismos": "emporiko_k083", "timi_m2": None, "pigi": "leipei", "methodos": None},
                    "stathera_10cm_m2": None,
                    "diafora_m2": None,
                    "efedreies": [],
                }
            )
            continue
        monosi = unary_union([tomes[e.GlobalId] for e in monoseis if e.GlobalId in tomes])
        lorides, grammes = _efedreies(vasi, monosi, toixoi)
        emporiko = _gemise(unary_union([vasi, monosi, *lorides])).difference(anoixto).area
        stathero = _gemise(vasi.buffer(EMPORIKO_ETICS_M, join_style="mitre")).difference(anoixto).area
        for gid, mikos in grammes:
            anafores.append(f"EMVADA-EFEDREIA-ETICS {onoma} {gid}: {mikos:.2f} μ. χωρίς θερμοπρόσοψη, λωρίδα 10 εκ.")
        diafora = round(emporiko - stathero, 2) + 0.0
        anafores.append(f"EMVADA-EMPORIKO-DIAFORA {onoma}: {diafora:+.2f} μ² από τη σταθερή λωρίδα των 10 εκ.")
        ap.append(
            {
                "orofos": onoma,
                "global_id": orofos.GlobalId,
                "stathmi_m": round(ffl, 3) + 0.0,
                "ypsos_tomis_m": round(h, 3) + 0.0,
                "emporiko_k083": {
                    "orismos": "emporiko_k083",
                    "timi_m2": round(emporiko, 2) + 0.0,
                    "pigi": "ypologismos",
                    "methodos": "εξωτερικό όριο τομής κελύφους + θερμοπρόσοψης + κλειστών χώρων (Κ-083)",
                },
                "stathera_10cm_m2": round(stathero, 2) + 0.0,
                "diafora_m2": diafora,
                "efedreies": [{"global_id": g, "mikos_m": m} for g, m in grammes],
            }
        )
    return ap
