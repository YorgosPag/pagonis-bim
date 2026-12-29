"""Πού άλλαξε ένα στοιχείο: οι επιφάνειες του νέου που δεν υπάρχουν στο παλιό, και όσες του παλιού έφυγαν (ADR-0026).

Οι επιφάνειες συγκρίνονται επίπεδο με επίπεδο, όχι τρίγωνο με τρίγωνο: μια μικρή εγκοπή αλλάζει όλα τα τρίγωνα μιας
πλάκας, αλλά λίγα εκατοστά της επιφάνειάς της. Όλα σε μέτρα της σελίδας: (x, y, z) του IFC → (x, z, −y)."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Collection, Iterator, Mapping
from concurrent.futures import Future, ProcessPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import ifcopenshell
import numpy as np
import shapely
from numpy.typing import NDArray

from ..plegma import etoima_trigona, plegmata

Trigona = NDArray[np.float64]  # (πλήθος, 3 κορυφές, 3 συντεταγμένες)

# Σχεδιαστικές τιμές χωρίς εξωτερική πηγή, παράμετροι της εντολής.
ANOXI = 0.001  # μ.: επιφάνειες πιο κοντά από τόσο είναι η ίδια
MERIDIO_OLOU = 0.9  # από αυτό το μέρος της νέας επιφάνειας και πάνω, άλλαξε όλο το στοιχείο
ERGATES = 4  # διεργασίες για τη σύγκριση: με μία, ο χρόνος του πακέτου μεγαλώνει κατά το ένα τρίτο
OLO = "olo"
Simeio = str | dict[str, list[int]]
MONADA = 0.0001  # μ.: οι συντεταγμένες γράφονται ακέραιες σε αυτή τη μονάδα
_ELAXISTO_EMVADO = 1e-7  # τ.μ.: τρίγωνο χωρίς αξιόπιστη κάθετο
_VIMA_KATHETOU = 0.002


def palia_plegmata(arxeio: Path, gids: Collection[str]) -> dict[str, Trigona]:
    """GlobalId → τρίγωνα στις συντεταγμένες της σελίδας."""
    f = ifcopenshell.open(str(arxeio))
    ola = [f.by_guid(g) for g in sorted(gids)]
    pl = etoima_trigona(f, ola)
    pl |= plegmata(f, [e for e in ola if e.id() not in pl])
    return {e.GlobalId: selidas(*pl[e.id()]) for e in ola if e.id() in pl}


def selidas(korifes: NDArray[Any], trigona: NDArray[Any]) -> Trigona:
    v = np.asarray(korifes, dtype=np.float64)
    r: Trigona = np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1)[np.asarray(trigona)]
    return r


def _emvado(t: Trigona) -> NDArray[np.float64]:
    r: NDArray[np.float64] = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
    return r


def _korifes(t: Trigona) -> NDArray[np.float64]:
    r: NDArray[np.float64] = np.unique(np.round(t.reshape(-1, 3), 4), axis=0)
    return r


def _metakinithike(neo: Trigona, palio: Trigona, anoxi: float) -> bool:
    """Ίδιο σχήμα σε άλλη θέση."""
    if len(neo) != len(palio):
        return False
    # πρώτα με τη σειρά των τριγώνων όπως είναι, μετά με τις κορυφές ταξινομημένες
    for a, b in ((neo.reshape(-1, 3), palio.reshape(-1, 3)), (_korifes(neo), _korifes(palio))):
        if len(a) == len(b):
            d = a - b
            if np.linalg.norm(d.mean(0)) > anoxi and np.abs(d - d.mean(0)).max() <= anoxi:
                return True
    return False


def _xoris_koina(neo: Trigona, palio: Trigona, anoxi: float) -> tuple[Trigona, Trigona]:
    """Χωρίς τα τρίγωνα που είναι ίδια και στα δύο: σχεδόν όλα, όταν η αλλαγή είναι μικρή."""

    def kleidia(t: Trigona) -> list[tuple[tuple[int, ...], ...]]:
        return [tuple(sorted(map(tuple, x))) for x in np.round(t / anoxi).astype(np.int64).tolist()]

    kn, kp = kleidia(neo), kleidia(palio)
    koina = Counter(kn) & Counter(kp)

    def ypoloipa(t: Trigona, k: list[tuple[tuple[int, ...], ...]]) -> Trigona:
        menoun, kratiso = Counter(koina), []
        for x in k:
            kratiso.append(menoun[x] <= 0)
            menoun[x] -= 1
        return t[np.array(kratiso, dtype=bool)] if k else t

    return ypoloipa(neo, kn), ypoloipa(palio, kp)


def _leipei(a: Trigona, b: Trigona, anoxi: float) -> Trigona:
    """Τα μέρη της επιφάνειας `a` που δεν καλύπτει η `b`, σε τρίγωνα."""
    a = a[_emvado(a) > _ELAXISTO_EMVADO]
    if not len(a):
        return a
    n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None]
    kyrios = np.abs(n).argmax(1)
    n *= np.sign(n[np.arange(len(n)), kyrios])[:, None]  # η φορά δεν μετρά: ίδιο επίπεδο, ίδια κάθετος
    d = np.einsum("ij,ij->i", n, a[:, 0])
    omades: dict[tuple[int, ...], list[int]] = defaultdict(list)
    for i, k in enumerate(np.c_[np.round(n / _VIMA_KATHETOU), np.round(d / anoxi)].astype(np.int64).tolist()):
        omades[tuple(k)].append(i)
    emv, apo = _emvado(a), []
    for ix in omades.values():
        i = max(ix, key=lambda j: float(emv[j]))
        w, arxi = n[i], a[i, 0]
        u = np.eye(3)[(kyrios[i] + 1) % 3]
        u = u - w * (u @ w)
        u /= np.linalg.norm(u)
        vasi = np.stack([u, np.cross(w, u)])
        sto_epipedo = b[(np.abs((b - arxi) @ w) <= anoxi).all(1)]
        p = shapely.polygons((sto_epipedo - arxi) @ vasi.T)
        with np.errstate(divide="ignore", invalid="ignore"):  # προειδοποιήσεις της GEOS σε πολύ λεπτά κομμάτια
            sxima = shapely.union_all(shapely.polygons((a[ix] - arxi) @ vasi.T))
            koini = shapely.union_all(p[shapely.area(p) > _ELAXISTO_EMVADO])
            # η ανοχή και στο περίγραμμα: ό,τι μένει πιο λεπτό από αυτήν δεν είναι αλλαγή
            sxima = shapely.difference(sxima, shapely.buffer(koini, anoxi, join_style="mitre"))
            sxima = shapely.buffer(sxima, -anoxi / 2, join_style="mitre")
            sxima = shapely.buffer(sxima, anoxi / 2, join_style="mitre")
        for meros in shapely.get_parts(sxima):
            if meros.geom_type != "Polygon" or meros.area <= _ELAXISTO_EMVADO:
                continue
            tr = shapely.get_parts(shapely.constrained_delaunay_triangles(meros))
            apo.append(shapely.get_coordinates(tr).reshape(-1, 4, 2)[:, :3] @ vasi + arxi)
    return np.concatenate(apo) if apo else a[:0]


def _akeraia(t: Trigona) -> list[int]:
    r: list[int] = np.round(t.reshape(-1) / MONADA).astype(np.int64).tolist()
    return r


def simeio(neo: Trigona, palio: Trigona | None, *, anoxi: float = ANOXI, meridio_olou: float = MERIDIO_OLOU) -> Simeio:
    """`OLO`, ή τα τρίγωνα `neo` (επιφάνεια που δεν υπήρχε) και `efyge` (επιφάνεια που δεν υπάρχει πια)."""
    if palio is None or not len(palio) or not len(neo) or _metakinithike(neo, palio, anoxi):
        return OLO
    n, p = _xoris_koina(neo, palio, anoxi)
    nea = _leipei(n, p, anoxi)
    if _emvado(nea).sum() >= meridio_olou * _emvado(neo).sum():
        return OLO
    d = {"neo": nea, "efyge": _leipei(p, n, anoxi)}
    return {k: _akeraia(t) for k, t in d.items() if len(t)}


def _ena(o: tuple[Trigona, Trigona | None, float, float]) -> Simeio:
    neo, palio, anoxi, meridio = o
    return simeio(neo, palio, anoxi=anoxi, meridio_olou=meridio)


class Sygkrisi:
    """Τα πλέγματα του παλιού IFC διαβάζονται σε άλλη διεργασία, όσο η κύρια βγάζει τα GLB του νέου."""

    def __init__(self, ergates: ProcessPoolExecutor, arxeio: Path, gids: Collection[str]) -> None:
        self.gids = frozenset(gids)
        self._ergates = ergates
        self._palia: Future[dict[str, Trigona]] | None = (
            ergates.submit(palia_plegmata, arxeio, self.gids) if gids else None
        )

    def simeia(self, nea: Mapping[str, Trigona], *, anoxi: float, meridio_olou: float) -> dict[str, Simeio]:
        if self._palia is None or not nea:
            return {}
        palia, gids = self._palia.result(), sorted(nea)
        eisodoi = [(nea[g], palia.get(g), anoxi, meridio_olou) for g in gids]
        return dict(zip(gids, self._ergates.map(_ena, eisodoi, chunksize=4), strict=True))


@contextmanager
def ergates() -> Iterator[ProcessPoolExecutor]:
    """Οι διεργασίες ξεκινούν μόνο αν τους ανατεθεί δουλειά. Σε σφάλμα δεν περιμένει ό,τι δεν άρχισε."""
    p = ProcessPoolExecutor(max_workers=ERGATES)
    try:
        yield p
    finally:
        p.shutdown(wait=True, cancel_futures=True)
