"""Ποιους χώρους συνδέει κάθε πόρτα ή άνοιγμα (ΠΡΟΣΒ-01, ADR-0008). Η ΜΙΑ συνάρτηση για το όνομα («Χωλ», `onomata`)
και για τον έλεγχο πρόσβασης (`prosvasi`).

Μια πόρτα συνδέει τον χώρο **μπροστά** και τον χώρο **πίσω** της: μια λωρίδα στο πλάτος της, κάθετα στον τοίχο, σε
βάθος `vathos` από κάθε παρειά της. Χώρος που είναι απλώς κοντά (γωνία, διπλανό δωμάτιο) δεν μετρά: πρέπει να πιάνει
τουλάχιστον `elax_epikalypsi` του πλάτους. Από όσους πιάνουν, μετρά ο πλησιέστερος στην πόρτα.

Πόρτα που δεν δείχνει καθαρά τις πλευρές της (περίβλημα σχεδόν τετράγωνο, π.χ. ανοιχτό φύλλο, ή ο ίδιος χώρος και
από τις δύο πλευρές, ή δύο χώροι που τη μοιράζονται εξίσου) είναι **ασαφής**: δεν συνδέει
τίποτα και ο έλεγχος το γράφει.

Καθαρή γεωμετρία (shapely), σε μέτρα· χωρίς IFC.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from shapely.geometry import Polygon

from ..symfiliosi.geometria import MITRE, kommatia
from .perioxes import Domatio

PORTA = "πόρτα"
ANOIGMA = "άνοιγμα"  # γέφυρα: κενό στον τοίχο χωρίς κούφωμα στο μοντέλο
GRAMMI = "γραμμή διαχωρισμού"  # δηλωμένο ανοιχτό πέρασμα (IfcVirtualElement BOUNDARY)
ANOXI_ISOPALIAS = 0.1  # μέρος του πλάτους· δύο χώροι με τόση ή μικρότερη διαφορά μοιράζονται την πόρτα
ANOXI_STEREOU = 0.02  # m· γραμμή πάνω στην παρειά μιας ποδιάς πατά στην ποδιά
ANOXI_VATHOUS = 0.05  # m· χώροι με τόση διαφορά απόστασης από την πόρτα είναι «το ίδιο κοντά»


@dataclass(frozen=True)
class ParametroiPerasmaton:
    """Παράμετροι με προεπιλογή (ΠΑΡ-01)· όλες χωρίς πηγή."""

    vathos: float = 0.35  # m· πόσο μακριά από την παρειά της πόρτας αρχίζει το πολύ ο χώρος (ένα πάχος τοίχου)
    elax_epikalypsi: float = 0.5  # μέρος του πλάτους της πόρτας που πρέπει να πιάνει ο χώρος (0 … 1)
    elax_platos: float = 0.60  # m· στενότερο άνοιγμα χωρίς κούφωμα δεν είναι πέρασμα
    logos_saforous: float = 1.5  # μήκος / πάχος περιβλήματος πόρτας· κάτω από αυτό η διεύθυνση είναι ασαφής
    kleisimo: float = 0.04  # m· κλείνει χαραμάδες ανάμεσα σε κάσα και φύλλο της ίδιας πόρτας

    def __post_init__(self) -> None:
        if not 0 < self.elax_epikalypsi <= 1:
            raise ValueError("η ελάχιστη επικάλυψη πόρτας–χώρου είναι μέρος του πλάτους: 0 < τιμή ≤ 1")
        if self.vathos <= 0 or self.elax_platos <= 0 or self.logos_saforous < 1 or self.kleisimo < 0:
            raise ValueError("παράμετροι περασμάτων: βάθος και πλάτος > 0, λόγος ≥ 1, κλείσιμο ≥ 0")


PROEPILOGI = ParametroiPerasmaton()


@dataclass
class Perasma:
    eidos: str
    plevres: tuple[Domatio | None, Domatio | None] = (None, None)  # None = κανένας χώρος του μοντέλου (έξω)
    asafes: bool = False
    konta: list[Domatio] = field(default_factory=list)  # μόνο στα ασαφή: χώροι που ίσως εξυπηρετεί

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


def _plevra(
    aksonas: tuple[np.ndarray, np.ndarray, float, float], s: float, domatia: list[Domatio], par: ParametroiPerasmaton
) -> tuple[Domatio | None, list[Domatio]]:
    """(χώρος, χώροι που τη μοιράζονται χωρίς να φτάνει κανείς) στην πλευρά `s` = ±1 της πόρτας."""
    c, u, L, t = aksonas
    n = np.array([-u[1], u[0]]) * s
    p, q = c + n * t / 2, c + n * (t / 2 + par.vathos)
    h = u * L / 2
    lorida = Polygon([tuple(p - h), tuple(p + h), tuple(q + h), tuple(q - h)])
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


def _porta(g: Any, domatia: list[Domatio], par: ParametroiPerasmaton) -> Perasma:
    ax = _aksones(g)
    if not ax or ax[0][2] < par.logos_saforous * ax[0][3]:
        return Perasma(PORTA, asafes=True, konta=[d for d in domatia if d.poly.distance(g) < par.vathos])
    (a, ma), (b, mb) = (_plevra(ax[0], s, domatia, par) for s in (1.0, -1.0))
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


def _anoigma(g: Any, domatia: list[Domatio], xamila: Any, par: ParametroiPerasmaton) -> Perasma | None:
    """Η γέφυρα έχει στερεό στα δύο άκρα της, άρα μόνο κάθετα στο άνοιγμα βρίσκονται δύο χώροι: όταν είναι πιο
    κοντή από το πάχος του τοίχου, η σωστή διεύθυνση είναι η δεύτερη."""
    konta: dict[int, Domatio] = {}
    for ax in _aksones(g):
        if _eleythero(ax, g, xamila) < par.elax_platos:
            continue
        (a, ma), (b, mb) = (_plevra(ax, s, domatia, par) for s in (1.0, -1.0))
        if a is not None and b is not None and a is not b:
            return Perasma(ANOIGMA, (a, b))
        if (a is not None or ma) and (b is not None or mb) and (ma or mb):
            konta |= {id(d): d for d in (a, b, *ma, *mb) if d is not None}
    return Perasma(ANOIGMA, asafes=True, konta=list(konta.values())) if konta else None


def _mikos_grammis(geom: Any, xamila: Any) -> float:
    """Το μεγαλύτερο κομμάτι γραμμής διαχωρισμού που δεν πατά σε στερεό χαμηλά."""
    if xamila is not None:
        geom = geom.difference(xamila.buffer(ANOXI_STEREOU))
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


def perasmata(
    domatia: list[Domatio],
    portes: Iterable[Any],
    anoigmata: Iterable[Any] = (),
    grammes: Iterable[Any] = (),
    *,
    xamila: Any = None,
    par: ParametroiPerasmaton = PROEPILOGI,
) -> list[Perasma]:
    """Τα περάσματα **ενός ορόφου**. `portes`: περιβλήματα κάτοψης των `IfcDoor`· `anoigmata`: γέφυρες των κενών χωρίς
    κούφωμα (`perioxes.gefyres`)· `grammes`: γραμμές διαχωρισμού με `.geom` και `.domatia`· `xamila`: στερεά
    κοντά στο δάπεδο: άνοιγμα με ποδιά δεν είναι πέρασμα."""
    ap = [_porta(q, domatia, par) for g in portes for q in _kommatia_portas(g, par)]
    ap += [p for g in anoigmata for p in [_anoigma(g, domatia, xamila, par)] if p is not None]
    ids = {id(d) for d in domatia}
    for gr in grammes:
        ds = [d for d in gr.domatia if id(d) in ids]
        if len(ds) == 2 and ds[0] is not ds[1] and _mikos_grammis(gr.geom, xamila) >= par.elax_platos:
            ap.append(Perasma(GRAMMI, (ds[0], ds[1])))
    return ap
