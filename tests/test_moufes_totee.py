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


def test_pinakas_19():
    from pagonis_bim.moufes.totee import elaxisti_ed_mm

    assert elaxisti_ed_mm(qr_l_s(1.0, 233.0, 300.0), "1:100") == 118  # γραμμή 233 m² στα 300 l/s·ha: Qr 7,0
    assert elaxisti_ed_mm(0.7, "1:50") == 50
    assert elaxisti_ed_mm(4.5, "1:100") == 100
    assert elaxisti_ed_mm(4.6, "1:100") == 118
    assert elaxisti_ed_mm(118.0, "1:50") == 300
    with pytest.raises(ValueError):
        elaxisti_ed_mm(120.0, "1:50")
    # στήλες 1–5: m² = Qr·10000/r· δείγμα: 7867 m² στα 150 l/s·ha
    assert qr_l_s(1.0, 7867.0, 150.0) == pytest.approx(118.0, abs=0.05)


def test_pinakas_19_synepeia_me_pinaka_22():
    # Qr επιτρεπόμενη ≈ 0,8 × Q πίνακα 22 (πληρότητα 100 %) για 1:100 στα DN100/150/200
    t = totee()["pinakas_19"]["timi"]["1:100"]
    for ed, q22 in (("100", 5.6), ("150", 16.5), ("200", 35.4)):
        assert t[ed] == pytest.approx(0.8 * q22, rel=0.02)
