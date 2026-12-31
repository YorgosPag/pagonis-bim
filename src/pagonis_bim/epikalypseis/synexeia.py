"""Συνέχεια όψης (§107 του εγχειριδίου, ADR-0030): πού σταματά η μόνωση ενώ ο φέρων συνεχίζει στο ίδιο επίπεδο.

Ψάχνει γυμνή κατακόρυφη όψη φέροντος, σε οποιαδήποτε γωνία, που στο ίδιο επίπεδο και στο ίδιο πλάτος έχει μόνωση
αμέσως από κάτω ή από πάνω. Ποια στοιχεία είναι φέρων, μόνωση, στηθαίο ή εξώστης το λέει το αρχείο του έργου.
"""

from __future__ import annotations

import dataclasses
import sys
from collections import Counter
from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass, field
from functools import cache, cached_property
from typing import Any, Protocol

import numpy as np
import shapely
from numpy.typing import NDArray
from shapely.affinity import translate
from shapely.geometry import Polygon, box

from ..apotelesmata import Apotelesmata, Geitones, Zoni, ekdosi_kodika
from . import epilogi
from .epilogi import Epilogi, diavase_epilogi

Fl = NDArray[np.float64]
ELEGXOS = "synexeia-opsis"  # στην κοινή αποθήκη αποτελεσμάτων
EMPODIA = Epilogi(
    klasi=(
        *("IfcWall", "IfcSlab", "IfcCovering", "IfcColumn", "IfcBeam", "IfcWindow", "IfcDoor", "IfcPlate"),
        *("IfcMember", "IfcRoof", "IfcCurtainWall", "IfcBuildingElementProxy"),
    )
)
EKTOS_ARMOS = "μέσα σε αρμό"
EKTOS_EKSOSTIS = "μέτωπο εξώστη"
EKTOS_MESA = "δεν βλέπει έξω"
EKTOS_THAMMENO = "μέσα σε άλλον φέροντα"
VATHOS_XOROY_M = 0.05  # χωρίς πηγή: τόσο πέρα από το κομμάτι που λείπει κοιτάμε σε ποιον χώρο είμαστε
EKTOS_KATO = "μόνωση μόνο από πάνω"
ALLOI_OROFOI = "όροφοι"
PISO_THERMAINOMENOS = "θερμαινόμενος"
PISO_EKSO = "έξω και από τις δύο πλευρές"
PISO_AGNOSTO = "άγνωστο"
VIMA_PISO_M = 0.05  # χωρίς πηγή: βήμα με το οποίο ψάχνουμε τον χώρο πίσω από τον τοίχο
MIKROS_XOROS_M = 0.15  # χωρίς πηγή: ως τόσο μετά τον πρώτο χώρο ψάχνουμε μήπως υπάρχει μικρότερος, πιο συγκεκριμένος


@dataclass(frozen=True)
class OriaSynexeias:
    anoxi_m: float = field(default=0.012, metadata={"pigi": "χωρίς πηγή: τόσο απέχουν δύο όψεις του ίδιου επιπέδου"})
    gonia_moires: float = field(default=0.05, metadata={"pigi": "χωρίς πηγή: απόκλιση όψεων ίδιας διεύθυνσης"})
    min_platos_m: float = field(default=0.10, metadata={"pigi": "χωρίς πηγή: στενότερη κατακόρυφη λωρίδα δεν μετρά"})
    min_emvado_m2: float = field(default=0.02, metadata={"pigi": "χωρίς πηγή: μικρότερο κομμάτι δεν μετρά"})
    kalypsi: float = field(
        default=0.95, metadata={"pigi": "χωρίς πηγή: από τόσο μέρος του πλάτους η όψη μετρά ολόκληρη"}
    )
    lorida_m: float = field(default=0.03, metadata={"pigi": "χωρίς πηγή: στενότερες λωρίδες αγνοούνται"})
    megisto_keno_m: float = field(default=0.40, metadata={"pigi": "χωρίς πηγή: ως πόσο απέχει το «αμέσως»"})
    kommati_m: float = field(default=0.10, metadata={"pigi": "χωρίς πηγή: πάχος του κομματιού που λείπει"})
    eleftheri_m: float = field(default=2.0, metadata={"pigi": "χωρίς πηγή: τόσο ελεύθερο μπροστά σημαίνει έξω"})
    piso_m: float = field(default=0.80, metadata={"pigi": "χωρίς πηγή: ως τόσο πίσω από την όψη ψάχνουμε χώρο"})
    min_eleftheri: float = field(default=0.5, metadata={"pigi": "χωρίς πηγή: μέρος της όψης που βλέπει έξω"})


@dataclass(frozen=True)
class Armos:
    onoma: str
    kouti: tuple[float, ...]
    pigi: str


@dataclass(frozen=True)
class GymnoApoApofasi:
    poia: Epilogi
    logos: str
    pigi: str


@dataclass(frozen=True)
class Anamenetai:
    """Όψεις που μια απόφαση τις μονώνει σε επόμενη έκδοση. Μένουν στη λίστα, με την ένδειξη."""

    onoma: str
    kouti: tuple[float, ...]
    moires: int
    ekdosi: str
    pigi: str

    def pianei(self, moires: int, kentro: tuple[float, float, float]) -> bool:
        return moires == self.moires and all(self.kouti[i] <= kentro[i] <= self.kouti[i + 3] for i in range(3))


@dataclass(frozen=True)
class Toixoi:
    """Τοίχοι που δεν είναι φέρων και πρέπει να έχουν μόνωση μόνο όταν πίσω τους είναι θερμαινόμενος χώρος."""

    poia: Epilogi
    thermainomenoi: Epilogi  # ποιοι IfcSpace θερμαίνονται
    pigi: str
    mi_thermainomenoi: tuple[GymnoApoApofasi, ...] = ()  # ποιοι όχι και γιατί. Υπερισχύει

    def xoros(self, e: Any) -> str:
        """Τι λέει το έργο για έναν χώρο: θερμαινόμενος, ο λόγος που δεν είναι, ή άγνωστο."""
        logos = next((x.logos for x in self.mi_thermainomenoi if x.poia.pianei(e, [])), None)
        return logos or (PISO_THERMAINOMENOS if self.thermainomenoi.pianei(e, []) else PISO_AGNOSTO)


@dataclass(frozen=True)
class Apaitisi:
    """Κάθε όψη στον έξω αέρα με θερμαινόμενο χώρο πίσω ή δίπλα της έχει μόνωση, αλλιώς είναι λάθος."""

    pigi: str
    zones_ektos: tuple[str, ...] = ()  # ζώνες με δικούς τους κανόνες, π.χ. πιλοτή και υπόγειο
    paxos_opsis_m: float = field(
        default=0.10, metadata={"pigi": "επιλογή κατασκευαστή· το έργο βάζει το δικό του, π.χ. 0,08 ή περισσότερο"}
    )
    paxos_anoigmatos_m: float = field(
        default=0.03, metadata={"pigi": "κανόνας γραφείου §107: πλευρά στραμμένη στο άνοιγμα, δική μας επιλογή"}
    )
    anoxi_paxous_m: float = field(default=0.005, metadata={"pigi": "χωρίς πηγή: τόσο λεπτότερη μόνωση περνά"})
    dipla_m: float = field(default=0.30, metadata={"pigi": "χωρίς πηγή: ως τόσο πέρα από την άκρη της όψης, «δίπλα»"})
    max_platos_dipla_m: float = field(
        default=1.0, metadata={"pigi": "χωρίς πηγή: σε πλατύτερη όψη ο χώρος δίπλα στην άκρη της δεν μετρά"}
    )
    max_platos_pareias_m: float = field(default=0.45, metadata={"pigi": "χωρίς πηγή: πλατύτερη όψη δεν είναι παρειά"})
    thea_ekso_m: float = field(
        default=8.0, metadata={"pigi": "χωρίς πηγή: χωρίς χώρο μπροστά, εμπόδιο πιο κοντά από τόσο ίσως είναι φρεάτιο"}
    )
    max_anoigma_m: float = field(default=8.0, metadata={"pigi": "χωρίς πηγή: ως τόσο απέχει η απέναντι παρειά"})


@dataclass(frozen=True)
class Gymnes:
    """Λίστα με τις όψεις που δεν έχουν καθόλου μόνωση. Χωρίς `apaitisi` ενημερώνει, δεν σταματά."""

    ektos: tuple[GymnoApoApofasi, ...] = ()  # όσα μια απόφαση του έργου θέλει γυμνά
    zones: tuple[tuple[str, tuple[str, ...]], ...] = ()  # (όνομα, όροφοι του IFC), π.χ. υπόγειο και πιλοτή χωριστά
    anamenontai: tuple[Anamenetai, ...] = ()
    ypogeies: tuple[str, ...] = ()  # ζώνες που ίσως έχουν χώμα απέξω. Η πύλη δεν διαβάζει έδαφος: γράφεται «άγνωστο»
    toixoi: Toixoi | None = None  # τοίχοι πλήρωσης, χωριστή ομάδα
    apaitisi: Apaitisi | None = None  # χωρίς αυτό καμία γυμνή όψη δεν μετρά λάθος

    def zoni(self, orofos: str) -> str:
        return next((z for z, orofoi in self.zones if orofos in orofoi), ALLOI_OROFOI)


@dataclass(frozen=True)
class Rythmisi:
    """Το ``synexeia_opsis`` του αρχείου έργου."""

    feron: Epilogi
    monosi: Epilogi
    pigi: str
    xamila: Epilogi | None = None  # χαμηλά τοιχάκια: δεν μπαίνουν (§107.3)
    eksostis: Epilogi | None = None  # μέτωπα εξωστών: δεν μπαίνουν (§107.3)
    agnooun: Epilogi | None = None  # χρώμα, σοβάς: δεν καλύπτουν και δεν εμποδίζουν
    empodia: Epilogi = EMPODIA  # όσα κλείνουν τη θέα προς τα έξω
    xoroi_ekso: Epilogi | None = None  # IfcSpace που είναι έξω, αν δεν το λέει το PredefinedType (π.χ. εξώστης)
    armoi: tuple[Armos, ...] = ()
    idiotita_logou: tuple[str, str] | None = None  # (Pset, ιδιότητα) με τον λόγο κάθε μόνωσης (§107.4)
    logoi: tuple[str, ...] = ("θερμική", "συνέχεια όψης")
    logos_synexeias: str = "συνέχεια όψης"  # αυτός ο λόγος θέλει τη μόνωση να βλέπει έξω
    oria: OriaSynexeias = field(default_factory=OriaSynexeias)
    gymnes: Gymnes | None = None  # χωρίς αυτό δεν βγαίνει η λίστα


def _diavase_kouti(x: Any, onoma: str) -> tuple[float, ...]:
    kouti = tuple(float(y) for y in x)
    if len(kouti) != 6 or any(kouti[i] >= kouti[i + 3] for i in range(3)):
        raise ValueError(f"{onoma}: kouti = x0, y0, z0, x1, y1, z1 σε μέτρα")
    return kouti


def _diavase_me_logo(lista: Any, onoma: str) -> tuple[GymnoApoApofasi, ...]:
    r = []
    for x in lista:
        if set(x) != {"poia", "logos", "pigi"} or not str(x["logos"]).strip() or not str(x["pigi"]).strip():
            raise ValueError(f"κάθε {onoma} θέλει poia, logos και pigi")
        r.append(GymnoApoApofasi(diavase_epilogi(x["poia"]), str(x["logos"]), str(x["pigi"])))
        if r[-1].poia.ola:
            raise ValueError(f"το {onoma} δεν γίνεται «ola»")
    return tuple(r)


def _diavase_toixoi(d: Any) -> Toixoi:
    ypoxreotika = {"poia", "thermainomenoi", "pigi"}
    if not isinstance(d, dict) or ypoxreotika - set(d) or set(d) - ypoxreotika - {"mi_thermainomenoi"}:
        raise ValueError("gymnes.toixoi = {poia, thermainomenoi, mi_thermainomenoi, pigi}")
    if not str(d["pigi"]).strip():
        raise ValueError("gymnes.toixoi: η πηγή δεν μένει κενή")
    poia, thermainomenoi = diavase_epilogi(d["poia"]), diavase_epilogi(d["thermainomenoi"])
    if poia.ola or thermainomenoi.ola:
        raise ValueError("gymnes.toixoi: poia και thermainomenoi δεν γίνονται «ola»")
    mi = _diavase_me_logo(d.get("mi_thermainomenoi", []), "gymnes.toixoi.mi_thermainomenoi")
    if {x.logos for x in mi} & {PISO_THERMAINOMENOS, PISO_EKSO, PISO_AGNOSTO}:
        raise ValueError("gymnes.toixoi.mi_thermainomenoi: ο λόγος είναι δεσμευμένη λέξη της αναφοράς")
    return Toixoi(poia, thermainomenoi, str(d["pigi"]), mi)


def _diavase_apaitisi(d: Any, zones: Set[str]) -> Apaitisi:
    if not isinstance(d, dict) or "pigi" not in d:
        raise ValueError("gymnes.apaitisi: θέλει pigi")
    if not str(d["pigi"]).strip():
        raise ValueError("gymnes.apaitisi: η πηγή δεν μένει κενή")
    ektos = d.get("zones_ektos", [])
    if not isinstance(ektos, list) or set(ektos) - zones:
        raise ValueError("gymnes.apaitisi.zones_ektos: ονόματα από τις zones")
    k: dict[str, Any] = dict(d) | {"zones_ektos": tuple(ektos)}
    a = Apaitisi(**k)
    for f in dataclasses.fields(a):
        x = getattr(a, f.name)
        if f.name.endswith("_m") and (isinstance(x, bool) or not isinstance(x, int | float) or x <= 0):
            raise ValueError(f"gymnes.apaitisi.{f.name}: θετικός αριθμός")
    if a.anoxi_paxous_m >= a.paxos_anoigmatos_m or a.paxos_anoigmatos_m > a.paxos_opsis_m:
        raise ValueError("gymnes.apaitisi: ανοχή < πάχος στο άνοιγμα ≤ πάχος της όψης")
    return a


def _diavase_gymnes(d: Any) -> Gymnes:
    if not isinstance(d, dict) or set(d) - {"ektos", "zones", "anamenontai", "ypogeies", "toixoi", "apaitisi"}:
        raise ValueError("gymnes = {ektos, zones, anamenontai, ypogeies, toixoi, apaitisi}")
    if "apaitisi" in d and "toixoi" not in d:
        raise ValueError("gymnes.apaitisi: θέλει το gymnes.toixoi, που λέει ποιοι χώροι θερμαίνονται")
    ektos = _diavase_me_logo(d.get("ektos", []), "gymnes.ektos")
    zones = d.get("zones", {})
    if not isinstance(zones, dict) or not all(isinstance(v, list) and v for v in zones.values()):
        raise ValueError("gymnes.zones = {όνομα: [όροφοι του IFC]}")
    orofoi = [str(o) for v in zones.values() for o in v]
    if len(orofoi) != len(set(orofoi)) or ALLOI_OROFOI in zones:
        raise ValueError(f"gymnes.zones: κάθε όροφος σε μία ζώνη, το όνομα «{ALLOI_OROFOI}» είναι για τους υπόλοιπους")
    ypogeies = d.get("ypogeies", [])
    if not isinstance(ypogeies, list) or set(ypogeies) - set(zones):
        raise ValueError("gymnes.ypogeies: ονόματα από τις zones")
    anamenontai = []
    for x in d.get("anamenontai", []):
        if set(x) != {"onoma", "kouti", "moires", "ekdosi", "pigi"} or not all(
            str(x[k]).strip() for k in ("onoma", "ekdosi", "pigi")
        ):
            raise ValueError("κάθε gymnes.anamenontai θέλει onoma, kouti, moires, ekdosi και pigi")
        moires = float(x["moires"])
        if moires != int(moires) or not 0 <= moires < 360:
            raise ValueError(f"gymnes.anamenontai {x['onoma']}: moires ακέραιος από 0 ως 359")
        kouti = _diavase_kouti(x["kouti"], f"gymnes.anamenontai {x['onoma']}")
        anamenontai.append(Anamenetai(str(x["onoma"]), kouti, int(moires), str(x["ekdosi"]), str(x["pigi"])))
    return Gymnes(
        ektos,
        tuple((str(k), tuple(str(o) for o in v)) for k, v in zones.items()),
        tuple(anamenontai),
        tuple(ypogeies),
        _diavase_toixoi(d["toixoi"]) if "toixoi" in d else None,
        _diavase_apaitisi(d["apaitisi"], set(zones)) if "apaitisi" in d else None,
    )


def diavase_rythmisi(d: Any) -> Rythmisi:
    try:
        if not isinstance(d, dict):
            raise ValueError("δεν είναι αντικείμενο")
        agnosta = set(d) - {f.name for f in dataclasses.fields(Rythmisi)}
        leipoun = {"feron", "monosi", "pigi"} - set(d)
        if agnosta or leipoun:
            raise ValueError(f"λείπουν {sorted(leipoun)}, περισσεύουν {sorted(agnosta)}")
        if not str(d["pigi"]).strip():
            raise ValueError("η πηγή δεν μένει κενή")
        k: dict[str, Any] = {"pigi": str(d["pigi"])}
        for n in ("feron", "monosi", "xamila", "eksostis", "agnooun", "empodia", "xoroi_ekso"):
            if n in d:
                k[n] = diavase_epilogi(d[n])
                if k[n].ola:
                    raise ValueError(f"το {n} δεν γίνεται «ola»")
        armoi = []
        for a in d.get("armoi", []):
            if set(a) != {"onoma", "kouti", "pigi"} or not str(a["pigi"]).strip():
                raise ValueError("κάθε αρμός θέλει onoma, kouti και pigi")
            armoi.append(Armos(str(a["onoma"]), _diavase_kouti(a["kouti"], f"αρμός {a['onoma']}"), str(a["pigi"])))
        if "idiotita_logou" in d:
            pset, _, idiotita = str(d["idiotita_logou"]).partition(".")
            if not pset or not idiotita:
                raise ValueError("idiotita_logou = «Pset.Ιδιότητα»")
            k["idiotita_logou"] = (pset, idiotita)
        if "logoi" in d:
            if not isinstance(d["logoi"], list) or not d["logoi"]:
                raise ValueError("logoi = λίστα με τους επιτρεπτούς λόγους")
            k["logoi"] = tuple(str(x) for x in d["logoi"])
        if "logos_synexeias" in d:
            k["logos_synexeias"] = str(d["logos_synexeias"])
        if "idiotita_logou" in k and k.get("logos_synexeias", Rythmisi.logos_synexeias) not in k.get(
            "logoi", Rythmisi.logoi
        ):
            raise ValueError("το logos_synexeias είναι ένας από τους logoi")
        oria = OriaSynexeias(**d.get("oria", {}))
        if any(not isinstance(x, (int, float)) or isinstance(x, bool) or x <= 0 for x in dataclasses.astuple(oria)):
            raise ValueError("κάθε όριο είναι θετικός αριθμός")
        if "gymnes" in d:
            k["gymnes"] = _diavase_gymnes(d["gymnes"])
        return Rythmisi(**k, armoi=tuple(armoi), oria=oria)
    except (TypeError, ValueError, KeyError) as e:
        raise ValueError(f"synexeia_opsis: {e}") from e


class _Soma(Protocol):
    @property
    def e(self) -> Any: ...
    @property
    def v(self) -> Fl: ...
    @property
    def t(self) -> NDArray[np.int64]: ...


# λοξή ακτίνα, για να μην πέσει πάνω σε ακμές, και δύο κάθετες σε αυτήν
AKTINA = np.array([0.5773, 0.5211, 0.6286])
_K1 = np.array([AKTINA[1], -AKTINA[0], 0.0]) / np.hypot(AKTINA[0], AKTINA[1])
KATHETA = np.stack([_K1, np.cross(AKTINA, _K1)], axis=1)


@dataclass(frozen=True)
class Xoros:
    """Το σώμα ενός IfcSpace και αν ο χώρος είναι έξω (εξώστης, ημιυπαίθριος) ή μέσα."""

    ekso: bool
    v: Fl
    t: NDArray[np.int64]
    onoma: str = ""
    thermansi: str = PISO_AGNOSTO  # τι λέει το έργο για τη θέρμανσή του

    @cached_property
    def ogkos(self) -> float:
        a, b, c = (self.v[self.t[:, i]] for i in range(3))
        return float(abs((a * np.cross(b, c)).sum()) / 6)

    @cached_property
    def kouti(self) -> tuple[Fl, Fl]:
        return self.v.min(axis=0), self.v.max(axis=0)

    @cached_property
    def skia(self) -> tuple[Fl, Fl]:
        """Τα όρια κάθε τριγώνου όπως φαίνεται κοιτώντας κατά την `AKTINA`."""
        s = (self.v @ KATHETA)[self.t]
        return s.min(axis=1), s.max(axis=1)

    def periexei(self, q: Fl) -> bool:
        return bool(self.periexoun(q[None])[0])

    def periexoun(self, simeia: Fl) -> NDArray[np.bool_]:
        """Ποια σημεία είναι μέσα στο σώμα."""
        r = ((simeia > self.kouti[0]) & (simeia < self.kouti[1])).all(axis=1)
        if not r.any():
            return np.asarray(r)
        # μονός αριθμός τομών = μέσα. Τρίγωνο που δεν σκιάζει κανένα σημείο δεν τέμνεται
        d = AKTINA
        s = simeia[r] @ KATHETA
        k0, k1 = self.skia
        t = self.t[(k0 <= s.max(axis=0) + 1e-6).all(axis=1) & (k1 >= s.min(axis=0) - 1e-6).all(axis=1)]
        a, b, c = (self.v[t[:, i]] for i in range(3))
        e1, e2 = b - a, c - a
        h = np.cross(d, e2)
        det = (e1 * h).sum(axis=1)
        ok = np.abs(det) > 1e-12
        a, e1, e2, h, det = a[ok], e1[ok], e2[ok], h[ok], det[ok]
        poia = np.flatnonzero(r)
        for m in np.array_split(poia, 1 + len(poia) * len(a) // 200_000):
            w = simeia[m][:, None] - a
            k = np.cross(w, e1)
            x, y, s = (w * h).sum(axis=2) / det, (k @ d) / det, (e2 * k).sum(axis=2) / det
            r[m] = ((x >= 0) & (y >= 0) & (x + y <= 1) & (s > 0)).sum(axis=1) % 2 == 1
        return np.asarray(r)


class Somata:
    """Σώματα με τα κουτιά τους σε πίνακα: πρώτα το κουτί, μετά η ακριβής εξέταση."""

    def __init__(self, x: Sequence[Xoros]) -> None:
        self.x = np.array([*x, None], dtype=object)[:-1]
        self.kato = np.array([s.kouti[0] for s in x], dtype=np.float64).reshape(-1, 3)
        self.ano = np.array([s.kouti[1] for s in x], dtype=np.float64).reshape(-1, 3)

    def konta(self, q: Fl) -> list[Xoros]:
        """Όσα το κουτί τους αγγίζει το κουτί των σημείων."""
        return list(self.x[(self.kato < q.max(axis=0)).all(axis=1) & (self.ano > q.min(axis=0)).all(axis=1)])


def ekso_xoros(e: Any, r: Rythmisi) -> bool | None:
    """Έξω, μέσα, ή κενό όταν ο χώρος δεν το λέει."""
    if r.xoroi_ekso is not None and r.xoroi_ekso.pianei(e, []):
        return True
    return {"EXTERNAL": True, "INTERNAL": False}.get(str(getattr(e, "PredefinedType", None)))


@dataclass(frozen=True)
class Kommati:
    """Ένα κομμάτι όψης χωρίς μόνωση. `ektos`: γιατί δεν μετρά ως λάθος, ή κενό."""

    gid: str
    moires: int  # προς τα πού κοιτά η όψη, από τον άξονα x
    emvado: float
    platos: tuple[float, float]  # κατά μήκος της όψης
    z: tuple[float, float]
    kentro: tuple[float, float, float]
    apo: str  # «κάτω» ή «πάνω»: από πού έρχεται η μόνωση. Κενό: δεν έχει ούτε από κάτω ούτε από πάνω
    ektos: str
    gymno: float  # πλάτος ολόκληρης της γυμνής όψης, από την οποία αυτό είναι μία λωρίδα
    antifatikoi: tuple[str, ...]  # χώροι του IFC που διαφωνούν αν εδώ είναι έξω
    piso: str = ""  # τι χώρος είναι πίσω: σε τοίχο πλήρωσης, και στον φέροντα όταν υπάρχει `apaitisi`
    toixos: bool = False  # τοίχος πλήρωσης, όχι φέρων
    dipla: str = ""  # τι χώρος είναι στο πλάι, πάνω ή κάτω, όταν πίσω δεν βρέθηκε χώρος ή είναι έξω
    elaxisto: float = 0.0  # το πάχος μόνωσης που ζητά η `apaitisi`
    amfivolo: bool = False  # έξω μόνο κατά την απόσταση, και απέναντι κάτι κλείνει τη θέα: ίσως φρεάτιο ή κλιμακοστάσιο
    lepti: bool = False  # έχει μόνωση, λεπτότερη από το `elaxisto`


def _meri(g: Any) -> list[Any]:
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 0]


def _dieythynseis(n: Fl, emvada: Fl, anoxi: float) -> list[Fl]:
    """Οι διευθύνσεις των όψεων, η μεγαλύτερη πρώτα. Κρατιέται η ακριβής: σε μήκος 40 μ. η στρογγύλη ξεφεύγει."""
    r = []
    menei = np.ones(len(n), bool)
    seira = np.argsort(-emvada, kind="stable")
    for i in seira:
        if menei[i]:
            r.append(n[i])
            menei &= n @ n[i] < anoxi
    return r


class _Opseis:
    """Τα κατακόρυφα τρίγωνα που κοιτούν σε μία διεύθυνση, ως πολύγωνα (κατά μήκος, ύψος)."""

    def __init__(self, tr: Fl, poios: NDArray[np.int64], n: Fl) -> None:
        y = np.array([-n[1], n[0]])
        self.d = (tr[:, :, :2] @ n).mean(axis=1)
        s = np.argsort(self.d, kind="stable")
        self.d, self.poios = self.d[s], poios[s]
        self._uz = np.stack([tr[s][:, :, :2] @ y, tr[s][:, :, 2]], axis=2)

    def pol(self, k: Any) -> Any:
        return shapely.polygons(self._uz[k])

    def sto(self, d: float, anoxi: float) -> slice:
        return slice(int(np.searchsorted(self.d, d - anoxi)), int(np.searchsorted(self.d, d + anoxi, "right")))

    def enosi(self, k: Any) -> Any:
        return shapely.union_all(shapely.buffer(self.pol(k), 5e-4, join_style="mitre"))


def _xoris_lorides(g: Any, o: OriaSynexeias) -> list[Any]:
    """Τα κομμάτια που μένουν χωρίς τις στενές λωρίδες, όσα έχουν το ελάχιστο πλάτος και εμβαδόν."""
    g = g.buffer(-o.lorida_m / 2, join_style="mitre").buffer(o.lorida_m / 2, join_style="mitre")
    return [p for p in _meri(g) if p.bounds[2] - p.bounds[0] >= o.min_platos_m and p.area >= o.min_emvado_m2]


def _diastimata(g: Any, elaxisto: float) -> list[tuple[float, float]]:
    """Πού απλώνονται κατά μήκος τα κομμάτια του `g`, ενωμένα. Στενότερα από το `elaxisto` δεν μετρούν."""
    r: list[tuple[float, float]] = []
    for u0, u1 in sorted((q.bounds[0], q.bounds[2]) for q in _meri(g) if q.bounds[3] - q.bounds[1] > 5e-3):
        if r and u0 <= r[-1][1] + 2e-3:
            r[-1] = (r[-1][0], max(r[-1][1], u1))
        else:
            r.append((u0, u1))
    return [x for x in r if x[1] - x[0] >= elaxisto]


def _leipoun(
    gymna: list[tuple[int, Any]], monosi: Any, o: OriaSynexeias
) -> tuple[list[tuple[int, Any, str]], list[tuple[int, Any]]]:
    """(γυμνά κομμάτια με μόνωση αμέσως από κάτω ή από πάνω, τα υπόλοιπα). Το ένα δίνει συνέχεια στο επόμενο.

    Κάθε κατακόρυφη λωρίδα κρίνεται μόνη της: αν η μόνωση πιάνει μέρος του πλάτους, λείπει μόνο εκείνο το μέρος."""
    r: list[tuple[int, Any, str]] = []
    bimata = np.unique([*np.arange(0.01, o.megisto_keno_m, min(o.min_platos_m, 0.05)), o.megisto_keno_m])
    oura = list(gymna)
    allagi = not monosi.is_empty
    while allagi:
        allagi = False
        menoun: list[tuple[int, Any]] = []
        for i, p in oura:
            ypoloipa = [p]
            for sg, apo in ((-1, "κάτω"), (1, "πάνω")):
                epomena = []
                for y in ypoloipa:
                    x0, z0, x1, z1 = y.bounds
                    zoni = shapely.union_all([translate(y, 0, sg * h) for h in bimata]).difference(y)
                    # μια γραμμή λίγων χιλιοστών από κομμάτι που πέφτει πάνω στο ίδιο σημείο δεν είναι μόνωση δίπλα
                    d = _diastimata(monosi.intersection(zoni), o.min_platos_m)
                    if sum(u1 - u0 for u0, u1 in d) >= o.kalypsi * (x1 - x0):
                        d = [(x0, x1)]
                    if not d:
                        epomena.append(y)
                        continue
                    lorides = shapely.union_all([box(u0, z0 - 1, u1, z1 + 1) for u0, u1 in d])
                    for q in _xoris_lorides(y.intersection(lorides), o):
                        r.append((i, q, apo))
                        monosi = monosi.union(q.buffer(1e-3))
                    epomena += _xoris_lorides(y.difference(lorides), o)
                    allagi = True
                ypoloipa = epomena
            menoun += [(i, y) for y in ypoloipa]
        oura = menoun
    return r, oura


def _simeia(p: Any) -> list[tuple[float, float]]:
    """Πλέγμα σημείων πάνω στο κομμάτι (κατά μήκος, ύψος)."""
    x0, z0, x1, z1 = p.bounds
    plegma = [(float(x), float(z)) for x in np.linspace(x0, x1, 7)[1:-1] for z in np.linspace(z0, z1, 9)[1:-1]]
    return [s for s in plegma if p.contains(shapely.Point(s))] or [p.representative_point().coords[0]]


def _mprosta(p: Any, d: float, nd: Fl) -> Fl:
    """Τα σημεία του κομματιού στον χώρο, στο επίπεδο `d` κατά τη διεύθυνση της όψης."""
    s = np.array(_simeia(p), dtype=np.float64)
    return np.column_stack([d * nd + s[:, :1] * np.array([-nd[1], nd[0]]), s[:, 1]])


def _xoros_mprosta(p: Any, d: float, nd: Fl, xoroi: Somata, o: OriaSynexeias) -> bool | None:
    """Αν μπροστά στην όψη είναι έξω, κατά τους χώρους του IFC. Κενό όταν στη μισή όψη δεν υπάρχει χώρος.

    Ο εξώστης υπερισχύει: ο χώρος ολόκληρου του διαμερίσματος συχνά τον περιέχει."""
    s = _mprosta(p, d + o.kommati_m + VATHOS_XOROY_M, nd)
    konta = xoroi.konta(s)
    ekso = mesa = 0
    mesa_se = [(x.ekso, x.periexoun(s)) for x in konta]
    for i in range(len(s)):
        v = {e for e, m in mesa_se if m[i]}
        ekso += True in v
        mesa += v == {False}
    return None if 2 * (ekso + mesa) < len(s) else ekso >= mesa


def _antifatikoi(p: Any, d: float, nd: Fl, xoroi: Somata, o: OriaSynexeias) -> tuple[str, ...]:
    """Χώροι στο ίδιο σημείο μπροστά στην όψη, ένας έξω και ένας μέσα, που δεν μπορούν να ισχύουν και οι δύο.

    Χώρος που περιέχει ολόκληρο τον εξώστη δεν είναι αντίφαση: έτσι γράφεται συχνά το διαμέρισμα."""
    r: set[str] = set()
    s = _mprosta(p, d + o.kommati_m + VATHOS_XOROY_M, nd)
    konta = xoroi.konta(s)
    for q in s:
        ekei = [x for x in konta if x.periexei(q)]
        for a in (x for x in ekei if x.ekso):
            for b in (x for x in ekei if not x.ekso):
                if (b.v.min(axis=0) > a.v.min(axis=0) + 0.02).any() or (b.v.max(axis=0) < a.v.max(axis=0) - 0.02).any():
                    r |= {a.onoma, b.onoma}
    return tuple(sorted(r))


def _thammeno(p: Any, d: float, nd: Fl, feronta: Somata, idio: Xoros) -> bool:
    """Αν η μισή όψη βρίσκεται μέσα στο σώμα άλλου φέροντα. Η ίδια η επικάλυψη κρίνεται χωριστά."""
    q = _mprosta(p, d + 0.01, nd)
    somata = [x for x in feronta.konta(q) if x is not idio]
    return 2 * sum(any(x.periexei(k) for x in somata) for k in q) >= len(q)


def _piso(p: Any, d: float, nd: Fl, kleista: Somata, xoroi: Somata, o: OriaSynexeias) -> str:
    """Τι χώρος είναι πίσω από τον τοίχο. Άγνωστο όταν στη μισή όψη το IFC δεν το λέει.

    Προχωρά προς τα μέσα, βγαίνει από κάθε τοίχο και κοιτά τον πρώτο χώρο. Ανάμεσα στο διαμέρισμα και στο δωμάτιό του
    υπερισχύει ο μικρότερος."""
    vathi = np.arange(VIMA_PISO_M, o.piso_m + 1e-9, VIMA_PISO_M)
    s = _mprosta(p, d, nd)
    n3 = np.array([nd[0], nd[1], 0.0])
    zoni = np.concatenate([s - vathi[0] * n3, s - vathi[-1] * n3])
    somata, konta = kleista.konta(zoni), xoroi.konta(zoni)
    # κάθε σημείο σε κάθε βάθος, όλα μαζί για κάθε σώμα
    ola = (s[:, None] - vathi[:, None] * n3).reshape(-1, 3)
    se_soma = np.zeros(len(ola), dtype=np.bool_)
    for x in somata:
        se_soma |= x.periexoun(ola)
    se_xoro = [(x, x.periexoun(ola)) for x in konta]
    psifoi: Counter[str] = Counter()
    for i in range(len(s)):
        ekei: dict[int, Xoros] = {}
        proto = np.inf
        for j, h in enumerate(vathi, i * len(vathi)):
            if h > proto + MIKROS_XOROS_M + 1e-9:
                break
            if se_soma[j]:
                if ekei:
                    break  # επόμενος τοίχος: ο χώρος πίσω από τον πρώτο τελείωσε
                continue
            neoi = {id(x): x for x, m in se_xoro if m[j]}
            if neoi and not ekei:
                proto = h
            ekei |= neoi
        if ekei:
            x = min(ekei.values(), key=lambda x: (x.ogkos, x.onoma))
            psifoi[PISO_EKSO if x.ekso else x.thermansi] += 1
    if 2 * sum(psifoi.values()) < len(s):
        return PISO_AGNOSTO
    return min(psifoi, key=lambda k: (-psifoi[k], k))


class _Thea:
    """Τα τρίγωνα που κλείνουν τη θέα σε μία διεύθυνση, με τα όριά τους."""

    def __init__(self, te: Fl, nd: Fl) -> None:
        y = np.array([-nd[1], nd[0]])
        self.uz = np.stack([te[:, :, :2] @ y, te[:, :, 2]], axis=2)
        self.w = te[:, :, :2] @ nd
        self.w0, self.w1 = self.w.min(axis=1), self.w.max(axis=1)
        self.uz0, self.uz1 = self.uz.min(axis=1), self.uz.max(axis=1)


def _eleftheri(p: Any, d: float, t: _Thea, o: OriaSynexeias, os_m: float | None = None) -> float:
    """Μέρος της όψης που έχει ελεύθερο χώρο μπροστά: ακτίνες κάθετες στην όψη, μετά το πάχος του κομματιού."""
    x0, z0, x1, z1 = p.bounds
    simeia = _simeia(p)
    apo, os = d + o.kommati_m + 0.02, d + (os_m or o.eleftheri_m)
    k = np.flatnonzero((t.w1 > apo) & (t.w0 < os))
    k = k[(t.uz1[k] > (x0, z0)).all(axis=1) & (t.uz0[k] < (x1, z1)).all(axis=1)]
    uz, w = t.uz[k], t.w[k]
    a, e1, e2 = uz[:, 0], uz[:, 1] - uz[:, 0], uz[:, 2] - uz[:, 0]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    m = np.abs(det) > 1e-9
    a, e1, e2, w, det = a[m], e1[m], e2[m], w[m], det[m]
    kleista = 0
    for x, z in simeia:
        q = np.array([x, z]) - a
        b = (q[:, 0] * e2[:, 1] - q[:, 1] * e2[:, 0]) / det
        c = (e1[:, 0] * q[:, 1] - e1[:, 1] * q[:, 0]) / det
        h = w[:, 0] * (1 - b - c) + w[:, 1] * b + w[:, 2] * c
        kleista += bool(((b >= 0) & (c >= 0) & (b + c <= 1) & (h > apo) & (h < os)).any())
    return 1 - kleista / len(simeia)


def _ti_xoros(simeia: Fl, xoroi: Somata) -> list[str]:
    """Τι χώρος είναι σε κάθε σημείο, κενό όταν το IFC δεν έχει κανέναν. Ανάμεσα σε πολλούς ο έξω, μετά ο μικρότερος."""
    konta = xoroi.konta(np.concatenate([simeia - 1e-3, simeia + 1e-3]))
    r = [""] * len(simeia)
    # από τον τελευταίο στον πρώτο: ο πιο σημαντικός γράφει από πάνω
    for x in sorted(konta, key=lambda x: (not x.ekso, x.ogkos, x.onoma), reverse=True):
        for i in np.flatnonzero(x.periexoun(simeia)):
            r[i] = PISO_EKSO if x.ekso else x.thermansi
    return r


def _dipla(p: Any, d: float, nd: Fl, xoroi: Somata, piso: str, o: OriaSynexeias, a: Apaitisi) -> str:
    """Τι χώρος είναι δίπλα στην όψη, ως `dipla_m` πέρα από τις άκρες της. Κενό: κανένας, ή δεν αλλάζει κάτι.

    Στο πλάι κοιτά μόνο στις στενές όψεις: σε πλατιά η άκρη δεν λέει κάτι για όλη. Πάνω και κάτω κοιτά όταν πίσω δεν
    βρέθηκε χώρος: δοκός και μέτωπο πλάκας είναι πιο ψηλά από την οροφή του χώρου και πιο χαμηλά από το δάπεδό του."""
    x0, z0, x1, z1 = p.bounds
    y = np.array([-nd[1], nd[0]])

    def simeia(vathos: float, u: Fl, z: Fl) -> Fl:
        uu, zz = (g.ravel() for g in np.meshgrid(u, z, indexing="ij"))
        return np.column_stack([(d - vathos) * nd + uu[:, None] * y, zz])

    # έξω και από πίσω: μόνο ό,τι ακουμπά στο πλάι. Άγνωστο πίσω: όσο βαθιά ψάχνει και το `_piso`
    vathi = np.arange(VIMA_PISO_M, (o.piso_m if piso == PISO_AGNOSTO else o.kommati_m) + 1e-9, VIMA_PISO_M)
    if x1 - x0 <= a.max_platos_dipla_m:
        u = np.arange(x0 - a.dipla_m, x1 + a.dipla_m + 1e-9, VIMA_PISO_M)
        for vathos in vathi:
            ti = np.array(_ti_xoros(simeia(vathos, u, np.linspace(z0, z1, 5)[1:-1]), xoroi)).reshape(len(u), 3)
            if (2 * (ti == PISO_THERMAINOMENOS).sum(axis=1) > 3).any():
                return PISO_THERMAINOMENOS
    if piso != PISO_AGNOSTO:
        return ""
    u = np.linspace(x0, x1, 7)[1:-1]
    h = np.arange(VIMA_PISO_M, a.dipla_m + 1e-9, VIMA_PISO_M)
    ti = np.array([_ti_xoros(simeia(vathos, u, np.concatenate([z0 - h, z1 + h])), xoroi) for vathos in vathi])
    ana_u = ti.reshape(len(vathi), len(u), -1).transpose(1, 0, 2).reshape(len(u), -1)
    for x in (PISO_THERMAINOMENOS, *sorted(set(ana_u.ravel().tolist()) - {"", PISO_AGNOSTO, PISO_THERMAINOMENOS})):
        if 2 * (ana_u == x).any(axis=1).sum() > len(u):
            return str(x)
    return ""


def _olo_platos(p: Any, epipedo: Any) -> float:
    """Πόσο πλατιά είναι ολόκληρη η όψη γύρω από το κομμάτι. `epipedo`: όλες οι όψεις του ίδιου επιπέδου."""
    x0, _, x1, _ = p.bounds
    k = p.representative_point()
    grammi = shapely.LineString([(x0 - 10, k.y), (x1 + 10, k.y)]).intersection(epipedo)
    return max((float(g.length) for g in shapely.get_parts(grammi) if g.distance(k) < 1e-6), default=float(x1 - x0))


def _parei(p: Any, d: float, nd: Fl, olo: float, thea: Any, o: OriaSynexeias, a: Apaitisi) -> bool:
    """Αν η όψη είναι στραμμένη στο άνοιγμα: στενή, με άλλη απέναντί της, και από τη μία άκρη της βγαίνει κανείς έξω.

    `olo`: το πλάτος ολόκληρης της όψης. `thea(διεύθυνση)`: τι κλείνει τη θέα προς τα εκεί."""
    x0, z0, x1, z1 = p.bounds
    if olo > a.max_platos_pareias_m or _eleftheri(p, d, thea(nd), o, a.max_anoigma_m) >= o.min_eleftheri:
        return False
    y = np.array([-nd[1], nd[0]])
    # μπροστά στην όψη, 5 ως 15 εκ., προς τη μία και προς την άλλη άκρη της
    return any(
        _eleftheri(
            box(min(s * (d + 0.05), s * (d + 0.15)), z0, max(s * (d + 0.05), s * (d + 0.15)), z1),
            w,
            thea(f),
            o,
            a.max_anoigma_m,
        )
        >= o.min_eleftheri
        for f, s, w in ((y, -1, x1 - o.kommati_m), (-y, 1, -x0 - o.kommati_m))
    )


def _leptes(p: Any, d: float, nd: Fl, monoseis: Somata, paxos: float) -> float:
    """Μέρος του κομματιού όπου η μόνωση δεν φτάνει ως το `paxos`."""
    s = _mprosta(p, d, nd)
    n3 = np.array([nd[0], nd[1], 0.0])
    konta = monoseis.konta(np.concatenate([s, s + paxos * n3]))
    kalymmena = np.ones(len(s), dtype=np.bool_)
    for h in (paxos / 2, paxos):
        ekei = np.zeros(len(s), dtype=np.bool_)
        for x in konta:
            ekei |= x.periexoun(s + h * n3)
        kalymmena &= ekei
    return float(1 - kalymmena.mean())


def ekdosi() -> str:
    """Αλλάζει με κάθε αλλαγή στον κώδικα που βγάζει τα αποτελέσματα."""
    return ekdosi_kodika(sys.modules[__name__], epilogi)


def _zones(p: Any, d: float, o: OriaSynexeias, ap: Apaitisi | None) -> list[tuple[str, Zoni]]:
    """Ό,τι μπορεί να διαβάσει η κρίση ενός κομματιού: τι το σκεπάζει ή είναι πίσω του, οι χώροι γύρω του, η θέα."""
    x0, z0, x1, z1 = p.bounds
    piso = max(o.piso_m, o.kommati_m)
    h, thea = (0.0, o.eleftheri_m) if ap is None else (ap.dipla_m, max(o.eleftheri_m, ap.thea_ekso_m, ap.max_anoigma_m))
    r: list[tuple[str, Zoni]] = [
        ("kleista", (d - piso, d + 0.01, x0, x1, z0, z1)),
        ("xoroi", (d - piso, d + o.kommati_m + VATHOS_XOROY_M, x0 - h, x1 + h, z0 - h, z1 + h)),
        ("empodia", (d, d + thea, x0, x1, z0, z1)),
    ]
    if ap is not None:  # η `_parei` κοιτά κατά μήκος της όψης
        r.append(("empodia", (d, d + 0.15, x0 - ap.max_anoigma_m, x1 + ap.max_anoigma_m, z0, z1)))
    return r


def vres(
    st: Mapping[str, _Soma],
    layers: Any,
    r: Rythmisi,
    xoroi: Sequence[Xoros] = (),
    apothiki: Apotelesmata | None = None,
) -> list[Kommati]:
    """Κάθε κομμάτι όψης φέροντος όπου λείπει η συνέχεια της μόνωσης. `layers(gid)`: τα layers ενός στοιχείου.

    Με `gymnes` στη ρύθμιση, και όσα δεν έχουν μόνωση ούτε από κάτω ούτε από πάνω (κενό `apo`). Με `gymnes.toixoi`
    και οι γυμνές όψεις των τοίχων πλήρωσης, με γεμάτο το `piso`. Κρίνονται χωριστά: δεν αλλάζουν τίποτα στον φέροντα.

    Αν η όψη είναι έξω το λέει ο χώρος μπροστά της. Χωρίς χώρο εκεί, κρίνει ο ελεύθερος χώρος ως το πρώτο εμπόδιο.

    Με `apothiki` ξαναμετριούνται μόνο τα επίπεδα και τα κομμάτια που άλλαξαν αυτά ή οι γείτονές τους. Ό,τι καινούργιο
    διαβάζει ο υπολογισμός μπαίνει και στο κλειδί του."""
    o = r.oria
    apothiki = apothiki or Apotelesmata(None, ELEGXOS, "")

    def pianei(x: Epilogi | None, g: str) -> bool:
        return x is not None and x.pianei(st[g].e, layers(g) if x.layer else [])

    gids = [g for g in sorted(st) if not pianei(r.agnooun, g)]
    monosi = np.array([pianei(r.monosi, g) for g in gids], bool)
    feron = np.array([pianei(r.feron, g) and not pianei(r.xamila, g) for g in gids], bool) & ~monosi
    for onoma, k in (("feron", feron), ("monosi", monosi)):
        if not k.any():
            raise ValueError(f"synexeia_opsis: το {onoma} δεν πιάνει κανένα στοιχείο του μοντέλου")
    toixoi = r.gymnes.toixoi if r.gymnes else None
    toixos = np.array([toixoi is not None and pianei(toixoi.poia, g) and not pianei(r.xamila, g) for g in gids], bool)
    toixos &= ~monosi & ~feron
    eksostis = {i for i, g in enumerate(gids) if feron[i] and pianei(r.eksostis, g)}
    ola = np.concatenate([st[g].v[st[g].t] for g in gids])
    poios = np.repeat(np.arange(len(gids)), [len(st[g].t) for g in gids])
    n = np.cross(ola[:, 1] - ola[:, 0], ola[:, 2] - ola[:, 0])
    m = np.linalg.norm(n, axis=1)
    kat = (m > 1e-7) & (np.abs(n[:, 2]) < 1e-3 * m)
    tr, tp = ola[kat], poios[kat]
    nn, emvada = n[kat, :2] / np.linalg.norm(n[kat, :2], axis=1)[:, None], m[kat] / 2
    einai_empodio = np.array([pianei(r.empodia, g) for g in gids], bool)
    syn = float(np.cos(np.radians(o.gonia_moires)))
    mk = monosi[tp]
    gymna_ektos: dict[int, str] = {}
    for x in reversed(r.gymnes.ektos if r.gymnes else ()):
        gymna_ektos |= {i: x.logos for i, g in enumerate(gids) if (feron[i] or toixos[i]) and pianei(x.poia, g)}
    mprosta = Somata(xoroi)
    soma = {i: Xoros(False, st[g].v, st[g].t) for i, g in enumerate(gids) if feron[i] or toixos[i]}
    feronta, kleista = Somata([x for i, x in soma.items() if feron[i]]), Somata(list(soma.values()))
    ap = r.gymnes.apaitisi if r.gymnes else None
    monoseis = Somata([Xoros(False, st[g].v, st[g].t) for i, g in enumerate(gids) if monosi[i]] if ap else [])

    # τα κλειδιά: κάθε στοιχείο με τον ρόλο του, και οι χώροι με ό,τι λέει το έργο για αυτούς
    rolos = [tuple(bool(x[i]) for x in (feron, monosi, toixos, einai_empodio)) for i in range(len(gids))]
    geitones = Geitones(
        [(st[g].v, st[g].t, rolos[i]) for i, g in enumerate(gids)]
        + [(x.v, x.t, ("xoros", x.ekso, x.onoma, x.thermansi)) for x in xoroi],
        {
            "kleista": np.concatenate([feron | toixos, np.zeros(len(xoroi), dtype=np.bool_)]),
            "empodia": np.concatenate([einai_empodio, np.zeros(len(xoroi), dtype=np.bool_)]),
            "xoroi": np.arange(len(gids) + len(xoroi)) >= len(gids),
        },
    )
    geitones_monosi = Geitones([(x.v, x.t, ()) for x in monoseis.x])
    # χωρίς τα κείμενα και τις ζώνες ορόφων, που δεν μπαίνουν σε καμία μέτρηση εδώ
    arithmoi = [getattr(ap, f.name) for f in dataclasses.fields(Apaitisi) if f.name.endswith("_m")] if ap else None
    kanones = (dataclasses.astuple(o), arithmoi, r.gymnes is None)
    oria_tr = np.cumsum([0, *(len(st[g].t) for g in gids)])

    def thea_gyro(p: Any, d: float, nd: Fl) -> Any:
        """Τι κλείνει τη θέα γύρω από το κομμάτι, ανά διεύθυνση: μόνο από όσα στοιχεία είναι στο κλειδί του."""
        poia = geitones.poia(nd, [z for z in _zones(p, d, o, ap) if z[0] == "empodia"])
        tr = np.concatenate([ola[:0], *(ola[oria_tr[i] : oria_tr[i + 1]] for i in poia)])
        return cache(lambda k: _Thea(tr, np.frombuffer(k)))

    def leptes(p: Any, d: float, nd: Fl, paxos: float) -> float:
        x0, z0, x1, z1 = p.bounds
        ekei = geitones_monosi.se(nd, [("", (d, d + paxos, x0, x1, z0, z1))])
        kleidi = ("lepti", p.wkb, d, nd, paxos, ekei)
        return float(apothiki.pare(kleidi, _leptes, p, d, nd, monoseis, paxos))

    def krine(i: int, p: Any, d: float, nd: Fl, ektos: str, apo: str, olo: float, kato: bool) -> Any:
        """Αν η όψη μετρά και τι χώρος είναι γύρω της. `kato`: έχει μόνωση και από κάτω της, στο ίδιο επίπεδο."""
        ana_diefthynsi = thea_gyro(p, d, nd)

        def thea(n: Fl) -> _Thea:
            r: _Thea = ana_diefthynsi(n.tobytes())
            return r

        if ektos:
            pass
        elif _thammeno(p, d, nd, feronta, soma[i]):
            ektos = EKTOS_THAMMENO
        elif (
            not ekso
            if (ekso := _xoros_mprosta(p, d, nd, mprosta, o)) is not None
            else _eleftheri(p, d, thea(nd), o) < o.min_eleftheri
        ):
            ektos = EKTOS_MESA
        elif apo and not kato:
            ektos = EKTOS_KATO
        piso, dipla, elaxisto, amfivolo = "", "", 0.0, False
        metra = ektos in ("", EKTOS_KATO)
        if toixos[i] or (ap is not None and metra):
            piso = _piso(p, d, nd, kleista, mprosta, o) if metra else PISO_AGNOSTO
        if ap is not None and metra:
            if piso in (PISO_AGNOSTO, PISO_EKSO):
                dipla = _dipla(p, d, nd, mprosta, piso, o, ap)
            sto_anoigma = _parei(p, d, nd, olo, thea, o, ap)
            amfivolo = (
                _xoros_mprosta(p, d, nd, mprosta, o) is None
                and _eleftheri(p, d, thea(nd), o, ap.thea_ekso_m) < o.min_eleftheri
            )
            elaxisto = ap.paxos_anoigmatos_m if sto_anoigma else ap.paxos_opsis_m
        antifatikoi = () if ektos else _antifatikoi(p, d, nd, mprosta, o)
        return ektos, piso, dipla, elaxisto, amfivolo, antifatikoi

    apotelesma: list[Kommati] = []
    kleisti = (feron | toixos)[tp]
    thesi_gid = {g: i for i, g in enumerate(gids)}
    for fk, einai_toixos in ((feron[tp], False), (toixos[tp], True)):
        for nd in _dieythynseis(nn[fk], emvada[fk], syn):
            pros, apenanti = nn @ nd > syn, nn @ -nd > syn
            fe = _Opseis(tr[fk & pros], tp[fk & pros], nd)
            mo = _Opseis(tr[mk & apenanti], tp[mk & apenanti], nd)
            if not len(mo.d) and r.gymnes is None:
                continue
            alla = _Opseis(tr[~mk & apenanti], tp[~mk & apenanti], nd)
            kl = _Opseis(tr[kleisti & pros], tp[kleisti & pros], nd) if ap else fe
            epipeda: list[float] = []
            for d in np.unique(fe.d.round(3)):
                if not epipeda or d - epipeda[-1] > o.anoxi_m:
                    epipeda.append(float(d))
            for d in epipeda:
                sm = mo.sto(d, o.anoxi_m)
                if sm.start == sm.stop and r.gymnes is None:
                    continue
                sto = [sorted(set(x.poios[x.sto(d, o.anoxi_m)].tolist())) for x in (fe, mo, alla, kl)]
                kleidi = [[(gids[i], geitones.apotypomata[i]) for i in x] for x in sto]
                meta = apothiki.pare(
                    ("epipedo", einai_toixos, d, nd, kanones, kleidi),
                    _epipedo,
                    *(gids, fe, mo, alla, kl, d, o, einai_toixos, ap is not None, r.gymnes is not None),
                )
                for g, wkb, apo, lepti, gymno, olo, kato in meta:
                    i, p = thesi_gid[g], shapely.from_wkb(bytes.fromhex(wkb))
                    if lepti and ap is not None:
                        oliko = ap.paxos_opsis_m - ap.anoxi_paxous_m
                        if leptes(p, d, nd, oliko) * p.area < o.min_emvado_m2:
                            continue
                    x0, z0, x1, z1 = p.bounds
                    gonies = np.array([d * nd + u * np.array([-nd[1], nd[0]]) for u in (x0, x1)])
                    gonies = np.concatenate([gonies, gonies + o.kommati_m * nd])
                    kouti = (*gonies.min(axis=0), z0, *gonies.max(axis=0), z1)
                    armos = [
                        a.onoma
                        for a in r.armoi
                        if all(min(kouti[j + 3], a.kouti[j + 3]) - max(kouti[j], a.kouti[j]) > 0.003 for j in range(3))
                    ]
                    proektos = ""
                    if armos:
                        proektos = f"{EKTOS_ARMOS}: {armos[0]}"
                    elif i in eksostis:
                        proektos = EKTOS_EKSOSTIS
                    elif not apo and i in gymna_ektos:
                        proektos = gymna_ektos[i]
                    ektos, piso, dipla, elaxisto, amfivolo, antifatikoi = apothiki.pare(
                        (
                            *("kommati", wkb, d, nd, kanones, geitones.apotypomata[i]),
                            *(proektos, apo, olo, kato, geitones.se(nd, _zones(p, d, o, ap))),
                        ),
                        krine,
                        *(i, p, d, nd, proektos, apo, olo, kato),
                    )
                    emvado = float(p.area)
                    if lepti and ap is not None and not ektos:
                        emvado *= leptes(p, d, nd, elaxisto - ap.anoxi_paxous_m)
                    if lepti and (ektos or emvado < o.min_emvado_m2):
                        continue
                    k = p.representative_point()
                    thesi = d * nd + k.x * np.array([-nd[1], nd[0]])
                    apotelesma.append(
                        Kommati(
                            gid=g,
                            moires=round(float(np.degrees(np.arctan2(nd[1], nd[0])))) % 360,
                            emvado=emvado,
                            platos=(float(x0), float(x1)),
                            z=(float(z0), float(z1)),
                            kentro=(float(thesi[0]), float(thesi[1]), float(k.y)),
                            apo=apo,
                            ektos=ektos,
                            gymno=gymno,
                            antifatikoi=tuple(antifatikoi),
                            piso=piso,
                            toixos=einai_toixos,
                            dipla=dipla,
                            elaxisto=elaxisto,
                            amfivolo=amfivolo,
                            lepti=lepti,
                        )
                    )
    return apotelesma


def _epipedo(
    gids: Sequence[str],
    fe: _Opseis,
    mo: _Opseis,
    alla: _Opseis,
    kl: _Opseis,
    d: float,
    o: OriaSynexeias,
    einai_toixos: bool,
    me_leptes: bool,
    me_gymnes: bool,
) -> list[tuple[str, str, str, bool, float, float, bool]]:
    """Τα κομμάτια ενός επιπέδου, μόνο από όσα ακουμπούν σε αυτό.

    Για καθένα: στοιχείο, σχήμα (WKB), από πού έρχεται η μόνωση, αν η όψη έχει ήδη μόνωση και κοιτιέται το πάχος της,
    πλάτος της γυμνής όψης, πλάτος ολόκληρης της όψης, αν έχει μόνωση από κάτω."""
    sm, sf, sa = (x.sto(d, o.anoxi_m) for x in (mo, fe, alla))
    mon = mo.enosi(sm) if sm.start < sm.stop else Polygon()
    monomeno = mon.buffer(2e-3)
    pol_alla = alla.pol(sa)
    dentro = shapely.STRtree(pol_alla)
    gymna: list[tuple[int, Any]] = []
    leptes: list[tuple[int, Any]] = []
    for i in np.unique(fe.poios[sf]):
        g = fe.enosi(np.arange(sf.start, sf.stop)[fe.poios[sf] == i])
        if me_leptes:
            leptes += [(int(i), p) for p in _xoris_lorides(g.intersection(mon), o)]
        for p in _xoris_lorides(g.difference(monomeno), o):
            # τι άλλο ακουμπά στην όψη: μόνο γύρω από το κομμάτι, σε ένα επίπεδο πέφτουν χιλιάδες τρίγωνα
            kalymma = alla.enosi(sa.start + dentro.query(p)).buffer(2e-3)
            gymna += [(int(i), q) for q in _xoris_lorides(p.difference(kalymma), o)]
    synexeies, menoun = ([], gymna) if einai_toixos else _leipoun(gymna, mon, o)
    ola = [(i, p, apo, False) for i, p, apo in synexeies]
    ola += [(i, p, "", False) for i, p in menoun if me_gymnes]
    ola += [(i, p, "", True) for i, p in leptes]
    epipedo = kl.enosi(kl.sto(d, o.anoxi_m)) if me_leptes and ola else None
    r = []
    for i, p, apo, lepti in ola:
        x0, z0, x1, _ = p.bounds
        gymno = (float(b.bounds[2] - b.bounds[0]) for j, b in gymna if j == i and b.intersects(p))
        olo = float(x1 - x0) if epipedo is None else _olo_platos(p, epipedo)
        kato = bool(apo) and mon.intersection(box(x0, z0 - 1e4, x1, z0)).area >= o.min_emvado_m2
        r.append((gids[i], p.wkb_hex, apo, lepti, max(gymno, default=float(x1 - x0)), olo, kato))
    return r


def vlepei_mesa(gid: str, st: Mapping[str, _Soma], agnooun: Set[str], xoroi: Sequence[Xoros]) -> tuple[float, float]:
    """(m² που βλέπουν σε εσωτερικό χώρο, m² που βλέπουν έξω) από τις κύριες όψεις ενός κομματιού μόνωσης.

    Κύρια είναι η όψη με τουλάχιστον το μισό εμβαδόν της μεγαλύτερης. Όπου ακουμπά άλλο στοιχείο δεν βλέπει πουθενά."""
    s = st[gid]
    tr = s.v[s.t]
    n = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
    e = np.linalg.norm(n, axis=1) / 2
    tr, n, e = tr[e > 1e-7], n[e > 1e-7], e[e > 1e-7]
    n = n / np.linalg.norm(n, axis=1)[:, None]
    ana: dict[tuple[float, ...], float] = {}
    pou = [tuple(float(x) + 0.0 for x in k) for k in n.round(1)]
    for k, m in zip(pou, e, strict=True):
        ana[k] = ana.get(k, 0.0) + float(m)
    kato, ano = s.v.min(axis=0) - VATHOS_XOROY_M, s.v.max(axis=0) + VATHOS_XOROY_M
    konta = [
        Xoros(False, x.v, x.t)
        for g, x in st.items()
        if g != gid and g not in agnooun and (x.v.min(axis=0) < ano).all() and (x.v.max(axis=0) > kato).all()
    ]
    bary = [(a / 5, b / 5) for a in range(1, 5) for b in range(1, 5 - a)]
    mesa = ekso = 0.0
    for t, d, m, k in zip(tr, n, e, pou, strict=True):
        if ana[k] < 0.5 * max(ana.values()):
            continue
        for a, b in bary:
            q = t[0] * (1 - a - b) + t[1] * a + t[2] * b + VATHOS_XOROY_M * d
            v = {x.ekso for x in xoroi if x.periexei(q)}
            if not v or any(x.periexei(q) for x in konta):
                continue
            if True in v:
                ekso += float(m) / len(bary)
            else:
                mesa += float(m) / len(bary)
    return mesa, ekso
