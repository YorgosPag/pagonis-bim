"""ΜΕΛ-ΟΛΑ φάση 2β (pagonis-elegxoi#454): αυτόματη τοποθέτηση επίπλων ανά τύπο δωματίου.

Διαβάζει τα δωμάτια και τα ανοίγματα της σελίδας (``meleti_akinitou``) και τους κανόνες του
``kanones_domation.json``· γράφει ``epipla`` και ``zwnes`` στο σχήμα του χειροποίητου A-DI-2.03 και, για ό,τι
δεν χωρά, μια γραμμή ``ΠΡΟΣΟΧΗ`` (καμία απόκρυψη). Κάθε έπιπλο σημειώνεται «αυτόματη πρόταση — προς έλεγχο».

Οι έλεγχοι κατά την τοποθέτηση είναι οι ίδιοι με του ``epipla_sxhmatika.py``: μέσα στον χώρο, κουτί × κουτί,
κουτί × ζώνη, ζώνη × κουτί, και καμία θέση στο τόξο / τη ζώνη μιας πόρτας ή (για ψηλά έπιπλα) μπροστά σε παράθυρο.
Μονάδες: συντεταγμένες της σελίδας· οι διαστάσεις των κανόνων (εκ.) κλιμακώνονται με ``ana_metro / 100``.
"""

from __future__ import annotations

import itertools
import json
import math
import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import LineString, Point, Polygon

from . import kanones as kn
from . import kouzina as kz

Simeio = tuple[float, float]


@dataclass
class Toixos:
    """Πλευρά του χώρου: αρχή, μοναδιαίο κατά μήκος, μοναδιαίο προς τα μέσα, μήκος."""

    a: Simeio
    u: Simeio
    n: Simeio
    mhkos: float


@dataclass
class Xoros:
    """Ένα δωμάτιο της σελίδας και ό,τι έχει ήδη τοποθετηθεί μέσα του."""

    onoma: str
    id: str
    katigoria: str
    q: Polygon
    toixoi: list[Toixos]
    portes: list[Polygon]
    parathyra: list[Polygon]
    ypsos: float
    plaisia: list[tuple[LineString, float]] = field(default_factory=list)  # πόρτα, ελάχιστη απόσταση (έλεγχος 5)
    kouti: list[Polygon] = field(default_factory=list)
    zwnes: list[Polygon] = field(default_factory=list)
    krevatia: list[Polygon] = field(default_factory=list)  # για την κρίσιμη απόσταση κρεβάτι – ντουλάπα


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


@dataclass
class Apotelesma:
    """Τα νέα στοιχεία της σελίδας."""

    epipla: list[dict[str, Any]] = field(default_factory=list)
    zwnes: list[dict[str, Any]] = field(default_factory=list)
    res: list[list[str]] = field(default_factory=list)


def _orth(t: Toixos, s0: float, s1: float, d0: float, d1: float) -> Polygon:
    """Ορθογώνιο κατά μήκος του τοίχου: [s0, s1] κατά μήκος, [d0, d1] προς τα μέσα."""
    (ax, ay), (ux, uy), (nx, ny) = t.a, t.u, t.n
    return Polygon([(ax + ux * s + nx * d, ay + uy * s + ny * d) for s, d in ((s0, d0), (s1, d0), (s1, d1), (s0, d1))])


def _toixoi(q: Polygon, elaxisto: float) -> list[Toixos]:
    c = list(q.exterior.coords)[:-1]
    ap = []
    for i, a in enumerate(c):
        b = c[(i + 1) % len(c)]
        mhkos = math.dist(a, b)
        if mhkos < elaxisto:
            continue
        u = ((b[0] - a[0]) / mhkos, (b[1] - a[1]) / mhkos)
        n = (-u[1], u[0])
        mesi = ((a[0] + b[0]) / 2 + n[0] * 0.5, (a[1] + b[1]) / 2 + n[1] * 0.5)
        if not q.contains(Point(mesi)):
            n = (u[1], -u[0])
        ap.append(Toixos((a[0], a[1]), u, n, mhkos))
    return sorted(ap, key=lambda t: -t.mhkos)


def _ypsos(r: Mapping[str, Any], proepilogi: float) -> float:
    """Ύψος του χώρου σε εκ. (``hk`` σε μ.)· όχι σε μονάδες της σελίδας."""
    try:
        return float(str(r.get("hk") or "").replace(",", ".")) * 100.0 or proepilogi
    except ValueError:
        return proepilogi


class Topothetis:
    """Τοποθετεί τα έπιπλα όλων των δωματίων ενός ακινήτου."""

    def __init__(self, kan: Mapping[str, Any], ana_metro: float = 100.0) -> None:
        self.kan = kan
        self.k = ana_metro / 100.0
        tp: Mapping[str, Any] = kan["topothetisi"]
        self.vima = float(tp["vima_cm"]["timi"]) * self.k
        self.tol = float(kn.timi(dict(kan), "genika", "anoxi_epikalypsis_cm2")) * self.k * self.k
        self.endeixi = str(kn.timi(dict(kan), "genika", "endeixi"))
        self.ap = Apotelesma()
        self._kwd: dict[str, int] = {}
        # id υπνοδωματίου → (ρόλος kyrio / diplo / mono, εμβαδόν τ.μ., πλάτος εκ.) — orise_rolous (#528)
        self.roloi: dict[str, tuple[str, float, float]] = {}
        # κουζίνα (#530): κανόνες, υποψήφιες σειρές, κατόψεις των υγρών χώρων (λουτρά, φρεάτια)
        self._kk: kz.KanonesKouzinas | None = None
        self.ygra: list[Polygon] = []

    def t(self, *kleidia: str) -> Any:
        return kn.timi(dict(self.kan), *kleidia)

    def cm(self, v: float) -> float:
        return float(v) * self.k

    # ---------------------------------------------------------------- χώρος
    def xoros(self, r: Mapping[str, Any], anoigmata: list[Mapping[str, Any]]) -> Xoros:
        q = Polygon([tuple(p) for p in r["p"]]).buffer(0)
        toixoi = _toixoi(q, self.cm(self.t("topothetisi", "elaxisto_mhkos_toixou_cm")))
        portes, parathyra, plaisia = [], [], []
        lim = self.cm(self.t("genika", "apostasi_apo_plaisio_portas_cm"))
        lim_syr = self.cm(self.t("genika", "apostasi_apo_syromenh_mpalkonoporta_cm"))
        zp = self.cm(self.t("topothetisi", "zwnh_parathyrou_cm"))
        diavasi = self.cm(self.t("genika", "elaxisto_platos_diadromhs_cm"))
        for a in anoigmata:
            line = a.get("line") or []
            if len(line) != 4:
                continue
            g = LineString([(line[0], line[1]), (line[2], line[3])])
            if g.distance(q) > self.cm(30.0):
                continue
            if str(a.get("typos", "")).upper().startswith("ΠΑΡΑΘ"):
                parathyra.append(g.buffer(zp, cap_style="flat").intersection(q))
            else:
                # φύλλο άγνωστης φοράς: τετράγωνο πλευράς = πλάτος (τόξο) και τουλάχιστον η διάβαση
                b = max(g.length, diavasi)
                portes.append(g.buffer(b, cap_style="flat").intersection(q))
                # ίδιο κριτήριο με τον έλεγχο 5 (meleti.elegxoi): συρόμενη μπαλκονόπορτα με δικό της όριο
                onoma = str(a.get("n") or a.get("code") or "").upper()
                syr = "ΣΥΡΟΜ" in str(a.get("typos", "")).upper() and "ΜΠΑΛΚΟΝΟ" in onoma
                plaisia.append((g, lim_syr if syr else lim))
        # το ύψος του χώρου σε μονάδες της σελίδας, όπως τα κουτιά (ana_metro ≠ 100 κλιμακώνεται)
        ypsos = self.cm(_ypsos(r, float(self.t("topothetisi", "ypsos_xwris_tavani_cm"))))
        kat = str(r.get("katigoria") or "")
        return Xoros(str(r["name"]), str(r["id"]), kat, q, toixoi, portes, parathyra, ypsos, plaisia)

    def _makria_apo_portes(self, x: Xoros, kouti: list[Polygon]) -> bool:
        """Έλεγχος 5: κάθε κουτί σε απόσταση τουλάχιστον ``apostasi_apo_plaisio_portas_cm`` από τις πόρτες."""
        return all(g.distance(line) >= orio - self.cm(0.01) for g in kouti for line, orio in x.plaisia)

    def _mesa(self, x: Xoros, g: Polygon) -> bool:
        return bool(g.difference(x.q).area <= self.tol)

    def _xwraei(self, x: Xoros, kouti: list[Polygon], zwnes: list[Polygon], psilo: bool) -> bool:
        """Οι έλεγχοι 1–4: μέσα, κουτί × κουτί / ζώνη, ζώνη × κουτί, πόρτες και παράθυρα."""
        for g in kouti + zwnes:
            if not self._mesa(x, g):
                return False
        if not self._makria_apo_portes(x, kouti):
            return False
        empodia_k = x.kouti + x.zwnes + x.portes + (x.parathyra if psilo else [])
        for g in kouti:
            if any(g.intersection(e).area > self.tol for e in empodia_k):
                return False
        return all(not any(z.intersection(e).area > self.tol for e in x.kouti) for z in zwnes)

    # ---------------------------------------------------------------- έξοδος
    def _kwdikos(self, katigoria: str) -> str:
        pr = dict(self.t("topothetisi", "kwd")).get(katigoria, "Ε")
        self._kwd[pr] = self._kwd.get(pr, 0) + 1
        return f"{pr}{self._kwd[pr]:02d}"

    def _sel(self, g: Polygon) -> list[list[float]]:
        return [[round(px, 1), round(py, 1)] for px, py in list(g.exterior.coords)[:-1]]

    def _epiplo(self, x: Xoros, n: str, g: Polygon, y: list[float], perigrafh: str = "") -> None:
        x.kouti.append(g)
        self.ap.epipla.append(
            {
                "n": n,
                "kwd": self._kwdikos(x.katigoria),
                "perigrafh": perigrafh or n.replace("_", " ").capitalize(),
                "syntomo": "",
                "xwros": x.onoma,
                "p": self._sel(g),
                "y0": y[0],
                "y1": y[1],
                "kokkino": False,
                "tag": [],
                "protasi": self.endeixi,
            }
        )

    def _zwnh(self, x: Xoros, n: str, g: Polygon) -> None:
        x.zwnes.append(g)
        self.ap.zwnes.append({"n": n, "xwros": x.id, "p": self._sel(g), "protasi": self.endeixi})

    def _prosoxh(self, x: Xoros, keimeno: str) -> None:
        self.ap.res.append(["ΠΡΟΣΟΧΗ", f"{x.onoma}: {keimeno} ({self.endeixi})"])

    # ---------------------------------------------------------------- αναζήτηση
    def _theseis(self, x: Xoros, platos: float, gwnia: bool = False) -> Iterator[tuple[Toixos, float]]:
        for t in x.toixoi:
            if t.mhkos < platos:
                continue
            if gwnia:
                yield t, 0.0
                yield t, t.mhkos - platos
                continue
            s = 0.0
            while s <= t.mhkos - platos + 1e-9:
                yield t, s
                s += self.vima

    def sto_toixo(self, x: Xoros, e: Mapping[str, Any], gwnia: bool = False) -> bool:
        """Έπιπλο με την πλάτη στον τοίχο και τη ζώνη του μπροστά."""
        w, d = self.cm(e["platos"]), self.cm(e["vathos"])
        z = e.get("zwnh", 0)
        zw, zd = (self.cm(z[0]), self.cm(z[1])) if isinstance(z, list) else (w, self.cm(z))
        y = [float(v) for v in e["y"]]
        for t, s in self._theseis(x, w, gwnia):
            k = _orth(t, s, s + w, 0, d)
            zs = s + (w - zw) / 2
            zwnes = [_orth(t, zs, zs + zw, d, d + zd)] if zd > 0 else []
            if self._xwraei(x, [k], zwnes, y[1] > self.t("topothetisi", "ypsos_podias_parathyrou_cm")):
                self._epiplo(x, str(e["n"]), k, y)
                for g in zwnes:
                    self._zwnh(x, f"ΖΩΝΗ_{e['n']} {z[0]}×{z[1]}" if isinstance(z, list) else f"ΖΩΝΗ_{e['n']} {z}", g)
                return True
        return False

    def me_enallaktika(self, x: Xoros, epipla: list[Mapping[str, Any]], n: str, f: Any) -> Mapping[str, Any] | None:
        """Δοκιμάζει το έπιπλο ``n`` και μετά τα εναλλακτικά του· ΠΡΟΣΟΧΗ αν δεν χωρά κανένα (εκτός αν προαιρετικό)."""
        ana = {str(e["n"]): e for e in epipla}
        e = ana[n]
        for onoma in [n, *e.get("enallaktika", [])]:
            if f(x, ana[onoma]):
                return ana[onoma]
        if not e.get("proairetiko"):
            self._prosoxh(x, f"το {n} δεν χωρά (ούτε τα εναλλακτικά του) χωρίς σύγκρουση")
        return None

    # ---------------------------------------------------------------- ανά τύπο
    def kouzina(self, x: Xoros, kt: Mapping[str, Any]) -> None:
        stasi = list(kt.get("stasi", []))
        pagkos = [e for e in stasi if e.get("omada") == "pagkos"]
        if pagkos:
            zwnes_d = [max(self.cm(e.get("zwnh", 0)) for e in pagkos), self.cm(kt["elaxisto_zwnh_pagkou"]["timi"])]
            for zd in zwnes_d:
                di = self._kalyteri(x, pagkos, zd)
                if di is None:
                    continue
                self._valle(x, di, stasi)
                if zd < zwnes_d[0]:
                    self._prosoxh(x, f"ζώνη πάγκου {round(zd / self.k)} (όχι {round(zwnes_d[0] / self.k)})")
                break
            else:
                self._prosoxh(x, "ο πάγκος της κουζίνας δεν χωρά σε κανέναν τοίχο")
        # καθιστικό (καναπές, τραπεζάκι, TV) πριν από την τραπεζαρία, που μπαίνει ελεύθερη στον χώρο
        epipla = list(kt.get("epipla", []))
        ana = {str(e["n"]): e for e in epipla}
        if "ΚΑΝΑΠΕΣ_3" in ana and self.me_enallaktika(x, epipla, "ΚΑΝΑΠΕΣ_3", self.sto_toixo) is not None:
            if "ΤΡΑΠΕΖΑΚΙ" in ana and not self.mprosta(x, ana["ΤΡΑΠΕΖΑΚΙ"]):
                self._prosoxh(x, "το ΤΡΑΠΕΖΑΚΙ δεν χωρά μπροστά στον καναπέ")
            if "ΕΠΙΠΛΟ_TV" in ana and not self.apenanti(x, ana["ΕΠΙΠΛΟ_TV"]):
                self._prosoxh(x, "το ΕΠΙΠΛΟ_TV δεν χωρά απέναντι από τον καναπέ")
        if "ΤΡΑΠΕΖΙ_4" in ana:
            self.me_enallaktika(x, epipla, "ΤΡΑΠΕΖΙ_4", self.trapezi)

    # ---------------------------------------------------------------- κουζίνα: σειρές και βαθμολογία (#530)
    @property
    def kk(self) -> kz.KanonesKouzinas:
        if self._kk is None:
            self._kk = kz.KanonesKouzinas.apo(self.kan, self.k)
        return self._kk

    def _kommati(self, e: Mapping[str, Any]) -> kz.Kommati:
        return kz.kommati(self.kk, str(e["n"]), self.cm(e["platos"]), float(e["y"][1]))

    def _vathmos_seiras(self, seira: list[Mapping[str, Any]]) -> tuple[float, list[kz.Paravasi]]:
        plevres, psila = kz.plevres_seiras([self._kommati(e) for e in seira])
        par = kz.paravaseis(self.kk, plevres, psila)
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
    ) -> tuple[float, list[kz.Paravasi]]:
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
        grammes = kz.grammes_dielefsis([g for g, _ in x.plaisia])
        if grammes and (
            any(kz.dielefsi(kk, grammes, z) for z in zwnes) or (trig is not None and kz.dielefsi(kk, grammes, trig))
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
        kleidi = json.dumps([pagkos, self.kan.get("kouzina"), self.k], sort_keys=True, ensure_ascii=False, default=str)
        if kleidi not in _SEIRES:
            _SEIRES[kleidi] = self._seires(pagkos)
        return _SEIRES[kleidi]

    def _kalyteri(self, x: Xoros, pagkos: list[Mapping[str, Any]], zd: float) -> Diataxi | None:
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
            for t, s in self._theseis(x, L):
                if not kalyterh(seires[L][0].vathmos - bonus):
                    break
                kl = (id(t), round(s, 4))
                ok, oxi = oria.get(kl, (0.0, math.inf))
                if oxi - 1e-9 <= L:
                    continue
                zwnh = _orth(t, s, s + L, dmax, dmax + zd)
                env = _orth(t, s, s + L, 0, dmax)
                if ok + 1e-9 < L:
                    if not self._xwraei(x, [env], [zwnh], True):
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
                        xwraei[kleidi] = self._xwraei(x, koutia, zwnes, True)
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
                    trig = kz.trigono_polygono(kk, kentra)
                    par = par1 + kz.trigono(kk, kentra)
                    v = v1 + kk.v_paravasis * (len(par) - len(par1))
                    v2, par2 = self._thesi_vathmos(x, koutia, zwnes, trig)
                    v2 += self._ygros_toixos(theseis)
                    if kalyteri is None or v + v2 < kalyteri.vathmos - 1e-9:
                        kalyteri = Diataxi(v + v2, theseis, zwnes, par + par2, "Γ", zd)
        return kalyteri

    def _valle(self, x: Xoros, di: Diataxi, stasi: list[Mapping[str, Any]]) -> None:
        """Βάζει τη διάταξη: κομμάτια, ζώνες, πάνω ντουλάπια και ό,τι δεν τηρείται ως ΠΡΟΣΟΧΗ με πρόταση."""
        for th in di.theseis:
            self._epiplo(x, str(th.e["n"]), self._kouti(th), [float(v) for v in th.e["y"]])
        zd = round(di.zd / self.k)
        for z in di.zwnes:
            self._zwnh(x, f"ΖΩΝΗ_ΠΑΓΚΟΥ {zd}", z)
        self._pano(x, di.theseis, stasi)
        for keimeno, protasi in di.paravaseis:
            self._prosoxh(x, f"{keimeno} — πρόταση: {protasi}")

    def _pano(self, x: Xoros, theseis: list[Thesi], stasi: list[Mapping[str, Any]]) -> None:
        """Πάνω ντουλάπια πάνω από τον πάγκο (εκτός από τα ψηλά, π.χ. ψυγείο) και απορροφητήρας στις εστίες."""
        ana = {str(th.e["n"]): th for th in theseis}
        for e in stasi:
            if "anw_apo" not in e:
                continue
            y = [float(v) for v in e["y"]]
            if e["anw_apo"] == "pagkos":
                ksexwrista = {str(a["anw_apo"]) for a in stasi if a.get("anw_apo") not in (None, "pagkos")}
                kommatia: list[tuple[Toixos, float, float]] = []
                for th in theseis:
                    if float(th.e["y"][1]) > y[0] or str(th.e["n"]) in ksexwrista:
                        continue
                    if kommatia and kommatia[-1][0] is th.t and abs(kommatia[-1][2] - th.s0) < 1e-6:
                        kommatia[-1] = (th.t, kommatia[-1][1], th.s1)
                    else:
                        kommatia.append((th.t, th.s0, th.s1))
                for i, (t, a, b) in enumerate(kommatia):
                    onoma = str(e["n"]) + (f"_{i + 1}" if len(kommatia) > 1 else "")
                    self._anw(x, onoma, _orth(t, a, b, 0, self.cm(e["vathos"])), y)
            elif str(e["anw_apo"]) in ana:
                th = ana[str(e["anw_apo"])]
                m = (th.s0 + th.s1) / 2
                w = self.cm(e.get("platos", (th.s1 - th.s0) / self.k))
                self._anw(x, str(e["n"]), _orth(th.t, m - w / 2, m + w / 2, 0, self.cm(e["vathos"])), y)

    # ---------------------------------------------------------------- κουζίνα του μοντέλου (#530)
    def _prosoxh_ifc(self, x: Xoros, keimeno: str, protasi: str) -> None:
        self.ap.res.append(["ΠΡΟΣΟΧΗ", f"{x.onoma}: {keimeno} — πρόταση: {protasi} ({self.kk.endeixi_ifc})"])

    def elegxe_kouzina(
        self, r: Mapping[str, Any], anoigmata: list[Mapping[str, Any]], epipla: list[Mapping[str, Any]]
    ) -> None:
        """Κουζίνα από IfcFurniture: μένει όπου την έβαλε ο μηχανικός· ό,τι δεν τηρείται βγαίνει ΠΡΟΣΟΧΗ."""
        kk = self.kk
        x = self.xoros(r, anoigmata)
        dapedo: list[tuple[str, Polygon, float]] = []
        for e in epipla:
            p = e.get("p") or []
            if len(p) < 3 or float(e.get("y0") or 0.0) >= kk.ypsos_pagkou:
                continue
            g = Polygon([tuple(v) for v in p]).buffer(0)
            if g.area > 0:
                dapedo.append((str(e.get("n") or ""), g, float(e.get("y1") or 0.0)))
        x.kouti = [g for _, g, _ in dapedo]
        kouzina = [d for d in dapedo if kk.anhkei(d[0])]
        if not kouzina:
            kt = self.kan["typoi"].get("ΚΟΥΖΙΝΑ", {})
            pagkos = [e for e in kt.get("stasi", []) if e.get("omada") == "pagkos"]
            zd = self.cm(kt["elaxisto_zwnh_pagkou"]["timi"]) if "elaxisto_zwnh_pagkou" in kt else 0.0
            x.kouti = []  # η πρόταση είναι για κουζίνα χωρίς τα έπιπλα του μοντέλου
            di = self._kalyteri(x, pagkos, zd) if pagkos and x.toixoi else None
            protasi = "κωδικός καταλόγου (ΚΟΥΖ_ / ΨΥΓΕΙΟ / ΝΕΡΟΧΥΤΗΣ / ΕΣΤΙΕΣ) στα έπιπλα της κουζίνας"
            if di is not None:
                mhkos = round(sum(th.s1 - th.s0 for th in di.theseis) / self.k)
                protasi += f"· ή χωρίς έπιπλα, για αυτόματη θέση ({di.morfi}, πάγκος {mhkos} εκ.)"
            self._prosoxh_ifc(x, "δεν αναγνωρίζεται κουζίνα στα έπιπλα του μοντέλου", protasi)
            return
        if not x.toixoi:
            return
        an = kz.analyse(kk, x.toixoi, kouzina)
        par = kz.paravaseis(kk, an.plevres, an.psila)
        toixoi_kentrwn = {an.toix[i] for i, km in enumerate(an.kommatia) if km.kentro is not None}
        if len(toixoi_kentrwn) > 1:
            par += kz.trigono(kk, an.kentra)
        trig = kz.trigono_polygono(kk, an.kentra)
        mprosta: list[Polygon] = []
        for ti, idx in an.omades.items():
            t = x.toixoi[ti]
            pr = [kz.provoli(an.g[i], t) for i in idx]
            s0, s1, dmax = min(p[0] for p in pr), max(p[1] for p in pr), max(p[2] for p in pr)
            own = {id(an.g[i]) for i in idx}
            kathetoi = {
                id(an.g[j])
                for tj, jdx in an.omades.items()
                if abs(x.toixoi[tj].u[0] * t.u[0] + x.toixoi[tj].u[1] * t.u[1]) < 0.5
                for j in jdx
            }
            alla = [g for g in x.kouti if id(g) not in own and id(g) not in kathetoi]
            ok = None
            for vathos in (kk.elefthero, kk.elaxisto_elefthero):
                z = _orth(t, s0, s1, dmax, dmax + vathos)
                if self._mesa(x, z) and not any(z.intersection(g).area > self.tol for g in alla):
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
        grammes = kz.grammes_dielefsis([g for g, _ in x.plaisia])
        if grammes and (
            (trig is not None and kz.dielefsi(kk, grammes, trig)) or any(kz.dielefsi(kk, grammes, z) for z in mprosta)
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

    def _anw(self, x: Xoros, n: str, g: Polygon, y: list[float]) -> None:
        """Έπιπλο πάνω από άλλο: δεν μετρά στο δάπεδο (δεν μπαίνει στα κουτιά του χώρου)."""
        self._epiplo(x, n, g, y)
        x.kouti.pop()

    def trapezi(self, x: Xoros, e: Mapping[str, Any]) -> bool:
        """Τραπέζι ελεύθερο στον χώρο: καρέκλες στις μακριές πλευρές, ζώνη καρεκλών μπροστά τους."""
        w, d = self.cm(e["platos"]), self.cm(e["vathos"])
        ka = e.get("kathismata") or {}
        kz = self.cm(ka.get("zwnh", 0))
        kw, kd = self.cm(ka.get("platos", 0)), self.cm(ka.get("vathos", 0))
        ana = int(ka.get("ana_pleura", 0))
        minx, miny, maxx, maxy = x.q.bounds
        kentro = x.q.centroid
        ypopsifia = []
        py = miny + kz
        while py + d + kz <= maxy + 1e-9:
            px = minx
            while px + w <= maxx + 1e-9:
                ypopsifia.append((math.hypot(px + w / 2 - kentro.x, py + d / 2 - kentro.y), px, py))
                px += self.vima
            py += self.vima
        for _, px, py in sorted(ypopsifia):
            k = Polygon([(px, py), (px + w, py), (px + w, py + d), (px, py + d)])
            zn = Polygon([(px, py - kz), (px + w, py - kz), (px + w, py), (px, py)])
            zb = Polygon([(px, py + d), (px + w, py + d), (px + w, py + d + kz), (px, py + d + kz)])
            if not self._xwraei(x, [k], [zn, zb], False):
                continue
            karekles = []
            for i in range(ana):
                cx = px + w * (2 * i + 1) / (2 * ana) - kw / 2  # κέντρο του μεριδίου της: δεν επικαλύπτονται
                for y0 in (py - kd, py + d):
                    karekles.append(Polygon([(cx, y0), (cx + kw, y0), (cx + kw, y0 + kd), (cx, y0 + kd)]))
            if not self._makria_apo_portes(x, karekles):
                continue
            self._epiplo(x, str(e["n"]), k, [float(v) for v in e["y"]])
            self._zwnh(x, f"ΖΩΝΗ_ΚΑΡΕΚΛΩΝ_Ν {round(kz / self.k)}", zn)
            self._zwnh(x, f"ΖΩΝΗ_ΚΑΡΕΚΛΩΝ_Β {round(kz / self.k)}", zb)
            for ar, g in enumerate(karekles, start=1):
                # η καρέκλα μένει μέσα στη ζώνη του τραπεζιού (eksaireseis_zwnhs): δεν πιάνει δάπεδο
                self._epiplo(x, f"{ka.get('n', 'ΚΑΡΕΚΛΑ')}_{ar}", g, [float(v) for v in ka.get("y", [0, 90])])
                x.kouti.pop()
            return True
        return False

    def _teleftaio(self, x: Xoros, n: str) -> tuple[Polygon, Toixos] | None:
        """Το κουτί του τελευταίου επίπλου ``n…`` και ο τοίχος του."""
        for ep in reversed(self.ap.epipla):
            g = Polygon(ep["p"])
            # ίδιο όνομα σε δύο χώρους: μόνο ό,τι μπήκε σε αυτόν τον χώρο
            if ep["xwros"] == x.onoma and str(ep["n"]).startswith(n) and g.intersection(x.q).area > g.area / 2:
                t = min(
                    x.toixoi,
                    key=lambda t: LineString([t.a, (t.a[0] + t.u[0] * t.mhkos, t.a[1] + t.u[1] * t.mhkos)]).distance(g),
                )
                return g, t
        return None

    def mprosta(self, x: Xoros, e: Mapping[str, Any]) -> bool:
        """Τραπεζάκι μπροστά από τον καναπέ, μετά τη ζώνη του."""
        vrika = self._teleftaio(x, str(e["mprosta_apo"]))
        if vrika is None:
            return False
        g, t = vrika
        zk = next((z for z in reversed(self.ap.zwnes) if z["xwros"] == x.id and "ΚΑΝΑΠΕΣ" in z["n"]), None)
        bathos_k = max((p[0] - t.a[0]) * t.n[0] + (p[1] - t.a[1]) * t.n[1] for p in g.exterior.coords)
        zd = 0.0
        if zk is not None:
            zd = max((p[0] - t.a[0]) * t.n[0] + (p[1] - t.a[1]) * t.n[1] for p in zk["p"]) - bathos_k
        s_k = [(p[0] - t.a[0]) * t.u[0] + (p[1] - t.a[1]) * t.u[1] for p in g.exterior.coords]
        m = (min(s_k) + max(s_k)) / 2
        w, d = self.cm(e["platos"]), self.cm(e["vathos"])
        k = _orth(t, m - w / 2, m + w / 2, bathos_k + zd, bathos_k + zd + d)
        if not self._xwraei(x, [k], [], False):
            return False
        self._epiplo(x, str(e["n"]), k, [float(v) for v in e["y"]])
        return True

    def apenanti(self, x: Xoros, e: Mapping[str, Any]) -> bool:
        """Έπιπλο TV στον τοίχο που κοιτά ο καναπές (αντίθετη κάθετη), όσο πιο κεντραρισμένο γίνεται."""
        vrika = self._teleftaio(x, str(e["apenanti_apo"]))
        if vrika is None:
            return False
        g, tk = vrika
        kentro = g.centroid
        w, d = self.cm(e["platos"]), self.cm(e["vathos"])
        toixoi = [t for t in x.toixoi if t.n[0] * tk.n[0] + t.n[1] * tk.n[1] < -0.9 and t.mhkos >= w]
        for t in toixoi:
            s0 = (kentro.x - t.a[0]) * t.u[0] + (kentro.y - t.a[1]) * t.u[1] - w / 2
            theseis = sorted(
                (s for s in (s0 + i * self.vima * sgn for i in range(int(t.mhkos / self.vima) + 1) for sgn in (1, -1))),
                key=lambda s: abs(s - s0),
            )
            for s in theseis:
                if s < -1e-9 or s + w > t.mhkos + 1e-9:
                    continue
                k = _orth(t, s, s + w, 0, d)
                if self._xwraei(x, [k], [], False):
                    self._epiplo(x, str(e["n"]), k, [float(v) for v in e["y"]])
                    return True
        return False

    # ---------------------------------------------------------------- υπνοδωμάτια (ΕΠΙΠ-ΤΥΠΟΣ-01, #528)
    def _typos(self) -> Mapping[str, Any]:
        """Οι κανόνες του τύπου διαμερίσματος (``typoi.ΥΠΝΟΔΩΜΑΤΙΟ.typos_diamerismatos``)."""
        kt: Mapping[str, Any] = self.kan["typoi"].get("ΥΠΝΟΔΩΜΑΤΙΟ", {})
        td = kt.get("typos_diamerismatos")
        if td is None:  # κανόνες χωρίς το τμήμα (π.χ. δοσμένοι απευθείας): οι προεπιλογές του πακέτου
            td = kn.diavase()["typoi"]["ΥΠΝΟΔΩΜΑΤΙΟ"]["typos_diamerismatos"]
        return dict(td)

    def metro(self, r: Mapping[str, Any]) -> tuple[float, float]:
        """Εμβαδόν (τ.μ.) και πλάτος (εκ., η μικρή πλευρά του ελάχιστου περιγεγραμμένου ορθογωνίου)."""
        return self._metro_q(Polygon([tuple(p) for p in r["p"]]).buffer(0))

    def _metro_q(self, q: Any) -> tuple[float, float]:
        if q.is_empty:
            return 0.0, 0.0
        ana_m = 100.0 * self.k
        rect = list(q.minimum_rotated_rectangle.exterior.coords)
        pleures = [math.dist(rect[i], rect[i + 1]) for i in range(len(rect) - 1)]
        return q.area / (ana_m * ana_m), min(pleures) / self.k

    def _pernaei(self, metro: tuple[float, float], orio: Mapping[str, Any]) -> bool:
        return metro[0] >= float(orio["emvadon_m2"]) - 1e-6 and metro[1] >= float(orio["platos_cm"]) - 1e-6

    def orise_rolous(self, rooms: Iterable[Mapping[str, Any]]) -> None:
        """Ένα κύριο υπνοδωμάτιο ανά ακίνητο: το μεγαλύτερο που περνά το όριο του διπλού, αλλιώς το μεγαλύτερο.

        Τα υπόλοιπα: διπλό αν περνούν το όριο του «άλλου διπλού», αλλιώς μονό. Μετρούν και τα δωμάτια με έπιπλα
        από το IFC (``paralipsi``): ο τύπος του διαμερίσματος είναι ένας.
        """
        oria = self._typos()["oria"]
        ypn = [(r, self.metro(r)) for r in rooms if str(r.get("katigoria") or "") == "ΥΠΝΟΔΩΜΑΤΙΟ"]
        self.roloi = {}
        if not ypn:
            return
        perna = [rm for rm in ypn if self._pernaei(rm[1], oria["kyrio"])]
        kyrio = max(perna or ypn, key=lambda rm: rm[1][0])
        for r, m in ypn:
            rolos = "kyrio" if r is kyrio[0] else "diplo" if self._pernaei(m, oria["diplo"]) else "mono"
            self.roloi[str(r["id"])] = (rolos, m[0], m[1])

    def _katastasi(self, x: Xoros) -> tuple[int, int, int, int, int, int, dict[str, int]]:
        ap = self.ap
        return (
            len(x.kouti),
            len(x.zwnes),
            len(x.krevatia),
            len(ap.epipla),
            len(ap.zwnes),
            len(ap.res),
            dict(self._kwd),
        )

    def _epanafora(self, x: Xoros, s: tuple[int, int, int, int, int, int, dict[str, int]]) -> None:
        del x.kouti[s[0] :], x.zwnes[s[1] :], x.krevatia[s[2] :]
        del self.ap.epipla[s[3] :], self.ap.zwnes[s[4] :], self.ap.res[s[5] :]
        self._kwd = dict(s[6])

    def ypnodwmatio(self, x: Xoros, kt: Mapping[str, Any]) -> None:
        epipla = list(kt.get("epipla", []))
        ana = {str(e["n"]): e for e in epipla}
        kom = ana.get("ΚΟΜΟΔΙΝΟ")
        td = self._typos()
        if x.id not in self.roloi:  # δωμάτιο μόνο του (χωρίς orise_rolous): είναι το κύριο
            m = self._metro_q(x.q)
            self.roloi[x.id] = ("kyrio", m[0], m[1])
        rolos, emv, platos = self.roloi[x.id]
        onoma_rolou = {"kyrio": "κύριο υπνοδωμάτιο", "diplo": "υπνοδωμάτιο για διπλό", "mono": "υπνοδωμάτιο για μονό"}
        self.ap.res.append(["INFO", f"{x.onoma}: {onoma_rolou[rolos]} ({emv:.2f} τ.μ., πλάτος {platos / 100:.2f} μ.)"])
        if rolos == "kyrio" and not self._pernaei((emv, platos), td["oria"]["kyrio"]):
            o = td["oria"]["kyrio"]
            self._prosoxh(
                x,
                f"κύριο υπνοδωμάτιο κάτω από το όριο του διπλού ({o['emvadon_m2']} τ.μ., πλάτος {o['platos_cm']} εκ.)· "
                "δοκιμάζεται διπλό",
            )
        ntoul = "ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ" if "ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ" in ana else None
        if not self._krevati_rolou(x, ana, kom, rolos, td, ntoul) and rolos == "diplo":
            self._prosoxh(x, "δεν χωρά διπλό· μονό κρεβάτι")
            self._krevati_rolou(x, ana, kom, "mono", td, ntoul)
        if ntoul and not any(e["xwros"] == x.onoma and str(e["n"]).startswith("ΝΤΟΥΛΑΠΑ") for e in self.ap.epipla):
            self.me_enallaktika(x, epipla, ntoul, self.ntoulapa)

    def _krevati_rolou(
        self,
        x: Xoros,
        ana: Mapping[str, Mapping[str, Any]],
        kom: Mapping[str, Any] | None,
        rolos: str,
        td: Mapping[str, Any],
        ntoul: str | None,
    ) -> bool:
        """Η κλιμάκωση του #528: κρεβάτια με πλήρεις ζώνες και ντουλάπα → μετακίνηση ντουλάπας → μία πλευρά.

        Κάθε υποχώρηση γράφεται ΠΡΟΣΟΧΗ με τον λόγο· στο κύριο, αν δεν χωρά κανένα διπλό, ΣΥΓΚΡΟΥΣΗ (ποτέ μονό).
        """
        r = td["rolos"][rolos]
        onomata = [str(n) for n in r["krevatia"] if n in ana]
        plevres, podia = int(r["plevres"]), bool(r["podia"])
        if not onomata:
            return False

        def dokimi(plevres: int, me_ntoulapa: bool) -> str | None:
            for n in onomata:
                s = self._katastasi(x)
                if self.krevati(x, ana[n], kom, plevres, podia) and (
                    not me_ntoulapa or ntoul is None or self.ntoulapa(x, ana[ntoul], mono_me_apostasi=True)
                ):
                    return n
                self._epanafora(x, s)
            return None

        n = dokimi(plevres, True)
        if n is not None:
            if n != onomata[0]:
                self._prosoxh(x, f"{n} αντί για {onomata[0]}: το {onomata[0]} δεν χωρά με πλήρεις ζώνες και ντουλάπα")
            return True
        n = dokimi(plevres, False)
        if n is not None:
            if ntoul is not None:
                self._prosoxh(x, f"{n} με πλήρεις ζώνες· η ντουλάπα μετακινείται (δεν χωρά μαζί στη θέση της)")
            return True
        if plevres > 1:
            n = dokimi(plevres - 1, False)
            if n is not None:
                self._prosoxh(x, f"{n} με ελεύθερη μόνο τη μία πλευρά: δεν χωρά με ζώνες και στις δύο")
                return True
        if rolos == "kyrio":
            self.ap.res.append(
                [
                    "ΣΥΓΚΡΟΥΣΗ",
                    f"{x.onoma}: κύριο υπνοδωμάτιο χωρίς διπλό κρεβάτι: κανένα από {', '.join(onomata)} δεν χωρά "
                    f"ούτε με ελεύθερη μία πλευρά — προς τον μελετητή ({self.endeixi})",
                ]
            )
        elif rolos == "mono":
            self._prosoxh(x, f"το {onomata[0]} δεν χωρά χωρίς σύγκρουση")
        return False

    def krevati(
        self,
        x: Xoros,
        e: Mapping[str, Any],
        komodino: Mapping[str, Any] | None,
        plevres: int = 2,
        podia: bool = True,
    ) -> bool:
        """Κεφάλι στον τοίχο· ζώνες σε ``plevres`` πλάγια (2 ή 1) και στα πόδια· κομοδίνα στις πλευρές με ζώνη."""
        w, d = self.cm(e["platos"]), self.cm(e["vathos"])
        zp, zpod = self.cm(e["zwnes"]["plai"]), self.cm(e["zwnes"]["podia"])
        kd = self.cm(komodino["vathos"]) if komodino else 0.0
        kw = self.cm(komodino["platos"]) if komodino else 0.0
        span = w + plevres * zp
        parallages = [(True, True)] if plevres >= 2 else [(True, False), (False, True)]
        protimisi = sorted(self._theseis(x, span), key=lambda ts: abs(ts[1] + span / 2 - ts[0].mhkos / 2))
        for t, s in protimisi:
            for aristera, dexia in parallages:
                sk = s + (zp if aristera else 0.0)
                k = _orth(t, sk, sk + w, 0, d)
                plagies = []
                kom = []
                if aristera:
                    plagies.append(("Α", _orth(t, s, sk, kd, d)))
                    if komodino:
                        kom.append(_orth(t, sk - kw, sk, 0, kd))
                if dexia:
                    plagies.append(("Δ", _orth(t, sk + w, sk + w + zp, kd, d)))
                    if komodino:
                        kom.append(_orth(t, sk + w, sk + w + kw, 0, kd))
                zpo = _orth(t, s, s + span, d, d + zpod) if podia else None
                zwnes = [g for _, g in plagies] + ([zpo] if zpo is not None else [])
                if not self._xwraei(x, [k, *kom], zwnes, False):
                    continue
                self._epiplo(x, str(e["n"]), k, [float(v) for v in e["y"]])
                x.krevatia.append(k)
                for i, g in enumerate(kom):
                    assert komodino is not None
                    self._epiplo(x, f"{komodino['n']}_{i + 1}", g, [float(v) for v in komodino["y"]])
                for pl, g in plagies:
                    self._zwnh(x, f"ΖΩΝΗ_ΚΡΕΒΑΤΙΟΥ_{pl} {e['zwnes']['plai']}", g)
                if zpo is not None:
                    self._zwnh(x, f"ΖΩΝΗ_ΠΟΔΙΩΝ {e['zwnes']['podia']}", zpo)
                return True
        return False

    def ntoulapa(self, x: Xoros, e: Mapping[str, Any], mono_me_apostasi: bool = False) -> bool:
        """Ντουλάπα στον τοίχο, όσο πιο μακριά χωρά (ως το μέγιστο), ως το ταβάνι.

        Προτιμά θέσεις που κρατούν την κρίσιμη απόσταση ``krisimes_apostaseis.krevati_ntoulapa`` από το
        κρεβάτι· μόνο αν δεν υπάρχει καμία, κρατά την καλύτερη θέση και το εύρημα το γράφει το ``meleti.metopa``.
        Με ``mono_me_apostasi`` δεν μπαίνει αν καμία θέση δεν κρατά την απόσταση (#528: πρώτο βήμα της κλιμάκωσης).
        """
        d = self.cm(e["vathos"])
        zd = self.cm(e.get("zwnh", 0))
        elax = self.cm(e["elaxisto_mhkos"])
        meg = self.cm(self.t("topothetisi", "megisto_mhkos_ntoulapas_cm"))
        y = [0.0, round(x.ypsos / self.k, 1)]
        orio = self.cm(float(self.t("krisimes_apostaseis", "krevati_ntoulapa")))
        anoxi = self.cm(float(self.t("krisimes_apostaseis", "anoxi_cm")))
        # (κρατά την απόσταση, μήκος) — πρώτα η απόσταση, μετά το μήκος
        kalyterh: tuple[bool, float, Toixos, float] | None = None
        for t, s in self._theseis(x, elax):
            mhkos = min(meg, t.mhkos - s)
            while mhkos >= elax - 1e-9:
                k = _orth(t, s, s + mhkos, 0, d)
                z = _orth(t, s, s + mhkos, d, d + zd)
                if self._xwraei(x, [k], [z], True):
                    krata = all(k.distance(kr) >= orio - anoxi for kr in x.krevatia)
                    if kalyterh is None or (krata, mhkos) > (kalyterh[0], kalyterh[1] + 1e-9):
                        kalyterh = (krata, mhkos, t, s)
                    if krata:
                        break
                mhkos -= self.vima
        if kalyterh is None or (mono_me_apostasi and not kalyterh[0]):
            return False
        _, mhkos, t, s = kalyterh
        n = f"{e['n']}_{round(d / self.k)}x{round(mhkos / self.k)}"
        self._epiplo(x, n, _orth(t, s, s + mhkos, 0, d), y)
        self._zwnh(x, f"ΖΩΝΗ_{e['n']} {e.get('zwnh', 0)}", _orth(t, s, s + mhkos, d, d + zd))
        return True

    def loutro(self, x: Xoros, kt: Mapping[str, Any]) -> None:
        epipla = list(kt.get("epipla", []))
        for e in epipla:
            if e.get("gwnia"):
                if not self.sto_toixo(x, e, gwnia=True) and not e.get("proairetiko"):
                    self._prosoxh(x, f"το {e['n']} δεν χωρά σε γωνία")
            else:
                self.me_enallaktika(x, epipla, str(e["n"]), self.sto_toixo)

    def kykloforia(self, x: Xoros, kt: Mapping[str, Any]) -> None:
        epipla = list(kt.get("epipla", []))
        for e in epipla:
            self.me_enallaktika(x, epipla, str(e["n"]), self.sto_toixo)

    def domatio(self, r: Mapping[str, Any], anoigmata: list[Mapping[str, Any]]) -> None:
        typoi: Mapping[str, Any] = self.kan["typoi"]
        kt = typoi.get(str(r.get("katigoria") or ""))
        if kt is None:
            return
        x = self.xoros(r, anoigmata)
        katig = x.katigoria
        if katig == "ΚΟΥΖΙΝΑ":
            self.kouzina(x, kt)
        elif katig == "ΥΠΝΟΔΩΜΑΤΙΟ":
            self.ypnodwmatio(x, kt)
        elif katig == "ΛΟΥΤΡΟ/WC":
            self.loutro(x, kt)
        elif katig == "ΚΥΚΛΟΦΟΡΙΑ":
            self.kykloforia(x, kt)


def topothetise(
    d: Mapping[str, Any],
    kan: Mapping[str, Any] | None = None,
    ana_metro: float = 100.0,
    paralipsi: Iterable[str] = (),
    epipla_ifc: Iterable[Mapping[str, Any]] = (),
) -> Apotelesma:
    """Τα έπιπλα / οι ζώνες όλων των δωματίων της σελίδας ``d`` (από ``meleti_akinitou``).

    ``paralipsi``: ids δωματίων που δεν παίρνουν αυτόματη πρόταση (#448: έχουν ήδη έπιπλα από το IFC).
    ``epipla_ifc``: τα έπιπλα αυτών των δωματίων· η κουζίνα τους ελέγχεται με τους κανόνες, χωρίς μετακίνηση (#530).
    """
    tp = Topothetis(kan if kan is not None else kn.diavase(), ana_metro)
    ektos = set(paralipsi)
    rooms = list(d.get("rooms", []))
    anoigmata = list(d.get("anoigmata", []))
    tp.orise_rolous(rooms)
    if any(str(r.get("katigoria") or "") == "ΚΟΥΖΙΝΑ" for r in rooms):
        tp.ygra = [Polygon([tuple(p) for p in r["p"]]).buffer(0) for r in rooms if r.get("p") and tp.kk.ygros(r)]
    ifc = list(epipla_ifc)
    for r in rooms:
        if r.get("id") in ektos:
            if str(r.get("katigoria") or "") == "ΚΟΥΖΙΝΑ":
                tp.elegxe_kouzina(r, anoigmata, [e for e in ifc if e.get("xwros") == r.get("name")])
            continue
        tp.domatio(r, anoigmata)
    if tp.ap.epipla:
        tp.ap.res.insert(0, ["INFO", f"έπιπλα: {tp.endeixi} ({len(tp.ap.epipla)} στοιχεία)"])
    return tp.ap


def efarmose(
    d: dict[str, Any],
    kan: Mapping[str, Any] | None = None,
    ana_metro: float = 100.0,
    paralipsi: Iterable[str] = (),
    epipla_ifc: Iterable[Mapping[str, Any]] = (),
) -> Apotelesma:
    """Γράφει το αποτέλεσμα στη σελίδα: ``epipla``, ``zwnes``, γραμμές στο ``res`` και τη μέτρηση ΠΡΟΣΟΧΗ."""
    ap = topothetise(d, kan, ana_metro, paralipsi, epipla_ifc)
    d["epipla"] = ap.epipla
    d["zwnes"] = ap.zwnes
    d.setdefault("res", []).extend(ap.res)
    prosoxh = sum(1 for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ")
    sygkrouseis = sum(1 for r in ap.res if r[0] == "ΣΥΓΚΡΟΥΣΗ")
    if "summary" in d:
        d["summary"]["PROSOXH"] = int(d["summary"].get("PROSOXH", 0)) + prosoxh
        d["summary"]["SYGKROUSEIS"] = int(d["summary"].get("SYGKROUSEIS", 0)) + sygkrouseis
    if ap.epipla:
        d.setdefault("paragogi", {})["epiplosi"] = {
            "apo": "pagonis_bim.meleti.topothetisi",
            "endeixi": ap.epipla[0]["protasi"],
        }
    return ap
