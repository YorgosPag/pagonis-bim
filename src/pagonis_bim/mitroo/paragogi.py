"""Παραγωγή από το μητρώο: εγχειρίδιο, ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ του ΣΥΝΕΧΕΙΑ, NK_PLAN (ASCII), `kanones_mitroo.json`.

Κάθε παραγόμενο φέρει σήμανση «ΠΑΡΑΓΟΜΕΝΟ — αλλαγή μόνο στο μητρώο». Οι συναρτήσεις είναι καθαρές (κείμενο → κείμενο):
η εγγραφή στον δίσκο γίνεται από τον καλούντα, ώστε η ίδια παραγωγή να ελέγχεται πρώτα σε δοκιμαστικό φάκελο.
"""

from __future__ import annotations

import re
from typing import Any

from .apothiki import Kanonas, Mitroo, json_keimeno

SIMANSI_MD = "<!-- ΠΑΡΑΓΟΜΕΝΟ — αλλαγή μόνο στο μητρώο (pagonis-bim/mitroo, ΣΥΜΠ-03): `pagonis-bim kanonas neos` -->\n"
SYNEXEIA_TITLOS = "ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ\n"
SYNEXEIA_ARXI = "<!-- ΠΑΡΑΓΟΜΕΝΟ: ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ — αλλαγή μόνο στο μητρώο (pagonis-bim/mitroo, ΣΥΜΠ-03) -->\n"
SYNEXEIA_TELOS = "<!-- /ΠΑΡΑΓΟΜΕΝΟ -->\n"
NK_ARXI = "# >>> PARAGOMENO apo to mitroo (pagonis-bim/mitroo, SYMP-03) - allagi MONO sto mitroo\n"
NK_TELOS = "# <<< PARAGOMENO\n"
RE_SIMEIO = re.compile(r"^(\d+[α-ω]?)\s+(.*)$", re.DOTALL)


class SfalmaParagogis(ValueError):
    """Το αρχείο-στόχος δεν έχει τη δομή που περιμένει η παραγωγή (π.χ. λείπει το NK_PLAN)."""


# ---------- εγχειρίδιο ----------


def epikefalida_proepilogi(d: dict[str, Any]) -> str:
    entoli = d["entoli"][0] if isinstance(d["entoli"], list) else d["entoli"]
    return f"{d['titlos']} — καθολικός κανόνας (Γιώργος {entoli['pote']})"


def _lista(timi: Any) -> list[Any]:
    return list(timi) if isinstance(timi, list) else [timi]


def _simeio(s: str) -> str:
    m = RE_SIMEIO.match(s)
    return f"- **{m.group(1)}.** {m.group(2)}\n" if m else f"- {s}\n"


def soma_domimeno(k: Kanonas) -> tuple[str, str]:
    """(πριν από την αφήγηση, μετά): το σώμα μιας ενότητας με μορφή «domimeno», χωρίς την επικεφαλίδα."""
    d = k.dedomena
    egx = d.get("_egx", {})
    arxi = "\n" if egx.get("keno_meta_titlo", True) else ""
    arxi += "".join(f"- **Εντολή:** {e['frasi']}\n" for e in _lista(d["entoli"]))
    arxi += f"- **Κανόνας:** {d['keimeno']}\n" + "".join(_simeio(s) for s in d["simeia"])
    vasi = " · ".join(_lista(d["vasi"]))
    telos = (
        f"- **Βάση:** {vasi} · {d['kwdikos']} στο μητρώο · NK_PLAN {d['nk_plan']}"
        f" · `kanones_parametroi.json` → {d['json']}.\n" + "\n" * int(egx.get("kenes_telos", 2))
    )
    return arxi, telos


def enotita(k: Kanonas) -> str:
    egx = k.dedomena.get("_egx", {})
    if egx.get("morfi") == "ektos":  # στο μητρώο χωρίς ενότητα εγχειριδίου (εύρημα της μεταφοράς)
        return ""
    epikefalida = egx.get("epikefalida") or epikefalida_proepilogi(k.dedomena)
    titlos = f"## {k.arithmos}. {epikefalida}\n"
    if egx.get("morfi") == "keimeno":
        return titlos + (k.soma or "")
    arxi, telos = soma_domimeno(k)
    return titlos + arxi + (k.soma or "") + telos


def egxeiridio(m: Mitroo, simansi: bool = True) -> str:
    return (SIMANSI_MD if simansi else "") + m.arxi + "".join(enotita(k) for k in m.kanones.values())


# ---------- kanones_mitroo.json (συμβατό με ό,τι διαβάζουν σήμερα τα scripts) ----------


def einai_domimenos(k: Kanonas) -> bool:
    return "titlos" in k.dedomena


def mitroo_json(m: Mitroo) -> str:
    kanones = [{a: b for a, b in k.dedomena.items() if not a.startswith("_")} for k in m.kanones.values()]
    return json_keimeno({**m.meta, "kanones": [k for k in kanones if "titlos" in k]})


# ---------- ΣΥΝΕΧΕΙΑ: ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ ----------


def synexeia_grammes(m: Mitroo) -> list[str]:
    grammes: list[str] = []
    for x in m.synexeia:
        if "kanonas" in x:
            grammes.append(m.kanones[x["kanonas"]].dedomena["_synexeia"])
        else:
            grammes.append(x["grammi"])
    return [g + "\n" for g in grammes]


def _orio_synexeias(grammes: list[str]) -> tuple[int, int]:
    """(πρώτη γραμμή, μετά την τελευταία) της λίστας ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ: με σημάνσεις αν υπάρχουν, αλλιώς ως την κενή."""
    try:
        i = grammes.index(SYNEXEIA_TITLOS) + 1
    except ValueError as e:
        raise SfalmaParagogis("ΣΥΝΕΧΕΙΑ: δεν βρέθηκε η γραμμή «ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ»") from e
    if i < len(grammes) and grammes[i] == SYNEXEIA_ARXI:
        if SYNEXEIA_TELOS not in grammes[i:]:
            raise SfalmaParagogis("ΣΥΝΕΧΕΙΑ: σήμανση αρχής χωρίς σήμανση τέλους")
        return i, grammes.index(SYNEXEIA_TELOS, i) + 1
    j = i
    while j < len(grammes) and grammes[j].strip():
        j += 1
    return i, j


def synexeia(keimeno: str, m: Mitroo, simansi: bool = True) -> str:
    grammes = keimeno.splitlines(keepends=True)
    i, j = _orio_synexeias(grammes)
    nea = synexeia_grammes(m)
    if simansi:
        nea = [SYNEXEIA_ARXI, *nea, SYNEXEIA_TELOS]
    return "".join(grammes[:i] + nea + grammes[j:])


def synexeia_pagioi(keimeno: str) -> list[str]:
    """Οι σημερινές γραμμές της λίστας (χωρίς τις σημάνσεις), για τη μεταφορά και τον έλεγχο."""
    grammes = keimeno.splitlines(keepends=True)
    i, j = _orio_synexeias(grammes)
    return [g.rstrip("\n") for g in grammes[i:j] if g not in (SYNEXEIA_ARXI, SYNEXEIA_TELOS)]


# ---------- NK_PLAN (neo_ktirio.py, μόνο ASCII) ----------


def grammi_nk(timi: list[str], esoxi: int = 4) -> str:
    keimeno = f"{' ' * esoxi}({', '.join(repr(str(x)) for x in timi)}),\n"
    if not keimeno.isascii():
        raise SfalmaParagogis(f"NK_PLAN {timi[0]}: μη ASCII χαρακτήρας (το C4D R15 θέλει μόνο ASCII)")
    return keimeno


def nk_plan_grammes(m: Mitroo) -> list[str]:
    grammes = ["NK_PLAN = [\n"]
    for x in m.nk_plan:
        if "sxolio" in x:
            grammes.append(x["sxolio"] + "\n")
        elif "kanonas" in x:
            d = m.kanones[x["kanonas"]].dedomena
            grammes.append(grammi_nk([d["nk_plan"], *d["_nk_plan"]], int(x.get("esoxi", 4))))
        else:
            grammes.append(grammi_nk(x["grammi"], int(x.get("esoxi", 4))))
    return [*grammes, "]\n"]


def _orio_nk(grammes: list[str]) -> tuple[int, int]:
    arxes = [i for i, g in enumerate(grammes) if g.startswith("NK_PLAN = [")]
    if len(arxes) != 1:
        raise SfalmaParagogis(f"neo_ktirio.py: {len(arxes)} αναθέσεις «NK_PLAN = [» (περιμένω μία)")
    i = arxes[0]
    j = next((n for n in range(i + 1, len(grammes)) if grammes[n].rstrip("\r\n") == "]"), None)
    if j is None:
        raise SfalmaParagogis("neo_ktirio.py: δεν κλείνει το NK_PLAN («]» στην αρχή γραμμής)")
    if i > 0 and grammes[i - 1] == NK_ARXI and j + 1 < len(grammes) and grammes[j + 1] == NK_TELOS:
        return i - 1, j + 2
    return i, j + 1


def neo_ktirio(keimeno: str, m: Mitroo, simansi: bool = True) -> str:
    grammes = keimeno.splitlines(keepends=True)
    i, j = _orio_nk(grammes)
    nea = nk_plan_grammes(m)
    if simansi:
        nea = [NK_ARXI, *nea, NK_TELOS]
    return "".join(grammes[:i] + nea + grammes[j:])


def nk_plan_tmima(keimeno: str) -> str:
    """Το σημερινό μπλοκ NK_PLAN (χωρίς σημάνσεις), για σύγκριση."""
    grammes = keimeno.splitlines(keepends=True)
    i, j = _orio_nk(grammes)
    return "".join(g for g in grammes[i:j] if g not in (NK_ARXI, NK_TELOS))
