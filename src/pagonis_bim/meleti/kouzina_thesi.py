"""ΚΟΥΖ-01 (#530): η κουζίνα με τους κανόνες του ``kouzina_kanones`` (ADR-0004).

* Κουζίνα του μοντέλου: μόνο έλεγχος (``ΠΡΟΣΟΧΗ`` με πρόταση), καμία μετακίνηση.
* Χωρίς κουζίνα στο μοντέλο: η σειρά του πάγκου και η θέση της (ευθεία ή Γ) με τον μικρότερο βαθμό.
"""

from __future__ import annotations

import itertools
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from shapely.geometry import Polygon

from . import kouzina_kanones as kkz
from .prothema import oikogeneia
from .topothetisi import Toixos, Topothetis, Xoros, _orth
from .xwroi import polygono


@dataclass(frozen=True)
class Thesi:
    """Κομμάτι του πάγκου στη θέση του: τοίχος, [s0, s1] κατά μήκος, εγγραφή του JSON."""

    t: Toixos
    s0: float
    s1: float
    e: Mapping[str, Any]


@dataclass(frozen=True)
class Seira:
    """Υποψήφια σειρά του πάγκου (μία διάσταση) με τον βαθμό της· μικρότερος = καλύτερος."""

    vathmos: float
    seira: list[Mapping[str, Any]]
    paravaseis: list[tuple[str, str]]
    seira_gen: int


@dataclass(frozen=True)
class Diataxi:
    """Η κουζίνα στη θέση της: κομμάτια, ζώνες εργασίας, ό,τι δεν τηρείται, ευθεία ή Γ."""

    vathmos: float
    theseis: list[Thesi]
    zwnes: list[Polygon]
    paravaseis: list[tuple[str, str]]
    morfi: str
    zd: float


# υποψήφιες σειρές του πάγκου ανά (κομμάτια, κανόνες, κλίμακα): ίδιες για κάθε κουζίνα της διεργασίας
_SEIRES: dict[str, dict[float, list[Seira]]] = {}


class KouzinaThesi:
    """Η κουζίνα ενός χώρου, πάνω στον τοποθετητή."""

    def __init__(self, tp: Topothetis) -> None:
        self.tp = tp
        self.k = tp.k
        self.cm = tp.cm
        self.ygra = tp.ygra
        self.kk = kkz.KanonesKouzinas.apo(tp.kan, tp.k)

    def _kommati(self, e: Mapping[str, Any]) -> kkz.Kommati:
        return kkz.kommati(self.kk, str(e["n"]), self.cm(e["platos"]), float(e["y"][1]))

    def _vathmos_seiras(self, seira: list[Mapping[str, Any]]) -> tuple[float, list[kkz.Paravasi]]:
        plevres, psila = kkz.plevres_seiras([self._kommati(e) for e in seira])
        par = kkz.paravaseis(self.kk, plevres, psila)
        return self.kk.v_paravasis * len(par), par

    def _seires(self, pagkos: list[Mapping[str, Any]]) -> dict[float, list[Seira]]:
        """Οι υποψήφιες σειρές του πάγκου, οι καλύτερες ``ypopsifies_seires`` ανά συνολικό μήκος.

        Το ψηλό κομμάτι (ψυγείο) σε μία από τις δύο άκρες, μεταθέσεις των υπολοίπων και ως ``megisto_prostheton``
        πρόσθετα κομμάτια πάγκου (πλάτη ``platos_prostheton_cm``, EN 1116) σε οποιαδήποτε θέση.
        """
        kk = self.kk
        psila = [e for e in pagkos if float(e["y"][1]) > kk.ypsos_pagkou]
        mesa = [e for e in pagkos if float(e["y"][1]) <= kk.ypsos_pagkou]
        metatheseis: list[tuple[Mapping[str, Any], ...]] = (
            list(itertools.permutations(mesa)) if len(mesa) <= 6 else [tuple(mesa), tuple(reversed(mesa))]
        )
        vaseis: list[list[Mapping[str, Any]]] = [list(pagkos)]
        for m in metatheseis:
            if not psila:
                vaseis.append(list(m))
            elif len(psila) == 1:
                vaseis += [[psila[0], *m], [*m, psila[0]]]
            elif len(psila) == 2:
                vaseis += [[psila[0], *m, psila[1]], [psila[1], *m, psila[0]]]
        ergasias = next((e for e in mesa if kk.kentro(str(e["n"])) is None and "ΠΑΓΚΟΣ" in str(e["n"]).upper()), None)
        prostheta: list[Mapping[str, Any]] = []
        if ergasias is not None:
            for w in kk.prostheta:
                wc = round(w / self.k)
                n = re.sub(r"_\d+$", "", str(ergasias["n"])) + f"_{wc}"
                prostheta.append({**ergasias, "n": n, "platos": wc, "prostheto": True})
        eida: set[tuple[str, ...]] = set()
        ana_mhkos: dict[float, list[Seira]] = {}

        def prosthese(seira: list[Mapping[str, Any]]) -> bool:
            kleidi = tuple(str(e["n"]) for e in seira)
            if kleidi in eida:
                return False
            eida.add(kleidi)
            vathmos, par = self._vathmos_seiras(seira)
            extra = sum(self.cm(e["platos"]) for e in seira if e.get("prostheto"))
            mhkos = round(sum(self.cm(e["platos"]) for e in seira), 6)
            ana_mhkos.setdefault(mhkos, []).append(Seira(vathmos + kk.v_mhkous * extra, seira, par, len(eida)))
            return True

        epipedo = [v for v in vaseis if prosthese(v)]
        for _ in range(kk.megisto_prostheton if prostheta else 0):
            nea: list[list[Mapping[str, Any]]] = []
            for seira in epipedo:
                for i in range(len(seira) + 1):
                    if (i == 0 and seira and seira[0] in psila) or (i == len(seira) and seira and seira[-1] in psila):
                        continue
                    for p in prostheta:
                        s = [*seira[:i], p, *seira[i:]]
                        if prosthese(s):
                            nea.append(s)
            epipedo = nea
        return {L: sorted(v, key=lambda s: (s.vathmos, s.seira_gen))[: kk.ypopsifies] for L, v in ana_mhkos.items()}

    def _ygros_toixos(self, theseis: list[Thesi]) -> float:
        """Μπόνους (αρνητικός βαθμός) όταν ο νεροχύτης είναι στον τοίχο υγρού χώρου (κριτήριο, όχι απαγόρευση)."""
        kk = self.kk
        for th in theseis:
            if kk.kentro(str(th.e["n"])) == "ΝΕΡΟΧΥΤΗΣ":
                g = self._kouti(th)
                if any(g.distance(y) <= kk.apostasi_ygrou for y in self.ygra):
                    return -kk.v_ygrou
        return 0.0

    def _thesi_vathmos(
        self, x: Xoros, perigramma: list[Polygon], zwnes: list[Polygon], trig: Polygon | None
    ) -> tuple[float, list[kkz.Paravasi]]:
        """Βαθμός της θέσης: παράθυρο (ADG 4D-2) και κύρια διέλευση (ADG 4D-1 / NKBA)."""
        kk = self.kk
        v, par = 0.0, []
        if x.parathyra:
            makrytero = max(min(g.distance(p) for p in x.parathyra) for g in perigramma)
            if makrytero > kk.parathyro + kk.anoxi:
                v += kk.v_paravasis
                par.append(
                    (
                        f"η κουζίνα απέχει {kk.cm(makrytero)} εκ. από παράθυρο (NSW ADG 4D-2 ≤ {kk.cm(kk.parathyro)})",
                        "ο πάγκος πιο κοντά στο παράθυρο",
                    )
                )
        grammes = kkz.grammes_dielefsis([g for g, _ in x.plaisia])
        if grammes and (
            any(kkz.dielefsi(kk, grammes, z) for z in zwnes) or (trig is not None and kkz.dielefsi(kk, grammes, trig))
        ):
            v += kk.v_paravasis
            par.append(
                (
                    "η κύρια διέλευση (πόρτα – πόρτα) περνά από τη ζώνη εργασίας της κουζίνας (NSW ADG 4D-1 / NKBA)",
                    "ο πάγκος έξω από τη γραμμή πόρτα – πόρτα",
                )
            )
        return v, par

    def _kouti(self, th: Thesi) -> Polygon:
        return _orth(th.t, th.s0, th.s1, 0, self.cm(th.e["vathos"]))

    def _seires_ola(self, pagkos: list[Mapping[str, Any]]) -> dict[float, list[Seira]]:
        """Οι σειρές, μία φορά ανά (κομμάτια, κανόνες, κλίμακα) για όλη τη διεργασία."""
        kleidi = json.dumps(
            [pagkos, self.tp.kan.get("kouzina"), self.k], sort_keys=True, ensure_ascii=False, default=str
        )
        if kleidi not in _SEIRES:
            _SEIRES[kleidi] = self._seires(pagkos)
        return _SEIRES[kleidi]

    def kalyteri(self, x: Xoros, pagkos: list[Mapping[str, Any]], zd: float) -> Diataxi | None:
        """Η διάταξη (ευθεία ή Γ) με τον μικρότερο βαθμό· σε ισοβαθμία η ευθεία, μετά η πρώτη θέση."""
        kk = self.kk
        seires = self._seires_ola(pagkos)
        # το μπόνους του υγρού τοίχου μετρά στο κάτω όριο μόνο αν υπάρχει υγρός χώρος δίπλα
        bonus = kk.v_ygrou if any(x.q.distance(y) <= kk.apostasi_ygrou for y in self.ygra) else 0.0
        kalyteri: Diataxi | None = None

        def kalyterh(v: float) -> bool:
            return kalyteri is None or v < kalyteri.vathmos - 1e-9

        # ο έλεγχος χώρου είναι μονότονος ως προς το μήκος (ίδιο βάθος):
        # (τοίχος, s) → (μέγιστο μήκος που χωρά, ελάχιστο που δεν χωρά)
        oria: dict[tuple[int, float], tuple[float, float]] = {}
        mhkh = sorted(seires, key=lambda L: (seires[L][0].vathmos, L))
        for L in mhkh:
            if not kalyterh(seires[L][0].vathmos - bonus):
                continue
            dmax = max(self.cm(e["vathos"]) for e in seires[L][0].seira)
            for t, s in self.tp._theseis(x, L):
                if not kalyterh(seires[L][0].vathmos - bonus):
                    break
                kl = (id(t), round(s, 4))
                ok, oxi = oria.get(kl, (0.0, math.inf))
                if oxi - 1e-9 <= L:
                    continue
                zwnh = _orth(t, s, s + L, dmax, dmax + zd)
                env = _orth(t, s, s + L, 0, dmax)
                if ok + 1e-9 < L:
                    if not self.tp._xwraei(x, [env], [zwnh], True):
                        oria[kl] = (ok, min(oxi, L))
                        continue
                    oria[kl] = (L, oxi)
                v_th, par_th = self._thesi_vathmos(x, [env], [zwnh], None)
                for sr in seires[L]:
                    if not kalyterh(sr.vathmos + v_th - bonus):
                        break
                    theseis, s1 = [], s
                    for e in sr.seira:
                        theseis.append(Thesi(t, s1, s1 + self.cm(e["platos"]), e))
                        s1 += self.cm(e["platos"])
                    v = sr.vathmos + v_th + self._ygros_toixos(theseis)
                    if kalyterh(v):
                        kalyteri = Diataxi(v, theseis, [zwnh], sr.paravaseis + par_th, "ευθεία", zd)
        return self._gwnia(x, seires, zd, kalyteri, bonus)

    def _gwnies(self, x: Xoros) -> list[tuple[Toixos, Toixos]]:
        """Οι κυρτές γωνίες του χώρου: το τέλος του t1 είναι η αρχή του t2 και το t2 πάει προς τα μέσα του t1."""
        out = []
        for t1 in x.toixoi:
            telos = (t1.a[0] + t1.u[0] * t1.mhkos, t1.a[1] + t1.u[1] * t1.mhkos)
            for t2 in x.toixoi:
                if t2 is t1 or math.dist(telos, t2.a) > self.cm(1.0):
                    continue
                if t2.u[0] * t1.n[0] + t2.u[1] * t1.n[1] > 0.99:
                    out.append((t1, t2))
        return out

    def _gwnia(
        self, x: Xoros, seires: dict[float, list[Seira]], zd: float, kalyteri: Diataxi | None, bonus: float
    ) -> Diataxi | None:
        """Διάταξη Γ: η σειρά σπάει σε δύο σκέλη με γωνιακό κομμάτι c × c στη γωνία."""
        kk = self.kk
        gwnies = self._gwnies(x)
        if not gwnies:
            return kalyteri
        xwraei: dict[tuple[int, int, float, float], bool] = {}
        oles = sorted((sr for v in seires.values() for sr in v), key=lambda s: (s.vathmos, s.seira_gen))
        for sr in oles:
            if kalyteri is not None and sr.vathmos + kk.v_gwnias - bonus >= kalyteri.vathmos - 1e-9:
                break
            mesa = [e for e in sr.seira if float(e["y"][1]) <= kk.ypsos_pagkou]
            if not mesa:
                continue
            c = max(self.cm(e["vathos"]) for e in mesa)
            dmax = max(self.cm(e["vathos"]) for e in sr.seira)
            gw = {"n": kk.onoma_gwnias, "platos": round(c / self.k), "vathos": round(c / self.k)}
            gw["y"] = [0, kk.ypsos_pagkou]
            for k in range(1, len(sr.seira)):
                seira = [*sr.seira[:k], gw, *sr.seira[k:]]
                v1, par1 = self._vathmos_seiras(seira)
                extra = sum(self.cm(e["platos"]) for e in sr.seira if e.get("prostheto"))
                v1 += kk.v_mhkous * extra + kk.v_gwnias
                if kalyteri is not None and v1 - bonus >= kalyteri.vathmos - 1e-9:
                    continue
                a = sum(self.cm(e["platos"]) for e in sr.seira[:k]) + c
                b = sum(self.cm(e["platos"]) for e in sr.seira[k:])
                for i1, (t1, t2) in enumerate(gwnies):
                    if a > t1.mhkos + 1e-9 or c + b > t2.mhkos + 1e-9:
                        continue
                    L1 = t1.mhkos
                    zwnes = [_orth(t1, L1 - a, L1 - c, dmax, dmax + zd), _orth(t2, c, c + b, dmax, dmax + zd)]
                    kleidi = (i1, 0, round(a, 3), round(b, 3))
                    koutia = [_orth(t1, L1 - a, L1, 0, dmax), _orth(t2, c, c + b, 0, dmax)]
                    if kleidi not in xwraei:
                        xwraei[kleidi] = self.tp._xwraei(x, koutia, zwnes, True)
                    if not xwraei[kleidi]:
                        continue
                    theseis, s1 = [], L1 - a
                    for e in sr.seira[:k]:
                        theseis.append(Thesi(t1, s1, s1 + self.cm(e["platos"]), e))
                        s1 += self.cm(e["platos"])
                    theseis.append(Thesi(t1, L1 - c, L1, gw))
                    s1 = c
                    for e in sr.seira[k:]:
                        theseis.append(Thesi(t2, s1, s1 + self.cm(e["platos"]), e))
                        s1 += self.cm(e["platos"])
                    kentra = {}
                    for th in theseis:
                        kentro = kk.kentro(str(th.e["n"]))
                        if kentro is not None and kentro not in kentra:
                            g = self._kouti(th).centroid
                            kentra[kentro] = (g.x, g.y)
                    trig = kkz.trigono_polygono(kk, kentra)
                    par = par1 + kkz.trigono(kk, kentra)
                    v = v1 + kk.v_paravasis * (len(par) - len(par1))
                    v2, par2 = self._thesi_vathmos(x, koutia, zwnes, trig)
                    v2 += self._ygros_toixos(theseis)
                    if kalyteri is None or v + v2 < kalyteri.vathmos - 1e-9:
                        kalyteri = Diataxi(v + v2, theseis, zwnes, par + par2, "Γ", zd)
        return kalyteri

    def valle(self, x: Xoros, di: Diataxi, stasi: list[Mapping[str, Any]]) -> None:
        """Βάζει τη διάταξη: κομμάτια, ζώνες, πάνω ντουλάπια και ό,τι δεν τηρείται ως ΠΡΟΣΟΧΗ με πρόταση."""
        for th in di.theseis:
            self.tp._epiplo(x, str(th.e["n"]), self._kouti(th), [float(v) for v in th.e["y"]])
        zd = round(di.zd / self.k)
        for z in di.zwnes:
            self.tp._zwnh(x, f"ΖΩΝΗ_ΠΑΓΚΟΥ {zd}", z)
        toixoi = [
            [(str(th.e["n"]), float(th.e["y"][1]), th.t, th.s0, th.s1) for th in omada]
            for _, omada in itertools.groupby(di.theseis, key=lambda th: id(th.t))
        ]
        self.tp._pano(x, stasi, toixoi)
        for keimeno, protasi in di.paravaseis:
            self.tp._prosoxh(x, f"{keimeno} — πρόταση: {protasi}")

    def _prosoxh_ifc(self, x: Xoros, keimeno: str, protasi: str) -> None:
        self.tp.ap.res.append(["ΠΡΟΣΟΧΗ", f"{x.onoma}: {keimeno} — πρόταση: {protasi} ({self.kk.endeixi_ifc})"])

    def elegxos(self, x: Xoros) -> None:
        """Κουζίνα του μοντέλου: μένει όπου την έβαλε ο μηχανικός· ό,τι δεν τηρείται βγαίνει ΠΡΟΣΟΧΗ."""
        kk = self.kk
        dapedo: list[tuple[str, Polygon, float]] = []
        for e in x.apo_ifc:
            g = polygono(e.get("p"))
            if g is not None and float(e.get("y0") or 0.0) < kk.ypsos_pagkou:
                dapedo.append((str(e.get("n") or ""), g, float(e.get("y1") or 0.0)))
        kouzina = [d for d in dapedo if kk.anhkei(d[0]) or oikogeneia(d[0], self.tp.kan) == "ΚΟΥΖ"]
        if not kouzina or not x.toixoi:
            return
        koutia = [g for _, g, _ in dapedo]
        an = kkz.analyse(kk, x.toixoi, kouzina)
        par = kkz.paravaseis(kk, an.plevres, an.psila)
        toixoi_kentrwn = {an.toix[i] for i, km in enumerate(an.kommatia) if km.kentro is not None}
        if len(toixoi_kentrwn) > 1:
            par += kkz.trigono(kk, an.kentra)
        trig = kkz.trigono_polygono(kk, an.kentra)
        mprosta: list[Polygon] = []
        for ti, idx in an.omades.items():
            t = x.toixoi[ti]
            pr = [kkz.provoli(an.g[i], t) for i in idx]
            s0, s1, dmax = min(p[0] for p in pr), max(p[1] for p in pr), max(p[2] for p in pr)
            own = {id(an.g[i]) for i in idx}
            kathetoi = {
                id(an.g[j])
                for tj, jdx in an.omades.items()
                if abs(x.toixoi[tj].u[0] * t.u[0] + x.toixoi[tj].u[1] * t.u[1]) < 0.5
                for j in jdx
            }
            alla = [g for g in koutia if id(g) not in own and id(g) not in kathetoi]
            ok = None
            for vathos in (kk.elefthero, kk.elaxisto_elefthero):
                z = _orth(t, s0, s1, dmax, dmax + vathos)
                if self.tp._mesa(x, z) and not any(z.intersection(g).area > self.tp.tol for g in alla):
                    ok = vathos
                    break
            mprosta.append(_orth(t, s0, s1, dmax, dmax + kk.elaxisto_elefthero))
            if ok is None:
                par.append(
                    (
                        f"ελεύθερο μπροστά στον πάγκο κάτω από {kk.cm(kk.elaxisto_elefthero)} εκ. (NKBA)",
                        f"ελεύθερο {kk.cm(kk.elefthero)} εκ. μπροστά στον πάγκο (ADM τ.1 §2.24)",
                    )
                )
            elif ok < kk.elefthero:
                par.append(
                    (
                        f"ελεύθερο μπροστά στον πάγκο κάτω από {kk.cm(kk.elefthero)} εκ. (ADM τ.1 §2.24)",
                        f"ελεύθερο {kk.cm(kk.elefthero)} εκ. μπροστά στον πάγκο",
                    )
                )
        grammes = kkz.grammes_dielefsis([g for g, _ in x.plaisia])
        if grammes and (
            (trig is not None and kkz.dielefsi(kk, grammes, trig)) or any(kkz.dielefsi(kk, grammes, z) for z in mprosta)
        ):
            par.append(
                (
                    "η κύρια διέλευση (πόρτα – πόρτα) περνά από τη ζώνη εργασίας της κουζίνας (NSW ADG 4D-1 / NKBA)",
                    "ο πάγκος ή οι πόρτες έξω από τη γραμμή διέλευσης",
                )
            )
        if x.parathyra:
            makrytero = max(min(g.distance(p) for p in x.parathyra) for _, g, _ in kouzina)
            if makrytero > kk.parathyro + kk.anoxi:
                par.append(
                    (
                        f"η κουζίνα απέχει {kk.cm(makrytero)} εκ. από παράθυρο (NSW ADG 4D-2 ≤ {kk.cm(kk.parathyro)})",
                        "ο πάγκος πιο κοντά στο παράθυρο",
                    )
                )
        for keimeno, protasi in par:
            self._prosoxh_ifc(x, keimeno, protasi)
