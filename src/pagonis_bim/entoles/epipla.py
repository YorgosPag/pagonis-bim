"""Εντολή `epipla` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..epipla import epipla as epipla_ektelesi

ONOMA = "epipla"
PERIGRAFI = "έπιπλα και φρεάτια της προμελέτης (DXF) → νέο IFC, ένδειξη PROTASI (ΕΠΙΠ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = epipla_ektelesi(Path(a.dxf), Path(a.ifc), Path(a.exodos), orofos=a.orofos, monada_dxf=a.monada_dxf)
    except (OSError, ValueError) as e:
        print(f"✗ epipla: {e}", file=sys.stderr)
        return 2
    anafora = apotelesma.arxeio.with_name("epipla.json")
    anafora.write_bytes(apotelesma.periexomeno)
    d = apotelesma.anafora
    for xoros, plithi in d["ana_xoro"].items():
        print(f"χώρος {xoros}: " + " · ".join(f"{k} {n}" for k, n in plithi.items()))
    agnosta = ", ".join(f"{a['block']} ×{a['plithos']}" for a in d["agnosta"]) or "κανένα"
    print(
        f"{apotelesma.arxeio.name}: έπιπλα {len(d['epipla'])} (χωρίς χώρο {len(d['xoris_xoro'])}) · "
        f"φρεάτια {len(d['freatia'])} · άγνωστα blocks: {agnosta} · αναφορά {anafora.name}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    ep = sub.add_parser(ONOMA, help=PERIGRAFI)
    ep.add_argument("dxf", help="η κάτοψη (.dxf, μόνο ανάγνωση)")
    ep.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    ep.add_argument("exodos", help="φάκελος εξόδου: <όνομα>_epipla.ifc + epipla.json (ποτέ κάτω από public)")
    ep.add_argument("--orofos", help="όνομα ή GlobalId του ορόφου της κάτοψης (υποχρεωτικό με > 1 ορόφους)")
    ep.add_argument("--monada-dxf", choices=["mm", "cm", "m"], help="μονάδα του DXF, αν δεν τη λέει το $INSUNITS")
    ep.set_defaults(synartisi=trexe)
