"""ΠΗΓ-01 φάση 3: λήψη εγγράφου + πράξης ισχύος (χωρίς δίκτυο· λήψη και Wayback ως συναρτήσεις)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from tests.test_pigi import FEK, KEIMENO

from pagonis_bim import pigi
from pagonis_bim.cli import main
from pagonis_bim.pigi import lipsi as pl

POTE = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
URL_K = "https://web.tee.gr/totee-2412.pdf"
URL_F = "https://search.et.gr/fek/123.pdf"
SNAP = "https://web.archive.org/web/20261221120000/"
META = {
    "kwdikos": "TOTEE-2412-86",
    "titlos": "ΤΟΤΕΕ 2412/86 (δοκιμή)",
    "foreas": "ΤΕΕ",
    "ekdosi": "1986",
    "egkrisi_lipsis": {"apo": "Γιώργος", "anafora": "#87"},
}
PRAXI = {"url": URL_F, "fek": {"arithmos": "123", "teuxos": "Β", "imerominia": "1986-05-01"}}


def _lipsi(url: str) -> bytes | None:
    return {URL_K: KEIMENO, URL_F: FEK}.get(url)


def _wayback_ok(url: str) -> tuple[str | None, str | None]:
    return SNAP + url, None


def _xoris_diktyo(*_a: Any) -> Any:
    raise AssertionError("κίνηση στο δίκτυο πριν από τους ελέγχους")


@pytest.fixture(autouse=True)
def _kanena_diktyo(monkeypatch: pytest.MonkeyPatch) -> None:
    """Κανένα τεστ δεν βγαίνει στο δίκτυο: οι πραγματικές λήψεις της εντολής αντικαθίστανται."""
    from pagonis_bim.entoles import pigi as entoli

    monkeypatch.setattr(entoli, "lipsi_diktyou", _xoris_diktyo)
    monkeypatch.setattr(entoli, "wayback_diktyou", _xoris_diktyo)
    monkeypatch.setattr(pl.urllib.request, "urlopen", _xoris_diktyo)


def _kalese(
    tmp_path: Path,
    wayback: Any = _wayback_ok,
    praxi: Any = PRAXI,
    url: str = URL_K,
    meta: Any = None,
    lipsi: Any = _lipsi,
    antigrafa: Path | None = None,
) -> tuple[Path, list[str]]:
    return pl.lipsi_eggrafis(
        meta=dict(META if meta is None else meta),
        url_keimenou=url,
        praxi=praxi,
        fakelos_eggrafon=tmp_path / "piges",
        fakelos_antigrafon=antigrafa or tmp_path / "dedomena",
        lipsi=lipsi,
        wayback=wayback,
        pote=POTE,
    )


def test_egkyri_eggrafi_kai_antigrafa(tmp_path: Path) -> None:
    eggrafi, minymata = _kalese(tmp_path)
    e = json.loads(eggrafi.read_text(encoding="utf-8"))
    assert minymata == [] and pigi.epikyrosi(e) == []
    assert e["keimeno"]["sha256"] == pigi.sha256(KEIMENO)
    assert e["keimeno"]["wayback"] == {"url": SNAP + URL_K}
    assert (tmp_path / "dedomena" / "piges/TOTEE-2412-86/keimeno.pdf").read_bytes() == KEIMENO
    assert (tmp_path / "dedomena" / "piges/TOTEE-2412-86/fek.pdf").read_bytes() == FEK


def test_wayback_apotyxia_ginetai_sfalma_kai_minyma(tmp_path: Path) -> None:
    eggrafi, minymata = _kalese(tmp_path, wayback=lambda _u: (None, "Save Page Now: HTTP 429"))
    e = json.loads(eggrafi.read_text(encoding="utf-8"))
    assert e["keimeno"]["wayback"] == {"sfalma": "Save Page Now: HTTP 429"}
    assert len(minymata) == 2 and "HTTP 429" in minymata[0]


def test_den_fek(tmp_path: Path) -> None:
    praxi = {"den_fek": "δεν δημοσιεύθηκε σε ΦΕΚ", "pou_vrethike": "web.tee.gr"}
    eggrafi, _ = _kalese(tmp_path, praxi=praxi)
    assert "den_fek" in json.loads(eggrafi.read_text(encoding="utf-8"))["praxi_isxyos"]
    assert not (tmp_path / "dedomena" / "piges/TOTEE-2412-86/fek.pdf").exists()


def test_mi_egkekrimeni_pigi_den_grafei_tipota(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"example\.com"):
        _kalese(tmp_path, url="https://example.com/x.pdf")
    assert not (tmp_path / "piges").exists() and not (tmp_path / "dedomena").exists()


def test_apotyxia_lipsis_fek_den_grafei_tipota(tmp_path: Path) -> None:
    praxi = {**PRAXI, "url": "https://search.et.gr/den-yparxei.pdf"}
    with pytest.raises(ValueError, match="η λήψη απέτυχε"):
        _kalese(tmp_path, praxi=praxi)
    assert not (tmp_path / "dedomena").exists()


def test_yparxousa_eggrafi_den_antikathistatai(tmp_path: Path) -> None:
    _kalese(tmp_path)
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        _kalese(tmp_path)


def test_yparxon_fek_den_grafei_tipota(tmp_path: Path) -> None:
    """Κανένας προορισμός δεν πρέπει να υπάρχει: με υπάρχον fek.pdf δεν γράφεται ούτε το keimeno, ούτε λήψη."""
    fek = tmp_path / "dedomena" / "piges/TOTEE-2412-86/fek.pdf"
    fek.parent.mkdir(parents=True)
    fek.write_bytes(b"palio")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        _kalese(tmp_path, lipsi=_xoris_diktyo, wayback=_xoris_diktyo)
    assert fek.read_bytes() == b"palio"
    assert sorted(p.name for p in fek.parent.iterdir()) == ["fek.pdf"]
    assert not (tmp_path / "piges").exists()


def test_apotyxia_eggrafis_svinei_ta_antigrafa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def xalasmeni(*_a: Any) -> Path:
        raise OSError("ο δίσκος γέμισε")

    monkeypatch.setattr(pl, "grapse", xalasmeni)
    with pytest.raises(OSError, match="γέμισε"):
        _kalese(tmp_path)
    assert not any(p.is_file() for p in (tmp_path / "dedomena").rglob("*"))
    assert not (tmp_path / "dedomena").exists()  # ούτε ο άδειος piges/<kwdikos>/ (ούτε ο φάκελος που φτιάχτηκε τώρα)


def test_apotyxia_eggrafis_kratei_ton_yparxonta_fakelo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Η επαναφορά σβήνει μόνο φακέλους που φτιάχτηκαν τώρα· ο υπάρχων φάκελος και το περιεχόμενό του μένουν."""

    def xalasmeni(*_a: Any) -> Path:
        raise OSError("ο δίσκος γέμισε")

    allo = tmp_path / "dedomena" / "piges" / "ALLO" / "keimeno.pdf"
    allo.parent.mkdir(parents=True)
    allo.write_bytes(b"x")
    monkeypatch.setattr(pl, "grapse", xalasmeni)
    with pytest.raises(OSError):
        _kalese(tmp_path)
    assert not (tmp_path / "dedomena" / "piges" / "TOTEE-2412-86").exists()
    assert allo.read_bytes() == b"x"


@pytest.mark.parametrize(
    ("allagi", "minima"),
    [
        ({"kwdikos": "kako kwdikos"}, "kwdikos"),
        ({"kwdikos": "../ESO"}, "kwdikos"),
        ({"titlos": ""}, "titlos"),
        ({"kwdikos": "CON"}, "kwdikos"),
        ({"kwdikos": "NUL"}, "kwdikos"),
        ({"kwdikos": "AUX.2412"}, "kwdikos"),
        ({"kwdikos": "PRN"}, "kwdikos"),
        ({"kwdikos": "COM1"}, "kwdikos"),
        ({"kwdikos": "LPT9"}, "kwdikos"),
        ({"kwdikos": "TOTEE-2412."}, "kwdikos"),
        ({"kwdikos": "A."}, "kwdikos"),
    ],
)
def test_akyra_meta_prin_apo_to_diktyo(tmp_path: Path, allagi: dict[str, str], minima: str) -> None:
    with pytest.raises(ValueError, match=minima):
        _kalese(tmp_path, meta={**META, **allagi}, lipsi=_xoris_diktyo, wayback=_xoris_diktyo)
    assert not (tmp_path / "piges").exists() and not (tmp_path / "dedomena").exists()


def test_fek_apo_foreas_kai_keimeno_apo_et_prin_apo_to_diktyo(tmp_path: Path) -> None:
    """Φορέας URL: το κείμενο μόνο από εγκεκριμένο φορέα, ο ΦΕΚ μόνο από το Εθνικό Τυπογραφείο, χωρίς λήψη."""
    with pytest.raises(ValueError, match="praxi_isxyos"):
        _kalese(tmp_path, praxi={**PRAXI, "url": URL_K}, lipsi=_xoris_diktyo, wayback=_xoris_diktyo)
    with pytest.raises(ValueError, match="example\\.com"):
        _kalese(tmp_path, url="https://example.com/a.pdf", lipsi=_xoris_diktyo, wayback=_xoris_diktyo)
    with pytest.raises(ValueError, match="fek"):
        _kalese(tmp_path, praxi={**PRAXI, "fek": {"arithmos": "1"}}, lipsi=_xoris_diktyo, wayback=_xoris_diktyo)


def test_antigrafa_oxi_sto_repository_oute_public(tmp_path: Path) -> None:
    repo = Path(pl.__file__).resolve().parents[3]
    for fakelos in (repo / "dedomena", tmp_path / "public" / "x"):
        with pytest.raises(ValueError, match="--antigrafa"):
            _kalese(tmp_path, antigrafa=fakelos, lipsi=_xoris_diktyo, wayback=_xoris_diktyo)
        assert not fakelos.exists()
    allo_repo = tmp_path / "allo"
    (allo_repo / ".git").mkdir(parents=True)
    with pytest.raises(ValueError, match="repository"):
        _kalese(tmp_path, antigrafa=allo_repo / "a", lipsi=_xoris_diktyo, wayback=_xoris_diktyo)


def test_epektasi_xoris_katalixi() -> None:
    assert pl._epektasi("https://web.tee.gr/a/b") == ".bin"
    assert pl._epektasi("https://web.tee.gr/a/b.PDF?x=1") == ".pdf"


def test_entoli_pigi_orismata(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kodikos = main(
        ["pigi", URL_K, "--kwdikos", "X-1", "--titlos", "t", "--foreas", "f", "--egkrisi-apo", "a",
         "--egkrisi-anafora", "b", "--antigrafa", str(tmp_path), "--fakelos", str(tmp_path / "p"), "--fek-url", URL_F]
    )  # fmt: skip
    assert kodikos == 2 and "τέσσερα --fek-*" in capsys.readouterr().err


def test_entoli_pigi_diktyo_mi_egkekrimeno(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kodikos = main(
        ["pigi", "https://example.com/x.pdf", "--kwdikos", "X-1", "--titlos", "t", "--foreas", "f",
         "--egkrisi-apo", "a", "--egkrisi-anafora", "b", "--antigrafa", str(tmp_path),
         "--fakelos", str(tmp_path / "p"), "--den-fek-pou", "x"]
    )  # fmt: skip
    assert kodikos == 2 and "example.com" in capsys.readouterr().err


def test_entoli_pigi_antigrafa_sto_repository(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = Path(pl.__file__).resolve().parents[3]
    kodikos = main(
        ["pigi", URL_K, "--kwdikos", "X-1", "--titlos", "t", "--foreas", "f", "--egkrisi-apo", "a",
         "--egkrisi-anafora", "b", "--antigrafa", str(repo / "piges_dedomena"), "--fakelos", str(tmp_path / "p"),
         "--den-fek-pou", "x"]
    )  # fmt: skip
    assert kodikos == 2 and "--antigrafa" in capsys.readouterr().err
    assert not (repo / "piges_dedomena").exists()


def test_entoli_pigi_epityxia_me_pseytiko_diktyo(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from pagonis_bim.entoles import pigi as entoli

    monkeypatch.setattr(entoli, "lipsi_diktyou", _lipsi)
    monkeypatch.setattr(entoli, "wayback_diktyou", lambda _u: (None, "Save Page Now: HTTP 429"))
    kodikos = main(
        ["pigi", URL_K, "--kwdikos", "TOTEE-2412-86", "--titlos", "t", "--foreas", "ΤΕΕ", "--egkrisi-apo", "a",
         "--egkrisi-anafora", "b", "--antigrafa", str(tmp_path / "d"), "--fakelos", str(tmp_path / "p"),
         "--fek-url", URL_F, "--fek-arithmos", "123", "--fek-teuxos", "Β", "--fek-imerominia", "1986-05-01"]
    )  # fmt: skip
    assert kodikos == 1  # γράφτηκε, αλλά το Wayback απέτυχε: ποτέ σιωπή
    assert "HTTP 429" in capsys.readouterr().err
    assert (tmp_path / "p" / "TOTEE-2412-86.json").is_file()


def test_wayback_diktyou_me_pseytiko_urlopen(monkeypatch: pytest.MonkeyPatch) -> None:
    class Apantisi:
        def __init__(self, url: str, topothesia: str | None = None) -> None:
            self.url, self.headers = url, {"Content-Location": topothesia} if topothesia else {}

        def __enter__(self) -> Apantisi:
            return self

        def __exit__(self, *_a: Any) -> None:
            return None

        def geturl(self) -> str:
            return self.url

    monkeypatch.setattr(pl.urllib.request, "urlopen", lambda u, timeout: Apantisi(SNAP + URL_K))
    assert pl.wayback_diktyou(URL_K) == (SNAP + URL_K, None)
    monkeypatch.setattr(pl.urllib.request, "urlopen", lambda u, timeout: Apantisi(u, "/web/20261221120000/" + URL_K))
    assert pl.wayback_diktyou(URL_K) == (SNAP + URL_K, None)
    monkeypatch.setattr(pl.urllib.request, "urlopen", lambda u, timeout: Apantisi(u))
    assert pl.wayback_diktyou(URL_K)[1] == "Save Page Now: δεν επέστρεψε διεύθυνση στιγμιοτύπου"

    def lathos(u: str, timeout: int) -> Any:
        raise TimeoutError

    monkeypatch.setattr(pl.urllib.request, "urlopen", lathos)
    assert pl.wayback_diktyou(URL_K) == (None, "Save Page Now: TimeoutError")


@pytest.mark.parametrize("kwdikos", ["CONSOLE-1", "COM10", "LPT0", "NULL", "A", "TOTEE-2412.86", "X_"])
def test_kwdikos_paromoioi_me_desmeymena_epitrepontai(kwdikos: str) -> None:
    from pagonis_bim.pigi.eggrafi import epikyrosi

    sfalmata = epikyrosi({"kwdikos": kwdikos})
    assert sfalmata and not [e for e in sfalmata if e.startswith("kwdikos:")]


@pytest.mark.parametrize("onoma", ["_CLAUDE", "_claude", "_Claude"])
def test_antigrafa_kai_fakelos_oxi_kato_apo_claude(tmp_path: Path, onoma: str) -> None:
    claude = tmp_path / "ΦΩΤΟΡΕΑΛΙΣΜΟΙ" / onoma
    with pytest.raises(ValueError, match=r"--antigrafa.*_CLAUDE"):
        _kalese(tmp_path, antigrafa=claude / "piges", lipsi=_xoris_diktyo, wayback=_xoris_diktyo)
    with pytest.raises(ValueError, match=r"--fakelos.*_CLAUDE"):
        pl.lipsi_eggrafis(
            meta=dict(META),
            url_keimenou=URL_K,
            praxi=PRAXI,
            fakelos_eggrafon=claude / "mitroo",
            fakelos_antigrafon=tmp_path / "dedomena",
            lipsi=_xoris_diktyo,
            wayback=_xoris_diktyo,
        )
    assert not claude.exists() and not (tmp_path / "dedomena").exists()
