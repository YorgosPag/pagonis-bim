"""Κανόνες επίπλωσης / ελέγχων ανά τύπο δωματίου (ΜΕΛ-ΟΛΑ φάση 2, #454).

Το αρχείο ``kanones_domation.json`` κρατά τις προεπιλογές (ΠΑΡ-01): κάθε τιμή έχει
πηγή ή τη σημείωση «χωρίς πηγή». Το έργο μπορεί να δώσει δικό του αρχείο που
αντικαθιστά κλειδιά (συγχώνευση σε βάθος).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from importlib import resources
from pathlib import Path
from typing import Any

ONOMA_ARXEIOU = "kanones_domation.json"


class SfalmaKanonon(ValueError):
    """Ο κανόνας δεν έχει πηγή ή έχει λάθος μορφή."""


def _synxwneuse(vasi: dict[str, Any], allagh: dict[str, Any]) -> dict[str, Any]:
    out = dict(vasi)
    for k, v in allagh.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and "timi" not in v:
            out[k] = _synxwneuse(out[k], v)
        else:
            out[k] = v
    return out


def diavase(arxeio: Path | None = None) -> dict[str, Any]:
    """Οι προεπιλογές του πακέτου, συγχωνευμένες με το (προαιρετικό) αρχείο του έργου."""
    keimeno = resources.files("pagonis_bim.meleti").joinpath(ONOMA_ARXEIOU).read_text("utf-8")
    kan: dict[str, Any] = json.loads(keimeno)
    if arxeio is not None:
        kan = _synxwneuse(kan, json.loads(arxeio.read_text("utf-8")))
    elegxe(kan)
    return kan


def _parametroi(d: Any, diadromh: str) -> Iterator[tuple[str, Any]]:
    if isinstance(d, dict):
        if "timi" in d:
            yield diadromh, d
            return
        for k, v in d.items():
            yield from _parametroi(v, f"{diadromh}.{k}" if diadromh else k)


def elegxe(kan: dict[str, Any]) -> None:
    """Κάθε παράμετρος {timi, pigi} θέλει μη κενή πηγή· κάθε έπιπλο θέλει όνομα και πηγή."""
    lathi: list[str] = []
    for d, p in _parametroi({k: v for k, v in kan.items() if k != "typoi"}, ""):
        if not str(p.get("pigi", "")).strip():
            lathi.append(f"{d}: χωρίς πεδίο pigi")
    typoi = kan.get("typoi")
    if not isinstance(typoi, dict) or not typoi:
        lathi.append("typoi: λείπουν")
        typoi = {}
    for t, kt in typoi.items():
        for omada in ("stasi", "epipla"):
            for e in kt.get(omada, []):
                if not e.get("n"):
                    lathi.append(f"typoi.{t}.{omada}: έπιπλο χωρίς όνομα")
                elif not str(e.get("pigi", "")).strip():
                    lathi.append(f"typoi.{t}.{omada}.{e['n']}: χωρίς πηγή")
    if lathi:
        raise SfalmaKanonon("; ".join(lathi))


def timi(kan: dict[str, Any], *kleidia: str) -> Any:
    """Η τιμή μιας παραμέτρου, π.χ. ``timi(kan, "genika", "elaxisto_platos_diadromhs_cm")``."""
    d: Any = kan
    for k in kleidia:
        d = d[k]
    return d["timi"] if isinstance(d, dict) and "timi" in d else d
