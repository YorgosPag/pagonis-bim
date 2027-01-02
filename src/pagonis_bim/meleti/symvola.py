"""ΜΕΛ-ΟΛΑ φάση 2γ (pagonis-elegxoi#454): σύμβολα Η/Μ, υδραυλικών και κλιματισμού από κανόνες.

Τρέχει **μετά** την αυτόματη επίπλωση (``topothetisi``): διαβάζει τα δωμάτια, τα ανοίγματα και τα έπιπλα της
σελίδας και γράφει ``symvola`` στο σχήμα του χειροποίητου A-DI-2.03 (``t`` = sock, switch, light, strip, data,
box, szone, round, fan, ac, acext, water, drain, slope). Κάθε σύμβολο έχει επιπλέον:

- ``y``: ύψος (εκ. από το τελικό δάπεδο, ή ``[από, έως]``)· γράφεται **ρητά** (απογραφή §2), δεν το μαντεύει η σελίδα·
- ``xwros``: το δωμάτιο· ``apo``: το έπιπλο / το άνοιγμα που το έφερε· ``protasi``: «αυτόματη πρόταση — προς έλεγχο».

Κανόνες: το μπλοκ ``hm`` του ``kanones_domation.json`` (ύψη ``hm.ypsh``, θέσεις ``hm.kanones_thesis``, σύμβολα ανά
έπιπλο ``hm.symvola_ana_epiplo``). Ό,τι δεν βρίσκει θέση γίνεται γραμμή ``ΠΡΟΣΟΧΗ`` (καμία απόκρυψη).
Οι διαστάσεις κάτοψης (εκ.) κλιμακώνονται με ``ana_metro / 100``· τα ύψη ``y`` μένουν σε εκ.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from . import exoterikh_monada as ex
from . import kanones as kn
from .dilomenes import VLEPEI
from .topothetisi import _ypsos
from .xwroi import Xwroi, polygono

Simeio = tuple[float, float]
Thesi = tuple[Simeio, Simeio, str, LineString]


@dataclass
class Symvola:
    """Τα σύμβολα της σελίδας και οι γραμμές ``res`` που τα συνοδεύουν."""

    symvola: list[dict[str, Any]] = field(default_factory=list)
    res: list[list[str]] = field(default_factory=list)


@dataclass
class Plati:
    """Η πλάτη ενός επίπλου: σημείο στον τοίχο, μοναδιαίο κατά μήκος, μοναδιαίο προς τα μέσα, βάθος."""

    s: Simeio
    u: Simeio
    n: Simeio
    vathos: float


def _kl(r: Mapping[str, Any]) -> str:
    """Ο κωδικός του χώρου (``Xwroi``)· χωρίς αυτόν, το όνομα."""
    return str(r.get("_kleidi") or r["name"])


def _r(v: float) -> float:
    return round(v, 1)


def _gyro_apo_anoigma(line: Sequence[float], mhkos: float, katheta: float) -> Polygon:
    """Ορθογώνιο γύρω από τη γραμμή ανοίγματος: ``mhkos`` πιο πέρα στις άκρες της, ``katheta`` από κάθε πλευρά."""
    (ax, ay), (bx, by) = line[:2], line[2:]
    m = math.dist((ax, ay), (bx, by)) or 1.0
    ux, uy = (bx - ax) / m * mhkos, (by - ay) / m * mhkos
    return LineString([(ax - ux, ay - uy), (bx + ux, by + uy)]).buffer(katheta, cap_style="flat")


def piso_apo_fyllo(a: Mapping[str, Any], anoigmata: Iterable[Mapping[str, Any]], vathos: float) -> list[Polygon]:
    """Ο τοίχος που κρύβουν ανοιχτά τα υπόλοιπα φύλλα της πόρτας ``a``: από τον μεντεσέ προς τα έξω, όσο το φύλλο.

    Δίφυλλη πόρτα γράφεται ως πρώτο φύλλο με ``line`` και δεύτερο χωρίς, με το ίδιο ``global_id``.
    """
    ap = []
    for b in anoigmata:
        if b is a or b.get("line") or not b.get("global_id") or b.get("global_id") != a.get("global_id"):
            continue
        h, c, o = (b.get(k) for k in ("h", "c", "o"))
        if not (h and c and o) or not math.dist(h, c) or not math.dist(h, o):
            continue
        ux, uy = h[0] - c[0], h[1] - c[1]
        nx, ny = ((o[i] - h[i]) / math.dist(h, o) * vathos for i in (0, 1))
        ap.append(
            Polygon(
                [
                    (h[0] - nx / 5 + ux * s + nx * d, h[1] - ny / 5 + uy * s + ny * d)
                    for s, d in ((0, 0), (1, 0), (1, 1), (0, 1))
                ]
            )
        )
    return ap


def _gwnia(n: Simeio) -> float:
    return round(math.degrees(math.atan2(n[1], n[0])) % 360.0, 1)


def akmi_ston_toixo(q: Polygon, g: Polygon, vlepei: str = "") -> tuple[Simeio, Simeio]:
    """Η πλάτη του επίπλου ``g`` στο δωμάτιο ``q``: η πλευρά απέναντι από τη δηλωμένη ``vlepei`` (ADR-0021).

    Χωρίς δήλωση, η πλευρά με το μέσο πιο κοντά στο περίγραμμα. Με την απόσταση όλης της ακμής, έπιπλο λίγα
    χιλιοστά μέσα στον τοίχο έβγαζε πλάτη μια πλαϊνή, που τον τέμνει.
    """
    c = [(float(p[0]), float(p[1])) for p in list(g.exterior.coords)[:-1]]
    akmes = [(c[i], c[(i + 1) % len(c)]) for i in range(len(c))]
    vx, vy = VLEPEI.get(vlepei, (0.0, 0.0))

    def kleidi(ab: tuple[Simeio, Simeio]) -> tuple[float, float]:
        m = ((ab[0][0] + ab[1][0]) / 2, (ab[0][1] + ab[1][1]) / 2)
        return (round(m[0] * vx + m[1] * vy, 3), round(q.exterior.distance(Point(m)), 6))

    return min(akmes, key=kleidi)


class Ilektrologos:
    """Βάζει τα σύμβολα όλων των δωματίων ενός ακινήτου."""

    def __init__(self, kan: Mapping[str, Any], ana_metro: float = 100.0) -> None:
        self.kan = kan
        self.k = ana_metro / 100.0
        self.endeixi = str(self.t("genika", "endeixi"))
        self.tol = float(self.t("genika", "anoxi_epikalypsis_cm2")) * self.k * self.k
        self.ap = Symvola()
        self.psila: list[Polygon] = []  # έπιπλα που κρύβουν το ύψος των διακοπτών
        self.apo_montelo: set[str] = set()  # ετικέτες κουτιών με θέση στα μοντέλα Η/Μ: δεν προτείνονται ξανά

    def t(self, *kleidia: str) -> Any:
        return kn.timi(dict(self.kan), *kleidia)

    def th(self, kleidi: str) -> Any:
        return self.t("hm", "kanones_thesis", kleidi)

    def cm(self, v: float) -> float:
        return float(v) * self.k

    def ypsos(self, kleidi: str) -> Any:
        return self.t("hm", "ypsh", kleidi)

    # ---------------------------------------------------------------- έξοδος
    def _vale(self, xwros: str, apo: str, s: dict[str, Any], y: Any) -> dict[str, Any]:
        s.update({"y": y, "xwros": xwros, "apo": apo, "protasi": self.endeixi})
        self.ap.symvola.append(s)
        return s

    def _prosoxh(self, xwros: str, keimeno: str) -> None:
        self.ap.res.append(["ΠΡΟΣΟΧΗ", f"{xwros}: {keimeno} ({self.endeixi})"])

    # ---------------------------------------------------------------- γεωμετρία
    @staticmethod
    def _plati(q: Polygon, g: Polygon, vlepei: str = "") -> Plati:
        """Η πλευρά του επίπλου ``g`` που ακουμπά τον τοίχο του δωματίου ``q`` (``akmi_ston_toixo``)."""
        c = list(g.exterior.coords)[:-1]
        a, b = akmi_ston_toixo(q, g, vlepei)
        mhkos = math.dist(a, b) or 1.0
        u = ((b[0] - a[0]) / mhkos, (b[1] - a[1]) / mhkos)
        kentro = g.centroid
        mesi = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        n = (-u[1], u[0])
        if (kentro.x - mesi[0]) * n[0] + (kentro.y - mesi[1]) * n[1] < 0:
            n = (u[1], -u[0])
        vathos = max((p[0] - mesi[0]) * n[0] + (p[1] - mesi[1]) * n[1] for p in c)
        sp = q.exterior.interpolate(q.exterior.project(Point(mesi)))
        return Plati((sp.x, sp.y), u, n, vathos)

    @staticmethod
    def _sto_perigramma(q: Polygon, p: Simeio) -> Simeio:
        sp = q.exterior.interpolate(q.exterior.project(Point(p)))
        return (sp.x, sp.y)

    @staticmethod
    def _mesa_normal(q: Polygon, p: Simeio) -> Simeio:
        """Μοναδιαίο κάθετο στο περίγραμμα στο ``p``, προς τα μέσα."""
        d = q.exterior.project(Point(p))
        a = q.exterior.interpolate(max(d - 1.0, 0.0))
        b = q.exterior.interpolate(min(d + 1.0, q.exterior.length))
        m = math.hypot(b.x - a.x, b.y - a.y) or 1.0
        n = (-(b.y - a.y) / m, (b.x - a.x) / m)
        if not q.contains(Point(p[0] + n[0] * 0.5, p[1] + n[1] * 0.5)):
            n = (-n[0], -n[1])
        return n

    # ---------------------------------------------------------------- ανά έπιπλο
    def _kanones_epiplou(self, n: str) -> list[Mapping[str, Any]]:
        pinakas: Mapping[str, Any] = self.t("hm", "symvola_ana_epiplo")
        tairiazei = [k for k in pinakas if n.startswith(k)]
        return list(pinakas[max(tairiazei, key=len)]) if tairiazei else []

    def epipla(self, q: Polygon, xwros: str, epipla: list[Mapping[str, Any]]) -> None:
        for e in epipla:
            kanones = self._kanones_epiplou(str(e["n"]))
            if not kanones:
                continue
            g = Polygon(e["p"])
            pl = self._plati(q, g, str(e.get("vlepei") or ""))
            for kr in kanones:
                self._symvolo_epiplou(q, xwros, e, g, pl, kr)

    def _symvolo_epiplou(
        self, q: Polygon, xwros: str, e: Mapping[str, Any], g: Polygon, pl: Plati, kr: Mapping[str, Any]
    ) -> None:
        t, n = str(kr["t"]), str(e["n"])
        sx, sy = pl.s
        ang = _gwnia(pl.n)
        if t in ("sock", "data"):
            self._vale(
                xwros, n, {"t": t, "x": _r(sx), "z": _r(sy), "ang": ang, "lab": kr["lab"]}, self.ypsos(kr["ypsos"])
            )
        elif t == "water":
            self._vale(xwros, n, {"t": "water", "x": _r(sx), "z": _r(sy), "k": kr["k"]}, self._ydravlika(n))
        elif t == "drain":
            self._siphoni(xwros, n, g)
        elif t == "light" and "pano" in kr:
            c = g.centroid
            y = float(e.get("y1", 0)) + float(self.ypsos(str(kr["pano"])))
            self._vale(xwros, n, {"t": "light", "x": _r(c.x), "z": _r(c.y), "tag": kr["tag"]}, y)
        elif t == "light":
            self._vale(xwros, n, {"t": "light", "x": _r(sx), "z": _r(sy), "tag": kr["tag"]}, self.ypsos(kr["ypsos"]))
        elif t == "strip":
            # ταινία κάτω από το μπροστινό μισό του πάνω ντουλαπιού, παράλληλη στον τοίχο
            c = g.centroid
            proj = [(p[0] - sx) * pl.u[0] + (p[1] - sy) * pl.u[1] for p in g.exterior.coords]
            a, b = min(proj), max(proj)
            s0 = (c.x - sx) * pl.u[0] + (c.y - sy) * pl.u[1]
            p0 = (c.x + pl.u[0] * (a - s0), c.y + pl.u[1] * (a - s0))
            p1 = (c.x + pl.u[0] * (b - s0), c.y + pl.u[1] * (b - s0))
            s = {"t": "strip", "x0": _r(p0[0]), "z0": _r(p0[1]), "x1": _r(p1[0]), "z1": _r(p1[1]), "tag": kr["tag"]}
            if abs(p0[0] - p1[0]) < 0.05:
                s["x"] = s["x0"]
            self._vale(xwros, n, s, self.ypsos(kr["ypsos"]))

    def _ydravlika(self, n: str) -> list[float]:
        """[αποχέτευση, τροφοδοσία] (εκ.) ανά είδος (``hm.ydravlika_ypsh``), όπως το H_WATER της σελίδας."""
        pinakas: Mapping[str, Any] = self.t("hm", "ydravlika_ypsh")
        for k in sorted((k for k in pinakas if k != "allo"), key=len, reverse=True):
            if k in n:
                return [float(v) for v in pinakas[k]]
        return [float(v) for v in pinakas["allo"]]

    def _siphoni(self, xwros: str, n: str, g: Polygon) -> None:
        c = g.centroid
        klisi = self.th("klisi_dapedou_ntouzieras_pct")
        self._vale(xwros, n, {"t": "drain", "x": _r(c.x), "z": _r(c.y)}, 0.0)
        cc = list(g.exterior.coords)[:-1]
        for i, a in enumerate(cc):
            b = cc[(i + 1) % len(cc)]
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            # βέλος από τη μέση της ακμής ως τα 2/3 της απόστασης προς το σιφώνι (μόνο σχέδιο)
            telos = (m[0] + (c.x - m[0]) * 2 / 3, m[1] + (c.y - m[1]) * 2 / 3)
            s = {"t": "slope", "x0": _r(m[0]), "z0": _r(m[1]), "x1": _r(telos[0]), "z1": _r(telos[1]), "lab": ""}
            s["klisi_pct"] = klisi
            self._vale(xwros, n, s, 0.0)

    # ---------------------------------------------------------------- πόρτες
    def diakoptes(
        self,
        rooms: Sequence[tuple[Mapping[str, Any], Polygon]],
        anoigmata: list[Mapping[str, Any]],
        kouti: list[Polygon],
    ) -> dict[str, list[Thesi]]:
        """Ένας διακόπτης ανά πόρτα και δωμάτιο, δίπλα στην κάσα (``diakoptis_apo_kasa``), όχι πίσω από ψηλό έπιπλο.

        Ο διακόπτης του λουτρού μπαίνει έξω, στο διπλανό δωμάτιο (``diakoptis_loutrou_ektos``).
        Επιστρέφει, ανά δωμάτιο, τις θέσεις των διακοπτών (για θερμοστάτη / θυροτηλεόραση δίπλα τους).
        """
        apo_kasa = self.cm(self.th("diakoptis_apo_kasa"))
        ektos = bool(self.th("diakoptis_loutrou_ektos"))
        ypsos = float(self.ypsos("diakoptis"))
        kontina = self.cm(30.0)
        theseis: dict[str, list[Thesi]] = {}
        # συρόμενη: ο διακόπτης δεν μπαίνει εκεί που σταματά το ανοιχτό φύλλο
        syromenes = [a for a in anoigmata if "ΣΥΡΟΜ" in str(a.get("typos", "")).upper()]
        kouti = kouti + [g for a in syromenes if (g := polygono(a.get("sec"))) is not None]
        for i, a in enumerate(anoigmata):
            line = a.get("line") or []
            if len(line) != 4 or str(a.get("typos", "")).upper().startswith("ΠΑΡΑΘ"):
                continue
            g = LineString([(line[0], line[1]), (line[2], line[3])])
            agg = self._anoigei_se(g, rooms, kontina)
            onoma_an = str(a.get("code") or a.get("n") or f"άνοιγμα {i + 1}")
            for r, q in agg:
                stoxos = (r, q)
                if ektos and str(r.get("katigoria")) == "ΛΟΥΤΡΟ/WC":
                    alla = [(r2, q2) for r2, q2 in agg if str(r2.get("katigoria")) != "ΛΟΥΤΡΟ/WC"]
                    if alla:
                        stoxos = alla[0]
                rs, qs = stoxos
                thesi = self._thesi_diakopti(qs, g, apo_kasa, kouti + piso_apo_fyllo(a, anoigmata, self.cm(15.0)), a)
                if thesi is None:
                    self._prosoxh(str(r["name"]), f"ο διακόπτης της πόρτας {onoma_an} δεν βρίσκει ελεύθερο τοίχο")
                    continue
                p, n = thesi
                if any(math.dist(p, t[0]) < 1e-6 for t in theseis.get(_kl(rs), [])):
                    p = self.dipla(p, n, qs, g)
                s = {"t": "switch", "x": _r(p[0]), "z": _r(p[1]), "ang": _gwnia(n)}
                if rs is not r:
                    s["gia"] = str(r["name"])
                self._vale(str(rs["name"]), onoma_an, s, ypsos)
                theseis.setdefault(_kl(rs), []).append((p, n, onoma_an, g))
        return theseis

    @staticmethod
    def _anoigei_se(
        g: LineString, rooms: Sequence[tuple[Mapping[str, Any], Polygon]], kontina: float
    ) -> list[tuple[Mapping[str, Any], Polygon]]:
        """Τα δωμάτια όπου βγάζει η πόρτα: όσα βρίσκει η κάθετη στη μέση της, όχι όποιο είναι απλώς κοντά στην κάσα."""
        (ax, ay), (bx, by) = g.coords[0], g.coords[-1]
        m = math.hypot(bx - ax, by - ay) or 1.0
        nx, ny = (ay - by) / m * kontina, (bx - ax) / m * kontina
        cx, cy = (ax + bx) / 2, (ay + by) / 2
        kathetos = LineString([(cx - nx, cy - ny), (cx + nx, cy + ny)])
        return [(r, q) for r, q in rooms if kathetos.intersects(q)]

    def _thesi_diakopti(
        self, q: Polygon, g: LineString, apo_kasa: float, kouti: list[Polygon], a: Mapping[str, Any]
    ) -> tuple[Simeio, Simeio] | None:
        """Δίπλα στην κάσα από την πλευρά της χειρολαβής· αν την κλείνει έπιπλο, λίγο πιο πέρα, μετά η άλλη πλευρά.

        Από την πλευρά των μεντεσέδων, στο δωμάτιο όπου ανοίγει το φύλλο, ο διακόπτης θα έμενε πίσω του: όχι εκεί.
        """
        (ax, ay), (bx, by) = g.coords[0], g.coords[-1]
        m = math.hypot(bx - ax, by - ay) or 1.0
        u = ((bx - ax) / m, (by - ay) / m)
        akres = [((bx, by), 1.0), ((ax, ay), -1.0)]
        h, o = a.get("h"), a.get("o")
        if h and o:
            akres.sort(key=lambda x: -math.dist(x[0], h))  # πρώτα η πλευρά μακριά από τους μεντεσέδες
            if q.contains(Point((h[0] + o[0]) / 2, (h[1] + o[1]) / 2)):
                akres = akres[:1]
        for akro, sgn in akres:
            for vima in (1.0, 1.5, 2.0, 3.0):
                d = sgn * apo_kasa * vima
                p = self._sto_perigramma(q, (akro[0] + u[0] * d, akro[1] + u[1] * d))
                if self._piso_apo(p, kouti) or g.distance(Point(p)) < apo_kasa * 0.5:
                    continue
                return p, self._mesa_normal(q, p)
        return None

    def _piso_apo(self, p: Simeio, kouti: Iterable[Polygon]) -> bool:
        return any(k.buffer(self.cm(1.0)).contains(Point(p)) for k in kouti)

    def _geitones(self, p: Simeio, dikoi: list[Thesi]) -> int:
        """Πόσοι άλλοι διακόπτες είναι ήδη δίπλα στο ``p`` (για να μη μπει ο θερμοστάτης πάνω τους)."""
        d = self.cm(self.th("apostasi_dipla_ston_diakopti_cm")) * 1.5
        return sum(1 for t in dikoi if 1e-6 < math.dist(p, t[0]) <= d)

    def dipla(self, p: Simeio, n: Simeio, q: Polygon, porta: LineString, vima: int = 1) -> Simeio:
        """Σημείο στο περίγραμμα, ``vima`` × ``apostasi_dipla_ston_diakopti_cm`` από το ``p``, μακριά από την πόρτα."""
        d = self.cm(self.th("apostasi_dipla_ston_diakopti_cm")) * vima
        ypopsifia = [self._sto_perigramma(q, (p[0] + sg * n[1] * d, p[1] - sg * n[0] * d)) for sg in (1.0, -1.0)]
        return max(ypopsifia, key=lambda t: (not self._piso_apo(t, self.psila), porta.distance(Point(t))))

    def dipla_elefthera(
        self, xwros: str, ti: str, p: Simeio, n: Simeio, q: Polygon, porta: LineString, vima: int
    ) -> Simeio:
        """Το πρώτο ``dipla`` που δεν μένει πίσω από ψηλό έπιπλο· αν δεν υπάρχει, το πρώτο, με ΠΡΟΣΟΧΗ."""
        for v in range(vima, vima + 6):
            if not self._piso_apo(t := self.dipla(p, n, q, porta, v), self.psila):
                return t
        self._prosoxh(xwros, f"{ti} μένει πίσω από ψηλό έπιπλο")
        return self.dipla(p, n, q, porta, vima)

    # ---------------------------------------------------------------- ανά δωμάτιο
    def fwtistiko(self, r: Mapping[str, Any], q: Polygon, epipla: list[Mapping[str, Any]]) -> None:
        """Φ1 στο κέντρο κάθε χώρου (Φ3 στεγανό στο λουτρό), στο ταβάνι."""
        if not self.th("fwtistiko_kentro_xwrou"):
            return
        c = q.centroid if q.contains(q.centroid) else q.representative_point()
        loutro = str(r.get("katigoria")) == "ΛΟΥΤΡΟ/WC"
        tavani = _ypsos(r, float(self.t("topothetisi", "ypsos_xwris_tavani_cm")))
        self._vale(
            str(r["name"]), "χώρος", {"t": "light", "x": _r(c.x), "z": _r(c.y), "tag": "Φ3" if loutro else "Φ1"}, tavani
        )
        if loutro and self.th("exaerismos_loutrou_xwris_parathyro") and not r.get("_parathyro"):
            ntous = [Polygon(e["p"]) for e in epipla if str(e["n"]).startswith("ΝΤΟΥΖΙΕΡΑ")]
            f = ntous[0].centroid if ntous else q.representative_point()
            if ntous and f.distance(c) < self.cm(20.0):
                f = q.representative_point()
            self._vale(str(r["name"]), "χώρος χωρίς παράθυρο", {"t": "fan", "x": _r(f.x), "z": _r(f.y)}, tavani)

    def texniko(self, rooms: Sequence[tuple[Mapping[str, Any], Polygon]], epipla: list[Mapping[str, Any]]) -> None:
        """ΗΠ / ΚΔ / ΣΕ / ΣΥ στο τεχνικό ντουλάπι (``texniko_ntoulapi``) και ζώνη συντήρησης μπροστά του."""
        onoma = str(self.th("texniko_ntoulapi"))
        periexomeno = [str(v) for v in self.th("texniko_ntoulapi_periexomeno") if v not in self.apo_montelo]
        ntoulapi = next((e for e in epipla if str(e["n"]).startswith(onoma)), None)
        if ntoulapi is None:
            xwros = next((str(r["name"]) for r, _ in rooms if r.get("katigoria") == "ΚΥΚΛΟΦΟΡΙΑ"), "ακίνητο")
            # όσα έχουν θέση στα μοντέλα Η/Μ δεν λείπουν
            leipoun = [t for k, t in (("ΗΠ", "ο πίνακας (ΗΠ)"), ("ΣΥ", "οι συλλέκτες")) if k not in self.apo_montelo]
            if leipoun:
                exei = "δεν έχει" if leipoun == ["ο πίνακας (ΗΠ)"] else "δεν έχουν"
                self._prosoxh(xwros, f"{' και '.join(leipoun)} {exei} θέση: λείπει το {onoma}")
            return
        q = next((q for r, q in rooms if _kl(r) == ntoulapi.get("_kleidi", ntoulapi["xwros"])), None)
        if q is None:
            return
        g = Polygon(ntoulapi["p"])
        pl = self._plati(q, g, str(ntoulapi.get("vlepei") or ""))
        proj = [(p[0] - pl.s[0]) * pl.u[0] + (p[1] - pl.s[1]) * pl.u[1] for p in g.exterior.coords]
        a, b = min(proj), max(proj)
        vima = (b - a) / max(len(periexomeno), 1)
        ypsh = {"ΗΠ": self.ypsos("pinakas_hp"), "ΚΔ": self.ypsos("pinakas_hp")}
        for i, lab in enumerate(periexomeno):
            s0, s1 = a + i * vima, a + (i + 1) * vima
            c = [
                (pl.s[0] + pl.u[0] * s + pl.n[0] * d, pl.s[1] + pl.u[1] * s + pl.n[1] * d)
                for s, d in ((s0, 0.0), (s1, pl.vathos))
            ]
            s = {
                "t": "box",
                "x0": _r(min(c[0][0], c[1][0])),
                "z0": _r(min(c[0][1], c[1][1])),
                "x1": _r(max(c[0][0], c[1][0])),
                "z1": _r(max(c[0][1], c[1][1])),
                "lab": lab,
            }
            self._vale(str(ntoulapi["xwros"]), str(ntoulapi["n"]), s, ypsh.get(lab, self.ypsos("syllektes")))
        zd = self.cm(self.th("zwnh_syntirisis_cm"))
        z = [
            (pl.s[0] + pl.u[0] * s + pl.n[0] * d, pl.s[1] + pl.u[1] * s + pl.n[1] * d)
            for s, d in ((a, pl.vathos), (b, pl.vathos + zd))
        ]
        zwnh = Polygon([(z[0][0], z[0][1]), (z[1][0], z[0][1]), (z[1][0], z[1][1]), (z[0][0], z[1][1])])
        self._vale(
            str(ntoulapi["xwros"]),
            str(ntoulapi["n"]),
            {
                "t": "szone",
                "x0": _r(zwnh.bounds[0]),
                "z0": _r(zwnh.bounds[1]),
                "x1": _r(zwnh.bounds[2]),
                "z1": _r(zwnh.bounds[3]),
                "lab": f"ζώνη συντήρησης {self.th('zwnh_syntirisis_cm')}",
            },
            0.0,
        )
        empodia = [
            Polygon(e["p"])
            for e in epipla
            if e is not ntoulapi and float(e.get("y0", 0)) < float(self.t("genika", "ypsos_anw_epiplwn_cm"))
        ]
        if zwnh.difference(q).area > self.tol or any(zwnh.intersection(e).area > self.tol for e in empodia):
            self._prosoxh(str(ntoulapi["xwros"]), "η ζώνη συντήρησης του πίνακα / των συλλεκτών δεν είναι ελεύθερη")

    def _thesi_monadas(
        self,
        q: Polygon,
        c: Simeio,
        pros: Simeio,
        empodia: Sequence[Polygon],
        diastaseis: tuple[float, float],
        ektos_rois: tuple[Polygon, float, float] | None = None,
        anoxi: float = 0.0,
        esoxes: bool = False,
    ) -> tuple[Simeio, Simeio, Polygon] | None:
        """Θέση στον τοίχο που βρίσκει η ακτίνα από το ``c`` προς ``pros``: (σημείο τοίχου, κατεύθυνση ροής, κάτοψη).

        ``ektos_rois``: (έπιπλο, ακτίνα κώνου, μισή γωνία)· ο κώνος της ροής δεν πρέπει να ακουμπά το έπιπλο, πέρα από
        ``anoxi`` (μέρος του εμβαδού του). ``esoxes``: ο τοίχος ξαναβρίσκεται σε κάθε θέση, για τοίχο με εσοχή.
        """
        platos, vathos = diastaseis

        def toixos(x: float, y: float) -> Any:
            tomh = LineString([(x, y), (x + pros[0] * 1e5, y + pros[1] * 1e5)]).intersection(q.exterior)
            simeia = [pt for pt in getattr(tomh, "geoms", [tomh]) if hasattr(pt, "x")] if not tomh.is_empty else []
            return min(simeia, key=lambda pt: pt.distance(Point(x, y)), default=None)

        p = toixos(*c)
        if p is None:
            return None
        n = (-pros[0], -pros[1])
        u = (n[1], -n[0])
        for i in range(41):
            m = (i + 1) // 2 * platos / 4 * (1 if i % 2 else -1)
            o = (p.x + u[0] * m, p.y + u[1] * m)
            if esoxes:
                arxh = (c[0] + u[0] * m, c[1] + u[1] * m)
                p2 = toixos(*arxh) if q.contains(Point(arxh)) else None
                if p2 is None:
                    continue
                o = (p2.x, p2.y)
            k = [
                (o[0] + u[0] * s + n[0] * d, o[1] + u[1] * s + n[1] * d)
                for s, d in ((-platos / 2, 0), (platos / 2, vathos))
            ]
            monada = Polygon([(k[0][0], k[0][1]), (k[1][0], k[0][1]), (k[1][0], k[1][1]), (k[0][0], k[1][1])])
            if monada.difference(q).area > self.tol or any(monada.intersection(e).area > self.tol for e in empodia):
                continue
            if ektos_rois:
                g, aktina, miso = ektos_rois
                a = math.tan(math.radians(miso)) * aktina
                arxh = (o[0] + n[0] * vathos, o[1] + n[1] * vathos)
                akri = (arxh[0] + n[0] * aktina, arxh[1] + n[1] * aktina)
                konos = Polygon(
                    [arxh, (akri[0] + u[0] * a, akri[1] + u[1] * a), (akri[0] - u[0] * a, akri[1] - u[1] * a)]
                )
                if konos.intersection(g).area > max(self.tol, anoxi * g.area):
                    continue
            return o, n, monada
        return None

    def klimatistika(
        self,
        rooms: Sequence[tuple[Mapping[str, Any], Polygon]],
        epipla: list[Mapping[str, Any]],
        anoigmata: list[Mapping[str, Any]],
        d: Mapping[str, Any],
    ) -> None:
        """Εσωτερική μονάδα στον τοίχο απέναντι από το κρεβάτι / τον καναπέ, με κώνο προς αυτό· μία εξωτερική.

        Η μονάδα γλιστρά κατά μήκος του τοίχου ώσπου να μην πέφτει πάνω σε άνοιγμα ή σε ψηλό έπιπλο. Κρεβάτι χωρίς θέση
        απέναντι: πλαϊνός τοίχος, πάνω από εσωτερική πόρτα, δίπλα στο προσκέφαλο· πάντα με τον κώνο έξω από το κρεβάτι
        και ΠΡΟΣΟΧΗ.
        """
        stoxoi = [str(v) for v in self.th("klimatistiko_apenanti_apo")]
        platos, vathos = (self.cm(v) for v in self.th("diastaseis_klimatistikou_cm"))
        aktina = self.cm(self.th("aktina_klimatistikou_cm"))
        miso = float(self.th("gwnia_kwnou_klimatistikou_moires")) / 2
        ypsos = self.ypsos("klimatistiko")
        kato = float(ypsos[0]) if isinstance(ypsos, list) else float(ypsos)
        empodia = [
            _gyro_apo_anoigma(a["line"], *(self.cm(v) for v in self.th("klimatistiko_apo_anoigma_cm")))
            for a in anoigmata
            if len(a.get("line") or []) == 4
        ] + [Polygon(e["p"]) for e in epipla if float(e.get("y1", 0)) > kato]
        xwroi = [polygono(x["p"]) for x in d.get("rooms") or []]  # και όσοι δεν έχουν κανόνα Η/Μ, π.χ. διάδρομος
        vale_kati = False
        for r, q in rooms:
            dika = [e for e in epipla if e.get("_kleidi", e["xwros"]) == _kl(r)]
            stoxos = next((e for s in stoxoi for e in dika if str(e["n"]).startswith(s)), None)
            if stoxos is None:
                continue
            g = Polygon(stoxos["p"])
            pl = self._plati(q, g, str(stoxos.get("vlepei") or ""))
            c = g.centroid
            # ο τοίχος απέναντι από τον στόχο· αν δεν χωρά και το είδος το δέχεται, ένας πλαϊνός με τη ροή έξω από αυτόν
            thesi = self._thesi_monadas(q, (c.x, c.y), pl.n, empodia, (platos, vathos))
            plai, ypsos_edw = "", ypsos
            if thesi is None and any(str(stoxos["n"]).startswith(s) for s in self.th("klimatistiko_plainos_toixos")):
                thesi, plai, ypsos_edw = self._ektos_kleinis(
                    r, q, g, pl, xwroi, epipla, anoigmata, (platos, vathos), (aktina, miso), ypsos
                )
            if thesi is None:
                self._prosoxh(str(r["name"]), f"το κλιματιστικό απέναντι από το {stoxos['n']} δεν χωρά στον τοίχο")
                continue
            if plai:
                self._prosoxh(
                    str(r["name"]),
                    f"το κλιματιστικό δεν χωρά απέναντι από το {stoxos['n']}: {plai}, με τη ροή έξω από αυτό",
                )
            o, n, monada = thesi
            mprosta = (o[0] + n[0] * vathos, o[1] + n[1] * vathos)
            a0 = math.degrees(math.atan2(n[1], n[0])) % 360.0
            apostasi = aktina if plai else math.hypot(mprosta[0] - c.x, mprosta[1] - c.y)
            self._vale(
                str(r["name"]),
                str(stoxos["n"]),
                {
                    "t": "ac",
                    "x0": _r(monada.bounds[0]),
                    "z0": _r(monada.bounds[1]),
                    "x1": _r(monada.bounds[2]),
                    "z1": _r(monada.bounds[3]),
                    "cone": [[_r(mprosta[0]), _r(mprosta[1])], _r(min(aktina, apostasi)), _r(a0 - miso), _r(a0 + miso)],
                },
                ypsos_edw,
            )
            vale_kati = True
        if vale_kati:
            self._ekswteriki(d, [float(v) for v in d.get("balc") or []])

    def _ektos_kleinis(
        self,
        r: Mapping[str, Any],
        q: Polygon,
        g: Polygon,
        pl: Any,
        xwroi: Sequence[Polygon],
        epipla: Sequence[Mapping[str, Any]],
        anoigmata: Sequence[Mapping[str, Any]],
        diastaseis: tuple[float, float],
        rois: tuple[float, float],
        ypsos: Any,
    ) -> tuple[tuple[Simeio, Simeio, Polygon] | None, str, Any]:
        """Θέση όταν δεν χωρά απέναντι, με τη ροή έξω από το κρεβάτι: (θέση, πού, ύψος).

        Με τη σειρά: πλαϊνός τοίχος· πάνω από εσωτερική πόρτα, αν χωρά ως την οροφή· τοίχος του προσκέφαλου, δίπλα στο
        κρεβάτι και ποτέ πάνω από αυτό.
        """
        c, vathos = (g.centroid.x, g.centroid.y), diastaseis[1]
        piso, plaina = (-pl.n[0], -pl.n[1]), (pl.u, (-pl.u[0], -pl.u[1]))
        gyro = [self.cm(v) for v in self.th("klimatistiko_apo_anoigma_cm")]
        kato, pano = (float(v) for v in (ypsos if isinstance(ypsos, list) else (ypsos, ypsos)))
        anoxi = float(self.th("klimatistiko_anoxi_rois_meros"))
        me_line = [a for a in anoigmata if len(a.get("line") or []) == 4]

        def psaxe(
            dromoi: Iterable[tuple[Simeio, Simeio]],
            anoigm: Iterable[Any],
            apo: float,
            alla: list[Polygon],
            anoxi: float,
        ) -> Any:
            emp = [_gyro_apo_anoigma(a["line"], *gyro) for a in anoigm] + alla
            emp += [Polygon(e["p"]) for e in epipla if float(e.get("y1", 0)) > apo]
            for esoxes in (False, True):
                for arxh, v in dromoi:
                    if t := self._thesi_monadas(q, arxh, v, emp, diastaseis, (g, *rois), anoxi, esoxes):
                        return t
            return None

        if t := psaxe([(c, v) for v in plaina], me_line, kato, [], 0.0):
            return t, "πλαϊνός τοίχος", ypsos
        keno_portas, keno_orofis = (float(v) for v in self.th("klimatistiko_pano_apo_porta_cm"))
        orofi = float(str(r.get("hk") or 0).replace(",", ".")) * 100
        for a in me_line:
            grammi = LineString([a["line"][:2], a["line"][2:]]).buffer(gyro[1], cap_style="flat")
            if a.get("kato_cm") or sum(grammi.intersection(x).area > self.tol for x in xwroi) < 2:
                continue  # μόνο πόρτα ανάμεσα σε δύο χώρους του ακινήτου, όχι μπαλκονόπορτα ή πορτάκι ψηλά
            y0 = float(a.get("hl") or 0) + keno_portas
            if not a.get("hl") or not grammi.intersects(q) or y0 + pano - kato + keno_orofis > orofi:
                continue
            m = grammi.centroid
            for v in (pl.n, *plaina, piso):  # ο τοίχος της πόρτας, ιδωμένος μέσα από το δωμάτιο
                arxh = (m.x - v[0] * vathos, m.y - v[1] * vathos)
                if not q.contains(Point(arxh)) or q.contains(Point(m.x + v[0] * vathos, m.y + v[1] * vathos)):
                    continue
                t = psaxe([(arxh, v)], [x for x in me_line if x is not a], y0, [], anoxi)
                if t and t[2].intersects(grammi):
                    return t, "πάνω από την πόρτα", [y0, y0 + pano - kato]
        # ως τον τοίχο, αν το κρεβάτι απέχει λίγο από αυτόν
        os_toixo = unary_union([g, translate(g, piso[0] * vathos, piso[1] * vathos)]).convex_hull
        if t := psaxe([(c, piso)], me_line, kato, [os_toixo], anoxi):
            return t, "τοίχος του προσκέφαλου, δίπλα στο κρεβάτι, κοντά στο κεφάλι", ypsos
        return None, "", ypsos

    def _ekswteriki(self, d: Mapping[str, Any], balc: list[float]) -> None:
        """Μία εξωτερική μονάδα σε εξωτερικό τοίχο πάνω στον εξώστη (``exoterikh_monada``)."""
        if len(balc) != 4 or balc[2] - balc[0] <= 0 or balc[3] - balc[1] <= 0:
            self._prosoxh("ακίνητο", "η εξωτερική μονάδα θέλει απόφαση θέσης: δεν υπάρχει εξώστης")
            return
        eswterikes = [(s["x0"], s["z0"], s["x1"], s["z1"]) for s in self.ap.symvola if s["t"] == "ac"]
        # μία εσωτερική: ζεύγος split· περισσότερες: multi-split, που δεν δέχεται μία μόνο εσωτερική
        plithos = len(eswterikes)
        tm = next((t for t in ("", "_multi") if plithos <= int(self.th(f"eswterikes_ana_ekswterikh{t}"))), "_multi3")
        platos, vathos, ypsos = (float(v) for v in self.th(f"ekswterikh_monada{tm}_cm"))
        di = ex.Diastaseis(
            mhkos=self.cm(platos),
            vathos=self.cm(vathos),
            piso=self.cm(self.th("apostasi_piso_ekswterikhs_cm")),
            plai=self.cm(self.th("apostasi_plai_ekswterikhs_cm")),
            zwnh=self.cm(self.th(f"zwnh_aerismou_ekswterikhs{tm}_cm")),
            diadromi=self.cm(self.t("genika", "elaxisto_platos_diadromhs_cm")),
            paxos_toixou=self.cm(self.th("megisto_paxos_toixou_ekswterikhs_cm")),
            paxos_monwshs=self.cm(self.th("megisto_paxos_monwshs_cm")),
            paxos_sthithaiou=self.cm(self.th("megisto_paxos_sthithaiou_cm")),
            vima=self.cm(self.t("topothetisi", "vima_cm")),
            ek=self.cm(1.0),
            tol=self.tol,
        )
        thesi, logos, megistos_toixos = ex.vres_thesi(d, balc, eswterikes, di)
        if thesi is None:
            eswt_lx = "εσωτερική" if plithos == 1 else "εσωτερικές"
            perigrafi = f"η εξωτερική μονάδα για {plithos} {eswt_lx} ({platos:g} × {vathos:g} cm)"
            if logos == ex.LOGOS_TOIXOS and megistos_toixos is not None:
                xreiazetai = platos
                diathesimo = megistos_toixos / self.k
                diafora = xreiazetai - diathesimo
                self._prosoxh(
                    "εξώστης",
                    f"{perigrafi} δεν χωρά σε τοίχο: χρειάζεται {xreiazetai:.1f} cm, "
                    f"ο μεγαλύτερος διαθέσιμος τοίχος έχει {diathesimo:.1f} cm, λείπουν {diafora:.1f} cm",
                )
            else:
                self._prosoxh("εξώστης", f"{perigrafi} δεν χωρά σε τοίχο: {logos}")
            return
        x0, z0, x1, z1 = (_r(v) for v in thesi.monada)
        zwnh = [_r(v) for v in thesi.zwnh]
        ypsi = self.ypsos("klimatistiko")
        vasi = float(self.th("ypsos_vasis_ekswterikhs_cm"))
        ypsometriki = max(abs(float(y) - vasi) for y in (ypsi if isinstance(ypsi, list) else [ypsi])) / 100.0
        grammes = [round(m / self.cm(100.0) + ypsometriki, 1) for m in thesi.grammes]
        s = {"t": "acext", "x0": x0, "z0": z0, "x1": x1, "z1": z1, "zone": zwnh, "grammes_m": grammes}
        self._vale("εξώστης", "κλιματιστικά", s, [vasi, vasi + ypsos])
        orio = int(self.th(f"eswterikes_ana_ekswterikh{tm}"))
        if plithos > orio:
            self._prosoxh(
                "εξώστης",
                f"εξωτερική μονάδα: το μοντέλο δέχεται ως {orio} εσωτερικές, το ακίνητο έχει {plithos}",
            )
        oria = ex.OriaGrammis(
            elaxisto=float(self.th(f"elaxisto_mhkos_grammhs{tm}_m")),
            megisto=float(self.th(f"megisto_mhkos_grammhs{tm}_m")),
            ypsometriki=float(self.th(f"megisth_ypsometriki_grammhs{tm}_m")),
            synoliko=float(self.th(f"megisto_synoliko_mhkos_grammwn{tm}_m")) if tm else None,
        )
        for keimeno in ex.elegxos_grammwn(grammes, ypsometriki, oria):
            self._prosoxh("εξώστης", f"εξωτερική μονάδα: {keimeno}")

    def asfaleia(
        self,
        rooms: Sequence[tuple[Mapping[str, Any], Polygon]],
        diakoptes: dict[str, list[Thesi]],
        eisodos: set[str],
    ) -> None:
        """Θ δίπλα στον διακόπτη (``thermostatis_se``), ΘΤ δίπλα στον διακόπτη της εξώπορτας, ΑΚ στην κυκλοφορία."""
        thermo = {str(v) for v in self.th("thermostatis_se")}
        ak = str(self.th("anixneftis_kapnou"))
        for r, q in rooms:
            onoma, katig = str(r["name"]), str(r.get("katigoria"))
            dikoi = diakoptes.get(_kl(r), [])
            if katig in thermo:
                if dikoi:
                    p, n, an, g = dikoi[0]
                    t = self.dipla_elefthera(onoma, "ο θερμοστάτης", p, n, q, g, 1 + self._geitones(p, dikoi))
                    self._vale(
                        onoma, an, {"t": "round", "x": _r(t[0]), "z": _r(t[1]), "lab": "Θ"}, self.ypsos("thermostatis")
                    )
                else:
                    self._prosoxh(onoma, "ο θερμοστάτης δεν έχει διακόπτη δίπλα στον οποίο να μπει")
            gia_eisodo = [d for d in dikoi if d[2] in eisodos]
            if gia_eisodo:
                p, n, an, g = gia_eisodo[0]
                vima = 1 + self._geitones(p, dikoi) + (katig in thermo and dikoi[0] is gia_eisodo[0])
                t = self.dipla_elefthera(onoma, "η θυροτηλεόραση", p, n, q, g, vima)
                self._vale(
                    onoma, an, {"t": "round", "x": _r(t[0]), "z": _r(t[1]), "lab": "ΘΤ"}, self.ypsos("thermostatis")
                )
            if katig == ak:
                c = q.centroid if q.contains(q.centroid) else q.representative_point()
                tavani = _ypsos(r, float(self.t("topothetisi", "ypsos_xwris_tavani_cm")))
                self._vale(onoma, "χώρος", {"t": "round", "x": _r(c.x), "z": _r(c.y), "lab": "ΑΚ"}, tavani)


def _eisodoi(
    rooms: Sequence[tuple[Mapping[str, Any], Polygon]], anoigmata: list[Mapping[str, Any]], kontina: float
) -> set[str]:
    """Οι πόρτες που ακουμπούν ένα μόνο δωμάτιο (εξώπορτες / μπαλκονόπορτες)."""
    ap = set()
    for i, a in enumerate(anoigmata):
        line = a.get("line") or []
        if len(line) != 4 or str(a.get("typos", "")).upper().startswith("ΠΑΡΑΘ"):
            continue
        g = LineString([(line[0], line[1]), (line[2], line[3])])
        agg = [r for r, q in rooms if g.distance(q) <= kontina]
        if len(agg) == 1 and str(agg[0].get("katigoria")) == "ΚΥΚΛΟΦΟΡΙΑ":
            ap.add(str(a.get("code") or a.get("n") or f"άνοιγμα {i + 1}"))
    return ap


def symvola(d: Mapping[str, Any], kan: Mapping[str, Any] | None = None, ana_metro: float = 100.0) -> Symvola:
    """Τα σύμβολα Η/Μ της σελίδας ``d`` (από ``meleti_akinitou``, μετά την ``topothetisi``)."""
    il = Ilektrologos(kan if kan is not None else kn.diavase(), ana_metro)
    il.apo_montelo = {str(s.get("lab")) for s in d.get("symvola") or [] if s.get("apo_montelo")}
    typoi: Mapping[str, Any] = il.kan["typoi"]
    anoigmata = list(d.get("anoigmata", []))
    # δύο χώροι με ίδιο όνομα μένουν χωριστοί: κλειδί ο κωδικός του χώρου (#444)· η έξοδος γράφει το όνομα
    xw: Xwroi[BaseGeometry] = Xwroi(
        d.get("rooms", []), lambda p: Polygon([tuple(v) for v in p]).buffer(0) if p else None
    )
    rooms = []
    for kl, r in xw.room.items():
        q = xw.q[kl]
        parathyro = any(
            len(a.get("line") or []) == 4
            and str(a.get("typos", "")).upper().startswith("ΠΑΡΑΘ")
            and LineString([(a["line"][0], a["line"][1]), (a["line"][2], a["line"][3])]).distance(q) <= il.cm(30.0)
            for a in anoigmata
        )
        rooms.append(({**r, "_parathyro": parathyro, "_kleidi": kl}, q))
    me_kanones = [(r, q) for r, q in rooms if str(r.get("katigoria") or "") in typoi]
    epipla: list[Mapping[str, Any]] = [
        {**e, "_kleidi": xw.kleidi(e.get("xwros"), polygono(e.get("p")))} for e in d.get("epipla", [])
    ]
    psila = [
        Polygon(e["p"]) for e in epipla if float(e.get("y0", 0)) < float(il.ypsos("diakoptis")) < float(e.get("y1", 0))
    ]
    for r, q in me_kanones:
        dika = [e for e in epipla if e["_kleidi"] == r["_kleidi"]]
        il.fwtistiko(r, q, dika)
        il.epipla(q, str(r["name"]), dika)
    il.psila = psila
    diakoptes = il.diakoptes(me_kanones, anoigmata, psila)
    il.asfaleia(me_kanones, diakoptes, _eisodoi(me_kanones, anoigmata, il.cm(30.0)))
    if me_kanones:
        il.texniko(me_kanones, epipla)
        il.klimatistika(me_kanones, epipla, anoigmata, d)
    if il.ap.symvola:
        il.ap.res.insert(0, ["INFO", f"σύμβολα Η/Μ: {il.endeixi} ({len(il.ap.symvola)} στοιχεία)"])
    return il.ap


def efarmose(d: dict[str, Any], kan: Mapping[str, Any] | None = None, ana_metro: float = 100.0) -> Symvola:
    """Γράφει τα σύμβολα στη σελίδα (``symvola``), τις γραμμές στο ``res`` και τη μέτρηση ΠΡΟΣΟΧΗ."""
    ap = symvola(d, kan, ana_metro)
    diastaseis = [s for s in d.get("symvola") or [] if s.get("t") == "dim" or s.get("apo_montelo")]
    d["symvola"] = ap.symvola
    d.setdefault("res", []).extend(ap.res)
    prosoxh = sum(1 for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ")
    if "summary" in d:
        d["summary"]["PROSOXH"] = int(d["summary"].get("PROSOXH", 0)) + prosoxh
    if ap.symvola:
        d.setdefault("paragogi", {})["symvola"] = {"apo": "pagonis_bim.meleti.symvola", "endeixi": _endeixi(ap)}
    # οι διαστάσεις (t="dim") του παραγωγού μένουν στο τέλος· τα σύμβολα Η/Μ ξαναγράφονται
    ap.symvola.extend(diastaseis)
    return ap


def _endeixi(ap: Symvola) -> str:
    return str(ap.symvola[0]["protasi"]) if ap.symvola else ""
