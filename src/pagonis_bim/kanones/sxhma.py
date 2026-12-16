"""Επικύρωση των kanones_mitroo.json / kanones_parametroi.json με JSON Schema (Draft 2020-12, BLD-07).

Τα σχήματα ζουν μέσα στο πακέτο (`kanones/sxhmata/*.schema.json`). Τα ευρήματα είναι κείμενα της μορφής
«Κ-086 · katastasi: …» (για το μητρώο ο κανόνας ονομάζεται με τον κωδικό του, όχι με τη θέση του στον πίνακα).
"""

from __future__ import annotations

import json
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

SXHMATA = {
    "kanones_mitroo.json": "kanones_mitroo.schema.json",
    "kanones_parametroi.json": "kanones_parametroi.schema.json",
}


@cache
def sxhma(onoma_arxeiou: str) -> dict[str, Any]:
    """Το σχήμα για ένα από τα δύο αρχεία (KeyError για άλλο όνομα)."""
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMATA[onoma_arxeiou]).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def _thesi(dedomena: object, sfalma: ValidationError) -> str:
    """Αναγνώσιμη θέση: «Κ-086 · katastasi» αντί για «$.kanones[9].katastasi»."""
    diadromi = list(sfalma.absolute_path)
    if len(diadromi) >= 2 and diadromi[0] == "kanones" and isinstance(dedomena, dict):
        kanones = dedomena.get("kanones")
        if isinstance(kanones, list) and isinstance(diadromi[1], int) and diadromi[1] < len(kanones):
            kanonas = kanones[diadromi[1]]
            kwdikos = kanonas.get("kwdikos") if isinstance(kanonas, dict) else None
            onoma = kwdikos if isinstance(kwdikos, str) else f"kanones[{diadromi[1]}]"
            ypoloipo = ".".join(str(x) for x in diadromi[2:])
            return f"{onoma} · {ypoloipo}" if ypoloipo else onoma
    return sfalma.json_path


def epikyrosi(onoma_arxeiou: str, dedomena: object) -> list[str]:
    """Τα ευρήματα (κενή λίστα = έγκυρο), ταξινομημένα για σταθερή αναφορά."""
    elegktis = Draft202012Validator(sxhma(onoma_arxeiou))
    return sorted(f"{_thesi(dedomena, e)}: {e.message}" for e in elegktis.iter_errors(dedomena))


def epikyrosi_fakelou(fakelos: Path) -> dict[str, list[str]]:
    """Επικύρωση και των δύο αρχείων ενός φακέλου (π.χ. του αντιγράφου vendor/c4d_snapshot)."""
    return {
        onoma: epikyrosi(onoma, json.loads((Path(fakelos) / onoma).read_text(encoding="utf-8"))) for onoma in SXHMATA
    }
