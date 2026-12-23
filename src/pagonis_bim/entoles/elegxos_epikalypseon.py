"""Εντολή `elegxos-epikalypseon`: διπλά, συνεπίπεδες όψεις, σκληρές συγκρούσεις· μόνο ανάγνωση (pagonis-elegxoi#454)."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..epikalypseis import ARXEIO, Parametroi, elegxos, grapse
from ..epikalypseis.elegxos import ARXEIO_BCF, ARXEIO_MD

ONOMA = "elegxos-epikalypseon"
PERIGRAFI = "έλεγχος επικαλύψεων (διπλά, z-fighting, συγκρούσεις, κουφώματα): αναφορά + JSON + BCF, μόνο ανάγνωση"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help=f"φάκελος εξόδου ({ARXEIO} + .sha256 + {ARXEIO_MD} + {ARXEIO_BCF})")
    p.add_argument("--anatheorisi", default=None, help="ετικέτα αναθεώρησης για την αναφορά (π.χ. P11)")
    p.add_argument("--parametroi", default=None, help="JSON με ανοχές που αλλάζουν τις προεπιλογές (ΠΑΡ-01)")
    p.add_argument("--nimata", type=int, default=None, help="νήματα του τριγωνισμού (προεπιλογή όλοι οι πυρήνες)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας αναφοράς")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        fakelos = Path(a.exodos)
        if "public" in {x.casefold() for x in fakelos.resolve().parts}:
            raise ValueError("η αναφορά δεν γράφεται σε φάκελο «public»")
        exodoi = [fakelos / n for n in (ARXEIO, f"{ARXEIO}.sha256", ARXEIO_MD, ARXEIO_BCF)]
        ifc = Path(a.ifc)
        if ifc.is_file() and any(e.exists() and e.samefile(ifc) for e in exodoi):
            raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {ifc}")
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        par = Parametroi.apo_arxeio(Path(a.parametroi) if a.parametroi else None)
        apotelesma = elegxos(ifc, anatheorisi=a.anatheorisi, par=par, nimata=a.nimata)
        grammena = grapse(apotelesma, fakelos)
    except (OSError, ValueError, TypeError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synolo"]
    print(
        f"{grammena[0].name}: στοιχεία {s['stoixeia']} · α διπλά {s['a']} · β συνεπίπεδες {s['b']} · "
        f"γ συγκρούσεις {s['g']} · κ κουφώματα {s['k']} · "
        f"εξαιρέθηκαν {s['dilomenes_sxeseis']} δηλωμένα + {s['nomimes_syndeseis']} νόμιμες · "
        f"sha256 {hashlib.sha256(apotelesma.json_bytes).hexdigest()} → {grammena[0].parent}"
    )
    return 1 if s["evrimata"] or s["k"] else 0
