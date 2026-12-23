# mypy: disallow-untyped-calls=False
"""Μέτρηση φρεατίου ανελκυστήρα από το IFC (ΑΝΕΛ-01, #348): «μετράμε πρώτα».

Μόνο διάβασμα. Από τα στοιχεία με τα προθέματα του φρεατίου (παράμετροι) βρίσκει το κέντρο του φρεατίου και από τις
θύρες ορόφου τις στάσεις (κάτω πλευρά θύρας = τελική στάθμη στάσης). Μετά ρίχνει ακτίνες πάνω στα πραγματικά τρίγωνα
όλων των τοίχων, υποστυλωμάτων, θυρών, πλακών κ.λπ. του κτιρίου:

- **καθαρή κάτοψη**: οριζόντιες ακτίνες ±X / ±Y σε κάθε στάση, στο μέσο ύψος της θύρας και πάνω από το πρέκι, από το
  κέντρο και από δύο παράλληλες γραμμές (±40 % του ανοίγματος)· κρατιέται το ελάχιστο.
- **pit**: ακτίνα προς τα κάτω από την κατώτερη στάση ως το πρώτο στοιχείο.
- **headroom**: ακτίνα προς τα πάνω από την ανώτερη στάση ως το πρώτο στοιχείο (κάτω παρειά της πλάκας του φρεατίου).
- **απόληξη**: η ψηλότερη επιφάνεια πάνω από το κέντρο, ως προς τον ψηλότερο όροφο κάτω από την πλάκα του φρεατίου.

Πλευρά θύρας = η πλευρά του φρεατίου προς την οποία βρίσκονται οι θύρες· πλάτος W του φρεατίου = η διάσταση κατά μήκος
του τοίχου της θύρας, βάθος D = η κάθετη (όπως στους πίνακες των κατασκευαστών).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray

from ..dedomena3d.stathmes import orofoi_kosmou, orofos_tou
from ..plegma import plegmata

# Τι μπορεί να κόψει τον χώρο του φρεατίου (μέθοδος μέτρησης, όχι σχεδιαστική τιμή).
EMPODIA = (
    "IfcWall",
    "IfcColumn",
    "IfcDoor",
    "IfcWindow",
    "IfcSlab",
    "IfcBeam",
    "IfcFooting",
    "IfcCovering",
    "IfcMember",
)
EPSILON_MM = 1.0
PARALLHLES = (0.0, -0.4, 0.4)


@dataclass
class Stasi:
    orofos: str
    stathmi_mm: float
    porta: str
    platos_portas_mm: float | None


@dataclass
class Freatio:
    kentro_mm: tuple[float, float]
    pleura_portas: str
    W_mm: float
    D_mm: float
    staseis: list[Stasi]
    diadromi_mm: float
    pit_mm: float | None
    pit_stoixeio: str | None
    headroom_mm: float | None
    headroom_stoixeio: str | None
    apolixi_mm: float | None
    orofos_apolixis: str | None
    simeioseis: list[str] = field(default_factory=list)

    def se_dict(self) -> dict[str, Any]:
        return asdict(self)


def _onoma(e: Any) -> str:
    return str(e.Name or e.GlobalId)


def tomes(tri: NDArray[np.float64], axonas: int, simeio: NDArray[np.float64], fora: int) -> NDArray[np.float64]:
    """Απόσταση ανά τρίγωνο από το `simeio` κατά τον άξονα (0 x, 1 y, 2 z) με φορά ±1· inf όπου η ακτίνα δεν το κόβει
    ή το κόβει πίσω από το σημείο."""
    b, c = [i for i in range(3) if i != axonas]
    p0, p1, p2 = tri[:, 0], tri[:, 1], tri[:, 2]
    v0b, v0c = p1[:, b] - p0[:, b], p1[:, c] - p0[:, c]
    v1b, v1c = p2[:, b] - p0[:, b], p2[:, c] - p0[:, c]
    wb, wc = simeio[b] - p0[:, b], simeio[c] - p0[:, c]
    det = v0b * v1c - v1b * v0c
    ok = np.abs(det) > 1e-9
    det = np.where(ok, det, 1.0)
    u = (wb * v1c - v1b * wc) / det
    v = (v0b * wc - wb * v0c) / det
    mesa = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
    thesi = p0[:, axonas] + u * (p1[:, axonas] - p0[:, axonas]) + v * (p2[:, axonas] - p0[:, axonas])
    apostasi = (thesi - simeio[axonas]) * fora
    return np.where(mesa & (apostasi >= 0), apostasi, np.inf)


class Skini:
    """Τα τρίγωνα των εμποδίων σε mm (κόσμος), με το στοιχείο κάθε τριγώνου."""

    def __init__(self, f: Any) -> None:
        stoixeia = [e for t in EMPODIA for e in f.by_type(t)]
        self.stoixeia = {e.id(): e for e in stoixeia}
        tri: list[NDArray[np.float64]] = []
        idia: list[int] = []
        for k, (v, t) in plegmata(f, stoixeia, nimata=1).items():
            tri.append((v * 1000.0)[t])
            idia.extend([k] * len(t))
        self.tri: NDArray[np.float64] = np.concatenate(tri) if tri else np.empty((0, 3, 3))
        self.idia = np.asarray(idia, dtype=np.int64)
        self.lo = self.tri.min(axis=1) if len(self.tri) else np.empty((0, 3))
        self.hi = self.tri.max(axis=1) if len(self.tri) else np.empty((0, 3))

    def aktina(self, simeio: tuple[float, float, float], axonas: int, fora: int) -> tuple[float, str] | None:
        """(απόσταση mm, όνομα στοιχείου) του πρώτου τριγώνου στην ακτίνα· None αν δεν βρει τίποτα."""
        s = np.asarray(simeio, dtype=np.float64)
        b, c = [i for i in range(3) if i != axonas]
        kontra = (self.lo[:, b] <= s[b]) & (self.hi[:, b] >= s[b]) & (self.lo[:, c] <= s[c]) & (self.hi[:, c] >= s[c])
        idx = np.nonzero(kontra)[0]
        if not len(idx):
            return None
        d = tomes(self.tri[idx], axonas, s, fora)
        i = int(np.argmin(d))
        if not np.isfinite(d[i]):
            return None
        return float(d[i]), _onoma(self.stoixeia[int(self.idia[idx[i]])])

    def bbox(self, onomata: set[str]) -> tuple[NDArray[np.float64], NDArray[np.float64]] | None:
        m = np.asarray([_onoma(self.stoixeia[int(k)]) in onomata for k in self.idia], dtype=bool)
        if not m.any():
            return None
        return self.lo[m].min(axis=0), self.hi[m].max(axis=0)


def _platos_portas(d: Any) -> float | None:
    if getattr(d, "OverallWidth", None) is None:
        return None
    import ifcopenshell.util.unit as uu

    return float(d.OverallWidth) * uu.calculate_unit_scale(d.file) * 1000.0


def metrisi(f: Any, prothemata: list[str], prothema_portas: str, pano_apo_porta_mm: float) -> Freatio:
    """Μέτρηση του φρεατίου· ValueError αν δεν βρεθούν θύρες ή στοιχεία φρεατίου."""
    sk = Skini(f)
    portes = sorted(
        (d for d in f.by_type("IfcDoor") if str(d.Name or "").startswith(prothema_portas)),
        key=lambda d: (_onoma(d), d.GlobalId),
    )
    if not portes:
        raise ValueError(f"καμία θύρα ορόφου με πρόθεμα {prothema_portas!r}")
    freatiou = {
        _onoma(e)
        for t in ("IfcWall", "IfcDoor", "IfcColumn")
        for e in f.by_type(t)
        if any(str(e.Name or "").startswith(p) for p in prothemata)
    }
    kouti = sk.bbox(freatiou)
    if kouti is None:
        raise ValueError(f"κανένα στοιχείο φρεατίου με προθέματα {prothemata}")
    cx, cy = float((kouti[0][0] + kouti[1][0]) / 2), float((kouti[0][1] + kouti[1][1]) / 2)

    staseis: list[Stasi] = []
    ypsi_portas: list[tuple[float, float]] = []
    kentra_portas: list[NDArray[np.float64]] = []
    for d in portes:
        bb = sk.bbox({_onoma(d)})
        if bb is None:
            continue
        o = orofos_tou(d)
        staseis.append(
            Stasi(str(o.Name) if o is not None else "—", round(float(bb[0][2]), 1), _onoma(d), _platos_portas(d))
        )
        ypsi_portas.append((float(bb[0][2]), float(bb[1][2])))
        kentra_portas.append((bb[0] + bb[1]) / 2)
    if not staseis:
        raise ValueError("οι θύρες ορόφου δεν έχουν γεωμετρία")
    staseis.sort(key=lambda s: s.stathmi_mm)
    simeioseis: list[str] = []

    # πλευρά θύρας: ο μέσος όρος των κέντρων των θυρών ως προς το κέντρο του φρεατίου
    mk = np.mean(kentra_portas, axis=0)
    dx, dy = float(mk[0] - cx), float(mk[1] - cy)
    if abs(dx) >= abs(dy):
        pleura, axonas_portas = ("+X" if dx > 0 else "-X"), 0
    else:
        pleura, axonas_portas = ("+Y" if dy > 0 else "-Y"), 1

    # καθαρή κάτοψη: ελάχιστο ανά άξονα σε όλες τις στάσεις, στα δύο ύψη και στις τρεις παράλληλες
    anoigma = {0: np.inf, 1: np.inf}
    for z0, z1 in ypsi_portas:
        for z in ((z0 + z1) / 2, z1 + pano_apo_porta_mm):
            for axonas in (0, 1):
                kath = 1 - axonas
                for k in PARALLHLES:
                    p = [cx, cy, z]
                    if k and np.isfinite(anoigma[kath]):
                        p[kath] += k * anoigma[kath]
                    a = sk.aktina((p[0], p[1], p[2]), axonas, +1)
                    b = sk.aktina((p[0], p[1], p[2]), axonas, -1)
                    if a is None or b is None:
                        simeioseis.append(f"ανοιχτό φρεάτιο στον άξονα {'XY'[axonas]} στη στάθμη {z:.0f}")
                        continue
                    anoigma[axonas] = min(anoigma[axonas], a[0] + b[0])
    if not all(np.isfinite(v) for v in anoigma.values()):
        raise ValueError("δεν μετρήθηκε κλειστό φρεάτιο: " + "; ".join(simeioseis))
    W = anoigma[1 - axonas_portas]
    D = anoigma[axonas_portas]

    kato, pano = staseis[0].stathmi_mm, staseis[-1].stathmi_mm
    pit = sk.aktina((cx, cy, kato + EPSILON_MM), 2, -1)
    head = sk.aktina((cx, cy, pano + EPSILON_MM), 2, +1)
    apolixi = orofos_ap = None
    if head is not None:
        z_plakas = pano + EPSILON_MM + head[0]
        z_max = float(sk.hi[:, 2].max()) + 1000.0 if len(sk.hi) else z_plakas
        korifi = sk.aktina((cx, cy, z_max), 2, -1)
        orofoi = [(o, y * 1000.0) for o, y in orofoi_kosmou(f) if y * 1000.0 < z_plakas - EPSILON_MM]
        if korifi is not None and orofoi:
            o, y = orofoi[-1]
            apolixi = round(z_max - korifi[0] - y, 1)
            orofos_ap = str(o.Name)
    else:
        simeioseis.append("καμία πλάκα πάνω από την ανώτερη στάση: headroom και απόληξη δεν μετρήθηκαν")
    if pit is None:
        simeioseis.append("κανένα στοιχείο κάτω από την κατώτερη στάση: το pit δεν μετρήθηκε")
    return Freatio(
        kentro_mm=(round(cx, 1), round(cy, 1)),
        pleura_portas=pleura,
        W_mm=round(W, 1),
        D_mm=round(D, 1),
        staseis=staseis,
        diadromi_mm=round(pano - kato, 1),
        pit_mm=None if pit is None else round(pit[0] - EPSILON_MM, 1),
        pit_stoixeio=None if pit is None else pit[1],
        headroom_mm=None if head is None else round(head[0] + EPSILON_MM, 1),
        headroom_stoixeio=None if head is None else head[1],
        apolixi_mm=apolixi,
        orofos_apolixis=orofos_ap,
        simeioseis=simeioseis,
    )
