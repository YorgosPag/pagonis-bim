"""ΕΜΒ-02α: εμπορικό εμβαδό Κ-083 ανά όροφο, από το περίγραμμα του τελειωμένου κελύφους.

Ανά `IfcBuildingStorey`: οριζόντια τομή στο ύψος `ORIZONTIA_TOMI_M` πάνω από τη στάθμη (όπως το `TOMI` του
`vendor/claude_bim/ifc_se_nok_eisodoi.py`) των τοίχων, των στοιχείων θερμοπρόσοψης και των κλειστών `IfcSpace`
(οι ημιυπαίθριοι, `IsExternal`, δεν μετρούν). Ένωση με shapely· το εξωτερικό όριο είναι το εμπορικό περίγραμμα.
Όπου η εξωτερική παρειά τοίχου δεν έχει θερμοπρόσοψη, μπαίνει λωρίδα `ETICS_CM_EFEDREIA` εκ. και το τμήμα
καταγράφεται (όροφος, μήκος, GlobalId τοίχου). Ίδιο IFC ⇒ ίδιο αποτέλεσμα.
"""

from __future__ import annotations

import re
from typing import Any

import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun
import numpy as np
from shapely.geometry import LineString, MultiLineString, Polygon
from shapely.ops import linemerge, polygonize, unary_union

ORIZONTIA_TOMI_M = 1.10
ETICS_CM_EFEDREIA = 10.0
ANOCHI_KALYPSIS_M = 0.005  # τμήμα παρειάς σε απόσταση ως τόσο από θερμοπρόσοψη θεωρείται καλυμμένο
EPIPEDO_THERMOPROSOPSIS = "ΘΕΡΜΟΠΡΟΣΟΨΗ"
_ONOMA_THERMOPROSOPSIS = re.compile(r"^(ETICS|ΕΤΙCS)|ΠΥΡΟΦΡΑΓ", re.IGNORECASE)
_MIKROS = 1e-6
MIN_MIKOS_M = 0.02  # μικρότερα τμήματα (γωνίες) δεν αναφέρονται ως εφεδρεία


def _einai_thermoprosopsi(el: Any) -> bool:
    onoma = str(getattr(el, "Name", "") or "")
    if _ONOMA_THERMOPROSOPSIS.search(onoma):
        return True
    perigrafi = getattr(el, "Representation", None)
    for rep in perigrafi.Representations if perigrafi else ():
        for item in rep.Items:
            for la in getattr(item, "LayerAssignment", None) or ():
                if str(la.Name) == EPIPEDO_THERMOPROSOPSIS:
                    return True
    return False


def _orofos_stoixeiou(el: Any) -> Any | None:
    o: Any = el
    for _ in range(8):
        if o is None or o.is_a("IfcBuildingStorey"):
            return o
        o = uel.get_container(o) or uel.get_aggregate(o)
    return None


def _ypsos_stathmis_m(orofos: Any, f: Any) -> float:
    kl = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    el = getattr(orofos, "Elevation", None)
    return float(el) * kl if isinstance(el, (int, float)) else 0.0


def tomi_polygona(geometria: Any, ypsos: float) -> list[Polygon]:
    """Οριζόντια τομή τριγωνικού πλέγματος στο ύψος `ypsos` → πολύγωνα (κλειστές περιοχές)."""
    k = np.array(geometria.verts, dtype=float).reshape(-1, 3)
    t = np.array(geometria.faces, dtype=int).reshape(-1, 3)
    grammes: list[LineString] = []
    for tr in t:
        p = k[tr]
        d = p[:, 2] - ypsos
        if d.min() >= 0 or d.max() <= 0:
            continue
        pts: list[tuple[float, float]] = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if (d[a] < 0) != (d[b] < 0):
                s = d[a] / (d[a] - d[b])
                q = p[a] + s * (p[b] - p[a])
                pts.append((round(float(q[0]), 6), round(float(q[1]), 6)))
        if len(pts) == 2 and pts[0] != pts[1]:
            grammes.append(LineString(pts))
    if not grammes:
        return []
    return [pg for pg in polygonize(unary_union(MultiLineString(grammes))) if pg.area > _MIKROS]


def _gemisma(enosi: Any) -> Any:
    """Αφαιρεί τις εσωτερικές τρύπες (αυλές): το περίγραμμα είναι το εξωτερικό όριο."""
    if enosi.is_empty:
        return enosi
    meri = [enosi] if enosi.geom_type == "Polygon" else list(enosi.geoms)
    return unary_union([Polygon(m.exterior) for m in meri if m.geom_type == "Polygon"])


def periorismos_orofon(f: Any, geometries: dict[int, Any], anafores: list[str]) -> list[dict[str, Any]]:
    """Ένα αντικείμενο ανά όροφο: `emporiko_k083` (m²) και η λίστα των τμημάτων με εφεδρεία."""
    orofoi = sorted(f.by_type("IfcBuildingStorey"), key=lambda o: (str(o.Name), str(o.GlobalId)))
    apotelesma: list[dict[str, Any]] = []
    for orofos in orofoi:
        h = _ypsos_stathmis_m(orofos, f) + ORIZONTIA_TOMI_M
        toixoi: list[tuple[str, Any]] = []
        therm: list[Any] = []
        xoroi: list[Any] = []
        stoixeia = [*f.by_type("IfcWall"), *f.by_type("IfcCovering"), *f.by_type("IfcBuildingElementProxy")]
        for e in sorted(stoixeia, key=lambda x: str(x.GlobalId)):
            if _orofos_stoixeiou(e) != orofos or e.id() not in geometries:
                continue
            pgs = tomi_polygona(geometries[e.id()], h)
            if not pgs:
                continue
            u = unary_union(pgs)
            if _einai_thermoprosopsi(e):
                therm.append(u)
            elif e.is_a("IfcWall"):
                toixoi.append((str(e.GlobalId), u))
        for x in sorted(f.by_type("IfcSpace"), key=lambda s: str(s.GlobalId)):
            if _orofos_stoixeiou(x) != orofos or x.id() not in geometries:
                continue
            if uel.get_psets(x).get("Pset_SpaceCommon", {}).get("IsExternal"):
                continue
            pgs = tomi_polygona(geometries[x.id()], h)
            if pgs:
                xoroi.append(unary_union(pgs))
        if not toixoi and not therm and not xoroi:
            anafores.append(f"EMVADA-OROFOS-XORIS-KELYFOS {orofos.GlobalId}: κανένας τοίχος / χώρος στην τομή")
            apotelesma.append(
                {"global_id": orofos.GlobalId, "onoma": orofos.Name, "emporiko_k083_m2": None, "efedreies": []}
            )
            continue
        toixoi_enosi = _gemisma(unary_union([u for _, u in toixoi])) if toixoi else Polygon()
        therm_enosi = unary_union(therm) if therm else Polygon()
        akalypta = toixoi_enosi.boundary.difference(therm_enosi.buffer(ANOCHI_KALYPSIS_M)) if toixoi else LineString()
        zona = Polygon()
        efedreies: list[dict[str, Any]] = []
        if toixoi and not akalypta.is_empty and akalypta.length > _MIKROS:
            zona = akalypta.buffer(ETICS_CM_EFEDREIA / 100.0, cap_style="flat", join_style="mitre").difference(
                toixoi_enosi
            )
            merged = linemerge(akalypta) if akalypta.geom_type != "LineString" else akalypta
            tmimata = [merged] if merged.geom_type == "LineString" else list(merged.geoms)
            for tm in tmimata:
                if tm.length <= MIN_MIKOS_M:
                    continue
                gid = max(toixoi, key=lambda t: (float(tm.intersection(t[1].buffer(ANOCHI_KALYPSIS_M)).length), t[0]))[
                    0
                ]
                efedreies.append({"toixos": gid, "mikos_m": round(float(tm.length), 3) + 0.0})
                anafores.append(
                    f"EMVADA-EFEDREIA-ETICS {orofos.Name}: τοίχος {gid}, {tm.length:.2f} μ χωρίς θερμοπρόσοψη· "
                    f"λωρίδα {ETICS_CM_EFEDREIA:g} εκ. (Κ-083 σημ. 2)"
                )
        perigramma = _gemisma(unary_union([toixoi_enosi, therm_enosi, zona, *xoroi]))
        apotelesma.append(
            {
                "global_id": orofos.GlobalId,
                "onoma": orofos.Name,
                "emporiko_k083_m2": round(float(perigramma.area), 2) + 0.0,
                "efedreies": sorted(efedreies, key=lambda x: (x["toixos"], x["mikos_m"])),
            }
        )
    return apotelesma
