"""ΤΟΜ-02.2: ό,τι φαίνεται πίσω από την τομή — ορατές ακμές μέσα στο βάθος, χωρίς τις κρυμμένες.

Ίδιος δρόμος με το Bonsai: ο σειριοποιητής SVG του `ifcopenshell.geom` με αφαίρεση κρυμμένων γραμμών (HLR του
OpenCASCADE). Το επίπεδο της τομής δίνεται στον σειριοποιητή ως IfcAnnotation **μόνο στη μνήμη** (το IFC στον δίσκο
δεν αλλάζει), με τοποθέτηση: άξονας x = δεξιά του θεατή, άξονας y = Z του IFC, άξονας z = Direction (προς το μέρος
που ΔΕΝ φαίνεται). Το βάθος (far clip) είναι ένα IfcBlock από −βάθος έως 0 κατά τον τοπικό z: ό,τι είναι μπροστά από
το επίπεδο ή πέρα από το βάθος δεν σχεδιάζεται.

Οι γραμμές επιστρέφουν στο σύστημα της τομής της Φάσης 1 (x πάνω στο επίπεδο, y = Z, μέτρα) και αφαιρείται ό,τι
πέφτει πάνω σε γραμμή τομής (ανοχή 1 χιλ.): η επικάλυψη με τη Φάση 1 είναι μηδενική.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.ifcopenshell_wrapper
import ifcopenshell.util.representation
import ifcopenshell.util.unit
from shapely.geometry import LineString, MultiLineString, Polygon, box
from shapely.ops import linemerge, unary_union

from .geometria import AKRIVEIA, dexia

# το ifcopenshell.geom δεν έχει τύπους: πρόσβαση μέσω Any (χωρίς εξαίρεση mypy για όλη τη μονάδα)
_geom: Any = ifcopenshell.geom
_wrapper: Any = ifcopenshell.ifcopenshell_wrapper

LAYER = "A-SECT-MBND"
ANOXI_EPIKALYPSIS = 0.001  # μ. (1 χιλ.): καμία γραμμή «πίσω» πάνω σε γραμμή τομής
ELAXISTO_MIKOS = 0.001  # μ.: κομμάτια κάτω από 1 χιλ. (υπολείμματα της αφαίρεσης) δεν σχεδιάζονται
TYPOS_SXEDIOU = "PAGONIS_BIM_TOMI"  # ObjectType του IfcAnnotation στη μνήμη (elevation-ref του σειριοποιητή)
GUID_SXEDIOU = "0PagonisBimTomi02_2Pis"  # σταθερό (22 χαρακτήρες IFC base64)· μόνο στη μνήμη
_EKTASI = 1.0e5  # μ.: πλάτος / ύψος του όγκου θέασης (όλο το κτίριο)

_MATRIX3 = re.compile(r'ifc:matrix3="(\[\[.*?\]\])"')
_PATH = re.compile(r'<path[^>]*\bd="([^"]*)"')
_SIMEIO = re.compile(r"([ML])\s*(-?[0-9.eE+-]+)\s*,\s*(-?[0-9.eE+-]+)")


def _monada(f: Any) -> float:
    """Μέτρα ανά μονάδα μήκους του IFC (π.χ. 0,001 για χιλιοστά)."""
    return float(ifcopenshell.util.unit.calculate_unit_scale(f))


def _context_body(f: Any) -> Any:
    ctx = ifcopenshell.util.representation.get_context(f, "Model", "Body", "MODEL_VIEW")
    if ctx is None:
        ctx = next(iter(f.by_type("IfcGeometricRepresentationContext")), None)
    return ctx


def _sxedio_sti_mnimi(
    f: Any, location: tuple[float, float, float], n: tuple[float, float, float], vathos: float
) -> Any:
    """IfcAnnotation με την τοποθέτηση και τον όγκο θέασης της τομής (στη μνήμη· δεν γράφεται ποτέ)."""
    k = 1.0 / _monada(f)  # μέτρα → μονάδες IFC
    r = dexia(n)
    simeio = f.createIfcCartesianPoint((location[0] * k, location[1] * k, 0.0))
    axonas = f.createIfcAxis2Placement3D(
        simeio, f.createIfcDirection(tuple(float(c) for c in n)), f.createIfcDirection(tuple(float(c) for c in r))
    )
    topothetisi = f.createIfcLocalPlacement(None, axonas)
    gonia = f.createIfcCartesianPoint((-_EKTASI * k / 2, -_EKTASI * k / 2, -vathos * k))
    ogkos = f.createIfcBlock(f.createIfcAxis2Placement3D(gonia), _EKTASI * k, _EKTASI * k, vathos * k)
    ctx = _context_body(f)
    anaparastasi = f.createIfcShapeRepresentation(ctx, "Body", "CSG", [f.createIfcCsgSolid(ogkos)])
    return f.createIfcAnnotation(
        GUID_SXEDIOU,
        None,
        "TOMI",
        None,
        TYPOS_SXEDIOU,
        topothetisi,
        f.createIfcProductDefinitionShape(None, None, [anaparastasi]),
    )


def svg_hlr(
    f: Any, stoixeia: Sequence[Any], location: tuple[float, float, float], n: tuple[float, float, float], vathos: float
) -> str:
    """Το SVG του σειριοποιητή (τομή + προβολή με αφαίρεση κρυμμένων γραμμών) για τα δοσμένα στοιχεία.

    Το IfcAnnotation του σχεδίου αφαιρείται από το `f` στο τέλος (η μνήμη μένει όπως ήταν).
    """
    sxedio = _sxedio_sti_mnimi(f, location, n, vathos)
    try:
        # Ίδιες ρυθμίσεις με το `ifcopenshell.draw.main` (Bonsai), για επανάληψη και σταθερό αποτέλεσμα.
        ry = _geom.settings(REORIENT_SHELLS=False, ELEMENT_HIERARCHY=True)
        ry.set("dimensionality", _wrapper.SURFACES_AND_SOLIDS)
        ry.set("iterator-output", _wrapper.NATIVE)
        ry.set("apply-default-materials", True)
        ry.set("elevation-ref", TYPOS_SXEDIOU)
        ry.set("svg-without-storeys", True)
        ry.set("svg-write-poly", True)
        ry.set("svg-xmlns", True)
        ry.set("svg-project", True)
        ry.set("profile-threshold", -1)
        ry.set("bounds", "297.0x420.0")
        ry.set("scale", "1.0")
        ry.set("auto-elevation", False)
        ry.set("auto-section", False)
        ry.set("print-space-names", False)
        ry.set("print-space-areas", False)
        ry.set("door-arcs", False)
        ry.set("svg-no-css", False)
        ry.set("svg-poly", False)
        ry.set("svg-prefilter", True)
        ry.set("svg-unify-inputs", True)
        ry.set("svg-mirror-y", False)
        ry.set("draw-storey-heights", "none")
        buf = _geom.serializers.buffer()
        sr = _geom.serializers.svg(buf, ry)
        sr.setFile(f)
        it = _geom.iterator(ry, f, include=[*stoixeia, sxedio])
        for stoixeio in it:
            sr.write(stoixeio)
        sr.finalize()
        keimeno = buf.get_value()
        return keimeno.decode("utf-8") if isinstance(keimeno, bytes) else str(keimeno)
    finally:
        _afairesi(f, sxedio)


def _afairesi(f: Any, sxedio: Any) -> None:
    eggrafes = [sxedio, sxedio.ObjectPlacement, sxedio.Representation]
    eggrafes += list(sxedio.Representation.Representations)
    for rep in sxedio.Representation.Representations:
        for solid in rep.Items:
            eggrafes += [solid, solid.TreeRootExpression, solid.TreeRootExpression.Position]
            eggrafes.append(solid.TreeRootExpression.Position.Location)
    eggrafes += [
        sxedio.ObjectPlacement.RelativePlacement,
        sxedio.ObjectPlacement.RelativePlacement.Location,
        sxedio.ObjectPlacement.RelativePlacement.Axis,
        sxedio.ObjectPlacement.RelativePlacement.RefDirection,
    ]
    for e in eggrafes:
        f.remove(e)


def _matrix3(keimeno: str) -> tuple[float, float, float, float]:
    """(sx, tx, sy, ty) του `ifc:matrix3`: χαρτί = (sx·a + tx, sy·(−b) + ty), a, b σε μέτρα του σχεδίου."""
    m = _MATRIX3.search(keimeno)
    if m is None:
        raise ValueError("το SVG του σειριοποιητή δεν έχει ifc:matrix3")
    pinakas = json.loads(m.group(1))
    return float(pinakas[0][0]), float(pinakas[0][2]), float(pinakas[1][1]), float(pinakas[1][2])


def tmimata_provolis(keimeno: str) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Τα ευθύγραμμα τμήματα της ομάδας «projection» σε συντεταγμένες τομής (x, Z), μέτρα, στρογγυλεμένα σε μm."""
    if 'class="projection"' not in keimeno:
        return []
    sx, tx, sy, ty = _matrix3(keimeno)
    tmimata: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for omada in keimeno.split('class="projection"')[1:]:
        omada = omada.split("</g>", 1)[0]
        for d in _PATH.findall(omada):
            proigoumeno: tuple[float, float] | None = None
            for entoli, px, py in _SIMEIO.findall(d):
                s = (round((float(px) - tx) / sx, AKRIVEIA), round(-(float(py) - ty) / sy, AKRIVEIA))
                if entoli == "L" and proigoumeno is not None and proigoumeno != s:
                    tmimata.append((proigoumeno, s))
                proigoumeno = s
    return tmimata


def _grammes(geom: Any) -> list[LineString]:
    if geom.is_empty:
        return []
    if isinstance(geom, LineString):
        return [geom]
    return [g for g in getattr(geom, "geoms", []) if isinstance(g, LineString)]


def katharisma(
    tmimata: Iterable[tuple[tuple[float, float], tuple[float, float]]],
    tomes: Sequence[Polygon],
    oria: tuple[float, float] | None,
) -> list[LineString]:
    """Ενώνει τα τμήματα, αφαιρεί ό,τι πέφτει πάνω σε γραμμή τομής (ανοχή 1 χιλ.) και κόβει στα όρια κατά x.

    Η σειρά είναι σταθερή (κατά συντεταγμένες), ώστε ίδια είσοδος ⇒ ίδια bytes.
    """
    lista = [LineString([a, b]) for a, b in sorted({(min(a, b), max(a, b)) for a, b in tmimata})]
    if not lista:
        return []
    oles = unary_union(lista)
    if tomes:
        oles = oles.difference(unary_union([p.boundary for p in tomes]).buffer(ANOXI_EPIKALYPSIS, cap_style="flat"))
    if oria is not None:
        oles = oles.intersection(box(oria[0], -_EKTASI, oria[1], _EKTASI))
    enomenes = linemerge(MultiLineString(_grammes(oles))) if _grammes(oles) else oles
    apotelesma = []
    for g in _grammes(enomenes):
        syntetagmenes = [(round(x, AKRIVEIA) + 0.0, round(y, AKRIVEIA) + 0.0) for x, y in g.coords]
        if syntetagmenes[0] > syntetagmenes[-1]:
            syntetagmenes.reverse()
        g2 = LineString(syntetagmenes)
        if g2.length >= ELAXISTO_MIKOS:
            apotelesma.append(g2)
    return sorted(apotelesma, key=lambda g: (tuple(g.coords), g.length))


def grammes_piso(
    f: Any,
    stoixeia: Sequence[Any],
    location: tuple[float, float, float],
    n: tuple[float, float, float],
    vathos: float,
    tomes: Sequence[Polygon],
    oria: tuple[float, float] | None,
) -> list[LineString]:
    """Ορατές ακμές πίσω από το επίπεδο, μέσα στο βάθος, χωρίς επικάλυψη με τις γραμμές τομής (Φάση 1)."""
    if vathos <= 0 or not stoixeia:
        return []
    keimeno = svg_hlr(f, stoixeia, location, n, vathos)
    return katharisma(tmimata_provolis(keimeno), tomes, oria)


__all__ = ["LAYER", "grammes_piso", "katharisma", "svg_hlr", "tmimata_provolis"]
