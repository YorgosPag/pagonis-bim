"""Σύγκριση τόξων πορτών της κάτοψης DXF με τις `IfcDoor` του μοντέλου (ΠΡΟΣΒ-01, μέρος 1). Μόνο ανάγνωση.

Ευρήματα ανά πόρτα: **λείπει** (τόξο χωρίς IfcDoor), **περισσεύει** (IfcDoor χωρίς τόξο), **άλλη θέση** (τόξο κοντά
σε πόρτα χωρίς τόξο, αλλά έξω από το άνοιγμά της), **πλάτος**, **φορά**. Τίποτα δεν διορθώνεται: η εντολή μόνο
αναφέρει. Οι ανοχές είναι παράμετροι (`Anoxes`).

Πηγή σχεδίου: κάθε DXF που διαβάζεται γράφεται με όνομα, ημερομηνία και sha256· αν δεν είναι ένα από τα δηλωμένα
ως ισχύοντα (αρχείο τύπου `SHA256SUMS`, όπως το `sha256sum` του GNU coreutils), η εντολή σταματά με μήνυμα.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..symfiliosi import PROTYPO_DXF, vres_dxf
from .apografi import (
    STROSEIS_DXF,
    FylloDwg,
    KatopsiSymvolon,
    Koufoma,
    SymvoloDwg,
    Toxo,
    _fora_keimeno,
    _sha256,
    diavase_dxf,
    fyllo_apo_toxo,
    koufomata_orofon,
)

E_LEIPEI = "λείπει"
E_PERISSEYEI = "περισσεύει"
E_ALLI_THESI = "άλλη θέση"
E_PLATOS = "πλάτος"
E_FORA = "φορά"
E_AGNOSTI_FORA = "φορά άγνωστη στο μοντέλο"
E_EKTOS = "εκτός μοντέλου"
E_DEN_SYGKRITHIKE = "δεν συγκρίθηκε"
EIDI = (E_LEIPEI, E_PERISSEYEI, E_ALLI_THESI, E_PLATOS, E_FORA, E_AGNOSTI_FORA, E_EKTOS, E_DEN_SYGKRITHIKE)

# περιοχή σύγκρισης (xmin, ymin, xmax, ymax)· None = χωρίς όριο από αυτή την πλευρά
Perioxi = tuple[float | None, float | None, float | None, float | None]

ARXEIO_CSV = "portes_dxf.csv"
ARXEIO_MD = "portes_dxf.md"
ARXEIO_JSON = "portes_dxf.json"

STILES = (
    "όροφος",
    "εύρημα",
    "GlobalId",
    "Tag",
    "όνομα",
    "x",
    "y",
    "πλάτος_IFC",
    "πλάτος_DXF",
    "φορά_IFC",
    "φορά_DXF",
    "απόσταση",
    "λεπτομέρειες",
)


@dataclass(frozen=True)
class Anoxes:
    """Ανοχές της σύγκρισης (μέτρα). Όλες αλλάζουν από τη γραμμή εντολών."""

    platos: float = 0.03  # ίδιο πλάτος DXF ↔ IFC (ολικό ή καθαρό)
    perithorio: float = 0.12  # γύρω από το ορθογώνιο του ανοίγματος: το τόξο ανήκει στο άνοιγμα
    thesi: float = 0.60  # ως πόσο μακριά από πόρτα χωρίς τόξο μετρά ως «άλλη θέση» (αλλιώς «λείπει»)
    r_min: float = 0.25  # μικρότερη ακτίνα τόξου που μετρά ως φύλλο πόρτας
    r_max: float = 2.50  # μεγαλύτερη ακτίνα τόξου που μετρά ως φύλλο πόρτας
    perigramma: float = 1.0  # γύρω από το περίγραμμα των κουφωμάτων του ορόφου: προεπιλεγμένη περιοχή σύγκρισης


@dataclass(frozen=True)
class PigiDxf:
    orofos: str
    arxeio: str
    sha256: str
    imerominia: str  # ώρα τελευταίας αλλαγής του αρχείου (ISO 8601, UTC)


@dataclass
class Eyrima:
    orofos: str
    eidos: str
    x: float
    y: float
    gid: str = ""
    tag: str = ""
    onoma: str = ""
    platos_ifc: float | None = None
    platos_dxf: float | None = None
    fora_ifc: str = ""
    fora_dxf: str = ""
    apostasi: float | None = None
    leptomeries: str = ""

    def grammi(self) -> dict[str, Any]:
        def m(x: float | None) -> str:
            return "" if x is None else f"{x:.2f}"

        return {
            "όροφος": self.orofos,
            "εύρημα": self.eidos,
            "GlobalId": self.gid,
            "Tag": self.tag,
            "όνομα": self.onoma,
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "πλάτος_IFC": m(self.platos_ifc),
            "πλάτος_DXF": m(self.platos_dxf),
            "φορά_IFC": self.fora_ifc,
            "φορά_DXF": self.fora_dxf,
            "απόσταση": m(self.apostasi),
            "λεπτομέρειες": self.leptomeries,
        }


@dataclass
class Sygkrisi:
    ifc: str
    ifc_sha256: str
    pigies: list[PigiDxf]
    anoxes: Anoxes
    eyrimata: list[Eyrima] = field(default_factory=list)
    portes: int = 0
    toxa: int = 0
    stroseis: tuple[str, ...] = STROSEIS_DXF
    perioxi: Perioxi | None = None  # None = περίγραμμα του μοντέλου ανά όροφο

    def metrisi(self) -> dict[str, int]:
        c = Counter(e.eidos for e in self.eyrimata)
        return {k: c.get(k, 0) for k in EIDI}


# ---------------------------------------------------------------------------------------------------------------
# Ισχύουσα πηγή
# ---------------------------------------------------------------------------------------------------------------


def diavase_isxyon(arxeio: Path) -> dict[str, str]:
    """{όνομα αρχείου: sha256} από αρχείο τύπου `SHA256SUMS` (`<hex>  <όνομα>` ή `<hex> *<όνομα>`, # = σχόλιο)."""
    res: dict[str, str] = {}
    for i, g in enumerate(Path(arxeio).read_text(encoding="utf-8-sig").splitlines(), 1):
        g = g.strip()
        if not g or g.startswith("#"):
            continue
        m = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", g)
        if not m:
            raise ValueError(f"{Path(arxeio).name}, γραμμή {i}: αναμένεται «sha256  όνομα»")
        onoma = Path(m.group(2).strip()).name
        if onoma.casefold() in {k.casefold() for k in res}:
            raise ValueError(f"{Path(arxeio).name}: το {onoma} δηλώνεται δύο φορές")
        res[onoma] = m.group(1).lower()
    if not res:
        raise ValueError(f"{Path(arxeio).name}: κανένα δηλωμένο σχέδιο")
    return res


def elegxe_pigi(arxeia: dict[int, Path], isxyon: dict[str, str]) -> None:
    """Σταματά (ValueError) αν κάποιο DXF δεν είναι το δηλωμένο ισχύον ή αν λείπει δηλωμένο σχέδιο."""
    dilomena = {k.casefold(): (k, v) for k, v in isxyon.items()}
    sfalmata: list[str] = []
    vrethikan: set[str] = set()
    for p in arxeia.values():
        d = dilomena.get(p.name.casefold())
        if d is None:
            sfalmata.append(f"{p.name}: δεν είναι δηλωμένο ως ισχύον σχέδιο")
            continue
        vrethikan.add(p.name.casefold())
        h = _sha256(p)
        if h != d[1]:
            sfalmata.append(f"{p.name}: άλλο αρχείο από το ισχύον (sha256 {h[:12]}…, δηλωμένο {d[1][:12]}…)")
    for k, (onoma, _) in dilomena.items():
        if k not in vrethikan:
            sfalmata.append(f"{onoma}: δηλώνεται ως ισχύον αλλά δεν βρέθηκε στον φάκελο")
    if sfalmata:
        raise ValueError("η πηγή σχεδίων δεν είναι η ισχύουσα: " + "; ".join(sfalmata))


def pigi_dxf(orofos: str, p: Path) -> PigiDxf:
    t = datetime.fromtimestamp(p.stat().st_mtime, tz=UTC).replace(microsecond=0)
    return PigiDxf(orofos, p.name, _sha256(p), t.isoformat())


# ---------------------------------------------------------------------------------------------------------------
# Σύγκριση ενός ορόφου
# ---------------------------------------------------------------------------------------------------------------


def _mesa(t: Toxo, k: Koufoma, perithorio: float) -> float | None:
    """Βαθμός ταιριάσματος του κέντρου του τόξου (μεντεσές) με το άνοιγμα· None αν είναι έξω."""
    a, b = k.topiko(t.kentro)
    if abs(a) <= k.platos / 2 + perithorio and abs(b) <= k.vathos / 2 + perithorio:
        return abs(a) / max(k.platos, 1e-6) + abs(b)
    return None


def _apostasi(t: Toxo, k: Koufoma) -> float:
    """Απόσταση του μεντεσέ του τόξου από το ορθογώνιο του ανοίγματος."""
    a, b = k.topiko(t.kentro)
    return math.hypot(max(abs(a) - k.platos / 2, 0.0), max(abs(b) - k.vathos / 2, 0.0))


def _difyllo(a: Toxo, b: Toxo, anoxi: float) -> bool:
    """Δύο τόξα είναι τα φύλλα μιας δίφυλλης πόρτας αν οι μεντεσέδες απέχουν όσο τα δύο φύλλα μαζί."""
    d = math.hypot(a.kentro[0] - b.kentro[0], a.kentro[1] - b.kentro[1])
    return abs(d - (a.r + b.r)) <= anoxi


def _kentro_toxou(t: Toxo) -> tuple[float, float]:
    """Μέσο του κλειστού φύλλου (περίπου το κέντρο του ανοίγματος που ζητά το τόξο)."""
    xs = [p[0] for p in t.akra] + [t.kentro[0]]
    ys = [p[1] for p in t.akra] + [t.kentro[1]]
    return sum(xs) / 3, sum(ys) / 3


def _fora_ifc(k: Koufoma) -> list[int] | None:
    pleures = [f.pleura for f in k.energa]
    if not pleures or any(p is None for p in pleures):
        return None
    return sorted(int(p) for p in pleures if p is not None)


def perioxi_montelou(koufomata: list[Koufoma], perigramma: float) -> Perioxi | None:
    """Το ορθογώνιο των κουφωμάτων του ορόφου, μεγαλωμένο κατά `perigramma`· None αν ο όροφος δεν έχει κουφώματα."""
    if not koufomata:
        return None
    xs = [k.kentro[0] for k in koufomata]
    ys = [k.kentro[1] for k in koufomata]
    return (min(xs) - perigramma, min(ys) - perigramma, max(xs) + perigramma, max(ys) + perigramma)


def _mesa_se(p: tuple[float, float], pe: Perioxi | None) -> bool:
    if pe is None:
        return True
    x0, y0, x1, y1 = pe
    return (
        (x0 is None or p[0] >= x0)
        and (y0 is None or p[1] >= y0)
        and (x1 is None or p[0] <= x1)
        and (y1 is None or p[1] <= y1)
    )


def sygkrine_orofo(
    orofos: str,
    koufomata: list[Koufoma],
    ks: KatopsiSymvolon,
    anoxes: Anoxes | None = None,
    perioxi: Perioxi | None = None,
) -> list[Eyrima]:
    """Ευρήματα ενός ορόφου. Τα τόξα που πέφτουν σε παράθυρο αγνοούνται (δεν είναι πόρτες). Τόξα έξω από την
    περιοχή σύγκρισης (προεπιλογή: το περίγραμμα των κουφωμάτων του ορόφου με ανοχή) γράφονται «εκτός μοντέλου»,
    όχι «λείπει»· δεν σβήνονται σιωπηλά."""
    ax = anoxes or Anoxes()
    pe = perioxi if perioxi is not None else perioxi_montelou(koufomata, ax.perigramma)
    ektos: list[Eyrima] = []
    portes = [k for k in koufomata if k.klasi == "IfcDoor"]
    symvola = {k.gid: SymvoloDwg() for k in portes}
    eleuthera: list[Toxo] = []
    ana_porta: dict[str, list[tuple[float, Toxo, FylloDwg]]] = {k.gid: [] for k in portes}
    eidomena: set[tuple[float, ...]] = set()
    for t in ks.toxa:
        if not ax.r_min <= t.r <= ax.r_max:
            continue
        # το ίδιο τόξο σχεδιασμένο δύο φορές (π.χ. σε δύο στρώσεις) μετρά μία
        klidi = tuple(round(c, 2) for c in (t.kentro[0], t.kentro[1], t.r, *sorted((*t.akra[0][:2], *t.akra[1][:2]))))
        if klidi in eidomena:
            continue
        eidomena.add(klidi)
        if not _mesa_se(_kentro_toxou(t), pe):
            x, y = _kentro_toxou(t)
            ektos.append(Eyrima(orofos, E_EKTOS, x, y, platos_dxf=t.r, leptomeries="έξω από την περιοχή σύγκρισης"))
            continue
        kal = [(v, k) for k in koufomata if (v := _mesa(t, k, ax.perithorio)) is not None]
        if not kal:
            eleuthera.append(t)
            continue
        v, k = min(kal, key=lambda x: x[0])
        if k.klasi != "IfcDoor":
            continue
        f = fyllo_apo_toxo(t, k)
        if f is None:
            eleuthera.append(t)  # τόξο χωρίς αναγνώσιμη φορά ως προς αυτό το άνοιγμα
        else:
            ana_porta[k.gid].append((v, t, f))
    # Πολλά τόξα σε ένα άνοιγμα: δίφυλλη μόνο αν τα κλειστά φύλλα συναντιούνται (μεντεσέδες σε απόσταση r1 + r2).
    # Αλλιώς (π.χ. δύο γειτονικές μονόφυλλες) η πόρτα κρατά το καλύτερο τόξο και τα άλλα μένουν ελεύθερα.
    for gid, lista in ana_porta.items():
        lista.sort(key=lambda z: (z[0], z[1].kentro[0], z[1].kentro[1]))
        for _v, t, f in lista:
            krata = symvola[gid].fylla
            if not krata or (len(krata) == 1 and _difyllo(lista[0][1], t, ax.perithorio)):
                krata.append(f)
            else:
                eleuthera.append(t)

    res: list[Eyrima] = []
    xoris_toxo = {k.gid: k for k in portes if not symvola[k.gid].fylla}
    # «άλλη θέση»: το πλησιέστερο ζεύγος (τόξο, πόρτα χωρίς τόξο) πρώτα, μέσα στην ανοχή
    zevgi = sorted(
        ((_apostasi(t, k), i, k.gid) for i, t in enumerate(eleuthera) for k in xoris_toxo.values()),
        key=lambda z: (z[0], z[1], z[2]),
    )
    pairnei: dict[int, str] = {}
    for d, i, gid in zevgi:
        if d > ax.thesi:
            break
        if i in pairnei or gid in pairnei.values():
            continue
        pairnei[i] = gid
    for i, t in enumerate(eleuthera):
        x, y = _kentro_toxou(t)
        if i in pairnei:
            k = xoris_toxo[pairnei[i]]
            res.append(
                Eyrima(
                    orofos,
                    E_ALLI_THESI,
                    k.kentro[0],
                    k.kentro[1],
                    k.gid,
                    k.tag,
                    k.onoma,
                    platos_ifc=k.platos,
                    platos_dxf=t.r,
                    apostasi=_apostasi(t, k),
                    leptomeries=f"τόξο με μεντεσέ στο ({t.kentro[0]:.2f}, {t.kentro[1]:.2f})",
                )
            )
        else:
            res.append(
                Eyrima(
                    orofos,
                    E_LEIPEI,
                    x,
                    y,
                    platos_dxf=t.r,
                    leptomeries=f"τόξο R {t.r:.2f} με μεντεσέ στο ({t.kentro[0]:.2f}, {t.kentro[1]:.2f})",
                )
            )
    for gid, k in xoris_toxo.items():
        if gid in pairnei.values():
            continue
        res.append(
            Eyrima(
                orofos,
                E_PERISSEYEI,
                k.kentro[0],
                k.kentro[1],
                k.gid,
                k.tag,
                k.onoma,
                platos_ifc=k.platos,
                leptomeries="IfcDoor χωρίς τόξο στο DXF· δεν σβήνεται χωρίς απόφαση του ιδιοκτήτη",
            )
        )
    for k in portes:
        s = symvola[k.gid]
        if not s.fylla:
            continue
        s.fylla.sort(key=lambda f: f.u_menteses)
        dxf_p = s.platos
        fora_dxf = " / ".join(_fora_keimeno(k, f.pleura) for f in s.fylla)
        fora_m = _fora_ifc(k)
        fora_ifc = " / ".join(_fora_keimeno(k, p) for p in fora_m) if fora_m else ""

        def ev(
            eidos: str,
            leptomeries: str = "",
            k: Koufoma = k,
            dxf_p: float | None = dxf_p,
            fora_ifc: str = fora_ifc,
            fora_dxf: str = fora_dxf,
        ) -> Eyrima:
            return Eyrima(
                orofos,
                eidos,
                k.kentro[0],
                k.kentro[1],
                k.gid,
                k.tag,
                k.onoma,
                platos_ifc=k.platos,
                platos_dxf=dxf_p,
                fora_ifc=fora_ifc,
                fora_dxf=fora_dxf,
                leptomeries=leptomeries,
            )

        if dxf_p is not None and min(abs(dxf_p - k.platos), abs(dxf_p - k.katharo)) > ax.platos:
            res.append(ev(E_PLATOS, f"DXF {dxf_p:.2f} ↔ IFC {k.platos:.2f} (καθαρό {k.katharo:.2f})"))
        if fora_m is None:
            res.append(ev(E_AGNOSTI_FORA))
        elif fora_m != sorted(f.pleura for f in s.fylla):
            res.append(ev(E_FORA))
    res += ektos
    res.sort(key=lambda e: (EIDI.index(e.eidos), e.tag, e.gid, round(e.x, 2), round(e.y, 2)))
    return res


# ---------------------------------------------------------------------------------------------------------------
# Κύρια ροή
# ---------------------------------------------------------------------------------------------------------------


def _arithmos_orofou(onoma: str) -> int | None:
    """Ο αριθμός ορόφου που γίνεται αντιστοιχία με όνομα DXF, ή None (π.χ. «ΔΩΜΑ»)."""
    return int(onoma) if re.fullmatch(r"-?\d+", onoma.strip()) else None


def _logos_xoris_arithmo(onoma: str) -> str:
    if not onoma.strip():
        return "κουφώματα χωρίς όροφο IFC ή σε όροφο χωρίς όνομα: δεν αντιστοιχίζονται σε DXF"
    return f"το όνομα ορόφου IFC «{onoma}» δεν είναι αριθμός: δεν αντιστοιχίζεται σε DXF"


def _logos_dxf(arxeio: str, n: int, orofoi_ifc: list[str]) -> str:
    """Γιατί δεν συγκρίθηκε ένα DXF: λείπει ο όροφος από το IFC, ή υπάρχει χωρίς κουφώματα."""
    onoma = next((o for o in orofoi_ifc if _arithmos_orofou(o) == n), None)
    if onoma is None:
        return f"DXF «{arxeio}» χωρίς όροφο IFC {n}"
    return f"DXF «{arxeio}»: ο όροφος IFC «{onoma}» δεν έχει κουφώματα"


def sygkrine(
    ifc: Path,
    dxf_fakelos: Path,
    isxyon: Path,
    *,
    protypo: str = PROTYPO_DXF,
    anoxes: Anoxes | None = None,
    nimata: int | None = None,
    stroseis: tuple[str, ...] = STROSEIS_DXF,
    perioxi: Perioxi | None = None,
) -> Sygkrisi:
    """Όλοι οι όροφοι με DXF. Πρώτα ο έλεγχος της ισχύουσας πηγής: αν αποτύχει, δεν διαβάζεται τίποτα άλλο."""
    ax = anoxes or Anoxes()
    arxeia = vres_dxf(Path(dxf_fakelos), protypo)
    if not arxeia:
        raise ValueError(f"κανένα DXF με το πρότυπο {protypo} στο {dxf_fakelos}")
    elegxe_pigi(arxeia, diavase_isxyon(Path(isxyon)))
    a = koufomata_orofon(Path(ifc), lambda onoma: _arithmos_orofou(onoma) in arxeia, nimata=nimata)
    sy = Sygkrisi(str(Path(ifc).name), a.ifc_sha256, [], ax, stroseis=tuple(stroseis), perioxi=perioxi)
    antistoixismenoi: set[int] = set()
    for onoma in sorted(a.orofoi):
        n = _arithmos_orofou(onoma)
        if n is None:
            logos = _logos_xoris_arithmo(onoma)
            sy.eyrimata.append(Eyrima(onoma or "—", E_DEN_SYGKRITHIKE, 0.0, 0.0, leptomeries=logos))
            continue
        if n not in arxeia:
            sy.eyrimata.append(
                Eyrima(
                    onoma,
                    E_DEN_SYGKRITHIKE,
                    0.0,
                    0.0,
                    leptomeries=f"όροφος IFC «{onoma}» χωρίς DXF (πρότυπο {protypo})",
                )
            )
            continue
        antistoixismenoi.add(n)
        p = arxeia[n]
        sy.pigies.append(pigi_dxf(onoma, p))
        ks = diavase_dxf(p, stroseis)
        koufomata = a.orofoi[onoma]
        sy.portes += sum(1 for k in koufomata if k.klasi == "IfcDoor")
        sy.toxa += sum(1 for t in ks.toxa if ax.r_min <= t.r <= ax.r_max)
        sy.eyrimata += sygkrine_orofo(onoma, koufomata, ks, ax, perioxi)
    for n, p in sorted(arxeia.items()):
        if n not in antistoixismenoi:
            sy.eyrimata.append(
                Eyrima(
                    str(n),
                    E_DEN_SYGKRITHIKE,
                    0.0,
                    0.0,
                    tag=p.name,
                    leptomeries=_logos_dxf(p.name, n, a.orofoi_ifc),
                )
            )
    if not sy.pigies:
        raise ValueError("κανένας όροφος του IFC δεν αντιστοιχεί σε DXF (έλεγξε το --dxf-protypo)")
    return sy


# ---------------------------------------------------------------------------------------------------------------
# Έξοδοι
# ---------------------------------------------------------------------------------------------------------------


def _perioxi_keimeno(pe: Perioxi | None) -> str:
    if pe is None:
        return "περίγραμμα μοντέλου ανά όροφο"
    return ", ".join("—" if v is None else f"{v}" for v in pe)


def csv_bytes(sy: Sygkrisi) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=STILES, lineterminator="\n")
    w.writeheader()
    for e in sy.eyrimata:
        w.writerow(e.grammi())
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def json_bytes(sy: Sygkrisi) -> bytes:
    d = {
        "ifc": sy.ifc,
        "ifc_sha256": sy.ifc_sha256,
        "pigies_dxf": [asdict(p) for p in sy.pigies],
        "anoxes": asdict(sy.anoxes),
        "stroseis_dxf": list(sy.stroseis),
        "perioxi": list(sy.perioxi) if sy.perioxi else "περίγραμμα μοντέλου ανά όροφο",
        "portes_ifc": sy.portes,
        "toxa_dxf": sy.toxa,
        "metrisi": sy.metrisi(),
        "eyrimata": [e.grammi() for e in sy.eyrimata],
    }
    return (json.dumps(d, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def md_bytes(sy: Sygkrisi) -> bytes:
    def keli(x: Any) -> str:
        return str(x).replace("|", "\\|").replace("\n", " ")

    out = [
        "# Πόρτες: κάτοψη DXF ↔ IfcDoor",
        "",
        f"- IFC: `{sy.ifc}` · sha256 `{sy.ifc_sha256}`",
        f"- IfcDoor: {sy.portes} · τόξα πορτών στο DXF: {sy.toxa}",
        "- Ανοχές (m): " + ", ".join(f"{k} {v}" for k, v in asdict(sy.anoxes).items()),
        "- Στρώσεις DXF (αρχή ονόματος): " + ", ".join(sy.stroseis),
        "- Περιοχή σύγκρισης: " + _perioxi_keimeno(sy.perioxi),
        "- Τίποτα δεν διορθώθηκε· οι πόρτες χωρίς τόξο δεν σβήνονται χωρίς απόφαση του ιδιοκτήτη.",
        "",
        "## Πηγή σχεδίων (δηλωμένη ως ισχύουσα)",
        "",
        "| όροφος | αρχείο | ημερομηνία | sha256 |",
        "|---|---|---|---|",
        *[f"| {p.orofos} | `{keli(p.arxeio)}` | {p.imerominia} | `{p.sha256}` |" for p in sy.pigies],
        "",
        "## Ευρήματα ανά είδος",
        "",
        *[f"- {k}: {v}" for k, v in sy.metrisi().items()],
        "",
    ]
    den_sygkrithikan = [e for e in sy.eyrimata if e.eidos == E_DEN_SYGKRITHIKE]
    if den_sygkrithikan:
        out += ["## Όροφοι χωρίς αντιστοιχία", ""]
        out += [f"- {e.orofos}: {e.leptomeries}" for e in den_sygkrithikan]
        out.append("")
    for p in sy.pigies:
        ev = [e for e in sy.eyrimata if e.orofos == p.orofos]
        out += [f"## Όροφος {p.orofos}", ""]
        if not ev:
            out += ["Κανένα εύρημα.", ""]
            continue
        out.append("| " + " | ".join(STILES[1:]) + " |")
        out.append("|" + "---|" * (len(STILES) - 1))
        out += ["| " + " | ".join(keli(e.grammi()[c]) for c in STILES[1:]) + " |" for e in ev]
        out.append("")
    return "\n".join(out).encode("utf-8")


def grapse(sy: Sygkrisi, fakelos: Path) -> list[Path]:
    fakelos = Path(fakelos)
    fakelos.mkdir(parents=True, exist_ok=True)
    res = []
    for onoma, b in ((ARXEIO_CSV, csv_bytes(sy)), (ARXEIO_MD, md_bytes(sy)), (ARXEIO_JSON, json_bytes(sy))):
        (fakelos / onoma).write_bytes(b)
        res.append(fakelos / onoma)
    return res
