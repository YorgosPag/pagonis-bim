"""ΘΚΕ-01 (φάση 1): συνέχεια της θερμομόνωσης στο κέλυφος, από τη γεωμετρία του IFC (κόσμος, μέτρα).

Μόνωση = IfcCovering με PredefinedType INSULATION, ή στοιχείο που το όνομα, ο τύπος (ObjectType), το υλικό ή το
PGH_C4D.Layer_C4D του περιέχει λέξη του LEXEIS_MONOSIS (`einai_monosi`).

- THKE-KENO (σφάλμα): γυμνό σκυρόδεμα προς τον εξωτερικό αέρα κάτω από θερμαινόμενη πλάκα. «Πλάκα κελύφους» =
  IfcSlab που δεν είναι IsExternal=True και έχει μόνωση κάτω από μέρος της κάτω επιφάνειάς της. Ελέγχονται οι όψεις
  των IfcBeam / IfcColumn / IfcSlab με κάθετη προς τα κάτω ή στο πλάι, σε πλέγμα σημείων ανά VIMA_M, που βρίσκονται
  κάτω από την κάτω επιφάνεια πλάκας κελύφους σε απόσταση ≤ ELAXISTO_MIKOS_M (ακτίνα προς τα πάνω). Σημείο μέσα σε
  άλλο στερεό (επαφή) παραλείπεται· σημείο μέσα σε μόνωση ή με μόνωση σε απόσταση ≤ AKTINA_M κατά την κάθετη
  καλύπτεται. Γυμνό εμβαδό > ANOXI_EMVADOU_M2 ανά συνεκτική περιοχή ⇒ εύρημα.
- THKE-EPIKALYPSI (σφάλμα): δύο στερεά μόνωσης με κοινό όγκο > ANOXI_OGKOU_M3 (κέντρα κελιών πλέγματος μέσα στην
  τομή των περιβαλλόντων κουτιών, έλεγχος «μέσα» με ισοτιμία τομών ακτίνας).
- THKE-SYMPIPTOUSA (προειδοποίηση): όψη μόνωσης στο ίδιο επίπεδο (≤ ANOXI_EPIPEDOU_M) και με ίδια φορά κάθετης με
  όψη άλλου στοιχείου, με κοινό εμβαδό > ANOXI_EMVADOU_M2 (z-fighting). Αντίθετες κάθετες = κανονική επαφή.
- THKE-FETA (σφάλμα): στοιχείο μόνωσης με ισοδύναμο πάχος 2V/A < ELAXISTO_PAXOS_M (V με το θεώρημα της απόκλισης,
  A το εμβαδό της επιφάνειας· για φύλλο ≈ το πάχος του): λεπτή φέτα από κοπή ή άχρηστο υπόλειμμα.
- THKE-SYGKROUSI (σφάλμα): στοιχείο μόνωσης με κοινό όγκο > ANOXI_OGKOU_M3 με άλλο στοιχείο που δεν είναι μόνωση
  (σκληρή σύγκρουση: θερμοπρόσοψη μέσα σε διακοσμητικό, μόνωση μέσα στο σκυρόδεμα). Ίδιος πυρήνας όγκου με το
  THKE-EPIKALYPSI. Επαφή χωρίς κοινό όγκο δεν μετρά.

Όρια φάσης 1: πλάκα κελύφους χωρίς καθόλου μόνωση από κάτω δεν αναγνωρίζεται (θέλει IfcSpace / θερμαινόμενους
χώρους, επόμενη φάση)· εξώστης χωρίς IsExternal=True με λωρίδα μόνωσης μετρά ως πλάκα κελύφους· μέτωπα πλακών,
τοίχοι, επιπεδότητα ETICS, διπλά PGH_ID και πρόβολοι δεν ελέγχονται ακόμη. Τα στερεά πρέπει να είναι κλειστά.
Ίδιο IFC ⇒ ίδια bytes (σταθερή σειρά, στρογγύλεμα στο χιλιοστό, καμία ώρα εκτέλεσης).
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterator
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

from ..dedomena3d.stathmes import orofos_tou
from ..plegma import plegmata as plegmata_ifc

EKDOSI_SXHMATOS = 4
PROSARMOGEAS = "pagonis_bim.keluphos 1.0"
ARXEIO = "keluphos.json"
ARXEIO_MD = "keluphos.md"
SXHMA = "keluphos.schema.json"
ELAXISTO_MIKOS_M = 1.00  # Κ-104 σημ. 2: «flank insulation» του μοντέλου αναφοράς PHI (1,00 m)
PIGI_MIKOUS = "Κ-104 σημ. 2 · PHI certification criteria column / wall junctions §3 (flank insulation 1,00 m)"
VIMA_M = 0.10  # πλέγμα δειγμάτων στις όψεις
VIMA_ANIXNEYSIS_M = 0.50  # αραιότερο πλέγμα για την αναγνώριση της πλάκας κελύφους
AKTINA_M = 0.30  # μέγιστη απόσταση μόνωσης κατά την κάθετη
ANOXI_EMVADOU_M2 = 0.01
ANOXI_OGKOU_M3 = 1e-5  # 10 cm³
ELAXISTO_PAXOS_M = 0.01  # φέτα: ισοδύναμο πάχος κάτω από 1 εκ. (προσθήκη του Γιώργου στο #90, 19/12/2026)
ANOXI_EPIPEDOU_M = 0.001
VIMA_OGKOU_M = 0.02
LEXEIS_MONOSIS = ("ΘΕΡΜΟΠΡΟΣΟΨ", "ΘΕΡΜΟΜΟΝΩΣ", "ΜΟΝΩΣ", "ΠΕΤΡΟΒΑΜΒΑΚ", "INSULATION", "ETICS", "EPS", "XPS")
_AKRIVEIS = ("ETICS", "EPS", "XPS")  # μόνο ως ολόκληρη λέξη (όχι «STEPS»)
_TAIRIASMA = re.compile(
    "(?<![A-ZΑ-Ω0-9])(" + "|".join(x if x not in _AKRIVEIS else f"{x}(?![A-Z0-9])" for x in LEXEIS_MONOSIS) + ")"
)
_FERONTA = ("IfcBeam", "IfcColumn", "IfcSlab")
_STEREA = ("IfcBeam", "IfcColumn", "IfcSlab", "IfcWall", "IfcFooting", "IfcMember", "IfcPlate", "IfcPile", "IfcRoof")
KODIKOI = (
    "THKE-KENO",
    "THKE-EPIKALYPSI",
    "THKE-SYGKROUSI",
    "THKE-FETA",
    "THKE-SYMPIPTOUSA",
    "THKE-AKALYPTO-FERON",
    "THKE-GONIA",
    "THKE-LAMELA-ARMOS",
    "THKE-AVEVAIO",
)
_APAGOREYMENOS_FAKELOS = "public"
_EPS = 1e-3  # μετατόπιση της αρχής της ακτίνας από την όψη
_KELI_M = 2.0  # πλακίδια χώρου για το προφιλτράρισμα
_SYNDESI_M = 0.25  # κελιά για τις συνεκτικές περιοχές κενού
_KATEYTHYNSI = np.array([0.5773503, 0.5773492, 0.5773514])  # λοξή, για τον έλεγχο «μέσα» (ισοτιμία)
_MEGETHOS_OMADAS = 200_000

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
class Stoixeio:
    """Ένα στοιχείο για τον έλεγχο: τρίγωνα (n, 3, 3) σε μέτρα, κόσμος, και η κατάταξή του."""

    kleidi: str
    tri: Pinakas
    monosi: bool = False
    feron: bool = False
    plaka: bool = False
    stereo: bool = False
    ektos: bool = False
    ypostroma: bool = False  # φέρον στοιχείο ή εξωτερικός τοίχος: όψεις που θέλουν μόνωση (Κ1, #188)
    empodio: bool = False  # εμπόδιο για το «έξω» (στερεό ή κούφωμα· όχι μόνωση)
    provolos: bool = False  # εξώστης / πρόβολος: εκτός Κ1–Κ3, μόνο στη λίστα provoloi_ektos

    @property
    def kato(self) -> Pinakas:
        return np.asarray(self.tri.reshape(-1, 3).min(axis=0), dtype=np.float64)

    @property
    def pano(self) -> Pinakas:
        return np.asarray(self.tri.reshape(-1, 3).max(axis=0), dtype=np.float64)


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


def tairiazei_monosi(keimeno: str | None) -> bool:
    """Λέξη μόνωσης στο κείμενο (χωρίς τόνους, κεφαλαία· «ΥΓΡΟΜΟΝΩΣΗ» / «ΗΧΟΜΟΝΩΣΗ» δεν μετρούν)."""
    if not keimeno:
        return False
    xoris = "".join(c for c in unicodedata.normalize("NFD", keimeno) if not unicodedata.combining(c))
    return _TAIRIASMA.search(xoris.upper()) is not None


def einai_monosi(el: Any) -> bool:
    """IfcCovering.INSULATION, ή λέξη μόνωσης στο όνομα / ObjectType / υλικό / PGH_C4D.Layer_C4D."""
    if el.is_a("IfcCovering") and getattr(el, "PredefinedType", None) == "INSULATION":
        return True
    keimena = [getattr(el, "Name", None), getattr(el, "ObjectType", None)]
    keimena += [getattr(m, "Name", None) for m in uel.get_materials(el)]
    layer = uel.get_pset(el, "PGH_C4D", "Layer_C4D")
    keimena.append(layer if isinstance(layer, str) else None)
    return any(tairiazei_monosi(k) for k in keimena)


# ---------------------------------------------------------------- γεωμετρία (numpy)


def _kathetoi(tri: Pinakas) -> tuple[Pinakas, Pinakas]:
    """Μοναδιαίες κάθετες (n, 3) και εμβαδά (n,)."""
    c = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    m = np.linalg.norm(c, axis=1)
    n = c / np.where(m > 0, m, 1.0)[:, None]
    return n, m / 2


def deigmata(tri: Pinakas, vima: float) -> tuple[Pinakas, Pinakas, NDArray[np.int64]]:
    """Κέντρα ισεμβαδικής υποδιαίρεσης κάθε τριγώνου (k² μέρη, πλευρά ≤ vima): (σημεία, βάρη m², δείκτης τριγώνου)."""
    _, emv = _kathetoi(tri)
    akmes = np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2).max(axis=1)
    k = np.clip(np.ceil(akmes / vima), 1, 200).astype(np.int64)
    simeia, vari, deiktes = [], [], []
    for kk in np.unique(k[emv > 1e-12]):
        idx = np.nonzero((k == kk) & (emv > 1e-12))[0]
        b = [((i + 1 / 3) / kk, (j + 1 / 3) / kk) for i in range(kk) for j in range(kk - i)]
        b += [((i + 2 / 3) / kk, (j + 2 / 3) / kk) for i in range(kk - 1) for j in range(kk - 1 - i)]
        bb = np.asarray(b)
        t = tri[idx]
        p = (
            t[:, None, 0]
            + bb[None, :, :1] * (t[:, None, 1] - t[:, None, 0])
            + bb[None, :, 1:] * (t[:, None, 2] - t[:, None, 0])
        )
        simeia.append(p.reshape(-1, 3))
        vari.append(np.repeat(emv[idx] / (kk * kk), len(bb)))
        deiktes.append(np.repeat(idx, len(bb)))
    if not simeia:
        return np.zeros((0, 3)), np.zeros(0), np.zeros(0, dtype=np.int64)
    return np.concatenate(simeia), np.concatenate(vari), np.concatenate(deiktes)


def _tomes(o: Pinakas, d: Pinakas, tri: Pinakas, anoxi: float) -> Pinakas:
    """Möller–Trumbore: (P, T) απόσταση t κατά μήκος της ακτίνας (o, d), inf χωρίς τομή."""
    a = tri[:, 0]
    e1 = tri[:, 1] - a
    e2 = tri[:, 2] - a
    p = np.cross(d[:, None, :], e2[None, :, :])
    det = np.einsum("ptk,tk->pt", p, e1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = o[:, None, :] - a[None, :, :]
    u = np.einsum("ptk,ptk->pt", s, p) * inv
    q = np.cross(s, e1[None, :, :])
    v = np.einsum("ptk,pk->pt", q, d) * inv
    t = np.einsum("ptk,tk->pt", q, e2) * inv
    xtypa = ok & (u >= -anoxi) & (v >= -anoxi) & (u + v <= 1 + anoxi)
    return np.asarray(np.where(xtypa, t, np.inf), dtype=np.float64)


def _omades(p: int, t: int) -> Iterator[slice]:
    vima = max(1, _MEGETHOS_OMADAS // max(1, t))
    for i in range(0, p, vima):
        yield slice(i, i + vima)


def _plakidia(o: Pinakas) -> Iterator[tuple[NDArray[np.int64], Pinakas, Pinakas]]:
    """Ομάδες σημείων ανά κύβο _KELI_M: (δείκτες, κάτω γωνία, πάνω γωνία του κύβου)."""
    if not len(o):
        return
    kleidia = np.floor(o / _KELI_M).astype(np.int64)
    monadika, antistr = np.unique(kleidia, axis=0, return_inverse=True)
    seira = np.argsort(antistr.ravel(), kind="stable")
    omades = np.split(seira, np.cumsum(np.bincount(antistr.ravel()))[:-1])
    for k, idx in zip(monadika, omades, strict=True):
        yield idx, k * _KELI_M, (k + 1) * _KELI_M


def aktina_xtypa(o: Pinakas, d: Pinakas, tri: Pinakas, mikos: float) -> NDArray[np.bool_]:
    """Για κάθε ακτίνα: τέμνει τρίγωνο σε 0 < t ≤ mikos; Τα τρίγωνα φιλτράρονται ανά πλακίδιο χώρου."""
    ap = np.zeros(len(o), dtype=bool)
    if not len(tri):
        return ap
    tk, tp = tri.min(axis=1), tri.max(axis=1)
    for idx, k, p in _plakidia(o):
        m = np.all((tp >= k - mikos) & (tk <= p + mikos), axis=1)
        if not m.any():
            continue
        t_ = tri[m]
        for s in _omades(len(idx), len(t_)):
            i = idx[s]
            t = _tomes(o[i], d[i], t_, 1e-9)
            ap[i] = ((t > 1e-9) & (t <= mikos)).any(axis=1)
    return ap


def mesa_se(o: Pinakas, sterea: list[Stoixeio]) -> NDArray[np.int64]:
    """Δείκτης του (πρώτου) στερεού που περιέχει κάθε σημείο, -1 αλλιώς (ισοτιμία τομών λοξής ακτίνας)."""
    ap = np.full(len(o), -1, dtype=np.int64)
    if not sterea or not len(o):
        return ap
    kato = np.array([s.kato for s in sterea])
    pano = np.array([s.pano for s in sterea])
    for idx, k, p in _plakidia(o):
        ypopsifia = np.nonzero(np.all((pano >= k) & (kato <= p), axis=1))[0]
        for j in ypopsifia:
            i = idx[(ap[idx] < 0) & np.all((o[idx] >= kato[j]) & (o[idx] <= pano[j]), axis=1)]
            if not len(i):
                continue
            tri = sterea[j].tri
            for s in _omades(len(i), len(tri)):
                ii = i[s]
                d = np.broadcast_to(_KATEYTHYNSI, (len(ii), 3))
                t = _tomes(o[ii], d, tri, 0.0)
                peritto = (np.isfinite(t) & (t > 0)).sum(axis=1) % 2 == 1
                ap[ii[peritto]] = j
    return ap


def _perioxes(p: Pinakas, w: Pinakas) -> list[tuple[float, Pinakas]]:
    """Συνεκτικές περιοχές (κελιά _SYNDESI_M, 26 γείτονες): (εμβαδό, κέντρο βάρους)."""
    return [(e, k) for e, k, _ in perioxes_me_deiktes(p, w)]


def perioxes_me_deiktes(p: Pinakas, w: Pinakas) -> list[tuple[float, Pinakas, NDArray[np.int64]]]:
    """Όπως η ``_perioxes``, με τους δείκτες των δειγμάτων κάθε περιοχής."""
    kelia: dict[tuple[int, ...], list[int]] = {}
    for i, k in enumerate(map(tuple, np.floor(p / _SYNDESI_M).astype(np.int64).tolist())):
        kelia.setdefault(k, []).append(i)
    episkeftike: set[tuple[int, ...]] = set()
    ap: list[tuple[float, Pinakas, NDArray[np.int64]]] = []
    for arxi in sorted(kelia):
        if arxi in episkeftike:
            continue
        episkeftike.add(arxi)
        oura, meli = [arxi], []
        while oura:
            c = oura.pop()
            meli.extend(kelia[c])
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        g = (c[0] + dx, c[1] + dy, c[2] + dz)
                        if g in kelia and g not in episkeftike:
                            episkeftike.add(g)
                            oura.append(g)
        m = np.asarray(sorted(meli), dtype=np.int64)
        e = float(w[m].sum())
        ap.append((e, (p[m] * w[m, None]).sum(axis=0) / e, m))
    return ap


def _thesi(p: Pinakas) -> list[float]:
    return [round(float(x), 3) + 0.0 for x in p]


# ---------------------------------------------------------------- οι τρεις έλεγχοι


def _plakes_keluphous(st: list[Stoixeio], monoseis: list[Stoixeio], tri_mon: Pinakas) -> list[Stoixeio]:
    ap = []
    for s in st:
        if not s.plaka or s.monosi or s.ektos:
            continue
        n, _ = _kathetoi(s.tri)
        kato = s.tri[n[:, 2] < -0.5]
        p, _, ti = deigmata(kato, VIMA_ANIXNEYSIS_M)
        if not len(p):
            continue
        o = p + n[n[:, 2] < -0.5][ti] * _EPS
        if (mesa_se(o, monoseis) >= 0).any() or aktina_xtypa(o, n[n[:, 2] < -0.5][ti], tri_mon, AKTINA_M).any():
            ap.append(s)
    return ap


def _aveveo(s: Stoixeio) -> dict[str, Any]:
    p = s.tri.reshape(-1, 3)
    kentro = (p.min(axis=0) + p.max(axis=0)) / 2
    return {
        "kodikos": "THKE-AVEVAIO",
        "global_ids": [s.kleidi],
        "thesi_m": _thesi(kentro),
        "emvado_m2": None,
        "ogkos_m3": None,
        "keimeno": "κλειστός χώρος από πάνω, μερικώς ανοιχτό περιβάλλον από κάτω (1–2 από 8 ακτίνες): "
        "δεν αναγνωρίστηκε ως κέλυφος",
    }


def _keno(
    st: list[Stoixeio], keluphos: list[Stoixeio], monoseis: list[Stoixeio], tri_mon: Pinakas
) -> tuple[list[dict[str, Any]], int]:
    tri_kel_list = []
    for s in keluphos:
        n, _ = _kathetoi(s.tri)
        tri_kel_list.append(s.tri[n[:, 2] < -0.5])
    tri_kel = np.concatenate(tri_kel_list)
    zk, zp = float(tri_kel[:, :, 2].min()) - ELAXISTO_MIKOS_M, float(tri_kel[:, :, 2].max())
    sterea = [s for s in st if s.stereo and not s.monosi]
    evrimata: list[dict[str, Any]] = []
    deigmata_ola = 0
    for s in st:
        if not s.feron or s.monosi:
            continue
        n, _ = _kathetoi(s.tri)
        m = (n[:, 2] < 0.5) & (s.tri[:, :, 2].max(axis=1) >= zk) & (s.tri[:, :, 2].min(axis=1) <= zp)
        if not m.any():
            continue
        p, w, ti = deigmata(s.tri[m], VIMA_M)
        nn = n[m][ti]
        o = p + nn * _EPS
        pano = np.broadcast_to(np.array([0.0, 0.0, 1.0]), o.shape)
        zoni = aktina_xtypa(o, pano, tri_kel, ELAXISTO_MIKOS_M)
        o, nn, p, w = o[zoni], nn[zoni], p[zoni], w[zoni]
        if not len(o):
            continue
        mesa = mesa_se(o, sterea)
        eleftera = (mesa < 0) | (mesa == next((j for j, x in enumerate(sterea) if x is s), -2))
        o, nn, p, w = o[eleftera], nn[eleftera], p[eleftera], w[eleftera]
        deigmata_ola += len(o)
        kalyptetai = (mesa_se(o, monoseis) >= 0) | aktina_xtypa(o, nn, tri_mon, AKTINA_M)
        for emv, kentro in _perioxes(p[~kalyptetai], w[~kalyptetai]):
            if emv > ANOXI_EMVADOU_M2:
                evrimata.append(
                    {
                        "kodikos": "THKE-KENO",
                        "global_ids": [s.kleidi],
                        "thesi_m": _thesi(kentro),
                        "emvado_m2": round(emv, 3),
                        "ogkos_m3": None,
                        "keimeno": (
                            f"γυμνή επιφάνεια {emv:.2f} m² προς τον εξωτερικό αέρα, σε ζώνη {ELAXISTO_MIKOS_M:.2f} m "
                            f"κάτω από θερμαινόμενη πλάκα, χωρίς μόνωση σε απόσταση ≤ {AKTINA_M:.2f} m"
                        ),
                    }
                )
    return evrimata, deigmata_ola


def koinos_ogkos(a: Stoixeio, b: Stoixeio) -> tuple[float, Pinakas | None]:
    """Κοινός όγκος δύο κλειστών στερεών (m³) και κέντρο του: κέντρα κελιών πλέγματος (≤ VIMA_OGKOU_M, ≤ 25 ανά
    άξονα) στην τομή των κουτιών, έλεγχος «μέσα» με ισοτιμία τομών. Κουτιά που απλώς ακουμπούν ⇒ (0, None)."""
    kk = np.maximum(a.kato, b.kato)
    pp = np.minimum(a.pano, b.pano)
    if not np.all(pp - kk > ANOXI_EPIPEDOU_M):
        return 0.0, None
    plithos = np.clip(np.ceil((pp - kk) / VIMA_OGKOU_M), 1, 25).astype(np.int64)
    axones = [kk[x] + (np.arange(plithos[x]) + 0.5) * (pp[x] - kk[x]) / plithos[x] for x in range(3)]
    simeia = np.stack(np.meshgrid(*axones, indexing="ij"), axis=-1).reshape(-1, 3)
    koina = (mesa_se(simeia, [a]) >= 0) & (mesa_se(simeia, [b]) >= 0)
    if not koina.any():
        return 0.0, None
    return float(koina.mean() * np.prod(pp - kk)), np.asarray(simeia[koina].mean(axis=0), dtype=np.float64)


def _ogkos_evrima(kodikos: str, a: Stoixeio, b: Stoixeio, keimeno: str) -> dict[str, Any] | None:
    ogkos, kentro = koinos_ogkos(a, b)
    if ogkos <= ANOXI_OGKOU_M3 or kentro is None:
        return None
    return {
        "kodikos": kodikos,
        "global_ids": [a.kleidi, b.kleidi],
        "thesi_m": _thesi(kentro),
        "emvado_m2": None,
        "ogkos_m3": round(ogkos, 6),
        "keimeno": keimeno.format(cm3=ogkos * 1e6),
    }


def _epikalypsi(monoseis: list[Stoixeio]) -> list[dict[str, Any]]:
    ap: list[dict[str, Any]] = []
    for i, a in enumerate(monoseis):
        for b in monoseis[i + 1 :]:
            keimeno = "δύο στερεά μόνωσης με κοινό όγκο {cm3:.0f} cm³ (διπλή ή επικαλυπτόμενη μόνωση)"
            e = _ogkos_evrima("THKE-EPIKALYPSI", a, b, keimeno)
            if e is not None:
                ap.append(e)
    return ap


def _sygkrousi(st: list[Stoixeio], monoseis: list[Stoixeio]) -> list[dict[str, Any]]:
    """Μόνωση ∩ στοιχείο που δεν είναι μόνωση, με κοινό όγκο > ANOXI_OGKOU_M3 (σκληρή σύγκρουση)."""
    ap: list[dict[str, Any]] = []
    # μόνο κλειστά στερεά (ο έλεγχος «μέσα» με ισοτιμία δεν ισχύει σε πόρτες, σωλήνες, ανοιχτά πλέγματα)
    ypopsifia = [x for x in st if x.stereo and not x.monosi]
    if not ypopsifia or not monoseis:
        return ap
    kato = np.stack([x.kato for x in ypopsifia])
    pano = np.stack([x.pano for x in ypopsifia])
    for mon in monoseis:
        # διανυσματικό φίλτρο AABB: μόνο όσα τα κουτιά τους επικαλύπτονται πέρα από την ανοχή
        epikalyptei = np.all(np.minimum(pano, mon.pano) - np.maximum(kato, mon.kato) > ANOXI_EPIPEDOU_M, axis=1)
        for k in np.flatnonzero(epikalyptei):
            allo = ypopsifia[int(k)]
            e = _ogkos_evrima(
                "THKE-SYGKROUSI",
                mon,
                allo,
                "η μόνωση μοιράζεται όγκο {cm3:.0f} cm³ με άλλο στοιχείο (σκληρή σύγκρουση· η μόνωση μένει συνεχής "
                "πίσω από το στοιχείο, που ξεκινά από την τελική της επιφάνεια)",
            )
            if e is not None:
                ap.append(e)
    return ap


def isodynamo_paxos(tri: Pinakas) -> float:
    """2V/A: για φύλλο ≈ το πάχος του (V με το θεώρημα της απόκλισης, A το εμβαδό όλων των όψεων)."""
    _, emv = _kathetoi(tri)
    a = float(emv.sum())
    if a <= 0:
        return 0.0
    v = abs(float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()) / 6)
    return 2 * v / a


def _feta(monoseis: list[Stoixeio]) -> list[dict[str, Any]]:
    ap: list[dict[str, Any]] = []
    for mon in monoseis:
        paxos = isodynamo_paxos(mon.tri)
        if paxos < ELAXISTO_PAXOS_M:
            _, emv = _kathetoi(mon.tri)
            kentra = mon.tri.mean(axis=1)
            ap.append(
                {
                    "kodikos": "THKE-FETA",
                    "global_ids": [mon.kleidi],
                    "thesi_m": _thesi((kentra * emv[:, None]).sum(axis=0) / max(float(emv.sum()), 1e-12)),
                    "emvado_m2": round(float(emv.sum()) / 2, 3),
                    "ogkos_m3": None,
                    "keimeno": (
                        f"φέτα μόνωσης: ισοδύναμο πάχος {paxos * 1000:.1f} χιλ. < {ELAXISTO_PAXOS_M * 1000:.0f} χιλ. "
                        "(υπόλειμμα κοπής ή διπλή γραμμή)"
                    ),
                }
            )
    return ap


def _sympiptousa(st: list[Stoixeio], monoseis: list[Stoixeio]) -> list[dict[str, Any]]:
    ap: list[dict[str, Any]] = []
    alla = [s for s in st if not s.monosi]
    if not alla:
        return ap
    kato = np.array([s.kato for s in alla]) - ANOXI_EPIPEDOU_M
    pano = np.array([s.pano for s in alla]) + ANOXI_EPIPEDOU_M
    for mon in monoseis:
        ypopsifia = np.nonzero(np.all((pano >= mon.kato) & (kato <= mon.pano), axis=1))[0]
        if not len(ypopsifia):
            continue
        n, _ = _kathetoi(mon.tri)
        p, w, ti = deigmata(mon.tri, VIMA_M)
        np_ = n[ti]
        for j in ypopsifia:
            allo = alla[j]
            mesa = np.all((p >= kato[j]) & (p <= pano[j]), axis=1)
            if not mesa.any():
                continue
            emv = float(w[mesa][_sto_epipedo(p[mesa], np_[mesa], allo.tri)].sum())
            if emv > ANOXI_EMVADOU_M2:
                ap.append(
                    {
                        "kodikos": "THKE-SYMPIPTOUSA",
                        "global_ids": [mon.kleidi, allo.kleidi],
                        "thesi_m": _thesi((p[mesa] * w[mesa, None]).sum(axis=0) / w[mesa].sum()),
                        "emvado_m2": round(emv, 3),
                        "ogkos_m3": None,
                        "keimeno": f"όψη μόνωσης στο ίδιο επίπεδο με όψη άλλου στοιχείου σε {emv:.2f} m² (z-fighting)",
                    }
                )
    return ap


def _sto_epipedo(p: Pinakas, n: Pinakas, tri: Pinakas) -> NDArray[np.bool_]:
    """Σημεία (με κάθετη n) πάνω σε τρίγωνο ίδιας φοράς, σε απόσταση επιπέδου ≤ ANOXI_EPIPEDOU_M."""
    nt, emv = _kathetoi(tri)
    m = (emv > 1e-12) & np.all(
        (tri.max(axis=1) >= p.min(axis=0) - ANOXI_EPIPEDOU_M) & (tri.min(axis=1) <= p.max(axis=0) + ANOXI_EPIPEDOU_M),
        axis=1,
    )
    tri, nt = tri[m], nt[m]
    ap = np.zeros(len(p), dtype=bool)
    a, v0, v1 = tri[:, 0], tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
    den = d00 * d11 - d01 * d01
    for s in _omades(len(p), len(tri)):
        v2 = p[s, None, :] - a[None]
        idia = np.einsum("pk,tk->pt", n[s], nt) > 0.999
        konta = np.abs(np.einsum("ptk,tk->pt", v2, nt)) <= ANOXI_EPIPEDOU_M
        d20, d21 = np.einsum("ptk,tk->pt", v2, v0), np.einsum("ptk,tk->pt", v2, v1)
        bv = (d11 * d20 - d01 * d21) / den
        bw = (d00 * d21 - d01 * d20) / den
        ap[s] = (idia & konta & (bv >= -1e-9) & (bw >= -1e-9) & (bv + bw <= 1 + 1e-9)).any(axis=1)
    return ap


def elegxos(
    st: list[Stoixeio],
    voras: tuple[float, float] = (0.0, 1.0),
    oria_xorou: frozenset[str] = frozenset(),
    plakes_exodos: list[dict[str, Any]] | None = None,
    kampyles_exodos: list[dict[str, Any]] | None = None,
    lameles_exodos: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Καθαρός έλεγχος πάνω σε τρίγωνα: (ευρήματα χωρίς όνομα / όροφο, μετρητές). ``voras``: TrueNorth (x, y).

    ``oria_xorou``: κλειδιά πλακών με IfcRelSpaceBoundary EXTERNAL· ``plakes_exodos``: γεμίζει με τις πλάκες κελύφους·
    ``kampyles_exodos`` / ``lameles_exodos``: γεμίζουν με τις καμπύλες και τις λαμέλες τους (Κ4).
    """
    from .akalypto import akalypto_feron
    from .gonia import gonies
    from .kampyli import kampyles
    from .plakes_geometria import plaka_geometria

    st = sorted(st, key=lambda s: s.kleidi)
    monoseis = [s for s in st if s.monosi]
    tri_mon = np.concatenate([s.tri for s in monoseis]) if monoseis else np.zeros((0, 3, 3))
    keluphos = _plakes_keluphous(st, monoseis, tri_mon) if monoseis else []
    anagn = {x.kleidi: "monosi" for x in keluphos}
    aveveoi: list[Stoixeio] = []
    if monoseis:
        tri_ola = np.concatenate([x.tri for x in st])
        for x in st:
            if not x.plaka or x.provolos or x.ektos or x.monosi or x.kleidi in anagn:
                continue
            if x.kleidi in oria_xorou:
                anagn[x.kleidi] = "oria_xorou"
                keluphos.append(x)
                continue
            nai, aveveo = plaka_geometria(x, tri_ola)
            if nai:
                anagn[x.kleidi] = "geometria"
                keluphos.append(x)
            elif aveveo:
                aveveoi.append(x)
        keluphos.sort(key=lambda x: x.kleidi)
    if plakes_exodos is not None:
        plakes_exodos += [{"global_id": x.kleidi, "anagnorisi": anagn[x.kleidi]} for x in keluphos]
    evrimata: list[dict[str, Any]] = []
    deigmata_kel = 0
    if keluphos:
        evrimata, deigmata_kel = _keno(st, keluphos, monoseis, tri_mon)
    evrimata = evrimata + _epikalypsi(monoseis) + _sygkrousi(st, monoseis) + _feta(monoseis)
    evrimata += _sympiptousa(st, monoseis)
    evrimata += [_aveveo(x) for x in aveveoi]
    tri_kel = np.concatenate([x.tri[_kathetoi(x.tri)[0][:, 2] < -0.5] for x in keluphos]) if keluphos else None
    evrimata += akalypto_feron(st, monoseis, voras, tri_kel)
    evrimata += gonies(st, monoseis, voras)
    kamp, lam, armoi = kampyles(st, monoseis)
    evrimata += armoi
    if kampyles_exodos is not None:
        kampyles_exodos += kamp
    if lameles_exodos is not None:
        lameles_exodos += lam
    evrimata.sort(key=lambda e: (KODIKOI.index(e["kodikos"]), e["global_ids"], e["thesi_m"]))
    metrites = {
        "stoixeia": len(st),
        "stoixeia_monosis": len(monoseis),
        "plakes_keluphous": len(keluphos),
        "deigmata_keluphous": deigmata_kel,
    }
    return evrimata, metrites


# ---------------------------------------------------------------- IFC → αποτέλεσμα


def _se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode("utf-8")


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _trigona(f: Any, stoixeia: list[Any]) -> dict[int, Pinakas]:
    """Τρίγωνα (M × 3 × 3) ανά step id, από τον κοινό τριγωνισμό· στοιχεία χωρίς τρίγωνα λείπουν."""
    return {k: v[t] for k, (v, t) in plegmata_ifc(f, stoixeia).items()}


def _ektos(el: Any) -> bool:
    for ps in uel.get_psets(el).values():
        if isinstance(ps, dict) and ps.get("IsExternal") is not None:
            return bool(ps["IsExternal"])
    return False


_LEXEIS_PROVOLOU = ("ΕΞΩΣΤ", "ΠΡΟΒΟΛ")
_EMPODIA_EXTRA = ("IfcWindow", "IfcDoor", "IfcCurtainWall", "IfcStair", "IfcStairFlight", "IfcGeographicElement")
_ASYMVATA_EMPODIOU = ("IfcCovering", "IfcRailing", "IfcFurnishingElement", "IfcSpace", "IfcOpeningElement")


def _provolos(el: Any) -> bool:
    """Εξώστης / πρόβολος: πλάκα με «ΕΞΩΣΤ» / «ΠΡΟΒΟΛ» στο όνομα ή IsExternal=True."""
    return el.is_a("IfcSlab") and (_ektos(el) or any(x in str(el.Name or "").upper() for x in _LEXEIS_PROVOLOU))


def _ypostroma(el: Any) -> bool:
    """Υπόστρωμα της μόνωσης: δοκός, υποστύλωμα, πλάκα, φέρων ή εξωτερικός τοίχος."""
    if el.is_a("IfcWall"):
        if _ektos(el) or "ΦΕΡΩΝ" in str(el.Name or "").upper():
            return True
        return any(isinstance(ps, dict) and ps.get("LoadBearing") is True for ps in uel.get_psets(el).values())
    return any(el.is_a(k) for k in _FERONTA)


def _empodio(el: Any) -> bool:
    if any(el.is_a(k) for k in _ASYMVATA_EMPODIOU) or einai_monosi(el):
        return False
    return any(el.is_a(k) for k in (*_STEREA, *_EMPODIA_EXTRA))


def _voras_ifc(f: Any) -> tuple[float, float] | None:
    from ..dedomena3d.exagogi import _true_north

    tn = _true_north(f)
    return None if tn is None else (tn[0], tn[1])


def _keli(x: object) -> str:
    return str(x if x is not None else "—").replace("|", "\\|").replace("\n", " ")


_PROEIDOPOIISEIS = ("THKE-SYMPIPTOUSA", "THKE-AVEVAIO")

PROTASEIS = {
    "THKE-KENO": "κάλυψη της γυμνής επιφάνειας με μόνωση, συνεχή με την όμορη μόνωση της ίδιας στάθμης",
    "THKE-EPIKALYPSI": "αφαίρεση ή μείωση του ενός από τα επικαλυπτόμενα στερεά, ώστε να μένει ένα στρώμα",
    "THKE-SYGKROUSI": "απομάκρυνση της μόνωσης από το στοιχείο που δεν είναι μόνωση, ή διόρθωση πάχους",
    "THKE-FETA": "αύξηση πάχους ή ένωση με όμορο τεμάχιο μόνωσης (λεπτό «φύλλο» κάτω από το ελάχιστο)",
    "THKE-AKALYPTO-FERON": "μόνωση ή πτερύγιο στις ακάλυπτες όψεις φέροντος που βλέπουν έξω (EAE ETICS §10.2.1)",
    "THKE-GONIA": "συνέχεια μόνωσης στη γωνία: interlocked ολόκληρα και μισά φύλλα, χωρίς κομμάτια (EAE §10.2.1)",
    "THKE-LAMELA-ARMOS": "γέμισμα με ίδιο υλικό σε όλο το πάχος (αρμός λαμελών σε καμπύλη· EAE §10.2.1: χωρίς αρμό)",
    "THKE-AVEVAIO": "έλεγχος με το χέρι: αν είναι κέλυφος, μόνωση από κάτω ή όρια χώρου (IfcRelSpaceBoundary)",
    "THKE-SYMPIPTOUSA": "αν οι δύο όψεις στο ίδιο επίπεδο είναι ένα στρώμα, ένωση σε ένα στοιχείο",
}


def _gonia_ana_tomea(evrimata: list[dict[str, Any]]) -> dict[str, float]:
    """Μέτρα ακάλυπτης γωνίας (THKE-GONIA) ανά τομέα προσανατολισμού· όλοι οι τομείς, στρογγυλεμένα στο 1 χιλ."""
    from .akalypto import TOMEIS

    ap = dict.fromkeys(TOMEIS, 0.0)
    for e in evrimata:
        if e["kodikos"] == "THKE-GONIA":
            ap[e["prosanatolismos"]] += float(e["mikos_m"])
    return {k: round(v, 3) + 0.0 for k, v in ap.items()}


def _synopsi_protaseon(d: dict[str, Any]) -> list[str]:
    """Ανά κωδικό: πλήθος, συνολικό εμβαδό και όγκος, και πρόταση διόρθωσης (μόνο προτάσεις· δεν αλλάζει το IFC)."""
    ana: dict[str, list[dict[str, Any]]] = {}
    for e in d["evrimata"]:
        ana.setdefault(e["kodikos"], []).append(e)
    if not ana:
        return []
    grammes = [
        "",
        "## Σύνοψη και προτάσεις διόρθωσης",
        "",
        "| Κωδικός | Πλήθος | Εμβαδό m² | Όγκος cm³ | Πρόταση |",
        "|---|---|---|---|---|",
    ]
    for k in KODIKOI:
        if k not in ana:
            continue
        ev = ana[k]
        emvada = [e["emvado_m2"] for e in ev if e["emvado_m2"] is not None]
        ogkoi = [e["ogkos_m3"] for e in ev if e["ogkos_m3"] is not None]
        # Χωρίς καμία τιμή (π.χ. THKE-KENO: δεν υπάρχει όγκος) εμφανίζεται «—», όχι «0».
        emv = f"{sum(emvada):.2f}" if emvada else "—"
        ogk = f"{sum(ogkoi) * 1e6:.0f}" if ogkoi else "—"
        grammes.append(f"| {k} | {len(ev)} | {emv} | {ogk} | {PROTASEIS[k]} |")
    return grammes


def _synopsi_gonias(d: dict[str, Any]) -> list[str]:
    ana = d["synopsi"].get("gonia_m_ana_tomea", {})
    if not any(ana.values()):
        return []
    return [
        "",
        "## Ακάλυπτη γωνία ανά προσανατολισμό (μέτρα)",
        "",
        "| " + " | ".join(ana) + " |",
        "|" + "---|" * len(ana),
        "| " + " | ".join(f"{v:.2f}" for v in ana.values()) + " |",
    ]


def _kampyles_md(d: dict[str, Any]) -> list[str]:
    if not d.get("kampyles"):
        return []
    g = [
        "",
        "## Καμπύλα τμήματα (Κ4)",
        "",
        "| # | Υπόστρωμα | R m | Άνοιγμα ° | Πάχος μόνωσης m | Λαμέλες | Βέλος χιλ. (μέγ.) |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, k in enumerate(d["kampyles"]):
        lm = [x for x in d.get("lameles", []) if x["kampyli"] == i]
        g.append(
            f"| {i} | {', '.join(k['global_ids'])} | {k['R_m']:.2f} | {k['anoigma_moires']:.1f} | "
            f"{k['paxos_monosis_m']:.3f} | "
            f"{len(lm)} | {max((x['velos_mm'] for x in lm), default=0):.2f} |"
        )
    g += [
        "",
        "Ανοχή αρμού 2 χιλ.: ανοχή του μοντέλου, όχι τιμή προτύπου· το EAE §10.2.1 ζητά «χωρίς αρμό» και "
        "αφήνει τον αριθμό του αφρού στον εθνικό κανόνα.",
    ]
    return g


def se_md(d: dict[str, Any]) -> str:
    """Πίνακας ευρημάτων σε Markdown (ίδια δεδομένα με το JSON)."""
    pigi = d["pigi_ifc"]
    s = d["synopsi"]
    grammes = [
        "# Θερμικό κέλυφος — συνέχεια μόνωσης (ΘΚΕ-01, φάση 1)",
        "",
        f"Πηγή: `{pigi['arxeio']}` · αναθεώρηση {_keli(pigi['anatheorisi'])} · sha256 `{pigi['sha256']}`",
        "",
        f"Στοιχεία {s['stoixeia']} · μόνωση {s['stoixeia_monosis']} · πλάκες κελύφους {s['plakes_keluphous']} · "
        f"σφάλματα {s['sfalmata']} · προειδοποιήσεις {s['proeidopoiiseis']}",
        "",
    ]
    if not d["evrimata"]:
        grammes.append("Κανένα εύρημα.")
    else:
        grammes += [
            "| # | Κωδικός | Βαρύτητα | Όροφος | Στοιχείο | GlobalId | Θέση (m) | Εμβαδό m² | Όγκος cm³ | Περιγραφή |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for i, e in enumerate(d["evrimata"], 1):
            ogkos = None if e["ogkos_m3"] is None else round(e["ogkos_m3"] * 1e6)
            grammes.append(
                f"| {i} | {e['kodikos']} | {e['varytita']} | {_keli(e['orofos'])} | {_keli(e['onoma'])} | "
                f"{', '.join(e['global_ids'])} | {', '.join(f'{x:.3f}' for x in e['thesi_m'])} | "
                f"{_keli(e['emvado_m2'])} | {_keli(ogkos)} | {_keli(e['keimeno'])} |"
            )
    grammes += _synopsi_protaseon(d)
    grammes += _synopsi_gonias(d)
    grammes += _kampyles_md(d)
    if d["anafores"]:
        grammes += ["", "## Αναφορές", ""] + [f"- {_keli(a)}" for a in d["anafores"]]
    return "\n".join(grammes) + "\n"


def exagogi(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει το αποτέλεσμα. Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    lista = sorted(
        (
            e
            for e in f.by_type("IfcElement")
            if not e.is_a("IfcFeatureElement") and getattr(e, "GlobalId", None) and e.Representation is not None
        ),
        key=lambda e: str(e.GlobalId),
    )
    geometria = _trigona(f, lista)
    anafores: list[str] = []
    xoris = [str(e.GlobalId) for e in lista if e.id() not in geometria]
    if xoris:
        anafores.append(f"THKE-XORIS-SXHMA: {len(xoris)} στοιχεία χωρίς γεωμετρία δεν ελέγχθηκαν")
    ana_kleidi = {str(e.GlobalId): e for e in lista}
    st = [
        Stoixeio(
            kleidi=str(e.GlobalId),
            tri=geometria[e.id()],
            monosi=einai_monosi(e),
            feron=any(e.is_a(k) for k in _FERONTA),
            plaka=e.is_a("IfcSlab"),
            stereo=any(e.is_a(k) for k in _STEREA),
            ektos=_ektos(e),
            ypostroma=_ypostroma(e),
            empodio=_empodio(e),
            provolos=_provolos(e),
        )
        for e in lista
        if e.id() in geometria
    ]
    voras = _voras_ifc(f)
    if voras is None:
        anafores.append("THKE-XORIS-TRUENORTH: δεν υπάρχει TrueNorth· ο προσανατολισμός ως προς +Y του IFC")
        voras = (0.0, 1.0)
    oria = frozenset(
        str(r.RelatedBuildingElement.GlobalId)
        for r in f.by_type("IfcRelSpaceBoundary")
        if getattr(r, "InternalOrExternalBoundary", None) == "EXTERNAL"
        and r.RelatedBuildingElement is not None
        and r.RelatedBuildingElement.is_a("IfcSlab")
    )
    plakes: list[dict[str, Any]] = []
    kampyles: list[dict[str, Any]] = []
    lameles: list[dict[str, Any]] = []
    raw, metrites = elegxos(st, voras, oria, plakes, kampyles, lameles)
    if not metrites["stoixeia_monosis"]:
        anafores.append("THKE-XORIS-MONOSI: δεν βρέθηκε στοιχείο μόνωσης· ο έλεγχος κενών δεν έγινε")
    evrimata = []
    for e in raw:
        el = ana_kleidi[e["global_ids"][0]]
        orofos = orofos_tou(el)
        evrimata.append(
            {
                **e,
                "varytita": "proeidopoiisi" if e["kodikos"] in _PROEIDOPOIISEIS else "sfalma",
                "klasi": el.is_a(),
                "onoma": str(el.Name) if el.Name else None,
                "orofos": str(orofos.Name) if orofos is not None and orofos.Name else None,
            }
        )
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
            "elaxisto_mikos_m": ELAXISTO_MIKOS_M,
            "pigi_mikous": PIGI_MIKOUS,
            "vima_m": VIMA_M,
            "aktina_m": AKTINA_M,
            "anoxi_emvadou_m2": ANOXI_EMVADOU_M2,
            "anoxi_ogkou_m3": ANOXI_OGKOU_M3,
            "anoxi_epipedou_m": ANOXI_EPIPEDOU_M,
            "elaxisto_paxos_m": ELAXISTO_PAXOS_M,
            "lexeis_monosis": list(LEXEIS_MONOSIS),
        },
        "synopsi": {
            **metrites,
            "ana_kodiko": {k: sum(1 for e in evrimata if e["kodikos"] == k) for k in KODIKOI},
            "gonia_m_ana_tomea": _gonia_ana_tomea(evrimata),
            "sfalmata": sum(1 for e in evrimata if e["varytita"] == "sfalma"),
            "proeidopoiiseis": sum(1 for e in evrimata if e["varytita"] == "proeidopoiisi"),
        },
        "evrimata": evrimata,
        "plakes_keluphous": plakes,
        "kampyles": kampyles,
        "lameles": lameles,
        "provoloi_ektos": [
            {
                "global_id": str(e.GlobalId),
                "klasi": e.is_a(),
                "onoma": str(e.Name) if e.Name else None,
                "orofos": (lambda o: str(o.Name) if o is not None and o.Name else None)(orofos_tou(e)),
            }
            for e in lista
            if e.id() in geometria and _provolos(e)
        ],
        "anafores": sorted(anafores),
    }
    lathi = epikyrosi(dedomena)
    if lathi:  # pragma: no cover - φύλακας: το σχήμα και ο κώδικας αλλάζουν μαζί
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:5]))
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena), md=se_md(dedomena).encode("utf-8"))


def grapse_arxeia(fakelos: Path, arxeia: dict[str, bytes], me_athroisma: tuple[str, ...]) -> list[Path]:
    """Γράφει τα αρχεία και μετά (τελευταία) ένα ``.sha256`` για καθένα από τα ``me_athroisma``.

    Αρνείται φάκελο «public». Κοινό για τις αναφορές του κελύφους (ΘΚΕ-01, ΘΠ-01)."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena = []
    for onoma, periexomeno in arxeia.items():
        (fakelos / onoma).write_bytes(periexomeno)
        grammena.append(fakelos / onoma)
    for onoma in me_athroisma:
        athroisma = fakelos / f"{onoma}.sha256"
        athroisma.write_bytes(f"{hashlib.sha256(arxeia[onoma]).hexdigest()}  {onoma}\n".encode("ascii"))
        grammena.append(athroisma)
    return grammena


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, Markdown και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    return grapse_arxeia(fakelos, {ARXEIO: a.periexomeno, ARXEIO_MD: a.md}, (ARXEIO,))
