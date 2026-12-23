"""Κανόνες ανά τύπο δωματίου (ΜΕΛ-ΟΛΑ φάση 2, Refs YorgosPag/pagonis-elegxoi#454)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pagonis_bim.meleti import kanones


def test_proepiloges_exoun_pigi() -> None:
    kan = kanones.diavase()
    assert kanones.timi(kan, "genika", "elaxisto_platos_diadromhs_cm") == 70.0
    assert {"ΚΟΥΖΙΝΑ", "ΥΠΝΟΔΩΜΑΤΙΟ", "ΚΥΚΛΟΦΟΡΙΑ", "ΛΟΥΤΡΟ/WC"} <= set(kan["typoi"])


def test_oi_typoi_tairiazoun_me_tis_katigories() -> None:
    from pagonis_bim.meleti import paragogi

    katigories = set(paragogi.parametroi()["katigories"])
    assert set(kanones.diavase()["typoi"]) <= katigories


def test_arxeio_ergou_allazei_mia_timi(tmp_path: Path) -> None:
    f = tmp_path / "k.json"
    f.write_text(
        json.dumps({"genika": {"elaxisto_platos_diadromhs_cm": {"timi": 90.0, "pigi": "δοκιμή"}}}),
        encoding="utf-8",
    )
    kan = kanones.diavase(f)
    assert kanones.timi(kan, "genika", "elaxisto_platos_diadromhs_cm") == 90.0
    assert kanones.timi(kan, "genika", "anoxi_epikalypsis_cm2") == 5.0


def test_xwris_pigi_sfalma(tmp_path: Path) -> None:
    f = tmp_path / "k.json"
    f.write_text(json.dumps({"genika": {"x": {"timi": 1, "pigi": ""}}}), encoding="utf-8")
    with pytest.raises(kanones.SfalmaKanonon, match=r"genika\.x"):
        kanones.diavase(f)


def test_epiplo_xwris_pigi_sfalma() -> None:
    kan = kanones.diavase()
    kan["typoi"]["ΛΟΥΤΡΟ/WC"]["epipla"].append({"n": "ΜΠΑΝΙΕΡΑ"})
    kan["typoi"]["ΛΟΥΤΡΟ/WC"]["epipla"].append({"platos": 1})
    with pytest.raises(kanones.SfalmaKanonon, match="ΜΠΑΝΙΕΡΑ: χωρίς πηγή"):
        kanones.elegxe(kan)
    del kan["typoi"]
    with pytest.raises(kanones.SfalmaKanonon, match="typoi"):
        kanones.elegxe(kan)


def test_hm_kai_krisimes() -> None:
    kan = kanones.diavase()
    assert kanones.timi(kan, "hm", "ypsh", "diakoptis") == 105
    assert kanones.timi(kan, "krisimes_apostaseis", "krevati_ntoulapa") == 90
    assert kanones.timi(kan, "hm", "ydravlika_ypsh")["ΛΕΚΑΝΗ"] == [22, 100]
