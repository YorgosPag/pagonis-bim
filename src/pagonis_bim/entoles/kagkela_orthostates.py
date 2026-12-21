"""Εντολή `kagkela-orthostates`: ορθοστάτες κάγκελου («Γ»), διόρθωση σε νέο IFC (ΚΑΓ-01, #180)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..kagkela.orthostates import AKRI_MIN_M, arxeio_anaforas, orthostates

ONOMA = "kagkela-orthostates"
PERIGRAFI = "ορθοστάτες κάγκελου: κόψιμο στην κουπαστή, ελεύθερη άκρη, απόσταση από την άκρη, σε νέο IFC (ΚΑΓ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ <όνομα>.orthostates.json και .orthostates.svg δίπλα)")
    p.add_argument("--global-id", action="append", default=[], help="μόνο αυτό το κάγκελο ή μέρος· επαναλαμβάνεται")
    p.add_argument("--akri", type=float, default=AKRI_MIN_M, help="ελάχιστη απόσταση βάσης από την άκρη (μ.)")
    p.add_argument("--xoris-metakinisi", action="store_true", help="μόνο αναφορά για την άκρη, χωρίς μετακίνηση")
    p.add_argument(
        "--os-tin-plaka",
        action="store_true",
        help="ο ορθοστάτης που μπαίνει στην πλάκα κόβεται στην κάτω παρειά της (αντί για το ύψος της κουπαστής)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς / όψης) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = orthostates(
            Path(a.ifc),
            Path(a.exodos),
            a.global_id,
            a.akri,
            not a.xoris_metakinisi,
            a.force,
            os_plaka=a.os_tin_plaka,
        )
        anafora = arxeio_anaforas(apotelesma.arxeio)
        anafora.write_bytes(apotelesma.periexomeno)
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ kagkela-orthostates: {e}", file=sys.stderr)
        return 2
    d = apotelesma.anafora
    for g in d["orthostates"]:
        if g["prin"]["evrimata"]:
            meta = g["meta"]["evrimata"] if g["meta"] else "—"
            print(f"{g['orthostatis']} {g['onoma']}: {g['prin']['evrimata']} → {meta} · {g['allages']} {g['aities']}")
    s = d["synopsi"]
    print(
        f"{apotelesma.arxeio.name}: ορθοστάτες {s['orthostates']} · με σφάλμα {s['me_sfalma_prin']} → "
        f"{s['me_sfalma_meta']} · διορθώθηκαν: {s['diorthothikan']} · παράκαμψη {s['parakampsi']} · "
        f"αναφορά {anafora.name} · όψη {d['opsi']['arxeio']}"
    )
    return 0
