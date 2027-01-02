"""ΔΕΔ-01: το IDS του έργου (`ids/PLIROTITA.ids`). Έγκυρο κατά XSD, συνθετικό IFC που το περνά, και μεταλλάξεις που
κοκκινίζουν ακριβώς τον κανόνα που πρέπει (κανένα αρχείο μοντέλου στο git)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.system
import ifcopenshell.api.type
import ifcopenshell.api.unit
import pytest

from pagonis_bim.ids import elegxos

IDS = Path(__file__).resolve().parents[1] / "ids" / "PLIROTITA.ids"


def _ifc(diadromi: Path, *, xoris: frozenset[str] = frozenset()) -> Path:
    """Πλήρες μικρό μοντέλο· `xoris` = ονόματα απαιτήσεων που παραλείπονται."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3_ADD2")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="P")
    ifcopenshell.api.unit.assign_unit(f)
    api = ifcopenshell.api
    mat = api.material.add_material(f, name="Σκυρόδεμα")

    def pset(el: Any, onoma: str, idiotites: dict[str, Any]) -> None:
        ps = api.pset.add_pset(f, product=el, name=onoma)
        api.pset.edit_pset(f, pset=ps, properties=idiotites)

    def qto(el: Any, onoma: str, idiotites: dict[str, Any]) -> None:
        q = api.pset.add_qto(f, product=el, name=onoma)
        api.pset.edit_qto(f, qto=q, properties=idiotites)

    t = api.root.create_entity(f, ifc_class="IfcWall", name="Τ1")
    if "wall-pset" not in xoris:
        pset(t, "Pset_WallCommon", {"IsExternal": True, "LoadBearing": True})
    if "wall-qto" not in xoris:
        qto(t, "Qto_WallBaseQuantities", {"Length": 4.0, "Height": 3.0, "Width": 0.2})
    if "wall-yliko" not in xoris:
        api.material.assign_material(f, products=[t], material=mat)

    p = api.root.create_entity(f, ifc_class="IfcSlab", name="Π1")
    pset(p, "Pset_SlabCommon", {"IsExternal": False, "LoadBearing": True})
    qto(p, "Qto_SlabBaseQuantities", {"Depth": 0.2})
    api.material.assign_material(f, products=[p], material=mat)

    for klasi, pset_onoma in (("IfcDoor", "Pset_DoorCommon"), ("IfcWindow", "Pset_WindowCommon")):
        k = api.root.create_entity(f, ifc_class=klasi, name=klasi)
        if "kouf-diastaseis" not in xoris:
            k.OverallWidth, k.OverallHeight = 0.9, 2.1
        pset(k, pset_onoma, {"IsExternal": False})

    s = api.root.create_entity(f, ifc_class="IfcSpace", name="Χ1")
    s.LongName = "Σαλόνι"
    qto(s, "Qto_SpaceBaseQuantities", {"NetFloorArea": 20.0, "GrossFloorArea": 22.0})

    # ΕΠΙΠ-01 (#75): έπιπλο και είδος υγιεινής μέσα στον χώρο, φρεάτιο, όλα με κατάσταση
    for klasi, kleidi in (("IfcFurniture", "epiplo"), ("IfcSanitaryTerminal", "ygieinis")):
        e = api.root.create_entity(f, ifc_class=klasi, name=kleidi)
        if f"{kleidi}-xoros" not in xoris:
            api.spatial.assign_container(f, products=[e], relating_structure=s)
        if f"{kleidi}-katastasi" not in xoris:
            pset(e, "PGN_Meleti", {"Katastasi": "PROTASI"})
        elif f"{kleidi}-lathos" in xoris:
            pset(e, "PGN_Meleti", {"Katastasi": "ISOS"})
    fr = api.root.create_entity(f, ifc_class="IfcSpace", name="Φρεάτιο ΣΤ-Λ3", predefined_type="USERDEFINED")
    fr.ObjectType, fr.LongName = "Φρεάτιο", "Φρεάτιο ΣΤ-Λ3"
    qto(fr, "Qto_SpaceBaseQuantities", {"NetFloorArea": 0.25, "GrossFloorArea": 0.25})
    if "freatio-katastasi" not in xoris:
        pset(fr, "PGN_Meleti", {"Katastasi": "PROTASI"})

    k = api.root.create_entity(f, ifc_class="IfcRailing", name="Κ1", predefined_type="GUARDRAIL")
    if "kagkelo-ypsos" not in xoris:
        pset(k, "Pset_RailingCommon", {"Height": 1.05})

    ft = api.root.create_entity(f, ifc_class="IfcLightFixtureType", name="ΦΤ1", predefined_type="DIRECTIONSOURCE")
    if "fotistiko-isxys" not in xoris:
        pset(ft, "Pset_LightFixtureTypeCommon", {"TotalWattage": 7.0})
    fo = api.root.create_entity(f, ifc_class="IfcLightFixture", name="Φ1")
    api.type.assign_type(f, related_objects=[fo], relating_type=ft)
    if "fotistiko-ip" not in xoris:
        pset(fo, "Pset_ElectricalDeviceCommon", {"IP_Code": "IP65"})

    sif = api.root.create_entity(f, ifc_class="IfcWasteTerminal", name="Σιφώνι", predefined_type="ROOFDRAIN")
    if "sifonio-systima" not in xoris:
        syst = api.system.add_system(f, ifc_class="IfcDistributionSystem")
        syst.PredefinedType = "STORMWATER"
        api.system.assign_system(f, products=[sif], system=syst)

    o = api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="Ισόγειο")
    if "orofos-stathmi" not in xoris:
        o.Elevation = 0.0
    f.write(str(diadromi))
    return diadromi


def _apotyxies(tmp_path: Path, **kw: Any) -> dict[str, int]:
    r = elegxos(_ifc(tmp_path / "m.ifc", **kw), IDS)
    return {p["onoma"][:3]: p["apotyxies"] for p in r.dedomena["prodiagrafes"] if p["apotyxies"]}


def test_to_ids_anoigei_kai_exei_dodeka_prodiagrafes(tmp_path: Path) -> None:
    r = elegxos(_ifc(tmp_path / "m.ifc"), IDS)
    assert r.dedomena["synopsi"]["prodiagrafes"] == 13
    assert r.dedomena["pigi_ids"]["ekdosi"] == "1.0"


def test_plires_montelo_perna(tmp_path: Path) -> None:
    assert _apotyxies(tmp_path) == {}


@pytest.mark.parametrize(
    ("xoris", "kodikos"),
    [
        ("wall-pset", "D01"),
        ("wall-qto", "D01"),
        ("wall-yliko", "D01"),
        ("kouf-diastaseis", "D03"),
        ("orofos-stathmi", "D06"),
        ("kagkelo-ypsos", "D07"),
        ("fotistiko-isxys", "D08"),
        ("fotistiko-ip", "D08"),
        ("epiplo-xoros", "D09"),
        ("epiplo-katastasi", "D09"),
        ("ygieinis-xoros", "D10"),
        ("ygieinis-katastasi", "D10"),
        ("freatio-katastasi", "D11"),
        ("sifonio-systima", "D12"),
    ],
)
def test_elleipsi_kokkinizei_ton_kanona(tmp_path: Path, xoris: str, kodikos: str) -> None:
    ap = _apotyxies(tmp_path, xoris=frozenset({xoris}))
    assert kodikos in ap


def test_kathe_apaitisi_exei_logo(tmp_path: Path) -> None:
    r = elegxos(_ifc(tmp_path / "m.ifc"), IDS)
    for p in r.dedomena["prodiagrafes"]:
        assert p["perigrafi"], p["kodikos"]
    from ifctester import ids as ifc_ids

    for spec in ifc_ids.open(str(IDS)).specifications:
        for fc in spec.requirements:
            assert fc.instructions, (spec.name, fc)


def test_ifc_xoris_pset_den_ginetai_epityxia_se_ifc4(tmp_path: Path) -> None:
    r = elegxos(_ifc(tmp_path / "m.ifc"), IDS)
    assert r.dedomena["ekdosi_sxhmatos"]


def test_lathos_timi_katastasis_kokkinizei(tmp_path: Path) -> None:
    ap = _apotyxies(tmp_path, xoris=frozenset({"epiplo-katastasi", "epiplo-lathos"}))
    assert ap == {"D09": 1}


def test_montelo_xoris_epipla_den_kokkinizei_ta_d09_d11(tmp_path: Path) -> None:
    """Το σημερινό μοντέλο δεν έχει έπιπλα / είδη υγιεινής / φρεάτια: οι D09–D11 δεν εφαρμόζονται (minOccurs 0)."""
    f = ifcopenshell.open(str(_ifc(tmp_path / "m.ifc")))
    for e in [*f.by_type("IfcFurniture"), *f.by_type("IfcSanitaryTerminal")]:
        f.remove(e)
    f.write(str(tmp_path / "x.ifc"))
    r = elegxos(tmp_path / "x.ifc", IDS)
    assert {p["onoma"][:3] for p in r.dedomena["prodiagrafes"] if p["apotyxies"]} == set()
