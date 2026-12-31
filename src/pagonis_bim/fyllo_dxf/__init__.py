"""Φύλλα λεπτομερειών σε DXF / DWG από τις ίδιες εντολές σχεδίασης που γράφουν το SVG (ΣΧΕΔ-02, ADR-0017)."""

from __future__ import annotations

import hashlib
from typing import Any

from .dxf import Anafora, Parametroi, ftiaxe
from .elegxos import elegxos, synopsi
from .imerologio import LathosImerologiou, diavase, elegxos_sximatos

__all__ = [
    "Anafora",
    "LathosImerologiou",
    "Parametroi",
    "diavase",
    "elegxos",
    "elegxos_sximatos",
    "ftiaxe",
    "idiotites",
    "synopsi",
]


def idiotites(stoixeia: dict[str, Any], svg: bytes) -> dict[str, str]:
    """Οι ιδιότητες του αρχείου (DWGPROPS): ποιο φύλλο, ποια αναθεώρηση, από ποιο μοντέλο και ποιο SVG βγήκε."""
    a = {
        "Kodikos": str(stoixeia["kodikos"]),
        "Onoma": str(stoixeia["onoma"]),
        "Anatheorisi": str(stoixeia["anatheorisi"]),
        "Imerominia": str(stoixeia["imerominia"]),
        "Katastasi": str(stoixeia["katastasi"]),
        "SVG sha256": hashlib.sha256(svg).hexdigest(),
    }
    for m in (stoixeia.get("kataskevi") or {}).get("montela") or []:
        a[f"Montelo {m['ktirio']}"] = " · ".join(
            [m["arxeio"], *([str(m["ekdosi"])] if m.get("ekdosi") else []), f"sha256 {m['sha256']}"]
        )
    return a
