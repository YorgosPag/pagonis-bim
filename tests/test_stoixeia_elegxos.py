"""ΣΤΟΙΧ-01 (ADR-0014): στοιχεία χωρίς σώμα ή όροφο και κουφώματα μέσα σε συμπαγή τοίχο, σε συνθετικό IFC."""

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
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.stoixeia.elegxos import KLASEIS, diadromes, elegxos

add_context: Any = ifcopenshell.api.context.add_context
add_axis: Any = ifcopenshell.api.geometry.add_axis_representation
Kouti = tuple[float, float, float, float, float, float]  # x, y, z, μήκος, πάχος, ύψος σε μ.


class Montelo:
    """Μικρό κτίριο σε χιλιοστά· `gonia` στρέφει όλα τα στοιχεία γύρω από τον z."""

    def __init__(self, gonia: float = 0.0) -> None:
        th = np.radians(gonia)
        self.strofi = np.eye(4)
        self.strofi[:2, :2] = [[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]]
        self.f: Any = ifcopenshell.api.project.create_file(version="IFC4X3")
        ergo = ifcopenshell.api.root.create_entity(self.f, ifc_class="IfcProject", name="ΣΤΟΙΧ")
        ifcopenshell.api.unit.assign_unit(self.f, length={"is_metric": True, "raw": "MILLIMETERS"})
        model = add_context(self.f, context_type="Model")
        self.ctx = {
            k: add_context(self.f, context_type="Model", context_identifier=k, target_view=o, parent=model)
            for k, o in (("Body", "MODEL_VIEW"), ("Axis", "GRAPH_VIEW"))
        }
        self.orofos = ifcopenshell.api.root.create_entity(self.f, ifc_class="IfcBuildingStorey", name="01")
        ifcopenshell.api.aggregate.assign_object(self.f, products=[self.orofos], relating_object=ergo)

    def neo(self, klasi: str, onoma: str, kouti: Kouti | None = None, *, orofos: bool = True) -> Any:
        e = ifcopenshell.api.root.create_entity(self.f, ifc_class=klasi, name=onoma)
        if orofos and klasi != "IfcOpeningElement":
            ifcopenshell.api.spatial.assign_container(self.f, products=[e], relating_structure=self.orofos)
        if kouti is not None:
            x, y, z, dx, dy, dz = kouti
            r = ifcopenshell.api.geometry.add_wall_representation(
                self.f, context=self.ctx["Body"], length=dx, height=dz, thickness=dy
            )
            ifcopenshell.api.geometry.assign_representation(self.f, product=e, representation=r)
            m = np.eye(4)
            m[:3, 3] = (x, y, z)
            ifcopenshell.api.geometry.edit_object_placement(self.f, product=e, matrix=self.strofi @ m)
        return e

    def opi(self, toixos: Any, kouti: Kouti, koufoma: Any | None = None) -> None:
        o = self.neo("IfcOpeningElement", "Ο", kouti)
        ifcopenshell.api.feature.add_feature(self.f, feature=o, element=toixos)
        if koufoma is not None:
            ifcopenshell.api.feature.add_filling(self.f, opening=o, element=koufoma)

    def grapse(self, fakelos: Path) -> Path:
        p = fakelos / "m.ifc"
        self.f.write(str(p))
        return p


def onomata(d: dict[str, Any], kanonas: str) -> list[str]:
    return sorted(x["onoma"] for x in d[kanonas])


def me_kommatia(m: Montelo) -> tuple[Any, list[Any]]:
    """Γονικός τοίχος χωρίς δικό του σώμα, με δύο κομμάτια: σωστό μοντέλο."""
    goneas = m.neo("IfcWall", "Τ1")
    k = [m.neo("IfcWall", f"Τ1.0{i}", (3.0 * i, 0, 0, 3.0, 0.1, 2.8), orofos=False) for i in (1, 2)]
    ifcopenshell.api.aggregate.assign_object(m.f, products=k, relating_object=goneas)
    return goneas, k


def test_goneas_me_kommatia_einai_sostos(tmp_path: Path) -> None:
    m = Montelo()
    me_kommatia(m)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert (d["lathi"], d["stoixeia"]) == (0, {"IfcWall": 3})


def test_script_sbinei_ta_kommatia_kai_afinei_ton_gonea(tmp_path: Path) -> None:
    m = Montelo()
    goneas, kommatia = me_kommatia(m)
    for k in kommatia:
        ifcopenshell.api.root.remove_product(m.f, product=k)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert [x["gid"] for x in d["xoris_soma"]] == [goneas.GlobalId]
    assert d["xoris_orofo"] == [] and d["lathi"] == 1


@pytest.mark.parametrize("klasi", KLASEIS)
def test_kathe_klasi_thelei_soma_kai_orofo(tmp_path: Path, klasi: str) -> None:
    m = Montelo()
    m.neo(klasi, "χωρίς σώμα")
    m.neo(klasi, "χωρίς όροφο", (0, 0, 0, 1.0, 0.1, 2.0), orofos=False)
    m.neo(klasi, "σωστό", (5.0, 0, 0, 1.0, 0.1, 2.0))
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert onomata(d, "xoris_soma") == ["χωρίς σώμα"]
    assert onomata(d, "xoris_orofo") == ["χωρίς όροφο"]


def test_mono_axonas_den_einai_soma(tmp_path: Path) -> None:
    m = Montelo()
    t = m.neo("IfcWall", "μόνο άξονας")
    r = add_axis(m.f, context=m.ctx["Axis"], axis=[(0.0, 0.0), (1.0, 0.0)])
    ifcopenshell.api.geometry.assign_representation(m.f, product=t, representation=r)
    assert onomata(elegxos(m.grapse(tmp_path), nimata=1), "xoris_soma") == ["μόνο άξονας"]


@pytest.mark.parametrize("gonia", [0.0, 30.0])
def test_koufoma_se_symtagi_toixo(tmp_path: Path, gonia: float) -> None:
    m = Montelo(gonia)
    t = m.neo("IfcWall", "Τ", (0, 0, 0, 8.0, 0.25, 2.8))
    m.neo("IfcWindow", "χωρίς τρύπα", (1.0, 0.05, 1.0, 1.0, 0.1, 1.2))
    swsto = m.neo("IfcWindow", "με τρύπα", (4.0, 0.05, 1.0, 1.0, 0.1, 1.2))
    m.opi(t, (4.0, -0.1, 1.0, 1.0, 0.5, 1.2), swsto)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert onomata(d, "koufoma_se_symtagi") == ["χωρίς τρύπα"] and d["koufoma_meriki_kalypsi"] == []
    x = d["koufoma_se_symtagi"][0]
    assert (x["kalypsi"], x["opi_ston_toixo"], x["toixos"]["onoma"]) == (1.0, False, "Τ")
    assert x["paxos_m"] == pytest.approx(0.25, abs=1e-3)
    assert x["ogkos_m3"] == pytest.approx(0.8 * 1.0 * 0.25, abs=1e-3)  # χωρίς την εσοχή των 10 εκ. γύρω γύρω


def test_tripa_ston_diplano_toixo_mono(tmp_path: Path) -> None:
    """Η σχέση κούφωμα–οπή υπάρχει, αλλά δεύτερος τοίχος στο ίδιο σημείο μένει συμπαγής."""
    m = Montelo()
    a = m.neo("IfcWall", "με οπή", (0, 0, 0, 4.0, 0.1, 2.8))
    m.neo("IfcWall", "συμπαγής", (0, 0.1, 0, 4.0, 0.15, 2.8))
    k = m.neo("IfcWindow", "Π", (1.0, 0.0, 1.0, 1.0, 0.25, 1.2))
    m.opi(a, (1.0, -0.1, 1.0, 1.0, 0.2, 1.2), k)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert [(x["onoma"], x["toixos"]["onoma"]) for x in d["koufoma_se_symtagi"]] == [("Π", "συμπαγής")]


def test_anokasi_grafetai_os_pliroforia(tmp_path: Path) -> None:
    """Τοίχος που κρύβει μόνο το πάνω μέρος του κουφώματος (κουτί ρολού) δεν είναι λάθος."""
    m = Montelo()
    t = m.neo("IfcWall", "Τ", (0, 0, 0, 4.0, 0.25, 2.8))
    k = m.neo("IfcWindow", "Π", (1.0, 0.05, 0.8, 1.0, 0.1, 1.6))
    m.opi(t, (1.0, -0.1, 0.8, 1.0, 0.5, 1.2), k)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert d["lathi"] == 0
    (x,) = d["koufoma_meriki_kalypsi"]
    assert x["opi_ston_toixo"] and x["perioxi"][1][0] == pytest.approx(0.75, abs=0.05)


def test_toixos_piso_apo_tin_porta_den_metra(tmp_path: Path) -> None:
    m = Montelo()
    m.neo("IfcWall", "πίσω", (0, 0.6, 0, 4.0, 0.1, 2.8))
    m.neo("IfcDoor", "Π", (1.0, 0.0, 0.0, 0.9, 0.1, 2.1))
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert (d["koufomata"], d["koufoma_se_symtagi"], d["koufoma_meriki_kalypsi"]) == (1, [], [])


def test_akmes_trigonon_metrane_mia_fora() -> None:
    """Ακτίνα πάνω στη διαγώνιο δύο τριγώνων βρίσκει μία επιφάνεια, όχι δύο."""
    t = np.array([[[0, 0, 1], [1, 0, 1], [1, 1, 1]], [[0, 0, 1], [1, 1, 1], [0, 1, 1]]], dtype=float)
    assert [v.tolist() for v, _ in diadromes(t, np.array([[0.5, 0.5], [2.0, 2.0]]))] == [[1.0], []]


def test_entoli_kodikoi_exodou(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    m = Montelo()
    m.neo("IfcWall", "Τ", (0, 0, 0, 4.0, 0.25, 2.8))
    p = m.grapse(tmp_path)
    assert main(["stoixeia-elegxos", "--nimata", "1", str(p)]) == 0
    proti = capsys.readouterr().out
    assert main(["stoixeia-elegxos", "--nimata", "1", str(p)]) == 0
    assert capsys.readouterr().out == proti  # ίδιο IFC ⇒ ίδιο αποτέλεσμα
    assert json.loads(proti)["pigi_ifc"]["arxeio"] == "m.ifc"
    m.neo("IfcColumn", "Κ")
    assert main(["stoixeia-elegxos", "--nimata", "1", str(m.grapse(tmp_path))]) == 1
    capsys.readouterr()
    assert main(["stoixeia-elegxos", str(tmp_path / "λείπει.ifc")]) == 2
    assert main(["stoixeia-elegxos", "--orio", "0", str(p)]) == 2
    olo = p.read_bytes()
    (tmp_path / "κομμένο.ifc").write_bytes(olo[: len(olo) * 3 // 10])
    assert main(["stoixeia-elegxos", str(tmp_path / "κομμένο.ifc")]) == 2
    adeio = Montelo().grapse(tmp_path)  # όροφος χωρίς κανένα στοιχείο
    assert main(["stoixeia-elegxos", str(adeio)]) == 2
    assert "✗ stoixeia-elegxos" in capsys.readouterr().err


def me_anoigma(m: Montelo, ypsos_opis: float, platos_opis: float = 1.0) -> None:
    """Κούφωμα 1,00 × 1,20 με άνω όριο στο 2,20, σε τοίχο 2,80 με οπή από την ποδιά (1,00) και πάνω."""
    t = m.neo("IfcWall", "Τ", (0, 0, 0, 5.0, 0.25, 2.8))
    m.neo("IfcSlab", "Π", (0, -1.0, 2.8, 5.0, 3.0, 0.15))
    k = m.neo("IfcWindow", "Κ", (1.0, 0.05, 1.0, 1.0, 0.15, 1.2))
    m.opi(t, (1.0, -0.1, 1.0, platos_opis, 0.5, ypsos_opis), k)


@pytest.mark.parametrize("gonia", [0.0, 30.0])
def test_keno_pano_apo_to_koufoma(tmp_path: Path, gonia: float) -> None:
    m = Montelo(gonia)
    me_anoigma(m, 1.8)  # η οπή φτάνει ως την πλάκα, 60 εκ. πάνω από το κούφωμα
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert [(x["onoma"], x["kena_m"]["pano"]) for x in d["keno_gyro_apo_koufoma"]] == [("Κ", 0.6)]
    assert d["lathi"] == 1


def test_sosto_anoigma_kai_armos(tmp_path: Path) -> None:
    m = Montelo()
    me_anoigma(m, 1.22, 1.02)  # 2 εκ. αρμός: μέσα στην ανοχή των 5 εκ.
    p = m.grapse(tmp_path)
    assert elegxos(p, nimata=1)["keno_gyro_apo_koufoma"] == []
    assert elegxos(p, nimata=1, anoxi_kenou=0.01)["keno_gyro_apo_koufoma"][0]["kena_m"]["dexia"] == pytest.approx(0.02)


def test_dokos_pano_apo_to_koufoma_kleinei_to_keno(tmp_path: Path) -> None:
    m = Montelo()
    me_anoigma(m, 1.8)
    m.neo("IfcBeam", "Δ", (0.5, 0, 2.2, 2.0, 0.25, 0.6))
    assert elegxos(m.grapse(tmp_path), nimata=1)["lathi"] == 0


def test_lepti_lorida_me_keno_piso_tis_den_kleinei_to_anoigma(tmp_path: Path) -> None:
    """Λωρίδα 3 εκ. πάνω από το κούφωμα και μετά κενό: δεν είναι πρέκι. Με δοκάρι κολλητά πίσω της, κλείνει."""
    m = Montelo()
    me_anoigma(m, 1.8)
    m.neo("IfcWall", "Λ", (0.9, 0, 2.2, 1.2, 0.25, 0.03))
    (x,) = elegxos(m.grapse(tmp_path), nimata=1)["keno_gyro_apo_koufoma"]
    assert x["kena_m"]["pano"] == pytest.approx(0.57)
    m.neo("IfcBeam", "Δ", (0.5, 0, 2.23, 2.0, 0.25, 0.6))
    assert elegxos(m.grapse(tmp_path), nimata=1)["lathi"] == 0


def test_koufoma_poy_proexei_apo_ton_toixo_den_einai_keno(tmp_path: Path) -> None:
    """Το μεγαλύτερο μέρος του πάχους βρίσκεται έξω από τον τοίχο, στη ζώνη της μόνωσης."""
    m = Montelo()
    t = m.neo("IfcWall", "Τ", (0, 0, 0, 5.0, 0.25, 2.8))
    k = m.neo("IfcWindow", "Κ", (1.0, -0.12, 1.0, 1.0, 0.2, 1.2))
    m.opi(t, (1.0, -0.1, 1.0, 1.0, 0.5, 1.2), k)
    assert elegxos(m.grapse(tmp_path), nimata=1)["keno_gyro_apo_koufoma"] == []


def test_dyo_koufomata_sto_idio_anoigma(tmp_path: Path) -> None:
    """Ζευγάρι κολλητών κουφωμάτων σε μία οπή: το ένα κλείνει την πλευρά του άλλου."""
    m = Montelo(30.0)
    t = m.neo("IfcWall", "Τ", (0, 0, 0, 5.0, 0.25, 2.8))
    k = [m.neo("IfcWindow", f"Κ{i}", (1.0 + i, 0.05, 1.0, 1.0, 0.15, 1.2)) for i in (0, 1)]
    m.opi(t, (1.0, -0.1, 1.0, 2.0, 0.5, 1.2), k[0])
    assert elegxos(m.grapse(tmp_path), nimata=1)["keno_gyro_apo_koufoma"] == []
    m.f.remove(k[1])
    (x,) = elegxos(m.grapse(tmp_path), nimata=1)["keno_gyro_apo_koufoma"]
    assert x["onoma"] == "Κ0" and max(x["kena_m"].values()) == pytest.approx(1.0)


def test_opi_mono_ston_gonea_einai_pliroforia(tmp_path: Path) -> None:
    """Η οπή του γονικού κόβει τα κομμάτια (IFC), αλλά γράφεται: δεν τη διαβάζουν όλα τα προγράμματα."""
    m = Montelo()
    goneas, kommatia = me_kommatia(m)
    k = m.neo("IfcWindow", "Κ", (4.0, 0.0, 1.0, 1.0, 0.1, 1.2))
    m.opi(goneas, (4.0, -0.1, 1.0, 1.0, 0.3, 1.2), k)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert [(x["gid"], x["koufomata"]) for x in d["opi_mono_ston_gonea"]] == [(goneas.GlobalId, ["Κ"])]
    assert d["koufoma_se_symtagi"] == [] and d["lathi"] == 0
    m.f.by_type("IfcRelVoidsElement")[0].RelatingBuildingElement = kommatia[0]
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert d["opi_mono_ston_gonea"] == [] and d["lathi"] == 0


def strosi(m: Montelo, e: Any, koutia: list[Kouti], *, xoris: tuple[int, ...] = ()) -> Any:
    """Σώμα από κουτιά που ακουμπούν, σε ένα στοιχείο (πλέγμα IfcTriangulatedFaceSet).

    `xoris`: όψεις που λείπουν από κάθε κουτί (0 κάτω, 1 πάνω, 2–5 πλαϊνές), για ανοιχτό πλέγμα."""
    opseis = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    items = []
    for x, y, z, dx, dy, dz in koutia:
        g = [(x + a * dx, y + b * dy, z + c * dz) for c in (0, 1) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
        t = [q for i, (a, b, c, d) in enumerate(opseis) if i not in xoris for q in ((a, b, c), (a, c, d))]
        simeia = m.f.create_entity("IfcCartesianPointList3D", [[1000.0 * float(v) for v in p] for p in g])
        items.append(
            m.f.create_entity("IfcTriangulatedFaceSet", Coordinates=simeia, CoordIndex=[[i + 1 for i in q] for q in t])
        )
    r = m.f.create_entity("IfcShapeRepresentation", m.ctx["Body"], "Body", "Tessellation", items)
    ifcopenshell.api.geometry.assign_representation(m.f, product=e, representation=r)
    ifcopenshell.api.geometry.edit_object_placement(m.f, product=e, matrix=m.strofi)
    return e


def test_toixos_apo_kommatia_poy_akoympoyn_den_einai_keno(tmp_path: Path) -> None:
    """(α) Σωστό κούφωμα, ο τοίχος δεξιά είναι δύο κουτιά (0,20 + 2,80) κολλητά στο ίδιο στοιχείο."""
    m = Montelo()
    k = m.neo("IfcWindow", "Κ", (1.0, 0.05, 1.0, 1.0, 0.15, 1.2))
    a = (0.0, 0.0, 0.0, 1.0, 0.25, 2.8)
    koutia = [a, (2.0, 0, 0, 0.2, 0.25, 2.8), (2.2, 0, 0, 2.8, 0.25, 2.8), (1.0, 0, 2.2, 1.0, 0.25, 0.6)]
    strosi(m, m.neo("IfcWall", "Τ"), [*koutia, (1.0, 0, 0, 1.0, 0.25, 1.0)])
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert (d["lathi"], d["koufomata"], k.Name) == (0, 1, "Κ")


@pytest.mark.parametrize("gonia", [0.0, 30.0])
def test_plaka_me_dyo_stroseis_den_kryvei_to_keno(tmp_path: Path, gonia: float) -> None:
    """(β) Κενό 0,60 πάνω από το κούφωμα, η πλάκα είναι δύο στρώσεις κολλητές στο ίδιο στοιχείο."""
    m = Montelo(gonia)
    t = m.neo("IfcWall", "Τ", (0, 0, 0, 5.0, 0.25, 2.8))
    k = m.neo("IfcWindow", "Κ", (1.0, 0.05, 1.0, 1.0, 0.15, 1.2))
    m.opi(t, (1.0, -0.1, 1.0, 1.0, 0.5, 1.8), k)
    strosi(m, m.neo("IfcSlab", "Π"), [(0, -1.0, 2.8, 5.0, 3.0, 0.05), (0, -1.0, 2.85, 5.0, 3.0, 0.15)])
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert [x["kena_m"]["pano"] for x in d["keno_gyro_apo_koufoma"]] == [0.6] and d["lathi"] == 1


def test_symtagis_toixos_me_stroseis(tmp_path: Path) -> None:
    """(γ) Παράθυρο χωρίς τρύπα σε τοίχο με στρώσεις 5 + 20 + 5 στο ίδιο στοιχείο: ίδιο εύρημα με ένα κουτί 30 εκ."""
    m = Montelo()
    m.neo("IfcWindow", "Κ", (1.0, 0.1, 1.0, 1.0, 0.1, 1.2))
    s = [(0.0, y, 0.0, 4.0, dy, 2.8) for y, dy in ((0.0, 0.05), (0.05, 0.2), (0.25, 0.05))]
    strosi(m, m.neo("IfcWall", "Τ"), s)
    (x,) = elegxos(m.grapse(tmp_path), nimata=1)["koufoma_se_symtagi"]
    assert x["kalypsi"] == 1.0 and x["paxos_m"] == pytest.approx(0.3, abs=1e-3)


@pytest.mark.parametrize("xoris", [(1,), (0,), (2, 3)])
def test_anoixto_plegma_plakas_den_kryvei_to_keno(tmp_path: Path, xoris: tuple[int, ...]) -> None:
    """Λωρίδα 3 εκ., μετά κενό 0,57 και πλάκα με πλέγμα που δεν κλείνει: το κενό φαίνεται."""
    m = Montelo()
    t = m.neo("IfcWall", "Τ", (0, 0, 0, 5.0, 0.25, 2.8))
    m.neo("IfcWall", "Λ", (0.9, 0, 2.2, 1.2, 0.25, 0.03))
    k = m.neo("IfcWindow", "Κ", (1.0, 0.05, 1.0, 1.0, 0.15, 1.2))
    m.opi(t, (1.0, -0.1, 1.0, 1.0, 0.5, 1.8), k)
    strosi(m, m.neo("IfcSlab", "Π"), [(0, -1.0, 2.8, 5.0, 3.0, 0.18)], xoris=xoris)
    (x,) = elegxos(m.grapse(tmp_path), nimata=1)["keno_gyro_apo_koufoma"]
    assert x["kena_m"]["pano"] >= 0.57 - 1e-3


def miden_ypsos(e: Any) -> None:
    """Σώμα με ύψος εξώθησης 0: υπάρχει στο IFC, αλλά δεν βγάζει τρίγωνα."""
    e.Representation.Representations[0].Items[0].Depth = 0.0


@pytest.mark.parametrize("poio", ["Τ", "Κ"])
def test_soma_xoris_trigona_einai_lathos(tmp_path: Path, poio: str) -> None:
    m = Montelo()
    e = {
        "Τ": m.neo("IfcWall", "Τ", (0, 0, 0, 5.0, 0.25, 2.8)),
        "Κ": m.neo("IfcWindow", "Κ", (1.0, 0.05, 1, 1, 0.1, 1.2)),
    }
    assert onomata(elegxos(m.grapse(tmp_path), nimata=1), "koufoma_se_symtagi") == ["Κ"]
    miden_ypsos(e[poio])
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert onomata(d, "soma_xoris_trigona") == [poio]
    assert (d["lathi"], d["koufomata"], d["xoris_soma"], d["soma_olo_opi"]) == (1, 1, [], [])


def test_toixos_poy_ton_kovei_olon_i_opi_grafetai_xorista(tmp_path: Path) -> None:
    m = Montelo()
    t = m.neo("IfcWall", "Τ", (0, 0, 0, 2.0, 0.25, 2.8))
    m.opi(t, (0, 0, 0, 2.0, 0.25, 2.8))
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert (onomata(d, "soma_olo_opi"), d["soma_xoris_trigona"], d["lathi"]) == (["Τ"], [], 0)


@pytest.mark.parametrize(("ypsos", "keno"), [(2.8, 0.7), (3.0, 0.9), (3.2, None), (4.0, None)])
def test_keno_os_tin_plaka_den_kryvetai_oso_megalonei(tmp_path: Path, ypsos: float, keno: float | None) -> None:
    """Πόρτα 2,10 με οπή ως την πλάκα: λάθος σε κάθε ύψος τοίχου, και πάνω από το 1 μ. (`null`)."""
    m = Montelo()
    t = m.neo("IfcWall", "Τ", (0, 0, 0, 5.0, 0.25, ypsos))
    m.neo("IfcSlab", "κάτω", (0, -1.0, -0.2, 5.0, 3.0, 0.2))
    m.neo("IfcSlab", "πάνω", (0, -1.0, ypsos, 5.0, 3.0, 0.2))
    p = m.neo("IfcDoor", "Π", (1.0, 0.05, 0.0, 1.0, 0.1, 2.1))
    m.opi(t, (1.0, -0.1, 0.0, 1.0, 0.5, ypsos), p)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert [x["kena_m"]["pano"] for x in d["keno_gyro_apo_koufoma"]] == [keno]
    assert (d["lathi"], d["koufoma_se_anoixto"]) == (1, [])


def test_koufoma_xoris_opi_sto_anoixto_einai_pliroforia(tmp_path: Path) -> None:
    """Ίδια πόρτα ανάμεσα σε δύο τοίχους, χωρίς οπή και χωρίς τίποτα από πάνω."""
    m = Montelo()
    m.neo("IfcSlab", "κάτω", (0, -1.0, -0.2, 5.0, 3.0, 0.2))
    m.neo("IfcWall", "Α", (0, 0, 0, 1.0, 0.25, 4.0))
    m.neo("IfcWall", "Δ", (2.0, 0, 0, 3.0, 0.25, 4.0))
    m.neo("IfcDoor", "Π", (1.0, 0.05, 0.0, 1.0, 0.1, 2.1))
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert (d["lathi"], d["keno_gyro_apo_koufoma"]) == (0, [])
    assert [x["kena_m"]["pano"] for x in d["koufoma_se_anoixto"]] == [None]


def me_gonia(m: Montelo, *, W1: bool = True, arxi: float = 0.0) -> None:
    """Δύο τοίχοι σε γωνία χωρίς κολόνα. Το W1 φτάνει ως τη γωνία, το W2 ξεκινά `arxi` μ. μετά από αυτήν."""
    a = m.neo("IfcWall", "Α", (0, 0, 0, 4.0, 0.25, 2.8))
    b = m.neo("IfcWall", "Β", (4.0, 0, 0, 0.25, 4.0, 2.8))
    k1 = m.neo("IfcWindow", "W1", (2.5, 0.05, 1.0, 1.5, 0.10, 1.2)) if W1 else None
    m.opi(a, (2.5, -0.1, 1.0, 1.5, 0.45, 1.2), k1)
    k2 = m.neo("IfcWindow", "W2", (4.05, arxi, 1.0, 0.10, 1.5, 1.2))
    m.opi(b, (3.9, 0.0, 1.0, 0.45, 1.5 + arxi, 1.2), k2)


@pytest.mark.parametrize("gonia", [0.0, 30.0])
def test_goniako_parathyro_xoris_kolona_einai_pliroforia(tmp_path: Path, gonia: float) -> None:
    m = Montelo(gonia)
    me_gonia(m)
    p = m.grapse(tmp_path)
    d = elegxos(p, nimata=1)
    assert (d["lathi"], d["keno_gyro_apo_koufoma"], d["koufoma_se_anoixto"]) == (0, [], [])
    (x,) = d["koufoma_se_gonia"]
    assert (x["onoma"], x["kena_m"]["aristera"], x["gonia"]["aristera"]["onoma"]) == ("W2", None, "W1")
    d = elegxos(p, nimata=1, gonia=0.05)  # οι άκρες απέχουν 7 εκ. στην κάτοψη: παράμετρος, όχι σταθερά
    assert (d["lathi"], d["koufoma_se_gonia"], d["parametroi"]["gonia_m"]) == (1, [], 0.05)


def test_goniako_parathyro_xoris_to_diplano_tou_menei_lathos(tmp_path: Path) -> None:
    m = Montelo()
    me_gonia(m, W1=False)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert (d["lathi"], onomata(d, "keno_gyro_apo_koufoma"), d["koufoma_se_gonia"]) == (1, ["W2"], [])


def test_goniako_parathyro_makria_apo_ti_gonia_menei_lathos(tmp_path: Path) -> None:
    m = Montelo()
    me_gonia(m, arxi=0.6)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert "W2" in onomata(d, "keno_gyro_apo_koufoma") and d["koufoma_se_gonia"] == []


# κουφώματα στη μέση, στην εξωτερική ή στην εσωτερική παρειά
@pytest.mark.parametrize(
    "y1, x2, kolona",
    [
        (0.05, 4.05, 0.25),
        (0.05, 4.05, 0.35),
        (0.0, 4.15, 0.25),
        (0.0, 4.15, 0.35),
        (0.15, 4.0, 0.30),
        (0.15, 4.0, 0.40),
        (0.15, 4.0, 0.50),
    ],
)
def test_kolona_gonias_poy_leipei_menei_lathos(tmp_path: Path, kolona: float, y1: float, x2: float) -> None:
    m = Montelo()
    a = m.neo("IfcWall", "Α", (0, 0, 0, 4.0, 0.25, 2.8))
    b = m.neo("IfcWall", "Β", (4.0, kolona, 0, 0.25, 4.0, 2.8))
    k1 = m.neo("IfcWindow", "W1", (2.5, y1, 1.0, 1.5, 0.10, 1.2))
    m.opi(a, (2.5, -0.1, 1.0, 1.5, 0.45, 1.2), k1)
    k2 = m.neo("IfcWindow", "W2", (x2, kolona, 1.0, 0.10, 1.5, 1.2))
    m.opi(b, (3.9, kolona, 1.0, 0.45, 1.5, 1.2), k2)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert (d["lathi"], onomata(d, "keno_gyro_apo_koufoma"), d["koufoma_se_gonia"]) == (2, ["W1", "W2"], [])


def test_goniaka_akmi_me_akmi_xoris_kolona_einai_pliroforia(tmp_path: Path) -> None:
    """Το W2 ξεκινά εκεί που τελειώνει το πάχος του W1: μόνο επαφή, με τις άκρες ενωμένες."""
    m = Montelo()
    a = m.neo("IfcWall", "Α", (0, 0, 0, 4.0, 0.25, 2.8))
    b = m.neo("IfcWall", "Β", (4.0, 0, 0, 0.25, 4.0, 2.8))
    k1 = m.neo("IfcWindow", "W1", (2.5, 0.05, 1.0, 1.5, 0.10, 1.2))
    m.opi(a, (2.5, -0.1, 1.0, 1.5, 0.45, 1.2), k1)
    k2 = m.neo("IfcWindow", "W2", (4.0, 0.15, 1.0, 0.10, 1.5, 1.2))
    m.opi(b, (3.9, 0.0, 1.0, 0.45, 1.65, 1.2), k2)
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert (d["lathi"], onomata(d, "koufoma_se_gonia")) == (0, ["W1", "W2"])


def test_goniako_parathyro_me_keno_se_alli_plevra_menei_lathos(tmp_path: Path) -> None:
    """Η γωνία συγχωρεί μόνο τη δική της πλευρά: κενό 30 εκ. στην άλλη άκρη του W2 μένει λάθος."""
    m = Montelo()
    me_gonia(m)
    m.opi(next(t for t in m.f.by_type("IfcWall") if t.Name == "Β"), (3.9, 1.4, 1.0, 0.45, 0.4, 1.2))
    d = elegxos(m.grapse(tmp_path), nimata=1)
    assert (d["lathi"], onomata(d, "keno_gyro_apo_koufoma")) == (1, ["W2"])
    assert onomata(d, "koufoma_se_gonia") == ["W2"]
