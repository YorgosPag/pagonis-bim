"""ΛΙΜ-01 (#88, απόφαση Γιώργου 21/12/2026): σκεπαστοί εξώστες αυτόματα από τη γεωμετρία· πέργκολα = μερική κάλυψη."""

from __future__ import annotations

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
import numpy as np
import pytest

from pagonis_bim.limnasmata import Plagia, einai_pergola, epikyrosi, exagogi
from pagonis_bim.limnasmata.ouranos import anoixta_plagia, eleuthero_ypsos, plagio_klasma

Kouti = tuple[float, float, float, float, float, float]
_OPSEIS = [(3, 2, 1, 0), (5, 6, 7, 4), (1, 5, 4, 0), (2, 6, 5, 1), (3, 7, 6, 2), (0, 4, 7, 3)]


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def _trigona(k: Kouti) -> Any:
    v = np.asarray(_korifes(k))
    return np.asarray([v[[q[0], q[1], q[2]]] for q in _OPSEIS] + [v[[q[0], q[2], q[3]]] for q in _OPSEIS])


# Δωμάτιο 4 × 4 (τοίχοι ως 2,9 μ., οροφή 3,0–3,2) και εξώστης 4 × 2 βόρεια, σκεπασμένος από τον εξώστη του επάνω ορόφου.
DOMATIO: dict[str, tuple[str, Kouti]] = {
    "ΔΑΠΕΔΟ": ("IfcSlab", (0, 0, 0, 4, 4, 0.2)),
    "ΟΡΟΦΗ": ("IfcSlab", (-0.2, -0.2, 3.0, 4.2, 4.2, 3.2)),
    "ΤΟΙΧΟΣ_Δ": ("IfcWall", (-0.2, -0.2, 0.2, 0, 4.2, 2.9)),
    "ΤΟΙΧΟΣ_Α": ("IfcWall", (4, -0.2, 0.2, 4.2, 4.2, 2.9)),
    "ΤΟΙΧΟΣ_Ν": ("IfcWall", (0, -0.2, 0.2, 4, 0, 2.9)),
    "ΤΟΙΧΟΣ_Β": ("IfcWall", (0, 4, 0.2, 4, 4.2, 2.9)),
    "ΕΞΩΣΤΗΣ_ΚΑΤΩ": ("IfcSlab", (0, 4.2, 0, 4, 6.2, 0.2)),
    "ΕΞΩΣΤΗΣ_ΠΑΝΩ": ("IfcSlab", (0, 4.2, 3.0, 4, 6.2, 3.2)),
}


def _ifc(diadromi: Path, stoixeia: dict[str, tuple[str, Kouti]], onoma: str = "skepasta.ifc") -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="LIM")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for n, (klasi, k) in stoixeia.items():
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=n)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e)
        fa: list[Any] = [list(q) for q in _OPSEIS]
        rep = ifcopenshell.api.geometry.add_mesh_representation(f, context=soma, vertices=[_korifes(k)], faces=[fa])
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
    p = diadromi / onoma
    f.write(str(p))
    return p


def _empodia() -> dict[int, Any]:
    return {i: _trigona(k) for i, (_, k) in enumerate(DOMATIO.values())}


def test_anoixta_plagia_domatio_kleisto_exostis_anoixtos() -> None:
    simeia = np.asarray([[2.0, 2.0, 0.2], [2.0, 5.2, 0.2]])
    assert anoixta_plagia(_empodia(), simeia).tolist() == [False, True]
    # χωρίς τον βόρειο τοίχο το δωμάτιο ανοίγει προς τον εξώστη
    empodia = {i: _trigona(k) for i, (n, (_, k)) in enumerate(DOMATIO.items()) if n != "ΤΟΙΧΟΣ_Β"}
    assert anoixta_plagia(empodia, simeia).tolist() == [True, True]
    # η απόσταση είναι παράμετρος: ακτίνα 1 μ. δεν φτάνει στους τοίχους (2 μ. μακριά) ⇒ «ανοιχτό»
    assert anoixta_plagia(_empodia(), simeia, apostasi=1.0).tolist() == [True, True]
    assert anoixta_plagia({}, simeia).tolist() == [True, True]
    assert anoixta_plagia(_empodia(), np.zeros((0, 3))).tolist() == []
    with pytest.raises(ValueError):
        anoixta_plagia(_empodia(), simeia, apostasi=0)


def test_eleuthero_ypsos_kai_plagio_klasma() -> None:
    simeia = np.asarray([[2.0, 2.0, 0.2], [2.0, 5.2, 0.2], [-0.1, 2.0, 2.9], [9.0, 9.0, 0.0]])
    yps = eleuthero_ypsos(_empodia(), simeia)
    assert np.allclose(yps[:3], [2.8, 2.8, 0.1]) and np.isinf(yps[3])
    tri = np.concatenate([_trigona((0, 4.2, 0, 4, 6.2, 0.2))[[1, 7]], _trigona((-0.2, -0.2, 0.2, 0, 4.2, 2.9))[[1, 7]]])
    # πάνω όψη του εξώστη: ανοιχτή· κορυφή τοίχου 0,1 μ. κάτω από την οροφή: η ακτίνα θα περνούσε πάνω από αυτήν
    assert plagio_klasma(_empodia(), tri).tolist() == [1.0, 1.0, 0.0, 0.0]
    assert plagio_klasma(_empodia(), np.zeros((0, 3, 3))).tolist() == []


def test_skepastos_exostis_elegxetai(tmp_path: Path) -> None:
    d = exagogi(_ifc(tmp_path, DOMATIO)).dedomena
    assert epikyrosi(d) == [] and d["ekdosi_sxhmatos"] == 4
    sk = {x["onoma"]: x for x in d["skiasi"]}
    assert "ΔΑΠΕΔΟ" not in sk and "ΤΟΙΧΟΣ_Β" not in sk  # κλειστό δωμάτιο, κορυφές τοίχων κάτω από την οροφή
    ex = sk["ΕΞΩΣΤΗΣ_ΚΑΤΩ"]
    assert ex["vrexomeno_m2"] == 0.0 and ex["plagia_m2"] == 8.0 and ex["trigona_plagia"] == 2
    klisi = {e["onoma"] for e in d["evrimata"] if e["eidos"] == "klisi"}
    assert {"ΕΞΩΣΤΗΣ_ΚΑΤΩ", "ΕΞΩΣΤΗΣ_ΠΑΝΩ", "ΟΡΟΦΗ"} <= klisi and "ΔΑΠΕΔΟ" not in klisi
    assert any(a.startswith("LIM-SKEPASTA: 1 στοιχεία") for a in d["anafores"])
    par = d["parametroi"]
    assert par["plagia"] is True and par["plagia_ypsos_m"] == 1.2 and par["plagia_apostasi_m"] == 20.0
    assert "21/12/2026" in par["pigi_plagias"]
    # χωρίς πλάγια βροχή: ο σκεπασμένος εξώστης δεν ελέγχεται (όπως πριν το #88)
    d2 = exagogi(_ifc(tmp_path, DOMATIO), plagia=Plagia(energo=False)).dedomena
    assert "ΕΞΩΣΤΗΣ_ΚΑΤΩ" not in {x["onoma"] for x in d2["skiasi"]} and d2["parametroi"]["plagia"] is False
    p = _ifc(tmp_path, DOMATIO)
    assert exagogi(p).periexomeno == exagogi(p).periexomeno
    with pytest.raises(ValueError):
        exagogi(p, plagia=Plagia(apostasi_m=0))


def test_pergola_den_skepazei(tmp_path: Path) -> None:
    stoixeia: dict[str, tuple[str, Kouti]] = {
        "ΒΕΡΑΝΤΑ": ("IfcSlab", (0, 0, 0, 3, 3, 0.2)),
        "Πέργκολα ξύλινη": ("IfcBuildingElementProxy", (0, 0, 2.6, 3, 3, 2.7)),
        "ΔΩΜΑ": ("IfcSlab", (10, 0, 0, 13, 3, 0.2)),
        "ΣΤΕΓΑΣΤΡΟ": ("IfcSlab", (10, 0, 2.6, 13, 3, 2.7)),
    }
    d = exagogi(_ifc(tmp_path, stoixeia)).dedomena
    sk = {x["onoma"]: x for x in d["skiasi"]}
    assert sk["ΒΕΡΑΝΤΑ"]["vrexomeno_m2"] == 9.0 and sk["ΒΕΡΑΝΤΑ"]["plagia_m2"] == 0.0
    # κάτω από στέγαστρο: βρέχεται μόνο πλάγια
    assert sk["ΔΩΜΑ"]["vrexomeno_m2"] == 0.0 and sk["ΔΩΜΑ"]["plagia_m2"] == 9.0
    assert any(a.startswith("LIM-PERGOLA: 1 στοιχεία") for a in d["anafores"])
    # η λέξη είναι παράμετρος: χωρίς «ΠΕΡΓΚΟΛ» η πέργκολα σκεπάζει όπως κάθε πλάκα
    d2 = exagogi(_ifc(tmp_path, stoixeia), plagia=Plagia(pergola_lexeis=("ΚΙΟΣΚΙ",))).dedomena
    assert {x["onoma"]: x for x in d2["skiasi"]}["ΒΕΡΑΝΤΑ"]["vrexomeno_m2"] == 0.0
    assert d2["parametroi"]["pergola_lexeis"] == ["ΚΙΟΣΚΙ"]


def test_einai_pergola() -> None:
    f = ifcopenshell.file(schema="IFC4X3")
    e = f.createIfcBuildingElementProxy(ifcopenshell.guid.new(), None, "Πέργκολα")
    assert einai_pergola(e)
    e2 = f.createIfcMember(ifcopenshell.guid.new(), None, "ΔΟΚΟΣ", None, "PERGOLA_BEAM")
    assert einai_pergola(e2) and not einai_pergola(e2, ("ΚΙΟΣΚΙ",)) and not einai_pergola(e2, ("  ",))
    assert not einai_pergola(f.createIfcSlab(ifcopenshell.guid.new(), None, "ΕΞΩΣΤΗΣ"))


def test_cli_plagia(tmp_path: Path) -> None:
    from pagonis_bim.cli import main

    p = _ifc(tmp_path, DOMATIO)
    args = ["--xoris-plagia", "--plagia-ypsos", "1.5", "--plagia-apostasi", "30", "--pergola", "ΚΙΟΣΚΙ"]
    args += ["--plagia-kateythynseis", "4", "--plagia-vima", "0.25"]
    assert main(["limnasmata", str(p), str(tmp_path / "a"), *args]) == 0
    par = json.loads((tmp_path / "a" / "limnasmata.json").read_text(encoding="utf-8"))["parametroi"]
    assert (par["plagia"], par["plagia_ypsos_m"], par["plagia_apostasi_m"]) == (False, 1.5, 30.0)
    assert (par["plagia_kateythynseis"], par["plagia_vima_m"]) == (4, 0.25)
    assert par["pergola_lexeis"] == ["ΚΙΟΣΚΙ"]
    assert main(["limnasmata", str(p), str(tmp_path / "b"), "--plagia-apostasi", "0"]) == 2


def _ktirio(orofoi: int = 10, ana_pleura: int = 20) -> tuple[dict[int, Any], Any]:
    """Συνθετικό κτίριο: `orofoi` πλάκες και σε κάθε όροφο πλέγμα από τοίχους 0,2 μ. ανά 3 μ. (~100.000 τρίγωνα)."""
    kouties: list[Kouti] = []
    for o in range(orofoi):
        z = 3.2 * o
        kouties.append((0, 0, z, 3.0 * ana_pleura, 3.0 * ana_pleura, z + 0.2))
        for i in range(ana_pleura):
            for j in range(ana_pleura):
                x, y = 3.0 * i, 3.0 * j
                kouties.append((x, y, z + 0.2, x + 2.0, y + 0.2, z + 3.0))  # ανοίγματα 1 μ. ανάμεσα
                kouties.append((x, y + 0.2, z + 0.2, x + 0.2, y + 2.0, z + 3.0))
    empodia = {i: _trigona(k) for i, k in enumerate(kouties)}
    rng = np.random.default_rng(88)
    simeia = np.column_stack(
        [
            rng.uniform(0, 3.0 * ana_pleura, 2500),
            rng.uniform(0, 3.0 * ana_pleura, 2500),
            3.2 * rng.integers(0, orofoi, 2500) + 0.2,
        ]
    )
    return empodia, simeia


def test_anoixta_plagia_klimaka_ktiriou_fragmena_zeygi(monkeypatch: pytest.MonkeyPatch) -> None:
    """#362: σε πλέγμα κλίμακας κτιρίου (~100.000 τρίγωνα, 2.500 σημεία) ο έλεγχος δεν περνά ποτέ πάνω από
    `megista_zeygi` ζεύγη τη φορά, και το αποτέλεσμα δεν αλλάζει με τη ζώνη ύψους ή το όριο."""
    import pagonis_bim.limnasmata.ouranos as ou

    empodia, simeia = _ktirio()
    assert 90_000 < sum(len(t) for t in empodia.values()) < 110_000
    megethi: list[int] = []
    pragmatiko = ou._xtypimata

    def metra(o: Any, d: Any, tri: Any, mikos: float) -> Any:
        megethi.append(len(o))
        return pragmatiko(o, d, tri, mikos)

    monkeypatch.setattr(ou, "_xtypimata", metra)
    orio = 50_000
    ap = ou.anoixta_plagia(empodia, simeia, megista_zeygi=orio)
    assert megethi and max(megethi) <= orio
    assert 0 < ap.sum() < len(ap)  # και ανοιχτά (εξωτερικά) και κλειστά σημεία
    monkeypatch.setattr(ou, "_xtypimata", pragmatiko)
    assert (ap == ou.anoixta_plagia(empodia, simeia, zoni=3.0)).all()  # άλλη ζώνη, άλλο όριο ζευγών


def test_empodia_mia_fora_kai_fragmeno_proto_erotima(monkeypatch: pytest.MonkeyPatch) -> None:
    """Παρατηρήσεις ΔΕΚΤΟ του #362: (α) με έτοιμα `Empodia` τα δέντρα χτίζονται μία φορά, όχι ανά στοιχείο·
    (β) και το πρώτο ερώτημα κάθε ζώνης μένει φραγμένο (ακατέργαστα ζεύγη του δέντρου πριν από τη συγχώνευση)."""
    import shapely

    import pagonis_bim.limnasmata.ouranos as ou

    empodia, simeia = _ktirio(orofoi=3, ana_pleura=10)
    simeia = simeia[:600]
    xtisimata: list[int] = []
    erotimata: list[int] = []

    class Metritis(shapely.STRtree):  # type: ignore[misc]
        def __init__(self, geoms: Any, *args: Any, **kw: Any) -> None:
            xtisimata.append(len(geoms))
            super().__init__(geoms, *args, **kw)

        def query(self, *args: Any, **kw: Any) -> Any:
            ap = super().query(*args, **kw)
            if np.ndim(ap) == 2:
                erotimata.append(ap.shape[1])
            return ap

    monkeypatch.setattr(ou.shapely, "STRtree", Metritis)
    orio = 2_000
    em = ou.etoimasia(empodia)
    anafora = ou.anoixta_plagia(em, simeia, megista_zeygi=orio)
    assert max(erotimata) <= 4 * orio  # χωρίς το φράγμα: όλες οι ακτίνες της ζώνης μαζί
    tri = np.concatenate([_trigona((3.0 * i + 2.1, 0.5, 0.2, 3.0 * i + 2.9, 1.5, 0.2))[[1, 7]] for i in range(5)])
    proto = ou.plagio_klasma(em, tri)
    meta = len(xtisimata)
    # όπως το _ouranos: ένα στοιχείο τη φορά, ίδια εμπόδια ⇒ κανένα νέο δέντρο
    assert (ou.plagio_klasma(em, tri) == proto).all()
    assert (ou.anoixta_plagia(em, simeia, megista_zeygi=orio) == anafora).all()
    assert len(xtisimata) == meta
    assert (proto == ou.plagio_klasma(empodia, tri)).all()  # ίδιο αποτέλεσμα και χωρίς έτοιμα εμπόδια
    assert ou.etoimasia(em) is em


def test_anoixta_plagia_lathos_oria() -> None:
    simeia = np.asarray([[2.0, 2.0, 0.2]])
    with pytest.raises(ValueError):
        anoixta_plagia(_empodia(), simeia, megista_zeygi=0)
    with pytest.raises(ValueError):
        anoixta_plagia(_empodia(), simeia, zoni=0)
    # η ζώνη δεν αλλάζει το αποτέλεσμα ούτε στο μικρό δωμάτιο
    dyo = np.asarray([[2.0, 2.0, 0.2], [2.0, 5.2, 0.2]])
    assert anoixta_plagia(_empodia(), dyo, zoni=0.01, megista_zeygi=1).tolist() == [False, True]
