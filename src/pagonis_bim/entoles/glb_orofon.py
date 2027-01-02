"""Εντολή `glb-orofon`: GLB ορόφων με τους μεντεσέδες ως features (GLB-ΜΕΝΤ-01, #341)."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path
from typing import Any

from ..glb_orofon import KRATISE_PROEPILOGI, paragogi

ONOMA = "glb-orofon"
PERIGRAFI = "GLB ορόφων από το montelo_3d.json / .bin του IFC, με τους μεντεσέδες (GLB-ΜΕΝΤ-01, #341)"


def parser(sub: Any) -> argparse.ArgumentParser:
    g: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    g.add_argument("eisodos", help="φάκελος με montelo_3d.json / .bin (από τον ifc_se_montelo3d.py)")
    g.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public, ποτέ μέσα στην είσοδο)")
    g.add_argument(
        "--kratise",
        nargs="*",
        default=list(KRATISE_PROEPILOGI),
        help="προθέματα ονομάτων του DROP που κρατιούνται (προεπιλογή: ΜΕΝΤΕΣΕΣ· κενό = όπως ο παραγωγός)",
    )
    g.add_argument("--gltf-transform", help="εντολή του @gltf-transform/cli για meshopt (όπως ο παραγωγός)")
    g.add_argument(
        "--apothiki",
        help="αρχείο με έτοιμα πλέγματα από προηγούμενη εκτέλεση: ξαναϋπολογίζεται μόνο ό,τι άλλαξε (GLB-ΑΠΟΘ-01)",
    )
    g.add_argument(
        "--diergasies",
        type=int,
        default=1,
        help="πόσα στοιχεία που άλλαξαν υπολογίζονται μαζί (προεπιλογή 1· πάνω από 1 θέλει --apothiki)",
    )
    return g


def trexe(a: argparse.Namespace) -> int:
    try:
        apot = paragogi(
            Path(a.eisodos),
            Path(a.exodos),
            a.kratise,
            a.gltf_transform,
            apothiki=Path(a.apothiki) if a.apothiki else None,
            diergasies=a.diergasies,
        )
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as e:
        print(f"✗ glb-orofon: {e}", file=sys.stderr)
        return 2
    if apot.apothiki is not None:
        print(f"αποθήκη πλεγμάτων: {apot.apothiki.etoima} έτοιμα · {apot.apothiki.nea} υπολογίστηκαν")
    for g in apot.anafora["glb"]:
        kr = " · ".join(f"{k} {v['plithos']} (gid {v['me_gid']})" for k, v in g["kratithikan"].items())
        print(f"{g['arxeio']}: {g['features']} features · {kr or 'κανένα πρόθεμα'}")
    return 0
