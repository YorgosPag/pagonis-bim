"""Εντολή `dedomena3d` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..dedomena3d import INDEX, exagogi, grapse

ONOMA = "dedomena3d"
PERIGRAFI = "δεδομένα IFC για το 3D: Pset / Qto, κάναβος, έγγραφα, βορράς (ΣΥΓ-Δ)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = exagogi(Path(a.ifc), a.anatheorisi)
        grammena = grapse(apotelesma, Path(a.exodos))
    except (
        OSError,
        ValueError,
        RuntimeError,
    ) as e:  # λείπει / δεν διαβάζεται το IFC, έξοδος εκτός σχήματος ή σε public
        print(f"✗ dedomena3d: {e}", file=sys.stderr)
        return 2
    d = apotelesma.index
    for o in d["orofoi"]:
        print(f"{o['arxeio']}: {o['stoixeia']} στοιχεία · {o['bytes']} bytes · sha256 {o['sha256']}")
    print(
        f"{INDEX}: {len(d['orofoi'])} όροφοι · κάναβοι {len(d['kanavos'])} · έγγραφα {len(d['eggrafa'])} · "
        f"βορράς από {d['voras']['pigi']} ({d['voras']['gonia_moires']}°) → {grammena[-1].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    d = sub.add_parser(ONOMA, help=PERIGRAFI)
    d.add_argument("ifc", help="το μοντέλο (.ifc)")
    d.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    d.add_argument("--anatheorisi", help="π.χ. P03 (γράφεται στο pigi_ifc, όπως στα GLB)")
    d.set_defaults(synartisi=trexe)
