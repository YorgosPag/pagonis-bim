"""ΧΙΛ-01 (ADR-0011): χιλιοστά με βάση την αξία. Όλα τα δεδομένα είναι φανταστικά."""

from __future__ import annotations

import ast
import copy
import json
import re
from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.group
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.util.element as uel
import pytest
from jsonschema import Draft202012Validator

from pagonis_bim import xiliosta
from pagonis_bim.cli import main
from pagonis_bim.xiliosta import (
    PROEPILOGES,
    SIMANSI,
    apo_ifc,
    dianomi,
    diavase,
    markdown,
    megalytero_ypoloipo,
    rythmiseis,
    sxhma,
    symplirose,
    ypologise,
)

RIZA = Path(__file__).resolve().parents[1]
PARADEIGMA = RIZA / "docs" / "entoles" / "xiliosta_paradeigma.json"


@pytest.fixture
def d() -> dict[str, Any]:
    """Το παράδειγμα με ακέραια χιλιοστά· τα δεκαδικά έχουν δικά τους τεστ."""
    d = diavase(PARADEIGMA)
    d["parametroi"]["dekadika"] = {"timi": 0, "pigi": "δοκιμή"}
    return d


def _xiliosta(r: dict[str, Any], pinakas: str, dekadika: int = 0) -> dict[str, Any]:
    p = next(p for p in r["pinakes"] if p["kodikos"] == pinakas)
    assert p["athroisma"] == p["n"] == sum(Fraction(str(g["xiliosta"])) for g in p["grammes"])
    assert p["dekadika"] == dekadika
    return {g["kodikos"]: g["xiliosta"] for g in p["grammes"]}


def _katoikia(d: dict[str, Any], kodikos: str) -> dict[str, Any]:
    k: dict[str, Any] = next(k for k in d["katoikies"] if k["kodikos"] == kodikos)
    return k


def _leipoun(r: dict[str, Any]) -> set[tuple[str, str]]:
    return {(e["antikeimeno"], e["pedio"]) for e in r["evrimata"] if e["eidos"] == "leipei"}


# --- στρογγυλοποίηση ---


def _k(**vari: int) -> dict[str, Fraction]:
    return {k: Fraction(v) for k, v in vari.items()}


def test_isovathmia_ypoloipon_me_seira_kodikou() -> None:
    # τρία ίσα βάρη: 333,33 το καθένα· το χιλιοστό που λείπει πάει στον πρώτο κωδικό, όποια κι αν είναι η σειρά
    assert {k: m.teliko for k, m in megalytero_ypoloipo(_k(c=1, a=1, b=1), 1000).items()} == {
        "c": 333,
        "a": 334,
        "b": 333,
    }


def test_mia_idioktisia_pairnei_ola() -> None:
    assert megalytero_ypoloipo(_k(a=7), 1000)["a"].teliko == 1000


def test_miden_varos_pairnei_panta_miden() -> None:
    m = megalytero_ypoloipo(_k(a=0, b=1, c=1, d=1), 1000)
    assert m["a"].teliko == 0 and sum(x.teliko for x in m.values()) == 1000


@pytest.mark.parametrize(
    ("vari", "n", "minima"),
    [({}, 1000, "κανένα βάρος"), (_k(a=0), 1000, "μηδέν"), (_k(a=-1, b=2), 1000, "αρνητικό"), (_k(a=1), 0, "ακέραιος")],
)
def test_stroggylopoiisi_sfalmata(vari: dict[str, Fraction], n: int, minima: str) -> None:
    with pytest.raises(ValueError, match=minima):
        megalytero_ypoloipo(vari, n)


def test_kaneis_den_apexei_ena_xiliosto() -> None:
    vari = {f"{i:02}": Fraction(i * i + 3, 7) for i in range(41)}
    m = megalytero_ypoloipo(vari, 1000)
    assert sum(x.teliko for x in m.values()) == 1000
    assert all(abs(x.teliko - x.akrives) < 1 for x in m.values())


# --- δεκαδικά ψηφία ---


def _me_dekadika(d: dict[str, Any], dekadika: int) -> dict[str, Any]:
    d["parametroi"]["dekadika"] = {"timi": dekadika, "pigi": "δοκιμή"}
    return ypologise(d)


def test_proepilogi_xilia_me_dyo_dekadika() -> None:
    p = PROEPILOGES["dekadika"]
    assert (PROEPILOGES["n"].timi, p.timi) == (1000, 2)
    assert "πρόταση, προς έλεγχο από συμβολαιογράφο" in p.pigi
    r = ypologise(diavase(PARADEIGMA))
    assert r["ekdosi_sxhmatos"] == 3 and [x["dekadika"] for x in r["pinakes"]] == [2] * 5


@pytest.mark.parametrize("dekadika", [0, 1, 2])
@pytest.mark.parametrize("apothikes", ["xorista", "mazi"])
def test_athroisma_akrivos_xilia_me_kathe_dekadika(d: dict[str, Any], dekadika: int, apothikes: str) -> None:
    d["parametroi"]["apothikes_xiliosta"] = {"timi": apothikes, "pigi": "δοκιμή"}
    r = _me_dekadika(d, dekadika)
    monada = Fraction(1, 10**dekadika)
    for p in r["pinakes"]:
        x = {g["kodikos"]: Fraction(str(g["xiliosta"])) for g in p["grammes"]}
        assert sum(x.values()) == 1000 == p["athroisma"] and p["dekadika"] == dekadika
        for g in p["grammes"]:
            assert (x[g["kodikos"]] / monada).denominator == 1  # ποτέ περισσότερα ψηφία
            assert x[g["kodikos"]] - Fraction(str(g["akeraio"])) in (0, monada)
            assert g["akrives"] == pytest.approx(g["akeraio"] + g["ypoloipo"], abs=2e-6)
            assert isinstance(g["xiliosta"], int if dekadika == 0 else float)
        if "ana_ktirio" in p:
            assert sum(Fraction(str(v)) for v in p["ana_ktirio"].values()) == 1000
    assert sum(Fraction(str(v)) for v in r["sygkrisi_me_emvado"]["xiliosta"].values()) == 1000


def test_ta_dekadika_einai_idia_moirasia_se_mikroteri_monada(d: dict[str, Any]) -> None:
    dyo = _me_dekadika(d, 2)
    d["parametroi"]["n"] = {"timi": 100000, "pigi": "δοκιμή"}
    akeraia = _me_dekadika(d, 0)
    for a, b in zip(dyo["pinakes"], akeraia["pinakes"], strict=True):
        assert [g["xiliosta"] for g in a["grammes"]] == [g["xiliosta"] / 100 for g in b["grammes"]]


def test_mikri_apothiki_den_vgainei_miden_me_dyo_dekadika(d: dict[str, Any]) -> None:
    del d["parametroi"]["apothikes_xiliosta"]
    d["apothikes"][0]["emvado_m2"] = Decimal("0.5")
    assert _me_dekadika(d, 0)["katastasi"] == "provlima"
    r = _me_dekadika(d, 2)
    assert _xiliosta(r, "P1", 2)["ΑΠ-Α-0"] > 0 and r["katastasi"] == "protasi"


@pytest.mark.parametrize("timi", [3, -1, True, Decimal("1.5"), "2", None])
def test_dekadika_mono_0_1_2(timi: Any) -> None:
    with pytest.raises(ValueError, match=r"dekadika.*0, 1, 2"):
        rythmiseis({"dekadika": {"timi": timi, "pigi": "x"}})


def test_i_anafora_grafei_stathera_dekadika(d: dict[str, Any]) -> None:
    md = markdown(_me_dekadika(d, 2))
    assert "άθροισμα τελικών **1000,00**" in md
    p1 = md.split("## Π1")[1].split("## Π2")[0]
    grammes = [x.split(" | ") for x in p1.splitlines() if x.startswith(("| Α-", "| Β-"))]
    assert len(grammes) == 8 and all(re.fullmatch(r"\d+,\d\d \|", g[-1]) for g in grammes)
    assert "άθροισμα τελικών **1000**" in markdown(_me_dekadika(d, 0))


def test_isa_vari_me_diafora_mias_monadas_simeionontai(d: dict[str, Any]) -> None:
    a1 = _katoikia(d, "Α-1")
    for kod in ("Α-2", "Α-3"):
        k = _katoikia(d, kod)
        k.clear()
        k.update(copy.deepcopy(a1) | {"kodikos": kod})
    d["apothikes"] = []
    d["katoikies"] = [k for k in d["katoikies"] if k["kodikos"] in ("Α-1", "Α-2", "Α-3")]
    d["ktiria"], d["anelkystires"], d["dianomes"] = d["ktiria"][:1], d["anelkystires"][:1], []
    keimena = [e["keimeno"] for e in _me_dekadika(d, 2)["evrimata"] if e["pedio"] == "xiliosta"]
    assert keimena and all("0,01 διαφορά" in k and "Α-1 = 333,34, Α-2 = 333,33" in k for k in keimena)


# --- το φανταστικό παράδειγμα ---


def test_paradeigma_oloi_oi_pinakes(d: dict[str, Any]) -> None:
    r = ypologise(d)
    assert r["katastasi"] == "protasi" and r["simansi"] == SIMANSI and "ΣΥΜΒΟΛΑΙΟΓΡΑΦΟ" in SIMANSI
    p1 = {"Α-0": 176, "Α-1": 136, "Α-2": 142, "Α-3": 130, "Β-0": 55, "Β-1": 113, "Β-2": 118, "Β-3": 130}
    assert _xiliosta(r, "P1") == p1
    assert r["pinakes"][0]["ana_ktirio"] == {"Α": 584, "Β": 416}
    assert list(_xiliosta(r, "P2-Α").values()) == [301, 232, 244, 223]
    assert list(_xiliosta(r, "P2-Β").values()) == [132, 271, 284, 313]
    assert list(_xiliosta(r, "P3-Α").values()) == [117, 291, 320, 272]
    assert list(_xiliosta(r, "P3-Β").values()) == [57, 286, 314, 343]
    assert list(r["sygkrisi_me_emvado"]["xiliosta"].values()) == [186, 140, 140, 109, 77, 116, 116, 116]


def test_paradeigma_endiameses_times(d: dict[str, Any]) -> None:
    r = ypologise(d)
    a0 = r["katoikies"][0]
    assert (a0["k_mesos"], a0["anoixtoi_isodynamo_m2"], a0["w0"]) == (0.95, 8.0, 121.6)
    assert [e["ginomeno"] for e in a0["epipeda"]] == [54.0, 60.0]
    assert [k["w0"] for k in r["katoikies"]] == [121.6, 93.75, 98.4375, 90.09, 37.8, 78.0, 81.9, 90.09]
    a1 = r["pinakes"][0]["grammes"][1]
    assert a1["akrives"] == pytest.approx(135.483, abs=5e-4) and a1["akeraio"] == 135  # παίρνει το χιλιοστό που λείπει


def test_exairesi_apo_ton_anelkystira(d: dict[str, Any]) -> None:
    for kod in ("Α-0", "Β-0"):
        _katoikia(d, kod)["exairesi_anelkystira"] = {"logos": "δεν τον χρησιμοποιεί"}
    r = ypologise(d)
    assert list(_xiliosta(r, "P3-Α").values()) == [0, 330, 362, 308]
    assert list(_xiliosta(r, "P3-Β").values()) == [0, 303, 333, 364]
    assert _xiliosta(r, "P1")["Α-0"] == 176  # η συνιδιοκτησία δεν αλλάζει
    assert "εξαίρεση: δεν τον χρησιμοποιεί" in markdown(r)


def test_oloi_exairoyntai_einai_provlima(d: dict[str, Any]) -> None:
    for k in d["katoikies"]:
        k["exairesi_anelkystira"] = {"logos": "x"}
    r = ypologise(d)
    assert r["katastasi"] == "provlima" and any("κανείς δεν πληρώνει" in e["keimeno"] for e in r["evrimata"])


# --- αποθήκες ---


def test_apothikes_me_dika_tous_xiliosta_einai_i_proepilogi(d: dict[str, Any]) -> None:
    del d["parametroi"]["apothikes_xiliosta"]
    r = ypologise(d)
    x = _xiliosta(r, "P1")
    assert len(x) == 16 and x["ΑΠ-Α-0"] >= 1
    gr = {g["kodikos"]: g for g in r["pinakes"][0]["grammes"]}
    assert gr["ΑΠ-Α-1"]["demeni_me"] == "Α-1" and gr["ΑΠ-Α-1"]["varos"] == 0.975 and gr["Α-1"]["w_apothikon"] == 0
    assert "ΑΠ-Α-0" in _xiliosta(r, "P2-Α") and "ΑΠ-Α-0" not in _xiliosta(r, "P3-Α")


def test_apothiki_allou_ktiriou_einai_sfalma(d: dict[str, Any]) -> None:
    d["apothikes"][0]["katoikia"] = "Β-1"
    with pytest.raises(ValueError, match="επιτρέπεται μόνο κατοικία του ίδιου κτιρίου"):
        ypologise(d)


def test_apothiki_me_miden_xiliosta_den_pernaei_siopila(d: dict[str, Any]) -> None:
    del d["parametroi"]["apothikes_xiliosta"]
    d["apothikes"][0]["emvado_m2"] = Decimal("0.5")
    r = ypologise(d)
    assert _xiliosta(r, "P1")["ΑΠ-Α-0"] == 0 and r["katastasi"] == "provlima"
    d["parametroi"]["n"] = {"timi": 10000, "pigi": "δοκιμή"}
    assert _xiliosta(ypologise(d), "P1")["ΑΠ-Α-0"] >= 1


def test_syntelestis_apothikis_ana_prosvasi(d: dict[str, Any]) -> None:
    d["ktiria"][0]["se"] = Decimal("1.2")
    for a, prosvasi in zip(d["apothikes"], ("esoteriki", "akalyptos", "dromos"), strict=False):
        a["prosvasi"] = prosvasi
    assert [a["k_apothikis"] for a in ypologise(d)["apothikes"][:3]] == [0.15, 0.24, 0.3]


def test_apothiki_ektos_ypogeiou_thelei_dikon_tis_syntelesti(d: dict[str, Any]) -> None:
    d["apothikes"][0]["orofos"] = 0
    assert ("ΑΠ-Α-0", "k_apothikis") in _leipoun(ypologise(d))
    d["apothikes"][0]["k_apothikis"] = {"timi": Decimal("0.3"), "pigi": "δοκιμή"}
    assert ypologise(d)["apothikes"][0]["w"] == 2.4


def test_dianomi_me_elaxisto_opos_to_paradeigma(d: dict[str, Any]) -> None:
    w0 = {k["kodikos"]: Fraction(str(k["w0"])) for k in ypologise(d)["katoikies"] if k["kodikos"] != "Α-0"}
    s = dianomi(w0, Fraction(42), Fraction(5))
    assert [round(float(x), 1) for x in s.values()] == [6.5, 6.8, 6.3, 5.0, 5.4, 5.7, 6.3]
    assert sum(s.values()) == 42


def test_dianomi_sfalmata() -> None:
    with pytest.raises(ValueError, match="δεν φτάνουν"):
        dianomi(_k(a=1, b=1), Fraction(11), Fraction(6))
    with pytest.raises(ValueError, match="καμία κατοικία"):
        dianomi({}, Fraction(11), Fraction(6))
    with pytest.raises(ValueError, match="θετική αξία"):
        dianomi(_k(a=0, b=1), Fraction(20), Fraction(6))
    assert dianomi(_k(a=1, b=5), Fraction(12), Fraction(6)) == _k(a=6, b=6)  # φτάνουν ακριβώς


def test_o_stoxos_vgainei_kai_xoris_sxediasmenes_apothikes(d: dict[str, Any]) -> None:
    d["apothikes"][1]["emvado_m2"] = None
    r = ypologise(d)
    assert r["katastasi"] == "ellipes" and ("ΑΠ-Α-1", "emvado_m2") in _leipoun(r)
    g = r["dianomes_apothikon"][0]["grammes"][0]
    assert g["stoxos_m2"] == pytest.approx(6.51, abs=0.005) and g["sxediou_m2"] is None and g["apoklisi_m2"] is None


def test_dianomi_pou_den_xoraei_einai_provlima(d: dict[str, Any]) -> None:
    d["dianomes"][0]["emvado_m2"] = 10
    assert ypologise(d)["katastasi"] == "provlima"


# --- θέσεις στάθμευσης ---


def _thesi(katoikia: str | None, emvado: Any = Decimal("12.5"), **alla: Any) -> dict[str, Any]:
    return {
        "kodikos": f"Θ-{katoikia}",
        "eidos": "pyloti",
        "katoikia": katoikia,
        "oximata": 1,
        "emvado_m2": emvado,
    } | alla


def test_thesi_metra_mono_otan_den_exoun_oles(d: dict[str, Any]) -> None:
    d["theseis"] = [_thesi(k["kodikos"]) for k in d["katoikies"]]
    r = ypologise(d)
    assert not r["thesi_metra"]["metroun"] and _xiliosta(r, "P1")["Α-0"] == 176
    del d["theseis"][0]  # η Α-0 μένει χωρίς θέση
    r = ypologise(d)
    assert r["thesi_metra"]["metroun"] and r["thesi_metra"]["katoikies_xoris_thesi"] == ["Α-0"]
    gr = {g["kodikos"]: g for g in r["pinakes"][0]["grammes"]}
    assert gr["Α-0"]["w_theseon"] == 0 and gr["Α-1"]["w_theseon"] == 1.875  # 12,5 · 0,15
    assert gr["Α-0"]["xiliosta"] < 176
    d["parametroi"]["thesi_metra"] = {"timi": "pote", "pigi": "δοκιμή"}
    assert _xiliosta(ypologise(d), "P1")["Α-0"] == 176


def test_dipli_thesi_den_einai_isodynami(d: dict[str, Any]) -> None:
    d["theseis"] = [_thesi(k["kodikos"]) for k in d["katoikies"]]
    d["theseis"][0] |= {"oximata": 2, "emvado_m2": 25}
    r = ypologise(d)
    assert r["thesi_metra"]["metroun"] and r["pinakes"][0]["grammes"][0]["w_theseon"] == 3.75


def test_thesi_xoris_emvado_i_oximata_leipei(d: dict[str, Any]) -> None:
    d["theseis"] = [_thesi("Α-1", None), _thesi("Α-2", oximata=None), _thesi(None, None)]
    assert _leipoun(ypologise(d)) == {("Θ-Α-1", "emvado_m2"), ("Θ-Α-2", "oximata")}  # η κοινόχρηστη δεν χρειάζεται


# --- ό,τι λείπει ---


@pytest.mark.parametrize("pedio", ["ktirio", "prosopsi", "hmiypaithrioi_m2", "exostes_m2", "epipeda"])
def test_pedio_katoikias_pou_leipei(d: dict[str, Any], pedio: str) -> None:
    del _katoikia(d, "Α-1")[pedio]
    r = ypologise(d)
    assert r["katastasi"] == "ellipes" and ("Α-1", pedio) in _leipoun(r)
    assert r["pinakes"] == [] and r["sygkrisi_me_emvado"] is None and r["katoikies"][1]["w0"] is None
    assert "ΕΛΛΙΠΕΣ" in markdown(r)


def test_mikto_emvado_kai_se_pou_leipoun(d: dict[str, Any]) -> None:
    _katoikia(d, "Α-0")["epipeda"][1]["kleisto_m2"] = None
    d["ktiria"][1]["se"] = None
    r = ypologise(d)
    assert _leipoun(r) == {("Α-0", "kleisto_m2"), ("Β", "se")}
    assert r["katoikies"][0]["epipeda"][1]["kleisto_m2"] is None and r["katoikies"][0]["kleisto_m2"] is None


def test_mezoneta_xoris_orofo_anelkystira(d: dict[str, Any]) -> None:
    del _katoikia(d, "Α-0")["orofos_anelkystira"]
    assert _leipoun(ypologise(d)) == {("Α-0", "orofos_anelkystira")}


def test_ypogeio_ston_anelkystira_thelei_dikon_tou_syntelesti(d: dict[str, Any]) -> None:
    k = _katoikia(d, "Α-1")
    k["epipeda"][0]["orofos"] = -1
    assert _leipoun(ypologise(d)) == {("Α-1", "k_anelkystira")}
    k["k_anelkystira"] = {"timi": Decimal("0.5"), "pigi": "δοκιμή"}
    assert ypologise(d)["katastasi"] == "protasi"


def test_kathara_emvada_vgazoun_mono_prosorino(d: dict[str, Any]) -> None:
    d["vasi_emvadou"] = "katharo"
    r = ypologise(d)
    assert r["katastasi"] == "prosorino" and "ΠΡΟΣΩΡΙΝΟ" in markdown(r)


# --- λάθος είσοδος ---


def _arxeio(tmp_path: Path, d: Any) -> Path:
    p = tmp_path / "eisodos.json"
    p.write_text(json.dumps(d, ensure_ascii=False, default=float), encoding="utf-8")
    return p


@pytest.mark.parametrize("pedio", ["theseis", "apothikes", "anelkystires", "dianomes", "vasi_emvadou"])
def test_lista_pou_leipei_einai_sfalma(d: dict[str, Any], tmp_path: Path, pedio: str) -> None:
    del d[pedio]
    with pytest.raises(ValueError, match=pedio):
        diavase(_arxeio(tmp_path, d))


def test_mideniko_emvado_i_syntelestis_einai_sfalma(d: dict[str, Any], tmp_path: Path) -> None:
    miden = copy.deepcopy(d)
    miden["katoikies"][0]["epipeda"][0]["kleisto_m2"] = 0
    with pytest.raises(ValueError, match="kleisto_m2"):
        diavase(_arxeio(tmp_path, miden))
    d["parametroi"]["k_megethous"] = {"timi": 0, "pigi": "x"}
    with pytest.raises(ValueError, match="k_megethous"):
        ypologise(d)


def test_kakos_arithmos_kai_diplo_kleidi(tmp_path: Path) -> None:
    p = tmp_path / "x.json"
    p.write_text('{"a": NaN}', encoding="utf-8")
    with pytest.raises(ValueError, match="NaN"):
        diavase(p)
    p.write_text('{"a": 1, "a": 2}', encoding="utf-8")
    with pytest.raises(ValueError, match="διπλό κλειδί"):
        diavase(p)


@pytest.mark.parametrize(
    ("allagi", "minima"),
    [
        (lambda d: d["katoikies"].append(copy.deepcopy(d["katoikies"][0])), "διπλός κωδικός"),
        (lambda d: d["ktiria"].append(d["ktiria"][0]), "διπλός κωδικός: κτίριο"),
        (lambda d: d["apothikes"][0].update(katoikia="Χ"), "άγνωστη κατοικία"),
        (lambda d: d["katoikies"][0].update(ktirio="Χ"), "άγνωστο κτίριο"),
        (lambda d: d["katoikies"][0].update(orofos_anelkystira=5), "δεν είναι όροφος"),
        (lambda d: d["katoikies"][0]["epipeda"][1].update(orofos=0), "δύο φορές"),
        (lambda d: d["theseis"].append(_thesi("ΑΠ-Α-0")), "899/2020"),
        (lambda d: d["theseis"].append(_thesi("Χ")), "άγνωστη κατοικία"),
        (lambda d: d["dianomes"][0]["exairountai"].append("Β-1"), "άλλο κτίριο"),
        (lambda d: d["dianomes"][0]["exairountai"].append("Χ"), "στις εξαιρέσεις"),
        (lambda d: d["katoikies"].clear(), "άγνωστη κατοικία"),
    ],
)
def test_lathos_anafores(d: dict[str, Any], allagi: Any, minima: str) -> None:
    allagi(d)
    with pytest.raises(ValueError, match=minima):
        ypologise(d)


def test_exairesi_mazi_me_syntelesti_anelkystira_einai_sfalma(d: dict[str, Any]) -> None:
    _katoikia(d, "Α-1").update(
        exairesi_anelkystira={"logos": "x"}, k_anelkystira={"timi": Decimal("1.5"), "pigi": "δοκιμή"}
    )
    with pytest.raises(ValueError, match=r"«Α-1».*εξαίρεση από τον ανελκυστήρα και συντελεστής"):
        ypologise(d)


@pytest.mark.parametrize("se", ["0.1", "0.99", "0"])
def test_se_kato_apo_ti_monada_einai_sfalma(d: dict[str, Any], tmp_path: Path, se: str) -> None:
    d["ktiria"][0]["se"] = Decimal(se)
    with pytest.raises(ValueError, match=r"ktiria\[0\]\.se"):
        diavase(_arxeio(tmp_path, d))
    d["ktiria"][0]["se"] = 1
    diavase(_arxeio(tmp_path, d))


@pytest.mark.parametrize("arithmos", ["1e999", "-1e999", "1e999999999", "1e-999999999", "1" + "0" * 400])
def test_arithmos_ektos_orion_dinei_exodo_2(tmp_path: Path, capsys: pytest.CaptureFixture[str], arithmos: str) -> None:
    keimeno = PARADEIGMA.read_text(encoding="utf-8")
    assert '"exostes_m2": 15' in keimeno
    p = tmp_path / "x.json"
    p.write_text(keimeno.replace('"exostes_m2": 15', f'"exostes_m2": {arithmos}', 1), encoding="utf-8")
    assert main(["xiliosta", str(p)]) == 2
    assert "αριθμός εκτός ορίων" in capsys.readouterr().err


def test_ginomeno_ektos_orion_dinei_exodo_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    keimeno = PARADEIGMA.read_text(encoding="utf-8")
    p = tmp_path / "x.json"
    p.write_text(
        keimeno.replace('"kleisto_m2": 90', '"kleisto_m2": 1e300').replace(
            '"exostes_m2": 15', '"exostes_m2": 15, "k_poiotitas": {"timi": 1e300, "pigi": "x"}'
        ),
        encoding="utf-8",
    )
    assert main(["xiliosta", str(p)]) == 2
    assert "εκτός ορίων" in capsys.readouterr().err


@pytest.mark.parametrize("omoios", ["A-1", "α-1", "Α\u20131", "\u0410-1"])  # λατινικό A, πεζό, παύλα –, κυριλλικό А
def test_kodikoi_pou_moiazoun_einai_diploi(d: dict[str, Any], omoios: str) -> None:
    k = copy.deepcopy(_katoikia(d, "Α-1"))
    k["kodikos"] = omoios
    d["katoikies"].append(k)
    with pytest.raises(ValueError, match=r"διπλός κωδικός: ιδιοκτησία ή θέση .*μοιάζουν"):
        ypologise(d)


def test_isogeio_ston_anelkystira_xoris_dilosi_gia_vato_doma(d: dict[str, Any]) -> None:
    def evrimata() -> set[str]:
        r = ypologise(d)
        assert r["katastasi"] == "protasi"
        return {e["antikeimeno"] for e in r["evrimata"] if "βατό" in e["keimeno"]}

    assert evrimata() == {"Α-0", "Β-0"}
    _katoikia(d, "Α-0")["exairesi_anelkystira"] = {"logos": "δεν τον χρησιμοποιεί"}
    assert evrimata() == {"Β-0"}
    d["parametroi"]["k_anelkystira_isogeio"] = {"timi": Decimal("0.30"), "pigi": "βατό δώμα"}
    assert evrimata() == set()


def test_xoris_kamia_katoikia(d: dict[str, Any]) -> None:
    for lista in ("katoikies", "apothikes", "dianomes"):
        d[lista] = []
    with pytest.raises(ValueError, match="καμία κατοικία"):
        ypologise(d)


# --- παράμετροι ---


def test_kathe_parametros_exei_pigi_kai_egkyri_timi() -> None:
    Draft202012Validator.check_schema(sxhma())
    for onoma, p in PROEPILOGES.items():
        assert p.pigi.strip() and p.perigrafi.strip(), onoma
        assert p.elegxos(p.timi) is None, onoma


@pytest.mark.parametrize(
    ("allagi", "minima"),
    [
        ({"agnosti": {"timi": 1, "pigi": "x"}}, "άγνωστη παράμετρος"),
        ({"k_exosti": {"timi": 1, "pigi": " "}}, "λείπει η πηγή"),
        ({"k_exosti": {"timi": -1, "pigi": "x"}}, "≥ 0"),
        ({"n": {"timi": 0, "pigi": "x"}}, "ακέραιο"),
        ({"thesi_metra": {"timi": "isos", "pigi": "x"}}, "επιτρέπεται μόνο"),
        ({"k_prosopsis": {"timi": {"enas_dromos": 1}, "pigi": "x"}}, "ακριβώς τα κλειδιά"),
        ({"k_orofou": {"timi": 1, "pigi": "x"}}, "κατώτερος ΣΕ"),
        ({"k_orofou": {"timi": {"α": {}}, "pigi": "x"}}, "αριθμοί"),
        ({"k_orofou": {"timi": {"1": {}}, "pigi": "x"}}, "ξεκινούν από 0"),
        ({"k_orofou": {"timi": {"0": {}}, "pigi": "x"}}, "ακριβώς τα κλειδιά"),
    ],
)
def test_kakes_allages_parametron(allagi: dict[str, Any], minima: str) -> None:
    with pytest.raises(ValueError, match=minima):
        rythmiseis(allagi)


@pytest.mark.parametrize(
    ("se", "isogeio", "protos"),
    [("1.49", 0.9, 1.0), ("1.5", 1.2, 1.1), ("3", 1.25, 1.15), ("5", 1.3, 1.2), ("9", 1.3, 1.2)],
)
def test_klimaka_orofou_ana_se(d: dict[str, Any], se: str, isogeio: float, protos: float) -> None:
    d["ktiria"][0]["se"] = Decimal(se)
    assert [e["k_orofou"] for e in ypologise(d)["katoikies"][0]["epipeda"]] == [isogeio, protos]


def test_psiloteroi_orofoi_kai_dikoi_syntelestes(d: dict[str, Any]) -> None:
    k = _katoikia(d, "Α-1")
    k["epipeda"][0]["orofos"] = 9
    assert ypologise(d)["katoikies"][1]["k_mesos"] == 1.25
    k["epipeda"][0]["k_orofou"] = {"timi": Decimal("0.4"), "pigi": "βοηθητική σοφίτα"}
    k["k_poiotitas"] = {"timi": Decimal("1.1"), "pigi": "θέα"}
    a1 = ypologise(d)["katoikies"][1]
    assert a1["epipeda"][0]["k_orofou_pigi"] == "βοηθητική σοφίτα" and a1["w0"] == pytest.approx(41.25)


def test_kanenas_kryfos_arithmos_ston_ypologismo() -> None:
    """Συντελεστές μόνο στο parametroi.py: αλλού επιτρέπονται 0, 1, 10, τα ψηφία εμφάνισης και η έκδοση σχήματος."""
    fakelos = Path(xiliosta.__file__).parent
    for onoma in ("ypologismos.py", "stroggylopoiisi.py", "eisodos.py"):
        dentro = ast.parse(
            re.sub(r"^(?:PSIFIA|EKDOSI_SXHMATOS) = \d+", "", (fakelos / onoma).read_text(encoding="utf-8"), flags=re.M)
        )
        arithmoi = {
            k.value
            for k in ast.walk(dentro)
            if isinstance(k, ast.Constant) and isinstance(k.value, (int, float)) and not isinstance(k.value, bool)
        }
        assert arithmoi <= {0, 1, 10}, onoma  # 10: σφάλματα σχήματος που τυπώνονται, βάση των δεκαδικών


# --- IFC ---


Xoros = tuple[str, str | None, float | None, float | None]  # όροφος, ObjectType, GrossFloorArea, NetFloorArea
XOROI: tuple[Xoros, ...] = (("00", None, 60.0, None), ("01", None, 60.0, None), ("01", "ΗΜΙΥΠΑΙΘΡΙΟΣ", 10.0, None))


def _ifc(diadromi: Path, xoroi_: Sequence[Xoros] = XOROI, akinita: dict[str, list[int]] | None = None) -> Path:
    """Κτίριο «Α», όροφοι «00» και «01». Ακίνητο «Α-0» με όλους τους χώρους, ή `akinita`: όνομα → θέσεις χώρων."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="ΔΟΚΙΜΗ")
    ifcopenshell.api.unit.assign_unit(f)
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="Α")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    xoroi = []
    for orofos, eidos, mikto, katharo in xoroi_:
        st = next((s for s in f.by_type("IfcBuildingStorey") if s.Name == orofos), None)
        if st is None:
            st = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=orofos)
            ifcopenshell.api.aggregate.assign_object(f, products=[st], relating_object=ktirio)
        x = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Α-0")
        x.ObjectType = eidos
        q = ifcopenshell.api.pset.add_qto(f, product=x, name="Qto_SpaceBaseQuantities")
        posotites: dict[str, Any] = {"GrossFloorArea": mikto, "NetFloorArea": katharo}
        posotites = {k: v for k, v in posotites.items() if v is not None}
        ifcopenshell.api.pset.edit_qto(f, qto=q, properties=posotites)
        ifcopenshell.api.aggregate.assign_object(f, products=[x], relating_object=st)
        xoroi.append(x)
    for onoma, theseis in (akinita or {"Α-0": list(range(len(xoroi)))}).items():
        z = ifcopenshell.api.root.create_entity(f, ifc_class="IfcZone", name=onoma)
        z.ObjectType = "AKINITO"
        ifcopenshell.api.group.assign_group(f, products=[xoroi[i] for i in theseis], group=z)
    f.write(str(diadromi))
    return diadromi


@pytest.fixture
def d_ifc(d: dict[str, Any]) -> dict[str, Any]:
    """Το παράδειγμα χωρίς τα εμβαδά της Α-0: έρχονται από το IFC."""
    d["ktiria"][0]["orofoi_ifc"] = {"00": 0, "01": 1}
    d["ifc"] = {"mikto_apo_gross": {"pigi": "φανταστικός έλεγχος"}}
    a0 = _katoikia(d, "Α-0")
    for pedio in ("ktirio", "epipeda", "hmiypaithrioi_m2"):
        del a0[pedio]
    return d


def test_ifc_symplironei_oti_leipei(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    d2, evrimata = symplirose(d_ifc, [_ifc(tmp_path / "a.ifc")])
    r = ypologise(d2, evrimata)
    assert r["katastasi"] == "protasi" and _xiliosta(r, "P1")["Α-0"] == 176
    assert sum(e["pedio"] == "ifc" for e in evrimata) == 7  # οι άλλες επτά είναι μόνο στο JSON
    assert "epipeda" not in _katoikia(d_ifc, "Α-0")  # η είσοδος δεν αλλάζει


def test_ifc_gross_den_einai_mikto_xoris_dilosi(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    ifc = _ifc(tmp_path / "a.ifc", [(o, e, m2, m2) for o, e, m2, _ in XOROI])
    r = ypologise(*symplirose(d_ifc, [ifc]))  # δηλωμένο, αλλά ίσο με το καθαρό
    assert r["katastasi"] == "ellipes" and any("ίσο με το NetFloorArea" in e["keimeno"] for e in r["evrimata"])
    del d_ifc["ifc"]
    r = ypologise(*symplirose(d_ifc, [ifc]))
    assert ("Α-0", "kleisto_m2") in _leipoun(r) and any("δεν έχει δηλωθεί" in e["keimeno"] for e in r["evrimata"])
    d_ifc["vasi_emvadou"] = "katharo"
    assert ypologise(*symplirose(d_ifc, [ifc]))["katastasi"] == "prosorino"


def test_ifc_agnosto_eidos_xorou_kai_orofos(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    ifc = _ifc(tmp_path / "a.ifc", [*XOROI, ("01", "ΣΚΑΛΑ", 5.0, None)])
    r = ypologise(*symplirose(d_ifc, [ifc]))
    assert _leipoun(r) == {("Α-0", "ifc.eidi_xoron")}
    d_ifc["ifc"]["eidi_xoron"] = {"ΣΚΑΛΑ": "den_metra"}
    assert ypologise(*symplirose(d_ifc, [ifc]))["katastasi"] == "protasi"
    del d_ifc["ktiria"][0]["orofoi_ifc"]["01"]
    assert ("Α-0", "orofoi_ifc") in _leipoun(ypologise(*symplirose(d_ifc, [ifc])))


@pytest.mark.parametrize(
    ("allagi", "minima"),
    [
        (lambda k: k.update(hmiypaithrioi_m2=11), "hmiypaithrioi_m2: 11 τ.μ. στο JSON"),
        (lambda k: k.update(ktirio="Β"), "ktirio: Β στο JSON"),
        (lambda k: k.update(epipeda=[{"orofos": 0, "kleisto_m2": 61}, {"orofos": 1}]), "όροφος 0: 61"),
        (lambda k: k.update(epipeda=[{"orofos": 2}]), "άλλοι όροφοι"),
    ],
)
def test_json_kai_ifc_pou_diafonoun(d_ifc: dict[str, Any], tmp_path: Path, allagi: Any, minima: str) -> None:
    allagi(_katoikia(d_ifc, "Α-0"))
    with pytest.raises(ValueError, match=minima):
        symplirose(d_ifc, [_ifc(tmp_path / "a.ifc")])


def test_ifc_idio_akinito_dyo_fores_i_agnosto_ktirio(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    ifc = _ifc(tmp_path / "a.ifc")
    with pytest.raises(ValueError, match="σε δύο αρχεία"):
        symplirose(d_ifc, [ifc, ifc])
    d_ifc["ktiria"][0]["onoma_ifc"] = "ΑΛΛΟ"
    with pytest.raises(ValueError, match="δεν αντιστοιχεί σε κτίριο"):
        symplirose(d_ifc, [ifc])


def test_ifc_nea_katoikia_mpainei_ellipis(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    d_ifc["katoikies"] = [k for k in d_ifc["katoikies"] if k["kodikos"] != "Α-0"]
    r = ypologise(*symplirose(d_ifc, [_ifc(tmp_path / "a.ifc")]))
    assert {("Α-0", "prosopsi"), ("Α-0", "exostes_m2")} <= _leipoun(r)


@pytest.mark.parametrize(
    "xoroi",
    [
        [*XOROI, ("00", None, -20.0, None)],  # το άθροισμα του ορόφου μένει θετικό
        [("00", None, -60.0, None), *XOROI[1:]],
        [*XOROI[:2], ("01", "ΗΜΙΥΠΑΙΘΡΙΟΣ", -10.0, None)],
        [("00", None, 0.0, None), *XOROI[1:]],
        [("00", None, 0.0, None), ("01", None, 0.0, None), XOROI[2]],  # ήταν ZeroDivisionError
        [("00", None, 0.00001, None), *XOROI[1:]],  # μηδέν μετά τη στρογγυλοποίηση
        [("00", None, 60.0, -55.0), *XOROI[1:]],  # άκυρο το εμβαδόν που δεν χρησιμοποιείται
    ],
)
def test_ifc_emvado_miden_i_arnitiko_einai_sfalma(d_ifc: dict[str, Any], tmp_path: Path, xoroi: list[Xoros]) -> None:
    with pytest.raises(ValueError, match="θέλει πεπερασμένο αριθμό > 0"):
        symplirose(d_ifc, [_ifc(tmp_path / "a.ifc", xoroi)])


@pytest.mark.parametrize("timi", [float("inf"), float("nan")])
def test_ifc_emvado_mi_peperasmeno_einai_sfalma(
    d_ifc: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, timi: float
) -> None:
    ifc = _ifc(tmp_path / "a.ifc")
    monkeypatch.setattr(uel, "get_psets", lambda *a, **k: {"Qto_SpaceBaseQuantities": {"GrossFloorArea": timi}})
    with pytest.raises(ValueError, match="θέλει πεπερασμένο αριθμό > 0"):
        symplirose(d_ifc, [ifc])


def test_nea_epikyrosi_meta_ti_symplirosi(
    d_ifc: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ακόμη κι αν ξεφύγει κάτι από την ανάγνωση του IFC, το σχήμα ισχύει και για τις συμπληρωμένες τιμές."""
    miden = apo_ifc._Emvado(Decimal(0))
    akyro = {"Α-0": {"kodikos": "Α-0", "ktirio": "Α", "epipeda": [{"orofos": 0, "kleisto_m2": miden}]}}
    monkeypatch.setattr(apo_ifc, "_diavase", lambda *a: (akyro, [], []))
    with pytest.raises(ValueError, match=r"μετά τη συμπλήρωση από το IFC.*kleisto_m2"):
        symplirose(d_ifc, [tmp_path / "a.ifc"])


def test_ifc_mikto_mikrotero_apo_to_katharo_einai_sfalma(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    ifc = _ifc(tmp_path / "a.ifc", [("00", None, 60.0, 75.0), *XOROI[1:]])
    with pytest.raises(ValueError, match="μικρότερο από το NetFloorArea"):
        symplirose(d_ifc, [ifc])


def test_ifc_mikto_prepei_na_xepernaei_to_katharo_me_anochi(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    for i, katharo in enumerate((60.00000001, 60.0001, 59.995)):  # ίσα, με σφάλμα στρογγυλοποίησης
        ifc = _ifc(tmp_path / f"{i}.ifc", [("00", None, 60.0, katharo), *XOROI[1:]])
        r = ypologise(*symplirose(d_ifc, [ifc]))
        assert r["katastasi"] == "ellipes" and r["pinakes"] == [], katharo
    ifc = _ifc(tmp_path / "ok.ifc", [("00", None, 60.0, 59.0), *XOROI[1:]])
    assert ypologise(*symplirose(d_ifc, [ifc]))["katastasi"] == "protasi"
    d_ifc["parametroi"]["anochi_mikto_katharo"] = {"timi": 2, "pigi": "δοκιμή"}
    assert ypologise(*symplirose(d_ifc, [ifc]))["katastasi"] == "ellipes"


def test_ifc_idios_xoros_se_dyo_akinita_einai_sfalma(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    for pedio in ("ktirio", "epipeda"):
        del _katoikia(d_ifc, "Α-1")[pedio]
    ena = _ifc(tmp_path / "a.ifc", akinita={"Α-0": [0, 1, 2], "Α-1": [1]})
    with pytest.raises(ValueError, match="ανήκει σε δύο ακίνητα, «Α-0» και «Α-1»"):
        symplirose(d_ifc, [ena])
    # το ίδιο όταν τα δύο ακίνητα είναι σε χωριστά αρχεία: ίδιο GlobalId
    for arxeio, onoma in (("b.ifc", "Α-1"), ("c.ifc", "Α-0")):
        f = ifcopenshell.file.from_string(ena.read_text(encoding="utf-8"))
        for z in f.by_type("IfcZone"):
            if z.Name == onoma:
                z.ObjectType = None  # δεν είναι πια ακίνητο
        f.write(str(tmp_path / arxeio))
    with pytest.raises(ValueError, match="ανήκει σε δύο ακίνητα"):
        symplirose(d_ifc, [tmp_path / "b.ifc", tmp_path / "c.ifc"])


def test_ifc_koinos_xoros_pou_den_metra_epitrepetai(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    d_ifc["ifc"]["eidi_xoron"] = {"ΣΚΑΛΑ": "den_metra"}
    xoroi = [*XOROI, ("01", None, 90.0, None), ("01", "ΣΚΑΛΑ", 5.0, None)]
    ifc = _ifc(tmp_path / "a.ifc", xoroi, {"Α-0": [0, 1, 2, 4], "Α-1": [3, 4]})
    r = ypologise(*symplirose(d_ifc, [ifc]))
    assert r["katastasi"] == "protasi" and _xiliosta(r, "P1")["Α-0"] == 176


def _me_json(d_ifc: dict[str, Any], ana_orofo: str, vasi: str = "mikto", **anoixta: Any) -> dict[str, Any]:
    """Η Α-0 με όλα τα εμβαδά γραμμένα και στο JSON."""
    d_ifc["vasi_emvadou"] = vasi
    epipeda = [{"orofos": o, "kleisto_m2": Decimal(ana_orofo)} for o in (0, 1)]
    _katoikia(d_ifc, "Α-0").update({"epipeda": epipeda, "hmiypaithrioi_m2": 10} | anoixta)
    return d_ifc


def _orofoi(mikto: float | None, katharo: float | None) -> list[Xoros]:
    return [("00", None, mikto, katharo), ("01", None, mikto, katharo), XOROI[2]]


def _evrimata(r: dict[str, Any], eidos: str) -> str:
    return " | ".join(e["keimeno"] for e in r["evrimata"] if e["antikeimeno"] == "Α-0" and e["eidos"] == eidos)


@pytest.mark.parametrize(
    ("vasi", "json_m2", "mikto", "katharo", "apotelesma"),
    [
        ("mikto", "60", 75.0, 75.0, "κάτω από"),
        ("mikto", "60", None, 75.0, "κάτω από"),
        ("mikto", "60", 60.0, 60.0, "ellipes"),
        ("mikto", "60", None, 60.0, "ellipes"),
        ("mikto", "60", 59.0, 59.0, "protasi"),  # μεγαλύτερο από το καθαρό: δεκτό, αλλά φαίνεται
        ("mikto", "60", None, None, "protasi"),
        ("katharo", "60", 50.0, None, "πάνω από"),
        ("katharo", "60", 60.0, None, "ellipes"),  # το μικτό γραμμένο ως καθαρό
        ("katharo", "60", 70.0, None, "prosorino"),
        ("katharo", "60", None, None, "prosorino"),
    ],
)
def test_json_den_parakamptei_siopila_to_ifc(
    d_ifc: dict[str, Any],
    tmp_path: Path,
    vasi: str,
    json_m2: str,
    mikto: float | None,
    katharo: float | None,
    apotelesma: str,
) -> None:
    d = _me_json(d_ifc, json_m2, vasi)
    ifc = _ifc(tmp_path / "a.ifc", _orofoi(mikto, katharo))
    if apotelesma.endswith("από"):
        with pytest.raises(ValueError, match=f"«Α-0», όροφος 0: 60 τ.μ. στο JSON, {apotelesma}"):
            symplirose(d, [ifc])
        return
    r = ypologise(*symplirose(d, [ifc]))
    assert r["katastasi"] == apotelesma
    keimeno = _evrimata(r, "leipei" if apotelesma == "ellipes" else "proeidopoiisi")
    assert "όροφος 0" in keimeno and "όροφος 1" in keimeno


def test_json_kato_apo_adiloto_gross_einai_sfalma(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    """Μικτό ή καθαρό, ένα GrossFloorArea 75 δεν χωρά σε μικτό 60. Ίσο με αυτό είναι δεκτό, με σημείωση."""
    d = _me_json(d_ifc, "60", hmiypaithrioi_m2=10)
    del d["ifc"]
    with pytest.raises(ValueError, match="κάτω από"):
        symplirose(d, [_ifc(tmp_path / "a.ifc", _orofoi(75.0, None))])
    r = ypologise(*symplirose(d, [_ifc(tmp_path / "b.ifc", _orofoi(60.0, 55.0))]))
    assert r["katastasi"] == "protasi" and "δεν έχει δηλωθεί" in _evrimata(r, "proeidopoiisi")


def test_json_orofos_me_ena_xoro_xoris_emvado(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    """Ο ένας χώρος του ορόφου έχει εμβαδόν, ο άλλος όχι: το JSON δεν μπορεί να καλύπτει μόνο τον πρώτο."""
    xoroi: list[Xoros] = [*XOROI, ("00", None, None, None)]
    ifc = _ifc(tmp_path / "a.ifc", xoroi)
    d = _me_json(d_ifc, "60")
    assert ypologise(*symplirose(d, [ifc]))["katastasi"] == "ellipes"
    _katoikia(d, "Α-0")["epipeda"][0]["kleisto_m2"] = Decimal(59)
    with pytest.raises(ValueError, match="κάτω από"):
        symplirose(d, [ifc])
    _katoikia(d, "Α-0")["epipeda"][0]["kleisto_m2"] = Decimal(66)
    assert ypologise(*symplirose(d, [ifc]))["katastasi"] == "protasi"


@pytest.mark.parametrize(("eidos", "pedio"), [("ΗΜΙΥΠΑΙΘΡΙΟΣ", "hmiypaithrioi_m2"), ("ΕΞΩΣΤΗΣ", "exostes_m2")])
def test_json_anoixtou_xorou_den_parakamptei_to_ifc(
    d_ifc: dict[str, Any], tmp_path: Path, eidos: str, pedio: str
) -> None:
    a0 = _katoikia(_me_json(d_ifc, "60"), "Α-0")
    periptoseis = [(10, None, 12.0, "κάτω από"), (12, None, 12.0, "ellipes"), (0, None, None, "ellipes")]
    for i, (json_m2, mikto, katharo, perimeno) in enumerate(periptoseis):
        a0[pedio] = json_m2
        ifc = _ifc(tmp_path / f"{i}.ifc", [*XOROI[:2], ("01", eidos, mikto, katharo)])
        if perimeno == "ellipes":
            r = ypologise(*symplirose(d_ifc, [ifc]))
            assert r["katastasi"] == "ellipes" and pedio in _evrimata(r, "leipei")
        else:
            with pytest.raises(ValueError, match=f"{pedio}: {json_m2} τ.μ. στο JSON, κάτω από"):
                symplirose(d_ifc, [ifc])


@pytest.mark.parametrize(("eidos", "pedio"), [("ΗΜΙΥΠΑΙΘΡΙΟΣ", "hmiypaithrioi_m2"), ("ΕΞΩΣΤΗΣ", "exostes_m2")])
def test_anoixtos_xoros_me_iso_mikto_kai_katharo(d_ifc: dict[str, Any], tmp_path: Path, eidos: str, pedio: str) -> None:
    """Χωρίς τοίχους Net = Gross είναι κανονικό: δεκτό μόνο με δήλωση mikto_apo_gross, και πάντα με «Προσοχή»."""
    a0 = _katoikia(_me_json(d_ifc, "60", hmiypaithrioi_m2=0, exostes_m2=0), "Α-0")
    ifc = _ifc(tmp_path / "a.ifc", [*XOROI[:2], ("01", eidos, 12.0, 12.0)])
    for json_m2 in (12, None):  # και όταν η τιμή έρχεται μόνο από το IFC
        a0[pedio] = json_m2
        r = ypologise(*symplirose(d_ifc, [ifc]))
        assert r["katastasi"] == "protasi" and r["katoikies"][0][pedio] == 12
        assert f"{pedio}: 12.0 τ.μ. με GrossFloorArea ίσο με το NetFloorArea" in _evrimata(r, "proeidopoiisi")
    a0[pedio] = 11  # κάτω από το Net: σφάλμα, και με τη δήλωση
    with pytest.raises(ValueError, match=f"{pedio}: 11 τ.μ. στο JSON, 12.0 στο IFC"):
        symplirose(d_ifc, [ifc])
    a0[pedio] = 12
    del d_ifc["ifc"]
    r = ypologise(*symplirose(d_ifc, [_ifc(tmp_path / "b.ifc", [("01", eidos, 12.0, 12.0)])]))
    assert r["katastasi"] == "ellipes" and pedio in _evrimata(r, "leipei")  # χωρίς δήλωση όπως πριν


def test_timi_mono_sto_json_fainetai_stin_anafora(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    d = _me_json(d_ifc, "60", ktirio="Α")
    ifc = _ifc(tmp_path / "a.ifc", XOROI, {"Α-0": [2]})  # το ακίνητο έχει μόνο τον ημιυπαίθριο
    r = ypologise(*symplirose(d, [ifc]))
    sxolia = {e["pedio"] for e in r["evrimata"] if e["antikeimeno"] == "Α-0" and "μόνο στο JSON" in e["keimeno"]}
    assert sxolia == {"epipeda", "exostes_m2"} and "μόνο στο JSON" in markdown(r)


def test_dilosi_eidous_pou_allazei_to_ifc_fainetai(d_ifc: dict[str, Any], tmp_path: Path) -> None:
    d = _me_json(d_ifc, "60")
    d["ifc"]["eidi_xoron"] = {"ΗΜΙΥΠΑΙΘΡΙΟΣ": "den_metra"}
    r = ypologise(*symplirose(d, [_ifc(tmp_path / "a.ifc")]))
    assert "«ΗΜΙΥΠΑΙΘΡΙΟΣ» δεν μετρά" in _evrimata(r, "proeidopoiisi")
    d["ifc"]["eidi_xoron"] = {"ΗΜΙΥΠΑΙΘΡΙΟΣ": "exostis"}
    r = ypologise(*symplirose(d, [_ifc(tmp_path / "b.ifc", XOROI[:2])]))
    assert any("αντί για hmiypaithrios" in e["keimeno"] for e in r["evrimata"])


# --- εντολή ---


def test_entoli_grafei_json_kai_anafora(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    js, md = tmp_path / "r.json", tmp_path / "r.md"
    assert main(["xiliosta", str(PARADEIGMA), "--json", str(js), "--anafora", str(md)]) == 0
    r = json.loads(js.read_text(encoding="utf-8"))
    assert (
        r["pinakes"][0]["athroisma"] == 1000 and r["pinakes"][0]["dekadika"] == 2 and len(r["piges"][0]["sha256"]) == 64
    )
    assert SIMANSI in md.read_text(encoding="utf-8") and SIMANSI in capsys.readouterr().out
    assert main(["xiliosta", str(PARADEIGMA), "--json", str(js)]) == 2  # ποτέ πάνω σε υπάρχον
    assert "υπάρχει ήδη" in capsys.readouterr().err


def test_entoli_me_ifc_kai_ellipi(d_ifc: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ifc(tmp_path / "a.ifc")
    assert main(["xiliosta", str(_arxeio(tmp_path, d_ifc)), "--ifc", str(ifc)]) == 0
    del d_ifc["ifc"]
    assert main(["xiliosta", str(_arxeio(tmp_path, d_ifc)), "--ifc", str(ifc)]) == 1
    assert "ΕΛΛΙΠΕΣ" in capsys.readouterr().out


def test_entoli_sfalmata(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["xiliosta", str(tmp_path / "den_yparxei.json")]) == 2
    assert main(["xiliosta", str(PARADEIGMA), "--json", str(tmp_path / "public" / "r.json")]) == 2
    idio = str(tmp_path / "r")
    assert main(["xiliosta", str(PARADEIGMA), "--json", idio, "--anafora", idio]) == 2
    err = capsys.readouterr().err
    assert "δεν βρέθηκε" in err and "public" in err and "ίδιο αρχείο" in err


def test_i_tekmiriosi_exei_kathe_parametro() -> None:
    keimeno = (RIZA / "docs" / "entoles" / "xiliosta.md").read_text(encoding="utf-8")
    assert [k for k in PROEPILOGES if f"`{k}`" not in keimeno] == []


@pytest.mark.parametrize(
    ("onoma", "arthro", "fek"),
    [
        ("k_orofou", "άρθρο 3 παρ. 4", ("B-549-1994", "B-6326-2024")),
        ("k_prosopsis", "άρθρο 3 παρ. 3", ("B-549-1994", "B-6326-2024")),
        ("k_apothikis_esoteriki", "άρθρο 6 παρ. 4 ε΄", ("B-549-1994", "B-6326-2024")),
        ("k_apothikis_akalyptos_epi_se", "άρθρο 6 παρ. 4 γ΄", ("B-549-1994", "B-6326-2024")),
        ("k_apothikis_dromos_epi_se", "άρθρο 6 παρ. 4 β΄", ("B-549-1994", "B-6326-2024")),
        ("k_thesis_pyloti", "άρθρο 7 παρ. 4 γ΄", ("B-549-1994", "B-6326-2024")),
        ("k_thesis_akalyptos", "άρθρο 7 παρ. 4 β΄", ("B-549-1994", "B-6326-2024")),
        ("k_anelkystira_isogeio", "άρθρο 4 παρ. Δ΄", ("B-1296-1977",)),
        ("k_anelkystira_protos", "άρθρο 4 παρ. Δ΄", ("B-1296-1977",)),
        ("k_anelkystira_vima", "άρθρο 4 παρ. Δ΄", ("B-1296-1977",)),
    ],
)
def test_kathe_timi_nomou_parapempei_se_arthro_kai_exei_tekmirio(onoma: str, arthro: str, fek: tuple[str, ...]) -> None:
    pigi = PROEPILOGES[onoma].pigi
    assert arthro in pigi
    assert "σελ." not in pigi
    for f in fek:
        eggrafi = json.loads((RIZA / "mitroo" / "piges" / f"FEK-{f}.json").read_text(encoding="utf-8"))
        assert f"ΦΕΚ Β {eggrafi['praxi_isxyos']['fek']['arithmos']}" in pigi


def test_times_nomou_opos_sta_fek() -> None:
    """Οι τιμές όπως διαβάστηκαν στα ΦΕΚ Β 549/1994, Β 6326/2024 και Β 1296/1977 (#575)."""
    pinakas = {se: [str(v) for v in grammi.values()] for se, grammi in PROEPILOGES["k_orofou"].timi.items()}
    assert pinakas == {
        "0": ["0.60", "0.90", "1.00", "1.05", "1.10", "1.15", "1.20", "1.25"],
        "1.5": ["0.60", "1.20", "1.10", "1.05", "1.10", "1.15", "1.20", "1.25"],
        "3": ["0.60", "1.25", "1.15", "1.10", "1.10", "1.15", "1.20", "1.25"],
        "5": ["0.60", "1.30", "1.20", "1.15", "1.15", "1.15", "1.20", "1.25"],
    }
    assert [str(v) for v in PROEPILOGES["k_prosopsis"].timi.values()] == ["1.00", "1.05", "0.80", "0.80"]
    monadikes = {
        "k_apothikis_esoteriki": "0.15",
        "k_apothikis_akalyptos_epi_se": "0.20",
        "k_apothikis_dromos_epi_se": "0.25",
        "k_thesis_pyloti": "0.15",
        "k_thesis_akalyptos": "0.10",
        "k_anelkystira_isogeio": "0.30",
        "k_anelkystira_protos": "1.00",
        "k_anelkystira_vima": "0.10",
    }
    assert {k: str(PROEPILOGES[k].timi) for k in monadikes} == monadikes
