"""3D-ΕΠΙΚ-01 (#107): εντολή `opseis` σε συνθετικό IFC (πλάκα + κέλυφος χρώματος 5 χιλ., δύο όροφοι)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import pytest

from pagonis_bim.cli import main
from pagonis_bim.opseis.anafora import ARXEIO, anafora, grapse, md_bytes

Kouti = tuple[float, float, float, float, float, float]
_OPSEIS = [(3, 2, 1, 0), (5, 6, 7, 4), (1, 5, 4, 0), (2, 6, 5, 1), (3, 7, 6, 2), (0, 4, 7, 3)]  # κάθετες προς τα έξω


def _mesh(koutia: list[Kouti]) -> tuple[list[Any], list[Any]]:
    v: list[tuple[float, float, float]] = []
    fa: list[tuple[int, ...]] = []
    for x0, y0, z0, x1, y1, z1 in koutia:
        b = len(v)
        v.extend((x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
        fa.extend(tuple(b + i for i in o) for o in _OPSEIS)
    return [v], [fa]


# κέλυφος χρώματος 5 χιλ.: μέτωπο x = 2,000–2,005 και άνω όψη z = 0,200–0,205 πλάκας 2,0 × 1,0 × 0,2
KELYFOS: list[Kouti] = [(2.0, 0.0, 0.0, 2.005, 1.0, 0.2), (0.0, 0.0, 0.2, 2.005, 1.0, 0.205)]


def ftiaxe(diadromi: Path, *, diplo: bool = True) -> Path:
    """Όροφος 01: πλάκα + κέλυφος (σωστό). Όροφος 02: πλάκα + (αν `diplo`) δεύτερη πλάκα στο ίδιο ακριβώς μέρος."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="OPS")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofoi = {}
    for onoma, z in (("01", 0.0), ("02", 3.0)):
        o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma)
        o.Elevation = z
        ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
        orofoi[onoma] = o

    def stoixeio(klasi: str, onoma: str, koutia: list[Kouti], orofos: str) -> None:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofoi[orofos])
        ifcopenshell.api.geometry.edit_object_placement(f, product=e)
        v, fa = _mesh(koutia)
        rep = ifcopenshell.api.geometry.add_mesh_representation(f, context=soma, vertices=v, faces=fa)
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)

    stoixeio("IfcSlab", "ΠΛΑΚΑ_1", [(0.0, 0.0, 0.0, 2.0, 1.0, 0.2)], "01")
    stoixeio("IfcCovering", "ΧΡΩΜΑ_1", KELYFOS, "01")
    stoixeio("IfcSlab", "ΠΛΑΚΑ_2", [(0.0, 0.0, 3.0, 2.0, 1.0, 3.2)], "02")
    if diplo:
        stoixeio("IfcSlab", "ΠΛΑΚΑ_2_ΔΙΠΛΗ", [(0.0, 0.0, 3.0, 2.0, 1.0, 3.2)], "02")
    p = diadromi / "opseis.ifc"
    f.write(str(p))
    return p


def test_anafora_ana_orofo(tmp_path: Path) -> None:
    d = anafora(ftiaxe(tmp_path), "P04", me_paxos=True).dedomena
    assert list(d["orofoi"]) == ["01", "02"]
    assert d["pigi_ifc"]["anatheorisi"] == "P04"
    o1, o2 = d["orofoi"]["01"], d["orofoi"]["02"]
    assert o1["stoixeia"] == 2 and o1["sympiptouses"] == []  # κέλυφος: αντίθετες κάθετες = επαφή
    assert len(o2["sympiptouses"]) == 1
    z = o2["sympiptouses"][0]
    assert sorted(z["onomata"]) == ["ΠΛΑΚΑ_2", "ΠΛΑΚΑ_2_ΔΙΠΛΗ"]
    assert z["emvado_m2"] > 4.0  # δύο ίδια κουτιά: όλες οι όψεις (2·2 + 2·0,4 + 2·0,2 = 5,2 m²)
    assert d["synopsi"] == {"stoixeia": 4, "zevgi": 1, "periorismena": 0, "emvado_m2": o2["sympiptouses_m2"]}
    assert z["periorismeno"] is False and z["vima_m"] == 0.05
    xroma = next(x for x in o1["lepta"] if x["onoma"] == "ΧΡΩΜΑ_1")
    assert xroma["paxos_m"] == pytest.approx(0.005, abs=1e-4)
    assert xroma["kouti_min_m"] == pytest.approx(0.205, abs=1e-4)
    assert xroma["orio_aplopoiisis_m"] is None  # < 1 εκ.: καμία απλοποίηση
    plaka = next(x for x in o1["lepta"] if x["onoma"] == "ΠΛΑΚΑ_1")
    assert plaka["paxos_m"] == pytest.approx(0.2, abs=1e-4)
    assert plaka["orio_aplopoiisis_m"] == pytest.approx(0.005)


def test_orofos_kai_xoris_diplo(tmp_path: Path) -> None:
    p = ftiaxe(tmp_path, diplo=False)
    d = anafora(p, orofos="02").dedomena
    assert list(d["orofoi"]) == ["02"] and d["pigi_ifc"]["orofos"] == "02"
    assert d["synopsi"]["zevgi"] == 0


def test_md_grapse_kai_ntetermenismos(tmp_path: Path) -> None:
    p = ftiaxe(tmp_path)
    a, b = anafora(p, me_paxos=True), anafora(p, me_paxos=True)
    assert a.periexomeno == b.periexomeno
    assert "δεν υπολογίστηκε" in md_bytes(anafora(p)).decode("utf-8")
    assert anafora(p).dedomena["orofoi"]["01"]["lepta"] == []
    md = md_bytes(a).decode("utf-8")
    assert "## Όροφος 02: συμπτωματικές όψεις" in md and "ΠΛΑΚΑ_2_ΔΙΠΛΗ" in md
    assert "## Όροφος 01: λεπτές στρώσεις" in md and "| ΧΡΩΜΑ_1 | IfcCovering | 5 | 205 | καμία απλοποίηση |" in md
    grammena = grapse(a, tmp_path / "ex")
    assert [g.name for g in grammena] == [ARXEIO, "opseis.md", f"{ARXEIO}.sha256"]
    assert grammena[2].read_text(encoding="ascii").startswith(a.sha256)
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "public" / "x")
    with pytest.raises(FileNotFoundError):
        anafora(tmp_path / "den.ifc")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = ftiaxe(tmp_path)
    assert main(["opseis", str(p), str(tmp_path / "ex"), "--anatheorisi", "P04"]) == 0
    out = capsys.readouterr().out
    assert "ζεύγη συμπτωματικών όψεων 1" in out
    assert json.loads((tmp_path / "ex" / ARXEIO).read_text(encoding="utf-8"))["pigi_ifc"]["anatheorisi"] == "P04"
    assert main(["opseis", str(tmp_path / "den.ifc"), str(tmp_path / "ex")]) == 2
    assert main(["opseis", str(p), str(tmp_path / "public")]) == 2
    assert main(["opseis", str(p), str(tmp_path / "ex2"), "--paxos", "--vima", "0.1"]) == 0
    d = json.loads((tmp_path / "ex2" / ARXEIO).read_text(encoding="utf-8"))
    assert d["oria"]["me_paxos"] is True and d["oria"]["vima_m"] == 0.1 and d["orofoi"]["01"]["lepta"]
    assert main(["opseis", str(p), str(tmp_path / "ex3"), "--vima", "0"]) == 2


def test_idio_me_sympiptouses_tis_vivliothikis() -> None:
    """Το γρήγορο `_sympiptouses` (δείγματα μία φορά, φίλτρο κουτιών) = `geometria.sympiptouses`."""
    import numpy as np

    from pagonis_bim.opseis import sympiptouses
    from pagonis_bim.opseis.anafora import _sympiptouses

    def kouti(k: Kouti) -> Any:
        v, fa = _mesh([k])
        pin = np.asarray(v[0], dtype=np.float64)
        return np.asarray([pin[[q[0], q[1], q[2]]] for q in fa[0]] + [pin[[q[0], q[2], q[3]]] for q in fa[0]])

    tri = {
        "A": kouti((0.0, 0.0, 0.0, 2.0, 1.0, 0.2)),
        "B": kouti((0.0, 0.0, 0.0, 2.0, 1.0, 0.2)),  # ίδιο με το A
        "C": kouti((1.0, 0.0, 0.2, 3.0, 1.0, 0.4)),  # ακουμπά από πάνω (αντίθετες κάθετες)
        "D": kouti((1.5, 0.0, 0.0, 3.0, 1.0, 0.2)),  # μισό, ίδιο επίπεδο πάνω / κάτω / πλάγια
        "E": kouti((9.0, 9.0, 9.0, 10.0, 10.0, 10.0)),
    }
    kout = {k: np.concatenate([t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0)]) for k, t in tri.items()}
    grigoro = _sympiptouses(tri, kout, 0.0005, 0.05)
    vivliothiki = sympiptouses(tri)
    assert [(a, b) for a, b, *_ in grigoro] == [tuple(z["stoixeia"]) for z in vivliothiki]
    for (_, _, e, _, per), z in zip(grigoro, vivliothiki, strict=True):
        assert e == pytest.approx(z["emvado_m2"], rel=0.1) and per is False
    assert {(a, b) for a, b, *_ in grigoro} >= {("A", "B"), ("A", "D"), ("B", "D")}


def test_megali_plaka_kai_lepti_lorida() -> None:
    """Πλάκα 30 × 30 μ. και συνεπίπεδη λωρίδα 4 εκ. × 4 μ. / 15 μ. στην άνω όψη: το ζεύγος βρίσκεται
    και τα m² είναι κοντά στο πραγματικό (0,16 / 0,60)· δείγματα από τη λωρίδα."""
    import numpy as np

    from pagonis_bim.opseis.anafora import _sympiptouses

    def kouti(k: Kouti) -> Any:
        v, fa = _mesh([k])
        pin = np.asarray(v[0], dtype=np.float64)
        return np.asarray([pin[[q[0], q[1], q[2]]] for q in fa[0]] + [pin[[q[0], q[2], q[3]]] for q in fa[0]])

    for mikos, sosto in ((4.0, 0.16), (15.0, 0.60)):
        tri = {"A": kouti((0.0, 0.0, 0.0, 30.0, 30.0, 0.3)), "B": kouti((10.0, 10.0, 0.25, 10.0 + mikos, 10.04, 0.3))}
        kout = {k: np.concatenate([t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0)]) for k, t in tri.items()}
        z = _sympiptouses(tri, kout, 0.0005, 0.05)
        assert len(z) == 1 and z[0][:2] == ("A", "B")
        assert z[0][4] is (mikos > 10)  # 15 μ.: λεπτόστενα τρίγωνα ⇒ αραιότερο βήμα, σημειώνεται, m² σωστά
        assert z[0][2] == pytest.approx(sosto, rel=0.15)


def test_md_diafygi_kathetis() -> None:
    from pagonis_bim.opseis.anafora import _md

    assert _md("Α|Β") == "Α\\|Β" and _md(None) == "—"


def test_orio_deigmaton() -> None:
    """Μεγάλο / λεπτόστενο πλέγμα: το βήμα μεγαλώνει ώστε τα δείγματα ≤ MEGISTA_DEIGMATA."""
    import numpy as np

    from pagonis_bim.opseis.anafora import MEGISTA_DEIGMATA, _plithos_deigmaton, _vima_zevgous

    mikro = np.asarray([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]])
    assert _vima_zevgous(mikro, 0.05) == 0.05
    lepta = np.asarray([[[0.0, 0.0, 0.0], [50.0, 0.0, 0.0], [50.0, 0.001, 0.0]]] * 40)
    v = _vima_zevgous(lepta, 0.05)
    assert v > 0.05 and _plithos_deigmaton(lepta, v) <= MEGISTA_DEIGMATA


def test_araio_idio_me_sto_epipedo() -> None:
    """Ο γρήγορος έλεγχος (ομάδες επιπέδων + STRtree) = `geometria._sto_epipedo`, και σε επίπεδο με πολλά τρίγωνα."""
    import numpy as np

    from pagonis_bim.keluphos.elegxos import _kathetoi, deigmata
    from pagonis_bim.opseis.anafora import _sto_epipedo_araio
    from pagonis_bim.opseis.geometria import _sto_epipedo

    rng = np.random.default_rng(7)
    plegma = []
    for i in range(15):  # 15 × 15 τετράγωνα 0,1 μ. στο z = 0 (450 τρίγωνα στο ίδιο επίπεδο)
        for j in range(15):
            x, y = i * 0.1, j * 0.1
            plegma += [
                [[x, y, 0], [x + 0.1, y, 0], [x + 0.1, y + 0.1, 0]],
                [[x, y, 0], [x + 0.1, y + 0.1, 0], [x, y + 0.1, 0]],
            ]
    tyxaia = rng.uniform(0, 1.5, (60, 3, 3))
    tri = np.concatenate([np.asarray(plegma, dtype=np.float64), tyxaia])
    pigi = np.concatenate([np.asarray(plegma[::7], dtype=np.float64), tyxaia[:20]])
    pigi[::3, :, 2] += 0.0004  # μέσα στην ανοχή
    pigi[1::5, :, 2] += 0.002  # έξω
    n, _ = _kathetoi(pigi)
    p, _, ti = deigmata(pigi, 0.05)
    with np.errstate(divide="ignore", invalid="ignore"):
        assert np.array_equal(_sto_epipedo_araio(p, n[ti], tri, 0.0005), _sto_epipedo(p, n[ti], tri, 0.0005))
