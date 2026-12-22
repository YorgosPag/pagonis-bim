"""Εντολή `symfiliosi`: κατόψεις DWG (DXF) ↔ μοντέλο IFC και μητρώο διαφορών με καταστάσεις (ΣΥΜΦ-01, #251)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..symfiliosi import ARXEIO_ANAFORAS, ARXEIO_MD, ARXEIO_MITROOU, PROTYPO_DXF, symfiliose

ONOMA = "symfiliosi"
PERIGRAFI = "συμφιλίωση κατόψεων DWG (DXF) με το IFC· νέο μητρώο διαφορών με καταστάσεις (ΣΥΜΦ-01)"


def _orio(s: str) -> tuple[float, float, float, float]:
    try:
        t = tuple(float(x) for x in s.split(","))
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"--orio: αριθμοί χωρισμένοι με κόμμα: {s}") from e
    if len(t) != 4 or t[0] >= t[2] or t[1] >= t[3]:
        raise argparse.ArgumentTypeError(f"--orio: minx,miny,maxx,maxy με min < max: {s}")
    return t[0], t[1], t[2], t[3]


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("dxf_fakelos", help="φάκελος με τις κατόψεις DXF (μόνο ανάγνωση)")
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("mitroo", help="το μητρώο διαφορών (.json, μόνο ανάγνωση· δεν αντικαθίσταται ποτέ)")
    p.add_argument("exodos", help=f"φάκελος εξόδου ({ARXEIO_MITROOU}, {ARXEIO_ANAFORAS}, .md, epikalypsi_nn.png)")
    p.add_argument("--orio", type=_orio, default=None, help="πλαίσιο αποκοπής σε μέτρα: minx,miny,maxx,maxy")
    p.add_argument(
        "--dxf-protypo",
        default=PROTYPO_DXF,
        help=f"κανονική έκφραση με μία ομάδα = αριθμός ορόφου (= όνομα ορόφου στο IFC)· προεπιλογή {PROTYPO_DXF}",
    )
    p.add_argument("--tre3imo", default=None, help="κωδικός τρεξίματος (προεπιλογή: ΤΡΕΞ-ημερομηνία-ώρα)")
    nok = p.add_mutually_exclusive_group()
    nok.add_argument(
        "--xoris-nok",
        dest="nok",
        action="store_false",
        help="χωρίς σύγκριση των κατηγοριών ΝΟΚ (ημιυπαίθριοι, εξώστες, έρκερ, κλιμακοστάσιο)· τα θέματά τους "
        "μένουν ως έχουν. Προεπιλογή: συγκρίνονται με τον αλγόριθμο ΝΟΚ του γραφείου (ΣΥΜΦ-02)",
    )
    nok.add_argument("--nok", dest="nok", action="store_true", help="προεπιλογή (μένει για συμβατότητα)")
    p.set_defaults(nok=True)
    p.add_argument(
        "--nok-parametroi",
        default=None,
        help="JSON με τις παραμέτρους ΝΟΚ του έργου (KTIRIA, ARMOS_X, MODEL_BLD, MODEL_TX, AHX_STHQAIA…· μόνο "
        "ανάγνωση)· χωρίς αυτό ένα κτίριο, χωρίς στηθαία",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας εξόδου")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        fakelos = Path(a.exodos)
        if "public" in {x.casefold() for x in fakelos.resolve().parts}:
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public»")
        mitroo = Path(a.mitroo)
        if not mitroo.is_file():
            raise ValueError(f"δεν υπάρχει το μητρώο: {mitroo}")
        dxf_fakelos = Path(a.dxf_fakelos)
        if fakelos.resolve() == dxf_fakelos.resolve() or fakelos.resolve() == mitroo.resolve().parent:
            raise ValueError("ο φάκελος εξόδου πρέπει να είναι άλλος από τον φάκελο των DXF και του μητρώου")
        exodoi = [fakelos / n for n in (ARXEIO_MITROOU, ARXEIO_ANAFORAS, ARXEIO_MD)]
        eisodoi = [Path(a.ifc), mitroo]
        if any(e.exists() and i.is_file() and e.samefile(i) for e in exodoi for i in eisodoi):
            raise ValueError("η έξοδος θα έγραφε πάνω σε αρχείο εισόδου")
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        apot = symfiliose(
            dxf_fakelos,
            Path(a.ifc),
            mitroo,
            fakelos,
            orio=a.orio,
            protypo=a.dxf_protypo,
            tre3imo_id=a.tre3imo,
            nok=a.nok,
            nok_parametroi=Path(a.nok_parametroi) if a.nok_parametroi else None,
        )
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ symfiliosi: {e}", file=sys.stderr)
        return 2
    s = apot.anafora["tre3imo"]["synola"]
    print(
        f"{ARXEIO_MITROOU}: ευρήματα {s['evrimata']} · ξαναβρέθηκαν {s['vrethikan']} · νέα {s['nea']} · "
        f"επαληθεύτηκαν {s['epalitheftikan']} · εξαφανίστηκαν χωρίς απόφαση {s['exafanistikan_xoris_apofasi']} · "
        f"εκτός ελέγχου {s['ektos_elegxou']} · ΝΟΚ "
        + ("συγκρίθηκαν" if a.nok else f"αμετάβλητα {s['nok_amethikta']}")
        + f" → {fakelos}"
    )
    return 0
