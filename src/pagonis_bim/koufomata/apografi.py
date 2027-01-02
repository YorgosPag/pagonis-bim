"""ΚΟΥΦ-ΑΠΟΓΡ-01: απογραφή κουφωμάτων από το IFC και σύγκριση με τα σύμβολα της κάτοψης DXF (μόνο ανάγνωση).

Για κάθε `IfcDoor` / `IfcWindow` (όχι τις «ομάδες» που απλώς μαζεύουν άλλες πόρτες): πλάτος, ύψος, βάθος, φύλλα,
μεντεσέδες και φορά από τη **γεωμετρία** (μέρη με όνομα φύλλου / μεντεσέ / χερουλιού) ή από το `OperationType`.
Από το DXF: τόξα της στρώσης `A-DOOR` (κέντρο = μεντεσές, ακτίνα = φύλλο, το άκρο κάθετο στον τοίχο = φορά) και
το μήκος των γραμμών `A-DOOR` / `A-GLAZ*` κατά τον άξονα του ανοίγματος.

Συμβάσεις:
- **DIN 107**: η πλευρά των μεντεσέδων όπως τη βλέπει όποιος στέκεται στην πλευρά προς την οποία ανοίγει το φύλλο.
- **IFC 4.3** `IfcDoorTypeOperationEnum`: SINGLE_SWING_LEFT = μεντεσέδες αριστερά για όποιον κοιτάζει προς τη φορά
  (στέκεται στην άλλη πλευρά)· άρα IFC LEFT = DIN «rechts» και IFC RIGHT = DIN «links» (ίδια σύμβαση με το
  `koufomata/symvola.py` και το Bonsai).
- Παράθυρα (`IfcWindowPanelOperationEnum`): το χέρι όπως φαίνεται από μέσα, και μέσα = η πλευρά της φοράς
  (ανοιγόμενα προς τα μέσα)· άρα SIDEHUNGLEFTHAND = DIN «links».
"""

from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as ue
import numpy as np
from ezdxf import path as ezpath
from ezdxf.filemanagement import readfile
from numpy.typing import NDArray
from shapely.geometry import LineString, Point, Polygon

from ..plegma import plegmata
from ..symfiliosi import vres_dxf
from ..symfiliosi.eikona import GKRI, KOKKINO, MAVRO, MPLE, Kamvas
from ..symfiliosi.geometria import apotyposa, enosi, tomi

Vec = tuple[float, float]
Plegma = tuple[NDArray[np.float64], NDArray[np.int64]]

ANOXI_PLATOUS = 0.03  # m: ίδιο πλάτος DWG ↔ μοντέλο
PERITHORIO_DXF = 0.12  # m γύρω από το άνοιγμα για τα σύμβολα του DXF
ELAXISTO_EMVADO = 0.02  # m²: επικάλυψη τομέα φοράς που μετρά ως σύγκρουση
YPSOS_TOMIS = 1.0  # m πάνω από το κάτω μέρος των θυρών του ορόφου, για την τομή των τοίχων
ANOXI_TOIXOU = 0.15  # m από το ορθογώνιο του ανοίγματος ως τον τοίχο υποδοχής
STROSEIS_DXF = ("A-DOOR", "A-GLAZ")

ARXEIO_CSV = "koufomata_apografi.csv"
ARXEIO_MD = "koufomata_apografi.md"
ARXEIO_SYNOPSI_MD = "koufomata_synopsi.md"
ARXEIO_SYNOPSI_JSON = "koufomata_synopsi.json"
PROTHEMA_PNG = "epikalypsi_koufomaton_"

# Είδη διαφοράς (στήλη «διαφορές» και σύνοψη)
D_PLATOS = "πλάτος"
D_FYLLA = "φύλλα"
D_MENTESES = "μεντεσέδες"
D_FORA = "φορά"
D_AGNOSTO = "άγνωστη φορά/μεντεσέδες στο μοντέλο"
D_XORIS_DWG = "χωρίς σύμβολο στο DWG"
D_MONO_DWG = "μόνο στο DWG"
D_SYGKROUSI = "σύγκρουση φοράς"
D_DIPLO = "διπλό στο μοντέλο"
D_EKTOS = "μόνο στο DWG, εκτός έκτασης μοντέλου"

STILES = (
    "α/α",
    "όροφος",
    "GlobalId",
    "Tag",
    "όνομα",
    "κλάση",
    "τοίχος",
    "τοίχος_GlobalId",
    "x",
    "y",
    "πλάτος_ολικό",
    "πλάτος_καθαρό",
    "ύψος",
    "βάθος",
    "πηγή_μοντέλου",
    "λειτουργία_IFC_στο_μοντέλο",
    "φύλλα_μοντέλο",
    "πλάτη_φύλλων_μοντέλο",
    "μεντεσέδες_DIN_μοντέλο",
    "φορά_μοντέλο",
    "λειτουργία_IFC_από_γεωμετρία",
    "λειτουργία_φύλλων_μοντέλο",
    "σταθερά_τζάμια",
    "σύμβολο_DWG",
    "πλάτος_DWG",
    "φύλλα_DWG",
    "πλάτη_φύλλων_DWG",
    "μεντεσέδες_DIN_DWG",
    "φορά_DWG",
    "λειτουργία_IFC_από_DWG",
    "σύγκριση_πλάτους",
    "σύγκριση_φύλλων",
    "σύγκριση_μεντεσέδων",
    "σύγκριση_φοράς",
    "σύγκρουση_φοράς",
    "διαφορές",
    "παρατηρήσεις",
)


# ---------------------------------------------------------------------------------------------------------------
# Βοηθητικά
# ---------------------------------------------------------------------------------------------------------------


def _sha256(arxeio: Path) -> str:
    h = hashlib.sha256()
    with Path(arxeio).open("rb") as fp:
        for kommati in iter(lambda: fp.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _prosimo(x: float, eps: float = 1e-9) -> int:
    return 1 if x > eps else -1 if x < -eps else 0


def din(hd: Vec, pleura: int, n: Vec) -> str:
    """DIN 107: «links» / «rechts». `hd` = από το κέντρο του φύλλου προς τους μεντεσέδες, `pleura` = ±1 κατά `n`
    (προς τα πού ανοίγει). Ο παρατηρητής στέκεται στην πλευρά της φοράς και κοιτάζει προς την πόρτα (−pleura·n)."""
    d = (-pleura * n[0], -pleura * n[1])
    aristera = (-d[1], d[0])
    return "links" if _dot(hd, aristera) > 0 else "rechts"


def _onoma_orofou(e: Any) -> str:
    x: Any = e
    for _ in range(24):
        if x is None:
            return ""
        if x.is_a("IfcBuildingStorey"):
            return str(x.Name or "")
        c = ue.get_container(x) if hasattr(x, "ContainedInStructure") else None
        x = c if c is not None else ue.get_aggregate(x)
    return ""


def _meri(e: Any) -> list[Any]:
    return [e, *ue.get_decomposition(e)]


def _einai_omada(e: Any) -> bool:
    """«Ομάδα» = κούφωμα χωρίς δική του γεωμετρία που μαζεύει άλλα κουφώματα (καταγράφονται εκείνα)."""
    meri: list[Any] = list(ue.get_decomposition(e))
    return any(p.is_a("IfcDoor") or p.is_a("IfcWindow") for p in meri)


def _onoma(e: Any) -> str:
    return str(getattr(e, "Name", None) or "")


def _leitourgia_ifc(e: Any) -> str:
    """OperationType (πόρτα) / PartitioningType (παράθυρο) από το στοιχείο ή τον τύπο του, όπως είναι στο IFC."""
    pedio = "OperationType" if e.is_a("IfcDoor") else "PartitioningType"
    for x in (e, ue.get_type(e)):
        if x is None:
            continue
        v = getattr(x, pedio, None)
        if v and v != "NOTDEFINED":
            return str(v)
    return ""


# ---------------------------------------------------------------------------------------------------------------
# Μοντέλο
# ---------------------------------------------------------------------------------------------------------------


@dataclass
class Fyllo:
    """Ένα φύλλο ή σταθερό τζάμι, σε τοπικές συντεταγμένες του ανοίγματος (u κατά τον τοίχο, n κάθετα)."""

    u0: float
    u1: float
    menteses: str | None = None  # "u0" / "u1" (πλευρικοί), "κάτω", "πάνω", None = άγνωστο
    pleura: int | None = None  # +1 / −1 κατά n: προς τα πού ανοίγει
    energo: bool = False
    stathero: bool = False

    @property
    def platos(self) -> float:
        return self.u1 - self.u0

    @property
    def u_menteses(self) -> float | None:
        return self.u0 if self.menteses == "u0" else self.u1 if self.menteses == "u1" else None


@dataclass
class Koufoma:
    gid: str
    klasi: str
    onoma: str
    tag: str
    orofos: str
    kentro: Vec
    u: Vec
    n: Vec
    platos: float
    katharo: float
    vathos: float
    ypsos: float
    z0: float
    fylla: list[Fyllo] = field(default_factory=list)
    pigi: str = ""
    leitourgia_ifc: str = ""
    paratiriseis: list[str] = field(default_factory=list)
    toixos: str = ""
    toixos_gid: str = ""
    xoroi: dict[int, str] = field(default_factory=dict)

    def topiko(self, p: Vec) -> Vec:
        d = (p[0] - self.kentro[0], p[1] - self.kentro[1])
        return _dot(d, self.u), _dot(d, self.n)

    def kosmos(self, a: float, b: float) -> Vec:
        return (
            self.kentro[0] + a * self.u[0] + b * self.n[0],
            self.kentro[1] + a * self.u[1] + b * self.n[1],
        )

    def orthogonio(self) -> Polygon:
        a, b = self.platos / 2, self.vathos / 2
        return Polygon([self.kosmos(x, y) for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))])

    @property
    def energa(self) -> list[Fyllo]:
        return [f for f in self.fylla if not f.stathero]


def _axones(xy: NDArray[np.float64]) -> tuple[Vec, Vec]:
    """Άξονας του τοίχου (u, ο μεγαλύτερος της κάτοψης) και κάθετος (n), με σταθερό πρόσημο."""
    c = xy - xy.mean(0)
    if len(xy) < 3 or float(np.abs(c).max()) < 1e-9:
        return (1.0, 0.0), (0.0, 1.0)
    w, v = np.linalg.eigh(np.cov(c.T))
    ux, uy = (float(v[0, int(np.argmax(w))]), float(v[1, int(np.argmax(w))]))
    if ux < -1e-6 or (abs(ux) <= 1e-6 and uy < 0):
        ux, uy = -ux, -uy
    if abs(ux) < 1e-9:
        ux = 0.0
    if abs(uy) < 1e-9:
        uy = 0.0
    m = math.hypot(ux, uy)
    u = (ux / m, uy / m)
    return u, (-u[1], u[0])


def _ektasi(v: NDArray[np.float64], c: Vec, u: Vec, n: Vec) -> tuple[float, float, float, float, float, float]:
    d = v[:, :2] - np.array(c)
    pu, pn = d @ np.array(u), d @ np.array(n)
    return (
        float(pu.min()),
        float(pu.max()),
        float(pn.min()),
        float(pn.max()),
        float(v[:, 2].min()),
        float(v[:, 2].max()),
    )


def analyse(e: Any, pl: dict[int, Plegma]) -> Koufoma | None:
    """Ένα κούφωμα από τα πλέγματα των μερών του (κόσμος, μέτρα). None αν δεν έχει γεωμετρία."""
    meri = [p for p in _meri(e) if p.id() in pl and (p == e or not (p.is_a("IfcDoor") or p.is_a("IfcWindow")))]
    soma = [p for p in meri if not (p.is_a("IfcShadingDevice") or p.is_a("IfcCovering"))] or meri
    if not soma:
        return None
    v = np.vstack([pl[p.id()][0] for p in soma])
    u, n = _axones(v[:, :2])
    c0 = (float(v[:, 0].mean()), float(v[:, 1].mean()))
    um, uM, nm, nM, z0, z1 = _ektasi(v, c0, u, n)
    kentro = (
        c0[0] + u[0] * (um + uM) / 2 + n[0] * (nm + nM) / 2,
        c0[1] + u[1] * (um + uM) / 2 + n[1] * (nm + nM) / 2,
    )
    k = Koufoma(
        gid=e.GlobalId,
        klasi=e.is_a(),
        onoma=_onoma(e),
        tag=str(getattr(e, "Tag", None) or ""),
        orofos=_onoma_orofou(e),
        kentro=kentro,
        u=u,
        n=n,
        platos=uM - um,
        katharo=uM - um,
        vathos=nM - nm,
        ypsos=z1 - z0,
        z0=z0,
        leitourgia_ifc=_leitourgia_ifc(e),
    )
    ONOMA = _onoma(e).upper()

    def ekt(p: Any) -> tuple[float, float, float, float, float, float]:
        return _ektasi(pl[p.id()][0], k.kentro, u, n)

    fylla_m = [p for p in meri if p.is_a("IfcMember") and "ΦΥΛΛΟ" in _onoma(p).upper()]
    menteses = [ekt(p) for p in meri if "ΜΕΝΤΕΣ" in _onoma(p).upper()]
    xeroulia = [ekt(p) for p in meri if "ΧΕΡΟΥΛ" in _onoma(p).upper()]
    tzamia = [ekt(p) for p in meri if p.is_a("IfcPlate") and "ΤΖΑΜ" in _onoma(p).upper()]

    if fylla_m:
        k.pigi = "μέρη (φύλλα, μεντεσέδες, χερούλια)"
        ekt_f = sorted((ekt(p) for p in fylla_m), key=lambda t: t[0])

        def plisiestero(t: tuple[float, ...]) -> int:
            uc = (t[0] + t[1]) / 2
            return min(range(len(ekt_f)), key=lambda i: max(ekt_f[i][0] - uc, uc - ekt_f[i][1], 0.0))

        m_ana: dict[int, list[tuple[float, ...]]] = {}
        for t in menteses:
            m_ana.setdefault(plisiestero(t), []).append(t)
        x_ana: dict[int, list[tuple[float, ...]]] = {}
        for t in xeroulia:
            x_ana.setdefault(plisiestero(t), []).append(t)
        for i, (a0, a1, b0, b1, za, zb) in enumerate(ekt_f):
            f = Fyllo(a0, a1)
            w, h = max(a1 - a0, 1e-6), max(zb - za, 1e-6)
            ms = m_ana.get(i, [])
            if ms:
                uc = [(t[0] + t[1]) / 2 for t in ms]
                zc = [(t[4] + t[5]) / 2 for t in ms]
                if all(abs(x - a0) < 0.25 * w for x in uc):
                    f.menteses = "u0"
                elif all(abs(x - a1) < 0.25 * w for x in uc):
                    f.menteses = "u1"
                elif all(z < za + 0.25 * h for z in zc):
                    f.menteses = "κάτω"
                elif all(z > zb - 0.25 * h for z in zc):
                    f.menteses = "πάνω"
            nc = (b0 + b1) / 2
            anafora = x_ana.get(i) or xeroulia or ms
            if anafora:
                s = _prosimo(sum((t[2] + t[3]) / 2 - nc for t in anafora) / len(anafora), 0.003)
                f.pleura = s or None
            f.energo = bool(x_ana.get(i))
            f.stathero = not ms and "ΣΤΑΘΕΡ" in ONOMA
            k.fylla.append(f)
        if "ΣΤΑΘΕΡ" in ONOMA and menteses:
            k.paratiriseis.append("το όνομα λέει «σταθερό» αλλά το κούφωμα έχει μεντεσέδες")
        for t in tzamia:
            u_t = (t[0] + t[1]) / 2
            if not any(f.u0 - 0.02 <= u_t <= f.u1 + 0.02 for f in k.fylla):
                k.fylla.append(Fyllo(t[0], t[1], stathero=True))
        k.fylla.sort(key=lambda f: f.u0)
        k.katharo = max(f.u1 for f in k.fylla) - min(f.u0 for f in k.fylla)
    else:
        pn = (v[:, :2] - np.array(k.kentro)) @ np.array(n)
        pu = (v[:, :2] - np.array(k.kentro)) @ np.array(u)
        mesa = (pn > pn.min() + 0.005) & (pn < pn.max() - 0.005)
        if mesa.any():
            k.katharo = float(pu[mesa].max() - pu[mesa].min())
            a0, a1 = float(pu[mesa].min()), float(pu[mesa].max())
        else:
            a0, a1 = -k.platos / 2, k.platos / 2
        if "ΑΝΕΛΚΥΣΤΗΡ" in ONOMA:
            k.pigi = "ενιαίο σώμα"
            k.paratiriseis.append("πόρτα ανελκυστήρα: συρόμενη κατά το όνομα· η γεωμετρία δεν δείχνει φύλλα")
        elif e.is_a("IfcDoor"):
            k.pigi = "ενιαίο σώμα: χωρίς μεντεσέδες, χερούλι ή φορά"
            k.fylla.append(Fyllo(a0, a1))
        else:
            k.pigi = "ενιαίο σώμα: χωρίς φύλλα"
    return k


# ---------------------------------------------------------------------------------------------------------------
# Ταξινόμηση κατά IFC 4.3
# ---------------------------------------------------------------------------------------------------------------


def _din_fyllou(k: Koufoma | None, f: Fyllo, n: Vec, u: Vec) -> str | None:
    if f.u_menteses is None or f.pleura is None:
        return None
    hd_u = f.u_menteses - (f.u0 + f.u1) / 2
    return din((hd_u * u[0], hd_u * u[1]), f.pleura, n)


def leitourgia_portas(fylla: list[tuple[float, str | None, int | None]]) -> str:
    """IfcDoorTypeOperationEnum από (κέντρο φύλλου κατά u, DIN, φορά) ανά ανοιγόμενο φύλλο."""
    if not fylla or any(d is None or s is None for _, d, s in fylla):
        return "NOTDEFINED"
    if len(fylla) == 1:
        return "SINGLE_SWING_LEFT" if fylla[0][1] == "rechts" else "SINGLE_SWING_RIGHT"
    if len(fylla) == 2:
        (_, _, s0), (_, _, s1) = sorted(fylla, key=lambda t: t[0])
        return "DOUBLE_DOOR_SINGLE_SWING" if s0 == s1 else "DOUBLE_DOOR_SINGLE_SWING_OPPOSITE"
    return "USERDEFINED"


_DIAIRESI = {1: "SINGLE_PANEL", 2: "DOUBLE_PANEL_VERTICAL", 3: "TRIPLE_PANEL_VERTICAL"}


def leitourgia_fyllon(k: Koufoma) -> list[str]:
    """Λειτουργία ανά φύλλο/τζάμι (από αριστερά προς δεξιά κατά u)."""
    res: list[str] = []
    for f in k.fylla:
        if f.stathero:
            res.append("FIXEDCASEMENT")
            continue
        d = _din_fyllou(k, f, k.n, k.u)
        if k.klasi == "IfcDoor":
            res.append(f"SWINGING ({d})" if d else "NOTDEFINED")
        elif f.menteses == "κάτω":
            res.append("BOTTOMHUNG")
        elif f.menteses == "πάνω":
            res.append("TOPHUNG")
        elif d:
            res.append("SIDEHUNGLEFTHAND" if d == "links" else "SIDEHUNGRIGHTHAND")
        else:
            res.append("NOTDEFINED")
    return res


def leitourgia_geometrias(k: Koufoma) -> str:
    if k.klasi == "IfcWindow":
        return _DIAIRESI.get(len(k.fylla), "USERDEFINED" if k.fylla else "NOTDEFINED")
    energa = [((f.u0 + f.u1) / 2, _din_fyllou(k, f, k.n, k.u), f.pleura) for f in k.energa]
    return leitourgia_portas(energa)


# ---------------------------------------------------------------------------------------------------------------
# DXF
# ---------------------------------------------------------------------------------------------------------------


@dataclass
class Toxo:
    kentro: Vec
    r: float
    akra: tuple[Vec, Vec]  # τα δύο άκρα (κόσμος)
    simeia: list[Vec]  # το τόξο ως πολυγωνική


@dataclass
class KatopsiSymvolon:
    arxeio: Path
    sha256: str
    toxa: list[Toxo] = field(default_factory=list)
    grammes: list[tuple[Vec, Vec]] = field(default_factory=list)


def diavase_dxf(arxeio: Path, stroseis: tuple[str, ...] = STROSEIS_DXF) -> KatopsiSymvolon:
    """Τόξα και γραμμές των στρώσεων κουφωμάτων (αρχή ονόματος, προεπιλογή `A-DOOR*`, `A-GLAZ*`), σε WCS."""
    doc = readfile(str(arxeio))
    ks = KatopsiSymvolon(Path(arxeio), _sha256(Path(arxeio)))
    arxes = tuple(s.upper() for s in stroseis)
    for e in doc.modelspace():
        if not str(e.dxf.layer).upper().startswith(arxes):
            continue
        t = e.dxftype()
        try:
            if t == "ARC":
                pts = [(float(p.x), float(p.y)) for p in ezpath.make_path(e).flattening(0.005)]
                c = e.ocs().to_wcs(e.dxf.center)
                if len(pts) >= 2:
                    ks.toxa.append(Toxo((float(c.x), float(c.y)), float(e.dxf.radius), (pts[0], pts[-1]), pts))
            elif t == "LINE":
                a, b = e.dxf.start, e.dxf.end
                ks.grammes.append(((float(a.x), float(a.y)), (float(b.x), float(b.y))))
            elif t in ("LWPOLYLINE", "POLYLINE"):
                pts = [(float(p.x), float(p.y)) for p in ezpath.make_path(e).flattening(0.005)]
                ks.grammes.extend(itertools.pairwise(pts))
        except (ValueError, TypeError, AttributeError, ZeroDivisionError):
            continue
    return ks


@dataclass
class FylloDwg:
    kentro: Vec  # μεντεσές
    r: float
    u_menteses: float
    pleura: int
    din: str
    kleisto: Vec  # μοναδιαίο, από τον μεντεσέ κατά το κλειστό φύλλο
    toxo: Toxo


@dataclass
class SymvoloDwg:
    fylla: list[FylloDwg] = field(default_factory=list)
    platos_grammon: float | None = None

    @property
    def platos(self) -> float | None:
        return sum(f.r for f in self.fylla) if self.fylla else self.platos_grammon


def fyllo_apo_toxo(t: Toxo, k: Koufoma) -> FylloDwg | None:
    dirs = []
    for p in t.akra:
        d = (p[0] - t.kentro[0], p[1] - t.kentro[1])
        m = math.hypot(*d)
        if m < 1e-9:
            return None
        dirs.append((d[0] / m, d[1] / m))
    i = max(range(2), key=lambda j: abs(_dot(dirs[j], k.u)))
    kleisto, anoixto = dirs[i], dirs[1 - i]
    s = _prosimo(_dot(anoixto, k.n), 0.2)
    if not s:
        return None
    hd = (-kleisto[0], -kleisto[1])
    return FylloDwg(t.kentro, t.r, k.topiko(t.kentro)[0], s, din(hd, s, k.n), kleisto, t)


def symvola_orofou(koufomata: list[Koufoma], ks: KatopsiSymvolon) -> tuple[dict[str, SymvoloDwg], list[Toxo]]:
    """Σύμβολο DWG ανά κούφωμα (GlobalId) και τα τόξα που δεν αντιστοιχούν σε κανένα κούφωμα του μοντέλου."""
    res = {k.gid: SymvoloDwg() for k in koufomata}
    xoris: list[Toxo] = []
    for t in ks.toxa:
        if not 0.25 <= t.r <= 2.5:
            continue
        kal: list[tuple[float, Koufoma]] = []
        for k in koufomata:
            a, b = k.topiko(t.kentro)
            ea, eb = abs(a) - (k.platos / 2 + PERITHORIO_DXF), abs(b) - (k.vathos / 2 + PERITHORIO_DXF)
            if ea <= 0 and eb <= 0:
                kal.append((abs(a) / max(k.platos, 1e-6) + abs(b), k))
        if not kal:
            xoris.append(t)
            continue
        k = min(kal, key=lambda x: x[0])[1]
        f = fyllo_apo_toxo(t, k)
        if f is None:
            xoris.append(t)
        else:
            res[k.gid].fylla.append(f)
    for k in koufomata:
        res[k.gid].fylla.sort(key=lambda f: f.u_menteses)
        diastimata: list[tuple[float, float]] = []
        for pa, pb in ks.grammes:
            d = (pb[0] - pa[0], pb[1] - pa[1])
            m = math.hypot(*d)
            if m < 0.2 or m > 4.0 or abs(_dot(d, k.u)) / m < 0.98:
                continue
            (ua, na), (ub, nb) = k.topiko(pa), k.topiko(pb)
            if abs((na + nb) / 2) > k.vathos / 2 + PERITHORIO_DXF:
                continue
            ua, ub = min(ua, ub), max(ua, ub)
            if ua < -k.platos / 2 - 0.6 or ub > k.platos / 2 + 0.6:
                continue  # γραμμή που συνεχίζει πέρα από το άνοιγμα (τοίχος, γειτονικό κούφωμα)
            if ub > -k.platos / 2 and ua < k.platos / 2:
                diastimata.append((ua, ub))
        res[k.gid].platos_grammon = platos_grammon(diastimata, k.platos)
    return res, xoris


def platos_grammon(diastimata: list[tuple[float, float]], platos: float) -> float | None:
    """Πλάτος συμβόλου από γραμμές: ενώνει διαστήματα που αγγίζονται (κενό ≤ 2 εκ.) και κρατά εκείνο που καλύπτει
    περισσότερο το [−platos/2, platos/2] του μοντέλου."""
    if not diastimata:
        return None
    omades: list[list[float]] = []
    for a, b in sorted(diastimata):
        if omades and a <= omades[-1][1] + 0.02:
            omades[-1][1] = max(omades[-1][1], b)
        else:
            omades.append([a, b])
    kalyteri = max(omades, key=lambda o: min(o[1], platos / 2) - max(o[0], -platos / 2))
    return kalyteri[1] - kalyteri[0]


# ---------------------------------------------------------------------------------------------------------------
# Τομείς φοράς και συγκρούσεις
# ---------------------------------------------------------------------------------------------------------------


def tomeas(kentro: Vec, r: float, kleisto: Vec, anoixto: Vec, vimata: int = 16) -> Polygon:
    """Τεταρτοκύκλιο φοράς από το κλειστό ως το ανοιχτό φύλλο (η μικρή γωνία)."""
    a0 = math.atan2(kleisto[1], kleisto[0])
    a1 = math.atan2(anoixto[1], anoixto[0])
    da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    pts = [kentro] + [
        (kentro[0] + r * math.cos(a0 + da * i / vimata), kentro[1] + r * math.sin(a0 + da * i / vimata))
        for i in range(vimata + 1)
    ]
    return Polygon(pts).buffer(0)


def tomeis_koufomatos(k: Koufoma, s: SymvoloDwg | None) -> tuple[list[Polygon], str]:
    """Τομείς φοράς: από το μοντέλο αν τους ξέρει, αλλιώς από το DWG. Επιστρέφει και την πηγή."""
    apo_m: list[Polygon] = []
    for f in k.energa:
        if f.u_menteses is None or f.pleura is None or f.menteses not in ("u0", "u1"):
            continue
        c = k.kosmos(f.u_menteses, f.pleura * k.vathos / 2)
        pros = 1.0 if f.menteses == "u0" else -1.0
        apo_m.append(tomeas(c, f.platos, (pros * k.u[0], pros * k.u[1]), (f.pleura * k.n[0], f.pleura * k.n[1])))
    if apo_m:
        return apo_m, "μοντέλο"
    if s is not None and s.fylla:
        return [tomeas(f.kentro, f.r, f.kleisto, (f.pleura * k.n[0], f.pleura * k.n[1])) for f in s.fylla], "DWG"
    return [], ""


# ---------------------------------------------------------------------------------------------------------------
# Σύγκριση
# ---------------------------------------------------------------------------------------------------------------


def _m(x: float | None) -> str:
    return "" if x is None else f"{x:.2f}"


def _fora_keimeno(k: Koufoma, s: int | None) -> str:
    if s is None:
        return ""
    xoros = k.xoroi.get(s, "")
    return f"προς {xoros}" if xoros else ("προς +n" if s > 0 else "προς −n")


def sygkrine(k: Koufoma, s: SymvoloDwg) -> tuple[dict[str, str], list[str]]:
    """Σύγκριση μοντέλου ↔ DWG για πλάτος, φύλλα, μεντεσέδες (DIN) και φορά. (στήλες, είδη διαφοράς)."""
    diafores: list[str] = []
    st: dict[str, str] = {}
    energa = k.energa
    m_din = [_din_fyllou(k, f, k.n, k.u) for f in energa]
    m_fora = [f.pleura for f in energa]
    gnosto = bool(energa) and all(d is not None for d in m_din) and all(x is not None for x in m_fora)
    dwg_p = s.platos
    if dwg_p is None:
        st["σύγκριση_πλάτους"] = "χωρίς σύμβολο στο DWG"
        diafores.append(D_XORIS_DWG)
    elif min(abs(dwg_p - k.platos), abs(dwg_p - k.katharo)) <= ANOXI_PLATOUS:
        st["σύγκριση_πλάτους"] = "ίδιο"
    else:
        st["σύγκριση_πλάτους"] = f"διαφορά {dwg_p - k.platos:+.2f}"
        diafores.append(D_PLATOS)
    if s.fylla and k.klasi == "IfcDoor":
        if not energa:
            st["σύγκριση_φύλλων"] = "άγνωστο στο μοντέλο"
        elif len(energa) == len(s.fylla) and all(
            abs(a.platos - b.r) <= ANOXI_PLATOUS for a, b in zip(energa, s.fylla, strict=False)
        ):
            st["σύγκριση_φύλλων"] = "ίδιο"
        elif len(energa) == len(s.fylla) and not gnosto and len(energa) == 1:
            st["σύγκριση_φύλλων"] = "ίδιο πλήθος"
        else:
            st["σύγκριση_φύλλων"] = "διαφορά"
            diafores.append(D_FYLLA)
        dwg_din = [f.din for f in s.fylla]
        dwg_fora = [f.pleura for f in s.fylla]
        if not gnosto:
            st["σύγκριση_μεντεσέδων"] = st["σύγκριση_φοράς"] = "άγνωστο στο μοντέλο"
            diafores.append(D_AGNOSTO)
        else:
            st["σύγκριση_μεντεσέδων"] = "ίδιο" if sorted(map(str, m_din)) == sorted(dwg_din) else "διαφορά"
            st["σύγκριση_φοράς"] = "ίδιο" if sorted(map(str, m_fora)) == sorted(map(str, dwg_fora)) else "διαφορά"
            if st["σύγκριση_μεντεσέδων"] == "διαφορά":
                diafores.append(D_MENTESES)
            if st["σύγκριση_φοράς"] == "διαφορά":
                diafores.append(D_FORA)
    else:
        txt = "το DWG δεν δείχνει φορά (χωρίς τόξο)" if dwg_p is not None else "—"
        st["σύγκριση_φύλλων"] = st["σύγκριση_μεντεσέδων"] = st["σύγκριση_φοράς"] = txt
    return st, diafores


def grammi(aa: int, k: Koufoma, s: SymvoloDwg, sygkrousi: str) -> dict[str, Any]:
    st, diafores = sygkrine(k, s)
    if sygkrousi:
        diafores.append(D_SYGKROUSI)
    energa = k.energa
    dwg_energa = [(f.u_menteses, f.din, f.pleura) for f in s.fylla]
    return {
        "α/α": aa,
        "όροφος": k.orofos,
        "GlobalId": k.gid,
        "Tag": k.tag,
        "όνομα": k.onoma,
        "κλάση": k.klasi,
        "τοίχος": k.toixos,
        "τοίχος_GlobalId": k.toixos_gid,
        "x": round(k.kentro[0], 3),
        "y": round(k.kentro[1], 3),
        "πλάτος_ολικό": _m(k.platos),
        "πλάτος_καθαρό": _m(k.katharo),
        "ύψος": _m(k.ypsos),
        "βάθος": _m(k.vathos),
        "πηγή_μοντέλου": k.pigi,
        "λειτουργία_IFC_στο_μοντέλο": k.leitourgia_ifc or "(κενό)",
        "φύλλα_μοντέλο": str(len(energa)) if energa else "",
        "πλάτη_φύλλων_μοντέλο": " + ".join(_m(f.platos) for f in energa),
        "μεντεσέδες_DIN_μοντέλο": " / ".join(_din_fyllou(k, f, k.n, k.u) or "άγνωστο" for f in energa),
        "φορά_μοντέλο": " / ".join(_fora_keimeno(k, f.pleura) or "άγνωστη" for f in energa),
        "λειτουργία_IFC_από_γεωμετρία": leitourgia_geometrias(k),
        "λειτουργία_φύλλων_μοντέλο": " | ".join(leitourgia_fyllon(k)),
        "σταθερά_τζάμια": str(sum(1 for f in k.fylla if f.stathero)),
        "σύμβολο_DWG": "τόξο" if s.fylla else ("γραμμές" if s.platos_grammon is not None else "κανένα"),
        "πλάτος_DWG": _m(s.platos),
        "φύλλα_DWG": str(len(s.fylla)) if s.fylla else "",
        "πλάτη_φύλλων_DWG": " + ".join(_m(f.r) for f in s.fylla),
        "μεντεσέδες_DIN_DWG": " / ".join(f.din for f in s.fylla),
        "φορά_DWG": " / ".join(_fora_keimeno(k, f.pleura) for f in s.fylla),
        "λειτουργία_IFC_από_DWG": leitourgia_portas([(u, d, p) for u, d, p in dwg_energa]) if s.fylla else "",
        **st,
        "σύγκρουση_φοράς": sygkrousi,
        "διαφορές": "; ".join(dict.fromkeys(diafores)),
        "παρατηρήσεις": "; ".join(k.paratiriseis),
    }


# ---------------------------------------------------------------------------------------------------------------
# Κύρια ροή
# ---------------------------------------------------------------------------------------------------------------


@dataclass
class Orofos:
    onoma: str
    koufomata: list[Koufoma] = field(default_factory=list)
    toixoi_tomi: Any = None
    toixoi: list[tuple[Any, Any]] = field(default_factory=list)  # (στοιχείο, αποτύπωμα)
    skales: Any = None
    xoroi: list[tuple[str, Any]] = field(default_factory=list)
    dxf: KatopsiSymvolon | None = None
    symvola: dict[str, SymvoloDwg] = field(default_factory=dict)
    xoris: list[Toxo] = field(default_factory=list)
    tomeis: dict[str, tuple[list[Polygon], str]] = field(default_factory=dict)


@dataclass
class Apotelesma:
    ifc: Path
    ifc_sha256: str
    grammes: list[dict[str, Any]]
    orofoi: dict[str, Orofos]  # μόνο όσοι έχουν κουφώματα
    dxf: dict[str, tuple[Path, str]]


def _onoma_xorou(x: Any) -> str:
    a, b = str(x.Name or ""), str(getattr(x, "LongName", None) or "")
    return f"{a} {b}".strip() if b and b != a else a


def _sygkrouseis(k: Koufoma, o: Orofos) -> str:
    tomeis, pigi = o.tomeis.get(k.gid, ([], ""))
    if not tomeis:
        return ""
    sym: list[str] = []
    for t in tomeis:
        mesa = t.buffer(-0.03)
        if mesa.is_empty:
            continue
        if o.toixoi_tomi is not None and mesa.intersection(o.toixoi_tomi).area > ELAXISTO_EMVADO:
            sym.append("τοίχος/κολόνα")
        if o.skales is not None and mesa.intersection(o.skales).area > ELAXISTO_EMVADO:
            sym.append("σκάλα")
        for k2 in o.koufomata:
            if k2.gid == k.gid:
                continue
            for t2 in o.tomeis.get(k2.gid, ([], ""))[0]:
                if mesa.intersection(t2).area > ELAXISTO_EMVADO:
                    sym.append(f"πόρτα {k2.tag or k2.gid}")
    if not sym:
        return ""
    return f"{', '.join(dict.fromkeys(sym))} (φορά από {pigi})"


def _anoigmata(f: Any) -> list[Any]:
    return [e for e in [*f.by_type("IfcDoor"), *f.by_type("IfcWindow")] if not _einai_omada(e)]


def _seira(k: Koufoma) -> tuple[str, str, str, str]:
    return (k.klasi, k.tag, k.onoma, k.gid)


def _vres_xorous(k: Koufoma, xoroi: list[tuple[str, Any]]) -> None:
    """Ο χώρος σε κάθε πλευρά του κουφώματος, από τα αποτυπώματα των χώρων του ορόφου."""
    for pl_ in (1, -1):
        p = Point(k.kosmos(0.0, pl_ * (k.vathos / 2 + 0.35)))
        for onoma, g in xoroi:
            if g.contains(p):
                k.xoroi[pl_] = onoma
                break


@dataclass
class KoufomataOrofon:
    ifc_sha256: str
    orofoi: dict[str, list[Koufoma]]  # κάθε όροφος με κουφώματα· κενή λίστα = δεν ζητήθηκε, χωρίς γεωμετρία
    orofoi_ifc: list[str]  # τα ονόματα όλων των ορόφων του IFC


def koufomata_orofon(ifc: Path, zitoumenos: Callable[[str], bool], *, nimata: int | None = None) -> KoufomataOrofon:
    """Τα κουφώματα μόνο των ορόφων που ζητούνται, με τους χώρους στις δύο πλευρές τους. Μόνο ανάγνωση.

    Ίδια κουφώματα με την `apografi`, χωρίς τοίχο και σκάλες. Η γεωμετρία είναι όλος ο χρόνος σε μεγάλο μοντέλο:
    υπολογίζεται σε ένα πέρασμα, μόνο για κουφώματα (με τα μέρη τους) και χώρους των ζητούμενων ορόφων. Όροφος που δεν
    ζητείται γράφεται αν έχει κούφωμα με αναπαράσταση στο IFC."""
    ifc = Path(ifc)
    sha = _sha256(ifc)
    f = ifcopenshell.open(str(ifc))
    orofoi: dict[str, list[Koufoma]] = {}
    anoigmata = []
    meri: dict[int, Any] = {}
    for e in _anoigmata(f):
        onoma = _onoma_orofou(e)
        if zitoumenos(onoma):
            anoigmata.append(e)
            meri |= {p.id(): p for p in _meri(e)}
        elif any(getattr(p, "Representation", None) is not None for p in _meri(e)):
            orofoi.setdefault(onoma, [])
    xoroi = [(o, x) for x in f.by_type("IfcSpace") if zitoumenos(o := _onoma_orofou(x))]
    pl = plegmata(f, [*meri.values(), *(x for _, x in xoroi)], nimata=nimata)
    for e in anoigmata:
        k = analyse(e, pl)
        if k is not None:
            orofoi.setdefault(k.orofos, []).append(k)
    for onoma, koufomata in orofoi.items():
        if not koufomata:
            continue
        koufomata.sort(key=_seira)
        apot = [(_onoma_xorou(x), apotyposa(pl[x.id()])) for o, x in xoroi if o == onoma and x.id() in pl]
        for k in koufomata:
            _vres_xorous(k, apot)
    if _sha256(ifc) != sha:
        raise RuntimeError("το IFC άλλαξε κατά την ανάγνωση")
    return KoufomataOrofon(sha, orofoi, sorted({_onoma_orofou(s) for s in f.by_type("IfcBuildingStorey")}))


def apografi(
    ifc: Path, dxf_fakelos: Path | None = None, *, protypo: str = r"^A-FP(\d\d)", nimata: int | None = None
) -> Apotelesma:
    """Απογραφή όλων των κουφωμάτων και σύγκριση με τα DXF του φακέλου (αν δοθεί). Μόνο ανάγνωση."""
    ifc = Path(ifc)
    sha = _sha256(ifc)
    f = ifcopenshell.open(str(ifc))
    anoigmata = _anoigmata(f)
    meri = {p.id(): p for e in anoigmata for p in _meri(e)}
    toixoi = [*f.by_type("IfcWall"), *f.by_type("IfcColumn")]
    skales = [x for c in ("IfcStair", "IfcStairFlight", "IfcRamp", "IfcRampFlight") for x in f.by_type(c)]
    xoroi = f.by_type("IfcSpace")
    pl = plegmata(f, [*meri.values(), *toixoi, *skales, *xoroi], nimata=nimata)

    orofoi: dict[str, Orofos] = {}
    for e in anoigmata:
        k = analyse(e, pl)
        if k is None:
            continue
        orofoi.setdefault(k.orofos, Orofos(k.orofos)).koufomata.append(k)

    def zr(x: Any) -> tuple[float, float]:
        v = pl[x.id()][0]
        return float(v[:, 2].min()), float(v[:, 2].max())

    toixoi_z = [(w, zr(w)) for w in toixoi if w.id() in pl]
    skales_z = [(x, zr(x)) for x in skales if x.id() in pl]
    apotyp: dict[int, Any] = {}

    def apot(x: Any) -> Any:
        if x.id() not in apotyp:
            apotyp[x.id()] = apotyposa(pl[x.id()])
        return apotyp[x.id()]

    for o in orofoi.values():
        o.koufomata.sort(key=_seira)
        z_portes = [k.z0 for k in o.koufomata if k.klasi == "IfcDoor"] or [k.z0 for k in o.koufomata]
        z = float(np.median(z_portes)) + YPSOS_TOMIS
        # τοίχοι κατά ύψος (όχι κατά όροφο): κόβονται στο z, ανεξάρτητα από το πού είναι καταχωρισμένοι
        tomes = []
        for w, (za, zb) in toixoi_z:
            if za < z < zb:
                tomes.append(tomi(pl[w.id()], z))
                o.toixoi.append((w, apot(w)))
        o.toixoi_tomi = enosi(tomes) if tomes else None
        sk = [apot(x) for x, (za, zb) in skales_z if za < z + 1.0 and zb > z - YPSOS_TOMIS]
        o.skales = enosi(sk) if sk else None
        o.xoroi = [(_onoma_xorou(x), apot(x)) for x in xoroi if x.id() in pl and _onoma_orofou(x) == o.onoma]
        for k in o.koufomata:
            if o.toixoi:
                # οι τοίχοι συνήθως σταματούν στις παραστάδες: απόσταση από το ορθογώνιο του ανοίγματος
                orth = k.orthogonio()
                w, g = min(o.toixoi, key=lambda t: t[1].distance(orth) if not t[1].is_empty else math.inf)
                if not g.is_empty and g.distance(orth) <= ANOXI_TOIXOU:
                    k.toixos, k.toixos_gid = _onoma(w), w.GlobalId
            _vres_xorous(k, o.xoroi)

    dxf_info: dict[str, tuple[Path, str]] = {}
    if dxf_fakelos is not None:
        arxeia = vres_dxf(Path(dxf_fakelos), protypo)
        for onoma, o in orofoi.items():
            if re.fullmatch(r"-?\d+", onoma.strip()) and int(onoma) in arxeia:
                o.dxf = diavase_dxf(arxeia[int(onoma)])
                o.symvola, o.xoris = symvola_orofou(o.koufomata, o.dxf)
                dxf_info[onoma] = (o.dxf.arxeio, o.dxf.sha256)

    grammes: list[dict[str, Any]] = []
    for onoma in sorted(orofoi):
        o = orofoi[onoma]
        diplo: dict[str, list[str]] = {}
        for i, k in enumerate(o.koufomata):
            for k2 in o.koufomata[i + 1 :]:
                if (
                    math.dist(k.kentro, k2.kentro) < 0.05
                    and abs(k.platos - k2.platos) < ANOXI_PLATOUS
                    and abs(k.z0 - k2.z0) < 0.05
                ):
                    diplo.setdefault(k.gid, []).append(k2.tag or k2.gid)
                    diplo.setdefault(k2.gid, []).append(k.tag or k.gid)
        ektasi = enosi([g.buffer(1.0) for _, g in o.toixoi]) if o.toixoi else None
        for k in o.koufomata:
            if k.klasi == "IfcDoor":
                o.tomeis[k.gid] = tomeis_koufomatos(k, o.symvola.get(k.gid))
        for k in o.koufomata:
            s = o.symvola.get(k.gid, SymvoloDwg())
            g = grammi(len(grammes) + 1, k, s, _sygkrouseis(k, o) if k.klasi == "IfcDoor" else "")
            if o.dxf is None:
                g["σύμβολο_DWG"] = g["σύγκριση_πλάτους"] = "χωρίς DXF ορόφου"
                g["διαφορές"] = "; ".join(x for x in g["διαφορές"].split("; ") if x and x != D_XORIS_DWG)
            if k.gid in diplo:
                g["διαφορές"] = "; ".join(filter(None, [g["διαφορές"], D_DIPLO]))
                g["παρατηρήσεις"] = "; ".join(
                    filter(None, [g["παρατηρήσεις"], "ίδια θέση και πλάτος με " + ", ".join(diplo[k.gid])])
                )
            grammes.append(g)
        for t in o.xoris:
            grammes.append(
                {
                    **dict.fromkeys(STILES, ""),
                    "α/α": len(grammes) + 1,
                    "όροφος": onoma,
                    "κλάση": "(μόνο DWG)",
                    "x": round(t.kentro[0], 3),
                    "y": round(t.kentro[1], 3),
                    "σύμβολο_DWG": "τόξο",
                    "πλάτος_DWG": _m(t.r),
                    "φύλλα_DWG": "1",
                    "πλάτη_φύλλων_DWG": _m(t.r),
                    "διαφορές": D_MONO_DWG if ektasi is not None and ektasi.contains(Point(t.kentro)) else D_EKTOS,
                }
            )
    if _sha256(ifc) != sha:
        raise RuntimeError("το IFC άλλαξε κατά την ανάγνωση")
    return Apotelesma(ifc, sha, grammes, orofoi, dxf_info)


# ---------------------------------------------------------------------------------------------------------------
# Έξοδοι
# ---------------------------------------------------------------------------------------------------------------


def _asfalis(x: Any) -> Any:
    if isinstance(x, str) and x[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + x
    return x


def csv_bytes(a: Apotelesma) -> bytes:
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(STILES)
    for g in a.grammes:
        w.writerow([_asfalis(g.get(c, "")) for c in STILES])
    return b"\xef\xbb\xbf" + s.getvalue().encode("utf-8")


_STILES_MD = (
    "α/α",
    "Tag",
    "όνομα",
    "πλάτος_ολικό",
    "πλάτος_DWG",
    "φύλλα_μοντέλο",
    "φύλλα_DWG",
    "μεντεσέδες_DIN_μοντέλο",
    "μεντεσέδες_DIN_DWG",
    "φορά_μοντέλο",
    "φορά_DWG",
    "λειτουργία_IFC_από_γεωμετρία",
    "λειτουργία_IFC_από_DWG",
    "διαφορές",
)


def _md_keli(x: Any) -> str:
    return str(x).replace("|", "\\|").replace("\n", " ")


def synopsi(a: Apotelesma) -> dict[str, Any]:
    eidi: Counter[str] = Counter()
    ana_orofo: dict[str, Counter[str]] = {}
    for g in a.grammes:
        for d in filter(None, (x.strip() for x in str(g["διαφορές"]).split(";"))):
            eidi[d] += 1
            ana_orofo.setdefault(str(g["όροφος"]), Counter())[d] += 1
    klaseis = Counter(str(g["κλάση"]) for g in a.grammes)
    pigi = Counter(str(g["πηγή_μοντέλου"]) for g in a.grammes if g["πηγή_μοντέλου"])
    return {
        "ifc": str(a.ifc),
        "ifc_sha256": a.ifc_sha256,
        "dxf": {k: {"arxeio": str(p), "sha256": h} for k, (p, h) in sorted(a.dxf.items())},
        "grammes": len(a.grammes),
        "ana_klasi": dict(sorted(klaseis.items())),
        "pigi_montelou": dict(sorted(pigi.items())),
        "diafores": dict(eidi.most_common()),
        "diafores_ana_orofo": {k: dict(v.most_common()) for k, v in sorted(ana_orofo.items())},
        "xoris_diafora": sum(1 for g in a.grammes if not g["διαφορές"]),
    }


def md_bytes(a: Apotelesma) -> bytes:
    out = [
        "# Απογραφή κουφωμάτων: μοντέλο IFC ↔ κάτοψη DWG",
        "",
        f"IFC: `{a.ifc.name}` · sha256 `{a.ifc_sha256}`",
        "",
        "Μεντεσέδες κατά DIN 107 (όπως τους βλέπει όποιος στέκεται στην πλευρά προς την οποία ανοίγει η πόρτα). "
        "Πλήρεις στήλες στο CSV.",
        "",
    ]
    for onoma in sorted({str(g["όροφος"]) for g in a.grammes}):
        out += [f"## Όροφος {onoma}", ""]
        if onoma in a.dxf:
            out += [f"DXF: `{a.dxf[onoma][0].name}` · sha256 `{a.dxf[onoma][1]}`", ""]
        out.append("| " + " | ".join(_STILES_MD) + " |")
        out.append("|" + "---|" * len(_STILES_MD))
        for g in a.grammes:
            if str(g["όροφος"]) == onoma:
                out.append("| " + " | ".join(_md_keli(g.get(c, "")) for c in _STILES_MD) + " |")
        out.append("")
    return "\n".join(out).encode("utf-8")


def synopsi_md_bytes(a: Apotelesma) -> bytes:
    s = synopsi(a)
    out = [
        "# Σύνοψη απογραφής κουφωμάτων",
        "",
        f"- IFC: `{a.ifc.name}` (sha256 `{a.ifc_sha256}`)",
        f"- Γραμμές: {s['grammes']} · χωρίς διαφορά: {s['xoris_diafora']}",
        "",
        "## Ανά κλάση",
        "",
        *[f"- {k}: {v}" for k, v in s["ana_klasi"].items()],
        "",
        "## Πηγή των στοιχείων του μοντέλου",
        "",
        *[f"- {k}: {v}" for k, v in s["pigi_montelou"].items()],
        "",
        "## Διαφορές ανά είδος",
        "",
        *[f"- {k}: {v}" for k, v in s["diafores"].items()],
        "",
        "## Διαφορές ανά όροφο",
        "",
    ]
    for o, d in s["diafores_ana_orofo"].items():
        out.append(f"- {o}: " + ", ".join(f"{k} {v}" for k, v in d.items()))
    out.append("")
    return "\n".join(out).encode("utf-8")


def _symvolo_montelou(kv: Kamvas, k: Koufoma, xroma: tuple[int, int, int]) -> None:
    kv.perigramma(k.orthogonio(), xroma, 1)
    for f in k.energa:
        if f.u_menteses is None or f.pleura is None or f.menteses not in ("u0", "u1"):
            continue
        c = k.kosmos(f.u_menteses, f.pleura * k.vathos / 2)
        pros = 1.0 if f.menteses == "u0" else -1.0
        t = tomeas(c, f.platos, (pros * k.u[0], pros * k.u[1]), (f.pleura * k.n[0], f.pleura * k.n[1]))
        kv.perigramma(t, xroma, 2)


def png_orofou(a: Apotelesma, onoma: str, megisto: int = 2400) -> bytes | None:
    o = a.orofoi.get(onoma)
    if o is None:
        return None
    geo: list[Any] = [k.orthogonio() for k in o.koufomata]
    if o.toixoi_tomi is not None and not o.toixoi_tomi.is_empty:
        geo.append(o.toixoi_tomi)
    if o.dxf is not None:
        geo += [LineString(t.simeia) for t in o.dxf.toxa if len(t.simeia) > 1]
    geo = [g for g in geo if not g.is_empty]
    if not geo:
        return None
    b = np.array([g.bounds for g in geo])
    oria = (float(b[:, 0].min()) - 1, float(b[:, 1].min()) - 1, float(b[:, 2].max()) + 1, float(b[:, 3].max()) + 1)
    kv = Kamvas(oria, megisto)
    if o.toixoi_tomi is not None:
        kv.gemise(o.toixoi_tomi, GKRI)
    if o.dxf is not None:
        for p, q in o.dxf.grammes:
            kv.grammi(p, q, MAVRO)
        for t in o.dxf.toxa:
            for p, q in zip(t.simeia[:-1], t.simeia[1:], strict=False):
                kv.grammi(p, q, MAVRO)
    for k in o.koufomata:
        _symvolo_montelou(kv, k, KOKKINO)
    for g in a.grammes:
        if str(g["όροφος"]) != onoma or not g["διαφορές"]:
            continue
        x, y = float(g["x"]), float(g["y"])
        kv.perigramma(Point(x, y).buffer(0.9, quad_segs=4), MPLE, 2)
        kv.keimeno(x, y + 1.05, str(g["α/α"]), MPLE, 2)
    return kv.png()


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    fakelos = Path(fakelos)
    fakelos.mkdir(parents=True, exist_ok=True)
    arxeia = {
        ARXEIO_CSV: csv_bytes(a),
        ARXEIO_MD: md_bytes(a),
        ARXEIO_SYNOPSI_MD: synopsi_md_bytes(a),
        ARXEIO_SYNOPSI_JSON: (json.dumps(synopsi(a), ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    }
    for onoma in sorted(a.orofoi):
        png = png_orofou(a, onoma)
        if png is not None:
            arxeia[f"{PROTHEMA_PNG}{re.sub(r'[^0-9A-Za-z_-]', '_', onoma)}.png"] = png
    res = []
    for n, d in arxeia.items():
        p = fakelos / n
        p.write_bytes(d)
        res.append(p)
    return res
