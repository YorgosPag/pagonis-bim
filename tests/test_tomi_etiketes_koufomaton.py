"""ΤΟΜ-02.3: ετικέτες κουφωμάτων (κωδικός, διαστάσεις, θέση, ύψος κειμένου) σε συνθετικό IFC."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import ezdxf
import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.api.unit
import pytest

from pagonis_bim import cli
from pagonis_bim.tomi import apo_parametrous, epikyrosi, tome
from pagonis_bim.tomi.etiketes_koufomaton import Parametroi, diastaseis_mm
from test_tomi import ftiaxe_ifc

ORISMOS = apo_parametrous("x", 2.0, "+", 5.0, "A-A")


def _ifc(
    tmp_path: Path,
    typos: str | None = "Π1",
    *,
    tag: str | None = None,
    name: str | None = "Parathyro",
    diastaseis: tuple[float, float] | None = (1200.0, 1400.0),
) -> Path:
    arxeio = ftiaxe_ifc(tmp_path / "k.ifc")
    f = ifcopenshell.open(str(arxeio))
    parathyro = f.by_type("IfcWindow")[0]
    parathyro.Tag, parathyro.Name = tag, name
    if diastaseis is not None:
        parathyro.OverallWidth, parathyro.OverallHeight = diastaseis
    if typos is not None:
        t = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWindowType", name=typos)
        ifcopenshell.api.type.assign_type(f, related_objects=[parathyro], relating_type=t)
    f.write(str(arxeio))
    return arxeio


def _keimena(dxf: bytes) -> list[Any]:
    doc = ezdxf.read(io.StringIO(dxf.decode("utf-8")))  # type: ignore[attr-defined]
    return list(doc.modelspace().query('TEXT[layer=="A-ANNO-IDEN"]'))


def _kodikoi(ap: Any) -> dict[str, int]:
    return {a["kodikos"]: a["plithos"] for a in ap.dedomena["anafores"]}


def test_kodikos_typou_kai_diastaseis(tmp_path: Path) -> None:
    arxeio = _ifc(tmp_path, tag="T9")
    ap = tome(arxeio, ORISMOS)
    (k,) = ap.dedomena["plaisio"]["koufomata"]
    assert (k["klasi"], k["etiketa"], k["pigi"]) == ("IfcWindow", "Π1 120×140", "typos")
    assert (k["platos_mm"], k["ypsos_mm"]) == (1200.0, 1400.0)
    assert not {"XORIS-TYPO-KOUFOMATOS", "XORIS-DIASTASEIS-KOUFOMATOS"} & set(_kodikoi(ap))
    assert [t.dxf.text for t in _keimena(ap.dxf)] == ["Π1 120×140"]
    assert epikyrosi(ap.dedomena) == []
    assert tome(arxeio, ORISMOS).dxf == ap.dxf  # ντετερμινιστικό


@pytest.mark.parametrize(
    ("typos", "tag", "name", "etiketa", "pigi"),
    [
        (None, "T9", "Parathyro", "T9 120×140", "tag"),
        ("  ", None, "Parathyro", "Parathyro 120×140", "name"),
        (None, " ", None, None, None),
    ],
)
def test_xoris_typo_vgazei_euroma(
    tmp_path: Path, typos: str | None, tag: str | None, name: str | None, etiketa: str | None, pigi: str | None
) -> None:
    ap = tome(_ifc(tmp_path, typos, tag=tag, name=name), ORISMOS)
    (k,) = ap.dedomena["plaisio"]["koufomata"]
    assert (k["etiketa"], k["pigi"]) == (etiketa, pigi)
    assert _kodikoi(ap)["XORIS-TYPO-KOUFOMATOS"] == 1
    assert [t.dxf.text for t in _keimena(ap.dxf)] == ([etiketa] if etiketa else [])
    assert epikyrosi(ap.dedomena) == []


def test_xoris_diastaseis_mono_kodikos(tmp_path: Path) -> None:
    ap = tome(_ifc(tmp_path, diastaseis=None), ORISMOS)
    assert ap.dedomena["plaisio"]["koufomata"][0]["etiketa"] == "Π1"
    assert _kodikoi(ap)["XORIS-DIASTASEIS-KOUFOMATOS"] == 1


def test_monada_ifc_kai_dekadika() -> None:
    f = ifcopenshell.file(schema="IFC4X3")
    porta = f.create_entity("IfcDoor", OverallWidth=0.875, OverallHeight=2.2)
    assert diastaseis_mm(porta, 1.0) == (875.0, 2200.0)
    from pagonis_bim.tomi.etiketes_koufomaton import _cm

    assert (_cm(875.0), _cm(2200.0)) == ("87,5", "220")


def test_thesi_kai_ypsos_keimenou(tmp_path: Path) -> None:
    arxeio = _ifc(tmp_path)
    # η κάσα του συνθετικού κουφώματος κόβεται από z = 0,9 ως 1,0 μ.· κλίμακα 1:100
    for p, y, ypsos in (
        (Parametroi(), 1.2, 0.25),
        (Parametroi("pano", 5.0, 3.5), 1.5, 0.35),
        (Parametroi("kentro", 5.0, 2.0), 0.85, 0.2),
        (Parametroi("kato", 1.0, 2.0), 0.6, 0.2),
    ):
        ap = tome(arxeio, ORISMOS, etiketes=p)
        (t,) = _keimena(ap.dxf)
        assert (t.dxf.insert.y, t.dxf.height) == pytest.approx((y, ypsos))
        assert ap.dedomena["plaisio"]["etiketes_koufomaton"] == p.se_dict()
        assert f'font-size="{p.ypsos_mm:g}" data-layer="A-ANNO-IDEN"' in ap.svg.decode("utf-8")
        assert 'font-size="2.5" data-layer="A-ANNO-ELEV"' in ap.svg.decode("utf-8")  # τα άλλα κείμενα μένουν


@pytest.mark.parametrize("orismata", [("dexia",), ("pano", -1.0), ("pano", 2.0, 0.0), ("pano", float("nan"))])
def test_lathos_parametroi(orismata: tuple[Any, ...]) -> None:
    with pytest.raises(ValueError, match="ετικέτας"):
        Parametroi(*orismata)


def test_cli_parametroi(tmp_path: Path) -> None:
    arxeio, exodos = _ifc(tmp_path), tmp_path / "ex"
    vasi = ["tomi", str(arxeio), "--axonas", "x", "--thesi", "2", "--fora", "+", "--vathos", "5", str(exodos)]
    assert cli.main([*vasi, "--etiketa-thesi", "kato", "--etiketa-apostasi", "3", "--etiketa-ypsos", "1.8"]) == 0
    d = json.loads((exodos / "tomi_A-A.json").read_text(encoding="utf-8"))
    assert d["plaisio"]["etiketes_koufomaton"] == {"thesi": "kato", "apostasi_mm": 3.0, "ypsos_keimenou_mm": 1.8}
    assert cli.main([*vasi, "--etiketa-ypsos", "0"]) == 2
