"""ΤΟΜ-02.4: `tomi-elegxos` — συνθετικό IFC· ο έλεγχος περνά στην αρτιότητα και μεταλλάξεις βγαίνουν κόκκινες."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ezdxf
import ezdxf.filemanagement
import ifcopenshell
import ifcopenshell.api.root
import pytest

from pagonis_bim import cli
from pagonis_bim.tomi import apo_parametrous, grapse, tome
from pagonis_bim.tomi.elegxos import ELEGXOI, elegxos_tomis, epikyrosi_anaforas, gnosto_layer
from test_tomi import ftiaxe_ifc

BASI = "tomi_A-A"


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Συνθετικό IFC ΧΩΡΙΣ το άγνωστο στοιχείο (αυτό βγάζει σωστά A-ANNO-UNKN και ΣΤΟΠ στο E02)."""
    d = tmp_path_factory.mktemp("ifc_elegxos")
    arxiko = ftiaxe_ifc(d / "arxiko.ifc")
    f = ifcopenshell.open(str(arxiko))
    agnosta = f.by_type("IfcBuildingElementProxy")
    assert agnosta
    for e in agnosta:
        ifcopenshell.api.root.remove_product(f, product=e)
    kathari = d / "m.ifc"
    f.write(str(kathari))
    return kathari


@pytest.fixture(scope="module")
def ifc_me_agnosto(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ftiaxe_ifc(tmp_path_factory.mktemp("ifc_agnosto") / "m.ifc")


@pytest.fixture
def fakelos(ifc: Path, tmp_path: Path) -> Path:
    ap = tome(ifc, apo_parametrous("x", 2.0, "+", 5.0, "A-A"))
    grapse(ap, tmp_path / "t")
    return tmp_path / "t"


def _katastasi(ap: dict[str, Any]) -> dict[str, tuple[str, int]]:
    return {e["kodikos"]: (e["katastasi"], len(e["sfalmata"])) for e in ap["elegxoi"]}


def _alla_dxf(fakelos: Path, kane: Callable[[Any], None]) -> None:
    p = fakelos / f"{BASI}.dxf"
    doc = ezdxf.filemanagement.readfile(str(p))
    kane(doc)
    doc.saveas(str(p))


def test_swsti_tomi_perna_ola(fakelos: Path, ifc: Path) -> None:
    ap = elegxos_tomis(fakelos, BASI, ifc)
    assert ap["synolo"] == {"sfalmata": 0, "den_etrexan": [], "egkyro": True}, ap["elegxoi"]
    assert [e["kodikos"] for e in ap["elegxoi"]] == [k for k, _ in ELEGXOI]
    assert epikyrosi_anaforas(ap) == []


def test_agnosti_klasi_dinei_stop_sto_e02(ifc_me_agnosto: Path, tmp_path: Path) -> None:
    grapse(tome(ifc_me_agnosto, apo_parametrous("x", 2.0, "+", 5.0, "A-A")), tmp_path)
    ap = elegxos_tomis(tmp_path, BASI, ifc_me_agnosto)
    assert _katastasi(ap)["E02"][0] == "stop"
    assert ap["synolo"]["egkyro"] is False


def test_xoris_ifc_oi_e05_e06_den_trexoun_kai_den_einai_egkyro(fakelos: Path) -> None:
    ap = elegxos_tomis(fakelos, BASI)
    assert ap["synolo"]["den_etrexan"] == ["E05", "E06"]
    assert ap["synolo"]["egkyro"] is False
    assert _katastasi(ap)["E01"] == ("ok", 0)


def test_ntetermınismos(fakelos: Path, ifc: Path) -> None:
    a = json.dumps(elegxos_tomis(fakelos, BASI, ifc), sort_keys=True)
    assert a == json.dumps(elegxos_tomis(fakelos, BASI, ifc), sort_keys=True)


def test_gnosto_layer() -> None:
    assert gnosto_layer("A-WALL-EXTR")
    assert gnosto_layer("A-WALL-EXTR-PATT")
    assert not gnosto_layer("A-ANNO-UNKN-IfcFoo")
    assert not gnosto_layer("XYZ")
    assert not gnosto_layer("XYZ-PATT")


def test_e01_allagi_dxf_kai_sha(fakelos: Path, ifc: Path) -> None:
    with (fakelos / f"{BASI}.dxf").open("ab") as f:
        f.write(b"\n")
    assert _katastasi(elegxos_tomis(fakelos, BASI, ifc))["E01"][0] == "stop"


def test_e01_allo_ifc(fakelos: Path, ifc: Path, tmp_path: Path) -> None:
    allo = tmp_path / "allo.ifc"
    allo.write_bytes(ifc.read_bytes() + b"\n")
    assert _katastasi(elegxos_tomis(fakelos, BASI, allo))["E01"][0] == "stop"


def test_e01_lipei_sha_arxeio(fakelos: Path, ifc: Path) -> None:
    (fakelos / f"{BASI}.json.sha256").unlink()
    assert _katastasi(elegxos_tomis(fakelos, BASI, ifc))["E01"][0] == "stop"


def test_e02_agnosto_layer(fakelos: Path, ifc: Path) -> None:
    _alla_dxf(fakelos, lambda d: d.modelspace().add_line((0, 0), (1, 1), dxfattribs={"layer": "A-ANNO-UNKN-IfcFoo"}))
    k = _katastasi(elegxos_tomis(fakelos, BASI, ifc))
    assert k["E02"][0] == "stop"


def test_e02_oxi_bylayer(fakelos: Path, ifc: Path) -> None:
    def kane(d: Any) -> None:
        e = next(iter(d.modelspace().query("LWPOLYLINE")))
        e.dxf.color = 1

    _alla_dxf(fakelos, kane)
    assert _katastasi(elegxos_tomis(fakelos, BASI, ifc))["E02"][0] == "stop"


def test_e02_adeio_layer(fakelos: Path, ifc: Path) -> None:
    _alla_dxf(fakelos, lambda d: d.layers.add("A-FLOR-STRS"))
    assert _katastasi(elegxos_tomis(fakelos, BASI, ifc))["E02"][0] == "stop"


def test_e02_monades(fakelos: Path, ifc: Path) -> None:
    def kane(d: Any) -> None:
        d.units = 4

    _alla_dxf(fakelos, kane)
    assert _katastasi(elegxos_tomis(fakelos, BASI, ifc))["E02"][0] == "stop"


def test_dxf_me_crlf_den_diavazetai_os_adeio(fakelos: Path, ifc: Path) -> None:
    _alla_dxf(fakelos, lambda d: d.modelspace().add_line((0, 0), (1, 1), dxfattribs={"layer": "XYZ"}))
    p = fakelos / f"{BASI}.dxf"
    p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert _katastasi(elegxos_tomis(fakelos, BASI, ifc))["E02"][0] == "stop"


def test_e03_hatch_xoris_periorigramma(fakelos: Path, ifc: Path) -> None:
    def kane(d: Any) -> None:
        h = d.modelspace().add_hatch(color=256, dxfattribs={"layer": "A-WALL-EXTR"})
        h.paths.add_polyline_path([(100, 100), (101, 100), (101, 101)], is_closed=True)

    _alla_dxf(fakelos, kane)
    assert _katastasi(elegxos_tomis(fakelos, BASI, ifc))["E03"][0] == "stop"


def test_e04_keimeno_se_ligo_stil(fakelos: Path, ifc: Path) -> None:
    def kane(d: Any) -> None:
        t = next(iter(d.modelspace().query("TEXT")))
        t.dxf.style = "Standard"

    _alla_dxf(fakelos, kane)
    assert _katastasi(elegxos_tomis(fakelos, BASI, ifc))["E04"][0] == "stop"


def _alla_json(fakelos: Path, kane: Callable[[dict[str, Any]], None]) -> None:
    import hashlib

    p = fakelos / f"{BASI}.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    kane(d)
    b = (json.dumps(d, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")
    p.write_bytes(b)
    (fakelos / f"{BASI}.json.sha256").write_text(f"{hashlib.sha256(b).hexdigest()}  {p.name}\n", encoding="ascii")


def test_e05_stathmi_ektos_anoxis(fakelos: Path, ifc: Path) -> None:
    def kane(d: dict[str, Any]) -> None:
        d["staxmes"][0]["ypsometro_m"] += 0.01

    _alla_json(fakelos, kane)
    assert _katastasi(elegxos_tomis(fakelos, BASI, ifc))["E05"][0] == "stop"


def test_e05_ypsometro_entos_anoxis_den_dinei_sfalma(fakelos: Path, ifc: Path) -> None:
    def kane(d: dict[str, Any]) -> None:
        d["staxmes"][0]["ypsometro_m"] += 0.0005

    _alla_json(fakelos, kane)
    assert _katastasi(elegxos_tomis(fakelos, BASI, ifc))["E05"] == ("ok", 0)


def test_e06_stoixeio_pou_kovei_lipei(fakelos: Path, ifc: Path) -> None:
    guid = sorted(json.loads((fakelos / f"{BASI}.json").read_text(encoding="utf-8"))["stoixeia"])[0]

    def kane(d: dict[str, Any]) -> None:
        del d["stoixeia"][guid]

    _alla_json(fakelos, kane)
    k = _katastasi(elegxos_tomis(fakelos, BASI, ifc))
    assert k["E06"][0] == "stop"


def test_lathi_eisodou(tmp_path: Path, fakelos: Path) -> None:
    with pytest.raises(FileNotFoundError):
        elegxos_tomis(tmp_path / "keno", BASI)
    (fakelos / f"{BASI}.json").write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON"):
        elegxos_tomis(fakelos, BASI)
    (fakelos / f"{BASI}.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="αντικείμενο"):
        elegxos_tomis(fakelos, BASI)


def test_lathi_ifc_den_yparxei(fakelos: Path) -> None:
    with pytest.raises(FileNotFoundError):
        elegxos_tomis(fakelos, BASI, fakelos / "den.ifc")


def test_lathi_ifc_den_diavazetai(fakelos: Path, tmp_path: Path) -> None:
    kako = tmp_path / "kako.ifc"
    kako.write_text("oxi ifc", encoding="utf-8")
    with pytest.raises(ValueError, match="IFC"):
        elegxos_tomis(fakelos, BASI, kako)
    assert ifcopenshell is not None


def test_cli_kodikoi_exodou(fakelos: Path, ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exodos = tmp_path / "anafora.json"
    assert cli.main(["tomi-elegxos", str(fakelos), "--ifc", str(ifc), "--exodos", str(exodos)]) == 0
    assert json.loads(capsys.readouterr().out)["synolo"]["egkyro"] is True
    assert json.loads(exodos.read_text(encoding="utf-8"))["synolo"]["egkyro"] is True
    assert cli.main(["tomi-elegxos", str(fakelos)]) == 1  # χωρίς IFC: E05 / E06 δεν έτρεξαν
    _alla_dxf(fakelos, lambda d: d.layers.add("A-FLOR-STRS"))
    assert cli.main(["tomi-elegxos", str(fakelos), "--ifc", str(ifc)]) == 1
    capsys.readouterr()
    assert cli.main(["tomi-elegxos", str(tmp_path / "keno")]) == 2
    assert cli.main(["tomi-elegxos", str(fakelos), "--basi", "tomi_X"]) == 2
    (fakelos / "tomi_B.json").write_text("{}", encoding="utf-8")
    assert cli.main(["tomi-elegxos", str(fakelos)]) == 2  # δύο τομές στον φάκελο
