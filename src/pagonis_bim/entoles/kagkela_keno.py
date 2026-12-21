"""Εντολή `kagkela-keno` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..kagkela.diorthosi import KENO_STOXOS_M
from ..kagkela.diorthosi import arxeio_anaforas as kagkela_keno_anafora
from ..kagkela.diorthosi import diorthosi as kagkela_diorthosi

ONOMA = "kagkela-keno"
PERIGRAFI = "κάτω ράβδος κάγκελου με κενό 2–3 εκ. από την ποδιά, σε νέο IFC (ΚΑΓ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = kagkela_diorthosi(Path(a.ifc), Path(a.exodos), a.keno, antikatastasi=a.force)
    except (OSError, ValueError) as e:
        print(f"✗ kagkela-keno: {e}", file=sys.stderr)
        return 2
    anafora = kagkela_keno_anafora(apotelesma.arxeio)
    anafora.write_bytes(apotelesma.periexomeno)
    d = apotelesma.anafora
    for g in d["kagkela"]:
        if g["energeia"] in ("diorthothike", "gonia"):
            print(
                f"{g['global_id']} {g['onoma']}: κενό {g['keno_prin_m']} → {g['keno_meta_m']} μ. · "
                f"Δz {g['dz_m']} · μέρη {len(g['meri'])}"
            )
    s = d["synopsi"]
    print(
        f"{apotelesma.arxeio.name}: κάγκελα {s['kagkela']} · διορθώθηκαν {s['diorthothikan']} · εντός {s['entos']} · "
        f"φάλτσες γωνίες {s['gonies']} · παράκαμψη {s['paraleipsi']} · αναφορά {anafora.name}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    kk = sub.add_parser(ONOMA, help=PERIGRAFI)
    kk.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    kk.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.kagkela_keno.json δίπλα)")
    kk.add_argument("--keno", type=float, default=KENO_STOXOS_M, help="καθαρό κενό σε μέτρα (0.02–0.10)")
    kk.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    kk.set_defaults(synartisi=trexe)
