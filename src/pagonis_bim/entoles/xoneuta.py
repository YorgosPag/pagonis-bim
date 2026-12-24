"""Εντολή `xoneuta`: διάγνωση χωνευτών φωτιστικών από το IFC (ΦΩΤ-ΧΩΝ-01, #106, μόνο ανάγνωση).

Για κάθε ``IfcLightFixture``: φορέας (πλάκα από πάνω), εσοχή (``IfcRelVoidsElement``), θήκη σκυροδέτησης και αν
χωρά στο πάχος με την επικάλυψη, IP / IK στους εξωτερικούς χώρους (``fotistika.xoneuta``). Γράφει ``xoneuta.json``,
``xoneuta.md`` και ``xoneuta.json.sha256`` (τελευταίο). Το IFC δεν αλλάζει.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

ONOMA = "xoneuta"
PERIGRAFI = "διάγνωση χωνευτών φωτιστικών: φορέας, εσοχή, θήκη, IP/IK → JSON + MD, κωδικός 1 αν βρεθεί σφάλμα (#106)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    p.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    p.add_argument(
        "--epikalypsi-m", type=float, default=0.040, help="ελάχιστη επικάλυψη οπλισμού σε μ. (προεπιλογή 0,040)"
    )
    p.add_argument(
        "--anoxi-sygkrousis-m",
        type=float,
        default=0.001,
        help="επικάλυψη θήκης / δοκαριού που δεν μετρά ως σύγκρουση, σε μ. (προεπιλογή 0,001, χωρίς πηγή)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση αρχείων που υπάρχουν ήδη στον φάκελο")
    return p


def trexe(a: argparse.Namespace) -> int:
    x = importlib.import_module("pagonis_bim.fotistika.xoneuta")
    try:
        if not 0.0 <= a.epikalypsi_m <= 0.2:
            raise ValueError(f"--epikalypsi-m εκτός 0–0,20 μ.: {a.epikalypsi_m}")
        fakelos = Path(a.exodos)
        exodoi = [fakelos / n for n in (x.ARXEIO, x.ARXEIO_MD, f"{x.ARXEIO}.sha256")]
        ifc = Path(a.ifc)
        if ifc.is_file() and any(e.exists() and e.samefile(ifc) for e in exodoi):
            raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {ifc} (ούτε με --force)")
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        apotelesma = x.exagogi(Path(a.ifc), a.anatheorisi, a.epikalypsi_m, a.anoxi_sygkrousis_m)
        grammena = x.grapse(apotelesma, fakelos)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:  # όχι IFC ⇒ 2, όχι traceback
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    sfalmata = sum(1 for e in apotelesma.dedomena["evrimata"] if e["varytita"] == "sfalma")
    print(
        f"{grammena[0].name}: φωτιστικά {s['fotistika']} · με φορέα {s['me_forea']} · με εσοχή {s['me_esoxi']} · "
        f"με θήκη {s['me_thiki']} · σφάλματα {sfalmata} · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    if s["den_elegxthikan"]:
        print(x.den_elegxthikan(apotelesma.dedomena))
    return 1 if sfalmata else 0
