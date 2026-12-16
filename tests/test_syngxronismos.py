"""ΣΥΜΠ-03 Φάση Β: συγχρονισμός μητρώο → _CLAUDE (μετάβαση, χειροκίνητη αλλαγή = ΣΤΟΠ, ιστορικό από το git, αγώνας)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from pagonis_bim.cli import main
from pagonis_bim.mitroo import apothiki, kataxorisi
from pagonis_bim.mitroo import paragogi as pg
from pagonis_bim.mitroo import syngxronismos as sy
from pagonis_bim.mitroo.metafora import metafere
from test_mitroo import EGX, NK, SYN, _pigi

PROSXEDIO = {
    "titlos": "Τρίτος",
    "keimeno": "Κείμενο τρίτου.",
    "simeia": ["1 Ένα."],
    "entoli": {"pote": "17/12/2026 09:00", "frasi": "«ναι»"},
    "vasi": "ISO 9001",
    "pedio": "όλα",
    "json": "TRITOS",
    "nk_plan_keimeno": "K-003 tritos",
}


def _git(repo: Path, *entoli: str) -> str:
    plaisio = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", f"core.hooksPath={repo / '.kena_hooks'}"]
    return subprocess.run(["git", *plaisio, *entoli], cwd=repo, capture_output=True, text=True, check=True).stdout


def _stisimo(tmp_path: Path) -> tuple[Path, Path, Path]:
    """repo με μητρώο σε commit (main) + _CLAUDE με τα αρχικά αρχεία (χωρίς σημάνσεις)."""
    repo = tmp_path / "repo"
    (repo / ".kena_hooks").mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    (repo / ".gitattributes").write_bytes(b"mitroo/** -text\n")  # όπως το repository: byte προς byte
    p = _pigi()
    apothiki.grapse(metafere(p).mitroo, repo / "mitroo")
    _git(repo, "add", "mitroo", ".gitattributes")
    _git(repo, "commit", "-q", "-m", "metafora")
    claude = tmp_path / "ERGO" / "a" / "b" / "c" / "_CLAUDE"
    (claude / "scripts").mkdir(parents=True)
    for onoma, keimeno in ((sy.EGX, EGX), (sy.SYN, SYN), (sy.MIT, p.mitroo), (sy.NK, NK)):
        (claude / onoma).write_bytes(keimeno.encode("utf-8"))
    (claude / sy.ISTORIKO).write_bytes("# ΙΣΤΟΡΙΚΟ\n\n**παλιά εγγραφή.**\n".encode())
    return repo, repo / "mitroo", claude


def _diavase(d: Path) -> str:
    return d.read_bytes().decode("utf-8")


def test_metavasi_simanseis_antigrafa_idempotent(tmp_path: Path) -> None:
    repo, mitroo, claude = _stisimo(tmp_path)
    ap = sy.proetoimasia(claude, mitroo, repo=repo)
    assert {e.diadromi.name for e in ap.eggrafes} == {sy.EGX, sy.SYN, "neo_ktirio.py"}  # το json ίδιο
    assert set(ap.proeleysi.values()) == {"δέντρο εργασίας"}
    sy.efarmogi(ap, claude, "2026-12-16_2340")
    assert _diavase(claude / sy.EGX) == pg.SIMANSI_MD + EGX
    assert pg.SYNEXEIA_ARXI in _diavase(claude / sy.SYN) and _diavase(claude / sy.SYN).endswith("ΤΕΧΝΙΚΑ\n")
    assert pg.NK_ARXI in _diavase(claude / sy.NK)
    backup = claude / "scripts" / "_backup"
    assert _diavase(backup / "ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ_2026-12-16_2340.md") == EGX
    assert sorted(x.name for x in backup.iterdir()) == sorted(
        ["ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ_2026-12-16_2340.md", "ΣΥΝΕΧΕΙΑ_ΝΕΑ_ΣΥΝΕΔΡΙΑ_2026-12-16_2340.md",
         "neo_ktirio_2026-12-16_2340.py"]
    )  # fmt: skip
    assert sy.proetoimasia(claude, mitroo, repo=repo).eggrafes == []  # δεύτερη φορά: τίποτα
    # το ΜΗ παραγόμενο μέρος του ΣΥΝΕΧΕΙΑ αλλάζει ελεύθερα και μένει
    (claude / sy.SYN).write_bytes(_diavase(claude / sy.SYN).replace("ΤΕΧΝΙΚΑ", "ΤΕΧΝΙΚΑ 2").encode())
    assert sy.proetoimasia(claude, mitroo, repo=repo).eggrafes == []


def test_xeirokiniti_allagi_se_paragomeno_stop(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo, mitroo, claude = _stisimo(tmp_path)
    sy.efarmogi(sy.proetoimasia(claude, mitroo, repo=repo), claude, "t1")
    (claude / sy.SYN).write_bytes(_diavase(claude / sy.SYN).replace("- γενικό", "- γενικό ΜΕ ΤΟ ΧΕΡΙ").encode())
    with pytest.raises(sy.SfalmaSyngxronismou, match=r"ΣΤΟΠ.*ΣΥΝΕΧΕΙΑ"):
        sy.proetoimasia(claude, mitroo, repo=repo)
    prin = _diavase(claude / sy.SYN)
    args = ["mitroo", "syngxronismos", "--claude", str(claude), "--mitroo", str(mitroo), "--efarmogi"]
    assert main(args) == 3
    assert "ΣΤΟΠ" in capsys.readouterr().err and _diavase(claude / sy.SYN) == prin  # τίποτα δεν γράφτηκε


def test_neos_kanonas_apo_git_istoriko_hmerologio(tmp_path: Path) -> None:
    repo, mitroo, claude = _stisimo(tmp_path)
    sy.efarmogi(sy.proetoimasia(claude, mitroo, repo=repo), claude, "t1")
    m = apothiki.diavase(mitroo)
    k = kataxorisi.neos_kanonas(m, PROSXEDIO)
    kataxorisi.prosthese(m, k)
    apothiki.grapse(m, mitroo)
    _git(repo, "add", "mitroo")
    _git(repo, "commit", "-q", "-m", "kanonas(Κ-003): Τρίτος")
    sha = _git(repo, "rev-parse", "--short", "HEAD").strip()
    ap = sy.proetoimasia(claude, mitroo, repo=repo)
    assert ap.proeleysi[sy.EGX] not in (None, "δέντρο εργασίας")  # τα σημερινά = παλαιότερη έκδοση: δεκτό
    sy.efarmogi(ap, claude, "t2")
    assert "## 3. Τρίτος" in _diavase(claude / sy.EGX)
    ist = _diavase(claude / sy.ISTORIKO)
    assert ist.startswith("# ΙΣΤΟΡΙΚΟ\n\n**παλιά εγγραφή.**\n\n**") and f"commit {sha}" in ist
    (hmerologio,) = (claude.parents[3] / "_ΗΜΕΡΟΛΟΓΙΟ").iterdir()
    assert "Νέος κανόνας: Τρίτος" in _diavase(hmerologio)
    assert sy.proetoimasia(claude, mitroo, repo=repo).eggrafes == []  # ιστορικό / ημερολόγιο: μία φορά
    # αλλαγή υπάρχοντος κανόνα: γραμμή «αλλαγή μέσω μητρώου», χωρίς ημερολόγιο
    (mitroo / "K-001.md").write_bytes(b"\xce\xbd\xce\xad\xce\xbf\n\n")
    _git(repo, "commit", "-q", "-am", "kanonas(Κ-001): νέο σώμα")
    sy.efarmogi(sy.proetoimasia(claude, mitroo, repo=repo), claude, "t3")
    assert "Κ-001 (αλλαγή μέσω μητρώου):** νέο σώμα" in _diavase(claude / sy.ISTORIKO)


def test_frahtes(tmp_path: Path) -> None:
    repo, mitroo, claude = _stisimo(tmp_path)
    (mitroo / "K-001.md").write_bytes(b"x\n")
    with pytest.raises(sy.SfalmaSyngxronismou, match="χωρίς commit"):
        sy.proetoimasia(claude, mitroo, repo=repo)
    _git(repo, "checkout", "-q", "--", "mitroo")
    _git(repo, "switch", "-q", "-c", "allos")
    with pytest.raises(sy.SfalmaSyngxronismou, match="από το main"):
        sy.proetoimasia(claude, mitroo, repo=repo)
    ap = sy.proetoimasia(claude, mitroo, apo_klado=True, repo=repo)
    (claude / sy.EGX).write_bytes(b"allaxe stin pora\n")  # γράφει κάποιος άλλος ανάμεσα
    with pytest.raises(sy.SfalmaSyngxronismou, match="άλλαξε την ώρα"):
        sy.efarmogi(ap, claude, "t1")
    assert _diavase(claude / sy.EGX) == "allaxe stin pora\n"


def test_ekdosi_ektos_head_stop(tmp_path: Path) -> None:
    """Τα αρχεία βγήκαν από κλάδο χωρίς merge → συγχρονισμός από το main θα έσβηνε αλλαγές → ΣΤΟΠ."""
    repo, mitroo, claude = _stisimo(tmp_path)
    sy.efarmogi(sy.proetoimasia(claude, mitroo, repo=repo), claude, "t1")
    _git(repo, "switch", "-q", "-c", "klados")
    (mitroo / "K-001.md").write_bytes(b"\xce\xbd\xce\xad\xce\xbf\n\n")
    _git(repo, "commit", "-q", "-am", "kanonas(Κ-001): στον κλάδο")
    sy.efarmogi(sy.proetoimasia(claude, mitroo, apo_klado=True, repo=repo), claude, "t2")
    _git(repo, "switch", "-q", "main")
    with pytest.raises(sy.SfalmaSyngxronismou, match="ΔΕΝ περιέχεται στο HEAD"):
        sy.proetoimasia(claude, mitroo, repo=repo)
