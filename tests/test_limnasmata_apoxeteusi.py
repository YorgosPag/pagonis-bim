"""ΛΙΜ-01β: δύο σημεία απορροής ή ένα + υπερχειλιστής, κλίση μακριά από την πόρτα (docs/limnasmata_apoxeteusi.md)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import numpy as np

from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.limnasmata import epikyrosi, exagogi
from pagonis_bim.limnasmata.exagogi import EKDOSI_SXHMATOS, Porta, apoxeteusi_trigonon
from test_limnasmata import _deck

KLEISTO = _deck(lambda x, y: -0.02 * x)  # 6×6 m, κατηφόρα 2 % προς x = 6, στηθαίο γύρω γύρω
PORTA = Porta("PORTA", 0.03, (-0.1, 2.5, 0.0, 3.5))  # στον τοίχο x = 0, κατώφλι 3 εκ.
SXARA = (6.0, 3.0, -0.12)
YPERX = (6.1, 3.0, -0.05)  # στο στηθαίο x = 6, πυθμένας 7 εκ. πάνω από τη σχάρα


def _eidi(ev: list[dict[str, object]]) -> list[object]:
    return [e["eidos"] for e in ev]


def test_kleisti_epifaneia_thelei_dyo_simeia() -> None:
    ev = apoxeteusi_trigonon(KLEISTO, [], [], [])
    assert _eidi(ev) == ["apoxeteusi"]
    assert ev[0]["plithos_sxaron"] == 0 and abs(ev[0]["emvado_m2"] - 36.0) < 0.01
    ev = apoxeteusi_trigonon(KLEISTO, [SXARA], [], [])
    assert _eidi(ev) == ["apoxeteusi"] and ev[0]["plithos_sxaron"] == 1
    assert apoxeteusi_trigonon(KLEISTO, [SXARA, (6.0, 0.5, -0.12)], [], []) == []
    assert apoxeteusi_trigonon(KLEISTO, [SXARA], [YPERX], []) == []
    # υπερχειλιστής χωρίς σχάρα ή σε άλλο όροφο δεν φτάνει
    assert _eidi(apoxeteusi_trigonon(KLEISTO, [], [YPERX], [])) == ["apoxeteusi"]
    makria = apoxeteusi_trigonon(KLEISTO, [SXARA], [(6.1, 3.0, 3.0)], [])
    assert makria[0]["plithos_yperxeiliston"] == 0


def test_anoixti_epifaneia_den_thelei_dyo_simeia() -> None:
    anoixto = _deck(lambda x, y: -0.02 * x, ("x0", "y0", "y1"))  # το νερό φεύγει από την ακμή x = 6
    assert apoxeteusi_trigonon(anoixto, [], [], []) == []


def test_klisi_mpros_porta() -> None:
    anoixto = ("x0", "y0", "y1")
    assert apoxeteusi_trigonon(_deck(lambda x, y: -0.02 * x, anoixto), [], [], [PORTA]) == []
    ev = apoxeteusi_trigonon(_deck(lambda x, y: 0.02 * x - 0.12, anoixto), [], [], [PORTA])
    assert _eidi(ev) == ["pros_porta"]
    assert ev[0]["porta"] == "PORTA" and ev[0]["klisi_pct"] < -1.9
    epipedo = apoxeteusi_trigonon(_deck(lambda x, y: 0.0, anoixto), [], [], [PORTA])
    assert _eidi(epipedo) == ["pros_porta"] and epipedo[0]["klisi_pct"] == 0.0
    # πόρτα ενός άλλου ορόφου (κατώφλι 3 m πάνω) δεν αφορά την επιφάνεια
    psila = Porta("PSILA", 3.0, PORTA.orthogonio)
    assert apoxeteusi_trigonon(_deck(lambda x, y: 0.0, anoixto), [], [], [psila]) == []


def test_yperxeilistis_kato_apo_to_katofli() -> None:
    assert apoxeteusi_trigonon(KLEISTO, [SXARA], [YPERX], [PORTA]) == []
    psilos = (6.1, 3.0, 0.05)
    ev = apoxeteusi_trigonon(KLEISTO, [SXARA], [psilos], [PORTA])
    assert _eidi(ev) == ["yperxeilistis_psila"]
    assert ev[0]["ypsos_mm"] == 20.0 and ev[0]["porta"] == "PORTA" and ev[0]["thesi_m"] == [6.1, 3.0, 0.05]


def _kouti(
    f: ifcopenshell.file, kontext: Any, x: tuple[float, float], y: tuple[float, float], z: tuple[float, float]
) -> Any:
    k = [(a, b, c) for c in z for a, b in ((x[0], y[0]), (x[1], y[0]), (x[1], y[1]), (x[0], y[1]))]
    opseis: list[list[int]] = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
    return ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[k], faces=[opseis])


def _exostis_ifc(basi: Path, onoma: Path, yperx_z: float | None) -> Path:
    """Κλειστός εξώστης 2 % προς x = 6, μία σχάρα, προαιρετικά υπερχειλιστής, πόρτα στο x = 0 (κατώφλι 3 εκ.)."""
    f = ifcopenshell.open(str(basi))
    orofos: Any = f.by_type("IfcBuildingStorey")[0]
    kontext: Any = f.by_type("IfcGeometricRepresentationSubContext")[0]

    def neo(klasi: str, onoma: str, thesi: tuple[float, float, float], **pedia: str) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma, **pedia)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        m = np.eye(4)
        m[:3, 3] = thesi
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m, is_si=True)
        return e

    plaka = neo("IfcSlab", "Εξώστης", (0.0, 0.0, 0.0))
    v = [p for t in KLEISTO for p in t]
    fa = [[3 * i, 3 * i + 1, 3 * i + 2] for i in range(len(KLEISTO))]
    anap = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[v], faces=[fa])
    ifcopenshell.api.geometry.assign_representation(f, product=plaka, representation=anap)
    ps = ifcopenshell.api.pset.add_pset(f, product=plaka, name="Pset_SlabCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": True})
    neo("IfcWasteTerminal", "Σχάρα", SXARA, predefined_type="ROOFDRAIN")
    if yperx_z is not None:
        y = neo("IfcWasteTerminal", "Υπερχειλιστής", (6.1, 3.0, 0.0), predefined_type="USERDEFINED")
        y.ObjectType = "Emergency overflow"
        g = _kouti(f, kontext, (-0.05, 0.05), (-0.05, 0.05), (yperx_z, yperx_z + 0.05))
        ifcopenshell.api.geometry.assign_representation(f, product=y, representation=g)
    porta = neo("IfcDoor", "Μπαλκονόπορτα", (0.0, 0.0, 0.0))
    g = _kouti(f, kontext, (-0.1, 0.0), (2.5, 3.5), (0.03, 2.2))
    ifcopenshell.api.geometry.assign_representation(f, product=porta, representation=g)
    neo("IfcDoor", "Χωρίς γεωμετρία", (0.0, 5.0, 0.0))
    f.write(str(onoma))
    return onoma


def test_ifc_sxara_yperxeilistis_porta(tmp_path: Path) -> None:
    basi = ftiaxe(tmp_path / "b.ifc")
    d = exagogi(_exostis_ifc(basi, tmp_path / "mono.ifc", None)).dedomena
    assert d["ekdosi_sxhmatos"] == EKDOSI_SXHMATOS == 3 and epikyrosi(d) == []
    ap = [e for e in d["evrimata"] if e["eidos"] == "apoxeteusi"]
    assert len(ap) == 1 and ap[0]["plithos_sxaron"] == 1 and ap[0]["klasi"] == "IfcSlab"
    assert any(a.startswith("LIM-PORTA-XORIS-SXHMA") for a in d["anafores"])
    assert "limnasma" not in _eidi(d["evrimata"])  # ο υπερχειλιστής δεν μετρά ως σχάρα, η σχάρα όμως ναι
    kalo = exagogi(_exostis_ifc(basi, tmp_path / "kalo.ifc", -0.05)).dedomena
    assert not {"apoxeteusi", "yperxeilistis_psila", "pros_porta"} & set(_eidi(kalo["evrimata"]))
    psilo = exagogi(_exostis_ifc(basi, tmp_path / "psilo.ifc", 0.05)).dedomena
    ev = [e for e in psilo["evrimata"] if e["eidos"] == "yperxeilistis_psila"]
    assert len(ev) == 1 and ev[0]["ypsos_mm"] == 20.0 and epikyrosi(psilo) == []


def test_yperxeilistis_ellinika_me_tono() -> None:
    from types import SimpleNamespace

    from pagonis_bim.limnasmata.exagogi import _yperxeilistis

    for t in ("Υπερχειλιστής", "ΥΠΕΡΧΕΙΛΙΣΤΗΣ", "υπερχειλιστης", "Emergency overflow"):
        assert _yperxeilistis(SimpleNamespace(ObjectType=t, PredefinedType="USERDEFINED")), t
    assert not _yperxeilistis(SimpleNamespace(ObjectType="Σχάρα", PredefinedType="USERDEFINED"))
    assert not _yperxeilistis(SimpleNamespace(ObjectType="Υπερχειλιστής", PredefinedType="ROOFDRAIN"))
