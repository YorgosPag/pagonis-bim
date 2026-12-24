"""Εντολή `sxares-eparkeia`: επάρκεια σχαρών εξώστη με τον πίνακα 19 ΤΟΤΕΕ 2412/86· μόνο ανάγνωση (ΜΟΥΦ-05)."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..ydrorroes import eparkeia_sxaron as ep

ONOMA = "sxares-eparkeia"
PERIGRAFI = "επάρκεια σχαρών εξώστη (F, ψ, κλίση από το Pset Pagonis_Sxara) με τον πίνακα 19 ΤΟΤΕΕ 2412/86 (ΜΟΥΦ-05)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (sxares_eparkeia.json + .md + .sha256)")
    p.add_argument("--anatheorisi", default=None, help="ετικέτα αναθεώρησης για την αναφορά (π.χ. P09)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας αναφοράς")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        fakelos = Path(a.exodos)
        ifc = Path(a.ifc)
        exodoi = [fakelos / n for n in (ep.ARXEIO, ep.ARXEIO_MD, f"{ep.ARXEIO}.sha256")]
        if ifc.is_file() and any(e.exists() and e.samefile(ifc) for e in exodoi):
            raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {ifc}")
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        apotelesma = ep.eparkeia(ifc, anatheorisi=a.anatheorisi)
        grammena = ep.grapse(apotelesma, fakelos)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synolo"]
    print(
        f"{grammena[0].name}: σχάρες {s['sxares']} · ανεπαρκείς {s['aneparkeis']} · σφάλματα {s['sfalmata']} · "
        f"εκκρεμούν {s['ekkremoun']} · "
        f"sha256 {hashlib.sha256(apotelesma.json_bytes).hexdigest()} → {grammena[0].parent}"
    )
    return 1 if s["aneparkeis"] or s["sfalmata"] else 0
