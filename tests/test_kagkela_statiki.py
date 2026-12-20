"""ΚΑΓ-01 (#110): στατικός έλεγχος κάγκελων από συνθετικό IFC, ένα τεστ για κάθε τρόπο στήριξης.

Υπολογισμός με το χέρι (PANW, q 0,74 · γQ 1,5 · a 1,20 · H 1,10): M_Ed = 1,11 × 1,20 × 1,10 = 1,4652 kNm.
SHS 50×50×4: I = (50⁴ − 42⁴)/12 = 261.525 mm⁴, W = 10.461 mm³, M_Rd (S235) = 2,458 kNm → η 0,596.
4 αγκύρια, e 0,10, n_t 2: N_Ed = 7,326 kN / N_Rd 10 → η 0,733· V_Ed = 0,333 / 8 → 0,042· αλληλεπίδραση 0,636.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.api.unit
import pytest

from pagonis_bim.cli import main
from pagonis_bim.kagkela.statiki import ARXEIO, PSET, elegxos, epikyrosi, grapse, md_bytes, ropi_antistasis

_PANW: dict[str, Any] = {
    "ΤρόποςΣτήριξης": "PANW",
    "ΑπόστασηΟρθοστατών": 1.20,
    "ΜοχλοβραχίοναςΑγκυρίων": 0.10,
    "ΑντοχήΕφελκυσμούΑγκυρίου": 10000.0,
    "ΑντοχήΔιάτμησηςΑγκυρίου": 8000.0,
    "Θερμοδιακοπή": True,
}


def ftiaxe(
    diadromi: Path,
    *,
    pgh: dict[str, Any] | None = None,
    pgh_stoixeiou: dict[str, Any] | None = None,
    ypsos: float | None = 1.10,
    profil: tuple[str, dict[str, float]] | None = (
        "IfcRectangleHollowProfileDef",
        {"XDim": 0.05, "YDim": 0.05, "WallThickness": 0.004},
    ),
    orthostates: int = 3,
    agkyria_ana: int = 4,
    yliko: str | None = "Χάλυβας S235",
    yieldstress: float | None = None,
    eidos: str = "GUARDRAIL",
    xiliosta: bool = False,
    xoris_kagkela: bool = False,
) -> Path:
    """Ένα IfcRailing με IfcRailingType (Pset_RailingCommon + PGH_Κάγκελο), ορθοστάτες POST και αγκύρια."""
    k = 1000.0 if xiliosta else 1.0
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="STAT")
    if xiliosta:
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    else:
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    if not xoris_kagkela:
        r = ifcopenshell.api.root.create_entity(f, ifc_class="IfcRailing", name="K1", predefined_type=eidos)
        ifcopenshell.api.spatial.assign_container(f, products=[r], relating_structure=orofos)
        typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcRailingType", name="Ράβδοι", predefined_type=eidos)
        ifcopenshell.api.type.assign_type(f, related_objects=[r], relating_type=typos)
        if ypsos is not None:
            ps = ifcopenshell.api.pset.add_pset(f, product=typos, name="Pset_RailingCommon")
            ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"Height": ypsos * k})
        if pgh is not None:
            timés = {
                o: (x * k if o.startswith(("Απόσταση", "Μοχλοβραχίονας")) and isinstance(x, float) else x)
                for o, x in pgh.items()
            }
            ps = ifcopenshell.api.pset.add_pset(f, product=typos, name=PSET)
            ifcopenshell.api.pset.edit_pset(f, pset=ps, properties=timés)
        if pgh_stoixeiou is not None:
            ps = ifcopenshell.api.pset.add_pset(f, product=r, name=PSET)
            ifcopenshell.api.pset.edit_pset(f, pset=ps, properties=pgh_stoixeiou)
        ylikο = None
        if yliko is not None:
            ylikο = ifcopenshell.api.material.add_material(f, name=yliko, category="steel")
            if yieldstress is not None:
                ps = ifcopenshell.api.pset.add_pset(f, product=ylikο, name="Pset_MaterialSteel")
                ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"YieldStress": yieldstress})
        meri: list[Any] = []
        for i in range(orthostates):
            p = ifcopenshell.api.root.create_entity(f, ifc_class="IfcMember", name=f"P{i}", predefined_type="POST")
            if profil is not None:
                klasi, diastaseis = profil
                pr = f.create_entity(klasi, ProfileType="AREA", **{o: x * k for o, x in diastaseis.items()})
                rep = ifcopenshell.api.geometry.add_profile_representation(f, context=soma, profile=pr, depth=1.0 * k)
                ifcopenshell.api.geometry.assign_representation(f, product=p, representation=rep)
            if ylikο is not None:
                ifcopenshell.api.material.assign_material(f, products=[p], material=ylikο)
            agk = [
                ifcopenshell.api.root.create_entity(
                    f, ifc_class="IfcMechanicalFastener", name=f"A{i}.{j}", predefined_type="ANCHORBOLT"
                )
                for j in range(agkyria_ana)
            ]
            if agk:
                ifcopenshell.api.aggregate.assign_object(f, products=agk, relating_object=p)
            meri.append(p)
        if meri:
            ifcopenshell.api.aggregate.assign_object(f, products=meri, relating_object=r)
    diadromi.mkdir(parents=True, exist_ok=True)
    arxeio = diadromi / "statiki.ifc"
    f.write(str(arxeio))
    return arxeio


def _ena(tmp_path: Path, **kw: Any) -> dict[str, Any]:
    d = elegxos(ftiaxe(tmp_path, **kw)).dedomena
    assert epikyrosi(d) == []
    assert len(d["kagkela"]) == 1
    g: dict[str, Any] = d["kagkela"][0]
    return g


def _evr(g: dict[str, Any]) -> set[str]:
    return {e["kodikos"] for e in g["evrimata"]}


def _logos(g: dict[str, Any], onoma: str) -> float:
    return float(next(x["logos"] for x in g["elegxoi"] if x["elegxos"] == onoma))


def test_panw_ypologismos_me_to_xeri(tmp_path: Path) -> None:
    g = _ena(tmp_path, pgh=_PANW)
    assert g["tropos_stirixis"] == "PANW"
    assert g["typos"] == "Ράβδοι"
    assert g["thermodiakopi"] is True
    assert (g["orthostates"], g["agkyria"]) == (3, 12)
    assert g["m_ed_knm"] == pytest.approx(1.465, abs=1e-3)
    assert g["fy_mpa"] == pytest.approx(235.0)
    assert "κοίλη ορθογωνική 50×50×4.0" in g["diatomi"]
    assert _logos(g, "orthostatis_kampsi") == pytest.approx(0.596, abs=1e-3)
    assert _logos(g, "agkyrio_efelkysmos") == pytest.approx(0.733, abs=1e-3)
    assert _logos(g, "agkyrio_diatmisi") == pytest.approx(0.042, abs=1e-3)
    assert _logos(g, "agkyrio_allilepidrasi") == pytest.approx(0.636, abs=1e-3)
    assert g["apotelesma"] == "nai"
    assert g["perithorio"] == pytest.approx(0.267, abs=1e-3)
    assert g["evrimata"] == []


def test_adynamos_orthostatis_oxi(tmp_path: Path) -> None:
    """SHS 40×40×3: W 5.099 mm³, M_Rd 1,198 < 1,465 → όχι, με το περιθώριο αρνητικό."""
    profil = ("IfcRectangleHollowProfileDef", {"XDim": 0.04, "YDim": 0.04, "WallThickness": 0.003})
    g = _ena(tmp_path, pgh=_PANW, profil=profil)
    assert _logos(g, "orthostatis_kampsi") == pytest.approx(1.223, abs=1e-3)
    assert g["apotelesma"] == "oxi"
    assert g["perithorio"] < 0
    assert "STAT-ANEPARKES" in _evr(g)


def test_plai_moxlovraxionas(tmp_path: Path) -> None:
    """Στήριξη στο πλάι: χωρίς δικό του μοχλοβραχίονα → προειδοποίηση· με 1,30 → M_Ed μεγαλύτερο."""
    plai = {**_PANW, "ΤρόποςΣτήριξης": "PLAI"}
    g = _ena(tmp_path / "a", pgh=plai)
    assert "STAT-MOXLOS-PLAI" in _evr(g)
    assert g["apotelesma"] == "nai"
    g2 = _ena(tmp_path / "b", pgh={**plai, "ΜοχλοβραχίοναςΦορτίου": 1.30})
    assert "STAT-MOXLOS-PLAI" not in _evr(g2)
    assert g2["moxlos_fortiou_m"] == pytest.approx(1.30)
    assert g2["m_ed_knm"] == pytest.approx(1.11 * 1.2 * 1.3, abs=1e-3)


def test_toixio_me_solina(tmp_path: Path) -> None:
    """Σωλήνας Ø48,3×3,2: W = π(R⁴ − r⁴)/(4R)."""
    profil = ("IfcCircleHollowProfileDef", {"Radius": 0.02415, "WallThickness": 0.0032})
    g = _ena(tmp_path, pgh={**_PANW, "ΤρόποςΣτήριξης": "TOIXIO"}, profil=profil)
    r, t = 0.02415, 0.0032
    w = math.pi * (r**4 - (r - t) ** 4) / (4 * r)
    assert _logos(g, "orthostatis_kampsi") == pytest.approx(1.11 * 1.2 * 1.1 / (w * 235e3), abs=1e-3)
    assert "σωλήνας Ø48.3×3.2" in g["diatomi"]


def test_paktosi_xoris_agkyria(tmp_path: Path) -> None:
    pgh = {"ΤρόποςΣτήριξης": "PAKTOSI", "ΑπόστασηΟρθοστατών": 1.20}
    g = _ena(tmp_path, pgh=pgh, agkyria_ana=0)
    assert [x["elegxos"] for x in g["elegxoi"]] == ["orthostatis_kampsi"]
    assert "STAT-PAKTOSI" in _evr(g)
    assert g["apotelesma"] == "nai"


def test_gyali_se_profil_u(tmp_path: Path) -> None:
    """Γυαλί: προφίλ ανά μέτρο (1,11 × 1,10 = 1,221 kNm/m ≤ 3) και μία σειρά αγκυρίων ανά 0,30 με e 0,06."""
    pgh = {
        "ΤρόποςΣτήριξης": "GYALI_U",
        "ΑπόστασηΑγκυρίων": 0.30,
        "ΜοχλοβραχίοναςΑγκυρίων": 0.06,
        "ΡοπήΑντοχήςΠροφίλ": 3000.0,
        "ΑντοχήΕφελκυσμούΑγκυρίου": 10000.0,
        "ΑντοχήΔιάτμησηςΑγκυρίου": 8000.0,
    }
    g = _ena(tmp_path, pgh=pgh, orthostates=1, profil=None, agkyria_ana=5)
    assert _logos(g, "profil") == pytest.approx(1.221 / 3, abs=1e-3)
    n_ed = 1.11 * 0.30 * 1.10 / 0.06
    assert _logos(g, "agkyrio_efelkysmos") == pytest.approx(n_ed / 10, abs=1e-3)
    assert _logos(g, "agkyrio_diatmisi") == pytest.approx(1.11 * 0.30 / 8, abs=1e-3)
    assert "STAT-GYALI" in _evr(g)
    assert "orthostatis_kampsi" not in {x["elegxos"] for x in g["elegxoi"]}
    assert g["apotelesma"] == "nai"
    # χωρίς ροπή αντοχής προφίλ: σφάλμα, δεν ελέγχθηκε
    pgh.pop("ΡοπήΑντοχήςΠροφίλ")
    g2 = _ena(tmp_path / "b", pgh=pgh, orthostates=1, profil=None)
    assert "STAT-PROFIL" in _evr(g2)
    assert g2["apotelesma"] == "den_elegxthike"


def test_leipei_tropos(tmp_path: Path) -> None:
    g = _ena(tmp_path, pgh=None)
    assert "STAT-TROPOS" in _evr(g)
    assert g["apotelesma"] == "den_elegxthike"
    g2 = _ena(tmp_path / "b", pgh={**_PANW, "ΤρόποςΣτήριξης": "ΑΓΝΩΣΤΟ"})
    assert "STAT-TROPOS" in _evr(g2)


def test_leipoun_ypsos_kai_apostasi(tmp_path: Path) -> None:
    assert "STAT-YPSOS" in _evr(_ena(tmp_path / "a", pgh=_PANW, ypsos=None))
    pgh = {o: x for o, x in _PANW.items() if o != "ΑπόστασηΟρθοστατών"}
    assert "STAT-APOSTASI" in _evr(_ena(tmp_path / "b", pgh=pgh))


def test_leipoun_agkyria_kai_dedomena(tmp_path: Path) -> None:
    g = _ena(tmp_path / "a", pgh=_PANW, agkyria_ana=0)
    assert "STAT-AGKYRIA" in _evr(g)
    assert g["apotelesma"] == "den_elegxthike"  # ο ορθοστάτης περνά, τα αγκύρια δεν ελέγχθηκαν
    assert _logos(g, "orthostatis_kampsi") < 1
    pgh = {o: x for o, x in _PANW.items() if o != "ΑντοχήΔιάτμησηςΑγκυρίου"}
    g2 = _ena(tmp_path / "b", pgh=pgh)
    assert "STAT-AGKYRIA-DEDOMENA" in _evr(g2)
    assert "ΑντοχήΔιάτμησηςΑγκυρίου" in g2["evrimata"][0]["keimeno"]


def test_elleipsi_me_aneparkeia_einai_oxi(tmp_path: Path) -> None:
    """Λείπουν αγκύρια αλλά ο ορθοστάτης ήδη αστοχεί: όχι (όχι «δεν ελέγχθηκε»)."""
    profil = ("IfcRectangleHollowProfileDef", {"XDim": 0.04, "YDim": 0.04, "WallThickness": 0.003})
    g = _ena(tmp_path, pgh=_PANW, profil=profil, agkyria_ana=0)
    assert g["apotelesma"] == "oxi"


def test_orthostates_xoris_diatomi_kai_xoris_orthostates(tmp_path: Path) -> None:
    g = _ena(tmp_path / "a", pgh=_PANW, profil=None)
    assert "STAT-DIATOMI" in _evr(g)
    g2 = _ena(tmp_path / "b", pgh=_PANW, orthostates=0)
    assert "STAT-ORTHOSTATES" in _evr(g2)
    assert g2["apotelesma"] == "den_elegxthike"


def test_ligotera_agkyria_apo_orthostates(tmp_path: Path) -> None:
    """3 ορθοστάτες, 2 αγκύρια συνολικά (στους δύο πρώτους) → λιγότερα από ένα ανά ορθοστάτη."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path, pgh=_PANW, agkyria_ana=1)))
    teleftaio = sorted(f.by_type("IfcMechanicalFastener"), key=lambda e: e.Name)[-1]
    ifcopenshell.api.root.remove_product(f, product=teleftaio)
    f.write(str(tmp_path / "b.ifc"))
    g = elegxos(tmp_path / "b.ifc").dedomena["kagkela"][0]
    assert "STAT-AGKYRIA-PLITHOS" in _evr(g)


def test_yliko_apo_pset_kai_proepilogi(tmp_path: Path) -> None:
    g = _ena(tmp_path / "a", pgh=_PANW, yliko="Χάλυβας", yieldstress=355e6)
    assert g["fy_mpa"] == pytest.approx(355.0)
    g2 = _ena(tmp_path / "b", pgh=_PANW, yliko="S355 γαλβανισμένος")
    assert g2["fy_mpa"] == pytest.approx(355.0)
    g3 = _ena(tmp_path / "c", pgh=_PANW, yliko=None)
    assert g3["fy_mpa"] == pytest.approx(235.0)
    assert "STAT-YLIKO" in _evr(g3)


def test_stoixeio_yperisxyei_typou(tmp_path: Path) -> None:
    """Το PGH_Κάγκελο στο στοιχείο αλλάζει τον τρόπο στήριξης χωρίς αλλαγή στον τύπο."""
    g = _ena(tmp_path, pgh=_PANW, pgh_stoixeiou={"ΤρόποςΣτήριξης": "PAKTOSI"})
    assert g["tropos_stirixis"] == "PAKTOSI"
    assert "STAT-PAKTOSI" in _evr(g)


def test_koupasti_skalas_ektos(tmp_path: Path) -> None:
    g = _ena(tmp_path, pgh=_PANW, eidos="HANDRAIL")
    assert _evr(g) == {"STAT-KOUPASTI"}
    assert g["elegxoi"] == []


def test_xiliosta_idio_apotelesma(tmp_path: Path) -> None:
    """Έργο σε χιλιοστά: ίδιοι λόγοι με το έργο σε μέτρα."""
    g = _ena(tmp_path / "m", pgh=_PANW)
    g2 = _ena(tmp_path / "mm", pgh=_PANW, xiliosta=True)
    assert g2["elegxoi"] == g["elegxoi"]
    assert g2["moxlos_fortiou_m"] == pytest.approx(1.10)


def test_ropi_antistasis_diatomes() -> None:
    f = ifcopenshell.file(schema="IFC4X3")
    rect = f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=0.02, YDim=0.04)
    w, _ = ropi_antistasis(rect, 1.0) or (0.0, "")
    assert w == pytest.approx(0.04 * 0.02**2 / 6)
    kyklos = f.create_entity("IfcCircleProfileDef", ProfileType="AREA", Radius=0.01)
    w, perigrafi = ropi_antistasis(kyklos, 1.0) or (0.0, "")
    assert w == pytest.approx(math.pi * 0.01**3 / 4)
    assert "συμπαγής" in perigrafi
    lathos = f.create_entity(
        "IfcRectangleHollowProfileDef", ProfileType="AREA", XDim=0.02, YDim=0.02, WallThickness=0.02
    )
    assert ropi_antistasis(lathos, 1.0) is None
    assert ropi_antistasis(None, 1.0) is None
    i = f.create_entity("IfcIShapeProfileDef", ProfileType="AREA")
    assert ropi_antistasis(i, 1.0) is None


def test_xoris_kagkela_kai_lathi(tmp_path: Path) -> None:
    d = elegxos(ftiaxe(tmp_path, xoris_kagkela=True)).dedomena
    assert d["anafores"] == ["STAT-XORIS: το IFC δεν έχει IfcRailing"]
    with pytest.raises(FileNotFoundError):
        elegxos(tmp_path / "den_yparxei.ifc")
    with pytest.raises(ValueError):
        elegxos(tmp_path / "statiki.ifc", fortio_kn_m=0.0)


def test_grapse_ntetermistiko_kai_public(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, pgh=_PANW)
    a, b = elegxos(ifc, anatheorisi="P04"), elegxos(ifc, anatheorisi="P04")
    assert a.periexomeno == b.periexomeno
    grammena = grapse(a, tmp_path / "exodos")
    assert [p.name for p in grammena] == [ARXEIO, "kagkela_statiki.md", f"{ARXEIO}.sha256"]
    assert grammena[2].read_text(encoding="ascii").split()[0] == a.sha256
    md = md_bytes(a).decode("utf-8")
    assert "✓ ναι" in md and "27 %" in md and "P04" in md
    with pytest.raises(ValueError):
        grapse(a, tmp_path / "public" / "x")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = ftiaxe(tmp_path, pgh=_PANW)
    prin = ifc.read_bytes()
    assert main(["kagkela-statiki", str(ifc), str(tmp_path / "o"), "--fortio", "1.0"]) == 0
    assert ifc.read_bytes() == prin  # η είσοδος δεν αλλάζει
    assert "ναι 1" in capsys.readouterr().out
    d = json.loads((tmp_path / "o" / ARXEIO).read_text(encoding="utf-8"))
    assert d["paradoxes"]["fortio_kn_m"] == 1.0
    assert main(["kagkela-statiki", str(tmp_path / "x.ifc"), str(tmp_path / "o2")]) == 2
