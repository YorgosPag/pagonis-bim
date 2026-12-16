"""Στατική ανάγνωση αναθέσεων από αρχείο Python 2.7 (το `neo_ktirio.py` του C4D), ΧΩΡΙΣ εκτέλεση.

Το `ast` της Python 3 δεν διαβάζει ολόκληρο αρχείο Python 2 (`print x`, `exec x in y`). Ο `tokenize` όμως είναι
λεκτικός και το διαβάζει: βρίσκουμε τις αναθέσεις `ΟΝΟΜΑ = …` στην αρχή γραμμής (επίπεδο αρχείου) και περνάμε ΜΟΝΟ
το κείμενο της έκφρασης στο `ast.literal_eval` — δέχεται μόνο σταθερές (λίστες, λεξικά, πλειάδες, αριθμούς, κείμενα),
άρα τίποτα δεν εκτελείται.
"""

from __future__ import annotations

import ast
import io
import itertools
import tokenize
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Anathesi:
    onoma: str
    grammi: int  # 1-based
    timi: Any


class SfalmaAnagnosis(ValueError):
    """Η έκφραση δεν είναι σταθερά Python (literal) ή το αρχείο δεν διαβάζεται."""


def _keimeno_ekfrasis(pigi: str, arxi: tuple[int, int], telos: tuple[int, int], arxes: list[int]) -> str:
    return pigi[arxes[arxi[0] - 1] + arxi[1] : arxes[telos[0] - 1] + telos[1]]


def anatheseis(pigi: str, onomata: set[str] | frozenset[str]) -> list[Anathesi]:
    """Όλες οι αναθέσεις επιπέδου αρχείου για τα ζητούμενα ονόματα, με τη σειρά που εμφανίζονται.

    Επιστρέφει ΚΑΙ τις διπλές (το ίδιο όνομα δύο φορές) — η απόφαση για το τι σημαίνουν ανήκει στον καλούντα.
    """
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(pigi).readline))
    except (tokenize.TokenError, SyntaxError) as e:
        raise SfalmaAnagnosis(f"tokenize: {e}") from e
    arxes = [0, *itertools.accumulate(len(g) for g in pigi.splitlines(keepends=True))]
    vrethikan: list[Anathesi] = []
    for i, t in enumerate(tokens[:-2]):
        if t.type != tokenize.NAME or t.start[1] != 0 or t.string not in onomata or tokens[i + 1].string != "=":
            continue
        j = i + 2
        while tokens[j].type not in (tokenize.NEWLINE, tokenize.ENDMARKER):
            j += 1
        keimeno = _keimeno_ekfrasis(pigi, tokens[i + 2].start, tokens[j - 1].end, arxes)
        try:
            timi = ast.literal_eval(keimeno)
        except (ValueError, SyntaxError) as e:
            raise SfalmaAnagnosis(f"{t.string} (γραμμή {t.start[0]}): δεν είναι σταθερά Python — {e}") from e
        vrethikan.append(Anathesi(t.string, t.start[0], timi))
    return vrethikan
