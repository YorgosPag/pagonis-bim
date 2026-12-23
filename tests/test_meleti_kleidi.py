"""ΜΕΛ-ΟΛΑ `meleti.kleidi`: σκαρίφημα θέσης ανά ακίνητο από τα κύρια σχέδια (μόνο συνθετικά DXF στο tmp_path)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from ezdxf.filemanagement import new as neo_dxf

from pagonis_bim.cli import main
from pagonis_bim.meleti import kleidi as kl
from pagonis_bim.meleti.paragogi import ektelese, parametroi
from test_meleti_akiniton import AK, GEITONAS, _montelo

ORIO_X = 0.0  # κτίριο Α αριστερά από το x = 0, κτίριο Β δεξιά (στο έργο: -28)
Box = tuple[float, float, float, float]
# όροφος → [(επίπεδο, ορθογώνιο, κωδικός ή "")]
OROFOI: dict[int, list[tuple[str, Box, str]]] = {
    1: [
        ("A-AREA-UNIT", (-20, 0, -12, 8), "A-DI-1.01"),
        ("A-AREA-UNIT", (-11.75, 0, -4, 8), "A-DI-1.02"),
        ("A-AREA-UNIT", (5, 0, 13, 8), "B-DI-1.01"),
    ],
    2: [
        ("A-AREA-UNIT", (-20, 0, -12, 8), "A-ME-2.01"),
        ("A-AREA-UNIT", (-11.75, 0, -4, 8), "A-DI-2.02"),
        ("A-AREA-UNIT", (5, 0, 13, 8), "B-DI-2.01"),
        ("A-AREA-UNIT", (14, 0, 16, 2), ""),  # ακίνητο χωρίς κωδικό: δεν μπαίνει στο info
    ],
    3: [
        ("A-AREA-UNIT", (-20, 0, -14, 8), "A-ME-2.01"),
        ("A-AREA-COMN", (-11.75, 0, -4, 3), ""),
        ("A-AREA-SEMI", (-11.75, 3.25, -4, 8), ""),
        ("A-AREA-UNIT", (-1, -1, -0.5, -0.5), ""),  # κάτω από το ελάχιστο εμβαδόν: αγνοείται
    ],
}
OIKOPEDO: Box = (-30, -10, 30, 20)


def _kp() -> dict[str, Any]:
    kp = dict(parametroi()["kleidi_thesis"])
    kp["orio_ktirion_x"] = ORIO_X
    return kp


def _dxf(p: Path, stoixeia: list[tuple[str, Box, str]], oikopedo: bool) -> None:
    doc = neo_dxf()
    msp = doc.modelspace()
    for epipedo, (x0, y0, x1, y1), kwd in stoixeia:
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": epipedo})
        if kwd:
            msp.add_text(kwd, dxfattribs={"layer": "A-AREA-UNIT-IDEN", "insert": ((x0 + x1) / 2, (y0 + y1) / 2)})
    msp.add_text("ΣΧΟΛΙΟ", dxfattribs={"layer": "A-AREA-UNIT-IDEN", "insert": (0, 0)})  # εκτός μοτίβου κωδικού
    if oikopedo:
        x0, y0, x1, y1 = OIKOPEDO
        for a, b in [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]:
            msp.add_line(a, b, dxfattribs={"layer": "C-PROP-SBCK"})
    doc.saveas(p)


def _fakelos(f: Path, orofoi: dict[int, list[tuple[str, Box, str]]] = OROFOI) -> Path:
    f.mkdir(parents=True, exist_ok=True)
    for fp, st in orofoi.items():
        _dxf(f / f"A-FP{fp:02d}_DOKIMI.dxf", st, oikopedo=fp in (1, 2))
    (f / "ALLO.dxf").write_text("δεν διαβάζεται", "utf-8")  # εκτός μοτίβου αρχείου
    return f


@pytest.fixture(scope="module")
def thesi(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    return kl.diavase_dxf(_fakelos(tmp_path_factory.mktemp("dxf")), _kp())


def _ola(thesi: dict[str, Any], vorras: float = 0.0) -> dict[str, dict[str, Any] | None]:
    kp = _kp()
    info = kl.plirofories(thesi, kp, parametroi()["typoi_akiniton"], vorras)
    kti = kl.plirofories_ktirion(thesi, info)
    return {
        kw: kl.kleidi_akinitou(thesi, kw, kp=kp, ypsos_orofou_m=3.05, info=info, ktiria_info=kti, meletes=sorted(info))
        for kw in [*sorted(info), "A-DI-9.99"]
    }


# ------------------------------------------------------------------------------------------------- ανάγνωση DXF


def test_diavase_dxf(thesi: dict[str, Any]) -> None:
    assert [F["fp"] for F in thesi["orofoi"]] == [1, 2, 3]
    assert set(thesi["arxeia"]) == {f"A-FP0{i}_DOKIMI.dxf" for i in (1, 2, 3)}
    assert all(len(h) == 64 for h in thesi["arxeia"].values())
    assert thesi["oikopedo"]["oria"] == [-30, -10, 30, 20]
    assert len(thesi["oikopedo"]["grammes_C-PROP-SBCK"]) == 4
    assert set(thesi["ktiria"]) == {"Α", "Β"}
    f2, f3 = thesi["orofoi"][1], thesi["orofoi"][2]
    assert [u["kwd"] for u in f2["akinita"]] == ["A-ME-2.01", "A-DI-2.02", "B-DI-2.01", ""]
    assert len(f3["akinita"]) == 1 and len(f3["koinoxrista"]) == 1 and len(f3["imiypaithrioi"]) == 1


def test_diavase_thesi_json_kai_sfalmata(thesi: dict[str, Any], tmp_path: Path) -> None:
    j = tmp_path / "thesi.json"
    j.write_text(json.dumps(thesi), "utf-8")
    assert kl.diavase_thesi(j, _kp())["orofoi"] == thesi["orofoi"]
    j.write_text(json.dumps({"oikopedo": {}}), "utf-8")
    with pytest.raises(ValueError, match="JSON θέσης"):
        kl.diavase_thesi(j, _kp())
    adeios = tmp_path / "adeios"
    adeios.mkdir()
    with pytest.raises(ValueError, match="δεν βρέθηκαν"):
        kl.diavase_thesi(adeios, _kp())
    xalasmeno = tmp_path / "xalasmeno"
    xalasmeno.mkdir()
    (xalasmeno / "A-FP01_X.dxf").write_text("όχι DXF", "utf-8")
    with pytest.raises(ValueError, match="δεν διαβάζεται ως DXF"):
        kl.diavase_thesi(xalasmeno, _kp())
    xoris = _fakelos(tmp_path / "xoris_oikopedo", {3: OROFOI[3]})
    with pytest.raises(ValueError, match="γραμμές οικοπέδου"):
        kl.diavase_thesi(xoris, _kp())


# ------------------------------------------------------------------------------------------- kleidi ανά ακίνητο


def test_kleidi_ola_ta_akinita_pernoun_to_sxhma(thesi: dict[str, Any]) -> None:
    ola = _ola(thesi)
    assert ola.pop("A-DI-9.99") is None
    assert set(ola) == {"A-DI-1.01", "A-DI-1.02", "B-DI-1.01", "A-ME-2.01", "A-DI-2.02", "B-DI-2.01"}
    for kw, k in ola.items():
        assert k is not None
        assert kl.elegxos(k) == [], kw
        assert list(k) == ["oikopedo", "ktiria", "orofos2", "axon", "info", "ktiria_info", "meletes"]
        assert k["axon"]["akinito"] == kw
        assert any(u["kwd"] == kw for u in k["orofos2"]["akinita"])
        assert k["meletes"] == sorted(ola)
        kt = k["axon"]["ktirio"]
        assert k["axon"]["outline"] == thesi["ktiria"][kt]
        assert all(u["kwd"][:1] in ("", "AB"["ΑΒ".index(kt)]) for L in k["axon"]["levels"] for u in L["akinita"])


def test_kleidi_orofos_kai_mezoneta(thesi: dict[str, Any]) -> None:
    ola = _ola(thesi)
    d = ola["A-DI-1.02"]
    assert d is not None and d["orofos2"]["fp"] == 1 and d["axon"]["orofos_fp"] == 1
    assert "orofoi_fp" not in d["axon"]
    me = ola["A-ME-2.01"]
    assert me is not None
    assert me["orofos2"]["fp"] == 2 and me["axon"]["orofoi_fp"] == [2, 3]
    inf = me["info"]["A-ME-2.01"]
    assert inf["onoma"] == "Α2.1" and inf["typos"] == "Μεζονέτα" and inf["orofoi"] == ["2ος", "3ος"]
    assert inf["emb"] == pytest.approx(64 + 48)
    assert me["info"]["B-DI-1.01"]["ktirio"] == "Β"
    assert me["ktiria_info"] == {"Α": {"akinita": 4, "orofoi": 3}, "Β": {"akinita": 2, "orofoi": 2}}
    # ακραίο ακίνητο: όψεις προς τρεις μεριές, όχι προς τον γείτονα (ανατολικά)
    assert set(me["info"]["A-DI-1.01"]["pros"]) == {"Β", "Ν", "Δ"}
    strammeno = _ola(thesi, vorras=90.0)["A-DI-1.01"]
    assert strammeno is not None and set(strammeno["info"]["A-DI-1.01"]["pros"]) == {"Α", "Δ", "Β"}


def test_elegxos_vriskei_lathi(thesi: dict[str, Any]) -> None:
    k = _ola(thesi)["A-DI-2.02"]
    assert k is not None
    del k["axon"]
    k["orofos2"]["akinita"][0]["poly"] = [[0, 0]]
    sf = kl.elegxos(k)
    assert any("axon" in s for s in sf) and any(s.startswith("orofos2/akinita/0/poly") for s in sf)


# ------------------------------------------------------------------------------------------- παραγωγός και CLI


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _montelo().grapse(tmp_path_factory.mktemp("ifc") / "synthetiko.ifc")


def _thesi_ifc(f: Path) -> Path:
    """Θέση όπου υπάρχει μόνο το AK (όχι ο γείτονας) στον όροφο 2."""
    return _fakelos(f, {2: [("A-AREA-UNIT", (-20, 0, -12, 8), AK)]})


def test_ektelese_grafei_kleidi(ifc: Path, tmp_path: Path) -> None:
    par = parametroi({"plaisio": {"x0": 0.0, "y0": 0.0, "ana_metro": 100.0}, "kleidi_thesis": _kp()})
    thesi = kl.diavase_thesi(_thesi_ifc(tmp_path / "dxf"), par["kleidi_thesis"])
    ap = ektelese(ifc, tmp_path / "out", par=par, thesi=thesi, protypo={"geo": {"vorras_deg": 0}}, nimata=1)
    k = ap.anafora["kleidi"]
    assert k["me_kleidi"] == 1 and k["xoris_kleidi"] == [GEITONAS] and set(k["arxeia"]) == {"A-FP02_DOKIMI.dxf"}
    d = json.loads((tmp_path / "out" / f"{AK}.json").read_text("utf-8"))
    assert kl.elegxos(d["kleidi"]) == []
    assert set(d["kleidi"]["meletes"]) == {AK, GEITONAS}
    assert "kleidi" not in json.loads((tmp_path / "out" / f"{GEITONAS}.json").read_text("utf-8"))
    # kleidi εκτός σχήματος (π.χ. μη θετικό ύψος ορόφου) → σφάλμα, όχι αρχείο
    kako = parametroi({**{"kleidi_thesis": _kp()}, "ypsos_orofou_m": 0})
    with pytest.raises(ValueError, match="εκτός σχήματος"):
        ektelese(ifc, tmp_path / "kako", par=kako, thesi=thesi, nimata=1)


def test_entoli_kleidi(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    par = tmp_path / "par.json"
    par.write_text(json.dumps({"plaisio": {"x0": 0.0, "y0": 0.0, "ana_metro": 100.0}, "kleidi_thesis": _kp()}), "utf-8")
    dxf = _thesi_ifc(tmp_path / "dxf")
    argv = ["meleti-akiniton", str(ifc), str(tmp_path / "out"), "--parametroi", str(par), "--nimata", "1"]
    assert main([*argv, "--kleidi", str(dxf)]) == 0
    assert f"σκαρίφημα θέσης: 1 ακίνητα · χωρίς: {GEITONAS}" in capsys.readouterr().out
    assert main([*argv, "--kleidi", str(tmp_path / "den_yparxei.json")]) == 2
    assert "✗" in capsys.readouterr().err
