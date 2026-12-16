"""Έλεγχος CI: κανένα αρχείο μοντέλου στο git (BLD-03 / §4).

Ελέγχει τα αρχεία που παρακολουθεί το git (`git ls-files`), όχι τον δίσκο: ό,τι αγνοεί το .gitignore δεν μετρά.
Κωδικός εξόδου 1 αν βρεθεί έστω ένα.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterable
from pathlib import PurePosixPath

APAGOREYMENES = frozenset({".ifc", ".ifczip", ".blend", ".blend1", ".c4d", ".glb", ".gltf", ".bin", ".dwg", ".dxf"})


def apagoreymena(arxeia: Iterable[str]) -> list[str]:
    """Τα αρχεία με απαγορευμένη κατάληξη (πεζά/κεφαλαία αδιάφορα)."""
    return sorted(a for a in arxeia if PurePosixPath(a).suffix.lower() in APAGOREYMENES)


def main() -> int:
    for roi in (sys.stdout, sys.stderr):  # κονσόλα Windows (cp1253): «✓ ✗» γίνονται «?», όχι κατάρρευση
        if hasattr(roi, "reconfigure"):
            roi.reconfigure(errors="replace")
    exodos = subprocess.run(["git", "ls-files", "-z"], check=True, capture_output=True).stdout
    arxeia = [a for a in exodos.decode("utf-8").split("\0") if a]
    lathi = apagoreymena(arxeia)
    for a in lathi:
        print(f"::error file={a}::αρχείο μοντέλου στο git ({PurePosixPath(a).suffix})")
    if lathi:
        print(f"✗ {len(lathi)} αρχεία μοντέλου στο git — τα μοντέλα ζουν στο C:\\PAGONIS_BIM, όχι εδώ")
        return 1
    print(f"✓ {len(arxeia)} αρχεία, κανένα αρχείο μοντέλου")
    return 0


if __name__ == "__main__":
    sys.exit(main())
