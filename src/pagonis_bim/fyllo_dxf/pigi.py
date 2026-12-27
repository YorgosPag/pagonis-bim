"""Είναι το ημερολόγιο αυτού ακριβώς του φύλλου; Το ημερολόγιο γράφεται όταν σχεδιάζεται το SVG. Αν το φύλλο ξαναβγεί ή
αλλάξει μετά, το DWG από παλιό ημερολόγιο θα ήταν άλλο σχέδιο με το ίδιο όνομα.

Κάθε στοιχείο του SVG συγκρίνεται με τη σειρά του με το ίδιο στοιχείο του ημερολογίου: θέση, σχήμα,
κείμενο, μέγεθος και στροφή γραμμάτων, χρώμα, πάχος, παύλες. Στοιχείο άλλου είδους στο SVG είναι διαφορά.
Τα μεταβλητά πεδία της πινακίδας (data-metavlito) γράφονται ξανά όταν μπαίνει το φύλλο στο πακέτο: εκεί ισχύει το SVG.
"""

from __future__ import annotations

import copy
import math
import re
from collections import defaultdict
from statistics import median
from typing import Any
from xml.etree import ElementTree

NS = "{http://www.w3.org/2000/svg}"
# Ό,τι άλλο βρεθεί στο SVG ζωγραφίζει κάτι που το ημερολόγιο δεν έχει
XORIS_SXEDIO = frozenset({"svg", "defs", "use", "title", "desc", "metadata"})
EIDOS = {"path": "poly", "circle": "kyklos", "g": "text", "text": "text", "image": "eikona"}
ANOXI = 0.0051  # το SVG γράφει τα mm με δύο δεκαδικά


def _arithmoi(t: str) -> list[float]:
    return [float(v) for v in re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", t)]


def _thesi(e: ElementTree.Element, eidos: str) -> list[float]:
    if eidos == "poly":
        return _arithmoi(e.get("d", ""))
    if eidos == "kyklos":
        return [float(e.get(k, "0")) for k in ("cx", "cy", "r")]
    if e.tag == NS + "g":
        return _arithmoi(e.get("transform", "").partition("matrix(")[2])[4:6]
    if eidos == "eikona":
        return [float(e.get(k, "0")) for k in ("x", "y", "width", "height")]
    return [float(e.get(k, "0")) for k in ("x", "y")]


def _thesi_imerologiou(q: dict[str, Any]) -> list[float]:
    if q["e"] == "poly":
        return [v for r in q["R"] for p in r for v in p]
    return [q[k] for k in (("x", "y", "r") if q["e"] == "kyklos" else ("x", "y"))]


def _allou(a: list[float], q: dict[str, Any]) -> bool:
    if q["e"] == "eikona":  # το ημερολόγιο δίνει το κουτί, το SVG την εικόνα μέσα σε αυτό με την αναλογία της
        x, y, w, h = a
        mesa = q["x"] - ANOXI <= x and x + w <= q["x"] + q["w"] + ANOXI
        return not (mesa and q["y"] - ANOXI <= y and y + h <= q["y"] + q["h"] + ANOXI)
    b = _thesi_imerologiou(q)
    return len(a) != len(b) or any(abs(x - y) > ANOXI for x, y in zip(a, b, strict=True))


def _aorato(e: ElementTree.Element) -> bool:
    """Σχήμα χωρίς γέμισμα και χωρίς γραμμή: κρατά το όνομα ενός στοιχείου για τη σελίδα, δεν ζωγραφίζει τίποτα. Αν
    παίρνει γραμμή από αλλού (style, class ή ομάδα), το πλήθος δεν βγαίνει ίδιο και το φύλλο μένει έξω."""
    sketo = not e.get("style") and not e.get("class")
    return e.tag == NS + "path" and e.get("fill") == "none" and e.get("stroke", "none") == "none" and sketo


def _opsi(e: ElementTree.Element, eidos: str) -> list[Any]:
    """Χρώμα, γέμισμα, πάχος και διακοπές: ίδια θέση με άλλη όψη είναι άλλο σχέδιο."""
    if eidos == "eikona":
        return []
    if eidos == "text":
        return [e.get("fill")]
    fill, grammi = e.get("fill"), e.get("stroke", "none")
    paxos = float(e.get("stroke-width", "1")) if grammi != "none" else 0.0
    if eidos == "kyklos":
        return [fill, grammi if paxos else "none", paxos]
    d = e.get("d", "").upper()
    return [fill, grammi if paxos else "none", paxos, e.get("stroke-dasharray"), d.count("Z") if fill == "none" else 0]


def _opsi_imerologiou(q: dict[str, Any]) -> list[Any]:
    if q["e"] == "eikona":
        return []
    if q["e"] == "text":
        return [q["col"]]
    pen = float(q["pen"] or 0)
    opsi = [q["fill"], q["col"] if pen else "none", pen]
    if q["e"] == "kyklos":
        return opsi
    return [*opsi, q["dash"], sum(len(r) > 1 for r in q["R"]) if q["kleisto"] and q["fill"] == "none" else 0]


def _grammata(e: ElementTree.Element) -> tuple[float | None, float]:
    """(μέγεθος, στροφή) ενός κειμένου. Το μέγεθος είναι ανάλογο με το ύψος των γραμμάτων, όχι ίσο."""
    if e.tag == NS + "g":
        a, b = _arithmoi(e.get("transform", "").partition("matrix(")[2])[:2]
        return math.hypot(a, b), math.degrees(math.atan2(b, a))
    m = _arithmoi(e.get("font-size", ""))
    return (m[0] if m else None), 0.0


def _lathi_grammaton(E: list[ElementTree.Element], S: list[dict[str, Any]]) -> list[str]:
    """Ύψος και στροφή κάθε κειμένου. Ο λόγος μεγέθους προς ύψος είναι ίδιος σε όλα τα κείμενα με τα ίδια γράμματα."""
    lathi, logoi = [], defaultdict(list)
    for i, (e, q) in enumerate(zip(E, S, strict=True)):
        if q["e"] != "text":
            continue
        megethos, strofi = _grammata(e)
        if e.tag == NS + "g" and abs((strofi - q["rot"] + 180) % 360 - 180) > 0.1:
            lathi.append(f"στοιχείο {i} (text): στροφή {strofi:.1f} στο SVG, {q['rot']:g} στο ημερολόγιο")
        if megethos is not None:
            logoi[e.tag, bool(q["bold"])].append((megethos / q["h"], i))
    for L in logoi.values():
        meso = median(v for v, _ in L)
        lathi += [f"στοιχείο {i} (text): άλλο ύψος γραμμάτων" for v, i in L if abs(v / meso - 1) > 0.01]
    return lathi


def _xena(riza: ElementTree.Element, mesa: set[ElementTree.Element]) -> list[str]:
    """Στοιχεία που ζωγραφίζουν και δεν έχουν θέση στο ημερολόγιο. Το φόντο όλου του φύλλου είναι το χαρτί."""
    R = []
    for e in riza.iter():
        t = e.tag.removeprefix(NS)
        if e in mesa or t in EIDOS or t in XORIS_SXEDIO:
            continue
        xarti = [str(v) for v in (riza.get("viewBox") or "").split()[2:]]
        if t == "rect" and [e.get("width"), e.get("height")] == xarti and not {"x", "y", "stroke"} & e.attrib.keys():
            continue
        R.append(f"<{t}> στο SVG, δεν υπάρχει στο ημερολόγιο")
    return R


def orato(svg: str) -> str:
    """Το SVG όπως ζωγραφίζεται: χωρίς τα αόρατα σχήματα και τα `data-*` που βάζει η σελίδα, όλα τα άλλα όπως είναι."""
    riza = ElementTree.fromstring(svg)
    for e in list(riza.iter()):
        for c in [c for c in e if _aorato(c)]:
            e.remove(c)
        for k in [k for k in e.attrib if k.startswith("data-")]:
            del e.attrib[k]
    return ElementTree.canonicalize(ElementTree.tostring(riza, encoding="unicode"))


def _keimeno(e: ElementTree.Element) -> str:
    return e.get("aria-label") or "".join(e.itertext())


def tairiase(j: dict[str, Any], svg: str) -> tuple[dict[str, Any], list[str]]:
    """(ημερολόγιο με τα μεταβλητά πεδία του SVG, διαφορές). Αν υπάρχει έστω μία διαφορά, δεν είναι του ίδιου φύλλου."""
    riza = ElementTree.fromstring(svg)
    E = [e for e in riza.iter() if e.tag.removeprefix(NS) in EIDOS]
    mesa = {c for d in riza.iter(NS + "defs") for c in d.iter()}
    E = [e for e in E if e not in mesa and not _aorato(e)]
    S = j["stoixeia"]
    if len(E) != len(S):
        return j, [f"το SVG έχει {len(E)} στοιχεία, το ημερολόγιο {len(S)}"]
    neo, lathi = copy.deepcopy(j), _xena(riza, mesa)
    if lathi or any(EIDOS[e.tag.removeprefix(NS)] != q["e"] for e, q in zip(E, S, strict=True)):
        lathi += [
            f"στοιχείο {i}: {EIDOS[e.tag.removeprefix(NS)]} στο SVG, {q['e']} στο ημερολόγιο"
            for i, (e, q) in enumerate(zip(E, S, strict=True))
            if EIDOS[e.tag.removeprefix(NS)] != q["e"]
        ]
        return j, lathi
    lathi += _lathi_grammaton(E, S)
    for i, (e, q) in enumerate(zip(E, S, strict=True)):
        eidos = EIDOS[e.tag.removeprefix(NS)]
        if _allou(_thesi(e, eidos), q):
            lathi.append(f"στοιχείο {i} ({eidos}): άλλη θέση ή άλλο σχήμα")
        if _opsi(e, eidos) != _opsi_imerologiou(q):
            lathi.append(f"στοιχείο {i} ({eidos}): άλλο χρώμα, γέμισμα ή γραμμή")
        if eidos == "text" and _keimeno(e) != q["t"]:
            if e.get("data-metavlito") and e.get("data-metavlito") == q.get("metavlito"):
                neo["stoixeia"][i]["t"] = _keimeno(e)
            else:
                lathi.append(f"στοιχείο {i}: «{_keimeno(e)}» στο SVG, «{q['t']}» στο ημερολόγιο")
    return neo, lathi
