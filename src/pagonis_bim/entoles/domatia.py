"""Εντολή `domatia`: δωμάτια ως IfcSpace από τοίχους και ετικέτες κάτοψης, σε υποψήφιο IFC (ΔΩΜ-01, #262)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..domatia import ARXEIO_ANAFORAS, ektelese
from ..domatia.perasmata import PROEPILOGI, ParametroiPerasmaton
from ..domatia.prosvasi import grammi_synopsis

ONOMA = "domatia"
PERIGRAFI = (
    "δωμάτια (σαλόνι, υπνοδωμάτιο, μπάνιο…) ως IfcSpace από τους τοίχους του IFC και τα ονόματα χώρων των κατόψεων"
    " DXF, σε υποψήφιο IFC με πίνακα, εικόνες και αναφορά, εκτός git (ΔΩΜ-01)· ο ΝΟΚ δεν αλλάζει"
)
APAGOREVMENOS_FAKELOS = "10_shared"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("dxf", help="φάκελος με τις κατόψεις A-FPnn_*.dxf (μόνο ανάγνωση· ονόματα χώρων στο A-AREA-IDEN)")
    p.add_argument(
        "exodos",
        help="φάκελος εξόδου (αναφορών, εκτός git και εκτός 10_SHARED): <ifc>_DOMATIA_ypopsifio.ifc, domatia.csv / .md"
        " / .json, domatia_orofos_nn.png",
    )
    p.add_argument("--nimata", type=int, default=None, help="νήματα τριγωνισμού (προεπιλογή: όλοι οι πυρήνες)")
    p.add_argument(
        "--porta-vathos",
        type=float,
        default=PROEPILOGI.vathos,
        help="m κάθετα στην πόρτα όπου ψάχνεται ο χώρος κάθε πλευράς (προεπιλογή: %(default)s· χωρίς πηγή)",
    )
    p.add_argument(
        "--porta-epikalypsi",
        type=float,
        default=PROEPILOGI.elax_epikalypsi,
        help="μέρος του πλάτους της πόρτας που πρέπει να πιάνει ο χώρος, 0–1 (προεπιλογή: %(default)s· χωρίς πηγή)",
    )
    p.add_argument(
        "--anoigma-platos",
        type=float,
        default=PROEPILOGI.elax_platos,
        help="ελάχιστο πλάτος (m) ανοίγματος χωρίς κούφωμα για να είναι πέρασμα (προεπιλογή: %(default)s· χωρίς πηγή)",
    )
    p.add_argument(
        "--anoxi-toixou",
        type=float,
        default=PROEPILOGI.anoxi_toixou,
        help="m κάθετα στον τοίχο: τόσο μπορεί να απέχει η γραμμή της κάτοψης από την παρειά του IFC (προεπιλογή:"
        " %(default)s· χωρίς πηγή)",
    )
    p.add_argument(
        "--anoxi-kampylis",
        type=float,
        default=PROEPILOGI.anoxi_kampylis,
        help="m: πόσο απέχουν το πολύ τα τμήματα από μια καμπύλη γραμμή τοίχου (προεπιλογή: %(default)s· χωρίς πηγή)",
    )
    p.add_argument(
        "--akalypto",
        type=float,
        default=PROEPILOGI.elax_akalypto,
        help="m²: κομμάτι ακινήτου χωρίς χώρο, από τόσο και πάνω, γράφεται ανέλεγκτο (προεπιλογή: %(default)s)",
    )
    p.add_argument(
        "--oxi-diadromi",
        default=",".join(PROEPILOGI.oxi_diadromi),
        help="ονόματα χώρων, με κόμμα, από όπου δεν περνάς για άλλον χώρο· αλλιώς ΠΡΟΣΟΧΗ (προεπιλογή: %(default)s)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπαρχόντων αρχείων εξόδου (ποτέ της εισόδου)")
    return p


def _mesa_se_git(p: Path) -> bool:
    r = p.resolve()
    return any((q / ".git").exists() for q in (r, *r.parents))


def elegxos_exodou(ifc: Path, fakelos: Path) -> None:
    """Η έξοδος: φάκελος, όχι μέσα σε git, όχι σε `public` ή `10_SHARED`, όχι ο φάκελος του IFC."""
    if fakelos.exists() and not fakelos.is_dir():
        raise ValueError(f"η έξοδος πρέπει να είναι φάκελος: {fakelos}")
    meri = {x.casefold() for x in fakelos.resolve().parts}
    if "public" in meri:
        raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public»")
    if APAGOREVMENOS_FAKELOS in meri:
        raise ValueError("η έξοδος δεν γράφεται στο 10_SHARED (κοινό μοντέλο): μόνο σε φάκελο αναφορών")
    if fakelos.resolve() == ifc.resolve().parent:
        raise ValueError("η έξοδος δεν γράφεται δίπλα στο αρχικό IFC")
    if _mesa_se_git(fakelos):
        raise ValueError("τα δωμάτια δεν γράφονται μέσα σε repository git (μόνο στον φάκελο αναφορών)")


def trexe(a: argparse.Namespace) -> int:
    try:
        ifc, dxf, fakelos = Path(a.ifc), Path(a.dxf), Path(a.exodos)
        if not ifc.is_file():
            raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
        if not dxf.is_dir():
            raise ValueError(f"δεν βρέθηκε ο φάκελος των κατόψεων: {dxf}")
        elegxos_exodou(ifc, fakelos)
        par = ParametroiPerasmaton(
            vathos=a.porta_vathos,
            elax_epikalypsi=a.porta_epikalypsi,
            elax_platos=a.anoigma_platos,
            elax_akalypto=a.akalypto,
            anoxi_toixou=a.anoxi_toixou,
            anoxi_kampylis=a.anoxi_kampylis,
            oxi_diadromi=tuple(x.strip() for x in a.oxi_diadromi.split(",") if x.strip()),
        )
        ap = ektelese(ifc, dxf, fakelos, nimata=a.nimata, force=a.force, par=par)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    for o in ap.anafora["orofoi"]:
        print(
            f"όροφος {o['orofos']}: {o['domatia']} δωμάτια ({o['xoris_etiketa']} χωρίς ετικέτα,"
            f" {len(o['xoris_kleisimo'])} ετικέτες χωρίς κλειστό χώρο)"
        )
    print(f"πρόσβαση: {grammi_synopsis(ap.anafora['prosvasi_synopsi'])}")
    for x in ap.anafora["prosvasi_synopsi"]["anelegkta"]:
        print(f"  εκτός ελέγχου: {x}")
    nok = ap.anafora["nok"]
    print(
        f"ΝΟΚ: {nok['xoroi_nok']} χώροι / {nok['zones_nok']} ζώνες, αποτύπωμα ίδιο πριν και μετά ({nok['prin'][:12]})"
    )
    print(f"{len(ap.domatia)} δωμάτια → {fakelos} ({ARXEIO_ANAFORAS}, {ap.anafora['ypopsifio']})")
    return 0
