"""Τρέχει ένα script Python μέσα σε `blender -b` (χωρίς οθόνη), με όριο χρόνου, log και κωδικό εξόδου.

Η κάρτα γραφικών του γραφείου δεν υποστηρίζεται από το Blender 5.x: εδώ τρέχει ΜΟΝΟ χωρίς οθόνη.
Το Blender βρίσκεται από τη μεταβλητή PAGONIS_BLENDER, αλλιώς από το κλειδωμένο φορητό του _TOOLS.
"""

from __future__ import annotations

import os
import subprocess
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

BLENDER_PROEPILOGI = Path(r"C:\PAGONIS_BIM\_TOOLS\blender-5.2.6\blender.exe")


@dataclass(frozen=True)
class Apotelesma:
    kodikos: int | None  # None = έληξε το όριο χρόνου
    diarkeia_s: float
    log: Path
    entoli: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return self.kodikos == 0


def vres_blender() -> Path:
    return Path(os.environ.get("PAGONIS_BLENDER") or BLENDER_PROEPILOGI)


def entoli(
    script: Path,
    orismata: Sequence[str] = (),
    blender: str | Path | Sequence[str] | None = None,
    factory_startup: bool = True,
) -> list[str]:
    """Η γραμμή εντολής. `blender` μπορεί να είναι λίστα (π.χ. ψεύτικο Blender στις δοκιμές)."""
    if blender is None:
        blender = vres_blender()
    arxi = [str(blender)] if isinstance(blender, (str, Path)) else [str(b) for b in blender]
    epiloges = ["-b", *(["--factory-startup"] if factory_startup else []), "--python-exit-code", "1"]
    return [*arxi, *epiloges, "--python", str(script), "--", *map(str, orismata)]


def trexe_script(
    script: Path,
    orismata: Sequence[str] = (),
    *,
    log: Path,
    orio_s: float = 600,
    blender: str | Path | Sequence[str] | None = None,
    factory_startup: bool = True,
) -> Apotelesma:
    """Τρέχει το script· stdout και stderr πάνε στο log (UTF-8). Δεν σηκώνει εξαίρεση σε αποτυχία του script."""
    cmd = entoli(Path(script), orismata, blender, factory_startup)
    log = Path(log)
    log.parent.mkdir(parents=True, exist_ok=True)
    arxi = time.perf_counter()
    with log.open("w", encoding="utf-8", errors="replace") as f:
        f.write("$ " + subprocess.list2cmdline(cmd) + "\n")
        f.flush()
        try:
            kodikos: int | None = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=orio_s).returncode
        except subprocess.TimeoutExpired:
            kodikos = None
            f.write(f"\n[runner] ΕΛΗΞΕ το όριο χρόνου ({orio_s} s): η διεργασία τερματίστηκε\n")
        diarkeia = round(time.perf_counter() - arxi, 2)
        f.write(f"\n[runner] κωδικός={kodikos} διάρκεια={diarkeia}s\n")
    return Apotelesma(kodikos, diarkeia, log, tuple(cmd))
