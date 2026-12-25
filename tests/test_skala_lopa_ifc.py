"""pagonis-elegxoi#215: σκάλα Π με λοξά σκαλιά σε νέο IFC (συνθετικό μοντέλο, χωρίς δεδομένα έργου)."""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.util.element
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.skalia.kanonismos import Skalopati, elegxos
from pagonis_bim.skalia.lopa_diadromi import Diataxi, Geometria, lyse
from pagonis_bim.skalia.lopa_ifc import Rythmiseis, arxeio_anaforas, diavase_rythmiseis, kommatia, skala_lopa

# Συνθετική σκάλα Π 2,0 × 3,0 m με πυρήνα 1,2 × 0,6 στη μέση της αριστερής πλευράς (ύψος 3,0 m).
PERIGRAMMA = ((0.0, 0.0), (2.0, 0.0), (2.0, 3.0), (0.0, 3.0), (0.0, 1.8), (1.2, 1.8), (1.2, 1.2), (0.0, 1.2))
# Στο πάνω άκρο η ακμή άφιξης είναι proexoxi + paxos ριχτιού (0,04) μέσα από το περίγραμμα: εκεί κάθεται το ρίχτι.
ESOTERIKI = ((0.0, 1.2), (1.2, 1.2), (1.2, 1.8), (0.04, 1.8))


def _diataxi(**k: object) -> Diataxi:
    return Diataxi(perigramma=PERIGRAMMA, esoteriki=ESOTERIKI, z_kato=0.0, z_pano=3.0, **k)  # type: ignore[arg-type]


def _rythmiseis(**k: object) -> Rythmiseis:
    return Rythmiseis(orofos="Ισόγειο", onoma="ΣΚΑΛΑ_Δ", kodikos="Δ", diataxi=_diataxi(**k), afairesi=("ΠΑΛΙΟ_",))


def _montelo(tmp_path: Path) -> Path:
    p = ftiaxe(tmp_path / "eisodos.ifc")
    f: Any = ifcopenshell.open(str(p))
    orofos = f.by_type("IfcBuildingStorey")[0]
    orofos.Name = "Ισόγειο"
    palio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcCovering", name="ΠΑΛΙΟ_ΠΑΤΗΜΑ_01")
    ifcopenshell.api.spatial.assign_container(f, products=[palio], relating_structure=orofos)
    q = tmp_path / "montelo.ifc"
    f.write(str(q))
    return q


def test_megistos_arithmos_mesa_ston_kanonismo() -> None:
    lysi, oles = lyse(_diataxi())
    assert lysi.entaxei and elegxos(lysi.skalopatia) == []
    # ο επόμενος αριθμός δεν περνά: επιλέχτηκε ο μεγαλύτερος
    assert all(not x.entaxei for x in oles if x.richtia > lysi.richtia)
    assert len(lysi.akmes) == lysi.richtia
    patimata = [s.patima for s in lysi.skalopatia]
    assert max(patimata) - min(patimata) < 1e-9  # ίδιο πάτημα στη γραμμή βάδισης
    assert lysi.skalopatia[0].esoteriko == pytest.approx(lysi.skalopatia[0].patima)  # ευθύ το πρώτο


def test_dosmenos_arithmos_kai_aporripsi() -> None:
    lysi, _ = lyse(_diataxi(richtia=17))
    assert lysi.richtia == 17
    with pytest.raises(ValueError, match="καμία διάταξη"):
        lyse(_diataxi(richtia=30))


def test_lathos_eisodoi() -> None:
    with pytest.raises(ValueError):
        Diataxi(perigramma=PERIGRAMMA, esoteriki=ESOTERIKI, z_kato=3.0, z_pano=3.0)
    with pytest.raises(ValueError, match="γραμμή βάδισης"):
        Geometria(Diataxi(perigramma=((0, 0), (0.5, 0), (0.5, 0.5)), esoteriki=((0, 0), (0.5, 0)), z_kato=0, z_pano=1))
    with pytest.raises(ValueError):
        Rythmiseis(orofos="", onoma="Σ", kodikos="Κ", diataxi=_diataxi())


def test_kommatia_xoris_epikalypsi() -> None:
    r = _rythmiseis()
    lysi, _ = lyse(r.diataxi)
    geo = Geometria(r.diataxi)
    k = kommatia(r, geo, lysi)
    n = lysi.richtia
    assert sum(1 for x in k if x.eidos == "ΡΙΧΤΙ") == n
    assert sum(1 for x in k if x.eidos == "ΠΑΤΗΜΑ") == n - 1 == sum(1 for x in k if x.eidos == "ΣΚΑΛΙ")
    # τα σώματα δεν επικαλύπτονται· τα πατήματα πατούν το ένα πάνω στο άλλο μόνο στη μύτη (σε άλλη στάθμη)
    somata = [x.kato for x in k if x.eidos == "ΣΚΑΛΙ"]
    for a, b in itertools.pairwise(somata):
        assert a.intersection(b).area < 1e-6
    teleytaio = max((x for x in k if x.eidos == "ΡΙΧΤΙ"), key=lambda x: x.arithmos)
    assert teleytaio.z1 == pytest.approx(3.0 - r.paxos_dapedou_pano)


def test_neo_ifc(tmp_path: Path) -> None:
    ifc = _montelo(tmp_path)
    prin = ifc.read_bytes()
    exodos = tmp_path / "ex" / "neo.ifc"
    ap = skala_lopa(ifc, exodos, _rythmiseis())
    assert ifc.read_bytes() == prin
    f: Any = ifcopenshell.open(str(exodos))
    assert not [e for e in f.by_type("IfcProduct") if str(e.Name).startswith("ΠΑΛΙΟ_")]
    (skala,) = f.by_type("IfcStair")
    assert skala.PredefinedType == "HALF_WINDING_STAIR"
    (skelos,) = f.by_type("IfcStairFlight")
    assert skelos.PredefinedType == "WINDER"
    n = ap.anafora["lysi"]["richtia"]
    assert skelos.NumberOfRisers == n and skelos.NumberOfTreads == n - 1
    assert ifcopenshell.util.element.get_aggregate(skelos) == skala
    somata = ifcopenshell.util.element.get_decomposition(skelos)
    assert len(somata) == n - 1 and all(s.ObjectType == "ΣΚΑΛΙ" for s in somata)
    kalypseis = f.by_type("IfcCovering")
    assert sorted({c.PredefinedType for c in kalypseis}) == ["CLADDING", "FLOORING"]
    assert len(kalypseis) == 2 * n - 1
    (rel,) = f.by_type("IfcRelCoversBldgElements")
    assert rel.RelatingBuildingElement == skelos and len(rel.RelatedCoverings) == 2 * n - 1
    ps = ifcopenshell.util.element.get_psets(skelos)["Pset_StairFlightCommon"]
    assert ps["NumberOfRiser"] == n and ps["RiserHeight"] == pytest.approx(3000.0 / n)  # mm
    assert ifcopenshell.util.element.get_psets(skala)["PGH_Σκάλα"]["Ριχτια"] == n
    patima = next(c for c in kalypseis if c.Name == "ΠΑΤΗΜΑ_Δ_01")
    yliko = ifcopenshell.util.element.get_material(patima)
    assert yliko is not None and yliko.Name == "ΛΙΘ_ΜΑΡΜΑΡΟ"
    assert ap.anafora["afairesi"][0]["onoma"] == "ΠΑΛΙΟ_ΠΑΤΗΜΑ_01"
    assert ap.anafora["exodos"]["sha256"]
    # ντετερμινιστικό: ίδια είσοδος → ίδια GlobalId
    ap2 = skala_lopa(ifc, tmp_path / "ex2.ifc", _rythmiseis())
    assert [x["global_id"] for x in ap2.anafora["nea"]] == [x["global_id"] for x in ap.anafora["nea"]]


def test_elegxos_exodou(tmp_path: Path) -> None:
    ifc = _montelo(tmp_path)
    with pytest.raises(ValueError, match="νέο αρχείο"):
        skala_lopa(ifc, ifc, _rythmiseis(), antikatastasi=True)
    with pytest.raises(ValueError, match="public"):
        skala_lopa(ifc, tmp_path / "public" / "x.ifc", _rythmiseis())
    with pytest.raises(FileNotFoundError):
        skala_lopa(tmp_path / "den.ifc", tmp_path / "x.ifc", _rythmiseis())
    ex = tmp_path / "x.ifc"
    ex.write_text("")
    with pytest.raises(ValueError, match="force"):
        skala_lopa(ifc, ex, _rythmiseis())
    r = Rythmiseis(orofos="Άλλος", onoma="Σ", kodikos="Κ", diataxi=_diataxi())
    with pytest.raises(ValueError, match="όροφος"):
        skala_lopa(ifc, tmp_path / "y.ifc", r)


def _json(tmp_path: Path) -> Path:
    p = tmp_path / "skala.json"
    p.write_text(
        json.dumps(
            {
                "orofos": "Ισόγειο",
                "onoma": "ΣΚΑΛΑ_Δ",
                "kodikos": "Δ",
                "afairesi": ["ΠΑΛΙΟ_"],
                "diataxi": {"perigramma": PERIGRAMMA, "esoteriki": ESOTERIKI, "z_kato": 0, "z_pano": 3},
                "patima": {"paxos": 0.04, "yliko": "ΜΑΡΜΑΡΟ_Χ"},
                "piges": {"patima": "κατάλογος Χ σελ. 1"},
            }
        ),
        encoding="utf-8",
    )
    return p


def test_rythmiseis_json(tmp_path: Path) -> None:
    r = diavase_rythmiseis(_json(tmp_path))
    assert r.patima.paxos == 0.04 and r.patima.yliko == "ΜΑΡΜΑΡΟ_Χ" and r.richti.paxos == 0.02
    assert r.diataxi.richtia is None and r.afairesi == ("ΠΑΛΙΟ_",)


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _montelo(tmp_path)
    rj = _json(tmp_path)
    exodos = tmp_path / "neo.ifc"
    assert main(["skala-lopa-ifc", str(ifc), str(exodos), "--rythmiseis", str(rj), "--mono-anafora"]) == 0
    assert not exodos.exists() and arxeio_anaforas(exodos).exists()
    assert main(["skala-lopa-ifc", str(ifc), str(exodos), "--rythmiseis", str(rj), "--force"]) == 0
    an = json.loads(arxeio_anaforas(exodos).read_text(encoding="utf-8"))
    assert an["lysi"]["richtia"] >= 2 and exodos.exists()
    assert main(["skala-lopa-ifc", str(ifc), str(exodos), "--rythmiseis", str(rj), "--richtia", "30", "--force"]) == 2
    assert "καμία διάταξη" in capsys.readouterr().err


def test_skalopati_elegxos_sxesi() -> None:
    # το μοντέλο ελέγχου είναι το ίδιο με το kanonismos: πάτημα 0,24 απορρίπτεται
    assert elegxos([Skalopati(ypsos=0.17, patima=0.24, esoteriko=0.1)])
