"""Η κάτοψη ενός ορόφου από το μοντέλο (ΚΑΤΟΨ-DWG-01, #259): τομή, προβολή και «από πάνω» ανά στοιχείο.

- Τοίχοι / υποστυλώματα (`IfcWall`, `IfcColumn`): γραμμοσκίαση τομής = ό,τι κόβεται σε ΟΛΑ τα ύψη τομής (προεπιλογή
  +1,10 και +1,70 από τη στάθμη του ορόφου, +3,7 χιλ.), ακριβώς όπως το «στερεό» της συμφιλίωσης· έτσι το
  `symfiliosi` πάνω στο DXF που βγαίνει δίνει 0 διαφορές τομής. Φέροντα (κολόνες, τοιχία SHEAR) στο S-COLS-PATT.
- Κουφώματα: σύμβολο πόρτας (φύλλο + τόξο 90°) και παραθύρου (κάσα, τζάμι, ποδιά).
- Πλάκες: περίγραμμα της πλάκας του ορόφου, προεξοχές της από πάνω διακεκομμένες.
- Σκάλες: πατήματα κάτω από την τομή, διακεκομμένα πάνω από αυτήν, περίγραμμα.
- Λοιπά: τομή (περίγραμμα) αν κόβονται, προβολή αν είναι ολόκληρα κάτω από την τομή.
- Χώροι: όνομα και εμβαδό (κείμενα).

Όλα σε μέτρα, συντεταγμένες κόσμου του IFC = συντεταγμένες του DXF.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union

from ..symfiliosi.geometria import MITRE, Plegma, apotyposa, enosi, kommatia, tomi
from .ifc import Montelo, Orofos, Stoixeio, Xoros

YPSI_TOMIS = (1.10, 1.70)  # ίδια με τη συμφιλίωση (από τη στάθμη του ορόφου)
METATOPISI_TOMIS = 0.0037  # λίγο πάνω από στρογγυλά ύψη, ώστε η τομή να μην πέφτει πάνω σε ακμή

KLASEIS_TOIXON = ("IfcWall", "IfcColumn")
KLASEIS_SKALAS = ("IfcStair", "IfcStairFlight", "IfcRamp", "IfcRampFlight")
# ObjectType των IfcBuildingElementPart που είναι πατήματα / ρίχτια σκάλας χωρίς γονέα σκάλας (παράμετρος ΠΑΡ-01,
# χωρίς πηγή: σύμβαση ονοματολογίας του γραφείου· αλλάζει με --meri-skalas)
ANTIKEIMENA_MERON_SKALAS = ("ΣΚΑΛΙ",)
# πόρτα πιο φαρδιά / πιο βαθιά από αυτά δεν είναι μία πόρτα (π.χ. όλες οι πόρτες ενός ορόφου σε ένα στοιχείο):
# σχεδιάζεται μόνο το αποτύπωμά της, χωρίς φύλλο και τόξο, και γράφεται στην αναφορά
MEGISTO_MIKOS_PORTAS = 4.0
MEGISTO_PACHOS_PORTAS = 1.0
MERI_KOUFOMATOS = ("IfcWindow", "IfcDoor", "IfcMember", "IfcPlate")  # κάσα / φύλλα / τζάμια (όχι σκίαστρα)

# Στρώσεις: ίδια ονόματα με τις προκαταρκτικές κατόψεις του γραφείου (ISO 13567 / AIA)
S_TOIXOS = "A-WALL"
S_TOIXOS_PATT = "A-WALL-PATT"
S_KOLONA = "S-COLS"
S_KOLONA_PATT = "S-COLS-PATT"
S_PORTA = "A-DOOR"
S_PODIA = "A-GLAZ-SILL"
S_EXOSTIS = "A-FLOR-BALC"
S_SKALA = "A-FLOR-STRS"
S_SKALA_OTLN = "A-FLOR-STRS-OTLN"
S_PANO = "A-FLOR-OVHD"  # ό,τι είναι πάνω από την τομή (διακεκομμένο)
S_MONOSI = "A-WALL-INSU"
S_KOUPASTI = "A-FLOR-HRAL"
S_EXOPLISMOS = "A-EQPM"
S_EPIPLA = "A-FURN"
S_XOROS = "A-AREA-IDEN"
S_EMVADO = "A-AREA"
S_TITLOS = "G-ANNO-TITL"

# λοιπές κλάσεις: (στρώση τομής, στρώση προβολής ή None, σχεδιάζεται από πάνω;)
LOIPA: dict[str, tuple[str, str | None, bool]] = {
    "IfcCovering": (S_MONOSI, None, False),
    "IfcRailing": (S_KOUPASTI, S_KOUPASTI, False),
    "IfcBeam": (S_KOLONA, None, True),
    "IfcMember": (S_EXOPLISMOS, S_EXOPLISMOS, False),
    "IfcPlate": (S_EXOPLISMOS, S_EXOPLISMOS, False),
    "IfcShadingDevice": (S_EXOPLISMOS, S_EXOPLISMOS, True),
    "IfcDiscreteAccessory": (S_EXOPLISMOS, S_EXOPLISMOS, False),
    "IfcBuildingElementProxy": (S_EXOPLISMOS, S_EXOPLISMOS, False),
    "IfcElementAssembly": (S_EXOPLISMOS, S_EXOPLISMOS, False),
    "IfcCurtainWall": (S_TOIXOS, S_TOIXOS, False),
    "IfcChimney": (S_TOIXOS, S_TOIXOS, False),
    "IfcFurniture": (S_EPIPLA, S_EPIPLA, False),
    "IfcFurnishingElement": (S_EPIPLA, S_EPIPLA, False),
    "IfcSystemFurnitureElement": (S_EPIPLA, S_EPIPLA, False),
    "IfcSanitaryTerminal": (S_EXOPLISMOS, S_EXOPLISMOS, False),
    "IfcWasteTerminal": (S_EXOPLISMOS, S_EXOPLISMOS, False),
}

Simeio = tuple[float, float]


@dataclass
class Gemisma:
    stroma: str
    g: Any  # (πολυ)πολύγωνο


@dataclass
class Grammi:
    stroma: str
    simeia: list[Simeio]
    kleisti: bool = False


@dataclass
class Toxo:
    stroma: str
    kentro: Simeio
    aktina: float
    arxi: float  # μοίρες, αριστερόστροφα
    telos: float


@dataclass
class Keimeno:
    stroma: str
    thesi: Simeio
    keimeno: str
    ypsos: float


@dataclass
class Katopsi:
    orofos: Orofos
    ypsi: list[float]  # απόλυτα ύψη τομής
    gemismata: list[Gemisma] = field(default_factory=list)
    grammes: list[Grammi] = field(default_factory=list)
    toxa: list[Toxo] = field(default_factory=list)
    keimena: list[Keimeno] = field(default_factory=list)
    plithos: dict[str, int] = field(default_factory=dict)  # τι σχεδιάστηκε (για την αναφορά)
    xoris_symvolo: list[str] = field(default_factory=list)  # GlobalId κουφωμάτων με απίθανες διαστάσεις
    keni_tomi: list[str] = field(default_factory=list)  # GlobalId όσων κόβονται αλλά η τομή τους βγήκε κενή

    def metra(self, eidos: str, n: int = 1) -> None:
        self.plithos[eidos] = self.plithos.get(eidos, 0) + n

    def perigramma(self, stroma: str, g: Any) -> None:
        for q in kommatia(g):
            for r in (q.exterior, *q.interiors):
                c = [(float(x), float(y)) for x, y in r.coords]
                if len(c) >= 4:
                    self.grammes.append(Grammi(stroma, c[:-1], kleisti=True))

    def gramm(self, stroma: str, g: Any) -> None:
        """Γραμμές από (πολυ)γραμμή ή όριο."""
        if g is None or g.is_empty:
            return
        for x in getattr(g, "geoms", [g]):
            if x.geom_type == "LineString" and x.length > 1e-4:
                self.grammes.append(Grammi(stroma, [(float(a), float(b)) for a, b in x.coords]))
            elif x.geom_type in ("MultiLineString", "GeometryCollection", "LinearRing"):
                self.gramm(stroma, LineString(x.coords) if x.geom_type == "LinearRing" else x)

    def oria(self) -> tuple[float, float, float, float] | None:
        b: list[tuple[float, float, float, float]] = [g.g.bounds for g in self.gemismata if not g.g.is_empty]
        for gr in self.grammes:
            xs, ys = [p[0] for p in gr.simeia], [p[1] for p in gr.simeia]
            b.append((min(xs), min(ys), max(xs), max(ys)))
        if not b:
            return None
        return min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)


def _ypsos_ok(st: Stoixeio, z0: float, z1: float) -> bool:
    return st.zmax > z0 and st.zmin < z1


def _provoli(pl: list[Plegma]) -> Any:
    """Η προβολή (κάτοψη) όλων των τριγώνων: το αποτύπωμα του στοιχείου όπως φαίνεται από πάνω."""
    tr: list[Polygon] = []
    for korifes, trigona in pl:
        if not len(trigona):
            continue
        t = korifes[trigona][:, :, :2]
        a = 0.5 * np.abs(
            (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1])
            - (t[:, 2, 0] - t[:, 0, 0]) * (t[:, 1, 1] - t[:, 0, 1])
        )
        tr.extend(Polygon(x) for x in t[a > 1e-7])
    if not tr:
        return Polygon()
    return unary_union(tr).buffer(0.0005, join_style=MITRE).buffer(-0.0005, join_style=MITRE)


def _orthogonio(
    pl: list[Plegma],
) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any], np.ndarray[Any, Any], float, float]:
    """(κέντρο, άξονας μήκους u, κάθετος n, μήκος, πάχος) του ελάχιστου ορθογωνίου της κάτοψης."""
    v = np.vstack([p[0][:, :2] for p in pl])
    r = MultiPoint([tuple(x) for x in np.unique(np.round(v, 4), axis=0)]).minimum_rotated_rectangle
    if r.geom_type != "Polygon":
        c = v.mean(0)
        return c, np.array([1.0, 0.0]), np.array([0.0, 1.0]), 0.0, 0.0
    c = np.array(r.exterior.coords[:4])
    a, b = c[1] - c[0], c[2] - c[1]
    if np.linalg.norm(a) < np.linalg.norm(b):
        a, b = b, a
    mikos, pachos = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    u = a / max(mikos, 1e-12)
    if u[0] < -1e-9 or (abs(u[0]) <= 1e-9 and u[1] < 0):
        u = -u  # σταθερή φορά (ντετερμινιστικό σύμβολο)
    n = np.array([-u[1], u[0]])
    return c.mean(0), u, n, mikos, pachos


def _gonia(v: np.ndarray[Any, Any]) -> float:
    return math.degrees(math.atan2(float(v[1]), float(v[0]))) % 360


def _pt(v: np.ndarray[Any, Any]) -> Simeio:
    return float(v[0]), float(v[1])


def _toixoi(k: Katopsi, toixoi: list[Stoixeio], z: float) -> None:
    hs = k.ypsi
    tomes: list[list[Any]] = [[] for _ in hs]
    feronta: list[Any] = []
    for st in toixoi:
        for i, h in enumerate(hs):
            if st.zmin < h < st.zmax:
                g = enosi(tomi(p, h) for p in st.soma)
                if not g.is_empty:
                    tomes[i].append(g)
                    if i == 0 and (st.klasi == "IfcColumn" or st.typos == "SHEAR"):
                        feronta.append(g)
    ana_ypsos = [enosi(t) for t in tomes]
    W = ana_ypsos[0]
    for g in ana_ypsos[1:]:
        W = W.intersection(g.buffer(0.001))
    W = W.buffer(0)
    C = W.intersection(enosi(feronta)).buffer(0) if feronta else Polygon()
    A = W.difference(C).buffer(0) if not C.is_empty else W
    for stroma, g in ((S_TOIXOS_PATT, A), (S_KOLONA_PATT, C)):
        for q in kommatia(g):
            if q.area > 1e-6:
                k.gemismata.append(Gemisma(stroma, q))
    k.perigramma(S_TOIXOS, A)
    k.perigramma(S_KOLONA, C)
    # κομμένα μόνο στο πρώτο ύψος (π.χ. στηθαία): περίγραμμα χωρίς γραμμοσκίαση
    k.perigramma(S_TOIXOS, ana_ypsos[0].difference(W.buffer(0.002, join_style=MITRE)))
    # κομμένα μόνο ψηλότερα (π.χ. πρέκια): διακεκομμένα
    pano = enosi(ana_ypsos[1:]).difference(ana_ypsos[0].buffer(0.002, join_style=MITRE))
    k.perigramma(S_PANO, pano)
    # χαμηλοί τοίχοι ολόκληροι κάτω από την τομή: προβολή
    xamiloi = [st for st in toixoi if st.zmax <= hs[0] and st.zmin >= z - 0.05]
    k.perigramma(S_TOIXOS, enosi(_provoli(st.soma) for st in xamiloi))
    k.metra("toixoi_tomi", sum(1 for st in toixoi if st.zmin < hs[0] < st.zmax))
    k.metra("toixoi_provoli", len(xamiloi))


def _pleyra_xorou(kentro: np.ndarray[Any, Any], n: np.ndarray[Any, Any], apostasi: float, xoroi: Any) -> float:
    """+1 / −1: η πλευρά (κατά n) που πέφτει μέσα σε χώρο· +1 αν δεν ξεχωρίζει."""
    if xoroi.is_empty:
        return 1.0
    mesa = [xoroi.contains(Point(*(kentro + s * apostasi * n))) for s in (1.0, -1.0)]
    return -1.0 if (mesa[1] and not mesa[0]) else 1.0


def _porta(k: Katopsi, st: Stoixeio, xoroi: Any) -> None:
    pl = [p for kl, p in st.plegmata if kl in MERI_KOUFOMATOS] or [p for _, p in st.plegmata]
    c, u, n, mikos, pachos = _orthogonio(pl)
    if mikos < 0.2:
        return
    if mikos > MEGISTO_MIKOS_PORTAS or pachos > MEGISTO_PACHOS_PORTAS:
        k.perigramma(S_PORTA, _provoli(pl))
        k.xoris_symvolo.append(st.gid)
        k.metra("portes_xoris_symvolo")
        return
    k.grammes.append(
        Grammi(
            S_PORTA,
            [_pt(c + s1 * u * mikos / 2 + s2 * n * pachos / 2) for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
            kleisti=True,
        )
    )
    op = (st.leitourgia or "").upper()
    if "SLIDING" in op:
        for s in (-0.25, 0.25):
            k.grammes.append(Grammi(S_PORTA, [_pt(c - u * mikos / 2 + n * pachos * s), _pt(c + n * pachos * s)]))
        k.metra("portes")
        return
    # φορά ανοίγματος: από την τοποθέτηση (IFC: το φύλλο ανοίγει προς +y), αλλιώς προς τον χώρο
    ax, ay, o = st.thesi[:2, 0], st.thesi[:2, 1], st.thesi[:2, 3]
    syntetagmeni = (
        abs(float(ax @ u)) > 0.95 and float(np.linalg.norm(o - c)) < mikos and not np.allclose(st.thesi, np.eye(4))
    )
    if syntetagmeni:
        s = 1.0 if float(ay @ n) >= 0 else -1.0
        mentesedes = [-1.0 if float((o - c) @ u) <= 0 else 1.0]
        if "RIGHT" in op:
            mentesedes = [-mentesedes[0]]
    else:
        s = _pleyra_xorou(c, n, pachos / 2 + 0.3, xoroi)
        mentesedes = [-1.0]  # συμβατικά στην αρχή του άξονα (το IFC δεν το λέει)
    if "DOUBLE" in op or (not syntetagmeni and mikos > 1.4):
        mentesedes = [-1.0, 1.0]
    fyllo = mikos / len(mentesedes)
    for m in mentesedes:
        h = c + m * u * mikos / 2 + s * n * pachos / 2
        akri = h + s * n * fyllo
        k.grammes.append(Grammi(S_PORTA, [_pt(h), _pt(akri)]))
        kleisto = -m * u  # από τον μεντεσέ προς το κέντρο του ανοίγματος
        a_kl, a_an = _gonia(kleisto), _gonia(s * n)
        aristerostrofa = float(kleisto[0] * (s * n)[1] - kleisto[1] * (s * n)[0]) > 0
        arxi, telos = (a_kl, a_an) if aristerostrofa else (a_an, a_kl)
        k.toxa.append(Toxo(S_PORTA, _pt(h), fyllo, arxi, telos))
    k.metra("portes")


def _parathyro(k: Katopsi, st: Stoixeio, toixoi: list[Stoixeio], z: float, pano: bool) -> None:
    pl = [p for kl, p in st.plegmata if kl in MERI_KOUFOMATOS] or [p for _, p in st.plegmata]
    c, u, n, mikos, pachos = _orthogonio(pl)
    if mikos < 0.2:
        return
    gonies = [_pt(c + s1 * u * mikos / 2 + s2 * n * pachos / 2) for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    if pano:
        k.grammes.append(Grammi(S_PANO, gonies, kleisti=True))
        k.metra("parathyra_pano")
        return
    k.grammes.append(Grammi(S_PORTA, gonies, kleisti=True))
    k.grammes.append(Grammi(S_PORTA, [_pt(c - u * mikos / 2), _pt(c + u * mikos / 2)]))  # τζάμι
    # ποδιά: οι παρειές του στηθαίου κάτω από το παράθυρο (αν υπάρχει), αλλιώς οι παρειές του κουφώματος
    lorida = Polygon([_pt(c + s1 * u * mikos / 2 + s2 * n * 0.6) for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    h = st.zmin - 0.05
    stithaio: Any = Polygon()
    if h > z + 0.1:
        kontinoi = [t for t in toixoi if t.zmin < h < t.zmax and box(*t.bbox).intersects(lorida)]
        stithaio = enosi(tomi(p, h) for t in kontinoi for p in t.soma).intersection(lorida)
    if not stithaio.is_empty:
        pr = [float((np.array(xy) - c) @ n) for q in kommatia(stithaio) for xy in q.exterior.coords]
        a, b = min(pr), max(pr)
    else:
        a, b = -pachos / 2, pachos / 2
    for d in (a, b):
        k.grammes.append(Grammi(S_PODIA, [_pt(c - u * mikos / 2 + n * d), _pt(c + u * mikos / 2 + n * d)]))
    k.metra("parathyra")


def _skala(k: Katopsi, st: Stoixeio, z: float, z_epomenou: float) -> None:
    pl = [p for _, p in st.plegmata]
    k.perigramma(S_SKALA_OTLN, enosi(apotyposa(p) for p in pl))
    ana_stathmi: dict[float, list[Any]] = defaultdict(list)
    for korifes, trigona in pl:
        a, b, c = korifes[trigona[:, 0]], korifes[trigona[:, 1]], korifes[trigona[:, 2]]
        nn = np.cross(b - a, c - a)
        ln = np.linalg.norm(nn, axis=1)
        ok = (ln > 1e-9) & (nn[:, 2] > 0.95 * np.maximum(ln, 1e-30))
        for t in np.stack([a, b, c], 1)[ok]:
            q = Polygon([(p[0], p[1]) for p in t])
            if q.is_valid and q.area > 1e-8:
                ana_stathmi[round(float(t[:, 2].mean()), 2)].append(q)
    for zs in sorted(ana_stathmi):
        if zs < z - 0.05 or zs > z_epomenou + 0.05:
            continue
        g = unary_union(ana_stathmi[zs]).buffer(0.0005, join_style=MITRE).buffer(-0.0005, join_style=MITRE)
        k.perigramma(S_SKALA if zs <= k.ypsi[0] else S_PANO, g)
    k.metra("skales")


def _plakes(k: Katopsi, plakes: list[Stoixeio], z: float, z_epomenou: float) -> None:
    kato = {st.gid: enosi(apotyposa(p) for _, p in st.plegmata) for st in plakes}
    orofou = enosi(kato[st.gid] for st in plakes if abs(st.zmax - z) <= 0.45)
    k.perigramma(S_EXOSTIS, orofou)
    pano = enosi(kato[st.gid] for st in plakes if st.zmin > z + 1.8 and st.zmax <= z_epomenou + 0.45)
    if not pano.is_empty:
        k.gramm(S_PANO, pano.boundary.difference(orofou.buffer(0.02, join_style=MITRE)))
    k.metra("plakes", sum(1 for st in plakes if abs(st.zmax - z) <= 0.45))


def _anoixta_tmimata(p: Plegma, h: float) -> list[Any]:
    """Αποτυπώματα των συνεκτικών τμημάτων που κόβονται στο h, έχουν ανοιχτές ακμές (λείπει όψη) και δίνουν κενή τομή.

    Εκεί η τομή δεν βρίσκει «μέσα» και το τμήμα θα χανόταν σιωπηλά. Κλειστά τμήματα, ή τμήματα που δεν φτάνουν στο h,
    δεν επιστρέφονται ποτέ: η κενή τομή τους είναι σωστή."""
    korifes, trigona = p
    if not len(trigona):
        return []
    _, idio = np.unique(np.round(korifes, 5), axis=0, return_inverse=True)
    t = idio.reshape(-1)[trigona]
    etiketa = np.arange(int(t.max()) + 1)
    while True:
        mikro = etiketa[t].min(1)
        nea = etiketa.copy()
        np.minimum.at(nea, t.reshape(-1), np.repeat(mikro, 3))
        if np.array_equal(nea, etiketa):
            break
        etiketa = nea
    z = korifes[trigona][:, :, 2]
    out: list[Any] = []
    for e in np.unique(etiketa[t[:, 0]]):
        m = etiketa[t[:, 0]] == e
        if not z[m].min() < h < z[m].max():
            continue
        akmes = np.sort(np.vstack([t[m][:, [0, 1]], t[m][:, [1, 2]], t[m][:, [2, 0]]]), axis=1)
        _, plithos = np.unique(akmes, axis=0, return_counts=True)
        if not (plithos % 2).any() or not tomi((korifes, trigona[m]), h).is_empty:
            continue
        g = _provoli([(korifes, trigona[m])])
        if g.is_empty:  # λείπουν και οι οριζόντιες όψεις: το περίγραμμα των κορυφών του
            g = MultiPoint([tuple(x) for x in korifes[trigona[m]].reshape(-1, 3)[:, :2]]).minimum_rotated_rectangle
        if g.geom_type in ("Polygon", "MultiPolygon"):
            out.append(g)
    return out


def _loipa(k: Katopsi, st: Stoixeio, z: float, z_epomenou: float) -> None:
    stroma, provoli, pano = LOIPA[st.klasi]
    h = k.ypsi[0]
    pl = [p for _, p in st.plegmata]
    if st.zmin < h < st.zmax:
        t = enosi(tomi(p, h) for p in pl)
        anoixta = [g for p in pl for g in _anoixta_tmimata(p, h)]
        if anoixta:
            t = enosi([t, *anoixta])
            k.keni_tomi.append(st.gid)
            k.metra("loipa_keni_tomi")
        k.perigramma(stroma, t)
        k.metra("loipa_tomi")
    elif provoli is not None and st.zmax <= h and st.zmin >= z - 0.05:
        k.perigramma(provoli, _provoli(pl))
        k.metra("loipa_provoli")
    elif pano and st.zmin >= h and st.zmin < z_epomenou - 0.05:
        k.perigramma(S_PANO, _provoli(pl))
        k.metra("loipa_pano")


def _xoroi(k: Katopsi, xoroi: list[Xoros], z: float) -> Any:
    apot = []
    for x in xoroi:
        if abs(float(x.plegma[0][:, 2].min()) - z) > 0.5:
            continue
        g = apotyposa(x.plegma)
        if g.is_empty:
            continue
        apot.append(g)
        p = g.representative_point()
        if x.onoma:
            k.keimena.append(Keimeno(S_XOROS, (float(p.x), float(p.y) + 0.15), x.onoma, 0.24))
        emvado = f"{g.area:.2f}".replace(".", ",")
        k.keimena.append(Keimeno(S_EMVADO, (float(p.x), float(p.y) - 0.2), f"Ε = {emvado} τ.μ.", 0.24))
        k.metra("xoroi")
    return enosi(apot)


def einai_skala(st: Stoixeio, meri_skalas: tuple[str, ...] = ANTIKEIMENA_MERON_SKALAS) -> bool:
    """Σκάλα / ράμπα, ή κορυφαίο IfcBuildingElementPart με ObjectType από τα `meri_skalas`."""
    if st.klasi in KLASEIS_SKALAS:
        return True
    return st.klasi == "IfcBuildingElementPart" and st.antikeimeno in meri_skalas


def katopsi(
    m: Montelo,
    i: int,
    ypsi: tuple[float, ...] = YPSI_TOMIS,
    meri_skalas: tuple[str, ...] = ANTIKEIMENA_MERON_SKALAS,
) -> Katopsi:
    """Η κάτοψη του ορόφου `i` (θέση στη λίστα των ορόφων κατά στάθμη)."""
    o = m.orofoi[i]
    z = o.z
    teleutaios = i + 1 == len(m.orofoi)
    z_epomenou = max([z + 3.0, *(st.zmax for st in m.stoixeia)]) if teleutaios else m.orofoi[i + 1].z
    k = Katopsi(o, [z + y + METATOPISI_TOMIS for y in ypsi])
    h = k.ypsi[0]

    toixoi = [st for st in m.stoixeia if any(st.klasi == c or st.klasi.startswith(c) for c in KLASEIS_TOIXON)]
    _toixoi(k, toixoi, z)
    xoroi = _xoroi(k, m.xoroi, z)
    for st in m.stoixeia:
        if st.klasi == "IfcDoor" and _ypsos_ok(st, z + 0.2, z + 2.2):
            _porta(k, st, xoroi)
        elif st.klasi == "IfcWindow" and _ypsos_ok(st, z + 0.2, z_epomenou - 0.05):
            _parathyro(k, st, toixoi, z, pano=st.zmin >= h)
        elif einai_skala(st, meri_skalas) and _ypsos_ok(st, z + 0.05, z_epomenou):
            _skala(k, st, z, z_epomenou)
        elif st.klasi in LOIPA and _ypsos_ok(st, z - 0.05, z_epomenou):
            _loipa(k, st, z, z_epomenou)
    _plakes(k, [st for st in m.stoixeia if st.klasi == "IfcSlab"], z, z_epomenou)
    return k
