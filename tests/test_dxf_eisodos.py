"""ΡΟΗ-3D-03 `dxf-elegxos`: πληρότητα DXF πριν στηθεί το 3D (μόνο συνθετικά σχέδια, δύο διαφορετικά κτίρια)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.filemanagement import readfile

from pagonis_bim.cli import main
from pagonis_bim.dxf3d import exagage, stoixeia
from pagonis_bim.dxf3d.eisodos import elegxe, keimeno
from pagonis_bim.dxf3d.taftotita import taftotites
from test_dxf3d import _ktirio_a

KATO = [(0, 0), (8, 0), (8, 0.25), (0, 0.25)]


@pytest.fixture
def ifc(tmp_path: Path) -> Path:
    return _ktirio_a(tmp_path / "a.ifc")


@pytest.fixture
def dxf(ifc: Path, tmp_path: Path) -> Path:
    exagage(ifc, tmp_path, nimata=1)
    return tmp_path / "a_3D.dxf"


def _allaxe(p: Path, f: Callable[[Any], None]) -> Path:
    d = readfile(p)
    f(d)
    q = p.with_name("allo.dxf")
    d.saveas(q)
    return q


def _me(d: Any, onoma: str) -> Any:
    return next(e for e in d.modelspace() if stoixeia(e).get("Name") == onoma)


def _ev(r: dict[str, Any], kodikos: str) -> dict[str | None, list[str]]:
    return {e["orofos"]: e["stoixeia"] for e in r["evrimata"] if e["kodikos"] == kodikos}


def _katastaseis(d: Any, onoma: str) -> list[str]:
    return sorted(a.katastasi for a in taftotites(d.modelspace()).ola if a.idio.get("Name") == onoma)


def test_diko_mas_dxf_xoris_elleipseis(dxf: Path, ifc: Path) -> None:
    r = elegxe([dxf], ifc=ifc)
    kodikoi = {e["kodikos"] for e in r["evrimata"]}
    assert kodikoi <= {"monades", "rolos", "xoris_timi"}
    assert [o["onoma"] for o in r["arxeia"][0]["orofoi"]] == ["01", "RF"]
    a = r["arxeia"][0]
    assert a["antikeimena"] == a["me_kodiko"] > 0
    assert [e["keimeno"] for e in r["evrimata"] if e["kodikos"] == "xoris_timi" and "υλικό" in e["keimeno"]]


def test_antigrafo_metakinisi_kai_neo(dxf: Path) -> None:
    def f(d: Any) -> None:
        m = d.modelspace()
        t = _me(d, "Π-01")
        c = t.copy()
        m.add_entity(c)
        c.translate(4, 0, 0)
        _me(d, "ΠΛ-01").translate(0, 0.3, 0)
        m.add_lwpolyline(KATO, close=True, dxfattribs={"layer": "A-WALL", "elevation": 3})
        m.add_lwpolyline(KATO, close=False, dxfattribs={"layer": "A-WALL", "elevation": 6.1})
        m.add_line((0, 0, 3), (1, 1, 3), dxfattribs={"layer": "ΠΡΟΧΕΙΡΟ"})
        assert _katastaseis(d, "Π-01") == ["antigrafo", "arxiko"]

    r = elegxe([_allaxe(dxf, f)])
    assert _ev(r, "diplos_kodikos") == {"01": ["«Π-01»"]}
    assert _ev(r, "metakinimeno") == {"01": ["«ΠΛ-01»"]}
    assert set(_ev(r, "neo")) == {"01", "RF"} and set(_ev(r, "anoixto")) == {"RF"}
    assert set(_ev(r, "agnosto_layer")) == {"01"} and "«ΠΡΟΧΕΙΡΟ»: 1" in keimeno(r)


def test_arxiko_xoris_to_handle_tou(dxf: Path) -> None:
    """Αν το πρόγραμμα άλλαξε τα handles, αρχικό είναι όποιο έμεινε στη θέση του."""

    def f(d: Any) -> None:
        m, t = d.modelspace(), _me(d, "Π-01")
        makria, idio = t.copy(), t.copy()
        for c in (makria, idio):
            m.add_entity(c)
        makria.translate(4, 0, 0)
        m.delete_entity(t)
        q = taftotites(m).diploi[str(stoixeia(idio)["GlobalId"])]
        assert [a.ontotita for a in q] == [idio, makria]
        assert [a.katastasi for a in q] == ["arxiko", "antigrafo"]

    _allaxe(dxf, f)


def test_spasmeno_block_layer_ypsos_foreas(dxf: Path) -> None:
    def f(d: Any) -> None:
        _me(d, "ΠΛ-01").explode()
        p = _me(d, "Π-01")
        p.dxf.layer = "0"
        p.dxf.thickness = 0.5
        d.modelspace().delete_entity(_me(d, "ΑΝ-01"))

    r = elegxe([_allaxe(dxf, f)])
    assert len(_ev(r, "spasmeno")["01"]) == 1
    assert _ev(r, "allo_layer") == _ev(r, "allo_ypsos") == {"01": ["«Π-01»"]}
    assert "xoris_forea" in {e["kodikos"] for e in r["evrimata"]}


@pytest.mark.parametrize("menei_to_arxiko", [True, False])
@pytest.mark.parametrize("onoma", ["ΑΝ-01", "ΣΤ-01"])  # περίγραμμα → γραμμές, πλέγμα → όψεις
def test_spasmeno_perigramma_i_plegma(dxf: Path, onoma: str, menei_to_arxiko: bool) -> None:
    """Όπως το AutoCAD 2021: κάθε κομμάτι κρατά όλα τα στοιχεία. Αν έσπασε το ίδιο το αρχικό, αρχικό δεν υπάρχει."""

    def f(d: Any) -> None:
        m, e = d.modelspace(), _me(d, onoma)
        if e.dxftype() == "MESH":
            v = [tuple(x) for x in e.vertices]
            nea = [m.add_3dface([v[i] for i in q]) for q in e.faces]
        else:
            s = [(x, y, e.dxf.elevation) for x, y in e.get_points("xy")]
            nea = [m.add_line(p, q) for p, q in zip(s, [*s[1:], s[0]], strict=True)]
        for x in nea:
            x.dxf.layer = e.dxf.layer
            for app in e.xdata.data:
                x.set_xdata(app, [t for t in e.get_xdata(app) if t.code != 1001])
        if not menei_to_arxiko:
            m.delete_entity(e)
        assert _katastaseis(d, onoma) == ["arxiko"] * menei_to_arxiko + ["kommati"] * len(nea)

    r = elegxe([_allaxe(dxf, f)])
    assert [x for q in _ev(r, "spasmeno").values() for x in q] == [f"«{onoma}»"] and not _ev(r, "diplos_kodikos")
    t = keimeno(r)
    assert "στοιχεία που έσπασαν σε κομμάτια" in t and "αντίγραφα" not in t


@pytest.mark.parametrize("onoma", ["ΑΝ-01", "ΣΤ-01"])
def test_tentomeno_stoixeio(dxf: Path, onoma: str) -> None:
    """STRETCH στην άλλη άκρη: η πρώτη γωνία και τα κρυφά στοιχεία μένουν, το μέγεθος όχι."""

    def tentose(d: Any) -> None:
        e = _me(d, onoma)
        if e.dxftype() == "MESH":
            xm = max(v[0] for v in e.vertices)
            with e.edit_data() as q:
                q.vertices = [(x + (x == xm), y, z) for x, y, z in e.vertices]
        else:
            p = list(e.get_points("xy"))
            x0 = p[0][0]
            s = 1 if max(x for x, _ in p) > x0 else -1
            e.set_points([(x + s * (abs(x - x0) > 1e-6), y) for x, y in p], format="xy")
        assert _katastaseis(d, onoma) == ["arxiko"]

    r = elegxe([_allaxe(dxf, tentose)])
    assert [x for q in _ev(r, "allo_megethos").values() for x in q] == [f"«{onoma}»"]

    def gyrise(d: Any) -> None:
        for e in d.modelspace():
            e.rotate_z(0.4)
            e.translate(3, 1, 0)

    assert not _ev(elegxe([_allaxe(dxf, gyrise)]), "allo_megethos")  # στροφή και μετακίνηση δεν αλλάζουν μέγεθος


def test_orofos_apo_ti_nea_thesi(dxf: Path) -> None:
    """Στοιχείο που ανέβηκε όροφο: μετρά εκεί που βρίσκεται, όχι όπου γράφουν τα κρυφά στοιχεία."""

    def f(d: Any) -> None:
        e = _me(d, "ΑΝ-01")
        rf = min(a.thesi[2] for a in taftotites(d.modelspace()).ola if a.thesi and a.idio.get("Storey") == "RF")
        assert stoixeia(e)["Storey"] == "01"
        e.dxf.elevation = rf + 1

    assert _ev(elegxe([_allaxe(dxf, f)]), "metakinimeno") == {"RF": ["«ΑΝ-01»"]}


def test_alli_ekdosi_kai_koinos_kodikos_se_dyo_arxeia(dxf: Path, tmp_path: Path) -> None:
    allo = tmp_path / "x.ifc"
    allo.write_text("άλλο", encoding="utf-8")
    r = elegxe([dxf, _allaxe(dxf, lambda d: None)], ifc=allo)
    assert sum(e["kodikos"] == "pigi" for e in r["evrimata"]) == 2
    assert [e["arxeio"] for e in r["evrimata"] if e["kodikos"] == "diplos_kodikos"] == ["a_3D.dxf", "allo.dxf"]


def _sxedio_b(p: Path, monada: int, klimaka: float) -> Path:
    """Κάτοψη άλλου προγράμματος: χωρίς κρυφά στοιχεία, όροφο και ύψη."""
    d = neo_dxf("R2018")
    d.header["$INSUNITS"] = monada
    m = d.modelspace()
    m.add_lwpolyline([(x * klimaka, y * klimaka) for x, y in KATO], close=True, dxfattribs={"layer": "WALLS"})
    m.add_text("ΚΑΤΟΨΗ", dxfattribs={"layer": "ΚΕΙΜΕΝΑ"})
    d.saveas(p)
    return p


@pytest.mark.parametrize(
    ("monada", "klimaka", "keim"),
    [
        (5, 100, "μονάδα σχεδίου cm, άρα όλο το σχέδιο είναι 8,00 × 0,25 m"),
        (4, 1, "Το μέγεθος δεν μοιάζει με κτίριο"),
        (0, 1000, "8000,00 × 250,00, που ταιριάζει σε cm ή mm"),
    ],
)
def test_sxedio_allou_programmatos(tmp_path: Path, monada: int, klimaka: float, keim: str) -> None:
    t = keimeno(elegxe([_sxedio_b(tmp_path / "b.dxf", monada, klimaka)]))
    assert keim in t and "b.dxf: 1 αντικείμενο, 0 με κωδικό IFC" in t
    assert "δεν γράφει ποιος όροφος είναι" in t and "όλα θα πάρουν προεπιλογή" in t
    assert "δεν βρέθηκαν τοίχοι" in t and "άγνωστο τι είναι όσα έχει το layer «WALLS»: 1" in t
    assert "LWPOLYLINE" not in t  # τα ανώνυμα μόνο στο JSON


def test_entoli_roloi_kai_orofos(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    b, roloi = _sxedio_b(tmp_path / "b.dxf", 6, 1), tmp_path / "r.json"
    roloi.write_text(json.dumps({"τοίχοι": ["WALLS"]}), encoding="utf-8")
    vasi = ["dxf-elegxos", str(b), "--exodos", str(tmp_path / "x")]
    assert main([*vasi, "--roloi", str(roloi), "--orofos", "b.dxf=Α"]) == 1
    t = (tmp_path / "x" / "elegxos_eisodou.txt").read_text(encoding="utf-8")
    assert "Όροφος Α (1 αντικείμενο)" in t and "τοίχοι" not in t and "ποιος όροφος" not in t
    assert main([*vasi, "--orofos", "c.dxf=Α"]) == 2
    roloi.write_text('{"ταβάνια": ["X"]}', encoding="utf-8")
    assert main([*vasi, "--roloi", str(roloi)]) == 2
    assert "ταβάνια" in capsys.readouterr().err


def test_arxeio_pou_den_diavazetai(tmp_path: Path) -> None:
    (tmp_path / "a.dwg").write_bytes(b"AC1032")
    (tmp_path / "b.dxf").write_text("όχι dxf", encoding="utf-8")
    r = elegxe([tmp_path / "a.dwg", tmp_path / "b.dxf"])
    assert [e["kodikos"] for e in r["evrimata"]] == ["den_anoigei"] * 2 and "αποθήκευσέ το ως DXF" in keimeno(r)
