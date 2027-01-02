"""Σοβαρά λάθη μιας έκδοσης (ADR-0033): μόνο φανταστικά μοντέλα."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.feature
import pytest

from pagonis_bim.cli import main
from pagonis_bim.katastasi import KOINI, diavase_kanones, prosthese, sovara
from pagonis_bim.plegma import plegmata
from test_symfiliosi import Mont

TOIXOS = (0.0, 0.0, 0.0, 4.0, 0.2, 3.0)
OPI = (1.0, -0.1, 0.0, 2.0, 0.3, 2.1)


def _layer(m: Mont, *stoixeia: Any) -> None:
    items = [e.Representation.Representations[0] for e in stoixeia]
    m.f.create_entity("IfcPresentationLayerAssignment", Name="FANTASTIKO", AssignedItems=items)


def _opi(m: Mont, onoma: str, kouti: Any, foreas: Any = None, porta: str | None = None) -> Any:
    o = m.stoixeio("IfcOpeningElement", onoma, "01", [kouti])
    if foreas is not None:
        ifcopenshell.api.feature.add_feature(m.f, feature=o, element=foreas)
    if porta:
        p = m.stoixeio("IfcDoor", porta, "01", [kouti])
        ifcopenshell.api.feature.add_filling(m.f, opening=o, element=p)
        _layer(m, p)
    return o


def _katharo(p: Path) -> Path:
    m = Mont([("01", 0.0)])
    t = m.stoixeio("IfcWall", "TOIXOS", "01", [TOIXOS])
    _layer(m, t)
    _opi(m, "OPI", OPI, t, "PORTA")
    return m.grapse(p)


def _grapse(p: Path, d: Any) -> Path:
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def _nok(p: Path, ifc: Path, **alla: Any) -> Path:
    return _grapse(p, {"ifc_sha256": sovara.apotypoma(ifc), "lathi": 0, "piges": []} | alla)


def _ergo(p: Path) -> Path:
    return _grapse(p, {"feron": [{"klasi": "IfcSlab"}, {"klasi": "IfcColumn"}], "pigi": "φανταστικό"})


def _lathi(d: dict[str, Any]) -> dict[str, Any]:
    return {x["kodikos"]: x["lathi"] for x in d["elegxoi"]}


def _opon(m: Mont, p: Path) -> sovara.Elegxos:
    return sovara.elegxos_opon(ifcopenshell.open(str(m.grapse(p))), 1)


def test_xoris_eisodo_den_elegxthike_pote_miden(tmp_path: Path) -> None:
    ifc = _katharo(tmp_path / "a.ifc")
    assert _lathi(sovara.sovara(ifc, nimata=1)) == {"nok": None, "feron": None, "layer_kodikos": 0, "opi": 0}
    # αρχείο για άλλο IFC είναι σαν να μη δόθηκε
    allo = _nok(tmp_path / "nok.json", ifc, ifc_sha256="0" * 64)
    assert _lathi(sovara.sovara(ifc, nok=allo, nimata=1))["nok"] is None


def test_paravasi_nomou_thelei_arthro(tmp_path: Path) -> None:
    ifc = _katharo(tmp_path / "a.ifc")
    sha = sovara.apotypoma(ifc)
    with pytest.raises(ValueError, match="χωρίς άρθρο"):
        sovara.elegxos_nok(_nok(tmp_path / "n.json", ifc, lathi=2), sha)
    e = sovara.elegxos_nok(_nok(tmp_path / "n.json", ifc, lathi=2, piges=["άρθρο 1"], mazi=["a" * 64]), sha)
    assert (e.lathi, e.piges, e.mazi) == (2, ["άρθρο 1"], ["a" * 64])
    # ό,τι δεν κρίνεται αυτόματα δεν αφήνει 0
    ana = _nok(tmp_path / "n.json", ifc, ametrita=["χώρος Χ στο όριο, κρίνει ο μηχανικός"])
    assert sovara.elegxos_nok(ana, sha).lathi is None
    assert sovara.elegxos_nok(_nok(tmp_path / "n.json", ifc, lathi=None), sha).lathi is None


def test_sygkrousi_metra_mono_ston_feronta(tmp_path: Path) -> None:
    m = Mont([("01", 0.0)])
    m.stoixeio("IfcSlab", "PLAKA", "01", [(0, 0, 0, 4, 4, 0.2)])
    m.stoixeio("IfcPipeSegment", "SOLINAS", "01", [(1, 1, -1, 1.1, 1.1, 1)])
    m.stoixeio("IfcFurniture", "NTOULAPI", "01", [(3, 3, 1, 3.5, 3.5, 2)])
    m.stoixeio("IfcFurniture", "RAFI", "01", [(3.2, 3.2, 1.5, 4, 3.4, 1.6)])
    ifc = m.grapse(tmp_path / "a.ifc")
    assert main(["elegxos-epikalypseon", str(ifc), str(tmp_path / "p"), "--pyli", "episimi"]) == 1
    pyli = tmp_path / "p" / "pyli_epikalypseon.json"
    k: dict[str, Any] = {"ergo": _ergo(tmp_path / "e.json"), "nimata": 1}
    d = sovara.sovara(ifc, pyli=pyli, **k)
    feron = d["elegxoi"][1]
    assert feron["lathi"] == 1
    assert {feron["vrethikan"][0][x]["onoma"] for x in "ab"} == {"PLAKA", "SOLINAS"}
    assert "PLAKA" in sovara.keimeno(d)

    g = json.loads(pyli.read_text(encoding="utf-8"))
    # ανοιχτό στερεό του φέροντα: η πύλη μπορεί να μην είδε όλες τις συγκρούσεις
    anoixto = {**g["evrimata"][0], "a": feron["vrethikan"][0]["a"], "b": feron["vrethikan"][0]["b"]}
    anoixto |= {"kathestos": "lathos", "eidos": "anoixto"}
    assert (
        _lathi(sovara.sovara(ifc, pyli=_grapse(tmp_path / "q.json", g | {"evrimata": [anoixto]}), **k))["feron"] is None
    )
    # σύγκρουση που δεν μετρήθηκε, στον φέροντα: ποτέ 0
    # το ίδιο με στοιχείο του φέροντα σε λάθος θέση: δεν ακουμπά τίποτα, άρα «καμία σύγκρουση» δεν λέει τίποτα
    for eidos in ("anelegkto", "ektos_ktiriou", "pio_megalo_apo_ktirio", "opi_dyo_fores"):
        ametriti = [x | {"eidos": eidos} for x in g["evrimata"]]
        q = _grapse(tmp_path / "q.json", g | {"evrimata": ametriti})
        assert _lathi(sovara.sovara(ifc, pyli=q, **k))["feron"] is None
    assert _lathi(sovara.sovara(ifc, pyli=_grapse(tmp_path / "q.json", g | {"evrimata": []}), **k))["feron"] == 0
    for alla in ({"vathmida": "procheiri"}, {"sha256_ifc": "0" * 64}, {"apotelesmata": {"etoima": 1, "nea": 0}}):
        assert _lathi(sovara.sovara(ifc, pyli=_grapse(tmp_path / "q.json", g | alla), **k))["feron"] is None


def test_feron_pou_den_pianei_tipota_den_dinei_miden(tmp_path: Path) -> None:
    ifc = _katharo(tmp_path / "a.ifc")
    main(["elegxos-epikalypseon", str(ifc), str(tmp_path / "p"), "--pyli", "episimi"])
    pyli = tmp_path / "p" / "pyli_epikalypseon.json"
    assert _lathi(sovara.sovara(ifc, pyli=pyli, ergo=_ergo(tmp_path / "e.json"), nimata=1))["feron"] is None


def test_layer_kai_kodikos(tmp_path: Path) -> None:
    m = Mont([("01", 0.0)])
    a, b, c, d = (m.stoixeio("IfcWall", f"T{i}", "01", [(i, 0, 0, i + 0.5, 0.2, 3)]) for i in range(4))
    _layer(m, a, c, d)
    d.GlobalId = c.GlobalId
    tipos = m.f.create_entity(
        "IfcRepresentationMap",
        MappingOrigin=m.f.create_entity("IfcAxis2Placement3D", m.f.create_entity("IfcCartesianPoint", (0.0, 0.0, 0.0))),
        MappedRepresentation=a.Representation.Representations[0],
    )
    # το layer είναι στο κοινό σχήμα του τύπου
    e = m.stoixeio("IfcWall", "T_tipou", "01", [(9, 0, 0, 9.5, 0.2, 3)])
    st = m.f.create_entity(
        "IfcCartesianTransformationOperator3D", LocalOrigin=m.f.create_entity("IfcCartesianPoint", (9.0, 0.0, 0.0))
    )
    rep = e.Representation.Representations[0]
    rep.Items = [m.f.create_entity("IfcMappedItem", MappingSource=tipos, MappingTarget=st)]
    rep.RepresentationType = "MappedRepresentation"
    f = m.f
    layers = sovara.layers_ana_antikeimeno(f)
    r = sovara.elegxos_layer_kodikou(f, layers)
    assert {(x["onoma"], x["logos"]) for x in r.vrethikan} == {
        (b.Name, "χωρίς layer"),
        (c.Name, "ο κωδικός υπάρχει και αλλού"),
        (d.Name, "ο κωδικός υπάρχει και αλλού"),
    }
    a.GlobalId = "oxi-kodikos"
    assert any(x["logos"] == "χωρίς έγκυρο κωδικό" for x in sovara.elegxos_layer_kodikou(f, layers).vrethikan)


def test_opi_pou_den_kopike(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    f = ifcopenshell.open(str(_katharo(tmp_path / "a.ifc")))
    assert sovara.elegxos_opon(f, 1).lathi == 0
    # όπως βγαίνει ο φορέας όταν το κόψιμο αποτύχει
    monkeypatch.setattr(sovara, "plegmata", lambda *a, **k: plegmata(*a, **k, xoris_anoigmata=True))
    r = sovara.elegxos_opon(f, 1)
    assert [x["onoma"] for x in r.vrethikan] == ["OPI"]
    assert r.vrethikan[0]["ogkos_m3"] == pytest.approx(1.0 * 0.2 * 2.1, abs=1e-3)


def test_opi_xoris_forea_i_makria_tou(tmp_path: Path) -> None:
    m = Mont([("01", 0.0)])
    t = m.stoixeio("IfcWall", "TOIXOS", "01", [TOIXOS])
    _opi(m, "ORFANI", OPI)
    _opi(m, "MAKRIA", (1.0, -0.1, 3.2, 2.0, 0.3, 3.5), t)
    _opi(m, "STIN_AKRI", (3.5, -0.1, 0.0, 4.5, 0.3, 2.1), t)  # κόβει τη γωνία, είναι σωστή
    r = _opon(m, tmp_path / "a.ifc")
    assert {x["onoma"]: x["logos"] for x in r.vrethikan} == {
        "ORFANI": "δεν κόβει κανένα στοιχείο",
        "MAKRIA": "είναι έξω από το στοιχείο που λέει ότι κόβει",
    }


def test_koufoma_xoris_anoigma_einai_anelegkto(tmp_path: Path) -> None:
    m = Mont([("01", 0.0)])
    m.stoixeio("IfcWall", "TOIXOS", "01", [TOIXOS])
    m.stoixeio("IfcDoor", "PORTA", "01", [(1.0, 0.0, 0.0, 2.0, 0.2, 2.1)])
    r = _opon(m, tmp_path / "a.ifc")
    assert (r.vrethikan, r.lathi) == ([], None)
    assert [(x["onoma"], x["logos"]) for x in r.ametrita] == [("PORTA", "κούφωμα χωρίς δηλωμένο άνοιγμα")]


def test_entoli_dinei_oti_diavazei_i_egkrisi(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    m = Mont([("01", 0.0)])
    p = m.stoixeio("IfcSlab", "PLAKA", "01", [(0, 0, 0, 4, 4, 0.2)])
    _layer(m, p)
    ifc = m.grapse(tmp_path / "a.ifc")
    eks = tmp_path / "s"
    assert main(["sovara-lathi", str(ifc), str(eks), "--nimata", "1"]) == 1
    assert "ΔΕΝ ΕΛΕΓΧΘΗΚΕ" in capsys.readouterr().out
    kanones = diavase_kanones(
        {
            "egkrinoun": ["Μηχανικός Χ"],
            "sovara": [{"kodikos": k, "titlos": t, "vasi": "δικός μας κανόνας"} for k, t in sovara.TITLOI.items()],
        }
    )
    koina: dict[str, Any] = {
        "montelo": "ΣΠΙΤΙ",
        "sha256": sovara.apotypoma(ifc),
        "apo": "Μηχανικός Χ",
        "logos": "δοκιμή",
    }
    mitroo = prosthese({}, katastasi=KOINI, pote="2030-01-01T10:00", **koina)

    def egkrine() -> dict[str, Any]:
        s = json.loads((eks / "sovara_lathi.json").read_text(encoding="utf-8"))
        return prosthese(mitroo, katastasi="εγκεκριμένη", pote="2030-01-01T11:00", kanones=kanones, sovara=s, **koina)

    with pytest.raises(ValueError, match="παράβαση ΝΟΚ: δεν ελέγχθηκε"):
        egkrine()
    main(["elegxos-epikalypseon", str(ifc), str(tmp_path / "p"), "--pyli", "episimi"])
    eisodoi = ["--nok", str(_nok(tmp_path / "n.json", ifc)), "--ergo", str(_ergo(tmp_path / "e.json"))]
    eisodoi += ["--pyli", str(tmp_path / "p" / "pyli_epikalypseon.json"), "--nimata", "1"]
    assert main(["sovara-lathi", str(ifc), str(eks), *eisodoi]) == 0
    assert egkrine()["KATASTASEIS"][-1]["katastasi"] == "εγκεκριμένη"
    assert main(["sovara-lathi", str(ifc), str(eks), "--nok", str(tmp_path / "leipei.json")]) == 2
