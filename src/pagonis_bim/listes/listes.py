"""Τι ισχύει ακόμη, τι παραβιάζεται, τι άλλαξε στα σχέδια: μία γραμμή για κάθε πράγμα που θέλει απάντηση.

Οι λίστες δεν μετρούν τίποτα οι ίδιες. Ενώνουν τα αποτελέσματα των `apofaseis`, `sygkrisi` και `ifc-apo-dxf` για το ίδιο
IFC (ίδιο sha256). Ό,τι δεν ελέγχθηκε γίνεται γραμμή και αυτό: τίποτα δεν χάνεται σιωπηλά."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from ..apofaseis import ANAMENETAI, TIREITAI
from ..sygkrisi.keimeno import OPES, PEDIA, _allagi, _arithmos, _timi, perigrafi

ISXYEI, PARAVIAZETAI, ALLAXE = "isxyei", "paraviazetai", "allaxe"
LISTES = {
    ISXYEI: "1. ΙΣΧΥΟΥΝ ΑΚΟΜΗ",
    PARAVIAZETAI: "2. ΠΑΡΑΒΙΑΖΟΝΤΑΙ Ή ΔΕΝ ΕΛΕΓΧΘΗΚΑΝ",
    ALLAXE: "3. ΑΛΛΑΞΑΝ ΣΤΑ ΣΧΕΔΙΑ",
}
EMPODIO = "το μοντέλο δεν εγκρίνεται όσο υπάρχουν εμπόδια, όποια απάντηση κι αν δοθεί εδώ"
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


def _grammi(lista: str, ktirio: str | None, orofoi: Iterable[str], ti: str, stoixeia: Iterable[Any]) -> dict[str, Any]:
    """Το κλειδί βγαίνει από όλο το περιεχόμενο: αν αλλάξει κάτι στη γραμμή, παλιά απάντηση δεν της ταιριάζει."""
    r = {"lista": lista, "ktirio": ktirio, "orofoi": list(orofoi), "ti": ti, "stoixeia": list(stoixeia)}
    k = hashlib.sha256(json.dumps(r, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    return {"kleidi": k[:16], **r, "empodio": ti == EMPODIO, "apantisi": None}


def _st(
    gid: str | None, klasi: str | None, onoma: str | None, ti: str = "", orofos: str | None = None
) -> dict[str, Any]:
    return {"global_id": gid, "klasi": klasi, "onoma": onoma, "orofos": orofos, "ti": ti}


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
        r.append(_grammi(ISXYEI if k == TIREITAI else PARAVIAZETAI, None, (), titlos, st))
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


def _ek(x: float) -> float:
    return round(x, 2) + 0.0


def _metro(d: Iterable[float]) -> str:
    return " × ".join(f"{'+' if x > 0 else '−'}{_arithmos(abs(x))}" for x in d if x)


def _sxima_thesi(s: dict[str, Any]) -> tuple[str, bool] | None:
    """Η αλλαγή σε σχήμα και θέση, στο εκατοστό και χωρίς φορά: το συμμετρικό στοιχείο έχει την ίδια.

    Το δεύτερο λέει αν έχει μέτρο: ίδιο μέτρο σε πλάκα, κάγκελο και μάρμαρο είναι μία αλλαγή."""
    if not {"geometria", "topothetisi"} & set(s["eidi_allagis"]):
        return None
    if s["idio_perigramma"]:
        return "ίδια θέση και σχήμα, άλλη γραφή", False
    al = {a["pedio"]: a for a in s["allages"] if a["eidos"] in ("geometria", "topothetisi")}
    r, metro = [], False
    if a := al.get("diastaseis"):
        d = sorted(_ek(y - x) for x, y in zip(a["prin"], a["meta"], strict=True))
        metro = any(d)
        r.append(f"διαστάσεις {_metro(d)} m" if metro else "διαστάσεις κάτω από 1 εκ.")
    elif "sxima" in al:
        r.append(_allagi(al["sxima"]))
    elif "geometria" in s["eidi_allagis"]:
        r.append("σχήμα με ίδιες εξωτερικές διαστάσεις")
    if a := al.get("metakinisi"):
        d = sorted(_ek(abs(x)) for x in a["meta"])
        metro |= any(d)
        r.append(f"μετακίνηση {' × '.join(_arithmos(x) for x in d if x)} m" if any(d) else "μετακίνηση κάτω από 1 εκ.")
    if a := al.get("strofi"):
        r.append(_allagi(a))
    return ", ".join(r) or "θέση, κάτω από την ανοχή", metro


def _allages(stoixeia: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Κάθε αλλαγή μία γραμμή, με όλα τα στοιχεία που την έχουν. Στοιχείο με δύο αλλαγές μπαίνει και στις δύο."""
    r: dict[str, list[dict[str, Any]]] = defaultdict(list)
    pedia: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for s in stoixeia:
        g = _sxima_thesi(s)
        if g:
            r[g[0] if g[1] else f"{s['klasi']}, {g[0]}"].append(_apo(s, perigrafi(s)))
        alla = [a for a in s["allages"] if a["eidos"] not in ("geometria", "topothetisi")]
        if g and not s["idio_perigramma"]:  # οι ποσότητες ακολουθούν το σχήμα, η γραμμή του το γράφει
            alla = [a for a in alla if not a["pedio"].startswith("Qto_")]
        for a in alla:
            pedia[a["pedio"]][json.dumps([a["prin"], a["meta"]], ensure_ascii=False, sort_keys=True)].append(
                _apo(s, f"{_timi(a['prin'])} → {_timi(a['meta'])}")
            )
        if not g and not alla:
            r[f"{s['klasi']}, {', '.join(EIDI[x] for x in s['eidi_allagis'])}"].append(_apo(s, perigrafi(s)))
    for p, times in pedia.items():
        onoma = PEDIA.get(p, p)
        if len(times) > 1 and 2 * len(times) > sum(len(x) for x in times.values()):  # κωδικοί, ονόματα, ποσότητες
            r[f"{onoma}, άλλη τιμή στο καθένα"] += [x for st in times.values() for x in st]
            continue
        for st in times.values():
            r[f"{onoma} {st[0]['ti']}"] += st
    return r


def _apo(s: dict[str, Any], ti: str = "") -> dict[str, Any]:
    return _st(s["global_id"], s["klasi"], s["onoma"], ti, s["orofos"])


def _apo_sygkrisi(k: str, d: Mapping[str, Any]) -> list[dict[str, Any]]:
    zevgi, piasmena = _idia(d["stoixeia"])
    omades: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p, n in zevgi:
        eidi = [EIDI[x] for x in ("geometria", "topothetisi", "idiotites", "ylika") if p["prin"][x] != n["meta"][x]]
        ti = f"άλλαξε κωδικός IFC και {', '.join(eidi)}" if eidi else "άλλαξε μόνο ο κωδικός IFC"
        omades[f"{n['klasi']}, {ti}"].append(_apo(n, f"πριν {p['global_id']}"))
    loipa = [s for s in d["stoixeia"] if s["global_id"] not in piasmena]
    ana = {s["global_id"]: s for s in loipa}
    for s in loipa:
        if s["katastasi"] == "allaxe":
            continue
        g, vimata = s, 0  # νέο ή σβησμένο μέρος πάει με το κούφωμά του
        while vimata < 8 and (y := ana.get(g["goneas"] or "")) and y["katastasi"] == s["katastasi"]:
            g, vimata = y, vimata + 1
        ti = f"μέρος του «{g['onoma'] or g['global_id']}»" if g is not s else ""
        omades[f"{g['klasi']}, {KATASTASEIS[s['katastasi']]}"].append(_apo(s, ti))
    for ti, st in _allages([s for s in loipa if s["katastasi"] == "allaxe"]).items():
        omades[ti] += st
    for s in loipa:
        opes = [
            f"«{o['pedio'].rpartition('.')[2]}»: {OPES[o['katastasi']]}" for o in s["opes"] if o["katastasi"] in OPES
        ]
        if opes:
            omades["ΠΡΟΣΟΧΗ, οπή που δεν κόπηκε ή δεν επιβεβαιώθηκε"].append(_apo(s, " · ".join(opes)))
    seira = {o: i for i, o in enumerate(d["orofoi"])}
    r = [_omada(k, ti, st, seira) for ti, st in omades.items()]
    return sorted(r, key=lambda x: (not x["ti"].startswith("ΠΡΟΣΟΧΗ"), -len(x["stoixeia"]), x["ti"]))


def _omada(k: str, ti: str, st: list[dict[str, Any]], seira: Mapping[str, int]) -> dict[str, Any]:
    def thesi(o: str | None) -> tuple[int, str]:
        return seira.get(o or "", len(seira)), o or ""

    orofoi = sorted({x["orofos"] for x in st if x["orofos"]}, key=thesi)
    taks = sorted(st, key=lambda x: (thesi(x["orofos"]), x["onoma"] or "", x["global_id"]))
    return _grammi(ALLAXE, k, orofoi, ti, taks)


def _apo_sxedio(k: str, d: Mapping[str, Any], gnosta: set[str]) -> list[dict[str, Any]]:
    omades: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for kentro, ti in SXEDIO.items():
        for x in d.get(kentro, []):
            if kentro == "efarmostikan" and x["GlobalId"] in gnosta:
                continue  # το λέει ήδη η σύγκριση
            omades[ti].append(_st(x["GlobalId"], x["IfcClass"], x["Name"], x["ti"], x["Storey"]))
    for orofos, lista in d.get("diagrafikan_sto_sxedio", {}).items():
        for x in lista:
            ti = "σβήστηκαν στο σχέδιο " + ("και στο μοντέλο" if x["diagrafike"] else "και μένουν στο μοντέλο")
            omades[ti].append(_st(x["GlobalId"], x["IfcClass"], x["Name"], orofos=orofos))
    r = [_omada(k, ti, st, {}) for ti, st in omades.items()]
    if d.get("agnosta"):
        st = [
            _st(None, x["typos"], None, f"{x['typos']} στο layer «{x['layer']}», handle {x['handle']}: {x['ti']}")
            for x in d["agnosta"]
        ]
        r.append(_grammi(ALLAXE, k, (), "νέα στο σχέδιο που δεν αναγνωρίστηκαν", st))
    if d.get("empodia"):
        st = [_st(None, None, None, x) for x in d["empodia"]]
        r.append(_grammi(ALLAXE, k, (), EMPODIO, st))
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
            r.append(_grammi(ALLAXE, k, (), "δεν συγκρίθηκε με προηγούμενο μοντέλο: άγνωστο τι άλλαξε", []))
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
            "me_ektos": sum(bool(x["apantisi"] and x["apantisi"]["ektos"]) for x in g),
            APORRIPTETAI: ap.count(APORRIPTETAI),
            "xoris_apantisi": ap.count(None),
            "empodia": sum(len(x["stoixeia"]) for x in g if x["empodio"]),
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
                "ti": " · ".join(y for y in (x["ktirio"], ", ".join(x["orofoi"]), x["ti"]) if y),
                "apofasi": "",
                "apo": "",
                "pote": "",
                "logos": "",
                "ektos": [],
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
    kleidia = {x["kleidi"]: {y["global_id"] for y in x["stoixeia"]} - {None} for x in d["grammes"]}
    r: dict[str, dict[str, Any]] = {}
    ev = []
    for i, x in enumerate(ap["apantiseis"], start=1):
        if not isinstance(x, dict) or not all(isinstance(v, str) for y, v in x.items() if y != "ektos"):
            ev.append(f"απάντηση {i}: θέλει κείμενα")
            continue
        k, apofasi, ektos = x.get("kleidi", ""), x.get("apofasi", ""), x.get("ektos", [])
        if k not in kleidia:
            ev.append(f"απάντηση {i}: δεν υπάρχει γραμμή «{k}»")
        elif k in r:
            ev.append(f"{k}: δύο απαντήσεις")
        elif not isinstance(ektos, list) or not all(isinstance(y, str) for y in ektos):
            ev.append(f"{k}: το ektos θέλει λίστα από GlobalId")
        elif not apofasi and not ektos:
            continue
        elif apofasi not in APANTISEIS:
            ev.append(f"{k}: η απόφαση είναι «{EGKRINETAI}» ή «{APORRIPTETAI}», όχι «{apofasi}»")
        elif x.get("apo") not in egkrinoun:
            ev.append(f"{k}: «{x.get('apo', '')}» δεν είναι σε όσους αποφασίζουν στο έργο")
        elif not x.get("pote"):
            ev.append(f"{k}: λείπει το πότε")
        elif (apofasi == APORRIPTETAI or ektos) and not x.get("logos", "").strip():
            ev.append(f"{k}: απόρριψη ή εξαίρεση χωρίς λόγο")
        elif xena := set(ektos) - kleidia[k]:
            ev.append(f"{k}: εξαιρεί στοιχείο που δεν είναι στη γραμμή ({', '.join(sorted(xena))})")
        elif ektos and (apofasi == APORRIPTETAI or set(ektos) == kleidia[k]):
            ev.append(f"{k}: εξαίρεση έχει νόημα μόνο όταν τα υπόλοιπα εγκρίνονται")
        else:
            r[k] = {y: x.get(y, "") for y in ("apofasi", "apo", "pote", "logos")} | {"ektos": sorted(set(ektos))}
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
        f"Γραμμές {s['grammes']} · εγκρίθηκαν {s[EGKRINETAI]}, με εξαιρέσεις {s['me_ektos']} · "
        f"απορρίφθηκαν {s[APORRIPTETAI]} · περιμένουν απάντηση {s['xoris_apantisi']}"
    )
    if s["empodia"]:
        g.append(f"ΕΜΠΟΔΙΑ {s['empodia']}: {EMPODIO}")
    for lista, titlos in LISTES.items():
        gr = [x for x in d["grammes"] if x["lista"] == lista]
        g += ["", f"{titlos}: {len(gr)}"]
        for x in gr:
            pou = " · ".join(y for y in (x["ktirio"], f"όροφοι {', '.join(x['orofoi'])}" if x["orofoi"] else None) if y)
            n = Counter(y["klasi"] for y in x["stoixeia"] if y["klasi"])
            plithos = f" ({', '.join(f'{c} {m}' for c, m in n.most_common())})" if n else ""
            a = x["apantisi"]
            apantisi = f"{APANTISEIS[a['apofasi']]}, {a['apo']}, {a['pote']}" if a else "περιμένει απάντηση"
            g.append(f"- [{x['kleidi']}] {pou + ' · ' if pou else ''}{x['ti']}{plithos} → {apantisi}")
            if a and a["logos"]:
                g.append(f"    λόγος: {a['logos']}")
            if a and a["ektos"]:
                g.append(f"    εξαιρούνται {len(a['ektos'])}: {', '.join(a['ektos'])}")
            for y in x["stoixeia"][:MAX_STOIXEIA]:
                onoma = f"«{y['onoma']}»" if y["onoma"] else y["global_id"] or ""
                g.append("    " + ": ".join(z for z in (onoma, y["ti"]) if z))
            if len(x["stoixeia"]) > MAX_STOIXEIA:
                g.append(f"    και άλλα {len(x['stoixeia']) - MAX_STOIXEIA}, στο JSON")
    return "\n".join(g) + "\n"
