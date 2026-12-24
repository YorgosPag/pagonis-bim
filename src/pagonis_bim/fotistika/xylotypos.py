"""ΦΩΤ-ΧΩΝ-01 (#106) βήμα 6: πίνακας ξυλοτύπου — ΕΝΣΩΜΑΤΩΜΕΝΑ (Κ-064, NK_PLAN 91), μόνο ανάγνωση του IFC.

Για κάθε πλάκα (``IfcSlab``) βγάζει μία γραμμή ανά ενσωματωμένο στοιχείο, με θέση χάραξης (κέντρο σε κάτοψη),
διαστάσεις και στάθμες κάτω / πάνω (Κ-064: «θέση, διαστάσεις, στάθμη» για κάθε γραμμή):

* ``thiki_spot``: θήκη (``IfcJunctionBox`` / ``IfcDiscreteAccessory``) μέσα στην πλάκα, πάνω από χωνευτό φωτιστικό
  (``LightFixtureMountingType = RECESSED``). Χωνευτό φωτιστικό χωρίς θήκη γράφεται ως γραμμή ``leipei`` στη θέση του
  φωτιστικού — «ΛΕΙΠΕΙ — από Η/Μ μελέτη»: δεν παραλείπεται (Κ-064).
* ``kouti_orofis``: κάθε άλλη θήκη / κουτί μέσα στην πλάκα (κουτιά οροφής χώρων).
* ``solinas``: σωλήνας / σχάρα (``IfcCableCarrierSegment``, ``IfcCableSegment``, ``IfcPipeSegment``) μέσα στην πλάκα,
  με άξονα (αρχή / τέλος X, Y, Z μέσα στη σκυροδέτηση), μήκος και διατομή αντί για κέντρο και κουτί· μία γραμμή ανά
  πλάκα (σκυροδέτηση). Εξάρτημα σχάρας (``IfcCableCarrierFitting``) γράφεται με το κουτί του.

«Μέσα» και «σύγκρουση» = πρώτα φίλτρο με τα ορθογώνια κουτιά (AABB, συντεταγμένες κόσμου) και μετά έλεγχος στη
γεωμετρία (θεώρημα διαχωριστικού άξονα στα κυρτά περιβλήματα των πλεγμάτων): επικάλυψη πάνω από την ανοχή σε κάθε
άξονα. Έτσι ο λοξός σωλήνας δεν «συγκρούεται» με δοκάρι που αγγίζει μόνο το κουτί του. Ο έλεγχος είναι ακριβής για
κυρτά σχήματα (ευθύ τμήμα σωλήνα, δοκάρι, ορθογωνική πλάκα) και **συντηρητικός** για μη κυρτά (πλάκα σε σχήμα Γ ή με
φρεάτιο, καμπύλο τμήμα): το κυρτό περίβλημα καλύπτει και το κενό, άρα μπορεί να δώσει ψευδή σύγκρουση, ποτέ να κρύψει
πραγματική. Θήκη / κουτί: φορέας η πλάκα
με τη μεγαλύτερη επικάλυψη. Κάθε γραμμή ελέγχεται για σύγκρουση με ``IfcBeam`` (Κ-090): κριτήριο αποδοχής του #106
«0 συγκρούσεις με δοκάρια». Ο οπλισμός δεν υπάρχει στο μοντέλο· ο έλεγχος με τον οπλισμό μένει στη στατική μελέτη.

Τίποτα δεν χάνεται σιωπηλά (Κ-064): είδος χωρίς γραμμή ⇒ γραμμή «ΛΕΙΠΕΙ — από Η/Μ / στατική μελέτη»· χωνευτό
φωτιστικό χωρίς γεωμετρία ή χωρίς πλάκα από πάνω ⇒ γραμμή ``leipei`` με την αιτία· φωτιστικό χωρίς
``LightFixtureMountingType`` ⇒ «δεν ελέγχθηκε»· πλάκα / θήκη / σωλήνας / δοκάρι χωρίς γεωμετρία ⇒ «χωρίς γεωμετρία».
Σωλήνας που περνά όλο το πάχος της πλάκας (ανοχή ``anoxi_dieleusis_m``) με άξονα σχεδόν κατακόρυφο (γωνία με την
κάθετο ως ``gonia_dieleusis_moires``), π.χ. κατακόρυφη υδρορροή, είναι διέλευση (χιτώνιο), όχι ενσωματωμένο: γράφεται
χωριστά (``dieleuseis``), αλλά ελέγχεται κι αυτή για σύγκρουση με δοκάρι (Κ-090). Ίδιο IFC ⇒ ίδια bytes (Κ-099).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np
from numpy.typing import NDArray

from ..dedomena3d.stathmes import orofos_tou
from .xoneuta import _THIKES, ANOXI_SYGKROUSIS_M, Kouti, _foreas, _m, _md, _onoma, _thiki

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.fotistika.xylotypos 1.0"
ARXEIO = "xylotypos_ensomatomena.json"
ARXEIO_CSV = "xylotypos_ensomatomena.csv"
KANONAS = "Κ-064 (NK_PLAN 91)"
PIGI_ANOXIS = "χωρίς πηγή (ίδια με την anoxi_sygkrousis_m της xoneuta)"
ANOXI_DIELEUSIS_M = 0.001
PIGI_ANOXIS_DIELEUSIS = "χωρίς πηγή (ΠΑΡ-01): πόσο λιγότερο από το πάχος της πλάκας μπορεί να καλύπτει μια διέλευση"
GONIA_DIELEUSIS_MOIRES = 15.0
PIGI_GONIAS_DIELEUSIS = "χωρίς πηγή (ΠΑΡ-01): μέγιστη γωνία του άξονα της διέλευσης με την κάθετο της πλάκας"
ELEGXOS_GEOMETRIAS = (
    "AABB και μετά διαχωριστικός άξονας στα κυρτά περιβλήματα των πλεγμάτων: ακριβής για κυρτά σχήματα, "
    "συντηρητικός για μη κυρτά (πλάκα σε σχήμα Γ ή με φρεάτιο, καμπύλο τμήμα): ψευδής σύγκρουση δυνατή, χαμένη όχι"
)
_MEGISTA_STOIXEIA = 2_000_000  # κορυφές × άξονες ανά κομμάτι του ελέγχου (~16 MB float64)
_ANOXI_KATEYTHYNSIS = 1e-6  # στρογγύλευση μοναδιαίων διευθύνσεων: διπλές ακμές καμπύλων ⇒ μία
_KLISI_PLAKAS_MOIRES = 45.0  # φύλαξη κάθετου πλάκας (στενή πλάκα)· χωρίς πηγή: πλάκα με κλίση > 45° δεν είναι πλάκα
_AXONAS_EKTOS = "ο άξονας δεν κόβει το κουτί της πλάκας: γράφεται όλο το μήκος του στοιχείου"
EIDI = ("thiki_spot", "kouti_orofis", "solinas")
_SOLINES = ("IfcCableCarrierSegment", "IfcCableSegment", "IfcPipeSegment")
_EXARTIMATA = ("IfcCableCarrierFitting",)
_APAGOREYMENOS_FAKELOS = "public"
_LEIPEI = "ΛΕΙΠΕΙ — από Η/Μ / στατική μελέτη"
_LEIPEI_THIKI = "ΛΕΙΠΕΙ — θήκη σκυροδέτησης από Η/Μ μελέτη"
_LEIPEI_GEOM = "ΛΕΙΠΕΙ — χωνευτό φωτιστικό χωρίς γεωμετρία: θέση και φορέας δεν βγαίνουν (από Η/Μ μελέτη)"
_LEIPEI_FOREAS = "ΛΕΙΠΕΙ — χωνευτό φωτιστικό χωρίς πλάκα από πάνω: φορέας δεν βρέθηκε (από Η/Μ μελέτη)"
_DEN_ELEGXTHIKE = "ΔΕΝ ΕΛΕΓΧΘΗΚΕ — φωτιστικό χωρίς LightFixtureMountingType (Pset_LightFixtureTypeCommon)"
_XORIS_GEOMETRIA = "ΧΩΡΙΣ ΓΕΩΜΕΤΡΙΑ — δεν ελέγχθηκε (Κ-064)"
_DIELEUSI = "διέλευση όλου του πάχους (χιτώνιο), όχι ενσωματωμένο"
_OPLISMOS = "ο οπλισμός δεν είναι στο μοντέλο: ο έλεγχος σύγκρουσης με οπλισμό μένει στη στατική μελέτη (Κ-090)"
_KEFALIDA = (
    "Α/Α",
    "Όροφος",
    "Φορέας",
    "Είδος",
    "Κλάση",
    "Όνομα",
    "GlobalId",
    "X (μ)",
    "Y (μ)",
    "Διαστάσεις X×Y×Z (μ)",
    "Αρχή άξονα X;Y;Z (μ)",
    "Τέλος άξονα X;Y;Z (μ)",
    "Μήκος (μ)",
    "Διατομή πλάτος×ύψος (μ)",
    "Στάθμη κάτω (μ)",
    "Στάθμη πάνω (μ)",
    "Κατάσταση",
    "Δοκάρια",
    "Σημείωση",
)


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes
    csv: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


def _kanonika(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """Μοναδιαίες κατευθύνσεις χωρίς διπλές ή αντίθετες, στρογγυλεμένες στο ``_ANOXI_KATEYTHYNSIS``.

    Πρώτα η στρογγύλευση και μετά το πρόσημο (πρώτη μη μηδενική συνιστώσα θετική): θόρυβος κάτω από την ανοχή δεν
    αλλάζει το πρόσημο, άρα δεν βγάζει διπλή διεύθυνση.
    """
    n = np.linalg.norm(x, axis=1)
    x = x[n > 1e-9] / n[n > 1e-9, None]
    x = np.round(x / _ANOXI_KATEYTHYNSIS) * _ANOXI_KATEYTHYNSIS
    mi_midenika = np.abs(x) > _ANOXI_KATEYTHYNSIS / 2
    x, mi_midenika = x[mi_midenika.any(axis=1)], mi_midenika[mi_midenika.any(axis=1)]
    if not len(x):
        return x.reshape(0, 3)
    proto = np.argmax(mi_midenika, axis=1)
    x = x * np.sign(x[np.arange(len(x)), proto])[:, None] + 0.0  # + 0.0: χωρίς -0.0
    return np.unique(x, axis=0)


def _akra(v: NDArray[np.float64], axones: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Ελάχιστη και μέγιστη προβολή των κορυφών σε κάθε άξονα (σε κομμάτια, για τη μνήμη)."""
    vima = max(1, _MEGISTA_STOIXEIA // max(1, len(v)))
    kommatia = [v @ axones[i : i + vima].T for i in range(0, len(axones), vima)]
    return np.concatenate([k.min(axis=0) for k in kommatia]), np.concatenate([k.max(axis=0) for k in kommatia])


class Plegma:
    """Το τριγωνικό πλέγμα ενός στοιχείου σε συντεταγμένες κόσμου (μ)."""

    def __init__(self, v: NDArray[np.float64], tri: NDArray[np.int64]) -> None:
        self.v, self.tri = v, tri

    @cached_property
    def kouti(self) -> Kouti:
        return self.v.min(axis=0), self.v.max(axis=0)

    @cached_property
    def kateuthynseis(self) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        a, b, c = (self.v[self.tri[:, i]] for i in range(3))
        return _kanonika(np.cross(b - a, c - a)), _kanonika(np.vstack([b - a, c - b, a - c]))


def _plegmata(f: Any, stoixeia: list[Any]) -> dict[int, Plegma]:
    """Πλέγμα για κάθε στοιχείο με γεωμετρία (ό,τι λείπει από εδώ γράφεται ως «χωρίς γεωμετρία»)."""
    geom: Any = ifcopenshell.geom  # χωρίς τύπους στο ifcopenshell
    rythmiseis = geom.settings()
    rythmiseis.set("use-world-coords", True)
    ap: dict[int, Plegma] = {}
    for el in stoixeia:
        if el.Representation is None:
            continue
        try:
            forma: Any = geom.create_shape(rythmiseis, el)
        except RuntimeError:
            continue
        v = np.asarray(forma.geometry.verts, dtype=np.float64).reshape(-1, 3)
        tri = np.asarray(forma.geometry.faces, dtype=np.int64).reshape(-1, 3)
        if len(v) and len(tri):
            ap[el.id()] = Plegma(v, tri)
    return ap


def _epikalypsi(a: Kouti, b: Kouti) -> Any:
    return np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])


def _xorizontai(a: Plegma, b: Plegma, axones: NDArray[np.float64], anoxi_m: float) -> bool:
    """Υπάρχει άξονας όπου οι προβολές επικαλύπτονται το πολύ κατά την ανοχή; (σε κομμάτια, για τη μνήμη)."""
    vima = max(1, _MEGISTA_STOIXEIA // max(len(a.v), len(b.v)))
    for i in range(0, len(axones), vima):
        ax = axones[i : i + vima].T
        pa, pb = a.v @ ax, b.v @ ax
        if (np.minimum(pa.max(axis=0) - pb.min(axis=0), pb.max(axis=0) - pa.min(axis=0)) <= anoxi_m).any():
            return True
    return False


def _temnontai(a: Plegma, b: Plegma, anoxi_m: float) -> bool:
    """Επικάλυψη πάνω από την ανοχή σε κάθε διαχωριστικό άξονα των κυρτών περιβλημάτων (πρώτα φίλτρο AABB).

    Συντηρητικό για μη κυρτά σχήματα (βλ. ``ELEGXOS_GEOMETRIAS``). Τα εξωτερικά γινόμενα των ακμών υπολογίζονται ανά
    κομμάτι (``_MEGISTA_STOIXEIA``), ώστε ένα καμπύλο περίγραμμα απέναντι σε κύλινδρο να μη γεμίζει τη μνήμη.
    """
    if not (_epikalypsi(a.kouti, b.kouti) > anoxi_m).all():
        return False
    na, ea = a.kateuthynseis
    nb, eb = b.kateuthynseis
    if _xorizontai(a, b, _kanonika(np.vstack([np.eye(3), na, nb])), anoxi_m):
        return False
    vima = max(1, _MEGISTA_STOIXEIA // max(1, len(eb) * max(len(a.v), len(b.v))))
    for i in range(0, len(ea), vima):
        if _xorizontai(a, b, _kanonika(np.cross(ea[i : i + vima, None, :], eb[None, :, :]).reshape(-1, 3)), anoxi_m):
            return False
    return True


def _foreas_mesa(pl: Plegma, plakes: list[tuple[Any, Plegma]], anoxi_m: float) -> tuple[Any, Plegma] | None:
    """Η πλάκα μέσα στην οποία βρίσκεται η θήκη (ακριβής επικάλυψη, η μεγαλύτερη σε όγκο κουτιού)."""
    ypopsifioi = [
        (-float(np.prod(_epikalypsi(pl.kouti, pp.kouti))), str(p.GlobalId), p, pp)
        for p, pp in plakes
        if _temnontai(pl, pp, anoxi_m)
    ]
    if not ypopsifioi:
        return None
    _, _, p, pp = min(ypopsifioi, key=lambda x: (x[0], x[1]))
    return p, pp


def _typos(fot: Any) -> str | None:
    typos = uel.get_psets(fot).get("Pset_LightFixtureTypeCommon", {}).get("LightFixtureMountingType")
    return str(typos).upper() if typos else None


def _kopse(a: NDArray[np.float64], b: NDArray[np.float64], k: Kouti) -> tuple[Any, Any] | None:
    """Το κομμάτι του ευθύγραμμου τμήματος a→b μέσα στο κουτί (Liang–Barsky)."""
    t0, t1, d = 0.0, 1.0, b - a
    for i in range(3):
        if abs(d[i]) < 1e-12:
            if not k[0][i] <= a[i] <= k[1][i]:
                return None
            continue
        ta, tb = (k[0][i] - a[i]) / d[i], (k[1][i] - a[i]) / d[i]
        t0, t1 = max(t0, min(ta, tb)), min(t1, max(ta, tb))
    return (a + t0 * d, a + t1 * d) if t1 > t0 else None


def _axones_exothisis(pl: Plegma) -> NDArray[np.float64]:
    """Όλοι οι άξονες εξώθησης (όλες οι κορυφές στα δύο άκρα της προβολής), από τον μακρύτερο στον κοντύτερο.

    Υποψήφιοι: οι κάθετες των εδρών και οι διευθύνσεις των ακμών του πλέγματος. Ορθογωνικό κουτί έχει τρεις.
    """
    na, ea = pl.kateuthynseis
    ypopsifioi = _kanonika(np.vstack([na, ea]))
    if not len(ypopsifioi):
        return ypopsifioi
    elaxista, megista = _akra(pl.v, ypopsifioi)
    exothisi = []
    vima = max(1, _MEGISTA_STOIXEIA // max(1, len(pl.v)))
    for i in range(0, len(ypopsifioi), vima):
        t = pl.v @ ypopsifioi[i : i + vima].T
        mesa = np.minimum(t - elaxista[i : i + vima], megista[i : i + vima] - t) > _ANOXI_KATEYTHYNSIS
        exothisi.append(~mesa.any(axis=0))
    exothisi_ola = np.concatenate(exothisi)
    mikos = np.round(megista - elaxista, 9)[exothisi_ola]
    return np.asarray(ypopsifioi[exothisi_ola][np.argsort(-mikos, kind="stable")], dtype=np.float64)


def _dieuthynsi(pl: Plegma) -> NDArray[np.float64]:
    """Διεύθυνση του άξονα.

    Υποψήφιες: οι κάθετες των εδρών και οι διευθύνσεις των ακμών του πλέγματος (εκεί βρίσκεται ο άξονας εξώθησης:
    κάθετος των βάσεων, παράλληλος στις γενέτειρες), όχι η PCA, που γίνεται ασταθής όταν οι ιδιοτιμές είναι ίσες
    (κύλινδρος με L ≈ r·√2). Άξονας εξώθησης = όλες οι κορυφές στα δύο άκρα της προβολής (ευθύ τμήμα με σταθερή
    διατομή, όσο κοντό κι αν είναι)· από αυτούς ο μακρύτερος. Χωρίς άξονα εξώθησης (καμπύλο τμήμα): η διεύθυνση της
    μεγαλύτερης ιδιοτιμής της PCA.
    """
    axones = _axones_exothisis(pl)
    if len(axones):
        return np.asarray(axones[0], dtype=np.float64)
    c = pl.v.mean(axis=0)
    _, idiodianysmata = np.linalg.eigh(np.cov((pl.v - c).T))
    return np.asarray(idiodianysmata[:, 2], dtype=np.float64)


def _axonas(pl: Plegma, plaka: Kouti) -> dict[str, Any]:
    """Άξονας (``_dieuthynsi``), κομμένος στην πλάκα· διατομή = πλάτος (οριζόντιο) × ύψος. Αν ο άξονας δεν κόβει την
    πλάκα (π.χ. σωλήνας κάτω από την πλάκα που την αγγίζει μόνο με το τοίχωμα), όλο το μήκος με σημείωση."""
    c = pl.v.mean(axis=0)
    d = _dieuthynsi(pl)
    t = (pl.v - c) @ d
    a, b = c + t.min() * d, c + t.max() * d
    kommati = _kopse(a, b, plaka)
    if kommati is not None:
        a, b = kommati
    a, b = sorted((a, b), key=lambda x: [round(float(v), 6) for v in x])
    platos = np.cross(d, [0.0, 0.0, 1.0])
    platos = platos / np.linalg.norm(platos) if np.linalg.norm(platos) > 1e-9 else np.array([1.0, 0.0, 0.0])
    ypsos = np.cross(platos, d)
    return {
        "arxi": [_m(x) for x in a],
        "telos": [_m(x) for x in b],
        "mikos": _m(np.linalg.norm(b - a)),
        "diatomi": [_m(np.ptp(pl.v @ platos)), _m(np.ptp(pl.v @ ypsos))],
        "simeiosi": None if kommati is not None else _AXONAS_EKTOS,
    }


def _kathetos(plaka: Plegma) -> NDArray[np.float64]:
    """Κάθετος της πλάκας: η κάθετος έδρας με το μικρότερο πλάτος προβολής (το πάχος· σωστό και σε κεκλιμένη πλάκα).

    Φύλαξη για στενή πλάκα (πλάτος μικρότερο από το πάχος): μετρούν μόνο κάθετες ως ``_KLISI_PLAKAS_MOIRES`` από τον
    Z· αλλιώς το πλάτος θα έβγαινε «πάχος» με οριζόντια κάθετο. Χωρίς τέτοια κάθετο: όλες.
    """
    na, _ = plaka.kateuthynseis
    if len(na):
        kontines = na[np.abs(na[:, 2]) >= np.cos(np.radians(_KLISI_PLAKAS_MOIRES))]
        na = kontines if len(kontines) else na
    if not len(na):
        return np.array([0.0, 0.0, 1.0])
    elaxista, megista = _akra(plaka.v, na)
    return np.asarray(na[int(np.argmin(np.round(megista - elaxista, 9)))], dtype=np.float64)


def _dieleusi(pl: Plegma, plaka: Plegma, anoxi_m: float, gonia_moires: float) -> bool:
    """Καλύπτει όλο το πάχος της πλάκας κατά την κάθετό της (ως την ανοχή), με άξονα κοντά στην κάθετο της πλάκας
    (ως τη γωνία). Η κάθετος είναι της πλάκας, όχι ο Z του κόσμου, ώστε να ισχύει και σε κεκλιμένη πλάκα."""
    n = _kathetos(plaka)
    ps, pp = plaka.v @ n, pl.v @ n
    if not (pp.min() <= ps.min() + anoxi_m and pp.max() >= ps.max() - anoxi_m):
        return False
    axones = _axones_exothisis(pl)
    if not len(axones):  # καμπύλο τμήμα: η κύρια διεύθυνση
        axones = _dieuthynsi(pl)[None, :]
    # αρκεί να ΥΠΑΡΧΕΙ άξονας εξώθησης κοντά στην κάθετο: κοντό φαρδύ χιτώνιο έχει μακρύτερο άξονα οριζόντιο
    return bool((np.abs(axones @ n) >= np.cos(np.radians(gonia_moires)) - 1e-12).any())


def _eggrafi(el: Any) -> dict[str, Any]:
    return {"global_id": str(el.GlobalId), "klasi": el.is_a(), "onoma": _onoma(el)}


def _foreas_eggrafi(plaka: Any) -> dict[str, Any] | None:
    return None if plaka is None else {"global_id": str(plaka.GlobalId), "onoma": _onoma(plaka)}


def _grammi(
    el: Any,
    eidos: str,
    pl: Plegma | None,
    plaka: Any,
    dokaria: list[Any],
    simeiosi: str | None = None,
    axonas: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Μία γραμμή του πίνακα· ``simeiosi`` ⇒ γραμμή ``leipei`` (χωρίς διαστάσεις, στάθμη = κορυφή φωτιστικού)."""
    k = pl.kouti if pl is not None else None
    leipei = simeiosi is not None
    katastasi = "leipei" if leipei else ("sygkrousi_dokari" if dokaria else "ok")
    return {
        **_eggrafi(el),
        "eidos": eidos,
        "orofos": _onoma(orofos_tou(el)),
        "foreas": _foreas_eggrafi(plaka),
        "thesi_m": None if k is None or axonas else [_m((k[0][0] + k[1][0]) / 2), _m((k[0][1] + k[1][1]) / 2)],
        "diastaseis_m": None if k is None or leipei or axonas else [_m(k[1][i] - k[0][i]) for i in range(3)],
        "axonas_m": axonas,
        "stathmi_kato_m": None if k is None else (_m(k[1][2]) if leipei else _m(k[0][2])),
        "stathmi_pano_m": None if k is None or leipei else _m(k[1][2]),
        "katastasi": katastasi,
        "dokaria": [str(d.GlobalId) for d in dokaria],
        "simeiosi": simeiosi,
    }


def exagogi(
    ifc: Path,
    anatheorisi: str | None = None,
    anoxi_sygkrousis_m: float = ANOXI_SYGKROUSIS_M,
    anoxi_dieleusis_m: float = ANOXI_DIELEUSIS_M,
    gonia_dieleusis_moires: float = GONIA_DIELEUSIS_MOIRES,
) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει τον πίνακα ΕΝΣΩΜΑΤΩΜΕΝΩΝ. Τίποτα δεν γράφεται εδώ."""
    if anoxi_sygkrousis_m < 0:
        raise ValueError(f"anoxi_sygkrousis_m < 0: {anoxi_sygkrousis_m}")
    if anoxi_dieleusis_m < 0:
        raise ValueError(f"anoxi_dieleusis_m < 0: {anoxi_dieleusis_m}")
    if not 0 <= gonia_dieleusis_moires < 90:
        raise ValueError(f"gonia_dieleusis_moires εκτός [0, 90): {gonia_dieleusis_moires}")
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))

    def taxinomimena(*klaseis: str) -> list[Any]:
        return sorted((e for kl in klaseis for e in f.by_type(kl)), key=lambda e: str(e.GlobalId))

    plakes_el = taxinomimena("IfcSlab")
    thikes_el = taxinomimena(*_THIKES)
    solines_el = taxinomimena(*_SOLINES, *_EXARTIMATA)
    dokaria_el = taxinomimena("IfcBeam")
    fotistika_el = taxinomimena("IfcLightFixture")
    xoneuta = [fot for fot in fotistika_el if _typos(fot) == "RECESSED"]
    den_elegxthikan = [_eggrafi(fot) for fot in fotistika_el if _typos(fot) is None]
    plegmata = _plegmata(f, [*plakes_el, *thikes_el, *solines_el, *dokaria_el, *xoneuta])
    xoris_geometria = sorted(
        (_eggrafi(e) for e in [*plakes_el, *thikes_el, *solines_el, *dokaria_el] if e.id() not in plegmata),
        key=lambda x: x["global_id"],
    )

    def me_plegma(lista: list[Any]) -> list[tuple[Any, Plegma]]:
        return [(e, plegmata[e.id()]) for e in lista if e.id() in plegmata]

    plakes, thikes, dokaria = me_plegma(plakes_el), me_plegma(thikes_el), me_plegma(dokaria_el)
    plakes_k = [(p, pp.kouti) for p, pp in plakes]
    thikes_k = [(t, tp.kouti) for t, tp in thikes]

    mnimi_sygkrousewn: dict[int, list[Any]] = {}

    def sygkrouseis(pl: Plegma) -> list[Any]:
        if id(pl) not in mnimi_sygkrousewn:
            mnimi_sygkrousewn[id(pl)] = [d for d, dp in dokaria if _temnontai(pl, dp, anoxi_sygkrousis_m)]
        return mnimi_sygkrousewn[id(pl)]

    grammes: list[dict[str, Any]] = []
    dieleuseis: list[dict[str, Any]] = []
    thikes_spot: set[int] = set()
    for fot in xoneuta:
        pl = plegmata.get(fot.id())
        if pl is None:
            grammes.append(_grammi(fot, "thiki_spot", None, None, [], simeiosi=_LEIPEI_GEOM))
            continue
        foreas = _foreas(pl.kouti, plakes_k)
        if foreas is None:
            grammes.append(_grammi(fot, "thiki_spot", pl, None, [], simeiosi=_LEIPEI_FOREAS))
            continue
        t = _thiki(pl.kouti, foreas[1], thikes_k)
        if t is None:
            grammes.append(_grammi(fot, "thiki_spot", pl, foreas[0], [], simeiosi=_LEIPEI_THIKI))
        else:
            thikes_spot.add(t[0].id())
    for el, pl in thikes:
        mesa = _foreas_mesa(pl, plakes, anoxi_sygkrousis_m)
        if mesa is not None:
            eidos = "thiki_spot" if el.id() in thikes_spot else "kouti_orofis"
            grammes.append(_grammi(el, eidos, pl, mesa[0], sygkrouseis(pl)))
    for el, pl in me_plegma(solines_el):
        for p, pp in plakes:
            if not _temnontai(pl, pp, anoxi_sygkrousis_m):
                continue
            pk = pp.kouti
            if el.is_a() in _SOLINES and _dieleusi(pl, pp, anoxi_dieleusis_m, gonia_dieleusis_moires):
                d_sygkr = sygkrouseis(pl)
                dieleuseis.append(
                    {
                        **_eggrafi(el),
                        "foreas": _foreas_eggrafi(p),
                        "katastasi": "sygkrousi_dokari" if d_sygkr else "dieleusi",
                        "dokaria": [str(d.GlobalId) for d in d_sygkr],
                        "simeiosi": _DIELEUSI,
                    }
                )
                continue
            axonas = _axonas(pl, pk) if el.is_a() in _SOLINES else None
            grammes.append(_grammi(el, "solinas", pl, p, sygkrouseis(pl), axonas=axonas))
    grammes.sort(
        key=lambda g: (
            str(g["orofos"]),
            str(g["foreas"]["onoma"]) if g["foreas"] else "",
            EIDI.index(g["eidos"]),
            str(g["onoma"]),
            g["global_id"],
            g["foreas"]["global_id"] if g["foreas"] else "",
        )
    )
    for aa, g in enumerate(grammes, start=1):
        g["aa"] = aa
    ana_eidos = {e: sum(1 for g in grammes if g["eidos"] == e) for e in EIDI}
    leipousa_eidi = [{"eidos": e, "simeiosi": _LEIPEI} for e in EIDI if not ana_eidos[e]]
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
            "kanonas": KANONAS,
            "anoxi_sygkrousis_m": anoxi_sygkrousis_m,
            "pigi_anoxis": PIGI_ANOXIS,
            "klaseis_thikon": list(_THIKES),
            "klaseis_solinon": list(_SOLINES),
            "klaseis_exartimaton": list(_EXARTIMATA),
            "anoxi_dieleusis_m": anoxi_dieleusis_m,
            "pigi_anoxis_dieleusis": PIGI_ANOXIS_DIELEUSIS,
            "gonia_dieleusis_moires": gonia_dieleusis_moires,
            "pigi_gonias_dieleusis": PIGI_GONIAS_DIELEUSIS,
            "elegxos_geometrias": ELEGXOS_GEOMETRIAS,
        },
        "synopsi": {
            "grammes": len(grammes),
            "ana_eidos": dict(sorted(ana_eidos.items())),
            # ζεύγη στοιχείο–δοκάρι: σωλήνας σε δύο πλάκες έχει δύο γραμμές, αλλά η σύγκρουση μετρά μία φορά
            "sygkrouseis": len({(g["global_id"], d) for g in [*grammes, *dieleuseis] for d in g["dokaria"]}),
            "leipoun": sum(1 for g in grammes if g["katastasi"] == "leipei"),
            "leipousa_eidi": len(leipousa_eidi),
            "den_elegxthikan": len(den_elegxthikan),
            "xoris_geometria": len(xoris_geometria),
            "dieleuseis": len(dieleuseis),
        },
        "grammes": grammes,
        "leipousa_eidi": leipousa_eidi,
        "den_elegxthikan": [{**x, "simeiosi": _DEN_ELEGXTHIKE} for x in den_elegxthikan],
        "xoris_geometria": [{**x, "simeiosi": _XORIS_GEOMETRIA} for x in xoris_geometria],
        "dieleuseis": dieleuseis,
        "simeioseis": [_OPLISMOS],
    }
    periexomeno = (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode(
        "utf-8"
    )
    return Apotelesma(dedomena=dedomena, periexomeno=periexomeno, csv=se_csv(dedomena).encode("utf-8-sig"))


def _arithmos(x: float | None) -> str:
    return "" if x is None else f"{x:.3f}".replace(".", ",")


def _simeio(x: list[float] | None) -> str:
    return "" if x is None else " / ".join(_arithmos(v) for v in x)


def se_csv(d: dict[str, Any]) -> str:
    """Ο πίνακας για το εργοτάξιο (Excel: UTF-8 με BOM, «;» ως διαχωριστικό, κόμμα δεκαδικών).

    Μετά τις γραμμές: τα είδη που λείπουν, τα φωτιστικά που δεν ελέγχθηκαν, τα στοιχεία χωρίς γεωμετρία και οι
    διελεύσεις — τίποτα δεν χάνεται σιωπηλά (Κ-064).
    """
    roi = io.StringIO()
    w = csv.writer(roi, delimiter=";", lineterminator="\n")
    w.writerow(_KEFALIDA)
    for g in d["grammes"]:
        diastaseis = "" if g["diastaseis_m"] is None else "×".join(_arithmos(x) for x in g["diastaseis_m"])
        ax = g["axonas_m"] or {}
        thesi = g["thesi_m"] or [None, None]
        foreas = g["foreas"]
        w.writerow(
            (
                g["aa"],
                g["orofos"] or "",
                "" if foreas is None else foreas["onoma"] or foreas["global_id"],
                g["eidos"],
                g["klasi"],
                g["onoma"] or "",
                g["global_id"],
                _arithmos(thesi[0]),
                _arithmos(thesi[1]),
                diastaseis,
                _simeio(ax.get("arxi")),
                _simeio(ax.get("telos")),
                _arithmos(ax.get("mikos")),
                "×".join(_arithmos(x) for x in ax["diatomi"]) if ax else "",
                _arithmos(g["stathmi_kato_m"]),
                _arithmos(g["stathmi_pano_m"]),
                g["katastasi"],
                " ".join(g["dokaria"]),
                g["simeiosi"] or ax.get("simeiosi") or "",
            )
        )
    kena = ("",) * 9
    for e in d["leipousa_eidi"]:
        w.writerow(("", "", "", e["eidos"], "", "", "", *kena, "leipei_eidos", "", e["simeiosi"]))
    for katastasi, eidos, lista in (
        ("den_elegxthike", "thiki_spot", d["den_elegxthikan"]),
        ("xoris_geometria", "", d["xoris_geometria"]),
        ("dieleusi", "solinas", d["dieleuseis"]),
    ):
        for x in lista:
            foreas = x.get("foreas")
            w.writerow(
                (
                    "",
                    "",
                    "" if foreas is None else foreas["onoma"] or foreas["global_id"],
                    eidos,
                    x["klasi"],
                    x["onoma"] or "",
                    x["global_id"],
                    *kena,
                    x.get("katastasi", katastasi),
                    " ".join(x.get("dokaria", [])),
                    x["simeiosi"],
                )
            )
    return roi.getvalue()


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, CSV και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(a.periexomeno)
    c = fakelos / ARXEIO_CSV
    c.write_bytes(a.csv)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [p, c, athroisma]
