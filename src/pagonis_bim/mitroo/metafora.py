"""Μεταφορά (μία φορά) των σημερινών αρχείων του `_CLAUDE` στο μητρώο, ΧΩΡΙΣ καμία απώλεια.

Είσοδοι (μόνο ανάγνωση): ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ.md · ΣΥΝΕΧΕΙΑ_ΝΕΑ_ΣΥΝΕΔΡΙΑ.md · scripts\\kanones_mitroo.json ·
scripts\\neo_ktirio.py. Κάθε ενότητα «## n.» του εγχειριδίου γίνεται κανόνας Κ-nnn:
  - όσοι υπάρχουν ήδη στο μητρώο κρατούν όλα τα πεδία τους· αν η ενότητά τους βγαίνει ΑΚΡΙΒΩΣ από τα πεδία
    (+ αφήγηση), γίνονται «domimeno»· αλλιώς το σώμα μένει αυτούσιο («keimeno») και αναφέρεται η απόκλιση·
  - οι παλαιότεροι (§0–§76) μπαίνουν με το σώμα τους αυτούσιο — η δόμησή τους γίνεται σταδιακά, με PR ανά κανόνα.
Στο τέλος η παραγωγή ΧΩΡΙΣ σημάνσεις πρέπει να δίνει byte προς byte τα αρχικά· αλλιώς σφάλμα (τίποτα δεν γράφεται).
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from typing import Any

from . import paragogi as pg
from .apothiki import Kanonas, Mitroo

RE_ENOTITA = re.compile(r"^## (\d+)\. (.*)\n?$")
RE_REF = re.compile(r"Κ-(\d{3})|εγχ(?:ειρίδιο|\.)\s*§?(\d+)")


@dataclass
class Pigi:
    egxeiridio: str
    synexeia: str
    mitroo: str
    neo_ktirio: str


@dataclass
class Apotelesma:
    mitroo: Mitroo
    eyrimata: list[str] = field(default_factory=list)
    domimenoi: list[str] = field(default_factory=list)
    aytousioi_me_mitroo: list[str] = field(default_factory=list)


def _enotites(keimeno: str) -> tuple[str, list[tuple[int, str, str]]]:
    grammes = keimeno.splitlines(keepends=True)
    theseis = [i for i, g in enumerate(grammes) if g.startswith("## ")]
    for i in theseis:
        if not RE_ENOTITA.match(grammes[i]):
            raise ValueError(f"εγχειρίδιο γραμμή {i + 1}: επικεφαλίδα «## » χωρίς αριθμό ενότητας")
    enotites = []
    for a, i in enumerate(theseis):
        j = theseis[a + 1] if a + 1 < len(theseis) else len(grammes)
        m = RE_ENOTITA.match(grammes[i])
        assert m is not None
        enotites.append((int(m.group(1)), m.group(2), "".join(grammes[i + 1 : j])))
    arithmoi = [n for n, _, _ in enotites]
    if arithmoi != sorted(set(arithmoi)):
        raise ValueError("εγχειρίδιο: ενότητες διπλές ή εκτός σειράς")
    return "".join(grammes[: theseis[0]] if theseis else grammes), enotites


def _dokimase_domimeno(k: Kanonas, epikefalida: str, soma: str) -> bool:
    """Βρίσκει διάταξη (κενή μετά τον τίτλο, κενές στο τέλος) ώστε σώμα = πεδία + αφήγηση. Αλλάζει το k αν πετύχει."""
    for keno in (True, False):
        for kenes in range(4):
            egx: dict[str, Any] = {"morfi": "domimeno", "keno_meta_titlo": keno, "kenes_telos": kenes}
            if epikefalida != pg.epikefalida_proepilogi(k.dedomena):
                egx["epikefalida"] = epikefalida
            k.dedomena["_egx"] = egx
            try:
                arxi, telos = pg.soma_domimeno(k)
            except (KeyError, TypeError):
                return False
            if soma.startswith(arxi) and soma.endswith(telos) and len(arxi) + len(telos) <= len(soma):
                mesi = soma[len(arxi) : len(soma) - len(telos)]
                k.soma = mesi or None
                return True
    return False


def _kanones(ap: Apotelesma, enotites: list[tuple[int, str, str]], domimenoi: dict[str, dict[str, Any]]) -> None:
    for n, epikefalida, soma in enotites:
        kw = f"Κ-{n:03d}"
        if kw in domimenoi:
            k = Kanonas(dict(domimenoi.pop(kw)))
            if _dokimase_domimeno(k, epikefalida, soma):
                ap.domimenoi.append(kw)
            else:
                k.dedomena["_egx"] = {"morfi": "keimeno", "epikefalida": epikefalida}
                k.soma = soma
                ap.aytousioi_me_mitroo.append(kw)
        else:
            k = Kanonas(
                {"kwdikos": kw, "egxeiridio": f"§{n}", "_egx": {"morfi": "keimeno", "epikefalida": epikefalida}}
            )
            k.soma = soma
        ap.mitroo.kanones[kw] = k
    for kw, d in domimenoi.items():  # στο μητρώο χωρίς ενότητα: κρατιούνται, δεν μπαίνουν στο εγχειρίδιο
        ap.mitroo.kanones[kw] = Kanonas({**d, "_egx": {"morfi": "ektos"}})
        ap.eyrimata.append(f"{kw}: υπάρχει στο μητρώο χωρίς ενότητα στο εγχειρίδιο")


def _nk_plan(ap: Apotelesma, neo_ktirio: str) -> None:
    ana_nk = {str(k.dedomena["nk_plan"]): k for k in ap.mitroo.kanones.values() if "nk_plan" in k.dedomena}
    for g in pg.nk_plan_tmima(neo_ktirio).splitlines(keepends=True)[1:-1]:
        if g.lstrip().startswith("#"):
            ap.mitroo.nk_plan.append({"sxolio": g.rstrip("\n")})
            continue
        timi = [str(x) for x in ast.literal_eval(g.strip().rstrip(","))]
        esoxi = len(g) - len(g.lstrip(" "))
        if pg.grammi_nk(timi, esoxi) != g:
            raise ValueError(f"NK_PLAN {timi[0]}: η γραμμή δεν ξαναγράφεται ίδια — {g[:80]!r}")
        x: dict[str, Any]
        k = ana_nk.get(timi[0])
        if k is not None and "_nk_plan" not in k.dedomena:
            k.dedomena["_nk_plan"] = timi[1:]
            x = {"kanonas": k.kwdikos}
        else:
            x = {"grammi": timi}
        if esoxi != 4:
            x["esoxi"] = esoxi
        ap.mitroo.nk_plan.append(x)
    for nk, k in ana_nk.items():
        if "_nk_plan" not in k.dedomena:
            ap.eyrimata.append(f"{k.kwdikos}: NK_PLAN {nk} δεν υπάρχει στο neo_ktirio.py")


def _synexeia(ap: Apotelesma, synexeia: str) -> None:
    for g in pg.synexeia_pagioi(synexeia):
        arithmoi = {int(a or b) for a, b in RE_REF.findall(g)}
        kw = f"Κ-{next(iter(arithmoi)):03d}" if len(arithmoi) == 1 else ""
        k = ap.mitroo.kanones.get(kw)
        if k is not None and "_synexeia" not in k.dedomena:
            k.dedomena["_synexeia"] = g
            ap.mitroo.synexeia.append({"kanonas": kw})
        else:
            ap.mitroo.synexeia.append({"grammi": g})


def _elegxos_epistrofis(ap: Apotelesma, p: Pigi) -> None:
    m = ap.mitroo
    zeygi = {
        "ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ.md": (pg.egxeiridio(m, simansi=False), p.egxeiridio),
        "ΣΥΝΕΧΕΙΑ_ΝΕΑ_ΣΥΝΕΔΡΙΑ.md": (pg.synexeia(p.synexeia, m, simansi=False), p.synexeia),
        "neo_ktirio.py": (pg.neo_ktirio(p.neo_ktirio, m, simansi=False), p.neo_ktirio),
        "kanones_mitroo.json": (pg.mitroo_json(m), p.mitroo),
    }
    lathi = [onoma for onoma, (paragomeno, arxiko) in zeygi.items() if paragomeno != arxiko]
    if lathi:
        raise ValueError(f"η παραγωγή δεν δίνει πίσω τα αρχικά: {', '.join(lathi)} — η μεταφορά σταματά")


def metafere(p: Pigi) -> Apotelesma:
    dedomena = json.loads(p.mitroo)
    meta = {a: b for a, b in dedomena.items() if a != "kanones"}
    arxi, enotites = _enotites(p.egxeiridio)
    ap = Apotelesma(Mitroo(meta=meta, arxi=arxi))
    domimenoi = {str(k["kwdikos"]): k for k in dedomena["kanones"]}
    if len(domimenoi) != len(dedomena["kanones"]):
        ap.eyrimata.append("kanones_mitroo.json: διπλός κωδικός κανόνα")
    _kanones(ap, enotites, domimenoi)
    ap.mitroo.taxinomisi()
    _nk_plan(ap, p.neo_ktirio)
    _synexeia(ap, p.synexeia)
    _elegxos_epistrofis(ap, p)
    return ap
