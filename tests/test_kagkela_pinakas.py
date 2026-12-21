"""ΚΑΓ-01, σημείο 3: πίνακας κάγκελων για το συνεργείο από συνθετικό IFC (μήκη, ορθοστάτες, γωνίες, αγκύρια, βάρος)."""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.guid
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.kagkela import pinakas_kagkelon as pinakas
from pagonis_bim.kagkela.pinakas import ARXEIO, csv_bytes, emvado, epikyrosi, grapse, md_bytes, ogkos
from test_kagkela import Kouti, _mesh, ftiaxe, kagkelo

Domi = Callable[[Any, Any, Any], None]


def _ogkos(k: Kouti) -> float:
    return (k[3] - k[0]) * (k[4] - k[1]) * (k[5] - k[2])


def _emvado(k: Kouti) -> float:
    a, b, c = k[3] - k[0], k[4] - k[1], k[5] - k[2]
    return 2 * (a * b + b * c + a * c)


def _ylika(f: Any) -> dict[str, Any]:
    ap: dict[str, Any] = {}
    for onoma in ("Χάλυβας S235", "Γυαλί ασφαλείας", "Άγνωστο"):
        m = f.by_type("IfcMaterial")
        found = [x for x in m if x.Name == onoma]
        ap[onoma] = found[0] if found else ifcopenshell.api.material.add_material(f, name=onoma)
    return ap


def _yliko(onoma: str) -> Domi:
    def domi(f: Any, r: Any, _soma: Any) -> None:
        ifcopenshell.api.material.assign_material(f, products=[r], material=_ylika(f)[onoma])

    return domi


def _meros(f: Any, r: Any, soma: Any, klasi: str, eidos: str, koutia: list[Kouti]) -> Any:
    m = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=f"{r.Name}-{eidos}", predefined_type=eidos)
    ifcopenshell.api.geometry.edit_object_placement(f, product=m)
    v, fa = _mesh(koutia)
    rep = ifcopenshell.api.geometry.add_mesh_representation(f, context=soma, vertices=v, faces=fa)
    ifcopenshell.api.geometry.assign_representation(f, product=m, representation=rep)
    ifcopenshell.api.aggregate.assign_object(f, products=[m], relating_object=r)
    return m


def _agkyrio(f: Any, r: Any, *, syndesi: bool = False) -> Any:
    a = ifcopenshell.api.root.create_entity(
        f, ifc_class="IfcMechanicalFastener", name="M10", predefined_type="ANCHORBOLT"
    )
    if syndesi:
        f.createIfcRelConnectsElements(
            ifcopenshell.guid.new(), None, None, None, None, RelatingElement=r, RelatedElement=a
        )
    else:
        ifcopenshell.api.aggregate.assign_object(f, products=[a], relating_object=r)
    return a


def _ena(tmp_path: Path, koutia: list[Kouti], domi: Domi | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    d = pinakas(ftiaxe(tmp_path, {"K1": koutia}, domi=domi)).dedomena
    assert epikyrosi(d) == []
    assert len(d["kagkela"]) == 1
    return d, d["kagkela"][0]


# ---------------------------------------------------------------- γεωμετρία


def test_emvado_kai_ogkos_kyvou() -> None:
    v, fa = _mesh([(0.0, 0.0, 0.0, 1.0, 2.0, 3.0)])
    korifes = np.array(v[0], dtype=np.float64)
    tri = np.array([t for o in fa[0] for t in ((o[0], o[1], o[2]), (o[0], o[2], o[3]))], dtype=np.int64)
    assert emvado(korifes, tri) == pytest.approx(22.0)
    assert ogkos(korifes, tri) == pytest.approx(6.0)
    # ανάποδη φορά: ο όγκος μένει θετικός (ανά κομμάτι, απόλυτη τιμή)
    assert ogkos(korifes, tri[:, ::-1].copy()) == pytest.approx(6.0)
    assert emvado(korifes, tri[:0]) == 0.0
    assert ogkos(korifes, tri[:0]) == 0.0


# ---------------------------------------------------------------- ένα κάγκελο


def test_apla_metra_xalyvas(tmp_path: Path) -> None:
    koutia = kagkelo()
    d, g = _ena(tmp_path, koutia, _yliko("Χάλυβας S235"))
    assert g["mikos_m"] == pytest.approx(3.0)
    assert g["gonies"] == 0
    assert g["orthostates"] == 0  # ράβδοι 12 χιλ., όχι ορθοστάτες
    assert g["typos"] == "—" and g["orofos"] == "01"
    assert g["ylika"] == ["Χάλυβας S235"]
    assert g["epifaneia_vafis_m2"] == pytest.approx(sum(_emvado(k) for k in koutia), abs=1e-3)
    assert g["varos_kg"] == pytest.approx(sum(_ogkos(k) for k in koutia) * 7850, abs=0.1)
    assert g["agkyria"] is None
    assert any(a.startswith("KAG-P-AGKYRIA: K1") for a in d["anafores"])
    assert d["synolo"]["plithos"] == 1 and d["synolo"]["agkyria"] is None


def test_orthostates_apo_geometria(tmp_path: Path) -> None:
    koutia = [*kagkelo(), (0.01, 1.93, 0.0, 0.05, 1.97, 0.99), (2.95, 1.93, 0.0, 2.99, 1.97, 0.99)]
    _, g = _ena(tmp_path, koutia, _yliko("Χάλυβας S235"))
    assert g["orthostates"] == 2


def test_gonia_se_kagkelo_L(tmp_path: Path) -> None:
    koutia: list[Kouti] = [
        (0.0, 1.93, 1.0, 3.0, 1.97, 1.05),  # κουπαστή κατά x
        (2.955, 0.0, 1.0, 2.995, 1.925, 1.05),  # κουπαστή κατά y, ακουμπά στη γωνία
        (0.0, 1.94, 0.07, 3.0, 1.96, 0.10),  # κάτω ράβδος (χαμηλότερα: δεν μετρά στο μήκος)
    ]
    _, g = _ena(tmp_path, koutia, _yliko("Χάλυβας S235"))
    assert g["gonies"] == 1
    assert g["mikos_m"] == pytest.approx(3.0 + 1.925, abs=1e-3)


def test_agnosto_yliko_xoris_varos(tmp_path: Path) -> None:
    d, g = _ena(tmp_path, kagkelo(), _yliko("Άγνωστο"))
    assert g["varos_kg"] is None
    assert g["epifaneia_vafis_m2"] is not None
    assert any(a.startswith("KAG-P-YLIKO: K1") for a in d["anafores"])
    assert d["synolo"]["varos_kg"] is None


def test_xoris_yliko(tmp_path: Path) -> None:
    _d, g = _ena(tmp_path, kagkelo())
    assert g["varos_kg"] is None and g["ylika"] == ["—"]


def test_pyknotita_apo_pset(tmp_path: Path) -> None:
    def domi(f: Any, r: Any, _soma: Any) -> None:
        m = ifcopenshell.api.material.add_material(f, name="Κράμα Χ")
        ps = ifcopenshell.api.pset.add_pset(f, product=m, name="Pset_MaterialCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"MassDensity": 1000.0})
        ifcopenshell.api.material.assign_material(f, products=[r], material=m)

    koutia = kagkelo()
    _, g = _ena(tmp_path, koutia, domi)
    assert g["varos_kg"] == pytest.approx(sum(_ogkos(k) for k in koutia) * 1000, abs=0.1)


def test_meri_orthostates_gyali_agkyria(tmp_path: Path) -> None:
    """Κάγκελο με μέρη: 3 IfcMember.POST, γυάλινο πάνελ (χωρίς βαφή, 2500 kg/m³), αγκύρια με δύο τρόπους."""
    kouti_gyaliou: Kouti = (0.1, 1.945, 0.1, 2.9, 1.955, 0.95)

    def domi(f: Any, r: Any, soma: Any) -> None:
        y = _ylika(f)
        ifcopenshell.api.material.assign_material(f, products=[r], material=y["Χάλυβας S235"])
        for x in (0.0, 1.5, 2.96):
            _meros(f, r, soma, "IfcMember", "POST", [(x, 1.93, 0.0, x + 0.04, 1.97, 1.0)])
        gyali = _meros(f, r, soma, "IfcPlate", "CURTAIN_PANEL", [kouti_gyaliou])
        ifcopenshell.api.material.assign_material(f, products=[gyali], material=y["Γυαλί ασφαλείας"])
        _agkyrio(f, r)
        _agkyrio(f, r)
        _agkyrio(f, r, syndesi=True)

    koutia: list[Kouti] = [(0.0, 1.93, 1.0, 3.0, 1.97, 1.05)]
    d, g = _ena(tmp_path, koutia, domi)
    assert g["orthostates"] == 3
    assert g["agkyria"] == 3
    assert sorted(g["ylika"]) == ["Γυαλί ασφαλείας", "Χάλυβας S235"]
    posts = [(x, 1.93, 0.0, x + 0.04, 1.97, 1.0) for x in (0.0, 1.5, 2.96)]
    xalyvas = [*koutia, *posts]
    assert g["epifaneia_vafis_m2"] == pytest.approx(sum(_emvado(k) for k in xalyvas), abs=1e-3)
    anamenomeno = sum(_ogkos(k) for k in xalyvas) * 7850 + _ogkos(kouti_gyaliou) * 2500
    assert g["varos_kg"] == pytest.approx(anamenomeno, abs=0.1)
    assert not any(a.startswith("KAG-P-AGKYRIA") for a in d["anafores"])


def test_xoris_geometria(tmp_path: Path) -> None:
    p = ftiaxe(tmp_path, {"K1": kagkelo()})
    f = ifcopenshell.open(str(p))
    r = f.by_type("IfcRailing")[0]
    r.Representation = None
    p2 = tmp_path / "xoris.ifc"
    f.write(str(p2))
    d = pinakas(p2).dedomena
    g = d["kagkela"][0]
    assert g["mikos_m"] is None and g["orthostates"] is None and g["varos_kg"] is None
    assert g["epifaneia_vafis_m2"] is None
    assert any(a.startswith("KAG-P-GEOMETRIA") for a in d["anafores"])


def test_eniaio_soma_xoris_koupasti(tmp_path: Path) -> None:
    d, g = _ena(tmp_path, [(0.0, 1.9, 0.0, 0.25, 2.0, 0.25)], _yliko("Χάλυβας S235"))
    assert g["mikos_m"] is None and g["gonies"] is None
    assert any(a.startswith("KAG-P-MIKOS") for a in d["anafores"])


# ---------------------------------------------------------------- ομάδες, έξοδοι, CLI


def _dyo_typoi(tmp_path: Path) -> Path:
    def domi(f: Any, r: Any, _soma: Any) -> None:
        ifcopenshell.api.material.assign_material(f, products=[r], material=_ylika(f)["Χάλυβας S235"])
        onoma = "ΤΥΠΟΣ-Α" if r.Name in ("K1", "K2") else "ΤΥΠΟΣ-Β"
        typoi = [t for t in f.by_type("IfcRailingType") if t.Name == onoma]
        t = typoi[0] if typoi else ifcopenshell.api.root.create_entity(f, ifc_class="IfcRailingType", name=onoma)
        ifcopenshell.api.type.assign_type(f, related_objects=[r], relating_type=t)
        _agkyrio(f, r)

    return ftiaxe(
        tmp_path,
        {"K1": kagkelo(x1=2.0), "K2": kagkelo(x1=1.5), "K3": kagkelo(x1=1.0)},
        domi=domi,
    )


def test_omades_kai_synolo(tmp_path: Path) -> None:
    d = pinakas(_dyo_typoi(tmp_path), "P04").dedomena
    assert epikyrosi(d) == []
    assert [(o["typos"], o["orofos"], o["plithos"]) for o in d["omades"]] == [
        ("ΤΥΠΟΣ-Α", "01", 2),
        ("ΤΥΠΟΣ-Β", "01", 1),
    ]
    assert d["omades"][0]["mikos_m"] == pytest.approx(3.5)
    assert d["omades"][0]["agkyria"] == 2
    assert d["synolo"]["mikos_m"] == pytest.approx(4.5)
    assert d["synolo"]["agkyria"] == 3
    varos = sum(g["varos_kg"] for g in d["kagkela"])
    assert d["synolo"]["varos_kg"] == pytest.approx(varos, abs=0.2)
    assert d["pigi_ifc"]["anatheorisi"] == "P04"
    assert d["anafores"] == []


def test_exodoi_kai_ntetermenismos(tmp_path: Path) -> None:
    p = _dyo_typoi(tmp_path)
    prin = p.read_bytes()
    a1, a2 = pinakas(p), pinakas(p)
    assert a1.periexomeno == a2.periexomeno
    assert p.read_bytes() == prin  # το IFC δεν αλλάζει
    grammena = grapse(a1, tmp_path / "out")
    assert [x.name for x in grammena] == [
        ARXEIO,
        "kagkela_pinakas.csv",
        "kagkela_pinakas.md",
        f"{ARXEIO}.sha256",
    ]
    assert json.loads(grammena[0].read_text(encoding="utf-8")) == a1.dedomena
    assert grammena[3].read_text(encoding="ascii") == f"{a1.sha256}  {ARXEIO}\n"
    keimeno = csv_bytes(a1)
    assert keimeno.startswith(b"\xef\xbb\xbf")
    grammes = list(csv.reader(io.StringIO(keimeno[3:].decode("utf-8"))))
    assert grammes[0][0] == "Τύπος" and len(grammes) == 4
    assert grammes[-1][0] == "Σύνολο" and grammes[-1][2] == "3"
    md = md_bytes(a1).decode("utf-8")
    assert a1.dedomena["pigi_ifc"]["sha256"] in md
    assert "| ΤΥΠΟΣ-Α | 01 | 2 |" in md
    with pytest.raises(ValueError, match="public"):
        grapse(a1, tmp_path / "public" / "x")


def test_csv_asfaleia_kai_kena(tmp_path: Path) -> None:
    def domi(f: Any, r: Any, _soma: Any) -> None:
        t = ifcopenshell.api.root.create_entity(f, ifc_class="IfcRailingType", name="=KAKO")
        ifcopenshell.api.type.assign_type(f, related_objects=[r], relating_type=t)

    a = pinakas(ftiaxe(tmp_path, {"K1": kagkelo()}, domi=domi))
    grammes = list(csv.reader(io.StringIO(csv_bytes(a)[3:].decode("utf-8"))))
    assert grammes[1][0] == "'=KAKO"
    assert grammes[1][6] == ""  # αγκύρια: κενό = δεν υπάρχουν στο IFC
    assert "## Αναφορές" in md_bytes(a).decode("utf-8")


def test_xoris_kagkela(tmp_path: Path) -> None:
    d = pinakas(ftiaxe(tmp_path, {})).dedomena
    assert d["kagkela"] == [] and d["omades"] == []
    assert d["synolo"]["plithos"] == 0 and d["synolo"]["mikos_m"] is None
    assert d["anafores"] == ["KAG-XORIS: το IFC δεν έχει IfcRailing"]


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = _dyo_typoi(tmp_path)
    assert main(["kagkela-pinakas", str(p), str(tmp_path / "out")]) == 0
    assert "κάγκελα 3" in capsys.readouterr().out
    assert (tmp_path / "out" / "kagkela_pinakas.csv").is_file()
    assert main(["kagkela-pinakas", str(tmp_path / "den.ifc"), str(tmp_path / "out2")]) == 2
    assert "δεν υπάρχει" in capsys.readouterr().err


def test_pyknotita_s235_s275_s355_xalyvas() -> None:
    import ifcopenshell

    from pagonis_bim.kagkela.pinakas import _pyknotita_ylikou

    f = ifcopenshell.file(schema="IFC4X3")
    for onoma in ("S235", "S275JR", "S355", "s355j2"):
        m = f.create_entity("IfcMaterial", Name=onoma)
        assert _pyknotita_ylikou(m) == 7850.0, onoma
    assert _pyknotita_ylikou(f.create_entity("IfcMaterial", Name="Ξύλο")) is None
