"""Εντολή `fyllo-dxf`: φύλλο λεπτομερειών σε DXF R2018 από το ημερολόγιο σχεδίασής του (ΣΧΕΔ-02, ADR-0017)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import ParseError

from ..fyllo_dxf import diavase, elegxos, ftiaxe, idiotites, synopsi
from ..fyllo_dxf.pigi import tairiase

ONOMA = "fyllo-dxf"
PERIGRAFI = "φύλλο λεπτομερειών σε DXF: όλο στο model space, 1:1 σε mm, σε οντότητες που αλλάζουν (ΣΧΕΔ-02)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("imerologio", help="το ημερολόγιο σχεδίασης του φύλλου (.json)")
    p.add_argument(
        "stoixeia", help="κωδικός, αναθεώρηση και μοντέλα του φύλλου (.json, όπως στο ευρετήριο των σχεδίων)"
    )
    p.add_argument("exodos", help="το νέο DXF (δεν γράφει πάνω σε υπάρχον)")
    p.add_argument("--svg", required=True, help="το SVG που γράφτηκε μαζί: το αποτύπωμά του μπαίνει στις ιδιότητες")
    p.add_argument("--symvola", help="διανυσματικά σύμβολα για τις εικόνες του φύλλου (.json)")
    return p


def trexe(a: argparse.Namespace) -> int:
    exodos = Path(a.exodos)
    try:
        if exodos.exists():
            raise ValueError(f"υπάρχει ήδη: {exodos}")
        svg = Path(a.svg).read_bytes()
        j, diafores = tairiase(diavase(Path(a.imerologio)), svg.decode("utf-8"))
        if diafores:
            raise ValueError(f"το ημερολόγιο δεν είναι αυτού του SVG: {'; '.join(diafores[:3])}")
        stoixeia = json.loads(Path(a.stoixeia).read_text(encoding="utf-8"))
        symvola = json.loads(Path(a.symvola).read_text(encoding="utf-8")) if a.symvola else {}
        j["kodikos"] = stoixeia["kodikos"]
        d, anafora = ftiaxe(j, symvola, idiotites(stoixeia, svg))
        audit = d.audit()
        if audit.errors or audit.fixes:
            raise ValueError(f"άκυρο DXF: {[e.message for e in [*audit.errors, *audit.fixes]][:5]}")
        # εικόνα που λείπει λέγεται πιο κάτω, ως σημείωση
        lathi = [t for t in elegxos(j, d, d) if not (anafora.eikones_pou_leipoun and t.startswith("εικόνα "))]
        if lathi:
            raise ValueError(f"το DXF δεν είναι όπως το φύλλο: {'; '.join(lathi[:3])}")
    except (OSError, ValueError, KeyError, ParseError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    d.saveas(exodos)
    s = synopsi(j, d)
    print(f"{exodos.name}: {s['stoixeia_fyllou']} στοιχεία φύλλου → {s['ontotites']}")
    for t in anafora.simeioseis:
        print(f"⚠ {t}")
    return 1 if anafora.simeioseis else 0
