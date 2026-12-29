"""Εντολή `koufoma-parametriko`: κλειστά παραμετρικά εξωτερικά κουφώματα με τύπους, σε νέο IFC (ADR-0035)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..koufoma_parametriko import Rythmiseis, arxeio_anaforas, efarmose
from ..koufoma_parametriko.kataskevi import DIAIRESEIS

ONOMA = "koufoma-parametriko"
PERIGRAFI = "εξωτερικά κουφώματα: κλειστά στερεά από διατομές καταλόγου, τύποι και κοινά σχήματα, σε νέο IFC (ADR-0035)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.koufoma_parametriko.json δίπλα)")
    p.add_argument("--seira", default="aluplast_ideal_4000", help="κατάλογος ανοιγόμενων (όνομα ή .json)")
    p.add_argument(
        "--seira-syromenou", help="κατάλογος συρόμενων (όνομα ή .json)· χωρίς αυτό στα συρόμενα αλλάζει μόνο το ρολό"
    )
    p.add_argument(
        "--syromeno-vythisi", type=float, default=0.0, help="πόσο βυθίζεται στο δάπεδο η κάσα των συρόμενων, χιλ."
    )
    p.add_argument(
        "--syromeno-keno-odigou", type=float, default=0.0, help="ελάχιστο κενό κάσας συρόμενου και οδηγού ρολού, χιλ."
    )
    p.add_argument(
        "--syromeno-statero",
        nargs="*",
        default=(),
        metavar="GLOBALID=ΠΛΕΥΡΑ",
        help="ποιο φύλλο μένει σταθερό, όπως φαίνεται από έξω: aristera ή dexia (προεπιλογή: το έξω του μοντέλου)",
    )
    p.add_argument(
        "--syromeno-diairesi",
        default="mesi",
        choices=DIAIRESEIS,
        help="σταθερό και συρόμενο: κολονάκι στη μέση, ή εκεί που τα δύο ορατά τζάμια βγαίνουν ίσα σε πλάτος",
    )
    p.add_argument("--rolo", default="rolo_183x213", help="κατάλογος ρολού (όνομα ή .json)")
    p.add_argument(
        "--fyllaraki",
        default="fyllaraki_alu_37_ax40",
        metavar="ΚΑΤΑΛΟΓΟΣ|modelo",
        help="φυλλαράκι ρολού με πίνακα διαμέτρων (όνομα ή .json)· modelo = μένουν του μοντέλου",
    )
    p.add_argument("--onomata", default="onomata", help="ονόματα κουφωμάτων και μερών στο μοντέλο (όνομα ή .json)")
    p.add_argument("--tzami-pachos", type=float, help="πάχος υαλοπίνακα, χιλ. (προεπιλογή: του καταλόγου)")
    p.add_argument(
        "--tzami-synthesi",
        metavar="4-12-4-12-4",
        help="τζάμια και κενά από έξω, χιλ.· το άθροισμα είναι το πάχος (προεπιλογή: του καταλόγου για το πάχος)",
    )
    p.add_argument("--vathos-koutiou", type=float, help="βάθος κουτιού ρολού, χιλ. (προεπιλογή: του καταλόγου)")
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
            syromeno_vythisi=a.syromeno_vythisi,
            syromeno_keno_odigou=a.syromeno_keno_odigou,
            syromeno_statero=tuple((g, x) for g, _, x in (q.rpartition("=") for q in a.syromeno_statero)),
            syromeno_diairesi=a.syromeno_diairesi,
            rolo=a.rolo,
            fyllaraki=None if a.fyllaraki == "modelo" else a.fyllaraki,
            onomata=a.onomata,
            tzami_pachos=a.tzami_pachos,
            tzami_synthesi=a.tzami_synthesi,
            vathos_koutiou=a.vathos_koutiou,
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
