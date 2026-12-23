"""Έλεγχος σύνταξης όλων των tools/*.ps1 με τον parser της PowerShell (ΕΝΤ-ΑΥΤΟ-02-ΔΙΟΡΘ, Refs #340).

Πιάνει σφάλματα όπως backtick πριν από το κλείσιμο διπλών εισαγωγικών, που η Windows PowerShell 5.1
απορρίπτει ως όλο το αρχείο. Παραλείπεται αν δεν υπάρχει pwsh / powershell.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parent.parent / "tools"
PS1 = sorted(TOOLS.glob("*.ps1"))
EXE = shutil.which("pwsh") or shutil.which("powershell")

SCRIPT = (
    "$err = $null; $tok = $null;"
    "[void][System.Management.Automation.Language.Parser]::ParseFile($env:PS1_ARXEIO, [ref]$tok, [ref]$err);"
    "if ($err) { $err | ForEach-Object { '{0}:{1} {2}' -f $_.Extent.StartLineNumber, $_.ErrorId, $_.Message }; exit 1 }"
)


def test_yparxoun_arxeia_ps1() -> None:
    assert PS1


@pytest.mark.skipif(EXE is None, reason="δεν υπάρχει pwsh / powershell")
@pytest.mark.parametrize("arxeio", PS1, ids=lambda p: p.name)
def test_syntaxi_ps1(arxeio: Path) -> None:
    assert EXE is not None
    r = subprocess.run(
        [EXE, "-NoProfile", "-NonInteractive", "-Command", SCRIPT],
        env={**os.environ, "PS1_ARXEIO": str(arxeio)},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, f"{arxeio.name}: {r.stdout}{r.stderr}"
