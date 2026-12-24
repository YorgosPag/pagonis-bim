"""ΛΙΜ-01 (#88): «εκτεθειμένο» χωρίς IsExternal: πάνω επιφάνεια που βλέπει τον ουρανό.

Κάθε τρίγωνο της πάνω επιφάνειας (κλίση < 45°) υποδιαιρείται σε δείγματα (ισεμβαδικά κομμάτια με ακμή ≤ 0,25 μ.,
`keluphos.deigmata`). Ένα δείγμα βρέχεται όταν η κατακόρυφη ακτίνα από αυτό προς τα πάνω δεν συναντά κανένα μη
κατακόρυφο τρίγωνο **κανενός** στοιχείου (και του ίδιου: ενωμένα κομμάτια σε άλλο ύψος σκιάζουν) πάνω από το
δείγμα, πέρα από την ανοχή. Τα εμπόδια ψάχνονται με STRtree στην κάτοψη. Το κλάσμα βρεγμένου εμβαδού ανά τρίγωνο
(0…1) είναι το άθροισμα των βαρών των βρεγμένων δειγμάτων προς το εμβαδό του.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import shapely
from numpy.typing import NDArray

from ..keluphos.elegxos import deigmata

ANOXI_Z_M = 0.001  # ως 1 χιλ. πάνω από το δείγμα (ίδιο επίπεδο, z-fighting) δεν σκιάζει· στρώσεις ≥ 1 χιλ. σκιάζουν
VIMA_M = 0.25  # μέγιστη ακμή υποδιαίρεσης για τη σκίαση
_ORIO_KATAKORYFOU = 0.05  # |nz| κάτω από αυτό: κατακόρυφο τρίγωνο, δεν σκιάζει (μηδενική κάτοψη)


def _kathetoi(tri: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    m = np.linalg.norm(n, axis=1)
    return n / np.where(m > 1e-12, m, 1.0)[:, None], m / 2


@dataclass
class Empodia:
    """Τα εμπόδια έτοιμα για ερωτήματα, χτισμένα μία φορά για όλα τα στοιχεία (#362).

    `orizontia`: τα μη κατακόρυφα τρίγωνα (σκίαση από πάνω, ελεύθερο ύψος) με το δέντρο τους στην κάτοψη·
    `ola`: όλα τα μη εκφυλισμένα (πλάγια βροχή, κατακόρυφα μαζί) με τα όριά τους· τα δέντρα ανά ζώνη ύψους χτίζονται
    στην πρώτη χρήση και κρατιούνται."""

    orizontia: NDArray[np.float64]
    n_orizontia: NDArray[np.float64]
    dentro: Any
    ola: NDArray[np.float64]
    lo: NDArray[np.float64]
    hi: NDArray[np.float64]
    _zones: dict[tuple[float, int], tuple[NDArray[np.int64], Any]] = field(default_factory=dict, repr=False)

    def zoni(self, platos: float, zn: int) -> tuple[NDArray[np.int64], Any]:
        """(δείκτες στο `ola`, δέντρο των ορθογωνίων τους) για τα τρίγωνα που αγγίζουν τη ζώνη `zn` ύψους `platos`."""
        kleidi = (platos, int(zn))
        if kleidi not in self._zones:
            z0, z1 = zn * platos, (zn + 1) * platos
            tri_z = np.flatnonzero((self.lo[:, 2] <= z1) & (self.hi[:, 2] >= z0))
            lo, hi = self.lo[tri_z], self.hi[tri_z]
            self._zones[kleidi] = (
                tri_z,
                shapely.STRtree(shapely.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1])) if len(tri_z) else None,
            )
        return self._zones[kleidi]


def etoimasia(empodia: dict[int, NDArray[np.float64]] | Empodia) -> Empodia:
    """Τα εμπόδια (id → τρίγωνα N × 3 × 3, μέτρα, κόσμος) έτοιμα για ερωτήματα· ό,τι είναι ήδη έτοιμο μένει ίδιο."""
    if isinstance(empodia, Empodia):
        return empodia
    oriz, ola = [], []
    for k in sorted(empodia):
        t = empodia[k]
        n, emv = _kathetoi(t)
        oriz.append(t[(np.abs(n[:, 2]) >= _ORIO_KATAKORYFOU) & (emv > 1e-10)])
        ola.append(t[emv > 1e-10])
    o = np.concatenate(oriz) if oriz else np.zeros((0, 3, 3))
    a = np.concatenate(ola) if ola else np.zeros((0, 3, 3))
    return Empodia(
        o,
        _kathetoi(o)[0] if len(o) else np.zeros((0, 3)),
        shapely.STRtree(shapely.polygons(o[:, :, :2])) if len(o) else None,
        a,
        a.min(axis=1) if len(a) else np.zeros((0, 3)),
        a.max(axis=1) if len(a) else np.zeros((0, 3)),
    )


def vrexomeno_klasma(
    empodia: dict[int, NDArray[np.float64]] | Empodia,
    ypopsifia: dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]],
    vima: float = VIMA_M,
) -> dict[int, NDArray[np.float64]]:
    """`empodia`: id → τρίγωνα (N × 3 × 3, μέτρα, κόσμος) όσων στοιχείων σκιάζουν.
    `ypopsifia`: id → (τρίγωνα του στοιχείου, δείκτες των πάνω τριγώνων προς έλεγχο).
    Επιστρέφει id → κλάσμα βρεγμένου εμβαδού (0…1) ανά υποψήφιο τρίγωνο."""
    em = etoimasia(empodia)
    ap: dict[int, NDArray[np.float64]] = {}
    dentro, a, n_olo = em.dentro, em.orizontia[:, 0], em.n_orizontia
    for k in sorted(ypopsifia):
        tri, idx = ypopsifia[k]
        ap[k] = np.ones(len(idx))
        if not len(idx) or dentro is None:
            continue
        t = tri[idx]
        _, emv = _kathetoi(t)
        p, w, ti = deigmata(t, vima)
        if not len(p):
            continue
        qi, qt = dentro.query(shapely.points(p[:, :2]), predicate="intersects")
        z = p[qi, 2] - ((p[qi] - a[qt]) * n_olo[qt]).sum(1) / n_olo[qt, 2]
        skia = np.zeros(len(p), dtype=bool)
        skia[qi[z > p[qi, 2] + ANOXI_Z_M]] = True
        vrexei = np.bincount(ti[~skia], weights=w[~skia], minlength=len(t))
        ap[k] = np.clip(vrexei / np.where(emv > 1e-12, emv, 1.0), 0.0, 1.0)
    return ap


# ΛΙΜ-01 (#88, απόφαση Γιώργου 21/12/2026): σκεπαστοί εξώστες / ημιυπαίθριοι αυτόματα από τη γεωμετρία.
# Ένα σκεπασμένο σημείο βρέχεται από πλάγια βροχή όταν, σε ύψος PLAGIA_YPSOS_M πάνω του, έστω μία από τις
# PLAGIA_KATEYTHYNSEIS οριζόντιες ακτίνες φτάνει ως PLAGIA_APOSTASI_M χωρίς να βρει εμπόδιο (τοίχο, κούφωμα, πλάκα).
# Ένα δωμάτιο κλείνεται από τοίχους και κουφώματα σε όλες τις κατευθύνσεις· ένας εξώστης κάτω από άλλον όχι.
PLAGIA_YPSOS_M = 1.2  # χωρίς πηγή: πάνω από κάγκελο / στηθαίο εξώστη (1,0–1,1 μ.), ώστε να μην το μετρά ως τοίχο
PLAGIA_APOSTASI_M = 20.0  # χωρίς πηγή: πέρα από αυτό η ακτίνα λογίζεται ελεύθερη (μεγαλύτερο από κάθε δωμάτιο)
PLAGIA_KATEYTHYNSEIS = 8  # χωρίς πηγή: ανά 45°
PLAGIA_VIMA_M = 0.5  # χωρίς πηγή: ακμή υποδιαίρεσης των σκεπασμένων τριγώνων για τον έλεγχο
MEGISTA_ZEYGI = (
    2_000_000  # χωρίς πηγή: ζεύγη ακτίνας–τριγώνου ανά βήμα (~0,5 GB στο Möller–Trumbore, μνήμη, όχι αποτέλεσμα)
)
TMIMA_AKTINAS_M = (
    2.0  # χωρίς πηγή: η ακτίνα ψάχνεται στο δέντρο σε τμήματα (μικρό ορθογώνιο ⇒ γρήγορο ερώτημα, ίδια ζεύγη)
)
ZONI_YPSOUS_M = 0.5  # χωρίς πηγή: οι ακτίνες ομαδοποιούνται ανά ζώνη ύψους· το δέντρο έχει μόνο τα τρίγωνα της ζώνης


def _xtypimata(o: NDArray[np.float64], d: NDArray[np.float64], tri: NDArray[np.float64], mikos: float) -> Any:
    """Möller–Trumbore ανά ζεύγος (ακτίνα i ↔ τρίγωνο i): True όταν η ακτίνα το βρίσκει σε 0 < t ≤ mikos."""
    a = tri[:, 0]
    e1 = tri[:, 1] - a
    e2 = tri[:, 2] - a
    p = np.cross(d, e2)
    det = (p * e1).sum(1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = o - a
    u = (s * p).sum(1) * inv
    q = np.cross(s, e1)
    v = (q * d).sum(1) * inv
    t = (q * e2).sum(1) * inv
    return ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6) & (t <= mikos)


def anoixta_plagia(
    empodia: dict[int, NDArray[np.float64]] | Empodia,
    simeia: NDArray[np.float64],
    ypsos: float = PLAGIA_YPSOS_M,
    apostasi: float = PLAGIA_APOSTASI_M,
    kateythynseis: int = PLAGIA_KATEYTHYNSEIS,
    *,
    megista_zeygi: int = MEGISTA_ZEYGI,
    zoni: float = ZONI_YPSOUS_M,
) -> NDArray[np.bool_]:
    """Για κάθε σημείο (N × 3, μέτρα): True όταν έστω μία οριζόντια ακτίνα σε `ypsos` πάνω του φτάνει ως
    `apostasi` χωρίς εμπόδιο ανάμεσα στα τρίγωνα των `empodia` (κατακόρυφα μαζί).

    Μνήμη φραγμένη (#362): οι ακτίνες χωρίζονται σε ζώνες ύψους `zoni` και κάθε ζώνη έχει δικό της δέντρο μόνο με
    τα τρίγωνα που την αγγίζουν (το φίλτρο ύψους πριν από τα ζεύγη). Το δέντρο κρατά ζεύγη μόνο όταν το ορθογώνιο του
    τριγώνου αγγίζει την ακτίνα (`intersects`, η ακτίνα σε τμήματα `TMIMA_AKTINAS_M`). Το πλήθος ακτίνων ανά ερώτημα
    προσαρμόζεται ώστε τα ζεύγη να μένουν ως `megista_zeygi` (εκτός αν μία ακτίνα μόνη της τα ξεπερνά), και ο έλεγχος
    τρέχει το πολύ `megista_zeygi` ζεύγη τη φορά. Και το πρώτο ερώτημα κάθε ζώνης είναι φραγμένο: ξεκινά από μία
    ακτίνα, το πλήθος μεγαλώνει το πολύ ×4 ανά βήμα και τα ακατέργαστα ζεύγη του δέντρου ελέγχονται πριν από τη
    συγχώνευση. Το αποτέλεσμα δεν εξαρτάται από αυτά. Με έτοιμα `Empodia` τα δέντρα των ζωνών ξαναχρησιμοποιούνται.
    """
    if ypsos < 0 or apostasi <= 0 or kateythynseis < 1:
        raise ValueError("πλάγια βροχή: ύψος ≥ 0, απόσταση > 0, κατευθύνσεις ≥ 1")
    if megista_zeygi < 1 or zoni <= 0:
        raise ValueError("πλάγια βροχή: μέγιστα ζεύγη ≥ 1, ζώνη ύψους > 0")
    n = len(simeia)
    if not n:
        return np.zeros(0, dtype=bool)
    em = etoimasia(empodia)
    olo, lo, hi = em.ola, em.lo, em.hi
    if not len(olo):
        return np.ones(n, dtype=bool)
    gonies = 2 * np.pi * np.arange(kateythynseis) / kateythynseis
    dk = np.stack([np.cos(gonies), np.sin(gonies), np.zeros(kateythynseis)], axis=1)
    o = np.repeat(simeia + np.array([0.0, 0.0, ypsos]), kateythynseis, axis=0)
    d = np.tile(dk, (n, 1))
    kleisti = np.zeros(len(o), dtype=bool)
    zones = np.floor(o[:, 2] / zoni).astype(np.int64)
    bimata = np.append(np.arange(0.0, apostasi, TMIMA_AKTINAS_M), apostasi)  # όρια τμημάτων πάνω στην ακτίνα
    for zn in np.unique(zones):
        aktines = np.flatnonzero(zones == zn)
        tri_z, dentro = em.zoni(zoni, int(zn))  # τρίγωνα που αγγίζουν τη ζώνη
        if dentro is None:
            continue
        i, r = 0, 1  # χωρίς μέτρηση πυκνότητας ακόμη: μία ακτίνα
        while i < len(aktines):
            ak = aktines[i : i + r]
            arxi = o[ak, None, :2] + d[ak, None, :2] * bimata[None, :-1, None]
            telos = o[ak, None, :2] + d[ak, None, :2] * bimata[None, 1:, None]
            grammes = shapely.linestrings(np.stack([arxi, telos], axis=2).reshape(-1, 2, 2))
            qs, qt = dentro.query(grammes, predicate="intersects")
            if len(qs) > megista_zeygi and r > 1:  # πολλά ζεύγη: λιγότερες ακτίνες, ανάλογα με την πυκνότητα
                r = max(1, r * megista_zeygi // len(qs))
                continue
            qi, qt = np.unique(np.stack([qs // len(bimata[1:]), qt]), axis=1)  # ζεύγος ακτίνας–τριγώνου μία φορά
            ri, ti = ak[qi], tri_z[qt]
            z = o[ri, 2]
            mesa = (lo[ti, 2] <= z) & (z <= hi[ti, 2])
            ri, ti = ri[mesa], ti[mesa]
            for j in range(0, len(ri), megista_zeygi):  # μία ακτίνα με πάνω από το όριο: σε κομμάτια
                rj, tj = ri[j : j + megista_zeygi], ti[j : j + megista_zeygi]
                kleisti[rj[_xtypimata(o[rj], d[rj], olo[tj], apostasi)]] = True
            i += r
            r = max(1, min(4 * r, megista_zeygi, r * megista_zeygi // max(len(qs), 1)))
    return np.asarray(~kleisti.reshape(n, kateythynseis).all(axis=1))


def eleuthero_ypsos(
    empodia: dict[int, NDArray[np.float64]] | Empodia, simeia: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Ελεύθερο ύψος (μ.) πάνω από κάθε σημείο ως το πρώτο μη κατακόρυφο τρίγωνο των `empodia` (inf: ουρανός)."""
    ap = np.full(len(simeia), np.inf)
    em = etoimasia(empodia)
    olo, n_olo = em.orizontia, em.n_orizontia
    if em.dentro is None or not len(simeia):
        return ap
    qi, qt = em.dentro.query(shapely.points(simeia[:, :2]), predicate="intersects")
    z = simeia[qi, 2] - ((simeia[qi] - olo[qt, 0]) * n_olo[qt]).sum(1) / n_olo[qt, 2]
    dz = z - simeia[qi, 2]
    pano = dz > ANOXI_Z_M
    np.minimum.at(ap, qi[pano], dz[pano])
    return ap


def plagio_klasma(
    empodia: dict[int, NDArray[np.float64]] | Empodia,
    tri: NDArray[np.float64],
    ypsos: float = PLAGIA_YPSOS_M,
    apostasi: float = PLAGIA_APOSTASI_M,
    kateythynseis: int = PLAGIA_KATEYTHYNSEIS,
    vima: float = PLAGIA_VIMA_M,
) -> NDArray[np.float64]:
    """Κλάσμα εμβαδού (0…1) ανά τρίγωνο (σκεπασμένο) που βλέπει έξω πλάγια (`anoixta_plagia`). Σημείο με ελεύθερο
    ύψος ως το σκέπαστρο κάτω από `ypsos` (π.χ. η κορυφή τοίχου κάτω από την πλάκα) δεν μετρά: εκεί η ακτίνα θα
    περνούσε πάνω από το σκέπαστρο."""
    if not len(tri):
        return np.zeros(0)
    _, emv = _kathetoi(tri)
    p, w, ti = deigmata(tri, vima)
    if not len(p):
        return np.zeros(len(tri))
    anoixto = np.zeros(len(p), dtype=bool)
    em = etoimasia(empodia)
    xoros = eleuthero_ypsos(em, p) > ypsos
    anoixto[xoros] = anoixta_plagia(em, p[xoros], ypsos, apostasi, kateythynseis)
    vrexei = np.bincount(ti[anoixto], weights=w[anoixto], minlength=len(tri))
    return np.asarray(np.clip(vrexei / np.where(emv > 1e-12, emv, 1.0), 0.0, 1.0))
