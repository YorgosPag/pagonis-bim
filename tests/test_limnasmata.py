"""ΛΙΜ-01: κλίσεις και λιμνάσματα (συνθετικά πλέγματα και μικρό IFC)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.limnasmata import ARXEIO, analysi_trigonon, epikyrosi, exagogi, grapse
from pagonis_bim.limnasmata.exagogi import Trigono

N = 6  # κελιά ανά πλευρά, 1 m το καθένα


def _deck(z: Callable[[float, float], float], stigma: tuple[str, ...] = ("x0", "x1", "y0", "y1")) -> list[Trigono]:
    """Πλέγμα N×N· στις πλευρές του «stigma» στηθαίο ύψους 0,3 m (κλειστή ακμή)."""
    tr: list[Trigono] = []
    for i in range(N):
        for j in range(N):
            p = [(x, y, z(x, y)) for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            tr += [(p[0], p[1], p[2]), (p[0], p[2], p[3])]

    def toixos(a: tuple[float, float, float], b: tuple[float, float, float]) -> None:
        a2, b2 = (a[0], a[1], a[2] + 0.3), (b[0], b[1], b[2] + 0.3)
        tr.extend([(a, b, b2), (a, b2, a2)])

    for k in range(N):
        if "y0" in stigma:
            toixos((k, 0, z(k, 0)), (k + 1, 0, z(k + 1, 0)))
        if "y1" in stigma:
            toixos((k, N, z(k, N)), (k + 1, N, z(k + 1, N)))
        if "x0" in stigma:
            toixos((0, k, z(0, k)), (0, k + 1, z(0, k + 1)))
        if "x1" in stigma:
            toixos((N, k, z(N, k)), (N, k + 1, z(N, k + 1)))
    return tr


def test_epipedo_kleisto_dikis_klisi_kai_limnasma() -> None:
    r = analysi_trigonon(_deck(lambda x, y: 0.0), 1.5, [])
    assert r["klisi"]["klisi_pct"] == 0.0
    assert r["klisi"]["emvado_m2"] == pytest.approx(N * N)
    [lim] = r["limnasmata"]
    assert lim["emvado_m2"] == pytest.approx(N * N)


def test_lakkos_xoris_siphoni_kai_me_siphoni() -> None:
    def lakkos(x: float, y: float) -> float:
        return -0.03 * max(0.0, 2.0 - abs(x - 3) - abs(y - 3)) + 0.02 * (x + y)

    sx = ("x0", "x1", "y0", "y1")
    # κεκλιμένο δάπεδο 2 % προς το (0,0) με λάκκο στο κέντρο, κλειστό από παντού
    r = analysi_trigonon(_deck(lakkos, sx), 1.5, [])
    assert r["limnasmata"], "ο λάκκος και η κλειστή γωνία πρέπει να δώσουν λίμνασμα"
    r2 = analysi_trigonon(_deck(lakkos, sx), 1.5, [(3.0, 3.0, 0.06), (0.0, 0.0, 0.0)])
    assert r2["limnasmata"] == []


def test_swstos_exostis_2pct_pros_eleftheri_akmi() -> None:
    r = analysi_trigonon(_deck(lambda x, y: 0.02 * x, ("x1", "y0", "y1")), 1.5, [])
    assert r["klisi"] is None
    assert r["limnasmata"] == []


def test_proepilogi_k105_2pct_kai_1_8pct_einai_lathos() -> None:
    from pagonis_bim.limnasmata import ELAXISTI_KLISI_PCT
    from pagonis_bim.limnasmata.exagogi import PIGI_KLISIS

    assert ELAXISTI_KLISI_PCT == 2.0
    assert "Κ-105" in PIGI_KLISIS
    sx = ("x1", "y0", "y1")
    r = analysi_trigonon(_deck(lambda x, y: 0.018 * x, sx), ELAXISTI_KLISI_PCT, [])
    assert r["klisi"]["klisi_pct"] == pytest.approx(1.8, abs=0.01)
    assert analysi_trigonon(_deck(lambda x, y: 0.021 * x, sx), 2.0, [])["klisi"] is None


def test_exostis_2pct_pros_klismeni_akmi_dinei_limnasma() -> None:
    r = analysi_trigonon(_deck(lambda x, y: 0.02 * x, ("x0", "x1", "y0", "y1")), 1.5, [])
    assert len(r["limnasmata"]) == 1
    assert r["limnasmata"][0]["thesi_m"][0] < 1.0
    assert r["limnasmata"][0]["vathos_mm"] == pytest.approx(293.3, abs=1.0)


def test_katakoryfa_den_einai_pano_epifaneia() -> None:
    assert analysi_trigonon([((0, 0, 0), (1, 0, 0), (1, 0, 1))], 1.5, []) == {"klisi": None, "limnasmata": []}


def _plaka(basi: Path, onoma: Path, ektos: bool | None) -> Path:
    f = ifcopenshell.open(str(basi))
    orofos = f.by_type("IfcBuildingStorey")[0]
    plaka = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSlab", name="Plaka dokimis")
    ifcopenshell.api.spatial.assign_container(f, products=[plaka], relating_structure=orofos)
    ifcopenshell.api.geometry.edit_object_placement(f, product=plaka)
    kontext = f.by_type("IfcGeometricRepresentationSubContext")[0]
    anap = ifcopenshell.api.geometry.add_slab_representation(f, context=kontext, depth=0.2)
    ifcopenshell.api.geometry.assign_representation(f, product=plaka, representation=anap)
    if ektos is not None:
        ps = ifcopenshell.api.pset.add_pset(f, product=plaka, name="Pset_SlabCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": ektos})
    f.write(str(onoma))
    return onoma


def test_ifc_epipedi_plaka_ektos_dinei_klisi(tmp_path: Path) -> None:
    basi = ftiaxe(tmp_path / "basi.ifc")
    d = exagogi(_plaka(basi, tmp_path / "ektos.ifc", True)).dedomena
    assert d["elegxthikan"] == 1
    assert [e["eidos"] for e in d["evrimata"]] == ["klisi"]  # ελεύθερες ακμές ⇒ όχι λίμνασμα
    assert epikyrosi(d) == []
    d2 = exagogi(_plaka(basi, tmp_path / "mesa.ifc", False)).dedomena
    assert d2["elegxthikan"] == 0 and d2["evrimata"] == []
    agnosto = _plaka(basi, tmp_path / "agnosto.ifc", None)
    d3 = exagogi(agnosto, ektethimena="isexternal").dedomena
    assert any(a.startswith("LIM-XORIS-ISEXTERNAL") for a in d3["anafores"]) and d3["elegxthikan"] == 0
    # κανένα IsExternal στο μοντέλο ⇒ «auto» = ουρανός: η πλάκα βρέχεται, ίδιο εύρημα με το IsExternal
    d4 = exagogi(agnosto).dedomena
    # (και η στέψη του τοίχου βλέπει τον ουρανό: 2 στοιχεία)
    assert d4["parametroi"]["ektethimena"] == "ouranos" and d4["elegxthikan"] == 2
    plaka = [e["eidos"] for e in d4["evrimata"] if e["onoma"] == "Plaka dokimis"]
    assert plaka == ["klisi"] and epikyrosi(d4) == []
    assert any(a.startswith("LIM-OURANOS") for a in d4["anafores"])
    assert d["parametroi"]["ektethimena"] == "isexternal"
    with pytest.raises(ValueError, match="άγνωστος τρόπος"):
        exagogi(agnosto, ektethimena="ola")


def test_ntermin_ismos_cli_kai_apokopes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _plaka(ftiaxe(tmp_path / "b.ifc"), tmp_path / "p.ifc", True)
    assert exagogi(ifc).periexomeno == exagogi(ifc).periexomeno
    ex = tmp_path / "ex"
    assert main(["limnasmata", str(ifc), str(ex), "--elaxisti-klisi", "2", "--anatheorisi", "P99"]) == 0
    assert "ευρήματα 1" in capsys.readouterr().out
    d = json.loads((ex / ARXEIO).read_text(encoding="utf-8"))
    assert d["parametroi"]["elaxisti_klisi_pct"] == 2.0 and d["pigi_ifc"]["anatheorisi"] == "P99"
    with pytest.raises(ValueError, match="public"):
        grapse(exagogi(ifc), tmp_path / "public")
    with pytest.raises(ValueError, match="αρνητική"):
        exagogi(ifc, None, -1.0)
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den.ifc")
    assert main(["limnasmata", str(tmp_path / "den.ifc"), str(ex)]) == 2


def test_sxara_allou_orofou_den_svinei_limnasma() -> None:
    kato = _deck(lambda x, y: 0.0)
    pano = [tuple((x, y, z + 3.0) for x, y, z in t) for t in kato]
    olo: list[Trigono] = [*kato, *pano]  # type: ignore[list-item]
    # η σχάρα του κάτω δαπέδου (z = 0) δεν καλύπτει το πάνω (z = 3 m)
    assert len(analysi_trigonon(kato, 1.5, [(3.0, 3.0, 0.0)])["limnasmata"]) == 0
    r = analysi_trigonon(pano, 1.5, [(3.0, 3.0, 0.0)])  # type: ignore[arg-type]
    assert len(r["limnasmata"]) == 1
    r2 = analysi_trigonon(olo, 1.5, [(3.0, 3.0, 0.0)])
    assert len(r2["limnasmata"]) == 1 and r2["limnasmata"][0]["thesi_m"][2] > 2.0


def test_sxara_mesa_sto_orthogonio_alla_ekso_apo_gamma_limni() -> None:
    # Γ: ρηχή αυλάκωση κατά μήκος του τοίχου x = 0 και του y = 0, κλειστή από παντού
    def gamma(x: float, y: float) -> float:
        return 0.0 if (x < 1.0 or y < 1.0) else 0.05

    sx = ("x0", "x1", "y0", "y1")
    r = analysi_trigonon(_deck(gamma, sx), 1.5, [(4.0, 4.0, 0.0)])  # στο ορθογώνιο της λίμνης, έξω από αυτήν
    assert len(r["limnasmata"]) >= 1
    r2 = analysi_trigonon(_deck(gamma, sx), 1.5, [(0.5, 0.5, 0.0)])
    assert r2["limnasmata"] == []


def test_ifc_me_wasteterminal(tmp_path: Path) -> None:
    basi = ftiaxe(tmp_path / "b.ifc")
    f = ifcopenshell.open(str(_plaka(basi, tmp_path / "p.ifc", True)))
    sx = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWasteTerminal", name="Sxara")
    ifcopenshell.api.spatial.assign_container(f, products=[sx], relating_structure=f.by_type("IfcBuildingStorey")[0])
    ifcopenshell.api.geometry.edit_object_placement(f, product=sx)
    p = tmp_path / "me_sxara.ifc"
    f.write(str(p))
    d = exagogi(p).dedomena
    assert d["elegxthikan"] == 1 and all(e["eidos"] == "klisi" for e in d["evrimata"])


def _lakkos_ifc(basi: Path, onoma: Path, sxares: list[tuple[tuple[float, float, float], bool]]) -> Path:
    """Πλάκα με κλειστό λάκκο (στηθαίο γύρω γύρω)· σχάρες (θέση σε m, με γεωμετρία 5 εκ. ή χωρίς)."""
    f = ifcopenshell.open(str(basi))
    orofos = f.by_type("IfcBuildingStorey")[0]
    kontext = f.by_type("IfcGeometricRepresentationSubContext")[0]
    plaka = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSlab", name="Εξώστης")
    ifcopenshell.api.spatial.assign_container(f, products=[plaka], relating_structure=orofos)
    ifcopenshell.api.geometry.edit_object_placement(f, product=plaka)
    tr = _deck(_lakkos)
    v = [p for t in tr for p in t]
    fa = [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(tr))]
    anap = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[v], faces=[fa])
    ifcopenshell.api.geometry.assign_representation(f, product=plaka, representation=anap)
    ps = ifcopenshell.api.pset.add_pset(f, product=plaka, name="Pset_SlabCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": True})
    for (x, y, z), me_geometria in sxares:
        sx = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWasteTerminal", name="Σχάρα")
        ifcopenshell.api.spatial.assign_container(f, products=[sx], relating_structure=orofos)
        m = np.eye(4)
        m[:3, 3] = (x, y, z)
        ifcopenshell.api.geometry.edit_object_placement(f, product=sx, matrix=m, is_si=True)
        if me_geometria:  # κουτί 10×10 εκ., από 1,00 κάτω από τη θέση ως 1,05 πάνω από αυτήν
            k = [
                (a, b, c) for c in (1.0, 1.05) for a, b in ((-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05))
            ]
            opseis = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
            g = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[k], faces=[opseis])
            ifcopenshell.api.geometry.assign_representation(f, product=sx, representation=g)
    f.write(str(onoma))
    return onoma


def _lakkos(x: float, y: float) -> float:
    return -0.03 * max(0.0, 2.0 - abs(x - 3) - abs(y - 3)) + 0.02 * (x + y)


def _limnes(p: Path) -> int:
    return sum(1 for e in exagogi(p).dedomena["evrimata"] if e["eidos"] == "limnasma")


def test_ifc_sxara_svinei_limnasma(tmp_path: Path) -> None:
    """Συνέχεια #103: κλειστός λάκκος ⇒ λίμνασμα· σχάρες στον λάκκο και στη γωνία ⇒ κανένα· 3 m κάτω ⇒ λίμνασμα."""
    basi = ftiaxe(tmp_path / "b.ifc")
    assert _limnes(_lakkos_ifc(basi, tmp_path / "xoris.ifc", [])) >= 1
    sostes = [((3.0, 3.0, 0.06), False), ((0.0, 0.0, 0.0), False)]
    assert _limnes(_lakkos_ifc(basi, tmp_path / "me.ifc", sostes)) == 0
    xamiles = [((x, y, z - 3.0), g) for (x, y, z), g in sostes]
    assert _limnes(_lakkos_ifc(basi, tmp_path / "xamila.ifc", xamiles)) >= 1


def test_ifc_ypsos_sxaras_apo_ti_geometria(tmp_path: Path) -> None:
    """Η θέση της σχάρας είναι 1 m κάτω από τη λίμνη, η γεωμετρία της φτάνει στο ύψος της: μετρά η γεωμετρία."""
    basi = ftiaxe(tmp_path / "b.ifc")
    sxares = [((3.0, 3.0, 0.06 - 1.05), True), ((0.0, 0.0, -1.05), True)]
    assert _limnes(_lakkos_ifc(basi, tmp_path / "geo.ifc", sxares)) == 0
    xoris_geometria = [(p, False) for p, _ in sxares]
    assert _limnes(_lakkos_ifc(basi, tmp_path / "thesi.ifc", xoris_geometria)) >= 1


@pytest.mark.parametrize("plevra", [0.37, 1.0, 3.7])
def test_klisi_akrivos_2pct_den_einai_evrima_kinitis_ypodiastolis(plevra: float) -> None:
    def trigono(pct: float) -> list[Trigono]:
        return [((0.0, 0.0, 0.0), (plevra, 0.0, pct / 100 * plevra), (0.0, plevra, 0.0))]

    assert analysi_trigonon(trigono(2.0), 2.0, [])["klisi"] is None
    # Η κλείδωση κορυφών στα 0,1 mm (_AKRIVEIA) δίνει ανάλυση ~0,03 % στα 0,37 m: εκεί το 1,99 % δεν διακρίνεται.
    pct = 1.99 if plevra >= 1.0 else 1.9
    r = analysi_trigonon(trigono(pct), 2.0, [])
    assert r["klisi"] is not None
    assert r["klisi"]["klisi_pct"] == pytest.approx(pct, abs=0.05)
