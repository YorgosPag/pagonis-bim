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
        ("ΝΤΟΥΣ", "ΛΟΙΠΑ", True),  # υγρός χώρος· δεν έχει δική του κατηγορία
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


def test_agnosta_gia_tin_anafora() -> None:
    assert agnosta(["ΣΑΛΟΝΙ", "ΧΡΩΜΑΤΙΣΤΟ", None, "ΧΡΩΜΑΤΙΣΤΟ", "ΑΡΧΕΙΟ"]) == ["ΑΡΧΕΙΟ", "ΧΡΩΜΑΤΙΣΤΟ"]
