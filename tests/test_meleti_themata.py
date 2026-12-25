"""ΜΕΛ-ΘΕΜ-BCF (#450): θέματα της σελίδας μελέτης από / προς BCF 3.0 (μόνο συνθετικά IFC / BCF στο tmp_path)."""

from __future__ import annotations

import json
import random
import uuid
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.cli import main
from pagonis_bim.entoles_koina import bcf
from pagonis_bim.meleti import themata as thm
from pagonis_bim.meleti.paragogi import Plaisio, ektelese, parametroi
from test_meleti_akiniton import AK, ALLAGES, GEITONAS, Z, _montelo

HM = "01/01/2026"
PL = Plaisio(ALLAGES["plaisio"])
VIMA = 50.0


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _montelo().grapse(tmp_path_factory.mktemp("ifc") / "synthetiko.ifc")


def _guid(ifc: Path, onoma: str) -> str:
    import ifcopenshell

    f = ifcopenshell.open(str(ifc))
    return str(next(e for e in f.by_type("IfcProduct") if e.Name == onoma).GlobalId)


def _thema(n: int, titlos: str, katastasi: str = "Open", **kw: Any) -> bcf.NeoThema:
    return bcf.NeoThema(
        guid=f"00000000-0000-4000-8000-{n:012d}",
        titlos=titlos,
        tipos="Issue",
        katastasi=katastasi,
        perigrafi=kw.pop("perigrafi", ""),
        guids_stoixeion=kw.pop("guids", []),
        **kw,
    )


def _bcf(p: Path, themata: list[bcf.NeoThema]) -> Path:
    return bcf.neo_arxeio(p, themata, "tests")


def _trexe(ifc: Path, exodos: Path, arxeio: Path | None) -> tuple[dict[str, Any], dict[str, Any]]:
    ap = ektelese(ifc, exodos, par=parametroi(ALLAGES), akinita=[AK], hmeromhnia=HM, nimata=1, bcf_thematon=arxeio)
    return json.loads((exodos / f"{AK}.json").read_text("utf-8")), ap.anafora


def test_kouti_tomis_round_trip(tmp_path: Path) -> None:
    k = (1.0, 2.0, 6.5, 3.25, 4.0, 7.0)
    p = _bcf(tmp_path / "a.bcf", [_thema(1, "με κουτί", kouti=k), _thema(2, "χωρίς κουτί", guids=["0abc"])])
    th = {t.titlos: t for t in bcf.diavase(p)}
    assert th["με κουτί"].kouti == k
    assert th["χωρίς κουτί"].kouti is None and th["χωρίς κουτί"].guids_stoixeion == ["0abc"]


def test_voithitika() -> None:
    b = [100.0, 100.0, 200.0, 250.0, 50.0, 100.0]
    k = thm.se_kosmo(b, PL, Z)
    assert k == (1.0, 1.0, Z + 0.5, 2.0, 2.5, Z + 1.0)
    assert thm.se_selida(k, PL, Z) == b
    t = bcf.Thema(guid="g", titlos="Τίτλος", tipos="Issue", katastasi="Open", etiketes=[])
    assert thm.keimeno(t) == "Τίτλος"
    t.perigrafi = "λεπτομέρειες"
    assert thm.keimeno(t) == "Τίτλος · λεπτομέρειες"
    t.perigrafi = "Τίτλος πλήρης"
    assert thm.keimeno(t) == "Τίτλος πλήρης"
    kl = bcf.Thema(guid="h", titlos="x", tipos="Issue", katastasi="Closed", etiketes=[])
    assert thm.anoixta([t, kl], ["open", "Active"]) == [t]


def test_anoixto_kai_kleisto(ifc: Path, tmp_path: Path) -> None:
    k = (1.0, 1.0, Z + 0.5, 2.0, 2.0, Z + 1.0)
    p = _bcf(
        tmp_path / "b.bcf",
        [_thema(1, "Ανοιχτό", kouti=k, perigrafi="να ελεγχθεί"), _thema(2, "Κλειστό", "Closed", kouti=k)],
    )
    d, an = _trexe(ifc, tmp_path / "out", p)
    assert d["themata"] == [{"b": [100.0, 100.0, 200.0, 200.0, 50.0, 100.0], "t": "Ανοιχτό · να ελεγχθεί"}]
    tb = an["themata_bcf"]
    assert (tb["themata"], tb["anoixta"], tb["sti_selida"], tb["prosoxi"]) == (2, 1, 1, [])
    assert "Θέματα από BCF" in (tmp_path / "out" / "ANAFORA.md").read_text("utf-8")


def test_thesi_apo_stoixeia_kai_globalid_pou_leipei(ifc: Path, tmp_path: Path) -> None:
    dokos = _guid(ifc, "ΔΟΚΑΡΙ_1")  # (0, 2.9, Z+2.5) – (8, 3.1, Z+3)
    geitonas = _guid(ifc, "ΔΟΚΑΡΙ_ΓΕΙΤΟΝΑ")  # κέντρο στο ακίνητο του γείτονα
    p = _bcf(
        tmp_path / "c.bcf",
        [
            _thema(1, "Δοκός", guids=[dokos]),
            _thema(2, "Λείπει", guids=[dokos, "3xxxxxxxxxxxxxxxxxxxxx"]),
            _thema(3, "Μόνο ανύπαρκτο", guids=["3yyyyyyyyyyyyyyyyyyyyy"]),
            _thema(4, "Γείτονας", guids=[geitonas]),
        ],
    )
    d, an = _trexe(ifc, tmp_path / "out", p)
    b = [0.0, 290.0, 800.0, 310.0, 250.0, 300.0]
    assert d["themata"] == [{"b": b, "t": "Δοκός"}, {"b": b, "t": "Λείπει"}]
    prosoxes = [t for k, t in d["res"] if k == "ΠΡΟΣΟΧΗ" and "θέμα BCF" in t]
    assert len(prosoxes) == 1 and "3xxxxxxxxxxxxxxxxxxxxx" in prosoxes[0]
    tb = an["themata_bcf"]
    assert tb["ektos_akiniton"] == 1
    assert any("3yyyyyyyyyyyyyyyyyyyyy" in x for x in tb["prosoxi"])
    xoris, _ = _trexe(ifc, tmp_path / "xoris", None)
    assert d["summary"]["PROSOXH"] == xoris["summary"]["PROSOXH"] + 1


def test_xoris_epilogi_idia_exodos(ifc: Path, tmp_path: Path) -> None:
    d1, an1 = _trexe(ifc, tmp_path / "a", None)
    _, an2 = _trexe(ifc, tmp_path / "b", None)
    assert d1["themata"] == [] and "themata_bcf" not in an1
    assert (tmp_path / "a" / f"{AK}.json").read_bytes() == (tmp_path / "b" / f"{AK}.json").read_bytes()
    assert "Θέματα από BCF" not in (tmp_path / "a" / "ANAFORA.md").read_text("utf-8")
    assert an1["akinita"] == an2["akinita"]


def test_round_trip_selida_bcf_selida(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    themata = [
        {"b": [100.0, 100.0, 200.0, 200.0, 50.0, 100.0], "t": "Πρώτο"},
        {"b": [300.0, 100.0, 450.0, 380.0, 0.0, 275.0], "t": "Δεύτερο " + "μακρύ " * 60 + "τέλος"},
        {"b": [100.0, 100.0, 200.0, 200.0, 50.0, 100.0], "t": "Πρώτο"},  # διπλό: δεύτερο GUID
    ]
    selida = tmp_path / f"{AK}.json"
    selida.write_text(json.dumps({"arithmos": AK, "themata": themata}), "utf-8")
    par = tmp_path / "par.json"
    par.write_text(json.dumps(ALLAGES), "utf-8")
    exodos = tmp_path / "nea.bcf"
    argv = ["themata-bcf", str(selida), str(exodos), "--z-orofou", str(Z), "--parametroi", str(par)]
    assert main(argv) == 0
    assert "3 θέματα" in capsys.readouterr().out
    assert len({t.guid for t in bcf.diavase(exodos)}) == 3
    d, _ = _trexe(ifc, tmp_path / "out", exodos)
    assert d["themata"] == sorted(themata, key=lambda x: (x["b"], x["t"]))
    # ίδια σελίδα → ίδια GUID· ποτέ πάνω σε υπάρχον αρχείο
    nea = thm.apo_selida({"arithmos": AK, "themata": themata}, PL, Z, VIMA)
    assert [t.guid for t in nea] == [t.guid for t in thm.apo_selida({"arithmos": AK, "themata": themata}, PL, Z, VIMA)]
    assert main(argv) == 2
    keni = tmp_path / "keni.json"
    keni.write_text(json.dumps({"arithmos": GEITONAS, "themata": []}), "utf-8")
    assert main(["themata-bcf", str(keni), str(tmp_path / "k.bcf"), "--z-orofou", "0"]) == 2
    assert "✗" in capsys.readouterr().err


def test_entoli_meleti_akiniton(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = _bcf(tmp_path / "e.bcf", [_thema(1, "Θέμα", kouti=(1.0, 1.0, Z + 0.5, 2.0, 2.0, Z + 1.0))])
    par = tmp_path / "par.json"
    par.write_text(json.dumps(ALLAGES), "utf-8")
    argv = ["meleti-akiniton", str(ifc), str(tmp_path / "out"), "--parametroi", str(par), "--akinito", AK]
    assert main([*argv, "--nimata", "1", "--bcf-thematon", str(p)]) == 0
    assert "θέματα BCF: 1 ανοιχτά από 1" in capsys.readouterr().out
    xalasmeno = tmp_path / "x.bcf"
    xalasmeno.write_text("όχι zip", "utf-8")
    assert main([*argv, "--nimata", "1", "--bcf-thematon", str(xalasmeno)]) == 2


# ------------------------------------------------------------------ σταθερό GUID

B0 = [100.0, 100.0, 200.0, 200.0, 0.0, 100.0]  # κέντρο (150, 150, 50): κελί (3, 3, 1)


def _th(t: str = "κείμενο", b: list[float] | None = None, **kw: Any) -> dict[str, Any]:
    return {"b": b or B0, "t": t, **kw}


def _mov(*d: float) -> list[float]:
    x, z, y = d
    return [B0[0] + x, B0[1] + z, B0[2] + x, B0[3] + z, B0[4] + y, B0[5] + y]


def _guids(*themata: dict[str, Any], ak: str = AK) -> dict[str, str]:
    d = {"arithmos": ak, "themata": list(themata)}
    return dict(zip((x["t"] for x in themata), thm.guids_thematon(d, VIMA), strict=True))


def _g(**kw: Any) -> str:
    return thm.guids_thematon({"arithmos": kw.pop("ak", AK), "themata": [_th(**kw)]}, VIMA)[0]


def test_guid_xoris_keimeno_me_anoxi_kai_refs() -> None:
    g = _g(elegxos="2", refs=["Κ", "Τ"])
    assert _g(t="άλλη διατύπωση", elegxos="2", refs=["Τ", "Κ"]) == g
    for d in ((20, 0, 0), (0, -20, 0), (0, 0, 20)):  # μέσα στο κελί
        assert _g(b=_mov(*d), elegxos="2", refs=["Κ", "Τ"]) == g
    alla = [_g(b=_mov(*d), elegxos="2", refs=["Κ", "Τ"]) for d in ((60, 0, 0), (0, 60, 0), (0, 0, 60))]
    alla += [_g(elegxos="2", refs=["Κ"]), _g(elegxos="3", refs=["Κ", "Τ"]), _g()]
    alla += [_g(ak=GEITONAS, elegxos="2", refs=["Κ", "Τ"])]
    assert len({g, *alla}) == 8
    assert _g(elegxos="", refs=[]) == _g()  # τα πεδία είναι προαιρετικά


def test_guid_kleidomeno() -> None:
    """Κλειδωμένη τιμή: άλλη μορφή κλειδιού θα άλλαζε σιωπηλά όλα τα GUID που έχουν γραφτεί."""
    arxi = f'pagonis-bim/meleti/{AK}/thema/["2", ["Κ", "Τ"], [3, 3, 1]]'
    th = _th(elegxos="2", refs=["Τ", "Κ"])
    assert thm.guids_thematon({"arithmos": AK, "themata": [th, th]}, VIMA) == [
        str(uuid.uuid5(uuid.NAMESPACE_URL, k)) for k in (arxi, f"{arxi}#2")
    ]


def test_guid_seira_kai_neo_thema() -> None:
    themata = [_th("α"), _th("β", _mov(5, 0, 0)), _th("γ"), _th("δ", _mov(100, 0, 0)), _th("ε", refs=["Κ"])]
    vasi = _guids(*themata)
    assert len(set(vasi.values())) == 5
    for sporos in range(5):
        alli = random.Random(sporos).sample(themata, len(themata))
        assert _guids(*alli) == vasi
    ola = _guids(_th("νέο", _mov(-100, 0, 0)), *themata)
    assert {k: v for k, v in ola.items() if k != "νέο"} == vasi
    assert _guids(themata[3]) == {"δ": vasi["δ"]}  # λύθηκαν τα άλλα
    d = {"arithmos": AK, "themata": themata}
    assert thm.idia_kleidia(d, VIMA) == [["α", "γ", "β"]]
    assert thm.idia_kleidia({"arithmos": AK, "themata": themata[2:]}, VIMA) == []


def _nea(*themata: dict[str, Any], prin: Sequence[bcf.Thema] = ()) -> list[bcf.NeoThema]:
    d = {"arithmos": AK, "themata": list(themata)}
    return thm.apo_selida(d, PL, Z, VIMA, prin=prin)


def _palio(tmp_path: Path, themata: list[bcf.NeoThema]) -> list[bcf.Thema]:
    return bcf.diavase(_bcf(tmp_path / f"{uuid.uuid4()}.bcf", themata))


def test_allages_guid(tmp_path: Path) -> None:
    makry = "Δεύτερο " + "μακρύ " * 60 + "τέλος"
    prin = _nea(_th("α"), _th(makry, _mov(300, 0, 0)), _th("γ", _mov(600, 0, 0)))
    y = _palio(tmp_path, prin)
    assert thm.allages_guid(y, prin) == {} == thm.allages_guid([], prin)
    # αλλαγή κειμένου στο ίδιο κελί: ίδιο θέμα, γράφεται το κείμενο
    meta = _nea(_th("α, νέα διατύπωση"), _th(makry, _mov(300, 0, 0)), _th("γ", _mov(600, 0, 0)))
    al = thm.allages_guid(y, meta)
    assert al["allages_keimenou"] == [{"guid": prin[0].guid, "palio": "α", "neo": "α, νέα διατύπωση"}]
    # άλλαξαν και κελί και κείμενο: δεν μαντεύεται
    al = thm.allages_guid(y[:1], _nea(_th("άλλο", _mov(60, 0, 0))))
    assert al["antistoixia"] == [] and len(al["xoris_antistoixia"]) == 1
    # άλλαξε κελί, λύθηκε
    meta = _nea(_th(makry, _mov(360, 0, 0)), _th("α"))
    al = thm.allages_guid(y, meta)
    assert al["antistoixia"] == [{"palio": prin[1].guid, "neo": meta[0].guid}] and al["allages_keimenou"] == []
    assert al["xoris_antistoixia"] == [{"guid": prin[2].guid, "titlos": "γ", "katastasi": "Open"}]
    # αρχείο με τον παλιό τρόπο (GUID από το κείμενο)
    palia = [str(uuid.uuid5(uuid.NAMESPACE_URL, n.titlos)) for n in prin]
    arxaia = [replace(n, guid=g) for n, g in zip(prin, palia, strict=True)]
    al = thm.allages_guid(_palio(tmp_path, arxaia), prin)
    assert {(x["palio"], x["neo"]) for x in al["antistoixia"]} == {
        (g, n.guid) for g, n in zip(palia, prin, strict=True)
    }
    assert al["allages_keimenou"] == al["xoris_antistoixia"] == []
    y = _palio(tmp_path, arxaia)  # με prin τα κρατά
    themata = [_th("α"), _th(makry, _mov(300, 0, 0)), _th("γ", _mov(600, 0, 0))]
    assert [n.guid for n in _nea(*themata, prin=y)] == palia


def test_allages_guid_idio_keimeno(tmp_path: Path) -> None:
    """Ίδιο κείμενο δύο φορές: κοντινότερο πρώτο, κάθε θέμα μία φορά."""
    prin = _nea(_th("α"), _th("α", _mov(300, 0, 0)))
    y = _palio(tmp_path, prin)
    meta = _nea(_th("α", _mov(360, 0, 0)), _th("α", _mov(60, 0, 0)))
    al = thm.allages_guid(y, meta)
    zeygi = {x["palio"]: x["neo"] for x in al["antistoixia"]}
    assert zeygi == {prin[0].guid: meta[1].guid, prin[1].guid: meta[0].guid}
    al = thm.allages_guid(y, meta[:1])
    assert al["antistoixia"] == [{"palio": prin[1].guid, "neo": meta[0].guid}]
    assert [x["guid"] for x in al["xoris_antistoixia"]] == [prin[0].guid]
    al = thm.allages_guid([t for t in y if t.guid == prin[0].guid], meta)
    assert al["antistoixia"] == [{"palio": prin[0].guid, "neo": meta[1].guid}]
    # το λυμένο δεν παίρνει GUID που είχε ήδη το άλλο· χωρίς κουτί η απόσταση είναι άγνωστη, όχι σφάλμα
    al = thm.allages_guid([replace(t, kouti=None) for t in y], prin[1:])
    assert al["antistoixia"] == [] and [x["guid"] for x in al["xoris_antistoixia"]] == [prin[0].guid]


def test_guid_menei_apo_proigoumeno(tmp_path: Path) -> None:
    """Με ``prin`` το θέμα κρατά το GUID του έως ένα βήμα (0,5 m), και πάνω από όριο κελιού."""
    prin = _nea(_th("α"), _th("β", _mov(5, 0, 0)))
    y = _palio(tmp_path, prin)
    p = [t.guid for t in prin]
    mono_a = [t for t in y if t.guid == p[0]]
    for d in ((49, 0, 0), (0, -49, 0), (0, 0, 49)):
        assert _nea(_th("α", _mov(*d)))[0].guid != p[0]
        meta = _nea(_th("α", _mov(*d)), prin=mono_a)
        assert meta[0].guid == p[0] and thm.allages_guid(mono_a, meta) == {}
    assert _nea(_th("α", _mov(51, 0, 0)), prin=mono_a)[0].guid != p[0]
    # λύθηκε το πρώτο από δύο στο ίδιο κελί: το GUID του δεν περνά στο δεύτερο
    meta = _nea(_th("β", _mov(5, 0, 0)), prin=y)
    assert meta[0].guid == p[1]
    al = thm.allages_guid(y, meta)
    assert [x["guid"] for x in al["xoris_antistoixia"]] == p[:1] and al["allages_keimenou"] == []


def test_allagi_keimenou(tmp_path: Path) -> None:
    prin = _nea(_th("α"), _th("β", _mov(300, 0, 0)))
    y = _palio(tmp_path, prin)
    meta = _nea(_th("α2"), _th("β", _mov(300, 0, 0)), prin=y)
    assert [t.guid for t in meta] == [t.guid for t in prin]
    assert thm.allages_guid(y, meta) == {
        "allages_keimenou": [{"guid": prin[0].guid, "palio": "α", "neo": "α2"}],
        "antistoixia": [],
        "xoris_antistoixia": [],
    }


def test_guid_den_pernaei_se_allo_thema(tmp_path: Path) -> None:
    """Τα δύο μετακινήθηκαν κατά 60: το α έρχεται ακριβώς στη θέση του β και δεν παίρνει τα σχόλιά του."""
    for kw in ({}, {"elegxos": "klash", "refs": ["x"]}):
        prin = _nea(_th("α", **kw), _th("β", _mov(60, 0, 0), **kw))
        y = _palio(tmp_path, prin)
        meta = _nea(_th("α", _mov(60, 0, 0), **kw), _th("β", _mov(120, 0, 0), **kw), prin=y)
        assert not {n.guid for n in meta} & {t.guid for t in y} and meta[0].guid != meta[1].guid
        al = thm.allages_guid(y, meta)
        assert {x["palio"]: x["neo"] for x in al["antistoixia"]} == {
            p.guid: n.guid for p, n in zip(prin, meta, strict=True)
        }
        assert al["allages_keimenou"] == al["xoris_antistoixia"] == []


@pytest.mark.parametrize("oura", ["", "μακρύ " * 60])
def test_allagi_grammis_den_einai_allagi_keimenou(tmp_path: Path, oura: str) -> None:
    """Το XML γράφει το ``\\r\\n`` ως ``\\n``: ίδιο κείμενο, στην ίδια θέση και μετά από μετακίνηση."""
    t = f"πρώτη\r\nδεύτερη\rτρίτη {oura}"
    prin = _nea(_th(t))
    y = _palio(tmp_path, prin)
    assert "\r" not in y[0].titlos + y[0].perigrafi
    assert thm.allages_guid(y, prin) == {}
    meta = _nea(_th(t, _mov(49, 0, 0)), prin=y)
    assert meta[0].guid == y[0].guid and thm.allages_guid(y, meta) == {}
    y = [replace(x, titlos=x.titlos.replace("\n", "\r\n"), perigrafi=x.perigrafi.replace("\n", "\r\n")) for x in y]
    assert thm.allages_guid(y, prin) == {}


def test_antistoixia_agnosti_thesi_teleytaia(tmp_path: Path) -> None:
    """Παλιό θέμα χωρίς κουτί δεν προηγείται από ίδιο κείμενο με γνωστή θέση."""
    y = _palio(tmp_path, _nea(_th("α"), _th("α", _mov(300, 0, 0))))
    y = sorted(y, key=lambda t: t.kouti or ())
    y = [replace(y[0], guid="A", kouti=None), replace(y[1], guid="B")]
    al = thm.allages_guid(y, _nea(_th("α", _mov(420, 0, 0)), prin=y))
    assert [x["palio"] for x in al["antistoixia"]] == ["B"]
    assert [x["guid"] for x in al["xoris_antistoixia"]] == ["A"]


def test_palio_xoris_kouti_den_einai_stin_arxi_ton_aksonon(tmp_path: Path) -> None:
    """Άγνωστη θέση ≠ (0, 0, 0): θέμα στην αρχή των αξόνων δεν παίρνει το GUID παλιού χωρίς κουτί."""
    y = [replace(_palio(tmp_path, _nea(_th("α")))[0], guid="A", kouti=None)]
    arxi = [-50.0, -50.0, 50.0, 50.0, -100.0 * Z - 50, -100.0 * Z + 50]
    (neo,) = _nea(_th("α", arxi), prin=y)
    assert thm._kentro(neo.kouti) == pytest.approx([0.0, 0.0, 0.0]) and neo.guid != "A"


def test_entoli_prin(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    def selida(onoma: str, *themata: dict[str, Any]) -> Path:
        p = tmp_path / onoma
        p.write_text(json.dumps({"arithmos": AK, "themata": list(themata)}), "utf-8")
        return p

    def trexe(p: Path, *alla: str) -> tuple[int, str, Path]:
        exodos = p.with_suffix(".bcf")
        kod = main(["themata-bcf", str(p), str(exodos), "--parametroi", str(par), *alla])
        cap = capsys.readouterr()
        return kod, cap.out + cap.err, exodos

    par = tmp_path / "par.json"
    par.write_text(json.dumps({**ALLAGES, "bcf_kannavos_thesis_cm": 50}), "utf-8")
    z = ["--z-orofou", str(Z)]
    kod, out, a = trexe(
        selida("a.json", _th("α"), _th("β", _mov(5, 0, 0)), _th("γ", _mov(300, 0, 0)), _th("δ", _mov(600, 0, 0))), *z
    )
    assert kod == 0 and "ΠΡΟΣΟΧΗ: δεν ξεχωρίζουν (ίδιο κελί): α | β" in out
    arxika = a.read_bytes()
    kod, out, _ = trexe(selida("b.json", _th("α2"), _th("γ", _mov(360, 0, 0))), *z, "--prin", str(a))
    assert kod == 0 and a.read_bytes() == arxika
    g = {t.titlos: t.guid for t in bcf.diavase(a)}
    n = {t.titlos: t.guid for t in bcf.diavase(tmp_path / "b.bcf")}
    assert f"GUID: {g['γ']} → {n['γ']}" in out
    assert n["α2"] == g["α"] and f"{g['α']}: άλλαξε το κείμενο: α → α2" in out
    assert f"χωρίς αντιστοίχιση: {g['δ']} · δ" in out and "δεν ξεχωρίζουν" not in out
    # το βήμα έρχεται από την παράμετρο
    par.write_text(json.dumps({**ALLAGES, "bcf_kannavos_thesis_cm": 5}), "utf-8")
    kod, out, _ = trexe(selida("c.json", _th("α"), _th("β", _mov(5, 0, 0))), *z)
    assert kod == 0 and "ΠΡΟΣΟΧΗ" not in out
    # και σε σελίδα με άλλη κλίμακα: 80 μονάδες των 200 ανά m = 0,4 m, 120 = 0,6 m
    plaisio = {**ALLAGES["plaisio"], "ana_metro": 200}
    par.write_text(json.dumps({**ALLAGES, "plaisio": plaisio, "bcf_kannavos_thesis_cm": 50}), "utf-8")
    kod, out, st = trexe(selida("st.json", _th("α"), _th("β", _mov(600, 0, 0))), *z)
    g = {t.titlos: t.guid for t in bcf.diavase(st)}
    meta = selida("z.json", _th("α", _mov(-80, 0, 0)), _th("β", _mov(720, 0, 0)))
    kod, out, zz = trexe(meta, *z, "--prin", str(st))
    n = {t.titlos: t.guid for t in bcf.diavase(zz)}
    assert kod == 0 and n["α"] == g["α"] and f"GUID: {g['β']} → {n['β']}" in out
    kod, out, _ = trexe(selida("e.json", _th("α")), "--ana-aitia", "--prin", str(a))
    assert kod == 2 and "--prin" in out
