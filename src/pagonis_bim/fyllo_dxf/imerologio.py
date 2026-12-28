"""Ημερολόγιο σχεδίασης ενός φύλλου (ΣΧΕΔ-02, ADR-0017): ό,τι ζωγράφισε το script του φύλλου, με τη σημασία του.

Το γράφει το ίδιο script που γράφει το SVG, δίπλα του, άρα το DXF βγαίνει από τις ίδιες εντολές και όχι από μετατροπή
της εικόνας. Όλες οι συντεταγμένες είναι mm φύλλου, με το y προς τα κάτω, όπως στο SVG.

{ v: 1, titlos, w, h, svg,
  parathyra: [{ klimaka, kouti: [από, έως, κάτω, πάνω] σε m, x, y, w, h, kodikos, titlos, ypotitlos }],
  stoixeia:  [{ e: "poly" | "text" | "kyklos" | "eikona", l: layer, p: παράθυρο | null, s: σημασία | null, … }],
  simasies:  [{ e: "yliko" | "diastasi" | "etiketa", l, p, … }] }

`stoixeia`: κάθε στοιχείο του SVG μία φορά, με τη σειρά του. `simasies`: όσα στοιχεία είναι μαζί ένα πράγμα.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

EKDOSI = 1
LEFKO = frozenset({"#fff", "#ffffff", "white"})
PENA_SVISTRAS_MM = 0.5  # λευκή γραμμή από τόσο και πάνω σβήνει ό,τι είναι από κάτω: δεν είναι γραμμή του σχεδίου

_PEDIA: dict[str, frozenset[str]] = {
    "poly": frozenset({"R", "kleisto", "pen", "col", "fill", "dash"}),
    "text": frozenset({"t", "x", "y", "h", "anchor", "col", "bold", "rot", "maska"}),
    "kyklos": frozenset({"x", "y", "r", "pen", "col", "fill"}),
    "eikona": frozenset({"x", "y", "w", "h", "arxeio"}),
    "yliko": frozenset({"onoma", "fill", "R", "diagrammiseis", "pen", "col"}),
    "diastasi": frozenset({"a", "b", "off", "h", "prooptikes", "arithmoi"}),
    "etiketa": frozenset({"grammes", "x", "y", "h", "vima", "anchor", "col", "odigos", "akro", "pen"}),
}
_STOIXEIA = ("poly", "text", "kyklos", "eikona")
_SIMASIES = ("yliko", "diastasi", "etiketa")


class LathosImerologiou(ValueError):
    """Το ημερολόγιο δεν διαβάζεται ολόκληρο: δεν βγαίνει DXF με κάτι να λείπει."""


def einai_lefko(xroma: str) -> bool:
    return xroma.lower() in LEFKO


def einai_svistra(q: dict[str, Any]) -> bool:
    return (
        q["e"] == "poly"
        and q["fill"] == "none"
        and einai_lefko(q["col"])
        and float(q["pen"] or 0) >= PENA_SVISTRAS_MM
        and q["s"] is None
    )


def keimeno(t: str) -> str:
    """Χωρίς τα δεσμευτικά κενά του SVG: εκεί κρατούν τον αριθμό δίπλα στη μονάδα, στο DWG χαλούν την αναζήτηση."""
    return t.replace("\u00a0", " ").replace("\u202f", " ")


def _lathi(j: dict[str, Any]) -> Iterator[str]:
    np, ns = len(j["parathyra"]), len(j["simasies"])
    for onoma, eidi in (("stoixeia", _STOIXEIA), ("simasies", _SIMASIES)):
        for i, q in enumerate(j[onoma]):
            if q.get("e") not in eidi:
                yield f"{onoma}[{i}]: άγνωστο είδος «{q.get('e')}»"
                continue
            leipoun = _PEDIA[q["e"]] - q.keys()
            if leipoun:
                yield f"{onoma}[{i}] {q['e']}: λείπουν {', '.join(sorted(leipoun))}"
            if not q.get("l"):
                yield f"{onoma}[{i}]: χωρίς layer"
            if q.get("p") is not None and not 0 <= q["p"] < np:
                yield f"{onoma}[{i}]: άγνωστο παράθυρο {q['p']}"
            if onoma == "stoixeia" and q.get("s") is not None and not 0 <= q["s"] < ns:
                yield f"{onoma}[{i}]: άγνωστη σημασία {q['s']}"
    for i, q in enumerate(j["parathyra"]):
        if not q.get("klimaka", 0) > 0:
            yield f"parathyra[{i}]: χωρίς κλίμακα"


def elegxos_sximatos(j: Any) -> dict[str, Any]:
    if not isinstance(j, dict) or j.get("v") != EKDOSI:
        raise LathosImerologiou(f"θέλει ημερολόγιο έκδοσης {EKDOSI}")
    leipoun = {"titlos", "w", "h", "parathyra", "stoixeia", "simasies"} - j.keys()
    if leipoun:
        raise LathosImerologiou(f"λείπουν: {', '.join(sorted(leipoun))}")
    lathi = list(_lathi(j))
    if lathi:
        raise LathosImerologiou("; ".join(lathi[:10]))
    return j


def diavase(arxeio: Path) -> dict[str, Any]:
    return elegxos_sximatos(json.loads(arxeio.read_text(encoding="utf-8")))
