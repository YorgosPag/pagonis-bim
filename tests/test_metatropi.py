"""BLD-05: μετατροπέας C4D → IFC 4.3 και είσοδοι ελέγχου ΝΟΚ από το IFC — κώδικας του Claude στο vendor/claude_bim.

Συνθετικό δείγμα 4 στοιχείων (τοίχος κλειστός, πλάκα, 2 μέρη ενός κουφώματος) με τους ΠΡΑΓΜΑΤΙΚΟΥΣ κανόνες
`IFC_KATATAXI` του vendor/c4d_snapshot/kanones_parametroi.json. Κανένα αρχείο μοντέλου του έργου.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import ifcopenshell
import numpy as np
import pytest

RIZA = Path(__file__).resolve().parents[1]
CLAUDE_BIM = RIZA / "vendor" / "claude_bim"
KANONES = RIZA / "vendor" / "c4d_snapshot" / "kanones_parametroi.json"
SCRIPTS = (
    "anafora_md.py",
    "c4d_se_ifc.py",
    "ifc_allages.py",
    "ifc_se_montelo3d.py",
    "ifc_se_nok_eisodoi.py",
    "ifc_se_oria.py",
    "montelo_3d_glb.py",
    "oria_katharismos_xoris_ifc.py",
    "sygkrisi_glb.py",
    "sygkrisi_ifc.py",
)

# κουτί: 8 κορυφές, 12 τρίγωνα, κάθε ακμή σε ακριβώς 2 τρίγωνα (κλειστό στερεό)
TRIGONA_KOUTIOU = [
    [0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
    [2, 3, 7], [2, 7, 6], [1, 2, 6], [1, 6, 5], [3, 0, 4], [3, 4, 7],
]  # fmt: skip

# (διαδρομή C4D, layer, όροφος, υλικό, PGH_ID, bbox εκ. C4D: x0, y0, z0, x1, y1, z1 — Y πάνω)
STOIXEIA = [
    ("ΙΣΟΓΕΙΟ/ΤΟΙΧΟΣ", "ΤΟΙΧΟΠΟΙΙΕΣ", 0, "ΣΟΒΑΣ", "T-001", (0.0, -300.0, 0.0, 400.0, 0.0, 25.0)),
    ("ΟΡΟΦΟΣ_1/ΠΛΑΚΑ", "ΠΛΑΚΕΣ", 1, "ΣΟΒΑΣ", "P-001", (0.0, 0.0, 0.0, 400.0, 20.0, 400.0)),
    ("ΙΣΟΓΕΙΟ/ΚΟΥΦΩΜΑ_ΜΟΝΟ_ΔΟΚΙΜΗ/ΤΕΛΑΡΟ", "ΚΟΥΦΩΜΑΤΑ", 0, "ΣΟΒΑΣ", "K-001",
     (100.0, -200.0, 30.0, 200.0, -100.0, 35.0)),
    ("ΙΣΟΓΕΙΟ/ΚΟΥΦΩΜΑ_ΜΟΝΟ_ΔΟΚΙΜΗ/ΥΑΛΟΠΙΝΑΚΑΣ", "ΚΟΥΦΩΜΑΤΑ", 0, "ΓΥΑΛΙ", "K-002",
     (105.0, -195.0, 35.0, 195.0, -105.0, 36.0)),
]  # fmt: skip

GEOANAFORA = {
    "stroph_deg": -0.2,
    "metatopisi": [407868.8, 4503926.6],
    "topiko_0_0_wgs84": [22.91, 40.68],
    "ypsos": {"H_ref_abs": 99.15, "C4D_Y_ref_cm": -300.0},
}


def _koryfes(bb: tuple[float, ...]) -> np.ndarray:
    x0, y0, z0, x1, y1, z1 = bb
    kato = [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]]
    pano = [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]
    return np.array(kato + pano, dtype=np.float32)


def _grapse_deigma(fakelos: Path) -> Path:
    """montelo_3d.json / .bin στη μορφή του eksagwgi_3d_c4d.py + ΓΕΩΑΝΑΦΟΡΑ.json."""
    montelo = fakelos / "ΜΟΝΤΕΛΟ_3D"
    montelo.mkdir()
    bin_ = bytearray()
    objs: list[dict[str, Any]] = []
    for k, (diadromi, layer, orofos, yliko, pgh_id, bb) in enumerate(STOIXEIA):
        P = _koryfes(bb)
        T = np.array(TRIGONA_KOUTIOU, dtype=np.uint32)
        off = len(bin_)
        bin_ += P.tobytes()
        ioff = len(bin_)
        bin_ += T.tobytes()
        objs.append(
            {
                "k": k,
                "n": diadromi.split("/")[-1],
                "p": diadromi,
                "ly": layer,
                "f": orofos,
                "top": diadromi.split("/")[0],
                "ty": 5100,
                "bb": list(bb),
                "ud": {"PGH_ID": pgh_id},
                "seg": [[off, len(P), ioff, len(T), yliko]],
            }
        )
    D = {
        "monades": "cm",
        "xronos": "16/12/2026 00:00",
        "mats": {"ΣΟΒΑΣ": {"col": [0.8, 0.8, 0.8]}, "ΓΥΑΛΙ": {"col": [0.5, 0.7, 0.9], "ut": True, "tcol": [0.8] * 3}},
        "objs": objs,
    }
    (montelo / "montelo_3d.json").write_text(json.dumps(D, ensure_ascii=False), encoding="utf-8")
    (montelo / "montelo_3d.bin").write_bytes(bytes(bin_))
    (fakelos / "ΓΕΩΑΝΑΦΟΡΑ.json").write_text(json.dumps(GEOANAFORA), encoding="utf-8")
    return montelo


def _trexe(script: str, *orismata: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, str(CLAUDE_BIM / script), *orismata],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=True,
        timeout=300,
    )


def _metatropi(fakelos: Path, montelo: Path, onoma: str) -> Path:
    exodos = fakelos / onoma
    _trexe(
        "c4d_se_ifc.py",
        "--montelo", str(montelo),
        "--georef", str(fakelos.parent / "ΓΕΩΑΝΑΦΟΡΑ.json"),
        "--kanones", str(KANONES),
        "--exodos", str(exodos),
        "--elegxos",
    )  # fmt: skip
    return exodos


def _fortose_module(script: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(Path(script).stem, CLAUDE_BIM / script)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def deigma(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    riza = tmp_path_factory.mktemp("bld05")
    montelo = _grapse_deigma(riza)
    a = riza / "a"
    b = riza / "b"
    a.mkdir()
    b.mkdir()
    return {"ifc": _metatropi(a, montelo, "DOKIMI.ifc"), "ifc2": _metatropi(b, montelo, "DOKIMI.ifc"), "riza": riza}


# ---- ακεραιότητα του αντιγράφου ----


def test_claude_bim_md5():
    """Τα md5 του vendor/claude_bim ταιριάζουν με το MD5SUMS (ό,τι γράφτηκε στο PR)· κανένα αρχείο εκτός λίστας."""
    grammes = (CLAUDE_BIM / "MD5SUMS").read_text(encoding="ascii").split("\n")
    anamenomena = {g.split()[1]: g.split()[0] for g in grammes if g.strip()}
    assert set(anamenomena) == set(SCRIPTS)
    assert {p.name for p in CLAUDE_BIM.iterdir() if p.is_file()} == {*SCRIPTS, "MD5SUMS"}
    for arxeio, md5 in anamenomena.items():
        assert hashlib.md5((CLAUDE_BIM / arxeio).read_bytes()).hexdigest() == md5, arxeio


# ---- μετατροπέας ----


def test_anafora_sxhma_kai_plithi(deigma):
    rep = json.loads((deigma["ifc"].parent / "DOKIMI_ΑΝΑΦΟΡΑ.json").read_text(encoding="utf-8"))
    assert rep["elegxos_sxhmatos"]["sfalmata"] == 0, rep["elegxos_sxhmatos"]["deigma"]
    assert rep["exodos"]["schema"] == "IFC4X3_ADD2"
    assert rep["exodos"]["stoixeia_ifc"] == 4
    assert rep["exodos"]["synola"] == 1
    assert rep["synola"] == {"IfcWindow": 1}
    assert rep["kleista"] == 4 and rep["anoixta"] == 0
    assert rep["proxy_plithos"] == 0
    assert rep["orofoi"] == {"0": 3, "1": 1}


def test_ifc_kataxi_kai_kouphoma(deigma):
    g = ifcopenshell.open(str(deigma["ifc"]))
    assert g.schema_identifier == "IFC4X3_ADD2"
    assert len(g.by_type("IfcWall")) == 1
    assert len(g.by_type("IfcSlab")) == 1
    (parathyro,) = g.by_type("IfcWindow")
    assert parathyro.Name == "ΚΟΥΦΩΜΑ_ΜΟΝΟ_ΔΟΚΙΜΗ"
    (agg,) = parathyro.IsDecomposedBy
    assert sorted(e.is_a() for e in agg.RelatedObjects) == ["IfcMember", "IfcPlate"]
    assert [s.Name for s in g.by_type("IfcBuildingStorey")] == ["00", "01", "02", "03", "04", "05", "06", "RF"]
    (mc,) = g.by_type("IfcMapConversion")
    assert mc.TargetCRS.Name == "EPSG:2100"


def test_geometria_xanadiavasmeni_idia(deigma):
    rep = json.loads((deigma["ifc"].parent / "DOKIMI_ΑΝΑΦΟΡΑ.json").read_text(encoding="utf-8"))
    g = rep["elegxos_geometrias"]
    assert g["stoixeia"] == 4
    assert g["emvadon_sxetiko"] < 1e-6
    assert g["ogkos_sxetiko"] < 1e-6
    assert g["bbox_xil"] < 0.05
    assert rep["ekfylismena_trigwna"] == 0


def _globalid(p: Path, xoris: frozenset[str] = frozenset()) -> list[str]:
    return sorted(e.GlobalId for e in ifcopenshell.open(str(p)).by_type("IfcRoot") if e.is_a() not in xoris)


def test_idia_globalid_stoixeion_se_deyteri_metatropi(deigma):
    """Στοιχεία, σύνολα, όροφοι, σύνολα ιδιοτήτων, υλικά: ίδια GlobalId σε κάθε νέα μετατροπή."""
    xoris = frozenset({"IfcRelAggregates"})
    proti = _globalid(deigma["ifc"], xoris)
    assert len(proti) == len(set(proti))
    assert proti == _globalid(deigma["ifc2"], xoris)
    g = ifcopenshell.open(str(deigma["ifc"]))
    (agg_parathyrou,) = g.by_type("IfcWindow")[0].IsDecomposedBy
    g2 = ifcopenshell.open(str(deigma["ifc2"]))
    assert agg_parathyrou.GlobalId == g2.by_type("IfcWindow")[0].IsDecomposedBy[0].GlobalId


def test_idia_ola_ta_globalid_se_deyteri_metatropi(deigma):
    """BLD-05b (c4d_se_ifc.py 1.0.1): ΟΛΑ τα IfcRoot, και τα 3 IfcRelAggregates της χωρικής δομής, ίδια GlobalId."""
    proti = _globalid(deigma["ifc"])
    assert len(proti) == len(set(proti))
    assert proti == _globalid(deigma["ifc2"])


def test_orofoi_se_seira_stathmis(deigma):
    """BLD-05b: οι όροφοι στο RelatedObjects του κτιρίου σε σειρά στάθμης (00 → RF), ίδια και στις δύο μετατροπές."""
    for ifc in (deigma["ifc"], deigma["ifc2"]):
        g = ifcopenshell.open(str(ifc))  # κρατά το αρχείο ζωντανό όσο ζουν τα στοιχεία του
        (ktirio,) = g.by_type("IfcBuilding")
        (agg,) = ktirio.IsDecomposedBy
        orofoi = list(agg.RelatedObjects)
        assert [o.Name for o in orofoi] == ["00", "01", "02", "03", "04", "05", "06", "RF"]
        stathmes = [o.Elevation for o in orofoi]
        assert stathmes == sorted(stathmes), stathmes


def test_anafora_md_xoris_apoklisi_syngollisis(deigma):
    """BLD-05b: η αναφορά βγαίνει και όταν η συγκόλληση δεν άλλαξε κανένα στοιχείο (αρχική τιμή 0.0 + r.get)."""
    md = deigma["riza"] / "x.md"
    _trexe("anafora_md.py", str(deigma["ifc"].parent / "DOKIMI_ΑΝΑΦΟΡΑ.json"), str(md))
    assert "**0 σφάλματα**" in md.read_text(encoding="utf-8")


def test_anafora_md(deigma):
    rep = json.loads((deigma["ifc"].parent / "DOKIMI_ΑΝΑΦΟΡΑ.json").read_text(encoding="utf-8"))
    rep["xeiroteri_apoklisi_syngollisis"] = 0.002  # και με απόκλιση συγκόλλησης (όπως στο πραγματικό μοντέλο)
    js = deigma["riza"] / "ΑΝΑΦΟΡΑ_με_apoklisi.json"
    js.write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
    md = deigma["riza"] / "ΑΝΑΦΟΡΑ.md"
    _trexe("anafora_md.py", str(js), str(md))
    keimeno = md.read_text(encoding="utf-8")
    assert "**0 σφάλματα**" in keimeno
    assert "| IfcWindow.WINDOW (σύνολο) | 1 |" in keimeno


# ---- είσοδοι ελέγχου ΝΟΚ από το IFC ----


def test_nok_eisodoi_apo_ifc(deigma):
    nok = _fortose_module("ifc_se_nok_eisodoi.py")
    od = deigma["riza"] / "nok"
    r = nok.paragogi(str(deigma["ifc"]), str(od))
    assert r["stoixeia"] == 4
    # κάθε κουτί έχει 2 + 2 οριζόντια τρίγωνα (πάνω / κάτω)
    assert r["katopsi"] == {"antikeimena": 4, "polygwna": 16}
    # 8 τμήματα ανά τομή κουτιού: τοίχος (y −300…0) στις H −190, X −250 του ισογείου και S −8 του 1ου·
    # τελάρο / τζάμι μόνο στην H του ισογείου ⇒ 5 τομές × 8
    assert r["tomi"] == {"antikeimena": 3, "tmimata": 40}
    assert set(r["stegasi"]) == {5, 6}
    for onoma in ("katopsi_montelou.txt", "tomi_montelou.txt", "stegasi_56.txt"):
        assert (od / onoma).read_text(encoding="utf-8").startswith("M ")


def test_nok_syntetagmenes_c4d(deigma):
    """Οι συντεταγμένες επιστρέφουν στο σύστημα του C4D (εκ.): το πλαίσιο του τοίχου ίδιο με την πηγή."""
    nok = _fortose_module("ifc_se_nok_eisodoi.py")
    _, E = nok.load(str(deigma["ifc"]))
    toixos = next(e for e in E if e["path"] == "ΙΣΟΓΕΙΟ/ΤΟΙΧΟΣ")
    x0, y0, z0, x1, y1, z1 = STOIXEIA[0][5]
    assert toixos["bb"] == pytest.approx((x0, x1, y0, y1, z0, z1), abs=0.01)
