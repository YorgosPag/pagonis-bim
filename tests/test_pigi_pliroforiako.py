"""ΠΗΓ-01 · Κ-092 σημ. 9: πληροφοριακές (μη κανονιστικές) εγγραφές — οδηγοί κλάδου, ποτέ βάση κανόνα ελέγχου."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from tests.test_pigi import _eggrafi

from pagonis_bim import pigi
from pagonis_bim.cli import main
from pagonis_bim.pigi import elegxos
from pagonis_bim.pigi import lipsi as pl

POTE = datetime(2026, 12, 21, 15, 0, tzinfo=UTC)
URL_EAE = "https://www.ea-etics.com/wp-content/uploads/2021/08/EU_Application-Guideline_2011-03_EN.pdf"
PDF = b"%PDF-1.6 EAE"
REPO = Path(__file__).resolve().parents[1]
SIMEIOSI = "Συμβουλευτικό· δεν αποτελεί κανόνα ελέγχου."


def _pliroforiako(url: str = URL_EAE, eidos: str | None = "pliroforiako") -> dict[str, Any]:
    e = _eggrafi()
    e["kwdikos"] = "EAE-ETICS-AG-2011-03"
    e["keimeno"] = pigi.arxeio(url, PDF, "piges/EAE-ETICS-AG-2011-03/keimeno.pdf", POTE, wayback_sfalma="-")
    e["praxi_isxyos"] = {"den_fek": "δεν δημοσιεύθηκε σε ΦΕΚ", "pou_vrethike": "ea-etics.com, σελίδα λήψης"}
    if eidos is not None:
        e["eidos"] = eidos
    e["simeiosi"] = SIMEIOSI
    return e


def test_pliroforiako_apo_ea_etics_egkyro() -> None:
    assert pigi.epikyrosi(_pliroforiako()) == []
    assert pigi.epikyrosi(_pliroforiako("https://ea-etics.com/x.pdf")) == []


@pytest.mark.parametrize("eidos", ["kanonistiko", None])
def test_kanonistiko_apo_ea_etics_aporriptetai(eidos: str | None) -> None:
    sf = pigi.epikyrosi(_pliroforiako(eidos=eidos))
    assert any(s.startswith("keimeno:") and "www.ea-etics.com" in s for s in sf)


@pytest.mark.parametrize(
    "url",
    [
        "https://web.tee.gr/a.pdf",
        "https://example.com/a.pdf",
        "https://evil.ea-etics.com/a.pdf",
        "http://ea-etics.com/a.pdf",
    ],
)
def test_pliroforiako_apo_allo_domain_aporriptetai(url: str) -> None:
    assert any(s.startswith("keimeno") for s in pigi.epikyrosi(_pliroforiako(url)))


def test_pliroforiako_xoris_fek_kai_akyro_eidos() -> None:
    e = _pliroforiako()
    e["praxi_isxyos"] = _eggrafi()["praxi_isxyos"]
    assert any("δεν έχει ΦΕΚ" in s for s in pigi.epikyrosi(e))
    e = _pliroforiako(eidos="symvouleytiko")
    assert any(s.startswith("eidos:") for s in pigi.epikyrosi(e))
    e = _pliroforiako()
    e["simeiosi"] = ""
    assert any(s.startswith("simeiosi:") for s in pigi.epikyrosi(e))


def test_kanonikes_listes_xoris_ea_etics() -> None:
    assert frozenset({"tee.gr", "www.tee.gr", "web.tee.gr"}) == pigi.EGKEKRIMENOI_FOREIS
    assert frozenset({"www.ea-etics.com", "ea-etics.com"}) == pigi.PLIROFORIAKOI_EKDOTES
    assert not pigi.PLIROFORIAKOI_EKDOTES & pigi.EGKEKRIMENES_PIGES
    assert pigi.epitreptoi_keimenou("kanonistiko") == pigi.EGKEKRIMENOI_FOREIS
    assert elegxos.lipsi_diktyou.__defaults__ == (pigi.EGKEKRIMENES_PIGES,)


def test_lipsi_diktyou_pliroforiako_mono_me_ti_lista(monkeypatch: pytest.MonkeyPatch) -> None:
    def apagorevmeno(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("δεν έπρεπε να γίνει δίκτυο")

    monkeypatch.setattr("urllib.request.build_opener", apagorevmeno)
    assert elegxos.lipsi_diktyou(URL_EAE) is None  # προεπιλογή: μόνο κανονιστικές πηγές
    assert elegxos.lipsi_diktyou("https://web.tee.gr/a.pdf", pigi.PLIROFORIAKOI_EKDOTES) is None
    h = elegxos._MonoEgkekrimenes(pigi.PLIROFORIAKOI_EKDOTES)
    with pytest.raises(elegxos.urllib.error.URLError, match="ανακατεύθυνση απορρίφθηκε"):
        h.redirect_request(None, None, 302, "Found", {}, "https://example.com/x.pdf")


def _orismata(tmp_path: Path, url: str, eidos: str) -> list[str]:
    return ["pigi", url, "--kwdikos", "EAE-ETICS-AG-2011-03", "--titlos", "EAE Application Guideline",
            "--foreas", "EAE", "--ekdosi", "2011-03", "--egkrisi-apo", "Γιώργος", "--egkrisi-anafora", "21/12/2026",
            "--antigrafa", str(tmp_path / "d"), "--fakelos", str(tmp_path / "p"), "--den-fek-pou", "ea-etics.com",
            "--eidos", eidos, "--simeiosi", SIMEIOSI]  # fmt: skip


def test_entoli_pigi_pliroforiako(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from pagonis_bim.entoles import pigi as entoli

    klhseis: list[tuple[str, frozenset[str]]] = []

    def lipsi(url: str, epitreptoi: frozenset[str] = pigi.EGKEKRIMENES_PIGES) -> bytes | None:
        klhseis.append((url, epitreptoi))
        return PDF

    monkeypatch.setattr(entoli, "lipsi_diktyou", lipsi)
    monkeypatch.setattr(entoli, "wayback_diktyou", lambda u: ("https://web.archive.org/web/20261221150000/" + u, None))
    monkeypatch.setattr(pl.urllib.request, "urlopen", lambda *_a: pytest.fail("δίκτυο"))
    assert main(_orismata(tmp_path, URL_EAE, "kanonistiko")) == 2  # κανονιστικό από ea-etics: όχι
    assert "ea-etics.com" in capsys.readouterr().err and not klhseis
    assert main(_orismata(tmp_path, "https://example.com/a.pdf", "pliroforiako")) == 2
    assert not klhseis
    assert main(_orismata(tmp_path, URL_EAE, "pliroforiako")) == 0
    assert klhseis == [(URL_EAE, pigi.PLIROFORIAKOI_EKDOTES)]
    e = json.loads((tmp_path / "p" / "EAE-ETICS-AG-2011-03.json").read_text(encoding="utf-8"))
    assert e["eidos"] == "pliroforiako" and e["simeiosi"] == SIMEIOSI and pigi.epikyrosi(e) == []


def test_pigi_elegxos_pliroforiako_me_diki_tou_lipsi(tmp_path: Path) -> None:
    f = tmp_path / "piges"
    pigi.grapse(_pliroforiako(), f)
    kanoniki: list[str] = []
    kodikos, _ = elegxos.elegxe_fakelo(
        f, lambda u: kanoniki.append(u), POTE, lipsi_pliroforiakon=lambda u: PDF if u == URL_EAE else None
    )
    assert kodikos == 0 and not kanoniki


def test_kanonas_den_stirizetai_se_pliroforiako() -> None:
    kanones = [
        {"kwdikos": "Κ-001", "vasi": "ΚΕΝΑΚ · EN 13499"},
        {"kwdikos": "Κ-002", "vasi": ["EN 13499", "EAE-ETICS-AG-2011-03"]},
        {"kwdikos": "Κ-003", "nomothesia": ["https://www.EA-ETICS.com/x.pdf"]},
        {"kwdikos": "Κ-004", "simeia": ["πληροφοριακά: EAE-ETICS-AG-2011-03"]},  # σημείωση, όχι βάση: επιτρέπεται
    ]
    ev = pigi.elegxos_vasis_kanonon(kanones, {"EAE-ETICS-AG-2011-03"})
    assert [e.split(":")[0] for e in ev] == ["Κ-002", "Κ-003", "Κ-003"]


def test_pliroforiakoi_kwdikoi(tmp_path: Path) -> None:
    f = tmp_path / "piges"
    pigi.grapse(_pliroforiako(), f)
    pigi.grapse(_eggrafi(), f)
    assert pigi.pliroforiakoi_kwdikoi(f) == {"EAE-ETICS-AG-2011-03"}
    assert pigi.pliroforiakoi_kwdikoi(tmp_path / "den_yparxei") == set()


def test_mitroo_tou_repository_xoris_pliroforiaki_vasi() -> None:
    """Κ-092 σημ. 9 στο repository: κανένας Κ-nnn δεν έχει βάση πληροφοριακή πηγή (mitroo/piges)."""
    kanones = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((REPO / "mitroo").glob("K-*.json"))]
    assert kanones
    assert pigi.elegxos_vasis_kanonon(kanones, pigi.pliroforiakoi_kwdikoi(REPO / "mitroo" / "piges")) == []
