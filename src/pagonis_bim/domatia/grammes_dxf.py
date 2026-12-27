"""Η ΜΙΑ ανάγνωση των γραμμών της κάτοψης DXF σε ευθύγραμμα τμήματα (ΔΩΜ-02, ΠΡΟΣΒ-01, ADR-0008).

Στις στρώσεις **τοίχων** διαβάζεται κάθε σχήμα με διαδρομή (γραμμές, πολυγραμμές με τόξα, τόξα, κύκλοι, ελλείψεις,
splines, γραμμοσκιάσεις), και μέσα από μπλοκ και MLINE. Οι καμπύλες γίνονται τμήματα με το flattening του ezdxf, με
απόκλιση έως `anoxi`. Ό,τι δεν διαβάζεται **μετριέται**: δεν χάνεται τίποτα σιωπηλά.

Στις άλλες στρώσεις (πόρτες, πάγκοι, όρια εμβαδών) διαβάζονται μόνο LINE και LWPOLYLINE, με ευθείες: το τόξο ενός
φύλλου πόρτας δεν είναι όριο χώρου.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import Any

from ezdxf import path as ezpath
from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError

ANOXI_KAMPYLIS = 0.01  # m· απόκλιση των τμημάτων από την καμπύλη (χωρίς πηγή)
EIDI_DIADROMIS = ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE", "ELLIPSE", "SPLINE", "HELIX", "SOLID", "TRACE")
EIDI_SXOLION = (
    *("TEXT", "MTEXT", "ATTRIB", "ATTDEF", "DIMENSION", "ARC_DIMENSION", "LEADER", "MULTILEADER", "MLEADER"),
    *("TOLERANCE", "POINT", "VIEWPORT"),
)
PROTHEMA_TOIXON = "A-WALL"
MEGISTO_VATHOS = 16  # μπλοκ μέσα σε μπλοκ· βαθύτερα = κύκλος ή χαλασμένο αρχείο

Tmima = tuple[tuple[float, float], tuple[float, float]]


@dataclass
class GrammesDxf:
    tmimata: list[tuple[str, Tmima]] = field(default_factory=list)  # (στρώση, τμήμα)
    adiavastes: dict[str, int] = field(default_factory=dict)  # είδος (ή στρώση) → οντότητες τοίχου που δεν διαβάστηκαν

    def _metra(self, ti: str) -> None:
        self.adiavastes[ti] = self.adiavastes.get(ti, 0) + 1


def _alli_strosi_toixou(strosi: str, gnostes: set[str]) -> bool:
    """`A-WALL*` που δεν διαβάζεται, εκτός από μόνωση (INSU) και μοτίβα (PATT…)."""
    s = strosi.casefold()
    p = PROTHEMA_TOIXON.casefold()
    if s in gnostes or not s.startswith(p):
        return False
    return not any(x == "insu" or x.startswith("patt") for x in s[len(p) :].split("-"))


def _fylla(e: Any, strosi: str, ap: GrammesDxf, vathos: int = 0) -> Iterator[tuple[Any, str]]:
    """Οι οντότητες που ζωγραφίζει η `e` με την πραγματική τους στρώση: τα μπλοκ ανοιγμένα στη θέση τους, και ό,τι
    είναι στη στρώση «0» μέσα σε μπλοκ παίρνει τη στρώση του μπλοκ."""
    if e.dxftype() != "INSERT":
        yield e, strosi
        return
    mplok = e.block()
    if mplok is None or vathos >= MEGISTO_VATHOS or mplok.block.is_xref:
        ap._metra("INSERT χωρίς περιεχόμενο (xref)")  # άγνωστο τι δείχνει, σε όποια στρώση κι αν είναι
        return
    if e.mcount > 1:
        for x in e.multi_insert():
            yield from _fylla(x, strosi, ap, vathos + 1)
        return

    def den_metasximatizetai(x: Any, _: str) -> None:
        xameni.append(x)

    xameni: list[Any] = []
    for x in e.virtual_entities(skipped_entity_callback=den_metasximatizetai):
        s = str(x.dxf.layer)
        yield from _fylla(x, strosi if s == "0" else s, ap, vathos + 1)
    for x in xameni:
        s = str(x.dxf.layer)
        yield _Xameni(x.dxftype()), strosi if s == "0" else s


@dataclass
class _Xameni:
    """Οντότητα μπλοκ που δεν μεταφέρεται στη θέση του: μόνο για μέτρηση."""

    eidos: str

    def dxftype(self) -> str:
        return self.eidos


def _diadromes(e: Any, anoxi: float) -> list[list[tuple[float, float]]] | None:
    """Τα σημεία κάθε διαδρομής της οντότητας· None αν δεν διαβάζεται."""
    t = e.dxftype()
    if isinstance(e, _Xameni):
        return None
    try:
        if t == "MLINE":
            mere = [_diadromes(x, anoxi) for x in e.virtual_entities()]
            return [d for m in mere if m is not None for d in m] if mere and None not in mere else None
        if t in ("HATCH", "MPOLYGON"):
            paths = list(ezpath.from_hatch(e))
        elif t in EIDI_DIADROMIS:
            paths = [ezpath.make_path(e)]
        else:
            return None
        ap = [[(float(p.x), float(p.y)) for p in q.flattening(anoxi)] for d in paths for q in d.sub_paths() if len(q)]
    except (DXFError, TypeError, ValueError, ArithmeticError):
        return None
    return ap


def _eytheies(e: Any) -> list[tuple[float, float]]:
    if e.dxftype() == "LINE":
        return [(float(p.x), float(p.y)) for p in (e.dxf.start, e.dxf.end)]
    if e.dxftype() != "LWPOLYLINE":
        return []
    sim = [(float(p.x), float(p.y)) for p in e.vertices_in_wcs()]
    return [*sim, sim[0]] if e.closed and sim else sim


def diavase_grammes(
    arxeio: Path, stroseis: Iterable[str], *, toixon: Iterable[str] = (), anoxi: float = ANOXI_KAMPYLIS
) -> GrammesDxf:
    """Τα τμήματα στις `stroseis` (μόνο ανάγνωση). `toixon`: όσες από αυτές είναι στρώσεις τοίχου ή υαλοστασίου."""
    st_toixon = {s.casefold() for s in toixon}
    alles = {s.casefold() for s in stroseis} - st_toixon
    ap = GrammesDxf()
    idia: set[tuple[str, frozenset[tuple[float, float]]]] = set()  # π.χ. γραμμοσκίαση πάνω στο περίγραμμά της

    def grapse(strosi: str, sim: list[tuple[float, float]], mia_fora: bool) -> None:
        for a, b in pairwise(sim):
            kleidi = (strosi, frozenset((a, b)))
            if a != b and not (mia_fora and kleidi in idia):
                idia.add(kleidi)
                ap.tmimata.append((strosi, (a, b)))

    for e in readfile(str(arxeio)).modelspace():
        s0 = str(e.dxf.layer)
        if s0.casefold() in alles:
            grapse(s0, _eytheies(e), False)
        if not st_toixon:
            continue
        for x, strosi in _fylla(e, s0, ap):
            if x.dxftype() in EIDI_SXOLION:
                continue
            if strosi.casefold() not in st_toixon:
                if _alli_strosi_toixou(strosi, st_toixon | alles):
                    ap._metra(f"στρώση {strosi}")
                continue
            diadromes = _diadromes(x, anoxi)
            if diadromes is None:
                ap._metra(x.dxftype())
            for sim in diadromes or []:
                grapse(strosi, sim, True)
    ap.adiavastes = dict(sorted(ap.adiavastes.items()))
    return ap
