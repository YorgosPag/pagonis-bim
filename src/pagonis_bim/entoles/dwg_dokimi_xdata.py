"""Εντολή `dwg-dokimi-xdata`: μένουν τα κρυφά στοιχεία μετά από COPY, MOVE, WBLOCK και EXPLODE; (ΡΟΗ-3D-02, Κ-097)."""

from __future__ import annotations

import argparse
import json
import math
import sys
from itertools import pairwise
from pathlib import Path
from typing import Any

from ezdxf.document import Drawing
from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError

ONOMA = "dwg-dokimi-xdata"
PERIGRAFI = "τι παθαίνουν τα κρυφά στοιχεία (XDATA) μετά από COPY, MOVE, WBLOCK και EXPLODE στο AutoCAD (ΡΟΗ-3D-02)"
# Ό,τι κάνει το dwg_dokimi_xdata_v2.scr. Άλλο σενάριο = άλλο αρχείο, άλλο md5 στη λευκή λίστα.
PRAKSEIS = ("COPY", "MOVE", "EXPLODE", "WBLOCK", "WBLOCK_EXPLODE")
Xdata = dict[str, list[tuple[int, Any]]]


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("prin", help="το DXF που δόθηκε στο σενάριο δοκιμής")
    p.add_argument("meta", help="το DXF ελέγχου που έβγαλε το σενάριο (RT)")
    p.add_argument("log", help="το LOG του σεναρίου: ποιο αντικείμενο βγήκε από ποια πράξη")
    p.add_argument("--anafora", help="τα νούμερα της δοκιμής (.json)")
    return p


def xdata(e: Any) -> Xdata:
    """Τα κρυφά στοιχεία ανά εφαρμογή, εκτός από του ίδιου του AutoCAD."""
    d = e.xdata.data if e is not None and e.xdata is not None else {}
    return {k: [(t.code, t.value) for t in v if t.code != 1001] for k, v in d.items() if k.upper() != "ACAD"}


def _idia(a: Xdata, b: Xdata) -> bool:
    return a.keys() == b.keys() and all(
        len(a[k]) == len(b[k])
        and all(
            c == f and (math.isclose(x, y, abs_tol=1e-9) if isinstance(x, float) else x == y)
            for (c, x), (f, y) in zip(a[k], b[k], strict=True)
        )
        for k in a
    )


def kodikos(d: Xdata) -> str | None:
    """Ο GlobalId, όπου κι αν είναι γραμμένος ως ζεύγος όνομα / τιμή."""
    return next((str(b) for t in d.values() for (_, a), (_, b) in pairwise(t) if a == "GlobalId"), None)


def _grammes(log: Path, ti: str) -> list[list[str]]:
    """Οι γραμμές `PGH-<ti>|…` του σεναρίου. Το accoreconsole γράφει UTF-16."""
    t = log.read_bytes().replace(b"\0", b"").decode("latin-1")
    return [x.strip().split("|")[1:] for x in t.splitlines() if x.startswith(f"PGH-{ti}|")]


def diavase_log(log: Path) -> list[tuple[str, str, str]]:
    """(πράξη, handle αρχικού, handle νέου)."""
    return [(x[0], x[1], x[2]) for x in _grammes(log, "XDATA") if len(x) == 3]


def stamatise(log: Path) -> list[str]:
    """Πού σταμάτησε το σενάριο και τι δεν χώρεσε στο όριό του."""
    r = [f"το σενάριο σταμάτησε στο βήμα {x[0]}: {'|'.join(x[1:])}" for x in _grammes(log, "STOP")]
    return r + [f"{x[0]}: μετρήθηκαν μόνο τα πρώτα {x[-1]}" for x in _grammes(log, "ORIO")]


def sygkrine(prin: Drawing, meta: Drawing, grammes: list[tuple[str, str, str]]) -> tuple[dict[str, Any], list[str]]:
    """(τι έμεινε και τι χάθηκε ανά πράξη, τι δεν μετρήθηκε). Χαμένο XDATA είναι απάντηση, όχι σφάλμα της δοκιμής."""
    arxika = [e for e in prin.modelspace() if xdata(e)]
    allagmena = [h for e in arxika if not _idia(xdata(e), xdata(meta.entitydb.get(h := str(e.dxf.handle))))]
    kodikoi = {kodikos(xdata(e)) for e in arxika} - {None}
    prakseis: list[dict[str, Any]] = []
    for praksi, h0, h1 in grammes:
        neo, palio = meta.entitydb.get(h1), meta.entitydb.get(h0)
        if neo is None:
            prakseis.append({"praksi": praksi, "typos": None, "xdata": "λείπει το αντικείμενο", "kodikos": False})
            continue
        t, x = neo.dxftype(), xdata(neo)
        if palio is None:  # WBLOCK: το αρχικό βρίσκεται από τον κωδικό και τον τύπο
            palio = next((e for e in arxika if e.dxftype() == t and kodikos(xdata(e)) == kodikos(x)), None)
        k = "χάθηκαν" if not x else "ίδια" if palio is not None and _idia(xdata(palio), x) else "διαφέρουν"
        prakseis.append({"praksi": praksi, "typos": t, "xdata": k, "kodikos": kodikos(x) in kodikoi})
    lathi = [f"δεν μετρήθηκε: {p}" for p in PRAKSEIS if p not in {g[0] for g in grammes}]
    lathi += [f"{p['praksi']}: {p['xdata']}" for p in prakseis if p["typos"] is None]
    if not arxika:
        lathi.append("το αρχικό DXF δεν έχει κρυφά στοιχεία")
    if allagmena:
        lathi.append(f"{len(allagmena)} από {len(arxika)} αντικείμενα άλλαξαν στοιχεία μόνο με άνοιγμα και εξαγωγή")
    return {"arxika": len(arxika), "allaxan_xoris_praksi": allagmena, "prakseis": prakseis}, lathi


def trexe(a: argparse.Namespace) -> int:
    try:
        s, lathi = sygkrine(readfile(a.prin), readfile(a.meta), diavase_log(Path(a.log)))
        lathi = [*stamatise(Path(a.log)), *lathi]
        if a.anafora:
            Path(a.anafora).write_text(
                json.dumps({**s, "lathi": lathi}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
            )
    except (OSError, ValueError, DXFError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(f"· {s['arxika']} αντικείμενα με κρυφά στοιχεία, {len(s['allaxan_xoris_praksi'])} άλλαξαν χωρίς πράξη")
    for p in s["prakseis"]:
        print(
            f"· {p['praksi']} {p['typos']}: κρυφά στοιχεία {p['xdata']}, GlobalId {'μένει' if p['kodikos'] else 'όχι'}"
        )
    for t in lathi:
        print(f"✗ {t}")
    return 1 if lathi else 0
