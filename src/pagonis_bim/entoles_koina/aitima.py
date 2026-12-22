"""Κοινό σχήμα αιτήματος εντολής `{entoli, guid, parametroi, themaId}`: ίδιο από τη σελίδα (θέμα BCF) και το Blender."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Aitima:
    entoli: str
    guid: str
    parametroi: dict[str, Any] = field(default_factory=dict)
    thema_id: str = ""

    def se_dict(self) -> dict[str, Any]:
        return {"entoli": self.entoli, "guid": self.guid, "parametroi": self.parametroi, "themaId": self.thema_id}

    @classmethod
    def apo_dict(cls, d: dict[str, Any]) -> Aitima:
        for k in ("entoli", "guid"):
            if not str(d.get(k, "")).strip():
                raise ValueError(f"αίτημα χωρίς «{k}»")
        p = d.get("parametroi") or {}
        if not isinstance(p, dict):
            raise ValueError("τα «parametroi» του αιτήματος πρέπει να είναι αντικείμενο")
        return cls(str(d["entoli"]), str(d["guid"]), p, str(d.get("themaId", "")))


def fortose_parametrous(arxeio: Path) -> dict[str, Any]:
    """`parametroi.json` της εντολής: {όνομα: {timi, pigi}} ⇒ {όνομα: timi} (ΠΑΡ-01)."""
    d: dict[str, dict[str, Any]] = json.loads(arxeio.read_text(encoding="utf-8"))
    return {k: v["timi"] for k, v in d.items()}
