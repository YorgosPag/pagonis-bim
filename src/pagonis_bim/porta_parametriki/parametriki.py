# mypy: disallow-untyped-calls=False
"""Παραμετρική εσωτερική πόρτα κατασκευαστή (ΠΟΡΤΑ-ΠΑΡ-01, #510): τύπος, μέρη, κίνηση, έλεγχος τομής, νέο IFC.

**Είσοδος**: κάθε μονόφυλλη ανοιγόμενη ``IfcDoor`` με ``OperationType`` ``SINGLE_SWING_LEFT`` / ``…_RIGHT`` και
``ObjectPlacement`` με +Y = φορά ανοίγματος, όπως τα γράφει η ``koufomata-fora`` (#413, #350). Τη φορά δεν την
ξαναϋπολογίζουμε: πόρτα χωρίς αυτά παραλείπεται με λόγο. Κατά το IFC 4.3 ``…_LEFT`` = μεντεσέδες αριστερά όπως
κοιτάμε κατά +Y, δηλαδή στην πλευρά −X του τοπικού πλαισίου.

**Μέτρηση** (mm, τοπικό πλαίσιο της πόρτας): X και Z από την οπή (``IfcOpeningElement`` μέσω ``FillsVoids``), αλλιώς
από τη γεωμετρία της πόρτας· Y (παρειές, πάχος τοίχου T) από τον τοίχο-φορέα της οπής, αλλιώς από την οπή, αλλιώς
από την πόρτα. Η πηγή κάθε μέτρησης γράφεται στην αναφορά.

**Μέρη** (χωριστά στοιχεία στο aggregate της πόρτας, όλα με το ObjectPlacement της πόρτας): κάσα (δύο πλαϊνά και
πρέκι, βάθος = T), περβάζια και στις δύο όψεις, μεντεσέδες (ακίνητα)· φύλλο, πόμολο και κλειδαριά (κινητά, με
``PAGONIS_Arthrosi`` REVOLUTE γύρω από τον άξονα των μεντεσέδων, κοινό ``Mode``, ``ParentGlobalId`` = η πόρτα). Το
φύλλο είναι πρόσωπο με την παρειά +Y του τοίχου και ανοίγει προς +Y.

**Τύπος**: ``IfcDoorType`` ανά (πλάτος και ύψος φύλλου, βάθος κάσας, ``OperationType``) με ``Pset_DoorCommon`` και
``Pset_ManufacturerTypeInformation``, συνδεδεμένος με ``IfcRelDefinesByType``. Κατάλογος κατασκευαστή σε αρχείο
δεδομένων (``katalogoi/*.json``)· ό,τι λείπει από αυτόν είναι παράμετρος «χωρίς πηγή» (ΠΑΡ-01).

**Έλεγχοι** (ευρήματα, η πόρτα χτίζεται με τις μετρημένες τιμές): πλάτος φύλλου εκτός τυποποιημένων πλατών (με τα
κοντινότερα), ύψος φύλλου πάνω από το μέγιστο, βάθος κάσας εκτός ορίων καταλόγου, τομή του φύλλου (με το πόμολο) με
κάσα, περβάζια ή τοίχο σε κάποια γωνία ως τη γωνία ανοίγματος (κάτοψη, ανά 1°). Η αναφορά δίνει και τη μέγιστη γωνία
χωρίς τομή.

Το IFC εισόδου μόνο διαβάζεται· η πόρτα κρατά GlobalId και θέση, η παλιά (σχηματική) γεωμετρία και τα παλιά μέρη της
φεύγουν μόνο στο νέο αρχείο. Ίδια είσοδος → ίδια GlobalId.
"""

from __future__ import annotations

import json
import math
import uuid
from dataclasses import dataclass, field, fields
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.unit
import numpy as np
import shapely
from shapely.affinity import rotate

from .. import arthrosi_koina as ak
from ..glb_arthroseis.arthroseis import moires_ana_monada
from ..ifc_koina import guid_apo, sha256_arxeiou
from ..plegma import plegmata
from ..toixoi.xorismos import Apotelesma

ERGALEIO = "porta-parametriki (ΠΟΡΤΑ-ΠΑΡ-01, #510)"
PSET = "PAG_PortaParametriki"
PROTHEMA_FYLLOU = "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_ΠΟΡΤΑΣ"  # ταιριάζει στο FYLLO του glb-arthroseis
FORES = {"SINGLE_SWING_LEFT": +1, "SINGLE_SWING_RIGHT": -1}  # +1: μεντεσέδες στο −X, το φύλλο προς +X
XORIS_PIGI = "χωρίς πηγή"
EPS_EMVADOU_MM2 = 1e-3  # επαφή (κοινή ακμή) δεν είναι τομή
_NS = uuid.UUID("8d2f4c61-3b7e-4a95-b0c8-5e1f7a2d0510")  # ΠΟΡΤΑ-ΠΑΡ-01: χώρος ονομάτων για τα GlobalId
_TRIGONA = (
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
)  # fmt: skip

Kouti = tuple[float, float, float, float, float, float]  # x0, x1, y0, y1, z0, z1 (mm, τοπικά)


# ---------------------------------------------------------------- κατάλογος ----------------------------------------


@dataclass(frozen=True)
class Katalogos:
    """Τα στοιχεία ενός καταλόγου κατασκευαστή (``katalogoi/*.json``) με την πηγή του καθενός."""

    kataskevastis: str
    seira: str
    platos_fyllou_mm: tuple[float, ...]
    megisto_ypsos_fyllou_mm: float
    vathos_kasas_mm: tuple[float, float]
    diametros_mentese_mm: float
    mentesedes: str
    pigi: dict[str, str]  # στοιχείο → κείμενο πηγής
    leipoun: tuple[str, ...]
    arxeio: str

    def onoma(self) -> str:
        return f"{self.kataskevastis} {self.seira}".strip()


def _keimeno_pigis(d: dict[str, Any], kleidi: Any, pigis: dict[str, Any], pedio: str) -> str:
    if not isinstance(kleidi, str) or kleidi not in pigis:
        raise ValueError(f"κατάλογος, {pedio}: άγνωστη πηγή «{kleidi}»")
    p = pigis[kleidi]
    return f"{d['kataskevastis']}, {p['titlos']} ({p['url']}, {p['imerominia']})"


def fortose_katalogo(arxeio: Path | None = None) -> Katalogos:
    """Ο κατάλογος (προεπιλογή: EURODOORwood). Λάθος ή ελλιπές αρχείο ⇒ ValueError."""
    if arxeio is None:
        onoma = "katalogoi/eurodoorwood.json"
        keimeno = resources.files(__package__).joinpath("katalogoi", "eurodoorwood.json").read_text(encoding="utf-8")
    else:
        onoma, keimeno = Path(arxeio).name, Path(arxeio).read_text(encoding="utf-8")
    try:
        d = json.loads(keimeno)
        if d.get("schema") != "pagonis-bim/porta-katalogos/1":
            raise ValueError(f"κατάλογος {onoma}: σχήμα «{d.get('schema')}», αναμενόταν pagonis-bim/porta-katalogos/1")
        pigis = d["pigis"]
        for k, p in pigis.items():
            for pedio in ("url", "titlos", "imerominia"):
                if not isinstance(p.get(pedio), str) or not p[pedio]:
                    raise ValueError(f"κατάλογος {onoma}: η πηγή «{k}» δεν έχει {pedio}")
        platos = tuple(float(x) for x in d["platos_fyllou_mm"]["times"])
        ypsos = float(d["megisto_ypsos_fyllou_mm"]["timi"])
        vathos = (float(d["vathos_kasas_mm"]["elaxisto"]), float(d["vathos_kasas_mm"]["megisto"]))
        diam = float(d["mentesedes"]["diametros_mm"])
        mentesedes = " ".join(str(d["mentesedes"].get(k, "")) for k in ("perigrafi", "kataskevastis")).strip()
        pigi = {
            pedio: _keimeno_pigis(d, d[pedio]["pigi"], pigis, pedio)
            for pedio in ("platos_fyllou_mm", "megisto_ypsos_fyllou_mm", "vathos_kasas_mm", "mentesedes")
        }
        kat = Katalogos(
            kataskevastis=str(d["kataskevastis"]),
            seira=str(d.get("seira", "")),
            platos_fyllou_mm=platos,
            megisto_ypsos_fyllou_mm=ypsos,
            vathos_kasas_mm=vathos,
            diametros_mentese_mm=diam,
            mentesedes=mentesedes,
            pigi=pigi,
            leipoun=tuple(str(x) for x in d.get("leipoun", ())),
            arxeio=onoma,
        )
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as e:
        raise ValueError(f"κατάλογος {onoma}: λείπει ή είναι άκυρο το πεδίο {e}") from e
    if not platos or any(not (x > 0 and math.isfinite(x)) for x in platos) or list(platos) != sorted(platos):
        raise ValueError(f"κατάλογος {onoma}: platos_fyllou_mm θέλει θετικές τιμές σε αύξουσα σειρά")
    if not (ypsos > 0 and diam > 0 and 0 < vathos[0] <= vathos[1]):
        raise ValueError(f"κατάλογος {onoma}: ύψος, διάμετρος μεντεσέ και όρια βάθους κάσας θετικά")
    return kat


# ---------------------------------------------------------------- παράμετροι (ΠΑΡ-01) ------------------------------


@dataclass(frozen=True)
class Rythmiseis:
    """Παράμετροι σε mm και μοίρες. Όλες «χωρίς πηγή» (ο κατάλογος δεν τις δίνει, #510), εκτός από τη διάμετρο του
    μεντεσέ, που χωρίς τιμή έρχεται από τον κατάλογο."""

    pachos_fyllou_mm: float = 40.0
    pachos_kasas_mm: float = 25.0  # πάχος των πλαϊνών και του πρεκιού της κάσας (κατά X / Z)
    diakeno_fyllou_mm: float = 3.0  # φύλλο ↔ κάσα, στα πλάγια και πάνω
    keno_dapedou_mm: float = 8.0  # κάτω από το φύλλο
    armos_mm: float = 10.0  # αρμός τοποθέτησης κάσας ↔ οπή, στα πλάγια και πάνω
    pachos_pervaziou_mm: float = 15.0
    platos_pervaziou_mm: float = 70.0
    mentesedes_plithos: int = 3
    mentesedes_ypsos_mm: float = 100.0
    mentesedes_apo_akro_mm: float = 250.0  # κέντρο του ακραίου μεντεσέ από το κάτω / πάνω άκρο του φύλλου
    diametros_mentese_mm: float | None = None  # None: από τον κατάλογο
    pomolo_ypsos_mm: float = 1050.0  # από την κάτω πλευρά της οπής
    pomolo_apo_akri_mm: float = 60.0  # από την ελεύθερη ακμή του φύλλου (backset)
    pomolo_mikos_mm: float = 130.0
    pomolo_provoli_mm: float = 60.0
    pomolo_diatomi_mm: float = 20.0
    klidaria_vathos_mm: float = 90.0
    klidaria_ypsos_mm: float = 240.0
    klidaria_pachos_mm: float = 16.0
    gonia_anoigmatos_deg: float = 90.0
    anoxi_platous_mm: float = 10.0  # απόκλιση από τυποποιημένο πλάτος που δεν γράφεται εύρημα
    mikos_toixou_elegxou_mm: float = 2000.0  # τοίχος δεξιά και αριστερά της οπής στον έλεγχο τομής
    mode: str = "ANOIGMA"
    katalogos: str | None = None  # αρχείο καταλόγου (JSON)· None: EURODOORwood
    globalid: tuple[str, ...] = ()  # μόνο αυτές οι πόρτες (κενό: όλες)

    def elegxos(self) -> None:
        for fl in fields(self):
            v = getattr(self, fl.name)
            if (fl.name.endswith("_mm") and v is not None) and (
                isinstance(v, bool) or not (isinstance(v, int | float) and math.isfinite(v) and v >= 0)
            ):
                raise ValueError(f"{fl.name}: μη αρνητικός αριθμός σε mm, όχι «{v}»")
        for onoma in ("pachos_fyllou_mm", "pachos_kasas_mm", "mentesedes_ypsos_mm", "pomolo_diatomi_mm"):
            if not getattr(self, onoma) > 0:
                raise ValueError(f"{onoma}: θετικός αριθμός")
        if isinstance(self.mentesedes_plithos, bool) or not (
            isinstance(self.mentesedes_plithos, int) and self.mentesedes_plithos >= 2
        ):
            raise ValueError("mentesedes_plithos: ακέραιος, τουλάχιστον 2")
        if not (0 < self.gonia_anoigmatos_deg <= 180):
            raise ValueError("gonia_anoigmatos_deg: στο (0, 180]")
        if not self.mode:
            raise ValueError("mode: κενό")

    def piges(self, kat: Katalogos) -> dict[str, dict[str, Any]]:
        """Κάθε παράμετρος με την τιμή που χρησιμοποιήθηκε και την πηγή της (για την αναφορά)."""
        res: dict[str, dict[str, Any]] = {}
        for fl in fields(self):
            if fl.name in ("katalogos", "globalid"):
                continue
            v = getattr(self, fl.name)
            if fl.name == "diametros_mentese_mm" and v is None:
                res[fl.name] = {"timi": kat.diametros_mentese_mm, "pigi": kat.pigi["mentesedes"]}
            else:
                res[fl.name] = {"timi": v, "pigi": XORIS_PIGI}
        return res


def fortose_rythmiseis(p: Path | None, **allages: Any) -> Rythmiseis:
    """Προεπιλογές ← JSON ← ορίσματα CLI (όσα δεν είναι None)."""
    d = ak.dedomena_rythmiseon(p, Rythmiseis, allages)
    if d.get("globalid") is not None:
        d["globalid"] = tuple(str(x) for x in d["globalid"])
    r = Rythmiseis(**d)
    r.elegxos()
    return r


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: `<νέο.ifc>.porta_parametriki.json`."""
    return ak.arxeio_anaforas(exodos, "porta_parametriki")


def kontinotera(w: float, times: tuple[float, ...], n: int = 2) -> list[float]:
    """Τα ``n`` κοντινότερα τυποποιημένα πλάτη (σε αύξουσα σειρά)."""
    return sorted(sorted(times, key=lambda x: (abs(x - w), x))[:n])


# ---------------------------------------------------------------- μέτρηση και σχέδιο -------------------------------


@dataclass(frozen=True)
class Metrisi:
    """Η οπή στο τοπικό πλαίσιο της πόρτας (mm): X κατά μήκος του τοίχου, Y = φορά ανοίγματος, Z πάνω."""

    xa: float
    xb: float
    za: float
    zb: float
    ya: float
    yb: float
    pigi_xz: str
    pigi_y: str

    @property
    def pachos(self) -> float:
        return self.yb - self.ya


@dataclass
class Schedio:
    """Οι διαστάσεις και τα κουτιά (mm, τοπικά) μιας πόρτας."""

    fora: int
    xh: float  # άξονας μεντεσέδων: (xh, yb), κατακόρυφος
    yb: float
    platos_fyllou: float
    ypsos_fyllou: float
    vathos_kasas: float
    overall_platos: float
    overall_ypsos: float
    kasa: list[Kouti]
    pervazia: dict[str, list[Kouti]]
    mentesedes: list[Kouti]
    fyllo: Kouti
    pomolo: list[Kouti]
    klidaria: Kouti
    stathera: list[Kouti]  # ό,τι μένει ακίνητο στην κάτοψη του ελέγχου (κάσα, περβάζια, τοίχος)


def _orio(*x: float) -> tuple[float, float]:
    return min(x), max(x)


def schedio(m: Metrisi, r: Rythmiseis, kat: Katalogos, fora: int) -> Schedio:
    """Οι θέσεις όλων των μερών από τη μέτρηση και τις παραμέτρους. ``fora`` = +1 (LEFT) / −1 (RIGHT)."""
    a, c, g, t = r.armos_mm, r.pachos_kasas_mm, r.diakeno_fyllou_mm, r.pachos_fyllou_mm
    p, w = r.pachos_pervaziou_mm, r.platos_pervaziou_mm
    ya, yb = m.ya, m.yb
    W = (m.xb - m.xa) - 2 * (a + c + g)
    z_kasa = m.zb - a  # πάνω άκρο της κάσας
    z_preki = z_kasa - c  # κάτω πλευρά του πρεκιού
    zl0, zl1 = m.za + r.keno_dapedou_mm, z_preki - g
    if W <= 0 or zl1 <= zl0 or m.pachos <= 0:
        raise ValueError(
            f"η οπή ({m.xb - m.xa:.0f} × {m.zb - m.za:.0f} mm, τοίχος {m.pachos:.0f} mm) δεν χωρά κάσα και φύλλο"
        )
    k_ar, k_de = (m.xa + a, m.xa + a + c), (m.xb - a - c, m.xb - a)
    kasa: list[Kouti] = [
        (*k_ar, ya, yb, m.za, z_kasa),
        (*k_de, ya, yb, m.za, z_kasa),
        (k_ar[0], k_de[1], ya, yb, z_preki, z_kasa),
    ]
    pervazia: dict[str, list[Kouti]] = {}
    for opsi, (y0, y1) in (("+Y", (yb, yb + p)), ("-Y", (ya - p, ya))):
        pervazia[opsi] = [
            (k_ar[1] - w, k_ar[1], y0, y1, m.za, z_preki),
            (k_de[0], k_de[0] + w, y0, y1, m.za, z_preki),
            (k_ar[1] - w, k_de[0] + w, y0, y1, z_preki, z_preki + w),
        ]
    s = fora
    xh = k_ar[1] + g if s > 0 else k_de[0] - g
    xf = xh + s * W  # ελεύθερη ακμή του φύλλου
    fyllo: Kouti = (*_orio(xh, xf), yb - t, yb, zl0, zl1)
    d = r.diametros_mentese_mm if r.diametros_mentese_mm is not None else kat.diametros_mentese_mm
    n = r.mentesedes_plithos
    z_lo, z_hi = zl0 + r.mentesedes_apo_akro_mm, zl1 - r.mentesedes_apo_akro_mm
    if z_hi < z_lo:
        z_lo = z_hi = (zl0 + zl1) / 2
    hm = r.mentesedes_ypsos_mm / 2
    mentesedes: list[Kouti] = [
        (xh - d / 2, xh + d / 2, yb - d / 2, yb + d / 2, zc - hm, zc + hm)
        for zc in (z_lo + i * (z_hi - z_lo) / (n - 1) for i in range(n))
    ]
    xk, zk, q = xf - s * r.pomolo_apo_akri_mm, m.za + r.pomolo_ypsos_mm, r.pomolo_diatomi_mm / 2
    x_lab = _orio(xk + s * q, xk - s * r.pomolo_mikos_mm)
    pomolo: list[Kouti] = [
        (*x_lab, yb, yb + r.pomolo_provoli_mm, zk - q, zk + q),
        (*x_lab, yb - t - r.pomolo_provoli_mm, yb - t, zk - q, zk + q),
    ]
    yk = yb - t / 2
    klidaria: Kouti = (
        *_orio(xf, xf - s * r.klidaria_vathos_mm),
        yk - r.klidaria_pachos_mm / 2,
        yk + r.klidaria_pachos_mm / 2,
        zk - r.klidaria_ypsos_mm / 2,
        zk + r.klidaria_ypsos_mm / 2,
    )
    L = r.mikos_toixou_elegxou_mm
    toixos: list[Kouti] = [(m.xa - L, m.xa, ya, yb, m.za, m.zb), (m.xb, m.xb + L, ya, yb, m.za, m.zb)]
    stathera = kasa[:2] + [x for opsi in ("+Y", "-Y") for x in pervazia[opsi][:2]] + toixos
    return Schedio(
        fora=s,
        xh=xh,
        yb=yb,
        platos_fyllou=W,
        ypsos_fyllou=zl1 - zl0,
        vathos_kasas=m.pachos,
        overall_platos=k_de[1] - k_ar[0],
        overall_ypsos=z_kasa - m.za,
        kasa=kasa,
        pervazia=pervazia,
        mentesedes=mentesedes,
        fyllo=fyllo,
        pomolo=pomolo,
        klidaria=klidaria,
        stathera=stathera,
    )


def _katopsi(koutia: list[Kouti]) -> Any:
    return shapely.union_all([shapely.box(b[0], b[2], b[1], b[3]) for b in koutia])


def gonies_tomis(s: Schedio, gonies: list[float]) -> list[float]:
    """Οι γωνίες (μοίρες) όπου το φύλλο με το πόμολο τέμνει κάσα, περβάζια ή τοίχο (κάτοψη)."""
    stathero = _katopsi(s.stathera)
    kinito = _katopsi([s.fyllo, *s.pomolo])
    res = []
    for th in gonies:
        x = rotate(kinito, s.fora * th, origin=(s.xh, s.yb))
        if x.intersection(stathero).area > EPS_EMVADOU_MM2:
            res.append(th)
    return res


def megisti_gonia(s: Schedio, vima: float = 0.5) -> float:
    """Η μεγαλύτερη γωνία (ως 180°, ανά ``vima``) που φτάνει το φύλλο χωρίς τομή."""
    prin = 0.0
    for i in range(1, round(180 / vima) + 1):
        th = i * vima
        if gonies_tomis(s, [th]):
            return prin
        prin = th
    return prin


def _metrisi(f: Any, porta: Any, M_si: Any, pl: dict[int, Any]) -> tuple[Metrisi | None, list[str]]:
    """Η οπή στο τοπικό πλαίσιο της πόρτας (mm) και οι προειδοποιήσεις για όσα μετρήθηκαν από εφεδρική πηγή."""
    inv = np.linalg.inv(M_si)

    def topika(e: Any) -> Any:
        if e is None or e.id() not in pl:
            return None
        v = pl[e.id()][0]
        if len(v) == 0:
            return None
        return (np.c_[v, np.ones(len(v))] @ inv.T)[:, :3] * 1000.0

    opi = next((r.RelatingOpeningElement for r in getattr(porta, "FillsVoids", None) or []), None)
    toixos = None
    if opi is not None:
        toixos = next((r.RelatingBuildingElement for r in getattr(opi, "VoidsElements", None) or []), None)
    v_opi, v_toixou, v_portas = topika(opi), topika(toixos), topika(porta)
    proeid: list[str] = []
    if v_opi is not None:
        xz, pigi_xz = v_opi, "οπή (IfcOpeningElement)"
    elif v_portas is not None:
        xz, pigi_xz = v_portas, "γεωμετρία της πόρτας (χωρίς οπή)"
        proeid.append("χωρίς IfcOpeningElement: πλάτος και ύψος από τη γεωμετρία της πόρτας")
    else:
        return None, ["χωρίς οπή και χωρίς γεωμετρία"]
    if v_toixou is not None:
        yy, pigi_y = v_toixou, "τοίχος-φορέας της οπής"
    elif v_opi is not None:
        yy, pigi_y = v_opi, "οπή (χωρίς τοίχο-φορέα)"
        proeid.append("χωρίς τοίχο-φορέα: πάχος τοίχου από την οπή")
    else:
        yy, pigi_y = xz, "γεωμετρία της πόρτας"
        proeid.append("χωρίς τοίχο: πάχος από τη γεωμετρία της πόρτας")
    return (
        Metrisi(
            xa=float(xz[:, 0].min()),
            xb=float(xz[:, 0].max()),
            za=float(xz[:, 2].min()),
            zb=float(xz[:, 2].max()),
            ya=float(yy[:, 1].min()),
            yb=float(yy[:, 1].max()),
            pigi_xz=pigi_xz,
            pigi_y=pigi_y,
        ),
        proeid,
    )


# ---------------------------------------------------------------- εγγραφή στο IFC ----------------------------------


def _plaisio_body(f: Any) -> Any:
    for c in f.by_type("IfcGeometricRepresentationSubContext"):
        if c.ContextIdentifier == "Body":
            return c
    for c in f.by_type("IfcGeometricRepresentationContext"):
        if c.ContextType == "Model":
            return c
    raise ValueError("το IFC δεν έχει πλαίσιο αναπαράστασης Model")


def _soma(f: Any, ctx: Any, koutia: list[Kouti], k: float) -> Any:
    """Κουτιά (mm, τοπικά) → ένα IfcTriangulatedFaceSet στη μονάδα του αρχείου."""
    v: list[tuple[float, float, float]] = []
    tri: list[tuple[int, int, int]] = []
    for b in koutia:
        x0, x1, y0, y1, z0, z1 = (c * k for c in b)
        arxi = len(v)
        v += [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        tri += [(arxi + i + 1, arxi + j + 1, arxi + n + 1) for i, j, n in _TRIGONA]
    fs = f.create_entity(
        "IfcTriangulatedFaceSet",
        Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
        Closed=True,
        CoordIndex=tri,
    )
    return f.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=ctx,
        RepresentationIdentifier="Body",
        RepresentationType="Tessellation",
        Items=[fs],
    )


def _grapse_pset(f: Any, stoxos: Any, onoma: str, idiotites: dict[str, Any]) -> None:
    """Ενημέρωση ή νέο σύνολο· GlobalId από το GlobalId του στοιχείου (ίδια είσοδος → ίδιο IFC)."""
    yparxon = ifcopenshell.util.element.get_psets(stoxos).get(onoma)
    if yparxon is not None:
        pset = f.by_id(yparxon["id"])
    else:
        pset = ifcopenshell.api.pset.add_pset(f, product=stoxos, name=onoma)
        pset.GlobalId = guid_apo(_NS, stoxos.GlobalId, onoma)
        for rel in getattr(pset, "DefinesOccurrence", None) or ():
            rel.GlobalId = guid_apo(_NS, stoxos.GlobalId, onoma + "/rel")
    ifcopenshell.api.pset.edit_pset(f, pset=pset, properties=idiotites)


def _triada(f: Any, onoma: str, v: tuple[float, float, float]) -> Any:
    return f.create_entity(
        "IfcPropertyListValue", Name=onoma, ListValues=[f.create_entity("IfcReal", float(x) + 0.0) for x in v]
    )


def _svise_meri(f: Any, e: Any) -> None:
    for x in ifcopenshell.util.element.get_parts(e) or []:
        _svise_meri(f, x)
        ifcopenshell.api.root.remove_product(f, product=x)


def _typos(f: Any, typoi: dict[str, Any], s: Schedio, op: str, kat: Katalogos) -> Any:
    W, H, T = (round(x) for x in (s.platos_fyllou, s.ypsos_fyllou, s.vathos_kasas))
    kleidi = f"{kat.onoma()}/{W}/{H}/{T}/{op}"
    if kleidi in typoi:
        return typoi[kleidi]
    gid = guid_apo(_NS, "typos", kleidi)
    typ = next((t for t in f.by_type("IfcDoorType") if t.GlobalId == gid), None)
    fora = "αριστερή" if op.endswith("LEFT") else "δεξιά"
    onoma = f"{kat.onoma()} {W / 10:g}×{H / 10:g} · κάσα {T / 10:g} · {fora}"
    if typ is None:
        typ = ifcopenshell.api.root.create_entity(f, ifc_class="IfcDoorType", name=onoma, predefined_type="DOOR")
        typ.GlobalId = gid
    typ.Name, typ.OperationType = onoma, op
    model_ref = f"{kat.seira} {W / 10:g}×{H / 10:g}".strip()
    _grapse_pset(f, typ, "Pset_DoorCommon", {"Reference": model_ref})
    _grapse_pset(
        f,
        typ,
        "Pset_ManufacturerTypeInformation",
        {"Manufacturer": kat.kataskevastis, "ModelLabel": kat.seira or kat.kataskevastis, "ModelReference": model_ref},
    )
    typoi[kleidi] = typ
    return typ


def _syndese_typo(f: Any, porta: Any, typ: Any) -> None:
    """Η πόρτα φεύγει από όποιο τύπο είχε και μπαίνει στον νέο· νέα σχέση με ντετερμινιστικό GlobalId."""
    for rel in list(getattr(porta, "IsTypedBy", None) or []):
        if rel.RelatingType == typ:
            return
        menoun = [x for x in rel.RelatedObjects if x != porta]
        if menoun:
            rel.RelatedObjects = menoun
        else:
            f.remove(rel)
    rel = next(iter(getattr(typ, "Types", None) or []), None)
    if rel is None:
        f.create_entity(
            "IfcRelDefinesByType", GlobalId=guid_apo(_NS, typ.GlobalId, "rel"), RelatedObjects=[porta], RelatingType=typ
        )
    else:
        rel.RelatedObjects = [*rel.RelatedObjects, porta]


def _syndese_meri(f: Any, porta: Any, meri: list[Any]) -> None:
    """IfcRelAggregates πόρτα → μέρη (με τη σειρά τους)· νέα σχέση παίρνει ντετερμινιστικό GlobalId."""
    rel = next((r for r in getattr(porta, "IsDecomposedBy", None) or [] if r.is_a("IfcRelAggregates")), None)
    if rel is None:
        f.create_entity(
            "IfcRelAggregates",
            GlobalId=guid_apo(_NS, porta.GlobalId, "meri/rel"),
            RelatingObject=porta,
            RelatedObjects=meri,
        )
    else:
        rel.RelatedObjects = [*rel.RelatedObjects, *meri]


@dataclass
class _Plaisio:
    f: Any
    ctx: Any
    k: float  # mm → μονάδα του αρχείου
    g_mon: float  # μοίρες ανά μονάδα γωνίας
    M: Any  # ObjectPlacement της πόρτας (μονάδα του αρχείου)
    porta: Any
    meri: list[Any] = field(default_factory=list)

    def meros(self, klasi: str, onoma: str, kleidi: str, koutia: list[Kouti], objecttype: str | None = None) -> Any:
        f = self.f
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        e.GlobalId = guid_apo(_NS, self.porta.GlobalId, "meros/" + kleidi)
        if objecttype is not None:
            e.PredefinedType = "USERDEFINED"
            e.ObjectType = objecttype
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=self.M, is_si=False)
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=_soma(f, self.ctx, koutia, self.k))
        self.meri.append(e)
        return e


def _grapse_porta(
    f: Any, porta: Any, s: Schedio, op: str, r: Rythmiseis, typ: Any, idiotites: dict[str, Any]
) -> list[dict[str, str]]:
    k = 1.0 / (ifcopenshell.util.unit.calculate_unit_scale(f) * 1000.0)
    M = np.array(ifcopenshell.util.placement.get_local_placement(porta.ObjectPlacement), dtype=float)
    _svise_meri(f, porta)
    if porta.Representation is not None:
        for rep in list(porta.Representation.Representations):
            ifcopenshell.api.geometry.unassign_representation(f, product=porta, representation=rep)
            ifcopenshell.api.geometry.remove_representation(f, representation=rep)
    pl = _Plaisio(f, _plaisio_body(f), k, moires_ana_monada(f), M, porta)
    pl.meros("IfcMember", "ΚΑΣΑ", "kasa", s.kasa, "DOORFRAME")
    for opsi, koutia in s.pervazia.items():
        pl.meros("IfcMember", f"ΠΕΡΒΑΖΙ {opsi}", f"pervazi/{opsi}", koutia, "DOORCASING")
    for i, b in enumerate(s.mentesedes, start=1):
        pl.meros("IfcDiscreteAccessory", f"ΜΕΝΤΕΣΕΣ {i}", f"mentesedes/{i}", [b], "HINGE")
    fyllo = pl.meros("IfcMember", PROTHEMA_FYLLOU, "fyllo", [s.fyllo])
    pomolo = pl.meros("IfcDiscreteAccessory", "ΠΟΜΟΛΟ", "pomolo", s.pomolo, "HANDLE")
    klidaria = pl.meros("IfcDiscreteAccessory", "ΚΛΕΙΔΑΡΙΑ", "klidaria", [s.klidaria], "LOCK")
    for e in (fyllo, pomolo, klidaria):
        ak.grapse_arthrosi(
            f,
            _NS,
            e,
            [
                ak.mia(f, "JointType", "REVOLUTE", "IfcLabel"),
                _triada(f, "AxisLocation", (s.xh * k, s.yb * k, 0.0)),
                _triada(f, "AxisDirection", (0.0, 0.0, float(s.fora))),
                ak.mia(f, "LowerLimit", 0.0, "IfcPlaneAngleMeasure"),
                ak.mia(f, "UpperLimit", r.gonia_anoigmatos_deg / pl.g_mon, "IfcPlaneAngleMeasure"),
                ak.mia(f, "DefaultValue", 0.0, "IfcNormalisedRatioMeasure"),
                ak.mia(f, "Mode", r.mode, "IfcLabel"),
                ak.mia(f, "ParentGlobalId", porta.GlobalId, "IfcIdentifier"),
            ],
        )
    _grapse_pset(
        f,
        fyllo,
        "Pset_DoorPanelProperties",
        {
            "PanelOperation": ["SWINGING"],
            "PanelPosition": ["MIDDLE"],
            "PanelWidth": round(min(1.0, s.platos_fyllou / s.overall_platos), 6),
            "PanelDepth": r.pachos_fyllou_mm * k,
        },
    )
    _syndese_meri(f, porta, pl.meri)
    porta.OperationType = op
    porta.OverallWidth, porta.OverallHeight = s.overall_platos * k, s.overall_ypsos * k
    _syndese_typo(f, porta, typ)
    _grapse_pset(f, porta, PSET, idiotites)
    return [{"onoma": str(e.Name), "globalid": e.GlobalId} for e in pl.meri]


# ---------------------------------------------------------------- εντολή ------------------------------------------


def _epilogi(portes: list[Any]) -> tuple[list[tuple[Any, str]], list[dict[str, Any]]]:
    """Οι πόρτες που παίρνουν παραμετρική μορφή και οι παραλείψεις με τον λόγο τους."""
    paraleipseis: list[dict[str, Any]] = []
    ypopsifies: list[tuple[Any, str]] = []
    for porta in portes:
        op = str(porta.OperationType or "")
        logos = None
        if ifcopenshell.util.element.get_psets(porta).get("PAG_PortaAnelkystira") is not None:
            logos = "πόρτα ανελκυστήρα (anelkystiras-porta)"
        elif ifcopenshell.util.element.get_pset(porta, "Pset_DoorCommon", "IsExternal") is True:
            logos = "εξωτερική πόρτα (Pset_DoorCommon.IsExternal)"
        elif op.startswith("DOUBLE_"):
            logos = f"δίφυλλη ({op}): επόμενο βήμα"
        elif op not in FORES:
            logos = f"τρόπος λειτουργίας «{op or 'κανένας'}»: τρέξε πρώτα koufomata-fora (μονόφυλλη ανοιγόμενη)"
        elif porta.ObjectPlacement is None:
            logos = "χωρίς ObjectPlacement"
        if logos:
            paraleipseis.append({"globalid": porta.GlobalId, "onoma": porta.Name, "logos": logos})
        else:
            ypopsifies.append((porta, op))
    return ypopsifies, paraleipseis


def _evrimata(s: Schedio, r: Rythmiseis, kat: Katalogos) -> tuple[list[str], bool, list[float], list[float]]:
    """Ευρήματα, αν το πλάτος είναι τυποποιημένο, τα κοντινότερα πλάτη και οι γωνίες τομής."""
    evrimata: list[str] = []
    W = s.platos_fyllou
    kont = kontinotera(W, kat.platos_fyllou_mm)
    typopoiimeno = min(abs(x - W) for x in kont) <= r.anoxi_platous_mm
    if not typopoiimeno:
        evrimata.append(
            f"πλάτος φύλλου {W:.0f} mm εκτός τυποποίησης {kat.onoma()} (ανοχή {r.anoxi_platous_mm:g} mm):"
            f" κοντινότερα {' / '.join(f'{x:g}' for x in kont)} mm"
        )
    if s.ypsos_fyllou > kat.megisto_ypsos_fyllou_mm + r.anoxi_platous_mm:
        evrimata.append(f"ύψος φύλλου {s.ypsos_fyllou:.0f} mm > {kat.megisto_ypsos_fyllou_mm:g} mm του καταλόγου")
    vmin, vmax = kat.vathos_kasas_mm
    if not (vmin <= round(s.vathos_kasas) <= vmax):
        evrimata.append(f"βάθος κάσας {s.vathos_kasas:.0f} mm εκτός {vmin:g}–{vmax:g} mm του καταλόγου")
    gonies = [float(x) for x in range(int(r.gonia_anoigmatos_deg) + 1)]
    if gonies[-1] != r.gonia_anoigmatos_deg:
        gonies.append(r.gonia_anoigmatos_deg)
    tomes = gonies_tomis(s, gonies)
    if tomes:
        evrimata.append(
            f"το φύλλο τέμνει κάσα, περβάζι ή τοίχο από τις {tomes[0]:g}°"
            f" (γωνία ανοίγματος {r.gonia_anoigmatos_deg:g}°)"
        )
    return evrimata, typopoiimeno, kont, tomes


def efarmose(eisodos: Path, exodos: Path, r: Rythmiseis | None = None, *, antikatastasi: bool = False) -> Apotelesma:
    """Παραμετρική πόρτα κατασκευαστή σε κάθε μονόφυλλη ανοιγόμενη πόρτα, σε νέο IFC· αναφορά με ευρήματα."""
    r = r or Rythmiseis()
    r.elegxos()
    kat = fortose_katalogo(Path(r.katalogos) if r.katalogos else None)
    eisodos, exodos = Path(eisodos), Path(exodos)
    ak.elegxos_exodou(eisodos, exodos, arxeio_anaforas(exodos), antikatastasi)
    f = ifcopenshell.open(str(eisodos))
    klimaka = float(ifcopenshell.util.unit.calculate_unit_scale(f))  # μονάδα του αρχείου → m
    portes: list[Any] = sorted(f.by_type("IfcDoor"), key=lambda e: str(e.GlobalId))
    if r.globalid:
        agnosta = set(r.globalid) - {e.GlobalId for e in portes}
        if agnosta:
            raise ValueError(f"δεν υπάρχουν πόρτες με GlobalId {sorted(agnosta)}")
        portes = [e for e in portes if e.GlobalId in r.globalid]
    ypopsifies, paraleipseis = _epilogi(portes)
    sxetika: list[Any] = []
    for porta, _ in ypopsifies:
        sxetika.append(porta)
        for rel in porta.FillsVoids or []:
            sxetika.append(rel.RelatingOpeningElement)
            sxetika += [x.RelatingBuildingElement for x in rel.RelatingOpeningElement.VoidsElements or []]
    monadika = list({e.id(): e for e in sxetika}.values())
    pl = plegmata(f, monadika, nimata=1, xoris_anoigmata=True) if monadika else {}
    typoi: dict[str, Any] = {}
    apotelesmata: list[dict[str, Any]] = []
    for porta, op in ypopsifies:
        M_si = np.array(ifcopenshell.util.placement.get_local_placement(porta.ObjectPlacement), dtype=float)
        M_si[:3, 3] *= klimaka
        m, proeid = _metrisi(f, porta, M_si, pl)
        if m is None:
            paraleipseis.append({"globalid": porta.GlobalId, "onoma": porta.Name, "logos": "; ".join(proeid)})
            continue
        try:
            s = schedio(m, r, kat, FORES[op])
        except ValueError as e:
            paraleipseis.append({"globalid": porta.GlobalId, "onoma": porta.Name, "logos": str(e)})
            continue
        evrimata, typopoiimeno, kont, tomes = _evrimata(s, r, kat)
        megisti = megisti_gonia(s)
        typ = _typos(f, typoi, s, op, kat)
        idiotites = {
            "Katalogos": kat.onoma(),
            "PlatosFyllou_mm": round(s.platos_fyllou, 1),
            "YpsosFyllou_mm": round(s.ypsos_fyllou, 1),
            "VathosKasas_mm": round(s.vathos_kasas, 1),
            "TypopoiimenoPlatos": typopoiimeno,
            "KontinoteraPlati_mm": " / ".join(f"{x:g}" for x in kont),
            "PachosFyllou_mm": r.pachos_fyllou_mm,
            "PachosKasas_mm": r.pachos_kasas_mm,
            "DiakenoFyllou_mm": r.diakeno_fyllou_mm,
            "KenoDapedou_mm": r.keno_dapedou_mm,
            "Armos_mm": r.armos_mm,
            "PachosPervaziou_mm": r.pachos_pervaziou_mm,
            "PlatosPervaziou_mm": r.platos_pervaziou_mm,
            "Mentesedes": r.mentesedes_plithos,
            "DiametrosMentese_mm": s.mentesedes[0][1] - s.mentesedes[0][0],
            "PomoloYpsos_mm": r.pomolo_ypsos_mm,
            "PomoloApoAkri_mm": r.pomolo_apo_akri_mm,
            "GoniaAnoigmatos_deg": r.gonia_anoigmatos_deg,
            "MegistiGoniaXorisTomi_deg": megisti,
            "PigiPlatousYpsous": m.pigi_xz,
            "PigiPachousToixou": m.pigi_y,
            "Pigi": f"κατάλογος {kat.arxeio} (πλάτη, ύψος, κάσα, μεντεσέδες)· τα υπόλοιπα {XORIS_PIGI} (ΠΑΡ-01)",
        }
        meri = _grapse_porta(f, porta, s, op, r, typ, idiotites)
        apotelesmata.append(
            {
                "globalid": porta.GlobalId,
                "onoma": porta.Name,
                "OperationType": op,
                "typos": typ.Name,
                "typos_globalid": typ.GlobalId,
                "opi_mm": {
                    "platos": round(m.xb - m.xa, 1),
                    "ypsos": round(m.zb - m.za, 1),
                    "pachos_toixou": round(m.pachos, 1),
                },
                "pigi_metrisis": {"platos_ypsos": m.pigi_xz, "pachos_toixou": m.pigi_y},
                "platos_fyllou_mm": round(s.platos_fyllou, 1),
                "ypsos_fyllou_mm": round(s.ypsos_fyllou, 1),
                "vathos_kasas_mm": round(s.vathos_kasas, 1),
                "typopoiimeno_platos": typopoiimeno,
                "kontinotera_plati_mm": kont,
                "megisti_gonia_xoris_tomi_deg": megisti,
                "gonies_tomis_deg": tomes,
                "meri": meri,
                "evrimata": evrimata,
                "proeidopoiiseis": proeid,
            }
        )
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    anafora: dict[str, Any] = {
        "v": 1,
        "ergaleio": ERGALEIO,
        "eisodos": {"arxeio": eisodos.name, "sha256": sha256_arxeiou(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": sha256_arxeiou(exodos)},
        "katalogos": {
            "arxeio": kat.arxeio,
            "kataskevastis": kat.kataskevastis,
            "seira": kat.seira,
            "platos_fyllou_mm": list(kat.platos_fyllou_mm),
            "megisto_ypsos_fyllou_mm": kat.megisto_ypsos_fyllou_mm,
            "vathos_kasas_mm": list(kat.vathos_kasas_mm),
            "pigi": kat.pigi,
            "leipoun": list(kat.leipoun),
        },
        "parametroi": r.piges(kat),
        "synopsi": {
            "portes": len(apotelesmata),
            "typoi": len(typoi),
            "paraleipsi": len(paraleipseis),
            "ektos_typopoiisis": sum(not x["typopoiimeno_platos"] for x in apotelesmata),
            "evrimata": sum(len(x["evrimata"]) for x in apotelesmata),
            "proeidopoiiseis": sum(len(x["proeidopoiiseis"]) for x in apotelesmata),
        },
        "portes": apotelesmata,
        "paraleipseis": paraleipseis,
    }
    return Apotelesma(exodos, anafora)
