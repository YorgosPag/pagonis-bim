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
# Λεπτομέρεια δέκα φορές πιο μεγεθυμένη από το φύλλο χάνεται μέσα στο κουτί της: από εκεί και πέρα το φύλλο παίρνει
# μικρότερη κλίμακα και οι πιο μικρές κλίμακες πάνε δίπλα του.
MEGISTI_ANISOTITA = 10.0
PERITHORIO = 2.0  # mm χαρτιού γύρω από μια λεπτομέρεια
_TOU_FYLLOU = ("ANNO-TTLB", "ANNO-LEGN")  # πινακίδα και υπόμνημα δεν ανήκουν ποτέ σε λεπτομέρεια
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
    return _me_leptomereies(j)


def klimaka_fyllou(j: dict[str, Any]) -> float:
    """Η κλίμακα που έχει ολόκληρο το φύλλο στο model space."""
    K = [float(q["klimaka"]) for q in j["parathyra"]]
    return max((k for k in K if k <= MEGISTI_ANISOTITA * min(K)), default=1.0)


def simeia(q: dict[str, Any]) -> list[tuple[float, float]]:
    """Τα σημεία ενός στοιχείου σε mm φύλλου. Του κειμένου μόνο η αρχή του."""
    if q["e"] == "poly":
        return [(x, y) for r in q["R"] for x, y in r]
    if q["e"] == "eikona":
        return [(q["x"], q["y"]), (q["x"] + q["w"], q["y"] + q["h"])]
    r = q["r"] if q["e"] == "kyklos" else 0.0
    return [(q["x"] - r, q["y"] - r), (q["x"] + r, q["y"] + r)]


def _me_leptomereies(j: dict[str, Any]) -> dict[str, Any]:
    """Σκόρπιο στοιχείο (χωρίς παράθυρο και σημασία) που είναι ολόκληρο μέσα στο κουτί μιας λεπτομέρειας με άλλη κλίμακα
    από το φύλλο ανήκει σε αυτήν. Αλλιώς η λεπτομέρεια μετακινείται ή μικραίνει και το κείμενό της μένει ορφανό."""
    K = klimaka_fyllou(j)
    P = [(i, w) for i, w in enumerate(j["parathyra"]) if float(w["klimaka"]) != K]

    def leptomereia(q: dict[str, Any]) -> int | None:
        S = simeia(q)
        for i, w in P:
            x0, y0 = w["x"] - PERITHORIO, w["y"] - PERITHORIO
            x1, y1 = w["x"] + w["w"] + PERITHORIO, w["y"] + w["h"] + PERITHORIO
            if S and all(x0 <= x <= x1 and y0 <= y <= y1 for x, y in S):
                return i
        return None

    S = [
        {**q, "p": leptomereia(q)} if q.get("p") is q.get("s") is None and not q["l"].endswith(_TOU_FYLLOU) else q
        for q in j["stoixeia"]
    ]
    return {**j, "stoixeia": S}


def diavase(arxeio: Path) -> dict[str, Any]:
    return elegxos_sximatos(json.loads(arxeio.read_text(encoding="utf-8")))
