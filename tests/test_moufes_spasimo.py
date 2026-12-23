"""ΜΟΥΦ-06: σπάσιμο υδρορροών σε τεμάχια με μούφα σε κάθε ένωση (συνθετικό IFC)."""

from __future__ import annotations

import hashlib
import importlib
import itertools
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.moufes import elegxos
from pagonis_bim.moufes.spasimo import spasimo
from test_moufes_elegxos import Mont, _kodikoi, _thyres

modulo_elegxos = importlib.import_module("pagonis_bim.moufes.elegxos")
MAKROS = (-0.05, -0.05, -5.0, 0.05, 0.05, 3.0)  # κατακόρυφος 8 μ, από z = 3 (άνω) ως z = −5


def _mont(**kw: Any) -> Mont:
    m = Mont()
    s = m.stoixeio("IfcPipeSegment", "Ydrorroi", [MAKROS], predefined_type="RIGIDSEGMENT")
    _thyres(m, s, (0.0, 0.0, 3.0), (0.0, 0.0, -5.0))
    return m


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _mikos(e: Any, f: Any) -> float:
    from pagonis_bim.moufes.elegxos import _axonas
    from pagonis_bim.plegma import plegmata

    s = _axonas(e, plegmata(f, [e])[e.id()][0])
    assert s is not None
    return s.mikos


def test_spasimo_se_temaxia_kai_moufes(tmp_path: Path) -> None:
    eis = _mont().grapse(tmp_path, "a.ifc")
    s0 = _sha(eis)
    assert _kodikoi(elegxos(eis))["ΜΟΥΦ-Ε08"] == 1  # 8 μ > 3 μ
    exo = tmp_path / "o" / "b.ifc"
    an = spasimo(eis, exo)
    assert _sha(eis) == s0
    assert an["synolo"] == {"solines_pou_espasan": 1, "temaxia": 3, "enoseis": 2}
    f = ifcopenshell.open(str(exo))
    sola = f.by_type("IfcPipeSegment")
    assert len(sola) == 3 and all(_mikos(e, f) <= 3.0 + 1e-6 for e in sola)
    fit = f.by_type("IfcPipeFitting")
    assert len(fit) == 2 and {x.PredefinedType for x in fit} == {"CONNECTOR"}
    # σωλήνας → μούφα → σωλήνας: 2 ενώσεις × 2 συνδέσεις (× 2 κατευθύνσεις που γράφει η api)
    assert len(f.by_type("IfcRelConnectsPorts")) == 8
    sys = f.by_type("IfcDistributionSystem")
    assert len(sys) == 1 and sys[0].PredefinedType == "STORMWATER"
    ps = ifcopenshell.util.element.get_psets(fit[0])["Pagonis_MoufaSyndesis"]
    assert ps["Diametros_m"] == pytest.approx(0.125, abs=1e-3)
    k = _kodikoi(elegxos(exo))
    assert not {"ΜΟΥΦ-Ε07", "ΜΟΥΦ-Ε08", "ΜΟΥΦ-Ε09"} & set(k)
    assert k["ΜΟΥΦ-Ε06"] == 2  # μόνο τα δύο ελεύθερα άκρα της όδευσης (όπως στην είσοδο), καμία ενδιάμεση ένωση


def test_ideporotita_kai_deterministiko(tmp_path: Path) -> None:
    eis = _mont().grapse(tmp_path, "a.ifc")
    exo = tmp_path / "o" / "b.ifc"
    an = spasimo(eis, exo)
    an2 = spasimo(exo, tmp_path / "o" / "c.ifc")
    assert an2["synolo"]["temaxia"] == 0 and an2["synolo"]["enoseis"] == 0
    assert _sha(exo) == an["exodos"]["sha256"]
    spasimo(eis, tmp_path / "p" / "b.ifc")
    assert _sha(tmp_path / "p" / "b.ifc") == _sha(exo)


def test_enosi_den_mpainei_se_plaka(tmp_path: Path) -> None:
    m = _mont()
    plaka = (-1.0, -1.0, -0.15, 1.0, 1.0, 0.1)  # πάνω ακριβώς στη θέση της 1ης ένωσης (z 0 … −0,1)
    m.stoixeio("IfcSlab", "Plaka", [plaka])
    eis = m.grapse(tmp_path, "a.ifc")
    exo = tmp_path / "o" / "b.ifc"
    an = spasimo(eis, exo)
    assert an["parakampsi"] == []
    f = ifcopenshell.open(str(exo))
    for fit in f.by_type("IfcPipeFitting"):
        z = _mikos_z(fit, f)
        assert z[0] > 0.1 or z[1] < -0.15  # εκτός πάχους πλάκας
    assert all(_mikos(e, f) <= 3.0 + 1e-6 for e in f.by_type("IfcPipeSegment"))


def _mikos_z(e: Any, f: Any) -> tuple[float, float]:
    from pagonis_bim.plegma import plegmata

    v = plegmata(f, [e])[e.id()][0]
    return float(v[:, 2].min()), float(v[:, 2].max())


def test_enosi_xoris_moufa_e09(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcPipeSegment", "Pano", [(-0.05, -0.05, 0.0, 0.05, 0.05, 2.0)], predefined_type="RIGIDSEGMENT")
    m.stoixeio("IfcPipeSegment", "Kato", [(-0.05, -0.05, -2.0, 0.05, 0.05, 0.0)], predefined_type="RIGIDSEGMENT")
    assert _kodikoi(elegxos(m.grapse(tmp_path, "a.ifc")))["ΜΟΥΦ-Ε09"] == 1


def test_diastoli_e10_mono_me_timi(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    eis = _mont().grapse(tmp_path, "a.ifc")
    exo = tmp_path / "o" / "b.ifc"
    spasimo(eis, exo)
    assert "ΜΟΥΦ-Ε10" not in _kodikoi(elegxos(exo))  # χωρίς τιμή δεν ελέγχεται
    par = modulo_elegxos.parametroi_arxeiou()
    par["apostasi_moufon_diastolis_m"] = {"timi": 5.0, "pigi": "δοκιμή"}
    monkeypatch.setattr(modulo_elegxos, "parametroi_arxeiou", lambda: par)
    assert _kodikoi(elegxos(exo))["ΜΟΥΦ-Ε10"] == 1  # 8 μ > 5 μ χωρίς μούφα διαστολής
    # με τιμή, η κατασκευή βάζει μούφες διαστολής και ο έλεγχος περνά
    sp = importlib.import_module("pagonis_bim.moufes.spasimo")

    monkeypatch.setattr(sp, "parametroi_arxeiou", lambda: par)
    exo2 = tmp_path / "o" / "c.ifc"
    spasimo(eis, exo2)
    f = ifcopenshell.open(str(exo2))
    assert any("Pagonis_MoufaDiastolis" in ifcopenshell.util.element.get_psets(x) for x in f.by_type("IfcPipeFitting"))
    assert "ΜΟΥΦ-Ε10" not in _kodikoi(elegxos(exo2))


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = _mont().grapse(tmp_path, "a.ifc")
    exo = tmp_path / "n" / "b.ifc"
    assert main(["moufes-spasimo", str(eis), str(exo)]) == 0
    assert "τεμάχια 3" in capsys.readouterr().out
    assert (exo.parent / "moufes_spasimo.json").is_file()
    assert main(["moufes-spasimo", str(eis), str(exo)]) == 2
    assert main(["moufes-spasimo", str(eis), str(eis), "--force"]) == 2


# --- πολυγωνικοί σωλήνες (λαιμός, μετατόπιση): διάμετρος από τη διατομή του σκέλους, όχι από όλο το σχήμα ---
DIATOMI = (0.12, 0.06)  # ορθογώνια υδρορροή 12 × 6 εκ. (όπως στο έργο)


def _lokso(p0: tuple[float, float, float], p1: tuple[float, float, float]) -> list[tuple[float, float, float]]:
    """Κουτί με άξονα p0 → p1 (στο επίπεδο xz) και ΚΑΘΕΤΗ διατομή 12 × 6 εκ.: πλάτος 12 στο επίπεδο, 6 στο y."""
    a, b = np.array(p0, dtype=float), np.array(p1, dtype=float)
    u = (b - a) / np.linalg.norm(b - a)
    k = np.array([-u[2], 0.0, u[0]])  # κάθετη στον άξονα, μέσα στο επίπεδο xz
    y = np.array([0.0, 1.0, 0.0])
    ring = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    return [
        tuple(float(t) for t in c + k * sk * DIATOMI[0] / 2 + y * sy * DIATOMI[1] / 2)
        for c in (a, b)
        for sk, sy in ring
    ]


def _axonas_tou(m: Mont, onoma: str, koutia: list[Any]) -> Any:
    from pagonis_bim.moufes.elegxos import _axonas
    from pagonis_bim.plegma import plegmata

    e = m.stoixeio("IfcPipeSegment", onoma, koutia, predefined_type="RIGIDSEGMENT")
    v, tri = plegmata(m.f, [e])[e.id()]
    return _axonas(e, v), _axonas(e, v, tri)


Z_SOLINAS = [  # κάτω κατακόρυφο, οριζόντια μετατόπιση 3,91 μ, άνω κατακόρυφο (όπως η Ε2 του P11)
    (0.0, 0.0, 0.0, 0.12, 0.06, 2.75),
    (0.0, 0.0, 2.63, 3.91, 0.06, 2.75),
    (3.79, 0.0, 2.63, 3.91, 0.06, 17.9),
]


def test_diametros_z_solina_apo_ti_diatomi() -> None:
    palios, neos = _axonas_tou(Mont(), "Z", Z_SOLINAS)
    assert palios.d > 3.5  # το πλάτος όλου του σχήματος: το λάθος που διορθώνεται
    assert neos.d == pytest.approx(0.12, abs=1e-6)
    sk = neos.extra["skelh"]
    assert len(sk) == 3 and all(x.d == pytest.approx(0.12, abs=1e-6) for x in sk)
    assert sk[0].a[2] == pytest.approx(17.9, abs=1e-6) and sk[-1].b[2] == pytest.approx(0.0, abs=1e-6)  # άνω άκρο πρώτο
    for x, y in itertools.pairwise(sk):  # συνεχής πορεία: κάθε σκέλος ξεκινά στη γωνία του προηγούμενου
        assert np.allclose(x.b, y.a, atol=1e-6)


def test_diametros_solina_me_lokso_skelos() -> None:
    """Κατακόρυφο → λοξό (κλίση ≈ 34°) → κατακόρυφο, με κάθετη διατομή 12 × 6 εκ. στο λοξό σκέλος."""
    koutia = [
        _lokso((0.0, 0.0, 8.0), (0.0, 0.0, 2.0)),
        _lokso((0.0, 0.0, 2.0), (1.2, 0.0, 1.2)),
        _lokso((1.2, 0.0, 1.2), (1.2, 0.0, 0.0)),
    ]
    palios, neos = _axonas_tou(Mont(), "Lokso", koutia)
    assert palios.d > 0.5
    assert neos.d == pytest.approx(0.12, abs=0.01)
    assert len(neos.extra["skelh"]) == 3
    assert all(x.d == pytest.approx(0.12, abs=0.01) for x in neos.extra["skelh"])


def test_eythys_solinas_me_klisi_idia_diametros() -> None:
    """Ευθύς σωλήνας με κλίση: ένα σκέλος, η διάμετρος = η διατομή και τίποτα δεν αλλάζει από πριν."""
    palios, neos = _axonas_tou(Mont(), "Klisi", [_lokso((0.0, 0.0, 4.0), (2.5, 0.0, 0.0))])
    assert palios.d == pytest.approx(0.12, abs=1e-6)
    assert neos.d == pytest.approx(0.12, abs=1e-6) and "skelh" not in neos.extra
    assert np.allclose(neos.a, palios.a) and np.allclose(neos.b, palios.b)


def test_spasimo_z_solina_ana_skelos(tmp_path: Path) -> None:
    m = Mont()
    s = m.stoixeio("IfcPipeSegment", "Ydrorroi", Z_SOLINAS, predefined_type="RIGIDSEGMENT")
    _thyres(m, s, (3.85, 0.03, 17.9), (0.06, 0.03, 0.0))
    eis = m.grapse(tmp_path, "z.ifc")
    an = spasimo(eis, tmp_path / "o" / "z.ifc")
    (g,) = an["solines"]
    assert g["diametros_m"] == pytest.approx(0.12, abs=1e-3)
    assert [x["diametros_m"] for x in g["skelh"]] == pytest.approx([0.12] * 3, abs=1e-3)
    assert sum(x["temaxia"] for x in g["skelh"]) == g["temaxia"] == an["synolo"]["temaxia"]
    f = ifcopenshell.open(str(tmp_path / "o" / "z.ifc"))
    sola = f.by_type("IfcPipeSegment")
    assert len(sola) == g["temaxia"] and all(_mikos(e, f) <= 3.0 + 1e-6 for e in sola)
    for x in f.by_type("IfcPipeFitting"):
        d = ifcopenshell.util.element.get_psets(x)["Pagonis_MoufaSyndesis"]["Diametros_m"]
        assert d == pytest.approx(0.12 * 1.25, abs=1e-3)  # διάμετρος σωλήνα × συντελεστής μούφας
    # δεύτερο πέρασμα: τα τεμάχια είναι ευθύγραμμα και ≤ 3 μ, τίποτα να σπάσει
    an2 = spasimo(tmp_path / "o" / "z.ifc", tmp_path / "o" / "z2.ifc")
    assert an2["synolo"]["temaxia"] == 0
