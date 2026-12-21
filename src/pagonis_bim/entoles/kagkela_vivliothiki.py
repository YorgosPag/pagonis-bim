"""Εντολή `kagkela-vivliothiki` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..kagkela.vivliothiki import arxeio_anaforas as kagkela_arxeio_anaforas
from ..kagkela.vivliothiki import pinakas_md as kagkela_pinakas_typon
from ..kagkela.vivliothiki import vivliothiki as kagkela_vivliothiki

ONOMA = "kagkela-vivliothiki"
PERIGRAFI = "βιβλιοθήκη τύπων κάγκελου (IfcRailingType) και ανάθεση τύπου σε νέο IFC (ΚΑΓ-01)"


def trexe(a: argparse.Namespace) -> int:
    if a.lista:
        print(kagkela_pinakas_typon(), end="")
        return 0
    if a.ifc is None or a.exodos is None:
        print("✗ kagkela-vivliothiki: χρειάζονται <μοντέλο.ifc> και <νέο.ifc> (ή --lista)", file=sys.stderr)
        return 2
    anatheseis: dict[str, str] = {}
    for zevgos in a.typos:
        kagkelo, _, kodikos = zevgos.rpartition("=")
        if not kagkelo or not kodikos:
            print(f"✗ kagkela-vivliothiki: «{zevgos}»: γράψε ΚΑΓΚΕΛΟ=ΚΩΔΙΚΟΣ", file=sys.stderr)
            return 2
        anatheseis[kagkelo] = kodikos
    try:
        apotelesma = kagkela_vivliothiki(Path(a.ifc), Path(a.exodos), anatheseis, antikatastasi=a.force)
    except (OSError, ValueError) as e:
        print(f"✗ kagkela-vivliothiki: {e}", file=sys.stderr)
        return 2
    anafora = kagkela_arxeio_anaforas(apotelesma.arxeio)
    anafora.write_bytes(apotelesma.periexomeno)
    d = apotelesma.anafora
    for t in d["typoi"]:
        print(f"{t['kodikos']}: {t['energeia']} ({len(t['allages'])} αλλαγές)")
    for an in d["anatheseis"]:
        print(f"{an['kagkelo']} ({an['globalid']}): {an['apo'] or '—'} → {an['se']}")
    for p in d["proeidopoiiseis"]:
        print(f"⚠ {p}")
    print(f"{apotelesma.arxeio.name}: sha256 {d['exodos']['sha256']} · αναφορά {anafora.name}")
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    kv = sub.add_parser(ONOMA, help=PERIGRAFI)
    kv.add_argument("ifc", nargs="?", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    kv.add_argument("exodos", nargs="?", help="το νέο IFC (+ αναφορά <όνομα>.vivliothiki.json δίπλα)")
    kv.add_argument(
        "--typos",
        action="append",
        default=[],
        metavar="ΚΑΓΚΕΛΟ=ΚΩΔΙΚΟΣ",
        help="ανάθεση τύπου σε IfcRailing (GlobalId ή Name)· επαναλαμβάνεται",
    )
    kv.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    kv.add_argument("--lista", action="store_true", help="τύπωσε τον κατάλογο των τύπων (Markdown) και σταμάτα")
    kv.set_defaults(synartisi=trexe)
