"""ΦΩΤ-02: σκιές από αδιαφανή στοιχεία στον υπολογισμό φωτισμού σημείο προς σημείο.

Μια πηγή δεν μετρά σε ένα σημείο όταν η ευθεία πηγή → σημείο κόβει τρίγωνο εμποδίου. Χωρίς αυτό, το φωτιστικό ενός
ορόφου «φωτίζει» και τους από κάτω μέσα από την πλάκα. Εμπόδια = οι κλάσεις IFC της παραμέτρου ``empodia``. Δεν
σκιάζουν από προεπιλογή: κάγκελα και τζάμια (διαπερατά, το IFC δεν λέει πόσο) και ``IfcCovering`` (θα έκρυβε τα
χωνευτά φωτιστικά ψευδοροφής και τον κάναβο κάτω από την τελική στρώση).

Μέσα / έξω από στερεό: αριθμός περιέλιξης (στερεά γωνία / 4π), ανά στοιχείο: 1 = μέσα, 0 = έξω. Ακριβώς πάνω
στην όψη ο αριθμός είναι ασταθής (0 ή 1), γι' αυτό «μέσα» είναι το σημείο που απέχει από κάθε όψη.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np

from ..limnasmata.exagogi import trigona

# Προεπιλογή χωρίς πηγή: οι κλάσεις των συνηθισμένων αδιαφανών στοιχείων· αλλάζει με --empodia.
EMPODIA = ("IfcBeam", "IfcColumn", "IfcRampFlight", "IfcRoof", "IfcSlab", "IfcStairFlight", "IfcWall")
MESA = 0.5  # αριθμός περιέλιξης πάνω από τον οποίο το σημείο είναι μέσα
ANYPSOSI_M = 0.005  # το σημείο ανεβαίνει λίγο, ώστε να μην το κόβει η ίδια του η επιφάνεια
_ANOXI_M = 1e-3  # πιο κοντά από τόσο σε όψη, το σημείο δεν λογίζεται μέσα στο στερεό
# Όψη τόσο κοντά στην πηγή (κολλημένη ή λίγο βυθισμένη) δεν την κόβει· οι άλλες όψεις του στερεού την κόβουν κανονικά.
# Μεγαλύτερο από το _ANOXI_M, ώστε να μη μένει κενό ανάμεσα σε «στην όψη» και «μέσα».
_ANOXI_OPSIS_M = 2 * _ANOXI_M
_GYRO = _ANOXI_M * np.vstack([np.eye(3), -np.eye(3)])  # έξι μετατοπίσεις γύρω από το σημείο
_MEGISTA_ZEYGH = 500_000  # σημεία × τρίγωνα ανά βήμα (όριο μνήμης)


@dataclass(frozen=True)
class Empodio:
    global_id: str
    trigona: np.ndarray  # (T, 3, 3) σε μέτρα

    @property
    def orio(self) -> tuple[np.ndarray, np.ndarray]:
        return self.trigona.min(axis=(0, 1)), self.trigona.max(axis=(0, 1))


def _goneas(e: Any) -> Any | None:
    for r in getattr(e, "Decomposes", None) or ():
        return r.RelatingObject
    return None


def _einai_meros(e: Any, klaseis: Iterable[str]) -> bool:
    """Αληθές αν κάποιος πρόγονος του ``IfcBuildingElementPart`` είναι εμπόδιο (π.χ. στρώση τοίχου)."""
    p = _goneas(e)
    while p is not None:
        if any(p.is_a(k) for k in klaseis):
            return True
        p = _goneas(p)
    return False


def empodia_ifc(f: Any, klaseis: Iterable[str], anafores: list[str]) -> list[Empodio]:
    """Τα εμπόδια του μοντέλου με σειρά GlobalId. Στοιχείο χωρίς σχήμα και χωρίς μέρη γράφεται στις αναφορές."""
    klaseis = sorted(set(klaseis))
    stoixeia: dict[int, Any] = {}
    for k in klaseis:
        try:
            vrethikan = f.by_type(k)
        except RuntimeError as sfalma:
            raise ValueError(f"άγνωστη κλάση IFC στα εμπόδια: «{k}»") from sfalma
        stoixeia.update((e.id(), e) for e in vrethikan if e.is_a("IfcElement"))
    stoixeia.update((e.id(), e) for e in f.by_type("IfcBuildingElementPart") if _einai_meros(e, klaseis))
    seira = sorted(stoixeia.values(), key=lambda e: str(e.GlobalId))
    trig = trigona(f, seira)
    ap = []
    for e in seira:
        t = trig.get(e.id())
        if t:
            ap.append(Empodio(str(e.GlobalId), np.asarray(t, dtype=float).reshape(-1, 3, 3)))
        elif not getattr(e, "IsDecomposedBy", None):
            anafores.append(f"FOT-EMPODIO-XORIS-SXHMA {e.GlobalId}: {e.is_a()} χωρίς γεωμετρία, δεν σκιάζει")
    return ap


def perieliksi(simeia: np.ndarray, trig: np.ndarray) -> np.ndarray:
    """|Αριθμός περιέλιξης| κάθε σημείου ως προς το πλέγμα (Van Oosterom & Strackee 1983)."""
    ap = np.zeros(len(simeia))
    for i, p in enumerate(simeia):
        a, b, c = (trig[:, k] - p for k in range(3))
        la, lb, lc = (np.linalg.norm(x, axis=1) for x in (a, b, c))
        arithmitis = np.einsum("ij,ij->i", a, np.cross(b, c))
        paronomastis = (
            la * lb * lc
            + np.einsum("ij,ij->i", a, b) * lc
            + np.einsum("ij,ij->i", b, c) * la
            + np.einsum("ij,ij->i", c, a) * lb
        )
        ap[i] = abs(float(np.sum(2.0 * np.arctan2(arithmitis, paronomastis)))) / (4.0 * math.pi)
    return ap


def mesa_se(simeia: np.ndarray, e: Empodio) -> np.ndarray:
    """Ποια σημεία είναι μέσα στο στερεό (όχι πάνω στην όψη του)."""
    kato, pano = e.orio
    ypopsifia = np.all((simeia >= kato) & (simeia <= pano), axis=1)
    for metatopisi in _GYRO:
        if ypopsifia.any():
            ypopsifia[ypopsifia] = perieliksi(simeia[ypopsifia] + metatopisi, e.trigona) > MESA
    return ypopsifia


def kovetai(pigi: np.ndarray, simeia: np.ndarray, empodia: Iterable[Empodio]) -> np.ndarray:
    """Για κάθε σημείο: κόβει κάποιο εμπόδιο την ευθεία από την πηγή; (Möller–Trumbore, και από τις δύο όψεις)"""
    ap = np.zeros(len(simeia), dtype=bool)
    if len(simeia) == 0:
        return ap
    kato = np.minimum(simeia.min(axis=0), pigi)
    pano = np.maximum(simeia.max(axis=0), pigi)
    for e in empodia:
        t_kato, t_pano = e.trigona.min(axis=1), e.trigona.max(axis=1)
        trig = e.trigona[np.all((t_pano >= kato) & (t_kato <= pano), axis=1)]
        vima = max(1, _MEGISTA_ZEYGH // len(simeia))
        for arxi in range(0, len(trig), vima):
            ap |= _tomes(pigi, simeia, trig[arxi : arxi + vima])
    return ap


def _tomes(pigi: np.ndarray, simeia: np.ndarray, trig: np.ndarray) -> np.ndarray:
    d = simeia - pigi  # (N, 3)
    e1, e2 = trig[:, 1] - trig[:, 0], trig[:, 2] - trig[:, 0]
    s = pigi - trig[:, 0]
    n = np.cross(e1, e2)
    makria = np.abs(np.einsum("ti,ti->t", n, s)) > _ANOXI_OPSIS_M * np.linalg.norm(n, axis=1)
    h = np.cross(d[:, None, :], e2[None, :, :])
    q = np.cross(s, e1)
    det = np.einsum("nti,ti->nt", h, e1)
    orthi = np.abs(det) > 1e-12
    anti = 1.0 / np.where(orthi, det, 1.0)
    u = np.einsum("nti,ti->nt", h, s) * anti
    v = (d @ q.T) * anti
    t = np.einsum("ti,ti->t", e2, q)[None, :] * anti
    xtypa = orthi & makria & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 0.0) & (t < 1.0)
    apotelesma: np.ndarray = xtypa.any(axis=1)
    return apotelesma
