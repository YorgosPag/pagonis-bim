"""ΗΛΕ-01 (#373): έλεγχος ηλεκτρολογικών από το IFC (συνθετικά IFC· το IFC μόνο διαβάζεται)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.group
import ifcopenshell.api.nest
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type

from pagonis_bim.cli import main
from pagonis_bim.ilektrika import Parametroi, elaxista, elegxos, elegxos_arxeiou


def _montelo(
    *, pinakas: bool = True, sxeseis: bool = True, kykloma: bool = True, phota: bool = True
) -> ifcopenshell.file:
    f = ifcopenshell.api.project.create_file(version="IFC4")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="p")
    zoni = ifcopenshell.api.root.create_entity(f, ifc_class="IfcZone", name="ΔΩΜΑΤΙΑ Α1")
    zoni.ObjectType = "ΔΩΜΑΤΙΑ_ΑΚΙΝΗΤΟΥ"
    sistima = ifcopenshell.api.root.create_entity(f, ifc_class="IfcDistributionSystem", name="Κύκλωμα 1")
    domatia: list[Any] = []
    for onoma in ("Α1-01", "Α1-02"):
        d = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name=onoma)
        d.ObjectType = "ΔΩΜΑΤΙΟ"
        domatia.append(d)
    ifcopenshell.api.group.assign_group(f, products=domatia, group=zoni)

    def stoixeio(klasi: str, onoma: str, xoros: Any) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        if sxeseis:
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=xoros)
        if kykloma:
            ifcopenshell.api.group.assign_group(f, products=[e], group=sistima)
        return e

    if phota:
        stoixeio("IfcLightFixture", "Φ1", domatia[0])
        stoixeio("IfcLightFixture", "Φ2", domatia[1])
    stoixeio("IfcOutlet", "Π1", domatia[0])
    if pinakas:
        stoixeio("IfcElectricDistributionBoard", "ΓΠ", domatia[0])
    return f


def _kodikoi(d: dict[str, Any]) -> list[str]:
    return [e["kodikos"] for e in d["evrimata"]]


def test_ola_kala_ektos_prizas_sto_domatio_2() -> None:
    d = elegxos(_montelo())
    # το Α1-02 δεν έχει πρίζα (προειδοποίηση, χωρίς πηγή)· ο πίνακας δεν έχει ΔΔΡ (προειδοποίηση)
    assert _kodikoi(d) == ["HLE-DDR", "HLE-ELLEIPSI"]
    assert d["sfalmata"] == 0
    assert d["proeidopoiiseis"] == 2
    assert d["stoixeia"] == {"IfcElectricDistributionBoard": 1, "IfcLightFixture": 2, "IfcOutlet": 1}
    assert d["akinita"][0]["pinakes"] == 1


def test_elaxisto_parametros_xoris_sfalma() -> None:
    d = elegxos(_montelo(), Parametroi(elaxista_ana_domatio={"IfcLightFixture": 1}))
    assert d["sfalmata"] == 0
    assert "HLE-ELLEIPSI" not in _kodikoi(d)


def test_elleipsi_proeidopoiisi_xoris_rhti_timi() -> None:
    """HLE-ELLEIPSI: ελάχιστο «χωρίς πηγή» (η προεπιλογή) ⇒ προειδοποίηση, όχι σφάλμα."""
    d = elegxos(_montelo())
    evrima = next(e for e in d["evrimata"] if e["kodikos"] == "HLE-ELLEIPSI")
    assert evrima["varytita"] == "proeidopoiisi"


def test_elleipsi_sfalma_me_rhti_timi_meletiti() -> None:
    """HLE-ELLEIPSI: ρητή τιμή του μελετητή (elaxista_me_pigi, π.χ. --elaxisto) ⇒ σφάλμα."""
    p = Parametroi(elaxista_ana_domatio={"IfcOutlet": 1}, elaxista_me_pigi=frozenset({"IfcOutlet"}))
    d = elegxos(_montelo(), p)
    evrima = next(e for e in d["evrimata"] if e["kodikos"] == "HLE-ELLEIPSI")
    assert evrima["varytita"] == "sfalma"
    assert d["sfalmata"] == 1


def test_ddr_proeidopoiisi_xoris_prostasia() -> None:
    d = elegxos(_montelo())
    evrima = next(e for e in d["evrimata"] if e["kodikos"] == "HLE-DDR")
    assert evrima["varytita"] == "proeidopoiisi"


def test_ddr_xoris_eyrima_otan_yparxei_prostasia() -> None:
    f = _montelo()
    pinakas = f.by_type("IfcElectricDistributionBoard")[0]
    ddr = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProtectiveDevice", name="ΔΔΡ")
    ddr.PredefinedType = "RESIDUALCURRENTCIRCUITBREAKER"
    ifcopenshell.api.aggregate.assign_object(f, products=[ddr], relating_object=pinakas)
    d = elegxos(f)
    assert "HLE-DDR" not in _kodikoi(d)


def test_ddr_typos_mono_sto_type_object_kai_nests() -> None:
    """Ροή Bonsai: ο τύπος ζει στο IfcProtectiveDeviceType και η διάταξη είναι εμφωλευμένη (IfcRelNests)."""
    f = _montelo()
    pinakas = f.by_type("IfcElectricDistributionBoard")[0]
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProtectiveDeviceType", name="ΔΔΡ 30mA")
    typos.PredefinedType = "EARTHLEAKAGECIRCUITBREAKER"
    ddr = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProtectiveDevice", name="ΔΔΡ")
    assert ddr.PredefinedType is None
    ifcopenshell.api.type.assign_type(f, related_objects=[ddr], relating_type=typos)
    ifcopenshell.api.nest.assign_object(f, related_objects=[ddr], relating_object=pinakas)
    assert "HLE-DDR" not in _kodikoi(elegxos(f))


def test_ddr_userdefined_apo_objecttype() -> None:
    f = _montelo()
    pinakas = f.by_type("IfcElectricDistributionBoard")[0]
    ddr = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProtectiveDevice", name="ΔΔΡ")
    ddr.PredefinedType = "USERDEFINED"
    ddr.ObjectType = "ResidualCurrentSwitch"
    ifcopenshell.api.aggregate.assign_object(f, products=[ddr], relating_object=pinakas)
    assert "HLE-DDR" not in _kodikoi(elegxos(f))
    ddr.ObjectType = "ΑΣΦΑΛΕΙΑ"
    evrima = next(e for e in elegxos(f)["evrimata"] if e["kodikos"] == "HLE-DDR")
    assert "ανάντη διάταξη" in evrima["keimeno"]


def test_xoris_pinaka() -> None:
    d = elegxos(_montelo(pinakas=False))
    assert "HLE-PINAKAS" in _kodikoi(d)
    assert "HLE-PINAKAS-AKINITO" in _kodikoi(d)


def test_xoris_sxeseis_xoron_mia_prosoxi() -> None:
    d = elegxos(_montelo(sxeseis=False))
    assert _kodikoi(d).count("HLE-SXESEIS") == 1
    assert "HLE-ELLEIPSI" not in _kodikoi(d)


def test_xoris_kykloma() -> None:
    d = elegxos(_montelo(kykloma=False))
    assert _kodikoi(d).count("HLE-KYKLOMA") == 3  # 2 φωτιστικά + 1 πρίζα (ο πίνακας δεν ζητά κύκλωμα)


def test_elaxista_parsing() -> None:
    assert elaxista(["IfcOutlet=2"]) == {"IfcOutlet": 2}
    try:
        elaxista(["foo"])
    except ValueError as e:
        assert "ΚΛΑΣΗ=πλήθος" in str(e)
    else:  # pragma: no cover
        raise AssertionError


def test_entoli_anafora_sha256_kai_prostasies(tmp_path: Path) -> None:
    ifc = tmp_path / "m.ifc"
    _montelo().write(str(ifc))
    prin = hashlib.sha256(ifc.read_bytes()).hexdigest()
    out = tmp_path / "a.json"
    assert main(["hle-elegxos", str(ifc), "--anafora", str(out)]) == 0  # χωρίς πηγή ⇒ μόνο προειδοποιήσεις
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["pigi_ifc"]["sha256"] == prin == hashlib.sha256(ifc.read_bytes()).hexdigest()
    assert d["parametroi"]["pigi"].startswith("χωρίς πηγή")
    assert d["parametroi"]["pigi_ddr"].startswith("ΥΑ Φ.Α΄50/12081/642/2006")
    assert main(["hle-elegxos", str(ifc), "--anafora", str(out)]) == 2  # δεν αντικαθιστά
    assert main(["hle-elegxos", str(ifc), "--anafora", str(out), "--force", "--elaxisto", "IfcOutlet=0"]) == 0
    assert main(["hle-elegxos", str(ifc), "--anafora", str(out), "--force", "--elaxisto", "IfcOutlet=5"]) == 1
    assert main(["hle-elegxos", str(ifc), "--anafora", str(ifc), "--force"]) == 2
    assert main(["hle-elegxos", str(tmp_path / "x.ifc")]) == 2
    assert elegxos_arxeiou(ifc)["sfalmata"] == 0


def test_entoli_ifc2x3_kodikos_2(tmp_path: Path) -> None:
    ifc = tmp_path / "palio.ifc"
    f = ifcopenshell.file(schema="IFC2X3")
    f.createIfcProject(ifcopenshell.guid.new(), None, "p")
    f.write(str(ifc))
    assert main(["hle-elegxos", str(ifc), "--anafora", str(tmp_path / "a.json")]) == 2
    assert not (tmp_path / "a.json").exists()
