"""ΠΗΓ-01 φάση 3: λήψη εγγράφου + πράξης ισχύος (χωρίς δίκτυο· λήψη και Wayback ως συναρτήσεις)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from tests.test_pigi import FEK, KEIMENO

from pagonis_bim import pigi
from pagonis_bim.cli import main
from pagonis_bim.pigi import lipsi as pl

POTE = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
URL_K = "https://web.tee.gr/totee-2412.pdf"
URL_F = "https://search.et.gr/fek/123.pdf"
SNAP = "https://web.archive.org/web/20261221120000/"
META = {
    "kwdikos": "TOTEE-2412-86",
    "titlos": "ΤΟΤΕΕ 2412/86 (δοκιμή)",
    "foreas": "ΤΕΕ",
    "ekdosi": "1986",
    "egkrisi_lipsis": {"apo": "Γιώργος", "anafora": "#87"},
}
PRAXI = {"url": URL_F, "fek": {"arithmos": "123", "teuxos": "Β", "imerominia": "1986-05-01"}}


def _lipsi(url: str) -> bytes | None:
    return {URL_K: KEIMENO, URL_F: FEK}.get(url)


def _wayback_ok(url: str) -> tuple[str | None, str | None]:
    return SNAP + url, None


def _kalese(tmp_path: Path, wayback: Any = _wayback_ok, praxi: Any = PRAXI, url: str = URL_K) -> tuple[Path, list[str]]:
    return pl.lipsi_eggrafis(
        meta=dict(META),
        url_keimenou=url,
        praxi=praxi,
        fakelos_eggrafon=tmp_path / "piges",
        fakelos_antigrafon=tmp_path / "dedomena",
        lipsi=_lipsi,
        wayback=wayback,
        pote=POTE,
    )


def test_egkyri_eggrafi_kai_antigrafa(tmp_path: Path) -> None:
    eggrafi, minymata = _kalese(tmp_path)
    e = json.loads(eggrafi.read_text(encoding="utf-8"))
    assert minymata == [] and pigi.epikyrosi(e) == []
    assert e["keimeno"]["sha256"] == pigi.sha256(KEIMENO)
    assert e["keimeno"]["wayback"] == {"url": SNAP + URL_K}
    assert (tmp_path / "dedomena" / "piges/TOTEE-2412-86/keimeno.pdf").read_bytes() == KEIMENO
    assert (tmp_path / "dedomena" / "piges/TOTEE-2412-86/fek.pdf").read_bytes() == FEK


def test_wayback_apotyxia_ginetai_sfalma_kai_minyma(tmp_path: Path) -> None:
    eggrafi, minymata = _kalese(tmp_path, wayback=lambda _u: (None, "Save Page Now: HTTP 429"))
    e = json.loads(eggrafi.read_text(encoding="utf-8"))
    assert e["keimeno"]["wayback"] == {"sfalma": "Save Page Now: HTTP 429"}
    assert len(minymata) == 2 and "HTTP 429" in minymata[0]


def test_den_fek(tmp_path: Path) -> None:
    praxi = {"den_fek": "δεν δημοσιεύθηκε σε ΦΕΚ", "pou_vrethike": "web.tee.gr"}
    eggrafi, _ = _kalese(tmp_path, praxi=praxi)
    assert "den_fek" in json.loads(eggrafi.read_text(encoding="utf-8"))["praxi_isxyos"]
    assert not (tmp_path / "dedomena" / "piges/TOTEE-2412-86/fek.pdf").exists()


def test_mi_egkekrimeni_pigi_den_grafei_tipota(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"example\.com"):
        _kalese(tmp_path, url="https://example.com/x.pdf")
    assert not (tmp_path / "piges").exists() and not (tmp_path / "dedomena").exists()


def test_apotyxia_lipsis_fek_den_grafei_tipota(tmp_path: Path) -> None:
    praxi = {**PRAXI, "url": "https://search.et.gr/den-yparxei.pdf"}
    with pytest.raises(ValueError, match="η λήψη απέτυχε"):
        _kalese(tmp_path, praxi=praxi)
    assert not (tmp_path / "dedomena").exists()


def test_yparxousa_eggrafi_den_antikathistatai(tmp_path: Path) -> None:
    _kalese(tmp_path)
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        _kalese(tmp_path)


def test_epektasi_xoris_katalixi() -> None:
    assert pl._epektasi("https://web.tee.gr/a/b") == ".bin"
    assert pl._epektasi("https://web.tee.gr/a/b.PDF?x=1") == ".pdf"


def test_entoli_pigi_orismata(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kodikos = main(
        ["pigi", URL_K, "--kwdikos", "X-1", "--titlos", "t", "--foreas", "f", "--egkrisi-apo", "a",
         "--egkrisi-anafora", "b", "--antigrafa", str(tmp_path), "--fakelos", str(tmp_path / "p"), "--fek-url", URL_F]
    )  # fmt: skip
    assert kodikos == 2 and "τέσσερα --fek-*" in capsys.readouterr().err


def test_entoli_pigi_diktyo_mi_egkekrimeno(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kodikos = main(
        ["pigi", "https://example.com/x.pdf", "--kwdikos", "X-1", "--titlos", "t", "--foreas", "f",
         "--egkrisi-apo", "a", "--egkrisi-anafora", "b", "--antigrafa", str(tmp_path),
         "--fakelos", str(tmp_path / "p"), "--den-fek-pou", "x"]
    )  # fmt: skip
    assert kodikos == 2 and "example.com" in capsys.readouterr().err
