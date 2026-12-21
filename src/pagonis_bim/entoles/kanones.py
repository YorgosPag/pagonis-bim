"""Εντολή `kanones` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ONOMA = "kanones"
PERIGRAFI = "διασταύρωση μητρώου / NK_PLAN / json (BLD-04)"
SNAPSHOT_PROEPILOGI = Path(__file__).resolve().parents[3] / "vendor" / "c4d_snapshot"


def trexe(a: argparse.Namespace) -> int:
    from ..kanones import anafora as an
    from ..kanones.pigi import fortose
    from ..kanones.sxhma import epikyrosi_fakelou

    try:
        pigi = fortose(Path(a.pigi))
        d = an.dedomena(pigi)
        d["sxhma"] = epikyrosi_fakelou(Path(a.pigi))  # JSON Schema (BLD-07): ευρήματα ανά αρχείο
    except (OSError, ValueError, SyntaxError) as e:  # λείπει / δεν διαβάζεται / άκυρο JSON ή Python
        print(f"✗ κανόνες: {e}", file=sys.stderr)
        return 2
    if a.json:
        Path(a.json).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.md:
        Path(a.md).write_text(an.markdown(pigi, datetime.now().strftime("%d/%m/%Y")), encoding="utf-8")
    sxhma = {k: len(v) for k, v in d["sxhma"].items()}
    print(f"κανόνες: {d['plithos']} · ευρήματα: {d['ana_kategoria'] or 'κανένα'} · σχήμα: {sxhma}")
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    k = sub.add_parser(ONOMA, help=PERIGRAFI)
    k.add_argument("--pigi", default=str(SNAPSHOT_PROEPILOGI), help="φάκελος με το αντίγραφο των τριών αρχείων")
    k.add_argument("--md", help="αναφορά markdown")
    k.add_argument("--json", help="αναφορά JSON")
    k.set_defaults(synartisi=trexe)
