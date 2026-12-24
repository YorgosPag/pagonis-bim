"""Εντολή `koufomata-prosthiki`: οπές + νέα κουφώματα από πρότυπα, ΝΕΟ IFC, idempotent (ΚΟΥΦ-P12-01, #368)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..koufomata.prosthiki import (
    ANOXI_FOREA_XIL,
    ANOXI_PREKI_PODIA_XIL,
    EPIKALYPSI_PREKI_PODIA_XIL,
    PERITHORIO_XIL,
    arxeio_anaforas,
    prosthiki,
)

ONOMA = "koufomata-prosthiki"
PERIGRAFI = "οπές (IfcRelVoidsElement / IfcRelFillsElement) και νέα κουφώματα από πρότυπα → νέο IFC (idempotent)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("eisodos", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το ΝΕΟ μοντέλο (.ifc)· η αναφορά γράφεται δίπλα (…koufomata_prosthiki.json)")
    p.add_argument("--lista", help="JSON με τα νέα κουφώματα (ιδιωτικό αρχείο του έργου, όχι στο repo)")
    p.add_argument(
        "--perithorio-xil",
        type=float,
        default=PERITHORIO_XIL,
        help=f"πόσο περνά η οπή έξω από κάθε παρειά του τοίχου, χιλ. (προεπιλογή {PERITHORIO_XIL:g}, χωρίς πηγή)",
    )
    p.add_argument(
        "--anoxi-forea-xil",
        type=float,
        default=ANOXI_FOREA_XIL,
        help=f"μέγιστη απόσταση κουφώματος από τον τοίχο-φορέα, χιλ. (προεπιλογή {ANOXI_FOREA_XIL:g}, χωρίς πηγή)",
    )
    p.add_argument(
        "--anoxi-preki-podia-xil",
        type=float,
        default=ANOXI_PREKI_PODIA_XIL,
        help=f"κατακόρυφο κενό ως το πρέκι / την ποδιά όταν δεν υπάρχει τοίχος, χιλ. (προεπιλογή "
        f"{ANOXI_PREKI_PODIA_XIL:g}, πηγή στο koufomata/parametroi.json· 0 = όχι)",
    )
    p.add_argument(
        "--epikalypsi-preki-podia-xil",
        type=float,
        default=EPIKALYPSI_PREKI_PODIA_XIL,
        help=f"πόσο επιτρέπεται το πρέκι / η ποδιά να μπαίνει κατακόρυφα μέσα στο κούφωμα, χιλ. (προεπιλογή "
        f"{EPIKALYPSI_PREKI_PODIA_XIL:g}, πηγή στο koufomata/parametroi.json)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας εξόδου")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        an = prosthiki(
            Path(a.eisodos),
            Path(a.exodos),
            lista=Path(a.lista) if a.lista else None,
            perithorio_xil=a.perithorio_xil,
            anoxi_forea_xil=a.anoxi_forea_xil,
            anoxi_preki_podia_xil=a.anoxi_preki_podia_xil,
            epikalypsi_preki_podia_xil=a.epikalypsi_preki_podia_xil,
            antikatastasi=a.force,
        )
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = an["synolo"]
    print(
        f"{ONOMA}: νέα κουφώματα {s['nea_koufomata']} (υπήρχαν {s['koufomata_idi']}, λάθη {s['koufomata_sfalma']}) · "
        f"νέες οπές {s['nees_opes']} (υπήρχαν {s['opes_idi']}, φορέας πρέκι {s['foreas_preki']} / ποδιά "
        f"{s['foreas_podia']}) · χωρίς φορέα {s['xoris_forea']} · "
        f"χωρίς γεωμετρία {s['xoris_geometria']} → {a.exodos} ({arxeio_anaforas(Path(a.exodos)).name})"
    )
    for g in an["nea_koufomata"]:
        for m in g.get("proeidopoiiseis", ()):
            print(f"⚠ {g['kodikos']}: {m}", file=sys.stderr)
    return 1 if s["koufomata_sfalma"] or s["xoris_forea"] else 0
