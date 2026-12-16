"""BLD-04: στατική ανάγνωση Python 2.7, φόρτωση πηγών, διασταύρωση."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pagonis_bim.kanones import anafora
from pagonis_bim.kanones.diastavrosi import diastavrose
from pagonis_bim.kanones.pigi import ARXEIA, fortose, md5_arxeiou
from pagonis_bim.kanones.py2_statiki import SfalmaAnagnosis, anatheseis

SNAPSHOT = Path(__file__).resolve().parents[1] / "vendor" / "c4d_snapshot"

PY2 = """# -*- coding: ascii -*-
import c4d
print "python 2"
NK_SETTINGS = {
 'KTIRIO': {'TOIXOS_EJW': 25.0},
 'KANONES_ERGOU': {
  'KOINO': ('keimeno', 'egxeiridio 1; json KOINO', 'ISXYEI'),
  'XAMENO': ('keimeno', 'json DEN_YPARXEI', 'ISXYEI'),
 },
}
def f():
    NK_PLAN = 'mesa se synartisi: agnoeitai'
    exec "x = 1" in {}
NK_PLAN = [
 ('108', 'Kanonas A (K-077, egx. 77)', 'EGKEKRIMENOS (1/1)', 'egxeiridio 77; kanones_parametroi.json A'),
 ('109', 'Kanonas B (K-078, egx. 78)', 'SXEDIO', 'egxeiridio 78; kanones_parametroi.json B'),
 ('110', 'Xwris mitroo', 'ETOIMO', 'egxeiridio 80; kanones_parametroi.json LEIPEI'),
 ('110', 'Diplo', 'egxeiridio 81'),
]
"""


def _kanonas(kw: str, egx: str, nk: str, kl: str, katastasi: str = "ΕΓΚΕΚΡΙΜΕΝΟΣ") -> dict:
    return {"kwdikos": kw, "egxeiridio": egx, "nk_plan": nk, "json": kl, "katastasi": katastasi}


def _grapse_pigi(fakelos: Path, kanones: list[dict], parametroi_keimeno: str, py: str = PY2) -> Path:
    mitroo = {
        "_SXHMA": {"kwdikos": "", "egxeiridio": "", "nk_plan": "", "json": "", "katastasi": ""},
        "_KATASTASEIS": {"ΠΡΟΧΕΙΡΟΣ": "", "ΕΓΚΕΚΡΙΜΕΝΟΣ": "", "ΚΑΤΑΡΓΗΜΕΝΟΣ": ""},
        "kanones": kanones,
    }
    (fakelos / "kanones_mitroo.json").write_text(json.dumps(mitroo, ensure_ascii=False), encoding="utf-8")
    (fakelos / "kanones_parametroi.json").write_text(parametroi_keimeno, encoding="utf-8")
    (fakelos / "neo_ktirio.py").write_bytes(py.encode("ascii"))
    return fakelos


# ---- στατική ανάγνωση ----


def test_diavazei_python2_xoris_ektelesi():
    vr = {a.onoma: a for a in anatheseis(PY2, frozenset({"NK_PLAN", "NK_SETTINGS"}))}
    assert set(vr) == {"NK_PLAN", "NK_SETTINGS"}
    assert vr["NK_PLAN"].timi[0][0] == "108"
    assert vr["NK_SETTINGS"].timi["KTIRIO"]["TOIXOS_EJW"] == 25.0
    assert vr["NK_PLAN"].grammi == 14, "μόνο η ανάθεση επιπέδου αρχείου, όχι η εσοχή μέσα στη συνάρτηση"


def test_den_ektelei_klisi():
    with pytest.raises(SfalmaAnagnosis, match="NK_PLAN"):
        anatheseis("NK_PLAN = __import__('os').system('echo x')\n", frozenset({"NK_PLAN"}))


def test_diples_anatheseis_epistrefontai_oles():
    vr = anatheseis("NK_PLAN = [1]\nNK_PLAN = [2]\n", frozenset({"NK_PLAN"}))
    assert [(a.grammi, a.timi) for a in vr] == [(1, [1]), (2, [2])]


# ---- διασταύρωση ----


def test_ola_ta_eidi_eyrimaton(tmp_path):
    parametroi = (
        '{"A": {"egxeiridio": "§77", "nk_plan": "108"}, "B": {"nk_plan": "999"}, "B": {"nk_plan": "109"},'
        ' "KOINO": {}, "ORFANO": {"egxeiridio": "§90"}}'
    )
    pigi = fortose(
        _grapse_pigi(
            tmp_path,
            [
                _kanonas("Κ-077", "§77", "108", "A"),
                _kanonas("Κ-078", "§79", "109", "B"),  # αντίφαση: κωδικός 78, εγχειρίδιο 79 · NK_PLAN SXEDIO
                _kanonas("Κ-079", "§79", "555", "XAMENO", "ΔΟΚΙΜΗ"),  # nk_plan/json που δεν υπάρχουν · κατάσταση εκτός
            ],
            parametroi,
        )
    )
    ev = {(e.kategoria, e.pou, e.ti) for e in diastavrose(pigi)}
    kat = [e[0] for e in ev]

    def exei(kategoria: str, pou: str, mesa: str) -> bool:
        return any(k == kategoria and p == pou and mesa in t for k, p, t in ev)

    assert exei("diples", "JSON", "«B»"), "διπλό κλειδί στο JSON (το json.load το κρύβει)"
    assert exei("diples", "NK_PLAN 110", "2 φορές")
    assert exei("antifaseis", "Κ-078", "εγχειρίδιο «§79»")
    assert exei("antifaseis", "Κ-078", "ΕΓΚΕΚΡΙΜΕΝΟΣ, NK_PLAN 109 «SXEDIO»")
    assert exei("xoris_antistoixisi", "Κ-079", "nk_plan 555")
    assert exei("xoris_antistoixisi", "Κ-079", "«XAMENO» δεν υπάρχει")
    assert exei("domi", "Κ-079", "«ΔΟΚΙΜΗ» εκτός _KATASTASEIS")
    assert exei("xoris_antistoixisi", "NK_PLAN 110", "χωρίς κανόνα Κ-xxx")
    assert exei("xoris_antistoixisi", "NK_PLAN 110", "LEIPEI: δεν υπάρχει")
    assert exei("domi", "NK_PLAN 110", "3 πεδία αντί για 4")
    assert exei("xoris_antistoixisi", "json ORFANO", "χωρίς κανόνα στο μητρώο")
    assert exei("xoris_antistoixisi", "KANONES_ERGOU XAMENO", "json DEN_YPARXEI")
    assert not exei("xoris_antistoixisi", "KANONES_ERGOU KOINO", ""), "υπαρκτό κλειδί δεν είναι εύρημα"
    assert set(kat) == {"diples", "antifaseis", "xoris_antistoixisi", "domi"}


def test_parapompi_sto_keimeno_katastasis_den_einai_dilosi(tmp_path):
    """«εφαρμογή στη φάση 2 του egx. 84» στην κατάσταση = παραπομπή· ΔΕΝ κάνει την εγγραφή διπλή του §84."""
    py = (
        "NK_PLAN = [\n"
        " ('118', 'Yfos (K-084, egx. 84)', 'EFARMOGI', 'egxeiridio 84; kanones_parametroi.json Y'),\n"
        " ('121', 'Pliktra (K-087, egx. 87)', 'EGKEKRIMENOS - efarmogi sti fasi 2 tou egx. 84', 'egxeiridio 87'),\n"
        "]\nNK_SETTINGS = {}\n"
    )
    pigi = fortose(
        _grapse_pigi(
            tmp_path,
            [_kanonas("Κ-084", "§84", "118", "Y"), _kanonas("Κ-087", "§87", "121", "P")],
            '{"Y": {}, "P": {}}',
            py,
        )
    )
    assert [e for e in diastavrose(pigi) if e.kategoria in ("diples", "antifaseis")] == []


def test_anafora_md_kai_json(tmp_path):
    pigi = fortose(_grapse_pigi(tmp_path, [_kanonas("Κ-077", "§77", "108", "A")], '{"A": {}, "B": {}}'))
    md = anafora.markdown(pigi, "16/12/2026")
    assert "# ΑΠΟ VS Code — BLD-04" in md and "| Διπλές εγγραφές |" in md
    d = anafora.dedomena(pigi)
    assert d["plithos"]["nk_plan"] == 4 and set(d["md5"]) == set(ARXEIA)
    json.dumps(d, ensure_ascii=False)  # σειριοποιήσιμο


# ---- πραγματικό αντίγραφο ----


def test_antigrafo_c4d_akeraio():
    """Τα md5 του vendor/c4d_snapshot ταιριάζουν με το MD5SUMS (ό,τι γράφτηκε στο PR)."""
    grammes = (SNAPSHOT / "MD5SUMS").read_text(encoding="ascii").split("\n")
    anamenomena = {g.split()[1]: g.split()[0] for g in grammes if g.strip()}
    assert set(anamenomena) == set(ARXEIA)
    for arxeio, md5 in anamenomena.items():
        assert md5_arxeiou(SNAPSHOT / arxeio) == md5, arxeio


def test_antigrafo_c4d_diavazetai():
    pigi = fortose(SNAPSHOT)
    assert len(pigi.mitroo["kanones"]) > 0 and len(pigi.nk_plan) > 0 and pigi.kanones_ergou
    for e in diastavrose(pigi):
        assert e.kategoria in anafora.TITLOI
