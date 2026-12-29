"""Πρέκια πάνω από ανοίγματα τοιχοποιίας (ADR-0034): μόνο φανταστικά μοντέλα."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.feature
import ifcopenshell.api.material
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.prekia.elegxos import Apotelesma, diavase_parametrous, elegxe
from test_symfiliosi import Kouti, Mont

# τοίχος 4 μ. × 25 εκ. × 3 μ., άνοιγμα 1 μ. από το 1,50 ως το 2,50, ύψος 2,20
ARISTERA: Kouti = (0, 0, 0, 1.5, 0.25, 2.2)
DEXIA: Kouti = (2.5, 0, 0, 4, 0.25, 2.2)
PLAKA_KATO: Kouti = (0, -1, -0.2, 4, 1, 0)
PORTA: Kouti = (1.53, 0.08, 0, 2.47, 0.15, 2.17)


class Toixos(Mont):
    def __init__(self) -> None:
        super().__init__([("01", 0.0)])
        self.yliko = {
            x: ifcopenshell.api.material.add_material(self.f, name=x) for x in ("ΦΑΝΤΑΣΤΙΚΟ_ΤΟΥΒΛΟ", "ΣΚΥΡΟΔΕΜΑ")
        }

    def vale(self, klasi: str, onoma: str, *koutia: Kouti, yliko: str = "ΣΚΥΡΟΔΕΜΑ", **kw: Any) -> Any:
        e = self.stoixeio(klasi, onoma, "01", list(koutia), **kw)
        ifcopenshell.api.material.assign_material(self.f, products=[e], material=self.yliko[yliko])
        return e

    def toixos(self, onoma: str, *koutia: Kouti) -> Any:
        return self.vale("IfcWall", onoma, *koutia, yliko="ΦΑΝΤΑΣΤΙΚΟ_ΤΟΥΒΛΟ")

    def preki(self, onoma: str, *koutia: Kouti) -> Any:
        return self.vale("IfcBeam", onoma, *koutia, predefined_type="LINTEL")


def _kommatia(ano: Kouti | None) -> Toixos:
    """Τοίχος από κομμάτια γύρω από το άνοιγμα, με πλάκα από κάτω."""
    m = Toixos()
    m.vale("IfcSlab", "PLAKA", PLAKA_KATO)
    m.toixos("T1", ARISTERA)
    m.toixos("T2", DEXIA)
    if ano:
        m.toixos("T3", ano)
    m.stoixeio("IfcDoor", "PORTA", "01", [PORTA])
    return m


def _kommeni_opi(m: Toixos) -> Any:
    """Ο ίδιος τοίχος ένα σώμα, με οπή που την κόβει ο τριγωνιστής."""
    m.vale("IfcSlab", "PLAKA", PLAKA_KATO)
    t = m.toixos("T", (0, 0, 0, 4, 0.25, 3))
    o = m.stoixeio("IfcOpeningElement", "OPI", "01", [(1.5, -0.1, 0, 2.5, 0.35, 2.2)])
    ifcopenshell.api.feature.add_feature(m.f, feature=o, element=t)
    p = m.stoixeio("IfcDoor", "PORTA", "01", [PORTA])
    ifcopenshell.api.feature.add_filling(m.f, opening=o, element=p)
    return t


def _elegxe(m: Mont, p: Path, ergo: Path | None = None) -> Apotelesma:
    return elegxe(ifcopenshell.open(str(m.grapse(p))), diavase_parametrous(ergo), 1)


def _strepse(m: Mont, moires: float) -> None:
    g = np.radians(moires)
    s = np.array([[np.cos(g), -np.sin(g), 0], [np.sin(g), np.cos(g), 0], [0, 0, 1]])
    for x in m.f.by_type("IfcCartesianPointList3D"):
        x.CoordList = [tuple(float(y) for y in s @ np.array(c)) for c in x.CoordList]


@pytest.mark.parametrize("moires", [0.0, 37.0])
def test_kremasto_touvlo_se_kommatia(tmp_path: Path, moires: float) -> None:
    m = _kommatia((0, 0, 2.2, 4, 0.25, 3))
    _strepse(m, moires)
    r = _elegxe(m, tmp_path / "a.ifc")
    assert [(x["onoma"], x["eidos"], x["mikos_m"]) for x in r.lathi] == [
        ("T3", "xoris_preki", pytest.approx(1.0, abs=0.02))
    ]
    assert r.lathi[0]["koufoma"]["onoma"] == "PORTA"
    assert not r.ametrita


def test_kremasto_touvlo_se_kommeni_opi(tmp_path: Path) -> None:
    m = Toixos()
    _kommeni_opi(m)
    r = _elegxe(m, tmp_path / "a.ifc")
    assert [(x["onoma"], x["thesi"][2], x["koufoma"]["onoma"]) for x in r.lathi] == [("T", 2.2, "PORTA")]
    assert not r.ametrita


def _me_preki(preki: Kouti) -> Toixos:
    """Το πρέκι με το τούβλο γύρω του: από πάνω, και δίπλα του ως τις άκρες του τοίχου."""
    m = _kommatia((0, 0, 2.4, 4, 0.25, 3))
    m.preki("PREKI", preki)
    m.toixos("T4", (0, 0, 2.2, preki[0], 0.25, 2.4))
    m.toixos("T5", (preki[3], 0, 2.2, 4, 0.25, 2.4))
    return m


def test_preki_me_edrasi(tmp_path: Path) -> None:
    r = _elegxe(_me_preki((1.3, 0, 2.2, 2.7, 0.25, 2.4)), tmp_path / "a.ifc")
    assert (r.lathi, r.ametrita) == ([], [])
    assert r.anoigmata[0]["pano"] == "preki"
    assert r.synolo["anoigmata_me_preki"] == 1


def test_mikri_edrasi_sti_mia_plevra(tmp_path: Path) -> None:
    m = _me_preki((1.4, 0, 2.2, 2.7, 0.25, 2.4))
    r = _elegxe(m, tmp_path / "a.ifc")
    assert [(x["onoma"], x["eidos"]) for x in r.lathi] == [("PREKI", "edrasi")]
    assert sorted(r.lathi[0]["edraseis_m"]) == pytest.approx([0.1, 0.2], abs=0.011)
    # το έργο ορίζει άλλη έδραση, με πηγή
    ergo = tmp_path / "e.json"
    ergo.write_text(json.dumps({"edrasi_m": {"timi": 0.1, "pigi": "φανταστική μελέτη"}}), encoding="utf-8")
    assert not _elegxe(m, tmp_path / "a.ifc", ergo).lathi


KANONAS: dict[str, Any] = {
    "kodikos": "E25",
    "toixos": {"klasi": "IfcWall", "onoma": "^T"},
    "paxos_m": 0.25,
    "max_anoigma_m": 1.0,
    "max_toublo_m": 0.6,
    "edrasi_m": 0.1,
}


def _ergo(p: Path, **alla: Any) -> Path:
    d = {"edrasi_kanones": {"timi": [KANONAS | alla], "pigi": "φανταστική μελέτη"}}
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def test_kanonas_edrasis_mono_opou_tairiazei(tmp_path: Path) -> None:
    # άνοιγμα 1 μ., τούβλο 60 εκ. πάνω από το πρέκι, έδραση 10 και 20 εκ.
    m = _me_preki((1.4, 0, 2.2, 2.7, 0.25, 2.4))
    r = _elegxe(m, tmp_path / "a.ifc", _ergo(tmp_path / "e.json"))
    assert not r.lathi
    assert [(x["onoma"], x["kanonas"], x["toublo_m"]) for x in r.me_kanona] == [("PREKI", "E25", 0.6)]
    for alla in (
        {"max_anoigma_m": 0.9},
        {"max_toublo_m": 0.5},
        {"paxos_m": 0.1},
        {"toixos": {"onoma": "^ESOTERIKOS"}},
    ):
        r = _elegxe(m, tmp_path / "a.ifc", _ergo(tmp_path / "e.json", **alla))
        assert [x["logos"] for x in r.lathi] == ["έδραση 10 εκ. αντί για 20"]
    # κάτω και από τον κανόνα
    r = _elegxe(m, tmp_path / "a.ifc", _ergo(tmp_path / "e.json", edrasi_m=0.15))
    assert [x["logos"] for x in r.lathi] == ["έδραση 10 εκ. αντί για 15"]


def test_kanonas_edrasis_metra_olo_to_toublo(tmp_path: Path) -> None:
    """Ο τοίχος από πάνω είναι δύο κομμάτια, το δεύτερο με άλλο όνομα: μετρά το ύψος και των δύο."""
    m = _me_preki((1.4, 0, 2.2, 2.7, 0.25, 2.4))
    m.toixos("T7", (0, 0, 3, 4, 0.25, 3.3))
    ifc = tmp_path / "a.ifc"
    assert _elegxe(m, ifc, _ergo(tmp_path / "e.json")).lathi
    r = _elegxe(m, ifc, _ergo(tmp_path / "e.json", max_toublo_m=0.9))
    assert not r.lathi and r.me_kanona[0]["toublo_m"] == 0.9
    m.toixos("ALLOS", (0, 0, 3.3, 4, 0.25, 3.4))
    assert _elegxe(m, ifc, _ergo(tmp_path / "e.json", max_toublo_m=2)).lathi


def test_kanonas_edrasis_xoris_toublo_apo_pano(tmp_path: Path) -> None:
    """Δοκάρι ακριβώς πάνω από το πρέκι: τον τοίχο τον λένε τα κομμάτια όπου πατά."""
    m = _kommatia(None)
    m.vale("IfcBeam", "DOKARI", (0, 0, 2.4, 4, 0.25, 3))
    m.preki("PREKI", (1.4, 0, 2.2, 2.7, 0.25, 2.4))
    r = _elegxe(m, tmp_path / "a.ifc", _ergo(tmp_path / "e.json"))
    assert not r.lathi and r.me_kanona[0]["toublo_m"] == 0
    assert _elegxe(m, tmp_path / "a.ifc", _ergo(tmp_path / "e.json", toixos={"onoma": "^T1$"})).lathi


def _katevasma(onoma: str, syndesi: bool) -> Toixos:
    """Δοκάρι στα 2,40, και κάτω του κατέβασμα μπετόν 20 εκ. όσο το άνοιγμα."""
    m = _kommatia(None)
    d = m.vale("IfcBeam", "DOKARI", (0, 0, 2.4, 4, 0.25, 3))
    k = m.vale("IfcBeam", onoma, (1.5, 0, 2.2, 2.5, 0.25, 2.4))
    m.toixos("T4", (0, 0, 2.2, 1.5, 0.25, 2.4))
    m.toixos("T5", (2.5, 0, 2.2, 4, 0.25, 2.4))
    if syndesi:
        m.f.create_entity(
            "IfcRelConnectsElements", GlobalId=ifcopenshell.guid.new(), RelatingElement=d, RelatedElement=k
        )
    return m


def test_katevasma_dokariou_krata_xoris_edrasi(tmp_path: Path) -> None:
    r = _elegxe(_katevasma("ΚΑΤΕΒΑΣΜΑ_1", True), tmp_path / "a.ifc")
    assert (r.lathi, r.ametrita, r.anoigmata[0]["pano"]) == ([], [], "stirizei")
    # και όταν το όνομά του το βάζει στα πρέκια, αρκεί η δηλωμένη σύνδεση με το δοκάρι που ακουμπά
    r = _elegxe(_katevasma("ΠΡΕΚΙ_1", True), tmp_path / "b.ifc")
    assert not r.lathi and [x["onoma"] for x in r.kremasta] == ["ΠΡΕΚΙ_1"]
    assert [x["eidos"] for x in _elegxe(_katevasma("ΠΡΕΚΙ_1", False), tmp_path / "c.ifc").lathi] == ["edrasi"]


def _se_kolona(syndesi: bool) -> Toixos:
    """Δεξιά του ανοίγματος κολόνα αντί για τοίχος: το πρέκι την ακουμπά, δεν πατά πάνω της."""
    m = Toixos()
    m.vale("IfcSlab", "PLAKA", PLAKA_KATO)
    m.toixos("T1", ARISTERA)
    k = m.vale("IfcColumn", "KOLONA", (2.5, 0, 0, 2.9, 0.25, 3))
    p = m.preki("PREKI", (1.3, 0, 2.2, 2.5, 0.25, 2.4))
    if syndesi:
        m.f.create_entity(
            "IfcRelConnectsElements", GlobalId=ifcopenshell.guid.new(), RelatingElement=k, RelatedElement=p
        )
    return m


def test_syndesi_me_beton_antikathista_tin_edrasi(tmp_path: Path) -> None:
    r = _elegxe(_se_kolona(False), tmp_path / "a.ifc")
    assert len(r.lathi) == 1
    assert "ακουμπά στο KOLONA χωρίς δηλωμένη σύνδεση" in r.lathi[0]["logos"]
    assert not _elegxe(_se_kolona(True), tmp_path / "b.ifc").lathi


def test_dilosi_xoris_epafi_den_arkei(tmp_path: Path) -> None:
    # το πρέκι σταματά 20 εκ. πριν από την κολόνα που δηλώνει
    m = _se_kolona(True)
    s = next(e for e in m.f.by_type("IfcBeam")).Representation.Representations[0].Items[0].Coordinates
    s.CoordList = [(min(x, 2.3), y, z) for x, y, z in s.CoordList]
    r = _elegxe(m, tmp_path / "a.ifc")
    assert [x["eidos"] for x in r.lathi] == ["edrasi"]


def test_kommena_prekia_metroun_san_ena(tmp_path: Path) -> None:
    m = _me_preki((1.3, 0, 2.2, 2.0, 0.25, 2.4))
    m.f.remove(next(e for e in m.f.by_type("IfcWall") if e.Name == "T5"))
    m.preki("PREKI_B", (2.0, 0, 2.2, 2.7, 0.25, 2.4))
    m.toixos("T6", (2.7, 0, 2.2, 4, 0.25, 2.4))
    r = _elegxe(m, tmp_path / "a.ifc")
    assert (r.lathi, r.synolo["anoigmata_me_preki"]) == ([], 1)


@pytest.mark.parametrize("klasi", ["IfcBeam", "IfcSlab"])
def test_anoigma_os_to_dokari_i_tin_plaka(tmp_path: Path, klasi: str) -> None:
    m = _kommatia(None)
    m.vale(klasi, "PANO", (0, 0, 2.2, 4, 0.25, 2.6))
    r = _elegxe(m, tmp_path / "a.ifc")
    assert (r.lathi, r.ametrita, r.anoigmata[0]["pano"]) == ([], [], "stirizei")


def test_stenos_foreas_den_kratai_ton_toixo(tmp_path: Path) -> None:
    # πρέκι 8 εκ. κάτω από τοίχο 25: το τούβλο κρέμεται στο υπόλοιπο πάχος
    m = _kommatia((0, 0, 2.4, 4, 0.25, 3))
    m.toixos("T4", (0, 0, 2.2, 1.3, 0.25, 2.4), (2.7, 0, 2.2, 4, 0.25, 2.4))
    m.preki("PREKI", (1.3, 0, 2.2, 2.7, 0.08, 2.4))
    r = _elegxe(m, tmp_path / "a.ifc")
    assert "xoris_preki" in {x["eidos"] for x in r.lathi}


def test_keno_se_dyo_kommatia_toixou(tmp_path: Path) -> None:
    # άνοιγμα 40 εκ.: ο τοίχος από πάνω του είναι δύο κομμάτια, με 20 εκ. το καθένα στον αέρα
    m = Toixos()
    m.vale("IfcSlab", "PLAKA", PLAKA_KATO)
    m.toixos("T1", ARISTERA)
    m.toixos("T2", (1.9, 0, 0, 4, 0.25, 2.2))
    m.toixos("T3", (0, 0, 2.2, 1.7, 0.25, 3))
    m.toixos("T4", (1.7, 0, 2.2, 4, 0.25, 3))
    r = _elegxe(m, tmp_path / "a.ifc")
    assert [x["mikos_m"] for x in r.lathi] == [pytest.approx(0.4, abs=0.02)]
    assert not r.mikra


def test_toixos_pou_aioreitai(tmp_path: Path) -> None:
    m = Toixos()
    m.vale("IfcSlab", "PLAKA", PLAKA_KATO)
    m.toixos("T", (0, 0, 0.05, 4, 0.25, 3))
    r = _elegxe(m, tmp_path / "a.ifc")
    assert [(x["eidos"], x["ypsos_kenou_m"]) for x in r.lathi] == [("aioreitai", 0.05)]
    # ως 2 εκ. είναι αρμός
    n = Toixos()
    n.vale("IfcSlab", "PLAKA", PLAKA_KATO)
    n.toixos("T", (0, 0, 0.015, 4, 0.25, 3))
    assert not _elegxe(n, tmp_path / "b.ifc").lathi


def test_oti_den_metrietai_den_einai_miden(tmp_path: Path) -> None:
    # τίποτα πάνω από το κούφωμα
    m = _kommatia(None)
    r = _elegxe(m, tmp_path / "a.ifc")
    assert not r.lathi
    assert "δεν βρέθηκε πρέκι" in r.ametrita[0]["logos"]
    # ανοιχτό πλέγμα τοίχου
    m = _kommatia((0, 0, 2.2, 4, 0.25, 3))
    t = next(e for e in m.f.by_type("IfcWall") if e.Name == "T3").Representation.Representations[0].Items[0]
    t.CoordIndex = t.CoordIndex[2:]
    ifc = m.grapse(tmp_path / "b.ifc")
    assert main(["prekia", str(ifc), str(tmp_path / "ex"), "--nimata", "1"]) == 1
    d = json.loads((tmp_path / "ex" / "prekia.json").read_text(encoding="utf-8"))
    assert d["lathi"] is None
    assert "ανοιχτό πλέγμα" in d["ametrita"][0]["logos"]
    assert "ΔΕΝ ΕΛΕΓΧΘΗΚΕ" in (tmp_path / "ex" / "prekia.md").read_text(encoding="utf-8")


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kalo = _me_preki((1.3, 0, 2.2, 2.7, 0.25, 2.4)).grapse(tmp_path / "a.ifc")
    assert main(["prekia", str(kalo), str(tmp_path / "ex"), "--nimata", "1"]) == 0
    # μοντέλο χωρίς γνωστή τοιχοποιία δεν βγαίνει καθαρό
    keno = Mont([("01", 0.0)])
    keno.stoixeio("IfcWall", "AGNOSTO", "01", [ARISTERA])
    assert main(["prekia", str(keno.grapse(tmp_path / "k.ifc")), str(tmp_path / "ex2"), "--nimata", "1"]) == 1
    for kako in (
        {"edrasi_m": {"timi": 0.1}},
        {"allo": {"timi": 1, "pigi": "x"}},
        {"edrasi_m": {"timi": 0, "pigi": "x"}},
        {"edrasi_kanones": {"timi": [KANONAS]}},
        {"edrasi_kanones": {"timi": [KANONAS, KANONAS], "pigi": "x"}},
        {"edrasi_kanones": {"timi": [KANONAS | {"edrasi_m": 0}], "pigi": "x"}},
        {"edrasi_kanones": {"timi": [KANONAS | {"toixos": "ola"}], "pigi": "x"}},
        {"edrasi_kanones": {"timi": [{"kodikos": "X"}], "pigi": "x"}},
    ):
        ergo = tmp_path / "e.json"
        ergo.write_text(json.dumps(kako), encoding="utf-8")
        assert main(["prekia", str(kalo), str(tmp_path / "ex3"), "--ergo", str(ergo)]) == 2
    assert "✗ prekia" in capsys.readouterr().err
    assert not (tmp_path / "ex3").exists()
