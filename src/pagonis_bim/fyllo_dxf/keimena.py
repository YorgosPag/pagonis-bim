"""Κείμενα που τα αλλάζεις σαν κείμενα (ΣΧΕΔ-02, ADR-0017): παράγραφοι αντί για σειρές, και πεδία στην πινακίδα.

Το φύλλο γράφει κάθε σειρά μόνη της. Στο CAD οι σειρές μιας παραγράφου γίνονται ένα MTEXT που αναδιπλώνεται μόνο του,
και οι τιμές της πινακίδας γίνονται πεδία (attributes) με το όνομα της ετικέτας τους.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from itertools import pairwise
from typing import Any

from .imerologio import keimeno

XROMA_ETIKETAS = "#555"  # έτσι γράφει το script των φύλλων τους τίτλους των πεδίων
XROMA_KEFALIDAS = "#e8e8e8"  # λωρίδα με τις επικεφαλίδες των στηλών


def mtext(t: str) -> str:
    return re.sub(r"([\\{}])", r"\\\1", keimeno(t))


def paragrafoi(stoixeia: list[dict[str, Any]]) -> dict[int, list[int]]:
    """Πρώτη σειρά → όλες οι σειρές της ίδιας παραγράφου. Κάθε κείμενο που στέκει μόνο του είναι σε μία από αυτές."""
    R: dict[int, list[int]] = {}
    arxi, vima = -1, 0.0
    for i, q in enumerate(stoixeia):
        if q["e"] != "text" or q["s"] is not None:
            arxi = -1
            continue
        if arxi >= 0:
            p = stoixeia[i - 1]
            idia = all(p[k] == q[k] for k in ("l", "p", "x", "h", "col", "bold", "anchor", "rot", "maska"))
            dy = q["y"] - p["y"]
            idio_vima = len(R[arxi]) == 1 or abs(dy - vima) < 0.02 * q["h"]
            if idia and not q["rot"] and not q["maska"] and 1.2 * q["h"] <= dy <= 1.7 * q["h"] and idio_vima:
                R[arxi].append(i)
                vima = dy
                continue
        arxi, vima = i, 0.0
        R[i] = [i]
    return R


# Τα έντονα γράμματα βγαίνουν στο AutoCAD ως 1,2% φαρδύτερα από όσο τα μετρά η γραμματοσειρά: με μικρότερο περιθώριο
# αλλάζει σειρά μία λέξη νωρίτερα.
PERITHORIO = 0.6


def anadiplosi(grammes: list[str], h: float, platos: Callable[[str], float]) -> tuple[str, float]:
    """(περιεχόμενο MTEXT, πλάτος στήλης). Όπου η σειρά άλλαξε επειδή δεν χωρούσε η επόμενη λέξη, μένει απλό κενό και
    το CAD την ξαναλλάζει μόνο του στο ίδιο σημείο. Όπου δεν είναι βέβαιο, η αλλαγή σειράς γράφεται (\\P)."""
    G = [keimeno(t) for t in grammes]
    if len(G) == 1:
        return mtext(G[0]), 0.0
    megisto = max(platos(t + " ") for t in G)  # το AutoCAD μετρά και το κενό στο τέλος της σειράς
    chora = [platos(a + " " + re.split(r"(?<=[-–/])|\s", b)[0]) for a, b in pairwise(G)]
    malaki = [v >= megisto + PERITHORIO * h for v in chora]
    if not any(malaki):
        return "\\P".join(mtext(t) for t in G), 0.0
    orio = min(v for v, m in zip(chora, malaki, strict=True) if m)
    t = mtext(G[0])
    for epomeni, m in zip(G[1:], malaki, strict=True):
        t += (" " if m else "\\P") + mtext(epomeni)
    return t, (megisto + orio) / 2


def _tag(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", t.upper()) if not unicodedata.combining(c))
    return re.sub(r"[^\w]+", "_", t).strip("_")


def pedia(stoixeia: list[dict[str, Any]], deiktes: list[int]) -> tuple[dict[int, str], dict[int, str]]:
    """Για τα κείμενα μιας πινακίδας: (κείμενο → όνομα πεδίου, ετικέτα χωρίς τιμή → όνομα κενού πεδίου). Ό,τι δεν
    είναι σε κανένα από τα δύο είναι σταθερός τίτλος."""
    K = {i: stoixeia[i] for i in deiktes if stoixeia[i]["e"] == "text"}
    F = [stoixeia[i] for i in deiktes if stoixeia[i]["e"] == "poly"]
    zones = [
        (min(y for _, y in q["R"][0]), max(y for _, y in q["R"][0])) for q in F if q["fill"].lower() == XROMA_KEFALIDAS
    ]
    orizonties = [
        (r[0][1], min(x for x, _ in r), max(x for x, _ in r))
        for q in F
        if not q["kleisto"]
        for r in q["R"]
        if abs(r[0][1] - r[-1][1]) < 1e-6
    ]
    kefalides = {i for i, q in K.items() if any(a <= q["y"] <= b for a, b in zones)}
    etiketes = {i for i, q in K.items() if q["col"] == XROMA_ETIKETAS}

    def onoma(i: int) -> tuple[str, int | None]:
        q = K[i]
        pano = [k for k in etiketes | kefalides if abs(K[k]["x"] - q["x"]) < 0.5 and K[k]["y"] < q["y"]]
        if not pano:
            return ("" if any(K[k]["y"] < q["y"] for k in etiketes) else "ΚΑΤΑΣΤΑΣΗ"), None
        k = max(pano, key=lambda k: K[k]["y"])
        chorizei = any(K[k]["y"] < y < q["y"] and a <= q["x"] <= b for y, a, b in orizonties)
        return ("", None) if chorizei and k not in kefalides else (_tag(K[k]["t"]), k)

    R: dict[int, str] = {}
    gemates: set[int] = set()
    plithos: dict[str, int] = {}
    proigoumeno = "ΚΕΙΜΕΝΟ"
    for i in sorted(K.keys() - etiketes - kefalides, key=lambda i: (K[i]["y"], K[i]["x"])):
        t, etiketa = onoma(i)
        if etiketa is not None:
            gemates.add(etiketa)
        if not t:
            arxi = K[i]["t"].split(":")[0]
            titlos = ":" in K[i]["t"] and len(arxi.split()) <= 3
            proigoumeno = _tag(arxi) if titlos else proigoumeno
            t = _tag(K[i]["metavlito"]) if K[i].get("metavlito") else proigoumeno
        plithos[t] = plithos.get(t, 0) + 1
        R[i] = t if plithos[t] == 1 else f"{t}_{plithos[t]}"
    kena = {i: _tag(K[i]["t"]) for i in sorted(etiketes - gemates)}
    return R, {i: t for i, t in kena.items() if t and t not in R.values()}
