"""Κατάλογοι τύπων ανελκυστήρα (ΑΝΕΛ-01, #348): φόρτωση, επικύρωση σχήματος και πηγών, τύπος EN 81-70.

Ο κατάλογος είναι δεδομένα **κατασκευαστή** (βιβλιοθήκη τύπων, όπως ένα type catalog), όχι δεδομένα κτιρίου (Κ-099):
το κτίριο μετριέται από το IFC και η επιλογή γράφεται στο IFC. Κάθε τύπος και κάθε οικογένεια δείχνει πηγή που
υπάρχει στο `pigis`· αλλιώς ο κατάλογος απορρίπτεται.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


@cache
def _elegktis() -> Draft202012Validator:
    keimeno = resources.files(__package__).joinpath("sxhmata", "katalogos.schema.json").read_text(encoding="utf-8")
    return Draft202012Validator(json.loads(keimeno))


@cache
def parametroi() -> dict[str, Any]:
    """Οι παράμετροι του ανελκυστήρα (ΠΑΡ-01): μόνο οι τιμές· οι πηγές μένουν στο αρχείο."""
    d: dict[str, dict[str, Any]] = json.loads(
        resources.files(__package__).joinpath("parametroi.json").read_text(encoding="utf-8")
    )
    return {k: v["timi"] for k, v in d.items()}


def epikyrosi(d: dict[str, Any]) -> list[str]:
    """Σφάλματα του καταλόγου: σχήμα, πηγές που δεν υπάρχουν, οικογένειες που λείπουν, διπλά id, τύποι πόρτας."""
    lathi = [f"{'/'.join(map(str, e.absolute_path)) or '(ρίζα)'}: {e.message}" for e in _elegktis().iter_errors(d)]
    if lathi:
        return lathi
    pigis = set(d["pigis"])
    for k, o in d["oikogeneies"].items():
        if o["pigi"] not in pigis:
            lathi.append(f"oikogeneies/{k}: η πηγή {o['pigi']!r} δεν υπάρχει στο pigis")
    eidame: set[str] = set()
    for t in d["typoi"]:
        if t["id"] in eidame:
            lathi.append(f"typoi/{t['id']}: διπλό id")
        eidame.add(t["id"])
        if t["pigi"] not in pigis:
            lathi.append(f"typoi/{t['id']}: η πηγή {t['pigi']!r} δεν υπάρχει στο pigis")
        o = d["oikogeneies"].get(t["oikogeneia"])
        if o is None:
            lathi.append(f"typoi/{t['id']}: η οικογένεια {t['oikogeneia']!r} δεν υπάρχει")
        elif t["porta"]["typos"] not in o["portes_epitreptes"]:
            lathi.append(f"typoi/{t['id']}: πόρτα {t['porta']['typos']} εκτός της οικογένειας")
    return lathi


@dataclass(frozen=True)
class Typos:
    id: str
    kataskevastis: str
    oikogeneia: str
    fortio_kg: int
    atoma: int
    thalamos_w: int
    thalamos_d: int
    porta: int
    freatio_w: int
    freatio_d: int
    pit_min: int
    headroom_min: int
    taxytita_ms: float
    pigi_url: str
    en81_70: int | None


def en81_70_typos(w: int, d: int, porta: int, pin: list[dict[str, Any]] | None = None) -> int | None:
    """Ο μεγαλύτερος τύπος EN 81-70 που καλύπτει θάλαμο W×D και πόρτα (None = κανένας)."""
    kalyptei = [
        int(r["typos"])
        for r in (pin if pin is not None else parametroi()["en81_70_typoi"])
        if porta >= r["porta_min_mm"] and any(w >= a and d >= b for a, b in r["thalamos_mm"])
    ]
    return max(kalyptei, default=None)


def fortose(arxeio: Path | None = None) -> dict[str, Any]:
    """Ο κατάλογος (προεπιλογή: KLEEMANN του πακέτου), επικυρωμένος· ValueError με όλα τα σφάλματα."""
    if arxeio is None:
        keimeno = resources.files(__package__).joinpath("katalogoi", "kleemann.json").read_text(encoding="utf-8")
    else:
        keimeno = arxeio.read_text(encoding="utf-8")
    d: dict[str, Any] = json.loads(keimeno)
    lathi = epikyrosi(d)
    if lathi:
        raise ValueError("άκυρος κατάλογος ανελκυστήρων:\n  " + "\n  ".join(lathi))
    return d


def typoi(d: dict[str, Any], taxytita_ms: float, ypsos_thalamou_mm: int) -> list[Typos]:
    """Οι τύποι του καταλόγου στην ταχύτητα και το ύψος θαλάμου που ζητούνται (όσοι τα έχουν)."""
    exodos = []
    for t in d["typoi"]:
        for v in t["taxytites"]:
            hr = v["headroom_min_mm"].get(str(ypsos_thalamou_mm))
            if abs(v["ms"] - taxytita_ms) > 1e-9 or hr is None:
                continue
            w, dd, po = t["thalamos_mm"]["W"], t["thalamos_mm"]["D"], t["porta"]["anoigma_mm"]
            exodos.append(
                Typos(
                    id=t["id"],
                    kataskevastis=d["kataskevastis"],
                    oikogeneia=d["oikogeneies"][t["oikogeneia"]]["onoma"],
                    fortio_kg=t["fortio_kg"],
                    atoma=t["atoma"],
                    thalamos_w=w,
                    thalamos_d=dd,
                    porta=po,
                    freatio_w=t["freatio_mm"]["W"],
                    freatio_d=t["freatio_mm"]["D"],
                    pit_min=v["pit_min_mm"],
                    headroom_min=hr,
                    taxytita_ms=v["ms"],
                    pigi_url=d["pigis"][t["pigi"]]["url"],
                    en81_70=en81_70_typos(w, dd, po),
                )
            )
    return exodos
