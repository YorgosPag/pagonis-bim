"""Κοινή αποθήκη αποτελεσμάτων των ελέγχων (ADR-0036): ξαναμετριέται μόνο ό,τι άλλαξε.

Κάθε έλεγχος χωρίζει τη δουλειά του σε μικρά κομμάτια. Το κλειδί κάθε κομματιού περιέχει **ό,τι διαβάζει ο υπολογισμός
του**: το σώμα και τις ιδιότητες του στοιχείου, τα ίδια για τους γείτονες και τους IfcSpace στη ζώνη που κοιτάζει, τους
κανόνες, και την έκδοση του κώδικα. Αλλάζει κάτι από αυτά, αλλάζει και το κλειδί. Δεν υπάρχει ακύρωση που ξεχνιέται.

Στοιχείο που ο υπολογισμός διαβάζει και δεν μπαίνει στο κλειδί δίνει παλιό «περνά». Γι' αυτό η έγκριση έκδοσης δέχεται
μόνο αναφορά χωρίς αποθηκευμένα αποτελέσματα.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import platform
import sqlite3
import struct
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType, TracebackType
from typing import Any

import numpy as np
import shapely
from numpy.typing import NDArray

from .plegma_apothiki import PINAKAS_APOTELESMATON as PINAKAS
from .plegma_apothiki import elegxos_arxeiou

Fl = NDArray[np.float64]
PERITHORIO_M = 2e-3  # χωρίς πηγή: τόσο μεγαλώνει η ζώνη των γειτόνων, για τις στρογγυλεύσεις των πράξεων


def apotypoma(*meri: Any) -> bytes:
    """sha256 από τιμές, με είδος και μήκος: δύο διαφορετικές σειρές τιμών δεν δίνουν ποτέ τα ίδια bytes εισόδου."""
    h = hashlib.sha256()
    for x in meri:
        if x is None or isinstance(x, bool | int):
            b, eidos = repr(x).encode(), b"n"
        elif isinstance(x, float):
            b, eidos = struct.pack("<d", x), b"f"
        elif isinstance(x, str):
            b, eidos = x.encode("utf-8", "surrogatepass"), b"s"
        elif isinstance(x, bytes):
            b, eidos = x, b"b"
        elif isinstance(x, np.ndarray):
            b, eidos = f"{x.dtype.str}{x.shape}".encode() + np.ascontiguousarray(x).tobytes(), b"a"
        elif isinstance(x, tuple | list):
            b, eidos = apotypoma(*x), b"t"
        else:
            raise TypeError(f"δεν μπαίνει σε κλειδί: {type(x).__name__}")
        h.update(eidos + struct.pack("<q", len(b)))
        h.update(b)
    return h.digest()


def ekdosi_kodika(*modules: ModuleType) -> str:
    """Η έκδοση ενός ελέγχου: ο ίδιος ο κώδικάς του και οι βιβλιοθήκες που κάνουν τη γεωμετρία."""
    arxeia = [Path(str(m.__file__)).read_bytes().replace(b"\r\n", b"\n") for m in (sys.modules[__name__], *modules)]
    systima = (sys.platform, platform.machine(), sys.version, np.__version__, shapely.__version__)
    return apotypoma(arxeia, systima, shapely.geos_version_string).hex()


@dataclass
class Metrisi:
    etoima: int = 0
    nea: int = 0
    sfalma: str | None = None  # γιατί δεν χρησιμοποιήθηκε η αποθήκη, ή σταμάτησε


class Apotelesmata:
    """Τα αποτελέσματα ενός ελέγχου σε αρχείο SQLite. Χωρίς αρχείο υπολογίζονται όλα, με την ίδια ακριβώς πορεία.

    Χαλασμένη εγγραφή υπολογίζεται ξανά. Αποθήκη που δεν διαβάζεται ή δεν γράφεται δεν σταματά τον έλεγχο."""

    def __init__(self, arxeio: Path | None, elegxos: str, ekdosi: str) -> None:
        self.m = Metrisi()
        self.elegxos, self.ekdosi = elegxos, ekdosi
        self.db: sqlite3.Connection | None = None
        if arxeio is None:
            return
        try:
            elegxos_arxeiou(arxeio)
            arxeio.parent.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(arxeio, timeout=60, isolation_level=None)  # ό,τι γράφτηκε μένει σε διακοπή
            self.db.execute("PRAGMA journal_mode = WAL")
            self.db.execute("PRAGMA synchronous = NORMAL")
            self.db.execute(
                f"CREATE TABLE IF NOT EXISTS {PINAKAS} (kleidi BLOB PRIMARY KEY, elegxos TEXT NOT NULL,"
                " ekdosi TEXT NOT NULL, timi TEXT NOT NULL, athroisma BLOB NOT NULL) WITHOUT ROWID"
            )
            # ό,τι έγραψε παλιότερος κώδικας δεν ξαναχρησιμοποιείται ποτέ
            self.db.execute(f"DELETE FROM {PINAKAS} WHERE elegxos = ? AND ekdosi <> ?", (elegxos, ekdosi))
        except (sqlite3.Error, OSError, ValueError) as e:
            self._sfalma(e)

    def __enter__(self) -> Apotelesmata:
        return self

    def __exit__(self, t: type[BaseException] | None, e: BaseException | None, tb: TracebackType | None) -> None:
        self.kleise()

    def _sfalma(self, e: Exception) -> None:
        self.m.sfalma = str(e)
        self.kleise()

    def kleise(self) -> None:
        if self.db is not None:
            with contextlib.suppress(sqlite3.Error):
                self.db.close()
            self.db = None

    def _diavase(self, k: bytes) -> str | None:
        if self.db is None:
            return None
        try:
            r = self.db.execute(f"SELECT timi, athroisma FROM {PINAKAS} WHERE kleidi = ?", (k,)).fetchone()
        except sqlite3.Error as e:
            self._sfalma(e)
            return None
        return r[0] if r is not None and isinstance(r[0], str) and apotypoma(k, r[0]) == r[1] else None

    def pare(self, kleidi: Sequence[Any], ypologise: Callable[..., Any], *orismata: Any) -> Any:
        """Το έτοιμο αποτέλεσμα του κλειδιού, ή ό,τι δίνει τώρα το `ypologise(*orismata)`. Τιμές JSON, ακριβείς."""
        r = self.etoimo(kleidi)
        return self.grapse(kleidi, ypologise(*orismata)) if r is None else r

    def etoimo(self, kleidi: Sequence[Any]) -> Any:
        """Το έτοιμο αποτέλεσμα του κλειδιού, αλλιώς `None`. Για όποιον μετρά μαζί όσα λείπουν."""
        s = self._diavase(apotypoma(self.elegxos, self.ekdosi, *kleidi))
        if s is None:
            return None
        self.m.etoima += 1
        return json.loads(s)

    def grapse(self, kleidi: Sequence[Any], timi: Any) -> Any:
        """Κρατά αποτέλεσμα που μόλις μετρήθηκε (όχι `None`) και το δίνει όπως θα διαβαστεί."""
        k = apotypoma(self.elegxos, self.ekdosi, *kleidi)
        s = json.dumps(timi, ensure_ascii=False)
        self.m.nea += 1
        if self.db is not None:
            try:
                self.db.execute(
                    f"INSERT OR REPLACE INTO {PINAKAS} VALUES (?, ?, ?, ?, ?)",
                    (k, self.elegxos, self.ekdosi, s, apotypoma(k, s)),
                )
            except sqlite3.Error as e:
                self._sfalma(e)
        return json.loads(s)  # και χωρίς αποθήκη περνά από το JSON: ο πλήρης έλεγχος βλέπει τις ίδιες τιμές


Zoni = tuple[float, float, float, float, float, float]  # από, ως: κάθετα στην όψη, κατά μήκος της, ύψος


class Geitones:
    """Ποια σώματα βρίσκονται σε μια ζώνη, ως αποτύπωμα για το κλειδί. Η ζώνη στρέφεται με την όψη.

    Κάθε σώμα έρχεται με όσες ιδιότητές του διαβάζει ο έλεγχος. Πιάνεται με το κουτί του, άρα ίσως και παραπάνω από όσα
    χρειάζονται, ποτέ λιγότερα."""

    def __init__(
        self,
        somata: Iterable[tuple[Fl, NDArray[np.int64], tuple[Any, ...]]],
        omades: Mapping[str, NDArray[np.bool_]] | None = None,
    ) -> None:
        """`omades`: ποια σώματα διαβάζει κάθε μέρος του υπολογισμού. Το όνομα γράφεται στη ζώνη, κενό είναι όλα."""
        lista = list(somata)
        if any(not len(v) for v, _, _ in lista):
            raise ValueError("σώμα χωρίς κορυφές")
        self.apotypomata = [apotypoma(v, t, i) for v, t, i in lista]
        self.omades = {"": np.ones(len(lista), dtype=np.bool_), **(omades or {})}
        self._v = np.concatenate([v for v, _, _ in lista]) if lista else np.zeros((0, 3))
        self._arxi = np.cumsum([0, *(len(v) for v, _, _ in lista)])[:-1]
        self._oria: dict[bytes, tuple[Fl, Fl]] = {}

    def _se(self, n: Fl) -> tuple[Fl, Fl]:
        k = n.tobytes()
        if k not in self._oria:
            x, y, z = self._v.T
            s = np.stack([x * n[0] + y * n[1], y * n[0] - x * n[1], z], axis=1)
            # ανά άξονα, σε συνεχόμενη μνήμη: η `poia` τα διαβάζει χιλιάδες φορές
            kato, ano = (np.ascontiguousarray(f.reduceat(s, self._arxi).T) for f in (np.minimum, np.maximum))
            self._oria[k] = kato, ano
        return self._oria[k]

    def poia(self, n: Fl, zones: Iterable[tuple[str, Zoni]]) -> NDArray[np.intp]:
        """Όσα αγγίζουν κάποια από τις ζώνες (ομάδα, όρια), με τη σειρά τους. `n`: η διεύθυνση της όψης."""
        k = np.zeros(len(self.apotypomata), dtype=np.bool_)
        if len(k):
            kato, ano = self._se(n)
            for omada, z in zones:
                m = self.omades[omada].copy()
                for i in range(3):
                    m &= (kato[i] <= z[2 * i + 1] + PERITHORIO_M) & (ano[i] >= z[2 * i] - PERITHORIO_M)
                k |= m
        return np.flatnonzero(k)

    def se(self, n: Fl, zones: Iterable[tuple[str, Zoni]]) -> bytes:
        """Το αποτύπωμα όσων δίνει το `poia`."""
        return b"".join(self.apotypomata[i] for i in self.poia(n, zones))
