"""Το DWG απέναντι στο ημερολόγιο, στοιχείο προς στοιχείο και προς τις δύο κατευθύνσεις (ΣΧΕΔ-02, ADR-0017).

Ό,τι φαίνεται στο φύλλο πρέπει να υπάρχει στο DWG, στη θέση του, με το σχήμα, το χρώμα, το πάχος και τις παύλες του. Και
ό,τι έχει το DWG πρέπει να φαίνεται στο φύλλο. Τι φαίνεται βγαίνει εδώ ξανά, από τη σειρά που ζωγραφίζει το SVG, και όχι
από τον κώδικα που έγραψε το DXF: αλλιώς ένα λάθος εκείνου θα περνούσε ως σωστό.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from ezdxf import bbox, const
from ezdxf.document import Drawing
from ezdxf.proxygraphic import ProxyGraphic
from ezdxf.tools.text import plain_mtext
from shapely import STRtree, union_all
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .diataxi import kouti_grammaton, platos_keimenou
from .dwg import Opsi, Thesi, evenodd, kathara, ontotites, opsi, perioxi, xoros_tou, xroma, xroma_fyllou
from .imerologio import einai_lefko, einai_svistra

ANOXI = 0.08  # μονάδες σχεδίου: τόσο κοντά, δύο γραμμές είναι η ίδια
KOMMATI = 0.6  # μικρότερο κομμάτι γραμμής που μένει από κόψιμο δεν γράφεται
ANOXI_DIASTASIS = 5.2  # mm: τόσο μπορεί να μετακινήθηκε σημείο διάστασης για να πιαστεί στη γεωμετρία
GRAMMATA, PLATOS = ("arial.ttf", "arialbd.ttf"), 0.82  # όπως στο στυλ των κειμένων του DXF
Simeio = tuple[float, float]


def _pachos(mm: float) -> int:
    return min(const.VALID_DXF_LINEWEIGHTS, key=lambda v: abs(v - mm * 100))


def _pavles(dash: str | None, k: float) -> tuple[float, ...]:
    v = [float(x) for x in re.split(r"[ ,]+", dash.strip())] if dash else []
    return tuple(round(x * k, 3) for x in (v if len(v) % 2 == 0 else v * 2))


def gemismata(j: dict[str, Any]) -> list[tuple[int, BaseGeometry]]:
    """(σειρά, σχήμα σε mm φύλλου) για ό,τι σκεπάζει όσα ζωγραφίστηκαν πριν: τα υλικά (στο πρώτο τους στοιχείο), τα
    γεμάτα σχήματα και οι γεμάτοι κύκλοι, και τα λευκά."""
    R: list[tuple[int, BaseGeometry]] = []
    eides: set[int] = set()
    for i, q in enumerate(j["stoixeia"]):
        m = j["simasies"][q["s"]] if q["s"] is not None else None
        if m is not None:
            if m["e"] == "yliko" and q["s"] not in eides:
                eides.add(q["s"])
                R.append((i, evenodd([Polygon(r) for r in m["R"] if len(r) > 2])))
        elif q["e"] == "kyklos" and q["fill"] != "none":
            R.append((i, Point(q["x"], q["y"]).buffer(q["r"], 64)))
        elif q["e"] == "poly" and q["fill"] != "none":
            R.append((i, evenodd([Polygon(r) for r in q["R"] if len(r) > 2])))
    return [(i, g) for i, g in R if not g.is_empty]


class _Orata:
    """Τι φαίνεται από κάθε στοιχείο στο φύλλο. Δύο απαντήσεις, γιατί γραμμή πάνω στην άκρη ενός σχήματος είναι και μέσα
    και έξω: `sigoura` πρέπει να υπάρχει στο DWG, έξω από το `isos` δεν επιτρέπεται να υπάρχει τίποτα."""

    def __init__(self, j: dict[str, Any]) -> None:
        self.G = gemismata(j)
        self.S = [
            (i, LineString(r), float(q["pen"]))
            for i, q in enumerate(j["stoixeia"])
            if einai_svistra(q)
            for r in q["R"]
            if len(r) > 1
        ]
        self.dendro, self.dendro_s = STRtree([g for _, g in self.G]), STRtree([g for _, g, _ in self.S])

    def _pano(self, i: int, g: BaseGeometry) -> list[BaseGeometry]:
        return [self.G[n][1] for n in self.dendro.query(g) if self.G[n][0] > i]

    def sigoura(self, i: int, g: BaseGeometry, t: float) -> BaseGeometry:
        S = [(s, w) for n in self.dendro_s.query(g.buffer(2)) for k, s, w in [self.S[n]] if k > i]
        K = [q.buffer(t, join_style="mitre") for q in self._pano(i, g)] + [s.buffer(w / 2 + t, 2) for s, w in S]
        return g.difference(unary_union(K)) if K else g

    def isos(self, i: int, g: BaseGeometry, t: float) -> BaseGeometry:
        S = [s for n in self.dendro_s.query(g) for k, s, _ in [self.S[n]] if k > i]
        K = [union_all(self._pano(i, g), grid_size=1e-6).buffer(-t, join_style="mitre")] + [
            s.buffer(t / 2, cap_style="flat") for s in S
        ]
        return g.difference(unary_union(K))


@dataclass
class _Zitoumeno:
    """Ένα στοιχείο του φύλλου στις συντεταγμένες του DWG."""

    onoma: str
    kleidi: tuple[Any, ...]  # χώρος, layer, όψη
    sigoura: BaseGeometry
    isos: BaseGeometry


def _sto_dwg(g: BaseGeometry, pinakas: tuple[float, float, float]) -> BaseGeometry:
    k, x, y = pinakas
    return affine_transform(g, [k, 0, 0, -k, x, y])


def _onoma(i: int, q: dict[str, Any]) -> str:
    x, y = (q["x"], q["y"]) if q["e"] != "poly" else q["R"][0][0]
    return f"στοιχείο {i} ({q['l']}) στο ({x:.1f}, {y:.1f}) του φύλλου"


def _zitoumena(j: dict[str, Any], thesi: Thesi, orata: _Orata) -> tuple[list[_Zitoumeno], list[_Zitoumeno]]:
    """(γραμμές, γεμίσματα) του φύλλου. Οι γραμμές διαγράμμισης ελέγχονται χωριστά, απέναντι στο μοτίβο."""
    grammes: list[_Zitoumeno] = []
    gemata: list[_Zitoumeno] = []
    prota: dict[int, int] = {}
    for i, q in enumerate(j["stoixeia"]):
        m = j["simasies"][q["s"]] if q["s"] is not None else None
        prota.setdefault(q["s"], i) if m is not None else None
        yliko = m is not None and m["e"] == "yliko"
        if q["e"] not in ("poly", "kyklos") or (m is not None and not yliko):
            continue
        if q.get("maska_tou") is not None or einai_svistra(q):
            continue
        seira = prota[q["s"]] if yliko else i
        P = thesi.pinakas(q)
        t, xoros, onoma = ANOXI / P[0], xoros_tou(q), _onoma(i, q)
        kyklos = q["e"] == "kyklos"
        gemato = q["fill"] != "none" and not einai_lefko(q["fill"])
        if gemato:
            g = (
                Point(q["x"], q["y"]).buffer(q["r"], 64)
                if kyklos
                else evenodd([Polygon(r) for r in q["R"] if len(r) > 2])
            )
            sig, iso = orata.sigoura(seira, g, t), orata.isos(seira, g, t)
            iso = g if kyklos and iso.area > 0.005 * g.area else iso  # ο κύκλος γράφεται ολόκληρος
            kleidi = (xoros, q["l"], xroma_fyllou(q["fill"]))
            gemata.append(_Zitoumeno(onoma, kleidi, _sto_dwg(sig, P), _sto_dwg(iso, P)))
        diagrammisi = yliko and not kyklos and not q["kleisto"] and not q.get("kyma")
        if diagrammisi or not (q["pen"] or (kyklos and gemato)):
            continue
        L: list[BaseGeometry]
        if kyklos:
            L = [Point(q["x"], q["y"]).buffer(q["r"], 64).exterior]
        else:
            L = [LineString([*r, r[0]] if q["kleisto"] else r) for r in q["R"] if len(r) > 1]
        opsi_: Any = (xroma_fyllou(q["col"] if q["pen"] else q["fill"]),)
        if q["pen"]:
            opsi_ = (*opsi_, _pachos(float(q["pen"])), _pavles(q.get("dash"), P[0]))
        for g in L:
            sig, iso = orata.sigoura(seira, g, t), orata.isos(seira, g, t)
            iso = g if kyklos and iso.length > 0.005 * g.length else iso
            grammes.append(_Zitoumeno(onoma, (xoros, q["l"], opsi_), _sto_dwg(sig, P), _sto_dwg(iso, P)))
    return grammes, gemata


def _komm(g: BaseGeometry, orio: float) -> float:
    """Συνολικό μήκος των κομματιών που είναι μεγαλύτερα από το όριο."""
    return float(sum(q.length for q in getattr(g, "geoms", [g]) if q.length > orio))


def _xoris(g: BaseGeometry, dendro: STRtree, G: list[BaseGeometry], anoxi: float) -> BaseGeometry:
    konta = [G[n].buffer(anoxi) for n in dendro.query(g.buffer(anoxi * 2))]
    return g.difference(unary_union(konta)) if konta else g


def _sygkrine(Z: list[_Zitoumeno], D: list[tuple[tuple[Any, ...], BaseGeometry, str]], ti: str) -> Iterator[str]:
    """`Z` του φύλλου απέναντι σε `D` του DWG (κλειδί, σχήμα, όνομα), και αντίστροφα."""
    grammi = ti == "γραμμή"

    def menei(g: BaseGeometry) -> bool:
        return _komm(g, KOMMATI) > 0 if grammi else not g.buffer(-ANOXI).is_empty

    def tairiazei(z: tuple[Any, ...], k: tuple[Any, ...]) -> bool:
        if z[:2] != k[:2]:
            return False
        return bool(z[2] == k[2][: len(z[2])]) if grammi else bool(z[2] == k[2])

    dwg: dict[tuple[Any, ...], list[BaseGeometry]] = defaultdict(list)
    ana_layer: dict[tuple[Any, ...], list[BaseGeometry]] = defaultdict(list)
    for k, g, _ in D:
        dwg[k].append(g)
        ana_layer[k[:2]].append(g)
    dendra = {k: STRtree(G) for k, G in dwg.items()}
    dendra_l = {k: STRtree(G) for k, G in ana_layer.items()}
    leipoun: list[str] = []
    alli_opsi: list[str] = []
    for z in Z:
        g = z.sigoura
        if g.is_empty:
            continue
        for k in dwg:
            if tairiazei(z.kleidi, k):
                g = _xoris(g, dendra[k], dwg[k], ANOXI)
        if not menei(g):
            continue
        k2 = z.kleidi[:2]
        allou = k2 in dendra_l and not menei(_xoris(g, dendra_l[k2], ana_layer[k2], ANOXI))
        (alli_opsi if allou else leipoun).append(z.onoma)
    kleidia = {z.kleidi for z in Z}
    fyllo = {k: [z.isos for z in Z if z.kleidi == k and not z.isos.is_empty] for k in kleidia}
    dendra_f = {k: STRtree(G) for k, G in fyllo.items()}
    perissevoun = []
    for k, g, onoma in D:
        for kz in kleidia:
            if tairiazei(kz, k):
                g = _xoris(g, dendra_f[kz], fyllo[kz], ANOXI)
        if menei(g):
            perissevoun.append(onoma)
    for minyma, L in (
        (f"{ti} του φύλλου λείπει ή είναι αλλού", leipoun),
        (f"{ti} με άλλο χρώμα, πάχος ή παύλες", alli_opsi),
        (f"{ti} του DWG δεν φαίνεται στο φύλλο", perissevoun),
    ):
        if L:
            yield f"{minyma}: {len(L)}, π.χ. {'; '.join(L[:3])}"


def _grammes_dwg(d: Drawing) -> list[tuple[tuple[Any, ...], BaseGeometry, str]]:
    """LINE, LWPOLYLINE και CIRCLE. Τα όρια των γεμισμάτων που δεν είναι γραμμές του φύλλου δεν μετρούν ως γραμμές."""
    oria = {h for _, e in ontotites(d) if e.dxftype() == "HATCH" for p in e.paths for h in p.source_boundary_objects}  # type: ignore[attr-defined]
    R: list[tuple[tuple[Any, ...], BaseGeometry, str]] = []
    for xoros, e0 in ontotites(d):
        e: Any = e0
        t = e.dxftype()
        g: BaseGeometry
        if t == "LINE":
            g = LineString([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)])
        elif t == "LWPOLYLINE":
            v = [(p[0], p[1]) for p in e.get_points("xy")]
            g = LineString([*v, v[0]] if e.closed else v)
        elif t == "CIRCLE":
            g = Point(e.dxf.center.x, e.dxf.center.y).buffer(e.dxf.radius, 64).exterior
        else:
            continue
        o: Opsi = opsi(d, e)
        if e.dxf.handle in oria and o[1] == 0:
            continue
        x, y = g.coords[0]
        R.append(((xoros, e.dxf.layer, o), g, f"{t} {e.dxf.layer} στο ({x:.1f}, {y:.1f})"))
    return R


def _einai_motivo(h: Any) -> bool:
    return h.pattern is not None and bool(h.pattern.lines)


def _gemata_dwg(d: Drawing) -> list[tuple[tuple[Any, ...], BaseGeometry, str]]:
    R = []
    for xoros, h in ontotites(d):
        if h.dxftype() == "HATCH" and not _einai_motivo(h) and not xoros.startswith("block SYMVOLO"):
            g = perioxi(h)
            x, y = g.bounds[:2] if not g.is_empty else (0.0, 0.0)
            R.append(((xoros, h.dxf.layer, xroma(d, h)), g, f"HATCH {h.dxf.layer} στο ({x:.1f}, {y:.1f})"))
    return R


# ---- διαγραμμίσεις ---------------------------------------------------------------------------------------------------
def oikogeneia(gonia: float, vima: float, *pavles: tuple[float, ...]) -> tuple[Any, ...]:
    """Όσα ξεχωρίζουν ένα μοτίβο: γωνία, απόσταση γραμμών, και οι παύλες κάθε οικογένειας."""
    g = round(gonia % 180, 2) % 180
    return g, round(vima, 2), tuple(sorted(tuple(round(v, 2) for v in p) for p in pavles))


def _tou_motivou(h: Any) -> tuple[Any, ...]:
    F = h.pattern.lines
    a = math.radians(F[0].angle)
    vima = abs(-F[0].offset.x * math.sin(a) + F[0].offset.y * math.cos(a))
    if any(abs((f.angle - F[0].angle + 90) % 180 - 90) > 0.01 or f.offset.distance(F[0].offset) > 0.01 for f in F):
        return ("ανάμικτο",)
    return oikogeneia(F[0].angle, vima, *(tuple(abs(v) for v in f.dash_length_items) for f in F))


def _motiva(j: dict[str, Any], d: Drawing, thesi: Thesi, orata: _Orata) -> Iterator[str]:
    """Κάθε διαγράμμιση του φύλλου γεμίζει όλο το υλικό της, με το δικό της βήμα, γωνία και παύλες, και καμία άλλη."""
    Z: list[_Zitoumeno] = []
    prota: dict[int, int] = {}
    for i, q in enumerate(j["stoixeia"]):
        if q["s"] is not None:
            prota.setdefault(q["s"], i)
    for s, i in prota.items():
        m = j["simasies"][s]
        if m["e"] != "yliko":
            continue
        P = thesi.pinakas(m)
        g = evenodd([Polygon(r) for r in m["R"] if len(r) > 2])
        sig, iso = (_sto_dwg(f(i, g, ANOXI / P[0]), P) for f in (orata.sigoura, orata.isos))
        for f in m["diagrammiseis"]:
            F = [_pavles(f["dash"], P[0]), *([_pavles(f["enal"], P[0])] if f["enal"] else [])]
            o = oikogeneia(float(f["gonia"]), float(f["vima"]) * P[0] * len(F), *F)
            opsi_ = (o, xroma_fyllou(f["col"]), _pachos(float(f["pen"])))
            Z.append(_Zitoumeno(f"«{m['onoma']}»", (xoros_tou(m), m["l"], opsi_), sig, iso))
    D = []
    for xoros, h0 in ontotites(d):
        h: Any = h0
        if h.dxftype() == "HATCH" and _einai_motivo(h):
            g = perioxi(h)
            opsi_ = (_tou_motivou(h), xroma(d, h), opsi(d, h)[1])
            D.append(((xoros, h.dxf.layer, opsi_), g, f"{h.dxf.layer} στο ({g.bounds[0]:.1f}, {g.bounds[1]:.1f})"))
    yield from _sygkrine(Z, D, "διαγράμμιση")


# ---- κείμενα ---------------------------------------------------------------------------------------------------------
@dataclass
class Seira:
    """Μία σειρά κειμένου του DWG: η αρχή, η μέση ή το τέλος της, πάνω στη βάση των γραμμάτων."""

    t: str
    p: Simeio
    h: float
    rot: float
    xoros: str
    e: Any
    xroma: str = ""
    entono: bool = False


def _spase(t: str, h: float, entono: bool, platos: float) -> list[str]:
    """Οι σειρές μιας παραγράφου σε στήλη με αυτό το πλάτος, όπως τις αλλάζει το CAD."""
    if platos <= 0:
        return [t]
    R, seira = [], ""
    for k in re.findall(r"\s+|[^\s\-–/]*[\-–/]|[^\s\-–/]+", t):
        if seira.strip() and not k.isspace() and platos_keimenou(seira + k, h, entono, GRAMMATA, PLATOS) > platos:
            R.append(seira)
            seira = ""
        seira += k
    return [*R, seira]


def _seires_mtext(d: Drawing, xoros: str, e: Any, k: float = 1.0) -> Iterator[Seira]:
    h, rot = float(e.dxf.char_height), float(e.get_rotation())
    entono = e.dxf.get("style", "").endswith("-B")
    dy = float(e.dxf.get("line_spacing_factor", 1.0)) * h * 5 / 3
    grammes = [s for p in e.plain_text().split("\n") for s in _spase(p, h, entono, float(e.dxf.get("width", 0.0)))]
    kato = (math.sin(math.radians(rot)), -math.cos(math.radians(rot)))
    # πάνω, μέση ή κάτω από το σημείο εισαγωγής, ως τη βάση της πρώτης σειράς
    arxi = {0: h, 1: h / 2 - (len(grammes) - 1) * dy / 2, 2: -(len(grammes) - 1) * dy}[
        (e.dxf.attachment_point - 1) // 3
    ]
    for n, t in enumerate(grammes):
        s = arxi + n * dy
        p = (e.dxf.insert.x + kato[0] * s, e.dxf.insert.y + kato[1] * s)
        if kathara(t):
            yield Seira(kathara(t), p, h, rot, xoros, e, xroma(d, e), entono)


def _seires(d: Drawing) -> tuple[list[Seira], dict[str, list[Seira]]]:
    """(σειρές των MTEXT και των πεδίων, handle διάστασης → σειρές που δείχνει)."""
    R: list[Seira] = []
    diastaseis: dict[str, list[Seira]] = {}
    for xoros, e0 in ontotites(d):
        e: Any = e0
        t = e.dxftype()
        if t == "MTEXT":
            R += _seires_mtext(d, xoros, e)
        elif t == "ATTRIB" and kathara(e.dxf.text):
            a = e.get_placement()[1]
            entono = e.dxf.get("style", "").endswith("-B")
            rot = float(e.dxf.get("rotation", 0.0))
            R.append(Seira(kathara(e.dxf.text), (a.x, a.y), float(e.dxf.height), rot, xoros, e, xroma(d, e), entono))
        elif t == "DIMENSION":
            K = [q for q in e.get_geometry_block() or () if q.dxftype() == "MTEXT"]
            diastaseis[e.dxf.handle] = [s for q in K for s in _seires_mtext(d, xoros, q)]
    return R, diastaseis


def _idio_rot(a: float, b: float) -> bool:
    return abs((a - b + 180) % 360 - 180) < 0.1


def _keimena(j: dict[str, Any], d: Drawing, thesi: Thesi, orata: _Orata) -> Iterator[str]:
    """Κάθε σειρά του φύλλου στη θέση, στη στροφή και στο μέγεθός της. Και καμία άλλη."""
    R, tis_diastasis = _seires(d)
    ana: dict[str, list[Seira]] = defaultdict(list)
    for x in R:
        ana[x.t].append(x)
    brethikan: set[int] = set()

    def vres(L: Iterable[Seira], p: Simeio, h: float, rot: float, anoxi: float) -> Seira | None:
        K = [s for s in L if math.dist(s.p, p) <= anoxi * h and abs(s.h - h) <= 0.01 * h and _idio_rot(s.rot, rot)]
        return min(K, key=lambda s: math.dist(s.p, p), default=None)

    zeygi, xamenes = _diastaseis_dwg(j, d, thesi)
    if xamenes:
        yield f"διάσταση του φύλλου λείπει ή είναι αλλού: {len(xamenes)}, π.χ. {'; '.join(xamenes[:3])}"
    leipoun: list[str] = []
    alla: list[str] = []
    s: Seira | None
    for i, q in enumerate(j["stoixeia"]):
        t = kathara(q["t"]) if q["e"] == "text" else ""
        m = j["simasies"][q["s"]] if q["s"] is not None else None
        if not t or (m is not None and m["e"] == "etiketa"):
            continue
        k, h = thesi.pinakas(q)[0], float(q["h"])
        p, rot = thesi(q, (q["x"], q["y"])), -float(q["rot"])
        if xoros_tou(q) != "Model":  # τα πεδία της πινακίδας είναι στο Model, πάνω στο block
            sto_block = vres(ana[t], p, h, rot, 0.05)
            K, (x0, y0) = thesi.K, thesi.gonia
            s = sto_block or vres(ana[t], (x0 + K * p[0], y0 + K * p[1]), h * K, rot, 0.05)
        else:
            s = vres(ana[t], p, h * k, rot, 0.05)
        if s is None and m is not None:
            # στις διαστάσεις το CAD μετρά τη μέση των γραμμάτων, και ο αριθμός ακολουθεί τα σημεία της
            s = vres([x for x in tis_diastasis.get(zeygi.get(q["s"], ""), ()) if x.t == t], p, h * k, rot, 1.2)
            if s is not None:
                brethikan.add(id(s))
                continue
        if s is None:
            g = Polygon(kouti_grammaton(q, GRAMMATA, PLATOS))
            if m is None and orata.sigoura(i, g, ANOXI / k).area < 0.05 * g.area:
                continue  # το σκεπάζει άλλο σχήμα του φύλλου
            leipoun.append(f"«{t}»")
            continue
        brethikan.add(id(s))
        if s.e.dxf.layer != q["l"] or s.xroma != xroma_fyllou(q["col"]) or s.entono != bool(q["bold"]):
            alla.append(f"«{t}»")
    perissevoun = [s.t for L in (R, *tis_diastasis.values()) for s in L if id(s) not in brethikan]
    if leipoun:
        yield f"κείμενα: {len(leipoun)} λείπουν ή δεν είναι στη θέση τους: {', '.join(leipoun[:5])}"
    if alla:
        yield f"κείμενα με άλλο layer, χρώμα ή πάχος γραμμάτων: {', '.join(alla[:5])}"
    if perissevoun:
        yield f"κείμενα του DWG που δεν είναι στο φύλλο: {', '.join(f'«{t}»' for t in perissevoun[:5])}"


# ---- διαστάσεις ------------------------------------------------------------------------------------------------------
def _diastaseis_dwg(j: dict[str, Any], d: Drawing, thesi: Thesi) -> tuple[dict[int, str], list[str]]:
    """(διάσταση του φύλλου → handle της DIMENSION στην ίδια θέση, όσες δεν βρέθηκαν)."""
    dwg: list[Any] = [e for _, e in ontotites(d) if e.dxftype() == "DIMENSION"]
    zeygi: dict[int, str] = {}
    xamenes: list[str] = []
    for s, m in enumerate(j["simasies"]):
        if m["e"] != "diastasi":
            continue
        a, b = thesi(m, m["a"]), thesi(m, m["b"])
        le = math.dist(a, b)
        u = ((b[0] - a[0]) / le, (b[1] - a[1]) / le)
        n = (-u[1], u[0])
        # το off είναι προς το (dy, −dx) του φύλλου, που με το y προς τα πάνω είναι το n
        grammi = a[0] * n[0] + a[1] * n[1] + m["off"] * thesi.pinakas(m)[0]
        akra = sorted(p[0] * u[0] + p[1] * u[1] for p in (a, b))
        K = []
        for e in dwg:
            r = math.radians(e.dxf.angle)
            P = [e.dxf.defpoint2, e.dxf.defpoint3]
            apo = max(abs(x - y) for x, y in zip(akra, sorted(p.x * u[0] + p.y * u[1] for p in P), strict=True))
            pano = abs(e.dxf.defpoint.x * n[0] + e.dxf.defpoint.y * n[1] - grammi)
            idia = abs(math.cos(r) * n[0] + math.sin(r) * n[1]) < 1e-3 and e.dxf.layer == m["l"]
            if idia and pano <= ANOXI * 2 and apo <= ANOXI_DIASTASIS and e.dxf.handle not in zeygi.values():
                K.append((apo, e.dxf.handle))
        if K:
            zeygi[s] = min(K)[1]
        else:
            xamenes.append(f"«{m['arithmoi'][0]['t']}»" if m["arithmoi"] else f"{le:.0f} mm χωρίς αριθμό")
    return zeygi, xamenes


# ---- ετικέτες --------------------------------------------------------------------------------------------------------
def _etiketes(j: dict[str, Any], d: Drawing, thesi: Thesi, apo_cad: bool) -> Iterator[str]:
    """Κάθε ετικέτα δείχνει ό,τι και στο φύλλο, και κάθε σειρά της είναι εκεί που είναι στο φύλλο. Το CAD αποθηκεύει
    μαζί με τον οδηγό και πώς τον ζωγράφισε (proxy graphic): αυτό φαίνεται στην οθόνη, όχι τα πεδία του."""
    odigoi: list[Any] = [e for _, e in ontotites(d) if e.dxftype() == "MULTILEADER"]
    M = [m for m in j["simasies"] if m["e"] == "etiketa"]
    if len(odigoi) != len(M):
        yield f"ετικέτες: {len(M)} στο φύλλο, {len(odigoi)} στο DWG"
    xoris = sum(not e.proxy_graphic for e in odigoi)
    if xoris and (apo_cad or xoris < len(odigoi)):
        yield f"οδηγοί: {xoris} χωρίς την εικόνα που αποθηκεύει το CAD: το αρχείο δεν πέρασε από CAD"
    grammena: dict[int, list[Seira]] = {}
    for e in odigoi:
        T = ProxyGraphic(e.proxy_graphic, d).virtual_entities() if e.proxy_graphic else ()
        grammena[id(e)] = [
            Seira(kathara(x.dxf.text), (x.dxf.insert.x, x.dxf.insert.y), x.dxf.height, x.dxf.rotation, "Model", e)
            for x in T
            if x.dxftype() == "TEXT" and kathara(x.dxf.text)
        ]
    eleftheroi, xamenes, xalia = list(odigoi), [], []
    for m in M:
        k, h = thesi.pinakas(m)[0], float(m["h"])
        myti, seires = thesi(m, m["odigos"][-1]), [kathara(t) for t in m["grammes"]]
        e = next((e for e in eleftheroi if _deixnei(e, myti) and _grammes_odigou(e) == seires), None)
        if e is None or e.dxf.layer != m["l"]:
            xamenes.append(f"«{' '.join(seires)}»")
            continue
        eleftheroi.remove(e)
        for i, t in enumerate(seires):
            if not t or not grammena[id(e)]:
                continue
            x, y = thesi(m, (m["x"], m["y"] + i * (m["vima"] or 0)))
            platos = platos_keimenou(t, h, False, GRAMMATA, PLATOS) * k
            anoxi = 0.35 * h * k + (0.03 * platos if m["anchor"] == "end" else 0.0)
            arxi = x - platos if m["anchor"] == "end" else x
            if not any(
                s.t == t
                and abs(s.p[1] - y) <= 0.15 * h * k
                and abs(s.p[0] - arxi) <= anoxi
                and abs(s.h - h * k) <= 0.01 * h * k
                for s in grammena[id(e)]
            ):
                xalia.append(f"«{t}»")
    if xamenes:
        yield f"ετικέτα του φύλλου λείπει, γράφει ή δείχνει αλλού: {len(xamenes)}, π.χ. {', '.join(xamenes[:3])}"
    if xalia:
        yield f"ετικέτες: {len(xalia)} σειρές δεν είναι στη θέση τους στην οθόνη: {', '.join(xalia[:3])}"


def _deixnei(e: Any, p: Simeio) -> bool:
    return any(math.dist((v.x, v.y), p) <= ANOXI for m in e.context.leaders for g in m.lines for v in g.vertices)


def _grammes_odigou(e: Any) -> list[str]:
    return (
        [kathara(t) for t in str(plain_mtext(e.context.mtext.default_content)).split("\n")] if e.context.mtext else []
    )


# ---- blocks ----------------------------------------------------------------------------------------------------------
def _blocks(j: dict[str, Any], d: Drawing, thesi: Thesi) -> Iterator[str]:
    """Η πινακίδα και το υπόμνημα στη γωνία του φύλλου, και κάθε εικόνα μέσα στο κουτί της."""
    ola: list[tuple[str, Any]] = [(x, e) for x, e in ontotites(d) if e.dxftype() == "INSERT"]
    for onoma in sorted({xoros_tou(q) for q in j["stoixeia"]} - {"Model"}):
        E = [e for x, e in ola if x == "Model" and f"block {e.dxf.name}" == onoma]
        sosta = [
            e
            for e in E
            if math.dist((e.dxf.insert.x, e.dxf.insert.y), thesi.gonia) <= ANOXI
            and all(abs(e.dxf.get(a, 1.0) - thesi.K) < 1e-6 for a in ("xscale", "yscale"))
            and not e.dxf.get("rotation", 0.0)
        ]
        if len(E) != 1 or len(sosta) != 1:
            yield f"{onoma}: δεν είναι μία φορά στη γωνία του φύλλου, στην κλίμακά του"
    symvola = [(x, e) for x, e in ola if e.dxf.name.startswith("SYMVOLO_")]
    eikones = [q for q in j["stoixeia"] if q["e"] == "eikona"]
    for q in eikones:
        (x0, y1), (x1, y0) = thesi(q, (q["x"], q["y"])), thesi(q, (q["x"] + q["w"], q["y"] + q["h"]))
        for x, e in symvola:
            b = bbox.extents(e.virtual_entities())
            if x != xoros_tou(q) or e.dxf.layer != q["l"] or not b.has_data:
                continue
            t = 0.02 * max(x1 - x0, y1 - y0)
            mesa = x0 - t <= b.extmin.x and y0 - t <= b.extmin.y and b.extmax.x <= x1 + t and b.extmax.y <= y1 + t
            if mesa and (b.size.x >= 0.5 * (x1 - x0) or b.size.y >= 0.5 * (y1 - y0)):
                symvola.remove((x, e))
                break
        else:
            yield f"εικόνα {q['arxeio']}: λείπει ή δεν είναι στο κουτί της"
    if symvola:
        yield f"εικόνες που δεν είναι στο φύλλο: {', '.join(sorted(e.dxf.name for _, e in symvola))}"


def sygkrisi(j: dict[str, Any], d: Drawing, thesi: Thesi, apo_cad: bool = False) -> list[str]:
    """Οι διαφορές του DWG από το φύλλο. `apo_cad`: το αρχείο πρέπει να το έχει γράψει CAD."""
    orata = _Orata(j)
    grammes, gemata = _zitoumena(j, thesi, orata)
    return [
        *_sygkrine(grammes, _grammes_dwg(d), "γραμμή"),
        *_sygkrine(gemata, _gemata_dwg(d), "γέμισμα"),
        *_motiva(j, d, thesi, orata),
        *_keimena(j, d, thesi, orata),
        *_etiketes(j, d, thesi, apo_cad),
        *_blocks(j, d, thesi),
    ]


# ---- το DXF που δόθηκε απέναντι σε αυτό που γύρισε -------------------------------------------------------------------
def _noumera(d: Drawing, e: Any) -> tuple[Any, ...]:
    """Θέση, σχήμα και όψη μιας οντότητας, σε αριθμούς που συγκρίνονται ένας προς έναν."""
    t = e.dxftype()
    if t == "LINE":
        return (*e.dxf.start.xyz[:2], *e.dxf.end.xyz[:2], *opsi(d, e)[:2], *opsi(d, e)[2])
    if t == "LWPOLYLINE":
        return (*(v for p in e.get_points("xyb") for v in p), bool(e.closed), *opsi(d, e)[:2], *opsi(d, e)[2])
    if t == "CIRCLE":
        return (e.dxf.center.x, e.dxf.center.y, e.dxf.radius, *opsi(d, e)[:2], *opsi(d, e)[2])
    if t == "HATCH":
        g = perioxi(e)
        f = [str(_tou_motivou(e))] if _einai_motivo(e) else []
        return (*(g.bounds or (0.0,) * 4), math.sqrt(g.area), xroma(d, e), *f)
    if t == "MTEXT":
        x = e.dxf
        dy = x.get("line_spacing_factor", 1.0) if "\n" in e.plain_text() or x.get("width", 0.0) else 1.0
        return (
            x.insert.x,
            x.insert.y,
            x.char_height,
            e.get_rotation() % 360,
            x.get("width", 0.0),
            dy,
            x.attachment_point,
        )
    if t in ("ATTRIB", "ATTDEF"):
        p = e.get_placement()
        return (p[1].x, p[1].y, str(p[0]), e.dxf.height, e.dxf.get("rotation", 0.0), e.dxf.tag)
    if t == "INSERT":
        x = e.dxf
        return (x.insert.x, x.insert.y, x.get("xscale", 1.0), x.get("yscale", 1.0), x.get("rotation", 0.0), x.name)
    if t == "DIMENSION":
        return tuple(v for a in ("defpoint", "defpoint2", "defpoint3") for v in e.dxf.get(a).xyz[:2])
    if t == "MULTILEADER":
        c = e.context
        return tuple(v for m in c.leaders for g in m.lines for p in g.vertices for v in p.xyz[:2])
    if t == "VIEWPORT":
        x = e.dxf
        return (*x.center.xyz[:2], x.width, x.height, x.view_center_point.x, x.view_center_point.y, x.view_height)
    return ()


def _idia(a: tuple[Any, ...], b: tuple[Any, ...]) -> bool:
    return len(a) == len(b) and all(
        abs(x - y) <= 0.02 if isinstance(x, float | int) and isinstance(y, float | int) else x == y
        for x, y in zip(a, b, strict=True)
    )


def ana_ontotita(dothike: Drawing, dwg: Drawing) -> Iterator[str]:
    """Κάθε οντότητα του DXF που δόθηκε απέναντι στην ίδια του DWG. Το CAD κρατά τα handles."""
    A, B = ({(x, e.dxf.handle): e for x, e in ontotites(d)} for d in (dothike, dwg))
    allaxan: dict[str, list[str]] = defaultdict(list)
    for k, a in A.items():
        b = B.get(k)
        if b is None or a.dxftype() != b.dxftype():
            continue
        if a.dxf.layer != b.dxf.layer or not _idia(_noumera(dothike, a), _noumera(dwg, b)):
            allaxan[f"{k[0]} / {a.dxftype()} / {a.dxf.layer}"].append(k[1])
    xathikan = Counter(e.dxftype() for k, e in A.items() if k not in B)
    if xathikan:
        yield f"οντότητες που δόθηκαν και δεν γύρισαν: {dict(sorted(xathikan.items()))}"
    for t, H in sorted(allaxan.items()):
        yield f"{t}: {len(H)} άλλαξαν θέση, σχήμα ή όψη μετά το DWG (handle {', '.join(H[:3])})"
