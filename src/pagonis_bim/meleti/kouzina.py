"""Ο πάγκος της κουζίνας γύρω από νεροχύτη που έχει ήδη θέση στο μοντέλο (ADR-0016).

Ο νεροχύτης είναι σταθερός: το ντουλάπι του τον περιέχει. Τα υπόλοιπα κομμάτια μπαίνουν δεξιά και αριστερά του, στον
ίδιο τοίχο ή μετά από εσωτερική γωνία (πάγκος σχήματος Γ). Κομμάτι με παροχή στο ηλεκτρολογικό μοντέλο (εστίες,
ψυγείο, πλυντήρια) πάει μπροστά από αυτήν. Εμπόδιο πάνω στον τοίχο (κουτί στήλης) δεν πιάνεται από συσκευή ή ντουλάπι:
μπροστά του μένει μόνο πάγκος. Μονάδες: συντεταγμένες της σελίδας.

Η αναζήτηση δεν γράφει όλες τις διατάξεις για να τις ταξινομήσει: πάει από την καλύτερη ομάδα προς τη χειρότερη, κόβει
κάθε πλευρά του πάγκου μόλις πάψει να στέκει, και σταματά όταν ο καλών πάρει την πρώτη που του κάνει.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field

from shapely.geometry import Point, Polygon

Simeio = tuple[float, float]
EPS = 1e-6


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
    """Μία διάταξη με τον βαθμό της (μικρότερος = καλύτερος), ό,τι έμεινε έξω και τη ζώνη εργασίας της."""

    vathmos: tuple[float, ...]
    theseis: list[Thesi]
    leipoun: tuple[str, ...] = ()
    zwnh: float = 0.0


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
    anoxi_platis: float = 1.0  # νεροχύτης ως τόσο μέσα στον τοίχο λογίζεται κολλητός σε αυτόν
    platos_ntoulapiou: Sequence[float] = ()  # τυποποιημένα πλάτη για νεροχύτη πλατύτερο από το ντουλάπι του
    anoxi_gonias: float = 2.0  # σκαλί σοβά στη γωνία (anoxi_skaliou_toixou_cm των κανόνων)
    zwnes: Sequence[float] = (0.0,)  # βάθη ζώνης εργασίας, από την άνετη προς την ελάχιστη


def epomeno_skelos(toixoi: Sequence[Skelos], sk: Skelos, vathos: float, anoxi: float) -> tuple[Skelos, float] | None:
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
            if min(gonia, piso) >= -anoxi and max(gonia, piso) <= vathos:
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


@dataclass(frozen=True)
class _Pleyra:
    """Ο πάγκος από τη μία πλευρά του νεροχύτη: θέσεις με τη σειρά, στροφές, μακρινές παροχές, αποστάσεις τους."""

    theseis: tuple[Thesi, ...] = ()
    gonies: int = 0
    makria: int = 0
    apost: float = 0.0


@dataclass(frozen=True)
class _Seira:
    """Κομμάτια στη σειρά, ως αλυσίδα: ίδια ουρά = ίδιο αντικείμενο, άρα και ίδιο κλειδί για όσα έχουν υπολογιστεί."""

    k: Kommati
    meta: _Seira | None


def _alysida(seira: Sequence[Kommati], gnostes: dict[tuple[Kommati, ...], _Seira]) -> _Seira | None:
    if not seira:
        return None
    kl = tuple(seira)
    if kl not in gnostes:
        gnostes[kl] = _Seira(kl[0], _alysida(kl[1:], gnostes))
    return gnostes[kl]


@dataclass
class _Stroma:
    """Απλώνει κομμάτια κατά μήκος των τοίχων, γύρω από τα εμπόδια και τις εσωτερικές γωνίες.

    ``xwra(θέση, ζώνη)``: στέκει το κομμάτι εκεί, με τόση ζώνη εργασίας μπροστά του; Κάθε ερώτηση γίνεται μία φορά.
    """

    toixoi: Sequence[Skelos]
    empodia: Sequence[Polygon]
    vathos: float
    zwnh: float
    paroxes: Mapping[str, Sequence[Simeio]]
    anoxi: float
    anoxi_gonias: float
    xwra: Callable[[Thesi, float], bool] | None = None
    _x: dict[tuple[str, int, float, float], bool] = field(default_factory=dict)
    _d: dict[int, list[tuple[float, float]]] = field(default_factory=dict)
    _e: dict[int, tuple[Skelos, float] | None] = field(default_factory=dict)
    _s: dict[tuple[int, int, float, int, int], tuple[_Pleyra, ...]] = field(default_factory=dict)

    # τα σκέλη ζουν όσο και το ``_Stroma`` (toixoi, _e, _an): το id() τους είναι σταθερό κλειδί
    _an: dict[int, Skelos] = field(default_factory=dict)
    _a: dict[tuple[str, int, float, int], bool] = field(default_factory=dict)

    def anapoda(self, sk: Skelos) -> Skelos:
        return self._an.setdefault(id(sk), anapoda(sk))

    def pianei(self, sk: Skelos) -> list[tuple[float, float]]:
        if id(sk) not in self._d:
            self._d[id(sk)] = _diastimata(sk, self.empodia, self.vathos)
        return self._d[id(sk)]

    def xwraei(self, t: Thesi) -> bool:
        if self.xwra is None:
            return True
        kl = (t.n, id(t.sk), round(t.s0, 3), round(t.s1, 3))
        if kl not in self._x:
            self._x[kl] = self.xwra(t, self.zwnh)
        return self._x[kl]

    def epomeno(self, sk: Skelos) -> tuple[Skelos, float] | None:
        if id(sk) not in self._e:
            self._e[id(sk)] = epomeno_skelos(self.toixoi, sk, self.vathos, self.anoxi_gonias)
        return self._e[id(sk)]

    def apeftasto(self, k: Kommati, sk: Skelos, pos: float, gonies: int) -> bool:
        """Το ``k`` μένει μακριά από την παροχή του όπου κι αν μπει, από το ``pos`` του σκέλους και μετά."""
        if k.n not in self.paroxes:
            return False
        kl = (k.n, id(sk), pos, gonies)
        if kl not in self._a:
            olos = Thesi("", sk, pos, max(sk.mhkos, pos), k.vathos)
            epomeno = self.epomeno(sk) if gonies else None
            self._a[kl] = apostasi_paroxis(olos, self.paroxes[k.n]) > self.anoxi and (
                epomeno is None or self.apeftasto(k, epomeno[0], self.vathos, gonies - 1)
            )
        return self._a[kl]

    def strose(self, seira: _Seira | None, sk: Skelos, pos: float, makria: int, gonies: int = 1) -> tuple[_Pleyra, ...]:
        """Κάθε τρόπος να απλωθεί η ``seira`` από το ``pos`` του σκέλους: ίσια, ή στρίβοντας σε ως ``gonies`` γωνίες.

        Μόνο όσοι έχουν ως ``makria`` κομμάτια μακριά από την παροχή τους.
        """
        if seira is None:
            return (_Pleyra(),)
        pos = round(pos, 4)
        kl = (id(seira), id(sk), pos, makria, gonies)
        if kl not in self._s:
            x: _Seira | None = seira
            makrina = 0
            while x is not None:
                makrina += self.apeftasto(x.k, sk, pos, gonies)
                x = x.meta
            self._s[kl] = () if makrina > makria else tuple(self._strose(seira, sk, pos, makria, gonies))
        return self._s[kl]

    def _strose(self, seira: _Seira, sk: Skelos, pos: float, makria: int, gonies: int) -> Iterator[_Pleyra]:
        k, meta = seira.k, seira.meta
        prin, p = [], pos
        while (
            em := next((e for e in self.pianei(sk) if e[0] < p + k.mhkos - EPS and e[1] > p + EPS), None)
        ) is not None:
            prin.append(Thesi("", sk, p, em[1], self.vathos))
            p = em[1]
        if p + k.mhkos <= sk.mhkos + EPS:
            edo = Thesi(k.n, sk, p, p + k.mhkos, k.vathos)
            apost = apostasi_paroxis(edo, self.paroxes[k.n]) if k.n in self.paroxes else 0.0
            menoun = makria - (apost > self.anoxi)
            if menoun >= 0 and all(self.xwraei(t) for t in (*prin, edo)):
                for y in self.strose(meta, sk, p + k.mhkos, menoun, gonies):
                    yield _Pleyra((*prin, edo, *y.theseis), y.gonies, y.makria + makria - menoun, y.apost + apost)
        if gonies == 0 or (epomeno := self.epomeno(sk)) is None:
            return
        neo, gonia = epomeno
        arxi_gonias = sk.mhkos + gonia - self.vathos
        if arxi_gonias < pos - EPS or neo.mhkos < self.vathos + k.mhkos - EPS:
            return
        prin = [Thesi("", sk, pos, arxi_gonias, self.vathos)] if arxi_gonias > pos + EPS else []
        prin.append(Thesi("", sk, arxi_gonias, sk.mhkos + gonia, self.vathos, True))
        if all(self.xwraei(t) for t in prin):
            for y in self.strose(seira, neo, self.vathos, makria, gonies - 1):
                yield _Pleyra((*prin, *y.theseis), y.gonies + 1, y.makria, y.apost)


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
    paroxes: Mapping[str, Sequence[Simeio]],
    empodia: Sequence[Polygon],
    pr: Protimiseis,
    pagkos: str | None = None,
    xwra: Callable[[Thesi, float], bool] | None = None,
) -> Iterator[Diataxi]:
    """Οι διατάξεις γύρω από τον ``neroxytis``, από την καλύτερη προς τη χειρότερη.

    Σειρά: να χωρούν όλα, συσκευές μπροστά στις παροχές τους, άνετη ζώνη εργασίας, προτιμήσεις σειράς, πλάτος πάγκου,
    λιγότερες στροφές, μικρότερες αποστάσεις από τις παροχές, ο νεροχύτης στη μέση του ντουλαπιού του.
    ``ntoulapi``: το ντουλάπι του νεροχύτη. ``alla``: τα υπόλοιπα κομμάτια. ``paroxes``: θέσεις παροχών ανά όνομα
    κομματιού (μετρά η πιο κοντινή). ``pagkos``: το κομμάτι των ``alla`` που είναι σκέτος πάγκος εργασίας και αλλάζει
    πλάτος. ``xwra``: αν ένα κομμάτι στέκει στη θέση του με τόση ζώνη μπροστά του.
    """
    vathos = max([ntoulapi.vathos, *(k.vathos for k in alla if k.vathos <= ntoulapi.vathos + EPS)])
    c = simeia(neroxytis)
    thes = [x for t in toixoi if (x := thesi_ntoulapiou(t, c, ntoulapi, pr)) is not None]
    if not thes:
        return
    stromata = [_Stroma(toixoi, empodia, vathos, z, paroxes, pr.anoxi_paroxis, pr.anoxi_gonias, xwra) for z in pr.zwnes]
    gnostes: dict[tuple[Kommati, ...], _Seira] = {}
    prin_ektos: tuple[str, ...] | None = None
    for k in range(len(pr.ligotero_anagkaia) + 1):  # πρώτα με όλα τα κομμάτια· ό,τι δεν χωρά φεύγει με τη σειρά
        ektos = tuple(a.n for a in alla if any(a.n.startswith(n) for n in pr.ligotero_anagkaia[:k]))
        if ektos == prin_ektos:
            continue
        prin_ektos = ektos
        menoun = [a for a in alla if a.n not in ektos]
        platoi = pr.platos_pagkou if any(a.n == pagkos for a in menoun) else (0.0,)
        seires: dict[int, list[tuple[tuple[Kommati, ...], tuple[Kommati, ...]]]] = {}
        for seira, i in itertools.product(itertools.permutations(menoun), range(len(menoun) + 1)):
            poines = _poines([*(a.n for a in seira[:i]), ntoulapi.n, *(a.n for a in seira[i:])], pr)
            seires.setdefault(poines, []).append((seira[:i][::-1], seira[i:]))
        st0 = stromata[0]
        elaxista = {
            id(t): sum(all(st0.apeftasto(a, v, 0.0, 1) for v in (t, st0.anapoda(t))) for a in menoun) for t, *_ in thes
        }
        for makria, stroma in itertools.product(range(sum(a.n in paroxes for a in menoun) + 1), stromata):
            for poines, (ip, w) in itertools.product(sorted(seires), enumerate(platoi)):
                ap: list[Diataxi] = []
                misa = [tuple(_alysida(_me_platos(x, pagkos, w), gnostes) for x in zeygos) for zeygos in seires[poines]]
                for t, mhkos, kentro, arxes in thes:
                    if makria < elaxista[id(t)]:
                        continue
                    an = stroma.anapoda(t)
                    for s0 in arxes:
                        edo = Thesi(ntoulapi.n, t, s0, s0 + mhkos, ntoulapi.vathos)
                        if any(a < edo.s1 - EPS and b > s0 + EPS for a, b in stroma.pianei(t)) or not stroma.xwraei(
                            edo
                        ):
                            continue
                        for aristera, dexia in misa:
                            for ar in stroma.strose(aristera, an, t.mhkos - s0, makria):
                                for de in stroma.strose(dexia, t, edo.s1, makria - ar.makria):
                                    if ar.makria + de.makria != makria:
                                        continue
                                    apost = round(ar.apost + de.apost, 1)
                                    v = (k, makria, poines, ip, ar.gonies + de.gonies, apost, abs(s0 - kentro))
                                    ap.append(Diataxi(v, [*ar.theseis[::-1], edo, *de.theseis], ektos, stroma.zwnh))
                yield from sorted(ap, key=lambda x: x.vathmos)


def _me_platos(seira: tuple[Kommati, ...], pagkos: str | None, w: float) -> tuple[Kommati, ...]:
    return tuple(Kommati(a.n, w, a.vathos) if a.n == pagkos else a for a in seira)


def _platos_ntoulapiou(platos: float, ntoulapi: Kommati, pr: Protimiseis) -> float | None:
    """Το πιο στενό ντουλάπι που χωρά νεροχύτη πλάτους ``platos``."""
    return next((w for w in (ntoulapi.mhkos, *sorted(pr.platos_ntoulapiou)) if platos <= w + EPS), None)


def thesi_ntoulapiou(
    t: Skelos, c: Sequence[Simeio], ntoulapi: Kommati, pr: Protimiseis
) -> tuple[Skelos, float, float, list[float]] | None:
    """Πού μπαίνει στον τοίχο ``t`` το ντουλάπι που περιέχει τον νεροχύτη ``c``: (τοίχος, μήκος, η κεντρική, όλες)."""
    s, d = [t.s(p) for p in c], [t.d(p) for p in c]
    mhkos = _platos_ntoulapiou(max(s) - min(s), ntoulapi, pr)
    if min(d) < -pr.anoxi_platis - EPS or max(d) > ntoulapi.vathos + EPS or mhkos is None:
        return None
    lo, hi = max(0.0, max(s) - mhkos), min(t.mhkos - mhkos, min(s))
    if hi < lo - EPS:
        return None
    kentro = min(max((min(s) + max(s) - mhkos) / 2, lo), hi)
    vimata = int(max(kentro - lo, hi - kentro) / pr.vima) + 1
    arxes = sorted({round(min(max(kentro + i * pr.vima, lo), hi), 6) for i in range(-vimata, vimata + 1)})
    return t, mhkos, kentro, arxes


def giati_oxi_ntoulapi(
    toixoi: Sequence[Skelos], neroxytis: Polygon, ntoulapi: Kommati, pr: Protimiseis, ana_cm: float = 1.0
) -> str:
    """Γιατί κανένας τοίχος δεν παίρνει το ντουλάπι του νεροχύτη, με τον αριθμό (εκ.) που το δείχνει."""
    c = simeia(neroxytis)
    if any(thesi_ntoulapiou(t, c, ntoulapi, pr) is not None for t in toixoi):
        return "το ντουλάπι του πέφτει πάνω σε πόρτα, κουτί ή άλλο έπιπλο"
    ston_toixo = []  # (πόσο βαθιά φτάνει, πλάτος) στους τοίχους που έχει μπροστά τους
    for t in toixoi:
        s, d = [t.s(p) for p in c], [t.d(p) for p in c]
        if min(d) >= -pr.anoxi_platis - EPS and min(s) >= -EPS and max(s) <= t.mhkos + EPS:
            ston_toixo.append((max(d), max(s) - min(s)))
    if not ston_toixo:
        return "δεν έχει τοίχο πίσω του"
    vathos, platos = min(ston_toixo)
    if vathos > ntoulapi.vathos + EPS:
        return (
            f"φτάνει {vathos / ana_cm:.0f} εκ. από τον τοίχο και το ντουλάπι έχει βάθος {ntoulapi.vathos / ana_cm:.0f}"
        )
    if _platos_ntoulapiou(platos, ntoulapi, pr) is None:
        megisto = max([ntoulapi.mhkos, *pr.platos_ntoulapiou])
        return f"έχει πλάτος {platos / ana_cm:.0f} εκ. και το φαρδύτερο ντουλάπι είναι {megisto / ana_cm:.0f}"
    return "ο τοίχος του είναι πιο κοντός από το ντουλάπι"


def apostasi_paroxis(t: Thesi, paroxes: Sequence[Simeio]) -> float:
    """Πόσο έξω από το κομμάτι της πέφτει η πιο κοντινή από τις παροχές του, κατά μήκος του τοίχου (0: πίσω του)."""
    return min(max(t.s0 - (s := t.sk.s(p)), s - t.s1, abs(t.sk.d(p)) - t.vathos, 0.0) for p in paroxes)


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
    kommatia: Sequence[tuple[str, Polygon]],
    neroxytis: Polygon,
    paroxes: Mapping[str, Sequence[Simeio]],
    seira: Sequence[str],
    anoxi_paroxis: float,
) -> dict[str, str]:
    """Ποιο κομμάτι κουζίνας του μοντέλου είναι τι: ``{κλειδί κομματιού: τύπος}``.

    Πρώτα το κομμάτι που περιέχει τον νεροχύτη (``seira[0]``), μετά όσα έχουν παροχή ως ``anoxi_paroxis`` από αυτά:
    παροχή πιο μακριά δεν δίνει ρόλο σε κανένα κομμάτι. Τα υπόλοιπα παίρνουν τους τύπους της ``seira`` που
    περισσεύουν, από το πιο κοντινό στον νεροχύτη προς τα έξω· ο τελευταίος τύπος (ψυγείο) πάει στο πιο μακρινό.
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
        _, _, kl = min(
            ((g.distance(p), g.centroid.distance(p), k) for k, g in menoun.items() for p in map(Point, paroxes[t])),
            default=(math.inf, 0.0, ""),
        )
        if kl and min(menoun[kl].distance(Point(p)) for p in paroxes[t]) <= anoxi_paroxis:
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
