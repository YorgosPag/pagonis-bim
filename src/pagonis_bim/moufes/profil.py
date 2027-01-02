# mypy: disallow-untyped-calls=False
"""ΜΟΥΦ-07: προφίλ υλικού / κατασκευαστή υδρορροών, ένα JSON ανά προφίλ στον φάκελο ``profil_ylikon``.

Κάθε τιμή έχει ``timi`` και ``pigi``· ``null`` = δεν υπάρχει κατάλογος (καμία τιμή από μνήμη). Νέο υλικό ή
κατασκευαστής = νέο αρχείο, χωρίς αλλαγή κώδικα. Το όνομα του προφίλ γράφεται στο IFC (``PSET``), ώστε ο έλεγχος
να χρησιμοποιεί το ίδιο προφίλ με την κατασκευή.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import ifcopenshell.util.element
import jsonschema

FAKELOS = Path(__file__).parent / "profil_ylikon"
SXHMA = Path(__file__).parent / "sxhmata" / "moufes_profil.schema.json"
PROEPILOGI = "geniko"
PSET = "Pagonis_ProfilYdrorrois"
PSET_KATASKEVASTI = "Pset_ManufacturerTypeInformation"
PROS_EPIVEVAIOSI = "προς επιβεβαίωση από κατασκευαστή"
DIASTASEIS = (
    "mikos_temaxiou_m",
    "mikos_moufas_syndesis_m",
    "apostasi_moufon_diastolis_m",
    "vathos_eisxorisis_diastolis_m",
    "diametroi_m",
)


def diathesima() -> list[str]:
    return sorted(p.stem for p in FAKELOS.glob("*.json"))


def fortose(onoma: str = PROEPILOGI) -> dict[str, Any]:
    """Το προφίλ ``onoma``, ελεγμένο με το σχήμα· ``ValueError`` αν είναι άγνωστο ή εκτός σχήματος."""
    if not re.fullmatch(r"[a-z0-9_]+", onoma) or not (FAKELOS / f"{onoma}.json").is_file():
        raise ValueError(f"άγνωστο προφίλ υδρορροής «{onoma}» (υπάρχουν: {', '.join(diathesima())})")
    try:
        d: dict[str, Any] = json.loads((FAKELOS / f"{onoma}.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(json.loads(SXHMA.read_text(encoding="utf-8"))).validate(d)
    except (json.JSONDecodeError, jsonschema.ValidationError) as e:
        minyma = e.message if isinstance(e, jsonschema.ValidationError) else str(e)
        raise ValueError(f"το προφίλ «{onoma}» είναι εκτός σχήματος: {minyma}") from e
    if d["onoma"] != onoma:
        raise ValueError(f"το προφίλ «{onoma}» έχει μέσα άλλο όνομα: «{d['onoma']}»")
    return d


def profil_stoixeiou(e: Any) -> str | None:
    """Το όνομα προφίλ που γράφει το IFC στο στοιχείο, ή ``None``."""
    timi = ifcopenshell.util.element.get_psets(e, psets_only=True).get(PSET, {}).get("Profil")
    return str(timi) if timi else None


def idiotites(p: dict[str, Any]) -> dict[str, Any]:
    """Οι ιδιότητες του ``PSET``: μόνο όσες έχουν τιμή, και ποιες λείπουν."""
    onomata = {
        "mikos_temaxiou_m": "MikosTemaxiou_m",
        "mikos_moufas_syndesis_m": "MikosMoufas_m",
        "apostasi_moufon_diastolis_m": "ApostasiDiastolis_m",
        "vathos_eisxorisis_diastolis_m": "VathosEisxorisis_m",
    }
    d: dict[str, Any] = {"Profil": p["onoma"], "Yliko": p["yliko"]["timi"] or PROS_EPIVEVAIOSI}
    d.update({v: float(p[k]["timi"]) for k, v in onomata.items() if p[k]["timi"] is not None})
    xoris = [v for k, v in onomata.items() if p[k]["timi"] is None]
    if xoris:
        d["XorisTimi"] = ", ".join(xoris)
    if p["kataskevastis"]["timi"] is None:
        d["Katastasi"] = PROS_EPIVEVAIOSI
    return d
