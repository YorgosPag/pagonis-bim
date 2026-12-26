"""Ανάγνωση και έλεγχος της εισόδου JSON: σχήμα, μοναδικοί κωδικοί, σωστές παραπομπές (σφάλμα, όχι «ελλιπές»)."""

from __future__ import annotations

import json
from decimal import Decimal
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any, NoReturn

from jsonschema import Draft202012Validator

SXHMA = "xiliosta_eisodos.schema.json"


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


def _oxi_arithmos(x: str) -> NoReturn:
    raise ValueError(f"μη αποδεκτός αριθμός στο JSON: {x}")


def _monadika_kleidia(zeygi: list[tuple[str, Any]]) -> dict[str, Any]:
    ap = dict(zeygi)
    if len(ap) != len(zeygi):
        raise ValueError(f"διπλό κλειδί στο JSON, ανάμεσα στα: {', '.join(k for k, _ in zeygi)}")
    return ap


def diavase(arxeio: Path) -> dict[str, Any]:
    """Διαβάζει την είσοδο με δεκαδικούς αριθμούς (όχι δυαδικούς) και ελέγχει το σχήμα. ValueError αν δεν ταιριάζει."""
    dedomena = json.loads(
        Path(arxeio).read_text(encoding="utf-8-sig"),
        parse_float=Decimal,
        parse_constant=_oxi_arithmos,
        object_pairs_hook=_monadika_kleidia,
    )
    lathi = epikyrosi(dedomena)
    if lathi:
        raise ValueError("η είσοδος δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:10]))
    ap: dict[str, Any] = dedomena
    return ap


def elegxe_anafores(d: dict[str, Any]) -> list[str]:
    """Λάθη που δεν διορθώνονται με περισσότερα δεδομένα: διπλοί κωδικοί, παραπομπές σε ανύπαρκτα, λάθος κτίριο."""
    lathi: list[str] = []

    def dipla(ti: str, kodikoi: list[str]) -> None:
        lathi.extend(f"διπλός κωδικός: {ti} «{k}»" for k in sorted({k for k in kodikoi if kodikoi.count(k) > 1}))

    ktiria = {k["kodikos"] for k in d["ktiria"]}
    katoikies = {k["kodikos"]: k for k in d["katoikies"]}
    apothikes = {a["kodikos"] for a in d["apothikes"]}
    dipla("κτίριο", [k["kodikos"] for k in d["ktiria"]])
    dipla("ανελκυστήρας", [a["kodikos"] for a in d["anelkystires"]])
    # ένας χώρος κωδικών για κατοικίες, αποθήκες και θέσεις: οι δύο πρώτες είναι γραμμές του ίδιου πίνακα
    dipla("ιδιοκτησία ή θέση", [x["kodikos"] for lista in ("katoikies", "apothikes", "theseis") for x in d[lista]])
    dipla("διανομή αποθηκών του κτιρίου", [x["ktirio"] for x in d["dianomes"]])
    for lista, onoma in (
        ("katoikies", "κατοικία"),
        ("apothikes", "αποθήκη"),
        ("anelkystires", "ανελκυστήρας"),
        ("dianomes", "διανομή"),
    ):
        for x in d[lista]:
            if x.get("ktirio") is not None and x["ktirio"] not in ktiria:
                lathi.append(f"{onoma} «{x.get('kodikos', x['ktirio'])}»: άγνωστο κτίριο «{x['ktirio']}»")
    for k in d["katoikies"]:
        orofoi = [e["orofos"] for e in k.get("epipeda", [])]
        if len(set(orofoi)) != len(orofoi):
            lathi.append(f"κατοικία «{k['kodikos']}»: ο ίδιος όροφος γράφεται δύο φορές")
        if k.get("orofos_anelkystira") is not None and orofoi and k["orofos_anelkystira"] not in orofoi:
            lathi.append(f"κατοικία «{k['kodikos']}»: ο orofos_anelkystira δεν είναι όροφος της κατοικίας")
    for a in d["apothikes"]:
        katoikia = katoikies.get(a["katoikia"])
        if katoikia is None:
            lathi.append(f"αποθήκη «{a['kodikos']}»: άγνωστη κατοικία «{a['katoikia']}»")
        elif katoikia.get("ktirio") is not None and katoikia["ktirio"] != a["ktirio"]:
            lathi.append(
                f"αποθήκη «{a['kodikos']}» του κτιρίου «{a['ktirio']}» δεμένη με την κατοικία «{a['katoikia']}» "
                f"του κτιρίου «{katoikia['ktirio']}»: επιτρέπεται μόνο κατοικία του ίδιου κτιρίου"
            )
    for t in d["theseis"]:
        if t["katoikia"] in apothikes:
            lathi.append(f"θέση «{t['kodikos']}» δεμένη με την αποθήκη «{t['katoikia']}»: θέλει κατοικία (ΑΠ 899/2020)")
        elif t["katoikia"] is not None and t["katoikia"] not in katoikies:
            lathi.append(f"θέση «{t['kodikos']}»: άγνωστη κατοικία «{t['katoikia']}»")
    for x in d["dianomes"]:
        for kodikos in x["exairountai"]:
            if kodikos not in katoikies:
                lathi.append(f"διανομή «{x['ktirio']}»: άγνωστη κατοικία «{kodikos}» στις εξαιρέσεις")
            elif katoikies[kodikos].get("ktirio") not in (None, x["ktirio"]):
                lathi.append(f"διανομή «{x['ktirio']}»: η κατοικία «{kodikos}» είναι σε άλλο κτίριο")
    return lathi
