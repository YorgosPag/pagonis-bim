"""Εντολή `ifc-apo-dxf`: οι αλλαγές ενός τρισδιάστατου DXF περνούν σε νέο IFC (ΡΟΗ-3D-07)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..ifc_apo_dxf import Oria, stise
from .dxf_elegxos import diavase_roloi
from .katopseis_dxf import _mesa_se_git

ONOMA = "ifc-apo-dxf"
PERIGRAFI = "νέο IFC από το DXF του `dxf-3d` που άλλαξε στο CAD: περνά μόνο ό,τι άλλαξε (ΡΟΗ-3D-07)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("dxf", help="το αρχείο επεξεργασίας <ifc>_3D.dxf, όπως άλλαξε")
    p.add_argument("ifc", help="το IFC από όπου βγήκε (μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο .ifc, εκτός git. Δεν γράφεται ποτέ πάνω σε αρχείο που υπάρχει")
    p.add_argument(
        "--diagrafi", nargs="+", default=[], metavar="GLOBALID", help="σβήσε αυτό που λείπει από το σχέδιο, ένα ένα"
    )
    p.add_argument(
        "--akolouthei", nargs="+", default=[], metavar="GLOBALID", help="το άνοιγμα ακολουθεί αυτό που μετακινήθηκε"
    )
    for onoma, timi, ti in (
        ("--orio-epafis", Oria.epafi, "m, τόσο κοντά δύο στοιχεία ακουμπούν"),
        ("--orio-sygkrousis", Oria.sygkrousi, "m² σε κάτοψη, για να γραφτεί σύγκρουση"),
        ("--orio-kopsimatos", Oria.kopsimo, "μέρος του ανοίγματος που πρέπει να κόβει ακόμη"),
    ):
        p.add_argument(
            onoma, type=float, default=timi, help=f"{ti} (προεπιλογή %(default)s, δική μας επιλογή, χωρίς πηγή)"
        )
    p.add_argument("--roloi", metavar="JSON", help="επιπλέον layers ανά είδος, όπως στο dxf-elegxos")
    p.add_argument("--nimata", type=int, default=None, help="νήματα τριγωνισμού (προεπιλογή: όλοι οι πυρήνες)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        dxf, ifc, exodos = Path(a.dxf), Path(a.ifc), Path(a.exodos)
        if x := [str(p) for p in (dxf, ifc) if not p.is_file()]:
            raise ValueError(f"δεν βρέθηκε: {', '.join(x)}")
        if "public" in {x.casefold() for x in exodos.resolve().parts} or _mesa_se_git(exodos.parent):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        an = stise(
            dxf,
            ifc,
            exodos,
            diagrafi=a.diagrafi,
            akolouthei=a.akolouthei,
            nimata=a.nimata,
            roloi=diavase_roloi(a.roloi),
            oria=Oria(a.orio_epafis, a.orio_sygkrousis, a.orio_kopsimatos),
        )
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    n = sum(map(len, an["diagrafikan_sto_sxedio"].values()))
    print(f"{exodos}")
    print(
        f"  εφαρμόστηκαν {len(an['efarmostikan'])} · επιβεβαίωσε {len(an['epivevaiose'])} · δεν εφαρμόστηκαν "
        f"{len(an['den_efarmostikan'])} · στατικός έλεγχος {len(an['statikos_elegxos'])} · λείπουν από το σχέδιο {n}"
    )
    print("  εγκρίσιμο μετά τις επιβεβαιώσεις" if an["egkrisimo"] else f"  ΟΧΙ εγκρίσιμο: {len(an['empodia'])}")
    return 0 if an["egkrisimo"] else 1
