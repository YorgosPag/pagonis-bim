"""Εντολή `moufes-dielefseis`: διελεύσεις σωλήνων ανά κομμάτι, οπές στη γεωμετρία, σχάρες· μόνο ανάγνωση (ΜΟΥΦ-01)."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..moufes import dielefseis

ONOMA = "moufes-dielefseis"
PERIGRAFI = "διελεύσεις σωλήνων από πλάκες / τοίχους / φέροντα ανά κομμάτι, κλίσεις, σχάρες + PNG ανά όροφο (ΜΟΥΦ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (moufes_dielefseis.json + .md + .sha256 + mouf_orofos_*.png)")
    p.add_argument("--anatheorisi", default=None, help="ετικέτα αναθεώρησης για την αναφορά (π.χ. P09)")
    p.add_argument("--xoris-eikones", action="store_true", help="χωρίς τις εικόνες PNG ανά όροφο")
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας αναφοράς")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        fakelos = Path(a.exodos)
        if "public" in {x.casefold() for x in fakelos.resolve().parts}:
            raise ValueError("η αναφορά δεν γράφεται σε φάκελο «public»")
        exodoi = [fakelos / n for n in (dielefseis.ARXEIO, dielefseis.ARXEIO_MD, f"{dielefseis.ARXEIO}.sha256")]
        exodoi += sorted(fakelos.glob("mouf_orofos_*.png")) if fakelos.is_dir() else []
        ifc = Path(a.ifc)
        if ifc.is_file() and any(e.exists() and e.samefile(ifc) for e in exodoi):
            raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {ifc}")
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        apotelesma = dielefseis.elegxos(ifc, anatheorisi=a.anatheorisi, eikones=not a.xoris_eikones)
        grammena = dielefseis.grapse(apotelesma, fakelos)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synolo"]
    print(
        f"{grammena[0].name}: αποτέλεσμα {s['apotelesma']} · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · κομμάτια {s['kommatia']} · διελεύσεις {s['dielefseis']} · "
        f"σχάρες {s['sxares']} · εικόνες {len(apotelesma.eikones)} · "
        f"sha256 {hashlib.sha256(apotelesma.json_bytes).hexdigest()} → {grammena[0].parent}"
    )
    return 1 if s["sfalmata"] else 0
