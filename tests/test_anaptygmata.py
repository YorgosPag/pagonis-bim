"""ΣΧΕ-01: αναπτύγματα τοίχων. Συνθετικό IFC 4.3: χώρος 4,00 × 3,00 × 2,80 μ. με 4 τοίχους, πόρτα στον νότιο,
παράθυρο στον ανατολικό, πρίζα στον βόρειο· διαστάσεις στο εκατοστό, ντετερμινισμός, σχήμα, λάθη εισόδου."""

from __future__ import annotations

import copy
import io
from pathlib import Path
from typing import Any

import ezdxf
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

from pagonis_bim.anaptygmata import epikyrosi, exagogi, grapse
from pagonis_bim.anaptygmata.anaptygmata import plevres, vres_xoro


def ftiaxe_ifc(diadromi: Path, *, diplos_xoros: bool = False) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="SXE dokimi")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="Ktirio")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    orofos.Elevation = 0.0
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)

    def kouti(el: Any, x: float, y: float, z: float, dx: float, dy: float, dz: float) -> None:
        rep = ifcopenshell.api.geometry.add_wall_representation(f, context=ctx, length=dx, height=dz, thickness=dy)
        ifcopenshell.api.geometry.assign_representation(f, product=el, representation=rep)
        m = np.eye(4)
        m[:3, 3] = (x, y, z)
        ifcopenshell.api.geometry.edit_object_placement(f, product=el, matrix=m)

    def stoixeio(klasi: str, onoma: str) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        return e

    for onoma in ["Saloni", "Saloni"] if diplos_xoros else ["Saloni"]:
        xoros = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name=onoma)
        ifcopenshell.api.aggregate.assign_object(f, products=[xoros], relating_object=orofos)
        kouti(xoros, 0.0, 0.0, 0.0, 4.0, 3.0, 2.8)
    toixoi = {
        "Notios": (-0.2, -0.2, 4.4, 0.2),
        "Voreios": (-0.2, 3.0, 4.4, 0.2),
        "Dytikos": (-0.2, 0.0, 0.2, 3.0),
        "Anatolikos": (4.0, 0.0, 0.2, 3.0),
    }
    t = {}
    for onoma, (x, y, dx, dy) in toixoi.items():
        t[onoma] = stoixeio("IfcWall", onoma)
        kouti(t[onoma], x, y, 0.0, dx, dy, 2.8)
    for onoma, toixos, klasi, (x, y, z, dx, dy, dz) in (
        ("Anoigma portas", "Notios", "IfcDoor", (0.8, -0.3, 0.0, 0.9, 0.4, 2.1)),
        ("Anoigma parathyrou", "Anatolikos", "IfcWindow", (3.9, 1.0, 0.9, 0.4, 1.2, 1.2)),
    ):
        anoigma = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", name=onoma)
        kouti(anoigma, x, y, z, dx, dy, dz)
        ifcopenshell.api.feature.add_feature(f, feature=anoigma, element=t[toixos])
        ifcopenshell.api.feature.add_filling(f, opening=anoigma, element=stoixeio(klasi, klasi[3:]))
    priza = stoixeio("IfcOutlet", "Priza")
    kouti(priza, 1.96, 2.97, 0.26, 0.08, 0.03, 0.08)
    diadromi = Path(diadromi)
    f.write(str(diadromi))
    return diadromi


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ftiaxe_ifc(tmp_path_factory.mktemp("anaptygmata") / "xoros.ifc")


@pytest.fixture(scope="module")
def ap(ifc: Path) -> Any:
    return exagogi(ifc, "Saloni")


def _opsi(ap: Any, onoma: str) -> dict[str, Any]:
    return next(o for o in ap.dedomena["opseis"] if o["onoma"] == onoma)


def test_xoros_kai_seira_opseon(ap: Any) -> None:
    d = ap.dedomena
    assert epikyrosi(d) == []
    assert d["xoros"]["ypsos_cm"] == 280 and d["xoros"]["orthogonios"] is True and d["anafores"] == []
    assert [(o["onoma"], o["mikos_cm"]) for o in d["opseis"]] == [("Α", 400), ("Β", 300), ("Γ", 400), ("Δ", 300)]


def test_porta_ston_notio_toixo(ap: Any) -> None:
    a = _opsi(ap, "Α")
    assert a["alysida_cm"] == [230, 90, 80] and sum(a["alysida_cm"]) == a["mikos_cm"]
    (porta,) = a["anoigmata"]
    assert porta["plirosi"]["klasi"] == "IfcDoor"
    assert (porta["apo_cm"], porta["eos_cm"], porta["platos_cm"]) == (230, 320, 90)
    assert (porta["podia_cm"], porta["anw_cm"]) == (0, 210)
    onomata = {v for v in a["stoixeia"].values()}
    assert any(layer.startswith("A-WALL") for layer in onomata)


def test_parathyro_ston_anatoliko_toixo(ap: Any) -> None:
    b = _opsi(ap, "Β")
    assert b["alysida_cm"] == [80, 120, 100]
    (par,) = b["anoigmata"]
    assert par["plirosi"]["klasi"] == "IfcWindow"
    assert (par["platos_cm"], par["podia_cm"], par["anw_cm"]) == (120, 90, 210)


def test_priza_mono_ston_voreio(ap: Any) -> None:
    assert _opsi(ap, "Γ")["exoplismos"] == [
        {
            "globalid": _opsi(ap, "Γ")["exoplismos"][0]["globalid"],
            "klasi": "IfcOutlet",
            "onoma": "Priza",
            "x_cm": 200,
            "ypsos_cm": 30,
        }
    ]
    for o in ("Α", "Β", "Δ"):
        assert _opsi(ap, o)["exoplismos"] == []
    assert _opsi(ap, "Δ")["anoigmata"] == [] and _opsi(ap, "Δ")["alysida_cm"] == [300]


def test_sxedia_me_diastaseis(ap: Any) -> None:
    assert sorted(ap.sxedia) == [f"anaptygma_Saloni_{k}.{e}" for k in "ABDG" for e in ("dxf", "svg")]
    doc = ezdxf.read(io.StringIO(ap.sxedia["anaptygma_Saloni_A.dxf"].decode("utf-8")))  # type: ignore[attr-defined]
    keimena = {t.dxf.text for t in doc.modelspace().query("TEXT") if t.dxf.layer == "A-ANNO-DIMS"}
    assert {"230", "90", "80", "400", "210", "70"} <= keimena
    assert doc.modelspace().query('LWPOLYLINE[layer=="A-ANNO-DIMS"]')
    assert not doc.modelspace().query('TEXT[layer=="A-ANNO-TTLB"]')  # τα αναπτύγματα δεν παίρνουν τον τίτλο της τομής
    svg_g = ap.sxedia["anaptygma_Saloni_G.svg"].decode("utf-8")
    assert 'data-layer="A-ANNO-EQPM"' in svg_g and "Outlet h=30" in svg_g


def test_ntetermenismos_kai_eggrafi(ifc: Path, ap: Any, tmp_path: Path) -> None:
    ksana = exagogi(ifc, ap.dedomena["xoros"]["globalid"])
    assert ksana.json == ap.json and ksana.sxedia == ap.sxedia
    grammena = grapse(ap, tmp_path / "exodos")
    assert grammena[-1].name == "anaptygmata_Saloni.json.sha256"
    assert grammena[-1].read_text(encoding="ascii") == f"{ap.sha256}  anaptygmata_Saloni.json\n"
    assert len(grammena) == 10
    with pytest.raises(ValueError, match="public"):
        grapse(ap, tmp_path / "public")


def test_sxhma_metallaxeis(ap: Any) -> None:
    d = copy.deepcopy(ap.dedomena)
    del d["opseis"][0]["alysida_cm"]
    assert epikyrosi(d)
    d = copy.deepcopy(ap.dedomena)
    d["opseis"].pop()
    assert epikyrosi(d)
    d = copy.deepcopy(ap.dedomena)
    d["opseis"][0]["exoplismos"] = [{"globalid": "x", "klasi": "IfcLamp", "onoma": None, "x_cm": 1, "ypsos_cm": 1}]
    assert epikyrosi(d)


def test_lathi_eisodou(ifc: Path, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den_yparxei.ifc", "Saloni")
    with pytest.raises(ValueError, match="δεν υπάρχει IfcSpace"):
        exagogi(ifc, "Kouzina")
    with pytest.raises(ValueError, match="βάθος"):
        exagogi(ifc, "Saloni", vathos=0.0)
    xalasmeno = tmp_path / "xalasmeno.ifc"
    xalasmeno.write_text("ISO-10303-21;\nXALASMENO", encoding="utf-8")
    with pytest.raises(ValueError, match="δεν διαβάζεται"):
        exagogi(xalasmeno, "Saloni")
    diplo = ftiaxe_ifc(tmp_path / "diplo.ifc", diplos_xoros=True)
    f = ifcopenshell.open(str(diplo))
    with pytest.raises(ValueError, match="περισσότεροι"):
        vres_xoro(f, "Saloni")


def test_plevres_orthogonio_kai_g() -> None:
    orth = np.array([[2.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 0.0], [2.0, 0.0, 0.0]])
    zeygi, orthogonios = plevres(orth)
    assert orthogonios
    assert [tuple(p0) for p0, _ in zeygi] == [(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0)]
    g_sxima = np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 0.0], [3.0, 1.0, 0.0], [1.0, 1.0, 0.0], [1.0, 3.0, 0.0], [0, 3, 0]])
    _, orthogonios = plevres(g_sxima.astype(np.float64))
    assert not orthogonios
    with pytest.raises(ValueError, match="εμβαδό"):
        plevres(np.zeros((3, 3)))


def test_anafora_mi_orthogonioy(ifc: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from pagonis_bim.anaptygmata import anaptygmata as mod

    pragmatiko = mod.plevres
    monkeypatch.setattr(mod, "plevres", lambda k: (pragmatiko(k)[0], False))
    d = exagogi(ifc, "Saloni").dedomena
    assert d["xoros"]["orthogonios"] is False
    assert [a["kodikos"] for a in d["anafores"]] == ["XOROS-OXI-ORTHOGONIOS"]


def test_anatheorisi_kai_grammes_piso(ifc: Path, ap: Any) -> None:
    """Το tome (ΤΟΜ-02.2) παίρνει την αναθεώρηση και γράφει A-SECT-MBND· οι διαστάσεις είναι Zichnos.akmes."""
    assert ap.dedomena["katastasi"] == {"kodikos": "S0", "anatheorisi": "P01"}
    p03 = exagogi(ifc, "Saloni", anatheorisi="P03")
    assert epikyrosi(p03.dedomena) == []
    assert p03.dedomena["katastasi"] == {"kodikos": "S0", "anatheorisi": "P03"}
    with pytest.raises(ValueError, match="αναθεώρηση"):
        exagogi(ifc, "Saloni", anatheorisi="P3")
    d = copy.deepcopy(ap.dedomena)
    d["katastasi"]["kodikos"] = "S2"
    assert epikyrosi(d)
    for kodikos, piso in (("A", True), ("B", True), ("D", False)):
        doc = ezdxf.read(io.StringIO(ap.sxedia[f"anaptygma_Saloni_{kodikos}.dxf"].decode("utf-8")))  # type: ignore[attr-defined]
        assert bool(doc.modelspace().query('LWPOLYLINE[layer=="A-SECT-MBND"]')) is piso
        diastaseis = doc.modelspace().query('LWPOLYLINE[layer=="A-ANNO-DIMS"]')
        assert diastaseis and all(not e.closed for e in diastaseis)


def test_cli(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from pagonis_bim.cli import main

    exodos = tmp_path / "out"
    assert main(["anaptygmata", str(ifc), "--xoros", "Saloni", str(exodos)]) == 0
    out = capsys.readouterr().out
    assert "anaptygmata_Saloni.json" in out and "Α " in out and "1:50" in out
    onomata = sorted(p.name for p in exodos.iterdir())
    assert onomata[-2:] == ["anaptygmata_Saloni.json", "anaptygmata_Saloni.json.sha256"] and len(onomata) == 10
    proto = (exodos / "anaptygmata_Saloni.json").read_bytes()
    # υπάρχουν ήδη ⇒ 2 χωρίς --force· με --force ίδια bytes
    assert main(["anaptygmata", str(ifc), "--xoros", "Saloni", str(exodos)]) == 2
    assert "--force" in capsys.readouterr().err
    assert main(["anaptygmata", str(ifc), "--xoros", "Saloni", str(exodos), "--force", "--klimaka", "50"]) == 0
    assert (exodos / "anaptygmata_Saloni.json").read_bytes() == proto
    capsys.readouterr()
    # λάθη εισόδου ⇒ 2, χωρίς traceback
    assert main(["anaptygmata", str(ifc), "--xoros", "Kouzina", str(tmp_path / "o2")]) == 2
    assert "δεν υπάρχει IfcSpace" in capsys.readouterr().err
    keimeno = tmp_path / "keimeno.ifc"
    keimeno.write_text("όχι IFC", encoding="utf-8")
    assert main(["anaptygmata", str(keimeno), "--xoros", "Saloni", str(tmp_path / "o3")]) == 2
    assert main(["anaptygmata", str(ifc), "--xoros", "Saloni", str(tmp_path / "public" / "x")]) == 2
    assert "public" in capsys.readouterr().err
    assert main(["anaptygmata", str(ifc), "--xoros", "Saloni", str(tmp_path / "o4"), "--anatheorisi", "X1"]) == 2
    assert main(["anaptygmata", str(ifc), "--xoros", "Saloni", str(tmp_path / "o5"), "--vathos", "0"]) == 2


def test_cli_ifc_os_exodos(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from pagonis_bim.cli import main

    ifc = ftiaxe_ifc(tmp_path / "anaptygmata_Saloni.json")  # το IFC έχει το όνομα μιας εξόδου
    assert main(["anaptygmata", str(ifc), "--xoros", "Saloni", str(tmp_path), "--force"]) == 2
    assert "IFC εισόδου" in capsys.readouterr().err
    assert ifc.read_bytes().startswith(b"ISO-10303-21")
