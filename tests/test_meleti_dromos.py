"""Η αυτόματη πρόταση δεν κλείνει τον δρόμο από την είσοδο σε κάθε χώρο (ADR-0013). Συνθετικές κατόψεις."""

from __future__ import annotations

from typing import Any

import pytest
from shapely.geometry import LineString, Point, Polygon

from pagonis_bim.meleti import elegxoi
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti.dromos import dromos_xwrou
from pagonis_bim.meleti.topothetisi import Apotelesma, topothetise
from test_meleti_syromenes_symplirosi import _ep, _orth, _r


def _katopsi(w: float, h: float, katigoria: str, px: float, py: float, epipla: Any = ()) -> dict[str, Any]:
    """Χολ με την εξώπορτα, χώρος Α ``w`` × ``h`` πάνω του (πόρτα στο ``px``), χώρος Β πίσω από τον Α (στο ``py``)."""
    rooms = [_r("Χ", "ΚΥΚΛΟΦΟΡΙΑ", 0, -150, w, -10), _r("Α", katigoria, 0, 0, w, h)]
    rooms.append(_r("Β", "ΥΠΝΟΔΩΜΑΤΙΟ", w + 10, 0, w + 310, h))
    portes = {"Π1": [px, -5, px + 90, -5], "Π2": [w + 5, py, w + 5, py + 80]}
    anoigmata: list[dict[str, Any]] = [{"n": n, "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": li} for n, li in portes.items()]
    anoigmata.append({"n": "ΕΞΩΠΟΡΤΑ", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [-5, -120, -5, -30], "eisodos": True})
    kena: dict[str, Any] = {"zwnes": [], "portes_syskeywn": [], "res": [], "summary": {}, "walls": []}
    return kena | {"rooms": rooms, "anoigmata": anoigmata, "epipla": list(epipla)}


def _kleistes(d: dict[str, Any], ap: Apotelesma) -> list[str]:
    s = d | {"epipla": [*d["epipla"], *ap.epipla], "zwnes": ap.zwnes}
    return [e.t for e in elegxoi.elegxe(s).evrimata if e.elegxos == "6b" and "δωμάτιο" in e.t]


def _kan() -> dict[str, Any]:
    kan = kn.diavase()
    kan["topothetisi"]["vima_cm"] = {"timi": 10.0, "pigi": "τεστ: αραιότερη αναζήτηση, για ταχύτητα"}
    return kan


@pytest.mark.parametrize(("w", "h", "py"), [(300, 280, 180), (360, 280, 180)])
def test_i_protasi_den_kleinei_ton_dromo(w: float, h: float, py: float) -> None:
    d = _katopsi(w, h, "ΚΟΥΖΙΝΑ", 20, py)
    ap = topothetise(d, _kan())
    assert "ΚΑΝΑΠΕΣ_3" in [e["n"] for e in ap.epipla if e["xwros"] == "Α"]  # ο χώρος δεν μένει άδειος
    assert _kleistes(d, ap) == []
    # ό,τι δεν μπήκε γι' αυτόν τον λόγο, το λέει
    assert [r for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ" and "κλείνει τον δρόμο" in r[1]]


def test_oti_ekopse_to_montelo_den_stamata_tin_protasi() -> None:
    """Έπιπλο του μοντέλου κλείνει ήδη την πόρτα προς τον Β: ο Α παίρνει πρόταση, η διαδρομή μένει ΣΥΓΚΡΟΥΣΗ."""
    toixos = _ep("ΒΙΒΛΙΟΘΗΚΗ", "Α", (300, 0, 340, 340), (0, 200))
    d = _katopsi(420, 340, "ΥΠΝΟΔΩΜΑΤΙΟ", 20, 130, [toixos])
    ap = topothetise(d, _kan(), yparxonta=([toixos], []))
    assert [e for e in ap.epipla if e["xwros"] == "Α"]
    assert [t for t in _kleistes(d, ap) if "«Β: δωμάτιο»" in t]


def test_syndeseis_xwrou() -> None:
    q = Polygon(_orth(0, 0, 400, 300))
    portes = [LineString([(20, -5), (110, -5)]), LineString([(405, 100), (405, 180)])]
    geitona = LineString([(-25, 100), (-25, 180)])  # πίσω από τον τοίχο του γείτονα: δεν βγάζει στον χώρο
    kan = kn.diavase()
    platos = kn.timi(kan, "genika", "elaxisto_platos_diadromhs_cm")
    dr = dromos_xwrou(q, [*portes, geitona], [], [Point(200, 290)], platos / 2 - 0.1, 20.0, 45.0)
    assert len(dr.eisodoi) == 3
    prin = dr.syndeseis([])
    assert prin.zeygh == {(0, 1), (0, 2), (1, 2)} and prin.sto_dapedo == {0, 1, 2}
    assert dr.syndeseis([Polygon(_orth(150, 71, 250, 229))]).krata(prin)  # νησίδα: δρόμος και από τις δύο πλευρές
    assert not dr.syndeseis([Polygon(_orth(150, 0, 200, 240))]).krata(prin)  # μένουν 60 εκ.
    kleisto = dr.syndeseis([Polygon(_orth(150, 0, 200, 300))])
    assert kleisto.krata(kleisto) and not kleisto.krata(prin)
