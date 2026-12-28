"""ΕΚΔ-02: τι ακριβώς άλλαξε και απλό κείμενο ανά όροφο (συνθετικά μοντέλα, δύο διαφορετικά κτίρια)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.sygkrisi import ARXEIO_KEIMENOU, exagogi, keimeno
from test_symfiliosi import Kouti, Mont, _korifes


def _ktirio_a(p: Path) -> Path:
    m = Mont([("00", 0.0), ("01", 3.0)])
    m.stoixeio("IfcWall", "Τ-01", "01", [(0, 0, 3, 10, 0.25, 5.8)])
    m.stoixeio("IfcWall", "Τ-02", "01", [(0, 4, 3, 5, 4.2, 5.8)])
    m.stoixeio("IfcColumn", "Κ-01", "00", [(1, 1, 0, 1.4, 1.4, 3)])
    p1 = m.stoixeio("IfcMember", "Φύλλο", "01", [(1, 0, 4, 2, 0.1, 5)])
    k = m.stoixeio("IfcWindow", "Π-01", "01", [(1, 0, 4, 2, 0.1, 5)])
    ifcopenshell.api.aggregate.assign_object(m.f, products=[p1], relating_object=k)
    return m.grapse(p)


def _ktirio_b(p: Path) -> Path:
    m = Mont([("ΙΣ", -2.5), ("ΟΡ-A", 0.4)])
    for i in range(3):
        m.stoixeio("IfcSlab", f"P{i}", "ΟΡ-A", [(0, 6 * i, 0.2, 6, 6 * i + 5, 0.4)])
    return m.grapse(p)


def _me(f: Any, onoma: str) -> Any:
    return next(e for e in f.by_type("IfcElement") if e.Name == onoma)


def _sygkrine(palio: Path, allagi: Callable[[Any], None]) -> tuple[dict[str, Any], str]:
    f = ifcopenshell.open(str(palio))
    allagi(f)
    neo = palio.with_name("NEO.ifc")
    f.write(str(neo))
    d = exagogi(palio, neo, 1).dedomena
    return d, keimeno(d)


def _sxima(e: Any, k: Kouti) -> None:
    e.Representation.Representations[0].Items[0].Coordinates.CoordList = _korifes(k)


def _al(d: dict[str, Any], onoma: str) -> dict[str, tuple[Any, Any]]:
    s = next(s for s in d["stoixeia"] if s["onoma"] == onoma)
    return {a["pedio"]: (a["prin"], a["meta"]) for a in s["allages"]}


def test_metakinisi_diastaseis_idiotites_yliko(tmp_path: Path) -> None:
    def allagi(f: Any) -> None:
        t = _me(f, "Τ-01")
        _sxima(t, (0, 0, 3, 10, 0.2, 5.8))
        ps = ifcopenshell.api.pset.add_pset(f, product=t, name="Pset_WallCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"FireRating": "REI 90", "LoadBearing": True})
        ifcopenshell.api.material.assign_material(
            f, products=[t], material=ifcopenshell.api.material.add_material(f, name="Τούβλο")
        )
        m = np.eye(4)
        m[:2, 3] = (0.15, -0.5)
        ifcopenshell.api.geometry.edit_object_placement(f, product=_me(f, "Τ-02"), matrix=m, is_si=True)

    d, t = _sygkrine(_ktirio_a(tmp_path / "a.ifc"), allagi)
    a = _al(d, "Τ-01")
    assert a["diastaseis"] == ([10.0, 0.25, 2.8], [10.0, 0.2, 2.8]) and a["ogkos"] == (7.0, 5.6)
    assert a["Pset_WallCommon.FireRating"] == (None, "REI 90") and a["ylika"] == ([], ["Τούβλο"])
    assert _al(d, "Τ-02") == {"metakinisi": (None, [0.15, -0.5, 0.0])}
    assert "Όροφος 01\n  Άλλαξαν (2)" in t and "Όροφος 00" not in t
    assert "IfcWall «Τ-02»: μετακινήθηκε x +0,15, y −0,5 m" in t
    assert "διαστάσεις 10 × 0,25 × 2,8 → 10 × 0,2 × 2,8 m · όγκος 7 → 5,6 m³ · υλικά κενό → Τούβλο" in t
    assert "Pset_WallCommon.LoadBearing κενό → ναι" in t


def test_allos_trigonismos_den_einai_allagi_sximatos(tmp_path: Path) -> None:
    def allagi(f: Any) -> None:
        s = _me(f, "Τ-01").Representation.Representations[0].Items[0]
        tr = list(s.CoordIndex)
        assert tr[:2] == [(1, 3, 2), (1, 4, 3)]
        s.CoordIndex = [(1, 4, 2), (2, 4, 3), *tr[2:]]  # η άλλη διαγώνιος της κάτω όψης

    d, t = _sygkrine(_ktirio_a(tmp_path / "a.ifc"), allagi)
    [s] = d["stoixeia"]
    assert s["eidi_allagis"] == ["geometria"] and s["idio_perigramma"] is True and s["allages"] == []
    assert "άλλαξε μόνο ο τρόπος που είναι γραμμένο" in t


def test_posotites_me_kai_xoris_allagi_sximatos(tmp_path: Path) -> None:
    def allagi(f: Any) -> None:
        for onoma in ("Τ-01", "Τ-02"):
            q = ifcopenshell.api.pset.add_qto(f, product=_me(f, onoma), name="Qto_WallBaseQuantities")
            ifcopenshell.api.pset.edit_qto(f, qto=q, properties={"Width": 0.2})
        _sxima(_me(f, "Τ-01"), (0, 0, 3, 10, 0.2, 5.8))

    d, t = _sygkrine(_ktirio_a(tmp_path / "a.ifc"), allagi)
    assert "Qto_WallBaseQuantities.Width" in _al(d, "Τ-01")
    assert "«Τ-01»: διαστάσεις 10 × 0,25 × 2,8 → 10 × 0,2 × 2,8 m · όγκος 7 → 5,6 m³ · και οι ποσότητές του\n" in t
    assert "«Τ-02»: Qto_WallBaseQuantities.Width κενό → 0,2" in t


def test_allagi_ogkou_me_idies_diastaseis(tmp_path: Path) -> None:
    def allagi(f: Any) -> None:
        s = _me(f, "Κ-01").Representation.Representations[0].Items[0].Coordinates
        s.CoordList = [(x + (0.1 if z > 0 and x < 1.2 else 0), y, z) for x, y, z in s.CoordList]

    d, t = _sygkrine(_ktirio_a(tmp_path / "a.ifc"), allagi)
    [s] = d["stoixeia"]
    assert s["idio_perigramma"] is False and set(_al(d, "Κ-01")) == {"ogkos"}
    assert "IfcColumn «Κ-01»: όγκος 0,48 → 0,42 m³" in t


def test_nea_svismena_orofos_kai_onoma(tmp_path: Path) -> None:
    def allagi(f: Any) -> None:
        o = {x.Name: x for x in f.by_type("IfcBuildingStorey")}
        ifcopenshell.api.root.remove_product(f, product=_me(f, "P0"))
        ifcopenshell.api.spatial.assign_container(f, products=[_me(f, "P1")], relating_structure=o["ΙΣ"])
        _me(f, "P2").Name = "P2 νέα"
        n = ifcopenshell.api.root.create_entity(f, ifc_class="IfcColumn")
        ifcopenshell.api.spatial.assign_container(f, products=[n], relating_structure=o["ΟΡ-A"])

    d, t = _sygkrine(_ktirio_b(tmp_path / "b.ifc"), allagi)
    assert d["orofoi"] == ["ΙΣ", "ΟΡ-A"]
    assert _al(d, "P1") == {"orofos": ("ΟΡ-A", "ΙΣ")} and _al(d, "P2 νέα") == {"Name": ("P2", "P2 νέα")}
    assert t.index("Όροφος ΙΣ") < t.index("Όροφος ΟΡ-A") < t.index("Νέα (1)") < t.index("Σβήστηκαν (1)")
    assert "IfcSlab «P1»: όροφος ΟΡ-A → ΙΣ" in t and "    IfcSlab «P0»\n" in t


def test_layer_kai_idies_allages_mazi(tmp_path: Path) -> None:
    def allagi(f: Any) -> None:
        an = [e.Representation.Representations[0] for e in f.by_type("IfcSlab")]
        f.create_entity("IfcPresentationLayerAssignment", Name="Α-ΠΛΑΚΕΣ", AssignedItems=an)

    d, t = _sygkrine(_ktirio_b(tmp_path / "b.ifc"), allagi)
    assert {tuple(s["eidi_allagis"]) for s in d["stoixeia"]} == {("layer",)}
    assert "IfcSlab «P0», «P1», «P2» (3): layer κενό → Α-ΠΛΑΚΕΣ" in t


def test_meri_kato_apo_ton_gonea(tmp_path: Path) -> None:
    palio = _ktirio_a(tmp_path / "a.ifc")
    d, t = _sygkrine(palio, lambda f: _sxima(_me(f, "Φύλλο"), (1, 0, 4, 2, 0.05, 5)))
    [s] = d["stoixeia"]
    assert (s["onoma"], s["goneas_onoma"]) == ("Φύλλο", "Π-01")
    assert "Άλλαξαν μόνο μέρη τους (1)\n    «Π-01»: άλλαξαν 1" in t

    def svise(f: Any) -> None:
        for o in ("Φύλλο", "Π-01"):
            ifcopenshell.api.root.remove_product(f, product=_me(f, o))

    _, t = _sygkrine(palio, svise)
    assert "Σβήστηκαν (1)\n    IfcWindow «Π-01»: με 1 μέρη" in t


def test_entoli_grafei_keimeno(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a = _ktirio_b(tmp_path / "b.ifc")
    assert main(["sygkrisi", str(a), str(a), str(tmp_path / "x"), "--nimata", "1"]) == 0
    t = (tmp_path / "x" / ARXEIO_KEIMENOU).read_text(encoding="utf-8")
    assert "Νέα 0 · άλλαξαν 0 · σβήστηκαν 0 · ίδια 3" in t and "Όροφος" not in t
    assert "  από: b.ifc (sha256 " in t
    assert ARXEIO_KEIMENOU in capsys.readouterr().out


def _me_opi(k: Kouti, o: tuple[float, float, float, float]) -> tuple[list[Any], list[Any]]:
    """Κουτί με ορθογώνια διαμπερή οπή: (κορυφές, τρίγωνα από το 1)."""
    x0, y0, z0, x1, y1, z1 = k
    a, b, c, d = o
    kato = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (a, b), (c, b), (c, d), (a, d)]
    v = [(x, y, z) for z in (z0, z1) for x, y in kato]
    t = []
    for i in range(4):
        j = (i + 1) % 4
        t += [(i, i + 4, j), (j, i + 4, j + 4), (i + 8, j + 8, i + 12), (j + 8, j + 12, i + 12)]
        t += [(i, j, i + 8), (j, j + 8, i + 8), (i + 4, i + 12, j + 4), (j + 4, i + 12, j + 12)]
    return v, [tuple(x + 1 for x in q) for q in t]


PLAKA: Kouti = (0, 0, 0, 20, 10, 0.2)
Opi = tuple[float, float, float, float]


def _plaka_me(tmp_path: Path, timi: str, opi: Opi | None) -> tuple[dict[str, Any], str]:
    """Πλάκα 200 τ.μ. όπου γράφτηκε «Οπή_σωλήνα» και, αν δίνεται, κόπηκε και στο σχήμα."""
    m = Mont([("Α", 0.0)])
    m.stoixeio("IfcSlab", "Π", "Α", [PLAKA])

    def allagi(f: Any) -> None:
        e = _me(f, "Π")
        s = e.Representation.Representations[0].Items[0]
        if opi:
            s.Coordinates.CoordList, s.CoordIndex = _me_opi(PLAKA, opi)
        ps = ifcopenshell.api.pset.add_pset(f, product=e, name="DOK_Σημειώσεις")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"Οπή_σωλήνα": timi, "Οπλισμός": "Ø8"})

    d, t = _sygkrine(m.grapse(tmp_path / "a.ifc"), allagi)
    return d["stoixeia"][0], "\n".join(x.strip() for x in t.splitlines() if "ΠΡΟΣΟΧΗ" in x)


def test_mikri_opi_se_megali_plaka_einai_allagi_sximatos(tmp_path: Path) -> None:
    """Οπή 10 × 10 εκ. αλλάζει τον όγκο κατά 0,005 %: δεν περνά για «ίδιο σχήμα», και βρίσκεται στη θέση της."""
    s, prosoxi = _plaka_me(tmp_path, "Ø10 στο x 3,05, y 3,05 (νερό)", (3, 3, 3.1, 3.1))
    assert s["idio_perigramma"] is False and s["opes"][0]["katastasi"] == "kommeni" and prosoxi == ""
    assert [(a["prin"], a["meta"]) for a in s["allages"] if a["pedio"] == "ogkos"] == [(40.0, 39.998)]


@pytest.mark.parametrize(
    ("timi", "opi", "katastasi", "minima"),
    [
        ("x 3,05, y 3,05", None, "den_kopike", "δεν κόπηκε στο σχήμα, στη θέση που γράφει"),
        ("x 8.0, y 3.05", (3, 3, 3.1, 3.1), "den_kopike", "δεν κόπηκε στο σχήμα, στη θέση που γράφει"),
        ("x 3,05, y 3,05 και x 8, y 5", (3, 3, 3.1, 3.1), "den_kopike", "δεν κόπηκε"),
        ("Ø10", None, "xoris_thesi", "δεν επιβεβαιώθηκε, η ιδιότητα δεν γράφει θέση"),
        ("Ø10", (3, 3, 3.1, 3.1), "xoris_thesi", "δεν επιβεβαιώθηκε, η ιδιότητα δεν γράφει θέση"),
        ("x −305, y 305", (3, 3, 3.1, 3.1), "den_epivevaiothike", "δεν επιβεβαιώθηκε στη θέση που γράφει"),
    ],
)
def test_prosoxi_mono_apo_elegxo_sti_thesi(
    tmp_path: Path, timi: str, opi: Opi | None, katastasi: str, minima: str
) -> None:
    s, prosoxi = _plaka_me(tmp_path, timi, opi)
    assert s["opes"] == [{"pedio": "DOK_Σημειώσεις.Οπή_σωλήνα", "katastasi": katastasi}]
    assert prosoxi.startswith("ΠΡΟΣΟΧΗ IfcSlab «Π»: «Οπή_σωλήνα», η οπή ") and minima in prosoxi


def test_nea_simeia_tou_trigonismou_den_einai_allagi_sximatos(tmp_path: Path) -> None:
    """Σημείο στη μέση όψης και σημείο πάνω σε ακμή: περισσότερα τρίγωνα και κορυφές, ίδιο σχήμα."""

    def allagi(f: Any) -> None:
        s = _me(f, "Τ-01").Representation.Representations[0].Items[0]
        v, tr = [list(x) for x in s.Coordinates.CoordList], [tuple(x) for x in s.CoordIndex]
        a, b, c = tr[0]
        v.append([sum(v[i - 1][k] for i in tr[0]) / 3 for k in range(3)])
        tr[:1] = [(a, b, len(v)), (b, c, len(v)), (c, a, len(v))]
        a, b = tr[-1][:2]
        v.append([(v[a - 1][k] + v[b - 1][k]) / 2 for k in range(3)])
        nea = []
        for t in tr:
            if {a, b} <= set(t):
                nea += [tuple(len(v) if i == x else i for i in t) for x in (a, b)]
            else:
                nea.append(t)
        s.Coordinates.CoordList, s.CoordIndex = v, nea

    d, t = _sygkrine(_ktirio_a(tmp_path / "a.ifc"), allagi)
    [s] = d["stoixeia"]
    assert s["eidi_allagis"] == ["geometria"] and s["idio_perigramma"] is True and s["allages"] == []
    assert "άλλαξε μόνο ο τρόπος που είναι γραμμένο" in t
