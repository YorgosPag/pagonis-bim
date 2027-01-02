"""Κανόνες έργου του ελέγχου πτώσης: τιμές με πηγή (ΠΑΡ-01) και σημεία που δέχτηκε ο μηχανικός.

Αρχείο έργου (.json, μένει εκτός git)::

    {"parametroi": {"EDAFOS": {"timi": -0.5, "pigi": "τοπογραφικό"}},
     "dekta": [{"globalid": "…", "apo": [x, y], "aktina": 0.5, "logos": "…", "onoma": "…", "imerominia": "2026-01-31"}]}

Οι τιμές του νόμου αλλάζουν μόνο προς το αυστηρότερο. Δεκτό σημείο δεν κρύβεται: βγαίνει σε δική του λίστα.
"""

from __future__ import annotations

import datetime
import json
import math
from pathlib import Path
from typing import Any

ELEFTHERES = ("EDAFOS", "STROFI")  # οι μόνες που δέχονται μηδέν ή αρνητική τιμή
AKTINA_DEKTOU = 0.5  # μ., χωρίς πηγή: ως πόσο μακριά από το δηλωμένο σημείο ισχύει ένα δεκτό


def arxikes() -> dict[str, dict[str, Any]]:
    d: dict[str, dict[str, Any]] = json.loads((Path(__file__).parent / "parametroi.json").read_text(encoding="utf-8"))
    return d


def _arithmos(v: Any) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)


def diavase(arxeio: Path | None) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """(παράμετροι με τιμή και πηγή, δεκτά σημεία). Ό,τι δεν στέκει σταματά τον έλεγχο με ValueError."""
    p = arxikes()
    d: Any = {} if arxeio is None else json.loads(arxeio.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or set(d) - {"parametroi", "dekta"}:
        raise ValueError("οι κανόνες έργου έχουν μόνο «parametroi» και «dekta»")
    for k, v in d.get("parametroi", {}).items():
        if k not in p:
            raise ValueError(f"άγνωστη παράμετρος «{k}»")
        if not isinstance(v, dict) or not str(v.get("pigi", "")).strip():
            raise ValueError(f"η παράμετρος «{k}» θέλει «timi» και «pigi»")
        t: Any = v.get("timi")
        a = p[k]
        if not _arithmos(t) or (k not in ELEFTHERES and t <= 0):
            raise ValueError(f"η παράμετρος «{k}» δεν έχει δεκτή τιμή: {t}")
        if (a.get("orio") == "to_poly" and t > a["timi"]) or (a.get("orio") == "toulachiston" and t < a["timi"]):
            raise ValueError(f"«{k}» = {t}: πιο χαλαρό από τον νόμο ({a['timi']}). {a['pigi']}")
        p[k] = {**a, "timi": t, "pigi": str(v["pigi"])}
    dekta = d.get("dekta", [])
    for x in dekta:
        leipei = [k for k in ("globalid", "apo", "logos", "onoma", "imerominia") if not x.get(k)]
        if leipei:
            raise ValueError(f"δεκτό σημείο χωρίς {', '.join(leipei)}")
        if len(x["apo"]) != 2 or not all(_arithmos(v) for v in x["apo"]) or not _arithmos(x.get("aktina", 1)):
            raise ValueError("δεκτό σημείο: «apo» είναι [x, y] και «aktina» αριθμός, σε μέτρα")
        datetime.date.fromisoformat(x["imerominia"])
    return p, dekta


def chorise(evrimata: list[dict[str, Any]], dekta: list[dict[str, Any]]) -> tuple[list[Any], list[Any], list[Any]]:
    """(ανοιχτά ευρήματα, δεκτά με την απόφασή τους, αποφάσεις που δεν ταίριαξαν πουθενά)."""
    anoixta, ok, xr = [], [], set()
    for r in evrimata:
        for i, x in enumerate(dekta):
            m = [(a + b) / 2 for a, b in zip(r["apo"], r["eos"], strict=True)]
            if x["globalid"] == r["patima_globalid"] and math.dist(m, x["apo"]) <= x.get("aktina", AKTINA_DEKTOU):
                ok.append({**r, "apofasi": x})
                xr.add(i)
                break
        else:
            anoixta.append(r)
    return anoixta, ok, [x for i, x in enumerate(dekta) if i not in xr]
