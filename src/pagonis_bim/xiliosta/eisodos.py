"""Ανάγνωση και έλεγχος της εισόδου JSON: σχήμα, μοναδικοί κωδικοί, σωστές παραπομπές (σφάλμα, όχι «ελλιπές»)."""

from __future__ import annotations

import json
import math
import unicodedata
from decimal import Decimal
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any, NoReturn

from jsonschema import Draft202012Validator

SXHMA = "xiliosta_eisodos.schema.json"
# Κεφαλαία ελληνικά και κυριλλικά που τυπώνονται ίδια με λατινικά, και οι παύλες: για τη σύγκριση κωδικών
_OMOIA = str.maketrans("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧАВЕКМНОРСТХ‐‑‒–—−", "ABEZHIKMNOPTYXABEKMHOPCTX------")


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


def elegxe_sxhma(dedomena: object, ti: str = "η είσοδος") -> None:
    lathi = epikyrosi(dedomena)
    if lathi:
        raise ValueError(f"{ti} δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:10]))


def _mesa_sta_oria(keimeno: str) -> None:
    """Δεκτός μόνο αριθμός που χωρά σε float: ούτε άπειρο (`1e999`) ούτε μη μηδενικός που γίνεται μηδέν."""
    x = float(keimeno)
    if not math.isfinite(x) or (x == 0 and not Decimal(keimeno).is_zero()):
        raise ValueError(f"αριθμός εκτός ορίων στο JSON: {keimeno[:10]}…")


def _dekadikos(keimeno: str) -> Decimal:
    _mesa_sta_oria(keimeno)
    return Decimal(keimeno)


def _akeraios(keimeno: str) -> int:
    _mesa_sta_oria(keimeno)
    return int(keimeno)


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
        parse_float=_dekadikos,
        parse_int=_akeraios,
        parse_constant=_oxi_arithmos,
        object_pairs_hook=_monadika_kleidia,
    )
    elegxe_sxhma(dedomena)
    ap: dict[str, Any] = dedomena
    return ap


def _opos_fainetai(kodikos: str) -> str:
    """Κλειδί σύγκρισης: ίδιο για κωδικούς που τυπώνονται ίδιοι (Α ελληνικό ή λατινικό) ή αλλάζουν μόνο σε πεζά."""
    return unicodedata.normalize("NFKC", kodikos).upper().translate(_OMOIA)


def elegxe_anafores(d: dict[str, Any]) -> list[str]:
    """Λάθη που δεν διορθώνονται με περισσότερα δεδομένα: διπλοί κωδικοί, παραπομπές σε ανύπαρκτα, λάθος κτίριο,
    δηλώσεις που αντιφάσκουν."""
    lathi: list[str] = []

    def dipla(ti: str, kodikoi: list[str]) -> None:
        lathi.extend(f"διπλός κωδικός: {ti} «{k}»" for k in sorted({k for k in kodikoi if kodikoi.count(k) > 1}))
        omoioi: dict[str, set[str]] = {}
        for k in kodikoi:
            omoioi.setdefault(_opos_fainetai(k), set()).add(k)
        lathi.extend(
            f"διπλός κωδικός: {ti} {', '.join(f'«{k}»' for k in sorted(idioi))} μοιάζουν (άλλο αλφάβητο, πεζά ή παύλα)"
            for idioi in omoioi.values()
            if len(idioi) > 1
        )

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
        if "exairesi_anelkystira" in k and "k_anelkystira" in k:
            lathi.append(
                f"κατοικία «{k['kodikos']}»: και εξαίρεση από τον ανελκυστήρα και συντελεστής k_anelkystira· μόνο ένα"
            )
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
