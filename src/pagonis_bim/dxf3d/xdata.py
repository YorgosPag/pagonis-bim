"""Τα κρυφά στοιχεία κάθε οντότητας (XDATA), γράψιμο και διάβασμα.

`PAGONIS_IFC`: ζεύγη όνομα / τιμή με όσα χρειάζεται η επόμενη εισαγωγή. `PAGONIS_PSET`: όσα Pset ζητήθηκαν, με τα
ονόματα και τους τύπους του IFC. Η αρχική θέση, το layer και το handle γράφονται ως κείμενο: τα κανονικά handles τα
αλλάζει το CAD στην εισαγωγή, και τα σημεία των XDATA (1011) μετακινούνται μαζί με την οντότητα. Έτσι φαίνεται μετά αν
κάτι είναι στη θέση του, μετακινήθηκε, αντιγράφηκε ή είναι νέο.

Όρια του DXF: 255 bytes ανά κείμενο (οδηγός DXF της Autodesk), 16 kB ανά οντότητα (τεκμηρίωση ezdxf).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from typing import Any

APPID = "PAGONIS_IFC"
APPID_PSET = "PAGONIS_PSET"
MEGISTO_KEIMENO = 250  # bytes ανά κομμάτι, κάτω από το όριο των 255
MEGISTO_ONTOTITAS = 16000  # bytes, κάτω από το όριο των 16 kB
_INT32 = 2**31

Tag = tuple[int, Any]


def _kodika(s: str) -> str:
    """Αλλαγή γραμμής και άλλοι χαρακτήρες ελέγχου με «^», όπως στα κείμενα του DXF: ωμοί θα χαλούσαν το αρχείο."""
    return "".join("^ " if c == "^" else f"^{chr(ord(c) + 64)}" if ord(c) < 32 else c for c in s)


def _apokodika(s: str) -> str:
    r, i = [], 0
    while i < len(s):
        if s[i] == "^" and i + 1 < len(s):
            r.append("^" if s[i + 1] == " " else chr(ord(s[i + 1]) - 64))
            i += 2
        else:
            r.append(s[i])
            i += 1
    return "".join(r)


def _kommatia(s: str) -> list[str]:
    r, t, n = [], "", 0
    for c in s:
        b = len(c.encode())
        if n + b > MEGISTO_KEIMENO:
            r.append(t)
            t, n = "", 0
        t += c
        n += b
    return [*r, t]


def _timi(v: Any) -> list[Tag]:
    if isinstance(v, bool):
        return [(1070, int(v))]
    if isinstance(v, int) and -_INT32 <= v < _INT32:
        return [(1071, v)]
    if isinstance(v, int | float):
        return [(1040, float(v))]
    k = _kommatia(_kodika(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, default=str)))
    if len(k) == 1:
        return [(1000, k[0])]
    return [(1002, "{"), *((1000, x) for x in k), (1002, "}")]


def _zevgi(d: dict[str, Any]) -> list[Tag]:
    return [t for k, v in d.items() if v is not None for t in [(1000, _kodika(k)), *_timi(v)]]


def _bytes(tags: Iterable[Tag]) -> int:
    # κάθε εγγραφή: 1 byte κωδικός, και κείμενο με 3 ακόμη (μήκος, κωδικοσελίδα) ή αριθμός ως 8
    return sum(1 + (3 + len(v.encode()) if isinstance(v, str) else 8) for _, v in tags)


def grapse_xdata(e: Any, idio: dict[str, Any], psets: dict[str, dict[str, Any]]) -> list[str]:
    """Γράφει τα στοιχεία στην οντότητα. Επιστρέφει τα Pset που δεν χώρεσαν (γράφονται ολόκληρα ή καθόλου)."""
    tags = _zevgi(idio)
    n = _bytes(tags)
    if n > MEGISTO_ONTOTITAS:
        raise ValueError(f"{idio.get('GlobalId')}: τα βασικά στοιχεία δεν χωρούν στα XDATA ({n} bytes)")
    e.set_xdata(APPID, tags)
    exo, ola = [], []
    for onoma, d in psets.items():
        t = [(1000, _kodika(onoma)), (1002, "{"), *_zevgi(d), (1002, "}")]
        if n + _bytes(t) > MEGISTO_ONTOTITAS:
            exo.append(onoma)
            continue
        ola += t
        n += _bytes(t)
    if ola:
        e.set_xdata(APPID_PSET, ola)
    return exo


def _mia(it: Iterator[Tag]) -> Any:
    k, v = next(it)
    if k == 1002:
        r = []
        for k2, v2 in it:
            if k2 == 1002:
                break
            r.append(v2)
        return _apokodika("".join(r))
    return bool(v) if k == 1070 else _apokodika(v) if k == 1000 else v


def _tags(e: Any, appid: str) -> list[Tag]:
    return [(t.code, t.value) for t in e.get_xdata(appid) if t.code != 1001] if e.has_xdata(appid) else []


def stoixeia(e: Any) -> dict[str, Any]:
    """Τα στοιχεία `PAGONIS_IFC` μιας οντότητας, κενό αν δεν έχει (νέα οντότητα του σχεδιαστή)."""
    it = iter(_tags(e, APPID))
    return {_apokodika(k): _mia(it) for _, k in it}


def idiotites(e: Any) -> dict[str, dict[str, Any]]:
    """Τα Pset μιας οντότητας, όπως ήταν στο IFC."""
    r: dict[str, dict[str, Any]] = {}
    it = iter(_tags(e, APPID_PSET))
    for _, onoma in it:
        next(it)
        d = r[_apokodika(onoma)] = {}
        for k, v in it:
            if k == 1002:
                break
            d[_apokodika(v)] = _mia(it)
    return r
