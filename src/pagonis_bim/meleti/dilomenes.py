"""Δηλωμένες θέσεις επίπλων και συσκευών (ADR-0021): εγκεκριμένη διάταξη που δεν είναι ακόμη στο μοντέλο.

Το αρχείο (JSON, εκτός git) λέει ανά ακίνητο τι μπαίνει πού, σε μέτρα του μοντέλου::

    {"pigi": "…", "akinita": {"<κωδικός>": [
        {"n": "ΚΑΝΑΠΕΣ_3", "kouti_m": [x0, y0, x1, y1], "y": [0, 80], "orofos": "01", "vlepei": "Ν", "typos_ifc": ""}]}}

Προαιρετικά ``"ekkremotites": {"<κωδικός>": [{"t": "…", "orofos": "05"}]}``: γνωστή εκκρεμότητα του έργου, γράφεται στη
μελέτη ως ΠΡΟΣΟΧΗ (``orofos`` προαιρετικό).

Το μοντέλο κερδίζει πάντα: είδος που υπάρχει ήδη σε αυτό (ή στα Η/Μ) δεν ξαναμπαίνει, γράφεται η διαφορά θέσης.
``vlepei``: προς τα πού κοιτά η μπροστινή πλευρά, στα σημεία του σχεδίου (Β = +y)· από εκεί ξεκινά η ζώνη χρήσης.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from shapely.geometry import box

from . import kanones as kn
from .prothema import oikogeneia_epiplou, oikogeneia_syskeyis
from .xwroi import Xwroi, polygono

VLEPEI: dict[str, tuple[float, float]] = {"Α": (1, 0), "Δ": (-1, 0), "Β": (0, 1), "Ν": (0, -1)}
_KOUZ = "ΚΟΥΖ_"


def diavase(arxeio: Path) -> dict[str, Any]:
    """Το αρχείο των θέσεων, ελεγμένο· κάθε λάθος με το ακίνητο και τη σειρά του, όχι ένα τη φορά."""
    d = json.loads(arxeio.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or not str(d.get("pigi") or "").strip() or not isinstance(d.get("akinita"), dict):
        raise ValueError(f"θέσεις {arxeio.name}: θέλει pigi (όχι κενή) και akinita")
    lathi: list[str] = []
    for kod, eidi in d["akinita"].items():
        for i, e in enumerate(eidi, 1):
            k = e.get("kouti_m")
            if not str(e.get("n") or "").strip():
                lathi.append(f"{kod} #{i}: χωρίς όνομα")
            if (
                not isinstance(k, list)
                or len(k) != 4
                or not all(isinstance(v, int | float) and math.isfinite(v) for v in k)
                or k[0] >= k[2]
                or k[1] >= k[3]
            ):
                lathi.append(f"{kod} #{i}: kouti_m θέλει [x0, y0, x1, y1] με x0 < x1, y0 < y1")
            y = e.get("y", [0, 0])
            if not isinstance(y, list) or len(y) != 2 or not y[0] <= y[1]:
                lathi.append(f"{kod} #{i}: y θέλει [κάτω, πάνω] σε εκ.")
            if e.get("vlepei") not in (None, *VLEPEI):
                lathi.append(f"{kod} #{i}: vlepei θέλει {', '.join(VLEPEI)}")
    for kod, ekkr in d.get("ekkremotites", {}).items():
        lathi += [f"{kod}: εκκρεμότητα χωρίς κείμενο" for x in ekkr if not str(x.get("t") or "").strip()]
    if lathi:
        raise ValueError(f"θέσεις {arxeio.name}: {'; '.join(lathi)}")
    return d


def _idio_eidos(m: Mapping[str, Any], n: Mapping[str, Any], kan: Mapping[str, Any], enthetoi: Iterable[str]) -> bool:
    """Το ``m`` του μοντέλου είναι το ίδιο είδος με το δηλωμένο ``n``; Σκέτη λεκάνη νεροχύτη και το ντουλάπι της δεν
    είναι: η μία μπαίνει μέσα στο άλλο."""
    typos = str(m.get("typos_ifc") or "")
    if typos in enthetoi and str(n["n"]).startswith(_KOUZ):
        return False
    return oikogeneia_syskeyis(m["n"], kan, typos) == oikogeneia_syskeyis(n["n"], kan, str(n.get("typos_ifc") or ""))


def prosthese(
    d: dict[str, Any], theseis: Mapping[str, Any], pl: Any, kan: Mapping[str, Any], kodikos: str, orofos: str
) -> list[str]:
    """Βάζει στη σελίδα ``d`` τα δηλωμένα είδη του ακινήτου ``kodikos`` και επιστρέφει όσα δεν μπήκαν, με τον λόγο.

    Κάθε γραμμή που επιστρέφεται γράφεται και στο ``res`` ως ΠΡΟΣΟΧΗ.
    """
    dika = [
        e for e in theseis["akinita"].get(kodikos, []) if e.get("orofos") is None or str(e["orofos"]) == str(orofos)
    ]
    k = dict(kan)
    enthetoi = kn.timi(k, "genika", "enthetoi_typoi_ifc")
    ena = set(kn.timi(k, "topothetisi", "ena_ana_epipedo"))
    anoxi = float(kn.timi(k, "genika", "anoxi_dilomenis_thesis_cm")) * float(pl.k) / 100.0
    xwroi = Xwroi(d.get("rooms", []), polygono)
    montelo = [(e, xwroi.kleidi(e.get("xwros"), q), q) for e in d["epipla"] if (q := polygono(e.get("p"))) is not None]
    me_pagko = {x for e, x, _ in montelo if oikogeneia_epiplou(e, kan) == "ΚΟΥΖ"}
    prosoxi: list[str] = []
    nea: list[tuple[dict[str, Any], str, Any]] = []
    for e in dika:
        q = polygono(pl.polygono(box(*e["kouti_m"])))
        x = max(xwroi.q, key=lambda i: xwroi.q[i].intersection(q).area, default=None) if q is not None else None
        if q is None or x is None or xwroi.q[x].intersection(q).area <= 0:
            prosoxi.append(f"δηλωμένη θέση {e['n']}: πέφτει έξω από τους χώρους του ακινήτου, δεν μπήκε")
            continue
        nea.append((dict(e), x, q))
    # ένα προς ένα με το πιο κοντινό του μοντέλου, στον ίδιο χώρο (ή σε όλο το επίπεδο, για ό,τι υπάρχει μία φορά)
    zeygi: dict[int, int] = {}
    for _, i, j in sorted(
        (qm.centroid.distance(q.centroid), i, j)
        for i, (e, x, q) in enumerate(nea)
        for j, (m, xm, qm) in enumerate(montelo)
        if (x == xm or oikogeneia_syskeyis(e["n"], kan) in ena) and _idio_eidos(m, e, kan, enthetoi)
    ):
        if i not in zeygi and j not in zeygi.values():
            zeygi[i] = j
    for x in sorted({x for i, (e, x, _) in enumerate(nea) if x in me_pagko and str(e["n"]).startswith(_KOUZ)}):
        prosoxi.append(f"δηλωμένη κουζίνα ({x}): το μοντέλο έχει ήδη πάγκο, μένει του μοντέλου")
    keimeno = f"δηλωμένη θέση ({theseis['pigi']})"
    for i, (e, x, q) in enumerate(nea):
        if i in zeygi:
            m, _, qm = montelo[zeygi[i]]
            apostasi = qm.centroid.distance(q.centroid)
            if apostasi <= anoxi:
                if e.get("vlepei"):
                    m["vlepei"] = e["vlepei"]
            else:
                ek = round(apostasi * 100.0 / float(pl.k))
                prosoxi.append(f"{m['n']} ({x}): η δηλωμένη θέση είναι {ek} εκ. πιο πέρα, σχεδιάζεται του μοντέλου")
            continue
        if x in me_pagko and str(e["n"]).startswith(_KOUZ):
            continue
        y0, y1 = e.get("y", [0, 0])
        d["epipla"].append(
            {
                "n": e["n"],
                "kwd": "",
                "perigrafh": str(e["n"]).replace("_", " ").capitalize(),
                "syntomo": "",
                "xwros": xwroi.onoma_tou(x),
                "p": pl.polygono(box(*e["kouti_m"])),
                "y0": float(y0),
                "y1": float(y1),
                "kokkino": False,
                "tag": [],
                "protasi": keimeno,
                "anoigma": "",
                "fora": "",
                "typos_ifc": str(e.get("typos_ifc") or ""),
                "global_id": "",
                **({"vlepei": e["vlepei"]} if e.get("vlepei") else {}),
            }
        )
    prosoxi += [
        f"γνωστή εκκρεμότητα: {x['t']}"
        for x in theseis.get("ekkremotites", {}).get(kodikos, [])
        if x.get("orofos") is None or str(x["orofos"]) == str(orofos)
    ]
    dothikan = {str(e.get("kwd")) for e in d["epipla"]}
    kodikoi = (kw for i in range(1, 10**6) if (kw := f"ΔΘ{i:02d}") not in dothikan)
    for e in d["epipla"]:
        if not e.get("kwd") and e["protasi"] == keimeno:
            e["kwd"] = next(kodikoi)
    d.setdefault("res", []).extend(["ΠΡΟΣΟΧΗ", p] for p in prosoxi)
    if "summary" in d:
        d["summary"]["PROSOXH"] = int(d["summary"].get("PROSOXH", 0)) + len(prosoxi)
    return prosoxi
