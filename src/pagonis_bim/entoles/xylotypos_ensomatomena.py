"""Εντολή `xylotypos-ensomatomena`: πίνακας ξυλοτύπου — ΕΝΣΩΜΑΤΩΜΕΝΑ από το IFC (Κ-064, #106 βήμα 6).

Θήκες χωνευτών σποτ, κουτιά οροφής και σωλήνες μέσα στις πλάκες, με θέση, διαστάσεις, στάθμες και έλεγχο σύγκρουσης
με δοκάρια (``fotistika.xylotypos``). Γράφει ``xylotypos_ensomatomena.json``, ``.csv`` και ``.json.sha256``
(τελευταίο). Το IFC δεν αλλάζει.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

ONOMA = "xylotypos-ensomatomena"
PERIGRAFI = (
    "πίνακας ξυλοτύπου, ΕΝΣΩΜΑΤΩΜΕΝΑ (θήκες, κουτιά, σωλήνες σε πλάκες) → JSON + CSV, "
    "κωδικός 1 αν βρεθεί σύγκρουση ή κενό (Κ-064, #106)"
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    p.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    p.add_argument(
        "--anoxi-sygkrousis-m",
        type=float,
        default=0.001,
        help="επικάλυψη που δεν μετρά ως «μέσα» / σύγκρουση, σε μ. (προεπιλογή 0,001, χωρίς πηγή)",
    )
    p.add_argument(
        "--anoxi-dieleusis-m",
        type=float,
        default=0.001,
        help="πόσο λιγότερο από το πάχος της πλάκας μπορεί να καλύπτει μια διέλευση, σε μ. (0,001, χωρίς πηγή)",
    )
    p.add_argument(
        "--gonia-dieleusis-moires",
        type=float,
        default=15.0,
        help="μέγιστη γωνία του άξονα της διέλευσης με την κάθετο, σε μοίρες (15, χωρίς πηγή)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση αρχείων που υπάρχουν ήδη στον φάκελο")
    return p


def trexe(a: argparse.Namespace) -> int:
    x = importlib.import_module("pagonis_bim.fotistika.xylotypos")
    try:
        fakelos = Path(a.exodos)
        exodoi = [fakelos / n for n in (x.ARXEIO, x.ARXEIO_CSV, f"{x.ARXEIO}.sha256")]
        ifc = Path(a.ifc)
        if ifc.is_file() and any(e.exists() and e.samefile(ifc) for e in exodoi):
            raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {ifc} (ούτε με --force)")
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        apotelesma = x.exagogi(ifc, a.anatheorisi, a.anoxi_sygkrousis_m, a.anoxi_dieleusis_m, a.gonia_dieleusis_moires)
        grammena = x.grapse(apotelesma, fakelos)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:  # όχι IFC ⇒ 2, όχι traceback
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: γραμμές {s['grammes']} · συγκρούσεις {s['sygkrouseis']} · λείπουν {s['leipoun']} · "
        f"λείπουν είδη {s['leipousa_eidi']} · δεν ελέγχθηκαν {s['den_elegxthikan']} · "
        f"χωρίς γεωμετρία {s['xoris_geometria']} · διελεύσεις {s['dieleuseis']} · "
        f"sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    elleipseis = ("sygkrouseis", "leipoun", "leipousa_eidi", "den_elegxthikan", "xoris_geometria")
    return 1 if any(s[k] for k in elleipseis) else 0
