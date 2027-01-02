"""Κάθε άνοιγμα σε τοιχοποιία έχει από πάνω πρέκι, δοκάρι ή πλάκα, και το πρέκι πατά και στις δύο πλευρές (ADR-0034).

Μετρά τα σώματα, όχι τις δηλώσεις: κάτω όψη τούβλου χωρίς στήριγμα από κάτω της είναι λάθος, είτε ο τοίχος είναι
κομμάτια γύρω από το άνοιγμα είτε ένα σώμα με κομμένη οπή. Το IFC μόνο διαβάζεται.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np
import shapely
from numpy.typing import NDArray
from shapely.geometry import LineString, Polygon, box

from ..epikalypseis.elegxos import _orofos
from ..epikalypseis.epilogi import Epilogi, diavase_epilogi
from ..epikalypseis.somata import Plegma, anoixto_mikos, tomi
from ..koufomata.opes import KLASEIS, einai_koufoma
from ..plegma import etoima_trigona, plegmata

Fl = NDArray[np.float64]
VIMA_M = 0.01  # βήμα μέτρησης κατά μήκος του τοίχου
STROGG_M = 5e-5
STATHMI_M = 1e-3  # όψεις με μικρότερη διαφορά ύψους είναι στην ίδια στάθμη
OMADES = ("preki", "toixopoiia", "stirizei")  # με αυτή τη σειρά: ένα στοιχείο μπαίνει στην πρώτη που το πιάνει


@dataclass(frozen=True)
class KanonasEdrasis:
    """Άλλη ελάχιστη έδραση, για πρέκι που οι τοίχοι από πάνω του ταιριάζουν όλοι."""

    kodikos: str
    toixos: Epilogi
    paxos_m: float
    max_anoigma_m: float
    max_toublo_m: float
    edrasi_m: float


@dataclass(frozen=True)
class Parametroi:
    toixopoiia: tuple[Epilogi, ...]
    preki: tuple[Epilogi, ...]
    stirizei: tuple[Epilogi, ...]
    edrasi_m: float
    edrasi_kanones: tuple[KanonasEdrasis, ...]
    anoxi_paxous_m: float
    min_anoigma_m: float
    anoxi_epafis_m: float
    min_stirixi_paxous: float
    anoxi_edrasis_m: float
    anazitisi_m: float
    konta_m: float
    piges: dict[str, dict[str, Any]] = field(default_factory=dict)


def _diavase_kanones(lista: Any) -> tuple[KanonasEdrasis, ...]:
    if not isinstance(lista, list):
        raise ValueError("edrasi_kanones: θέλει λίστα")
    onomata = [x.name for x in fields(KanonasEdrasis)]
    r: list[KanonasEdrasis] = []
    for y in lista:
        if not isinstance(y, dict) or set(y) != set(onomata):
            raise ValueError(f"edrasi_kanones: κάθε κανόνας έχει ακριβώς τα {', '.join(onomata)}")
        kodikos = str(y["kodikos"]).strip()
        if not kodikos or kodikos in {x.kodikos for x in r}:
            raise ValueError("edrasi_kanones: κάθε κανόνας έχει δικό του κωδικό")
        arithmoi = {k: y[k] for k in onomata if k.endswith("_m")}
        if any(isinstance(x, bool) or not isinstance(x, int | float) or x <= 0 for x in arithmoi.values()):
            raise ValueError(f"edrasi_kanones, {kodikos}: θετικοί αριθμοί σε μέτρα")
        toixos = diavase_epilogi(y["toixos"])
        if toixos.ola or toixos.layer:
            raise ValueError(f"edrasi_kanones, {kodikos}: ο τοίχος διαλέγεται με υλικό, όνομα ή ιδιότητα")
        r.append(KanonasEdrasis(kodikos, toixos, **{k: float(x) for k, x in arithmoi.items()}))
    return tuple(r)


def diavase_parametrous(ergo: Path | None = None) -> Parametroi:
    """Οι προεπιλογές, με όσα αλλάζει το αρχείο του έργου. Κάθε αλλαγή θέλει πηγή."""
    d = json.loads(Path(__file__).with_name("parametroi.json").read_text(encoding="utf-8"))
    if ergo is not None:
        neo = json.loads(ergo.read_text(encoding="utf-8-sig"))
        if not isinstance(neo, dict) or set(neo) - set(d):
            raise ValueError(f"{ergo.name}: δεκτά κλειδιά είναι τα {', '.join(d)}")
        for k, x in neo.items():
            if not isinstance(x, dict) or set(x) != {"timi", "pigi"} or not str(x["pigi"]).strip():
                raise ValueError(f"{ergo.name}: το {k} θέλει «timi» και «pigi»")
        d |= neo
    r: dict[str, Any] = {}
    for k, x in d.items():
        if k in OMADES:
            if not isinstance(x["timi"], list) or not x["timi"]:
                raise ValueError(f"{k}: θέλει λίστα με μία επιλογή τουλάχιστον")
            r[k] = tuple(diavase_epilogi(y) for y in x["timi"])
        elif k == "edrasi_kanones":
            r[k] = _diavase_kanones(x["timi"])
        elif isinstance(x["timi"], bool) or not isinstance(x["timi"], int | float) or x["timi"] <= 0:
            raise ValueError(f"{k}: θέλει θετικό αριθμό")
        else:
            r[k] = float(x["timi"])
    if r["min_stirixi_paxous"] > 1:
        raise ValueError("min_stirixi_paxous: μέρος του πάχους, ως 1")
    return Parametroi(**r, piges=d)


@dataclass
class Soma:
    e: Any
    omada: str
    v: Fl
    t: NDArray[np.int64]
    anoixto: bool = False
    kato: Fl = field(init=False)
    ano: Fl = field(init=False)

    def __post_init__(self) -> None:
        self.kato, self.ano = self.v[self.t].min(axis=(0, 1)), self.v[self.t].max(axis=(0, 1))

    @property
    def plegma(self) -> Plegma:
        return self.v, self.t


@dataclass(frozen=True)
class Keno:
    """Ένα κομμάτι κάτω όψης χωρίς στήριγμα, και πόσο πατά το σώμα δεξιά και αριστερά του."""

    mikos: float
    edraseis: tuple[float, float]
    akra: tuple[tuple[float, float], tuple[float, float]]  # πού τελειώνει κάθε έδραση
    kentro: tuple[float, float]
    aksonas: tuple[float, float]
    platos: float


def kato_opseis(plegma: Plegma) -> list[tuple[float, Any]]:
    """[(z, πολύγωνο)] των οριζόντιων όψεων που κοιτούν κάτω."""
    v, t = plegma
    tr = v[t]
    n = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
    m = np.linalg.norm(n, axis=1)
    tr = tr[(m > 1e-8) & (n[:, 2] < -0.99 * m)]
    if not len(tr):
        return []
    z = tr[:, :, 2].mean(axis=1)
    seira = np.argsort(z, kind="stable")
    omades = np.split(seira, np.flatnonzero(np.diff(z[seira]) > STATHMI_M) + 1)
    r = []
    for o in omades:
        p = shapely.union_all(shapely.polygons(tr[o][:, :, :2]), grid_size=1e-5)
        r += [(float(z[o].min()), x) for x in shapely.get_parts(p) if x.area > 1e-4]
    return r


class Stirigmata:
    """Ό,τι μπορεί να κρατήσει κάτι από κάτω του."""

    def __init__(self, somata: Iterable[Soma], anoxi_m: float) -> None:
        self.s = list(somata)
        self.anoxi = anoxi_m
        self.kato = np.array([x.kato for x in self.s]).reshape(-1, 3)
        self.ano = np.array([x.ano for x in self.s]).reshape(-1, 3)

    def konta(self, p: Any, z0: float, z1: float) -> list[Soma]:
        """Όσα έχουν κάτι ανάμεσα στα z0 και z1, πάνω στο περίγραμμα του p."""
        x0, y0, x1, y1 = p.bounds
        k = (self.kato < (x1, y1, z1)).all(axis=1) & (self.ano > (x0, y0, z0)).all(axis=1)
        return [self.s[i] for i in np.flatnonzero(k)]

    def kato_apo(self, p: Any, z: float) -> tuple[Any, list[Soma]]:
        """(πού πατά το p, όσα στηρίγματα από κάτω του έχουν ανοιχτό πλέγμα)."""
        kouti = box(*p.bounds).buffer(0.02, join_style="mitre")
        geitones = self.konta(p, z - self.anoxi, z - 2 * STATHMI_M)
        kommatia = []
        for s in geitones:
            if s.anoixto or not p.intersects(box(*s.kato[:2], *s.ano[:2])):
                continue
            for dz in (2 * STATHMI_M, self.anoxi / 2, self.anoxi):
                if s.kato[2] < z - dz < s.ano[2]:
                    kommatia.append(tomi(s.plegma, z - dz, kouti))
        return shapely.union_all(kommatia).intersection(p), [s for s in geitones if s.anoixto]

    def pano_apo(self, q: tuple[float, float], z: float) -> tuple[float, list[Soma]] | None:
        """(ως ποιο ύψος φτάνουν, ποια είναι) τα σώματα στη σειρά πάνω από το σημείο q. None όταν δεν μετριέται."""
        diastimata: list[tuple[float, float, int]] = []
        poia: list[Soma] = []
        for s in self.konta(shapely.points(q), z - self.anoxi, np.inf):
            ypsi = np.unique(_tomes(s, q).round(4))
            if s.anoixto or len(ypsi) % 2:
                return None
            for a, b in ypsi.reshape(-1, 2):
                diastimata.append((float(a), float(b), len(poia)))
                poia.append(s)
        telos = z
        r: list[Soma] = []
        for a, b, i in sorted(diastimata):
            if a <= telos + self.anoxi and b > telos + 1e-3:
                telos = b
                r.append(poia[i])
        return telos - z, r

    def epomeno(self, q: tuple[float, float], z: float) -> tuple[float, Soma] | None:
        """(πόσο πιο κάτω από το z είναι, ποιο είναι) το πρώτο σώμα κάτω από το σημείο q."""
        r = None
        for s in self.konta(shapely.points(q), -np.inf, z):
            ypsi = _tomes(s, q)
            ypsi = ypsi[ypsi < z - 1e-4]
            if len(ypsi) and (r is None or z - ypsi.max() < r[0]):
                r = float(z - ypsi.max()), s
        return r


def _tomes(s: Soma, q: tuple[float, float]) -> Fl:
    """Σε ποια ύψη κόβει το σώμα η κατακόρυφη στο q."""
    tr = s.v[s.t]
    a, b, c = (tr[:, i, :2] - q for i in range(3))
    w = np.stack([_stavros(b, c), _stavros(c, a), _stavros(a, b)], axis=1)
    olo = w.sum(axis=1)
    k = (np.abs(olo) > 1e-12) & ((w * np.sign(olo)[:, None]) >= -1e-12).all(axis=1)
    return np.asarray((w[k] * tr[k][:, :, 2]).sum(axis=1) / olo[k])


def _stavros(a: Fl, b: Fl) -> Fl:
    return np.asarray(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])


def _dieythynsi(p: Any, f: Any) -> Fl:
    """Η φορά του τοίχου στο κενό f: η ακμή του p με το μεγαλύτερο κομμάτι δίπλα στο f."""
    konta = f.buffer(0.01)
    s = np.array(p.simplify(1e-3).exterior.coords)
    akmes = shapely.linestrings(np.stack([s[:-1], s[1:]], axis=1))
    mikos = shapely.length(shapely.intersection(akmes, konta))
    i = int(np.argmax(mikos.round(3)))
    if mikos[i] <= 0:
        i = int(np.argmax(shapely.length(akmes)))
    d = s[i + 1] - s[i]
    return np.asarray(d / np.linalg.norm(d))


def kena(p: Any, stirixi: Any, min_paxos: float, megisti_edrasi: float) -> list[Keno]:
    """Τα κομμάτια της κάτω όψης p που δεν πατούν στο `stirixi`, σε όλη τους την έκταση κατά μήκος του τοίχου."""
    r = []
    eleftheri = p.difference(stirixi.buffer(1e-3)).buffer(-2e-3).buffer(2e-3)
    for f in shapely.get_parts(eleftheri):
        if f.area < 1e-4:
            continue
        d = _dieythynsi(p, f)
        k = np.array([-d[1], d[0]])
        s = np.array(f.exterior.coords)
        w0, w1 = float((s @ k).min()), float((s @ k).max())
        u0, u1 = float((s @ d).min()), float((s @ d).max())
        perithorio = megisti_edrasi + 2 * VIMA_M
        u = np.arange(u0 - perithorio + VIMA_M / 2, u1 + perithorio, VIMA_M)
        grammes = shapely.linestrings(np.stack([u[:, None] * d + w0 * k, u[:, None] * d + w1 * k], axis=1))
        olo = shapely.length(shapely.intersection(grammes, p))
        pata = shapely.length(shapely.intersection(grammes, stirixi))
        yparxei = olo > 0.5 * (w1 - w0) * min_paxos
        meros = np.divide(pata, olo, out=np.zeros_like(olo), where=olo > 0)
        kena_ = yparxei & (meros < min_paxos - 1e-6)
        mesa = (u > u0) & (u < u1)
        for a, b in _seires(kena_ & mesa):
            akra, edraseis = [], []
            for arxi, vima in ((a - 1, -1), (b, 1)):
                i = arxi
                while 0 <= i < len(u) and yparxei[i] and not kena_[i]:
                    i += vima
                plithos = abs(i - arxi)
                edraseis.append(round(min(plithos * VIMA_M, megisti_edrasi), 3))
                akro = u[arxi] - vima * VIMA_M / 2 + vima * plithos * VIMA_M
                q = akro * d + (w0 + w1) / 2 * k
                akra.append((float(q[0]), float(q[1])))
            q = (u[a] + u[b - 1]) / 2 * d + (w0 + w1) / 2 * k
            r.append(
                Keno(
                    mikos=round((b - a) * VIMA_M, 3),
                    edraseis=(edraseis[0], edraseis[1]),
                    akra=(akra[0], akra[1]),
                    kentro=(float(q[0]), float(q[1])),
                    aksonas=(float(d[0]), float(d[1])),
                    platos=w1 - w0,
                )
            )
    return r


def _seires(k: NDArray[np.bool_]) -> list[tuple[int, int]]:
    x = np.flatnonzero(np.diff(np.concatenate([[False], k, [False]]).astype(np.int8)))
    return [(int(a), int(b)) for a, b in x.reshape(-1, 2)]


def _omada(e: Any, par: Parametroi, layers: list[str]) -> str:
    return next((o for o in OMADES if any(x.pianei(e, layers) for x in getattr(par, o))), "")


def _stoixeio(e: Any) -> dict[str, str]:
    return {"global_id": str(e.GlobalId), "klasi": e.is_a(), "onoma": e.Name or "", "orofos": _orofos(e)}


def _syndedemena(e: Any) -> set[int]:
    r = set()
    for rel in (*getattr(e, "ConnectedTo", ()), *getattr(e, "ConnectedFrom", ())):
        if rel.is_a("IfcRelConnectsElements"):
            r |= {rel.RelatingElement.id(), rel.RelatedElement.id()}
    return r - {e.id()}


def _thesi(q: tuple[float, float], z: float) -> list[float]:
    return [round(q[0], 3), round(q[1], 3), round(z, 3)]


def _omades(somata: list[Soma]) -> list[tuple[float, Any, list[Soma]]]:
    """Κομμάτια του ίδιου υλικού που ακουμπούν στην ίδια στάθμη μετρούν σαν ένα: στο μοντέλο κόβονται, στο έργο το
    πρέκι χύνεται μονοκόμματο, και ένα κενό δεν μικραίνει επειδή ο τοίχος από πάνω του είναι δύο κομμάτια."""
    opseis = [(z, p, s) for s in somata if not s.anoixto for z, p in kato_opseis(s.plegma)]
    opseis.sort(key=lambda x: x[0])
    r = []
    arxi = 0
    for i in range(1, len(opseis) + 1):
        if i < len(opseis) and opseis[i][0] - opseis[i - 1][0] <= STATHMI_M:
            continue
        omada = opseis[arxi:i]
        enosi = shapely.union_all([p.buffer(5e-3, join_style="mitre") for _, p, _ in omada])
        for x in shapely.get_parts(enosi.buffer(-5e-3, join_style="mitre")):
            dika = [(z, s) for z, p, s in omada if p.intersection(x).area > 0.5 * p.area]
            if dika:
                r.append((min(z for z, _ in dika), x, [s for _, s in dika]))
        arxi = i
    return r


def _sto_akro(k: Keno, i: int, z: float, st: Stirigmata, dika: frozenset[int]) -> list[Soma]:
    """Τα στοιχεία που ακουμπά το πρέκι με το άκρο i, στο μέσο του πλάτους του."""
    d = np.array(k.aksonas) * (-1 if i == 0 else 1)
    q = np.array(k.akra[i])
    miso = np.array([-d[1], d[0]]) * k.platos * 0.4
    a, b = q - 0.005 * d, q + 0.03 * d
    p = Polygon([a - miso, b - miso, b + miso, a + miso])
    r = []
    for s in st.konta(p, z + 0.01, z + 0.06):
        if s.e.id() not in dika and not s.anoixto and tomi(s.plegma, z + 0.05, p).area > 0.25 * p.area:
            r.append(s)
    return r


@dataclass
class Apotelesma:
    lathi: list[dict[str, Any]] = field(default_factory=list)
    ametrita: list[dict[str, Any]] = field(default_factory=list)
    mikra: list[dict[str, Any]] = field(default_factory=list)
    me_kanona: list[dict[str, Any]] = field(default_factory=list)
    kremasta: list[dict[str, Any]] = field(default_factory=list)
    anoigmata: list[dict[str, Any]] = field(default_factory=list)
    synolo: dict[str, int] = field(default_factory=dict)


def _toixopoiia(z: float, p: Any, omada: list[Soma], st: Stirigmata, par: Parametroi, r: Apotelesma) -> None:
    stirixi, anoixta = st.kato_apo(p, z)
    for k in kena(p, stirixi, par.min_stirixi_paxous, par.edrasi_m):
        poio = min(omada, key=lambda s: _apostasi(s, k.kentro))
        kato = st.epomeno(k.kentro, z)
        x = _stoixeio(poio.e) | {"thesi": _thesi(k.kentro, z), "mikos_m": k.mikos}
        x |= {"ypsos_kenou_m": round(kato[0], 3) if kato else None}
        if k.mikos < par.min_anoigma_m:
            r.mikra.append(x | {"logos": "μικρό κενό κάτω από τοιχοποιία"})
        elif anoixta:
            r.ametrita.append(x | {"logos": f"δεν μετρήθηκε, ανοιχτό πλέγμα από κάτω: {_onomata(anoixta)}"})
        elif kato and kato[0] < par.min_anoigma_m:
            pou = f"{kato[0] * 100:.1f} εκ. πάνω από το {kato[1].e.Name or kato[1].e.GlobalId}"
            r.lathi.append(x | {"eidos": "aioreitai", "logos": f"η τοιχοποιία αιωρείται {pou}"})
        else:
            r.lathi.append(x | {"eidos": "xoris_preki", "logos": "τοιχοποιία πάνω από κενό χωρίς στήριγμα"})


def _onomata(somata: list[Soma]) -> str:
    return ", ".join(sorted({str(s.e.Name or s.e.GlobalId) for s in somata}))


def _simeia(k: Keno) -> list[tuple[float, float]]:
    """Πέντε σημεία κατά μήκος του κενού, λίγο έξω από τη μέση του πλάτους για να μην πέφτουν σε ακμή."""
    d, c = np.array(k.aksonas), np.array(k.kentro) + 0.137 * k.platos * np.array([-k.aksonas[1], k.aksonas[0]])
    return [(float(q[0]), float(q[1])) for q in (c + x * k.mikos * d for x in (-0.45, -0.23, 0.01, 0.24, 0.45))]


def _korifi(omada: list[Soma], q: tuple[float, float]) -> float:
    return max((float(x.max()) for s in omada if len(x := _tomes(s, q))), default=np.nan)


def _kanonas(
    k: Keno, p: Any, z0: float, omada: list[Soma], toixoi: Stirigmata, par: Parametroi
) -> tuple[KanonasEdrasis, float] | None:
    """(ο κανόνας του έργου για αυτό το πρέκι, το ψηλότερο τούβλο από πάνω του).

    Αν κάτι δεν μετριέται, ή ένας από τους τοίχους δεν ταιριάζει, κανένας κανόνας: ισχύει το `edrasi_m`."""
    if not par.edrasi_kanones:
        return None
    ypsos = 0.0
    poioi: dict[int, Any] = {}
    for q in _simeia(k):
        z = _korifi(omada, q)
        pano = None if np.isnan(z) else toixoi.pano_apo(q, z)
        if pano is None:
            return None
        ypsos = max(ypsos, pano[0])
        poioi |= {s.e.id(): s.e for s in pano[1]}
    if not poioi:  # χωρίς τούβλο από πάνω: ο τοίχος είναι αυτός όπου πατά το πρέκι
        pata = p.buffer(-0.01)
        for s in toixoi.konta(p, z0 - 0.05, z0 - 0.05):
            if not s.anoixto and tomi(s.plegma, z0 - 0.05, pata).area > 1e-3:
                poioi[s.e.id()] = s.e
    if not poioi:
        return None
    for kn in par.edrasi_kanones:
        if (
            abs(k.platos - kn.paxos_m) <= par.anoxi_paxous_m
            and k.mikos <= kn.max_anoigma_m + par.anoxi_edrasis_m
            and ypsos <= kn.max_toublo_m + par.anoxi_edrasis_m
            and all(kn.toixos.pianei(e, []) for e in poioi.values())
        ):
            return kn, ypsos
    return None


def _kremetai(k: Keno, omada: list[Soma], feron: Stirigmata, dika: frozenset[int], anoxi_m: float) -> bool:
    """Κατέβασμα μπετόν: σε όλο το κενό ακουμπά από κάτω φέρον στοιχείο, με σύνδεση δηλωμένη στο IFC."""
    for q in _simeia(k):
        z = _korifi(omada, q)
        if np.isnan(z) or not any(
            s.e.id() not in dika
            and not s.anoixto
            and _syndedemena(s.e) & dika
            and any(abs(y - z) <= anoxi_m for y in _tomes(s, q))
            for s in feron.konta(shapely.points(q), z - anoxi_m, z + anoxi_m)
        ):
            return False
    return True


def _edraseis(
    z: float,
    p: Any,
    omada: list[Soma],
    st: Stirigmata,
    par: Parametroi,
    r: Apotelesma,
    feron: Stirigmata,
    toixoi: Stirigmata,
) -> int:
    dika = frozenset(s.e.id() for s in omada)
    stirixi, anoixta = st.kato_apo(p, z)
    n = 0
    megisti = max([par.edrasi_m, *(x.edrasi_m for x in par.edrasi_kanones)])
    for k in kena(p, stirixi, par.min_stirixi_paxous, megisti):
        poio = min(omada, key=lambda s: _apostasi(s, k.kentro))
        x = _stoixeio(poio.e) | {"thesi": _thesi(k.kentro, z), "mikos_m": k.mikos, "edraseis_m": list(k.edraseis)}
        if k.mikos < par.min_anoigma_m:
            r.mikra.append(x | {"logos": "μικρό κενό κάτω από πρέκι"})
            continue
        n += 1
        if _kremetai(k, omada, feron, dika, par.anoxi_epafis_m):
            r.kremasta.append(x | {"logos": "κρέμεται από το φέρον στοιχείο πάνω του, με δηλωμένη σύνδεση"})
            continue
        kn = _kanonas(k, p, z, omada, toixoi, par)
        edrasi = kn[0].edrasi_m if kn else par.edrasi_m
        if kn:
            x |= {"kanonas": kn[0].kodikos, "toublo_m": round(kn[1], 3)}
        logoi = []
        for i in (0, 1):
            if k.edraseis[i] >= edrasi - par.anoxi_edrasis_m:
                continue
            akra = _sto_akro(k, i, z, feron, dika)
            if any(_syndedemena(s.e) & dika for s in akra):
                continue
            ti = f"έδραση {k.edraseis[i] * 100:.0f} εκ. αντί για {edrasi * 100:.0f}"
            if akra:
                ti += f", ακουμπά στο {akra[0].e.Name or akra[0].e.GlobalId} χωρίς δηλωμένη σύνδεση"
            logoi.append(ti)
        if not logoi:
            if kn and min(k.edraseis) < par.edrasi_m - par.anoxi_edrasis_m:
                r.me_kanona.append(x | {"logos": f"έδραση ως {edrasi * 100:.0f} εκ. με τον κανόνα {kn[0].kodikos}"})
            continue
        if anoixta:
            r.ametrita.append(x | {"logos": f"δεν μετρήθηκε, ανοιχτό πλέγμα από κάτω: {_onomata(anoixta)}"})
        else:
            r.lathi.append(x | {"eidos": "edrasi", "logos": " · ".join(logoi)})
    return n


def _apostasi(s: Soma, q: tuple[float, float]) -> float:
    return float(box(*s.kato[:2], *s.ano[:2]).distance(shapely.points(q)))


def _koufoma(e: Any, meri: list[tuple[Fl, Any]], st: Stirigmata, par: Parametroi) -> tuple[str, list[Any]] | None:
    """(τι είναι ακριβώς πάνω από το κούφωμα, η θέση), ή None όταν δεν είναι μέσα σε τοιχοποιία."""
    v = np.vstack([a[b].reshape(-1, 3) for a, b in meri])
    z0, z1 = float(v[:, 2].min()), float(v[:, 2].max())
    ort = shapely.minimum_rotated_rectangle(shapely.linestrings(v[:, :2]).convex_hull)
    if not isinstance(ort, Polygon):
        return "", [0.0, 0.0, z1]
    g = np.array(ort.exterior.coords)
    i = int(np.linalg.norm(g[1] - g[0]) < np.linalg.norm(g[2] - g[1]))
    d, mikos = g[i + 1] - g[i], float(np.linalg.norm(g[i + 1] - g[i]))
    d = d / mikos
    c = np.array(ort.centroid.coords[0])
    platos = ort.area / mikos

    def zoni(epipleon: float) -> Any:
        a, b = c - (mikos / 2 + epipleon) * d, c + (mikos / 2 + epipleon) * d
        return LineString([a, b]).buffer(platos / 2 + par.konta_m, cap_style="flat")

    def pianei(omades: tuple[str, ...], z: float, p: Any) -> float:
        koutia = [tomi(s.plegma, z, p) for s in st.konta(p, z, z) if s.omada in omades and not s.anoixto]
        simeia = [shapely.get_coordinates(x) @ d for x in shapely.get_parts(koutia) if not x.is_empty]
        u0 = float(c @ d) - mikos / 2
        ap = shapely.union_all([box(float(u.min()), 0, float(u.max()), 1) for u in simeia])
        return float(ap.intersection(box(u0, 0, u0 + mikos, 1)).area) / mikos

    # τοιχοποιία δεξιά ή αριστερά, έξω από το πλάτος του
    plaina = zoni(par.konta_m).difference(zoni(0.0))
    if not any(
        tomi(s.plegma, (z0 + z1) / 2, plaina.envelope).intersection(plaina).area > 1e-3
        for s in st.konta(plaina, (z0 + z1) / 2, (z0 + z1) / 2)
        if s.omada == "toixopoiia" and not s.anoixto
    ):
        return None
    thesi = _thesi((float(c[0]), float(c[1])), z1)
    for z in np.arange(z1 + 0.005, z1 + par.anazitisi_m, 0.05):
        for o in ("preki", "stirizei", "toixopoiia"):
            if pianei((o,), float(z), zoni(0.0)) >= 0.5:
                return o, thesi
    return "", thesi


def _idia_thesi(y: dict[str, Any], thesi: list[float], par: Parametroi) -> bool:
    """Το κενό του τοίχου είναι πάνω από το κούφωμα που βρίσκεται στο `thesi`."""
    a, b = np.array(y["thesi"]), np.array(thesi)
    orizontia = float(np.linalg.norm(a[:2] - b[:2]))
    return bool(orizontia <= y["mikos_m"] / 2 + par.konta_m and -par.konta_m <= a[2] - b[2] <= par.anazitisi_m)


def elegxe(f: Any, par: Parametroi, nimata: int | None = None) -> Apotelesma:
    r = Apotelesma()
    xreiazontai_layers = any(x.layer for o in OMADES for x in getattr(par, o))
    poia: dict[int, tuple[Any, str]] = {}
    for e in f.by_type("IfcElement"):
        if e.is_a("IfcFeatureElement") or getattr(e, "Representation", None) is None:
            continue
        la = [str(x.Name or "") for x in uel.get_layers(f, e)] if xreiazontai_layers else []
        if o := _omada(e, par, la):
            poia[e.id()] = (e, o)
    koufomata = sorted((e for k in KLASEIS for e in f.by_type(k) if einai_koufoma(e)), key=lambda e: str(e.GlobalId))
    meri = {
        e.id(): [x for x in (e, *uel.get_decomposition(e)) if getattr(x, "Representation", None)] for e in koufomata
    }
    lista = [e for e, _ in poia.values()] + [x for m in meri.values() for x in m if x.id() not in poia]
    pl = etoima_trigona(f, lista)  # τα κουφώματα έχουν εκατοντάδες χιλιάδες έτοιμα τρίγωνα
    pl |= plegmata(f, [e for e in lista if e.id() not in pl], nimata=nimata)
    somata: list[Soma] = []
    for i, (e, o) in sorted(poia.items(), key=lambda x: str(x[1][0].GlobalId)):
        if i not in pl:
            r.ametrita.append(_stoixeio(e) | {"logos": "δεν έχει σώμα που να διαβάζεται"})
            continue
        s = Soma(e, o, *pl[i], anoixto=anoixto_mikos(pl[i], STROGG_M)[0] > 0)
        somata.append(s)
        if s.anoixto and o != "stirizei":
            r.ametrita.append(_stoixeio(e) | {"logos": "δεν μετρήθηκε, ανοιχτό πλέγμα"})
    st = Stirigmata(somata, par.anoxi_epafis_m)
    toixoi = [s for s in somata if s.omada == "toixopoiia"]
    prekia = [s for s in somata if s.omada == "preki"]
    for z, p, omada in _omades(toixoi):
        _toixopoiia(z, p, omada, st, par, r)
    feron = Stirigmata([s for s in somata if s.omada != "toixopoiia"], par.anoxi_epafis_m)
    touvla = Stirigmata(toixoi, par.anoxi_epafis_m)
    n = sum(_edraseis(z, p, omada, st, par, r, feron, touvla) for z, p, omada in _omades(prekia))
    for e in koufomata:
        m = [pl[x.id()] for x in meri[e.id()] if x.id() in pl]
        if not m:
            r.ametrita.append(_stoixeio(e) | {"logos": "κούφωμα χωρίς σώμα που να διαβάζεται"})
            continue
        ap = _koufoma(e, m, st, par)
        if ap is None:
            continue
        x = _stoixeio(e) | {"thesi": ap[1], "pano": ap[0]}
        r.anoigmata.append(x)
        if not ap[0]:
            ti = f"δεν βρέθηκε πρέκι, δοκάρι, πλάκα ή τοίχος ως {par.anazitisi_m * 100:.0f} εκ. πάνω από το κούφωμα"
            r.ametrita.append(x | {"logos": ti})
        elif ap[0] == "toixopoiia":
            konta = [y for y in r.lathi if y["eidos"] == "xoris_preki" and _idia_thesi(y, ap[1], par)]
            for y in konta:
                y["koufoma"] = {"global_id": x["global_id"], "onoma": x["onoma"]}
            if not konta:
                r.ametrita.append(x | {"logos": "τοιχοποιία πάνω από το κούφωμα, δεν βρέθηκε τι την κρατά"})
    r.synolo = {
        "toixoi": len(toixoi),
        "prekia": len(prekia),
        "stirigmata": len(somata) - len(toixoi) - len(prekia),
        "anoigmata_me_preki": n,
        "koufomata_se_toixopoiia": len(r.anoigmata),
    }
    return r


def apotypoma(p: Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def prekia(ifc: Path, ergo: Path | None = None, nimata: int | None = None) -> dict[str, Any]:
    par = diavase_parametrous(ergo)
    sha = apotypoma(ifc)
    r = elegxe(ifcopenshell.open(str(ifc)), par, nimata)
    if not r.synolo["toixoi"]:
        ti = "καμία τοιχοποιία δεν βρέθηκε· δώσε τα υλικά της στο αρχείο του έργου"
        r.ametrita.append({"logos": ti})
    if apotypoma(ifc) != sha:
        raise ValueError(f"{ifc.name}: άλλαξε όσο γινόταν ο έλεγχος")
    return {
        "ekdosi": 1,
        "ergaleio": "prekia",
        "ifc": ifc.name,
        "ifc_sha256": sha,
        "ergo_sha256": apotypoma(ergo) if ergo else None,
        "lathi": len(r.lathi) or (None if r.ametrita else 0),
        "den_elegxthikan": len(r.ametrita),
        "synolo": r.synolo,
        "parametroi": par.piges,
        "vrethikan": r.lathi,
        "ametrita": r.ametrita,
        "mikra_kena": r.mikra,
        "me_kanona": r.me_kanona,
        "kremasta": r.kremasta,
        "koufomata": r.anoigmata,
    }


def keimeno(d: dict[str, Any], deigma: int = 60) -> str:
    n = "ΔΕΝ ΕΛΕΓΧΘΗΚΕ" if d["lathi"] is None else d["lathi"]
    y = d["synolo"]
    r = [
        f"# Πρέκια · {d['ifc']}",
        "",
        f"sha256 `{d['ifc_sha256']}`",
        "",
        f"Λάθη: **{n}** · δεν ελέγχθηκαν: {d['den_elegxthikan']} · μικρά κενά, που δεν μετρούν: {len(d['mikra_kena'])}",
        "",
        f"Ελέγχθηκαν {y['toixoi']} τοίχοι από τούβλο, {y['anoigmata_me_preki']} ανοίγματα κάτω από πρέκι ή σενάζ, "
        f"{y['koufomata_se_toixopoiia']} κουφώματα μέσα σε τοιχοποιία.",
    ]
    for titlos, k in (
        ("Λάθη", "vrethikan"),
        ("Δεν ελέγχθηκαν", "ametrita"),
        ("Μικρότερη έδραση, δεκτή με κανόνα του έργου", "me_kanona"),
        ("Κρέμονται από δοκάρι ή πλάκα", "kremasta"),
        ("Μικρά κενά", "mikra_kena"),
    ):
        if not d[k]:
            continue
        r += ["", f"## {titlos}", ""]
        for x in d[k][:deigma]:
            pou = f" · θέση {x['thesi']}" if "thesi" in x else ""
            mikos = f" · κενό {x['mikos_m'] * 100:.0f} εκ." if "mikos_m" in x else ""
            koufoma = f" · κούφωμα {x['koufoma']['onoma']}" if "koufoma" in x else ""
            poio = f"{x['onoma']} `{x['global_id']}` ({x['orofos']}) · " if "global_id" in x else ""
            r.append(f"- {poio}{x['logos']}{mikos}{koufoma}{pou}")
        if len(d[k]) > deigma:
            r.append(f"- … και άλλα {len(d[k]) - deigma}, όλα στο JSON")
    return "\n".join(r) + "\n"
