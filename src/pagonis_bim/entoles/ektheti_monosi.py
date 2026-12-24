"""Εντολή `ektheti-monosi` (ΘΠ-01, #91): μόνωση χωρίς τελική στρώση και πίνακας εξωστών, από το IFC.

Λογική στο ``pagonis_bim.keluphos.ektheti``. Το IFC μόνο διαβάζεται· γράφει ``ektheti_monosi.json`` / ``.md``
και ``.sha256`` στον φάκελο εξόδου (ποτέ κάτω από «public»).
Κωδικοί εξόδου: 0 χωρίς εύρημα · 1 με εκτεθειμένη μόνωση (THP-EKTHETI) · 2 σφάλμα εισόδου / εξόδου.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

from ..keluphos.ektheti import ARXEIO, ARXEIO_MD, exagogi

ONOMA = "ektheti-monosi"
PERIGRAFI = "μόνωση (EPS, XPS, πετροβάμβακας) χωρίς τελική στρώση και πίνακας εξωστών, από το IFC (ΘΠ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (ektheti_monosi.json / .md + .sha256)")
    p.add_argument("--anatheorisi", help="αναθεώρηση του μοντέλου (π.χ. P11), γράφεται στην αναφορά")
    return p


def grapse(fakelos: Path, ifc: Path, arxeia: dict[str, bytes]) -> list[Path]:
    """Γράφει τα αρχεία και ένα ``.sha256`` για το καθένα· αρνείται «public» και το ίδιο το IFC."""
    if "public" in {x.lower() for x in fakelos.resolve().parts}:
        raise ValueError("ο φάκελος εξόδου δεν μπορεί να είναι μέσα σε «public»")
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena = []
    for onoma, periexomeno in arxeia.items():
        p = fakelos / onoma
        if p.resolve() == ifc.resolve():
            raise ValueError("η αναφορά πρέπει να είναι άλλο αρχείο από το IFC (το IFC μόνο διαβάζεται)")
        p.write_bytes(periexomeno)
        (fakelos / f"{onoma}.sha256").write_text(f"{hashlib.sha256(periexomeno).hexdigest()}  {onoma}\n", "utf-8")
        grammena.append(p)
    return grammena


def trexe(a: argparse.Namespace) -> int:
    ifc = Path(a.ifc)
    try:
        d, js, md = exagogi(ifc, a.anatheorisi)
        grapse(Path(a.exodos), ifc, {ARXEIO: js, ARXEIO_MD: md})
    except (OSError, ValueError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = d["synopsi"]
    xoris = [x for x in d["exostes"] if not x["teliki_strosi"]]
    print(
        f"{ONOMA}: {s['stoixeia']} στοιχεία, μόνωση {s['stoixeia_monosis']} · εκτεθειμένη μόνωση {s['ektheti']} "
        f"περιοχές · εξώστες {s['exostes']} (χωρίς τελική στρώση {len(xoris)}) · {Path(a.exodos) / ARXEIO}"
    )
    for ev in d["evrimata"]:
        print(f"  ✗ THP-EKTHETI {ev['global_id']}: {ev['keimeno']}")
    return 1 if d["evrimata"] else 0
