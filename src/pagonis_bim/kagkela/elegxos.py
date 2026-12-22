"""ΚΑΓ-01 φάση 1: έλεγχος κάγκελων από το IFC (Κ-060, Κ-056) → JSON + Markdown.

Για κάθε ``IfcRailing`` (μαζί με τα μέρη του, αν υπάρχουν ``IfcMember`` μέσω ``IfcRelAggregates``) η γεωμετρία
τριγωνίζεται στον κόσμο (ifcopenshell.geom, μέτρα) και χωρίζεται σε συνεκτικά κομμάτια (κουπαστή, κάτω ράβδος,
ράβδοι, ορθοστάτες, γυαλιά). Κάθε κομμάτι κατατάσσεται από τις διαστάσεις του:

* **οριζόντιο** (μήκος ≥ 0,30 και ≥ 3 × ύψος): κουπαστή = το ψηλότερο, κάτω ράβδος = το χαμηλότερο·
* **κατακόρυφο** (ύψος ≥ 0,20 και ≥ 3 × μήκος κάτοψης): ράβδος ή ορθοστάτης (πλάτος ≥ 35 χιλ.)·
* **πλήρωση** (γυαλί / λαμαρίνα: μήκος και ύψος ≥ 0,30, πάχος ≤ 40 χιλ.).

Η επιφάνεια που πατά το κάγκελο (δάπεδο ή μάρμαρο ποδιάς) βρίσκεται με κατακόρυφη ακτίνα προς τα κάτω από την κάτω
ράβδο, πάνω στα τρίγωνα των δομικών στοιχείων (``IfcBuiltElement`` εκτός από κάγκελα και τα μέρη τους).

Έλεγχοι (Κτιριοδομικός άρθρο 13, Κ-060· BS 6180 / LABC· Κ-056):

* ύψος κουπαστής από την επιφάνεια ≥ 1,00·
* καθαρό κενό κάτω ράβδου: όχι 0 (ακουμπά), όχι > 0,10· σύσταση 0,03–0,05 (προειδοποίηση)·
* μέγιστο καθαρό κενό πλήρωσης ≤ 0,10 (μέγιστη ακμή του ελάχιστου γεννητικού δέντρου των ράβδων: το μεγαλύτερο
  κενό της αλυσίδας, όποια κι αν είναι η μορφή του κάγκελου σε κάτοψη)·
* κανένα οριζόντιο που πατιέται (σκαλί) με άνω παρειά μεταξύ +0,10 και +0,60·
* γωνίες οριζόντιων χωρίς επικάλυψη ή σκαλοπάτι (Κ-056: φαλτσογωνιά ή ορθοστάτης)·
* δομή IFC: μέρη ``IfcMember``, ``IfcRailingType``, ``Pset_RailingCommon.Height`` (φάση 2 στην πηγή του Claude).

Ίδιο IFC ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης). Ό,τι δεν μετριέται μένει null και γράφεται στις αναφορές.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import numpy as np
from jsonschema import Draft202012Validator
from numpy.typing import NDArray
from shapely import MultiPoint, Point, Polygon

from ..dedomena3d.stathmes import orofoi_kosmou, orofos_tou
from ..plegma import plegmata as plegmata_ifc
from .parametroi import keno_kato_oria_m, keno_kato_stoxos_m

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.kagkela 1.0"
ARXEIO = "kagkela.json"
SXHMA = "kagkela.schema.json"
_APAGOREYMENOS_FAKELOS = "public"

# Πηγή των ορίων (ΦΕΚ Β΄ 3985/22-6-2023, ΥΑ ΥΠΕΝ/ΔΑΟΚΑ/66006/2360, Κτιριοδομικός Κανονισμός). Το άρθρο 13
# (στηθαία) δεν αλλάζει με την τροποποίηση ΦΕΚ Β΄ 6995/23-12-2025. Το PDF ΔΕΝ μπαίνει στο repo.
PIGI_KTIRIODOMIKOS = "ΦΕΚ Β΄ 3985/2023 άρθ. 13"
PIGI_KTIRIODOMIKOS_SHA256 = "e95381f7c66ef01f5569e74cf54754245f3bb0423840c4832720b792dac6f731"
# Άρθρο 13 §2: ύψος στηθαίου ≥ 1,00 m από το τελειωμένο δάπεδο (κλίμακες: από το πάτημα)
YPSOS_MIN_M = 1.00
# Άρθρο 13 §3: συμπαγές στηθαίο ≤ 1,20 m· μη συμπαγές: κατακόρυφο διάκενο ≤ 0,25 m εκτός αν το οριζόντιο < 0,15 m,
# οριζόντιο διάκενο ≤ 0,15 m εκτός αν το κατακόρυφο < 0,25 m. Άρθρο 13 §5: φόρτιση 75 kp/m = θέμα του στατικού
# (statiki.py)· ΑΝΟΙΧΤΟ, δεν ελέγχεται εδώ.
SYMPAGES_MAX_M = 1.20
KENO_KATAKORYFO_MAX_M = 0.25
KENO_ORIZONTIO_MAX_M = 0.15
# ΟΧΙ από τον Κτιριοδομικό: σφαίρα 10 εκ. (BS 6180, δεν έχει ληφθεί) = αυστηρότερη επιλογή του γραφείου (απόφαση
# συντονιστή 21/12/2026): πάντα «σφάλμα», ενώ ο Κτιριοδομικός επιτρέπει ως 0,15 οριζόντια.
KENO_MAX_M = 0.10  # σφαίρα 10 εκ. δεν περνά πουθενά (και κάτω από την κάτω ράβδο)
# Κάτω κενό (απόφαση συντονιστή 21/12/2026): στόχος 4 εκ. (πρακτική 2–5 εκ.), εντάξει 2–10 εκ.,
# 10–25 εκ. προειδοποίηση (εντός ΦΕΚ Β΄ 3985/2023 άρθ. 13 §3, εκτός ορίου σφαίρας ~10 εκ. UK/ΗΠΑ),
# ≥ 25 εκ. σφάλμα (άρθ. 13 §3). Ενιαίες σταθερές για έλεγχο και διόρθωση.
KENO_KATO_STOXOS_M = keno_kato_stoxos_m()  # παράμετρος έργου (#151): kagkela/parametroi.json, προεπιλογή 0,04
KATO_SYSTASI_M = keno_kato_oria_m()  # όρια 2–10 εκ. από την ίδια πηγή
KATO_KANONISMOS_M = 0.25
TMIMA_M = 0.50  # ακμή MST πάνω από 0,50 μ. = άλλο τμήμα κάγκελου, όχι κενό πλήρωσης
AKOUMPA_M = 0.005  # κενό έως 5 χιλ. = ακουμπά
SKALI_M = (0.10, 0.60)  # ζώνη αναρρίχησης (BS 6180)
# κατάταξη κομματιών
_MIKOS_MIN = 0.30
_KATAK_MIN = 0.20
_LOGOS = 3.0
_ORTHOSTATIS_MIN = 0.035
_PLIROSI_PAXOS_MAX = 0.04
_EIDI = ("orizontio", "katakoryfo", "plirosi", "allo")
_SYGKOLLISI = 1e-4  # συγκόλληση κορυφών 0,1 χιλ.
_EPIKALYPSI_M2 = 1e-4  # 1 cm²
_SKALOPATI_M = 0.002
_VATHOS_AKTINAS = 0.50  # επιφάνεια πιο βαθιά από 0,50 κάτω από την κάτω ράβδο ⇒ όχι «πατά»
_PLAGIA_M = 0.10  # αν δεν βρεθεί κάτω, δοκιμή ±10 εκ. κάθετα στη ράβδο (κάγκελο στο πλάι της πλάκας)
_PERIOXI_M = 0.60  # τριγωνίζονται μόνο δομικά έως 0,60 από το κουτί κάποιου κάγκελου (#118)
# κενό στις άκρες προς τοίχο / κολόνα / άλλο κάγκελο (Κτιριοδομικός άρθρο 13 / Κ-060· BS 6180 σφαίρα 10 εκ., #110)
_AKRI_ZONI_M = 0.60  # εμπόδιο έως 0,60 μπροστά από την άκρη· πιο μακριά = ελεύθερη άκρη (προειδοποίηση)
_AKRI_ENOSI_M = 0.05  # άκρη κουπαστής έως 5 εκ. από άλλη κουπαστή του ίδιου κάγκελου = γωνία, όχι άκρη
_AKRI_LORIDA_M = 0.05  # μισό πλάτος της λωρίδας μπροστά από την άκρη (εμπόδια)
_AKRI_MELI_M = 0.15  # μισό πλάτος της ζώνης όπου ψάχνεται το ακραίο σημείο των μελών του κάγκελου
_AKRI_PISO_M = 0.30  # η λωρίδα ξεκινά 0,30 πίσω από την άκρη της κουπαστής (κουπαστή που προεξέχει)
_AKRI_FETA_M = 0.05  # φέτες ύψους 5 εκ.: το κενό μετριέται σε κάθε φέτα, κρατιέται το μέγιστο
_AKRI_PANW_APO_EPIF_M = 0.02  # εμπόδια μόνο πάνω από την επιφάνεια που πατά (όχι το μάρμαρο / η πλάκα)


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


@dataclass(frozen=True)
class _Kommati:
    eidos: str  # orizontio | katakoryfo | plirosi | allo
    zmin: float
    zmax: float
    mikos: float  # μεγάλη πλευρά του ελάχιστου ορθογωνίου κάτοψης
    platos: float  # μικρή πλευρά
    kalyma: Any  # κυρτό περίβλημα κάτοψης (shapely)
    axonas: tuple[float, float]  # μοναδιαίο διάνυσμα της μεγάλης πλευράς
    kentro: tuple[float, float]


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


def _se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode("utf-8")


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _m(x: float | None) -> float | None:
    """Στο χιλιοστό."""
    return None if x is None else round(float(x), 3) + 0.0


# ---------------------------------------------------------------- γεωμετρία


def _kommatia(v: NDArray[np.float64], t: NDArray[np.int64]) -> list[NDArray[np.float64]]:
    """Συνεκτικά κομμάτια (κορυφές συγκολλημένες στο 0,1 χιλ.), ως πίνακες σημείων."""
    kleidia = np.round(v / _SYGKOLLISI).astype(np.int64)
    _, antistixia = np.unique(kleidia, axis=0, return_inverse=True)
    antistixia = antistixia.reshape(-1)
    goneas = list(range(int(antistixia.max()) + 1 if len(antistixia) else 0))

    def riza(i: int) -> int:
        while goneas[i] != i:
            goneas[i] = goneas[goneas[i]]
            i = goneas[i]
        return i

    for a, b, c in antistixia[t]:
        ra, rb, rc = riza(int(a)), riza(int(b)), riza(int(c))
        goneas[rb] = ra
        goneas[rc] = ra
    omades: dict[int, list[int]] = {}
    for i_korifis, k in enumerate(antistixia):
        omades.setdefault(riza(int(k)), []).append(i_korifis)
    xrisimes = set(np.unique(t).tolist())
    return [v[idx] for idx in (sorted(i for i in o if i in xrisimes) for o in omades.values()) if idx]


def _katataxi(p: NDArray[np.float64]) -> _Kommati:
    zmin, zmax = float(p[:, 2].min()), float(p[:, 2].max())
    kalyma = MultiPoint([tuple(x) for x in np.unique(np.round(p[:, :2], 5), axis=0)]).convex_hull
    orth = kalyma.minimum_rotated_rectangle
    if isinstance(orth, Polygon):
        k = list(orth.exterior.coords)[:4]
        pl = [math.dist(k[i], k[i + 1]) for i in range(2)]
        i_meg = 0 if pl[0] >= pl[1] else 1
        mikos, platos = pl[i_meg], pl[1 - i_meg]
        dx, dy = k[i_meg + 1][0] - k[i_meg][0], k[i_meg + 1][1] - k[i_meg][1]
    else:  # γραμμή ή σημείο
        b = kalyma.bounds
        dx, dy = b[2] - b[0], b[3] - b[1]
        mikos, platos = math.hypot(dx, dy), 0.0
    n = math.hypot(dx, dy) or 1.0
    axonas = (dx / n, dy / n) if (dx, dy) >= (0.0, 0.0) or dx > 0 else (-dx / n, -dy / n)
    dz = zmax - zmin
    if dz >= _KATAK_MIN and dz >= _LOGOS * mikos:
        eidos = "katakoryfo"
    elif mikos >= _MIKOS_MIN and mikos >= _LOGOS * dz:
        eidos = "orizontio"
    elif mikos >= _MIKOS_MIN and dz >= _MIKOS_MIN and platos <= _PLIROSI_PAXOS_MAX:
        eidos = "plirosi"
    else:
        eidos = "allo"
    c = kalyma.centroid
    return _Kommati(eidos, zmin, zmax, mikos, platos, kalyma, axonas, (float(c.x), float(c.y)))


class _Aktines:
    """Κατακόρυφες ακτίνες προς τα κάτω πάνω σε όλα τα τρίγωνα των δομικών στοιχείων (numpy, ανά σημείο)."""

    def __init__(
        self,
        plegmata: list[tuple[NDArray[np.float64], NDArray[np.int64]]],
        *,
        trigona: NDArray[np.float64] | None = None,
    ) -> None:
        if trigona is not None:
            self.tri = trigona
        elif plegmata:
            self.tri = np.concatenate([v[t] for v, t in plegmata])  # (n, 3, 3)
        else:
            self.tri = np.zeros((0, 3, 3))
        self.xmin = self.tri[:, :, 0].min(axis=1) if len(self.tri) else np.zeros(0)
        self.xmax = self.tri[:, :, 0].max(axis=1) if len(self.tri) else np.zeros(0)
        self.ymin = self.tri[:, :, 1].min(axis=1) if len(self.tri) else np.zeros(0)
        self.ymax = self.tri[:, :, 1].max(axis=1) if len(self.tri) else np.zeros(0)

    def perioxi(self, x0: float, y0: float, x1: float, y1: float, z0: float, z1: float) -> _Aktines:
        """Μόνο τα τρίγωνα που τέμνουν το κουτί: ίδιο αποτέλεσμα με λιγότερα τρίγωνα."""
        e = 1e-9
        if not len(self.tri):
            return self
        zmin = self.tri[:, :, 2].min(axis=1)
        zmax = self.tri[:, :, 2].max(axis=1)
        m = (
            (self.xmax >= x0 - e)
            & (self.xmin <= x1 + e)
            & (self.ymax >= y0 - e)
            & (self.ymin <= y1 + e)
            & (zmax >= z0 - e)
            & (zmin <= z1 + e)
        )
        return _Aktines([], trigona=self.tri[m])

    def epifaneia(self, x: float, y: float, z: float) -> float | None:
        """Το ψηλότερο z τριγώνου κάτω από (x, y) με z ≤ z + 2 χιλ. και όχι βαθύτερα από 0,50."""
        e = 1e-9
        m = (self.xmin - e <= x) & (x <= self.xmax + e) & (self.ymin - e <= y) & (y <= self.ymax + e)
        if not m.any():
            return None
        tr = self.tri[m]
        a, b, c = tr[:, 0], tr[:, 1], tr[:, 2]
        det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        ok = np.abs(det) > 1e-12  # κατακόρυφα τρίγωνα δεν δίνουν επιφάνεια
        if not ok.any():
            return None
        a, b, c, det = a[ok], b[ok], c[ok], det[ok]
        l1 = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / det
        l2 = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / det
        l3 = 1 - l1 - l2
        mesa = (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9)
        zz = (l1 * a[:, 2] + l2 * b[:, 2] + l3 * c[:, 2])[mesa]
        zz = zz[(zz <= z + 0.002) & (zz >= z - _VATHOS_AKTINAS)]
        return float(zz.max()) if len(zz) else None


def _deigmata(k: _Kommati) -> list[tuple[float, float]]:
    """Πέντε σημεία κατά μήκος του κομματιού (10 %–90 %)."""
    cx, cy = k.kentro
    ax, ay = k.axonas
    return [(cx + ax * k.mikos * s, cy + ay * k.mikos * s) for s in (-0.4, -0.2, 0.0, 0.2, 0.4)]


def _epifaneies(aktines: _Aktines, k: _Kommati) -> list[float]:
    ap: list[float] = []
    ax, ay = k.axonas
    deigmata = _deigmata(k)
    # μόνο τα τρίγωνα γύρω από το κομμάτι (σε μεγάλο IFC τα τρίγωνα όλου του κτιρίου είναι πολλά)
    xs = [x for x, _ in deigmata]
    ys = [y for _, y in deigmata]
    p = _PLAGIA_M + 1e-6
    aktines = aktines.perioxi(
        min(xs) - p, min(ys) - p, max(xs) + p, max(ys) + p, k.zmin - _VATHOS_AKTINAS - 1e-6, k.zmin + 0.002 + 1e-6
    )
    for x, y in deigmata:
        z = aktines.epifaneia(x, y, k.zmin)
        if z is None:  # κάγκελο στο πλάι της πλάκας: δοκιμή δεξιά / αριστερά
            plagies = [aktines.epifaneia(x - ay * s, y + ax * s, k.zmin) for s in (_PLAGIA_M, -_PLAGIA_M)]
            yp = [q for q in plagies if q is not None]
            z = max(yp) if yp else None
        if z is not None:
            ap.append(z)
    return ap


def _mst_megisto(kalymata: list[Any]) -> tuple[float | None, int, float | None]:
    """Μέγιστη ακμή του ελάχιστου γεννητικού δέντρου (Prim) με καθαρή απόσταση κάτοψης.

    (μέγιστο κενό εντός τμήματος, πλήθος, μεγαλύτερο κενό πάνω από TMIMA_M ή None)."""
    n = len(kalymata)
    if n < 2:
        return None, n, None
    apost = np.array([[kalymata[i].distance(kalymata[j]) if i != j else 0.0 for j in range(n)] for i in range(n)])
    mesa = np.zeros(n, dtype=bool)
    mesa[0] = True
    kalytero = apost[0].copy()
    megisto = 0.0
    anamesa: float | None = None
    for _ in range(n - 1):
        kalytero_exo = np.where(mesa, np.inf, kalytero)
        j = int(np.argmin(kalytero_exo))
        akmi = float(kalytero_exo[j])
        if akmi <= TMIMA_M:  # μεγαλύτερη ακμή = χωριστό τμήμα (π.χ. δύο πλευρές εξώστη), όχι κενό
            megisto = max(megisto, akmi)
        else:
            anamesa = akmi if anamesa is None else max(anamesa, akmi)
        mesa[j] = True
        kalytero = np.minimum(kalytero, apost[j])
    return megisto, n, anamesa


def _katakoryfo_keno(oriz: list[_Kommati]) -> float:
    """Μεγαλύτερο κατακόρυφο διάκενο ανάμεσα σε διαδοχικά οριζόντια μέρη (κουπαστή, ενδιάμεσα, κάτω ράβδος)."""
    if len(oriz) < 2:
        return math.inf
    megisto, panw = 0.0, -math.inf
    for k in sorted(oriz, key=lambda q: q.zmin):
        if panw != -math.inf:
            megisto = max(megisto, k.zmin - panw)
        panw = max(panw, k.zmax)
    return megisto


def _gonies(oriz: list[_Kommati]) -> list[str]:
    """Κ-056: οριζόντια με διαφορετική διεύθυνση που επικαλύπτονται σε κάτοψη και σε ύψος."""
    ap: list[str] = []
    for i in range(len(oriz)):
        for j in range(i + 1, len(oriz)):
            a, b = oriz[i], oriz[j]
            if min(a.zmax, b.zmax) - max(a.zmin, b.zmin) <= 0:
                continue
            synimitono = abs(a.axonas[0] * b.axonas[0] + a.axonas[1] * b.axonas[1])
            if synimitono > math.cos(math.radians(20)):
                continue
            emvado = float(a.kalyma.intersection(b.kalyma).area)
            if emvado <= _EPIKALYPSI_M2:
                continue
            skalopati = max(abs(a.zmin - b.zmin), abs(a.zmax - b.zmax))
            eidos = "σκαλοπάτι" if skalopati > _SKALOPATI_M else "επικάλυψη"
            ap.append(
                f"γωνία με {eidos} στο ({a.kentro[0]:.2f}, {a.kentro[1]:.2f})–({b.kentro[0]:.2f}, {b.kentro[1]:.2f}): "
                f"επικάλυψη {emvado * 1e4:.0f} cm², διαφορά ύψους {skalopati * 1000:.0f} χιλ."
            )
    return sorted(ap)


def _akres(koupastes: list[_Kommati]) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """(άκρη, μοναδιαίο προς τα έξω) για κάθε άκρη κουπαστής που δεν ενώνεται με άλλη κουπαστή (γωνία)."""
    ap: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for i, k in enumerate(koupastes):
        cx, cy = k.kentro
        ax, ay = k.axonas
        for s in (-1.0, 1.0):
            akri = (cx + s * ax * k.mikos / 2, cy + s * ay * k.mikos / 2)
            if any(Point(akri).distance(m.kalyma) <= _AKRI_ENOSI_M for j, m in enumerate(koupastes) if j != i):
                continue
            ap.append((akri, (s * ax, s * ay)))
    return ap


def _probolies(geometria: Any, akri: tuple[float, float], exo: tuple[float, float]) -> list[float]:
    """Προβολές των κορυφών της γεωμετρίας (shapely) στη διεύθυνση `exo`, από την άκρη."""
    if geometria.is_empty:
        return []
    (px, py), (ux, uy) = akri, exo
    simeia: list[tuple[float, ...]] = []
    for g in getattr(geometria, "geoms", [geometria]):
        if isinstance(g, Polygon):
            simeia.extend(g.exterior.coords)
        else:
            simeia.extend(g.coords)
    return [(x - px) * ux + (y - py) * uy for x, y, *_ in simeia]


def _kopi_z(tr: NDArray[np.float64], za: float, zb: float) -> list[tuple[float, float]]:
    """Το τρίγωνο κομμένο στη ζώνη za ≤ z ≤ zb (δύο επίπεδα, Sutherland–Hodgman), ως σημεία κάτοψης."""
    poly = [tuple(float(c) for c in q) for q in tr]
    for orio, panw in ((za, True), (zb, False)):
        nea: list[tuple[float, ...]] = []
        for i, a in enumerate(poly):
            b = poly[(i + 1) % len(poly)]
            ma, mb = (a[2] >= orio) if panw else (a[2] <= orio), (b[2] >= orio) if panw else (b[2] <= orio)
            if ma:
                nea.append(a)
            if ma != mb:
                t = (orio - a[2]) / (b[2] - a[2])
                nea.append(tuple(a[j] + t * (b[j] - a[j]) for j in range(3)))
        poly = nea
        if not poly:
            return []
    return [(q[0], q[1]) for q in poly]


def _topiko(akri: tuple[float, float], exo: tuple[float, float], piso: float, mprosta: float, misos: float) -> Any:
    """Ορθογώνιο κατά μήκος της `exo`: από −piso ως +mprosta, πλάτος ±misos."""
    (px, py), (ux, uy) = akri, exo
    nx, ny = -uy, ux
    k = [(-piso, -misos), (mprosta, -misos), (mprosta, misos), (-piso, misos)]
    return Polygon([(px + a * ux + b * nx, py + a * uy + b * ny) for a, b in k])


def _keno_akris(
    akri: tuple[float, float],
    exo: tuple[float, float],
    z: tuple[float, float],
    meli: list[_Kommati],
    aktines: _Aktines,
    alla: list[_Kommati],
) -> tuple[float, float] | None:
    """Μέγιστο κενό στην άκρη, ανά φέτα ύψους 5 εκ. μέσα στο z = (κάτω, πάνω): (κενό, z φέτας) ή None αν
    κανένα εμπόδιο ως 0,60 σε καμία φέτα (ελεύθερη άκρη).

    Σε κάθε φέτα: ακραίο σημείο των μελών του κάγκελου (ορθοστάτες, ράβδοι, γυαλί, κουπαστή) προς τα έξω, και
    πρώτο εμπόδιο μπροστά του (τρίγωνα δομικών, κομμάτια άλλων κάγκελων) σε λωρίδα ±5 εκ. Φέτα με μέλος αλλά
    χωρίς εμπόδιο μετρά ως κενό ≥ 0,60 (π.χ. χαμηλό σενάζ που δεν κλείνει το πάνω μέρος).
    """
    zoni_melon = _topiko(akri, exo, 1.0, _AKRI_ZONI_M, _AKRI_MELI_M)
    lorida = _topiko(akri, exo, _AKRI_PISO_M, _AKRI_ZONI_M, _AKRI_LORIDA_M)
    x0, y0, x1, y1 = lorida.bounds
    topiki = aktines.perioxi(x0, y0, x1, y1, z[0], z[1])
    trigona = [tr for tr in topiki.tri if MultiPoint([tuple(q) for q in tr[:, :2]]).convex_hull.intersects(lorida)]
    empodia: list[tuple[float, float, list[float]]] = []  # άλλα κάγκελα: (zmin, zmax, προβολές μέσα στη λωρίδα)
    for k in alla:
        if k.kalyma.intersects(lorida):
            empodia.append((k.zmin, k.zmax, _probolies(k.kalyma.intersection(lorida), akri, exo)))
    meli_g = [(m.zmin, m.zmax, _probolies(m.kalyma.intersection(zoni_melon), akri, exo)) for m in meli]
    megisto: tuple[float, float] | None = None
    vrethike = False
    n = max(1, math.ceil((z[1] - z[0]) / _AKRI_FETA_M - 1e-9))
    for i in range(n):
        za, zb = z[0] + i * _AKRI_FETA_M, min(z[1], z[0] + (i + 1) * _AKRI_FETA_M)
        akro = [max(pr) for a, b, pr in meli_g if a < zb and b > za and pr]
        if not akro:
            continue  # χωρίς μέλος στη φέτα (π.χ. κάτω από την κάτω ράβδο): άλλος έλεγχος
        e = max(akro)
        # κάθε εμπόδιο ως διάστημα προβολών [min, max]· όσα τελειώνουν πίσω από το ακραίο μέλος δεν μετρούν
        # κάθε τρίγωνο κομμένο στη φέτα (κεκλιμένη σφήνα / σκάλα / ράμπα μετρά μόνο όπου υπάρχει στη φέτα)
        fetes = [
            (za, zb, _probolies(MultiPoint(q).convex_hull.intersection(lorida), akri, exo))
            for q in (_kopi_z(tr, za, zb) for tr in trigona)
            if q
        ]
        mprosta = [max(min(pr), e) - e for a, b, pr in [*empodia, *fetes] if a < zb and b > za and pr and max(pr) >= e]
        if mprosta:
            vrethike = True
            keno = min(mprosta)
        else:
            keno = math.inf
        if megisto is None or keno > megisto[0]:
            megisto = (keno, za)
    if not vrethike:
        return None
    return megisto


# ---------------------------------------------------------------- IFC


def _eidos(el: Any) -> str | None:
    """PredefinedType κατά IFC: πρώτα του τύπου (το assign_type το μηδενίζει στο στοιχείο), USERDEFINED → ObjectType."""
    eidos = uel.get_predefined_type(el)
    return None if eidos is None else str(eidos)


def _meri(r: Any) -> list[Any]:
    return [m for rel in getattr(r, "IsDecomposedBy", ()) or () for m in rel.RelatedObjects]


def _domi(r: Any) -> dict[str, Any]:
    typos = uel.get_type(r)
    psets = uel.get_psets(r)  # περιλαμβάνει και του τύπου (το στοιχείο υπερισχύει)
    ypsos = psets.get("Pset_RailingCommon", {}).get("Height")
    meri = _meri(r)
    eidi_meron: dict[str, int] = {}
    for m in meri:
        kleidi = f"{m.is_a()}.{_eidos(m) or 'NOTDEFINED'}"
        eidi_meron[kleidi] = eidi_meron.get(kleidi, 0) + 1
    return {
        "typos": None if typos is None else (typos.Name or typos.GlobalId),
        "pset_ypsos": None if ypsos is None else float(ypsos),
        "meri": dict(sorted(eidi_meron.items())),
    }


def _domika(f: Any, kagkela_ids: set[int]) -> list[Any]:
    klasi = "IfcBuiltElement" if f.schema_identifier.upper().startswith("IFC4X3") else "IfcBuildingElement"
    try:
        ola = f.by_type(klasi)
    except RuntimeError:  # pragma: no cover - άλλο σχήμα
        ola = f.by_type("IfcBuildingElement")
    return [e for e in ola if e.id() not in kagkela_ids and not e.is_a("IfcRailing")]


def _kouti_xoris_trigonismo(e: Any, kl_m: float) -> NDArray[np.float64] | None:
    """(xmin, ymin, zmin, xmax, ymax, zmax) κόσμου σε μ. από τις κορυφές `IfcTessellatedFaceSet`, χωρίς OCC.

    None (⇒ το στοιχείο τριγωνίζεται πάντα) για άλλη γεωμετρία, για τοποθέτηση που δεν είναι αλυσίδα
    `IfcLocalPlacement` (π.χ. Grid / Linear) ή για οποιοδήποτε σφάλμα ανάγνωσης.
    """
    import ifcopenshell.util.placement as upl

    try:
        thesi = e.ObjectPlacement
        while thesi is not None:
            if not thesi.is_a("IfcLocalPlacement"):
                return None
            thesi = thesi.PlacementRelTo
        simeia: list[NDArray[np.float64]] = []
        for r in e.Representation.Representations:
            if r.RepresentationIdentifier not in (None, "Body", "Facetation"):
                continue
            for item in r.Items:
                if not item.is_a("IfcTessellatedFaceSet"):
                    return None
                simeia.append(np.asarray(item.Coordinates.CoordList, dtype=np.float64).reshape(-1, 3))
        if not simeia:
            return None
        p = np.concatenate(simeia)
        m = np.eye(4) if e.ObjectPlacement is None else np.asarray(upl.get_local_placement(e.ObjectPlacement), float)
        w = (p @ m[:3, :3].T + m[:3, 3]) * kl_m
    except Exception:  # οτιδήποτε απρόβλεπτο: απλώς χωρίς προφίλτρο
        return None
    if not np.all(np.isfinite(w)):
        return None
    return np.concatenate([w.min(axis=0), w.max(axis=0)])


def _domika_konta(domika: list[Any], koutia_kagkelon: list[NDArray[np.float64]], kl_m: float) -> list[Any]:
    """Μόνο τα δομικά που πλησιάζουν (≤ 0,60 μ.) το κουτί κάποιου κάγκελου (#118, σημ. 2).

    Το κουτί κάθε δομικού βγαίνει από τις κορυφές του, χωρίς τριγωνισμό· όσα δεν δίνουν κουτί κρατιούνται
    πάντα. Οι ακτίνες (κάτω έως 0,50, πλάι 0,10) μένουν μέσα στο περιθώριο.
    """
    if not koutia_kagkelon:
        return []
    k = np.asarray(koutia_kagkelon)
    kato, panw = k[:, :3] - _PERIOXI_M, k[:, 3:] + _PERIOXI_M
    ap: list[Any] = []
    for e in domika:
        b = _kouti_xoris_trigonismo(e, kl_m) if getattr(e, "Representation", None) is not None else None
        if b is None or bool(np.any(np.all((b[:3] <= panw) & (b[3:] >= kato), axis=1))):
            ap.append(e)
    return ap


def _evrima(evrimata: list[dict[str, str]], kodikos: str, varytita: str, keimeno: str) -> None:
    evrimata.append({"kodikos": kodikos, "varytita": varytita, "keimeno": keimeno})


def _kommatia_kagkelou(r: Any, plegmata: dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]]) -> list[_Kommati]:
    kommatia: list[_Kommati] = []
    for el in (r, *_meri(r)):
        if el.id() in plegmata:
            v, t = plegmata[el.id()]
            kommatia.extend(_katataxi(p) for p in _kommatia(v, t))
    return kommatia


def _elegxos_kagkelou(
    r: Any,
    plegmata: dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]],
    aktines: _Aktines,
    ffl: dict[int, float],
    kl_m: float,
    alla: list[_Kommati] | None = None,
) -> dict[str, Any]:
    """`alla`: κομμάτια των άλλων κάγκελων (για το κενό στις άκρες)."""
    evrimata: list[dict[str, str]] = []
    orofos = orofos_tou(r)
    domi = _domi(r)
    kommatia = _kommatia_kagkelou(r, plegmata)
    g: dict[str, Any] = {
        "global_id": r.GlobalId,
        "onoma": r.Name,
        "orofos": None if orofos is None else (orofos.Name or orofos.GlobalId),
        "predefined_type": _eidos(r),
        **domi,
        "kommatia": {e: sum(1 for k in kommatia if k.eidos == e) for e in _EIDI},
        "mikos_m": None,
        "epifaneia_z_m": None,
        "ypsos_m": None,
        "ypsos_apo_ffl_m": None,
        "kato_keno_min_m": None,
        "kato_keno_max_m": None,
        "keno_plirosis_max_m": None,
        "evrimata": evrimata,
    }
    if not kommatia:
        _evrima(evrimata, "KAG-XORIS-GEOMETRIA", "proeidopoiisi", "το κάγκελο δεν έχει γεωμετρία· κανένας έλεγχος")
        return g
    oriz = [k for k in kommatia if k.eidos == "orizontio"]
    # κουπαστή σκάλας (HANDRAIL): όχι όρια ασφάλειας κάγκελου (ύψος 1,00, κάτω κενό, σκαλί, πλήρωση)
    asfaleia = g["predefined_type"] != "HANDRAIL"
    if not asfaleia:
        _evrima(
            evrimata,
            "KAG-KOUPASTI",
            "proeidopoiisi",
            "κουπαστή (HANDRAIL): δεν εφαρμόζονται τα όρια ύψους / κενών κάγκελου ασφαλείας· μόνο αναφορά",
        )
    zmax = max(k.zmax for k in kommatia)
    koupasti: _Kommati | None = None
    kato: _Kommati | None = None
    if oriz:
        koupasti = max(oriz, key=lambda k: (k.zmax, k.mikos))
        kato = min(oriz, key=lambda k: (k.zmin, -k.mikos))
        g["mikos_m"] = _m(sum(k.mikos for k in oriz if abs(k.zmax - koupasti.zmax) <= 0.02))
    else:
        _evrima(
            evrimata,
            "KAG-ENIAIO",
            "proeidopoiisi",
            "δεν ξεχωρίζουν οριζόντια μέρη (ενιαίο σώμα)· ύψος και κάτω κενό από το συνολικό περίγραμμα",
        )
    # επιφάνεια που πατά: κάτω από την κάτω ράβδο (ή κάτω από όλο το σώμα)
    vasi = kato if kato is not None else min(kommatia, key=lambda k: k.zmin)
    epif = _epifaneies(aktines, vasi)
    if not epif:
        _evrima(evrimata, "KAG-XORIS-EPIFANEIA", "proeidopoiisi", "δεν βρέθηκε δάπεδο ή μάρμαρο κάτω από το κάγκελο")
    else:
        z_epif = max(epif)
        g["epifaneia_z_m"] = _m(z_epif)
        ypsos = zmax - z_epif
        g["ypsos_m"] = _m(ypsos)
        kena = [vasi.zmin - z for z in epif]
        kmin, kmax = max(0.0, min(kena)), max(0.0, max(kena))
        g["kato_keno_min_m"], g["kato_keno_max_m"] = _m(kmin), _m(kmax)
        if asfaleia and ypsos < YPSOS_MIN_M - 1e-6:
            _evrima(evrimata, "KAG-YPSOS", "sfalma", f"ύψος {ypsos:.3f} < {YPSOS_MIN_M:.2f} ({PIGI_KTIRIODOMIKOS} §2)")
        if asfaleia and kmin <= AKOUMPA_M:
            _evrima(evrimata, "KAG-KATO-AKOUMPA", "sfalma", f"η κάτω ράβδος ακουμπά (κενό {kmin * 1000:.0f} χιλ.)")
        if asfaleia and kmax >= KATO_KANONISMOS_M - 1e-6:
            _evrima(
                evrimata,
                "KAG-KATO-MEGALO",
                "sfalma",
                f"κενό κάτω {kmax * 100:.1f} εκ. ≥ {KATO_KANONISMOS_M * 100:.0f} εκ. "
                f"({PIGI_KTIRIODOMIKOS} §3: κατακόρυφο διάκενο ≤ {KENO_KATAKORYFO_MAX_M * 100:.0f} εκ.)",
            )
        elif asfaleia and kmax > KATO_SYSTASI_M[1] + 1e-6:
            _evrima(
                evrimata,
                "KAG-KATO-DIETHNES",
                "proeidopoiisi",
                f"κενό κάτω {kmax * 100:.1f} εκ.: εντός Κτιριοδομικού ({PIGI_KTIRIODOMIKOS} §3, < 25 εκ.), "
                "εκτός ορίου σφαίρας ~10 εκ. (BS 6180, επιλογή γραφείου)",
            )
        elif asfaleia and kmin > AKOUMPA_M and kmin < KATO_SYSTASI_M[0] - 1e-6:
            _evrima(
                evrimata,
                "KAG-KATO-SYSTASI",
                "proeidopoiisi",
                f"κενό κάτω {kmin * 100:.1f} εκ. < {KATO_SYSTASI_M[0] * 100:.0f} εκ.: "
                "δύσκολη απορροή νερών / καθαρισμός",
            )
        for k in oriz:
            panw = k.zmax - z_epif
            if asfaleia and k is not koupasti and SKALI_M[0] < panw < SKALI_M[1]:
                _evrima(
                    evrimata,
                    "KAG-SKALI",
                    "sfalma",
                    f"οριζόντιο που πατιέται στα +{panw:.2f} (ζώνη αναρρίχησης 0,10–0,60)",
                )
    if orofos is not None and orofos.id() in ffl:
        g["ypsos_apo_ffl_m"] = _m(zmax - ffl[orofos.id()])
    plirosi = [k.kalyma for k in kommatia if k.eidos in ("katakoryfo", "plirosi")]
    keno, plithos, keno_tmimaton = _mst_megisto(plirosi)
    g["keno_plirosis_max_m"] = _m(keno)
    kat_keno = _katakoryfo_keno(oriz)
    if (
        asfaleia
        and keno is not None
        and keno > KENO_ORIZONTIO_MAX_M + 1e-6
        and kat_keno >= KENO_KATAKORYFO_MAX_M - 1e-6
    ):
        _evrima(
            evrimata,
            "KAG-KENO-RAVDON",
            "sfalma",
            f"καθαρό κενό πλήρωσης {keno * 100:.1f} εκ. > {KENO_ORIZONTIO_MAX_M * 100:.0f} εκ. με κατακόρυφο διάκενο "
            f"{kat_keno * 100:.0f} εκ. ≥ {KENO_KATAKORYFO_MAX_M * 100:.0f} εκ. ({PIGI_KTIRIODOMIKOS} §3)",
        )
    elif asfaleia and keno is not None and keno > KENO_MAX_M + 1e-6:
        _evrima(
            evrimata,
            "KAG-KENO-SFAIRA",
            "proeidopoiisi",
            f"καθαρό κενό πλήρωσης {keno * 100:.1f} εκ. > 10 εκ. (σφαίρα BS 6180, επιλογή γραφείου)· "
            f"εντός Κτιριοδομικού ({PIGI_KTIRIODOMIKOS} §3)",
        )
    if asfaleia and epif:
        for k in kommatia:
            xoris_panw = not any(o.zmax > k.zmax - 1e-6 and o.kalyma.distance(k.kalyma) <= 0.05 for o in oriz)
            if k.eidos == "plirosi" and k.zmax - max(epif) > SYMPAGES_MAX_M + 1e-6 and xoris_panw:
                _evrima(
                    evrimata,
                    "KAG-SYMPAGES",
                    "sfalma",
                    f"πλήρωση ύψους {k.zmax - max(epif):.2f} > {SYMPAGES_MAX_M:.2f} μ. χωρίς κιγκλίδωμα / κουπαστή "
                    f"από πάνω ({PIGI_KTIRIODOMIKOS} §3-4)",
                )
                break
    if asfaleia and keno_tmimaton is not None:
        _evrima(
            evrimata,
            "KAG-TMIMA",
            "proeidopoiisi",
            f"κενό {keno_tmimaton * 100:.0f} εκ. > {TMIMA_M * 100:.0f} εκ. ανάμεσα σε τμήματα πλήρωσης: "
            "δεν ελέγχεται ως κενό ράβδων· έλεγξε αν είναι χωριστά τμήματα ή λείπουν ράβδοι",
        )
    if asfaleia and plithos == 0 and oriz:
        _evrima(evrimata, "KAG-XORIS-PLIROSI", "proeidopoiisi", "χωρίς ράβδους ή γυαλί: δεν ελέγχεται κενό πλήρωσης")
    if asfaleia and koupasti is not None:
        z_vasi = max(epif) if epif else min(k.zmin for k in kommatia)
        koupastes = [k for k in oriz if abs(k.zmax - koupasti.zmax) <= 0.02]
        for akri, exo in _akres(koupastes):
            thesi = f"({akri[0]:.2f}, {akri[1]:.2f})"
            keno_akris = _keno_akris(akri, exo, (z_vasi + _AKRI_PANW_APO_EPIF_M, zmax), kommatia, aktines, alla or [])
            if keno_akris is None:
                _evrima(
                    evrimata,
                    "KAG-AKRI-ELEFTHERI",
                    "proeidopoiisi",
                    f"ελεύθερη άκρη {thesi}: κανένα εμπόδιο ως {_AKRI_ZONI_M:.2f} μ. μπροστά της· "
                    "έλεγξε αν χρειάζεται κλείσιμο (ΦΕΚ Β΄ 3985/2023 άρθ. 13 §2-3)",
                )
            elif keno_akris[0] > KENO_MAX_M + 1e-6:
                keno, z_feta = keno_akris
                megethos = f"> {_AKRI_ZONI_M * 100:.0f} εκ." if math.isinf(keno) else f"{keno * 100:.1f} εκ. > 10 εκ."
                _evrima(
                    evrimata,
                    "KAG-AKRI-KENO",
                    "sfalma",
                    f"κενό {megethos} στην άκρη {thesi}, στο +{z_feta - z_vasi:.2f} πάνω από την επιφάνεια, "
                    "προς τοίχο / κολόνα / άλλο κάγκελο (Κτιριοδομικός άρθρο 13 / Κ-060· BS 6180, σφαίρα 10 εκ.)",
                )
    for keimeno in _gonies(oriz):
        _evrima(evrimata, "KAG-GONIA", "sfalma", keimeno + " (Κ-056)")
    if not domi["meri"]:
        _evrima(evrimata, "KAG-DOMI-MERI", "proeidopoiisi", "χωρίς μέρη IfcMember (κουπαστή, ράβδοι, ορθοστάτες)")
    if domi["typos"] is None:
        _evrima(evrimata, "KAG-DOMI-TYPOS", "proeidopoiisi", "χωρίς IfcRailingType")
    if domi["pset_ypsos"] is None:
        _evrima(evrimata, "KAG-DOMI-YPSOS", "proeidopoiisi", "χωρίς Pset_RailingCommon.Height")
    elif g["ypsos_m"] is not None and abs(domi["pset_ypsos"] * kl_m - g["ypsos_m"]) > 0.02:
        _evrima(
            evrimata,
            "KAG-DOMI-YPSOS",
            "proeidopoiisi",
            f"Pset_RailingCommon.Height {domi['pset_ypsos'] * kl_m:.3f} ≠ γεωμετρία {g['ypsos_m']:.3f}",
        )
    if domi["pset_ypsos"] is not None:
        g["pset_ypsos"] = _m(domi["pset_ypsos"] * kl_m)
    evrimata.sort(key=lambda e: (e["kodikos"], e["keimeno"]))
    return g


def elegxos(ifc: Path, anatheorisi: str | None = None, *, ola_ta_domika: bool = False) -> Apotelesma:
    """Διαβάζει το IFC και ελέγχει κάθε IfcRailing. Τίποτα δεν γράφεται εδώ.

    Τριγωνίζονται μόνο τα δομικά έως 0,60 μ. από το κουτί κάποιου κάγκελου (#118)·
    `ola_ta_domika=True` τριγωνίζει όλο το μοντέλο (για σύγκριση).
    """
    import ifcopenshell.util.unit as uun

    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    anafores: list[str] = []
    kagkela: list[Any] = sorted(f.by_type("IfcRailing"), key=lambda e: str(e.GlobalId))
    meri = [m for r in kagkela for m in _meri(r)]
    kagkela_ids = {int(e.id()) for e in [*kagkela, *meri]}
    domika = _domika(f, kagkela_ids)
    plegmata = plegmata_ifc(f, [*kagkela, *meri])
    if not ola_ta_domika:
        koutia = [np.concatenate([v.min(axis=0), v.max(axis=0)]) for v, _t in plegmata.values()]
        domika = _domika_konta(domika, koutia, kl_m)
    plegmata.update(plegmata_ifc(f, domika))
    aktines = _Aktines([plegmata[e.id()] for e in domika if e.id() in plegmata])
    ffl = {o.id(): z for o, z in orofoi_kosmou(f)}
    if not kagkela:
        anafores.append("KAG-XORIS: το IFC δεν έχει IfcRailing")
    kommatia_ana = {int(r.id()): _kommatia_kagkelou(r, plegmata) for r in kagkela}
    lista = [
        _elegxos_kagkelou(
            r, plegmata, aktines, ffl, kl_m, [k for i, ks in kommatia_ana.items() if i != int(r.id()) for k in ks]
        )
        for r in kagkela
    ]
    lista.sort(key=lambda g: (str(g["orofos"]), str(g["onoma"]), g["global_id"]))
    synopsi = {
        "kagkela": len(lista),
        "me_sfalma": sum(1 for g in lista if any(e["varytita"] == "sfalma" for e in g["evrimata"])),
        "sfalmata": sum(1 for g in lista for e in g["evrimata"] if e["varytita"] == "sfalma"),
        "proeidopoiiseis": sum(1 for g in lista for e in g["evrimata"] if e["varytita"] == "proeidopoiisi"),
    }
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "md5": _md(ifc, "md5"),
            "sha256": _md(ifc, "sha256"),
            "sxhma": str(f.schema_identifier),
            "anatheorisi": anatheorisi,
        },
        "oria": {
            "ypsos_min_m": YPSOS_MIN_M,
            "keno_max_m": KENO_MAX_M,
            "kato_systasi_m": list(KATO_SYSTASI_M),
            "skali_m": list(SKALI_M),
        },
        "synopsi": synopsi,
        "kagkela": lista,
        "anafores": sorted(set(anafores)),
    }
    lathi = epikyrosi(dedomena)
    if lathi:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:5]))
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena))


def _k(x: Any) -> str:
    return "—" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))


def _ekfr(s: Any) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def md_bytes(a: Apotelesma) -> bytes:
    """Πίνακας ανά κάγκελο (όνομα, όροφος, ύψος, κάτω κενό, μέγ. κενό ράβδων, ευρήματα) για το PR και τον Γιώργο."""
    d = a.dedomena
    s = d["synopsi"]
    out = [
        "# Έλεγχος κάγκελων από το IFC (ΚΑΓ-01)",
        "",
        f"Πηγή: `{d['pigi_ifc']['arxeio']}` · sha256 `{d['pigi_ifc']['sha256']}`"
        + (f" · αναθεώρηση {d['pigi_ifc']['anatheorisi']}" if d["pigi_ifc"]["anatheorisi"] else ""),
        "",
        f"Κάγκελα {s['kagkela']} · με σφάλμα {s['me_sfalma']} · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']}",
        "",
        "Όρια: ύψος ≥ 1,00 · κενό ≤ 0,10 · κάτω κενό σύσταση 0,03–0,05 · χωρίς σκαλί 0,10–0,60 (Κ-060, Κ-056)",
        f"Πηγή ορίων ύψους και κάτω κενού: {PIGI_KTIRIODOMIKOS} (sha256 `{PIGI_KTIRIODOMIKOS_SHA256}`)· "
        "κενό ≤ 0,10 = επιλογή γραφείου (BS 6180)· φόρτιση 75 kp/m (§5) = ΑΝΟΙΧΤΟ, θέμα στατικού.",
        "",
        "",
        "| Όνομα | Όροφος | Ύψος | Κάτω κενό | Μέγ. κενό πλήρωσης | Ευρήματα |",
        "|---|---|---|---|---|---|",
    ]
    for g in d["kagkela"]:
        kato = "—" if g["kato_keno_min_m"] is None else f"{g['kato_keno_min_m']:.3f}–{g['kato_keno_max_m']:.3f}"
        ev = "<br>".join(
            f"{'✗' if e['varytita'] == 'sfalma' else '⚠'} {e['kodikos']}: {_ekfr(e['keimeno'])}" for e in g["evrimata"]
        )
        out.append(
            f"| {_ekfr(g['onoma'] or g['global_id'])} | {_ekfr(g['orofos'] or '—')} | {_k(g['ypsos_m'])} | {kato} | "
            f"{_k(g['keno_plirosis_max_m'])} | {ev or '✓'} |"
        )
    if d["anafores"]:
        out += ["", *[f"- {anafora}" for anafora in d["anafores"]]]
    return ("\n".join(out) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, Markdown και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena = []
    for onoma, periexomeno in ((ARXEIO, a.periexomeno), ("kagkela.md", md_bytes(a))):
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        grammena.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [*grammena, athroisma]
