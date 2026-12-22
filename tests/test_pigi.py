"""ΠΗΓ-01 φάση 1: σχήμα της εγγραφής τεκμηρίου, εγκεκριμένες πηγές, sha256, έλεγχος ακεραιότητας."""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim import pigi

POTE = datetime(2026, 12, 19, 0, 37, tzinfo=UTC)
KEIMENO = b"%PDF-1.4 TOTEE 2412/86"
FEK = b"%PDF-1.4 FEK"


def _eggrafi() -> dict[str, Any]:
    return {
        "kwdikos": "TOTEE-2412-86",
        "titlos": "ΤΟΤΕΕ 2412/86 (δοκιμή)",
        "foreas": "ΤΕΕ",
        "ekdosi": "1986",
        "egkrisi_lipsis": {"apo": "Γιώργος", "anafora": "#87, 19/12/2026 02:37"},
        "keimeno": pigi.arxeio(
            "https://web.tee.gr/totee-2412.pdf",
            KEIMENO,
            "piges/TOTEE-2412-86/keimeno.pdf",
            POTE,
            wayback="https://web.archive.org/web/20261219003700/https://web.tee.gr/totee-2412.pdf",
        ),
        "praxi_isxyos": {
            "fek": {"arithmos": "123", "teuxos": "Β", "imerominia": "1986-05-01"},
            "arxeio": pigi.arxeio(
                "https://search.et.gr/fek/123.pdf",
                FEK,
                "piges/TOTEE-2412-86/fek.pdf",
                POTE,
                wayback_sfalma="Save Page Now: HTTP 429",
            ),
        },
        "elegxoi": [],
    }


def test_egkyri_eggrafi() -> None:
    e = _eggrafi()
    assert pigi.epikyrosi(e) == []
    k = e["keimeno"]
    assert k["lifthike_utc"] == "2026-12-19T00:37:00Z"
    assert k["megethos"] == len(KEIMENO)
    assert k["sha256"] == pigi.sha256(KEIMENO) and len(k["sha256"]) == 64
    assert e["praxi_isxyos"]["arxeio"]["wayback"] == {"sfalma": "Save Page Now: HTTP 429"}


@pytest.mark.parametrize("pedio", ["sha256", "url", "lifthike_utc", "wayback", "antigrafo"])
def test_leipei_pedio_apotyxia(pedio: str) -> None:
    e = _eggrafi()
    del e["keimeno"][pedio]
    assert any(s.startswith("keimeno") and pedio in s for s in pigi.epikyrosi(e))


@pytest.mark.parametrize(
    ("pedio", "timi"),
    [
        ("sha256", "ABC"),
        ("url", "http://web.tee.gr/x.pdf"),
        ("lifthike_utc", "19/12/2026"),
        ("megethos", 0),
        ("wayback", {}),
        ("wayback", {"url": "https://example.com/x"}),
    ],
)
def test_lathos_timi_apotyxia(pedio: str, timi: Any) -> None:
    e = _eggrafi()
    e["keimeno"][pedio] = timi
    assert pigi.epikyrosi(e)


def test_leipei_praxi_isxyos() -> None:
    e = _eggrafi()
    del e["praxi_isxyos"]
    assert any("praxi_isxyos" in s for s in pigi.epikyrosi(e))


def test_xoris_fek_rita() -> None:
    e = _eggrafi()
    e["praxi_isxyos"] = {"den_fek": "δεν δημοσιεύθηκε σε ΦΕΚ", "pou_vrethike": "web.tee.gr, σελίδα ΤΟΤΕΕ"}
    assert pigi.epikyrosi(e) == []
    e["praxi_isxyos"] = {"den_fek": "ίσως", "pou_vrethike": "κάπου"}
    assert pigi.epikyrosi(e)


def test_pigi_ektos_listas() -> None:
    e = _eggrafi()
    e["keimeno"]["url"] = "https://example.com/totee.pdf"
    e["praxi_isxyos"]["arxeio"]["url"] = "https://web.tee.gr/fek.pdf"
    sf = pigi.epikyrosi(e)
    assert any(s.startswith("keimeno:") and "example.com" in s for s in sf)
    assert any(s.startswith("praxi_isxyos:") and "web.tee.gr" in s for s in sf)


@pytest.mark.parametrize(
    ("url", "kalo"),
    [
        ("https://web.tee.gr/a.pdf", True),
        ("https://WWW.ET.GR/a.pdf", True),
        ("http://web.tee.gr/a.pdf", False),
        ("https://kakos.web.tee.gr.example.com/a.pdf", False),
        ("https://evil.tee.gr/a.pdf", False),
        ("https://user@web.tee.gr/a.pdf", False),
        ("https://web.tee.gr:8443/a.pdf", False),
        ("ftp://et.gr/a.pdf", False),
        ("https://ia37rg02wpsa01.blob.core.windows.net/fek/02/2023/20230203985.pdf", True),
        ("https://blob.core.windows.net/fek/a.pdf", False),
        ("https://x.ia37rg02wpsa01.blob.core.windows.net/fek/a.pdf", False),
    ],
)
def test_elegxos_url(url: str, kalo: bool) -> None:
    assert (pigi.elegxos_url(url) is None) is kalo


def test_arxeio_wayback_pote_siopi() -> None:
    with pytest.raises(ValueError, match="ποτέ σιωπή"):
        pigi.arxeio("https://et.gr/a.pdf", FEK, "a.pdf", POTE)
    with pytest.raises(ValueError, match="ποτέ σιωπή"):
        pigi.arxeio("https://et.gr/a.pdf", FEK, "a.pdf", POTE, wayback="x", wayback_sfalma="y")
    with pytest.raises(ValueError, match="κενό"):
        pigi.arxeio("https://et.gr/a.pdf", b"", "a.pdf", POTE, wayback_sfalma="y")


def test_utc() -> None:
    athina = timezone(timedelta(hours=2))
    assert pigi.utc(datetime(2026, 12, 19, 2, 37, 5, 999, tzinfo=athina)) == "2026-12-19T00:37:05Z"
    assert pigi.utc().endswith("Z")
    with pytest.raises(ValueError, match="ζώνη"):
        pigi.utc(datetime(2026, 12, 19))


def test_elegxos_akeraiotitas() -> None:
    a = _eggrafi()["keimeno"]
    assert pigi.elegxos_akeraiotitas(a, KEIMENO) == "idio"
    assert pigi.elegxos_akeraiotitas(a, KEIMENO + b" ") == "allaxe"
    assert pigi.elegxos_akeraiotitas(a, None) == "xathike"


def test_grapse_ntetermnistiko_xoris_antikatastasi(tmp_path: Path) -> None:
    e = _eggrafi()
    p = pigi.grapse(e, tmp_path / "piges")
    assert p.name == "TOTEE-2412-86.json"
    assert p.read_bytes() == pigi.json_bytes(copy.deepcopy(e))
    assert json.loads(p.read_text(encoding="utf-8")) == e
    with pytest.raises(FileExistsError):
        pigi.grapse(e, tmp_path / "piges")


def test_grapse_mi_egkyri(tmp_path: Path) -> None:
    e = _eggrafi()
    del e["keimeno"]["sha256"]
    with pytest.raises(ValueError, match="sha256"):
        pigi.grapse(e, tmp_path)
    assert not list(tmp_path.iterdir())


def test_sxhma_fortonetai() -> None:
    assert pigi.sxhma()["$id"].endswith("eggrafi.schema.json")


def test_antigrafo_kai_thyra_kai_sha256() -> None:
    for kakos in ("/etc/x.pdf", "C:/x.pdf", "../x.pdf", "piges\\x.pdf"):
        assert pigi.elegxos_antigrafou(kakos) is not None
    assert pigi.elegxos_antigrafou("piges/TOTEE-2412-86/keimeno.pdf") is None
    assert pigi.elegxos_url("https://www.tee.gr:abc/x") is not None  # όχι ValueError
    e = _eggrafi()
    e["elegxoi"] = [{"pote_utc": "2026-12-19T00:37:00Z", "url": "https://www.tee.gr/x", "apotelesma": "idio"}]
    assert any("sha256" in x for x in pigi.epikyrosi(e))


def test_apothetirio_pdf_ethnikou_typografeiou_egkekrimeno() -> None:
    """Το αποθετήριο PDF των ΦΕΚ (όπου παραπέμπει το search.et.gr) είναι μέρος του Εθνικού Τυπογραφείου."""
    from pagonis_bim.pigi.eggrafi import ETHNIKO_TYPOGRAFEIO

    assert "ia37rg02wpsa01.blob.core.windows.net" in ETHNIKO_TYPOGRAFEIO
