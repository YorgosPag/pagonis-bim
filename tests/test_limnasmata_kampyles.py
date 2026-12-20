"""ΛΙΜ-01 (#88, διευκρίνιση 19/12): καμπύλες, κυκλικές και στρεβλές επιφάνειες.

Ο έλεγχος δεν υποθέτει ορθογώνια ή επίπεδα σχήματα: κάθε τρίγωνο κρίνεται με το δικό του κάθετο διάνυσμα,
και η ροή ακολουθείται από τρίγωνο σε τρίγωνο ως ελεύθερη ακμή, σχάρα ή λίμνη.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from itertools import pairwise

import pytest

from pagonis_bim.limnasmata import analysi_trigonon
from pagonis_bim.limnasmata.exagogi import Trigono

Simeio = tuple[float, float, float]
R = 1.0  # ακτίνα του τεταρτοκυκλίου (m)
KOMMATIA = 24  # τμήματα ανά τεταρτοκύκλιο: πυκνό πλέγμα, όπως ζητά η διευκρίνιση


def _lorida(xz: list[tuple[float, float]], platos: float = 2.0, vimata: int = 4) -> list[Trigono]:
    """Επιφάνεια διέλασης: η τομή (x, z) σαρώνεται κατά y από 0 ως «platos»."""
    tr: list[Trigono] = []
    ys = [platos * k / vimata for k in range(vimata + 1)]
    for (x0, z0), (x1, z1) in pairwise(xz):
        for ya, yb in pairwise(ys):
            a, b, c, d = (x0, ya, z0), (x1, ya, z1), (x1, yb, z1), (x0, yb, z0)
            tr += [(a, b, c), (a, c, d)]
    return tr


def _tetartokyklio_kyrto(kommatia: int = KOMMATIA) -> list[tuple[float, float]]:
    """Διακοσμητικό από οριζόντιο σε κατακόρυφο (κυρτό, προς τα κάτω): z = √(R² − x²)."""
    return [(R * math.sin(t), R * math.cos(t)) for t in (math.pi / 2 * k / kommatia for k in range(kommatia + 1))]


def test_tetartokyklio_apo_oriz_se_katakoryfo_nero_feygei() -> None:
    """Το πάνω, σχεδόν οριζόντιο κομμάτι έχει μικρή κλίση· το νερό κυλά στο απότομο και φεύγει: όχι λίμνη."""
    # 24 τμήματα: το πρώτο τρίγωνο έχει κλίση tan(1,875°) ≈ 3,3 % ⇒ κανένα εύρημα
    assert analysi_trigonon(_lorida(_tetartokyklio_kyrto()), 2.0, []) == {"klisi": None, "limnasmata": []}
    # 96 τμήματα: το πρώτο τρίγωνο έχει κλίση tan(0,47°) ≈ 0,8 % ⇒ εύρημα κλίσης μόνο στην κορυφή, καμία λίμνη
    r = analysi_trigonon(_lorida(_tetartokyklio_kyrto(96)), 2.0, [])
    assert r["limnasmata"] == []
    assert r["klisi"] is not None
    assert r["klisi"]["emvado_m2"] < 0.1
    assert r["klisi"]["thesi_m"][0] < 0.05, "η μικρή κλίση είναι στην κορυφή (x ≈ 0)"


def test_gouva_metaxy_dapedou_kai_koilou_diakosmitikou() -> None:
    """Δάπεδο 2 % προς κοίλο τεταρτοκύκλιο που ανεβαίνει ως κατακόρυφο: παγίδα νερού στην ένωση."""
    dapedo = [(-2.0 + 0.25 * k, 0.02 * (2.0 - 0.25 * k)) for k in range(8)]  # από x = −2 (z = 4 cm) ως x = −0,25
    koilo = [(R * math.sin(t), R - R * math.cos(t)) for t in (math.pi / 2 * k / KOMMATIA for k in range(KOMMATIA))]
    tomi = dapedo + koilo
    r = analysi_trigonon(_lorida(tomi), 2.0, [])
    assert len(r["limnasmata"]) == 1
    lim = r["limnasmata"][0]
    assert -0.5 < lim["thesi_m"][0] < 0.5, "η λίμνη είναι στη γούβα της ένωσης"
    # με σχάρα στη γούβα το λίμνασμα σβήνει
    r2 = analysi_trigonon(_lorida(tomi), 2.0, [(0.0, 1.0, 0.0)])
    assert r2["limnasmata"] == []


def _diskos(z: Callable[[float], float], aktina: float = 2.0, daktylioi: int = 8, tomeis: int = 32) -> list[Trigono]:
    """Κυκλική πλάκα: ομόκεντροι δακτύλιοι, ύψος z(ρ) (μόνο η πάνω επιφάνεια, ελεύθερο χείλος)."""

    def p(k: int, m: int) -> Simeio:
        rho = aktina * k / daktylioi
        th = 2 * math.pi * (m % tomeis) / tomeis
        return (rho * math.cos(th), rho * math.sin(th), z(rho))

    tr: list[Trigono] = []
    for m in range(tomeis):
        tr.append((p(0, 0), p(1, m), p(1, m + 1)))
        for k in range(1, daktylioi):
            a, b, c, d = p(k, m), p(k + 1, m), p(k + 1, m + 1), p(k, m + 1)
            tr += [(a, b, c), (a, c, d)]
    return tr


def test_kykliki_plaka_kyrti_2pct_pros_to_xeilos() -> None:
    r = analysi_trigonon(_diskos(lambda rho: -0.025 * rho), 2.0, [])
    assert r == {"klisi": None, "limnasmata": []}


def test_kykliki_plaka_lekani_xoris_kai_me_sifoni() -> None:
    lekani = _diskos(lambda rho: 0.025 * rho)
    r = analysi_trigonon(lekani, 2.0, [])
    [lim] = r["limnasmata"]
    assert lim["thesi_m"][0] == pytest.approx(0.0, abs=0.05)
    assert lim["thesi_m"][1] == pytest.approx(0.0, abs=0.05)
    assert analysi_trigonon(lekani, 2.0, [(0.0, 0.0, 0.0)])["limnasmata"] == []


def _stregli(z: Callable[[float, float], float], n: int = 8, akri: float = 2.0) -> list[Trigono]:
    """Στρεβλή επιφάνεια σε πλέγμα n×n πάνω στο [−akri, akri]², ελεύθερες ακμές."""
    tr: list[Trigono] = []
    v = [-akri + 2 * akri * k / n for k in range(n + 1)]
    for i in range(n):
        for j in range(n):
            q = [(x, y, z(x, y)) for x, y in ((v[i], v[j]), (v[i + 1], v[j]), (v[i + 1], v[j + 1]), (v[i], v[j + 1]))]
            tr += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    return tr


def test_kekklimeni_stregli_epifaneia_xoris_evrimata() -> None:
    """Υπερβολικό παραβολοειδές με επικρατούσα κλίση 5 %: παντού ≥ 2 %, το νερό φεύγει από την ακμή."""
    r = analysi_trigonon(_stregli(lambda x, y: 0.05 * x + 0.005 * x * y), 2.0, [])
    assert r == {"klisi": None, "limnasmata": []}


def test_sagma_dinei_klisi_alla_oxi_limnasma() -> None:
    """Σέλα z = 0,004·x·y: γύρω από το κέντρο κλίση < 2 %, αλλά το νερό βρίσκει πάντα κατηφόρα προς τις ακμές."""
    r = analysi_trigonon(_stregli(lambda x, y: 0.004 * x * y), 2.0, [])
    assert r["limnasmata"] == []
    assert r["klisi"] is not None
    assert r["klisi"]["thesi_m"][0] == pytest.approx(0.0, abs=0.3)
