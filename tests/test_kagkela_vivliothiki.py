"""ΚΑΓ-01 (#110): βιβλιοθήκη τύπων κάγκελου σε συνθετικό IFC (μονάδες mm, δύο κάγκελα)."""

from __future__ import annotations

import json
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.api.unit
import ifcopenshell.util.element as uel
import ifcopenshell.validate
import pytest

from pagonis_bim.cli import main
from pagonis_bim.kagkela.vivliothiki import PSET, TYPOI, pinakas_md, typos, vivliothiki


def ftiaxe(diadromi: Path, palios_typos: bool = False, idia_idiotita: bool = False) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    proj = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="P")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    site = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="S")
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="Α")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="1ος")
    ifcopenshell.api.aggregate.assign_object(f, products=[site], relating_object=proj)
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=site)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    kagkela = []
    for i, onoma in enumerate(("ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_1", "ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_2")):
        r = ifcopenshell.api.root.create_entity(f, ifc_class="IfcRailing", name=onoma, predefined_type="GUARDRAIL")
        r.GlobalId = f"0KAGKELO{i}000000000000000"[:22]
        kagkela.append(r)
    ifcopenshell.api.spatial.assign_container(f, products=kagkela, relating_structure=orofos)
    if palios_typos:
        rt = ifcopenshell.api.root.create_entity(
            f, ifc_class="IfcRailingType", name="KAG_RAVDOI_PLAI", predefined_type="HANDRAIL"
        )
        ps = ifcopenshell.api.pset.add_pset(f, product=rt, name=PSET)
        ifcopenshell.api.pset.edit_pset(
            f, pset=ps, properties={"ΤρόποςΣτήριξης": "PANW", "ΑπόστασηΟρθοστατών": f.createIfcLengthMeasure(1500.0)}
        )
        ifcopenshell.api.type.assign_type(f, related_objects=[kagkela[1]], relating_type=rt)
    if idia_idiotita:
        ps = ifcopenshell.api.pset.add_pset(f, product=kagkela[0], name="Pset_RailingCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"Height": f.createIfcPositiveLengthMeasure(900.0)})
    f.write(str(diadromi))
    return diadromi


def _typoi(f: ifcopenshell.file) -> dict[str, ifcopenshell.entity_instance]:
    return {str(rt.Name): rt for rt in f.by_type("IfcRailingType")}


def test_nea_vivliothiki(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path / "a.ifc")
    prin = eisodos.read_bytes()
    a = vivliothiki(eisodos, tmp_path / "b.ifc")
    assert eisodos.read_bytes() == prin  # η είσοδος δεν αλλάζει
    assert [t["energeia"] for t in a.anafora["typoi"]] == ["neos"] * 3
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    typoi = _typoi(f)
    assert sorted(typoi) == sorted(t.kodikos for t in TYPOI)
    plai = uel.get_psets(typoi["KAG_RAVDOI_PLAI"])
    assert plai["Pset_RailingCommon"]["Height"] == pytest.approx(1000.0)  # mm
    assert plai["Pset_RailingCommon"]["IsExternal"] is True
    assert plai[PSET]["ΤρόποςΣτήριξης"] == "PLAI"
    assert plai[PSET]["ΚενόΚάτωΡάβδου"] == pytest.approx(40.0)
    assert plai[PSET]["Θερμοδιακοπή"] is True
    assert typoi["KAG_GYALI_U"].PredefinedType == "BALUSTRADE"
    assert uel.get_psets(typoi["KAG_GYALI_U"])[PSET]["ΑπόστασηΑγκυρίων"] == pytest.approx(300.0)
    assert uel.get_psets(typoi["KAG_RAVDOI_PANW"])[PSET]["ΠλάκαΣτήριξηςΚάτωΑπόΜάρμαρο"] is True
    # ιδιότητα μήκους = IfcLengthMeasure (τη διαβάζει ο στατικός έλεγχος στη μονάδα του μοντέλου)
    timi = next(p for p in f.by_type("IfcPropertySingleValue") if p.Name == "ΚενόΚάτωΡάβδου")
    assert timi.NominalValue.is_a("IfcLengthMeasure")
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f, logger)
    assert logger.statements == []


def test_ntetermenistiko_kai_xoris_diplotypa(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path / "a.ifc")
    a1 = vivliothiki(eisodos, tmp_path / "b1.ifc", {"ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_1": "KAG_GYALI_U"})
    a2 = vivliothiki(eisodos, tmp_path / "b2.ifc", {"ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_1": "KAG_GYALI_U"})
    assert (tmp_path / "b1.ifc").read_bytes() == (tmp_path / "b2.ifc").read_bytes()
    assert a1.periexomeno.replace(b"b1.ifc", b"b2.ifc") == a2.periexomeno
    # δεύτερο πέρασμα στο αποτέλεσμα: τίποτα νέο
    a3 = vivliothiki(tmp_path / "b1.ifc", tmp_path / "c.ifc", {"ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_1": "KAG_GYALI_U"})
    assert [t["energeia"] for t in a3.anafora["typoi"]] == ["idios"] * 3
    f = ifcopenshell.open(str(tmp_path / "c.ifc"))
    assert len(f.by_type("IfcRailingType")) == 3
    assert len(f.by_type("IfcRelDefinesByType")) == 1
    guids = [e.GlobalId for e in f.by_type("IfcRoot")]
    assert len(guids) == len(set(guids))


def test_allagi_typou_allazei_tis_idiotites(tmp_path: Path) -> None:
    """Αλλαγή τύπου σε έναν εξώστη = μία γραμμή· οι έλεγχοι διαβάζουν τις ιδιότητες του νέου τύπου."""
    eisodos = ftiaxe(tmp_path / "a.ifc")
    vivliothiki(eisodos, tmp_path / "b.ifc", {"ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_1": "KAG_RAVDOI_PLAI"})
    a = vivliothiki(tmp_path / "b.ifc", tmp_path / "c.ifc", {"0KAGKELO00000000000000": "KAG_GYALI_U"})
    assert a.anafora["anatheseis"] == [
        {
            "kagkelo": "ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_1",
            "globalid": "0KAGKELO00000000000000",
            "apo": "KAG_RAVDOI_PLAI",
            "se": "KAG_GYALI_U",
        }
    ]
    f = ifcopenshell.open(str(tmp_path / "c.ifc"))
    r = f.by_guid("0KAGKELO00000000000000")
    assert uel.get_type(r).Name == "KAG_GYALI_U"
    assert uel.get_psets(r)[PSET]["ΤρόποςΣτήριξης"] == "GYALI_U"
    assert uel.get_predefined_type(r) == "BALUSTRADE"
    assert uel.get_type(f.by_guid("0KAGKELO10000000000000")) is None


def test_enimerosi_yparxontos_typou(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path / "a.ifc", palios_typos=True)
    a = vivliothiki(eisodos, tmp_path / "b.ifc")
    plai = next(t for t in a.anafora["typoi"] if t["kodikos"] == "KAG_RAVDOI_PLAI")
    assert plai["energeia"] == "enimerothike"
    assert "PredefinedType: HANDRAIL → GUARDRAIL" in plai["allages"]
    assert f"{PSET}.ΤρόποςΣτήριξης: PANW → PLAI" in plai["allages"]
    assert f"{PSET}.ΑπόστασηΟρθοστατών: 1.5 → 1.0 m" in plai["allages"]
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    rt = _typoi(f)["KAG_RAVDOI_PLAI"]
    assert rt.GlobalId == f"{ifcopenshell.open(str(eisodos)).by_type('IfcRailingType')[0].GlobalId}"
    assert uel.get_psets(rt)[PSET]["ΑπόστασηΟρθοστατών"] == pytest.approx(1000.0)
    assert len([p for p in f.by_type("IfcPropertySet") if p.Name == PSET]) == 3


def test_idia_idiotita_kagkelou_proeidopoiisi(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path / "a.ifc", idia_idiotita=True)
    a = vivliothiki(eisodos, tmp_path / "b.ifc", {"ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_1": "KAG_RAVDOI_PANW"})
    assert len(a.anafora["proeidopoiiseis"]) == 1
    assert "Pset_RailingCommon.Height" in a.anafora["proeidopoiiseis"][0]


def test_lathi(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path / "a.ifc")
    with pytest.raises(ValueError, match="ίδιο αρχείο"):
        vivliothiki(eisodos, eisodos)
    with pytest.raises(ValueError, match="άγνωστος τύπος"):
        vivliothiki(eisodos, tmp_path / "b.ifc", {"ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_1": "KAG_XYLINO"})
    with pytest.raises(ValueError, match="βρέθηκαν 0"):
        vivliothiki(eisodos, tmp_path / "b.ifc", {"ΚΑΝΕΝΑ": "KAG_GYALI_U"})
    assert typos("KAG_GYALI_U").idiotites["ΤρόποςΣτήριξης"] == "GYALI_U"


def test_pinakas_md() -> None:
    md = pinakas_md()
    assert md.splitlines()[0] == "| Ιδιότητα | KAG_RAVDOI_PLAI | KAG_RAVDOI_PANW | KAG_GYALI_U |"
    assert "| ΚενόΚάτωΡάβδου | 0.04 m | 0.04 m | — |" in md
    assert "| PredefinedType | GUARDRAIL | GUARDRAIL | BALUSTRADE |" in md


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eisodos = ftiaxe(tmp_path / "a.ifc")
    assert main(["kagkela-vivliothiki", "--lista"]) == 0
    assert "KAG_GYALI_U" in capsys.readouterr().out
    exodos = tmp_path / "b.ifc"
    assert main(["kagkela-vivliothiki", str(eisodos), str(exodos), "--typos", "ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_2=KAG_RAVDOI_PANW"]) == 0
    out = capsys.readouterr().out
    assert "ΚΑΓΚΕΛΟ_ΕΞΩΣΤΗ_2 (0KAGKELO10000000000000): — → KAG_RAVDOI_PANW" in out
    anafora = json.loads((tmp_path / "b.ifc.vivliothiki.json").read_text(encoding="utf-8"))
    assert anafora["exodos"]["arxeio"] == "b.ifc"
    assert main(["kagkela-vivliothiki", str(eisodos)]) == 2
    assert main(["kagkela-vivliothiki", str(eisodos), str(exodos), "--typos", "χωρίςίσον"]) == 2
    assert main(["kagkela-vivliothiki", str(eisodos), str(eisodos)]) == 2
