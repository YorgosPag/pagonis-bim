"""ΣΤΑΘ-01: στάθμες ορόφων, μία πηγή για 3D (dedomena3d), τομές (tomi) και αναπτύγματα.

Ανά ``IfcBuildingStorey``, σε μέτρα και σε συντεταγμένες κόσμου:

* **FFL** (τελικό δάπεδο) = ``Elevation`` του ορόφου (ως προς το κτίριο) + κατακόρυφη θέση του ``IfcBuilding``.
* **SSL** (φέρων / άνω παρειά πλάκας) = η υψηλότερη άνω παρειά πλάκας (``IfcSlab`` εκτός ROOF) του ορόφου που δεν
  ξεπερνά το FFL (+ ανοχή 5 cm). Η πηγή γράφεται στο ``pigi_ssl`` (GlobalId της πλάκας)· χωρίς πλάκα ⇒ ``None``.
* ±0,00 = δάπεδο ισογείου: ο χαμηλότερος όροφος με FFL ≥ 0 (αλλιώς ο χαμηλότερος).

Όπως τα Levels του Revit: μία στάθμη, η ίδια τιμή σε κάτοψη, τομή, όψη και 3D.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as ue
import ifcopenshell.util.placement as placement
import ifcopenshell.util.unit as uu

ANOCHI_SSL_M = 0.05  # πλάκα με άνω παρειά έως 5 cm πάνω από το FFL θεωρείται του ορόφου
DIAFORA_MIN_M = 0.0
DIAFORA_MAX_M = 0.25  # FFL − SSL εκτός 0,00–0,25 μ. ⇒ γραμμή στην αναφορά (όχι σφάλμα)


def orofos_tou(el: Any) -> Any | None:
    """Ο όροφος ενός στοιχείου ή χώρου: χωρική ένταξη, αλλιώς προς τα πάνω μέσω των συνθέσεων (aggregates)."""
    obj: Any = el
    for _ in range(32):
        obj = ue.get_container(obj) or ue.get_aggregate(obj)
        if obj is None or obj.is_a("IfcBuildingStorey"):
            return obj
    return None


def _ypsos_orofou(o: Any, monada: float) -> float:
    """Z του ορόφου στον κόσμο: Elevation (ως προς το κτίριο) + κατακόρυφη θέση του IfcBuilding (ObjectPlacement)."""
    gonea = ue.get_aggregate(o)
    while gonea is not None and not gonea.is_a("IfcBuilding"):
        gonea = ue.get_aggregate(gonea)
    z_ktiriou = 0.0
    if gonea is not None and gonea.ObjectPlacement is not None:
        z_ktiriou = float(placement.get_local_placement(gonea.ObjectPlacement)[2][3]) * monada
    return float(o.Elevation) * monada + z_ktiriou


def orofoi_kosmou(f: Any) -> list[tuple[Any, float]]:
    """(όροφος, FFL σε μέτρα στον κόσμο), κατά στάθμη και GlobalId."""
    monada = uu.calculate_unit_scale(f)
    orofoi = [(o, _ypsos_orofou(o, monada)) for o in f.by_type("IfcBuildingStorey") if o.Elevation is not None]
    orofoi.sort(key=lambda t: (t[1], t[0].GlobalId))
    return orofoi


def mideniki_stathmi(f: Any) -> float:
    """±0,00 = δάπεδο ισογείου: ο χαμηλότερος όροφος με FFL ≥ 0 (αλλιώς ο χαμηλότερος)."""
    ypsa = [y for _o, y in orofoi_kosmou(f)]
    if not ypsa:
        return 0.0
    return next((y for y in ypsa if y >= -1e-6), ypsa[0])


def _anw_parieia_m(f: Any, plaka: Any) -> float | None:
    """Z (μ., κόσμος) της άνω παρειάς της πλάκας από τη γεωμετρία· None αν δεν έχει γεωμετρία."""
    rythmiseis = ifcopenshell.geom.settings()
    rythmiseis.set("use-world-coords", True)
    try:
        shape = ifcopenshell.geom.create_shape(rythmiseis, plaka)
    except RuntimeError:
        return None
    forma: Any = shape
    geometria = forma.geometry
    koryfes = geometria.verts
    if not koryfes:
        return None
    return float(max(koryfes[2::3]))  # το geom δίνει μέτρα


def stathmes(f: Any) -> list[dict[str, Any]]:
    """Στάθμες ανά όροφο (κατά FFL). Τιμές σε μέτρα, στρογγυλεμένες στο μm, ταξινομημένες και ντετερμινιστικές."""
    miden = mideniki_stathmi(f)
    orofoi = orofoi_kosmou(f)
    plakes: dict[int, list[tuple[Any, float]]] = {o.id(): [] for o, _ in orofoi}
    for p in sorted(f.by_type("IfcSlab"), key=lambda s: s.GlobalId):
        if ue.get_predefined_type(p) == "ROOF":
            continue
        o = orofos_tou(p)
        if o is not None and o.id() in plakes:
            z = _anw_parieia_m(f, p)
            if z is not None:
                plakes[o.id()].append((p, z))
    out: list[dict[str, Any]] = []
    for o, ffl in orofoi:
        ypopsifies = [(z, p.GlobalId) for p, z in plakes[o.id()] if z <= ffl + ANOCHI_SSL_M]
        ssl, pigi = (None, None)
        if ypopsifies:
            ssl, pigi = max(ypopsifies, key=lambda t: (round(t[0], 6), t[1]))
        out.append(
            {
                "global_id": o.GlobalId,
                "onoma": o.Name,
                "ffl_m": round(ffl, 6),
                "ffl_sxetiko_m": round(ffl - miden, 6),
                "pigi_ffl": "IfcBuildingStorey.Elevation + IfcBuilding.ObjectPlacement",
                "ssl_m": None if ssl is None else round(ssl, 6),
                "ssl_sxetiko_m": None if ssl is None else round(ssl - miden, 6),
                "pigi_ssl": pigi if pigi else None,
                "diafora_ffl_ssl_m": None if ssl is None else round(ffl - ssl, 6),
            }
        )
    return out


def anafores(lista: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Γραμμές αναφοράς (όχι σφάλματα): όροφος χωρίς πλάκα, ή FFL − SSL εκτός 0,00–0,25 μ."""
    res: list[dict[str, Any]] = []
    for s in lista:
        d = s["diafora_ffl_ssl_m"]
        if d is None:
            res.append({"kodikos": "STATHMI-XORIS-PLAKA", "orofos": s["onoma"], "global_id": s["global_id"]})
        elif d < DIAFORA_MIN_M - 1e-6 or d > DIAFORA_MAX_M + 1e-6:
            res.append(
                {"kodikos": "STATHMI-DIAFORA", "orofos": s["onoma"], "global_id": s["global_id"], "diafora_m": d}
            )
    return res
