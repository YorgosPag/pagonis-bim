"""ΡΟΗ-3D-02: μέτρηση των XDATA μετά το σενάριο δοκιμής. Το AutoCAD το μιμείται η `peirakse` (φανταστικά δεδομένα)."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest
from ezdxf.filemanagement import new, readfile

from autolisp_mimos import Atermono, Mimos, Sym, diavase
from pagonis_bim.cli import main
from pagonis_bim.entoles import dwg_dokimi_xdata as m

RIZA = Path(__file__).resolve().parents[1]
SENARIO = RIZA / "tools" / "senaria_dwg" / "dwg_dokimi_xdata_v2.scr"
APP = "PAGONIS_IFC"


def sxedio(p: Path) -> Path:
    d = new("R2018")
    d.appids.new(APP)
    x = d.modelspace()
    b = d.blocks.new("Πλάκα")
    b.add_lwpolyline([(0, 0), (1, 0), (1, 1)], close=True).set_xdata(APP, [(1000, "GlobalId"), (1000, "g1")])
    o: list[Any] = [x.add_lwpolyline([(0, 0), (4, 0), (4, 1)], close=True), x.add_blockref("Πλάκα", (0, 0))]
    plegma = x.add_mesh()
    with plegma.edit_data() as q:  # άδειο πλέγμα δεν γράφεται στο αρχείο
        q.vertices, q.faces = [(0, 0, 0), (1, 0, 0), (0, 1, 1)], [(0, 1, 2)]
    for i, e in enumerate([*o, plegma]):
        e.set_xdata(APP, [(1000, "GlobalId"), (1000, f"g{i}"), (1000, "Height"), (1040, 2.85)])
    x.add_line((0, 0), (1, 1))
    d.saveas(p)
    return p


def peirakse(prin: Path, meta: Path, log: Path, xanei: str = "") -> None:
    """Ό,τι θα άφηνε το σενάριο. `xanei`: πράξη που χάνει τα κρυφά στοιχεία."""
    d = readfile(prin)
    x = d.modelspace()
    o: list[Any] = [e for e in x if e.has_xdata(APP)]
    g = ["Command: κάτι άσχετο"]
    for praksi in ("COPY", "MOVE", "WBLOCK", "WBLOCK_EXPLODE"):
        for e in o:
            n = e.copy()
            x.add_entity(n)
            if praksi == xanei:
                n.discard_xdata(APP)
            g.append(f"PGH-XDATA|{praksi}|{'-' if 'WBLOCK' in praksi else e.dxf.handle}|{n.dxf.handle}")
    for k in o[1].explode():
        g.append(f"PGH-XDATA|EXPLODE|{o[0].dxf.handle}|{k.dxf.handle}")
    d.saveas(meta)
    log.write_bytes("\r\n".join(g).encode("utf-16"))


def test_menoun_i_xanontai(tmp_path: Path) -> None:
    prin, rt, log = sxedio(tmp_path / "a.dxf"), tmp_path / "rt.dxf", tmp_path / "log.txt"
    peirakse(prin, rt, log, xanei="WBLOCK")
    s, _ = m.sygkrine(readfile(prin), readfile(rt), m.diavase_log(log))
    r = {(p["praksi"], p["typos"]): (p["xdata"], p["kodikos"]) for p in s["prakseis"]}
    for t in ("LWPOLYLINE", "INSERT", "MESH"):
        assert r["COPY", t] == r["MOVE", t] == r["WBLOCK_EXPLODE", t] == ("ίδια", True)
        assert r["WBLOCK", t] == ("χάθηκαν", False)
    assert r["EXPLODE", "LWPOLYLINE"] == ("διαφέρουν", True)  # το κομμάτι κρατά μόνο την ταυτότητά του
    # εδώ έσπασε το ίδιο το αρχικό block: φαίνεται ως αλλαγή χωρίς πράξη
    assert len(s["allaxan_xoris_praksi"]) == 1 and s["arxika"] == 3


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    prin, log, an = sxedio(tmp_path / "a.dxf"), tmp_path / "log.txt", tmp_path / "an.json"
    h = next(iter(readfile(prin).modelspace())).dxf.handle
    log.write_text("\n".join(f"PGH-XDATA|{p}|{h}|{h}" for p in m.PRAKSEIS), encoding="utf-8")
    assert main([m.ONOMA, str(prin), str(prin), str(log), "--anafora", str(an)]) == 0
    assert json.loads(an.read_text(encoding="utf-8"))["arxika"] == 3
    log.write_text(f"PGH-XDATA|COPY|{h}|FFFF", encoding="utf-8")
    assert main([m.ONOMA, str(prin), str(prin), str(log)]) == 1
    assert "δεν μετρήθηκε: WBLOCK" in capsys.readouterr().out
    assert main([m.ONOMA, str(tmp_path / "x.dxf"), str(prin), str(log)]) == 2


MEGISTO_REPEAT = 200


def _fylla(x: Any) -> list[Any]:
    return [x, *(y for e in x for y in _fylla(e))] if isinstance(x, list) else [x]


def aoristoi_vroxoi(t: str) -> list[str]:
    """Ό,τι μπορεί να μην τελειώσει: while, repeat χωρίς σταθερό αριθμό, συνάρτηση που καλεί τον εαυτό της."""
    r = []
    kaloun: dict[str, set[str]] = {}
    for d in diavase("\n".join(g for g in t.splitlines() if g.startswith("("))):
        ola = _fylla(d)
        if any(isinstance(x, Sym) and x in ("while", "vlax-for", "command-s") for x in ola):
            r.append("while")
        for x in ola:
            if isinstance(x, list) and x and x[0] == "repeat" and not (type(x[1]) is int and x[1] <= MEGISTO_REPEAT):
                r.append("repeat")
        if d[0] == "defun":
            kaloun[d[1]] = {str(x) for x in _fylla(d[3:]) if isinstance(x, Sym)}
    for f in kaloun:
        eidame: set[str] = set()
        akri = set(kaloun[f])
        while akri - eidame:
            eidame |= (nea := akri - eidame)
            akri |= {y for q in nea for y in kaloun.get(q, set())}
        if f in akri:
            r.append(f"αναδρομή {f}")
    return r


@pytest.mark.parametrize("p", sorted(SENARIO.parent.glob("*.scr")), ids=lambda p: p.name)
def test_kanena_senario_me_vroxo_xoris_orio(p: Path) -> None:
    assert aoristoi_vroxoi(p.read_text(encoding="ascii")) == []


@pytest.mark.parametrize(
    "t",
    [
        '(defun telos () (while (> (getvar "CMDACTIVE") 0) (command "")))',  # αυτό κόλλησε στο v1
        "(repeat n (command))",
        "(repeat 100000 (command))",
        "(defun a () (b))\n(defun b () (if x (a)))",
    ],
)
def test_vroxos_xoris_orio_aporriptetai(t: str) -> None:
    assert aoristoi_vroxoi(t)


def test_o_mimitis_vriskei_to_lathos_tou_v1() -> None:
    with pytest.raises(Atermono):
        Mimos().trexe('(while (> (getvar "CMDACTIVE") 0) (command ""))'.replace("(> ", "(/= "))


VIMATA = ["EPILOGI", "COPY", "MOVE", "EXPLODE", "WBLOCK_INSERT", "WBLOCK", "WBLOCK_EXPLODE", "TELOS"]


def _grammes(log: str, ti: str) -> list[str]:
    return re.findall(rf"^PGH-{ti}\|([^|\n]+)", log, re.MULTILINE)


@pytest.mark.parametrize("enter", [0, 1, 4])
def test_senario_ston_mimiti(enter: int) -> None:
    a = Mimos(enter=enter)
    log = a.trexe(SENARIO.read_text(encoding="ascii"))
    assert _grammes(log, "VIMA") == _grammes(log, "OK") == VIMATA
    assert "PGH-STOP" not in log and "; error" not in log and "Command: _.SAVEAS" in log
    assert set(_grammes(log, "XDATA")) == set(m.PRAKSEIS) and not a.arxeia


@pytest.mark.parametrize("kleinei", [True, False])
@pytest.mark.parametrize(
    ("lathos", "vima"),
    [
        ({"kolla": "COPY"}, "COPY"),
        ({"kolla": "MOVE"}, "MOVE"),
        ({"xanei": "COPY"}, "COPY"),
        ({"xanei": "WBLOCK"}, "WBLOCK_INSERT"),
        ({"kolla": "INSERT"}, "WBLOCK_INSERT"),
    ],
)
def test_apotyxia_stamata_kai_leei_pou(lathos: dict[str, Any], vima: str, kleinei: bool) -> None:
    a = Mimos(kleinei=kleinei, **lathos)
    log = a.trexe(SENARIO.read_text(encoding="ascii"))
    assert _grammes(log, "STOP") == [vima] and _grammes(log, "VIMA")[-1] == vima  # κανένα βήμα μετά
    assert a.entoles[-2:] == [[], ["_.QUIT", "_Y"]] and len(log) < 5000 and not a.arxeia
    assert ("Command: _.SAVEAS" in log) is not kleinei


def test_entoli_leei_pou_stamatise(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    prin, log = sxedio(tmp_path / "a.dxf"), tmp_path / "log.txt"
    log.write_text("PGH-VIMA|COPY\nPGH-STOP|COPY|anoixti entoli, CMDACTIVE 5\nPGH-ORIO|EXPLODE|200\n", encoding="utf-8")
    assert main([m.ONOMA, str(prin), str(prin), str(log)]) == 1
    t = capsys.readouterr().out
    assert "✗ το σενάριο σταμάτησε στο βήμα COPY: anoixti entoli, CMDACTIVE 5" in t
    assert "✗ EXPLODE: μετρήθηκαν μόνο τα πρώτα 200" in t


def test_to_senario_einai_ayto_tis_leykis_listas() -> None:
    b = SENARIO.read_bytes()
    lista = json.loads((RIZA / "tools" / "aitimata_dwg_senaria.json").read_text(encoding="utf-8"))["senaria"]
    assert (SENARIO.name, hashlib.md5(b).hexdigest()) in {(x["onoma"], x["md5"]) for x in lista}
    t = b.decode("ascii")
    assert "\r" not in t and "setvar" not in t.lower() and max(map(len, t.splitlines())) <= 255
    assert all(g.count("(") == g.count(")") for g in t.splitlines())  # ανοιχτή παρένθεση: το accoreconsole περιμένει
    assert not any(g != g.rstrip() or not g for g in t.splitlines())  # κενό ή άδεια γραμμή = Enter
    assert all(f'"{p}"' in t for p in m.PRAKSEIS)
    assert "dwg_dokimi_xdata_v1.scr" not in {x["onoma"] for x in lista}
