"""ΣΤΟΙΧ-01: κάθε δομικό στοιχείο έχει σώμα και όροφο, και κανένα κούφωμα δεν κάθεται σε συμπαγή τοίχο (ADR-0014).

Πέντε κανόνες, μόνο ανάγνωση:

- `xoris_soma`: στοιχείο των κλάσεων `KLASEIS` χωρίς σώμα στο ίδιο και σε κανένα από τα κομμάτια του
  (IfcRelAggregates). Έτσι μένει ένας τοίχος όταν ένα script σβήσει τα κομμάτια του και αφήσει τον γονικό.
- `xoris_orofo`: στοιχείο που δεν φτάνει σε IfcBuildingStorey ούτε άμεσα (IfcRelContainedInSpatialStructure) ούτε
  μέσω του συνόλου του (`stathmes.orofos_tou`).
- `koufoma_se_symtagi`: ο τοίχος γεμίζει το άνοιγμα του κουφώματος. Η σχέση οπής δεν αρκεί (αυτή την ελέγχει το
  `koufomata-opes`): εδώ μετριέται η γεωμετρία του τοίχου ΜΕΤΑ την αφαίρεση των ανοιγμάτων του. Ακτίνες κάθετες στο
  κούφωμα, σε πλέγμα μέσα στο περίγραμμά του· `kalypsi` = το μέρος τους που βρίσκει τοίχο στο βάθος του κουφώματος.
- `keno_gyro_apo_koufoma`: το άνοιγμα του τοίχου είναι μεγαλύτερο από το κούφωμα μαζί με το κουτί του. Ακτίνες στο
  επίπεδο του κουφώματος, από κάθε πλευρά του προς τα έξω, ως το πρώτο στερεό (`GEMISMA`). Κούφωμα που γεμίζει οπή
  και δεν βρίσκει στερεό ως το `MEXRI_M` είναι επίσης λάθος (`null`). Πλευρά που συναντά άλλο κούφωμα σε γωνία, χωρίς
  κολόνα ανάμεσα, είναι πληροφορία (`koufoma_se_gonia`).
- `soma_xoris_trigona`: στοιχείο με σώμα που δεν βγάζει κανένα τρίγωνο (π.χ. μηδενικό ύψος). Οι δύο προηγούμενοι
  κανόνες δεν το βλέπουν, άρα χωρίς αυτόν θα περνούσε σιωπηλά.

Σώμα = αναπαράσταση `Body` ή `Facetation` με τουλάχιστον ένα Item. Ντετερμινιστικό: ίδιο IFC ⇒ ίδιο αποτέλεσμα.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell.util.element as ue
import ifcopenshell.util.placement as up
import ifcopenshell.util.unit as uu
import numpy as np
from numpy.typing import NDArray

from ..dedomena3d.stathmes import orofos_tou
from ..glb_klasi.synoda import anoikse
from ..koufomata.opes import einai_koufoma, plaisio
from ..plegma import plegmata

# ΠΑΡ-01: τιμές χωρίς πηγή, επιλογές του ελέγχου (ADR-0014)· αλλάζουν από τη γραμμή εντολών.
KLASEIS = ("IfcWall", "IfcSlab", "IfcBeam", "IfcColumn", "IfcDoor", "IfcWindow")
SOMATA = ("Body", "Facetation")
ESOXI_M = 0.10  # λαμπάς, ανωκάσι και ποδιά που πατούν στην άκρη του κουφώματος δεν μετρούν
VIMA_M = 0.05  # απόσταση των ακτίνων
ORIO_KALYPSIS = 0.5  # από εδώ και πάνω ο τοίχος είναι συμπαγής πίσω από το κούφωμα (λάθος)
ORIO_MERIKIS = 0.05  # από εδώ και πάνω το σκεπάζει εν μέρει (πληροφορία)
MAX_ZEVGI = 2_000_000  # ακτίνες × τρίγωνα ανά δόση (όριο μνήμης, δεν αλλάζει το αποτέλεσμα)
GEMISMA = ("IfcWall", "IfcBeam", "IfcSlab", "IfcColumn", "IfcMember")
GEMISMA_KATO = (*GEMISMA, "IfcCovering")  # κάτω από πόρτα ή ποδιά το δάπεδο και η ποδιά κλείνουν τον αρμό
ANOXI_KENOU_M = 0.05  # αρμός τοποθέτησης· μεγαλύτερο κενό γράφεται
ELAXISTO_GEMISMA_M = 0.06  # λωρίδα πιο λεπτή, με κενό πίσω της, δεν είναι πρέκι ούτε τοίχος
SYNEXEIA_M = 0.005  # στερεά που απέχουν ως τόσο μετρούν ως ένα
MEXRI_M = 1.0  # πιο μακριά δεν υπάρχει γέμισμα στην πλευρά αυτή: λάθος αν το κούφωμα γεμίζει οπή, αλλιώς πληροφορία
GONIA_M = 0.30  # άκρες δύο κουφωμάτων σε διαφορετική όψη που απέχουν ως τόσο στην κάτοψη κάνουν γωνιακό άνοιγμα
GONIA_MOIRES = 20.0  # μικρότερη στροφή ανάμεσα στα δύο κουφώματα δεν είναι γωνία, είναι η ίδια όψη
GONIA_ANOXI_M = 0.01  # ανοχή στην «προέκταση» του ενός κουφώματος στο άλλο· χωρίς πηγή
GONIA_EPAFI_M = 0.04  # κουφώματα που μόνο ακουμπούν στην προέκταση: ως τόσο οι άκρες τους· χωρίς πηγή
VATHI = (0.1, 0.3, 0.5, 0.7, 0.9)  # του πάχους του κουφώματος
KOLLITES_M = 1e-4  # όψεις του ίδιου στοιχείου που απέχουν ως τόσο είναι στο ίδιο βάθος
KONTA_M = 0.01  # τοίχος που απέχει ως τόσο από το βάθος του κουφώματος ανήκει στη θέση του


def exei_soma(e: Any) -> bool:
    """Το στοιχείο έχει δική του αναπαράσταση σώματος με τουλάχιστον ένα Item."""
    rep = getattr(e, "Representation", None)
    return rep is not None and any(r.RepresentationIdentifier in SOMATA and r.Items for r in rep.Representations)


def domi(f: Any, klaseis: tuple[str, ...] = KLASEIS) -> tuple[list[Any], list[Any], list[Any]]:
    """(όλα τα στοιχεία των κλάσεων, όσα δεν έχουν σώμα, όσα δεν έχουν όροφο), κατά GlobalId."""
    ola = sorted({e.id(): e for k in klaseis for e in f.by_type(k)}.values(), key=lambda e: str(e.GlobalId))
    adeia = [e for e in ola if not any(exei_soma(x) for x in (e, *ue.get_decomposition(e)))]
    return ola, adeia, [e for e in ola if orofos_tou(e) is None]


def _simeia_item(i: Any) -> NDArray[np.float64] | None:
    """Κορυφές τριγωνικού item (και μέσα από IfcMappedItem) στους άξονες της αναπαράστασης· None σε άλλο είδος."""
    if i.is_a("IfcTessellatedFaceSet"):
        return np.asarray(i.Coordinates.CoordList, dtype=np.float64)
    if not i.is_a("IfcMappedItem"):
        return None
    mesa = [_simeia_item(x) for x in i.MappingSource.MappedRepresentation.Items]
    ok = [x for x in mesa if x is not None]
    return _se_plaisio(np.vstack(ok), up.get_mappeditem_transformation(i)) if ok and len(ok) == len(mesa) else None


def simeia_koufomatos(f: Any, meri: list[Any], nimata: int | None = None) -> dict[int, NDArray[np.float64]]:
    """Κορυφές κάθε μέρους σε μέτρα κόσμου. Από το κούφωμα χρειάζονται μόνο τα όρια: τα τριγωνικά μέρη διαβάζονται
    κατευθείαν (εκατονταπλάσια ταχύτητα σε λεπτομερή κουφώματα), τα υπόλοιπα περνούν από τον τριγωνιστή."""
    monada, ap, alla = float(uu.calculate_unit_scale(f)), {}, []
    for e in meri:
        if not exei_soma(e):
            continue
        s = [
            _simeia_item(i)
            for r in e.Representation.Representations
            if r.RepresentationIdentifier in SOMATA
            for i in r.Items
        ]
        ok = [x for x in s if x is not None]
        if len(ok) < len(s) or e.ObjectPlacement is None:
            alla.append(e)
        else:
            ap[e.id()] = _se_plaisio(np.vstack(ok), up.get_local_placement(e.ObjectPlacement)) * monada
    return ap | {i: v for i, (v, _) in plegmata(f, alla, nimata=nimata).items()}


def _se_plaisio(simeia: NDArray[np.float64], pin: NDArray[np.float64]) -> NDArray[np.float64]:
    return np.asarray(simeia @ pin[:3, :3].T + pin[:3, 3])


Tomes = tuple[NDArray[np.float64], NDArray[np.float64]]  # βάθη αύξοντα, και +1 όπου η ακτίνα βγαίνει, -1 όπου μπαίνει


def _forges(vathi: list[float], fores: list[float]) -> Tomes:
    """Όψεις στο ίδιο βάθος: με ίδια φορά είναι μία (η ακτίνα πέτυχε ακμή δύο τριγώνων), με αντίθετη φορά καμία.

    Αντίθετη φορά στο ίδιο βάθος = δύο κομμάτια του ίδιου στοιχείου που ακουμπούν: το στερεό συνεχίζεται. ΟΧΙ άθροισμα
    προσήμων σε όλη την ακτίνα: πλέγμα με ανοιχτές ή ασύμφωνες ακμές θα έκρυβε το κενό μπροστά του."""
    i = np.argsort(vathi, kind="stable")
    w, s = np.asarray(vathi, dtype=np.float64)[i], np.asarray(fores, dtype=np.float64)[i]
    omades = np.split(np.arange(len(w)), np.nonzero(np.diff(w) > KOLLITES_M)[0] + 1) if len(w) else []
    menoyn = [int(o[0]) for o in omades if (s[o] == s[o[0]]).all()]
    return w[menoyn], s[menoyn]


def diadromes(trigona: NDArray[np.float64], simeia: NDArray[np.float64]) -> list[Tomes]:
    """Για κάθε σημείο (u, v) πού συναντά η ακτίνα κατά τον 3ο άξονα τα τρίγωνα (M × 3 × 3) ενός στοιχείου."""
    a, b, c = trigona[:, 0], trigona[:, 1], trigona[:, 2]
    d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    ok = np.abs(d) > 1e-12  # τρίγωνα παράλληλα στην ακτίνα δεν τα συναντά
    a, b, c, d = a[ok], b[ok], c[ok], d[ok]
    vathi: list[tuple[list[float], list[float]]] = [([], []) for _ in simeia]
    fora = np.sign(d)
    omada = max(1, MAX_ZEVGI // max(1, len(a)))
    for i in range(0, len(simeia) if len(a) else 0, omada):
        u, v = simeia[i : i + omada, :1], simeia[i : i + omada, 1:]  # σημεία × τρίγωνα
        s = ((u - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (v - a[:, 1])) / d
        t = ((b[:, 0] - a[:, 0]) * (v - a[:, 1]) - (u - a[:, 0]) * (b[:, 1] - a[:, 1])) / d
        r, k = np.nonzero((s >= 0) & (t >= 0) & (s + t <= 1))
        w = a[k, 2] + s[r, k] * (b[k, 2] - a[k, 2]) + t[r, k] * (c[k, 2] - a[k, 2])
        for q, z, x in zip(r.tolist(), np.round(w, 5).tolist(), fora[k].tolist(), strict=True):
            vathi[i + q][0].append(z)
            vathi[i + q][1].append(x)
    return [_forges(*x) for x in vathi]


def _pyknotita(vathi: NDArray[np.float64], lo: float, hi: float) -> float:
    """Μέτρα στερεού πάνω στην ακτίνα, από τα τμήματα που αγγίζουν το [lo, hi]. Μονός αριθμός τομών (ανοιχτό πλέγμα):
    μετρά το διάστημα από την πρώτη ως την τελευταία."""
    if len(vathi) < 2:
        return 0.0
    zevgi = vathi.reshape(-1, 2) if len(vathi) % 2 == 0 else np.array([[vathi[0], vathi[-1]]])
    return float(sum(y - x for x, y in zevgi if y > lo and x < hi))


def kalypsi(
    koufoma: NDArray[np.float64], toixos: NDArray[np.float64], *, esoxi: float = ESOXI_M, vima: float = VIMA_M
) -> dict[str, Any] | None:
    """Πόσο σκεπάζει ο τοίχος (M × 3 × 3) το κούφωμα (N × 3), και τα δύο στο ίδιο ορθό πλαίσιο.

    Άξονας βάθους = η μικρότερη διάσταση του κουφώματος. None αν το κούφωμα είναι μικρότερο από την εσοχή."""
    a, b = koufoma.min(axis=0), koufoma.max(axis=0)
    n = int(np.argmin(b - a))
    u, v = (i for i in range(3) if i != n)
    plevres = []
    for i in (u, v):
        lo, hi = a[i] + esoxi, b[i] - esoxi
        if hi <= lo:
            return None
        k = max(1, int(np.ceil((hi - lo) / vima)))
        plevres.append(lo + (np.arange(k) + 0.5) * (hi - lo) / k + 1.7e-4)  # όχι πάνω σε ακμές τριγώνων
    simeia = np.array([(x, y) for x in plevres[0] for y in plevres[1]])
    t = toixos[:, :, [u, v, n]]
    kato, ano = t.min(axis=1), t.max(axis=1)
    t = t[(ano[:, :2] >= simeia.min(axis=0)).all(axis=1) & (kato[:, :2] <= simeia.max(axis=0)).all(axis=1)]
    pax = np.array([_pyknotita(w, a[n] - KONTA_M, b[n] + KONTA_M) for w, _ in diadromes(t, simeia)])
    if not (pax > 0).any():
        return {"kalypsi": 0.0, "ogkos_m3": 0.0}
    emvado = float(np.prod([b[i] - a[i] - 2 * esoxi for i in (u, v)]))
    sk = simeia[pax > 0]
    return {
        "kalypsi": round(float((pax > 0).mean()), 3),
        "ogkos_m3": round(float(pax.mean()) * emvado, 4),
        "paxos_m": round(float(pax[pax > 0].mean()), 3),
        # πού μέσα στο κούφωμα (0 = αρχή, 1 = τέλος κάθε άξονα): ξεχωρίζει το ανωκάσι από τον συμπαγή τοίχο
        "perioxi": [
            [round(float((q - a[i]) / (b[i] - a[i])), 2) for q in o] for i, o in ((u, _oria(sk, 0)), (v, _oria(sk, 1)))
        ],
    }


def _oria(s: NDArray[np.float64], i: int) -> tuple[float, float]:
    return float(s[:, i].min()), float(s[:, i].max())


class Koufoma:
    """Κούφωμα στο δικό του πλαίσιο: κορυφές, όρια, άξονας βάθους `n` και οι δύο άξονες της όψης (`z` ο κατακόρυφος)."""

    def __init__(self, f: Any, e: Any, simeia: NDArray[np.float64]) -> None:
        self.e = e
        self.opes = [r.RelatingOpeningElement for r in getattr(e, "FillsVoids", None) or []]
        self.pin = plaisio(f, self.opes[0] if self.opes else e)
        self.a, self.b = simeia.min(axis=0), simeia.max(axis=0)  # στον κόσμο
        self.v = _se_plaisio(simeia, self.pin)
        self.lo, self.hi = self.v.min(axis=0), self.v.max(axis=0)

    def kouti(self) -> NDArray[np.float64]:
        """Τα τρίγωνα του κουτιού του (12 × 3 × 3), στον κόσμο."""
        g = np.array([[p, q, r] for p in (0, 1) for q in (0, 1) for r in (0, 1)])
        gonies = _se_plaisio(np.where(g == 1, self.hi, self.lo), np.linalg.inv(self.pin))
        opseis = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        return np.asarray(gonies[np.array([t for a, b, c, d in opseis for t in ((a, b, c), (a, c, d))])])

    def axones(self) -> tuple[int, int, int]:
        """(άξονας βάθους, κατακόρυφος, οριζόντιος της όψης)."""
        n = int(np.argmin(self.hi - self.lo))
        z = 2 if n != 2 else 1
        return n, z, 3 - n - z

    def akri(self, dexia: bool) -> NDArray[np.float64]:
        """Η δεξιά ή αριστερή άκρη του στην κάτοψη του κόσμου: πέντε σημεία (x, y) σε όλο το βάθος."""
        n, _, u = self.axones()
        s = np.tile((self.lo + self.hi) / 2, (5, 1))
        s[:, n] = np.linspace(self.lo[n], self.hi[n], 5)
        s[:, u] = (self.hi if dexia else self.lo)[u]
        return _se_plaisio(s, np.linalg.inv(self.pin))[:, :2]

    def konta(self, oria: tuple[NDArray[np.float64], NDArray[np.float64]], d: float) -> bool:
        return not ((oria[0] > self.b + d).any() or (oria[1] < self.a - d).any())


def koufomata(f: Any, nimata: int | None = None) -> tuple[list[Koufoma], list[Any]]:
    """(τα κουφώματα με γεωμετρία, όσα έχουν σώμα που δεν δίνει γεωμετρία), κατά GlobalId."""
    lista = sorted(
        (e for k in ("IfcDoor", "IfcWindow") for e in f.by_type(k) if einai_koufoma(e)), key=lambda e: str(e.GlobalId)
    )
    meri = {k.id(): [k, *ue.get_decomposition(k)] for k in lista}
    sim = simeia_koufomatos(f, list({m.id(): m for x in meri.values() for m in x}.values()), nimata)
    dika = {k.id(): [sim[m.id()] for m in meri[k.id()] if m.id() in sim] for k in lista}
    kena_ = [k for k in lista if not dika[k.id()] and any(exei_soma(m) for m in meri[k.id()])]
    return [Koufoma(f, k, np.vstack(dika[k.id()])) for k in lista if dika[k.id()]], kena_


def _exo(t: NDArray[np.float64]) -> float:
    """+1 αν οι όψεις του πλέγματος κοιτούν έξω, -1 αν κοιτούν μέσα (αρνητικός όγκος ή αντεστραμμένοι άξονες)."""
    x = t - t.reshape(-1, 3).mean(axis=0)
    return -1.0 if float(np.einsum("ij,ij->", x[:, 0], np.cross(x[:, 1], x[:, 2]))) < 0 else 1.0


def _diastimata(tomes: Tomes, akri: float, fora: int) -> list[tuple[float, float]]:
    """Πού είναι μέσα στο στερεό η ακτίνα, από την άκρη του κουφώματος και πέρα: (από, έως) σε μέτρα."""
    d, s = (tomes[0] - akri) * fora, tomes[1] * fora
    i = np.argsort(d, kind="stable")
    d, s = d[i], s[i]
    pera = d > -KONTA_M
    prin = int((~pera).sum())
    d, s = d[pera].clip(0.0), s[pera]
    if len(d) % 2:
        # μπήκε πριν από την άκρη και βγαίνει μετά: η άκρη του κουφώματος είναι ήδη μέσα στο στερεό. Αλλιώς λείπει όψη
        # (ανοιχτό πλέγμα): το στερεό μετρά από την πρώτη όψη που βρίσκεται, ώστε να μην κρύβει το κενό μπροστά του
        d = np.r_[0.0, d] if s[0] > 0 and prin % 2 else np.r_[d, np.inf]
    return [(float(a), float(b)) for a, b in d.reshape(-1, 2)]


def _keno(diastimata: list[tuple[float, float]], elaxisto: float) -> float:
    """Πόσο κενό περνά η ακτίνα ως το πρώτο στερεό με πάχος ≥ `elaxisto`. Λεπτή λωρίδα με κενό πίσω της δεν κλείνει το
    άνοιγμα. Αν δεν υπάρχει τέτοιο στερεό μετρά το πρώτο που βρίσκει· άπειρο χωρίς στερεό."""
    enomena: list[list[float]] = []
    for a, b in sorted(diastimata):
        if enomena and a - enomena[-1][1] <= SYNEXEIA_M:
            enomena[-1][1] = max(enomena[-1][1], b)
        else:
            enomena.append([a, b])
    keno = thesi = 0.0
    for a, b in enomena:
        keno += a - thesi
        if b - a >= elaxisto:
            return keno
        thesi = b
    return enomena[0][0] if enomena else np.inf


def kena(
    k: Koufoma,
    stereo: list[tuple[bool, NDArray[np.float64]]],
    *,
    vima: float = VIMA_M,
    mexri: float = MEXRI_M,
    elaxisto_gemisma: float = ELAXISTO_GEMISMA_M,
) -> dict[str, float | None]:
    """Μέτρα κενού από κάθε πλευρά του κουφώματος ως το πρώτο γέμισμα (διάμεσος των θέσεων κατά μήκος).

    Γέμισμα = στερεό με πάχος ≥ `elaxisto_gemisma` προς τα έξω. None σε πλευρά χωρίς στερεό ως το `mexri`.
    `stereo`: (μετρά μόνο κάτω από το κούφωμα;, τρίγωνα στο πλαίσιο του κουφώματος)."""
    n, z, u = k.axones()
    vathi = k.lo[n] + (k.hi[n] - k.lo[n]) * np.array(VATHI)
    ap: dict[str, float | None] = {}
    for plevra, kata, allos, fora in (
        ("pano", z, u, 1),
        ("kato", z, u, -1),
        ("dexia", u, z, 1),
        ("aristera", u, z, -1),
    ):
        m = max(3, int((k.hi[allos] - k.lo[allos]) / vima))
        theseis = k.lo[allos] + (k.hi[allos] - k.lo[allos]) * (np.arange(m) + 0.5) / m + 1.7e-4
        simeia = np.array([(x, y) for y in vathi for x in theseis])
        akri = float((k.hi if fora > 0 else k.lo)[kata])
        mesa: list[list[tuple[float, float]]] = [[] for _ in simeia]
        for mono_kato, t in stereo:  # ένα ένα: δύο στερεά που αγγίζονται ή τέμνονται δεν μπερδεύουν το μέσα / έξω
            if not mono_kato or plevra == "kato":
                tr = t[:, :, [allos, n, kata]]
                exo = _exo(tr)
                for i, (w, s) in enumerate(diadromes(tr, simeia)):
                    mesa[i] += _diastimata((w, s * exo), akri, fora)
        d = np.array([_keno(x, elaxisto_gemisma) for x in mesa])
        # το κούφωμα συχνά προεξέχει από τον τοίχο: αρκεί στερεό σε ένα από τα βάθη
        mesi = float(np.median(d.reshape(len(vathi), m).min(axis=0)))
        ap[plevra] = round(mesi, 3) if mesi <= mexri else None
    return ap


def _koino_pachos(k: Koufoma, q: Koufoma) -> float:
    """Πόσο από το πάχος του `k` κόβει το κουτί του `q` (αρνητικό: απέχει από αυτό)."""
    n, _, _ = k.axones()
    t = _se_plaisio(q.kouti().reshape(-1, 3), k.pin)[:, n]
    return float(min(t.max(), k.hi[n]) - max(t.min(), k.lo[n]))


def _stin_proektasi(k: Koufoma, q: Koufoma, akri_me_akri: float) -> bool:
    """Το ένα κόβει το πάχος του άλλου στην προέκτασή του. Σκέτη επαφή μετρά μόνο με τις άκρες σχεδόν ενωμένες."""
    pachos = max(_koino_pachos(k, q), _koino_pachos(q, k))
    return pachos >= GONIA_ANOXI_M or (pachos >= -GONIA_ANOXI_M and akri_me_akri <= GONIA_EPAFI_M)


def goniaka(k: Koufoma, alla: list[Koufoma], *, gonia: float = GONIA_M) -> dict[str, tuple[Koufoma, float]]:
    """Πλευρές του `k` που συναντούν άλλο κούφωμα σε γωνία: πλευρά → (το άλλο, μέτρα ως αυτό κατά μήκος του `k`).

    Γωνία = άλλη όψη (στροφή ≥ `GONIA_MOIRES`), άκρη με άκρη ως `gonia` στην κάτοψη, κοινό ύψος τουλάχιστον το μισό,
    και το ένα στην προέκταση του άλλου. Με κολόνα ανάμεσα (που λείπει)
    κανένα δεν είναι, άρα μένει λάθος."""
    n, _, u = k.axones()
    ap: dict[str, tuple[Koufoma, float]] = {}
    if n == 2:  # φεγγίτης: δεν έχει δεξιά και αριστερή άκρη σε όψη
        return ap
    for plevra, dexia in (("dexia", True), ("aristera", False)):
        ypopsifia = []
        for q in alla:
            m, _, _ = q.axones()
            koino = min(k.b[2], q.b[2]) - max(k.a[2], q.a[2])
            if q is k or m == 2 or koino < 0.5 * (k.b[2] - k.a[2]):
                continue
            x, y = k.pin[n, :3], q.pin[m, :3]
            if abs(float(x @ y)) > np.cos(np.radians(GONIA_MOIRES)) * float(np.linalg.norm(x) * np.linalg.norm(y)):
                continue
            d = min(
                float(np.linalg.norm(k.akri(dexia)[:, None] - q.akri(p)[None], axis=2).min()) for p in (True, False)
            )
            if d <= gonia and _stin_proektasi(k, q, d):
                t = _se_plaisio(q.kouti().reshape(-1, 3), k.pin)[:, u]
                os_ekei = float((t.min() - k.hi[u]) if dexia else (k.lo[u] - t.max()))
                ypopsifia.append((d, str(q.e.GlobalId), q, max(0.0, os_ekei)))
        if ypopsifia:
            _, _, q, os_ekei = min(ypopsifia, key=lambda i: i[:2])
            ap[plevra] = (q, os_ekei)
    return ap


def koufomata_se_toixous(
    f: Any,
    *,
    esoxi: float = ESOXI_M,
    vima: float = VIMA_M,
    elaxisto: float = ORIO_MERIKIS,
    anoxi_kenou: float = ANOXI_KENOU_M,
    gonia: float = GONIA_M,
    nimata: int | None = None,
) -> dict[str, Any]:
    """`koufomata`: πλήθος με σώμα · `zevgi`: κούφωμα–τοίχος με κάλυψη ≥ `elaxisto` · `keno`: κουφώματα με κενό γύρω
    τους · `goniaka`: κουφώματα με πλευρά που συναντά άλλο κούφωμα σε γωνία ·
    `anoixti`: κουφώματα χωρίς οπή με πλευρά χωρίς στερεό · `xoris_trigona`, `olo_opi`: δες `elegxos`."""
    kouf, xoris_trigona = koufomata(f, nimata)
    stereo = sorted({e.id(): e for c in GEMISMA_KATO for e in f.by_type(c)}.values(), key=lambda e: str(e.GlobalId))
    dika_tous = {m.id() for k in kouf for m in ue.get_decomposition(k.e)}
    stereo = [e for e in stereo if e.id() not in dika_tous]
    pl = plegmata(f, stereo, nimata=nimata)
    oria = {i: (v.min(axis=0), v.max(axis=0)) for i, (v, _) in pl.items()}
    adeia = [e for e in stereo if e.id() not in pl and exei_soma(e) and any(e.is_a(c) for c in KLASEIS)]
    # άδειο μόνο μετά την αφαίρεση των ανοιγμάτων = το σώμα υπάρχει, το κόβουν ολόκληρο οι οπές του
    akopa = plegmata(f, adeia, nimata=nimata, xoris_anoigmata=True)
    xoris_trigona += [e for e in adeia if e.id() not in akopa]
    zevgi, me_keno, anoixti, se_gonia = [], [], [], []
    for k in kouf:
        gyro = []
        for t in stereo:
            if t.id() not in oria or not k.konta(oria[t.id()], MEXRI_M):
                continue
            tr = _se_plaisio(pl[t.id()][0], k.pin)[pl[t.id()][1]]
            gyro.append((not any(t.is_a(c) for c in GEMISMA), tr))
            if not t.is_a("IfcWall") or not k.konta(oria[t.id()], KONTA_M):
                continue
            r = kalypsi(k.v, tr, esoxi=esoxi, vima=vima)
            if r is None or r["kalypsi"] < elaxisto:
                continue
            dikes = {o.id() for o in k.opes} & {x.RelatedOpeningElement.id() for x in t.HasOpenings or []}
            zevgi.append(
                {**_kartela(k.e), "toixos": {"gid": t.GlobalId, "onoma": t.Name}, "opi_ston_toixo": bool(dikes), **r}
            )
        for q in kouf:  # διπλανό κούφωμα στο ίδιο άνοιγμα κλείνει την πλευρά, όπως ένας τοίχος
            if q is not k and k.konta((q.a, q.b), MEXRI_M):
                gyro.append((False, _se_plaisio(q.kouti().reshape(-1, 3), k.pin).reshape(-1, 3, 3)))
        d = kena(k, gyro, vima=vima)
        # στη γωνία χωρίς κολόνα την πλευρά την κλείνει το άλλο κούφωμα, εκτός αν βρέθηκε στερεό πιο κοντά από αυτό
        sti_gonia = {
            p: q
            for p, (q, os_ekei) in goniaka(k, kouf, gonia=gonia).items()
            if (x := d[p]) is None or (x > anoxi_kenou and os_ekei <= x + 1e-3)
        }
        if sti_gonia:
            alla = {p: {"gid": q.e.GlobalId, "onoma": q.e.Name} for p, q in sti_gonia.items()}
            se_gonia.append({**_kartela(k.e), "kena_m": d, "gonia": alla})
        ypoloipa = [x for p, x in d.items() if p not in sti_gonia]
        # στην οπή τοίχου κάτι πρέπει να κλείνει κάθε πλευρά· χωρίς οπή το κούφωμα μπορεί να στέκει στο ανοιχτό
        if any(x > anoxi_kenou if x is not None else k.opes for x in ypoloipa):
            me_keno.append({**_kartela(k.e), "kena_m": d})
        elif None in ypoloipa:
            anoixti.append({**_kartela(k.e), "kena_m": d})
    return {
        "koufomata": len(kouf) + sum(any(e.is_a(c) for c in ("IfcDoor", "IfcWindow")) for e in xoris_trigona),
        "zevgi": zevgi,
        "keno": me_keno,
        "anoixti": anoixti,
        "goniaka": se_gonia,
        "xoris_trigona": [_kartela(e) for e in sorted(xoris_trigona, key=lambda e: str(e.GlobalId))],
        "olo_opi": [_kartela(e) for e in adeia if e.id() in akopa],
    }


def opes_se_gonea(f: Any) -> list[dict[str, Any]]:
    """Οπές δηλωμένες σε στοιχείο χωρίς δικό του σώμα, που το σώμα του είναι στα κομμάτια του.

    Κατά το IFC η οπή ισχύει για όλα τα κομμάτια, αλλά όσα προγράμματα διαβάζουν μόνο τις οπές του κάθε κομματιού
    βλέπουν συμπαγή τοίχο.
    """
    ap = []
    for r in f.by_type("IfcRelVoidsElement"):
        e = r.RelatingBuildingElement
        if any(
            q.RepresentationIdentifier in SOMATA for q in (e.Representation.Representations if e.Representation else ())
        ):
            continue
        gemizei = [x.RelatedBuildingElement for x in r.RelatedOpeningElement.HasFillings or []]
        ap.append({**_kartela(e), "opi": r.RelatedOpeningElement.GlobalId, "koufomata": [k.Name for k in gemizei]})
    return sorted(ap, key=lambda x: (str(x["onoma"]), str(x["opi"])))


def _kartela(e: Any) -> dict[str, Any]:
    o = orofos_tou(e)
    return {"gid": e.GlobalId, "ifc": e.is_a(), "onoma": e.Name, "orofos": None if o is None else o.Name}


def elegxos(
    ifc: Path,
    *,
    klaseis: tuple[str, ...] = KLASEIS,
    esoxi: float = ESOXI_M,
    vima: float = VIMA_M,
    orio: float = ORIO_KALYPSIS,
    orio_merikis: float = ORIO_MERIKIS,
    anoxi_kenou: float = ANOXI_KENOU_M,
    gonia: float = GONIA_M,
    nimata: int | None = None,
) -> dict[str, Any]:
    """Οι πέντε κανόνες σε ένα IFC· dict έτοιμο για JSON. `lathi` = ευρήματα που κάνουν τον έλεγχο να αποτύχει."""
    if not klaseis:
        raise ValueError("η λίστα κλάσεων δεν μπορεί να είναι κενή")
    if esoxi < 0 or vima <= 0 or anoxi_kenou < 0 or gonia < 0 or not 0 < orio_merikis <= orio <= 1:
        raise ValueError(
            "θέλει εσοχή ≥ 0, βήμα > 0, ανοχή κενού ≥ 0, γωνία ≥ 0 και 0 < όριο μερικής κάλυψης ≤ όριο κάλυψης ≤ 1"
        )
    arxeio = anoikse(Path(ifc)).kyrio
    f = arxeio.model
    ola, adeia, xoris = domi(f, klaseis)
    if not ola:
        raise ValueError(f"κανένα στοιχείο των κλάσεων {', '.join(klaseis)}, το IFC είναι άδειο ή κομμένο: {ifc}")
    k = koufomata_se_toixous(
        f, esoxi=esoxi, vima=vima, elaxisto=orio_merikis, anoxi_kenou=anoxi_kenou, gonia=gonia, nimata=nimata
    )
    symtagi = [z for z in k["zevgi"] if z["kalypsi"] >= orio]
    plithos: dict[str, int] = {}
    for e in ola:
        plithos[e.is_a()] = plithos.get(e.is_a(), 0) + 1
    return {
        "v": 1,
        "pigi_ifc": arxeio.proelefsi,
        "parametroi": {
            "klaseis": list(klaseis),
            "esoxi_m": esoxi,
            "vima_m": vima,
            "orio": orio,
            "orio_merikis": orio_merikis,
            "anoxi_kenou_m": anoxi_kenou,
            "gonia_m": gonia,
        },
        "stoixeia": dict(sorted(plithos.items())),
        "koufomata": k["koufomata"],
        "lathi": sum(map(len, (adeia, xoris, symtagi, k["keno"], k["xoris_trigona"]))),
        "xoris_soma": [_kartela(e) for e in adeia],
        "xoris_orofo": [_kartela(e) for e in xoris],
        "koufoma_se_symtagi": symtagi,
        "keno_gyro_apo_koufoma": k["keno"],
        "soma_xoris_trigona": k["xoris_trigona"],
        "soma_olo_opi": k["olo_opi"],
        "koufoma_se_anoixto": k["anoixti"],
        "koufoma_se_gonia": k["goniaka"],
        "opi_mono_ston_gonea": opes_se_gonea(f),
        "koufoma_meriki_kalypsi": [z for z in k["zevgi"] if z["kalypsi"] < orio],
    }
