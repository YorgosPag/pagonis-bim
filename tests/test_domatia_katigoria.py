"""Κατηγορία χρήσης δωματίου (ΧΩΡ-01 φάση α, #241)."""

from __future__ import annotations

import pytest

from pagonis_bim.domatia.katigoria import KATIGORIES, agnosta, katigoria


@pytest.mark.parametrize(
    ("onoma", "kat", "ygro"),
    [
        ("ΥΠΝΟΔΩΜΑΤΙΟ", "ΥΠΝΟΔΩΜΑΤΙΟ", False),
        ("Υπνοδωμάτιο 2", "ΥΠΝΟΔΩΜΑΤΙΟ", False),
        ("ΛΟΥΤΡΟ", "ΛΟΥΤΡΟ/WC", True),
        ("wc", "ΛΟΥΤΡΟ/WC", True),
        ("ΚΟΥΖΙΝΑ – ΣΑΛΟΝΙ", "ΚΟΥΖΙΝΑ", False),
        ("Σαλόνι", "ΔΙΑΜΟΝΗ", False),
        ("ΔΙΑΔΡΟΜΟΣ", "ΚΥΚΛΟΦΟΡΙΑ", False),
        ("ΑΠΟΘΗΚΗ", "ΑΠΟΘΗΚΗ", False),
        ("ΛΕΒΗΤΟΣΤΕΓΗ", "ΑΠΟΘΗΚΗ", False),
        ("ΜΠΑΝΙΟ", "ΛΟΥΤΡΟ/WC", True),
        ("Τουαλέτα", "ΛΟΥΤΡΟ/WC", True),
        ("ΝΤΟΥΣ", "ΛΟΥΤΡΟ/WC", True),  # #366: κάθε υγρός χώρος του YGRA είναι λουτρό/WC, όχι ΛΟΙΠΑ
        ("ΚΟΥΖΙΝΑ", "ΚΟΥΖΙΝΑ", False),
        ("ΔΩΜΑΤΙΟ", "ΥΠΝΟΔΩΜΑΤΙΟ", False),  # σκέτο «ΔΩΜΑΤΙΟ» → ύπνου/διαμονής, όχι ΛΟΙΠΑ
        ("Δωμάτιο 3", "ΥΠΝΟΔΩΜΑΤΙΟ", False),
        ("ΛΟΥΤΡΟ ΔΩΜΑΤΙΟΥ", "ΛΟΥΤΡΟ/WC", True),  # τα πιο ειδικά κερδίζουν
    ],
)
def test_katigoria(onoma: str, kat: str, ygro: bool) -> None:
    assert katigoria(onoma) == (kat, ygro)
    assert kat in KATIGORIES


@pytest.mark.parametrize("onoma", [None, "", "   ", "ΑΓΝΩΣΤΟ"])
def test_agnosto_ginetai_loipa(onoma: str | None) -> None:
    assert katigoria(onoma) == ("ΛΟΙΠΑ", False)


def test_kathe_ygros_xoros_einai_loutro() -> None:
    """#366 εύρημα 6: οι υγροί χώροι (YGRA) δεν πέφτουν στα ΛΟΙΠΑ ούτε στα «άγνωστα» της αναφοράς."""
    from pagonis_bim.domatia.onomata import YGRA

    assert all(katigoria(y) == ("ΛΟΥΤΡΟ/WC", True) for y in YGRA)
    assert agnosta(YGRA) == []


def test_agnosta_gia_tin_anafora() -> None:
    assert agnosta(["ΣΑΛΟΝΙ", "ΧΡΩΜΑΤΙΣΤΟ", None, "ΧΡΩΜΑΤΙΣΤΟ", "ΑΡΧΕΙΟ"]) == ["ΑΡΧΕΙΟ", "ΧΡΩΜΑΤΙΣΤΟ"]


def test_lexeis_kleidia_einai_parametros() -> None:
    """#366 ΠΑΡ-01: οι λέξεις-κλειδιά των κατηγοριών δίνονται ως παράμετρος (προεπιλογή `OROI`)."""
    from pagonis_bim.domatia import katigoria as m

    assert m.katigoria("ΣΟΦΙΤΑ") == (m.LOIPA, False)
    oroi = ((m.APOTHIKI, ("ΣΟΦΙΤΑ",)), *m.OROI)
    assert m.katigoria("ΣΟΦΙΤΑ", oroi=oroi) == (m.APOTHIKI, False)
    assert m.agnosta(["ΣΟΦΙΤΑ", "ΣΑΛΟΝΙ"], oroi=oroi) == []
    with pytest.raises(ValueError, match="KATIGORIES"):
        m.katigoria("ΣΑΛΟΝΙ", oroi=(("ΚΗΠΟΣ", ("ΣΑΛΟΝΙ",)),))
