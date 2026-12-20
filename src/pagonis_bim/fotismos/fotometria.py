"""Φωτομετρία φωτιστικού (τύπος C): EULUMDAT (.ldt), IES LM-63 (.ies) και ``IfcLightIntensityDistribution``.

Όλες οι μορφές καταλήγουν σε ``Fotometria``: γωνίες επιπέδων C και γωνίες γ (μοίρες, αύξουσες) και ένταση σε
**απόλυτα cd**. Η συμμετρία βγαίνει από το εύρος των αποθηκευμένων επιπέδων C:
``[0]`` περιστροφική · ``0–90`` ως προς τα δύο επίπεδα · ``0–180`` ως προς C0–C180 · ``90–270`` ως προς C90–C270 ·
αλλιώς πλήρης (0–360, με αναδίπλωση). Ένταση ανάμεσα σε γωνίες: γραμμική παρεμβολή και στις δύο διευθύνσεις·
γ έξω από τις μετρημένες γωνίες ⇒ 0 cd.

Μονάδες: EULUMDAT cd/klm × (ροή του 1ου σετ λαμπτήρων / 1000) × συντελεστής μετατροπής (γραμμή 24)·
IES cd × πολλαπλασιαστής × ballast factor· IFC cd/lm × ``LuminousFlux`` της πηγής.
"""

from __future__ import annotations

import bisect
import itertools
import re
from dataclasses import dataclass

_ANOXI = 1e-6


@dataclass(frozen=True)
class Fotometria:
    c_moires: tuple[float, ...]
    gamma_moires: tuple[float, ...]
    entasi_cd: tuple[tuple[float, ...], ...]  # [επίπεδο C][γωνία γ]
    roi_lm: float | None = None  # ροή λαμπτήρων της φωτομετρίας (για σύγκριση με το IFC)

    def __post_init__(self) -> None:
        if not self.c_moires or not self.gamma_moires:
            raise ValueError("φωτομετρία χωρίς γωνίες")
        if len(self.entasi_cd) != len(self.c_moires) or any(len(g) != len(self.gamma_moires) for g in self.entasi_cd):
            raise ValueError("ο πίνακας εντάσεων δεν ταιριάζει με τις γωνίες")
        for seira in (self.c_moires, self.gamma_moires):
            if any(b <= a for a, b in itertools.pairwise(seira)):
                raise ValueError("οι γωνίες πρέπει να είναι αύξουσες")

    @property
    def symmetria(self) -> str:
        """peristrofiki · tetarto (0–90) · c0_180 · c90_270 · pliris."""
        arxi, telos = self.c_moires[0], self.c_moires[-1]
        if len(self.c_moires) == 1:
            return "peristrofiki"
        if abs(arxi) < _ANOXI and abs(telos - 90.0) < _ANOXI:
            return "tetarto"
        if abs(arxi) < _ANOXI and abs(telos - 180.0) < _ANOXI:
            return "c0_180"
        if abs(arxi - 90.0) < _ANOXI and abs(telos - 270.0) < _ANOXI:
            return "c90_270"
        return "pliris"

    def _c_topika(self, c: float) -> float:
        """Φέρνει τη γωνία C στο αποθηκευμένο εύρος, κατά τη συμμετρία."""
        c %= 360.0
        eidos = self.symmetria
        if eidos == "tetarto":
            c = 360.0 - c if c > 180.0 else c
            return 180.0 - c if c > 90.0 else c
        if eidos == "c0_180":
            return 360.0 - c if c > 180.0 else c
        if eidos == "c90_270":
            return c if 90.0 <= c <= 270.0 else (540.0 - c) % 360.0
        return c

    def _seira_gamma(self, i: int, gamma: float) -> float:
        g = self.gamma_moires
        if gamma < g[0] - _ANOXI or gamma > g[-1] + _ANOXI:
            return 0.0
        j = min(max(bisect.bisect_right(g, gamma) - 1, 0), len(g) - 1)
        if j == len(g) - 1:
            return self.entasi_cd[i][j]
        t = (gamma - g[j]) / (g[j + 1] - g[j])
        return self.entasi_cd[i][j] * (1 - t) + self.entasi_cd[i][j + 1] * t

    def entasi(self, c: float, gamma: float) -> float:
        """Ένταση (cd) στη διεύθυνση (C, γ), σε μοίρες· γ = 0 ο ναδίρ του φωτιστικού."""
        c = self._c_topika(c)
        cs = self.c_moires
        if len(cs) == 1:
            return self._seira_gamma(0, gamma)
        pliris = self.symmetria == "pliris"
        if c <= cs[0] or c >= cs[-1]:
            if not pliris:
                return self._seira_gamma(0 if c <= cs[0] else len(cs) - 1, gamma)
            # αναδίπλωση από το τελευταίο επίπεδο στο πρώτο (+360)
            kato, pano = len(cs) - 1, 0
            apo, eos = cs[-1], cs[0] + 360.0
            cc = c if c >= cs[-1] else c + 360.0
            if eos - apo < _ANOXI:
                return self._seira_gamma(0, gamma)
            t = (cc - apo) / (eos - apo)
        else:
            kato = bisect.bisect_right(cs, c) - 1
            pano = kato + 1
            t = (c - cs[kato]) / (cs[pano] - cs[kato])
        return self._seira_gamma(kato, gamma) * (1 - t) + self._seira_gamma(pano, gamma) * t


def _apothikevmena(c_ola: list[float], isym: int) -> list[float]:
    nc = len(c_ola)
    if isym == 0:
        return c_ola
    if isym == 1:
        return [0.0]
    if isym == 2:
        return c_ola[: nc // 2 + 1]
    if isym == 3:
        return c_ola[nc // 4 : nc // 4 + nc // 2 + 1]
    if isym == 4:
        return c_ola[: nc // 4 + 1]
    raise ValueError(f"EULUMDAT: άγνωστη συμμετρία Isym={isym}")


def _arithmos(keimeno: str) -> float:
    return float(keimeno.strip().replace(",", "."))


def diavase_ldt(periexomeno: bytes) -> Fotometria:
    """EULUMDAT (μορφή γραμμών του προτύπου): ροή του 1ου σετ λαμπτήρων, γωνίες, cd/klm."""
    grammes = periexomeno.decode("latin-1").splitlines()
    try:
        isym = int(_arithmos(grammes[2]))
        nc = int(_arithmos(grammes[3]))
        ng = int(_arithmos(grammes[5]))
        metatropi = _arithmos(grammes[23]) or 1.0
        n_set = int(_arithmos(grammes[25]))
        if n_set < 1:
            raise ValueError("EULUMDAT: κανένα σετ λαμπτήρων")
        roi = _arithmos(grammes[26 + 2 * n_set])  # γραμμές 26a…26f: πλήθος, τύπος, ροή …
        thesi = 26 + 6 * n_set + 10  # μετά τους 10 λόγους άμεσης ροής
        c_ola = [_arithmos(x) for x in grammes[thesi : thesi + nc]]
        thesi += nc
        gammes = [_arithmos(x) for x in grammes[thesi : thesi + ng]]
        thesi += ng
        c = _apothikevmena(c_ola, isym)
        times = [_arithmos(x) for x in grammes[thesi : thesi + len(c) * ng]]
    except (IndexError, ValueError) as e:
        raise ValueError(f"EULUMDAT: λάθος μορφή ({e})") from e
    if len(c_ola) != nc or len(gammes) != ng or len(times) != len(c) * ng:
        raise ValueError("EULUMDAT: λιγότερες τιμές από όσες δηλώνει η κεφαλίδα")
    k = abs(roi) / 1000.0 * metatropi
    pinakas = tuple(tuple(times[i * ng + j] * k for j in range(ng)) for i in range(len(c)))
    return Fotometria(tuple(c), tuple(gammes), pinakas, abs(roi))


def diavase_ies(periexomeno: bytes) -> Fotometria:
    """IES LM-63 (1995 / 2002), φωτομετρία τύπου C, ``TILT=NONE``."""
    keimeno = periexomeno.decode("latin-1")
    m = re.search(r"^\s*TILT\s*=\s*(\S+)", keimeno, re.MULTILINE)
    if m is None:
        raise ValueError("IES: λείπει η γραμμή TILT")
    if m.group(1).upper() != "NONE":
        raise ValueError(f"IES: TILT={m.group(1)} δεν υποστηρίζεται (μόνο TILT=NONE)")
    try:
        t = [float(x) for x in re.split(r"[\s,]+", keimeno[m.end() :].strip()) if x]
        n_lamp, lm_lamp, pol, n_v, n_h, typos = t[0], t[1], t[2], int(t[3]), int(t[4]), int(t[5])
        ballast = t[10]
        thesi = 13
        v = t[thesi : thesi + n_v]
        thesi += n_v
        h = t[thesi : thesi + n_h]
        thesi += n_h
        times = t[thesi : thesi + n_v * n_h]
    except (IndexError, ValueError) as e:
        raise ValueError(f"IES: λάθος μορφή ({e})") from e
    if typos != 1:
        raise ValueError(f"IES: φωτομετρία τύπου {typos}· υποστηρίζεται μόνο ο τύπος C (1)")
    if len(v) != n_v or len(h) != n_h or len(times) != n_v * n_h:
        raise ValueError("IES: λιγότερες τιμές από όσες δηλώνει η κεφαλίδα")
    k = pol * ballast
    pinakas = tuple(tuple(times[i * n_v + j] * k for j in range(n_v)) for i in range(n_h))
    roi = n_lamp * lm_lamp if lm_lamp > 0 else None
    return Fotometria(tuple(h), tuple(v), pinakas, roi)


def diavase_arxeio(onoma: str, periexomeno: bytes) -> Fotometria:
    """Κατά την κατάληξη: ``.ldt`` ⇒ EULUMDAT, ``.ies`` ⇒ IES."""
    katalixi = onoma.lower().rsplit(".", 1)[-1]
    if katalixi == "ldt":
        return diavase_ldt(periexomeno)
    if katalixi == "ies":
        return diavase_ies(periexomeno)
    raise ValueError(f"άγνωστη μορφή φωτομετρίας: {onoma} (μόνο .ldt / .ies)")
