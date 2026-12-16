"""Διασταύρωση Κ-xxx (μητρώο) ↔ NK_PLAN ↔ κλειδί json ↔ KANONES_ERGOU (BLD-04).

Μόνο ΑΝΑΦΟΡΑ: οι διορθώσεις γίνονται από τον Claude στην πηγή. Κατηγορίες ευρημάτων:
  xoris_antistoixisi — κάτι δείχνει σε κάτι που δεν υπάρχει
  diples             — το ίδιο δηλώνεται δύο φορές
  antifaseis         — δύο πηγές λένε διαφορετικά πράγματα για το ίδιο
  domi               — η εγγραφή δεν ακολουθεί το δηλωμένο σχήμα
Το μητρώο είναι η ΜΟΝΗ πηγή μόνο από το Κ-077 / NK_PLAN 108 και μετά (Φ1)· τα 1–107 μεταφέρονται στη Φ2, άρα η
απουσία τους από το μητρώο αναφέρεται χωριστά ως «αναμενόμενη», όχι ως εύρημα.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from .pigi import Pigi

PROTO_NK_PLAN_F1 = 108
PROTO_EGX_F1 = 77
RE_KWDIKOS = re.compile(r"^Κ-(\d{3})$")  # ελληνικό Κ (U+039A), όπως στο μητρώο
RE_REF_K = re.compile(r"[ΚK]-(\d{3})")  # ελληνικό ή λατινικό K (το NK_PLAN είναι ASCII)
RE_EGX = re.compile(r"\begx(?:eiridio|\.)\s*((?:\d+\s*,\s*)*\d+)")
RE_JSON = re.compile(r"kanones_parametroi\.json\s+([A-Z][A-Z0-9_]+)")
RE_JSON_KE = re.compile(r"\bjson\s+([A-Z][A-Z0-9_]+)")
RE_MITROO = re.compile(r"kanones_mitroo\.json\s+[ΚK]-(\d{3})")
EGKRISI_NAI = frozenset({"EGKEKRIMENOS", "EGKEKRIMENO", "ISXYEI", "KANONAS", "APOFASI"})
EGKRISI_OXI = frozenset({"SXEDIO", "PROTASI", "ANALYSH", "PRODIAGRAFI", "MERIKO"})


@dataclass(frozen=True)
class Eyrima:
    kategoria: str
    pou: str
    ti: str


def _arithmoi_egx(keimeno: str) -> set[int]:
    return {int(x) for m in RE_EGX.finditer(keimeno) for x in m.group(1).split(",")}


def _nk(x: Any) -> str:
    return str(x).strip().lstrip("0") or "0"


def _plan_ana_arithmo(p: Pigi) -> dict[str, tuple[Any, ...]]:
    return {_nk(e[0]): e for e in p.nk_plan if e}


RE_TITLOS_EGX = re.compile(r"\([ΚK]-\d{3},\s*egx\.\s*(\d+)\)")


def _pedia(e: tuple[Any, ...]) -> tuple[str, str, str]:
    """(κείμενο, κατάσταση, αναφορές). Εγγραφή 3 πεδίων = χωρίς κατάσταση (το τρίτο είναι οι αναφορές)."""
    if len(e) >= 4:
        return str(e[1]), str(e[2]), str(e[3])
    if len(e) == 3:
        return str(e[1]), "", str(e[2])
    return (str(e[1]) if len(e) > 1 else ""), "", ""


def _anafores_plan(e: tuple[Any, ...]) -> str:
    return _pedia(e)[2]


def _dilomeno_egx(e: tuple[Any, ...]) -> set[int]:
    """Η ενότητα εγχειριδίου που ΔΗΛΩΝΕΙ η εγγραφή: «(K-nnn, egx. n)» στον τίτλο + το πεδίο αναφορών.
    Ό,τι αναφέρεται μέσα στο κείμενο κατάστασης («εφαρμογή στη φάση 2 του εγχ. 84») είναι παραπομπή, όχι δήλωση."""
    titlos, _, anafores = _pedia(e)
    return {int(n) for n in RE_TITLOS_EGX.findall(titlos)} | _arithmoi_egx(anafores)


def elegxos_mitroou(p: Pigi) -> list[Eyrima]:
    ev: list[Eyrima] = []
    kanones = p.mitroo.get("kanones", [])
    sxima = set(p.mitroo.get("_SXHMA", {}))
    katastaseis = set(p.mitroo.get("_KATASTASEIS", {}))
    yparxoun = {k.get("kwdikos") for k in kanones}
    for k in kanones:
        kw = str(k.get("kwdikos"))
        m = RE_KWDIKOS.match(kw)
        if not m:
            ev.append(Eyrima("domi", kw, "ο κωδικός δεν έχει τη μορφή Κ-nnn"))
        elif k.get("egxeiridio") != f"§{int(m.group(1))}":
            ev.append(Eyrima("antifaseis", kw, f"κωδικός {kw} αλλά εγχειρίδιο «{k.get('egxeiridio')}»"))
        if k.get("katastasi") not in katastaseis:
            ev.append(
                Eyrima(
                    "domi",
                    kw,
                    f"κατάσταση «{k.get('katastasi')}» εκτός _KATASTASEIS ({', '.join(sorted(katastaseis))})",
                )
            )
        if leipoun := sorted(sxima - set(k)):
            ev.append(Eyrima("domi", kw, f"λείπουν πεδία του _SXHMA: {', '.join(leipoun)}"))
        if exo := sorted(set(k) - sxima):
            ev.append(Eyrima("domi", kw, f"πεδία εκτός _SXHMA: {', '.join(exo)}"))
        for pedio in ("antikathista", "antikathistatai_apo"):
            for ref in RE_REF_K.findall(str(k.get(pedio) or "")):
                if f"Κ-{ref}" not in yparxoun:
                    ev.append(Eyrima("xoris_antistoixisi", kw, f"{pedio} → Κ-{ref}, που δεν υπάρχει στο μητρώο"))
    for pedio in ("kwdikos", "nk_plan", "json"):
        for timi, n in Counter(str(k.get(pedio)) for k in kanones).items():
            if n > 1:
                ev.append(Eyrima("diples", f"μητρώο.{pedio}", f"«{timi}» σε {n} κανόνες"))
    return ev


def _katastasi_plan(e: tuple[Any, ...]) -> str:
    katastasi = _pedia(e)[1]
    return katastasi.split(" ")[0].strip("(;,") if katastasi else ""


def elegxos_mitroo_plan(p: Pigi) -> list[Eyrima]:
    ev: list[Eyrima] = []
    plan = _plan_ana_arithmo(p)
    for k in p.mitroo.get("kanones", []):
        kw, nk = str(k.get("kwdikos")), _nk(k.get("nk_plan"))
        e = plan.get(nk)
        if e is None:
            ev.append(Eyrima("xoris_antistoixisi", kw, f"nk_plan {k.get('nk_plan')} δεν υπάρχει στο NK_PLAN"))
            continue
        refs = _anafores_plan(e)
        egx = _dilomeno_egx(e)
        m = RE_KWDIKOS.match(kw)
        if m and egx and int(m.group(1)) not in egx:
            ev.append(
                Eyrima(
                    "antifaseis", kw, f"NK_PLAN {nk} γράφει εγχειρίδιο {sorted(egx)}, το μητρώο {k.get('egxeiridio')}"
                )
            )
        json_plan = set(RE_JSON.findall(refs))
        if json_plan and k.get("json") not in json_plan:
            ev.append(
                Eyrima("antifaseis", kw, f"NK_PLAN {nk} δείχνει json {sorted(json_plan)}, το μητρώο «{k.get('json')}»")
            )
        for ref in RE_MITROO.findall(refs):
            if m and ref != m.group(1):
                ev.append(Eyrima("antifaseis", kw, f"NK_PLAN {nk} δείχνει kanones_mitroo.json Κ-{ref}"))
        kat = _katastasi_plan(e)
        if k.get("katastasi") == "ΕΓΚΕΚΡΙΜΕΝΟΣ" and kat in EGKRISI_OXI:
            ev.append(Eyrima("antifaseis", kw, f"μητρώο ΕΓΚΕΚΡΙΜΕΝΟΣ, NK_PLAN {nk} «{kat}»"))
        if k.get("katastasi") != "ΕΓΚΕΚΡΙΜΕΝΟΣ" and kat in EGKRISI_NAI:
            ev.append(Eyrima("antifaseis", kw, f"μητρώο «{k.get('katastasi')}», NK_PLAN {nk} «{kat}»"))
    return ev


def elegxos_mitroo_parametroi(p: Pigi) -> list[Eyrima]:
    ev: list[Eyrima] = []
    ana_json = {k.get("json"): k for k in p.mitroo.get("kanones", [])}
    for k in p.mitroo.get("kanones", []):
        kw, kl = str(k.get("kwdikos")), k.get("json")
        blok = p.parametroi.get(kl)
        if not isinstance(blok, dict):
            ev.append(Eyrima("xoris_antistoixisi", kw, f"κλειδί json «{kl}» δεν υπάρχει στο kanones_parametroi.json"))
            continue
        for pedio, timi_m in (("egxeiridio", k.get("egxeiridio")), ("nk_plan", k.get("nk_plan")), ("mitroo", kw)):
            if pedio in blok and _nk(blok[pedio]) != _nk(timi_m):
                ev.append(Eyrima("antifaseis", kw, f"json {kl}.{pedio} = «{blok[pedio]}», μητρώο «{timi_m}»"))
    for kl, blok in p.parametroi.items():
        if kl.startswith("_") or not isinstance(blok, dict) or kl in ana_json:
            continue
        egx = {int(x) for x in re.findall(r"§(\d+)", str(blok.get("egxeiridio", "")))}
        if any(n >= PROTO_EGX_F1 for n in egx):
            ev.append(
                Eyrima("xoris_antistoixisi", f"json {kl}", f"εγχειρίδιο {sorted(egx)} (Φ1) χωρίς κανόνα στο μητρώο")
            )
    return ev


def _plan_domi_kai_diples(p: Pigi) -> list[Eyrima]:
    ev: list[Eyrima] = []
    for e in p.nk_plan:
        if len(e) != 4:
            ev.append(
                Eyrima(
                    "domi",
                    f"NK_PLAN {e[0] if e else '?'}",
                    f"{len(e)} πεδία αντί για 4 (αριθμός, κείμενο, κατάσταση, αναφορές)",
                )
            )
    for nk, n in Counter(_nk(e[0]) for e in p.nk_plan if e).items():
        if n > 1:
            ev.append(Eyrima("diples", f"NK_PLAN {nk}", f"ο αριθμός εμφανίζεται {n} φορές"))
    arithmoi = sorted(int(_nk(e[0])) for e in p.nk_plan if e and _nk(e[0]).isdigit())
    if arithmoi and (kena := sorted(set(range(arithmoi[0], arithmoi[-1] + 1)) - set(arithmoi))):
        ev.append(Eyrima("domi", "NK_PLAN", f"κενά στην αρίθμηση: {kena}"))
    ana_egx: dict[int, list[str]] = defaultdict(list)
    for e in p.nk_plan:
        for n in _dilomeno_egx(e):
            ana_egx[n].append(_nk(e[0]))
    for n, nks in sorted(ana_egx.items()):
        if n >= PROTO_EGX_F1 and len(nks) > 1:
            ev.append(
                Eyrima("diples", f"εγχειρίδιο §{n}", f"το δηλώνουν {len(nks)} εγγραφές NK_PLAN: {', '.join(nks)}")
            )
    return ev


def elegxos_plan(p: Pigi) -> list[Eyrima]:
    ev = _plan_domi_kai_diples(p)
    sto_mitroo = {_nk(k.get("nk_plan")) for k in p.mitroo.get("kanones", [])}
    kwdikoi = {m.group(1) for k in p.mitroo.get("kanones", []) if (m := RE_KWDIKOS.match(str(k.get("kwdikos"))))}
    for e in p.nk_plan:
        if not e:
            continue
        nk, refs = _nk(e[0]), _anafores_plan(e)
        if nk.isdigit() and int(nk) >= PROTO_NK_PLAN_F1 and nk not in sto_mitroo:
            egx = sorted(_dilomeno_egx(e))
            ev.append(
                Eyrima(
                    "xoris_antistoixisi", f"NK_PLAN {nk}", f"χωρίς κανόνα Κ-xxx στο μητρώο (εγχειρίδιο {egx or '—'})"
                )
            )
        for kl in RE_JSON.findall(refs):
            if kl not in p.parametroi:
                ev.append(
                    Eyrima(
                        "xoris_antistoixisi",
                        f"NK_PLAN {nk}",
                        f"kanones_parametroi.json {kl}: δεν υπάρχει τέτοιο κλειδί",
                    )
                )
        for ref in RE_MITROO.findall(refs):
            if ref not in kwdikoi:
                ev.append(
                    Eyrima(
                        "xoris_antistoixisi", f"NK_PLAN {nk}", f"kanones_mitroo.json Κ-{ref}: δεν υπάρχει στο μητρώο"
                    )
                )
    return ev


def elegxos_kanones_ergou(p: Pigi) -> list[Eyrima]:
    ev: list[Eyrima] = []
    for kl, timi in p.kanones_ergou.items():
        if not isinstance(timi, (tuple, list)) or len(timi) != 3:
            ev.append(Eyrima("domi", f"KANONES_ERGOU {kl}", "όχι (κείμενο, πηγή, κατάσταση)"))
            continue
        for ref in RE_JSON_KE.findall(str(timi[1])):
            if ref not in p.parametroi:
                ev.append(
                    Eyrima("xoris_antistoixisi", f"KANONES_ERGOU {kl}", f"πηγή «json {ref}»: δεν υπάρχει τέτοιο κλειδί")
                )
    return ev


def elegxos_pigon(p: Pigi) -> list[Eyrima]:
    ev = [
        Eyrima("diples", "JSON", f"διπλό κλειδί (το json.load κρατά σιωπηλά το τελευταίο): {d}")
        for d in p.diples_kleidia
    ]
    ev += [Eyrima("diples", "neo_ktirio.py", f"διπλή ανάθεση: {d}") for d in p.diples_anatheseis]
    return ev


def diastavrose(p: Pigi) -> list[Eyrima]:
    ev: list[Eyrima] = []
    for f in (
        elegxos_pigon,
        elegxos_mitroou,
        elegxos_mitroo_plan,
        elegxos_mitroo_parametroi,
        elegxos_plan,
        elegxos_kanones_ergou,
    ):
        ev += f(p)
    return ev


def anamenomena_f2(p: Pigi) -> list[str]:
    """NK_PLAN 1–107 που δεν είναι ακόμη στο μητρώο: αναμενόμενο (μεταφορά Φ2), όχι εύρημα."""
    sto_mitroo = {_nk(k.get("nk_plan")) for k in p.mitroo.get("kanones", [])}
    return [
        _nk(e[0])
        for e in p.nk_plan
        if e and _nk(e[0]).isdigit() and int(_nk(e[0])) < PROTO_NK_PLAN_F1 and _nk(e[0]) not in sto_mitroo
    ]
