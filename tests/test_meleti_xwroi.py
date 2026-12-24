"""Χώροι με ίδιο όνομα σε όλα τα modules της μελέτης (#444, συνέχεια του #441). Μόνο συνθετικά δεδομένα."""

from __future__ import annotations

from typing import Any

from shapely.geometry import box

from pagonis_bim.meleti import anaptygmata, metopa, symvola
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti.topothetisi import efarmose
from pagonis_bim.meleti.xwroi import Xwroi, polygono
from test_meleti_elegxoi import _d
from test_meleti_topothetisi import _r


def _selida(idio_onoma: bool) -> dict[str, Any]:
    """Δύο υπνοδωμάτια δίπλα-δίπλα με αυτόματη επίπλωση· με ίδιο ή με διαφορετικό όνομα."""
    a, b = _r("Δ-1", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 350), _r("Δ-2", "ΥΠΝΟΔΩΜΑΤΙΟ", 420, 0, 820, 350)
    a["name"], b["name"] = ("ΔΩΜΑΤΙΟ", "ΔΩΜΑΤΙΟ") if idio_onoma else ("ΔΩΜΑΤΙΟ 1", "ΔΩΜΑΤΙΟ 2")
    d = _d([a, b], [])
    efarmose(d, kn.diavase())
    return d


def _plithi(d: dict[str, Any]) -> tuple[int, int, int, int]:
    kan = kn.diavase()
    m = metopa.metopa(d, kan)
    return (
        len(symvola.symvola(d, kan).symvola),
        len(m.metopes),
        len(m.krisimes),
        len(anaptygmata.anaptygmata(d, kan).elev),
    )


def test_idio_onoma_idia_plithi() -> None:
    """Σύμβολα, μέτωπα, κρίσιμες αποστάσεις και αναπτύγματα: ίδιο πλήθος με ίδιο ή διαφορετικό όνομα χώρου."""
    idio, diaforetiko = _plithi(_selida(True)), _plithi(_selida(False))
    assert idio == diaforetiko
    assert all(v > 0 for v in idio)


def test_exodos_me_to_onoma() -> None:
    """Η μορφή της σελίδας δεν αλλάζει: ``xwros`` = το όνομα του χώρου, όχι ο κωδικός."""
    d = _selida(True)
    kan = kn.diavase()
    m = metopa.metopa(d, kan)
    xwroi = (
        {s["xwros"] for s in m.metopes}
        | {c["xwros"] for c in m.crit}
        | {e["xwros"] for e in anaptygmata.anaptygmata(d, kan).elev}
        | {s["xwros"] for s in symvola.symvola(d, kan).symvola}
    )
    assert xwroi == {"ΔΩΜΑΤΙΟ"}


def test_xwroi_kleidi() -> None:
    rooms = [
        {"id": "Δ-1", "name": "WC", "p": [[0, 0], [100, 0], [100, 100], [0, 100]]},
        {"id": "Δ-2", "name": "WC", "p": [[200, 0], [300, 0], [300, 100], [200, 100]]},
        {"name": "ΣΑΛΟΝΙ", "p": [[0, 200], [100, 200], [100, 300], [0, 300]]},
        {"name": "ΣΑΛΟΝΙ", "p": [[200, 200], [300, 200], [300, 300], [200, 300]]},
        {"id": "Χ", "name": "ΧΩΡΙΣ ΣΧΗΜΑ", "p": []},
    ]
    x = Xwroi(rooms, polygono)
    assert list(x.q) == ["Δ-1", "Δ-2", "ΣΑΛΟΝΙ", "ΣΑΛΟΝΙ#2"]
    assert x.kleidi("Δ-2") == "Δ-2"
    assert x.kleidi("WC", box(210, 10, 250, 50)) == "Δ-2"
    assert x.kleidi("WC", box(90, 10, 150, 50)) == "Δ-1"  # καλύπτεται περισσότερο από τον πρώτο
    assert x.kleidi("WC", box(160, 10, 195, 50)) == "Δ-2"  # χωρίς επικάλυψη: ο πιο κοντινός
    assert x.kleidi("ΣΑΛΟΝΙ", box(250, 250, 260, 260)) == "ΣΑΛΟΝΙ#2"
    assert x.kleidi("ΑΓΝΩΣΤΟ") == "ΑΓΝΩΣΤΟ"
    assert x.onoma_tou("ΣΑΛΟΝΙ#2") == "ΣΑΛΟΝΙ"
    omades = x.ana_xwro([{"xwros": "WC", "p": [[210, 10], [250, 10], [250, 50]]}, {"xwros": "Δ-1", "p": []}])
    assert {k: len(v) for k, v in omades.items()} == {"Δ-2": 1, "Δ-1": 1}
