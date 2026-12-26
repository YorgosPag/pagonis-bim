"""ΡΟΛΟ-ΠΑΡ-04 (#505): παραμετρικό ρολό (πρώτο / τυπικό / τερματικό φυλλαράκι, πλήθος από το ύψος). Μόνο συνθετικά IFC.

Τα νούμερα του κοινού παραδείγματος (p 0,055 · πρώτο 0,04 · τερματικό 0,07) είναι τα ίδια με τα τεστ της σελίδας
(`kourtinaTyligmatos`, pagonis-elegxoi `public/v3/arthroseis.js`): ίδιο H → ίδιο πλήθος στο IFC και στη σελίδα."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.project
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import numpy as np
import pytest

from pagonis_bim.rola_arthrosi.rola import korifes_stoixeiou
from pagonis_bim.rola_parametriko import Rythmiseis, arxeio_anaforas, efarmose, fortose_rythmiseis, plithos_typikon
from pagonis_bim.rola_parametriko.parametriko import PSET, _korifes_trigonon, _platoi_odigou

P, HF, HB, HS, T = 0.055, 0.04, 0.07, 0.05, 0.012  # βήμα, πρώτο, τερματικό, τυπικό, πάχος (μέτρα)


@pytest.mark.parametrize(("H", "n"), [(2.20, 38), (1.00, 17), (0.99, 16), (0.15, 1), (0.11, 0), (0.10, 0), (0.05, 0)])
def test_plithos_idio_me_ti_selida(H: float, n: int) -> None:
    assert plithos_typikon(H, HF, HB, P) == n


class _Ktirio:
    """IFC4X3 σε mm· κάθε στοιχείο κουτί (μήκος κατά x, πάχος y, ύψος z), θέσεις σε μέτρα."""

    def __init__(self) -> None:
        f = ifcopenshell.api.project.create_file(version="IFC4X3")
        ergo = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="Δ")
        ifcopenshell.api.run("unit.assign_unit", f, length={"is_metric": True, "raw": "MILLIMETERS"})
        model = ifcopenshell.api.run("context.add_context", f, context_type="Model")
        self.ctx = ifcopenshell.api.run(
            "context.add_context",
            f,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=model,
        )
        self.orofos = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name="01")
        ifcopenshell.api.run("aggregate.assign_object", f, products=[self.orofos], relating_object=ergo)
        self.f = f

    def kouti(
        self,
        klasi: str,
        onoma: str,
        x: float,
        z: float,
        dx: float,
        dz: float,
        *,
        dy: float = 0.02,
        y: float = 0.0,
        pd: str = "",
        ot: str = "",
    ) -> Any:
        e = ifcopenshell.api.run("root.create_entity", self.f, ifc_class=klasi, name=onoma)
        if pd:
            e.PredefinedType = pd
        if ot:
            e.ObjectType = ot
        rep = ifcopenshell.api.run(
            "geometry.add_wall_representation", self.f, context=self.ctx, length=dx, height=dz, thickness=dy
        )
        ifcopenshell.api.run("geometry.assign_representation", self.f, product=e, representation=rep)
        m = np.eye(4)
        m[:3, 3] = [x, y, z]
        ifcopenshell.api.run("geometry.edit_object_placement", self.f, product=e, matrix=m)
        return e

    def rolo(
        self,
        x: float,
        z_kato: float,
        *,
        opi: bool = False,
        koufoma_z: float | None = 0.0,
        odigoi_z: float = 0.0,
        grammi: float = 2.2,
        typika: int = 5,
        arthrosi: bool = False,
    ) -> dict[str, Any]:
        """Κούφωμα → ρολό SHUTTER → κουτί, 2 οδηγοί, κόμβος ΚΟΥΡΤΙΝΑ → φυλλαράκια (κουρτίνα με κάτω άκρο z_kato)."""
        k = self.kouti
        if koufoma_z is None:
            g = ifcopenshell.api.run("root.create_entity", self.f, ifc_class="IfcWindow", name="Π")
        else:
            g = k("IfcWindow", "Π", x, koufoma_z, 1.0, grammi + 0.2 - koufoma_z, dy=0.06, y=0.1)
        ifcopenshell.api.run("spatial.assign_container", self.f, products=[g], relating_structure=self.orofos)
        rolo = ifcopenshell.api.run("root.create_entity", self.f, ifc_class="IfcShadingDevice", name="Ρ")
        rolo.PredefinedType = "SHUTTER"
        ifcopenshell.api.run("geometry.edit_object_placement", self.f, product=rolo, matrix=_thesi(x))
        komvos = ifcopenshell.api.run("root.create_entity", self.f, ifc_class="IfcShadingDevice", name="Κ")
        komvos.PredefinedType, komvos.ObjectType = "USERDEFINED", "ΚΟΥΡΤΙΝΑ"
        ifcopenshell.api.run("geometry.edit_object_placement", self.f, product=komvos, matrix=_thesi(x))
        meri = [
            k("IfcShadingDevice", "Κουτί", x, grammi, 1.0, 0.2, pd="USERDEFINED", ot="ΚΟΥΤΙ"),
            k("IfcShadingDevice", "Ο1", x, odigoi_z, 0.03, grammi - odigoi_z, pd="USERDEFINED", ot="ΟΔΗΓΟΣ"),
            k("IfcShadingDevice", "Ο2", x + 0.97, odigoi_z, 0.03, grammi - odigoi_z, pd="USERDEFINED", ot="ΟΔΗΓΟΣ"),
            komvos,
        ]
        fylla = [k("IfcShadingDevice", "τερμ", x + 0.03, z_kato, 0.94, HB, dy=T, pd="USERDEFINED", ot="ΦΥΛΛΑΡΑΚΙ")]
        for i in range(typika):
            fylla.append(
                k(
                    "IfcShadingDevice",
                    f"τ{i}",
                    x + 0.03,
                    z_kato + HB + i * P,
                    0.94,
                    HS,
                    dy=T,
                    pd="USERDEFINED",
                    ot="ΦΥΛΛΑΡΑΚΙ",
                )
            )
        fylla.append(
            k(
                "IfcShadingDevice",
                "πρώτο",
                x + 0.03,
                z_kato + HB + typika * P,
                0.94,
                HF,
                dy=T,
                pd="USERDEFINED",
                ot="ΦΥΛΛΑΡΑΚΙ",
            )
        )
        yliko = ifcopenshell.api.run("material.add_material", self.f, name="Αλουμίνιο")
        ifcopenshell.api.run("material.assign_material", self.f, products=fylla, material=yliko)
        ifcopenshell.api.run("aggregate.assign_object", self.f, products=fylla, relating_object=komvos)
        ifcopenshell.api.run("aggregate.assign_object", self.f, products=meri, relating_object=rolo)
        ifcopenshell.api.run("aggregate.assign_object", self.f, products=[rolo], relating_object=g)
        if opi:
            o = k("IfcOpeningElement", "οπή", x, 0.0, 1.0, grammi + 0.2, dy=0.3, y=-0.05)
            t = k("IfcWall", "τοίχος", x - 0.5, 0.0, 2.0, 3.0, dy=0.25, y=-0.02)
            ifcopenshell.api.run("feature.add_feature", self.f, feature=o, element=t)
            ifcopenshell.api.run("feature.add_filling", self.f, opening=o, element=g)
        if arthrosi:
            ps = ifcopenshell.api.run("pset.add_pset", self.f, product=komvos, name="PAGONIS_Arthrosi")
            ifcopenshell.api.run(
                "pset.edit_pset",
                self.f,
                pset=ps,
                properties={
                    "JointType": "ROLL",
                    "LowerLimit": 0.0,
                    "UpperLimit": 1000.0 * (grammi - z_kato),
                    "DefaultValue": 0.0,
                },
            )
        return {"goneas": g, "rolo": rolo, "komvos": komvos, "fylla": fylla}

    def grapse(self, p: Path) -> Path:
        self.f.write(str(p))
        return p


def _thesi(x: float) -> Any:
    m = np.eye(4)
    m[0, 3] = x
    return m


def _trexe(tmp_path: Path, kt: _Ktirio, r: Rythmiseis | None = None) -> tuple[Any, dict[str, Any]]:
    ap = efarmose(kt.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc", r)
    return ifcopenshell.open(str(ap.arxeio)), ap.anafora


def test_pliris_kouti_kai_mesa_sto_ifc(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.rolo(0.0, 1.2)
    f, a = _trexe(tmp_path, kt)
    assert a["synopsi"]["rola"] == 1, a
    r = a["rola"][0]
    assert r["H_m"] == pytest.approx(2.2)
    assert r["typika"] == 38
    assert r["fyllarakia_meta"] == 40
    par = r["parametroi_m"]
    assert par["SlatPitch"] == pytest.approx(P)
    assert par["SlatHeight"] == pytest.approx(HS)
    assert par["FirstSlatHeight"] == pytest.approx(HF)
    assert par["BottomBarHeight"] == pytest.approx(HB)
    assert par["SlatThickness"] == pytest.approx(T)
    assert par["GuideWidth"] == pytest.approx(0.03)
    assert r["arthrosi"]["thesi_simera"] == pytest.approx(1.2 / 2.2, abs=1e-6)
    assert r["DepthDirection_topiko"] == pytest.approx([0.0, -1.0, 0.0])  # από το κούφωμα (y 0,10) προς τα έξω
    assert r["piges"]["DepthDirection"].startswith("γεωμετρία")
    typos = f.by_type("IfcShadingDeviceType")
    assert len(typos) == 1 and typos[0].PredefinedType == "SHUTTER"
    ps = uel.get_psets(typos[0])[PSET]
    assert ps["SlatPitch"] == pytest.approx(55.0)
    assert len(ps["SlatProfile"]) == 8 and len(ps["DepthDirection"]) == 3
    komvos = f.by_guid(r["komvos"])
    fylla = sorted(uel.get_parts(komvos), key=lambda e: e.ObjectPlacement.RelativePlacement.Location.Coordinates[2])
    assert len(fylla) == 40
    assert all(e.ObjectType == "ΦΥΛΛΑΡΑΚΙ" for e in fylla)
    mapped = [e for e in fylla if e.Representation.Representations[0].RepresentationType == "MappedRepresentation"]
    assert len(mapped) == 38
    assert fylla[0].ObjectPlacement.RelativePlacement.Location.Coordinates[2] == pytest.approx(0.0, abs=1e-6)
    assert uel.get_material(fylla[0]).Name == "Αλουμίνιο"
    assert uel.get_type(f.by_guid(r["gid"])) == typos[0]
    assert not {"τ0", "πρώτο", "τερμ"} & {e.Name for e in f.by_type("IfcShadingDevice")}
    assert json.loads(json.dumps(a))["v"] == 1


def test_opi_proigeitai_kai_diafonia_odigon(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.rolo(0.0, 1.2, opi=True, koufoma_z=0.1, odigoi_z=0.05)
    _, a = _trexe(tmp_path, kt)
    r = a["rola"][0]
    assert r["kato_anoigmatos"]["pigi"].startswith("οπή")
    assert r["H_m"] == pytest.approx(2.2)
    assert len(r["evrimata"]) == 2  # κούφωμα 0,10 και οδηγοί 0,05 ≠ οπή 0,00


def test_xoris_anoigma_paraleipetai(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.rolo(0.0, 1.2, koufoma_z=None)
    _, a = _trexe(tmp_path, kt)
    assert a["synopsi"]["rola"] == 0
    assert "κάτω άκρο" in a["paraleipseis"][0]["logos"]


def test_kato_akro_apo_ta_meri_tou_koufomatos(tmp_path: Path) -> None:
    """Κούφωμα χωρίς δική του γεωμετρία: μετρούν τα μέρη του (και τα εγγόνια), όχι άλλο σκίαστρο."""
    kt = _Ktirio()
    a1 = kt.rolo(0.0, 1.2, koufoma_z=None)
    fyllo = ifcopenshell.api.run("root.create_entity", kt.f, ifc_class="IfcElementAssembly", name="Φ")
    telaro = kt.kouti("IfcMember", "ΤΕΛΑΡΟ", 0.0, 0.0, 1.0, 2.4, dy=0.06, y=0.1)
    pixaki = kt.kouti("IfcMember", "ΠΗΧΑΚΙ", 0.0, 0.3, 1.0, 0.05, dy=0.06, y=0.1)
    skiastro = kt.kouti("IfcShadingDevice", "ΑΛΛΟ", 0.0, -0.5, 1.0, 0.1)
    ifcopenshell.api.run("aggregate.assign_object", kt.f, products=[telaro], relating_object=fyllo)
    ifcopenshell.api.run(
        "aggregate.assign_object", kt.f, products=[fyllo, pixaki, skiastro], relating_object=a1["goneas"]
    )
    _, a = _trexe(tmp_path, kt)
    assert a["synopsi"]["paraleipsi"] == 0
    r = a["rola"][0]
    assert r["kato_anoigmatos"] == {"z_m": 0.0, "pigi": f"μέρη κουφώματος {a1['goneas'].GlobalId}"}
    assert r["H_m"] == pytest.approx(2.2)


def test_korifes_trigonon_idies_me_ton_pyrina() -> None:
    kt = _Ktirio()
    e = kt.kouti("IfcMember", "Μ", 0.0, 0.0, 1.0, 1.0)
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    assert _korifes_trigonon(e, 0.001) is None  # εξώθηση: μένει στον πυρήνα
    simeia = [[0.0, 0.0, 0.0], [900.0, 0.0, 0.0], [0.0, 40.0, 0.0], [0.0, 0.0, 700.0], [9e9, 9e9, 9e9]]
    e.Representation.Representations[0].Items = [
        kt.f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=kt.f.create_entity("IfcCartesianPointList3D", CoordList=simeia),  # το τελευταίο αχρησιμοποίητο
            Closed=True,
            CoordIndex=[[1, 3, 2], [1, 2, 4], [2, 3, 4], [3, 1, 4]],
        )
    ]
    e.Representation.Representations[0].RepresentationType = "Tessellation"
    c, n = np.cos(0.4), np.sin(0.4)
    m = np.array([[c, -n, 0, 3.0], [n, c, 0, -2.0], [0, 0, 1, 1.5], [0, 0, 0, 1]])
    ifcopenshell.api.run("geometry.edit_object_placement", kt.f, product=e, matrix=m)
    a, b = _korifes_trigonon(e, 0.001), korifes_stoixeiou(s, e)
    assert a is not None and b is not None
    assert np.allclose(np.sort(np.unique(a.round(7), axis=0), 0), np.sort(np.unique(b.round(7), axis=0), 0), atol=1e-6)


@pytest.mark.parametrize("gonia", [0.0, 0.7])
def test_dyo_odigoi_se_ena_stoixeio(tmp_path: Path, gonia: float) -> None:
    """Ένα στοιχείο ΟΔΗΓΟΣ με τους δύο οδηγούς: το GuideWidth είναι του ενός οδηγού, όχι όλο το πλάτος του ρολού."""
    kt = _Ktirio()
    kt.rolo(0.0, 1.2)
    o1, o2 = sorted((e for e in kt.f.by_type("IfcShadingDevice") if e.ObjectType == "ΟΔΗΓΟΣ"), key=lambda e: e.Name)
    simeia = [[x0 + dx, y, z] for x0 in (0.0, 970.0) for dx in (0.0, 30.0) for y in (0.0, 20.0) for z in (0.0, 2200.0)]
    edres = [[1, 2, 4, 3], [5, 7, 8, 6], [1, 5, 6, 2], [3, 4, 8, 7], [1, 3, 7, 5], [2, 6, 8, 4]]
    rep = o1.Representation.Representations[0]
    rep.Items = [
        kt.f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=kt.f.create_entity("IfcCartesianPointList3D", CoordList=simeia),
            Closed=True,
            CoordIndex=[[d + i for i in t] for d in (0, 8) for a, b, c, e in edres for t in ((a, b, c), (a, c, e))],
        )
    ]
    rep.RepresentationType = "Tessellation"
    ifcopenshell.api.run("root.remove_product", kt.f, product=o2)
    c, n = np.cos(gonia), np.sin(gonia)
    strofi = np.array([[c, -n, 0, 0], [n, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
    theseis = {e: upl.get_local_placement(e.ObjectPlacement) for e in kt.f.by_type("IfcElement") if e.ObjectPlacement}
    for e, m in theseis.items():
        m = np.array(m)
        m[:3, 3] *= 0.001
        ifcopenshell.api.run("geometry.edit_object_placement", kt.f, product=e, matrix=strofi @ m)
    _, a = _trexe(tmp_path, kt)
    r = a["rola"][0]
    assert r["parametroi_m"]["GuideWidth"] == pytest.approx(0.03, abs=1e-6)
    assert r["piges"]["GuideWidth"].startswith("μέτρηση")


def test_platoi_odigou() -> None:
    assert _platoi_odigou(np.array([0.0, 0.03]), 0.5) == pytest.approx([0.03])  # χωριστός οδηγός
    assert _platoi_odigou(np.array([0.0, 0.03, 0.96, 1.0]), 0.5) == pytest.approx([0.03, 0.04])
    assert _platoi_odigou(np.array([0.0, 1.0]), 0.5) == []  # ενιαίο κομμάτι σε όλο το πλάτος: όχι ζεύγος οδηγών


def test_poly_xamilo_anoigma(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.rolo(0.0, 2.12, koufoma_z=2.1, odigoi_z=2.1, typika=1)  # H = 0,10 < πρώτο + τερματικό
    _, a = _trexe(tmp_path, kt)
    r = a["rola"][0]
    assert r["H_m"] == pytest.approx(0.1)
    assert r["typika"] == 0
    assert r["proeidopoiiseis"]


def test_geometria_ton_neon_fyllon(tmp_path: Path) -> None:
    """Γεωμετρία στον κόσμο (και των IfcMappedItem): τερματικό στο κάτω άκρο, τυπικό k στο z0 + hB + k·p."""
    import ifcopenshell.geom

    from pagonis_bim.rola_arthrosi.rola import korifes_stoixeiou

    kt = _Ktirio()
    kt.rolo(0.0, 1.2, koufoma_z=0.3)
    f, a = _trexe(tmp_path, kt)
    rythm = ifcopenshell.geom.settings()
    rythm.set("use-world-coords", True)
    fylla = {e.Name: korifes_stoixeiou(rythm, e) for e in uel.get_parts(f.by_guid(a["rola"][0]["komvos"]))}
    n = a["rola"][0]["typika"]
    assert n == plithos_typikon(1.9, HF, HB, P) == 33
    v = fylla["Κ · τερματικό"]
    assert (v[:, 2].min(), v[:, 2].max()) == (pytest.approx(0.3), pytest.approx(0.3 + HB))
    for i in (1, n):
        v = fylla[f"Κ · τυπικό {i}"]
        assert v[:, 2].min() == pytest.approx(0.3 + HB + (i - 1) * P)
        assert np.ptp(v[:, 2]) == pytest.approx(HS)
        assert np.ptp(v[:, 1]) == pytest.approx(T)
        assert np.ptp(v[:, 0]) == pytest.approx(0.94)
        assert v[:, 0].min() == pytest.approx(0.03)
    v = fylla["Κ · πρώτο"]
    assert v[:, 2].min() == pytest.approx(0.3 + HB + n * P)


def test_arthrosi_pano_orio_iso_me_H(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.rolo(0.0, 1.2, arthrosi=True)
    f, a = _trexe(tmp_path, kt)
    r = a["rola"][0]
    assert r["arthrosi"]["prin_m"]["UpperLimit"] == pytest.approx(1.0)
    assert r["arthrosi"]["meta_m"]["UpperLimit"] == pytest.approx(2.2)
    ps = uel.get_psets(f.by_guid(r["komvos"]))["PAGONIS_Arthrosi"]
    assert ps["UpperLimit"] == pytest.approx(2200.0)
    assert ps["LowerLimit"] == 0.0
    assert ps["DefaultValue"] == pytest.approx(1.2 / 2.2, abs=1e-6)


def test_dyo_rola_enas_typos_kai_arnisi_xanapernou(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.rolo(0.0, 1.2)
    kt.rolo(2.0, 1.0)
    _f, a = _trexe(tmp_path, kt)
    assert a["synopsi"]["rola"] == 2 and a["synopsi"]["typoi"] == 1
    ap = efarmose(tmp_path / "b.ifc", tmp_path / "c.ifc")
    assert ap.anafora["synopsi"]["rola"] == 0 and len(ap.anafora["paraleipseis"]) == 2


def test_rythmiseis_kai_arxeio_anaforas(tmp_path: Path) -> None:
    p = tmp_path / "r.json"
    p.write_text(json.dumps({"slat_pitch": 0.06, "first_profile": [[0, 0], [0.01, 0], [0.01, 0.04], [0, 0.04]]}))
    r = fortose_rythmiseis(p)
    assert r.slat_pitch == 0.06 and r.first_profile is not None
    with pytest.raises(ValueError):
        fortose_rythmiseis(None, slat_pitch=-1.0)
    assert arxeio_anaforas(tmp_path / "x.ifc").name == "x.ifc.rola_parametriko.json"


def test_glb_arthroseis_pedio_rolo(tmp_path: Path) -> None:
    """Το `rolo` όπως το διαβάζει το `rolo_parametriko.js`: μέτρα, ζεύγη [βάθος, ύψος], βάθος σε κόσμο 3D (Y πάνω)."""
    from pagonis_bim.glb_arthroseis.arthroseis import PEDIA, arthroseis_ifc

    kt = _Ktirio()
    kt.rolo(0.0, 1.2)
    f, a = _trexe(tmp_path, kt)
    provl: list[dict[str, Any]] = []
    apo = arthroseis_ifc(f, provl)
    assert "rolo" in PEDIA and not provl
    r = a["rola"][0]
    gids = [r["gid"], r["komvos"], *r["nea"]]
    assert all("rolo" in apo[g] for g in gids)
    ro = apo[r["nea"][1]]["rolo"]
    assert ro["SlatPitch"] == pytest.approx(P) and ro["SlatHeight"] == pytest.approx(HS)
    assert ro["FirstSlatHeight"] == pytest.approx(HF) and ro["BottomBarHeight"] == pytest.approx(HB)
    assert ro["GuideWidth"] == pytest.approx(0.03) and ro["SlatThickness"] == pytest.approx(T)
    assert ro["DepthDirection"] == pytest.approx([0.0, 0.0, 1.0])  # −Y του IFC → +Z του 3D
    for n, h in (("SlatProfile", HS), ("FirstSlatProfile", HF), ("BottomBarProfile", HB)):
        d = np.asarray(ro[n])
        assert d.shape == (4, 2)
        assert np.ptp(d[:, 1]) == pytest.approx(h, abs=1e-3)
        assert d[:, 0].min() == pytest.approx(-d[:, 0].max())  # βάθος κεντραρισμένο
    # τα πόδια του ρολού (κουτί, οδηγοί) δεν είναι κάτω από τον κόμβο, αλλά είναι κάτω από το ρολό: παίρνουν rolo
    assert all("rolo" in apo[e.GlobalId] for e in uel.get_parts(f.by_guid(r["gid"])))


def test_glb_arthroseis_misa_akra_provlima(tmp_path: Path) -> None:
    from pagonis_bim.glb_arthroseis.arthroseis import arthroseis_ifc

    kt = _Ktirio()
    kt.rolo(0.0, 1.2)
    f, a = _trexe(tmp_path, kt)
    typos = f.by_type("IfcShadingDeviceType")[0]
    pset = next(p for p in typos.HasPropertySets if p.Name == PSET)
    pset.HasProperties = [p for p in pset.HasProperties if p.Name != "BottomBarProfile"]
    provl: list[dict[str, Any]] = []
    apo = arthroseis_ifc(f, provl)
    ro = apo[a["rola"][0]["gid"]]["rolo"]
    assert not any(k.startswith(("First", "BottomBar")) for k in ro)
    assert any("τέσσερα" in p["provlima"] for p in provl)


def test_ids_R05_prasino_meta(tmp_path: Path) -> None:
    """Το IDS `ids/ROLA.ids` R05: το ρολό χωρίς παραμετρικό τύπο αποτυγχάνει, μετά το rola-parametriko περνά."""
    from pagonis_bim.ids import elegxos

    ids = Path(__file__).resolve().parents[1] / "ids" / "ROLA.ids"

    def r05(ifc: Path) -> tuple[int, int]:
        d = elegxos(ifc, ids).dedomena
        p = next(x for x in d["prodiagrafes"] if x["onoma"].startswith("R05"))
        return p["efarmosima"], p["apotyxies"]

    kt = _Ktirio()
    kt.rolo(0.0, 1.2)
    a = kt.grapse(tmp_path / "a.ifc")
    assert r05(a) == (1, 1)
    b = tmp_path / "b.ifc"
    efarmose(a, b, Rythmiseis())
    assert r05(b) == (1, 0)


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from pagonis_bim.cli import main

    kt = _Ktirio()
    kt.rolo(0.0, 1.2)
    a = kt.grapse(tmp_path / "a.ifc")
    b = tmp_path / "b.ifc"
    assert main(["rola-parametriko", str(a), str(b), "--slat-pitch", "0.055"]) == 0
    assert "ρολά 1" in capsys.readouterr().out
    anafora = json.loads((tmp_path / "b.ifc.rola_parametriko.json").read_text(encoding="utf-8"))
    assert anafora["rola"][0]["parametroi_m"]["SlatPitch"] == pytest.approx(0.055)
    # έξοδος που υπάρχει χωρίς --force, ή άκυρη τιμή ⇒ 2
    assert main(["rola-parametriko", str(a), str(b)]) == 2
    assert main(["rola-parametriko", str(a), str(tmp_path / "c.ifc"), "--slat-pitch", "-1"]) == 2
    assert main(["rola-parametriko", str(a), str(b), "--force", "--antistrofi-vathous"]) == 0
    anafora = json.loads((tmp_path / "b.ifc.rola_parametriko.json").read_text(encoding="utf-8"))
    assert anafora["rola"][0]["DepthDirection_topiko"] == pytest.approx([0.0, 1.0, 0.0])


def _vapse(kt: _Ktirio, fylla: list[Any], xroma: tuple[float, float, float], onoma: str = "ΡΟΛΟ") -> None:
    """Στιλ στο στερεό και layer στην αναπαράσταση κάθε φυλλαρακιού, όπως τα γράφει ο παραγωγός."""
    f = kt.f
    rgb = f.createIfcColourRgb(None, *xroma)
    stil = f.createIfcSurfaceStyle(onoma, "BOTH", [f.createIfcSurfaceStyleShading(rgb, 0.0)])
    reps = [x.Representation.Representations[0] for x in fylla]
    for rep in reps:
        f.createIfcStyledItem(rep.Items[0], [stil], None)
    f.createIfcPresentationLayerAssignment(f"L_{onoma}", None, reps, None)


def _xroma(f: Any, e: Any) -> tuple[float, ...]:
    s = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), e)
    (m,) = s.geometry.materials
    return tuple(round(x, 3) for x in (m.diffuse.r(), m.diffuse.g(), m.diffuse.b()))


def _nea(f: Any, r: dict[str, Any]) -> list[Any]:
    return [f.by_guid(g) for g in r["nea"]]


def test_stil_kai_layer_apo_to_katotero_typiko(tmp_path: Path) -> None:
    kt = _Ktirio()
    prasino, kokkino = (0.1, 0.6, 0.2), (0.8, 0.1, 0.1)
    _vapse(kt, kt.rolo(0.0, 1.2)["fylla"], prasino, "ΠΡΑΣΙΝΟ")
    _vapse(kt, kt.rolo(3.0, 1.2)["fylla"], kokkino, "ΚΟΚΚΙΝΟ")
    f, a = _trexe(tmp_path, kt)
    assert a["synopsi"]["typoi"] == 2  # ίδιες διαστάσεις, άλλη εμφάνιση
    vrethikan = {}
    for r in a["rola"]:
        (onoma,) = r["emfanisi"]["stil"]
        assert r["emfanisi"]["layers"] == [f"L_{onoma}"]
        nea = _nea(f, r)
        (vrethikan[onoma],) = {_xroma(f, e) for e in nea}
        (layer,) = [x for x in f.by_type("IfcPresentationLayerAssignment") if x.Name == f"L_{onoma}"]
        reps = {e.Representation.Representations[0] for e in nea}
        reps.add(f.by_guid(r["typos"]).RepresentationMaps[0].MappedRepresentation)
        assert set(layer.AssignedItems) == reps  # και κανένα υπόλοιπο από τα παλιά
    assert vrethikan == {"ΠΡΑΣΙΝΟ": prasino, "ΚΟΚΚΙΝΟ": kokkino}


def test_xoris_stil_den_prostithetai_tipota(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.rolo(0.0, 1.2)
    f, a = _trexe(tmp_path, kt)
    assert not f.by_type("IfcStyledItem") and not f.by_type("IfcPresentationLayerAssignment")
    assert a["rola"][0]["emfanisi"] == {"stil": [], "layers": []}
    assert a["rola"][0]["chamena_pset"] == [] and a["rola"][0]["proeidopoiiseis"] == []


def test_chamena_pset_stin_anafora(tmp_path: Path) -> None:
    kt = _Ktirio()
    fyllo = kt.rolo(0.0, 1.2)["fylla"][2]
    ps = ifcopenshell.api.run("pset.add_pset", kt.f, product=fyllo, name="Pset_Dokimi")
    ifcopenshell.api.run("pset.edit_pset", kt.f, pset=ps, properties={"Beta": "x", "Alfa": 1.0})
    _, a = _trexe(tmp_path, kt)
    r = a["rola"][0]
    assert r["chamena_pset"] == [
        {"gid": fyllo.GlobalId, "onoma": fyllo.Name, "pset": {"Pset_Dokimi": ["Alfa", "Beta"]}}
    ]
    assert len(r["proeidopoiiseis"]) == 1 and "Pset_Dokimi" in r["proeidopoiiseis"][0]


def test_dyo_rola_sto_idio_koufoma(tmp_path: Path) -> None:
    kt = _Ktirio()
    a1, b1 = kt.rolo(0.0, 1.2), kt.rolo(1.0, 1.2)
    ifcopenshell.api.run("aggregate.assign_object", kt.f, products=[b1["rolo"]], relating_object=a1["goneas"])
    f, a = _trexe(tmp_path, kt)
    assert (a["synopsi"]["rola"], a["synopsi"]["typoi"], a["synopsi"]["paraleipsi"]) == (2, 1, 0)
    assert [r["typika"] for r in a["rola"]] == [38, 38]
    assert len({g for r in a["rola"] for g in r["nea"]}) == 80
    for r in a["rola"]:
        assert uel.get_aggregate(f.by_guid(r["gid"])).GlobalId == a1["goneas"].GlobalId
        assert {uel.get_aggregate(e).GlobalId for e in _nea(f, r)} == {r["komvos"]}


def _korifes(e: Any) -> Any:
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    return np.array(ifcopenshell.geom.create_shape(s, e).geometry.verts).reshape(-1, 3)


def test_strammeno_kai_metatopismeno_ktirio(tmp_path: Path) -> None:
    kt = _Ktirio()
    kt.rolo(0.0, 1.2)
    f0, a0 = _trexe(tmp_path, kt)
    g = np.radians(37.0)
    m = np.eye(4)
    m[:2, :2] = [[np.cos(g), -np.sin(g)], [np.sin(g), np.cos(g)]]
    m[:3, 3] = [120.0, -45.0, 6.5]
    k = np.diag([0.001, 0.001, 0.001, 1.0])
    ola = [e for e in kt.f.by_type("IfcProduct") if e.ObjectPlacement]
    theseis = {}
    for e in ola:
        t = np.array(upl.get_local_placement(e.ObjectPlacement), dtype=float)
        t[:3, 3] = (k @ t)[:3, 3]  # χιλιοστά → μέτρα
        theseis[e] = m @ t
    for e in ola:
        ifcopenshell.api.run("geometry.edit_object_placement", kt.f, product=e, matrix=theseis[e])
    (tmp_path / "s").mkdir()
    f1, a1 = _trexe(tmp_path / "s", kt)
    r0, r1 = a0["rola"][0], a1["rola"][0]
    assert r1["parametroi_m"] == pytest.approx(r0["parametroi_m"], abs=1e-5)
    assert r1["typika"] == r0["typika"] and r1["H_m"] == pytest.approx(2.2)
    assert r1["DepthDirection_topiko"] == pytest.approx([0.0, -1.0, 0.0], abs=1e-6)
    assert r1["nea"] == r0["nea"]
    for gid in r0["nea"]:
        prin, meta = _korifes(f0.by_guid(gid)), _korifes(f1.by_guid(gid))
        for v in prin @ m[:3, :3].T + m[:3, 3]:
            assert np.linalg.norm(meta - v, axis=1).min() < 1e-4


def test_idia_eisodos_idia_exodos(tmp_path: Path) -> None:
    kt = _Ktirio()
    for x in (0.0, 3.0):
        _vapse(kt, kt.rolo(x, 1.2, arthrosi=True)["fylla"], (0.5, 0.5, 0.5), f"Σ{x:g}")
    p = kt.grapse(tmp_path / "a.ifc")
    keimena = []
    for i in range(3):
        ap = efarmose(p, tmp_path / f"b{i}.ifc")
        grammes = ap.arxeio.read_text(encoding="utf-8").splitlines()
        keimena.append([x for x in grammes if not x.startswith("FILE_NAME")])
    assert keimena[0] == keimena[1] == keimena[2]
