"""Εντολή `exostes`: γεωμετρία των εξωστών στο IFC (ΕΞΩ-ΓΕΩ-01, #54) και προαιρετική διόρθωση σε ΝΕΟ IFC.

Λογική στο ``pagonis_bim.exostes``. Γράφει ``exostes.json``, ``exostes.md`` και ``exostes.json.sha256`` (τελευταίο).
Το IFC εισόδου μόνο διαβάζεται· η διόρθωση γράφει μόνο το νέο ``--exodos-ifc``.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

ONOMA = "exostes"
PERIGRAFI = "εξώστες: φύλλα χωρίς πάχος, ανοιχτά σόκορα / στηθαία, συγκρούσεις· διόρθωση σε νέο IFC (ΕΞΩ-ΓΕΩ-01, #54)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος αναφοράς (ποτέ κάτω από public)")
    p.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    p.add_argument("--ola", action="store_true", help="όλα τα στοιχεία των κλάσεων, όχι μόνο όσα λέγονται εξώστες")
    p.add_argument(
        "--elaxisto-paxos",
        action="append",
        default=[],
        metavar="ΚΛΑΣΗ=μ",
        help="π.χ. IfcSlab=0.12 (θέλει --pigi-paxous)",
    )
    p.add_argument("--pigi-paxous", help="παραπομπή για τα πάχη (σχέδιο / στατική μελέτη)")
    p.add_argument("--diorthosi-paxos", type=float, metavar="μ", help="πάχος για τις πλάκες-φύλλα (διόρθωση)")
    p.add_argument("--exodos-ifc", help="το ΝΕΟ IFC της διόρθωσης (ποτέ το ίδιο με την είσοδο)")
    p.add_argument("--global-id", action="append", help="μόνο αυτά τα στοιχεία στη διόρθωση (επαναλαμβάνεται)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση αναφοράς / --exodos-ifc που υπάρχουν ήδη")
    return p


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
    x = importlib.import_module("pagonis_bim.exostes.elegxos")
    try:
        elaxista = _elaxista(a.elaxisto_paxos)
        ifc = Path(a.ifc)
        fakelos = Path(a.exodos)
        # πριν από κάθε εγγραφή (και πριν από το νέο IFC): φάκελος «public», αναφορά πάνω στην είσοδο ή στο νέο IFC,
        # υπάρχοντα αρχεία
        x._elegxos_fakelou(fakelos)
        exodoi = [fakelos / n for n in (x.ARXEIO, x.ARXEIO_MD, f"{x.ARXEIO}.sha256")]
        if a.exodos_ifc and any(x.idio_arxeio(e, Path(a.exodos_ifc)) for e in exodoi):
            raise ValueError(f"το --exodos-ifc συμπίπτει με αρχείο της αναφοράς: {a.exodos_ifc}")
        if ifc.is_file() and any(x.idio_arxeio(e, ifc) for e in exodoi):
            raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {ifc} (ούτε με --force)")
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        rec = None
        if a.diorthosi_paxos is not None:
            if not a.exodos_ifc or not a.pigi_paxous:
                raise ValueError("η διόρθωση θέλει --exodos-ifc <νέο.ifc> και --pigi-paxous «παραπομπή»")
            rec = x.diorthosi(
                ifc,
                Path(a.exodos_ifc),
                a.diorthosi_paxos,
                a.pigi_paxous,
                ola=a.ola,
                global_ids=a.global_id,
                force=a.force,
            )
        elif a.exodos_ifc or a.global_id:
            raise ValueError("τα --exodos-ifc / --global-id ισχύουν μόνο μαζί με --diorthosi-paxos")
        apotelesma = x.exagogi(
            ifc, a.anatheorisi, ola=a.ola, elaxista=elaxista, pigi_paxous=a.pigi_paxous, diorthosi=rec
        )
        grammena = x.grapse(apotelesma, fakelos, force=a.force, eisodos=ifc)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:  # όχι IFC ⇒ 2, όχι traceback
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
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
    for anafora in apotelesma.dedomena["anafores"]:
        if anafora.startswith("EXO-SYGKROUSI-MERIKO"):
            print(f"⚠ {anafora}")
    return 1 if s["sfalmata"] else 0
