import pytest

from pagonis_bim.moufes.totee import elaxisti_klisi_pct, psi, qr_l_s, totee, vrochoptosi_l_s_ha


def test_kathe_timi_exei_pigi_me_selida():
    for k, v in totee().items():
        if isinstance(v, dict):
            assert "ΤΟΤΕΕ 2412/86 §" in v["pigi"] and "σελ." in v["pigi"], k


def test_qr_typos():
    assert qr_l_s(1.0, 100.0) == pytest.approx(3.0)
    assert qr_l_s(0.8, 250.0, 400.0) == pytest.approx(8.0)


def test_psi_kai_oria():
    assert psi("orofi_klisi_kato_apo_15_moires") == 0.8
    assert vrochoptosi_l_s_ha() == 300.0
    with pytest.raises(ValueError):
        vrochoptosi_l_s_ha(250.0)
    with pytest.raises(KeyError):
        psi("αγνωστο")
    with pytest.raises(ValueError):
        qr_l_s(1.5, 10.0)


def test_klisi_pinaka_6():
    assert elaxisti_klisi_pct(150) == 1.0
    with pytest.raises(KeyError):
        elaxisti_klisi_pct(200)
