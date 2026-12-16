"""ΨΕΥΤΙΚΑ στάδια της ροής Κ-094 Φ1, μόνο για `--dokimi` και για τις δοκιμές.

Η σύνδεση με τα πραγματικά scripts του Claude (`_CLAUDE\\scripts\\bim\\`) γίνεται μετά τον πιλότο, με νέο εισιτήριο,
ώστε κανείς να μη γράψει στο `_CLAUDE`. Τα ψεύτικα στάδια γράφουν μόνο μικρά JSON στον φάκελο της εκτέλεσης.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .stadio import Exodos, Plaisio

SEIRA = ("eksagogi", "elegxoi", "sygkrisi", "proxeiro_selidas")


@dataclass
class PseytikoStadio:
    onoma: str
    na_apotyxei: bool = False

    def trexe(self, eisodos: dict[str, Any], plaisio: Plaisio) -> Exodos:
        if self.na_apotyxei:
            return Exodos("apotyxia", f"ψεύτικη αποτυχία στο στάδιο {self.onoma}")
        arxeio = plaisio.fakelos_ektelesis / f"{self.onoma}.json"
        perasan = [*eisodos.get("perasan", []), self.onoma]
        arxeio.write_text(
            json.dumps({"stadio": self.onoma, "ergo": plaisio.ergo, "perasan": perasan}, ensure_ascii=False),
            encoding="utf-8",
        )
        return Exodos.me_arxeia("ok", [arxeio], f"ψεύτικο στάδιο {self.onoma}", perasan=perasan)


def stadia_dokimis(apotyxia_se: str | None = None) -> list[PseytikoStadio]:
    if apotyxia_se is not None and apotyxia_se not in SEIRA:
        raise ValueError(f"άγνωστο στάδιο: {apotyxia_se} (ένα από {', '.join(SEIRA)})")
    return [PseytikoStadio(o, na_apotyxei=(o == apotyxia_se)) for o in SEIRA]
