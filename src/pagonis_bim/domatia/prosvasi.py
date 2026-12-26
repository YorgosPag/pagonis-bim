"""Έλεγχος πρόσβασης δωματίων (ΠΡΟΣΒ-01, ADR-0008): κάθε χώρος έχει πόρτα ή ανοιχτό πέρασμα και φτάνεται από
την είσοδο του διαμερίσματος. Μόνο ανάγνωση: τίποτα δεν διορθώνεται, όλα γράφονται στην αναφορά.

Συνδέσεις ανά όροφο: `perasmata.perasmata` (πόρτες, ανοίγματα χωρίς κούφωμα, γραμμές διαχωρισμού).
**Είσοδος** = πέρασμα προς κοινόχρηστο χώρο ή κλιμακοστάσιο. Πόρτα προς τα έξω, προς εξώστη / ημιυπαίθριο ή προς άλλο
ακίνητο δεν είναι είσοδος, και διαδρομή μέσα από εξώστη / ημιυπαίθριο δεν είναι πρόσβαση.

Βαθμοί:
- ΣΥΓΚΡΟΥΣΗ: υπνοδωμάτιο ή υγρός χώρος χωρίς πρόσβαση, ή που δεν φτάνεται από την είσοδο·
- ΠΡΟΣΟΧΗ: άλλος χώρος χωρίς πρόσβαση / που δεν φτάνεται· υπνοδωμάτιο με πόρτα κατευθείαν στο σαλόνι ενώ το
  διαμέρισμα έχει διάδρομο ή χωλ·
- ΔΕΝ ΕΛΕΓΧΘΗΚΕ: άγνωστη είσοδος, ακίνητο σε πολλούς ορόφους (η σκάλα δεν είναι γνωστή σύνδεση), ασαφής πόρτα,
  υπνοδωμάτιο / υγρός χώρος εκτός ακινήτου·
- ΣΗΜΕΙΩΣΗ: άνοιγμα χωρίς πόρτα στο μοντέλο (μετρά ως πέρασμα).

Φρεάτια και κοινόχρηστοι χώροι δεν ελέγχονται.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import Any

from .katigoria import einai_exoterikos
from .lekseis import YGRA, exei
from .perasmata import ANOIGMA, GRAMMI, PORTA, PROEPILOGI, ParametroiPerasmaton, perasmata
from .perioxes import Domatio

SYGKROUSI = "ΣΥΓΚΡΟΥΣΗ"
PROSOXI = "ΠΡΟΣΟΧΗ"
XORIS_ELEGXO = "ΔΕΝ ΕΛΕΓΧΘΗΚΕ"
SIMEIOSI = "ΣΗΜΕΙΩΣΗ"
YPNOS = ("ΥΠΝΟ", "ΔΩΜΑΤΙΟ")
SALONI = ("ΣΑΛΟΝΙ", "ΚΑΘΙΣΤΙΚΟ")
DIADROMOS = ("ΔΙΑΔΡΟΜ", "ΧΩΛ", "HALL")
FREATIO = ("ΦΡΕΑΤ",)
KOINA = ("ΚΟΙΝΟΧΡ", "ΚΛΙΜΑΚΟΣΤ", "ΠΛΑΤΥΣΚΑΛ")  # κοινόχρηστα σε όποιο ακίνητο κι αν ανήκουν
KOINA_EKTOS = (*DIADROMOS, "ΕΙΣΟΔ", "ΠΡΟΘΑΛ", "ΚΛΙΜΑΚ", "ΣΚΑΛ")  # κοινόχρηστα μόνο εκτός ακινήτου


@dataclass
class EyrimaProsvasis:
    orofos: str
    akinito: str
    arithmos: str
    onoma: str
    vathmos: str
    aitia: str

    def grammi(self) -> dict[str, str]:
        return asdict(self)


def _krisimo(d: Domatio) -> bool:
    """Υπνοδωμάτιο ή υγρός χώρος: χωρίς πρόσβαση = σύγκρουση."""
    return exei(d.onoma, YPNOS) or exei(d.onoma, YGRA)


def _koino(d: Domatio) -> bool:
    """Κοινόχρηστος χώρος ή κλιμακοστάσιο. Χώρος χωρίς ετικέτα εκτός ακινήτου: πιθανώς (`_xoris_etiketa`)."""
    if einai_exoterikos(d.onoma) or exei(d.onoma, FREATIO):
        return False
    if exei(d.onoma, KOINA):
        return True
    return d.akinito is None and (not d.etiketes or exei(d.onoma, KOINA_EKTOS))


def elegxe(
    domatia: list[Domatio],
    portes: dict[str, list[Any]],
    grammes: Iterable[Any] | None = None,
    *,
    anoigmata: dict[str, list[Any]] | None = None,
    par: ParametroiPerasmaton = PROEPILOGI,
) -> list[EyrimaProsvasis]:
    """Ευρήματα πρόσβασης για όλα τα δωμάτια. `portes`: όροφος → περιβλήματα κάτοψης `IfcDoor`· `grammes`: γραμμές
    διαχωρισμού (`.orofos`, `.domatia`, `.geom`)· `anoigmata`: όροφος → γέφυρες των κενών χωρίς κούφωμα."""
    kata_id = {id(d): d for d in domatia}
    seira = {id(d): n for n, d in enumerate(domatia)}
    akmes: dict[int, set[int]] = {i: set() for i in kata_id}
    ektos_grammis: dict[int, set[int]] = {i: set() for i in kata_id}  # πόρτες και ανοίγματα, όχι ενιαίοι χώροι
    eisodoi: dict[int, list[Domatio]] = {}  # χώρος → κοινόχρηστοι όπου ανοίγει
    me_porta: set[int] = set()
    asafi: set[int] = set()
    simeioseis: dict[tuple[int, int], None] = {}
    grammes = list(grammes or [])
    for orofos in dict.fromkeys(d.orofos for d in domatia):
        orofou = [d for d in domatia if d.orofos == orofos]
        for p in perasmata(
            orofou,
            portes.get(orofos, []),
            (anoigmata or {}).get(orofos, []),
            [g for g in grammes if g.orofos == orofos],
            par=par,
        ):
            if p.eidos == PORTA:
                me_porta.update(id(d) for d in p.xoroi())
            if p.asafes:
                asafi.update(id(d) for d in p.konta)
                continue
            a, b = p.plevres
            if a is None or b is None:
                continue
            for d, x in ((a, b), (b, a)):
                akmes[id(d)].add(id(x))
                if p.eidos != GRAMMI:
                    ektos_grammis[id(d)].add(id(x))
                if d.akinito is not None and x.akinito != d.akinito and _koino(x):
                    eisodoi.setdefault(id(d), []).append(x)
            if p.eidos == ANOIGMA:
                # μία σημείωση ανά ζευγάρι χώρων, στον πρώτο του πίνακα που ανήκει σε ακίνητο
                proto, deytero = sorted((a, b), key=lambda d: (d.akinito is None, seira[id(d)]))
                if proto.akinito is not None:
                    simeioseis[id(proto), id(deytero)] = None

    ana_akinito: dict[str, list[Domatio]] = {}
    res: list[EyrimaProsvasis] = []

    def ev(d: Domatio, vathmos: str, aitia: str) -> None:
        res.append(EyrimaProsvasis(d.orofos, d.akinito or "", d.arithmos, d.onoma, vathmos, aitia))

    for d in domatia:
        if d.akinito is not None:
            ana_akinito.setdefault(d.akinito, []).append(d)
        elif _krisimo(d) and not _koino(d):
            ev(d, XORIS_ELEGXO, "χώρος εκτός ακινήτου· δεν ελέγχθηκε η πρόσβαση")

    def ftanomena(arxes: Iterable[int], akinito: str) -> set[int]:
        """Όσα φτάνονται μέσα στο ακίνητο· εξώστης / ημιυπαίθριος φτάνεται αλλά δεν οδηγεί αλλού."""
        res_: set[int] = set()
        stoiva = list(arxes)
        while stoiva:
            i = stoiva.pop()
            if i in res_:
                continue
            res_.add(i)
            if not einai_exoterikos(kata_id[i].onoma):
                stoiva += [j for j in akmes[i] if kata_id[j].akinito == akinito]
        return res_

    for akinito, ds in sorted(ana_akinito.items()):
        elegxomena = [d for d in ds if not exei(d.onoma, FREATIO) and not _koino(d)]
        if not elegxomena:
            continue
        orofoi = list(dict.fromkeys(d.orofos for d in elegxomena))
        arxes = [d for d in elegxomena if id(d) in eisodoi and not einai_exoterikos(d.onoma)]

        def akinitou(aitia: str, akinito: str = akinito, orofoi: list[str] = orofoi) -> None:
            res.append(EyrimaProsvasis(", ".join(orofoi), akinito, "", "", XORIS_ELEGXO, aitia))

        diadromi = len(orofoi) == 1 and bool(arxes)
        if not arxes:
            akinitou("είσοδος άγνωστη (καμία πόρτα προς κοινόχρηστο ή κλιμακοστάσιο)· δεν ελέγχθηκε η διαδρομή")
        if len(orofoi) > 1:
            akinitou("δύο ή περισσότεροι όροφοι χωρίς γνωστή σύνδεση (σκάλα)· δεν ελέγχθηκε η διαδρομή από την είσοδο")
        elif arxes and all(not x.etiketes for d in arxes for x in eisodoi[id(d)]):
            x = eisodoi[id(arxes[0])][0]
            akinitou(f"η είσοδος βγαίνει σε χώρο χωρίς ετικέτα («{x.onoma}», πρόταση)· να επιβεβαιωθεί")

        ftanei = ftanomena([id(d) for d in arxes], akinito) if diadromi else set()
        exei_diadromo = any(exei(d.onoma, DIADROMOS) for d in ds)
        kleistoi = [d for d in elegxomena if not einai_exoterikos(d.onoma)]
        for d in elegxomena:
            vathmos = SYGKROUSI if _krisimo(d) else PROSOXI
            geitones = [kata_id[j] for j in akmes[id(d)]]
            if not einai_exoterikos(d.onoma):
                geitones = [x for x in geitones if x.akinito == akinito and not einai_exoterikos(x.onoma)]
            if not geitones and id(d) not in eisodoi:
                if id(d) in asafi:
                    ev(d, XORIS_ELEGXO, "πόρτα με ασαφείς πλευρές στο μοντέλο· δεν ελέγχθηκε η πρόσβαση")
                elif id(d) not in me_porta and not akmes[id(d)]:
                    ev(d, vathmos, "καμία πόρτα και κανένα ανοιχτό πέρασμα")
                elif len(kleistoi) > 1 or arxes:
                    ev(d, vathmos, "πόρτα μόνο προς τα έξω, εξώστη ή άλλο ακίνητο· καμία πρόσβαση από μέσα")
                continue  # ένας μόνο χώρος με εξωτερική πόρτα: το λέει ήδη η «είσοδος άγνωστη»
            if diadromi and id(d) not in ftanei:
                if ftanomena([id(d)], akinito) & asafi:
                    ev(
                        d,
                        XORIS_ELEGXO,
                        "πόρτα με ασαφείς πλευρές στη διαδρομή· δεν ελέγχθηκε αν φτάνεται από την είσοδο",
                    )
                else:
                    ev(d, vathmos, "δεν φτάνεται από την είσοδο του διαμερίσματος")
            sto_saloni = any(exei(kata_id[j].onoma, SALONI) for j in ektos_grammis[id(d)])
            if exei_diadromo and exei(d.onoma, YPNOS) and sto_saloni:
                ev(d, PROSOXI, "υπνοδωμάτιο με πόρτα κατευθείαν στο σαλόνι, ενώ υπάρχει διάδρομος / χωλ")
    for i, j in simeioseis:
        ev(kata_id[i], SIMEIOSI, f"άνοιγμα χωρίς πόρτα στο μοντέλο προς «{kata_id[j].onoma}»")
    return res


def synopsi(
    domatia: list[Domatio],
    eyrimata: list[EyrimaProsvasis],
    anelegkta: list[str],
    par: ParametroiPerasmaton = PROEPILOGI,
) -> dict[str, Any]:
    """Τι ελέγχθηκε. `anelegkta`: ό,τι δεν μπήκε καν στον έλεγχο (όροφος χωρίς κάτοψη, χώρος που δεν έκλεισε)."""
    ana_vathmo = {v: sum(1 for e in eyrimata if e.vathmos == v) for v in (SYGKROUSI, PROSOXI, XORIS_ELEGXO, SIMEIOSI)}
    akinita = len({d.akinito for d in domatia if d.akinito is not None})
    return {
        "akinita": akinita,
        "ana_vathmo": ana_vathmo,
        "anelegkta": anelegkta,
        "ola_ftanontai": akinita > 0
        and not anelegkta
        and not any(ana_vathmo[v] for v in (SYGKROUSI, PROSOXI, XORIS_ELEGXO)),
        "parametroi": asdict(par),
    }


def keimeno_synopsis(s: dict[str, Any] | None) -> list[str]:
    """Οι γραμμές της αναφοράς πριν από τον πίνακα ευρημάτων. «Όλα φτάνονται» μόνο όταν ελέγχθηκαν όλα."""
    if s is None:
        return ["Η πρόσβαση δεν ελέγχθηκε."]
    if s["ola_ftanontai"]:
        return ["Όλα φτάνονται: κάθε χώρος έχει πόρτα ή ανοιχτό πέρασμα και φτάνεται από την είσοδο."]
    if not s["akinita"]:
        g = ["Κανένας χώρος δεν ανήκει σε ακίνητο: η πρόσβαση δεν ελέγχθηκε."]
    else:
        g = ["Ευρήματα: " + " · ".join(f"{k} {v}" for k, v in s["ana_vathmo"].items()) + "."]
    if s["anelegkta"]:
        g += ["", "Έμειναν εκτός ελέγχου:", "", *[f"- {x}" for x in s["anelegkta"]]]
    return g
