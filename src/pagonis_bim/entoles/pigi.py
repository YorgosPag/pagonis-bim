"""Εντολή `pigi`: λήψη επίσημου εγγράφου (φορέας + Εθνικό Τυπογραφείο) με αντίγραφο, Wayback και εγγραφή (ΠΗΓ-01)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..pigi.elegxos import lipsi_diktyou
from ..pigi.lipsi import lipsi_eggrafis, wayback_diktyou
from .pigi_elegxos import PROEPILOGI

ONOMA = "pigi"
PERIGRAFI = "κατεβάζει επίσημο έγγραφο + πράξη ισχύος (ΦΕΚ), κρατά αντίγραφο και στιγμιότυπο Wayback (ΠΗΓ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("url", help="https διεύθυνση του πλήρους κειμένου στον φορέα (π.χ. web.tee.gr)")
    p.add_argument("--kwdikos", required=True, help="π.χ. TOTEE-2412-86")
    p.add_argument("--titlos", required=True)
    p.add_argument("--foreas", required=True)
    p.add_argument("--ekdosi", help="έκδοση / αριθμός (αν λείπει: null)")
    p.add_argument("--egkrisi-apo", required=True, help="ποιος ενέκρινε τη λήψη")
    p.add_argument("--egkrisi-anafora", required=True, help="πού δόθηκε η έγκριση (π.χ. σχόλιο εισιτηρίου)")
    p.add_argument("--antigrafa", required=True, help="φάκελος αντιγράφων στα δεδομένα του γραφείου (ΕΚΤΟΣ git)")
    p.add_argument("--fakelos", default=str(PROEPILOGI), help="φάκελος εγγραφών (mitroo/piges)")
    fek = p.add_argument_group("πράξη ισχύος: ή ΦΕΚ ή ρητά «δεν δημοσιεύθηκε»")
    fek.add_argument("--fek-url", help="https διεύθυνση του ΦΕΚ στο et.gr / search.et.gr")
    fek.add_argument("--fek-arithmos")
    fek.add_argument("--fek-teuxos")
    fek.add_argument("--fek-imerominia", help="ΕΕΕΕ-ΜΜ-ΗΗ")
    fek.add_argument("--den-fek-pou", help="πού βρέθηκε το έγγραφο, αν δεν έχει ΦΕΚ")
    return p


def trexe(a: argparse.Namespace) -> int:
    meta: dict[str, Any] = {
        "kwdikos": a.kwdikos,
        "titlos": a.titlos,
        "foreas": a.foreas,
        "ekdosi": a.ekdosi,
        "egkrisi_lipsis": {"apo": a.egkrisi_apo, "anafora": a.egkrisi_anafora},
    }
    fek = (a.fek_url, a.fek_arithmos, a.fek_teuxos, a.fek_imerominia)
    if all(fek) and not a.den_fek_pou:
        praxi: dict[str, Any] = {
            "url": a.fek_url,
            "fek": {"arithmos": a.fek_arithmos, "teuxos": a.fek_teuxos, "imerominia": a.fek_imerominia},
        }
    elif a.den_fek_pou and not any(fek):
        praxi = {"den_fek": "δεν δημοσιεύθηκε σε ΦΕΚ", "pou_vrethike": a.den_fek_pou}
    else:
        print("✗ pigi: δώσε ή και τα τέσσερα --fek-* ή μόνο --den-fek-pou", file=sys.stderr)
        return 2
    try:
        eggrafi, minymata = lipsi_eggrafis(
            meta=meta,
            url_keimenou=a.url,
            praxi=praxi,
            fakelos_eggrafon=Path(a.fakelos),
            fakelos_antigrafon=Path(a.antigrafa),
            lipsi=lipsi_diktyou,
            wayback=wayback_diktyou,
        )
    except (OSError, ValueError) as e:
        print(f"✗ pigi: {e}", file=sys.stderr)
        return 2
    for m in minymata:
        print(m, file=sys.stderr)
    print(f"{'✓' if not minymata else '!'} pigi: γράφτηκε η εγγραφή {eggrafi}")
    return 1 if minymata else 0
