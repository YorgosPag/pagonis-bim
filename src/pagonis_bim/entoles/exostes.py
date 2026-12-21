"""Εντολή `exostes` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..exostes import diorthosi as exostes_diorthosi
from ..exostes import exagogi as exostes_exagogi
from ..exostes import grapse as exostes_grapse

ONOMA = "exostes"
PERIGRAFI = "εξώστες: φύλλα χωρίς πάχος, ανοιχτά σόκορα / στηθαία· διόρθωση (ΕΞΩ-ΓΕΩ-01)"


def _elaxista(times: list[str]) -> dict[str, float]:
    ap: dict[str, float] = {}
    for t in times:
        klasi, _, timi = t.partition("=")
        try:
            ap[klasi.strip()] = float(timi.replace(",", "."))
        except ValueError:
            raise ValueError(f"--elaxisto-paxos θέλει ΚΛΑΣΗ=μέτρα, π.χ. IfcSlab=0.12: {t}") from None
    return ap


def trexe(a: argparse.Namespace) -> int:
    try:
        elaxista = _elaxista(a.elaxisto_paxos)
        rec = None
        if a.diorthosi_paxos is not None:
            if not a.exodos_ifc or not a.pigi_paxous:
                raise ValueError("η διόρθωση θέλει --exodos-ifc <νέο.ifc> και --pigi-paxous «παραπομπή»")
            rec = exostes_diorthosi(
                Path(a.ifc), Path(a.exodos_ifc), a.diorthosi_paxos, a.pigi_paxous, ola=a.ola, global_ids=a.global_id
            )
        elif a.exodos_ifc or a.global_id:
            raise ValueError("τα --exodos-ifc / --global-id ισχύουν μόνο μαζί με --diorthosi-paxos")
        apotelesma = exostes_exagogi(
            Path(a.ifc),
            a.anatheorisi,
            ola=a.ola,
            elaxista=elaxista,
            pigi_paxous=a.pigi_paxous,
            diorthosi=rec,
        )
        grammena = exostes_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ exostes: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: στοιχεία {s['stoixeia']} · εξώστες {s['exostes']} · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    if rec is not None:
        print(
            f"{rec['exodos']['arxeio']}: διορθώθηκαν {len(rec['diorthomena'])} · όχι {len(rec['parakampsi'])} · "
            f"sha256 {rec['exodos']['sha256']}"
        )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    ex = sub.add_parser(ONOMA, help=PERIGRAFI)
    ex.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    ex.add_argument("exodos", help="φάκελος αναφοράς (ποτέ κάτω από public)")
    ex.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    ex.add_argument("--ola", action="store_true", help="όλα τα στοιχεία των κλάσεων, όχι μόνο όσα λέγονται εξώστες")
    ex.add_argument(
        "--elaxisto-paxos",
        action="append",
        default=[],
        metavar="ΚΛΑΣΗ=μ",
        help="π.χ. IfcSlab=0.12 (θέλει --pigi-paxous)",
    )
    ex.add_argument("--pigi-paxous", help="παραπομπή για τα πάχη (σχέδιο / στατική μελέτη)")
    ex.add_argument("--diorthosi-paxos", type=float, metavar="μ", help="πάχος για τις πλάκες-φύλλα (διόρθωση)")
    ex.add_argument("--exodos-ifc", help="το ΝΕΟ IFC της διόρθωσης (ποτέ το ίδιο με την είσοδο)")
    ex.add_argument("--global-id", action="append", help="μόνο αυτά τα στοιχεία στη διόρθωση (επαναλαμβάνεται)")
    ex.set_defaults(synartisi=trexe)
