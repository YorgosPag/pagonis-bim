"""Ο πάγκος της κουζίνας γύρω από νεροχύτη που έχει ήδη θέση στο μοντέλο (ADR-0016).

Ο νεροχύτης είναι σταθερός: το ντουλάπι του τον περιέχει. Τα υπόλοιπα κομμάτια μπαίνουν δεξιά και αριστερά του, στον
ίδιο τοίχο ή μετά από εσωτερική γωνία (πάγκος σχήματος Γ). Κομμάτι με παροχή στο ηλεκτρολογικό μοντέλο (εστίες,
ψυγείο, πλυντήρια) πάει μπροστά από αυτήν. Εμπόδιο πάνω στον τοίχο (κουτί στήλης) δεν πιάνεται από συσκευή ή ντουλάπι:
μπροστά του μένει μόνο πάγκος. Μονάδες: συντεταγμένες της σελίδας.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass

from shapely.geometry import Point, Polygon

Simeio = tuple[float, float]
EPS = 1e-6
ANOXI_GONIAS = 2.0  # σκαλί σοβά στη γωνία, όπως το anoxi_skaliou_toixou_cm των κανόνων


@dataclass(frozen=True)
class Kommati:
    """Κομμάτι του πάγκου: όνομα τύπου, μήκος στον τοίχο, βάθος."""

    n: str
    mhkos: float
    vathos: float


@dataclass(frozen=True)
class Skelos:
    """Ευθύ τμήμα του πάγκου: αρχή στον τοίχο, κατεύθυνση ανάπτυξης, κάθετο προς τα μέσα, διαθέσιμο μήκος."""

    o: Simeio
    u: Simeio
    n: Simeio
    mhkos: float

    def orth(self, s0: float, s1: float, d0: float, d1: float) -> Polygon:
        (ox, oy), (ux, uy), (nx, ny) = self.o, self.u, self.n
        return Polygon(
            [(ox + ux * s + nx * d, oy + uy * s + ny * d) for s, d in ((s0, d0), (s1, d0), (s1, d1), (s0, d1))]
        )

    def s(self, p: Simeio) -> float:
        return (p[0] - self.o[0]) * self.u[0] + (p[1] - self.o[1]) * self.u[1]

    def d(self, p: Simeio) -> float:
        return (p[0] - self.o[0]) * self.n[0] + (p[1] - self.o[1]) * self.n[1]


@dataclass(frozen=True)
class Thesi:
    """Ένα τοποθετημένο κομμάτι: ``n`` κενό = γέμισμα πάγκου, ``gonia`` = το κομμάτι της γωνίας."""

    n: str
    sk: Skelos
    s0: float
    s1: float
    vathos: float
    gonia: bool = False

    @property
    def g(self) -> Polygon:
        return self.sk.orth(self.s0, self.s1, 0.0, self.vathos)


@dataclass
class Diataxi:
    """Μία διάταξη με τον βαθμό της (μικρότερος = καλύτερος) και ό,τι έμεινε έξω."""

    vathmos: tuple[float, ...]
    theseis: list[Thesi]
    leipoun: tuple[str, ...] = ()


@dataclass(frozen=True)
class Protimiseis:
    """Σειρά των κομματιών (``topothetisi.seira_pagkou`` των κανόνων): τι πάει δίπλα σε τι, τι στην άκρη."""

    dipla: Sequence[tuple[str, str]] = ()
    oxi_dipla: Sequence[tuple[str, str]] = ()
    akri: Sequence[str] = ()
    platos_pagkou: Sequence[float] = ()  # πλάτη του πάγκου εργασίας, με σειρά προτίμησης
    ligotero_anagkaia: Sequence[str] = ()  # αν δεν χωρούν όλα, φεύγει πρώτο το πρώτο
    anoxi_paroxis: float = 5.0  # παροχή ως τόσο έξω από το κομμάτι της λογίζεται πίσω του
    vima: float = 2.0


def epomeno_skelos(toixoi: Sequence[Skelos], sk: Skelos, vathos: float) -> tuple[Skelos, float] | None:
    """Ο τοίχος μετά την εσωτερική γωνία στο τέλος του ``sk``: (σκέλος από τη γωνία, απόστασή της από το τέλος).

    Γωνία με κολόνα που προεξέχει ως ``vathos`` μετρά ως γωνία: μένει κάτω από το κομμάτι της γωνίας του πάγκου.
    """
    for t in toixoi:
        if t.n[0] * sk.u[0] + t.n[1] * sk.u[1] > -0.999:  # ο επόμενος κοιτά προς τα πίσω
            continue
        for v in (t, anapoda(t)):
            if v.u[0] * sk.n[0] + v.u[1] * sk.n[1] < 0.999:
                continue
            gonia, piso = sk.s(v.o) - sk.mhkos, sk.d(v.o)
            if min(gonia, piso) >= -ANOXI_GONIAS and max(gonia, piso) <= vathos:
                o = (v.o[0] - v.u[0] * piso, v.o[1] - v.u[1] * piso)
                return Skelos(o, v.u, v.n, v.mhkos + piso), gonia
    return None


def simeia(q: Polygon) -> list[Simeio]:
    return [(float(x), float(y)) for x, y in q.exterior.coords]


def anapoda(sk: Skelos) -> Skelos:
    telos = (sk.o[0] + sk.u[0] * sk.mhkos, sk.o[1] + sk.u[1] * sk.mhkos)
    return Skelos(telos, (-sk.u[0], -sk.u[1]), sk.n, sk.mhkos)


def _diastimata(sk: Skelos, empodia: Sequence[Polygon], vathos: float) -> list[tuple[float, float]]:
    """Τα διαστήματα του σκέλους που πιάνουν τα εμπόδια πάνω στον τοίχο του."""
    ap = []
    for q in empodia:
        c = simeia(q)
        s, d = [sk.s(p) for p in c], [sk.d(p) for p in c]
        if min(d) < vathos - EPS and max(d) > EPS and max(s) > EPS and min(s) < sk.mhkos - EPS:
            ap.append((max(min(s), 0.0), min(max(s), sk.mhkos)))
    return sorted(ap)


class _Stroma:
    """Απλώνει κομμάτια κατά μήκος των τοίχων, γύρω από τα εμπόδια και τις εσωτερικές γωνίες."""

    def __init__(
        self,
        toixoi: Sequence[Skelos],
        empodia: Sequence[Polygon],
        vathos: float,
        xwra: Callable[[Thesi], bool] | None = None,
    ) -> None:
        self.toixoi, self.empodia, self.vathos, self.xwra = toixoi, empodia, vathos, xwra
        self._x: dict[tuple[str, Skelos, float, float], bool] = {}
        self._d: dict[Skelos, list[tuple[float, float]]] = {}
        self._e: dict[Skelos, tuple[Skelos, float] | None] = {}

    def pianei(self, sk: Skelos) -> list[tuple[float, float]]:
        if sk not in self._d:
            self._d[sk] = _diastimata(sk, self.empodia, self.vathos)
        return self._d[sk]

    def xwraei(self, t: Thesi) -> bool:
        """Στέκει το κομμάτι εκεί; Απαντά μία φορά για κάθε θέση, για να μη συνδυάζονται θέσεις που δεν στέκουν."""
        if self.xwra is None:
            return True
        kl = (t.n, t.sk, round(t.s0, 3), round(t.s1, 3))
        if kl not in self._x:
            self._x[kl] = self.xwra(t)
        return self._x[kl]

    def epomeno(self, sk: Skelos) -> tuple[Skelos, float] | None:
        if sk not in self._e:
            self._e[sk] = epomeno_skelos(self.toixoi, sk, self.vathos)
        return self._e[sk]

    def strose(self, seira: Sequence[Kommati], sk: Skelos, pos: float, gonies: int = 1) -> Iterator[list[Thesi]]:
        """Κάθε τρόπος να απλωθεί η ``seira`` από το ``pos`` του σκέλους: ίσια, ή στρίβοντας σε ως ``gonies`` γωνίες."""
        if not seira:
            yield []
            return
        k, meta = seira[0], seira[1:]
        prin, p = [], pos
        while (
            em := next((e for e in self.pianei(sk) if e[0] < p + k.mhkos - EPS and e[1] > p + EPS), None)
        ) is not None:
            prin.append(Thesi("", sk, p, em[1], self.vathos))
            p = em[1]
        edo = Thesi(k.n, sk, p, p + k.mhkos, k.vathos)
        if p + k.mhkos <= sk.mhkos + EPS and all(self.xwraei(t) for t in (*prin, edo)):
            for ypoloipo in self.strose(meta, sk, p + k.mhkos, gonies):
                yield [*prin, edo, *ypoloipo]
        if gonies == 0 or (epomeno := self.epomeno(sk)) is None:
            return
        neo, gonia = epomeno
        arxi_gonias = sk.mhkos + gonia - self.vathos
        if arxi_gonias < pos - EPS or neo.mhkos < self.vathos + k.mhkos - EPS:
            return
        prin = [Thesi("", sk, pos, arxi_gonias, self.vathos)] if arxi_gonias > pos + EPS else []
        prin.append(Thesi("", sk, arxi_gonias, sk.mhkos + gonia, self.vathos, True))
        if not all(self.xwraei(t) for t in prin):
            return
        for ypoloipo in self.strose(seira, neo, self.vathos, gonies - 1):
            yield [*prin, *ypoloipo]


def _poines(onomata: Sequence[str], pr: Protimiseis) -> int:
    """Πόσες προτιμήσεις σειράς παραβαίνει η σειρά (ονόματα χωρίς τα γεμίσματα)."""

    def dipla(a: str, b: str) -> bool | None:
        i = next((i for i, n in enumerate(onomata) if n.startswith(a)), None)
        j = next((j for j, n in enumerate(onomata) if n.startswith(b)), None)
        return None if i is None or j is None else abs(i - j) == 1

    poines = sum(dipla(a, b) is False for a, b in pr.dipla) + sum(dipla(a, b) is True for a, b in pr.oxi_dipla)
    for a in pr.akri:
        i = next((i for i, n in enumerate(onomata) if n.startswith(a)), None)
        poines += i is not None and i not in (0, len(onomata) - 1)
    return poines


def diataxeis(
    toixoi: Sequence[Skelos],
    neroxytis: Polygon,
    ntoulapi: Kommati,
    alla: Sequence[Kommati],
    paroxes: Mapping[str, Simeio],
    empodia: Sequence[Polygon],
    pr: Protimiseis,
    pagkos: str | None = None,
    xwra: Callable[[Thesi], bool] | None = None,
) -> Iterator[Diataxi]:
    """Όλες οι διατάξεις γύρω από τον ``neroxytis``, από την καλύτερη προς τη χειρότερη.

    ``ntoulapi``: το ντουλάπι του νεροχύτη. ``alla``: τα υπόλοιπα κομμάτια. ``paroxes``: θέση παροχής ανά όνομα
    κομματιού. ``pagkos``: το κομμάτι των ``alla`` που είναι σκέτος πάγκος εργασίας και αλλάζει πλάτος.
    ``xwra``: αν ένα κομμάτι στέκει στη θέση του (πόρτες, παράθυρα, ό,τι άλλο έχει ο χώρος).
    """
    vathos = max([ntoulapi.vathos, *(k.vathos for k in alla if k.vathos <= ntoulapi.vathos + EPS)])
    stroma = _Stroma(toixoi, empodia, vathos, xwra)
    c = simeia(neroxytis)
    thes = [x for t in toixoi if (x := thesi_ntoulapiou(t, c, ntoulapi, pr.vima)) is not None]
    prin_ektos: tuple[str, ...] | None = None
    for k in range(len(pr.ligotero_anagkaia) + 1):  # πρώτα με όλα τα κομμάτια· ό,τι δεν χωρά φεύγει με τη σειρά
        ektos = tuple(a.n for a in alla if any(a.n.startswith(n) for n in pr.ligotero_anagkaia[:k]))
        if ektos == prin_ektos:
            continue
        prin_ektos = ektos
        menoun = [a for a in alla if a.n not in ektos]
        ap: list[Diataxi] = []
        platoi = pr.platos_pagkou if any(a.n == pagkos for a in menoun) else (0.0,)
        for (ip, w), (t, kentro, arxes) in itertools.product(enumerate(platoi), thes):
            kom = [Kommati(a.n, w, a.vathos) if a.n == pagkos else a for a in menoun]
            an = anapoda(t)
            eleftheres = [
                s0
                for s0 in arxes
                if not any(a < s0 + ntoulapi.mhkos - EPS and b > s0 + EPS for a, b in stroma.pianei(t))
                and stroma.xwraei(Thesi(ntoulapi.n, t, s0, s0 + ntoulapi.mhkos, ntoulapi.vathos))
            ]
            for seira, i, s0 in itertools.product(itertools.permutations(kom), range(len(kom) + 1), eleftheres):
                prin, meta = seira[:i], seira[i:]
                poines = _poines([a.n for a in prin] + [ntoulapi.n] + [a.n for a in meta], pr)
                ar = list(stroma.strose(prin[::-1], an, t.mhkos - s0))
                for dex in stroma.strose(meta, t, s0 + ntoulapi.mhkos) if ar else ():
                    for a in ar:
                        th = [*a[::-1], Thesi(ntoulapi.n, t, s0, s0 + ntoulapi.mhkos, ntoulapi.vathos), *dex]
                        apost = _apostaseis(th, paroxes)
                        makria = sum(x > pr.anoxi_paroxis for x in apost)
                        gonies = sum(x.gonia for x in th)
                        vathmos = (k, makria, poines, ip, gonies, round(sum(apost), 1), abs(s0 - kentro))
                        ap.append(Diataxi(vathmos, th, ektos))
        ap.sort(key=lambda x: x.vathmos)
        yield from ap


def thesi_ntoulapiou(
    t: Skelos, c: Sequence[Simeio], ntoulapi: Kommati, vima: float
) -> tuple[Skelos, float, list[float]] | None:
    """Οι αρχές του ντουλαπιού στον τοίχο ``t`` που περιέχουν τον νεροχύτη ``c``: (τοίχος, η κεντρική, όλες)."""
    s, d = [t.s(p) for p in c], [t.d(p) for p in c]
    if min(d) < -EPS or max(d) > ntoulapi.vathos + EPS or max(s) - min(s) > ntoulapi.mhkos + EPS:
        return None
    lo, hi = max(0.0, max(s) - ntoulapi.mhkos), min(t.mhkos - ntoulapi.mhkos, min(s))
    if hi < lo - EPS:
        return None
    kentro = min(max((min(s) + max(s) - ntoulapi.mhkos) / 2, lo), hi)
    vimata = int(max(kentro - lo, hi - kentro) / vima) + 1
    return t, kentro, sorted({round(min(max(kentro + i * vima, lo), hi), 6) for i in range(-vimata, vimata + 1)})


def _apostaseis(theseis: Sequence[Thesi], paroxes: Mapping[str, Simeio]) -> list[float]:
    """Απόσταση κάθε παροχής από το κομμάτι της, κατά μήκος του τοίχου (μεγάλη αν είναι σε άλλο τοίχο)."""
    ap = []
    for t in theseis:
        if (p := paroxes.get(t.n)) is not None:
            ap.append(apostasi_paroxis(t, p))
    return ap


def apostasi_paroxis(t: Thesi, p: Simeio) -> float:
    """Πόσο έξω από το κομμάτι της πέφτει η παροχή ``p`` (0: πίσω του)."""
    s, d = t.sk.s(p), abs(t.sk.d(p))
    return max(t.s0 - s, s - t.s1, d - t.vathos, 0.0)


def ana_toixo(theseis: Sequence[Thesi]) -> list[list[tuple[Thesi, Skelos, float, float]]]:
    """Οι θέσεις ανά ευθεία τοίχου, στη σειρά και μετρημένες από την ίδια αρχή (χωρίς το κομμάτι της γωνίας)."""
    ap: dict[tuple[float, ...], list[tuple[Thesi, Skelos, float, float]]] = {}
    for t in theseis:
        if t.gonia:
            continue
        kl = (*(round(v, 3) for v in t.sk.n), round(t.sk.o[0] * t.sk.n[0] + t.sk.o[1] * t.sk.n[1]))
        sk = ap[kl][0][1] if kl in ap else t.sk
        g = [sk.s(p) for p in simeia(t.g)]
        ap.setdefault(kl, []).append((t, sk, min(g), max(g)))
    return [sorted(v, key=lambda x: x[2]) for v in ap.values()]


def tautise(
    kommatia: Sequence[tuple[str, Polygon]], neroxytis: Polygon, paroxes: Mapping[str, Simeio], seira: Sequence[str]
) -> dict[str, str]:
    """Ποιο κομμάτι κουζίνας του μοντέλου είναι τι: ``{κλειδί κομματιού: τύπος}``.

    Πρώτα το κομμάτι που περιέχει τον νεροχύτη (``seira[0]``), μετά όσα έχουν παροχή πίσω τους. Τα υπόλοιπα παίρνουν
    τους τύπους της ``seira`` που περισσεύουν, από το πιο κοντινό στον νεροχύτη προς τα έξω· ο τελευταίος τύπος
    (ψυγείο) πάει στο πιο μακρινό.
    """
    ap: dict[str, str] = {}
    menoun = dict(kommatia)
    kentro = neroxytis.centroid
    kl = max(menoun, key=lambda k: menoun[k].intersection(neroxytis).area, default=None)
    if kl is None or menoun[kl].intersection(neroxytis).area < neroxytis.area / 2:
        return ap
    ap[kl] = seira[0]
    del menoun[kl]
    typoi = list(seira[1:])
    for t in [t for t in typoi if t in paroxes]:
        p = Point(paroxes[t])
        kl = min(menoun, key=lambda k: (menoun[k].distance(p), menoun[k].centroid.distance(p)), default=None)
        if kl is None:
            break
        ap[kl] = t
        del menoun[kl]
        typoi.remove(t)
    if typoi and menoun and typoi[-1] == seira[-1]:
        kl = max(menoun, key=lambda k: menoun[k].centroid.distance(kentro))
        ap[kl] = typoi.pop()
        del menoun[kl]
    for kl in sorted(menoun, key=lambda k: menoun[k].centroid.distance(kentro)):
        ap[kl] = typoi.pop(0) if typoi else ""
    return ap
