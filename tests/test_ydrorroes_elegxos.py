"""ΔΙΚ-01 έλεγχος: υδρορροές και σχάρες εξώστη, μόνο ανάγνωση και αναφορά (συνθετικό μοντέλο)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.guid
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.ydrorroes import diorthosi, elegxos
from pagonis_bim.ydrorroes.elegxos import ARXEIO, _meli_koufomatos, _z_edafous, epikyrosi, grapse, md_bytes
from test_ydrorroes import KATAKORYFO, ORIZONTIO, _klasiko, ftiaxe


def _kodikoi(a: Any) -> dict[str, int]:
    return dict(a.dedomena["synolo"]["ana_kodiko"])


def _pvc(p: Path, *, moufa: str | None = None) -> None:
    """Υλικό PVC στις κατακόρυφες υδρορροές (και, προαιρετικά, εξάρτημα με το όνομα ``moufa`` στον ίδιο όροφο)."""
    f = ifcopenshell.open(str(p))
    yliko = ifcopenshell.api.material.add_material(f, name="PVC-U")
    for e in f.by_type("IfcPipeSegment"):
        ifcopenshell.api.material.assign_material(f, products=[e], material=yliko)
    if moufa is not None:
        x = ifcopenshell.api.root.create_entity(f, ifc_class="IfcPipeFitting", name=moufa, predefined_type="JUNCTION")
        x.GlobalId = ifcopenshell.guid.compress(hashlib.md5(moufa.encode()).hexdigest())
        ifcopenshell.api.spatial.assign_container(f, products=[x], relating_structure=f.by_type("IfcBuildingStorey")[0])
    f.write(str(p))


def test_arxiko_montelo(tmp_path: Path) -> None:
    eis = _klasiko(tmp_path)
    sha_prin = hashlib.sha256(eis.read_bytes()).hexdigest()
    a = elegxos(eis, anatheorisi="P04")
    assert hashlib.sha256(eis.read_bytes()).hexdigest() == sha_prin  # η είσοδος δεν αλλάζει
    d = a.dedomena
    assert _kodikoi(a) == {"DIK-ASYNDETO": 1, "DIK-GONIA": 1, "DIK-KLISI": 1}
    assert d["synolo"]["apotelesma"] == "OXI" and d["synolo"]["sfalmata"] == 3
    (sxara,) = d["sxares"]
    assert sxara["orofos"] == "06" and not sxara["syndedemeni"] and not sxara["epafi_me_solina"]
    assert sxara["apostasi_katopsi_m"] == pytest.approx(1.2)
    gonia = next(x for x in d["euremata"] if x["kodikos"] == "DIK-GONIA")
    assert gonia["onomata"] == ["Ydr_H", "Ydr_V"] and gonia["gonia_moires"] == pytest.approx(90.0)
    klisi = next(x for x in d["euremata"] if x["kodikos"] == "DIK-KLISI")
    assert klisi["klisi_pct"] == 0.0
    assert d["pigi_ifc"]["sha256"] == sha_prin and d["pigi_ifc"]["anatheorisi"] == "P04"
    assert "κανένας σωλήνας" in next(x for x in d["euremata"] if x["kodikos"] == "DIK-ASYNDETO")["perigrafi"]


def test_meta_ti_diorthosi(tmp_path: Path) -> None:
    neo = diorthosi(_klasiko(tmp_path), tmp_path / "neo.ifc").arxeio
    a = elegxos(neo)
    d = a.dedomena
    assert d["euremata"] == [] and d["synolo"]["apotelesma"] == "NAI"
    (sxara,) = d["sxares"]
    assert sxara["syndedemeni"] and sxara["epafi_me_solina"] and sxara["systima"] == "Όμβρια"
    assert len(sxara["diadromi"]) >= 2
    (h,) = d["orizontia"]
    assert h["entos"] and h["klisi_pct"] == pytest.approx(2.0, abs=0.01)
    assert b"\xce\x9d\xce\x91\xce\x99" in md_bytes(a)  # «ΝΑΙ»


def test_xoris_systima(tmp_path: Path) -> None:
    neo = diorthosi(_klasiko(tmp_path), tmp_path / "neo.ifc").arxeio
    f = ifcopenshell.open(str(neo))
    for r in f.by_type("IfcRelAssignsToGroup"):
        f.remove(r)
    f.write(str(neo))
    a = elegxos(neo)
    assert _kodikoi(a) == {"DIK-SYSTIMA": 1}
    assert a.dedomena["synolo"]["apotelesma"] == "NAI"  # μόνο προειδοποίηση


def test_plaka_xoris_anoigma(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"Ydr_V": [(0.24, -0.03, -3.0, 0.36, 0.03, 0.5)]}, sxares={})
    a = elegxos(eis)
    (pl,) = [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-PLAKA"]
    assert pl["onomata"] == ["Ydr_V", "Plaka"] and pl["z_m"] == [-0.2, 0.0]


def test_enosi_xoris_moufa(tmp_path: Path) -> None:
    eis = ftiaxe(
        tmp_path,
        {"V1": [(1.44, -0.03, -3.0, 1.56, 0.03, -1.5)], "V2": [(1.44, -0.03, -1.5, 1.56, 0.03, -0.2)]},
        sxares={},
    )
    assert _kodikoi(elegxos(eis)) == {"DIK-ENOSI": 1}


def test_klisi_anapoda(tmp_path: Path) -> None:
    eis = _klasiko(tmp_path)
    f = ifcopenshell.open(str(eis))
    oriz = next(e for e in f.by_type("IfcPipeSegment") if e.Name == "Ydr_H")
    fs = oriz.Representation.Representations[0].Items[0]
    # το άκρο προς την κατακόρυφη (x = 1,5) σηκώνεται 3 εκ.: η κλίση πέφτει μακριά της
    fs.Coordinates.CoordList = [(x, y, z + 0.03 if x == ORIZONTIO[3] else z) for x, y, z in fs.Coordinates.CoordList]
    f.write(str(eis))
    a = elegxos(eis)
    (h,) = a.dedomena["orizontia"]
    assert h["entos"] and h["pros_katakoryfi"] is False
    (k,) = [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-KLISI"]
    assert "μακριά" in k["perigrafi"]


def test_diastoli_pvc(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"Ydr_V": [KATAKORYFO]}, sxares={})
    _pvc(eis)
    a = elegxos(eis)
    (x,) = a.dedomena["euremata"]
    assert x["kodikos"] == "DIK-DIASTOLI" and x["orofos"] == "06"
    _pvc(eis, moufa="Μούφα διαστολής DN110")
    assert elegxos(eis).dedomena["euremata"] == []


def test_diastoli_me_anafora_orofou(tmp_path: Path) -> None:
    """#519: η μούφα διαστολής μετρά στον όροφο όπου περιέχεται ΚΑΙ σε όσους την αναφέρουν."""
    eis = ftiaxe(tmp_path, {"Ydr_V": [KATAKORYFO]}, sxares={})
    _pvc(eis, moufa="Μούφα διαστολής DN110")
    f = ifcopenshell.open(str(eis))
    (_o06,) = f.by_type("IfcBuildingStorey")
    o07 = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="07")
    o07.GlobalId = ifcopenshell.guid.compress(hashlib.md5(b"07").hexdigest())
    (moufa,) = [x for x in f.by_type("IfcPipeFitting") if "διαστολ" in (x.Name or "")]
    ifcopenshell.api.spatial.assign_container(f, products=[moufa], relating_structure=o07)
    f.write(str(eis))
    (x,) = elegxos(eis).dedomena["euremata"]
    assert x["kodikos"] == "DIK-DIASTOLI" and x["orofos"] == "06"
    f = ifcopenshell.open(str(eis))
    (moufa,) = [x for x in f.by_type("IfcPipeFitting") if "διαστολ" in (x.Name or "")]
    ifcopenshell.api.spatial.reference_structure(
        f, products=[moufa], relating_structure=next(o for o in f.by_type("IfcBuildingStorey") if o.Name == "06")
    )
    f.write(str(eis))
    a = elegxos(eis)
    assert a.dedomena["euremata"] == []
    assert "IfcRelReferencedInSpatialStructure" in a.dedomena["parametroi"]["pigi_diastolis"]


def test_xiliosta(tmp_path: Path) -> None:
    a = elegxos(_klasiko(tmp_path, onoma="m.ifc"))
    b = elegxos(_klasiko(tmp_path, mm=True, onoma="mm.ifc"))
    assert _kodikoi(a) == _kodikoi(b)
    assert a.dedomena["sxares"][0]["apostasi_katopsi_m"] == b.dedomena["sxares"][0]["apostasi_katopsi_m"]


def test_ntetermenistiko_kai_grapse(tmp_path: Path) -> None:
    eis = _klasiko(tmp_path)
    a, b = elegxos(eis), elegxos(eis)
    assert a.json_bytes == b.json_bytes
    grammena = grapse(a, tmp_path / "ek")
    assert [p.name for p in grammena] == [ARXEIO, "ydrorroes_elegxos.md", f"{ARXEIO}.sha256"]
    assert grammena[2].read_text(encoding="utf-8").split()[0] == hashlib.sha256(a.json_bytes).hexdigest()
    epikyrosi(json.loads(grammena[0].read_bytes()))
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "Public" / "ek")


def test_parakampsi_kai_lathos(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"Gamma": [(5.0, 0.0, -0.3, 6.5, 0.1, -0.2), (5.0, 0.1, -0.3, 5.1, 0.6, -0.2)]})
    a = elegxos(eis)
    assert [p["aitia"] for p in a.dedomena["parakampsi"]] == ["OXI-KOUTI"]
    assert a.dedomena["sxares"][0]["ydrorroi"] is None
    assert b"\xce\x94\xce\xb5\xce\xbd" in md_bytes(a)  # «Δεν ελέγχθηκαν»
    with pytest.raises(ValueError, match="κλίση"):
        elegxos(eis, klisi=0.0)


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = _klasiko(tmp_path)
    assert main(["ydrorroes-elegxos", str(eis), str(tmp_path / "ek"), "--klisi", "0.03", "--anatheorisi", "P04"]) == 1
    out = capsys.readouterr().out
    assert "αποτέλεσμα OXI" in out and "σφάλματα 3" in out
    d = json.loads((tmp_path / "ek" / ARXEIO).read_text(encoding="utf-8"))
    assert d["parametroi"]["elaxisti_klisi"] == 0.03 and d["pigi_ifc"]["anatheorisi"] == "P04"
    assert main(["ydrorroes-elegxos", str(tmp_path / "den_yparxei.ifc"), str(tmp_path / "ek2")]) == 2
    assert "ydrorroes-elegxos" in capsys.readouterr().err


def test_cli_kodikoi_exodou(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """#234: 1 όταν υπάρχουν σφάλματα· 2 για μη-IFC είσοδο, public και υπάρχουσα έξοδο (--force την αντικαθιστά)."""
    eis = _klasiko(tmp_path)
    ek = tmp_path / "ek"
    assert main(["ydrorroes-elegxos", str(eis), str(ek)]) == 1
    capsys.readouterr()
    assert main(["ydrorroes-elegxos", str(eis), str(ek)]) == 2  # υπάρχει ήδη
    assert "--force" in capsys.readouterr().err
    assert main(["ydrorroes-elegxos", str(eis), str(ek), "--force"]) == 1
    mi_ifc = tmp_path / "keno.ifc"
    mi_ifc.write_text("δεν είναι IFC\n", encoding="utf-8")
    assert main(["ydrorroes-elegxos", str(mi_ifc), str(tmp_path / "ek3")]) == 2
    capsys.readouterr()
    public = tmp_path / "public" / "ek"
    assert main(["ydrorroes-elegxos", str(tmp_path / "den_yparxei.ifc"), str(public)]) == 2
    assert "public" in capsys.readouterr().err  # ο έλεγχος γίνεται πριν από την ανάλυση
    assert not public.exists()


def test_stili_keno_kai_akro(tmp_path: Path) -> None:
    """ΥΔΡ-02 (#186): κενό 0,4 μ. ανάμεσα σε δύο κατακόρυφα κομμάτια της ίδιας στήλης· το κάτω άκρο μένει ελεύθερο."""
    panw = (1.44, -0.03, -1.2, 1.56, 0.03, -0.20)
    kato = (1.44, -0.03, -3.0, 1.56, 0.03, -1.6)
    a = elegxos(ftiaxe(tmp_path, {"Ydr_V1": [kato], "Ydr_V2": [panw]}))
    keno = [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-STILI-KENO"]
    assert len(keno) == 1 and keno[0]["kenos_m"] == pytest.approx(0.4) and keno[0]["varytita"] == "sfalma"
    akro = [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-STILI-AKRO"]
    assert akro == []  # καταλήγει κάτω από τον όροφο (έδαφος): όχι προειδοποίηση


def test_etics_mesa_kai_apostasi(tmp_path: Path) -> None:
    """ΥΔΡ-02 (#186): σωλήνας μέσα στη μόνωση = σφάλμα· 1 εκ. από αυτή = προειδοποίηση· 10 εκ. = εντάξει."""
    kato = (1.44, -0.03, -3.0, 1.56, 0.03, -1.6)
    for onoma, mon, kodikos in (
        ("a", (1.40, -0.20, -3.0, 1.60, 0.20, -1.6), "DIK-ETICS-MESA"),
        ("b", (1.57, -0.20, -3.0, 1.77, 0.20, -1.6), "DIK-ETICS-APOSTASI"),
        ("c", (1.66, -0.20, -3.0, 1.86, 0.20, -1.6), None),
    ):
        d = tmp_path / onoma
        d.mkdir()
        a = elegxos(ftiaxe(d, {"Ydr_V1": [kato]}, monoseis={"MONOSI_ETICS": mon}))
        kk = {x["kodikos"] for x in a.dedomena["euremata"] if x["kodikos"].startswith("DIK-ETICS")}
        assert kk == ({kodikos} if kodikos else set()), onoma


def test_etics_gonia_gamma(tmp_path: Path) -> None:
    """Μόνωση σε γωνία Γ (κουτί 2 × 2 μ., παλιά αγνοούνταν σιωπηλά): απόσταση από το πραγματικό πλέγμα."""
    gamma = [(0.0, 0.0, -3.0, 2.0, 0.1, -1.6), (1.9, 0.1, -3.0, 2.0, 2.0, -1.6)]  # δύο σκέλη, κοινή έδρα
    for onoma, (x, y), kodikos in (
        ("mesa", (1.95, 1.0), "DIK-ETICS-MESA"),
        ("konta", (2.04, 1.0), "DIK-ETICS-APOSTASI"),  # 1 εκ. έξω από το σκέλος
        ("kentro_koutiou", (1.0, 1.0), None),  # μέσα στο AABB, 0,9 μ. από το πλέγμα
        ("gonia_exo", (1.0, -0.04), "DIK-ETICS-APOSTASI"),  # 1 εκ. κάτω από το άλλο σκέλος
    ):
        d = tmp_path / onoma
        d.mkdir()
        sol = (x - 0.03, y - 0.03, -3.0, x + 0.03, y + 0.03, -1.6)
        a = elegxos(ftiaxe(d, {"Ydr_V1": [sol]}, monoseis={"MONOSI_ETICS": gamma}))
        kk = {e["kodikos"] for e in a.dedomena["euremata"] if e["kodikos"].startswith("DIK-ETICS")}
        assert kk == ({kodikos} if kodikos else set()), onoma
        if kodikos == "DIK-ETICS-APOSTASI":
            e = next(e for e in a.dedomena["euremata"] if e["kodikos"] == kodikos)
            assert e["apostasi_m"] == pytest.approx(0.01, abs=1e-3), onoma


_ANO = (1.44, -0.03, 1.5, 1.56, 0.03, 2.9)  # κατακόρυφο κομμάτι ψηλά πάνω από το έδαφος


def _akra(a: Any) -> list[dict[str, Any]]:
    return [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-STILI-AKRO"]


def test_stili_akro_thetiko(tmp_path: Path) -> None:
    """Στήλη που καταλήγει στον αέρα (1,5 μ. πάνω από το έδαφος, τίποτα από κάτω) → προειδοποίηση."""
    a = elegxos(ftiaxe(tmp_path, {"Ydr_V": [_ANO]}, sxares={}))
    akra = _akra(a)
    assert len(akra) == 1 and akra[0]["varytita"] == "proeidopoiisi" and akra[0]["kato_z_m"] == pytest.approx(1.5)


def test_stili_akro_arnitiko_sxara(tmp_path: Path) -> None:
    """Σχάρα ακριβώς στο κάτω άκρο της στήλης → καμία προειδοποίηση."""
    sxara = (1.40, -0.10, 1.48, 1.60, 0.10, 1.5)
    assert _akra(elegxos(ftiaxe(tmp_path, {"Ydr_V": [_ANO]}, sxares={"Sx": sxara}))) == []


def test_stili_keno_me_exartima(tmp_path: Path) -> None:
    """Κενό 0,4 μ. αλλά με εξάρτημα ανάμεσα → όχι DIK-STILI-KENO."""
    kato = (1.44, -0.03, -3.0, 1.56, 0.03, -1.6)
    panw = (1.44, -0.03, -1.2, 1.56, 0.03, -0.2)
    moufa = (1.40, -0.08, -1.65, 1.60, 0.08, -1.15)
    a = elegxos(ftiaxe(tmp_path, {"V1": [kato], "V2": [panw]}, exartimata={"Moufa": moufa}))
    assert [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-STILI-KENO"] == []


def test_edafos_me_ypogeio(tmp_path: Path) -> None:
    """Με υπόγειο (Elevation −3) το έδαφος είναι ο όροφος πιο κοντά στο 0, όχι το χαμηλότερο."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="P")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    for onoma, z in (("YP", -3.0), ("ISO", 0.0), ("A", 3.0)):
        o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma)
        o.Elevation = z
    assert _z_edafous(f) == 0.0


def test_ydrorroi_mprosta_se_anoigma(tmp_path: Path) -> None:
    """ΥΔΡ-02 (#186): κατακόρυφη (x 1,44–1,56, y ±0,03, z −3,0…−1,6) μπροστά από παράθυρο / πόρτα."""
    kato = (1.44, -0.03, -3.0, 1.56, 0.03, -1.6)
    for onoma, klasi, kouti, anamenetai in (
        ("parathyro", "IfcWindow", (1.0, 0.10, -2.5, 2.2, 0.16, -1.0), True),  # 7 εκ. πίσω από τον σωλήνα
        ("porta", "IfcDoor", (0.9, -0.40, -3.2, 1.8, -0.34, -1.0), True),  # από την άλλη πλευρά
        ("dipla", "IfcWindow", (1.60, 0.10, -2.5, 2.6, 0.16, -1.0), False),  # το πλάτος ξεκινά 4 εκ. μετά
        ("makria", "IfcWindow", (1.0, 0.80, -2.5, 2.2, 0.86, -1.0), False),  # 0,77 μ. από τον σωλήνα
        ("psila", "IfcWindow", (1.0, 0.10, -1.0, 2.2, 0.16, 0.5), False),  # πάνω από το κομμάτι
        ("mesa", "IfcWindow", (1.30, -0.15, -2.5, 1.70, 0.15, -1.0), True),  # ο σωλήνας μέσα στο κούφωμα: απόσταση 0
    ):
        d = tmp_path / onoma
        d.mkdir()
        a = elegxos(ftiaxe(d, {"Ydr_V1": [kato]}, koufomata={"K1": (klasi, kouti)}))
        ev = [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-ANOIGMA"]
        assert bool(ev) is anamenetai, onoma
        if ev:
            assert ev[0]["varytita"] == "proeidopoiisi" and ev[0]["onomata"] == ["Ydr_V1", "K1"]
            assert ("πόρτα" in ev[0]["perigrafi"]) is (klasi == "IfcDoor")
        assert a.dedomena["parametroi"]["bathos_mprosta_anoigmatos_m"] == 0.5
        epikyrosi(a.dedomena)


def test_anoigma_apostasi(tmp_path: Path) -> None:
    kato = (1.44, -0.03, -3.0, 1.56, 0.03, -1.6)
    a = elegxos(
        ftiaxe(tmp_path, {"Ydr_V1": [kato]}, koufomata={"K1": ("IfcWindow", (1.0, 0.13, -2.5, 2.2, 0.19, -1.0))})
    )
    (ev,) = [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-ANOIGMA"]
    assert ev["apostasi_m"] == pytest.approx(0.10, abs=1e-3)  # παρειά σωλήνα 0,03 → παράθυρο 0,13


def test_anoigma_syntheto_kai_pollaplo(tmp_path: Path) -> None:
    """Κούφωμα χωρίς γεωμετρία μετρά με τα μέρη του· ένα πλέγμα με πόρτες σε δύο όψεις (βάθος > 1 μ.) παρακάμπτεται."""
    kato = (1.44, -0.03, -3.0, 1.56, 0.03, -1.6)
    d = tmp_path / "s"
    d.mkdir()
    meri = [
        (1.0, 0.10, -2.5, 1.05, 0.16, -1.0),
        (2.15, 0.10, -2.5, 2.2, 0.16, -1.0),
        (1.05, 0.12, -2.5, 2.15, 0.14, -1.0),
    ]
    a = elegxos(ftiaxe(d, {"Ydr_V1": [kato]}, syntheta={"Syntheto": ("IfcWindow", meri)}))
    (ev,) = [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-ANOIGMA"]
    assert ev["onomata"] == ["Ydr_V1", "Syntheto"] and ev["apostasi_m"] == pytest.approx(0.07, abs=1e-3)
    d = tmp_path / "p"
    d.mkdir()
    poll = [(1.0, 0.10, -2.5, 2.2, 0.16, -1.0), (1.0, 3.0, -2.5, 2.2, 3.06, -1.0)]
    a = elegxos(ftiaxe(d, {"Ydr_V1": [kato]}, koufomata={"Portes": ("IfcDoor", poll)}))
    assert not [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-ANOIGMA"]
    assert [(x["onoma"], x["aitia"]) for x in a.dedomena["parakampsi"]] == [("Portes", "KOUFOMA-POLLAPLO")]
    assert a.dedomena["parametroi"]["megisto_bathos_koufomatos_m"] == 1.0

    # σύνθετο κούφωμα: μέρη με αρχή τοποθέτησης (0, 0)· μακριά από κάθε κατακόρυφη δεν πλεγματοποιείται
    f = ifcopenshell.open(str(tmp_path / "s" / "ydr.ifc"))
    (syn,) = f.by_type("IfcWindow")
    assert len(_meli_koufomatos(syn, np.array([[1.5, 0.0]]), 1.0) or []) == 3
    assert _meli_koufomatos(syn, np.array([[2.6, 0.0]]), 1.0) is None  # > 0,50 + 2,00 μ.
    assert _meli_koufomatos(syn, np.empty((0, 2)), 1.0) is None


def test_anoigma_tzami_kai_kasa(tmp_path: Path) -> None:
    """Σύνθετο κούφωμα με υαλοπίνακα: μετρά ο υαλοπίνακας (όχι τα πλαίσια) + 10 εκ. κάσα ανά πλευρά."""
    kato = (1.44, -0.03, -3.0, 1.56, 0.03, -1.6)
    f = ifcopenshell.open(str(ftiaxe(tmp_path, {"Ydr_V1": [kato]}, syntheta={"S": ("IfcWindow", [_TZAMI, _KASA])})))
    (syn,) = f.by_type("IfcWindow")
    meros = f.by_type("IfcMember")[0]
    ifcopenshell.api.root.reassign_class(f, product=meros, ifc_class="IfcPlate")
    (plaka,) = f.by_type("IfcPlate")
    assert [m.Name for m in _meli_koufomatos(syn, np.array([[1.5, 0.0]]), 1.0) or []] == [plaka.Name]
    f.write(str(tmp_path / "t.ifc"))
    a = elegxos(tmp_path / "t.ifc")
    assert a.dedomena["parametroi"]["platos_kasas_m"] == 0.1
    assert [x["kodikos"] for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-ANOIGMA"] == ["DIK-ANOIGMA"]


_TZAMI = (1.62, 0.10, -2.5, 2.2, 0.16, -1.0)  # ο υαλοπίνακας ξεκινά 6 εκ. μετά τον σωλήνα· με την κάσα τον καλύπτει
_KASA = (3.0, 0.10, -2.5, 3.1, 0.16, -1.0)  # πλαίσιο μακριά (δεν μετρά όταν υπάρχει υαλοπίνακας)


def _stegi(p: Path, onoma: str, kl: float = 0.2, x0: float = 5.0) -> None:
    """Στέγη-σφήνα 4 × 4 μ. (πάχος 0,2 μ.): χαμηλή ακμή στο x = ``x0`` (z = 3), ανεβαίνει με κλίση ``kl``."""
    f = ifcopenshell.open(str(p))
    soma = next(c for c in f.by_type("IfcGeometricRepresentationSubContext"))
    z1 = 3.0 + 4 * kl
    v = [
        (x0, 0.0, 2.8), (x0 + 4, 0.0, 2.8 + 4 * kl), (x0 + 4, 4.0, 2.8 + 4 * kl), (x0, 4.0, 2.8),
        (x0, 0.0, 3.0), (x0 + 4, 0.0, z1), (x0 + 4, 4.0, z1), (x0, 4.0, 3.0),
    ]  # fmt: skip
    tri = [
        (1, 3, 2),
        (1, 4, 3),
        (5, 6, 7),
        (5, 7, 8),
        (1, 2, 6),
        (1, 6, 5),
        (2, 3, 7),
        (2, 7, 6),
        (3, 4, 8),
        (3, 8, 7),
        (4, 1, 5),
        (4, 5, 8),
    ]
    e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSlab", name=onoma, predefined_type="ROOF")
    e.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma.encode()).hexdigest())
    ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=f.by_type("IfcBuildingStorey")[0])
    ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=False)
    fs = f.create_entity(
        "IfcTriangulatedFaceSet",
        Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
        Closed=True,
        CoordIndex=tri,
    )
    rep = f.create_entity(
        "IfcShapeRepresentation", ContextOfItems=soma, RepresentationIdentifier="Body",
        RepresentationType="Tessellation", Items=[fs],
    )  # fmt: skip
    ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
    f.write(str(p))


def test_koilada_xoris_exodo(tmp_path: Path) -> None:
    """ΥΔΡ-02 (#186): η κοιλάδα της στέγης (x = 5) δεν έχει υδρορροή ή σχάρα κοντά → DIK-KOILADA (προειδοποίηση)."""
    makria = {"Sxara_makria": (0.0, 1.9, 2.9, 0.2, 2.1, 3.1)}  # στο ύψος της κοιλάδας, αλλά 4,8 μ. μακριά
    p = ftiaxe(tmp_path, {"Ydr_H": [ORIZONTIO], "Ydr_V": [KATAKORYFO]}, sxares=makria)
    _stegi(p, "Stegi")
    a = elegxos(p)
    k = [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-KOILADA"]
    assert len(k) == 1 and k[0]["varytita"] == "proeidopoiisi" and k[0]["onomata"] == ["Stegi"]
    assert k[0]["klisi_pct"] == pytest.approx(20.0) and k[0]["z_m"] == [3.0]
    assert "apostasi_m" in k[0] and k[0]["apostasi_m"] > 1.0
    assert a.dedomena["parametroi"]["aktina_exodou_koilados_m"] == 1.0
    assert "DIK-KOILADA" in md_bytes(a).decode()


def test_koilada_me_exodo_kai_xoris_klisi(tmp_path: Path) -> None:
    """Σχάρα στην ακμή της κοιλάδας → κανένα εύρημα· στέγη με οριζόντια άνω επιφάνεια δεν ελέγχεται."""
    sxara = (4.9, 1.9, 2.9, 5.1, 2.1, 3.1)
    p = ftiaxe(tmp_path, {"Ydr_H": [ORIZONTIO], "Ydr_V": [KATAKORYFO]}, sxares={"Sxara_stegis": sxara})
    _stegi(p, "Stegi")
    assert "DIK-KOILADA" not in _kodikoi(elegxos(p))


def test_koilada_dome_orizontio(tmp_path: Path) -> None:
    p = ftiaxe(tmp_path, {"Ydr_H": [ORIZONTIO], "Ydr_V": [KATAKORYFO]})
    _stegi(p, "Domatos", kl=0.0)
    assert "DIK-KOILADA" not in _kodikoi(elegxos(p))
