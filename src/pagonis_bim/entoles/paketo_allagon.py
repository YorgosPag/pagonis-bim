"""Εντολή `paketo-allagon`: μικρό 3D μόνο με όσα άλλαξαν ανάμεσα στο ζωντανό και στο νέο IFC (ADR-0026)."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any

from ..paketo_allagon import ARXEIO, ORIO_EFYGAN, Ktirio, OrioEfygan, paragogi
from ..paketo_allagon.simeia import ANOXI, MERIDIO_OLOU, ORIO_SIMEIOU

ONOMA = "paketo-allagon"
PERIGRAFI = "μικρό 3D μόνο με όσα άλλαξαν ανάμεσα σε δύο IFC, και λίστα με όσα κρύβονται (ADR-0026)"


def parser(sub: Any) -> argparse.ArgumentParser:
    g: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    g.add_argument("exodos", help="νέος φάκελος εξόδου (ποτέ κάτω από public)")
    g.add_argument(
        "--ktirio",
        nargs=3,
        action="append",
        required=True,
        metavar=("ΟΝΟΜΑ", "ΖΩΝΤΑΝΟ_IFC", "ΝΕΟ_IFC"),
        help="ένα κτίριο, μία φορά το καθένα· κτίριο που δεν άλλαξε: δύο φορές το ίδιο IFC",
    )
    g.add_argument("--apothiki", help="φάκελος που κρατά τα αποτυπώματα των IFC για την επόμενη φορά")
    g.add_argument(
        "--orio-efygan",
        type=int,
        default=ORIO_EFYGAN,
        help=f"πόσα στοιχεία επιτρέπεται να λείπουν από το νέο IFC, ανά κτίριο (προεπιλογή: {ORIO_EFYGAN})",
    )
    g.add_argument(
        "--anoxi-simeiou",
        type=float,
        default=ANOXI,
        help=f"σημείο αλλαγής: πιο κοντά από τόσα μέτρα είναι η ίδια επιφάνεια (προεπιλογή: {ANOXI})",
    )
    g.add_argument(
        "--meridio-olou",
        type=float,
        default=MERIDIO_OLOU,
        help=f"από αυτό το μέρος της επιφάνειας και πάνω, άλλαξε όλο το στοιχείο (προεπιλογή: {MERIDIO_OLOU})",
    )
    g.add_argument(
        "--orio-simeiou",
        type=int,
        default=ORIO_SIMEIOU,
        help=f"σημείο αλλαγής με πάνω από τόσους χαρακτήρες γράφεται «όλο» (προεπιλογή: {ORIO_SIMEIOU})",
    )
    g.add_argument(
        "--ola-ta-fyllarakia",
        action="store_true",
        help="κρατά όλα τα φυλλαράκια των ρολών (προεπιλογή: ένα ανά κουρτίνα, όπου η σελίδα σχεδιάζει τα υπόλοιπα)",
    )
    return g


def trexe(a: argparse.Namespace) -> int:
    arxi = prin = time.monotonic()

    def simeiose(vima: str) -> None:
        nonlocal prin
        tora = time.monotonic()
        print(f"  {vima}: {tora - prin:.1f} δευτ.", flush=True)
        prin = tora

    try:
        d = paragogi(
            [Ktirio(o, Path(p), Path(n)) for o, p, n in a.ktirio],
            Path(a.exodos),
            apothiki=Path(a.apothiki) if a.apothiki else None,
            orio_efygan=a.orio_efygan,
            anoxi_simeiou=a.anoxi_simeiou,
            meridio_olou=a.meridio_olou,
            orio_simeiou=a.orio_simeiou,
            ola_ta_fyllarakia=a.ola_ta_fyllarakia,
            simeiose=simeiose,
        )
    except OrioEfygan as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 3
    except (OSError, ValueError, RuntimeError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    for k in d["ktiria"]:
        s, b = k["synopsi"], sum(o["bytes"] for o in k["orofoi"])
        print(
            f"{k['ktirio']}: νέα {s['nea']} · έφυγαν {s['efygan']} · άλλαξαν {s['allaxan']} · ίδια {s['idia']} · "
            f"GLB {len(k['orofoi'])} ({b / 1e6:.2f} MB) · "
            f"«όλο» λόγω ορίου {s['olo_apo_orio']}"
        )
        for x in k["den_metrithikan"]:
            print(
                f"⚠ {k['ktirio']}: το σημείο αλλαγής δεν μετρήθηκε, γράφτηκε «όλο»: "
                f"{x['klasi']} {x['onoma']} {x['gid']}: {x['logos']}"
            )
        for x in k["rola"]["olokliro"]:
            print(
                f"⚠ {k['ktirio']}: ρολό με όλα τα φυλλαράκια ({x['fyllarakia']}): {x['onoma']} {x['gid']}: {x['logos']}"
            )
    print(f"{ARXEIO} → {a.exodos} · σύνολο {time.monotonic() - arxi:.1f} δευτ.")
    return 0
