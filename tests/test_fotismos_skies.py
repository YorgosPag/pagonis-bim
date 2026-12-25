"""ΦΩΤ-02: σκιές από αδιαφανή στοιχεία, σε συνθετική γεωμετρία και συνθετικό IFC."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.fotismos import ARXEIO, Fotometria, epikyrosi, exagogi, fotismos_simeion
from pagonis_bim.fotismos.exagogi import Fotistiko
from pagonis_bim.fotismos.skies import Empodio, kovetai, mesa_se, perieliksi

IES = b"IESNA:LM-63-2002\nTILT=NONE\n1 1000 1 3 1 1 2 0 0 0\n1 1 10\n0 90 180\n0\n1000 1000 1000\n"
ISOTROPO = Fotometria((0.0,), (0.0, 90.0, 180.0), ((1000.0, 1000.0, 1000.0),))
OPSEIS = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
Kouti = tuple[float, float, float, float, float, float]  # x0, y0, z0, x1, y1, z1


def _koryfes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def _empodio(k: Kouti, onoma: str = "E") -> Empodio:
    v = _koryfes(k)
    return Empodio(onoma, np.array([[v[a], v[b], v[c]] for q in OPSEIS for a, b, c in (q[:3], (q[0], q[2], q[3]))]))


def test_mesa_ekso_kai_pano_stin_opsi() -> None:
    e = _empodio((0, 0, 0, 2, 2, 2))
    s = np.array([[0.7, 0.9, 1.1], [0.7, 0.9, 2.0], [3.0, 1.0, 1.0], [0.7, 0.9, 0.005]])
    assert perieliksi(s[[0, 2, 3]], e.trigona) == pytest.approx([1.0, 0.0, 1.0], abs=1e-6)
    assert mesa_se(s, e).tolist() == [True, False, False, True]
    # Πηγή κολλημένη σε οποιαδήποτε όψη, ακμή ή διαγώνιο: δεν είναι μέσα
    opseis = [[0, 1, 0.3], [2, 1, 0.3], [1, 0, 0.3], [1, 2, 0.3], [0.3, 1, 0], [0.3, 1, 2], [1, 1, 0], [2, 2, 1]]
    assert not mesa_se(np.array(opseis, dtype=float), e).any()


def test_kovetai_mono_anamesa() -> None:
    pigi = np.array([0.0, 0.0, 3.0])
    s = np.array([[0.1, 0.2, 0.0], [5.0, 0.2, 0.0]])
    assert kovetai(pigi, s, [_empodio((-1, -1, 1, 1, 1, 1.2))]).tolist() == [True, False]
    assert not kovetai(pigi, s, [_empodio((-1, -1, 4, 1, 1, 5))]).any()  # πάνω από την πηγή
    assert not kovetai(pigi, s, [_empodio((-1, -1, -2, 1, 1, -1))]).any()  # κάτω από το σημείο
    assert not kovetai(pigi, s, [_empodio((-1, -1, 3, 1, 1, 4))]).any()  # πηγή κολλημένη στην κάτω όψη
    # Σημεία πάνω και κάτω από το ίδιο εμπόδιο: κόβεται μόνο το κάτω
    ypsi = np.array([[0.1, 0.2, 2.0], [0.1, 0.2, 0.0]])
    assert kovetai(pigi, ypsi, [_empodio((-1, -1, 1, 1, 1, 1.2))]).tolist() == [False, True]
    # Τοίχος ψηλότερος από την πηγή: κόβει μόνο τη δική του πλευρά, όχι την απέναντι (η ευθεία δεν μετρά ανάποδα)
    dyo = np.array([[-4.0, 0.2, 0.0], [4.0, 0.2, 0.0]])
    assert kovetai(pigi, dyo, [_empodio((-1.2, -9, 0, -1, 9, 6))]).tolist() == [True, False]
    assert kovetai(pigi, s[:0], [_empodio((-1, -1, 1, 1, 1, 1.2))]).shape == (0,)


@pytest.mark.parametrize("vathos", [-0.0005, 0.0, 1e-9, 0.0005, 0.001, 0.0011, 0.0015, 0.1])
def test_pigi_stin_opsi_den_skiazetai_apo_tin_opsi_tis(vathos: float) -> None:
    """Πηγή κολλημένη ή λίγο μέσα στην κάτω όψη πλάκας, και το ίδιο σε όψη τοίχου: καμία σκιά μπροστά της."""
    x, y = (a.ravel() for a in np.meshgrid(np.linspace(-5, 5, 41), np.linspace(-5, 5, 41)))
    kato = np.stack([x, y, np.zeros_like(x)], axis=1)
    plaka, toixos = _empodio((-6, -6, 3, 6, 6, 3.2)), _empodio((-0.2, -6, 0, 0, 6, 4))
    for pigi, s, e in (
        (np.array([0.1, 0.2, 3 + vathos]), kato, plaka),
        (np.array([-vathos, 0.2, 2.5]), kato[x > 0.1], toixos),
    ):
        mesa = bool(mesa_se(pigi[None, :], e)[0])
        if vathos != 0.001:  # ακριβώς στο όριο κρίνει η στρογγυλοποίηση· και οι δύο απαντήσεις είναι σωστές
            assert mesa == (vathos > 0.001)
        assert not kovetai(pigi, s, [] if mesa else [e]).any()


@pytest.mark.parametrize("vathos", [-0.0005, 0.0, 1e-9, 0.0005, 0.0009])
def test_pigi_stin_opsi_den_perna_mesa_apo_to_stereo(vathos: float) -> None:
    """Το ίδιο το στερεό συνεχίζει να σκιάζει ό,τι είναι πίσω του: μόνο η όψη που αγγίζει την πηγή αγνοείται."""
    plaka, toixos = _empodio((-6, -6, 3, 6, 6, 3.2)), _empodio((-0.2, -6, 0, 0, 6, 4))
    kato = np.array([[0.1, 0.2, 0.0], [2.0, 1.0, 0.0], [-4.0, 3.0, 0.0]])
    piso = np.array([[-0.5, 0.2, 0.0], [-3.0, 1.0, 0.0]])
    for pigi, s, e in (
        (np.array([0.1, 0.2, 3.2 - vathos]), kato, plaka),  # στην πάνω όψη
        (np.array([-vathos, 0.2, 2.5]), piso, toixos),
    ):
        assert not mesa_se(pigi[None, :], e)[0]
        assert kovetai(pigi, s, [e]).all()


def test_leptos_toixos_me_pigi_stin_opsi_skiazei_piso() -> None:
    """Τοίχος 5 χιλ. με την πηγή πάνω στην όψη του: η πίσω όψη κόβει το φως, μπροστά δεν υπάρχει σκιά."""
    pigi, toixos = np.array([0.0, 0.2, 2.5]), _empodio((-0.005, -6, 0, 0, 6, 4))
    s = np.array([[-0.5, 0.2, 0.0], [-3.0, 1.0, 0.0], [0.5, 0.2, 0.0], [3.0, 1.0, 0.0]])
    assert kovetai(pigi, s, [toixos]).tolist() == [True, True, False, False]


def test_kovetai_idio_me_ligi_mnimi(monkeypatch: pytest.MonkeyPatch) -> None:
    pigi = np.array([0.0, 0.0, 3.0])
    s = np.array([[x, 0.2, 0.0] for x in np.linspace(-4, 4, 17)])
    e = [_empodio((-1, -1, 1, 1, 1, 1.2))]
    ola = kovetai(pigi, s, e)
    monkeypatch.setattr("pagonis_bim.fotismos.skies._MEGISTA_ZEYGH", 1)
    assert ola.any() and not ola.all()
    assert kovetai(pigi, s, e).tolist() == ola.tolist()


def test_orio_skias_apo_toixo() -> None:
    """Πηγή στα 3 m, τοίχος ύψους 1 m με όψεις x = 1 και 1,2: η σκιά πάει από το 1,2 ως 1,2 · 3 / 2 = 1,8 m."""
    f = Fotistiko("F", np.array([0.0, 0.0, 3.0]), np.eye(3), ISOTROPO)
    s = np.array([[0.9, 0.1, 0.0], [1.3, 0.1, 0.0], [1.75, 0.1, 0.0], [1.85, 0.1, 0.0]])
    toixos = _empodio((1, -9, 0, 1.2, 9, 1))
    e, skia = fotismos_simeion(s, [f], [toixos])
    xoris, kamia = fotismos_simeion(s, [f])
    assert skia.tolist() == [False, True, True, False] and not kamia.any()
    assert e.tolist() == [xoris[0], 0.0, 0.0, xoris[3]]
    # Δεύτερη πηγή από την άλλη πλευρά: το σημείο στη σκιά της πρώτης κρατά μόνο τη δεύτερη
    g = Fotistiko("G", np.array([3.0, 0.0, 3.0]), np.eye(3), ISOTROPO)
    e2, skia2 = fotismos_simeion(s, [f, g], [toixos])
    assert e2[1] == pytest.approx(fotismos_simeion(s, [g])[0][1]) and skia2[1]


def _stoixeio(f: Any, klasi: str, onoma: str, k: Kouti | None, *, eksoteriko: bool = False) -> Any:
    e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
    ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=f.by_type("IfcBuildingStorey")[0])
    ifcopenshell.api.geometry.edit_object_placement(f, product=e)
    if k is not None:
        g = ifcopenshell.api.geometry.add_mesh_representation(
            f,
            context=f.by_type("IfcGeometricRepresentationSubContext")[0],
            vertices=[_koryfes(k)],
            faces=[OPSEIS],
        )
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=g)
    if eksoteriko:
        ps = ifcopenshell.api.pset.add_pset(f, product=e, name="Pset_SlabCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": True})
    return e


X = 100.0  # μακριά από τα στοιχεία του μικρού IFC


def _dyo_eksostes(tmp_path: Path, z_fos: float = 5.5) -> Any:
    """Δύο εξώστες 4 × 4 m, πάνω όψεις z = 0 και z = 3, και ένα φωτιστικό πάνω από τον επάνω."""
    basi = tmp_path / "basi.ifc"
    if not basi.exists():
        ftiaxe(basi)
    f = ifcopenshell.open(str(basi))
    _stoixeio(f, "IfcSlab", "Κάτω", (X, 0, -0.2, X + 4, 4, 0), eksoteriko=True)
    _stoixeio(f, "IfcSlab", "Επάνω", (X, 0, 2.8, X + 4, 4, 3), eksoteriko=True)
    fx = _stoixeio(f, "IfcLightFixture", "Φ1", None)
    m = np.eye(4)
    m[:3, 3] = (X + 2, 2, z_fos)
    ifcopenshell.api.geometry.edit_object_placement(f, product=fx, matrix=m, is_si=True)
    pigi = f.create_entity(
        "IfcLightSourceGoniometric",
        LightColour=f.create_entity("IfcColourRgb", Red=1.0, Green=1.0, Blue=1.0),
        Position=f.create_entity(
            "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
        ),
        ColourTemperature=3000.0,
        LuminousFlux=1000.0,
        LightEmissionSource="LIGHTEMITTINGDIODE",
        LightDistributionDataSource=f.create_entity("IfcDocumentReference", Location="a.ies"),
    )
    sxhma = f.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=f.by_type("IfcGeometricRepresentationSubContext")[0],
        RepresentationIdentifier="Lighting",
        RepresentationType="LightSource",
        Items=[pigi],
    )
    fx.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[sxhma])
    (tmp_path / "fot").mkdir(exist_ok=True)
    (tmp_path / "fot" / "a.ies").write_bytes(IES)
    return f


def _trexe(f: Any, tmp_path: Path, **k: Any) -> dict[str, Any]:
    p = tmp_path / "montelo.ifc"
    f.write(str(p))
    d = exagogi(p, fotometria=tmp_path / "fot", **k).dedomena
    assert epikyrosi(d) == []
    return d


def _epifaneia(d: dict[str, Any], onoma: str) -> dict[str, Any] | None:
    return next((e for e in d["epifaneies"] if e["onoma"] == onoma), None)


def test_o_kato_eksostis_den_fotizetai_mesa_apo_tin_plaka(tmp_path: Path) -> None:
    f = _dyo_eksostes(tmp_path)
    me, xoris = _trexe(f, tmp_path), _trexe(f, tmp_path, empodia=())
    kato = next(s for s in f.by_type("IfcSlab") if s.Name == "Κάτω")
    assert _epifaneia(me, "Κάτω") is None
    assert any(a.startswith(f"FOT-XORIS-FOS {kato.GlobalId}") for a in me["anafores"])
    psema = _epifaneia(xoris, "Κάτω")
    assert psema is not None and psema["em_lx"] > 5  # το παλιό λάθος: «περνούσε» μέσα από την πλάκα
    a, b = _epifaneia(me, "Επάνω"), _epifaneia(xoris, "Επάνω")
    assert a is not None and a == b and a["simeia_me_skia"] == 0
    assert "με σκιές" in me["parametroi"]["methodos"] and "χωρίς σκιές" in xoris["parametroi"]["methodos"]
    assert xoris["parametroi"]["empodia"] == [] and "IfcSlab" in me["parametroi"]["empodia"]


def test_toixos_pano_ston_eksosti(tmp_path: Path) -> None:
    """Τοίχος πάνω στην πλάκα: τα σημεία κάτω του δεν μετρούν, όσα είναι πίσω του χάνουν την πηγή."""
    f = _dyo_eksostes(tmp_path)
    prin = _epifaneia(_trexe(f, tmp_path), "Επάνω")
    _stoixeio(f, "IfcWall", "Τ", (X + 3, 0, 3, X + 3.5, 4, 4))
    meta = _epifaneia(_trexe(f, tmp_path), "Επάνω")
    xoris_toixo = _epifaneia(_trexe(f, tmp_path, empodia=("IfcSlab",)), "Επάνω")
    assert prin is not None and meta is not None
    assert xoris_toixo == prin
    # κάναβος 8 × 8, κέντρα ανά 0,5 m: μία στήλη (3,25) μέσα στον τοίχο, μία (3,75) στη σκιά του
    assert meta["simeia"] == 56 and meta["simeia_kato_apo_stereo"] == 8 and meta["simeia_me_skia"] == 8
    assert meta["emin_lx"] == 0 and meta["uo"] == 0 and meta["em_lx"] < prin["em_lx"]


def test_kagkelo_den_skiazei_meros_toixou_skiazei(tmp_path: Path) -> None:
    f = _dyo_eksostes(tmp_path)
    prin = _epifaneia(_trexe(f, tmp_path), "Επάνω")
    _stoixeio(f, "IfcRailing", "Κ", (X + 3, 0, 3, X + 3.5, 4, 4))
    _stoixeio(f, "IfcBuildingElementPart", "ορφανό", (X + 3, 0, 3, X + 3.5, 4, 4))
    assert _epifaneia(_trexe(f, tmp_path), "Επάνω") == prin
    toixos = _stoixeio(f, "IfcWall", "Τ", None)
    meros = _stoixeio(f, "IfcBuildingElementPart", "στρώση", (X + 3, 0, 3, X + 3.5, 4, 4))
    ifcopenshell.api.aggregate.assign_object(f, products=[meros], relating_object=toixos)
    d = _trexe(f, tmp_path)
    e = _epifaneia(d, "Επάνω")
    assert e is not None and e["simeia_me_skia"] == 8
    assert not any(a.startswith("FOT-EMPODIO") for a in d["anafores"])


def test_anafores_skion(tmp_path: Path) -> None:
    # Πηγή μέσα στην επάνω πλάκα (χωνευτό χωρίς οπή): φωτίζει κάτω και το γράφει
    f = _dyo_eksostes(tmp_path, z_fos=2.9)
    kenos = _stoixeio(f, "IfcWall", "Τ", None)
    d = _trexe(f, tmp_path)
    pano = next(s for s in f.by_type("IfcSlab") if s.Name == "Επάνω")
    fx = next(x for x in f.by_type("IfcLightFixture") if x.Name == "Φ1")
    kato = _epifaneia(d, "Κάτω")
    assert kato is not None and kato["em_lx"] > 0
    assert any(a.startswith(f"FOT-PIGI-MESA {fx.GlobalId}") and pano.GlobalId in a for a in d["anafores"])
    assert any(a.startswith(f"FOT-EMPODIO-XORIS-SXHMA {kenos.GlobalId}") for a in d["anafores"])
    # Στερεό που σκεπάζει όλη την πλάκα
    _stoixeio(f, "IfcSlab", "Στρώση", (X - 1, -1, -0.1, X + 5, 5, 0.1))
    d = _trexe(f, tmp_path)
    plaka = next(s for s in f.by_type("IfcSlab") if s.Name == "Κάτω")
    assert _epifaneia(d, "Κάτω") is None
    assert any(a.startswith(f"FOT-KALYMMENI {plaka.GlobalId}") for a in d["anafores"])


def test_agnosti_klasi(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="άγνωστη κλάση IFC στα εμπόδια: «IfcToixos»"):
        _trexe(_dyo_eksostes(tmp_path), tmp_path, empodia=("IfcToixos",))


def test_cli_skies(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = tmp_path / "m.ifc"
    _dyo_eksostes(tmp_path).write(str(p))

    def trexe(onoma: str, *orismata: str) -> tuple[bytes, dict[str, Any]]:
        out = tmp_path / onoma
        assert main(["fotismos", str(p), str(out), "--fotometria", str(tmp_path / "fot"), *orismata]) == 0
        b = (out / ARXEIO).read_bytes()
        return b, json.loads(b)

    a, d = trexe("a")
    assert trexe("b")[0] == a
    assert [e["onoma"] for e in d["epifaneies"]] == ["Επάνω"]
    assert len(trexe("c", "--xoris-skies")[1]["epifaneies"]) == 2
    orio = [(tmp_path / x / "fotismos.md").read_text(encoding="utf-8").count("λεπτότερο από 3 χιλ.") for x in "ac"]
    assert orio == [1, 0]
    monotoixoi = trexe("d", "--empodia", "IfcWall, IfcColumn")[1]
    assert monotoixoi["parametroi"]["empodia"] == ["IfcColumn", "IfcWall"] and len(monotoixoi["epifaneies"]) == 2
    capsys.readouterr()
