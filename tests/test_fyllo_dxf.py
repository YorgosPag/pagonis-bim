"""ΣΧΕΔ-02, ADR-0017: φύλλο λεπτομερειών σε DXF από το ημερολόγιό του, και ο έλεγχος του DWG. Φανταστικό φύλλο."""

from __future__ import annotations

import json
import math
import struct
from collections.abc import Callable
from pathlib import Path
from typing import Any
from xml.sax.saxutils import quoteattr

import pytest
from ezdxf.document import Drawing
from ezdxf.filemanagement import readfile
from ezdxf.math import Vec3

from pagonis_bim.cli import main
from pagonis_bim.fyllo_dxf import LathosImerologiou, diavase, elegxos, ftiaxe, idiotites, synopsi
from pagonis_bim.fyllo_dxf.dwg import perioxi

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


def _opsi(q: dict[str, Any]) -> str:
    grammi = f'stroke="{q["col"]}" stroke-width="{q["pen"]}"' if q["pen"] else 'stroke="none"'
    return f' fill="{q["fill"]}" {grammi}' + (f' stroke-dasharray="{q["dash"]}"' if q.get("dash") else "")


def svg_tou(j: dict[str, Any]) -> str:
    """Το SVG που θα έγραφε το script του φύλλου μαζί με το ημερολόγιο."""
    S = [f'<rect width="{j["w"]:g}" height="{j["h"]:g}" fill="#fff"/>']
    for q in j["stoixeia"]:
        if q["e"] == "poly":
            d = " ".join("M" + "L".join(f"{x} {y}" for x, y in r) + "Z" * q["kleisto"] for r in q["R"])
            S.append(f'<path d="{d}"{_opsi(q)}/>')
        elif q["e"] == "kyklos":
            S.append(f'<circle cx="{q["x"]}" cy="{q["y"]}" r="{q["r"]}"{_opsi(q)}/>')
        elif q["e"] == "eikona":
            S.append(f'<image x="{q["x"]}" y="{q["y"]}" width="{q["w"]}" height="{q["h"]}"/>')
        else:
            m = f' data-metavlito="{q["metavlito"]}"' if q.get("metavlito") else ""
            r, k = math.radians(q["rot"]), q["h"] / 1000
            c, s = k * math.cos(r), k * math.sin(r)
            thesi = f"matrix({c:.6f} {s:.6f} {s:.6f} {-c:.6f} {q['x']} {q['y']})"
            S.append(f'<g aria-label={quoteattr(q["t"])} fill="{q["col"]}" transform="{thesi}"{m}><use href="#a"/></g>')
    motivo = '<defs><path id="a" d="M0 0L1 1"/></defs>'
    xarti = f'viewBox="0 0 {j["w"]:g} {j["h"]:g}"'
    return f'<svg xmlns="http://www.w3.org/2000/svg" {xarti}>{motivo}{"".join(S)}</svg>'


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


def _msp(erotima: str) -> Callable[[Drawing], Any]:
    return lambda d: d.modelspace().query(erotima).first


def _metakinise(erotima: str, dx: float) -> Callable[[Drawing], None]:
    return lambda d: _msp(erotima)(d).translate(dx, 0, 0)


def _vale(erotima: str, **pedia: Any) -> Callable[[Drawing], None]:
    def kane(d: Drawing) -> None:
        for e in d.modelspace().query(erotima):
            for k, v in pedia.items():
                e.dxf.set(k, v)

    return kane


def _antallagi(d: Drawing) -> None:
    a, b = d.modelspace().query("MTEXT")
    a.text, b.text = b.text, a.text


def _layers(ti: str) -> Callable[[Drawing], None]:
    def kane(d: Drawing) -> None:
        for lay in d.layers:
            if lay.dxf.name.startswith("A-DETL"):
                lay.dxf.set("plot", 0) if ti == "plot" else getattr(lay, ti)()

    return kane


def _kentro_viewport(d: Drawing) -> None:
    v = next(v for v in d.paperspace("T-01").query("VIEWPORT") if v.dxf.view_height / v.dxf.height == pytest.approx(5))
    v.dxf.view_center_point = v.dxf.view_center_point + Vec3(500, 0, 0)


def _viewport_1_5(d: Drawing) -> Any:
    V = d.paperspace("T-01").query("VIEWPORT")
    return next(v for v in V if v.dxf.id != 1 and v.dxf.view_height / v.dxf.height == pytest.approx(5))


def _ola_se_mia_klimaka(d: Drawing) -> None:
    """Η 1:5 μέσα στην κλίμακα του φύλλου 1:10: στο χαρτί μισή, με μισά γράμματα."""
    _viewport_1_5(d).dxf.view_height *= 2


def _alli_thesi_sto_xarti(d: Drawing) -> None:
    v = _viewport_1_5(d)
    v.dxf.center = v.dxf.center + Vec3(-5, 0, 0)


def _kommeno_viewport(d: Drawing) -> None:
    v = _viewport_1_5(d)
    v.dxf.height, v.dxf.view_height = v.dxf.height / 2, v.dxf.view_height / 2


def _miso_vima(d: Drawing) -> None:
    f = _grammi_motivou(d)
    f.offset = f.offset * 0.5


def _pavles_motivou(d: Drawing) -> None:
    _grammi_motivou(d).dash_length_items = [40.0, -10.0]


def _xoris_eikona(d: Drawing) -> None:
    b = d.blocks.get("PINAKIDA")
    b.delete_entity(b.query("INSERT").first)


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
        (_keimeno, "κείμενα του DWG που δεν είναι στο φύλλο"),
        (_antallagi, "δεν είναι στη θέση τους: «Λεπτομέρεια 1», «Λεπτομέρεια 2»"),
        (_vale("MTEXT", rotation=90), "δεν είναι στη θέση τους"),
        (_metakinise("MTEXT", 2500), "δεν είναι στη θέση τους"),
        (_metakinise("CIRCLE", 5000), "γραμμή του φύλλου λείπει ή είναι αλλού"),
        (_metakinise("LWPOLYLINE[layer=='A-DETL-PROP']", 700), "γραμμή του φύλλου λείπει ή είναι αλλού"),
        (_metakinise("INSERT", 10000), "block PINAKIDA"),
        (_metakinise("MULTILEADER", 300), "ετικέτα του φύλλου λείπει, γράφει ή δείχνει αλλού"),
        (_vale("LINE", linetype="Continuous"), "άλλο χρώμα, πάχος ή παύλες"),
        (_vale("CIRCLE", color=1), "άλλο χρώμα, πάχος ή παύλες"),
        (_vale("CIRCLE", lineweight=211), "άλλο χρώμα, πάχος ή παύλες"),
        (_vale("CIRCLE", invisible=1), "αόρατες οντότητες"),
        (_layers("off"), "layers σβηστά"),
        (_layers("freeze"), "layers παγωμένα"),
        (_layers("plot"), "layers που δεν τυπώνονται"),
        (_kentro_viewport, "λείπει ή είναι αλλού"),
        (_ola_se_mia_klimaka, "layout: γράμματα 1.25 mm, το μικρότερο του φύλλου είναι 2.5"),
        (_alli_thesi_sto_xarti, "layout: η λεπτομέρεια «παράθυρο 1» δεν φαίνεται ολόκληρη"),
        (_kommeno_viewport, "layout: η λεπτομέρεια «παράθυρο 1» δεν φαίνεται ολόκληρη"),
        (_kommeno_viewport, "layout: δεν το δείχνει κανένα viewport: «Λεπτομέρεια 2»"),
        (_miso_vima, "διαγράμμιση με άλλο χρώμα, πάχος ή παύλες"),
        (_pavles_motivou, "διαγράμμιση με άλλο χρώμα, πάχος ή παύλες"),
        (_xoris_eikona, "εικόνα sima.png"),
        (_klimaka, "κλίμακες"),
        (_leipei, "CIRCLE"),
        (_grammi, "άλλαξαν θέση, σχήμα ή όψη"),
        (_anatheorisi, "ιδιότητες αρχείου"),
        (_monades, "μονάδες"),
    ],
)
def test_kathe_diafora_kokkino(tmp_path: Path, allagi: Callable[[Drawing], None], minyma: str) -> None:
    j, dothike = _dxf(tmp_path)
    dwg = readfile(tmp_path / "t.dxf")
    allagi(dwg)
    lathi = elegxos(j, dothike, dwg)
    assert any(minyma in t for t in lathi), lathi


# ---- το DXF απέναντι στο ημερολόγιο, όχι στον εαυτό του --------------------------------------------------------------
def _msp_embado(d: Drawing, layer: str) -> float:
    return sum(float(perioxi(h).area) for h in d.modelspace().query(f"HATCH[layer=='{layer}']"))


def _me(*nea: dict[str, Any], thesi: int = 18) -> dict[str, Any]:
    j = fyllo()
    j["stoixeia"][thesi:thesi] = nea
    return j


@pytest.mark.parametrize("p", [0, None])
def test_gemisma_me_trypa(tmp_path: Path, p: int | None) -> None:
    """Δακτύλιος μέσα σε άλλον είναι τρύπα: το γέμισμα δεν την καλύπτει, και ό,τι είναι πίσω της φαίνεται."""
    exo, mesa, nisi = _orthogonio(100, 100, 40, 40), _orthogonio(110, 110, 20, 20), _orthogonio(118, 118, 4, 4)
    grammi = _poly("A-DETL-PROP", [[[90, 114], [150, 114]]], p=p, kleisto=False)
    j, d = _dxf(tmp_path, _me(grammi, _poly("A-DETL-METL", [exo, mesa, nisi], p=p, fill="#8a9097")))
    assert _msp_embado(d, "A-DETL-METL") == pytest.approx((40 * 40 - 20 * 20 + 4 * 4) * 100)
    mikos = sorted(round(e.dxf.start.distance(e.dxf.end)) for e in d.modelspace().query("LINE[layer=='A-DETL-PROP']"))
    assert mikos == [100, 100, 200, 400]  # αριστερά, δεξιά, μέσα από την τρύπα, και η διακεκομμένη του φύλλου
    assert elegxos(j, d, d) == []


@pytest.mark.parametrize(
    ("thesi", "simasia", "layer", "xroma", "rgb"),
    [
        (7, 2, "A-DETL-FNSH", "#eef2f8", (238, 242, 248)),  # λευκό υλικό, ζωγραφισμένο γαλάζιο
        (6, 1, "A-DETL-INSU", "#f7e39a", (247, 227, 154)),  # κίτρινο υλικό, ζωγραφισμένο πιο ανοιχτό
        (6, 1, "A-DETL-INSU", "#fff", None),  # χρωματιστό υλικό, ζωγραφισμένο λευκό: κανένα γέμισμα
    ],
)
def test_yliko_me_to_xroma_tou_fyllou(
    tmp_path: Path, thesi: int, simasia: int, layer: str, xroma: str, rgb: tuple[int, int, int] | None
) -> None:
    """Η εγγραφή υλικού κρατά το χρώμα του πίνακα· στο DXF μπαίνει αυτό που ζωγράφισε το φύλλο."""
    j = fyllo()
    assert j["stoixeia"][thesi]["s"] == simasia and j["simasies"][simasia]["fill"] != xroma
    j["stoixeia"][thesi]["fill"] = xroma
    j, d = _dxf(tmp_path, j)
    assert [h.rgb for h in d.modelspace().query(f"HATCH[layer=='{layer}']")] == ([rgb] if rgb else [])
    assert elegxos(j, d, d) == []


def test_skorpio_keimeno_mesa_se_leptomereia(tmp_path: Path) -> None:
    """Κείμενο χωρίς παράθυρο μέσα στο κουτί της 1:5: μένει μαζί της, και η λεπτομέρεια δεν φεύγει από το φύλλο."""
    j, d = _dxf(tmp_path, _me(_text("δρόμος", 222, 78), _text("σημείωση του φύλλου", 300, 200)))
    assert not ftiaxe(j, SYMVOLA)[1].exo_apo_to_fyllo
    t = {m.plain_text(): m.dxf.insert.x / 10 for m in d.modelspace().query("MTEXT")}
    # η 1:5 είναι στο μισό μέσα στο κουτί της, που αρχίζει 2 mm πριν από τον τίτλο στο 220
    assert t["δρόμος"] == pytest.approx(218 + (222 - 218) / 2)
    assert t["σημείωση του φύλλου"] == pytest.approx(300)
    assert elegxos(j, d, d) == []


def test_titlos_dipla_sto_viewport_tou_fyllou(tmp_path: Path) -> None:
    """Λεπτομέρεια 1:2 σε φύλλο 1:10: ο τίτλος της απέχει στο model 0,4 mm χαρτιού από ό,τι δείχνει το φύλλο."""
    j = fyllo()
    j["parathyra"][1]["klimaka"] = 2
    j, d = _dxf(tmp_path, j)
    assert elegxos(j, d, d) == []


def test_leptomereia_exo_apo_to_fyllo_grafetai(tmp_path: Path) -> None:
    """Γραμμή του φύλλου που περνά πάνω από τη λεπτομέρεια 1:5 τη διώχνει δεξιά, και αυτό το βλέπει άνθρωπος."""
    grammi = _poly("A-DETL-PROP", [[[200, 70], [300, 70]]], p=None, kleisto=False)
    _, anafora = ftiaxe(_me(grammi), SYMVOLA)
    assert anafora.exo_apo_to_fyllo == ["παράθυρο 1 σε 1:5"]
    assert any("έξω από το πλαίσιο" in t for t in anafora.simeioseis)


def test_elegxos_piani_symages_gemisma(tmp_path: Path) -> None:
    """Και όταν το DXF που δόθηκε έχει το ίδιο λάθος: η σύγκριση είναι με το ημερολόγιο."""
    q = _poly("A-DETL-METL", [_orthogonio(100, 100, 40, 40), _orthogonio(110, 110, 20, 20)], fill="#8a9097")
    j, d = _dxf(tmp_path, _me(q))
    (h,) = d.modelspace().query("HATCH[layer=='A-DETL-METL']")
    del h.paths.paths[1]
    assert any("γέμισμα του DWG δεν φαίνεται στο φύλλο" in t for t in elegxos(j, d, d))


def test_dyo_antithetes_allages_aktinas(tmp_path: Path) -> None:
    kyklos = {"e": "kyklos", "l": "A-DETL-PROP", "r": 3, "pen": 0.25, "col": "#000", "fill": "none", "p": 0, "s": None}
    j, d = _dxf(tmp_path, _me({**kyklos, "x": 120, "y": 120}, {**kyklos, "x": 140, "y": 120}))
    a, b = d.modelspace().query("CIRCLE[layer=='A-DETL-PROP']")
    a.dxf.radius, b.dxf.radius = a.dxf.radius + 4, b.dxf.radius - 4
    assert any("γραμμή του φύλλου λείπει" in t for t in elegxos(j, d, d))


def _me_seires(*alles: tuple[str, float, float, float]) -> dict[str, Any]:
    j = fyllo()
    for t, x, y, rot in alles:
        j["simasies"][3]["arithmoi"].append({"t": t, "x": x, "y": y, "h": 2.5, "rot": rot})
        j["stoixeia"].insert(14, _text(t, x, y, s=3, p=0, rot=rot, anchor="middle", l="A-ANNO-DIMS"))
    return j


def test_seires_diastasis(tmp_path: Path) -> None:
    """Κάτω από τον αριθμό: ίδια διάσταση. Μακριά ή στραμμένο αλλιώς: δικό του κείμενο, στη θέση του."""
    j, d = _dxf(tmp_path, _me_seires(("Φ10/200", 70, 88, 0), ("−1,50", 150, 88, 0), ("κλίση 1:1", 70, 88, -45)))
    (dim,) = d.modelspace().query("DIMENSION")
    assert dim.dxf.text == "<>\\XΦ10/200"
    thesi = {m.plain_text(): (round(m.dxf.insert.x), round(m.dxf.rotation)) for m in d.modelspace().query("MTEXT")}
    assert thesi["−1,50"] == (1500, 0)
    assert thesi["κλίση 1:1"][1] == 45
    assert elegxos(j, d, d) == []


@pytest.mark.parametrize("neo", ["Φ16/100", ""])
def test_deyteri_seira_diastasis_elegxetai(tmp_path: Path, neo: str) -> None:
    j, d = _dxf(tmp_path, _me_seires(("Φ10/200", 70, 88, 0)))
    (dim,) = d.modelspace().query("DIMENSION")
    dim.dxf.text = f"<>\\X{neo}" if neo else ""
    block = dim.get_geometry_block()
    kato = next(m for m in block.query("MTEXT") if m.text == "Φ10/200")
    if neo:
        kato.text = neo
    else:
        block.delete_entity(kato)
    assert any("«Φ10/200»" in t for t in elegxos(j, d, d))


def test_paragrafos_xoris_platos(tmp_path: Path) -> None:
    grammes = (
        "Οι σειρές αυτής της παραγράφου αλλάζουν",
        "μόνες τους όταν στενέψει η στήλη του κειμένου",
        "και εδώ τελειώνει.",
    )
    j, d = _dxf(tmp_path, _me(*(_text(t, 150, 150 + 4 * i, p=0) for i, t in enumerate(grammes))))
    assert elegxos(j, d, d) == []
    mt = next(m for m in d.modelspace().query("MTEXT") if m.text.startswith("Οι σειρές"))
    assert mt.dxf.width > 0
    mt.dxf.width = 0
    assert any("δεν είναι στη θέση τους" in t for t in elegxos(j, d, d))


def test_oti_kryvei_to_fyllo_den_einai_sto_dwg(tmp_path: Path) -> None:
    lefko = _poly("S-ANNO", [_orthogonio(100, 100, 40, 20)], p=None, fill="#fff", pen=0)
    kyklos = {"e": "kyklos", "l": "A-DETL-PROP", "r": 3, "pen": 0.25, "col": "#000", "fill": "none", "p": 0, "s": None}
    j = _me(
        _poly("S-SLAB", [[[90, 110], [150, 110]]], p=None, kleisto=False),
        {**kyklos, "x": 120, "y": 110},
        {**kyklos, "x": 100, "y": 110},
        _text("ΚΡΥΜΜΕΝΟ", 105, 112, p=0),
        lefko,
        _text("Δ7", 118, 112, p=None, l="S-ANNO"),
    )
    d, anafora = ftiaxe(j, SYMVOLA)
    msp = d.modelspace()
    mikos = [round(e.dxf.start.distance(e.dxf.end)) for e in msp.query("LINE[layer=='S-SLAB']")]
    assert mikos == [100, 100]
    assert [round(c.dxf.center.x) for c in msp.query("CIRCLE[layer=='A-DETL-PROP']")] == [1000]
    assert "ΚΡΥΜΜΕΝΟ" not in [m.plain_text() for m in msp.query("MTEXT")]
    assert anafora.misokrymmena == ["κύκλος στο (100, 110) του φύλλου"]  # ο άλλος μισός φαίνεται: το βλέπει άνθρωπος
    assert elegxos(j, d, d) == []


def test_grammi_ston_armo_dyo_sximaton(tmp_path: Path) -> None:
    """Γραμμή ακριβώς εκεί που ακουμπούν δύο επόμενα γεμίσματα: τη σκεπάζουν μαζί, αν και κανένα μόνο του."""
    pano = _poly("A-DETL-METL", [_orthogonio(100.1, 100.1, 40.2, 10.1)], fill="#8a9097", pen=0)
    kato = _poly("A-DETL-METL", [_orthogonio(100.1, 100.1 + 10.1 + 2e-6, 40.2, 9.7)], fill="#b0b0b0", pen=0)
    y = 100.1 + 10.1 + 0.001  # και εκατοστό του χιλιοστού πιο μέσα στο ένα από τα δύο
    j, d = _dxf(tmp_path, _me(_poly("S-SLAB", [[[90, y], [150, y]]], kleisto=False), pano, kato))
    mikos = sorted(round(e.dxf.start.distance(e.dxf.end)) for e in d.modelspace().query("LINE[layer=='S-SLAB']"))
    assert mikos == [97, 101]
    assert elegxos(j, d, d) == []


def test_grammi_piso_apo_kyklo(tmp_path: Path) -> None:
    """Γραμμή που την κόβει λευκός κύκλος φτάνει ως τον κύκλο, και όταν τον αγγίζει λοξά κοντά στην άκρη του."""
    kyklos = {"e": "kyklos", "l": "S-ANNO", "x": 120, "y": 110, "r": 9, "pen": 0.13, "col": "#000", "fill": "#fff"}
    grammi = _poly("S-SLAB", [[[90, 101.2], [150, 101.2]]], kleisto=False)
    j, d = _dxf(tmp_path, _me(grammi, {**kyklos, "p": 0, "s": None}))
    assert len(d.modelspace().query("LINE[layer=='S-SLAB']")) == 2
    assert elegxos(j, d, d) == []


@pytest.mark.parametrize("anapoda", [False, True])
def test_katakoryfi_diastasi_diavazetai_opos_sto_fyllo(tmp_path: Path, anapoda: bool) -> None:
    """Μετρημένη από πάνω προς τα κάτω ή αντίστροφα, ο αριθμός διαβάζεται από κάτω προς τα πάνω."""
    j = fyllo()
    a, b = ([200, 150], [200, 190]) if anapoda else ([200, 190], [200, 150])
    s, off = len(j["simasies"]), -10 if anapoda else 10
    arithmos = {"t": "400", "x": 189, "y": 170, "h": 2.5, "rot": -90}
    j["simasies"].append({**j["simasies"][3], "a": a, "b": b, "off": off, "arithmoi": [arithmos]})
    j["stoixeia"].insert(14, _text("400", 189, 170, s=s, p=0, rot=-90, anchor="middle", l="A-ANNO-DIMS"))
    j, d = _dxf(tmp_path, j)
    (dim,) = (e for e in d.modelspace().query("DIMENSION") if abs(math.sin(math.radians(e.dxf.angle))) > 0.5)
    (mt,) = dim.get_geometry_block().query("MTEXT")
    assert mt.get_rotation() % 360 == pytest.approx(90)
    assert elegxos(j, d, d) == []


def test_grammes_pinaka_stin_akrivi_tous_thesi(tmp_path: Path) -> None:
    """Τα κελιά γίνονται ενιαίες γραμμές χωρίς στρογγύλευση: σε μικρή κλίμακα θα φαινόταν στο DWG."""
    kelia = [_orthogonio(x, 100, 20.1234567, 8) for x in (200, 220.1234567)]
    j, d = _dxf(tmp_path, _me(*(_poly("A-ANNO-SCHD", [r], p=None) for r in kelia)))
    x = {round(e.dxf.start.x, 6) for e in d.modelspace().query("LINE[layer=='A-ANNO-SCHD']")}
    assert x >= {2000.0, 2201.234567, 2402.469134}
    assert elegxos(j, d, d) == []


# ---- πέρασε από CAD; -------------------------------------------------------------------------------------------------
def _seira_proxy(t: str, x: float, y: float, h: float) -> bytes:
    """Μία εντολή UNICODE_TEXT της εικόνας που αποθηκεύει το CAD μαζί με τον οδηγό."""
    b = struct.pack("<12d", x, y, 0, 0, 0, 1, 1, 0, 0, h, 0.82, 0) + (t + "\0").encode("utf-16-le")
    b += b"\0" * (-len(b) % 4)
    return struct.pack("<2i", len(b) + 8, 36) + b


def san_cad(d: Drawing, dx: float = 0.0) -> None:
    """Ό,τι προσθέτει το CAD: η εικόνα κάθε οδηγού, εδώ με τις σειρές της ετικέτας του `fyllo`."""
    seires = [
        _seira_proxy(t, 1100 + dx, y, 25) for t, y in (("Σκυρόδεμα, πάχος", (H - 60) * 10), ("300 mm", (H - 64.5) * 10))
    ]
    for e in d.modelspace().query("MULTILEADER"):
        soma = b"".join(seires)
        e.proxy_graphic = struct.pack("<2i", len(soma) + 8, len(seires)) + soma


def test_etiketa_opos_ti_zografise_to_cad(tmp_path: Path) -> None:
    j, d = _dxf(tmp_path)
    assert any("δεν πέρασε από CAD" in t for t in elegxos(j, d, d, apo_cad=True))
    san_cad(d)
    assert elegxos(j, d, d, apo_cad=True) == []
    san_cad(d, dx=300)  # 30 mm φύλλου πιο δεξιά, στο ίδιο ύψος
    assert any("2 σειρές δεν είναι στη θέση τους στην οθόνη" in t for t in elegxos(j, d, d, apo_cad=True))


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
    (tmp_path / "t.svg").write_text(svg_tou(fyllo()), encoding="utf-8")
    (tmp_path / "allo.svg").write_text("<svg>ΑΛΛΟ ΣΧΕΔΙΟ</svg>", encoding="utf-8")
    i, s, v, svg, dxf = (str(tmp_path / x) for x in ("i.json", "s.json", "v.json", "t.svg", "T-01.dxf"))
    assert main(["fyllo-dxf", i, s, dxf, "--svg", svg, "--symvola", v]) == 0
    assert main(["fyllo-dxf", i, s, dxf, "--svg", svg, "--symvola", v]) == 2  # δεν γράφει πάνω σε υπάρχον
    assert main(["fyllo-dxf", i, s, str(tmp_path / "b.dxf"), "--svg", svg]) == 1  # το σήμα λείπει, το λέει
    assert "sima.png" in capsys.readouterr().out
    allo = tmp_path / "c.dxf"
    assert main(["fyllo-dxf", i, s, str(allo), "--svg", str(tmp_path / "allo.svg"), "--symvola", v]) == 2
    assert not allo.exists()
    assert main(["fyllo-dxf-elegxos", i, dxf, dxf]) == 1  # το ίδιο το DXF δεν πέρασε από CAD
    d = readfile(dxf)
    san_cad(d)
    d.saveas(tmp_path / "cad.dxf")
    assert main(["fyllo-dxf-elegxos", i, dxf, str(tmp_path / "cad.dxf"), "--anafora", str(tmp_path / "a.json")]) == 0
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["lathi"] == []
    d = readfile(dxf)
    _keimeno(d)
    d.saveas(tmp_path / "allo.dxf")
    assert main(["fyllo-dxf-elegxos", i, dxf, str(tmp_path / "allo.dxf")]) == 1
