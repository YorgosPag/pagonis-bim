"""ΜΕΛ-ΟΛΑ φάση 2δ (pagonis-elegxoi#454): οι κοινοί έλεγχοι επίπλωσης, με δομημένα ευρήματα BCF.

Οι έλεγχοι του ``epipla_sxhmatika.py`` (απογραφή §4), γενικευμένοι για κάθε διαμέρισμα της σελίδας
(``meleti_akinitou``) και με όλες τις τιμές από το ``kanones_domation.json`` (ΠΑΡ-01):

- 1 έπιπλο / ζώνη μέσα στον χώρο · 2 κουτί × κουτί (κοινό ύψος) · 3 κουτί × ζώνη άλλου επίπλου
- 4 φύλλο πόρτας × κουτί / ζώνη · 5 απόσταση από το πλαίσιο πόρτας · 5b φύλλα ανοιγόμενης ντουλάπας
- 5c πόρτες συσκευών κουζίνας · τρίγωνο κουζίνας · 6b διαδρομές από την είσοδο · 6c διαδρομές με καθισμένο
- 7 ελάχιστα πλάτη χώρων (ο 8, εμβαδά, γράφεται ήδη από την ``paragogi``)
- 3b ελεύθερο βάθος μπροστά στη λεκάνη ως τοίχο ή είδος · 10 εστία, απορροφητήρας, ψηλό έπιπλο σε παράθυρο
- 9 έπιπλο / ζώνη πάνω στην εσωτερική σκάλα, έπιπλο στο πλατύσκαλό της (ADR-0010)

Κάθε αποτυχία γίνεται εύρημα ``{k, t, elegxos, refs, bbox}`` στο ``evrimata`` της σελίδας, μια γραμμή στο ``res``
και (με ``themata_bcf``) ένα νέο θέμα BCF· τίποτα δεν κρύβεται. Μονάδες: συντεταγμένες της σελίδας· οι τιμές
των κανόνων (εκ.) κλιμακώνονται με ``ana_metro / 100``, τα ύψη ``y0`` / ``y1`` είναι σε εκ.
"""

from __future__ import annotations

import json
import math
import re
import tempfile
import uuid
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from ..entoles_koina import bcf
from . import anoikta as an
from . import evrima_kleidi as ek
from . import kanones as kn
from .dilomenes import VLEPEI
from .prothema import EIDH_YGIEINHS, Kouti, enthetos, typos_eidous
from .prothema import typos_onomatos as _typos
from .xwroi import Xwroi

SYGKROUSI, PROSOXI, INFO, OK = "ΣΥΓΚΡΟΥΣΗ", "ΠΡΟΣΟΧΗ", "INFO", "OK"
DEN_ELEGXTHIKE = "ΔΕΝ ΕΛΕΓΧΘΗΚΕ"
TYPOS_BCF = {SYGKROUSI: "Clash", PROSOXI: "Issue"}
Simeio = tuple[float, float]


@dataclass
class Stoixeio:
    """Έπιπλο (κουτί με ύψη) ή ζώνη χρήσης (y0 = y1 = 0)."""

    n: str
    xwros: str
    g: Polygon
    y0: float = 0.0
    y1: float = 0.0
    typos_ifc: str = ""
    vlepei: str = ""


@dataclass
class Anoigma:
    n: str
    typos: str
    line: LineString
    sec: Polygon | None
    global_id: str
    eisodos: bool
    kato: float = 0.0  # κάτω μέρος πάνω από το δάπεδο, εκ. (πορτάκι παταριού)


@dataclass
class Evrima:
    k: str
    t: str
    elegxos: str
    refs: list[str]
    bbox: list[float]

    def se_dict(self) -> dict[str, Any]:
        return {"k": self.k, "t": self.t, "elegxos": self.elegxos, "refs": self.refs, "bbox": self.bbox}


@dataclass
class Apotelesma:
    evrimata: list[Evrima] = field(default_factory=list)
    res: list[list[str]] = field(default_factory=list)
    diadromh: list[list[list[float]]] = field(default_factory=list)
    fylla_ntoulapas: list[dict[str, Any]] = field(default_factory=list)
    portes_syskeywn: list[dict[str, Any]] = field(default_factory=list)
    ragues: list[dict[str, Any]] = field(default_factory=list)


def _simeia(g: BaseGeometry) -> list[list[float]]:
    """Το περίγραμμα ως [[x, z], …] σελίδας (0,1 εκ.), όπως τα ``p`` της χειροποίητης μελέτης."""
    if not isinstance(g, Polygon) or g.is_empty:
        return []
    return [[round(x, 1), round(y, 1)] for x, y in list(g.exterior.coords)[:-1]]


def _poly(p: Any) -> Polygon | None:
    if not p or len(p) < 3:
        return None
    g = Polygon([(float(q[0]), float(q[1])) for q in p]).buffer(0)
    return g if isinstance(g, Polygon) and not g.is_empty else None


def _kommatia(g: BaseGeometry) -> list[Polygon]:
    if g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    return [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon) and not p.is_empty]


def _metopo(g: Polygon, pros: Point) -> tuple[Simeio, Simeio, Simeio]:
    """Η πλευρά του κουτιού προς το ``pros``: άκρα και μοναδιαίο κάθετο προς τα έξω."""
    c = list(g.exterior.coords)[:-1]
    akmes = [(c[i], c[(i + 1) % len(c)]) for i in range(len(c))]
    a, b = min(akmes, key=lambda e: Point((e[0][0] + e[1][0]) / 2, (e[0][1] + e[1][1]) / 2).distance(pros))
    m = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
    nx, ny = -(b[1] - a[1]) / m, (b[0] - a[0]) / m
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    if (pros.x - mx) * nx + (pros.y - my) * ny < 0:
        nx, ny = -nx, -ny
    return a, b, (nx, ny)


def _mprosta_apo_toixo(g: Polygon, xwros: Polygon, anoxi: float) -> tuple[Simeio, Simeio] | None:
    """#458: μπροστινή ακμή κουτιού χωρίς ζώνη = απέναντι από την πλευρά που ακουμπά στον τοίχο (μέσο ακμής ως
    ``anoxi`` από το περίγραμμα του χώρου)· σε γωνία (δύο πλευρές) η μακριά· σε ίσα μήκη (1e-6) αυτή με το μέσο πιο
    κοντά στο κέντρο του χώρου. ``None`` αν δεν είναι τετράπλευρο, δεν ακουμπά πουθενά ή ισοβαθμεί και εκεί."""
    c = list(g.exterior.coords)[:-1]
    if len(c) != 4:
        return None
    akmes = [(c[i], c[(i + 1) % 4]) for i in range(4)]
    orio = xwros.exterior
    piso = [i for i, (a, b) in enumerate(akmes) if Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2).distance(orio) <= anoxi]
    if not piso:
        return None
    mprosta = [akmes[(i + 2) % 4] for i in piso if (i + 2) % 4 not in piso]
    if not mprosta:
        return None

    def mhkos(e: tuple[Simeio, Simeio]) -> float:
        return math.hypot(e[1][0] - e[0][0], e[1][1] - e[0][1])

    def pros_kentro(e: tuple[Simeio, Simeio]) -> float:
        return float(Point((e[0][0] + e[1][0]) / 2, (e[0][1] + e[1][1]) / 2).distance(kentro))

    megisto = max(mhkos(e) for e in mprosta)
    mprosta = [e for e in mprosta if megisto - mhkos(e) <= 1e-6]
    if len(mprosta) == 1:
        return mprosta[0]
    kentro = xwros.centroid
    mprosta.sort(key=pros_kentro)
    if pros_kentro(mprosta[1]) - pros_kentro(mprosta[0]) <= 1e-6:
        return None
    return mprosta[0]


def _tomeas(kentro: Simeio, pros: Simeio, n: Simeio, r: float, vimata: int = 16) -> Polygon:
    """Τεταρτοκύκλιο φύλλου: άρθρωση στο ``kentro``, κλειστό προς το ``pros``, ανοίγει προς το ``n``."""
    m = math.hypot(pros[0] - kentro[0], pros[1] - kentro[1]) or 1.0
    ux, uy = (pros[0] - kentro[0]) / m, (pros[1] - kentro[1]) / m
    tox = [
        (
            kentro[0] + r * (ux * math.cos(f) + n[0] * math.sin(f)),
            kentro[1] + r * (uy * math.cos(f) + n[1] * math.sin(f)),
        )
        for f in (math.pi / 2 * i / vimata for i in range(vimata + 1))
    ]
    return Polygon([kentro, *tox])


class Elegktis:
    """Οι έλεγχοι μιας σελίδας ``d`` με τους κανόνες ``kan``."""

    def __init__(self, d: Mapping[str, Any], kan: Mapping[str, Any], ana_metro: float = 100.0) -> None:
        self.kan = kan
        self.k = ana_metro / 100.0
        self.tol = self.cm2(self.t("genika", "anoxi_epikalypsis_cm2"))
        self.tol_toxo = self.cm2(self.t("genika", "anoxi_zwnhs_sto_toxo_cm2"))
        self.anw = float(self.t("genika", "ypsos_anw_epiplwn_cm"))
        self.ap = Apotelesma()
        # δύο δωμάτια μπορεί να έχουν το ίδιο όνομα (π.χ. δύο «ΔΩΜΑΤΙΟ» από το IFC): κοινή αντιστοίχιση (#444)
        self.xwroi = Xwroi(d.get("rooms", []), _poly)
        self.rooms: dict[str, tuple[Polygon, str]] = {
            k: (g, str(self.xwroi.room[k].get("katigoria") or "")) for k, g in self.xwroi.q.items()
        }
        self.epipla = [
            Stoixeio(
                str(e["n"]),
                self._xwros(str(e.get("xwros")), g),
                g,
                float(e.get("y0") or 0),
                float(e.get("y1") or 0),
                str(e.get("typos_ifc") or ""),
                str(e.get("vlepei") or ""),
            )
            for e in d.get("epipla", [])
            if (g := _poly(e.get("p"))) is not None
        ]
        self.zwnes = [
            Stoixeio(str(z["n"]), self._xwros(str(z.get("xwros")), g), g)
            for z in d.get("zwnes", [])
            if (g := _poly(z.get("p"))) is not None
        ]
        self.anoigmata: list[Anoigma] = []
        for i, a in enumerate(d.get("anoigmata", [])):
            line = a.get("line") or []
            if len(line) != 4:
                continue
            self.anoigmata.append(
                Anoigma(
                    str(a.get("n") or a.get("code") or f"ΑΝΟΙΓΜΑ_{i + 1}"),
                    str(a.get("typos", "")).upper(),
                    LineString([(line[0], line[1]), (line[2], line[3])]),
                    _poly(a.get("sec")),
                    str(a.get("global_id") or ""),
                    bool(a.get("eisodos")),
                    float(a.get("kato_cm") or 0.0),
                )
            )
        self.portes = [a for a in self.anoigmata if not a.typos.startswith("ΠΑΡΑΘ")]
        self.anoikta = an.anoikta_selidas(d, kan, ana_metro)
        self.syskeyes = [
            (str(s.get("n")), g) for s in d.get("portes_syskeywn", []) if (g := _poly(s.get("p"))) is not None
        ]

        self.skales: list[Mapping[str, Any]] = list(d.get("skales", []))
        self.keno_skalas = unary_union([g for s in self.skales for p in s["perigramma"] if (g := _poly(p)) is not None])
        self.diadromh_apo: Mapping[str, str] | None = d.get("diadromh_apo")  # μόνο σε ακίνητο με πολλά επίπεδα

    # ---------------------------------------------------------------- βοηθητικά
    def t(self, *kleidia: str) -> Any:
        return kn.timi(dict(self.kan), *kleidia)

    def cm(self, v: float) -> float:
        return float(v) * self.k

    def cm2(self, v: float) -> float:
        return float(v) * self.k * self.k

    def ek2(self, emvado: float) -> int:
        return round(emvado / (self.k * self.k))

    def ek(self, mhkos: float) -> int:
        return round(mhkos / self.k)

    def evrima(self, k: str, elegxos: str, t: str, refs: Sequence[str], geom: Sequence[BaseGeometry]) -> None:
        olo = unary_union([g for g in geom if not g.is_empty])
        bbox = [round(v, 1) for v in olo.bounds] if not olo.is_empty else []
        self.ap.evrimata.append(Evrima(k, t, elegxos, list(refs), bbox))
        self.ap.res.append([k, t])

    def _xwros(self, xwros: str, g: Polygon) -> str:
        """Ο κωδικός του χώρου ενός στοιχείου (``Xwroi.kleidi``)."""
        return self.xwroi.kleidi(xwros, g)

    def tou_xwrou(self, xwros: str) -> list[Stoixeio]:
        return [e for e in self.epipla if e.xwros == xwros]

    def kato(self, e: Stoixeio) -> bool:
        """Πιάνει το δάπεδο (όχι πάνω ντουλάπι)."""
        return e.y0 < self.anw

    def idioktites(self, z: Stoixeio) -> list[Stoixeio]:
        """Τα έπιπλα που ακουμπούν τη ζώνη χωρίς να μπαίνουν μέσα της (γεωμετρικά, για κάθε πηγή δεδομένων)."""
        return [
            e
            for e in self.tou_xwrou(z.xwros)
            if e.g.distance(z.g) <= self.cm(0.5) and e.g.intersection(z.g).area <= self.tol
        ]

    def portes_xwrou(self, q: Polygon) -> list[Anoigma]:
        return [a for a in self.portes if a.line.distance(q) <= self.cm(30.0)]

    def fyllo(self, a: Anoigma, q: Polygon) -> Polygon | BaseGeometry:
        """Το τόξο του φύλλου· χωρίς τόξο στα δεδομένα, το τετράγωνο του τοποθετητή (πλευρά = πλάτος, ≥ διάβαση)."""
        if a.sec is not None:
            return a.sec
        if "ΣΥΡΟΜ" in a.typos:
            return Polygon()  # #547: συρόμενη, κανένα φύλλο δεν ανοίγει μέσα στον χώρο
        b = max(a.line.length, self.cm(self.t("genika", "elaxisto_platos_diadromhs_cm")))
        return a.line.buffer(b, cap_style="flat").intersection(q)

    # ---------------------------------------------------------------- 1–3
    def kato_apo_skala(self, e: Stoixeio) -> BaseGeometry:
        """Τα πατήματα που η κάτω επιφάνειά τους (``kato``) είναι πιο ψηλά από το έπιπλο: εκεί χωρά από κάτω."""
        pat = [p for s in self.skales if s["rolos"] == "αφετηρία" for p in s["patimata"] if e.y1 <= p.get("kato", -1e9)]
        meri = [g for p in pat if (g := _poly(p["p"])) is not None]
        return unary_union(meri).buffer(self.cm(0.5), join_style="mitre")

    def mesa(self) -> None:
        for e in [*self.epipla, *self.zwnes]:
            if e.xwros not in self.rooms:
                self.evrima(PROSOXI, "1", f"{e.n}: άγνωστος χώρος «{e.xwros}»", [e.n], [e.g])
                continue
            anoxi = 0.5
            if e.typos_ifc in self.t("genika", "enthetoi_typoi_ifc"):  # η πλάτη του χώνεται ως τόσο στον σοβά
                anoxi = max(anoxi, float(self.t("topothetisi", "pagkos_gyro_apo_neroxyti")["anoxi_platis_cm"]))
            exw = e.g.difference(self.rooms[e.xwros][0].buffer(self.cm(anoxi))).difference(self.kato_apo_skala(e))
            if exw.area > self.tol:
                self.evrima(
                    SYGKROUSI,
                    "1",
                    f"{e.n} βγαίνει έξω από τον χώρο {e.xwros} / πέφτει σε τοίχο ή κολόνα ({self.ek2(exw.area)} εκ.²)",
                    [e.n],
                    [exw],
                )

    def enthetos(self, a: Stoixeio, b: Stoixeio) -> bool:
        """Νιπτήρας ή νεροχύτης ``a`` χωνεμένος στο έπιπλο ``b`` (κοινός κανόνας με τις ζώνες χρήσης).

        Μετρά ό,τι είναι μέσα στον χώρο: πόσο μπαίνει στον τοίχο το κρίνει ο έλεγχος 1.
        """
        q = self.rooms[a.xwros][0] if a.xwros in self.rooms else a.g
        genika = self.kan["genika"]
        ka, kb = (Kouti(e.g.intersection(q), e.y0, e.y1, typos_eidous(e.n, e.typos_ifc, genika)) for e in (a, b))
        return enthetos(ka, kb, genika, self.k)

    def kopi_pagkou(self, pagkos: Stoixeio, kouti: Stoixeio, ov: BaseGeometry) -> str:
        """Πάγκος που κόβεται γύρω από κουτί στήλης: οι διαστάσεις της κοπής για τον επιπλοποιό, αλλιώς κενό.

        Μετρά ως κοπή μόνο αν ο πάγκος μένει ένα κομμάτι και κρατά τουλάχιστον το μισό του (ADR-0022).
        """
        kan = self.t("genika", "kopi_pagkou")
        if not (pagkos.n.startswith(tuple(kan["pagkoi"])) and kouti.n.startswith(tuple(kan["koutia"]))):
            return ""
        # λωρίδα πιο στενή από το elaxisti_lorida_cm (πίσω από το κουτί) δεν μένει πάγκος: κόβεται κι αυτή
        r = self.cm(float(kan["elaxisti_lorida_cm"])) / 2
        menei = pagkos.g.difference(kouti.g).buffer(-r, join_style="mitre").buffer(r, join_style="mitre")
        if not isinstance(menei, Polygon) or menei.interiors or menei.area < pagkos.g.area / 2:
            return ""
        akri = self.cm(0.05)
        kommeno = pagkos.g.difference(menei).buffer(-akri, join_style="mitre").buffer(akri, join_style="mitre")
        k = list((kommeno if not kommeno.is_empty else ov).minimum_rotated_rectangle.exterior.coords)
        a, b = sorted((self.ek(math.dist(k[0], k[1])), self.ek(math.dist(k[1], k[2]))), reverse=True)
        return f"{pagkos.n}: κοπή πάγκου {a}×{b} εκ. γύρω από {kouti.n}, για τον επιπλοποιό"

    def kouti_kouti(self) -> None:
        for i, a in enumerate(self.epipla):
            for b in self.epipla[i + 1 :]:
                if a.xwros != b.xwros or a.y1 <= b.y0 or b.y1 <= a.y0:
                    continue
                ov = a.g.intersection(b.g)
                if ov.area > self.tol and (kopi := self.kopi_pagkou(a, b, ov) or self.kopi_pagkou(b, a, ov)):
                    self.evrima(PROSOXI, "2", kopi, [a.n, b.n], [ov])
                elif ov.area > self.tol and not (self.enthetos(a, b) or self.enthetos(b, a)):
                    self.evrima(SYGKROUSI, "2", f"{a.n} × {b.n} ({self.ek2(ov.area)} εκ.²)", [a.n, b.n], [ov])

    def kouti_zwnh(self) -> None:
        eks = self.t("eksaireseis_zwnhs")
        for z in self.zwnes:
            idioktites = self.idioktites(z)
            idiokt = [o.n for o in idioktites]
            for e in self.tou_xwrou(z.xwros):
                if not self.kato(e) or any(self.enthetos(e, o) for o in idioktites):  # προεξέχει από το έπιπλό του
                    continue
                ov = e.g.intersection(z.g)
                if ov.area <= self.tol:
                    continue
                if any(
                    e.n.startswith(x["epiplo"]) and any(o.startswith(tuple(x["idioktitis"])) for o in idiokt)
                    for x in eks
                ):
                    continue
                if e.y1 <= 2:
                    t = f"η ζώνη {z.n} πατά {self.ek2(ov.area)} εκ.² στη χωνευτή {e.n} (επιτρέπεται μόνο χωρίς σκαλί)"
                    self.evrima(PROSOXI, "3", t, [z.n, e.n], [ov])
                else:
                    self.evrima(
                        SYGKROUSI, "3", f"{e.n} μέσα στη ζώνη {z.n} ({self.ek2(ov.area)} εκ.²)", [e.n, z.n], [ov]
                    )

    # ---------------------------------------------------------------- 3b
    def mprosta_sti_lekani(self) -> None:
        """Ελεύθερο βάθος μπροστά στη λεκάνη, σε όλο το πλάτος της, ως τον τοίχο, το κουτί ή το είδος απέναντι.

        Η ζώνη χρήσης κόβεται στον τοίχο, οπότε ένα στενό λουτρό δεν θα φαινόταν στον έλεγχο 3. Είδος που πατά ήδη τη
        ζώνη το γράφει ο 3 και δεν γράφεται δεύτερη φορά.
        """
        zitei = self.cm(self.t("genika", "eleythero_mprosta_se_lekani_cm"))
        orio = self.cm(self.t("genika", "sygkrousi_mprosta_se_lekani_cm"))
        anoxi = self.cm(self.t("genika", "anoxi_epafis_toixou_cm"))
        for e in self.epipla:
            if e.typos_ifc not in ("TOILETPAN", "WCSEAT") or e.xwros not in self.rooms:
                continue
            q, z = self.rooms[e.xwros][0], self.zwnh_epiplou(e)
            c = e.g.centroid
            if e.vlepei:
                pros: Point | None = Point(*(a + v * 1e4 for a, v in zip((c.x, c.y), VLEPEI[e.vlepei], strict=True)))
            elif z is not None:
                pros = z.g.centroid
            else:
                akmi = _mprosta_apo_toixo(e.g, q, anoxi)
                pros = akmi and Point((akmi[0][0] + akmi[1][0]) / 2, (akmi[0][1] + akmi[1][1]) / 2)
            if pros is None:
                self.evrima(DEN_ELEGXTHIKE, "3b", f"{e.n}: άγνωστο προς τα πού κοιτά", [e.n], [e.g])
                continue
            a, b, n = _metopo(e.g, pros)
            loris = Polygon([a, b, *((p[0] + n[0] * zitei, p[1] + n[1] * zitei) for p in (b, a))])
            empodia = [("ο τοίχος", loris.difference(q), False)] + [
                (o.n, o.g.intersection(loris), z is not None and o.g.intersection(z.g).area > self.tol)
                for o in self.tou_xwrou(e.xwros)
                if o is not e and self.kato(o)
            ]
            vathi = [
                (min((x - a[0]) * n[0] + (y - a[1]) * n[1] for x, y in k.exterior.coords), onoma, g, grammeno)
                for onoma, g, grammeno in empodia
                if g.area > self.tol
                for k in _kommatia(g)
            ]
            if not vathi:
                continue
            vathos, onoma, g, grammeno = min(vathi, key=lambda v: v[0])
            if grammeno or vathos >= zitei - self.cm(0.05):
                continue
            t = f"μπροστά στη {e.n} μένουν {self.ek(max(vathos, 0.0))} εκ. ως {onoma} (ελάχιστο {self.ek(zitei)})"
            refs = [e.n] if onoma == "ο τοίχος" else [e.n, onoma]
            self.evrima(SYGKROUSI if vathos < orio else PROSOXI, "3b", t, refs, [g])

    # ---------------------------------------------------------------- 10
    def parathyra(self) -> None:
        """Εστία ή απορροφητήρας μπροστά σε παράθυρο: σύγκρουση. Άλλο έπιπλο ψηλότερο από την ποδιά: προσοχή."""
        zwnh = self.cm(self.t("topothetisi", "zwnh_parathyrou_cm"))
        podia = float(self.t("topothetisi", "ypsos_podias_parathyrou_cm"))
        estia = tuple(str(x) for x in self.t("genika", "onomata_estias"))
        for a in self.anoigmata:
            if not a.typos.startswith("ΠΑΡΑΘ"):
                continue
            mprosta = a.line.buffer(zwnh, cap_style="flat")
            for e in self.epipla:
                q = self.rooms.get(e.xwros, (e.g, ""))[0]
                ov = e.g.intersection(mprosta).intersection(q)
                if ov.area <= self.tol:
                    continue
                if any(o in e.n for o in estia):
                    self.evrima(SYGKROUSI, "10", f"{e.n} μπροστά στο παράθυρο {a.n}", [e.n, a.n], [ov])
                elif e.y1 > podia and e.typos_ifc not in EIDH_YGIEINHS:
                    t = f"{e.n} (ύψος {round(e.y1)} εκ.) μπροστά στο παράθυρο {a.n}"
                    self.evrima(PROSOXI, "10", t, [e.n, a.n], [ov])

    # ---------------------------------------------------------------- 4, 5
    def portes_elegxos(self) -> None:
        lim = self.cm(self.t("genika", "apostasi_apo_plaisio_portas_cm"))
        lim_syr = self.cm(self.t("genika", "apostasi_apo_syromenh_mpalkonoporta_cm"))
        kinita = tuple(str(x) for x in self.t("genika", "kinita_epipla"))
        for xwros, (q, _) in self.rooms.items():
            for a in self.portes_xwrou(q):
                sec = self.fyllo(a, q)
                # η διάβαση κάθε πόρτας και από τις δύο πλευρές της, όπως την αφήνει η επίπλωση (και εκεί που δεν
                # σαρώνει το φύλλο)· η συρόμενη μπαλκονόπορτα έχει τον 5
                diavasi: BaseGeometry = Polygon()
                syromeni = "ΣΥΡΟΜ" in a.typos
                if not (syromeni and "ΜΠΑΛΚΟΝΟ" in a.n.upper()):
                    vathos = self.cm(self.t("genika", "elaxisto_platos_diadromhs_cm"))
                    diavasi = an.diavasi_syromenis(a.line, q, vathos)
                for e in self.tou_xwrou(xwros):
                    if 0 < e.y1 <= a.kato:
                        continue  # έπιπλο χαμηλότερο από το πορτάκι: δεν του κλείνει ούτε το άνοιγμα ούτε το φύλλο
                    ov = e.g.intersection(diavasi)
                    kinito = not syromeni and e.n.startswith(kinita)  # καρέκλα: τραβιέται, δεν κλείνει την πόρτα
                    sto_fyllo = not syromeni and e.g.intersection(sec).area > self.tol  # το γράφει το φύλλο
                    if self.kato(e) and ov.area > self.tol and not kinito and not sto_fyllo:
                        pou = "μέσα στη διάβαση της συρόμενης" if syromeni else "μπροστά στο άνοιγμα της πόρτας"
                        t = f"{e.n} {pou} {a.n} ({self.ek2(ov.area)} εκ.²)"
                        self.evrima(SYGKROUSI, "4", t, [a.n, e.n], [ov])
                    ov = e.g.intersection(sec)
                    if self.kato(e) and ov.area > self.tol:
                        t = f"το φύλλο {a.n} χτυπά στο {e.n} ({self.ek2(ov.area)} εκ.²)"
                        self.evrima(SYGKROUSI, "4", t, [a.n, e.n], [ov])
                    syr = "ΣΥΡΟΜ" in a.typos and "ΜΠΑΛΚΟΝΟ" in a.n.upper()
                    orio = lim_syr if syr else lim
                    dd = e.g.distance(a.line)
                    if dd < orio - self.cm(0.01):
                        t = f"{e.n} απέχει {self.ek(dd)} εκ. από το άνοιγμα {a.n} (ελάχιστο {self.ek(orio)})"
                        self.evrima(PROSOXI, "5", t, [e.n, a.n], [e.g, a.line])
                for z in self.zwnes:
                    ov = z.g.intersection(sec)
                    # συρόμενη: το sec είναι το φύλλο πάνω στον τοίχο, δεν σαρώνει τον χώρο
                    if z.xwros == xwros and ov.area > self.tol_toxo and not (a.sec is not None and "ΣΥΡΟΜ" in a.typos):
                        t = (
                            f"η ζώνη {z.n} μπαίνει στο τόξο {a.n} ({self.ek2(ov.area)} εκ.²):"
                            " όταν ανοίγει η πόρτα, ο χώρος δεν είναι ελεύθερος"
                        )
                        self.evrima(PROSOXI, "4", t, [z.n, a.n], [ov])

    # ---------------------------------------------------------------- 5b, 5c
    def zwnh_epiplou(self, e: Stoixeio) -> Stoixeio | None:
        """Η ζώνη με τη μεγαλύτερη επαφή: η διπλανή ακουμπά κι αυτή, στη γωνία, και η σειρά δεν λέει κάτι."""
        dikes = [z for z in self.zwnes if z.xwros == e.xwros and e in self.idioktites(z)]
        gyro = e.g.buffer(self.cm(1.0))
        return max(dikes, key=lambda z: z.g.intersection(gyro).area, default=None)

    def ragues(self) -> None:
        """Ράγα στη μπροστινή ακμή κάθε συρόμενου επίπλου (``genika.epipla_me_ragoua``): ``{n, fr, phi}``.

        Μπροστά = η πλευρά προς τη ζώνη του επίπλου ή, χωρίς ζώνη, η απέναντι από την πλευρά που ακουμπά στον τοίχο
        (σε γωνία η μακριά, #458)· αν δεν ακουμπά πουθενά, προς το κέντρο του χώρου. ``phi``: γωνία της ακμής σε
        μοίρες, [0, 180). Παράγωγο της επίπλωσης, όχι δεδομένο του IFC (#446).
        """
        onomata = [str(x) for x in self.t("genika", "epipla_me_ragoua")]
        anoxi = self.cm(self.t("genika", "anoxi_epafis_toixou_cm"))
        for e in self.epipla:
            if not any(e.n.startswith(o) for o in onomata):
                continue
            z = self.zwnh_epiplou(e)
            xwros = self.rooms.get(e.xwros, (e.g, ""))[0]
            akmi = _mprosta_apo_toixo(e.g, xwros, anoxi) if z is None and xwros is not e.g else None
            if akmi is not None:
                a, b = akmi
            else:
                pros = z.g.centroid if z is not None else xwros.centroid
                if pros.distance(e.g.centroid) < 1e-9:
                    continue
                a, b, _ = _metopo(e.g, pros)
            phi = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0
            fr = [[round(a[0], 1), round(a[1], 1)], [round(b[0], 1), round(b[1], 1)]]
            self.ap.ragues.append({"n": e.n, "fr": fr, "phi": round(phi, 1) % 180.0})

    def fylla_ntoulapas(self) -> None:
        platos = self.cm(self.t("genika", "platos_fyllou_ntoulapas_cm"))
        for e in self.epipla:
            if not (e.n.startswith("ΝΤΟΥΛΑΠΑ") and "ΑΝΟΙΓΟΜΕΝΗ" in e.n):
                continue
            z = self.zwnh_epiplou(e)
            if z is None:
                continue
            a, b, n = _metopo(e.g, z.g.centroid)
            mhkos = math.hypot(b[0] - a[0], b[1] - a[1])
            plithos = max(1, round(mhkos / platos))
            w = mhkos / plithos
            fylla = []
            for j in range(plithos):
                lo = (a[0] + (b[0] - a[0]) * j / plithos, a[1] + (b[1] - a[1]) * j / plithos)
                hi = (a[0] + (b[0] - a[0]) * (j + 1) / plithos, a[1] + (b[1] - a[1]) * (j + 1) / plithos)
                fylla.append(_tomeas(lo, hi, n, w) if j % 2 == 0 and j + 1 < plithos else _tomeas(hi, lo, n, w))
            q = self.rooms.get(e.xwros, (e.g, ""))[0]
            self.ap.fylla_ntoulapas += [{"n": e.n, "p": _simeia(f)} for f in fylla if _simeia(f)]
            for f in fylla:
                for m in self.tou_xwrou(e.xwros):
                    ov = m.g.intersection(f)
                    if m is not e and not m.n.startswith("ΝΤΟΥΛΑΠΑ") and self.kato(m) and ov.area > self.tol:
                        self.evrima(
                            SYGKROUSI,
                            "5b",
                            f"φύλλο της {e.n} χτυπά στο {m.n} ({self.ek2(ov.area)} εκ.²)",
                            [e.n, m.n],
                            [ov],
                        )
                for p in self.portes_xwrou(q):
                    ov = f.intersection(self.fyllo(p, q))
                    if ov.area > self.tol:
                        self.evrima(
                            SYGKROUSI,
                            "5b",
                            f"φύλλο της {e.n} × φύλλο {p.n} ({self.ek2(ov.area)} εκ.²)",
                            [e.n, p.n],
                            [ov],
                        )

    def portes_syskeywn(self) -> None:
        for kat, kt in dict(self.t("typoi")).items():
            stasi = {str(s["n"]): float(s["porta"]) for s in kt.get("stasi", []) if s.get("porta")}
            omada = {str(s["n"]) for s in kt.get("stasi", [])}
            for xwros, (_, katig) in self.rooms.items():
                if katig != kat:
                    continue
                portes: list[tuple[str, BaseGeometry]] = [
                    (n, g) for n, g in self.syskeyes if g.intersects(self.rooms[xwros][0])
                ]
                for e in self.tou_xwrou(xwros):
                    t = _typos(e.n, stasi)
                    z = self.zwnh_epiplou(e) if t is not None else None
                    if t is None or z is None:
                        continue
                    # το μέρος της ζώνης μπροστά στη συσκευή: το κέντρο μιας ζώνης όλου του πάγκου είναι στο πλάι της
                    mprosta = z.g.intersection(e.g.buffer(self.cm(10.0)))
                    a, b, nn = _metopo(e.g, (z.g if mprosta.is_empty else mprosta).centroid)
                    bathos = self.cm(stasi[t])
                    p = Polygon(
                        [
                            a,
                            b,
                            (b[0] + nn[0] * bathos, b[1] + nn[1] * bathos),
                            (a[0] + nn[0] * bathos, a[1] + nn[1] * bathos),
                        ]
                    )
                    portes.append((f"πόρτα {e.n}", p))
                    self.ap.portes_syskeywn.append({"n": f"πόρτα {e.n}", "p": _simeia(p)})
                for pn, pg in portes:
                    for m in self.tou_xwrou(xwros):
                        ov = m.g.intersection(pg)
                        if _typos(m.n, omada) is None and not pn.endswith(m.n) and self.kato(m) and ov.area > self.tol:
                            self.evrima(
                                SYGKROUSI, "5c", f"{pn} χτυπά στο {m.n} ({self.ek2(ov.area)} εκ.²)", [pn, m.n], [ov]
                            )
                    for z in self.zwnes:
                        if z.xwros != xwros or any(_typos(o.n, omada) is not None for o in self.idioktites(z)):
                            continue
                        ov = z.g.intersection(pg)
                        if ov.area > self.tol_toxo:
                            t = f"{pn} ανοιχτή μπαίνει στη ζώνη {z.n} ({self.ek2(ov.area)} εκ.²)"
                            self.evrima(PROSOXI, "5c", t, [pn, z.n], [ov])

    def trigono(self) -> None:
        orio = float(self.t("genika", "trigono_kouzinas_max_cm"))
        onomata = list(self.t("genika", "trigono_kouzinas_stoixeia"))
        for xwros, (_, katig) in self.rooms.items():
            if katig != "ΚΟΥΖΙΝΑ":
                continue
            vrethikan = [next((e for e in self.tou_xwrou(xwros) if o in e.n), None) for o in onomata]
            if not any(vrethikan):
                continue
            if not all(vrethikan):
                leipoun = ", ".join(o for o, e in zip(onomata, vrethikan, strict=True) if e is None)
                self.ap.res.append([INFO, f"{xwros}: τρίγωνο κουζίνας χωρίς {leipoun}"])
                continue
            c = [e.g.centroid for e in vrethikan if e is not None]
            pl = [self.ek(c[i].distance(c[(i + 1) % 3])) for i in range(3)]
            t = f"{xwros}: τρίγωνο κουζίνας {' / '.join(map(str, pl))} = {sum(pl)} εκ. (NKBA ≤ {orio:.0f})"
            if sum(pl) > orio:
                self.evrima(
                    PROSOXI,
                    "τρίγωνο",
                    t,
                    [e.n for e in vrethikan if e is not None],
                    [e.g for e in vrethikan if e is not None],
                )
            else:
                self.ap.res.append([INFO, t])

    # ---------------------------------------------------------------- 6b, 6c
    def _pleura(self, a: Anoigma, apostasi: float) -> list[Point]:
        (x0, y0), (x1, y1) = a.line.coords[0], a.line.coords[-1]
        m = math.hypot(x1 - x0, y1 - y0) or 1.0
        nx, ny = -(y1 - y0) / m, (x1 - x0) / m
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        return [Point(mx + nx * apostasi, my + ny * apostasi), Point(mx - nx * apostasi, my - ny * apostasi)]

    def _mesa_se(self, p: Point) -> str | None:
        return next((x for x, (q, _) in self.rooms.items() if q.covers(p)), None)

    def gefyres_anoiktes(self) -> list[BaseGeometry]:
        """Τα ανοίγματα χωρίς φύλλο που μετρούν ως πέρασμα· τα υπόλοιπα κενά γράφονται ΠΡΟΣΟΧΗ."""
        out: list[BaseGeometry] = []
        for o in self.anoikta:
            if o.perasma:
                self.ap.res.append([INFO, f"πέρασμα χωρίς φύλλο: «{o.a}» – «{o.b}», {self.ek(o.platos)} εκ."])
                out.append(o.g)
            else:
                t = (
                    f"ανάμεσα σε «{o.a}» και «{o.b}» λείπει τοίχος ή πόρτα ({self.ek(o.platos)} εκ.)"
                    " — δεν μετρά ως πέρασμα"
                )
                self.evrima(PROSOXI, "6b", t, [o.a, o.b], [o.g])
        return out

    def anoikta_elegxos(self) -> None:
        """Έλεγχος 4 για άνοιγμα χωρίς φύλλο: κανένα έπιπλο μέσα του ή στη διάβαση μπροστά και πίσω του."""
        vathos = self.cm(self.t("genika", "elaxisto_platos_diadromhs_cm"))
        for o in self.anoikta:
            if not o.perasma:
                continue
            zwnh = o.diavasi(vathos)
            for e in self.epipla:
                ov = e.g.intersection(zwnh)
                if e.xwros in (o.a, o.b) and self.kato(e) and ov.area > self.tol:
                    t = f"{e.n} μέσα στη διάβαση του ανοίγματος «{o.a}» – «{o.b}» ({self.ek2(ov.area)} εκ.²)"
                    self.evrima(SYGKROUSI, "4", t, [e.n], [ov])

    def diadromes(self) -> None:
        if not self.rooms:
            return
        gef = self.cm(self.t("diadromes", "gefyra_anoigmatos_cm"))
        anoxi = self.cm(self.t("genika", "anoxi_shmeiou_diadromhs_cm"))
        r = self.cm(self.t("genika", "elaxisto_platos_diadromhs_cm")) / 2 - self.cm(0.1)
        exwterikes: list[tuple[Anoigma, str, Point]] = []
        for a in self.portes:
            pleures = [(p, self._mesa_se(p)) for p in self._pleura(a, gef + self.cm(5.0))]
            mesa = [(p, x) for p, x in pleures if x is not None]
            if len(mesa) == 1:
                exwterikes.append((a, str(mesa[0][1]), mesa[0][0]))
        eisodoi = [e for e in exwterikes if e[0].eisodos]
        apo = self.diadromh_apo
        if apo is not None and not (len(eisodoi) == 1 if apo["eidos"] == "εξώπορτα" else apo["eidos"]):
            aitia = apo.get("aitia") or f"{len(eisodoi)} εξώπορτες που ανοίγουν σε δωμάτιο του επιπέδου"
            t = f"{DEN_ELEGXTHIKE}: διαδρομές από την είσοδο — {aitia}"
            self.evrima(DEN_ELEGXTHIKE, "6b", t, [e[0].n for e in eisodoi], [e[0].line for e in eisodoi])
            return
        if apo is not None and apo["eidos"] == "σκάλα":
            s = next(s for s in self.skales if s["rolos"] == apo["rolos"] and s["platyskalo"])
            self._diadromes_apo(
                f"την {apo['rolos']} της σκάλας", Polygon(s["platyskalo"]).centroid, [], exwterikes, gef, anoxi, r
            )
            return
        if not eisodoi:
            eisodoi = [e for e in exwterikes if self.rooms[e[1]][1] == "ΚΥΚΛΟΦΟΡΙΑ"] or exwterikes
        if len(eisodoi) != 1:
            t = (
                f"διαδρομές: η είσοδος δεν προσδιορίστηκε ({len(eisodoi)} υποψήφιες πόρτες προς τα έξω)"
                " — ο έλεγχος 6b δεν έγινε"
            )
            self.evrima(PROSOXI, "6b", t, [e[0].n for e in eisodoi], [e[0].line for e in eisodoi])
            return
        eisodos = eisodoi[0]
        mpalkonoportes = [e for e in exwterikes if e is not eisodos]
        self._diadromes_apo("την είσοδο", eisodos[2], [eisodos[0].n], mpalkonoportes, gef, anoxi, r)

    def _diadromes_apo(
        self,
        apo: str,
        arxi: Point,
        refs: list[str],
        mpalkonoportes: list[tuple[Anoigma, str, Point]],
        gef: float,
        anoxi: float,
        r: float,
    ) -> None:
        """6b και 6c από το σημείο ``arxi`` (εξώπορτα ή πλατύσκαλο σκάλας, ``apo`` = το όνομά του στα κείμενα)."""
        gefyres = [a.line.buffer(gef, cap_style="flat") for a in self.portes] + self.gefyres_anoiktes()
        empodia = unary_union([e.g for e in self.epipla if self.kato(e)])
        # χώροι που ακουμπούν χωρίς τοίχο ή πόρτα εκεί που χρειάζεται: η επαφή τους δεν είναι πέρασμα
        kleista = unary_union([o.g for o in self.anoikta if not o.perasma])
        kelyfos = unary_union([unary_union([q for q, _ in self.rooms.values()]).difference(kleista), *gefyres])
        xwris_epipla = kelyfos.difference(self.keno_skalas) if self.skales else kelyfos
        free = xwris_epipla.difference(empodia)

        stasi: dict[str, tuple[BaseGeometry, list[str]]] = {"είσοδος": (arxi, refs)}
        simeia = dict(self.t("diadromes", "simeia_prosvasis"))
        stoxoi = dict(self.t("diadromes", "stoxoi"))
        for xwros, (q, katig) in self.rooms.items():
            for etik in simeia.get(katig, []):
                kleidi = f"{xwros}: {etik}"
                if etik == "δωμάτιο":
                    eleuthero = q.intersection(free)
                    kom = sorted(_kommatia(eleuthero.buffer(-r)) or _kommatia(eleuthero), key=lambda g: g.area)
                    if kom:
                        stasi[kleidi] = (kom[-1].representative_point(), [xwros])
                elif etik == "μπαλκονόπορτα":
                    for i, (a, _x, p) in enumerate(e for e in mpalkonoportes if e[1] == xwros):
                        stasi[f"{kleidi} {i + 1}" if i else kleidi] = (p, [a.n])
                elif etik in stoxoi:
                    pr = str(stoxoi[etik])
                    z = next((z for z in self.zwnes if z.xwros == xwros and z.n.startswith(pr)), None)
                    e = next((e for e in self.epipla if e.xwros == xwros and e.n.startswith(pr)), None)
                    if z is not None:
                        stasi[kleidi] = (z.g.centroid, [z.n])
                    elif e is not None:
                        stasi[kleidi] = (e.g, [e.n])
        ypoxr = set(self.t("diadromes", "ypoxrewtika"))

        def ftanei(eleuthero: BaseGeometry) -> tuple[list[str], list[Polygon]]:
            pyrines = _kommatia(eleuthero.buffer(-r, join_style="mitre"))
            ent = [c for c in pyrines if c.distance(arxi) <= anoxi]
            xamena = [k for k, (p, _) in stasi.items() if not any(c.distance(p) <= anoxi for c in ent)]
            return xamena, ent

        xamena, ent = ftanei(free)
        # ό,τι δεν φτάνεται ούτε χωρίς έπιπλα: η αιτία είναι το κέλυφος (λείπει πόρτα / άνοιγμα), όχι η επίπλωση
        xoris_epipla = set(ftanei(xwris_epipla)[0]) if xamena else set()
        xoris_skala = set(ftanei(kelyfos)[0]) if xoris_epipla and self.skales else xoris_epipla

        def xwroun(eleuthero: BaseGeometry, poia: Iterable[str]) -> dict[str, float]:
            """Το μεγαλύτερο πλάτος που φτάνει σε κάθε σημείο, ανά ``vima_platous_cm``· 0 κάτω από το ελάχιστο."""
            out = dict.fromkeys(poia, 0.0)
            vima, w = self.cm(self.t("diadromes", "vima_platous_cm")), 2 * r
            while not all(out.values()) and (w := w - vima) >= self.cm(self.t("diadromes", "elaxisto_xwroun_cm")):
                ent = [c for c in _kommatia(eleuthero.buffer(-w / 2, join_style="mitre")) if c.distance(arxi) <= anoxi]
                for k in [k for k, v in out.items() if not v]:
                    if any(c.distance(stasi[k][0]) <= anoxi for c in ent):
                        out[k] = w
            return out

        xwra = xwroun(free, xamena) if xamena else {}
        steno = {k for k, v in (xwroun(kelyfos, xoris_skala) if xoris_skala else {}).items() if v}
        for kl in xamena:
            etik = kl.split(": ", 1)[-1].rstrip(" 0123456789")
            k = SYGKROUSI if etik in ypoxr else PROSOXI
            aitia = self.t(
                "diadromes",
                "aitia_steno"
                if kl in steno
                else "aitia_kelyfos"
                if kl in xoris_skala
                else "aitia_skala"
                if kl in xoris_epipla
                else "aitia_epipla",
            )
            t = f"διαδρομή ≥ {self.ek(2 * r) + 1} εκ. από {apo} ως «{kl}» δεν υπάρχει ({aitia})"
            if xwra[kl]:
                t += f", χωρούν περίπου {self.ek(xwra[kl])} εκ."
            self.evrima(k, "6b", t, stasi[kl][1], [stasi[kl][0].buffer(anoxi)])
        if not xamena:
            self.ap.res.append(
                [OK, f"διαδρομές ≥ {self.ek(2 * r) + 1} εκ. από {apo}: {len(stasi) - 1} σημεία, όλα ελεύθερα"]
            )
        for c in ent:
            for g in _kommatia(c.buffer(r, join_style="mitre").intersection(free)):
                self.ap.diadromh.append([[round(x, 1), round(y, 1)] for x, y in list(g.exterior.coords)[:-1]])

        for pr in self.t("diadromes", "zwnes_kathismenou"):
            zz = [z for z in self.zwnes if z.n.startswith(str(pr))]
            if not zz:
                continue
            l2 = [k for k in ftanei(free.difference(unary_union([z.g for z in zz])))[0] if k not in xamena]
            if l2:
                t = f"όταν κάθεται κάποιος στη {pr}, κλείνει η διαδρομή ως: {', '.join(l2)}"
                self.evrima(PROSOXI, "6c", t, [z.n for z in zz], [z.g for z in zz])
            else:
                self.ap.res.append([OK, f"με καθισμένο στη {pr}, οι διαδρομές μένουν ανοιχτές"])

    # ---------------------------------------------------------------- 7
    def plath(self) -> None:
        orio = dict(self.t("elaxista_plath"))
        for xwros, (q, katig) in self.rooms.items():
            if katig not in orio:
                continue
            lim = float(kn.timi(orio, katig))
            o = list(q.minimum_rotated_rectangle.exterior.coords)
            platos = self.ek(min(math.dist(o[0], o[1]), math.dist(o[1], o[2])))
            if platos < lim:
                self.evrima(PROSOXI, "7", f"{xwros}: πλάτος {platos} εκ. < {lim:.0f} ({katig})", [xwros], [q])
            else:
                self.ap.res.append([OK, f"{xwros}: πλάτος {platos} ≥ {lim:.0f} εκ."])

    # ---------------------------------------------------------------- 9
    def skala(self) -> None:
        """Κανένα έπιπλο και καμία ζώνη πάνω στο κενό / ίχνος της σκάλας, κανένα έπιπλο στο πλατύσκαλο (ADR-0010)."""
        prin = len(self.ap.evrimata)
        for s in self.skales:
            onoma = f"{s['rolos']} σκάλας {s['onoma']}".strip()
            plat = _poly(s["platyskalo"])
            perigramma = [g for p in s["perigramma"] if (g := _poly(p)) is not None]
            if s.get("keno_anapodeikto"):
                t = f"{DEN_ELEGXTHIKE}: κενό πλάκας ({onoma}) — {s['keno_anapodeikto']}"
                self.evrima(DEN_ELEGXTHIKE, "9", t, [], perigramma)
            for g in perigramma:
                for e in [*self.epipla, *self.zwnes]:
                    ov = e.g.intersection(g)
                    if e in self.epipla and s["rolos"] == "αφετηρία":
                        ov = ov.difference(self.kato_apo_skala(e))
                    if ov.area > self.tol:
                        t = f"{e.n} πάνω στη σκάλα ({onoma}, {self.ek2(ov.area)} εκ.²)"
                        self.evrima(SYGKROUSI, "9", t, [e.n], [ov])
            if plat is None:
                t = f"{DEN_ELEGXTHIKE}: πλατύσκαλο ({onoma}) — η σκάλα δεν ακουμπά σε αρκετό δάπεδο δωματίου"
                self.evrima(DEN_ELEGXTHIKE, "9", t, [], perigramma)
                continue
            if "vathos_elefthero_cm" in s:
                t = (
                    f"πλατύσκαλο ({onoma}): χωρά μέσο βάθος {s['vathos_elefthero_cm']:g} εκ. αντί για"
                    f" {s['vathos_platyskalou_cm']:g} (τοίχος, κενό ή όριο δωματίου)"
                )
                self.evrima(PROSOXI, "9", t, [], [plat])
            for e in self.epipla:
                ov = e.g.intersection(plat)
                if self.kato(e) and ov.area > self.tol:
                    t = f"{e.n} στο πλατύσκαλο ({onoma}, {self.ek2(ov.area)} εκ.²)"
                    self.evrima(SYGKROUSI, "9", t, [e.n], [ov])
        if self.skales and len(self.ap.evrimata) == prin:
            t = "εσωτερική σκάλα: κανένα έπιπλο πάνω της ή στο πλατύσκαλό της"
            if any(s["rolos"] == "άφιξη" and s["pigi_perigrammatos"] == "ίχνος σκαλιών" for s in self.skales):
                t += " (μόνο ως προς το ίχνος των σκαλιών: η πλάκα δεν έχει IfcOpeningElement εκεί)"
            self.ap.res.append([OK, t])

    def ola(self) -> Apotelesma:
        self.mesa()
        self.kouti_kouti()
        self.kouti_zwnh()
        self.mprosta_sti_lekani()
        self.parathyra()
        self.portes_elegxos()
        self.anoikta_elegxos()
        self.fylla_ntoulapas()
        self.ragues()
        self.portes_syskeywn()
        self.trigono()
        self.diadromes()
        self.plath()
        self.skala()
        return self.ap


def elegxe(d: Mapping[str, Any], kan: Mapping[str, Any] | None = None, ana_metro: float = 100.0) -> Apotelesma:
    """Όλοι οι κοινοί έλεγχοι στη σελίδα ``d``."""
    return Elegktis(d, kan if kan is not None else kn.diavase(), ana_metro).ola()


def efarmose(d: dict[str, Any], kan: Mapping[str, Any] | None = None, ana_metro: float = 100.0) -> Apotelesma:
    """Γράφει στη σελίδα ``evrimata``, ``diadromh``, ``ragues``, γραμμές στο ``res`` και τα πλήθη του ``summary``."""
    ap = elegxe(d, kan, ana_metro)
    d["evrimata"] = [e.se_dict() for e in ap.evrimata]
    d["diadromh"] = ap.diadromh
    # τα φύλλα / οι πόρτες που υπολογίστηκαν ζωγραφίζονται στη σελίδα (``o.p``)· όσα υπήρχαν ήδη μένουν
    for k, nea in (
        ("fylla_ntoulapas", ap.fylla_ntoulapas),
        ("portes_syskeywn", ap.portes_syskeywn),
        ("ragues", ap.ragues),
    ):
        yparxoun = d.setdefault(k, [])
        yparxoun += [x for x in nea if x not in yparxoun]
    d.setdefault("res", []).extend(ap.res)
    if "summary" in d:
        s = d["summary"]
        s["SYGKROUSEIS"] = int(s.get("SYGKROUSEIS", 0)) + sum(1 for e in ap.evrimata if e.k == SYGKROUSI)
        s["PROSOXH"] = int(s.get("PROSOXH", 0)) + sum(1 for e in ap.evrimata if e.k == PROSOXI)
        if den := sum(1 for e in ap.evrimata if e.k == DEN_ELEGXTHIKE):
            s["DEN_ELEGXTHIKE"] = den
    d.setdefault("paragogi", {})["elegxoi"] = {"apo": "pagonis_bim.meleti.elegxoi", "evrimata": len(ap.evrimata)}
    return ap


def _guid(kleidi: str, n: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, kleidi if n == 1 else f"{kleidi}#{n}"))


def guids_evrimaton(d: Mapping[str, Any], vima: float, prin: Sequence[bcf.Thema] = ()) -> list[str]:
    """Το ``Topic Guid`` κάθε ευρήματος, με τη σειρά του ``evrimata``: σταθερό όσο ζει το εύρημα.

    Βγαίνει από ακίνητο, έλεγχο, ``refs`` και κελί καννάβου (``evrima_kleidi``, βήμα ``vima`` σε μονάδες σελίδας).
    Η θέση μπαίνει **πάντα**, όχι μόνο στα διπλά: αλλιώς το GUID θα άλλαζε μόλις εμφανιστεί ή λυθεί άλλο εύρημα με
    το ίδιο κλειδί. Πανομοιότυπα και στο κελί παίρνουν ``#n`` και δηλώνονται από το ``idia_kleidia``.
    Με θέματα προηγούμενου αρχείου (``prin``) κάθε εύρημα κρατά το GUID που είχε εκεί (``evrima_kleidi.diatirise``).
    """
    arxi = f"pagonis-bim/meleti/{d.get('arithmos', '')}/evrima/"
    evrimata = d.get("evrimata", [])
    out = [""] * len(evrimata)
    for ((elegxos, refs), keli), theseis in ek.omades_theseis(evrimata, vima).items():
        kleidi = arxi + json.dumps([elegxos, refs, keli], ensure_ascii=False)
        for n, i in enumerate(theseis, 1):
            out[i] = _guid(kleidi, n)
    if not prin:
        return out
    arithmos = str(d.get("arithmos", ""))
    nea = [(g, *_apo_evrima(arithmos, e)) for g, e in zip(out, evrimata, strict=True)]
    return ek.diatirise(nea, {t.guid: _apo_thema(t) or (None, "", None) for t in prin}, vima)


def idia_kleidia(d: Mapping[str, Any], vima: float) -> list[dict[str, Any]]:
    """Ευρήματα που δεν ξεχωρίζουν ούτε με τον κάνναβο: το GUID τους μπορεί να αλλάξει χέρια (ΠΡΟΣΟΧΗ στην αναφορά)."""
    return [
        {"arithmos": str(d.get("arithmos", "")), "elegxos": elegxos, "refs": list(refs), "plithos": len(theseis)}
        for ((elegxos, refs), _), theseis in ek.omades_theseis(d.get("evrimata", []), vima).items()
        if len(theseis) > 1
    ]


def palia_guids_evrimaton(d: Mapping[str, Any]) -> list[str]:
    """Τα GUID όπως έβγαιναν παλιά (με το κείμενο)· **μόνο** για την αντιστοίχιση θεμάτων που υπάρχουν ήδη."""
    fores: dict[str, int] = {}
    out = []
    for e in d.get("evrimata", []):
        kleidi = f"pagonis-bim/meleti/{d.get('arithmos', '')}/{e['elegxos']}/{e['t']}"
        n = fores[kleidi] = fores.get(kleidi, 0) + 1
        out.append(_guid(kleidi, n))
    return out


_Taytotita = tuple[str, str, tuple[str, ...]]  # ακίνητο, έλεγχος, refs
_Evrima = tuple[_Taytotita, str, ek.Simeio]  # ταυτότητα, κείμενο, κέντρο ``bbox``
_PERIGRAFI = re.compile(r"Έλεγχος ([^:]+): (.*) · στοιχεία: (.*) · bbox (\[.*\])", re.DOTALL)


def _taytotita(arithmos: str, elegxos: str, refs: Sequence[str]) -> _Taytotita:
    # όνομα με «, » μέσα του κόβεται ίδια και από τις δύο πλευρές
    return arithmos, elegxos, tuple(sorted(", ".join(refs).split(", ")))


def _apo_thema(th: bcf.Thema) -> _Evrima | None:
    """Το εύρημα από τα κείμενα που γράφει το ``themata_bcf``· ``None`` αν τα άλλαξε άνθρωπος."""
    m = _PERIGRAFI.fullmatch(th.perigrafi.strip())
    if m is None or " · " not in th.titlos:
        return None
    try:
        bbox = [float(v) for v in json.loads(m[4])]
    except (ValueError, TypeError):
        return None
    if len(bbox) not in (0, 4):
        return None
    return _taytotita(th.titlos.split(" · ", 1)[0], m[1], [m[3]]), ek.omalo_keimeno(m[2]), _kentro(bbox)


def _kentro(bbox: Sequence[float] | None) -> ek.Simeio:
    return ek.kentro(bbox) if bbox else None


def _apo_evrima(arithmos: str, e: Mapping[str, Any]) -> _Evrima:
    taytotita = _taytotita(arithmos, str(e["elegxos"]), [str(r) for r in e.get("refs") or []])
    return taytotita, ek.omalo_keimeno(str(e["t"])), _kentro(e.get("bbox"))


def allages_guid(yparxonta: Sequence[bcf.Thema], selides: Sequence[Mapping[str, Any]], vima: float) -> dict[str, Any]:
    """Τα θέματα ενός υπάρχοντος BCF που δεν κρατούν το GUID τους στη νέα παραγωγή (κενό αν το κρατούν όλα).

    ``antistoixia``: παλιό GUID → νέο GUID του ίδιου ευρήματος (μετακίνηση πέρα από ένα βήμα, ή ίδιο κείμενο).
    ``xoris_antistoixia``: θέματα που δεν βγαίνουν πια (λύθηκαν, ή άλλαξαν ταυτότητα).
    """
    nea: dict[str, _Evrima] = {}
    apo_palio: dict[str, str] = {}
    for d in selides:
        guids = guids_evrimaton(d, vima, yparxonta)
        apo_palio.update(zip(palia_guids_evrimaton(d), guids, strict=True))
        for e, g in zip(d.get("evrimata", []), guids, strict=True):
            nea[g] = _apo_evrima(str(d.get("arithmos", "")), e)
    prin = {t.guid: _apo_thema(t) for t in yparxonta}
    ektos = [t for t in yparxonta if t.guid not in nea]
    if not ektos:
        return {}
    zeygi = {t.guid: neo for t in ektos if (neo := apo_palio.get(t.guid)) is not None and neo not in prin}
    piasmena = set(prin) | set(zeygi.values())
    ypopsifia = sorted(
        (keimeno != palio[1], ek.apostasi(palio[2], kentro), t.guid, g)  # ίδιο κείμενο πρώτα
        for t in ektos
        if (palio := prin[t.guid]) is not None and t.guid not in zeygi
        for g, (taytotita, keimeno, kentro) in nea.items()
        if taytotita == palio[0]
    )
    for _, _, palio_guid, neo in ypopsifia:
        if palio_guid not in zeygi and neo not in piasmena:
            zeygi[palio_guid] = neo
            piasmena.add(neo)
    return {
        "antistoixia": [{"palio": t.guid, "neo": zeygi[t.guid]} for t in ektos if t.guid in zeygi],
        "xoris_antistoixia": [
            {"guid": t.guid, "titlos": t.titlos, "katastasi": t.katastasi} for t in ektos if t.guid not in zeygi
        ],
    }


def themata_bcf(
    d: Mapping[str, Any], vima: float, katastasi: str = "Open", prin: Sequence[bcf.Thema] = ()
) -> list[bcf.NeoThema]:
    """Κάθε εύρημα της σελίδας ως νέο θέμα BCF (για ``entoles_koina.bcf.grapse``)· GUID: ``guids_evrimaton``."""
    kodikos = str(d.get("arithmos", ""))
    guids = {
        str(a.get("n") or a.get("code")): str(a.get("global_id")) for a in d.get("anoigmata", []) if a.get("global_id")
    }
    out = []
    for e, guid in zip(d.get("evrimata", []), guids_evrimaton(d, vima, prin), strict=True):
        perigrafi = f"Έλεγχος {e['elegxos']}: {e['t']} · στοιχεία: {', '.join(e['refs'])} · bbox {e['bbox']}"
        out.append(
            bcf.NeoThema(
                guid=guid,
                titlos=f"{kodikos} · {e['t']}"[:255],
                tipos=TYPOS_BCF.get(e["k"], "Issue"),
                katastasi=katastasi,
                perigrafi=perigrafi,
                guids_stoixeion=[guids[r] for r in e["refs"] if r in guids],
            )
        )
    return out


def themata_ana_aitia(d: Mapping[str, Any], katastasi: str = "Open") -> list[bcf.NeoThema]:
    """Ένα θέμα BCF ανά αιτία (κωδικός ελέγχου) με όλα τα στοιχεία των ευρημάτων της στο viewpoint.

    Σταθερό GUID: uuid5 από σελίδα + έλεγχο, ώστε νέα εκτέλεση να ενημερώνει το ίδιο θέμα. Τύπος: ``Clash`` αν
    έστω ένα εύρημα της αιτίας είναι σύγκρουση, αλλιώς ``Issue``.
    """
    kodikos = str(d.get("arithmos", ""))
    guids = {
        str(a.get("n") or a.get("code")): str(a.get("global_id")) for a in d.get("anoigmata", []) if a.get("global_id")
    }
    ana: dict[str, list[dict[str, Any]]] = {}
    for e in d.get("evrimata", []):
        ana.setdefault(str(e["elegxos"]), []).append(e)
    out = []
    for elegxos, evrimata in ana.items():
        stoixeia = list(dict.fromkeys(guids[r] for e in evrimata for r in e["refs"] if r in guids))
        grammes = [f"- {e['t']} · στοιχεία: {', '.join(e['refs'])}" for e in evrimata]
        out.append(
            bcf.NeoThema(
                guid=str(uuid.uuid5(uuid.NAMESPACE_URL, f"pagonis-bim/meleti/{kodikos}/aitia/{elegxos}")),
                titlos=f"{kodikos} · έλεγχος {elegxos}: {len(evrimata)} ευρήματα"[:255],
                tipos="Clash" if any(e["k"] == SYGKROUSI for e in evrimata) else "Issue",
                katastasi=katastasi,
                perigrafi=f"Έλεγχος {elegxos}: {len(evrimata)} ευρήματα\n" + "\n".join(grammes),
                guids_stoixeion=stoixeia,
            )
        )
    return out


def grapse_bcf(themata: Sequence[bcf.NeoThema], exodos: Path, syggrafeas: str = "pagonis_bim.meleti.elegxoi") -> None:
    """Νέο BCF 3.0 μόνο με τα ``themata`` (κενή βάση + ``bcf.grapse``)· δεν γράφει πάνω σε υπάρχον αρχείο."""
    diples = sorted({t.guid for t in themata if sum(1 for u in themata if u.guid == t.guid) > 1})
    if diples:
        raise ValueError(f"διπλό GUID θέματος BCF: {', '.join(diples)}")
    with tempfile.TemporaryDirectory() as tmp:
        vasi = Path(tmp) / "vasi.bcf"
        with zipfile.ZipFile(vasi, "w") as z:
            z.writestr("bcf.version", '<?xml version="1.0" encoding="utf-8"?><Version VersionId="3.0" />')
        bcf.grapse(vasi, exodos, {}, "Open", syggrafeas, nea=list(themata))
