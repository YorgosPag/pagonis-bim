"""Οι δοκιμές με σήμανση `blender` χρειάζονται το πραγματικό Blender: παραλείπονται όπου δεν υπάρχει (π.χ. CI)."""

from __future__ import annotations

import pytest

from pagonis_bim.blender.runner import vres_blender


def pytest_collection_modifyitems(config, items):
    if vres_blender().is_file():
        return
    paraleipsi = pytest.mark.skip(reason=f"δεν υπάρχει Blender στο {vres_blender()}")
    for item in items:
        if "blender" in item.keywords:
            item.add_marker(paraleipsi)
