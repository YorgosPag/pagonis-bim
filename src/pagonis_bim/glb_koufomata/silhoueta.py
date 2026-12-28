"""Ελαφρύ σχήμα ενός κομματιού κουφώματος: η σιλουέτα του στο επίπεδό του, με τις τρύπες της, και με το πάχος του.

Η ένωση των τριγώνων γίνεται με το GEOS (shapely) σε πλέγμα ακριβείας, ώστε να κλείνει πάντα. Το αποτέλεσμα γίνεται δεκτό
μόνο αν περάσει όλους τους ελέγχους (ίδιο κουτί, ίδια σιλουέτα, απόκλιση επιφάνειας, κλειστό στερεό). Αλλιώς ο λόγος
επιστρέφεται και το κομμάτι μένει αναλυτικό.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import shapely
from numpy.typing import NDArray

from ..apoklisi.apoklisi import apostasi_apo_trigona, deigmata

VIMA_M = 0.02  # δείγματα στην επιφάνεια του ελαφριού, για την απόκλιση

Simeia = NDArray[np.float64]
Trigona = NDArray[np.int64]


@dataclass(frozen=True)
class Parametroi:
    """ΠΑΡ-01. Μήκη σε μέτρα. Χωρίς πηγή προτύπου: όρια εικόνας, ελεγμένα σε πραγματικά κουφώματα."""

    elaxista_trigona: int = 200  # κομμάτι με λιγότερα μένει όπως είναι
    akriveia_m: float = 0.0001  # πλέγμα της ένωσης πολυγώνων
    kleisimo_m: float = 0.003  # σχισμές και προεξοχές ως το διπλάσιο πλάτος φεύγουν
    aplopoiisi_m: float = 0.001  # απόκλιση του περιγράμματος
    trypa_m2: float = 0.0025  # μικρότερη τρύπα κλείνει
    kouti_m: float = 0.001  # ίδιο κουτί ανά στοιχείο
    silhoueta: float = 0.01  # διαφορά σιλουέτας προς το εμβαδόν της
    apoklisi_m: float = 0.03  # πόσο απέχει το ελαφρύ από το αναλυτικό· πιάνει τα καμπύλα και τα γωνιακά


@dataclass(frozen=True)
class Elafry:
    """Το ελαφρύ σχήμα και πόσο διαφέρει, ή ο λόγος που δεν έγινε δεκτό."""

    simeia: Simeia | None
    trigona: Trigona | None
    logos: str | None
    silhoueta: float = 0.0
    apoklisi_m: float = 0.0


def _oxi(logos: str, silhoueta: float = 0.0, apoklisi_m: float = 0.0) -> Elafry:
    return Elafry(None, None, logos, silhoueta, apoklisi_m)


def _kathetos(tri: Simeia) -> Simeia | None:
    """Η κατεύθυνση του πάχους: από τις κατευθύνσεις των επίπεδων όψεων, εκείνη με τη μικρότερη έκταση."""
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    emvado = np.linalg.norm(n, axis=1)
    n, emvado = n[emvado > 1e-12], emvado[emvado > 1e-12]
    if not len(n):
        return None
    n = n / np.linalg.norm(n, axis=1)[:, None]
    # ίδια κατεύθυνση = ίδιος άξονας, ανεξάρτητα από φορά
    prosimo = np.where(np.abs(n) > 1e-6, np.sign(n), 0)
    proto = np.take_along_axis(prosimo, np.argmax(prosimo != 0, axis=1)[:, None], axis=1)
    kleidi, thesi = np.unique(np.round(n * proto, 3), axis=0, return_inverse=True)
    varos = np.bincount(thesi.reshape(-1), weights=emvado)
    simeia = tri.reshape(-1, 3)
    kalytero: tuple[float, Simeia] | None = None
    for i in np.argsort(-varos)[:12]:
        if varos[i] < 0.02 * varos.sum():
            break
        a = kleidi[i] / np.linalg.norm(kleidi[i])
        v = simeia @ a
        ektasi = float(v.max() - v.min())
        if kalytero is None or ektasi < kalytero[0] - 1e-6:
            kalytero = (ektasi, a)
    return None if kalytero is None else kalytero[1]


def _vasi(a: Simeia) -> tuple[Simeia, Simeia]:
    """Δύο άξονες του επιπέδου ώστε u × v = a."""
    voithos = np.array([0.0, 1.0, 0.0]) if abs(a[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = np.cross(voithos, a)
    u /= np.linalg.norm(u)
    return u, np.cross(a, u)


def _katharo(g: Any, p: Parametroi) -> list[Any]:
    """Χωρίς σχισμές, σκαλοπατάκια και μικρές τρύπες: τα πολύγωνα που μένουν."""
    k = p.kleisimo_m
    g = g.buffer(k, join_style="mitre").buffer(-2 * k, join_style="mitre").buffer(k, join_style="mitre")
    g = shapely.set_precision(g.simplify(p.aplopoiisi_m), p.akriveia_m)
    meri = [m for m in shapely.get_parts(g) if m.geom_type == "Polygon" and m.area > p.trypa_m2 / 10]
    return [
        shapely.Polygon(m.exterior, [r for r in m.interiors if shapely.Polygon(r).area >= p.trypa_m2]) for m in meri
    ]


def _me_paxos(meri: list[Any], z0: float, z1: float) -> tuple[Simeia, Trigona]:
    """Κλειστό στερεό (u, v, a) από πολύγωνα: δύο όψεις και οι πλευρές, με τις καθέτους προς τα έξω."""
    simeia: list[Simeia] = []
    trigona: list[Trigona] = []
    arxi = 0
    for m in meri:
        m = shapely.geometry.polygon.orient(m)  # έξω αριστερόστροφα, τρύπες δεξιόστροφα
        daktylioi = [np.asarray(r.coords)[:-1] for r in (m.exterior, *m.interiors)]
        xy = np.vstack(daktylioi)
        n = len(xy)
        thesi = {(float(x), float(y)): i for i, (x, y) in enumerate(xy)}
        opseis = []
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(m)):
            c = np.asarray(shapely.geometry.polygon.orient(t).exterior.coords)[:3]
            opseis.append([thesi[float(x), float(y)] for x, y in c])
        pano = np.asarray(opseis, dtype=np.int64)
        plevres, i0 = [], 0
        for d in daktylioi:
            i = np.arange(len(d)) + i0
            j = np.roll(i, -1)
            plevres += [np.stack([i, j, j + n], axis=1), np.stack([i, j + n, i + n], axis=1)]
            i0 += len(d)
        simeia += [np.column_stack([xy, np.full(n, z0)]), np.column_stack([xy, np.full(n, z1)])]
        trigona += [x + arxi for x in (pano[:, [0, 2, 1]], pano + n, *plevres)]
        arxi += 2 * n
    return np.vstack(simeia), np.vstack(trigona)


def _kleisto(tri: Trigona) -> bool:
    """Κάθε ακμή ακριβώς δύο φορές, μία ανά φορά."""
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    _, fores = np.unique(e, axis=0, return_counts=True)
    return bool((fores == 1).all()) and {(int(a), int(b)) for a, b in e} == {(int(b), int(a)) for a, b in e}


def elafry(simeia: Simeia, trigona: Trigona, p: Parametroi | None = None) -> Elafry:
    """Το ελαφρύ σχήμα ενός κομματιού (σημεία σε μέτρα). `logos` ≠ None σημαίνει ότι μένει το αναλυτικό."""
    p = p or Parametroi()
    kentro = (simeia.min(0) + simeia.max(0)) / 2
    q = np.asarray(simeia, dtype=np.float64) - kentro
    tri = q[trigona]
    a = _kathetos(tri)
    if a is None:
        return _oxi("χωρίς επιφάνεια")
    u, v = _vasi(a)
    uv = np.stack([tri @ u, tri @ v], axis=-1)
    olokliri = shapely.union_all(
        shapely.polygons(uv[shapely.area(shapely.polygons(uv)) > 1e-10]), grid_size=p.akriveia_m
    )
    if olokliri.is_empty:
        return _oxi("άδεια σιλουέτα")
    meri = _katharo(olokliri, p)
    if not meri:
        return _oxi("η σιλουέτα δεν έκλεισε")
    diafora = float(shapely.union_all(meri).symmetric_difference(olokliri).area / olokliri.area)
    if diafora > p.silhoueta:
        return _oxi("άλλη σιλουέτα", diafora)
    z = q @ a
    s, t = _me_paxos(meri, float(z.min()), float(z.max()))
    if not _kleisto(t):
        return _oxi("όχι κλειστό στερεό", diafora)
    if len(t) >= len(trigona):
        return _oxi("δεν γίνεται ελαφρύτερο", diafora)
    s = s[:, [0]] * u + s[:, [1]] * v + s[:, [2]] * a
    if max(np.abs(s.min(0) - q.min(0)).max(), np.abs(s.max(0) - q.max(0)).max()) > p.kouti_m:
        return _oxi("άλλο κουτί", diafora)
    apoklisi = float(apostasi_apo_trigona(deigmata(s[t], VIMA_M), tri).max())
    if apoklisi > p.apoklisi_m:
        return _oxi("απέχει από το αναλυτικό", diafora, apoklisi)
    return Elafry(s + kentro, t, None, diafora, apoklisi)
