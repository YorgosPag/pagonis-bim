"""Εντολή `fyllo-dxf-paketo`: όλα τα φύλλα ενός πακέτου σε DXF, μόνο όσα άλλαξαν, με λίστα (ΣΧΕΔ-02, ADR-0017)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ..fyllo_dxf.paketo import EIDI, elegxe_dwg, vgale

ONOMA = "fyllo-dxf-paketo"
PERIGRAFI = "όλα τα φύλλα ενός πακέτου σε DXF: μόνο όσα άλλαξαν, με λίστα και έλεγχο του DWG (ΣΧΕΔ-02)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("fakelos", help="ο φάκελος εξόδου: DXF/, IMEROLOGIA/ και lista.json")
    p.add_argument("--paketo", help="φάκελος με τα SVG και το sxedia_index.json")
    p.add_argument("--imerologia", action="append", default=[], help="φάκελος με ημερολόγια· πολλές φορές, με σειρά")
    p.add_argument("--symvola", help="διανυσματικά σύμβολα για τις εικόνες του φύλλου (.json)")
    p.add_argument("--eidi", help=f"ποια είδη του ευρετηρίου, με κόμμα (αλλιώς: {', '.join(EIDI)})")
    p.add_argument("--mono", help="μόνο αυτά τα id, με κόμμα")
    p.add_argument("--ola", action="store_true", help="ξανά όλα, και όσα έχουν ήδη ελεγμένο DWG")
    p.add_argument("--dwg", help="φάκελος με DWG/ και RT/: ελέγχει ό,τι γύρισε από το CAD και το γράφει στη λίστα")
    return p


def trexe(a: argparse.Namespace) -> int:
    fakelos = Path(a.fakelos)
    if bool(a.paketo) == bool(a.dwg):
        print(f"✗ {ONOMA}: δώσε ένα από τα --paketo και --dwg", file=sys.stderr)
        return 2
    try:
        if a.dwg:
            n, exo = elegxe_dwg(fakelos, Path(a.dwg), _pes)
            print(f"πέρασαν {n} DWG, έξω {len(exo)}")
            return 1 if exo else 0
        symvola = json.loads(Path(a.symvola).read_text(encoding="utf-8")) if a.symvola else {}
        mono = set(a.mono.split(",")) if a.mono else None
        eidi = _me_komma(a.eidi) if a.eidi is not None else None
        nea, exo = vgale(Path(a.paketo), fakelos, [Path(f) for f in a.imerologia], symvola, eidi, _pes, mono, a.ola)
    except (OSError, ValueError, KeyError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(f"βγήκαν {len(nea)} DXF, έξω {len(exo)}")
    return 1 if exo else 0


def _pes(t: str) -> None:
    print(t, flush=True)


def _me_komma(t: str) -> list[str]:
    return [q.strip() for q in t.split(",") if q.strip()]
