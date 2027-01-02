"""Κοινά όλων των δοκιμών.

- Οι δοκιμές με σήμανση `blender` χρειάζονται το πραγματικό Blender: παραλείπονται όπου δεν υπάρχει (π.χ. CI).
- `--meros i/n` (ADR-0039): τρέχει μόνο το i-οστό από n μέρη των δοκιμών, για να μοιράζονται σε υπολογιστές στο CI.
"""

from __future__ import annotations

import re

import pytest

from pagonis_bim.blender.runner import vres_blender


def meros_apo_keimeno(keimeno: str) -> tuple[int, int]:
    """«2/3» → (2, 3)· οτιδήποτε άλλο είναι σφάλμα, ποτέ σιωπηλά «όλα» ή «τίποτα»."""
    m = re.fullmatch(r"([1-9]\d*)/([1-9]\d*)", keimeno)
    if not m or int(m.group(1)) > int(m.group(2)):
        raise pytest.UsageError(f"--meros {keimeno!r}: θέλει i/n με 1 ≤ i ≤ n, π.χ. 2/3")
    return int(m.group(1)), int(m.group(2))


def sto_meros(items, i: int, n: int):
    """Κάθε n-οστή δοκιμή με τη σειρά συλλογής: κάθε δοκιμή ανήκει σε ακριβώς ένα μέρος."""
    return items[i - 1 :: n]


def pytest_addoption(parser):
    parser.addoption("--meros", default=None, metavar="i/n", help="μόνο το i-οστό από n μέρη των δοκιμών (ADR-0039)")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--meros"):
        i, n = meros_apo_keimeno(config.getoption("--meros"))
        kratountai = sto_meros(items, i, n)
        ektos = [t for k, t in enumerate(items) if k % n != i - 1]
        config.hook.pytest_deselected(items=ektos)
        items[:] = kratountai
    if vres_blender().is_file():
        return
    paraleipsi = pytest.mark.skip(reason=f"δεν υπάρχει Blender στο {vres_blender()}")
    for item in items:
        if "blender" in item.keywords:
            item.add_marker(paraleipsi)
