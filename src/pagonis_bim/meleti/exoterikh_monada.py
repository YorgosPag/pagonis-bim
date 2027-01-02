"""Θέση της εξωτερικής μονάδας κλιματισμού: σε εξωτερικό τοίχο του ακινήτου πάνω στον εξώστη, ποτέ στο στηθαίο.

Διαβάζει μόνο ό,τι έγραψε ο παραγωγός από το IFC (``balc_p`` ή ``balc``, ``walls``, ``etics``,
``parapets``, ``rooms``, ``anoigmata``) και τις εσωτερικές μονάδες που μόλις μπήκαν. Μία θέση είναι δεκτή όταν:

- **ολόκληρη** η πλάτη βλέπει τοίχο (ή τη μόνωσή του) που έχει πίσω του δωμάτιο του ακινήτου, στην απόσταση που
  ζητά ο κατασκευαστής·
- η μονάδα είναι μέσα στο ελεύθερο κομμάτι του εξώστη (όχι τοίχος, όχι στηθαίο)·
- οι αποστάσεις πίσω, δεξιά, αριστερά και μπροστά της είναι ελεύθερες·
- η μονάδα δεν στέκεται μπροστά σε άνοιγμα (βάθος ίσο με το ελάχιστο πλάτος διαδρομής)·
- η μονάδα δεν κόβει στα δύο τη διάβαση του εξώστη.

Από τις δεκτές κρατιέται εκείνη με τη μικρότερη γραμμή προς τις εσωτερικές μονάδες (άθροισμα ορθογώνιων
αποστάσεων στην κάτοψη). Όταν δεν υπάρχει καμία, επιστρέφεται ο λόγος: ο έλεγχος που έκοψε τη θέση που έφτασε πιο
μακριά. Το μήκος κάθε γραμμής το ελέγχει χωριστά η ``elegxos_grammwn``.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

Orth = tuple[float, float, float, float]
Akmi = tuple[tuple[float, float], tuple[float, float], tuple[float, float]]

LOGOS_TOIXOS = "κανένας εξωτερικός τοίχος του ακινήτου δεν έχει αρκετό μήκος πάνω στον εξώστη"
LOGOS_ANOIGMA = "κάθε θέση σε τοίχο είναι μπροστά σε άνοιγμα"
LOGOS_STHITHAIO = "σε κάθε θέση η μονάδα πέφτει πάνω στο στηθαίο ή έξω από τον εξώστη"
LOGOS_APOSTASEIS = "δεν μένουν ελεύθερες οι αποστάσεις του κατασκευαστή γύρω από τη μονάδα"
LOGOS_DIAVASH = "κάθε θέση σε τοίχο κλείνει τη διάβαση του εξώστη"
# με τη σειρά των ελέγχων στη ``vres_thesi``
LOGOI = (LOGOS_TOIXOS, LOGOS_STHITHAIO, LOGOS_APOSTASEIS, LOGOS_ANOIGMA, LOGOS_DIAVASH)


@dataclass(frozen=True)
class Diastaseis:
    """Όλα τα μήκη σε μονάδες σελίδας."""

    mhkos: float
    vathos: float
    piso: float
    plai: float
    zwnh: float
    diadromi: float
    paxos_toixou: float
    paxos_monwshs: float
    paxos_sthithaiou: float
    vima: float
    ek: float
    tol: float


@dataclass(frozen=True)
class Thesi:
    monada: Orth
    zwnh: Orth
    grammes: tuple[float, ...]

    @property
    def grammi(self) -> float:
        return sum(self.grammes)


@dataclass(frozen=True)
class OriaGrammis:
    """Όρια της ψυκτικής γραμμής σε μέτρα. ``synoliko``: άθροισμα προς όλες τις εσωτερικές (multi-split)."""

    elaxisto: float
    megisto: float
    ypsometriki: float
    synoliko: float | None = None


def elegxos_grammwn(grammes: Sequence[float], ypsometriki: float, oria: OriaGrammis) -> list[str]:
    """Μία πρόταση για κάθε όριο που παραβιάζεται. ``grammes``: μήκος προς κάθε εσωτερική μονάδα, σε μέτρα."""
    out = []
    if grammes and max(grammes) > oria.megisto:
        out.append(f"η ψυκτική γραμμή είναι {max(grammes):.1f} m, πάνω από το όριο {oria.megisto:g} m")
    if grammes and min(grammes) < oria.elaxisto:
        out.append(f"η ψυκτική γραμμή είναι {min(grammes):.1f} m, κάτω από το ελάχιστο {oria.elaxisto:g} m")
    if oria.synoliko is not None and round(sum(grammes), 1) > oria.synoliko:
        out.append(f"οι ψυκτικές γραμμές είναι συνολικά {sum(grammes):.1f} m, πάνω από το όριο {oria.synoliko:g} m")
    if grammes and ypsometriki > oria.ypsometriki:
        out.append(f"η υψομετρική διαφορά είναι {ypsometriki:.1f} m, πάνω από το όριο {oria.ypsometriki:g} m")
    return out


def _polygona(g: BaseGeometry) -> list[Polygon]:
    if isinstance(g, Polygon):
        return [] if g.is_empty else [g]
    return [q for q in getattr(g, "geoms", []) if isinstance(q, Polygon) and not q.is_empty]


def _orth(r: Sequence[float]) -> Polygon:
    return box(min(r[0], r[2]), min(r[1], r[3]), max(r[0], r[2]), max(r[1], r[3]))


def _exwsths(d: Mapping[str, Any], balc: Sequence[float]) -> BaseGeometry:
    """Όλο το σχήμα του εξώστη (``balc_p``)· σε παλιότερο αρχείο χωρίς αυτό, το ορθογώνιο ``balc``."""
    p = d.get("balc_p") or []
    return Polygon(p).buffer(0) if len(p) >= 3 else _orth(balc)


def _ktirio(d: Mapping[str, Any], domatia: BaseGeometry, di: Diastaseis) -> BaseGeometry:
    """Τοίχοι και μόνωση ως ένα σχήμα· οι αρμοί ανάμεσα στα κομμάτια κλείνουν.

    Κάθε κομμάτι μόνωσης έρχεται ως ορθογώνιο περίγραμμα. Όταν στρίβει σε γωνία, το περίγραμμα σκεπάζει και τοίχο
    ή κενό: κρατιέται μόνο ό,τι μένει έξω από τοίχους και δωμάτια και έχει πάχος μόνωσης.
    """
    toixoi = unary_union([Polygon(w["p"]).buffer(0) for w in d.get("walls") or [] if len(w["p"]) >= 3])
    meri: list[BaseGeometry] = [toixoi]
    for e in d.get("etics") or []:
        ypoloipo = _polygona(_orth(e).difference(toixoi).difference(domatia))
        meri += [q for q in ypoloipo if q.buffer(-di.paxos_monwshs / 2 - 0.1 * di.ek).is_empty]
    armos = 0.5 * di.ek
    return unary_union(meri).buffer(armos, join_style=2).buffer(-armos, join_style=2).simplify(0.1 * di.ek)


def _sthithaia(d: Mapping[str, Any], ktirio: BaseGeometry, di: Diastaseis) -> BaseGeometry:
    """Τα κιγκλιδώματα. Περίγραμμα πιο φαρδύ από στηθαίο = κιγκλίδωμα που στρίβει: μετρούν οι πλευρές του
    που δεν ακουμπούν στο κτίριο."""
    meri: list[BaseGeometry] = []
    konta = ktirio.buffer(di.paxos_monwshs)
    for p in d.get("parapets") or []:
        o = _orth(p)
        if o.buffer(-di.paxos_sthithaiou / 2 - 0.1 * di.ek).is_empty:
            meri.append(o)
            continue
        c = list(o.exterior.coords)
        for a, b in pairwise(c):
            plevra = LineString([a, b])
            if plevra.intersection(konta).length < plevra.length / 2:
                meri.append(plevra.buffer(di.paxos_sthithaiou, cap_style=2).intersection(o))
    return unary_union(meri)


def _anoigmata(d: Mapping[str, Any]) -> list[LineString]:
    grammes = [a.get("line") or [] for a in d.get("anoigmata") or []]
    return [LineString([(g[0], g[1]), (g[2], g[3])]) for g in grammes if len(g) == 4 and g[:2] != g[2:]]


def _eleythera(
    balc: BaseGeometry,
    ktirio: BaseGeometry,
    domatia: BaseGeometry,
    sthithaia: BaseGeometry,
    anoigmata: list[LineString],
) -> BaseGeometry:
    """Το κομμάτι του εξώστη όπου μπορεί να σταθεί κάτι· αν ένα άνοιγμα του ακινήτου βγάζει σε αυτό, μόνο εκείνο."""
    ola = _polygona(balc.difference(ktirio).difference(domatia).difference(sthithaia))
    pros = [q for q in ola if any(_vgazei(a, q, ktirio) for a in anoigmata)]
    return MultiPolygon(pros or ola)


def _vgazei(a: LineString, q: Polygon, ktirio: BaseGeometry) -> bool:
    """Από τη μέση του ανοίγματος φτάνεις στο ``q`` χωρίς να περάσεις μέσα από τοίχο."""
    m = a.interpolate(0.5, normalized=True)
    n = q.exterior.interpolate(q.exterior.project(m))
    apostasi = float(m.distance(q))
    return apostasi <= float(a.length) and float(LineString([m, n]).intersection(ktirio).length) <= apostasi / 2


def _akmes(ktirio: BaseGeometry, di: Diastaseis, elaxisto: float | None = None) -> Iterator[Akmi]:
    """Οι ευθείες πλευρές (παράλληλες στους άξονες της σελίδας) που χωρούν τη μονάδα, με το κάθετο προς τα έξω.

    ``elaxisto``: κατώτατο μήκος πλευράς· προεπιλογή το μήκος της μονάδας (``di.mhkos``).
    """
    katofli = di.mhkos if elaxisto is None else elaxisto
    for q in _polygona(ktirio):
        for dakt in (q.exterior, *q.interiors):
            c = list(dakt.coords)
            for a, b in pairwise(c):
                dx, dz = b[0] - a[0], b[1] - a[1]
                if max(abs(dx), abs(dz)) < katofli or min(abs(dx), abs(dz)) > 0.5 * di.ek:
                    continue
                n = (0.0, 1.0) if abs(dx) > abs(dz) else (1.0, 0.0)
                m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                if ktirio.contains(Point(m[0] + n[0] * di.ek, m[1] + n[1] * di.ek)):
                    n = (-n[0], -n[1])
                yield (a[0], a[1]), (b[0], b[1]), n


def _lorida(a: tuple[float, float], b: tuple[float, float], n: tuple[float, float], apo: float, eos: float) -> Orth:
    """Το ορθογώνιο πάνω στην πλευρά ``a``–``b``, από ``apo`` ως ``eos`` κατά το κάθετο ``n``."""
    xs = [p[0] + n[0] * v for p in (a, b) for v in (apo, eos)]
    zs = [p[1] + n[1] * v for p in (a, b) for v in (apo, eos)]
    return min(xs), min(zs), max(xs), max(zs)


def _kleinei(eleythera: BaseGeometry, monada: BaseGeometry, di: Diastaseis) -> bool:
    """Ο χώρος όπου περνά άνθρωπος (πλάτος ``diadromi``) κόβεται σε κομμάτια ή χάνεται."""
    misi = di.diadromi / 2 - 0.1 * di.ek
    meta = _polygona(eleythera.difference(monada).buffer(-misi))
    return any(sum(m.intersects(q) for m in meta) != 1 for q in _polygona(eleythera.buffer(-misi)))


def _megalyteri_grammi(g: BaseGeometry) -> float:
    """Το μήκος του πιο μακριού συνεχόμενου κομματιού ευθείας μέσα στο ``g`` (όχι το άθροισμα ασύνδετων κομματιών)."""
    if g.is_empty:
        return 0.0
    if isinstance(g, LineString):
        return float(g.length)
    return max((float(m.length) for m in getattr(g, "geoms", []) if isinstance(m, LineString)), default=0.0)


def _megistos_toixos(ktirio: BaseGeometry, domatia: BaseGeometry, exwsths: Polygon, di: Diastaseis) -> float | None:
    """Το πιο μακρύ συνεχόμενο μήκος τοίχου πάνω στον εξώστη με δωμάτιο του ακινήτου πίσω του σε όλο του το μήκος,
    χωρίς το κατώτατο όριο μήκους της μονάδας (``_akmes`` με ``elaxisto=0``). Κάθε πλευρά κρίνεται με την πραγματική
    τομή «πάνω στον εξώστη» ∩ «δωμάτιο πίσω»· κρατιέται το πιο μακρύ συνεχόμενο κομμάτι, όχι το άθροισμα ασύνδετων.
    Ο εξώστης μετρά με τα ακριβή του άκρα, γιατί δεν συνεχίζει μετά από αυτά.
    ``None`` όταν κανένας τοίχος δεν βλέπει τον εξώστη με δωμάτιο πίσω (κοινό μήκος κάτω από ``di.ek``), ή όταν
    βρέθηκε αρκετό μήκος (οπότε ο λόγος ``LOGOS_TOIXOS`` δεν θα έπρεπε να ισχύει και το μήνυμα μένει χωρίς αριθμό)."""
    megisto = 0.0
    for a, b, n in _akmes(ktirio, di, elaxisto=0.0):
        pros = box(*_lorida(a, b, n, di.piso, di.piso + di.vathos)).intersection(exwsths)
        if pros.is_empty:
            continue
        piso = box(*_lorida(a, b, n, -di.paxos_toixou, 0.0)).intersection(domatia)
        if piso.is_empty:
            continue
        koino = LineString([a, b]).intersection(_skia(pros, n, di, platos=0.0)).intersection(_skia(piso, n, di))
        megisto = max(megisto, _megalyteri_grammi(koino))
    return megisto if di.ek <= megisto < di.mhkos else None


def vres_thesi(
    d: Mapping[str, Any], balc: Sequence[float], eswterikes: Sequence[Orth], di: Diastaseis
) -> tuple[Thesi | None, str, float | None]:
    """Η καλύτερη θέση και κενός λόγος, ή ``None`` και ο λόγος που δεν βρέθηκε. Το τρίτο στοιχείο είναι το
    μεγαλύτερο διαθέσιμο μήκος τοίχου όταν ο λόγος είναι ``LOGOS_TOIXOS``, αλλιώς ``None``."""
    domatia = unary_union([Polygon(r["p"]).buffer(0) for r in d.get("rooms") or [] if len(r.get("p") or []) >= 3])
    ktirio = _ktirio(d, domatia, di)
    anoigmata = _anoigmata(d)
    sthithaia = _sthithaia(d, ktirio, di)
    exwsths = _exwsths(d, balc)
    eleythera = _eleythera(exwsths, ktirio, domatia, sthithaia, anoigmata)
    mprosta = [
        a.buffer(a.distance(eleythera) + di.diadromi, cap_style=2)
        for a in anoigmata
        if a.distance(eleythera) <= di.paxos_toixou
    ]
    anoxi = eleythera.buffer(0.5 * di.ek, join_style=2)  # ως 5 χιλ. ακμή στηθαίου δεν κόβει τον αέρα γύρω
    kentra = [((e[0] + e[2]) / 2, (e[1] + e[3]) / 2) for e in eswterikes]
    kalyteri: tuple[tuple[float, float, float], Thesi] | None = None
    vathmos = 0  # πόσους ελέγχους πέρασε η καλύτερη απορριφθείσα θέση
    for a, b, n in _akmes(ktirio, di):
        mhkos = abs(b[0] - a[0]) + abs(b[1] - a[1])
        u = ((b[0] - a[0]) / mhkos, (b[1] - a[1]) / mhkos)
        perithorio = mhkos - di.mhkos
        vimata = [min(i * di.vima, perithorio) for i in range(int(perithorio / di.vima) + 2)]
        for s in dict.fromkeys(vimata):
            p = (a[0] + u[0] * s, a[1] + u[1] * s)
            q = (p[0] + u[0] * di.mhkos, p[1] + u[1] * di.mhkos)
            monada = _lorida(p, q, n, di.piso, di.piso + di.vathos)
            g = box(*monada)
            # η πλάτη πάνω στον εξώστη, σε τοίχο με δωμάτιο του ακινήτου από πίσω σε όλο το μήκος
            if g.intersection(exwsths).area < g.area / 2:
                continue
            piso = box(*_lorida(p, q, n, -di.paxos_toixou, 0.0)).intersection(domatia)
            if piso.is_empty or LineString([p, q]).intersection(_skia(piso, n, di)).length < di.mhkos - di.ek:
                continue
            zwnh = _lorida(p, q, n, di.piso + di.vathos, di.piso + di.vathos + di.zwnh)
            p1 = (p[0] - u[0] * di.plai, p[1] - u[1] * di.plai)
            q1 = (q[0] + u[0] * di.plai, q[1] + u[1] * di.plai)
            gyro = box(*_lorida(p1, q1, n, 0.0, di.piso + di.vathos + di.zwnh))
            perase = 1
            for ok in (
                g.difference(eleythera).area <= di.tol,
                gyro.difference(anoxi).area <= di.tol,
                all(g.intersection(m).area <= di.tol for m in mprosta),
            ):
                if not ok:
                    break
                perase += 1
            vathmos = max(vathmos, perase)
            if perase < len(LOGOI) - 1 or _kleinei(eleythera, g, di):
                continue
            # από τη μέση της πλάτης της μονάδας
            mesi = ((p[0] + q[0]) / 2 + n[0] * di.piso, (p[1] + q[1]) / 2 + n[1] * di.piso)
            grammes = tuple(abs(mesi[0] - k[0]) + abs(mesi[1] - k[1]) for k in kentra)
            seira = (round(sum(grammes), 3), round(monada[0], 3), round(monada[1], 3))
            if kalyteri is None or seira < kalyteri[0]:
                kalyteri = (seira, Thesi(monada, zwnh, grammes))
    if kalyteri is not None:
        return kalyteri[1], "", None
    logos = LOGOI[vathmos]
    megistos = _megistos_toixos(ktirio, domatia, exwsths, di) if logos == LOGOS_TOIXOS else None
    return None, logos, megistos


def _skia(piso: BaseGeometry, n: tuple[float, float], di: Diastaseis, platos: float | None = None) -> BaseGeometry:
    """Το κομμάτι δωματίου πίσω από τον τοίχο, προβεβλημένο ως την όψη· κλείνει τα πάχη των εσωτερικών τοίχων.

    ``platos``: πόσο φαρδαίνει κάθε άκρο· προεπιλογή το μισό πάχος τοίχου, 0 για ακριβή άκρα.
    """
    orth = [q.bounds for q in _polygona(piso)]
    if platos is None:
        platos = di.paxos_toixou / 2
    return unary_union(
        [
            box(o[0] - platos, o[1] - di.paxos_toixou, o[2] + platos, o[3] + di.paxos_toixou)
            if n[0] == 0
            else box(o[0] - di.paxos_toixou, o[1] - platos, o[2] + di.paxos_toixou, o[3] + platos)
            for o in orth
        ]
    )
