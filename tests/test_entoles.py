"""Μητρώο εντολών CLI (ΕΝΤ-01): ανακάλυψη, έλεγχοι σχήματος και σύνδεση με το κύριο parser."""

from __future__ import annotations

import argparse
import sys
import types
from pathlib import Path

import pytest

from pagonis_bim import entoles
from pagonis_bim.cli import kataskevi_parser
from pagonis_bim.entoles import fortose, onomata_modules, prosthese


def test_anakalypsi_vriskei_tis_entoles() -> None:
    assert {"toixoi", "sygkrisi"} <= set(onomata_modules())
    assert onomata_modules() == sorted(onomata_modules())


def test_kathe_entoli_exei_ta_tessera_pedia() -> None:
    for e in fortose():
        assert e.ONOMA and e.PERIGRAFI
        assert callable(e.parser) and callable(e.trexe)
        assert Path(__file__).resolve().parents[1].joinpath("docs", "entoles", f"{e.ONOMA}.md").is_file(), e.ONOMA


def test_to_kyrio_parser_dinei_to_trexe_tis_entolis() -> None:
    a = kataskevi_parser().parse_args(["toixoi", "a.ifc", "b.ifc"])
    assert a.synartisi.__module__ == "pagonis_bim.entoles.toixoi"


def test_prosthese_dinei_to_trexe_stin_synartisi() -> None:
    ap = argparse.ArgumentParser()
    prosthese(ap.add_subparsers(dest="entoli"))
    assert ap.parse_args(["sygkrisi", "p", "n", "e"]).synartisi.__module__ == "pagonis_bim.entoles.sygkrisi"


def test_elleipon_pedio_i_diplotypo_onoma(monkeypatch: pytest.MonkeyPatch) -> None:
    kako = types.ModuleType("pagonis_bim.entoles.kako")
    kako.ONOMA = "kako"  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pagonis_bim.entoles.kako", kako)
    monkeypatch.setattr(entoles, "onomata_modules", lambda: ["kako"])
    with pytest.raises(ValueError, match="λείπει το PERIGRAFI"):
        fortose()

    idio = types.ModuleType("pagonis_bim.entoles.idio")
    idio.ONOMA, idio.PERIGRAFI = "toixoi", "x"  # type: ignore[attr-defined]
    idio.parser = idio.trexe = lambda *a: 0  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pagonis_bim.entoles.idio", idio)
    monkeypatch.setitem(sys.modules, "pagonis_bim.entoles.toixoi", idio)
    monkeypatch.setattr(entoles, "onomata_modules", lambda: ["toixoi", "idio"])
    with pytest.raises(ValueError, match="ορίζεται και στο"):
        fortose()
