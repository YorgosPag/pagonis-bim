"""ΤΟΜ-02.3: διαστάσεις και τίτλος τομής (συνθετικά δεδομένα)."""

from __future__ import annotations

from pagonis_bim.tomi.diastaseis import katheti_alysida, titlos
from pagonis_bim.tomi.ekdosi import Zichnos


def test_alysida_me_synoliki_stili() -> None:
    z = Zichnos(klimaka=100)
    r = katheti_alysida(z, 10.0, [6.0, 0.0, 3.0, 3.0])
    assert r == {"alysida_cm": [300, 300], "synolo_cm": 600}
    assert [k[3] for k in z.keimena] == ["300", "300", "600"]
    assert {k[0] for k in z.keimena} == {"A-ANNO-DIMS"}
    # η ολική στη δεύτερη στήλη, 8 mm × κλίμακα δεξιά
    assert sorted({round(a.coords[0][0], 6) for _l, a in z.akmes if a.coords[0][0] == a.coords[1][0]}) == [10.0, 10.8]


def test_alysida_xoris_dyo_ypsometra_den_zichnei() -> None:
    z = Zichnos(klimaka=50)
    assert katheti_alysida(z, 0.0, [1.5]) == {"alysida_cm": [], "synolo_cm": 0}
    assert not z.akmes and not z.keimena


def test_alysida_mia_diastasi_xoris_synoliki() -> None:
    z = Zichnos(klimaka=100)
    katheti_alysida(z, 0.0, [0.0, 2.75])
    assert [k[3] for k in z.keimena] == ["275"]


def test_titlos_klimaka() -> None:
    z = Zichnos(klimaka=50)
    assert titlos(z, "Α-Α", 1.0, -0.5) == "ΤΟΜΗ Α-Α · 1:50"
    assert z.keimena == [("A-ANNO-TTLB", 1.0, -0.5, "ΤΟΜΗ Α-Α · 1:50")]
