"""Εντολή `themata-bcf`: τα ``themata`` μιας σελίδας μελέτης → **νέο** BCF 3.0 (ΜΕΛ-ΘΕΜ-BCF, #450)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ..meleti import elegxoi
from ..meleti import themata as thm
from ..meleti.paragogi import Plaisio, parametroi

ONOMA = "themata-bcf"
PERIGRAFI = (
    "τα θέματα (themata) μιας σελίδας μελέτης JSON ως νέο BCF 3.0, για μεταφορά σε άλλο εργαλείο"
    " (ποτέ πάνω σε υπάρχον αρχείο)· το αντίστροφο της meleti-akiniton --bcf-thematon"
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("selida", help="JSON μελέτης (<ακίνητο>.json, μόνο ανάγνωση)")
    p.add_argument("exodos", help="νέο αρχείο .bcf (δεν γράφεται πάνω σε υπάρχον)")
    p.add_argument(
        "--z-orofou",
        type=float,
        default=None,
        help="στάθμη δαπέδου του ορόφου της σελίδας (m, άξονες IFC)· τα ύψη του themata μετρούν από εκεί",
    )
    p.add_argument("--parametroi", default=None, help="JSON με αλλαγές στις παραμέτρους (ΠΑΡ-01: plaisio)")
    p.add_argument(
        "--ana-aitia",
        action="store_true",
        help="αντί για τα themata: ένα θέμα ανά κωδικό ελέγχου από τα evrimata, με όλα τα στοιχεία στο viewpoint",
    )
    p.add_argument("--katastasi", default="Open", help="TopicStatus των νέων θεμάτων (προεπιλογή: Open)")
    return p


def _json(p: Path) -> dict[str, Any]:
    d = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        raise ValueError(f"το {p} δεν είναι αντικείμενο JSON")
    return d


def trexe(a: argparse.Namespace) -> int:
    try:
        selida, exodos = Path(a.selida), Path(a.exodos)
        if exodos.exists():
            raise ValueError(f"δεν γράφεται πάνω σε υπάρχον αρχείο: {exodos}")
        d = _json(selida)
        if a.ana_aitia:
            nea = elegxoi.themata_ana_aitia(d, a.katastasi)
        else:
            if a.z_orofou is None:
                raise ValueError("το --z-orofou είναι υποχρεωτικό (εκτός από το --ana-aitia)")
            par = parametroi(_json(Path(a.parametroi)) if a.parametroi else None)
            nea = thm.apo_selida(d, Plaisio(par["plaisio"]), a.z_orofou, a.katastasi)
        if not nea:
            raise ValueError(f"η σελίδα {selida.name} δεν έχει θέματα προς εξαγωγή")
        elegxoi.grapse_bcf(nea, exodos)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    print(f"{len(nea)} θέματα → {exodos}")
    return 0
