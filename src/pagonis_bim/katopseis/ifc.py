# mypy: disallow-untyped-calls=False
"""Ανάγνωση του IFC (μόνο ανάγνωση) για τις κατόψεις DXF (ΚΑΤΟΨ-DWG-01, #259): όροφοι, στοιχεία με τα μέρη τους,
χώροι. Τα τρίγωνα έρχονται από τον κοινό τριγωνιστή (`pagonis_bim.plegma`, συντεταγμένες κόσμου σε μέτρα), όπως στη
συμφιλίωση, ώστε η τομή των τοίχων να βγαίνει ίδια και στις δύο εντολές.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray

from ..plegma import plegmata
from ..plegma_apothiki import Metrisi, plegmata_me_apothiki
from ..symfiliosi.geometria import Plegma
from ..xoroi_domation import xoroi_akiniton

# κλάσεις που δεν σχεδιάζονται ποτέ (χωρίς υλικό σώμα στην κάτοψη)
XORIS_SXEDIO = ("IfcFeatureElement", "IfcVirtualElement")


@dataclass
class Stoixeio:
    """Ένα στοιχείο ανώτατου επιπέδου (όχι μέρος άλλου) με τα πλέγματα το ίδιο + τα μέρη του."""

    gid: str
    klasi: str
    typos: str | None
    onoma: str | None
    leitourgia: str | None  # OperationType (πόρτες)
    thesi: NDArray[np.float64]  # πίνακας 4×4 της τοποθέτησης σε μέτρα
    plegmata: list[tuple[str, Plegma]] = field(default_factory=list)  # (κλάση, πλέγμα) του ίδιου και των μερών
    idio: Plegma | None = None  # το πλέγμα του ίδιου του στοιχείου (χωρίς τα μέρη), αν έχει
    antikeimeno: str | None = None  # ObjectType (π.χ. πατήματα / ρίχτια σκάλας που είναι IfcBuildingElementPart)

    @property
    def soma(self) -> list[Plegma]:
        """Το σώμα για τις τομές: το ίδιο το στοιχείο, ή τα μέρη του αν δεν έχει δική του γεωμετρία (όπως η
        συμφιλίωση, που κόβει μόνο το ίδιο το στοιχείο)."""
        return [self.idio] if self.idio is not None else [p for _, p in self.plegmata]

    @property
    def zmin(self) -> float:
        return float(min(p[0][:, 2].min() for _, p in self.plegmata))

    @property
    def zmax(self) -> float:
        return float(max(p[0][:, 2].max() for _, p in self.plegmata))

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        v = np.vstack([p[0] for _, p in self.plegmata])
        return float(v[:, 0].min()), float(v[:, 1].min()), float(v[:, 0].max()), float(v[:, 1].max())


@dataclass
class Xoros:
    """Χώρος (IfcSpace): όνομα για την ετικέτα και πλέγμα για το αποτύπωμα."""

    gid: str
    onoma: str
    plegma: Plegma


@dataclass
class Orofos:
    onoma: str
    z: float


@dataclass
class Montelo:
    arxeio: Path
    sha256: str
    orofoi: list[Orofos]  # κατά αύξουσα στάθμη
    stoixeia: list[Stoixeio]
    xoroi: list[Xoros]
    xoris_geometria: dict[str, int]  # κλάση → πλήθος στοιχείων χωρίς τρίγωνα
    apothiki: Metrisi | None = None  # μόνο αν δόθηκε αποθήκη πλεγμάτων


def sha256(arxeio: Path) -> str:
    h = hashlib.sha256()
    with Path(arxeio).open("rb") as fp:
        for kommati in iter(lambda: fp.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _typos(e: Any) -> str | None:
    t = getattr(e, "PredefinedType", None)
    return str(t) if t and t not in ("NOTDEFINED", "USERDEFINED") else None


def _thesi(e: Any, klimaka: float) -> NDArray[np.float64]:
    if getattr(e, "ObjectPlacement", None) is None:
        return np.eye(4)
    m = np.array(upl.get_local_placement(e.ObjectPlacement), dtype=np.float64)
    m[:3, 3] *= klimaka
    return m


def _einai_meros(e: Any) -> bool:
    g = uel.get_aggregate(e)
    return g is not None and g.is_a("IfcElement")


def _meri(e: Any) -> list[Any]:
    """Τα μέρη ενός στοιχείου, σε κάθε βάθος. Όχι `get_decomposition`: εκείνο δίνει και τα ανοίγματα των μερών
    (`IfcOpeningElement`) με τα κουφώματά τους, και ένας τοίχος με μέρη έβγαινε γεμάτος μέσα στις πόρτες του."""
    r: list[Any] = []
    for x in uel.get_parts(e):
        if x.is_a("IfcElement") and not any(x.is_a(k) for k in XORIS_SXEDIO):
            r += [x, *_meri(x)]
    return r


def diavase(
    arxeio: Path,
    nimata: int | None = None,
    apothiki: Path | None = None,
    elegxos_orofon: Callable[[list[Orofos]], object] | None = None,
) -> Montelo:
    """Διαβάζει το IFC και τριγωνίζει ό,τι χρειάζεται η κάτοψη. Γράφει μόνο στην `apothiki`, αν δοθεί (έτοιμα πλέγματα
    όσων δεν άλλαξαν, ΚΑΤΟΨ-ΑΠΟΘ-01). `elegxos_orofon`: τρέχει πριν από τον τριγωνισμό, που παίρνει όλο τον χρόνο."""
    arxeio = Path(arxeio)
    f = ifcopenshell.open(str(arxeio))
    klimaka = uun.calculate_unit_scale(f)
    orofoi: list[Orofos] = []
    for s in f.by_type("IfcBuildingStorey"):
        if s.ObjectPlacement:
            z = float(upl.get_local_placement(s.ObjectPlacement)[2, 3]) * klimaka
        else:
            z = float(s.Elevation or 0.0) * klimaka
        orofoi.append(Orofos(str(s.Name), z))
    orofoi.sort(key=lambda o: (o.z, o.onoma))
    if elegxos_orofon is not None:
        elegxos_orofon(orofoi)

    koryfaia: list[Any] = [
        e for e in f.by_type("IfcElement") if not any(e.is_a(k) for k in XORIS_SXEDIO) and not _einai_meros(e)
    ]
    meri: dict[int, list[Any]] = {}
    for e in koryfaia:
        meri[e.id()] = _meri(e)
    xoroi_e: list[Any] = xoroi_akiniton(f)  # χωρίς τα δωμάτια (ΔΩΜ-02): μόνο οι χώροι των ακινήτων
    oles = {e.id(): e for e in koryfaia + xoroi_e}
    oles.update({x.id(): x for lista in meri.values() for x in lista})
    lista = sorted(oles.values(), key=lambda e: e.id())
    metrisi: Metrisi | None = None
    if apothiki is None:
        pl = plegmata(f, lista, nimata=nimata)
    else:
        pl, metrisi = plegmata_me_apothiki(f, lista, apothiki, nimata=nimata)

    stoixeia: list[Stoixeio] = []
    xoris: dict[str, int] = {}
    for e in sorted(koryfaia, key=lambda e: e.GlobalId):
        st = Stoixeio(
            gid=e.GlobalId,
            klasi=e.is_a(),
            typos=_typos(e),
            onoma=e.Name,
            leitourgia=str(getattr(e, "OperationType", None) or "") or None,
            antikeimeno=str(getattr(e, "ObjectType", None) or "") or None,
            thesi=_thesi(e, klimaka),
            plegmata=[(x.is_a(), pl[x.id()]) for x in [e, *meri[e.id()]] if x.id() in pl and len(pl[x.id()][1])],
        )
        if e.id() in pl and len(pl[e.id()][1]):
            st.idio = pl[e.id()]
        if st.plegmata:
            stoixeia.append(st)
        else:
            xoris[st.klasi] = xoris.get(st.klasi, 0) + 1

    xoroi = [
        Xoros(e.GlobalId, str(e.LongName or e.Name or ""), pl[e.id()])
        for e in sorted(xoroi_e, key=lambda e: e.GlobalId)
        if e.id() in pl and len(pl[e.id()][1])
    ]
    return Montelo(arxeio, sha256(arxeio), orofoi, stoixeia, xoroi, dict(sorted(xoris.items())), metrisi)
