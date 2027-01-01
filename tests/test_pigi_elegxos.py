"""ΠΗΓ-01 φάση 2: περιοδικός έλεγχος εγγραφών (χωρίς δίκτυο· η λήψη δίνεται ως συνάρτηση)."""

from __future__ import annotations

import json
import urllib.error
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from tests.test_pigi import FEK, KEIMENO, _eggrafi

from pagonis_bim import pigi
from pagonis_bim.cli import main
from pagonis_bim.pigi import elegxos

POTE = datetime(2027, 1, 19, 0, 0, tzinfo=UTC)
URL_K = "https://web.tee.gr/totee-2412.pdf"
URL_F = "https://search.et.gr/fek/123.pdf"


def _fakelos(tmp_path: Path) -> Path:
    f = tmp_path / "piges"
    pigi.grapse(_eggrafi(), f)
    return f


def _lipsi(ana_url: dict[str, bytes | None]) -> Any:
    return lambda url: ana_url.get(url)


def test_ola_idia_kodikos_0_kai_prosthiki_elegxon(tmp_path: Path) -> None:
    f = _fakelos(tmp_path)
    kodikos, minymata = elegxos.elegxe_fakelo(f, _lipsi({URL_K: KEIMENO, URL_F: FEK}), POTE)
    assert kodikos == 0 and len(minymata) == 2
    e = json.loads((f / "TOTEE-2412-86.json").read_text(encoding="utf-8"))
    assert [g["apotelesma"] for g in e["elegxoi"]] == ["idio", "idio"]
    assert e["elegxoi"][0]["pote_utc"] == "2027-01-19T00:00:00Z"
    assert pigi.epikyrosi(e) == []


def test_allaxe_i_xathike_kodikos_1_kai_to_arxeio_menei_egkyro(tmp_path: Path) -> None:
    f = _fakelos(tmp_path)
    kodikos, minymata = elegxos.elegxe_fakelo(f, _lipsi({URL_K: b"%PDF-1.4 allo", URL_F: None}), POTE)
    assert kodikos == 1
    assert minymata == [f"TOTEE-2412-86: allaxe · {URL_K}", f"TOTEE-2412-86: xathike · {URL_F}"]
    e = json.loads((f / "TOTEE-2412-86.json").read_text(encoding="utf-8"))
    assert "sha256" in e["elegxoi"][0] and "sha256" not in e["elegxoi"][1]
    assert pigi.epikyrosi(e) == []
    # δεύτερος έλεγχος: μόνο προσθήκη, τα παλιά μένουν
    elegxos.elegxe_fakelo(f, _lipsi({URL_K: KEIMENO, URL_F: FEK}), POTE)
    e = json.loads((f / "TOTEE-2412-86.json").read_text(encoding="utf-8"))
    assert len(e["elegxoi"]) == 4 and e["elegxoi"][0]["apotelesma"] == "allaxe"


def test_akyri_eggrafi_den_agizetai(tmp_path: Path) -> None:
    f = _fakelos(tmp_path)
    p = f / "TOTEE-2412-86.json"
    e = json.loads(p.read_text(encoding="utf-8"))
    del e["keimeno"]["sha256"]
    p.write_text(json.dumps(e), encoding="utf-8")
    prin = p.read_bytes()
    with pytest.raises(ValueError, match="μη έγκυρη εγγραφή"):
        elegxos.elegxe_fakelo(f, _lipsi({}), POTE)
    assert p.read_bytes() == prin


def test_lipsi_diktyou_den_kanei_diktyo_gia_mi_egkekrimeni_pigi(monkeypatch: pytest.MonkeyPatch) -> None:
    def apagorevmeno(*a: Any, **k: Any) -> Any:
        raise AssertionError("δεν έπρεπε να γίνει δίκτυο")

    monkeypatch.setattr("urllib.request.build_opener", apagorevmeno)
    assert elegxos.lipsi_diktyou("https://example.com/a.pdf") is None
    assert elegxos.lipsi_diktyou("http://web.tee.gr/a.pdf") is None


def test_lipsi_diktyou_apotyxia_kai_epityxia(monkeypatch: pytest.MonkeyPatch) -> None:
    class Apantisi:
        def __init__(self, b: bytes) -> None:
            self.b = b

        def __enter__(self) -> Apantisi:
            return self

        def __exit__(self, *a: object) -> None:
            return None

        def read(self, n: int) -> bytes:
            return self.b[:n]

    class Anoigma:
        def __init__(self, apantisi: bytes | None) -> None:
            self.apantisi = apantisi

        def open(self, url: str, timeout: int) -> Apantisi:
            if self.apantisi is None:
                raise urllib.error.URLError("εκτός")
            return Apantisi(self.apantisi)

    for apantisi, anamenomeno in [(KEIMENO, KEIMENO), (None, None), (b"", None)]:
        monkeypatch.setattr("urllib.request.build_opener", lambda *a, ap=apantisi: Anoigma(ap))
        assert elegxos.lipsi_diktyou(URL_K) == anamenomeno
    monkeypatch.setattr(elegxos, "ORIO_BYTES", 3)
    monkeypatch.setattr("urllib.request.build_opener", lambda *a: Anoigma(KEIMENO))
    assert elegxos.lipsi_diktyou(URL_K) is None


def test_anakateythynsi_ektos_listas_aporriptetai() -> None:
    h = elegxos._MonoEgkekrimenes()
    with pytest.raises(urllib.error.URLError, match="ανακατεύθυνση απορρίφθηκε"):
        h.redirect_request(None, None, 302, "Found", {}, "https://example.com/x.pdf")


def test_entoli_pigi_elegxos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    f = _fakelos(tmp_path)
    monkeypatch.setattr("pagonis_bim.entoles.pigi_elegxos.lipsi_diktyou", _lipsi({URL_K: KEIMENO, URL_F: FEK}))
    assert main(["pigi-elegxos", "--fakelos", str(f)]) == 0
    assert "✓ pigi-elegxos: 2 αρχεία" in capsys.readouterr().out
    monkeypatch.setattr("pagonis_bim.entoles.pigi_elegxos.lipsi_diktyou", _lipsi({}))
    assert main(["pigi-elegxos", "--fakelos", str(f)]) == 1
    assert main(["pigi-elegxos", "--fakelos", str(tmp_path / "den_yparxei")]) == 2
    (f / "kako.json").write_text("{}", encoding="utf-8")
    assert main(["pigi-elegxos", "--fakelos", str(f)]) == 2


def test_oi_eggrafes_deixnoun_to_idio_to_arxeio_oxi_selida() -> None:
    """Σελίδα (π.χ. search.et.gr/fek/?fekId=…) αλλάζει σε κάθε φόρτωση και δίνει ψεύτικο «allaxe» (#771)."""
    fakelos = Path(__file__).resolve().parents[1] / "mitroo" / "piges"
    eggrafes = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(fakelos.glob("*.json"))]
    assert eggrafes
    assert [u for e in eggrafes for u in elegxos.arxeia_url(e) if not u.lower().endswith(".pdf")] == []
