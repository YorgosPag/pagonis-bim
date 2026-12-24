"""Εντολή `akres-plakon` (ΣΤΗΘ-01, #343): κάγκελο ή στηθαίο σε κάθε ελεύθερη άκρη πλάκας, από το IFC.

Λογική στο ``pagonis_bim.stithaia``. Το IFC μόνο διαβάζεται· γράφει αναφορά JSON (με sha256 της πηγής, Κ-099).
Κωδικοί εξόδου: 0 χωρίς σφάλματα · 1 με σφάλματα (STITH-XORIS / STITH-TYPOS / STITH-YLIKO) · 2 σφάλμα εισόδου.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..stithaia import Parametroi, anamenomena, elegxos_arxeiou

ONOMA = "akres-plakon"
PERIGRAFI = "κάγκελο ή στηθαίο σε κάθε ελεύθερη άκρη πλάκας (εξώστης, ημιυπαίθριος, δώμα) από το IFC (ΣΤΗΘ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("--anafora", help="αρχείο αναφοράς JSON (όχι το ίδιο με το IFC)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση αναφοράς που υπάρχει ήδη")
    p.add_argument(
        "--anamenomeno",
        action="append",
        default=[],
        metavar="GID[:άκρη]=τύπος",
        help="αναμενόμενος τύπος kagkelo | stithaio, για όλη την πλάκα ή για μία άκρη (επαναλαμβάνεται)",
    )
    p.add_argument("--lexi", action="append", default=[], help="επιπλέον λέξη για πλάκα με ελεύθερες άκρες")
    p.add_argument("--yliko", action="append", default=[], help="επιπλέον λέξη υλικού κιγκλιδώματος")
    p.add_argument("--zoni", type=float, help="m, απόσταση κάγκελου / στηθαίου από την άκρη σε κάτοψη (0,30)")
    p.add_argument("--ypsos-toixou", type=float, help="m πάνω από την πλάκα: ψηλότερος τοίχος κλείνει την άκρη (1,50)")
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
        p = Parametroi(anamenomena=anamenomena(a.anamenomeno))
        p = replace(p, lexeis=(*p.lexeis, *a.lexi), ylika_kagkelou=(*p.ylika_kagkelou, *a.yliko))
        if a.zoni is not None:
            p = replace(p, zoni=a.zoni)
        if a.ypsos_toixou is not None:
            p = replace(p, ypsos_toixou=a.ypsos_toixou)
        d = elegxos_arxeiou(ifc, p)
    except ValueError as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    if a.anafora:
        Path(a.anafora).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    eleytheres = d["akres"]
    print(
        f"{ONOMA}: {d['plakes']} πλάκες, {len(eleytheres)} ελεύθερες άκρες "
        f"(κάγκελο {sum(x['typos'] == 'kagkelo' for x in eleytheres)}, "
        f"στηθαίο {sum(x['typos'] == 'stithaio' for x in eleytheres)}, "
        f"χωρίς {sum(x['typos'] is None for x in eleytheres)}) · "
        f"σφάλματα {d['sfalmata']}, προειδοποιήσεις {d['proeidopoiiseis']}"
    )
    for ev in d["evrimata"]:
        print(f"  {'✗' if ev['varytita'] == 'sfalma' else '!'} {ev['kodikos']} {ev['global_id']}: {ev['keimeno']}")
    return 1 if d["sfalmata"] else 0
