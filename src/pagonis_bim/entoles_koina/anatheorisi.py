"""Κοινά βήματα νέας αναθεώρησης WIP (ISO 19650): το προηγούμενο v δεν αλλάζει· έλεγχος διαφορών GlobalId."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for k in iter(lambda: fh.read(1 << 20), b""):
            h.update(k)
    return h.hexdigest()


def guids(f: Any) -> set[str]:
    """GlobalId των προϊόντων (τα Pset / σχέσεις του στοιχείου φεύγουν μαζί του και δεν μετρούν)."""
    return {str(e.GlobalId) for e in f.by_type("IfcProduct") if getattr(e, "GlobalId", None)}


def elegxos_eisodou(ifc: Path, bcf_arxeio: Path, ekdosi: str, exodoi: list[Path | None]) -> None:
    """Ελέγχει εισόδους και ότι καμία έξοδος δεν γράφεται πάνω σε υπάρχον αρχείο ή στις εισόδους."""
    if not ifc.is_file():
        raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
    if not bcf_arxeio.is_file():
        raise ValueError(f"δεν βρέθηκε το BCF: {bcf_arxeio}")
    if not ekdosi.strip():
        raise ValueError("λείπει η ετικέτα της νέας έκδοσης (π.χ. v17)")
    for p in exodoi:
        if p is not None and (p.exists() or p.resolve() in (ifc.resolve(), bcf_arxeio.resolve())):
            raise ValueError(f"δεν γράφεται πάνω σε υπάρχον αρχείο: {p}")


def elegxos_diaforon(prin: set[str], meta: set[str], anamenomena_lipoun: set[str], epitrepta: set[str]) -> None:
    """Λείπουν μόνο GlobalId από `anamenomena_lipoun`, δεν προστέθηκε τίποτα, και λείπουν όλα τα `epitrepta`.
    Για εντολές που δεν διαγράφουν: `anamenomena_lipoun` και `epitrepta` κενά ⇒ τα σύνολα πρέπει να είναι ίδια."""
    lipoun, nea = prin - meta, meta - prin
    if nea or not (epitrepta <= lipoun <= anamenomena_lipoun):
        raise ValueError(
            f"ο έλεγχος διαφορών απέτυχε: λείπουν {sorted(lipoun - anamenomena_lipoun)}, προστέθηκαν {sorted(nea)}, "
            f"δεν διαγράφηκαν {sorted(epitrepta - lipoun)}"
        )
