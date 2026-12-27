"""Ποιους χώρους συνδέει κάθε πόρτα ή άνοιγμα (ΠΡΟΣΒ-01, ADR-0008). Η ΜΙΑ συνάρτηση για το όνομα («Χωλ», `onomata`)
και για τον έλεγχο πρόσβασης (`prosvasi`).

Μια πόρτα συνδέει τον χώρο **μπροστά** και τον χώρο **πίσω** της: μια λωρίδα στο πλάτος της, κάθετα στον τοίχο, σε
βάθος `vathos` από κάθε παρειά της. Χώρος που είναι απλώς κοντά (γωνία, διπλανό δωμάτιο) δεν μετρά: πρέπει να πιάνει
τουλάχιστον `elax_epikalypsi` του πλάτους, χωρίς στερεό ανάμεσα. Από όσους πιάνουν, μετρά ο πλησιέστερος στην πόρτα.

Πόρτα που δεν δείχνει καθαρά τις πλευρές της (περίβλημα σχεδόν τετράγωνο, π.χ. ανοιχτό φύλλο, ή ο ίδιος χώρος και
από τις δύο πλευρές, ή δύο χώροι που τη μοιράζονται εξίσου) είναι **ασαφής**: δεν συνδέει
τίποτα και ο έλεγχος το γράφει.

Καθαρή γεωμετρία (shapely), σε μέτρα· χωρίς IFC.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

import numpy as np
from shapely.geometry import LineString, Polygon

from ..symfiliosi.geometria import MITRE, enosi, kommatia
from .grammes_dxf import ANOXI_KAMPYLIS
from .lekseis import YGRA, YPNOS, thelei_toixo
from .perioxes import Domatio

PORTA = "πόρτα"
ANOIGMA = "άνοιγμα"  # γέφυρα: κενό στον τοίχο χωρίς κούφωμα στο μοντέλο
GRAMMI = "γραμμή διαχωρισμού"  # ανοιχτό πέρασμα από στρώση πόρτας, πάγκου ή σκάλας (`stroseis_perasmatos`)
DXF_TOIXOS = "γραμμή χωρίς πέρασμα"  # η κάτοψη δείχνει τοίχο, υαλοστάσιο ή όριο που το IFC δεν έχει: δεν συνδέει
STROSI_PORTAS = "A-DOOR"
STROSI_YALOSTASIOU = "A-GLAZ-SILL"
ANOXI_ISOPALIAS = 0.1  # μέρος του πλάτους· δύο χώροι με τόση ή μικρότερη διαφορά μοιράζονται την πόρτα
ANOXI_STEREOU = 0.02  # m· γραμμή πάνω στην παρειά μιας ποδιάς πατά στην ποδιά
ELAX_STEREO = 1e-4  # m²· μικρότερο κομμάτι στερεού είναι στρογγύλευση
ANOXI_VATHOUS = 0.05  # m· χώροι με τόση διαφορά απόστασης από την πόρτα είναι «το ίδιο κοντά»


@dataclass(frozen=True)
class ParametroiPerasmaton:
    """Παράμετροι με προεπιλογή (ΠΑΡ-01)· όλες χωρίς πηγή."""

    vathos: float = 0.35  # m· πόσο μακριά από την παρειά της πόρτας αρχίζει το πολύ ο χώρος (ένα πάχος τοίχου)
    elax_epikalypsi: float = 0.5  # μέρος του πλάτους της πόρτας που πρέπει να πιάνει ο χώρος (0 … 1)
    elax_akalypto: float = 1.0  # m²· κομμάτι ακινήτου χωρίς χώρο, από τόσο και πάνω, γράφεται ανέλεγκτο
    oxi_diadromi: tuple[str, ...] = (*YPNOS, *YGRA)  # «δεν περνάς από μέσα»: ονόματα χώρων (απόφαση έργου, ADR-0008)
    elax_platos: float = 0.60  # m· στενότερο άνοιγμα χωρίς κούφωμα δεν είναι πέρασμα
    # στρώσεις της κάτοψης όπου μια γραμμή διαχωρισμού είναι ανοιχτό πέρασμα· κάθε άλλη (τοίχος, υαλοστάσιο, όριο
    # εμβαδού, άγνωστη) δεν συνδέει χώρους
    stroseis_perasmatos: tuple[str, ...] = (STROSI_PORTAS, "A-EQPM", "A-FLOR-STRS")
    # m· πόσο έξω από την παρειά του IFC, κάθετα στον τοίχο, μπορεί να είναι η γραμμή του στην κάτοψη (σοβάς, πάχος)
    anoxi_toixou: float = 0.10
    anoxi_kampylis: float = ANOXI_KAMPYLIS  # m· απόκλιση των τμημάτων από μια καμπύλη της κάτοψης
    logos_saforous: float = 1.5  # μήκος / πάχος περιβλήματος πόρτας· κάτω από αυτό η διεύθυνση είναι ασαφής
    kleisimo: float = 0.04  # m· κλείνει χαραμάδες ανάμεσα σε κάσα και φύλλο της ίδιας πόρτας

    def __post_init__(self) -> None:
        for onoma, timi in vars(self).items():
            if isinstance(timi, float) and not math.isfinite(timi):
                raise ValueError(f"παράμετρος περασμάτων {onoma}: θέλει πεπερασμένο αριθμό, όχι «{timi}»")
        if not 0 < self.elax_epikalypsi <= 1:
            raise ValueError("η ελάχιστη επικάλυψη πόρτας–χώρου είναι μέρος του πλάτους: 0 < τιμή ≤ 1")
        if (
            self.vathos <= 0
            or self.elax_akalypto <= 0
            or self.elax_platos <= 0
            or self.logos_saforous < 1
            or self.kleisimo < 0
        ):
            raise ValueError("παράμετροι περασμάτων: βάθος, πλάτος και ακάλυπτο > 0, λόγος ≥ 1, κλείσιμο ≥ 0")
        if self.anoxi_toixou < 0:
            raise ValueError(f"η ανοχή τοίχου δεν γίνεται αρνητική: {self.anoxi_toixou}")
        if self.anoxi_kampylis <= 0:
            raise ValueError(f"η ανοχή καμπύλης πρέπει να είναι πάνω από 0: {self.anoxi_kampylis}")


PROEPILOGI = ParametroiPerasmaton()


@dataclass
class Perasma:
    eidos: str
    plevres: tuple[Domatio | None, Domatio | None] = (None, None)  # None = κανένας χώρος του μοντέλου (έξω)
    asafes: bool = False
    konta: list[Domatio] = field(default_factory=list)  # μόνο στα ασαφή: χώροι που ίσως εξυπηρετεί
    strosi: str = ""  # μόνο στις γραμμές: η στρώση της κάτοψης

    def xoroi(self) -> list[Domatio]:
        return self.konta if self.asafes else [d for d in self.plevres if d is not None]


def _aksones(g: Any) -> list[tuple[np.ndarray, np.ndarray, float, float]]:
    """(κέντρο, διεύθυνση, μήκος, πάχος) του ελάχιστου ορθογωνίου, πρώτα κατά τη μεγάλη πλευρά του."""
    r = g.minimum_rotated_rectangle
    if r.geom_type != "Polygon" or r.area <= 0:
        return []
    c = np.asarray(r.exterior.coords)[:4]
    a, b = c[1] - c[0], c[2] - c[1]
    la, lb = float(np.hypot(*a)), float(np.hypot(*b))
    k = c.mean(axis=0)
    return sorted([(k, a / la, la, lb), (k, b / lb, lb, la)], key=lambda x: -x[2])


def _platos(diastimata: list[tuple[float, float]]) -> float:
    """Μήκος της ένωσης διαστημάτων."""
    synolo, telos = 0.0, -np.inf
    for a, b in sorted(diastimata):
        if b > telos:
            synolo += b - max(a, telos)
            telos = b
    return float(synolo)


def _orthogonio(p: np.ndarray, u: np.ndarray, n: np.ndarray, a: float, b: float, v0: float, v1: float) -> Polygon:
    """Ορθογώνιο από `a` ως `b` κατά το u και από `v0` ως `v1` κατά το n, με αρχή το p."""
    return Polygon([tuple(p + u * x + n * v) for x, v in ((a, v0), (b, v0), (b, v1), (a, v1))])


def _skia(lorida: Any, sterea: Any, p: np.ndarray, u: np.ndarray, n: np.ndarray, vathos: float) -> list[Any]:
    """Ό,τι κρύβει ένα στερεό μέσα στη λωρίδα: από την παρειά του και πέρα δεν περνάς. Χωρισμένο κατά μήκος της πόρτας
    στις κορυφές του στερεού, ώστε ένα στερεό στην άκρη να μην κλείνει όλο το πλάτος."""
    mesa = [k for k in kommatia(lorida.intersection(sterea)) if k.area > ELAX_STEREO]
    simeia = sorted({round(float((np.asarray(x) - p) @ u), 4) for k in mesa for x in k.exterior.coords})
    ap = []
    for a, b in pairwise(simeia):
        if b - a <= 1e-3:
            continue
        # λίγο στενότερη φέτα: ένα στερεό που τελειώνει στην κορυφή δεν ανήκει στη διπλανή
        feta = _orthogonio(p, u, n, a + 1e-4, b - 1e-4, 0.0, vathos)
        vathi = [
            float(((np.asarray(k.exterior.coords) - p) @ n).min()) for m in mesa for k in kommatia(feta.intersection(m))
        ]
        if vathi:
            ap.append(_orthogonio(p, u, n, a, b, max(min(vathi), 0.0), vathos))
    return ap


def _plevra(
    aksonas: tuple[np.ndarray, np.ndarray, float, float],
    s: float,
    domatia: list[Domatio],
    sterea: Any,
    par: ParametroiPerasmaton,
) -> tuple[Domatio | None, list[Domatio]]:
    """(χώρος, χώροι που τη μοιράζονται χωρίς να φτάνει κανείς) στην πλευρά `s` = ±1 της πόρτας."""
    c, u, L, t = aksonas
    n = np.array([-u[1], u[0]]) * s
    p = c + n * t / 2
    lorida: Any = _orthogonio(p, u, n, -L / 2, L / 2, 0.0, par.vathos)
    if sterea is not None:
        lorida = lorida.difference(enosi(_skia(lorida, sterea, p, u, n, par.vathos)))
    vrethikan: list[tuple[float, float, Domatio]] = []  # (απόσταση, μέρος του πλάτους, χώρος)
    for d in domatia:
        mere = [np.asarray(k.exterior.coords) - c for k in kommatia(lorida.intersection(d.poly)) if k.area > 1e-6]
        if mere:
            platos = _platos([(float((m @ u).min()), float((m @ u).max())) for m in mere])
            vrethikan.append((min(float((m @ n).min()) for m in mere), platos / L, d))
    arketa = [x for x in vrethikan if x[1] >= par.elax_epikalypsi - 1e-6]
    if arketa:
        kontinoteri = min(x[0] for x in arketa)
        proto = max((x for x in arketa if x[0] <= kontinoteri + ANOXI_VATHOUS), key=lambda x: x[1])
        isopala = [
            x for x in vrethikan if x[0] <= proto[0] + ANOXI_VATHOUS and x[1] >= proto[1] - ANOXI_ISOPALIAS - 1e-6
        ]
        return (None, [x[2] for x in isopala]) if len(isopala) > 1 else (proto[2], [])
    if sum(x[1] for x in vrethikan) >= par.elax_epikalypsi:
        return None, [x[2] for x in vrethikan]
    return None, []


def _porta(g: Any, domatia: list[Domatio], sterea: Any, par: ParametroiPerasmaton) -> Perasma:
    ax = _aksones(g)
    if not ax or ax[0][2] < par.logos_saforous * ax[0][3]:
        return Perasma(PORTA, asafes=True, konta=[d for d in domatia if d.poly.distance(g) < par.vathos])
    (a, ma), (b, mb) = (_plevra(ax[0], s, domatia, sterea, par) for s in (1.0, -1.0))
    if ma or mb or (a is not None and a is b):
        konta = {id(d): d for d in (a, b, *ma, *mb) if d is not None}
        return Perasma(PORTA, asafes=True, konta=list(konta.values()))
    return Perasma(PORTA, (a, b))


def _eleythero(ax: tuple[np.ndarray, np.ndarray, float, float], g: Any, xamila: Any) -> float:
    """Το μεγαλύτερο συνεχόμενο πλάτος του ανοίγματος `g` χωρίς στερεό χαμηλά (ποδιά, πεζούλι)."""
    c, u, L, _ = ax
    telos, kalytero = -L / 2, 0.0
    empodia = kommatia(xamila.intersection(g)) if xamila is not None else []
    provoles = [(np.asarray(q.exterior.coords) - c) @ u for q in empodia if q.area > 1e-6]
    for a, b in sorted((float(p.min()), float(p.max())) for p in provoles):
        kalytero = max(kalytero, a - telos)
        telos = max(telos, b)
    return max(kalytero, L / 2 - telos)


def _anoigma(
    g: Any, domatia: list[Domatio], xamila: Any, sterea: Any, toixoi_dxf: Any, par: ParametroiPerasmaton
) -> Perasma | None:
    """Η γέφυρα έχει στερεό στα δύο άκρα της, άρα μόνο κάθετα στο άνοιγμα βρίσκονται δύο χώροι: όταν είναι πιο
    κοντή από το πάχος του τοίχου, η σωστή διεύθυνση είναι η δεύτερη. Όπου η κάτοψη δείχνει τοίχο κατά μήκος του
    ανοίγματος, έως `anoxi_toixou` έξω από τις παρειές του, λείπει τοίχος από το IFC και δεν είναι πέρασμα."""
    konta: dict[int, Domatio] = {}
    for ax in _aksones(g):
        if _eleythero(ax, g, xamila) < par.elax_platos:
            continue
        (a, ma), (b, mb) = (_plevra(ax, s, domatia, sterea, par) for s in (1.0, -1.0))
        if a is not None and b is not None and a is not b:
            c, u, L, t = ax
            v = t / 2 + par.anoxi_toixou
            zoni = _orthogonio(c, u, np.array([-u[1], u[0]]), -L / 2, L / 2, -v, v)
            toixos = _eleythero(ax, zoni, toixoi_dxf) < par.elax_platos
            return Perasma(DXF_TOIXOS if toixos else ANOIGMA, (a, b))
        if (a is not None or ma) and (b is not None or mb) and (ma or mb):
            konta |= {id(d): d for d in (a, b, *ma, *mb) if d is not None}
    return Perasma(ANOIGMA, asafes=True, konta=list(konta.values())) if konta else None


def thesi_portas(g: Any, vathos: float, par: ParametroiPerasmaton) -> list[Any]:
    """Το πλάτος κάθε πόρτας του `g`, απλωμένο κατά `vathos` κάθετα και από τις δύο μεριές."""
    ap = []
    for q in _kommatia_portas(g, par):
        for c, u, L, t in _aksones(q)[:1]:
            v = t / 2 + vathos
            ap.append(_orthogonio(c, u, np.array([-u[1], u[0]]), -L / 2, L / 2, -v, v))
    return ap


def _syndeei(gr: Any, ds: list[Domatio], par: ParametroiPerasmaton) -> bool:
    """Η γραμμή είναι ανοιχτό πέρασμα; Μόνο από στρώση πόρτας, ή από πάγκο / σκάλα ανάμεσα σε χώρους που μπορεί να
    είναι ενιαίοι (όχι υγρός χώρος, υπνοδωμάτιο ή κοινόχρηστος: εκεί λείπει τοίχος)."""
    if not einai_perasmatos(gr.strosi, par):
        return False
    return gr.strosi.casefold() == STROSI_PORTAS.casefold() or not any(
        thelei_toixo(d.etiketes, d.akinito is None) for d in ds
    )


def _mikos_grammis(geom: Any, *empodia: Any) -> float:
    """Το μεγαλύτερο κομμάτι γραμμής διαχωρισμού που δεν πατά σε στερεό χαμηλά (ούτε σε άλλο εμπόδιο)."""
    for x in empodia:
        if x is not None:
            geom = geom.difference(x.buffer(ANOXI_STEREOU))
    return max((float(q.length) for q in getattr(geom, "geoms", [geom])), default=0.0)


def _kommatia_portas(g: Any, par: ParametroiPerasmaton) -> list[Any]:
    """Σύνθετο κούφωμα (π.χ. όλες οι πόρτες του ορόφου σε ένα IfcDoor) → ένα κομμάτι ανά πόρτα."""
    mere = kommatia(g)
    if len(mere) < 2:
        return mere
    r = par.kleisimo
    mere = kommatia(g.buffer(r, join_style=MITRE).buffer(-r, join_style=MITRE))
    megala = [q for q in mere if any(ax[2] >= par.elax_platos for ax in _aksones(q))]
    return megala or mere


def einai_perasmatos(strosi: str, par: ParametroiPerasmaton) -> bool:
    """Στρώση της κάτοψης όπου μια γραμμή μπορεί να είναι ανοιχτό πέρασμα (πόρτα, πάγκος, σκάλα)· αλλιώς τοίχος."""
    return strosi.casefold() in {x.casefold() for x in par.stroseis_perasmatos}


def grammes_toixon(tmimata: Iterable[tuple[str, Any]], par: ParametroiPerasmaton = PROEPILOGI) -> Any:
    """Οι γραμμές τοίχου ή υαλοστασίου της κάτοψης με μικρό πάχος, από (στρώση, τμήμα) των στρώσεων διαχωρισμού."""
    g = [LineString(t).buffer(ANOXI_STEREOU) for s, t in tmimata if not einai_perasmatos(s, par)]
    return enosi(g) if g else None


def perasmata(
    domatia: list[Domatio],
    portes: Iterable[Any],
    anoigmata: Iterable[Any] = (),
    grammes: Iterable[Any] = (),
    *,
    xamila: Any = None,
    sterea: Any = None,
    toixoi_dxf: Any = None,
    par: ParametroiPerasmaton = PROEPILOGI,
) -> list[Perasma]:
    """Τα περάσματα **ενός ορόφου**. `portes`: περιβλήματα κάτοψης των `IfcDoor`· `anoigmata`: γέφυρες των κενών χωρίς
    κούφωμα (`perioxes.gefyres`)· `grammes`: γραμμές διαχωρισμού με `.geom`, `.domatia` και `.strosi`· `xamila`: στερεά
    κοντά στο δάπεδο: άνοιγμα με ποδιά δεν είναι πέρασμα· `sterea`: τοίχοι, κολόνες και κουφώματα στην τομή:
    πόρτα με στερεό πίσω της δεν είναι πέρασμα· `toixoi_dxf`: οι γραμμές τοίχου της κάτοψης (`grammes_toixon`)."""
    portes = list(portes)
    if sterea is not None and portes:  # οι ίδιες οι πόρτες (και διπλή πόρτα στο ίδιο άνοιγμα) δεν εμποδίζουν
        sterea = sterea.difference(enosi(portes).buffer(ANOXI_STEREOU))
    ap = [_porta(q, domatia, sterea, par) for g in portes for q in _kommatia_portas(g, par)]
    ap += [p for g in anoigmata for p in [_anoigma(g, domatia, xamila, sterea, toixoi_dxf, par)] if p is not None]
    ids = {id(d) for d in domatia}
    zevgi = []
    for gr in grammes:
        ds = [d for d in gr.domatia if id(d) in ids]
        if len(ds) == 2 and ds[0] is not ds[1]:
            zevgi.append((gr, ds, _syndeei(gr, ds, par)))
    # πόρτα και τοίχος πάνω στην ίδια γραμμή: κερδίζει ο τοίχος
    kleistes = [gr.geom for gr, _, syndeei in zevgi if not syndeei]
    empodia = enosi([g.buffer(ANOXI_STEREOU) for g in kleistes]) if kleistes else None
    for gr, ds, syndeei in zevgi:
        if _mikos_grammis(gr.geom, xamila, empodia if syndeei else None) >= par.elax_platos:
            ap.append(Perasma(GRAMMI if syndeei else DXF_TOIXOS, (ds[0], ds[1]), strosi=gr.strosi))
    return ap
