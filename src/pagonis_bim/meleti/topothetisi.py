"""ΜΕΛ-ΟΛΑ φάση 2β (pagonis-elegxoi#454): αυτόματη τοποθέτηση επίπλων ανά τύπο δωματίου.

Διαβάζει τα δωμάτια και τα ανοίγματα της σελίδας (``meleti_akinitou``) και τους κανόνες του
``kanones_domation.json``· γράφει ``epipla`` και ``zwnes`` στο σχήμα του χειροποίητου A-DI-2.03 και, για ό,τι
δεν χωρά, μια γραμμή ``ΠΡΟΣΟΧΗ`` (καμία απόκρυψη). Κάθε έπιπλο σημειώνεται «αυτόματη πρόταση — προς έλεγχο».

Οι έλεγχοι κατά την τοποθέτηση είναι οι ίδιοι με του ``epipla_sxhmatika.py``: μέσα στον χώρο, κουτί × κουτί,
κουτί × ζώνη, ζώνη × κουτί, και καμία θέση στο τόξο / τη ζώνη μιας πόρτας ή (για ψηλά έπιπλα) μπροστά σε παράθυρο.
Μονάδες: συντεταγμένες της σελίδας· οι διαστάσεις των κανόνων (εκ.) κλιμακώνονται με ``ana_metro / 100``.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import LineString, Point, Polygon

from . import kanones as kn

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
        mhkos = sum(self.cm(e["platos"]) for e in pagkos)
        vathos = max((self.cm(e["vathos"]) for e in pagkos), default=0.0)
        zwnes_d = [max(self.cm(e.get("zwnh", 0)) for e in pagkos), self.cm(kt["elaxisto_zwnh_pagkou"]["timi"])]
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
                self._pano(x, t, s, stasi, pagkos)
                topothetithike = True
                break
            if topothetithike:
                break
        if pagkos and not topothetithike:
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

    def _pano(
        self, x: Xoros, t: Toixos, s: float, stasi: list[Mapping[str, Any]], pagkos: list[Mapping[str, Any]]
    ) -> None:
        """Πάνω ντουλάπια πάνω από τον πάγκο (εκτός από τα ψηλά, π.χ. ψυγείο) και απορροφητήρας στις εστίες."""
        theseis: dict[str, tuple[float, float]] = {}
        s1 = s
        for e in pagkos:
            theseis[str(e["n"])] = (s1, s1 + self.cm(e["platos"]))
            s1 += self.cm(e["platos"])
        for e in stasi:
            if "anw_apo" not in e:
                continue
            y = [float(v) for v in e["y"]]
            if e["anw_apo"] == "pagkos":
                ksexwrista = {str(a["anw_apo"]) for a in stasi if a.get("anw_apo") not in (None, "pagkos")}
                kommatia: list[tuple[float, float]] = []
                for p in pagkos:
                    if float(p["y"][1]) > y[0] or str(p["n"]) in ksexwrista:
                        continue
                    a, b = theseis[str(p["n"])]
                    if kommatia and abs(kommatia[-1][1] - a) < 1e-6:
                        kommatia[-1] = (kommatia[-1][0], b)
                    else:
                        kommatia.append((a, b))
                for i, (a, b) in enumerate(kommatia):
                    onoma = str(e["n"]) + (f"_{i + 1}" if len(kommatia) > 1 else "")
                    self._anw(x, onoma, _orth(t, a, b, 0, self.cm(e["vathos"])), y)
            elif str(e["anw_apo"]) in theseis:
                a, b = theseis[str(e["anw_apo"])]
                m = (a + b) / 2
                w = self.cm(e.get("platos", (b - a) / self.k))
                self._anw(x, str(e["n"]), _orth(t, m - w / 2, m + w / 2, 0, self.cm(e["vathos"])), y)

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

    def ypnodwmatio(self, x: Xoros, kt: Mapping[str, Any]) -> None:
        epipla = list(kt.get("epipla", []))
        ana = {str(e["n"]): e for e in epipla}
        self.me_enallaktika(x, epipla, "ΚΡΕΒΑΤΙ_160", lambda x, e: self.krevati(x, e, ana.get("ΚΟΜΟΔΙΝΟ")))
        self.me_enallaktika(x, epipla, "ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", self.ntoulapa)

    def krevati(self, x: Xoros, e: Mapping[str, Any], komodino: Mapping[str, Any] | None) -> bool:
        """Κεφάλι στον τοίχο· ζώνες στα πλάγια και στα πόδια· κομοδίνα στις άκρες του κεφαλιού."""
        w, d = self.cm(e["platos"]), self.cm(e["vathos"])
        zp, zpod = self.cm(e["zwnes"]["plai"]), self.cm(e["zwnes"]["podia"])
        kd = self.cm(komodino["vathos"]) if komodino else 0.0
        kw = self.cm(komodino["platos"]) if komodino else 0.0
        protimisi = sorted(self._theseis(x, w + 2 * zp), key=lambda ts: abs(ts[1] + (w + 2 * zp) / 2 - ts[0].mhkos / 2))
        for t, s in protimisi:
            sk = s + zp
            k = _orth(t, sk, sk + w, 0, d)
            za = _orth(t, s, sk, kd, d)
            zd = _orth(t, sk + w, sk + w + zp, kd, d)
            zpo = _orth(t, s, sk + w + zp, d, d + zpod)
            kom = [_orth(t, sk - kw, sk, 0, kd), _orth(t, sk + w, sk + w + kw, 0, kd)] if komodino else []
            if not self._xwraei(x, [k, *kom], [za, zd, zpo], False):
                continue
            self._epiplo(x, str(e["n"]), k, [float(v) for v in e["y"]])
            x.krevatia.append(k)
            for i, g in enumerate(kom):
                assert komodino is not None
                self._epiplo(x, f"{komodino['n']}_{i + 1}", g, [float(v) for v in komodino["y"]])
            self._zwnh(x, f"ΖΩΝΗ_ΚΡΕΒΑΤΙΟΥ_Α {e['zwnes']['plai']}", za)
            self._zwnh(x, f"ΖΩΝΗ_ΚΡΕΒΑΤΙΟΥ_Δ {e['zwnes']['plai']}", zd)
            self._zwnh(x, f"ΖΩΝΗ_ΠΟΔΙΩΝ {e['zwnes']['podia']}", zpo)
            return True
        return False

    def ntoulapa(self, x: Xoros, e: Mapping[str, Any]) -> bool:
        """Ντουλάπα στον τοίχο, όσο πιο μακριά χωρά (ως το μέγιστο), ως το ταβάνι.

        Προτιμά θέσεις που κρατούν την κρίσιμη απόσταση ``krisimes_apostaseis.krevati_ntoulapa`` από το
        κρεβάτι· μόνο αν δεν υπάρχει καμία, κρατά την καλύτερη θέση και το εύρημα το γράφει το ``meleti.metopa``.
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
        if kalyterh is None:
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
) -> Apotelesma:
    """Τα έπιπλα / οι ζώνες όλων των δωματίων της σελίδας ``d`` (από ``meleti_akinitou``).

    ``paralipsi``: ids δωματίων που δεν παίρνουν αυτόματη πρόταση (#448: έχουν ήδη έπιπλα από το IFC).
    """
    tp = Topothetis(kan if kan is not None else kn.diavase(), ana_metro)
    ektos = set(paralipsi)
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
) -> Apotelesma:
    """Γράφει το αποτέλεσμα στη σελίδα: ``epipla``, ``zwnes``, γραμμές στο ``res`` και τη μέτρηση ΠΡΟΣΟΧΗ."""
    ap = topothetise(d, kan, ana_metro, paralipsi)
    d["epipla"] = ap.epipla
    d["zwnes"] = ap.zwnes
    d.setdefault("res", []).extend(ap.res)
    prosoxh = sum(1 for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ")
    if "summary" in d:
        d["summary"]["PROSOXH"] = int(d["summary"].get("PROSOXH", 0)) + prosoxh
    if ap.epipla:
        d.setdefault("paragogi", {})["epiplosi"] = {
            "apo": "pagonis_bim.meleti.topothetisi",
            "endeixi": ap.epipla[0]["protasi"],
        }
    return ap
