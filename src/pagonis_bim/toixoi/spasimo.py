"""ΤΟΙΧ-02: σπάσιμο κάθε ευθύγραμμου τοίχου σε συνδέσεις, υποστυλώματα και όρια χώρων, μαζί με ό,τι πατά πάνω του.

Συνέχεια του ΤΟΙΧ-01 (#108): εκεί κάθε ζώνη τοιχοποιίας έγινε ένας τοίχος ανά συνεκτικό κομμάτι· εδώ κάθε τοίχος
κόβεται σε κομμάτια που επιλέγονται χωριστά, όπως στο Revit / ArchiCAD. Σε ΑΝΤΙΓΡΑΦΟ του IFC:

* **φορέας** = ευθύγραμμος ``IfcWall`` χωρίς άλλο τοίχο του ίδιου ορόφου ακριβώς από κάτω του·
* **τομές του φορέα** (κάθετα επίπεδα στον άξονά του):

  - παρειές τοίχων που ακουμπούν σε Τ / Γ / σταυρό (μη παράλληλοι) και παρειές υποστυλωμάτων (``IfcColumn``)·
    το διάστημα της σύνδεσης είναι «λωρίδα κόμβου»·
  - γωνίες της κάτοψης των χώρων (``IfcSpace``) πάνω στη ζώνη του τοίχου (όρια χώρων)·
  - καμία τομή μέσα σε άνοιγμα (``IfcRelVoidsElement``), κοντά στα άκρα ή δεύτερη πολύ κοντά σε άλλη·
  - λωρίδα κόμβου ή κομμάτι κοντύτερο από 0,10 m ενώνεται με το μακρύτερο γειτονικό του κομμάτι (ο τοίχος περνά
    από τον κόμβο, όπως ο κανόνας ένωσης του Revit)· έτσι το δεύτερο πέρασμα δεν βρίσκει νέα τομή·

* **στοιβαγμένα** στον φορέα (ίδιος όροφος, παράλληλα, επικάλυψη κατά μήκος): τοίχοι και δοκοί που πατούν συνεχόμενα
  από πάνω του (``*_ΑΝΩ``, σενάζ, δοκάρια) και επενδύσεις ``CLADDING`` / ``INSULATION`` δίπλα του (ETICS,
  θερμομόνωση, σοβάς) κόβονται στα **ίδια** επίπεδα (και στα άκρα του φορέα όταν τον ξεπερνούν)·
* κάθε στοιχείο που κόπηκε μένει **ομάδα** (ίδιο GlobalId, όνομα, ιδιότητες, όροφος, χωρίς δική του γεωμετρία) με
  ``IfcRelAggregates`` «ΤΟΙΧ-02» προς ένα νέο στοιχείο της ίδιας κλάσης ανά κομμάτι (GlobalId ντετερμινιστικό από το
  αρχικό και το κέντρο του κομματιού στο εκατοστό), όπως στο ΤΟΙΧ-01· τα ανοίγματα πάνε στο σωστό κομμάτι·
* όγκοι πριν / μετά ανά όροφο και κλάση στην αναφορά· ό,τι δεν κόβεται με ακρίβεια (ανοιχτό στερεό, τρίγωνο πάνω στο
  επίπεδο, όγκος που δεν αθροίζει) μένει ακέραιο, με την αιτία (ποτέ εικασία).
"""

from __future__ import annotations

import math
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.guid
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray
from shapely import MultiPoint, Polygon

from ..dedomena3d.stathmes import orofos_tou
from ..plegma import plegmata as plegmata_ifc
from .goneies import _katopsi
from .kopsimo import Stereo, kopse_se
from .kopsimo import ogkos as ogkos_pros
from .xorismos import (
    Apotelesma,
    _antikatastasi_sxeseon,
    _antistoixisi,
    _faceset,
    _koutia_anoigmaton,
    _sha,
    kommatia,
    megistos_aykson,
)

PROSARMOGEAS = "pagonis_bim.toixoi.spasimo 1.0"
OMADA = "ΤΟΙΧ-02"
_NS = uuid.UUID("0b7e3c1e-6f0a-4a43-9d51-7d0c6a1b0254")  # ΤΟΙΧ-02: χώρος ονομάτων για τα GlobalId των κομματιών

# όρια σε μέτρα
EPAFI = 0.010  # δύο στοιχεία «ακουμπούν»
Z_KOINO = 0.10  # ελάχιστη κοινή κατακόρυφη έκταση για σύνδεση
ELAXISTO = 0.10  # ελάχιστο κομμάτι / απόσταση τομής από άκρο
SYGXONEFSI = 0.05  # δύο τομές πιο κοντά από αυτό = μία
ZONI_XORON = 0.05  # γωνία χώρου ως τόσο έξω από την παρειά του τοίχου
ZONI_EPENDYSEON = 0.35  # επένδυση ως τόσο μακριά από την παρειά του τοίχου
KENO_STOIVAS = 0.05  # κενό ανάμεσα σε στοιβαγμένα
GEITONIA = 0.40
_PARALLILA = math.cos(math.radians(2.0))
_KATHETA = 0.7
_EYTHYGRAMMO = 0.90
_EPENDYSEIS = ("CLADDING", "INSULATION")


def _guid(vasi: str, kleidi: str) -> str:
    return str(ifcopenshell.guid.compress(uuid.uuid5(_NS, f"{vasi}/{kleidi}").hex))


@dataclass
class _Kom:
    """Ένα συνεκτικό κομμάτι ενός στοιχείου (τοπικές και παγκόσμιες συντεταγμένες, αρχείου)."""

    el: Any
    klasi: str
    orofos: str
    k: int
    p: NDArray[np.float64]
    t: NDArray[np.int64]
    w: NDArray[np.float64]
    kalyma: Polygon | None
    eythy: bool
    u: NDArray[np.float64]
    v: NDArray[np.float64]
    u0: float
    u1: float
    v0: float
    v1: float
    z0: float
    z1: float
    bx: tuple[float, float, float, float]
    tomes: set[float] = field(default_factory=set)
    foreis: list[int] = field(default_factory=list)

    def eyros_u(self, u: NDArray[np.float64]) -> tuple[float, float]:
        x = self.w[:, :2] @ u
        return float(x.min()), float(x.max())

    def eyros_v(self, v: NDArray[np.float64]) -> tuple[float, float]:
        x = self.w[:, :2] @ v
        return float(x.min()), float(x.max())


def _plaisio(xy: NDArray[np.float64]) -> tuple[Polygon | None, NDArray[np.float64], float]:
    """(κυρτό περίβλημα κάτοψης, άξονας u κατά το μήκος, πλήρωση περιβλήματος / ελάχιστου ορθογωνίου)."""
    kalyma = MultiPoint([tuple(x) for x in xy]).convex_hull
    if not isinstance(kalyma, Polygon) or kalyma.area <= 0:
        return None, np.array([1.0, 0.0]), 0.0
    orth = kalyma.minimum_rotated_rectangle
    c = np.asarray(orth.exterior.coords)[:4]
    a, b = c[1] - c[0], c[2] - c[1]
    m = a if np.hypot(*a) >= np.hypot(*b) else b
    u = m / np.hypot(*m)
    if u[0] < -1e-9 or (abs(u[0]) <= 1e-9 and u[1] < 0):
        u = -u
    return kalyma, u, float(kalyma.area / orth.area)


def _kommatia_stoixeiou(el: Any, klasi: str, orofos: str, xil: float) -> list[_Kom]:
    fset = _faceset(el)
    if fset is None or getattr(fset[1], "PnIndex", None):
        return []
    fs = fset[1]
    simeia = np.asarray(fs.Coordinates.CoordList, dtype=np.float64)
    tri = np.asarray(fs.CoordIndex, dtype=np.int64) - 1
    m = np.asarray(upl.get_local_placement(el.ObjectPlacement), dtype=np.float64)
    ap: list[_Kom] = []
    for k, om in enumerate(kommatia(tri, simeia)):
        t = tri[om]
        idx = np.unique(t)
        neos = np.full(len(simeia), -1, dtype=np.int64)
        neos[idx] = np.arange(len(idx))
        p, tl = simeia[idx], neos[t]
        w = p @ m[:3, :3].T + m[:3, 3]
        kalyma, u, plirosi = _plaisio(w[:, :2])
        v = np.array([-u[1], u[0]])
        pu, pv = w[:, :2] @ u, w[:, :2] @ v
        z0, z1 = float(w[:, 2].min()), float(w[:, 2].max())
        eythy = bool(
            kalyma is not None
            and plirosi >= _EYTHYGRAMMO
            and np.ptp(pu) >= np.ptp(pv)
            and z1 - z0 > xil
            and abs(ogkos_pros(p, tl)) > xil**3
        )
        ap.append(
            _Kom(
                el, klasi, orofos, k, p, tl, w, kalyma, eythy, u, v,
                float(pu.min()), float(pu.max()), float(pv.min()), float(pv.max()), z0, z1,
                (float(w[:, 0].min()), float(w[:, 1].min()), float(w[:, 0].max()), float(w[:, 1].max())),
            )
        )  # fmt: skip
    return ap


def _epikalypsi(a0: float, a1: float, b0: float, b1: float) -> float:
    return min(a1, b1) - max(a0, b0)


def _onoma_orofou(el: Any) -> str:
    o = orofos_tou(el)
    return "—" if o is None else str(o.Name or o.GlobalId)


@dataclass
class _Xoros:
    gonies: NDArray[np.float64]
    z0: float
    z1: float


def _xoroi(f: Any, xil: float) -> list[_Xoros]:
    ap: list[_Xoros] = []
    for x in sorted(f.by_type("IfcSpace"), key=lambda e: str(e.GlobalId)):
        fset = _faceset(x)
        if fset is None:
            continue
        fs = fset[1]
        p = np.asarray(fs.Coordinates.CoordList, dtype=np.float64)
        t = np.asarray(fs.CoordIndex, dtype=np.int64) - 1
        m = np.asarray(upl.get_local_placement(x.ObjectPlacement), dtype=np.float64)
        w = p @ m[:3, :3].T + m[:3, 3]
        k = _katopsi(w, t, xil)
        if k is None:
            continue
        g = [np.asarray(r.coords)[:-1] for r in (k.exterior, *k.interiors)]
        ap.append(_Xoros(np.vstack(g), float(w[:, 2].min()), float(w[:, 2].max())))
    return ap


class _Spasimo:
    def __init__(self, f: Any, kl_m: float) -> None:
        self.f = f
        self.m = 1.0 / kl_m  # μέτρο σε μονάδες αρχείου
        self.xil = 0.001 * self.m
        self.koms: list[_Kom] = []
        for klasi in ("IfcWall", "IfcColumn", "IfcBeam", "IfcCovering"):
            for el in sorted(f.by_type(klasi), key=lambda e: str(e.GlobalId)):
                if el.IsDecomposedBy:
                    continue
                if klasi == "IfcCovering" and el.PredefinedType not in _EPENDYSEIS:
                    continue
                self.koms.extend(_kommatia_stoixeiou(el, klasi, _onoma_orofou(el), self.xil))
        b = np.asarray([k.bx for k in self.koms], dtype=np.float64).reshape(-1, 4)
        self.b = b
        self.z = np.asarray([(k.z0, k.z1) for k in self.koms], dtype=np.float64).reshape(-1, 2)
        self.xoroi = _xoroi(f, self.xil)
        self.anoigmata = self._anoigmata()
        self.lorides: dict[int, list[tuple[float, float]]] = {}

    def _geitones(self, i: int, apostasi: float) -> list[int]:
        k, d = self.koms[i], apostasi * self.m
        mask = (
            (self.b[:, 0] <= k.bx[2] + d)
            & (self.b[:, 2] >= k.bx[0] - d)
            & (self.b[:, 1] <= k.bx[3] + d)
            & (self.b[:, 3] >= k.bx[1] - d)
        )
        mask[i] = False
        return [int(j) for j in np.flatnonzero(mask)]

    def _anoigmata(self) -> dict[int, list[NDArray[np.float64]]]:
        """Παγκόσμια σημεία (μονάδες αρχείου) των ανοιγμάτων ανά στοιχείο."""
        stoixeia = {k.el.id(): k.el for k in self.koms if k.el.HasOpenings}
        anoigmata = [r.RelatedOpeningElement for el in stoixeia.values() for r in el.HasOpenings]
        pl = plegmata_ifc(self.f, anoigmata, nimata=1, kai_kena=True)
        ap: dict[int, list[NDArray[np.float64]]] = {}
        for eid, el in stoixeia.items():
            ids = [r.RelatedOpeningElement.id() for r in el.HasOpenings]
            ap[eid] = [pl[x][0] * self.m for x in ids if x in pl]
        return ap

    def _apagoreumena(self, k: _Kom, u: NDArray[np.float64], v: NDArray[np.float64]) -> list[tuple[float, float]]:
        ap: list[tuple[float, float]] = []
        for w in self.anoigmata.get(k.el.id(), []):
            pv = w[:, :2] @ k.v
            if _epikalypsi(float(pv.min()), float(pv.max()), k.v0 - GEITONIA * self.m, k.v1 + GEITONIA * self.m) < 0:
                continue
            pu = w[:, :2] @ u
            ap.append((float(pu.min()), float(pu.max())))
        return ap

    # --- φορείς ------------------------------------------------------------------------------------------------
    def _parallilo(self, a: _Kom, b: _Kom) -> bool:
        return bool(a.eythy and b.eythy and abs(float(a.u @ b.u)) >= _PARALLILA)

    def foreis(self) -> list[int]:
        ap: list[int] = []
        for i, h in enumerate(self.koms):
            if h.klasi != "IfcWall" or not h.eythy:
                continue
            apo_kato = False
            for j in self._geitones(i, EPAFI):
                o = self.koms[j]
                if o.klasi != "IfcWall" or o.orofos != h.orofos or not self._parallilo(h, o):
                    continue
                if o.z1 > h.z0 + KENO_STOIVAS * self.m or o.z0 >= h.z0:
                    continue
                if self._stoivagmeno(h, o):
                    apo_kato = True
                    break
            if not apo_kato:
                ap.append(i)
        return ap

    def _stoivagmeno(self, h: _Kom, o: _Kom) -> bool:
        ov0, ov1 = o.eyros_v(h.v)
        ou0, ou1 = o.eyros_u(h.u)
        plagia = _epikalypsi(h.v0, h.v1, ov0, ov1) >= 0.5 * min(h.v1 - h.v0, ov1 - ov0)
        return plagia and _epikalypsi(h.u0, h.u1, ou0, ou1) >= ELAXISTO * self.m

    def _melh(self, i: int) -> list[int]:
        h = self.koms[i]
        ypopsifia: list[int] = []
        ependyseis: list[int] = []
        for j in self._geitones(i, GEITONIA):
            o = self.koms[j]
            if o.orofos != h.orofos or not self._parallilo(h, o) or o.el.id() == h.el.id():
                continue
            ou0, ou1 = o.eyros_u(h.u)
            if _epikalypsi(h.u0, h.u1, ou0, ou1) < ELAXISTO * self.m:
                continue
            if o.klasi in ("IfcWall", "IfcBeam") and o.z0 >= h.z1 - KENO_STOIVAS * self.m and self._stoivagmeno(h, o):
                ypopsifia.append(j)
            elif o.klasi == "IfcCovering":
                ov0, ov1 = o.eyros_v(h.v)
                if _epikalypsi(h.v0, h.v1, ov0, ov1) >= -ZONI_EPENDYSEON * self.m:
                    ependyseis.append(j)
        melh: list[int] = []
        koryfi = h.z1
        for j in sorted(ypopsifia, key=lambda x: (self.koms[x].z0, x)):
            o = self.koms[j]
            if o.z0 > koryfi + KENO_STOIVAS * self.m:
                break
            melh.append(j)
            koryfi = max(koryfi, o.z1)
        for j in ependyseis:
            o = self.koms[j]
            if _epikalypsi(h.z0, koryfi, o.z0, o.z1) > Z_KOINO * self.m:
                melh.append(j)
        return melh

    # --- τομές ---------------------------------------------------------------------------------------------------
    def _kombos(self, h: _Kom, o: _Kom) -> tuple[float, float] | None:
        if o.kalyma is None or _epikalypsi(h.z0, h.z1, o.z0, o.z1) <= Z_KOINO * self.m:
            return None
        if o.klasi == "IfcWall" and o.eythy and abs(float(h.u @ o.u)) >= _KATHETA:
            return None
        e, mak = EPAFI * self.m, self.m
        a0, a1, b0, b1 = h.u0 - mak, h.u1 + mak, h.v0 - e, h.v1 + e
        zoni = Polygon([tuple(a * h.u + b * h.v) for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))])
        tomi = zoni.intersection(o.kalyma)
        if tomi.is_empty or tomi.area <= 0:
            return None
        pu = np.asarray(tomi.exterior.coords if isinstance(tomi, Polygon) else tomi.convex_hull.exterior.coords) @ h.u
        return float(pu.min()), float(pu.max())

    def tomes_forea(self, i: int, melh: list[int]) -> list[float]:
        h = self.koms[i]
        lorides: list[tuple[float, float]] = []
        for j in self._geitones(i, EPAFI):
            o = self.koms[j]
            if o.klasi not in ("IfcWall", "IfcColumn") or o.el.id() == h.el.id():
                continue
            kb = self._kombos(h, o)
            if kb is not None:
                lorides.append(kb)
        tomes: list[tuple[float, int]] = []  # (θέση, προτεραιότητα: 0 κόμβος, 1 χώρος)
        for b0, b1 in lorides:
            tomes.extend((b, 0) for b in (b0, b1))
        zx = ZONI_XORON * self.m
        for x in self.xoroi:
            if _epikalypsi(h.z0, h.z1, x.z0, x.z1) <= Z_KOINO * self.m:
                continue
            pv, pu = x.gonies @ h.v, x.gonies @ h.u
            for a, b in zip(pu, pv, strict=True):
                mesa = h.v0 - zx <= b <= h.v1 + zx and h.u0 < a < h.u1
                if mesa and not any(l0 < a < l1 for l0, l1 in lorides):
                    tomes.append((float(a), 1))
        apag = self._apagoreumena(h, h.u, h.v)
        for j in melh:
            apag.extend(self._apagoreumena(self.koms[j], h.u, h.v))
        el, sy, xi = ELAXISTO * self.m, SYGXONEFSI * self.m, self.xil
        katharo: list[float] = []
        for th, _ in sorted(tomes, key=lambda x: (x[1], x[0])):
            if not (h.u0 + el < th < h.u1 - el):
                continue
            if any(a0 + xi < th < a1 - xi for a0, a1 in apag):
                continue
            if any(abs(th - k) < sy for k in katharo):
                continue
            katharo.append(th)
        return self._enosi(h, sorted(katharo), lorides)

    def _enosi(self, h: _Kom, tomes: list[float], lorides: list[tuple[float, float]]) -> list[float]:
        """Λωρίδες κόμβων και κοντά κομμάτια ενώνονται με το μακρύτερο γειτονικό κομμάτι."""
        oria = [h.u0, *tomes, h.u1]
        xi, el = 5 * self.xil, ELAXISTO * self.m

        def enotiko(k: int) -> bool:
            a, b = oria[k], oria[k + 1]
            return b - a < el or any(l0 - xi <= a and b <= l1 + xi for l0, l1 in lorides)

        while len(oria) > 2:
            k = next((k for k in range(len(oria) - 1) if enotiko(k)), None)
            if k is None:
                break
            aristero = oria[k] - oria[k - 1] if k > 0 else -1.0
            dexi = oria[k + 2] - oria[k + 1] if k + 2 < len(oria) else -1.0
            del oria[k if aristero >= dexi else k + 1]
        return oria[1:-1]

    def tomes_melous(self, j: int, apo: list[tuple[int, list[float]]]) -> list[float]:
        m = self.koms[j]
        el, sy, xi = ELAXISTO * self.m, SYGXONEFSI * self.m, self.xil
        theseis: list[float] = []
        for i, tomes in apo:
            h = self.koms[i]
            mesi = 0.5 * (h.v0 + h.v1)
            for th in (h.u0, *tomes, h.u1):
                theseis.append(float((th * h.u + mesi * h.v) @ m.u))
        apag = self._apagoreumena(m, m.u, m.v)
        katharo: list[float] = []
        for th in sorted(theseis):
            if not (m.u0 + el < th < m.u1 - el) or any(a0 + xi < th < a1 - xi for a0, a1 in apag):
                continue
            if any(abs(th - k) < sy for k in katharo):
                continue
            katharo.append(th)
        return katharo


def _neo_stoixeio(f: Any, el: Any, sr: Any, fs: Any, kom: list[Stereo], anafora: dict[str, Any]) -> list[Any] | str:
    """Τα κομμάτια ως νέα στοιχεία της ίδιας κλάσης, μέρη (``IfcRelAggregates`` ΤΟΙΧ-02) του αρχικού."""
    anoigmata = _koutia_anoigmaton(f, el, anafora["_kl_m"]) if el.HasOpenings else []
    if isinstance(anoigmata, str):
        return anoigmata
    stoxoi = _antistoixisi(anoigmata, [p for p, _ in kom]) if anoigmata else []
    if isinstance(stoxoi, str):
        return stoxoi
    styl = [s for s in f.get_inverse(fs) if s.is_a("IfcStyledItem")]
    layers = [ly for ly in f.get_inverse(sr) if ly.is_a("IfcPresentationLayerAssignment")]
    info = el.get_info(recursive=False, include_identifier=False)
    del info["type"]
    e = anafora["_ekatosto"]
    meri: list[Any] = []
    xrisimopoiimena: dict[str, int] = {}
    for p, t in kom:
        c = p.mean(axis=0)
        kleidi = f"{round(c[0] / e)},{round(c[1] / e)},{round(c[2] / e)}"
        xrisimopoiimena[kleidi] = xrisimopoiimena.get(kleidi, 0) + 1
        if xrisimopoiimena[kleidi] > 1:
            kleidi += f"#{xrisimopoiimena[kleidi]}"
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(map(float, x)) for x in p])
        nfs = f.create_entity(
            "IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=[tuple(int(i) + 1 for i in x) for x in t]
        )
        for s in styl:
            f.create_entity("IfcStyledItem", Item=nfs, Styles=s.Styles, Name=s.Name)
        nsr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=sr.ContextOfItems,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[nfs],
        )
        for ly in layers:
            ly.AssignedItems = [*ly.AssignedItems, nsr]
        thesi = f.create_entity(
            "IfcLocalPlacement",
            PlacementRelTo=el.ObjectPlacement,
            RelativePlacement=f.create_entity(
                "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
            ),
        )
        meri.append(
            f.create_entity(
                el.is_a(),
                **{
                    **info,
                    "GlobalId": _guid(el.GlobalId, kleidi),
                    "Name": f"{el.Name or el.GlobalId}.{len(meri) + 1:02d}",
                    "ObjectPlacement": thesi,
                    "Representation": f.create_entity("IfcProductDefinitionShape", Representations=[nsr]),
                },
            )
        )
    _antikatastasi_sxeseon(f, el, meri, anafora["_aykson"])
    for (rel, _), i in zip(anoigmata, stoxoi, strict=True):
        rel.RelatingBuildingElement = meri[i]
        anafora["anoigmata"].append({"anoigma": rel.RelatedOpeningElement.GlobalId, "meros": meri[i].GlobalId})
    f.create_entity(
        "IfcRelAggregates",
        GlobalId=_guid(el.GlobalId, "omada"),
        OwnerHistory=el.OwnerHistory,
        Name=OMADA,
        RelatingObject=el,
        RelatedObjects=meri,
    )
    ifcopenshell.api.geometry.unassign_representation(f, product=el, representation=sr)
    ifcopenshell.api.geometry.remove_representation(f, representation=sr)
    return meri


def _meros_toix02(el: Any) -> bool:
    """Κομμάτι προηγούμενου ΤΟΙΧ-02: δεν ξανακόβεται (το δεύτερο πέρασμα δεν προσθέτει τίποτα)."""
    return any(r.Name == OMADA for r in el.Decomposes)


def _metrisi(f: Any, kl_m: float) -> dict[str, dict[str, dict[str, float]]]:
    """Πλήθος και όγκος (m³) των στοιχείων με γεωμετρία ανά όροφο και κλάση."""
    ap: dict[str, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(lambda: {"plithos": 0, "ogkos": 0.0}))
    for klasi in ("IfcWall", "IfcColumn", "IfcBeam", "IfcCovering"):
        for el in f.by_type(klasi):
            fset = _faceset(el)
            if fset is None or el.IsDecomposedBy:
                continue
            fs = fset[1]
            p = np.asarray(fs.Coordinates.CoordList, dtype=np.float64)
            t = np.asarray(fs.CoordIndex, dtype=np.int64) - 1
            s = ap[_onoma_orofou(el)][klasi]
            s["plithos"] += 1
            s["ogkos"] += abs(ogkos_pros(p, t)) * kl_m**3
    return ap


def spasimo(eisodos: Path, exodos: Path) -> Apotelesma:
    """Διαβάζει το IFC (μόνο ανάγνωση), σπάει τοίχους και στοιβαγμένα και γράφει ΝΕΟ αρχείο."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    if exodos.resolve() == eisodos.resolve():
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    f = ifcopenshell.open(str(eisodos))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    prin = _metrisi(f, kl_m)
    sp = _Spasimo(f, kl_m)
    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
        "xorismena": [],
        "parakampsi": [],
        "anoigmata": [],
        "_aykson": [megistos_aykson(f)],
        "_ekatosto": 0.01 / kl_m,
        "_kl_m": kl_m,
    }
    foreis = sp.foreis()
    melh_tou: dict[int, list[tuple[int, list[float]]]] = defaultdict(list)
    rolos: dict[int, str] = {}
    for i in foreis:
        melh = sp._melh(i)
        tomes = sp.tomes_forea(i, melh)
        sp.koms[i].tomes.update(tomes)
        rolos[i] = "foreas"
        for j in melh:
            melh_tou[j].append((i, tomes))
    for j, apo in melh_tou.items():
        if j in rolos:
            continue
        sp.koms[j].tomes.update(sp.tomes_melous(j, apo))
        rolos[j] = "melos"
    ana_stoixeio: dict[int, list[int]] = defaultdict(list)
    for i, k in enumerate(sp.koms):
        ana_stoixeio[k.el.id()].append(i)
    synopsi: dict[str, Any] = {
        "foreis": len(foreis),
        "foreis_xorismenoi": 0,
        "meli_xorismena": 0,
        "meri": 0,
        "mi_eythygrammoi_toixoi": sum(1 for k in sp.koms if k.klasi == "IfcWall" and not k.eythy),
    }
    for eid in sorted(ana_stoixeio, key=lambda x: str(sp.koms[ana_stoixeio[x][0]].el.GlobalId)):
        idx = ana_stoixeio[eid]
        el = sp.koms[idx[0]].el
        if not any(sp.koms[i].tomes for i in idx) or _meros_toix02(el):
            continue
        onoma = {"global_id": el.GlobalId, "onoma": el.Name, "klasi": el.is_a()}
        arnitika = [sp.koms[i].k for i in idx if ogkos_pros(sp.koms[i].p, sp.koms[i].t) < 0]
        if arnitika:  # κενό ή ανεστραμμένο στερεό: δεν μαντεύουμε ποιο, το στοιχείο μένει ακέραιο
            anafora["parakampsi"].append(
                {**onoma, "kommatia": sorted(arnitika), "aitia": "συνιστώσα με αρνητικό όγκο (κενό ή ανεστραμμένο)"}
            )
            continue
        m = np.asarray(upl.get_local_placement(el.ObjectPlacement), dtype=np.float64)
        anti = np.linalg.inv(m)
        kommatia_: list[Stereo] = []
        tomes_kosmos: list[list[float]] = []
        apotyxia: str | None = None
        akeraia: list[int] = []
        for i in sorted(idx, key=lambda x: tuple(np.round(sp.koms[x].p.mean(axis=0) / anafora["_ekatosto"]))):
            k = sp.koms[i]
            if not k.tomes:
                kommatia_.append((k.p, k.t))
                continue
            u3 = np.array([k.u[0], k.u[1], 0.0])
            u_t = anti[:3, :3] @ u3
            r = kopse_se(k.p, k.t, anti[:3, 3], u_t / np.linalg.norm(u_t), sorted(k.tomes), sp.xil / 100)
            if r is None:  # μη κλειστό κομμάτι: μένει ακέραιο, με αναφορά
                akeraia.append(k.k)
                kommatia_.append((k.p, k.t))
                continue
            mesi = 0.5 * (k.v0 + k.v1)
            tomes_kosmos.extend([round(float(x) * kl_m, 3) for x in th * k.u + mesi * k.v] for th in sorted(k.tomes))
            kommatia_.extend(r)
        if akeraia:
            anafora["parakampsi"].append({**onoma, "kommatia": akeraia, "aitia": "η τομή δεν έδωσε κλειστά στερεά"})
            if not tomes_kosmos:
                continue
        if apotyxia is None:
            v0 = sum(abs(ogkos_pros(sp.koms[i].p, sp.koms[i].t)) for i in idx)
            v1 = sum(abs(ogkos_pros(p, t)) for p, t in kommatia_)
            if abs(v1 - v0) > 1e-6 * v0 + sp.xil**3:
                apotyxia = f"όγκος {v0 * kl_m**3:.6f} → {v1 * kl_m**3:.6f} m³"
        fset = _faceset(el)
        if apotyxia is None and fset is not None:
            meri = _neo_stoixeio(f, el, fset[0], fset[1], kommatia_, anafora)
            if isinstance(meri, str):
                apotyxia = meri
        if apotyxia is not None:
            anafora["parakampsi"].append({**onoma, "aitia": apotyxia})
            continue
        axonas = _k_u(anti, sp.koms[idx[0]])
        r_ = "foreas" if any(rolos.get(i) == "foreas" for i in idx) else "melos"
        synopsi["foreis_xorismenoi" if r_ == "foreas" else "meli_xorismena"] += 1
        synopsi["meri"] += len(meri)
        anafora["xorismena"].append(
            {
                **onoma,
                "orofos": sp.koms[idx[0]].orofos,
                "rolos": r_,
                "tomes_xy_m": tomes_kosmos,
                "meri": [
                    {"global_id": x.GlobalId, "onoma": x.Name, "mikos_m": round(_mikos(p, axonas) * kl_m, 3)}
                    for x, (p, _) in zip(meri, kommatia_, strict=True)
                ],
            }
        )
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    meta = _metrisi(f, kl_m)
    ana_orofo: dict[str, dict[str, dict[str, float]]] = {}
    for orofos in sorted(set(prin) | set(meta)):
        ana_orofo[orofos] = {}
        for klasi in sorted(set(prin[orofos]) | set(meta[orofos])):
            a, b = prin[orofos][klasi], meta[orofos][klasi]
            ana_orofo[orofos][klasi] = {
                "plithos_prin": int(a["plithos"]),
                "plithos_meta": int(b["plithos"]),
                "ogkos_prin": round(a["ogkos"], 6) + 0.0,
                "ogkos_meta": round(b["ogkos"], 6) + 0.0,
            }
    anafora["ana_orofo"] = ana_orofo
    synopsi["ogkoi_isoi"] = all(
        abs(x["ogkos_meta"] - x["ogkos_prin"]) <= 1e-3 * max(abs(x["ogkos_prin"]), 1.0)
        for ana_klasi in ana_orofo.values()
        for x in ana_klasi.values()
    )
    synopsi["parakampsi"] = len(anafora["parakampsi"])
    anafora["synopsi"] = synopsi
    del anafora["_ekatosto"], anafora["_aykson"], anafora["_kl_m"]
    anafora["exodos"] = {"arxeio": exodos.name, "sha256": _sha(exodos)}
    return Apotelesma(arxeio=exodos, anafora=anafora)


def _k_u(anti: NDArray[np.float64], k: _Kom) -> NDArray[np.float64]:
    """Ο άξονας του κομματιού σε τοπικές συντεταγμένες του στοιχείου."""
    u_t = anti[:3, :3] @ np.array([k.u[0], k.u[1], 0.0])
    return np.asarray(u_t / np.linalg.norm(u_t), dtype=np.float64)


def _mikos(p: NDArray[np.float64], u: NDArray[np.float64]) -> float:
    x = p @ u
    return float(x.max() - x.min())
