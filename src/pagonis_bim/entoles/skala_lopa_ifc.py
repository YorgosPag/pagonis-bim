"""Εντολή `skala-lopa-ifc`: σκάλα με λοξά σκαλιά ξαναχτίζεται σε νέο IFC, με όσα ρίχτια χωράει ο κανονισμός (#215)."""

from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path
from typing import Any

from ..skalia.lopa_ifc import arxeio_anaforas, diavase_rythmiseis, skala_lopa

ONOMA = "skala-lopa-ifc"
PERIGRAFI = "σκάλα με λοξά σκαλιά (Γ / Π) σε νέο IFC: IfcStair + IfcStairFlight, πατήματα / ρίχτια IfcCovering"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.skala.json δίπλα)")
    p.add_argument("--rythmiseis", required=True, help="αρχείο ρυθμίσεων JSON της σκάλας (έξω από το git)")
    p.add_argument("--richtia", type=int, help="συγκεκριμένος αριθμός ριχτιών (προεπιλογή: ο μεγαλύτερος που περνά)")
    p.add_argument("--mono-anafora", action="store_true", help="μόνο η αναφορά, χωρίς νέο IFC")
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        r = diavase_rythmiseis(Path(a.rythmiseis))
        if a.richtia is not None:
            r = dataclasses.replace(r, diataxi=dataclasses.replace(r.diataxi, richtia=a.richtia))
        ap = skala_lopa(Path(a.ifc), Path(a.exodos), r, antikatastasi=a.force, mono_anafora=a.mono_anafora)
        anafora = arxeio_anaforas(Path(a.exodos))
        anafora.parent.mkdir(parents=True, exist_ok=True)
        anafora.write_bytes(ap.periexomeno)
    except (OSError, ValueError, KeyError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    for d in ap.anafora["dokimes"]:
        print(f"{d['richtia']} ρίχτια ({d['ypsos']}): {'εντάξει' if not d['evrimata'] else d['evrimata'][0]}")
    s = ap.anafora["lysi"]
    print(
        f"σκάλα: {s['richtia']} ρίχτια {s['ypsos']} · πάτημα στα 0,60 ≥ {s['patima_060_min']} · "
        f"εσωτερικό ≥ {s['esoteriko_min']} · αφαίρεση {len(ap.anafora['afairesi'])} · "
        f"νέα {len(ap.anafora['nea'])} · αναφορά {anafora.name}"
    )
    return 0
