"""BLD-03: σκελετός ροής Κ-094 Φ1 — μόνο με ψεύτικα στάδια."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

from pagonis_bim.cli import main
from pagonis_bim.roi import Exodos, Plaisio, grapse_anafora, trexe_roi
from pagonis_bim.roi.stadia_dokimis import SEIRA, PseytikoStadio, stadia_dokimis
from pagonis_bim.roi.stadio import sha256_arxeiou


def _plaisio(tmp_path: Path) -> Plaisio:
    return Plaisio("DOKIMASTIKO", tmp_path, tmp_path / "LOGS" / "roi_test", dokimi=True)


def test_ola_ok_dimosieyetai(tmp_path):
    anafora = trexe_roi(stadia_dokimis(), _plaisio(tmp_path))
    assert anafora["katastasi"] == "ok" and anafora["dimosieythike"] is True
    assert [s["stadio"] for s in anafora["stadia"]] == list(SEIRA)
    assert anafora["stadia"][-1]["dedomena"]["perasan"] == list(SEIRA), "η έξοδος κάθε σταδίου = είσοδος του επόμενου"
    for s in anafora["stadia"]:
        (a,) = s["arxeia"]
        assert sha256_arxeiou(Path(a["diadromi"])) == a["sha256"]
        assert s["xronos_s"] >= 0


@pytest.mark.parametrize("stadio", SEIRA)
def test_apotyxia_stop_tipota_den_dimosieyetai(tmp_path, stadio):
    anafora = trexe_roi(stadia_dokimis(apotyxia_se=stadio), _plaisio(tmp_path))
    i = SEIRA.index(stadio)
    assert anafora["katastasi"] == "apotyxia" and anafora["dimosieythike"] is False
    assert [s["stadio"] for s in anafora["stadia"]] == list(SEIRA[: i + 1])
    assert anafora["den_etrexan"] == list(SEIRA[i + 1 :])
    assert not (_plaisio(tmp_path).fakelos_ektelesis / "proxeiro_selidas.json").exists()


def test_exairesi_stadiou_einai_apotyxia_oxi_katarreysi(tmp_path):
    @dataclass
    class Spaei:
        onoma: str = "spaei"

        def trexe(self, eisodos, plaisio):
            raise RuntimeError("χάλασε")

    anafora = trexe_roi([Spaei(), PseytikoStadio("meta")], _plaisio(tmp_path))
    assert anafora["stadia"][0]["katastasi"] == "apotyxia"
    assert "RuntimeError: χάλασε" in anafora["stadia"][0]["minima"]
    assert anafora["den_etrexan"] == ["meta"]


def test_mi_egkyri_exodos_einai_apotyxia(tmp_path):
    @dataclass
    class Lathos:
        onoma: str = "lathos"

        def trexe(self, eisodos, plaisio):
            return {"katastasi": "ok"}

    assert trexe_roi([Lathos()], _plaisio(tmp_path))["katastasi"] == "apotyxia"


def test_diplo_onoma_stadiou(tmp_path):
    with pytest.raises(ValueError, match="διπλό"):
        trexe_roi([PseytikoStadio("a"), PseytikoStadio("a")], _plaisio(tmp_path))


def test_agnosto_stadio_apotyxias():
    with pytest.raises(ValueError, match="άγνωστο"):
        stadia_dokimis("den_yparxei")


def test_anafora_json_md(tmp_path):
    anafora = trexe_roi(stadia_dokimis("sygkrisi"), _plaisio(tmp_path))
    p_json, p_md = grapse_anafora(anafora, tmp_path / "LOGS", "2026-12-16_000000")
    assert p_json.name == "roi_DOKIMASTIKO_2026-12-16_000000.json"
    assert json.loads(p_json.read_text(encoding="utf-8"))["dimosieythike"] is False
    md = p_md.read_text(encoding="utf-8")
    assert "**Δημοσιεύτηκε:** ΟΧΙ" in md and "| proxeiro_selidas | — δεν έτρεξε" in md
    assert Exodos("ok").arxeia == []


# ---- γραμμή εντολών ----


def test_cli_dokimi_ok(tmp_path, capsys):
    (tmp_path / "DOKIMASTIKO").mkdir()
    assert main(["roi", "--ergo", "DOKIMASTIKO", "--dokimi", "--riza", str(tmp_path)]) == 0
    anafores = list((tmp_path / "DOKIMASTIKO" / "LOGS").glob("roi_DOKIMASTIKO_*.json"))
    assert len(anafores) == 1 and "δημοσιεύτηκε: ναι" in capsys.readouterr().out


def test_cli_apotyxia_kodikos_1(tmp_path):
    (tmp_path / "DOKIMASTIKO").mkdir()
    assert main(["roi", "--ergo", "DOKIMASTIKO", "--dokimi", "--riza", str(tmp_path), "--apotyxia-se", "elegxoi"]) == 1


@pytest.mark.parametrize(
    "orismata",
    [
        ["roi", "--ergo", "DOKIMASTIKO"],  # χωρίς --dokimi: τα πραγματικά στάδια έρχονται μετά τον πιλότο
        ["roi", "--ergo", "dokimastiko", "--dokimi"],  # μόνο κεφαλαία ASCII
        ["roi", "--ergo", "ΔΟΚΙΜΑΣΤΙΚΟ", "--dokimi"],
        ["roi", "--ergo", "DEN_YPARXEI", "--dokimi"],
    ],
)
def test_cli_arnitika(tmp_path, orismata):
    (tmp_path / "DOKIMASTIKO").mkdir()
    assert main([*orismata, "--riza", str(tmp_path)]) == 2


def test_cli_se_konsola_cp1253(tmp_path):
    """Κονσόλα Windows με cp1253: το «✓» δεν κωδικοποιείται — η εντολή δεν πρέπει να καταρρέει (βρέθηκε 16/12)."""
    (tmp_path / "DOKIMASTIKO").mkdir()
    env = {**os.environ, "PYTHONIOENCODING": "cp1253", "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    for orismata in (["--help"], ["roi", "--ergo", "DOKIMASTIKO", "--dokimi", "--riza", str(tmp_path)]):
        r = subprocess.run([sys.executable, "-m", "pagonis_bim", *orismata], env=env, capture_output=True, check=False)
        assert r.returncode == 0, r.stderr.decode("cp1253", "replace")
