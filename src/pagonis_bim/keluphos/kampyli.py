"""ΘΚΕ-02 / Κ4 (#188): καμπύλο τμήμα και αρμοί λαμελών (THKE-LAMELA-ARMOS) — καθαρός έλεγχος σε τρίγωνα.

Καμπύλη: ομάδα κατακόρυφων δειγμάτων υποστρώματος με μόνωση κοντά, κύκλος Kåsa στην κάτοψη (δύο περάσματα με
αποκοπή ακραίων), αποδοχή όταν RMS ≤ KAMPYLI_RMS_M, άνοιγμα ≥ KAMPYLI_ANOIGMA_DEG και
KAMPYLI_R_MIN_M ≤ R ≤ KAMPYLI_R_MAX_M. Πάχος t: διάμεσος της ακτινικής έκτασης της μόνωσης από το υπόστρωμα.
Αρμός: συνεχόμενα σημεία (ανά ARMOS_VIMA_M κατά το τόξο) εκτός μόνωσης, μεταξύ μόνωσης, σε μήκος τόξου
> ARMOS_MAX_M, σε τρεις ακτίνες (R + 0,1t, 0,5t, 0,9t) και ύψη ανά VIMA_M. Η ανοχή 2 χιλ. είναι ανοχή του
μοντέλου, όχι τιμή προτύπου (EAE ETICS §10.2.1: «χωρίς αρμό»· ο αριθμός για τον αφρό είναι του εθνικού κανόνα).
Κενό πλατύτερο από ARMOS_PLATOS_ORIO_M δεν είναι αρμός λαμελών (είναι κενό μόνωσης, THKE-KENO).
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray

from .akalypto import MAX_NZ
from .elegxos import (
    _EPS,
    AKTINA_M,
    VIMA_M,
    Pinakas,
    Stoixeio,
    _kathetoi,
    _thesi,
    aktina_xtypa,
    deigmata,
    mesa_se,
    perioxes_me_deiktes,
)

KAMPYLI_RMS_M = 0.01
KAMPYLI_ANOIGMA_DEG = 30.0
KAMPYLI_R_MIN_M = 0.5
KAMPYLI_R_MAX_M = 30.0
ARMOS_MAX_M = 0.002
ARMOS_VIMA_M = 0.002
ARMOS_PLATOS_ORIO_M = 0.05
ARMOS_AKRIVEIA_M = 0.00025
ARMOS_PARATHYRO_M = 0.06
AKTINES = (0.1, 0.5, 0.9)
V_DIAFORA_MM = 1.0
_MIN_DEIGMATA = 12
_ELAXISTO_PAXOS_M = 0.01
_KOLLISI_M = 0.012  # η μόνωση ξεκινά ως τόσο από το υπόστρωμα (επίπεδη λαμέλα σε καμπύλη: ως το βέλος)
_MEGISTO_PAXOS_M = 0.5
# Μέτρηση πάχους μόνωσης (`_paxos`): βήμα κατά την ακτίνα και πλήθος γωνιών· ανάλυση μέτρησης, χωρίς πηγή (ΠΑΡ-01, #366)
PAXOS_VIMA_M = 0.001
PAXOS_GONIES = 40


def _kyklos(xy: Pinakas) -> tuple[Pinakas, float] | None:
    """Κύκλος ελαχίστων τετραγώνων (Kåsa): (κέντρο, R) ή None αν εκφυλίζεται (ευθεία)."""
    k0 = xy.mean(axis=0)
    q = xy - k0
    a = np.column_stack([2.0 * q, np.ones(len(q))])
    b = (q**2).sum(axis=1)
    try:
        x, *_ = np.linalg.lstsq(a, b, rcond=None)
    except np.linalg.LinAlgError:  # pragma: no cover - εκφυλισμένα δεδομένα
        return None
    r2 = float(x[2] + x[0] ** 2 + x[1] ** 2)
    if not np.isfinite(r2) or r2 <= 0:
        return None
    return np.array([x[0], x[1]]) + k0, float(np.sqrt(r2))


def _anoigma(fi: NDArray[np.float64]) -> tuple[float, float]:
    """(γωνία έναρξης σε rad, άνοιγμα σε rad): το συμπλήρωμα του μεγαλύτερου κενού των γωνιών ``fi``."""
    s = np.sort(fi % (2 * np.pi))
    kena = np.diff(np.concatenate([s, [s[0] + 2 * np.pi]]))
    j = int(kena.argmax())
    return float(s[(j + 1) % len(s)]), float(2 * np.pi - kena[j])


def _simeia(kentro: Pinakas, ro: float, fi: NDArray[np.float64], z: float) -> Pinakas:
    return np.column_stack([kentro[0] + ro * np.cos(fi), kentro[1] + ro * np.sin(fi), np.full(len(fi), z)])


def _mesa(p: Pinakas, monoseis: list[Stoixeio]) -> NDArray[np.bool_]:
    return mesa_se(p, monoseis) >= 0


def _paxos(
    kentro: Pinakas,
    r: float,
    pr: int,
    f0: float,
    anoigma: float,
    zz: tuple[float, float],
    monoseis: list[Stoixeio],
    vima: float = PAXOS_VIMA_M,
    gonies: int = PAXOS_GONIES,
) -> float:
    """Πάχος t: διάμεσος του μήκους της συνεχόμενης μόνωσης κατά την ακτίνα, από το υπόστρωμα προς τα έξω."""
    if vima <= 0 or gonies < 1:
        raise ValueError("paxos_vima_m > 0 και paxos_gonies ≥ 1")
    fi = f0 + anoigma * (np.arange(gonies) + 0.5) / gonies
    zs = np.linspace(zz[0], zz[1], 5)[1:-1]
    dd = np.arange(vima / 2, _MEGISTO_PAXOS_M, vima)
    p = np.concatenate([_simeia(kentro, r + pr * d, fi, float(z)) for z in zs for d in dd])
    mes = _mesa(p, monoseis).reshape(len(zs), len(dd), len(fi))
    arxi = int(_KOLLISI_M / vima) + 1
    timi: list[float] = []
    for iz in range(len(zs)):
        for j in range(len(fi)):
            col = mes[iz, :, j]
            mp = np.nonzero(col[:arxi])[0]
            if not len(mp):
                continue  # εκεί δεν είναι κολλημένη μόνωση (π.χ. αρμός)
            i0 = int(mp[0])
            ex = np.nonzero(~col[i0:])[0]
            i1 = i0 + (int(ex[0]) if len(ex) else len(col) - i0)
            timi.append((i1 - i0) * vima)
    return float(np.median(timi)) if timi else 0.0


def _lakoyves(mes: NDArray[np.bool_]) -> list[tuple[int, int]]:
    """Συνεχόμενα False (a, b) ΜΕΤΑΞΥ δύο True· μόνο όσα έχουν μήκος τόξου > ARMOS_MAX_M."""
    idx = np.nonzero(mes)[0]
    if len(idx) < 2:
        return []
    seg = ~mes[idx[0] : idx[-1] + 1]
    d = np.diff(np.concatenate(([0], seg.astype(np.int8), [0])))
    ar = np.nonzero(d == 1)[0] + idx[0]
    te = np.nonzero(d == -1)[0] - 1 + idx[0]
    return [(int(a), int(b)) for a, b in zip(ar, te, strict=True) if (b - a + 1) * ARMOS_VIMA_M > ARMOS_MAX_M]


def _platos(kentro: Pinakas, ro: float, f_kentro: float, z: float, monoseis: list[Stoixeio]) -> float:
    """Πλάτος (m) του κενού γύρω από τη γωνία ``f_kentro``· 0 αν το σημείο είναι μέσα σε μόνωση."""
    n = int(ARMOS_PARATHYRO_M / ARMOS_AKRIVEIA_M)
    fi = f_kentro + (np.arange(-n, n + 1) * ARMOS_AKRIVEIA_M) / ro
    mes = _mesa(_simeia(kentro, ro, fi, z), monoseis)
    exo = np.nonzero(~mes)[0]
    if not len(exo):
        return 0.0
    j = int(exo[np.abs(exo - n).argmin()])
    a = j
    while a > 0 and not mes[a - 1]:
        a -= 1
    b = j
    while b < len(mes) - 1 and not mes[b + 1]:
        b += 1
    return float((b - a + 1) * ARMOS_AKRIVEIA_M)


def _platos_lamelas(s: Stoixeio, kentro: Pinakas, pr: float, r: float) -> float:
    """Πλάτος χορδής της εσωτερικής όψης μιας επίπεδης λαμέλας (m)."""
    v = s.tri.reshape(-1, 3)[:, :2] - kentro
    fi = np.arctan2(v[:, 1], v[:, 0])
    f0, an = _anoigma(fi)
    fm = f0 + an / 2
    u = np.array([np.cos(fm), np.sin(fm)])
    t = np.array([-u[1], u[0]])
    a, b = v @ u, v @ t
    eso = a <= a.min() + 0.002 if pr > 0 else a >= a.max() - 0.002
    return float(b[eso].max() - b[eso].min())


def _kampyli_apo_omada(
    s: Stoixeio, p: Pinakas, nn: Pinakas
) -> tuple[Pinakas, float, float, float, float, float, float, int] | None:
    """(κέντρο, R, RMS, f0, άνοιγμα, z_κάτω, z_πάνω, πρόσημο) ή None αν η ομάδα δεν είναι κύκλος."""
    if len(p) < _MIN_DEIGMATA:
        return None
    ok = np.ones(len(p), dtype=bool)
    k = None
    for _ in range(2):
        k = _kyklos(p[ok, :2])
        if k is None or k[1] > 10 * KAMPYLI_R_MAX_M:
            return None
        d = p[:, :2] - k[0]
        dist = np.linalg.norm(d, axis=1)
        nh = (
            nn[:, :2]
            / np.where(np.linalg.norm(nn[:, :2], axis=1) > 1e-9, np.linalg.norm(nn[:, :2], axis=1), 1.0)[:, None]
        )
        radiaki = np.abs((d / np.where(dist > 1e-9, dist, 1.0)[:, None] * nh).sum(axis=1))
        ok = (np.abs(dist - k[1]) <= 0.02) & (radiaki >= 0.9)
        if ok.sum() < 0.8 * len(p):
            return None
    assert k is not None
    kentro, r = k
    d = p[ok, :2] - kentro
    dist = np.linalg.norm(d, axis=1)
    rms = float(np.sqrt(np.mean((dist - r) ** 2)))
    f0, an = _anoigma(np.arctan2(d[:, 1], d[:, 0]))
    pr = 1 if float(((nn[ok, :2] * d).sum(axis=1)).mean()) > 0 else -1
    if not (rms <= KAMPYLI_RMS_M and np.degrees(an) >= KAMPYLI_ANOIGMA_DEG and KAMPYLI_R_MIN_M <= r <= KAMPYLI_R_MAX_M):
        return None
    return kentro, r, rms, f0, an, float(p[ok, 2].min()), float(p[ok, 2].max()), pr


def kampyles(
    st: list[Stoixeio],
    monoseis: list[Stoixeio],
    *,
    paxos_vima_m: float = PAXOS_VIMA_M,
    paxos_gonies: int = PAXOS_GONIES,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """(kampyles, lameles, evrimata THKE-LAMELA-ARMOS). Μόνο έλεγχος, καμία διόρθωση."""
    ypostromata = sorted((s for s in st if s.ypostroma and not s.monosi and not s.provolos), key=lambda x: x.kleidi)
    if not monoseis or not ypostromata:
        return [], [], []
    tri_mon = np.concatenate([s.tri for s in monoseis])
    kamp: list[dict[str, Any]] = []
    lam: list[dict[str, Any]] = []
    evr: list[dict[str, Any]] = []
    for s in ypostromata:
        n, _ = _kathetoi(s.tri)
        m = np.abs(n[:, 2]) <= MAX_NZ
        if not m.any():
            continue
        p, w, ti = deigmata(s.tri[m], VIMA_M)
        nn = n[m][ti]
        o = p + nn * _EPS
        konta = _mesa(o, monoseis) | aktina_xtypa(o, nn, tri_mon, AKTINA_M)
        p, w, nn = p[konta], w[konta], nn[konta]
        if len(p) < _MIN_DEIGMATA:
            continue
        for _emv, _k, idx in perioxes_me_deiktes(p, w):
            apo = _kampyli_apo_omada(s, p[idx], nn[idx])
            if apo is None:
                continue
            kentro, r, rms, f0, an, z0, z1, pr = apo
            t = _paxos(kentro, r, pr, f0, an, (z0, z1), monoseis, paxos_vima_m, paxos_gonies)
            kd: dict[str, Any] = {
                "global_ids": [s.kleidi],
                "R_m": round(r, 3),
                "kentro_m": [round(float(kentro[0]), 3) + 0.0, round(float(kentro[1]), 3) + 0.0],
                "anoigma_moires": round(float(np.degrees(an)), 1),
                "z_apo_m": round(z0, 3) + 0.0,
                "z_eos_m": round(z1, 3) + 0.0,
                "morfi": "kyrti" if pr > 0 else "koili",
                "rms_mm": round(rms * 1000, 1),
                "paxos_monosis_m": round(t, 3),
            }
            ik = len(kamp)
            kamp.append(kd)
            if t < _ELAXISTO_PAXOS_M:
                continue
            lam += _lameles_kampylis(ik, monoseis, kentro, r, pr, f0, an, z0, z1)
            evr += _armoi(s, monoseis, kentro, r, pr, f0, an, z0, z1, t)
    lam.sort(key=lambda x: (x["kampyli"], x["global_id"]))
    return kamp, lam, evr


def _lameles_kampylis(
    ik: int, monoseis: list[Stoixeio], kentro: Pinakas, r: float, pr: int, f0: float, an: float, z0: float, z1: float
) -> list[dict[str, Any]]:
    res: list[dict[str, Any]] = []
    for mo in monoseis:
        v = mo.tri.reshape(-1, 3)
        d = v[:, :2] - kentro
        ro = np.linalg.norm(d, axis=1)
        q = pr * (ro - r)
        fi = (np.arctan2(d[:, 1], d[:, 0]) - f0) % (2 * np.pi)
        mesa = (q >= -0.01) & (q <= _MEGISTO_PAXOS_M) & ((fi <= an + 0.05) | (fi >= 2 * np.pi - 0.05))
        if mesa.sum() < 4 or v[:, 2].max() < z0 or v[:, 2].min() > z1:
            continue
        pl = _platos_lamelas(mo, kentro, pr, r)
        if pl <= 0 or pl >= 2 * r:
            continue
        res.append(
            {
                "global_id": mo.kleidi,
                "kampyli": ik,
                "platos_mm": round(pl * 1000, 1),
                "velos_mm": round((r - float(np.sqrt(r * r - (pl / 2) ** 2))) * 1000, 2),
            }
        )
    return res


def _armoi(
    s: Stoixeio,
    monoseis: list[Stoixeio],
    kentro: Pinakas,
    r: float,
    pr: int,
    f0: float,
    an: float,
    z0: float,
    z1: float,
    t: float,
) -> list[dict[str, Any]]:
    ros = [r + pr * f * t for f in AKTINES]
    nf = [int(an * ro / ARMOS_VIMA_M) + 1 for ro in ros]
    zs = np.arange(z0 + VIMA_M / 2, z1, VIMA_M) if z1 - z0 > VIMA_M else np.array([(z0 + z1) / 2])
    lakoyves: list[tuple[float, int, float]] = []  # (γωνία κέντρου σε rad, ακτίνα k, z)
    for k, ro in enumerate(ros):
        fi = f0 + np.arange(nf[k]) * ARMOS_VIMA_M / ro
        for z in zs:
            for a, b in _lakoyves(_mesa(_simeia(kentro, ro, fi, float(z)), monoseis)):
                platos = (b - a + 1) * ARMOS_VIMA_M
                if platos <= ARMOS_PLATOS_ORIO_M:
                    lakoyves.append((float(f0 + (a + b) / 2 * ARMOS_VIMA_M / ro), k, float(z)))
    lakoyves.sort()
    omades: list[list[tuple[float, int, float]]] = []
    for lk in lakoyves:
        if omades and (lk[0] - omades[-1][-1][0]) * r <= 0.01:
            omades[-1].append(lk)
        else:
            omades.append([lk])
    evr: list[dict[str, Any]] = []
    for om in omades:
        fc = float(np.median([x[0] for x in om]))
        zl = [x[2] for x in om]
        zlo, zhi = max(min(zl) - VIMA_M / 2, z0), min(max(zl) + VIMA_M / 2, z1)
        zm = float(np.median(zl))
        pl = [_platos(kentro, ro, fc, zm, monoseis) * 1000 for ro in ros]
        typos = "V" if pl[2] - pl[0] >= V_DIAFORA_MM else "isio"
        akra = np.vstack(
            [
                _simeia(kentro, ros[1], np.array([fc + sg * (max(pl[1], 3.0) / 2000 + 0.001) / ros[1]]), zm)
                for sg in (-1, 1)
            ]
        )
        gids = sorted({monoseis[i].kleidi for i in mesa_se(akra, monoseis) if i >= 0}) or [s.kleidi]
        mpl = float(np.mean(pl)) / 1000
        thesi = _simeia(kentro, ros[1], np.array([fc]), (zlo + zhi) / 2)[0]
        fmoires = float(np.degrees(fc - f0))
        evr.append(
            {
                "kodikos": "THKE-LAMELA-ARMOS",
                "global_ids": gids[:2],
                "thesi_m": _thesi(thesi),
                "emvado_m2": None,
                "ogkos_m3": round(mpl * t * (zhi - zlo), 6),
                "keimeno": (
                    f"αρμός {typos} μεταξύ λαμελών σε καμπύλη R = {r:.2f} m, "
                    f"πλάτος {pl[0]:.1f} / {pl[1]:.1f} / {pl[2]:.1f} χιλ. "
                    f"στο 0,1t / 0,5t / 0,9t (t = {t * 1000:.0f} χιλ.), ύψος {zlo:.2f}–{zhi:.2f} m"
                ),
                "armos": {
                    "typos": typos,
                    "gonia_moires": round(fmoires, 1),
                    "z_apo_m": round(zlo, 3) + 0.0,
                    "z_eos_m": round(zhi, 3) + 0.0,
                    "platos_mm": [round(x, 1) for x in pl],
                },
            }
        )
    return evr
