"""Εντολή `toixoi-elegxos`: τοίχοι με ασύνδετα κομμάτια (κριτήριο του #108, μόνο ανάγνωση).

Τυπώνει JSON: πηγή (όνομα, sha256), πλήθος τοίχων ανά όροφο, και κάθε ``IfcWall`` του οποίου το
τριγωνικό Body έχει ≥ 2 συνεκτικά κομμάτια (``toixoi.synektikotita``). Κωδικός εξόδου 1 αν βρεθεί τέτοιος τοίχος.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..dedomena3d.stathmes import orofos_tou
from ..toixoi import synektikotita

ONOMA = "toixoi-elegxos"
PERIGRAFI = "τοίχοι με ασύνδετα κομμάτια ανά όροφο → JSON, κωδικός 1 αν βρεθούν (ΤΟΙΧ-01, μόνο ανάγνωση)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    return p


def _orofos(el: Any) -> str:
    o = orofos_tou(el)
    return "—" if o is None else str(o.Name or o.GlobalId)


def _sha256(arxeio: Path) -> str:
    with arxeio.open("rb") as r:
        return hashlib.file_digest(r, "sha256").hexdigest()


def anafora(ifc: Path) -> dict[str, Any]:
    """Η αναφορά ως λεξικό (ντετερμινιστική: ίδιο IFC ⇒ ίδιο JSON)."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    evrimata = synektikotita(ifc)
    f = ifcopenshell.open(str(ifc))
    ana_orofo: dict[str, dict[str, int]] = {}
    for toixos in f.by_type("IfcWall"):
        o = ana_orofo.setdefault(_orofos(toixos), {"toixoi": 0, "me_asyndeta": 0})
        o["toixoi"] += 1
    for e in evrimata:
        orofos = _orofos(f.by_guid(e["global_id"]))
        e["orofos"] = orofos
        ana_orofo[orofos]["me_asyndeta"] += 1
    return {
        "pigi_ifc": {"arxeio": ifc.name, "sha256": _sha256(ifc)},
        "ana_orofo": dict(sorted(ana_orofo.items())),
        "toixoi_me_asyndeta": sorted(evrimata, key=lambda e: (e["orofos"], str(e["onoma"]), e["global_id"])),
    }


def trexe(a: argparse.Namespace) -> int:
    try:
        d = anafora(Path(a.ifc))
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:  # όχι IFC ⇒ 2, όχι traceback / 1
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(json.dumps(d, ensure_ascii=False, sort_keys=True, indent=1))
    return 1 if d["toixoi_me_asyndeta"] else 0
