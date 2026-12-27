"""Εντολή `dwg-dokimi`: το DWG επεξεργάζεται; Σύγκριση πριν και μετά από το σενάριο δοκιμής (ΣΧΕΔ-03, Κ-097)."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from ezdxf.document import Drawing
from ezdxf.entities.boundary_paths import ArcEdge, EllipseEdge, LineEdge, PolylinePath, SplineEdge
from ezdxf.entities.dxfentity import DXFEntity
from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError

ONOMA = "dwg-dokimi"
PERIGRAFI = "έλεγχος ότι ένα DWG επεξεργάζεται: τι άλλαξε το σενάριο δοκιμής, αντικείμενο προς αντικείμενο (ΣΧΕΔ-03)"

# Ό,τι κάνει το dwg_dokimi_epeksergasias_v1.scr. Άλλο σενάριο = άλλο αρχείο, άλλο md5 στη λευκή λίστα.
KINISI, EPIMIKYNSI, KEIMENO = (7.0, 11.0), 13.0, "PGH DOKIMI 123"
ANOXI = 1e-6
Simeia = list[tuple[float, float]]


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("prin", help="το DXF που δόθηκε στο σενάριο δοκιμής")
    p.add_argument("meta", help="το DXF ελέγχου που έβγαλε το σενάριο (RT)")
    p.add_argument("--log", help="το LOG του σεναρίου: λέει αν η διάσταση άλλαξε με STRETCH")
    p.add_argument("--anafora", help="τα νούμερα του ελέγχου (.json)")
    return p


def _simeia_hatch(e: Any) -> Simeia:
    S: Simeia = []
    for path in e.paths:
        if isinstance(path, PolylinePath):
            S += [(x, y) for x, y, _ in path.vertices]
            continue
        for a in path.edges:
            if isinstance(a, LineEdge):
                S += [(a.start.x, a.start.y), (a.end.x, a.end.y)]
            elif isinstance(a, ArcEdge | EllipseEdge):
                S.append((a.center.x, a.center.y))
            elif isinstance(a, SplineEdge):
                S += [(q.x, q.y) for q in a.control_points]
    return S


def simeia(e: DXFEntity) -> Simeia:
    """Τα σημεία που κρατούν το αντικείμενο στη θέση του."""
    t = e.dxftype()
    if t == "LINE":
        P = [e.dxf.start, e.dxf.end]
    elif t == "DIMENSION":
        P = [e.dxf.get(k) for k in ("defpoint", "defpoint2", "defpoint3") if e.dxf.hasattr(k)]
    elif t == "LWPOLYLINE":
        return [(x, y) for x, y, *_ in e.get_points()]  # type: ignore[attr-defined]
    elif t == "HATCH":
        return _simeia_hatch(e)
    else:
        P = [e.dxf.get(k) for k in ("insert", "center") if e.dxf.hasattr(k)]
    return [(p.x, p.y) for p in P]


def _apexei(a: Simeia, b: Simeia, d: tuple[float, float]) -> bool:
    return len(a) == len(b) and all(
        math.dist((p[0] + d[0], p[1] + d[1]), q) <= ANOXI for p, q in zip(a, b, strict=True)
    )


def _deixnei(e: Any) -> str:
    """Ο αριθμός που βλέπει ο χρήστης: το κείμενο μέσα στο block της διάστασης."""
    return " ".join(m.plain_text().strip() for m in (e.get_geometry_block() or ()) if m.dxftype() == "MTEXT")


def _diastasi(a: Any, b: Any) -> dict[str, Any] | None:
    if not (a.dxf.hasattr("defpoint3") and b.dxf.hasattr("defpoint3")):
        return None
    if abs(a.dxf.defpoint3.distance(b.dxf.defpoint3) - EPIMIKYNSI) > ANOXI:
        return None
    return {
        "metra_prin": a.dxf.get("actual_measurement", 0.0),
        "metra_meta": b.dxf.get("actual_measurement", 0.0),
        "deixnei_prin": _deixnei(a),
        "deixnei_meta": _deixnei(b),
    }


def sygkrine(prin: Drawing, meta: Drawing) -> tuple[dict[str, Any], list[str]]:
    """(τι άλλαξε, τι λείπει). Τα αντικείμενα ταιριάζουν με το handle τους, που μένει ίδιο στο DWG."""
    A, B = ({e.dxf.handle: e for e in d.modelspace()} for d in (prin, meta))
    koina = [h for h in A if h in B and A[h].dxftype() == B[h].dxftype()]
    kinithikan: Counter[str] = Counter()
    alla: Counter[str] = Counter()
    keimena, diastaseis = 0, []
    for h in koina:
        a, b = A[h], B[h]
        t, Sa, Sb = a.dxftype(), simeia(a), simeia(b)
        if t == "MTEXT" and b.plain_text() == KEIMENO != a.plain_text():  # type: ignore[attr-defined]
            keimena += 1
        elif t == "DIMENSION" and (d := _diastasi(a, b)):
            diastaseis.append(d)
        elif Sa and _apexei(Sa, Sb, KINISI):
            kinithikan[t] += 1
        elif not _apexei(Sa, Sb, (0.0, 0.0)):
            alla[t] += 1
    s: dict[str, Any] = {
        "antikeimena": len(A),
        "xathikan": sorted(set(A) - set(koina)),
        "nea": sorted(set(B) - set(koina)),
        "kinithikan": dict(kinithikan),
        "keimena": keimena,
        "diastaseis": diastaseis,
        "alla_poy_allaxan": dict(alla),
    }
    lathi = []
    if not kinithikan["LINE"]:
        lathi.append("καμία γραμμή δεν μετακινήθηκε")
    if not kinithikan["HATCH"]:
        lathi.append("καμία διαγράμμιση δεν ακολούθησε το περίγραμμά της")
    if keimena != 1:
        lathi.append(f"άλλαξαν {keimena} κείμενα αντί για 1")
    if len(diastaseis) != 1:
        lathi.append(f"τραβήχτηκαν {len(diastaseis)} διαστάσεις αντί για 1")
    for d in diastaseis:
        if abs(d["metra_prin"] - d["metra_meta"]) <= ANOXI or d["deixnei_prin"] == d["deixnei_meta"]:
            lathi.append(f"η διάσταση τραβήχτηκε, αλλά γράφει ακόμη «{d['deixnei_meta']}»")
    if s["xathikan"] or s["nea"]:
        lathi.append(f"χάθηκαν {len(s['xathikan'])} αντικείμενα και βγήκαν {len(s['nea'])} νέα")
    return s, lathi


def tropos_diastasis(log: Path) -> str:
    """STRETCH ή ENTMOD, όπως το έγραψε το σενάριο. Το accoreconsole γράφει UTF-16."""
    t = log.read_bytes().replace(b"\0", b"").decode("latin-1")
    return next((g.split("|")[3].strip() for g in t.splitlines() if g.startswith("PGH-DOKIMI|DIASTASI|")), "")


def trexe(a: argparse.Namespace) -> int:
    try:
        s, lathi = sygkrine(readfile(a.prin), readfile(a.meta))
        if a.log:
            s["tropos_diastasis"] = tropos_diastasis(Path(a.log))
            if s["tropos_diastasis"] != "STRETCH":
                lathi.append("η διάσταση δεν άλλαξε με STRETCH, όπως θα το έκανε ο χρήστης")
    except (OSError, ValueError, IndexError, DXFError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s["lathi"] = lathi
    if a.anafora:
        Path(a.anafora).write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for t in lathi:
        print(f"✗ {t}")
    print(f"· {s['antikeimena']} αντικείμενα · μετακινήθηκαν {s['kinithikan']} · κείμενα που άλλαξαν {s['keimena']}")
    for d in s["diastaseis"]:
        print(f"· διάσταση: έγραφε «{d['deixnei_prin']}», γράφει «{d['deixnei_meta']}»")
    if s["alla_poy_allaxan"]:
        print(f"· άλλαξαν μαζί με το τράβηγμα: {s['alla_poy_allaxan']}")
    if not lathi:
        print("✓ το DWG επεξεργάζεται")
    return 1 if lathi else 0
