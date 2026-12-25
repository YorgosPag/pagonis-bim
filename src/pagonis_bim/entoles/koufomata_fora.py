"""Εντολή `koufomata-fora`: φορά ανοίγματος (+Y) και τρόπος λειτουργίας των κουφωμάτων, σε νέο IFC (ΚΙΝ-03, #413)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..koufomata_fora import arxeio_anaforas, efarmose, fortose_rythmiseis

ONOMA = "koufomata-fora"
PERIGRAFI = "κουφώματα: φορά ανοίγματος (+Y) και OperationType / Pset φύλλων, σε νέο IFC (ΚΙΝ-03, #413)"


def _exairesi(s: str) -> tuple[str, str]:
    gid, _, v = s.partition("=")
    if not gid or not v:
        raise argparse.ArgumentTypeError(f"αναμένεται GlobalId=τιμή: {s!r}")
    return gid, v


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.koufomata_fora.json δίπλα)")
    p.add_argument("--rythmiseis", type=Path, help="αρχείο ρυθμίσεων έργου (JSON· κλειδιά όπως τα ορίσματα)")
    p.add_argument("--fora-exoterikon", choices=["mesa", "exo"], help="φορά εξωτερικών κουφωμάτων (προεπ. mesa)")
    p.add_argument(
        "--exairesi",
        type=_exairesi,
        action="append",
        metavar="GID=ΤΙΜΗ",
        help="φορά για ένα κούφωμα: mesa / exo / +y / -y (επαναλαμβάνεται)",
    )
    p.add_argument("--apostasi-xorou", type=float, help="απόσταση (μ.) για την αναζήτηση IfcSpace (προεπ. 0,35)")
    p.add_argument("--anoxi-gonias", type=float, help="ανοχή γωνίας +Y ↔ κάθετος τοίχου σε μοίρες (προεπ. 10)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        r = fortose_rythmiseis(
            a.rythmiseis,
            fora_exoterikon=a.fora_exoterikon,
            exaireseis=dict(a.exairesi) if a.exairesi else None,
            apostasi_xorou=a.apostasi_xorou,
            anoxi_gonias=a.anoxi_gonias,
        )
        ap = efarmose(Path(a.ifc), Path(a.exodos), r, antikatastasi=a.force)
        anafora = arxeio_anaforas(ap.arxeio)
        anafora.write_bytes(ap.periexomeno)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = ap.anafora["synopsi"]
    print(
        f"{ap.arxeio.name}: κουφώματα {s['koufomata']} · γράφτηκαν {s['grafike']} (στροφή {s['strofi']},"
        f" με τρόπο λειτουργίας {s['me_leitourgia']}) · είχαν ήδη {s['yparxei']} · παράκαμψη {s['paraleipsi']}"
        f" · διαφωνίες {s['diafonies']} · εξαιρέσεις που αγνοήθηκαν {s['exaireseis_agnoithikan']}"
        f" · αναφορά {anafora.name}"
    )
    return 0
