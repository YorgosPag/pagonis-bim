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

# Προεπιλογή όταν δεν δίνονται κλάσεις· η εντολή παίρνει την παράμετρο `klaseis_empodion` (ίδια λίστα).
EMPODIA = (
    "IfcWall",
    "IfcColumn",
    "IfcDoor",
    "IfcWindow",
    "IfcSlab",
    "IfcBeam",
    "IfcFooting",
    "IfcCovering",
)
EPSILON_MM = 1.0
BHMA_MESA_MM = 300.0  # αφετηρία του κέντρου μέσα από τη θύρα (χωρίς πηγή· μικρότερο από κάθε θάλαμο)
PARALLHLES = (0.0, -0.4, 0.4)
# πόρτα ανελκυστήρα που γράφτηκε από την anelkystiras-porta (ίδιο όνομα με το `porta.PSET`): χωρίς σώμα, με τη θέση της
PSET_PORTAS = "PAG_PortaAnelkystira"
# τα 12 τρίγωνα κουτιού με κορυφές (για z = 0, h): (0, 0), (x, 0), (x, y), (0, y)
TRIGONA_KOUTIOU = (
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
)  # fmt: skip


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
    # καθαρό D σε κάθε στάση, με τη σειρά των `staseis` (κατακορυφότητα)· None = δεν μετρήθηκε (ανοιχτό φρεάτιο)
    D_ana_stasi_mm: list[float | None] = field(default_factory=list)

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


def _kouti(x0: float, x1: float, y0: float, y1: float, h: float) -> NDArray[np.float64]:
    """Τρίγωνα (12 × 3 × 3) κουτιού στο τοπικό πλαίσιο."""
    v = np.array([(x, y, z) for z in (0.0, h) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    tri: NDArray[np.float64] = v[np.asarray(TRIGONA_KOUTIOU)]
    return tri


def _kouti_portas(d: Any, klimaka_mm: float) -> NDArray[np.float64] | None:
    """Θύρα της anelkystiras-porta (σώμα σβησμένο, φύλλα μέσα στο φρεάτιο): το κουτί του ανοίγματος από το
    ``ObjectPlacement`` (αρχή = κέντρο ανοίγματος στην παρειά προς το φρεάτιο, κάτω πλευρά· +Y προς τον όροφο) και
    το ``PAG_PortaAnelkystira`` (καθαρό άνοιγμα, ύψος, πάχος τοίχου), σε mm κόσμου. None αν λείπει κάτι."""
    import ifcopenshell.util.element as ue
    import ifcopenshell.util.placement as up

    ps = ue.get_psets(d).get(PSET_PORTAS) or {}
    A, H = ps.get("KatharoAnoigma_mm"), ps.get("KatharoYpsos_mm")
    if d.ObjectPlacement is None or not A or not H:
        return None
    T = max(float(ps.get("PachosToixou_mm") or 0.0), EPSILON_MM)  # παλιά έξοδος χωρίς πάχος: λεπτό κουτί στην παρειά
    m = np.asarray(up.get_local_placement(d.ObjectPlacement), dtype=np.float64)
    tri = _kouti(-float(A) / 2, float(A) / 2, 0.0, T, float(H))
    return tri @ m[:3, :3].T + m[:3, 3] * klimaka_mm


def _trigona_meron(f: Any, d: Any) -> NDArray[np.float64] | None:
    """Η ένωση των τριγώνων των μερών της θύρας (IfcRelAggregates), σε mm κόσμου· None αν δεν έχουν γεωμετρία."""
    import ifcopenshell.util.element as ue

    meri = sorted(ue.get_parts(d) or [], key=lambda e: e.id())
    tri = [(v * 1000.0)[t] for _k, (v, t) in sorted(plegmata(f, meri).items())] if meri else []
    return np.concatenate(tri) if tri else None


def trigona_thyras(f: Any, d: Any, klimaka_mm: float) -> NDArray[np.float64] | None:
    """Γεωμετρία θύρας χωρίς δικό της σώμα (ΑΝΕΛ-ΠΟΡΤΑ-02, #515): το κουτί του ανοίγματος αν τη γράφει η
    anelkystiras-porta (``_kouti_portas``), αλλιώς η ένωση των μερών της· None αν δεν έχει καμία."""
    kouti = _kouti_portas(d, klimaka_mm)
    return kouti if kouti is not None else _trigona_meron(f, d)


class Skini:
    """Τα τρίγωνα των εμποδίων σε mm (κόσμος), με το στοιχείο κάθε τριγώνου. Θύρα χωρίς σώμα παίρνει τη γεωμετρία
    της από το ``trigona_thyras`` (ένα κοινό σημείο για τη μέτρηση φρεατίου και πόρτας)· όσες δεν έχουν καμία
    γεωμετρία μένουν στο ``xoris_geometria``."""

    def __init__(self, f: Any, klaseis: tuple[str, ...] = EMPODIA) -> None:
        import ifcopenshell.util.unit as uu

        stoixeia = [e for t in klaseis for e in f.by_type(t)]
        self.stoixeia = {e.id(): e for e in stoixeia}
        tri: list[NDArray[np.float64]] = []
        idia: list[int] = []
        # όλοι οι πυρήνες· ταξινόμηση κατά step id για σταθερή σειρά (ίδιο αποτέλεσμα σε κάθε εκτέλεση)
        ana_id = {k: (v * 1000.0)[t] for k, (v, t) in plegmata(f, stoixeia).items()}
        klimaka_mm = uu.calculate_unit_scale(f) * 1000.0
        self.xoris_geometria: list[Any] = []
        for e in stoixeia:
            if e.id() not in ana_id and e.is_a("IfcDoor"):
                t_thyras = trigona_thyras(f, e, klimaka_mm)
                if t_thyras is None:
                    self.xoris_geometria.append(e)
                else:
                    ana_id[e.id()] = t_thyras
        for k, t in sorted(ana_id.items()):
            tri.append(t)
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


def xoris_geometria(d: Any) -> str:
    """Το εύρημα για θύρα ορόφου χωρίς καμία γεωμετρία (ούτε σώμα, ούτε θέση πόρτας ανελκυστήρα, ούτε μέρη)."""
    o = orofos_tou(d)
    return (
        f"{o.Name if o is not None else '—'} ({_onoma(d)}): θύρα χωρίς γεωμετρία "
        "(ούτε σώμα, ούτε θέση πόρτας ανελκυστήρα, ούτε μέρη): η στάση δεν μετρήθηκε"
    )


def _platos_portas(d: Any) -> float | None:
    if getattr(d, "OverallWidth", None) is None:
        return None
    import ifcopenshell.util.unit as uu

    return float(d.OverallWidth) * uu.calculate_unit_scale(d.file) * 1000.0


def _afetiria(
    bb: tuple[NDArray[np.float64], NDArray[np.float64]], axonas: int, fora: int
) -> tuple[float, float, float]:
    """Σημείο `BHMA_MESA_MM` έξω από την παρειά της θύρας προς τη `fora` του άξονα, στο μέσο του πλάτους της, 1 mm
    πάνω από την κάτω πλευρά της."""
    p = [float((bb[0][0] + bb[1][0]) / 2), float((bb[0][1] + bb[1][1]) / 2), float(bb[0][2]) + EPSILON_MM]
    p[axonas] = float(bb[1][axonas] if fora > 0 else bb[0][axonas]) + fora * BHMA_MESA_MM
    return p[0], p[1], p[2]


def _pleura(sk: Skini, bb: tuple[NDArray[np.float64], NDArray[np.float64]]) -> tuple[int, int]:
    """(άξονας κάθετος στον τοίχο της θύρας, φορά προς το φρεάτιο) για την κατώτερη στάση. Άξονας = η μικρότερη
    διάσταση της θύρας σε κάτοψη (πάχος)· φρεάτιο = η πλευρά όπου η ακτίνα προς τα πάνω πάει πιο μακριά (μέσα στο
    φρεάτιο δεν υπάρχουν πλάκες ορόφων, στο πλατύσκαλο υπάρχει η πλάκα του επόμενου ορόφου)."""
    ekt = bb[1] - bb[0]
    axonas = 0 if ekt[0] <= ekt[1] else 1
    mikos = {}
    for fora in (+1, -1):
        r = sk.aktina(_afetiria(bb, axonas, fora), 2, +1)
        mikos[fora] = np.inf if r is None else r[0]
    return axonas, (+1 if mikos[+1] >= mikos[-1] else -1)


def _kentro(
    sk: Skini,
    bb: tuple[NDArray[np.float64], NDArray[np.float64]],
    axonas: int,
    pleura: int,
    pano_apo_porta_mm: float,
) -> tuple[float, float]:
    """Κέντρο της καθαρής κάτοψης: αφετηρία `BHMA_MESA_MM` μέσα από την εσωτερική παρειά της θύρας (`pleura` −1 όταν η
    θύρα είναι στη μείον πλευρά του άξονα), πάνω από το πρέκι· μετά δύο φορές μέσο των ακτίνων ±X / ±Y."""
    x, y, _ = _afetiria(bb, axonas, -pleura)
    p = [x, y]
    # πάνω από το πρέκι: στο ύψος της θύρας η ακτίνα στον άξονά της περνά από τον αρμό των φύλλων (θύρα 2 φύλλων)
    z = float(bb[1][2]) + pano_apo_porta_mm
    for _ in range(2):
        for ax in (0, 1):
            a = sk.aktina((p[0], p[1], z), ax, +1)
            b = sk.aktina((p[0], p[1], z), ax, -1)
            if a is not None and b is not None:
                p[ax] += (a[0] - b[0]) / 2
    return p[0], p[1]


def metrisi(
    f: Any,
    prothemata: list[str],
    prothema_portas: str,
    pano_apo_porta_mm: float,
    klaseis: tuple[str, ...] = EMPODIA,
) -> Freatio:
    """Μέτρηση του φρεατίου· ValueError αν δεν βρεθούν θύρες ή στοιχεία φρεατίου."""
    sk = Skini(f, klaseis)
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
    if sk.bbox(freatiou) is None:
        raise ValueError(f"κανένα στοιχείο φρεατίου με προθέματα {prothemata}")

    staseis: list[Stasi] = []
    portes_bb: list[tuple[NDArray[np.float64], NDArray[np.float64]]] = []
    simeioseis: list[str] = []
    for d in portes:
        bb = sk.bbox({_onoma(d)})
        if bb is None:  # ποτέ σιωπηλά: η στάση λείπει από τη μέτρηση
            simeioseis.append(xoris_geometria(d))
            continue
        o = orofos_tou(d)
        platos = _platos_portas(d)
        if platos is None:  # χωρίς OverallWidth: η μεγαλύτερη οριζόντια διάσταση της γεωμετρίας της θύρας
            platos = round(float(max(bb[1][0] - bb[0][0], bb[1][1] - bb[0][1])), 1)
        staseis.append(Stasi(str(o.Name) if o is not None else "—", round(float(bb[0][2]), 1), _onoma(d), platos))
        portes_bb.append(bb)
    if not staseis:
        raise ValueError("οι θύρες ορόφου δεν έχουν γεωμετρία: " + "; ".join(simeioseis))
    staseis.sort(key=lambda s: s.stathmi_mm)
    portes_bb.sort(key=lambda b: float(b[0][2]))

    # πλευρά θύρας και κέντρο: όχι από το κουτί των στοιχείων (περιλαμβάνει ό,τι εξέχει, π.χ. τοιχεία πλατύσκαλου,
    # και το κέντρο του μπορεί να πέσει μέσα σε τοίχο) αλλά από τις θύρες και ακτίνες (`_pleura`, `_kentro`)
    axonas_portas, fora_freatiou = _pleura(sk, portes_bb[0])
    pleura = ("-" if fora_freatiou > 0 else "+") + "XY"[axonas_portas]
    cx, cy = _kentro(sk, portes_bb[len(portes_bb) // 2], axonas_portas, -fora_freatiou, pano_apo_porta_mm)

    # καθαρή κάτοψη: ελάχιστο ανά άξονα σε όλες τις στάσεις, στα δύο ύψη και στις τρεις παράλληλες. Ακτίνα χωρίς
    # εμπόδιο (π.χ. από τον αρμό θύρας 2 φύλλων) δεν μετρά· σημείωση μόνο αν σε μια στάση ένας άξονας μείνει αμέτρητος.
    anoigma = {0: np.inf, 1: np.inf}
    D_ana_stasi: list[float | None] = []
    for bb, stasi in zip(portes_bb, staseis, strict=True):  # και οι δύο ταξινομημένες κατά κάτω στάθμη
        z0, z1, st = float(bb[0][2]), float(bb[1][2]), stasi.orofos
        metrithike = {0: False, 1: False}
        d_stasis = np.inf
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
                        continue
                    metrithike[axonas] = True
                    anoigma[axonas] = min(anoigma[axonas], a[0] + b[0])
                    if axonas == axonas_portas:
                        d_stasis = min(d_stasis, a[0] + b[0])
        D_ana_stasi.append(round(float(d_stasis), 1) if np.isfinite(d_stasis) else None)
        for axonas, ok in metrithike.items():
            if not ok:
                simeioseis.append(f"ανοιχτό φρεάτιο στον άξονα {'XY'[axonas]} στη στάση {st}")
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
        D_ana_stasi_mm=D_ana_stasi,
    )
