"""ΣΥΜΠ-03: μεταφορά χωρίς απώλεια, παραγωγή με σημάνσεις, νέος κανόνας, επικύρωση, ιστορικό / ημερολόγιο."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pagonis_bim.cli import main
from pagonis_bim.mitroo import apothiki, kataxorisi, paragogi
from pagonis_bim.mitroo.metafora import Pigi, metafere

RIZA = Path(__file__).resolve().parents[1]

K2 = {
    "kwdikos": "Κ-002",
    "egxeiridio": "§2",
    "nk_plan": "03",
    "json": "DEYTEROS",
    "titlos": "Δεύτερος",
    "keimeno": "Κείμενο δεύτερου.",
    "simeia": ["1 Πρώτο.", "2 Δεύτερο."],
    "entoli": {"pote": "16/12/2026 22:0x (φωνή)", "frasi": "«βάλ' το»"},
    "vasi": "ISO 19650-1",
    "pedio": "όλα",
    "ekdosi": 1,
    "katastasi": "ΕΓΚΕΚΡΙΜΕΝΟΣ",
    "antikathista": [],
    "antikathistatai_apo": None,
    "istoriko": [{"ekdosi": 1, "pote": "16/12/2026", "allagi": "νέος"}],
}
META = {"_PERIGRAFH": "Μητρώο", "_SXHMA": {}, "_KATASTASEIS": {"ΕΓΚΕΚΡΙΜΕΝΟΣ": "x"}, "_METAVASI": {}}
EGX = (
    "# ΕΓΧΕΙΡΙΔΙΟ\n\nΑρχή.\n\n"
    "## 0. Κανόνες εργασίας\n- παλιός κανόνας\n\n"
    "## 1. Παλιός με υποενότητα\nκείμενο\n### 1 Α. υπο\n- x\n\n"
    "## 2. Δεύτερος — καθολικός κανόνας (Γιώργος 16/12/2026 22:0x (φωνή))\n\n"
    "- **Εντολή:** «βάλ' το»\n- **Κανόνας:** Κείμενο δεύτερου.\n- **1.** Πρώτο.\n- **2.** Δεύτερο.\n"
    "- **Κατάσταση:** αφήγηση που δεν είναι στο μητρώο.\n"
    "- **Βάση:** ISO 19650-1 · Κ-002 στο μητρώο · NK_PLAN 03 · `kanones_parametroi.json` → DEYTEROS.\n\n\n"
)
SYN = "ΑΡΧΗ\n\nΠΑΓΙΟΙ ΚΑΝΟΝΕΣ\n- γενικό\n- **Κ-002, εγχ. §2:** δεύτερος\n\nΤΕΧΝΙΚΑ\n"
NK = (
    "# -*- coding: ascii -*-\nprint 'py2'\nNK_PLAN = [\n ('01', 'ena', 'ETOIMO', 'x'),\n"
    "# sxolio\n    ('02', 'dyo', 'SXEDIO'),\n    ('03', 'K-002 deyteros', 'KANONAS', 'egx. 2'),\n"
    "]\npgh.NK_PLAN = NK_PLAN\n"
)


def _pigi() -> Pigi:
    return Pigi(EGX, SYN, apothiki.json_keimeno({**META, "kanones": [K2]}), NK)


def test_metafora_xoris_apoleia_kai_morfes() -> None:
    ap = metafere(_pigi())
    m = ap.mitroo
    assert list(m.kanones) == ["Κ-000", "Κ-001", "Κ-002"]
    assert ap.domimenoi == ["Κ-002"] and ap.eyrimata == []
    assert m.kanones["Κ-002"].soma == "- **Κατάσταση:** αφήγηση που δεν είναι στο μητρώο.\n"
    assert m.kanones["Κ-001"].soma == "κείμενο\n### 1 Α. υπο\n- x\n\n"
    assert {"kanonas": "Κ-002"} in m.nk_plan and {"sxolio": "# sxolio"} in m.nk_plan
    assert {"grammi": ["01", "ena", "ETOIMO", "x"], "esoxi": 1} in m.nk_plan
    assert m.synexeia == [{"grammi": "- γενικό"}, {"kanonas": "Κ-002"}]
    # επιστροφή byte προς byte (χωρίς σημάνσεις)
    assert paragogi.egxeiridio(m, simansi=False) == EGX
    assert paragogi.synexeia(SYN, m, simansi=False) == SYN
    assert paragogi.neo_ktirio(NK, m, simansi=False) == NK


def test_simanseis_kai_idempotent() -> None:
    m = metafere(_pigi()).mitroo
    syn = paragogi.synexeia(SYN, m)
    assert paragogi.SYNEXEIA_ARXI in syn and paragogi.SYNEXEIA_TELOS in syn
    assert paragogi.synexeia(syn, m) == syn  # δεύτερη παραγωγή πάνω στην πρώτη: ίδια
    nk = paragogi.neo_ktirio(NK, m)
    assert paragogi.NK_ARXI in nk and nk.isascii() and paragogi.neo_ktirio(nk, m) == nk
    assert paragogi.egxeiridio(m).startswith(paragogi.SIMANSI_MD)


def test_apothiki_grafi_anagnosi(tmp_path: Path) -> None:
    m = metafere(_pigi()).mitroo
    apothiki.grapse(m, tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir())[:3] == ["K-000.json", "K-000.md", "K-001.json"]
    m2 = apothiki.diavase(tmp_path)
    assert paragogi.egxeiridio(m2, simansi=False) == EGX
    assert paragogi.mitroo_json(m2) == paragogi.mitroo_json(m)
    assert kataxorisi.epikyrosi(m2) == []


def test_neos_kanonas_istoriko_hmerologio() -> None:
    m = metafere(_pigi()).mitroo
    prosxedio = {
        "titlos": "Τρίτος",
        "keimeno": "Κείμενο τρίτου.",
        "simeia": ["1 Ένα."],
        "entoli": {"frasi": "«τρίτος»"},
        "vasi": ["ISO 9001", "Κ-002"],
        "pedio": "όλα",
        "json": "TRITOS",
        "nk_plan_keimeno": "TRITOS (K-003, egx. 3)",
        "synexeia": "- **Κ-003:** τρίτος",
    }
    k = kataxorisi.neos_kanonas(m, prosxedio, pote="17/12/2026 09:00")
    kataxorisi.prosthese(m, k)
    assert (k.kwdikos, k.dedomena["egxeiridio"], k.dedomena["nk_plan"]) == ("Κ-003", "§3", "04")
    assert kataxorisi.epikyrosi(m) == []
    egx = paragogi.egxeiridio(m, simansi=False)
    assert egx.startswith(EGX) and "## 3. Τρίτος — καθολικός κανόνας (Γιώργος 17/12/2026 09:00)" in egx
    assert "- **Βάση:** ISO 9001 · Κ-002 · Κ-003 στο μητρώο · NK_PLAN 04" in egx
    nk_grammi = "    ('04', 'TRITOS (K-003, egx. 3)', 'ISXYEI', 'egxeiridio 3; kanones_parametroi.json TRITOS"
    assert nk_grammi in paragogi.neo_ktirio(NK, m)
    assert "- **Κ-003:** τρίτος\n" in paragogi.synexeia(SYN, m)
    assert json.loads(paragogi.mitroo_json(m))["kanones"][-1]["kwdikos"] == "Κ-003"
    assert "Κ-003 Τρίτος" in kataxorisi.istoriko_grammi(k, "PR #20")
    hm = "## 2026-12-17 (2026-12-17/4) — x\n## 2026-12-16 (2026-12-16/9) — y\n"
    assert "(2026-12-17/5)" in kataxorisi.hmerologio_eggrafi(k, hm, "2026-12-17")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        kataxorisi.prosthese(m, k)


def test_neos_kanonas_mi_ascii_nk_plan() -> None:
    m = metafere(_pigi()).mitroo
    k = kataxorisi.neos_kanonas(
        m,
        {
            "titlos": "x",
            "keimeno": "x",
            "entoli": "«x»",
            "vasi": "x",
            "pedio": "x",
            "json": "X",
            "nk_plan_keimeno": "ελληνικά",
        },
    )
    assert any("_nk_plan" in e for e in kataxorisi.epikyrosi_kanona(k))
    kataxorisi.prosthese(m, k)
    with pytest.raises(paragogi.SfalmaParagogis, match="ASCII"):
        paragogi.neo_ktirio(NK, m)


def test_eyrimata_epikyrosis() -> None:
    m = metafere(_pigi()).mitroo
    m.kanones["Κ-002"].dedomena["katastasi"] = "ΔΟΚΙΜΗ"
    m.kanones["Κ-001"].soma = None
    m.synexeia.append({"kanonas": "Κ-050"})
    ev = kataxorisi.epikyrosi(m)
    assert any(e.startswith("Κ-002 · katastasi") for e in ev)
    assert "Κ-001: μορφή «keimeno» χωρίς αρχείο .md" in ev
    assert any("«Κ-050»" in e for e in ev)


def test_metafora_apotyxies() -> None:
    with pytest.raises(ValueError, match="χωρίς αριθμό"):
        metafere(Pigi("## Χωρίς αριθμό\n", SYN, apothiki.json_keimeno({**META, "kanones": []}), NK))
    with pytest.raises(paragogi.SfalmaParagogis, match="ΠΑΓΙΟΙ"):
        metafere(Pigi(EGX, "τίποτα\n", apothiki.json_keimeno({**META, "kanones": [K2]}), NK))
    with pytest.raises(paragogi.SfalmaParagogis, match="NK_PLAN"):
        metafere(Pigi(EGX, SYN, apothiki.json_keimeno({**META, "kanones": [K2]}), "x = 1\n"))


def _claude(tmp_path: Path) -> Path:
    c = tmp_path / "_CLAUDE"
    (c / "scripts").mkdir(parents=True)
    (c / "ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ.md").write_bytes(EGX.encode())
    (c / "ΣΥΝΕΧΕΙΑ_ΝΕΑ_ΣΥΝΕΔΡΙΑ.md").write_bytes(SYN.encode())
    (c / "scripts" / "kanones_mitroo.json").write_bytes(_pigi().mitroo.encode())
    (c / "scripts" / "neo_ktirio.py").write_bytes(NK.encode())
    return c


def test_cli_metafora_paragogi_neos(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    c, mit, ex = _claude(tmp_path), tmp_path / "mitroo", tmp_path / "exodos"
    assert main(["mitroo", "metafora", "--claude", str(c), "--mitroo", str(mit)]) == 0
    assert main(["mitroo", "elegxos", "--mitroo", str(mit)]) == 0
    assert main(["mitroo", "paragogi", "--claude", str(c), "--mitroo", str(mit), "--exodos", str(ex)]) == 0
    out = capsys.readouterr().out
    assert "ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ.md: −0 / +1" in out and "kanones_mitroo.json: −0 / +0" in out
    with pytest.raises(ValueError, match="φάκελος των πηγών"):
        main(["mitroo", "paragogi", "--claude", str(c), "--mitroo", str(mit), "--exodos", str(c)])
    pr = tmp_path / "pr.json"
    pr.write_text(
        json.dumps(
            {
                "titlos": "Τ",
                "keimeno": "Κ.",
                "entoli": "«ε»",
                "vasi": "β",
                "pedio": "π",
                "json": "T",
                "nk_plan_keimeno": "T",
            }
        ),
        encoding="utf-8",
    )
    args = ["kanonas", "neos", "--prosxedio", str(pr), "--mitroo", str(mit), "--claude", str(c), "--exodos", str(ex)]
    assert main([*args, "--xoris-git"]) == 0
    assert (mit / "K-003.json").is_file() and (ex / "ISTORIKO_grammi.md").is_file()
    pr.write_text(
        json.dumps(
            {
                "titlos": "",
                "keimeno": "Κ.",
                "entoli": "«ε»",
                "vasi": "β",
                "pedio": "π",
                "json": "T2",
                "nk_plan_keimeno": "T",
            }
        ),
        encoding="utf-8",
    )
    assert main([*args, "--xoris-git"]) == 1  # κενός τίτλος: απορρίπτεται, τίποτα δεν γράφεται
    assert not (mit / "K-004.json").exists()


def test_mitroo_tou_repository() -> None:
    """Το μητρώο του repository: διαβάζεται, κάθε κανόνας έχει ενότητα, και τα ευρήματα είναι ΜΟΝΟ τα γνωστά
    (για τον Claude, αναφορά ΣΥΜΠ-03) — νέο εύρημα κοκκινίζει τον έλεγχο."""
    m = apothiki.diavase(RIZA / "mitroo")
    assert len(m.kanones) >= 99 and next(iter(m.kanones)) == "Κ-000"
    gnosta = {"Κ-086 · katastasi", "Κ-091 · /", "Κ-092 · /"}
    assert {e.split(":")[0] for e in kataxorisi.epikyrosi(m)} <= gnosta
    assert paragogi.egxeiridio(m).count("\n## ") == len(m.kanones)


def test_git_roi_seira_entolon(monkeypatch: pytest.MonkeyPatch) -> None:
    from pagonis_bim.mitroo import git_roi

    kliseis: list[tuple[str, ...]] = []
    apantiseis = {("git", "branch", "--show-current"): "main", ("git", "rev-parse", "HEAD"): "abc1234def"}

    def psevdo(*entoli: str, cwd: Path = RIZA) -> str:
        kliseis.append(entoli)
        return apantiseis.get(entoli, "")

    monkeypatch.setattr(git_roi, "_trexe", psevdo)
    k = apothiki.Kanonas({**K2, "kwdikos": "Κ-099"})
    assert git_roi.katharo_dentro()
    assert git_roi.klados_kai_commit(k, [Path("mitroo/K-099.json")]) == "abc1234def"
    git_roi.push_kai_pr(k, "σώμα")
    assert ("git", "switch", "-c", "kanonas/k-099") in kliseis
    assert ("git", "commit", "-m", "kanonas(Κ-099): Δεύτερος") in kliseis
    assert all("--no-verify" not in c for c in kliseis)
    assert kliseis[-1][:3] == ("gh", "pr", "create")


def test_git_roi_mono_apo_main_kai_sfalmata(monkeypatch: pytest.MonkeyPatch) -> None:
    from pagonis_bim.mitroo import git_roi

    with pytest.raises(git_roi.SfalmaGit):
        git_roi._trexe("git", "den-yparxei-tetoia-entoli")
    monkeypatch.setattr(git_roi, "_trexe", lambda *e, cwd=RIZA: "allos-klados")
    with pytest.raises(git_roi.SfalmaGit, match="main"):
        git_roi.klados_kai_commit(apothiki.Kanonas(dict(K2)), [])
