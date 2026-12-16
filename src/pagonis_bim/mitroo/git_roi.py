"""Git / GitHub για νέο κανόνα (ΡΟΗ-01): κλάδος → commit με ρητή λίστα αρχείων → push → PR.

Ποτέ commit στο main, ποτέ `--no-verify`· το hook του repository (gitleaks) τρέχει κανονικά. Η έγκριση γίνεται από
τον Γιώργο (Telegram / GitHub Mobile) μέσω της υπάρχουσας ροής ελέγχων του PR.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .apothiki import RIZA_REPO, Kanonas, onoma_arxeiou


class SfalmaGit(RuntimeError):
    pass


def _trexe(*entoli: str, cwd: Path = RIZA_REPO) -> str:
    r = subprocess.run(list(entoli), cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False)
    if r.returncode != 0:
        raise SfalmaGit(f"{' '.join(entoli[:3])}: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def onoma_kladou(k: Kanonas) -> str:
    return f"kanonas/{onoma_arxeiou(k.kwdikos).lower()}"


def minima_commit(k: Kanonas) -> str:
    return f"kanonas({k.kwdikos}): {k.dedomena['titlos']}"


def katharo_dentro(cwd: Path = RIZA_REPO) -> bool:
    return _trexe("git", "status", "--porcelain", cwd=cwd) == ""


def klados_kai_commit(k: Kanonas, arxeia: list[Path], cwd: Path = RIZA_REPO) -> str:
    """Νέος κλάδος από το τρέχον main και commit ΜΟΝΟ των αρχείων του κανόνα. Επιστρέφει το SHA."""
    if _trexe("git", "branch", "--show-current", cwd=cwd) != "main":
        raise SfalmaGit("ο νέος κανόνας ξεκινά από το main (τρέχων κλάδος άλλος)")
    _trexe("git", "switch", "-c", onoma_kladou(k), cwd=cwd)
    _trexe("git", "add", "--", *[str(a) for a in arxeia], cwd=cwd)
    _trexe("git", "commit", "-m", minima_commit(k), cwd=cwd)
    return _trexe("git", "rev-parse", "HEAD", cwd=cwd)


def push_kai_pr(k: Kanonas, soma_pr: str, cwd: Path = RIZA_REPO) -> str:
    _trexe("git", "push", "-u", "origin", onoma_kladou(k), cwd=cwd)
    titlos = f"[{k.kwdikos}] {k.dedomena['titlos']}"
    return _trexe("gh", "pr", "create", "--title", titlos, "--body", soma_pr, "--label", "anamoni-egkrisis", cwd=cwd)
