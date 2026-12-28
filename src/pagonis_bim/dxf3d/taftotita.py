"""Ποιο αντικείμενο του σχεδίου είναι ποιο: αρχικό, μετακινημένο, αντίγραφο, κομμάτι σπασμένου στοιχείου ή νέο.

Ο GlobalId μόνος του δεν αρκεί: αν το CAD τον κρατά στην αντιγραφή, τον έχουν δύο. Αρχικό είναι όποιο έχει το handle που
γράφτηκε στην εξαγωγή, αλλιώς όποιο έμεινε στην αρχική θέση."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .xdata import stoixeia

ANOXI = 1e-3  # στις μονάδες του σχεδίου (m στα δικά μας)· επιλογή μας, χωρίς πηγή
NEO, ARXIKO, METAKINIMENO, ANTIGRAFO, KOMMATI = "neo", "arxiko", "metakinimeno", "antigrafo", "kommati"
# ό,τι έχει σχήμα· κείμενα, διαστάσεις και οδηγοί δεν είναι στοιχεία του κτιρίου
SXIMATA = {
    *("LWPOLYLINE", "POLYLINE", "MLINE", "LINE", "ARC", "CIRCLE", "ELLIPSE", "SPLINE", "HATCH", "SOLID", "INSERT"),
    *("MESH", "3DFACE", "3DSOLID", "BODY", "REGION", "SURFACE", "EXTRUDEDSURFACE"),
}
# Το `dxf-3d` γράφει μόνο LWPOLYLINE, INSERT και MESH. Αυτά βγαίνουν από το EXPLODE τους, και στο AutoCAD 2021 κρατούν
# όλα τα κρυφά στοιχεία του αρχικού (δοκιμή 28/12/2026).
MONO_APO_SPASIMO = {"LINE", "ARC", "3DFACE"}
Simeio = tuple[float, float, float]


@dataclass
class Antikeimeno:
    ontotita: Any
    idio: dict[str, Any]
    thesi: Simeio | None
    katastasi: str = NEO

    @property
    def handle(self) -> str:
        return str(self.ontotita.dxf.handle)

    @property
    def layer(self) -> str:
        return str(self.ontotita.dxf.layer)

    @property
    def gid(self) -> str | None:
        g = self.idio.get("GlobalId")
        return str(g) if g else None


@dataclass
class Taftotites:
    ola: list[Antikeimeno] = field(default_factory=list)
    diploi: dict[str, list[Antikeimeno]] = field(default_factory=dict)  # GlobalId → όσα τον έχουν, πρώτο το αρχικό


def thesi(e: Any) -> Simeio | None:
    """Η ίδια αρχή που γράφει το `dxf-3d` ως OriginalPosition."""
    t = e.dxftype()
    if t == "LWPOLYLINE":
        p = next(iter(e.get_points("xy")), None)
        return None if p is None else (float(p[0]), float(p[1]), float(e.dxf.elevation))
    if t == "MESH":
        if not len(e.vertices):
            return None
        a = np.array([tuple(v) for v in e.vertices]).min(0)
        return float(a[0]), float(a[1]), float(a[2])
    p = next((e.dxf.get(k) for k in ("insert", "start", "center", "vtx0", "elevation") if e.dxf.hasattr(k)), None)
    return None if p is None else (float(p[0]), float(p[1]), float(p[2]))


def megethos(e: Any) -> tuple[float, ...] | None:
    """Μέγεθος που δεν αλλάζει με μετακίνηση ή στροφή: το `dxf-3d` το γράφει ως OriginalSize."""
    t = e.dxftype()
    if t == "LWPOLYLINE":  # περίμετρος, εμβαδό, καμπύλωση
        p = np.array(list(e.get_points("xy")), dtype=np.float64)
        if not len(p):
            return None
        p -= p[0]
        q = np.roll(p, -1, axis=0)
        embado = abs(float((p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum())) / 2
        return float(np.linalg.norm(q - p, axis=1).sum()), embado, sum(abs(b) for (b,) in e.get_points("b"))
    if t == "MESH":  # επιφάνεια
        v = np.array([tuple(x) for x in e.vertices], dtype=np.float64)
        tr = [(f[0], f[i], f[i + 1]) for f in e.faces for i in range(1, len(f) - 1)]
        if not tr:
            return None
        a, b, c = (v[[x[i] for x in tr]] for i in range(3))
        return (float(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum()) / 2,)
    if t == "INSERT":  # κλίμακα
        return tuple(abs(float(e.dxf.get(k, 1))) for k in ("xscale", "yscale", "zscale"))
    return None


def allo_megethos(a: Antikeimeno) -> bool:
    """Τέντωμα (STRETCH) ή κλίμακα: το σχήμα άλλαξε, τα κρυφά στοιχεία γράφουν ακόμη το παλιό."""
    m = megethos(a.ontotita)
    palio = [float(x) for x in str(a.idio.get("OriginalSize", "")).split()]
    return bool(palio) and m is not None and (len(m) != len(palio) or bool(np.abs(np.subtract(m, palio)).max() > ANOXI))


def _sti_thesi(a: Antikeimeno) -> bool:
    try:
        x, y, z = map(float, str(a.idio.get("OriginalPosition", "")).split())
    except ValueError:
        return False
    return a.thesi is not None and max(abs(p - q) for p, q in zip(a.thesi, (x, y, z), strict=True)) <= ANOXI


def allaxe_ypsometro(a: Antikeimeno) -> bool:
    p = str(a.idio.get("OriginalPosition", "")).split()
    return a.katastasi == METAKINIMENO and a.thesi is not None and len(p) == 3 and abs(a.thesi[2] - float(p[2])) > ANOXI


def taftotites(ontotites: Iterable[Any]) -> Taftotites:
    r = Taftotites()
    ana: dict[str, list[Antikeimeno]] = defaultdict(list)
    for e in ontotites:
        if e.dxftype() not in SXIMATA:
            continue
        a = Antikeimeno(e, stoixeia(e), thesi(e))
        r.ola.append(a)
        if a.gid is None:
            continue
        if "Part" in a.idio or ("OriginalHandle" in a.idio and e.dxftype() in MONO_APO_SPASIMO):
            a.katastasi = KOMMATI
        else:
            ana[a.gid].append(a)
    for gid, q in ana.items():
        q.sort(key=lambda a: (a.handle != a.idio.get("OriginalHandle"), not _sti_thesi(a)))
        for a in q[1:]:
            a.katastasi = ANTIGRAFO
        q[0].katastasi = ARXIKO if _sti_thesi(q[0]) else METAKINIMENO
        if len(q) > 1:
            r.diploi[gid] = q
    return r
