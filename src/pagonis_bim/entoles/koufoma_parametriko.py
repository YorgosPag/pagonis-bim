"""Εντολή `koufoma-parametriko`: κλειστά παραμετρικά εξωτερικά κουφώματα με τύπους, σε νέο IFC (ADR-0035)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..koufoma_parametriko import Rythmiseis, arxeio_anaforas, efarmose

ONOMA = "koufoma-parametriko"
PERIGRAFI = "εξωτερικά κουφώματα: κλειστά στερεά από διατομές καταλόγου, τύποι και κοινά σχήματα, σε νέο IFC (ADR-0035)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.koufoma_parametriko.json δίπλα)")
    p.add_argument("--seira", default="aluplast_ideal_4000", help="κατάλογος ανοιγόμενων (όνομα ή .json)")
    p.add_argument("--seira-syromenou", default="aluplast_multi_sliding_80", help="κατάλογος συρόμενων (όνομα ή .json)")
    p.add_argument("--rolo", default="rolo_183x213", help="κατάλογος ρολού (όνομα ή .json)")
    p.add_argument("--onomata", default="onomata", help="ονόματα κουφωμάτων και μερών στο μοντέλο (όνομα ή .json)")
    p.add_argument("--tzami-pachos", type=float, help="πάχος υαλοπίνακα ανοιγόμενων, χιλ. (προεπιλογή: του καταλόγου)")
    p.add_argument("--vathos-koutiou", type=float, help="βάθος κουτιού ρολού, χιλ. (προεπιλογή: του καταλόγου)")
    p.add_argument(
        "--syromena-mono-rolo", action="store_true", help="στα συρόμενα αλλάζει μόνο το ρολό, κάσα και φύλλα μένουν"
    )
    p.add_argument(
        "--kourtina-sti-schismi", action="store_true", help="κουρτίνα και οδηγοί πάνε στη σχισμή του κουτιού"
    )
    p.add_argument(
        "--kouti-mesa", nargs="*", default=(), metavar="GLOBALID=ΧΙΛ", help="το κουτί αυτών των κουφωμάτων πιο μέσα"
    )
    p.add_argument("--mono", nargs="*", default=(), metavar="GLOBALID", help="μόνο αυτά τα κουφώματα")
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        r = Rythmiseis(
            seira=a.seira,
            seira_syromenou=a.seira_syromenou,
            rolo=a.rolo,
            onomata=a.onomata,
            tzami_pachos=a.tzami_pachos,
            vathos_koutiou=a.vathos_koutiou,
            syromena_mono_rolo=a.syromena_mono_rolo,
            kourtina_sti_schismi=a.kourtina_sti_schismi,
            kouti_mesa=tuple((g, float(x)) for g, _, x in (q.rpartition("=") for q in a.kouti_mesa)),
            mono=tuple(a.mono),
        )
        ap = efarmose(Path(a.ifc), Path(a.exodos), r, antikatastasi=a.force)
        anafora = arxeio_anaforas(ap.arxeio)
        anafora.write_bytes(ap.periexomeno)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = ap.anafora["synopsi"]
    print(
        f"{ap.arxeio.name}: κουφώματα {s['koufomata']} · παραλείψεις {s['paraleipseis']}"
        f" · τύποι {s['typoi_koufomaton']} · κοινά σχήματα {s['koina_schimata']}"
        f" · τρίγωνα {s['trigona_prin']} → {s['trigona']}"
        f" (στο αρχείο {s['trigona_sto_arxeio']}) · αναφορά {anafora.name}"
    )
    for x in ap.anafora["paraleipseis"]:
        print(f"  παράλειψη {x['GlobalId']}: {x['logos']}")
    return 0
