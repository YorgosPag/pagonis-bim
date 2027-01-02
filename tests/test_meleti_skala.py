"""ADR-0010: η εσωτερική σκάλα της μεζονέτας στη μελέτη κάθε επιπέδου (μόνο συνθετικό IFC στο tmp_path)."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.feature
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.util.element
import pytest
from shapely.affinity import rotate
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from pagonis_bim.meleti import elegxoi, topothetisi
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti import skala as sk
from pagonis_bim.meleti.paragogi import diavase, ektelese, elegxos_symvolaiou, parametroi
from test_domatia import _xoros
from test_meleti_akiniton import _pset
from test_symfiliosi import Mont

ME, GEITONAS, MONO = "A-ME-1.01", "A-ME-1.02", "A-DI-1.03"
ALLAGES = {"plaisio": {"x0": 0.0, "y0": 0.0, "ana_metro": 100.0}}
Z = {"01": 3.0, "02": 6.0}
RIXTIA = 17  # 16 σκαλιά και το πάνω δάπεδο
Kouti = tuple[float, float, float, float]
# η σκάλα της μεζονέτας (x0, y0, πλάτος, πάτημα), ανεβαίνει προς +x κατά μήκος του βόρειου τοίχου
SKALA = (1.0, 5.1, 0.9, 0.25)
MEROS = "IfcBuildingElementPart"
SOLINAS = {"ΟΠΗ_ΣΩΛΗΝΑ": (1.1, 5.2, 1.2, 5.3)}
ANOIGMATA = {"ΚΕΝΟ": (2.0, 5.1, 5.0, 6.0), **SOLINAS}


def _pano_stin_skala(p: list[list[float]], s: dict[str, Any], me_platyskalo: bool = True) -> float:
    """Εμβαδόν (εκ.²) του ``p`` πάνω στη σκάλα και στο πλατύσκαλό της."""
    zones = [Polygon(q) for q in s["perigramma"]]
    if me_platyskalo:
        zones.append(Polygon(s["platyskalo"]))
    return float(Polygon(p).intersection(unary_union(zones)).area)


def _skala(
    m: Mont, onoma: str, x0: float, y0: float, platos: float, patima: float, z0: float = 3.0, meros: str = MEROS
) -> Any:
    """IfcStair χωρίς γεωμετρία → IfcElementAssembly → σκαλιά (δύο βάθη) και μία επένδυση ανά σκαλί."""
    f = m.f
    e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcStair", name=onoma)
    ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=m.orofoi["01"])
    omada = ifcopenshell.api.root.create_entity(f, ifc_class="IfcElementAssembly", name=f"{onoma}_ΟΜΑΔΑ")
    ifcopenshell.api.aggregate.assign_object(f, products=[omada], relating_object=e)
    y = 3.0 / RIXTIA
    meri = []
    for i in range(1, RIXTIA):
        x = x0 + (i - 1) * patima
        meri.append(
            m.stoixeio(
                meros,
                f"{onoma}_{i}",
                "01",
                [(x, y0, z0 + (i - 1) * y, x + patima, y0 + platos, z0 + i * y)],
            )
        )
        meri.append(
            m.stoixeio(
                "IfcCovering",
                f"{onoma}_Ε{i}",
                "01",
                [(x, y0, z0 + i * y, x + patima, y0 + platos, z0 + i * y + 0.03)],
            )
        )
    ifcopenshell.api.aggregate.assign_object(f, products=meri, relating_object=omada)
    return e


def _epipedo(m: Mont, kod: str, orofos: str, k: Kouti, domatia: dict[str, tuple[str, Kouti]]) -> None:
    x0, y0, x1, y1 = k
    z = Z[orofos]
    e = _xoros(m, kod, orofos, (x0, y0, z, x1, y1, z + 2.7))
    _pset(m, e, "PGH_Χώρος_ακινήτου", {"Κωδικός_ακινήτου": kod})
    for onoma, (kat, (a, b, c, d)) in domatia.items():
        r = _xoros(m, f"{kod}-{onoma}", orofos, (a, b, z, c, d, z + 2.7), "ΔΩΜΑΤΙΟ")
        r.LongName = onoma
        _pset(m, r, "Pset_SpaceCommon", {"Category": kat})
        _pset(m, r, "PGH_Δωμάτιο", {"Κωδικός_ακινήτου": kod})
    for i, t in enumerate(
        ((x0, y0 - 0.25, x1, y0), (x0, y1, x1, y1 + 0.25), (x0 - 0.25, y0, x0, y1), (x1, y0, x1 + 0.25, y1))
    ):
        m.stoixeio("IfcWall", f"Τ{kod}{orofos}{i}", orofos, [(t[0], t[1], z, t[2], t[3], z + 3)])


def _montelo(
    *,
    skala: bool = True,
    anoigmata: dict[str, Kouti] | None = None,
    eisodos: str | None = "01",
    skala_geitona: bool = False,
    akyra: tuple[str, ...] = (),
    plakes: tuple[Kouti, ...] = ((0.0, 0.0, 17.0, 6.0),),
    saloni: float = 8.0,
    meros: str = MEROS,
) -> Mont:
    """Μεζονέτα 8 × 6 μ. (κάτω χολ + υπνοδωμάτιο, πάνω ένα σαλόνι – κουζίνα), γειτονική μεζονέτα και ένα μονώροφο."""
    m = Mont([("01", 3.0), ("02", 6.0), ("03", 9.0)])
    for kod, dx in ((ME, 0.0), (GEITONAS, 9.0)):
        k = (dx, 0.0, dx + 8, 6.0)
        _epipedo(m, kod, "01", k, {"ΧΟΛ": ("ΚΥΚΛΟΦΟΡΙΑ", k)})
        _epipedo(m, kod, "02", k, {"ΣΑΛΟΝΙ": ("ΚΟΥΖΙΝΑ", (dx, 0.0, dx + saloni, 6.0))})
        m.stoixeio("IfcDoor", f"ΜΠΑΛΚΟΝΟΠΟΡΤΑ_{kod}_1", "01", [(dx + 2, -0.2, 3.0, dx + 3, -0.05, 5.2)])
        m.stoixeio("IfcDoor", f"ΜΠΑΛΚΟΝΟΠΟΡΤΑ_{kod}_2", "02", [(dx + 2, -0.2, 6.0, dx + 3, -0.05, 8.2)])
    k = (18.0, 0.0, 24.0, 6.0)
    _epipedo(m, MONO, "01", k, {"ΣΑΛΟΝΙ": ("ΚΟΥΖΙΝΑ", k)})
    m.stoixeio("IfcDoor", f"ΕΞΩΠΟΡΤΑ_{MONO}", "01", [(19, -0.2, 3.0, 20, -0.05, 5.2)])
    if eisodos is not None:
        z = Z[eisodos]
        m.stoixeio("IfcDoor", f"ΕΞΩΠΟΡΤΑ_{ME}", eisodos, [(5, -0.2, z, 6, -0.05, z + 2.2)])
    plaka = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_02", "02", [(a, b, 5.8, c, d, 6.0) for a, b, c, d in plakes])
    if skala:
        _skala(m, "ΚΑΤΙ_ΧΩΡΙΣ_ΣΗΜΑΣΙΑ", *SKALA, meros=meros)
    if skala_geitona:
        _skala(m, "ΣΚΑΛΑ_ΓΕΙΤΟΝΑ", SKALA[0] + 9.0, *SKALA[1:])
    for onoma, (x0, y0, x1, y1) in (anoigmata or {}).items():
        o = m.stoixeio("IfcOpeningElement", onoma, "02", [(x0, y0, 5.7, x1, y1, 6.1)])
        if onoma in akyra:
            o.Representation.Representations[0].Items[0].CoordIndex = [(1, 1, 1)]
        ifcopenshell.api.feature.add_feature(m.f, feature=o, element=plaka)
    return m


def _trexe(m: Mont, fakelos: Path) -> dict[str, dict[str, Any]]:
    fakelos.mkdir(parents=True, exist_ok=True)
    ifc = m.grapse(fakelos / "m.ifc")
    ektelese(ifc, fakelos / "ex", par=parametroi(ALLAGES), nimata=1, kanones=kn.diavase(None))
    return {k: json.loads((fakelos / "ex" / f"{k}.json").read_text("utf-8")) for k in (ME, GEITONAS, MONO)}


@pytest.fixture(scope="module")
def vasiko(tmp_path_factory: pytest.TempPathFactory) -> dict[str, dict[str, Any]]:
    return _trexe(_montelo(), tmp_path_factory.mktemp("skala"))


def _epipeda(d: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    return d, d["epipeda"][1]["meleti"]


def _6b(d: dict[str, Any]) -> list[dict[str, Any]]:
    return [e for e in d["evrimata"] if e["elegxos"] == "6b"]


def test_i_skala_grafetai_se_kathe_epipedo(vasiko: dict[str, dict[str, Any]]) -> None:
    kato, pano = _epipeda(vasiko[ME])
    assert elegxos_symvolaiou(vasiko[ME]) == [] and elegxos_symvolaiou(pano) == []
    (a,), (b,) = kato["skales"], pano["skales"]
    assert (a["rolos"], b["rolos"]) == (sk.AFETIRIA, sk.AFIXI)
    assert (a["apo"], a["pros"]) == (b["apo"], b["pros"]) == ("01", "02")
    assert a["global_id"] == b["global_id"]
    assert len(a["patimata"]) == RIXTIA - 1  # σκαλιά σε δεύτερο βάθος· η επένδυση δεν μετρά δεύτερη φορά
    ypsi = [p["y"] for p in a["patimata"]]
    assert ypsi == sorted(ypsi) and 17 < ypsi[0] < 18 and 282 < ypsi[-1] < 283
    assert b["patimata"][-1]["y"] == pytest.approx(ypsi[-1] - 300)
    assert a["fora"][0][0] < a["fora"][-1][0]  # ανεβαίνει προς +x
    assert Polygon(a["perigramma"][0]).bounds == pytest.approx((100, 510, 500, 600))
    assert Polygon(a["platyskalo"]).bounds == pytest.approx((0, 510, 100, 600))
    assert Polygon(b["platyskalo"]).bounds == pytest.approx((500, 510, 620, 600))


def test_kanena_epiplo_pano_sti_skala(vasiko: dict[str, dict[str, Any]]) -> None:
    for d in _epipeda(vasiko[ME]):
        assert d["epipla"]
        for e in d["epipla"]:
            assert _pano_stin_skala(e["p"], d["skales"][0]) <= 5.0, e["n"]
        for z in d["zwnes"]:
            assert _pano_stin_skala(z["p"], d["skales"][0], me_platyskalo=False) <= 5.0, z["n"]
    kato, pano = _epipeda(vasiko[ME])
    assert not [e for e in pano["evrimata"] if e["elegxos"] == "9"]
    # μπροστά στην αφετηρία το δωμάτιο έχει 1,00 μ. αντί για 1,20: εύρημα, όχι σιωπή και όχι OK
    (e,) = [e for e in kato["evrimata"] if e["elegxos"] == "9"]
    assert e["k"] == elegxoi.PROSOXI and "100 εκ. αντί για 120" in e["t"]
    assert kato["skales"][0]["vathos_elefthero_cm"] == pytest.approx(100, abs=0.2)
    assert "vathos_elefthero_cm" not in pano["skales"][0]
    assert not any(k == "OK" and "σκάλα:" in t for k, t in kato["res"])


def test_xoris_ti_skala_ta_epipla_tha_epeftan_pano_tis(tmp_path: Path, vasiko: dict[str, dict[str, Any]]) -> None:
    """Το ίδιο μοντέλο χωρίς σκάλα βάζει έπιπλο στη θέση της: το προηγούμενο τεστ δεν περνά κατά τύχη."""
    pano = _epipeda(_trexe(_montelo(skala=False), tmp_path)[ME])[1]
    s = _epipeda(vasiko[ME])[1]["skales"][0]
    assert any(_pano_stin_skala(e["p"], s) > 5.0 for e in pano["epipla"])


def test_diadromi_apo_tin_afixi_kai_apo_tin_exoporta(vasiko: dict[str, dict[str, Any]]) -> None:
    kato, pano = _epipeda(vasiko[ME])
    assert kato["diadromh_apo"] == {"eidos": "εξώπορτα"}
    assert pano["diadromh_apo"] == {"eidos": "σκάλα", "rolos": sk.AFIXI}
    assert _6b(kato) == [] and _6b(pano) == []
    assert any(k == "OK" and "από την άφιξη της σκάλας" in t for k, t in pano["res"])
    afixi = Polygon(pano["skales"][0]["platyskalo"]).centroid
    assert any(Polygon(p).covers(afixi) for p in pano["diadromh"])
    keno = Point(300, 555)
    assert not any(Polygon(p).covers(keno) for p in pano["diadromh"])


def test_exoporta_pano_to_kato_xekina_apo_tin_afetiria(tmp_path: Path) -> None:
    kato, pano = _epipeda(_trexe(_montelo(eisodos="02"), tmp_path)[ME])
    assert kato["diadromh_apo"] == {"eidos": "σκάλα", "rolos": sk.AFETIRIA}
    assert pano["diadromh_apo"] == {"eidos": "εξώπορτα"}
    assert not [e for e in _6b(kato) if e["k"] == elegxoi.DEN_ELEGXTHIKE]


def test_xoris_apodeixi_den_elegxthike(tmp_path: Path) -> None:
    kato, pano = _epipeda(_trexe(_montelo(skala=False, eisodos=None), tmp_path)[ME])
    for d in (kato, pano):
        assert "skales" not in d
        assert [e["k"] for e in _6b(d)] == [elegxoi.DEN_ELEGXTHIKE]
        assert d["summary"]["DEN_ELEGXTHIKE"] == 1
        assert not any(k == "OK" and "διαδρομές" in t for k, t in d["res"])
        assert any("δεν ελέγχθηκε" in str(g[1]) for g in d["fields"])
        assert any("δεν βρέθηκε IfcStair" in x for x in d["paragogi"]["elleipsi"])


def test_skala_allou_akinitou_den_metra(tmp_path: Path, vasiko: dict[str, dict[str, Any]]) -> None:
    assert all("skales" not in d for d in _epipeda(vasiko[GEITONAS]))
    ola = _trexe(_montelo(skala_geitona=True), tmp_path)
    for kod in (ME, GEITONAS):
        for d in _epipeda(ola[kod]):
            assert len(d["skales"]) == 1
    assert ola[ME]["skales"][0]["global_id"] != ola[GEITONAS]["skales"][0]["global_id"]
    # τα GlobalId των συνθετικών σκαλών είναι τυχαία σε κάθε μοντέλο
    assert ola[ME]["skales"][0] | {"global_id": ""} == vasiko[ME]["skales"][0] | {"global_id": ""}


def test_keno_apo_anoigma_plakas_allios_ixnos_me_elleipsi(tmp_path: Path, vasiko: dict[str, dict[str, Any]]) -> None:
    def elleipsi(d: dict[str, Any]) -> list[str]:
        return [x for x in d["paragogi"]["elleipsi"] if "IfcOpeningElement" in x]

    kato, pano = _epipeda(vasiko[ME])
    assert pano["skales"][0]["pigi_perigrammatos"] == sk.APO_IXNOS
    assert len(elleipsi(pano)) == 1 and elleipsi(kato) == []
    _, pano = _epipeda(_trexe(_montelo(anoigmata=ANOIGMATA), tmp_path)[ME])
    s = pano["skales"][0]
    assert s["pigi_perigrammatos"] == sk.APO_ANOIGMA and elleipsi(pano) == []
    # η οπή σωλήνα μέσα στο ίχνος δεν φέρνει το κενό ως εκεί
    assert max((Polygon(p) for p in s["perigramma"]), key=lambda q: q.area).bounds == pytest.approx(
        (200, 510, 500, 600)
    )


def test_anoigma_poly_fardytero_apo_ti_skala(tmp_path: Path) -> None:
    """Κενό 4,00 × 2,20 πάνω από σκάλα 4,00 × 0,90: μετρά όλο το κενό, όχι μόνο το ίχνος."""
    _, pano = _epipeda(_trexe(_montelo(anoigmata={"ΚΕΝΟ": (1.0, 3.8, 5.0, 6.0)}), tmp_path)[ME])
    (s,) = pano["skales"]
    assert s["pigi_perigrammatos"] == sk.APO_ANOIGMA
    assert Polygon(s["perigramma"][0]).bounds == pytest.approx((100, 380, 500, 600))
    assert not any("IfcOpeningElement" in x for x in pano["paragogi"]["elleipsi"])
    keno = Polygon([(100, 380), (500, 380), (500, 600), (100, 600)])
    assert pano["epipla"] and all(Polygon(e["p"]).intersection(keno).area <= 5.0 for e in pano["epipla"])


def test_anoigma_pou_aporriptetai_to_leei_i_elleipsi(tmp_path: Path) -> None:
    _, pano = _epipeda(_trexe(_montelo(anoigmata=SOLINAS), tmp_path)[ME])
    assert pano["skales"][0]["pigi_perigrammatos"] == sk.APO_IXNOS
    (e,) = [x for x in pano["paragogi"]["elleipsi"] if "IfcOpeningElement" in x]
    assert "καλύπτουν μόνο το 0% των σκαλιών (όριο 30%)" in e and "δεν υπάρχει" not in e


def test_xoris_platyskalo_den_elegxthike(tmp_path: Path) -> None:
    """Κενό που συνεχίζει 20 εκ. μετά το τελευταίο πάτημα: δεν υπάρχει πλατύσκαλο να ελεγχθεί, άρα ποτέ OK."""
    kato, pano = _epipeda(_trexe(_montelo(anoigmata={"ΚΕΝΟ": (1.0, 5.1, 5.2, 6.0)}), tmp_path)[ME])
    assert pano["skales"][0]["platyskalo"] == []
    assert [e["k"] for e in pano["evrimata"] if e["elegxos"] == "9"] == [elegxoi.DEN_ELEGXTHIKE]
    assert not any(k == "OK" and "σκάλα" in t for k, t in pano["res"])
    assert not [e for e in kato["evrimata"] if e["elegxos"] == "9" and e["k"] == elegxoi.DEN_ELEGXTHIKE]
    assert pano["summary"]["DEN_ELEGXTHIKE"] == 2  # ο 9 και ο 6b, που ξεκινά από το πλατύσκαλο
    anafora = json.loads((tmp_path / "ex" / "anafora_meletis.json").read_text("utf-8"))
    a = {x["kodikos"]: x for x in anafora["akinita"]}
    assert a[ME]["epipeda"][0]["den_elegxthikan"] == 2
    assert "den_elegxthikan" not in a[ME] and "den_elegxthikan" not in a[MONO]


def _9(d: dict[str, Any]) -> list[tuple[str, str]]:
    return [(e["k"], e["t"]) for e in d["evrimata"] if e["elegxos"] == "9"]


@pytest.mark.parametrize("meridio", [0.31, 0.4, 0.6, 0.8])
def test_merika_kalymmena_skalia_desmevontai_kai_den_vgainei_ok(tmp_path: Path, meridio: float) -> None:
    """Το άνοιγμα καλύπτει μόνο τα χαμηλά σκαλιά: τα ψηλά φτάνουν στην πλάκα, άρα εκεί υπάρχει κενό που λείπει."""
    m = _montelo(anoigmata={"ΚΕΝΟ": (1.0, 5.1, 1.0 + 4 * meridio, 6.0)})
    pano = _epipeda(_trexe(m, tmp_path)[ME])[1]
    s = pano["skales"][0]
    assert s["pigi_perigrammatos"] == sk.APO_MIKTO
    assert unary_union([Polygon(p) for p in s["perigramma"]]).area == pytest.approx(400 * 90, rel=0.01)
    assert all(_pano_stin_skala(e["p"], s) <= 5.0 for e in pano["epipla"])
    ((k, t),) = _9(pano)
    assert k == elegxoi.DEN_ELEGXTHIKE and "χωρίς ελεύθερο ύψος" in t
    assert any("χωρίς ελεύθερο ύψος" in x for x in pano["paragogi"]["elleipsi"])
    assert not any(k == "OK" and "σκάλα:" in t for k, t in pano["res"])


def test_xamila_skalia_kato_apo_tin_plaka_menoun_eleythera(tmp_path: Path) -> None:
    """Άνοιγμα 75% πάνω από τα ψηλά σκαλιά: τα χαμηλά έχουν ύψος κάτω από την πλάκα, δεν δεσμεύονται και βγαίνει OK."""
    pano = _epipeda(_trexe(_montelo(anoigmata={"ΚΕΝΟ": (2.0, 5.1, 5.0, 6.0)}), tmp_path)[ME])[1]
    s = pano["skales"][0]
    assert s["pigi_perigrammatos"] == sk.APO_ANOIGMA and "keno_anapodeikto" not in s
    assert Polygon(s["perigramma"][0]).bounds == pytest.approx((200, 510, 500, 600))
    assert _9(pano) == [] and any(k == "OK" and "σκάλα:" in t for k, t in pano["res"])


def test_akyro_anoigma_den_xanetai(tmp_path: Path) -> None:
    miso = {"ΚΕΝΟ": (1.0, 5.1, 3.0, 6.0), "ΑΚΥΡΟ": (3.0, 5.1, 5.0, 6.0)}
    pano = _epipeda(_trexe(_montelo(anoigmata=miso, akyra=("ΑΚΥΡΟ",)), tmp_path / "a")[ME])[1]
    assert _9(pano)[0][0] == elegxoi.DEN_ELEGXTHIKE and "1 IfcOpeningElement της πλάκας χωρίς έγκυρη" in _9(pano)[0][1]
    assert unary_union([Polygon(p) for p in pano["skales"][0]["perigramma"]]).area == pytest.approx(36000, rel=0.01)
    # ακόμη και με πλήρες έγκυρο άνοιγμα, το άκυρο μπορεί να είναι οπουδήποτε
    olo = {"ΚΕΝΟ": (1.0, 5.1, 5.0, 6.0), "ΑΚΥΡΟ": (3.0, 3.0, 5.0, 4.0)}
    pano = _epipeda(_trexe(_montelo(anoigmata=olo, akyra=("ΑΚΥΡΟ",)), tmp_path / "b")[ME])[1]
    assert [k for k, _ in _9(pano)] == [elegxoi.DEN_ELEGXTHIKE]


def test_plaka_kommeni_xoris_anoigma_den_grafei_ok(tmp_path: Path) -> None:
    plakes = (
        (0.0, 0.0, 17.0, 3.8),
        (0.0, 3.8, 1.0, 6.0),
        (5.0, 3.8, 17.0, 6.0),
    )  # κενό 4,00 × 2,20 στο σχήμα της πλάκας
    pano = _epipeda(_trexe(_montelo(plakes=plakes), tmp_path)[ME])[1]
    ((k, t),) = _9(pano)
    assert k == elegxoi.DEN_ELEGXTHIKE and "δεν έχουν πλάκα ούτε IfcOpeningElement" in t


def test_xoris_kanena_anoigma_to_ok_leei_ti_elegxthike(vasiko: dict[str, dict[str, Any]]) -> None:
    (t,) = [t for k, t in _epipeda(vasiko[ME])[1]["res"] if k == "OK" and "σκάλα:" in t]
    assert "μόνο ως προς το ίχνος" in t


@pytest.mark.parametrize("akri", [5.0003, 5.03])
def test_steni_lorida_den_einai_platyskalo(tmp_path: Path, akri: float) -> None:
    """Δωμάτιο που τελειώνει 0,3 χιλ. ή 3 εκ. μετά τη σκάλα: ούτε κατάρρευση ούτε OK."""
    m = _montelo(anoigmata={"ΚΕΝΟ": (1.0, 5.1, 5.0, 6.0)}, saloni=akri)
    pano = _epipeda(_trexe(m, tmp_path)[ME])[1]
    assert pano["skales"][0]["platyskalo"] == []
    assert [k for k, _ in _9(pano)] == [elegxoi.DEN_ELEGXTHIKE]


def test_platyskalo_se_tyxaies_strofes() -> None:
    """Η σκάλα στραμμένη: με τοίχο κολλητά (αριθμητικός θόρυβος ή λωρίδα ως 5 εκ.) ποτέ πλατύσκαλο, με χώρο πάντα."""
    par = parametroi(ALLAGES)
    tyxaia = random.Random(571)
    for gonia in [*range(0, 360, 7), *(tyxaia.uniform(0, 360) for _ in range(60))]:

        def strofi(g: Any, gonia: float = gonia) -> Any:
            return rotate(g, gonia, origin=(4, 3))

        pat = tuple(sk.Patima(3 + 0.176 * (i + 1), strofi(box(1 + i / 4, 5, 1.25 + i / 4, 5.9))) for i in range(16))
        a = sk.Anodos(None, pat, unary_union([p.q for p in pat]))
        for lorida in (0.0, 1e-9, 3e-4, tyxaia.uniform(0.001, 0.05)):
            assert sk.platyskalo(a, sk.AFIXI, a.ixnos, strofi(box(0, 0, 5 + lorida, 6)), par) is None, (gonia, lorida)
        plat = sk.platyskalo(a, sk.AFIXI, a.ixnos, strofi(box(0, 0, 8, 6)), par)
        assert plat is not None and plat.area == pytest.approx(1.2 * 0.9, rel=0.01), gonia


def test_metalliki_skala_me_ifcplate(tmp_path: Path) -> None:
    kato, pano = _epipeda(_trexe(_montelo(meros="IfcPlate"), tmp_path)[ME])
    assert len(kato["skales"][0]["patimata"]) == len(pano["skales"][0]["patimata"]) == RIXTIA - 1


def test_skala_mesa_se_skala_metra_mia_fora(tmp_path: Path) -> None:
    """IfcStair → IfcElementAssembly → IfcStairFlight: μία σκάλα, όχι δύο."""
    m = _montelo()
    (omada,) = m.f.by_type("IfcElementAssembly")
    skalia = [x for x in ifcopenshell.util.element.get_parts(omada) if x.is_a("IfcBuildingElementPart")]
    klados = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcStairFlight", name="ΚΛΑΔΟΣ")
    ifcopenshell.api.aggregate.assign_object(m.f, products=[klados], relating_object=omada)
    ifcopenshell.api.aggregate.assign_object(m.f, products=skalia, relating_object=klados)
    kato, pano = _epipeda(_trexe(m, tmp_path)[ME])
    assert len(kato["skales"]) == len(pano["skales"]) == 1
    assert len(kato["skales"][0]["patimata"]) == RIXTIA - 1


def test_kigklidoma_den_einai_patima(tmp_path: Path, vasiko: dict[str, dict[str, Any]]) -> None:
    """Οριζόντιες επιφάνειες κιγκλιδώματος, ως IfcBuildingElementPart, δεν αλλάζουν πατήματα και ίχνος."""
    m = _montelo()
    (skala,) = m.f.by_type("IfcStair")
    kig = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcRailing", name="ΚΑΓΚΕΛΟ")
    ifcopenshell.api.aggregate.assign_object(m.f, products=[kig], relating_object=skala)
    koupasti = m.stoixeio("IfcBuildingElementPart", "ΚΟΥΠΑΣΤΗ", "01", [(1.0, 4.7, 4.0, 5.0, 5.0, 4.05)])
    ifcopenshell.api.aggregate.assign_object(m.f, products=[koupasti], relating_object=kig)
    s = _epipeda(_trexe(m, tmp_path)[ME])[0]["skales"][0]
    v = vasiko[ME]["skales"][0]
    assert s["perigramma"] == v["perigramma"] and s["patimata"] == v["patimata"]


def test_monorofo_xoris_nea_pedia(tmp_path: Path, vasiko: dict[str, dict[str, Any]]) -> None:
    d = vasiko[MONO]
    assert not {"skales", "diadromh_apo", "epipeda"} & set(d)
    assert "DEN_ELEGXTHIKE" not in d["summary"]
    xoris = _trexe(_montelo(skala=False), tmp_path)[MONO]

    def koina(x: dict[str, Any]) -> str:  # χωρίς τα τυχαία GlobalId και το sha256 του συνθετικού αρχείου
        t = (
            json.dumps(x, ensure_ascii=False)
            .replace(x["paragogi"]["sha256_ifc"], "")
            .replace(x["paragogi"]["sha256_ifc"][:12], "")
        )
        return re.sub(r'"global_id": "[^"]*"', "", t)

    assert koina(d) == koina(xoris)


def test_elegxos_9_epiplo_pano_sti_skala(vasiko: dict[str, dict[str, Any]]) -> None:
    d = json.loads(json.dumps(_epipeda(vasiko[ME])[1]))
    xwros = d["rooms"][0]["name"]
    for n, x0 in (("ΠΑΝΩ_ΣΤΟ_ΚΕΝΟ", 300), ("ΣΤΟ_ΠΛΑΤΥΣΚΑΛΟ", 520)):
        p = [[x0, 540], [x0 + 40, 540], [x0 + 40, 580], [x0, 580]]
        d["epipla"].append({"n": n, "xwros": xwros, "p": p, "y0": 0, "y1": 60})
    ap = elegxoi.elegxe(d)
    assert {(e.k, e.refs[0]) for e in ap.evrimata if e.elegxos == "9"} == {
        (elegxoi.SYGKROUSI, "ΠΑΝΩ_ΣΤΟ_ΚΕΝΟ"),
        (elegxoi.SYGKROUSI, "ΣΤΟ_ΠΛΑΤΥΣΚΑΛΟ"),
    }


def test_kamia_karekla_sto_platyskalo(vasiko: dict[str, dict[str, Any]]) -> None:
    """Οι καρέκλες μπαίνουν μέσα στη ζώνη του τραπεζιού, που επιτρέπεται στο πλατύσκαλο: ελέγχονται χωριστά."""
    d = json.loads(json.dumps(_epipeda(vasiko[ME])[1]))
    karekla = next(e for e in d["epipla"] if e["n"] == "ΚΑΡΕΚΛΑ_4")
    d["skales"][0]["platyskalo"] = karekla["p"]
    d["epipla"], d["zwnes"] = [], []
    ap = topothetisi.topothetise(d)
    karekles = [e for e in ap.epipla if e["n"].startswith("ΚΑΡΕΚΛΑ")]
    assert len(karekles) == 4
    assert all(Polygon(e["p"]).intersection(Polygon(karekla["p"])).area <= 5.0 for e in ap.epipla)


def test_vathos_platyskalou_einai_parametros(tmp_path: Path) -> None:
    assert parametroi(ALLAGES)["skala_vathos_platyskalou_m"] == 1.2  # τύποι Ι και ΙΙΙ
    par = parametroi(ALLAGES | {"skala_vathos_platyskalou_m": 0.9})  # τύπος ΙΙ, ρητή τιμή
    m = diavase(ifcopenshell.open(str(_montelo().grapse(tmp_path / "m.ifc"))), par, nimata=1)
    (s,) = m.skales
    kato = Polygon([(0, 0), (8, 0), (8, 6), (0, 6)])
    a = sk.anodos(s, 3.0, 6.0, kato, par)
    assert a is not None
    plat = sk.platyskalo(a, sk.AFIXI, a.ixnos, kato, par)
    assert plat is not None and plat.bounds == pytest.approx((5.0, 5.1, 5.9, 6.0))
    assert sk.platyskalo(a, sk.AFIXI, a.ixnos, Polygon([(0, 0), (4, 0), (4, 6), (0, 6)]), par) is None
    assert sk.anodos(s, 6.0, 9.0, kato, par) is None  # άλλα επίπεδα
    assert sk.anodos(s, 3.0, 6.0, Polygon([(9, 0), (17, 0), (17, 6), (9, 6)]), par) is None  # άλλο ακίνητο


def test_afetiria_se_tria_epipeda() -> None:
    def ep(eisodos: bool, *roloi: str) -> dict[str, Any]:
        return {"anoigmata": [{"eisodos": True}] if eisodos else [], "skales": [
            {"rolos": r, "platyskalo": [[0, 0]]} for r in roloi]}  # fmt: skip

    def roloi(*e: dict[str, Any]) -> list[str]:
        return [x.get("rolos", x["eidos"]) for x in sk.afetiria_diadromis(e)]

    a, b = sk.AFETIRIA, sk.AFIXI
    assert roloi(ep(True, a), ep(False, b, a), ep(False, b)) == ["εξώπορτα", b, b]
    assert roloi(ep(False, a), ep(False, b, a), ep(True, b)) == [a, a, "εξώπορτα"]
    assert roloi(ep(False, a), ep(False, b, a), ep(False, b)) == ["", b, b]
    xoris_xoro = {"anoigmata": [], "skales": [{"rolos": b, "platyskalo": []}]}
    assert "δεν ακουμπά" in sk.afetiria_diadromis([ep(True, a), xoris_xoro])[1]["aitia"]
