"""GLB-ΑΠΟΘ-01: αποθήκη απλοποιημένων πλεγμάτων, ώστε το `glb-orofon` να ξαναϋπολογίζει μόνο ό,τι άλλαξε.

Σχεδόν όλος ο χρόνος του παραγωγού είναι η `aplopoiisi` (απλοποίηση με έλεγχο Hausdorff), που εξαρτάται **μόνο** από το
πλέγμα του στοιχείου, τις ρυθμίσεις και τον κώδικα. Το κλειδί είναι το sha256 όλων αυτών (content-addressed, όπως οι
build caches): ίδιο περιεχόμενο → ίδιο αποτέλεσμα byte προς byte, οτιδήποτε διαφορετικό → άλλο κλειδί, άρα νέος
υπολογισμός. Δεν υπάρχει «λήξη» ούτε χειροκίνητη ακύρωση. Το `vendor/` δεν αλλάζει· η συνάρτηση τυλίγεται προσωρινά.

Με πολλές διεργασίες (`gemise`, #553) ο παραγωγός τρέχει πρώτα μία φορά στο κενό, μόνο για να φανεί ποια πλέγματα
λείπουν. Αυτά υπολογίζονται παράλληλα και μπαίνουν στην αποθήκη. Η κανονική εκτέλεση μένει όπως ήταν και τα βρίσκει.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import sqlite3
import types
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any

MORFI = 1  # αλλάζει μόνο αν αλλάξει η μορφή αποθήκευσης ή ο τρόπος που βγαίνει το κλειδί
_MEGISTO = "haus_max_"  # μετρητές του παραγωγού που κρατούν μέγιστο· όλοι οι άλλοι αθροίζονται


@dataclass
class Metrisi:
    """Πόσα πλέγματα βρέθηκαν έτοιμα και πόσα υπολογίστηκαν."""

    etoima: int = 0
    nea: int = 0


def _ekdosi(paketo: str) -> str:
    try:
        return metadata.version(paketo)
    except metadata.PackageNotFoundError:
        return "-"


def vasi_kleidiou(mod: types.ModuleType) -> bytes:
    """Ό,τι κοινό επηρεάζει το αποτέλεσμα: ο κώδικας του παραγωγού, οι βιβλιοθήκες και οι ρυθμίσεις (χωρίς το DROP)."""
    kodikas = Path(str(mod.__file__)).read_bytes()
    rythmiseis = sorted((k, repr(v)) for k, v in mod.SETTINGS.items() if k != "DROP")
    h = hashlib.sha256(kodikas)
    h.update(repr((MORFI, _ekdosi("meshoptimizer"), _ekdosi("numpy"), rythmiseis)).encode("utf-8"))
    return h.digest()


def _kleidi(vasi: bytes, P: Any, I: Any, orio: float, kouf: bool, sloppy: bool) -> str:  # noqa: E741
    h = hashlib.sha256(vasi)
    h.update(repr((P.dtype.str, P.shape, I.dtype.str, I.shape, float(orio), bool(kouf), bool(sloppy))).encode())
    h.update(P.tobytes())
    h.update(I.tobytes())
    return h.hexdigest()


def _prosthese(cnt: dict[str, Any], delta: dict[str, Any]) -> None:
    for k, v in delta.items():
        cnt[k] = max(cnt.get(k, 0.0), v) if k.startswith(_MEGISTO) else cnt.get(k, 0) + v


@contextlib.contextmanager
def _anoixe(arxeio: Path) -> Iterator[sqlite3.Connection]:
    arxeio.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(arxeio, timeout=60, isolation_level=None)  # κάθε εγγραφή μένει, και αν διακοπεί η εκτέλεση
    try:
        db.execute("PRAGMA journal_mode = WAL")
        db.execute(
            "CREATE TABLE IF NOT EXISTS plegmata"
            " (kleidi TEXT PRIMARY KEY, typos TEXT NOT NULL, trigona BLOB NOT NULL, metrites TEXT NOT NULL)"
        )
        yield db
    finally:
        db.close()


def _grapse(db: sqlite3.Connection, k: str, apot: Any, delta: dict[str, Any]) -> None:
    db.execute(
        "INSERT OR REPLACE INTO plegmata VALUES (?, ?, ?, ?)",
        (k, apot.dtype.str, apot.tobytes(), json.dumps(delta, default=float)),
    )


def _afinei(S: dict[str, Any], I: Any) -> bool:  # noqa: E741
    """Τόσο μικρό πλέγμα που ο παραγωγός το αφήνει όπως είναι."""
    return len(I) <= int(min(S["SIMPL_MIN_TRIS"], S["SLOPPY_MIN_TRIS"]))


_ergatis: dict[str, types.ModuleType] = {}  # σε κάθε διεργασία ο παραγωγός φορτώνεται μία φορά


def _ypologise(kodikas: str, orismata: tuple[Any, ...]) -> tuple[Any, dict[str, Any]]:
    """Σε άλλη διεργασία: η απλοποίηση ενός πλέγματος, με τον ίδιο κώδικα και τις ίδιες ρυθμίσεις."""
    if kodikas not in _ergatis:
        spec = importlib.util.spec_from_file_location("paragogos_glb", kodikas)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"δεν φορτώνεται ο παραγωγός GLB: {kodikas}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _ergatis[kodikas] = mod
    P, I, S, orio, kouf, sloppy = orismata  # noqa: E741
    delta: dict[str, Any] = {}
    return _ergatis[kodikas].aplopoiisi(P, I, S, delta, orio, kouf, sloppy), delta


def gemise(mod: types.ModuleType, arxeio: Path, diergasies: int, dokimastiki: Callable[[], None]) -> int:
    """Υπολογίζει παράλληλα τα πλέγματα που λείπουν από την αποθήκη. Επιστρέφει πόσα ήταν.

    Η `dokimastiki` τρέχει τον παραγωγό σε προσωρινή έξοδο που πετιέται: εκεί η απλοποίηση μόνο σημειώνει τι λείπει."""
    vasi, prototypi = vasi_kleidiou(mod), mod.aplopoiisi
    leipoun: dict[str, tuple[Any, ...]] = {}
    with _anoixe(arxeio) as db:

        def simeiose(
            P: Any,
            I: Any,  # noqa: E741
            S: dict[str, Any],
            cnt: dict[str, Any],
            orio: float,
            kouf: bool = False,
            sloppy_layer: bool = False,
        ) -> Any:
            if not _afinei(S, I):
                k = _kleidi(vasi, P, I, orio, kouf, sloppy_layer)
                if k not in leipoun and not db.execute("SELECT 1 FROM plegmata WHERE kleidi = ?", (k,)).fetchone():
                    leipoun[k] = (P.copy(), I.copy(), dict(S), orio, kouf, sloppy_layer)
            return I

        mod.aplopoiisi = simeiose  # type: ignore[attr-defined]
        try:
            dokimastiki()
        finally:
            mod.aplopoiisi = prototypi  # type: ignore[attr-defined]
        if not leipoun:
            return 0
        # πρώτα τα μεγάλα, ώστε να μη μείνει ένα μεγάλο μόνο του στο τέλος
        seira = sorted(leipoun, key=lambda k: (-len(leipoun[k][1]), k))
        with ProcessPoolExecutor(min(diergasies, len(seira))) as ex:
            ola = {ex.submit(_ypologise, str(mod.__file__), leipoun[k]): k for k in seira}
            try:
                for x in as_completed(ola):
                    _grapse(db, ola[x], *x.result())
            except BaseException:
                ex.shutdown(wait=False, cancel_futures=True)
                raise
    return len(leipoun)


@contextlib.contextmanager
def me_apothiki(mod: types.ModuleType, arxeio: Path) -> Iterator[Metrisi]:
    """Όσο ισχύει, η `mod.aplopoiisi` διαβάζει πρώτα από την αποθήκη. Στο τέλος ξαναγίνεται όπως ήταν."""
    with _anoixe(arxeio) as db:
        yield from _tylixe(mod, db)


def _tylixe(mod: types.ModuleType, db: sqlite3.Connection) -> Iterator[Metrisi]:
    import numpy as np

    m, vasi, prototypi = Metrisi(), vasi_kleidiou(mod), mod.aplopoiisi

    def aplopoiisi(
        P: Any,
        I: Any,  # noqa: E741
        S: dict[str, Any],
        cnt: dict[str, Any],
        orio: float,
        kouf: bool = False,
        sloppy_layer: bool = False,
    ) -> Any:
        if _afinei(S, I):
            return prototypi(P, I, S, cnt, orio, kouf, sloppy_layer)
        k = _kleidi(vasi, P, I, orio, kouf, sloppy_layer)
        r = db.execute("SELECT typos, trigona, metrites FROM plegmata WHERE kleidi = ?", (k,)).fetchone()
        if r is not None:
            m.etoima += 1
            _prosthese(cnt, json.loads(r[2]))
            return np.frombuffer(r[1], dtype=np.dtype(r[0])).reshape(-1, 3).copy()
        delta: dict[str, Any] = {}
        apot = prototypi(P, I, S, delta, orio, kouf, sloppy_layer)
        m.nea += 1
        _grapse(db, k, apot, delta)
        _prosthese(cnt, delta)
        return apot

    try:
        mod.aplopoiisi = aplopoiisi  # type: ignore[attr-defined]
        yield m
    finally:
        mod.aplopoiisi = prototypi  # type: ignore[attr-defined]
