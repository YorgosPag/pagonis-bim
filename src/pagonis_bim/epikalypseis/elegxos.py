"""Έλεγχος επικαλύψεων (clash detection) σε όλο το IFC, όπως Solibri / Navisworks / ifcclash· μόνο ανάγνωση.

Τρεις κατηγορίες ανά ζεύγος στοιχείων (ΜΕΛ-ΟΛΑ, pagonis-elegxoi#454):

* **α — διπλά**: ίδιο ή σχεδόν ίδιο στοιχείο δύο φορές (ίδιο κουτί, όγκος και εμβαδόν επιφάνειας μέσα σε ανοχή).
* **β — συνεπίπεδες όψεις** (z-fighting): όψεις με την ίδια φορά στο ίδιο επίπεδο, που επικαλύπτονται πάνω από ένα
  ελάχιστο εμβαδόν. Στην οθόνη φαίνονται ως ρίγες που τρεμοπαίζουν.
* **γ — σκληρές συγκρούσεις**: κοινός όγκος πάνω από ανοχή. Υπολογίζεται με κατακόρυφες ακτίνες σε κάναβο μέσα στο
  κοινό κουτί (διαστήματα μέσα στο κάθε στερεό, τομή, άθροισμα × εμβαδόν κελιού).

Εξαιρούνται τα ζεύγη που δηλώνει το ίδιο το IFC (IfcRelAggregates / IfcRelNests γονέας–μέρος, IfcRelConnects*,
IfcRelInterferesElements, κούφωμα–φέρον μέσω IfcRelVoidsElement + IfcRelFillsElement). Εξαιρούνται επίσης οι νόμιμες
συνδέσεις κατά ζεύγος τύπων (π.χ. δοκός–πλάκα) όταν το βάθος της τομής μένει μέσα στην ανοχή. Κάθε ανοχή είναι
παράμετρος με προεπιλογή (ΠΑΡ-01), χωρίς πηγή, και γράφεται στην αναφορά.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np
from numpy.typing import NDArray
from shapely.geometry import Polygon
from shapely.ops import unary_union

from ..entoles_koina import bcf
from ..meleti.elegxoi import grapse_bcf
from ..plegma import plegmata

ARXEIO = "epikalypseis.json"
ARXEIO_MD = "ANAFORA.md"
ARXEIO_BCF = "epikalypseis.bcf"
EKDOSI = 2
SXESI_CLASH = "IfcRelInterferesElements/Clash"
XORIS_PIGI = "χωρίς πηγή (ΠΑΡ-01: προεπιλογή του εργαλείου, αλλάζει με --parametroi)"

KATIGORIES = {"a": "α — διπλά στοιχεία", "b": "β — συνεπίπεδες όψεις (z-fighting)", "g": "γ — σκληρές συγκρούσεις"}

Fl = NDArray[np.float64]


@dataclass(frozen=True)
class Parametroi:
    """Ανοχές του ελέγχου (μέτρα, m², m³)· όλες «χωρίς πηγή», αλλάζουν από αρχείο JSON (``--parametroi``)."""

    anoxi_diplou_m: float = 0.01  # μέγιστη διαφορά γωνιών του κουτιού για «διπλό»
    anoxi_ogkou_diplou: float = 0.02  # σχετική διαφορά όγκου / εμβαδού επιφάνειας για «διπλό»
    anoxi_epipedou_m: float = 0.005  # απόσταση δύο επιπέδων που θεωρούνται ίδιο (z-fighting)
    anoxi_gonias_deg: float = 0.5  # γωνία δύο κανονικών που θεωρούνται ίδια
    emvado_min_m2: float = 0.01  # ελάχιστο κοινό εμβαδόν συνεπίπεδων όψεων για εύρημα
    ogkos_min_m3: float = 0.001  # ελάχιστος κοινός όγκος για σκληρή σύγκρουση (1 λίτρο)
    vathos_syndesis_m: float = 0.30  # μέγιστο βάθος τομής νόμιμης σύνδεσης (μικρότερη διάσταση του κοινού κουτιού)
    vima_m: float = 0.05  # βήμα κανάβου των κατακόρυφων ακτίνων
    max_simeia: int = 4096  # όριο σημείων κανάβου ανά ζεύγος (το βήμα μεγαλώνει αν χρειαστεί)
    nomimes_syndeseis: tuple[tuple[str, str], ...] = (
        ("IfcWall", "IfcSlab"),
        ("IfcBeam", "IfcColumn"),
        ("IfcBeam", "IfcSlab"),
        ("IfcColumn", "IfcSlab"),
    )
    exairoumenes_klaseis: tuple[str, ...] = ("IfcOpeningElement", "IfcVirtualElement", "IfcSpatialElement")
    # κουφώματα (ΚΟΥΦ-3D-01, pagonis-elegxoi#467): τα ονόματα ταιριάζουν σε Name / ObjectType, κεφαλαία, με τη σειρά
    kouf_klaseis: tuple[str, ...] = ("IfcWindow", "IfcDoor")
    kouf_onomata_rolou: tuple[str, ...] = (
        "ΚΟΥΤΙ_ΡΟΛΟΥ",
        "ΦΥΛΛΑΡΑΚΙ",
        "ΟΔΗΓ",
        "ΑΞΟΝΑΣ",
        "ΚΟΥΡΤΙΝ",
        "ΡΟΛΟ",
    )
    kouf_onomata_kourtinas: tuple[str, ...] = ("ΦΥΛΛΑΡΑΚΙ", "ΚΟΥΡΤΙΝ")  # ό,τι κατεβαίνει μπροστά στο τζάμι
    kouf_onomata_yalou: tuple[str, ...] = ("ΥΑΛΟΠΙΝΑΚ", "ΤΖΑΜΙ", "GLAZING", "GLASS")
    kouf_diafaneia_min: float = 0.3  # ελάχιστη Transparency (0 αδιαφανές – 1 αόρατο) για υαλοπίνακα
    kouf_anoxi_orofou_m: float = 0.10  # στοιχείο ως τόσο κάτω από στάθμη ορόφου ανήκει ακόμα σε αυτόν
    kouf_nomimes_emfolefseis: tuple[tuple[str, str], ...] = (
        ("ΡΟΛΟ", "ΚΟΥΤΙ_ΡΟΛΟΥ"),  # τυλιγμένο ρολό μέσα στο κουτί
        ("ΑΞΟΝΑΣ", "ΚΟΥΤΙ_ΡΟΛΟΥ"),
        ("ΑΞΟΝΑΣ", "ΡΟΛΟ"),
        ("ΦΥΛΛΑΡΑΚΙ", "ΟΔΗΓ"),  # τα άκρα των φύλλων κινούνται μέσα στον οδηγό
    )

    @classmethod
    def apo_arxeio(cls, p: Path | None) -> Parametroi:
        """Προεπιλογές + όσα κλειδιά δίνει το JSON· άγνωστο κλειδί = σφάλμα."""
        if p is None:
            return cls()
        d = json.loads(p.read_text(encoding="utf-8"))
        gnosta = {f.name for f in dataclasses.fields(cls)}
        agnosta = sorted(set(d) - gnosta)
        if agnosta:
            raise ValueError(f"άγνωστη παράμετρος: {', '.join(agnosta)}")
        return cls(**{k: _se_tuple(x) for k, x in d.items()})

    def os_json(self) -> dict[str, Any]:
        return {
            f.name: {"timi": _json_timi(getattr(self, f.name)), "pigi": XORIS_PIGI} for f in dataclasses.fields(self)
        }


def _se_tuple(x: Any) -> Any:
    return tuple(_se_tuple(y) for y in x) if isinstance(x, list) else x


def _json_timi(x: Any) -> Any:
    if isinstance(x, tuple):
        return [_json_timi(y) for y in x]
    return x


@dataclass
class Stoixeio:
    """Ένα στοιχείο με το πλέγμα του σε συντεταγμένες κόσμου."""

    e: Any
    v: Fl
    t: NDArray[np.int64]
    kouti: Fl  # [xmin, ymin, zmin, xmax, ymax, zmax]
    ogkos: float
    epifaneia: float
    orofos: str
    _epipeda: list[tuple[Fl, float, NDArray[np.int64]]] | None = field(default=None, repr=False)

    def epipeda(self) -> list[tuple[Fl, float, NDArray[np.int64]]]:
        """Τα τρίγωνα ομαδοποιημένα ανά επίπεδο: (κανονική, απόσταση, δείκτες τριγώνων)."""
        if self._epipeda is None:
            self._epipeda = _epipeda(self.v, self.t)
        return self._epipeda


@dataclass
class Apotelesma:
    dedomena: dict[str, Any]
    json_bytes: bytes
    md_bytes: bytes
    themata: list[bcf.NeoThema]


# ---------------------------------------------------------------- γεωμετρία


def _trigona(v: Fl, t: NDArray[np.int64]) -> Fl:
    return v[t] if len(t) else np.zeros((0, 3, 3))


def _ogkos_epifaneia(v: Fl, t: NDArray[np.int64]) -> tuple[float, float]:
    tr = _trigona(v, t)
    if not len(tr):
        return 0.0, 0.0
    c = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
    ogkos = abs(float(np.einsum("ij,ij->i", tr[:, 0], np.cross(tr[:, 1], tr[:, 2])).sum()) / 6.0)
    return ogkos, float(np.linalg.norm(c, axis=1).sum() / 2.0)


def _epipeda(v: Fl, t: NDArray[np.int64]) -> list[tuple[Fl, float, NDArray[np.int64]]]:
    tr = _trigona(v, t)
    if not len(tr):
        return []
    c = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
    m = np.linalg.norm(c, axis=1)
    ok = m > 1e-12
    n = np.zeros_like(c)
    n[ok] = c[ok] / m[ok, None]
    d = np.einsum("ij,ij->i", n, tr[:, 0])
    kleidia = np.concatenate([np.round(n, 3), np.round(d, 3)[:, None]], axis=1)
    omades: dict[tuple[float, ...], list[int]] = {}
    for i in np.flatnonzero(ok):
        omades.setdefault(tuple(kleidia[i].tolist()), []).append(int(i))
    ap = []
    for deiktes in omades.values():
        di = np.asarray(deiktes, dtype=np.int64)
        nn = n[di].mean(axis=0)
        nn /= np.linalg.norm(nn)
        ap.append((nn, float(np.mean(d[di])), di))
    return ap


def _vasi(n: Fl) -> tuple[Fl, Fl]:
    a = np.eye(3)[int(np.argmin(np.abs(n)))]
    u = np.cross(n, a)
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def _polygona(tr: Fl, u: Fl, w: Fl) -> Any:
    pol = []
    for t in tr:
        p = Polygon([(float(x @ u), float(x @ w)) for x in t])
        if p.is_valid and p.area > 1e-12:
            pol.append(p)
    return unary_union(pol) if pol else None


def synepipedes(a: Stoixeio, b: Stoixeio, par: Parametroi) -> tuple[float, list[float]] | None:
    """Κοινό εμβαδόν όψεων με ίδια φορά στο ίδιο επίπεδο (m²) και ένα σημείο του, ή None κάτω από το όριο."""
    ea, eb = a.epipeda(), b.epipeda()
    if not ea or not eb:
        return None
    na = np.array([x[0] for x in ea])
    nb = np.array([x[0] for x in eb])
    da = np.array([x[1] for x in ea])
    db = np.array([x[1] for x in eb])
    cos = math.cos(math.radians(par.anoxi_gonias_deg))
    tairi = (na @ nb.T >= cos) & (np.abs(da[:, None] - db[None, :]) <= par.anoxi_epipedou_m)
    emvado = 0.0
    kalytero: tuple[float, list[float]] | None = None
    tra, trb = _trigona(a.v, a.t), _trigona(b.v, b.t)
    for i, j in zip(*np.nonzero(tairi), strict=True):
        n, d, ia = ea[int(i)]
        u, w = _vasi(n)
        pa = _polygona(tra[ia], u, w)
        pb = _polygona(trb[eb[int(j)][2]], u, w)
        if pa is None or pb is None:
            continue
        k = pa.intersection(pb)
        if k.area <= 1e-9:
            continue
        emvado += k.area
        if kalytero is None or k.area > kalytero[0]:
            c = k.representative_point()
            p = c.x * u + c.y * w + d * n
            kalytero = (k.area, [round(float(x), 3) for x in p])
    if kalytero is None or emvado < par.emvado_min_m2:
        return None
    return emvado, kalytero[1]


def _xtypimata(tr: Fl, px: Fl, py: Fl) -> Fl:
    """z των τομών κατακόρυφων ακτίνων (px, py) με τα τρίγωνα: K × M, ``inf`` όπου δεν τέμνει."""
    x0, y0 = tr[:, 0, 0], tr[:, 0, 1]
    e1 = tr[:, 1] - tr[:, 0]
    e2 = tr[:, 2] - tr[:, 0]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    dx = px[:, None] - x0[None, :]
    dy = py[:, None] - y0[None, :]
    with np.errstate(divide="ignore", invalid="ignore"):
        s = (dx * e2[None, :, 1] - dy * e2[None, :, 0]) / det[None, :]
        r = (dy * e1[None, :, 0] - dx * e1[None, :, 1]) / det[None, :]
    mesa = (s >= 0) & (r >= 0) & (s + r <= 1)
    z = tr[None, :, 0, 2] + s * e1[None, :, 2] + r * e2[None, :, 2]
    return np.where(mesa, z, np.inf)


def _diastimata(tr: Fl, px: Fl, py: Fl) -> tuple[Fl, NDArray[np.bool_]]:
    """Ταξινομημένες τομές ανά ακτίνα (K × W, ``inf`` στο τέλος) και ποιες ακτίνες είναι έγκυρες (ζυγό πλήθος)."""
    c = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
    tr = tr[np.abs(c[:, 2]) > 1e-12]
    if not len(tr):
        return np.full((len(px), 0), np.inf), np.ones(len(px), dtype=bool)
    z = np.sort(_xtypimata(tr, px, py), axis=1)
    plithos = np.isfinite(z).sum(axis=1)
    w = int(plithos.max()) if len(plithos) else 0
    return z[:, :w], plithos % 2 == 0


def _filtro(tr: Fl, kouti: Fl) -> Fl:
    lo, hi = tr.min(axis=1), tr.max(axis=1)
    ok = (hi[:, 0] >= kouti[0]) & (lo[:, 0] <= kouti[3]) & (hi[:, 1] >= kouti[1]) & (lo[:, 1] <= kouti[4])
    filtrarismena: Fl = tr[ok]
    return filtrarismena


def koinos_ogkos(a: Stoixeio, b: Stoixeio, par: Parametroi) -> tuple[float, list[float], float]:
    """Κοινός όγκος (m³), κέντρο του και βάθος της τομής (μικρότερη διάσταση του κουτιού της) με κατακόρυφες ακτίνες."""
    k = np.concatenate([np.maximum(a.kouti[:3], b.kouti[:3]), np.minimum(a.kouti[3:], b.kouti[3:])])
    pl, ba = k[3] - k[0], k[4] - k[1]
    if pl <= 0 or ba <= 0 or k[5] <= k[2]:
        return 0.0, [], 0.0
    h = max(par.vima_m, math.sqrt(pl * ba / max(1, par.max_simeia)))
    nx, ny = max(1, math.ceil(pl / h)), max(1, math.ceil(ba / h))
    hx, hy = pl / nx, ba / ny
    # μικρή μετατόπιση: να μη πέφτουν οι ακτίνες πάνω σε ακμές τριγώνων με «στρογγυλές» συντεταγμένες
    xs = k[0] + (np.arange(nx) + 0.5) * hx + 1.234567e-6
    ys = k[1] + (np.arange(ny) + 0.5) * hy + 2.345678e-6
    px, py = (g.ravel() for g in np.meshgrid(xs, ys))
    tra, trb = _filtro(_trigona(a.v, a.t), k), _filtro(_trigona(b.v, b.t), k)
    if not len(tra) or not len(trb):
        return 0.0, [], 0.0
    ogkos = 0.0
    sx = sy = sz = 0.0
    mesa_x: list[float] = []
    mesa_y: list[float] = []
    zmin, zmax = math.inf, -math.inf
    for i0 in range(0, len(px), 256):
        qx, qy = px[i0 : i0 + 256], py[i0 : i0 + 256]
        za, oka = _diastimata(tra, qx, qy)
        zb, okb = _diastimata(trb, qx, qy)
        if not za.shape[1] or not zb.shape[1]:
            continue
        sim = np.sort(np.concatenate([za, zb], axis=1), axis=1)
        with np.errstate(invalid="ignore"):  # inf − inf στις ακτίνες χωρίς τομή· τις κόβει το «fin»
            mesi = (sim[:, :-1] + sim[:, 1:]) / 2.0
            mikos = sim[:, 1:] - sim[:, :-1]
        fin = np.isfinite(mikos)
        ma = (za[:, None, :] < mesi[:, :, None]).sum(axis=2) % 2 == 1
        mb = (zb[:, None, :] < mesi[:, :, None]).sum(axis=2) % 2 == 1
        koino = ma & mb & fin & (oka & okb)[:, None]
        ll = np.where(koino, mikos, 0.0)
        ana = ll.sum(axis=1)
        ogkos += float(ana.sum()) * hx * hy
        if ana.any():
            sx += float((ana * qx).sum())
            sy += float((ana * qy).sum())
            sz += float((ll * np.where(koino, mesi, 0.0)).sum())
            mesa_x += qx[ana > 0].tolist()
            mesa_y += qy[ana > 0].tolist()
            kato = np.where(koino, sim[:, :-1], np.inf).min()
            pano = np.where(koino, sim[:, 1:], -np.inf).max()
            zmin, zmax = min(zmin, float(kato)), max(zmax, float(pano))
    if ogkos <= 0:
        return 0.0, [], 0.0
    s = ogkos / (hx * hy)
    kentro = [round(sx / s, 3), round(sy / s, 3), round(sz / s, 3)]
    vathos = min(max(mesa_x) - min(mesa_x) + hx, max(mesa_y) - min(mesa_y) + hy, zmax - zmin)
    return float(ogkos), kentro, float(vathos)


# ---------------------------------------------------------------- IFC


def _orofos(e: Any) -> str:
    x = e
    for _ in range(10):
        c = uel.get_container(x)
        if c is not None:
            return str(c.Name or c.GlobalId)
        x = uel.get_aggregate(x)
        if x is None:
            break
    return "—"


def dilomenes_sxeseis(f: Any) -> dict[frozenset[int], str]:
    """Ζεύγη που δηλώνει το ίδιο το IFC, με τη σχέση που το λέει (σύνθεση, σύνδεση, ηθελημένη επικάλυψη, άνοιγμα).

    `IfcRelInterferesElements` με είδος «Clash» δεν δηλώνει πρόθεση αλλά εύρημα ελέγχου: βγαίνει χωριστά."""
    z: dict[frozenset[int], str] = {}

    def pros(a: Any, b: Any, sxesi: str) -> None:
        if a is not None and b is not None and a.id() != b.id():
            z.setdefault(frozenset((a.id(), b.id())), sxesi)

    for klasi in ("IfcRelAggregates", "IfcRelNests"):
        for r in f.by_type(klasi):
            for o in r.RelatedObjects:
                pros(r.RelatingObject, o, klasi)
    gemisma = {r.RelatingOpeningElement.id(): r.RelatedBuildingElement for r in f.by_type("IfcRelFillsElement")}
    for r in f.by_type("IfcRelVoidsElement"):
        pros(r.RelatingBuildingElement, gemisma.get(r.RelatedOpeningElement.id()), "IfcRelVoidsElement")
    clash = []
    for klasi in ("IfcRelInterferesElements", "IfcRelConnectsElements"):
        for r in f.by_type(klasi):
            if str(getattr(r, "InterferenceType", None) or "").casefold() == "clash":
                clash.append(r)
            else:
                pros(r.RelatingElement, r.RelatedElement, klasi)
    for r in f.by_type("IfcRelConnectsPorts"):
        akra = []
        for port in (r.RelatingPort, r.RelatedPort):
            akra += [n.RelatingObject for n in getattr(port, "Nests", None) or ()]
            akra += [n.RelatedElement for n in getattr(port, "ContainedIn", None) or ()]
        if len(akra) == 2:
            pros(akra[0], akra[1], "IfcRelConnectsPorts")
    for r in clash:
        pros(r.RelatingElement, r.RelatedElement, SXESI_CLASH)
    return z


def dilomena_zevgi(f: Any) -> set[frozenset[int]]:
    """Ζεύγη που δηλώνει το ίδιο το IFC (σύνθεση, σύνδεση, ηθελημένη επικάλυψη, κούφωμα σε φέρον)."""
    return set(dilomenes_sxeseis(f))


def _nomimi(a: Any, b: Any, par: Parametroi) -> bool:
    return any((a.is_a(x) and b.is_a(y)) or (a.is_a(y) and b.is_a(x)) for x, y in par.nomimes_syndeseis)


def _diplo(a: Stoixeio, b: Stoixeio, par: Parametroi) -> bool:
    if float(np.abs(a.kouti - b.kouti).max()) > par.anoxi_diplou_m:
        return False
    for x, y in ((a.ogkos, b.ogkos), (a.epifaneia, b.epifaneia)):
        if abs(x - y) > par.anoxi_ogkou_diplou * max(x, y, 1e-9):
            return False
    return True


def stoixeia_ifc(f: Any, par: Parametroi, nimata: int | None = None) -> list[Stoixeio]:
    lista = [
        e
        for e in f.by_type("IfcElement")
        if e.Representation is not None and not any(e.is_a(k) for k in par.exairoumenes_klaseis)
    ]
    pl = plegmata(f, lista, nimata=nimata)
    ap = []
    for e in sorted(lista, key=lambda x: str(x.GlobalId)):
        if e.id() not in pl:
            continue
        v, t = pl[e.id()]
        ogkos, epif = _ogkos_epifaneia(v, t)
        ap.append(Stoixeio(e, v, t, np.concatenate([v.min(axis=0), v.max(axis=0)]), ogkos, epif, _orofos(e)))
    return ap


def ypopsifia(st: list[Stoixeio], anoxi: float) -> list[tuple[int, int]]:
    """Ζεύγη με κουτιά που αγγίζουν ή τέμνονται (± ανοχή)· σάρωση κατά x."""
    if not st:
        return []
    k = np.array([s.kouti for s in st])
    seira = np.argsort(k[:, 0], kind="stable")
    ks = k[seira]
    ap = []
    for ii in range(len(seira)):
        a = ks[ii]
        telos = int(np.searchsorted(ks[:, 0], a[3] + anoxi, side="right"))
        if telos <= ii + 1:
            continue
        b = ks[ii + 1 : telos]
        ok = (
            (b[:, 1] <= a[4] + anoxi)
            & (b[:, 4] >= a[1] - anoxi)
            & (b[:, 2] <= a[5] + anoxi)
            & (b[:, 5] >= a[2] - anoxi)
            & (b[:, 3] >= a[0] - anoxi)
        )
        for jj in np.flatnonzero(ok):
            i, j = int(seira[ii]), int(seira[ii + 1 + jj])
            ap.append((min(i, j), max(i, j)))
    return sorted(ap)


def _perigrafi_stoixeiou(s: Stoixeio) -> dict[str, Any]:
    return {"global_id": str(s.e.GlobalId), "klasi": s.e.is_a(), "onoma": s.e.Name or "", "orofos": s.orofos}


def _evrima(kat: str, a: Stoixeio, b: Stoixeio, thesi: list[float], **metra: float) -> dict[str, Any]:
    if str(a.e.GlobalId) > str(b.e.GlobalId):
        a, b = b, a
    kleidi = f"pagonis-bim/epikalypseis/{kat}/{a.e.GlobalId}/{b.e.GlobalId}"
    return {
        "katigoria": kat,
        "a": _perigrafi_stoixeiou(a),
        "b": _perigrafi_stoixeiou(b),
        "zevgos": " – ".join(sorted((a.e.is_a(), b.e.is_a()))),
        "orofos": a.orofos if a.orofos == b.orofos else f"{a.orofos} / {b.orofos}",
        "thesi": thesi,
        **{k: round(x, 4) for k, x in metra.items()},
        "bcf_guid": str(uuid.uuid5(uuid.NAMESPACE_URL, kleidi)),
    }


def elegxos_stoixeion(f: Any, st: list[Stoixeio], par: Parametroi) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Όλα τα ευρήματα (α / β / γ) και μετρητές των εξαιρέσεων."""
    dilomena = dilomena_zevgi(f)
    ev: list[dict[str, Any]] = []
    metr = Counter({"zevgi_elegxthikan": 0, "dilomenes_sxeseis": 0, "nomimes_syndeseis": 0})
    for i, j in ypopsifia(st, par.anoxi_epipedou_m):
        a, b = st[i], st[j]
        metr["zevgi_elegxthikan"] += 1
        if frozenset((a.e.id(), b.e.id())) in dilomena:
            metr["dilomenes_sxeseis"] += 1
            continue
        if _diplo(a, b, par):
            k = (a.kouti[:3] + a.kouti[3:]) / 2
            ev.append(_evrima("a", a, b, [round(float(x), 3) for x in k], ogkos_m3=a.ogkos))
            continue
        koino = np.minimum(a.kouti[3:], b.kouti[3:]) - np.maximum(a.kouti[:3], b.kouti[:3])
        kentro: list[float] = []
        ogkos, vathos = 0.0, 0.0
        if float(np.prod(np.clip(koino, 0, None))) >= par.ogkos_min_m3:
            ogkos, kentro, vathos = koinos_ogkos(a, b, par)
        if _nomimi(a.e, b.e, par) and (ogkos < par.ogkos_min_m3 or vathos <= par.vathos_syndesis_m):
            # νόμιμη σύνδεση (π.χ. δοκός μέσα στην πλάκα): ούτε οι συνεπίπεδες όψεις της δεν είναι εύρημα
            metr["nomimes_syndeseis"] += 1
            continue
        s = synepipedes(a, b, par)
        if s is not None:
            ev.append(_evrima("b", a, b, s[1], emvado_m2=s[0]))
        if ogkos >= par.ogkos_min_m3:
            ev.append(_evrima("g", a, b, kentro, ogkos_m3=ogkos, vathos_m=vathos))
    seira = {"a": 0, "b": 1, "g": 2}
    ev.sort(key=lambda e: (seira[e["katigoria"]], -e.get("ogkos_m3", e.get("emvado_m2", 0.0)), e["bcf_guid"]))
    for n, e in enumerate(ev, 1):
        e["id"] = f"EP-{n:05d}"
    return ev, dict(metr)


# ---------------------------------------------------------------- αναφορά


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fp:
        for kom in iter(lambda: fp.read(1 << 20), b""):
            h.update(kom)
    return h.hexdigest()


def _plithi(ev: list[dict[str, Any]], kleidi: str) -> dict[str, dict[str, int]]:
    ap: dict[str, dict[str, int]] = {}
    for e in ev:
        d = ap.setdefault(e[kleidi], {"a": 0, "b": 0, "g": 0})
        d[e["katigoria"]] += 1
    return dict(sorted(ap.items(), key=lambda x: (-sum(x[1].values()), x[0])))


def _md(d: dict[str, Any], deigma: int = 40) -> str:
    s = d["synolo"]
    g = [
        "# Έλεγχος επικαλύψεων (clash detection)",
        "",
        f"- IFC: `{d['ifc']}` · sha256 `{d['sha256_ifc']}`"
        + (f" · αναθεώρηση {d['anatheorisi']}" if d["anatheorisi"] else ""),
        f"- Στοιχεία: {s['stoixeia']} · ζεύγη με κουτιά που αγγίζονται: {s['zevgi_elegxthikan']}",
        f"- Εξαιρέθηκαν: {s['dilomenes_sxeseis']} ζεύγη που δηλώνει το IFC · "
        f"{s['nomimes_syndeseis']} νόμιμες συνδέσεις μέσα στην ανοχή",
        "",
        "## Πλήθος ανά κατηγορία",
        "",
        "| Κατηγορία | Ευρήματα |",
        "|---|---:|",
    ]
    for k, t in KATIGORIES.items():
        g.append(f"| {t} | {s[k]} |")
    for titlos, kleidi in (("Ανά όροφο", "ana_orofo"), ("Ανά ζεύγος τύπων", "ana_zevgos")):
        g += ["", f"## {titlos}", "", "| | α | β | γ | σύνολο |", "|---|---:|---:|---:|---:|"]
        for onoma, p in d[kleidi].items():
            g.append(f"| {onoma} | {p['a']} | {p['b']} | {p['g']} | {sum(p.values())} |")
    for k, t in KATIGORIES.items():
        ev = [e for e in d["evrimata"] if e["katigoria"] == k]
        g += ["", f"## {t}: τα πρώτα {min(deigma, len(ev))} από {len(ev)}", ""]
        if not ev:
            g.append("Κανένα.")
            continue
        g += ["| id | όροφος | A | B | θέση (m) | μέγεθος |", "|---|---|---|---|---|---|"]
        for e in ev[:deigma]:
            meg = f"{e['emvado_m2']:.3f} m²" if "emvado_m2" in e else f"{e['ogkos_m3']:.4f} m³"
            if "vathos_m" in e:
                meg += f" · βάθος {e['vathos_m']:.2f} m"
            a, b = e["a"], e["b"]
            g.append(
                f"| {e['id']} | {e['orofos']} | {a['klasi']} «{a['onoma']}» `{a['global_id']}` | "
                f"{b['klasi']} «{b['onoma']}» `{b['global_id']}` | {e['thesi']} | {meg} |"
            )
    if "koufomata" in d:
        g += _md_koufomaton(d["koufomata"], deigma)
    g += ["", "## Παράμετροι (ΠΑΡ-01)", "", "| Παράμετρος | Τιμή | Πηγή |", "|---|---|---|"]
    for k, p in d["parametroi"].items():
        g.append(f"| `{k}` | {json.dumps(p['timi'], ensure_ascii=False)} | {p['pigi']} |")
    return "\n".join(g) + "\n"


def _md_koufomaton(k: dict[str, Any], deigma: int) -> list[str]:
    from .koufomata import EIDI

    s = k["synolo"]
    g = [
        "",
        "## κ — κουφώματα (ΚΟΥΦ-3D-01, pagonis-elegxoi#467)",
        "",
        f"- Κουφώματα: {s['koufomata']} · με ρολό: {s['rola']} · υαλοπίνακες: {s['yalopinakes']} · "
        f"νόμιμες εμφωλεύσεις μερών ρολού (όχι εύρημα): {s['nomimes_emfolefseis']}",
        "- Στάθμες ορόφων: " + " · ".join(f"{o['orofos']} {o['stathmi_m']:+.2f}" for o in k["stathmes_orofon"]),
        "",
        "| Είδος | Ευρήματα |",
        "|---|---:|",
    ]
    for e, t in EIDI.items():
        g.append(f"| {t} | {s[e]} |")
    g += [
        "",
        "### Ανά κούφωμα",
        "",
        "| Κούφωμα | όροφος (IFC) | κάτω άκρη (m) | μέρη ρολού | υαλοπίνακες | ύψος τζαμιού κάτω από ρολό |",
        "|---|---|---:|---|---:|---:|",
    ]
    for r in k["koufomata"]:
        mr = ", ".join(f"{n}×{p}" for n, p in r["mere_rolou"].items()) or "—"
        kal = r["kalypsi_yalou_apo_rolo"]
        g.append(
            f"| {r['koufoma']['klasi']} «{r['koufoma']['onoma']}» | {r['orofos']} | {r['zmin_m']:.2f} | {mr} | "
            f"{r['yalopinakes']} | {'—' if kal is None else f'{kal:.0%} καλυμμένο'} |"
        )
    for e, t in EIDI.items():
        ev = [x for x in k["evrimata"] if x["eidos"] == e]
        g += ["", f"### {t}: τα πρώτα {min(deigma, len(ev))} από {len(ev)}", ""]
        if not ev:
            g.append("Κανένα.")
            continue
        g += ["| id | κούφωμα | όροφος | στοιχεία | λεπτομέρεια |", "|---|---|---|---|---|"]
        for x in ev[:deigma]:
            stx = "<br>".join(f"{y['klasi']} «{y['onoma']}» `{y['global_id']}`" for y in x["stoixeia"][:6])
            if len(x["stoixeia"]) > 6:
                stx += f"<br>… +{len(x['stoixeia']) - 6}"
            g.append(f"| {x['id']} | «{x['koufoma']['onoma']}» | {x['orofos']} | {stx} | {_leptomereia(x)} |")
    return g


def _leptomereia(x: dict[str, Any]) -> str:
    if x["eidos"] == "orofos":
        return (
            f"δηλωμένος {', '.join(x['dilomenos_orofos'])} · στάθμη λέει {', '.join(x['orofos_stathmis'])} · "
            f"κάτω άκρη {x['zmin_m']:.2f} m"
        )
    if x["eidos"] == "yalos_adiafanis":
        t = x["diafaneia"]
        return f"διαφάνεια {'καμία' if t is None else f'{t:.2f}'} ({x['pigi_diafaneias']})"
    meg = f"κοινός όγκος {x['ogkos_m3']:.4f} m³"
    return meg + (f" · βάθος {x['vathos_m']:.2f} m" if "vathos_m" in x else "")


def _themata_koufomaton(ev: list[dict[str, Any]]) -> list[bcf.NeoThema]:
    from .koufomata import EIDI

    tipos = {"rolo_diplo": "Error", "rolo_epikalypsi": "Clash", "yalos_adiafanis": "Issue", "orofos": "Issue"}
    return [
        bcf.NeoThema(
            guid=x["bcf_guid"],
            titlos=f"{x['id']} · κ — {EIDI[x['eidos']]} · «{x['koufoma']['onoma']}»"[:255],
            tipos=tipos[x["eidos"]],
            katastasi="Open",
            perigrafi=f"{_leptomereia(x)} · όροφος {x['orofos']} · θέση {x['thesi']} m",
            guids_stoixeion=[x["koufoma"]["global_id"], *(y["global_id"] for y in x["stoixeia"])],
        )
        for x in ev
    ]


def _themata(ev: list[dict[str, Any]]) -> list[bcf.NeoThema]:
    tipos = {"a": "Error", "b": "Warning", "g": "Clash"}
    out = []
    for e in ev:
        a, b = e["a"], e["b"]
        meg = f"{e['emvado_m2']:.3f} m²" if "emvado_m2" in e else f"{e['ogkos_m3']:.4f} m³"
        out.append(
            bcf.NeoThema(
                guid=e["bcf_guid"],
                titlos=f"{e['id']} · {KATIGORIES[e['katigoria']]} · {e['zevgos']}"[:255],
                tipos=tipos[e["katigoria"]],
                katastasi="Open",
                perigrafi=(
                    f"{a['klasi']} «{a['onoma']}» ({a['global_id']}) ↔ "
                    f"{b['klasi']} «{b['onoma']}» ({b['global_id']}) · "
                    f"όροφος {e['orofos']} · θέση {e['thesi']} m · {meg}"
                ),
                guids_stoixeion=[a["global_id"], b["global_id"]],
            )
        )
    return out


def elegxos(
    ifc: Path, anatheorisi: str | None = None, par: Parametroi | None = None, nimata: int | None = None
) -> Apotelesma:
    """Ο πλήρης έλεγχος ενός IFC (μόνο ανάγνωση)."""
    par = par or Parametroi()
    f = ifcopenshell.open(str(ifc))
    st = stoixeia_ifc(f, par, nimata)
    ev, metr = elegxos_stoixeion(f, st, par)
    from .koufomata import elegxos_koufomaton

    kouf = elegxos_koufomaton(f, st, par)
    plithos = Counter(e["katigoria"] for e in ev)
    d: dict[str, Any] = {
        "ekdosi": EKDOSI,
        "ergaleio": "pagonis_bim.epikalypseis",
        "ifc": ifc.name,
        "sha256_ifc": _sha256(ifc),
        "anatheorisi": anatheorisi,
        "parametroi": par.os_json(),
        "synolo": {
            "stoixeia": len(st),
            **metr,
            "a": plithos.get("a", 0),
            "b": plithos.get("b", 0),
            "g": plithos.get("g", 0),
            "evrimata": len(ev),
            "k": kouf["synolo"]["evrimata"],
        },
        "ana_orofo": _plithi(ev, "orofos"),
        "ana_zevgos": _plithi(ev, "zevgos"),
        "evrimata": ev,
        "koufomata": kouf,
    }
    j = (json.dumps(d, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    return Apotelesma(d, j, _md(d).encode("utf-8"), _themata(ev) + _themata_koufomaton(kouf["evrimata"]))


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """JSON + .sha256 + ANAFORA.md + BCF στον φάκελο."""
    fakelos.mkdir(parents=True, exist_ok=True)
    pj, pm, pb = fakelos / ARXEIO, fakelos / ARXEIO_MD, fakelos / ARXEIO_BCF
    pj.write_bytes(a.json_bytes)
    (fakelos / f"{ARXEIO}.sha256").write_text(
        f"{hashlib.sha256(a.json_bytes).hexdigest()}  {ARXEIO}\n", encoding="utf-8"
    )
    pm.write_bytes(a.md_bytes)
    if pb.exists():
        pb.unlink()
    grapse_bcf(a.themata, pb, syggrafeas="pagonis_bim.epikalypseis")
    return [pj, pm, pb]
