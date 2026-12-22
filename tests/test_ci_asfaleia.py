"""Ασφάλεια και συνέπεια των ελέγχων CI (BLD-03 · BLD-07)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

RIZA = Path(__file__).resolve().parents[1]
WORKFLOWS = RIZA / ".github" / "workflows"
TELEGRAM_YML = WORKFLOWS / "telegram-egkrisi.yml"
PR_YML = WORKFLOWS / "elegxoi-pr.yml"
SHA = re.compile(r"^[0-9a-f]{40}$")


def _kodikas(yml: Path) -> str:
    return "\n".join(g for g in yml.read_text(encoding="utf-8").splitlines() if not g.lstrip().startswith("#"))


def _uses(yml: Path) -> list[str]:
    return [g.strip() for g in yml.read_text(encoding="utf-8").splitlines() if re.match(r"^\s+(- )?uses: ", g)]


def test_telegram_workflow_den_trexei_kodika_tou_pr():
    """Εκεί ζει το κλειδί του bot: ορισμός από το main, ΚΑΝΕΝΑ checkout, δεδομένα PR μόνο ως inputs (το action τα
    περνά στο script μόνο μέσω env — το ελέγχει τεστ στο pagonis-elegxoi)."""
    k = _kodikas(TELEGRAM_YML)
    assert re.search(r"^ {2}pull_request_target:$", k, re.M)
    assert not re.search(r"^ {2}pull_request:$", k, re.M)
    assert "actions/checkout" not in k, "κανένα checkout: τρέχει μόνο ο κώδικας του pagonis-elegxoi στο SHA"
    assert not re.search(r"^\s+ref:", k, re.M)
    assert not re.search(r"^\s+(- )?run:", k, re.M), "καμία εντολή shell εδώ: όλα μέσα στο κοινό action"


def test_telegram_apo_to_koino_action_se_sha():
    """Μία πηγή (BLD-07): το action του pagonis-elegxoi, καρφωμένο σε SHA 40 ψηφίων — όχι κλάδος, όχι ετικέτα."""
    uses = _uses(TELEGRAM_YML)
    assert len(uses) == 1, uses
    m = re.match(
        r"- uses: YorgosPag/pagonis-elegxoi/\.github/actions/telegram-egkrisi@(\S+) # pagonis-elegxoi (\w+)", uses[0]
    )
    assert m and SHA.match(m.group(1)) and m.group(1).startswith(m.group(2)), uses[0]
    assert not (RIZA / "scripts" / "telegram").exists(), "το παλιό αντίγραφο των scripts δεν επιστρέφει"


def test_telegram_labeled_mono_gia_elegxthike_claude_ena_ena():
    """ΠΥΛΗ-05 (ίδιο με το telegram-egkrisi.yml του pagonis-elegxoi): γεγονός «labeled»· runner μόνο για την ετικέτα
    elegxthike-claude· δύο «labeled» του ίδιου PR ένα-ένα (το δεύτερο βρίσκει το ίχνος του πρώτου), χωρίς ακύρωση."""
    k = _kodikas(TELEGRAM_YML)
    assert re.search(r"^ {4}types: \[opened, reopened, ready_for_review, labeled\]$", k, re.M)
    assert (
        "    if: github.event.pull_request.draft == false && (github.event.action != 'labeled' || "
        "github.event.label.name == 'elegxthike-claude')\n" in k
    )
    assert re.search(
        r"^ {4}concurrency:\n"
        r" {6}group: telegram-egkrisi-\$\{\{ github\.event\.action == 'labeled' && github\.event\.pull_request\.number"
        r" \|\| github\.run_id \}\}\n"
        r" {6}cancel-in-progress: false$",
        k,
        re.M,
    )


def test_akyrosi_elegxou_claude_se_neo_commit():
    """ΠΥΛΗ-01 σημ. 3: νέο commit ⇒ φεύγει η ετικέτα elegxthike-claude· μόνο αυτό — κανένα action, κανένας κώδικας."""
    k = _kodikas(WORKFLOWS / "akyrosi-elegxou.yml")
    assert re.search(r"^ {2}pull_request_target:\n {4}types: \[synchronize\]$", k, re.M), "ορισμός από το main"
    assert not re.search(r"^ {2}pull_request:$", k, re.M)
    assert "uses:" not in k, "κανένα action, κανένα checkout"
    assert "if: contains(github.event.pull_request.labels.*.name, 'elegxthike-claude')" in k
    assert [e.strip() for e in _entoles_shell(k)] == [
        'gh pr edit "$PR_NUMBER" -R "$GITHUB_REPOSITORY" --remove-label elegxthike-claude'
    ], "μία εντολή: μόνο αφαίρεση της ετικέτας"
    assert re.search(r"^permissions:\n {2}pull-requests: write\n {2}issues: write\n", k, re.M)


def test_onoma_ergasias_telegram():
    """Το όνομα που εξαιρεί το bot από τη σύνοψη των ελέγχων (ERGASIA_TELEGRAM στο pagonis-elegxoi)."""
    assert re.search(
        r"^  eidopoiisi-telegram:\n(?:.*\n)*?    name: eidopoiisi-telegram$", TELEGRAM_YML.read_text("utf-8"), re.M
    )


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
    assert "python -m pytest -n auto --cov" in keimeno and "python -m mypy" in keimeno
    assert 'python-version: "3.13.17"' in keimeno and '3.13"' not in keimeno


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
    """Η πρόταση προστασίας του main (θέλει GitHub Pro): οι απαιτούμενοι έλεγχοι υπάρχουν ως εργασίες, χωρίς παράκαμψη,
    χωρίς force push, χωρίς διαγραφή."""
    import json

    r = json.loads((RIZA / ".github" / "ruleset-main.json").read_text(encoding="utf-8"))
    kanones = {k["type"]: k for k in r["rules"]}
    assert {"deletion", "non_fast_forward", "required_status_checks"} <= set(kanones)
    assert r["bypass_actors"] == [] and r["enforcement"] == "active"
    elegxoi = {c["context"] for c in kanones["required_status_checks"]["parameters"]["required_status_checks"]}
    assert elegxoi == {"gitleaks", "montela", "ruff", "pytest", "syntaxi"}
    ergasies = set(re.findall(r"^ {4}name: (\S+)$", PR_YML.read_text(encoding="utf-8"), re.M))
    assert elegxoi <= ergasies


def test_eidopoiisi_syntonisti_mono_me_gegonos():
    """ΓΕΓ-01 (YorgosPag/pagonis-elegxoi#101): ο συντονιστής ξυπνά μόνο με γεγονός (πράσινοι έλεγχοι PR ή ετικέτα
    λωρίδας / ερώτησης), χωρίς ρολόι· καμία άδεια, κανένα checkout / action, κλειδί μόνο από secret."""
    k = _kodikas(WORKFLOWS / "syntonistis.yml")
    assert re.search(r'^ {2}workflow_run:\n {4}workflows: \["Έλεγχοι PR"\]\n {4}types: \[completed\]$', k, re.M)
    assert re.search(r"^ {2}issues:\n {4}types: \[labeled\]$", k, re.M)
    assert "schedule:" not in k and "cron:" not in k
    assert re.search(r"^permissions: \{\}$", k, re.M)
    assert "uses:" not in k and "pull_request_target" not in k
    assert "github.event.workflow_run.conclusion == 'success'" in k
    assert "!contains(github.event.issue.labels.*.name, 'egkekrimeni-doulia')" in k
    assert "TOKEN: ${{ secrets.SYNTONISTIS_TOKEN }}" in k and "sk-ant-" not in k
    (entoli,) = _entoles_shell(k)
    assert 'if [ -z "$TOKEN" ]; then' in entoli and "exit 0; fi" in entoli
    assert '"repo=pagonis-bim pr="[0-9]*' in entoli
    assert "routines/trig_01CiaSkAkDPrJ8c9uF7p3Grg/fire" in entoli
