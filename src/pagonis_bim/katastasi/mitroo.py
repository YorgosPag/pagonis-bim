"""Οι γραμμές κατάστασης μέσα στο μητρώο μοντέλων. Κάθε αλλαγή είναι νέα γραμμή, καμία παλιά δεν αλλάζει (ADR-0033)."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

SE_ERGASIA, KOINI, EGKEKRIMENI, ARXEIO = KATASTASEIS = ("σε εργασία", "κοινή", "εγκεκριμένη", "αρχείο")
KLEIDI = "KATASTASEIS"  # το κλειδί του μητρώου όπου μπαίνουν οι γραμμές, τα υπόλοιπα δεν αλλάζουν
# από ποια κατάσταση σε ποια. Η εγκεκριμένη φεύγει μόνο όταν εγκριθεί νεότερη, γι' αυτό λείπει από εδώ
METAVASEIS: dict[str | None, tuple[str, ...]] = {
    None: (SE_ERGASIA, KOINI),
    SE_ERGASIA: (KOINI, ARXEIO),
    KOINI: (EGKEKRIMENI, ARXEIO),
    EGKEKRIMENI: (),
    ARXEIO: (KOINI, EGKEKRIMENI),
}
YPOXREOTIKA = {"aa", "montelo", "anatheorisi", "sha256", "katastasi", "pote", "apo", "logos", "prin"}
SHA = re.compile(r"[0-9a-f]{64}")
Grammi = dict[str, Any]


@dataclass(frozen=True)
class Kanones:
    """Το αρχείο κανόνων του έργου: ποιος εγκρίνει και ποια λάθη σταματούν την έγκριση."""

    egkrinoun: tuple[str, ...]
    sovara: Mapping[str, tuple[str, str]]  # κωδικός → (τίτλος, άρθρο ή δικός μας κανόνας)


def diavase_kanones(d: Any) -> Kanones:
    if not isinstance(d, dict) or set(d) != {"egkrinoun", "sovara"}:
        raise ValueError("κανόνες έκδοσης = {egkrinoun, sovara}")
    egkrinoun = d["egkrinoun"]
    if not isinstance(egkrinoun, list) or not egkrinoun or not all(isinstance(x, str) and x.strip() for x in egkrinoun):
        raise ValueError("egkrinoun = λίστα με όσους εγκρίνουν")
    sovara: dict[str, tuple[str, str]] = {}
    for x in d["sovara"]:
        if set(x) != {"kodikos", "titlos", "vasi"} or not all(str(v).strip() for v in x.values()):
            raise ValueError("κάθε σοβαρό λάθος θέλει kodikos, titlos και vasi (άρθρο ή «δικός μας κανόνας»)")
        if x["kodikos"] in sovara:
            raise ValueError(f"διπλός κωδικός σοβαρού λάθους: {x['kodikos']}")
        sovara[str(x["kodikos"])] = (str(x["titlos"]), str(x["vasi"]))
    if not sovara:
        raise ValueError("χωρίς κανένα σοβαρό λάθος στη λίστα, η έγκριση δεν θα έλεγχε τίποτα")
    return Kanones(tuple(egkrinoun), sovara)


def _apotypoma(g: Grammi) -> str:
    return hashlib.sha256(json.dumps(g, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _ora(x: Any) -> datetime:
    if not isinstance(x, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d(T\d\d:\d\d)?", x):
        raise ValueError(f"ώρα «{x}»: γράφεται ΕΕΕΕ-ΜΜ-ΗΗ ή ΕΕΕΕ-ΜΜ-ΗΗTΩΩ:ΛΛ")
    return datetime.fromisoformat(x)


def _prin(a: str, b: str) -> bool:
    """Αν το `b` είναι πριν από το `a`. Όπου λείπει η ώρα, κρίνει μόνο η ημέρα."""
    x, y = _ora(a), _ora(b)
    return y < x if "T" in a and "T" in b else y.date() < x.date()


def grammes(mitroo: Mapping[str, Any]) -> list[Grammi]:
    r = mitroo.get(KLEIDI, [])
    if not isinstance(r, list):
        raise ValueError(f"{KLEIDI} = λίστα με γραμμές")
    return r


def trexouses(gr: list[Grammi]) -> dict[str, Grammi]:
    """sha256 → η τελευταία του γραμμή, με τη σειρά που μπήκαν στο μητρώο."""
    return {g["sha256"]: g for g in gr}


def elegxos(mitroo: Mapping[str, Any]) -> list[Grammi]:
    """Οι γραμμές, αφού ελεγχθεί ότι καμία δεν άλλαξε, δεν λείπει και δεν μπήκε έξω από τη σειρά."""
    gr = grammes(mitroo)
    prin, pote = "", ""
    nyn: dict[str, Grammi] = {}
    for i, g in enumerate(gr, 1):
        if not isinstance(g, dict) or not set(g) >= YPOXREOTIKA:
            raise ValueError(f"γραμμή {i}: λείπουν {sorted(YPOXREOTIKA - set(g))}")
        if g["aa"] != i or g["prin"] != prin:
            raise ValueError(f"γραμμή {i}: κάποια γραμμή ως εδώ άλλαξε, λείπει ή μπήκε στη μέση")
        if not SHA.fullmatch(str(g["sha256"])):
            raise ValueError(f"γραμμή {i}: το sha256 δεν είναι 64 πεζά δεκαεξαδικά ψηφία")
        if pote and _prin(pote, g["pote"]):
            raise ValueError(f"γραμμή {i}: η ώρα {g['pote']} είναι πριν από την προηγούμενη γραμμή")
        palia = nyn.get(g["sha256"])
        if palia and palia["montelo"] != g["montelo"]:
            raise ValueError(f"γραμμή {i}: το ίδιο αρχείο είναι γραμμένο και στο {palia['montelo']}")
        apo = palia["katastasi"] if palia else None
        antikatastasi = apo == EGKEKRIMENI and g["katastasi"] == ARXEIO and _egkrithike(gr, i, g)
        if g["katastasi"] not in METAVASEIS[apo] and not antikatastasi:
            raise ValueError(f"γραμμή {i}: από «{apo or 'νέο'}» δεν γίνεται «{g['katastasi']}»")
        nyn[g["sha256"]] = g
        prin, pote = _apotypoma(g), g["pote"]
    for m in {g["montelo"] for g in gr}:
        if sum(g["montelo"] == m and g["katastasi"] == EGKEKRIMENI for g in nyn.values()) > 1:
            raise ValueError(f"{m}: δύο εγκεκριμένες εκδόσεις μαζί")
    return gr


def _egkrithike(gr: list[Grammi], i: int, g: Grammi) -> bool:
    """Αν αμέσως μετά τη γραμμή `i` εγκρίνεται άλλη έκδοση του ίδιου μοντέλου."""
    n = gr[i] if i < len(gr) else {}
    return bool(n.get("montelo") == g["montelo"] and n.get("katastasi") == EGKEKRIMENI and n["sha256"] != g["sha256"])


def monon_prosthiki(palio: Mapping[str, Any], neo: Mapping[str, Any]) -> None:
    """Σταματά αν το νέο μητρώο έσβησε ή άλλαξε γραμμή του παλιού."""
    a, b = elegxos(palio), elegxos(neo)
    if b[: len(a)] != a:
        raise ValueError("το νέο μητρώο δεν κρατά όλες τις παλιές γραμμές")


def _vale(gr: list[Grammi], **g: Any) -> list[Grammi]:
    return [*gr, {"aa": len(gr) + 1} | g | {"prin": _apotypoma(gr[-1]) if gr else ""}]


def _sovara(d: Any, sha: str, kan: Kanones, mazi: Collection[str]) -> None:
    """Σταματά αν κάποιο σοβαρό λάθος είναι ανοιχτό ή δεν ελέγχθηκε σε αυτό ακριβώς το αρχείο.

    Έλεγχος που γράφει `mazi` μέτρησε και άλλα μοντέλα: ισχύει μόνο αν είναι ακριβώς αυτά που δίνονται στην έγκριση."""
    if not isinstance(d, dict) or d.get("ifc_sha256") != sha:
        raise ValueError("ο έλεγχος σοβαρών λαθών δεν είναι για αυτό το αρχείο")
    apotelesmata: dict[str, Any] = {}
    alla: set[str] = set()
    for x in d["elegxoi"]:
        if x["kodikos"] in apotelesmata:
            raise ValueError(f"ο έλεγχος «{x['kodikos']}» είναι γραμμένος δύο φορές")
        apotelesmata[x["kodikos"]] = x.get("lathi")
        if "mazi" in x and set(x["mazi"]) != set(mazi):
            apotelesmata[x["kodikos"]] = None
            alla.add(x["kodikos"])
    empodia = []
    for k, (titlos, vasi) in kan.sovara.items():
        n = apotelesmata.get(k)
        if not isinstance(n, int) or isinstance(n, bool) or n < 0:
            me = " μαζί με αυτά τα άλλα μοντέλα" if k in alla else ""
            empodia.append(f"{titlos}: δεν ελέγχθηκε{me} ({vasi})")
        elif n:
            empodia.append(f"{titlos}: {n} ({vasi})")
    if empodia:
        raise ValueError("δεν εγκρίνεται, σοβαρά λάθη: " + " · ".join(empodia))


def prosthese(
    mitroo: Mapping[str, Any],
    *,
    montelo: str,
    sha256: str,
    katastasi: str,
    pote: str,
    apo: str,
    logos: str,
    anatheorisi: str = "",
    kanones: Kanones | None = None,
    sovara: Any = None,
    mazi: Collection[str] = (),
) -> dict[str, Any]:
    """Νέο μητρώο με μία γραμμή παραπάνω. Στην έγκριση, και η παλιά εγκεκριμένη περνά στο αρχείο."""
    gr = elegxos(mitroo)
    if not all(x.strip() for x in (montelo, apo, logos)):
        raise ValueError("montelo, apo και logos δεν μένουν κενά")
    _ora(pote)
    palia = trexouses(gr).get(sha256)
    if katastasi == EGKEKRIMENI:
        if kanones is None or sovara is None:
            raise ValueError("η έγκριση θέλει τους κανόνες έκδοσης και τον έλεγχο σοβαρών λαθών")
        if apo not in kanones.egkrinoun:
            raise ValueError(f"δεν εγκρίνει ο/η «{apo}»")
        if "T" not in pote:
            raise ValueError("η έγκριση θέλει και ώρα")
        _sovara(sovara, sha256, kanones, mazi)
    koina = {"montelo": montelo, "pote": pote, "apo": apo}
    if katastasi == EGKEKRIMENI and palia and EGKEKRIMENI in METAVASEIS[palia["katastasi"]]:
        for g in trexouses(gr).values():
            if g["montelo"] == montelo and g["katastasi"] == EGKEKRIMENI:
                x = {"anatheorisi": g["anatheorisi"], "sha256": g["sha256"], "katastasi": ARXEIO}
                gr = _vale(gr, **koina, **x, logos=f"εγκρίθηκε η {sha256[:8]}")
    neo: dict[str, Any] = {
        "anatheorisi": anatheorisi or (palia["anatheorisi"] if palia else ""),
        "sha256": sha256,
        "katastasi": katastasi,
        "logos": logos,
    }
    if katastasi == EGKEKRIMENI:
        neo["sovara_sha256"] = _apotypoma(sovara)  # με ποιον έλεγχο δόθηκε η έγκριση
        if mazi:
            neo["mazi"] = sorted(set(mazi))
    d = {**mitroo, KLEIDI: _vale(gr, **koina, **neo)}
    monon_prosthiki(mitroo, d)
    return d


def eisagogi(mitroo: Mapping[str, Any], arxeia: Mapping[str, str] | None = None) -> tuple[dict[str, Any], list[str]]:
    """Οι πρώτες γραμμές, από το ιστορικό που έχει ήδη το μητρώο. Και ό,τι δεν μπήκε, με τον λόγο.

    `arxeia`: md5 → sha256 των αρχείων που δόθηκαν, για παλιές εγγραφές που γράφουν μόνο md5.
    Η τρέχουσα αναθεώρηση μπαίνει «κοινή», οι προηγούμενες «αρχείο». Καμία δεν γίνεται εγκεκριμένη από εισαγωγή."""
    if grammes(mitroo):
        raise ValueError(f"το μητρώο έχει ήδη {KLEIDI}: η εισαγωγή γίνεται μία φορά")
    gegonota: list[tuple[str, int, dict[str, Any]]] = []
    ektos = []
    for m in mitroo["MONTELA"]:
        ola = [*reversed(m.get("istoriko", [])), m]
        for i, x in enumerate(ola):
            sha = str(x.get("sha256") or (arxeia or {}).get(str(x.get("md5")), ""))
            if not SHA.fullmatch(sha):
                ektos.append(f"{m['kodikos']} {x['anatheorisi']}: το μητρώο δεν έχει sha256 και δεν δόθηκε το αρχείο")
                continue
            koina = {"montelo": m["kodikos"], "anatheorisi": x["anatheorisi"], "sha256": sha}
            mera = _mera(x["imerominia"])
            gegonota.append((mera, i, koina | {"katastasi": KOINI}))
            if i + 1 < len(ola):
                gegonota.append((max(mera, _mera(ola[i + 1]["imerominia"])), i + 1, koina | {"katastasi": ARXEIO}))
    gr: list[Grammi] = []
    # την ίδια μέρα: πρώτα φεύγει η παλιά στο αρχείο, μετά μπαίνει η νέα
    for mera, _, g in sorted(gegonota, key=lambda x: (x[0], x[2]["montelo"], x[1], x[2]["katastasi"] != ARXEIO)):
        gr = _vale(gr, **g, pote=mera, apo="εισαγωγή", logos="από το ιστορικό του μητρώου")
    d = {**mitroo, KLEIDI: gr}
    elegxos(d)
    return d, ektos


def _mera(x: str) -> str:
    return datetime.strptime(x, "%d/%m/%Y").date().isoformat()


def eikona(mitroo: Mapping[str, Any]) -> dict[str, Any]:
    """Τι δείχνει η σελίδα για κάθε μοντέλο: πρώτα η εγκεκριμένη, με ένδειξη αν υπάρχει νεότερη."""
    gr = elegxos(mitroo)
    proti: dict[str, int] = {}
    for g in gr:
        proti.setdefault(g["sha256"], g["aa"])
    r = {}
    for m in sorted({g["montelo"] for g in gr}):
        dika = [g for g in trexouses(gr).values() if g["montelo"] == m]
        egkekrimeni = next((g for g in dika if g["katastasi"] == EGKEKRIMENI), None)
        # νεότερη είναι όποια μπήκε στο μητρώο μετά την εγκεκριμένη και δεν έχει πάει στο αρχείο
        orio = proti[egkekrimeni["sha256"]] if egkekrimeni else 0
        nees = [g for g in dika if g["katastasi"] in (SE_ERGASIA, KOINI) and proti[g["sha256"]] > orio]
        neoteri = max(nees, key=lambda g: proti[g["sha256"]], default=None)
        r[m] = {
            "fainetai": egkekrimeni or neoteri,
            "endeixi": "υπάρχει νεότερη που δεν έχει εγκριθεί"
            if egkekrimeni and neoteri
            else "δεν έχει εγκριθεί"
            if neoteri
            else "",
            "neoteri": neoteri if egkekrimeni else None,
            "ekdoseis": {k: sum(g["katastasi"] == k for g in dika) for k in KATASTASEIS},
        }
    return r


def keimeno(e: Mapping[str, Any]) -> str:
    r = []
    for m, x in e.items():
        r.append(m)
        for ti, g in (("φαίνεται", x["fainetai"]), ("νεότερη", x["neoteri"])):
            if g:
                r.append(f"  {ti}: {g['anatheorisi'] or '—'} · {g['katastasi']} · {g['sha256'][:12]} · {g['pote']}")
        if x["endeixi"]:
            r.append(f"  ένδειξη: {x['endeixi']}")
        r.append("  εκδόσεις: " + " · ".join(f"{k} {n}" for k, n in x["ekdoseis"].items()))
    return "\n".join(r) + "\n"
