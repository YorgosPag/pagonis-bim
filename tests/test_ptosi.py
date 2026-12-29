"""`elegxos-ptosis`: τεχνητή βατή πλάκα 4 x 2 μ. στο +3,00 με στηθαίο γύρω. Κάθε τεστ χαλάει ένα πράγμα."""

from __future__ import annotations

import json
import math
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
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.ptosi.elegxos import elegxos
from pagonis_bim.ptosi.parametroi import arxikes, chorise, diavase

Kouti = tuple[float, float, float, float, float, float]
PLEVRES = [(0, 1, 3), (0, 3, 2), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4)]
PLEVRES += [(2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 3, 7), (1, 7, 5)]
VASI: dict[str, Kouti] = {
    "plaka": (0, 0, 2.8, 4, 2, 3.0),
    "toixos": (0, 2, 2.8, 4, 2.2, 5.6),
    "notio": (0, 0, 3, 4, 0.1, 4.1),
    "dyt": (0, 0.1, 3, 0.1, 2, 4.1),
    "anat": (3.9, 0.1, 3, 4, 2, 4.1),
}
CHOROS: Kouti = (0.3, 0.3, 3.0, 3.7, 1.7, 5.4)


def korifes(b: Kouti) -> list[tuple[float, float, float]]:
    return [(x, y, z) for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]


def dokimi(
    allo: list[Kouti] | None = None,
    allagi: dict[str, Kouti] | None = None,
    horis: tuple[str, ...] = (),
    kl: str = "IfcWall",
    edafos: float = 0.0,
) -> dict[str, list[dict[str, Any]]]:
    s = {**VASI, "gi": (-3, -3, edafos - 0.2, 7, 5, edafos), **(allagi or {})}
    lista = [(k, "IfcWall", v) for k, v in s.items() if k not in horis]
    lista += [(f"x{i}", kl, v) for i, v in enumerate(allo or [])] + [("H", "IfcSpace", CHOROS)]
    V = np.concatenate([np.array(korifes(b), np.float32)[np.array(PLEVRES)] for _, _, b in lista])
    M = [{"g": n, "c": c, "n": n, "ln": "", "kt": "K", "b": list(b)} for n, c, b in lista]
    par = {k: v["timi"] for k, v in arxikes().items()}
    return elegxos(V, np.repeat(np.arange(len(M)), 12), M, {**par, "EDAFOS": edafos})


def test_plires_stithaio_kanena_simeio() -> None:
    r = dokimi()
    assert r == {"kena": [], "koufomata": [], "oriaka": []}


def test_leipei_mia_plevra() -> None:
    (k,) = dokimi(horis=("dyt",))["kena"]
    assert k["leipei"] == "καμία προστασία"
    assert k["ptosi"] == pytest.approx(3.0, abs=0.05)
    assert k["platos"] == pytest.approx(1.9, abs=0.05)


@pytest.mark.parametrize(("g", "n"), [(0.12, 0), (0.20, 1), (0.60, 1)])
def test_keno_sto_plai(g: float, n: int) -> None:
    k = dokimi(allagi={"dyt": (0, 0.1 + g, 3, 0.1, 2, 4.1)})["kena"]
    assert len(k) == n
    assert all(x["platos"] == pytest.approx(g, abs=0.03) and any("dyt" in q for q in x["dipla"]) for x in k)


@pytest.mark.parametrize(("h", "n"), [(0.80, 1), (0.95, 1), (1.0, 0), (1.05, 0)])
def test_ypsos(h: float, n: int) -> None:
    k = dokimi(allagi={"notio": (0, 0, 3, 4, 0.1, 3 + h)})["kena"]
    assert len(k) == n
    assert all(x["leipei"] == "χαμηλό στηθαίο" and x["ypsos_prostasias"] == pytest.approx(h, abs=0.02) for x in k)


@pytest.mark.parametrize(("g", "n"), [(0.15, 0), (0.35, 1)])
def test_keno_kato(g: float, n: int) -> None:
    assert [x["leipei"] for x in dokimi(allagi={"notio": (0, 0, 3 + g, 4, 0.1, 4.1)})["kena"]] == ["κενό κάτω"] * n


@pytest.mark.parametrize(("b", "keno"), [(0.11, False), (0.25, True)])
def test_kagkela(b: float, keno: bool) -> None:
    ravdoi: list[Kouti] = [(float(x), 0.04, 3.0, float(x) + 0.02, 0.06, 4.0) for x in np.arange(0.1, 3.9, b + 0.02)]
    r = dokimi([*ravdoi, (0, 0.03, 4.0, 4, 0.07, 4.05)], horis=("notio",), kl="IfcRailing")
    assert bool(r["kena"]) is keno


@pytest.mark.parametrize(("e", "n"), [(2.1, 0), (1.8, 1)])
def test_ptosi_os_ena_metro_den_thelei(e: float, n: int) -> None:
    assert len(dokimi(edafos=e, horis=("dyt",))["kena"]) == n


def test_pezouli_metra_sto_ypsos() -> None:
    (k,) = dokimi([(1, 0.1, 3, 2, 0.5, 3.4)])["kena"]
    assert k["leipei"] == "χαμηλό στηθαίο"
    assert k["ypsos_prostasias"] == pytest.approx(0.70, abs=0.03)


def test_koupasti_den_einai_dromos() -> None:
    (k,) = dokimi([(1, 0.3, 3, 2, 0.6, 3.45)], {"notio": (0, 0, 3, 4, 0.3, 4.1)})["kena"]
    assert k["dapedo"] == pytest.approx(3.45, abs=0.02)


def test_kinito_epiplo_den_prostatevei() -> None:
    assert len(dokimi([(0, 0.1, 3, 0.3, 2, 4.2)], horis=("dyt",), kl="IfcFurniture")["kena"]) == 1


def test_parathyro_me_xamili_podia() -> None:
    r = dokimi([(0, 0.03, 3.3, 4, 0.06, 5)], {"notio": (0, 0, 3, 4, 0.1, 3.3)}, kl="IfcWindow")
    assert r["kena"] == []
    assert len(r["koufomata"]) == 1


def skala(h: float) -> dict[str, list[dict[str, Any]]]:
    """Σκάλα με 10 ρίχτια 0,175 και πάτημα 0,28. Δεξιά τοίχος, αριστερά στηθαίο παράλληλο στη γραμμή των ακμών, h πάνω
    από κάθε ακμή."""
    ri, pa, n = 0.175, 0.28, 10
    b: list[tuple[str, str, np.ndarray]] = []

    def vale(onoma: str, k: Kouti, c: str = "IfcWall") -> None:
        b.append((onoma, c, np.array(korifes(k), np.float32)))

    vale("kato", (-1.5, 0, -0.2, 0, 1, 0))
    for i in range(n):
        vale(f"skali{i}", (i * pa, 0, (i + 1) * ri - 0.1, (i + 1) * pa + 0.02, 1, (i + 1) * ri))
    x1, z1 = n * pa, n * ri
    vale("pano", (x1, 0, z1 - 0.2, x1 + 1.5, 1, z1))
    vale("toixos", (-1.5, 1, -0.2, x1 + 1.5, 1.2, z1 + 2.5))
    vale("akri", (x1 + 1.5, -0.1, -0.2, x1 + 1.6, 1.2, z1 + 2.5))
    vale("piso", (-1.6, -0.1, -0.2, -1.5, 1.2, 2.5))
    vale("stith_pano", (x1, -0.05, z1 - 0.2, x1 + 1.5, 0, z1 + 1.1))
    vale("stith_kato", (-1.5, -0.05, -0.2, 0, 0, 1.1))
    vale("edafos", (-4, -4, -0.3, 8, 4, -0.2))
    vale("H", (-1.4, 0.1, 0, -0.1, 0.9, 2.4), "IfcSpace")
    k = np.array(korifes((0, -0.05, 0, x1, 0, 1)), np.float32)
    klisi = k[:, 0] * ri / pa + ri  # η γραμμή των ακμών: η ακμή του πρώτου σκαλιού είναι στο x = 0
    k[:, 2] = np.where(k[:, 2] > 0.5, klisi + h, klisi - 2 * ri)
    b.append(("stith", "IfcRailing", k))
    M = [
        {"g": o, "c": c, "n": o, "ln": "", "kt": "K", "b": [*map(float, v.min(0)), *map(float, v.max(0))]}
        for o, c, v in b
    ]
    V = np.concatenate([v[np.array(PLEVRES)] for _, _, v in b])
    par = {q: v["timi"] for q, v in arxikes().items()}
    return elegxos(V, np.repeat(np.arange(len(M)), 12), M, par)


def test_koupasti_skalas_metra_apo_tin_akmi() -> None:
    assert skala(1.01) == {"kena": [], "koufomata": [], "oriaka": []}


@pytest.mark.parametrize("h", [0.65, 0.85])
def test_xamili_koupasti_skalas_vgainei(h: float) -> None:
    r = skala(h)["kena"]
    assert r and {x["leipei"] for x in r} == {"χαμηλό στηθαίο"}
    assert min(x["ypsos_prostasias"] for x in r) == pytest.approx(h, abs=0.04)


# --- κανόνες έργου


def grapse(p: Path, d: Any) -> Path:
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return p


@pytest.mark.parametrize(
    ("d", "minima"),
    [
        ({"allo": 1}, "μόνο"),
        ({"parametroi": {"XX": {"timi": 1, "pigi": "x"}}}, "άγνωστη"),
        ({"parametroi": {"AKTINA": {"timi": 0.4}}}, "pigi"),
        ({"parametroi": {"AKTINA": {"timi": 0, "pigi": "x"}}}, "δεκτή"),
        ({"parametroi": {"YPSOS": {"timi": 0.9, "pigi": "x"}}}, "χαλαρό"),
        ({"parametroi": {"KENO_ORIZ": {"timi": 0.2, "pigi": "x"}}}, "χαλαρό"),
        ({"dekta": [{"globalid": "a", "apo": [0, 0]}]}, "logos, onoma, imerominia"),
        ({"dekta": [{"globalid": "a", "apo": [1], "logos": "x", "onoma": "y", "imerominia": "2026-01-31"}]}, "apo"),
        ({"dekta": [{"globalid": "a", "apo": [1, 2], "logos": "x", "onoma": "y", "imerominia": "χθες"}]}, "isoformat"),
    ],
)
def test_lathos_kanones(tmp_path: Path, d: Any, minima: str) -> None:
    with pytest.raises(ValueError, match=minima):
        diavase(grapse(tmp_path / "k.json", d))


def test_austiroteros_kanonas_kai_edafos(tmp_path: Path) -> None:
    d = {"parametroi": {"YPSOS": {"timi": 1.1, "pigi": "έργο"}, "EDAFOS": {"timi": -0.5, "pigi": "τοπογραφικό"}}}
    p, dekta = diavase(grapse(tmp_path / "k.json", d))
    assert (p["YPSOS"]["timi"], p["EDAFOS"]["timi"], p["EDAFOS"]["pigi"], dekta) == (1.1, -0.5, "τοπογραφικό", [])


def test_dekto_mono_konta_kai_sto_idio_stoixeio() -> None:
    r = {"patima_globalid": "a", "apo": [0.0, 0.0], "eos": [0.0, 2.0]}
    x = {"globalid": "a", "apo": [0.0, 1.0]}
    assert chorise([r], [x]) == ([], [{**r, "apofasi": x}], [])
    makria, allo = {**x, "apo": [0.0, 5.0]}, {**x, "globalid": "b"}
    assert chorise([r], [makria, allo]) == ([r], [], [makria, allo])


# --- ολόκληρη η εντολή, από IFC


def montelo(p: Path, horis: tuple[str, ...] = (), choros: bool = True, thesi: Any = None) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3_ADD2")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="Δοκιμή")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    plaisio = ifcopenshell.api.context.add_context(f, context_type="Model")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="1ος")
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ergo)
    m = np.eye(4) if thesi is None else thesi
    storey = m @ np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 3.0], [0, 0, 0, 1]])
    ifcopenshell.api.geometry.edit_object_placement(f, product=orofos, matrix=storey)
    lista = [(k, "IfcWall", v) for k, v in {**VASI, "gi": (-3, -3, -0.2, 7, 5, 0)}.items() if k not in horis]
    for n, c, b in [*lista, *([("H", "IfcSpace", CHOROS)] if choros else [])]:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=c, name=n)
        sim = f.createIfcCartesianPointList3D([[float(x) for x in q] for q in korifes(b)])
        # πλευρές προς τα έξω, για όποιον τριγωνιστή τις διαβάσει ως στερεό
        t = f.createIfcTriangulatedFaceSet(sim, None, None, [[i + 1 for i in q] for q in PLEVRES])
        e.Representation = f.createIfcProductDefinitionShape(
            None, None, [f.createIfcShapeRepresentation(plaisio, "Body", "Tessellation", [t])]
        )
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)
        if c == "IfcSpace":
            ifcopenshell.api.aggregate.assign_object(f, products=[e], relating_object=orofos)
        else:
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
    f.write(str(p))
    return p


def test_entoli_katharo_kai_keno(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ex = tmp_path / "ex.json"
    assert main(["elegxos-ptosis", str(ex), str(montelo(tmp_path / "a.ifc"))]) == 0
    assert main(["elegxos-ptosis", str(ex), f"Α={montelo(tmp_path / 'b.ifc', ('dyt',))}"]) == 1
    d = json.loads(ex.read_text(encoding="utf-8"))
    (k,) = d["kena"]
    assert (k["ktirio"], k["orofos"], k["horos"], k["leipei"]) == ("Α", "1ος", "H", "καμία προστασία")
    assert len(d["piges"]["Α"]["sha256"]) == 64
    assert "άρθρο 13" in d["parametroi"]["YPSOS"]["pigi"]
    assert "✗ Α 1ος H: καμία προστασία" in capsys.readouterr().out


def test_dekto_simeio_fainetai_xoris_na_metra(tmp_path: Path) -> None:
    ex, m = tmp_path / "ex.json", montelo(tmp_path / "b.ifc", ("dyt",))
    main(["elegxos-ptosis", str(ex), str(m)])
    k = json.loads(ex.read_text(encoding="utf-8"))["kena"][0]
    mesi = [(a + b) / 2 for a, b in zip(k["apo"], k["eos"], strict=True)]
    x = {"globalid": k["patima_globalid"], "apo": mesi, "logos": "κλειδωμένο", "onoma": "Μ", "imerominia": "2026-01-31"}
    kan = grapse(tmp_path / "k.json", {"dekta": [x, {**x, "globalid": "παλιό"}]})
    assert main(["elegxos-ptosis", str(ex), str(m), "--kanones", str(kan)]) == 0
    d = json.loads(ex.read_text(encoding="utf-8"))
    assert d["kena"] == [] and d["dekta"][0]["apofasi"]["logos"] == "κλειδωμένο"
    assert [y["globalid"] for y in d["dekta_xoris_simeio"]] == ["παλιό"]


def test_strammeno_kai_geoanafermeno(tmp_path: Path) -> None:
    a = math.radians(30)
    m = np.eye(4)
    m[:2, :2] = [[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]
    m[:3, 3] = [400000, 4500000, 50]
    kan = grapse(tmp_path / "k.json", {"parametroi": {"STROFI": {"timi": 30, "pigi": "τοπογραφικό"}}})
    ex = tmp_path / "ex.json"
    main(["elegxos-ptosis", str(ex), str(montelo(tmp_path / "g.ifc", ("dyt",), thesi=m)), "--kanones", str(kan)])
    (k,) = json.loads(ex.read_text(encoding="utf-8"))["kena"]
    assert k["platos"] == pytest.approx(1.9, abs=0.05)
    assert k["dapedo"] == pytest.approx(53.0, abs=0.01)
    assert k["orofos"] == "1ος"
    mesi = (np.array(k["apo"]) + np.array(k["eos"])) / 2 - m[:2, 3]
    assert mesi @ m[:2, :2] == pytest.approx([0, 1.05], abs=0.25)  # το χείλος είναι ως 0,35 έξω


def test_apothiki_dinei_to_idio(tmp_path: Path) -> None:
    p = montelo(tmp_path / "x.ifc")
    ex = []
    for i, extra in enumerate(
        ([], ["--apothiki", str(tmp_path / "a.sqlite")], ["--apothiki", str(tmp_path / "a.sqlite")])
    ):
        o = tmp_path / f"e{i}.json"
        main(["elegxos-ptosis", str(o), str(p), *extra])
        ex.append(o.read_bytes())
    assert ex[0] == ex[1] == ex[2]


def test_stoixeio_xiliometra_makria_leei_poio_einai(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    f = ifcopenshell.open(str(montelo(tmp_path / "x.ifc")))
    e = next(x for x in f.by_type("IfcWall") if x.Name == "anat")
    m = np.eye(4)
    m[0, 3] = 26000
    ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)
    f.write(str(tmp_path / "y.ifc"))
    assert main(["elegxos-ptosis", str(tmp_path / "e.json"), str(tmp_path / "y.ifc")]) == 2
    assert f"{e.GlobalId} anat" in capsys.readouterr().err


def test_lathi_eisodou(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    m = str(montelo(tmp_path / "x.ifc", choros=False))
    assert main(["elegxos-ptosis", str(tmp_path / "e.json"), m]) == 2
    assert "δεν ελέγχθηκε" in capsys.readouterr().err
    assert main(["elegxos-ptosis", str(tmp_path / "e.txt"), m]) == 2
    assert main(["elegxos-ptosis", str(tmp_path / "e.json"), m, m]) == 2
    assert not (tmp_path / "e.json").exists()
