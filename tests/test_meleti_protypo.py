"""Στοιχεία έργου της μελέτης: έργο, βορράς και θέση από το IFC· το πρότυπο δεν δέχεται μελέτη διαμερίσματος."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import ifcopenshell
import pytest

from pagonis_bim.cli import main
from pagonis_bim.meleti import kleidi as kl
from pagonis_bim.meleti.paragogi import (
    diavase,
    ektelese,
    elegxos_protypou,
    meleti_akinitou,
    parametroi,
    stoixeia_ergou,
)
from test_meleti_akiniton import AK, ALLAGES, _montelo
from test_meleti_kleidi import _kp, _thesi_ifc

LAT, LON = (40, 30, 0, 0), (22, 15, 36, 0)  # συνθετική θέση: 40,5° και 22,26°


def _true_north(f: Any, x: float, y: float) -> None:
    for c in f.by_type("IfcGeometricRepresentationContext", include_subtypes=False):
        c.TrueNorth = f.create_entity("IfcDirection", DirectionRatios=(x, y))


def _xartis(f: Any, strofi: float) -> None:
    """IfcMapConversion με τον άξονα X του μοντέλου στραμμένο ``strofi`` μοίρες αριστερόστροφα στον χάρτη."""
    f.create_entity(
        "IfcMapConversion",
        SourceCRS=f.by_type("IfcGeometricRepresentationContext", include_subtypes=False)[0],
        TargetCRS=f.create_entity("IfcProjectedCRS", Name="EPSG:0000"),
        Eastings=1000.0,
        Northings=2000.0,
        OrthogonalHeight=0.0,
        XAxisAbscissa=math.cos(math.radians(strofi)),
        XAxisOrdinate=math.sin(math.radians(strofi)),
    )


def _thesi(f: Any, lat: Any = LAT, lon: Any = LON) -> None:
    topos = next(iter(f.by_type("IfcSite")), None) or f.create_entity("IfcSite", GlobalId=ifcopenshell.guid.new())
    topos.RefLatitude, topos.RefLongitude = lat, lon


def _dedomena(f: Any, **k: Any) -> dict[str, Any]:
    par = parametroi(ALLAGES)
    return meleti_akinitou(diavase(f, par, nimata=1), AK, par, hmeromhnia="01/01/2026", **k).dedomena


# ------------------------------------------------------------------------------------------------- από το IFC


def test_plires_ifc_dinei_geo_kai_ergo() -> None:
    f = _montelo().f
    f.by_type("IfcProject")[0].LongName = "  Συνθετικό έργο "
    _true_north(f, -1.0, 0.0)  # ο βορράς προς τα −X: το «πάνω» της κάτοψης κοιτά ανατολικά
    _thesi(f)
    d = _dedomena(f)
    assert d["geo"] == {"lat": 40.5, "lon": 22.26, "vorras_deg": 90.0}
    assert d["paragogi"]["vorras"] == {"moires": 90.0, "pigi": "TrueNorth"}
    assert dict(d["hier"])["ΕΡΓΟ"] == "Συνθετικό έργο"
    assert not [x for x in d["paragogi"]["elleipsi"] if x.startswith(("έργο", "βορράς", "θέση"))]


def test_vorras_apo_map_conversion_me_to_sosto_prosimo() -> None:
    """Μοντέλο στραμμένο 30° αριστερόστροφα στον χάρτη: το «πάνω» του έχει αζιμούθιο −30°, όχι +30°."""
    f = _montelo().f
    _xartis(f, 30.0)
    se = stoixeia_ergou(f)
    assert se.vorras is not None and se.vorras["pigi"] == "MapConversion"
    assert se.vorras["moires"] == pytest.approx(-30.0)
    _true_north(f, 0.0, 1.0)  # το TrueNorth υπερισχύει
    assert stoixeia_ergou(f).vorras == {"moires": 0.0, "pigi": "TrueNorth"}


def test_vorras_kanavou_xoris_true_north_einai_elleipsi() -> None:
    """IfcMapConversion χωρίς TrueNorth: βορράς κανάβου, όχι πραγματικός (Κ-071) — γράφεται ελλείψη."""
    f = _montelo().f
    _xartis(f, 30.0)
    se = stoixeia_ergou(f)
    assert se.vorras is not None and se.vorras["pigi"] == "MapConversion"
    assert [x for x in se.elleipsi if x.startswith("βορράς κανάβου")]


def test_vorras_true_north_den_einai_elleipsi() -> None:
    f = _montelo().f
    _xartis(f, 30.0)
    _true_north(f, 0.0, 1.0)  # το TrueNorth υπερισχύει και δεν είναι κανάβου
    se = stoixeia_ergou(f)
    assert se.vorras is not None and se.vorras["pigi"] == "TrueNorth"
    assert not [x for x in se.elleipsi if x.startswith("βορράς κανάβου")]


def test_true_north_midenikou_mikous_xoris_map_conversion_einai_elleipsi() -> None:
    """#555: TrueNorth (0, 0) χωρίς IfcMapConversion λογίζεται σαν να λείπει ο βορράς — καμία πηγή, κανένα geo."""
    f = _montelo().f
    _true_north(f, 0.0, 0.0)
    _thesi(f)
    se = stoixeia_ergou(f)
    assert se.vorras is None
    assert se.geo is None
    assert [x for x in se.elleipsi if x.startswith("βορράς: λείπει")]


def test_true_north_midenikou_mikous_me_map_conversion_einai_vorras_kanavou() -> None:
    """#555: TrueNorth (0, 0) με IfcMapConversion πέφτει στον βορρά κανάβου, όχι σε ψευδή TrueNorth 0°."""
    f = _montelo().f
    _true_north(f, 0.0, 0.0)
    _xartis(f, 30.0)
    se = stoixeia_ergou(f)
    assert se.vorras is not None and se.vorras["pigi"] == "MapConversion"
    assert se.vorras["moires"] == pytest.approx(-30.0)
    assert [x for x in se.elleipsi if x.startswith("βορράς κανάβου")]


def test_true_north_egkyro_den_allazei() -> None:
    """#555: έγκυρο (μη μηδενικό) TrueNorth — καμία αλλαγή συμπεριφοράς."""
    f = _montelo().f
    _xartis(f, 30.0)
    _true_north(f, 0.0, 1.0)
    se = stoixeia_ergou(f)
    assert se.vorras == {"moires": 0.0, "pigi": "TrueNorth"}
    assert not [x for x in se.elleipsi if x.startswith(("βορράς", "βορράς κανάβου"))]


@pytest.mark.parametrize("miden", [(0, 0, 0, 0), (0,)])
def test_thesi_0_0_einai_elleipsi_oxi_pragmatiki_thesi(miden: tuple[int, ...]) -> None:
    """(0°, 0°) και στα δύο: η συνηθισμένη κενή τιμή εργαλείων, όχι πραγματική θέση."""
    f = _montelo().f
    _true_north(f, 0.0, 1.0)
    _thesi(f, miden, miden)
    se = stoixeia_ergou(f)
    assert se.geo is None and se.vorras is not None
    assert [x for x in se.elleipsi if x.startswith("θέση")]


def test_thesi_me_ena_miden_einai_egkyri() -> None:
    """Μόνο ένα από τα δύο μηδέν: έγκυρη θέση, όχι ελλείψη."""
    f = _montelo().f
    _true_north(f, 0.0, 1.0)
    _thesi(f, (0, 0, 0, 0), LON)
    se = stoixeia_ergou(f)
    assert se.geo == {"lat": 0.0, "lon": 22.26, "vorras_deg": 0.0}
    assert not [x for x in se.elleipsi if x.startswith("θέση")]


def test_oti_leipei_einai_elleipsi_oxi_proepilogi() -> None:
    f = _montelo().f
    ergo = f.by_type("IfcProject")[0]
    ergo.LongName, ergo.Name = None, " "
    d = _dedomena(f)
    assert "geo" not in d and "vorras" not in d["paragogi"]
    assert dict(d["hier"])["ΕΡΓΟ"] == "—"
    prosoxi = [x[1] for x in d["res"] if x[0] == "ΠΡΟΣΟΧΗ"]
    for arxi in ("έργο: λείπει", "βορράς: λείπει", "θέση: λείπει"):
        assert sum(x.startswith(f"από το IFC: {arxi}") for x in prosoxi) == 1, arxi


@pytest.mark.parametrize(("lat", "lon"), [(None, None), (LAT, None), (None, LON)])
def test_misi_thesi_den_grafei_geo(lat: Any, lon: Any) -> None:
    f = _montelo().f
    _true_north(f, 0.0, 1.0)
    _thesi(f, lat, lon)
    se = stoixeia_ergou(f)
    assert se.geo is None and se.vorras is not None
    assert [x for x in se.elleipsi if x.startswith("θέση")]


def test_ergo_xoris_longname_apo_to_name() -> None:
    f = _montelo().f
    f.by_type("IfcProject")[0].LongName = None
    assert stoixeia_ergou(f).ergo == f.by_type("IfcProject")[0].Name


# --------------------------------------------------------------------------------------------- σκαρίφημα θέσης


def _pros(m: Any, tmp_path: Path) -> list[str]:
    ifc = m.grapse(tmp_path / "synthetiko.ifc")
    par = parametroi({"plaisio": {"x0": 0.0, "y0": 0.0, "ana_metro": 100.0}, "kleidi_thesis": _kp()})
    thesi = kl.diavase_thesi(_thesi_ifc(tmp_path / "dxf"), par["kleidi_thesis"])
    ektelese(ifc, tmp_path / "out", par=par, thesi=thesi, nimata=1)
    d = json.loads((tmp_path / "out" / f"{AK}.json").read_text("utf-8"))
    assert kl.elegxos(d["kleidi"]) == []
    pros: list[str] = d["kleidi"]["info"][AK]["pros"]
    return pros


def test_opseis_me_ton_vorra_tou_ifc(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "c").mkdir()
    assert _pros(_montelo(), tmp_path / "a") == []  # άγνωστος βορράς: καμία όψη, όχι βορράς 0
    isio, strammeno = _montelo(), _montelo()
    _true_north(isio.f, 0.0, 1.0)
    _true_north(strammeno.f, -1.0, 0.0)
    strofi = {"Β": "Α", "Α": "Ν", "Ν": "Δ", "Δ": "Β"}
    pros = _pros(isio, tmp_path / "b")
    assert pros and set(pros) <= set(strofi)
    assert set(_pros(strammeno, tmp_path / "c")) == {strofi[k] for k in pros}


# --------------------------------------------------------------------------------------------------- πρότυπο


@pytest.mark.parametrize("kleidi", ["rooms", "walls", "arithmos", "hier", "geo", "agnosto"])
def test_protypo_arneitai_ola_ta_alla(kleidi: str) -> None:
    with pytest.raises(ValueError, match=f"δεν δέχεται μελέτη.*{kleidi}"):
        elegxos_protypou({"etaireia": {"onoma": "Δοκιμή"}, kleidi: []})
    with pytest.raises(ValueError, match="δεν δέχεται μελέτη"):
        _dedomena(_montelo().f, protypo={kleidi: []})


def test_protypo_dekta() -> None:
    assert elegxos_protypou(None) == {}
    pr = {"_perigrafi": "σχόλιο", "etaireia": {"onoma": "Δοκιμή"}, "mat": {}}
    assert set(elegxos_protypou(pr)) == {"etaireia", "mat"}
    with pytest.raises(ValueError, match="mat δεν είναι αντικείμενο"):
        elegxos_protypou({"mat": []})


def test_entoli_arneitai_meleti(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Μια παραγόμενη (ή χειροποίητη) μελέτη ως πρότυπο: μήνυμα, κωδικός 2, κανένα αρχείο."""
    m = _montelo()
    ifc = m.grapse(tmp_path / "synthetiko.ifc")
    (tmp_path / "meletes").mkdir()
    meleti = tmp_path / "meletes" / f"{AK}.json"
    meleti.write_text(json.dumps(_dedomena(m.f), ensure_ascii=False), "utf-8")
    exodos = tmp_path / "out"
    assert main(["meleti-akiniton", str(ifc), str(exodos), "--protypo", str(meleti), "--nimata", "1"]) == 2
    assert "δεν δέχεται μελέτη" in capsys.readouterr().err
    assert not exodos.exists()
