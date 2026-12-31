"""Γρήγορη κοπή οπών σε έτοιμα τρίγωνα (ADR-0026).

Η OpenCascade χτίζει στερεό από κάθε τρίγωνο: μία επένδυση όψης με χιλιάδες τρίγωνα και λίγες οπές θέλει λεπτά. Ο
πυρήνας «manifold» του ifcopenshell κάνει την ίδια πράξη σε δέκατα, αλλά μόνο σε κλειστά πλέγματα. Εδώ ελέγχεται πρώτα
ότι ο φορέας και οι οπές είναι κλειστά, και μετά ότι το αποτέλεσμα είναι κλειστό και έχει λογικό όγκο. Σε κάθε άλλη
περίπτωση κόβει η OpenCascade, όπως στην πλήρη παραγωγή."""

from __future__ import annotations

import contextlib
from collections import Counter
from collections.abc import Iterator
from itertools import pairwise
from typing import Any, Literal

import ifcopenshell.geom
import numpy as np
from numpy.typing import NDArray

from ..plegma import etoima_trigona, rythmiseis

PYRINAS: Literal["manifold"] = "manifold"
_DEKADIKA = 6  # μ.: κορυφές πιο κοντά από ένα χιλιοστό του χιλιοστού είναι η ίδια
_PANO_STIN_AKMI = (1e-5, 1e-4)  # μ.: κορυφή πιο κοντά από τόσο βρίσκεται πάνω στην ακμή. Πρώτα το αυστηρό
_GYROI = 12  # ένα τρίγωνο έχει τρεις ακμές, και κάθε κομμάτι του μπορεί να θέλει ξανά
_ANOXI = 1e-5  # μέρος του όγκου ή της επιφάνειας του φορέα: στρογγυλεύσεις της πράξης

Plegma = tuple[NDArray[np.float64], NDArray[np.int64]]


def _ogkos(v: NDArray[np.float64], t: NDArray[np.int64]) -> float:
    a, b, c = np.moveaxis((v - v.mean(0))[t], 1, 0)
    return float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6)


def _kathetoi(v: NDArray[np.float64], t: NDArray[np.int64]) -> NDArray[np.float64]:
    r: NDArray[np.float64] = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]) / 2
    return r


def _idies_korifes(v: NDArray[np.float64]) -> NDArray[np.int64]:
    """Για κάθε κορυφή, η πρώτη που βρίσκεται στο ίδιο σημείο."""
    _, proti, idia = np.unique(np.round(v, _DEKADIKA), axis=0, return_index=True, return_inverse=True)
    r: NDArray[np.int64] = proti[idia.reshape(-1)].astype(np.int64)
    return r


def _anoixtes(t: NDArray[np.int64]) -> set[tuple[int, int]]:
    """Ακμές που περπατιούνται πιο πολλές φορές προς τη μία από όσες προς την άλλη."""
    c = Counter(zip(t.reshape(-1).tolist(), np.roll(t, -1, axis=1).reshape(-1).tolist(), strict=True))
    return {(a, b) for (a, b), n in c.items() if n > c.get((b, a), 0)}


def kleisto(v: NDArray[np.float64], t: NDArray[np.int64]) -> bool:
    """Κάθε ακμή περπατιέται τόσες φορές προς τη μία όσες και προς την άλλη, και το πλέγμα έχει όγκο."""
    return len(t) > 0 and not _anoixtes(_idies_korifes(v)[t]) and _ogkos(v, t) != 0


def _enose(v: NDArray[np.float64], t: NDArray[np.int64]) -> NDArray[np.int64] | None:
    """Κλείνει πλέγμα όπου μια κορυφή πέφτει στη μέση μιας ακμής του γείτονα: η ακμή σπάει εκεί. Η επιφάνεια δεν
    αλλάζει και κορυφές δεν προστίθενται. None όταν μένουν ανοιχτές ακμές."""
    t = np.asarray(_idies_korifes(v)[t], dtype=np.int64)
    t = np.asarray(t[(t != np.roll(t, -1, axis=1)).all(1)], dtype=np.int64)
    for orio in _PANO_STIN_AKMI:
        for _ in range(_GYROI):
            if not (anoixtes := _anoixtes(t)):
                return t
            simeia = np.array(sorted({x for e in anoixtes for x in e}))
            nea: list[tuple[int, int, int]] = []
            for a, b, c in t.tolist():
                for i, j, k in ((a, b, c), (b, c, a), (c, a, b)):
                    if (i, j) in anoixtes and (mesa := _pano_stin_akmi(v, simeia, i, j, orio)):
                        nea += [(x, y, k) for x, y in pairwise((i, *mesa, j))]
                        break
                else:
                    nea.append((a, b, c))
            if len(nea) == len(t):
                break
            t = np.array(nea, dtype=np.int64)
    return None


def _pano_stin_akmi(v: NDArray[np.float64], simeia: NDArray[np.int64], i: int, j: int, orio: float) -> list[int]:
    """Όσα `simeia` βρίσκονται ανάμεσα στις κορυφές i και j, με τη σειρά."""
    d = v[j] - v[i]
    mikos = float(np.linalg.norm(d))
    apo_i = v[simeia] - v[i]
    s = apo_i @ d / mikos
    makria = np.linalg.norm(apo_i - np.outer(s / mikos, d), axis=1)
    mesa = np.flatnonzero((s > orio) & (s < mikos - orio) & (makria < orio))
    r: list[int] = simeia[mesa[np.argsort(s[mesa])]].tolist()
    return r


def _plegma(s: Any) -> Plegma:
    g = s.geometry
    return np.reshape(g.verts, (-1, 3)), np.reshape(g.faces, (-1, 3)).astype(np.int64)


def _opi(f: Any, o: Any) -> Plegma | None:
    if getattr(o, "Representation", None) is None:
        return None
    return etoima_trigona(f, [o]).get(int(o.id())) or _plegma(ifcopenshell.geom.create_shape(rythmiseis(), o))


def _antikeimena(o: Any) -> list[Any]:
    return [i for r in o.Representation.Representations for i in r.Items]


Allagi = tuple[Any, list[tuple[int, ...]]]  # (IfcTriangulatedFaceSet, τα τρίγωνά του για την πράξη)


@contextlib.contextmanager
def _me_trigona(allages: list[Allagi]) -> Iterator[None]:
    """Όσο διαρκεί, τα πλέγματα έχουν άλλα τρίγωνα. Μετά το IFC στη μνήμη είναι όπως πριν."""
    palia = [(i, i.CoordIndex) for i, _ in allages]
    try:
        for i, t in allages:
            i.CoordIndex = t
        yield
    finally:
        for i, t in palia:
            i.CoordIndex = t


def _gyrismena(o: Any) -> list[Allagi] | None:
    """Οπή με ανάποδη φορά: ο «manifold» θα την πρόσθετε στον φορέα. None αν δεν είναι έτοιμα τρίγωνα."""
    ola = _antikeimena(o)
    if any(not i.is_a("IfcTriangulatedFaceSet") for i in ola):
        return None
    return [(i, [(a, c, b) for a, b, c in i.CoordIndex]) for i in ola]


def _kleismena(e: Any, v: NDArray[np.float64], t: NDArray[np.int64]) -> list[Allagi] | None:
    """Ο φορέας με κλειστό πλέγμα, όταν γίνεται να κλείσει χωρίς να αλλάξει η επιφάνειά του."""
    ola = _antikeimena(e)
    if len(ola) != 1 or not ola[0].is_a("IfcTriangulatedFaceSet") or ola[0].PnIndex:
        return None
    if len(ola[0].Coordinates.CoordList) != len(v) or (neo := _enose(v, t)) is None:
        return None
    return [(ola[0], [(a + 1, b + 1, c + 1) for a, b, c in neo.tolist()])]


def sxima(f: Any, e: Any) -> Any | None:
    """Το σχήμα του `e` με κομμένες τις οπές, όπως το `ifcopenshell.geom.create_shape` σε συντεταγμένες κόσμου, ή None
    όταν η γρήγορη κοπή δεν είναι σίγουρη."""
    if not (rels := getattr(e, "HasOpenings", None)):
        return None
    foreas = etoima_trigona(f, [e], xoris_anoigmata=True).get(int(e.id()))
    if foreas is None or (prin := _ogkos(*foreas)) <= 0:
        return None
    allages = [] if kleisto(*foreas) else _kleismena(e, *foreas)
    if allages is None:
        return None
    ontotites = [r.RelatedOpeningElement for r in rels]
    try:
        opes = [_opi(f, o) for o in ontotites]
        for ontotita, opi in zip(ontotites, opes, strict=True):
            if opi is None or not kleisto(*opi):
                return None
            if _ogkos(*opi) < 0:
                if (gyrismena := _gyrismena(ontotita)) is None:
                    return None
                allages += gyrismena
        with _me_trigona(allages):
            s = ifcopenshell.geom.create_shape(rythmiseis(), e, geometry_library=PYRINAS)
    except RuntimeError:
        return None
    v, t = _plegma(s)
    if not len(t):
        return None
    n, meta = _kathetoi(v, t), _ogkos(v, t)
    emvado = float(np.linalg.norm(n, axis=1).sum())
    megisto = sum(abs(_ogkos(*o)) for o in opes if o is not None)
    klinei = float(np.linalg.norm(n.sum(0))) <= _ANOXI * emvado  # σε κλειστή επιφάνεια οι κάθετες αναιρούνται
    return s if klinei and prin - megisto <= meta + _ANOXI * prin and meta <= prin * (1 + _ANOXI) else None


def plegmata_me_opes(f: Any, stoixeia: list[Any]) -> dict[int, Plegma]:
    """(κορυφές, τρίγωνα) ανά step id, για όσα κόβονται γρήγορα."""
    return {int(e.id()): _plegma(s) for e in stoixeia if (s := sxima(f, e)) is not None}
