"""Ασφάλεια και συνέπεια των ελέγχων CI (BLD-03)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

RIZA = Path(__file__).resolve().parents[1]
TELEGRAM_YML = RIZA / ".github" / "workflows" / "telegram-egkrisi.yml"
PR_YML = RIZA / ".github" / "workflows" / "elegxoi-pr.yml"


def _kodikas(yml: Path) -> str:
    return "\n".join(g for g in yml.read_text(encoding="utf-8").splitlines() if not g.lstrip().startswith("#"))


def test_telegram_workflow_den_trexei_kodika_tou_pr():
    """Εκεί ζει το κλειδί του bot: ορισμός από το main, κανένα checkout άλλου ref, δεδομένα PR μόνο μέσω env."""
    k = _kodikas(TELEGRAM_YML)
    assert re.search(r"^ {2}pull_request_target:$", k, re.M)
    assert not re.search(r"^ {2}pull_request:$", k, re.M)
    assert not re.search(r"^\s+ref:", k, re.M), "κανένα checkout του head του PR"
    for g in (x for x in k.splitlines() if re.match(r"^\s+run:", x)):
        assert "${{" not in g, f"δεδομένα του PR μόνο μέσω env: {g.strip()}"


def test_onoma_ergasias_telegram_idio_me_to_script():
    koina = (RIZA / "scripts" / "telegram" / "egkriseis_koina.mjs").read_text(encoding="utf-8")
    onoma = re.search(r"ERGASIA_TELEGRAM = '([^']+)'", koina).group(1)
    assert re.search(rf"^  {onoma}:\n(?:.*\n)*?    name: {onoma}$", TELEGRAM_YML.read_text(encoding="utf-8"), re.M)


def test_to_bot_xerei_ayto_to_repository():
    koina = (RIZA / "scripts" / "telegram" / "egkriseis_koina.mjs").read_text(encoding="utf-8")
    assert "b: 'YorgosPag/pagonis-bim'" in koina


def test_antigrafo_telegram_akeraio():
    for g in (RIZA / "scripts" / "telegram" / "MD5SUMS").read_text(encoding="ascii").splitlines():
        md5, onoma = g.split()
        assert hashlib.md5((RIZA / "scripts" / "telegram" / onoma).read_bytes()).hexdigest() == md5, onoma


def test_oi_elegxoi_tou_pr():
    """Τα ονόματα που περιμένει η έγκριση: ruff, pytest, gitleaks, απαγόρευση μοντέλων (+ συντακτικό των .mjs)."""
    ergasies = set(re.findall(r"^ {4}name: (\S+)$", PR_YML.read_text(encoding="utf-8"), re.M))
    assert {"gitleaks", "montela", "ruff", "pytest", "syntaxi"} <= ergasies
    assert "--require-hashes" in PR_YML.read_text(encoding="utf-8")
