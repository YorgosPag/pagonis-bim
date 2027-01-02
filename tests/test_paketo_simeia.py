"""Σημείο αλλαγής (ADR-0026): ποιες επιφάνειες ενός αλλαγμένου στοιχείου είναι νέες και ποιες έφυγαν. Φτιαχτά κουτιά."""

from __future__ import annotations

import contextlib
import json
import shutil
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import ifcopenshell.api.geometry
import numpy as np
import pytest
import shapely

from pagonis_bim import paketo_allagon as pa
from pagonis_bim.cli import main
from pagonis_bim.paketo_allagon import simeia as s
from test_paketo_allagon import KYVOS_T, KYVOS_V, Montelo, _meshopt, _vgale, palio

__all__ = ["_meshopt", "palio"]


def kouti(x: float, y: float, z: float, thesi: tuple[float, float, float] = (0, 0, 0)) -> s.Trigona:
    v = np.array(KYVOS_V) * (x, y, z) + thesi
    return s.selidas(v, np.array(KYVOS_T) - 1)


def emvado(d: Any, k: str) -> float:
    return float(s._emvado(np.array(d[k], dtype=float).reshape(-1, 3, 3) * s.MONADA).sum())


def test_mikri_allagi_se_megali_plaka() -> None:
    # πλάκα 8 × 4 × 0,2 που μάκρυνε 10 εκ.: νέα είναι μόνο η λωρίδα, όχι όλη η πάνω όψη
    d = s.simeio(kouti(8.1, 4, 0.2), kouti(8, 4, 0.2))
    assert isinstance(d, dict)
    assert emvado(d, "neo") == pytest.approx(2 * 0.1 * 4 + 2 * 0.1 * 0.2 + 4 * 0.2, abs=0.01)
    x = np.array(d["neo"]).reshape(-1, 3)[:, 0] * s.MONADA
    assert x.min() >= 8 - 1e-6
    assert emvado(d, "efyge") == pytest.approx(4 * 0.2, abs=0.01)  # το παλιό σόκορο, τώρα μέσα στην πλάκα


def test_stoixeio_pou_mikryne() -> None:
    d = s.simeio(kouti(7, 4, 0.2), kouti(8, 4, 0.2))
    assert isinstance(d, dict)
    assert emvado(d, "neo") == pytest.approx(4 * 0.2, abs=0.01)
    assert emvado(d, "efyge") == pytest.approx(2 * 1 * 4 + 2 * 1 * 0.2 + 4 * 0.2, abs=0.02)


def test_metakinisi_kai_allagi_sxedon_olou() -> None:
    a = kouti(8, 4, 0.2)
    assert s.simeio(kouti(8, 4, 0.2, (0.05, 0, 0)), a) == s.OLO  # γλίστρησε μέσα στο ίδιο επίπεδο
    assert s.simeio(kouti(8, 4, 0.2, (0, 0, 1))[::-1], a) == s.OLO  # άλλη σειρά τριγώνων
    assert s.simeio(kouti(1, 1, 1), kouti(3, 0.5, 2, (9, 9, 9))) == s.OLO
    assert s.simeio(a, None) == s.OLO


def test_kato_apo_tin_anoxi() -> None:
    a, b = kouti(8, 4, 0.2), kouti(8.0004, 4, 0.2)
    assert s.simeio(b, a) == {}
    assert s.simeio(b, a, anoxi=0.0001) != {}
    assert s.simeio(a, a) == {}


def test_allo_trigonismos_idia_epifaneia() -> None:
    a = kouti(2, 2, 2)
    k = a.mean(1, keepdims=True)  # κάθε τρίγωνο σε τρία
    b = np.concatenate([np.concatenate([a[:, [i, (i + 1) % 3]], k], axis=1) for i in range(3)])
    assert s.simeio(b, a) == {}


def test_sto_paketo(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    gid = {e.Name: e.GlobalId for e in m.f.by_type("IfcElement")}
    m["STATHERO"].Representation = m.f.create_entity(
        "IfcProductDefinitionShape", None, None, [m.sxima((1000, 1000, 800))]
    )
    t = np.eye(4)
    t[:3, 3] = (3000, 500, 0)
    ifcopenshell.api.geometry.edit_object_placement(m.f, product=m["KINEITAI"], matrix=t, is_si=False)
    m.idiotita(m["IDIOTITA"], "Pset_D", {"Τιμή": "μετά"})
    k, _ = _vgale(palio, m.grapse(tmp_path / "neo.ifc"))
    st = {n: k["stoixeia"][gid[n]] for n in ("STATHERO", "KINEITAI", "IDIOTITA")}
    assert st["KINEITAI"]["simeio"] == s.OLO
    assert "simeio" not in st["IDIOTITA"]
    d = st["STATHERO"]["simeio"]
    assert k["monada_simeiou"] == s.MONADA
    # ύψος 1 → 0,8 μ.: νέα είναι η πάνω όψη, στο y της σελίδας
    assert emvado(d, "neo") == pytest.approx(1, abs=0.01)
    assert set(np.array(d["neo"]).reshape(-1, 3)[:, 1]) == {8000}
    assert emvado(d, "efyge") == pytest.approx(4 * 0.2 + 1, abs=0.01)


def test_omada_se_enan_ogko_einai_olo(tmp_path: Path) -> None:
    omades = pa.paketo.fortose_paragogo().SETTINGS["BOX_GROUP"]
    m = Montelo()
    for i in range(2):
        m.kyvos(f"F{i}", (0, 0, 1000.0 * i), diadromi=f"Α/{next(iter(omades))}/F{i}")
    p = m.grapse(tmp_path / "a.ifc")
    n = Montelo.apo(p)
    n["F0"].Representation = n.f.create_entity("IfcProductDefinitionShape", None, None, [n.sxima((1000, 1000, 900))])
    k, _ = _vgale(p, n.grapse(tmp_path / "b.ifc"))
    assert [x["simeio"] for x in k["stoixeia"].values() if x["kat"] == "allaxe"] == [s.OLO]


def test_varu_simeio_ginetai_olo() -> None:
    d = s.simeio(kouti(8.1, 4, 0.2), kouti(8, 4, 0.2))
    n = len(json.dumps(d, separators=(",", ":")))
    pou = {"a": d, "b": s.OLO, "c": {}}
    assert s.me_orio(pou, n) == (pou, set())
    assert s.me_orio(pou, n - 1) == ({**pou, "a": s.OLO}, {"a"})  # το «όλο» από άλλη αιτία δεν μετρά


def test_to_orio_sto_paketo(palio: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    m = Montelo.apo(palio)
    g = m["STATHERO"].GlobalId
    m["STATHERO"].Representation = m.f.create_entity(
        "IfcProductDefinitionShape", None, None, [m.sxima((1000, 1000, 800))]
    )
    neo, ap = m.grapse(tmp_path / "neo.ifc"), tmp_path / "apothiki"
    prin = _vgale(palio, neo, apothiki=ap)[0]
    assert isinstance(prin["stoixeia"][g]["simeio"], dict)
    # άλλο όριο με την ίδια αποθήκη: δεν επιστρέφει το κτίριο που βγήκε με το παλιό
    ex = tmp_path / "ex"
    ktirio = ["--ktirio", "A", str(palio), str(neo), "--apothiki", str(ap)]
    assert main(["paketo-allagon", str(ex), *ktirio, "--orio-simeiou", "10"]) == 0
    k = json.loads((ex / pa.ARXEIO).read_text(encoding="utf-8"))["ktiria"][0]
    assert k["stoixeia"][g]["simeio"] == s.OLO
    assert k["synopsi"] == {**prin["synopsi"], "olo_apo_orio": 1}
    assert "«όλο» λόγω ορίου 1" in capsys.readouterr().out


def test_lathos_orio_simeiou(palio: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ktirio = ["--ktirio", "A", str(palio), str(palio)]
    assert main(["paketo-allagon", str(tmp_path / "ex"), *ktirio, "--orio-simeiou", "0"]) == 2
    assert "όριο χαρακτήρων" in capsys.readouterr().err


@pytest.mark.parametrize("orisma", [("--anoxi-simeiou", "0"), ("--meridio-olou", "1.5")])
def test_lathos_parametros(
    palio: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], orisma: tuple[str, str]
) -> None:
    assert main(["paketo-allagon", str(tmp_path / "ex"), "--ktirio", "A", str(palio), str(palio), *orisma]) == 2
    assert "ανοχή" in capsys.readouterr().err


def _leptes_trypes() -> Any:
    # Έγκυρο φτιαχτό σχήμα: δύο τρύπες που αγγίζονται σε μία γωνία, η μία λεπτή σαν λεπίδα. Μετά τα δύο buffer του
    # καθαρίσματος η GEOS το αφήνει να κόβει τον εαυτό του, και ο τριγωνισμός σταματά («convex corner»).
    m = 0.0031
    exo = [(-m, -m), (2.7431, -m), (2.7431, 0.8230999999999999), (-m, 0.8230999999999999)]
    trypes = [
        [(2.74, 0), (2.74, 0.82), (0, 0.82)],
        [(0.93472, 0.82136), (0.934719999999993, 0.82136), (0, 0.82)],
    ]
    return shapely.Polygon(exo, trypes)


def test_ekfylismeno_polygono_metrietai(monkeypatch: pytest.MonkeyPatch) -> None:
    p = _leptes_trypes()
    assert p.is_valid
    a = kouti(3, 1, 0.1)[:1]  # το τρίγωνο δίνει μόνο το επίπεδο· το περίγραμμα είναι το φτιαχτό
    monkeypatch.setattr(s, "_enoseis", lambda t, o, n: np.array([p if len(t) else shapely.Polygon()]))
    r = s._leipei(a, a[:0], s.ANOXI)
    # η μεγάλη τρύπα μένει τρύπα: απλή επιδιόρθωση του τελικού σχήματος τη γέμιζε, και το εμβαδό διπλασιαζόταν
    assert s._emvado(r).sum() == pytest.approx(p.area, abs=0.003)

    monkeypatch.setattr(s, "_plegma", lambda x: x)  # χωρίς τον κάναβο, το ίδιο σχήμα δεν μετριέται και το λέει
    with pytest.raises(s.DenMetrithike, match="εμβαδό"):
        s._leipei(a, a[:0], s.ANOXI)
    monkeypatch.setattr(s, "_paraleila", lambda x, d: shapely.buffer(x, d, join_style="mitre"))
    with pytest.raises(s.DenMetrithike, match="convex corner"):  # το αρχικό σφάλμα
        s._leipei(a, a[:0], s.ANOXI)


def test_perigramma_pou_kovei_ton_eafto_tou_den_metrietai() -> None:
    with pytest.raises(ValueError, match="κόβει τον εαυτό του"):
        s._plegma(np.array([shapely.Polygon([(0, 0), (1, 1), (1, 0), (0, 1)])]))


def test_enosi_plaision_pou_epikalyptontai_sxedon_se_idies_grammes() -> None:
    # Δύο φτιαχτά πλαίσια 1,5 × 2 μ., το ένα πάνω στο εσωτερικό χείλος του άλλου, με θόρυβο λίγων μικρών στις κορυφές.
    plaisia = [
        [(-8.802e-06, 6.72e-07), (1.500007667, -7.924e-06), (1.500006623, 1.999991218), (-6.692e-06, 2.000000072)],
        [
            (0.007802313, 0.007801533),
            (1.492208524, 0.007809214),
            (1.492204595, 1.992190458),
            (0.007804924, 1.992195724),
        ],
        [
            (0.007700463, 0.007700275),
            (1.492300563, 0.007699373),
            (1.492299328, 1.992300649),
            (0.007699996, 1.992300414),
        ],
        [
            (0.007769566, 0.007770876),
            (1.492229522, 0.007769136),
            (1.492229728, 1.992230745),
            (0.007769114, 1.992230717),
        ],
    ]
    t = []
    for e, m in (plaisia[:2], plaisia[2:]):
        for i, j in ((0, 1), (1, 2), (2, 3), (3, 0)):
            t += [[e[i], e[j], m[j]], [e[i], m[j], m[i]]]
    p = shapely.polygons(np.array(t))
    assert not shapely.is_valid(shapely.union_all(p))  # η αιτία: κέλυφος μέσα σε κέλυφος, χωρίς σφάλμα
    r = s._enosi(p)
    assert shapely.is_valid(r)
    # το δεύτερο πλαίσιο είναι όλο μέσα στο πρώτο, εκτός από λίγα μικρά
    assert shapely.area(r) == pytest.approx(1.5 * 2 - 1.4844 * 1.9844, abs=1e-4)


def test_paraleila_xoris_keno_kelyfos() -> None:
    # Δύο φτιαχτές λεπτές λωρίδες που σχεδόν αγγίζονται, με κορυφές ήδη πάνω στον κάναβο.
    a = [(-0.0011402, 0.003834), (-0.0017103, 0.0057511), (1.5308182, 0.4574505)]
    b = [
        (0.9652661, 0.2884437),
        (0.9652664, 0.2884438),
        (1.3828972, 0.412408),
        (9.3e-06, -3.13e-05),
        (0.8610949, 0.2576684),
    ]
    x = np.array([shapely.MultiPolygon([shapely.Polygon(a), shapely.Polygon(b)])])
    assert shapely.is_valid(x).all()
    me_kanavo = shapely.buffer(shapely.set_precision(x, s._KANAVOS), s.ANOXI, join_style="mitre")
    assert not shapely.is_valid(me_kanavo).any()  # η αιτία
    r = s._paraleila(s._plegma(x), s.ANOXI)
    assert shapely.is_valid(r).all()
    meri = shapely.buffer(shapely.get_parts(x), s.ANOXI, join_style="mitre")  # ανεξάρτητα: κάθε λωρίδα μόνη της
    assert shapely.area(r)[0] == pytest.approx(shapely.area(shapely.union_all(meri)), abs=1e-6)


def test_enosi_me_emvado_pou_den_ginetai(monkeypatch: pytest.MonkeyPatch) -> None:
    p = shapely.polygons(np.array([[(0, 0), (1, 0), (1, 1)], [(0, 0), (2, 0), (1, 1)]]))
    for lathos in (shapely.Polygon(), shapely.box(0, 0, 3, 3)):
        monkeypatch.setattr(shapely, "union_all", lambda *a, x=lathos, **k: x)
        with pytest.raises(ValueError, match="εμβαδό"):
            s._enosi(p)


def test_trigona_pou_xanoun_epifaneia_einai_lathos(monkeypatch: pytest.MonkeyPatch) -> None:
    pragmatiko = shapely.constrained_delaunay_triangles
    monkeypatch.setattr(
        shapely,
        "constrained_delaunay_triangles",
        lambda m: [shapely.GeometryCollection(x.geoms[1:]) for x in pragmatiko(m)],
    )
    with pytest.raises(s.DenMetrithike, match="τριγωνισμός"):
        s.simeio(kouti(8.1, 4, 0.2), kouti(8, 4, 0.2))


def test_to_paketo_synexizei_kai_dilonei_o_ti_den_metrithike(
    palio: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def xalasmeno(*_: Any) -> Any:
        raise shapely.errors.GEOSException("φτιαχτό σφάλμα")

    @contextlib.contextmanager
    def edo() -> Iterator[ThreadPoolExecutor]:  # στην ίδια διεργασία, αλλιώς η αλλαγή του τεστ δεν φτάνει ως εκεί
        with ThreadPoolExecutor(1) as x:
            yield x

    m = Montelo.apo(palio)
    g, kin = m["STATHERO"].GlobalId, m["KINEITAI"].GlobalId
    m["STATHERO"].Representation = m.f.create_entity(
        "IfcProductDefinitionShape", None, None, [m.sxima((1000, 1000, 800))]
    )
    t = np.eye(4)
    t[:3, 3] = (3000, 500, 0)
    ifcopenshell.api.geometry.edit_object_placement(m.f, product=m["KINEITAI"], matrix=t, is_si=False)
    neo, ap = m.grapse(tmp_path / "neo.ifc"), tmp_path / "apothiki"
    monkeypatch.setattr(s, "ergates", edo)
    monkeypatch.setattr(shapely, "constrained_delaunay_triangles", xalasmeno)
    ktirio = ["--ktirio", "A", str(palio), str(neo), "--apothiki", str(ap)]
    for ex in ("ex1", "ex2"):
        assert main(["paketo-allagon", str(tmp_path / ex), *ktirio]) == 0
        k = json.loads((tmp_path / ex / pa.ARXEIO).read_text(encoding="utf-8"))["ktiria"][0]
        assert [(x["gid"], x["onoma"], x["logos"]) for x in k["den_metrithikan"]] == [
            (g, "STATHERO", "τριγωνισμός: φτιαχτό σφάλμα")
        ]
        assert k["stoixeia"][g]["kat"] == "allaxe" and "geometria" in k["stoixeia"][g]["eidi"]
        assert k["stoixeia"][g]["simeio"] == s.OLO and k["stoixeia"][g]["sto_glb"]
        assert k["stoixeia"][kin]["simeio"] == s.OLO
        assert k["synopsi"]["olo_apo_orio"] == 0
        ekso = capsys.readouterr().out
        assert "δεν μετρήθηκε" in ekso and g in ekso and kin not in ekso
        shutil.rmtree(ap / "ktiria")  # τη δεύτερη φορά τα σημεία έρχονται από την αποθήκη, μαζί με τη δήλωση


def test_neo_xoris_trigona_dilonetai(palio: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    m = Montelo.apo(palio)
    g = m["STATHERO"].GlobalId
    m["STATHERO"].Representation = m.f.create_entity(
        "IfcProductDefinitionShape", None, None, [m.sxima((1000, 1000, 800))]
    )
    pragmatiko = s.plegmata_selidas
    monkeypatch.setattr(s, "plegmata_selidas", lambda *a: {k: v for k, v in pragmatiko(*a).items() if k != g})
    k, _ = _vgale(palio, m.grapse(tmp_path / "neo.ifc"))
    assert [x["gid"] for x in k["den_metrithikan"]] == [g]
    assert k["stoixeia"][g]["simeio"] == s.OLO
