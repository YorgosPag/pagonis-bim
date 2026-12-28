# mypy: disallow-untyped-calls=False
"""Ανάγνωση του IFC (μόνο ανάγνωση) για τη συμφιλίωση: όροφοι, τομές τοίχων/κολονών, κουφώματα, πλάκες, σκάλες.

Τα τρίγωνα έρχονται από τον κοινό τριγωνιστή (`pagonis_bim.plegma`, συντεταγμένες κόσμου σε μέτρα), άρα κάθε
αναπαράσταση (εξώθηση, τριγωνικό πλέγμα, BRep) διαβάζεται ίδια. Τα ύψη τομής μετρούν από τη στάθμη του ορόφου.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np

from ..plegma import etoima_trigona, plegmata
from .geometria import Plegma, apotyposa, tomi

YPSI_TOMIS = {"H": 1.10, "U": 1.70}  # οι δύο τομές του τοίχου (+1,10 και +1,70 από τη στάθμη ορόφου)
METATOPISI_TOMIS = 0.0037  # λίγο πάνω από στρογγυλά ύψη, ώστε η τομή να μην πέφτει πάνω σε ακμή

KLASEIS_TOIXON = ("IfcWall", "IfcColumn")
SKELETOS_KOUFOMATOS = ("IfcMember", "IfcPlate")  # όπως στην εξαγωγή `dxf-3d`
KLASEIS_KOUFOMATON = ("IfcDoor", "IfcWindow")
KLASEIS_PLAKON = ("IfcSlab",)
KLASEIS_SKALAS = ("IfcStair", "IfcStairFlight")


@dataclass
class Stoixeio:
    """Ένα στοιχείο του μοντέλου με ό,τι χρειάζεται η σύγκριση."""

    gid: str
    klasi: str
    typos: str | None
    onoma: str | None
    gonios_gid: str | None
    gonios: str | None
    zmin: float
    zmax: float
    bbox: tuple[float, float, float, float]
    tomes: dict[tuple[str, str], Any] = field(default_factory=dict)
    kato: Any = None  # αποτύπωμα (πλάκες, σκάλες)

    @property
    def klasi_typos(self) -> str:
        return self.klasi + (f".{self.typos}" if self.typos else "")

    plaisio: tuple[Plegma, Any] | None = None  # κούφωμα: κάσα και φύλλα χωρίς ρολό και εξαρτήματα, και η θέση του


@dataclass
class ModeloIfc:
    arxeio: Path
    sha256: str
    orofoi: dict[str, float]  # όνομα ορόφου → στάθμη (m)
    toixoi: list[Stoixeio]
    koufomata: list[Stoixeio]
    plakes: list[Stoixeio]
    skales: list[Stoixeio]


def _sha256(arxeio: Path) -> str:
    h = hashlib.sha256()
    with Path(arxeio).open("rb") as fp:
        for kommati in iter(lambda: fp.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _typos(e: Any) -> str | None:
    t = getattr(e, "PredefinedType", None)
    return str(t) if t and t not in ("NOTDEFINED", "USERDEFINED") else None


def _gonios(e: Any) -> Any:
    g = uel.get_aggregate(e)
    return g if g is not None and g.is_a("IfcElement") else None


def _me_meri(e: Any) -> list[Any]:
    """Το στοιχείο και τα μέρη του (κουφώματα/σκάλες που έχουν γεωμετρία μόνο στα μέρη)."""
    return [e, *uel.get_decomposition(e)]


def _stoixeio(e: Any, pl: list[Plegma], gonios: Any) -> Stoixeio | None:
    pl = [p for p in pl if len(p[1])]
    if not pl:
        return None
    v = np.vstack([p[0] for p in pl])
    return Stoixeio(
        gid=e.GlobalId,
        klasi=e.is_a(),
        typos=_typos(e),
        onoma=e.Name,
        gonios_gid=gonios.GlobalId if gonios is not None else None,
        gonios=gonios.Name if gonios is not None else None,
        zmin=float(v[:, 2].min()),
        zmax=float(v[:, 2].max()),
        bbox=(float(v[:, 0].min()), float(v[:, 1].min()), float(v[:, 0].max()), float(v[:, 1].max())),
    )


def _thesi(e: Any, klimaka: float) -> Any:
    m = np.eye(4) if e.ObjectPlacement is None else np.array(upl.get_local_placement(e.ObjectPlacement), dtype=float)
    m[:3, 3] *= klimaka
    return m


def _enose(pl: list[Plegma]) -> Plegma:
    v, t, off = [], [], 0
    for kor, tri in pl:
        v.append(kor)
        t.append(tri + off)
        off += len(kor)
    return np.vstack(v), np.vstack(t)


def diavase(arxeio: Path, nimata: int | None = None) -> ModeloIfc:
    """Διαβάζει το IFC και υπολογίζει τομές/αποτυπώματα. Δεν γράφει τίποτα."""
    f = ifcopenshell.open(str(arxeio))
    klimaka = uun.calculate_unit_scale(f)
    orofoi: dict[str, float] = {}
    for s in f.by_type("IfcBuildingStorey"):
        z = float(upl.get_local_placement(s.ObjectPlacement)[2, 3]) * klimaka if s.ObjectPlacement else None
        if z is None:
            z = float(s.Elevation or 0.0) * klimaka
        orofoi[str(s.Name)] = z

    def omada(klaseis: tuple[str, ...]) -> list[Any]:
        return [e for k in klaseis for e in f.by_type(k)]

    toixoi_e = omada(KLASEIS_TOIXON)
    koufomata_e = omada(KLASEIS_KOUFOMATON)
    plakes_e = omada(KLASEIS_PLAKON)
    skales_e = [e for e in omada(KLASEIS_SKALAS) if not (e.is_a("IfcStairFlight") and _gonios(e) is not None)]
    meri = {e.id(): _me_meri(e) for e in koufomata_e + skales_e}
    oles = {e.id(): e for e in toixoi_e + plakes_e}
    oles.update({x.id(): x for lista in meri.values() for x in lista})
    pl = etoima_trigona(f, list(oles.values()))
    pl |= plegmata(f, [e for i, e in oles.items() if i not in pl], nimata=nimata)

    toixoi: list[Stoixeio] = []
    for e in toixoi_e:
        if e.id() not in pl:
            continue
        st = _stoixeio(e, [pl[e.id()]], _gonios(e))
        if st is None:
            continue
        for onoma, z in orofoi.items():
            for k, dh in YPSI_TOMIS.items():
                h = z + dh + METATOPISI_TOMIS
                if st.zmin < h < st.zmax:
                    g = tomi(pl[e.id()], h)
                    if not g.is_empty:
                        st.tomes[(onoma, k)] = g
        toixoi.append(st)

    koufomata: list[Stoixeio] = []
    skales: list[Stoixeio] = []
    for e in koufomata_e + skales_e:
        p = [pl[x.id()] for x in meri[e.id()] if x.id() in pl]
        st = _stoixeio(e, p, _gonios(e))
        if st is None:
            continue
        if e.is_a("IfcStair") or e.is_a("IfcStairFlight"):
            st.kato = apotyposa(_enose(p))
            skales.append(st)
        else:
            skeletos = [pl[x.id()] for x in meri[e.id()] if x.id() in pl and x.is_a() in SKELETOS_KOUFOMATOS]
            st.plaisio = _enose(skeletos or p), _thesi(e, klimaka)
            koufomata.append(st)

    plakes: list[Stoixeio] = []
    for e in plakes_e:
        if e.id() not in pl:
            continue
        st = _stoixeio(e, [pl[e.id()]], _gonios(e))
        if st is None:
            continue
        st.kato = apotyposa(pl[e.id()])
        plakes.append(st)

    return ModeloIfc(
        arxeio=Path(arxeio),
        sha256=_sha256(Path(arxeio)),
        orofoi=orofoi,
        toixoi=toixoi,
        koufomata=koufomata,
        plakes=plakes,
        skales=skales,
    )
