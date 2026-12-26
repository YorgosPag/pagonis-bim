"""Εντολή `katopseis-dxf`: μία κάτοψη DXF ανά όροφο από το IFC (ΚΑΤΟΨ-DWG-01, #259)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..katopseis import ARXEIO_ANAFORAS, exagage
from ..katopseis.sxedio import ANTIKEIMENA_MERON_SKALAS, YPSI_TOMIS

ONOMA = "katopseis-dxf"
PERIGRAFI = (
    "κατόψεις DXF ανά όροφο από το IFC (τομή στο ύψος κάτοψης, κουφώματα με σύμβολα, στρώσεις των προκαταρκτικών"
    " κατόψεων), σε φάκελο εκτός git (ΚΑΤΟΨ-DWG-01)"
)


def _ypsi(s: str) -> tuple[float, ...]:
    try:
        ypsi = tuple(float(x.replace(",", ".")) for x in s.split(";" if ";" in s else "/") if x.strip())
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"μη έγκυρα ύψη τομής: {s}") from e
    if not ypsi or any(y <= 0 for y in ypsi):
        raise argparse.ArgumentTypeError(f"τα ύψη τομής πρέπει να είναι θετικά: {s}")
    return ypsi


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (φάκελος αναφορών εκτός git): A-FPnn_<ifc>.dxf + katopseis.json")
    p.add_argument(
        "--ypsi",
        type=_ypsi,
        default=YPSI_TOMIS,
        help="ύψη τομής σε m από τη στάθμη του ορόφου, χωρισμένα με «/» (προεπιλογή 1.10/1.70, όπως η symfiliosi):"
        " τομή = ό,τι κόβεται σε όλα",
    )
    p.add_argument(
        "--meri-skalas",
        type=lambda s: tuple(x.strip() for x in s.split("/") if x.strip()),
        default=ANTIKEIMENA_MERON_SKALAS,
        help="ObjectType των IfcBuildingElementPart που είναι πατήματα / ρίχτια σκάλας, χωρισμένα με «/»"
        " (προεπιλογή ΣΚΑΛΙ)· σχεδιάζονται στη στρώση σκάλας",
    )
    p.add_argument("--png", action="store_true", help="και μια εικόνα PNG ανά όροφο (από το DXF που γράφτηκε)")
    p.add_argument("--nimata", type=int, default=None, help="νήματα τριγωνισμού (προεπιλογή: όλοι οι πυρήνες)")
    p.add_argument(
        "--apothiki",
        help="αρχείο .sqlite με έτοιμα πλέγματα από προηγούμενη εκτέλεση (εκτός git): ξανατριγωνίζεται μόνο ό,τι"
        " άλλαξε, τα σχέδια βγαίνουν ίδια (ΚΑΤΟΨ-ΑΠΟΘ-01)",
    )
    p.add_argument(
        "--orofos",
        action="append",
        default=[],
        help="μόνο αυτός ο όροφος (IfcBuildingStorey.Name· επαναλαμβάνεται για περισσότερους, προεπιλογή όλοι)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπαρχόντων αρχείων εξόδου (ποτέ της εισόδου)")
    return p


def _mesa_se_git(p: Path) -> bool:
    r = p.resolve()
    return any((q / ".git").exists() for q in (r, *r.parents))


def trexe(a: argparse.Namespace) -> int:
    try:
        ifc, fakelos = Path(a.ifc), Path(a.exodos)
        if not ifc.is_file():
            raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
        if fakelos.exists() and not fakelos.is_dir():
            raise ValueError(f"η έξοδος πρέπει να είναι φάκελος: {fakelos}")
        if "public" in {x.casefold() for x in fakelos.resolve().parts}:
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public»")
        if _mesa_se_git(fakelos):
            raise ValueError("οι κατόψεις δεν γράφονται μέσα σε repository git (μόνο στον φάκελο αναφορών)")
        apothiki = Path(a.apothiki) if a.apothiki else None
        if apothiki is not None:
            if apothiki.resolve() == ifc.resolve() or apothiki.is_dir():
                raise ValueError(f"η αποθήκη πρέπει να είναι δικό της αρχείο .sqlite: {apothiki}")
            if "public" in {x.casefold() for x in apothiki.resolve().parts} or _mesa_se_git(apothiki):
                raise ValueError("η αποθήκη δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        ap = exagage(
            ifc,
            fakelos,
            ypsi=tuple(a.ypsi),
            meri_skalas=tuple(a.meri_skalas),
            png=a.png,
            nimata=a.nimata,
            force=a.force,
            apothiki=apothiki,
            orofoi=tuple(a.orofos),
        )
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    if ap.apothiki is not None:
        m = ap.apothiki
        print(
            f"αποθήκη πλεγμάτων: {m.etoima} έτοιμα · {m.nea} υπολογίστηκαν · {m.xoris_kleidi} χωρίς ασφαλές κλειδί"
            f" · {m.xoris_plegma} χωρίς τρίγωνα"
        )
        if m.sfalma is not None:
            print(f"⚠ η αποθήκη δεν χρησιμοποιήθηκε (ή σταμάτησε): {m.sfalma}", file=sys.stderr)
    for o in ap.anafora["orofoi"]:
        print(f"όροφος {o['orofos']} (στάθμη {o['stathmi']:+.2f}) → {o['dxf']}")
    print(f"{len(ap.anafora['orofoi'])} κατόψεις → {fakelos} ({ARXEIO_ANAFORAS})")
    if palia := ap.anafora.get("epilogi_orofon", {}).get("proyparxoun_dxf"):
        print(f"⚠ ο φάκελος έχει και κατόψεις που δεν γράφτηκαν τώρα: {', '.join(palia)}", file=sys.stderr)
    return 0
