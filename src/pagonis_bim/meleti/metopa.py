"""ΜΕΛ-ΟΛΑ φάση 2στ (pagonis-elegxoi#454): μέτωπα επίπλων και κρίσιμες αποστάσεις, για κάθε διαμέρισμα.

Τρέχει **μετά** την ``topothetisi``, τα ``symvola`` και τους ``elegxoi``, γιατί προσθέτει ευρήματα στο ``evrimata``.

- **Μέτωπα** (απογραφή §3, ``kat_meletis.py`` ``_met`` / ``MET_ELEGXOS``): για κάθε έπιπλο που έχει κανόνα στο
  ``metopa.ana_epiplo``, τα φύλλα, τα συρτάρια και οι πόρτες συσκευών γράφονται στο ``metopes`` στο σχήμα της σελίδας.
  Οι πόρτες έχουν μεντεσέ, κλειστή και ανοιχτή άκρη (``h`` / ``c`` / ``o``), άρα δουλεύουν και σε λοξό τοίχο. Τα
  συρτάρια και οι πόρτες που πέφτουν μπροστά έχουν ``ax`` / ``fc`` / ``a0`` / ``a1`` / ``out`` όταν ο τοίχος είναι
  παράλληλος με άξονα, και πάντα το πολύγωνο ``zwnh``. Όταν η ζώνη ανοίγματος πέφτει σε άλλο έπιπλο στο ίδιο ύψος,
  γράφεται γραμμή ``metopes_elegxos`` και εύρημα ``metopo``.
- **Κρίσιμες αποστάσεις** (απογραφή §2 ``crit`` / §4, ``kat_meletis.py`` ``CRIT``): πόδια και πλάι κρεβατιού ως
  τον τοίχο, κρεβάτι – ντουλάπα, διάδρομος κουζίνας, τραπέζι – τοίχος (από την πλευρά των καρεκλών), καναπές – TV
  (ενδεικτικό). Γράφονται στο ``krisimes`` (``[ετικέτα, τιμή, ελάχιστο, βάση, [x0, z0, x1, z1]]``) και ως σύμβολα
  ``crit`` στο ``symvola``· κάτω από το ελάχιστο → εύρημα ``krisimi``.

Όλες οι τιμές έρχονται από το ``kanones_domation.json`` (ΠΑΡ-01). Τα μήκη κάτοψης κλιμακώνονται με
``ana_metro / 100``· τα ύψη ``y`` μένουν σε εκ.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points

from . import kanones as kn
from .elegxoi import PROSOXI, Evrima
from .prothema import Kouti, enthetos, typos_eidous
from .symvola import Simeio, akmi_ston_toixo
from .xwroi import Xwroi

TOXO_VIMATA = 16


@dataclass
class Apotelesma:
    metopes: list[dict[str, Any]] = field(default_factory=list)
    metopes_elegxos: list[dict[str, Any]] = field(default_factory=list)
    krisimes: list[list[Any]] = field(default_factory=list)
    crit: list[dict[str, Any]] = field(default_factory=list)
    evrimata: list[Evrima] = field(default_factory=list)
    res: list[list[str]] = field(default_factory=list)


@dataclass
class Epiplo:
    n: str
    kwd: str
    xwros: str
    g: Polygon
    y0: float
    y1: float
    vlepei: str = ""
    typos_ifc: str = ""


@dataclass
class Prosopsi:
    """Το μπροστινό μέτωπο ενός επίπλου: αρχή / τέλος (κατά μήκος), μοναδιαίο προς τα έξω (μακριά από τον τοίχο)."""

    a: Simeio
    b: Simeio
    n: Simeio

    @property
    def mhkos(self) -> float:
        return math.dist(self.a, self.b)

    def simeio(self, s: float, w: float = 0.0) -> Simeio:
        u = ((self.b[0] - self.a[0]) / (self.mhkos or 1.0), (self.b[1] - self.a[1]) / (self.mhkos or 1.0))
        return (self.a[0] + u[0] * s + self.n[0] * w, self.a[1] + u[1] * s + self.n[1] * w)


def _r(v: float) -> float:
    return round(v, 1)


def _rp(p: Simeio) -> list[float]:
    return [_r(p[0]), _r(p[1])]


def _plati(q: Polygon, g: Polygon, vlepei: str = "") -> tuple[Simeio, Simeio]:
    """Η πλευρά του ``g`` που ακουμπά τον τοίχο του ``q``: (κατά μήκος, προς το μέτωπο).

    Η ίδια πλευρά με το ``symvola`` (``akmi_ston_toixo``).
    """
    a, b = akmi_ston_toixo(q, g, vlepei)
    mhkos = math.dist(a, b) or 1.0
    u = ((b[0] - a[0]) / mhkos, (b[1] - a[1]) / mhkos)
    n = (-u[1], u[0])
    k = g.centroid
    if (k.x - (a[0] + b[0]) / 2) * n[0] + (k.y - (a[1] + b[1]) / 2) * n[1] < 0:
        n = (u[1], -u[0])
    return u, n


def _geometria(p: Any) -> BaseGeometry | None:
    """Ο χώρος όπως πριν από το #444: ``buffer(0)`` χωρίς φιλτράρισμα (μπορεί να βγει MultiPolygon)."""
    return Polygon([tuple(q) for q in p]).buffer(0) if p else None


class Metopa:
    """Μέτωπα και κρίσιμες αποστάσεις όλων των δωματίων ενός ακινήτου."""

    def __init__(self, d: Mapping[str, Any], kan: Mapping[str, Any], ana_metro: float = 100.0) -> None:
        self.kan = kan
        self.k = float(ana_metro) / 100.0
        self.ap = Apotelesma()
        self.endeixi = str(self.t("genika", "endeixi"))
        self.anw = float(self.t("genika", "ypsos_anw_epiplwn_cm"))
        # κλειδί = κωδικός χώρου, ώστε δύο χώροι με ίδιο όνομα να μένουν χωριστοί (#444)· έξοδος με το όνομα
        self.xwroi: Xwroi[BaseGeometry] = Xwroi(d.get("rooms", []), _geometria)
        self.rooms: dict[str, BaseGeometry] = dict(self.xwroi.q)
        self.epipla = [
            Epiplo(
                str(e["n"]),
                str(e.get("kwd", "")),
                self.xwroi.kleidi(e.get("xwros", ""), g),
                g,
                float(e.get("y0", 0) or 0),
                float(e.get("y1", 0) or 0),
                str(e.get("vlepei") or ""),
                typos_eidous(e["n"], str(e.get("typos_ifc") or ""), self.kan["genika"]),
            )
            for e in d.get("epipla", [])
            if len(e.get("p") or []) >= 3 and (g := Polygon([tuple(p) for p in e["p"]]).buffer(0)) is not None
        ]

    def on(self, xwros: str) -> str:
        """Το όνομα του χώρου με κωδικό ``xwros`` (η σελίδα γράφει ονόματα)."""
        return self.xwroi.onoma_tou(xwros)

    def t(self, *kleidia: str) -> Any:
        return kn.timi(dict(self.kan), *kleidia)

    def cm(self, v: float) -> float:
        return float(v) * self.k

    def ek(self, mhkos: float) -> int:
        return round(mhkos / self.k)

    def evrima(self, elegxos: str, t: str, refs: Sequence[str], geom: Sequence[BaseGeometry]) -> None:
        olo = [g for g in geom if not g.is_empty]
        bounds = [g.bounds for g in olo]
        bbox = (
            [
                _r(min(b[0] for b in bounds)),
                _r(min(b[1] for b in bounds)),
                _r(max(b[2] for b in bounds)),
                _r(max(b[3] for b in bounds)),
            ]
            if bounds
            else []
        )
        self.ap.evrimata.append(Evrima(PROSOXI, t, elegxos, list(refs), bbox))
        self.ap.res.append([PROSOXI, f"{t} ({self.endeixi})"])

    # ---------------------------------------------------------------- γεωμετρία
    def prosopsi(self, e: Epiplo) -> Prosopsi | None:
        """Η πλευρά απέναντι από την πλάτη (τον τοίχο που ακουμπά το έπιπλο)."""
        q = self.rooms.get(e.xwros)
        if q is None:
            return None
        u, n = _plati(q, e.g, e.vlepei)
        c = list(e.g.exterior.coords)[:-1]
        mesi = e.g.centroid
        s = [(p[0] - mesi.x) * u[0] + (p[1] - mesi.y) * u[1] for p in c]
        w = max((p[0] - mesi.x) * n[0] + (p[1] - mesi.y) * n[1] for p in c)

        def sim(si: float) -> Simeio:
            return (mesi.x + u[0] * si + n[0] * w, mesi.y + u[1] * si + n[1] * w)

        return Prosopsi(sim(min(s)), sim(max(s)), n)

    def aktina(self, p: Simeio, n: Simeio, xwros: str, empodia: Sequence[Polygon] = ()) -> tuple[float, Simeio] | None:
        """Από το ``p`` προς το ``n``: απόσταση ως τον τοίχο του δωματίου ή το πρώτο εμπόδιο."""
        q = self.rooms.get(xwros)
        if q is None:
            return None
        L = q.length
        akt = LineString([p, (p[0] + n[0] * L, p[1] + n[1] * L)])
        kalytero: tuple[float, Simeio] | None = None
        for g in [q.exterior, *(e.exterior for e in empodia)]:
            tomi = akt.intersection(g)
            for pt in getattr(tomi, "geoms", [tomi]):
                if pt.is_empty:
                    continue
                for xy in pt.coords:
                    dd = math.dist(p, xy)
                    if dd > 1e-6 and (kalytero is None or dd < kalytero[0]):
                        kalytero = (dd, (xy[0], xy[1]))
        return kalytero

    # ---------------------------------------------------------------- μέτωπα
    def _kanonas(self, n: str) -> list[Mapping[str, Any]]:
        ana: Mapping[str, Any] = self.t("metopa", "ana_epiplo")
        for pr in sorted(ana, key=len, reverse=True):
            if n.startswith(pr):
                return list(ana[pr])
        return []

    def _ypsh(self, e: Epiplo, y: Sequence[float]) -> tuple[float, float]:
        y0, y1 = float(y[0]), float(y[1])
        return (y0 if y0 >= 0 else e.y1 + y0, y1 if y1 > 0 else e.y1 + y1)

    def _kommatia(self, f: Mapping[str, Any], mhkos: float) -> int:
        pf = f.get("platos_fyllou")
        if pf is None:
            return max(1, int(f.get("kommatia", 1)))
        if isinstance(pf, str):
            pf = self.t(*pf.split("."))
        return max(1, round(mhkos / self.cm(float(pf))))

    @staticmethod
    def _perigrafh(f: Mapping[str, Any], plithos: int) -> str:
        t = str(f["t"])
        if t == "door":
            return f"Φύλλα {plithos}" if plithos > 1 else "Φύλλο"
        if t == "drawer":
            return f"Συρτάρι, έλξη {f.get('pull', 0)}"
        if t == "flap":
            return f"Πόρτα συσκευής (πέφτει μπροστά), έλξη {f.get('pull', 0)}"
        return f"Συρόμενα φύλλα ({plithos})"

    @staticmethod
    def _layer(e: Epiplo, t: str) -> str:
        if t == "drawer":
            return "syrtaria"
        if t == "flap" or e.n.startswith(("ΨΥΓΕΙΟ", "ΠΛΥΝΤΗΡΙΟ")):
            return "fylla_sysk"
        return "fylla_ntoul"

    def _xwnemeno(self, e: Epiplo) -> bool:
        """Νιπτήρας ή νεροχύτης χωνεμένος σε άλλο έπιπλο του χώρου του (κοινός κανόνας με τον έλεγχο 2)."""
        q = self.rooms.get(e.xwros, e.g)

        def kouti(o: Epiplo) -> Kouti:
            return Kouti(o.g.intersection(q), o.y0, o.y1, o.typos_ifc)

        alla = (o for o in self.epipla if o is not e and o.xwros == e.xwros)
        return any(enthetos(kouti(e), kouti(o), self.kan["genika"], self.k) for o in alla)

    def metopa_epiplou(self, e: Epiplo) -> None:
        kanones = self._kanonas(e.n)
        if not kanones:
            return
        pr = self.prosopsi(e)
        if pr is None:
            return
        for f in kanones:
            t = str(f["t"])
            margin = self.cm(float(f.get("perithorio", 0)))
            mhkos = pr.mhkos - 2 * margin
            if mhkos <= 0:
                continue
            plithos = self._kommatia(f, mhkos)
            y0, y1 = self._ypsh(e, f["y"])
            per = self._perigrafh(f, plithos)
            vima = mhkos / plithos
            for i in range(plithos):
                s0, s1 = margin + i * vima, margin + (i + 1) * vima
                hg = int(f["mentesedes"]) if "mentesedes" in f else (i % 2 if plithos > 1 else 0)
                m: dict[str, Any] = {
                    "n": e.n,
                    "kwd": e.kwd,
                    "xwros": self.on(e.xwros),
                    "t": t,
                    "hg": hg,
                    "y0": y0,
                    "y1": y1,
                    "pull": float(f.get("pull", 0)),
                    "up": bool(f.get("up", False)),
                    "l": self._layer(e, t),
                    "plan": t in ("door", "drawer"),
                    "per": per,
                    "protasi": self.endeixi,
                }
                zwnh = self._geometria(m, pr, s0, s1)
                self.ap.metopes.append(m)
                if zwnh is not None:
                    self._elegxos(e, m, zwnh)

    def _geometria(self, m: dict[str, Any], pr: Prosopsi, s0: float, s1: float) -> Polygon | None:
        """Γράφει τη γεωμετρία της σελίδας στο ``m``· επιστρέφει τη ζώνη ανοίγματος (ή ``None`` για συρόμενα)."""
        if m["t"] == "door":
            h, c = (pr.simeio(s0), pr.simeio(s1)) if m["hg"] == 0 else (pr.simeio(s1), pr.simeio(s0))
            r = math.dist(h, c)
            o = (h[0] + pr.n[0] * r, h[1] + pr.n[1] * r)
            m.update(h=_rp(h), c=_rp(c), o=_rp(o))
            t0 = math.atan2(c[1] - h[1], c[0] - h[0])
            t1 = math.atan2(o[1] - h[1], o[0] - h[0])
            dt = (t1 - t0 + math.pi) % (2 * math.pi) - math.pi
            toxo = [
                (h[0] + r * math.cos(t0 + dt * j / TOXO_VIMATA), h[1] + r * math.sin(t0 + dt * j / TOXO_VIMATA))
                for j in range(TOXO_VIMATA + 1)
            ]
            return Polygon([h, *toxo]).buffer(0)
        a, b = pr.simeio(s0), pr.simeio(s1)
        if abs(pr.n[0]) > 0.999 or abs(pr.n[1]) > 0.999:
            x_ax = abs(pr.n[0]) > 0.999
            m.update(
                ax="x" if x_ax else "z",
                fc=_r(a[0] if x_ax else a[1]),
                a0=_r(min(a[1], b[1]) if x_ax else min(a[0], b[0])),
                a1=_r(max(a[1], b[1]) if x_ax else max(a[0], b[0])),
                out=1 if (pr.n[0] if x_ax else pr.n[1]) > 0 else -1,
            )
        if m["t"] == "slide":
            m["line"] = [*_rp(a), *_rp(b)]
            return None
        w = self.cm(m["pull"])
        zwnh = Polygon([a, b, pr.simeio(s1, w), pr.simeio(s0, w)])
        m["zwnh"] = [_rp(p) for p in list(zwnh.exterior.coords)[:-1]]
        return zwnh

    def _elegxos(self, e: Epiplo, m: Mapping[str, Any], zwnh: Polygon) -> None:
        orio = float(self.t("metopa", "anoxi_cm2")) * self.k * self.k
        for e2 in self.epipla:
            if e2 is e or e2.n.startswith(("ΖΩΝΗ", "ΦΡΕΑΤΙΟ")) or e2.y0 >= m["y1"] or e2.y1 <= m["y0"]:
                continue
            tomi = zwnh.intersection(e2.g)
            if tomi.area <= orio:
                continue
            a = f"{e.kwd} {m['per']}".strip()
            b = f"{e2.kwd} {e2.n}".strip()
            self.ap.metopes_elegxos.append(
                {"a": a, "b": b, "emb": round(tomi.area / (self.k * self.k)), "protasi": self.endeixi}
            )
            self.evrima("metopo", f"{self.on(e.xwros)}: μέτωπο {e.n} ({m['per']}) → {e2.n}", [e.n, e2.n], [zwnh, e2.g])

    # ---------------------------------------------------------------- κρίσιμες αποστάσεις
    def _krisimi(
        self, xwros: str, etiketa: str, kleidi: str | None, p0: Simeio, p1: Simeio, refs: Sequence[str]
    ) -> None:
        v = self.ek(math.dist(p0, p1))
        if kleidi is None:
            mn, pigi = 0.0, ""
        else:
            mn = float(self.t("krisimes_apostaseis", kleidi))
            pigi = str(dict(self.kan)["krisimes_apostaseis"][kleidi]["pigi"])
        lab = f"{etiketa} ({self.on(xwros)})"
        self.ap.krisimes.append([lab, v, mn, pigi, [*_rp(p0), *_rp(p1)]])
        self.ap.crit.append(
            {
                "t": "crit",
                "x0": _r(p0[0]),
                "z0": _r(p0[1]),
                "x1": _r(p1[0]),
                "z1": _r(p1[1]),
                "v": v,
                "mn": mn,
                "lab": f" (≥{mn:g})" if mn else "",
                "xwros": self.on(xwros),
                "protasi": self.endeixi,
            }
        )
        anoxi = float(self.t("krisimes_apostaseis", "anoxi_cm"))
        if mn and v < mn - anoxi:
            self.evrima("krisimi", f"{lab}: {v} < {mn:g}", refs, [LineString([p0, p1]).buffer(self.cm(2.0))])

    def _tou(self, xwros: str, *protheata: str) -> list[Epiplo]:
        return [e for e in self.epipla if e.xwros == xwros and e.n.startswith(protheata)]

    def krevatia(self, xwros: str) -> None:
        diplo = self.cm(float(self.t("krisimes_apostaseis", "diplo_krevati_apo_platos_cm")))
        for kr in self._tou(xwros, "ΚΡΕΒΑΤΙ"):
            pr = self.prosopsi(kr)
            if pr is None:
                continue
            podia = pr.simeio(pr.mhkos / 2)
            a = self.aktina(podia, pr.n, xwros)
            if a:
                self._krisimi(xwros, "πόδια κρεβατιού – τοίχος", "podia_krevatiou_toixos", podia, a[1], [kr.n])
            u = ((pr.b[0] - pr.a[0]) / (pr.mhkos or 1.0), (pr.b[1] - pr.a[1]) / (pr.mhkos or 1.0))
            mesi_vathous = self._mesi_vathous(kr, pr)
            plaines = []
            for akri, kat in ((pr.a, (-u[0], -u[1])), (pr.b, u)):
                p = (akri[0] - pr.n[0] * mesi_vathous, akri[1] - pr.n[1] * mesi_vathous)
                a2 = self.aktina(p, kat, xwros)
                if a2:
                    plaines.append((a2[0], p, a2[1]))
            if pr.mhkos < diplo - 1e-9:
                plaines = sorted(plaines, key=lambda x: -x[0])[:1]
            for _, p, q in plaines:
                self._krisimi(xwros, "πλάι κρεβατιού – τοίχος", "plai_krevatiou_toixos", p, q, [kr.n])
            for nt in self._tou(xwros, "ΝΤΟΥΛΑΠΑ"):
                p0, p1 = nearest_points(kr.g, nt.g)
                self._krisimi(
                    xwros, "κρεβάτι – μέτωπο ντουλάπας", "krevati_ntoulapa", (p0.x, p0.y), (p1.x, p1.y), [kr.n, nt.n]
                )

    @staticmethod
    def _mesi_vathous(e: Epiplo, pr: Prosopsi) -> float:
        c = list(e.g.exterior.coords)[:-1]
        w = [(p[0] - pr.a[0]) * pr.n[0] + (p[1] - pr.a[1]) * pr.n[1] for p in c]
        return -float(min(w)) / 2.0

    def kouzina(self, xwros: str) -> None:
        pagkos = [e for e in self._tou(xwros, "ΚΟΥΖ_", "ΨΥΓΕΙΟ") if e.y0 < self.anw]
        if not pagkos:
            return
        alla = [e.g for e in self.epipla if e.xwros == xwros and e.y0 < self.anw and e not in pagkos]
        kalytero: tuple[float, Simeio, Simeio] | None = None
        for e in pagkos:
            pr = self.prosopsi(e)
            if pr is None:
                continue
            p = pr.simeio(pr.mhkos / 2)
            a = self.aktina(p, pr.n, xwros, alla)
            if a and (kalytero is None or a[0] < kalytero[0]):
                kalytero = (a[0], p, a[1])
        if kalytero:
            refs = [e.n for e in pagkos]
            self._krisimi(xwros, "διάδρομος κουζίνας", "diadromos_kouzinas", kalytero[1], kalytero[2], refs)

    def trapezia(self, xwros: str) -> None:
        for tr in self._tou(xwros, "ΤΡΑΠΕΖΙ_"):
            karekles = [e for e in self._tou(xwros, "ΚΑΡΕΚΛΑ") if e.g.distance(tr.g) <= self.cm(5.0)]
            kalytero: tuple[float, Simeio, Simeio] | None = None
            for ka in karekles:
                p0, _ = nearest_points(tr.g, ka.g)
                c = ka.g.centroid
                dx, dy = c.x - p0.x, c.y - p0.y
                # προς τα έξω, κάθετα στην πλευρά του τραπεζιού όπου κάθεται η καρέκλα
                n = (math.copysign(1.0, dx), 0.0) if abs(dx) > abs(dy) else (0.0, math.copysign(1.0, dy))
                p = (p0.x, p0.y)
                a = self.aktina(p, n, xwros)
                if a and (kalytero is None or a[0] < kalytero[0]):
                    kalytero = (a[0], p, a[1])
            if kalytero:
                self._krisimi(xwros, "τραπέζι – τοίχος (καρέκλες)", "trapezi_toixos", kalytero[1], kalytero[2], [tr.n])

    def kanapes_tv(self, xwros: str) -> None:
        tv = self._tou(xwros, "ΕΠΙΠΛΟ_TV")
        for ka in self._tou(xwros, "ΚΑΝΑΠΕΣ"):
            for t in tv:
                p0, p1 = nearest_points(ka.g, t.g)
                self._krisimi(xwros, "καναπές – TV (ενδεικτικό)", None, (p0.x, p0.y), (p1.x, p1.y), [ka.n, t.n])

    # ---------------------------------------------------------------- όλα
    def ola(self) -> Apotelesma:
        for e in self.epipla:
            if not self._xwnemeno(e):  # το φύλλο ή το συρτάρι είναι του επίπλου που φέρει τον νιπτήρα
                self.metopa_epiplou(e)
        for xwros in self.rooms:
            self.krevatia(xwros)
            self.kouzina(xwros)
            self.trapezia(xwros)
            self.kanapes_tv(xwros)
        if self.ap.metopes or self.ap.krisimes:
            self.ap.res.insert(
                0,
                [
                    "INFO",
                    f"μέτωπα / κρίσιμες αποστάσεις: {self.endeixi} "
                    f"({len(self.ap.metopes)} μέτωπα, {len(self.ap.krisimes)} αποστάσεις)",
                ],
            )
        return self.ap


def metopa(d: Mapping[str, Any], kan: Mapping[str, Any] | None = None, ana_metro: float = 100.0) -> Apotelesma:
    """Τα μέτωπα και οι κρίσιμες αποστάσεις της σελίδας ``d`` (μετά την ``topothetisi``)."""
    return Metopa(d, kan if kan is not None else kn.diavase(), ana_metro).ola()


def efarmose(d: dict[str, Any], kan: Mapping[str, Any] | None = None, ana_metro: float = 100.0) -> Apotelesma:
    """Γράφει ``metopes``, ``metopes_elegxos``, ``krisimes``, σύμβολα ``crit``, ευρήματα και τη μέτρηση ΠΡΟΣΟΧΗ."""
    ap = metopa(d, kan, ana_metro)
    d["metopes"] = ap.metopes
    d["metopes_elegxos"] = ap.metopes_elegxos
    d["krisimes"] = ap.krisimes
    d["symvola"] = [s for s in d.get("symvola", []) if s.get("t") != "crit"] + ap.crit
    d["evrimata"] = list(d.get("evrimata", [])) + [e.se_dict() for e in ap.evrimata]
    d.setdefault("res", []).extend(ap.res)
    if "summary" in d:
        d["summary"]["PROSOXH"] = int(d["summary"].get("PROSOXH", 0)) + len(ap.evrimata)
    d.setdefault("paragogi", {})["metopa"] = {
        "apo": "pagonis_bim.meleti.metopa",
        "metopa": len(ap.metopes),
        "krisimes": len(ap.krisimes),
        "evrimata": len(ap.evrimata),
    }
    return ap
