"""ΡΟΗ-3D-16: τρεις λίστες μετά από νέο μοντέλο. Μόνο συνθετικά, δύο διαφορετικά κτίρια."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.guid
import pytest

from pagonis_bim.apofaseis import diavase_apofaseis, elegxe
from pagonis_bim.cli import main
from pagonis_bim.listes import ALLAXE, ISXYEI, PARAVIAZETAI, keimeno, protypo, stise, vale_apantiseis
from pagonis_bim.sygkrisi import exagogi
from test_apofaseis import EXOSTIS, _apofasi, _arxeio, _geom, _ktirio
from test_symfiliosi import Mont

PLATEIA = {"klaseis": ["IfcSlab"], "onoma": "ΠΛΑΤΕΙΑ"}


def _allo(p: Path, ypsos: float) -> Path:
    m = Mont([("ΙΣ", 0.0)])
    m.stoixeio("IfcSlab", "ΠΛΑΤΕΙΑ", "ΙΣ", [(50, 0, 0, 60, 7, ypsos)])
    m.stoixeio("IfcWall", "Τ1", "ΙΣ", [(50, 0, 0, 50.2, 7, 3)])
    return m.grapse(p)


def _idia_guid(palio: Path, neo: Path) -> Path:
    """Το ίδιο μοντέλο σε νέα έκδοση: κάθε στοιχείο κρατά το GlobalId του."""
    a, b = ifcopenshell.open(str(palio)), ifcopenshell.open(str(neo))
    gid = {(e.is_a(), e.Name): e.GlobalId for e in a.by_type("IfcElement")}
    for e in b.by_type("IfcElement"):
        e.GlobalId = gid.get((e.is_a(), e.Name), e.GlobalId)
    b.write(str(neo))
    return neo


def _nea_guid(p: Path) -> Path:
    f = ifcopenshell.open(str(p))
    for e in f.by_type("IfcElement"):
        e.GlobalId = ifcopenshell.guid.new()
    f.write(str(p))
    return p


@pytest.fixture
def ergo(tmp_path: Path) -> dict[str, Any]:
    """Χ: ο εξώστης ξαναγύρισε σε λάθος βάθος και λείπουν οι δεξιοί. Ψ: ξαναστήθηκε, όλα με νέο GlobalId."""
    p = _arxeio(
        tmp_path / "a.json",
        _apofasi(1, elegxoi=[_geom(orofoi=["1"], metra={"platos_y": 1.5})]),
        _apofasi(2, elegxoi=[_geom(orofoi=["2"], epilogi={**EXOSTIS, "onoma": "ΕΞ2*"}, plithos=1)]),
        _apofasi(3, den_elegxetai="δεν είναι στο IFC"),
        {**_apofasi(4, elegxoi=[{"eidos": "geometria", "epilogi": PLATEIA, "plithos": 1}]), "ktiria": ["Ψ"]},
    )
    d = json.loads(p.read_text(encoding="utf-8"))
    d["ktiria"]["Ψ"] = {}
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    palia = {"Χ": _ktirio(tmp_path / "x0.ifc"), "Ψ": _allo(tmp_path / "p0.ifc", 0.3)}
    nea = {
        "Χ": _idia_guid(palia["Χ"], _ktirio(tmp_path / "x1.ifc", vathos=1.9, dexia=False)),
        "Ψ": _nea_guid(_allo(tmp_path / "p1.ifc", 0.5)),
    }
    a = diavase_apofaseis(p)
    return {
        "arxeio": p,
        "elegxos": json.loads(json.dumps(elegxe(a, nea, 1))),
        "sygkriseis": {k: exagogi(palia[k], nea[k], 1).dedomena for k in nea},
        "sha": {k: x["sha256"] for k, x in elegxe(a, nea, 1)["ifc"].items()},
    }


def _sxedio(sha: str, **alla: Any) -> dict[str, Any]:
    return {"neo_ifc": {"arxeio": "n.ifc", "sha256": sha}, "agnosta": [], "empodia": [], **alla}


def _x(gid: str, **alla: Any) -> dict[str, Any]:
    return {"GlobalId": gid, "IfcClass": "IfcWall", "Name": "Τ", "Storey": "1", "ti": "κάτι", **alla}


def test_kathe_apofasi_kai_kathe_allagi_exei_grammi(ergo: dict[str, Any]) -> None:
    d = stise(ergo["elegxos"], ergo["sygkriseis"])
    ana = {k: [x["ti"] for x in d["grammes"] if x["lista"] == k] for k in (ISXYEI, PARAVIAZETAI, ALLAXE)}
    assert [t[:6] for t in ana[ISXYEI]] == ["ΑΠ-002", "ΑΠ-004"]
    # ό,τι δεν ελέγχθηκε δεν μπαίνει ποτέ στα «ισχύουν»
    assert [t[:6] for t in ana[PARAVIAZETAI]] == ["ΑΠ-001", "ΑΠ-003"]
    sy = [s["global_id"] for x in ergo["sygkriseis"].values() for s in x["stoixeia"]]
    stis_listes = json.dumps([x for x in d["grammes"] if x["lista"] == ALLAXE], ensure_ascii=False)
    assert sy and all(g in stis_listes for g in sy)
    assert any("IfcSlab σβήστηκαν" in t for t in ana[ALLAXE]) and any("άλλαξαν: σχήμα" in t for t in ana[ALLAXE])
    assert d["synopsi"]["synolo"]["xoris_apantisi"] == len(d["grammes"])


def test_montelo_pou_ksanastithike_me_neous_kodikous(ergo: dict[str, Any]) -> None:
    d = stise(ergo["elegxos"], ergo["sygkriseis"])
    psi = {x["ti"]: [s["onoma"] for s in x["stoixeia"]] for x in d["grammes"] if x["ktirio"] == "Ψ"}
    assert psi["IfcWall άλλαξε μόνο ο κωδικός IFC"] == ["Τ1"]
    assert [v for k, v in psi.items() if k.startswith("IfcSlab άλλαξε κωδικός IFC και σχήμα")] == [["ΠΛΑΤΕΙΑ"]]
    assert not any("νέα" in k or "σβήστηκαν" in k for k in psi)


def test_diplo_onoma_den_zevgaronei(ergo: dict[str, Any]) -> None:
    # δύο νέα με το ίδιο όνομα: άγνωστο ποιο είναι το παλιό, μένουν χωριστά
    sy = copy.deepcopy(ergo["sygkriseis"])
    plaka = next(s for s in sy["Ψ"]["stoixeia"] if s["katastasi"] == "neo" and s["onoma"] == "ΠΛΑΤΕΙΑ")
    sy["Ψ"]["stoixeia"].append({**plaka, "global_id": "ALLO", "meta": {**plaka["meta"], "geometria": "0" * 64}})
    ti = {x["ti"]: len(x["stoixeia"]) for x in stise(ergo["elegxos"], sy)["grammes"] if x["ktirio"] == "Ψ"}
    assert (ti["IfcSlab νέα"], ti["IfcSlab σβήστηκαν"]) == (2, 1)


def test_svismena_apo_to_sxedio(ergo: dict[str, Any]) -> None:
    gid = ergo["sygkriseis"]["Χ"]["stoixeia"][0]["global_id"]
    sx = _sxedio(
        ergo["sha"]["Χ"],
        diagrafikan_sto_sxedio={
            "1": [_x("G1", diagrafike=False), _x("G2", diagrafike=True)],
            "χωρίς όροφο": [_x("G3", diagrafike=False)],
        },
        efarmostikan=[_x(gid), _x("G4")],
        statikos_elegxos=[_x("G5")],
        agnosta=[{"handle": "1F", "layer": "L", "typos": "LINE", "ti": "δεν κλείνει"}],
        empodia=["κάτι μένει"],
    )
    d = stise(ergo["elegxos"], ergo["sygkriseis"], {"Χ": sx})
    r = {x["ti"]: [s["global_id"] for s in x["stoixeia"]] for x in d["grammes"] if x["orofos"] in ("1", None)}
    assert r["σβήστηκαν στο σχέδιο και μένουν στο μοντέλο"] == ["G1"]
    assert r["σβήστηκαν στο σχέδιο και στο μοντέλο"] == ["G2"]
    assert r["πέρασαν από το σχέδιο στο μοντέλο"] == ["G4"]  # το άλλο το λέει ήδη η σύγκριση
    assert r["θέλουν στατικό έλεγχο"] == ["G5"]
    assert {"νέα στο σχέδιο που δεν αναγνωρίστηκαν", "το μοντέλο δεν εγκρίνεται ακόμη"} <= r.keys()
    assert "G3" in json.dumps(d["grammes"])
    assert d["xoris_sxedio"] == ["Ψ"]


def test_ktirio_xoris_sygkrisi_einai_grammi(ergo: dict[str, Any]) -> None:
    d = stise(ergo["elegxos"], {"Χ": ergo["sygkriseis"]["Χ"]})
    assert [x["ti"] for x in d["grammes"] if x["ktirio"] == "Ψ"] == [
        "δεν συγκρίθηκε με προηγούμενο μοντέλο: άγνωστο τι άλλαξε"
    ]


def test_allo_ifc_den_ginetai_dekto(ergo: dict[str, Any]) -> None:
    anapoda = {"Χ": ergo["sygkriseis"]["Ψ"]}
    with pytest.raises(ValueError, match="δεν είναι για το IFC"):
        stise(ergo["elegxos"], anapoda)
    with pytest.raises(ValueError, match="δεν είναι για το IFC"):
        stise(ergo["elegxos"], ergo["sygkriseis"], {"Χ": _sxedio("0" * 64)})
    with pytest.raises(ValueError, match="δεν είναι στον έλεγχο"):
        stise(ergo["elegxos"], {"Ω": ergo["sygkriseis"]["Χ"]})


def _ola(d: dict[str, Any], **alla: str) -> dict[str, Any]:
    ap = protypo(d)
    for x in ap["apantiseis"]:
        x |= {"apofasi": "egkrinetai", "apo": "Μηχανικός Χ", "pote": "2030-02-01T10:00"} | alla
    return ap


def test_apantiseis(ergo: dict[str, Any]) -> None:
    d = stise(ergo["elegxos"], ergo["sygkriseis"])
    n = len(d["grammes"])
    assert vale_apantiseis(d, protypo(d), ["Μηχανικός Χ"])["synopsi"]["synolo"]["xoris_apantisi"] == n
    ap = _ola(d)
    ap["apantiseis"][0] |= {"apofasi": "aporriptetai", "logos": "όχι έτσι"}
    r = vale_apantiseis(d, ap, ["Μηχανικός Χ"])
    assert r["synopsi"]["synolo"] == {"grammes": n, "egkrinetai": n - 1, "aporriptetai": 1, "xoris_apantisi": 0}
    assert "απορρίφθηκε, Μηχανικός Χ" in keimeno(r) and "λόγος: όχι έτσι" in keimeno(r)
    for alla, minima in (
        ({"apo": "πράκτορας"}, "δεν είναι σε όσους αποφασίζουν"),
        ({"pote": ""}, "λείπει το πότε"),
        ({"apofasi": "aporriptetai", "logos": " "}, "απόρριψη χωρίς λόγο"),
        ({"apofasi": "ναι"}, "όχι «ναι»"),
        ({"kleidi": "0" * 16}, "δεν υπάρχει γραμμή"),
    ):
        with pytest.raises(ValueError, match=minima):
            vale_apantiseis(d, _ola(d, **alla), ["Μηχανικός Χ"])
    ap = _ola(d)
    ap["apantiseis"].append(ap["apantiseis"][0])
    with pytest.raises(ValueError, match="δύο απαντήσεις"):
        vale_apantiseis(d, ap, ["Μηχανικός Χ"])


def test_palia_egkrisi_den_perna_se_neo_montelo(ergo: dict[str, Any]) -> None:
    d = stise(ergo["elegxos"], ergo["sygkriseis"])
    ap = _ola(d)
    with pytest.raises(ValueError, match="για άλλο μοντέλο"):
        vale_apantiseis({**d, "ifc": {**d["ifc"], "Χ": "f" * 64}}, ap, ["Μηχανικός Χ"])
    # ίδιο μοντέλο, άλλο περιεχόμενο γραμμής: το κλειδί αλλάζει
    e = copy.deepcopy(ergo["elegxos"])
    e["apofaseis"][0]["meri"][0]["logoi"] = ["άλλο μέτρο"]
    with pytest.raises(ValueError, match="δεν υπάρχει γραμμή"):
        vale_apantiseis(stise(e, ergo["sygkriseis"]), ap, ["Μηχανικός Χ"])


def test_entoli(tmp_path: Path, ergo: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> None:
    def g(onoma: str, x: Any) -> str:
        (tmp_path / onoma).write_text(json.dumps(x, ensure_ascii=False), encoding="utf-8")
        return str(tmp_path / onoma)

    ex = tmp_path / "ex"
    o = ["treis-listes", str(ergo["arxeio"]), g("e.json", ergo["elegxos"]), str(ex)]
    for i, (k, x) in enumerate(ergo["sygkriseis"].items()):
        o += ["--sygkrisi", f"{k}={g(f's{i}.json', x)}"]
    assert main(o) == 1  # καμία απάντηση ακόμη
    d = json.loads((ex / "treis_listes.json").read_text(encoding="utf-8"))
    assert "περιμένουν απάντηση" in (ex / "treis_listes.txt").read_text(encoding="utf-8")
    assert json.loads((ex / "apantiseis_keno.json").read_text(encoding="utf-8")) == protypo(d)
    assert main([*o, "--apantiseis", g("ap.json", _ola(d))]) == 0
    assert main([*o, "--apantiseis", g("ap.json", _ola(d, apofasi="aporriptetai", logos="όχι"))]) == 1
    capsys.readouterr()
    ergo["arxeio"].write_text(ergo["arxeio"].read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert main(o) == 2 and "άλλο αρχείο αποφάσεων" in capsys.readouterr().err
