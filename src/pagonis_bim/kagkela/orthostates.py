# mypy: disallow-untyped-calls=False
"""ΚΑΓ-01 #180: ορθοστάτες κάγκελου (και σε σχήμα «Γ») — έλεγχος και διόρθωση σε ΝΕΟ IFC.

Ορθοστάτης = συνεκτικό κομμάτι του mesh ενός ``IfcRailing`` (ή ενός μέρους του, π.χ. ``IfcMember`` POST μετά το
``kagkela-keno``) με ύψος ≥ 20 εκ., όχι οριζόντια ράβδος, και πάχος κάτοψης ≥ 3,5 εκ. (με ``--global-id``
ελέγχονται όλα τα κατακόρυφα κομμάτια του στοιχείου, όποιο κι αν είναι το πάχος). Τρία σφάλματα, όπως στον
ορθοστάτη «Γ» του 6ου ορόφου (#180):

* ``KAG-ORTH-DIAPERASI``: η πάνω άκρη μπαίνει στην πλάκα από πάνω (κατακόρυφη ακτίνα από το μέσο ύψος του κομματιού
  προς τα πάνω, στο ίδιο x, y κάθε κορυφής). Διόρθωση: ο ορθοστάτης κόβεται **στο ύψος της κουπαστής**, δηλαδή στην
  πάνω παρειά του δικού του οριζόντιου σκέλους («Γ») ή της ψηλότερης οριζόντιας ράβδου του ίδιου κάγκελου που τον
  ακουμπά (κάτω από την πλάκα). Αν δεν βρεθεί κουπαστή, μένει με αιτία ``DIAPERASI-XORIS-KOUPASTI``. Το κόψιμο στην
  κάτω παρειά της πλάκας (ο ορθοστάτης ακουμπά την πλάκα) γίνεται μόνο με ρητή επιλογή (``os_plaka``).
  ``KAG-ORTH-DIAPERASI-KATO`` (η κάτω άκρη μέσα στο δάπεδο): μόνο αναφορά.
* ``KAG-ORTH-ELEFTHERO``: οριζόντια άκρη (π.χ. το οριζόντιο σκέλος του «Γ») που δεν ακουμπά τίποτα (δομικό στοιχείο ή
  άλλο κομμάτι κάγκελου) ούτε μπροστά ούτε από πάνω / κάτω. Διόρθωση: το σκέλος μακραίνει κατά τον άξονά του ως το
  πρώτο στοιχείο μπροστά του, αν αυτό είναι έως ``EPEKTASI_MAX_M``· αλλιώς μένει και γράφεται η αιτία.
* ``KAG-ORTH-AKRI``: η βάση πατά πάνω σε πλάκα πιο κοντά από ``akri`` (προεπιλογή 10 εκ.) στην άκρη της, ή
  προεξέχει από αυτή. Διόρθωση: όλο το κομμάτι μετακινείται οριζόντια προς τα μέσα, όσο λιγότερο γίνεται
  (έως ``METAKINISI_MAX_M``). Μετακινείται μόνο ο ορθοστάτης: αν έτσι χάνει την επαφή με άλλο μέλος του κάγκελου
  που ακουμπούσε (κουπαστή, ράβδο, πλήρωση), δεν μετακινείται και γράφεται η αιτία ``AKRI-APOSYNDESI``. Ορθοστάτης
  στο πλάι της πλάκας (δεν πατά πάνω της) δεν ελέγχεται εδώ.

Η σειρά της διόρθωσης: μετακίνηση → κόψιμο της πάνω άκρης → επέκταση. Τοπολογία, GlobalId, ιδιότητες και τοποθέτηση
δεν αλλάζουν· αλλάζουν μόνο οι συντεταγμένες του ``IfcTriangulatedFaceSet``. Η αναφορά γράφει πριν / μετά ανά
ορθοστάτη, μετρημένα ξανά στο νέο αρχείο, μαζί με τα ευρήματα του ελέγχου ΚΑΓ-01 (``kagkela``) για τα ίδια κάγκελα,
και δίπλα ένα SVG με όψη πριν / μετά για κάθε ορθοστάτη που άλλαξε ή έχει σφάλμα.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray
from shapely import affinity
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import nearest_points, unary_union

from ..dedomena3d.stathmes import orofos_tou
from ..plegma import plegmata as _plegmata
from ..toixoi.xorismos import Apotelesma, _sha, kommatia
from .diorthosi import _apo_kosmo, _faceset, _kosmos, _pinakas
from .elegxos import _ORTHOSTATIS_MIN, _domika, _katataxi, _meri
from .elegxos import elegxos as kagkela_elegxos

PROSARMOGEAS = "pagonis_bim.kagkela.orthostates 1.0"
_APAGOREYMENOS_FAKELOS = "public"
AKRI_MIN_M = 0.10  # απόσταση βάσης από την άκρη της πλάκας για τη στερέωση (υπόθεση, βλ. README)
EPEKTASI_MAX_M = 0.30
METAKINISI_MAX_M = 0.30
ANOXI_M = 0.002  # έως 2 χιλ.: ακουμπά / καμία τομή
_YPSOS_MIN = 0.20
_SKELOS_MIN = 0.05  # η κάτοψη πιο μακριά από το πάχος κατά 5 εκ. ⇒ έχει οριζόντιο σκέλος
_VATHOS = 0.50
_SYGKOLLISI_M = 1e-4
_PANO = np.array([0.0, 0.0, 1.0])
_KATO = np.array([0.0, 0.0, -1.0])


def arxeio_anaforas(exodos: Path) -> Path:
    return exodos.with_name(exodos.name + ".orthostates.json")


def arxeio_opsis(exodos: Path) -> Path:
    return exodos.with_name(exodos.name + ".orthostates.svg")


# ---------------------------------------------------------------- ακτίνες


class _Plegma:
    """Τρίγωνα κόσμου (μέτρα) με το «κλειδί» του κομματιού στο οποίο ανήκουν· ακτίνες Möller–Trumbore."""

    def __init__(self, omades: list[tuple[int, NDArray[np.float64]]]) -> None:
        omades = [(k, t) for k, t in omades if len(t)]
        self.tri = np.concatenate([t for _, t in omades]) if omades else np.zeros((0, 3, 3))
        self.kleidi = (
            np.concatenate([np.full(len(t), k, dtype=np.int64) for k, t in omades])
            if omades
            else np.zeros(0, dtype=np.int64)
        )
        self.lo = self.tri.min(axis=1) if len(self.tri) else np.zeros((0, 3))
        self.hi = self.tri.max(axis=1) if len(self.tri) else np.zeros((0, 3))
        n = np.cross(self.tri[:, 1] - self.tri[:, 0], self.tri[:, 2] - self.tri[:, 0]) if len(self.tri) else self.lo
        mikos = np.linalg.norm(n, axis=1, keepdims=True) if len(self.tri) else np.zeros((0, 1))
        self.n = np.divide(n, mikos, out=np.zeros_like(n), where=mikos > 1e-15)

    def aktina(
        self, o: NDArray[np.float64], d: NDArray[np.float64], mikos: float, exairesi: int | None = None
    ) -> tuple[float, float, int] | None:
        """(απόσταση, n·d, κλειδί) του πρώτου τριγώνου πάνω στην ακτίνα ως ``mikos``· None αν δεν βρεθεί."""
        if not len(self.tri):
            return None
        telos = o + d * mikos
        e = 1e-9
        m = np.all(self.hi >= np.minimum(o, telos) - e, axis=1) & np.all(self.lo <= np.maximum(o, telos) + e, axis=1)
        if exairesi is not None:
            m &= self.kleidi != exairesi
        if not m.any():
            return None
        tri, n, kl = self.tri[m], self.n[m], self.kleidi[m]
        a = tri[:, 0]
        e1, e2 = tri[:, 1] - a, tri[:, 2] - a
        p = np.cross(d, e2)
        det = np.einsum("ij,ij->i", e1, p)
        ok = np.abs(det) > 1e-14
        inv = np.divide(1.0, det, out=np.zeros_like(det), where=ok)
        s = o - a
        u = np.einsum("ij,ij->i", s, p) * inv
        q = np.cross(s, e1)
        v = (q @ d) * inv
        t = np.einsum("ij,ij->i", e2, q) * inv
        xtypa = ok & (u >= -e) & (v >= -e) & (u + v <= 1 + e) & (t >= -e) & (t <= mikos + e)
        if not xtypa.any():
            return None
        i = np.flatnonzero(xtypa)
        j = i[np.lexsort((kl[i], t[i]))[0]]
        return max(0.0, float(t[j])), float(n[j] @ d), int(kl[j])


# ---------------------------------------------------------------- ορθοστάτες


@dataclass
class _Orth:
    el: Any
    kagkelo: Any
    ar: int  # αριθμός κομματιού μέσα στο στοιχείο
    idx: NDArray[np.int64]  # δείκτες κορυφών στο CoordList (από 0)
    tri: NDArray[np.int64]  # τρίγωνα με δείκτες στο idx
    w: NDArray[np.float64]  # κορυφές κόσμου (μέτρα)
    kleidi: int
    allages: dict[str, Any] = field(default_factory=dict)

    @property
    def onoma(self) -> str:
        return f"{self.el.GlobalId}#{self.ar}"


def _stoixeia(f: Any, gids: set[str]) -> list[tuple[Any, Any]]:
    """(στοιχείο με γεωμετρία, κάγκελο): τα μέρη του κάγκελου αν έχει, αλλιώς το ίδιο."""
    ap: list[tuple[Any, Any]] = []
    for r in sorted(f.by_type("IfcRailing"), key=lambda e: str(e.GlobalId)):
        meri = sorted(_meri(r), key=lambda e: str(e.GlobalId))
        for el in meri or [r]:
            if not gids or el.GlobalId in gids or r.GlobalId in gids:
                ap.append((el, r))
    return ap


def _kommatia_stoixeiou(el: Any, kl_m: float) -> tuple[Any, NDArray[np.float64], list[tuple[Any, Any]]] | str:
    """(faceset, πίνακας τοποθέτησης, [(δείκτες κορυφών, τρίγωνα)]) ή η αιτία παράκαμψης."""
    fset = _faceset(el)
    if isinstance(fset, str):
        return fset
    _, fs = fset
    m = _pinakas(el)
    if m is None:
        return "OXI-KATAKORYFO"
    simeia = np.asarray(fs.Coordinates.CoordList, dtype=np.float64)
    tri = np.asarray(fs.CoordIndex, dtype=np.int64) - 1
    kleidia = np.round(simeia * kl_m / _SYGKOLLISI_M)
    lista: list[tuple[Any, Any]] = []
    for om in kommatia(tri, kleidia):
        t = tri[om]
        idx = np.unique(t)
        neos = np.full(len(simeia), -1, dtype=np.int64)
        neos[idx] = np.arange(len(idx))
        lista.append((idx, neos[t]))
    lista.sort(key=lambda x: int(x[0].min()))
    return fs, m, lista


def _einai_orthostatis(w: NDArray[np.float64], rito: bool) -> bool:
    if float(w[:, 2].max() - w[:, 2].min()) < _YPSOS_MIN:
        return False
    k = _katataxi(w)
    if k.eidos == "orizontio":
        return False
    return rito or k.platos >= _ORTHOSTATIS_MIN


@dataclass
class _Montelo:
    orth: list[_Orth]
    parakampsi: list[dict[str, Any]]
    domika: _Plegma
    ola: _Plegma
    fs: dict[int, tuple[Any, NDArray[np.float64]]]  # id στοιχείου → (faceset, πίνακας)
    meli: list[tuple[int, int, NDArray[np.float64]]] = field(default_factory=list)  # (κλειδί, id κάγκελου, κορυφές)


def _montelo(f: Any, kl_m: float, gids: set[str]) -> _Montelo:
    """Όλα τα μέλη όλων των κάγκελων (για επαφές και κουπαστή)· ορθοστάτες μόνο από τα επιλεγμένα (``gids``)."""
    epilegmena = {int(el.id()) for el, _ in _stoixeia(f, gids)}
    stoixeia = _stoixeia(f, set())
    kagkela_ids = {int(e.id()) for r in f.by_type("IfcRailing") for e in (r, *_meri(r))}
    domika = _domika(f, kagkela_ids)
    pl = _plegmata(f, domika)
    omades_dom = [(int(e.id()), pl[e.id()][0][pl[e.id()][1]]) for e in domika if e.id() in pl]
    orth: list[_Orth] = []
    parakampsi: list[dict[str, Any]] = []
    fs: dict[int, tuple[Any, NDArray[np.float64]]] = {}
    omades_kag: list[tuple[int, NDArray[np.float64]]] = []
    meli: list[tuple[int, int, NDArray[np.float64]]] = []
    for el, r in stoixeia:
        apot = _kommatia_stoixeiou(el, kl_m)
        if isinstance(apot, str):
            if int(el.id()) in epilegmena:
                parakampsi.append({"global_id": el.GlobalId, "kagkelo": r.GlobalId, "aitia": apot})
            continue
        fset, m, lista = apot
        fs[int(el.id())] = (fset, m)
        simeia = np.asarray(fset.Coordinates.CoordList, dtype=np.float64)
        for ar, (idx, tri) in enumerate(lista, start=1):
            w = _kosmos(simeia[idx], m, kl_m)
            kleidi = -(len(omades_kag) + 1)
            omades_kag.append((kleidi, w[tri]))
            meli.append((kleidi, int(r.id()), w))
            if int(el.id()) in epilegmena and _einai_orthostatis(w, bool(gids)):
                orth.append(_Orth(el, r, ar, idx, tri, w, kleidi))
    return _Montelo(orth, parakampsi, _Plegma(omades_dom), _Plegma(omades_dom + omades_kag), fs, meli)


def _akoumpoun(a: NDArray[np.float64], b: NDArray[np.float64]) -> bool:
    """Τα περιβάλλοντα κουτιά των δύο πλεγμάτων ακουμπούν ή τέμνονται (κενό έως ANOXI_M σε κάθε άξονα)."""
    return bool(np.all(a.min(axis=0) <= b.max(axis=0) + ANOXI_M) and np.all(b.min(axis=0) <= a.max(axis=0) + ANOXI_M))


def _epafes(mo: _Montelo, o: _Orth, w: NDArray[np.float64]) -> set[int]:
    """Τα άλλα μέλη του ίδιου κάγκελου (κλειδιά) που ακουμπά ο ορθοστάτης με κορυφές ``w``."""
    kag = int(o.kagkelo.id())
    return {k for k, r, wm in mo.meli if r == kag and k != o.kleidi and _akoumpoun(w, wm)}


def _koupasti(mo: _Montelo, o: _Orth) -> float | None:
    """Το ύψος της κουπαστής για τον ορθοστάτη: η πάνω παρειά του δικού του οριζόντιου σκέλους ή της ψηλότερης
    οριζόντιας ράβδου του ίδιου κάγκελου που τον ακουμπά, κάτω από την πλάκα από πάνω· None αν δεν υπάρχει."""
    zmin = float(o.w[:, 2].min())
    ypopsifia = [float(o.w[maska, 2].max()) for maska, _ in _akra(o.w)]
    kag = int(o.kagkelo.id())
    for k, r, wm in mo.meli:
        if r == kag and k != o.kleidi and _katataxi(wm).eidos == "orizontio" and _akoumpoun(o.w, wm):
            ypopsifia.append(float(wm[:, 2].max()))
    pano = _pano_pleura(mo, o.w)
    orio = min(pano.values()) + ANOXI_M if pano else float("inf")
    ypopsifia = [z for z in ypopsifia if zmin + _YPSOS_MIN <= z <= orio]
    return max(ypopsifia) if ypopsifia else None


def _xy_monadika(w: NDArray[np.float64]) -> NDArray[np.float64]:
    xy: NDArray[np.float64] = np.unique(np.round(w[:, :2], 4), axis=0)
    return xy


def _pano_pleura(mo: _Montelo, w: NDArray[np.float64]) -> dict[tuple[float, float], float]:
    """Για κάθε x, y κορυφής: η κάτω παρειά του πρώτου δομικού στοιχείου πάνω από το μέσο ύψος του κομματιού."""
    zmin, zmax = float(w[:, 2].min()), float(w[:, 2].max())
    zmid = (zmin + zmax) / 2
    ap: dict[tuple[float, float], float] = {}
    for x, y in _xy_monadika(w):
        h = mo.domika.aktina(np.array([x, y, zmid]), _PANO, zmax - zmid + _VATHOS)
        if h is not None:
            ap[(float(x), float(y))] = zmid + h[0]
    return ap


def _diaperasi(mo: _Montelo, w: NDArray[np.float64]) -> tuple[float, float]:
    """(βάθος μέσα στην πλάκα από πάνω, βάθος μέσα στο δάπεδο), σε μέτρα."""
    zmin, zmax = float(w[:, 2].min()), float(w[:, 2].max())
    zmid = (zmin + zmax) / 2
    pano = _pano_pleura(mo, w)
    kato: dict[tuple[float, float], float] = {}
    for x, y in _xy_monadika(w):
        h = mo.domika.aktina(np.array([x, y, zmid]), _KATO, zmid - zmin + _VATHOS)
        if h is not None:
            kato[(float(x), float(y))] = zmid - h[0]
    bp = bk = 0.0
    for x, y, z in w:
        kl = (round(float(x), 4), round(float(y), 4))
        if kl in pano:
            bp = max(bp, float(z) - pano[kl])
        if kl in kato:
            bk = max(bk, kato[kl] - float(z))
    return bp, bk


def _akra(w: NDArray[np.float64]) -> list[tuple[NDArray[np.bool_], NDArray[np.float64]]]:
    """Οριζόντιες άκρες (κορυφές της άκρης, οριζόντια φορά προς τα έξω)· όχι η πλευρά του κατακόρυφου σκέλους."""
    k = _katataxi(w)
    if k.mikos - k.platos < _SKELOS_MIN:
        return []
    a = np.asarray(k.axonas, dtype=np.float64)
    s = w[:, :2] @ a
    dz = float(w[:, 2].max() - w[:, 2].min())
    ap: list[tuple[NDArray[np.bool_], NDArray[np.float64]]] = []
    for prosimo, akro in ((1.0, float(s.max())), (-1.0, float(s.min()))):
        maska = np.abs(s - akro) <= ANOXI_M
        if float(np.ptp(w[maska, 2])) >= 0.5 * dz:
            continue
        ap.append((maska, np.array([a[0] * prosimo, a[1] * prosimo, 0.0])))
    return ap


def _akri_eleftheri(mo: _Montelo, w: NDArray[np.float64], maska: Any, d: Any, kleidi: int) -> float | None:
    """0 αν η άκρη ακουμπά (ή είναι μέσα σε στοιχείο)· αλλιώς το κενό ως το πρώτο στοιχείο μπροστά της ή None."""
    p = w[maska]
    c = p.mean(axis=0)
    zb, zt = float(p[:, 2].min()), float(p[:, 2].max())
    for o, dd in ((np.array([c[0], c[1], zb + ANOXI_M]), _KATO), (np.array([c[0], c[1], zt - ANOXI_M]), _PANO)):
        if mo.ola.aktina(o, dd, 2 * ANOXI_M, kleidi) is not None:
            return 0.0
    h = mo.ola.aktina(c - d * ANOXI_M, d, ANOXI_M + EPEKTASI_MAX_M + _VATHOS, kleidi)
    if h is None:
        return None
    t, nd, _ = h
    if nd > 0:  # βγαίνει από στερεό: η άκρη είναι ήδη μέσα σε στοιχείο
        return 0.0
    return max(0.0, t - ANOXI_M)


def _vasi(mo: _Montelo, w: NDArray[np.float64]) -> tuple[Any, Any] | None:
    """(περίγραμμα βάσης, άνω επιφάνεια της πλάκας που πατά) ή None αν η βάση δεν πατά πάνω σε πλάκα."""
    zmin = float(w[:, 2].min())
    vasi = w[w[:, 2] <= zmin + ANOXI_M]
    kleidia: list[int] = []
    z_dap: list[float] = []
    for x, y, z in vasi:
        h = mo.domika.aktina(np.array([x, y, z + ANOXI_M]), _KATO, 2 * ANOXI_M)
        if h is not None:
            kleidia.append(h[2])
            z_dap.append(float(z) + ANOXI_M - h[0])
    if not kleidia:
        return None
    kleidi = Counter(kleidia).most_common(1)[0][0]
    zf = max(z for z, k in zip(z_dap, kleidia, strict=True) if k == kleidi)
    m = (
        (mo.domika.kleidi == kleidi)
        & (mo.domika.n[:, 2] > 0.99)
        & (np.abs(mo.domika.tri[:, :, 2] - zf).max(axis=1) <= 0.005)
    )
    poly = unary_union([Polygon(t[:, :2]) for t in mo.domika.tri[m] if Polygon(t[:, :2]).area > 1e-12])
    if poly.is_empty:  # pragma: no cover - η ακτίνα βρήκε μόνο κεκλιμένα τρίγωνα
        return None
    return MultiPoint([tuple(p) for p in vasi[:, :2]]).convex_hull, poly


def _apostasi_akris(hull: Any, poly: Any) -> float:
    """Απόσταση της βάσης από την άκρη της πλάκας (0 αν προεξέχει)."""
    if not poly.buffer(1e-6).contains(hull):
        return 0.0
    return float(poly.boundary.distance(hull))


def _metakinisi(hull: Any, poly: Any, akri: float) -> NDArray[np.float64] | None:
    """Η μικρότερη οριζόντια μετακίνηση ώστε η βάση να απέχει ≥ akri από την άκρη· None αν δεν γίνεται."""
    mesa = poly.buffer(-(akri + 0.0005))
    if mesa.is_empty:
        return None
    c = hull.centroid
    korifes = list(hull.exterior.coords) if isinstance(hull, Polygon) else list(hull.coords)
    perioxi = mesa
    for x, y in korifes:
        perioxi = perioxi.intersection(_metatopisi(mesa, c.x - x, c.y - y))
    if perioxi.is_empty:
        return None
    if perioxi.contains(c):
        return np.zeros(2)
    stoxos = nearest_points(perioxi, c)[0]
    return np.array([stoxos.x - c.x, stoxos.y - c.y])


def _metatopisi(g: Any, dx: float, dy: float) -> Any:
    return affinity.translate(g, dx, dy)


def _metra(mo: _Montelo, o: _Orth, akri: float) -> dict[str, Any]:
    pano, kato = _diaperasi(mo, o.w)
    koupasti = _koupasti(mo, o)
    akra: list[dict[str, Any]] = []
    for maska, d in _akra(o.w):
        keno = _akri_eleftheri(mo, o.w, maska, d, o.kleidi)
        c = o.w[maska].mean(axis=0)
        akra.append(
            {
                "thesi_m": [_r(x) for x in c],
                "fora": [_r(x) for x in d[:2]],
                "keno_m": None if keno is None else _r(keno),
            }
        )
    vasi = _vasi(mo, o.w)
    apostasi = None if vasi is None else _apostasi_akris(*vasi)
    evrimata: list[str] = []
    if pano > ANOXI_M:
        evrimata.append("KAG-ORTH-DIAPERASI")
    if kato > ANOXI_M:
        evrimata.append("KAG-ORTH-DIAPERASI-KATO")
    if any(a["keno_m"] is None or a["keno_m"] > ANOXI_M for a in akra):
        evrimata.append("KAG-ORTH-ELEFTHERO")
    if apostasi is not None and apostasi < akri - 1e-6:
        evrimata.append("KAG-ORTH-AKRI")
    return {
        "zmin_m": _r(o.w[:, 2].min()),
        "zmax_m": _r(o.w[:, 2].max()),
        "koupasti_m": None if koupasti is None else _r(koupasti),
        "diaperasi_pano_m": _r(pano),
        "diaperasi_kato_m": _r(kato),
        "akra": akra,
        "apostasi_akris_m": None if apostasi is None else _r(apostasi),
        "evrimata": evrimata,
    }


def _r(x: Any) -> float:
    return round(float(x), 3) + 0.0


def _diorthose(mo: _Montelo, o: _Orth, akri: float, me_metakinisi: bool, os_plaka: bool = False) -> list[str]:
    """Διορθώνει το o.w επί τόπου· επιστρέφει όσα δεν διορθώθηκαν (αιτίες)."""
    aities: list[str] = []
    vasi = _vasi(mo, o.w)
    if vasi is not None and _apostasi_akris(*vasi) < akri - 1e-6:
        v = _metakinisi(*vasi, akri) if me_metakinisi else None
        if v is None:
            aities.append("AKRI-ADYNATO" if me_metakinisi else "AKRI-XORIS-METAKINISI")
        elif float(np.hypot(*v)) > METAKINISI_MAX_M:
            aities.append("AKRI-MAKRIA")
        else:
            neo = o.w.copy()
            neo[:, :2] += v
            if _epafes(mo, o, o.w) - _epafes(mo, o, neo):  # θα ξεκολλούσε από κουπαστή / ράβδο / πλήρωση
                aities.append("AKRI-APOSYNDESI")
            else:
                o.w[:] = neo
                o.allages["metakinisi_m"] = [_r(v[0]), _r(v[1])]
    if _diaperasi(mo, o.w)[0] > 1e-9:
        if os_plaka:  # ρητή επιλογή: ο ορθοστάτης ακουμπά την κάτω παρειά της πλάκας
            pano = _pano_pleura(mo, o.w)
            kopsimo = 0.0
            for i, (x, y, z) in enumerate(o.w):
                zs = pano.get((round(float(x), 4), round(float(y), 4)))
                if zs is not None and z > zs + 1e-9:
                    kopsimo = max(kopsimo, float(z) - zs)
                    o.w[i, 2] = zs
            if kopsimo > 0:
                o.allages["kopsimo_m"] = _r(kopsimo)
                o.allages["kopsimo_sto"] = "plaka"
        else:
            zk = _koupasti(mo, o)
            if zk is None:
                aities.append("DIAPERASI-XORIS-KOUPASTI")
            else:
                kopsimo = float(o.w[:, 2].max()) - zk
                o.w[:, 2] = np.minimum(o.w[:, 2], zk)
                o.allages["kopsimo_m"] = _r(kopsimo)
                o.allages["kopsimo_sto"] = "koupasti"
    epektaseis: list[float] = []
    for maska, d in _akra(o.w):
        keno = _akri_eleftheri(mo, o.w, maska, d, o.kleidi)
        if keno is None or keno > EPEKTASI_MAX_M:
            aities.append("ELEFTHERO-MAKRIA")
        elif keno > 0:
            o.w[maska] += d * keno
            epektaseis.append(_r(keno))
    if epektaseis:
        o.allages["epektasi_m"] = epektaseis
    return aities


# ---------------------------------------------------------------- όψη SVG


def _simeia_svg(
    t: NDArray[np.float64], a: NDArray[np.float64], x0: float, y0: float, s0: float, z0: float, k: float
) -> str:
    return " ".join(f"{x0 + (float(p[:2] @ a) - s0) * k:.1f},{y0 - (float(p[2]) - z0) * k:.1f}" for p in t)


def _svg(zeugaria: list[tuple[str, NDArray[np.float64], NDArray[np.float64], NDArray[np.int64], Any]]) -> bytes:
    """Όψη στο κατακόρυφο επίπεδο του άξονα κάθε ορθοστάτη: αριστερά πριν (κόκκινο), δεξιά μετά (πράσινο)."""
    kl, pl, ken = 300.0, 260.0, 30.0
    grammes: list[str] = []
    for i, (titlos, prin, meta, tri, domika) in enumerate(zeugaria):
        a = np.asarray(_katataxi(prin).axonas, dtype=np.float64)
        oria = np.vstack([prin, meta])
        lo, hi = oria.min(axis=0) - 0.3, oria.max(axis=0) + 0.3
        s = oria[:, :2] @ a
        s0, s1 = float(s.min()) - 0.3, float(s.max()) + 0.3
        z0, z1 = float(lo[2]), float(hi[2])
        k = min((kl - 2 * ken) / max(s1 - s0, 1e-6), (pl - 2 * ken) / max(z1 - z0, 1e-6))
        m = np.all(domika.hi >= lo, axis=1) & np.all(domika.lo <= hi, axis=1)
        for j, (w, xroma, lexi) in enumerate(((prin, "#c0392b", "πριν"), (meta, "#27ae60", "μετά"))):
            x0, y0 = j * kl + ken, (i + 1) * pl - ken
            grammes.append(f"<g><title>{titlos} {lexi}</title>")
            grammes.extend(
                f'<polygon points="{_simeia_svg(t, a, x0, y0, s0, z0, k)}" fill="#bbb"/>' for t in domika.tri[m]
            )
            grammes.extend(
                f'<polygon points="{_simeia_svg(t, a, x0, y0, s0, z0, k)}" fill="{xroma}" fill-opacity="0.6"/>'
                for t in w[tri]
            )
            grammes.append(f'<text x="{j * kl + 4}" y="{i * pl + 14}" font-size="11">{titlos} — {lexi}</text></g>')
    ypsos = max(1, len(zeugaria)) * pl
    kefali = f'<svg xmlns="http://www.w3.org/2000/svg" width="{2 * kl:.0f}" height="{ypsos:.0f}">'
    return ("\n".join([kefali, *grammes, "</svg>"]) + "\n").encode("utf-8")


# ---------------------------------------------------------------- κύρια


def _elegxos_exodou(eisodos: Path, exodos: Path, antikatastasi: bool) -> None:
    pliris = exodos.resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {pliris}")
    if eisodos.resolve() == pliris or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος δεν μπορεί να είναι το ίδιο αρχείο με την είσοδο (η είσοδος δεν αλλάζει ποτέ)")
    if not antikatastasi:
        for p in (exodos, arxeio_anaforas(exodos), arxeio_opsis(exodos)):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


def _evrimata_kagkelon(ifc: Path, gids: set[str]) -> dict[str, list[str]]:
    return {
        g["global_id"]: sorted(e["kodikos"] for e in g["evrimata"] if e["varytita"] == "sfalma")
        for g in kagkela_elegxos(ifc).dedomena["kagkela"]
        if g["global_id"] in gids
    }


def orthostates(
    eisodos: Path,
    exodos: Path,
    global_ids: list[str] | None = None,
    akri: float = AKRI_MIN_M,
    metakinisi: bool = True,
    antikatastasi: bool = False,
    os_plaka: bool = False,
) -> Apotelesma:
    """Διαβάζει το IFC (μόνο ανάγνωση), διορθώνει τους ορθοστάτες και γράφει ΝΕΟ αρχείο + αναφορά + όψη SVG."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    _elegxos_exodou(eisodos, exodos, antikatastasi)
    if not 0.0 <= akri <= 0.5:
        raise ValueError(f"η απόσταση από την άκρη πρέπει να είναι 0–0,50 μ. (δόθηκε {akri})")
    gids = set(global_ids or [])
    f = ifcopenshell.open(str(eisodos))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    if gids:
        gnosta = {str(e.GlobalId) for r in f.by_type("IfcRailing") for e in (r, *_meri(r))}
        agnosta = sorted(gids - gnosta)
        if agnosta:
            raise ValueError(f"δεν βρέθηκε κάγκελο ή μέρος κάγκελου με GlobalId: {', '.join(agnosta)}")
    mo = _montelo(f, kl_m, gids)
    lista: list[dict[str, Any]] = []
    prin_w: dict[str, NDArray[np.float64]] = {}
    allagmena: set[int] = set()
    nea: dict[int, NDArray[np.float64]] = {}
    for o in mo.orth:
        orofos = orofos_tou(o.kagkelo)
        prin = _metra(mo, o, akri)
        prin_w[o.onoma] = o.w.copy()
        g: dict[str, Any] = {
            "orthostatis": o.onoma,
            "global_id": o.el.GlobalId,
            "klasi": o.el.is_a(),
            "onoma": o.el.Name,
            "kagkelo": o.kagkelo.GlobalId,
            "orofos": None if orofos is None else (orofos.Name or orofos.GlobalId),
            "prin": prin,
            "meta": None,
            "energeia": "entos",
            "allages": {},
            "aities": [],
        }
        if prin["evrimata"]:
            g["aities"] = _diorthose(mo, o, akri, metakinisi, os_plaka)
            g["allages"] = o.allages
            if o.allages:
                g["energeia"] = "diorthothike"
                allagmena.add(int(o.el.id()))
                fset, m = mo.fs[int(o.el.id())]
                if int(o.el.id()) not in nea:
                    nea[int(o.el.id())] = np.asarray(fset.Coordinates.CoordList, dtype=np.float64)
                nea[int(o.el.id())][o.idx] = _apo_kosmo(o.w, m, kl_m)
            else:
                g["energeia"] = "paraleipsi"
        lista.append(g)
    for el_id in sorted(allagmena):  # νέα λίστα σημείων ανά faceset (η παλιά μπορεί να είναι κοινή)
        fset, _ = mo.fs[el_id]
        lista_simeion = [tuple(float(x) for x in p) for p in nea[el_id]]
        fset.Coordinates = f.create_entity("IfcCartesianPointList3D", CoordList=lista_simeion)
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    # επαλήθευση: όλα μετριούνται ξανά στο νέο αρχείο
    f2 = ifcopenshell.open(str(exodos))
    mo2 = _montelo(f2, kl_m, gids)
    meta = {o.onoma: o for o in mo2.orth}
    zeugaria: list[tuple[str, NDArray[np.float64], NDArray[np.float64], NDArray[np.int64], Any]] = []
    for g, o in zip(lista, mo.orth, strict=True):
        o2 = meta.get(g["orthostatis"])
        if o2 is not None:
            g["meta"] = _metra(mo2, o2, akri)
            if g["prin"]["evrimata"] or g["energeia"] == "diorthothike":
                zeugaria.append((g["orthostatis"], prin_w[g["orthostatis"]], o2.w, o.tri, mo2.domika))
    kagkela_gid = sorted({g["kagkelo"] for g in lista})
    ev_prin = _evrimata_kagkelon(eisodos, set(kagkela_gid))
    ev_meta = _evrimata_kagkelon(exodos, set(kagkela_gid))
    aities: Counter[str] = Counter(a for g in lista for a in g["aities"])
    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": _sha(exodos)},
        "oria": {
            "akri_m": akri,
            "anoxi_m": ANOXI_M,
            "epektasi_max_m": EPEKTASI_MAX_M,
            "metakinisi_max_m": METAKINISI_MAX_M if metakinisi else 0.0,
            "kopsimo": "plaka" if os_plaka else "koupasti",
        },
        "global_ids": sorted(gids),
        "synopsi": {
            "orthostates": len(lista),
            "me_sfalma_prin": sum(1 for g in lista if g["prin"]["evrimata"]),
            "me_sfalma_meta": sum(1 for g in lista if g["meta"] and g["meta"]["evrimata"]),
            "diorthothikan": sum(1 for g in lista if g["energeia"] == "diorthothike"),
            "aities": dict(sorted(aities.items())),
            "parakampsi": len(mo.parakampsi),
        },
        "orthostates": lista,
        "parakampsi": mo.parakampsi,
        "elegxos_kag01": {gid: {"prin": ev_prin.get(gid, []), "meta": ev_meta.get(gid, [])} for gid in kagkela_gid},
    }
    opsi = arxeio_opsis(exodos)
    opsi.write_bytes(_svg(zeugaria))
    anafora["opsi"] = {"arxeio": opsi.name, "sha256": _sha(opsi)}
    return Apotelesma(arxeio=exodos, anafora=anafora)


__all__ = ["AKRI_MIN_M", "arxeio_anaforas", "arxeio_opsis", "orthostates"]
