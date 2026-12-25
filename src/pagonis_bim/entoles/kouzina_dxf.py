"""Εντολή `kouzina-dxf` (ΚΟΥΖ-01 μέρος 1, #530): οι κουζίνες της προμελέτης από το DXF ως IfcFurniture σε ΝΕΟ IFC.

Λογική στο ``pagonis_bim.epipla.kouzina_geometria`` (αναγνώριση) και ``kouzina_ektelesi`` (εγγραφή). Το DXF και το
IFC εισόδου μόνο διαβάζονται. Γράφει ``<stem>_kouzines.ifc`` και ``kouzines.json`` στον φάκελο εξόδου.
Κωδικοί εξόδου: 0 χωρίς «προσοχή» · 1 με «προσοχή» (ακίνητο χωρίς κουζίνα κ.λπ.) · 2 σφάλμα εισόδου.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..epipla.ektelesi import MONADES
from ..epipla.kouzina_ektelesi import kouzines
from ..epipla.kouzina_geometria import Parametroi

ONOMA = "kouzina-dxf"
PERIGRAFI = (
    "κουζίνες της προμελέτης (σκέτες γραμμές DXF) ως IfcFurniture σε νέο IFC, με αναφορά ανά διαμέρισμα (ΚΟΥΖ-01)"
)
ANAFORA = "kouzines.json"

_ARITHMITIKES = (
    ("vathos", "vathos_m", "m, βάθος πάγκου (0,60· EN 1116)"),
    ("anoxi-vathous", "anoxi_vathous_m", "m, ανοχή βάθους (0,08· χωρίς πηγή)"),
    ("anoxi", "anoxi_m", "m, γραμμές που σχεδόν ενώνονται (0,02· χωρίς πηγή)"),
    ("elaxisto-mikos", "elaxisto_mikos_m", "m, ελάχιστο συνολικό μήκος κουζίνας (1,20· χωρίς πηγή)"),
    ("elaxisti-kalypsi", "elaxisti_kalypsi", "μέρος του μετώπου με τοίχο πίσω (0,5· χωρίς πηγή)"),
    ("ypsos", "ypsos_m", "m, ύψος πάγκου στο IFC (0,90· EN 1116)"),
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("dxf", help="κάτοψη της προμελέτης (.dxf, μόνο ανάγνωση)")
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("--exodos", required=True, help="φάκελος εξόδου (νέο IFC + kouzines.json· όχι κάτω από public)")
    p.add_argument("--orofos", help="όνομα ή GlobalId ορόφου (υποχρεωτικό αν το IFC έχει πολλούς)")
    p.add_argument("--monada-dxf", choices=sorted(MONADES), help="μονάδα του DXF αν το $INSUNITS λείπει")
    p.add_argument(
        "--layer-kouzinas", action="append", default=[], help="layer κουζίνας (επαναλαμβάνεται· * επιτρέπεται)"
    )
    p.add_argument("--layer-toixou", action="append", default=[], help="layer τοίχου (επαναλαμβάνεται· * επιτρέπεται)")
    p.add_argument("--elaxista-kommatia", type=int, help="ελάχιστο πλήθος κομματιών κουζίνας (2· χωρίς πηγή)")
    for opt, _, voitheia in _ARITHMITIKES:
        p.add_argument(f"--{opt}", type=float, help=voitheia)
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        fakelos = Path(a.exodos)
        if "public" in (x.lower() for x in fakelos.resolve().parts):
            raise ValueError("η έξοδος δεν γράφεται κάτω από public")
        anafora = fakelos / ANAFORA
        ifc_exodou = fakelos / f"{Path(a.ifc).stem}_kouzines.ifc"
        if (anafora.exists() or ifc_exodou.exists()) and not a.force:
            raise ValueError(f"η έξοδος υπάρχει ήδη στο {fakelos} (--force για αντικατάσταση)")
        p = Parametroi()
        if a.layer_kouzinas:
            p = replace(p, stroseis_kouzinas=tuple(a.layer_kouzinas))
        if a.layer_toixou:
            p = replace(p, stroseis_toixon=tuple(a.layer_toixou))
        if a.elaxista_kommatia is not None:
            p = replace(p, elaxista_kommatia=a.elaxista_kommatia)
        for opt, pedio, _ in _ARITHMITIKES:
            timi = getattr(a, opt.replace("-", "_"))
            if timi is not None:
                p = replace(p, **{pedio: timi})
        ap = kouzines(Path(a.dxf), Path(a.ifc), fakelos, orofos=a.orofos, monada_dxf=a.monada_dxf, p=p)
    except (ValueError, FileNotFoundError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    anafora.write_bytes(ap.periexomeno)
    d = ap.anafora
    print(
        f"{ONOMA}: όροφος {d['orofos']} · {len(d['kouzines'])} κουζίνες, "
        f"{sum(len(k['kommatia']) for k in d['kouzines'])} κομμάτια → {ap.arxeio.name}"
    )
    for k in d["kouzines"]:
        platoi = " + ".join(f"{x['platos_m']:.2f}" for x in k["kommatia"])
        print(
            f"  {k['kodikos']} {k['morfi']} {', '.join(k['akinita']) or '—'} ({k['xoros'] or 'χωρίς χώρο'}): {platoi}"
        )
    prosoxes = [x for x in d["diamerismata"] if x["katastasi"] == "prosoxi"]
    for x in prosoxes:
        print(f"  ! {x['akinito']}: {x['keimeno']}")
    for x in d["prosoxi"]:
        print(f"  ! {x['kodikos']} {x['kouzina']}: {x['keimeno']}")
    for x in d["pros_elegxo"]:
        print(f"  ? {x['kentro_m']}: {x['logos']}")
    return 1 if prosoxes or d["prosoxi"] else 0
