"""Εντολή `anaptygmata`: οι τέσσερις εσωτερικές όψεις (Α/Β/Γ/Δ) ενός IfcSpace από το IFC (ΣΧΕ-01, #66).

Λογική στο ``pagonis_bim.anaptygmata`` (μηχανή τομών ΤΟΜ-02). Γράφει ``anaptygma_<χώρος>_<A|B|G|D>.dxf`` / ``.svg``,
``anaptygmata_<χώρος>.json`` και ``.json.sha256`` (τελευταίο). Το IFC μόνο διαβάζεται.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

ONOMA = "anaptygmata"
PERIGRAFI = "αναπτύγματα τοίχων χώρου (όψεις Α/Β/Γ/Δ) από το IFC → DXF / SVG / JSON (ΣΧΕ-01, #66)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("--xoros", required=True, help="IfcSpace: όνομα ή GlobalId (διπλό όνομα ⇒ δώσε GlobalId)")
    p.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    p.add_argument("--klimaka", type=int, choices=(50, 100), default=50, help="κλίμακα 1:N (προεπιλογή 50)")
    p.add_argument("--vathos", type=float, default=0.05, help="βάθος μέσα στον τοίχο σε μ. (0 < β ≤ 0,5· 0,05)")
    p.add_argument("--anatheorisi", default="P01", help="P01 … P99 (κατάσταση S0, ISO 19650· προεπιλογή P01)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση αρχείων που υπάρχουν ήδη στον φάκελο")
    return p


def trexe(a: argparse.Namespace) -> int:
    x = importlib.import_module("pagonis_bim.anaptygmata.anaptygmata")
    try:
        ifc = Path(a.ifc)
        apotelesma = x.exagogi(ifc, a.xoros, klimaka=a.klimaka, vathos=a.vathos, anatheorisi=a.anatheorisi)
        fakelos = Path(a.exodos)
        exodoi = [fakelos / n for n in sorted(apotelesma.sxedia)]
        exodoi += [fakelos / f"{apotelesma.basi}.json", fakelos / f"{apotelesma.basi}.json.sha256"]
        if any(e.exists() and e.samefile(ifc) for e in exodoi):
            raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {ifc} (ούτε με --force)")
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        grammena = x.grapse(apotelesma, fakelos)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:  # όχι IFC ⇒ 2, όχι traceback
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    opseis = " · ".join(f"{o['onoma']} {o['mikos_cm']} εκ. ({len(o['anoigmata'])} ανοίγματα)" for o in d["opseis"])
    xoros = d["xoros"]["onoma"] or d["xoros"]["globalid"]
    print(
        f"{grammena[-2].name}: χώρος {xoros} · ύψος {d['xoros']['ypsos_cm']} εκ. · {opseis}"
        f" · 1:{d['klimaka']} · sha256 {apotelesma.sha256} → {grammena[-2].parent}"
    )
    for anafora in d["anafores"]:
        print(f"⚠ {anafora['kodikos']}: {anafora['keimeno']}")
    return 0
