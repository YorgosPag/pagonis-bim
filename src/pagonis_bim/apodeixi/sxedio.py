"""Ό,τι χρειάζεται η απόδειξη εισαγωγής από ένα σχέδιο DXF: ποια σχήματα κόβονται σε κάθε στάθμη (ΡΟΗ-3D-04).

Τρισδιάστατο σχέδιο (στοιχεία με ύψος): κόβεται σε κάθε όροφο στα ίδια ύψη με το μοντέλο. Επίπεδη κάτοψη: τα κλειστά
περιγράμματα και οι γραμμοσκιάσεις της είναι ήδη η τομή του ορόφου της."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from ezdxf.enums import InsertUnits
from ezdxf.filemanagement import readfile
from ezdxf.units import conversion_factor
from shapely.affinity import scale
from shapely.geometry import Polygon

from ..dxf3d.eisodos import rolos
from ..dxf3d.taftotita import KOMMATI, Antikeimeno, taftotites
from ..dxf3d.theasi import arnisou_theasi
from ..katopseis.ifc import sha256
from ..symfiliosi.dxf import KATALIXI_PARALEIPSIS, _gemisma
from ..symfiliosi.geometria import Plegma, apotyposa, enosi, tomi

EPIPEDO = 1e-6


@dataclass
class Sxima:
    """Ένα αντικείμενο του σχεδίου σε μέτρα: στρώσεις (περίγραμμα, από, ως) ή πλέγμα· επίπεδο αν δεν έχει ύψος."""

    rolos: str
    onoma: str | None
    gid: str | None
    gonios: str | None = None  # για άνοιγμα: ο κωδικός του στοιχείου που κόβει
    stroseis: list[tuple[Any, float, float]] = field(default_factory=list)
    plegma: Plegma | None = None

    @property
    def epipedo(self) -> bool:
        return self.plegma is None and all(b - a < EPIPEDO for _, a, b in self.stroseis)

    @property
    def zmax(self) -> float:
        if self.plegma is not None:
            return float(self.plegma[0][:, 2].max())
        return max(b for _, _, b in self.stroseis)

    def tomi(self, h: float) -> Any:
        if self.plegma is not None:
            return tomi(self.plegma, h)
        return enosi(g for g, a, b in self.stroseis if a < h < b)

    def katopsi(self) -> Any:
        return apotyposa(self.plegma) if self.plegma is not None else enosi(g for g, _, _ in self.stroseis)


@dataclass
class Sxedio:
    arxeio: str
    sha256: str
    orofos: str | None  # μόνο για επίπεδη κάτοψη: ποιου ορόφου είναι
    sximata: list[Sxima]
    xoris_perigramma: dict[str, int]  # ρόλος → πόσα αντικείμενα δεν κλείνουν επιφάνεια

    @property
    def trisdiastato(self) -> bool:
        return any(not s.epipedo for s in self.sximata)


def _poligono(e: Any) -> Any:
    if not e.is_closed or len(e) < 3 or any(abs(b) > EPIPEDO for *_, b in e.get_points("xyb")):
        return None  # καμπύλο τμήμα: δεν το στρογγυλεύουμε σιωπηλά σε ευθεία
    p = Polygon([(x, y) for x, y in e.get_points("xy")])
    return p if p.is_valid and p.area > 0 else None


def _stroseis(e: Any) -> list[tuple[Any, float, float]]:
    """Τα περιγράμματα μιας οντότητας. Δακτύλιοι στην ίδια στάθμη και ύψος: άρτιος–περιττός, ο μέσα είναι τρύπα."""
    t = e.dxftype()
    if t == "HATCH":
        g = _gemisma(e)
        return [] if g is None or g.is_empty else [(g, 0.0, 0.0)]
    pl = [e] if t == "LWPOLYLINE" else [x for x in e.virtual_entities() if x.dxftype() == "LWPOLYLINE"]
    ana: dict[tuple[float, float], Any] = {}
    for x in pl:
        p = _poligono(x)
        if p is None:
            continue
        z, h = float(x.dxf.elevation), float(x.dxf.thickness)
        k = (round(min(z, z + h), 6), round(max(z, z + h), 6))
        ana[k] = p if k not in ana else ana[k].symmetric_difference(p)
    return [(g, a, b) for (a, b), g in ana.items() if not g.is_empty]


def _plegma(e: Any) -> Plegma | None:
    v = np.array([tuple(x) for x in e.vertices], dtype=np.float64)
    t = [(f[0], f[i], f[i + 1]) for f in e.faces for i in range(1, len(f) - 1)]
    return (v, np.array(t, dtype=np.int64)) if t else None


def _sxima(a: Antikeimeno, r: str, k: float) -> Sxima | None:
    e = a.ontotita
    s = Sxima(r, str(a.idio["Name"]) if a.idio.get("Name") else None, a.gid, a.idio.get("HostGlobalId"))
    if e.dxftype() == "MESH":
        p = _plegma(e)
        if p is None:
            return None
        s.plegma = (p[0] * k, p[1])
        return s
    if e.dxftype() not in ("LWPOLYLINE", "INSERT", "HATCH"):
        return None
    s.stroseis = [(g if k == 1 else scale(g, k, k, origin=(0, 0)), a * k, b * k) for g, a, b in _stroseis(e)]
    return s if s.stroseis else None


def diavase(arxeio: Path, roloi: Mapping[str, Sequence[str]], orofos: str | None) -> Sxedio:
    d = readfile(arxeio)
    arnisou_theasi(d, arxeio.name)
    monada = int(d.header.get("$INSUNITS", 0))
    if not monada:
        raise ValueError(f"{arxeio.name}: δεν γράφει μονάδα σχεδίου")
    k = float(conversion_factor(InsertUnits(monada), InsertUnits.Meters))
    s: list[Sxima] = []
    xoris: dict[str, int] = defaultdict(int)
    kommatia: dict[tuple[str, str], Sxima] = {}
    for a in taftotites(d.modelspace()).ola:
        r = rolos(a, roloi)
        if r is None or (a.ontotita.dxftype() == "HATCH" and a.layer.endswith(KATALIXI_PARALEIPSIS)):
            continue
        q = _sxima(a, r, k)
        if q is None:
            xoris[r] += 1
        elif a.katastasi == KOMMATI and a.gid and (a.gid, r) in kommatia:
            kommatia[a.gid, r].stroseis += q.stroseis
        else:
            s.append(q)
            if a.katastasi == KOMMATI and a.gid:
                kommatia[a.gid, r] = q
    return Sxedio(arxeio.name, sha256(arxeio), orofos, s, dict(xoris))
