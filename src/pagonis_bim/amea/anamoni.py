"""Χώρος αναμονής ΑμεΑ (Κ-110): υπάρχει σε κάθε όροφο, χωρά το αμαξίδιο, και τίποτα δεν τον πιάνει.

Νόμος: ν. 5306/2026 άρθρο 223 §2 (ένας χώρος ανά όροφο, μία θέση κάτω από 200 άτομα, δύο πάνω από 200).
Διάσταση θέσης 0,80 × 1,30: εγκύκλιος ΥΠΕΚΑ οικ. 42382/16.7.2013 παρ. 2· ίδια στο ΦΕΚ Β΄ 2998/2020 άρθρο 6 §2.

Ο χώρος είναι `IfcSpace` με όνομα που ταιριάζει στο ``Parametroi.onoma``, ή ορθογώνιο δηλωμένο από τον χρήστη
(`Dilosi`) όσο το μοντέλο δεν έχει δικό του χώρο. Τρεις έλεγχοι:

- **θέση**: το ορθογώνιο της θέσης χωρά στο περίγραμμα, αφού αφαιρεθούν τοίχοι και κολόνες μαζί με τον σοβά τους·
- **εμπόδια**: κανένα δίκτυο, κουτί ή έπιπλο μέσα στον χώρο, πάνω από τη στρώση του δαπέδου, σε κανένα από τα IFC.
  Εξαίρεση: φωτιστικό ή ανιχνευτής καπνού στην οροφή·
- **πόρτες**: κανένα φύλλο, κλειστό ή στην τροχιά του, πάνω από τον χώρο. Άγνωστη φορά = ΔΕΝ ΕΛΕΓΧΘΗΚΕ.

Μόνο ανάγνωση. Όλα σε μέτρα.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as ue
import ifcopenshell.util.placement as up
import ifcopenshell.util.unit as uu
import numpy as np
from shapely import affinity
from shapely.geometry import MultiPoint, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from ..emvada.emporiko import tomi_plegmatos

SFALMA = "ΣΦΑΛΜΑ"
PROSOXI = "ΠΡΟΣΟΧΗ"
XORIS_ELEGXO = "ΔΕΝ ΕΛΕΓΧΘΗΚΕ"
STEREA = ("IfcWall", "IfcColumn", "IfcCurtainWall")
EMPODIA = ("IfcDistributionElement", "IfcFurnishingElement", "IfcTransportElement", "IfcBuildingElementProxy")


@dataclass(frozen=True)
class Parametroi:
    """Κάθε τιμή αλλάζει από την εντολή· η πηγή της γράφεται στην αναφορά (`PIGES`)."""

    platos: float = 0.80
    mikos: float = 1.30
    theseis: int = 1
    sovas: float = 0.02
    strosi_dapedou: float = 0.10
    ypsos_tomis: float = 1.0
    ypsos_dilosis: float = 2.85
    zoni_orofis: float = 0.40
    anoxi: float = 0.005
    onoma: str = r"(?i)αναμον\S*\s+αμεα"


PIGES = {
    "platos": "εγκύκλιος ΥΠΕΚΑ οικ. 42382/16.7.2013 παρ. 2· ΦΕΚ Β΄ 2998/2020 άρθρο 6 §2",
    "mikos": "εγκύκλιος ΥΠΕΚΑ οικ. 42382/16.7.2013 παρ. 2· ΦΕΚ Β΄ 2998/2020 άρθρο 6 §2",
    "theseis": "ν. 5306/2026 άρθρο 223 §2: μία κάτω από 200 άτομα στον όροφο, δύο πάνω από 200",
    "sovas": "χωρίς πηγή: επίχρισμα ανά όψη τοίχου, το ορίζει το έργο",
    "strosi_dapedou": "χωρίς πηγή: ύψος στρώσης δαπέδου όπου επιτρέπονται σωλήνες, το ορίζει το έργο",
    "ypsos_tomis": "χωρίς πηγή: ύψος πάνω από την πλάκα όπου κόβονται οι τοίχοι",
    "ypsos_dilosis": "χωρίς πηγή: ελεύθερο ύψος, μόνο για χώρο δηλωμένο με συντεταγμένες",
    "zoni_orofis": "χωρίς πηγή: πόσο κάτω από την οροφή φτάνει φωτιστικό ή ανιχνευτής καπνού που επιτρέπεται",
    "anoxi": "χωρίς πηγή: ανοχή γεωμετρίας, για στοιχείο που μόνο ακουμπά",
    "onoma": "Κ-110: όνομα χώρου «ΧΩΡΟΣ ΑΝΑΜΟΝΗΣ ΑμεΑ»",
}


@dataclass(frozen=True)
class Dilosi:
    """Χώρος που το μοντέλο δεν έχει ακόμη: όροφος και ορθογώνιο x0, y0, x1, y1."""

    orofos: str
    kouti: tuple[float, float, float, float]


@dataclass(frozen=True)
class Choros:
    orofos: str
    onoma: str
    pigi: str
    perigramma: Polygon
    z0: float
    z1: float


@dataclass(frozen=True)
class Evrima:
    varytita: str
    eidos: str
    orofos: str
    keimeno: str
    global_id: str | None = None
    arxeio: str | None = None


def _rythmiseis() -> Any:
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    return s


def _plegma(el: Any, s: Any) -> tuple[np.ndarray, np.ndarray] | None:
    if not getattr(el, "Representation", None):
        return None
    try:
        g: Any = ifcopenshell.geom.create_shape(s, el)
    except RuntimeError:
        return None
    v = np.array(g.geometry.verts).reshape(-1, 3)
    return (v, np.array(g.geometry.faces).reshape(-1, 3)) if len(v) else None


def _katopsi(v: np.ndarray, f: np.ndarray, z0: float, z1: float, paxos: float = 0.0) -> BaseGeometry:
    """Προβολή σε κάτοψη των τριγώνων που πέφτουν μέσα στο ύψος z0…z1. Με ``paxos`` μετρούν και τα κατακόρυφα
    τρίγωνα (σωλήνας χωρίς τάπες), που αλλιώς έχουν μηδενικό εμβαδό."""
    mesa = [t[:, :2] for t in (v[i] for i in f) if t[:, 2].max() > z0 and t[:, 2].min() < z1]
    if paxos:
        return unary_union([MultiPoint(t).convex_hull.buffer(paxos) for t in mesa])
    return unary_union([p for t in mesa if (p := Polygon(t)).area > 1e-9])


def _epitrepetai_orofi(el: Any, v: np.ndarray, c: Choros, par: Parametroi) -> bool:
    """Φωτιστικό (και ασφαλείας) ή ανιχνευτής καπνού, ολόκληρο κοντά στην οροφή του χώρου."""
    typos = getattr(ue.get_type(el), "PredefinedType", None) or getattr(el, "PredefinedType", None)
    eidos = el.is_a("IfcLightFixture") or (el.is_a("IfcSensor") and typos == "SMOKESENSOR")
    return bool(eidos and v[:, 2].min() >= c.z1 - par.zoni_orofis)


def _orofos(el: Any) -> Any:
    x = ue.get_container(el) or ue.get_aggregate(el)
    while x is not None and not x.is_a("IfcBuildingStorey"):
        x = ue.get_aggregate(x)
    return x


def choroi(f: Any, par: Parametroi, diloseis: Iterable[Dilosi] = ()) -> list[Choros]:
    s, out = _rythmiseis(), []
    for sp in f.by_type("IfcSpace"):
        onoma = " ".join(str(x) for x in (sp.LongName, sp.Name, sp.ObjectType) if x)
        if not re.search(par.onoma, onoma):
            continue
        p = _plegma(sp, s)
        if p is None:
            raise ValueError(f"ο χώρος αναμονής ΑμεΑ {sp.GlobalId} δεν έχει γεωμετρία")
        g = _katopsi(*p, -math.inf, math.inf)
        if not isinstance(g, Polygon) or g.is_empty:
            raise ValueError(f"ο χώρος αναμονής ΑμεΑ {sp.GlobalId} δεν έχει ένα ενιαίο περίγραμμα")
        st = _orofos(sp)
        out.append(
            Choros(st.Name if st else "", onoma, sp.GlobalId, g, float(p[0][:, 2].min()), float(p[0][:, 2].max()))
        )
    k = uu.calculate_unit_scale(f)
    orofoi = {st.Name: up.get_storey_elevation(st) * k for st in f.by_type("IfcBuildingStorey")}
    for d in diloseis:
        if d.orofos not in orofoi:
            raise ValueError(f"άγνωστος όροφος «{d.orofos}» στη δήλωση χώρου· υπάρχουν {sorted(orofoi)}")
        z = orofoi[d.orofos]
        out.append(Choros(d.orofos, "δηλωμένος χώρος", "δήλωση", box(*d.kouti), z, z + par.ypsos_dilosis))
    return out


def chora(diathesimo: BaseGeometry, a: float, b: float, theseis: int = 1) -> bool:
    """Χωρούν ``theseis`` ορθογώνια a × b, το ένα δίπλα στο άλλο ή στη σειρά; Ακριβές σε ορθογωνική κάτοψη."""
    if diathesimo.is_empty:
        return False
    r = np.array(diathesimo.minimum_rotated_rectangle.exterior.coords)
    gonia = math.degrees(math.atan2(*(r[1] - r[0])[::-1]))
    q = affinity.rotate(diathesimo, -gonia, origin=(0, 0)).buffer(1e-4)
    xy = [c for g in getattr(q, "geoms", [q]) for c in g.exterior.coords]
    for w, h in {(a * theseis, b), (b, a * theseis), (a, b * theseis), (b * theseis, a)}:
        for x in {v for c in xy for v in (c[0], c[0] - w)}:
            for y in {v for c in xy for v in (c[1], c[1] - h)}:
                if q.buffer(1e-4).covers(box(x, y, x + w, y + h)):
                    return True
    return False


def trochia(porta: Any, klimaka: float) -> tuple[BaseGeometry, bool]:
    """Η επιφάνεια που σαρώνουν τα φύλλα μιας πόρτας σε κάτοψη και αν η φορά είναι γνωστή. Άγνωστη: όλες οι πλευρές."""
    w = float(porta.OverallWidth or 0) * klimaka
    m = up.get_local_placement(porta.ObjectPlacement)
    typos = porta.OperationType or getattr(ue.get_type(porta), "OperationType", None) or ""

    def tomeas(x: float, r: float, fx: int, fy: int) -> Polygon:
        t = [i * math.pi / 24 for i in range(13)]
        k = [(x, 0.0), *((x + fx * r * math.cos(a), fy * r * math.sin(a)) for a in t)]
        return Polygon([tuple((m @ np.array([p / klimaka, q / klimaka, 0.0, 1.0]))[:2] * klimaka) for p, q in k])

    apla = {"SINGLE_SWING_LEFT": [(0.0, w, 1, 1)], "SINGLE_SWING_RIGHT": [(w, w, -1, 1)]}
    apla["DOUBLE_PANEL_SINGLE_SWING"] = [(0.0, w / 2, 1, 1), (w, w / 2, -1, 1)]
    if typos in apla:
        return unary_union([tomeas(*q) for q in apla[typos]]), True
    if typos.startswith("SLIDING") or w <= 0:
        return Polygon(), w > 0
    return unary_union([tomeas(x, w, fx, fy) for x, fx in ((0.0, 1), (w, -1)) for fy in (1, -1)]), False


def elegxos(
    arxitektoniko: Any,
    diktya: dict[str, Any],
    par: Parametroi | None = None,
    diloseis: Iterable[Dilosi] = (),
    orofoi: Iterable[str] = (),
) -> dict[str, Any]:
    """Ο πλήρης έλεγχος. ``diktya``: όνομα αρχείου → ανοιχτό IFC. ``orofoi``: όπου ο χώρος είναι υποχρεωτικός."""
    par = par or Parametroi()
    s, k = _rythmiseis(), uu.calculate_unit_scale(arxitektoniko)
    ch = choroi(arxitektoniko, par, diloseis)
    ev: list[Evrima] = []
    for o in orofoi:
        if not any(c.orofos == o for c in ch):
            ev.append(Evrima(SFALMA, "λείπει", o, "ο όροφος δεν έχει χώρο αναμονής ΑμεΑ"))
    sterea = [
        p for t in STEREA for e in arxitektoniko.by_type(t) for m in (e, *ue.get_parts(e)) if (p := _plegma(m, s))
    ]
    empodia = []  # κάθε στοιχείο μία φορά, μόνο όσα ακουμπούν το κουτί κάποιου χώρου
    for onoma, f in {"αρχιτεκτονικό": arxitektoniko, **diktya}.items() if ch else ():
        for e in (e for t in EMPODIA for e in f.by_type(t)):
            p = _plegma(e, s)
            if p is None and getattr(e, "Representation", None):
                keimeno = f"{e.is_a()} «{e.Name or ''}»: η γεωμετρία δεν διαβάστηκε"
                ev.append(Evrima(XORIS_ELEGXO, "εμπόδιο", "", keimeno, e.GlobalId, onoma))
            elif p is not None and any(_konta(p[0], c.perigramma, c) for c in ch):
                empodia.append((onoma, e, p))
    grammes: list[dict[str, Any]] = []
    for c in ch:
        zona = c.perigramma.buffer(0.5)
        toixoi = unary_union([tomi_plegmatos(*p, c.z0 + par.ypsos_tomis) for p in sterea if _konta(p[0], zona, c)])
        kath = c.perigramma.difference(toixoi.buffer(par.sovas, join_style="mitre"))
        ok = chora(kath, par.platos, par.mikos, par.theseis)
        x0, y0, x1, y1 = kath.bounds if not kath.is_empty else (0.0, 0.0, 0.0, 0.0)
        grammes.append(
            {"orofos": c.orofos, "pigi": c.pigi, "katharo": [round(x1 - x0, 3), round(y1 - y0, 3)], "chora": ok}
        )
        if not ok:
            ev.append(
                Evrima(
                    SFALMA,
                    "θέση",
                    c.orofos,
                    f"καθαρός χώρος {x1 - x0:.2f} × {y1 - y0:.2f} μ.: δεν χωρά "
                    f"{par.theseis} × ({par.platos:.2f} × {par.mikos:.2f}) μ.",
                    c.pigi,
                )
            )
        mesa, z_katw = c.perigramma.buffer(-par.anoxi), c.z0 + par.strosi_dapedou
        for onoma, e, p in empodia:
            if _epitrepetai_orofi(e, p[0], c, par):
                continue
            if _konta(p[0], mesa, c) and _katopsi(*p, z_katw, c.z1, 0.001).intersects(mesa):
                keimeno = f"{e.is_a()} «{e.Name or ''}» μέσα στον χώρο"
                ev.append(Evrima(SFALMA, "εμπόδιο", c.orofos, keimeno, e.GlobalId, onoma))
        for d in arxitektoniko.by_type("IfcDoor"):
            z = float(up.get_local_placement(d.ObjectPlacement)[2][3]) * k
            if not c.z0 - 0.3 < z < c.z1 - 0.3:
                continue
            g, gnosti = trochia(d, k)
            if g.intersects(mesa):
                ev.append(
                    Evrima(
                        SFALMA if gnosti else XORIS_ELEGXO,
                        "πόρτα",
                        c.orofos,
                        f"πόρτα «{d.Name or ''}»: "
                        + (
                            "το φύλλο ανοίγει πάνω στον χώρο" if gnosti else "άγνωστη φορά, μπορεί να ανοίγει στον χώρο"
                        ),
                        d.GlobalId,
                    )
                )
    if not ch:
        ev.append(Evrima(XORIS_ELEGXO, "λείπει", "", "δεν βρέθηκε κανένας χώρος αναμονής ΑμεΑ στο μοντέλο"))
    return {
        "parametroi": {n: {"timi": v, "pigi": PIGES[n]} for n, v in asdict(par).items()},
        "choroi": grammes,
        "evrimata": [asdict(e) for e in ev],
    }


def _konta(v: np.ndarray, zona: BaseGeometry, c: Choros) -> bool:
    """Γρήγορο φίλτρο κουτιού πριν από την ακριβή προβολή."""
    a, b = v.min(0), v.max(0)
    x0, y0, x1, y1 = zona.bounds
    return bool(a[0] <= x1 and b[0] >= x0 and a[1] <= y1 and b[1] >= y0 and a[2] < c.z1 and b[2] > c.z0)
