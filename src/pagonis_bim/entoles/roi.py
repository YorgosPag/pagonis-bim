"""Εντολή `roi` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from ..roi import Plaisio, grapse_anafora, trexe_roi
from ..roi.ektelestis import ONOMA_ERGOU
from ..roi.stadia_dokimis import SEIRA, stadia_dokimis

ONOMA = "roi"
PERIGRAFI = "ροή Κ-094 Φ1: εξαγωγή → έλεγχοι → σύγκριση → πρόχειρο σελίδας"
RIZA_PROEPILOGI = Path(r"C:\PAGONIS_BIM")


def trexe(a: argparse.Namespace) -> int:
    if not ONOMA_ERGOU.match(a.ergo):
        print(f"✗ όνομα έργου «{a.ergo}»: μόνο κεφαλαία λατινικά, ψηφία, _", file=sys.stderr)
        return 2
    if not a.dokimi:
        print(
            "✗ μόνο --dokimi προς το παρόν: τα πραγματικά στάδια συνδέονται μετά τον πιλότο (νέο εισιτήριο)",
            file=sys.stderr,
        )
        return 2
    fakelos_ergou = Path(a.riza) / a.ergo
    if not fakelos_ergou.is_dir():
        print(f"✗ δεν υπάρχει ο φάκελος του έργου: {fakelos_ergou}", file=sys.stderr)
        return 2
    sfragida = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    logs = fakelos_ergou / "LOGS"
    plaisio = Plaisio(a.ergo, fakelos_ergou, logs / f"roi_{a.ergo}_{sfragida}", dokimi=True)
    anafora = trexe_roi(stadia_dokimis(a.apotyxia_se), plaisio)
    p_json, p_md = grapse_anafora(anafora, logs, sfragida)
    print(
        f"{'✓' if anafora['katastasi'] == 'ok' else '✗'} ροή {a.ergo} (δοκιμή): {anafora['katastasi']}, "
        f"δημοσιεύτηκε: {'ναι' if anafora['dimosieythike'] else 'ΟΧΙ'}\n  {p_json}\n  {p_md}"
    )
    return 0 if anafora["katastasi"] == "ok" else 1


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    r = sub.add_parser(ONOMA, help=PERIGRAFI)
    r.add_argument("--ergo", required=True, help="π.χ. KOLEVO")
    r.add_argument("--dokimi", action="store_true", help="με ψεύτικα στάδια (το μόνο διαθέσιμο ως τον πιλότο)")
    r.add_argument("--riza", default=str(RIZA_PROEPILOGI), help=r"φάκελος έργων (προεπιλογή C:\PAGONIS_BIM)")
    r.add_argument("--apotyxia-se", choices=SEIRA, help="δοκιμή: το στάδιο αυτό αποτυγχάνει")
    r.set_defaults(synartisi=trexe)
