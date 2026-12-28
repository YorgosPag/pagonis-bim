"""Ιδιότητα που λέει ότι άνοιξε οπή: κόπηκε στο σχήμα, στη θέση που γράφει; (ΕΚΔ-02)

Η θέση διαβάζεται από το ίδιο το κείμενο της ιδιότητας, «x …, y …» σε μέτρα στις συντεταγμένες του μοντέλου. Χωρίς θέση
δεν βγαίνει συμπέρασμα, ούτε από το ότι άλλαξε ούτε από το ότι δεν άλλαξε το σχήμα.
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import shapely

from .diafores import ANOXI, Sxima

KOMMENI = "kommeni"
DEN_KOPIKE = "den_kopike"
XORIS_THESI = "xoris_thesi"
AGNOSTO = "den_epivevaiothike"

ONOMA_OPIS = re.compile(r"^(οπ[ήέ]|opi|ope[sn]|opening|hole)", re.IGNORECASE)
_ARITHMOS = r"\s*[=:]?\s*([-−–+]?\d+(?:[.,]\d+)?)"
_THESI = re.compile(rf"(?<!\w)[xχ]{_ARITHMOS}\s*m?\s*[,;·]?\s*[yυ]{_ARITHMOS}", re.IGNORECASE)
_EKTOS_AKMIS = (1.1e-4, 0.7e-4)  # m: η κατακόρυφη να μην πέσει πάνω σε ακμή τριγώνου


def theseis(timi: object) -> list[tuple[float, float]]:
    def ar(s: str) -> float:
        return float(re.sub("[−–]", "-", s).replace(",", "."))

    return [(ar(x), ar(y)) for x, y in _THESI.findall(str(timi))]


def yliko(s: Sxima, x: float, y: float) -> float | None:
    """Μέτρα υλικού πάνω στην κατακόρυφη από το (x, y). Κενό αν το σχήμα δεν κλείνει εκεί."""
    p = np.array([x + _EKTOS_AKMIS[0], y + _EKTOS_AKMIS[1]])
    t = s.korifes[s.trigona]
    a, b, c = (t[:, i, :2] - p for i in range(3))
    w = np.stack([b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0], c[:, 0] * a[:, 1] - c[:, 1] * a[:, 0]], axis=1)
    w = np.column_stack([w, a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]])
    mesa = ((w > 0).all(1) | (w < 0).all(1)) & (np.abs(w.sum(1)) > 1e-12)
    z = np.sort((w[mesa] * t[mesa, :, 2]).sum(1) / w[mesa].sum(1))
    return None if len(z) % 2 else float((z[1::2] - z[::2]).sum())


def _se_opi(s: Sxima, x: float, y: float) -> bool:
    """Το (x, y) είναι κενό που το κλείνει υλικό γύρω γύρω, όχι εσοχή του περιγράμματος."""
    t = shapely.polygons(s.korifes[s.trigona][:, :, :2])
    k = shapely.unary_union(shapely.buffer(t[shapely.area(t) > 1e-9], 1e-5))
    return any(shapely.Polygon(r).contains(shapely.Point(x, y)) for q in shapely.get_parts(k) for r in q.interiors)


def _mia(p: Sxima | None, n: Sxima, x: float, y: float) -> str:
    kato, pano = n.korifes[:, :2].min(0), n.korifes[:, :2].max(0)
    if not (kato[0] <= x <= pano[0] and kato[1] <= y <= pano[1]):
        return AGNOSTO  # η θέση δεν είναι πάνω στο στοιχείο: άλλοι άξονες ή άλλη μονάδα
    tora, prin = yliko(n, x, y), yliko(p, x, y) if p is not None else None
    if tora is None:
        return AGNOSTO
    if (prin is not None and tora < prin - ANOXI) or (tora == 0 and _se_opi(n, x, y)):
        return KOMMENI
    return DEN_KOPIKE if tora > 0 else AGNOSTO


def elegxos(allages: list[dict[str, Any]], p: Sxima | None, n: Sxima | None) -> list[dict[str, str]]:
    """Για κάθε ιδιότητα οπής που γράφτηκε ή άλλαξε: {pedio, katastasi}. Με πολλές θέσεις μετρά η χειρότερη."""
    r = []
    for a in allages:
        if a["eidos"] != "idiotites" or a["meta"] in (None, "", False):
            continue
        if not ONOMA_OPIS.search(a["pedio"].rpartition(".")[2]):
            continue
        k = {_mia(p, n, x, y) if n is not None else AGNOSTO for x, y in theseis(a["meta"])} or {XORIS_THESI}
        xeiroteri = next(q for q in (DEN_KOPIKE, AGNOSTO, XORIS_THESI, KOMMENI) if q in k)
        r.append({"pedio": a["pedio"], "katastasi": xeiroteri})
    return r
