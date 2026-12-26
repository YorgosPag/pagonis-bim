"""GLB-ΑΠΟΘ-01: αποθήκη απλοποιημένων πλεγμάτων, ώστε το `glb-orofon` να ξαναϋπολογίζει μόνο ό,τι άλλαξε.

Σχεδόν όλος ο χρόνος του παραγωγού είναι η `aplopoiisi` (απλοποίηση με έλεγχο Hausdorff), που εξαρτάται **μόνο** από το
πλέγμα του στοιχείου, τις ρυθμίσεις και τον κώδικα. Το κλειδί είναι το sha256 όλων αυτών (content-addressed, όπως οι
build caches): ίδιο περιεχόμενο → ίδιο αποτέλεσμα byte προς byte, οτιδήποτε διαφορετικό → άλλο κλειδί, άρα νέος
υπολογισμός. Δεν υπάρχει «λήξη» ούτε χειροκίνητη ακύρωση. Το `vendor/` δεν αλλάζει· η συνάρτηση τυλίγεται προσωρινά.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import sqlite3
import types
from collections.abc import Iterator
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
def me_apothiki(mod: types.ModuleType, arxeio: Path) -> Iterator[Metrisi]:
    """Όσο ισχύει, η `mod.aplopoiisi` διαβάζει πρώτα από την αποθήκη. Στο τέλος ξαναγίνεται όπως ήταν."""
    import numpy as np

    arxeio.parent.mkdir(parents=True, exist_ok=True)
    m, vasi, prototypi = Metrisi(), vasi_kleidiou(mod), mod.aplopoiisi
    db = sqlite3.connect(arxeio, timeout=60, isolation_level=None)  # κάθε εγγραφή μένει, και αν διακοπεί η εκτέλεση

    def aplopoiisi(
        P: Any,
        I: Any,  # noqa: E741
        S: dict[str, Any],
        cnt: dict[str, Any],
        orio: float,
        kouf: bool = False,
        sloppy_layer: bool = False,
    ) -> Any:
        if len(I) <= min(S["SIMPL_MIN_TRIS"], S["SLOPPY_MIN_TRIS"]):  # ο παραγωγός τα αφήνει όπως είναι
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
        db.execute(
            "INSERT OR REPLACE INTO plegmata VALUES (?, ?, ?, ?)",
            (k, apot.dtype.str, apot.tobytes(), json.dumps(delta, default=float)),
        )
        _prosthese(cnt, delta)
        return apot

    try:
        db.execute("PRAGMA journal_mode = WAL")
        db.execute(
            "CREATE TABLE IF NOT EXISTS plegmata"
            " (kleidi TEXT PRIMARY KEY, typos TEXT NOT NULL, trigona BLOB NOT NULL, metrites TEXT NOT NULL)"
        )
        mod.aplopoiisi = aplopoiisi  # type: ignore[attr-defined]
        yield m
    finally:
        mod.aplopoiisi = prototypi  # type: ignore[attr-defined]
        db.close()
