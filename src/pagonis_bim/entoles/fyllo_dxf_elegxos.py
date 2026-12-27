"""Εντολή `fyllo-dxf-elegxos`: το DXF που ξαναβγήκε από το DWG απέναντι στο φύλλο (ΣΧΕΔ-02, ADR-0017)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError

from ..fyllo_dxf import diavase, elegxos, synopsi

ONOMA = "fyllo-dxf-elegxos"
PERIGRAFI = "έλεγχος DWG: το DXF που ξαναβγήκε από αυτό έχει ό,τι και το φύλλο, κείμενα, διαστάσεις, κλίμακες (ΣΧΕΔ-02)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("imerologio", help="το ημερολόγιο σχεδίασης του φύλλου (.json)")
    p.add_argument("dothike", help="το DXF που δόθηκε για μετατροπή")
    p.add_argument("dwg_se_dxf", help="το DXF που έβγαλε το CAD από το DWG")
    p.add_argument("--anafora", help="τα νούμερα του ελέγχου (.json)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        j = diavase(Path(a.imerologio))
        dothike, dwg = readfile(a.dothike), readfile(a.dwg_se_dxf)
        lathi = elegxos(j, dothike, dwg, apo_cad=True)
    except (OSError, ValueError, DXFError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = {**synopsi(j, dwg), "lathi": lathi}
    if a.anafora:
        Path(a.anafora).write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for t in lathi:
        print(f"✗ {t}")
    if not lathi:
        print(f"✓ {s['ontotites']} · {s['keimena']} κείμενα · διαστάσεις {', '.join(s['diastaseis'])}")
    return 1 if lathi else 0
