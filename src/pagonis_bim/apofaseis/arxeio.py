"""Διάβασμα του αρχείου αποφάσεων: μορφή (JSON Schema), ποιος αποφάσισε, ποια απόφαση αντικαθιστά ποια."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

ANOXI_M = 0.01  # δική μας επιλογή, χωρίς πηγή
ANOXI_M2 = 0.05  # δική μας επιλογή, χωρίς πηγή
STATHERA = ("titlos", "pigi", "ktiria", "antikathista")  # δεν αλλάζουν ποτέ σε γραμμένη απόφαση


@dataclass(frozen=True)
class Arxeio:
    diadromi: Path
    sha256: str
    dedomena: dict[str, Any]
    antikatastathikan: dict[str, str]  # παλιά απόφαση → αυτή που την αντικατέστησε

    @property
    def apofaseis(self) -> list[dict[str, Any]]:
        r: list[dict[str, Any]] = self.dedomena["apofaseis"]
        return r

    @property
    def anoxi(self) -> float:
        return float(self.dedomena.get("anoxi_m", ANOXI_M))

    @property
    def anoxi_m2(self) -> float:
        return float(self.dedomena.get("anoxi_m2", ANOXI_M2))


@cache
def _sxhma() -> dict[str, Any]:
    p = resources.files(__package__).joinpath("sxhmata", "apofaseis.schema.json")
    r: dict[str, Any] = json.loads(p.read_text(encoding="utf-8"))
    return r


def _xoris_diples(zeygi: list[tuple[str, Any]]) -> dict[str, Any]:
    d = dict(zeygi)
    if len(d) != len(zeygi):
        raise ValueError(f"διπλό κλειδί στο JSON: {', '.join(k for k, _ in zeygi)}")
    return d


def _oria(x: Any, pou: str) -> list[str]:
    """Αντεστραμμένα όρια: ένας τέτοιος έλεγχος θα έβγαζε πάντα το ίδιο, ό,τι κι αν λέει το μοντέλο."""
    if isinstance(x, dict):
        r = [f"{pou}: min μεγαλύτερο από max"] if {"min", "max"} <= x.keys() and x["min"] > x["max"] else []
        return r + [e for k, v in x.items() for e in _oria(v, f"{pou}.{k}")]
    if isinstance(x, list) and len(x) == 2 and all(isinstance(v, (int, float)) for v in x) and x[0] >= x[1]:
        return [f"{pou}: η περιοχή θέλει [μικρό, μεγάλο]"]
    return []


def _logiki(d: dict[str, Any]) -> tuple[list[str], dict[str, str]]:
    ev: list[str] = []
    ana: dict[str, dict[str, Any]] = {}
    for a in d["apofaseis"]:
        k = a["kodikos"]
        if k in ana:
            ev.append(f"{k}: ο κωδικός υπάρχει δύο φορές")
        ana[k] = a
        if a["pigi"]["apo"] not in d["egkrinoun"]:
            ev.append(f"{k}: «{a['pigi']['apo']}» δεν είναι σε όσους αποφασίζουν (egkrinoun)")
        if "mpainei_se" in a and a["mpainei_se"] not in d.get("ekdoseis", []):
            ev.append(f"{k}: η έκδοση «{a['mpainei_se']}» δεν είναι στις ekdoseis")
        for kt in a["ktiria"]:
            if kt not in d["ktiria"]:
                ev.append(f"{k}: άγνωστο κτίριο «{kt}»")
            elif any(e.get("kai_symmetriko") for e in a.get("elegxoi", [])) and not d["ktiria"][kt].get(
                "axonas_symmetrias"
            ):
                ev.append(f"{k}: ζητά και το συμμετρικό, αλλά το κτίριο «{kt}» δεν έχει άξονα συμμετρίας")
        for i, e in enumerate(a.get("elegxoi", []), start=1):
            ev += _oria({x: e.get(x) for x in ("epilogi", "metra", "plithos")}, f"{k} έλεγχος {i}")
    palies: dict[str, str] = {}
    for a in d["apofaseis"]:
        for p in a.get("antikathista", []):
            if p not in ana:
                ev.append(f"{a['kodikos']}: αντικαθιστά την {p}, που δεν υπάρχει")
            elif p in palies:
                ev.append(f"{p}: την αντικαθιστούν δύο αποφάσεις, {palies[p]} και {a['kodikos']}")
            elif p == a["kodikos"] or ana[p]["pigi"]["pote"] > a["pigi"]["pote"]:
                ev.append(f"{a['kodikos']}: αντικαθιστά την {p}, που δεν είναι παλιότερη")
            else:
                palies[p] = a["kodikos"]
    for k in palies:  # ίδια ώρα και στις δύο: ο κύκλος δεν φαίνεται από την ημερομηνία
        n, vimata = k, 0
        while n in palies and vimata <= len(palies):
            n, vimata = palies[n], vimata + 1
        if n in palies:
            ev.append(f"{k}: κύκλος στις αντικαταστάσεις")
    return ev, palies


def diavase_apofaseis(p: Path) -> Arxeio:
    """Το αρχείο αποφάσεων, ελεγμένο. ValueError με όλα τα ευρήματα αν κάτι δεν στέκει."""
    p = Path(p)
    if not p.is_file():
        raise ValueError(f"δεν βρέθηκε: {p}")
    raw = p.read_bytes()
    try:
        d = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_xoris_diples)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"{p.name}: άκυρο JSON ({e})") from e
    lathi = sorted(Draft202012Validator(_sxhma()).iter_errors(d), key=lambda e: e.json_path)
    ev = [f"{e.json_path}: {e.message}" for e in lathi]
    palies: dict[str, str] = {}
    if not ev:
        ev, palies = _logiki(d)
    if ev:
        raise ValueError(f"{p.name}: " + " · ".join(ev[:10]))
    return Arxeio(p, hashlib.sha256(raw).hexdigest(), d, palies)


def sygkrine_ekdoseis(palio: Arxeio, neo: Arxeio) -> list[str]:
    """Καμία απόφαση δεν χάνεται σιωπηλά. ValueError αν έλειψε ή ξαναγράφτηκε· επιστρέφει όσες άλλαξαν έλεγχο."""
    n = {a["kodikos"]: a for a in neo.apofaseis}
    ev: list[str] = []
    allaxan: list[str] = []
    for a in palio.apofaseis:
        k = a["kodikos"]
        if k not in n:
            ev.append(f"{k}: έλειψε")
        elif any(a.get(x) != n[k].get(x) for x in STATHERA):
            ev.append(f"{k}: ξαναγράφτηκε. Η νέα απόφαση γράφεται σε νέα γραμμή, με antikathista")
        elif any(a.get(x) != n[k].get(x) for x in ("elegxoi", "den_elegxetai", "mpainei_se")):
            allaxan.append(k)
    if ev:
        raise ValueError("σε σχέση με το προηγούμενο αρχείο αποφάσεων: " + " · ".join(ev))
    return allaxan
