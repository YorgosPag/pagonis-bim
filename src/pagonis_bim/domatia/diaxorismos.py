"""Γραμμές διαχωρισμού δωματίων από την κάτοψη DWG (ΔΩΜ-02, #264).

Όπως οι «Room Separation Lines» του Revit (IFC: `IfcVirtualElement` BOUNDARY): αόρατες γραμμές που κλείνουν ένα
δωμάτιο εκεί όπου το IFC δεν έχει τοίχο ή κούφωμα (ανοιχτή κουζίνα, πέρασμα χωρίς πόρτα, κενό στη γωνία του
κελύφους). **Όχι ψεύτικοι τοίχοι**: οι γραμμές είναι μόνο όρια χώρων.

Πού βρίσκονται: στις γραμμές της κάτοψης DXF (τοίχοι, κατωκάσια, πόρτες) που **δεν** καλύπτει ήδη το μοντέλο.
Κάθε γραμμή μείον τα στερεά του ορόφου (και τις γέφυρες) δίνει «κομμάτια»· κρατιούνται μόνο όσα:

1. έχουν λογικό μήκος (`ELAX_KOMMATI` … `MEGISTO_KOMMATI`) και το μέσο τους είναι μέσα στο κτίριο,
2. ακουμπούν και στα δύο άκρα σε στερεό ή σε άλλο κομμάτι (κλάδεμα «κρεμασμένων»: φύλλα πορτών, σύμβολα),
3. χωρίζουν πράγματι δύο διαφορετικούς χώρους: δοκιμαστικά σημεία κάθετα στο κομμάτι, ένα από κάθε πλευρά, σε
   διαφορετικό δωμάτιο (ή δωμάτιο / έξω). Ό,τι δεν χωρίζει τίποτα πέφτει· επανάληψη ως να σταθεροποιηθεί.

Τα κομμάτια μπαίνουν στα στερεά με ελάχιστο πάχος (`PACHOS`) και τα δωμάτια ξαναβγαίνουν με το `kleistes`.

Για δωμάτια με δύο ή περισσότερες ετικέτες (π.χ. ΣΑΛΟΝΙ / ΚΟΥΖΙΝΑ) δοκιμάζονται επιπλέον γραμμές της κάτοψης
(πάγκοι, όρια εμβαδών): μία γραμμή που κόβει το δωμάτιο σε δύο μέρη (≥ `ELAX_MEROS`), με ετικέτα το καθένα,
γίνεται γραμμή διαχωρισμού. Αλλιώς το δωμάτιο μένει ενιαίο με το σύνθετο όνομα (σημαία στον πίνακα).

Καθαρή γεωμετρία (shapely) + ανάγνωση DXF (ezdxf, μόνο ανάγνωση).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
from ezdxf.filemanagement import readfile
from shapely.geometry import LineString, Point

from ..symfiliosi.geometria import enosi, kommatia
from .perioxes import Domatio, Perigrammata, kleistes

STROSEIS_DIAXORISMOU = ("A-WALL", "A-WALL-INTR", "A-GLAZ-SILL", "A-DOOR")
STROSEIS_XORISMATOS = ("A-EQPM", "A-AREA-UNIT", "A-AREA-SEMI", "A-AREA-COMN", "A-FLOR-STRS")
ELAX_KOMMATI = 0.05  # m
MEGISTO_KOMMATI = 6.0  # m· μακρύτερο «άνοιγμα» = μάλλον γραμμή που περνά έξω από το κτίριο
ANOXI_STEREON = 0.02  # m· ό,τι απέχει τόσο από στερεό θεωρείται καλυμμένο
ANOXI_AKROU = 0.03  # m· άκρο «αγκυρωμένο» σε στερεό ή σε άλλο κομμάτι
PACHOS = 0.01  # m· μισό πάχος της γραμμής όταν μπαίνει στα στερεά
METATOPISEIS = (0.06, 0.15, 0.3, 0.5)  # m· δοκιμαστικά σημεία κάθετα στο κομμάτι
EPANALIPSEIS = 4
ELAX_MEROS = 2.0  # m²· ελάχιστο μέρος δωματίου όταν μια γραμμή το χωρίζει

EIDI_GRAMMON = ("LINE", "LWPOLYLINE")  # όσα διαβάζει το `diavase_tmimata`
EIDI_SXOLION = ("TEXT", "MTEXT", "DIMENSION", "LEADER", "MULTILEADER", "POINT")

Tmima = tuple[tuple[float, float], tuple[float, float]]


@dataclass
class GrammiDiaxorismou:
    """Μία γραμμή διαχωρισμού με τα δωμάτια που χωρίζει (ένα ή δύο· ένα = όριο προς έξω)."""

    orofos: str
    geom: Any  # LineString, συντεταγμένες κόσμου σε m
    domatia: list[Domatio] = field(default_factory=list)
    eidos: str = "άνοιγμα"  # «άνοιγμα» (κλείνει δωμάτιο) ή «διπλό» (χωρίζει δωμάτιο με δύο ετικέτες)
    strosi: str = ""  # στρώση της κάτοψης: γραμμή τοίχου δεν είναι πέρασμα (ADR-0008)· κενό = άγνωστη


@dataclass
class Diaxorismos:
    perigrammata: Perigrammata  # τα τελικά δωμάτια
    grammes: list[GrammiDiaxorismou]
    sterea: Any  # στερεά + γραμμές (με πάχος)


def diavase_tmimata(arxeio: Path, stroseis: Iterable[str]) -> list[tuple[str, Tmima]]:
    """(στρώση, ευθύγραμμο τμήμα) από LINE / LWPOLYLINE στις `stroseis` (μόνο ανάγνωση)."""
    sl = {s.casefold() for s in stroseis}
    ap: list[tuple[str, Tmima]] = []
    for e in readfile(str(arxeio)).modelspace():
        layer = str(e.dxf.layer)
        if layer.casefold() not in sl:
            continue
        t = e.dxftype()
        x: Any = e
        if t == "LINE":
            a, b = e.dxf.start, e.dxf.end
            sim = [(float(a[0]), float(a[1])), (float(b[0]), float(b[1]))]
        elif t == "LWPOLYLINE":
            sim = [(float(q[0]), float(q[1])) for q in x.get_points()]
            if x.closed and sim:
                sim.append(sim[0])
        else:
            continue
        ap += [(layer, (a, b)) for a, b in pairwise(sim) if a != b]
    return ap


def _exei_strosi(e: Any, sl: set[str], eide: set[str]) -> bool:
    """Στη στρώση το ίδιο, ή (για μπλοκ) κάτι από το περιεχόμενό του, όσο βαθιά κι αν είναι."""
    if str(e.dxf.layer).casefold() in sl:
        return True
    if e.dxftype() != "INSERT" or e.dxf.name in eide:
        return False
    eide.add(e.dxf.name)
    mplok = e.block()
    return mplok is not None and any(_exei_strosi(x, sl, eide) for x in mplok)


def den_diavastikan(arxeio: Path, stroseis: Iterable[str]) -> dict[str, int]:
    """Είδος → πλήθος για τις οντότητες στις `stroseis` που το `diavase_tmimata` δεν διαβάζει (μπλοκ, MLINE, τόξα…).
    Κείμενα και διαστάσεις δεν μετρούν."""
    sl = {s.casefold() for s in stroseis}
    ap: dict[str, int] = {}
    for e in readfile(str(arxeio)).modelspace():
        t = e.dxftype()
        if t not in (*EIDI_GRAMMON, *EIDI_SXOLION) and _exei_strosi(e, sl, set()):
            ap[t] = ap.get(t, 0) + 1
    return dict(sorted(ap.items()))


def _me_strosi(tmimata: Iterable[Tmima], stroseis: Sequence[str]) -> list[tuple[Tmima, str]]:
    tm = list(tmimata)
    if stroseis and len(stroseis) != len(tm):
        raise ValueError("μία στρώση ανά τμήμα της κάτοψης")
    return list(zip(tm, stroseis or [""] * len(tm), strict=True))


def _kommatia_grammon(tmimata: Iterable[tuple[Tmima, str]], empodia: Any) -> list[tuple[Any, str]]:
    ap = []
    for (a, b), strosi in tmimata:
        r = LineString([a, b]).difference(empodia)
        for q in getattr(r, "geoms", [r]) if not r.is_empty else []:
            if q.geom_type == "LineString" and ELAX_KOMMATI <= q.length <= MEGISTO_KOMMATI:
                ap.append((q, strosi))
    return ap


def plevres(q: Any, domatia: list[Domatio], stereo: Any) -> tuple[int | None, int | None]:
    """Οι δείκτες των δωματίων (ή None) δεξιά και αριστερά από το μέσο του κομματιού `q`."""
    c = np.asarray(q.interpolate(0.5, normalized=True).coords[0])
    a, b = np.asarray(q.coords[0]), np.asarray(q.coords[-1])
    u = (b - a) / float(np.linalg.norm(b - a))
    n = np.array([-u[1], u[0]])
    ap: list[int | None] = []
    for s in (1.0, -1.0):
        i: int | None = None
        for off in METATOPISEIS:
            p = Point(*(c + s * off * n))
            if stereo.covers(p):
                continue
            i = next((j for j, d in enumerate(domatia) if d.poly.covers(p)), None)
            break
        ap.append(i)
    return ap[0], ap[1]


def _kleidi_tmimatos(q: Any) -> tuple[float, float, float]:
    return (round(q.length, 3), round(q.bounds[0], 3), round(q.bounds[1], 3))


def _agkyromeno(p: Point, i: int, kom: list[Any], agkyra: Any) -> bool:
    return bool(agkyra.covers(p)) or any(j != i and kom[j].distance(p) < ANOXI_AKROU for j in range(len(kom)))


def _kladema(kom: list[Any], agkyra: Any) -> list[Any]:
    """Κρατά μόνο κομμάτια αγκυρωμένα και στα δύο άκρα (σε στερεό ή σε άλλο κομμάτι), ως να σταθεροποιηθεί."""
    while True:
        krata = [
            q
            for i, q in enumerate(kom)
            if _agkyromeno(Point(q.coords[0]), i, kom, agkyra) and _agkyromeno(Point(q.coords[-1]), i, kom, agkyra)
        ]
        if len(krata) == len(kom):
            return krata
        kom = krata


def me_grammes(sterea: Any, grammes: Iterable[Any]) -> Any:
    """Τα στερεά με τις γραμμές διαχωρισμού σε ελάχιστο πάχος (για το `kleistes`)."""
    return enosi([sterea, *[g.buffer(PACHOS, cap_style=2) for g in grammes]])


def _antistoixa(
    orofos: str, kom: list[Any], pr: Perigrammata, sx: Any, eidos: str, strosi: dict[int, str]
) -> list[GrammiDiaxorismou]:
    """`strosi`: id γραμμής → στρώση της κάτοψης."""
    ap = []
    for q in sorted(kom, key=lambda g: (round(g.bounds[0], 3), round(g.bounds[1], 3), round(g.length, 3))):
        s0, s1 = plevres(q, pr.domatia, sx)
        dom = [pr.domatia[i] for i in (s0, s1) if i is not None]
        ap.append(GrammiDiaxorismou(orofos, q, dom, eidos, strosi[id(q)]))
    return ap


def diaxorise(
    orofos: str,
    sterea: Any,
    *,
    toixoi: list[Any] | None,
    tmimata: Iterable[Tmima],
    stroseis: Sequence[str] = (),
    ktirio: Any = None,
) -> Diaxorismos:
    """Τα δωμάτια ενός ορόφου με τις γραμμές διαχωρισμού από τα `tmimata` της κάτοψης (`stroseis`: η στρώση του
    καθενός, με την ίδια σειρά)."""
    pr0 = kleistes(orofos, sterea, toixoi=toixoi)
    tm = _me_strosi(tmimata, stroseis)
    if not tm:
        return Diaxorismos(pr0, [], sterea)
    stereo_gefyron = enosi([sterea, *pr0.gefyres])
    me_strosi = _kommatia_grammon(tm, stereo_gefyron.buffer(ANOXI_STEREON))
    strosi = {id(q): s for q, s in me_strosi}
    kom = [q for q, _ in me_strosi]
    mesa = enosi([pr0.kelyfos, ktirio]).buffer(-0.05)
    kom = [q for q in kom if mesa.covers(q.interpolate(0.5, normalized=True))]
    kom = _kladema(kom, stereo_gefyron.buffer(ANOXI_AKROU))
    pr, sx = pr0, sterea
    for _ in range(EPANALIPSEIS):
        sx = me_grammes(sterea, kom)
        pr = kleistes(orofos, sx, toixoi=toixoi)
        krata = [q for q in kom if (lambda s: s[0] != s[1])(plevres(q, pr.domatia, sx))]
        if len(krata) == len(kom):
            break
        kom = krata
    else:
        sx = me_grammes(sterea, kom)
        pr = kleistes(orofos, sx, toixoi=toixoi)
    if not kom:
        return Diaxorismos(pr0, [], sterea)
    return Diaxorismos(pr, _antistoixa(orofos, kom, pr, sx, "άνοιγμα", strosi), sx)


def _etiketes_mesa(g: Any, etiketes: list[tuple[str, float, float]]) -> int:
    return sum(1 for _, x, y in etiketes if g.covers(Point(x, y)))


def xorise_dipla(
    dx: Diaxorismos,
    *,
    toixoi: list[Any] | None,
    tmimata: Iterable[Tmima],
    etiketes: list[tuple[str, float, float]],
    stroseis: Sequence[str] = (),
) -> Diaxorismos:
    """Δωμάτια με ≥ 2 ετικέτες: μία γραμμή των `tmimata` που τα κόβει σε δύο μέρη με ετικέτα το καθένα γίνεται
    γραμμή διαχωρισμού (η πιο κοντή από όσες κάνουν). Τα `dx.perigrammata` πρέπει να έχουν ήδη ετικέτες."""
    tm = _me_strosi(tmimata, stroseis)
    dipla = [d for d in dx.perigrammata.domatia if len(d.etiketes) > 1]
    if not tm or not dipla:
        return dx
    nees: list[Any] = []
    strosi = {id(g.geom): g.strosi for g in dx.grammes}
    for d in dipla:
        perioxi = d.poly.buffer(0.05)
        ypopsifia = []
        for (a, b), s in tm:
            g = LineString([a, b])
            if not g.intersects(d.poly):
                continue
            q = g.intersection(perioxi)
            if q.is_empty or q.geom_type != "LineString" or q.length < ELAX_KOMMATI:
                continue
            mere = sorted(kommatia(d.poly.difference(q.buffer(PACHOS, cap_style=2))), key=lambda p: -p.area)
            if (
                len(mere) >= 2
                and mere[1].area >= ELAX_MEROS
                and all(_etiketes_mesa(m, etiketes) >= 1 for m in mere[:2])
            ):
                ypopsifia.append(q)
                strosi[id(q)] = s
        if ypopsifia:
            nees.append(min(ypopsifia, key=_kleidi_tmimatos))
    if not nees:
        return dx
    orofos = dx.perigrammata.domatia[0].orofos
    palies = [g.geom for g in dx.grammes]
    sx = me_grammes(dx.sterea, nees)
    pr = kleistes(orofos, sx, toixoi=toixoi)
    return Diaxorismos(
        pr,
        _antistoixa(orofos, palies, pr, sx, "άνοιγμα", strosi) + _antistoixa(orofos, nees, pr, sx, "διπλό", strosi),
        sx,
    )
