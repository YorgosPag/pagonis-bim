"""ΣΧΕΔ-02, ADR-0017: όλα τα φύλλα ενός πακέτου σε DXF και DWG, και ό,τι κάνει τα αντικείμενα να αλλάζουν στο CAD."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from ezdxf.filemanagement import readfile
from tests.test_fyllo_dxf import STOIXEIA, SYMVOLA, _dxf, _text, fyllo, san_cad, svg_tou

from pagonis_bim.cli import main
from pagonis_bim.fyllo_dxf import elegxos, ftiaxe, paketo
from pagonis_bim.fyllo_dxf.dxf import metrisi_mesa
from pagonis_bim.fyllo_dxf.keimena import anadiplosi, pedia
from pagonis_bim.fyllo_dxf.pigi import tairiase


# ---- αριθμοί και κείμενα ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("t", "metro", "anoxi", "keimeno", "timi", "dec", "lfac"),
    [
        ("400", 400.3, 0.0, "<>", 400.0, 0, 1.0),
        ("≥ 900 καθαρό", 900.0, 0.0, "≥ <> καθαρό", 900.0, 0, 1.0),
        ("12,5", 12.5, 0.0, "<>", 12.5, 1, 1.0),
        ("2,70 m", 2700.0, 0.0, "<> m", 2.7, 2, 0.001),
        ("2 × 150 = 300", 300.0, 0.0, "2 × 150 = <>", 300.0, 0, 1.0),
        ("396", 400.0, 5.0, "<>", 396.0, 0, 1.0),
    ],
)
def test_o_arithmos_tou_fyllou_ginetai_metrisi(
    t: str, metro: float, anoxi: float, keimeno: str, timi: float, dec: int, lfac: float
) -> None:
    k, n = metrisi_mesa(t, metro, anoxi)
    assert n is not None
    assert (k, n.timi, n.dec, n.lfac) == (keimeno, timi, dec, lfac)


@pytest.mark.parametrize("t", ["396", "4 000", "400,5", "Ø400,1"])
def test_arithmos_pou_den_einai_i_apostasi_menei_keimeno(t: str) -> None:
    assert metrisi_mesa(t, 400.0) == (t, None)


def _me_diastasi(a: list[float], keimeno: str) -> dict[str, Any]:
    j = fyllo()
    j["simasies"][3] |= {"a": a, "arithmoi": [{"t": keimeno, "x": 70, "y": 84, "h": 2.5, "rot": 0}]}
    next(q for q in j["stoixeia"] if q["s"] == 3 and q["e"] == "text")["t"] = keimeno
    return j


def test_diastasi_piani_ti_geometria_otan_grafei_auto_pou_metra_ekeini(tmp_path: Path) -> None:
    # το φύλλο έδωσε σημείο 4 mm πιο μέσα (0,4 mm χαρτιού σε 1:10), αλλά γράφει το 400 του ίδιου του σχεδίου
    _, d = _dxf(tmp_path, _me_diastasi([50.4, 85], "400"))
    dim = d.modelspace().query("DIMENSION").first
    assert dim is not None
    assert (dim.get_measurement(), dim.dxf.text) == (pytest.approx(400), "")
    # αριθμός που δεν τον μετρά τίποτα στο σχέδιο: μένει όπως τον γράφει το φύλλο, και αναφέρεται
    d, anafora = ftiaxe(_me_diastasi([50.4, 85], "393"), SYMVOLA)
    dim = d.modelspace().query("DIMENSION").first
    assert dim is not None
    assert dim.dxf.text == "393"
    assert anafora.diastaseis_xoris_metrisi == ["393 (απόσταση 396.0 mm)"]


def test_paragrafos_anadiplonetai_mono_opou_einai_vevaio() -> None:
    def platos(t: str) -> float:
        return float(len(t))

    assert anadiplosi(["ένα δύο", "τρία"], 1.0, platos) == ("ένα δύο τρία", 10.0)
    assert anadiplosi(["ένα", "δύο τρία"], 1.0, platos) == ("ένα\\Pδύο τρία", 0.0)  # η επόμενη λέξη χωρούσε
    assert anadiplosi(["ένα {δύο}"], 1.0, platos) == ("ένα \\{δύο\\}", 0.0)


def test_etiketa_kratei_tis_seires_tou_fyllou(tmp_path: Path) -> None:
    _, d = _dxf(tmp_path)
    (e,) = d.modelspace().query("MULTILEADER")
    mt = e.context.mtext  # type: ignore[attr-defined]
    assert mt.default_content.endswith(";Σκυρόδεμα, πάχος\\P300 mm")
    assert mt.width == 0  # χωρίς αναδίπλωση: το CAD δεν αλλάζει σειρά σε άλλη λέξη


def test_pedia_pinakidas() -> None:
    S = [
        _text("Κλίμακα", 10, 10, col="#555"),
        _text("1:10", 10, 14),
        _text("Έλεγχος", 40, 10, col="#555"),
    ]
    assert pedia(S, [0, 1, 2]) == ({1: "ΚΛΙΜΑΚΑ"}, {2: "ΕΛΕΓΧΟΣ"})


def test_gematos_kyklos_demenos_me_ti_grammi_tou(tmp_path: Path) -> None:
    j = fyllo()
    kyklos = next(q for q in j["stoixeia"] if q["e"] == "kyklos")
    kyklos |= {"l": "A-DETL-PROP", "fill": "#d33"}
    _, d = _dxf(tmp_path, j)
    assert elegxos(j, d, d) == []
    allo = readfile(tmp_path / "t.dxf")
    h = next(h for h in allo.modelspace().query("HATCH[layer=='A-DETL-PROP']"))
    h.remove_association()  # type: ignore[attr-defined]
    assert any(t.startswith("διαγράμμιση") for t in elegxos(j, d, allo))


# ---- είναι το ημερολόγιο αυτού του SVG; ------------------------------------------------------------------------------
def test_imerologio_allou_fyllou_den_ginetai_dekto() -> None:
    j = fyllo()
    assert tairiase(j, svg_tou(j)) == (j, [])
    allo = fyllo()
    allo["stoixeia"][17]["R"][0][0][0] += 0.02
    assert tairiase(j, svg_tou(allo))[1] == ["στοιχείο 17 (poly): άλλη θέση ή άλλο σχήμα"]
    for pedio, timi in (("fill", "#123456"), ("col", "#123456"), ("pen", 0.7), ("dash", "2 1"), ("kleisto", False)):
        allo = fyllo()
        allo["stoixeia"][17][pedio] = timi
        assert tairiase(j, svg_tou(allo))[1] == ["στοιχείο 17 (poly): άλλο χρώμα, γέμισμα ή γραμμή"], pedio
    allo = fyllo()
    allo["stoixeia"][1]["t"] = "ΑΛΛΟ"
    (t,) = tairiase(j, svg_tou(allo))[1]
    assert "«ΑΛΛΟ» στο SVG" in t
    for i, pedio, diafora in ((11, "x", 0.02), (10, "x", 0.02), (2, "x", 0.02), (10, "rot", 5), (10, "h", 0.2)):
        neo = fyllo()
        neo["stoixeia"][i][pedio] += diafora
        assert any(t.startswith(f"στοιχείο {i} (") for t in tairiase(j, svg_tou(neo))[1]), (i, pedio)
    for xeno in ('<line x1="0" y1="0" x2="9" y2="9" stroke="#000"/>', '<rect width="20" height="10"/>'):
        (t,) = tairiase(j, svg_tou(j).replace("</svg>", f"{xeno}</svg>"))[1]
        assert "δεν υπάρχει στο ημερολόγιο" in t
    del allo["stoixeia"][-1]
    assert tairiase(j, svg_tou(allo))[1] == ["το SVG έχει 18 στοιχεία, το ημερολόγιο 19"]


def test_aorato_sxima_tou_svg_den_metra() -> None:
    """Η σελίδα βάζει στο SVG και σχήματα που κρατούν μόνο το όνομα ενός στοιχείου. Ό,τι ζωγραφίζει έστω κάτι μετρά."""
    j = fyllo()

    def me(gnorismata: str) -> list[str]:
        return tairiase(
            j, svg_tou(j).replace("</defs>", f'</defs><path data-onoma="Τοίχος" d="M0 0L9 9" {gnorismata}/>')
        )[1]

    assert me('fill="none"') == me('fill="none" stroke="none"') == []
    for g in ("", 'fill="#fff" stroke="none"', 'fill="none" stroke="#000"', 'fill="none" style="stroke:#000"'):
        assert me(g) == ["το SVG έχει 20 στοιχεία, το ημερολόγιο 19"], g


def test_metavlito_pedio_apo_to_svg() -> None:
    j, allo = fyllo(), fyllo()
    j["stoixeia"][1]["metavlito"] = allo["stoixeia"][1]["metavlito"] = "katastasi"
    allo["stoixeia"][1]["t"] = "ΕΓΚΡΙΘΗΚΕ"
    neo, diafores = tairiase(j, svg_tou(allo))
    assert diafores == []
    assert neo["stoixeia"][1]["t"] == "ΕΓΚΡΙΘΗΚΕ"
    assert j["stoixeia"][1]["t"] != "ΕΓΚΡΙΘΗΚΕ"  # το αρχικό ημερολόγιο δεν αλλάζει


# ---- ολόκληρο πακέτο -------------------------------------------------------------------------------------------------
class _Paketo:
    """Φάκελος με δύο φύλλα και τα ημερολόγιά τους, ο φάκελος παράδοσης, και ένα CAD που γυρίζει ό,τι του δίνουν."""

    def __init__(self, riza: Path) -> None:
        self.paketo, self.imer, self.exodos, self.cad = (riza / x for x in ("paketo", "imer", "exodos", "cad"))
        for f in (self.paketo, self.imer, self.cad / "DWG", self.cad / "RT"):
            f.mkdir(parents=True)
        (riza / "v.json").write_text(json.dumps(SYMVOLA), encoding="utf-8")
        self.symvola = str(riza / "v.json")
        self.fylla: dict[str, dict[str, Any]] = {}
        for i in ("a", "b"):
            self.vale(i, "P01")

    def vale(
        self, i: str, anatheorisi: str, titlos: str = "Λεπτομέρεια 2", imerologio: bool = True, kodikos: str = ""
    ) -> None:
        j = fyllo()
        j["stoixeia"][-1]["t"] = titlos
        svg = svg_tou(j)
        (self.paketo / f"{i}.svg").write_text(svg, encoding="utf-8", newline="")
        if imerologio:
            (self.imer / f"{i}.json").write_text(json.dumps(j), encoding="utf-8")
        self.fylla[i] = {
            **STOIXEIA,
            "id": i,
            "eidos": "leptomereia",
            "kodikos": kodikos or f"T-{i}",
            "anatheorisi": anatheorisi,
            "arxeio": f"{i}.svg",
            "sha256": hashlib.sha256(svg.encode()).hexdigest(),
        }
        self.grapse()

    def grapse(self) -> None:
        allo = {"id": "k", "eidos": "katopsi", "arxeio": "k.svg"}
        t = json.dumps({"sxedia": [*self.fylla.values(), allo]})
        (self.paketo / "sxedia_index.json").write_text(t, encoding="utf-8")

    def vgale(self, *alla: str) -> int:
        vasi = ["--paketo", str(self.paketo), "--imerologia", str(self.imer), "--symvola", self.symvola]
        return main(["fyllo-dxf-paketo", str(self.exodos), *vasi, *alla])

    def metetrepse(self) -> int:
        """Ό,τι υπάρχει στο DXF/ γυρίζει από το CAD, και ελέγχεται."""
        for p in (self.exodos / "DXF").glob("*.dxf"):
            d = readfile(p)
            san_cad(d)
            d.saveas(self.cad / "RT" / p.name)
            (self.cad / "DWG" / f"{p.stem}.dwg").write_bytes(b"AC1032" + p.stem.encode())
        return main(["fyllo-dxf-paketo", str(self.exodos), "--dwg", str(self.cad)])

    def lista(self) -> dict[str, Any]:
        F: dict[str, Any] = json.loads((self.exodos / "lista.json").read_text(encoding="utf-8"))["fylla"]
        return F

    def arxeia(self, f: str) -> list[str]:
        return sorted(p.name for p in (self.exodos / f).glob("*"))


@pytest.fixture
def p(tmp_path: Path) -> _Paketo:
    return _Paketo(tmp_path)


def test_xanavgainoun_mono_osa_allaxan(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    assert p.vgale() == 0
    assert p.arxeia("DXF") == ["T-a_P01.dxf", "T-b_P01.dxf"]
    assert p.metetrepse() == 0
    b = p.lista()["b"]
    assert b["dwg"]["arxeio"] == "T-b_P01.dwg"
    assert b["dwg"]["sha256"] == hashlib.sha256((p.exodos / "DWG" / "T-b_P01.dwg").read_bytes()).hexdigest()
    capsys.readouterr()
    assert p.vgale() == 0
    assert "βγήκαν 0 DXF" in capsys.readouterr().out

    p.vale("a", "P02", titlos="Νέος τίτλος")
    assert p.vgale() == 0
    assert "βγήκαν 1 DXF" in capsys.readouterr().out
    # το παλιό φύλλο έφυγε από παντού, το άλλο δεν άγγιξε κανείς
    assert (p.arxeia("DXF"), p.arxeia("DWG")) == (["T-a_P02.dxf", "T-b_P01.dxf"], ["T-b_P01.dwg"])
    assert p.lista()["a"]["dwg"] is None
    assert p.lista()["b"] == b


AORATO = '<path data-onoma="Τοίχος" d="M0 0L9 9" fill="none" stroke="none"/></svg>'


def _allaxe_svg(p: _Paketo, i: str, palio: str, neo: str) -> str:
    """Άλλο ζωντανό SVG για το φύλλο, με το ημερολόγιό του όπως ήταν."""
    f = p.paketo / f"{i}.svg"
    t = f.read_text(encoding="utf-8")
    assert palio in t
    f.write_text(t.replace(palio, neo, 1), encoding="utf-8", newline="")
    p.fylla[i]["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
    p.grapse()
    return str(p.fylla[i]["sha256"])


def test_idio_sxedio_kratei_to_elegmeno_dwg(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    p.vgale()
    p.metetrepse()
    prin = p.lista()
    neo = _allaxe_svg(p, "a", "</svg>", AORATO)
    capsys.readouterr()
    assert p.vgale() == 0
    out = capsys.readouterr().out
    assert "= T-a_P01: άλλο SVG, ίδιο σχέδιο" in out and "βγήκαν 0 DXF" in out
    a = p.lista()["a"]
    assert (a["svg_sha256"], a["svg_sha256_dxf"]) == (neo, prin["a"]["svg_sha256"])
    assert neo != prin["a"]["svg_sha256"]
    assert a == {**prin["a"], "svg_sha256": neo}
    assert p.lista()["b"] == prin["b"]


def _allo_imerologio(allagi: Callable[[dict[str, Any]], None]) -> Callable[[_Paketo], None]:
    def kane(p: _Paketo) -> None:
        j = json.loads((p.imer / "a.json").read_text(encoding="utf-8"))
        allagi(j)
        (p.imer / "a.json").write_text(json.dumps(j), encoding="utf-8")
        svg = svg_tou(j).encode()
        (p.paketo / "a.svg").write_bytes(svg)
        p.fylla["a"]["sha256"] = hashlib.sha256(svg).hexdigest()

    return kane


def _pinakida(pedio: str, timi: Any) -> Callable[[_Paketo], None]:
    return lambda p: p.fylla["a"].update({pedio: timi})


ALLO_MONTELO = {"montela": [{"ktirio": "A", "arxeio": "allo.ifc", "sha256": "0" * 64}]}


@pytest.mark.parametrize(
    "allagi",
    [
        _allo_imerologio(
            lambda j: j["stoixeia"][17]["R"][0][0].__setitem__(0, j["stoixeia"][17]["R"][0][0][0] + 0.001)
        ),
        _allo_imerologio(lambda j: j["stoixeia"][17].update(col="#123456")),
        _allo_imerologio(lambda j: j["stoixeia"][1].update(t="Άλλο κείμενο")),
        _allo_imerologio(lambda j: j["stoixeia"][1].update(h=2.6)),
        _allo_imerologio(lambda j: j["simasies"][0].update(onoma="Άλλο υλικό")),
        _pinakida("onoma", "Άλλο όνομα"),
        _pinakida("imerominia", "2026-01-02"),
        _pinakida("katastasi", "egkrisi"),
        _pinakida("kataskevi", ALLO_MONTELO),
    ],
    ids=["ontotita", "xroma", "keimeno", "ypsos", "yliko", "onoma", "imerominia", "katastasi", "montelo"],
)
def test_mia_allagi_sto_sxedio_akyronei_to_dwg(p: _Paketo, allagi: Callable[[_Paketo], None]) -> None:
    p.vgale()
    p.metetrepse()
    b = p.lista()["b"]
    allagi(p)
    p.grapse()
    p.vgale()
    a = p.lista().get("a")
    assert a is None or a["dwg"] is None
    assert p.arxeia("DWG") == ["T-b_P01.dwg"]
    assert p.lista()["b"] == b


def test_allagi_mono_sto_svg_den_kratei_to_dwg(p: _Paketo) -> None:
    """Η εικόνα μέσα στο SVG δεν φαίνεται στο ημερολόγιο: και τότε το σχέδιο είναι άλλο."""
    p.vgale()
    p.metetrepse()
    _allaxe_svg(p, "a", "<image ", '<image href="data:allo" ')
    assert p.vgale() == 0
    assert p.lista()["a"]["dwg"] is None


@pytest.mark.parametrize("allo_svg", [False, True])
def test_xoris_imerologio_to_dwg_den_isxyei(p: _Paketo, allo_svg: bool) -> None:
    p.vgale()
    p.metetrepse()
    (p.exodos / "IMEROLOGIA" / "T-a_P01.json").unlink()
    if allo_svg:
        _allaxe_svg(p, "a", "</svg>", AORATO)
    assert p.vgale() == 0
    assert p.lista()["a"]["dwg"] is None
    assert p.arxeia("DWG") == ["T-b_P01.dwg"]


def test_dwg_tis_listas_pou_leipei_apo_ton_fakelo_xanavgainei(p: _Paketo) -> None:
    p.vgale()
    p.metetrepse()
    (p.exodos / "DWG" / "T-a_P01.dwg").unlink()
    (p.exodos / "DWG" / "T-b_P01.dwg").write_bytes(b"AC1032 allo")
    assert p.vgale() == 0
    assert [e["dwg"] for e in p.lista().values()] == [None, None]
    assert p.metetrepse() == 0
    assert p.arxeia("DWG") == ["T-a_P01.dwg", "T-b_P01.dwg"]


def test_fyllo_pou_efyge_apo_to_paketo(p: _Paketo) -> None:
    p.vgale()
    p.metetrepse()
    del p.fylla["a"]
    p.grapse()
    assert p.vgale("--mono", "b") == 0
    assert set(p.lista()) == {"a", "b"}  # όποιος ζητά ένα φύλλο δεν αλλάζει τα άλλα
    assert p.vgale() == 0
    assert (set(p.lista()), p.arxeia("DWG"), p.arxeia("IMEROLOGIA")) == ({"b"}, ["T-b_P01.dwg"], ["T-b_P01.json"])


@pytest.mark.parametrize("allagi", [{"arxeio": None}, {"eidos": "katopsi"}], ids=["xoris_arxeio", "allo_eidos"])
def test_fyllo_pou_aposyrthike_fevgei(
    p: _Paketo, capsys: pytest.CaptureFixture[str], allagi: dict[str, str | None]
) -> None:
    """Μένει στο ευρετήριο, αλλά δεν παραδίδεται πια."""
    p.vgale()
    p.metetrepse()
    b = p.lista()["b"]
    p.fylla["a"].update(allagi)
    p.grapse()
    assert p.vgale("--mono", "b") == 0
    assert set(p.lista()) == {"a", "b"}
    capsys.readouterr()
    assert p.vgale() == 0
    assert "− T-a_P01: δεν ισχύει πια, σβήστηκε μαζί με το ελεγμένο DWG" in capsys.readouterr().out
    assert p.lista() == {"b": b}
    assert (p.arxeia("DXF"), p.arxeia("DWG")) == (["T-b_P01.dxf"], ["T-b_P01.dwg"])
    assert p.arxeia("IMEROLOGIA") == ["T-b_P01.json"]


@pytest.mark.parametrize("prin", ["topografiko", "leptomereia"], ids=["neo", "allaxe_eidos"])
def test_eidos_pou_zitithike_menei_kai_xoris_na_ksanazitithei(p: _Paketo, prin: str) -> None:
    p.fylla["a"]["eidos"] = prin
    p.grapse()
    p.vgale("--eidi", f"{prin},leptomereia" if prin == "topografiko" else prin)
    p.metetrepse()
    p.fylla["a"]["eidos"] = "topografiko"
    p.grapse()
    assert p.vgale("--eidi", "topografiko") == 0
    lista = _ola(p)
    assert lista[2]["a"]["eidos"] == "topografiko"
    assert p.vgale() == 0
    assert _ola(p) == lista
    p.fylla["a"]["eidos"] = "katopsi"
    p.grapse()
    assert p.vgale() == 0
    assert set(p.lista()) == {"b"}


def _xoris_eidos(p: _Paketo) -> None:
    """Η λίστα όπως γραφόταν πριν μπει το είδος σε αυτήν."""
    f = p.exodos / "lista.json"
    lista = json.loads(f.read_text(encoding="utf-8"))
    for e in lista["fylla"].values():
        del e["eidos"]
    f.write_text(json.dumps(lista), encoding="utf-8")


def test_palia_lista_xoris_eidos_den_xanei_to_fyllo(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    p.fylla["a"]["eidos"] = "topografiko"
    p.grapse()
    p.vgale("--eidi", "topografiko,leptomereia")
    p.metetrepse()
    _xoris_eidos(p)
    prin = _ola(p)
    capsys.readouterr()
    assert p.vgale() == 0
    assert "T-a_P01: η λίστα δεν γράφει με ποιο είδος βγήκε" in capsys.readouterr().out
    dxf, dwg, lista = _ola(p)
    assert (dxf, dwg, lista["a"]) == (prin[0], prin[1], prin[2]["a"])
    assert lista["b"]["eidos"] == "leptomereia"  # αυτό είναι γνωστό: από εδώ και πέρα αποσύρεται κανονικά
    # όταν ζητηθεί, το είδος γράφεται και το μήνυμα δεν ξαναβγαίνει
    assert p.vgale("--eidi", "topografiko") == 0
    capsys.readouterr()
    assert p.vgale() == 0
    assert "η λίστα δεν γράφει" not in capsys.readouterr().out
    assert p.lista()["a"] == {**prin[2]["a"], "eidos": "topografiko"}


@pytest.mark.parametrize("me_dwg", [False, True], ids=["xoris_dwg", "me_dwg"])
def test_fyllo_pou_pire_to_onoma_aposyrmenou_menei(
    p: _Paketo, capsys: pytest.CaptureFixture[str], me_dwg: bool
) -> None:
    p.vgale()
    p.metetrepse()
    p.fylla["a"]["arxeio"] = None
    p.vale("b", "P01", titlos="Νέο β", kodikos="T-a")
    assert p.vgale("--mono", "b") == 0
    assert {k: e["dxf"] for k, e in p.lista().items()} == {"a": "T-a_P01.dxf", "b": "T-a_P01.dxf"}
    if me_dwg:
        assert p.metetrepse() == 0
    b = p.lista()["b"]
    capsys.readouterr()
    assert p.vgale() == 0
    assert "τα έχει άλλο φύλλο με το ίδιο όνομα" in capsys.readouterr().out
    assert p.lista() == {"b": b}
    assert (p.arxeia("DXF"), p.arxeia("IMEROLOGIA")) == (["T-a_P01.dxf"], ["T-a_P01.json"])
    assert hashlib.sha256((p.exodos / "DXF" / "T-a_P01.dxf").read_bytes()).hexdigest() == b["dxf_sha256"]
    # το παλιό DWG του αποσυρμένου δεν περνά για DWG του νέου
    assert p.arxeia("DWG") == (["T-a_P01.dwg"] if me_dwg else [])
    assert bool(b["dwg"]) is me_dwg


def test_xoris_to_diko_tou_imerologio_menei_exo(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    p.vgale()
    p.vale("a", "P02", titlos="Νέος τίτλος", imerologio=False)
    assert p.vgale() == 1
    assert "κανένα δεν είναι του ζωντανού SVG" in capsys.readouterr().out
    assert set(p.lista()) == {"b"}


def test_nea_ekdosi_xanavgazei_osa_den_exoun_elegmeno_dwg(p: _Paketo, monkeypatch: pytest.MonkeyPatch) -> None:
    p.vgale()
    p.metetrepse()
    p.vale("a", "P02", titlos="Νέος τίτλος")
    p.vgale()
    monkeypatch.setattr(paketo, "EKDOSI", paketo.EKDOSI + 1)
    p.vgale()
    ekdoseis = {k: e["ekdosi"] for k, e in p.lista().items()}
    assert ekdoseis == {"a": paketo.EKDOSI, "b": paketo.EKDOSI - 1}
    assert p.lista()["b"]["dwg"] is not None
    p.vgale("--ola")
    assert {(e["ekdosi"], e["dwg"]) for e in p.lista().values()} == {(paketo.EKDOSI, None)}
    assert p.arxeia("DWG") == []


def test_dwg_pou_den_perna_den_paradidetai(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    p.vgale()
    p.metetrepse()
    d = readfile(p.cad / "RT" / "T-a_P01.dxf")
    capsys.readouterr()
    (p.exodos / "DWG" / "T-a_P01.dwg").unlink()
    d.modelspace().query("MTEXT").first.text += " άλλο"  # type: ignore[union-attr]
    d.saveas(p.cad / "RT" / "T-a_P01.dxf")
    assert main(["fyllo-dxf-paketo", str(p.exodos), "--dwg", str(p.cad)]) == 1
    assert "✗ T-a_P01" in capsys.readouterr().out
    assert p.arxeia("DWG") == ["T-b_P01.dwg"]


def test_svg_pou_den_einai_tou_euretiriou_stamata(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    (p.paketo / "a.svg").write_text("<svg/>", encoding="utf-8")
    assert p.vgale() == 2
    assert "δεν είναι αυτό που γράφει το ευρετήριο" in capsys.readouterr().err
    assert main(["fyllo-dxf-paketo", str(p.exodos)]) == 2  # ούτε --paketo ούτε --dwg


# ---- τίποτα που ισχύει δεν χάνεται, και τίποτα δεν χάνεται σιωπηλά ---------------------------------------------------
def _ola(p: _Paketo) -> tuple[list[str], list[str], dict[str, Any]]:
    return p.arxeia("DXF"), p.arxeia("DWG"), p.lista()


def test_alla_eidi_den_svinontai(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    p.vgale()
    p.metetrepse()
    prin = _ola(p)
    assert p.vgale("--eidi", "leptomereia, katopsi") == 2  # η κάτοψη δεν έχει κωδικό φύλλου
    p.fylla["b"]["eidos"] = "kataskevi"
    p.grapse()
    assert p.vgale("--eidi", "kataskevi") == 0
    assert _ola(p) == prin
    assert p.vgale("--eidi", "leptomereia, kataskevi") == 0
    assert _ola(p) == prin
    assert p.vgale("--eidi", "xxx") == 2
    (p.paketo / "sxedia_index.json").write_text('{"sxedia": []}', encoding="utf-8")
    assert p.vgale() == 2
    assert _ola(p) == prin
    assert "δεν έχει κανένα σχέδιο" in capsys.readouterr().err


def test_kodikos_pou_allaxe_fyllo(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    p.vgale()
    p.vale("a", "P01", titlos="Νέο α", kodikos="T-b")
    p.vale("b", "P01", titlos="Νέο β", kodikos="T-c")
    assert p.vgale() == 0
    assert p.arxeia("DXF") == ["T-b_P01.dxf", "T-c_P01.dxf"]
    assert {k: e["dxf"] for k, e in p.lista().items()} == {"a": "T-b_P01.dxf", "b": "T-c_P01.dxf"}
    assert "Νέο α" in [m.plain_text() for m in readfile(p.exodos / "DXF" / "T-b_P01.dxf").modelspace().query("MTEXT")]
    assert "− T-a_P01: δεν ισχύει πια" in capsys.readouterr().out


@pytest.mark.parametrize("kodikos", ["../../exo", "T/a", "..", "C:T", "t-B"])
def test_kodikos_pou_den_ginetai_onoma(p: _Paketo, kodikos: str) -> None:
    """Έξω από τον φάκελο, σε υποφάκελο, ή πάνω σε άλλο φύλλο στα Windows."""
    p.vgale()
    prin = _ola(p)
    xeno = p.exodos.parent / "exo_P01.dxf"
    xeno.write_text("ξένο αρχείο", encoding="utf-8")
    p.vale("a", "P01", titlos="Νέο", kodikos=kodikos)
    assert p.vgale() == 2
    assert _ola(p) == prin
    assert xeno.read_text(encoding="utf-8") == "ξένο αρχείο"


def test_diplo_id(p: _Paketo) -> None:
    p.fylla["c"] = {**p.fylla["b"], "id": "a"}
    p.grapse()
    assert p.vgale() == 2


def test_eikona_pou_leipei_menei_exo(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    p.symvola = str(p.exodos.parent / "kena.json")
    Path(p.symvola).write_text("{}", encoding="utf-8")
    assert p.vgale() == 1
    assert "sima.png" in capsys.readouterr().out
    assert p.arxeia("DXF") == []


def test_dxf_me_lathos_den_grafetai(p: _Paketo, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(paketo, "elegxos", lambda *_: ["λάθος"])
    assert p.vgale() == 1
    assert (p.arxeia("DXF"), p.lista()) == ([], {})


def test_diorthosi_imerologiou_me_idio_svg(p: _Paketo) -> None:
    j = fyllo()
    j["simasies"][3]["b"] = [91, 85]
    (p.imer / "a.json").write_text(json.dumps(j), encoding="utf-8")
    p.vgale()
    prin = p.lista()
    (p.imer / "a.json").write_text(json.dumps(fyllo()), encoding="utf-8")
    p.vgale()
    assert p.lista()["a"]["dxf_sha256"] != prin["a"]["dxf_sha256"]
    assert p.lista()["b"] == prin["b"]


def test_ola_xoris_imerologia_den_svinei_oti_isxyei(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    p.vgale()
    p.metetrepse()
    prin = _ola(p)
    for f in p.imer.glob("*.json"):
        f.unlink()
    assert p.vgale("--ola") == 1
    assert "μένει ό,τι ίσχυε" in capsys.readouterr().out
    assert _ola(p) == prin


def test_metatropi_pou_den_teleiose(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    p.vgale()
    assert main(["fyllo-dxf-paketo", str(p.exodos), "--dwg", str(p.cad / "xx")]) == 2
    p.metetrepse()
    for e in ("DWG/T-a_P01.dwg", "DWG/T-b_P01.dwg", "lista.json"):
        (p.exodos / e).unlink()
    p.vgale("--ola")
    (p.cad / "RT" / "T-a_P01.dxf").unlink()
    for f in ("DWG/T-b_P01.dwg", "RT/T-b_P01.dxf"):
        (p.cad / f).unlink()
    capsys.readouterr()
    assert main(["fyllo-dxf-paketo", str(p.exodos), "--dwg", str(p.cad)]) == 1
    out = capsys.readouterr().out
    assert "✗ T-a_P01: λείπει το RT" in out
    assert "χωρίς DWG ακόμη: 1 (T-b_P01)" in out


def test_dwg_pou_den_to_egrapse_cad(p: _Paketo, capsys: pytest.CaptureFixture[str]) -> None:
    p.vgale()
    p.metetrepse()
    (p.exodos / "lista.json").unlink()
    p.vgale("--ola")
    (p.cad / "DWG" / "T-a_P01.dwg").write_bytes(b"")
    shutil.copyfile(p.exodos / "DXF" / "T-b_P01.dxf", p.cad / "RT" / "T-b_P01.dxf")
    assert main(["fyllo-dxf-paketo", str(p.exodos), "--dwg", str(p.cad)]) == 1
    out = capsys.readouterr().out
    assert "✗ T-a_P01: 1 λάθη" in out or "✗ T-a_P01: το DWG δεν είναι αρχείο AutoCAD" in out
    assert "δεν το έγραψε CAD" in out
    assert [e["dwg"] for e in p.lista().values()] == [None, None]


def test_dwg_apo_palia_ekdosi_tou_kodika(p: _Paketo, monkeypatch: pytest.MonkeyPatch) -> None:
    p.vgale()
    p.metetrepse()
    monkeypatch.setattr(paketo, "EKDOSI", paketo.EKDOSI + 1)
    p.vgale("--ola")
    assert main(["fyllo-dxf-paketo", str(p.exodos), "--dwg", str(p.cad)]) == 1  # ο φάκελος του CAD είναι ο παλιός
    assert [e["dwg"] for e in p.lista().values()] == [None, None]
