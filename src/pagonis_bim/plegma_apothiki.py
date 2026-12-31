# mypy: disallow-untyped-calls=False
"""ΚΑΤΟΨ-ΑΠΟΘ-01: αποθήκη τριγωνισμένων στοιχείων IFC, ώστε ο κοινός τριγωνιστής να ξανατρέχει μόνο σε ό,τι άλλαξε.

Ίδια αρχή με το `glb_orofon.apothiki` (ADR-0005): κλειδί είναι το sha256 του **περιεχομένου**, ποτέ το GlobalId ή ο
αριθμός γραμμής (step id). Στο κλειδί μπαίνει ό,τι επηρεάζει το πλέγμα σε συντεταγμένες κόσμου:

- όλος ο γράφος της αναπαράστασης (και των `IfcMappedItem`) και η αλυσίδα των τοποθετήσεων ως τη ρίζα,
- τα ανοίγματα με τη γεωμετρία και τη θέση τους: του ίδιου του στοιχείου **και των γονέων του**, γιατί ο τριγωνιστής
  κόβει και τα μέρη ενός συνόλου με τα ανοίγματα του συνόλου,
- μονάδες, γεωμετρικά πλαίσια (ακρίβεια), ρυθμίσεις και κώδικας του τριγωνιστή, έκδοση ifcopenshell, `MORFI`.

Τα υλικά και τα χρώματα μένουν έξω: με αυτές τις ρυθμίσεις δεν αλλάζουν κορυφές ή τρίγωνα. Στοιχείο που δεν παίρνει
ασφαλές κλειδί υπολογίζεται χωρίς αποθήκη. Εγγραφή με λάθος άθροισμα ελέγχου υπολογίζεται ξανά· αν η ίδια η αποθήκη
δεν διαβάζεται ή δεν γράφεται, η εκτέλεση συνεχίζει χωρίς αυτήν.
"""

from __future__ import annotations

import contextlib
import hashlib
import marshal
import platform
import shutil
import sqlite3
import struct
import sys
import tempfile
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any
from urllib.parse import quote

import ifcopenshell
import numpy as np
from numpy.typing import NDArray

from . import plegma

MORFI = 1  # αλλάζει μόνο αν αλλάξει η μορφή αποθήκευσης ή ο τρόπος που βγαίνει το κλειδί
PINAKAS_APOTELESMATON = "apotelesmata_elegxon"  # του `apotelesmata`: κι αυτή μπορεί να ζει στο ίδιο αρχείο
PINAKAS = "plegmata_ifc"  # άλλο όνομα από του glb-orofon: οι δύο αποθήκες μπορούν να ζουν στο ίδιο αρχείο
# θέση που εξαρτάται και από αντίστροφες σχέσεις (κάναβος) ή από χάραξη: χωρίς κλειδί
XORIS_KLEIDI = ("IfcGridPlacement", "IfcLinearPlacement")
_GONEIS = (("Decomposes", "RelatingObject"), ("Nests", "RelatingObject"))
_PROSTHETA = ("HasProjections", "HasSurfaceFeatures")  # προσθήκες στο σώμα από αντίστροφη σχέση: χωρίς κλειδί

Plegma = tuple[NDArray[np.float64], NDArray[np.int64]]


@dataclass
class Metrisi:
    """Τι βρέθηκε έτοιμο και τι υπολογίστηκε (στοιχεία)."""

    etoima: int = 0
    nea: int = 0  # με κλειδί, δεν υπήρχαν (ή ήταν χαλασμένα) στην αποθήκη
    xoris_kleidi: int = 0  # δεν παίρνουν ασφαλές κλειδί, υπολογίζονται πάντα
    xoris_plegma: int = 0  # ο τριγωνιστής δεν έδωσε τρίγωνα· δεν αποθηκεύονται
    sfalma: str | None = None  # γιατί δεν χρησιμοποιήθηκε η αποθήκη (ή σταμάτησε να γράφεται)


class _DenKleidonei(Exception):
    """Το στοιχείο δεν παίρνει ασφαλές κλειδί."""


def _einai_arithmoi(v: Any) -> bool:
    while isinstance(v, tuple) and v:
        v = v[0]
    return isinstance(v, (int, float))


class _Apotypoma:
    """Αποτύπωμα περιεχομένου οντοτήτων ενός IFC (μία φορά η καθεμία). Οι αριθμοί γραμμής δεν μπαίνουν πουθενά."""

    def __init__(self) -> None:
        self._mnimi: dict[int, bytes | None] = {}  # None: σε εξέλιξη (κύκλος) ή χωρίς ασφαλές κλειδί

    def ontotita(self, e: Any) -> bytes:
        i = int(e.id())
        if i and i in self._mnimi:
            d = self._mnimi[i]
            if d is None:
                raise _DenKleidonei(e.is_a())
            return d
        if i:
            self._mnimi[i] = None
        klasi = str(e.is_a())
        if klasi in XORIS_KLEIDI:
            raise _DenKleidonei(klasi)
        h = hashlib.sha256(self.timi(klasi))
        for n in range(len(e)):
            h.update(self.timi(e[n]))
        d = h.digest()
        if i:
            self._mnimi[i] = d
        return d

    def timi(self, v: Any) -> bytes:
        """Μονοσήμαντη κωδικοποίηση μιας τιμής (με είδος και μήκος· οι πραγματικοί με όλα τα bit τους)."""
        if v is None:
            return b"N"
        if isinstance(v, bool):
            return b"B1" if v else b"B0"
        if isinstance(v, float):
            return b"F" + struct.pack("<d", v)
        if isinstance(v, int):
            s = str(v).encode()
            return b"I" + struct.pack("<q", len(s)) + s
        if isinstance(v, str):
            s = v.encode("utf-8", "surrogatepass")
            return b"S" + struct.pack("<q", len(s)) + s
        if isinstance(v, tuple):
            if _einai_arithmoi(v):  # μεγάλες λίστες σημείων / δεικτών: ~100 φορές γρηγορότερα από το ένα ένα
                with contextlib.suppress(ValueError):
                    s = marshal.dumps(v, 2)
                    return b"M" + struct.pack("<q", len(s)) + s
            return b"T" + struct.pack("<q", len(v)) + b"".join(self.timi(x) for x in v)
        if isinstance(v, ifcopenshell.entity_instance):
            return b"E" + self.ontotita(v)
        raise _DenKleidonei(type(v).__name__)


def _ekdosi_ifcopenshell() -> str:
    try:
        return f"{ifcopenshell.version} {metadata.version('ifcopenshell')}"
    except metadata.PackageNotFoundError:
        return str(ifcopenshell.version)


def _rythmiseis() -> list[tuple[str, str]]:
    ry = plegma.rythmiseis()
    ap = []
    for onoma in sorted(ry.setting_names()):
        try:
            ap.append((str(onoma), repr(ry.get(onoma))))
        except RuntimeError:  # «Setting not set»
            ap.append((str(onoma), "-"))
    return ap


def perivallon() -> str:
    """Ό,τι μπαίνει στα κλειδιά και δεν είναι μέσα στο IFC, εκτός από τον κώδικα και το σύστημα."""
    return repr((MORFI, _ekdosi_ifcopenshell(), _rythmiseis()))


def _vasi(f: Any, a: _Apotypoma) -> bytes:
    """Ό,τι είναι κοινό για όλα τα στοιχεία του αρχείου."""
    h = hashlib.sha256(Path(plegma.__file__).read_bytes())
    systima = (sys.platform, platform.machine())  # ο τριγωνιστής είναι μεταγλωττισμένος ανά σύστημα
    h.update(repr((MORFI, _ekdosi_ifcopenshell(), systima, str(f.schema_identifier), _rythmiseis())).encode())
    for p in f.by_type("IfcProject"):
        h.update(a.timi(p.UnitsInContext))
    plaisia = []
    for c in f.by_type("IfcGeometricRepresentationContext"):  # και τα υποπλαίσια· η σειρά τους είναι σειρά step id
        metatropes = sorted(a.timi(m) for m in getattr(c, "HasCoordinateOperation", None) or ())
        plaisia.append(a.timi(c) + b"".join(metatropes))
    for x in sorted(plaisia):
        h.update(struct.pack("<q", len(x)) + x)
    return h.digest()


def _anoigmata(e: Any, a: _Apotypoma) -> list[bytes]:
    """Ανοίγματα του στοιχείου και κάθε γονέα του, με τη σειρά του αρχείου (η αφαίρεση γίνεται με αυτήν)."""
    ap: list[bytes] = []
    oura, eidan = [e], set()
    while oura:
        x = oura.pop(0)
        if x.id() in eidan:
            continue
        eidan.add(x.id())
        if any(getattr(x, k, None) for k in _PROSTHETA):
            raise _DenKleidonei("προσθήκη στο σώμα")
        for r in getattr(x, "HasOpenings", None) or ():
            o = r.RelatedOpeningElement
            typos = getattr(o, "PredefinedType", None)
            ap.append(a.timi((o.is_a(), typos, o.ObjectPlacement, o.Representation)))
        for sxesi, goneas in _GONEIS:
            oura.extend(getattr(r, goneas) for r in getattr(x, sxesi, None) or ())
        ap.append(b"|")
    return ap


def kleidia(f: Any, stoixeia: list[Any]) -> dict[int, str | None]:
    """Κλειδί περιεχομένου ανά step id, ή `None` για στοιχείο που δεν κλειδώνει με ασφάλεια."""
    a = _Apotypoma()
    try:
        vasi = _vasi(f, a)
    except Exception:  # χωρίς κοινή βάση κανένα κλειδί δεν είναι ασφαλές
        return {e.id(): None for e in stoixeia}
    ap: dict[int, str | None] = {}
    for e in stoixeia:
        try:
            h = hashlib.sha256(vasi)
            h.update(a.timi((e.is_a(), e.ObjectPlacement, e.Representation)))
            for x in _anoigmata(e, a):
                h.update(x)
            ap[e.id()] = h.hexdigest()
        except Exception:  # οτιδήποτε απρόβλεπτο στο αρχείο: υπολογισμός χωρίς αποθήκη, ποτέ λάθος σχέδιο
            ap[e.id()] = None
    return ap


def _athroisma(kleidi: str, v: bytes, t: bytes) -> str:
    h = hashlib.sha256(f"{kleidi} {len(v)} {len(t)}".encode())
    h.update(v)
    h.update(t)
    return h.hexdigest()


# πίνακες που δείχνουν ότι ένα αρχείο SQLite είναι αποθήκη πλεγμάτων (η δική μας ή του glb-orofon), με τις στήλες τους
_GNOSTOI_PINAKES = {
    PINAKAS: ("kleidi", "korifes", "trigona", "athroisma"),
    "plegmata": ("kleidi", "typos", "trigona", "metrites"),
    PINAKAS_APOTELESMATON: ("kleidi", "elegxos", "ekdosi", "timi", "athroisma"),
}


def _einai_apothiki(arxeio: Path, tropos: str) -> bool | None:
    """True αποθήκη πλεγμάτων, False ξένη βάση, None βάση χωρίς πίνακες και χωρίς σήμανση άλλου προγράμματος."""
    s = arxeio.resolve().as_posix()
    db = sqlite3.connect(f"file://{'' if s.startswith('/') else '/'}{quote(s)}?{tropos}", uri=True, timeout=60)
    try:
        pinakes = {str(r[0]) for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        stiles = {
            p: tuple(str(r[1]) for r in db.execute(f"PRAGMA table_info({p})")) for p in _GNOSTOI_PINAKES if p in pinakes
        }
        simansi = [db.execute(f"PRAGMA {x}").fetchone()[0] for x in ("application_id", "user_version")]
    finally:
        db.close()
    if not pinakes and not any(simansi):
        return None
    return bool(stiles) and all(_GNOSTOI_PINAKES[p] == v for p, v in stiles.items())


def elegxos_arxeiou(arxeio: Path) -> None:
    """Σφάλμα αν το αρχείο υπάρχει και δεν είναι αποθήκη. Ξένη βάση δεν αλλάζει και δεν μένει τίποτα δίπλα της.

    Σε λειτουργία WAL και η απλή ανάγνωση αφήνει -wal / -shm· με `immutable` η SQLite δεν τα αγγίζει, αλλά ούτε διαβάζει
    το -wal. Αν λοιπόν το κύριο αρχείο δεν έχει ακόμη πίνακες (διακοπή μετά τη δημιουργία), διαβάζεται αντίγραφο."""
    if not arxeio.exists() or arxeio.stat().st_size == 0:
        return
    dika_mas = _einai_apothiki(arxeio, "mode=ro&immutable=1")
    wal = arxeio.with_name(arxeio.name + "-wal")
    if dika_mas is None and wal.exists():
        with tempfile.TemporaryDirectory() as t:
            antigrafo = Path(t) / "a.sqlite"
            shutil.copyfile(arxeio, antigrafo)
            shutil.copyfile(wal, antigrafo.with_name("a.sqlite-wal"))
            dika_mas = _einai_apothiki(antigrafo, "mode=rw")
    if dika_mas is False:
        raise ValueError(f"το αρχείο δεν είναι αποθήκη πλεγμάτων ή αποτελεσμάτων, δεν αλλάζει: {arxeio.name}")


class _Apothiki:
    """Το αρχείο SQLite. Κάθε σφάλμα του γράφεται στο `m.sfalma` και η αποθήκη σταματά να χρησιμοποιείται."""

    def __init__(self, arxeio: Path, m: Metrisi) -> None:
        self.m = m
        self.db: sqlite3.Connection | None = None
        try:
            elegxos_arxeiou(arxeio)
            arxeio.parent.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(arxeio, timeout=60, isolation_level=None)  # ό,τι γράφτηκε μένει σε διακοπή
            self.db.execute("PRAGMA journal_mode = WAL")
            self.db.execute("PRAGMA synchronous = NORMAL")
            self.db.execute(
                f"CREATE TABLE IF NOT EXISTS {PINAKAS}"
                " (kleidi TEXT PRIMARY KEY, korifes BLOB NOT NULL, trigona BLOB NOT NULL, athroisma TEXT NOT NULL)"
            )
        except (sqlite3.Error, OSError, ValueError) as e:
            self._sfalma(e)

    def _sfalma(self, e: Exception) -> None:
        self.m.sfalma = str(e)
        self.kleise()

    def kleise(self) -> None:
        if self.db is not None:
            with contextlib.suppress(sqlite3.Error):
                self.db.close()
            self.db = None

    def diavase(self, kleidi: str) -> Plegma | None:
        if self.db is None:
            return None
        try:
            r = self.db.execute(
                f"SELECT korifes, trigona, athroisma FROM {PINAKAS} WHERE kleidi = ?", (kleidi,)
            ).fetchone()
        except sqlite3.Error as e:
            self._sfalma(e)
            return None
        if r is None or not (isinstance(r[0], bytes) and isinstance(r[1], bytes)):
            return None
        if _athroisma(kleidi, r[0], r[1]) != r[2]:
            return None
        v = np.frombuffer(r[0], dtype="<f8").reshape(-1, 3).astype(np.float64)
        return v, np.frombuffer(r[1], dtype="<i4").reshape(-1, 3).astype(np.int64)

    def grapse(self, kleidi: str, p: Plegma) -> None:
        if self.db is None:
            return
        v, t = p[0].astype("<f8").tobytes(), p[1].astype("<i4").tobytes()
        try:
            self.db.execute(
                f"INSERT OR REPLACE INTO {PINAKAS} VALUES (?, ?, ?, ?)", (kleidi, v, t, _athroisma(kleidi, v, t))
            )
        except sqlite3.Error as e:
            self._sfalma(e)


def plegmata_me_apothiki(
    f: Any, stoixeia: list[Any], arxeio: Path, *, nimata: int | None = None, etoima: dict[int, str | None] | None = None
) -> tuple[dict[int, Plegma], Metrisi]:
    """Ό,τι δίνει το `plegma.plegmata(f, stoixeia)`, με όσα δεν άλλαξαν έτοιμα από το `arxeio`.

    `etoima`: ό,τι έδωσε το `kleidia` για τα ίδια στοιχεία, αν το αρχείο δεν άλλαξε από τότε."""
    m = Metrisi()
    lista = {e.id(): e for e in stoixeia if getattr(e, "Representation", None) is not None}
    kl = kleidia(f, list(lista.values())) if etoima is None else {i: etoima[i] for i in lista}
    db = _Apothiki(Path(arxeio), m)
    ap: dict[int, Plegma] = {}
    try:
        for i, k in kl.items():
            p = db.diavase(k) if k is not None else None
            if p is not None:
                ap[i] = p
        m.etoima = len(ap)
        loipa = [e for i, e in lista.items() if i not in ap]
        # Με μία αναπαράσταση το πλέγμα βγαίνει μία φορά και γράφεται αμέσως (μένει και αν διακοπεί η εκτέλεση). Με
        # περισσότερες ο τριγωνιστής μπορεί να δώσει το ίδιο στοιχείο δύο φορές: τότε δεν αποθηκεύεται.
        fores: dict[int, int] = {}
        for i, v, t in plegma.roi_plegmaton(f, loipa, nimata=nimata):
            fores[i] = fores.get(i, 0) + 1
            if not len(t):
                continue
            ap[i] = (v, t)
            k = kl.get(i)
            if k is not None and len(lista[i].Representation.Representations) == 1:
                db.grapse(k, ap[i])
        for e in loipa:
            i = e.id()
            k = kl[i]
            if i not in ap:
                m.xoris_plegma += 1
            elif k is None:
                m.xoris_kleidi += 1
            else:
                m.nea += 1
                if fores[i] == 1 and len(e.Representation.Representations) > 1:
                    db.grapse(k, ap[i])
    finally:
        db.kleise()
    return ap, m
