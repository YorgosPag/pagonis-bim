"""Έλεγχοι ενός σώματος για την πύλη (ADR-0029): ανοιχτό ή ανάποδο στερεό, λοξός κατακόρυφος σωλήνας."""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray
from shapely import MultiLineString, unary_union
from shapely.geometry import GeometryCollection
from shapely.ops import polygonize

Fl = NDArray[np.float64]
Plegma = tuple[Fl, NDArray[np.int64]]


def tomi(plegma: Plegma, z: float, kouti: Any = None) -> Any:
    """Οριζόντια τομή κλειστού πλέγματος. Με `kouti` χωρίζει μόνο ό,τι περνά από μέσα του."""
    v, t = plegma
    d = v[:, 2] - z
    d = np.where(np.abs(d) < 1e-9, 1e-9, d)
    pano = d[t] > 0
    tr = t[pano.any(1) & ~pano.all(1)]
    if not len(tr):
        return GeometryCollection()
    dt, p = d[tr], v[tr][:, :, :2]
    pano = dt > 0
    mono = np.where(pano.sum(1) == 1, pano.argmax(1), (~pano).argmax(1))
    i = np.arange(len(tr))

    def simeio(k: Any) -> Any:
        return p[i, mono] + (p[i, k] - p[i, mono]) * (dt[i, mono] / (dt[i, mono] - dt[i, k]))[:, None]

    a, b, an = simeio((mono + 1) % 3), simeio((mono + 2) % 3), pano[i, mono][:, None]
    s, e = np.where(an, a, b), np.where(an, b, a)
    m = np.abs(s - e).max(1) > 1e-7
    s, e = s[m].round(6), e[m].round(6)
    if not len(s):
        return GeometryCollection()
    k, oria = np.ones(len(s), bool), []
    if kouti is not None:
        x0, y0, x1, y1 = kouti.bounds
        lo, hi = np.minimum(s, e), np.maximum(s, e)
        k = (lo[:, 0] <= x1) & (hi[:, 0] >= x0) & (lo[:, 1] <= y1) & (hi[:, 1] >= y0)
        oria = [kouti.exterior]
    grammes = unary_union([MultiLineString(list(zip(s[k].tolist(), e[k].tolist(), strict=True))), *oria])
    if kouti is not None:
        grammes = grammes.intersection(kouti)
    mesa = []
    for pol in polygonize(grammes):
        q = np.array(pol.representative_point().coords[0])
        u, w = s - q, e - q
        strofes = np.arctan2(u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0], (u * w).sum(1)).sum() / (2 * np.pi)
        if abs(strofes) > 0.5:
            mesa.append(pol)
    return unary_union(mesa)


def anoixto_mikos(plegma: Plegma, anoxi: float) -> tuple[float, list[float]]:
    """Συνολικό μήκος ακμών που δεν κλείνουν και το κουτί τους. Ακμή που κλείνει με μικρότερες ακμές δεν μετρά."""
    v, t = plegma
    _, protes, thesi = np.unique(np.round(v / anoxi).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    tr, w = thesi.ravel()[t], v[protes]
    tr = tr[(tr[:, 0] != tr[:, 1]) & (tr[:, 1] != tr[:, 2]) & (tr[:, 0] != tr[:, 2])]
    akmes = np.vstack([tr[:, [0, 1]], tr[:, [1, 2]], tr[:, [2, 0]]])
    fora = np.where(akmes[:, 0] < akmes[:, 1], 1.0, -1.0)
    k, i = np.unique(np.sort(akmes, axis=1), axis=0, return_inverse=True)
    net = np.bincount(i.ravel(), fora, len(k)).round()
    k, net = k[net != 0], net[net != 0]
    p, q = w[k[:, 0]], w[k[:, 1]]
    synolo, simeia = 0.0, []
    for a in range(len(k)):
        mikos = float(np.linalg.norm(q[a] - p[a]))
        if mikos < 2 * anoxi:
            continue
        d = (q[a] - p[a]) / mikos
        tp, tq = (p - p[a]) @ d, (q - p[a]) @ d
        eks = np.maximum(
            np.linalg.norm(p - p[a] - tp[:, None] * d, axis=1), np.linalg.norm(q - p[a] - tq[:, None] * d, axis=1)
        )
        g = (eks < 3 * anoxi) & (np.maximum(tp, tq) > anoxi) & (np.minimum(tp, tq) < mikos - anoxi)
        lo, hi = np.clip(np.minimum(tp, tq)[g], 0, mikos), np.clip(np.maximum(tp, tq)[g], 0, mikos)
        oria = np.unique(np.r_[0.0, mikos, lo, hi])
        mesi, kommati = (oria[1:] + oria[:-1]) / 2, np.diff(oria)
        isozygio = ((lo[None] < mesi[:, None]) & (hi[None] > mesi[:, None])) @ (net[g] * np.sign(tq - tp)[g])
        x = float(kommati[(np.abs(isozygio) > 0.5) & (kommati > 3 * anoxi)].sum())
        if x > 0:
            synolo += x
            simeia += [p[a], q[a]]
    if not simeia:
        return 0.0, []
    m = np.array(simeia)
    return synolo, [round(float(x), 3) for x in (*m.min(0), *m.max(0))]


def anoixta_kelyfi(plegma: Plegma, anoxi: float) -> list[Fl]:
    """Τα κουτιά όσων συνεχόμενων κελυφών του σώματος έχουν ακμές που δεν κλείνουν."""
    v, t = plegma
    _, thesi = np.unique(np.round(v / anoxi).astype(np.int64), axis=0, return_inverse=True)
    tr = thesi.ravel()[t]
    kelyfos = np.arange(int(tr.max(initial=-1)) + 1)
    while True:  # κάθε κορυφή παίρνει τον μικρότερο αριθμό που φτάνει ως αυτήν
        neo = kelyfos.copy()
        for k in range(3):
            np.minimum.at(neo, tr[:, k], kelyfos[tr].min(axis=1))
        neo = neo[neo]
        if np.array_equal(neo, kelyfos):
            break
        kelyfos = neo
    r = []
    for k in np.unique(kelyfos[tr[:, 0]]):
        x = t[kelyfos[tr[:, 0]] == k]
        if anoixto_mikos((v, x), anoxi)[0] > 0:
            r.append(np.concatenate([v[x].min(axis=(0, 1)), v[x].max(axis=(0, 1))]))
    return r


def idio_plegma(a: Plegma, b: Plegma, anoxi: float) -> bool:
    """Τα ίδια τρίγωνα, με όποια σειρά κι αν γράφτηκαν."""
    if a[1].shape != b[1].shape:
        return False
    x, y = (np.round(v[t].mean(axis=1) / anoxi) for v, t in (a, b))
    return bool(np.abs(x[np.lexsort(x.T)] - y[np.lexsort(y.T)]).max(initial=0) <= 1)


def prosimos_ogkos(plegma: Plegma) -> float:
    v, t = plegma
    w = v - v.mean(0)
    return float(np.einsum("ij,ij->i", w[t[:, 0]], np.cross(w[t[:, 1]], w[t[:, 2]])).sum()) / 6.0


def loxos(plegma: Plegma, kouti: Fl, metatopisi_m: float, diatomi: float) -> dict[str, Any] | None:
    """Τι διαφέρει καθ' ύψος, ή None όταν ο σωλήνας είναι κατακόρυφος με σταθερή διατομή."""
    h = float(kouti[5] - kouti[2])
    t = [tomi(plegma, float(kouti[2]) + h * k) for k in (0.02, 0.25, 0.5, 0.75, 0.98)]
    if any(s.is_empty for s in t):
        raise ValueError("κενή τομή σωλήνα")
    kentra = np.array([[s.centroid.x, s.centroid.y] for s in t])
    akra, emvada = np.array([s.bounds for s in t]), np.array([s.area for s in t])
    met = max(float(np.linalg.norm(kentra - kentra[0], axis=1).max()), float(np.abs(akra - akra[0]).max()))
    dia = float(np.ptp(emvada) / emvada.max())
    if met <= metatopisi_m and dia <= diatomi:
        return None
    kato, pano = ([round(float(x), 3) for x in s.bounds] for s in (t[0], t[-1]))
    return {"metatopisi_m": round(met, 4), "diafora_diatomis": round(dia, 3), "kato": kato, "pano": pano}
