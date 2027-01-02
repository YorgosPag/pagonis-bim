"""Αναφορά Markdown από το αποτέλεσμα: κάθε πίνακας με τις ενδιάμεσες τιμές του, για έλεγχο με το χέρι."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .stroggylopoiisi import grafi

KATASTASEIS = {
    "protasi": "πρόταση, όλα τα δεδομένα υπάρχουν",
    "prosorino": "ΠΡΟΣΩΡΙΝΟ, με καθαρά εμβαδά",
    "provlima": "ΠΡΟΒΛΗΜΑ, δες τα ευρήματα",
    "ellipes": "ΕΛΛΙΠΕΣ, δεν βγαίνουν χιλιοστά",
}
_EIDI = {"leipei": "ΛΕΙΠΕΙ", "provlima": "ΠΡΟΒΛΗΜΑ", "proeidopoiisi": "Προσοχή"}


def _t(x: Any, psifia: int = 3) -> str:
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "ναι" if x else "όχι"
    if isinstance(x, float):
        return f"{x:z.{psifia}f}".replace(".", ",")
    if isinstance(x, dict):
        return " · ".join(f"{k}: {_t(v, 2)}" for k, v in x.items())
    return str(x).replace("|", "\\|").replace("\n", " ")


def _pinakas(kefalides: list[str], grammes: Iterable[Iterable[Any]]) -> list[str]:
    ap = ["| " + " | ".join(kefalides) + " |", "|" + "---|" * len(kefalides)]
    return [*ap, *("| " + " | ".join(_t(x) for x in g) + " |" for g in grammes), ""]


def _axia(r: dict[str, Any]) -> list[str]:
    s = [
        "## Αξία κάθε κατοικίας",
        "",
        "W0 = κ_πρόσοψης · κ_μεγέθους · κ_ποιότητας · [ Σ(A · κ_ορόφου) + κ_μέσος · ανοιχτοί ισοδύναμοι ]",
        "",
    ]
    s += _pinakas(
        [
            "Κατοικία",
            "Κτίριο",
            "Όροφος: A × κ = γινόμενο",
            "Κλειστό τ.μ.",
            "κ_μέσος",
            "Ημιυπ. τ.μ.",
            "Εξώστες τ.μ.",
            "Ανοιχτοί ισοδύναμοι",
            "κ_πρόσοψης",
            "κ_μεγέθους",
            "κ_ποιότητας",
            "W0",
        ],
        (
            [
                k["kodikos"],
                k["ktirio"],
                " + ".join(
                    f"{e['orofos']}: {_t(e['kleisto_m2'])} × {_t(e['k_orofou'], 2)} = {_t(e['ginomeno'])}"
                    for e in k["epipeda"]
                )
                or None,
                k["kleisto_m2"],
                k["k_mesos"],
                k["hmiypaithrioi_m2"],
                k["exostes_m2"],
                k["anoixtoi_isodynamo_m2"],
                k["k_prosopsis"],
                k["k_megethous"],
                k["k_poiotitas"],
                k["w0"],
            ]
            for k in r["katoikies"]
        ),
    )
    return s


def _parartimata(r: dict[str, Any]) -> list[str]:
    s = ["## Αποθήκες", ""]
    s += _pinakas(
        ["Αποθήκη", "Κτίριο", "Δεμένη με", "τ.μ.", "κ_αποθήκης", "W"],
        ([a[k] for k in ("kodikos", "ktirio", "katoikia", "emvado_m2", "k_apothikis", "w")] for a in r["apothikes"]),
    )
    if r["katoikies_xoris_apothiki"]:
        s += [f"Κατοικίες χωρίς αποθήκη: {', '.join(r['katoikies_xoris_apothiki'])}.", ""]
    s += [
        "## Θέσεις στάθμευσης",
        "",
        f"Μετρούν στην αξία: {_t(r['thesi_metra']['metroun'])} ({r['thesi_metra']['logos']}).",
        "",
    ]
    s += _pinakas(
        ["Θέση", "Είδος", "Κατοικία", "Αυτοκίνητα", "τ.μ.", "κ_θέσης", "W"],
        (
            [t[k] for k in ("kodikos", "eidos", "katoikia", "oximata", "emvado_m2", "k_thesis", "w")]
            for t in r["theseis"]
        ),
    )
    if r["thesi_metra"]["katoikies_xoris_thesi"]:
        s += [f"Κατοικίες χωρίς θέση: {', '.join(r['thesi_metra']['katoikies_xoris_thesi'])}.", ""]
    return s


def _meridio(pedio: str, x: Any, dekadika: int) -> Any:
    """Τα μερίδια με σταθερά δεκαδικά· το ακριβές και το υπόλοιπο με τρία παραπάνω, για να φαίνεται η σειρά."""
    if pedio in ("akeraio", "xiliosta"):
        return grafi(x, dekadika)
    return _t(x, 3 + dekadika) if pedio in ("akrives", "ypoloipo") else x


def _xiliosta(r: dict[str, Any]) -> list[str]:
    s: list[str] = []
    for p in r["pinakes"]:
        dekadika = p["dekadika"]
        anelkystiras = p["kodikos"].startswith("P3-")
        s += [f"## {p['titlos']}", ""]
        koina = ("varos", "akrives", "akeraio", "ypoloipo", "xiliosta")
        if anelkystiras:
            pedia: tuple[str, ...] = (
                "kodikos",
                "kleisto_m2",
                "orofos_anelkystira",
                "k_anelkystira",
                "k_anelkystira_pigi",
                *koina,
            )
            kef = ["Κατοικία", "Κλειστό τ.μ.", "Όροφος", "κ_ανελκυστήρα", "Πηγή ή εξαίρεση"]
        else:
            pedia = ("kodikos", "ktirio", "demeni_me", "w0", "w_apothikon", "w_theseon", *koina)
            kef = ["Ιδιοκτησία", "Κτίριο", "Δεμένη με", "W0", "W αποθηκών", "W θέσεων"]
        s += _pinakas(
            [*kef, "Βάρος W", f"Ακριβές στα {p['n']}", "Χωρίς το υπόλοιπο", "Υπόλοιπο", "**Τελικό**"],
            ([_meridio(k, g[k], dekadika) for k in pedia] for g in p["grammes"]),
        )
        s += [
            f"Άθροισμα βαρών {_t(p['athroisma_varon'])} · άθροισμα τελικών **{grafi(p['athroisma'], dekadika)}**.",
            "",
        ]
        if "ana_ktirio" in p:
            s += [
                "Ανά κτίριο: " + " · ".join(f"{k} = {grafi(v, dekadika)}" for k, v in p["ana_ktirio"].items()) + ".",
                "",
            ]
    if r["pinakes"]:
        s += [r["simeiosi_p2a"], "", r["simeiosi_p4"], ""]
    if r["sygkrisi_me_emvado"]:
        s += [f"## {r['sygkrisi_me_emvado']['titlos']}", ""]
        dekadika = r["parametroi"]["dekadika"]["timi"]
        s += _pinakas(
            ["Κατοικία", "Μόνο με εμβαδόν"],
            ([k, grafi(v, dekadika)] for k, v in r["sygkrisi_me_emvado"]["xiliosta"].items()),
        )
    return s


def _dianomes(r: dict[str, Any]) -> list[str]:
    s: list[str] = []
    for d in r["dianomes_apothikon"]:
        s += [
            f"## Π5 Στόχος αποθηκών κτιρίου {d['ktirio']}",
            "",
            f"Διαθέσιμα {_t(d['emvado_m2'])} τ.μ., ελάχιστο {_t(d['s_min_m2'])} τ.μ. "
            f"Εξαιρούνται: {', '.join(d['exairountai']) or 'καμία'}.",
            "",
        ]
        s += _pinakas(
            ["Κατοικία", "W0", "Στόχος τ.μ.", "Σχέδιο τ.μ.", "Απόκλιση τ.μ."],
            ([g[k] for k in ("katoikia", "w0", "stoxos_m2", "sxediou_m2", "apoklisi_m2")] for g in d["grammes"]),
        )
    return s


def markdown(r: dict[str, Any]) -> str:
    s = [
        f"# Χιλιοστά: {_t(r['ergo'])}",
        "",
        f"**{r['simansi']}**",
        "",
        f"- Κατάσταση: **{KATASTASEIS[r['katastasi']]}**",
        f"- Εμβαδά: {r['vasi_emvadou']['perigrafi']}",
        *(f"- Πηγή: {p['arxeio']}, sha256 `{p['sha256']}`" for p in r.get("piges", [])),
        "",
    ]
    if r["evrimata"]:
        s += ["## Ευρήματα", ""]
        s += _pinakas(
            ["Είδος", "Πού", "Πεδίο", "Τι"],
            ([_EIDI[e["eidos"]], e["antikeimeno"], e["pedio"], e["keimeno"]] for e in r["evrimata"]),
        )
    s += _xiliosta(r) + _axia(r) + _parartimata(r) + _dianomes(r)
    s += ["## Παράμετροι", ""]
    s += _pinakas(
        ["Παράμετρος", "Τι είναι", "Τιμή", "Πηγή", "Άλλαξε από την προεπιλογή"],
        ([k, p["perigrafi"], p["timi"], p["pigi"], p["allaxe"]] for k, p in r["parametroi"].items()),
    )
    s += _pinakas(["Κτίριο", "Συντελεστής εμπορικότητας"], ([k["kodikos"], k["se"]] for k in r["ktiria"]))
    return "\n".join(s).rstrip() + "\n"
