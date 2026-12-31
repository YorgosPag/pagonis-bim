"""Κατάσταση έκδοσης (ADR-0033): μόνο φανταστικά μοντέλα, δύο διαφορετικά έργα."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.cli import main
from pagonis_bim.katastasi import (
    ARXEIO,
    EGKEKRIMENI,
    KLEIDI,
    KOINI,
    SE_ERGASIA,
    diavase_kanones,
    eikona,
    eisagogi,
    elegxos,
    monon_prosthiki,
    prosthese,
)

KANONES = {
    "egkrinoun": ["Μηχανικός Χ"],
    "sovara": [
        {"kodikos": "domisi", "titlos": "υπέρβαση δόμησης", "vasi": "άρθρο 1 φανταστικού νόμου"},
        {"kodikos": "layer", "titlos": "στοιχείο χωρίς layer", "vasi": "δικός μας κανόνας"},
    ],
}
KENO: dict[str, Any] = {"_PERIGRAFH": "φανταστικό", "MONTELA": [{"kodikos": "ΣΠΙΤΙ"}, {"kodikos": "ΑΠΟΘΗΚΗ"}]}


def _sha(x: str) -> str:
    return hashlib.sha256(x.encode()).hexdigest()


def _sovara(ekdosi: str, domisi: int | None = 0, layer: int | None = 0) -> dict[str, Any]:
    elegxoi = [{"kodikos": "domisi", "lathi": domisi}, {"kodikos": "layer", "lathi": layer}]
    return {"ifc_sha256": _sha(ekdosi), "elegxoi": elegxoi}


def test_elegxos_me_alla_montela() -> None:
    m = _bale(KENO, "a", KOINI, 1)
    s = _sovara("a")
    s["elegxoi"][0]["mazi"] = [_sha("b1")]
    # χωρίς τα άλλα μοντέλα, ή με νεότερη έκδοσή τους, ο έλεγχος δεν ισχύει
    for mazi in ([], [_sha("b2")], [_sha("b1"), _sha("c")]):
        with pytest.raises(ValueError, match="υπέρβαση δόμησης: δεν ελέγχθηκε μαζί με αυτά τα άλλα μοντέλα"):
            _bale(m, "a", EGKEKRIMENI, 2, sovara=s, mazi=mazi)
    g = _bale(m, "a", EGKEKRIMENI, 2, sovara=s, mazi=[_sha("b1")])[KLEIDI][-1]
    assert (g["katastasi"], g["mazi"]) == (EGKEKRIMENI, [_sha("b1")])
    # έλεγχος που μέτρησε μόνο αυτό το κτίριο, ενώ υπάρχει και άλλο
    s["elegxoi"][0]["mazi"] = []
    with pytest.raises(ValueError, match="δεν ελέγχθηκε"):
        _bale(m, "a", EGKEKRIMENI, 2, sovara=s, mazi=[_sha("b1")])


def _bale(
    m: dict[str, Any], ekdosi: str, katastasi: str, ora: int, montelo: str = "ΣΠΙΤΙ", **alla: Any
) -> dict[str, Any]:
    k: dict[str, Any] = {
        "apo": "Μηχανικός Χ",
        "logos": "δοκιμή",
        "pote": f"2030-01-01T{ora:02}:00",
        "anatheorisi": ekdosi,
    }
    if katastasi == EGKEKRIMENI:
        k |= {"kanones": diavase_kanones(KANONES), "sovara": _sovara(ekdosi)}
    return prosthese(m, montelo=montelo, sha256=_sha(ekdosi), katastasi=katastasi, **(k | alla))


def _nyn(m: dict[str, Any]) -> dict[str, str]:
    return {g["anatheorisi"]: g["katastasi"] for g in m[KLEIDI]}


def test_i_palia_egkekrimeni_feygei_mono_otan_egkrithei_nea() -> None:
    m = _bale(_bale(KENO, "P1", SE_ERGASIA, 1), "P1", KOINI, 2)
    assert eikona(m)["ΣΠΙΤΙ"]["endeixi"] == "δεν έχει εγκριθεί"
    m = _bale(m, "P1", EGKEKRIMENI, 3)
    assert eikona(m)["ΣΠΙΤΙ"]["endeixi"] == ""
    with pytest.raises(ValueError, match="από «εγκεκριμένη» δεν γίνεται «αρχείο»"):
        _bale(m, "P1", ARXEIO, 4)
    m = _bale(m, "P2", KOINI, 4)
    e = eikona(m)["ΣΠΙΤΙ"]
    assert (e["fainetai"]["anatheorisi"], e["neoteri"]["anatheorisi"]) == ("P1", "P2")
    assert e["endeixi"] == "υπάρχει νεότερη που δεν έχει εγκριθεί"
    m = _bale(m, "P2", EGKEKRIMENI, 5)
    assert _nyn(m) == {"P1": ARXEIO, "P2": EGKEKRIMENI}
    # επαναφορά της παλιάς: ίδιος δρόμος, με έλεγχο του αρχείου της
    m = _bale(m, "P1", EGKEKRIMENI, 6)
    assert _nyn(m) == {"P1": EGKEKRIMENI, "P2": ARXEIO}
    # το άλλο μοντέλο δεν επηρεάζεται, και το υπόλοιπο μητρώο μένει ίδιο
    m = _bale(m, "Q1", KOINI, 7, "ΑΠΟΘΗΚΗ")
    assert eikona(m)["ΣΠΙΤΙ"]["neoteri"] is None and eikona(m)["ΑΠΟΘΗΚΗ"]["fainetai"]["anatheorisi"] == "Q1"
    assert {k: v for k, v in m.items() if k != KLEIDI} == KENO


def test_egkrisi_thelei_katharo_elegxo_tou_idiou_arxeiou() -> None:
    m = _bale(KENO, "P1", KOINI, 1)
    for alla, minima in (
        ({"sovara": _sovara("P1", domisi=3)}, "υπέρβαση δόμησης: 3 .άρθρο 1"),
        ({"sovara": _sovara("P1", layer=None)}, "χωρίς layer: δεν ελέγχθηκε"),
        ({"sovara": {"ifc_sha256": _sha("P1"), "elegxoi": []}}, "δόμησης: δεν ελέγχθηκε"),
        ({"sovara": _sovara("P2")}, "δεν είναι για αυτό το αρχείο"),
        ({"sovara": None}, "θέλει τους κανόνες"),
        ({"apo": "Άλλος"}, "δεν εγκρίνει"),
        ({"pote": "2030-01-02"}, "θέλει και ώρα"),
    ):
        with pytest.raises(ValueError, match=minima):
            _bale(m, "P1", EGKEKRIMENI, 2, **alla)
    with pytest.raises(ValueError, match="από «νέο» δεν γίνεται «εγκεκριμένη»"):
        _bale(m, "P2", EGKEKRIMENI, 2)
    for k in ({"egkrinoun": []}, {"sovara": []}, {"allo": 1}, {"sovara": [KANONES["sovara"][0]] * 2}):
        with pytest.raises(ValueError):
            diavase_kanones(KANONES | k)


def test_kamia_grammi_den_allazei_i_xanetai() -> None:
    m = _bale(_bale(_bale(KENO, "P1", SE_ERGASIA, 1), "P1", KOINI, 2), "P2", KOINI, 3)
    peirag = copy.deepcopy(m)
    peirag[KLEIDI][0]["logos"] = "άλλο"
    leipei = copy.deepcopy(m)
    del leipei[KLEIDI][1]
    for x in (peirag, leipei):
        with pytest.raises(ValueError, match="άλλαξε, λείπει ή μπήκε στη μέση"):
            elegxos(x)
    # η τελευταία γραμμή φαίνεται μόνο σε σύγκριση με το προηγούμενο μητρώο
    kommeno = {**m, KLEIDI: m[KLEIDI][:-1]}
    elegxos(kommeno)
    with pytest.raises(ValueError, match="δεν κρατά όλες"):
        monon_prosthiki(m, kommeno)
    monon_prosthiki(kommeno, m)
    for ora, ekdosi, montelo in (
        (1, "P3", "ΣΠΙΤΙ"),
        (9, "P1", "ΑΠΟΘΗΚΗ"),
    ):  # παλιότερη ώρα, ίδιο αρχείο σε άλλο μοντέλο
        with pytest.raises(ValueError, match=r"πριν από την προηγούμενη|είναι γραμμένο και στο"):
            _bale(m, ekdosi, KOINI, ora, montelo)


def _me_istoriko() -> dict[str, Any]:
    def x(n: int, mera: int, **alla: Any) -> dict[str, Any]:
        return {"anatheorisi": f"P0{n}", "imerominia": f"{mera:02}/01/2030", "sha256": _sha(str(n))} | alla

    a = (
        {"kodikos": "ΣΠΙΤΙ"}
        | x(4, 7)
        | {"istoriko": [x(3, 7), x(2, 5), x(1, 3, sha256="", md5=hashlib.md5(b"1").hexdigest())]}
    )
    return {"MONTELA": [a, {"kodikos": "ΑΠΟΘΗΚΗ"} | x(9, 6)]}


def test_eisagogi_apo_to_istoriko() -> None:
    m, ektos = eisagogi(_me_istoriko())
    assert ektos == ["ΣΠΙΤΙ P01: το μητρώο δεν έχει sha256 και δεν δόθηκε το αρχείο"]
    assert _nyn(m) == {"P02": ARXEIO, "P03": ARXEIO, "P04": KOINI, "P09": KOINI}
    e = eikona(m)
    assert e["ΣΠΙΤΙ"]["endeixi"] == "δεν έχει εγκριθεί" and e["ΣΠΙΤΙ"]["fainetai"]["anatheorisi"] == "P04"
    with pytest.raises(ValueError, match="μία φορά"):
        eisagogi(m)


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    mitroo, ifc = tmp_path / "MITROO.json", tmp_path / "a.ifc"
    mitroo.write_text(json.dumps(_me_istoriko()), encoding="utf-8")
    ifc.write_bytes(b"5")
    prin = mitroo.read_bytes()

    def trexe(*x: Any) -> int:
        return main(["katastasi-ekdosis", *map(str, x)])

    ena = tmp_path / "palio.ifc"
    ena.write_bytes(b"1")
    assert trexe(mitroo, tmp_path / "0", "--eisagogi", "--arxeio", ena) == 0
    assert "δεν μπήκε" not in capsys.readouterr().out
    assert trexe(mitroo, tmp_path / "1", "--eisagogi") == 0
    assert "ένδειξη: δεν έχει εγκριθεί" in capsys.readouterr().out
    grammi = ["--montelo", "ΣΠΙΤΙ", "--ifc", ifc, "--apo", "Μηχανικός Χ", "--logos", "νέα", "--anatheorisi", "P05"]
    a, b = tmp_path / "1" / "MITROO.json", tmp_path / "2" / "MITROO.json"
    assert trexe(a, tmp_path / "2", "--katastasi", KOINI, "--pote", "2030-02-01T10:00", *grammi) == 0
    assert json.loads(b.read_text(encoding="utf-8"))[KLEIDI][-1]["sha256"] == _sha("5")
    kan, sov = tmp_path / "k.json", tmp_path / "s.json"
    kan.write_text(json.dumps(KANONES), encoding="utf-8")
    sov.write_text(json.dumps(_sovara("5")), encoding="utf-8")
    egkrisi = ["--katastasi", EGKEKRIMENI, "--pote", "2030-02-01T11:00", "--kanones", kan, "--sovara", sov, *grammi]
    assert trexe(b, tmp_path / "3", *egkrisi) == 0
    d = json.loads((tmp_path / "3" / "katastasi_ekdoseon.json").read_text(encoding="utf-8"))
    assert d["montela"]["ΣΠΙΤΙ"]["fainetai"]["anatheorisi"] == "P05"
    # σκέτος έλεγχος: δεν γράφει μητρώο. Παλιότερο μητρώο στη θέση του νέου: σταματά
    assert trexe(b, tmp_path / "4", "--palio", a) == 0 and not (tmp_path / "4" / "MITROO.json").exists()
    assert trexe(a, tmp_path / "5", "--palio", b) == 2 and not (tmp_path / "5").exists()
    # το αρχείο άλλαξε μετά τον έλεγχο, άγνωστο μοντέλο, έξοδος πάνω στο μητρώο, λείπουν στοιχεία
    ifc.write_bytes(b"6")
    assert trexe(b, tmp_path / "5", *egkrisi) == 2
    assert trexe(b, tmp_path / "5", "--katastasi", KOINI, "--pote", "2030-03-01", *grammi, "--montelo", "ΑΛΛΟ") == 2
    assert trexe(mitroo, tmp_path) == 2 and trexe(b, tmp_path / "5", "--katastasi", KOINI) == 2
    assert mitroo.read_bytes() == prin and not (tmp_path / "5").exists()
