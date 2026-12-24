"""#393 βήμα 4: οι κλάδοι σφάλματος του ``_meshopt`` (``fora/glb.py``), χωρίς το πραγματικό meshoptimizer."""

from __future__ import annotations

import importlib
import types
from typing import Any

import pytest

from pagonis_bim.fora import glb

_EXT = {"buffer": 0, "byteOffset": 0, "byteLength": 4, "byteStride": 4, "count": 1, "mode": "ATTRIBUTES"}


def _psevdo(monkeypatch: pytest.MonkeyPatch, modulo: Any) -> None:
    """Το ``importlib.import_module("meshoptimizer")`` επιστρέφει ``modulo`` ή σηκώνει ModuleNotFoundError."""
    pragmatiko = importlib.import_module

    def import_module(onoma: str, *a: Any, **k: Any) -> Any:
        if onoma != "meshoptimizer":
            return pragmatiko(onoma, *a, **k)
        if modulo is None:
            raise ModuleNotFoundError("No module named 'meshoptimizer'", name="meshoptimizer")
        return modulo

    monkeypatch.setattr(glb.importlib, "import_module", import_module)


def test_buffer_ektos_bin() -> None:
    with pytest.raises(ValueError, match="δεν είναι στο BIN"):
        glb._meshopt({**_EXT, "buffer": 1}, b"\0" * 4)


def test_leipei_to_meshoptimizer(monkeypatch: pytest.MonkeyPatch) -> None:
    _psevdo(monkeypatch, None)
    with pytest.raises(ValueError, match="χρειάζεται το meshoptimizer") as e:
        glb._meshopt(_EXT, b"\0" * 4)
    assert isinstance(e.value.__cause__, ModuleNotFoundError)


def test_agnosto_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    _psevdo(monkeypatch, types.SimpleNamespace())
    with pytest.raises(ValueError, match="δεν υποστηρίζεται mode INDICES"):
        glb._meshopt({**_EXT, "mode": "INDICES"}, b"\0" * 4)
