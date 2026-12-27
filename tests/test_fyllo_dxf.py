"""ΣΧΕΔ-02, ADR-0017: φύλλο λεπτομερειών σε DXF από το ημερολόγιό του, και ο έλεγχος του DWG. Φανταστικό φύλλο."""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from ezdxf.document import Drawing
from ezdxf.filemanagement import readfile
from ezdxf.math import Vec3

from pagonis_bim.cli import main
from pagonis_bim.fyllo_dxf import LathosImerologiou, diavase, elegxos, ftiaxe, idiotites, synopsi

W, H = 420.0, 297.0
MONTELO = {"ktirio": "X", "arxeio": "DOKIMASTIKO.ifc", "ekdosi": "v1", "sha256": "0" * 64}
STOIXEIA = {
    "kodikos": "T-01",
    "onoma": "Δοκιμαστικό φύλλο",
    "anatheorisi": "P01",
    "imerominia": "2026-01-01",
    "katastasi": "proxeiro",
    "kataskevi": {"montela": [MONTELO]},
}


def _poly(stroma: str, R: list[list[list[float]]], **a: Any) -> dict[str, Any]:
    vasi = {"kleisto": True, "pen": 0.25, "col": "#000", "fill": "none", "dash": None, "p": 0, "s": None}
    return {"e": "poly", "l": stroma, "R": R, **vasi, **a}


def _text(t: str, x: float, y: float, **a: Any) -> dict[str, Any]:
    vasi = {"h": 2.5, "anchor": "start", "col": "#000", "bold": False, "rot": 0, "maska": False, "p": None, "s": None}
    return {"e": "text", "l": "A-ANNO-TEXT", "t": t, "x": x, "y": y, **vasi, **a}


def _orthogonio(x: float, y: float, w: float, h: float) -> list[list[float]]:
    return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]


def _grammes_45(x: float, y: float, w: float, h: float, vima: float) -> list[list[list[float]]]:
    """Γραμμές 45° μέσα στο ορθογώνιο, από την αρχή των αξόνων (x, y+h): ό,τι θα έγραφε το script στο SVG."""
    R, b, k = [], vima * math.sqrt(2), 1
    while k * b < w + h:
        c = k * b  # u + v = c, με u δεξιά και v πάνω από την κάτω αριστερή γωνία· γωνία 135°
        a0, a1 = max(0.0, c - h), min(w, c)
        if a1 - a0 > 0.2:
            R.append([[x + a0, y + h - (c - a0)], [x + a1, y + h - (c - a1)]])
        k += 1
    return R


def fyllo() -> dict[str, Any]:
    """Δύο λεπτομέρειες, 1:10 και 1:5: υλικό με διαγράμμιση, άλλο υλικό από πάνω του, διάσταση, ετικέτα, κείμενα."""
    tomi, pano, lefko = _orthogonio(50, 50, 40, 30), _orthogonio(60, 50, 10, 30), _orthogonio(75, 60, 5, 5)
    yliko = {"e": "yliko", "l": "A-DETL-CONC", "p": 0, "pen": 0.5, "col": "#000"}
    simasies = [
        {
            **yliko,
            "onoma": "Σκυρόδεμα",
            "fill": "#6b737c",
            "R": [tomi],
            "diagrammiseis": [
                {"gonia": 135, "vima": 2.0, "arxi": [50, 80], "pen": 0.13, "col": "#111", "dash": None, "enal": None}
            ],
        },
        {**yliko, "l": "A-DETL-INSU", "onoma": "Μόνωση", "fill": "#ffd34d", "R": [pano], "diagrammiseis": []},
        {**yliko, "l": "A-DETL-FNSH", "onoma": "Κενό", "fill": "#fff", "R": [lefko], "diagrammiseis": []},
        {
            "e": "diastasi",
            "l": "A-ANNO-DIMS",
            "a": [50, 85],
            "b": [90, 85],
            "off": 0,
            "h": 2.5,
            "prooptikes": False,
            "arithmoi": [{"t": "400", "x": 70, "y": 84, "h": 2.5, "rot": 0}],
            "p": 0,
        },
        {
            "e": "etiketa",
            "l": "A-ANNO-TEXT",
            "grammes": ["Σκυρόδεμα, πάχος", "300\u00a0mm"],
            "x": 110,
            "y": 60,
            "h": 2.5,
            "vima": 4.5,
            "anchor": "start",
            "col": "#000",
            "odigos": [[109, 59], [106, 59], [85, 70]],
            "akro": 0.5,
            "pen": 0.13,
            "p": 0,
        },
    ]
    stoixeia = [
        _poly("G-ANNO-TTLB", [_orthogonio(10, 10, 400, 277)], p=None, pen=0.7),
        _text("ΠΡΟΧΕΙΡΟ, ΟΧΙ ΓΙΑ ΚΑΤΑΣΚΕΥΗ", 300, 250, col="#b00000", bold=True, l="G-ANNO-TTLB"),
        {"e": "eikona", "l": "G-ANNO-TTLB", "x": 380, "y": 250, "w": 20, "h": 10, "arxeio": "sima.png"}
        | {"p": None, "s": None},
        _poly("A-DETL-CONC", [tomi], s=0, fill="#6b737c", pen=0),
        _poly("A-DETL-CONC", _grammes_45(50, 50, 40, 30, 2.0), s=0, kleisto=False, pen=0.13, col="#111"),
        _poly("A-DETL-CONC", [tomi], s=0, pen=0.5),
        _poly("A-DETL-INSU", [pano], s=1, fill="#ffd34d", pen=0.5),
        _poly("A-DETL-FNSH", [lefko], s=2, fill="#fff", pen=0.5),
        _poly("A-DETL-BRKL", [[[90, 48], [90, 82]]], kleisto=False, pen=0.8, col="#fff"),
        _poly("A-DETL-PROP", [[[50, 45], [90, 45]]], kleisto=False, dash="1.2 .6"),
        _text("Λεπτομέρεια\u00a01", 50, 40, p=0, bold=True),
        {"e": "kyklos", "l": "A-ANNO-SYMB", "x": 45, "y": 39, "r": 3, "pen": 0.25, "col": "#000", "fill": "none"}
        | {"p": 0, "s": None},
        _poly("A-ANNO-DIMS", [[[50, 85], [90, 85]]], s=3, kleisto=False, pen=0.13),
        _text("400", 70, 84, s=3, p=0, anchor="middle", l="A-ANNO-DIMS"),
        _poly("A-ANNO-TEXT", [[[109, 59], [106, 59], [85, 70]]], s=4, kleisto=False, pen=0.13),
        _text("Σκυρόδεμα, πάχος", 110, 60, s=4, p=0),
        _text("300\u00a0mm", 110, 64.5, s=4, p=0),
        _poly("A-DETL-PROP", [_orthogonio(220, 60, 30, 20)], p=1),
        _text("Λεπτομέρεια 2", 220, 50, p=1),
    ]
    return {
        "v": 1,
        "titlos": "T-01 Δοκιμαστικό φύλλο",
        "w": W,
        "h": H,
        "svg": "t-01.svg",
        "parathyra": [
            {"klimaka": 10, "kouti": [0, 0.4, 0, 0.3], "x": 50, "y": 50, "w": 40, "h": 30},
            {"klimaka": 5, "kouti": [0, 0.15, 0, 0.1], "x": 220, "y": 60, "w": 30, "h": 20},
        ],
        "stoixeia": stoixeia,
        "simasies": simasies,
    }


SYMVOLA = {"sima.png": {"w": 20, "h": 10, "omades": [{"fill": "#223758", "R": [[[0, 0], [1, 0], [1, 1], [0, 1]]]}]}}


def _dxf(tmp_path: Path, j: dict[str, Any] | None = None) -> tuple[dict[str, Any], Drawing]:
    """Το DXF γραμμένο και ξαναδιαβασμένο, όπως θα το έβλεπε το CAD."""
    j = j or fyllo()
    d, anafora = ftiaxe(j, SYMVOLA, idiotites(STOIXEIA, b"<svg/>"))
    assert not anafora.diastaseis_xoris_metrisi
    assert not anafora.eikones_pou_leipoun
    assert not d.audit().errors
    d.saveas(tmp_path / "t.dxf")
    return j, readfile(tmp_path / "t.dxf")


def test_model_space_se_pragmatiko_megethos(tmp_path: Path) -> None:
    _, d = _dxf(tmp_path)
    assert (d.dxfversion, d.header["$INSUNITS"], d.header["$TILEMODE"]) == ("AC1032", 4, 1)  # ανοίγει στο Model
    dim = d.modelspace().query("DIMENSION").first
    assert dim is not None
    assert dim.get_measurement() == pytest.approx(400)  # 40 mm χαρτιού σε 1:10
    assert dim.dxf.text == ""  # ο αριθμός είναι η μέτρηση, όχι γραμμένο κείμενο
    parathyra = [v for v in d.paperspace("T-01").query("VIEWPORT") if v.dxf.id != 1]
    assert {round(v.dxf.view_height / v.dxf.height, 6) for v in parathyra} == {5, 10}
    assert all(v.dxf.flags & 16384 for v in parathyra)
    assert d.layers.get("A-ANNO-NPLT").is_off() and not d.layers.get("A-ANNO-NPLT").dxf.plot
    assert {e.dxftype() for e in d.paperspace("T-01")} == {"VIEWPORT"}  # όλο το φύλλο είναι στο Model


def test_keimena_diagrammiseis_layers(tmp_path: Path) -> None:
    _, d = _dxf(tmp_path)
    msp = d.modelspace()
    assert [m.plain_text() for m in msp.query("MTEXT")] == ["Λεπτομέρεια 1", "Λεπτομέρεια 2"]  # χωρίς δεσμευτικό κενό
    (odigos,) = msp.query("MULTILEADER")
    assert "Σκυρόδεμα, πάχος" in odigos.context.mtext.default_content
    assert not msp.query("TEXT LEADER")
    motiva = [h for h in msp.query("HATCH") if h.pattern is not None and h.pattern.lines]
    assert [h.dxf.layer for h in motiva] == ["A-DETL-CONC"]
    f = motiva[0].pattern.lines[0]
    assert f.offset.magnitude == pytest.approx(20)  # 2 mm χαρτιού σε 1:10
    assert {"A-DETL-CONC", "A-DETL-INSU", "A-ANNO-DIMS", "G-ANNO-TTLB"} <= {x.dxf.name for x in d.layers}


def test_oti_skepazetai_den_menei_apo_kato(tmp_path: Path) -> None:
    _, d = _dxf(tmp_path)
    msp = d.modelspace()
    gemisma = next(h for h in msp.query("HATCH[layer=='A-DETL-CONC']") if h.dxf.solid_fill)
    emvado = sum(
        abs(_embado([(x, y) for x, y, *_ in p.vertices])) * (1 if p.path_type_flags & 1 else -1)  # έξω, αλλιώς τρύπα
        for p in gemisma.paths
    )
    # 400×300 χωρίς τη μόνωση 100×300 και χωρίς το κενό 50×50
    assert emvado == pytest.approx(400 * 300 - 100 * 300 - 50 * 50, rel=1e-2)
    # κανένα άσπρο μπάλωμα, και η λευκή γραμμή θραύσης έσβησε τη δεξιά ακμή αντί να ζωγραφιστεί
    assert not [e for e in msp if e.rgb == (255, 255, 255)]
    assert not msp.query("*[layer=='A-DETL-BRKL']")


def _embado(v: list[tuple[float, float]]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(v, [*v[1:], v[0]], strict=True)) / 2


def test_elegxos_prasino_kai_noumera(tmp_path: Path) -> None:
    j, d = _dxf(tmp_path)
    assert elegxos(j, d, d) == []
    s = synopsi(j, d)
    assert s["diastaseis"] == ["400"]
    assert s["keimena"] == 4
    assert s["grammes_diagrammisis"]["idies"] > 10
    assert dict(d.header.custom_vars.properties)["Montelo X"] == f"DOKIMASTIKO.ifc · v1 · sha256 {'0' * 64}"


def _grammi_motivou(d: Drawing) -> Any:
    return next(h for h in d.modelspace().query("HATCH") if h.pattern is not None and h.pattern.lines).pattern.lines[0]


def _arxi(d: Drawing) -> None:
    f = _grammi_motivou(d)
    f.base_point = f.base_point + f.offset * 0.5


def _vima(d: Drawing) -> None:
    f = _grammi_motivou(d)
    f.offset = f.offset * 1.1


def _diastasi(d: Drawing) -> None:
    e = d.modelspace().query("DIMENSION").first
    e.dxf.defpoint2 = e.dxf.defpoint2 + Vec3(3, 0, 0)


def _othoni(d: Drawing) -> None:
    next(iter(d.modelspace().query("DIMENSION").first.get_geometry_block().query("MTEXT"))).text = "401"


def _keimeno(d: Drawing) -> None:
    d.modelspace().query("MTEXT").first.text += "."


def _klimaka(d: Drawing) -> None:
    next(v for v in d.paperspace("T-01").query("VIEWPORT") if v.dxf.id != 1).dxf.view_height *= 1.01


def _leipei(d: Drawing) -> None:
    d.modelspace().delete_entity(d.modelspace().query("CIRCLE").first)


def _grammi(d: Drawing) -> None:
    e = d.modelspace().query("LINE[layer=='A-DETL-PROP']").first
    e.dxf.end = e.dxf.end + Vec3(0.5, 0, 0)


def _anatheorisi(d: Drawing) -> None:
    d.header.custom_vars.replace("Anatheorisi", "P02")


def _monades(d: Drawing) -> None:
    d.header["$INSUNITS"] = 6


@pytest.mark.parametrize(
    ("allagi", "minyma"),
    [
        (_arxi, "διαγράμμιση «Σκυρόδεμα»"),
        (_vima, "διαγράμμιση «Σκυρόδεμα»"),
        (_diastasi, "διάσταση"),
        (_othoni, "στην οθόνη δείχνει «401»"),
        (_keimeno, "λέξεις"),
        (_klimaka, "κλίμακες"),
        (_leipei, "CIRCLE"),
        (_grammi, "άλλαξε μέγεθος"),
        (_anatheorisi, "ιδιότητες αρχείου"),
        (_monades, "μονάδες"),
    ],
)
def test_kathe_diafora_kokkino(tmp_path: Path, allagi: Callable[[Drawing], None], minyma: str) -> None:
    j, dothike = _dxf(tmp_path)
    dwg = readfile(tmp_path / "t.dxf")
    allagi(dwg)
    assert any(minyma in t for t in elegxos(j, dothike, dwg))


def test_diastasi_pou_den_metra_oso_grafei(tmp_path: Path) -> None:
    j = fyllo()
    j["simasies"][3]["arithmoi"][0]["t"] = "350"
    _, anafora = ftiaxe(j, SYMVOLA)
    assert anafora.diastaseis_xoris_metrisi == ["350 (απόσταση 400.0 mm)"]


def test_imerologio_me_agnosto_stoixeio_stamata(tmp_path: Path) -> None:
    j = fyllo()
    j["stoixeia"].append({"e": "svg", "l": "0", "p": None, "s": None})
    p = tmp_path / "i.json"
    p.write_text(json.dumps(j), encoding="utf-8")
    with pytest.raises(LathosImerologiou, match="άγνωστο είδος"):
        diavase(p)


def test_entoles(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    arxeia = {"i.json": fyllo(), "s.json": STOIXEIA, "v.json": SYMVOLA}
    for onoma, j in arxeia.items():
        (tmp_path / onoma).write_text(json.dumps(j), encoding="utf-8")
    (tmp_path / "t.svg").write_text("<svg/>", encoding="utf-8")
    i, s, v, svg, dxf = (str(tmp_path / x) for x in ("i.json", "s.json", "v.json", "t.svg", "T-01.dxf"))
    assert main(["fyllo-dxf", i, s, dxf, "--svg", svg, "--symvola", v]) == 0
    assert main(["fyllo-dxf", i, s, dxf, "--svg", svg, "--symvola", v]) == 2  # δεν γράφει πάνω σε υπάρχον
    assert main(["fyllo-dxf", i, s, str(tmp_path / "b.dxf"), "--svg", svg]) == 1  # το σήμα λείπει, το λέει
    assert "sima.png" in capsys.readouterr().out
    assert main(["fyllo-dxf-elegxos", i, dxf, dxf, "--anafora", str(tmp_path / "a.json")]) == 0
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["lathi"] == []
    d = readfile(dxf)
    _keimeno(d)
    d.saveas(tmp_path / "allo.dxf")
    assert main(["fyllo-dxf-elegxos", i, dxf, str(tmp_path / "allo.dxf")]) == 1
