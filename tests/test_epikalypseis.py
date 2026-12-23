"""Έλεγχος επικαλύψεων (pagonis-elegxoi#454): μόνο συνθετικά δεδομένα."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import ifcopenshell.api.aggregate
import pytest

from pagonis_bim.cli import main
from pagonis_bim.epikalypseis import Parametroi, elegxos
from pagonis_bim.epikalypseis.elegxos import (
    ARXEIO,
    ARXEIO_BCF,
    ARXEIO_MD,
    Stoixeio,
    _ogkos_epifaneia,
    koinos_ogkos,
    synepipedes,
)
from test_symfiliosi import Mont, _plegma


def _st(koutia: list[tuple[float, float, float, float, float, float]]) -> Stoixeio:
    import numpy as np

    v, t = _plegma(koutia)
    v = np.asarray(v, dtype=float)
    t = np.asarray(t, dtype=np.int64)
    og, ep = _ogkos_epifaneia(v, t)
    return Stoixeio(None, v, t, np.concatenate([v.min(axis=0), v.max(axis=0)]), og, ep, "01")


def test_koinos_ogkos_kouti() -> None:
    a = _st([(0, 0, 0, 2, 1, 1)])
    b = _st([(1.5, 0.5, 0.5, 3, 2, 2)])
    ogkos, kentro, vathos = koinos_ogkos(a, b, Parametroi())
    assert ogkos == pytest.approx(0.5 * 0.5 * 0.5, rel=0.02)
    assert kentro == pytest.approx([1.75, 0.75, 0.75], abs=0.01)
    assert vathos == pytest.approx(0.5, abs=0.06)


def test_koinos_ogkos_mono_agisi() -> None:
    a = _st([(0, 0, 0, 1, 1, 1)])
    b = _st([(1, 0, 0, 2, 1, 1)])
    assert koinos_ogkos(a, b, Parametroi())[0] == pytest.approx(0.0, abs=1e-9)


def test_synepipedes_idia_fora() -> None:
    # ίδιο πάνω επίπεδο z = 1 με επικάλυψη 0,5 × 1 m → z-fighting
    a = _st([(0, 0, 0, 1, 1, 1)])
    b = _st([(0.5, 0, 0.8, 1.5, 1, 1)])
    s = synepipedes(a, b, Parametroi())
    assert s is not None
    # πάνω όψη (0,5 m²) + πλάγιες y = 0 και y = 1 (2 × 0,5 × 0,2)
    assert s[0] == pytest.approx(0.5 + 2 * 0.1, rel=0.01)
    # αντίθετη φορά (ένα κουτί πάνω στο άλλο): όχι εύρημα
    c = _st([(0, 0, 1, 1, 1, 2)])
    assert synepipedes(a, c, Parametroi()) is None


def _montelo(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    m = Mont([("01", 0.0)])
    g = {}
    # α: διπλός τοίχος
    g["t1"] = m.stoixeio("IfcWall", "T1", "01", [(0, 0, 0, 4, 0.2, 3)]).GlobalId
    g["t1b"] = m.stoixeio("IfcWall", "T1-diplos", "01", [(0, 0, 0, 4, 0.2, 3)]).GlobalId
    # γ: κολόνα μέσα σε έπιπλο (σκληρή σύγκρουση)
    g["k"] = m.stoixeio("IfcColumn", "K1", "01", [(10, 0, 0, 10.4, 0.4, 3)]).GlobalId
    g["ep"] = m.stoixeio("IfcFurniture", "E1", "01", [(10.2, 0.2, 0.1, 11, 1, 0.8)]).GlobalId
    # νόμιμη σύνδεση: δοκός σε πλάκα με βάθος 0,15 (μέσα στην ανοχή 0,30)
    g["p"] = m.stoixeio("IfcSlab", "P1", "01", [(20, 0, 2.85, 25, 5, 3.0)]).GlobalId
    g["d"] = m.stoixeio("IfcBeam", "D1", "01", [(20, 2, 2.5, 25, 2.25, 3.0)]).GlobalId
    # β: δύο επενδύσεις με κοινή πάνω και κάτω όψη 0,04 × 2 (z-fighting), κοινός όγκος κάτω από το όριο
    g["c1"] = m.stoixeio("IfcCovering", "C1", "01", [(30, 0, 0, 32, 2, 0.01)]).GlobalId
    g["c2"] = m.stoixeio("IfcCovering", "C2", "01", [(31.96, 0, 0, 34, 2, 0.01)]).GlobalId
    # δηλωμένη σύνθεση: γονέας και μέρος επικαλύπτονται, εξαιρούνται
    gon = m.stoixeio("IfcRailing", "R1", "01", [(40, 0, 0, 42, 0.1, 1)])
    mer = m.stoixeio("IfcMember", "R1-m", "01", [(40, 0, 0, 42, 0.1, 1)])
    ifcopenshell.api.aggregate.assign_object(m.f, products=[mer], relating_object=gon)
    return m.grapse(tmp_path / "s.ifc"), g


def test_elegxos_katigories(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path)
    ap = elegxos(ifc, anatheorisi="T", nimata=1)
    s = ap.dedomena["synolo"]
    assert (s["a"], s["b"], s["g"]) == (1, 1, 1)
    assert s["nomimes_syndeseis"] == 1
    assert s["dilomenes_sxeseis"] == 1
    ev = {e["katigoria"]: e for e in ap.dedomena["evrimata"]}
    assert {ev["a"]["a"]["global_id"], ev["a"]["b"]["global_id"]} == {g["t1"], g["t1b"]}
    assert {ev["g"]["a"]["global_id"], ev["g"]["b"]["global_id"]} == {g["k"], g["ep"]}
    assert ev["g"]["ogkos_m3"] == pytest.approx(0.2 * 0.2 * 0.7, rel=0.03)
    assert {ev["b"]["a"]["global_id"], ev["b"]["b"]["global_id"]} == {g["c1"], g["c2"]}
    assert ev["b"]["emvado_m2"] == pytest.approx(2 * 0.08 + 2 * 0.0004, rel=0.02)
    assert ap.dedomena["ana_orofo"] == {"01": {"a": 1, "b": 1, "g": 1}}
    assert len({e["bcf_guid"] for e in ap.dedomena["evrimata"]}) == 3
    # ίδιο IFC ⇒ ίδιο JSON
    assert elegxos(ifc, anatheorisi="T", nimata=1).json_bytes == ap.json_bytes


def test_parametroi_allazoun(tmp_path: Path) -> None:
    ifc, _ = _montelo(tmp_path)
    # με βάθος σύνδεσης 0,10 η δοκός–πλάκα (βάθος 0,15) γίνεται σύγκρουση
    ap = elegxos(ifc, par=Parametroi(vathos_syndesis_m=0.10), nimata=1)
    assert ap.dedomena["synolo"]["g"] == 2
    assert ap.dedomena["parametroi"]["vathos_syndesis_m"]["timi"] == 0.10
    p = tmp_path / "p.json"
    p.write_text(json.dumps({"agnosto": 1}), encoding="utf-8")
    with pytest.raises(ValueError, match="άγνωστη"):
        Parametroi.apo_arxeio(p)
    p.write_text(json.dumps({"nomimes_syndeseis": [["IfcColumn", "IfcFurniture"]]}), encoding="utf-8")
    assert Parametroi.apo_arxeio(p).nomimes_syndeseis == (("IfcColumn", "IfcFurniture"),)


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, _ = _montelo(tmp_path)
    ex = tmp_path / "ex"
    assert main(["elegxos-epikalypseon", str(ifc), str(ex), "--nimata", "1"]) == 1
    assert "α διπλά 1" in capsys.readouterr().out
    d = json.loads((ex / ARXEIO).read_text(encoding="utf-8"))
    assert d["synolo"]["evrimata"] == 3
    md = (ex / ARXEIO_MD).read_text(encoding="utf-8")
    assert "Ανά ζεύγος τύπων" in md and "χωρίς πηγή" in md
    with zipfile.ZipFile(ex / ARXEIO_BCF) as z:
        markups = [n for n in z.namelist() if n.endswith("markup.bcf")]
    assert len(markups) == 3
    # υπάρχει ήδη → 2 χωρίς --force
    assert main(["elegxos-epikalypseon", str(ifc), str(ex), "--nimata", "1"]) == 2
    assert main(["elegxos-epikalypseon", str(ifc), str(ex), "--nimata", "1", "--force"]) == 1
    assert main(["elegxos-epikalypseon", str(ifc), str(tmp_path / "public" / "x")]) == 2
