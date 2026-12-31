"""Το μοίρασμα των δοκιμών σε υπολογιστές (ADR-0039): καμία δεν χάνεται, καμία δεν τρέχει δύο φορές."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from conftest import meros_apo_keimeno, sto_meros

RIZA = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("plithos", [0, 1, 2, 3, 7, 3932])
@pytest.mark.parametrize("n", [1, 2, 3, 5])
def test_kathe_dokimi_se_akrivos_ena_meros(plithos, n):
    ola = list(range(plithos))
    meri = [sto_meros(ola, i, n) for i in range(1, n + 1)]
    assert sorted(x for m in meri for x in m) == ola
    assert max(map(len, meri)) - min(map(len, meri)) <= 1


@pytest.mark.parametrize("lathos", ["", "0/3", "4/3", "3", "1/0", "a/3", "1/3/3", "-1/3"])
def test_lathos_meros_einai_sfalma(lathos):
    with pytest.raises(pytest.UsageError):
        meros_apo_keimeno(lathos)


def _syllogi(*orismata: str) -> list[str]:
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/test_ci_asfaleia.py", *orismata],
        cwd=RIZA,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    return [g for g in r.stdout.splitlines() if "::" in g]


def test_to_pytest_moirazei_pragmatika():
    ola = _syllogi()
    meri = [_syllogi("--meros", f"{i}/3") for i in (1, 2, 3)]
    assert all(meri) and sorted(x for m in meri for x in m) == sorted(ola)
