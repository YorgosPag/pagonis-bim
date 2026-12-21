"""ΕΝΤ-01: κάθε εντολή = μία μονάδα με ONOMA, PERIGRAFI, parser, trexe και σελίδα docs/entoles."""

from __future__ import annotations

import argparse
from pathlib import Path

from pagonis_bim.cli import kataskevi_parser
from pagonis_bim.entoles import monades

DOCS = Path(__file__).resolve().parents[1] / "docs" / "entoles"


def test_symvasi_monadas() -> None:
    ms = monades()
    assert len(ms) >= 28
    for m in ms:
        assert m.__name__.rsplit(".", 1)[1] == m.ONOMA.replace("-", "_")
        assert m.PERIGRAFI
        assert callable(m.parser) and callable(m.trexe)


def test_kathe_entoli_kai_selida_docs() -> None:
    ap = kataskevi_parser()
    sub = next(x for x in ap._actions if isinstance(x, argparse._SubParsersAction))
    onomata = {m.ONOMA for m in monades()}
    assert onomata <= set(sub.choices)
    assert {"mitroo", "kanonas"} <= set(sub.choices)
    assert {p.stem for p in DOCS.glob("*.md")} == onomata
