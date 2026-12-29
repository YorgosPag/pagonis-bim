"""Τι ισχύει ακόμη, τι παραβιάζεται, τι άλλαξε στα σχέδια: μία γραμμή για κάθε πράγμα που θέλει απάντηση.

Οι λίστες δεν μετρούν τίποτα οι ίδιες. Ενώνουν τα αποτελέσματα των `apofaseis`, `sygkrisi` και `ifc-apo-dxf` για το ίδιο
IFC (ίδιο sha256). Ό,τι δεν ελέγχθηκε γίνεται γραμμή και αυτό: τίποτα δεν χάνεται σιωπηλά."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from ..apofaseis import ANAMENETAI, TIREITAI
from ..sygkrisi.keimeno import OPES, perigrafi

ISXYEI, PARAVIAZETAI, ALLAXE = "isxyei", "paraviazetai", "allaxe"
LISTES = {
    ISXYEI: "1. ΙΣΧΥΟΥΝ ΑΚΟΜΗ",
    PARAVIAZETAI: "2. ΠΑΡΑΒΙΑΖΟΝΤΑΙ Ή ΔΕΝ ΕΛΕΓΧΘΗΚΑΝ",
    ALLAXE: "3. ΑΛΛΑΞΑΝ ΣΤΑ ΣΧΕΔΙΑ",
}
EGKRINETAI, APORRIPTETAI = "egkrinetai", "aporriptetai"
APANTISEIS = {EGKRINETAI: "εγκρίθηκε", APORRIPTETAI: "απορρίφθηκε"}
EKDOSI = "1.0"
MAX_STOIXEIA = 12  # ανά γραμμή στο κείμενο· το JSON τα έχει όλα
KATASTASEIS = {"neo": "νέα", "diagrafike": "σβήστηκαν", "allaxe": "άλλαξαν"}
EIDI = {
    "geometria": "σχήμα",
    "topothetisi": "θέση",
    "idiotites": "ιδιότητες",
    "ylika": "υλικά",
    "klasi": "κλάση",
    "layer": "layer",
    "orofos": "όροφος",
}
SXEDIO = {
    "den_efarmostikan": "άλλαξαν στο σχέδιο και δεν πέρασαν στο μοντέλο",
    "epivevaiose": "θέλουν επιβεβαίωση",
    "statikos_elegxos": "θέλουν στατικό έλεγχο",
    "efarmostikan": "πέρασαν από το σχέδιο στο μοντέλο",
}


def _grammi(lista: str, ktirio: str | None, orofos: str | None, ti: str, stoixeia: Iterable[Any]) -> dict[str, Any]:
    """Το κλειδί βγαίνει από όλο το περιεχόμενο: αν αλλάξει κάτι στη γραμμή, παλιά απάντηση δεν της ταιριάζει."""
    r = {"lista": lista, "ktirio": ktirio, "orofos": orofos, "ti": ti, "stoixeia": list(stoixeia)}
    k = hashlib.sha256(json.dumps(r, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    return {"kleidi": k[:16], **r, "apantisi": None}


def _st(gid: str | None, klasi: str | None, onoma: str | None, ti: str = "") -> dict[str, Any]:
    return {"global_id": gid, "klasi": klasi, "onoma": onoma, "ti": ti}


def _apo_apofaseis(d: Mapping[str, Any]) -> list[dict[str, Any]]:
    r = []
    for a in d["apofaseis"]:
        k = a["katastasi"]
        meri = [m for m in a["meri"] if k == TIREITAI or m["katastasi"] != TIREITAI]
        st = [
            _st(None, None, None, " · ".join(x for x in (m["ktirio"], m["katastasi"], m["ti"], *m["logoi"]) if x))
            | {"global_ids": m["stoixeia"]}
            for m in meri
        ]
        pote = {ANAMENETAI: f", μπαίνει στην έκδοση «{a['mpainei_se']}»"}.get(k, "")
        titlos = f"{a['kodikos']} {a['titlos']} ({a['pigi']['apo']}, {a['pigi']['pote'].replace('T', ' ')}): {k}{pote}"
        r.append(_grammi(ISXYEI if k == TIREITAI else PARAVIAZETAI, None, None, titlos, st))
    return r


def _idia(stoixeia: list[dict[str, Any]]) -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], set[str]]:
    """Σβησμένα και νέα που είναι το ίδιο πράγμα με άλλο GlobalId, όπως όταν το μοντέλο ξαναστήθηκε.

    Ζευγάρι γίνεται μόνο όταν ταιριάζει ένα με ένα: πρώτα ίδιο σχήμα στην ίδια θέση, μετά ίδιο όνομα."""
    zevgi: list[tuple[dict[str, Any], dict[str, Any]]] = []
    piasmena: set[str] = set()

    def sxima(s: dict[str, Any]) -> tuple[Any, ...]:
        h = s["prin"] or s["meta"]
        return s["klasi"], s["orofos"], h["geometria"], h["topothetisi"]

    def onoma(s: dict[str, Any]) -> tuple[Any, ...] | None:
        return (s["klasi"], s["orofos"], s["onoma"]) if s["onoma"] else None

    for kleidi in (sxima, onoma):
        ana: dict[Any, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: {"diagrafike": [], "neo": []})
        for s in stoixeia:
            if s["katastasi"] != "allaxe" and s["global_id"] not in piasmena and (k := kleidi(s)) is not None:
                ana[k][s["katastasi"]].append(s)
        for x in ana.values():
            if len(x["diagrafike"]) == len(x["neo"]) == 1:
                p, n = x["diagrafike"][0], x["neo"][0]
                zevgi.append((p, n))
                piasmena |= {p["global_id"], n["global_id"]}
    return zevgi, piasmena


def _apo_sygkrisi(k: str, d: Mapping[str, Any]) -> list[dict[str, Any]]:
    zevgi, piasmena = _idia(d["stoixeia"])
    omades: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for p, n in zevgi:
        eidi = [EIDI[x] for x in ("geometria", "topothetisi", "idiotites", "ylika") if p["prin"][x] != n["meta"][x]]
        ti = f"άλλαξε κωδικός IFC και {', '.join(eidi)}" if eidi else "άλλαξε μόνο ο κωδικός IFC"
        st = _st(n["global_id"], n["klasi"], n["onoma"], f"πριν {p['global_id']}")
        omades[n["orofos"] or "", n["klasi"], ti].append(st)
    for s in d["stoixeia"]:
        if s["global_id"] in piasmena:
            continue
        ti, logos = KATASTASEIS[s["katastasi"]], ""
        if s["katastasi"] == "allaxe":
            logos = perigrafi(s)
            if s["idio_perigramma"] and set(s["eidi_allagis"]) <= {"geometria", "topothetisi"}:
                ti = "ίδια θέση και σχήμα, άλλη γραφή"
            else:
                ti += ": " + ", ".join(EIDI[x] for x in s["eidi_allagis"])
        omades[s["orofos"] or "", s["klasi"], ti].append(_st(s["global_id"], s["klasi"], s["onoma"], logos))
        if opes := [
            f"«{o['pedio'].rpartition('.')[2]}»: {OPES[o['katastasi']]}" for o in s["opes"] if o["katastasi"] in OPES
        ]:
            st = _st(s["global_id"], s["klasi"], s["onoma"], " · ".join(opes))
            omades[s["orofos"] or "", s["klasi"], "ΠΡΟΣΟΧΗ, οπή που δεν κόπηκε ή δεν επιβεβαιώθηκε"].append(st)
    seira = {o: i for i, o in enumerate(d["orofoi"])}
    return [
        _grammi(ALLAXE, k, o or None, f"{klasi} {ti}", sorted(st, key=lambda x: (x["onoma"] or "", x["global_id"])))
        for (o, klasi, ti), st in sorted(omades.items(), key=lambda x: (seira.get(x[0][0], len(seira)), x[0]))
    ]


def _apo_sxedio(k: str, d: Mapping[str, Any], gnosta: set[str]) -> list[dict[str, Any]]:
    omades: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for kentro, ti in SXEDIO.items():
        for x in d.get(kentro, []):
            if kentro == "efarmostikan" and x["GlobalId"] in gnosta:
                continue  # το λέει ήδη η σύγκριση
            omades[x["Storey"] or "", ti].append(_st(x["GlobalId"], x["IfcClass"], x["Name"], x["ti"]))
    for orofos, lista in d.get("diagrafikan_sto_sxedio", {}).items():
        for x in lista:
            ti = "σβήστηκαν στο σχέδιο " + ("και στο μοντέλο" if x["diagrafike"] else "και μένουν στο μοντέλο")
            omades[orofos, ti].append(_st(x["GlobalId"], x["IfcClass"], x["Name"]))
    r = [_grammi(ALLAXE, k, o or None, ti, st) for (o, ti), st in sorted(omades.items())]
    if d.get("agnosta"):
        st = [
            _st(None, x["typos"], None, f"{x['typos']} στο layer «{x['layer']}», handle {x['handle']}: {x['ti']}")
            for x in d["agnosta"]
        ]
        r.append(_grammi(ALLAXE, k, None, "νέα στο σχέδιο που δεν αναγνωρίστηκαν", st))
    if d.get("empodia"):
        r.append(
            _grammi(
                ALLAXE, k, None, "το μοντέλο δεν εγκρίνεται ακόμη", [_st(None, None, None, x) for x in d["empodia"]]
            )
        )
    return r


def stise(
    apofaseis: Mapping[str, Any],
    sygkriseis: Mapping[str, Mapping[str, Any]],
    sxedia: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """`apofaseis`: το JSON της `apofaseis`. `sygkriseis`, `sxedia`: κτίριο → JSON των `sygkrisi` και `ifc-apo-dxf`."""
    sxedia = sxedia or {}
    ifc: dict[str, str] = {k: x["sha256"] for k, x in apofaseis["ifc"].items()}
    for onoma, lista, pedio in (("sygkrisi", sygkriseis, "pigi_neo"), ("ifc-apo-dxf", sxedia, "neo_ifc")):
        for k, d in lista.items():
            if k not in ifc:
                raise ValueError(f"{onoma}: το κτίριο «{k}» δεν είναι στον έλεγχο αποφάσεων")
            if pedio not in d or d[pedio]["sha256"] != ifc[k]:
                raise ValueError(f"{onoma}: κτίριο «{k}», δεν είναι για το IFC που ελέγχθηκε ({ifc[k][:12]})")
    r = _apo_apofaseis(apofaseis)
    for k in ifc:
        if k in sygkriseis:
            r += _apo_sygkrisi(k, sygkriseis[k])
        else:
            r.append(_grammi(ALLAXE, k, None, "δεν συγκρίθηκε με προηγούμενο μοντέλο: άγνωστο τι άλλαξε", []))
        if k in sxedia:
            r += _apo_sxedio(k, sxedia[k], {s["global_id"] for s in sygkriseis.get(k, {}).get("stoixeia", [])})
    if len({x["kleidi"] for x in r}) != len(r):
        raise ValueError("δύο γραμμές έχουν το ίδιο κλειδί")
    d = {
        "ekdosi_sxhmatos": EKDOSI,
        "ifc": ifc,
        "apofaseis_sha256": apofaseis["apofaseis_arxeio"]["sha256"],
        "xoris_sxedio": sorted(ifc.keys() - sxedia.keys()),
        "grammes": sorted(r, key=lambda x: list(LISTES).index(x["lista"])),
    }
    return d | {"synopsi": _synopsi(d)}


def _synopsi(d: Mapping[str, Any]) -> dict[str, Any]:
    def metra(g: list[dict[str, Any]]) -> dict[str, int]:
        ap = [x["apantisi"]["apofasi"] if x["apantisi"] else None for x in g]
        return {
            "grammes": len(g),
            EGKRINETAI: ap.count(EGKRINETAI),
            APORRIPTETAI: ap.count(APORRIPTETAI),
            "xoris_apantisi": ap.count(None),
        }

    return {k: metra([x for x in d["grammes"] if x["lista"] == k]) for k in LISTES} | {"synolo": metra(d["grammes"])}


def protypo(d: Mapping[str, Any]) -> dict[str, Any]:
    """Κενό αρχείο απαντήσεων, δεμένο με τα IFC."""
    return {
        "ekdosi_sxhmatos": EKDOSI,
        "ifc": d["ifc"],
        "apantiseis": [
            {
                "kleidi": x["kleidi"],
                "ti": " · ".join(y for y in (x["ktirio"], x["orofos"], x["ti"]) if y),
                "apofasi": "",
                "apo": "",
                "pote": "",
                "logos": "",
            }
            for x in d["grammes"]
        ],
    }


def vale_apantiseis(d: Mapping[str, Any], ap: Any, egkrinoun: Iterable[str]) -> dict[str, Any]:
    """Οι απαντήσεις πάνω στις γραμμές. Απάντηση για άλλο IFC, άλλη γραμμή ή άλλο πρόσωπο δεν γίνεται δεκτή."""
    if not isinstance(ap, dict) or ap.get("ekdosi_sxhmatos") != EKDOSI or not isinstance(ap.get("apantiseis"), list):
        raise ValueError(f"απαντήσεις: θέλει ekdosi_sxhmatos {EKDOSI}, ifc και apantiseis")
    if ap.get("ifc") != d["ifc"]:
        raise ValueError("απαντήσεις: δόθηκαν για άλλο μοντέλο. Παλιά έγκριση δεν περνά στο νέο, απαντάς από την αρχή")
    egkrinoun = set(egkrinoun)
    kleidia = {x["kleidi"] for x in d["grammes"]}
    r: dict[str, dict[str, str]] = {}
    ev = []
    for i, x in enumerate(ap["apantiseis"], start=1):
        if not isinstance(x, dict) or not all(isinstance(v, str) for v in x.values()):
            ev.append(f"απάντηση {i}: θέλει κείμενα")
            continue
        k, apofasi = x.get("kleidi", ""), x.get("apofasi", "")
        if k not in kleidia:
            ev.append(f"απάντηση {i}: δεν υπάρχει γραμμή «{k}»")
        elif k in r:
            ev.append(f"{k}: δύο απαντήσεις")
        elif not apofasi:
            continue
        elif apofasi not in APANTISEIS:
            ev.append(f"{k}: η απόφαση είναι «{EGKRINETAI}» ή «{APORRIPTETAI}», όχι «{apofasi}»")
        elif x.get("apo") not in egkrinoun:
            ev.append(f"{k}: «{x.get('apo', '')}» δεν είναι σε όσους αποφασίζουν στο έργο")
        elif not x.get("pote"):
            ev.append(f"{k}: λείπει το πότε")
        elif apofasi == APORRIPTETAI and not x.get("logos", "").strip():
            ev.append(f"{k}: απόρριψη χωρίς λόγο")
        else:
            r[k] = {y: x.get(y, "") for y in ("apofasi", "apo", "pote", "logos")}
    if ev:
        raise ValueError("απαντήσεις: " + " · ".join(ev[:10]))
    n = {**d, "grammes": [{**x, "apantisi": r.get(x["kleidi"])} for x in d["grammes"]]}
    return n | {"synopsi": _synopsi(n)}


def keimeno(d: Mapping[str, Any]) -> str:
    s = d["synopsi"]["synolo"]
    g = ["Τρεις λίστες για το νέο μοντέλο", *(f"  Κτίριο {k}: sha256 {x[:12]}" for k, x in d["ifc"].items())]
    if d["xoris_sxedio"]:
        g.append(f"  Χωρίς έλεγχο για σβησμένα από το σχέδιο: {', '.join(d['xoris_sxedio'])}")
    g.append(
        f"Γραμμές {s['grammes']} · εγκρίθηκαν {s[EGKRINETAI]} · απορρίφθηκαν {s[APORRIPTETAI]} · "
        f"περιμένουν απάντηση {s['xoris_apantisi']}"
    )
    for lista, titlos in LISTES.items():
        gr = [x for x in d["grammes"] if x["lista"] == lista]
        g += ["", f"{titlos}: {len(gr)}"]
        for x in gr:
            pou = " · ".join(y for y in (x["ktirio"], f"όροφος {x['orofos']}" if x["orofos"] else None) if y)
            plithos = f" ({len(x['stoixeia'])})" if x["ktirio"] and x["stoixeia"] else ""
            a = x["apantisi"]
            apantisi = f"{APANTISEIS[a['apofasi']]}, {a['apo']}, {a['pote']}" if a else "περιμένει απάντηση"
            g.append(f"- [{x['kleidi']}] {pou + ' · ' if pou else ''}{x['ti']}{plithos} → {apantisi}")
            if a and a["logos"]:
                g.append(f"    λόγος: {a['logos']}")
            for y in x["stoixeia"][:MAX_STOIXEIA]:
                onoma = f"«{y['onoma']}»" if y["onoma"] else y["global_id"] or ""
                g.append("    " + ": ".join(z for z in (onoma, y["ti"]) if z))
            if len(x["stoixeia"]) > MAX_STOIXEIA:
                g.append(f"    και άλλα {len(x['stoixeia']) - MAX_STOIXEIA}, στο JSON")
    return "\n".join(g) + "\n"
