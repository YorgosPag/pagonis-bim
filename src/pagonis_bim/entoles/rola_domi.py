"""Εντολή `rola-domi`: ρολά ως IfcShadingDevice SHUTTER με IfcRelAggregates προς τα μέρη, σε νέο IFC (#415)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..glb_arthroseis.arthroseis import KOURTINA_OBJECTTYPE
from ..rola_arthrosi import fortose_rythmiseis
from ..rola_domi import arxeio_anaforas, efarmose
from ..rola_domi.domi import (
    FYLLO_OBJECTTYPE,
    KOUTI_OBJECTTYPE,
    ONOMA_KOURTINAS,
    TYPOI_SKIASIS,
    TYPOS,
    TYPOS_SKIASIS,
)
from ..rola_domi.domi import ONOMA as ONOMA_ROLOU

ONOMA = "rola-domi"
PERIGRAFI = "ρολά: IfcShadingDevice SHUTTER με IfcRelAggregates προς τα μέρη τους, σε νέο IFC (ΚΙΝ-02-Γ, #415)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.rola_domi.json δίπλα)")
    p.add_argument("--rythmiseis", type=Path, help="ρυθμίσεις του rola-arthrosi (JSON): κριτήρια ρόλων και ομάδων")
    p.add_argument("--typos", default=TYPOS, help=f"PredefinedType του νέου ρολού (προεπιλογή {TYPOS})")
    p.add_argument("--onoma", default=ONOMA_ROLOU, help=f"όνομα του νέου ρολού (προεπιλογή «{ONOMA_ROLOU}»)")
    p.add_argument(
        "--typos-skiasis",
        default=TYPOS_SKIASIS,
        choices=TYPOI_SKIASIS,
        help=f"Pset_ShadingDeviceCommon.ShadingDeviceType (προεπιλογή {TYPOS_SKIASIS})",
    )
    p.add_argument(
        "--mixaniko",
        choices=("nai", "oxi"),
        help="Pset_ShadingDeviceCommon.MechanicalOperated (μοτέρ: nai / oxi)· χωρίς τιμή δεν γράφεται",
    )
    p.add_argument(
        "--onoma-kourtinas",
        default=ONOMA_KOURTINAS,
        help=f"όνομα του κόμβου κουρτίνας ({{rolo}} = όνομα ρολού· προεπιλογή «{ONOMA_KOURTINAS}», #428)",
    )
    p.add_argument(
        "--fyllo-objecttype",
        default=FYLLO_OBJECTTYPE,
        help=f"ObjectType των φυλλαρακιών κάτω από τον κόμβο (προεπιλογή {FYLLO_OBJECTTYPE}, #428)",
    )
    p.add_argument(
        "--kourtina-objecttype",
        default=KOURTINA_OBJECTTYPE,
        help=f"ObjectType της κουρτίνας (κόμβος ή ένα σώμα· προεπιλογή {KOURTINA_OBJECTTYPE}, #429)",
    )
    p.add_argument(
        "--kouti-objecttype",
        default=KOUTI_OBJECTTYPE,
        help=f"ObjectType του κουτιού (προεπιλογή {KOUTI_OBJECTTYPE}, #429)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        r = fortose_rythmiseis(a.rythmiseis)
        ap = efarmose(
            Path(a.ifc),
            Path(a.exodos),
            r,
            typos=a.typos,
            onoma=a.onoma,
            typos_skiasis=a.typos_skiasis,
            mixaniko=None if a.mixaniko is None else a.mixaniko == "nai",
            onoma_kourtinas=a.onoma_kourtinas,
            fyllo_objecttype=a.fyllo_objecttype,
            kourtina_objecttype=a.kourtina_objecttype,
            kouti_objecttype=a.kouti_objecttype,
            antikatastasi=a.force,
        )
        anafora = arxeio_anaforas(ap.arxeio)
        anafora.write_bytes(ap.periexomeno)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = ap.anafora["synopsi"]
    print(
        f"{ap.arxeio.name}: νέα ρολά {s['nea_rola']} · μέρη {s['meri']} · ήδη δομημένα {s['idi_domimena']}"
        f" · κόμβοι κουρτίνας {s['kombi_kourtinas']} · δηλώθηκε ρόλος σε {s['meri_dilothikan']}"
        f" · ευρήματα {s['evrimata']} · παράκαμψη {s['plithos_paraleipseon']} · αναφορά {anafora.name}"
    )
    return 0
