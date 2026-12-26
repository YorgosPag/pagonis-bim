"""ΘΚΕ-04 (ADR-0006): κλειστό κέλυφος και μόνωση κάθε όψης προς τα έξω, ανά όροφο, από το IFC.

1. **Κλειστό κέλυφος** (`KEL-ANOIXTO`): σε κάθε ύψος τομής του ορόφου, κανείς δεν φτάνει από έξω (ή από ημιυπαίθριο)
   σε εσωτερικό IfcSpace χωρίς να περάσει τοίχο, υποστύλωμα, δοκό ή κούφωμα. Τα κουφώματα μεγαλώνουν κατά μήκος του
   τοίχου όσο ο αρμός συναρμογής· κενά ως ``anoxi_kenou_m`` θεωρούνται επαφή. Αναφέρεται το στενότερο σημείο.
2. **Μόνωση** (`KEL-MONOSI-LEIPEI`): κάθε όψη τοίχου, υποστυλώματος ή δοκού με κλειστό χώρο από πίσω και «έξω» ή
   ημιυπαίθριο μπροστά έχει θερμομόνωση. Όχι χαμηλά στηθαία, ελεύθερα υποστυλώματα, πτερύγια.
   `KEL-MONOSI-ORFANI`: μόνωση χωρίς τοίχο, δοκό, πλάκα ή κούφωμα πίσω της. `KEL-MONOSI-PERITTI` (προειδοποίηση):
   μόνωση πάνω σε χαμηλό στηθαίο ή ελεύθερο υποστύλωμα.

Μόνο σημασιολογία IFC (IfcSpace, Pset_SpaceCommon.IsExternal, `einai_monosi`, στάθμες ορόφων), κανένα όνομα έργου.
Ίδιο IFC και ίδιες παράμετροι ⇒ ίδια bytes.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from dataclasses import asdict, dataclass, fields
from itertools import pairwise
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as placement
import ifcopenshell.util.unit as uu
import numpy as np
import shapely
from shapely.geometry import Polygon, box

from ..dedomena3d.stathmes import orofoi_kosmou, orofos_tou
from ..plegma import plegmata
from .elegxos import _keli, _md, _se_bytes, einai_monosi
from .tomes import Anoigma, Pinakas, Soma, anoigma, enosi, kelyfi, me_ixnos, meli, tomes

PROSARMOGEAS = "pagonis_bim.keluphos.kanonas 1.0"
ARXEIO = "kelyfos_kanonas.json"
ARXEIO_MD = "kelyfos_kanonas.md"
KODIKOI = ("KEL-ANOIXTO", "KEL-MONOSI-LEIPEI", "KEL-MONOSI-ORFANI", "KEL-MONOSI-PERITTI")
_PROEIDOPOIISEIS = ("KEL-MONOSI-PERITTI",)
_DOMIKA = ("IfcWall", "IfcColumn", "IfcBeam")
_PLAKES = ("IfcSlab", "IfcRoof", "IfcFooting")
_KOUFOMATA = ("IfcWindow", "IfcDoor", "IfcCurtainWall")
_FOREIS_MONOSIS = ("IfcCovering", "IfcBuildingElementPart", "IfcBuildingElementProxy")
_METATOPISI_M = 0.0013  # η τομή αποφεύγει τις στρογγυλές στάθμες, όπου ακουμπούν δύο στοιχεία

_PERITHORIO_LAIMOU_M = 0.004
_MEGISTA_ANOIGMATA = 50  # ανά ύψος τομής
_EPAFI_AKMIS_M = 0.002  # δείγμα πάνω σε ακμή της τομής (στρογγυλεμένη στο χιλιοστό)


@dataclass(frozen=True)
class Parametroi:
    """Παράμετροι (ΠΑΡ-01), όλες «χωρίς πηγή» (ρυθμίσεις του γραφείου)· αλλάζουν από αρχείο ρυθμίσεων (JSON)."""

    # ύψη τομής πάνω από τη στάθμη του ορόφου (απόφαση 26/12/2026)
    ypsi_tomis_m: tuple[float, ...] = (0.5, 1.2, 1.9)
    # κενό ως τόσο ανάμεσα σε δύο στοιχεία θεωρείται επαφή (ανοχή σχεδίασης)
    anoxi_kenou_m: float = 0.024
    # προέκταση κουφώματος κατά μήκος του τοίχου: αρμός συναρμογής 3 εκ. ανά πλευρά + ανοχή
    armos_koufomatos_m: float = 0.036
    # διαρροή μικρότερη από αυτό το εμβαδό μέσα στον χώρο αγνοείται
    elaxisto_emvado_diarrois_m2: float = 0.02
    # ζώνη κάτω από την επόμενη στάθμη όπου δεν ελέγχονται όψεις (πάχος πλάκας)
    zoni_plakas_m: float = 0.20
    # βάθος λωρίδας μπροστά από την όψη όπου αναμένεται η μόνωση
    paxos_monosis_m: float = 0.10
    # η μόνωση πρέπει να βρεθεί ως αυτή την απόσταση από την όψη
    apostasi_monosis_m: float = 0.05
    # λεπτότερο υλικό δεν μετρά ως μόνωση
    elaxisto_paxos_monosis_m: float = 0.01
    # ακάλυπτο μήκος / ύψος κάτω από αυτά δεν αναφέρεται
    elaxisto_mikos_m: float = 0.08
    elaxisto_ypsos_m: float = 0.035
    vima_m: float = 0.05
    # πόσο πίσω από την όψη πρέπει να βρίσκεται το κλειστό περίγραμμα
    vathos_klistou_m: float = 0.30
    # τμήμα του περιγράμματος στενότερο από αυτό είναι πτερύγιο, όχι κλειστός χώρος
    platos_pterygiou_m: float = 0.40
    # αρμοί ως το διπλάσιο αυτού ανάμεσα σε τοίχους, κουφώματα και χώρους κλείνουν στο κλειστό περίγραμμα
    kleisimo_perigrammatos_m: float = 0.04
    # κλειστό περίγραμμα με λιγότερο εσωτερικό χώρο από αυτό δεν μετρά
    elaxisto_emvado_klistou_m2: float = 0.5
    # το άνοιγμα ψάχνει τον τοίχο του ως τόσο κατά μήκος και κάθετα από το κούφωμα, και γεμίζει με αυτό το περιθώριο
    anoigma_kata_mikos_m: float = 0.08
    anoigma_kata_platos_m: float = 0.22
    anoigma_perithorio_m: float = 0.05
    # κούφωμα βαθύτερο από αυτό, που δεν γεμίζει τόσο μέρος του ορθογωνίου του, κλείνει μόνο όπου υπάρχει (π.χ. Π, Γ)
    megisto_vathos_koufomatos_m: float = 0.50
    elaxisti_plirosi_koufomatos: float = 0.90
    # επιφάνεια με μεγαλύτερη κλίση από την κατακόρυφο (π.χ. κεκλιμένη κάτω παρειά δοκού) δεν είναι όψη
    megisti_klisi_opsis_moires: float = 30.0
    # στοιχείο με άνω παρειά χαμηλότερα από αυτό (από το δάπεδο), χωρίς τίποτα από πάνω, είναι χαμηλό στηθαίο
    ypsos_stithaiou_m: float = 1.50
    # μπροστά και πίσω από κούφωμα, στο πλάτος του, δεν ζητείται μόνωση
    zoni_koufomatos_m: float = 0.45
    # μόνωση μακρύτερα από αυτό από κάθε στοιχείο είναι ορφανή
    apostasi_orfanis_m: float = 0.20
    elaxisto_emvado_orfanis_m2: float = 0.005
    # περιοχές [x0, y0, x1, y1] (μ., κόσμος) που δεν είναι «έξω»: μεσοτοιχία, όμορο κτίριο εκτός μοντέλου
    mesotoixies: tuple[tuple[float, float, float, float], ...] = ()
    pigi: str = "χωρίς πηγή"

    def elegxos(self) -> None:
        if not self.ypsi_tomis_m or min(self.ypsi_tomis_m) <= 0:
            raise ValueError("ypsi_tomis_m: θέλει τουλάχιστον ένα θετικό ύψος")
        if not 0.0 <= self.megisti_klisi_opsis_moires < 90.0:
            raise ValueError(f"megisti_klisi_opsis_moires εκτός [0, 90): {self.megisti_klisi_opsis_moires}")
        for f in fields(self):
            v = getattr(self, f.name)
            if f.name != "megisti_klisi_opsis_moires" and isinstance(v, float) and not 0.0 <= v <= 5.0:
                raise ValueError(f"{f.name} εκτός [0, 5]: {v}")
        for onoma in ("vima_m", "apostasi_monosis_m", "paxos_monosis_m", "elaxisto_ypsos_m"):
            if getattr(self, onoma) < 0.005:
                raise ValueError(f"{onoma} κάτω από 5 χιλ.: {getattr(self, onoma)}")
        for m in self.mesotoixies:
            if len(m) != 4 or m[0] >= m[2] or m[1] >= m[3]:
                raise ValueError(f"mesotoixies: αναμένεται [x0, y0, x1, y1] με x0 < x1, y0 < y1: {list(m)}")


def fortose_parametrous(p: Path | None) -> Parametroi:
    """Προεπιλογές ← αρχείο ρυθμίσεων έργου (JSON, προαιρετικό)."""
    if p is None:
        return Parametroi()
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        raise ValueError("ρυθμίσεις: αναμένεται αντικείμενο JSON")
    typoi = {f.name: getattr(Parametroi(), f.name) for f in fields(Parametroi)}
    agnosta = set(d) - set(typoi)
    if agnosta:
        raise ValueError(f"άγνωστα κλειδιά στις ρυθμίσεις: {sorted(agnosta)}")
    try:
        for k, v in d.items():
            if k == "mesotoixies":
                d[k] = tuple(tuple(float(x) for x in m) for m in v)
            elif k == "ypsi_tomis_m":
                d[k] = tuple(float(x) for x in v)
            elif isinstance(typoi[k], float):
                d[k] = float(v)
    except (TypeError, ValueError) as e:
        raise ValueError(f"ρυθμίσεις, {k}: {e}") from e
    r = Parametroi(**d)
    r.elegxos()
    return r


@dataclass
class Montelo:
    """Ό,τι χρειάζεται ο έλεγχος, σε μέτρα και συντεταγμένες κόσμου."""

    domika: list[Soma]
    plakes: list[Soma]
    monoseis: list[Soma]
    anoigmata: list[Anoigma]
    esoterikoi: list[Soma]
    exoterikoi: list[Soma]
    xoris_sxima: list[tuple[str | None, str]]  # χώροι χωρίς γεωμετρία: (GlobalId ορόφου, όνομα)
    perigrammata: list[tuple[Soma, Any]]  # χώροι που δεν μετρούν, ως περίγραμμα άλλων: (χώρος, ό,τι δεν καλύπτουν)


@dataclass(frozen=True)
class Orofos:
    global_id: str
    onoma: str | None
    kato: float
    pano: float | None  # η επόμενη στάθμη


# ---------------------------------------------------------------- «έξω»


def _stathera(o: Iterable[float]) -> list[float]:
    return [round(float(x), 3) + 0.0 for x in o]


class _Epipedo:
    """Η κάτοψη σε ένα ύψος: εμπόδια, εσωτερικοί και εξωτερικοί χώροι, και ό,τι φτάνει κανείς από έξω."""

    def __init__(self, m: Montelo, p: Parametroi, z: float, plaisio: Any) -> None:
        self.p, self.plaisio = p, plaisio
        self.domika = tomes(m.domika, z)
        self.anoigmata = [a for a in m.anoigmata if a.kato < z < a.pano]
        self.xoroi = [(s, s.tomi(z)) for s in m.esoterikoi]
        self.mesa = enosi(g for _, g in self.xoroi)
        self.imiypaithrioi = tomes(m.exoterikoi, z)
        self.mesotoixies = enosi(box(*b) for b in p.mesotoixies)
        self.empodia = enosi(
            [self.domika, self.mesotoixies, *(a.orthogonio(p.armos_koufomatos_m) for a in self.anoigmata)]
        ).buffer(p.anoxi_kenou_m / 2, join_style="mitre")

    def exo(self, empodia: Any) -> Any:
        """Τα τμήματα του ελεύθερου επιπέδου που φτάνουν στο όριο του πλαισίου ή σε ημιυπαίθριο."""
        eleythero = meli(self.plaisio.difference(empodia))
        orio = self.plaisio.exterior
        imi = self.imiypaithrioi.buffer(-0.05)
        return enosi(g for g in eleythero if g.intersects(orio) or g.intersection(imi).area > 0.05)

    def diarroi(self, exo: Any) -> Any:
        d = exo.intersection(self.mesa.buffer(-0.02))
        return enosi(g for g in meli(d) if g.area > self.p.elaxisto_emvado_diarrois_m2)


def _laimoi(e: _Epipedo, empodia: Any) -> tuple[float, list[Any], Any]:
    """(πλάτος στο στενότερο σημείο, οι λαιμοί, ο χώρος που ανοίγει), για τη φαρδύτερη διαδρομή από έξω προς τα μέσα.

    Μεγαλώνουμε τα εμπόδια ώσπου να κλείσει η διαρροή (διχοτόμηση): η τελευταία ακτίνα που περνά είναι το μισό του
    στενότερου σημείου. Λαιμός = ό,τι περνούσε με αυτή την ακτίνα και ένωνε το «έξω» με τον χώρο που χωρίστηκε.
    """
    lo, hi = 0.0, 0.05
    while not e.diarroi(e.exo(empodia.buffer(hi))).is_empty:
        lo, hi = hi, hi * 2
    while hi - lo > 0.0005:
        mesi = (lo + hi) / 2
        if e.diarroi(e.exo(empodia.buffer(mesi))).is_empty:
            hi = mesi
        else:
            lo = mesi
    prin = e.exo(empodia.buffer(lo) if lo else empodia)
    diarroi = e.diarroi(prin)
    megala = empodia.buffer(hi + _PERITHORIO_LAIMOU_M)
    exo = e.exo(megala)
    mesa = enosi(
        g
        for g in meli(e.plaisio.difference(megala))
        if g.intersection(diarroi).area > 1e-6 and g.intersection(exo).area < 1e-9
    )
    ymenas = hi + _PERITHORIO_LAIMOU_M - lo + 0.0002  # λεπτή λωρίδα γύρω από κάθε εμπόδιο, όχι λαιμός
    ypoloipo = meli(prin.difference(enosi([exo, mesa]).buffer(ymenas)))
    laimoi = [g for g in ypoloipo if g.distance(exo) < 2 * ymenas and g.distance(mesa) < 2 * ymenas]
    return 2 * lo + e.p.anoxi_kenou_m, laimoi, mesa if laimoi else diarroi


def anoixto_kelyfos(e: _Epipedo) -> list[dict[str, Any]]:
    """Όλα τα ανοίγματα του κελύφους σε αυτό το ύψος, από το φαρδύτερο· καθένα κλείνει πριν ψάξουμε το επόμενο."""
    empodia, ap = e.empodia, []
    while not e.diarroi(e.exo(empodia)).is_empty:
        platos: float | None
        laimoi: list[Any]
        if empodia.is_empty:  # κανένα στοιχείο σε αυτό το ύψος: ούτε στενό σημείο υπάρχει
            platos, laimoi, stoxos = None, [], e.diarroi(e.exo(empodia))
        else:
            platos, laimoi, stoxos = _laimoi(e, empodia)
        xoroi = sorted(
            (s.onoma or s.kleidi, s.kleidi)
            for s, g in e.xoroi
            if g.intersection(stoxos).area > e.p.elaxisto_emvado_diarrois_m2
        )
        for g in laimoi or [stoxos]:
            c = g.centroid if laimoi else g.representative_point()
            ap.append(
                {
                    "thesi": (c.x, c.y),
                    "platos_m": None if platos is None else round(platos, 3),
                    "xoroi": [{"onoma": o, "global_id": k} for o, k in xoroi],
                }
            )
        if (
            platos is None or not laimoi or len(ap) >= _MEGISTA_ANOIGMATA
        ):  # χωρίς λαιμό (λείπει ο τοίχος) δεν υπάρχει τι να κλείσει
            break
        empodia = enosi([empodia, *(g.buffer(platos / 2 + 0.02) for g in laimoi)])
    return ap


# ---------------------------------------------------------------- μόνωση


class _Perigramma:
    """Ό,τι ισχύει για όλο τον όροφο: κλειστό περίγραμμα, ανοίγματα σε όλο το πάχος, χαμηλά και ελεύθερα στοιχεία."""

    def __init__(self, m: Montelo, p: Parametroi, o: Orofos) -> None:
        z = o.kato + max(p.ypsi_tomis_m) + _METATOPISI_M
        self.anoigmata = [a for a in m.anoigmata if a.kato < z and a.pano > o.kato + 0.05]
        domika = tomes(m.domika, z)
        # μόνο μέσα στο πάχος του τοίχου: το κούφωμα που εξέχει δεν κρύβει την όψη σε άλλα ύψη
        self.gemismata = [
            (a, _gemisma(p, a, tomes(m.domika, round((a.kato + a.pano) / 2, 2) + _METATOPISI_M), proexoxi=False))
            for a in self.anoigmata
        ]
        self.gemista = enosi(g for _, g in self.gemismata)
        # κάθε χώρος στο ψηλότερο ύψος τομής που τον κόβει: χώρος χαμηλότερος από το ψηλότερο ύψος δεν χάνεται
        ana_ypsos: dict[float, list[Soma]] = {}
        for s in m.esoterikoi:
            ypsi = [y for y in (o.kato + h + _METATOPISI_M for h in p.ypsi_tomis_m) if s.kato < y < s.pano]
            if ypsi:
                ana_ypsos.setdefault(max(ypsi), []).append(s)
        self.kleisto = enosi(self._kleisto(m, p, y, xoroi) for y, xoroi in sorted(ana_ypsos.items()))
        self.xoris_perigramma = [
            s
            for y, xoroi in sorted(ana_ypsos.items())
            for s in xoroi
            if s.tomi(y).intersection(self.kleisto).area < 0.5 * s.tomi(y).area or s.tomi(y).is_empty
        ]
        pano = enosi([domika, self.gemista])
        self.xamila: set[str] = set()
        self.eleythera: set[str] = set()
        for s in m.domika:
            if s.pano <= o.kato or (o.pano is not None and s.kato >= o.pano - p.zoni_plakas_m):
                continue
            ixnos = s.tomi((max(s.kato, o.kato) + s.pano) / 2 + 0.0007)
            if ixnos.is_empty:
                continue
            if o.kato - 0.5 < s.kato and s.pano < o.kato + p.ypsos_stithaiou_m:
                # τοίχος χαμηλού χώρου ανήκει στο κλειστό περίγραμμα: δεν είναι στηθαίο
                if ixnos.intersection(enosi([pano, self.kleisto])).area < 0.5 * ixnos.area:
                    self.xamila.add(s.kleidi)
            elif s.klasi.startswith("IfcColumn") and ixnos.intersection(self.kleisto).area < 0.1 * ixnos.area:
                self.eleythera.add(s.kleidi)

    def _kleisto(self, m: Montelo, p: Parametroi, z: float, xoroi: list[Soma]) -> Any:
        """Το γεμάτο περίγραμμα γύρω από αυτούς τους χώρους στο ύψος z, χωρίς ημιυπαίθριους και πτερύγια."""
        mesa, imi, d = tomes(xoroi, z), tomes(m.exoterikoi, z), p.kleisimo_perigrammatos_m
        olo = enosi([tomes(m.domika, z), self.gemista, mesa])
        olo = olo.buffer(d, join_style="mitre").buffer(-d, join_style="mitre")
        gemato = enosi(Polygon(g.exterior) for g in meli(olo)).difference(imi)
        miso = p.platos_pterygiou_m / 2
        anoigmeno = gemato.buffer(-miso, join_style="mitre").buffer(miso, join_style="mitre")
        return enosi(g for g in meli(anoigmeno) if g.intersection(mesa).area > p.elaxisto_emvado_klistou_m2)


def _gemisma(p: Parametroi, a: Anoigma, domika: Any, proexoxi: bool = True) -> Any:
    return a.se_olo_to_paxos(
        domika, p.anoigma_kata_mikos_m, p.anoigma_kata_platos_m, p.anoigma_perithorio_m, proexoxi=proexoxi
    )


def _zones(m: Montelo, p: Parametroi, o: Orofos) -> list[tuple[float, float]]:
    """Ζώνες ύψους του ορόφου ανάμεσα στις στάθμες όπου αλλάζει κάποιο στοιχείο, και στο εσωτερικό του (κορυφές)."""
    psila = [s.pano for s in (*m.domika, *m.esoterikoi) if any(s.kato < o.kato + y < s.pano for y in p.ypsi_tomis_m)]
    telos = o.pano - p.zoni_plakas_m if o.pano is not None else max(psila, default=o.kato + 2.8)
    stathmes = {
        round(v, 3)
        for v in (
            *(x for s in (*m.domika, *m.monoseis) if s.kato < telos and s.pano > o.kato for x in s.stathmes()),
            *(x for a in m.anoigmata for x in (a.kato, a.pano)),
        )
        if o.kato + 0.05 < v < telos - 0.02
    }
    z = [o.kato]
    for v in sorted(stathmes):
        if v - z[-1] > p.elaxisto_ypsos_m:
            z.append(v)
    return list(zip(z, [*z[1:], telos], strict=True))


def _deigmata(g: Any, vima: float) -> tuple[Pinakas, Pinakas, Pinakas, list[int]]:
    """Δείγματα στο όριο: (άκρα τμήματος n × 2 × 2, κάθετη προς τα έξω, μήκος, αρχές αλυσίδων)."""
    akra: list[Any] = []
    kath: list[Any] = []
    arxes: list[int] = []
    for pol in meli(g):
        pol = shapely.orient_polygons(pol)
        for daktylios in (pol.exterior, *pol.interiors):
            c = np.asarray(daktylios.coords)
            proigoumeni = None
            for a, b in pairwise(c):
                mikos = float(np.hypot(*(b - a)))
                if mikos < 1e-6:
                    continue
                u = (b - a) / mikos
                if proigoumeni is None or float(u @ proigoumeni) < 0.94:  # αλλαγή όψης (> 20°)· η καμπύλη συνεχίζει
                    arxes.append(len(akra))
                proigoumeni = u
                n = max(1, int(mikos / vima))
                t = a + (b - a) * (np.arange(n + 1) / n)[:, None]
                akra += list(np.stack([t[:-1], t[1:]], axis=1))
                kath += [(u[1], -u[0])] * n
    if not akra:
        return np.zeros((0, 2, 2)), np.zeros((0, 2)), np.zeros(0), []
    aa = np.asarray(akra)
    return aa, np.asarray(kath), np.hypot(*(aa[:, 1] - aa[:, 0]).T), arxes


def _mesa(g: Any, q: Pinakas) -> Any:
    if g.is_empty:
        return np.zeros(len(q), dtype=bool)
    shapely.prepare(g)
    return shapely.contains_xy(g, q[:, 0], q[:, 1])


def _se_keklimeni(somata: Iterable[Soma], z: float, orio_nz: float, q: Pinakas) -> Any:
    """Ποια σημεία του ορίου της τομής βρίσκονται μόνο σε κεκλιμένη επιφάνεια, δηλαδή όχι σε όψη τοίχου."""
    meri = [s.akmes(z, orio_nz) for s in somata if s.kato < z < s.pano]
    ap = np.zeros(len(q), dtype=bool)
    if not any(len(k) for _, k in meri):
        return ap
    simeia = shapely.points(q)
    kathetes, keklimenes = (shapely.multilinestrings(list(np.concatenate(x))) for x in zip(*meri, strict=True))
    for g in (kathetes, keklimenes):
        shapely.prepare(g)
    return shapely.dwithin(keklimenes, simeia, _EPAFI_AKMIS_M) & ~shapely.dwithin(kathetes, simeia, _EPAFI_AKMIS_M)


def _akalyptes(m: Montelo, p: Parametroi, k: _Perigramma, z: float, plaisio: Any) -> list[Any]:
    """Λωρίδες μπροστά από όψεις που θέλουν μόνωση και δεν έχουν, στο ύψος z."""
    ektos = k.xamila | k.eleythera
    e = _Epipedo(m, p, z, plaisio)
    domika = [s for s in m.domika if s.kleidi not in ektos]
    kyria = tomes(domika, z)
    if kyria.is_empty:
        return []
    akra, n, mikos, arxes = _deigmata(
        kyria.buffer(0.02, join_style="mitre").buffer(-0.02, join_style="mitre"), p.vima_m
    )
    if not len(akra):
        return []
    mesa = akra.mean(axis=1)
    q = mesa + n * p.apostasi_monosis_m
    # κάθε άνοιγμα κρύβει την όψη μόνο στο ύψος του (με τον αρμό του)
    d = p.armos_koufomatos_m
    sto_ypsos = [(a, g) for a, g in k.gemismata if a.kato - d < z < a.pano + d]
    anoigmata = enosi(
        [*(_gemisma(p, a, e.domika) for a in e.anoigmata), *(g.difference(e.domika) for _, g in sto_ypsos)]
    )
    ektos_ypsous = enosi(a.ixnos for a in k.anoigmata if a.ixnos is not None and not a.kato - d < z < a.pano + d)
    plai = enosi(a.orthogonio(0.0, p.zoni_koufomatos_m) for a in e.anoigmata)
    ok = _mesa(e.exo(e.empodia), q) & _mesa(k.kleisto, mesa - n * p.vathos_klistou_m)
    for g in (k.kleisto.difference(ektos_ypsous), e.domika, e.mesa, plai, anoigmata.buffer(0.01)):
        ok &= ~_mesa(g, q)
    if ok.any():
        i = np.nonzero(ok)[0]
        ok[i] = ~_se_keklimeni(domika, z, math.sin(math.radians(p.megisti_klisi_opsis_moires)), mesa[i])
    monosi = tomes(m.monoseis, z)
    if ok.any() and not monosi.is_empty:
        shapely.prepare(monosi)
        i = np.nonzero(ok)[0]
        aktines = shapely.linestrings(np.stack([mesa[i], q[i]], axis=1))
        ok[i] = shapely.length(shapely.intersection(aktines, monosi)) < p.elaxisto_paxos_monosis_m
    apagorevmena = enosi([e.domika, anoigmata, plai, e.mesa, e.mesotoixies, monosi])
    orio = set(arxes)
    omades: list[list[int]] = []
    for i in np.nonzero(ok)[0].tolist():
        if omades and omades[-1][-1] == i - 1 and i not in orio:
            omades[-1].append(i)
        else:
            omades.append([i])
    ap = []
    for om in omades:
        if float(mikos[om].sum()) < p.elaxisto_mikos_m - 1e-9:
            continue
        ofset = n[om] * p.paxos_monosis_m
        lorida = enosi(
            Polygon([akra[i, 0], akra[i, 1], akra[i, 1] + d, akra[i, 0] + d]) for i, d in zip(om, ofset, strict=True)
        )
        ypoloipo = lorida.difference(apagorevmena).buffer(-0.01, join_style="mitre").buffer(0.01, join_style="mitre")
        if ypoloipo.area > 0.3 * lorida.area:
            ap.append(ypoloipo)
    return ap


def _enose_zones(kommatia: list[tuple[float, float, dict[str, Any]]], anoxi: float) -> list[dict[str, Any]]:
    """Ίδιο κομμάτι σε διαδοχικές ζώνες ύψους ⇒ ένα κουτί. Ίδιο = όρια κάτοψης ως ``anoxi`` και ίδια στοιχεία."""
    anoixta: list[dict[str, Any]] = []
    for za, zb, d in sorted(kommatia, key=lambda t: (t[0], t[2]["oria"], t[2].get("global_id", ""))):
        for a in anoixta:
            if (
                abs(a["z"][1] - za) < 1e-6
                and a.get("global_id") == d.get("global_id")
                and max(abs(x - y) for x, y in zip(a["oria"], d["oria"], strict=True)) <= anoxi
            ):
                a["z"][1] = zb
                a["oria"] = (*map(min, a["oria"][:2], d["oria"][:2]), *map(max, a["oria"][2:], d["oria"][2:]))
                break
        else:
            anoixta.append({**d, "z": [za, zb]})
    return anoixta


def monosi_orofou(
    m: Montelo, p: Parametroi, o: Orofos, k: _Perigramma, plaisio: Any
) -> dict[str, list[dict[str, Any]]]:
    """Κομμάτια που λείπουν, ορφανά και περιττά, ως κουτιά x / y / z."""
    ektos = k.xamila | k.eleythera
    leipei: list[tuple[float, float, dict[str, Any]]] = []
    orfana: list[tuple[float, float, dict[str, Any]]] = []
    peritta: list[tuple[float, float, dict[str, Any]]] = []
    d = p.apostasi_orfanis_m

    def tomes_konta(somata: Iterable[Soma], z: float) -> Any:
        """Ό,τι υπάρχει στο z και ως ``d`` πάνω ή κάτω από αυτό (μόνωση κάτω από δοκό ή πλάκα, δοκός με σκαλί)."""
        return enosi(
            s.tomi(min(max(z + dz, s.kato + 0.0017), s.pano - 0.0017))
            for s in somata
            if s.kato - d < z < s.pano + d
            for dz in (-d, 0.0, d)
        )

    for za, zb in _zones(m, p, o):
        z = (za + zb) / 2 + 0.0007
        leipei += [(za, zb, {"oria": g.bounds}) for g in _akalyptes(m, p, k, z, plaisio)]
        monoseis = [(s, s.tomi(z)) for s in m.monoseis if s.kato < z < s.pano]
        if not monoseis:
            continue
        koufomata = [a.orthogonio() for a in m.anoigmata if a.kato - d < z < a.pano + d]
        kyria = enosi(
            [tomes_konta((s for s in m.domika if s.kleidi not in ektos), z), tomes_konta(m.plakes, z), *koufomata]
        ).buffer(d, join_style="mitre")
        deytera = tomes_konta((s for s in m.domika if s.kleidi in ektos), z).buffer(d, join_style="mitre")
        for s, g in monoseis:
            ypoloipo = g.difference(kyria)
            if ypoloipo.area <= p.elaxisto_emvado_orfanis_m2:
                continue
            for lista, kommati in ((orfana, ypoloipo.difference(deytera)), (peritta, ypoloipo.intersection(deytera))):
                lista += [
                    (za, zb, {"oria": x.bounds, "global_id": s.kleidi, "onoma": s.onoma})
                    for x in meli(kommati)
                    if x.area > p.elaxisto_emvado_orfanis_m2
                ]
    return {
        "KEL-MONOSI-LEIPEI": _enose_zones(leipei, p.vima_m),
        "KEL-MONOSI-ORFANI": _enose_zones(orfana, p.vima_m),
        "KEL-MONOSI-PERITTI": _enose_zones(peritta, p.vima_m),
    }


# ---------------------------------------------------------------- όροφος


_KEIMENA = {
    "KEL-MONOSI-LEIPEI": "όψη με κλειστό χώρο από πίσω και έξω ή ημιυπαίθριο μπροστά, χωρίς μόνωση",
    "KEL-MONOSI-ORFANI": "μόνωση χωρίς τοίχο, δοκό, πλάκα ή κούφωμα πίσω της",
    "KEL-MONOSI-PERITTI": "μόνωση σε χαμηλό στηθαίο ή ελεύθερο υποστύλωμα",
}


def elegxos_orofou(m: Montelo, p: Parametroi, o: Orofos) -> tuple[list[dict[str, Any]], list[Soma], bool]:
    """(ευρήματα ενός ορόφου σε σταθερή σειρά, χώροι χωρίς κλειστό περίγραμμα, αν η μόνωση μπόρεσε να ελεγχθεί)."""
    ola = [t[:, :, :2].reshape(-1, 2) for s in (*m.domika, *m.esoterikoi, *m.exoterikoi) for t in s.sterea]
    kato = np.min([x.min(axis=0) for x in ola], axis=0) - 2.0
    pano = np.max([x.max(axis=0) for x in ola], axis=0) + 2.0
    plaisio = box(*kato, *pano)
    ap: list[dict[str, Any]] = []
    for ypsos in p.ypsi_tomis_m:
        for x in anoixto_kelyfos(_Epipedo(m, p, o.kato + ypsos + _METATOPISI_M, plaisio)):
            xoroi = ", ".join(str(q["onoma"]) for q in x["xoroi"]) or "—"
            anoigma_txt = (
                "κανένα εμπόδιο σε αυτό το ύψος"
                if x["platos_m"] is None
                else f"άνοιγμα {x['platos_m'] * 100:.1f} εκ. στο στενότερο σημείο"
            )
            ap.append(
                {
                    "kodikos": "KEL-ANOIXTO",
                    "thesi_m": _stathera((*x["thesi"], o.kato + ypsos)),
                    "ypsos_tomis_m": ypsos,
                    "stenotero_m": x["platos_m"],
                    "xoroi": x["xoroi"],
                    "keimeno": f"{anoigma_txt}· από έξω φτάνει κανείς: {xoroi}",
                }
            )
    k = _Perigramma(m, p, o)
    for kodikos, kommatia in monosi_orofou(m, p, o, k, plaisio).items():
        for x in kommatia:
            if x["z"][1] - x["z"][0] < p.elaxisto_ypsos_m - 1e-9:
                continue
            x0, y0, x1, y1 = x["oria"]
            e = {
                "kodikos": kodikos,
                "x_m": _stathera((x0, x1)),
                "y_m": _stathera((y0, y1)),
                "z_m": _stathera(x["z"]),
                "keimeno": _KEIMENA[kodikos],
            }
            if "global_id" in x:
                e |= {"global_id": x["global_id"], "onoma": x["onoma"]}
            ap.append(e)
    for e in ap:
        e["varytita"] = "proeidopoiisi" if e["kodikos"] in _PROEIDOPOIISEIS else "sfalma"
    ap.sort(key=lambda e: (KODIKOI.index(e["kodikos"]), json.dumps(e, ensure_ascii=False, sort_keys=True)))
    return ap, k.xoris_perigramma, not k.kleisto.is_empty


# ---------------------------------------------------------------- IFC → αποτέλεσμα


def _einai(e: Any, *klaseis: str) -> bool:
    return any(e.is_a(k) for k in klaseis)


def _exoterikos(x: Any) -> bool:
    v = uel.get_pset(x, "Pset_SpaceCommon", "IsExternal")
    return bool(v) if isinstance(v, bool) else getattr(x, "PredefinedType", None) == "EXTERNAL"


def _progonos(e: Any, klaseis: tuple[str, ...]) -> bool:
    x: Any = e
    for _ in range(32):
        if x is None:
            return False
        if _einai(x, *klaseis):
            return True
        x = uel.get_aggregate(x)
    return False


def _meri_koufomatos(k: Any) -> list[Any]:
    """Το ίδιο το κούφωμα και η κάσα του (IfcMember)· αν δεν έχει τίποτα από αυτά, όλα τα μέρη του."""
    meri = [x for x in uel.get_decomposition(k) if _einai(x, "IfcElement") and x.Representation is not None]
    kyria = ([k] if k.Representation is not None else []) + [x for x in meri if _einai(x, "IfcMember")]
    return kyria or meri


def xoris_perigrammata(xoroi: list[Soma]) -> tuple[list[Soma], list[tuple[Soma, Any]]]:
    """(χώροι που μετρούν, όσοι είναι περίγραμμα άλλων με το μέρος τους που δεν καλύπτεται).

    Περίγραμμα = μικρότεροι εσωτερικοί χώροι, που βρίσκονται σχεδόν ολόκληροι μέσα του, καλύπτουν το μισό του ή
    περισσότερο (π.χ. διαμέρισμα δίπλα στα δωμάτιά του). Το περίγραμμα πιάνει και τοίχους και ημιυπαίθριους, άρα δεν
    λέει πού είναι «μέσα»."""
    ap, perigrammata = [], []
    for s in xoroi:
        z = (s.kato + s.pano) / 2 + _METATOPISI_M
        g = s.tomi(z)
        mikroteroi = [t for x in xoroi if x is not s and 0 < (t := x.tomi(z)).area < g.area]
        entos = enosi(t for t in mikroteroi if t.intersection(g).area > 0.9 * t.area)
        if g.is_empty or entos.intersection(g).area < 0.5 * g.area:
            ap.append(s)
        else:
            perigrammata.append((s, g.difference(entos)))
    return ap, perigrammata


def _akalypto(m: Montelo, p: Parametroi, s: Soma, ypoloipo: Any) -> Any:
    """Το μέρος ενός περιγράμματος που δεν είναι ούτε χώρος, ούτε τοίχος, άνοιγμα ή ημιυπαίθριος: δεν ελέγχεται."""
    z, d = (s.kato + s.pano) / 2 + _METATOPISI_M, p.kleisimo_perigrammatos_m
    domika = tomes(m.domika, z)
    alla = [domika, tomes(m.exoterikoi, z), *(_gemisma(p, a, domika) for a in m.anoigmata if a.kato < z < a.pano)]
    return ypoloipo.difference(enosi(alla)).buffer(-d, join_style="mitre").buffer(d, join_style="mitre")


def _exei_anoigmata(e: Any) -> bool:
    """Άνοιγμα στο ίδιο ή σε γονέα του: ο πυρήνας γεωμετρίας κόβει και τα μέρη με τα ανοίγματα του συνόλου."""
    x: Any = e
    for _ in range(32):
        if x is None:
            return False
        if getattr(x, "HasOpenings", None):
            return True
        x = uel.get_aggregate(x) or uel.get_nest(x)
    return False


def _plegmata(f: Any, stoixeia: list[Any]) -> dict[int, list[Pinakas]]:
    """Τρίγωνα κόσμου (μ.) ανά step id, ένας πίνακας ανά γεωμετρικό αντικείμενο ή κέλυφος.

    Όσα έχουν ήδη τρίγωνα στο IFC (IfcTriangulatedFaceSet, χωρίς ανοίγματα δικά τους ή των γονέων τους) διαβάζονται
    απευθείας: σε μοντέλο 80+ MB ο πυρήνας γεωμετρίας θέλει πολλά λεπτά για να ξαναφτιάξει τα ίδια τρίγωνα.
    Τα υπόλοιπα με το `plegmata`."""
    monada = float(uu.calculate_unit_scale(f))
    ap: dict[int, list[Pinakas]] = {}
    ypoloipa = []
    for e in stoixeia:
        soma = [r for r in e.Representation.Representations if r.RepresentationIdentifier == "Body"]
        items = [i for r in soma for i in r.Items]
        if not items or _exei_anoigmata(e) or not all(_einai(i, "IfcTriangulatedFaceSet") for i in items):
            ypoloipa.append(e)
            continue
        w = placement.get_local_placement(e.ObjectPlacement) if e.ObjectPlacement is not None else np.eye(4)
        sterea = []
        for i in items:
            c = np.asarray(i.Coordinates.CoordList, dtype=np.float64)
            t = np.asarray(i.CoordIndex, dtype=np.int64) - 1
            pn = getattr(i, "PnIndex", None)
            v = (c @ w[:3, :3].T + w[:3, 3]) * monada
            sterea.append(v[np.asarray(pn, dtype=np.int64)[t] - 1 if pn else t])
        ap[e.id()] = sterea
    return ap | {k: kelyfi(v, t) for k, (v, t) in plegmata(f, ypoloipa).items()}


def diavase(f: Any, p: Parametroi) -> tuple[Montelo, list[str]]:
    """IFC → γεωμετρία ανά ρόλο, και αναφορές για ό,τι δεν ελέγχεται."""
    lista = sorted((e for e in f.by_type("IfcElement") if e.Representation is not None), key=lambda e: str(e.GlobalId))
    domika, plakes, monoseis = [], [], []
    for e in lista:
        if _einai(e, *_FOREIS_MONOSIS) and einai_monosi(e):
            monoseis.append(e)
        elif _einai(e, *_DOMIKA) or (_einai(e, "IfcBuildingElementPart") and _progonos(e, _DOMIKA)):
            domika.append(e)
        elif _einai(e, *_PLAKES):
            plakes.append(e)
    koufomata = [
        (k, _meri_koufomatos(k))
        for k in sorted((x for c in _KOUFOMATA for x in f.by_type(c)), key=lambda x: str(x.GlobalId))
    ]
    # χώρος που αναλύεται σε χώρους (π.χ. διαμέρισμα → δωμάτια): μετρούν μόνο τα φύλλα
    xoroi = sorted(
        (x for x in f.by_type("IfcSpace") if not any(_einai(c, "IfcSpace") for c in uel.get_parts(x))),
        key=lambda x: str(x.GlobalId),
    )
    ola = {x.id(): x for x in (*domika, *plakes, *monoseis, *xoroi, *(x for _, mm in koufomata for x in mm))}
    plegma = _plegmata(f, [x for x in ola.values() if x.Representation is not None])
    anafores: list[str] = []

    def somata(st: list[Any], ti: str) -> list[Soma]:
        ap = [
            Soma(str(e.GlobalId), str(e.Name) if e.Name else None, str(e.is_a()), plegma[e.id()])
            for e in st
            if e.id() in plegma
        ]
        if len(ap) < len(st):
            anafores.append(f"KEL-XORIS-SXHMA: {len(st) - len(ap)} {ti} χωρίς γεωμετρία δεν ελέγχθηκαν")
        return ap

    anoigmata = []
    for k, mm in koufomata:
        tri = [t for x in mm if x.id() in plegma for t in plegma[x.id()]]
        if not tri:
            anafores.append(f"KEL-XORIS-SXHMA: το κούφωμα {k.GlobalId} δεν έχει γεωμετρία")
            continue
        w = placement.get_local_placement(k.ObjectPlacement) if k.ObjectPlacement is not None else np.eye(4)
        gonia = float(np.degrees(np.arctan2(w[1][0], w[0][0])))
        ola_tri = np.concatenate(tri)
        a = me_ixnos(
            anoigma(str(k.GlobalId), ola_tri.reshape(-1, 3), gonia),
            ola_tri,
            p.megisto_vathos_koufomatos_m,
            p.elaxisti_plirosi_koufomatos,
            p.kleisimo_perigrammatos_m,
        )
        if a.ixnos is not None:
            anafores.append(f"KEL-KOUFOMA-SXHMA: το κούφωμα {k.GlobalId} δεν είναι ορθογώνιο, μετρά το αποτύπωμά του")
        anoigmata.append(a)
    xoris_sxima = []
    for x in xoroi:
        if x.id() not in plegma:
            o = orofos_tou(x)
            xoris_sxima.append((str(o.GlobalId) if o is not None else None, str(x.Name or x.GlobalId)))
    esoterikoi, perigrammata = xoris_perigrammata(somata([x for x in xoroi if not _exoterikos(x)], "εσωτερικοί χώροι"))
    m = Montelo(
        domika=somata(domika, "δομικά στοιχεία"),
        plakes=somata(plakes, "πλάκες"),
        monoseis=somata(monoseis, "στοιχεία μόνωσης"),
        anoigmata=anoigmata,
        esoterikoi=esoterikoi,
        exoterikoi=somata([x for x in xoroi if _exoterikos(x)], "εξωτερικοί χώροι"),
        xoris_sxima=xoris_sxima,
        perigrammata=perigrammata,
    )
    return m, anafores


def exagogi(
    ifc: Path,
    p: Parametroi | None = None,
    orofoi: list[str] | None = None,
    anatheorisi: str | None = None,
) -> tuple[dict[str, Any], bytes, bytes]:
    """(δεδομένα, JSON bytes, Markdown bytes). ``orofoi``: ονόματα IfcBuildingStorey, αλλιώς όλοι όσοι έχουν χώρους.

    Χωρίς κανέναν όροφο προς έλεγχο ⇒ ValueError: ο έλεγχος δεν βγαίνει ποτέ «καθαρός» χωρίς να έχει ελέγξει."""
    p = p or Parametroi()
    p.elegxos()
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f: Any = ifcopenshell.open(str(ifc))
    stathmes = orofoi_kosmou(f)
    xoris_stathmi = sorted(
        (o for o in f.by_type("IfcBuildingStorey") if o.Elevation is None), key=lambda o: str(o.GlobalId)
    )
    onomata = {str(o.Name) for o in (*(o for o, _ in stathmes), *xoris_stathmi)}
    if orofoi is not None and set(orofoi) - onomata:
        raise ValueError(f"άγνωστοι όροφοι: {sorted(set(orofoi) - onomata)} (υπάρχουν {sorted(onomata)})")
    m, anafores = diavase(f, p)
    apotelesmata, evrimata = [], []
    den_elegxthikan: list[str | None] = []
    akalypta = [(s, _akalypto(m, p, s, g)) for s, g in m.perigrammata]
    for s, g in akalypta:
        thesi = f", x {_euros(g.bounds[::2])}, y {_euros(g.bounds[1::2])}" if not g.is_empty else ""
        anafores.append(
            f"KEL-PERIGRAMMA-XOROU: ο χώρος {s.onoma or s.kleidi} ({s.kleidi}) είναι περίγραμμα μικρότερων χώρων, "
            f"δεν ελέγχεται ο ίδιος· δεν καλύπτονται {g.area:.2f} m²{thesi}"
        )
    for o in xoris_stathmi:
        if orofoi is None or str(o.Name) in orofoi:
            anafores.append(f"KEL-XORIS-STATHMI: ο όροφος {o.Name} δεν έχει Elevation, δεν ελέγχθηκε")
            den_elegxthikan.append(str(o.Name) if o.Name else None)
    if orofoi is None and any(o is None for o, _ in m.xoris_sxima):
        den_elegxthikan.append("χώροι χωρίς όροφο")
    for o_id, onoma in m.xoris_sxima:
        kai = ", ούτε όροφο" if o_id is None else ""
        anafores.append(f"KEL-XORIS-SXHMA: ο χώρος {onoma} δεν έχει γεωμετρία{kai}")
    for o, z in stathmes:
        epomeni = next((y for _, y in stathmes if y > z + 1.0), None)
        orofos = Orofos(str(o.GlobalId), str(o.Name) if o.Name else None, z, epomeni)
        if orofoi is not None and str(o.Name) not in orofoi:
            continue
        tyfloi = [x for g, x in m.xoris_sxima if g == orofos.global_id]
        if not any(s.kato < z + y < s.pano for s in m.esoterikoi for y in p.ypsi_tomis_m):
            anafores.append(f"KEL-XORIS-XOROUS: ο όροφος {o.Name} δεν έχει εσωτερικό IfcSpace, δεν ελέγχθηκε")
            if orofoi is not None or tyfloi:  # ζητήθηκε ρητά, ή έχει χώρους που δεν διαβάζονται
                den_elegxthikan.append(orofos.onoma)
            continue
        ev_orofou, xoris_perigramma, monosi_ok = elegxos_orofou(m, p, orofos)
        ev = [{"orofos": orofos.onoma, **e} for e in ev_orofou]
        anafores += [
            f"KEL-XORIS-PERIGRAMMA: ο χώρος {s.onoma or s.kleidi} ({s.kleidi}) του ορόφου {o.Name} δεν έχει κλειστό "
            "περίγραμμα γύρω του, η μόνωσή του δεν ελέγχθηκε"
            for s in xoris_perigramma
        ]
        if tyfloi or not monosi_ok:
            den_elegxthikan.append(orofos.onoma)
        xoris_elegxo = [{"onoma": x, "aitia": _XORIS_GEOMETRIA} for x in tyfloi]
        xoris_elegxo += [
            {"onoma": s.onoma or s.kleidi, "aitia": f"ακάλυπτο κομμάτι {g.area:.2f} m²"}
            for s, g in akalypta
            if g.area > p.elaxisto_emvado_klistou_m2 and any(s.kato < z + y < s.pano for y in p.ypsi_tomis_m)
        ]
        xoris_elegxo += [{"onoma": s.onoma or s.kleidi, "aitia": _XORIS_PERIGRAMMA} for s in xoris_perigramma]
        apotelesmata.append(
            {
                "global_id": orofos.global_id,
                "onoma": orofos.onoma,
                "stathmi_m": round(z, 3) + 0.0,
                "monosi_elegxthike": monosi_ok,
                "xoroi_xoris_elegxo": xoris_elegxo,
                "ana_kodiko": {k: sum(1 for e in ev if e["kodikos"] == k) for k in KODIKOI},
            }
        )
        evrimata += ev
    for s in (*m.domika, *m.plakes, *m.monoseis, *m.esoterikoi, *m.exoterikoi):
        if s.asafes:
            anafores.append(
                f"KEL-ANOIXTO-PLEGMA: το στερεό του {s.onoma or s.klasi} ({s.kleidi}) δεν κλείνει, αβέβαιη τομή"
            )
    if not apotelesmata:
        raise ValueError("\n".join(["κανένας όροφος με εσωτερικό IfcSpace: δεν ελέγχθηκε τίποτα", *sorted(anafores)]))
    dedomena: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {"arxeio": ifc.name, "sha256": _md(ifc, "sha256"), "anatheorisi": anatheorisi},
        "parametroi": asdict(p),
        "synopsi": {
            "orofoi": len(apotelesmata),
            "domika": len(m.domika),
            "koufomata": len(m.anoigmata),
            "stoixeia_monosis": len(m.monoseis),
            "esoterikoi_xoroi": len(m.esoterikoi),
            "exoterikoi_xoroi": len(m.exoterikoi),
            "sfalmata": sum(1 for e in evrimata if e["varytita"] == "sfalma"),
            "proeidopoiiseis": sum(1 for e in evrimata if e["varytita"] == "proeidopoiisi"),
        },
        "orofoi": apotelesmata,
        # όροφοι χωρίς στάθμη, με χώρο χωρίς γεωμετρία, που ζητήθηκαν και δεν έχουν χώρους, ή που η μόνωσή τους δεν
        # μπόρεσε να ελεγχθεί: κωδικός εξόδου 2
        "den_elegxthikan": den_elegxthikan,
        "evrimata": evrimata,
        "anafores": sorted(anafores),
    }
    dedomena = json.loads(_se_bytes(dedomena))  # πλειάδες → λίστες: ίδια δεδομένα με το αρχείο
    return dedomena, _se_bytes(dedomena), se_md(dedomena).encode("utf-8")


_XORIS_GEOMETRIA = "χωρίς γεωμετρία"
_XORIS_PERIGRAMMA = "χωρίς κλειστό περίγραμμα"


def _euros(x: Any) -> str:
    return f"{x[0]:.3f} … {x[1]:.3f}"


def _kathari(ti: str, xoroi: list[dict[str, str]]) -> str:
    """«ti.» για όροφο χωρίς ευρήματα, με ρητή επιφύλαξη για τους χώρους που δεν ελέγχθηκαν."""
    if not xoroi:
        return f"{ti}."
    onomata = ", ".join(f"{_keli(x['onoma'])} ({x['aitia']})" for x in xoroi)
    return f"{ti} στους χώρους που ελέγχθηκαν· δεν ελέγχθηκαν: {onomata}."


def se_md(d: dict[str, Any]) -> str:
    pigi, s = d["pigi_ifc"], d["synopsi"]
    gr = [
        "# Κλειστό κέλυφος και μόνωση (ΘΚΕ-04, ADR-0006)",
        "",
        f"Πηγή: `{pigi['arxeio']}` · αναθεώρηση {_keli(pigi['anatheorisi'])} · sha256 `{pigi['sha256']}`",
        "",
        f"Όροφοι {s['orofoi']} · σφάλματα {s['sfalmata']} · προειδοποιήσεις {s['proeidopoiiseis']}",
    ]
    if d["den_elegxthikan"]:
        gr += ["", f"**Δεν ελέγχθηκαν πλήρως οι όροφοι: {', '.join(map(_keli, d['den_elegxthikan']))}** (βλ. Αναφορές)"]
    for o in d["orofoi"]:
        gr += ["", f"## Όροφος {_keli(o['onoma'])} ({o['stathmi_m']:+.2f} μ.)", ""]
        ev = [e for e in d["evrimata"] if e["orofos"] == o["onoma"]]
        anoixta = [e for e in ev if e["kodikos"] == "KEL-ANOIXTO"]
        monosi = [e for e in ev if e["kodikos"] != "KEL-ANOIXTO"]
        if anoixta:
            gr += ["| Ύψος τομής | Θέση x, y (m) | Στενότερο σημείο (εκ.) | Χώροι |", "|---|---|---|---|"]
            for e in anoixta:
                xoroi = _keli(", ".join(str(x["onoma"]) for x in e["xoroi"]) or None)
                x, y, _ = e["thesi_m"]
                stenotero = "κανένα εμπόδιο" if e["stenotero_m"] is None else f"{e['stenotero_m'] * 100:.1f}"
                gr.append(f"| {e['ypsos_tomis_m']:.2f} | {x:.3f}, {y:.3f} | {stenotero} | {xoroi} |")
        else:
            xoroi_k = [
                x for x in o["xoroi_xoris_elegxo"] if x["aitia"] != _XORIS_PERIGRAMMA
            ]  # το κέλυφός τους ελέγχθηκε
            gr.append(_kathari("Κέλυφος: κλειστό", xoroi_k))
        gr.append("")
        if monosi:
            gr += ["| Κωδικός | x (m) | y (m) | z (m) | Στοιχείο |", "|---|---|---|---|---|"]
            for e in monosi:
                gr.append(
                    f"| {e['kodikos']} | {_euros(e['x_m'])} | {_euros(e['y_m'])} | {_euros(e['z_m'])} | "
                    f"{_keli(e.get('onoma'))} |"
                )
        else:
            katharo = _kathari("Μόνωση: κανένα εύρημα", o["xoroi_xoris_elegxo"])
            gr.append(katharo if o["monosi_elegxthike"] else "Μόνωση: δεν ελέγχθηκε.")
    if d["anafores"]:
        gr += ["", "## Αναφορές", "", *(f"- {a}" for a in d["anafores"])]
    return "\n".join(gr) + "\n"
