"""Σκάλα με λοξά σκαλιά πάνω σε δοσμένο περίγραμμα (ευθεία, Γ ή Π), χωρίς πλατύσκαλα (pagonis-elegxoi#215).

Η σκάλα ορίζεται από δύο πράγματα του σχεδίου (όπως η «γραμμή βάδισης» του Revit / ArchiCAD):

* το **περίγραμμα** (πολύγωνο σε κάτοψη) όπου χωράει η σκάλα·
* την **εσωτερική γραμμή** (πολυγραμμή): η πλευρά του πυρήνα / φρεατίου, από την ακμή του πρώτου ρίχτι ως την
  ακμή του δαπέδου άφιξης.

Η **γραμμή βάδισης** είναι η εσωτερική γραμμή μετατοπισμένη κατά ``Kanones.patima_apo_esoterikh`` (0,60, ΦΕΚ Β΄
3985/2023, άρθρο 11 παρ. 4) προς το περίγραμμα, με στρογγυλές γωνίες. Η ακμή του σκαλιού ``i`` περνά από το σημείο
``s_i`` της γραμμής βάδισης (ίσα διαστήματα: ίδιο πάτημα στα 0,60) και από το σημείο ``u_i`` της εσωτερικής γραμμής.
Τα ``eutheia_akra`` πρώτα και τελευταία πατήματα μένουν ευθέα (``u = s``). Τα ενδιάμεσα μοιράζουν ομοιόμορφα την
εσωτερική διαδρομή που απομένει, ώστε το μικρότερο εσωτερικό πάτημα να είναι όσο γίνεται μεγαλύτερο.

Ο αριθμός των ριχτιών, αν δεν δοθεί, είναι ο **μεγαλύτερος** που τηρεί όλους τους κανόνες. Απόφαση Γιώργου 25/12/2026,
pagonis-elegxoi#792: «αν χωράνε περισσότερα σκαλιά, τηρώντας πάντοτε την νομοθεσία, … να βάλει περισσότερα».

Εδώ υπάρχει μόνο γεωμετρία (shapely). Η εγγραφή στο IFC γίνεται στο ``lopa_ifc``.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.geometry.base import BaseGeometry

from .kanonismos import KANONES, Evrima, Kanones, Skalopati, elegxos

_KOMMATIA_TOXOU = 64  # τμήματα ανά τεταρτοκύκλιο στη γραμμή βάδισης (ακρίβεια μήκους < 0,01 %)
_EPEKTASI = 1e-4  # προέκταση των ακμών πέρα από το περίγραμμα, για καθαρό κόψιμο
_KOPI = 1e-7  # πάχος της «τομής» στο κόψιμο του περιγράμματος
_ANOXI = 1e-5


@dataclass(frozen=True)
class Diataxi:
    """Τα δεδομένα του σχεδίου, σε μέτρα (κάτοψη) και απόλυτες στάθμες τελειωμένου δαπέδου."""

    perigramma: tuple[tuple[float, float], ...]
    esoteriki: tuple[tuple[float, float], ...]
    z_kato: float
    z_pano: float
    eutheia_akra: int = 1  # ΠΑΡ-01, χωρίς πηγή: ευθύ το πρώτο και το τελευταίο πάτημα
    richtia: int | None = None  # None: ο μεγαλύτερος αριθμός που τηρεί τους κανόνες

    def __post_init__(self) -> None:
        if self.z_pano <= self.z_kato:
            raise ValueError(f"z_pano {self.z_pano} ≤ z_kato {self.z_kato}")
        if len(self.esoteriki) < 2:
            raise ValueError("η εσωτερική γραμμή θέλει τουλάχιστον 2 σημεία")
        if len(self.perigramma) < 3:
            raise ValueError("το περίγραμμα θέλει τουλάχιστον 3 σημεία")
        if self.eutheia_akra < 0:
            raise ValueError("eutheia_akra < 0")


@dataclass
class Lysi:
    """Οι ακμές (μία ανά ρίχτι, από κάτω προς τα πάνω) και τα μετρημένα μεγέθη κάθε πατήματος."""

    richtia: int
    ypsos: float
    akmes: list[LineString]
    s: list[float]  # θέση κάθε ακμής πάνω στη γραμμή βάδισης
    u: list[float]  # θέση κάθε ακμής πάνω στην εσωτερική γραμμή
    skalopatia: list[Skalopati]
    evrimata: list[Evrima] = field(default_factory=list)

    @property
    def entaxei(self) -> bool:
        return not self.evrimata


class Geometria:
    """Περίγραμμα, εσωτερική γραμμή και γραμμή βάδισης μιας διάταξης."""

    def __init__(self, d: Diataxi, kanones: Kanones = KANONES) -> None:
        self.d = d
        self.perigramma = Polygon(d.perigramma)
        if not self.perigramma.is_valid or self.perigramma.area <= 0:
            raise ValueError("άκυρο περίγραμμα σκάλας")
        self.esoteriki = LineString(d.esoteriki)
        apostasi = kanones.patima_apo_esoterikh
        self.vadisi = self._vadisi(apostasi)

    def _vadisi(self, apostasi: float) -> LineString:
        """Η γραμμή βάδισης: μετατόπιση της εσωτερικής γραμμής προς το μέρος του περιγράμματος."""
        for prosimo in (-1.0, 1.0):
            g = self.esoteriki.offset_curve(prosimo * apostasi, quad_segs=_KOMMATIA_TOXOU, join_style="round")
            if isinstance(g, LineString) and not g.is_empty and self.perigramma.buffer(_ANOXI).contains(g):
                # το offset_curve κρατά τη φορά της αρχικής γραμμής (shapely ≥ 2)· έλεγχος για σιγουριά
                if Point(g.coords[0]).distance(Point(self.esoteriki.coords[0])) > Point(g.coords[-1]).distance(
                    Point(self.esoteriki.coords[0])
                ):
                    g = LineString(list(g.coords)[::-1])
                return g
        raise ValueError(f"η γραμμή βάδισης ({apostasi} από την εσωτερική γραμμή) δεν χωράει στο περίγραμμα")

    def akmi(self, s: float, u: float) -> LineString:
        """Η ακμή που περνά από το σημείο ``u`` της εσωτερικής γραμμής και το ``s`` της γραμμής βάδισης."""
        p = self.esoteriki.interpolate(u)
        q = self.vadisi.interpolate(s)
        dx, dy = q.x - p.x, q.y - p.y
        n = math.hypot(dx, dy)
        if n < _ANOXI:
            raise ValueError("η γραμμή βάδισης συμπίπτει με την εσωτερική γραμμή")
        dx, dy = dx / n, dy / n
        megisto = math.hypot(*_diastasi(self.perigramma)) * 2
        aktina = LineString([(p.x - dx * _ANOXI, p.y - dy * _ANOXI), (p.x + dx * megisto, p.y + dy * megisto)])
        return _kommati_pou_periexei(aktina.intersection(self.perigramma), q)

    def metatopisi(self, akmi: LineString, apostasi: float, pros: Point) -> LineString:
        """Η ακμή μετατοπισμένη κάθετα κατά ``apostasi`` προς το μέρος του ``pros``, κομμένη στο περίγραμμα."""
        if apostasi == 0:
            return akmi
        (x0, y0), (x1, y1) = akmi.coords[0], akmi.coords[-1]
        dx, dy = x1 - x0, y1 - y0
        n = math.hypot(dx, dy)
        nx, ny = -dy / n, dx / n
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        if (pros.x - mx) * nx + (pros.y - my) * ny < 0:
            nx, ny = -nx, -ny
        megisto = math.hypot(*_diastasi(self.perigramma))
        ox, oy = nx * apostasi, ny * apostasi
        ex, ey = dx / n * megisto, dy / n * megisto
        grammi = LineString([(x0 + ox - ex, y0 + oy - ey), (x1 + ox + ex, y1 + oy + ey)])
        return _kommati_pou_periexei(grammi.intersection(self.perigramma), Point(mx + ox, my + oy))

    def anamesa(self, a: LineString, b: LineString) -> Polygon:
        """Το κομμάτι του περιγράμματος ανάμεσα στις ακμές ``a`` και ``b`` (που δεν τέμνονται μέσα του)."""
        kopi = MultiLineString([_epektasi(a), _epektasi(b)]).buffer(_KOPI, cap_style="flat", join_style="mitre")
        komatia = self.perigramma.difference(kopi)
        geitonika = [
            k
            for k in getattr(komatia, "geoms", [komatia])
            if isinstance(k, Polygon) and k.distance(a) < _ANOXI and k.distance(b) < _ANOXI and k.area > _ANOXI**2
        ]
        if len(geitonika) != 1:
            raise ValueError(f"δεν βρέθηκε μονοσήμαντο κομμάτι ανάμεσα σε δύο ακμές ({len(geitonika)})")
        return Polygon(geitonika[0].exterior).simplify(_ANOXI)


def _diastasi(p: Polygon) -> tuple[float, float]:
    x0, y0, x1, y1 = p.bounds
    return x1 - x0, y1 - y0


def _epektasi(g: LineString) -> LineString:
    (x0, y0), (x1, y1) = g.coords[0], g.coords[-1]
    n = math.hypot(x1 - x0, y1 - y0)
    dx, dy = (x1 - x0) / n * _EPEKTASI, (y1 - y0) / n * _EPEKTASI
    return LineString([(x0 - dx, y0 - dy), (x1 + dx, y1 + dy)])


def _kommati_pou_periexei(g: BaseGeometry, simeio: Point) -> LineString:
    """Από την τομή γραμμής και περιγράμματος, το ευθύγραμμο κομμάτι που περνά από το ``simeio``."""
    komatia = [k for k in getattr(g, "geoms", [g]) if isinstance(k, LineString) and not k.is_empty]
    if not komatia:
        raise ValueError("η ακμή του σκαλιού βγαίνει έξω από το περίγραμμα")
    k = min(komatia, key=lambda x: x.distance(simeio))
    if k.distance(simeio) > _ANOXI:
        raise ValueError("η ακμή του σκαλιού δεν περνά από τη γραμμή βάδισης μέσα στο περίγραμμα")
    return LineString([k.coords[0], k.coords[-1]])


def _theseis(geo: Geometria, richtia: int, eutheia: int) -> tuple[list[float], list[float]]:
    """Οι θέσεις ``s`` (γραμμή βάδισης) και ``u`` (εσωτερική γραμμή) των ``richtia`` ακμών."""
    t = richtia - 1  # πατήματα· η τελευταία ακμή είναι το δάπεδο άφιξης
    lw, li = geo.vadisi.length, geo.esoteriki.length
    k = min(eutheia, t // 2)
    s = [lw * i / t for i in range(t + 1)]
    u0, u1 = s[k], li - (lw - s[t - k])
    u: list[float] = []
    for i in range(t + 1):
        if i <= k:
            u.append(s[i])
        elif i >= t - k:
            u.append(li - (lw - s[i]))
        else:
            u.append(u0 + (u1 - u0) * (i - k) / (t - 2 * k))
    return s, u


def lysi_gia(geo: Geometria, richtia: int, kanones: Kanones = KANONES) -> Lysi:
    """Η διάταξη με ``richtia`` ρίχτια και τα ευρήματα του κανονισμού (κενή λίστα = εντάξει)."""
    if richtia < 2:
        raise ValueError("θέλει τουλάχιστον 2 ρίχτια")
    d = geo.d
    ypsos = (d.z_pano - d.z_kato) / richtia
    s, u = _theseis(geo, richtia, d.eutheia_akra)
    akmes = [geo.akmi(si, ui) for si, ui in zip(s, u, strict=True)]
    skalopatia = [Skalopati(ypsos=ypsos, patima=s[i + 1] - s[i], esoteriko=u[i + 1] - u[i]) for i in range(richtia - 1)]
    ev = elegxos(skalopatia, kanones)
    for i in range(len(akmes) - 1):
        if akmes[i].intersects(akmes[i + 1]):
            ev.append(Evrima(i, "akmes", f"οι ακμές {i} και {i + 1} τέμνονται μέσα στο περίγραμμα"))
    if any(x < _ANOXI for x in (b - a for a, b in itertools.pairwise(u))):
        ev.append(Evrima(0, "esoteriko", "μηδενικό ή αρνητικό εσωτερικό πάτημα"))
    return Lysi(richtia, ypsos, akmes, s, u, skalopatia, ev)


def lyse(d: Diataxi, kanones: Kanones = KANONES) -> tuple[Lysi, list[Lysi]]:
    """Η επιλεγμένη λύση και όλες όσες δοκιμάστηκαν (για την αναφορά).

    Με ``d.richtia`` δοκιμάζεται μόνο αυτός ο αριθμός. Αλλιώς δοκιμάζονται όλοι οι αριθμοί που δίνουν ύψος
    ρίχτι μέσα στα όρια, και επιλέγεται ο μεγαλύτερος που τηρεί τους κανόνες. Καμία λύση → ``ValueError``.
    """
    geo = Geometria(d, kanones)
    h = d.z_pano - d.z_kato
    if d.richtia is not None:
        dokimes = [d.richtia]
    else:
        apo = max(2, math.ceil(h / kanones.ypsos_max - 1e-9))
        eos = max(apo, math.floor(h / kanones.ypsos_min + 1e-9))
        dokimes = list(range(apo, eos + 1))
    oles: list[Lysi] = []
    for n in dokimes:
        try:
            oles.append(lysi_gia(geo, n, kanones))
        except ValueError as e:
            oles.append(Lysi(n, h / n, [], [], [], [], [Evrima(0, "geometria", str(e))]))
    kales = [x for x in oles if x.entaxei]
    if not kales:
        lathi = "; ".join(f"{x.richtia} ρίχτια: {x.evrimata[0].minima}" for x in oles if x.evrimata)
        raise ValueError(f"καμία διάταξη δεν τηρεί τους κανόνες ({lathi})")
    return max(kales, key=lambda x: x.richtia), oles
