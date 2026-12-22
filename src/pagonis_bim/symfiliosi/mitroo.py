"""Μητρώο διαφορών DWG ↔ μοντέλου: αντιστοίχιση των ευρημάτων ενός τρεξίματος με τα υπάρχοντα θέματα και
μεταβάσεις καταστάσεων (ΣΥΜΦ-01, #251).

Ροή καταστάσεων: ΕΚΚΡΕΜΕΙ → ΑΠΟΦΑΣΙΣΤΗΚΕ → ΔΙΟΡΘΩΘΗΚΕ → ΕΠΑΛΗΘΕΥΤΗΚΕ. Ένα θέμα κλείνει (ΕΠΑΛΗΘΕΥΤΗΚΕ) μόνο όταν
ήταν ΔΙΟΡΘΩΘΗΚΕ και το νέο αυτόματο τρέξιμο δεν το βρίσκει πια. Ό,τι άλλο χάθηκε παίρνει σημαία, όχι κλείσιμο.
Το μητρώο εισόδου δεν αλλάζει ποτέ: γράφεται νέο αρχείο στον φάκελο εξόδου.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

EKKREMEI = "ΕΚΚΡΕΜΕΙ"
APOFASISTIKE = "ΑΠΟΦΑΣΙΣΤΗΚΕ"
DIORTHOTHIKE = "ΔΙΟΡΘΩΘΗΚΕ"
EPALITHEFTIKE = "ΕΠΑΛΗΘΕΥΤΗΚΕ"
KATASTASEIS = (EKKREMEI, APOFASISTIKE, DIORTHOTHIKE, EPALITHEFTIKE)

SIMAIA_EXAFANISTIKE = "εξαφανίστηκε χωρίς απόφαση"
SIMAIA_DIORTHOSI_VRETHIKE = "δηλώθηκε διορθωμένο αλλά βρέθηκε ξανά"
SIMAIA_EPANEMFANISTIKE = "επανεμφανίστηκε μετά την επαλήθευση"

# οικογένειες του ΝΟΚ: συγκρίνονται εκτός αν δοθεί `--xoris-nok` (ΣΥΜΦ-02: ίδιος αλγόριθμος με τον έλεγχο ΝΟΚ
# του γραφείου, `nok_grafeiou.py`). Το παλιό πεδίο `peiramatiko` (τρεξίματα πριν από το ΣΥΜΦ-02) μένει όπως ήταν.
OIKOGENEIES_NOK = frozenset({"imiypaithrios", "erker", "exostis", "klimakostasio"})
OIKOGENEIES_OLES = frozenset({"tomi", *OIKOGENEIES_NOK})

ANOXI_THESIS = 0.5  # μ.: ανοχή θέσης για την αντιστοίχιση ανά περιοχή
RE_KODIKOS = re.compile(r"^ΔΙΑΦ-(\d{3,})$")

ORISMOI_OROFON = {"Ισόγειο": 0}


def oikogeneia(katigoria: str) -> str | None:
    """Η «οικογένεια» μιας κατηγορίας (ποια ευρήματα μπορούν να ταιριάξουν)· None = εκτός ελέγχου."""
    k = katigoria.strip()
    if k.startswith(("Τοίχος", "Άνοιγμα", "Φέρων")):
        return "tomi"
    if k.startswith("Ημιυπαίθριος"):
        return "imiypaithrios"
    if k.startswith("Έρκερ"):
        return "erker"
    if k.startswith("Εξώστης"):
        return "exostis"
    if k.startswith("Κλιμακοστάσιο"):
        return "klimakostasio"
    return None


def _n_orofou(s: str) -> int | None:
    if s in ORISMOI_OROFON:
        return ORISMOI_OROFON[s]
    m = re.match(r"^(-?\d+)", s)
    return int(m.group(1)) if m else None


@dataclass
class Thesi:
    orofoi_n: set[int]
    zoni: tuple[float, float, float, float] | None
    gid: set[str] = field(default_factory=set)


def thesi_thematos(th: dict[str, Any], arxiki: dict[str, dict[str, Any]]) -> Thesi:
    """Η θέση ενός θέματος: από το ίδιο (`thesi`), αλλιώς από την αρχική σύγκριση (ίδιο id)."""
    pigi = th.get("thesi") or arxiki.get(th["id"]) or {}
    orofoi = pigi.get("orofoi_n")
    if orofoi is None:
        orofoi = [n for n in (_n_orofou(x) for x in th.get("orofoi", [])) if n is not None]
    z = pigi.get("zoni")
    gid = {x["gid"] if isinstance(x, dict) else str(x) for x in pigi.get("gid", []) or []}
    return Thesi(set(orofoi), tuple(z) if z else None, gid)


def _epikalypsi(a: tuple[float, ...] | None, b: tuple[float, ...] | None, anoxi: float) -> float:
    """IoU των ορθογωνίων μετά από διόγκωση `anoxi` (0 αν δεν τέμνονται)."""
    if a is None or b is None:
        return 0.0
    a2 = (a[0] - anoxi, a[1] - anoxi, a[2] + anoxi, a[3] + anoxi)
    b2 = (b[0] - anoxi, b[1] - anoxi, b[2] + anoxi, b[3] + anoxi)
    w = min(a2[2], b2[2]) - max(a2[0], b2[0])
    h = min(a2[3], b2[3]) - max(a2[1], b2[1])
    if w <= 0 or h <= 0:
        return 0.0
    i = w * h
    ea = (a2[2] - a2[0]) * (a2[3] - a2[1])
    eb = (b2[2] - b2[0]) * (b2[3] - b2[1])
    return i / (ea + eb - i)


def vathmos(th: Thesi, oik_th: str | None, ev: dict[str, Any], anoxi: float = ANOXI_THESIS) -> float:
    """Βαθμός ταιριάσματος θέματος–ευρήματος (0 = δεν ταιριάζουν)."""
    if oik_th is None or oik_th != oikogeneia(ev["katigoria"]):
        return 0.0
    if not th.orofoi_n & set(ev["orofoi_n"]):
        return 0.0
    ev_gid = {x["gid"] for x in ev.get("gid", [])}
    koina_gid = len(th.gid & ev_gid) / max(1, len(th.gid | ev_gid)) if th.gid and ev_gid else 0.0
    iou = _epikalypsi(th.zoni, tuple(ev["zoni"]) if ev.get("zoni") else None, anoxi)
    if iou <= 0 and koina_gid <= 0:
        return 0.0
    return iou + koina_gid + 0.01 * len(th.orofoi_n & set(ev["orofoi_n"]))


def antistoixise(
    themata: list[dict[str, Any]], evrimata: list[dict[str, Any]], arxiki: dict[str, dict[str, Any]]
) -> dict[int, str]:
    """Ντετερμινιστική άπληστη αντιστοίχιση: {δείκτης ευρήματος: id θέματος}.

    Σειρά: μεγαλύτερος βαθμός, ίδια ακριβώς κατηγορία, μικρότερο id, μικρότερος δείκτης ευρήματος."""
    zeygi = []
    for th in themata:
        oik = oikogeneia(th.get("katigoria", ""))
        if oik is None:
            continue
        t = thesi_thematos(th, arxiki)
        for j, ev in enumerate(evrimata):
            v = vathmos(t, oik, ev)
            if v > 0:
                idia = 1 if ev["katigoria"] == th.get("katigoria") else 0
                zeygi.append((-v, -idia, th["id"], j))
    zeygi.sort()
    pianei: dict[int, str] = {}
    xrisi: set[str] = set()
    for _, _, tid, j in zeygi:
        if j in pianei or tid in xrisi:
            continue
        pianei[j] = tid
        xrisi.add(tid)
    return pianei


def _epomenos_kodikos(themata: list[dict[str, Any]]) -> int:
    m = 0
    for th in themata:
        r = RE_KODIKOS.match(str(th.get("id", "")))
        if r:
            m = max(m, int(r.group(1)))
    return m + 1


@dataclass
class Enimerosi:
    mitroo: dict[str, Any]
    vrethikan: list[str]
    nea: list[str]
    epalitheftikan: list[str]
    exafanistikan: list[str]
    ektos_elegxou: list[str]
    simaies: dict[str, str]
    kodikoi: list[str] = field(default_factory=list)  # κωδικός ανά εύρημα (ίδια σειρά)
    ektos_trexsimatos: list[str] = field(default_factory=list)  # οικογένεια που δεν συγκρίθηκε: μένει ως έχει


def enimerose(
    mitroo: dict[str, Any],
    evrimata: list[dict[str, Any]],
    arxiki: dict[str, dict[str, Any]],
    tre3imo: dict[str, Any],
    oikogeneies: frozenset[str] = OIKOGENEIES_OLES,
) -> Enimerosi:
    """Νέο μητρώο (αντίγραφο) με τις μεταβάσεις του τρεξίματος. Το `mitroo` εισόδου δεν αλλάζει.

    Θέματα οικογένειας εκτός `oikogeneies` (δεν συγκρίθηκε σε αυτό το τρέξιμο) περνούν αυτούσια: χωρίς σημαία,
    χωρίς αλλαγή κατάστασης, και κανένα εύρημα δεν ταιριάζει μαζί τους."""
    neo = copy.deepcopy(mitroo)
    themata: list[dict[str, Any]] = neo.setdefault("diafores", [])
    tid = tre3imo["id"]
    elegxomena = [th for th in themata if oikogeneia(th.get("katigoria", "")) in oikogeneies]
    pianei = antistoixise(elegxomena, evrimata, arxiki)
    ana_id = {th["id"]: th for th in themata}
    vrethikan_ids = set(pianei.values())
    res = Enimerosi(neo, [], [], [], [], [], {})

    for th in themata:
        oik = oikogeneia(th.get("katigoria", ""))
        if oik is not None and oik not in oikogeneies:
            res.ektos_trexsimatos.append(th["id"])
            continue
        th.pop("simaia", None)
        if oik is None:
            res.ektos_elegxou.append(th["id"])
            continue
        if th["id"] in vrethikan_ids:
            continue
        kat = th.get("katastasi")
        if kat == DIORTHOTHIKE:
            th["katastasi"] = EPALITHEFTIKE
            th["epalitheftike_tre3imo"] = tid
            res.epalitheftikan.append(th["id"])
        elif kat in (EKKREMEI, APOFASISTIKE):
            th["simaia"] = SIMAIA_EXAFANISTIKE
            res.exafanistikan.append(th["id"])
            res.simaies[th["id"]] = SIMAIA_EXAFANISTIKE

    epomenos = _epomenos_kodikos(themata)
    for j, ev in enumerate(evrimata):
        thesi = {k: ev[k] for k in ("orofoi_n", "zoni", "gid", "x", "y") if k in ev}
        teleftaio = {"id": tid, "dwg": ev["dwg"], "montelo": ev["montelo"], "megethos": ev["megethos"]}
        if ev.get("peiramatiko"):
            teleftaio["peiramatiko"] = ev["peiramatiko"]
        if j in pianei:
            th = ana_id[pianei[j]]
            th.setdefault("thesi", thesi)
            th["teleftaio_tre3imo"] = teleftaio
            res.vrethikan.append(th["id"])
            res.kodikoi.append(th["id"])
            if th.get("katastasi") == DIORTHOTHIKE:
                th["simaia"] = SIMAIA_DIORTHOSI_VRETHIKE
                res.simaies[th["id"]] = SIMAIA_DIORTHOSI_VRETHIKE
            elif th.get("katastasi") == EPALITHEFTIKE:
                th["simaia"] = SIMAIA_EPANEMFANISTIKE
                res.simaies[th["id"]] = SIMAIA_EPANEMFANISTIKE
            continue
        kodikos = f"ΔΙΑΦ-{epomenos:03d}"
        epomenos += 1
        themata.append(
            {
                "id": kodikos,
                "orofoi": ev["orofoi"],
                "katigoria": ev["katigoria"],
                "proteraiotita": ev.get("proteraiotita", 2),
                "dwg": ev["dwg"],
                "montelo": ev["montelo"],
                "katastasi": EKKREMEI,
                "apofasi": None,
                "apofasi_apo": None,
                "apofasi_imerominia": None,
                "diorthosi_anatheorisi": None,
                "epalitheftike_tre3imo": None,
                "simeioseis": [],
                "thesi": thesi,
                "proti_emfanisi_tre3imo": tid,
                "teleftaio_tre3imo": teleftaio,
                **({"peiramatiko": ev["peiramatiko"]} if ev.get("peiramatiko") else {}),
            }
        )
        res.nea.append(kodikos)
        res.kodikoi.append(kodikos)
    neo.setdefault("tre3imata", []).append(tre3imo)
    return res


def metra(themata: list[dict[str, Any]]) -> dict[str, Any]:
    """Πλήθη ανά κατάσταση και ανά κατηγορία."""
    ana_kat: dict[str, int] = {}
    ana_katigoria: dict[str, int] = {}
    for th in themata:
        ana_kat[th.get("katastasi", "?")] = ana_kat.get(th.get("katastasi", "?"), 0) + 1
        ana_katigoria[th.get("katigoria", "?")] = ana_katigoria.get(th.get("katigoria", "?"), 0) + 1
    return {
        "synolo": len(themata),
        "ana_katastasi": {k: ana_kat[k] for k in sorted(ana_kat, key=lambda x: (x not in KATASTASEIS, x))},
        "ana_katigoria": dict(sorted(ana_katigoria.items(), key=lambda kv: (-kv[1], kv[0]))),
    }


def diavase_arxiki(mitroo: dict[str, Any], fakelos: Path) -> dict[str, dict[str, Any]]:
    """Οι θέσεις της αρχικής σύγκρισης (`arxiki_sygkrisi.arxeio`, σχετική διαδρομή) ανά id· κενό αν λείπει."""
    a = mitroo.get("arxiki_sygkrisi")
    onoma = a.get("arxeio") if isinstance(a, dict) else None
    if not onoma:
        return {}
    p = Path(onoma)
    if not p.is_absolute():
        p = fakelos / p
    if not p.is_file():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    return {x["id"]: x for x in d.get("diafores", []) if isinstance(x, dict) and "id" in x}
