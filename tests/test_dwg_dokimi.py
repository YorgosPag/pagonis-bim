"""ΣΧΕΔ-03: η σύγκριση πριν και μετά από το σενάριο δοκιμής επεξεργασίας. Το σενάριο το μιμείται η `peirakse`."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ezdxf
import pytest
from ezdxf.document import Drawing

from pagonis_bim.cli import main
from pagonis_bim.entoles import dwg_dokimi as m


def sxedio() -> Drawing:
    d = ezdxf.new("R2018", setup=True)
    x = d.modelspace()
    x.add_line((0, 0), (100, 0))
    x.add_line((0, 50), (100, 50))
    p = x.add_lwpolyline([(0, 0), (40, 0), (40, 20), (0, 20)], close=True)
    h = x.add_hatch()
    h.paths.add_polyline_path([(0, 0), (40, 0), (40, 20), (0, 20)], is_closed=True)
    h.associate(h.paths[0], [p])
    x.add_mtext("Σοβάς", dxfattribs={"insert": (5, 5)})
    x.add_linear_dim(base=(0, 70), p1=(0, 50), p2=(100, 50), override={"dimlfac": 1}).render()
    x.add_circle((10, 10), 3)
    return d


def vres(d: Drawing, typos: str) -> Any:
    return next(iter(d.modelspace().query(typos)))


def kinise_grammi(d: Drawing) -> None:
    vres(d, "LINE").translate(*m.KINISI, 0)


def kinise_diagrammisi(d: Drawing) -> None:
    vres(d, "LWPOLYLINE").translate(*m.KINISI, 0)
    h = vres(d, "HATCH")
    h.paths[0].vertices = [(x + m.KINISI[0], y + m.KINISI[1], b) for x, y, b in h.paths[0].vertices]


def allaxe_keimeno(d: Drawing) -> None:
    vres(d, "MTEXT").text = m.KEIMENO


def travikse_diastasi(d: Drawing, keimeno: str = "113") -> None:
    e = vres(d, "DIMENSION")
    e.dxf.defpoint3 = e.dxf.defpoint3 + ezdxf.math.Vec3(m.EPIMIKYNSI, 0)
    e.dxf.actual_measurement = 113.0
    next(t for t in e.get_geometry_block() if t.dxftype() == "MTEXT").text = keimeno


OLA: list[Callable[[Drawing], None]] = [kinise_grammi, kinise_diagrammisi, allaxe_keimeno, travikse_diastasi]


def trexe(tmp_path: Path, allages: list[Callable[[Drawing], None]], log: str | None = "STRETCH") -> tuple[int, Any]:
    prin, meta, anafora, arxeio_log = (tmp_path / n for n in ("prin.dxf", "meta.dxf", "a.json", "log.txt"))
    d = sxedio()
    vres(d, "DIMENSION").dxf.actual_measurement = 100.0
    d.saveas(prin)
    d = ezdxf.readfile(prin)  # type: ignore[attr-defined]
    for f in allages:
        f(d)
    d.saveas(meta)
    orismata = ["dwg-dokimi", str(prin), str(meta), "--anafora", str(anafora)]
    if log:
        arxeio_log.write_text(f"Command:\nPGH-DOKIMI|DIASTASI|2F|{log}\n", encoding="utf-16")
        orismata += ["--log", str(arxeio_log)]
    return main(orismata), json.loads(anafora.read_text(encoding="utf-8"))


def test_ola_allaxan(tmp_path: Path) -> None:
    kodikos, s = trexe(tmp_path, OLA)
    assert (kodikos, s["lathi"]) == (0, [])
    assert s["kinithikan"] == {"LINE": 1, "LWPOLYLINE": 1, "HATCH": 1}
    assert s["diastaseis"] == [{"metra_prin": 100.0, "metra_meta": 113.0, "deixnei_prin": "100", "deixnei_meta": "113"}]
    assert s["alla_poy_allaxan"] == {}


@pytest.mark.parametrize(
    ("leipei", "lathos"),
    [
        (kinise_grammi, "καμία γραμμή"),
        (kinise_diagrammisi, "καμία διαγράμμιση"),
        (allaxe_keimeno, "άλλαξαν 0 κείμενα"),
        (travikse_diastasi, "τραβήχτηκαν 0 διαστάσεις"),
    ],
)
def test_o_ti_den_allaxe_to_leei(tmp_path: Path, leipei: Callable[[Drawing], None], lathos: str) -> None:
    kodikos, s = trexe(tmp_path, [f for f in OLA if f is not leipei])
    assert kodikos == 1
    assert len(s["lathi"]) == 1 and s["lathi"][0].startswith(lathos)


def test_diastasi_poy_grafei_ton_palio_arithmo(tmp_path: Path) -> None:
    kodikos, s = trexe(tmp_path, [*OLA[:3], lambda d: travikse_diastasi(d, "100")])
    assert kodikos == 1 and s["lathi"] == ["η διάσταση τραβήχτηκε, αλλά γράφει ακόμη «100»"]


def test_antikeimeno_poy_xathike_kai_allo_poy_kounithike(tmp_path: Path) -> None:
    def svise(d: Drawing) -> None:
        d.modelspace().delete_entity(vres(d, "CIRCLE"))
        d.modelspace().query("LINE")[1].translate(1, 0, 0)

    kodikos, s = trexe(tmp_path, [*OLA, svise])
    assert kodikos == 1 and s["lathi"] == ["χάθηκαν 1 αντικείμενα και βγήκαν 0 νέα"]
    assert s["alla_poy_allaxan"] == {"LINE": 1}


def test_xoris_stretch_den_perna(tmp_path: Path) -> None:
    kodikos, s = trexe(tmp_path, OLA, "ENTMOD")
    assert kodikos == 1 and "STRETCH" in s["lathi"][0]
    assert trexe(tmp_path, OLA, None)[0] == 0


def test_arxeio_poy_leipei(tmp_path: Path) -> None:
    assert main(["dwg-dokimi", str(tmp_path / "a.dxf"), str(tmp_path / "b.dxf")]) == 2
