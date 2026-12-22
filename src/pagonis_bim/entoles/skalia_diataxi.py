"""Εντολή `skalia-diataxi`: διάταξη ευθέος σκέλους μέσα σε δοσμένο περίγραμμα, κατά Κτιριοδομικό 2023 (ΣΚΑΛ-01)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ..skalia import KANONES, PIGI, diavase_perigramma, lyse

ONOMA = "skalia-diataxi"
PERIGRAFI = "διάταξη σκαλιών μέσα σε δοσμένο περίγραμμα σκάλας κατά Κτιριοδομικό 2023 (ΣΚΑΛ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("--ypsos", type=float, required=True, help="ύψος δαπέδου σε δάπεδο, m")
    p.add_argument("--mikos", type=float, help="μήκος περιγράμματος σκάλας, m")
    p.add_argument("--platos", type=float, help="πλάτος περιγράμματος σκάλας, m")
    p.add_argument("--dxf", help="αντί για --mikos/--platos: DXF με το περίγραμμα (μία κλειστή πολυγραμμή)")
    p.add_argument("--stroma", help="στρώμα του DXF με το περίγραμμα (μαζί με --dxf)")
    p.add_argument("--monada", choices=("m", "cm", "mm"), default="m", help="μονάδα του DXF (προεπιλογή m)")
    p.add_argument("--anafora", help="γράφει την αναφορά JSON σε αυτό το αρχείο")
    p.add_argument("--force", action="store_true", help="αντικατάσταση αναφοράς που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    mikos, platos, perigramma = a.mikos, a.platos, None
    try:
        if a.dxf:
            if not a.stroma or mikos is not None or platos is not None:
                raise ValueError("το --dxf θέλει --stroma και δεν συνδυάζεται με --mikos/--platos")
            perigramma = diavase_perigramma(Path(a.dxf), a.stroma, a.monada)
            mikos, platos = perigramma.mikos, perigramma.platos
        elif mikos is None or platos is None:
            raise ValueError("δώσε είτε --mikos και --platos είτε --dxf με --stroma")
        lysi = lyse(ypsos_orofou=a.ypsos, mikos=mikos, platos=platos)
    except ValueError as e:
        print(f"✗ skalia-diataxi: {e}", file=sys.stderr)
        return 2
    d = lysi.diataxi
    anafora: dict[str, Any] = {
        "pigi": PIGI,
        "eisodos": {"ypsos": a.ypsos, "mikos": mikos, "platos": platos},
        "perigramma": None
        if perigramma is None
        else {
            "dxf": a.dxf,
            "stroma": a.stroma,
            "monada": a.monada,
            "emvado": round(perigramma.emvado, 4),
            "orthogonio": perigramma.orthogonio,
        },
        "kanones": {k: v for k, v in vars(KANONES).items()},
        "lysi": None
        if d is None
        else {
            "rixtia": d.rixtia,
            "ypsos": round(d.ypsos, 5),
            "patima": round(d.patima, 5),
            "mikos_skalas": round(d.mikos_skalas, 5),
            "dipli_synolo": round(2 * d.ypsos + d.patima, 5),
        },
        "eidopoiisi": lysi.eidopoiisi,
    }
    if a.anafora:
        out = Path(a.anafora)
        if out.exists() and not a.force:
            print(f"✗ skalia-diataxi: η αναφορά υπάρχει ήδη: {out} (--force για αντικατάσταση)", file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if d is None:
        print(f"✗ {lysi.eidopoiisi}")
        return 1
    print(
        f"{d.rixtia} ρίχτια × {d.ypsos * 100:.2f} cm · πάτημα {d.patima * 100:.2f} cm · "
        f"2Υ+Π {(2 * d.ypsos + d.patima) * 100:.1f} cm · μήκος σκάλας {d.mikos_skalas:.3f} m ({PIGI})"
    )
    return 0
