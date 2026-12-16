"""Επικύρωση του μητρώου, νέος κανόνας και γραμμές ΙΣΤΟΡΙΚΟΥ / ημερολογίου (ΣΥΜΠ-03).

Το ιστορικό ζει στο Git (ένα commit ανά αλλαγή, με τον κωδικό Κ-xxx στο μήνυμα)· οι γραμμές του ΙΣΤΟΡΙΚΟ_CLAUDE.md
και του `_ΗΜΕΡΟΛΟΓΙΟ\\ΗΗΗΗ-ΜΜ.md` ΠΑΡΑΓΟΝΤΑΙ από τα πεδία του κανόνα — καμία χειρόγραφη αντιγραφή.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime
from functools import cache
from importlib import resources
from typing import Any

from jsonschema import Draft202012Validator

from .apothiki import Kanonas, Mitroo, arithmos

RE_HMEROLOGIO = re.compile(r"^## (\d{4}-\d{2}-\d{2}) \(\1/(\d+)\)", re.MULTILINE)


@cache
def _elegktis() -> Draft202012Validator:
    keimeno = resources.files(__package__).joinpath("sxhmata", "kanonas.schema.json").read_text(encoding="utf-8")
    return Draft202012Validator(json.loads(keimeno))


def epikyrosi_kanona(k: Kanonas) -> list[str]:
    return sorted(f"{k.kwdikos} · {e.json_path[2:] or '/'}: {e.message}" for e in _elegktis().iter_errors(k.dedomena))


def epikyrosi(m: Mitroo) -> list[str]:
    """Σχήμα κάθε κανόνα + διασταύρωση: διπλά NK_PLAN / json, αναφορές σε κανόνες που δεν υπάρχουν."""
    ev = [e for k in m.kanones.values() for e in epikyrosi_kanona(k)]
    for pedio in ("nk_plan", "json"):
        metrisi = Counter(str(k.dedomena[pedio]) for k in m.kanones.values() if pedio in k.dedomena)
        ev += [f"{pedio} «{t}»: σε {n} κανόνες" for t, n in metrisi.items() if n > 1]
    for onoma, lista in (("_nk_plan.json", m.nk_plan), ("_synexeia.json", m.synexeia)):
        for x in lista:
            kw = x.get("kanonas")
            pedio = "_nk_plan" if onoma == "_nk_plan.json" else "_synexeia"
            if kw is not None and (kw not in m.kanones or pedio not in m.kanones[kw].dedomena):
                ev.append(f"{onoma}: «{kw}» χωρίς κανόνα ή χωρίς πεδίο {pedio}")
    for k in m.kanones.values():
        if k.dedomena.get("_egx", {}).get("morfi") == "keimeno" and k.soma is None:
            ev.append(f"{k.kwdikos}: μορφή «keimeno» χωρίς αρχείο .md")
    return ev


def _epomenos_nk(m: Mitroo) -> str:
    """Ο επόμενος αριθμός NK_PLAN, με το ίδιο πλάτος (μηδενικά μπροστά) όπως ο σημερινός μεγαλύτερος («09» → «10»)."""
    arithmoi = [str(x["grammi"][0]) for x in m.nk_plan if "grammi" in x]
    arithmoi += [str(k.dedomena["nk_plan"]) for k in m.kanones.values() if "nk_plan" in k.dedomena]
    megistos = max(arithmoi, key=int, default="0")
    return str(int(megistos) + 1).zfill(len(megistos))


def neos_kanonas(m: Mitroo, prosxedio: dict[str, Any], pote: str | None = None) -> Kanonas:
    """Νέος κανόνας από πρόχειρο (titlos, keimeno, simeia, entoli.frasi, vasi, pedio, json, nk_plan_keimeno,
    προαιρετικά synexeia / katastasi). Κωδικός, §, NK_PLAN, έκδοση και ιστορικό μπαίνουν αυτόματα. Δεν γράφει τίποτα."""
    n = max((arithmos(kw) for kw in m.kanones), default=-1) + 1
    kw, nk = f"Κ-{n:03d}", _epomenos_nk(m)
    pote = pote or datetime.now().strftime("%d/%m/%Y %H:%M")
    entoli = prosxedio["entoli"] if isinstance(prosxedio["entoli"], dict) else {"frasi": prosxedio["entoli"]}
    d: dict[str, Any] = {
        "kwdikos": kw,
        "egxeiridio": f"§{n}",
        "nk_plan": nk,
        "json": prosxedio["json"],
        "titlos": prosxedio["titlos"],
        "keimeno": prosxedio["keimeno"],
        "simeia": list(prosxedio.get("simeia", [])),
        "entoli": {"pote": entoli.get("pote", pote), "frasi": entoli["frasi"]},
        "vasi": prosxedio["vasi"],
        "pedio": prosxedio["pedio"],
        "ekdosi": 1,
        "katastasi": prosxedio.get("katastasi", "ΕΓΚΕΚΡΙΜΕΝΟΣ"),
        "antikathista": list(prosxedio.get("antikathista", [])),
        "antikathistatai_apo": None,
        "istoriko": [{"ekdosi": 1, "pote": pote, "allagi": "νέος κανόνας"}],
        "_egx": {"morfi": "domimeno", "keno_meta_titlo": True, "kenes_telos": 2},
        "_nk_plan": [
            prosxedio["nk_plan_keimeno"],
            prosxedio.get("nk_plan_katastasi", "ISXYEI"),
            f"egxeiridio {n}; kanones_parametroi.json {prosxedio['json']}; kanones_mitroo.json K-{n:03d}",
        ],
    }
    if prosxedio.get("synexeia"):
        d["_synexeia"] = prosxedio["synexeia"]
    return Kanonas(d)


def prosthese(m: Mitroo, k: Kanonas) -> None:
    if k.kwdikos in m.kanones:
        raise ValueError(f"{k.kwdikos}: υπάρχει ήδη")
    m.kanones[k.kwdikos] = k
    m.nk_plan.append({"kanonas": k.kwdikos})
    if "_synexeia" in k.dedomena:
        m.synexeia.append({"kanonas": k.kwdikos})


def istoriko_grammi(k: Kanonas, anafora_git: str = "") -> str:
    """Γραμμή για το ΙΣΤΟΡΙΚΟ_CLAUDE.md, στη μορφή των σημερινών εγγραφών."""
    d = k.dedomena
    entoli = d["entoli"][0] if isinstance(d["entoli"], list) else d["entoli"]
    git = f" · {anafora_git}" if anafora_git else ""
    return (
        f"**{entoli['pote']} — {d['kwdikos']} {d['titlos']} (νέος καθολικός κανόνας, φωνή {entoli['frasi']}):** "
        f"{d['keimeno']} Εγχ. {d['egxeiridio']} · μητρώο {d['kwdikos']} · NK_PLAN {d['nk_plan']}"
        f" · json {d['json']}{git}.\n"
    )


def hmerologio_eggrafi(k: Kanonas, keimeno_hmerologiou: str, imera: str) -> str:
    """Εγγραφή για το `_ΗΜΕΡΟΛΟΓΙΟ\\ΗΗΗΗ-ΜΜ.md`: κωδικός ΗΗΗΗ-ΜΜ-ΗΗ/ΝΝ με τον επόμενο αύξοντα της ημέρας."""
    nn = max((int(a) for i, a in RE_HMEROLOGIO.findall(keimeno_hmerologiou) if i == imera), default=0) + 1
    d = k.dedomena
    return f"\n## {imera} ({imera}/{nn}) — Νέος κανόνας: {d['titlos']}\n- {d['keimeno']}\n"
