"""ΡΟΗ-3D-09: το IFC απέναντι στις αποφάσεις του έργου (μόνο συνθετικά, δύο διαφορετικά κτίρια)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.apofaseis import (
    ANAMENETAI,
    DEN_ELEGXETAI,
    PARAVIAZETAI,
    TIREITAI,
    diavase_apofaseis,
    elegxe,
    sygkrine_ekdoseis,
)
from pagonis_bim.cli import main
from test_dxf3d import _pset
from test_ids import ftiaxe_ids
from test_symfiliosi import Mont

EXOSTIS = {"klaseis": ["IfcSlab"], "onoma": "ΕΞ*", "perioxi": {"x": [1.0, 5.0], "y": [8.0, 10.0]}}


def _ktirio(p: Path, vathos: float = 1.5, dexia: bool = True, layer: str = "ΦΕΡΩΝ") -> Path:
    """Δύο όροφοι, συμμετρικοί εξώστες γύρω από το x = 10, πλάκα σχήματος Γ."""
    m = Mont([("1", 0.0), ("2", 3.0)])
    ola = []
    for o, z in (("1", 0.0), ("2", 3.0)):
        ola.append(m.stoixeio("IfcSlab", f"ΠΛ{o}", o, [(0, 0, z - 0.2, 20, 4, z), (0, 4, z - 0.2, 8, 8, z)]))
        ola.append(m.stoixeio("IfcSlab", f"ΕΞ{o}Α", o, [(2, 8, z - 0.15, 5, 8 + vathos, z)]))
        ola.append(m.stoixeio("IfcRailing", f"ΚΑΓΚ{o}", o, [(2, 9.45, z, 5, 9.5, z + 1)]))
        if dexia:
            ola.append(m.stoixeio("IfcSlab", f"ΕΞ{o}Δ", o, [(15, 8, z - 0.15, 18, 8 + vathos, z)]))
    m.f.create_entity(
        "IfcPresentationLayerAssignment", Name=layer, AssignedItems=[e.Representation.Representations[0] for e in ola]
    )
    return m.grapse(p)


def _apofasi(n: int, **kw: Any) -> dict[str, Any]:
    pigi = {"apo": "Μηχανικός Χ", "pote": f"2030-01-{n:02d}T10:00", "logia": "έτσι"}
    return {"kodikos": f"ΑΠ-{n:03d}", "titlos": f"απόφαση {n}", "pigi": pigi, "ktiria": ["Χ"], **kw}


def _geom(**kw: Any) -> dict[str, Any]:
    return {"eidos": "geometria", "epilogi": EXOSTIS, **kw}


def _arxeio(p: Path, *apofaseis: dict[str, Any], **ktirio: Any) -> Path:
    d = {
        "ekdosi_sxhmatos": "1.0",
        "egkrinoun": ["Μηχανικός Χ"],
        "ktiria": {"Χ": {"axonas_symmetrias": {"x": 10.0}, **ktirio}},
        "apofaseis": list(apofaseis),
    }
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return p


def test_anamenetai_mono_prin_apo_tin_ekdosi_tis(tmp_path: Path) -> None:
    lathos, sosto = {"platos_y": 1.2}, {"platos_y": 1.5}
    a = _arxeio(
        tmp_path / "a.json",
        _apofasi(1, mpainei_se="μεγάλη", elegxoi=[_geom(orofoi=["1"], metra=lathos)]),
        _apofasi(2, mpainei_se="μεγάλη", elegxoi=[_geom(orofoi=["1"], metra=sosto)]),
        _apofasi(3, mpainei_se="μεγάλη", den_elegxetai="λόγος"),
        _apofasi(4, mpainei_se="πρόχειρη", elegxoi=[_geom(orofoi=["1"], metra=lathos)]),
        _apofasi(5, elegxoi=[_geom(orofoi=["1"], metra=lathos)]),
    )
    d = json.loads(a.read_text(encoding="utf-8"))
    ifc = {"Χ": _ktirio(tmp_path / "k.ifc")}
    with pytest.raises(ValueError, match="δεν είναι στις ekdoseis"):
        diavase_apofaseis(a)
    a.write_text(json.dumps({**d, "ekdoseis": ["πρόχειρη", "μεγάλη"]}, ensure_ascii=False), encoding="utf-8")
    ap = diavase_apofaseis(a)

    def kat(ekdosi: str | None) -> list[str]:
        return [x["katastasi"] for x in elegxe(ap, ifc, 1, ekdosi)["apofaseis"]]

    # ακόμη κι αν το μέτρο βγαίνει ήδη σωστό, πριν από την έκδοσή της δεν γράφεται «τηρείται»
    assert kat("πρόχειρη") == [ANAMENETAI, ANAMENETAI, DEN_ELEGXETAI, PARAVIAZETAI, PARAVIAZETAI]
    # στην έκδοσή της, ή όταν δεν δηλωθεί έκδοση, η χαλάρωση δεν ισχύει
    assert kat("μεγάλη") == kat(None) == [PARAVIAZETAI, TIREITAI, DEN_ELEGXETAI, PARAVIAZETAI, PARAVIAZETAI]
    with pytest.raises(ValueError, match="άγνωστη έκδοση"):
        kat("άλλη")


def _trexe(tmp: Path, ifc: Path, *apofaseis: dict[str, Any], **ktirio: Any) -> list[dict[str, Any]]:
    a = diavase_apofaseis(_arxeio(tmp / "a.json", *apofaseis, **ktirio))
    r: list[dict[str, Any]] = elegxe(a, {"Χ": ifc}, 1)["apofaseis"]
    return r


METRA = {"platos_x": 3.0, "platos_y": 1.5, "embado": 4.5, "x_min": 2.0, "x_max": 5.0}


def test_idia_apofasi_tireitai_kai_meta_paraviazetai(tmp_path: Path) -> None:
    ap = _apofasi(1, elegxoi=[_geom(orofoi=["1", "2"], kai_symmetriko=True, plithos=1, metra=METRA)])
    r = _trexe(tmp_path, _ktirio(tmp_path / "ok.ifc"), ap)[0]
    assert r["katastasi"] == TIREITAI and len(r["meri"]) == 4  # δύο όροφοι, δύο πλευρές
    # ο εξώστης ξαναγύρισε στο παλιό βάθος
    r = _trexe(tmp_path, _ktirio(tmp_path / "pisw.ifc", vathos=1.9), ap)[0]
    assert r["katastasi"] == PARAVIAZETAI
    assert "πλάτος κατά y 1,9, η απόφαση λέει 1,5" in r["meri"][0]["logoi"][0]
    # η μία πλευρά χάθηκε: η συμμετρία την πιάνει
    r = _trexe(tmp_path, _ktirio(tmp_path / "misos.ifc", dexia=False), ap)[0]
    assert [m["katastasi"] for m in r["meri"]] == [TIREITAI, PARAVIAZETAI] * 2


def test_den_prepei_na_yparxei_kai_plaka_se_gama(tmp_path: Path) -> None:
    ifc = _ktirio(tmp_path / "k.ifc")
    # η γωνία που λείπει από την πλάκα Γ είναι μέσα στο κουτί της, όχι στο σχήμα
    keni = {"klaseis": ["IfcSlab"], "perioxi": {"x": [10.0, 14.0], "y": [5.0, 7.0]}}
    gemati = {"klaseis": ["IfcRailing"], "perioxi": {"x": [2.0, 5.0], "z": [0.5, 0.9]}}
    r = _trexe(
        tmp_path,
        ifc,
        _apofasi(1, elegxoi=[_geom(epilogi=keni, orofoi=["2"], plithos=0)]),
        _apofasi(2, elegxoi=[_geom(epilogi=gemati, orofoi=["2"], plithos=0)]),  # z από τη στάθμη του ορόφου
        _apofasi(3, elegxoi=[_geom(orofoi=["7"], plithos=1)]),
        _apofasi(4, elegxoi=[_geom(orofoi=["1"], metra={"embado": {"max": 4.0}})]),
    )
    assert [x["katastasi"] for x in r] == [TIREITAI, PARAVIAZETAI, PARAVIAZETAI, PARAVIAZETAI]


def test_strammeno_ktirio_me_diki_tou_arxi(tmp_path: Path) -> None:
    """Δεύτερο κτίριο: άξονες στραμμένοι 90°, άλλη αρχή, συμμετρία κατά y."""
    m = Mont([("ΙΣ", 0.5)])
    # τοπικό (x, y) → IFC (100 − y, 50 + x)
    for n, y in (("Π1", 1.0), ("Π2", 6.0)):
        m.stoixeio("IfcDoor", n, "ΙΣ", [(100 - y - 1.0, 53, 0.5, 100 - y, 53.2, 2.7)])
    thyra = {"klaseis": ["IfcDoor"], "perioxi": {"y": [0.5, 2.5]}}
    metra = {"platos_y": 1.0, "ypsos": 2.2, "y_min": 1.0, "y_max": 2.0, "x_min": 3.0, "z_min": 0.0}
    ap = _apofasi(1, elegxoi=[_geom(epilogi=thyra, orofoi=["ΙΣ"], kai_symmetriko=True, plithos=1, metra=metra)])
    thesi = {"arxi": [100.0, 50.0], "strofi_moires": 90.0, "axonas_symmetrias": {"y": 4.0}}
    r = _trexe(tmp_path, m.grapse(tmp_path / "s.ifc"), ap, **thesi)[0]
    assert r["katastasi"] == TIREITAI, r


def test_epilogi_me_idiotita_kai_paxos(tmp_path: Path) -> None:
    m = Mont([("1", 0.0)])
    for n, x, paxos in (("Τ1", 0.0, 0.25), ("Τ2", 5.0, 0.3)):
        e = m.stoixeio("IfcWall", n, "1", [(x, 0, 0, x + paxos, 2, 3)])
        _pset(m, e, "Στατικά", Μέλος=n.replace("Τ", "Κ"))
    ifc = m.grapse(tmp_path / "x.ifc")
    ap = [
        _apofasi(n, elegxoi=[_geom(epilogi={"idiotites": {"Στατικά": {"Μέλος": f"Κ{n}"}}}, metra={"paxos": 0.3})])
        for n in (1, 2, 3)
    ]
    r = _trexe(tmp_path, ifc, *ap)
    assert [x["katastasi"] for x in r] == [PARAVIAZETAI, TIREITAI, PARAVIAZETAI]
    assert "πάχος 0,25, η απόφαση λέει 0,3" in r[0]["meri"][0]["logoi"][0]
    assert "δεν βρέθηκε" in r[2]["meri"][0]["logoi"][0]


def test_layers(tmp_path: Path) -> None:
    ap = _apofasi(1, elegxoi=[{"eidos": "layers", "epitrepta": ["ΦΕΡΩΝ"]}])
    assert _trexe(tmp_path, _ktirio(tmp_path / "a.ifc"), ap)[0]["katastasi"] == TIREITAI
    r = _trexe(tmp_path, _ktirio(tmp_path / "b.ifc", layer="ΑΛΛΟ"), ap)[0]
    assert r["katastasi"] == PARAVIAZETAI and "«ΑΛΛΟ», 8 στοιχεία" in r["meri"][0]["logoi"][0]
    m = Mont([("1", 0.0)])
    m.stoixeio("IfcWall", "Τ", "1", [(0, 0, 0, 1, 1, 1)])
    assert _trexe(tmp_path, m.grapse(tmp_path / "c.ifc"), ap)[0]["meri"][0]["logoi"] == ["1 στοιχεία χωρίς layer"]


def test_amfivolia_den_ginetai_tireitai(tmp_path: Path) -> None:
    m = Mont([("1", 0.0)])
    e = m.stoixeio("IfcSlab", "ΕΞ1", "1", [(2, 8, 0, 5, 9.5, 0.2)])
    e.Representation = None
    ifc = m.grapse(tmp_path / "x.ifc")
    r = _trexe(
        tmp_path,
        ifc,
        _apofasi(1, elegxoi=[_geom(orofoi=["1"], plithos=0)]),
        _apofasi(2, den_elegxetai="αφορά τη διαδικασία"),
        _apofasi(
            3, elegxoi=[_geom(epilogi={"klaseis": ["IfcDoor"]}, plithos=0)], den_elegxetai="το χρώμα το βλέπει άνθρωπος"
        ),
    )
    assert [x["katastasi"] for x in r] == [DEN_ELEGXETAI] * 3
    assert "χωρίς γεωμετρία" in r[0]["meri"][0]["logoi"][0]
    assert [x["katastasi"] for x in r[2]["meri"]] == [TIREITAI, DEN_ELEGXETAI]


def test_ids_tis_buildingsmart(tmp_path: Path) -> None:
    ftiaxe_ids(tmp_path / "k.ids")
    r = _trexe(tmp_path, _ktirio(tmp_path / "k.ifc"), _apofasi(1, elegxoi=[{"eidos": "ids", "arxeio": "k.ids"}]))[0]
    k = {x["ti"]: (x["katastasi"], x["logoi"][0]) for x in r["meri"]}
    assert k["Υποχρεωτικές στέγες"] == (PARAVIAZETAI, "το IDS θέλει άλλο πλήθος στοιχείων (required), βρέθηκαν 0")
    assert k["Χωρίς δοκούς"][0] == TIREITAI
    assert k["Υλικά με όνομα"][0] == DEN_ELEGXETAI  # καμία απαίτηση δεν βρήκε υλικό: δεν λέγεται ότι τηρείται


def test_antikatastasi_kai_istoriko(tmp_path: Path) -> None:
    palia = _apofasi(1, elegxoi=[_geom(metra={"platos_y": 1.9})])
    nea = _apofasi(2, antikathista=["ΑΠ-001"], elegxoi=[_geom(metra={"platos_y": 1.5})])
    r = _trexe(tmp_path, _ktirio(tmp_path / "k.ifc"), palia, nea)
    assert [(x["kodikos"], x["katastasi"]) for x in r] == [("ΑΠ-002", TIREITAI)]
    p = diavase_apofaseis(_arxeio(tmp_path / "1.json", palia))
    assert sygkrine_ekdoseis(p, diavase_apofaseis(_arxeio(tmp_path / "2.json", palia, nea))) == []
    with pytest.raises(ValueError, match="ΑΠ-001: έλειψε"):
        sygkrine_ekdoseis(p, diavase_apofaseis(_arxeio(tmp_path / "3.json", _apofasi(2, den_elegxetai="λόγος"))))
    allo = copy.deepcopy(palia)
    allo["pigi"]["logia"] = "αλλιώς"
    with pytest.raises(ValueError, match="ξαναγράφτηκε"):
        sygkrine_ekdoseis(p, diavase_apofaseis(_arxeio(tmp_path / "4.json", allo)))
    allos_elegxos = _apofasi(1, elegxoi=[_geom(metra={"platos_y": 1.8})])
    assert sygkrine_ekdoseis(p, diavase_apofaseis(_arxeio(tmp_path / "5.json", allos_elegxos))) == ["ΑΠ-001"]


@pytest.mark.parametrize(
    ("apofaseis", "minima"),
    [
        ([_apofasi(1)], "is not valid under any"),
        ([_apofasi(1, den_elegxetai=" ")], "does not match"),
        ([_apofasi(1, den_elegxetai="λ"), _apofasi(1, den_elegxetai="λ")], "δύο φορές"),
        ([_apofasi(1, den_elegxetai="λ", antikathista=["ΑΠ-009"])], "δεν υπάρχει"),
        ([_apofasi(1, den_elegxetai="λ", antikathista=["ΑΠ-002"]), _apofasi(2, den_elegxetai="λ")], "παλιότερη"),
        ([_apofasi(1, den_elegxetai="λ", ktiria=["Ψ"])], "άγνωστο κτίριο"),
        ([_apofasi(1, den_elegxetai="λ", pigi={"apo": "Πράκτορας", "pote": "2030-01-01T10:00", "logia": "λ"})], "egk"),
        ([_apofasi(1, elegxoi=[_geom(epilogi={"perioxi": {"x": [5.0, 1.0]}}, plithos=0)])], "μικρό, μεγάλο"),
    ],
)  # fmt: skip
def test_lathos_arxeio_den_pernaei(tmp_path: Path, apofaseis: list[dict[str, Any]], minima: str) -> None:
    with pytest.raises(ValueError, match=minima):
        diavase_apofaseis(_arxeio(tmp_path / "a.json", *apofaseis))


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ktirio(tmp_path / "k.ifc")
    prin = ifc.read_bytes()
    a = _arxeio(tmp_path / "a.json", _apofasi(1, elegxoi=[_geom(orofoi=["1"], metra={"platos_y": 1.2})]))
    ex = tmp_path / "ex"
    entoli = ["apofaseis", str(a), str(ex), "--ifc", f"Χ={ifc}", "--nimata", "1"]
    assert main(entoli) == 1
    assert "ΠΑΡΑΒΙΑΖΟΝΤΑΙ: 1" in (ex / "apofaseis_apotelesma.txt").read_text(encoding="utf-8")
    proto = (ex / "apofaseis_apotelesma.json").read_bytes()
    assert main(entoli) == 1 and (ex / "apofaseis_apotelesma.json").read_bytes() == proto
    assert ifc.read_bytes() == prin
    _arxeio(a, _apofasi(1, elegxoi=[_geom(orofoi=["1"], metra={"platos_y": 1.5})]))
    assert main(entoli) == 0
    capsys.readouterr()
    assert main(["apofaseis", str(a), str(ex), "--ifc", f"Ψ={ifc}"]) == 2
    assert main(["apofaseis", str(a), str(Path(__file__).parent / "x"), "--ifc", f"Χ={ifc}"]) == 2
    assert "repository git" in capsys.readouterr().err
