"""Κλειστά στερεά από διατομές, χωρίς βιβλιοθήκη μοντελοποίησης: δαχτυλίδι με λοξές ενώσεις 45° και πρίσμα.

Όλα σε χιλιοστά, στο πλαίσιο του κουφώματος: X κατά το πλάτος (αριστερά όπως φαίνεται από έξω), Y προς τα μέσα,
Z προς τα πάνω. Αρχή η κάτω αριστερή έξω γωνία της κάσας.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

Simeio2 = tuple[float, float]
Simeio3 = tuple[float, float, float]


@dataclass(frozen=True)
class Stereo:
    """Ένα κλειστό στερεό: κορυφές, έδρες (δείκτες από 0, αντίθετα στο ρολόι από έξω) και ρόλος υλικού."""

    koryfes: tuple[Simeio3, ...]
    edres: tuple[tuple[int, ...], ...]
    yliko: str

    def metakinisi(self, dx: float, dy: float, dz: float) -> Stereo:
        return replace(self, koryfes=tuple((x + dx, y + dy, z + dz) for x, y, z in self.koryfes))

    def trigona(self) -> list[tuple[int, int, int]]:
        return [(e[0], e[i], e[i + 1]) for e in self.edres for i in range(1, len(e) - 1)]

    def ogkos(self) -> float:
        """Προσημασμένος όγκος (χιλ.³)· θετικός όταν οι έδρες κοιτούν έξω."""
        s = 0.0
        for a, b, c in self.trigona():
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = self.koryfes[a], self.koryfes[b], self.koryfes[c]
            s += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
        return s / 6

    def kleisto(self) -> bool:
        """Κάθε ακμή ανήκει σε ακριβώς δύο έδρες, με αντίθετη φορά."""
        akmes = Counter((e[i], e[(i + 1) % len(e)]) for e in self.edres for i in range(len(e)))
        return all(n == 1 and akmes.get((b, a), 0) == 1 for (a, b), n in akmes.items())

    def oria(self) -> tuple[Simeio3, Simeio3]:
        x, y, z = zip(*self.koryfes, strict=True)
        return (min(x), min(y), min(z)), (max(x), max(y), max(z))


def _prosanatolismeno(s: Stereo) -> Stereo:
    if s.ogkos() < 0:
        s = replace(s, edres=tuple(tuple(reversed(e)) for e in s.edres))
    if not s.kleisto() or s.ogkos() <= 0:
        raise ValueError("η διατομή δεν δίνει κλειστό στερεό")
    return s


def emvado(poly: Sequence[Simeio2]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, [*poly[1:], poly[0]], strict=True)) / 2


def trigonopoiisi(poly: Sequence[Simeio2]) -> list[tuple[int, int, int]]:
    """Τρίγωνα ενός απλού πολυγώνου, και κοίλου (αφαίρεση αυτιών)."""
    ids = list(range(len(poly)))
    if emvado(poly) < 0:
        ids.reverse()

    def stavros(a: Simeio2, b: Simeio2, c: Simeio2) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    res: list[tuple[int, int, int]] = []
    while len(ids) > 3:
        for k in range(len(ids)):
            i, j, m = ids[k - 1], ids[k], ids[(k + 1) % len(ids)]
            a, b, c = poly[i], poly[j], poly[m]
            if stavros(a, b, c) <= 1e-9:
                continue
            if any(
                q not in (i, j, m)
                and stavros(a, b, poly[q]) >= -1e-9
                and stavros(b, c, poly[q]) >= -1e-9
                and stavros(c, a, poly[q]) >= -1e-9
                for q in ids
            ):
                continue
            res.append((i, j, m))
            ids.pop(k)
            break
        else:
            raise ValueError("η διατομή τέμνει τον εαυτό της")
    res.append((ids[0], ids[1], ids[2]))
    return res


def dachtylidi(diatomi: Sequence[Simeio2], x0: float, x1: float, z0: float, z1: float, yliko: str) -> Stereo:
    """Η διατομή [βάθος, απόσταση από την ακμή] γύρω από το ορθογώνιο, με λοξές ενώσεις 45° στις γωνίες."""
    megisto = max(h for _, h in diatomi)
    if 2 * megisto >= min(x1 - x0, z1 - z0):
        raise ValueError(f"η διατομή ({megisto:g}) δεν χωρά σε {x1 - x0:g} × {z1 - z0:g}")
    n = len(diatomi)
    v: list[Simeio3] = []
    for px, sx, pz, sz in ((x0, 1, z0, 1), (x1, -1, z0, 1), (x1, -1, z1, -1), (x0, 1, z1, -1)):
        v += [(px + sx * h, d, pz + sz * h) for d, h in diatomi]
    edres = tuple(
        (c * n + i, c * n + (i + 1) % n, (c + 1) % 4 * n + (i + 1) % n, (c + 1) % 4 * n + i)
        for c in range(4)
        for i in range(n)
    )
    return _prosanatolismeno(Stereo(tuple(v), edres, yliko))


def prisma(
    diatomi: Sequence[Simeio2],
    axonas: str,
    apo: float | Callable[[Simeio2], float],
    eos: float | Callable[[Simeio2], float],
    yliko: str,
) -> Stereo:
    """Εξώθηση διατομής κατά ``axonas``: «x» → (y, z), «y» → (x, z), «z» → (x, y).

    Τα άκρα δίνονται ως αριθμός ή ως γραμμική συνάρτηση του σημείου (λοξό κόψιμο)."""

    def se(p: Simeio2, t: float) -> Simeio3:
        a, b = p
        return {"x": (t, a, b), "y": (a, t, b), "z": (a, b, t)}[axonas]

    def akro(f: float | Callable[[Simeio2], float], p: Simeio2) -> float:
        return f(p) if callable(f) else f

    n = len(diatomi)
    v = [se(p, akro(apo, p)) for p in diatomi] + [se(p, akro(eos, p)) for p in diatomi]
    tr = trigonopoiisi(diatomi)
    fora = 1 if emvado(diatomi) > 0 else -1
    plevres = [(i, (i + 1) % n, n + (i + 1) % n, n + i)[::fora] for i in range(n)]
    edres = [tuple(reversed(t)) for t in tr] + [(a + n, b + n, c + n) for a, b, c in tr] + plevres
    return _prosanatolismeno(Stereo(tuple(v), tuple(edres), yliko))


def dachtylidi_kyklou(
    kentro: Simeio2, exo: Sequence[Simeio2], mesa: Sequence[Simeio2], apo: float, eos: float, yliko: str
) -> Stereo:
    """Σωλήνας κατά X: δύο κλειστά περιγράμματα (y, z) με ίδιο πλήθος σημείων γύρω από το κέντρο."""
    n = len(exo)
    v = [(t, kentro[0] + a, kentro[1] + b) for t in (apo, eos) for q in (exo, mesa) for a, b in q]
    edres: list[tuple[int, ...]] = []
    for i in range(n):
        j = (i + 1) % n
        edres += [
            (i, j, 2 * n + j, 2 * n + i),
            (n + j, n + i, 3 * n + i, 3 * n + j),
            (j, i, n + i, n + j),
            (2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i),
        ]
    return _prosanatolismeno(Stereo(tuple(v), tuple(edres), yliko))


def kouti(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, yliko: str) -> Stereo:
    return prisma([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "z", z0, z1, yliko)
