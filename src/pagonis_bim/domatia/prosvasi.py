"""Έλεγχος πρόσβασης δωματίων (ΠΡΟΣΒ-01, ADR-0008): κάθε χώρος έχει πόρτα ή ανοιχτό πέρασμα και φτάνεται από
την είσοδο του διαμερίσματος. Μόνο ανάγνωση: τίποτα δεν διορθώνεται, όλα γράφονται στην αναφορά.

Συνδέσεις ανά όροφο: `perasmata.perasmata` (πόρτες, ανοίγματα χωρίς κούφωμα, γραμμές διαχωρισμού).
**Είσοδος** = πέρασμα προς κοινόχρηστο χώρο ή κλιμακοστάσιο. Πόρτα προς τα έξω, προς εξώστη / ημιυπαίθριο ή προς άλλο
ακίνητο δεν είναι είσοδος, και διαδρομή μέσα από εξώστη / ημιυπαίθριο δεν είναι πρόσβαση.

**Κάθε χώρος παίρνει ακριβώς μία κατάσταση** (`Katastasi`) και η φράση «Όλα φτάνονται» βγαίνει μόνο από αυτές:
- φτάνεται: υπάρχει διαδρομή από επιβεβαιωμένη είσοδο (προς κοινόχρηστο με ετικέτα σχεδίου)·
- δεν φτάνεται: εύρημα ΣΥΓΚΡΟΥΣΗ για υπνοδωμάτιο ή υγρό χώρο, ΠΡΟΣΟΧΗ για άλλον·
- δεν ελέγχθηκε, με αιτία: άγνωστη ή αμφίβολη είσοδος, ακίνητο σε πολλούς ορόφους (η σκάλα δεν είναι γνωστή
  σύνδεση), ασαφής πόρτα, χώρος εκτός ακινήτου, «Φρεάτιο» μόνο από πρόταση·
- εξαιρείται, **μόνο με ετικέτα σχεδίου**: φρεάτιο, κοινόχρηστος, εξώστης εκτός ακινήτου.

Ευρήματα που δεν αλλάζουν την κατάσταση: υπνοδωμάτιο με πόρτα κατευθείαν στο σαλόνι ενώ υπάρχει διάδρομος (ΠΡΟΣΟΧΗ),
άνοιγμα χωρίς πόρτα στο μοντέλο (ΣΗΜΕΙΩΣΗ· μετρά ως πέρασμα).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import Any

from .katigoria import einai_exoterikos
from .lekseis import YGRA, exei, kleidi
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
KOINA = ("ΚΟΙΝΟΧΡ", "ΚΛΙΜΑΚ", "ΣΚΑΛ", "ΕΙΣΟΔ", "ΠΡΟΘΑΛ", *DIADROMOS)  # κοινόχρηστα, μόνο εκτός ακινήτου
SKALA = ("ΚΛΙΜΑΚ", "ΣΚΑΛ")
# «ΚΟΙΝΟΧΡΗΣΤΟ WC», «ΑΠΟΘΗΚΗ ΚΛΙΜΑΚΟΣΤΑΣΙΟΥ», «ΚΟΙΝΟΧΡΗΣΤΗ ΤΑΡΑΤΣΑ»: από εκεί δεν μπαίνεις σε διαμέρισμα
OXI_EISODOS = ("ΑΠΟΘΗΚ", "ΤΑΡΑΤΣ", *YPNOS, *YGRA)

FTANETAI = "φτάνεται"
DEN_FTANETAI = "δεν φτάνεται"
ANELEGKTOS = "δεν ελέγχθηκε"
EXAIREITAI = "εξαιρείται"
KATASTASEIS = (FTANETAI, DEN_FTANETAI, ANELEGKTOS, EXAIREITAI)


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


def _ola(d: Domatio, lekseis: tuple[str, ...]) -> bool:
    """Όλες οι ετικέτες σχεδίου του χώρου έχουν κάποια από τις λέξεις. Μια πρόταση ονόματος δεν μετρά, και χώρος
    «ΦΡΕΑΤΙΟ / ΛΟΥΤΡΟ» δεν είναι φρεάτιο."""
    return bool(d.etiketes) and all(exei(e, lekseis) for e in d.etiketes)


def _koino(d: Domatio) -> bool:
    """Κοινόχρηστος χώρος ή κλιμακοστάσιο με ετικέτα σχεδίου, εκτός ακινήτου (η σκάλα ενός ακινήτου είναι δική του)."""
    if d.akinito is not None or not _ola(d, KOINA) or any(einai_exoterikos(e) for e in d.etiketes):
        return False
    return all(kleidi(e).startswith(kleidi("ΚΛΙΜΑΚ")) or not exei(e, OXI_EISODOS) for e in d.etiketes)


def _eksaireitai(d: Domatio) -> str | None:
    """Η αιτία εξαίρεσης από τον έλεγχο, μόνο από ετικέτα σχεδίου."""
    if _ola(d, FREATIO):
        return "φρεάτιο (ετικέτα σχεδίου)"
    if _koino(d):
        return "κοινόχρηστος χώρος (ετικέτα σχεδίου)"
    if d.akinito is None and d.etiketes and all(einai_exoterikos(e) for e in d.etiketes):
        return "εξωτερικός χώρος εκτός ακινήτου (ετικέτα σχεδίου)"
    return None


@dataclass
class Katastasi:
    domatio: Domatio
    katastasi: str
    aitia: str = ""
    akinitou: bool = False  # η αιτία αφορά το ακίνητο: ένα εύρημα για όλους τους χώρους του

    def grammi(self) -> dict[str, str]:
        d = self.domatio
        return {
            "orofos": d.orofos,
            "akinito": d.akinito or "",
            "arithmos": d.arithmos,
            "onoma": d.onoma,
            "katastasi": self.katastasi,
            "aitia": self.aitia,
        }


@dataclass
class Exetasi:
    katastaseis: list[Katastasi]  # μία ανά χώρο, με τη σειρά των χώρων
    eyrimata: list[EyrimaProsvasis]


def elegxe(
    domatia: list[Domatio],
    portes: dict[str, list[Any]],
    grammes: Iterable[Any] | None = None,
    *,
    anoigmata: dict[str, list[Any]] | None = None,
    xamila: dict[str, Any] | None = None,
    par: ParametroiPerasmaton = PROEPILOGI,
) -> Exetasi:
    """Κατάσταση κάθε χώρου και ευρήματα πρόσβασης. `portes`: όροφος → περιβλήματα κάτοψης `IfcDoor`· `grammes`: γραμμές
    διαχωρισμού (`.orofos`, `.domatia`, `.geom`)· `anoigmata`: όροφος → γέφυρες των κενών χωρίς κούφωμα·
    `xamila`: όροφος → στερεά κοντά στο δάπεδο (ποδιές)."""
    kata_id = {id(d): d for d in domatia}
    seira = {id(d): n for n, d in enumerate(domatia)}
    akmes: dict[int, set[int]] = {i: set() for i in kata_id}
    ektos_grammis: dict[int, set[int]] = {i: set() for i in kata_id}  # πόρτες και ανοίγματα, όχι ενιαίοι χώροι
    eisodoi: set[int] = set()  # χώροι που ανοίγουν σε κοινόχρηστο με ετικέτα
    amfivoles: set[int] = set()  # χώροι που ανοίγουν σε χώρο χωρίς ετικέτα εκτός ακινήτου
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
            xamila=(xamila or {}).get(orofos),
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
                if d.akinito is not None and _koino(x):
                    eisodoi.add(id(d))
                elif d.akinito is not None and x.akinito is None and not x.etiketes:
                    amfivoles.add(id(d))
            if p.eidos == ANOIGMA:
                # μία σημείωση ανά ζευγάρι χώρων, στον πρώτο του πίνακα που ανήκει σε ακίνητο
                proto, deytero = sorted((a, b), key=lambda d: (d.akinito is None, seira[id(d)]))
                if proto.akinito is not None:
                    simeioseis[id(proto), id(deytero)] = None

    eksaireseis = {id(d): _eksaireitai(d) for d in domatia}
    ana_akinito: dict[str, list[Domatio]] = {}
    for d in domatia:
        if d.akinito is not None:
            ana_akinito.setdefault(d.akinito, []).append(d)

    def odigei(d: Domatio) -> bool:
        """Περνά διαδρομή από μέσα του; Από εξώστη, ημιυπαίθριο ή φρεάτιο όχι."""
        return eksaireseis[id(d)] is None and not einai_exoterikos(d.onoma)

    def ftanomena(arxes: Iterable[int]) -> set[int]:
        """Όσα φτάνονται μέσα στο ίδιο ακίνητο· εξώστης / ημιυπαίθριος φτάνεται αλλά δεν οδηγεί αλλού."""
        ap: set[int] = set()
        stoiva = [i for i in arxes if odigei(kata_id[i])]
        while stoiva:
            i = stoiva.pop()
            if i not in ap:
                ap.add(i)
                if odigei(kata_id[i]):
                    stoiva += [j for j in akmes[i] if kata_id[j].akinito == kata_id[i].akinito]
        return ap

    ftanei, isos = ftanomena(eisodoi), ftanomena(amfivoles)

    def katastasi(d: Domatio) -> Katastasi:
        i = id(d)
        aitia = eksaireseis[i]
        if aitia is not None:
            return Katastasi(d, EXAIREITAI, aitia)
        if d.akinito is None:
            return Katastasi(d, ANELEGKTOS, "χώρος εκτός ακινήτου· δεν ελέγχθηκε η πρόσβαση")
        if i in ftanei:
            return Katastasi(d, FTANETAI)
        ds = ana_akinito[d.akinito]
        polloi_orofoi = len({x.orofos for x in ds}) > 1
        mezoneta = Katastasi(
            d,
            ANELEGKTOS,
            "δύο ή περισσότεροι όροφοι χωρίς γνωστή σύνδεση (σκάλα)· δεν ελέγχθηκε η διαδρομή από την είσοδο",
            True,
        )
        geitones = [kata_id[j] for j in akmes[i]]
        if not einai_exoterikos(d.onoma):
            geitones = [x for x in geitones if x.akinito == d.akinito and odigei(x)]
        if not geitones and i not in eisodoi | amfivoles:
            if i in asafi:
                return Katastasi(d, ANELEGKTOS, "πόρτα με ασαφείς πλευρές στο μοντέλο· δεν ελέγχθηκε η πρόσβαση")
            if polloi_orofoi and (exei(d.onoma, SKALA) or not _krisimo(d)):
                return mezoneta  # ίσως εδώ φτάνει η σκάλα
            if i not in me_porta and not akmes[i]:
                if not d.etiketes and exei(d.onoma, FREATIO):
                    return Katastasi(d, ANELEGKTOS, "«Φρεάτιο» μόνο από πρόταση, χωρίς ετικέτα σχεδίου και χωρίς πόρτα")
                return Katastasi(d, DEN_FTANETAI, "καμία πόρτα και κανένα ανοιχτό πέρασμα")
            if sum(1 for x in ds if odigei(x)) > 1:
                return Katastasi(
                    d, DEN_FTANETAI, "πόρτα μόνο προς τα έξω, εξώστη ή άλλο ακίνητο· καμία πρόσβαση από μέσα"
                )
        if i in isos:
            return Katastasi(
                d,
                ANELEGKTOS,
                "η μόνη είσοδος που οδηγεί εδώ βγαίνει σε χώρο χωρίς ετικέτα εκτός ακινήτου· να επιβεβαιωθεί",
                True,
            )
        if ftanomena([i]) & asafi:
            return Katastasi(
                d, ANELEGKTOS, "πόρτα με ασαφείς πλευρές στη διαδρομή· δεν ελέγχθηκε αν φτάνεται από την είσοδο"
            )
        if polloi_orofoi:
            return mezoneta
        if not any(id(x) in ftanei | isos for x in ds):
            return Katastasi(
                d,
                ANELEGKTOS,
                "είσοδος άγνωστη (καμία πόρτα προς κοινόχρηστο ή κλιμακοστάσιο)· δεν ελέγχθηκε η διαδρομή",
                True,
            )
        return Katastasi(d, DEN_FTANETAI, "δεν φτάνεται από την είσοδο του διαμερίσματος")

    katastaseis = [katastasi(d) for d in domatia]
    return Exetasi(katastaseis, _eyrimata(katastaseis, ektos_grammis, simeioseis))


def _eyrimata(
    katastaseis: list[Katastasi], ektos_grammis: dict[int, set[int]], simeioseis: Iterable[tuple[int, int]]
) -> list[EyrimaProsvasis]:
    """Οι γραμμές του πίνακα: ό,τι δεν φτάνεται ή δεν ελέγχθηκε, και όσα ευρήματα δεν αλλάζουν την κατάσταση."""
    kata_id = {id(k.domatio): k.domatio for k in katastaseis}
    res: list[EyrimaProsvasis] = []

    def ev(d: Domatio, vathmos: str, aitia: str) -> None:
        res.append(EyrimaProsvasis(d.orofos, d.akinito or "", d.arithmos, d.onoma, vathmos, aitia))

    omades: dict[tuple[str, str], list[Domatio]] = {}
    for k in katastaseis:
        if k.akinitou:
            omades.setdefault((k.domatio.akinito or "", k.aitia), []).append(k.domatio)
    for (akinito, aitia), ds in sorted(omades.items(), key=lambda x: x[0]):
        orofoi = ", ".join(dict.fromkeys(d.orofos for d in ds))
        xoroi = ", ".join(d.onoma for d in ds)
        res.append(EyrimaProsvasis(orofoi, akinito, "", "", XORIS_ELEGXO, f"{aitia} (χώροι: {xoroi})"))
    me_diadromo = {d.akinito for d in kata_id.values() if d.akinito is not None and exei(d.onoma, DIADROMOS)}
    for k in katastaseis:
        d = k.domatio
        if k.katastasi == DEN_FTANETAI:
            ev(d, SYGKROUSI if _krisimo(d) else PROSOXI, k.aitia)
        elif k.katastasi == ANELEGKTOS and not k.akinitou:
            ev(d, XORIS_ELEGXO, k.aitia)
        sto_saloni = any(exei(kata_id[j].onoma, SALONI) for j in ektos_grammis[id(d)])
        if d.akinito in me_diadromo and exei(d.onoma, YPNOS) and sto_saloni:
            ev(d, PROSOXI, "υπνοδωμάτιο με πόρτα κατευθείαν στο σαλόνι, ενώ υπάρχει διάδρομος / χωλ")
    for i, j in simeioseis:
        ev(kata_id[i], SIMEIOSI, f"άνοιγμα χωρίς πόρτα στο μοντέλο προς «{kata_id[j].onoma}»")
    return res


def synopsi(exetasi: Exetasi, anelegkta: list[str], par: ParametroiPerasmaton = PROEPILOGI) -> dict[str, Any]:
    """Τι ελέγχθηκε. `anelegkta`: ό,τι δεν έγινε καν χώρος (ακίνητο χωρίς κάτοψη, ετικέτα χωρίς κλειστό χώρο).

    «Όλα φτάνονται» = κάθε χώρος φτάνεται ή εξαιρείται με ετικέτα σχεδίου, και δεν έμεινε τίποτα εκτός."""
    ana_vathmo = {
        v: sum(1 for e in exetasi.eyrimata if e.vathmos == v) for v in (SYGKROUSI, PROSOXI, XORIS_ELEGXO, SIMEIOSI)
    }
    plithi = {k: sum(1 for x in exetasi.katastaseis if x.katastasi == k) for k in KATASTASEIS}
    return {
        "akinita": len({k.domatio.akinito for k in exetasi.katastaseis if k.domatio.akinito is not None}),
        "katastaseis": plithi,
        "ana_vathmo": ana_vathmo,
        "anelegkta": anelegkta,
        "ola_ftanontai": plithi[FTANETAI] > 0
        and plithi[FTANETAI] + plithi[EXAIREITAI] == len(exetasi.katastaseis)
        and not anelegkta,
        "parametroi": asdict(par),
    }


def keimeno_synopsis(s: dict[str, Any] | None) -> list[str]:
    """Οι γραμμές της αναφοράς πριν από τον πίνακα ευρημάτων. «Όλα φτάνονται» μόνο όταν ελέγχθηκαν όλα."""
    if s is None:
        return ["Η πρόσβαση δεν ελέγχθηκε."]
    if s["ola_ftanontai"]:
        g = ["Όλα φτάνονται: κάθε χώρος έχει πόρτα ή ανοιχτό πέρασμα και φτάνεται από την είσοδο."]
    elif not s["akinita"]:
        g = ["Κανένας χώρος δεν ανήκει σε ακίνητο: η πρόσβαση δεν ελέγχθηκε."]
    else:
        g = []
    g += ["", grammi_synopsis(s)]
    if s["anelegkta"]:
        g += ["", "Έμειναν εκτός ελέγχου:", "", *[f"- {x}" for x in s["anelegkta"]]]
    return g if g[0] else g[1:]


def grammi_synopsis(s: dict[str, Any]) -> str:
    """Μία γραμμή, ίδια στην αναφορά και στο τερματικό: κατάσταση χώρων, όσα έμειναν εκτός, ευρήματα."""
    xoroi = " · ".join(f"{k} {v}" for k, v in s["katastaseis"].items())
    eyrimata = " · ".join(f"{k} {v}" for k, v in s["ana_vathmo"].items())
    return f"Χώροι: {xoroi}. Εκτός ελέγχου: {len(s['anelegkta'])}. Ευρήματα: {eyrimata}."
