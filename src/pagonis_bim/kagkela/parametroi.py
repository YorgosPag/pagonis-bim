"""Παράμετροι έργου του κάτω κενού κάγκελου (#151): ΜΙΑ πηγή για τον έλεγχο και τη διόρθωση (ΠΑΡ-01)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PSET = "Pagonis_KagkeloParametroi"
IDIOTITA_KENO = "KenoKatoStoxosM"


def parametroi() -> dict[str, Any]:
    d: dict[str, dict[str, Any]] = json.loads((Path(__file__).parent / "parametroi.json").read_text(encoding="utf-8"))
    return {k: v["timi"] for k, v in d.items()}


def keno_kato_oria_m() -> tuple[float, float]:
    a, b = parametroi()["keno_kato_oria_m"]
    return float(a), float(b)


def keno_kato_stoxos_m() -> float:
    """Στόχος κενού· αν βγαίνει εκτός ορίων 2–10 εκ. είναι λάθος ρύθμισης και ο έλεγχος σταματά."""
    t = float(parametroi()["keno_kato_stoxos_m"])
    a, b = keno_kato_oria_m()
    if not a <= t <= b:
        raise ValueError(f"keno_kato_stoxos_m {t} εκτός ορίων {a}–{b} στο kagkela/parametroi.json")
    return t
