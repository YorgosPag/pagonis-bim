"""ΘΚΕ-02 / Κ3 (#188): THKE-GONIA — συνέχεια της μόνωσης στις κυρτές ακμές (καθαρός έλεγχος σε τρίγωνα)."""

from __future__ import annotations

from typing import Any

from pagonis_bim.keluphos import Stoixeio, elegxos
from pagonis_bim.keluphos.gonia import gonies
from test_keluphos import Kouti, _tri

TOIXOI: Kouti = (0, 0, 0, 4000, 4000, 3000)


def _toixos() -> Stoixeio:
    return Stoixeio("W", _tri([TOIXOI]), stereo=True, ypostroma=True, empodio=True, ektos=True)


def _mon(kleidi: str, kouti: Kouti) -> Stoixeio:
    return Stoixeio(kleidi, _tri([kouti]), monosi=True)


def _tylixi(keno_nd: bool) -> list[Stoixeio]:
    """Πινακοειδές «τύλιγμα» ETICS 100 χιλ. γύρω από κουτί 4×4 m· προαιρετικά κενό 0,1×0,1 m στη γωνία (−x, −y)."""
    z1 = 3000
    koutia = {
        "MW": (-100, 0, 0, 0, 4100, z1),
        "MN": (0, 4000, 0, 4100, 4100, z1),
        "ME": (4000, 0, 0, 4100, 4000, z1),
        "MS": (0, -100, 0, 4100, 0, z1),
    }
    lista = [_mon(k, v) for k, v in koutia.items()]
    if not keno_nd:
        lista.append(_mon("MG", (-100, -100, 0, 0, 0, z1)))
    return lista


def _k3(st: list[Stoixeio], voras: tuple[float, float] = (0.0, 1.0)) -> list[dict[str, Any]]:
    return [e for e in gonies(sorted(st, key=lambda s: s.kleidi), [s for s in st if s.monosi], voras)]


def test_j_gonia_ND_keno() -> None:
    k = [e for e in _k3([_toixos(), *_tylixi(True)]) if e["eidos"] == "katakoryfi"]
    assert len(k) == 1 and k[0]["prosanatolismos"] == "ND" and k[0]["kodikos"] == "THKE-GONIA"
    assert abs(k[0]["mikos_m"] - 3.0) <= 0.1 and k[0]["global_ids"] == ["W"]
    assert k[0]["monoseis_konta"] == ["MS", "MW"]
    assert [round(x, 2) for x in k[0]["arxi_m"][:2]] == [0.0, 0.0]


def test_j2_gonia_interlocked_kamia() -> None:
    assert [e for e in _k3([_toixos(), *_tylixi(False)]) if e["eidos"] == "katakoryfi"] == []


def test_j3_truenorth_peristrofi() -> None:
    k = [e for e in _k3([_toixos(), *_tylixi(True)], (1.0, 0.0)) if e["eidos"] == "katakoryfi"]
    assert [e["prosanatolismos"] for e in k] == ["NA"]


def test_j4_soffit_metopo() -> None:
    plaka = Stoixeio("P", _tri([(0, 0, 0, 4000, 4000, 200)]), stereo=True, ypostroma=True, empodio=True)
    mon = _mon("M", (0, 100, -100, 4000, 4000, 0))  # σταματά 0,10 m πριν από το μέτωπο (y = 0)
    k = [
        e
        for e in _k3([plaka, mon])
        if e["eidos"] == "orizontia" and abs(e["thesi_m"][1]) < 0.05 and abs(e["thesi_m"][2]) < 0.05
    ]
    assert len(k) == 1 and abs(k[0]["mikos_m"] - 4.0) <= 0.1 and k[0]["prosanatolismos"] in ("N", "ND", "NA")


def test_j5_elegxos_kai_ntetermenismos() -> None:
    st = [_toixos(), *_tylixi(True)]
    a, _ = elegxos(st)
    b, _ = elegxos(list(reversed(st)))
    assert a == b and any(e["kodikos"] == "THKE-GONIA" for e in a)


def test_j6_xoris_monosi_i_ypostroma() -> None:
    assert gonies([_toixos()], [], (0.0, 1.0)) == []
    assert gonies([_mon("M", (0, 0, 0, 100, 100, 100))], [_mon("M", (0, 0, 0, 100, 100, 100))], (0.0, 1.0)) == []
