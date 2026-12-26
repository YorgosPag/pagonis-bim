"""Οριζόντιες τομές στοιχείων και αποτυπώματα κουφωμάτων για τον κανόνα του κελύφους (ADR-0006). Μέτρα, κόσμος."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import shapely
from numpy.typing import NDArray
from shapely.affinity import rotate
from shapely.geometry import MultiLineString, MultiPoint, Polygon, box
from shapely.ops import unary_union

Pinakas = NDArray[np.float64]
_ELEYTHERI_AKRI_M = 0.005  # γραμμές τομής που δεν κλείνουν κανένα πολύγωνο
_PSIFIA = 3  # στρογγύλεμα κορυφών της τομής στο χιλιοστό
_PROTIMISI_AXONA = 1.10  # ο άξονας του κουφώματος / του κόσμου προτιμάται αν το κουτί του είναι ως 10 % μεγαλύτερο


def meli(g: Any) -> list[Any]:
    """Τα μη κενά πολύγωνα μιας γεωμετρίας."""
    return [p for p in getattr(g, "geoms", [g]) if isinstance(p, Polygon) and not p.is_empty]


def enosi(g: Iterable[Any]) -> Any:
    lista = [x for x in g if not x.is_empty]
    return unary_union(lista) if lista else Polygon()


def _psifoi(seg: Pinakas, x: float, y: float) -> int:
    """Πόσες από τις τέσσερις ακτίνες (±x, ±y) τέμνουν το όριο περιττές φορές: 4 = μέσα, 0 = έξω, αλλιώς ανοιχτό."""
    ap = 0
    for a, b, px, py in ((0, 1, x, y), (1, 0, y, x)):
        a1, b1, a2, b2 = seg[:, 0, a], seg[:, 0, b], seg[:, 1, a], seg[:, 1, b]
        w = (b1 > py) != (b2 > py)
        tomi = a1[w] + (py - b1[w]) * (a2[w] - a1[w]) / (b2[w] - b1[w])
        ap += int((tomi > px).sum()) % 2 + int((tomi < px).sum()) % 2
    return ap


def tomi_stereou(tri: Pinakas, z: float) -> tuple[Any, bool]:
    """Η τομή ενός κλειστού στερεού με το επίπεδο z (κανόνας ισοτιμίας, άρα και με οπές).

    Η ισοτιμία δεν θέλει ραμμένο πλέγμα (T-junctions), που είναι συνηθισμένο σε εξαγωγές από άλλα προγράμματα.
    Σε πλέγμα που λείπουν όψεις οι ακτίνες διαφωνούν: μέσα μετρά ό,τι λένε τρεις από τις τέσσερις, και το δεύτερο
    αποτέλεσμα είναι True (η τομή είναι αβέβαιη)."""
    d = tri[:, :, 2] - z
    d = np.where(d == 0.0, 1e-9, d)
    s = (d.min(axis=1) < 0) & (d.max(axis=1) > 0)
    if not s.any():
        return Polygon(), False
    t, d = tri[s], d[s]
    akra = []
    for i in range(3):
        j = (i + 1) % 3
        alli = d[:, i] * d[:, j] < 0
        l_ = np.where(alli, d[:, i] / np.where(alli, d[:, i] - d[:, j], 1.0), np.nan)
        akra.append(t[:, i, :2] + (t[:, j, :2] - t[:, i, :2]) * l_[:, None])
    ola = np.stack(akra, axis=1)
    # ακριβώς δύο από τις τρεις πλευρές τέμνονται: πρώτα οι έγκυρες
    seira = np.argsort(np.isnan(ola[:, :, 0]), axis=1, kind="stable")[:, :2]
    seg = np.round(np.take_along_axis(ola, seira[:, :, None], axis=1), _PSIFIA) + 0.0
    seg = seg[np.any(seg[:, 0] != seg[:, 1], axis=1)]
    if not len(seg):
        return Polygon(), False
    grammes = unary_union(MultiLineString([s_ for s_ in seg.tolist()]))
    kelia, _, akres, _ = shapely.polygonize_full(list(getattr(grammes, "geoms", [grammes])))
    mesa, asafes = [], float(akres.length) > _ELEYTHERI_AKRI_M
    for p in meli(kelia):
        c = p.representative_point()
        n = _psifoi(seg, c.x, c.y)
        asafes |= 0 < n < 4 and p.area > 1e-4
        if n >= 3:
            mesa.append(p)
    return enosi(mesa), asafes


@dataclass
class Soma:
    """Στοιχείο με γεωμετρία: ένα στερεό (τρίγωνα n × 3 × 3) ανά γεωμετρικό αντικείμενο του IFC."""

    kleidi: str
    onoma: str | None
    klasi: str
    sterea: list[Pinakas]
    kato: float = field(init=False)
    pano: float = field(init=False)
    asafes: bool = False  # κάποια τομή έδειξε ανοιχτό πλέγμα
    _tomes: dict[float, Any] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self.kato = min(float(s[:, :, 2].min()) for s in self.sterea)
        self.pano = max(float(s[:, :, 2].max()) for s in self.sterea)

    def tomi(self, z: float) -> Any:
        if not self.kato < z < self.pano:
            return Polygon()
        if z not in self._tomes:
            meri = [tomi_stereou(s, z) for s in self.sterea]
            self.asafes |= any(a for _, a in meri)
            self._tomes[z] = enosi(g for g, _ in meri)
        return self._tomes[z]


def tomes(somata: Iterable[Soma], z: float) -> Any:
    return enosi(s.tomi(z) for s in somata)


@dataclass(frozen=True)
class Anoigma:
    """Κούφωμα: ορθογώνιο κάτοψης στους δικούς του άξονες (γωνία σε μοίρες, όρια στο στραμμένο σύστημα)."""

    kleidi: str
    gonia: float
    oria: tuple[float, float, float, float]  # x0, y0, x1, y1 μετά από στροφή κατά -gonia γύρω από το (0, 0)
    kato: float
    pano: float

    def orthogonio(self, kata_mikos: float = 0.0, kata_platos: float = 0.0) -> Any:
        """Το αποτύπωμα, μεγαλωμένο κατά μήκος του τοίχου και κάθετα σε αυτόν."""
        x0, y0, x1, y1 = self.oria
        a, b = (kata_mikos, kata_platos) if x1 - x0 >= y1 - y0 else (kata_platos, kata_mikos)
        return rotate(box(x0 - a, y0 - b, x1 + a, y1 + b), self.gonia, origin=(0, 0))

    def se_olo_to_paxos(self, toixos: Any, kata_mikos: float, kata_platos: float, perithorio: float) -> Any:
        """Το αποτύπωμα σε όλο το πάχος του τοίχου του: οι παρειές του ανοίγματος δεν μετρούν ως όψη."""
        g = toixos.intersection(self.orthogonio(kata_mikos, kata_platos))
        if g.is_empty or g.area == 0:
            return self.orthogonio()
        b = rotate(g, -self.gonia, origin=(0, 0)).bounds
        x0, y0, x1, y1 = self.oria
        if x1 - x0 >= y1 - y0:
            k = box(x0 - perithorio, min(y0, b[1]), x1 + perithorio, max(y1, b[3]))
        else:
            k = box(min(x0, b[0]), y0 - perithorio, max(x1, b[2]), y1 + perithorio)
        return rotate(k, self.gonia, origin=(0, 0))


def anoigma(kleidi: str, v: Pinakas, gonia_topiki: float) -> Anoigma:
    """Κουτί κάτοψης στον άξονα του κουφώματος, στους άξονες του κόσμου ή στο ελάχιστο ορθογώνιο (το μικρότερο)."""
    simeia = MultiPoint(v[:, :2])
    gonies = [gonia_topiki % 90.0, 0.0]
    elaxisto = simeia.minimum_rotated_rectangle
    if isinstance(elaxisto, Polygon):
        c = list(elaxisto.exterior.coords)
        gonies.append(float(np.degrees(np.arctan2(c[1][1] - c[0][1], c[1][0] - c[0][0]))) % 90.0)
    ypopsifia = []
    for i, g in enumerate(gonies):
        b = rotate(simeia, -g, origin=(0, 0)).bounds
        emv = (b[2] - b[0]) * (b[3] - b[1])
        ypopsifia.append((emv * (_PROTIMISI_AXONA if i == 2 else 1.0), i, g, b))
    _, _, g, b = min(ypopsifia)
    return Anoigma(kleidi, g, b, float(v[:, 2].min()), float(v[:, 2].max()))
