"""ΚΑΓ-01 (#110): βιβλιοθήκη τύπων κάγκελου σε συνθετικό IFC (μονάδες mm, δύο κάγκελα)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.material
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


def ftiaxe(
    diadromi: Path,
    palios_typos: bool = False,
    idia_idiotita: bool = False,
    ekdosi: str = "IFC4X3",
    lathos_times: bool = False,
) -> Path:
    f = ifcopenshell.api.project.create_file(version=ekdosi)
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
        if lathos_times:  # κείμενο σε μήκος και IfcReal αντί για μήκος: διορθώνονται, χωρίς κατάρρευση
            ifcopenshell.api.pset.edit_pset(
                f, pset=ps, properties={"ΚενόΚάτωΡάβδου": "4 εκ.", "ΜέγιστοΚενόΠλήρωσης": f.createIfcReal(100.0)}
            )
            ps2 = ifcopenshell.api.pset.add_pset(f, product=rt, name="Pset_RailingCommon")
            ifcopenshell.api.pset.edit_pset(f, pset=ps2, properties={"Height": f.createIfcLengthMeasure(1000.0)})
    if idia_idiotita:
        ps = ifcopenshell.api.pset.add_pset(f, product=kagkela[0], name="Pset_RailingCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"Height": f.createIfcPositiveLengthMeasure(900.0)})
    f.write(str(diadromi))
    return diadromi


def _typoi(f: ifcopenshell.file) -> dict[str, ifcopenshell.entity_instance]:
    return {str(rt.Name): rt for rt in f.by_type("IfcRailingType")}


@pytest.mark.parametrize("ekdosi", ["IFC4X3", "IFC4"])
def test_nea_vivliothiki(tmp_path: Path, ekdosi: str) -> None:
    eisodos = ftiaxe(tmp_path / "a.ifc", ekdosi=ekdosi)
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
    assert plai[PSET]["ΚατηγορίαΧρήσης"] == "A"
    assert uel.get_psets(typoi["KAG_GYALI_U"])[PSET]["ΚατηγορίαΧρήσης"] == "A"
    # θετικά μήκη = IfcPositiveLengthMeasure (το Height όπως ορίζει το πρότυπο· ο στατικός έλεγχος τα δέχεται)
    for onoma in ("ΚενόΚάτωΡάβδου", "Height", "ΑπόστασηΟρθοστατών", "ΑπόστασηΑγκυρίων"):
        timi = next(p for p in f.by_type("IfcPropertySingleValue") if p.Name == onoma)
        assert timi.NominalValue.is_a() == "IfcPositiveLengthMeasure", onoma
    # δηλωμένοι στο IfcProject
    (dilosi,) = f.by_type("IfcRelDeclares")
    assert dilosi.RelatingContext == f.by_type("IfcProject")[0]
    assert sorted(t.Name for t in dilosi.RelatedDefinitions) == sorted(typoi)
    # υλικό S235 στους τύπους με ράβδους, όχι στο γυαλί
    assert uel.get_material(typoi["KAG_RAVDOI_PLAI"]).Name == "S235"
    assert uel.get_material(typoi["KAG_RAVDOI_PANW"]) == uel.get_material(typoi["KAG_RAVDOI_PLAI"])
    assert uel.get_material(typoi["KAG_GYALI_U"]) is None
    assert len(f.by_type("IfcMaterial")) == 1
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
    assert len(f.by_type("IfcRelDeclares")) == 1
    assert len(f.by_type("IfcMaterial")) == 1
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
    assert f"{PSET}.ΑπόστασηΟρθοστατών: 1.5 (IfcLengthMeasure) → 1.0 m" in plai["allages"]
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    rt = _typoi(f)["KAG_RAVDOI_PLAI"]
    assert rt.GlobalId == f"{ifcopenshell.open(str(eisodos)).by_type('IfcRailingType')[0].GlobalId}"
    assert uel.get_psets(rt)[PSET]["ΑπόστασηΟρθοστατών"] == pytest.approx(1000.0)
    assert len([p for p in f.by_type("IfcPropertySet") if p.Name == PSET]) == 3


def test_lathos_typoi_timon_diorthonontai(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path / "a.ifc", palios_typos=True, lathos_times=True)
    a = vivliothiki(eisodos, tmp_path / "b.ifc")
    plai = next(t for t in a.anafora["typoi"] if t["kodikos"] == "KAG_RAVDOI_PLAI")
    assert f"{PSET}.ΚενόΚάτωΡάβδου: '4 εκ.' (IfcLabel) → 0.04 m" in plai["allages"]
    assert f"{PSET}.ΜέγιστοΚενόΠλήρωσης: 100.0 (IfcReal) → 0.1 m" in plai["allages"]
    assert "Pset_RailingCommon.Height: 1.0 (IfcLengthMeasure) → 1.0 m" in plai["allages"]
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    rt = _typoi(f)["KAG_RAVDOI_PLAI"]
    times = {
        p.Name: p.NominalValue
        for ps in rt.HasPropertySets
        for p in ps.HasProperties
        if p.Name in ("ΚενόΚάτωΡάβδου", "ΜέγιστοΚενόΠλήρωσης", "Height")
    }
    assert len(times) == 3
    ps = uel.get_psets(rt)
    assert ps[PSET]["ΚενόΚάτωΡάβδου"] == pytest.approx(40.0)
    assert ps[PSET]["ΜέγιστοΚενόΠλήρωσης"] == pytest.approx(100.0)
    assert all(v.is_a() == "IfcPositiveLengthMeasure" for v in times.values())
    # δεύτερο πέρασμα: τίποτα
    a2 = vivliothiki(tmp_path / "b.ifc", tmp_path / "c.ifc")
    assert [t["energeia"] for t in a2.anafora["typoi"]] == ["idios"] * 3


def test_yparxon_yliko_den_allazei(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path / "a.ifc", palios_typos=True)
    f = ifcopenshell.open(str(eisodos))
    yl = ifcopenshell.api.material.add_material(f, name="S355")
    ifcopenshell.api.material.assign_material(f, products=_typoi(f).values(), type="IfcMaterial", material=yl)
    f.write(str(eisodos))
    a = vivliothiki(eisodos, tmp_path / "b.ifc")
    assert any("έχει ήδη υλικό «S355»" in p for p in a.anafora["proeidopoiiseis"])
    g = ifcopenshell.open(str(tmp_path / "b.ifc"))
    assert uel.get_material(_typoi(g)["KAG_RAVDOI_PLAI"]).Name == "S355"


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
    with pytest.raises(ValueError, match="public"):
        vivliothiki(eisodos, tmp_path / "Public" / "b.ifc")
    vivliothiki(eisodos, tmp_path / "b.ifc")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        vivliothiki(eisodos, tmp_path / "b.ifc")
    vivliothiki(eisodos, tmp_path / "b.ifc", antikatastasi=True)
    (tmp_path / "c.ifc.vivliothiki.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        vivliothiki(eisodos, tmp_path / "c.ifc")
    # ίδιο αρχείο με άλλη διαδρομή (σύνδεσμος): samefile, και με --force
    syndesmos = tmp_path / "syndesmos.ifc"
    try:
        os.link(eisodos, syndesmos)
    except OSError:
        pytest.skip("το σύστημα αρχείων δεν δέχεται σκληρό σύνδεσμο")
    with pytest.raises(ValueError, match="ίδιο αρχείο"):
        vivliothiki(eisodos, syndesmos, antikatastasi=True)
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
    assert main(["kagkela-vivliothiki", str(eisodos), str(exodos)]) == 2  # υπάρχει ήδη
    assert "--force" in capsys.readouterr().err
    assert main(["kagkela-vivliothiki", str(eisodos), str(exodos), "--force"]) == 0
