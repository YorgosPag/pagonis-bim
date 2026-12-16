"""Σταθερή διεπαφή σταδίου της ροής Κ-094 Φ1 (εξαγωγή → έλεγχοι → σύγκριση → πρόχειρο σελίδας).

Κάθε στάδιο είναι «πρόσθετο»: δέχεται την έξοδο JSON του προηγούμενου και επιστρέφει δική του έξοδο JSON με
κατάσταση, χρόνο και αρχεία (με sha256). Ο εκτελεστής δεν ξέρει τίποτα για το περιεχόμενο.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol

Katastasi = Literal["ok", "apotyxia"]


def sha256_arxeiou(diadromi: Path) -> str:
    h = hashlib.sha256()
    with Path(diadromi).open("rb") as f:
        for kommati in iter(lambda: f.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


@dataclass(frozen=True)
class Plaisio:
    """Ό,τι κοινό βλέπουν όλα τα στάδια μιας εκτέλεσης."""

    ergo: str
    fakelos_ergou: Path  # π.χ. C:\\PAGONIS_BIM\\KOLEVO
    fakelos_ektelesis: Path  # π.χ. …\\LOGS\\roi_2026-12-16_201500 — εδώ γράφουν τα στάδια
    dokimi: bool


@dataclass
class Exodos:
    """Η έξοδος JSON ενός σταδίου."""

    katastasi: Katastasi
    minima: str = ""
    arxeia: list[dict[str, str]] = field(default_factory=list)  # [{"diadromi": …, "sha256": …}]
    dedomena: dict[str, Any] = field(default_factory=dict)  # περνούν στο επόμενο στάδιο ως είσοδος

    @staticmethod
    def me_arxeia(katastasi: Katastasi, arxeia: list[Path], minima: str = "", **dedomena: Any) -> Exodos:
        return Exodos(
            katastasi=katastasi,
            minima=minima,
            arxeia=[{"diadromi": str(a), "sha256": sha256_arxeiou(a)} for a in arxeia],
            dedomena=dict(dedomena),
        )


class Stadio(Protocol):
    """Ένα στάδιο. `onoma`: λατινικά ASCII, μοναδικό μέσα στη ροή."""

    onoma: str

    def trexe(self, eisodos: dict[str, Any], plaisio: Plaisio) -> Exodos: ...
