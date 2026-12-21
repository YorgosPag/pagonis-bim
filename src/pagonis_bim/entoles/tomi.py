"""Εντολή `tomi` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from ..tomi import apo_arxeio as tomi_apo_arxeio
from ..tomi import apo_parametrous as tomi_apo_parametrous
from ..tomi import grapse as tomi_grapse
from ..tomi import tome as tomi_tome

ONOMA = "tomi"
PERIGRAFI = "κατακόρυφη τομή IFC → DXF / SVG / JSON, layers Κ-036 (ΤΟΜ-02.1 / 02.2)"


def trexe(a: argparse.Namespace) -> int:
    t0 = time.perf_counter()
    try:
        if a.axonas is not None:
            if len(a.ipoloipa) != 1:
                raise ValueError("με --axonas δίνεται μόνο ο φάκελος εξόδου (χωρίς αρχείο ορισμού)")
            if a.thesi is None or a.fora is None or a.vathos is None:
                raise ValueError("με --axonas χρειάζονται και --thesi, --fora, --vathos")
            orismos = tomi_apo_parametrous(a.axonas, a.thesi, a.fora, a.vathos, a.onoma, a.klimaka or 100)
            pigi = None
            exodos = a.ipoloipa[0]
        else:
            if len(a.ipoloipa) != 2:
                raise ValueError("δώσε ορισμό τομής (.json) και φάκελο εξόδου, ή --axonas … και φάκελο εξόδου")
            orismos, pigi = tomi_apo_arxeio(Path(a.ipoloipa[0]), a.klimaka)
            exodos = a.ipoloipa[1]
        apotelesma = tomi_tome(Path(a.ifc), orismos, pigi, a.anatheorisi)
        grammena = tomi_grapse(apotelesma, Path(exodos))
    except (OSError, ValueError) as e:  # λείπει IFC / ορισμός, χαλασμένα αρχεία, έξοδος σε public
        print(f"✗ tomi: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    for layer, c in d["layers"].items():
        print(f"{layer}: γραμμές {c['grammes']} · γεμίσματα {c['gemismata']} · κείμενα {c['keimena']}")
    for k, v in d["agnosta"].items():
        print(f"άγνωστο {k}: στο μοντέλο {v['sto_montelo']}, τομή {v['tememena']}")
    print(
        f"{grammena[0].name}: {len(d['stoixeia'])} στοιχεία · {len(d['staxmes'])} στάθμες · "
        f"{d['piso']['grammes']} γραμμές πίσω (βάθος {d['piso']['vathos_m']} μ.) · "
        f"{d['katastasi']['kodikos']}/{d['katastasi']['anatheorisi']} · "
        f"sha256 {apotelesma.sha256} · {time.perf_counter() - t0:.1f} s → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    t = sub.add_parser(ONOMA, help=PERIGRAFI)
    t.add_argument("ifc", help="το μοντέλο (.ifc)")
    t.add_argument(
        "ipoloipa", nargs="+", help="[ορισμός.json (ορισμός τομής ή όψη ΤΟΜ-01)] φάκελος-εξόδου (ποτέ public)"
    )
    t.add_argument("--axonas", choices=["x", "y"], help="επίπεδο κάθετο στον άξονα x|y του IFC (αντί για ορισμό)")
    t.add_argument("--thesi", type=float, help="θέση του επιπέδου στον άξονα, σε μέτρα")
    t.add_argument("--fora", choices=["+", "-"], help="Direction: προς το μέρος που ΔΕΝ φαίνεται")
    t.add_argument("--vathos", type=float, help="βάθος σε μέτρα: ως πού σχεδιάζεται ό,τι φαίνεται πίσω (A-SECT-MBND)")
    t.add_argument("--onoma", default="A-A", help="όνομα τομής (προεπιλογή A-A)")
    t.add_argument("--klimaka", type=int, help="παρονομαστής κλίμακας (προεπιλογή 100)")
    t.add_argument("--anatheorisi", default="P01", help="αναθεώρηση P01 … P99 (κατάσταση S0, ISO 19650)")
    t.set_defaults(synartisi=trexe)
