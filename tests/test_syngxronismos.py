"""ΣΥΜΠ-03 Φάση Β: συγχρονισμός μητρώο → _CLAUDE (μετάβαση, χειροκίνητη αλλαγή = ΣΤΟΠ, ιστορικό από το git, αγώνας)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from pagonis_bim.cli import main
from pagonis_bim.mitroo import apothiki, kataxorisi, topika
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


# ---------------------------------------------------------------- τοπικές τιμές (ΚΑΘΟΛ-02)· όλες φανταστικές
TIMES = {"<ΕΡΓΟ>": 'Ο "Βράχος" \\1', "<ERGO>": 'O "VRACHOS" \\1', "<ΠΡΟΣΩΠΟ_1>": "Μ. Δοκιμή", "TX": "-12.5"}


def _me_symvola(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Όπως το ``_stisimo``, με σύμβολα σε σώμα, πεδίο, NK_PLAN και ΣΥΝΕΧΕΙΑ σε νεότερο commit."""
    repo, mitroo, claude = _stisimo(tmp_path)
    m = apothiki.diavase(mitroo)
    m.kanones["Κ-001"].soma = "X = 100x + TX, MODEL_TX, TZ, <ΕΡΓΟ>\n\n"
    m.kanones["Κ-002"].dedomena["keimeno"] = "Bcc <ΠΡΟΣΩΠΟ_1> για το <ΕΡΓΟ>"
    m.nk_plan.append({"grammi": ["02", "<ERGO>", "ETOIMO", "x"], "esoxi": 1})
    m.synexeia.append({"grammi": "- Bcc <ΠΡΟΣΩΠΟ_1>"})
    apothiki.grapse(m, mitroo)
    _git(repo, "add", "mitroo")
    _git(repo, "commit", "-q", "-m", "kanonas(Κ-001): σύμβολα του <ΕΡΓΟ>")
    return repo, mitroo, claude


def _topiko(tmp_path: Path, times: object) -> Path:
    p = tmp_path / "ergo.json"
    p.write_text(json.dumps({"antigrafo_pigi": "x", topika.KLEIDI: times}), encoding="utf-8-sig")
    return p


def test_topikes_times_sto_claude_kai_deyteri_fora_tipota(tmp_path: Path) -> None:
    repo, mitroo, claude = _me_symvola(tmp_path)
    times = topika.diavase_times(_topiko(tmp_path, TIMES))
    ap = sy.proetoimasia(claude, mitroo, repo=repo, times=times)
    assert ap.leipoun == ["TZ"]
    sy.efarmogi(ap, claude, "t1")
    assert f"X = 100x + -12.5, MODEL_TX, TZ, {TIMES['<ΕΡΓΟ>']}" in _diavase(claude / sy.EGX)
    assert "- Bcc Μ. Δοκιμή\n" in _diavase(claude / sy.SYN)
    (k2,) = [k for k in json.loads(_diavase(claude / sy.MIT))["kanones"] if k["kwdikos"] == "Κ-002"]
    assert k2["keimeno"] == f"Bcc Μ. Δοκιμή για το {TIMES['<ΕΡΓΟ>']}"
    assert repr(TIMES["<ERGO>"]) in _diavase(claude / sy.NK)  # εισαγωγικά και κάθετος με διαφυγή Python
    assert f"σύμβολα του {TIMES['<ΕΡΓΟ>']}" in _diavase(claude / sy.ISTORIKO)
    assert sy.proetoimasia(claude, mitroo, repo=repo, times=times).eggrafes == []
    assert "<ΕΡΓΟ>" in _diavase(mitroo / "K-001.md")  # η πηγή μένει με σύμβολα


def test_timi_pou_prostithetai_argotera_den_einai_xeirokiniti_allagi(tmp_path: Path) -> None:
    repo, mitroo, claude = _me_symvola(tmp_path)
    for i, times in enumerate(({}, {"<ΕΡΓΟ>": "Βράχος"}, {"<ΕΡΓΟ>": "Βράχος", "TX": "3", "TZ": "4"})):
        sy.efarmogi(sy.proetoimasia(claude, mitroo, repo=repo, times=times), claude, f"t{i}")
        assert sy.proetoimasia(claude, mitroo, repo=repo, times=times).eggrafes == []
    assert "100x + 3, MODEL_TX, 4, Βράχος" in _diavase(claude / sy.EGX)
    (claude / sy.EGX).write_bytes(_diavase(claude / sy.EGX).replace("Βράχος", "Λόφος").encode())
    with pytest.raises(sy.SfalmaSyngxronismou, match=r"ΣΤΟΠ.*ΕΓΧΕΙΡΙΔΙΟ"):
        sy.proetoimasia(claude, mitroo, repo=repo, times=times)


def test_xoris_topiko_arxeio_menoun_ta_symvola_me_proeidopoihsh(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, mitroo, claude = _me_symvola(tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "adeio"))
    args = ["mitroo", "syngxronismos", "--claude", str(claude), "--mitroo", str(mitroo), "--efarmogi"]
    assert main(args) == 0
    err = capsys.readouterr().err
    assert all(s in err for s in ("<ΕΡΓΟ>", "<ΠΡΟΣΩΠΟ_1>", "TX", "TZ"))
    assert "<ΕΡΓΟ>" in _diavase(claude / sy.EGX)
    # με το αρχείο: οι τιμές γράφονται αλλά δεν τυπώνονται
    arxeio = tmp_path / "adeio" / "Pagonis"
    arxeio.mkdir(parents=True)
    _topiko(arxeio, TIMES)
    assert main(args) == 3  # αντίγραφο του ίδιου λεπτού: τίποτα δεν σβήνεται
    shutil.rmtree(claude / "scripts" / "_backup")
    capsys.readouterr()
    assert main(args) == 0
    exodos = capsys.readouterr()
    assert "Δοκιμή" in _diavase(claude / sy.SYN) and "Μ. Δοκιμή" not in exodos.out + exodos.err


@pytest.mark.parametrize(
    "times", [["<ΕΡΓΟ>"], {"<ERGOO>": "x"}, {"<ΕΡΓΟ>": None}, {"<ERGO>": "Βράχος"}, {"<ΕΡΓΟ>": "a <ERGO>"}]
)
def test_lathos_topikes_times_den_grafoun_tipota(tmp_path: Path, times: object) -> None:
    with pytest.raises(topika.SfalmaTopikon):
        topika.diavase_times(_topiko(tmp_path, times))


def test_hmerologio_den_ksanagrafei_kanona_me_symvolo_ston_titlo(tmp_path: Path) -> None:
    repo, mitroo, claude = _stisimo(tmp_path)
    m = apothiki.diavase(mitroo)
    kataxorisi.prosthese(m, kataxorisi.neos_kanonas(m, PROSXEDIO | {"titlos": "Τρίτος <ΕΡΓΟ>"}))
    apothiki.grapse(m, mitroo)
    _git(repo, "add", "mitroo")
    _git(repo, "commit", "-q", "-m", "kanonas(Κ-003): Τρίτος")
    sy.efarmogi(sy.proetoimasia(claude, mitroo, repo=repo), claude, "t1")
    ap = sy.proetoimasia(claude, mitroo, repo=repo, times={"<ΕΡΓΟ>": "Βράχος"})
    assert ap.eggrafes and all(e.diadromi.parent.name != "_ΗΜΕΡΟΛΟΓΙΟ" for e in ap.eggrafes)
