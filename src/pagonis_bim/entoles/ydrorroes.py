"""Εντολή `ydrorroes` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..ydrorroes import diorthosi as ydrorroes_diorthosi

ONOMA = "ydrorroes"
PERIGRAFI = "υδρορροές: γωνίες, μούφες, θύρες, διέλευση πλάκας, κλίση σε νέο IFC (ΔΙΚ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = ydrorroes_diorthosi(Path(a.ifc), Path(a.exodos), klisi=a.klisi, perithorio=a.perithorio)
    except (OSError, ValueError) as e:
        print(f"✗ ydrorroes: {e}", file=sys.stderr)
        return 2
    anafora = apotelesma.arxeio.with_name(apotelesma.arxeio.name + ".ydrorroes.json")
    anafora.write_bytes(apotelesma.periexomeno)
    s = apotelesma.anafora["synolo"]
    print(
        f"{apotelesma.arxeio.name}: αλυσίδες {s['alysides']} · γωνίες {s['gonies']} · ανοίγματα {s['anoigmata']} · "
        f"νέα κομμάτια {s['nea_tmimata']} · θύρες {s['thyres']} · συνδέσεις {s['syndeseis']} · "
        f"σχάρες χωρίς σύνδεση {len(s['sxares_asyndetes'])} · παρακάμφθηκαν {s['parakampsi']} · αναφορά {anafora.name}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    yd = sub.add_parser(ONOMA, help=PERIGRAFI)
    yd.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    yd.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.ydrorroes.json δίπλα)")
    yd.add_argument(
        "--klisi", type=float, default=0.02, help="ελάχιστη κλίση οριζοντίων (προεπιλογή 0.02 = 2 %%, Κ-105)"
    )
    yd.add_argument("--perithorio", type=float, default=0.01, help="άνοιγμα πλάκας = διατομή + περιθώριο (μ)")
    yd.set_defaults(synartisi=trexe)
