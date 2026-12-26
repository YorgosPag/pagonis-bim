"""Τα επίπεδα ενός ακινήτου στη μελέτη (μεζονέτα, ADR-0009): ένα JSON ανά ακίνητο, μία πλήρης μελέτη ανά όροφο.

Το πάνω μέρος του JSON μένει η μελέτη του κατώτερου επιπέδου, όπως πριν. Όταν το ακίνητο έχει κι άλλον όροφο, το
``epipeda`` γράφει όλα τα επίπεδα από κάτω προς τα πάνω· όσα δεν είναι το κατώτερο έχουν τη μελέτη τους στο ``meleti``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Epipedo:
    orofos: str  # όνομα του IfcBuildingStorey
    onoma: str  # όπως στη σελίδα, π.χ. «5ος»
    stathmi_m: float  # στάθμη του ορόφου στο IFC
    dedomena: dict[str, Any]  # η μελέτη του επιπέδου


def _emvado(d: dict[str, Any]) -> float:
    return round(sum(float(r["area"]) for r in d["rooms"]), 2)


def _vale_meta(hier: list[list[str]], kleidi: str, nea: list[str]) -> None:
    thesi = next((i for i, (k, _) in enumerate(hier) if k == kleidi), len(hier) - 1)
    hier.insert(thesi + 1, nea)


def enose(epipeda: Sequence[Epipedo]) -> dict[str, Any]:
    """Η μελέτη του ακινήτου από τις μελέτες των επιπέδων του (κατώτερο πρώτο)· με ένα επίπεδο μένει όπως είναι."""
    proto = epipeda[0].dedomena
    if len(epipeda) < 2:
        return proto
    synolo = f"{round(sum(_emvado(e.dedomena) for e in epipeda), 2):.2f}".replace(".", ",")
    for i, e in enumerate(epipeda, 1):
        _vale_meta(e.dedomena["hier"], "ΟΡΟΦΟΣ", ["ΕΠΙΠΕΔΟ", f"{i} από {len(epipeda)}"])
        _vale_meta(e.dedomena["hier"], "ΕΜΒΑΔΟΝ", ["ΣΥΝΟΛΟ", f"{synolo} τ.μ. καθαρό σε {len(epipeda)} επίπεδα"])
    proto["epipeda"] = [
        {
            "orofos": e.orofos,
            "onoma": e.onoma,
            "stathmi_m": round(e.stathmi_m, 4),
            "arithmos": e.dedomena["arithmos"],
            "emvado": _emvado(e.dedomena),
            **({"meleti": e.dedomena} if i else {}),
        }
        for i, e in enumerate(epipeda)
    ]
    return proto
