"""Ελαφρύ σχήμα ενός κομματιού κουφώματος: στρώσεις στο πάχος του, καθεμία με το δικό της περίγραμμα και τρύπες.

Κάθε στρώση κρατά ό,τι έχει υλικό και μπροστά και πίσω της: τα κλειστά κενά του προφίλ γεμίζουν, τα πατήματα μένουν.

Η ένωση των τριγώνων γίνεται με το GEOS (shapely) σε πλέγμα ακριβείας, ώστε να κλείνει πάντα. Το αποτέλεσμα γίνεται
δεκτό μόνο αν περάσει όλους τους ελέγχους (ίδιο κουτί, ίδια σιλουέτα, απόκλιση επιφάνειας, κλειστό στερεό). Αλλιώς
επιστρέφεται ο λόγος και το κομμάτι μένει αναλυτικό.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import numpy as np
import shapely
from numpy.typing import NDArray

from ..apoklisi.apoklisi import apostasi_apo_trigona, deigmata

VIMA_M = 0.02  # δείγματα στην επιφάνεια του ελαφριού, για την απόκλιση
_KYVOS_M = 0.05  # ομάδες σημείων στον υπολογισμό απόστασης: μόνο ταχύτητα, ίδιο αποτέλεσμα

Simeia = NDArray[np.float64]
Trigona = NDArray[np.int64]


@dataclass(frozen=True)
class Parametroi:
    """ΠΑΡ-01. Μήκη σε μέτρα. Χωρίς πηγή προτύπου: όρια εικόνας, ελεγμένα σε πραγματικά κουφώματα."""

    elaxista_trigona: int = 200  # κομμάτι με λιγότερα μένει όπως είναι
    akriveia_m: float = 0.0001  # πλέγμα της ένωσης πολυγώνων
    kleisimo_m: float = 0.003  # σχισμές και προεξοχές ως το διπλάσιο πλάτος φεύγουν
    aplopoiisi_m: float = 0.001  # απόκλιση του περιγράμματος
    trypa_m2: float = 0.0025  # μικρότερη τρύπα κλείνει
    kouti_m: float = 0.001  # ίδιο κουτί ανά στοιχείο
    silhoueta: float = 0.01  # διαφορά σιλουέτας προς το εμβαδόν της
    m_ana_px: float = 0.006  # μ. ανά pixel όπου η σελίδα αλλάζει σε αναλυτικό (LOD_KOUFOMATOS.konta)
    apoklisi_px: float = 1.0  # πόσο απέχει το ελαφρύ από το αναλυτικό στην οθόνη, εκεί που αλλάζουν
    vathos_m: float = 0.015  # το ίδιο στο πάχος: φαίνεται μόνο λοξά και μικραίνει με τη γωνία

    @property
    def apoklisi_m(self) -> float:
        """Επιτρεπτή απόσταση σε μέτρα, στο επίπεδο του κουφώματος."""
        return self.m_ana_px * self.apoklisi_px


@dataclass(frozen=True)
class Elafry:
    """Το ελαφρύ σχήμα και πόσο διαφέρει, ή ο λόγος που δεν έγινε δεκτό."""

    simeia: Simeia | None
    trigona: Trigona | None
    logos: str | None
    silhoueta: float = 0.0
    apoklisi_m: float = 0.0


def _oxi(logos: str, silhoueta: float = 0.0, apoklisi_m: float = 0.0) -> Elafry:
    return Elafry(None, None, logos, silhoueta, apoklisi_m)


def _kathetos(tri: Simeia) -> Simeia | None:
    """Η κατεύθυνση του πάχους: από τις κατευθύνσεις των επίπεδων όψεων, εκείνη με τη μικρότερη έκταση."""
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    emvado = np.linalg.norm(n, axis=1)
    n, emvado = n[emvado > 1e-12], emvado[emvado > 1e-12]
    if not len(n):
        return None
    n = n / np.linalg.norm(n, axis=1)[:, None]
    # ίδια κατεύθυνση = ίδιος άξονας, ανεξάρτητα από φορά
    prosimo = np.where(np.abs(n) > 1e-6, np.sign(n), 0)
    proto = np.take_along_axis(prosimo, np.argmax(prosimo != 0, axis=1)[:, None], axis=1)
    kleidi, thesi = np.unique(np.round(n * proto, 3), axis=0, return_inverse=True)
    varos = np.bincount(thesi.reshape(-1), weights=emvado)
    simeia = tri.reshape(-1, 3)
    kalytero: tuple[float, Simeia] | None = None
    for i in np.argsort(-varos)[:12]:
        if varos[i] < 0.02 * varos.sum():
            break
        a = kleidi[i] / np.linalg.norm(kleidi[i])
        v = simeia @ a
        ektasi = float(v.max() - v.min())
        if kalytero is None or ektasi < kalytero[0] - 1e-6:
            kalytero = (ektasi, a)
    return None if kalytero is None else kalytero[1]


def _vasi(a: Simeia) -> tuple[Simeia, Simeia]:
    """Δύο άξονες του επιπέδου ώστε u × v = a."""
    voithos = np.array([0.0, 1.0, 0.0]) if abs(a[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = np.cross(voithos, a)
    u /= np.linalg.norm(u)
    return u, np.cross(a, u)


def _katharo(g: Any, p: Parametroi) -> list[Any]:
    """Χωρίς σχισμές, σκαλοπατάκια και μικρές τρύπες: τα πολύγωνα που μένουν."""
    k = p.kleisimo_m
    g = g.buffer(k, join_style="mitre").buffer(-2 * k, join_style="mitre").buffer(k, join_style="mitre")
    g = g.simplify(p.aplopoiisi_m)
    if not g.is_valid:  # η απλοποίηση κοιτά κάθε πολύγωνο μόνο του: δύο γειτονικά μπορεί να πατήσουν το ένα στο άλλο
        g = shapely.make_valid(g, method="structure", keep_collapsed=False)
    g = shapely.set_precision(g, p.akriveia_m)
    meri = [m for m in shapely.get_parts(g) if m.geom_type == "Polygon" and m.area > p.trypa_m2 / 10]
    return [
        shapely.Polygon(m.exterior, [r for r in m.interiors if shapely.Polygon(r).area >= p.trypa_m2]) for m in meri
    ]


def _me_paxos(meri: list[Any], z0: float, z1: float) -> tuple[Simeia, Trigona]:
    """Κλειστό στερεό (u, v, a) από πολύγωνα: δύο όψεις και οι πλευρές, με τις καθέτους προς τα έξω."""
    simeia: list[Simeia] = []
    trigona: list[Trigona] = []
    arxi = 0
    for m in meri:
        m = shapely.geometry.polygon.orient(m)  # έξω αριστερόστροφα, τρύπες δεξιόστροφα
        daktylioi = [np.asarray(r.coords)[:-1] for r in (m.exterior, *m.interiors)]
        xy = np.vstack(daktylioi)
        n = len(xy)
        thesi = {(float(x), float(y)): i for i, (x, y) in enumerate(xy)}
        opseis = []
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(m)):
            c = np.asarray(shapely.geometry.polygon.orient(t).exterior.coords)[:3]
            opseis.append([thesi[float(x), float(y)] for x, y in c])
        pano = np.asarray(opseis, dtype=np.int64)
        plevres, i0 = [], 0
        for d in daktylioi:
            i = np.arange(len(d)) + i0
            j = np.roll(i, -1)
            plevres += [np.stack([i, j, j + n], axis=1), np.stack([i, j + n, i + n], axis=1)]
            i0 += len(d)
        simeia += [np.column_stack([xy, np.full(n, z0)]), np.column_stack([xy, np.full(n, z1)])]
        trigona += [x + arxi for x in (pano[:, [0, 2, 1]], pano + n, *plevres)]
        arxi += 2 * n
    return np.vstack(simeia), np.vstack(trigona)


def _kleisto(tri: Trigona) -> bool:
    """Κάθε ακμή ακριβώς δύο φορές, μία ανά φορά."""
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    _, fores = np.unique(e, axis=0, return_counts=True)
    return bool((fores == 1).all()) and {(int(a), int(b)) for a, b in e} == {(int(b), int(a)) for a, b in e}


@dataclass(frozen=True)
class _Strosi:
    """Μια στρώση στο πάχος: από πού ως πού, και τα πολύγωνά της."""

    kato: float
    ano: float
    meri: list[Any]


def _stathmes(z: Simeia, varos: Simeia, vima: float) -> list[float]:
    """Τα επίπεδα του πάχους, με κοντινές τιμές (ως `vima`) σε μία: τη βαρύτερη. Τα άκρα μένουν ακριβώς."""
    times, thesi = np.unique(np.round(z.ravel(), 6), return_inverse=True)
    vari = np.bincount(thesi.ravel(), weights=np.repeat(varos, 3))
    stathmes: list[float] = []
    i = 0
    while i < len(times):
        j = int(np.searchsorted(times, times[i] + vima, side="right"))
        stathmes.append(float(times[i + int(vari[i:j].argmax())]))
        i = j
    kato, ano = float(times[0]), float(times[-1])
    return [kato, *(x for x in stathmes if kato + vima < x < ano - vima), ano]


def _meros(uv: Simeia, h: Simeia) -> Any:
    """Η προβολή κάθε τριγώνου, μόνο από το μέρος του με ύψος `h` > 0."""
    ola = (h >= 0).all(1)
    komena = np.flatnonzero(~ola & (h > 0).any(1))
    koryfes: list[Simeia] = []
    deiktes: list[int] = []
    for k, i in enumerate(komena):
        for j in range(3):
            n = (j + 1) % 3
            if h[i, j] >= 0:
                koryfes.append(uv[i, j])
                deiktes.append(k)
            if (h[i, j] >= 0) != (h[i, n] >= 0):
                koryfes.append(uv[i, j] + (uv[i, n] - uv[i, j]) * h[i, j] / (h[i, j] - h[i, n]))
                deiktes.append(k)
    olokliro = shapely.polygons(uv[ola]) if ola.any() else np.array([], dtype=object)
    if not len(komena):
        return olokliro
    # κάθε κομμένο έχει 3 ή 4 κορυφές· το κυρτό περίβλημα κλείνει τον δακτύλιο
    meri = shapely.convex_hull(shapely.multipoints(np.array(koryfes), indices=np.array(deiktes)))
    return np.concatenate([olokliro, meri[shapely.get_type_id(meri) == 3]])


def _proodeutika(uv: Simeia, ypsi: list[Simeia], p: Parametroi) -> list[Any]:
    """Η προβολή του υλικού σε κάθε επίπεδο της σειράς, όπου κάθε επόμενο περιέχει ό,τι και το προηγούμενο.

    Τρίγωνο που μπήκε ολόκληρο δεν ξαναενώνεται: η ένωση όλων από την αρχή σε κάθε επίπεδο ήταν ο μισός χρόνος.
    """
    vasi: Any = shapely.Polygon()
    mesa = np.zeros(len(uv), dtype=bool)
    ap = []
    for h in ypsi:
        ola = (h >= 0).all(1)
        nea = ola & ~mesa
        mesa |= ola
        if nea.any():
            vasi = shapely.union_all(np.append(shapely.polygons(uv[nea]), vasi), grid_size=p.akriveia_m)
        komena = _meros(uv[~ola], h[~ola])
        ap.append(shapely.union_all(np.append(komena, vasi), grid_size=p.akriveia_m) if len(komena) else vasi)
    return ap


def _polygona(g: Any) -> Any:
    """Μόνο τα πολύγωνα: μια τομή αφήνει και γραμμές ή σημεία εκεί που δύο όψεις ακουμπούν."""
    return shapely.MultiPolygon([m for m in shapely.get_parts(g) if m.geom_type == "Polygon" and not m.is_empty])


def _stroseis(uv_ola: Simeia, emvado: Simeia, z_ola: Simeia, p: Parametroi) -> list[_Strosi]:
    """Στρώσεις στο πάχος. Διπλανές με ίδιο περίγραμμα (ως το πλάτος μιας σχισμής) γίνονται μία."""
    fardia = emvado > 1e-10  # τα κάθετα τρίγωνα δεν έχουν προβολή
    uv, z, emvado = uv_ola[fardia], z_ola[fardia], emvado[fardia]
    stathmes = _stathmes(z, emvado, p.apoklisi_m / 4)
    omades: list[tuple[float, float, Any]] = []
    diastimata = list(pairwise(stathmes))
    mesa = [(kato + ano) / 2 for kato, ano in diastimata]
    ola_kato = _proodeutika(uv, [m - z for m in mesa], p)
    ola_pano = _proodeutika(uv, [z - m for m in reversed(mesa)], p)[::-1]
    for (kato, ano), pano, apo_kato in zip(diastimata, ola_pano, ola_kato, strict=True):
        g = _polygona(shapely.intersection(pano, apo_kato, grid_size=p.akriveia_m))
        if omades:
            k0, _, g0 = omades[-1]
            if shapely.symmetric_difference(g0, g).buffer(-p.kleisimo_m / 2).is_empty:
                omades[-1] = (k0, ano, _polygona(shapely.union(g0, g, grid_size=p.akriveia_m)))
                continue
        omades.append((kato, ano, g))
    return [_Strosi(kato, ano, meri) for kato, ano, g in omades if (meri := _katharo(g, p))]


def _megisti_apostasi(simeia: Simeia, tri: Any) -> float:
    """Μεγαλύτερη απόσταση των σημείων από τα τρίγωνα.

    Ανά κύβο σημείων μετρούν μόνο όσα τρίγωνα μπορεί να είναι τα κοντινότερα: ακριβές αποτέλεσμα, λιγότερες πράξεις.
    """
    simeia = np.unique(simeia.round(7), axis=0)
    kato, ano = tri.min(axis=1), tri.max(axis=1)
    _, omada = np.unique(np.floor(simeia / _KYVOS_M).astype(np.int64), axis=0, return_inverse=True)
    omada = omada.ravel()
    seira = np.argsort(omada, kind="stable")
    megisti = 0.0
    for m in np.split(seira, np.flatnonzero(np.diff(omada[seira])) + 1):
        x = simeia[m]
        mesi = x.mean(0)
        aktina = float(np.linalg.norm(x - mesi, axis=1).max())
        keno = np.linalg.norm(np.maximum(np.maximum(kato - mesi, mesi - ano), 0.0), axis=1)
        # άνω όριο από λίγα κοντινά κουτιά, ώστε να μη χρειαστεί κανένα μακρύτερο
        prota = np.argpartition(keno, min(16, len(keno) - 1))[:16]
        orio = float(apostasi_apo_trigona(mesi[None], tri[prota])[0]) + 2 * aktina
        megisti = max(megisti, float(apostasi_apo_trigona(x, tri[keno <= orio]).max()))
    return megisti


def elafry(simeia: Simeia, trigona: Trigona, p: Parametroi | None = None) -> Elafry:
    """Το ελαφρύ σχήμα ενός κομματιού (σημεία σε μέτρα). `logos` ≠ None σημαίνει ότι μένει το αναλυτικό."""
    try:
        return _elafry(simeia, trigona, p or Parametroi())
    except (
        shapely.errors.GEOSException
    ) as e:  # ένα κομμάτι δεν σταματά το πακέτο: μένει αναλυτικό, και το λέει η αναφορά
        return _oxi(f"σφάλμα γεωμετρίας: {str(e).split(':')[0]}")


def _elafry(simeia: Simeia, trigona: Trigona, p: Parametroi) -> Elafry:
    kentro = (simeia.min(0) + simeia.max(0)) / 2
    q = np.asarray(simeia, dtype=np.float64) - kentro
    tri = q[trigona]
    a = _kathetos(tri)
    if a is None:
        return _oxi("χωρίς επιφάνεια")
    u, v = _vasi(a)
    uv, za = np.stack([tri @ u, tri @ v], axis=-1), tri @ a
    pol = shapely.polygons(uv)
    emvado = shapely.area(pol)
    olokliri = shapely.union_all(pol[emvado > 1e-10], grid_size=p.akriveia_m)
    if olokliri.is_empty:
        return _oxi("άδεια σιλουέτα")
    stroseis = _stroseis(uv, emvado, za, p)
    if not stroseis:
        return _oxi("η σιλουέτα δεν έκλεισε")
    ola = [shapely.union_all(x.meri) for x in stroseis]
    diafora = float(shapely.union_all(ola).symmetric_difference(olokliri).area / olokliri.area)
    if diafora > p.silhoueta:
        return _oxi("άλλη σιλουέτα", diafora)
    simeia_l: list[Simeia] = []
    trigona_l: list[Trigona] = []
    opseis: list[Simeia] = []
    plevres: list[Simeia] = []
    arxi = 0
    for i, x in enumerate(stroseis):
        s, t = _me_paxos(x.meri, x.kato, x.ano)
        if not _kleisto(t):
            return _oxi("όχι κλειστό στερεό", diafora)
        simeia_l.append(s)
        trigona_l.append(t + arxi)
        arxi += len(s)
        se_opsi = np.ptp(s[t][:, :, 2], axis=1) == 0
        plevres.append(deigmata(s[t[~se_opsi]], VIMA_M))
        # από τις όψεις μετρά ό,τι φαίνεται: εκεί που ακουμπά η διπλανή στρώση είναι μέσα στο στερεό
        d = deigmata(s[t[se_opsi]], VIMA_M)
        krymmeno = np.zeros(len(d), dtype=bool)
        for j, z in ((i - 1, x.kato), (i + 1, x.ano)):
            if 0 <= j < len(ola):
                mesa = shapely.contains_xy(ola[j].buffer(p.kleisimo_m), d[:, 0], d[:, 1])
                krymmeno |= (np.abs(d[:, 2] - z) < 1e-9) & mesa
        opseis.append(d[~krymmeno])
    s, t = np.vstack(simeia_l), np.vstack(trigona_l)
    if len(t) >= len(trigona):
        return _oxi("δεν γίνεται ελαφρύτερο", diafora)
    axones = np.stack([u, v, a])
    s = s @ axones
    if max(np.abs(s.min(0) - q.min(0)).max(), np.abs(s.max(0) - q.max(0)).max()) > p.kouti_m:
        return _oxi("άλλο κουτί", diafora)
    # Όψεις: φαίνονται μετωπικά, άρα αυστηρό όριο στο επίπεδο και χαλαρό στο πάχος. Πλευρές, και αυλάκια που γέμισαν:
    # φαίνονται μόνο λοξά. Το πάχος μικραίνει ώστε τα δύο όρια των όψεων να γίνουν ίσα. Όλα γράφονται στην κλίμακα του
    # επιπέδου: 6 χιλ. σημαίνει «στο όριο».
    topika = np.concatenate([uv, za[..., None]], axis=2)
    k = p.apoklisi_m / p.vathos_m
    klimaka = np.array([1.0, 1.0, k])
    apoklisi = max(
        _megisti_apostasi(np.vstack(opseis) * klimaka, topika * klimaka),
        _megisti_apostasi(np.vstack(plevres), topika) * k,
    )
    if apoklisi > p.apoklisi_m:
        return _oxi("απέχει από το αναλυτικό", diafora, apoklisi)
    return Elafry(s + kentro, t, None, diafora, apoklisi)
