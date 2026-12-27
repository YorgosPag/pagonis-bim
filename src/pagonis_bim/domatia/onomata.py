"""Πηγή ονόματος και αυτόματη **πρόταση** ονόματος για δωμάτια χωρίς ετικέτα (ΔΩΜ-02, #264).

Η πρόταση είναι μόνο πρόταση: γράφεται «πρόταση» στον πίνακα και στο IFC και την επιβεβαιώνει ο μελετητής.
Κανόνες (με σειρά), από εμβαδό, σχήμα, θέση, πόρτες και γειτονικά δωμάτια:

0. έως `FREATIO_MEGISTO` με πόρτες ή ανοίγματα προς ≥ 2 χώρους → «Χωλ» (ΠΡΟΣΒ-01: φρεάτιο δεν έχει πόρτες· η
   επανάληψη σε ορόφους δεν φτάνει). Οι κανόνες «Φρεάτιο» ισχύουν μόνο για χώρο χωρίς πόρτα και χωρίς άνοιγμα.
1. μικρό (< `FREATIO_MEGISTO`) και στην ίδια θέση σε ≥ 2 άλλους ορόφους → «Φρεάτιο»
2. στενόμακρο (πλάτος ≤ `DIADROMOS_PLATOS`, μήκος ≥ 3 × πλάτος) → «Διάδρομος»
3. μικρό (< `FREATIO_MEGISTO`) → «Φρεάτιο»
4. έως `WC_MEGISTO`, μέσα σε ακίνητο και δίπλα σε υπνοδωμάτιο / λουτρό → «WC», αλλιώς → «Αποθήκη»
5. εκτός ακινήτου (κοινόχρηστο) → «Κοινόχρηστος χώρος»
6. δίπλα σε ≥ 3 δωμάτια → «Χωλ»
7. αλλιώς → «Βοηθητικός χώρος»
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from shapely.geometry import Point

from .lekseis import EXOTERIKOS, YGRA, exei, exei_rolo, kleidi
from .perasmata import DXF_TOIXOS, PORTA, PROEPILOGI, ParametroiPerasmaton, perasmata
from .perioxes import Domatio

PIGI_ETIKETA = "ετικέτα DWG"
PIGI_PROTASI = "πρόταση"
PIGI_XORISTIKE = "διπλό→χωρίστηκε"
PIGI_ENIAIO = "διπλό→ενιαίο"
PIGI_ENIAIO_APOFASI = "διπλό→ενιαίο (απόφαση Γιώργου)"

# Αποφάσεις του μελετητή για δωμάτια με δύο ετικέτες χωρίς γραμμή στο DWG (ΔΩΜ-03).
# Κλειδί: το σύνολο των ετικετών (casefold) → (όνομα, «Έγκριση», αιτιολόγηση).
# 22/12/2026, «Ένα ενιαίο»: ΚΟΥΖΙΝΑ / ΣΑΛΟΝΙ = ένας χώρος ανοιχτής κάτοψης (όπως στη Revit / ArchiCAD), καμία γραμμή.
APOFASEIS_ENIAIA: dict[frozenset[str], tuple[str, str, str]] = {
    frozenset({"κουζινα", "σαλονι"}): (
        "ΚΟΥΖΙΝΑ – ΣΑΛΟΝΙ",
        "ΝΑΙ (22/12, ενιαίο)",
        "ανοιχτή κάτοψη, ένα δωμάτιο χωρίς γραμμή διαχωρισμού (απόφαση Γιώργου 22/12/2026)",
    ),
}

FREATIO_MEGISTO = 2.0  # m²
DIADROMOS_PLATOS = 1.6  # m
WC_MEGISTO = 4.5  # m²
GEITONIA = 0.35  # m· δύο δωμάτια είναι γειτονικά αν απέχουν λιγότερο από ένα πάχος τοίχου
ANOXI_EMVADOU = 0.35  # ±35 %: «ίδιο» δωμάτιο σε άλλο όροφο
# Γειτονικά δωμάτια που κάνουν ένα μικρό δωμάτιο πρόταση «WC» (ευρετικό ονοματοδοσίας, όχι υγρός χώρος).
GEITONES_WC = ("ΥΠΝΟ", "ΔΩΜΑΤΙΟ", *YGRA)


MERIDIO_DIPLOU = 0.5  # τουλάχιστον τόσο από το εμβαδό του δωματίου μέσα σε παλιό διπλό → «χωρίστηκε»


def pigi(d: Domatio, diplo_prin: dict[str, list[Any]]) -> str:
    """Η πηγή του ονόματος: ετικέτα, πρόταση, ή δωμάτιο με δύο ετικέτες που χωρίστηκε / έμεινε ενιαίο.

    `diplo_prin`: όροφος → περιγράμματα των δωματίων που χωρίς γραμμές διαχωρισμού είχαν δύο ή περισσότερες
    ετικέτες. Γεωμετρικά (όχι με το κείμενο της ετικέτας): ένα «ΣΑΛΟΝΙ» αλλού στον όροφο μένει «ετικέτα DWG»."""
    if not d.etiketes:
        return PIGI_PROTASI
    if len(d.etiketes) > 1:
        return PIGI_ENIAIO
    e = d.poly.area
    for p in diplo_prin.get(d.orofos, []):
        if e > 0 and d.poly.intersection(p).area >= MERIDIO_DIPLOU * e:
            return PIGI_XORISTIKE
    return PIGI_ETIKETA


def _geitones(d: Domatio, orofou: list[Domatio]) -> list[Domatio]:
    zoni = d.poly.buffer(GEITONIA)
    return [o for o in orofou if o is not d and o.poly.intersects(zoni)]


def _diastaseis(d: Domatio) -> tuple[float, float]:
    r = d.poly.minimum_rotated_rectangle
    c = list(r.exterior.coords) if r.geom_type == "Polygon" else [(0.0, 0.0)] * 3
    a = Point(c[0]).distance(Point(c[1]))
    b = Point(c[1]).distance(Point(c[2]))
    return min(a, b), max(a, b)


def _epanalamvanetai(d: Domatio, ola: list[Domatio]) -> int:
    """Σε πόσους άλλους ορόφους υπάρχει δωμάτιο παρόμοιου εμβαδού στην ίδια θέση."""
    s = d.poly.representative_point()
    orofoi = {
        o.orofos
        for o in ola
        if o.orofos != d.orofos and abs(o.emvado - d.emvado) <= ANOXI_EMVADOU * d.emvado and o.poly.covers(s)
    }
    return len(orofoi)


def syndese(
    domatia: list[Domatio],
    portes: list[Any],
    *,
    anoigmata: Iterable[Any] = (),
    grammes: Iterable[Any] = (),
    xamila: Any = None,
    sterea: Any = None,
    toixoi_dxf: Any = None,
    par: ParametroiPerasmaton = PROEPILOGI,
) -> None:
    """Πόσες πόρτες και ανοίγματα έχει κάθε δωμάτιο του ορόφου και σε πόσους άλλους χώρους οδηγούν (ΠΡΟΣΒ-01).

    Ποια πόρτα ανήκει σε ποιον χώρο το λέει το `perasmata`. Πόρτα προς τα έξω ή προς εξώστη / ημιυπαίθριο δεν οδηγεί
    σε χώρο: μια μπαλκονόπορτα δεν κάνει ένα δωμάτιο «Χωλ»."""
    ola = perasmata(domatia, portes, anoigmata, grammes, xamila=xamila, sterea=sterea, toixoi_dxf=toixoi_dxf, par=par)
    ola = [p for p in ola if p.eidos != DXF_TOIXOS]
    for d in domatia:
        mou = [p for p in ola if any(x is d for x in p.xoroi())]
        d.portes = sum(1 for p in mou if p.eidos == PORTA)
        d.anoigmata = len(mou) - d.portes
        d.syndeseis = len(
            {id(x) for p in mou if not p.asafes for x in p.xoroi() if x is not d and not exei_rolo(x.onoma, EXOTERIKOS)}
        )


def protasi(d: Domatio, ola: list[Domatio]) -> tuple[str, str]:
    """(όνομα, αιτιολόγηση) για δωμάτιο χωρίς ετικέτα."""
    orofou = [o for o in ola if o.orofos == d.orofos]
    platos, mikos = _diastaseis(d)
    e = d.emvado
    xoris_perasma = e < FREATIO_MEGISTO and not d.portes and not d.anoigmata
    if e <= FREATIO_MEGISTO and d.syndeseis >= 2:
        return "Χωλ", f"{e:.2f} m², {'πόρτες / ανοίγματα' if d.anoigmata else 'πόρτες'} προς {d.syndeseis} χώρους"
    if xoris_perasma and _epanalamvanetai(d, ola) >= 2:
        return "Φρεάτιο", f"{e:.2f} m², ίδια θέση σε {_epanalamvanetai(d, ola)} άλλους ορόφους"
    if platos <= DIADROMOS_PLATOS and mikos >= 3 * platos:
        return "Διάδρομος", f"στενόμακρο {platos:.2f} × {mikos:.2f} m"
    if xoris_perasma:
        return "Φρεάτιο", f"{e:.2f} m² (μικρό)"
    geit = _geitones(d, orofou)
    if e <= WC_MEGISTO:
        ygra = [g for g in geit if exei(g.onoma, GEITONES_WC) and g.etiketes]
        if ygra and d.akinito is not None:  # εκτός ακινήτου: φρέαρ ασανσέρ με πόρτα, όχι υγρός χώρος
            return "WC", f"{e:.2f} m², δίπλα σε {ygra[0].onoma}"
        return "Αποθήκη", f"{e:.2f} m²"
    if d.akinito is None:
        return "Κοινόχρηστος χώρος", "εκτός ακινήτου"
    if len(geit) >= 3:
        return "Χωλ", f"δίπλα σε {len(geit)} δωμάτια"
    return "Βοηθητικός χώρος", f"{e:.2f} m²"


def onomase(domatia: list[Domatio], diplo_prin: dict[str, list[Any]]) -> None:
    """Συμπληρώνει πηγή και (για όσα δεν έχουν ετικέτα) πρόταση ονόματος σε όλα τα δωμάτια."""
    for d in domatia:
        d.pigi = pigi(d, diplo_prin)
        if d.pigi == PIGI_PROTASI:
            d.protasi, d.aitiologia = protasi(d, domatia)
        elif d.pigi == PIGI_ENIAIO:
            apofasi = APOFASEIS_ENIAIA.get(frozenset(kleidi(e) for e in d.etiketes))
            if apofasi is not None and len(d.etiketes) == 2:
                d.pigi = PIGI_ENIAIO_APOFASI
                d.onoma_apofasis, d.egkrisi, d.aitiologia = apofasi
            else:
                d.aitiologia = "δύο ή περισσότερες ετικέτες χωρίς γραμμή στο DWG ανάμεσα· να επιβεβαιωθεί"
        elif d.pigi == PIGI_XORISTIKE:
            d.aitiologia = "χωρίστηκε με γραμμή διαχωρισμού από το DWG"
