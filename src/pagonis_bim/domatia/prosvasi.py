"""Έλεγχος πρόσβασης δωματίων (ΠΡΟΣΒ-01, ADR-0004): κάθε χώρος έχει πόρτα ή ανοιχτό πέρασμα και φτάνεται από
την είσοδο του διαμερίσματος. Μόνο ανάγνωση: τίποτα δεν διορθώνεται, όλα γράφονται στην αναφορά.

Συνδέσεις ανά όροφο:
- `IfcDoor` που ακουμπά δύο ή περισσότερα δωμάτια (απόσταση < `GEITONIA`) τα συνδέει·
- γραμμή διαχωρισμού (`IfcVirtualElement` BOUNDARY) με δύο δωμάτια = ανοιχτό πέρασμα·
- **είσοδος** διαμερίσματος = πόρτα που ακουμπά δωμάτιο του ακινήτου και κανένα άλλο, ή δωμάτιο άλλου ακινήτου /
  κοινόχρηστο.

Βαθμοί:
- ΣΥΓΚΡΟΥΣΗ: υπνοδωμάτιο ή υγρός χώρος χωρίς καμία πρόσβαση, ή που δεν φτάνεται από την είσοδο·
- ΠΡΟΣΟΧΗ: άλλος χώρος χωρίς πρόσβαση / που δεν φτάνεται· υπνοδωμάτιο με πόρτα κατευθείαν στο σαλόνι ενώ το
  διαμέρισμα έχει διάδρομο ή χωλ.

Φρεάτια και κοινόχρηστοι χώροι (χωρίς ακίνητο) δεν ελέγχονται. Η «φτάνεται από την είσοδο» ελέγχεται μόνο για
ακίνητο σε έναν όροφο με είσοδο (μεζονέτα: η σκάλα δεν είναι πόρτα).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .onomata import GEITONIA, YGRA
from .perioxes import Domatio

SYGKROUSI = "ΣΥΓΚΡΟΥΣΗ"
PROSOXI = "ΠΡΟΣΟΧΗ"
YPNOS = ("ΥΠΝΟ", "ΔΩΜΑΤΙΟ")
SALONI = ("ΣΑΛΟΝΙ", "ΚΑΘΙΣΤΙΚΟ")
DIADROMOS = ("ΔΙΑΔΡΟΜ", "ΧΩΛ", "HALL")
FREATIO = "ΦΡΕΑΤ"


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


def _exei(d: Domatio, lekseis: tuple[str, ...]) -> bool:
    o = d.onoma.upper()
    return any(x in o for x in lekseis)


def _krisimo(d: Domatio) -> bool:
    """Υπνοδωμάτιο ή υγρός χώρος: χωρίς πρόσβαση = σύγκρουση."""
    return _exei(d, YPNOS) or _exei(d, YGRA)


def elegxe(
    domatia: list[Domatio], portes: dict[str, list[Any]], grammes: list[Any] | None = None
) -> list[EyrimaProsvasis]:
    """Ευρήματα πρόσβασης για όλα τα δωμάτια. `portes`: όροφος → περιβλήματα κάτοψης `IfcDoor`·
    `grammes`: γραμμές διαχωρισμού με `.orofos` και `.domatia`."""
    akmes: dict[int, set[int]] = {id(d): set() for d in domatia}
    porta_akmes: dict[int, set[int]] = {id(d): set() for d in domatia}
    eisodoi: set[int] = set()
    for orofos, gs in portes.items():
        orofou = [d for d in domatia if d.orofos == orofos]
        for g in gs:
            ds = [d for d in orofou if d.poly.distance(g) < GEITONIA]
            for d in ds:
                alla = [x for x in ds if x is not d]
                for x in alla:
                    akmes[id(d)].add(id(x))
                    porta_akmes[id(d)].add(id(x))
                if d.akinito is not None and all(x.akinito != d.akinito for x in alla):
                    eisodoi.add(id(d))
    for gr in grammes or []:
        ds = [d for d in gr.domatia if id(d) in akmes]
        for d in ds:
            akmes[id(d)].update(id(x) for x in ds if x is not d)

    kata_id = {id(d): d for d in domatia}
    ana_akinito: dict[str, list[Domatio]] = {}
    for d in domatia:
        if d.akinito is not None:
            ana_akinito.setdefault(d.akinito, []).append(d)

    res: list[EyrimaProsvasis] = []

    def ev(d: Domatio, vathmos: str, aitia: str) -> None:
        res.append(EyrimaProsvasis(d.orofos, d.akinito or "", d.arithmos, d.onoma, vathmos, aitia))

    for akinito, ds in sorted(ana_akinito.items()):
        elegxomena = [d for d in ds if not _exei(d, (FREATIO,))]
        ena_orofos = len({d.orofos for d in ds}) == 1
        arxes = [d for d in ds if id(d) in eisodoi]
        ftanei: set[int] = set()
        if ena_orofos and arxes:
            stoiva = [id(d) for d in arxes]
            while stoiva:
                i = stoiva.pop()
                if i in ftanei:
                    continue
                ftanei.add(i)
                stoiva += [j for j in akmes[i] if kata_id[j].akinito == akinito and j not in ftanei]
        exei_diadromo = any(_exei(d, DIADROMOS) for d in ds)
        for d in elegxomena:
            vathmos = SYGKROUSI if _krisimo(d) else PROSOXI
            if not akmes[id(d)] and id(d) not in eisodoi:
                ev(d, vathmos, "καμία πόρτα και κανένα ανοιχτό πέρασμα")
                continue
            if ena_orofos and arxes and id(d) not in ftanei:
                ev(d, vathmos, "δεν φτάνεται από την είσοδο του διαμερίσματος")
            if exei_diadromo and _exei(d, YPNOS) and any(_exei(kata_id[j], SALONI) for j in porta_akmes[id(d)]):
                ev(d, PROSOXI, "υπνοδωμάτιο με πόρτα κατευθείαν στο σαλόνι, ενώ υπάρχει διάδρομος / χωλ")
    return res
