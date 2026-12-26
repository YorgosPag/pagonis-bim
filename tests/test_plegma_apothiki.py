"""ΚΑΤΟΨ-ΑΠΟΘ-01: η αποθήκη πλεγμάτων του `katopseis-dxf` αλλάζει μόνο τον χρόνο, ποτέ το σχέδιο (συνθετικά IFC)."""

from __future__ import annotations

import json
import random
import re
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import numpy as np
import pytest

from pagonis_bim import plegma
from pagonis_bim import plegma_apothiki as pa
from pagonis_bim.cli import main
from pagonis_bim.katopseis import ARXEIO_ANAFORAS, exagage
from pagonis_bim.katopseis.ifc import Montelo, Orofos, diavase
from test_symfiliosi import Mont

OROFOI = [("00", 0.0), ("01", 3.0)]


def _kouti(f: Any, k: tuple[float, float, float, float, float, float]) -> Any:
    """Κουτί ως `IfcExtrudedAreaSolid` (x0, y0, z0, dx, dy, dz)."""
    x, y, z, dx, dy, dz = k
    kentro = f.create_entity("IfcCartesianPoint", (x + dx / 2, y + dy / 2))
    profil = f.create_entity("IfcRectangleProfileDef", "AREA", None, f.create_entity("IfcAxis2Placement2D", kentro))
    profil.XDim, profil.YDim = dx, dy
    thesi = f.create_entity("IfcAxis2Placement3D", f.create_entity("IfcCartesianPoint", (0.0, 0.0, z)))
    return f.create_entity("IfcExtrudedAreaSolid", profil, thesi, f.create_entity("IfcDirection", (0.0, 0.0, 1.0)), dz)


def _soma(m: Mont, e: Any, items: list[Any], typos: str = "SweptSolid") -> Any:
    r = m.f.create_entity("IfcShapeRepresentation", m.soma, "Body", typos, items)
    ifcopenshell.api.geometry.assign_representation(m.f, product=e, representation=r)
    return r


def _stoixeio(m: Mont, klasi: str, onoma: str, orofos: str | None, xyz: tuple[float, float, float]) -> Any:
    e = ifcopenshell.api.root.create_entity(m.f, ifc_class=klasi, name=onoma)
    if orofos is not None:
        ifcopenshell.api.spatial.assign_container(m.f, products=[e], relating_structure=m.orofoi[orofos])
    p = np.eye(4)
    p[:3, 3] = xyz
    ifcopenshell.api.geometry.edit_object_placement(m.f, product=e, matrix=p, is_si=True)
    return e


def _senario(p: Path) -> Path:
    """Ανά όροφο: τοίχος με άνοιγμα, σύνολο με άνοιγμα στον γονέα και γεωμετρία μόνο στο μέρος, πλάκα με τρίγωνα,
    και δύο έπιπλα από την ίδια `IfcRepresentationMap`."""
    random.seed(7)
    m = Mont(OROFOI)
    f = m.f
    xartis = f.create_entity(
        "IfcRepresentationMap",
        f.create_entity("IfcAxis2Placement3D", f.create_entity("IfcCartesianPoint", (0.0, 0.0, 0.0))),
        f.create_entity("IfcShapeRepresentation", m.soma, "Body", "SweptSolid", [_kouti(f, (0, 0, 0, 0.6, 0.6, 0.8))]),
    )
    for o, z in OROFOI:
        w = _stoixeio(m, "IfcWall", f"W{o}", o, (0, 0, z))
        _soma(m, w, [_kouti(f, (0, 0, 0, 5, 0.2, 2.8))])
        a = _stoixeio(m, "IfcOpeningElement", f"OW{o}", None, (0, 0, z))
        _soma(m, a, [_kouti(f, (1, -0.5, 0.9, 1, 1, 1.3))])
        ifcopenshell.api.feature.add_feature(f, feature=a, element=w)

        g = _stoixeio(m, "IfcWall", f"G{o}", o, (0, 4, z))
        c = _stoixeio(m, "IfcBuildingElementPart", f"C{o}", None, (0, 4, z))
        _soma(m, c, [_kouti(f, (0, 0, 0, 5, 0.2, 2.8))])
        ifcopenshell.api.aggregate.assign_object(f, products=[c], relating_object=g)
        b = _stoixeio(m, "IfcOpeningElement", f"OG{o}", None, (0, 4, z))
        _soma(m, b, [_kouti(f, (2, -0.5, 0.9, 1, 1, 1.3))])
        ifcopenshell.api.feature.add_feature(f, feature=b, element=g)

        m.stoixeio("IfcSlab", f"S{o}", o, [(0, 0, z - 0.2, 5, 4.2, z)], predefined_type="FLOOR")
        for i in range(2):
            e = _stoixeio(m, "IfcFurniture", f"F{o}{i}", o, (1 + 2 * i, 2, z))
            arxi = f.create_entity("IfcCartesianPoint", (0.0, 0.0, 0.0))
            stoxos = f.create_entity("IfcCartesianTransformationOperator3D", None, None, arxi, 1.0, None)
            _soma(m, e, [f.create_entity("IfcMappedItem", xartis, stoxos)], "MappedRepresentation")
    return m.grapse(p)


SYNOLO = 14  # ανά όροφο: W, C, S, δύο F και τα δύο ανοίγματα (ο γονέας G δεν έχει δική του γεωμετρία)


@pytest.fixture(scope="module")
def vasi(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """Το IFC και μια αποθήκη που γέμισε από αυτό (αντιγράφεται, δεν αλλάζει)."""
    t = tmp_path_factory.mktemp("apoth")
    ifc = _senario(t / "m.ifc")
    m = diavase(ifc, nimata=1, apothiki=t / "a.sqlite").apothiki
    assert m == pa.Metrisi(nea=SYNOLO)
    return ifc, t / "a.sqlite"


@pytest.fixture()
def db(vasi: tuple[Path, Path], tmp_path: Path) -> Path:
    p = tmp_path / "db" / "a.sqlite"
    p.parent.mkdir()
    p.write_bytes(vasi[1].read_bytes())
    return p


def _idia(a: Montelo, b: Montelo) -> None:
    assert [s.gid for s in a.stoixeia] == [s.gid for s in b.stoixeia]
    for x, y in zip(a.stoixeia, b.stoixeia, strict=True):
        assert np.array_equal(x.thesi, y.thesi)
        # η σειρά των μερών έρχεται από set (`get_decomposition`): δεν είναι σταθερή, ούτε χωρίς αποθήκη
        mx, my = (sorted(s.plegmata, key=lambda p: (p[0], p[1][0].tolist())) for s in (x, y))
        for (kx, px), (ky, py) in zip(mx, my, strict=True):
            assert kx == ky and np.array_equal(px[0], py[0]) and np.array_equal(px[1], py[1])
            assert px[0].dtype == py[0].dtype and px[1].dtype == py[1].dtype


def _dxf(p: Path) -> str:
    """Το DXF χωρίς όσα γράφει το ezdxf διαφορετικά σε κάθε εκτέλεση (GUID, ώρες)."""
    s = p.read_text(encoding="utf-8")
    s = re.sub(r"\{[0-9A-F]{8}(-[0-9A-F]{4}){3}-[0-9A-F]{12}\}", "GUID", s)
    s = re.sub(r"(\$TD\w+\n\s*40\n).*", r"\1", s)
    return re.sub(r"( @ )\d{4}-\d\d-\d\dT\S+", r"\1", s)


def _anafora(p: Path) -> Any:
    an = json.loads((p / ARXEIO_ANAFORAS).read_text(encoding="utf-8"))
    for o in an["orofoi"]:
        o.pop("sha256")
    return an


def _onoma(f: Any, onoma: str) -> Any:
    return next(e for e in f.by_type("IfcObject") if e.Name == onoma)


def _meta(vasi: tuple[Path, Path], db: Path, tmp: Path, allagi: Callable[[Any], None]) -> pa.Metrisi:
    """Αλλάζει το IFC, το διαβάζει με τη γεμάτη αποθήκη και απαιτεί ό,τι βγαίνει χωρίς αποθήκη."""
    f = ifcopenshell.open(str(vasi[0]))
    allagi(f)
    neo = tmp / "neo.ifc"
    f.write(str(neo))
    me = diavase(neo, nimata=1, apothiki=db)
    _idia(me, diavase(neo, nimata=1))
    assert me.apothiki is not None and me.apothiki.sfalma is None
    return me.apothiki


def test_dxf_idia_me_kai_xoris(vasi: tuple[Path, Path], tmp_path: Path) -> None:
    ifc, neo = vasi[0], tmp_path / "db" / "n.sqlite"
    fak = [tmp_path / n for n in ("xoris", "proti", "deyteri")]
    ap = [exagage(ifc, d, nimata=1, png=True, apothiki=a) for d, a in zip(fak, (None, neo, neo), strict=True)]
    onomata = sorted(p.name for p in fak[0].iterdir())
    assert len(onomata) == 5
    for d in fak[1:]:
        assert sorted(p.name for p in d.iterdir()) == onomata
        for n in onomata:
            if n.endswith(".dxf"):
                assert _dxf(d / n) == _dxf(fak[0] / n)
            elif n.endswith(".png"):
                assert (d / n).read_bytes() == (fak[0] / n).read_bytes()
        assert _anafora(d) == _anafora(fak[0])
    assert ap[0].apothiki is None
    assert ap[1].apothiki == pa.Metrisi(nea=SYNOLO) and ap[2].apothiki == pa.Metrisi(etoima=SYNOLO)


def test_korifi_pou_allakse(vasi: tuple[Path, Path], db: Path, tmp_path: Path) -> None:
    def allagi(f: Any) -> None:
        s = _onoma(f, "S00").Representation.Representations[0].Items[0].Coordinates
        lista = [list(x) for x in s.CoordList]
        lista[0][0] -= 0.001
        s.CoordList = lista

    assert _meta(vasi, db, tmp_path, allagi).nea == 1


def test_stoixeio_pou_metakinithike(vasi: tuple[Path, Path], db: Path, tmp_path: Path) -> None:
    def allagi(f: Any) -> None:
        _onoma(f, "F001").ObjectPlacement.RelativePlacement.Location.Coordinates = (3.0, 2.5, 0.0)

    assert _meta(vasi, db, tmp_path, allagi).nea == 1


@pytest.mark.parametrize("anoigma", ["OW00", "OG00"])  # στο ίδιο το στοιχείο · στον γονέα του μέρους
@pytest.mark.parametrize("ti", ["sxima", "thesi", "diagrafi"])
def test_anoigma_pou_allakse(vasi: tuple[Path, Path], db: Path, tmp_path: Path, anoigma: str, ti: str) -> None:
    def allagi(f: Any) -> None:
        o = _onoma(f, anoigma)
        if ti == "sxima":
            o.Representation.Representations[0].Items[0].SweptArea.XDim = 1.4
        elif ti == "thesi":
            m = np.eye(4)
            m[:3, 3] = (0.3, 0.0 if anoigma == "OW00" else 4.0, 0.0)
            ifcopenshell.api.geometry.edit_object_placement(f, product=o, matrix=m, is_si=True)
        else:
            ifcopenshell.api.feature.remove_feature(f, feature=o)

    # το σώμα που κόβεται και, αν υπάρχει ακόμη, το ίδιο το άνοιγμα (διαβάζεται ως μέρος του τοίχου)
    m = _meta(vasi, db, tmp_path, allagi)
    assert (m.nea, m.etoima) == ((1, SYNOLO - 2) if ti == "diagrafi" else (2, SYNOLO - 2))


def test_orofos_pou_metakinithike(vasi: tuple[Path, Path], db: Path, tmp_path: Path) -> None:
    """Αλλάζει μόνο η θέση του ορόφου, όχι των στοιχείων του: ξαναβγαίνουν όλα τα δικά του και κανένα άλλο."""

    def allagi(f: Any) -> None:
        o = next(s for s in f.by_type("IfcBuildingStorey") if s.Name == "01")
        o.ObjectPlacement.RelativePlacement.Location.Coordinates = (0.0, 0.0, 3.25)

    m = _meta(vasi, db, tmp_path, allagi)
    assert (m.nea, m.etoima) == (SYNOLO // 2, SYNOLO // 2)


def test_koini_anaparastasi(vasi: tuple[Path, Path], db: Path, tmp_path: Path) -> None:
    def allagi(f: Any) -> None:
        f.by_type("IfcRepresentationMap")[0].MappedRepresentation.Items[0].Depth = 0.9

    assert _meta(vasi, db, tmp_path, allagi).nea == 4


def test_monades_kai_akriveia(vasi: tuple[Path, Path], db: Path, tmp_path: Path) -> None:
    def monades(f: Any) -> None:
        next(u for u in f.by_type("IfcSIUnit") if u.UnitType == "LENGTHUNIT").Prefix = "DECI"

    def akriveia(f: Any) -> None:
        f.by_type("IfcGeometricRepresentationContext", include_subtypes=False)[0].Precision = 1e-4

    assert _meta(vasi, db, tmp_path, monades).nea == SYNOLO
    assert _meta(vasi, db, tmp_path, akriveia).nea == SYNOLO


def test_allagi_xoris_geometria_einai_etoimi(vasi: tuple[Path, Path], db: Path, tmp_path: Path) -> None:
    def allagi(f: Any) -> None:
        w = _onoma(f, "W00")
        w.Name, w.GlobalId = "ΑΛΛΟ", ifcopenshell.guid.new()

    assert _meta(vasi, db, tmp_path, allagi).etoima == SYNOLO


def test_alloi_arithmoi_grammis(vasi: tuple[Path, Path], db: Path, tmp_path: Path) -> None:
    """Ίδιο περιεχόμενο με ανακατεμένα step id και γραμμές: όλα έτοιμα."""
    keimeno = vasi[0].read_text(encoding="utf-8")
    palia = sorted({int(x) for x in re.findall(r"^#(\d+)=", keimeno, re.M)})
    nea = [i + 5000 for i in palia]
    random.Random(3).shuffle(nea)
    xartis = dict(zip(palia, nea, strict=True))
    keimeno = re.sub(r"#(\d+)", lambda x: f"#{xartis[int(x[1])]}", keimeno)
    grammes = keimeno.splitlines()
    data = [i for i, g in enumerate(grammes) if g.startswith("#")]
    grammes[data[0] : data[-1] + 1] = sorted(grammes[data[0] : data[-1] + 1])
    neo = tmp_path / "ids.ifc"
    neo.write_text("\n".join(grammes) + "\n", encoding="utf-8")
    me = diavase(neo, nimata=1, apothiki=db)
    assert me.apothiki == pa.Metrisi(etoima=SYNOLO)
    _idia(me, diavase(neo, nimata=1))


def test_ekdosi_kai_rythmiseis_sto_kleidi(vasi: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    f = ifcopenshell.open(str(vasi[0]))
    w = [_onoma(f, "W00")]
    arxiko = pa.kleidia(f, w)
    assert None not in arxiko.values() and pa.kleidia(f, w) == arxiko
    for onoma, timi in (
        ("MORFI", 2),
        ("_ekdosi_ifcopenshell", lambda: "9.9"),
        ("_rythmiseis", lambda: [("mesher-linear-deflection", "0.01")]),
    ):
        with monkeypatch.context() as mp:
            mp.setattr(pa, onoma, timi)
            assert pa.kleidia(f, w) != arxiko, onoma


def test_xoris_asfales_kleidi(
    vasi: tuple[Path, Path], db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ό,τι δεν κλειδώνει υπολογίζεται κάθε φορά, και το αποτέλεσμα μένει σωστό."""
    ifc, xoris = vasi[0], diavase(vasi[0], nimata=1)
    monkeypatch.setattr(pa, "XORIS_KLEIDI", ("IfcMappedItem",))
    me = diavase(ifc, nimata=1, apothiki=db)
    assert me.apothiki == pa.Metrisi(etoima=SYNOLO - 4, xoris_kleidi=4)
    _idia(me, xoris)

    def skao(*_: Any) -> bytes:
        raise RuntimeError

    monkeypatch.setattr(pa, "_vasi", skao)
    me = diavase(ifc, nimata=1, apothiki=db)
    assert me.apothiki == pa.Metrisi(xoris_kleidi=SYNOLO)
    _idia(me, xoris)


def test_xalasmenes_eggrafes(vasi: tuple[Path, Path], db: Path) -> None:
    """Κομμένα ή πειραγμένα πλέγματα δεν χρησιμοποιούνται: υπολογίζονται ξανά και η αποθήκη διορθώνεται."""
    c = sqlite3.connect(db)
    k = [r[0] for r in c.execute(f"SELECT kleidi FROM {pa.PINAKAS} ORDER BY kleidi")]
    c.execute(f"UPDATE {pa.PINAKAS} SET korifes = substr(korifes, 1, 40) WHERE kleidi = ?", (k[0],))
    c.execute(f"UPDATE {pa.PINAKAS} SET korifes = zeroblob(length(korifes)) WHERE kleidi = ?", (k[1],))
    c.execute(f"UPDATE {pa.PINAKAS} SET trigona = 'x' WHERE kleidi = ?", (k[2],))
    # έγκυρη εγγραφή άλλου στοιχείου κάτω από ξένο κλειδί
    c.execute(
        f"UPDATE {pa.PINAKAS} SET (korifes, trigona, athroisma) ="
        f" (SELECT korifes, trigona, athroisma FROM {pa.PINAKAS} WHERE kleidi = ?) WHERE kleidi = ?",
        (k[4], k[3]),
    )
    c.commit()
    c.close()
    xoris = diavase(vasi[0], nimata=1)
    me = diavase(vasi[0], nimata=1, apothiki=db)
    assert me.apothiki == pa.Metrisi(etoima=SYNOLO - 4, nea=4)
    _idia(me, xoris)
    assert diavase(vasi[0], nimata=1, apothiki=db).apothiki == pa.Metrisi(etoima=SYNOLO)


def test_arxeio_pou_den_einai_apothiki(vasi: tuple[Path, Path], tmp_path: Path) -> None:
    """Ξένο αρχείο ή άλλη μορφή πίνακα: δεν αλλάζει, η εκτέλεση συνεχίζει χωρίς αποθήκη και το λέει."""
    xoris = diavase(vasi[0], nimata=1)
    xeno = tmp_path / "simeioseis.txt"
    xeno.write_text("δεν είμαι βάση\n" * 100, encoding="utf-8")
    alli = tmp_path / "alli.sqlite"
    c = sqlite3.connect(alli)
    c.execute(f"CREATE TABLE {pa.PINAKAS} (allo TEXT)")
    c.close()
    # έγκυρη βάση άλλου προγράμματος, με ό,τι χαρακτήρες έχει η διαδρομή της
    pelates = tmp_path / "άλλη βάση #1 100%.sqlite"
    c = sqlite3.connect(pelates)
    c.execute("CREATE TABLE simeioseis (keimeno TEXT)")
    c.execute("INSERT INTO simeioseis VALUES ('α')")
    c.commit()
    c.close()
    keni = tmp_path / "keni.sqlite"  # χωρίς πίνακες, αλλά δηλωμένη από άλλο πρόγραμμα
    c = sqlite3.connect(keni)
    c.execute("PRAGMA application_id = 7")
    c.close()
    prin = {p: p.read_bytes() for p in (xeno, alli, pelates, keni)}
    for p in prin:
        me = diavase(vasi[0], nimata=1, apothiki=p)
        assert me.apothiki is not None and me.apothiki.sfalma and me.apothiki.nea == SYNOLO
        _idia(me, xoris)
    assert {p: p.read_bytes() for p in prin} == prin
    assert sorted(tmp_path.iterdir()) == sorted(prin)  # ούτε -wal / -shm δίπλα τους


def _fakelos(p: Path) -> dict[str, bytes]:
    return {x.name: x.read_bytes() for x in p.iterdir()}


def test_xeni_vasi_se_wal(vasi: tuple[Path, Path], tmp_path: Path) -> None:
    """Ξένη βάση σε λειτουργία WAL: ούτε αλλάζει ούτε μένουν -wal / -shm δίπλα της, και όταν οι πίνακές της είναι
    ακόμη μόνο στο -wal (πρόγραμμα που διακόπηκε)."""
    f = ifcopenshell.open(str(vasi[0]))
    w = [_onoma(f, "W00")]
    kleisti, diakopi, dika = (tmp_path / x for x in ("kleisti", "diakopi", "dika"))
    for d in (kleisti, diakopi, dika):
        d.mkdir()
    c = sqlite3.connect(kleisti / "x.sqlite")
    c.execute("PRAGMA journal_mode = WAL")
    c.execute("CREATE TABLE simeioseis (keimeno TEXT)")
    c.close()
    for d, sql in ((diakopi, "CREATE TABLE simeioseis (keimeno TEXT)"), (dika, None)):
        proto = tmp_path / f"{d.name}_proto.sqlite"
        c = sqlite3.connect(proto, isolation_level=None)
        c.execute("PRAGMA journal_mode = WAL")
        if sql is None:
            sql = f"CREATE TABLE {pa.PINAKAS} (kleidi TEXT PRIMARY KEY, korifes BLOB, trigona BLOB, athroisma TEXT)"
        c.execute(sql)
        for x in ("", "-wal"):  # αντίγραφο όσο η σύνδεση είναι ανοιχτή: ό,τι αφήνει μια διακοπή
            (d / f"x.sqlite{x}").write_bytes(proto.with_name(proto.name + x).read_bytes())
        c.close()
    for d in (kleisti, diakopi):
        prin = _fakelos(d)
        m = pa.plegmata_me_apothiki(f, w, d / "x.sqlite", nimata=1)[1]
        assert m.sfalma and m.nea == 1
        assert _fakelos(d) == prin
    for m in (pa.Metrisi(nea=1), pa.Metrisi(etoima=1)):  # η δική μας, μετά από διακοπή, χρησιμοποιείται
        assert pa.plegmata_me_apothiki(f, w, dika / "x.sqlite", nimata=1)[1] == m


def test_thesi_se_kanavo_xoris_kleidi(vasi: tuple[Path, Path]) -> None:
    """Στοιχείο με πραγματικό `IfcGridPlacement`: η θέση του εξαρτάται από τον κάναβο, που δεν φαίνεται από το ίδιο."""

    def allagi(f: Any) -> None:
        def axonas(tag: str, a: tuple[float, float], b: tuple[float, float]) -> Any:
            grammi = f.create_entity("IfcPolyline", [f.create_entity("IfcCartesianPoint", x) for x in (a, b)])
            return f.create_entity("IfcGridAxis", tag, grammi, True)

        u, v = axonas("A", (0.0, 1.0), (9.0, 1.0)), axonas("1", (2.0, 0.0), (2.0, 9.0))
        kanavos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcGrid", name="KAN")
        kanavos.UAxes, kanavos.VAxes = [u], [v]
        ifcopenshell.api.geometry.edit_object_placement(f, product=kanavos)
        tomi = f.create_entity("IfcVirtualGridIntersection", [u, v], (0.0, 0.0, 0.0))
        _onoma(f, "F000").ObjectPlacement = f.create_entity("IfcGridPlacement", None, tomi)

    f = ifcopenshell.open(str(vasi[0]))
    allagi(f)
    assert None not in pa.kleidia(f, [_onoma(f, "F001")]).values()
    assert pa.kleidia(f, [_onoma(f, "F000")]) == {_onoma(f, "F000").id(): None}


@pytest.mark.parametrize("se", ["W00", "G00"])  # στο ίδιο το στοιχείο · στον γονέα του μέρους C00
@pytest.mark.parametrize("sxesi", ["IfcRelProjectsElement", "IfcRelAdheresToElement"])
def test_prostheta_xoris_kleidi(vasi: tuple[Path, Path], se: str, sxesi: str) -> None:
    f = ifcopenshell.open(str(vasi[0]))
    stoixeio = _onoma(f, "W00" if se == "W00" else "C00")
    assert None not in pa.kleidia(f, [stoixeio]).values()
    klasi = "IfcProjectionElement" if sxesi == "IfcRelProjectsElement" else "IfcSurfaceFeature"
    x = ifcopenshell.api.root.create_entity(f, ifc_class=klasi)
    r = f.create_entity(sxesi, GlobalId=ifcopenshell.guid.new())
    r[4], r[5] = _onoma(f, se), x if sxesi == "IfcRelProjectsElement" else [x]
    assert pa.kleidia(f, [stoixeio]) == {stoixeio.id(): None}


def test_apothiki_se_yparxon_arxeio(vasi: tuple[Path, Path], tmp_path: Path) -> None:
    """Κενό αρχείο και αρχείο που έχει ήδη την αποθήκη του glb-orofon χρησιμοποιούνται κανονικά."""
    keno, glb = tmp_path / "keno.sqlite", tmp_path / "glb.sqlite"
    keno.touch()
    c = sqlite3.connect(glb)
    c.execute("CREATE TABLE plegmata (kleidi TEXT PRIMARY KEY, typos TEXT, trigona BLOB, metrites TEXT)")
    c.close()
    for p in (keno, glb):
        assert diavase(vasi[0], nimata=1, apothiki=p).apothiki == pa.Metrisi(nea=SYNOLO)
        assert diavase(vasi[0], nimata=1, apothiki=p).apothiki == pa.Metrisi(etoima=SYNOLO)


def test_diakopi_krata_osa_eginan(vasi: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p, proto = tmp_path / "d.sqlite", plegma.roi_plegmaton

    def kommeno(*a: Any, **kw: Any) -> Any:
        for i, x in enumerate(proto(*a, **kw)):
            if i == 3:
                raise KeyboardInterrupt
            yield x

    monkeypatch.setattr(plegma, "roi_plegmaton", kommeno)
    with pytest.raises(KeyboardInterrupt):
        diavase(vasi[0], nimata=1, apothiki=p)
    monkeypatch.undo()
    assert diavase(vasi[0], nimata=1, apothiki=p).apothiki == pa.Metrisi(etoima=3, nea=SYNOLO - 3)


def test_diplo_plegma_den_apothikevetai(
    vasi: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Στοιχείο με δύο αναπαραστάσεις που ο τριγωνιστής δίνει δύο φορές: το αποτέλεσμα εξαρτάται από τη σειρά."""
    f = ifcopenshell.open(str(vasi[0]))
    w = _onoma(f, "W00")
    r = w.Representation.Representations[0]
    w.Representation.Representations = [r, f.create_entity("IfcShapeRepresentation", r[0], "Axis", "Curve3D", r[3])]
    proto = plegma.roi_plegmaton
    p = tmp_path / "d.sqlite"
    for fores, nea in ((2, 1), (1, 1), (1, 0)):

        def roi(*a: Any, _fores: int = fores, **kw: Any) -> list[Any]:
            return list(proto(*a, **kw))[:1] * _fores

        monkeypatch.setattr(plegma, "roi_plegmaton", roi)
        assert pa.plegmata_me_apothiki(f, [w], p, nimata=1)[1].nea == nea


def test_mono_kapoioi_orofoi(vasi: tuple[Path, Path], tmp_path: Path) -> None:
    ifc = vasi[0]
    oloi, enas = tmp_path / "oloi", tmp_path / "enas"
    exagage(ifc, oloi, nimata=1)
    assert "epilogi_orofon" not in json.loads((oloi / ARXEIO_ANAFORAS).read_text(encoding="utf-8"))
    exagage(ifc, enas, nimata=1, orofoi=("1", "01"))
    assert sorted(p.name for p in enas.iterdir()) == ["A-FP01_m.dxf", ARXEIO_ANAFORAS]
    assert _dxf(enas / "A-FP01_m.dxf") == _dxf(oloi / "A-FP01_m.dxf")
    an = json.loads((enas / ARXEIO_ANAFORAS).read_text(encoding="utf-8"))
    assert [o["orofos"] for o in an["orofoi"]] == ["01"]
    assert an["epilogi_orofon"] == {"grafikan": ["01"], "den_grafikan": ["00"]}
    exagage(ifc, enas, nimata=1, orofoi=("01",), force=True)  # ο ίδιος όροφος ξαναγράφεται


def test_merikh_exagogi_mono_se_diko_tis_fakelo(vasi: tuple[Path, Path], tmp_path: Path) -> None:
    """ADR-0007: η `orofoi` δεν γράφει δίπλα σε ό,τι δεν ξαναγράφει η ίδια, ούτε με `force`."""
    ifc, oloi = vasi[0], tmp_path / "oloi"
    exagage(ifc, oloi, nimata=1)
    prin = {p.name: p.read_bytes() for p in oloi.iterdir()}
    with pytest.raises(ValueError, match=r"A-FP00_m\.dxf"):
        exagage(ifc, oloi, nimata=1, orofoi=("01",), force=True)
    assert {p.name: p.read_bytes() for p in oloi.iterdir()} == prin
    # και δύο μερικές στη σειρά: ο πρώτος όροφος θα έμενε από παλιά αναθεώρηση
    enas = tmp_path / "enas"
    exagage(ifc, enas, nimata=1, orofoi=("00",))
    with pytest.raises(ValueError, match=r"A-FP00_m\.dxf"):
        exagage(ifc, enas, nimata=1, orofoi=("01",), force=True)
    # η αποθήκη πλεγμάτων μέσα στον φάκελο δεν είναι σχέδιο
    me = tmp_path / "me"
    for a in (me / "a.sqlite", tmp_path / "ypo" / "db" / "x" / "a.sqlite"):
        fak = me if a.parent == me else tmp_path / "ypo"
        for _ in range(2):
            exagage(ifc, fak, nimata=1, orofoi=("01",), force=True, apothiki=a)
    (tmp_path / "ypo" / "db" / "allo.dxf").touch()  # ο υποφάκελος της αποθήκης εξαιρείται μόνο αν δεν έχει άλλο
    with pytest.raises(ValueError, match="db"):
        exagage(ifc, tmp_path / "ypo", nimata=1, orofoi=("01",), force=True, apothiki=a)


def test_montelo_kai_apothiki_mazi(vasi: tuple[Path, Path], tmp_path: Path) -> None:
    """Με έτοιμο μοντέλο δεν γίνεται τριγωνισμός: η αποθήκη δεν αγνοείται σιωπηλά."""
    m = diavase(vasi[0], nimata=1)
    with pytest.raises(ValueError, match="apothiki"):
        exagage(vasi[0], tmp_path / "x", montelo=m, apothiki=tmp_path / "a.sqlite")
    assert not (tmp_path / "x").exists() and not (tmp_path / "a.sqlite").exists()


def test_elegxos_exodon_prin_apo_ton_trigonismo(
    vasi: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Αποθήκη με όνομα εξόδου ή αρχείο που υπάρχει: σφάλμα πριν γραφτεί οτιδήποτε και πριν από τον τριγωνισμό."""

    def oxi(*_: Any, **__: Any) -> Any:
        raise AssertionError("δεν έπρεπε να τριγωνίσει")

    monkeypatch.setattr(plegma, "roi_plegmaton", oxi)
    ex = tmp_path / "ex"
    for onoma in ("A-FP00_m.dxf", "A-FP00_m.png", ARXEIO_ANAFORAS):
        with pytest.raises(ValueError, match="πάνω στην αποθήκη"):
            exagage(vasi[0], ex, png=True, apothiki=ex / onoma)
        assert not ex.exists()
    ex.mkdir()
    (ex / "A-FP00_m.dxf").write_text("παλιό", encoding="utf-8")
    with pytest.raises(ValueError, match="--force"):
        exagage(vasi[0], ex)


def test_agnostos_orofos_prin_apo_ton_trigonismo(
    vasi: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def oxi(*_: Any, **__: Any) -> Any:
        raise AssertionError("δεν έπρεπε να τριγωνίσει")

    monkeypatch.setattr(plegma, "roi_plegmaton", oxi)
    with pytest.raises(ValueError, match="00, 01"):
        exagage(vasi[0], tmp_path / "x", orofoi=("07",))
    assert not (tmp_path / "x").exists()


def test_entoli(vasi: tuple[Path, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, ex, db = str(vasi[0]), tmp_path / "ex", tmp_path / "db" / "a.sqlite"
    koina = ["--nimata", "1", "--force", "--apothiki", str(db)]
    assert main(["katopseis-dxf", ifc, str(ex), *koina]) == 0
    assert f"αποθήκη πλεγμάτων: 0 έτοιμα · {SYNOLO} υπολογίστηκαν" in capsys.readouterr().out
    assert main(["katopseis-dxf", ifc, str(ex), *koina, "--orofos", "00", "--orofos", "01"]) == 0
    r = capsys.readouterr()
    assert f"αποθήκη πλεγμάτων: {SYNOLO} έτοιμα · 0 υπολογίστηκαν" in r.out and "2 κατόψεις" in r.out and not r.err
    assert main(["katopseis-dxf", ifc, str(ex), *koina, "--orofos", "00"]) == 2
    assert "A-FP01_m.dxf" in capsys.readouterr().err
    assert main(["katopseis-dxf", ifc, str(tmp_path / "enas"), *koina, "--orofos", "00"]) == 0
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    prin = vasi[0].read_bytes()
    kakes = (ifc, tmp_path, tmp_path / "public" / "a.sqlite", tmp_path / "repo" / "a.sqlite", ex / "A-FP00_m.dxf")
    for kaki in kakes:
        assert main(["katopseis-dxf", ifc, str(ex), "--nimata", "1", "--force", "--apothiki", str(kaki)]) == 2
    assert vasi[0].read_bytes() == prin and "αποθήκη" in capsys.readouterr().err


def test_onomata_orofon() -> None:
    from pagonis_bim.katopseis import epilexe_orofous

    o = [Orofos(n, float(i)) for i, n in enumerate(("-1", "05", "ΔΩΜΑ"))]
    assert epilexe_orofous(o, ("ΔΩΜΑ", "5", "05")) == [1, 2]
    with pytest.raises(ValueError):
        epilexe_orofous(o, ("",))
