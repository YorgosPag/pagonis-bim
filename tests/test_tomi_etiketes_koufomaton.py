"""ΤΟΜ-02.3: ετικέτες κουφωμάτων από τον τύπο (συνθετικά δεδομένα)."""

from __future__ import annotations

from pathlib import Path

import ezdxf
import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.api.type

from pagonis_bim.tomi import apo_parametrous, tome
from test_tomi import ftiaxe_ifc

ORISMOS = apo_parametrous("x", 2.0, "+", 5.0, "A-A")


def _me_typo(tmp_path: Path, onoma: str | None) -> Path:
    arxeio = ftiaxe_ifc(tmp_path / "k.ifc")
    f = ifcopenshell.open(str(arxeio))
    if onoma is not None:
        typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWindowType", name=onoma)
        ifcopenshell.api.type.assign_type(f, related_objects=[f.by_type("IfcWindow")[0]], relating_type=typos)
    f.write(str(arxeio))
    return arxeio


def test_etiketa_apo_ton_typo(tmp_path: Path) -> None:
    ap = tome(_me_typo(tmp_path, "Π1"), ORISMOS)
    koufomata = ap.dedomena["plaisio"]["koufomata"]
    assert [(k["klasi"], k["etiketa"]) for k in koufomata] == [("IfcWindow", "Π1")]
    assert "XORIS-TYPO-KOUFOMATOS" not in {a["kodikos"] for a in ap.dedomena["anafores"]}
    doc = ezdxf.read(__import__("io").StringIO(ap.dxf.decode("utf-8")))
    keimena = [t.dxf.text for t in doc.modelspace().query('TEXT[layer=="A-ANNO-IDEN"]')]
    assert keimena == ["Π1"]
    assert tome(_me_typo(tmp_path, "Π1"), ORISMOS).dxf == ap.dxf  # ντετερμινιστικό


def test_koufoma_xoris_typo_vgazei_euroma(tmp_path: Path) -> None:
    ap = tome(_me_typo(tmp_path, None), ORISMOS)
    assert ap.dedomena["plaisio"]["koufomata"] == []
    kodikoi = {a["kodikos"]: a["plithos"] for a in ap.dedomena["anafores"]}
    assert kodikoi["XORIS-TYPO-KOUFOMATOS"] == 1


def test_kenos_onoma_typou_einai_xoris_typo(tmp_path: Path) -> None:
    ap = tome(_me_typo(tmp_path, "  "), ORISMOS)
    assert ap.dedomena["plaisio"]["koufomata"] == []
    assert any(a["kodikos"] == "XORIS-TYPO-KOUFOMATOS" for a in ap.dedomena["anafores"])
