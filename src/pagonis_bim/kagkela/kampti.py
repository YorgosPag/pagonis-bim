"""ΚΑΤ-01 Κ2β (#151): κοπή «κάμπτης» οριζόντιας ράβδου (σχήμα Γ ή Π, ένα συνεκτικό κομμάτι) σε σκέλη.

Η κάτοψη του κομματιού είναι η ένωση (``unary_union``) των προβολών των τριγώνων. Τα σκέλη βρίσκονται ως ζεύγη
παράλληλων πλευρών του εξωτερικού περιγράμματος (±1°) σε απόσταση ίση με το πλάτος διατομής (±2 χιλ.)· άξονας
κάθε σκέλους είναι η μεσοπαράλληλη, κορυφές οι τομές διαδοχικών αξόνων. Σε κάθε κορυφή το πλέγμα κόβεται με
**κατακόρυφο επίπεδο στη διχοτόμο** (ίδιος τύπος κάθετου με τη ``_gonia``: ``n = (a − b) / |a − b|``) και η τομή
κλείνει με τριγωνοποίηση, ώστε κάθε σκέλος να μένει κλειστό στερεό. Ό,τι δεν αναλύεται σε σκέλη (τόξο, καμπύλη)
ΔΕΝ κόβεται ποτέ: επιστρέφεται ο κωδικός της αιτίας και η ράβδος μένει όπως είναι.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, MultiLineString, Polygon
from shapely.ops import polygonize, unary_union

PARALLILIA_SIN = math.sin(math.radians(1.0))  # ±1° για «παράλληλες» πλευρές
ANOXI_PLATOUS_M = 0.002  # απόσταση ζεύγους = πλάτος διατομής ±2 χιλ.
GONIA_SIN_MIN = 0.5  # γωνία μεταξύ σκελών 30°–150° (όπως στη _gonia)
ELAXISTO_SKELOS_M = 0.01  # κανένα σκέλος δεν κονταίνει κάτω από 1 εκ.
KAMPTI_PLATOS_M = 0.10  # ΚΑΤ-01 Κ2α: οριζόντια ράβδος με πλάτος κάτοψης > 10 εκ. είναι καμπτή (Γ, Π, τόξο)
_EPS = 1e-9
_KLEIDI_M = 1e-7

KAMPYLI = "KAG-RAVDOS-KAMPYLI"
GONIA_EKTOS = "KAG-GONIA-EKTOS"
SYGKROUSI = "GONIA-SYGKROUSI"


@dataclass
class Skelos:
    """Ένα σκέλος της κομμένης ράβδου: κορυφές κόσμου (μέτρα) και τρίγωνα (δείκτες από 0)."""

    simeia: NDArray[np.float64]
    tri: NDArray[np.int64]


@dataclass
class _Zeugos:
    shmeio: NDArray[np.float64]  # σημείο του άξονα
    dieuthynsi: NDArray[np.float64]  # μοναδιαίο διάνυσμα
    mikos: float  # μήκος της μικρότερης από τις δύο πλευρές
    kentro: NDArray[np.float64]  # μέσο της επικάλυψης των δύο πλευρών, πάνω στον άξονα


def _koryfes(poly: Polygon) -> NDArray[np.float64]:
    return np.asarray(poly.simplify(1e-4, preserve_topology=True).exterior.coords, dtype=np.float64)[:-1]


def _zeugi(k: NDArray[np.float64]) -> tuple[list[_Zeugos], float] | None:
    n = len(k)
    akmes = [(k[i], k[(i + 1) % n]) for i in range(n)]
    d = [b - a for a, b in akmes]
    mik = [float(np.hypot(*x)) for x in d]
    u = [x / m if m > 0 else x for x, m in zip(d, mik, strict=True)]
    ypopsifia: list[tuple[int, int, float, float, float]] = []
    for i in range(n):
        for j in range(i + 1, n):
            if abs(float(u[i][0] * u[j][1] - u[i][1] * u[j][0])) > PARALLILIA_SIN or float(u[i] @ u[j]) >= 0:
                continue
            kath = np.array([-u[i][1], u[i][0]])
            apostasi = abs(float((akmes[j][0] - akmes[i][0]) @ kath))
            s0 = (akmes[j][0] - akmes[i][0]) @ u[i]
            s1 = (akmes[j][1] - akmes[i][0]) @ u[i]
            epikalypsi = min(mik[i], max(s0, s1)) - max(0.0, min(s0, s1))
            if apostasi > 1e-4 and epikalypsi > apostasi:
                ypopsifia.append((i, j, apostasi, epikalypsi, 0.5 * (max(0.0, min(s0, s1)) + min(mik[i], max(s0, s1)))))
    if not ypopsifia:
        return None
    w = min(y[2] for y in ypopsifia)
    zeugi: list[_Zeugos] = []
    for i, j, ap, _, smesi in sorted(ypopsifia):
        if abs(ap - w) > ANOXI_PLATOUS_M:
            continue
        kath = np.array([-u[i][1], u[i][0]])
        mesi = akmes[i][0] + 0.5 * float((akmes[j][0] - akmes[i][0]) @ kath) * kath
        kentro = mesi - float((mesi - akmes[i][0]) @ u[i]) * u[i] + smesi * u[i]
        zeugi.append(_Zeugos(mesi, u[i], min(mik[i], mik[j]), kentro))
    return zeugi, w


def _tomi_aksonon(a: _Zeugos, b: _Zeugos) -> NDArray[np.float64] | None:
    det = float(a.dieuthynsi[0] * b.dieuthynsi[1] - a.dieuthynsi[1] * b.dieuthynsi[0])
    if abs(det) < 1e-6:
        return None
    t, _ = np.linalg.solve(np.column_stack([a.dieuthynsi, -b.dieuthynsi]), b.shmeio - a.shmeio)
    return np.asarray(a.shmeio + t * a.dieuthynsi, dtype=np.float64)


def _alysida(zeugi: list[_Zeugos], poly: Polygon) -> tuple[list[_Zeugos], list[NDArray[np.float64]]] | None:
    """Σκέλη με τη σειρά τους στη ράβδο και οι κορυφές ανάμεσά τους· None αν δεν σχηματίζουν απλή αλυσίδα."""
    n = len(zeugi)
    geitones: dict[int, list[tuple[int, NDArray[np.float64]]]] = {i: [] for i in range(n)}
    gia_poly = poly.buffer(1e-3)
    for i in range(n):
        for j in range(i + 1, n):
            p = _tomi_aksonon(zeugi[i], zeugi[j])
            if p is not None and gia_poly.contains(LineString([p, p + 1e-9]).centroid):
                geitones[i].append((j, p))
                geitones[j].append((i, p))
    if any(len(g) > 2 for g in geitones.values()):
        return None
    akra = sorted((i for i in range(n) if len(geitones[i]) <= 1), key=lambda i: tuple(zeugi[i].shmeio))
    if n == 1 or len(akra) != 2 or sum(len(g) for g in geitones.values()) != 2 * (n - 1):
        return None
    seira = [akra[0]]
    koryfes: list[NDArray[np.float64]] = []
    while len(seira) < n:
        epomeno = [(j, p) for j, p in geitones[seira[-1]] if j not in seira]
        if len(epomeno) != 1:
            return None
        seira.append(epomeno[0][0])
        koryfes.append(epomeno[0][1])
    return [zeugi[i] for i in seira], koryfes


def _kovei(
    tri_pts: list[NDArray[np.float64]], v: NDArray[np.float64], n: NDArray[np.float64], pleyra: float
) -> tuple[list[NDArray[np.float64]], list[tuple[NDArray[np.float64], NDArray[np.float64]]]]:
    """Κρατά το μέρος με ``pleyra * ((p − v)·n) ≥ 0``· επιστρέφει τρίγωνα και τα τμήματα της τομής."""
    nea: list[NDArray[np.float64]] = []
    tmimata: list[tuple[NDArray[np.float64], NDArray[np.float64]]] = []
    n3 = np.array([n[0], n[1], 0.0])
    v3 = np.array([v[0], v[1], 0.0])
    for t in tri_pts:
        d = pleyra * ((t - v3) @ n3)
        d = np.where(np.abs(d) < _EPS, 0.0, d)
        if (d >= 0).all():
            nea.append(t)
            e = [t[i] for i in range(3) if d[i] == 0.0]
            if len(e) == 2 and (d == 0.0).sum() == 2:
                tmimata.append((e[0], e[1]))
            continue
        if (d <= 0).all():
            continue
        poly: list[NDArray[np.float64]] = []
        for i in range(3):
            a, b, da, db = t[i], t[(i + 1) % 3], d[i], d[(i + 1) % 3]
            if da >= 0:
                poly.append(a)
            if (da > 0 and db < 0) or (da < 0 and db > 0):
                poly.append(a + (b - a) * (da / (da - db)))
        for k in range(1, len(poly) - 1):
            nea.append(np.array([poly[0], poly[k], poly[k + 1]]))
        epi = [p for p in poly if abs(pleyra * float((p - v3) @ n3)) < _EPS]
        if len(epi) == 2:
            tmimata.append((epi[0], epi[1]))
    return nea, tmimata


def _kleidi(p: NDArray[np.float64]) -> tuple[int, int, int]:
    x, y, z = np.round(p / _KLEIDI_M).astype(np.int64)
    return (int(x), int(y), int(z))


def _kapaki(
    tmimata: list[tuple[NDArray[np.float64], NDArray[np.float64]]],
    v: NDArray[np.float64],
    n: NDArray[np.float64],
    eksw: float,
) -> list[NDArray[np.float64]] | None:
    """Τριγωνοποίηση της τομής στο κατακόρυφο επίπεδο, με φορά προς τα έξω (``eksw`` = ±1 κατά τον n)."""
    if not tmimata:
        return None
    ex = np.array([-n[1], n[0], 0.0])
    v3 = np.array([v[0], v[1], 0.0])

    def se2d(p: NDArray[np.float64]) -> tuple[float, float]:
        return (round(float((p - v3) @ ex), 9), round(float(p[2]), 9))

    grammes = [LineString([se2d(a), se2d(b)]) for a, b in tmimata if se2d(a) != se2d(b)]
    polys = list(polygonize(unary_union(MultiLineString(grammes))))
    if not polys:
        return None
    apo2d = {se2d(p): p for a, b in tmimata for p in (a, b)}
    kapakia: list[NDArray[np.float64]] = []
    n3 = np.array([n[0], n[1], 0.0])
    for pg in polys:
        for tr in constrained_delaunay_triangles(pg).geoms:
            xs = list(tr.exterior.coords)[:3]
            if not all((round(x, 9), round(y, 9)) in apo2d for x, y in xs):
                return None
            t3 = np.array([apo2d[(round(x, 9), round(y, 9))] for x, y in xs])
            if float(np.cross(t3[1] - t3[0], t3[2] - t3[0]) @ n3) * eksw < 0:
                t3 = t3[[0, 2, 1]]
            kapakia.append(t3)
    return kapakia


def _plegma(trigona: list[NDArray[np.float64]]) -> Skelos:
    deiktes: dict[tuple[int, int, int], int] = {}
    simeia: list[NDArray[np.float64]] = []
    tri: list[list[int]] = []
    for t in trigona:
        ids: list[int] = []
        for p in t:
            k = _kleidi(p)
            if k not in deiktes:
                deiktes[k] = len(simeia)
                simeia.append(p)
            ids.append(deiktes[k])
        if len(set(ids)) == 3:
            tri.append(ids)
    return Skelos(np.array(simeia, dtype=np.float64), np.array(tri, dtype=np.int64))


def kopse(simeia: NDArray[np.float64], tri: NDArray[np.int64]) -> list[Skelos] | str:
    """Κόβει την κάμπτη ράβδο (συντεταγμένες κόσμου, μέτρα) σε σκέλη· αλλιώς επιστρέφει τον κωδικό αιτίας."""
    t_xy = simeia[tri][:, :, :2]
    pgs = [Polygon(x) for x in t_xy if Polygon(x).area > 1e-12]
    if not pgs:
        return KAMPYLI
    kato = unary_union(pgs).buffer(1e-6).buffer(-1e-6)
    if not isinstance(kato, Polygon) or len(kato.interiors) != 0:
        return KAMPYLI
    k = _koryfes(kato)
    ez = _zeugi(k)
    if ez is None or len(ez[0]) < 2:
        return KAMPYLI
    zeugi, platos = ez
    ar = _alysida(zeugi, kato)
    if ar is None:
        return KAMPYLI
    skele, koryfes = ar
    gonies: list[tuple[NDArray[np.float64], NDArray[np.float64]]] = []
    for i, p in enumerate(koryfes):
        a = skele[i].dieuthynsi if float(skele[i].dieuthynsi @ (p - skele[i].kentro)) >= 0 else -skele[i].dieuthynsi
        b = skele[i + 1].dieuthynsi
        b = b if float(b @ (p - skele[i + 1].kentro)) >= 0 else -b
        if abs(float(a[0] * b[1] - a[1] * b[0])) < GONIA_SIN_MIN:
            return GONIA_EKTOS
        gonies.append((p, (a - b) / float(np.linalg.norm(a - b))))
    # μήκος κάθε σκέλους ανάμεσα στις κορυφές του· πολύ κοντό → σύγκρουση φάλτσων
    s_all = (k - skele[0].shmeio) @ skele[0].dieuthynsi
    if len(skele) == 2 and (float(np.ptp(s_all)) < ELAXISTO_SKELOS_M or platos <= 0):
        return SYGKROUSI
    for i in range(1, len(skele) - 1):
        if float(np.linalg.norm(koryfes[i] - koryfes[i - 1])) < ELAXISTO_SKELOS_M:
            return SYGKROUSI
    arxika = [simeia[t] for t in tri]
    apotelesma: list[Skelos] = []
    for i in range(len(skele)):
        # σκέλος i: θετική πλευρά της κορυφής i−1 και αρνητική της κορυφής i
        epipeda = [(kor, pl) for kor, pl in ((i - 1, +1.0), (i, -1.0)) if 0 <= kor < len(gonies)]
        trigona = arxika
        for kor, pleyra in epipeda:
            trigona, _ = _kovei(trigona, gonies[kor][0], gonies[kor][1], pleyra)
        nea = list(trigona)
        for kor, pleyra in epipeda:
            v, n = gonies[kor]
            kap = _kapaki(_tmimata_epipedou(trigona, v, n), v, n, -pleyra)
            if kap is None:
                return KAMPYLI
            nea += kap
        apotelesma.append(_plegma(nea))
    return apotelesma


def _tmimata_epipedou(
    trigona: list[NDArray[np.float64]], v: NDArray[np.float64], n: NDArray[np.float64]
) -> list[tuple[NDArray[np.float64], NDArray[np.float64]]]:
    n3 = np.array([n[0], n[1], 0.0])
    v3 = np.array([v[0], v[1], 0.0])
    tm: list[tuple[NDArray[np.float64], NDArray[np.float64]]] = []
    for t in trigona:
        d = np.abs((t - v3) @ n3)
        epi = [t[i] for i in range(3) if d[i] < 1e-7]
        if len(epi) == 2:
            tm.append((epi[0], epi[1]))
    return tm
