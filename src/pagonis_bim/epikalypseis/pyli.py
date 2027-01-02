# mypy: disallow-untyped-calls=False
"""Αυστηρή πύλη επικαλύψεων (ADR-0029): κάθε κοινός όγκος δύο στοιχείων είναι «θεμιτός» ή «λάθος».

Μαζί κρίνεται το σώμα κάθε στοιχείου (ανοιχτό ή ανάποδο στερεό, λοξός κατακόρυφος σωλήνας) και η συνέχεια της μόνωσης
στην όψη. Επικάλυψη που δηλώνει το IFC αλλά είναι βαθιά βγαίνει σε δική της λίστα, για να μην κρύβει λάθος η δήλωση.

Θεμιτός μόνο αν το δηλώνει το ίδιο το IFC ή αν ταιριάζει σε κανόνα του αρχείου του έργου, με λόγο και πηγή. Ό,τι δεν
δηλώθηκε ή δεν μπόρεσε να μετρηθεί είναι λάθος. Δύο βαθμίδες:

- **επίσημη**: όλα τα ζεύγη, σταματά με ένα λάθος.
- **πρόχειρη** (με μοντέλο βάσης): μόνο όσα άλλαξαν με τους γείτονές τους, σταματά μόνο σε λάθος που δεν υπήρχε ή
  μεγάλωσε. Δεν είναι έγκριση.
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import json
import re
import uuid
from collections import Counter, deque
from collections.abc import Iterable, Iterator
from concurrent.futures import Executor, Future, ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun
import numpy as np
from shapely.errors import ShapelyError

from .. import plegma, plegma_apothiki
from ..apotelesmata import Apotelesmata, apotypoma, ekdosi_kodika
from ..entoles_koina import bcf
from ..meleti.elegxoi import grapse_bcf
from ..plegma import etoima_trigona, plegmata
from ..plegma_apothiki import kleidia, perivallon, plegmata_me_apothiki
from . import metrisi
from .anoixta import Epafi, metrise_anoixta
from .elegxos import (
    SXESI_CLASH,
    Fl,
    Parametroi,
    Stoixeio,
    _ogkos_epifaneia,
    _orofos,
    _sha256,
    dilomenes_sxeseis,
    ypopsifia,
)
from .epilogi import Epilogi, diavase_epilogi, ylika
from .metrisi import Koino, metrise
from .somata import Plegma, anoixta_kelyfi, anoixto_mikos, idio_plegma, loxos, prosimos_ogkos
from .synexeia import (
    ALLOI_OROFOI,
    EKTOS_KATO,
    ELEGXOS,
    PISO_AGNOSTO,
    PISO_THERMAINOMENOS,
    Apaitisi,
    Gymnes,
    Kommati,
    OriaSynexeias,
    Rythmisi,
    Somata,
    Toixoi,
    Xoros,
    diavase_rythmisi,
    ekdosi,
    ekso_xoros,
    vlepei_mesa,
    vres,
)

ARXEIO_PYLIS = "pyli_epikalypseon.json"
ARXEIO_PYLIS_MD = "PYLI_EPIKALYPSEON.md"
ARXEIO_PYLIS_BCF = "pyli_epikalypseon.bcf"
EKDOSI_PYLIS = 2
SOLINES = ("IfcPipeSegment", "IfcDuctSegment", "IfcCableCarrierSegment")
VATHMIDES = ("episimi", "procheiri")
SYNTHESI = ("IfcRelAggregates", "IfcRelNests")
EIDI_THESIS = ("ektos_ktiriou", "pio_megalo_apo_ktirio")  # δεν τα δέχεται κανόνας
EIDI_LATHOUS = {
    "ektos_ktiriou": "στοιχείο ή άνοιγμα έξω από το κτίριο",
    "pio_megalo_apo_ktirio": "στοιχείο ή άνοιγμα μεγαλύτερο από το κτίριο",
    "opi_dyo_fores": "ο όγκος βγαίνει λάθος μετά το κόψιμο των ανοιγμάτων, συνήθως από οπή που κόβεται δύο φορές",
    "diplo": "το ίδιο στοιχείο δύο φορές",
    "epikalypsi": "επικάλυψη χωρίς δήλωση και χωρίς κανόνα",
    "vathytera": "επικάλυψη βαθύτερη από όσο επιτρέπει ο κανόνας",
    "anelegkto": "δεν κρίθηκε, το σώμα δεν κλείνει",
    "xoris_plegma": "στοιχείο χωρίς σώμα που να διαβάζεται",
    "anoixto": "ανοιχτό στερεό",
    "anapodo": "στερεό με τα τρίγωνα προς τα μέσα",
    "loxos": "κατακόρυφος σωλήνας που γέρνει ή αλλάζει διατομή",
    "asynexeia": "η μόνωση σταματά ενώ η όψη του φέροντος συνεχίζει",
    "gymni_opsi": "εξωτερική όψη χωρίς μόνωση, με θερμαινόμενο χώρο πίσω ή δίπλα της",
    "lepti_monosi": "μόνωση λεπτότερη από όσο ζητά η όψη",
    "gymni_agnosti": "εξωτερική όψη χωρίς αρκετή μόνωση, δεν ελέγχθηκε τι χώρος είναι πίσω ή μπροστά της",
    "xoris_logo": "μόνωση που δεν γράφει τον λόγο της",
    "monosi_mesa": "μόνωση για συνέχεια όψης που βλέπει σε εσωτερικό χώρο",
}
# όσα ευρήματα ενός στοιχείου δέχονται κανόνα, και το μέγιστό του· το ανάποδο διορθώνεται, δεν εξαιρείται
EIDI_OPSIS = ("asynexeia", "gymni_opsi", "lepti_monosi", "gymni_agnosti")  # μετριούνται σε m²
EIDI_SOMATOS = {"anoixto": "megisto_m", "loxos": "megisto_m"} | dict.fromkeys(EIDI_OPSIS, "megisto_m2")


@dataclass(frozen=True)
class Kommatiasma:
    """Πώς μοιράζεται η μέτρηση (ADR-0040). Χωρίς πηγή: αφορά τον υπολογιστή και δεν αλλάζει αποτέλεσμα."""

    kommati_m: float = 3.0  # πλευρά του κύβου που χωρίζει το κτίριο σε κομμάτια, περίπου ένας όροφος
    zevgi: int = 64  # ζεύγη ανά παρτίδα
    trigona: int = 500_000  # και τρίγωνα ανά παρτίδα, περίπου 36 MB· ένα μόνο ζεύγος μπορεί να τα ξεπερνά
    anoixtes: int = 2  # παρτίδες στη μνήμη για κάθε διεργασία

    def __post_init__(self) -> None:
        if not (0 < self.kommati_m < float("inf") and min(self.zevgi, self.trigona, self.anoixtes) >= 1):
            raise ValueError("το μέγεθος κομματιού και τα όρια των παρτίδων πρέπει να είναι θετικά")


@dataclass(frozen=True)
class Oria:
    """Τα όρια της πύλης. Χαλάρωση γίνεται μόνο στο αρχείο κανόνων του έργου και φαίνεται σαν νέα εξαίρεση."""

    vathos_m: float = field(default=0.001, metadata={"pigi": "κανόνας §63 του εγχειριδίου: βάθος πάνω από 0,1 εκ."})
    ogkos_m3: float = field(default=1e-6, metadata={"pigi": "κανόνας §63 του εγχειριδίου: όγκος πάνω από 1 κ.εκ."})
    dilomeni_vathos_m: float = field(
        default=0.05, metadata={"pigi": "χωρίς πηγή: βαθύτερη από τόσο, η δηλωμένη στο IFC βγαίνει σε δική της λίστα"}
    )
    strogg_m: float = field(default=5e-5, metadata={"pigi": "χωρίς πηγή: στρογγύλεμα συντεταγμένων του IFC"})
    diplo: float = field(default=0.95, metadata={"pigi": "χωρίς πηγή: μέρος του όγκου και των δύο που είναι κοινό"})
    akyro: float = field(default=0.001, metadata={"pigi": "χωρίς πηγή: μέρος του κοινού κουτιού που δεν μετρήθηκε"})
    ektos: float = field(
        default=0.1, metadata={"pigi": "χωρίς πηγή: αριθμός περιέλιξης ως τόσο, το σημείο είναι έξω από ανοιχτό σώμα"}
    )
    mesa: float = field(
        default=0.9, metadata={"pigi": "χωρίς πηγή: αριθμός περιέλιξης από τόσο, το σημείο είναι μέσα σε ανοιχτό σώμα"}
    )
    vima_m: float = field(default=0.05, metadata={"pigi": "χωρίς πηγή: βήμα κανάβου ανάμεσα στις κορυφές"})
    korifi_m: float = field(default=1e-4, metadata={"pigi": "χωρίς πηγή: κορυφές πιο κοντά από τόσο είναι η ίδια"})
    anoixto_m: float = field(default=0.001, metadata={"pigi": "χωρίς πηγή: μήκος ανοιχτών ακμών που μετρά"})
    solinas_ypsos_m: float = field(default=0.5, metadata={"pigi": "χωρίς πηγή: κατακόρυφος από τόσο ύψος"})
    solinas_logos: float = field(default=2.0, metadata={"pigi": "χωρίς πηγή: και ύψος προς οριζόντιο άνοιγμα"})
    solinas_metatopisi_m: float = field(default=0.002, metadata={"pigi": "χωρίς πηγή: μετατόπιση καθ' ύψος"})
    solinas_diatomi: float = field(default=0.02, metadata={"pigi": "χωρίς πηγή: σχετική διαφορά διατομής"})
    ktirio_perithorio_m: float = field(
        default=60.0, metadata={"pigi": "χωρίς πηγή: πιο μακριά από τόσο από τη διάμεσο των κέντρων είναι έξω"}
    )
    ktirio_logos: float = field(
        default=1.5, metadata={"pigi": "χωρίς πηγή: διάσταση στοιχείου προς τη μεγαλύτερη διάσταση του κτιρίου"}
    )
    mikro_m: float = field(
        default=0.001, metadata={"pigi": "χωρίς πηγή: στοιχείο με μέγιστη διάσταση κάτω από τόσο είναι ύποπτο"}
    )
    opi_ogkos: float = field(
        default=0.001, metadata={"pigi": "χωρίς πηγή: μέρος του όγκου που επιτρέπεται να προσθέσει το κόψιμο"}
    )
    max_kelia: int = field(default=200, metadata={"pigi": "χωρίς πηγή: κελιά κανάβου ανά άξονα"})


@dataclass(frozen=True)
class Kanonas:
    kodikos: str
    a: Epilogi
    b: Epilogi | None  # None σε κανόνα για το σώμα ενός στοιχείου
    eidos: str  # "epikalypsi" ή ένα από τα EIDI_SOMATOS
    megisto_m: float  # βάθος επικάλυψης, μήκος ανοιχτών ακμών, μετατόπιση σωλήνα ή m² μόνωσης που λείπει
    logos: str
    pigi: str


@dataclass(frozen=True)
class Kanones:
    """Το αρχείο του έργου: ``{"oria": {...}, "eksaireseis": [{kodikos, a, b, megisto_vathos_m, logos, pigi}],
    "synexeia_opsis": {...}}``."""

    oria: Oria = field(default_factory=Oria)
    lista: tuple[Kanonas, ...] = ()
    keimena: dict[str, str] = field(default_factory=dict)  # κωδικός → ο κανόνας όπως γράφτηκε, για σύγκριση
    synexeia: Rythmisi | None = None
    synexeia_keimeno: str = ""
    arxeio: str | None = None
    sha256: str | None = None

    def nees(self, prin: Kanones) -> list[str]:
        """Κανόνες και όρια που δεν υπήρχαν έτσι στο προηγούμενο αρχείο."""
        o = [k for k, x in self.keimena.items() if prin.keimena.get(k) != x]
        for f in dataclasses.fields(Oria):
            if getattr(self.oria, f.name) != getattr(prin.oria, f.name):
                o.append(f"oria.{f.name}")
        if self.synexeia_keimeno != prin.synexeia_keimeno:  # και όταν σβήστηκε: ο έλεγχος δεν χάνεται σιωπηλά
            o.append("synexeia_opsis")
        return sorted(o)


def diavase_kanones(p: Path | None) -> Kanones:
    """Το αρχείο κανόνων. Κανόνας χωρίς λόγο, πηγή ή μέγιστο βάθος είναι σφάλμα, όχι σιωπηλή άδεια."""
    if p is None:
        return Kanones()
    raw = p.read_bytes()
    try:
        d = json.loads(raw.decode("utf-8"))
        agnosta = set(d) - {"oria", "eksaireseis", "simeiosi", "synexeia_opsis"}
        if agnosta:
            raise ValueError(f"άγνωστο κλειδί {sorted(agnosta)}")
        oria = Oria(**d.get("oria", {}))
        if any(not isinstance(x, (int, float)) or isinstance(x, bool) or x <= 0 for x in dataclasses.astuple(oria)):
            raise ValueError("κάθε όριο είναι θετικός αριθμός")
        synexeia = diavase_rythmisi(d["synexeia_opsis"]) if "synexeia_opsis" in d else None
    except (TypeError, ValueError, AttributeError) as e:
        raise ValueError(f"{p.name}: {e}") from e
    lista: list[Kanonas] = []
    keimena: dict[str, str] = {}
    for n, g in enumerate(d.get("eksaireseis", []), 1):
        onoma = g.get("kodikos", f"αριθ. {n}") if isinstance(g, dict) else f"αριθ. {n}"
        try:
            if not isinstance(g, dict):
                raise ValueError("δεν είναι αντικείμενο")
            eidos = str(g.get("eidos", "epikalypsi"))
            if "eidos" in g and eidos not in EIDI_SOMATOS:
                raise ValueError(f"το eidos είναι ένα από {', '.join(EIDI_SOMATOS)}")
            megisto = EIDI_SOMATOS[eidos] if "eidos" in g else "megisto_vathos_m"
            xoria = {"kodikos", "a", "logos", "pigi", megisto} | ({"eidos"} if "eidos" in g else {"b"})
            if set(g) != xoria:
                raise ValueError(f"λείπουν {sorted(xoria - set(g))}, περισσεύουν {sorted(set(g) - xoria)}")
            kodikos, logos, pigi = (str(g[k]).strip() for k in ("kodikos", "logos", "pigi"))
            vathos = float(g[megisto])
            if not (kodikos and logos and pigi) or not 0 < vathos < float("inf"):
                raise ValueError("κωδικός, λόγος και πηγή δεν μένουν κενά, το μέγιστο είναι θετικό")
            if kodikos in keimena:
                raise ValueError("ο κωδικός γράφεται δύο φορές")
            a, b = diavase_epilogi(g["a"]), None if "eidos" in g else diavase_epilogi(g["b"])
            if a.ola and (b is None or b.ola):
                raise ValueError("«ola» παντού ακυρώνει την πύλη")
        except (TypeError, ValueError, re.error) as e:
            raise ValueError(f"{p.name}: εξαίρεση {onoma}: {e}") from e
        lista.append(Kanonas(kodikos, a, b, eidos, vathos, logos, pigi))
        keimena[kodikos] = json.dumps(g, ensure_ascii=False, sort_keys=True)
    return Kanones(
        oria,
        tuple(lista),
        keimena,
        synexeia,
        json.dumps(d["synexeia_opsis"], ensure_ascii=False, sort_keys=True) if synexeia else "",
        p.name,
        hashlib.sha256(raw).hexdigest(),
    )


# ---------------------------------------------------------------- μοντέλο


class Montelo:
    """Ένα IFC ανοιχτό, με τα στοιχεία, τις δηλωμένες σχέσεις και όσα πλέγματα ζητήθηκαν."""

    def __init__(self, ifc: Path, apothiki: Path | None, nimata: int | None, apotelesmata: Path | None = None) -> None:
        sha = _sha256(ifc) if apotelesmata is not None else None
        self.f = ifcopenshell.open(str(ifc))
        self.apothiki, self.nimata, self.apotelesmata = apothiki, nimata, apotelesmata
        # αρχείο που γράφτηκε ξανά την ώρα που άνοιγε δεν έχει βέβαιο αποτύπωμα
        self.sha = sha if sha is not None and sha == _sha256(ifc) else None
        self.kl = float(uun.calculate_unit_scale(self.f))
        self.stoixeia: dict[str, Any] = {}
        self.anoigmata = {str(e.GlobalId): e for e in self.f.by_type("IfcOpeningElement") if e.Representation}
        # ούτε σώμα ούτε μέρη που να έχουν: ο έλεγχος δεν τα βλέπει, και το λέει
        self.xoris_soma = sorted(
            str(e.GlobalId) for e in self.f.by_type("IfcElement") if e.Representation is None and not e.IsDecomposedBy
        )
        self.mi_peperasmena: set[str] = set()
        for e in self.f.by_type("IfcElement"):
            if e.Representation is None or any(e.is_a(k) for k in Parametroi().exairoumenes_klaseis):
                continue
            gid = str(e.GlobalId)
            if gid in self.stoixeia:
                raise ValueError(f"διπλός GlobalId στο {ifc.name}: {gid}")
            self.stoixeia[gid] = e
        gid_ana_id = {e.id(): g for g, e in self.stoixeia.items()}
        self.sxeseis = {
            frozenset(gid_ana_id[i] for i in z): s
            for z, s in dilomenes_sxeseis(self.f).items()
            if all(i in gid_ana_id for i in z)
        }
        self.st: dict[str, Stoixeio] = {}
        self._layers: dict[str, list[str]] = {}
        self._kelyfi: dict[str, list[Fl]] = {}
        self._kleidia: dict[int, str | None] | None = None
        self._xoroi: tuple[Rythmisi, list[Xoros]] | None = None
        self._mikos: dict[str, float] = {}
        self._akopa: dict[str, Plegma | None] = {}

    def kleidia(self) -> dict[int, str | None]:
        """Το κλειδί περιεχομένου κάθε στοιχείου ανά step id, μία φορά: το αρχείο δεν αλλάζει όσο είναι ανοιχτό.

        Με αποθήκη αποτελεσμάτων, αρχείο με ίδιο sha256 τα παίρνει έτοιμα."""
        if self._kleidia is None:
            lista = list(self.stoixeia.values())
            if self.sha is None:
                self._kleidia = kleidia(self.f, lista)
            else:
                ids = [int(e.id()) for e in lista]
                with Apotelesmata(self.apotelesmata, KLEIDIA_ARXEIOU, ekdosi_kodika(plegma, plegma_apothiki)) as a:
                    r = a.pare((self.sha, perivallon(), np.array(ids)), lambda: list(kleidia(self.f, lista).values()))
                self._kleidia = dict(zip(ids, r, strict=True))
        return self._kleidia

    def fortose(self, gids: Iterable[str]) -> None:
        """Πλέγματα για τα στοιχεία που δεν έχουν ακόμη. Χωρίς πλέγμα δεν μπαίνουν στο `st`."""
        lista = [self.stoixeia[g] for g in sorted(set(gids) - set(self.st)) if g in self.stoixeia]
        if self.apothiki is not None:
            # για λίγα στοιχεία βγαίνουν μόνο τα δικά τους κλειδιά, εκτός αν υπάρχουν ήδη όλα
            kl = self.kleidia() if self._kleidia is not None or 2 * len(lista) > len(self.stoixeia) else None
            pl = plegmata_me_apothiki(self.f, lista, self.apothiki, nimata=self.nimata, etoima=kl)[0]
        else:
            pl = plegmata(self.f, lista, nimata=self.nimata)
        for e in lista:
            if e.id() in pl:
                v, t = pl[e.id()]
                if not np.isfinite(v).all():
                    self.mi_peperasmena.add(str(e.GlobalId))
                    continue
                kouti = np.concatenate([v.min(axis=0), v.max(axis=0)])
                self.st[str(e.GlobalId)] = Stoixeio(e, v, t, kouti, *_ogkos_epifaneia(v, t), _orofos(e))

    def koutia_anoigmaton(self) -> dict[str, Fl | None]:
        """Το κουτί κάθε ανοίγματος, `None` αν δεν διαβάζεται. Σε λάθος θέση δεν κόβει τίποτα και δεν φαίνεται."""
        pl = plegmata(self.f, list(self.anoigmata.values()), nimata=self.nimata)
        r: dict[str, Fl | None] = {}
        for g, e in self.anoigmata.items():
            v = pl[e.id()][0] if e.id() in pl else None
            ok = v is not None and np.isfinite(v).all()
            r[g] = np.concatenate([v.min(axis=0), v.max(axis=0)]) if v is not None and ok else None
        return r

    def akopa(self, gids: Iterable[str]) -> dict[str, Plegma]:
        """Το σώμα όπως το γράφει το IFC: το κόψιμο των ανοιγμάτων αφήνει δικές του περιττές όψεις."""
        r = {g: (self.st[g].v, self.st[g].t) for g in gids}
        me = {g for g in r if getattr(self.stoixeia[g], "HasOpenings", None)}
        nea = [self.stoixeia[g] for g in sorted(me - self._akopa.keys())]
        pl = {i: p for i, p in etoima_trigona(self.f, nea, xoris_anoigmata=True).items() if len(p[1])}
        pl |= plegmata(self.f, [e for e in nea if e.id() not in pl], nimata=self.nimata, xoris_anoigmata=True)
        self._akopa |= {str(e.GlobalId): pl.get(e.id()) for e in nea}
        return r | {g: x for g in me if (x := self._akopa[g]) is not None}

    def anoixta(self, gids: Iterable[str], o: Oria) -> dict[str, list[Fl]]:
        """Τα κουτιά των κελυφών που δεν κλείνουν, για όσα στοιχεία λογαριάζονται ανοιχτά στερεά."""
        gids = sorted(set(gids))
        for g, soma in self.akopa(x for x in gids if x not in self._kelyfi).items():
            anoixto = self.anoixto_mikos(g, soma, o) > o.anoixto_m
            self._kelyfi[g] = (anoixta_kelyfi(soma, o.korifi_m) or [self.st[g].kouti]) if anoixto else []
        return {g: self._kelyfi[g] for g in gids}

    def anoixto_mikos(self, gid: str, soma: Plegma, o: Oria) -> float:
        if gid not in self._mikos:
            self._mikos[gid] = anoixto_mikos(soma, o.korifi_m)[0]
        return self._mikos[gid]

    def xoroi(self, r: Rythmisi) -> list[Xoros]:
        """Οι IfcSpace που λένε αν είναι μέσα ή έξω, με το σώμα τους. Μία φορά για την ίδια ρύθμιση."""
        if self._xoroi is None or self._xoroi[0] is not r:
            self._xoroi = r, self._diavase_xorous(r)
        return list(self._xoroi[1])

    def _diavase_xorous(self, r: Rythmisi) -> list[Xoros]:
        eidos = {e.id(): x for e in self.f.by_type("IfcSpace") if (x := ekso_xoros(e, r)) is not None}
        pl = plegmata(self.f, [self.f.by_id(i) for i in eidos], nimata=self.nimata) if eidos else {}
        onoma = {e.id(): str(e.Name or "") for e in self.f.by_type("IfcSpace")}
        toixoi = r.gymnes.toixoi if r.gymnes else None
        thermansi = {i: toixoi.xoros(self.f.by_id(i)) if toixoi else PISO_AGNOSTO for i in pl}
        return [Xoros(eidos[i], *pl[i], onoma[i], thermansi[i]) for i in sorted(pl) if len(pl[i][1])]

    def layers(self, gid: str) -> list[str]:
        if gid not in self._layers:
            e = self.stoixeia[gid]
            self._layers[gid] = sorted(str(x.Name or "") for x in uel.get_layers(self.f, e))
        return self._layers[gid]


# ---------------------------------------------------------------- μέτρηση


def _koino_kouti(a: Stoixeio, b: Stoixeio) -> Fl:
    r: Fl = np.concatenate([np.maximum(a.kouti[:3], b.kouti[:3]), np.minimum(a.kouti[3:], b.kouti[3:])])
    return r


Partida = tuple[dict[str, Fl], list[tuple[str, str, Fl]], float, int]


def _partida(x: Partida) -> list[Koino]:
    tr, zevgi, vima, kelia = x
    return [metrise(tr[a], tr[b], k, vima, kelia) for a, b, k in zevgi]


def _kommatia(st: dict[str, Stoixeio], lista: list[tuple[str, str, Fl]], km: Kommatiasma) -> Iterator[list[int]]:
    """Οι θέσεις της λίστας σε παρτίδες, κομμάτι-κομμάτι του κτιρίου: κύβοι πλευράς `kommati_m`, από κάτω προς τα πάνω.

    Τα ζεύγη μιας παρτίδας είναι γειτονικά, άρα μοιράζονται τα ίδια στοιχεία και τα τρίγωνά τους μπαίνουν μία φορά."""
    kentra = [(k[:3] + k[3:]) / 2 for _, _, k in lista]
    kyvos = [tuple(int(np.floor(c[i] / km.kommati_m)) for i in (2, 1, 0)) for c in kentra]
    partida: list[int] = []
    mesa: set[str] = set()
    trigona = 0
    for i in sorted(range(len(lista)), key=lambda i: (kyvos[i], i)):
        nea = {g for g in lista[i][:2] if g not in mesa}
        n = sum(len(st[g].t) for g in nea)
        if partida and (len(partida) >= km.zevgi or trigona + n > km.trigona):
            yield partida
            partida, mesa, trigona = [], set(), 0
            nea = set(lista[i][:2])
            n = sum(len(st[g].t) for g in nea)
        partida.append(i)
        mesa |= nea
        trigona += n
    if partida:
        yield partida


def _me_seira(ex: Executor, partides: Iterable[Partida], anoixtes: int) -> Iterator[list[Koino]]:
    """Όπως το `ex.map`, αλλά με το πολύ `anoixtes` παρτίδες στη μνήμη: η επόμενη ετοιμάζεται όταν τελειώσει μία."""
    oura: deque[Future[list[Koino]]] = deque()
    for p in partides:
        oura.append(ex.submit(_partida, p))
        if len(oura) >= anoixtes:
            yield oura.popleft().result()
    while oura:
        yield oura.popleft().result()


ELEGXOS_ZEVGON = "koinos-ogkos-zevgon"  # στην κοινή αποθήκη αποτελεσμάτων
KLEIDIA_ARXEIOU = "kleidia-arxeiou"  # στην ίδια αποθήκη: τα κλειδιά περιεχομένου όλων των στοιχείων ενός IFC


def apotelesmata_zevgon(arxeio: Path | None) -> Apotelesmata:
    return Apotelesmata(arxeio, ELEGXOS_ZEVGON, ekdosi_kodika(metrisi))


def _megala(st: dict[str, Stoixeio], zevgi: list[tuple[str, str]], o: Oria) -> list[tuple[str, str, Fl]]:
    """Τα ζεύγη που το κοινό τους κουτί ξεπερνά τα όρια, μαζί με αυτό. Τα υπόλοιπα δεν μπορούν να τα ξεπεράσουν."""
    lista: list[tuple[str, str, Fl]] = []
    for ga, gb in zevgi:
        k = _koino_kouti(st[ga], st[gb])
        d = k[3:] - k[:3]
        if float(d.min()) > o.vathos_m and float(np.prod(d)) > o.ogkos_m3:
            lista.append((ga, gb, k))
    return lista


def _metra(
    st: dict[str, Stoixeio],
    lista: list[tuple[str, str, Fl]],
    o: Oria,
    diergasies: int,
    apo: Apotelesmata | None,
    km: Kommatiasma,
) -> Iterator[tuple[int, Koino]]:
    """(θέση στη λίστα, κοινός όγκος) κάθε ζεύγους, μόλις μετρηθεί: πρώτα τα έτοιμα, μετά ανά κομμάτι του κτιρίου.

    Τα τρίγωνα ετοιμάζονται λίγα λίγα (ADR-0040): η μνήμη δεν μεγαλώνει με το πλήθος των ζευγών."""
    menoun = list(range(len(lista)))
    trigona = {g: apotypoma(st[g].v[st[g].t]) for g in {g for z in lista for g in z[:2]}} if apo is not None else {}

    def kleidi(i: int) -> tuple[Any, ...]:
        # ό,τι διαβάζει η `metrise`: τρίγωνα των δύο, κοινό κουτί, βήμα και όριο κελιών (ADR-0036)
        a, b, k = lista[i]
        return trigona[a], trigona[b], k, float(o.vima_m), int(o.max_kelia)

    if apo is not None:
        menoun = []
        for i in range(len(lista)):
            if (x := apo.etoimo(kleidi(i))) is None:
                menoun.append(i)
            else:
                yield i, Koino(x[0], x[1], tuple(x[2]), x[3])
    kommatia = [[menoun[j] for j in x] for x in _kommatia(st, [lista[i] for i in menoun], km)]

    def partides() -> Iterator[Partida]:
        for x in kommatia:
            p = [lista[i] for i in x]
            yield {g: st[g].v[st[g].t] for g in {g for z in p for g in z[:2]}}, p, o.vima_m, o.max_kelia

    def krata(x: list[int], koina: list[Koino]) -> Iterator[tuple[int, Koino]]:
        if apo is not None:  # μόλις τελειώσει η παρτίδα: ό,τι γράφτηκε μένει σε διακοπή
            for i, koino in zip(x, koina, strict=True):
                apo.grapse(kleidi(i), [koino.ogkos, koino.vathos, koino.kentro, koino.akyro])
        yield from zip(x, koina, strict=True)

    if diergasies > 1 and len(kommatia) > 1:
        with ProcessPoolExecutor(diergasies) as ex:
            for x, koina in zip(kommatia, _me_seira(ex, partides(), km.anoixtes * diergasies), strict=True):
                yield from krata(x, koina)
    else:
        for x, p in zip(kommatia, partides(), strict=True):
            yield from krata(x, _partida(p))


def metrise_zevgi(
    st: dict[str, Stoixeio],
    zevgi: list[tuple[str, str]],
    o: Oria,
    diergasies: int = 1,
    apo: Apotelesmata | None = None,
    km: Kommatiasma | None = None,
) -> dict[tuple[str, str], Koino]:
    """Κοινός όγκος κάθε ζεύγους που το κοινό του κουτί ξεπερνά τα όρια, με τη σειρά που δόθηκαν."""
    lista = _megala(st, zevgi, o)
    r = dict(_metra(st, lista, o, diergasies, apo, km or Kommatiasma()))
    return {(a, b): r[i] for i, (a, b, _) in enumerate(lista)}


# ---------------------------------------------------------------- κρίση


def _perigrafi(m: Montelo, gid: str) -> dict[str, Any]:
    e = m.stoixeia[gid] if gid in m.stoixeia else m.anoigmata[gid]
    return {"global_id": gid, "klasi": e.is_a(), "onoma": e.Name or "", "orofos": _orofos(e)}


def _guid(*meri: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "/".join(("pagonis-bim/pyli-epikalypseon", *meri))))


def _synolo(e: Any) -> str:
    while (g := uel.get_aggregate(e)) is not None and g.is_a("IfcElement"):
        e = g
    return str(e.GlobalId)


def _einai_epikalypsi(k: Koino, o: Oria) -> bool:
    return k.vathos > o.vathos_m + o.strogg_m and k.ogkos > o.ogkos_m3


def krine(m: Montelo, ga: str, gb: str, k: Koino, kan: Kanones) -> dict[str, Any] | None:
    """Η εγγραφή ενός ζεύγους, ή `None` αν δεν υπάρχει επικάλυψη πάνω από τα όρια."""
    o = kan.oria
    epikalypsi = _einai_epikalypsi(k, o)
    # Σε ανοιχτό πλέγμα δύο κενά στην ίδια ακτίνα ισοσταθμίζονται και μοιάζουν με γεμάτο σώμα, ή κρύβουν ένα γεμάτο:
    # ό,τι κι αν έβγαλαν οι ακτίνες δεν ισχύει. Μετρά σε όλο το ύψος, γιατί οι ακτίνες είναι κατακόρυφες.
    kouti = _koino_kouti(m.st[ga], m.st[gb])
    anoixta = [
        str(m.stoixeia[g].Name or g)
        for g, kelyfi in m.anoixta((ga, gb), o).items()
        if any((np.minimum(x[3:5], kouti[3:5]) - np.maximum(x[:2], kouti[:2]) > -o.strogg_m).all() for x in kelyfi)
    ]
    if not anoixta and k.akyro > o.akyro:
        # Το σώμα κλείνει στο IFC και χάλασε στο κόψιμο των ανοιγμάτων. Χωρίς τα ανοίγματα είναι μεγαλύτερο: αν ούτε
        # έτσι υπάρχει επικάλυψη, δεν υπάρχει καθόλου.
        pa, pb = m.akopa((ga, gb)).values()
        olo = metrise(pa[0][pa[1]], pb[0][pb[1]], kouti, o.vima_m, o.max_kelia)
        if olo.akyro <= o.akyro and not _einai_epikalypsi(olo, o):
            return None
    diplo, epafi = False, Epafi()
    if anoixta or k.akyro > o.akyro:
        sa, sb = m.st[ga], m.st[gb]
        diplo = idio_plegma((sa.v, sa.t), (sb.v, sb.t), o.korifi_m)
        epafi = metrise_anoixta(sa.v[sa.t], sb.v[sb.t], kouti, o.vathos_m + o.strogg_m, o.ektos, o.mesa)
        if epafi.vathos:
            k, epikalypsi = Koino(vathos=epafi.vathos, kentro=epafi.simeio, akyro=1.0), False
        elif epafi.avevaio or diplo:
            k, epikalypsi = Koino(kentro=epafi.avevaio, akyro=1.0), False
        elif anoixta:
            return None
        else:  # οι ακτίνες που χάλασαν δεν κρύβουν τίποτα, οι υπόλοιπες ισχύουν
            k = replace(k, akyro=0.0)
    if ga > gb:
        ga, gb = gb, ga
    if not epikalypsi and k.akyro <= o.akyro:
        return None
    a, b = m.st[ga], m.st[gb]
    sxesi = m.sxeseis.get(frozenset((ga, gb)))
    e: dict[str, Any] = {
        "kathestos": "lathos",
        "eidos": "epikalypsi",
        "logos": "",
        "a": _perigrafi(m, ga),
        "b": _perigrafi(m, gb),
        "zevgos": " – ".join(sorted((a.e.is_a(), b.e.is_a()))),
        "idio_synolo": _synolo(a.e) == _synolo(b.e),
        "thesi": [round(x, 3) for x in (k.kentro or ((_koino_kouti(a, b)[:3] + _koino_kouti(a, b)[3:]) / 2).tolist())],
        "ogkos_m3": round(k.ogkos, 7),
        "vathos_m": round(k.vathos, 4),
        "bcf_guid": _guid(ga, gb),
    }
    if sxesi in SYNTHESI:
        return e | {"kathestos": "themiti", "eidos": "ifc", "logos": sxesi}
    if epikalypsi and k.ogkos >= o.diplo * max(a.ogkos, b.ogkos):
        return e | {"eidos": "diplo", "logos": f"κοινός όγκος {k.ogkos / max(a.ogkos, b.ogkos, 1e-12):.0%}"}
    if diplo:
        return e | {"eidos": "diplo", "logos": "ίδιο πλέγμα"}
    dilomeni = sxesi is not None and sxesi != SXESI_CLASH
    vathia = k.vathos > o.dilomeni_vathos_m + o.strogg_m
    if dilomeni and not vathia and k.akyro <= o.akyro:
        return e | {"kathestos": "themiti", "eidos": "ifc", "logos": sxesi}
    if dilomeni and k.akyro > o.akyro:  # το βάθος που μετρήθηκε δεν είναι όλο
        return e | {"kathestos": "dilomeni_vathia", "eidos": "ifc", "logos": f"{sxesi}, το βάθος δεν μετρήθηκε όλο"}
    if k.akyro > o.akyro:
        # κανόνας του έργου δεν το δέχεται: το βάθος είναι «τόσο τουλάχιστον», όχι «τόσο»
        poia = f"ανοιχτό πλέγμα: {', '.join(anoixta)}" if anoixta else "πλέγμα που δεν κλείνει παντού"
        if epafi.vathos:
            return e | {"logos": f"βάθος τουλάχιστον, ο όγκος δεν μετριέται, {poia}"}
        return e | {"eidos": "anelegkto", "logos": f"δεν μετρήθηκε, {poia}"}
    vathyteroi = []
    for kn in kan.lista:
        if kn.b is None:
            continue
        la = m.layers(ga) if kn.a.layer or kn.b.layer else []
        lb = m.layers(gb) if kn.a.layer or kn.b.layer else []
        if (kn.a.pianei(a.e, la) and kn.b.pianei(b.e, lb)) or (kn.a.pianei(b.e, lb) and kn.b.pianei(a.e, la)):
            if k.vathos <= kn.megisto_m + o.strogg_m:
                return e | {"kathestos": "themiti", "eidos": "kanonas", "logos": kn.kodikos}
            vathyteroi.append(f"{kn.kodikos} ως {kn.megisto_m:g} m")
    if dilomeni:
        return e | {"kathestos": "dilomeni_vathia", "eidos": "ifc", "logos": sxesi}
    if vathyteroi:
        return e | {"eidos": "vathytera", "logos": ", ".join(vathyteroi)}
    return e | {"logos": "το IFC το γράφει ως εύρημα (Clash)" if sxesi == SXESI_CLASH else ""}


def _somatos(m: Montelo, gid: str, eidos: str, megethos: float = 0.0, logos: str = "") -> dict[str, Any]:
    """Εύρημα για το σώμα ενός μόνο στοιχείου. `megethos`: μ. ανοιχτών ακμών ή μετατόπισης."""
    p = _perigrafi(m, gid)
    return {
        "kathestos": "lathos",
        "eidos": eidos,
        "logos": logos,
        "a": p,
        "b": None,
        "zevgos": p["klasi"],
        "idio_synolo": False,
        "thesi": [round(float(x), 3) for x in (s.kouti[:3] + s.kouti[3:]) / 2] if (s := m.st.get(gid)) else None,
        "ogkos_m3": 0.0,
        "vathos_m": 0.0,
        "megethos_m": round(megethos, 4),
        "bcf_guid": _guid(eidos, gid),
    }


def krine_theseis(m: Montelo, kan: Kanones) -> list[dict[str, Any]]:
    """Στοιχεία και ανοίγματα έξω από το κτίριο ή μεγαλύτερα από αυτό, όπως όταν γράφτηκε λάθος μονάδα μήκους.

    Εκεί δεν ακουμπούν τίποτα, άρα οι επικαλύψεις δεν τα βλέπουν. Κοιτά όλο το μοντέλο και στο πρόχειρο: άνοιγμα που
    έφυγε μακριά δεν αλλάζει το σώμα κανενός στοιχείου. Θέλει όλα τα πλέγματα."""
    if not m.st:
        return []
    o = kan.oria
    k = np.array([x.kouti for x in m.st.values()])
    kentro = np.median((k[:, :3] + k[:, 3:]) / 2, axis=0)
    # το 1 % στις άκρες μένει έξω, για να μη μεγαλώνει το κτίριο από το ίδιο το λάθος
    ktirio = float((np.percentile(k[:, 3:], 99, axis=0) - np.percentile(k[:, :3], 1, axis=0)).max())
    koutia: dict[str, Fl | None] = {g: x.kouti for g, x in m.st.items()}
    r = []
    for g, kouti in sorted((koutia | m.koutia_anoigmaton()).items()):
        if kouti is None:
            r.append(_somatos(m, g, "xoris_plegma", logos="άνοιγμα"))
            continue
        makria = float(np.maximum(kentro - kouti[:3], kouti[3:] - kentro).max())
        diastasi = float((kouti[3:] - kouti[:3]).max())
        if makria > o.ktirio_perithorio_m:
            logos = f"φτάνει {makria:,.1f} m από τη μέση του κτιρίου, μεγαλύτερη διάσταση {diastasi:,.2f} m"
            e = _somatos(m, g, "ektos_ktiriou", makria, logos)
        elif diastasi > o.ktirio_logos * ktirio:
            logos = f"μεγαλύτερη διάσταση {diastasi:,.2f} m, το κτίριο έχει {ktirio:,.2f} m"
            e = _somatos(m, g, "pio_megalo_apo_ktirio", diastasi, logos)
        else:
            continue
        r.append(e | {"thesi": [round(float(x), 3) for x in (kouti[:3] + kouti[3:]) / 2]})
    return r


def poly_mikra(m: Montelo, o: Oria) -> list[dict[str, Any]]:
    """Στοιχεία που χωρούν σε κύβο μικρότερο από το όριο, όπως όταν γράφτηκε λάθος μονάδα μήκους προς τα κάτω."""
    megethi = ((g, float((x.kouti[3:] - x.kouti[:3]).max())) for g, x in sorted(m.st.items()))
    return [_perigrafi(m, g) | {"megisti_diastasi_m": round(d, 7)} for g, d in megethi if d < o.mikro_m]


def krine_opes(m: Montelo, gids: Iterable[str], kan: Kanones) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(λάθη, προειδοποιήσεις) για στοιχεία με ανοίγματα.

    Λάθος: το κόψιμο μεγάλωσε τον όγκο ή τον έβγαλε αρνητικό, άρα ό,τι μετριέται πάνω στο σώμα δεν ισχύει.
    Προειδοποίηση: άνοιγμα που δεν κόβει υλικό, γιατί το σώμα έχει ήδη την τρύπα ή γιατί το άνοιγμα είναι αλλού."""
    o = kan.oria
    opes = {
        g: [r.RelatedOpeningElement for r in m.stoixeia[g].HasOpenings if r.RelatedOpeningElement.Representation]
        for g in sorted(gids)
        if g in m.st and getattr(m.stoixeia[g], "HasOpenings", None)
    }
    pl = plegmata(m.f, [x for v in opes.values() for x in v], nimata=m.nimata)
    pl = {i: x for i, x in pl.items() if np.isfinite(x[0]).all()}
    lathi, proeid = [], []
    for g, (v, t) in m.akopa(opes).items():
        prin, meta = prosimos_ogkos((v, t)), prosimos_ogkos((m.st[g].v, m.st[g].t))
        ogkoi = {"ogkos_xoris_m3": round(prin, 7), "ogkos_me_m3": round(meta, 7)}
        if prin > 0 and (meta < 0 or meta - prin > max(o.ogkos_m3, o.opi_ogkos * prin)):
            logos = f"όγκος {prin:.4f} m³ χωρίς τα ανοίγματα, {meta:.4f} με αυτά"
            lathi.append(_somatos(m, g, "opi_dyo_fores", logos=logos) | ogkoi)
        kouti = np.concatenate([v.min(axis=0), v.max(axis=0)])
        xoris = []
        for x in opes[g]:
            if x.id() not in pl:  # το λέει ήδη ο έλεγχος θέσης
                continue
            a = pl[x.id()][0][pl[x.id()][1]]
            k = np.concatenate([np.maximum(kouti[:3], a.min(axis=(0, 1))), np.minimum(kouti[3:], a.max(axis=(0, 1)))])
            mesa = float((k[3:] - k[:3]).min()) > o.strogg_m
            koino = metrise(v[t], a, k, o.vima_m, o.max_kelia) if mesa else Koino()
            if koino.akyro <= o.akyro and koino.ogkos <= o.ogkos_m3:
                logos = "το σώμα έχει ήδη τρύπα εκεί" if mesa else "έξω από το σώμα"
                xoris.append({"global_id": str(x.GlobalId), "onoma": x.Name or "", "logos": logos})
        if xoris:
            proeid.append({"stoixeio": _perigrafi(m, g), "plithos": len(xoris), "anoigmata": xoris} | ogkoi)
    return lathi, proeid


def _grapse_aitia(ev: list[dict[str, Any]], lathi: list[dict[str, Any]]) -> None:
    """Στα ζεύγη στοιχείου με λάθος όγκο γράφεται η αιτία. Μένουν λάθη: τίποτα δεν κρύβεται."""
    kaka = {e["a"]["global_id"] for e in lathi}
    for e in ev:
        if e["b"] and e["kathestos"] == "lathos":
            for x in (x for x in (e["a"], e["b"]) if x["global_id"] in kaka):
                aitia = f"αιτία: ο όγκος του «{x['onoma']}» βγαίνει λάθος από τα ανοίγματά του"
                e["logos"] = f"{e['logos']} · {aitia}" if e["logos"] else aitia


def krine_somata(m: Montelo, gids: Iterable[str], kan: Kanones) -> list[dict[str, Any]]:
    """Ανοιχτά και ανάποδα στερεά, λοξοί κατακόρυφοι σωλήνες, στοιχεία χωρίς σώμα."""
    o = kan.oria
    gids = sorted(gids)
    logos = "μη πεπερασμένες συντεταγμένες"
    r = [_somatos(m, g, "xoris_plegma", logos=logos * (g in m.mi_peperasmena)) for g in gids if g not in m.st]
    for g, soma in m.akopa(x for x in gids if x in m.st).items():
        mikos = m.anoixto_mikos(g, soma, o)
        if mikos > o.anoixto_m:
            r.append(_somatos(m, g, "anoixto", mikos, f"ανοιχτές ακμές {mikos:.3f} m"))
        elif prosimos_ogkos(soma) <= 0:
            r.append(_somatos(m, g, "anapodo"))
        s = m.st[g]
        h, platos = float(s.kouti[5] - s.kouti[2]), float((s.kouti[3:5] - s.kouti[:2]).max())
        if not any(s.e.is_a(k) for k in SOLINES) or h < o.solinas_ypsos_m or h < o.solinas_logos * platos:
            continue
        try:
            lo = loxos((s.v, s.t), s.kouti, o.solinas_metatopisi_m, o.solinas_diatomi)
        except (ShapelyError, ValueError) as err:
            r.append(_somatos(m, g, "anelegkto", logos=str(err)[:120]))
            continue
        if lo is not None:
            logos = f"μετατόπιση {lo['metatopisi_m'] * 1000:.1f} χιλ., διατομή {lo['diafora_diatomis']:.1%}"
            r.append(_somatos(m, g, "loxos", lo["metatopisi_m"], logos))
    _me_kanones(m, r, kan)
    return r


def _me_kanones(m: Montelo, ev: list[dict[str, Any]], kan: Kanones) -> None:
    """Εύρημα ενός στοιχείου που το πιάνει κανόνας ως το μέγιστό του γίνεται θεμιτό."""
    for e in ev:
        g = e["a"]["global_id"]
        monada, kleidi = ("m²", "emvado_m2") if e["eidos"] in EIDI_OPSIS else ("m", "megethos_m")
        for kn in kan.lista:
            if kn.eidos != e["eidos"] or not kn.a.pianei(m.stoixeia[g], m.layers(g) if kn.a.layer else []):
                continue
            if e[kleidi] <= kn.megisto_m + kan.oria.strogg_m:
                e |= {"kathestos": "themiti", "logos": kn.kodikos}
                break
            e["logos"] += f" · {kn.kodikos} ως {kn.megisto_m:g} {monada}"


# ---------------------------------------------------------------- συνέχεια όψης


def _perigrafi_kommatiou(k: Kommati) -> dict[str, Any]:
    return {
        "m2": round(k.emvado, 3),
        "platos_m": round(k.platos[1] - k.platos[0], 3),
        "z": [round(x, 3) for x in k.z],
        "gymno_platos_m": round(k.gymno, 3),
        "apo": k.apo,
        "antifatikoi_xoroi": list(k.antifatikoi),
        "thesi": [round(x, 3) for x in k.kentro],
    }


def _gymnes(m: Montelo, kommatia: list[Kommati], r: Gymnes, ryth: Rythmisi) -> dict[str, Any]:
    """Οι όψεις φέροντος χωρίς καθόλου μόνωση, ανά ζώνη ορόφων. Χωριστά οι τοίχοι πλήρωσης, αν τους ζητά το έργο."""
    d = _omada_gymnon(m, [k for k in kommatia if not k.toixos], r)
    toixoi = None if r.toixoi is None else _toixoi(m, [k for k in kommatia if k.toixos], r, r.toixoi, ryth)
    return d | {"toixoi": toixoi}


def _toixoi(m: Montelo, kommatia: list[Kommati], r: Gymnes, t: Toixoi, ryth: Rythmisi) -> dict[str, Any]:
    """Οι εξωτερικοί τοίχοι πλήρωσης χωρίς μόνωση, ανάλογα με το τι χώρος είναι πίσω τους."""
    ektos = [k for k in kommatia if k.ektos]
    ana: dict[str, list[Kommati]] = {x: [] for x in (PISO_THERMAINOMENOS, PISO_AGNOSTO)}
    ana |= {x.logos: [] for x in t.mi_thermainomenoi}
    for k in kommatia:
        if not k.ektos:
            ana.setdefault(k.piso, []).append(k)
    r = dataclasses.replace(r, ektos=())  # όσοι λόγοι δεν έπιασαν τίποτα φαίνονται ήδη στον φέροντα
    omades = {k: _omada_gymnon(m, v, r) for k, v in ana.items()}
    mesa = [e for e in m.f.by_type("IfcSpace") if ekso_xoros(e, ryth) is False]
    return {
        "pigi": t.pigi,
        "stoixeia": sum(t.poia.pianei(x.e, m.layers(g) if t.poia.layer else []) for g, x in m.st.items()),
        "xoroi_xoris_apantisi": sorted(str(e.Name or "") for e in mesa if t.xoros(e) == PISO_AGNOSTO),
        "piso": {k: {"zones": v["zones"], "opseis": v["opseis"]} for k, v in omades.items()},
        "ektos": _omada_gymnon(m, ektos, r)["ektos"],
    }


def _omada_gymnon(m: Montelo, kommatia: list[Kommati], r: Gymnes) -> dict[str, Any]:
    """Οι όψεις ανά ζώνη ορόφων. Και πόσες έμειναν έξω, με τον λόγο τους."""
    opseis: dict[tuple[str, int, str], dict[str, Any]] = {}
    # λόγος που δεν έπιασε τίποτα μένει με 0: φαίνεται ότι η επιλογή δεν βρήκε στοιχείο
    ektos: dict[str, dict[str, Any]] = {x.logos: {"kommatia": 0, "m2": 0.0} for x in r.ektos}
    for k in kommatia:
        if k.ektos:
            x = ektos.setdefault(k.ektos, {"kommatia": 0, "m2": 0.0})
            x["kommatia"] += 1
            x["m2"] += k.emvado
            continue
        st = _perigrafi(m, k.gid)
        zoni = r.zoni(st["orofos"])
        a = next((x for x in r.anamenontai if x.pianei(k.moires, k.kentro)), None)
        e = opseis.setdefault(
            (k.gid, k.moires, a.onoma if a else ""),
            {
                "zoni": zoni,
                "stoixeio": st,
                "moires": k.moires,
                "anamenetai": {"onoma": a.onoma, "ekdosi": a.ekdosi, "pigi": a.pigi} if a else None,
                "xoma": "άγνωστο" if zoni in r.ypogeies else None,
                "kommatia": [],
            },
        )
        e["kommatia"].append(_perigrafi_kommatiou(k))
    for e in opseis.values():
        e["m2"] = round(sum(x["m2"] for x in e["kommatia"]), 3)
    lista = sorted(opseis.values(), key=lambda e: (e["zoni"], -e["m2"], e["stoixeio"]["global_id"], e["moires"]))
    zones = {}
    for z in (*(z for z, _ in r.zones), ALLOI_OROFOI):
        m2 = [e["m2"] for e in lista if e["zoni"] == z]
        anam = [e["m2"] for e in lista if e["zoni"] == z and e["anamenetai"]]
        zones[z] = {
            "opseis": len(m2),
            "m2": round(sum(m2), 2),
            "anamenontai": len(anam),
            "anamenontai_m2": round(sum(anam), 2),
            "xoma_agnosto": z in r.ypogeies,
        }
    return {
        "zones": zones,
        "ektos": {k: x | {"m2": round(x["m2"], 2)} for k, x in sorted(ektos.items())},
        "opseis": lista,
    }


def _xoris_gymnes(kan: Kanones) -> Kanones:
    if kan.synexeia is None:
        return kan
    return dataclasses.replace(kan, synexeia=dataclasses.replace(kan.synexeia, gymnes=None))


def krine_synexeia(
    m: Montelo, kan: Kanones, apo: Apotelesmata | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None]:
    """(λάθη ανά στοιχείο και διεύθυνση όψης, θέσεις που δεν μετρούν με τον λόγο τους, όψεις χωρίς καθόλου μόνωση).

    Θέλει όλα τα πλέγματα."""
    if kan.synexeia is None:
        return [], [], None
    r: dict[tuple[str, int], dict[str, Any]] = {}
    ektos = []
    xoroi = m.xoroi(kan.synexeia)
    ola = sorted(vres(m.st, m.layers, kan.synexeia, xoroi, apo), key=lambda k: (k.gid, k.moires, -k.emvado, k.kentro))
    for k in (k for k in ola if k.apo):
        if k.ektos:
            ektos.append(
                {"stoixeio": _perigrafi(m, k.gid), "moires": k.moires, "logos": k.ektos} | _perigrafi_kommatiou(k)
            )
            continue
        if (k.gid, k.moires) not in r:
            r[k.gid, k.moires] = _somatos(m, k.gid, "asynexeia") | {
                "opsi_moires": k.moires,
                "thesi": [round(x, 3) for x in k.kentro],
                "emvado_m2": 0.0,
                "kommatia": [],
                "bcf_guid": _guid("asynexeia", k.gid, str(k.moires)),
            }
        e = r[k.gid, k.moires]
        e["emvado_m2"] = round(e["emvado_m2"] + k.emvado, 3)
        e["kommatia"].append(_perigrafi_kommatiou(k))
        e["logos"] = f"{e['emvado_m2']:.2f} m², όψη προς {k.moires}°, μόνωση από {k.apo}"
        gymno = max(x["gymno_platos_m"] - x["platos_m"] for x in e["kommatia"])
        if gymno >= kan.synexeia.oria.min_platos_m:
            e["logos"] += ", η γυμνή όψη είναι φαρδύτερη"
        if any(x["antifatikoi_xoroi"] for x in e["kommatia"]):
            onomata = sorted({y for x in e["kommatia"] for y in x["antifatikoi_xoroi"]})
            e["logos"] += f", αντιφατικοί χώροι: {', '.join(onomata)}"
    g = kan.synexeia.gymnes
    ev = list(r.values()) + ([] if g is None or g.apaitisi is None else _apaitisi(m, ola, g, g.apaitisi))
    _me_kanones(m, ev, kan)
    gymna = [k for k in ola if not k.apo and not k.lepti]
    return ev, ektos, None if g is None else _gymnes(m, gymna, g, kan.synexeia)


def _apaitisi(m: Montelo, kommatia: list[Kommati], g: Gymnes, a: Apaitisi) -> list[dict[str, Any]]:
    """Λάθη ανά στοιχείο, διεύθυνση και είδος: όψεις που ο κανόνας τις θέλει με μόνωση και δεν την έχουν.

    Και όσες έχουν μόνωση μόνο από πάνω τους: η συνέχεια δεν τις πιάνει, ο θερμαινόμενος χώρος πίσω τους τις πιάνει."""
    r: dict[tuple[str, int, str], dict[str, Any]] = {}
    for k in kommatia:
        if (k.apo or k.ektos) and k.ektos != EKTOS_KATO:
            continue
        if g.zoni(_orofos(m.stoixeia[k.gid])) in a.zones_ektos:
            continue
        if any(x.pianei(k.moires, k.kentro) for x in g.anamenontai):
            continue
        xoros = k.dipla or k.piso
        if xoros in (PISO_THERMAINOMENOS, PISO_AGNOSTO) and k.amfivolo:
            eidos = "gymni_agnosti"
        elif xoros == PISO_THERMAINOMENOS:
            eidos = "lepti_monosi" if k.lepti else "gymni_opsi"
        elif xoros == PISO_AGNOSTO:
            eidos = "gymni_agnosti"
        else:
            continue
        kleidi = (k.gid, k.moires, eidos)
        if kleidi not in r:
            r[kleidi] = _somatos(m, k.gid, eidos) | {
                "opsi_moires": k.moires,
                "thesi": [round(x, 3) for x in k.kentro],
                "emvado_m2": 0.0,
                "kommatia": [],
                "bcf_guid": _guid(eidos, k.gid, str(k.moires)),
            }
        e = r[kleidi]
        e["emvado_m2"] = round(e["emvado_m2"] + k.emvado, 3)
        e["kommatia"].append(
            _perigrafi_kommatiou(k)
            | {"elaxisto_paxos_m": k.elaxisto, "piso": k.piso, "dipla": k.dipla, "mprosta_amfivolo": k.amfivolo}
        )
        paxi = " ή ".join(f"{x * 100:g}" for x in sorted({y["elaxisto_paxos_m"] for y in e["kommatia"]}))
        e["logos"] = f"{e['emvado_m2']:.2f} m², όψη προς {k.moires}°, θέλει {paxi} εκ."
        if any(y["mprosta_amfivolo"] for y in e["kommatia"]):
            e["logos"] += " Μπροστά δεν υπάρχει χώρος στο IFC και κάτι κλείνει τη θέα: έξω ή φρεάτιο;"
    return list(r.values())


def krine_logous(m: Montelo, gids: Iterable[str], kan: Kanones) -> list[dict[str, Any]]:
    """Κομμάτια μόνωσης που δεν γράφουν τον λόγο τους στην ιδιότητα που όρισε το έργο."""
    r = kan.synexeia
    if r is None or r.idiotita_logou is None:
        return []
    ev = []
    for g in sorted(gids):
        e = m.stoixeia[g]
        if not r.monosi.pianei(e, m.layers(g) if r.monosi.layer else []):
            continue
        timi = uel.get_pset(e, *r.idiotita_logou)
        if timi not in r.logoi:
            ev.append(_somatos(m, g, "xoris_logo", logos=f"{'.'.join(r.idiotita_logou)} = {timi or 'κενό'}"))
    return ev


def krine_monosi_mesa(
    m: Montelo, gids: Iterable[str], kan: Kanones
) -> tuple[list[dict[str, Any]], dict[str, int] | None]:
    """Κομμάτια με λόγο «συνέχεια όψης» που μπροστά τους έχουν εσωτερικό χώρο. Θέλει όλα τα πλέγματα.

    Το δεύτερο λέει πόσα κοιτάχτηκαν και πόσα δεν έχουν κανέναν χώρο μπροστά: για αυτά δεν βγήκε συμπέρασμα."""
    r = kan.synexeia
    if r is None or r.idiotita_logou is None:
        return [], None
    lista = [
        g
        for g in sorted(set(gids) & m.st.keys())
        if r.monosi.pianei(m.stoixeia[g], m.layers(g) if r.monosi.layer else [])
        and uel.get_pset(m.stoixeia[g], *r.idiotita_logou) == r.logos_synexeias
    ]
    if not lista:
        return [], {"kommatia": 0, "xoris_xoro": 0}
    xoroi = Somata(m.xoroi(r))
    x = r.agnooun
    agnooun = {g for g in m.st if x is not None and x.pianei(m.stoixeia[g], m.layers(g) if x.layer else [])}
    soma = {g: Xoros(False, s.v, s.t) for g, s in m.st.items()}
    somata = Somata([s for g, s in soma.items() if g not in agnooun])
    ev = []
    xoris = 0
    for g in lista:
        mesa, ekso = vlepei_mesa(soma[g], somata, xoroi)
        xoris += mesa == ekso == 0
        if mesa >= r.oria.min_emvado_m2 and mesa >= ekso:
            ev.append(_somatos(m, g, "monosi_mesa", logos=f"{mesa:.2f} m² μέσα, {ekso:.2f} m² έξω"))
    return ev, {"kommatia": len(lista), "xoris_xoro": xoris}


def _kleidi(e: dict[str, Any]) -> tuple[str, str]:
    """Το ζεύγος, ή το στοιχείο με κενό δεύτερο μέρος."""
    return e["a"]["global_id"], e["b"]["global_id"] if e["b"] else ""


def _tautotita(e: dict[str, Any]) -> tuple[str, str]:
    """Ένα στοιχείο μπορεί να έχει δύο ευρήματα σώματος, το ζεύγος μόνο ένα."""
    g, b = _kleidi(e)
    return g, b or f"#{e['eidos']}{e.get('opsi_moires', '')}"


# ---------------------------------------------------------------- τι άλλαξε


def allagmena(neo: Montelo, vasi: Montelo, kan: Kanones) -> tuple[set[str], set[frozenset[str]]]:
    """GlobalId με άλλο σώμα, θέση ή όνομα από τη βάση, και ζεύγη που έχασαν τη δήλωσή τους στο IFC.

    Στοιχείο που δεν μπορεί να συγκριθεί λογαριάζεται αλλαγμένο."""
    kn, kv = ({g: m.kleidia()[e.id()] for g, e in m.stoixeia.items()} for m in (neo, vasi))
    epiloges = [y for x in kan.lista for y in (x.a, x.b) if y is not None]
    me_ylika = any(x.yliko for x in epiloges)
    me_layers = any(x.layer for x in epiloges)
    r: set[str] = set()
    na_sygkrithoun: list[str] = []
    for g, e in neo.stoixeia.items():
        p = vasi.stoixeia.get(g)
        if (
            p is None
            or (e.Name, e.is_a()) != (p.Name, p.is_a())
            or (me_layers and neo.layers(g) != vasi.layers(g))
            or (me_ylika and ylika(e) != ylika(p))
        ):
            r.add(g)
        elif kn[g] is None or kn[g] != kv[g]:
            na_sygkrithoun.append(g)

    # άλλο κλειδί μπορεί να είναι μόνο άλλη γραφή του ίδιου σώματος: συγκρίνονται τα πλέγματα
    def idio(a: Plegma, b: Plegma) -> bool:
        if a[0].shape != b[0].shape or not np.array_equal(a[1], b[1]):
            return False
        return float(np.abs(a[0] - b[0]).max(initial=0)) <= kan.oria.strogg_m  # με NaN βγαίνει «άλλαξε»

    def allo_kouti(a: Plegma, b: Plegma) -> bool:
        x, y = (v[t.ravel()] for v, t in (a, b))  # σημείο που δεν το πιάνει τρίγωνο δεν είναι σώμα
        if not len(x) or not len(y):
            return False
        d = np.abs(np.concatenate([x.min(axis=0) - y.min(axis=0), x.max(axis=0) - y.max(axis=0)]))
        return float(d.max()) > kan.oria.strogg_m  # με NaN κρίνει ο τριγωνιστής

    def etoima(m: Montelo, gids: list[str]) -> dict[int, Plegma]:
        lista = [m.stoixeia[g] for g in gids]
        try:
            return etoima_trigona(m.f, lista)
        except Exception:  # ένα χαλασμένο στοιχείο δεν ρίχνει την εντολή: όσα δεν διαβάζονται τα κρίνει ο τριγωνιστής
            r: dict[int, Plegma] = {}
            for e in lista:
                with contextlib.suppress(Exception):
                    r |= etoima_trigona(m.f, [e])
            return r

    def krinontai(p: Plegma) -> bool:
        """Δείκτες μέσα στα σημεία, και έστω ένα τρίγωνο με εμβαδό: αλλιώς δεν είναι σίγουρο ότι υπάρχει σώμα."""
        v, t = p
        if not t.size or t.min() < 0 or t.max() >= len(v):
            return False
        a, b, c = (v[t[:, i]] for i in range(3))
        return not bool((np.linalg.norm(np.cross(b - a, c - a), axis=1) <= kan.oria.strogg_m**2).all())

    # Ο τριγωνιστής, ως 1 ms το τρίγωνο, δεν χρειάζεται όταν τα έτοιμα τρίγωνα των δύο IFC απαντούν μόνα τους: ίδια
    # σημαίνουν ίδιο σώμα, άλλο κουτί σημαίνει άλλο σώμα. Με ίδιο κουτί και άλλη γραφή κρίνει εκείνος. Χωρίς
    # κλειδί δεν είναι βέβαιο ότι το σώμα είναι μόνο αυτά τα τρίγωνα (προσθήκες από αντίστροφη σχέση).
    me_kleidi = [g for g in na_sygkrithoun if kn[g] is not None and kv[g] is not None]
    en, ev = (etoima(m, me_kleidi) for m in (neo, vasi))
    loipa: list[str] = []
    for g in na_sygkrithoun:
        x, y = en.get(neo.stoixeia[g].id()), ev.get(vasi.stoixeia[g].id())
        if x is None or y is None or not (krinontai(x) and krinontai(y)):
            loipa.append(g)
        elif not idio(x, y):
            if allo_kouti(x, y):
                r.add(g)
            else:
                loipa.append(g)
    neo.fortose(loipa)
    vasi.fortose(loipa)
    for g in loipa:
        a, b = neo.st.get(g), vasi.st.get(g)
        if a is None or b is None or not idio((a.v, a.t), (b.v, b.t)):
            r.add(g)
    return r, {z for z, s in vasi.sxeseis.items() if neo.sxeseis.get(z) != s}


def _neo_lathos(e: dict[str, Any], prin: dict[str, Any] | None, o: Oria) -> str | None:
    """Γιατί το λάθος μετρά ως νέο, ή `None` αν υπήρχε ήδη ίδιο στη βάση."""
    if prin is None or prin["kathestos"] != "lathos":
        return "νέο"
    if e["eidos"] == "anelegkto":  # στο πρόχειρο κρίνονται μόνο όσα άλλαξαν: το παλιό «δεν ξέρουμε» δεν τα καλύπτει
        return "άλλαξε και δεν μετρήθηκε"
    if prin["eidos"] != e["eidos"]:
        return "άλλαξε είδος"
    if e["vathos_m"] > prin["vathos_m"] + o.vathos_m or e["ogkos_m3"] > prin["ogkos_m3"] * 1.01 + o.ogkos_m3:
        return "μεγάλωσε"
    if e.get("megethos_m", 0.0) > prin.get("megethos_m", 0.0) + o.vathos_m:
        return "μεγάλωσε"
    if e.get("emvado_m2", 0.0) > prin.get("emvado_m2", 0.0) * 1.01 + OriaSynexeias().min_emvado_m2:
        return "μεγάλωσε"
    return None


# ---------------------------------------------------------------- πύλη


@dataclass
class Apofasi:
    dedomena: dict[str, Any]
    perna: bool


def _krine_zevgi(
    m: Montelo, zevgi: list[tuple[str, str]], kan: Kanones, diergasies: int, apo: Apotelesmata, km: Kommatiasma
) -> tuple[list[dict[str, Any]], int]:
    """Κρίνει κάθε ζεύγος μόλις μετρηθεί και κρατά μόνο τα ευρήματα, με τη σειρά των ζευγών."""
    lista = _megala(m.st, zevgi, kan.oria)
    m.anoixta(
        {g for z in lista for g in z[:2]}, kan.oria
    )  # όλα μαζί: ένα ένα στο `krine` ο τριγωνισμός είναι πολύ αργός
    ev: dict[int, dict[str, Any]] = {}
    for i, k in _metra(m.st, lista, kan.oria, diergasies, apo, km):
        if (e := krine(m, *lista[i][:2], k, kan)) is not None:
            ev[i] = e
    return [ev[i] for i in sorted(ev)], len(lista)


def pyli(
    ifc: Path,
    vathmida: str,
    kanones: Path | None = None,
    kanones_prin: Path | None = None,
    vasi: Path | None = None,
    apothiki: Path | None = None,
    nimata: int | None = None,
    diergasies: int = 1,
    apotelesmata: Path | None = None,
    kommatiasma: Kommatiasma | None = None,
) -> Apofasi:
    """Ο έλεγχος της βαθμίδας. Τίποτα δεν αλλάζει στο IFC.

    `apothiki`: έτοιμα πλέγματα. `apotelesmata`: έτοιμα αποτελέσματα όσων δεν άλλαξαν (ADR-0036)· η έγκριση έκδοσης δεν
    τα δέχεται. Μπορεί να είναι το ίδιο αρχείο. `kommatiasma`: πώς μοιράζεται η μέτρηση, χωρίς να αλλάζει αποτέλεσμα."""
    km = kommatiasma or Kommatiasma()
    if vathmida not in VATHMIDES:
        raise ValueError(f"άγνωστη βαθμίδα «{vathmida}»")
    if (vathmida == "procheiri") != (vasi is not None):
        raise ValueError("το μοντέλο βάσης δίνεται στην πρόχειρη βαθμίδα, και μόνο σε αυτήν")
    kan = diavase_kanones(kanones)
    nees = kan.nees(diavase_kanones(kanones_prin)) if kanones_prin is not None else []
    m = Montelo(ifc, apothiki, nimata, apotelesmata)
    if not m.stoixeia:
        raise ValueError(f"{ifc.name}: κανένα στοιχείο με σώμα")
    mv = Montelo(vasi, apothiki, nimata, apotelesmata) if vasi is not None else None
    if mv is None:
        elegxomena: set[str] = set(m.stoixeia)
        xameni: set[frozenset[str]] = set()
    else:
        elegxomena, xameni = allagmena(m, mv, kan)
    m.fortose(m.stoixeia)
    gids = sorted(m.st)
    zevgi = [
        (gids[i], gids[j])
        for i, j in ypopsifia([m.st[g] for g in gids], 0.0)
        if gids[i] in elegxomena or gids[j] in elegxomena or frozenset((gids[i], gids[j])) in xameni
    ]
    apo_z = apotelesmata_zevgon(apotelesmata)
    ev, metrithikan = _krine_zevgi(m, zevgi, kan, diergasies, apo_z, km)
    ev += krine_theseis(m, kan) + krine_somata(m, elegxomena, kan) + krine_logous(m, elegxomena, kan)
    lathos_opes, diples_opes = krine_opes(m, elegxomena, kan)
    _grapse_aitia(ev, lathos_opes)
    ev += lathos_opes
    if vathmida == "procheiri":
        kan = _xoris_gymnes(kan)  # βαρύ, και δεν σταματά τίποτα
    apo = Apotelesmata(apotelesmata, ELEGXOS, ekdosi())
    asynexeies, ektos, gymnes = krine_synexeia(m, kan, apo)
    vlepoun_mesa, monosi_mesa = krine_monosi_mesa(m, m.st, kan)
    ev += asynexeies + vlepoun_mesa
    if mv is not None:
        lathi = [e for e in ev if e["kathestos"] == "lathos"]
        mv.fortose(x for e in lathi for x in _kleidi(e) if x)
        zv = [z for e in lathi if (z := _kleidi(e))[1] and z[0] in mv.st and z[1] in mv.st]
        monoi = {z[0] for e in lathi if not (z := _kleidi(e))[1] and z[0] in mv.stoixeia}
        palia = _krine_zevgi(mv, zv, kan, 1, apo_z, km)[0] + krine_somata(mv, monoi, kan) + krine_logous(mv, monoi, kan)
        palia += krine_opes(mv, monoi, kan)[0]
        if any(e["eidos"] in EIDI_THESIS or _kleidi(e)[0] in m.anoigmata for e in lathi):
            mv.fortose(mv.stoixeia)
            palia += krine_theseis(mv, kan)
        if any(e["eidos"] in ("asynexeia", "monosi_mesa") for e in lathi):
            mv.fortose(mv.stoixeia)
            palia += krine_synexeia(mv, kan, apo)[0] + krine_monosi_mesa(mv, mv.st, kan)[0]
        prin = {_tautotita(e): e for e in palia}
        for e in lathi:
            e["neo"] = _neo_lathos(e, prin.get(_tautotita(e)), kan.oria)
    apo.kleise()
    apo_z.kleise()
    ev.sort(key=lambda e: (e["kathestos"], not e.get("neo", True), -e["ogkos_m3"], _tautotita(e)))
    for n, e in enumerate(ev, 1):
        e["id"] = f"PE-{n:05d}"
    lathi = [e for e in ev if e["kathestos"] == "lathos"]
    stamatoun = [e for e in lathi if e.get("neo", True)]
    vathies = [e for e in ev if e["kathestos"] == "dilomeni_vathia"]
    themites = [e for e in ev if e["kathestos"] == "themiti"]
    chrisi = Counter(e["logos"] for e in themites if e["eidos"] != "ifc")
    xoris_soma = [(g, m.f.by_guid(g)) for g in m.xoris_soma]
    d: dict[str, Any] = {
        "ekdosi": EKDOSI_PYLIS,
        "ergaleio": "pagonis_bim.epikalypseis.pyli",
        "vathmida": vathmida,
        "perna": not stamatoun and not nees,
        "ifc": ifc.name,
        "sha256_ifc": _sha256(ifc),
        "vasi": {"ifc": vasi.name, "sha256_ifc": _sha256(vasi)} if vasi is not None else None,
        "kanones": {"arxeio": kan.arxeio, "sha256": kan.sha256} if kan.arxeio else None,
        "apotelesmata": dataclasses.asdict(apo.m)
        | {"zevgi_etoima": apo_z.m.etoima, "zevgi_nea": apo_z.m.nea, "sfalma": apo.m.sfalma or apo_z.m.sfalma}
        if apotelesmata is not None
        else None,
        "oria": {
            f.name: {"timi": getattr(kan.oria, f.name), "pigi": f.metadata["pigi"]}
            if getattr(kan.oria, f.name) == f.default
            else {"timi": getattr(kan.oria, f.name), "pigi": f"αρχείο έργου {kan.arxeio}", "proepilogi": f.default}
            for f in dataclasses.fields(Oria)
        },
        "synolo": {
            "stoixeia": len(m.stoixeia),
            "elegxomena": len(elegxomena),
            "zevgi": len(zevgi),
            "metrithikan": metrithikan,
            "lathi": len(lathi),
            "stamatoun": len(stamatoun),
            "themites_ifc": sum(e["eidos"] == "ifc" for e in themites),
            "themites_kanona": sum(chrisi.values()),
            "dilomenes_vathies": len(vathies),
        },
        "poly_mikra": poly_mikra(m, kan.oria),
        "diples_opes": diples_opes,
        "xoris_soma": [{"global_id": g, "klasi": e.is_a(), "onoma": e.Name or ""} for g, e in xoris_soma],
        "lathi_ana_eidos": dict(sorted(Counter(e["eidos"] for e in lathi).items())),
        "synexeia_opsis": None
        if kan.synexeia is None
        else {
            "pigi": kan.synexeia.pigi,
            "armoi": [dataclasses.asdict(a) for a in kan.synexeia.armoi],
            "oria": dataclasses.asdict(kan.synexeia.oria),
            "lathi": sum(e["eidos"] == "asynexeia" for e in lathi),
            "apaitisi": None
            if kan.synexeia.gymnes is None or kan.synexeia.gymnes.apaitisi is None
            else dataclasses.asdict(kan.synexeia.gymnes.apaitisi)
            | {k: sum(e["eidos"] == k for e in lathi) for k in EIDI_OPSIS[1:]},
            "monosi_mesa": monosi_mesa,
            "ektos": ektos,
            "gymnes": gymnes,
        },
        "nees_eksaireseis": nees,
        "eksaireseis": [
            {
                "kodikos": k.kodikos,
                "eidos": k.eidos,
                "megisto_m": k.megisto_m,
                "logos": k.logos,
                "pigi": k.pigi,
                "evrimata": chrisi[k.kodikos],
            }
            for k in kan.lista
        ],
        "evrimata": ev,
    }
    return Apofasi(d, bool(d["perna"]))


# ---------------------------------------------------------------- αναφορά


def _pinakas_gymnon(titlos: str, o: list[dict[str, Any]], deigma: int) -> list[str]:
    g = ["", f"### {titlos}: τα πρώτα {min(deigma, len(o))} από {len(o)}", ""]
    g += ["| όροφος | στοιχείο | όψη | m² | σημείωση |", "|---|---|---:|---:|---|"] if o else ["Καμία."]
    for e in o[:deigma]:
        x = e["stoixeio"]
        onoma = f"{x['klasi']} «{x['onoma']}» `{x['global_id']}`"
        a = e["anamenetai"]
        ti = f"αναμένεται, {a['ekdosi']} έκδοση: {a['onoma']} ({a['pigi']})" if a else ""
        ti = ti or ("χώμα απέξω: άγνωστο" if e["xoma"] else "")
        g.append(f"| {x['orofos']} | {onoma} | {e['moires']}° | {e['m2']:.2f} | {ti} |")
    return g


def _md(d: dict[str, Any], deigma: int = 60) -> str:
    s = d["synolo"]
    episimi = d["vathmida"] == "episimi"
    g = [
        f"# Πύλη επικαλύψεων, {'επίσημη' if episimi else 'πρόχειρη'} βαθμίδα: {'περνά' if d['perna'] else 'ΣΤΑΜΑΤΑ'}",
        "",
        f"- IFC: `{d['ifc']}` · sha256 `{d['sha256_ifc']}`",
    ]
    if not episimi:
        g += [
            f"- Βάση σύγκρισης: `{d['vasi']['ifc']}` · sha256 `{d['vasi']['sha256_ifc']}`",
            f"- Ελέγχθηκαν μόνο τα {s['elegxomena']} στοιχεία που άλλαξαν, με τους γείτονές τους. Τα λάθη που υπήρχαν "
            "ήδη δεν σταματούν το πρόχειρο. Για την επίσημη έκδοση χρειάζεται η επίσημη βαθμίδα.",
        ]
    g += [
        f"- Στοιχεία {s['stoixeia']} · ζεύγη που μετρήθηκαν {s['metrithikan']}",
        f"- **Λάθη {s['lathi']}**, σταματούν {s['stamatoun']} · θεμιτές από το IFC {s['themites_ifc']}, "
        f"από κανόνα {s['themites_kanona']}",
    ]
    if n := sum(d["lathi_ana_eidos"].get(k, 0) for k in EIDI_THESIS):
        g += [
            f"- **Έξω από το κτίριο ή μεγαλύτερα από αυτό: {n}.** Οι επικαλύψεις τους δεν λένε τίποτα ώσπου να "
            "διορθωθεί η θέση ή το μέγεθος"
        ]
    if x := d["poly_mikra"]:
        orio = d["oria"]["mikro_m"]["timi"] * 1000
        onomata = ", ".join(f"«{y['onoma']}» `{y['global_id']}`" for y in x[:deigma])
        g += [
            f"- **Προειδοποίηση:** {len(x)} στοιχεία με μέγιστη διάσταση κάτω από {orio:g} χιλ. Δεν σταματούν. "
            f"Λάθος μονάδα μήκους; {onomata}" + (", τα υπόλοιπα στο JSON" if len(x) > deigma else "")
        ]
    if x := d["diples_opes"]:
        g += [
            f"- **Προειδοποίηση:** {sum(y['plithos'] for y in x)} ανοίγματα σε {len(x)} στοιχεία δεν κόβουν υλικό. "
            "Δεν σταματούν όσο ο όγκος βγαίνει σωστός (δικός τους πίνακας)"
        ]
    if x := d["xoris_soma"]:
        ana = ", ".join(f"{k} {n}" for k, n in sorted(Counter(y["klasi"] for y in x).items()))
        g += [f"- **Δεν ελέγχθηκαν {len(x)} στοιχεία που δεν έχουν ούτε σώμα ούτε μέρη** ({ana}): ονόματα στο JSON"]
    if d["nees_eksaireseis"]:
        g += [f"- **Νέες ή αλλαγμένες εξαιρέσεις που θέλουν έγκριση:** {', '.join(d['nees_eksaireseis'])}"]
    vathies = [e for e in d["evrimata"] if e["kathestos"] == "dilomeni_vathia"]
    if vathies:
        g += [f"- **Δηλωμένες στο IFC αλλά βαθιές {len(vathies)}**: δεν σταματούν, θέλουν μάτι (δικός τους πίνακας)"]
    syn = d["synexeia_opsis"]
    g += [
        "- Συνέχεια όψης: **δεν ελέγχθηκε**, λείπει το `synexeia_opsis` από το αρχείο του έργου"
        if syn is None
        else f"- Συνέχεια όψης: λείπει σε {syn['lathi']} όψεις · {len(syn['ektos'])} θέσεις δεν μετρούν"
    ]
    if d["apotelesmata"] is not None:
        x = d["apotelesmata"]
        g += [
            f"- **Γρήγορος έλεγχος:** {x['etoima']} αποτελέσματα έτοιμα, {x['nea']} μετρήθηκαν τώρα· "
            f"ζεύγη: {x['zevgi_etoima']} έτοιμα, {x['zevgi_nea']} τώρα. "
            "Η έγκριση έκδοσης θέλει πλήρη έλεγχο, χωρίς `--apotelesmata`"
            + (f" · η αποθήκη δεν χρησιμοποιήθηκε: {x['sfalma']}" if x["sfalma"] else "")
        ]
    lathi = [e for e in d["evrimata"] if e["kathestos"] == "lathos"]
    if syn and (n := syn["monosi_mesa"]):
        g += [
            f"- Μόνωση για συνέχεια όψης: κοιτάχτηκαν {n['kommatia']} κομμάτια, βλέπουν μέσα "
            f"{d['lathi_ana_eidos'].get('monosi_mesa', 0)}. **Χωρίς συμπέρασμα {n['xoris_xoro']}**: "
            "το IFC δεν έχει κανέναν χώρο μπροστά τους"
        ]
    if syn:
        gy, ap = syn["gymnes"], syn["apaitisi"]
        if gy is not None:
            g += [
                "- Μόνωση σε κάθε όψη θερμαινόμενου χώρου: **δεν ελέγχθηκε**, λείπει το `gymnes.apaitisi`"
                if ap is None
                else f"- Μόνωση σε κάθε όψη θερμαινόμενου χώρου: γυμνές {ap['gymni_opsi']} · λεπτή μόνωση "
                f"{ap['lepti_monosi']} · **δεν ελέγχθηκαν {ap['gymni_agnosti']}**, άγνωστο τι είναι πίσω ή μπροστά τους"
            ]
        ti = "δεν σταματούν" if ap is None else "όλες μαζί, και όσες ο κανόνας δεν τις θέλει με μόνωση"
        g += [
            "- Όψεις χωρίς καθόλου μόνωση: **δεν ελέγχθηκαν**, "
            + ("λείπει το `synexeia_opsis.gymnes`" if episimi else "βγαίνουν μόνο στην επίσημη βαθμίδα")
            if gy is None
            else f"- Όψεις χωρίς καθόλου μόνωση, {ti}: "
            + " · ".join(
                f"{z} {x['opseis']} ({x['m2']:.1f} m²"
                + (f", αναμένονται {x['anamenontai_m2']:.1f}" if x["anamenontai"] else "")
                + (", χώμα απέξω: άγνωστο" if x["xoma_agnosto"] else "")
                + ")"
                for z, x in gy["zones"].items()
            )
        ]
        if gy is not None:
            g += [
                "- Τοίχοι πλήρωσης χωρίς μόνωση: **δεν ελέγχθηκαν**, λείπει το `synexeia_opsis.gymnes.toixoi`"
                if gy["toixoi"] is None
                else f"- Τοίχοι πλήρωσης χωρίς μόνωση, {ti}, κατά τον χώρο πίσω τους: "
                + " · ".join(
                    f"{k} {len(x['opseis'])} ({sum(e['m2'] for e in x['opseis']):.1f} m²)"
                    for k, x in gy["toixoi"]["piso"].items()
                )
            ]
    antif = [k for e in lathi for k in e.get("kommatia", []) if k["antifatikoi_xoroi"]]
    if antif:
        g += [
            f"- **Αντιφατικοί χώροι σε {len(antif)} κομμάτια, {sum(k['m2'] for k in antif):.2f} m²**: το IFC έχει στο "
            "ίδιο σημείο έναν χώρο έξω και έναν μέσα. Μετρήθηκαν ως έξω"
        ]
    g += ["", "## Λάθη ανά είδος", "", "| Είδος | Πλήθος |", "|---|---:|"]
    g += [f"| {t} | {d['lathi_ana_eidos'].get(k, 0)} |" for k, t in EIDI_LATHOUS.items()]
    g += ["", f"## Λάθη: τα πρώτα {min(deigma, len(lathi))} από {len(lathi)}", ""]
    if lathi:
        g += ["| id | όροφος | A | B | είδος | κοινός όγκος | βάθος | νέο |", "|---|---|---|---|---|---:|---:|---|"]
        for e in lathi[:deigma]:
            a, b = (f"{x['klasi']} «{x['onoma']}» `{x['global_id']}`" if x else "—" for x in (e["a"], e["b"]))
            eidos = EIDI_LATHOUS[e["eidos"]] + (f" ({e['logos']})" if e["logos"] else "")
            neo = "—" if episimi else (e["neo"] or "υπήρχε")
            g.append(
                f"| {e['id']} | {e['a']['orofos']} | {a} | {b} | {eidos} | {e['ogkos_m3'] * 1e6:,.0f} κ.εκ. | "
                f"{e['vathos_m'] * 1000:.1f} χιλ. | {neo} |"
            )
    else:
        g.append("Κανένα.")
    if vathies:
        orio = d["oria"]["dilomeni_vathos_m"]["timi"] * 1000
        g += [
            "",
            f"## Δηλωμένες στο IFC αλλά βαθύτερες από {orio:g} χιλ.: {min(deigma, len(vathies))} από {len(vathies)}",
        ]
        g += ["", "| id | όροφος | A | B | σχέση | κοινός όγκος | βάθος |", "|---|---|---|---|---|---:|---:|"]
        for e in vathies[:deigma]:
            a, b = (f"{x['klasi']} «{x['onoma']}» `{x['global_id']}`" for x in (e["a"], e["b"]))
            g.append(
                f"| {e['id']} | {e['a']['orofos']} | {a} | {b} | {e['logos']} | {e['ogkos_m3'] * 1e6:,.0f} κ.εκ. | "
                f"{e['vathos_m'] * 1000:.1f} χιλ. |"
            )
    if x := d["diples_opes"]:
        g += ["", f"## Ανοίγματα που δεν κόβουν υλικό: τα πρώτα {min(deigma, len(x))} στοιχεία από {len(x)}", ""]
        g += ["| στοιχείο | πλήθος | ανοίγματα | όγκος χωρίς | όγκος με |", "|---|---:|---|---:|---:|"]
        for e in x[:deigma]:
            y = e["stoixeio"]
            opes = "<br>".join(f"«{a['onoma']}» `{a['global_id']}`, {a['logos']}" for a in e["anoigmata"])
            onoma = f"{y['klasi']} «{y['onoma']}» `{y['global_id']}`"
            g.append(
                f"| {onoma} | {e['plithos']} | {opes} | {e['ogkos_xoris_m3']:.4f} m³ | {e['ogkos_me_m3']:.4f} m³ |"
            )
    if syn and syn["ektos"]:
        g += ["", "## Συνέχεια όψης: θέσεις που δεν μετρούν", "", "| Λόγος | Πλήθος | m² |", "|---|---:|---:|"]
        for logos, n in sorted(Counter(x["logos"] for x in syn["ektos"]).items()):
            g.append(f"| {logos} | {n} | {sum(x['m2'] for x in syn['ektos'] if x['logos'] == logos):.2f} |")
    if syn and (gy := syn["gymnes"]):
        g += ["", "## Όψεις χωρίς καθόλου μόνωση", ""]
        g += [
            "Δεν σταματούν την έκδοση. Όλες γράφονται στο JSON."
            if syn["apaitisi"] is None
            else "Όσες ζητά ο κανόνας είναι στα λάθη. Εδώ είναι όλες, και στο JSON."
        ]
        for z in gy["zones"]:
            g += _pinakas_gymnon(z, [e for e in gy["opseis"] if e["zoni"] == z], deigma)
        g += ["", "| Δεν μπήκαν στη λίστα | κομμάτια | m² |", "|---|---:|---:|"]
        g += [f"| {k} | {x['kommatia']} | {x['m2']:.2f} |" for k, x in gy["ektos"].items()]
        if t := gy["toixoi"]:
            g += ["", "## Τοίχοι πλήρωσης χωρίς μόνωση, ανάλογα με τον χώρο πίσω τους", ""]
            g += [f"Πηγή: {t['pigi']}. Τοίχοι που κοιτάχτηκαν: {t['stoixeia']}."]
            if t["xoroi_xoris_apantisi"]:
                g += [
                    "",
                    f"Χώροι που το αρχείο έργου δεν λέει αν θερμαίνονται: {', '.join(t['xoroi_xoris_apantisi'])}.",
                ]
            for k, x in t["piso"].items():
                g += _pinakas_gymnon(f"πίσω: {k}", x["opseis"], deigma)
            g += ["", "| Δεν μπήκαν στη λίστα | κομμάτια | m² |", "|---|---:|---:|"]
            g += [f"| {k} | {x['kommatia']} | {x['m2']:.2f} |" for k, x in t["ektos"].items()]
    g += ["", "## Εξαιρέσεις του έργου", ""]
    if d["eksaireseis"]:
        g += ["| Κωδικός | Ως | Πλήθος | Λόγος | Πηγή |", "|---|---:|---:|---|---|"]
        for k in d["eksaireseis"]:
            os = f"{k['megisto_m']:g} m²" if k["eidos"] in EIDI_OPSIS else f"{k['megisto_m'] * 1000:g} χιλ."
            zevgi = k["evrimata"] or ("δεν χρησιμοποιήθηκε" if episimi else 0)
            g.append(f"| {k['kodikos']} | {os} | {zevgi} | {k['logos']} | {k['pigi']} |")
    else:
        g.append("Καμία.")
    g += ["", "## Όρια", "", "| Όριο | Τιμή | Πηγή |", "|---|---:|---|"]
    g += [f"| `{k}` | {x['timi']:g} | {x['pigi']} |" for k, x in d["oria"].items()]
    return "\n".join(g) + "\n"


def _themata(d: dict[str, Any]) -> list[bcf.NeoThema]:
    o = []
    for e in d["evrimata"]:
        if e["kathestos"] == "themiti":
            continue
        lathos = e["kathestos"] == "lathos"
        meri = [x for x in (e["a"], e["b"]) if x]
        o.append(
            bcf.NeoThema(
                guid=e["bcf_guid"],
                titlos=f"{e['id']} · {EIDI_LATHOUS[e['eidos']] if lathos else 'δηλωμένη αλλά βαθιά'} · {e['zevgos']}"[
                    :255
                ],
                tipos=("Clash" if e["b"] else "Error") if lathos else "Warning",
                katastasi="Open",
                perigrafi=" ↔ ".join(f"{x['klasi']} «{x['onoma']}» ({x['global_id']})" for x in meri)
                + f" · όροφος {e['a']['orofos']} · θέση {e['thesi']} m · {e['ogkos_m3'] * 1e6:.0f} κ.εκ. · "
                f"βάθος {e['vathos_m'] * 1000:.1f} χιλ." + (f" · {e['logos']}" if e["logos"] else ""),
                guids_stoixeion=[x["global_id"] for x in meri],
            )
        )
    return o


def grapse_pyli(a: Apofasi, fakelos: Path) -> list[Path]:
    fakelos.mkdir(parents=True, exist_ok=True)
    pj, pm, pb = (fakelos / n for n in (ARXEIO_PYLIS, ARXEIO_PYLIS_MD, ARXEIO_PYLIS_BCF))
    j = (json.dumps(a.dedomena, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    pj.write_bytes(j)
    ps = fakelos / f"{ARXEIO_PYLIS}.sha256"
    ps.write_text(f"{hashlib.sha256(j).hexdigest()}  {ARXEIO_PYLIS}\n", encoding="utf-8")
    pm.write_bytes(_md(a.dedomena).encode("utf-8"))
    pb.unlink(missing_ok=True)
    grapse_bcf(_themata(a.dedomena), pb, syggrafeas="pagonis_bim.epikalypseis.pyli")
    return [pj, ps, pm, pb]
