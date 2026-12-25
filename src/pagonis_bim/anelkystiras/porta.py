# mypy: disallow-untyped-calls=False
"""Παραμετρική πόρτα ορόφου ανελκυστήρα (ΑΝΕΛ-ΠΟΡΤΑ-01, #508): τύπος, φύλλα, φορά, έλεγχος χώρου, νέο IFC.

**Τύποι** (``TYPOI``): τηλεσκοπική (2 ή 3 φύλλα, όλα προς την ίδια πλευρά), κεντρικού ανοίγματος (2 ή 4, μισά προς
κάθε πλευρά) και ανοιγόμενη (1 φύλλο). **Φορά** (όχι στην κεντρική): ``aristera`` / ``dexia`` όπως κοιτάμε **από τον
όροφο προς τον θάλαμο**· στην τηλεσκοπική είναι η πλευρά όπου μαζεύονται τα φύλλα, στην ανοιγόμενη η πλευρά των
μεντεσέδων.

**Τοπικό πλαίσιο** (mm): ``u`` κατά μήκος του τοίχου, θετικό προς τα δεξιά όπως κοιτάμε από τον όροφο, με 0 στο κέντρο
του καθαρού ανοίγματος· ``v`` κάθετα στον τοίχο, θετικό μέσα στο φρεάτιο, με 0 στην παρειά του τοίχου προς το
φρεάτιο· ``z`` από την κάτω πλευρά της θύρας. Σύρουσα πόρτα: φύλλα στο φρεάτιο (``v > 0``), το καθένα σε δικό του
επίπεδο (το αργότερο πιο κοντά στον τοίχο), με κενό ``keno_epipedon`` ανάμεσα. Ανοιγόμενη: φύλλο στην πλευρά του
ορόφου (``v < −πάχος τοίχου``), ανοίγει προς το πλατύσκαλο.

**Κίνηση**: στην τηλεσκοπική n φύλλων το φύλλο k (1 = το γρηγορότερο, στην άκρη που κλείνει) διανύει
(n − k + 1)·A/n· έτσι οι διαδρομές είναι 1:2 με 2 φύλλα και 1:2:3 με 3 και όλα φτάνουν μαζί στη στοίβα δίπλα στο
άνοιγμα. Κάθε φύλλο έχει πλάτος A/n + e: επικαλύπτει το επόμενο κατά e και το τελευταίο μπαίνει e πίσω από την
παρειά της πλευράς συσσώρευσης. Η κεντρική είναι δύο τηλεσκοπικές των n/2 φύλλων με άνοιγμα A/2 η καθεμία.

**Έλεγχος χώρου**: η σύρουσα θέλει δίπλα στο άνοιγμα, μέσα στο φρεάτιο, A/n + e + c (c = κενό ως τον πλάγιο τοίχο)
στην πλευρά συσσώρευσης (στην κεντρική και στις δύο). Η ανοιγόμενη θέλει πλατύσκαλο τουλάχιστον g + t + w + c.
Ό,τι λείπει γίνεται εύρημα με τα mm και τους τύπους που χωρούν. ``megisto_anoigma``: το μέγιστο καθαρό άνοιγμα κάθε
τύπου για ελεύθερο πλάτος F (από πλάγιο σε πλάγιο τοίχο του φρεατίου), με την πόρτα στο κέντρο ή μετατοπισμένη
(παρειά τουλάχιστον j στην πλευρά που δεν μαζεύει φύλλα).

**IFC** (μόνο νέο αρχείο· το IFC του έργου μόνο διαβάζεται): η ``IfcDoor`` κρατά το GlobalId της· παίρνει
``OperationType`` του IFC 4.3, ``OverallWidth`` / ``OverallHeight``, ``ObjectPlacement`` με +Y προς τον όροφο (η φορά
ανοίγματος του IFC) και ``PAG_PortaAnelkystira`` με τον τύπο και τις τιμές που χρησιμοποιήθηκαν. Το IFC 4.3 δεν έχει
τιμή για την τηλεσκοπική: γράφεται ``SLIDING_TO_LEFT`` / ``SLIDING_TO_RIGHT`` (το πιο κοντινό τυποποιημένο, περνά το
A01 του ``ids/ARTHROSEIS.ids``) και η λέξη «ΤΗΛΕΣΚΟΠΙΚΗ» στο ``PAG_PortaAnelkystira.Typos``. Το IFC κοιτά κατά +Y
(από το φρεάτιο προς τον όροφο), δηλαδή ανάποδα από τη δική μας φορά: «αριστερά» γίνεται ``…_RIGHT``. Κάθε φύλλο
είναι ``IfcMember`` «ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_ΑΝΕΛΚΥΣΤΗΡΑ_k» στο aggregate της πόρτας (η παλιά γεωμετρία της πόρτας φεύγει,
αλλιώς τα φύλλα θα ήταν μέσα της), με ``Pset_DoorPanelProperties`` και ``PAGONIS_Arthrosi`` (PRISMATIC ή REVOLUTE,
κοινό ``Mode``, ``ParentGlobalId`` = η πόρτα): μία κοινή εντολή ανοίγματος, κάθε φύλλο με τη δική του διαδρομή.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import asdict, dataclass, field, replace
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.util.element
import ifcopenshell.util.unit
import numpy as np
from numpy.typing import NDArray

from .. import arthrosi_koina as ak
from ..dedomena3d.stathmes import orofos_tou
from ..glb_arthroseis.arthroseis import moires_ana_monada
from ..ifc_koina import guid_apo
from ..plegma import plegmata
from .freatio import EMPODIA, PSET_PORTAS, TRIGONA_KOUTIOU, Skini, _onoma, _pleura, xoris_geometria

PSET = PSET_PORTAS
PSET_FYLLOU = "Pset_DoorPanelProperties"
PROTHEMA_FYLLOU = "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_ΑΝΕΛΚΥΣΤΗΡΑ"  # ταιριάζει στο FYLLO του glb-arthroseis
PROTHEMA_THALAMOU = "Θάλαμος · πόρτα"  # η πόρτα του θαλάμου της anelkystiras-thalamos
PROTHEMA_MERON_THALAMOU = "Θάλαμος"  # όλα τα μέρη του θαλάμου της anelkystiras-thalamos (για τον έλεγχο βάθους)
TYPOI: dict[str, tuple[int, ...]] = {"tileskopiki": (2, 3), "kentriki": (2, 4), "anoigomeni": (1,)}
ONOMATA_TYPON = {"tileskopiki": "ΤΗΛΕΣΚΟΠΙΚΗ", "kentriki": "ΚΕΝΤΡΙΚΟΥ ΑΝΟΙΓΜΑΤΟΣ", "anoigomeni": "ΑΝΟΙΓΟΜΕΝΗ"}
FORES = {"aristera": -1, "dexia": +1}
EPSILON_MM = 1.0
_NS = uuid.UUID("5b0e7c3a-2f61-4d8e-9a47-1c6d0b3e8508")  # ΑΝΕΛ-ΠΟΡΤΑ-01: χώρος ονομάτων για τα GlobalId
_TRIGONA = TRIGONA_KOUTIOU


@dataclass(frozen=True)
class Epilogi:
    """Τύπος, φύλλα και φορά μιας πόρτας (μία για όλες τις στάσεις, με εξαίρεση ανά στάση)."""

    typos: str = "tileskopiki"
    fylla: int = 2
    fora: str | None = "aristera"

    def lathi(self) -> list[str]:
        if self.typos not in TYPOI:
            return [f"άγνωστος τύπος {self.typos!r}: {sorted(TYPOI)}"]
        lathi: list[str] = []
        if self.fylla not in TYPOI[self.typos]:
            lathi.append(f"{self.typos}: {self.fylla} φύλλα· επιτρέπονται {list(TYPOI[self.typos])}")
        if self.typos == "kentriki":
            if self.fora is not None:
                lathi.append("η κεντρική δεν έχει φορά")
        elif self.fora not in FORES:
            lathi.append(f"{self.typos}: φορά {self.fora!r}· θέλει {sorted(FORES)}")
        return lathi

    def keimeno(self) -> str:
        fora = "" if self.fora is None else f", {self.fora}"
        return f"{self.typos} {self.fylla}{fora}"


@dataclass(frozen=True)
class Diastaseis:
    """Μήκη σε mm και γωνία σε μοίρες (ΠΑΡ-01: προεπιλογές και πηγές στο ``parametroi.json``)."""

    pachos_fyllou_mm: float = 30.0
    keno_epipedon_mm: float = 10.0
    epikalypsi_mm: float = 25.0
    keno_plagio_mm: float = 10.0
    elaxisti_pareia_mm: float = 50.0
    gonia_deg: float = 90.0

    @classmethod
    def apo(cls, par: dict[str, Any]) -> Diastaseis:
        return cls(
            pachos_fyllou_mm=float(par["porta_pachos_fyllou_mm"]),
            keno_epipedon_mm=float(par["porta_keno_epipedon_mm"]),
            epikalypsi_mm=float(par["porta_epikalypsi_mm"]),
            keno_plagio_mm=float(par["porta_keno_plagio_mm"]),
            elaxisti_pareia_mm=float(par["porta_elaxisti_pareia_mm"]),
            gonia_deg=float(par["porta_gonia_anoigmatos_deg"]),
        )


@dataclass(frozen=True)
class Fyllo:
    """Ένα φύλλο στην κλειστή θέση (τοπικό πλαίσιο, mm). ``pleura`` −1/+1: προς τα πού ολισθαίνει (σύρουσα) ή πού
    είναι οι μεντεσέδες (ανοιγόμενη)· ``diadromi_mm`` > 0 μόνο στη σύρουσα, ``gonia_deg`` > 0 μόνο στην ανοιγόμενη."""

    ar: int
    pleura: int
    u0: float
    u1: float
    v0: float
    v1: float
    diadromi_mm: float = 0.0
    gonia_deg: float = 0.0

    @property
    def platos(self) -> float:
        return self.u1 - self.u0

    def gonies(self, r: float) -> list[tuple[float, float]]:
        """Οι 4 γωνίες της κάτοψης του φύλλου στη θέση ``r`` (0 κλειστό, 1 τελείως ανοιχτό)."""
        if self.gonia_deg:
            hu = self.u0 if self.pleura < 0 else self.u1
            hv = self.v0  # μεντεσέδες στην όψη προς τον όροφο
            th = self.pleura * math.radians(self.gonia_deg * r)  # προς −v (το πλατύσκαλο)
            c, s = math.cos(th), math.sin(th)
            return [
                (hu + c * (u - hu) - s * (v - hv), hv + s * (u - hu) + c * (v - hv))
                for u, v in ((self.u0, self.v0), (self.u1, self.v0), (self.u1, self.v1), (self.u0, self.v1))
            ]
        d = self.pleura * self.diadromi_mm * r
        return [(self.u0 + d, self.v0), (self.u1 + d, self.v0), (self.u1 + d, self.v1), (self.u0 + d, self.v1)]


def _syrousa(s_a: float, s_b: float, m: int, pleura: int, d: Diastaseis, ar0: int = 0) -> list[Fyllo]:
    """m φύλλα που κλείνουν το διάστημα [s_a, s_b] (συντεταγμένη s = pleura·u) και μαζεύονται πέρα από το s_b."""
    L = s_b - s_a
    w = L / m + d.epikalypsi_mm
    res: list[Fyllo] = []
    for k in range(1, m + 1):
        lo, hi = s_a + (k - 1) * L / m, s_a + k * L / m + d.epikalypsi_mm
        u0, u1 = sorted((pleura * lo, pleura * hi))
        v0 = d.keno_epipedon_mm + (m - k) * (d.pachos_fyllou_mm + d.keno_epipedon_mm)
        res.append(Fyllo(ar0 + k, pleura, u0, u1, v0, v0 + d.pachos_fyllou_mm, diadromi_mm=(m - k + 1) * L / m))
        assert abs((u1 - u0) - w) < 1e-6
    return res


def fylla(A: float, ep: Epilogi, d: Diastaseis, pachos_toixou_mm: float = 0.0) -> list[Fyllo]:
    """Τα φύλλα της πόρτας για καθαρό άνοιγμα ``A`` (mm), με τη σειρά κίνησης (1 = το γρηγορότερο)."""
    lathi = ep.lathi()
    if lathi:
        raise ValueError("; ".join(lathi))
    if ep.typos == "tileskopiki":
        return _syrousa(-A / 2, A / 2, ep.fylla, FORES[str(ep.fora)], d)
    if ep.typos == "kentriki":
        m = ep.fylla // 2
        return _syrousa(0.0, A / 2, m, -1, d) + _syrousa(0.0, A / 2, m, +1, d, ar0=m)
    v1 = -pachos_toixou_mm - d.keno_epipedon_mm
    e = d.epikalypsi_mm
    return [Fyllo(1, FORES[str(ep.fora)], -A / 2 - e, A / 2 + e, v1 - d.pachos_fyllou_mm, v1, gonia_deg=d.gonia_deg)]


@dataclass(frozen=True)
class Xoros:
    """Ο ελεύθερος χώρος γύρω από ένα άνοιγμα (mm): πλάγια μέσα στο φρεάτιο από τις παρειές του ανοίγματος ως τον
    πλάγιο τοίχο (``None`` = δεν μετρήθηκε / ανοιχτό) και πλατύσκαλο από την παρειά του τοίχου προς τον όροφο."""

    aristera: float | None
    dexia: float | None
    platyskalo: float | None


def apaitoumenos(A: float, ep: Epilogi, d: Diastaseis) -> dict[str, float]:
    """Ο χώρος που θέλει η πόρτα (mm): ``aristera`` / ``dexia`` δίπλα στο άνοιγμα μέσα στο φρεάτιο, ``platyskalo``
    μπροστά της και ``vathos`` (από την παρειά του τοίχου μέσα στο φρεάτιο, για τα επίπεδα των φύλλων)."""
    e, c, t, g = d.epikalypsi_mm, d.keno_plagio_mm, d.pachos_fyllou_mm, d.keno_epipedon_mm
    if ep.typos == "anoigomeni":
        return {"aristera": 0.0, "dexia": 0.0, "platyskalo": g + t + A + 2 * e + c, "vathos": 0.0}
    plevrika = A / ep.fylla + e + c
    m = ep.fylla // 2 if ep.typos == "kentriki" else ep.fylla
    vathos = m * (t + g)
    if ep.typos == "kentriki":
        return {"aristera": plevrika, "dexia": plevrika, "platyskalo": 0.0, "vathos": vathos}
    pl = "aristera" if FORES[str(ep.fora)] < 0 else "dexia"
    return {"aristera": 0.0, "dexia": 0.0, pl: plevrika, "platyskalo": 0.0, "vathos": vathos}


def elleimmata(A: float, ep: Epilogi, d: Diastaseis, x: Xoros) -> dict[str, float]:
    """Πόσα mm λείπουν ανά πλευρά (μόνο όσα > 0). Πλευρά που δεν μετρήθηκε (``None``) δεν δίνει έλλειμμα· την
    αναφέρει ο έλεγχος ως σημείωση."""
    thelei = apaitoumenos(A, ep, d)
    res: dict[str, float] = {}
    for pl in ("aristera", "dexia", "platyskalo"):
        exei = getattr(x, pl)
        if thelei[pl] > 0 and exei is not None and thelei[pl] > exei + 1e-6:
            res[pl] = round(thelei[pl] - exei, 1)
    return res


def oles_oi_epiloges() -> list[Epilogi]:
    """Κάθε συνδυασμός τύπου / φύλλων / φοράς (για τον πίνακα «ποιοι τύποι χωρούν»)."""
    res: list[Epilogi] = []
    for typos, plithi in TYPOI.items():
        for n in plithi:
            if typos == "kentriki":
                res.append(Epilogi(typos, n, None))
            else:
                res.extend(Epilogi(typos, n, fora) for fora in FORES)
    return res


def megisto_anoigma(F: float, ep: Epilogi, d: Diastaseis, metatopismeni: bool) -> float:
    """Μέγιστο καθαρό άνοιγμα (mm) για ελεύθερο πλάτος ``F`` ανάμεσα στους πλάγιους τοίχους του φρεατίου.

    Κέντρο: ίσος χώρος (F − A)/2 στις δύο πλευρές. Μετατοπισμένη: παρειά ``elaxisti_pareia`` στην πλευρά που δεν
    μαζεύει φύλλα, όλος ο υπόλοιπος χώρος στην άλλη (στην κεντρική και στην ανοιγόμενη δεν αλλάζει κάτι). Και στις
    δύο περιπτώσεις A ≤ F − 2j (παρειές).
    Η ανοιγόμενη δεν περιορίζεται από τα πλάγια (το πλατύσκαλο ελέγχεται χωριστά)."""
    e, c, j, n = d.epikalypsi_mm, d.keno_plagio_mm, d.elaxisti_pareia_mm, ep.fylla
    orio = F - 2 * j
    if ep.typos == "anoigomeni":
        A = orio
    elif ep.typos == "tileskopiki" and metatopismeni:
        A = n * (F - j - e - c) / (n + 1)  # A/n + e + c ≤ F − A − j
    else:
        A = n * (F - 2 * e - 2 * c) / (n + 2)  # A/n + e + c ≤ (F − A)/2
    return round(max(0.0, min(A, orio)), 1)


def pinakas(A: float, x: Xoros, d: Diastaseis) -> list[dict[str, Any]]:
    """Για κάθε τύπο: αν χωρά στο σημερινό άνοιγμα, πόσα λείπουν και το μέγιστο άνοιγμα (κέντρο / μετατοπισμένη)."""
    F = None if x.aristera is None or x.dexia is None else x.aristera + A + x.dexia
    res: list[dict[str, Any]] = []
    for ep in oles_oi_epiloges():
        el = elleimmata(A, ep, d, x)
        res.append(
            {
                "epilogi": ep.keimeno(),
                "xora": not el,
                "leipoun_mm": el,
                "thelei_mm": {k: round(v, 1) for k, v in apaitoumenos(A, ep, d).items()},
                "megisto_kentro_mm": None if F is None else megisto_anoigma(F, ep, d, False),
                "megisto_metatopismeni_mm": None if F is None else megisto_anoigma(F, ep, d, True),
            }
        )
    return res


# ---------------------------------------------------------------- μέτρηση στο IFC ----------------------------------


@dataclass
class Plaisio:
    """Το τοπικό πλαίσιο μιας στάσης σε συντεταγμένες κόσμου (mm)."""

    arxi: tuple[float, float, float]
    u: tuple[float, float, float]
    v: tuple[float, float, float]

    def kosmos(self, u: float, v: float, z: float) -> tuple[float, float, float]:
        o, eu, ev = np.asarray(self.arxi), np.asarray(self.u), np.asarray(self.v)
        p = o + u * eu + v * ev + np.array([0.0, 0.0, z])
        return float(p[0]), float(p[1]), float(p[2])


@dataclass
class StasiPortas:
    orofos: str
    porta: str
    globalid: str
    anoigma_mm: float
    ypsos_mm: float
    pachos_toixou_mm: float
    xoros: Xoros
    plaisio: Plaisio
    simeioseis: list[str] = field(default_factory=list)


def _apostasi(sk: Skini, p: tuple[float, float, float], kat: tuple[float, float, float]) -> float | None:
    """Ακτίνα από το ``p`` κατά μία κατεύθυνση αξόνων (π.χ. (0, −1, 0)): απόσταση ως το πρώτο εμπόδιο ή None."""
    ax = int(np.argmax(np.abs(kat)))
    r = sk.aktina(p, ax, 1 if kat[ax] > 0 else -1)
    return None if r is None else r[0]


def metrisi_stasis(
    sk: Skini,
    sk_portes: Skini,
    porta: Any,
    vathi_mm: list[float],
    orofos: str = "—",
    pleura: tuple[int, int] | None = None,
) -> StasiPortas:
    """Μέτρηση στη θύρα ``porta``: καθαρό άνοιγμα και ύψος του τοίχου (χωρίς τις πόρτες), πάχος τοίχου, πλάγιος
        χώρος μέσα στο φρεάτιο στα βάθη ``vathi_mm`` (το ελάχιστο σε τρία ύψη) και πλατύσκαλο. ``pleura`` = (άξονας,
    φορά προς το φρεάτιο)· χωρίς αυτήν, από τη θύρα (``freatio._pleura``). ValueError αν δεν μετριέται."""
    bb = sk_portes.bbox({_onoma(porta)})
    if bb is None:
        raise ValueError(f"η θύρα {_onoma(porta)} δεν έχει γεωμετρία")
    a, s = pleura if pleura is not None else _pleura(sk_portes, bb)
    b = 1 - a
    kentro = (bb[0] + bb[1]) / 2
    z0 = float(bb[0][2])
    h_portas = float(bb[1][2] - bb[0][2])
    zm = z0 + min(1000.0, h_portas / 2)
    ena = np.zeros(3)
    ena[a] = s
    us = -s if a == 0 else s  # «δεξιά» όπως κοιτάμε από τον όροφο προς το φρεάτιο (+s)
    eu = np.zeros(3)
    eu[b] = us
    simeioseis: list[str] = []

    def simeio(p: NDArray[np.float64]) -> tuple[float, float, float]:
        return float(p[0]), float(p[1]), float(p[2])

    # καθαρό άνοιγμα στο επίπεδο της θύρας, χωρίς τις πόρτες
    p = kentro.copy()
    p[2] = zm
    d_plus = _apostasi(sk, simeio(p), simeio(eu))
    d_minus = _apostasi(sk, simeio(p), simeio(-eu))
    if d_plus is None or d_minus is None:
        raise ValueError(f"{_onoma(porta)}: το άνοιγμα του τοίχου δεν κλείνει πλάγια (καμία παρειά)")
    A = d_plus + d_minus
    kentro_u = kentro + eu * (d_plus - d_minus) / 2
    # παρειά του τοίχου προς το φρεάτιο: ακτίνα προς τον όροφο από μέσα στο φρεάτιο, δίπλα στο άνοιγμα (στην παρειά)
    pareia = kentro_u + eu * (A / 2 + 10.0)
    pareia[2] = zm
    arxi_fr = pareia + ena * 300.0
    d_f = _apostasi(sk, simeio(arxi_fr), simeio(-ena))
    if d_f is None:
        raise ValueError(f"{_onoma(porta)}: δεν βρέθηκε ο τοίχος της θύρας δίπλα στο άνοιγμα")
    opsi = arxi_fr - ena * d_f  # σημείο της παρειάς του τοίχου προς το φρεάτιο
    d_t = _apostasi(sk, simeio(opsi - ena * EPSILON_MM), simeio(-ena))
    T = (d_t + EPSILON_MM) if d_t is not None else 0.0
    if d_t is None:
        simeioseis.append("το πάχος του τοίχου δεν μετρήθηκε (0)")
    arxi = kentro_u.copy()
    arxi[a] = opsi[a]
    arxi[2] = z0
    pl = Plaisio(simeio(arxi), simeio(eu), simeio(ena))
    # καθαρό ύψος του ανοίγματος: από την κάτω πλευρά της θύρας ως το πρέκι, στο μέσο του πάχους του τοίχου
    d_h = _apostasi(sk, pl.kosmos(0.0, -T / 2, EPSILON_MM), (0.0, 0.0, 1.0))
    if d_h is None:
        H = h_portas
        simeioseis.append("χωρίς πρέκι: ύψος από τη γεωμετρία της θύρας")
    else:
        H = d_h + EPSILON_MM
    # πλάγιος χώρος μέσα στο φρεάτιο: από τις παρειές του ανοίγματος ως τον πλάγιο τοίχο
    plagia: dict[int, float | None] = {}
    for plevra_s in (-1, +1):
        times: list[float] = []
        kat = simeio(eu * plevra_s)
        for v in vathi_mm:
            for z in (50.0, min(1000.0, H / 2), H - 50.0):
                d_s = _apostasi(sk, pl.kosmos(plevra_s * (A / 2 - EPSILON_MM), v, z), kat)
                if d_s is not None:
                    times.append(d_s - EPSILON_MM)
        plagia[plevra_s] = round(min(times), 1) if times else None
        if not times:
            simeioseis.append(f"ανοιχτό φρεάτιο {'αριστερά' if plevra_s < 0 else 'δεξιά'}: πλάγιος χώρος αμέτρητος")
    d_p = _apostasi(sk, pl.kosmos(0.0, -T - EPSILON_MM, min(1000.0, H / 2)), simeio(-ena))
    if d_p is None:
        simeioseis.append("ανοιχτό πλατύσκαλο: χωρίς εμπόδιο μπροστά στη θύρα")
    return StasiPortas(
        orofos=orofos,
        porta=_onoma(porta),
        globalid=str(porta.GlobalId),
        anoigma_mm=round(A, 1),
        ypsos_mm=round(H, 1),
        pachos_toixou_mm=round(T, 1),
        xoros=Xoros(plagia[-1], plagia[+1], None if d_p is None else round(d_p + EPSILON_MM, 1)),
        plaisio=pl,
        simeioseis=simeioseis,
    )


def vathi_elegxou(d: Diastaseis) -> list[float]:
    """Τα βάθη (mm από την παρειά του τοίχου) όπου μετριέται ο πλάγιος χώρος: το μέσο κάθε επιπέδου φύλλου για ως
    και 3 επίπεδα (η πιο βαθιά στοίβα όλων των τύπων)."""
    t, g = d.pachos_fyllou_mm, d.keno_epipedon_mm
    return [round(g + i * (t + g) + t / 2, 1) for i in range(max(max(v) for v in TYPOI.values()))]


# ---------------------------------------------------------------- εγγραφή στο IFC ----------------------------------


def tropos_ifc(ep: Epilogi) -> str:
    """``IfcDoorTypeOperationEnum`` του IFC 4.3. Το IFC κοιτά κατά +Y της πόρτας, από το φρεάτιο προς τον όροφο:
    ανάποδα από τη δική μας φορά, άρα «aristera» → ``…_RIGHT``."""
    if ep.typos == "kentriki":
        return "DOUBLE_DOOR_SLIDING"
    pl = "RIGHT" if FORES[str(ep.fora)] < 0 else "LEFT"
    return f"SLIDING_TO_{pl}" if ep.typos == "tileskopiki" else f"SINGLE_SWING_{pl}"


def _theseis_ifc(fy: list[Fyllo]) -> list[str]:
    """``PanelPosition`` κοιτώντας κατά +Y (αριστερά του IFC = +u): ένα φύλλο MIDDLE· αλλιώς τα άκρα LEFT / RIGHT
    και τα ενδιάμεσα MIDDLE, κατά το κέντρο της κλειστής θέσης."""
    if len(fy) == 1:
        return ["MIDDLE"]
    seira = sorted(range(len(fy)), key=lambda i: -(fy[i].u0 + fy[i].u1))
    res = ["MIDDLE"] * len(fy)
    res[seira[0]], res[seira[-1]] = "LEFT", "RIGHT"
    return res


def _soma(f: Any, ctx: Any, hi: tuple[float, float, float]) -> Any:
    v = [(x, y, z) for z in (0.0, hi[2]) for x, y in ((0.0, 0.0), (hi[0], 0.0), (hi[0], hi[1]), (0.0, hi[1]))]
    fs = f.create_entity(
        "IfcTriangulatedFaceSet",
        Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
        Closed=True,
        CoordIndex=[(a + 1, b + 1, c + 1) for a, b, c in _TRIGONA],
    )
    return f.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=ctx,
        RepresentationIdentifier="Body",
        RepresentationType="Tessellation",
        Items=[fs],
    )


def _plaisio_body(f: Any) -> Any:
    for c in f.by_type("IfcGeometricRepresentationSubContext"):
        if c.ContextIdentifier == "Body":
            return c
    for c in f.by_type("IfcGeometricRepresentationContext"):
        if c.ContextType == "Model":
            return c
    raise ValueError("το IFC δεν έχει πλαίσιο αναπαράστασης Model")


def _pinakas_metatopisis(pl: Plaisio, x: tuple[float, float, float], y: tuple[float, float, float], o: Any) -> Any:
    """4×4 σε m (κόσμος) για ``edit_object_placement`` (is_si): άξονες x, y, z = πάνω."""
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2] = x, y, (0.0, 0.0, 1.0)
    m[:3, 3] = np.asarray(o) / 1000.0
    return m


def _grapse_pset(f: Any, stoxos: Any, onoma: str, idiotites: dict[str, Any]) -> None:
    """Ενημέρωση ή νέο σύνολο· GlobalId από το GlobalId του στοιχείου (ίδια είσοδος → ίδιο IFC)."""
    yparxon = ifcopenshell.util.element.get_psets(stoxos).get(onoma)
    if yparxon is not None:
        pset = f.by_id(yparxon["id"])
    else:
        pset = ifcopenshell.api.pset.add_pset(f, product=stoxos, name=onoma)
        pset.GlobalId = guid_apo(_NS, stoxos.GlobalId, onoma)
        for rel in pset.DefinesOccurrence or ():
            rel.GlobalId = guid_apo(_NS, stoxos.GlobalId, onoma + "/rel")
    ifcopenshell.api.pset.edit_pset(f, pset=pset, properties=idiotites)


def _palia_fylla(porta: Any) -> list[Any]:
    return [
        e for e in ifcopenshell.util.element.get_parts(porta) or [] if str(e.Name or "").startswith(PROTHEMA_FYLLOU)
    ]


@dataclass
class Apotelesma:
    staseis: list[dict[str, Any]] = field(default_factory=list)
    evrimata: list[str] = field(default_factory=list)
    simeioseis: list[str] = field(default_factory=list)
    leipei_xoros: bool = False


def koryfes_thalamou(f: Any) -> NDArray[np.float64] | None:
    """Οι κορυφές (mm κόσμου) των μερών του θαλάμου (``PROTHEMA_MERON_THALAMOU``, από την anelkystiras-thalamos)·
    None αν το IFC δεν έχει θάλαμο με γεωμετρία."""
    meri = [
        e
        for t in ("IfcDoor", "IfcBuildingElementProxy")
        for e in f.by_type(t)
        if str(e.Name or "").startswith(PROTHEMA_MERON_THALAMOU)
    ]
    v = [x * 1000.0 for _k, (x, _t) in sorted(plegmata(f, meri).items())] if meri else []
    return np.concatenate(v) if v else None


def apostasi_thalamou(pl: Plaisio, koryfes: NDArray[np.float64]) -> float:
    """Απόσταση (mm) από την παρειά του τοίχου της θύρας ως το πλησιέστερο σημείο του θαλάμου, κάθετα στον τοίχο."""
    return round(float(((koryfes - np.asarray(pl.arxi)) @ np.asarray(pl.v)).min()), 1)


def grapse_portes(
    f: Any,
    staseis: list[tuple[StasiPortas, Epilogi, bool]],
    d: Diastaseis,
    mode: str,
    anoigma_mm: float | None = None,
    ypsos_mm: float | None = None,
) -> Apotelesma:
    """Γράφει σε κάθε θύρα (στο ``f``, που είναι ήδη αντίγραφο) τον τύπο της· επιστρέφει ανά στάση τι γράφτηκε και τα
    ευρήματα χώρου. ``anoigma_mm`` / ``ypsos_mm`` = ίδιες για όλες τις στάσεις, αλλιώς από τη μέτρηση."""
    k = 1.0 / (ifcopenshell.util.unit.calculate_unit_scale(f) * 1000.0)  # mm → μονάδα του αρχείου
    g_mon = moires_ana_monada(f)
    ctx = _plaisio_body(f)
    res = Apotelesma()
    thalamos = koryfes_thalamou(f)
    if thalamos is None:
        res.simeioseis.append("βάθος των φύλλων ως τον θάλαμο: δεν ελέγχθηκε (κανένας θάλαμος στο IFC)")
    for st, ep, eksairesi in staseis:
        porta = f.by_guid(st.globalid)
        A = float(anoigma_mm) if anoigma_mm is not None else st.anoigma_mm
        H = float(ypsos_mm) if ypsos_mm is not None else st.ypsos_mm
        fy = fylla(A, ep, d, st.pachos_toixou_mm)
        el = elleimmata(A, ep, d, st.xoros)
        for thesi_el, mm in el.items():
            res.evrimata.append(
                f"{st.orofos} ({st.porta}): {ep.keimeno()} — λείπουν {mm:.0f} mm ({thesi_el}); χωρούν: "
                + (", ".join(r["epilogi"] for r in pinakas(A, st.xoros, d) if r["xora"]) or "κανένας τύπος")
            )
        res.leipei_xoros |= bool(el)
        # βάθος των φύλλων μέσα στο φρεάτιο: ως τον θάλαμο, όταν υπάρχει στο IFC
        vathos: dict[str, float | None] = {"thelei": round(apaitoumenos(A, ep, d)["vathos"], 1), "ews_thalamo": None}
        if thalamos is not None:
            vathos["ews_thalamo"] = apostasi_thalamou(st.plaisio, thalamos)
            if vathos["thelei"] > vathos["ews_thalamo"] + 1e-6:  # type: ignore[operator]
                res.evrimata.append(
                    f"{st.orofos} ({st.porta}): {ep.keimeno()} — τα φύλλα θέλουν βάθος {vathos['thelei']:.0f} mm, "
                    f"ως τον θάλαμο υπάρχουν {vathos['ews_thalamo']:.0f} mm"
                )
                res.leipei_xoros = True
        # η παλιά γεωμετρία της πόρτας και τα φύλλα προηγούμενης εκτέλεσης φεύγουν (τα νέα φύλλα θα ήταν μέσα τους)
        for e in _palia_fylla(porta):
            ifcopenshell.api.root.remove_product(f, product=e)
        if porta.Representation is not None:
            for rep in list(porta.Representation.Representations):
                ifcopenshell.api.geometry.unassign_representation(f, product=porta, representation=rep)
                ifcopenshell.api.geometry.remove_representation(f, representation=rep)
        pl = st.plaisio
        x_porta = tuple(-c for c in pl.u)
        y_porta = tuple(-c for c in pl.v)  # +Y = προς τον όροφο (φορά ανοίγματος του IFC)
        ifcopenshell.api.geometry.edit_object_placement(
            f,
            product=porta,
            matrix=_pinakas_metatopisis(pl, x_porta, y_porta, pl.arxi),  # type: ignore[arg-type]
        )
        porta.OperationType = tropos_ifc(ep)
        porta.OverallWidth, porta.OverallHeight = A * k, H * k
        _grapse_pset(
            f,
            porta,
            PSET,
            {
                "Typos": ONOMATA_TYPON[ep.typos],
                "Fylla": ep.fylla,
                "Fora": "" if ep.fora is None else ep.fora.upper(),
                "ForaApo": "κοιτώντας από τον όροφο προς τον θάλαμο",
                "KatharoAnoigma_mm": round(A, 1),
                "KatharoYpsos_mm": round(H, 1),
                "PachosToixou_mm": round(st.pachos_toixou_mm, 1),
                "PachosFyllou_mm": d.pachos_fyllou_mm,
                "KenoEpipedon_mm": d.keno_epipedon_mm,
                "Epikalypsi_mm": d.epikalypsi_mm,
                "KenoPlagio_mm": d.keno_plagio_mm,
                "GoniaAnoigmatos_deg": d.gonia_deg if ep.typos == "anoigomeni" else 0.0,
                "EksairesiStasis": eksairesi,
                "Pigi": "parametroi.json του pagonis_bim.anelkystiras (ΠΑΡ-01)· τιμές χωρίς πηγή",
            },
        )
        meli = []
        theseis = _theseis_ifc(fy)
        for x, thesi in zip(fy, theseis, strict=True):
            e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcMember", name=f"{PROTHEMA_FYLLOU}_{x.ar}")
            e.GlobalId = guid_apo(_NS, porta.GlobalId, f"fyllo/{x.ar}")
            rep = _soma(f, ctx, (x.platos * k, (x.v1 - x.v0) * k, H * k))
            ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
            ifcopenshell.api.geometry.edit_object_placement(
                f, product=e, matrix=_pinakas_metatopisis(pl, pl.u, pl.v, pl.kosmos(x.u0, x.v0, 0.0))
            )
            if x.gonia_deg:
                idiotites = [
                    ak.mia(f, "JointType", "REVOLUTE", "IfcLabel"),
                    _triada(f, "AxisLocation", (0.0 if x.pleura < 0 else x.platos * k, 0.0, 0.0)),
                    _triada(f, "AxisDirection", (0.0, 0.0, float(x.pleura))),
                    ak.mia(f, "LowerLimit", 0.0, "IfcPlaneAngleMeasure"),
                    ak.mia(f, "UpperLimit", x.gonia_deg / g_mon, "IfcPlaneAngleMeasure"),
                ]
            else:
                idiotites = [
                    ak.mia(f, "JointType", "PRISMATIC", "IfcLabel"),
                    _triada(f, "AxisLocation", (0.0, 0.0, 0.0)),
                    _triada(f, "AxisDirection", (float(x.pleura), 0.0, 0.0)),
                    ak.mia(f, "LowerLimit", 0.0, "IfcLengthMeasure"),
                    ak.mia(f, "UpperLimit", x.diadromi_mm * k, "IfcLengthMeasure"),
                ]
            idiotites += [
                ak.mia(f, "DefaultValue", 0.0, "IfcNormalisedRatioMeasure"),
                ak.mia(f, "Mode", mode, "IfcLabel"),
                ak.mia(f, "ParentGlobalId", porta.GlobalId, "IfcIdentifier"),
            ]
            ak.grapse_arthrosi(f, _NS, e, idiotites)
            _grapse_pset(
                f,
                e,
                PSET_FYLLOU,
                {
                    "PanelOperation": ["SWINGING" if x.gonia_deg else "SLIDING"],
                    "PanelPosition": [thesi],
                    "PanelWidth": round(min(1.0, x.platos / A), 6),
                    "PanelDepth": (x.v1 - x.v0) * k,
                },
            )
            meli.append(e)
        _syndese(f, meli, porta)
        res.staseis.append(
            {
                "orofos": st.orofos,
                "porta": st.porta,
                "globalid": st.globalid,
                "epilogi": ep.keimeno(),
                "eksairesi": eksairesi,
                "OperationType": porta.OperationType,
                "anoigma_mm": round(A, 1),
                "ypsos_mm": round(H, 1),
                "fylla": [
                    {"ar": x.ar, **{c: round(getattr(x, c), 1) for c in ("u0", "u1", "v0", "v1", "diadromi_mm")}}
                    for x in fy
                ],
                "xoros": asdict(st.xoros),
                "leipoun_mm": el,
                "vathos_mm": vathos,
            }
        )
    return res


def _syndese(f: Any, meri: list[Any], porta: Any) -> None:
    """IfcRelAggregates πόρτα → φύλλα· νέα σχέση παίρνει ντετερμινιστικό GlobalId (όπως στο rola_parametriko)."""
    prin = {x.id() for x in getattr(porta, "IsDecomposedBy", None) or []}
    rel = ifcopenshell.api.aggregate.assign_object(f, products=meri, relating_object=porta)
    if rel is not None and rel.id() not in prin:
        rel.GlobalId = guid_apo(_NS, porta.GlobalId, "rel")


def _triada(f: Any, onoma: str, v: tuple[float, float, float]) -> Any:
    return f.create_entity(
        "IfcPropertyListValue", Name=onoma, ListValues=[f.create_entity("IfcReal", float(x) + 0.0) for x in v]
    )


def simfonia_thalamou(f: Any, staseis: list[dict[str, Any]], porta_leitourgia: str) -> list[str]:
    """Ίδιος τρόπος λειτουργίας και άνοιγμα θαλάμου και ορόφου. Θάλαμος = ``IfcDoor`` με όνομα «Θάλαμος…» στο ίδιο
    IFC· αν δεν υπάρχει, ο τρόπος του θαλάμου είναι η παράμετρος ``porta_leitourgia`` (χωρίς έλεγχο ανοίγματος)."""
    k = ifcopenshell.util.unit.calculate_unit_scale(f) * 1000.0
    thalamoi = [d for d in f.by_type("IfcDoor") if str(d.Name or "").startswith(PROTHEMA_THALAMOU)]
    stoxoi = [(str(d.OperationType), None if d.OverallWidth is None else float(d.OverallWidth) * k) for d in thalamoi]
    if not stoxoi:
        stoxoi = [(porta_leitourgia, None)]
    ev: list[str] = []
    for st in staseis:
        for op, platos in stoxoi:
            if op != st["OperationType"]:
                ev.append(f"{st['orofos']}: πόρτα ορόφου {st['OperationType']}, θαλάμου {op}: διαφορετικός τύπος")
            if platos is not None and abs(platos - st["anoigma_mm"]) > EPSILON_MM:
                ev.append(f"{st['orofos']}: άνοιγμα ορόφου {st['anoigma_mm']:.0f} mm, θαλάμου {platos:.0f} mm")
    return ev


def epilogi_stasis(geniki: Epilogi, eksaireseis: dict[str, Epilogi], st: StasiPortas) -> tuple[Epilogi, bool]:
    """Η επιλογή μιας στάσης: εξαίρεση κατά όροφο ή όνομα θύρας, αλλιώς η γενική."""
    for kleidi in (st.orofos, st.porta):
        if kleidi in eksaireseis:
            return eksaireseis[kleidi], True
    return geniki, False


def anagnosi_eksairesis(keimeno: str, geniki: Epilogi) -> tuple[str, Epilogi]:
    """«ΣΤΑΣΗ=τύπος[:φύλλα[:φορά]]» → (στάση, επιλογή). Ό,τι λείπει από τη γενική (φύλλα: η πρώτη επιτρεπτή τιμή
    αν ο τύπος αλλάζει· φορά: κανένα στην κεντρική)."""
    if "=" not in keimeno:
        raise ValueError(f"εξαίρεση {keimeno!r}: θέλει ΣΤΑΣΗ=τύπος[:φύλλα[:φορά]]")
    stasi, timi = keimeno.split("=", 1)
    meri = timi.split(":")
    typos = meri[0]
    if typos not in TYPOI:
        raise ValueError(f"εξαίρεση {keimeno!r}: άγνωστος τύπος {typos!r}")
    n = int(meri[1]) if len(meri) > 1 and meri[1] else (geniki.fylla if typos == geniki.typos else TYPOI[typos][0])
    fora = meri[2] if len(meri) > 2 and meri[2] else (None if typos == "kentriki" else geniki.fora or "aristera")
    ep = Epilogi(typos, n, fora)
    lathi = ep.lathi()
    if lathi:
        raise ValueError(f"εξαίρεση {keimeno!r}: " + "; ".join(lathi))
    return stasi, ep


def metrisi_portes(f: Any, prothema_portas: str, d: Diastaseis, evrimata: list[str] | None = None) -> list[StasiPortas]:
    """Μέτρηση σε κάθε θύρα ορόφου (όνομα με ``prothema_portas``), ταξινομημένες κατά στάθμη. Η γεωμετρία μιας θύρας
    είναι του ``freatio.Skini`` (σώμα, αλλιώς θέση πόρτας ανελκυστήρα, αλλιώς μέρη). Θύρα χωρίς καμία γεωμετρία δεν
    μετριέται: εύρημα με όροφο και όνομα στο ``evrimata``· ValueError αν καμία δεν έχει γεωμετρία."""
    sk = Skini(f, tuple(c for c in EMPODIA if c != "IfcDoor"))
    sk_portes = Skini(f, EMPODIA)
    portes = sorted(
        (d_ for d_ in f.by_type("IfcDoor") if str(d_.Name or "").startswith(prothema_portas)),
        key=lambda x: str(x.GlobalId),
    )
    if not portes:
        raise ValueError(f"καμία θύρα ορόφου με πρόθεμα {prothema_portas!r}")
    vathi = vathi_elegxou(d)
    me_bb = [(sk_portes.bbox({_onoma(p)}), p) for p in portes]
    xoris = [xoris_geometria(p) for bb, p in me_bb if bb is None]
    me_bb = [(bb, p) for bb, p in me_bb if bb is not None]
    if not me_bb:
        raise ValueError("οι θύρες ορόφου δεν έχουν γεωμετρία: " + "; ".join(xoris))
    if evrimata is not None:
        evrimata.extend(xoris)
    me_bb.sort(key=lambda x: (float(x[0][0][2]), str(x[1].GlobalId)))  # type: ignore[index]
    # μία πλευρά για όλες τις στάσεις, από την κατώτερη θύρα (όπως το `freatio.metrisi`): στην ψηλότερη στάση η
    # ακτίνα προς τα πάνω δεν ξεχωρίζει πάντα το φρεάτιο από το πλατύσκαλο
    pleura = _pleura(sk_portes, me_bb[0][0])  # type: ignore[arg-type]
    res = []
    for _bb, porta in me_bb:
        o = orofos_tou(porta)
        res.append(metrisi_stasis(sk, sk_portes, porta, vathi, str(o.Name) if o is not None else "—", pleura))
    return res


def me_allages(d: Diastaseis, **allages: float | None) -> Diastaseis:
    """Οι διαστάσεις με όσες αλλαγές δεν είναι None (ορίσματα CLI)."""
    return replace(d, **{k: float(v) for k, v in allages.items() if v is not None})
