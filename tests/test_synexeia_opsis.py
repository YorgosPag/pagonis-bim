"""Συνέχεια όψης στην πύλη (§107, ADR-0030): μόνο συνθετικά δεδομένα."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.guid
import numpy as np
import pytest

from pagonis_bim.epikalypseis.pyli import ARXEIO_PYLIS_MD, diavase_kanones, grapse_pyli, pyli
from pagonis_bim.epikalypseis.synexeia import Somata, Xoros, vlepei_mesa
from test_symfiliosi import Kouti, Mont, _plegma

RYTHMISI: dict[str, Any] = {
    "feron": {"klasi": ["IfcColumn", "IfcSlab", "IfcWall", "IfcBeam"], "yliko": "^BETON"},
    "monosi": {"klasi": "IfcCovering", "onoma": "^MONOSI"},
    "xamila": {"onoma": "^STITHAIO"},
    "eksostis": {"onoma": "^EKSOSTIS"},
    "agnooun": {"onoma": "^XROMA"},
    "pigi": "φανταστικός κανόνας",
}


def _kan(p: Path, **alla: Any) -> Path:
    eks = alla.pop("eksaireseis", [])
    p.write_text(json.dumps({"synexeia_opsis": RYTHMISI | alla, "eksaireseis": eks}), encoding="utf-8")
    return p


def _montelo(
    p: Path,
    epipleon: list[tuple[str, str, Kouti]] | None = None,
    xoris: str = "",
    moires: float = 0.0,
    psila: float = 6.0,
    logos: str | None = None,
) -> Path:
    """Κολόνα 40 × 40 σε δύο ορόφους. Η όψη προς −y έχει μόνωση 10 εκ. στον πρώτο όροφο, όχι στον δεύτερο."""
    m = Mont([("01", 0.0)])
    beton = ifcopenshell.api.material.add_material(m.f, name="BETON_30")
    gonia = np.radians(moires)
    strofi = np.array([[np.cos(gonia), -np.sin(gonia), 0], [np.sin(gonia), np.cos(gonia), 0], [0, 0, 1]])
    lista: list[tuple[str, str, Kouti]] = [
        ("IfcColumn", "KOLONA_1", (0, 0, 0, 0.4, 0.4, 3)),
        ("IfcColumn", "KOLONA_2", (0, 0, 3, 0.4, 0.4, psila)),
        ("IfcCovering", "MONOSI_1", (0, -0.1, 0, 0.4, 0, 3)),
        *(epipleon or []),
    ]
    for klasi, onoma, k in lista:
        if onoma == xoris:
            continue
        e = m.stoixeio(klasi, onoma, "01", [k])
        s = e.Representation.Representations[0].Items[0].Coordinates
        s.CoordList = [tuple(float(x) for x in strofi @ np.array(c)) for c in s.CoordList]
        if klasi in ("IfcColumn", "IfcSlab"):
            ifcopenshell.api.material.assign_material(m.f, products=[e], material=beton)
        if onoma.startswith("MONOSI") and logos is not None:
            ps = ifcopenshell.api.pset.add_pset(m.f, product=e, name="Monosi")
            ifcopenshell.api.pset.edit_pset(m.f, pset=ps, properties={"Logos": logos})
    return m.grapse(p)


def _trexe(tmp: Path, ifc: Path, **alla: Any) -> Any:
    return pyli(ifc, "episimi", kanones=_kan(tmp / "k.json", **alla), nimata=1)


def _asynexeies(r: Any) -> list[tuple[str, int, float]]:
    return [
        (e["a"]["onoma"], e["opsi_moires"], e["emvado_m2"])
        for e in r.dedomena["evrimata"]
        if e["eidos"] == "asynexeia" and e["kathestos"] == "lathos"
    ]


def _ektos(r: Any) -> dict[str, str]:
    return {e["stoixeio"]["onoma"]: e["logos"] for e in r.dedomena["synexeia_opsis"]["ektos"]}


@pytest.mark.parametrize("moires", [0.0, 33.0])
def test_leipei_i_synexeia(tmp_path: Path, moires: float) -> None:
    r = _trexe(tmp_path, _montelo(tmp_path / "a.ifc", moires=moires))
    assert not r.perna
    # μόνο η όψη που συνεχίζει, όχι γύρω γύρω (§107.2)
    assert _asynexeies(r) == [("KOLONA_2", 270 + int(moires), pytest.approx(0.4 * 3, rel=0.01))]
    e = r.dedomena["evrimata"][0]
    assert e["kommatia"][0]["apo"] == "κάτω"
    assert e["kommatia"][0]["z"] == pytest.approx([3.0, 6.0], abs=0.003)
    grapse_pyli(r, tmp_path / "ex")
    assert "η μόνωση σταματά" in (tmp_path / "ex" / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")


def test_me_to_kommati_perna(tmp_path: Path) -> None:
    synexeia = [("IfcCovering", "MONOSI_2", (0, -0.1, 3, 0.4, 0, 6))]
    assert _trexe(tmp_path, _montelo(tmp_path / "a.ifc", synexeia)).perna
    # μισό κομμάτι: λείπει το υπόλοιπο
    miso = [("IfcCovering", "MONOSI_2", (0, -0.1, 3, 0.4, 0, 5))]
    assert _asynexeies(_trexe(tmp_path, _montelo(tmp_path / "b.ifc", miso)))[0][2] == pytest.approx(0.4, rel=0.02)


def test_synexizei_mesa_apo_plaka_kai_se_epomeno_orofo(tmp_path: Path) -> None:
    # το ένα γυμνό κομμάτι δίνει συνέχεια στο επόμενο
    ano = [("IfcColumn", "KOLONA_3", (0.0, 0.0, 6.0, 0.4, 0.4, 9.0))]
    r = _trexe(tmp_path, _montelo(tmp_path / "a.ifc", ano))
    assert sorted(x[0] for x in _asynexeies(r)) == ["KOLONA_2", "KOLONA_3"]


def test_allo_epipedo_i_platos_den_metra(tmp_path: Path) -> None:
    # η πάνω κολόνα 5 εκ. πιο μέσα δεν είναι η ίδια όψη, και μόνωση στενότερη από το ελάχιστο δεν συνεχίζει
    mesa = [("IfcColumn", "MESA", (0.0, 0.05, 3.0, 0.4, 0.4, 6.0))]
    assert _trexe(tmp_path, _montelo(tmp_path / "a.ifc", mesa, xoris="KOLONA_2")).perna
    ifc = _montelo(tmp_path / "b.ifc")
    assert _trexe(tmp_path, ifc, oria={"min_platos_m": 0.5}).perna
    assert not _trexe(tmp_path, ifc, oria={"min_platos_m": 0.3}).perna


@pytest.mark.parametrize("moires", [0.0, 33.0])
def test_kathe_lorida_krinetai_moni_tis(tmp_path: Path, moires: float) -> None:
    # μόνωση στο 60 % του πλάτους: λείπει μόνο πάνω από αυτήν, 24 από τα 40 εκ.
    en = [("IfcCovering", "MONOSI_60", (0, -0.1, 0, 0.24, 0, 3))]
    r = _trexe(tmp_path, _montelo(tmp_path / "a.ifc", en, xoris="MONOSI_1", moires=moires))
    assert r.dedomena["evrimata"][0]["kommatia"][0]["gymno_platos_m"] == pytest.approx(0.4, abs=0.005)
    assert "η γυμνή όψη είναι φαρδύτερη" in r.dedomena["evrimata"][0]["logos"]
    assert _asynexeies(r) == [("KOLONA_2", 270 + int(moires), pytest.approx(0.24 * 3, rel=0.02))]
    assert r.dedomena["evrimata"][0]["kommatia"][0]["platos_m"] == pytest.approx(0.24, abs=0.005)
    # το υπόλοιπο 40 % έχει μόνωση από πάνω: δύο κομμάτια, το καθένα από τη δική του μεριά
    dyo = [*en, ("IfcCovering", "MONOSI_PANO", (0.24, -0.1, 6, 0.4, 0, 9)), ("IfcColumn", "K3", (0, 0, 6, 0.4, 0.4, 9))]
    r = _trexe(tmp_path, _montelo(tmp_path / "b.ifc", dyo, xoris="MONOSI_1", moires=moires))
    k2 = next(e for e in r.dedomena["evrimata"] if e["a"]["onoma"] == "KOLONA_2")
    assert [(k["apo"], k["platos_m"]) for k in k2["kommatia"]] == [("κάτω", pytest.approx(0.24, abs=0.005))]
    pano = [(e["stoixeio"]["onoma"], e["platos_m"]) for e in r.dedomena["synexeia_opsis"]["ektos"]]
    assert ("KOLONA_2", pytest.approx(0.16, abs=0.005)) in pano


def test_monosi_synexeias_pou_vlepei_mesa(tmp_path: Path) -> None:
    synexeia = [("IfcCovering", "MONOSI_2", (0.0, -0.1, 3.0, 0.4, 0.0, 6.0))]
    mprosta = (-2, -5, 0, 2, -0.1, 6)
    for typos, logos, perna in (
        ("INTERNAL", "συνέχεια όψης", False),
        ("INTERNAL", "θερμική", True),  # θερμική μόνωση από μέσα είναι θεμιτή
        ("EXTERNAL", "συνέχεια όψης", True),
        ("NOTDEFINED", "συνέχεια όψης", True),
    ):
        ifc = _xoros(_montelo(tmp_path / "a.ifc", synexeia, logos=logos), "X", typos, mprosta)
        r = _trexe(tmp_path, ifc, idiotita_logou="Monosi.Logos")
        lathi = sorted(e["a"]["onoma"] for e in r.dedomena["evrimata"] if e["eidos"] == "monosi_mesa")
        assert (r.perna, lathi) == (perna, [] if perna else ["MONOSI_1", "MONOSI_2"])
        kommatia = 2 if logos == "συνέχεια όψης" else 0
        assert r.dedomena["synexeia_opsis"]["monosi_mesa"] == {
            "kommatia": kommatia,
            "xoris_xoro": kommatia if typos == "NOTDEFINED" else 0,
        }
        grapse_pyli(r, tmp_path / typos)
        md = (tmp_path / typos / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")
        assert (f"Χωρίς συμπέρασμα {kommatia}" in md) is (typos == "NOTDEFINED" or not kommatia)
    # ο χώρος του διαμερίσματος συχνά περιέχει και τον τοίχο: η πίσω όψη, πάνω στον φέροντα, δεν βλέπει μέσα
    ifc = _montelo(tmp_path / "b.ifc", synexeia, logos="συνέχεια όψης")
    _xoros(ifc, "DIAMERISMA", "INTERNAL", (-2, -0.02, 0, 2, 5, 6))
    assert _trexe(tmp_path, ifc, idiotita_logou="Monosi.Logos").perna


def test_oti_den_mpainei_grafetai_me_ton_logo_tou(tmp_path: Path) -> None:
    # μέτωπο εξώστη
    r = _trexe(
        tmp_path,
        _montelo(tmp_path / "a.ifc", [("IfcSlab", "EKSOSTIS", (0, 0, 3, 0.4, 0.4, 3.2))], xoris="KOLONA_2"),
    )
    assert (r.perna, _ektos(r)) == (True, {"EKSOSTIS": "μέτωπο εξώστη"})
    # χαμηλό τοιχάκι: ούτε στη λίστα
    r = _trexe(
        tmp_path,
        _montelo(tmp_path / "b.ifc", [("IfcColumn", "STITHAIO", (0, 0, 3, 0.4, 0.4, 4))], xoris="KOLONA_2"),
    )
    assert (r.perna, _ektos(r)) == (True, {})
    # τοίχος μισό μέτρο μπροστά
    r = _trexe(tmp_path, _montelo(tmp_path / "c.ifc", [("IfcWall", "T", (-2, -0.7, 3, 2, -0.5, 6))]))
    assert (r.perna, _ektos(r)) == (True, {"KOLONA_2": "δεν βλέπει έξω"})
    # μόνωση μόνο από πάνω
    r = _trexe(tmp_path, _montelo(tmp_path / "d.ifc", [("IfcColumn", "KATO", (0, 0, -3, 0.4, 0.4, 0))]))
    assert [x[0] for x in _asynexeies(r)] == ["KOLONA_2"]
    assert _ektos(r) == {"KATO": "μόνωση μόνο από πάνω"}


def test_dyo_feronta_sto_idio_simeio(tmp_path: Path) -> None:
    # δύο κολόνες η μία μέσα στην άλλη: η πρώτη δεν γίνεται «μόνωση από κάτω» για τη δεύτερη
    kato = [("IfcColumn", f"KATO_{i}", (0, 0, -3, 0.4, 0.4, 0)) for i in (1, 2)]
    r = _trexe(tmp_path, _montelo(tmp_path / "a.ifc", kato, xoris="KOLONA_2"))
    assert _asynexeies(r) == []
    assert _ektos(r) == {"KATO_1": "μόνωση μόνο από πάνω", "KATO_2": "μόνωση μόνο από πάνω"}
    assert {e["apo"] for e in r.dedomena["synexeia_opsis"]["ektos"]} == {"πάνω"}


def _xoros(ifc: Path, onoma: str, typos: str, k: Kouti) -> Path:
    f = ifcopenshell.open(str(ifc))
    pr = next(e for e in f.by_type("IfcColumn"))
    e = f.create_entity("IfcSpace", ifcopenshell.guid.new(), Name=onoma, PredefinedType=typos)
    e.ObjectPlacement = pr.ObjectPlacement
    x0, y0, z0, x1, y1, z1 = (float(x) for x in k)
    g = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    opseis = [(1, 4, 3, 2), (5, 6, 7, 8), (1, 2, 6, 5), (2, 3, 7, 6), (3, 4, 8, 7), (4, 1, 5, 8)]
    soma = f.create_entity(
        "IfcPolygonalFaceSet",
        f.create_entity("IfcCartesianPointList3D", g),
        True,
        [f.create_entity("IfcIndexedPolygonalFace", o) for o in opseis],
    )
    cx = pr.Representation.Representations[0].ContextOfItems
    r = f.create_entity("IfcShapeRepresentation", cx, "Body", "Tessellation", [soma])
    e.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[r])
    f.write(str(ifc))
    return ifc


def test_o_xoros_mprosta_leei_an_einai_ekso(tmp_path: Path) -> None:
    mprosta = (-2, -5, 3, 2, -0.02, 6)
    # σαλόνι με 5 μ. ελεύθερα μπροστά: μέσα, όσο μακριά κι αν είναι ο απέναντι τοίχος
    ifc = _xoros(_montelo(tmp_path / "a.ifc"), "SALONI", "INTERNAL", mprosta)
    r = _trexe(tmp_path, ifc)
    assert r.perna and _ektos(r) == {"KOLONA_2": "δεν βλέπει έξω"}
    # ημιυπαίθριος με τοίχο στο 1,5 μ.: έξω, κι ας κλείνει μπροστά και κι ας τον περιέχει ο χώρος του διαμερίσματος
    toixos = [("IfcWall", "TOIXOS", (-2, -1.7, 0, 2, -1.5, 6))]
    ifc = _montelo(tmp_path / "b.ifc", toixos)
    assert _trexe(tmp_path, ifc).perna
    _xoros(_xoros(ifc, "HM-1", "USERDEFINED", (-2, -1.5, 3, 2, 0, 6)), "DIAMERISMA", "INTERNAL", mprosta)
    assert _asynexeies(_trexe(tmp_path, ifc, xoroi_ekso={"onoma": "^HM-"})) == [
        ("KOLONA_2", 270, pytest.approx(1.2, rel=0.01))
    ]
    # χώρος που δεν λέει μέσα ή έξω δεν αποφασίζει
    ifc = _xoros(_montelo(tmp_path / "c.ifc"), "ALLO", "NOTDEFINED", mprosta)
    assert len(_asynexeies(_trexe(tmp_path, ifc))) == 1


def test_zoni_armou(tmp_path: Path) -> None:
    ifc = _montelo(tmp_path / "a.ifc")
    armos = {"onoma": "αρμός 1–2", "kouti": [-1, -0.1, 0, 2, 0, 9], "pigi": "φανταστική μελέτη"}
    r = _trexe(tmp_path, ifc, armoi=[armos])
    assert (r.perna, _ektos(r)) == (True, {"KOLONA_2": "μέσα σε αρμό: αρμός 1–2"})
    # αρμός στην άλλη πλευρά της κολόνας δεν την αφορά
    assert not _trexe(tmp_path, ifc, armoi=[armos | {"kouti": [-1, 0.4, 0, 2, 0.5, 9]}]).perna


def test_kalymmeni_opsi_kai_xroma(tmp_path: Path) -> None:
    # τοίχος που ακουμπά στην όψη την καλύπτει, το χρώμα όχι
    toixos = [("IfcWall", "TOIXOS", (0.0, -3.0, 3.0, 0.4, 0.0, 6.0))]
    assert _trexe(tmp_path, _montelo(tmp_path / "a.ifc", toixos)).perna
    xroma = [("IfcCovering", "XROMA", (0.0, -0.002, 3.0, 0.4, 0.0, 6.0))]
    assert len(_asynexeies(_trexe(tmp_path, _montelo(tmp_path / "b.ifc", xroma)))) == 1


def _gymnes(r: Any) -> dict[tuple[str, int], str]:
    return {(e["stoixeio"]["onoma"], e["moires"]): e["zoni"] for e in r.dedomena["synexeia_opsis"]["gymnes"]["opseis"]}


def test_opseis_xoris_katholou_monosi(tmp_path: Path) -> None:
    """Οι τρεις πλευρές χωρίς καμία μόνωση βγαίνουν σε χωριστή λίστα. Η τέταρτη είναι λάθος συνέχειας, όχι εδώ."""
    epipleon: list[tuple[str, str, Kouti]] = [
        ("IfcSlab", "EKSOSTIS", (10, 0, 3, 12, 2, 3.2)),
        ("IfcColumn", "PERGOLA", (20, 0, 0, 20.3, 0.3, 3)),
        ("IfcWall", "TOIXOS", (0.5, -2, 0, 0.7, 2, 6)),  # κλείνει τη θέα προς +x
    ]
    ifc = _montelo(tmp_path / "a.ifc", epipleon)
    f = ifcopenshell.open(str(ifc))
    e = next(e for e in f.by_type("IfcColumn") if e.Name == "PERGOLA")  # ο ρόλος από ιδιότητα, όχι από το όνομα
    ifcopenshell.api.pset.edit_pset(
        f, pset=ifcopenshell.api.pset.add_pset(f, product=e, name="P"), properties={"Eidos": "pergola"}
    )
    f.write(str(ifc))
    xoris = _trexe(tmp_path, ifc)
    assert xoris.dedomena["synexeia_opsis"]["gymnes"] is None
    grapse_pyli(xoris, tmp_path / "x")
    assert "**δεν ελέγχθηκαν**" in (tmp_path / "x" / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")

    pergola = {"poia": {"idiotites": {"P.Eidos": "^pergola$"}}, "logos": "μένει εμφανής", "pigi": "φανταστική απόφαση"}
    kamia = {"poia": {"onoma": "^DEN_YPARXEI"}, "logos": "άλλο", "pigi": "φανταστική απόφαση"}
    voreia = {"onoma": "D-1 βόρεια", "kouti": [-1, 0.3, -1, 1, 0.5, 7], "moires": 90, "ekdosi": "επόμενη", "pigi": "x"}
    gymnes = {"ektos": [pergola, kamia], "zones": {"ισόγειο": ["01"]}, "ypogeies": ["ισόγειο"], "anamenontai": [voreia]}
    r = _trexe(tmp_path, ifc, gymnes=gymnes)
    assert _gymnes(r) == {(f"KOLONA_{i}", g): "ισόγειο" for i in (1, 2) for g in (90, 180)}
    gy = r.dedomena["synexeia_opsis"]["gymnes"]
    assert gy["zones"] == {
        "ισόγειο": {
            "opseis": 4,
            "m2": pytest.approx(4.8, rel=0.01),
            "anamenontai": 2,
            "anamenontai_m2": pytest.approx(2.4, rel=0.01),
            "xoma_agnosto": True,
        },
        "όροφοι": {"opseis": 0, "m2": 0, "anamenontai": 0, "anamenontai_m2": 0, "xoma_agnosto": False},
    }
    assert {e["moires"]: (e["anamenetai"] or {}).get("ekdosi") for e in gy["opseis"]} == {90: "επόμενη", 180: None}
    assert {k: x["kommatia"] for k, x in gy["ektos"].items()} == {
        "άλλο": 0,
        "δεν βλέπει έξω": 2,
        "μένει εμφανής": 4,
        "μέτωπο εξώστη": 4,
    }
    # τα λάθη και το αν περνά δεν αλλάζουν
    assert _asynexeies(r) == _asynexeies(xoris) and r.perna == xoris.perna
    assert r.dedomena["synexeia_opsis"]["ektos"] == xoris.dedomena["synexeia_opsis"]["ektos"]
    grapse_pyli(r, tmp_path / "g")
    md = (tmp_path / "g" / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")
    assert "ισόγειο 4 (4.8 m², αναμένονται 2.4, χώμα απέξω: άγνωστο) · όροφοι 0" in md
    assert "αναμένεται, επόμενη έκδοση: D-1 βόρεια (x)" in md and "### ισόγειο: τα πρώτα 4 από 4" in md


TOIXOI: dict[str, Any] = {
    "poia": {"klasi": "IfcWall", "onoma": "^TOYVLO"},
    "thermainomenoi": {"onoma": "^(SPITI|DOMATIO)"},
    "mi_thermainomenoi": [{"poia": {"makry_onoma": "^Αποθήκη"}, "logos": "αποθήκη", "pigi": "φανταστική απόφαση"}],
    "pigi": "φανταστικός κανόνας",
}


def _me_toyvla(p: Path) -> Path:
    """Έξι τοίχοι 2 × 3 μ. πάχους 20 εκ. στη σειρά, με άλλο χώρο πίσω από τον καθένα. Έξω είναι το −y."""
    toixoi: list[tuple[str, str, Kouti]] = [
        ("IfcWall", f"TOYVLO_{n}", (x, 0, 0, x + 2, 0.2, 3)) for n, x in enumerate((10, 20, 30, 40, 50, 60), 1)
    ]
    ifc = _montelo(p, [*toixoi, ("IfcCovering", "MONOSI_6", (60, -0.1, 0, 62, 0, 3))])
    # το διαμέρισμα περιέχει τον τοίχο, το δωμάτιο και η αποθήκη είναι μέσα του
    _xoros(ifc, "SPITI", "INTERNAL", (10, 0, 0, 22, 4, 3))
    _xoros(ifc, "DOMATIO", "INTERNAL", (10, 0.2, 0, 12, 4, 3))
    _xoros(ifc, "K-1", "INTERNAL", (20, 0.23, 0, 22, 4, 3))
    _xoros(ifc, "ALLO", "INTERNAL", (30, 0.2, 0, 32, 4, 3))
    _xoros(ifc, "EKSOSTIS", "EXTERNAL", (50, 0.2, 0, 52, 2, 3))
    _xoros(ifc, "SPITI_2", "INTERNAL", (60, 0, 0, 62, 4, 3))
    f = ifcopenshell.open(str(ifc))
    next(e for e in f.by_type("IfcSpace") if e.Name == "K-1").LongName = "Αποθήκη 1"
    f.write(str(ifc))
    return ifc


def test_toixoi_plirosis_kata_ton_xoro_piso(tmp_path: Path) -> None:
    ifc = _me_toyvla(tmp_path / "a.ifc")
    xoris, r = _trexe(tmp_path, ifc, gymnes={}), _trexe(tmp_path, ifc, gymnes={"toixoi": TOIXOI})
    t = r.dedomena["synexeia_opsis"]["gymnes"]["toixoi"]

    def mprosta(k: str) -> list[tuple[str, float]]:
        return [(e["stoixeio"]["onoma"], e["m2"]) for e in t["piso"][k]["opseis"] if e["moires"] == 270]

    m2 = pytest.approx(6, rel=0.01)
    assert mprosta("θερμαινόμενος") == [("TOYVLO_1", m2)]
    assert mprosta("αποθήκη") == [("TOYVLO_2", m2)]
    assert sorted(mprosta("άγνωστο")) == [("TOYVLO_3", m2), ("TOYVLO_4", m2)]
    assert mprosta("έξω και από τις δύο πλευρές") == [("TOYVLO_5", m2)]
    assert (t["stoixeia"], t["xoroi_xoris_apantisi"]) == (6, ["ALLO"])
    # ο φέρων, τα λάθη και το αν περνά δεν αλλάζουν
    a, b = (dict(x.dedomena["synexeia_opsis"]["gymnes"]) for x in (xoris, r))
    assert a.pop("toixoi") is None and b.pop("toixoi") and a == b
    assert _asynexeies(r) == _asynexeies(xoris) and r.perna == xoris.perna
    grapse_pyli(xoris, tmp_path / "x")
    assert "λείπει το `synexeia_opsis.gymnes.toixoi`" in (tmp_path / "x" / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")
    grapse_pyli(r, tmp_path / "g")
    md = (tmp_path / "g" / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")
    assert "### πίσω: αποθήκη: τα πρώτα" in md and "δεν λέει αν θερμαίνονται: ALLO." in md


APAITISI: dict[str, Any] = {"paxos_opsis_m": 0.1, "pigi": "φανταστικός κανόνας"}


def _zitoun(r: Any, moires: int | None = None) -> dict[Any, tuple[str, float]]:
    """(στοιχείο, όψη) → (είδος λάθους, το πάχος που ζητά ο κανόνας)."""
    return {
        (e["a"]["onoma"], e["opsi_moires"]): (e["eidos"], e["kommatia"][0]["elaxisto_paxos_m"])
        for e in r.dedomena["evrimata"]
        if e["kathestos"] == "lathos" and e["eidos"] in ("gymni_opsi", "gymni_agnosti", "lepti_monosi")
        if moires in (None, e["opsi_moires"])
    }


def test_apaitisi_gymni_opsi_einai_lathos(tmp_path: Path) -> None:
    ifc = _me_toyvla(tmp_path / "a.ifc")
    g: dict[str, Any] = {"toixoi": TOIXOI, "apaitisi": APAITISI, "zones": {"ισόγειο": ["01"]}}
    r = _trexe(tmp_path, ifc, gymnes=g)
    # αποθήκη (2) και τοίχος με έξω και από τις δύο πλευρές (5) δεν θέλουν, το 6 έχει 10 εκ.
    assert _zitoun(r, 270) == {
        ("TOYVLO_1", 270): ("gymni_opsi", 0.1),
        ("TOYVLO_3", 270): ("gymni_agnosti", 0.1),
        ("TOYVLO_4", 270): ("gymni_agnosti", 0.1),
    }
    assert not r.perna
    grapse_pyli(r, tmp_path / "g")
    assert "**δεν ελέγχθηκαν " in (tmp_path / "g" / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")
    # χωρίς πάχος στο αρχείο του έργου ισχύει η προεπιλογή, 10 εκ.· 8 επιτρέπονται
    xoris = {k: v for k, v in APAITISI.items() if k != "paxos_opsis_m"}
    assert _zitoun(_trexe(tmp_path, ifc, gymnes=g | {"apaitisi": xoris})) == _zitoun(r)
    okto = _zitoun(_trexe(tmp_path, ifc, gymnes=g | {"apaitisi": xoris | {"paxos_opsis_m": 0.08}}), 270)
    assert okto["TOYVLO_1", 270] == ("gymni_opsi", 0.08)
    # λεπτότερη από όσο θέλει η όψη
    paxos = {"apaitisi": APAITISI | {"paxos_opsis_m": 0.12}}
    assert _zitoun(_trexe(tmp_path, ifc, gymnes=g | paxos), 270)["TOYVLO_6", 270] == ("lepti_monosi", 0.12)
    # ζώνη με δικό της κανόνα
    assert not _zitoun(_trexe(tmp_path, ifc, gymnes=g | {"apaitisi": APAITISI | {"zones_ektos": ["ισόγειο"]}}))
    # εξαίρεση του έργου, ως τα m² που γράφει
    k = {
        "kodikos": "G",
        "a": {"onoma": "TOYVLO_1"},
        "eidos": "gymni_opsi",
        "megisto_m2": 6.1,
        "logos": "x",
        "pigi": "y",
    }
    assert ("TOYVLO_1", 270) not in _zitoun(_trexe(tmp_path, ifc, gymnes=g, eksaireseis=[k]))


def test_apaitisi_monosi_mono_apo_pano(tmp_path: Path) -> None:
    # η κάτω κολόνα έχει μόνωση μόνο από πάνω της: η συνέχεια δεν τη ζητά, ο θερμαινόμενος χώρος τη ζητά
    en = [("IfcCovering", "MONOSI_2", (0.0, -0.1, 3.0, 0.4, 0.0, 6.0))]
    ifc = _montelo(tmp_path / "a.ifc", en, xoris="MONOSI_1")
    g = {"toixoi": TOIXOI, "apaitisi": APAITISI}
    assert ("KOLONA_1", 270) not in _zitoun(_trexe(tmp_path, ifc, gymnes={"toixoi": TOIXOI}))
    _xoros(ifc, "SPITI", "INTERNAL", (-2, 0.4, 0, 2, 4, 6))
    assert _zitoun(_trexe(tmp_path, ifc, gymnes=g), 270) == {("KOLONA_1", 270): ("gymni_opsi", 0.1)}


def test_apaitisi_dokari_pano_apo_ton_xoro(tmp_path: Path) -> None:
    """Δοκός και πλάκα πιο ψηλά από την οροφή του χώρου: μετρά ο χώρος που είναι από κάτω ή από πάνω τους."""
    en = [("IfcSlab", "DOKARI", (50, 0, 2.5, 54, 0.25, 2.85)), ("IfcSlab", "PLAKA", (60, 0, 2.85, 64, 4, 3))]
    ifc = _montelo(tmp_path / "a.ifc", en)
    g = {"toixoi": TOIXOI, "apaitisi": APAITISI}
    v = _zitoun(_trexe(tmp_path, ifc, gymnes=g), 270)
    assert (v["DOKARI", 270][0], v["PLAKA", 270][0]) == ("gymni_agnosti", "gymni_agnosti")
    _xoros(ifc, "SPITI", "INTERNAL", (50, 0.25, 0, 54, 4, 2.45))
    _xoros(ifc, "SPITI_2", "INTERNAL", (60, 0.25, 3, 64, 4, 6))
    v = _zitoun(_trexe(tmp_path, ifc, gymnes=g), 270)
    assert (v["DOKARI", 270][0], v["PLAKA", 270][0]) == ("gymni_opsi", "gymni_opsi")


def test_apaitisi_freatio_den_einai_sigoura_ekso(tmp_path: Path) -> None:
    """Τοίχος που βλέπει άλλον τοίχο στα 3 μ. χωρίς χώρο ανάμεσα: ίσως φρεάτιο. Με δηλωμένο χώρο απαντιέται."""
    en = [("IfcWall", "TOYVLO_1", (10, 0, 0, 12, 0.2, 3)), ("IfcWall", "TOYVLO_2", (10, -3.2, 0, 12, -3, 3))]
    ifc = _xoros(_montelo(tmp_path / "a.ifc", en), "SPITI", "INTERNAL", (10, 0.2, 0, 12, 4, 3))
    g = {"toixoi": TOIXOI, "apaitisi": APAITISI}
    r = _trexe(tmp_path, ifc, gymnes=g)
    assert _zitoun(r)["TOYVLO_1", 270][0] == "gymni_agnosti"
    assert any("έξω ή φρεάτιο" in e["logos"] for e in r.dedomena["evrimata"])
    _xoros(ifc, "AITHRIO", "EXTERNAL", (10, -3, 0, 12, 0, 3))
    assert _zitoun(_trexe(tmp_path, ifc, gymnes=g))["TOYVLO_1", 270][0] == "gymni_opsi"


def _imiypaithrios(p: Path, epipleon: list[tuple[str, str, Kouti]] | None = None, **paxi: float) -> Path:
    """Ημιυπαίθριος 3 × 2 μ. ανοιχτός προς −y, με δωμάτια αριστερά, δεξιά και πίσω, και δύο κολόνες στο άνοιγμα.

    `paxi`: πάχος μόνωσης, `parei` στην κολόνα προς το άνοιγμα, `piso` στην κολόνα προς τα μέσα, `plaino` στον τοίχο."""
    x = {"parei": 0.03, "piso": 0.1, "plaino": 0.1} | paxi
    s = 100.0
    lista: list[tuple[str, str, Kouti]] = [
        ("IfcColumn", "KOL_A", (s - 0.2, 0, 0, s + 0.3, 0.3, 3)),
        ("IfcColumn", "KOL_D", (s + 2.7, 0, 0, s + 3.2, 0.3, 3)),
        ("IfcWall", "TOYVLO_A", (s - 0.2, 0.3, 0, s, 2, 3)),
        ("IfcWall", "TOYVLO_D", (s + 3, 0.3, 0, s + 3.2, 2, 3)),
        ("IfcWall", "TOYVLO_PISO", (s - 0.2, 2, 0, s + 3.2, 2.2, 3)),
        ("IfcWall", "TOYVLO_OPSI_A", (s - 3, 0, 0, s - 0.2, 0.2, 3)),
        ("IfcWall", "TOYVLO_OPSI_D", (s + 3.2, 0, 0, s + 6, 0.2, 3)),
        ("IfcCovering", "MONOSI_OPSI_A", (s - 3, -0.1, 0, s + 0.3, 0, 3)),
        ("IfcCovering", "MONOSI_OPSI_D", (s + 2.7, -0.1, 0, s + 6, 0, 3)),
        ("IfcCovering", "MONOSI_PISO", (s + 0.1, 1.9, 0, s + 2.9, 2, 3)),
        ("IfcCovering", "MONOSI_D1", (s + 2.7, 0.3, 0, s + 3, 0.4, 3)),
        ("IfcCovering", "MONOSI_D2", (s + 2.9, 0.4, 0, s + 3, 1.9, 3)),
        ("IfcCovering", "MONOSI_D3", (s + 2.67, 0, 0, s + 2.7, 0.3, 3)),
    ]
    if x["parei"]:
        lista.append(("IfcCovering", "MONOSI_A3", (s + 0.3, 0, 0, s + 0.3 + x["parei"], 0.3, 3)))
    lista.append(("IfcCovering", "MONOSI_A1", (s, 0.3, 0, s + 0.3, 0.3 + x["piso"], 3)))
    lista.append(("IfcCovering", "MONOSI_A2", (s, 0.3 + x["piso"], 0, s + x["plaino"], 2, 3)))
    ifc = _montelo(p, lista + (epipleon or []))
    _xoros(ifc, "IMI", "EXTERNAL", (s, 0, 0, s + 3, 2, 3))
    _xoros(ifc, "DOMATIO_A", "INTERNAL", (s - 3, 0.2, 0, s - 0.2, 4, 3))
    _xoros(ifc, "DOMATIO_D", "INTERNAL", (s + 3.2, 0.2, 0, s + 6, 4, 3))
    return _xoros(ifc, "DOMATIO_P", "INTERNAL", (s - 0.2, 2.2, 0, s + 3.2, 4, 3))


@pytest.mark.parametrize(
    ("paxi", "lathos"),
    [
        ({}, {}),
        ({"parei": 0.0}, {("KOL_A", 0): ("gymni_opsi", 0.03)}),
        ({"parei": 0.02}, {("KOL_A", 0): ("lepti_monosi", 0.03)}),
        # οι άλλες όψεις μέσα στον ημιυπαίθριο θέλουν το πάχος της όψης
        ({"plaino": 0.03}, {("TOYVLO_A", 0): ("lepti_monosi", 0.1)}),
        ({"piso": 0.03}, {("KOL_A", 90): ("lepti_monosi", 0.1)}),
    ],
)
def test_apaitisi_mesa_se_imiypaithrio(tmp_path: Path, paxi: dict[str, float], lathos: dict[Any, Any]) -> None:
    ifc = _imiypaithrios(tmp_path / "a.ifc", **paxi)
    v = _zitoun(_trexe(tmp_path, ifc, gymnes={"toixoi": TOIXOI, "apaitisi": APAITISI}))
    esoterikes = {("KOL_A", 0), ("KOL_A", 90), ("TOYVLO_A", 0), ("KOL_A", 270), ("KOL_D", 180), ("KOL_D", 90)}
    esoterikes |= {("TOYVLO_D", 180), ("TOYVLO_PISO", 270), ("TOYVLO_OPSI_A", 270)}
    assert {k: x for k, x in v.items() if k in esoterikes} == lathos


def test_gymnes_mono_stin_episimi(tmp_path: Path) -> None:
    ifc = _montelo(tmp_path / "a.ifc")
    r = pyli(ifc, "procheiri", kanones=_kan(tmp_path / "k.json", gymnes={}), vasi=ifc, nimata=1)
    assert r.dedomena["synexeia_opsis"]["gymnes"] is None
    grapse_pyli(r, tmp_path / "g")
    assert "**δεν ελέγχθηκαν**, βγαίνουν μόνο" in (tmp_path / "g" / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")


def test_kanonas_os_ta_tetragonika(tmp_path: Path) -> None:
    ifc = _montelo(tmp_path / "a.ifc")
    k = {"kodikos": "S", "a": {"onoma": "KOLONA_2"}, "eidos": "asynexeia", "megisto_m2": 1.3, "logos": "x", "pigi": "y"}
    assert _trexe(tmp_path, ifc, eksaireseis=[k]).perna
    assert not _trexe(tmp_path, ifc, eksaireseis=[k | {"megisto_m2": 1.0}]).perna


def test_antifatikoi_xoroi_grafontai(tmp_path: Path) -> None:
    """Αποθήκη πάνω στον ημιυπαίθριο: μετρά ως έξω αλλά γράφεται. Διαμέρισμα που τον περιέχει: κανονικό."""
    for onoma, k, antifasi in (("APOTHIKI", (-2, -3, 3, 2, -0.02, 6), True), ("DIAM", (-5, -5, 0, 5, 5, 6), False)):
        ifc = _xoros(_montelo(tmp_path / f"{onoma}.ifc"), "IMIYPAITHRIOS", "EXTERNAL", (-3, -3, 3, 2, -0.02, 6))
        r = _trexe(tmp_path, _xoros(ifc, onoma, "INTERNAL", k))
        assert [x[0] for x in _asynexeies(r)] == ["KOLONA_2"]
        xoroi = r.dedomena["evrimata"][0]["kommatia"][0]["antifatikoi_xoroi"]
        assert xoroi == ([onoma, "IMIYPAITHRIOS"] if antifasi else [])
        grapse_pyli(r, tmp_path / onoma)
        md = (tmp_path / onoma / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")
        assert ("Αντιφατικοί χώροι σε 1 κομμάτια" in md) is antifasi


def test_opsi_mesa_se_allon_feronta(tmp_path: Path) -> None:
    """Η όψη που χώνεται μέσα σε πλάκα δεν φαίνεται πουθενά. Αν χώνεται μόνο το ένα τρίτο, μένει λάθος."""
    for onoma, psila, mesa in (("oli", 6.1, True), ("trito", 4.0, False)):
        r = _trexe(tmp_path, _montelo(tmp_path / f"{onoma}.ifc", [("IfcSlab", "PLAKA", (-1, -1, 3, 2, 0.2, psila))]))
        assert (_ektos(r).get("KOLONA_2") == "μέσα σε άλλον φέροντα") is mesa
        assert any(e[0] == "KOLONA_2" and e[1] == 270 for e in _asynexeies(r)) is not mesa


def test_logos_monosis(tmp_path: Path) -> None:
    synexeia = [("IfcCovering", "MONOSI_2", (0.0, -0.1, 3.0, 0.4, 0.0, 6.0))]
    for logos, perna in (("συνέχεια όψης", True), ("θερμική", True), ("άλλο", False), (None, False)):
        r = _trexe(tmp_path, _montelo(tmp_path / f"{logos}.ifc", synexeia, logos=logos), idiotita_logou="Monosi.Logos")
        assert r.perna is perna
        assert {e["eidos"] for e in r.dedomena["evrimata"]} == (set() if perna else {"xoris_logo"})


def test_procheiri_mono_nea(tmp_path: Path) -> None:
    k = _kan(tmp_path / "k.json")
    palio, idio = (
        _montelo(tmp_path / "v.ifc"),
        _montelo(tmp_path / "i.ifc", [("IfcWall", "ALLO", (9, 9, 0, 10, 10, 1))]),
    )
    r = pyli(idio, "procheiri", vasi=palio, kanones=k, nimata=1)
    assert (r.perna, len(_asynexeies(r))) == (True, 1)
    psilo = _montelo(tmp_path / "p.ifc", psila=7.0)
    r = pyli(psilo, "procheiri", vasi=palio, kanones=k, nimata=1)
    assert [e["neo"] for e in r.dedomena["evrimata"]] == ["μεγάλωσε"]
    # έφυγε η μόνωση που υπήρχε: το λάθος είναι στον φέροντα που δεν άλλαξε
    plires = _montelo(tmp_path / "f.ifc", [("IfcCovering", "MONOSI_2", (0, -0.1, 3, 0.4, 0, 6))])
    r = pyli(palio, "procheiri", vasi=plires, kanones=k, nimata=1)
    assert [e["neo"] for e in r.dedomena["evrimata"]] == ["νέο"]


def test_rythmisi_den_xanetai_siopila(tmp_path: Path) -> None:
    ifc = _montelo(tmp_path / "a.ifc", [("IfcCovering", "MONOSI_2", (0, -0.1, 3, 0.4, 0, 6))])
    me, xoris = _kan(tmp_path / "me.json"), tmp_path / "xoris.json"
    xoris.write_text("{}", encoding="utf-8")
    r = pyli(ifc, "episimi", kanones=xoris, kanones_prin=me, nimata=1)
    assert (r.perna, r.dedomena["nees_eksaireseis"]) == (False, ["synexeia_opsis"])
    grapse_pyli(r, tmp_path / "ex")
    assert "δεν ελέγχθηκε" in (tmp_path / "ex" / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")
    # επιλογή που δεν πιάνει τίποτα είναι σφάλμα, όχι «όλα καλά»
    with pytest.raises(ValueError, match="monosi"):
        _trexe(tmp_path, ifc, monosi={"onoma": "LATHOS"})


@pytest.mark.parametrize(
    "alla",
    [
        {"pigi": " "},
        {"feron": "ola"},
        {"agnosto": 1},
        {"oria": {"kalypsi": 0}},
        {"armoi": [{"onoma": "a", "kouti": [0, 0, 0, 1, 1, 1], "pigi": ""}]},
        {"armoi": [{"onoma": "a", "kouti": [0, 0, 0, 0, 1, 1], "pigi": "x"}]},
        {"idiotita_logou": "Logos"},
        {"logoi": []},
        {"idiotita_logou": "A.B", "logos_synexeias": "άλλος"},
        {"gymnes": {"agnosto": 1}},
        {"gymnes": {"ypogeies": ["Α"]}},
        {"gymnes": {"toixoi": {"poia": {"onoma": "X"}, "pigi": "x"}}},
        {"gymnes": {"toixoi": TOIXOI | {"pigi": " "}}},
        {"gymnes": {"apaitisi": APAITISI}},
        {"gymnes": {"toixoi": TOIXOI, "apaitisi": {"paxos_opsis_m": 0.1}}},
        {"gymnes": {"toixoi": TOIXOI, "apaitisi": APAITISI | {"pigi": " "}}},
        {"gymnes": {"toixoi": TOIXOI, "apaitisi": APAITISI | {"paxos_opsis_m": 0.02}}},
        {"gymnes": {"toixoi": TOIXOI, "apaitisi": APAITISI | {"zones_ektos": ["Α"]}}},
        {"gymnes": {"toixoi": TOIXOI, "apaitisi": APAITISI | {"agnosto": 1}}},
        {"gymnes": {"toixoi": TOIXOI | {"thermainomenoi": "ola"}}},
        {"gymnes": {"toixoi": TOIXOI | {"mi_thermainomenoi": [{"poia": {"onoma": "X"}, "logos": "x"}]}}},
        {
            "gymnes": {
                "toixoi": TOIXOI | {"mi_thermainomenoi": [{"poia": {"onoma": "X"}, "logos": "άγνωστο", "pigi": "x"}]}
            }
        },
        {"gymnes": {"anamenontai": [{"onoma": "a"}]}},
        {
            "gymnes": {
                "anamenontai": [
                    {"onoma": "a", "kouti": [0, 0, 0, 1, 1, 0], "moires": 0, "ekdosi": "x", "pigi": "y"},
                ]
            }
        },
        {"feron": {"idiotites": {"XorisPset": "x"}}},
        {"gymnes": {"zones": {"Α": ["1"], "Β": ["1"]}}},
        {"gymnes": {"zones": {"όροφοι": ["1"]}}},
        {"gymnes": {"ektos": [{"poia": {"onoma": "X"}, "logos": "x", "pigi": " "}]}},
        {"gymnes": {"ektos": [{"poia": "ola", "logos": "x", "pigi": "y"}]}},
    ],
)
def test_lathos_rythmisi(tmp_path: Path, alla: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="synexeia_opsis"):
        diavase_kanones(_kan(tmp_path / "k.json", **alla))


def test_vlepei_mesa_idio_me_apli_sarosi() -> None:
    """Ο πίνακας των κουτιών διαλέγει γρήγορα τους γείτονες: ίδια m² με το να κοιτάζονται όλα τα σώματα ένα ένα."""
    zari = np.random.default_rng(3)

    def kouti(apo: Any, diastasi: Any, ekso: bool = False) -> Xoros:
        v, t = _plegma([(*apo.tolist(), *(apo + diastasi).tolist())])
        return Xoros(ekso, np.asarray(v, dtype=np.float64), np.asarray(t, dtype=np.int64))

    class Ola(Somata):
        def konta(self, q: Any) -> list[Xoros]:
            return list(self.x)

    somata = [kouti(zari.uniform(0, 4, 3), zari.uniform(0.1, 0.8, 3)) for _ in range(80)]
    xoroi = [kouti(zari.uniform(0, 3, 3), zari.uniform(1, 2, 3), ekso=bool(i % 2)) for i in range(8)]
    r = [vlepei_mesa(s, Somata(somata), Somata(xoroi)) for s in somata[:30]]
    assert r == [vlepei_mesa(s, Ola(somata), Ola(xoroi)) for s in somata[:30]]
    assert any(m for m, _ in r) and any(e for _, e in r)
