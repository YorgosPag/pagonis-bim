"""Εντολή `ids` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..ids import elegxos as ids_elegxos
from ..ids import grapse as ids_grapse

ONOMA = "ids"
PERIGRAFI = "έλεγχος πληρότητας κατά buildingSMART IDS 1.0 (ifctester), ανά GlobalId (ΣΥΓ-09)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = ids_elegxos(Path(a.ifc), Path(a.kanones), a.anatheorisi)
        grammena = ids_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:  # λείπει / δεν διαβάζεται IFC ή IDS, IDS εκτός IDS 1.0, έξοδος σε public
        print(f"✗ ids: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    for p in d["prodiagrafes"]:
        print(
            f"{p['kodikos']} {p['katastasi']}: {p['onoma']} · εφαρμόσιμα {p['efarmosima']} · αποτυχίες {p['apotyxies']}"
        )
    s = d["synopsi"]
    print(
        f"{grammena[0].name}: {s['katastasi']} · προδιαγραφές {s['epityxeis']}/{s['prodiagrafes']} επιτυχείς · "
        f"στοιχεία με ελλείψεις {s['stoixeia_me_elleipseis']}/{s['stoixeia']} · sha256 {apotelesma.sha256} "
        f"→ {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    i = sub.add_parser(ONOMA, help=PERIGRAFI)
    i.add_argument("ifc", help="το μοντέλο (.ifc)")
    i.add_argument("kanones", help="οι απαιτήσεις πληροφορίας (.ids, IDS 1.0)")
    i.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    i.add_argument("--anatheorisi", help="π.χ. P03 (γράφεται στο pigi_ifc)")
    i.set_defaults(synartisi=trexe)
