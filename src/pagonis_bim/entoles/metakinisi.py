"""Εντολή `metakinisi`: μετακίνηση μη φερόντων στοιχείων κατά (dx, dy, dz) σε νέο IFC (ΜΕΤ-01, #305)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..metakinisi import efarmose
from ..metakinisi.metakinisi import diavase_aitimata

ONOMA = "metakinisi"
PERIGRAFI = "μετακίνηση μη φερόντων στοιχείων (με τα κουφώματά τους) από αιτήματα JSON σε νέο IFC (ΜΕΤ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το τρέχον μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("aitimata", help="λίστα αιτημάτων JSON {entoli, guid, parametroi{dx,dy,dz}, themaId}")
    p.add_argument("ifc_exodos", help="το νέο IFC (νέα αναθεώρηση WIP· δεν πρέπει να υπάρχει)")
    p.add_argument("--ekdosi", required=True, help="η νέα έκδοση, π.χ. v17 (μπαίνει στο σχόλιο)")
    p.add_argument(
        "--bcf",
        default=None,
        help="τα θέματα (.bcfzip, μόνο ανάγνωση)· υποχρεωτικό: κάθε αίτημα θέλει θέμα «Μετακίνηση»",
    )
    p.add_argument("--bcf-exodos", default=None, help="το νέο BCF (δεν πρέπει να υπάρχει)")
    p.add_argument("--json", dest="json_arxeio", default=None, help="αναφορά JSON (νέο αρχείο)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ap = efarmose(
            Path(a.ifc),
            diavase_aitimata(Path(a.aitimata)),
            Path(a.ifc_exodos),
            a.ekdosi,
            Path(a.bcf) if a.bcf else None,
            Path(a.bcf_exodos) if a.bcf_exodos else None,
            Path(a.json_arxeio) if a.json_arxeio else None,
        )
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    for x in ap.aporrifthikan:
        print(f"ΑΠΟΡΡΙΦΘΗΚΕ {x['globalid']}: {x['logos']}")
    for x in ap.thelei_apofasi:
        print(f"ΘΕΛΕΙ ΑΠΟΦΑΣΗ ΓΙΩΡΓΟΥ / ΣΤΑΤΙΚΟΥ {x['globalid']}: {x['logos']}")
    for y in ap.anamoni_epivevaiosis:
        print(f"ΑΝΑΜΟΝΗ ΕΠΙΒΕΒΑΙΩΣΗΣ {y['globalid']}: σίγουρα {y['megethos_m']:.2f} m; (θέμα {y['themaId']})")
    for en in ap.enoseis:
        print(f"ΕΝΩΣΗ {en['toixos']} {en['akri']}: {en['metatopisi_m']:+.4f} m (λόγω του {en['logo_tou']})")
    for z in ap.xoroi:
        print(f"ΧΩΡΟΣ {z['onoma'] or z['globalid']}: {z['emvado_prin_m2']} → {z['emvado_meta_m2']} m²")
    for p in ap.proeidopoiiseis:
        print(p)
    for ev in ap.eurimata:
        print(ev)
    print(
        f"{len(ap.metakinithikan)} μετακινήθηκαν, {len(ap.thelei_apofasi)} θέλουν απόφαση, "
        f"{len(ap.aporrifthikan)} απορρίφθηκαν, {len(ap.anamoni_epivevaiosis)} σε αναμονή, "
        f"{len(ap.eurimata)} ευρήματα"
    )
    return 1 if (ap.thelei_apofasi or ap.eurimata or ap.aporrifthikan or ap.anamoni_epivevaiosis) else 0
