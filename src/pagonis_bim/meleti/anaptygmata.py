"""ΜΕΛ-ΟΛΑ φάση 2ζ (pagonis-elegxoi#454): σημάδια αναπτυγμάτων και ετικέτες κουφωμάτων, για κάθε διαμέρισμα.

Τρέχει **μετά** την ``topothetisi`` (θέλει τα έπιπλα) και μπορεί να τρέξει πριν ή μετά τα ``metopa``.

- **Σημάδι αναπτύγματος** (``elev``, απογραφή §2, ``kat_meletis.py`` ``s_elev`` / ``ELEV``): ένα ανά χώρο, με
  σύντομο όνομα από την κατηγορία (``anaptygmata.syntomografies``) και αρίθμηση όταν επαναλαμβάνεται. Μπαίνει στο
  πιο ελεύθερο σημείο του χώρου, μακριά από τα έπιπλα του δαπέδου (``elaxisti_apostasi_elev_cm``)· αν δεν χωρά
  πουθενά, μπαίνει στο κέντρο του χώρου και γράφεται εύρημα ``anaptygma``. Τα βέλη δεν είναι πάντα τέσσερα: για
  κάθε **διεύθυνση τοίχου** του χώρου (και λοξή) γράφεται μία όψη ``opseis`` με γράμμα (Α, Β, Γ, …, δεξιόστροφα από
  τον βορρά = ``+z``), γωνία (μοίρες από τον βορρά) και τα τμήματα του τοίχου, ώστε κάθε ανάπτυγμα να ξέρει τι δείχνει.
- **Ετικέτα κουφώματος** (``dtag``, ``kat_meletis.py`` ``s_dtag`` / ``DTAGS``): για κάθε άνοιγμα, «κωδικός ·
  πλάτος × ύψος», μέσα στον χώρο, κάθετα στη μέση του ανοίγματος (``dtag_apostasi_cm``).

Όλες οι τιμές έρχονται από το ``kanones_domation.json`` (ΠΑΡ-01). Τα μήκη κάτοψης κλιμακώνονται με
``ana_metro / 100``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from shapely.algorithms.polylabel import polylabel
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.ops import unary_union

from . import kanones as kn
from .elegxoi import Evrima
from .metopa import Metopa, _r
from .symvola import Simeio

GRAMMATA = "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"


@dataclass
class Anaptygmata:
    elev: list[dict[str, Any]] = field(default_factory=list)
    dtag: list[dict[str, Any]] = field(default_factory=list)
    evrimata: list[Evrima] = field(default_factory=list)
    res: list[list[str]] = field(default_factory=list)


def _gwnia(n: Simeio) -> float:
    """Γωνία του διανύσματος ``n`` σε μοίρες, δεξιόστροφα από τον βορρά (``+z``), στο [0, 360)."""
    return math.degrees(math.atan2(n[0], n[1])) % 360.0


def _megalytero(g: Any) -> Polygon | None:
    if isinstance(g, Polygon) and not g.is_empty:
        return g
    if isinstance(g, MultiPolygon) and not g.is_empty:
        return max(g.geoms, key=lambda q: q.area)
    return None


class Simadia(Metopa):
    """Σημάδια αναπτυγμάτων και ετικέτες κουφωμάτων όλων των δωματίων ενός ακινήτου."""

    def __init__(self, d: Mapping[str, Any], kan: Mapping[str, Any], ana_metro: float = 100.0) -> None:
        super().__init__(d, kan, ana_metro)
        self.kat = {k: str(r.get("katigoria", "")) for k, r in self.xwroi.room.items()}
        self.anoigmata = list(d.get("anoigmata", []))
        self.sa = Anaptygmata()

    # ---------------------------------------------------------------- όψεις
    def opseis(self, q: Polygon) -> list[dict[str, Any]]:
        """Μία όψη ανά διεύθυνση τοίχου: το προς τα έξω κάθετο κάθε ακμής, ομαδοποιημένο ανά γωνία."""
        anoxi = float(self.t("anaptygmata", "anoxi_gwnias_deg"))
        elaxisto = self.cm(float(self.t("anaptygmata", "elaxisto_mhkos_toixou_cm")))
        g = q.exterior
        c = list(g.coords)[:-1]
        if not g.is_ccw:
            c.reverse()
        omades: list[tuple[float, list[list[float]], float]] = []
        for i in range(len(c)):
            a, b = c[i], c[(i + 1) % len(c)]
            mhkos = math.dist(a, b)
            if mhkos < elaxisto:
                continue
            n = ((b[1] - a[1]) / mhkos, -(b[0] - a[0]) / mhkos)  # αριστερόστροφο πολύγωνο: δεξιά = έξω
            gw = _gwnia(n)
            tm = [_r(a[0]), _r(a[1]), _r(b[0]), _r(b[1])]
            for j, (g0, tmimata, mk) in enumerate(omades):
                if min(abs(gw - g0), 360.0 - abs(gw - g0)) <= anoxi:
                    omades[j] = (g0, [*tmimata, tm], mk + mhkos)
                    break
            else:
                omades.append((gw, [tm], mhkos))
        omades.sort(key=lambda o: o[0])
        return [
            {"gr": GRAMMATA[i % len(GRAMMATA)], "gwnia": round(g0, 1), "mhkos": self.ek(mk), "toixoi": tmimata}
            for i, (g0, tmimata, mk) in enumerate(omades)
        ]

    def thesi(self, xwros: str, q: Polygon) -> tuple[Simeio, bool]:
        """Το πιο ελεύθερο σημείο του χώρου (μακριά από τα έπιπλα του δαπέδου)· ``False`` αν δεν χωρά πουθενά."""
        m = self.cm(float(self.t("anaptygmata", "elaxisti_apostasi_elev_cm")))
        dapedo = [e.g for e in self.epipla if e.xwros == xwros and e.y0 < self.anw]
        eleythero = q.buffer(-m)
        if dapedo:
            eleythero = eleythero.difference(unary_union(dapedo).buffer(m))
        kommati = _megalytero(eleythero)
        if kommati is not None:
            p = polylabel(kommati, tolerance=self.cm(1.0))
            return (p.x, p.y), True
        p = polylabel(q, tolerance=self.cm(1.0)) if q.is_valid and not q.is_empty else q.centroid
        return (p.x, p.y), False

    def elev(self) -> None:
        syntomo = dict(self.t("anaptygmata", "syntomografies"))
        onomata = {
            x: str(syntomo.get(self.kat.get(x, "")) or (self.kat.get(x) or self.on(x))[:2].upper()) for x in self.rooms
        }
        plithos: dict[str, int] = {}
        for lab in onomata.values():
            plithos[lab] = plithos.get(lab, 0) + 1
        metritis: dict[str, int] = {}
        for xwros, q in self.rooms.items():
            q = _megalytero(q) or q
            if not isinstance(q, Polygon) or q.is_empty:
                continue
            lab = onomata[xwros]
            if plithos[lab] > 1:
                metritis[lab] = metritis.get(lab, 0) + 1
                lab = f"{lab}{metritis[lab]}"
            p, ok = self.thesi(xwros, q)
            if not ok:
                self.evrima(
                    "anaptygma",
                    f"{self.on(xwros)}: κανένα ελεύθερο σημείο για το σημάδι αναπτύγματος {lab} (στο κέντρο του χώρου)",
                    [self.on(xwros)],
                    [Point(p).buffer(self.cm(10.0))],
                )
            self.sa.elev.append(
                {
                    "t": "elev",
                    "x": _r(p[0]),
                    "z": _r(p[1]),
                    "lab": lab,
                    "xwros": self.on(xwros),
                    "opseis": self.opseis(q),
                    "protasi": self.endeixi,
                }
            )

    # ---------------------------------------------------------------- κουφώματα
    def dtag(self) -> None:
        apo = self.cm(float(self.t("anaptygmata", "dtag_apostasi_cm")))
        for a in self.anoigmata:
            line = a.get("line") or []
            if len(line) != 4:
                continue
            x0, z0, x1, z1 = (float(v) for v in line)
            mhkos = math.dist((x0, z0), (x1, z1))
            if mhkos <= 0:
                continue
            mesi = ((x0 + x1) / 2, (z0 + z1) / 2)
            n = (-(z1 - z0) / mhkos, (x1 - x0) / mhkos)
            ypopsifia = [(mesi[0] + s * n[0] * apo, mesi[1] + s * n[1] * apo) for s in (1.0, -1.0)]
            mesa = [(p, x) for p in ypopsifia for x, q in self.rooms.items() if q.contains(Point(p))]
            (p, xwros) = mesa[0] if mesa else (ypopsifia[0], "")
            kod = str(a.get("code") or a.get("n") or "")
            platos = int(a.get("platos") or self.ek(mhkos))
            ypsos = a.get("hl")
            diast = f"{platos} × {int(ypsos)}" if ypsos else f"{platos}"
            self.sa.dtag.append(
                {
                    "t": "dtag",
                    "x": _r(p[0]),
                    "z": _r(p[1]),
                    "lab": f"{kod}\n{diast}" if kod else diast,
                    "code": kod,
                    "xwros": self.on(xwros) if xwros else "",
                    "protasi": self.endeixi,
                }
            )

    def ola_simadia(self) -> Anaptygmata:
        self.elev()
        self.dtag()
        self.sa.evrimata = self.ap.evrimata
        self.sa.res = self.ap.res
        if self.sa.elev or self.sa.dtag:
            self.sa.res.insert(
                0,
                [
                    "INFO",
                    f"σημάδια αναπτυγμάτων / ετικέτες κουφωμάτων: {self.endeixi} "
                    f"({len(self.sa.elev)} σημάδια, {len(self.sa.dtag)} ετικέτες)",
                ],
            )
        return self.sa


def anaptygmata(d: Mapping[str, Any], kan: Mapping[str, Any] | None = None, ana_metro: float = 100.0) -> Anaptygmata:
    """Τα σημάδια αναπτυγμάτων και οι ετικέτες κουφωμάτων της σελίδας ``d`` (μετά την ``topothetisi``)."""
    return Simadia(d, kan if kan is not None else kn.diavase(), ana_metro).ola_simadia()


def efarmose(d: dict[str, Any], kan: Mapping[str, Any] | None = None, ana_metro: float = 100.0) -> Anaptygmata:
    """Γράφει τα σύμβολα ``elev`` / ``dtag`` στο ``symvola`` (αντικαθιστά τα παλιά), ευρήματα και τη μέτρηση."""
    ap = anaptygmata(d, kan, ana_metro)
    d["symvola"] = [s for s in d.get("symvola", []) if s.get("t") not in ("elev", "dtag")] + ap.elev + ap.dtag
    d["evrimata"] = list(d.get("evrimata", [])) + [e.se_dict() for e in ap.evrimata]
    d.setdefault("res", []).extend(ap.res)
    if "summary" in d:
        d["summary"]["PROSOXH"] = int(d["summary"].get("PROSOXH", 0)) + len(ap.evrimata)
    d.setdefault("paragogi", {})["anaptygmata"] = {
        "apo": "pagonis_bim.meleti.anaptygmata",
        "elev": len(ap.elev),
        "dtag": len(ap.dtag),
        "evrimata": len(ap.evrimata),
    }
    return ap
