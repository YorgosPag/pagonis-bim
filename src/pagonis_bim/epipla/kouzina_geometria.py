"""ΚΟΥΖ-01 μέρος 1 (#530): αναγνώριση της κουζίνας της προμελέτης από σκέτες γραμμές DXF (χωρίς blocks).

Η κουζίνα στο σχέδιο είναι γραμμή «μετώπου» στο layer της κουζίνας, παράλληλη σε τοίχο σε απόσταση ίση με το βάθος
του πάγκου (περίπου 0,60), και κάθετες γραμμές που τη χωρίζουν σε κομμάτια. Εδώ:

1. Οι γραμμές του layer κουζίνας ενώνονται όπου είναι συνευθειακές και επικαλύπτονται (ανοχή ``anoxi_m``).
2. Κάθε γραμμή με μήκος τουλάχιστον ``elaxisto_metopo_m`` είναι υποψήφιο μέτωπο. Πίσω της, στη μία πλευρά,
   ψάχνονται τοίχοι παράλληλοι σε απόσταση ``vathos_m`` ± ``anoxi_vathous_m``. Το μέτωπο γίνεται «σειρά» αν οι
   τοίχοι καλύπτουν τουλάχιστον ``elaxisti_kalypsi`` του μήκους του. Το βάθος της σειράς είναι αυτό του σχεδίου
   (διάμεσος των τοίχων), όχι η παράμετρος.
3. Τα κομμάτια χωρίζονται **μόνο** εκεί όπου το σχέδιο έχει γραμμή κουζίνας που διασχίζει τη λωρίδα. Κανένα
   κομμάτι δεν επινοείται και κανένα πλάτος δεν στρογγυλεύεται.
4. Σειρές που αγγίζονται αποτελούν μία κουζίνα: ευθεία, Γ, Π ή διπλή. Το τετράγωνο της γωνίας μετρά μία φορά.

Η αναγνώριση δεν μαντεύει τι είναι κάθε κομμάτι. Ρόλος γράφεται μόνο όταν το σχέδιο τον λέει, με κείμενο μέσα στο
κομμάτι· τότε είναι «πρόταση» με τον κανόνα της. Οι κύκλοι εστιών είναι επίσης πρόταση με τον κανόνα της. Όλα τα
άλλα κομμάτια μένουν «άγνωστο — προς έλεγχο».
"""

from __future__ import annotations

import math
import statistics
import unicodedata
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

from shapely import LineString, Point, Polygon, unary_union

# ΠΑΡ-01: κάθε τιμή είναι παράμετρος με πηγή (ή «χωρίς πηγή»).
STROSEIS_KOUZINAS = ("A-EQPM", "A-FLOR-STRS-OTLN", "COLOR_39", "COLOR_68")
"""Πηγή: σχέδια της προμελέτης (layer κουζίνας 2ου = COLOR_39 = A-EQPM, 6ου = COLOR_68 = A-FLOR-STRS-OTLN)."""
STROSEIS_TOIXON = (
    "A-WALL",
    "A-WALL-INTR",
    "A-WALL-EXTR",
    "A-WALL-PRTY",
    "S-COLS",
    "S-WALL",
    "A-GLAZ-SILL",
    "COLOR_160",
    "COLOR_60",
)
"""Πηγή: αντιστοίχιση layer γραφείου ↔ χρώματος (``symfiliosi.nok_grafeiou.KAT_CODE``)· η ποδιά παραθύρου μετρά ως
πλάτη, γιατί πάγκος κάτω από παράθυρο είναι συνηθισμένος (χωρίς πηγή)."""

ROLOI_KEIMENOU: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ΝΕΡΟΧΥΤΗΣ", ("ΝΕΡΟΧΥΤ", "NEROXYT", "SINK")),
    ("ΕΣΤΙΕΣ", ("ΕΣΤΙ", "ΚΕΣΤΙ", "HOB", "ESTIES")),
    ("ΨΥΓΕΙΟ", ("ΨΥΓΕΙ", "PSYGEI", "FRIDGE", "REFRIG")),
    ("ΠΛΥΝΤΗΡΙΟ", ("ΠΛΥΝΤΗΡ", "PLYNTIR", "DISHWASH", "Π/Π", "ΠΠ")),
    ("ΦΟΥΡΝΟΣ", ("ΦΟΥΡΝ", "FOURN", "OVEN")),
)
"""Λέξεις κειμένου μέσα στο κομμάτι → ρόλος (χωρίς πηγή· συνήθεις συντομογραφίες σχεδίων)."""


@dataclass(frozen=True)
class Parametroi:
    stroseis_kouzinas: tuple[str, ...] = STROSEIS_KOUZINAS
    stroseis_toixon: tuple[str, ...] = STROSEIS_TOIXON
    vathos_m: float = 0.60  # EN 1116 (βάθος πάγκου 600)· μόνο παραπομπή, πρότυπο επί πληρωμής
    anoxi_vathous_m: float = 0.08  # χωρίς πηγή: σοβάς / πάχος γραμμής / σχεδίαση στο χέρι
    anoxi_m: float = 0.02  # χωρίς πηγή: γραμμές που «σχεδόν» ενώνονται στο σχέδιο
    anoxi_gonias_deg: float = 2.0  # χωρίς πηγή: παραλληλία / καθετότητα
    elaxisto_metopo_m: float = 0.30  # χωρίς πηγή: κάτω από αυτό η γραμμή δεν είναι μέτωπο πάγκου
    elaxisti_kalypsi: float = 0.5  # χωρίς πηγή: μέρος του μετώπου που πρέπει να έχει τοίχο πίσω
    elaxisto_mikos_m: float = 1.20  # χωρίς πηγή: κάτω από αυτό η ομάδα δεν θεωρείται κουζίνα
    elaxista_kommatia: int = 2  # χωρίς πηγή: ένα μόνο κομμάτι δεν θεωρείται κουζίνα
    ypsos_m: float = 0.90  # EN 1116 (ύψος πάγκου 900)· μόνο παραπομπή, πρότυπο επί πληρωμής
    elaxistoi_kykloi_estion: int = 2  # χωρίς πηγή: τόσοι κύκλοι μέσα σε κομμάτι → πρόταση «ΕΣΤΙΕΣ»


@dataclass(frozen=True)
class Kommati:
    simeia: tuple[tuple[float, float], ...]  # 4 γωνίες, αριστερόστροφα, σε μέτρα
    platos_m: float
    vathos_m: float
    gonia: bool = False
    rolos: str | None = None
    kanonas_rolou: str | None = None

    @property
    def polygono(self) -> Polygon:
        return Polygon(self.simeia)

    @property
    def kentro(self) -> tuple[float, float]:
        c = self.polygono.centroid
        return float(c.x), float(c.y)


@dataclass(frozen=True)
class Seira:
    arxi: tuple[float, float]
    telos: tuple[float, float]
    vathos_m: float
    kalypsi: float


@dataclass
class Kouzina:
    seires: list[Seira] = field(default_factory=list)
    kommatia: list[Kommati] = field(default_factory=list)

    @property
    def mikos_m(self) -> float:
        return sum(k.platos_m for k in self.kommatia)

    @property
    def morfi(self) -> str:
        if len(self.seires) == 1:
            return "ΕΥΘΕΙΑ"
        kat = {_kateythinsi(s.arxi, s.telos) for s in self.seires}
        if len(kat) == 1:
            return "ΔΙΠΛΗ" if len(self.seires) == 2 else "ΑΛΛΗ"
        return {2: "Γ", 3: "Π"}.get(len(self.seires), "ΑΛΛΗ")

    @property
    def kentro(self) -> tuple[float, float]:
        c = unary_union([k.polygono for k in self.kommatia]).centroid
        return float(c.x), float(c.y)


@dataclass(frozen=True)
class Apokleismeni:
    """Ομάδα γραμμών με σχήμα πάγκου που δεν πέρασε τα όρια κουζίνας: στην αναφορά «προς έλεγχο»."""

    kentro: tuple[float, float]
    mikos_m: float
    kommatia: int
    logos: str


def _kateythinsi(a: tuple[float, float], b: tuple[float, float]) -> int:
    """Κατεύθυνση γραμμής σε μοίρες 0–179, στρογγυλή στη μοίρα."""
    return round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))) % 180


def kanoniko(keimeno: str) -> str:
    d = unicodedata.normalize("NFD", keimeno.upper())
    return "".join(c for c in d if not unicodedata.combining(c) and not c.isspace())


def rolos_keimenou(keimeno: str) -> str | None:
    k = kanoniko(keimeno)
    for rolos, lexeis in ROLOI_KEIMENOU:
        if any(kanoniko(lx) in k for lx in lexeis):
            return rolos
    return None


def _monadiaio(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float, float]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    m = math.hypot(dx, dy)
    if m == 0.0:
        return 0.0, 0.0, 0.0  # τμήμα μηδενικού μήκους (συμβαίνει στα DXF): το αγνοεί όποιος το καλεί
    return dx / m, dy / m, m


def _enosi(tmimata: list[tuple[tuple[float, float], tuple[float, float]]], p: Parametroi) -> list[LineString]:
    """Συνευθειακά τμήματα που επικαλύπτονται ή απέχουν έως ``anoxi_m`` → ένα."""
    omades: list[tuple[tuple[float, float], tuple[float, float], list[tuple[float, float]]]] = []
    for a, b in tmimata:
        ux, uy, m = _monadiaio(a, b)
        if m <= p.anoxi_m:
            continue
        if ux < -1e-9 or (abs(ux) <= 1e-9 and uy < 0):
            ux, uy = -ux, -uy
        for u, o, diast in omades:
            if abs(u[0] * uy - u[1] * ux) <= math.sin(math.radians(p.anoxi_gonias_deg)):
                apostasi = abs((a[0] - o[0]) * -u[1] + (a[1] - o[1]) * u[0])
                if apostasi <= p.anoxi_m:
                    t1 = (a[0] - o[0]) * u[0] + (a[1] - o[1]) * u[1]
                    t2 = (b[0] - o[0]) * u[0] + (b[1] - o[1]) * u[1]
                    diast.append((min(t1, t2), max(t1, t2)))
                    break
        else:
            t2 = (b[0] - a[0]) * ux + (b[1] - a[1]) * uy
            omades.append(((ux, uy), a, [(min(0.0, t2), max(0.0, t2))]))
    grammes = []
    for u, o, diast in omades:
        diast.sort()
        tre = list(diast[0])
        for t0, t1 in [*diast[1:], (math.inf, math.inf)]:
            if t0 <= tre[1] + p.anoxi_m:
                tre[1] = max(tre[1], t1)
                continue
            grammes.append(
                LineString([(o[0] + u[0] * tre[0], o[1] + u[1] * tre[0]), (o[0] + u[0] * tre[1], o[1] + u[1] * tre[1])])
            )
            tre = [t0, t1]
    return sorted(grammes, key=lambda g: (-round(g.length, 6), round(g.coords[0][0], 6), round(g.coords[0][1], 6)))


def _diastimata_enosi(diast: list[tuple[float, float]]) -> float:
    diast = sorted(diast)
    olo, tre = 0.0, None
    for a, b in diast:
        if tre is None or a > tre[1]:
            if tre is not None:
                olo += tre[1] - tre[0]
            tre = [a, b]
        else:
            tre[1] = max(tre[1], b)
    return olo + (tre[1] - tre[0] if tre else 0.0)


def _seira(metopo: LineString, toixoi: list[LineString], p: Parametroi) -> Seira | None:
    a, b = metopo.coords[0], metopo.coords[1]
    ux, uy, mikos = _monadiaio(a, b)
    nx, ny = -uy, ux
    sin_tol = math.sin(math.radians(p.anoxi_gonias_deg))
    plevres: dict[int, tuple[list[tuple[float, float]], list[tuple[float, float]]]] = {1: ([], []), -1: ([], [])}
    for t in toixoi:
        c, d = t.coords[0], t.coords[1]
        vx, vy, m = _monadiaio(c, d)
        if m <= p.anoxi_m or abs(ux * vy - uy * vx) > sin_tol:
            continue
        mesi = ((c[0] + d[0]) / 2 - a[0]) * nx + ((c[1] + d[1]) / 2 - a[1]) * ny
        if abs(abs(mesi) - p.vathos_m) > p.anoxi_vathous_m:
            continue
        t1 = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy
        t2 = (d[0] - a[0]) * ux + (d[1] - a[1]) * uy
        lo, hi = max(min(t1, t2), 0.0), min(max(t1, t2), mikos)
        if hi - lo > p.anoxi_m:
            plevra = 1 if mesi > 0 else -1
            plevres[plevra][0].append((lo, hi))
            plevres[plevra][1].append((abs(mesi), hi - lo))
    kalyteri = max((1, -1), key=lambda s: (_diastimata_enosi(plevres[s][0]), s))
    kalypsi = _diastimata_enosi(plevres[kalyteri][0]) / mikos
    if kalypsi < p.elaxisti_kalypsi:
        return None
    vathi = [v for v, w in plevres[kalyteri][1] for _ in range(max(1, round(w / 0.05)))]
    vathos = statistics.median(vathi) * kalyteri
    return Seira(arxi=(a[0], a[1]), telos=(b[0], b[1]), vathos_m=vathos, kalypsi=kalypsi)


def _lorida(s: Seira) -> Polygon:
    ux, uy, _ = _monadiaio(s.arxi, s.telos)
    nx, ny = -uy * s.vathos_m, ux * s.vathos_m
    a, b = s.arxi, s.telos
    return Polygon([a, b, (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)])


def _kommatia(s: Seira, grammes: list[LineString], p: Parametroi) -> list[Kommati]:
    ux, uy, mikos = _monadiaio(s.arxi, s.telos)
    nx, ny = -uy, ux
    v = s.vathos_m
    mesi = LineString(
        [
            (s.arxi[0] + nx * v / 2, s.arxi[1] + ny * v / 2),
            (s.telos[0] + nx * v / 2, s.telos[1] + ny * v / 2),
        ]
    )
    sin_tol = math.sin(math.radians(p.anoxi_gonias_deg))
    tomes = [0.0, mikos]
    for g in grammes:
        c, d = g.coords[0], g.coords[1]
        vx, vy, _ = _monadiaio(c, d)
        if abs(ux * vx + uy * vy) > sin_tol:  # όχι κάθετη
            continue
        x = g.intersection(mesi)
        if isinstance(x, Point) and not x.is_empty:
            t = (x.x - s.arxi[0]) * ux + (x.y - s.arxi[1]) * uy
            if p.anoxi_m < t < mikos - p.anoxi_m:
                tomes.append(t)
    tomes.sort()
    katharo = [tomes[0]]
    for t in tomes[1:]:
        if t - katharo[-1] > p.anoxi_m:
            katharo.append(t)
    katharo[-1] = mikos  # η τελευταία τομή κοντά στο άκρο συγχωνεύεται με αυτό
    apotelesma = []
    for t0, t1 in pairwise(katharo):
        a = (s.arxi[0] + ux * t0, s.arxi[1] + uy * t0)
        b = (s.arxi[0] + ux * t1, s.arxi[1] + uy * t1)
        pts = [a, b, (b[0] + nx * v, b[1] + ny * v), (a[0] + nx * v, a[1] + ny * v)]
        if not Polygon(pts).exterior.is_ccw:
            pts = pts[::-1]
        apotelesma.append(
            Kommati(
                simeia=tuple((round(x, 6) + 0.0, round(y, 6) + 0.0) for x, y in pts),
                platos_m=round(t1 - t0, 3),
                vathos_m=round(abs(v), 3),
            )
        )
    return apotelesma


def anagnorisi(
    grammes_kouzinas: list[tuple[tuple[float, float], tuple[float, float]]],
    grammes_toixon: list[tuple[tuple[float, float], tuple[float, float]]],
    p: Parametroi,
    *,
    keimena: list[tuple[tuple[float, float], str]] | None = None,
    kykloi: list[tuple[float, float]] | None = None,
) -> tuple[list[Kouzina], list[Apokleismeni]]:
    """Κουζίνες από τμήματα (σε μέτρα). Επιστρέφει τις κουζίνες και τις ομάδες που απορρίφθηκαν (με λόγο)."""
    kouz = _enosi(grammes_kouzinas, p)
    toixoi = _enosi(grammes_toixon, p)
    seires: list[tuple[Seira, Polygon]] = []
    for g in kouz:
        if g.length < p.elaxisto_metopo_m:
            continue
        s = _seira(g, toixoi, p)
        if s is None:
            continue
        lor = _lorida(s)
        if any(lor.intersection(l2).area > 0.5 * min(lor.area, l2.area) for _, l2 in seires):
            continue  # γραμμή μέσα σε σειρά που ήδη βρέθηκε (διαχωριστικό, όχι μέτωπο)
        if any(
            _kateythinsi(s.arxi, s.telos) == _kateythinsi(s2.arxi, s2.telos)
            and lor.intersection(l2).area > p.anoxi_m * abs(s.vathos_m)
            for s2, l2 in seires
        ):
            continue  # παράλληλη λωρίδα που πέφτει πάνω σε άλλη: όχι δεύτερη σειρά πάγκου (π.χ. είδος υγιεινής)
        seires.append((s, lor))

    # σειρές που αγγίζονται → μία κουζίνα (ένωση συνιστωσών)
    goneas = list(range(len(seires)))

    def riza(i: int) -> int:
        while goneas[i] != i:
            goneas[i] = goneas[goneas[i]]
            i = goneas[i]
        return i

    for i in range(len(seires)):
        for j in range(i + 1, len(seires)):
            if seires[i][1].buffer(p.anoxi_m).intersects(seires[j][1]):
                goneas[riza(i)] = riza(j)
    omades: dict[int, list[int]] = {}
    for i in range(len(seires)):
        omades.setdefault(riza(i), []).append(i)

    kouzines: list[Kouzina] = []
    apokleismenes: list[Apokleismeni] = []
    for meli in omades.values():
        kz = Kouzina()
        for i in meli:
            s, _ = seires[i]
            kz.seires.append(s)
            for k in _kommatia(s, kouz, p):
                idio = next((j for j, k2 in enumerate(kz.kommatia) if _epikalypsi(k, k2) > 0.5), None)
                if idio is None:
                    kz.kommatia.append(k)
                else:
                    kz.kommatia[idio] = _me(kz.kommatia[idio], gonia=True)
        kz.kommatia = [_rolos(k, keimena or [], kykloi or [], p) for k in kz.kommatia]
        kz.kommatia.sort(key=lambda k: (round(k.kentro[0], 3), round(k.kentro[1], 3)))
        if len(kz.kommatia) < p.elaxista_kommatia or kz.mikos_m < p.elaxisto_mikos_m - p.anoxi_m:
            apokleismenes.append(
                Apokleismeni(
                    kentro=tuple(round(c, 3) + 0.0 for c in kz.kentro),  # type: ignore[arg-type]
                    mikos_m=round(kz.mikos_m, 3),
                    kommatia=len(kz.kommatia),
                    logos=(
                        f"{len(kz.kommatia)} κομμάτι(α), μήκος {kz.mikos_m:.2f} m: κάτω από τα όρια κουζίνας "
                        f"({p.elaxista_kommatia} κομμάτια, {p.elaxisto_mikos_m:.2f} m)· προς έλεγχο"
                    ),
                )
            )
            continue
        kouzines.append(kz)
    kouzines.sort(key=lambda k: (round(k.kentro[0], 3), round(k.kentro[1], 3)))
    apokleismenes.sort(key=lambda a: a.kentro)
    return kouzines, apokleismenes


def _epikalypsi(a: Kommati, b: Kommati) -> float:
    pa, pb = a.polygono, b.polygono
    return float(pa.intersection(pb).area / max(min(pa.area, pb.area), 1e-12))


def _me(k: Kommati, **allages: Any) -> Kommati:
    return Kommati(**{**k.__dict__, **allages})


def _rolos(
    k: Kommati, keimena: list[tuple[tuple[float, float], str]], kykloi: list[tuple[float, float]], p: Parametroi
) -> Kommati:
    pol = k.polygono
    roloi = sorted({r for (x, y), t in keimena if pol.contains(Point(x, y)) and (r := rolos_keimenou(t)) is not None})
    if len(roloi) == 1:
        return _me(k, rolos=roloi[0], kanonas_rolou="κείμενο του σχεδίου μέσα στο κομμάτι")
    if len(roloi) > 1:
        return _me(k, rolos=None, kanonas_rolou="περισσότερα κείμενα: " + ", ".join(roloi) + " — προς έλεγχο")
    if sum(1 for x, y in kykloi if pol.contains(Point(x, y))) >= p.elaxistoi_kykloi_estion:
        return _me(k, rolos="ΕΣΤΙΕΣ", kanonas_rolou=f"τουλάχιστον {p.elaxistoi_kykloi_estion} κύκλοι μέσα στο κομμάτι")
    return k
