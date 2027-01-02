"""Ασφάλεια και συνέπεια των ελέγχων CI (BLD-03 · BLD-07)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

RIZA = Path(__file__).resolve().parents[1]
WORKFLOWS = RIZA / ".github" / "workflows"
PR_YML = WORKFLOWS / "elegxoi-pr.yml"
SHA = re.compile(r"^[0-9a-f]{40}$")


def _kodikas(yml: Path) -> str:
    return "\n".join(g for g in yml.read_text(encoding="utf-8").splitlines() if not g.lstrip().startswith("#"))


def _uses(yml: Path) -> list[str]:
    return [g.strip() for g in yml.read_text(encoding="utf-8").splitlines() if re.match(r"^\s+(- )?uses: ", g)]


def test_kanena_pull_request_target():
    """ΠΥΛΗ-Γ (YorgosPag/pagonis-elegxoi#436): σε δημόσιο repository το GitHub δεν τρέχει pull_request_target
    (startup_failure). Ειδοποίηση Telegram και αφαίρεση της elegxthike-claude σε νέο commit
    τα κάνει το bot του γραφείου (scripts/pyli_g.mjs του pagonis-elegxoi)·
    κανένα workflow δεν τα ξαναπιάνει, και κανένα δεν κρατά το κλειδί του bot."""
    for yml in sorted(WORKFLOWS.glob("*.yml")):
        k = _kodikas(yml)
        assert "pull_request_target" not in k, yml.name
        assert "TELEGRAM_EGKRISI" not in k, yml.name
    assert not (WORKFLOWS / "telegram-egkrisi.yml").exists()
    assert not (WORKFLOWS / "akyrosi-elegxou.yml").exists()
    assert not (RIZA / "scripts" / "telegram").exists(), "το παλιό αντίγραφο των scripts δεν επιστρέφει"


def test_kathe_action_karfomeno_se_sha_me_sxolio_ekdosis():
    plithos = 0
    for yml in sorted(WORKFLOWS.glob("*.yml")):
        for g in _uses(yml):
            m = re.match(r"- uses: ([\w.-]+/[\w./-]+)@(\S+)\s+# (.+)$", g)
            assert m, f"{yml.name}: χωρίς SHA ή χωρίς σχόλιο έκδοσης: {g}"
            assert SHA.match(m.group(2)), f"{yml.name}: όχι SHA 40 ψηφίων: {g}"
            assert re.match(r"v\d+\.\d+\.\d+$|pagonis-elegxoi [0-9a-f]{7}\b", m.group(3)), f"{yml.name}: σχόλιο: {g}"
            plithos += 1
    assert plithos >= 13, plithos


def _entoles_shell(kodikas: str) -> list[str]:
    """Το περιεχόμενο κάθε `run:` (μίας γραμμής ή μπλοκ `|`)."""
    grammes, mplok, i = kodikas.splitlines(), [], 0
    while i < len(grammes):
        m = re.match(r"^(\s*)(- )?run:(.*)$", grammes[i])
        i += 1
        if not m:
            continue
        esoxi = len(m.group(1)) + len(m.group(2) or "")
        kommati = [m.group(3)]
        while i < len(grammes) and (not grammes[i].strip() or len(grammes[i]) - len(grammes[i].lstrip()) > esoxi):
            kommati.append(grammes[i])
            i += 1
        mplok.append("\n".join(kommati))
    return mplok


def test_kamia_parembasi_ekfraseon_se_entoles_shell():
    """Τιμές του GitHub (π.χ. sha του PR) μόνο μέσω env, ποτέ `${{ }}` μέσα σε `run:` (ούτε στους ελέγχους PR)."""
    entoles = 0
    for yml in sorted(WORKFLOWS.glob("*.yml")):
        for e in _entoles_shell(_kodikas(yml)):
            entoles += 1
            assert "${{" not in e, f"{yml.name}: {e.strip()[:120]}"
    assert entoles >= 10, entoles
    assert _entoles_shell("  - run: |\n      echo ${{ x }}\n  - uses: y\n") == [" |\n      echo ${{ x }}"]


def test_oi_elegxoi_tou_pr():
    """Τα ονόματα που περιμένει η έγκριση (και που θα ζητήσει η προστασία του main)."""
    keimeno = PR_YML.read_text(encoding="utf-8")
    ergasies = set(re.findall(r"^ {4}name: (\S+)$", keimeno, re.M))
    assert {"gitleaks", "montela", "ruff", "pytest", "syntaxi", "typoi", "pester"} <= ergasies
    assert keimeno.count("--require-hashes") >= 3
    assert "--no-build-isolation -e ." in keimeno, "το πακέτο εγκαθίσταται κανονικά, χωρίς λήψη build backend"
    assert keimeno.count("python -m pytest -n auto --cov") == 1 and "python -m mypy" in keimeno
    assert 'python-version: "3.13.17"' in keimeno and '3.13"' not in keimeno


def _ergasia(onoma: str) -> str:
    """Το κείμενο μιας εργασίας του ελέγχου PR, χωρίς τα σχόλια ολόκληρης γραμμής."""
    m = re.search(rf"^  {onoma}:\n(?:(?:    .*)?\n)+", _kodikas(PR_YML) + "\n", re.M)
    assert m, onoma
    return m.group(0)


def test_pytest_se_tria_meri_xoris_na_xathei_kanena():
    """ADR-0039: τα μέρη του matrix είναι ακριβώς τα 1..N του --meros, και η ένωση τα παίρνει όλα."""
    meros = _ergasia("pytest-meros")
    m = re.search(r"^ {8}meros: \[([\d, ]+)\]$", meros, re.M)
    assert m
    meri = [int(x) for x in m.group(1).split(",")]
    assert meri == [1, 2, 3]
    assert f'--meros "$MEROS/{len(meri)}"' in meros
    assert "fail-fast: false" in meros and "continue-on-error" not in meros
    enosi = _ergasia("pytest")
    assert "coverage combine " + " ".join(f"kalypsi.{i}" for i in meri) in enosi


def test_pytest_kokkinizei_otan_pesei_meros():
    """Εργασία που παραλείπεται μετρά ως πράσινη στο ruleset: η `pytest` τρέχει πάντα και κοιτά το αποτέλεσμα."""
    enosi = _ergasia("pytest")
    assert re.search(r"^ {4}needs: pytest-meros$", enosi, re.M)
    assert re.search(r"^ {4}if: always\(\)", enosi, re.M)
    assert "APOTELESMA: ${{ needs.pytest-meros.result }}" in enosi
    assert '[ "$APOTELESMA" != "success" ]' in enosi and "exit 1" in enosi
    assert "python -m coverage report" in enosi and "fail-under" not in enosi and "fail_under=" not in enosi
    assert "continue-on-error" not in enosi


def test_lock_entoli_idia_se_readme_ci_kai_kefalida():
    """Η εντολή του lock είναι μία: κεφαλίδα του requirements.lock = README = βήμα του CI."""
    kefalida = (RIZA / "requirements.lock").read_text(encoding="utf-8").splitlines()[1].strip("# ").strip()
    assert kefalida.startswith("uv pip compile pyproject.toml") and "--generate-hashes" in kefalida
    assert kefalida in (RIZA / "README.md").read_text(encoding="utf-8")
    ci = re.sub(r"\\\n\s*", "", PR_YML.read_text(encoding="utf-8"))
    assert kefalida.replace("uv pip", "python -m uv pip") in ci


def test_orio_kalypsis_dilomeno():
    pyproject = tomllib.loads((RIZA / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["tool"]["coverage"]["report"]["fail_under"] >= 80
    assert pyproject["tool"]["mypy"]["strict"] is True


def test_protasi_ruleset_main():
    """Το ruleset του main: οι απαιτούμενοι έλεγχοι υπάρχουν ως εργασίες, χωρίς παράκαμψη,
    χωρίς force push, χωρίς διαγραφή."""
    import json

    r = json.loads((RIZA / ".github" / "ruleset-main.json").read_text(encoding="utf-8"))
    kanones = {k["type"]: k for k in r["rules"]}
    assert {"deletion", "non_fast_forward", "required_status_checks"} <= set(kanones)
    assert r["bypass_actors"] == [] and r["enforcement"] == "active"
    elegxoi = {c["context"] for c in kanones["required_status_checks"]["parameters"]["required_status_checks"]}
    assert elegxoi == {"gitleaks", "montela", "ruff", "pytest", "syntaxi", "dekto-syntonisti"}
    ergasies = set(re.findall(r"^ {4}name: (\S+)$", PR_YML.read_text(encoding="utf-8"), re.M))
    assert elegxoi - {"dekto-syntonisti"} <= ergasies
    # ΠΥΛΗ-Γ: το status το βάζει το bot (όχι εργασία του CI) και είναι success ΜΟΝΟ με ΔΕΚΤΟ συντονιστή στο ίδιο head
    (dekto,) = [
        c
        for c in kanones["required_status_checks"]["parameters"]["required_status_checks"]
        if c["context"] == "dekto-syntonisti"
    ]
    assert "integration_id" not in dekto


def test_eidopoiisi_syntonisti_mono_me_gegonos():
    """ΓΕΓ-01 (YorgosPag/pagonis-elegxoi#101): ο συντονιστής ξυπνά μόνο με γεγονός (πράσινοι έλεγχοι PR ή ετικέτα
    λωρίδας / ερώτησης), χωρίς ρολόι· καμία άδεια, κανένα checkout / action, κλειδί μόνο από secret."""
    k = _kodikas(WORKFLOWS / "syntonistis.yml")
    assert re.search(r'^ {2}workflow_run:\n {4}workflows: \["Έλεγχοι PR"\]\n {4}types: \[completed\]$', k, re.M)
    assert re.search(r"^ {2}issues:\n {4}types: \[labeled\]$", k, re.M)
    assert "schedule:" not in k and "cron:" not in k
    # ΓΕΓ-02: το PR που βγαίνει από Draft το καλύπτει το workflow_run (οι έλεγχοι PR τρέχουν στο ready_for_review)
    assert not re.search(r"^ {2}pull_request:", k, re.M)
    elegxoi = (WORKFLOWS / "elegxoi-pr.yml").read_text(encoding="utf-8")
    assert re.search(r"^ {4}types: \[[^\]]*ready_for_review[^\]]*\]$", elegxoi, re.M)
    assert re.search(r"^permissions: \{\}$", k, re.M)
    assert "uses:" not in k and "pull_request_target" not in k
    assert "github.event.workflow_run.conclusion == 'success'" in k
    assert "!contains(github.event.issue.labels.*.name, 'egkekrimeni-doulia')" in k
    assert "TOKEN: ${{ secrets.SYNTONISTIS_TOKEN }}" in k and "sk-ant-" not in k
    (entoli,) = _entoles_shell(k)
    assert 'if [ -z "$TOKEN" ]; then' in entoli and re.search(r"::warning::.*GITHUB_STEP_SUMMARY.*exit 0\s+fi", entoli)
    assert '"repo=pagonis-bim pr="[0-9]*' in entoli
    assert "routines/trig_01CiaSkAkDPrJ8c9uF7p3Grg/fire" in entoli
