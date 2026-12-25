"""Εντολή `porta-parametriki`: παραμετρική εσωτερική πόρτα κατασκευαστή σε νέο IFC (ΠΟΡΤΑ-ΠΑΡ-01, #510)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..porta_parametriki import arxeio_anaforas, efarmose, fortose_rythmiseis

ONOMA = "porta-parametriki"
PERIGRAFI = (
    "εσωτερικές πόρτες: IfcDoorType κατασκευαστή, κάσα / περβάζια / μεντεσέδες / φύλλο / πόμολο / κλειδαριά,"
    " κίνηση γύρω από τους μεντεσέδες και έλεγχος τομής, σε νέο IFC (ΠΟΡΤΑ-ΠΑΡ-01, #510)"
)
MIKI = (
    ("pachos_fyllou_mm", "πάχος φύλλου"),
    ("pachos_kasas_mm", "πάχος πλαϊνών και πρεκιού της κάσας"),
    ("diakeno_fyllou_mm", "διάκενο φύλλου - κάσας"),
    ("keno_dapedou_mm", "κενό κάτω από το φύλλο"),
    ("armos_mm", "αρμός κάσας - οπής"),
    ("pomolo_ypsos_mm", "ύψος πόμολου από την κάτω πλευρά της οπής"),
    ("anoxi_platous_mm", "ανοχή πλάτους φύλλου ως τυποποιημένο"),
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση), μετά την koufomata-fora")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <νέο.ifc>.porta_parametriki.json δίπλα)")
    p.add_argument("--rythmiseis", type=Path, help="ρυθμίσεις (JSON) με τα πεδία του Rythmiseis")
    for onoma, perigrafi in MIKI:
        p.add_argument(f"--{onoma.replace('_', '-')}", dest=onoma, type=float, help=f"{perigrafi}, mm")
    p.add_argument("--gonia-anoigmatos-deg", dest="gonia_anoigmatos_deg", type=float, help="γωνία ανοίγματος, μοίρες")
    p.add_argument("--katalogos", help="κατάλογος κατασκευαστή (JSON)· προεπιλογή EURODOORwood Laminate")
    p.add_argument("--mode", help="Mode της άρθρωσης (προεπιλογή ANOIGMA)")
    p.add_argument("--gid", dest="globalid", action="append", help="μόνο αυτή η πόρτα (GlobalId· επαναλαμβάνεται)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        allages = {k: getattr(a, k) for k, _ in MIKI}
        for k in ("gonia_anoigmatos_deg", "katalogos", "mode", "globalid"):
            allages[k] = getattr(a, k)
        r = fortose_rythmiseis(a.rythmiseis, **allages)
        ap = efarmose(Path(a.ifc), Path(a.exodos), r, antikatastasi=a.force)
        anafora = arxeio_anaforas(ap.arxeio)
        anafora.write_bytes(ap.periexomeno)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = ap.anafora["synopsi"]
    print(
        f"{ap.arxeio.name}: πόρτες {s['portes']} · τύποι {s['typoi']} · παράλειψη {s['paraleipsi']}"
        f" · εκτός τυποποίησης {s['ektos_typopoiisis']} · ευρήματα {s['evrimata']}"
        f" · προειδοποιήσεις {s['proeidopoiiseis']} · αναφορά {anafora.name}"
    )
    return 1 if s["evrimata"] else 0
