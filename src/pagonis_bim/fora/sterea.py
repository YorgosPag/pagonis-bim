"""ΦΟΡΑ-01, πύλη έκδοσης: κάθε στερεό του IFC κλειστό, με κάθετες προς τα έξω, και κανένα πάνω σε κούφωμα.

* Διαβάζονται τα τρίγωνα όπως είναι ΓΡΑΜΜΕΝΑ στο αρχείο: η μηχανή γεωμετρίας μπορεί να διορθώνει σιωπηλά τη φορά.
* ``anoixto``: το διανυσματικό άθροισμα των εμβαδών δεν μηδενίζεται (λείπει όψη ή κάποια όψη κοιτά ανάποδα).
* ``anapodo``: κλειστό, αλλά ο όγκος με πρόσημο είναι αρνητικός.
* ``skepazei``: όψη τοίχου, επένδυσης ή πλάκας περνά μπροστά ή μέσα από κούφωμα. Τα ``IfcOpeningElement`` του
  στοιχείου αφαιρούνται πρώτα, γιατί το γραμμένο πλέγμα δεν δείχνει τα ανοίγματά του.
Διπλές όψεις δεν σταματούν την έκδοση: στρώσεις που ακουμπούν στο ίδιο στοιχείο τις έχουν νόμιμα.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom as geom
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
import shapely

from .ifc import PROSARMOGEAS, Apotelesma, _facesets, _sha, _trigona

Pinakas = np.ndarray[Any, np.dtype[np.float64]]

ANOIXTO_M2 = 2e-3  # χωρίς πηγή: κάτω από 20 τ.εκ. ή 0,2 % της επιφάνειας είναι στρογγύλεμα συντεταγμένων
ANOIXTO_LOGOS = 2e-3
OGKOS_M3 = 1e-5
SKEPASMA_M2 = 0.05  # χωρίς πηγή: μικρότερη επαφή είναι το πάτημα του πλαισίου στον τοίχο
PERITHORIO_M = 0.12  # το πλαίσιο πατά ως τόσο στον τοίχο, δεν μετρά ως σκέπασμα
PERITHORIO_YPSOS_M = 0.35  # το ίδιο πάνω και κάτω, όπου μπορεί να υπάρχει κουτί ρολού
SKEPAZOUN = ("IfcWall", "IfcCovering", "IfcSlab")
EKTOS = ("IfcSpace", "IfcOpeningElement", "IfcVirtualElement", "IfcAnnotation")


@dataclass(frozen=True)
class Metra:
    epifaneia: float
    anoixti_opsi: float
    ogkos: float

    @property
    def eidos(self) -> str | None:
        if self.anoixti_opsi > max(ANOIXTO_M2, ANOIXTO_LOGOS * self.epifaneia):
            return "anoixto"
        return "anapodo" if self.ogkos < -OGKOS_M3 else None


def metra(trigona: Pinakas) -> Metra:
    """Επιφάνεια, ανοιχτή όψη και όγκος με πρόσημο για τρίγωνα (n, 3, 3) σε μέτρα."""
    q = trigona - trigona.reshape(-1, 3).mean(axis=0)
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]) / 2
    ogkos = float(np.einsum("ij,ij->i", q[:, 0], np.cross(q[:, 1], q[:, 2])).sum() / 6)
    return Metra(float(np.linalg.norm(n, axis=1).sum()), float(np.linalg.norm(n.sum(axis=0))), ogkos)


def _trigona_kosmou(el: Any, klimaka: float) -> Pinakas | None:
    m = upl.get_local_placement(el.ObjectPlacement) if el.ObjectPlacement else np.eye(4)
    o = []
    for fs in _facesets(el):
        s, t = _trigona(fs)
        o.append(((np.c_[s, np.ones(len(s))] @ m.T)[:, :3] * klimaka)[t])
    return np.concatenate(o) if o else None


def _meri(el: Any) -> list[Any]:
    return [el, *(m for r in el.IsDecomposedBy for x in r.RelatedObjects for m in _meri(x))]


def _anoigmata(el: Any, j: int) -> list[Any]:
    """Τα ανοίγματα του στοιχείου ως ορθογώνια στην όψη (άξονας ``j``, ύψος)."""
    o = []
    rythmiseis = geom.settings()  # type: ignore[no-untyped-call]
    rythmiseis.set("use-world-coords", True)
    for r in getattr(el, "HasOpenings", ()) or ():
        g: Any = geom.create_shape(rythmiseis, r.RelatedOpeningElement)
        v = np.asarray(g.geometry.verts, dtype=np.float64).reshape(-1, 3)
        o.append(shapely.box(v[:, j].min(), v[:, 2].min(), v[:, j].max(), v[:, 2].max()))
    return o


def _skepasma(el: Any, p: Pinakas, lo: Any, hi: Any) -> float:
    """Εμβαδό του στοιχείου μπροστά στο καθαρό μέρος ενός κουφώματος με όρια ``lo``, ``hi``."""
    i = 0 if hi[0] - lo[0] < hi[1] - lo[1] else 1
    j = 1 - i
    if hi[j] - lo[j] <= 2 * PERITHORIO_M or hi[2] - lo[2] <= 2 * PERITHORIO_YPSOS_M:
        return 0.0
    katharo = shapely.box(
        lo[j] + PERITHORIO_M, lo[2] + PERITHORIO_YPSOS_M, hi[j] - PERITHORIO_M, hi[2] - PERITHORIO_YPSOS_M
    )
    konta = (
        (np.ptp(p[:, :, i], axis=1) < 1e-3) & (p[:, 0, i] > lo[i] - PERITHORIO_M) & (p[:, 0, i] < hi[i] + PERITHORIO_M)
    )
    tri = shapely.polygons(p[konta][:, :, [j, 2]])
    tri = tri[shapely.area(tri) > 1e-7]
    if not len(tri):
        return 0.0
    opsi = shapely.union_all(tri).intersection(katharo)
    if opsi.area <= SKEPASMA_M2:
        return 0.0
    return float(opsi.difference(shapely.union_all(_anoigmata(el, j))).area)


def elegxos_stereon(eisodos: Path) -> Apotelesma:
    """Πύλη έκδοσης: κάθε εύρημα σταματά. Δεν αλλάζει τίποτα και δεν δέχεται εξαιρέσεις."""
    if not eisodos.is_file():
        raise ValueError(f"δεν υπάρχει το {eisodos}")
    f = ifcopenshell.open(str(eisodos))
    klimaka = float(uun.calculate_unit_scale(f))
    somata: dict[int, tuple[Any, Pinakas]] = {}
    evrimata: list[dict[str, Any]] = []

    def grapse(el: Any, eidos: str, m2: float, **alla: Any) -> None:
        evrimata.append(
            {"global_id": el.GlobalId, "onoma": el.Name, "klasi": el.is_a(), "eidos": eidos, "m2": round(m2, 4), **alla}
        )

    stoixeia: list[Any] = sorted(f.by_type("IfcElement"), key=lambda e: e.GlobalId)
    for el in stoixeia:
        if any(el.is_a(k) for k in EKTOS):
            continue
        p = _trigona_kosmou(el, klimaka)
        if p is None:
            continue
        somata[el.id()] = (el, p)
        m = metra(p)
        if m.eidos:
            grapse(el, m.eidos, m.anoixti_opsi, ogkos_m3=round(m.ogkos, 5))
    skepazoun = [
        (el, p, p.min(axis=(0, 1)), p.max(axis=(0, 1)))
        for el, p in somata.values()
        if any(el.is_a(k) for k in SKEPAZOUN)
    ]
    for k in sorted((*f.by_type("IfcWindow"), *f.by_type("IfcDoor")), key=lambda e: e.GlobalId):
        meri = [somata[m.id()][1] for m in _meri(k) if m.id() in somata]
        if not meri:
            continue
        lo = np.min([p.min(axis=(0, 1)) for p in meri], axis=0)
        hi = np.max([p.max(axis=(0, 1)) for p in meri], axis=0)
        for el, p, a, b in skepazoun:
            if (a > hi + PERITHORIO_M).any() or (b < lo - PERITHORIO_M).any():
                continue
            m2 = _skepasma(el, p, lo, hi)
            if m2 > SKEPASMA_M2:
                grapse(el, "skepazei", m2, koufoma=k.GlobalId, koufoma_onoma=k.Name)
    eidi = {e: sum(x["eidos"] == e for x in evrimata) for e in ("anoixto", "anapodo", "skepazei")}
    return Apotelesma(
        {
            "ergaleio": PROSARMOGEAS,
            "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
            "synopsi": {"sterea": len(somata), **eidi, "apomenoun": len(evrimata)},
            "stoixeia": evrimata,
        },
        None,
    )
