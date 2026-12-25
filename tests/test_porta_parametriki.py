"""ΠΟΡΤΑ-ΠΑΡ-01 `porta-parametriki` (#510): μόνο συνθετικά IFC στο tmp_path, κανένα δεδομένο έργου."""

from __future__ import annotations

import hashlib
import json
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
import ifcopenshell.guid
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.porta_parametriki import Rythmiseis, arxeio_anaforas, efarmose, fortose_katalogo, fortose_rythmiseis
from pagonis_bim.porta_parametriki.parametriki import PROTHEMA_FYLLOU, PSET, Metrisi, kontinotera, schedio

_TRIGONA = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip


def _gid(onoma: str) -> str:
    return str(ifcopenshell.guid.compress(hashlib.md5(onoma.encode()).hexdigest()))


class _Ktirio:
    """Συνθετικό IFC 4.3 σε μέτρα: τοίχοι κατά X, οπές, πόρτες με ObjectPlacement (+Y = φορά ανοίγματος)."""

    def __init__(self) -> None:
        f = ifcopenshell.api.project.create_file(version="IFC4X3")
        ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="PORTA")
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
        model = ifcopenshell.api.context.add_context(f, context_type="Model")
        self.soma = ifcopenshell.api.context.add_context(
            f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
        )
        kt = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
        ifcopenshell.api.aggregate.assign_object(f, products=[kt], relating_object=ergo)
        self.orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
        ifcopenshell.api.aggregate.assign_object(f, products=[self.orofos], relating_object=kt)
        ifcopenshell.api.geometry.edit_object_placement(f, product=self.orofos, matrix=np.eye(4), is_si=True)
        self.f = f

    def _stoixeio(self, klasi: str, onoma: str, M: Any, kouti: tuple[float, ...]) -> Any:
        f = self.f
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        e.GlobalId = _gid(onoma)
        if klasi != "IfcOpeningElement":
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=self.orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=M, is_si=True)
        x0, y0, z0, x1, y1, z1 = kouti
        v = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        fs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
            Closed=True,
            CoordIndex=[(a + 1, b + 1, c + 1) for a, b, c in _TRIGONA],
        )
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=self.soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    def porta(
        self,
        onoma: str,
        x0: float,
        platos: float = 0.856,
        ypsos: float = 2.18,
        toixos: float = 0.1,
        op: str | None = "SINGLE_SWING_LEFT",
        anapoda: bool = False,
    ) -> Any:
        """Τοίχος (y 0..toixos, μήκος 1 μ. γύρω από την οπή), οπή [x0, x0+platos] και πόρτα μέσα της.

        ``anapoda``: η πόρτα ανοίγει προς −Y του κόσμου (ObjectPlacement στραμμένο 180°)."""
        f = self.f
        I4 = np.eye(4)
        toix = self._stoixeio("IfcWall", f"ΤΟΙΧΟΣ {onoma}", I4, (x0 - 1, 0, 0, x0 + platos + 1, toixos, 2.8))
        opi = self._stoixeio("IfcOpeningElement", f"ΟΠΗ {onoma}", I4, (x0, 0, 0, x0 + platos, toixos, ypsos))
        f.create_entity(
            "IfcRelVoidsElement",
            GlobalId=_gid(f"voids {onoma}"),
            RelatingBuildingElement=toix,
            RelatedOpeningElement=opi,
        )
        M = np.eye(4)
        M[:3, 3] = (x0, 0, 0)
        if anapoda:
            M[:3, :3] = np.diag([-1.0, -1.0, 1.0])
            M[:3, 3] = (x0 + platos, toixos, 0)
        # σχηματική πόρτα: ένα κουτί στη μέση του πάχους (τοπικά· ίδιο και στη στραμμένη)
        y_m = toixos / 2
        porta = self._stoixeio("IfcDoor", onoma, M, (0, y_m - 0.02, 0, platos, y_m + 0.02, ypsos))
        f.create_entity(
            "IfcRelFillsElement",
            GlobalId=_gid(f"fills {onoma}"),
            RelatingOpeningElement=opi,
            RelatedBuildingElement=porta,
        )
        if op is not None:
            porta.OperationType = op
        return porta

    def grapse(self, p: Path) -> Path:
        self.f.header.file_name.time_stamp = "2026-12-25T00:00:00"
        self.f.write(str(p))
        return p


def _trexe(tmp_path: Path, kt: _Ktirio, r: Rythmiseis | None = None, onoma: str = "b") -> tuple[Any, dict[str, Any]]:
    a = kt.grapse(tmp_path / "a.ifc")
    ap = efarmose(a, tmp_path / f"{onoma}.ifc", r)
    return ifcopenshell.open(str(ap.arxeio)), ap.anafora


def _meros(porta: Any, onoma: str) -> Any:
    return next(x for x in uel.get_parts(porta) if x.Name == onoma)


def _typos(g: Any, onoma: str) -> Any:
    typ = uel.get_type(g.by_guid(_gid(onoma)))
    assert typ is not None
    return typ


def _arthrosi(e: Any) -> dict[str, Any]:
    return dict(uel.get_psets(e)["PAGONIS_Arthrosi"])


def _kosmos_bbox(f: Any, e: Any) -> tuple[Any, Any]:
    """Τα όρια (μ., κόσμος) ενός στοιχείου από τις κορυφές της αναπαράστασής του."""
    M = np.array(upl.get_local_placement(e.ObjectPlacement), dtype=float)
    v = np.array(e.Representation.Representations[0].Items[0].Coordinates.CoordList, dtype=float)
    w = (np.c_[v, np.ones(len(v))] @ M.T)[:, :3]
    return w.min(axis=0), w.max(axis=0)


# ---------------------------------------------------------------- κατάλογος και παράμετροι ------------------------


def test_katalogos_eurodoorwood() -> None:
    kat = fortose_katalogo()
    assert kat.kataskevastis == "EURODOORwood"
    assert kat.platos_fyllou_mm == (680.0, 730.0, 780.0, 830.0, 880.0, 930.0, 980.0)
    assert kat.megisto_ypsos_fyllou_mm == 2140
    assert kat.vathos_kasas_mm == (75.0, 240.0)
    assert kat.diametros_mentese_mm == 14
    assert "eurodoorwood.com" in kat.pigi["platos_fyllou_mm"]
    assert kat.leipoun


def test_katalogos_lathos(tmp_path: Path) -> None:
    p = tmp_path / "k.json"
    p.write_text(json.dumps({"schema": "allo"}), encoding="utf-8")
    with pytest.raises(ValueError, match="σχήμα"):
        fortose_katalogo(p)
    p.write_text(json.dumps({"schema": "pagonis-bim/porta-katalogos/1", "pigis": {}}), encoding="utf-8")
    with pytest.raises(ValueError, match="λείπει"):
        fortose_katalogo(p)


def test_rythmiseis_kai_piges(tmp_path: Path) -> None:
    p = tmp_path / "r.json"
    p.write_text(json.dumps({"pachos_fyllou_mm": 45, "globalid": ["x"]}), encoding="utf-8")
    r = fortose_rythmiseis(p, armos_mm=12, mode=None)
    assert (r.pachos_fyllou_mm, r.armos_mm, r.mode, r.globalid) == (45, 12, "ANOIGMA", ("x",))
    piges = r.piges(fortose_katalogo())
    assert piges["armos_mm"]["pigi"] == "χωρίς πηγή"
    assert piges["diametros_mentese_mm"]["timi"] == 14 and "EURODOORwood" in piges["diametros_mentese_mm"]["pigi"]
    with pytest.raises(ValueError):
        fortose_rythmiseis(None, gonia_anoigmatos_deg=200)
    with pytest.raises(ValueError):
        fortose_rythmiseis(None, pachos_fyllou_mm=-1)
    with pytest.raises(ValueError):
        Rythmiseis(mentesedes_plithos=1).elegxos()
    p.write_text(json.dumps({"agnosto": 1}), encoding="utf-8")
    with pytest.raises(ValueError):
        fortose_rythmiseis(p)
    assert arxeio_anaforas(tmp_path / "x.ifc").name == "x.ifc.porta_parametriki.json"


def test_kontinotera() -> None:
    t = (680.0, 730.0, 780.0, 830.0)
    assert kontinotera(905, t) == [780.0, 830.0]
    assert kontinotera(700, t) == [680.0, 730.0]


@pytest.mark.parametrize("gonia", [0.0, 45.0, 90.0])  # 0 / 50 / 100 % του ανοίγματος
def test_xoris_tomi_sto_anoigma(gonia: float) -> None:
    from pagonis_bim.porta_parametriki.parametriki import gonies_tomis

    m = Metrisi(0, 856, 0, 2180, 0, 100, "οπή", "τοίχος")
    for fora in (+1, -1):
        s = schedio(m, Rythmiseis(), fortose_katalogo(), fora)
        assert gonies_tomis(s, [gonia]) == []


def test_tomi_sta_180() -> None:
    from pagonis_bim.porta_parametriki.parametriki import gonies_tomis, megisti_gonia

    s = schedio(Metrisi(0, 856, 0, 2180, 0, 100, "οπή", "τοίχος"), Rythmiseis(), fortose_katalogo(), +1)
    assert gonies_tomis(s, [180.0]) == [180.0]
    assert 90 <= megisti_gonia(s) < 180


def test_poly_mikri_opi() -> None:
    with pytest.raises(ValueError, match="δεν χωρά"):
        schedio(Metrisi(0, 60, 0, 2180, 0, 100, "οπή", "τοίχος"), Rythmiseis(), fortose_katalogo(), +1)


# ---------------------------------------------------------------- στο IFC ------------------------------------------


def test_aristeri_porta_tote_tymopoiimeni(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ Α", 0.0)
    g, an = _trexe(tmp_path, kt)
    porta = g.by_guid(_gid("ΠΟΡΤΑ Α"))
    (p,) = an["portes"]
    assert p["platos_fyllou_mm"] == 780 and p["typopoiimeno_platos"] is True
    assert p["ypsos_fyllou_mm"] == 2134 and p["vathos_kasas_mm"] == 100
    assert p["evrimata"] == [] and p["megisti_gonia_xoris_tomi_deg"] >= 90
    assert an["synopsi"]["portes"] == 1 and an["synopsi"]["evrimata"] == 0
    onomata = sorted(str(x.Name) for x in uel.get_parts(porta))
    assert onomata == sorted(
        [
            "ΚΑΣΑ",
            "ΠΕΡΒΑΖΙ +Y",
            "ΠΕΡΒΑΖΙ -Y",
            "ΜΕΝΤΕΣΕΣ 1",
            "ΜΕΝΤΕΣΕΣ 2",
            "ΜΕΝΤΕΣΕΣ 3",
            PROTHEMA_FYLLOU,
            "ΠΟΜΟΛΟ",
            "ΚΛΕΙΔΑΡΙΑ",
        ]
    )
    fyllo = _meros(porta, PROTHEMA_FYLLOU)
    ar = _arthrosi(fyllo)
    assert ar["JointType"] == "REVOLUTE" and ar["ParentGlobalId"] == porta.GlobalId
    assert ar["AxisDirection"] == [0.0, 0.0, 1.0]
    assert ar["AxisLocation"][0] == pytest.approx(0.038)  # αρμός 10 + κάσα 25 + διάκενο 3
    assert ar["UpperLimit"] == pytest.approx(90)  # το assign_unit δίνει γωνίες σε μοίρες
    for onoma in ("ΠΟΜΟΛΟ", "ΚΛΕΙΔΑΡΙΑ"):
        assert _arthrosi(_meros(porta, onoma))["AxisLocation"] == ar["AxisLocation"]
    assert "PAGONIS_Arthrosi" not in uel.get_psets(_meros(porta, "ΚΑΣΑ"))
    lo, hi = _kosmos_bbox(g, _meros(porta, "ΚΑΣΑ"))
    assert hi[1] - lo[1] == pytest.approx(0.1)  # βάθος κάσας = πάχος τοίχου
    assert uel.get_psets(fyllo)["Pset_DoorPanelProperties"]["PanelOperation"] == ["SWINGING"]
    assert uel.get_psets(porta)[PSET]["PlatosFyllou_mm"] == 780


def test_dexia_porta(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ Δ", 0.0, op="SINGLE_SWING_RIGHT")
    g, an = _trexe(tmp_path, kt)
    porta = g.by_guid(_gid("ΠΟΡΤΑ Δ"))
    ar = _arthrosi(_meros(porta, PROTHEMA_FYLLOU))
    assert ar["AxisDirection"] == [0.0, 0.0, -1.0]
    assert ar["AxisLocation"][0] == pytest.approx(0.856 - 0.038)
    assert an["portes"][0]["evrimata"] == []


@pytest.mark.parametrize("anapoda", [False, True])
def test_mesa_exo_to_fyllo_sti_fora(tmp_path: Path, anapoda: bool) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ Μ", 0.0, anapoda=anapoda)
    g, an = _trexe(tmp_path, kt)
    porta = g.by_guid(_gid("ΠΟΡΤΑ Μ"))
    lo, hi = _kosmos_bbox(g, _meros(porta, PROTHEMA_FYLLOU))
    if anapoda:  # ανοίγει προς −Y: πρόσωπο με την παρειά y = 0
        assert lo[1] == pytest.approx(0.0) and hi[1] == pytest.approx(0.04)
    else:  # ανοίγει προς +Y: πρόσωπο με την παρειά y = 0,1
        assert lo[1] == pytest.approx(0.06) and hi[1] == pytest.approx(0.1)
    assert an["portes"][0]["vathos_kasas_mm"] == pytest.approx(100)


@pytest.mark.parametrize("toixos", [0.1, 0.2])
def test_toixoi_100_200(tmp_path: Path, toixos: float) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ Τ", 0.0, toixos=toixos)
    g, an = _trexe(tmp_path, kt)
    (p,) = an["portes"]
    assert p["vathos_kasas_mm"] == pytest.approx(toixos * 1000)
    assert p["evrimata"] == []
    typ = _typos(g, "ΠΟΡΤΑ Τ")
    assert f"κάσα {round(toixos * 100)}" in typ.Name


def test_opi_981_ektos_typopoiisis(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ Φ", 0.0, platos=0.981)
    _, an = _trexe(tmp_path, kt)
    (p,) = an["portes"]
    assert p["platos_fyllou_mm"] == 905 and p["typopoiimeno_platos"] is False
    assert p["kontinotera_plati_mm"] == [880, 930]
    assert any("εκτός τυποποίησης" in x for x in p["evrimata"])
    assert an["synopsi"]["ektos_typopoiisis"] == 1


def test_typos_kai_psets(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ 1", 0.0)
    kt.porta("ΠΟΡΤΑ 2", 5.0)
    kt.porta("ΠΟΡΤΑ 3", 10.0, op="SINGLE_SWING_RIGHT")
    g, an = _trexe(tmp_path, kt)
    assert an["synopsi"]["typoi"] == 2
    t1, t2 = (_typos(g, f"ΠΟΡΤΑ {i}") for i in (1, 2))
    assert t1 == t2 and t1.is_a("IfcDoorType") and t1.OperationType == "SINGLE_SWING_LEFT"
    ps = uel.get_psets(t1)
    assert ps["Pset_ManufacturerTypeInformation"]["Manufacturer"] == "EURODOORwood"
    assert ps["Pset_DoorCommon"]["Reference"]
    assert _typos(g, "ΠΟΡΤΑ 3").OperationType == "SINGLE_SWING_RIGHT"
    assert len(g.by_type("IfcRelDefinesByType")) == 2


def test_kratai_globalid_kai_thesi(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ Θ", 2.0, anapoda=True)
    prin = np.array(upl.get_local_placement(kt.f.by_guid(_gid("ΠΟΡΤΑ Θ")).ObjectPlacement))
    g, _ = _trexe(tmp_path, kt)
    porta = g.by_guid(_gid("ΠΟΡΤΑ Θ"))
    assert np.allclose(np.array(upl.get_local_placement(porta.ObjectPlacement)), prin)
    for x in uel.get_parts(porta):
        assert np.allclose(np.array(upl.get_local_placement(x.ObjectPlacement)), prin)


def test_xoris_operationtype_paraleipetai(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ Χ", 0.0, op=None)
    kt.porta("ΠΟΡΤΑ Δ2", 5.0, op="DOUBLE_DOOR_SINGLE_SWING")
    g, an = _trexe(tmp_path, kt)
    assert an["synopsi"]["portes"] == 0 and an["synopsi"]["paraleipsi"] == 2
    logoi = {x["onoma"]: x["logos"] for x in an["paraleipseis"]}
    assert "koufomata-fora" in logoi["ΠΟΡΤΑ Χ"] and "δίφυλλη" in logoi["ΠΟΡΤΑ Δ2"]
    assert uel.get_parts(g.by_guid(_gid("ΠΟΡΤΑ Χ"))) == []


def test_ntetermenismos(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ 1", 0.0)
    kt.porta("ΠΟΡΤΑ 2", 5.0, platos=0.981, op="SINGLE_SWING_RIGHT")
    a = kt.grapse(tmp_path / "a.ifc")
    ap1 = efarmose(a, tmp_path / "b1.ifc")
    ap2 = efarmose(a, tmp_path / "b2.ifc")
    gid = [sorted(x.GlobalId for x in ifcopenshell.open(str(p)).by_type("IfcRoot")) for p in (ap1.arxeio, ap2.arxeio)]
    assert gid[0] == gid[1] and len(set(gid[0])) == len(gid[0])
    assert ap1.anafora["portes"] == ap2.anafora["portes"]


def test_megali_gonia_dinei_evrima(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ Γ", 0.0)
    _, an = _trexe(tmp_path, kt, Rythmiseis(gonia_anoigmatos_deg=180))
    (p,) = an["portes"]
    assert p["gonies_tomis_deg"] and any("τέμνει" in x for x in p["evrimata"])


def test_gid_kai_agnosto(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ 1", 0.0)
    kt.porta("ΠΟΡΤΑ 2", 5.0)
    _, an = _trexe(tmp_path, kt, Rythmiseis(globalid=(_gid("ΠΟΡΤΑ 2"),)))
    assert [x["onoma"] for x in an["portes"]] == ["ΠΟΡΤΑ 2"]
    with pytest.raises(ValueError, match="GlobalId"):
        efarmose(tmp_path / "a.ifc", tmp_path / "c.ifc", Rythmiseis(globalid=("agnosto",)))


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kt = _Ktirio()
    kt.porta("ΠΟΡΤΑ 1", 0.0)
    a = kt.grapse(tmp_path / "a.ifc")
    b = tmp_path / "b.ifc"
    assert main(["porta-parametriki", str(a), str(b)]) == 0
    assert arxeio_anaforas(b).is_file() and "πόρτες 1" in capsys.readouterr().out
    assert main(["porta-parametriki", str(a), str(b)]) == 2  # υπάρχει ήδη
    assert main(["porta-parametriki", str(a), str(b), "--force", "--gonia-anoigmatos-deg", "180"]) == 1
    assert main(["porta-parametriki", str(a), str(tmp_path / "c.ifc"), "--pachos-fyllou-mm", "-1"]) == 2
