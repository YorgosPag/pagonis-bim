"""Εντολή `fyllo-dxf`: φύλλο λεπτομερειών σε DXF R2018 από το ημερολόγιο σχεδίασής του (ΣΧΕΔ-02, ADR-0016)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ..fyllo_dxf import diavase, ftiaxe, idiotites, synopsi

ONOMA = "fyllo-dxf"
PERIGRAFI = "φύλλο λεπτομερειών σε DXF από το ημερολόγιο σχεδίασης: 1:1 στο model space, layout με viewports (ΣΧΕΔ-02)"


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
        j = diavase(Path(a.imerologio))
        stoixeia = json.loads(Path(a.stoixeia).read_text(encoding="utf-8"))
        symvola = json.loads(Path(a.symvola).read_text(encoding="utf-8")) if a.symvola else {}
        j["kodikos"] = stoixeia["kodikos"]
        d, anafora = ftiaxe(j, symvola, idiotites(stoixeia, Path(a.svg).read_bytes()))
        audit = d.audit()
        if audit.errors or audit.fixes:
            raise ValueError(f"άκυρο DXF: {[e.message for e in [*audit.errors, *audit.fixes]][:5]}")
    except (OSError, ValueError, KeyError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    d.saveas(exodos)
    s = synopsi(j, d)
    print(f"{exodos.name}: {s['stoixeia_fyllou']} στοιχεία φύλλου → {s['ontotites']}")
    for t in anafora.diastaseis_xoris_metrisi:
        print(f"⚠ διάσταση με κείμενο που δεν είναι η απόστασή της: {t}")
    for t in anafora.eikones_pou_leipoun:
        print(f"⚠ εικόνα χωρίς διανυσματικό σύμβολο, λείπει από το DXF: {t}")
    return 1 if anafora.diastaseis_xoris_metrisi or anafora.eikones_pou_leipoun else 0
