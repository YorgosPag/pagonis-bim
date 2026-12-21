"""Εντολή `fora` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..fora import elegxos as fora_elegxos
from ..fora import elegxos_glb as fora_elegxos_glb

ONOMA = "fora"
PERIGRAFI = "φορά τριγώνων / κάθετες προς τα έξω: έλεγχος IFC ή GLB, διόρθωση IFC (ΦΟΡΑ-01)"


def trexe(a: argparse.Namespace) -> int:
    montelo = Path(a.montelo)
    diorthosi = Path(a.diorthosi) if a.diorthosi else None
    try:
        if montelo.suffix.lower() == ".glb":
            if diorthosi is not None:
                raise ValueError("το GLB μόνο ελέγχεται· η διόρθωση γίνεται στο IFC και το GLB ξαναβγαίνει")
            apotelesma = fora_elegxos_glb(montelo)
        else:
            apotelesma = fora_elegxos(montelo, diorthosi)
        if a.anafora:
            Path(a.anafora).write_bytes(apotelesma.periexomeno)
        elif apotelesma.arxeio is not None:
            apotelesma.arxeio.with_name(apotelesma.arxeio.name + ".fora.json").write_bytes(apotelesma.periexomeno)
    except (OSError, ValueError) as e:
        print(f"✗ fora: {e}", file=sys.stderr)
        return 2
    d = apotelesma.anafora
    for st in d["stoixeia"]:
        print(
            f"{st['global_id']} {st['onoma']}: τρίγωνα {st['trigona']} · αντιστροφές {st['antistrofes']} · "
            f"συγκρούσεις {st['sygkrouseis']} · ακμές >2 τριγώνων {st['pollaples_akmes']} · "
            f"όγκος {st['ogkos_prin']} → {st['ogkos_meta']}"
        )
    s = d["synopsi"]
    print(
        f"{montelo.name}: με πρόβλημα {s['me_provlima']} · αντιστροφές {s['antistrofes']} · μένουν {s['apomenoun']}"
        + (f" · νέο {apotelesma.arxeio.name}" if apotelesma.arxeio is not None else "")
    )
    return 1 if apotelesma.lathos else 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    fr = sub.add_parser(ONOMA, help=PERIGRAFI)
    fr.add_argument("montelo", help="το μοντέλο (.ifc ή .glb, μόνο ανάγνωση)")
    fr.add_argument("--diorthosi", help="νέο IFC με διορθωμένη φορά (+ αναφορά <όνομα>.fora.json δίπλα)")
    fr.add_argument("--anafora", help="αναφορά JSON (προεπιλογή: δίπλα στο νέο IFC· στον έλεγχο, καμία)")
    fr.set_defaults(synartisi=trexe)
