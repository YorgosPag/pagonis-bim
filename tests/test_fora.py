"""ΦΟΡΑ-01: φορά τριγώνων και κάθετες προς τα έξω (συνθετικά πλέγματα, IFC με πλάκα εξώστη, GLB)."""

from __future__ import annotations

import json
import struct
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
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.fora import elegxos, elegxos_glb, prosanatolismos, proshmasmenos_ogkos
from pagonis_bim.fora import glb as _glb

# κύβος με κάθετες προς τα έξω (ίδια σειρά με test_toixoi)
_TRI = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip


def kouti(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> np.ndarray[Any, Any]:
    return np.array(
        [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], dtype=np.float64
    )


def kyvos() -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
    return kouti(0, 0, 0, 2, 1, 0.2), np.array(_TRI, dtype=np.int64)


def anapodo(tri: np.ndarray[Any, Any], grammes: list[int]) -> np.ndarray[Any, Any]:
    t = tri.copy()
    t[grammes] = t[grammes][:, [0, 2, 1]]
    return t


def test_sostos_kyvos_den_allazei() -> None:
    s, t = kyvos()
    assert proshmasmenos_ogkos(s, t) == pytest.approx(0.4)
    nea, d = prosanatolismos(s, t, 1e-5)
    assert np.array_equal(nea, t)
    assert not d.lathos
    assert (d.kommatia, d.kleista, d.anoixta, d.asynepi_prin, d.antistrofes) == (1, 1, 0, 0, 0)


def test_anapodi_kato_opsi_diorthonetai() -> None:
    """Όπως η πλάκα εξώστη του #174: η κάτω όψη (τρίγωνα 0, 1) κοιτά προς τα μέσα."""
    s, t = kyvos()
    lathos = anapodo(t, [0, 1])
    nea, d = prosanatolismos(s, lathos, 1e-5)
    assert d.lathos
    assert d.antistrofes == 2
    assert d.asynepi_prin > 0
    assert np.array_equal(nea, t)
    assert d.ogkos_meta == pytest.approx(0.4)
    assert proshmasmenos_ogkos(s, nea) > 0
    assert not kathetes_exo(s, lathos) and kathetes_exo(s, nea)


def test_olos_anapodos_kyvos() -> None:
    s, t = kyvos()
    nea, d = prosanatolismos(s, t[:, [0, 2, 1]], 1e-5)
    assert d.antistrofes == 12
    assert d.ogkos_prin == pytest.approx(-0.4)
    assert d.ogkos_meta == pytest.approx(0.4)
    assert d.kleista_me_allagi == 1
    assert np.array_equal(nea, t)


def test_diples_korifes_kollane() -> None:
    """Κάθε τρίγωνο με δικές του κορυφές (όπως στο GLB): η γειτονία βρίσκεται από τις θέσεις."""
    s, t = kyvos()
    lathos = anapodo(t, [2, 7])
    s2 = s[lathos.reshape(-1)] + 1e-7
    t2 = np.arange(len(s2), dtype=np.int64).reshape(-1, 3)
    nea, d = prosanatolismos(s2, t2, 1e-5)
    assert d.kleista == 1
    assert d.antistrofes == 2
    assert proshmasmenos_ogkos(s2, nea) == pytest.approx(0.4)


def test_anoixto_kratai_tin_pleionotita() -> None:
    s, t = kyvos()
    anoixto = anapodo(t[2:], [0])  # χωρίς κάτω όψη· ένα τρίγωνο (η πάνω όψη) ανάποδα
    nea, d = prosanatolismos(s, anoixto, 1e-5)
    assert (d.kleista, d.anoixta) == (0, 1)
    assert d.antistrofes == 1
    assert np.array_equal(nea, t[2:])


def test_dyo_kommatia_kai_pollaples_akmes() -> None:
    s, t = kyvos()
    s2 = np.vstack([s, kouti(5, 0, 0, 6, 1, 1)])
    t2 = np.vstack([t, t[:, [0, 2, 1]] + 8])  # το δεύτερο κουτί όλο ανάποδα
    nea, d = prosanatolismos(s2, t2, 1e-5)
    assert (d.kommatia, d.kleista, d.antistrofes) == (2, 2, 12)
    assert d.ogkos_meta == pytest.approx(1.4)
    # τρίτο τρίγωνο πάνω σε υπάρχουσα ακμή ⇒ ακμή με 3 τρίγωνα (μη πολλαπλότητα)
    s3 = np.vstack([s, [[1.0, -1.0, 0.0]]])
    t3 = np.vstack([t, [[0, 1, 8]]])
    _nea, d3 = prosanatolismos(s3, t3, 1e-5)
    assert d3.pollaples_akmes == 1
    assert nea.dtype == np.int64


def test_moebius_sygkrousi() -> None:
    """Μη προσανατολίσιμη λωρίδα: μένει σύγκρουση, μετριέται."""
    n = 12
    simeia, tri = [], []
    for i in range(n):
        th = 2 * np.pi * i / n
        for w in (-0.2, 0.2):
            r = 1 + w * np.cos(th / 2)
            simeia.append((r * np.cos(th), r * np.sin(th), w * np.sin(th / 2)))
    for i in range(n):
        a, b = 2 * i, 2 * i + 1
        if i < n - 1:
            c, d = 2 * i + 2, 2 * i + 3
        else:
            c, d = 1, 0  # η στροφή του Möbius
        tri += [(a, c, b), (b, c, d)]
    _nea, diag = prosanatolismos(np.array(simeia), np.array(tri), 1e-6)
    assert diag.sygkrouseis >= 1
    assert diag.lathos


def test_adeio_kai_ekfylismena() -> None:
    nea, d = prosanatolismos(np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64), 1e-5)
    assert len(nea) == 0 and d.trigona == 0 and not d.lathos
    assert proshmasmenos_ogkos(np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)) == 0.0
    s, t = kyvos()
    nea, d = prosanatolismos(s, np.vstack([t, [[0, 0, 1]]]), 1e-5)  # εκφυλισμένο τρίγωνο
    assert d.trigona == 13


def test_ntetermenistiko() -> None:
    s, t = kyvos()
    lathos = anapodo(t, [0, 1, 5])
    a = prosanatolismos(s, lathos, 1e-5)
    b = prosanatolismos(s, lathos, 1e-5)
    assert np.array_equal(a[0], b[0]) and a[1] == b[1]


# ---------- IFC ----------


def ftiaxe_ifc(diadromi: Path, *, kathetes: bool = False) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="FORA")
    ifcopenshell.api.unit.assign_unit(f)  # mm
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="02")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)

    def plaka(onoma: str, tri: np.ndarray[Any, Any], *, x: float = 0.0, me_kathetes: bool = False) -> Any:
        p = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSlab", name=onoma)
        ifcopenshell.api.spatial.assign_container(f, products=[p], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=p)
        s = kouti(x, 0, 0, x + 2000, 1000, 200)
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(map(float, q)) for q in s])
        fs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=cl,
            Closed=True,
            CoordIndex=[tuple(int(i) + 1 for i in r) for r in tri],
        )
        if me_kathetes:
            fs.Normals = [(0.0, 0.0, 1.0)] * 8
        sr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        p.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[sr])
        return p

    t = np.array(_TRI, dtype=np.int64)
    plaka("ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_02", anapodo(t, [0, 1]))  # ανάποδη κάτω όψη
    plaka("ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_03", t, x=3000)  # σωστή
    plaka("ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_04", t[:, [0, 2, 1]], x=6000)  # όλη ανάποδα
    if kathetes:
        plaka("ΠΛΑΚΑ_ΜΕ_ΚΑΘΕΤΕΣ", anapodo(t, [0, 1]), x=9000, me_kathetes=True)
    out = diadromi / "fora.ifc"
    f.write(str(out))
    return out


def kathetes_exo(s: np.ndarray[Any, Any], t: np.ndarray[Any, Any]) -> bool:
    """Κουτί (κυρτό): κάθε κάθετη κοιτά μακριά από το κέντρο."""
    a, b, c = s[t[:, 0]], s[t[:, 1]], s[t[:, 2]]
    n = np.cross(b - a, c - a)
    return bool((np.einsum("ij,ij->i", n, (a + b + c) / 3 - s.mean(0)) > 0).all())


def _ogkoi(arxeio: Path) -> dict[str, float]:
    f = ifcopenshell.open(str(arxeio))
    apot = {}
    for p in f.by_type("IfcSlab"):
        fs = p.Representation.Representations[0].Items[0]
        s = np.asarray(fs.Coordinates.CoordList, dtype=np.float64) / 1000.0
        apot[p.Name] = proshmasmenos_ogkos(s, np.asarray(fs.CoordIndex, dtype=np.int64) - 1)
    return apot


def test_ifc_elegxos_kai_diorthosi(tmp_path: Path) -> None:
    eisodos = ftiaxe_ifc(tmp_path)
    prin = eisodos.read_bytes()
    el = elegxos(eisodos)
    assert el.arxeio is None and el.lathos
    onomata = {e["onoma"]: e for e in el.anafora["stoixeia"]}
    assert set(onomata) == {"ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_02", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_04"}
    assert onomata["ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_02"]["antistrofes"] == 2
    assert onomata["ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_02"]["orofos"] == "02"
    assert onomata["ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_04"]["ogkos_prin"] == pytest.approx(-0.4)
    assert el.anafora["synopsi"]["facesets"] == 3

    a = elegxos(eisodos, tmp_path / "nea" / "fora_diorthomeno.ifc")
    assert eisodos.read_bytes() == prin  # η είσοδος μόνο διαβάζεται
    assert a.arxeio is not None and a.arxeio.is_file()
    assert not a.lathos
    assert a.anafora["exodos"]["sha256"] != a.anafora["eisodos"]["sha256"]
    for onoma, v in _ogkoi(a.arxeio).items():  # κάθε κλειστό στερεό: θετικός όγκος
        assert v == pytest.approx(0.4), onoma
    for p in ifcopenshell.open(str(a.arxeio)).by_type("IfcSlab"):  # και κάθε κάθετη προς τα έξω
        fs = p.Representation.Representations[0].Items[0]
        s = np.asarray(fs.Coordinates.CoordList, dtype=np.float64)
        assert kathetes_exo(s, np.asarray(fs.CoordIndex, dtype=np.int64) - 1), p.Name
    ksana = elegxos(a.arxeio)
    assert not ksana.lathos and ksana.anafora["stoixeia"] == []
    # ίδια είσοδος ⇒ ίδιο αποτέλεσμα
    b = elegxos(eisodos, tmp_path / "fora_2.ifc")
    assert a.anafora["stoixeia"] == b.anafora["stoixeia"]
    assert json.loads(a.periexomeno)["synopsi"]["antistrofes"] == 14


def test_ifc_me_kathetes_den_allazei(tmp_path: Path) -> None:
    eisodos = ftiaxe_ifc(tmp_path, kathetes=True)
    a = elegxos(eisodos, tmp_path / "nea.ifc")
    assert a.anafora["synopsi"]["me_kathetes"] == 1
    assert a.lathos
    assert a.arxeio is not None

    def ci(arxeio: Path) -> Any:
        f = ifcopenshell.open(str(arxeio))
        p = next(x for x in f.by_type("IfcSlab") if x.Name == "ΠΛΑΚΑ_ΜΕ_ΚΑΘΕΤΕΣ")
        return p.Representation.Representations[0].Items[0].CoordIndex

    assert ci(a.arxeio) == ci(eisodos)  # με δικές του κάθετες: δεν αγγίζεται


def test_ifc_lathi_eisodou(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="δεν υπάρχει"):
        elegxos(tmp_path / "leipei.ifc")
    eisodos = ftiaxe_ifc(tmp_path)
    with pytest.raises(ValueError, match="ΝΕΟ"):
        elegxos(eisodos, eisodos)


# ---------- GLB ----------


def grapse_glb(diadromi: Path, kommatia: list[tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]]) -> Path:
    """GLB όπως του montelo_3d_glb: ένα primitive, POSITION + _FEATURE_ID_0 + indices, features στα extras."""
    P = np.vstack([s for s, _ in kommatia]).astype(np.float32)
    F = np.concatenate([np.full(len(s), i, np.uint16) for i, (s, _) in enumerate(kommatia)])
    arxes = np.cumsum([0] + [len(s) for s, _ in kommatia])
    idx = np.vstack([t + arxes[i] for i, (_, t) in enumerate(kommatia)]).astype(np.uint32).reshape(-1)
    bn = P.tobytes() + F.tobytes() + b"\0" * (-len(F.tobytes()) % 4) + idx.tobytes()
    o_f = len(P.tobytes())
    o_i = o_f + len(F.tobytes()) + (-len(F.tobytes()) % 4)
    js = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(bn)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(P.tobytes())},
            {"buffer": 0, "byteOffset": o_f, "byteLength": len(F.tobytes())},
            {"buffer": 0, "byteOffset": o_i, "byteLength": len(idx.tobytes())},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(P), "type": "VEC3"},
            {"bufferView": 1, "componentType": 5123, "count": len(F), "type": "SCALAR"},
            {"bufferView": 2, "componentType": 5125, "count": len(idx), "type": "SCALAR"},
        ],
        "meshes": [
            {
                "primitives": [{"attributes": {"POSITION": 0, "_FEATURE_ID_0": 1}, "indices": 2, "mode": 4}],
                "extras": {"features": [{"n": f"Π{i}", "gid": f"GID{i}"} for i in range(len(kommatia))]},
            }
        ],
    }
    j = json.dumps(js).encode()
    j += b" " * (-len(j) % 4)
    bn += b"\0" * (-len(bn) % 4)
    synolo = 12 + 8 + len(j) + 8 + len(bn)
    data = struct.pack("<III", 0x46546C67, 2, synolo)
    data += struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(bn), 0x004E4942) + bn
    p = diadromi / "montelo.glb"
    p.write_bytes(data)
    return p


def test_glb_elegxos(tmp_path: Path) -> None:
    s, t = kyvos()
    glb = grapse_glb(tmp_path, [(s, t), (s + np.array([3.0, 0.0, 0.0]), anapodo(t, [0, 1]))])
    a = elegxos_glb(glb)
    assert a.lathos
    assert a.anafora["synopsi"]["features"] == 2
    [e] = a.anafora["stoixeia"]
    assert (e["feature"], e["global_id"], e["onoma"], e["antistrofes"]) == (1, "GID1", "Π1", 2)
    kalo = grapse_glb(tmp_path, [(s, t)])
    assert not elegxos_glb(kalo).lathos


def test_glb_lathi(tmp_path: Path) -> None:
    for periexomeno, minima in (
        (b"abc", "μικρό"),
        (b"x" * 20, "υπογραφή"),
        (struct.pack("<III", 0x46546C67, 2, 12), "JSON"),
    ):
        p = tmp_path / "x.glb"
        p.write_bytes(periexomeno)
        with pytest.raises(ValueError, match=minima):
            elegxos_glb(p)
    with pytest.raises(ValueError, match="δεν υπάρχει"):
        elegxos_glb(tmp_path / "leipei.glb")


# ---------- GLB: κλάδοι σφάλματος του _meshopt (#393) ----------


def test_meshopt_buffer_allo_apo_miden() -> None:
    """Το συμπιεσμένο κομμάτι (EXT_meshopt_compression) πρέπει να είναι στο BIN (buffer 0) του GLB."""
    with pytest.raises(ValueError, match="BIN"):
        _glb._meshopt({"buffer": 1}, b"")


def test_meshopt_leipei_to_meshoptimizer(monkeypatch: pytest.MonkeyPatch) -> None:
    """Χωρίς το (προαιρετικό) πακέτο meshoptimizer: σαφές μήνυμα αντί για ModuleNotFoundError."""

    pragmatiko = _glb.importlib.import_module

    def pseftiki_eisagogi(onoma: str, *a: Any, **k: Any) -> Any:
        if onoma != "meshoptimizer":  # πλαστογράφηση μόνο του meshoptimizer
            return pragmatiko(onoma, *a, **k)
        raise ModuleNotFoundError(f"No module named {onoma!r}", name=onoma)

    monkeypatch.setattr(_glb.importlib, "import_module", pseftiki_eisagogi)
    with pytest.raises(ValueError, match="meshoptimizer") as e:
        _glb._meshopt({}, b"")
    assert isinstance(e.value.__cause__, ModuleNotFoundError)  # αλυσίδα «raise … from»


def test_meshopt_agnosto_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    """mode έξω από {ATTRIBUTES, TRIANGLES}: σαφές μήνυμα, όχι KeyError/σιωπηλή αγνόηση."""
    pragmatiko = _glb.importlib.import_module
    monkeypatch.setattr(
        _glb.importlib,
        "import_module",
        lambda onoma, *a, **k: object() if onoma == "meshoptimizer" else pragmatiko(onoma, *a, **k),
    )
    with pytest.raises(ValueError, match="FOO"):
        _glb._meshopt({"byteLength": 0, "byteStride": 4, "count": 0, "mode": "FOO"}, b"")


# ---------- CLI ----------


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eisodos = ftiaxe_ifc(tmp_path)
    assert main(["fora", str(eisodos)]) == 1
    assert "ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_02" in capsys.readouterr().out
    neo = tmp_path / "neo.ifc"
    assert main(["fora", str(eisodos), "--diorthosi", str(neo)]) == 0
    assert (tmp_path / "neo.ifc.fora.json").is_file()
    assert main(["fora", str(neo), "--anafora", str(tmp_path / "a.json")]) == 0
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["synopsi"]["apomenoun"] == 0
    s, t = kyvos()
    glb = grapse_glb(tmp_path, [(s, t)])
    assert main(["fora", str(glb)]) == 0
    assert main(["fora", str(glb), "--diorthosi", str(neo)]) == 2
    assert main(["fora", str(eisodos), "--diorthosi", str(eisodos)]) == 2
    assert "✗ fora" in capsys.readouterr().err
