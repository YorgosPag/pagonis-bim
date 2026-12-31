"""Σύγκριση κάτοψης DWG (DXF) με το μοντέλο IFC ανά όροφο (ΣΥΜΦ-01, #251).

1. Τοίχοι / ανοίγματα / φέροντα: γραμμοσκιάσεις A-WALL-PATT ∪ S-COLS-PATT του DWG απέναντι στο «στερεό» του
   μοντέλου, δηλαδή ό,τι κόβεται ΚΑΙ στο +1,10 ΚΑΙ στο +1,70 (κενό σε ένα από τα δύο = άνοιγμα). Λωρίδες κάτω από
   ~2 εκ. σβήνονται (ανοχή), κομμάτια κάτω από 40 τ.εκ. αγνοούνται· τα κομμάτια ομαδοποιούνται (γειτονικά, ή
   παράλληλες λωρίδες DWG/μοντέλου = μετατοπισμένος τοίχος) και χαρακτηρίζονται φέρων / άνοιγμα / τοίχος.
2. Εμβαδά ΝΟΚ και στις δύο πλευρές: ημιυπαίθριοι (35 %), έρκερ, εξώστες / περίγραμμα πλάκας, κλιμακοστάσιο.
   Με τον αλγόριθμο του γραφείου (`nok_grafeiou.py`, ΣΥΜΦ-02) όταν δίνεται· αλλιώς ο απλός υπολογισμός του `nok.py`.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import LineString, box

from . import dxf as dxfmod
from . import nok
from .geometria import MITRE, anoigma, apokopi, enosi, kommatia, orthogonio, stroggylo, zoni
from .ifc import ModeloIfc, Stoixeio

ANOXI = 0.0101  # «άνοιγμα» που σβήνει λωρίδες κάτω από ~2 εκ.
ELAX_KOMMATI = 0.004
APOSTASI_OMADAS = 0.06
OMADA_PARALLILON = 2.0
LEPTO_EXOTERIKO = 0.125
ORIO_KATIGORIAS = 0.35

KAT_FERON = "Φέρων (κολόνα/τοιχίο)"
KAT_ANOIGMA = "Άνοιγμα (πόρτα/παράθυρο)"
KAT_TOIXOS = "Τοίχος"
KAT_IMIYPAITHRIOS = "Ημιυπαίθριος (ΝΟΚ 35%)"
KAT_ERKER = "Έρκερ"
KAT_EXOSTIS = "Εξώστης / περίγραμμα πλάκας"
KAT_KLIMAKOSTASIO = "Κλιμακοστάσιο (κοινόχρηστο, εκτός δόμησης ως 30 τ.μ.)"


def onoma_orofou(n: int) -> str:
    return "Ισόγειο" if n == 0 else (f"{n}ος" if n > 0 else f"{n}")


@dataclass
class Orofos:
    """Ένας όροφος: αριθμός, όροφος IFC (όνομα, στάθμη), κάτοψη DXF."""

    n: int
    ifc_onoma: str
    z: float
    z_epomenou: float
    katopsi: dxfmod.KatopsiDxf


@dataclass
class Diafora:
    """Μία διαφορά που βρήκε το τρέξιμο (χωρίς κωδικό: τον δίνει το μητρώο)."""

    eidos: str
    orofoi_n: list[int]
    katigoria: str
    dwg: str
    montelo: str
    megethos: str
    g: Any
    gid: list[dict[str, Any]] = field(default_factory=list)
    proteraiotita: int = 2

    def dict(self) -> dict[str, Any]:
        c = self.g.centroid if not self.g.is_empty else None
        return {
            "orofoi": [onoma_orofou(n) for n in self.orofoi_n],
            "orofoi_n": list(self.orofoi_n),
            "katigoria": self.katigoria,
            "dwg": self.dwg,
            "montelo": self.montelo,
            "megethos": self.megethos,
            "x": stroggylo(c.x) if c is not None else None,
            "y": stroggylo(c.y) if c is not None else None,
            "zoni": zoni(self.g) if not self.g.is_empty else None,
            "gid": self.gid,
            "proteraiotita": self.proteraiotita,
        }


@dataclass
class OrofosSygkrisis:
    """Τα ενδιάμεσα ενός ορόφου (για τις εικόνες και τα σύνολα)."""

    n: int
    DW: Any
    MW: Any
    OPN: Any
    grammes_dwg: list[Any]
    plaka_m: Any
    nok_d: nok.Nok
    nok_m: nok.Nok


@dataclass
class Kommati:
    eidos: str  # "D" μόνο στο DWG, "M" μόνο στο μοντέλο
    g: Any
    mikos: float
    platos: float
    gonia: float


def _mt(x: float) -> str:
    return f"{x:.2f}"


def _ypsos_ok(st: Stoixeio, z0: float, z1: float) -> bool:
    return st.zmax > z0 and st.zmin < z1


def _dwg(o: Orofos, orio: Any) -> dict[str, Any]:
    k = o.katopsi
    dw = enosi(g for s in dxfmod.STROSEIS_TOIXON for g in k.gemismata.get(s, []))
    dc = enosi(k.gemismata.get(dxfmod.STROSI_KOLONON, []))
    opn_l = [LineString(t) for s in dxfmod.STROSEIS_ANOIGMATON for t in k.grammes.get(s, [])]
    exo_l = [LineString(t) for s in dxfmod.STROSEIS_EXOSTON for t in k.grammes.get(s, [])]
    sk_l = [LineString(t) for s in dxfmod.STROSEIS_SKALAS for t in k.grammes.get(s, [])]
    skala = enosi(
        enosi(x for x in sk_l if x.intersects(b)).convex_hull
        for b in kommatia(enosi(x.buffer(0.12) for x in sk_l))
        if b.area >= 0.6
    )
    return {
        "DW": apokopi(dw.buffer(0), orio),
        "DC": apokopi(dc, orio),
        "OPN": apokopi(enosi(x.buffer(0.03) for x in opn_l), orio),
        "exostes": [x for x in exo_l if orio is None or x.intersects(orio)],
        "skala": apokopi(skala, orio),
        "grammes": [x for x in opn_l + exo_l if orio is None or x.intersects(orio)],
    }


def _montelo(m: ModeloIfc, o: Orofos, orio: Any) -> dict[str, Any]:
    tx = [(st, st.tomes.get((o.ifc_onoma, "H")), st.tomes.get((o.ifc_onoma, "U"))) for st in m.toixoi]
    tx = [t for t in tx if t[1] is not None]
    mh = apokopi(enosi(t[1] for t in tx), orio)
    mu = apokopi(enosi(t[2] for t in tx), orio)
    mc = apokopi(enosi(t[1] for t in tx if t[0].klasi == "IfcColumn" or t[0].typos == "SHEAR"), orio)
    kouf = [st for st in m.koufomata if _ypsos_ok(st, o.z + 0.2, o.z + 2.2)]
    mop = apokopi(enosi(box(*st.bbox).buffer(0.05, join_style=MITRE) for st in kouf), orio)
    plaka = apokopi(enosi(st.kato for st in m.plakes if st.kato is not None and abs(st.zmax - o.z) <= 0.45), orio)
    stegasi = apokopi(
        enosi(
            st.kato for st in m.plakes if st.kato is not None and st.zmin > o.z + 1.8 and st.zmax <= o.z_epomenou + 0.45
        ),
        orio,
    )
    skala = apokopi(
        enosi(st.kato for st in m.skales if st.kato is not None and _ypsos_ok(st, o.z + 0.1, o.z + 2.0)), orio
    )
    return {
        "MH": mh,
        "MW": mh.intersection(mu.buffer(0.001)).buffer(0),
        "MC": mc,
        "MOP": mop,
        "plaka": plaka,
        "stegasi": stegasi,
        "skala": skala,
        "toixoi": [(t[0], t[1]) for t in tx],
    }


def _gid(toixoi: list[tuple[Stoixeio, Any]], g: Any, eidos: str) -> list[dict[str, Any]]:
    if eidos == "M":
        vrethikan = [st for st, h in toixoi if h.intersection(g.buffer(0.005)).area > 0.002]
    else:
        vrethikan = [st for st, h in toixoi if h.distance(g) < 0.05]
        if not vrethikan:
            kontina = sorted(toixoi, key=lambda t: t[1].distance(g))[:2]
            vrethikan = [st for st, h in kontina if h.distance(g) < 1.6]
    idia: set[str] = set()
    res = []
    for st in sorted(vrethikan, key=lambda s: s.gid):
        if st.gid in idia:
            continue
        idia.add(st.gid)
        res.append(
            {
                "gid": st.gid,
                "klasi": st.klasi_typos,
                "onoma": st.onoma,
                "gonios_gid": st.gonios_gid,
                "gonios": st.gonios,
            }
        )
    return res[:8]


class _Enosi:
    """Ένωση–εύρεση (union-find) για τις ομάδες."""

    def __init__(self, n: int) -> None:
        self.p = list(range(n))

    def vres(self, i: int) -> int:
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def enose(self, i: int, j: int) -> None:
        a, b = self.vres(i), self.vres(j)
        if a != b:
            self.p[max(a, b)] = min(a, b)


def _omades(kom: list[Kommati]) -> list[list[Kommati]]:
    n = len(kom)
    u = _Enosi(n)
    for i in range(n):
        for j in range(i + 1, n):
            if kom[i].g.distance(kom[j].g) < APOSTASI_OMADAS:
                u.enose(i, j)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = kom[i], kom[j]
            if a.eidos == b.eidos or u.vres(i) == u.vres(j):
                continue
            if min(a.mikos, b.mikos) < 0.6 or a.mikos < 3 * a.platos or b.mikos < 3 * b.platos:
                continue
            dg = abs(a.gonia - b.gonia)
            if min(dg, 180 - dg) > 4 or a.g.distance(b.g) > OMADA_PARALLILON:
                continue
            ux, uy = math.cos(math.radians(a.gonia)), math.sin(math.radians(a.gonia))
            pa = [x * ux + y * uy for x, y in a.g.exterior.coords]
            pb = [x * ux + y * uy for x, y in b.g.exterior.coords]
            if min(max(pa), max(pb)) - max(min(pa), min(pb)) > 0.5 * min(a.mikos, b.mikos):
                u.enose(i, j)
    om: dict[int, list[Kommati]] = defaultdict(list)
    for i in range(n):
        om[u.vres(i)].append(kom[i])
    return [om[k] for k in sorted(om)]


def _opseis(g: Any, fakelos: Any) -> tuple[bool, list[str]]:
    """(εξωτερικός;, πλευρές όψης) με βάση το περίβλημα του μικτού του DWG."""
    if fakelos.is_empty:
        return True, []
    c = g.centroid
    # εξωτερικός: το μισό (τουλάχιστον) κοντά στο περίβλημα ή κέντρο έξω από αυτό·
    # όχι ένας εσωτερικός που απλώς το ακουμπά
    konta = g.intersection(fakelos.boundary.buffer(0.45)).area / max(g.area, 1e-9)
    exo = konta >= 0.5 or not fakelos.buffer(-0.3).contains(c)
    x0, y0, x1, y1 = fakelos.bounds
    pl = [s for s, d in (("Δ", c.x - x0), ("Α", x1 - c.x), ("Ν", c.y - y0), ("Β", y1 - c.y)) if d < 0.6]
    return exo, pl


@dataclass
class _Omada:
    n: int
    g: Any
    kom: list[Kommati]
    aD: float
    aM: float
    kat: str
    exo: bool
    pl: list[str]
    metatopisi: float | None


def _tomi_orofou(n: int, d: dict[str, Any], m: dict[str, Any], fakelos: Any) -> list[_Omada]:
    DW, MW = d["DW"], m["MW"]
    kom: list[Kommati] = []
    for eidos, g in (("D", anoigma(DW.difference(MW), ANOXI)), ("M", anoigma(MW.difference(DW), ANOXI))):
        for q in kommatia(g):
            if q.area < ELAX_KOMMATI:
                continue
            mikos, platos, gonia = orthogonio(q)
            kom.append(Kommati(eidos, q, mikos, platos, gonia))
    OPN = enosi([d["OPN"], m["MOP"]])
    kol = enosi([d["DC"].buffer(0.02), m["MC"].buffer(0.02)])
    res = []
    for ps in _omades(kom):
        g = enosi(p.g for p in ps)
        aD = sum(p.g.area for p in ps if p.eidos == "D")
        aM = sum(p.g.area for p in ps if p.eidos == "M")
        if aD + aM < 0.01:
            continue
        sto_anoigma = g.intersection(OPN).area / max(g.area, 1e-9)
        sti_kolona = g.intersection(kol).area / max(g.area, 1e-9)
        if sti_kolona > ORIO_KATIGORIAS:
            kat = KAT_FERON
        elif sto_anoigma > ORIO_KATIGORIAS:
            kat = KAT_ANOIGMA
        else:
            kat = KAT_TOIXOS
        Ds = [p for p in ps if p.eidos == "D" and p.mikos >= 0.6]
        Ms = [p for p in ps if p.eidos == "M" and p.mikos >= 0.6]
        met = None
        if Ds and Ms:
            a = max(Ds, key=lambda p: p.g.area)
            b = max(Ms, key=lambda p: p.g.area)
            nx, ny = -math.sin(math.radians(a.gonia)), math.cos(math.radians(a.gonia))
            ca, cb = a.g.centroid, b.g.centroid
            met = abs((ca.x - cb.x) * nx + (ca.y - cb.y) * ny)
        exo, pl = _opseis(g, fakelos)
        res.append(_Omada(n, g, ps, aD, aM, kat, exo, pl, met))
    return res


def _idia(a: _Omada, b: _Omada) -> bool:
    if a.kat != b.kat or (a.aD > 0) != (b.aD > 0) or (a.aM > 0) != (b.aM > 0):
        return False
    ga, gb = a.g.buffer(0.03), b.g.buffer(0.03)
    u = ga.union(gb).area
    return bool(u > 0 and ga.intersection(gb).area / u > 0.6)


def _katigoria_tomis(o: _Omada) -> str:
    if not o.exo:
        return f"{o.kat} — εσωτερικός"
    return f"{o.kat} — εξωτερικός" + (f" (όψη {','.join(o.pl)})" if o.pl else "")


def _perigrafi_tomis(o: _Omada) -> tuple[str, str, str]:
    mikos = max(p.mikos for p in o.kom)
    meg = f"μόνο DWG {_mt(o.aD)} τ.μ. · μόνο μοντέλο {_mt(o.aM)} τ.μ. · μέγιστο μήκος {_mt(mikos)} μ."
    if o.metatopisi is not None:
        meg += f" · μετατόπιση ~{round(o.metatopisi * 100)} εκ."
    lexi = {KAT_ANOIGMA: "το άνοιγμα", KAT_FERON: "το φέρον"}.get(o.kat, "ο τοίχος")
    if o.aD > 0 and o.aM > 0:
        dwg = "σε άλλη θέση/πλάτος"
        mont = f"{lexi} μετατοπισμένος/διαφορετικός" + (f" ~{_mt(o.metatopisi)} μ." if o.metatopisi is not None else "")
    elif o.aD > 0:
        dwg, mont = "υπάρχει", "λείπει"
    else:
        dwg, mont = "λείπει", "υπάρχει"
    return dwg, mont, meg


def _imiyp_keimeno(s: nok.Imiypaithrios | None) -> str:
    if s is None:
        return "δεν υπάρχει"
    apot = "περνά" if s.pernaei else "δεν περνά"
    extra = [f"με καφασωτό {_mt(s.kafasoto)} μ. του ανοιχτού"] if s.kafasoto > 0.05 else []
    extra += ["ενιαίος πάνω από χαμηλό τοιχάκι"] if s.eniaios else []
    return (
        f"{_mt(s.q.area)} τ.μ., περίγραμμα {_mt(s.perimetros)} μ., ανοιχτό {_mt(s.anoixto)} μ. = "
        f"{100 * s.pososto:.1f}% ({apot})" + (f" · {', '.join(extra)} [ερμηνεία μηχανικού]" if extra else "")
    )


def _imiypaithrioi(n: int, nd: nok.Nok, nm: nok.Nok) -> list[Diafora]:
    res: list[tuple[nok.Imiypaithrios | None, nok.Imiypaithrios | None]] = []
    xrisi: set[int] = set()
    for a in nd.imiypaithrioi:
        best: int | None = None
        bi = 0.0
        for j, bm in enumerate(nm.imiypaithrioi):
            iou = a.q.intersection(bm.q).area / max(a.q.union(bm.q).area, 1e-9)
            if iou > bi:
                best, bi = j, iou
        tm = nm.imiypaithrioi[best] if best is not None and bi > 0.2 else None
        if tm is not None and best is not None:
            xrisi.add(best)
            if abs(a.q.area - tm.q.area) < 0.05 and abs(100 * (a.pososto - tm.pososto)) < 0.5:
                continue
        res.append((a, tm))
    res.extend((None, x) for j, x in enumerate(nm.imiypaithrioi) if j not in xrisi)
    out = []
    for sd, sm in res:
        g = enosi(x.q for x in (sd, sm) if x is not None)
        da = (sd.q.area if sd else 0.0) - (sm.q.area if sm else 0.0)
        allazei = (sd is None) or (sm is None) or (sd.pernaei != sm.pernaei)
        meg = f"Δ εμβαδού {da:+.2f} τ.μ."
        if sd is not None and sm is not None:
            meg += f" · Δ ανοιχτού {100 * (sm.pososto - sd.pososto):+.1f} μον. %"
        out.append(
            Diafora(
                "imiypaithrios",
                [n],
                KAT_IMIYPAITHRIOS,
                _imiyp_keimeno(sd),
                _imiyp_keimeno(sm),
                meg,
                g,
                proteraiotita=1 if allazei else 2,
            )
        )
    return out


def _erker(n: int, nd: nok.Nok, nm: nok.Nok) -> list[Diafora]:
    out = []
    xrisi: set[int] = set()
    for e in nd.erker:
        mm = [j for j, x in enumerate(nm.erker) if x.intersection(e).area > 0.3 * e.area]
        xrisi.update(mm)
        if not mm:
            out.append(
                Diafora("erker", [n], KAT_ERKER, f"{_mt(e.area)} τ.μ.", "δεν υπάρχει", f"Δ {e.area:+.2f} τ.μ.", e)
            )
            continue
        x = nm.erker[mm[0]]
        if abs(x.area - e.area) > 0.05:
            out.append(
                Diafora(
                    "erker",
                    [n],
                    KAT_ERKER,
                    f"{_mt(e.area)} τ.μ.",
                    f"{_mt(x.area)} τ.μ.",
                    f"Δ {e.area - x.area:+.2f} τ.μ.",
                    enosi([e, x]),
                )
            )
    for j, x in enumerate(nm.erker):
        if j not in xrisi:
            out.append(
                Diafora("erker", [n], KAT_ERKER, "δεν υπάρχει", f"{_mt(x.area)} τ.μ.", f"Δ {-x.area:+.2f} τ.μ.", x)
            )
    return out


def _exostes(n: int, nd: nok.Nok, nm: nok.Nok) -> list[Diafora]:
    Bd, Bm = nd.exostes, nm.exostes
    kom = [("D", q) for q in kommatia(anoigma(Bd.difference(Bm), 0.02)) if q.area > 0.08]
    kom += [("M", q) for q in kommatia(anoigma(Bm.difference(Bd), 0.02)) if q.area > 0.08]
    u = _Enosi(len(kom))
    for i in range(len(kom)):
        for j in range(i + 1, len(kom)):
            if kom[i][1].distance(kom[j][1]) < 0.3:
                u.enose(i, j)
    om: dict[int, list[tuple[str, Any]]] = defaultdict(list)
    for i, kq in enumerate(kom):
        om[u.vres(i)].append(kq)
    out: list[Diafora] = []
    for k in sorted(om):
        v = om[k]
        g = enosi(q for _, q in v)
        ad = sum(q.area for e, q in v if e == "D")
        am = sum(q.area for e, q in v if e == "M")
        out.append(
            Diafora(
                "exostis",
                [n],
                KAT_EXOSTIS,
                f"μόνο στο DWG {_mt(ad)} τ.μ.",
                f"μόνο στο μοντέλο {_mt(am)} τ.μ.",
                f"Δ εμβαδού {ad - am:+.2f} τ.μ.",
                g,
            )
        )
    return out


def _klimakostasio(n: int, nd: nok.Nok, nm: nok.Nok) -> list[Diafora]:
    a, b = nd.klimakostasio.area, nm.klimakostasio.area
    if abs(a - b) <= 0.05 or (a == 0 and b == 0):
        return []
    g = enosi([nd.klimakostasio, nm.klimakostasio])
    return [
        Diafora("klimakostasio", [n], KAT_KLIMAKOSTASIO, f"{_mt(a)} τ.μ.", f"{_mt(b)} τ.μ.", f"Δ {a - b:+.2f} τ.μ.", g)
    ]


@dataclass
class ApotelesmaSygkrisis:
    diafores: list[Diafora]
    orofoi: list[OrofosSygkrisis]
    lepta_exoterika: list[dict[str, Any]]


def sygkrine(
    m: ModeloIfc,
    orofoi: list[Orofos],
    orio: Any,
    nok_energos: bool = False,
    nok_grafeiou: dict[int, tuple[nok.Nok, nok.Nok]] | None = None,
) -> ApotelesmaSygkrisis:
    """Όλες οι διαφορές DWG ↔ μοντέλου, ταξινομημένες ντετερμινιστικά. Χωρίς `nok_energos` μόνο οι τομές
    (τοίχοι, ανοίγματα, φέροντα)· οι ΝΟΚ υπολογίζονται πάντα (χρειάζεται το μικτό), αλλά δεν δίνουν ευρήματα.

    `nok_grafeiou`: {όροφος: (ΝΟΚ DWG, ΝΟΚ μοντέλου)} από τον αλγόριθμο του γραφείου· όταν δίνεται, αυτά συγκρίνονται
    (το μικτό του `nok.py` μένει μόνο για τον φάκελο των τομών)."""
    omades: list[_Omada] = []
    diafores: list[Diafora] = []
    endiamesa: list[OrofosSygkrisis] = []
    toixoi_orofou: dict[int, list[tuple[Stoixeio, Any]]] = {}
    for o in sorted(orofoi, key=lambda x: x.n):
        d = _dwg(o, orio)
        mm = _montelo(m, o, orio)
        toixoi_orofou[o.n] = mm["toixoi"]
        stereo_d = enosi([d["DW"], d["OPN"]])
        stereo_m = enosi([mm["MH"], mm["MOP"]])
        Gd, _ = nok.mikto(stereo_d)
        plaka_d = nok.plaka_apo_grammes(Gd, d["exostes"])
        me_ypaithria = o.n > 0  # ισόγειο: χωρίς ημιυπαίθριους / εξώστες / έρκερ (όπως ο ΝΟΚ του γραφείου)
        nd = nok.ypologise(stereo_d, d["DC"], plaka_d, mm["stegasi"], d["skala"], me_ypaithria)
        nm = nok.ypologise(
            stereo_m, mm["MC"], enosi([mm["plaka"], *nok.mikto(stereo_m)[0]]), mm["stegasi"], mm["skala"], me_ypaithria
        )
        fakelos = enosi(g.buffer(2.0, join_style=MITRE).buffer(-2.0, join_style=MITRE) for g in nd.mikto)
        omades.extend(_tomi_orofou(o.n, d, mm, fakelos))
        if nok_grafeiou is not None:
            nd, nm = nok_grafeiou.get(o.n, (nok.Nok(), nok.Nok()))
        endiamesa.append(OrofosSygkrisis(o.n, d["DW"], mm["MW"], d["OPN"], d["grammes"], mm["plaka"], nd, nm))
        if nok_energos and me_ypaithria:
            diafores += _imiypaithrioi(o.n, nd, nm)
            diafores += _erker(o.n, nd, nm)
            diafores += _exostes(o.n, nd, nm)
        if nok_energos:
            diafores += _klimakostasio(o.n, nd, nm)

    # όμοιες ομάδες σε διαδοχικούς ορόφους → ένα εύρημα με πολλούς ορόφους
    sygxoneysi: list[list[_Omada]] = []
    for c in sorted(omades, key=lambda x: x.n):
        for gp in sygxoneysi:
            if c.n not in [x.n for x in gp] and any(_idia(x, c) for x in gp):
                gp.append(c)
                break
        else:
            sygxoneysi.append([c])
    lepta = []
    for gp in sygxoneysi:
        c0 = max(gp, key=lambda c: c.aD + c.aM)
        fl = sorted({c.n for c in gp})
        if all(c.exo and max(p.platos for p in c.kom) <= LEPTO_EXOTERIKO and c.kat != KAT_ANOIGMA for c in gp):
            lepta.append({"orofoi_n": fl, "zoni": zoni(c0.g), "embado": stroggylo(c0.aD + c0.aM)})
            continue
        if c0.aD + c0.aM < 0.02:
            continue
        dwg, mont, meg = _perigrafi_tomis(c0)
        gid = _gid(toixoi_orofou[c0.n], c0.g, "M" if c0.aM >= c0.aD else "D")
        diafores.append(
            Diafora(
                "tomi",
                fl,
                _katigoria_tomis(c0),
                dwg,
                mont,
                meg,
                c0.g,
                gid,
                proteraiotita=1 if c0.kat == KAT_FERON or (c0.aD + c0.aM) > 0.5 else 2,
            )
        )
    diafores.sort(key=lambda d: (d.orofoi_n[0], d.eidos, *(zoni(d.g) if not d.g.is_empty else [0.0] * 4)))
    return ApotelesmaSygkrisis(diafores, endiamesa, lepta)
