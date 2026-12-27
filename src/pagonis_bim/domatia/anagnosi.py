# mypy: disallow-untyped-calls=False
"""Ανάγνωση του IFC (μόνο ανάγνωση) και των ετικετών της κάτοψης DXF για τα δωμάτια (ΔΩΜ-01, #262).

Από το IFC, σε μέτρα κόσμου (= συντεταγμένες DXF):

- **στερεά ανά όροφο**: τομή τοίχων / υποστυλωμάτων στα +1,10 από τη στάθμη του ορόφου (όπως η symfiliosi) και το
  αποτύπωμα (κυρτό περίβλημα) κάθε πόρτας / παραθύρου του ορόφου, ώστε τα κουφώματα να κλείνουν τα ανοίγματα του τοίχου.
  Το περίβλημα βγαίνει από το **πλέγμα** κάθε κουφώματος (ή των μερών του: κάσα, φύλλο, τζάμι· όχι ρολά), όχι από
  το ορθογώνιο περιβλήματος του σύνθετου στοιχείου (π.χ. «όλες οι πόρτες του ορόφου» σε ένα IfcDoor με μέρη).
  Κούφωμα με απίθανες διαστάσεις (πλάτος κάτοψης πάνω από `MEGISTO_PACHOS_KOUFOMATOS`)
  δεν μπαίνει ως περίβλημα αλλά ως τομή + αποτύπωμα, με αναφορά.
- **ακίνητα**: τα αποτυπώματα των υπαρχόντων IfcSpace ακινήτων (χωρίς `ObjectType`), για να ξέρει κάθε δωμάτιο σε ποιο
  ακίνητο ανήκει· μόνο ανάγνωση.
- **πλάκες**: αποτύπωμα και ύψη, για δάπεδο και οροφή κάθε δωματίου.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
from ezdxf.filemanagement import readfile
from shapely.geometry import MultiPoint

from ..plegma import plegmata
from ..symfiliosi.geometria import Plegma, apotyposa, enosi, orthogonio, tomi

YPSOS_TOMIS = 1.10  # τομή τοίχων από τη στάθμη του ορόφου (ίδια με την κάτοψη της symfiliosi)
METATOPISI_TOMIS = 0.0037  # λίγο πάνω από στρογγυλά ύψη, ώστε η τομή να μην πέφτει πάνω σε ακμή
YPSOS_PODIAS = 0.30  # m από τη στάθμη· τοίχος που υπάρχει εκεί μέσα σε άνοιγμα = ποδιά, όχι πέρασμα (χωρίς πηγή)
KOUFOMA_APO, KOUFOMA_EOS = 0.3, 2.0  # κούφωμα του ορόφου: τέμνει τη ζώνη [z+0,3, z+2,0]
MEGISTO_PACHOS_KOUFOMATOS = 0.6  # m· πιο «χοντρό» περίβλημα = σύνθετο στοιχείο ή ανοιχτό φύλλο → τομή + αποτύπωμα
STROSEIS_ONOMATON = ("A-AREA-IDEN",)  # ονόματα χώρων στις κατόψεις (ΣΑΛΟΝΙ, ΚΟΥΖΙΝΑ, ΔΩΜΑΤΙΟ…)

KLASEIS_TOIXON = ("IfcWall", "IfcColumn")
KLASEIS_KOUFOMATON = ("IfcDoor", "IfcWindow")
# μέρη σύνθετου κουφώματος που ορίζουν τη γραμμή του τοίχου (κάσα, φύλλο, τζάμι)· όχι ρολά, χερούλια, ποδιές
KLASEIS_MERON_KOUFOMATOS = ("IfcDoor", "IfcWindow", "IfcMember", "IfcPlate")


@dataclass
class Orofos:
    onoma: str
    z: float  # στάθμη (m, κόσμου)
    ontotita: Any = None


@dataclass
class Akinito:
    kodikos: str
    onoma: str | None
    orofos: str | None
    kato: Any


@dataclass
class Plaka:
    gid: str
    zmin: float
    zmax: float
    kato: Any


@dataclass
class DedomenaIfc:
    klimaka: float  # μονάδα μήκους του IFC σε m (χιλιοστά → 0,001)
    orofoi: list[Orofos]
    sterea: dict[str, Any]  # όροφος → ένωση τομών τοίχων / κολονών και περιβλημάτων κουφωμάτων
    akinita: list[Akinito]
    plakes: list[Plaka]
    anafores: list[str] = field(default_factory=list)
    toixoi: dict[str, list[Any]] = field(default_factory=dict)  # όροφος → τομή κάθε τοίχου χωριστά (για γέφυρες)
    portes: dict[str, list[Any]] = field(default_factory=dict)  # όροφος → περίβλημα κάτοψης κάθε IfcDoor (ΠΡΟΣΒ-01)
    xamila: dict[str, Any] = field(default_factory=dict)  # όροφος → τομή τοίχων / κολονών στο ύψος ποδιάς (ΠΡΟΣΒ-01)
    xoris_geometria: list[tuple[str, str | None]] = field(default_factory=list)  # IfcSpace ακινήτου: (όνομα, όροφος)


@dataclass
class Etiketa:
    keimeno: str
    x: float
    y: float
    strosi: str


def _orofos_tou(e: Any) -> str | None:
    s = uel.get_aggregate(e) or uel.get_container(e)
    while s is not None and not s.is_a("IfcBuildingStorey"):
        s = uel.get_aggregate(s)
    return str(s.Name) if s is not None else None


def orofoi_ifc(f: Any) -> list[Orofos]:
    """Οι όροφοι με τη στάθμη τους σε m (από την τοποθέτηση, αλλιώς το Elevation), από κάτω προς τα πάνω."""
    k = uun.calculate_unit_scale(f)
    ap = []
    for s in f.by_type("IfcBuildingStorey"):
        if s.ObjectPlacement is not None:
            z = float(upl.get_local_placement(s.ObjectPlacement)[2, 3]) * k
        else:
            z = float(s.Elevation or 0.0) * k
        ap.append(Orofos(str(s.Name), z, s))
    return sorted(ap, key=lambda o: (o.z, o.onoma))


def _zrange(p: Plegma) -> tuple[float, float]:
    return float(p[0][:, 2].min()), float(p[0][:, 2].max())


def _koufoma(mere: list[Plegma], h: float) -> tuple[Any, bool]:
    """Περίβλημα κάτοψης κουφώματος (όλων των μερών του)· (γεωμετρία, ύποπτο).

    Ύποπτο (πλάτος περιβλήματος πάνω από `MEGISTO_PACHOS_KOUFOMATOS`) → τομή στο h + αποτύπωμα κάθε μέρους."""
    hull = MultiPoint([tuple(v) for p in mere for v in p[0][:, :2]]).convex_hull
    _, platos, _ = orthogonio(hull)
    if platos <= MEGISTO_PACHOS_KOUFOMATOS:
        return hull, False
    return enosi([g for p in mere for g in (tomi(p, h), apotyposa(p))]), True


def monades_koufomaton(f: Any) -> list[tuple[Any, list[Any]]]:
    """Κάθε κούφωμα με τα στοιχεία που έχουν το σχήμα του: το ίδιο, αν έχει γεωμετρία· αλλιώς τα μέρη του
    (`KLASEIS_MERON_KOUFOMATOS`). Μέρη που είναι πόρτες / παράθυρα με δική τους γεωμετρία μετρούν χωριστά."""
    ap: list[tuple[Any, list[Any]]] = []
    for k in KLASEIS_KOUFOMATON:
        for e in f.by_type(k):
            if e.Representation is not None:
                ap.append((e, [e]))
                continue
            mere = [
                m
                for m in uel.get_decomposition(e)
                if m.Representation is not None
                and any(m.is_a(c) for c in KLASEIS_MERON_KOUFOMATOS)
                and not any(m.is_a(c) for c in KLASEIS_KOUFOMATON)
            ]
            if mere:
                ap.append((e, mere))
    return ap


def diavase_ifc(f: Any, *, nimata: int | None = None, ypsos_podias: float = YPSOS_PODIAS) -> DedomenaIfc:
    """Ό,τι χρειάζεται η εύρεση δωματίων από ανοιχτό IFC. Δεν αλλάζει το αρχείο."""
    klimaka = uun.calculate_unit_scale(f)
    orofoi = orofoi_ifc(f)
    toixoi = [e for k in KLASEIS_TOIXON for e in f.by_type(k)]
    monades = monades_koufomaton(f)
    xoroi_ola = [s for s in f.by_type("IfcSpace") if s.ObjectType is None]
    xoroi = [s for s in xoroi_ola if s.Representation is not None]
    plakes_e = list(f.by_type("IfcSlab"))
    mere = [m for _, ms in monades for m in ms]
    pl = plegmata(f, toixoi + mere + xoroi + plakes_e, nimata=nimata)
    anafores: list[str] = []

    kommatia_orofou: dict[str, list[Any]] = {o.onoma: [] for o in orofoi}
    toixoi_orofou: dict[str, list[Any]] = {o.onoma: [] for o in orofoi}
    portes_orofou: dict[str, list[Any]] = {o.onoma: [] for o in orofoi}
    xamila_orofou: dict[str, list[Any]] = {o.onoma: [] for o in orofoi}
    for e in toixoi:
        if e.id() not in pl:
            continue
        zmin, zmax = _zrange(pl[e.id()])
        for o in orofoi:
            h = o.z + YPSOS_TOMIS + METATOPISI_TOMIS
            if zmin < h < zmax:
                g = tomi(pl[e.id()], h)
                if not g.is_empty:
                    kommatia_orofou[o.onoma].append(g)
                    toixoi_orofou[o.onoma].append(g)
            h = o.z + ypsos_podias + METATOPISI_TOMIS
            if zmin < h < zmax:
                xamila_orofou[o.onoma].append(tomi(pl[e.id()], h))
    for e, ms in monades:
        pm = [pl[m.id()] for m in ms if m.id() in pl]
        if not pm:
            continue
        for o in orofoi:
            # μόνο τα μέρη που τέμνουν τη ζώνη του ορόφου
            po = [p for p in pm if _zrange(p)[0] < o.z + KOUFOMA_EOS and _zrange(p)[1] > o.z + KOUFOMA_APO]
            if po:
                g, ypopto = _koufoma(po, o.z + YPSOS_TOMIS + METATOPISI_TOMIS)
                if ypopto:
                    anafores.append(
                        f"DOM-KOUFOMA-SYNTHETO: {e.is_a()} {e.GlobalId} (όροφος {o.onoma}): περίβλημα κάτοψης πάνω από"
                        f" {MEGISTO_PACHOS_KOUFOMATOS} m· μπήκε ως τομή + αποτύπωμα"
                    )
                if not g.is_empty:
                    kommatia_orofou[o.onoma].append(g)
                    if e.is_a("IfcDoor"):
                        portes_orofou[o.onoma].append(g)
    sterea = {k: enosi(v) for k, v in kommatia_orofou.items()}

    akinita = []
    xoris_geometria = []
    for s in xoroi_ola:
        kato = apotyposa(pl[s.id()]) if s.id() in pl else None
        if kato is None or kato.is_empty:
            xoris_geometria.append((str(s.Name), _orofos_tou(s)))
            continue
        akinita.append(Akinito(str(s.Name), s.LongName, _orofos_tou(s), kato))

    plakes = []
    for e in plakes_e:
        if e.id() not in pl:
            continue
        zmin, zmax = _zrange(pl[e.id()])
        kato = apotyposa(pl[e.id()])
        if not kato.is_empty:
            plakes.append(Plaka(str(e.GlobalId), zmin, zmax, kato))
    xamila = {k: enosi(v) for k, v in xamila_orofou.items()}
    return DedomenaIfc(
        klimaka, orofoi, sterea, akinita, plakes, anafores, toixoi_orofou, portes_orofou, xamila, xoris_geometria
    )


def _keimeno(e: Any) -> str:
    s = e.plain_text() if e.dxftype() == "MTEXT" else str(e.dxf.text)
    return " ".join(str(s).split())


def _simeio(e: Any) -> tuple[float, float]:
    if e.dxftype() == "TEXT" and (e.dxf.halign or e.dxf.valign) and e.dxf.hasattr("align_point"):
        p = e.dxf.align_point
    else:
        p = e.dxf.insert
    return float(p[0]), float(p[1])


def diavase_etiketes(arxeio: Path, stroseis: Iterable[str] = STROSEIS_ONOMATON) -> list[Etiketa]:
    """Τα ονόματα χώρων (TEXT / MTEXT) της κάτοψης DXF, στις στρώσεις `stroseis` (μόνο ανάγνωση)."""
    doc = readfile(str(arxeio))
    sl = {s.casefold() for s in stroseis}
    ap = []
    for e in doc.modelspace().query("TEXT MTEXT"):
        if str(e.dxf.layer).casefold() not in sl:
            continue
        k = _keimeno(e)
        if k:
            x, y = _simeio(e)
            ap.append(Etiketa(k, x, y, str(e.dxf.layer)))
    return ap
