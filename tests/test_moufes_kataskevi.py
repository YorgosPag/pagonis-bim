"""ΜΟΥΦ-01 κατασκευή: γωνίες, θύρες, οπές, μούφες σε συνθετικό IFC."""

from __future__ import annotations

import hashlib
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.element
import pytest

from pagonis_bim.cli import main
from pagonis_bim.moufes import elegxos
from pagonis_bim.moufes.kataskevi import _gid, kataskeui
from test_moufes_elegxos import KATAKORYFOS, Mont, _kodikoi, _pleyra
from test_moufes_spasimo import Z_SOLINAS

_ORIZONTIOS = _pleyra(0.0, 1.0, -1.0, -1.02)


def _gonia_mont() -> Mont:
    m = Mont()
    m.stoixeio("IfcPipeSegment", "Katakoryfos", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    m.stoixeio("IfcPipeSegment", "Orizontios", [_ORIZONTIOS], predefined_type="RIGIDSEGMENT")
    return m


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_gonia_me_megalyteri_diatomi_kai_thyres(tmp_path: Path) -> None:
    eis = _gonia_mont().grapse(tmp_path, "a.ifc")
    assert _kodikoi(elegxos(eis))["ΜΟΥΦ-Ε07"] == 1
    exo = tmp_path / "exodos" / "b.ifc"
    an = kataskeui(eis, exo)
    assert an["synolo"]["gonies"] == 1
    g = an["gonies"][0]
    assert g["diametros_m"] == pytest.approx(g["diametros_solina_m"] * 1.25, abs=1e-3)
    f = ifcopenshell.open(str(exo))
    fit = f.by_type("IfcPipeFitting")
    assert len(fit) == 1 and fit[0].PredefinedType == "BEND"
    assert len(f.by_type("IfcRelConnectsPorts")) == 4  # 2 συνδέσεις × 2 φορές (η api γράφει και τις δύο κατευθύνσεις)
    assert len(f.by_type("IfcDistributionSystem")) == 1
    assert f.by_type("IfcDistributionSystem")[0].PredefinedType == "STORMWATER"
    k = _kodikoi(elegxos(exo))
    assert "ΜΟΥΦ-Ε07" not in k and "ΜΟΥΦ-Ε06" not in k


def test_eisodos_den_allazei_kai_epanalipsi(tmp_path: Path) -> None:
    eis = _gonia_mont().grapse(tmp_path, "a.ifc")
    s0 = _sha(eis)
    exo = tmp_path / "o" / "b.ifc"
    an = kataskeui(eis, exo)
    assert _sha(eis) == s0
    exo2 = tmp_path / "o" / "c.ifc"
    an2 = kataskeui(exo, exo2)
    assert an2["synolo"]["gonies"] == 0 and an2["synolo"]["opes"] == 0
    assert _sha(exo) == an["exodos"]["sha256"]
    d = tmp_path / "o" / "d.ifc"
    assert kataskeui(eis, d)["gonies"] == an["gonies"]
    # ίδιο περιεχόμενο (η σειρά μελών των συνόλων μέσα στο STEP δεν είναι σταθερή)
    assert sorted(x.id() for x in ifcopenshell.open(str(d))) == sorted(x.id() for x in ifcopenshell.open(str(exo)))


def test_efthia_syndesi_xoris_exartima(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcPipeSegment", "A", [(-0.05, -0.05, 0.0, 0.05, 0.05, 1.0)], predefined_type="RIGIDSEGMENT")
    m.stoixeio("IfcPipeSegment", "B", [(-0.05, -0.05, -1.0, 0.05, 0.05, 0.0)], predefined_type="RIGIDSEGMENT")
    exo = tmp_path / "o" / "b.ifc"
    an = kataskeui(m.grapse(tmp_path, "a.ifc"), exo)
    assert an["synolo"]["gonies"] == 0 and an["synolo"]["efthies_syndeseis"] == 1
    assert len(ifcopenshell.open(str(exo)).by_type("IfcRelConnectsPorts")) == 2


def test_opi_kai_moufa_se_plaka(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcSlab", "Plaka", [(-2, -2, -0.2, 2, 2, 0)], predefined_type="FLOOR")
    m.stoixeio("IfcPipeSegment", "Solinas", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    eis = m.grapse(tmp_path, "a.ifc")
    assert _kodikoi(elegxos(eis))["ΜΟΥΦ-Ε01"] == 1
    exo = tmp_path / "o" / "b.ifc"
    an = kataskeui(eis, exo)
    assert an["synolo"]["opes"] == 1
    f = ifcopenshell.open(str(exo))
    opi = f.by_type("IfcOpeningElement")[0]
    assert opi.VoidsElements[0].RelatingBuildingElement.is_a("IfcSlab")
    moufa = next(e for e in f.by_type("IfcPipeFitting") if e.Name == "Μούφα διέλευσης")
    ps = ifcopenshell.util.element.get_psets(moufa)["Pagonis_MoufaDielefsis"]
    assert "πληροφορία μόνο" in ps["PyrasfaleiaSimeiosi"]
    k = _kodikoi(elegxos(exo))
    assert "ΜΟΥΦ-Ε01" not in k and "ΜΟΥΦ-Ε05" not in k and "ΜΟΥΦ-Ε04" not in k


def test_globalid_statheros_se_efthi_solina(tmp_path: Path) -> None:
    """#358 (σχόλιο συντονιστή): σε ευθύ σωλήνα (ένα σκέλος) το str(i) δεν μπαίνει στο _gid,
    ώστε το GlobalId οπής/μούφας να μένει ίδιο με πριν την προσθήκη του ελέγχου ανά σκέλος (#315)
    και να μη χάνεται η σύνδεση με BCF/ευρήματα σε κάθε επανεκτέλεση."""
    m = Mont()
    m.stoixeio("IfcSlab", "Plaka", [(-2, -2, -0.2, 2, 2, 0)], predefined_type="FLOOR")
    m.stoixeio("IfcPipeSegment", "Solinas", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    eis = m.grapse(tmp_path, "a.ifc")
    exo = tmp_path / "o" / "b.ifc"
    an = kataskeui(eis, exo)
    gid_solinas = ifcopenshell.guid.compress(hashlib.md5(b"Solinas").hexdigest())
    gid_plaka = ifcopenshell.guid.compress(hashlib.md5(b"Plaka").hexdigest())
    dielefsi = an["dielefseis"][0]
    assert dielefsi["opi"] == _gid("opi", gid_solinas, gid_plaka)
    assert dielefsi["moufa"] == _gid("moufa", gid_solinas, gid_plaka)


def test_opi_se_skelos_polygonikou_solina(tmp_path: Path) -> None:
    """#315 σημείο 2: η διέλευση ελέγχεται στο πραγματικό σκέλος, όχι στην ευθεία άκρο-σε-άκρο.

    Το Z_SOLINAS έχει 3 σκέλη (κατακόρυφο, οριζόντιο με μετατόπιση, κατακόρυφο). Η πλάκα τέμνει
    μόνο το οριζόντιο σκέλος (x στο [1.5, 2.5], z γύρω στο 2,69)· η ευθεία από άκρο σε άκρο του
    σωλήνα περνάει αλλού (x ≈ 0,63 στο ίδιο z) και δεν θα έβρισκε καμία διέλευση.
    """
    m = Mont()
    m.stoixeio("IfcSlab", "Plaka", [(1.5, -1.0, 2.5, 2.5, 1.0, 2.9)], predefined_type="FLOOR")
    m.stoixeio("IfcPipeSegment", "Z", Z_SOLINAS, predefined_type="RIGIDSEGMENT")
    eis = m.grapse(tmp_path, "a.ifc")
    exo = tmp_path / "o" / "b.ifc"
    an = kataskeui(eis, exo)
    assert an["synolo"]["opes"] == 1
    f = ifcopenshell.open(str(exo))
    assert len(f.by_type("IfcOpeningElement")) == 1
    opi = f.by_type("IfcOpeningElement")[0]
    assert opi.VoidsElements[0].RelatingBuildingElement.is_a("IfcSlab")


def test_ypar_opi_den_diplasiazetai(tmp_path: Path) -> None:
    m = Mont()
    m.plaka_me_opi((-0.07, -0.07, -0.2, 0.07, 0.07, 0.0))
    m.stoixeio("IfcPipeSegment", "Solinas", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    an = kataskeui(m.grapse(tmp_path, "a.ifc"), tmp_path / "o" / "b.ifc")
    assert an["synolo"]["opes"] == 0


def test_terminal_syndeetai(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcPipeSegment", "Solinas", [(-0.05, -0.05, 0.0, 0.05, 0.05, 1.0)], predefined_type="RIGIDSEGMENT")
    m.stoixeio("IfcWasteTerminal", "Sifoni", [(-0.1, -0.1, -0.1, 0.1, 0.1, 0.0)], predefined_type="FLOORTRAP")
    an = kataskeui(m.grapse(tmp_path, "a.ifc"), tmp_path / "o" / "b.ifc")
    assert an["synolo"]["termatika_syndedemena"] == 1


def test_idia_eisodos_kai_exodos(tmp_path: Path) -> None:
    eis = _gonia_mont().grapse(tmp_path, "a.ifc")
    with pytest.raises(ValueError, match="πάνω στο IFC"):
        kataskeui(eis, eis)


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = _gonia_mont().grapse(tmp_path, "a.ifc")
    exo = tmp_path / "n" / "b.ifc"
    assert main(["moufes-kataskevi", str(eis), str(exo)]) == 0
    assert "γωνίες 1" in capsys.readouterr().out
    assert (exo.parent / "moufes_kataskevi.json").is_file()
    assert main(["moufes-kataskevi", str(eis), str(exo)]) == 2  # υπάρχει ήδη
    assert main(["moufes-kataskevi", str(eis), str(tmp_path / "x.txt")]) == 2


def test_cli_idia_eisodos_kai_me_force(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = _gonia_mont().grapse(tmp_path, "a.ifc")
    s0 = _sha(eis)
    assert main(["moufes-kataskevi", str(eis), str(eis), "--force"]) == 2
    assert main(["moufes-kataskevi", str(eis), str(tmp_path / "." / "a.ifc"), "--force"]) == 2
    assert _sha(eis) == s0
    assert "ίδιο αρχείο" in capsys.readouterr().err
