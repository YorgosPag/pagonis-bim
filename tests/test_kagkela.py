"""ΚΑΓ-01: έλεγχος κάγκελων από συνθετικό IFC (πλάκα, μάρμαρο ποδιάς, κάγκελα ως ενιαίο mesh ή με μέρη)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.api.unit
import pytest

from pagonis_bim.cli import main
from pagonis_bim.kagkela import ARXEIO, elegxos, epikyrosi, grapse, md_bytes

Kouti = tuple[float, float, float, float, float, float]  # x0, y0, z0, x1, y1, z1 (m)

_OPSEIS = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def _mesh(koutia: list[Kouti]) -> tuple[list[Any], list[Any]]:
    """Όλα τα κουτιά σε ΕΝΑ αντικείμενο αναπαράστασης (όπως η εξαγωγή από το C4D)."""
    v: list[tuple[float, float, float]] = []
    fa: list[tuple[int, ...]] = []
    for k in koutia:
        b = len(v)
        v.extend(_korifes(k))
        fa.extend(tuple(b + i for i in o) for o in _OPSEIS)
    return [v], [fa]


def kagkelo(
    *,
    y: float = 1.95,
    x0: float = 0.0,
    x1: float = 3.0,
    z_kato: float = 0.07,
    z_panw: float = 1.05,
    vima: float = 0.10,
    ravdos: float = 0.012,
    endiamesi: float | None = None,
) -> list[Kouti]:
    """Κουπαστή 4×5 εκ., κάτω ράβδος 2×3 εκ. από z_kato, ράβδοι ανά `vima` (καθαρό = vima − ravdos)."""
    koutia: list[Kouti] = [
        (x0, y - 0.02, z_panw - 0.05, x1, y + 0.02, z_panw),
        (x0, y - 0.01, z_kato, x1, y + 0.01, z_kato + 0.03),
    ]
    x = x0 + 0.05
    while x + ravdos <= x1 - 0.04:
        koutia.append((x, y - ravdos / 2, z_kato + 0.03, x + ravdos, y + ravdos / 2, z_panw - 0.05))
        x += vima
    if endiamesi is not None:
        koutia.append((x0, y - 0.01, endiamesi, x1, y + 0.01, endiamesi + 0.03))
    return koutia


def ftiaxe(
    diadromi: Path,
    kagkela: dict[str, list[Kouti]],
    *,
    marmaro: bool = True,
    eidos: str = "GUARDRAIL",
    domi: Callable[[Any, Any, Any], None] | None = None,
    ekdosi: str = "IFC4X3",
    toixoi: dict[str, list[Kouti]] | None = None,
) -> Path:
    f = ifcopenshell.api.project.create_file(version=ekdosi)
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KAG")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    orofos.Elevation = 0.0
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)

    def stoixeio(klasi: str, onoma: str, koutia: list[Kouti], **kw: Any) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma, **kw)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e)
        v, fa = _mesh(koutia)
        rep = ifcopenshell.api.geometry.add_mesh_representation(f, context=soma, vertices=v, faces=fa)
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    stoixeio("IfcSlab", "Plaka", [(-1.0, -1.0, -0.2, 5.0, 2.0, 0.0)], predefined_type="FLOOR")
    if marmaro:
        stoixeio("IfcCovering", "Marmaro", [(-1.0, 1.85, 0.0, 5.0, 2.0, 0.03)], predefined_type="COPING")
    for onoma, koutia in (toixoi or {}).items():
        stoixeio("IfcWall", onoma, koutia)
    for onoma, koutia in kagkela.items():
        r = stoixeio("IfcRailing", onoma, koutia, predefined_type=eidos)
        if domi is not None:
            domi(f, r, soma)
    p = diadromi / "kagkela.ifc"
    f.write(str(p))
    return p


def _evr(g: dict[str, Any]) -> set[str]:
    return {e["kodikos"] for e in g["evrimata"]}


def _ena(tmp_path: Path, koutia: list[Kouti], **kw: Any) -> dict[str, Any]:
    d = elegxos(ftiaxe(tmp_path, {"K1": koutia}, **kw)).dedomena
    assert len(d["kagkela"]) == 1
    g: dict[str, Any] = d["kagkela"][0]
    return g


def test_sosto_kagkelo_xoris_sfalma(tmp_path: Path) -> None:
    g = _ena(tmp_path, kagkelo())
    assert g["ypsos_m"] == pytest.approx(1.02)
    assert g["epifaneia_z_m"] == pytest.approx(0.03)
    assert g["kato_keno_min_m"] == pytest.approx(0.04)
    assert g["kato_keno_max_m"] == pytest.approx(0.04)
    assert g["keno_plirosis_max_m"] == pytest.approx(0.088)
    assert g["mikos_m"] == pytest.approx(3.0)
    assert g["ypsos_apo_ffl_m"] == pytest.approx(1.05)
    assert g["kommatia"]["orizontio"] == 2
    assert g["orofos"] == "01"
    sfalmata = {e["kodikos"] for e in g["evrimata"] if e["varytita"] == "sfalma"}
    assert sfalmata == set()
    # η δομή (μέρη, τύπος, Pset) λείπει ακόμα: προειδοποιήσεις της φάσης 2
    assert {"KAG-DOMI-MERI", "KAG-DOMI-TYPOS", "KAG-DOMI-YPSOS"} <= _evr(g)


def test_koupasti_skalas_xoris_orio_asfaleias(tmp_path: Path) -> None:
    """HANDRAIL: ό,τι θα έβγαινε ψευδώς σφάλμα στο κάγκελο ασφαλείας γίνεται μία προειδοποίηση."""
    koutia = kagkelo(z_panw=0.95, z_kato=0.18, vima=0.15)
    g = elegxos(ftiaxe(tmp_path, {"K1": koutia}, eidos="HANDRAIL")).dedomena["kagkela"][0]
    assert "KAG-KOUPASTI" in _evr(g)
    assert not {"KAG-YPSOS", "KAG-KATO-DIETHNES", "KAG-KENO-RAVDON", "KAG-KENO-SFAIRA", "KAG-SKALI"} & _evr(g)
    assert not {e["kodikos"] for e in g["evrimata"] if e["varytita"] == "sfalma"}
    # ίδια γεωμετρία ως GUARDRAIL: τα σφάλματα παραμένουν
    (tmp_path / "g").mkdir()
    d = _ena(tmp_path / "g", koutia)
    assert {"KAG-YPSOS", "KAG-KATO-DIETHNES", "KAG-KENO-SFAIRA"} <= _evr(d)
    assert "KAG-KOUPASTI" not in _evr(d)


def test_kagkelo_dyo_tmimaton_xoris_psevdo_keno(tmp_path: Path) -> None:
    """Ένα IfcRailing με δύο χωριστά τμήματα (κενό 1,40 μ. ανάμεσα): το κενό δεν μετρά ως κενό πλήρωσης."""
    koutia = kagkelo(x0=0.0, x1=1.5) + kagkelo(x0=2.9, x1=4.4)
    g = _ena(tmp_path, koutia)
    assert "KAG-KENO-RAVDON" not in _evr(g)
    assert "KAG-TMIMA" in _evr(g)  # το μεγάλο κενό δεν χάνεται σιωπηλά: προειδοποίηση
    assert g["keno_plirosis_max_m"] == pytest.approx(0.088)
    # πραγματικό κενό μέσα σε τμήμα εξακολουθεί να πιάνεται
    (tmp_path / "b").mkdir()
    g2 = _ena(tmp_path / "b", [k for i, k in enumerate(koutia) if i != 5])
    assert "KAG-KENO-RAVDON" in _evr(g2)


def test_keno_panw_apo_0_55_den_vgainei_kathario(tmp_path: Path) -> None:
    """Λείπουν 5 ράβδοι στη σειρά: κενό > 0,55 μ. δεν είναι καθαρό αλλά προειδοποίηση KAG-TMIMA."""
    koutia = kagkelo(x0=0.0, x1=1.5)
    g = _ena(tmp_path, [k for i, k in enumerate(koutia) if i not in (4, 5, 6, 7, 8)])
    assert "KAG-TMIMA" in _evr(g)
    (tmp_path / "ok").mkdir()
    assert "KAG-TMIMA" not in _evr(_ena(tmp_path / "ok", koutia))


def test_xamilo_kagkelo(tmp_path: Path) -> None:
    assert "KAG-YPSOS" in _evr(_ena(tmp_path, kagkelo(z_panw=0.95)))


def test_kato_rabdos_akoumpa_sto_marmaro(tmp_path: Path) -> None:
    g = _ena(tmp_path, kagkelo(z_kato=0.03))
    assert g["kato_keno_min_m"] == pytest.approx(0.0)
    assert "KAG-KATO-AKOUMPA" in _evr(g)


def test_kato_keno_megalo(tmp_path: Path) -> None:
    g = _ena(tmp_path, kagkelo(z_kato=0.30))
    assert g["kato_keno_max_m"] == pytest.approx(0.27)
    assert "KAG-KATO-MEGALO" in _evr(g)


def test_kato_keno_diethnes_proeidopoiisi(tmp_path: Path) -> None:
    g = _ena(tmp_path, kagkelo(z_kato=0.18))
    assert g["kato_keno_max_m"] == pytest.approx(0.15)
    assert "KAG-KATO-DIETHNES" in _evr(g) and "KAG-KATO-MEGALO" not in _evr(g)


def test_kato_keno_ektos_systasis(tmp_path: Path) -> None:
    g = _ena(tmp_path, kagkelo(z_kato=0.015))
    assert "KAG-KATO-SYSTASI" in _evr(g)
    assert not {"KAG-KATO-AKOUMPA", "KAG-KATO-MEGALO"} & _evr(g)


def test_keno_rabdon_megalo(tmp_path: Path) -> None:
    g = _ena(tmp_path, kagkelo(vima=0.15))
    assert g["keno_plirosis_max_m"] == pytest.approx(0.138)
    # 13,8 εκ.: πάνω από τη σφαίρα 10 εκ. (προειδοποίηση), εντός του νόμου (< 15 εκ.): όχι σφάλμα
    assert "KAG-KENO-SFAIRA" in _evr(g)
    assert "KAG-KENO-RAVDON" not in _evr(g)


def test_keno_ravdon_nomos_oriako(tmp_path: Path) -> None:
    """Οριζόντιο κενό 15,0+ εκ. με ψηλό κατακόρυφο άνοιγμα ⇒ σφάλμα του νόμου· 14,x εκ. ⇒ μόνο σφαίρα."""
    g = _ena(tmp_path, kagkelo(vima=0.17))  # καθαρό 0,158
    assert "KAG-KENO-RAVDON" in _evr(g)
    assert "§3" in next(e["keimeno"] for e in g["evrimata"] if e["kodikos"] == "KAG-KENO-RAVDON")
    (tmp_path / "b").mkdir()
    g2 = _ena(tmp_path / "b", kagkelo(vima=0.16))  # καθαρό 0,148
    assert "KAG-KENO-RAVDON" not in _evr(g2)
    assert "KAG-KENO-SFAIRA" in _evr(g2)


def test_keno_ravdon_me_endiamesi_den_einai_sfalma(tmp_path: Path) -> None:
    """Οριζόντιο 15,8 εκ. αλλά ενδιάμεσο οριζόντιο ⇒ κατακόρυφα ανοίγματα < 25 εκ.: ο νόμος (§3) δεν το απαγορεύει."""
    koutia = kagkelo(vima=0.17)
    for z in (0.28, 0.49, 0.70, 0.91):  # ενδιάμεσα οριζόντια ανά ~18 εκ. (κατακόρυφα ανοίγματα < 25 εκ.)
        koutia.append((0.0, 1.94, z, 3.0, 1.96, z + 0.03))
    g = _ena(tmp_path, koutia)
    assert "KAG-KENO-RAVDON" not in _evr(g)
    assert "KAG-KENO-SFAIRA" in _evr(g)


def test_mia_ravdos_leipei(tmp_path: Path) -> None:
    """Ένα μεγάλο κενό στη μέση πιάνεται, ακόμα κι αν οι γειτονικές ράβδοι είναι κοντά στις διπλανές τους."""
    koutia = [k for i, k in enumerate(kagkelo()) if i != 12]
    assert "KAG-KENO-RAVDON" in _evr(_ena(tmp_path, koutia))


def test_skali_anarrixisis(tmp_path: Path) -> None:
    assert "KAG-SKALI" in _evr(_ena(tmp_path, kagkelo(endiamesi=0.30)))


def test_xoris_marmaro_metra_apo_tin_plaka(tmp_path: Path) -> None:
    g = _ena(tmp_path, kagkelo(), marmaro=False)
    assert g["epifaneia_z_m"] == pytest.approx(0.0)
    assert g["kato_keno_min_m"] == pytest.approx(0.07)


def test_kagkelo_sto_plai_tis_plakas(tmp_path: Path) -> None:
    """Κάγκελο έξω από την πλάκα (στήριξη στο πλάι): η επιφάνεια βρίσκεται 10 εκ. δίπλα."""
    g = _ena(tmp_path, kagkelo(y=2.05), marmaro=False)
    assert g["epifaneia_z_m"] == pytest.approx(0.0)


def test_xoris_epifaneia(tmp_path: Path) -> None:
    g = _ena(tmp_path, kagkelo(y=3.0), marmaro=False)
    assert g["ypsos_m"] is None
    assert "KAG-XORIS-EPIFANEIA" in _evr(g)


def test_gonia_me_epikalypsi_kai_skalopati(tmp_path: Path) -> None:
    """Κ-056: δύο κάτω ράβδοι σε γωνία, η μία πάνω στην άλλη (επικάλυψη + σκαλοπάτι)."""
    koutia = [
        (0.0, 1.93, 0.07, 1.0, 1.97, 0.10),
        (0.97, 0.5, 0.075, 1.01, 1.97, 0.105),
        (0.0, 1.93, 1.0, 1.0, 1.97, 1.05),
    ]
    g = _ena(tmp_path, koutia)
    gonies = [e["keimeno"] for e in g["evrimata"] if e["kodikos"] == "KAG-GONIA"]
    assert len(gonies) == 1 and "σκαλοπάτι" in gonies[0]
    assert "KAG-XORIS-PLIROSI" in _evr(g)


def test_gonia_me_falsogonia_xoris_evrima(tmp_path: Path) -> None:
    """Δύο ράβδοι σε γωνία που απλώς ακουμπούν (καμία επικάλυψη επιφάνειας) → κανένα KAG-GONIA."""
    koutia = [(0.0, 1.93, 0.07, 1.0, 1.97, 0.10), (1.0, 0.5, 0.07, 1.04, 1.97, 0.10)]
    assert "KAG-GONIA" not in _evr(_ena(tmp_path, koutia))


def test_eniaio_soma(tmp_path: Path) -> None:
    """Ένα μόνο κουτί (π.χ. τοιχίο ως κάγκελο): ύψος από το περίγραμμα, προειδοποίηση KAG-ENIAIO."""
    g = _ena(tmp_path, [(0.0, 1.9, 0.03, 0.2, 2.0, 1.10)])
    assert "KAG-ENIAIO" in _evr(g)
    assert g["ypsos_m"] == pytest.approx(1.07)


def _domi_plires(f: Any, r: Any, soma: Any, ypsos: float = 1.02) -> None:
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcRailingType", name="Ράβδοι-πλάι")
    ifcopenshell.api.type.assign_type(f, related_objects=[r], relating_type=typos)
    ps = ifcopenshell.api.pset.add_pset(f, product=typos, name="Pset_RailingCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"Height": ypsos, "IsExternal": True})
    meli = []
    for onoma, eidos in (("Κουπαστή", "MEMBER"), ("Ορθοστάτης", "POST"), ("Ορθοστάτης 2", "POST")):
        m = ifcopenshell.api.root.create_entity(f, ifc_class="IfcMember", name=onoma, predefined_type=eidos)
        meli.append(m)
    ifcopenshell.api.aggregate.assign_object(f, products=meli, relating_object=r)


def test_plires_domi_xoris_proeidopoiiseis_domis(tmp_path: Path) -> None:
    g = _ena(tmp_path, kagkelo(), domi=_domi_plires)
    assert g["typos"] == "Ράβδοι-πλάι"
    assert g["pset_ypsos"] == pytest.approx(1.02)
    assert g["meri"] == {"IfcMember.MEMBER": 1, "IfcMember.POST": 2}
    assert not any(k.startswith("KAG-DOMI") for k in _evr(g))


def test_pset_ypsos_diaforetiko_apo_geometria(tmp_path: Path) -> None:
    g = _ena(tmp_path, kagkelo(), domi=lambda f, r, s: _domi_plires(f, r, s, ypsos=1.10))
    assert "KAG-DOMI-YPSOS" in _evr(g)


def test_xoris_geometria(tmp_path: Path) -> None:
    p = ftiaxe(tmp_path, {})
    f = ifcopenshell.open(str(p))
    r = ifcopenshell.api.root.create_entity(f, ifc_class="IfcRailing", name="Κενό")
    f.write(str(p))
    d = elegxos(p).dedomena
    assert d["kagkela"][0]["onoma"] == r.Name
    assert "KAG-XORIS-GEOMETRIA" in _evr(d["kagkela"][0])


def test_xoris_kagkela(tmp_path: Path) -> None:
    d = elegxos(ftiaxe(tmp_path, {})).dedomena
    assert d["kagkela"] == []
    assert d["anafores"] == ["KAG-XORIS: το IFC δεν έχει IfcRailing"]


def test_idio_ifc_idia_bytes_kai_sxhma(tmp_path: Path) -> None:
    p = ftiaxe(tmp_path, {"K1": kagkelo(), "K2": kagkelo(z_kato=0.0, y=1.5)})
    a, b = elegxos(p, "P04"), elegxos(p, "P04")
    assert a.periexomeno == b.periexomeno
    assert epikyrosi(a.dedomena) == []
    assert a.dedomena["pigi_ifc"]["anatheorisi"] == "P04"
    assert a.dedomena["synopsi"]["kagkela"] == 2
    assert a.dedomena["synopsi"]["me_sfalma"] == 1
    assert epikyrosi({"ekdosi_sxhmatos": 2}) != []


def test_md_kai_grapse(tmp_path: Path) -> None:
    a = elegxos(ftiaxe(tmp_path, {"K|1": kagkelo(z_kato=0.03)}), "P04")
    md = md_bytes(a).decode("utf-8")
    assert "| K\\|1 | 01 | 1.020 | 0.000–0.000 |" in md
    assert "✗ KAG-KATO-AKOUMPA" in md and "αναθεώρηση P04" in md
    grammena = grapse(a, tmp_path / "exodos")
    assert [p.name for p in grammena] == [ARXEIO, "kagkela.md", f"{ARXEIO}.sha256"]
    assert json.loads(grammena[0].read_text(encoding="utf-8")) == a.dedomena
    assert grammena[2].read_text(encoding="ascii").startswith(a.sha256)
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "public" / "x")


def test_md_xoris_kagkela(tmp_path: Path) -> None:
    md = md_bytes(elegxos(ftiaxe(tmp_path, {}))).decode("utf-8")
    assert "KAG-XORIS" in md


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = ftiaxe(tmp_path, {"K1": kagkelo(z_kato=0.03)})
    assert main(["kagkela", str(p), str(tmp_path / "ex")]) == 0
    out = capsys.readouterr().out
    assert "κάγκελα 1" in out and "σφάλματα 1" in out
    assert main(["kagkela", str(tmp_path / "den_yparxei.ifc"), str(tmp_path / "ex")]) == 2
    with pytest.raises(FileNotFoundError):
        elegxos(tmp_path / "den_yparxei.ifc")


def test_ifc4_domika_ifcbuildingelement(tmp_path: Path) -> None:
    """IFC4 (όχι 4.3): η πλάκα και το μάρμαρο βρίσκονται μέσω IfcBuildingElement· ίδια μέτρηση με το IFC4X3."""
    g = _ena(tmp_path, kagkelo(), ekdosi="IFC4")
    assert g["epifaneia_z_m"] == pytest.approx(0.03)
    assert g["kato_keno_min_m"] == pytest.approx(0.04)


def test_md_anafores_se_lista(tmp_path: Path) -> None:
    a = elegxos(ftiaxe(tmp_path, {}))
    keimeno = md_bytes(a).decode("utf-8")
    assert "\n- KAG-XORIS: το IFC δεν έχει IfcRailing\n" in keimeno


def test_eidos_apo_ton_typo(tmp_path: Path) -> None:
    """Το PredefinedType του IfcRailingType ισχύει (το assign_type το μηδενίζει στο στοιχείο): HANDRAIL και POST."""

    def domi(f: Any, r: Any, soma: Any) -> None:
        typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcRailingType", name="Κ", predefined_type="HANDRAIL")
        ifcopenshell.api.type.assign_type(f, related_objects=[r], relating_type=typos)
        m = ifcopenshell.api.root.create_entity(f, ifc_class="IfcMember", name="P")
        mtypos = ifcopenshell.api.root.create_entity(
            f, ifc_class="IfcMemberType", name="Ορθοστάτης", predefined_type="POST"
        )
        ifcopenshell.api.type.assign_type(f, related_objects=[m], relating_type=mtypos)
        ifcopenshell.api.aggregate.assign_object(f, products=[m], relating_object=r)

    koutia = kagkelo(z_panw=0.95, z_kato=0.18, vima=0.15)
    ifc = ftiaxe(tmp_path, {"K1": koutia}, domi=domi)
    r = ifcopenshell.open(str(ifc)).by_type("IfcRailing")[0]
    assert r.PredefinedType is None  # η αιτία του λάθους: η τιμή μένει μόνο στον τύπο
    g = elegxos(ifc).dedomena["kagkela"][0]
    assert g["predefined_type"] == "HANDRAIL"
    assert g["meri"] == {"IfcMember.POST": 1}
    assert "KAG-KOUPASTI" in _evr(g)
    assert "KAG-YPSOS" not in _evr(g)


def test_aktines_perioxi_idio_apotelesma() -> None:
    """#118: το φίλτρο περιοχής κρατά μόνο τα τρίγωνα κοντά στο κάγκελο και δίνει ίδια επιφάνεια με όλα τα τρίγωνα."""
    import numpy as np

    from pagonis_bim.kagkela.elegxos import _Aktines

    def plaka(x0: float, y0: float, z: float) -> tuple[Any, Any]:
        v = np.array([[x0, y0, z], [x0 + 3, y0, z], [x0 + 3, y0 + 3, z], [x0, y0 + 3, z]], dtype=float)
        return v, np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)

    kontini = plaka(0.0, 0.0, 0.0)
    makrini = plaka(100.0, 100.0, 0.0)  # άλλο κτίριο
    psili = plaka(0.0, 0.0, 3.0)  # άλλος όροφος, πάνω από το κάγκελο
    vathia = plaka(0.0, 0.0, -2.0)  # πολύ βαθύτερα από 0,50 μ.
    ola = _Aktines([kontini, makrini, psili, vathia])
    assert len(ola.tri) == 8
    kouti = ola.perioxi(0.5, 0.5, 2.5, 0.5, 0.07 - 0.5, 0.07 + 0.002)
    assert len(kouti.tri) == 2
    for x, y in ((0.5, 0.5), (2.5, 0.5), (1.0, 0.45)):
        assert kouti.epifaneia(x, y, 0.07) == ola.epifaneia(x, y, 0.07) == pytest.approx(0.0)
    assert _Aktines([]).perioxi(0, 0, 1, 1, 0, 1).tri.shape == (0, 3, 3)
    assert _Aktines([]).epifaneia(0.0, 0.0, 0.0) is None


def _gyro(diadromi: Path, *, mm: bool = False, strofi: bool = False) -> Path:
    """Κάγκελο σε πλάκα + μάρμαρο, και γύρω του: πλάκα από πάνω, τοίχος 0,80 στο πλάι (μακριά), εξώθηση (όχι πλέγμα),
    «Metatopismeni» με κορυφές στο x + 20 που η τοποθέτησή της φέρνει κάτω από το κάγκελο.
    `mm`: μονάδες χιλ. · `strofi`: όλα σχετικά με τοποθέτηση ορόφου στραμμένη 90° και μετατοπισμένη (φωλιασμένη)."""
    k = 1000.0 if mm else 1.0
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KAG")
    if mm:
        ifcopenshell.api.unit.assign_unit(f)  # χιλιοστά
    else:
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    orofos.Elevation = 0.0
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    gonea = None
    if strofi:  # στροφή 90° (x → y) και μετατόπιση (10, 5), σε μονάδες του έργου
        axonas = f.create_entity(
            "IfcAxis2Placement3D",
            Location=f.create_entity("IfcCartesianPoint", Coordinates=(10.0 * k, 5.0 * k, 0.0)),
            Axis=f.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0)),
            RefDirection=f.create_entity("IfcDirection", DirectionRatios=(0.0, 1.0, 0.0)),
        )
        gonea = f.create_entity("IfcLocalPlacement", RelativePlacement=axonas)
        orofos.ObjectPlacement = gonea

    def thesi(e: Any, dx: float = 0.0) -> None:
        """Τοποθέτηση σχετική με του ορόφου (φωλιασμένη), μετατόπιση dx μ. στους τοπικούς άξονες."""
        axonas = f.create_entity(
            "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(dx * k, 0.0, 0.0))
        )
        e.ObjectPlacement = f.create_entity("IfcLocalPlacement", PlacementRelTo=gonea, RelativePlacement=axonas)

    def stoixeio(klasi: str, onoma: str, koutia: list[Kouti], dx: float = 0.0, **kw: Any) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma, **kw)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        thesi(e, dx)
        v, fa = _mesh(koutia)  # σε μέτρα· το add_mesh_representation τα γράφει στις μονάδες του έργου
        rep = ifcopenshell.api.geometry.add_mesh_representation(f, context=soma, vertices=v, faces=fa)
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    stoixeio("IfcSlab", "Plaka", [(-1.0, -1.0, -0.2, 5.0, 2.0, 0.0)], predefined_type="FLOOR")
    stoixeio("IfcCovering", "Marmaro", [(-1.0, 1.85, 0.0, 5.0, 2.0, 0.03)], predefined_type="COPING")
    stoixeio("IfcSlab", "PlakaPanw", [(-1.0, -1.0, 2.8, 5.0, 2.0, 3.0)], predefined_type="FLOOR")
    stoixeio("IfcWall", "ToixosMakria", [(-1.0, -1.0, 0.0, -0.8, 2.0, 1.0)])
    stoixeio("IfcSlab", "Metatopismeni", [(19.0, 1.0, -0.1, 24.0, 2.5, -0.05)], dx=-20.0)
    exothisi = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="Exothisi")
    ifcopenshell.api.spatial.assign_container(f, products=[exothisi], relating_structure=orofos)
    thesi(exothisi, 30.0)
    toixos = ifcopenshell.api.geometry.add_wall_representation(f, context=soma, length=1.0, height=1.0, thickness=0.2)
    ifcopenshell.api.geometry.assign_representation(f, product=exothisi, representation=toixos)
    stoixeio("IfcRailing", "K1", kagkelo(), predefined_type="GUARDRAIL")
    p = diadromi / f"gyro_{int(mm)}{int(strofi)}.ifc"
    f.write(str(p))
    return p


@pytest.mark.parametrize(("mm", "strofi"), [(False, False), (True, False), (False, True), (True, True)])
def test_profiltro_koutiou_idio_me_ola(tmp_path: Path, mm: bool, strofi: bool) -> None:
    """#118 σημ. 2: προφίλτρο κουτιού (σε μ. / χιλ., φωλιασμένη τοποθέτηση με στροφή) = ίδια bytes με όλα."""
    import ifcopenshell.util.unit as uun

    from pagonis_bim.kagkela.elegxos import _domika, _domika_konta, _kouti_xoris_trigonismo

    p = _gyro(tmp_path, mm=mm, strofi=strofi)
    f = ifcopenshell.open(str(p))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    kagkela: list[Any] = list(f.by_type("IfcRailing"))
    domika = _domika(f, {int(r.id()) for r in kagkela})
    kouti = _kouti_xoris_trigonismo(kagkela[0], kl_m)
    assert kouti is not None
    if strofi:  # x ↔ y με στροφή 90° και μετατόπιση (10, 5)
        assert kouti[0] == pytest.approx(10.0 - 1.97) and kouti[1] == pytest.approx(5.0)
    konta = sorted(e.Name for e in _domika_konta(domika, [kouti], kl_m))
    assert konta == ["Exothisi", "Marmaro", "Metatopismeni", "Plaka"]  # η εξώθηση κρατιέται πάντα
    a, b = elegxos(p), elegxos(p, ola_ta_domika=True)
    assert a.periexomeno == b.periexomeno
    assert a.dedomena["kagkela"][0]["epifaneia_z_m"] == pytest.approx(0.03)


def test_kouti_xoris_trigonismo_asfales(tmp_path: Path) -> None:
    """Τοποθέτηση που δεν είναι IfcLocalPlacement ή οποιοδήποτε σφάλμα ⇒ None (τριγωνίζεται πάντα)."""
    from pagonis_bim.kagkela.elegxos import _domika_konta, _kouti_xoris_trigonismo

    f = ifcopenshell.open(str(_gyro(tmp_path)))
    plaka = next(e for e in f.by_type("IfcSlab") if e.Name == "PlakaPanw")
    assert _kouti_xoris_trigonismo(plaka, 1.0) is not None
    plaka.ObjectPlacement.PlacementRelTo = f.create_entity("IfcGridPlacement")
    assert _kouti_xoris_trigonismo(plaka, 1.0) is None
    assert _kouti_xoris_trigonismo(object(), 1.0) is None
    assert _domika_konta([plaka], [], 1.0) == []  # κανένα κάγκελο ⇒ κανένα δομικό
    assert _domika_konta([plaka], [__import__("numpy").zeros(6)], 1.0) == [plaka]


def test_cli_ola_ta_domika(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = _gyro(tmp_path)
    assert main(["kagkela", str(p), str(tmp_path / "a")]) == 0
    assert main(["kagkela", str(p), str(tmp_path / "b"), "--ola-ta-domika"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].split("sha256 ")[1].split()[0] == out[1].split("sha256 ")[1].split()[0]


def _akri(
    tmp_path: Path, toixoi: dict[str, list[Kouti]], kagkela: dict[str, list[Kouti]] | None = None, kodikos: str = "KENO"
) -> list[str]:
    d = elegxos(ftiaxe(tmp_path, kagkela or {"K1": kagkelo()}, toixoi=toixoi)).dedomena
    return [e["keimeno"] for g in d["kagkela"] for e in g["evrimata"] if e["kodikos"] == f"KAG-AKRI-{kodikos}"]


# Στο kagkelo() κουπαστή και κάτω ράβδος φτάνουν ως x = 0, η πρώτη ράβδος είναι στο x = 0,05 και η τελευταία
# τελειώνει στο x = 2,862· το κενό στη φέτα των ράβδων μετριέται από εκεί (εκεί περνά η σφαίρα).
TOIXOS_20 = (-0.40, 1.0, 0.0, -0.20, 2.5, 2.6)  # 20 εκ. από την άκρη x = 0 ⇒ 25 εκ. από την πρώτη ράβδο


def test_akri_konta_ston_toixo_xoris_evrima(tmp_path: Path) -> None:
    """#110: τοίχος 3 εκ. από την άκρη (8 εκ. από την πρώτη ράβδο): σφαίρα 10 εκ. δεν περνά· η άλλη άκρη
    ελεύθερη (μόνο προειδοποίηση)."""
    assert _akri(tmp_path, {"T": [(-0.25, 1.0, 0.0, -0.03, 2.5, 2.6)]}) == []
    eleftheres = _akri(tmp_path, {"T": [(-0.25, 1.0, 0.0, -0.03, 2.5, 2.6)]}, kodikos="ELEFTHERI")
    assert len(eleftheres) == 1 and "(3.00, 1.95)" in eleftheres[0]


def test_akri_makria_apo_ton_toixo_me_pigi(tmp_path: Path) -> None:
    keimena = _akri(tmp_path, {"T": [TOIXOS_20]})
    assert len(keimena) == 1
    assert "κενό 25.0 εκ." in keimena[0] and "(0.00, 1.95)" in keimena[0]
    assert keimena[0].index("Κτιριοδομικός άρθρο 13 / Κ-060") < keimena[0].index("BS 6180")


def test_akri_kai_stis_dyo_meries(tmp_path: Path) -> None:
    keimena = _akri(tmp_path, {"T1": [TOIXOS_20], "T2": [(3.15, 1.0, 0.0, 3.35, 2.5, 2.6)]})
    assert sorted(k.split(" εκ.")[0] for k in keimena) == ["κενό 25.0", "κενό 28.8"]  # 3,15 − 2,862


def test_akri_eleftheri_proeidopoiisi(tmp_path: Path) -> None:
    """Κανένα εμπόδιο ως 0,60 (καθόλου, τοίχος στα 70 εκ., παράλληλος τοίχος): προειδοποίηση, όχι σφάλμα."""
    for toixoi in ({}, {"T": [(-1.00, 1.0, 0.0, -0.70, 2.5, 2.6)]}, {"T": [(-1.0, 2.20, 0.0, 5.0, 2.40, 2.6)]}):
        assert _akri(tmp_path, toixoi) == []
        assert len(_akri(tmp_path, toixoi, kodikos="ELEFTHERI")) == 2


def test_akri_xamilo_senaz_den_kryvei_to_keno(tmp_path: Path) -> None:
    """Σενάζ ως +0,30 κολλητά στην άκρη δεν κλείνει το κενό από πάνω του (φέτες ύψους 5 εκ.)."""
    senaz = (-0.25, 1.0, -0.2, -0.03, 2.5, 0.30)
    keimena = _akri(tmp_path, {"S": [senaz]})
    assert len(keimena) == 1 and "> 60 εκ." in keimena[0]
    keimena = _akri(tmp_path, {"S": [senaz], "T": [(-0.50, 1.0, 0.30, -0.25, 2.5, 2.6)]})
    assert len(keimena) == 1 and "κενό 30.0 εκ." in keimena[0]


def test_akri_apo_to_akraio_meli_oxi_tin_koupasti(tmp_path: Path) -> None:
    """Κουπαστή που προεξέχει 0,30 και φτάνει 2 εκ. από τον τοίχο: το κενό μετριέται από τα μέλη από κάτω."""
    koutia = kagkelo()
    koutia[0] = (-0.30, 1.93, 1.0, 3.0, 1.97, 1.05)  # κουπαστή από x = −0,30
    keimena = _akri(tmp_path, {"T": [(-0.50, 1.0, 0.0, -0.32, 2.5, 2.6)]}, {"K1": koutia})
    assert len(keimena) == 1 and "κενό 37.0 εκ." in keimena[0] and "(-0.30, 1.95)" in keimena[0]  # 0,05 + 0,32


def test_akri_dyo_kagkela_sti_seira(tmp_path: Path) -> None:
    """Δύο κάγκελα στη σειρά: ράβδοι 8,8 εκ. ανάμεσα = εντάξει· 38,8 εκ. = σφάλμα και στα δύο."""
    assert _akri(tmp_path, {}, {"K1": kagkelo(x1=3.0), "K2": kagkelo(x0=2.90, x1=5.0)}) == []
    keimena = _akri(tmp_path, {}, {"K1": kagkelo(x1=3.0), "K2": kagkelo(x0=3.20, x1=5.0)})
    assert len(keimena) == 2 and all("κενό 38.8 εκ." in k for k in keimena)


def test_akri_gonia_den_einai_akri(tmp_path: Path) -> None:
    """Κάγκελο Γ: η γωνία δεν είναι άκρη, ακόμα κι αν ένας τοίχος είναι 20 εκ. πιο πέρα."""
    # δεύτερο σκέλος κάθετο, στο x = 3,00 (από το kagkelo με εναλλαγή x ↔ y)
    katheto = [(x0, y0, z0, x1, y1, z1) for (y0, x0, z0, y1, x1, z1) in kagkelo(y=3.0, x0=0.0, x1=1.95)]
    toixoi = {"T": [(3.20, 0.0, 0.0, 3.40, 2.5, 2.6)]}
    assert _akri(tmp_path, toixoi, {"K1": kagkelo(x0=0.0, x1=3.0) + katheto}) == []


def test_akri_koupasti_skalas_xoris_elegxo(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, {"K1": kagkelo()}, toixoi={"T": [TOIXOS_20]}, eidos="HANDRAIL")
    evr = _evr(elegxos(ifc).dedomena["kagkela"][0])
    assert "KAG-AKRI-KENO" not in evr and "KAG-AKRI-ELEFTHERI" not in evr


def test_akri_kekklimeni_sfina(tmp_path: Path) -> None:
    """Κεκλιμένη σφήνα (σκάλα / ράμπα / σοφίτα): 3 εκ. από την άκρη με ύψος 0,20, ανεβαίνει ως 2,60 στα 0,80.
    Κάθε τρίγωνο κόβεται στη φέτα· στο +1,0 η σφήνα απέχει ~0,29 ⇒ κενό ~34 εκ. από την πρώτη ράβδο."""
    import re

    p = ftiaxe(tmp_path, {"K1": kagkelo()})
    f = ifcopenshell.open(str(p))
    orofos: Any = f.by_type("IfcBuildingStorey")[0]
    soma: Any = next(c for c in f.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier == "Body")
    e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="Sfina")
    ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
    ifcopenshell.api.geometry.edit_object_placement(f, product=e)
    v = [
        (-0.03, 1.0, 0.0), (-0.80, 1.0, 0.0), (-0.80, 1.0, 2.6), (-0.03, 1.0, 0.2),
        (-0.03, 2.5, 0.0), (-0.80, 2.5, 0.0), (-0.80, 2.5, 2.6), (-0.03, 2.5, 0.2),
    ]  # fmt: skip
    fa: list[Any] = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    rep = ifcopenshell.api.geometry.add_mesh_representation(f, context=soma, vertices=[v], faces=[fa])
    ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
    f.write(str(p))
    a = elegxos(p)
    assert a.periexomeno == elegxos(p, ola_ta_domika=True).periexomeno
    keimena = [x["keimeno"] for g in a.dedomena["kagkela"] for x in g["evrimata"] if x["kodikos"] == "KAG-AKRI-KENO"]
    assert len(keimena) == 1 and "(0.00, 1.95)" in keimena[0]
    m = re.search(r"κενό ([0-9.]+) εκ\.", keimena[0])
    assert m is not None and float(m.group(1)) == pytest.approx(33.0, abs=2.0)  # 32,1: φέτα +0,95–1,00


def test_akri_kagkelo_kata_y(tmp_path: Path) -> None:
    """Κάγκελο κατά τον άξονα y, χωρίς μάρμαρο: ίδιο κενό 25 εκ. με το κατά x."""
    kat = [(y0, x0, z0, y1, x1, z1) for (x0, y0, z0, x1, y1, z1) in kagkelo(y=0.5)]
    p = ftiaxe(tmp_path, {"K1": kat}, toixoi={"T": [(0.0, -0.40, 0.0, 1.0, -0.20, 2.6)]}, marmaro=False)
    d = elegxos(p).dedomena
    keimena = [x["keimeno"] for g in d["kagkela"] for x in g["evrimata"] if x["kodikos"] == "KAG-AKRI-KENO"]
    assert len(keimena) == 1 and "κενό 25.0 εκ." in keimena[0]


def test_sympages_psilo_xoris_koupasti(tmp_path: Path) -> None:
    """Συμπαγής πλήρωση 1,30 μ. χωρίς κουπαστή από πάνω ⇒ σφάλμα· με κουπαστή από πάνω ⇒ όχι."""
    plirosi = (0.0, 1.93, 0.07, 3.0, 1.97, 1.37)
    g = _ena(tmp_path, [plirosi])
    assert "KAG-SYMPAGES" in _evr(g)
    assert "§3-4" in next(e["keimeno"] for e in g["evrimata"] if e["kodikos"] == "KAG-SYMPAGES")
    (tmp_path / "b").mkdir()
    kouapasti = (0.0, 1.91, 1.37, 3.0, 1.99, 1.42)
    assert "KAG-SYMPAGES" not in _evr(_ena(tmp_path / "b", [plirosi, kouapasti]))


def test_sympages_ypsilo_1_20_den_einai_sfalma(tmp_path: Path) -> None:
    plirosi = (0.0, 1.93, 0.07, 3.0, 1.97, 1.22)  # 1,19 μ. πάνω από το μάρμαρο (z = 0,03)
    assert "KAG-SYMPAGES" not in _evr(_ena(tmp_path, [plirosi]))


def test_xamilo_kagkelo_anaferei_ktiriodomiko(tmp_path: Path) -> None:
    """Το σφάλμα ύψους παραπέμπει στο ΦΕΚ Β΄ 3985/2023 άρθ. 13 §2 (όριο 1,00 m)."""
    import importlib

    ek = importlib.import_module("pagonis_bim.kagkela.elegxos")

    assert ek.PIGI_KTIRIODOMIKOS == "ΦΕΚ Β΄ 3985/2023 άρθ. 13"
    assert len(ek.PIGI_KTIRIODOMIKOS_SHA256) == 64
    assert (ek.YPSOS_MIN_M, ek.SYMPAGES_MAX_M, ek.KENO_KATAKORYFO_MAX_M, ek.KENO_ORIZONTIO_MAX_M) == (
        1.00,
        1.20,
        0.25,
        0.15,
    )
    g = _ena(tmp_path, kagkelo(z_panw=0.95))
    minima = [e["keimeno"] for e in g["evrimata"] if e["kodikos"] == "KAG-YPSOS"]
    assert minima and "ΦΕΚ Β΄ 3985/2023 άρθ. 13 §2" in minima[0]
