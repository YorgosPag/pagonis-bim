"""ADR-0015 σημείο 9: κανένα αρχείο του git δεν κρατά καρφωμένο αποτύπωμα (md5, git sha, sha256) αρχείου έργου.

Το αποτύπωμα της πηγής το υπολογίζει η εντολή που γράφει τα δεδομένα (Κ-099)· ο κώδικας το συγκρίνει, δεν το κρατά. Κάθε
εξαίρεση έχει λόγο, και κάθε νέα εξαίρεση αλλάζει το ``ANOTATO_EXAIRESEON``, άρα φαίνεται στο PR. Εξαίρεση ενός
αρχείου που δεν είναι κάρφωμα γράφει και πόσα αποτυπώματα έχει (``PLITHOS``): κάθε διαφορά κοκκινίζει.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import pytest

RIZA = Path(__file__).resolve().parents[1]

_HEX = re.compile(r"(?<![0-9A-Za-z])(?:0[xX])?([0-9a-fA-F]{64}|[0-9a-fA-F]{40}|[0-9a-fA-F]{32})(?![0-9A-Za-z])")
_DIANYSMATA = {h(k).hexdigest() for h in (hashlib.md5, hashlib.sha1, hashlib.sha256) for k in (b"", b"abc")}

# Πρόθεμα με «/» στο τέλος = φάκελος, αλλιώς ακριβώς ένα αρχείο
EXAIRESEIS = {
    ".github/": "κάρφωμα: κάθε εξωτερικό action σε SHA 40 ψηφίων",
    "ci/": "κάρφωμα: πακέτα Python του CI με hash",
    "requirements.lock": "κάρφωμα: πακέτα Python με hash",
    "vendor/": "αντίγραφο: αρχεία όπως ήρθαν, με τα md5 τους (AGENTS.md)",
    "mitroo/piges/": "τεκμήριο: sha256 νόμου ή προτύπου, γραμμένο από την εντολή pigi (ΠΗΓ-01)",
    "src/pagonis_bim/kagkela/elegxos.py": "τεκμήριο: sha256 του ΦΕΚ των ορίων, όχι αρχείο έργου",
    "tools/aitimata_dwg_senaria.json": "λευκή λίστα: μόνο εγκεκριμένα σενάρια AutoCAD τρέχουν (Κ-097)",
    "mitroo/K-085.md": "ιστορικό: md5 δύο script σε παλιά εγγραφή του μητρώου",
}
ANOTATO_EXAIRESEON = 8

# Χωρίς τα αρχεία καρφωμάτων (κάρφωμα:), που αλλάζουν με κάθε ενημέρωση
PLITHOS = {
    "src/pagonis_bim/kagkela/elegxos.py": 1,
    "tools/aitimata_dwg_senaria.json": 5,
    "mitroo/K-085.md": 2,
}


def _synthetiko(h: str) -> bool:
    k = h.lower()
    return len(set(k)) == 1 or ("0123456789abcdef" * 4).startswith(k) or k in _DIANYSMATA


def apotypomata(keimeno: str) -> list[int]:
    """Η γραμμή (από το 1) κάθε αποτυπώματος που δεν είναι συνθετικό· δύο στην ίδια γραμμή δίνουν δύο εγγραφές."""
    return [n for n, g in enumerate(keimeno.split("\n"), 1) for m in _HEX.finditer(g) if not _synthetiko(m.group(1))]


def lathos_plithos(evrimata: dict[str, list[int]]) -> dict[str, tuple[int, int]]:
    """Τα αρχεία του ``PLITHOS`` με άλλο πλήθος αποτυπωμάτων: αρχείο → (αναμενόμενα, βρέθηκαν)."""
    return {a: (n, len(evrimata.get(a, []))) for a, n in PLITHOS.items() if len(evrimata.get(a, [])) != n}


def _kalyptei(exairesi: str, arxeio: str) -> bool:
    return arxeio.startswith(exairesi) if exairesi.endswith("/") else arxeio == exairesi


@pytest.fixture(scope="module")
def evrimata() -> dict[str, list[int]]:
    entoli = ["git", "-C", str(RIZA), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    onomata = subprocess.run(entoli, capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    d = {}
    for o in sorted(set(onomata) - {""}):
        p = RIZA / o
        if not p.is_file() or b"\0" in (dedomena := p.read_bytes()):  # μηδενικό byte = δυαδικό, όπως στο git
            continue
        if grammes := apotypomata(dedomena.decode("utf-8", errors="replace")):
            d[o] = grammes
    return d


@pytest.mark.parametrize("mikos", [32, 40, 64])
def test_piani_apotypoma(mikos):
    h = ("c0ffee" + "9a71" * 16)[:mikos]
    assert apotypomata(f'ok\nSHA = "{h}"\nsha256:{h.upper()}') == [2, 3]


@pytest.mark.parametrize("mikos", [32, 40, 64])
def test_den_piani_synthetiko_i_allo_mikos(mikos):
    h = ("c0ffee" + "9a71" * 16)[:mikos]
    assert apotypomata(f"{h}0\n{h[1:]}\nx{h}") == []
    assert apotypomata("a" * mikos) == apotypomata(("0123456789abcdef" * 4)[:mikos]) == []


@pytest.mark.parametrize("mikos", [32, 40, 64])
def test_piani_apotypoma_me_prothema_0x(mikos):
    h = ("c0ffee" + "9a71" * 16)[:mikos]
    assert apotypomata(f"0x{h}\nSHA = 0X{h.upper()}") == [1, 2]
    assert apotypomata(f"x0x{h}\n0x{'a' * mikos}") == []


def test_plithos_kokkinizei_se_kathe_diafora():
    h = ("c0ffee" + "9a71" * 16)[:64]
    sosta = {a: [1] * n for a, n in PLITHOS.items()}
    arxeio = "src/pagonis_bim/kagkela/elegxos.py"
    assert lathos_plithos(sosta) == {}
    assert lathos_plithos(sosta | {arxeio: apotypomata(f"{h} {h[::-1]}")}) == {arxeio: (1, 2)}
    assert lathos_plithos(sosta | {"mitroo/K-085.md": [3]}) == {"mitroo/K-085.md": (2, 1)}


def test_den_piani_gnosta_dianysmata():
    assert len(_DIANYSMATA) == 6
    assert apotypomata("\n".join(sorted(_DIANYSMATA))) == []


def test_exairesi_arxeiou_den_kalyptei_geitona():
    assert _kalyptei("vendor/", "vendor/a/MD5SUMS")
    assert not _kalyptei("vendor/", "src/vendor/a.py")
    assert not _kalyptei("requirements.lock", "requirements.lock.bak")


def test_repository_xoris_karfomeno_apotypoma(evrimata):
    nea = [f"{a}:{g}" for a, gg in evrimata.items() if not any(_kalyptei(e, a) for e in EXAIRESEIS) for g in gg]
    assert not nea, (
        f"{nea}: καρφωμένο αποτύπωμα αρχείου. Να το υπολογίζει η εντολή που παράγει τα δεδομένα (ADR-0015, Κ-099). "
        "Σε τεστ: συνθετικό, π.χ. 'a' * 64."
    )


def test_exaireseis_me_logo_kai_orio(evrimata):
    assert len(EXAIRESEIS) == ANOTATO_EXAIRESEON, "νέα εξαίρεση: άλλαξε και το όριο, για να φαίνεται στο PR"
    for e, logos in EXAIRESEIS.items():
        assert re.match(r"(?:κάρφωμα|αντίγραφο|τεκμήριο|λευκή λίστα|ιστορικό): .{10,}", logos), f"{e}: λείπει λόγος"
        assert any(_kalyptei(e, a) for a in evrimata), f"{e}: δεν έχει πια εύρημα, βγάλ' το από τη λίστα"


def test_plithos_ana_exairemeno_arxeio(evrimata):
    mona = {e for e, logos in EXAIRESEIS.items() if not e.endswith("/") and not logos.startswith("κάρφωμα:")}
    assert set(PLITHOS) == mona, "κάθε εξαίρεση ενός αρχείου (εκτός καρφωμάτων) γράφει το πλήθος της στο PLITHOS"
    assert not (lathos := lathos_plithos(evrimata)), f"{lathos}: (αναμενόμενα, βρέθηκαν) αποτυπώματα (ADR-0015)"
