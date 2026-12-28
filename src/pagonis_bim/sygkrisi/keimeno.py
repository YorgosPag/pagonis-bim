"""Η λίστα «τι άλλαξε» σε απλό κείμενο, ανά όροφο (ΕΚΔ-02). Δουλεύει πάνω στο JSON, από όποια σύγκριση κι αν βγήκε."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

MEGISTO = 60  # χαρακτήρες ανά τιμή· ολόκληρη η τιμή είναι στο JSON
TITLOI = (("neo", "Νέα"), ("allaxe", "Άλλαξαν"), ("diagrafike", "Σβήστηκαν"))
PIGES = (("από", "pigi_palio"), ("σε", "pigi_neo"))
PEDIA = {
    "klasi": "κλάση",
    "orofos": "όροφος",
    "layer": "layer",
    "diastaseis": "διαστάσεις",
    "ogkos": "όγκος",
    "ylika": "υλικά",
    "Name": "όνομα",
}
MONADES = {"diastaseis": " m", "ogkos": " m³"}


def _arithmos(x: float) -> str:
    return (f"{x:.3f}".rstrip("0").rstrip(".") or "0").replace(".", ",")


_OPI = re.compile(r"^(οπ[ήέ]|opi|ope[sn]|opening|hole)", re.IGNORECASE)


def _timi(v: Any) -> str:
    if v in (None, "", []):
        return "κενό"
    if isinstance(v, bool):
        return "ναι" if v else "όχι"
    if isinstance(v, int | float):
        return _arithmos(float(v))
    if isinstance(v, list) and v and all(isinstance(x, int | float) for x in v):
        return " × ".join(_arithmos(x) for x in v)
    if isinstance(v, list):
        v = " + ".join(str(x) for x in v)
    s = " ".join(str(v).split())
    return s if len(s) <= MEGISTO else s[: MEGISTO - 1] + "…"


def _allagi(a: dict[str, Any]) -> str:
    p = a["pedio"]
    if p == "metakinisi":
        d = [f"{o} {'+' if x > 0 else '−'}{_arithmos(abs(x))}" for o, x in zip("xyz", a["meta"], strict=True) if x]
        return f"μετακινήθηκε {', '.join(d)} m"
    if p == "strofi":
        return f"στράφηκε {_arithmos(a['meta'])}°"
    if p == "sxima":
        return "απέκτησε σχήμα" if a["meta"] else "έχασε το σχήμα του"
    return f"{PEDIA.get(p, p)} {_timi(a['prin'])} → {_timi(a['meta'])}{MONADES.get(p, '')}"


def perigrafi(s: dict[str, Any]) -> str:
    """Οι αλλαγές ενός στοιχείου σε μία γραμμή."""
    al = s["allages"]
    if s["idio_perigramma"]:  # το στοιχείο δεν φαίνεται αλλαγμένο: η μετακίνηση είναι μόνο της αρχής των αξόνων του
        al = [a for a in al if a["eidos"] not in ("geometria", "topothetisi")]
        if not al:
            return "ίδια θέση και σχήμα, άλλαξε μόνο ο τρόπος που είναι γραμμένο"
    # όταν αλλάζει το σχήμα αλλάζουν και οι ποσότητές του: μία λέξη αρκεί, οι τιμές είναι στο JSON
    posotites = any(a["eidos"] == "geometria" for a in al) and any(a["pedio"].startswith("Qto_") for a in al)
    r = [_allagi(a) for a in al if not (posotites and a["pedio"].startswith("Qto_"))]
    if posotites:
        r.append("και οι ποσότητές του")
    if "geometria" in s["eidi_allagis"] and not s["idio_perigramma"] and not any(a["eidos"] == "geometria" for a in al):
        r.append("άλλαξε σχήμα, με ίδιες εξωτερικές διαστάσεις και όγκο")
    return " · ".join(r)


def opi_xoris_sxima(s: dict[str, Any]) -> list[str]:
    """Ιδιότητες που λένε ότι έγινε οπή, ενώ το σχήμα έμεινε ίδιο: η οπή γράφτηκε αλλά δεν κόπηκε."""
    if s["katastasi"] != "allaxe" or ("geometria" in s["eidi_allagis"] and not s["idio_perigramma"]):
        return []
    return [
        a["pedio"]
        for a in s["allages"]
        if a["eidos"] == "idiotites"
        and a["meta"] not in (None, "", False)
        and _OPI.search(a["pedio"].rpartition(".")[2])
    ]


def _onoma(s: dict[str, Any]) -> str:
    return f"«{s['onoma']}»" if s["onoma"] else str(s["global_id"])


def _meri(stoixeia: list[dict[str, Any]]) -> str:
    n = Counter(s["katastasi"] for s in stoixeia)
    return ", ".join(f"{t.lower()} {n[k]}" for k, t in TITLOI if n[k])


def _orofos(stoixeia: list[dict[str, Any]]) -> list[str]:
    ids = {s["global_id"]: s for s in stoixeia}
    meri: dict[str, list[dict[str, Any]]] = defaultdict(list)
    kyria = []
    for s in stoixeia:
        if s["goneas"]:
            meri[s["goneas"]].append(s)
        else:
            kyria.append(s)
    r = []
    for kat, titlos in TITLOI:
        omades: dict[tuple[str, str], list[str]] = defaultdict(list)
        for s in kyria:
            if s["katastasi"] != kat:
                continue
            t = perigrafi(s) if kat == "allaxe" else ""
            if m := meri.get(s["global_id"]):
                # νέο ή σβησμένο μαζί με τα μέρη του: μετριούνται, δεν επαναλαμβάνονται
                q = f"με {len(m)} μέρη" if all(x["katastasi"] == kat != "allaxe" for x in m) else f"μέρη: {_meri(m)}"
                t = f"{t} · {q}" if t else q
            omades[(s["klasi"], t)].append(_onoma(s))
        if omades:
            r.append(f"  {titlos} ({sum(len(x) for x in omades.values())})")
        for (klasi, t), onomata in sorted(omades.items()):
            plithos = f" ({len(onomata)})" if len(onomata) > 1 else ""
            r.append(f"    {klasi} {', '.join(sorted(onomata))}{plithos}{': ' + t if t else ''}")
    orfana = {g: m for g, m in meri.items() if g not in ids or ids[g]["goneas"]}
    r += [
        f"  ΠΡΟΣΟΧΗ {s['klasi']} {_onoma(s)}: γράφτηκε «{p.rpartition('.')[2]}» αλλά το σχήμα έμεινε ίδιο"
        for s in stoixeia
        for p in opi_xoris_sxima(s)
    ]
    if orfana:
        r.append(f"  Άλλαξαν μόνο μέρη τους ({len(orfana)})")
        omades2: dict[str, list[str]] = defaultdict(list)
        for g, m in orfana.items():
            omades2[_meri(m)].append(f"«{m[0]['goneas_onoma']}»" if m[0]["goneas_onoma"] else g)
        r += [f"    {', '.join(sorted(o))}: {t}" for t, o in sorted(omades2.items())]
    return r


def keimeno(d: dict[str, Any]) -> str:
    sy = d["synopsi"]
    r = [
        "Τι άλλαξε",
        *(f"  {t}: {d[k]['arxeio']} (sha256 {d[k]['sha256'][:12]})" for t, k in PIGES),
        f"Νέα {sy['neo']} · άλλαξαν {sy['allaxe']} · σβήστηκαν {sy['diagrafike']} · ίδια {sy['adiallaktes']}",
        "Η λίστα μόνο ενημερώνει. Δεν αλλάζει και δεν εγκρίνει τίποτα.",
    ]
    ana: dict[str | None, list[dict[str, Any]]] = defaultdict(list)
    for s in d["stoixeia"]:
        ana[s["orofos"]].append(s)
    for o in [*d["orofoi"], None]:
        if o in ana:
            r += ["", f"Όροφος {o}" if o is not None else "Χωρίς όροφο", *_orofos(ana[o])]
    if d["anafores"]:
        r += ["", "Δεν διαβάστηκαν σωστά", *(f"  {a}" for a in d["anafores"])]
    return "\n".join(r) + "\n"
