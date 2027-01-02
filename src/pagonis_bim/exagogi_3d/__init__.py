"""IFC → `montelo_3d.json / .bin` με τον παραγωγό του vendor, αλλά με γρήγορη κοπή ανοιγμάτων (#553, ADR-0005).

Ο `vendor/claude_bim/ifc_se_montelo3d.py` κόβει τα ανοίγματα ένα στοιχείο τη φορά, και αυτός είναι ο περισσότερος χρόνος
του. Εδώ τρέχει ο ίδιος κώδικας, χωρίς αλλαγή. Αλλάζει μόνο ποιος του δίνει τα κομμένα σχήματα:

- όσα υπάρχουν στην αποθήκη δεν κόβονται ξανά. Το κλειδί είναι ό,τι γράφει το IFC για το σχήμα, τη θέση και τα ανοίγματα
  του στοιχείου, μαζί με τον κώδικα του παραγωγού και την έκδοση του ifcopenshell·
- τα υπόλοιπα κόβονται σε πολλά νήματα από τον ίδιο πυρήνα (OpenCascade), με τις ίδιες ρυθμίσεις·
- ό,τι δεν βγει έτσι, το κόβει ο παραγωγός όπως πριν. Έτσι ένα σφάλμα γράφεται στην αναφορά του με τα ίδια λόγια.

Η έξοδος είναι ίδια byte προς byte με του παραγωγού, εκτός από τις ώρες που γράφει ο ίδιος."""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import re
import sqlite3
import sys
import types
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import numpy as np
from numpy.typing import NDArray

PARAGOGOS = Path(__file__).resolve().parents[3] / "vendor" / "claude_bim" / "ifc_se_montelo3d.py"
_ANAFORA_STEP = re.compile(r"'(?:[^']|'')*'|#(\d+)")  # τα #n μέσα σε κείμενο δεν είναι αναφορές

Sxima = tuple[NDArray[np.float64], NDArray[np.int32]]


@dataclass
class Metrisi:
    """Πόσα κομμένα σχήματα βρέθηκαν έτοιμα και πόσα κόπηκαν τώρα."""

    etoima: int = 0
    nea: int = 0


def _keimeno(f: Any, riza: Any) -> str:
    """Η οντότητα και όσα δείχνει, όπως γράφονται στο STEP, με αρίθμηση που δεν εξαρτάται από το αρχείο."""
    if riza is None:
        return "-"
    ola = f.traverse(riza)
    seira: dict[str, int] = {}
    for x in ola:
        seira.setdefault(str(x.id()), len(seira))

    def allaxe(m: re.Match[str]) -> str:
        return m[0] if m[1] is None else f"#{seira.get(m[1], m[1])}"

    return "\n".join(_ANAFORA_STEP.sub(allaxe, str(x)) for x in ola)


def _foreis_anoigmaton(e: Any) -> list[Any]:
    """Το στοιχείο και τα σύνολα όπου ανήκει: ο τριγωνιστής αφαιρεί και τα δικά τους ανοίγματα."""
    r = [e]
    while (goneas := uel.get_aggregate(r[-1])) is not None:
        r.append(goneas)
    return r


def _vasi(f: Any, paragogos: Path) -> str:
    monades = "\n".join(_keimeno(f, u) for u in f.by_type("IfcUnitAssignment"))
    kodikas = hashlib.sha256(paragogos.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return "\n".join((kodikas, str(ifcopenshell.version), str(f.schema_identifier), monades))


def _kleidi(f: Any, vasi: str, e: Any) -> str:
    h = hashlib.sha256(vasi.encode())
    meri = [e.is_a(), _keimeno(f, e.ObjectPlacement), _keimeno(f, e.Representation)]
    for x in _foreis_anoigmaton(e):
        for rel in getattr(x, "HasOpenings", None) or ():
            o = rel.RelatedOpeningElement
            meri += [o.is_a(), _keimeno(f, o.ObjectPlacement), _keimeno(f, o.Representation)]
    for m in meri:
        b = m.encode()
        h.update(len(b).to_bytes(8, "little") + b)
    return h.hexdigest()


def _kopse(f: Any, rythmiseis: Any, stoixeia: list[Any], nimata: int) -> Iterator[tuple[int, Sxima]]:
    it: Any = ifcopenshell.geom.iterator(rythmiseis, f, nimata, include=stoixeia)
    if not it.initialize():
        return
    while True:
        s = it.get()
        yield int(s.id), (np.array(s.geometry.verts, np.float64), np.array(s.geometry.faces, np.int32))
        if not it.next():
            return


@contextlib.contextmanager
def _anoixe(arxeio: Path | None) -> Iterator[sqlite3.Connection]:
    if arxeio is not None:
        arxeio.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(arxeio or ":memory:", timeout=60, isolation_level=None)
    try:
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("CREATE TABLE IF NOT EXISTS kopes (kleidi TEXT PRIMARY KEY, korifes BLOB, trigona BLOB)")
        yield db
    finally:
        db.close()


def _sximata(
    f: Any, rythmiseis: Any, db: sqlite3.Connection, paragogos: Path, nimata: int, m: Metrisi
) -> dict[int, Sxima]:
    """Τα κομμένα σχήματα όλων των στοιχείων με ανοίγματα, ανά αριθμό γραμμής."""
    vasi = _vasi(f, paragogos)
    apo: dict[int, Sxima] = {}
    leipoun: dict[int, tuple[Any, str]] = {}
    for e in f.by_type("IfcElement"):
        if e.is_a("IfcFeatureElement") or e.Representation is None or not getattr(e, "HasOpenings", None):
            continue
        k = _kleidi(f, vasi, e)
        g = db.execute("SELECT korifes, trigona FROM kopes WHERE kleidi = ?", (k,)).fetchone()
        if g is None:
            leipoun[int(e.id())] = (e, k)
        else:
            apo[int(e.id())] = (np.frombuffer(g[0], np.float64), np.frombuffer(g[1], np.int32))
    m.etoima += len(apo)
    if leipoun:
        for i, (v, t) in _kopse(f, rythmiseis, [e for e, _ in leipoun.values()], nimata):
            apo[i] = (v, t)
            m.nea += 1
            db.execute("INSERT OR REPLACE INTO kopes VALUES (?, ?, ?)", (leipoun[i][1], v.tobytes(), t.tobytes()))
    return apo


def _fortose(paragogos: Path) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("ifc_se_montelo3d", paragogos)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"δεν φορτώνεται ο {paragogos.name}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def exagogi(
    ifc: Path,
    exodos: Path,
    *,
    anatheorisi: str | None = None,
    apothiki: Path | None = None,
    nimata: int = 1,
    paragogos: Path = PARAGOGOS,
) -> Metrisi:
    """Γράφει στο `exodos` ό,τι γράφει ο παραγωγός. `nimata`: πόσα στοιχεία κόβονται μαζί."""
    if nimata < 1:
        raise ValueError("τα νήματα είναι τουλάχιστον 1")
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    mod, m = _fortose(paragogos), Metrisi()
    with _anoixe(apothiki) as db:
        anoixto: list[Any] = []
        sximata: dict[int, Sxima] | None = None

        def anoixe(p: str) -> Any:
            anoixto[:] = [ifcopenshell.open(p)]
            return anoixto[0]

        def create_shape(rythmiseis: Any, e: Any) -> Any:
            nonlocal sximata
            if sximata is None:
                sximata = _sximata(anoixto[0], rythmiseis, db, paragogos, nimata, m)
            s = sximata.pop(int(e.id()), None)
            if s is None:
                return ifcopenshell.geom.create_shape(rythmiseis, e)
            return types.SimpleNamespace(geometry=types.SimpleNamespace(verts=s[0], faces=s[1]))

        # μόνο μέσα σε αυτό το αντίγραφο του module: το πραγματικό ifcopenshell μένει όπως είναι
        geom = types.SimpleNamespace(settings=ifcopenshell.geom.settings, create_shape=create_shape)
        mod.ifcopenshell = types.SimpleNamespace(open=anoixe, geom=geom)  # type: ignore[attr-defined]
        argv = sys.argv
        sys.argv = [paragogos.name, str(ifc), str(exodos), *(["--anatheorisi", anatheorisi] if anatheorisi else [])]
        try:
            mod.main()
        finally:
            sys.argv = argv
    return m
