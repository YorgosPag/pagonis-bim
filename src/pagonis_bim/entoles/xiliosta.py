"""Εντολή `xiliosta`: χιλιοστά συνιδιοκτησίας και δαπανών με βάση την αξία (ΧΙΛ-01, ADR-0011)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..xiliosta import diavase, markdown, symplirose, ypologise
from ..xiliosta.anafora import KATASTASEIS

ONOMA = "xiliosta"
PERIGRAFI = (
    "χιλιοστά συνιδιοκτησίας, κοινοχρήστων και ανελκυστήρα με βάση την αξία· πρόταση προς συμβολαιογράφο (ΧΙΛ-01)"
)
_APAGOREYMENOS_FAKELOS = "public"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("eisodos", help="δεδομένα ιδιοκτησιών (.json, σχήμα xiliosta_eisodos.schema.json)")
    p.add_argument(
        "--ifc", action="append", default=[], help="IFC για κτίριο, ορόφους και εμβαδά (μόνο ανάγνωση)· επαναλαμβάνεται"
    )
    p.add_argument("--json", dest="json_arxeio", default=None, help="αποτέλεσμα σε νέο αρχείο JSON")
    p.add_argument("--anafora", default=None, help="αναφορά σε νέο αρχείο Markdown (αλλιώς στην οθόνη)")
    return p


def _pigi(arxeio: Path) -> dict[str, str]:
    with arxeio.open("rb") as roi:
        return {"arxeio": arxeio.name, "sha256": hashlib.file_digest(roi, "sha256").hexdigest()}


def _exodos(onoma: str | None) -> Path | None:
    if onoma is None:
        return None
    p = Path(onoma).resolve()
    if any(m.lower() == _APAGOREYMENOS_FAKELOS for m in p.parts):
        raise ValueError(f"τα χιλιοστά είναι ιδιωτικά δεδομένα: δεν γράφονται κάτω από «{_APAGOREYMENOS_FAKELOS}»")
    if p.exists():
        raise ValueError(f"το αρχείο εξόδου υπάρχει ήδη: {p}")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        json_arxeio, anafora = _exodos(a.json_arxeio), _exodos(a.anafora)
        if json_arxeio is not None and json_arxeio == anafora:
            raise ValueError("το --json και το --anafora δείχνουν στο ίδιο αρχείο")
        arxeia = [Path(a.eisodos), *map(Path, a.ifc)]
        for x in arxeia:
            if not x.is_file():
                raise ValueError(f"δεν βρέθηκε το αρχείο: {x}")
        d = diavase(arxeia[0])
        evrimata: list[dict[str, str]] = []
        if a.ifc:
            d, evrimata = symplirose(d, arxeia[1:])
        r = {**ypologise(d, evrimata), "piges": [_pigi(x) for x in arxeia]}
        if json_arxeio is not None:
            keimeno = json.dumps(r, ensure_ascii=False, indent=1, allow_nan=False)
            json_arxeio.write_text(keimeno + "\n", encoding="utf-8", newline="\n")
        if anafora is not None:
            anafora.write_text(markdown(r), encoding="utf-8", newline="\n")
        else:
            print(markdown(r))
    except OverflowError:
        print("✗ αποτέλεσμα εκτός ορίων: κάποιος αριθμός της εισόδου είναι υπερβολικά μεγάλος", file=sys.stderr)
        return 2
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    leipoun = sum(e["eidos"] == "leipei" for e in r["evrimata"])
    print(f"Χιλιοστά: {KATASTASEIS[r['katastasi']]} · {len(r['pinakes'])} πίνακες, λείπουν {leipoun} δεδομένα")
    print(r["simansi"])
    return 0 if r["katastasi"] in ("protasi", "prosorino") else 1
