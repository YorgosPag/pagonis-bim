"""Αναφορά BLD-04 σε markdown (ελληνικά) και JSON."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from typing import Any

from .diastavrosi import Eyrima, anamenomena_f2, diastavrose
from .pigi import Pigi

TITLOI = {
    "xoris_antistoixisi": "Χωρίς αντιστοίχιση (Κ-xxx ↔ NK_PLAN ↔ κλειδί json)",
    "diples": "Διπλές εγγραφές",
    "antifaseis": "Αντιφάσεις",
    "domi": "Δομή / σχήμα",
}


def dedomena(p: Pigi, eyrimata: list[Eyrima] | None = None) -> dict[str, Any]:
    ev = diastavrose(p) if eyrimata is None else eyrimata
    return {
        "md5": p.md5,
        "plithos": {
            "mitroo": len(p.mitroo.get("kanones", [])),
            "nk_plan": len(p.nk_plan),
            "parametroi": sum(1 for k in p.parametroi if not k.startswith("_")),
            "kanones_ergou": len(p.kanones_ergou),
        },
        "ana_kategoria": dict(Counter(e.kategoria for e in ev)),
        "eyrimata": [asdict(e) for e in ev],
        "anamenomena_f2": anamenomena_f2(p),
    }


def _pinakas(eyrimata: list[Eyrima]) -> list[str]:
    if not eyrimata:
        return ["Κανένα.", ""]
    grammes = ["| # | Πού | Τι |", "|---|---|---|"]
    grammes += [f"| {i} | {e.pou} | {e.ti.replace('|', '/')} |" for i, e in enumerate(eyrimata, 1)]
    return [*grammes, ""]


def markdown(p: Pigi, imerominia: str, eyrimata: list[Eyrima] | None = None) -> str:
    d = dedomena(p, eyrimata)
    ev = [Eyrima(**e) for e in d["eyrimata"]]
    pl = d["plithos"]
    grammes = [
        f"# ΑΠΟ VS Code — BLD-04 Κανόνες σε Python 3 από μία πηγή ({imerominia})",
        "",
        "**Εισιτήριο:** BLD-04 · **Πηγή εντολής:** `_CLAUDE\\ΠΡΟΣ_VSCODE_BLENDER_2026-12-16.md` §5",
        "**Τι διαβάστηκε:** αντίγραφο στο `pagonis-bim/vendor/c4d_snapshot/` (ποτέ το `_CLAUDE` επί τόπου). "
        "Το `neo_ktirio.py` διαβάστηκε **στατικά** (`tokenize` + `ast.literal_eval`), **χωρίς εκτέλεση**.",
        "**Οι διορθώσεις γίνονται από τον Claude στην πηγή** — εδώ μόνο αναφορά.",
        "",
        "| Αρχείο | md5 |",
        "|---|---|",
        *[f"| `{a}` | `{h}` |" for a, h in p.md5.items()],
        "",
        f"**Πλήθος:** μητρώο {pl['mitroo']} κανόνες · NK_PLAN {pl['nk_plan']} εγγραφές · "
        f"kanones_parametroi.json {pl['parametroi']} κλειδιά · KANONES_ERGOU {pl['kanones_ergou']}",
        "",
        "## Σύνοψη",
        "",
        "| Κατηγορία | Ευρήματα |",
        "|---|---|",
        *[f"| {TITLOI[k]} | {d['ana_kategoria'].get(k, 0)} |" for k in TITLOI],
        "",
    ]
    for k, titlos in TITLOI.items():
        grammes += [f"## {titlos}", "", *_pinakas([e for e in ev if e.kategoria == k])]
    f2 = d["anamenomena_f2"]
    grammes += [
        "## Αναμενόμενα (όχι ευρήματα)",
        "",
        f"NK_PLAN 1–107 που δεν είναι ακόμη στο μητρώο (μεταφορά Φ2): **{len(f2)}** εγγραφές"
        + (f" — {', '.join(f2)}." if f2 else "."),
        "",
    ]
    return "\n".join(grammes)
