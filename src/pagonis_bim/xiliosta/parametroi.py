"""Οι συντελεστές του υπολογισμού: κάθε τιμή είναι παράμετρος με προεπιλογή και πηγή (ΠΑΡ-01, ADR-0011).

Κανένας αριθμός της μεθόδου δεν γράφεται αλλού στον κώδικα. Αλλαγή τιμής γίνεται από το `parametroi` της εισόδου,
πάντα μαζί με την πηγή της. Οι τιμές της ΠΟΛ.1149 είναι θεσμοθετημένες για φόρο, όχι για χιλιοστά.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Any

POL_1149 = (
    "ΠΟΛ.1149/1994 (ΦΕΚ Β 549), όπως ισχύει με την ΥΑ 138311/2024 (ΦΕΚ Β 6326), κωδικοποίηση Υπουργείου Οικονομικών "
    "10/2025· θεσμοθετημένο για φόρο, εδώ κατ' αναλογία"
)
EGKYKLIOS_IT = "Ιταλία, εγκύκλιος 12480/26.3.1966· εύλογη αφετηρία, όχι ελληνικός κανόνας"
FEK_ANELKYSTIRA = (
    "Κανονισμός ΟΕΚ άρθρο 4 παρ. Δ΄, όπως προστέθηκε με την απόφαση 29089/1977 (ΦΕΚ Β 1296/1977)· "
    "αφορά οικισμούς ΟΕΚ, εδώ ως πρότυπο"
)
XORIS_PIGI = "χωρίς πηγή"

KATO_APO_ISOGEIO = "-1"  # κλειδί για κάθε υπόγειο
OROFOI = (KATO_APO_ISOGEIO, "0", "1", "2", "3", "4", "5", "6")  # το τελευταίο κλειδί ισχύει και για κάθε ψηλότερο
DEKADIKA = (0, 1, 2)
PROSOPSEIS = ("enas_dromos", "dyo_dromoi_i_plateia", "dromos_eos_6m", "mono_akalyptos")


@dataclass(frozen=True)
class Parametros:
    timi: Any
    pigi: str
    perigrafi: str
    elegxos: Callable[[Any], str | None]
    allaxe: bool = False  # αληθές όταν η τιμή ήρθε από την είσοδο


def klasma(x: Any) -> Fraction:
    """Ακριβές κλάσμα από τη δεκαδική γραφή του αριθμού (0.15 → 3/20, όχι η δυαδική προσέγγιση)."""
    return x if isinstance(x, Fraction) else Fraction(str(x))


def _arithmos(x: Any) -> bool:
    return isinstance(x, (int, float, Decimal)) and not isinstance(x, bool)


def _mi_arnitikos(x: Any) -> str | None:
    return None if _arithmos(x) and x >= 0 else "θέλει αριθμό ≥ 0"


def _thetikos(x: Any) -> str | None:
    return None if _arithmos(x) and x > 0 else "θέλει αριθμό > 0"


def _akeraios(x: Any) -> str | None:
    return None if isinstance(x, int) and not isinstance(x, bool) and x >= 1 else "θέλει ακέραιο ≥ 1"


def _dekadika(x: Any) -> str | None:
    return None if isinstance(x, int) and not isinstance(x, bool) and x in DEKADIKA else "επιτρέπεται μόνο: 0, 1, 2"


def _pinakas(kleidia: tuple[str, ...]) -> Callable[[Any], str | None]:
    def elegxos(x: Any) -> str | None:
        if not isinstance(x, dict) or set(x) != set(kleidia) or any(_thetikos(v) for v in x.values()):
            return f"θέλει πίνακα με ακριβώς τα κλειδιά {', '.join(kleidia)} και αριθμούς > 0"
        return None

    return elegxos


def _klimaka_orofou(x: Any) -> str | None:
    if not isinstance(x, dict) or not x:
        return "θέλει πίνακα: κατώτερος ΣΕ → όροφος → συντελεστής"
    try:
        oria = [klasma(k) for k in x]
    except ValueError:
        return "τα κλειδιά του πρώτου επιπέδου είναι αριθμοί (κατώτερος ΣΕ)"
    if min(oria) != 0 or len(set(oria)) != len(oria):
        return "τα κλειδιά του πρώτου επιπέδου ξεκινούν από 0 και δεν επαναλαμβάνονται"
    return next((lathos for v in x.values() if (lathos := _pinakas(OROFOI)(v))), None)


def _epilogi(*times: str) -> Callable[[Any], str | None]:
    return lambda x: None if x in times else f"επιτρέπεται μόνο: {', '.join(times)}"


def _orofoi(*times: str) -> dict[str, Decimal]:
    return {o: Decimal(t) for o, t in zip(OROFOI, times, strict=True)}


PROEPILOGES: dict[str, Parametros] = {
    "n": Parametros(1000, "πρακτική· απόφαση γραφείου 28/12/2026", "σύνολο μεριδίων κάθε πίνακα", _akeraios),
    "dekadika": Parametros(
        2,
        "πρόταση, προς έλεγχο από συμβολαιογράφο",
        "δεκαδικά ψηφία κάθε μεριδίου: 0, 1 ή 2· το άθροισμα μένει ακριβώς n",
        _dekadika,
    ),
    "k_orofou": Parametros(
        {
            "0": _orofoi("0.60", "0.90", "1.00", "1.05", "1.10", "1.15", "1.20", "1.25"),
            "1.5": _orofoi("0.60", "1.20", "1.10", "1.05", "1.10", "1.15", "1.20", "1.25"),
            "3": _orofoi("0.60", "1.25", "1.15", "1.10", "1.10", "1.15", "1.20", "1.25"),
            "5": _orofoi("0.60", "1.30", "1.20", "1.15", "1.15", "1.15", "1.20", "1.25"),
        },
        f"{POL_1149}, άρθρο 3 παρ. 4",
        "συντελεστής ορόφου: ΣΕ από το κλειδί και πάνω → όροφος (−1 = κάθε υπόγειο, 6 = 6ος και πάνω)",
        _klimaka_orofou,
    ),
    "k_prosopsis": Parametros(
        dict(zip(PROSOPSEIS, map(Decimal, ("1.00", "1.05", "0.80", "0.80")), strict=True)),
        f"{POL_1149}, άρθρο 3 παρ. 3",
        "συντελεστής πρόσοψης",
        _pinakas(PROSOPSEIS),
    ),
    "k_megethous": Parametros(
        Decimal("1.00"), f"{XORIS_PIGI}· ανενεργός, γιατί η κλίμακα της ΠΟΛ.1149 κάνει άλματα", "μέγεθος", _thetikos
    ),
    "k_poiotitas": Parametros(Decimal("1.00"), f"{XORIS_PIGI}· ανενεργός", "προσανατολισμός, θέα, φωτισμός", _thetikos),
    "k_hmiypaithriou": Parametros(Decimal("0.30"), EGKYKLIOS_IT, "ημιυπαίθριος προς κλειστό χώρο", _mi_arnitikos),
    "k_exosti": Parametros(Decimal("0.25"), EGKYKLIOS_IT, "ανοιχτός εξώστης προς κλειστό χώρο", _mi_arnitikos),
    "k_apothikis_esoteriki": Parametros(
        Decimal("0.15"),
        f"{POL_1149}, άρθρο 6 παρ. 4 ε΄",
        "αποθήκη υπογείου με είσοδο μόνο από μέσα (κοινόχρηστο κλιμακοστάσιο, κατοικία ισογείου)",
        _thetikos,
    ),
    "k_apothikis_akalyptos_epi_se": Parametros(
        Decimal("0.20"),
        f"{POL_1149}, άρθρο 6 παρ. 4 γ΄",
        "αποθήκη υπογείου με πρόσβαση από ακάλυπτο· πολλαπλασιάζεται με τον ΣΕ",
        _thetikos,
    ),
    "k_apothikis_dromos_epi_se": Parametros(
        Decimal("0.25"),
        f"{POL_1149}, άρθρο 6 παρ. 4 β΄",
        "αποθήκη υπογείου με πρόσβαση από δρόμο· πολλαπλασιάζεται με τον ΣΕ",
        _thetikos,
    ),
    "apothikes_xiliosta": Parametros(
        "xorista",
        "απόφαση γραφείου 27/12/2026· να ελεγχθεί από συμβολαιογράφο",
        "xorista: κάθε αποθήκη δική της γραμμή, δεμένη με την κατοικία· mazi: η αξία της μέσα στην κατοικία",
        _epilogi("xorista", "mazi"),
    ),
    "s_min": Parametros(
        Decimal("6.0"),
        f"{XORIS_PIGI} (ελληνικός κανόνας δεν βρέθηκε)· απόφαση γραφείου 27/12/2026",
        "ελάχιστος στόχος εμβαδού αποθήκης στη διανομή, τ.μ.",
        _mi_arnitikos,
    ),
    "k_thesis_pyloti": Parametros(
        Decimal("0.15"), f"{POL_1149}, άρθρο 7 παρ. 4 γ΄", "θέση στάθμευσης σε πυλωτή", _mi_arnitikos
    ),
    "k_thesis_akalyptos": Parametros(
        Decimal("0.10"), f"{POL_1149}, άρθρο 7 παρ. 4 β΄", "θέση στάθμευσης σε ακάλυπτο", _mi_arnitikos
    ),
    "thesi_metra": Parametros(
        "auto",
        f"{XORIS_PIGI}· πρόταση μεθόδου",
        "auto: οι θέσεις μετρούν στην αξία εκτός αν όλες οι κατοικίες έχουν ισοδύναμες· panta· pote",
        _epilogi("auto", "panta", "pote"),
    ),
    "anochi_mikto_katharo": Parametros(
        Decimal("0.01"),
        f"{XORIS_PIGI}· όση η στρογγυλοποίηση των εμβαδών",
        "IFC: πόσα τ.μ. πρέπει να ξεπερνά το μικτό ενός χώρου το καθαρό του, για να μη θεωρηθούν ίσα",
        _mi_arnitikos,
    ),
    "k_anelkystira_isogeio": Parametros(
        Decimal("0.30"), f"{FEK_ANELKYSTIRA}· 0 αν το δώμα δεν είναι βατό", "ανελκυστήρας, ισόγειο", _mi_arnitikos
    ),
    "k_anelkystira_protos": Parametros(Decimal("1.00"), FEK_ANELKYSTIRA, "ανελκυστήρας, 1ος όροφος", _thetikos),
    "k_anelkystira_vima": Parametros(
        Decimal("0.10"), FEK_ANELKYSTIRA, "ανελκυστήρας, προσαύξηση ανά όροφο πάνω από τον 1ο", _mi_arnitikos
    ),
}


def rythmiseis(allages: Mapping[str, Mapping[str, Any]]) -> dict[str, Parametros]:
    """Οι προεπιλογές με τις αλλαγές της εισόδου. ValueError για άγνωστο όνομα, κακή τιμή ή αλλαγή χωρίς πηγή."""
    lathi = []
    ap = dict(PROEPILOGES)
    for onoma, allagi in allages.items():
        if onoma not in ap:
            lathi.append(f"άγνωστη παράμετρος «{onoma}»")
            continue
        p = ap[onoma]
        pigi = str(allagi.get("pigi") or "").strip()
        if not pigi:
            lathi.append(f"παράμετρος «{onoma}»: λείπει η πηγή (γράψε έστω «{XORIS_PIGI}»)")
        provlima = p.elegxos(allagi.get("timi"))
        if provlima:
            lathi.append(f"παράμετρος «{onoma}»: {provlima}")
        ap[onoma] = Parametros(allagi.get("timi"), pigi, p.perigrafi, p.elegxos, allaxe=True)
    if lathi:
        raise ValueError("; ".join(lathi))
    return ap
