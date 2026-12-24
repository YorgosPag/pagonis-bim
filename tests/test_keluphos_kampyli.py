"""ΘΚΕ-02 / Κ4 (#188): καμπύλο τμήμα και αρμοί λαμελών (THKE-LAMELA-ARMOS), πάνω σε συνθετικά τρίγωνα."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from pagonis_bim.keluphos import Stoixeio, elegxos, epikyrosi, exagogi
from pagonis_bim.keluphos.kampyli import kampyles
from test_keluphos import FYLLO_KOMMENO, PLAKA, STYLOS, ftiaxe

R = 2.0
Y = 3.0
T = 0.1


def _prisma(poly: list[tuple[float, float]], z0: float, z1: float) -> NDArray[np.float64]:
    """Κυρτό πρίσμα (ΑΝΤΙΩΡΟΔΡΟΜΗ πολυγωνική βάση)· κανονικές προς τα έξω."""
    n = len(poly)
    tri: list[list[list[float]]] = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        tri += [[[*a, z0], [*b, z0], [*b, z1]], [[*a, z0], [*b, z1], [*a, z1]]]
    for i in range(1, n - 1):
        tri += [[[*poly[0], z1], [*poly[i], z1], [*poly[i + 1], z1]]]
        tri += [[[*poly[0], z0], [*poly[i + 1], z0], [*poly[i], z0]]]
    return np.asarray(tri, dtype=np.float64)


def _toxo(n: int, f_telos: float) -> NDArray[np.float64]:
    """Δακτυλιοειδής τομέας r ∈ [1,8, 2,0] για γωνίες 0…f_telos, n ευθύγραμμα τμήματα (υπόστρωμα)."""
    f = np.linspace(0.0, f_telos, n + 1)
    ex = [(R * math.cos(x), R * math.sin(x)) for x in f]
    es = [((R - 0.2) * math.cos(x), (R - 0.2) * math.sin(x)) for x in f]
    tri: list[list[list[float]]] = []
    for i in range(n):
        tri += [[[*ex[i], 0], [*ex[i + 1], 0], [*ex[i + 1], Y]], [[*ex[i], 0], [*ex[i + 1], Y], [*ex[i], Y]]]
        tri += [[[*es[i + 1], 0], [*es[i], 0], [*es[i], Y]], [[*es[i + 1], 0], [*es[i], Y], [*es[i + 1], Y]]]
        for z, sg in ((Y, 1), (0, -1)):
            a, b, c, d = es[i], ex[i], ex[i + 1], es[i + 1]
            if sg > 0:
                tri += [[[*a, z], [*b, z], [*c, z]], [[*a, z], [*c, z], [*d, z]]]
            else:
                tri += [[[*a, z], [*c, z], [*b, z]], [[*a, z], [*d, z], [*c, z]]]
    for i, sg in ((0, 1), (n, -1)):
        a, b = es[i], ex[i]
        z = [[[*a, 0], [*b, 0], [*b, Y]], [[*a, 0], [*b, Y], [*a, Y]]]
        tri += z if sg < 0 else [[t[0], t[2], t[1]] for t in z]
    return np.asarray(tri, dtype=np.float64)


def _lamela(f: float, hmiplatos: float, t: float = T) -> NDArray[np.float64]:
    """Επίπεδη λαμέλα πάχους t, εφαπτόμενη στον κύκλο R στη γωνία f (εσωτερική όψη = χορδή)."""
    u = np.array([math.cos(f), math.sin(f)])
    v = np.array([-u[1], u[0]])
    ang = [(R, -hmiplatos), (R + t, -hmiplatos), (R + t, hmiplatos), (R, hmiplatos)]
    return _prisma([tuple(a * u + b * v) for a, b in ang], 0.0, Y)


def _ypostroma(n: int = 180) -> Stoixeio:
    return Stoixeio("S", _toxo(n, math.pi), stereo=True, ypostroma=True, empodio=True, ektos=True)


def _lameles(arithmos: int = 20, sygkolli: bool = False) -> list[Stoixeio]:
    d = math.pi / arithmos
    h = R * math.tan(d / 2)
    return [
        Stoixeio(f"L{i:02d}", _lamela((i + 0.5) * d, h + (0.0005 if sygkolli else 0.0)), monosi=True)
        for i in range(arithmos)
    ]


def test_k_imikyklio_lameles_V_armoi() -> None:
    mon = _lameles()
    kamp, lam, evr = kampyles([_ypostroma(), *mon], mon)
    assert len(kamp) == 1
    k = kamp[0]
    assert abs(k["R_m"] - R) <= 0.01 and k["morfi"] == "kyrti" and abs(k["anoigma_moires"] - 180.0) <= 3.0
    assert k["global_ids"] == ["S"] and abs(k["paxos_monosis_m"] - T) <= 0.002
    assert len(evr) == 19 and {e["kodikos"] for e in evr} == {"THKE-LAMELA-ARMOS"}
    d = math.pi / 20
    for e in evr:
        a = e["armos"]
        assert a["typos"] == "V" and len(e["global_ids"]) == 2
        # πλάτος κατά το τόξο στο βάθος x από την εσωτερική όψη: 2·x·tan(Δ/2)· στο 0,9t: ≈ 0,9·t·w/R (±1 χιλ.)
        ro = R + 0.9 * T
        x = ro * math.cos(d / 2) - R
        anam = 2 * x * math.tan(d / 2) / math.cos(d / 2) * 1000
        assert abs(a["platos_mm"][2] - anam) <= 1.0, (a, anam)
        assert abs(a["platos_mm"][2] - 0.9 * T * (2 * R * math.tan(d / 2) / R) * 1000) <= 1.5
        assert a["platos_mm"][0] < a["platos_mm"][1] < a["platos_mm"][2]
        assert abs(a["z_apo_m"]) <= 0.1 and abs(a["z_eos_m"] - Y) <= 0.1
    assert len(lam) == 20
    w = 2 * R * math.tan(d / 2)
    velos = (R - math.sqrt(R * R - (w / 2) ** 2)) * 1000
    assert all(abs(x["velos_mm"] - velos) <= 0.1 and abs(x["platos_mm"] - w * 1000) <= 0.5 for x in lam)


def test_k2_imikyklio_synexes_xoris_armo() -> None:
    f = np.linspace(0.0, math.pi, 41)
    # συνεχές κέλυφος: ένα τόξο 1 στρώματος από πολλά μικρά τμήματα (ακτίνες μόνωσης R…R+t)
    mon = []
    for i in range(40):
        a, b = f[i], f[i + 1]
        poly = [
            (R * math.cos(a), R * math.sin(a)),
            ((R + T) * math.cos(a), (R + T) * math.sin(a)),
            ((R + T) * math.cos(b), (R + T) * math.sin(b)),
            (R * math.cos(b), R * math.sin(b)),
        ]
        mon.append(Stoixeio(f"C{i:03d}", _prisma(poly, 0.0, Y), monosi=True))
    kamp, _, evr = kampyles([_ypostroma(60), *mon], mon)
    assert len(kamp) == 1 and evr == []


def test_k3_kolonaki_R_mikro_oxi_lameles() -> None:
    n = 36
    f = np.linspace(0.0, 2 * math.pi, n + 1)
    rr = 0.3
    tri: list[list[list[float]]] = []
    for i in range(n):
        a, b = (rr * math.cos(f[i]), rr * math.sin(f[i])), (rr * math.cos(f[i + 1]), rr * math.sin(f[i + 1]))
        tri += [[[*a, 0], [*b, 0], [*b, Y]], [[*a, 0], [*b, Y], [*a, Y]]]
    kolona = Stoixeio("K", np.asarray(tri), stereo=True, ypostroma=True, empodio=True)
    mon = Stoixeio(
        "M",
        _prisma([(rr + 0.1, -0.5), (rr + 0.1 + T, -0.5), (rr + 0.1 + T, 0.5), (rr + 0.1, 0.5)], 0.0, Y),
        monosi=True,
    )
    kamp, lam, evr = kampyles([kolona, mon], [mon])
    assert kamp == [] and lam == [] and evr == []


def test_k4_toixos_epipedos_den_einai_kampyli() -> None:
    toixos = Stoixeio("W", _prisma([(0, 0), (4, 0), (4, 0.3), (0, 0.3)], 0.0, Y), stereo=True, ypostroma=True)
    mon = Stoixeio("M", _prisma([(0, -T), (4, -T), (4, 0), (0, 0)], 0.0, Y), monosi=True)
    assert kampyles([toixos, mon], [mon]) == ([], [], [])


def test_k5_elegxos_dinei_kampyles_kai_ntermin_ismo() -> None:
    mon = _lameles(8)
    st = [_ypostroma(24), *mon]
    k1: list[dict[str, object]] = []
    l1: list[dict[str, object]] = []
    e1, _ = elegxos(st, kampyles_exodos=k1, lameles_exodos=l1)
    k2: list[dict[str, object]] = []
    l2: list[dict[str, object]] = []
    e2, _ = elegxos(list(reversed(st)), kampyles_exodos=k2, lameles_exodos=l2)
    assert e1 == e2 and k1 == k2 and l1 == l2 and len(k1) == 1
    assert sum(1 for e in e1 if e["kodikos"] == "THKE-LAMELA-ARMOS") == 7


def test_sxhma_v4_kai_ntetermenismos(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, [PLAKA, STYLOS, FYLLO_KOMMENO])
    a = exagogi(ifc)
    assert a.dedomena["ekdosi_sxhmatos"] == 4 and a.dedomena["kampyles"] == [] and a.dedomena["lameles"] == []
    assert epikyrosi(a.dedomena) == []
    assert set(a.dedomena["synopsi"]["gonia_m_ana_tomea"]) == {"B", "BA", "A", "NA", "N", "ND", "D", "BD"}
    assert exagogi(ifc).periexomeno == a.periexomeno
    assert "THKE-LAMELA-ARMOS" in a.dedomena["synopsi"]["ana_kodiko"]


def test_vimata_paxous_einai_parametroi() -> None:
    """#366 ΠΑΡ-01: βήμα (0,001 m) και γωνίες (40) της μέτρησης πάχους δεν είναι πια inline στο `_paxos`."""
    from pagonis_bim.keluphos import kampyli

    assert (kampyli.PAXOS_VIMA_M, kampyli.PAXOS_GONIES) == (0.001, 40)
    mon = _lameles()
    kamp, _lam, _evr = kampyles([_ypostroma(), *mon], mon, paxos_vima_m=0.03, paxos_gonies=8)
    t = kamp[0]["paxos_monosis_m"]
    assert abs(t / 0.03 - round(t / 0.03)) < 1e-6 and abs(t - T) > 0.002  # κβαντισμένο στο νέο βήμα
