"""Έλεγχος πρόσβασης δωματίων (ΠΡΟΣΒ-01, ADR-0008): κάθε χώρος έχει πόρτα ή ανοιχτό πέρασμα και φτάνεται από
την είσοδο του διαμερίσματος. Μόνο ανάγνωση: τίποτα δεν διορθώνεται, όλα γράφονται στην αναφορά.

Συνδέσεις ανά όροφο: `perasmata.perasmata` (πόρτες, ανοίγματα χωρίς κούφωμα, γραμμές διαχωρισμού).
**Είσοδος** = πέρασμα προς κοινόχρηστο χώρο ή κλιμακοστάσιο. Πόρτα προς τα έξω, προς εξώστη / ημιυπαίθριο ή προς άλλο
ακίνητο δεν είναι είσοδος, και διαδρομή μέσα από εξώστη / ημιυπαίθριο δεν είναι πρόσβαση.

**Κάθε χώρος παίρνει ακριβώς μία κατάσταση** (`Katastasi`) και η φράση «Όλα φτάνονται» βγαίνει μόνο από αυτές:
- φτάνεται: υπάρχει διαδρομή από επιβεβαιωμένη είσοδο (προς κοινόχρηστο με ετικέτα σχεδίου)·
- δεν φτάνεται: εύρημα ΣΥΓΚΡΟΥΣΗ για υπνοδωμάτιο ή υγρό χώρο, ΠΡΟΣΟΧΗ για άλλον·
- δεν ελέγχθηκε, με αιτία: ενιαίος χώρος με ετικέτες που θέλουν τοίχο ανάμεσα (`_synenomenos`), άγνωστη ή αμφίβολη
  είσοδος, ακίνητο σε πολλούς ορόφους (η σκάλα δεν είναι γνωστή σύνδεση), ασαφής πόρτα, χώρος εκτός ακινήτου,
  «Φρεάτιο» μόνο από πρόταση·
- εξαιρείται, **μόνο με ετικέτα σχεδίου** που ανήκει ολόκληρη στον ρόλο (`lekseis.exei_rolo`): φρεάτιο, κοινόχρηστος,
  εξώστης εκτός ακινήτου.

Γραμμή τοίχου της κάτοψης που λείπει από το IFC δεν είναι πέρασμα: γράφεται ΔΕΝ ΕΛΕΓΧΘΗΚΕ και κόβει τον τίτλο, είτε
έκλεισε χώρο είτε όχι (`toixoi_katopsis`).

Ευρήματα που δεν αλλάζουν την κατάσταση: η μόνη διαδρομή περνά μέσα από άλλο δωμάτιο (ΠΡΟΣΟΧΗ),
υπνοδωμάτιο με πόρτα κατευθείαν στο σαλόνι ενώ υπάρχει διάδρομος (ΠΡΟΣΟΧΗ),
άνοιγμα χωρίς πόρτα στο μοντέλο (ΣΗΜΕΙΩΣΗ· μετρά ως πέρασμα), χώρος χωρίς ετικέτα που φτάνεται (ΣΗΜΕΙΩΣΗ).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from typing import Any

from .katigoria import einai_exoterikos
from .lekseis import EXOTERIKOS, FREATIO, KOINOXRISTOS, YGRA, YPNOS, Rolos, exei, exei_rolo, thelei_toixo
from .perasmata import DXF_TOIXOS, GRAMMI, PORTA, PROEPILOGI, ParametroiPerasmaton, perasmata
from .perioxes import ELAX_DOMATIO, Domatio
from .toixoi_katopsis import ToixosXorisIfc, Ypoloipa

SYGKROUSI = "ΣΥΓΚΡΟΥΣΗ"
PROSOXI = "ΠΡΟΣΟΧΗ"
XORIS_ELEGXO = "ΔΕΝ ΕΛΕΓΧΘΗΚΕ"
SIMEIOSI = "ΣΗΜΕΙΩΣΗ"
SALONI = ("ΣΑΛΟΝΙ", "ΚΑΘΙΣΤΙΚΟ")
DIADROMOS = ("ΔΙΑΔΡΟΜ", "ΧΩΛ", "ΧΟΛ$", "HALL")
KOUZINA = ("ΚΟΥΖΙΝΑ",)
LOUTRO = ("ΛΟΥΤΡΟ", "ΜΠΑΝΙΟ", "ΝΤΟΥΣ")  # όχι σκέτο WC
SKALA = ("ΚΛΙΜΑΚ", "ΣΚΑΛ")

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


def _oxi_diadromi(d: Domatio, lekseis: tuple[str, ...]) -> bool:
    """«Δεν περνάς από μέσα» (`ParametroiPerasmaton.oxi_diadromi`). Ενιαίος χώρος με σαλόνι ή κουζίνα («ΣΑΛΟΝΙ /
    ΔΩΜΑΤΙΟ») είναι χώρος διημέρευσης: από εκεί περνάς, εκτός αν έχει μέσα και υγρό χώρο."""
    diimereysi = tuple(x for x in (*SALONI, *KOUZINA) if x not in lekseis)
    return exei(d.onoma, lekseis) and (exei(d.onoma, YGRA) or not exei(d.onoma, diimereysi))


def _rolos(d: Domatio, rolos: Rolos) -> bool:
    """Κάθε ετικέτα σχεδίου του χώρου ανήκει ολόκληρη στον ρόλο. Μια πρόταση ονόματος δεν μετρά."""
    return bool(d.etiketes) and all(exei_rolo(e, rolos) for e in d.etiketes)


def _koino(d: Domatio) -> bool:
    """Κοινόχρηστος χώρος ή κλιμακοστάσιο με ετικέτα σχεδίου, εκτός ακινήτου (η σκάλα ενός ακινήτου είναι δική του)."""
    return d.akinito is None and _rolos(d, KOINOXRISTOS) and not _synenomenos(d)


def _synenomenos(d: Domatio) -> bool:
    """Δύο ή περισσότερες ετικέτες σε έναν χώρο του μοντέλου, και μία από αυτές θέλει τοίχο γύρω της: μάλλον λείπει
    τοίχος από το IFC. Καταγεγραμμένη απόφαση του μελετητή («ΚΟΥΖΙΝΑ – ΣΑΛΟΝΙ») υπερισχύει."""
    return (
        len(d.etiketes) > 1
        and not d.onoma_apofasis
        and not _rolos(d, FREATIO)
        and thelei_toixo(d.etiketes, d.akinito is None)
    )


def _kratise_mia(d: Domatio) -> str:
    """Ο χώρος με τις ετικέτες του και τι κάνει ο μελετητής αν δεν λείπει τοίχος."""
    etiketes = ", ".join(f"«{e}»" for e in d.etiketes)
    ti = "μάλλον λείπει τοίχος· αν είναι ένας χώρος, κράτα μία ετικέτα στην κάτοψη"
    return f"{d.arithmos} με ετικέτες {etiketes}: {ti}"


def _mikto_exo(d: Domatio) -> bool:
    """Η ετικέτα αναφέρει και εξώστη και κάτι άλλο: ο χώρος ελέγχεται, αλλά διαδρομή από μέσα του είναι αμφίβολη."""
    return einai_exoterikos(d.onoma) and not _rolos(d, EXOTERIKOS)


def _eksaireitai(d: Domatio) -> str | None:
    """Η αιτία εξαίρεσης από τον έλεγχο, μόνο από ετικέτα σχεδίου."""
    if _rolos(d, FREATIO):
        return "φρεάτιο (ετικέτα σχεδίου)"
    if _koino(d):
        return "κοινόχρηστος χώρος (ετικέτα σχεδίου)"
    if d.akinito is None and _rolos(d, EXOTERIKOS):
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
    sterea: dict[str, Any] | None = None,
    toixoi_katopsis: dict[str, Any] | None = None,
    xoris_ifc: dict[str, list[ToixosXorisIfc]] | None = None,
    par: ParametroiPerasmaton = PROEPILOGI,
) -> Exetasi:
    """Κατάσταση κάθε χώρου και ευρήματα πρόσβασης. `portes`: όροφος → περιβλήματα κάτοψης `IfcDoor`· `grammes`: γραμμές
    διαχωρισμού (`.orofos`, `.domatia`, `.geom`)· `anoigmata`: όροφος → γέφυρες των κενών χωρίς κούφωμα·
    `xamila`: όροφος → στερεά κοντά στο δάπεδο (ποδιές)· `sterea`: όροφος → στερεά στην τομή·
    `toixoi_katopsis`: όροφος → γραμμές τοίχου της κάτοψης DXF· `xoris_ifc`: όροφος → όσες από αυτές δεν έχουν
    αντίστοιχο στο IFC (`ixnos_toixon`)."""
    kata_id = {id(d): d for d in domatia}
    seira = {id(d): n for n, d in enumerate(domatia)}
    akmes: dict[int, set[int]] = {i: set() for i in kata_id}
    ektos_grammis: dict[int, set[int]] = {i: set() for i in kata_id}  # πόρτες και ανοίγματα, όχι ενιαίοι χώροι
    eisodoi: set[int] = set()  # χώροι που ανοίγουν σε κοινόχρηστο με ετικέτα
    amfivoles: set[int] = set()  # χώροι που ανοίγουν σε χώρο χωρίς ετικέτα εκτός ακινήτου
    me_porta: set[int] = set()
    asafi: set[int] = set()
    simeioseis: dict[tuple[int, int], None] = {}
    toixoi_dxf: dict[tuple[int, int], str] = {}  # ζευγάρι χώρων → στρώση γραμμής που δεν αποδεικνύει πέρασμα
    grammes = list(grammes or [])
    for orofos in dict.fromkeys(d.orofos for d in domatia):
        orofou = [d for d in domatia if d.orofos == orofos]
        for p in perasmata(
            orofou,
            portes.get(orofos, []),
            (anoigmata or {}).get(orofos, []),
            [g for g in grammes if g.orofos == orofos],
            xamila=(xamila or {}).get(orofos),
            sterea=(sterea or {}).get(orofos),
            toixoi_dxf=(toixoi_katopsis or {}).get(orofos),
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
            # μία γραμμή ανά ζευγάρι χώρων, στον πρώτο του πίνακα που ανήκει σε ακίνητο
            proto, deytero = sorted((a, b), key=lambda d: (d.akinito is None, seira[id(d)]))
            if p.eidos == DXF_TOIXOS:
                if proto.akinito is not None:
                    toixoi_dxf[id(proto), id(deytero)] = p.strosi
                continue
            for d, x in ((a, b), (b, a)):
                akmes[id(d)].add(id(x))
                if p.eidos != GRAMMI:
                    ektos_grammis[id(d)].add(id(x))
                if d.akinito is not None and _koino(x):
                    eisodoi.add(id(d))
                elif d.akinito is not None and x.akinito is None and (not x.etiketes or _synenomenos(x)):
                    amfivoles.add(id(d))
            if p.eidos != PORTA and proto.akinito is not None:
                simeioseis[id(proto), id(deytero)] = None

    eksaireseis = {id(d): _eksaireitai(d) for d in domatia}
    ana_akinito: dict[str, list[Domatio]] = {}
    for d in domatia:
        if d.akinito is not None:
            ana_akinito.setdefault(d.akinito, []).append(d)

    def odigei(d: Domatio) -> bool:
        """Περνά διαδρομή από μέσα του; Από εξώστη, ημιυπαίθριο ή φρεάτιο όχι."""
        return eksaireseis[id(d)] is None and not _rolos(d, EXOTERIKOS)

    def ftanomena(arxes: Iterable[int], stop: Callable[[Domatio], bool] | None = None) -> dict[int, int | None]:
        """Όσα φτάνονται μέσα στο ίδιο ακίνητο → ο προηγούμενος χώρος στη συντομότερη διαδρομή. Εξώστης /
        ημιυπαίθριος, και όποιος κάνει `stop`, φτάνεται αλλά δεν οδηγεί αλλού."""
        ap: dict[int, int | None] = {i: None for i in sorted(arxes, key=seira.__getitem__) if odigei(kata_id[i])}
        oura = deque(ap)
        while oura:
            i = oura.popleft()
            if not odigei(kata_id[i]) or (stop is not None and stop(kata_id[i])):
                continue
            for j in sorted(akmes[i], key=seira.__getitem__):
                if j not in ap and kata_id[j].akinito == kata_id[i].akinito:
                    ap[j] = i
                    oura.append(j)
        return ap

    def amfivolos(d: Domatio) -> bool:
        return _mikto_exo(d) or _synenomenos(d)

    ftanei = ftanomena(eisodoi, amfivolos)
    isos = ftanomena(eisodoi | amfivoles)
    # χωρίς να περάσεις από υπνοδωμάτιο ή υγρό χώρο (`par.oxi_diadromi`)
    kanonika = ftanomena(eisodoi, lambda d: amfivolos(d) or _oxi_diadromi(d, par.oxi_diadromi))

    def katastasi(d: Domatio) -> Katastasi:
        i = id(d)
        aitia = eksaireseis[i]
        if aitia is not None:
            if d.akinito is not None and all(eksaireseis[id(x)] is not None for x in ana_akinito[d.akinito]):
                return Katastasi(d, ANELEGKTOS, "το ακίνητο δεν έχει κανέναν χώρο εκτός από φρεάτια")
            return Katastasi(d, EXAIREITAI, aitia)
        if _synenomenos(d) and (d.akinito is None or i in ftanei):
            return Katastasi(d, ANELEGKTOS, f"ένας χώρος στο μοντέλο, {_kratise_mia(d)}")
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
        if not _rolos(d, EXOTERIKOS):
            geitones = [x for x in geitones if x.akinito == d.akinito and odigei(x)]
        if not geitones and i not in eisodoi | amfivoles:
            if i in asafi:
                return Katastasi(d, ANELEGKTOS, "πόρτα με ασαφείς πλευρές στο μοντέλο· δεν ελέγχθηκε η πρόσβαση")
            if polloi_orofoi and (exei(d.onoma, SKALA) or not _krisimo(d)):
                return mezoneta  # ίσως εδώ φτάνει η σκάλα
            if i not in me_porta and not akmes[i]:
                if not d.etiketes and exei_rolo(d.onoma, FREATIO):
                    return Katastasi(d, ANELEGKTOS, "«Φρεάτιο» μόνο από πρόταση, χωρίς ετικέτα σχεδίου και χωρίς πόρτα")
                return Katastasi(d, DEN_FTANETAI, "καμία πόρτα και κανένα ανοιχτό πέρασμα")
            if sum(1 for x in ds if odigei(x)) > 1:
                return Katastasi(
                    d, DEN_FTANETAI, "πόρτα μόνο προς τα έξω, εξώστη ή άλλο ακίνητο· καμία πρόσβαση από μέσα"
                )
        if i in isos:
            diples = {j: kata_id[j] for x in ds for j in (id(x), *akmes[id(x)]) if _synenomenos(kata_id[j])}
            poioi = "".join(f"· {_kratise_mia(diples[j])}" for j in sorted(diples, key=seira.__getitem__))
            return Katastasi(
                d,
                ANELEGKTOS,
                "φτάνεται μόνο μέσα από χώρο χωρίς ετικέτα εκτός ακινήτου, με μικτή ετικέτα εξώστη ή με ετικέτες που"
                f" θέλουν τοίχο ανάμεσα· να επιβεβαιωθεί{poioi}",
                True,
            )
        if ftanomena([i]).keys() & asafi:
            return Katastasi(
                d, ANELEGKTOS, "πόρτα με ασαφείς πλευρές στη διαδρομή· δεν ελέγχθηκε αν φτάνεται από την είσοδο"
            )
        if polloi_orofoi:
            return mezoneta
        if not any(id(x) in isos for x in ds):
            return Katastasi(
                d,
                ANELEGKTOS,
                "είσοδος άγνωστη (καμία πόρτα προς κοινόχρηστο ή κλιμακοστάσιο)· δεν ελέγχθηκε η διαδρομή",
                True,
            )
        return Katastasi(d, DEN_FTANETAI, "δεν φτάνεται από την είσοδο του διαμερίσματος")

    katastaseis = [katastasi(d) for d in domatia]

    def mesa_apo(d: Domatio) -> str | None:
        """Η διαδρομή, όταν ο μόνος δρόμος περνά από υπνοδωμάτιο ή υγρό χώρο. Το λουτρό ενός υπνοδωματίου (en suite)
        είναι κανονικό όταν το ακίνητο έχει και άλλο λουτρό με κανονική πρόσβαση."""
        i = id(d)
        if i not in ftanei or i in kanonika or not odigei(d):  # εξώστης ή φρεάτιο από υπνοδωμάτιο: κανονικό
            return None
        ypnodomatio = any(
            j in kanonika and exei(kata_id[j].onoma, YPNOS) and not exei(kata_id[j].onoma, YGRA) for j in akmes[i]
        )
        if exei(d.onoma, YGRA) and ypnodomatio:
            ds = ana_akinito[d.akinito or ""]
            if any(x is not d and id(x) in kanonika and exei(x.onoma, LOUTRO) for x in ds):
                return None
        diadromi, j = [d.onoma], ftanei[i]
        while j is not None:
            diadromi.append(kata_id[j].onoma)
            j = ftanei[j]
        return " → ".join(reversed(diadromi))

    diadromes = {id(d): x for d in domatia for x in [mesa_apo(d)] if x is not None}
    eyrimata = _eyrimata(katastaseis, ektos_grammis, simeioseis, toixoi_dxf, diadromes)
    grammena = {frozenset(z) for z in toixoi_dxf}
    for orofos, toixoi in (xoris_ifc or {}).items():
        orofou = [d for d in domatia if d.orofos == orofos]
        eyrimata += _toixoi_xoris_ifc(orofos, toixoi, orofou, grammena, par)
    return Exetasi(katastaseis, eyrimata)


def _toixoi_xoris_ifc(
    orofos: str,
    toixoi: Iterable[ToixosXorisIfc],
    orofou: list[Domatio],
    grammena: set[frozenset[int]],
    par: ParametroiPerasmaton,
) -> list[EyrimaProsvasis]:
    """Γραμμές τοίχου χωρίς στερεό στο IFC: ένα εύρημα για όσες (π.χ. οι δύο παρειές) έχουν δίπλα τους τους ίδιους
    χώρους, στον χώρο όπου πέφτουν. Ζευγάρι χώρων που είναι ήδη γραμμένο (`grammena`) δεν ξαναγράφεται."""
    omades: dict[frozenset[int], list[ToixosXorisIfc]] = {}
    konta = par.vathos + par.anoxi_toixou  # η μακρινή παρειά ενός τοίχου που στην κάτοψη είναι παχύτερος
    for t in toixoi:
        omades.setdefault(frozenset(id(d) for d in orofou if d.poly.distance(t.geom) < konta), []).append(t)
    ap = []
    for ids, ts in omades.items():
        if len(ids) == 2 and ids in grammena:
            continue
        mesa = {id(d): sum(d.poly.intersection(t.geom).length for t in ts) for d in orofou if id(d) in ids}
        dipla = sorted((d for d in orofou if id(d) in ids), key=lambda d: (-round(mesa[id(d)], 3), d.akinito is None))
        kentra = [(t.mikos, t.geom.centroid) for t in ts]
        pou = ", ".join(f"{m:.2f} m στο ({c.x:.2f}, {c.y:.2f})" for m, c in kentra)
        stroseis = ", ".join(dict.fromkeys(f"«{t.strosi}»" for t in ts if t.strosi))
        allou = f"· δίπλα και: {', '.join(f'«{d.onoma}»' for d in dipla[1:])}" if dipla[1:] else ""
        aitia = (
            f"γραμμή τοίχου {stroseis} της κάτοψης χωρίς τοίχο στο IFC, ή με πόρτα στη θέση του (στο ύψος της τομής):"
            f" {pou}{allou}· δεν ελέγχθηκε τι χωρίζει"
        )
        d = dipla[0] if dipla else None
        ap.append(
            EyrimaProsvasis(orofos, "", "", "", XORIS_ELEGXO, aitia)
            if d is None
            else EyrimaProsvasis(orofos, d.akinito or "", d.arithmos, d.onoma, XORIS_ELEGXO, aitia)
        )
    return ap


def _eyrimata(
    katastaseis: list[Katastasi],
    ektos_grammis: dict[int, set[int]],
    simeioseis: Iterable[tuple[int, int]],
    toixoi_dxf: dict[tuple[int, int], str],
    diadromes: dict[int, str],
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
        xoroi = ", ".join(f"{d.arithmos} {d.onoma}".strip() for d in ds)
        res.append(EyrimaProsvasis(orofoi, akinito, "", "", XORIS_ELEGXO, f"{aitia} (χώροι: {xoroi})"))
    me_diadromo = {d.akinito for d in kata_id.values() if d.akinito is not None and exei(d.onoma, DIADROMOS)}
    for k in katastaseis:
        d = k.domatio
        if k.katastasi == DEN_FTANETAI:
            ev(d, SYGKROUSI if _krisimo(d) else PROSOXI, k.aitia)
        elif k.katastasi == ANELEGKTOS and not k.akinitou:
            ev(d, XORIS_ELEGXO, k.aitia)
        elif id(d) in diadromes:
            ev(d, PROSOXI, f"η μόνη διαδρομή από την είσοδο περνά μέσα από άλλο δωμάτιο: {diadromes[id(d)]}")
        if k.katastasi == FTANETAI and not d.etiketes:
            ev(d, SIMEIOSI, "χώρος χωρίς ετικέτα σχεδίου· φτάνεται, αλλά το όνομα είναι πρόταση")
        sto_saloni = any(exei(kata_id[j].onoma, SALONI) for j in ektos_grammis[id(d)])
        if d.akinito in me_diadromo and exei(d.onoma, YPNOS) and sto_saloni:
            ev(d, PROSOXI, "υπνοδωμάτιο με πόρτα κατευθείαν στο σαλόνι, ενώ υπάρχει διάδρομος / χωλ")
    for (i, j), strosi in toixoi_dxf.items():
        grammi = f"γραμμή «{strosi}»" if strosi else "γραμμή"
        ev(
            kata_id[i],
            XORIS_ELEGXO,
            f"{grammi} της κάτοψης προς «{kata_id[j].onoma}» χωρίς τοίχο στο IFC· δεν μετρά ως πέρασμα",
        )
    for i, j in simeioseis:
        ev(kata_id[i], SIMEIOSI, f"άνοιγμα χωρίς πόρτα στο μοντέλο προς «{kata_id[j].onoma}»")
    return res


def simeiosi_mikron(orofos: str, plithos: int) -> EyrimaProsvasis:
    """Κλειστές περιοχές κάτω από το ελάχιστο εμβαδό δωματίου: δεν έγιναν χώροι, άρα δεν ελέγχθηκαν."""
    ti = "κλειστή περιοχή" if plithos == 1 else "κλειστές περιοχές"
    aitia = f"{plithos} {ti} κάτω από {ELAX_DOMATIO:.1f} m² (φρεάτιο, κενό ή πολύ μικρός χώρος)· δεν ελέγχθηκαν"
    return EyrimaProsvasis(orofos, "", "", "", SIMEIOSI, aitia)


def simeioseis_grammon(
    orofos: str, y: Ypoloipa, adiavastes: dict[str, int], par: ParametroiPerasmaton = PROEPILOGI
) -> list[EyrimaProsvasis]:
    """Γραμμές τοίχου της κάτοψης που δεν μπήκαν στον έλεγχο, και οντότητες που δεν διαβάστηκαν καθόλου."""
    ap = []
    if y.ektos or y.mikres:
        ap.append(
            f"γραμμές τοίχου της κάτοψης χωρίς αντίστοιχο στο IFC που δεν ελέγχθηκαν: {y.ektos} στον εξωτερικό τοίχο ή"
            f" έξω από το κτίριο, {y.mikres} κάτω από {par.elax_platos:.2f} m"
        )
    if adiavastes:
        eidi = ", ".join(f"{k} {n}" for k, n in adiavastes.items())
        ap.append(f"οντότητες τοίχου στην κάτοψη που δεν διαβάζονται: {eidi}· δεν ελέγχθηκαν")
    return [EyrimaProsvasis(orofos, "", "", "", SIMEIOSI, x) for x in ap]


def synopsi(
    exetasi: Exetasi, anelegkta: list[str], par: ParametroiPerasmaton = PROEPILOGI, *, adiavastes: int = 0
) -> dict[str, Any]:
    """Τι ελέγχθηκε. `anelegkta`: ό,τι δεν έγινε καν χώρος (ακίνητο χωρίς κάτοψη, ετικέτα χωρίς κλειστό χώρο).

    «Όλα φτάνονται» = κάθε χώρος φτάνεται ή εξαιρείται με ετικέτα σχεδίου, κανένα εύρημα δεν λέει «ΔΕΝ ΕΛΕΓΧΘΗΚΕ»,
    και δεν έμεινε τίποτα εκτός. Με `adiavastes` οντότητες τοίχου της κάτοψης που δεν διαβάστηκαν ισχύει μόνο το
    `osa_elegxthikan_ftanontai`: ο τίτλος γράφει το πλήθος τους."""
    ana_vathmo = {
        v: sum(1 for e in exetasi.eyrimata if e.vathmos == v) for v in (SYGKROUSI, PROSOXI, XORIS_ELEGXO, SIMEIOSI)
    }
    plithi = {k: sum(1 for x in exetasi.katastaseis if x.katastasi == k) for k in KATASTASEIS}
    ftanontai = (
        plithi[FTANETAI] > 0
        and plithi[FTANETAI] + plithi[EXAIREITAI] == len(exetasi.katastaseis)
        and not ana_vathmo[XORIS_ELEGXO]
        and not anelegkta
    )
    return {
        "akinita": len({k.domatio.akinito for k in exetasi.katastaseis if k.domatio.akinito is not None}),
        "katastaseis": plithi,
        "ana_vathmo": ana_vathmo,
        "anelegkta": anelegkta,
        "adiavastes_ontotites_toixou": adiavastes,
        "osa_elegxthikan_ftanontai": ftanontai,
        "ola_ftanontai": ftanontai and not adiavastes,
        "parametroi": asdict(par),
    }


def keimeno_synopsis(s: dict[str, Any] | None) -> list[str]:
    """Οι γραμμές της αναφοράς πριν από τον πίνακα ευρημάτων. «Όλα φτάνονται» μόνο όταν ελέγχθηκαν όλα."""
    if s is None:
        return ["Η πρόσβαση δεν ελέγχθηκε."]
    n, a = s["ana_vathmo"][PROSOXI], s["adiavastes_ontotites_toixou"]
    me = f", με {n} {'προσοχή' if n == 1 else 'προσοχές'}" if n else ""
    if s["osa_elegxthikan_ftanontai"] and a:
        ti = "οντότητα τοίχου της κάτοψης δεν διαβάστηκε" if a == 1 else "οντότητες τοίχου της κάτοψης δεν διαβάστηκαν"
        g = [f"Φτάνονται όσα ελέγχθηκαν{me}, αλλά {a} {ti}: εκεί μπορεί να λείπει τοίχος."]
    elif s["ola_ftanontai"]:
        g = [f"Όλα φτάνονται{me}: κάθε χώρος έχει πόρτα ή ανοιχτό πέρασμα και φτάνεται από την είσοδο."]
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
    a = s["adiavastes_ontotites_toixou"]
    adiavastes = f" Οντότητες τοίχου που δεν διαβάστηκαν: {a}." if a else ""
    return f"Χώροι: {xoroi}. Εκτός ελέγχου: {len(s['anelegkta'])}. Ευρήματα: {eyrimata}.{adiavastes}"
