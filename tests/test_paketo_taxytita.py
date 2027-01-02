"""Γρήγορη κοπή οπών και αποθήκη του πακέτου αλλαγών (ADR-0026). Φτιαχτοί κύβοι."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import ifcopenshell.api.aggregate
import ifcopenshell.api.feature
import ifcopenshell.geom
import ifcopenshell.util.placement as upl
import numpy as np
import pytest
import shapely

from pagonis_bim import paketo_allagon as pa
from pagonis_bim.paketo_allagon import apothiki, apotypoma, kopi, paketo, simeia, trigonismos
from pagonis_bim.paketo_allagon.theseis import Theseis
from pagonis_bim.plegma import rythmiseis
from test_paketo_allagon import Montelo, _meshopt, _vgale, palio

__all__ = ["_meshopt", "palio"]


def _toixos(*, anapodi_opi: bool = False) -> tuple[Montelo, Any]:
    """Τοίχος 3 × 0,2 × 3 μ. με άνοιγμα 1 × 1 μ. πέρα ως πέρα."""
    m = Montelo()
    e = m.kyvos("TOIXOS", diastaseis=(3000, 200, 3000))
    opi = m.kyvos("OPI", (1000, -100, 1000), (1000, 400, 1000), klasi="IfcOpeningElement")
    if anapodi_opi:
        s = _sxima(opi)
        s.CoordIndex = [(a, c, b) for a, b, c in s.CoordIndex]
    ifcopenshell.api.feature.add_feature(m.f, feature=opi, element=e)
    return m, e


def _sxima(e: Any) -> Any:
    return e.Representation.Representations[0].Items[0]


def _anoixe_akmi(e: Any) -> None:
    """Σπάει μια ακμή μόνο από τη μία πλευρά της: ο γείτονας κρατά ολόκληρη την ακμή."""
    s = _sxima(e)
    v, t = np.array(s.Coordinates.CoordList), list(s.CoordIndex)
    a, b, c = t[0]
    s.Coordinates.CoordList = [*map(tuple, v.tolist()), tuple(((v[a - 1] + v[b - 1]) / 2).tolist())]
    n = len(v) + 1
    s.CoordIndex = [(a, n, c), (n, b, c), *t[1:]]


def _metra(s: Any) -> tuple[float, float]:
    v, t = kopi._plegma(s)
    return kopi._ogkos(v, t), float(np.linalg.norm(kopi._kathetoi(v, t), axis=1).sum())


@pytest.mark.parametrize("anapodi", [False, True])
def test_idio_sxima_me_tin_opencascade(anapodi: bool) -> None:
    m, e = _toixos(anapodi_opi=anapodi)
    prin = m.f.to_string()
    s = kopi.sxima(m.f, e)
    assert s is not None
    assert _metra(s) == pytest.approx(_metra(ifcopenshell.geom.create_shape(rythmiseis(), e)), abs=1e-5)
    assert _metra(s)[0] == pytest.approx(1.6, abs=1e-5)
    assert m.f.to_string() == prin  # οι αλλαγές για την πράξη δεν μένουν στο IFC


def test_akmi_spasmeni_apo_ti_mia_plevra_kleinei() -> None:
    m, e = _toixos()
    _anoixe_akmi(e)
    v, t = kopi.etoima_trigona(m.f, [e], xoris_anoigmata=True)[e.id()]
    assert not kopi.kleisto(v, t)
    prin = m.f.to_string()
    s = kopi.sxima(m.f, e)
    assert s is not None
    assert _metra(s)[0] == pytest.approx(1.6, abs=1e-5)
    assert m.f.to_string() == prin


@pytest.mark.parametrize("poio", ["TOIXOS", "OPI"])
def test_anoixto_plegma_den_kovetai_grigora(poio: str) -> None:
    m, e = _toixos()
    s = _sxima(m[poio])
    s.CoordIndex = s.CoordIndex[:-1]
    assert kopi.sxima(m.f, e) is None
    assert kopi.plegmata_me_opes(m.f, [e]) == {}


def test_xoris_opi_den_einai_doyleia_tis_kopis(palio: Path) -> None:
    m = Montelo.apo(palio)
    assert kopi.sxima(m.f, m["STATHERO"]) is None


def test_theseis_idies_me_to_ifcopenshell(palio: Path) -> None:
    m, theseis = Montelo.apo(palio), Theseis()
    for e in m.f.by_type("IfcProduct"):
        assert np.array_equal(
            theseis.get_local_placement(e.ObjectPlacement), upl.get_local_placement(e.ObjectPlacement)
        )


def _neo(palio: Path, p: Path) -> Path:
    m = Montelo.apo(palio)
    m.kyvos("NEO", (0, 5000, 0))
    m["STATHERO"].Representation = m.f.create_entity(
        "IfcProductDefinitionShape", None, None, [m.sxima((1000, 1000, 800))]
    )
    return m.grapse(p)


def _glb(ex: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted(ex.glob("*.glb"))}


def test_etoimo_ktirio_den_ksanavgainei(palio: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    neo, ap = _neo(palio, tmp_path / "neo.ifc"), tmp_path / "ap"
    proto, ex = _vgale(palio, neo, apothiki=ap)
    monkeypatch.setattr(paketo, "diavase", lambda p: pytest.fail("άνοιξε IFC"))
    ex2 = tmp_path / "ex2"
    # το όνομα του κτιρίου στο αρχείο δεν είναι μέρος του κλειδιού
    d = pa.paragogi([pa.Ktirio("B", palio, neo)], ex2, apothiki=ap)["ktiria"][0]
    assert d["stoixeia"] == proto["stoixeia"]
    assert [o["arxeio"] for o in d["orofoi"]] == [o["arxeio"].replace("A_", "B_") for o in proto["orofoi"]]
    assert list(_glb(ex2).values()) == list(_glb(ex).values())
    # άλλη παράμετρος, άλλο πακέτο
    with pytest.raises(pytest.fail.Exception, match="άνοιξε IFC"):
        pa.paragogi([pa.Ktirio("A", palio, neo)], tmp_path / "ex3", apothiki=ap, anoxi_simeiou=0.002)


def test_diakopi_krata_to_ktirio_pou_teleiose(palio: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    neo, ap = _neo(palio, tmp_path / "neo.ifc"), tmp_path / "ap"
    allo = tmp_path / "allo.ifc"
    allo.write_text("κομμένο", encoding="utf-8")
    with pytest.raises(Exception, match=r".+"):
        pa.paragogi([pa.Ktirio("A", palio, neo), pa.Ktirio("B", palio, allo)], tmp_path / "ex", apothiki=ap)
    assert not (tmp_path / "ex").exists()
    monkeypatch.setattr(paketo, "diavase", lambda p: pytest.fail("άνοιξε IFC"))
    assert _vgale(palio, neo, apothiki=ap)[0]["synopsi"]["nea"] == 1


def test_diakopi_sta_glb_krata_ta_simeia(palio: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    neo, ap = _neo(palio, tmp_path / "neo.ifc"), tmp_path / "ap"
    with monkeypatch.context() as mp:
        mp.setattr(paketo, "_glb", lambda *a: (_ for _ in ()).throw(KeyboardInterrupt))
        with pytest.raises(KeyboardInterrupt):
            _vgale(palio, neo, apothiki=ap)
    xoris, _ = _vgale(palio, neo)
    monkeypatch.setattr(simeia, "plegmata_selidas", lambda *a: pytest.fail("ξαναβγήκαν"))
    assert pa.paragogi([pa.Ktirio("A", palio, neo)], tmp_path / "ex2", apothiki=ap)["ktiria"][0] == xoris
    # χαλασμένη εγγραφή δεν χρησιμοποιείται
    p = next((ap / "simeia").rglob("*.json"))
    assert apothiki.pare_simeio(ap, p.stem) is not None
    p.write_bytes(p.read_bytes()[:-1])
    assert apothiki.pare_simeio(ap, p.stem) is None


def _dyo_allages(palio: Path, p: Path) -> tuple[Montelo, Path]:
    m = Montelo.apo(palio)
    for onoma, ypsos in (("STATHERO", 800), ("YLIKO", 700)):
        m[onoma].Representation.Representations = [m.sxima((1000, 1000, ypsos))]
    return m, m.grapse(p)


def test_diakopi_sti_sygkrisi_krata_osa_stoixeia_teleiosan(
    palio: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, neo = _dyo_allages(palio, tmp_path / "neo.ifc")
    ap, fylaxe, kliseis = tmp_path / "ap", apothiki.fylaxe_simeio, []

    def mia_kai_diakopi(*a: Any) -> None:
        fylaxe(*a)
        raise KeyboardInterrupt

    with monkeypatch.context() as mp:
        mp.setattr(simeia, "fylaxe_simeio", mia_kai_diakopi)
        with pytest.raises(KeyboardInterrupt):
            _vgale(palio, neo, apothiki=ap)
    xoris, _ = _vgale(palio, neo)
    monkeypatch.setattr(simeia, "fylaxe_simeio", lambda *a: (kliseis.append(a), fylaxe(*a)))
    assert pa.paragogi([pa.Ktirio("A", palio, neo)], tmp_path / "ex2", apothiki=ap)["ktiria"][0] == xoris
    assert len(kliseis) == 1  # το στοιχείο που είχε τελειώσει δεν ξανασυγκρίθηκε


def test_neo_ifc_sygkrinei_mono_oti_allaxe_sxima(palio: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    m, neo = _dyo_allages(palio, tmp_path / "neo.ifc")
    ap = tmp_path / "ap"
    _vgale(palio, neo, apothiki=ap)
    m.idiotita(m["IDIOTITA"], "Pset_Dokimi", {"A": "b"})  # άλλο αρχείο, ίδια σχήματα
    neo2 = m.grapse(tmp_path / "neo2.ifc")
    xoris, _ = _vgale(palio, neo2)
    plegmata, zitithikan = simeia.plegmata_selidas, []

    def me_katagrafi(f: Any, gids: Any, *a: Any) -> Any:
        zitithikan.append(set(gids))
        return plegmata(f, gids, *a)

    monkeypatch.setattr(simeia, "plegmata_selidas", me_katagrafi)
    assert pa.paragogi([pa.Ktirio("A", palio, neo2)], tmp_path / "ex2", apothiki=ap)["ktiria"][0] == xoris
    assert zitithikan == []  # κανένα IFC δεν άνοιξε για πλέγματα
    m["KINEITAI"].Representation.Representations = [m.sxima((1000, 1000, 600))]
    neo3 = m.grapse(tmp_path / "neo3.ifc")
    xoris3, _ = _vgale(palio, neo3)
    zitithikan.clear()
    assert pa.paragogi([pa.Ktirio("A", palio, neo3)], tmp_path / "ex3", apothiki=ap)["ktiria"][0] == xoris3
    assert zitithikan == [{m["KINEITAI"].GlobalId}]


def _me_kai_xoris_apothiki(palio: Path, neo: Path, ap: Path, **k: Any) -> dict[str, Any]:
    """Το κτίριο με την αποθήκη `ap`, αφού βεβαιωθεί ότι βγαίνει ίδιο και χωρίς αυτήν."""
    ex = ap.parent / f"ex{len(list(ap.parent.glob('ex*')))}"
    xoris, me = (
        pa.paragogi([pa.Ktirio("A", palio, neo)], ex / onoma, apothiki=apothiki_, **k)["ktiria"][0]
        for onoma, apothiki_ in (("xoris", None), ("me", ap))
    )
    assert me == xoris
    return dict(xoris)


def test_deyteri_allagi_tou_idiou_stoixeiou_ksanasygkrinetai(palio: Path, tmp_path: Path) -> None:
    ktiria = []
    for ypsos in (800, 700):
        m = Montelo.apo(palio)
        m["STATHERO"].Representation.Representations = [m.sxima((1000, 1000, ypsos))]
        ktiria.append(_me_kai_xoris_apothiki(palio, m.grapse(tmp_path / f"neo{ypsos}.ifc"), tmp_path / "ap"))
    assert ktiria[0]["stoixeia"] != ktiria[1]["stoixeia"]


@pytest.mark.parametrize("parametros", [{"anoxi_simeiou": 0.01}, {"meridio_olou": 0.05}])
def test_alli_parametros_ksanasygkrinei(palio: Path, tmp_path: Path, parametros: dict[str, float]) -> None:
    m = Montelo.apo(palio)
    m["STATHERO"].Representation.Representations = [m.sxima((1000, 1000, 995))]
    neo, ap = m.grapse(tmp_path / "neo.ifc"), tmp_path / "ap"
    proto = _me_kai_xoris_apothiki(palio, neo, ap)
    assert _me_kai_xoris_apothiki(palio, neo, ap, **parametros)["stoixeia"] != proto["stoixeia"]


def test_anoigma_tou_gonea_allazei_to_meros(tmp_path: Path) -> None:
    """Ο τριγωνιστής κόβει από το μέρος και τα ανοίγματα του συνόλου: πρέπει να φαίνονται στο αποτύπωμά του."""
    m, ap = Montelo(), tmp_path / "ap"
    toixos = m.kyvos("TOIXOS", klasi="IfcWall")
    toixos.Representation = None
    meros = m.kyvos("MEROS", diastaseis=(3000, 200, 3000))
    ifcopenshell.api.aggregate.assign_object(m.f, products=[meros], relating_object=toixos)
    palio = m.grapse(tmp_path / "palio.ifc")
    s = _sxima(meros)
    arxika = s.CoordIndex
    # ίδιο σχήμα, η κάτω όψη με την άλλη διαγώνιο
    s.CoordIndex = [x for x in s.CoordIndex if x not in {(1, 3, 4), (1, 4, 2)}] + [(1, 3, 2), (3, 4, 2)]
    assert _me_kai_xoris_apothiki(palio, m.grapse(tmp_path / "neo1.ifc"), ap)["stoixeia"] == {}
    opi = m.kyvos("OPI", (1000, -100, 1000), (1000, 400, 1000), klasi="IfcOpeningElement")
    ifcopenshell.api.feature.add_feature(m.f, feature=opi, element=toixos)
    for onoma, trigona in (("neo2", s.CoordIndex), ("neo3", arxika)):  # neo3: άλλαξε μόνο το άνοιγμα του συνόλου
        s.CoordIndex = trigona
        k = _me_kai_xoris_apothiki(palio, m.grapse(tmp_path / f"{onoma}.ifc"), ap)
        assert k["stoixeia"][meros.GlobalId]["eidi"] == ["geometria"]


def _ekdosi(monkeypatch: pytest.MonkeyPatch, onoma: str) -> None:
    monkeypatch.setattr(apothiki, "ekdosi_kodika", lambda: onoma)


def _palioneis(ap: Path) -> None:
    """Όλοι οι φάκελοι εκδόσεων μία ώρα πίσω: η σειρά δεν κρέμεται από την ακρίβεια του ρολογιού."""
    for p in (ap / "simeia").iterdir():
        t = p.stat().st_mtime - 3600
        os.utime(p, (t, t))


def test_dyo_ekdoseis_enallaks_kratoun_tis_sygkriseis_tous(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "simeia").mkdir()
    (tmp_path / "simeia" / "palio_ktirio.json").write_text("{}", encoding="utf-8")
    for gyros in range(2):
        for e in ("a", "b"):
            _ekdosi(monkeypatch, e)
            assert (apothiki.pare_simeio(tmp_path, "abcd") is not None) == (gyros > 0)
            apothiki.fylaxe_simeio(tmp_path, "abcd", {"n": e}, False, None)
            assert apothiki.pare_simeio(tmp_path, "abcd") == ({"n": e}, False, None)
    assert sorted(p.name for p in (tmp_path / "simeia").iterdir()) == ["a", "b"]  # και το σκόρπιο αρχείο έφυγε
    assert apothiki.pare_simeio(tmp_path, "allo") is None


@pytest.mark.parametrize("xrisi", ["diavasma", "grapsimo"])
def test_triti_ekdosi_svinei_tin_paliotera_xrisimopoiimeni(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, xrisi: str
) -> None:
    for e in ("a", "b"):
        _ekdosi(monkeypatch, e)
        apothiki.fylaxe_simeio(tmp_path, "abcd", 1, False, None)
        _palioneis(tmp_path)
    _ekdosi(monkeypatch, "a")  # φτιάχτηκε πρώτη, χρησιμοποιήθηκε τελευταία
    if xrisi == "diavasma":
        apothiki.pare_simeio(tmp_path, "abcd")
    else:
        apothiki.fylaxe_simeio(tmp_path, "abcd", 1, False, None)
    _ekdosi(monkeypatch, "c")
    apothiki.fylaxe_simeio(tmp_path, "abcd", 1, False, None)
    assert sorted(p.name for p in (tmp_path / "simeia").iterdir()) == ["a", "c"]


def test_plegmata_pou_den_diavazontai_svinontai(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    trigona = np.zeros((1, 3, 3))
    with monkeypatch.context() as palia:
        palia.setattr(apotypoma, "MORFI", apotypoma.MORFI - 1)
        apothiki.fylaxe_plegma(tmp_path, simeia.kleidi_plegmatos("morfi"), trigona)
    apothiki.fylaxe_plegma(tmp_path, f"ekdosi_{apotypoma.MORFI}_0.0.1", trigona)
    torino = simeia.kleidi_plegmatos("torino")
    apothiki.fylaxe_plegma(tmp_path, torino, trigona)
    apothiki.fylaxe_simeio(tmp_path, "abcd", 1, False, None)
    assert [p.name for p in (tmp_path / "plegmata").iterdir()] == [f"{torino}.npy"]
    assert apothiki.pare_plegma(tmp_path, torino) is not None


def test_oti_den_svinetai_den_stamata_tin_eggrafi(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "simeia").mkdir()
    (tmp_path / "simeia" / "kleidomeno.json").write_text("{}", encoding="utf-8")
    apothiki.fylaxe_plegma(tmp_path, "palio", np.zeros((1, 3, 3)))

    def den_ginetai(*_: Any, **__: Any) -> None:
        raise PermissionError("ανοιχτό σε άλλη διεργασία")

    monkeypatch.setattr(Path, "unlink", den_ginetai)
    apothiki.fylaxe_simeio(tmp_path, "abcd", 1, False, None)
    assert apothiki.pare_simeio(tmp_path, "abcd") == (1, False, None)


@pytest.mark.parametrize("ti", ["glb", "json"])
def test_xalasmeni_eggrafi_ksanavgainei(palio: Path, tmp_path: Path, ti: str) -> None:
    neo, ap = _neo(palio, tmp_path / "neo.ifc"), tmp_path / "ap"
    proto, ex = _vgale(palio, neo, apothiki=ap)
    p = next((ap / "ktiria").glob(f"*/*.{ti}"))
    p.write_bytes(p.read_bytes()[:-1])
    d = pa.paragogi([pa.Ktirio("A", palio, neo)], tmp_path / "ex2", apothiki=ap)["ktiria"][0]
    assert d == proto
    assert _glb(tmp_path / "ex2") == _glb(ex)


def test_menoun_ta_teleutaia_ktiria(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(apothiki, "KRATA_KTIRIA", 2)
    for i in range(4):
        apothiki.fylaxe_ktirio(tmp_path, f"k{i}", {"orofoi": []}, tmp_path)
    assert len(list((tmp_path / "ktiria").iterdir())) == 2


def test_argo_plegma_menei_stin_apothiki(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    m, e = _toixos()
    _sxima(e).CoordIndex = _sxima(e).CoordIndex[:-1]  # ανοιχτό: το κόβει ο αργός τριγωνιστής
    gids = {e.GlobalId: "apotypoma"}
    proto = simeia.plegmata_selidas(m.f, gids, tmp_path)
    monkeypatch.setattr(simeia, "roi_plegmaton", lambda f, st: iter(()) if not st else pytest.fail("ξαναβγήκε"))
    assert np.array_equal(simeia.plegmata_selidas(m.f, gids, tmp_path)[e.GlobalId], proto[e.GlobalId])


def test_plegma_me_palia_morfi_apotypomatos_den_diavazetai(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Το ίδιο αποτύπωμα σήμαινε άλλο σχήμα στην παλιά μορφή: μέρος κομμένο από το άνοιγμα του συνόλου."""
    m, e = _toixos()
    _sxima(e).CoordIndex = _sxima(e).CoordIndex[:-1]  # ανοιχτό: το κόβει ο αργός τριγωνιστής
    gids = {e.GlobalId: "apotypoma"}
    sosto = simeia.plegmata_selidas(m.f, gids)[e.GlobalId]
    with monkeypatch.context() as palia:
        palia.setattr(apotypoma, "MORFI", apotypoma.MORFI - 1)
        apothiki.fylaxe_plegma(tmp_path, simeia.kleidi_plegmatos("apotypoma"), sosto[:1])
    assert np.array_equal(simeia.plegmata_selidas(m.f, gids, tmp_path)[e.GlobalId], sosto)


def test_i_ekdosi_kodika_vlepei_oti_fortonetai(tmp_path: Path) -> None:
    riza = tmp_path / "pk"
    (riza / "ypo").mkdir(parents=True)
    for p, s in {
        "__init__.py": "",
        "a.py": "from .ypo import b\n",
        "ypo/__init__.py": "",
        "ypo/b.py": "def f():\n    from pk import c\n",
        "c.py": "import json\n",
        "asxeto.py": "",
    }.items():
        (riza / p).write_text(s, encoding="utf-8")
    vrike = {p.relative_to(riza).as_posix() for p in apothiki.arxeia_kodika([riza / "a.py"], riza)}
    assert vrike == {"__init__.py", "a.py", "ypo/__init__.py", "ypo/b.py", "c.py"}
    onomata = {p.name for p in apothiki.arxeia_kodika(Path(apothiki.__file__).parent.glob("*.py"))}
    assert {"plegma.py", "kopi.py", "simeia.py"} <= onomata
    assert all(p.is_file() for p in apothiki.PARAGOGOI)


def test_alla_trigona_idia_epifaneia_den_einai_allagi(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    s = _sxima(m["STATHERO"])
    v, t = list(s.Coordinates.CoordList), list(s.CoordIndex)
    s.Coordinates.CoordList = [*v, (500.0, 500.0, 0.0)]  # η κάτω όψη με κορυφή στη μέση της
    s.CoordIndex = [x for x in t if x not in {(1, 3, 4), (1, 4, 2)}] + [(1, 3, 9), (3, 4, 9), (4, 2, 9), (2, 1, 9)]
    k, ex = _vgale(palio, m.grapse(tmp_path / "neo.ifc"))
    assert k["stoixeia"] == {}
    assert k["synopsi"]["allaxan"] == 0
    assert k["synopsi"]["idia"] == 5
    assert _glb(ex) == {}


def test_gyrismena_trigona_menoun_allagi(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    s = _sxima(m["STATHERO"])
    s.CoordIndex = [(a, c, b) for a, b, c in s.CoordIndex]
    k, _ = _vgale(palio, m.grapse(tmp_path / "neo.ifc"))
    assert [(x["onoma"], x["eidi"]) for x in k["stoixeia"].values()] == [("STATHERO", ["geometria"])]


def test_enosi_me_epikalypsi_kai_me_spasmeni_akmi() -> None:
    trigona = [[(0, 0), (2, 0), (0, 2)], [(2, 0), (2, 2), (0, 2)], [(0, 0), (1, 0), (0, 1)], [(2, 0), (3, 0), (2, 1)]]
    p = shapely.polygons(np.array(trigona, dtype=float))
    for poia in ([0, 1], [0, 1, 2], [0, 1, 3], [2], []):
        assert shapely.equals(simeia._enosi(p[poia]), shapely.union_all(p[poia]))


def test_layers_menoun_opos_itan_meta_ton_trigonismo(palio: Path) -> None:
    m = Montelo.apo(palio)
    e = m["STATHERO"]
    profil = m.f.create_entity("IfcRectangleProfileDef", "AREA", None, None, 1000.0, 1000.0)
    s = m.f.create_entity(
        "IfcExtrudedAreaSolid", profil, None, m.f.create_entity("IfcDirection", (0.0, 0.0, 1.0)), 1000.0
    )
    e.Representation.Representations[0].Items = [s]
    m.f.create_entity("IfcPresentationLayerAssignment", "L", None, [s, _sxima(m["YLIKO"])])
    prin = [x.id() for x in m.f.by_type("IfcPresentationLayerAssignment")[0].AssignedItems]
    with trigonismos.trigona_sti_mnimi(m.f, {e.GlobalId}):
        assert _sxima(e).is_a("IfcTriangulatedFaceSet")
        assert len(m.f.by_type("IfcPresentationLayerAssignment")[0].AssignedItems) == 3
    assert [x.id() for x in m.f.by_type("IfcPresentationLayerAssignment")[0].AssignedItems] == prin


def test_i_eggrafi_einai_oloklhri(tmp_path: Path) -> None:
    (tmp_path / "A_0.glb").write_bytes(b"x")
    d = {"orofoi": [{"id": "0", "arxeio": "A_0.glb", "sha256": "allo"}]}
    apothiki.fylaxe_ktirio(tmp_path, "k", d, tmp_path)
    assert json.loads((tmp_path / "ktiria" / "k" / "ktirio.json").read_bytes())["ktirio"]
    assert not [p for p in (tmp_path / "ktiria").iterdir() if p.name.startswith("_")]
    assert apothiki.pare_ktirio(tmp_path, "k", "A", tmp_path) is None  # άλλο sha256 από το αρχείο
