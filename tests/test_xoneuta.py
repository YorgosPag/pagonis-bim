"""ΦΩΤ-ΧΩΝ-01: διάγνωση χωνευτών φωτιστικών σε συνθετικό IFC (φορέας, εσοχή, θήκη, πάχος, IP / IK)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.system
import ifcopenshell.api.unit
import pytest

from pagonis_bim.fotistika.xoneuta import (
    ARXEIO,
    ARXEIO_MD,
    eidos_forea,
    epikyrosi,
    exagogi,
    grapse,
    vathmos_ip,
)

Kouti = tuple[float, float, float, float, float, float]
_TRI = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip

PLAKA: Kouti = (0, 0, 2800, 2000, 2000, 3000)  # 200 mm
SPOT: Kouti = (900, 900, 2760, 1100, 1100, 2800)
OPI: Kouti = (900, 900, 2800, 1100, 1100, 2900)


class Ifc:
    """Μικρό IFC σε χιλιοστά: πλάκες, φωτιστικά, θήκες και οπές από κουτιά."""

    def __init__(self) -> None:
        f = ifcopenshell.api.project.create_file(version="IFC4X3")
        ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="XWN")
        ifcopenshell.api.unit.assign_unit(f)
        model = ifcopenshell.api.context.add_context(f, context_type="Model")
        self.soma = ifcopenshell.api.context.add_context(
            f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
        )
        ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
        self.orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
        ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
        ifcopenshell.api.aggregate.assign_object(f, products=[self.orofos], relating_object=ktirio)
        self.f = f

    def stoixeio(self, klasi: str, onoma: str, kouti: Kouti | None, **psets: dict[str, Any]) -> Any:
        el = ifcopenshell.api.root.create_entity(self.f, ifc_class=klasi, name=onoma)
        if not el.is_a("IfcFeatureElement"):
            ifcopenshell.api.spatial.assign_container(self.f, products=[el], relating_structure=self.orofos)
        ifcopenshell.api.geometry.edit_object_placement(self.f, product=el)
        if kouti is not None:
            x0, y0, z0, x1, y1, z1 = kouti
            simeia = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
            cl = self.f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
            fs = self.f.create_entity(
                "IfcTriangulatedFaceSet",
                Coordinates=cl,
                Closed=True,
                CoordIndex=[(a + 1, b + 1, c + 1) for a, b, c in _TRI],
            )
            sr = self.f.create_entity(
                "IfcShapeRepresentation",
                ContextOfItems=self.soma,
                RepresentationIdentifier="Body",
                RepresentationType="Tessellation",
                Items=[fs],
            )
            el.Representation = self.f.create_entity("IfcProductDefinitionShape", Representations=[sr])
        for onoma_ps, idiotites in psets.items():
            ps = ifcopenshell.api.pset.add_pset(self.f, product=el, name=onoma_ps)
            ifcopenshell.api.pset.edit_pset(self.f, pset=ps, properties=idiotites)
        return el

    def opi(self, plaka: Any, kouti: Kouti, klasi: str = "IfcOpeningElement") -> Any:
        op = self.stoixeio(klasi, "ΟΠΗ", kouti)
        ifcopenshell.api.feature.add_feature(self.f, feature=op, element=plaka)
        return op

    def grapse(self, diadromi: Path) -> Path:
        p = diadromi / "xoneuta.ifc"
        self.f.write(str(p))
        return p


REC = {"Pset_LightFixtureTypeCommon": {"LightFixtureMountingType": "RECESSED"}}
IP_IK = {"Pset_ElectricalDeviceCommon": {"IP_Code": "IP65", "IK_Code": "IK08"}}


def _kodikoi(a: Any) -> list[str]:
    return [e["kodikos"] for e in a.dedomena["evrimata"]]


def test_kollimeno_spot_sto_exosti(tmp_path: Path) -> None:
    """Η παρατήρηση του #106: σποτ κολλημένο κάτω από την πλάκα εξώστη, χωρίς τρύπα και θήκη, χωρίς IP / IK."""
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_1_11_1", SPOT, **REC)
    a = exagogi(m.grapse(tmp_path), "P04")
    d = a.dedomena
    assert epikyrosi(d) == []
    assert _kodikoi(a) == ["XWNEYTO_XWRIS_ESOXH", "XWNEYTO_XWRIS_THIKI", "IP_LEIPEI", "IK_LEIPEI"]
    assert [e["varytita"] for e in d["evrimata"]] == ["sfalma", "sfalma", "proeidopoiisi", "proeidopoiisi"]
    g = d["fotistika"][0]
    assert g["foreas"]["eidos"] == "exostis"
    assert g["foreas"]["paxos_m"] == pytest.approx(0.2)
    assert (g["katastasi"], g["ektos"], g["orofos"]) == ("xoris_esoxi", True, "01")
    assert d["synopsi"]["me_forea"] == 1
    assert d["synopsi"]["me_esoxi"] == 0
    assert d["pigi_ifc"]["anatheorisi"] == "P04"


def test_me_opi_kai_thiki_kanena_evrima(tmp_path: Path) -> None:
    m = Ifc()
    plaka = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    op = m.opi(plaka, OPI)
    thiki = m.stoixeio("IfcJunctionBox", "ΘΗΚΗ_ΣΠΟΤ", OPI)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_1_11_1", SPOT, **IP_IK, **REC)
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert d["evrimata"] == []
    g = d["fotistika"][0]
    assert (g["esoxi"], g["esoxi_klasi"], g["thiki"]) == (op.GlobalId, "IfcOpeningElement", thiki.GlobalId)
    assert g["vathos_thikis_m"] == pytest.approx(0.1)
    assert g["katastasi"] == "me_esoxi_kai_thiki"
    assert d["synopsi"]["ana_kodiko"] == dict.fromkeys(d["synopsi"]["ana_kodiko"], 0)


def test_thiki_den_xwraei_sto_paxos(tmp_path: Path) -> None:
    """Θήκη 180 mm σε πλάκα 200 mm: με επικάλυψη 40 mm μένουν 160 mm."""
    m = Ifc()
    plaka = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΟΡΟΦΗΣ", PLAKA)
    m.opi(plaka, (900, 900, 2800, 1100, 1100, 2980), klasi="IfcVoidingFeature")
    m.stoixeio("IfcDiscreteAccessory", "ΘΗΚΗ", (900, 900, 2800, 1100, 1100, 2980))
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΣΑΛΟΝΙ", SPOT, **REC)
    a = exagogi(m.grapse(tmp_path))
    assert _kodikoi(a) == ["THIKI_DEN_XWRAEI"]  # εσωτερικός χώρος: χωρίς IP / IK
    assert "0.180 m" in a.dedomena["evrimata"][0]["perigrafi"]
    assert a.dedomena["fotistika"][0]["esoxi_klasi"] == "IfcVoidingFeature"
    # με μικρότερη επικάλυψη (π.χ. XC1) χωρά
    assert _kodikoi(exagogi(m.grapse(tmp_path), epikalypsi_m=0.015)) == []


def test_ip_xamilo_kai_esoxi_xoris_thiki(tmp_path: Path) -> None:
    m = Ifc()
    plaka = m.stoixeio("IfcSlab", "ΣΤΕΓΑΣΤΡΟ_ΕΙΣΟΔΟΥ", PLAKA)
    m.opi(plaka, OPI)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΕΙΣΟΔΟΣ", SPOT, Pset_ElectricalDeviceCommon={"IP_Code": "IP20"}, **REC)
    a = exagogi(m.grapse(tmp_path))
    assert _kodikoi(a) == ["XWNEYTO_XWRIS_THIKI", "IP_XAMHLO", "IK_LEIPEI"]
    g = a.dedomena["fotistika"][0]
    assert (g["foreas"]["eidos"], g["katastasi"]) == ("stegastro", "me_esoxi")


def test_xoris_forea_kai_xoris_geometria(tmp_path: Path) -> None:
    """Απλίκα τοίχου (καμία πλάκα από πάνω) και φωτιστικό χωρίς σχήμα: καταγράφονται, χωρίς εύρημα εσοχής."""
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ", PLAKA)
    m.stoixeio("IfcLightFixture", "ΑΠΛΙΚΑ", (3000, 0, 1500, 3100, 100, 1600))
    m.stoixeio("IfcLightFixture", "ΚΑΤΩ_ΑΠΟ_ΠΛΑΚΑ_ΜΑΚΡΙΑ", (900, 900, 1000, 1100, 1100, 1100))
    m.stoixeio("IfcLightFixture", "ΠΑΝΩ_ΣΤΗΝ_ΠΛΑΚΑ", (900, 900, 3000, 1100, 1100, 3050))
    m.stoixeio("IfcLightFixture", "ΧΩΡΙΣ_ΣΧΗΜΑ", None, Pset_LightFixtureTypeCommon={"IsExternal": True})
    d = exagogi(m.grapse(tmp_path)).dedomena
    kat = {g["onoma"]: g["katastasi"] for g in d["fotistika"]}
    assert kat == {
        "ΑΠΛΙΚΑ": "xoris_forea",
        "ΚΑΤΩ_ΑΠΟ_ΠΛΑΚΑ_ΜΑΚΡΙΑ": "xoris_forea",
        "ΠΑΝΩ_ΣΤΗΝ_ΠΛΑΚΑ": "xoris_forea",
        "ΧΩΡΙΣ_ΣΧΗΜΑ": "xoris_geometria",
    }
    assert [e["kodikos"] for e in d["evrimata"]] == ["IP_LEIPEI", "IK_LEIPEI"]  # IsExternal χωρίς IP / IK


def test_opi_xoris_geometria_kai_keno_ifc(tmp_path: Path) -> None:
    m = Ifc()
    plaka = m.stoixeio("IfcSlab", "ΠΛΑΚΑ", PLAKA)
    m.opi(plaka, OPI)
    op = m.stoixeio("IfcOpeningElement", "ΟΠΗ_ΧΩΡΙΣ", None)
    ifcopenshell.api.feature.add_feature(m.f, feature=op, element=plaka)
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert d["anafores"] == [
        "XWN-OPI-XWRIS-SXHMA: 1 οπές χωρίς γεωμετρία δεν ελέγχθηκαν",
        "XWN-XWRIS: το IFC δεν έχει IfcLightFixture",
    ]


def test_ntetermismos_grapse_md(tmp_path: Path) -> None:
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ|1", SPOT, **REC)
    ifc = m.grapse(tmp_path)
    a, b = exagogi(ifc), exagogi(ifc)
    assert a.periexomeno == b.periexomeno
    assert a.md == b.md
    grammena = grapse(a, tmp_path / "exodos")
    assert [p.name for p in grammena] == [ARXEIO, ARXEIO_MD, f"{ARXEIO}.sha256"]
    assert json.loads(grammena[0].read_bytes()) == a.dedomena
    assert grammena[2].read_text(encoding="ascii") == f"{a.sha256}  {ARXEIO}\n"
    md = grammena[1].read_text(encoding="utf-8")
    assert "ΣΠΟΤ\\|1" in md
    assert "XWNEYTO_XWRIS_ESOXH" in md
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "public")
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den_yparxei.ifc")


@pytest.mark.parametrize(
    ("kodikos", "anamenomeno"),
    [("IP65", (6, 5)), ("ip44", (4, 4)), ("IPX4", (0, 4)), ("IP 2X", (2, 0)), ("", None), (None, None), ("65", None)],
)
def test_vathmos_ip(kodikos: str | None, anamenomeno: tuple[int, int] | None) -> None:
    assert vathmos_ip(kodikos) == anamenomeno


def test_eidos_forea() -> None:
    class P:
        def __init__(self, name: str | None, objecttype: str | None = None) -> None:
            self.Name, self.ObjectType = name, objecttype

    assert eidos_forea(P("Πλάκα εξώστη")) == "exostis"
    assert eidos_forea(P(None, "ΣΤΕΓΑΣΤΡΟ")) == "stegastro"
    assert eidos_forea(P("ΠΛΑΚΑ_ΟΡΟΦΗΣ")) == "plaka"


def test_typos_stiriksis_leipei_eidopoiisi_xwris_sfalma(tmp_path: Path) -> None:
    """Χωρίς LightFixtureMountingType: μόνο προειδοποίηση, όχι σφάλμα οπής / θήκης. SURFACE: κανένας έλεγχος."""
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΑΓΝΩΣΤΟ", SPOT)
    m.stoixeio(
        "IfcLightFixture", "ΣΠΟΤ_ΕΠΙΦΑΝΕΙΑΣ", SPOT, Pset_LightFixtureTypeCommon={"LightFixtureMountingType": "SURFACE"}
    )
    a = exagogi(m.grapse(tmp_path), "P04")
    d = a.dedomena
    assert epikyrosi(d) == []
    # κανένα σφάλμα οπής / θήκης· IP και IK λείπουν και στα δύο (φορέας εξώστης ⇒ εξωτερικός χώρος, #106)
    assert _kodikoi(a) == ["IP_LEIPEI", "IP_LEIPEI", "IK_LEIPEI", "IK_LEIPEI", "TYPOS_STIRIKSIS_LEIPEI"]
    ana = {(e["kodikos"], e["onoma"]) for e in d["evrimata"]}
    for onoma in ("ΣΠΟΤ_ΑΓΝΩΣΤΟ", "ΣΠΟΤ_ΕΠΙΦΑΝΕΙΑΣ"):
        assert ("IP_LEIPEI", onoma) in ana and ("IK_LEIPEI", onoma) in ana
    assert ("TYPOS_STIRIKSIS_LEIPEI", "ΣΠΟΤ_ΑΓΝΩΣΤΟ") in ana
    assert all(e["varytita"] == "proeidopoiisi" for e in d["evrimata"])
    g = {x["onoma"]: x for x in d["fotistika"]}
    plaka = g["ΣΠΟΤ_ΑΓΝΩΣΤΟ"]["foreas"]["global_id"]
    for onoma, katastasi in (("ΣΠΟΤ_ΑΓΝΩΣΤΟ", "xoris_typo"), ("ΣΠΟΤ_ΕΠΙΦΑΝΕΙΑΣ", "oxi_xoneuto")):
        x = g[onoma]
        assert (x["katastasi"], x["ektos"], x["esoxi"], x["thiki"]) == (katastasi, True, None, None)
        assert x["foreas"]["global_id"] == plaka
        assert (x["foreas"]["onoma"], x["foreas"]["eidos"]) == ("ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", "exostis")
        assert x["foreas"]["paxos_m"] == pytest.approx(0.2)
    assert (d["synopsi"]["me_forea"], d["synopsi"]["me_esoxi"], d["synopsi"]["me_thiki"]) == (2, 0, 0)


def test_epifaneias_me_ip_ik_kato_apo_stegastro(tmp_path: Path) -> None:
    """SURFACE με IP / IK: φορέας στέγαστρο, εξωτερικό, κανένα εύρημα."""
    m = Ifc()
    m.stoixeio("IfcSlab", "ΣΤΕΓΑΣΤΡΟ", PLAKA)
    m.stoixeio(
        "IfcLightFixture",
        "ΑΠΛΙΚΑ",
        SPOT,
        Pset_LightFixtureTypeCommon={"LightFixtureMountingType": "SURFACE"},
        **IP_IK,
    )
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert d["evrimata"] == []
    x = d["fotistika"][0]
    assert (x["katastasi"], x["ektos"], x["foreas"]["eidos"]) == ("oxi_xoneuto", True, "stegastro")


def test_entoli_xoneuta(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Η εντολή `xoneuta`: κωδικός 1 με σφάλμα, 0 χωρίς, 2 σε κακή είσοδο, χωρίς αντικατάσταση χωρίς --force."""
    from pagonis_bim.cli import main

    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_1_11_1", SPOT, **REC)
    kako = m.grapse(tmp_path)
    ex = tmp_path / "ex"
    assert main(["xoneuta", str(kako), str(ex), "--anatheorisi", "P04"]) == 1
    assert "σφάλματα 2" in capsys.readouterr().out
    d = json.loads((ex / "xoneuta.json").read_text(encoding="utf-8"))
    assert d["pigi_ifc"]["anatheorisi"] == "P04" and (ex / "xoneuta.md").is_file()
    assert main(["xoneuta", str(kako), str(ex)]) == 2  # υπάρχει ήδη
    assert "--force" in capsys.readouterr().err
    assert main(["xoneuta", str(kako), str(ex), "--force"]) == 1
    assert main(["xoneuta", str(kako), str(tmp_path / "public" / "x")]) == 2
    assert main(["xoneuta", str(tmp_path / "den.ifc"), str(tmp_path / "y")]) == 2
    assert main(["xoneuta", str(kako), str(tmp_path / "z"), "--epikalypsi-m", "-1"]) == 2

    kalo_dir = tmp_path / "kalo"
    kalo_dir.mkdir()
    m2 = Ifc()
    plaka = m2.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m2.opi(plaka, OPI)
    m2.stoixeio("IfcJunctionBox", "ΘΗΚΗ_ΣΠΟΤ", OPI)
    m2.stoixeio("IfcLightFixture", "ΣΠΟΤ_1_11_1", SPOT, **IP_IK, **REC)
    assert main(["xoneuta", str(m2.grapse(kalo_dir)), str(tmp_path / "w")]) == 0


def test_entoli_mi_ifc_kai_idio_arxeio(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Αρχείο που δεν είναι IFC ⇒ 2 χωρίς traceback· έξοδος πάνω στο IFC εισόδου ⇒ 2, ακόμα και με --force."""
    from pagonis_bim.cli import main

    keimeno = tmp_path / "keimeno.ifc"
    keimeno.write_text("δεν είναι IFC\n", encoding="utf-8")
    assert main(["xoneuta", str(keimeno), str(tmp_path / "a")]) == 2
    assert "xoneuta" in capsys.readouterr().err

    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_1_11_1", SPOT, **REC)
    fakelos = tmp_path / "ex"
    fakelos.mkdir()
    eisodos = m.grapse(fakelos).rename(fakelos / "xoneuta.json")  # το IFC λέγεται όπως η έξοδος
    prin = eisodos.read_bytes()
    for force in ([], ["--force"]):
        assert main(["xoneuta", str(eisodos), str(fakelos), *force]) == 2
        assert "πάνω στο IFC εισόδου" in capsys.readouterr().err
    assert eisodos.read_bytes() == prin


def test_entoli_den_elegxthikan(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Χωρίς τύπο στήριξης: «⚠ δεν ελέγχθηκε: N/M» στο stdout και στην αρχή του MD, den_elegxthikan στη σύνοψη."""
    from pagonis_bim.cli import main

    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΑΓΝΩΣΤΟ", SPOT)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΧΩΝΕΥΤΟ", SPOT, **REC)
    ex = tmp_path / "ex"
    assert main(["xoneuta", str(m.grapse(tmp_path)), str(ex)]) == 1
    assert "⚠ δεν ελέγχθηκε: 1/2" in capsys.readouterr().out
    d = json.loads((ex / "xoneuta.json").read_text(encoding="utf-8"))
    assert d["synopsi"]["den_elegxthikan"] == 1 and epikyrosi(d) == []
    md = (ex / "xoneuta.md").read_text(encoding="utf-8").splitlines()
    assert md[2].startswith("⚠ δεν ελέγχθηκε: 1/2")

    m2 = Ifc()
    m2.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m2.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΧΩΝΕΥΤΟ", SPOT, **REC)
    k = tmp_path / "k"
    k.mkdir()
    assert main(["xoneuta", str(m2.grapse(k)), str(tmp_path / "ex2")]) == 1
    assert "δεν ελέγχθηκε" not in capsys.readouterr().out
    assert "δεν ελέγχθηκε" not in (tmp_path / "ex2" / "xoneuta.md").read_text(encoding="utf-8")


def test_thiki_sygkrouetai_me_dokari(tmp_path: Path) -> None:
    """#106 βήμα 9: θήκη που μπαίνει μέσα σε δοκάρι → THIKI_SYGKROUSI_DOKARI· δοκάρι που απλώς ακουμπά ή είναι
    μακριά → τίποτα."""
    m = Ifc()
    plaka = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m.opi(plaka, OPI)
    m.stoixeio("IfcJunctionBox", "ΘΗΚΗ_ΣΠΟΤ", OPI)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_1_11_1", SPOT, **IP_IK, **REC)
    m.stoixeio("IfcBeam", "Δ_ΑΚΟΥΜΠΑ", (1100, 0, 2500, 1300, 2000, 3000))  # κοινή παρειά x = 1100
    m.stoixeio("IfcBeam", "Δ_ΜΑΚΡΙΑ", (1500, 0, 2500, 1700, 2000, 3000))
    assert _kodikoi(exagogi(m.grapse(tmp_path))) == []
    dokari = m.stoixeio("IfcBeam", "Δ_ΜΕΣΑ", (1000, 0, 2500, 1250, 2000, 3000))
    a = exagogi(m.grapse(tmp_path))
    assert _kodikoi(a) == ["THIKI_SYGKROUSI_DOKARI"]
    e = a.dedomena["evrimata"][0]
    assert e["varytita"] == "sfalma" and dokari.GlobalId in e["perigrafi"]
    assert a.dedomena["fotistika"][0]["dokaria"] == [dokari.GlobalId]
    assert a.dedomena["parametroi"]["anoxi_sygkrousis_m"] == pytest.approx(0.001)
    # με ανοχή μεγαλύτερη από την επικάλυψη (0,1 m) η σύγκρουση δεν μετρά
    assert _kodikoi(exagogi(m.grapse(tmp_path), anoxi_sygkrousis_m=0.2)) == []


def test_asyndetes_thyres_fotistikou_kai_thikis(tmp_path: Path) -> None:
    """#106 βήμα 5: κάθε IfcDistributionPort του φωτιστικού και της θήκης θέλει IfcRelConnectsPorts."""
    m = Ifc()
    plaka = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m.opi(plaka, OPI)
    thiki = m.stoixeio("IfcJunctionBox", "ΘΗΚΗ_ΣΠΟΤ", OPI)
    fot = m.stoixeio("IfcLightFixture", "ΣΠΟΤ_1_11_1", SPOT, **IP_IK, **REC)
    sys_ = ifcopenshell.api.system
    t_fot = sys_.add_port(m.f, element=fot)
    t_thiki_kato = sys_.add_port(m.f, element=thiki)
    t_thiki_pano = sys_.add_port(m.f, element=thiki)
    a = exagogi(m.grapse(tmp_path))
    assert _kodikoi(a) == ["THYRES_ASYNDETES"]
    e = a.dedomena["evrimata"][0]
    assert e["varytita"] == "sfalma"
    anamenomenes = sorted(str(t.GlobalId) for t in (t_fot, t_thiki_kato, t_thiki_pano))
    assert a.dedomena["fotistika"][0]["asyndetes_thyres"] == anamenomenes
    # φωτιστικό ↔ θήκη συνδεδεμένα, η πάνω θύρα της θήκης ακόμη ασύνδετη (σωλήνας που λείπει)
    sys_.connect_port(m.f, port1=t_fot, port2=t_thiki_kato)
    a = exagogi(m.grapse(tmp_path))
    assert a.dedomena["fotistika"][0]["asyndetes_thyres"] == [str(t_thiki_pano.GlobalId)]
    assert "1 ασύνδετη" in a.dedomena["evrimata"][0]["perigrafi"]
    agogos = m.stoixeio("IfcCableCarrierSegment", "ΣΩΛΗΝΑΣ", None)
    sys_.connect_port(m.f, port1=t_thiki_pano, port2=sys_.add_port(m.f, element=agogos))
    a = exagogi(m.grapse(tmp_path))
    assert _kodikoi(a) == [] and a.dedomena["fotistika"][0]["asyndetes_thyres"] == []
