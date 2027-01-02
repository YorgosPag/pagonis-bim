"""Οι τοπικές τιμές του γραφείου στη θέση των συμβόλων του μητρώου (ΚΑΘΟΛ-02, ADR-0015).

Το repository είναι δημόσιο, άρα το `mitroo/` γράφει `<ΕΡΓΟ>`, `<ERGO>`, `<έργο>`, `<ΠΡΟΣΩΠΟ_n>`, `TX`, `TZ`. Ο
συγχρονισμός προς το `_CLAUDE` βάζει στη θέση τους τις τιμές του `%LOCALAPPDATA%\\Pagonis\\ergo.json`, κλειδί
`mitroo_times` (σύμβολο → τιμή). Τιμή που λείπει: μένει το σύμβολο και γράφεται το όνομά του. Καμία τιμή δεν τυπώνεται.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from .apothiki import Kanonas, Mitroo

KLEIDI = "mitroo_times"
# ολόκληρη λέξη: όχι μέσα στο MODEL_TX
SYMVOLO = re.compile(r"<(?:ΕΡΓΟ|ERGO|έργο|ΠΡΟΣΩΠΟ_\d+)>|(?<!\w)T[XZ](?!\w)")


class SfalmaTopikon(ValueError):
    """Το τοπικό αρχείο υπάρχει αλλά δεν διαβάζεται σωστά."""


def topiko_arxeio() -> Path | None:
    """`%LOCALAPPDATA%\\Pagonis\\ergo.json`, ίδιο με το `tools\\ergo_topika.ps1`· ``None`` εκτός Windows."""
    riza = os.environ.get("LOCALAPPDATA")
    return Path(riza) / "Pagonis" / "ergo.json" if riza else None


def diavase_times(arxeio: Path | None) -> dict[str, str]:
    """Σύμβολο → τιμή. Χωρίς αρχείο ή χωρίς το κλειδί: κενό. Τα μηνύματα γράφουν μόνο σύμβολα, ποτέ τιμές."""
    if arxeio is None or not arxeio.is_file():
        return {}
    try:
        dedomena = json.loads(arxeio.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        raise SfalmaTopikon(f"{arxeio.name}: άκυρο JSON ή όχι UTF-8") from e
    times = dedomena.get(KLEIDI, {}) if isinstance(dedomena, dict) else None
    if not isinstance(times, dict):
        raise SfalmaTopikon(f"{arxeio.name}: το «{KLEIDI}» πρέπει να είναι αντικείμενο σύμβολο → τιμή")
    ap: dict[str, str] = {}
    for symvolo, timi in times.items():
        if not SYMVOLO.fullmatch(symvolo):
            raise SfalmaTopikon(f"{arxeio.name}: άγνωστο σύμβολο «{symvolo}» στο «{KLEIDI}»")
        if isinstance(timi, bool) or not isinstance(timi, str | int | float):
            raise SfalmaTopikon(f"{arxeio.name}: η τιμή του «{symvolo}» πρέπει να είναι κείμενο ή αριθμός")
        keimeno = str(timi).strip()
        if SYMVOLO.search(keimeno) or "\n" in keimeno:
            raise SfalmaTopikon(f"{arxeio.name}: η τιμή του «{symvolo}» έχει σύμβολο ή αλλαγή γραμμής μέσα της")
        if symvolo == "<ERGO>" and not keimeno.isascii():  # μπαίνει στο neo_ktirio.py: το C4D R15 θέλει μόνο ASCII
            raise SfalmaTopikon(f"{arxeio.name}: η τιμή του «{symvolo}» πρέπει να είναι μόνο λατινικά (ASCII)")
        if keimeno:  # κενή τιμή = λείπει
            ap[symvolo] = keimeno
    return ap


def gemise_keimeno(keimeno: str, times: Mapping[str, str]) -> str:
    """Κάθε σύμβολο με γνωστή τιμή → η τιμή, σε ένα πέρασμα."""
    return SYMVOLO.sub(lambda s: times.get(s.group(), s.group()), keimeno)


def symvola(keimeno: str) -> set[str]:
    return set(SYMVOLO.findall(keimeno))


def _se_keimena(x: Any, f: Callable[[str], str]) -> Any:
    if isinstance(x, str):
        return f(x)
    if isinstance(x, list):
        return [_se_keimena(y, f) for y in x]
    if isinstance(x, dict):
        return {k: _se_keimena(v, f) for k, v in x.items()}
    return x


def gemise(m: Mitroo, times: Mapping[str, str]) -> Mitroo:
    """Νέο μητρώο με τις τοπικές τιμές· αντικατάσταση πριν από την παραγωγή, ώστε οι διαφυγές JSON / Python να είναι
    σωστές για κάθε τιμή. Το ``m`` δεν αλλάζει."""
    if not times:
        return m

    def f(k: str) -> str:
        return gemise_keimeno(k, times)

    return replace(
        m,
        meta=_se_keimena(m.meta, f),
        arxi=f(m.arxi),
        kanones={
            kw: Kanonas(_se_keimena(k.dedomena, f), None if k.soma is None else f(k.soma))
            for kw, k in m.kanones.items()
        },
        nk_plan=_se_keimena(m.nk_plan, f),
        synexeia=_se_keimena(m.synexeia, f),
    )
