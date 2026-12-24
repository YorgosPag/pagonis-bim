"""Εντολή `hle-protasi` (ΗΛΕ-02, #373): πρόταση πριζών / φωτιστικών / διακοπτών από τα έπιπλα του IFC.

Το IFC μόνο διαβάζεται· γράφει αναφορά JSON με sha256. Κωδικοί εξόδου: 0 · 2 σφάλμα εισόδου.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ..ilektrika import kanones_apo_arxeio, protasi_arxeiou

ONOMA = "hle-protasi"
PERIGRAFI = "πρόταση ηλεκτρολογικών σημείων από τα έπιπλα του IFC, με παραμετρικό πίνακα κανόνων (ΗΛΕ-02)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("--kanones", help="αρχείο JSON με δικό σου πίνακα κανόνων (αντικαθιστά τον προεπιλεγμένο)")
    p.add_argument("--anafora", help="αρχείο αναφοράς JSON (όχι το ίδιο με το IFC)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση αναφοράς που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ifc = Path(a.ifc)
        if a.anafora:
            out = Path(a.anafora)
            if "public" in (x.lower() for x in out.resolve().parts):
                raise ValueError("η αναφορά δεν γράφεται κάτω από public")
            if out.resolve() == ifc.resolve():
                raise ValueError("η αναφορά πρέπει να είναι άλλο αρχείο από το IFC (το IFC μόνο διαβάζεται)")
            if out.exists() and not a.force:
                raise ValueError(f"η αναφορά υπάρχει ήδη: {out} (--force για αντικατάσταση)")
        kanones = kanones_apo_arxeio(Path(a.kanones)) if a.kanones else None
        pigi = f"αρχείο --kanones {Path(a.kanones).name} (ρητή τιμή του μελετητή)" if a.kanones else None
        d = protasi_arxeiou(ifc, kanones, pigi_kanonon=pigi)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    if a.anafora:
        Path(a.anafora).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(
        f"{ONOMA}: {len(d['epipla'])} έπιπλα με κανόνα, σημεία {d['synolo_simeion']}, "
        f"χωρίς κανόνα {sum(d['epipla_xoris_kanona'].values())} (sha256 {d['pigi_ifc']['sha256'][:12]})"
    )
    return 0
