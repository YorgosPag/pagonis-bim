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
import math
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from functools import partial
from typing import Any

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from ..symfiliosi.geometria import kommatia
from . import anoikta as an
from . import kanones as kn
from . import kouzina as kz
from .prothema import gnosti_oikogeneia, oikogeneia, oikogeneia_epiplou, typos_onomatos
from .xwroi import Xwroi, polygono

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
    platyskala: list[Polygon] = field(default_factory=list)  # ελεύθερο δάπεδο: σκάλα (ADR-0010), συρόμενη (ADR-0012)
    krevatia: list[Polygon] = field(default_factory=list)  # για την κρίσιμη απόσταση κρεβάτι – ντουλάπα
    apo_ifc: list[Mapping[str, Any]] = field(default_factory=list)  # έπιπλα που έχει ήδη το μοντέλο στον χώρο
    q_olo: Polygon = field(default_factory=Polygon)  # το q μαζί με τα κουτιά στηλών και τα προτοίχια (ADR-0016)
    koutia: list[Polygon] = field(default_factory=list)  # τα ίδια τα κουτιά, κομμένα στον χώρο


@dataclass
class Apotelesma:
    """Τα νέα στοιχεία της σελίδας."""

    epipla: list[dict[str, Any]] = field(default_factory=list)
    zwnes: list[dict[str, Any]] = field(default_factory=list)
    res: list[list[str]] = field(default_factory=list)


def _toixos(sk: kz.Skelos) -> Toixos:
    return Toixos(sk.o, sk.u, sk.n, sk.mhkos)


def _orth(t: Toixos, s0: float, s1: float, d0: float, d1: float) -> Polygon:
    """Ορθογώνιο κατά μήκος του τοίχου: [s0, s1] κατά μήκος, [d0, d1] προς τα μέσα."""
    (ax, ay), (ux, uy), (nx, ny) = t.a, t.u, t.n
    return Polygon([(ax + ux * s + nx * d, ay + uy * s + ny * d) for s, d in ((s0, d0), (s1, d0), (s1, d1), (s0, d1))])


Akmh = tuple[tuple[float, ...], tuple[float, ...]]


def _toixoi(q: Polygon, elaxisto: float, skali: float = 0.0) -> list[Toixos]:
    """Οι τοίχοι του χώρου, ο μακρύτερος πρώτος.

    Διαδοχικές ομόρροπες πλευρές με σκαλί έως ``skali`` (#549: κολόνα ή σοβάς που προεξέχει ελάχιστα) λογίζονται
    ένας τοίχος, στη γραμμή της πλευράς που προεξέχει προς τα μέσα: κανένα έπιπλο δεν μπαίνει μέσα σε τοίχο.
    """
    c = list(q.exterior.coords)[:-1]
    akmes = [(c[i], c[(i + 1) % len(c)]) for i in range(len(c))]
    akmes = [(a, b) for a, b in akmes if math.dist(a, b) > 1e-9]
    arxh = _arxh(q, akmes, skali)
    ap: list[tuple[int, Toixos]] = []
    k = 0
    while k < len(akmes):
        i = (arxh + k) % len(akmes)
        a, b = akmes[i]
        mhkos = math.dist(a, b)
        u, n = _aksones(q, a, b)
        simeia = [a, b]
        vimata = 1
        while (epomenh := _akolouthei(akmes, i, vimata, u, n, simeia, skali)) is not None:
            vimata, b = epomenh
            simeia += [akmes[(i + vimata - 1) % len(akmes)][0], b]
        if len(simeia) > 2:
            exw = max((p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] for p in simeia)
            mhkos = (b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1]
            a = (a[0] + n[0] * exw, a[1] + n[1] * exw)
        if mhkos >= elaxisto:
            ap.append((i, Toixos((a[0], a[1]), u, n, mhkos)))
        k += vimata
    return [t for _, t in sorted(ap, key=lambda it: (-it[1].mhkos, it[0]))]


def _aksones(q: Polygon, a: tuple[float, ...], b: tuple[float, ...]) -> tuple[Simeio, Simeio]:
    """Μοναδιαίο κατά μήκος της πλευράς και μοναδιαίο προς το εσωτερικό του χώρου."""
    mhkos = math.dist(a, b)
    u = ((b[0] - a[0]) / mhkos, (b[1] - a[1]) / mhkos)
    n = (-u[1], u[0])
    mesi = ((a[0] + b[0]) / 2 + n[0] * 0.5, (a[1] + b[1]) / 2 + n[1] * 0.5)
    return u, n if q.contains(Point(mesi)) else (u[1], -u[0])


def _arxh(q: Polygon, akmes: list[Akmh], skali: float) -> int:
    """Πρώτη πλευρά που δεν συνεχίζει προηγούμενη: τοίχος δεν κόβεται στην αρχή του δακτυλίου."""
    synexeies: set[int] = set()
    for i, (a, b) in enumerate(akmes):
        u, n = _aksones(q, a, b)
        epomenh = _akolouthei(akmes, i, 1, u, n, [a, b], skali)
        if epomenh is not None:
            synexeies.update((i + j) % len(akmes) for j in range(1, epomenh[0]))
    return next((i for i in range(len(akmes)) if i not in synexeies), 0)


def _akolouthei(
    akmes: list[Akmh],
    i: int,
    vimata: int,
    u: Simeio,
    n: Simeio,
    simeia: list[tuple[float, ...]],
    skali: float,
) -> tuple[int, tuple[float, ...]] | None:
    """Η επόμενη πλευρά του ίδιου τοίχου (μετά από το πολύ ένα κοντό σκαλί), ως (πλευρές ως εδώ, τέλος της)."""
    a0 = simeia[0]
    for alma in (0, 1):
        m = vimata + alma
        if m >= len(akmes):
            return None
        if alma and math.dist(*akmes[(i + vimata) % len(akmes)]) > skali + 1e-9:
            return None
        a, b = akmes[(i + m) % len(akmes)]
        mhkos = math.dist(a, b)
        if ((b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1]) / mhkos < 0.999:
            continue
        apo = [(p[0] - a0[0]) * n[0] + (p[1] - a0[1]) * n[1] for p in [*simeia, a, b]]
        if max(apo) - min(apo) <= skali + 1e-9:
            return m + 1, b
    return None


def _ypsos(r: Mapping[str, Any], proepilogi: float) -> float:
    """Ύψος του χώρου σε εκ. (``hk`` σε μ.)· όχι σε μονάδες της σελίδας."""
    try:
        return float(str(r.get("hk") or "").replace(",", ".")) * 100.0 or proepilogi
    except ValueError:
        return proepilogi


def xoris_koutia(
    q: Polygon, epipla: Iterable[Mapping[str, Any]], kan: Mapping[str, Any], k: float = 1.0
) -> tuple[Polygon, list[Polygon]]:
    """(δάπεδο που μένει, κουτιά): κουτί στήλης και προτοίχιο (``synexeia_toixou``) λογίζονται τοίχος (ADR-0016).

    Λωρίδα ως ``keno_piso_apo_koutia_cm`` ανάμεσα στο κουτί και στον τοίχο μετρά με το κουτί. ``k``: μονάδες σελίδας
    ανά εκατοστό.
    """
    oik = kn.timi(dict(kan), "topothetisi", "synexeia_toixou")
    ola = [
        p
        for e in epipla
        if oikogeneia_epiplou(e, kan) in oik and (p := polygono(e.get("p"))) is not None and p.intersects(q)
    ]
    if not ola:
        return q, []
    misi = float(kn.timi(dict(kan), "topothetisi", "keno_piso_apo_koutia_cm")) * k / 2
    exo = unary_union([q.buffer(4 * misi, join_style="mitre").difference(q), *ola])
    gemato = exo.buffer(misi, join_style="mitre").buffer(-misi, join_style="mitre").intersection(q)
    koutia = [g for g in kommatia(gemato) if any(g.intersection(p).area > 0 for p in ola)]
    menei = kommatia(q.difference(unary_union(koutia)))
    return (max(menei, key=lambda g: g.area) if menei else q), koutia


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
        self.apo_ifc: dict[str, list[Mapping[str, Any]]] = {}  # id χώρου → έπιπλα του IFC, και οι ζώνες τους
        self.zwnes_ifc: dict[str, list[Mapping[str, Any]]] = {}
        self._kwd_ifc: set[str] = set()
        self.skales: list[Mapping[str, Any]] = []  # οι εσωτερικές σκάλες του επιπέδου (ADR-0010)
        self.anoikta: list[an.Anoikto] = []  # ανοίγματα τοίχου χωρίς φύλλο (ADR-0012)
        # id υπνοδωματίου → (ρόλος kyrio / diplo / mono, εμβαδόν τ.μ., πλάτος εκ.) — orise_rolous (#528)
        self.roloi: dict[str, tuple[str, float, float]] = {}
        self.paroxes: dict[str, dict[str, Simeio]] = {}  # id χώρου → συσκευή → θέση της παροχής της (ADR-0016)

    def t(self, *kleidia: str) -> Any:
        return kn.timi(dict(self.kan), *kleidia)

    def cm(self, v: float) -> float:
        return float(v) * self.k

    # ---------------------------------------------------------------- χώρος
    def xoros(self, r: Mapping[str, Any], anoigmata: list[Mapping[str, Any]]) -> Xoros:
        q_olo = Polygon([tuple(p) for p in r["p"]]).buffer(0)
        q, koutia = xoris_koutia(q_olo, self.apo_ifc.get(str(r["id"]), []), self.kan, self.k)
        elax, skali = (
            self.cm(self.t("topothetisi", k)) for k in ("elaxisto_mhkos_toixou_cm", "anoxi_skaliou_toixou_cm")
        )
        toixoi = _toixoi(q, elax, skali)
        portes, parathyra, plaisia = [], [], []
        diavaseis: list[Polygon] = []
        lim = self.cm(self.t("genika", "apostasi_apo_plaisio_portas_cm"))
        lim_syr = self.cm(self.t("genika", "apostasi_apo_syromenh_mpalkonoporta_cm"))
        zp = self.cm(self.t("topothetisi", "zwnh_parathyrou_cm"))
        diavasi = self.cm(self.t("genika", "elaxisto_platos_diadromhs_cm"))
        zmp = self.cm(self.t("genika", "zwnh_mprosta_se_mpalkonoporta_cm"))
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
                # συρόμενη: κανένα τόξο, μόνο η διάβαση (ή η ζώνη μπροστά στη μπαλκονόπορτα)
                # ίδιο κριτήριο με τον έλεγχο 5 (meleti.elegxoi): συρόμενη μπαλκονόπορτα με δικό της όριο
                onoma = str(a.get("n") or a.get("code") or "").upper()
                syromenh = "ΣΥΡΟΜ" in str(a.get("typos", "")).upper()
                syr = syromenh and "ΜΠΑΛΚΟΝΟ" in onoma
                if syromenh:
                    diavaseis.append(an.diavasi_syromenis(g, q, zmp if syr else diavasi))
                    if (fyllo := polygono(a.get("sec"))) is not None:  # εκεί που σταματά ανοιχτό (έλεγχος 4)
                        diavaseis.append(fyllo.intersection(q))
                else:  # φύλλο άγνωστης φοράς: τετράγωνο πλευράς = πλάτος (τόξο) και τουλάχιστον η διάβαση
                    portes.append(g.buffer(max(g.length, diavasi), cap_style="flat").intersection(q))
                plaisia.append((g, lim_syr if syr else lim))
        # το ύψος του χώρου σε μονάδες της σελίδας, όπως τα κουτιά (ana_metro ≠ 100 κλιμακώνεται)
        ypsos = self.cm(_ypsos(r, float(self.t("topothetisi", "ypsos_xwris_tavani_cm"))))
        kat = str(r.get("katigoria") or "")
        x = Xoros(str(r["name"]), str(r["id"]), kat, q, toixoi, portes, parathyra, ypsos, plaisia)
        x.q_olo, x.koutia = q_olo, koutia
        for s in self.skales:  # το κενό / ίχνος είναι εμπόδιο και για τις ζώνες χρήσης· το πλατύσκαλο μόνο για κουτιά
            x.kouti += [g for p in s["perigramma"] if (g := Polygon(p).buffer(0)).intersects(q)]
            if s["platyskalo"] and (g := Polygon(s["platyskalo"]).buffer(0)).intersects(q):
                x.platyskala.append(g)
        x.platyskala += diavaseis
        # άνοιγμα χωρίς φύλλο: η διάβασή του μένει ελεύθερη όπως σε συρόμενη (ADR-0012)
        x.platyskala += [o.diavasi(diavasi).intersection(q) for o in self.anoikta if o.perasma and x.id in (o.a, o.b)]
        x.apo_ifc = self.apo_ifc.get(x.id, [])
        anw = float(self.t("genika", "ypsos_anw_epiplwn_cm"))
        for e in x.apo_ifc:
            if float(e.get("y0", 0)) < anw and (p := polygono(e.get("p"))) is not None:
                x.kouti.append(p)
                if oikogeneia_epiplou(e, self.kan) == "ΚΡΕΒΑΤΙ":
                    x.krevatia.append(p)
        x.zwnes += [p for z in self.zwnes_ifc.get(x.id, []) if (p := polygono(z.get("p"))) is not None]
        return x

    # ---------------------------------------------------------------- έπιπλα του IFC
    def orise_yparxonta(
        self,
        rooms: Iterable[Mapping[str, Any]],
        epipla: Sequence[Mapping[str, Any]],
        zwnes: Sequence[Mapping[str, Any]],
    ) -> None:
        """Τα έπιπλα που έχει ήδη το μοντέλο: εμπόδια στον χώρο τους και είδη που δεν ξαναμπαίνουν."""
        xwroi = Xwroi(rooms, polygono)
        self.apo_ifc, self.zwnes_ifc = xwroi.ana_xwro(epipla), xwroi.ana_xwro(zwnes)
        self._kwd_ifc = {str(e.get("kwd")) for e in epipla if e.get("kwd")}

    def _oik(self, n: object) -> str:
        return oikogeneia(n, self.kan)

    def _exei(self, x: Xoros, n: object) -> bool:
        """Έχει ήδη ο χώρος, από το IFC, έπιπλο της ίδιας οικογένειας με το ``n``;"""
        o = self._oik(n)
        ola = (
            [e for es in self.apo_ifc.values() for e in es]
            if o in self.t("topothetisi", "ena_ana_epipedo")
            else x.apo_ifc
        )
        return any(oikogeneia_epiplou(e, self.kan) == o for e in ola)

    def _paroxi_allou(self, x: Xoros, n: object) -> bool:
        """Συσκευή ``ena_ana_epipedo`` που η παροχή της είναι σε άλλον χώρο του επιπέδου: δεν προτείνεται εδώ."""
        o = self._oik(n)
        return o in self.t("topothetisi", "ena_ana_epipedo") and any(
            k != x.id and any(self._oik(p) == o for p in ps) for k, ps in self.paroxes.items()
        )

    def _agnosta(self, x: Xoros) -> None:
        """Έπιπλο του IFC που δεν ανήκει σε καμία γνωστή οικογένεια: η πρόταση ίσως βάλει δεύτερο του ίδιου."""
        agnosta = [e for e in x.apo_ifc if not gnosti_oikogeneia(e["n"], self.kan, str(e.get("typos_ifc") or ""))]
        if agnosta:
            onomata = ", ".join(sorted({str(e["n"]) for e in agnosta}))
            self._prosoxh(x, f"άγνωστη οικογένεια επίπλου του IFC ({onomata}): έλεγχος μήπως η πρόταση το διπλασιάζει")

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
        empodia_k = x.kouti + x.zwnes + x.portes + x.platyskala + (x.parathyra if psilo else [])
        for g in kouti:
            if any(g.intersection(e).area > self.tol for e in empodia_k):
                return False
        return all(not any(z.intersection(e).area > self.tol for e in x.kouti) for z in zwnes)

    # ---------------------------------------------------------------- έξοδος
    def _kwdikos(self, katigoria: str) -> str:
        pr = dict(self.t("topothetisi", "kwd")).get(katigoria, "Ε")
        while True:
            self._kwd[pr] = self._kwd.get(pr, 0) + 1
            if (kwd := f"{pr}{self._kwd[pr]:02d}") not in self._kwd_ifc:
                return kwd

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
    def _theseis(
        self, x: Xoros, platos: float, gwnia: bool = False, toixoi: Iterable[Toixos] | None = None
    ) -> Iterator[tuple[Toixos, float]]:
        for t in x.toixoi if toixoi is None else toixoi:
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
        # κουζίνα από το IFC: ο πάγκος είναι του μοντέλου, δεν μπαίνει δεύτερος
        pagkos = [
            e for e in stasi if e.get("omada") == "pagkos" and not self._exei(x, e["n"]) and not e.get("me_paroxi")
        ]
        if self._exei(x, "ΚΟΥΖ"):
            leipei = [str(e["n"]) for e in pagkos if self._oik(e["n"]) != "ΚΟΥΖ"]
            if leipei:
                self._prosoxh(x, f"η κουζίνα του μοντέλου δεν έχει {', '.join(leipei)}")
            pagkos = []
        elif (ner := self._sketos_neroxytis(x, stasi)) is not None:  # σκέτος νεροχύτης: ο πάγκος μπαίνει γύρω του
            self._pagkos_gyro(x, kt, stasi, ner)
            pagkos = []
        mhkos = sum(self.cm(e["platos"]) for e in pagkos)
        vathos = max((self.cm(e["vathos"]) for e in pagkos), default=0.0)
        zwnes_d = [max(self.cm(e.get("zwnh", 0)) for e in pagkos)] if pagkos else []
        zwnes_d += [self.cm(kt["elaxisto_zwnh_pagkou"]["timi"])] if pagkos else []
        topothetithike = False
        for zd in zwnes_d:
            for t, s in self._theseis(x, mhkos):
                kouti, s1 = [], s
                for e in pagkos:
                    s2 = s1 + self.cm(e["platos"])
                    kouti.append(_orth(t, s1, s2, 0, self.cm(e["vathos"])))
                    s1 = s2
                zwnh = _orth(t, s, s + mhkos, vathos, vathos + zd)
                if not self._xwraei(x, kouti, [zwnh], True):
                    continue
                for e, k in zip(pagkos, kouti, strict=True):
                    self._epiplo(x, str(e["n"]), k, [float(v) for v in e["y"]])
                self._zwnh(x, f"ΖΩΝΗ_ΠΑΓΚΟΥ {round(zd / self.k)}", zwnh)
                if zd < zwnes_d[0]:
                    self._prosoxh(x, f"ζώνη πάγκου {round(zd / self.k)} (όχι {round(zwnes_d[0] / self.k)})")
                seira, s1 = [], s
                for e in pagkos:
                    seira.append((str(e["n"]), float(e["y"][1]), t, s1, s1 + self.cm(e["platos"])))
                    s1 += self.cm(e["platos"])
                self._pano(x, stasi, [seira])
                topothetithike = True
                break
            if topothetithike:
                break
        if pagkos and not topothetithike:
            self._prosoxh(x, "ο πάγκος της κουζίνας δεν χωρά σε κανέναν τοίχο")
        # καθιστικό (καναπές, τραπεζάκι, TV) πριν από την τραπεζαρία, που μπαίνει ελεύθερη στον χώρο
        epipla = list(kt.get("epipla", []))
        ana = {str(e["n"]): e for e in epipla}
        if "ΚΑΝΑΠΕΣ_3" in ana and (
            self._exei(x, "ΚΑΝΑΠΕΣ") or self.me_enallaktika(x, epipla, "ΚΑΝΑΠΕΣ_3", self.sto_toixo) is not None
        ):
            if "ΤΡΑΠΕΖΑΚΙ" in ana and not self._exei(x, "ΤΡΑΠΕΖΑΚΙ") and not self.mprosta(x, ana["ΤΡΑΠΕΖΑΚΙ"]):
                self._prosoxh(x, "το ΤΡΑΠΕΖΑΚΙ δεν χωρά μπροστά στον καναπέ")
            if "ΕΠΙΠΛΟ_TV" in ana and not self._exei(x, "ΕΠΙΠΛΟ_TV") and not self.apenanti(x, ana["ΕΠΙΠΛΟ_TV"]):
                self._prosoxh(x, "το ΕΠΙΠΛΟ_TV δεν χωρά απέναντι από τον καναπέ")
        if "ΤΡΑΠΕΖΙ_4" in ana and not self._exei(x, "ΤΡΑΠΕΖΙ"):
            self.me_enallaktika(x, epipla, "ΤΡΑΠΕΖΙ_4", self.trapezi)

    def _sketos_neroxytis(self, x: Xoros, stasi: list[Mapping[str, Any]]) -> Polygon | None:
        """Ο νεροχύτης του μοντέλου, όταν ο χώρος δεν έχει ντουλάπι που να τον φέρει (``kalyptei``)."""
        oik = {str(e["kalyptei"]) for e in stasi if "kalyptei" in e}
        return next(
            (
                p
                for e in x.apo_ifc
                if oikogeneia_epiplou(e, self.kan) in oik and (p := polygono(e.get("p"))) is not None
            ),
            None,
        )

    def _pagkos_gyro(self, x: Xoros, kt: Mapping[str, Any], stasi: list[Mapping[str, Any]], ner: Polygon) -> None:
        """Ο πάγκος γύρω από τον νεροχύτη του μοντέλου, με τις συσκευές μπροστά στις παροχές τους (ADR-0016).

        Πρώτα όσα κομμάτια και παροχές γίνεται, μετά η άνετη ζώνη εργασίας, μετά η σειρά. Ό,τι δεν χωρά και κάθε
        παροχή πιο μακριά από ``anoxi_paroxis_cm`` γράφεται ΠΡΟΣΟΧΗ. Αν δεν στέκει καμία διάταξη, μένει το ντουλάπι
        του νεροχύτη μόνο του.
        """
        x.kouti = [k for k in x.kouti if not k.equals(ner)]  # μέσα στο ντουλάπι του, δεν είναι εμπόδιο
        par = self.t("topothetisi", "pagkos_gyro_apo_neroxyti")
        omada = [e for e in stasi if e.get("omada") == "pagkos"]
        dikes = self.paroxes.get(x.id, {})
        paroxes = {str(e["n"]): dikes[o] for e in omada if (o := typos_onomatos(str(e["n"]), dikes)) is not None}
        ana = {
            str(e["n"]): e
            for e in omada
            if not self._exei(x, e["n"]) and (not e.get("me_paroxi") or str(e["n"]) in paroxes)
        }
        ntoul = next(e for e in ana.values() if "kalyptei" in e)
        pagkos = next(n for n in ana if n.startswith(str(par["pagkos"])))
        pr = kz.Protimiseis(
            par["dipla"],
            par["oxi_dipla"],
            par["akri"],
            [self.cm(w) for w in par["platos_pagkou_cm"]],
            par["ligotero_anagkaia"],
            self.cm(par["anoxi_paroxis_cm"]),
            self.cm(par["vima_cm"]),
        )
        elax, skali = (
            self.cm(self.t("topothetisi", k)) for k in ("elaxisto_mhkos_toixou_cm", "anoxi_skaliou_toixou_cm")
        )
        toixoi = [kz.Skelos(t.a, t.u, t.n, t.mhkos) for t in _toixoi(x.q_olo, elax, skali)]
        kom = {n: kz.Kommati(n, self.cm(e["platos"]), self.cm(e["vathos"])) for n, e in ana.items()}
        kn_ = str(ntoul["n"])
        alla = [k for n, k in kom.items() if n != kn_]
        zwnes_d = [max(self.cm(e.get("zwnh", 0)) for e in ana.values()), self.cm(kt["elaxisto_zwnh_pagkou"]["timi"])]
        podia = float(self.t("topothetisi", "ypsos_podias_parathyrou_cm"))

        def stekei(th: kz.Thesi) -> bool:
            meri = [th.g] if th.n else kommatia(th.g.difference(unary_union(x.koutia)))  # ο πάγκος περνά μπροστά τους
            psilo = bool(th.n) and float(ana[th.n]["y"][1]) > podia
            return all(self._xwraei(x, [g], [], psilo) for g in meri)

        oles = kz.diataxeis(toixoi, ner, kom[kn_], alla, paroxes, x.koutia, pr, pagkos, stekei)
        for _, omoies in itertools.groupby(oles, key=lambda dt: dt.vathmos[:2]):
            lista = list(omoies)
            for zd in zwnes_d:
                for dt in lista:
                    zwnes = self._zwnes_diataxis(x, dt, kom[kn_].vathos, zd)
                    if zwnes is not None:
                        self._grapse_diataxi(
                            x, dt, ana, pagkos, zwnes, zd < zwnes_d[0], round(zd / self.k), paroxes, stasi
                        )
                        return
        self._prosoxh(x, "ο πάγκος δεν χωρά γύρω από τον νεροχύτη του μοντέλου: μένει μόνο το ντουλάπι του")
        for sk in toixoi:
            if (th := kz.thesi_ntoulapiou(sk, kz.simeia(ner), kom[kn_], pr.vima)) is not None:
                t, a, b = _toixos(sk), th[1], th[1] + kom[kn_].mhkos
                g = _orth(t, a, b, 0, kom[kn_].vathos)
                if self._mesa(x, g) and not any(g.intersection(k).area > self.tol for k in x.kouti):
                    self._epiplo(x, kn_, g, [float(v) for v in ntoul["y"]])
                    self._zwnh(
                        x,
                        f"ΖΩΝΗ_ΠΑΓΚΟΥ {round(zwnes_d[1] / self.k)}",
                        _orth(t, a, b, kom[kn_].vathos, kom[kn_].vathos + zwnes_d[1]),
                    )
                    return

    def _zwnes_diataxis(self, x: Xoros, dt: kz.Diataxi, vathos: float, zd: float) -> list[Polygon] | None:
        """Οι ζώνες εργασίας της διάταξης, μία ανά τοίχο, ή ``None`` αν κάποια δεν μένει ελεύθερη."""
        zwnes = []
        for seira in kz.ana_toixo(dt.theseis):
            sk = seira[0][1]
            zwnes.append(
                sk.orth(seira[0][2], seira[-1][3], max([vathos, *(th.vathos for th, *_ in seira)]), vathos + zd)
            )
        rixa = [th.sk.orth(th.s0, th.s1, 0.0, min(th.vathos, vathos)) for th in dt.theseis]
        if any(z.intersection(g).area > self.tol for z in zwnes for g in rixa):
            return None
        return zwnes if all(self._xwraei(x, [], [z], False) for z in zwnes) else None

    def _grapse_diataxi(
        self,
        x: Xoros,
        dt: kz.Diataxi,
        ana: Mapping[str, Mapping[str, Any]],
        pagkos: str,
        zwnes: list[Polygon],
        steni: bool,
        zwnh_cm: int,
        paroxes: Mapping[str, Simeio],
        stasi: list[Mapping[str, Any]],
    ) -> None:
        """Γράφει τα κομμάτια, τα γεμίσματα του πάγκου, τα πάνω ντουλάπια, τις ζώνες και όσα δεν ταιριάζουν."""
        proth = pagkos.rsplit("_", 1)[0]
        y_pagkou = [float(v) for v in ana[pagkos]["y"]]
        for th in dt.theseis:
            platos = round((th.s1 - th.s0) / self.k)
            if th.n and th.n != pagkos:
                self._epiplo(x, th.n, th.g, [float(v) for v in ana[th.n]["y"]])
                continue
            if platos < 2:  # αρμός, όχι κομμάτι
                continue
            onoma = f"{proth}_ΓΩΝΙΑΣ" if th.gonia else f"{proth}_{platos}"
            for g in kommatia(th.g.difference(unary_union(x.koutia))):
                self._epiplo(x, onoma, g, y_pagkou)
        y1 = {n: float(e["y"][1]) for n, e in ana.items()}
        self._pano(
            x,
            stasi,
            [
                [(th.n, y1.get(th.n, y_pagkou[1]), _toixos(sk), a, b) for th, sk, a, b in seira]
                for seira in kz.ana_toixo(dt.theseis)
            ],
        )
        for z in zwnes:  # στη γωνία, η άκρη της μιας πλευράς μπαίνει λίγο στη ζώνη της άλλης
            for g in kommatia(z.difference(unary_union([th.g for th in dt.theseis]))):
                self._zwnh(x, f"ΖΩΝΗ_ΠΑΓΚΟΥ {zwnh_cm}", g)
        if steni:
            self._prosoxh(x, f"ζώνη πάγκου {zwnh_cm}, όχι η άνετη")
        for n in dt.leipoun:
            self._prosoxh(x, f"το {n} δεν χωρά στον πάγκο γύρω από τον νεροχύτη του μοντέλου")
        orio = self.cm(self.t("topothetisi", "pagkos_gyro_apo_neroxyti")["anoxi_paroxis_cm"])
        for th in dt.theseis:
            if th.n in paroxes and (ekso := kz.apostasi_paroxis(th, paroxes[th.n])) > orio:
                self._prosoxh(x, f"η παροχή για το {th.n} απέχει {round(ekso / self.k)} εκ. από τη θέση του στον πάγκο")

    def _pano(
        self,
        x: Xoros,
        stasi: list[Mapping[str, Any]],
        toixoi: Sequence[Sequence[tuple[str, float, Toixos, float, float]]],
    ) -> None:
        """Πάνω ντουλάπια πάνω από τον πάγκο (εκτός από τα ψηλά, π.χ. ψυγείο) και απορροφητήρας στις εστίες.

        ``toixoi``: ανά τοίχο, τα κομμάτια του πάγκου στη σειρά (όνομα, πάνω ύψος, τοίχος, από, ως). Μπροστά σε
        παράθυρο ή πάνω σε κουτί στήλης δεν μπαίνει ντουλάπι.
        """
        for e in stasi:
            if "anw_apo" not in e:
                continue
            y = [float(v) for v in e["y"]]
            d = self.cm(e["vathos"])
            if e["anw_apo"] == "pagkos":
                ksexwrista = {str(a["anw_apo"]) for a in stasi if a.get("anw_apo") not in (None, "pagkos")}
                kommatia_p: list[tuple[Toixos, float, float]] = []
                for seira in toixoi:
                    prin: float | None = None  # ως πού φτάνει το κομμάτι που συνεχίζεται
                    for n, y1, t, a, b in seira:
                        if y1 > y[0] or n in ksexwrista or not self._elefthero_pano(x, _orth(t, a, b, 0, d), y[0]):
                            prin = None
                            continue
                        if prin is not None and abs(prin - a) < 1e-6:
                            kommatia_p[-1] = (t, kommatia_p[-1][1], b)
                        else:
                            kommatia_p.append((t, a, b))
                        prin = b
                for i, (t, a, b) in enumerate(kommatia_p):
                    onoma = str(e["n"]) + (f"_{i + 1}" if len(kommatia_p) > 1 else "")
                    self._anw(x, onoma, _orth(t, a, b, 0, d), y)
                continue
            for n, _, t, a, b in itertools.chain.from_iterable(toixoi):
                if n == str(e["anw_apo"]):
                    m = (a + b) / 2
                    w = self.cm(e.get("platos", (b - a) / self.k))
                    self._anw(x, str(e["n"]), _orth(t, m - w / 2, m + w / 2, 0, d), y)

    def _elefthero_pano(self, x: Xoros, g: Polygon, y0: float) -> bool:
        """Χωρίς παράθυρο και χωρίς κουτί στήλης στο ύψος των πάνω ντουλαπιών."""
        oik = self.t("topothetisi", "synexeia_toixou")
        psila = [e for e in x.apo_ifc if float(e.get("y1", 0)) > y0 and oikogeneia_epiplou(e, self.kan) in oik]
        empodia = x.parathyra + [p for e in psila if (p := polygono(e.get("p"))) is not None]
        return not any(g.intersection(p).area > self.tol for p in empodia)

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
            if any(g.intersection(p).area > self.tol for g in karekles for p in x.platyskala):
                continue  # η ζώνη των καρεκλών επιτρέπεται στο πλατύσκαλο, οι ίδιες οι καρέκλες όχι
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
        for ep in [*reversed(self.ap.epipla), *x.apo_ifc]:
            g = Polygon(ep["p"])
            # ίδιο όνομα σε δύο χώρους: μόνο ό,τι μπήκε σε αυτόν τον χώρο
            idio = str(ep["n"]).startswith(n) or oikogeneia_epiplou(ep, self.kan) == n
            if ep["xwros"] in (x.onoma, x.id) and idio and g.intersection(x.q).area > g.area / 2:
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
        zk = next(
            (
                z
                for z in [*reversed(self.ap.zwnes), *self.zwnes_ifc.get(x.id, [])]
                if z["xwros"] == x.id and Polygon(z["p"]).distance(g) <= self.cm(0.5) and "ΚΑΡΕΚΛ" not in z["n"]
            ),
            None,
        )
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
        ntoul = "ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ" if "ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ" in ana and not self._exei(x, "ΝΤΟΥΛΑΠΑ") else None
        if self._exei(x, "ΚΡΕΒΑΤΙ"):
            if ntoul:
                self.me_enallaktika(x, epipla, ntoul, self.ntoulapa)
            return
        kom = None if self._exei(x, "ΚΟΜΟΔΙΝΟ") else ana.get("ΚΟΜΟΔΙΝΟ")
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
        # #551: ο χώρος δεν αλλάζει (κάθε αποτυχημένη δοκιμή κρεβατιού επαναφέρεται) ως τη στιγμή που κάποιο
        # κρεβάτι τελικά χωρέσει· η λίστα θέσεων της ντουλάπας χωρίς κρεβάτι υπολογίζεται λοιπόν μία φορά.
        ntoul_theseis = self._ntoulapa_theseis(x, ana[ntoul]) if ntoul is not None else None

        def dokimi(plevres: int, me_ntoulapa: bool) -> str | None:
            for n in onomata:
                kai: Callable[[], bool] | None = partial(self._makria_apo_ntoulapes, x) if me_ntoulapa else None
                if me_ntoulapa and ntoul is not None:
                    kai = partial(
                        self.ntoulapa, x, ana[ntoul], mono_me_apostasi=True, theseis_xwris_krevati=ntoul_theseis
                    )
                if self.krevati(x, ana[n], kom, plevres, podia, kai):
                    return n
            return None

        n = dokimi(plevres, True)
        if n is not None:
            if n != onomata[0]:
                self._prosoxh(x, f"{n} αντί για {onomata[0]}: το {onomata[0]} δεν χωρά με πλήρεις ζώνες και ντουλάπα")
            return True
        n = dokimi(plevres, False)
        if n is not None:
            if self._exei(x, "ΝΤΟΥΛΑΠΑ"):
                self._prosoxh(x, f"{n} με πλήρεις ζώνες, πιο κοντά από το όριο στην ντουλάπα του μοντέλου")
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

    def _makria_apo_ntoulapes(self, x: Xoros) -> bool:
        """Κρατά το κρεβάτι την κρίσιμη απόσταση από τις ντουλάπες που έχει ήδη το μοντέλο;"""
        orio = self.cm(float(self.t("krisimes_apostaseis", "krevati_ntoulapa")))
        anoxi = self.cm(float(self.t("krisimes_apostaseis", "anoxi_cm")))
        nt = [p for e in x.apo_ifc if self._oik(e["n"]) == "ΝΤΟΥΛΑΠΑ" and (p := polygono(e.get("p"))) is not None]
        return all(p.distance(kr) >= orio - anoxi for p in nt for kr in x.krevatia)

    def krevati(
        self,
        x: Xoros,
        e: Mapping[str, Any],
        komodino: Mapping[str, Any] | None,
        plevres: int = 2,
        podia: bool = True,
        kai: Callable[[], bool] | None = None,
    ) -> bool:
        """Κεφάλι στον τοίχο· ζώνες σε ``plevres`` πλάγια (2 ή 1) και στα πόδια· κομοδίνα στις πλευρές με ζώνη.

        Με ``kai`` (π.χ. η ντουλάπα) η θέση κρατιέται μόνο αν πετύχει και αυτό· αλλιώς δοκιμάζεται η επόμενη,
        με την ίδια πάντα σειρά και το πολύ ``megistes_theseis_krevatiou`` θέσεις. Αν δεν χωρά σε κανέναν
        (ενωμένο) τοίχο, δοκιμάζονται και όσα τμήματα ενός τοίχου με σκαλί δεν δοκιμάστηκαν (#551: η ένωση κρατά τη
        γραμμή της πλευράς που προεξέχει, χάνοντας ως το ``anoxi_skaliou_toixou_cm`` στο εσοχικό τμήμα),
        πριν γυρίσει ``False`` και προκαλέσει υποχώρηση σε μικρότερο κρεβάτι.
        """
        apomenoun = int(self.t("topothetisi", "megistes_theseis_krevatiou"))
        w, d = self.cm(e["platos"]), self.cm(e["vathos"])
        zp, zpod = self.cm(e["zwnes"]["plai"]), self.cm(e["zwnes"]["podia"])
        kd = self.cm(komodino["vathos"]) if komodino else 0.0
        kw = self.cm(komodino["platos"]) if komodino else 0.0
        span = w + plevres * zp
        parallages = [(True, True)] if plevres >= 2 else [(True, False), (False, True)]

        def dokimh(toixoi: Iterable[Toixos]) -> bool:
            nonlocal apomenoun
            protimisi = sorted(
                self._theseis(x, span, toixoi=toixoi), key=lambda ts: abs(ts[1] + span / 2 - ts[0].mhkos / 2)
            )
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
                    prin = self._katastasi(x)
                    self._epiplo(x, str(e["n"]), k, [float(v) for v in e["y"]])
                    x.krevatia.append(k)
                    for i, g in enumerate(kom):
                        assert komodino is not None
                        self._epiplo(x, f"{komodino['n']}_{i + 1}", g, [float(v) for v in komodino["y"]])
                    for pl, g in plagies:
                        self._zwnh(x, f"ΖΩΝΗ_ΚΡΕΒΑΤΙΟΥ_{pl} {e['zwnes']['plai']}", g)
                    if zpo is not None:
                        self._zwnh(x, f"ΖΩΝΗ_ΠΟΔΙΩΝ {e['zwnes']['podia']}", zpo)
                    if kai is None or kai():
                        return True
                    self._epanafora(x, prin)
                    apomenoun -= 1
                    if apomenoun <= 0:
                        return False
            return False

        if dokimh(x.toixoi):
            return True
        if apomenoun <= 0:
            return False
        tmimata = _toixoi(x.q, self.cm(self.t("topothetisi", "elaxisto_mhkos_toixou_cm")), 0.0)
        # συγκρίνονται οι ίδιοι οι τοίχοι, όχι το πλήθος τους: προεξοχή πιο κοντή από το ελάχιστο μήκος τοίχου δεν
        # μένει στα τμήματα, άρα το πλήθος μπορεί να είναι ίδιο ενώ το εσοχικό τμήμα δεν έχει δοκιμαστεί
        return dokimh([t for t in tmimata if t not in x.toixoi])

    def _ntoulapa_theseis(self, x: Xoros, e: Mapping[str, Any]) -> list[tuple[Toixos, float, float]]:
        """Θέσεις όπου χωρά η ντουλάπα ``e`` στον χώρο όπως είναι τώρα, με το μέγιστο μήκος σε καθεμιά.

        Το να προστεθεί κρεβάτι στον χώρο μόνο μειώνει (ποτέ αυξάνει) το μέγιστο μήκος που χωρά σε κάθε
        θέση, οπότε αυτός ο κατάλογος είναι ασφαλές πάνω όριο για να ξεκινά από εκεί η αναζήτηση με κρεβάτι
        ήδη τοποθετημένο (#551: η ``ntoulapa`` δεν ξανασαρώνει από το ``megisto_mhkos_ntoulapas_cm`` σε κάθε
        δοκιμή κρεβατιού της ``_krevati_rolou``).
        """
        d = self.cm(e["vathos"])
        zd = self.cm(e.get("zwnh", 0))
        elax = self.cm(e["elaxisto_mhkos"])
        meg = self.cm(self.t("topothetisi", "megisto_mhkos_ntoulapas_cm"))
        theseis: list[tuple[Toixos, float, float]] = []
        for t, s in self._theseis(x, elax):
            mhkos = min(meg, t.mhkos - s)
            while mhkos >= elax - 1e-9:
                k = _orth(t, s, s + mhkos, 0, d)
                z = _orth(t, s, s + mhkos, d, d + zd)
                if self._xwraei(x, [k], [z], True):
                    theseis.append((t, s, mhkos))
                    break
                mhkos -= self.vima
        return theseis

    def ntoulapa(
        self,
        x: Xoros,
        e: Mapping[str, Any],
        mono_me_apostasi: bool = False,
        theseis_xwris_krevati: list[tuple[Toixos, float, float]] | None = None,
    ) -> bool:
        """Ντουλάπα στον τοίχο, όσο πιο μακριά χωρά (ως το μέγιστο), ως το ταβάνι.

        Προτιμά θέσεις που κρατούν την κρίσιμη απόσταση ``krisimes_apostaseis.krevati_ntoulapa`` από το
        κρεβάτι· μόνο αν δεν υπάρχει καμία, κρατά την καλύτερη θέση και το εύρημα το γράφει το ``meleti.metopa``.
        Με ``mono_me_apostasi`` δεν μπαίνει αν καμία θέση δεν κρατά την απόσταση (#528: πρώτο βήμα της κλιμάκωσης).

        Με ``theseis_xwris_krevati`` (#551: ο καλών τις υπολόγισε μία φορά στον χώρο χωρίς το κρεβάτι, π.χ. η
        ``_krevati_rolou`` που δοκιμάζει πολλά κρεβάτια στον ίδιο χώρο) η αναζήτηση ξεκινά από το ήδη γνωστό
        μέγιστο μήκος κάθε θέσης αντί να σαρώνει ξανά από το ``megisto_mhkos_ntoulapas_cm``· άδεια λίστα
        σημαίνει ότι δεν χωρά πουθενά, οπότε επιστρέφει αμέσως.
        """
        d = self.cm(e["vathos"])
        zd = self.cm(e.get("zwnh", 0))
        elax = self.cm(e["elaxisto_mhkos"])
        y = [0.0, round(x.ypsos / self.k, 1)]
        orio = self.cm(float(self.t("krisimes_apostaseis", "krevati_ntoulapa")))
        anoxi = self.cm(float(self.t("krisimes_apostaseis", "anoxi_cm")))
        if theseis_xwris_krevati is None:
            theseis_xwris_krevati = self._ntoulapa_theseis(x, e)
        if not theseis_xwris_krevati:
            return False
        # (κρατά την απόσταση, μήκος) — πρώτα η απόσταση, μετά το μήκος
        kalyterh: tuple[bool, float, Toixos, float] | None = None
        for t, s, meg_xwris in theseis_xwris_krevati:
            mhkos = meg_xwris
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
            if self._exei(x, e["n"]) or self._paroxi_allou(x, e["n"]):
                continue
            if e.get("gwnia"):
                if not self.sto_toixo(x, e, gwnia=True) and not e.get("proairetiko"):
                    self._prosoxh(x, f"το {e['n']} δεν χωρά σε γωνία")
            else:
                self.me_enallaktika(x, epipla, str(e["n"]), self.sto_toixo)

    def kykloforia(self, x: Xoros, kt: Mapping[str, Any]) -> None:
        epipla = list(kt.get("epipla", []))
        for e in epipla:
            if not self._exei(x, e["n"]):
                self.me_enallaktika(x, epipla, str(e["n"]), self.sto_toixo)

    def domatio(self, r: Mapping[str, Any], anoigmata: list[Mapping[str, Any]]) -> None:
        typoi: Mapping[str, Any] = self.kan["typoi"]
        kt = typoi.get(str(r.get("katigoria") or ""))
        if kt is None:
            return
        x = self.xoros(r, anoigmata)
        katig = x.katigoria
        prin = len(self.ap.epipla)
        if katig == "ΚΟΥΖΙΝΑ":
            self.kouzina(x, kt)
        elif katig == "ΥΠΝΟΔΩΜΑΤΙΟ":
            self.ypnodwmatio(x, kt)
        elif katig == "ΛΟΥΤΡΟ/WC":
            self.loutro(x, kt)
        elif katig == "ΚΥΚΛΟΦΟΡΙΑ":
            self.kykloforia(x, kt)
        if len(self.ap.epipla) > prin:
            self._agnosta(x)


def topothetise(
    d: Mapping[str, Any],
    kan: Mapping[str, Any] | None = None,
    ana_metro: float = 100.0,
    paralipsi: Iterable[str] = (),
    yparxonta: tuple[Sequence[Mapping[str, Any]], Sequence[Mapping[str, Any]]] = ([], []),
) -> Apotelesma:
    """Τα έπιπλα / οι ζώνες όλων των δωματίων της σελίδας ``d`` (από ``meleti_akinitou``).

    ``paralipsi``: ids δωματίων που δεν παίρνουν αυτόματη πρόταση.
    ``yparxonta``: (έπιπλα, ζώνες) που έχει ήδη το μοντέλο. Μένουν όπως είναι, είναι εμπόδια για τα υπόλοιπα, και
    ο χώρος τους συμπληρώνεται μόνο με τις οικογένειες επίπλων που του λείπουν (κρεβάτι, καναπές…).
    """
    tp = Topothetis(kan if kan is not None else kn.diavase(), ana_metro)
    tp.skales = list(d.get("skales", []))
    tp.anoikta = an.anoikta_selidas(d, tp.kan, ana_metro)
    ektos = set(paralipsi)
    tp.orise_yparxonta(d.get("rooms", []), *yparxonta)
    par = (d.get("paragogi") or {}).get("paroxes", {})
    tp.paroxes = {k: {n: (float(p[0]), float(p[1])) for n, p in ps.items()} for k, ps in par.items()}
    tp.orise_rolous(d.get("rooms", []))
    for r in d.get("rooms", []):
        if r.get("id") in ektos:
            continue
        tp.domatio(r, list(d.get("anoigmata", [])))
    if tp.ap.epipla:
        tp.ap.res.insert(0, ["INFO", f"έπιπλα: {tp.endeixi} ({len(tp.ap.epipla)} στοιχεία)"])
    return tp.ap


def efarmose(
    d: dict[str, Any],
    kan: Mapping[str, Any] | None = None,
    ana_metro: float = 100.0,
    paralipsi: Iterable[str] = (),
    yparxonta: tuple[Sequence[Mapping[str, Any]], Sequence[Mapping[str, Any]]] = ([], []),
) -> Apotelesma:
    """Γράφει το αποτέλεσμα στη σελίδα: ``epipla``, ``zwnes``, γραμμές στο ``res`` και τη μέτρηση ΠΡΟΣΟΧΗ."""
    ap = topothetise(d, kan, ana_metro, paralipsi, yparxonta)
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
