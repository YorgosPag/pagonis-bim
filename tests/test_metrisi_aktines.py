"""Οι ακτίνες της μέτρησης κατά ομάδες δίνουν ό,τι δίνει μία μία σειρά, bit προς bit (#752)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from pagonis_bim.epikalypseis import metrisi


def _seira(tr: Any, px: Any, y: float) -> tuple[Any, Any]:
    """(z, φορά) κάθε ακτίνας με όλα τα τρίγωνα της σειράς· inf όπου δεν τέμνει."""
    e1, e2 = tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    m = (np.abs(det) > 1e-12) & (tr[:, :, 1].min(axis=1) <= y) & (tr[:, :, 1].max(axis=1) >= y)
    p, e1, e2, det = tr[m, 0], e1[m], e2[m], det[m]
    dx, dy = px[:, None] - p[None, :, 0], y - p[None, :, 1]
    s = (dx * e2[None, :, 1] - dy * e2[None, :, 0]) / det
    r = (dy * e1[None, :, 0] - dx * e1[None, :, 1]) / det
    mesa = (s >= 0) & (r >= 0) & (s + r <= 1)
    z = p[None, :, 2] + s * e1[None, :, 2] + r * e2[None, :, 2]
    n = int(mesa.sum(axis=1).max(initial=0))
    zz, fora = np.full((len(px), n), np.inf), np.zeros((len(px), n))
    for i in range(len(px)):
        t = np.flatnonzero(mesa[i])
        zz[i, : len(t)], fora[i, : len(t)] = z[i, t], -np.sign(det)[t]
    return zz, fora


def _ana_seira(ta: Any, tb: Any, px: Any, ys: Any, dx: Any, dy: Any) -> tuple[Any, ...]:
    mikos, megisto = np.zeros((len(ys), len(px))), np.zeros((len(ys), len(px)))
    akyro, z0, z1 = 0.0, np.inf, -np.inf
    for i, y in enumerate(ys):
        (za, fa), (zb, fb) = _seira(ta, px, float(y)), _seira(tb, px, float(y))
        if not za.shape[1] or not zb.shape[1]:
            continue
        lathos = (fa.sum(axis=1) != 0) | (fb.sum(axis=1) != 0)
        akyro += float(dx[lathos].sum() * dy[i])
        z = np.concatenate([za, zb], axis=1)
        s = np.argsort(z, axis=1)
        z = np.take_along_axis(z, s, axis=1)
        wa = np.cumsum(np.take_along_axis(np.concatenate([fa, np.zeros_like(fb)], axis=1), s, axis=1), axis=1)
        wb = np.cumsum(np.take_along_axis(np.concatenate([np.zeros_like(fa), fb], axis=1), s, axis=1), axis=1)
        mesa = (wa[:, :-1] != 0) & (wb[:, :-1] != 0) & np.isfinite(z[:, 1:]) & ~lathos[:, None]
        if mesa.any():
            kato, pano = np.where(mesa, z[:, :-1], 0.0), np.where(mesa, z[:, 1:], 0.0)
            mikos[i], megisto[i] = (pano - kato).sum(axis=1), (pano - kato).max(axis=1)
            z0, z1 = min(z0, float(kato[mesa].min())), max(z1, float(pano[mesa].max()))
    return mikos, megisto, akyro, z0, z1


def _prisma(rng: np.random.Generator) -> Any:
    """Πρίσμα σε τυχαία θέση και στροφή: κουτί, κύλινδρος ή βελόνα, κάποτε με μία όψη να λείπει."""
    n = int(rng.integers(3, 14))
    g = np.arange(n) * 2 * np.pi / n + rng.uniform(0, 1)
    p = np.c_[np.cos(g), np.sin(g)] * rng.uniform(0.3, 1.5) * [1.0, rng.choice([1.0, 0.3, 1e-4])]
    k, u = np.c_[p, np.full(n, -rng.uniform(0.2, 1))], np.c_[p, np.full(n, rng.uniform(0.2, 1))]
    t = [x for i in range(1, n - 1) for x in ([k[0], k[i + 1], k[i]], [u[0], u[i], u[i + 1]])]
    for i in range(n):
        j = (i + 1) % n
        t += [[k[i], k[j], u[j]], [k[i], u[j], u[i]]]
    tr = np.array(t)
    if rng.random() < 0.5:
        tr = tr @ np.linalg.qr(rng.normal(size=(3, 3)))[0]
    if rng.random() < 0.3:
        tr = np.delete(tr, int(rng.integers(len(tr))), axis=0)
    return tr + rng.uniform(-0.3, 0.3, 3)


@pytest.mark.parametrize("dokimes", [1, 500, metrisi.DOKIMES])
def test_idio_me_mia_mia_seira(dokimes: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(metrisi, "DOKIMES", dokimes)
    rng = np.random.default_rng(752)
    koina = akyra = 0
    for _ in range(60):
        ta, tb = _prisma(rng), _prisma(rng)
        gx, gy = np.sort(rng.uniform(-1.5, 1.5, 24)), np.sort(rng.uniform(-1.5, 1.5, 19))
        # μερικές ακτίνες πέφτουν ακριβώς πάνω σε κορυφές
        gx[3], gy[3] = ta[0, 0, 0], tb[0, 0, 1]
        px, ys = np.sort(gx)[:-1], np.sort(gy)[:-1]
        dx, dy = np.diff(np.sort(gx)), np.diff(np.sort(gy))
        nea = metrisi._aktines(metrisi._Akt(ta), metrisi._Akt(tb), px, ys, dx, dy)
        palia = _ana_seira(ta, tb, px, ys, dx, dy)
        assert all(np.asarray(x).tobytes() == np.asarray(y).tobytes() for x, y in zip(nea, palia, strict=True))
        koina += bool(palia[0].any())
        akyra += palia[2] > 0
    assert koina > 20 and akyra > 5
