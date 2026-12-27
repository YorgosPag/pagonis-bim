"""Είναι το ημερολόγιο αυτού ακριβώς του φύλλου; Το ημερολόγιο γράφεται όταν σχεδιάζεται το SVG. Αν το φύλλο ξαναβγεί ή
αλλάξει μετά, το DWG από παλιό ημερολόγιο θα ήταν άλλο σχέδιο με το ίδιο όνομα.

Κάθε στοιχείο του SVG συγκρίνεται με τη σειρά του με το ίδιο στοιχείο του ημερολογίου: σημεία, κέντρα, κείμενο, θέση.
Τα μεταβλητά πεδία της πινακίδας (data-metavlito) γράφονται ξανά όταν μπαίνει το φύλλο στο πακέτο: εκεί ισχύει το SVG.
"""

from __future__ import annotations

import copy
import re
from typing import Any
from xml.etree import ElementTree

NS = "{http://www.w3.org/2000/svg}"
EIDOS = {"path": "poly", "circle": "kyklos", "g": "text", "text": "text", "image": "eikona"}
ANOXI = 0.0051  # το SVG γράφει τα mm με δύο δεκαδικά


def _arithmoi(t: str) -> list[float]:
    return [float(v) for v in re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", t)]


def _thesi(e: ElementTree.Element, eidos: str) -> list[float]:
    if eidos == "poly":
        return _arithmoi(e.get("d", ""))
    if eidos == "kyklos":
        return [float(e.get(k, "nan")) for k in ("cx", "cy", "r")]
    if e.tag == NS + "g":
        return _arithmoi(e.get("transform", "").partition("matrix(")[2])[4:6]
    if eidos == "eikona":
        return [float(e.get(k, "nan")) for k in ("x", "y", "width", "height")]
    return [float(e.get(k, "nan")) for k in ("x", "y")]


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
    return [fill, grammi if paxos else "none", paxos, e.get("stroke-dasharray") if eidos == "poly" else None]


def _opsi_imerologiou(q: dict[str, Any]) -> list[Any]:
    if q["e"] == "eikona":
        return []
    if q["e"] == "text":
        return [q["col"]]
    pen = float(q["pen"] or 0)
    return [q["fill"], q["col"] if pen else "none", pen, q["dash"] if q["e"] == "poly" else None]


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
    neo, lathi = copy.deepcopy(j), []
    for i, (e, q) in enumerate(zip(E, S, strict=True)):
        eidos = EIDOS[e.tag.removeprefix(NS)]
        if eidos != q["e"]:
            lathi.append(f"στοιχείο {i}: {eidos} στο SVG, {q['e']} στο ημερολόγιο")
            continue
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
