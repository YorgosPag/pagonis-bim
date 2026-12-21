"""ΕΞΩ-ΓΕΩ-01 (#54): γεωμετρία των εξωστών στο IFC: πλάκες χωρίς πάχος, ανοιχτά σόκορα και στηθαία.

Έλεγχος (μόνο ανάγνωση). Τα τρίγωνα κάθε στοιχείου (κόσμος, μέτρα, `ifcopenshell.geom`) ενώνονται στις κοινές
κορυφές (στρογγύλεμα ANOXI_KORYFIS_M) και κάθε ακμή μετριέται:

- EXO-FYLLO (σφάλμα): όλες οι κορυφές σε ένα επίπεδο (απόσταση ≤ ANOXI_EPIPEDOU_M): φύλλο χωρίς πάχος.
- EXO-ANOIXTO (σφάλμα): ακμές που ανήκουν σε ένα μόνο τρίγωνο: λείπουν όψεις (σόκορο, κάτω ή πάνω πλευρά).
- EXO-MI-POLLAPLO (προειδοποίηση): ακμή σε περισσότερα από δύο τρίγωνα (αλληλοκαλυπτόμενα κομμάτια).
- EXO-PROSANATOLISMOS (προειδοποίηση): κλειστό στερεό με όψεις αντίθετης φοράς (ο όγκος δεν είναι αξιόπιστος).
- EXO-LEPTO (σφάλμα): κλειστό στερεό με πάχος 2V/A κάτω από το ελάχιστο της κλάσης.
- EXO-LED-ESOTERIKO (σφάλμα, ΕΞΩ-02 #187): γραμμικό φωτιστικό (IfcLightFixture, LED / προφίλ) κατά μήκος ακμής
  πλάκας εξώστη που ΑΚΟΥΜΠΑ (κοινή ακμή κομματιών, ακμή προς την πλάκα του κτιρίου). Το LED μπαίνει μόνο στην
  ακμή που δεν ακουμπά (εξωτερικό περίγραμμα).
- EXO-METOPO-ETICS (προειδοποίηση, ΕΞΩ-02 #187): εξωτερικό μέτωπο πλάκας του κτιρίου (όχι εξώστη, όχι εκεί που
  ακουμπά άλλη πλάκα, πάχος ≥ ELAXISTO_PAXOS_METOPOU_M) χωρίς μόνωση ETICS σε απόσταση ≤ APOSTASI_ETICS_M, στη
  μέση του πάχους της πλάκας.
- EXO-SYGKROUSI (σφάλμα): δύο κλειστά στερεά του ίδιου ορόφου με κοινό όγκο > ANOXI_OGKOU_M3 (πλάκα ↔ κρέμαση ↔
  μάρμαρο: «κανένα στερεό μέσα σε άλλο»). Κοινός όγκος όπως στο ΘΚΕ (`keluphos.koinos_ogkos`): κέντρα κελιών
  πλέγματος ≤ 2 εκ. (≤ 25 ανά άξονα) μέσα και στα δύο στερεά. Στερεά που απλώς ακουμπούν δεν είναι σύγκρουση.

Ελάχιστο πάχος εξ ορισμού ELAXISTO_PAXOS_M = 5 mm: είναι ανοχή γεωμετρίας, ΟΧΙ πάχος μελέτης. Πάχη από τα σχέδια ή
τη στατική μελέτη δίνονται ανά κλάση μαζί με την παραπομπή τους (`pigi_paxous`).

Εξώστης = στοιχείο που το όνομα, ο τύπος, το layer (IfcPresentationLayerAssignment ή PGH_C4D.Layer_C4D) ή κάποιος
γονέας του στη σύνθεση (IfcRelAggregates) έχει λέξη του LEXEIS_EXOSTI. Εξ ορισμού ελέγχονται μόνο αυτά· με `ola`
ελέγχονται όλα τα στοιχεία των KLASEIS.

Διόρθωση (`diorthosi`, προαιρετική, ΜΟΝΟ με πάχος και παραπομπή): κάθε οριζόντια IfcSlab-φύλλο εξώστη παίρνει νέα
αναπαράσταση Body με `ifcopenshell.api.geometry.add_slab_representation`: περίγραμμα = ένωση των τριγώνων στο τοπικό
σύστημα του στοιχείου, πάνω επιφάνεια στη θέση του φύλλου, πάχος προς τα κάτω. Στυλ και layers περνούν στη νέα
αναπαράσταση· η παλιά αφαιρείται. Ό,τι δεν διορθώνεται αυτόματα (κεκλιμένο, με τρύπες, πολλά κομμάτια, κοινή ή
mapped αναπαράσταση, άλλη κλάση) γράφεται στην αναφορά με την αιτία. Το IFC εισόδου μόνο διαβάζεται· ίδιο IFC και
ίδιες παράμετροι ⇒ ίδια bytes (καμία νέα GlobalId, σταθερή σειρά, στρογγύλεμα στο μm).

Η σελίδα 3D σχεδιάζει ήδη και τις δύο όψεις κάθε τριγώνου (GLB `doubleSided`): οι «τρύπες» στους εξώστες είναι
όψεις που λείπουν από τα δεδομένα, όχι θέμα προβολής. Αυτό ακριβώς μετρά το EXO-ANOIXTO / EXO-FYLLO.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.representation as urep
import ifcopenshell.util.unit as uun
import numpy as np
import shapely
from jsonschema import Draft202012Validator
from numpy.typing import NDArray
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from ..dedomena3d.stathmes import orofos_tou
from ..keluphos.elegxos import ANOXI_OGKOU_M3, Stoixeio, einai_monosi, koinos_ogkos
from ..plegma import plegmata as plegmata_ifc
from ..ydrorroes.elegxos import _tomi_z

EKDOSI_SXHMATOS = 2
PROSARMOGEAS = "pagonis_bim.exostes 2.0"
ARXEIO = "exostes.json"
ARXEIO_MD = "exostes.md"
SXHMA = "exostes.schema.json"
KLASEIS = ("IfcSlab", "IfcBeam", "IfcMember", "IfcCovering", "IfcRailing", "IfcWall", "IfcPlate")
LEXEIS_EXOSTI = ("ΕΞΩΣΤ", "ΜΠΑΛΚΟΝ", "BALCON", "BALKON")
ELAXISTO_PAXOS_M = 0.005  # ανοχή γεωμετρίας, όχι πάχος μελέτης
ANOXI_KORYFIS_M = 1e-4
ANOXI_EPIPEDOU_M = 1e-3
ANOXI_ORIZONTIOU = 0.999  # |n_z| της κάθετης του φύλλου για «οριζόντιο»
KODIKOI = (
    "EXO-FYLLO",
    "EXO-ANOIXTO",
    "EXO-MI-POLLAPLO",
    "EXO-PROSANATOLISMOS",
    "EXO-LEPTO",
    "EXO-SYGKROUSI",
    "EXO-DIPLI-PLAKA",
    "EXO-LED-ESOTERIKO",
    "EXO-METOPO-ETICS",
)
_PROEIDOPOIISEIS = ("EXO-MI-POLLAPLO", "EXO-PROSANATOLISMOS", "EXO-DIPLI-PLAKA", "EXO-METOPO-ETICS")
ANOXI_DIPLIS_M = 0.02  # απόσταση σε κάτοψη για «ακουμπούν»
ANOXI_STATHMIS_M = 0.01  # διαφορά στάθμης κορυφής για «ίδια πλάκα»
_APAGOREYMENOS_FAKELOS = "public"
# ΕΞΩ-02 (#187): επιλογές του γραφείου, όχι όρια προτύπου.
# LED έως 15 εκ. από την ακμή μετρά «κατά μήκος» της· κάθετο σκέλος που τελειώνει εκεί δίνει ≤ 2 × 0,15 μ.
ZONI_LED_M = 0.15
YPSOS_LED_M = 0.50  # το φωτιστικό ανήκει στην πλάκα όταν απέχει έως 0,50 μ. καθ' ύψος από αυτήν
ELAXISTO_LED_M = 0.10  # μήκος LED κατά μήκος ακμής που ακουμπά, πέρα από τα 2 × ZONI_LED_M, για εύρημα
ELAXISTO_PAXOS_METOPOU_M = 0.12  # πλάκες λεπτότερες (πλακάκια, επιστρώσεις ως IfcSlab) δεν έχουν «μέτωπο» για ETICS
APOSTASI_ETICS_M = 0.15  # μόνωση έως 15 εκ. από το μέτωπο (κόλλα, ανοχή) μετρά ως κάλυψη
ELAXISTO_KENO_ETICS_M = 0.30  # ακάλυπτα κομμάτια μετώπου κάτω από 30 εκ. (γωνίες, αρμοί) δεν μετρούν

Pinakas = NDArray[np.float64]


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes
    md: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


@dataclass(frozen=True)
class Plegma:
    """Μετρήσεις ενός πλέγματος τριγώνων (μέτρα)."""

    trigona: int
    akmes_oriou: int
    mikos_oriou_m: float
    akmes_mi_pollaples: int
    antitheti_fora: int
    epipedo: bool
    kathetos: tuple[float, float, float]
    emvado_m2: float
    ogkos_m3: float | None
    paxos_m: float | None
    kentro: tuple[float, float, float]

    @property
    def kleisto(self) -> bool:
        return self.akmes_oriou == 0 and self.akmes_mi_pollaples == 0


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


# ---------------------------------------------------------------- γεωμετρία (καθαρές συναρτήσεις)


def metrisi(tri: Pinakas) -> Plegma:
    """Μετρά ένα σύνολο τριγώνων (n, 3, 3) σε μέτρα: ακμές ορίου, πολλαπλότητα, επιπεδότητα, όγκο, πάχος."""
    simeia = tri.reshape(-1, 3)
    kleidia = np.round(simeia / ANOXI_KORYFIS_M).astype(np.int64)
    idx = np.unique(kleidia, axis=0, return_inverse=True)[1].reshape(-1, 3)
    mi_ekfylismena = (idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])
    diastavrosi = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    emvada = 0.5 * np.linalg.norm(diastavrosi, axis=1)
    kala = mi_ekfylismena & (emvada > 1e-10)
    tri, idx, emvada = tri[kala], idx[kala], emvada[kala]
    koryfes = tri.reshape(-1, 3)
    k0 = koryfes.mean(axis=0) if len(koryfes) else np.zeros(3)
    kentro = (round(float(k0[0]), 3) + 0.0, round(float(k0[1]), 3) + 0.0, round(float(k0[2]), 3) + 0.0)
    if not len(tri):
        return Plegma(0, 0, 0.0, 0, 0, True, (0.0, 0.0, 1.0), 0.0, None, None, kentro)
    kateythynomenes: dict[tuple[int, int], int] = {}
    for a, b, c in idx.tolist():
        for u, v in ((a, b), (b, c), (c, a)):
            kateythynomenes[(u, v)] = kateythynomenes.get((u, v), 0) + 1
    akmes: dict[tuple[int, int], int] = {}
    for (u, v), n in kateythynomenes.items():
        k = (u, v) if u < v else (v, u)
        akmes[k] = akmes.get(k, 0) + n
    oria = [k for k, n in akmes.items() if n == 1]
    simeia_ena = np.zeros((int(idx.max()) + 1, 3))
    simeia_ena[idx.reshape(-1)] = koryfes
    mikos = float(sum(np.linalg.norm(simeia_ena[u] - simeia_ena[v]) for u, v in oria))
    mi_pollaples = sum(1 for n in akmes.values() if n > 2)
    antitheti = sum(1 for (u, v), n in akmes.items() if n == 2 and kateythynomenes.get((u, v), 0) != 1)
    c = koryfes.mean(axis=0)
    _, s, vt = np.linalg.svd(koryfes - c, full_matrices=False)
    n_ep = vt[-1] if len(s) == 3 else np.array([0.0, 0.0, 1.0])
    if n_ep[2] < 0 or (n_ep[2] == 0 and (n_ep[1] < 0 or (n_ep[1] == 0 and n_ep[0] < 0))):
        n_ep = -n_ep
    epipedo = bool(np.abs((koryfes - c) @ n_ep).max() <= ANOXI_EPIPEDOU_M)
    emvado = float(emvada.sum())
    ogkos: float | None = None
    paxos: float | None = None
    if not oria and not mi_pollaples:
        ogkos = abs(float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()) / 6.0)
        paxos = 2.0 * ogkos / emvado if emvado > 0 else 0.0
    return Plegma(
        trigona=len(tri),
        akmes_oriou=len(oria),
        mikos_oriou_m=round(mikos, 3) + 0.0,
        akmes_mi_pollaples=mi_pollaples,
        antitheti_fora=antitheti,
        epipedo=epipedo,
        kathetos=(round(float(n_ep[0]), 4) + 0.0, round(float(n_ep[1]), 4) + 0.0, round(float(n_ep[2]), 4) + 0.0),
        emvado_m2=round(emvado, 4) + 0.0,
        ogkos_m3=None if ogkos is None else round(ogkos, 6) + 0.0,
        paxos_m=None if paxos is None else round(paxos, 4) + 0.0,
        kentro=kentro,
    )


def kodikoi_plegmatos(p: Plegma, elaxisto_m: float) -> list[str]:
    """Κωδικοί ευρημάτων για ένα πλέγμα (σειρά του KODIKOI)."""
    if not p.trigona:
        return []
    k: list[str] = []
    if p.epipedo:
        k.append("EXO-FYLLO")
    elif p.akmes_oriou:
        k.append("EXO-ANOIXTO")
    if p.akmes_mi_pollaples:
        k.append("EXO-MI-POLLAPLO")
    if p.kleisto and not p.epipedo:
        if p.antitheti_fora:
            k.append("EXO-PROSANATOLISMOS")
        if p.paxos_m is not None and p.paxos_m < elaxisto_m:
            k.append("EXO-LEPTO")
    return k


# ---------------------------------------------------------------- IFC


def _kanoniko(keimeno: object) -> str:
    s = unicodedata.normalize("NFD", str(keimeno or ""))
    return "".join(ch for ch in s if not unicodedata.combining(ch)).upper()


_EXOSTIS = re.compile("|".join(LEXEIS_EXOSTI))


def _layers(el: Any) -> list[str]:
    onomata: set[str] = set()
    rep = getattr(el, "Representation", None)
    for sr in getattr(rep, "Representations", None) or []:
        for obj in [sr, *(sr.Items or [])]:
            for attr in ("LayerAssignments", "LayerAssignment"):
                for ly in getattr(obj, attr, None) or []:
                    if ly.Name:
                        onomata.add(str(ly.Name))
    ps = uel.get_psets(el).get("PGH_C4D") or {}
    if isinstance(ps, dict) and ps.get("Layer_C4D"):
        onomata.add(str(ps["Layer_C4D"]))
    return sorted(onomata)


def exostis_tou(el: Any) -> str | None:
    """Ετικέτα εξώστη: όνομα του ίδιου ή του πλησιέστερου γονέα (σύνθεση) με λέξη εξώστη, αλλιώς layer· ή None."""
    tr: Any = el
    while tr is not None:
        typos = uel.get_type(tr)
        for x in (tr.Name, getattr(tr, "ObjectType", None), typos.Name if typos is not None else None):
            if x and _EXOSTIS.search(_kanoniko(x)):
                return str(tr.Name or x)
        tr = uel.get_aggregate(tr)
        if tr is not None and tr.is_a("IfcSpatialElement"):
            break
    for ly in _layers(el):
        if _EXOSTIS.search(_kanoniko(ly)):
            return ly
    return None


def _trigona(f: Any, stoixeia: list[Any]) -> dict[int, Pinakas]:
    """Τρίγωνα (M × 3 × 3) ανά step id, από τον κοινό τριγωνισμό· στοιχεία χωρίς τρίγωνα λείπουν."""
    return {k: v[t] for k, (v, t) in plegmata_ifc(f, stoixeia).items()}


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode("utf-8")


def _ypopsifia(f: Any, ola: bool, global_ids: set[str] | None = None) -> list[tuple[Any, str | None]]:
    lista: list[tuple[Any, str | None]] = []
    for el in sorted(
        (e for k in KLASEIS for e in f.by_type(k) if getattr(e, "GlobalId", None)), key=lambda e: str(e.GlobalId)
    ):
        if el.Representation is None or (global_ids is not None and str(el.GlobalId) not in global_ids):
            continue
        ex = exostis_tou(el)
        if ola or ex is not None:
            lista.append((el, ex))
    return lista


def _elaxisto(el: Any, elaxista: dict[str, float]) -> float:
    for k in sorted(elaxista, key=lambda k: (-len(k), k)):
        if el.is_a(k):
            return elaxista[k]
    return ELAXISTO_PAXOS_M


def _keli(x: object) -> str:
    return str(x if x is not None else "—").replace("|", "\\|").replace("\n", " ")


def _kato(tri: Pinakas) -> Any:
    """Προβολή ενός πλέγματος στην κάτοψη (ένωση των τριγώνων)."""
    ps = [Polygon(t[:, :2]) for t in tri if abs(_emvado2d(t)) > 1e-9]
    return shapely.union_all([p.buffer(0) for p in ps]) if ps else Polygon()


def _emvado2d(t: Pinakas) -> float:
    return float(0.5 * ((t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])))


@dataclass(frozen=True)
class DipliPlaka:
    """Δύο πλάκες εξώστη που ακουμπούν σε κάτοψη με ίδια στάθμη κορυφής, και η κοινή τους ακμή."""

    a: Any
    b: Any
    idios_exostis: bool  # ίδια ετικέτα εξώστη (π.χ. κομμάτια κάτω από την ίδια ΠΛΑΚΑ_ΕΞΩΣΤΗ)
    thesi_m: tuple[float, float, float]  # μέσο της κοινής ακμής, στη στάθμη κορυφής
    mikos_m: float  # μήκος της κοινής ακμής


def dipli_plaka(stoixeia: list[tuple[Any, str | None, Pinakas]]) -> list[DipliPlaka]:
    """Ζεύγη πλακών με όνομα εξώστη που ακουμπούν σε κάτοψη (≤ ANOXI_DIPLIS_M) και έχουν ίδια στάθμη κορυφής
    (≤ ANOXI_STATHMIS_M). Η σύγκριση γίνεται ανά στοιχείο: και κομμάτια του ΙΔΙΟΥ εξώστη (ίδια ετικέτα) μετρούν."""
    plakes = [(el, ex, tri) for el, ex, tri in stoixeia if ex is not None and el.is_a("IfcSlab")]
    kato = [(el, ex, float(tri[:, :, 2].max()), _kato(tri)) for el, ex, tri in plakes]
    zeugaria: list[DipliPlaka] = []
    for i, (a, ea, za, pa) in enumerate(kato):
        zoni = pa.buffer(ANOXI_DIPLIS_M)  # μία φορά ανά πλάκα
        for b, eb, zb, pb in kato[i + 1 :]:
            if a is b or abs(za - zb) > ANOXI_STATHMIS_M:
                continue
            if not zoni.intersects(pb):
                continue
            # κοινή ακμή: το κομμάτι του περιγράμματος της b μέσα στη ζώνη της a (εκεί μπαίνει η ένωση, όχι LED)
            akmi = pb.boundary.intersection(zoni)
            kentro = (akmi if not akmi.is_empty else zoni.intersection(pb)).centroid
            z = round(max(za, zb), 3) + 0.0
            zeugaria.append(
                DipliPlaka(
                    a=a,
                    b=b,
                    idios_exostis=ea == eb,
                    thesi_m=(round(float(kentro.x), 3) + 0.0, round(float(kentro.y), 3) + 0.0, z),
                    mikos_m=round(float(akmi.length), 3) + 0.0,
                )
            )
    return zeugaria


_KEIMENA = {
    "EXO-FYLLO": "φύλλο χωρίς πάχος (όλες οι κορυφές σε ένα επίπεδο)",
    "EXO-ANOIXTO": "ανοιχτό πλέγμα: λείπουν όψεις ({akmes} ακμές ορίου, {mikos} m)",
    "EXO-MI-POLLAPLO": "{n} ακμές σε περισσότερα από δύο τρίγωνα (αλληλοκαλυπτόμενα κομμάτια)",
    "EXO-PROSANATOLISMOS": "{n} ακμές με όψεις αντίθετης φοράς",
    "EXO-LEPTO": "πάχος {paxos} m < ελάχιστο {elaxisto} m",
    "EXO-SYGKROUSI": "κοινός όγκος {cm3:.0f} cm³ με {allo} ({allo_onoma}): στερεό μέσα σε άλλο",
    "EXO-DIPLI-PLAKA": "ο εξώστης είναι σπασμένος σε περισσότερες από μία πλάκες (ίδια στάθμη, ακουμπούν)",
    "EXO-DIPLI-PLAKA-GEITONES": "δύο γειτονικοί εξώστες ακουμπούν στην ίδια στάθμη (π.χ. διαχωριστικό διαμερισμάτων)· "
    "έλεγχος αν πρέπει να είναι μία πλάκα",
}


def se_md(d: dict[str, Any]) -> str:
    """Πίνακας ευρημάτων σε Markdown (ίδια δεδομένα με το JSON)."""
    pigi = d["pigi_ifc"]
    s = d["synopsi"]
    grammes = [
        "# Εξώστες — γεωμετρία (ΕΞΩ-ΓΕΩ-01)",
        "",
        f"Πηγή: `{pigi['arxeio']}` · αναθεώρηση {_keli(pigi['anatheorisi'])} · sha256 `{pigi['sha256']}`",
        "",
        f"Στοιχεία {s['stoixeia']} · εξώστες {s['exostes']} · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']}",
        "",
    ]
    if not d["evrimata"]:
        grammes.append("Κανένα εύρημα.")
    else:
        grammes += [
            "| # | Κωδικός | Βαρύτητα | Όροφος | Εξώστης | Κλάση | Στοιχείο | GlobalId | Θέση (m) "
            "| Πάχος m | Περιγραφή |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for i, e in enumerate(d["evrimata"], 1):
            grammes.append(
                f"| {i} | {e['kodikos']} | {e['varytita']} | {_keli(e['orofos'])} | {_keli(e['exostis'])} | "
                f"{e['klasi']} | {_keli(e['onoma'])} | {e['global_id']} | "
                f"{', '.join(f'{x:.3f}' for x in e['thesi_m'])} | {_keli(e['paxos_m'])} | {_keli(e['keimeno'])} |"
            )
    di = d.get("diorthosi")
    if di is not None:
        grammes += [
            "",
            "## Διόρθωση",
            "",
            f"Έξοδος `{di['exodos']['arxeio']}` · sha256 `{di['exodos']['sha256']}` · πάχος {di['paxos_m']} m "
            f"({_keli(di['pigi_paxous'])})",
            "",
        ]
        grammes += [
            f"- διορθώθηκε: {x['global_id']} {_keli(x['onoma'])} · {x['emvado_m2']} m²" for x in di["diorthomena"]
        ]
        grammes += [f"- όχι: {x['global_id']} {_keli(x['onoma'])} · {_keli(x['aitia'])}" for x in di["parakampsi"]]
    if d["anafores"]:
        grammes += ["", "## Αναφορές", ""] + [f"- {_keli(a)}" for a in d["anafores"]]
    return "\n".join(grammes) + "\n"


def _sygkrouseis(sterea: list[tuple[Any, str | None, Plegma]], geometria: dict[int, Pinakas]) -> list[dict[str, Any]]:
    """EXO-SYGKROUSI: ζεύγη κλειστών στερεών του ίδιου ορόφου με κοινό όγκο > ANOXI_OGKOU_M3. Ένα εύρημα ανά
    ζεύγος, στο στοιχείο με το μικρότερο GlobalId (σταθερή σειρά)."""
    ap: list[dict[str, Any]] = []
    ana_orofo: dict[int | None, list[tuple[Any, str | None, Plegma, Stoixeio]]] = {}
    for el, ex, p in sorted(sterea, key=lambda x: str(x[0].GlobalId)):
        orofos = orofos_tou(el)
        st = Stoixeio(kleidi=str(el.GlobalId), tri=geometria[el.id()], stereo=True)
        ana_orofo.setdefault(None if orofos is None else orofos.id(), []).append((el, ex, p, st))
    for omada in ana_orofo.values():
        if len(omada) < 2:
            continue
        kato = np.stack([x[3].kato for x in omada])
        pano = np.stack([x[3].pano for x in omada])
        for i, (el, ex, p, st) in enumerate(omada):
            # διανυσματικό φίλτρο AABB: μόνο κουτιά που επικαλύπτονται πέρα από την ανοχή
            epikalyptei = np.all(np.minimum(pano[i + 1 :], st.pano) - np.maximum(kato[i + 1 :], st.kato) > 0, axis=1)
            for k in np.flatnonzero(epikalyptei):
                allo, _, _, st_allo = omada[i + 1 + int(k)]
                ogkos, kentro = koinos_ogkos(st, st_allo)
                if ogkos <= ANOXI_OGKOU_M3 or kentro is None:
                    continue
                orofos = orofos_tou(el)
                ap.append(
                    {
                        "kodikos": "EXO-SYGKROUSI",
                        "varytita": "sfalma",
                        "global_id": str(el.GlobalId),
                        "klasi": el.is_a(),
                        "onoma": str(el.Name) if el.Name else None,
                        "orofos": str(orofos.Name) if orofos is not None and orofos.Name else None,
                        "exostis": ex,
                        "thesi_m": [round(float(x), 3) + 0.0 for x in kentro],
                        "akmes_oriou": p.akmes_oriou,
                        "mikos_oriou_m": p.mikos_oriou_m,
                        "emvado_m2": p.emvado_m2,
                        "paxos_m": p.paxos_m,
                        "allo_global_id": str(allo.GlobalId),
                        "koinos_ogkos_m3": round(ogkos, 6),
                        "keimeno": _KEIMENA["EXO-SYGKROUSI"].format(
                            cm3=ogkos * 1e6, allo=str(allo.GlobalId), allo_onoma=allo.Name or allo.is_a()
                        ),
                    }
                )
    return ap


def _eurima_akmis(
    kodikos: str, el: Any, exostis: str | None, thesi: list[float], mikos: float, allo: Any, keimeno: str
) -> dict[str, Any]:
    orofos = orofos_tou(el)
    return {
        "kodikos": kodikos,
        "varytita": "proeidopoiisi" if kodikos in _PROEIDOPOIISEIS else "sfalma",
        "global_id": str(el.GlobalId),
        "klasi": el.is_a(),
        "onoma": str(el.Name) if el.Name else None,
        "orofos": str(orofos.Name) if orofos is not None and orofos.Name else None,
        "exostis": exostis,
        "thesi_m": [round(float(x), 3) + 0.0 for x in thesi],
        "akmes_oriou": 0,
        "mikos_oriou_m": round(mikos, 3) + 0.0,
        "emvado_m2": 0.0,
        "paxos_m": None,
        "allo_global_id": str(allo.GlobalId) if allo is not None else None,
        "koinos_ogkos_m3": None,
        "keimeno": keimeno,
    }


def _exoteriko(p: Any) -> Any:
    """Τα εξωτερικά περιγράμματα μιας κάτοψης (χωρίς τις τρύπες: φρεάτια, κλιμακοστάσια)."""
    return shapely.MultiLineString([g.exterior for g in getattr(p, "geoms", [p]) if not g.is_empty])


def akmes(
    plakes_exosti: list[tuple[Any, str | None, Pinakas]],
    plakes_ktiriou: list[tuple[Any, Pinakas]],
    fotistika: list[tuple[Any, Pinakas]],
    monoseis: list[Pinakas],
) -> list[dict[str, Any]]:
    """ΕΞΩ-02 (#187): EXO-LED-ESOTERIKO και EXO-METOPO-ETICS (μόνο ανάγνωση, τρίγωνα σε κόσμο / μέτρα).

    Ακμή που ακουμπά = κομμάτι του περιγράμματος της πλάκας σε απόσταση ≤ ANOXI_DIPLIS_M από άλλη πλάκα (εξώστη ή
    κτιρίου) που επικαλύπτεται καθ' ύψος. Ό,τι μένει είναι η ακμή που δεν ακουμπά: εκεί μπαίνει LED / προφίλ."""
    oles = [(el, tri, _kato(tri), float(tri[:, :, 2].min()), float(tri[:, :, 2].max())) for el, _, tri in plakes_exosti]
    oles += [(el, tri, _kato(tri), float(tri[:, :, 2].min()), float(tri[:, :, 2].max())) for el, tri in plakes_ktiriou]

    def akoumpa(el: Any, z0: float, z1: float) -> Any:
        alles = [p.buffer(ANOXI_DIPLIS_M) for o, _, p, a, b in oles if o is not el and min(z1, b) - max(z0, a) > 1e-3]
        return shapely.union_all(alles) if alles else Polygon()

    ana_led: dict[int, dict[str, Any]] = {}  # ένα εύρημα ανά φωτιστικό: η μεγαλύτερη ακμή που ακουμπά
    fot = [(el, _kato(tri), float(tri[:, :, 2].min()), float(tri[:, :, 2].max())) for el, tri in fotistika]
    for el, ex, _ in plakes_exosti:
        _, _, kato, z0, z1 = next(x for x in oles if x[0] is el)
        esoteriki = kato.boundary.intersection(akoumpa(el, z0, z1))
        if esoteriki.is_empty:
            continue
        for led, pf, f0, f1 in fot:
            if f0 > z1 + YPSOS_LED_M or f1 < z0 - YPSOS_LED_M or not pf.intersects(kato.buffer(ZONI_LED_M)):
                continue
            kommati = esoteriki.intersection(pf.buffer(ZONI_LED_M))
            # ανά συνεχές κομμάτι: κάθε άκρο του LED μέσα στη ζώνη προσθέτει έως ZONI_LED_M (κάθετο σκέλος)
            grammes = [g for g in shapely.get_parts(kommati) if g.geom_type == "LineString" and not g.is_empty]
            synexi = shapely.get_parts(shapely.line_merge(shapely.MultiLineString(grammes))) if grammes else []
            mikos = sum(max(0.0, float(g.length) - 2 * ZONI_LED_M) for g in synexi)
            if mikos <= ELAXISTO_LED_M:
                continue
            if led.id() in ana_led and ana_led[led.id()]["mikos_oriou_m"] >= round(mikos, 3):
                continue
            c = kommati.centroid
            ana_led[led.id()] = _eurima_akmis(
                "EXO-LED-ESOTERIKO",
                led,
                ex,
                [c.x, c.y, f0],
                mikos,
                el,
                f"φωτιστικό κατά μήκος ακμής που ακουμπά ({mikos:.2f} m) της {el.Name or el.GlobalId}: "
                "το LED / προφίλ μπαίνει μόνο στην ακμή που δεν ακουμπά (εξωτερικό περίγραμμα)",
            )
    ap = list(ana_led.values())
    if not monoseis:
        return ap
    for el, _ in plakes_ktiriou:
        _, _, kato, z0, z1 = next(x for x in oles if x[0] is el)
        if z1 - z0 < ELAXISTO_PAXOS_METOPOU_M:
            continue
        zm = (z0 + z1) / 2
        metopo = _exoteriko(kato).difference(akoumpa(el, z0, z1))
        if metopo.is_empty:
            continue
        grammes = [shapely.LineString(s) for m in monoseis for s in _tomi_z(m, zm)]
        kalypsi = shapely.union_all(grammes).buffer(APOSTASI_ETICS_M) if grammes else Polygon()
        akalypto = metopo.difference(kalypsi)
        kommatia = [g for g in getattr(akalypto, "geoms", [akalypto]) if g.length >= ELAXISTO_KENO_ETICS_M]
        if not kommatia:
            continue
        mikos = sum(float(g.length) for g in kommatia)
        megalo = max(kommatia, key=lambda g: g.length)
        c = megalo.interpolate(0.5, normalized=True)
        ap.append(
            _eurima_akmis(
                "EXO-METOPO-ETICS",
                el,
                None,
                [c.x, c.y, zm],
                mikos,
                None,
                f"μέτωπο πλάκας χωρίς ETICS σε {len(kommatia)} κομμάτια, {mikos:.2f} m "
                f"από {float(metopo.length):.2f} m εξωτερικού μετώπου (μεγαλύτερο {float(megalo.length):.2f} m)",
            )
        )
    return ap


def _akmes_ifc(f: Any, lista: list[tuple[Any, str | None]], geometria: dict[int, Pinakas]) -> list[dict[str, Any]]:
    """Συλλογή στοιχείων για τα ``akmes``: πλάκες εξώστη (από τη λίστα), όλες οι άλλες IfcSlab, IfcLightFixture και
    μονώσεις (ίδιος κανόνας με τον ΘΚΕ, ``keluphos.einai_monosi``)."""
    exostes_id = {el.id() for el, ex in lista if ex is not None and el.is_a("IfcSlab")}
    ktirio = sorted(
        (e for e in f.by_type("IfcSlab") if e.Representation is not None and e.id() not in exostes_id),
        key=lambda e: str(e.GlobalId),
    )
    fotistika = sorted((e for e in f.by_type("IfcLightFixture") if e.Representation), key=lambda e: str(e.GlobalId))
    monoseis = sorted(
        (
            e
            for k in ("IfcCovering", "IfcBuildingElementProxy", "IfcPlate", "IfcWall", "IfcMember")
            for e in f.by_type(k)
            if e.Representation is not None and einai_monosi(e)
        ),
        key=lambda e: str(e.GlobalId),
    )
    nea = _trigona(f, [e for e in (*ktirio, *fotistika, *monoseis) if e.id() not in geometria])
    g = {**geometria, **nea}
    return akmes(
        [(el, ex, g[el.id()]) for el, ex in lista if el.id() in exostes_id and el.id() in g],
        [(e, g[e.id()]) for e in ktirio if e.id() in g],
        [(e, g[e.id()]) for e in fotistika if e.id() in g],
        [g[e.id()] for e in monoseis if e.id() in g],
    )


def exagogi(
    ifc: Path,
    anatheorisi: str | None = None,
    *,
    ola: bool = False,
    elaxista: dict[str, float] | None = None,
    pigi_paxous: str | None = None,
    diorthosi: dict[str, Any] | None = None,
) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει την αναφορά. Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    elaxista = dict(elaxista or {})
    if elaxista and not (pigi_paxous or "").strip():
        raise ValueError("τα ελάχιστα πάχη θέλουν παραπομπή (σχέδιο / στατική μελέτη): δώσε pigi_paxous")
    for k, v in elaxista.items():
        if not k.startswith("Ifc") or not v > 0:
            raise ValueError(f"μη έγκυρο ελάχιστο πάχος: {k}={v}")
    f = ifcopenshell.open(str(ifc))
    lista = _ypopsifia(f, ola)
    geometria = _trigona(f, [e for e, _ in lista])
    anafores: list[str] = []
    xoris = [str(e.GlobalId) for e, _ in lista if e.id() not in geometria]
    if xoris:
        anafores.append(f"EXO-XORIS-SXHMA: {len(xoris)} στοιχεία χωρίς γεωμετρία δεν ελέγχθηκαν")
    if not lista and not ola:
        anafores.append("EXO-XORIS-EXOSTES: κανένα στοιχείο δεν αναγνωρίστηκε ως εξώστης· δοκίμασε με --ola")
    evrimata: list[dict[str, Any]] = []
    sterea: list[tuple[Any, str | None, Plegma]] = []
    for el, ex in lista:
        if el.id() not in geometria:
            continue
        el_m = _elaxisto(el, elaxista)
        p = metrisi(geometria[el.id()])
        if p.kleisto and not p.epipedo and p.trigona:
            sterea.append((el, ex, p))
        orofos = orofos_tou(el)
        for k in kodikoi_plegmatos(p, el_m):
            keimeno = _KEIMENA[k].format(
                akmes=p.akmes_oriou,
                mikos=p.mikos_oriou_m,
                n=p.akmes_mi_pollaples if k == "EXO-MI-POLLAPLO" else p.antitheti_fora,
                paxos=p.paxos_m,
                elaxisto=el_m,
            )
            evrimata.append(
                {
                    "kodikos": k,
                    "varytita": "proeidopoiisi" if k in _PROEIDOPOIISEIS else "sfalma",
                    "global_id": str(el.GlobalId),
                    "klasi": el.is_a(),
                    "onoma": str(el.Name) if el.Name else None,
                    "orofos": str(orofos.Name) if orofos is not None and orofos.Name else None,
                    "exostis": ex,
                    "thesi_m": list(p.kentro),
                    "akmes_oriou": p.akmes_oriou,
                    "mikos_oriou_m": p.mikos_oriou_m,
                    "emvado_m2": p.emvado_m2,
                    "paxos_m": p.paxos_m,
                    "allo_global_id": None,
                    "koinos_ogkos_m3": None,
                    "keimeno": keimeno,
                }
            )
    evrimata += _sygkrouseis(sterea, geometria)
    me_geometria = sum(1 for e, _ in lista if e.id() in geometria)
    if len(sterea) < me_geometria:
        anafores.append(
            f"EXO-SYGKROUSI-MERIKO: ο κοινός όγκος ελέγχθηκε μόνο σε {len(sterea)}/{me_geometria} στοιχεία "
            "(κλειστά στερεά)· τα ανοιχτά / μη πολλαπλά δεν ελέγχονται για σύγκρουση"
        )
    for dp in dipli_plaka([(e, x, geometria[e.id()]) for e, x in lista if e.id() in geometria]):
        a, b = dp.a, dp.b
        orofos_a = orofos_tou(a)
        keimeno_dp = _KEIMENA["EXO-DIPLI-PLAKA" if dp.idios_exostis else "EXO-DIPLI-PLAKA-GEITONES"]
        evrimata.append(
            {
                "kodikos": "EXO-DIPLI-PLAKA",
                "varytita": "proeidopoiisi",
                "global_id": str(a.GlobalId),
                "klasi": a.is_a(),
                "onoma": str(a.Name) if a.Name else None,
                "orofos": str(orofos_a.Name) if orofos_a is not None and orofos_a.Name else None,
                "exostis": exostis_tou(a),
                "thesi_m": list(dp.thesi_m),
                "akmes_oriou": 0,
                "mikos_oriou_m": dp.mikos_m,
                "emvado_m2": 0.0,
                "paxos_m": None,
                "allo_global_id": str(b.GlobalId),
                "koinos_ogkos_m3": None,
                "idios_exostis": dp.idios_exostis,
                "keimeno": f"{keimeno_dp} — μαζί με {b.GlobalId} ({exostis_tou(b)}), κοινή ακμή {dp.mikos_m} m",
            }
        )
    evrimata += _akmes_ifc(f, lista, geometria)
    evrimata.sort(key=lambda e: (e["orofos"] or "", e["exostis"] or "", e["global_id"], KODIKOI.index(e["kodikos"])))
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
        "parametroi": {
            "ola": ola,
            "klaseis": list(KLASEIS),
            "lexeis_exosti": list(LEXEIS_EXOSTI),
            "elaxisto_paxos_m": ELAXISTO_PAXOS_M,
            "elaxista_ana_klasi_m": dict(sorted(elaxista.items())),
            "pigi_paxous": pigi_paxous,
            "anoxi_koryfis_m": ANOXI_KORYFIS_M,
            "anoxi_epipedou_m": ANOXI_EPIPEDOU_M,
            "anoxi_ogkou_m3": ANOXI_OGKOU_M3,
            "zoni_led_m": ZONI_LED_M,
            "ypsos_led_m": YPSOS_LED_M,
            "elaxisto_led_m": ELAXISTO_LED_M,
            "elaxisto_paxos_metopou_m": ELAXISTO_PAXOS_METOPOU_M,
            "apostasi_etics_m": APOSTASI_ETICS_M,
            "elaxisto_keno_etics_m": ELAXISTO_KENO_ETICS_M,
        },
        "synopsi": {
            "stoixeia": len(lista),
            "exostes": len({x for _, x in lista if x is not None}),
            "ana_kodiko": {k: sum(1 for e in evrimata if e["kodikos"] == k) for k in KODIKOI},
            "sfalmata": sum(1 for e in evrimata if e["varytita"] == "sfalma"),
            "proeidopoiiseis": sum(1 for e in evrimata if e["varytita"] == "proeidopoiisi"),
        },
        "evrimata": evrimata,
        "diorthosi": diorthosi,
        "anafores": sorted(anafores),
    }
    lathi = epikyrosi(dedomena)
    if lathi:  # pragma: no cover - φύλακας: το σχήμα και ο κώδικας αλλάζουν μαζί
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:5]))
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena), md=se_md(dedomena).encode("utf-8"))


def _elegxos_fakelou(fakelos: Path) -> Path:
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    return fakelos


def idio_arxeio(a: Path, b: Path) -> bool:
    """Ίδιο αρχείο: ίδια διαδρομή ή ίδιο αρχείο στον δίσκο (hardlink / symlink: `Path.samefile`)."""
    if a.resolve() == b.resolve():
        return True
    return a.exists() and b.exists() and a.samefile(b)


def grapse(a: Apotelesma, fakelos: Path, *, force: bool = False, eisodos: Path | None = None) -> list[Path]:
    """Γράφει JSON, Markdown και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public», αρχεία που υπάρχουν
    χωρίς `force` και (πάντα) έξοδο που είναι το ίδιο αρχείο με το IFC `eisodos`."""
    fakelos = _elegxos_fakelou(fakelos)
    exodoi = [fakelos / n for n in (ARXEIO, ARXEIO_MD, f"{ARXEIO}.sha256")]
    if eisodos is not None and any(idio_arxeio(e, Path(eisodos)) for e in exodoi):
        raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {eisodos} (ούτε με --force)")
    yparxoun = [e for e in exodoi if e.exists()]
    if yparxoun and not force:
        raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(a.periexomeno)
    md = fakelos / ARXEIO_MD
    md.write_bytes(a.md)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [p, md, athroisma]


# ---------------------------------------------------------------- διόρθωση


def _perigramma(topika: Pinakas) -> Polygon | str:
    """Ένωση των τριγώνων (τοπικό σύστημα, μέτρα) σε ένα απλό πολύγωνο· αλλιώς η αιτία."""
    kommatia = [Polygon(t[:, :2]) for t in topika]
    enosi = shapely.union_all([k for k in kommatia if k.is_valid and k.area > 1e-10])
    enosi = shapely.set_precision(enosi, 1e-6)
    if not isinstance(enosi, Polygon) or enosi.is_empty:
        return "πολλά ξεχωριστά κομμάτια"
    if enosi.interiors:
        return "περίγραμμα με τρύπες"
    return orient(enosi.simplify(1e-6), 1.0)


def _antikatastasi(f: Any, el: Any, palia: Any, nea: Any) -> None:
    nea.RepresentationIdentifier = palia.RepresentationIdentifier or "Body"
    styl = [s.Styles for it in palia.Items for s in (getattr(it, "StyledByItem", None) or [])]
    for st in styl[:1]:
        for item in nea.Items:
            f.create_entity("IfcStyledItem", Item=item, Styles=st)
    for ly in sorted(
        {ly for obj in [palia, *palia.Items] for a in ("LayerAssignments", "LayerAssignment")
         for ly in (getattr(obj, a, None) or [])},
        key=lambda x: x.id(),
    ):  # fmt: skip
        ly.AssignedItems = [x for x in ly.AssignedItems if x != palia and x not in palia.Items] + [nea]
    ifcopenshell.api.geometry.unassign_representation(f, product=el, representation=palia)
    ifcopenshell.api.geometry.remove_representation(f, representation=palia)
    ifcopenshell.api.geometry.assign_representation(f, product=el, representation=nea)


def diorthosi(
    eisodos: Path,
    exodos: Path,
    paxos_m: float,
    pigi_paxous: str,
    *,
    ola: bool = False,
    global_ids: list[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Δίνει πάχος στις οριζόντιες IfcSlab-φύλλα εξωστών και γράφει ΝΕΟ IFC. Επιστρέφει την εγγραφή της αναφοράς."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    if idio_arxeio(exodos, eisodos):
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    if exodos.exists() and not force:
        raise ValueError(f"υπάρχει ήδη {exodos} (--force για αντικατάσταση)")
    _elegxos_fakelou(exodos.parent)
    if not paxos_m > 0:
        raise ValueError(f"το πάχος πρέπει να είναι θετικό: {paxos_m}")
    if not pigi_paxous.strip():
        raise ValueError("το πάχος θέλει παραπομπή (σχέδιο / στατική μελέτη): δώσε pigi_paxous")
    f = ifcopenshell.open(str(eisodos))
    klimaka = float(uun.calculate_unit_scale(f))
    lista = _ypopsifia(f, ola, set(global_ids) if global_ids else None)
    geometria = _trigona(f, [e for e, _ in lista])
    diorthomena: list[dict[str, Any]] = []
    parakampsi: list[dict[str, Any]] = []

    def oxi(el: Any, aitia: str) -> None:
        parakampsi.append({"global_id": str(el.GlobalId), "onoma": el.Name, "aitia": aitia})

    for el, _ in lista:
        if el.id() not in geometria:
            continue
        tri = geometria[el.id()]
        p = metrisi(tri)
        if not p.epipedo or not p.trigona:
            continue
        if not el.is_a("IfcSlab"):
            oxi(el, f"{el.is_a()}: αυτόματη διόρθωση μόνο για IfcSlab")
            continue
        if abs(p.kathetos[2]) < ANOXI_ORIZONTIOU:
            oxi(el, "κεκλιμένο φύλλο")
            continue
        palia = urep.get_representation(el, "Model", "Body")
        if palia is None:
            oxi(el, "χωρίς αναπαράσταση Model/Body")
            continue
        if any(it.is_a("IfcMappedItem") for it in palia.Items) or len(el.Representation.ShapeOfProduct or []) > 1:
            oxi(el, "κοινή ή mapped αναπαράσταση")
            continue
        m = np.asarray(upl.get_local_placement(el.ObjectPlacement), dtype=np.float64)
        m[:3, 3] *= klimaka
        anti = np.linalg.inv(m)
        topika = (tri.reshape(-1, 3) @ anti[:3, :3].T + anti[:3, 3]).reshape(-1, 3, 3)
        if float(np.ptp(topika[:, :, 2])) > ANOXI_EPIPEDOU_M:
            oxi(el, "όχι οριζόντιο στο τοπικό σύστημα του στοιχείου")
            continue
        perigramma = _perigramma(topika)
        if isinstance(perigramma, str):
            oxi(el, perigramma)
            continue
        z0 = round(float(topika[:, :, 2].mean()), 6) + 0.0
        polyline = [(round(x, 6) + 0.0, round(y, 6) + 0.0) for x, y in perigramma.exterior.coords]
        nea = ifcopenshell.api.geometry.add_slab_representation(
            f, context=palia.ContextOfItems, depth=paxos_m, offset=z0 - paxos_m, polyline=polyline
        )
        _antikatastasi(f, el, palia, nea)
        diorthomena.append(
            {
                "global_id": str(el.GlobalId),
                "onoma": el.Name,
                "emvado_m2": round(float(perigramma.area), 4) + 0.0,
                "z_topiko_m": z0,
            }
        )
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    return {
        "eisodos": {"arxeio": eisodos.name, "sha256": _md(eisodos, "sha256")},
        "exodos": {"arxeio": exodos.name, "sha256": _md(exodos, "sha256")},
        "paxos_m": paxos_m,
        "pigi_paxous": pigi_paxous,
        "diorthomena": diorthomena,
        "parakampsi": parakampsi,
    }
