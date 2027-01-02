"""Βρίσκει τιμές ενός έργου μέσα σε κώδικα και ρυθμίσεις (ADR-0015): το ίδιο script δουλεύει σε κάθε έργο.

Ψάχνει μορφές, όχι γνωστές τιμές: το repository είναι δημόσιο και το ίδιο το εργαλείο δεν γράφει στοιχείο έργου.
Τυπώνει αρχείο, γραμμή και μορφή, ποτέ την τιμή. Σε όλο το repository το τρέχει το `tests/test_times_ergou.py`. Για
φάκελο εκτός git: `python tools/times_ergou.py <φάκελος> [--onomata ΟΝΟΜΑ …]`.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from functools import cache
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple

KATALIXEIS = frozenset(
    {".py", ".json", ".ids", ".toml", ".yaml", ".yml", ".csv", ".txt", ".md", ".mjs", ".js", ".ps1", ".vbs"}
)

# Κάτω από αυτά ένα ζεύγος αριθμών είναι διάσταση, όχι θέση κτιρίου (χωρίς πηγή· μέτρα και χιλιοστά)
ELAXISTI_THESI_M = 5.0
ELAXISTI_THESI_MM = 10_000.0
ELAXISTO_MELOS_MM = 1_000.0


class Evrima(NamedTuple):
    arxeio: str
    grammi: int
    morfi: str


# ---- διαδρομή: δίσκος Windows, κοινόχρηστος φάκελος, φάκελος χρήστη ----
_DIADROMI = re.compile(
    r"(?<![A-Za-z0-9\\])[A-Za-z]:(?:\\{1,2}|/(?!/))[\w.$]"
    r"|(?:^|(?<=[\s\"'(=]))\\\\(?:\\\\)?[\w.-]{2,}\\{1,2}\w"
    r"|(?<![\w.])/(?:home|Users)/\w",
    re.MULTILINE,
)

# ---- κωδικός ακινήτου: κτίριο-είδος-όροφος.αριθμός ----
_AKINITO = re.compile(r"(?<![\w-])[A-ZΑ-Ω]{1,2}-[A-ZΑ-Ω]{2,4}-\d{1,2}\.\d{2}(?!\d)")

# ---- GlobalId του IFC: δείχνει ένα στοιχείο ενός μοντέλου. Το συνθετικό φαίνεται: 6+ χαρακτήρες στη σειρά ----
_GLOBALID = re.compile(r"(?<![\w$+/.-])[0-3](?=[\w$]*[a-z])(?=[\w$]*[A-Z])(?=[\w$]*\d)[0-9A-Za-z_$]{21}(?![\w$+=/])")

# ---- όνομα έργου: η τιμή που παίρνει όρισμα ή κλειδί «ergo» (το έργο Firebase είναι υπηρεσία, όχι κτίριο) ----
_KLEIDI_ERGOU = r"(?<!firebase_)(?<![A-Za-z])(?:ergo|ergou|project)(?:_(?:name|id|onoma|kodikos))?"
_TIMI_ERGOU = r"(?P<onoma>[^\W\d][\w-]{2,})"
_ERGO = (
    re.compile(rf"--ergo[\s=]+{_TIMI_ERGOU}"),
    re.compile(rf"{_KLEIDI_ERGOU}[\"']?\s*(?::\s*str\s*)?[:=]\s*[\"']{_TIMI_ERGOU}[\"']", re.IGNORECASE),
    re.compile(rf"{_KLEIDI_ERGOU}[\"']\s*:\s*\{{\s*[\"']timi[\"']\s*:\s*[\"']{_TIMI_ERGOU}[\"']", re.IGNORECASE),
    # φάκελος έργου, παράμετρος σελίδας, αρχείο ρυθμίσεων έργου
    re.compile(r"PAGONIS_BIM[\\/]{1,2}(?P<onoma>[A-Z][A-Z0-9_-]{2,})(?!\w)"),  # κεφαλαία ASCII, όπως το --ergo
    re.compile(r"ΕΡΓΑ[\\/]{1,2}(?P<onoma>[^\W\d_][\w-]{2,})"),
    re.compile(rf"[?&]ergo={_TIMI_ERGOU}"),
    re.compile(r"(?<![A-Za-z_])ergo_(?P<onoma>[^\W\d_][^\W_]{2,})\w*\.py\b"),
    # όνομα αρχείου κατά ISO 19650-2: έργο-συντάκτης-τμήμα-επίπεδο-τύπος-ρόλος-αριθμός
    re.compile(r"(?<![\w-])(?P<onoma>[A-Z][A-Z0-9]{2,11})-[A-Z]{3}-[A-Z0-9]{1,2}-[A-Z0-9]{2}-[A-Z0-9]{2}-[A-Z]-\d"),
)
_OUDETERO = re.compile("ergo|project|dokim")  # «Έργο», «ERGO_1», «Δοκιμή»: γενική λέξη, όχι έργο

# ---- θέση κτιρίου ----
_ARITHMOS = r"-?\d+(?:\.\d+)?"
_OMADA = re.compile(rf"[(\[]\s*({_ARITHMOS}(?:\s*,\s*{_ARITHMOS})+)\s*,?\s*[)\]]")
_KLEIDI_THESIS = re.compile(
    rf"(?<![A-Za-z])(?:[xyz]0?|t[xyz]|arxi_?[xyz]|origin_?[xyz]|eastings?|northings?)[\"']?\s*(?::\s*float\s*)?[:=]\s*({_ARITHMOS})",
    re.IGNORECASE,
)
_GEOGRAFIKI = re.compile(
    r"(?<![A-Za-z])(?:lat|lon|lng|latitude|longitude|geo_\w+)[\"']?\s*[:=]\s*-?\d{1,3}\.\d{3,}", re.IGNORECASE
)

# ---- θέση στον χάρτη: τεταγμένη ΕΓΣΑ 87 με δεκαδικά (4500000.0 = παράδειγμα), ή ζεύγος μοιρών μέσα στην Ελλάδα ----
_VOREIA = re.compile(r"(?<![\d.,])((?:3[89]|4[0-6])\d{5})[.,]\d+|(?<![\d.,])((?:3\.[89]|4\.[0-6])\d{2}\.\d{3}),\d+")
# Χωρίς δεκαδικά ένας επταψήφιος μόνος του μπορεί να είναι οτιδήποτε: μετρά με τετμημένη δίπλα ή με το όνομα του άξονα
_X, _Y = r"[1-9]\d{2}\.?\d{3}(?:[.,]\d+)?", r"(?:(?:3[89]|4[0-6])\d{5}|(?:3\.[89]|4\.[0-6])\d{2}\.\d{3})"
_KENO = r"(?:[^\w.]|[.,] ){1,6}(?:[A-Za-zΑ-Ω]{1,8}[^\w.]{1,4})?"  # «, », « / », « Y=», « northing: »
_AKERAIA = re.compile(
    rf"(?<![\w.,]){_X}{_KENO}(?P<a>{_Y})(?![\d]|[.,]\d)|(?<![\w.,])(?P<b>{_Y}){_KENO}{_X}(?![\d]|[.,]\d)"
    rf"|(?<![^\W_])(?:[NYΥ]|northings?)[\"']?\s{{0,2}}[:=]?\s{{0,2}}(?P<c>{_Y})(?![\d]|[.,]\d)",
    re.IGNORECASE,
)
_PLATOS, _MIKOS = r"(?:3[4-9]|4[01])[.,]\d{4,}", r"(?:19|2\d)[.,]\d{4,}"
_MOIRES = re.compile(rf"(?<![\d.,])(?:{_PLATOS}\D{{1,12}}?{_MIKOS}|{_MIKOS}\D{{1,12}}?{_PLATOS})")

# ---- σύνδεσμος αρχείου ή φακέλου Google: δείχνει τον φάκελο ενός έργου ----
_SYNDESMOS = re.compile(
    r"(?:drive|docs)\.google\.com/(?:[\w-]+/)*(?:folders/|d/|\w+\?(?:[\w%=-]+&)*id=)[\w-]{10,}", re.IGNORECASE
)

# ---- στοιχεία κτηματολογίου και προσωπικός λογαριασμός email ----
_KTIMATOLOGIO = re.compile(r"(?:ΚΑΕΚ|KAEK|ΚΗΔ)\W{0,3}\d(?:[^\S\n]?[./-]?[^\S\n]?\d){4,}")
_EMAIL = re.compile(r"@(?:gmail|yahoo|hotmail|outlook|icloud|live)\.\w", re.IGNORECASE)

_DIPLA = {"ου": "ou", "αυ": "av", "ευ": "ev"}
_MONA = dict(zip("αβγδεζηικλμνξοπρσςτυφω", "avgdeziiklmnxoprsstyfo", strict=True)) | {"θ": "th", "χ": "ch", "ψ": "ps"}


@cache
def latinika(keimeno: str) -> str:
    """Μεταγραφή ΕΛΟΤ 743 (ISO 843) σε πεζά χωρίς τόνους: το ίδιο όνομα με ελληνικά ή λατινικά γράμματα."""
    k = "".join(c for c in unicodedata.normalize("NFD", keimeno.lower()) if not unicodedata.combining(c))
    return "".join(_MONA.get(c, c) for c in re.sub("ου|αυ|ευ", lambda m: _DIPLA[m.group()], k))


def _dekadika(arithmos: str) -> int:
    return len(arithmos.partition(".")[2])


def _einai_thesi(arithmoi: list[str]) -> bool:
    """Σημείο κτιρίου: με ακρίβεια εκατοστού και μακριά από την αρχή, ή χιλιοστά / προβολικές συντεταγμένες."""
    t = [abs(float(a)) for a in arithmoi]
    metra = sum(_dekadika(a) >= 2 for a in arithmoi) >= 2 and max(t) >= ELAXISTI_THESI_M
    return metra or (min(t) >= ELAXISTO_MELOS_MM and max(t) >= ELAXISTI_THESI_MM)


def _synthetiko(gid: str) -> bool:
    """Έξι ή περισσότερα γράμματα ή ψηφία στη σειρά (0aBcDeF…, 0123456…): φτιαγμένο με το χέρι για τεστ."""
    for seira in (re.sub("[^a-z]", "", gid.lower()), re.sub(r"\D", "", gid)):
        for vima in (1, -1):
            n = 1
            for a, b in pairwise(seira):
                n = n + 1 if ord(b) - ord(a) == vima else 1
                if n >= 6:
                    return True
    return False


def _onomata(keimeno: str) -> Iterator[tuple[int, str]]:
    for r in _ERGO:
        for m in r.finditer(keimeno):
            if not _OUDETERO.search(latinika(m["onoma"])):
                yield m.start("onoma"), m["onoma"]


def _theseis(keimeno: str, onomata: frozenset[str]) -> Iterator[tuple[int, str]]:
    """(θέση στο κείμενο, μορφή) για κάθε εύρημα."""
    yield from ((m.start(), "diadromi") for m in _DIADROMI.finditer(keimeno))
    yield from ((m.start(), "akinito") for m in _AKINITO.finditer(keimeno))
    yield from ((m.start(), "globalid") for m in _GLOBALID.finditer(keimeno) if not _synthetiko(m.group()))
    yield from ((m.start(), "syntetagmenes") for m in _OMADA.finditer(keimeno) if _einai_thesi(m[1].split(",")))
    for m in _KLEIDI_THESIS.finditer(keimeno):
        if _dekadika(m[1]) >= 2 and abs(float(m[1])) >= ELAXISTI_THESI_M:
            yield m.start(), "syntetagmenes"
    yield from ((m.start(), "syntetagmenes") for m in _GEOGRAFIKI.finditer(keimeno))
    for m in _VOREIA.finditer(keimeno):
        if int((m[1] or m[2]).replace(".", "")) % 1000:
            yield m.start(), "chartis"
    for m in _AKERAIA.finditer(keimeno):
        if int((m["a"] or m["b"] or m["c"]).replace(".", "")) % 1000:
            yield m.start(), "chartis"
    yield from ((m.start(), "syndesmos") for m in _SYNDESMOS.finditer(keimeno))
    yield from ((m.start(), "chartis") for m in _MOIRES.finditer(keimeno))
    yield from ((m.start(), "ktimatologio") for m in _KTIMATOLOGIO.finditer(keimeno))
    yield from ((m.start(), "email") for m in _EMAIL.finditer(keimeno))
    yield from ((thesi, "ergo") for thesi, _ in _onomata(keimeno))
    yield from ((thesi, "ergo") for thesi in _gnosta(keimeno, onomata))


def _gnosta(keimeno: str, onomata: frozenset[str]) -> Iterator[int]:
    if onomata:
        for m in re.finditer(r"[^\W\d_]{3,}", keimeno):
            if latinika(m.group()).startswith(tuple(onomata)):
                yield m.start()


def vres(arxeia: Mapping[str, str], onomata: Iterable[str] = ()) -> list[Evrima]:
    """Όλα τα ευρήματα, ένα ανά γραμμή και μορφή. Όνομα έργου που δηλώνεται σε ένα αρχείο ψάχνεται και στα υπόλοιπα,
    και στα ονόματα των αρχείων (γραμμή 0)."""
    gnosta = frozenset({latinika(o) for o in onomata} | {latinika(o) for k in arxeia.values() for _, o in _onomata(k)})
    return sorted(
        {
            Evrima(a, k.count("\n", 0, thesi) + 1, morfi)
            for a, k in arxeia.items()
            for thesi, morfi in _theseis(k, gnosta)
        }
        | {Evrima(a, 0, "ergo") for a in arxeia for _ in _gnosta(a, gnosta)}
    )


def ana_arxeio(evrimata: Iterable[Evrima]) -> dict[str, dict[str, int]]:
    """{αρχείο: {μορφή: πλήθος γραμμών}}"""
    c = Counter((e.arxeio, e.morfi) for e in evrimata)
    d: dict[str, dict[str, int]] = {}
    for (a, m), n in sorted(c.items()):
        d.setdefault(a, {})[m] = n
    return d


def diavase(riza: Path) -> dict[str, str]:
    """Τα αρχεία κειμένου κάτω από τον φάκελο, με διαδρομή σχετική προς αυτόν."""
    return {
        p.relative_to(riza).as_posix(): p.read_text(encoding="utf-8", errors="replace")
        for p in sorted(riza.rglob("*"))
        if p.suffix.lower() in KATALIXEIS and "__pycache__" not in p.parts and p.is_file()
    }


def diavase_repo(riza: Path) -> dict[str, str]:
    """Τα αρχεία κειμένου του git (και τα νέα που δεν αγνοούνται), με διαδρομή από τη ρίζα του repository."""
    entoli = ["git", "-C", str(riza), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    onomata = subprocess.run(entoli, capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    return {
        o: (riza / o).read_text(encoding="utf-8", errors="replace")
        for o in sorted(set(onomata))
        if Path(o).suffix.lower() in KATALIXEIS and (riza / o).is_file()
    }


def main(argv: list[str] | None = None) -> int:
    for roi in (sys.stdout, sys.stderr):  # κονσόλα Windows (cp1253): «✓ ✗» γίνονται «?», όχι κατάρρευση
        if hasattr(roi, "reconfigure"):
            roi.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description="τιμές έργου μέσα σε script (ADR-0015)")
    ap.add_argument("fakelos", type=Path)
    ap.add_argument(
        "--onomata", nargs="*", default=[], help="ονόματα έργων που ψάχνει επιπλέον (δεν γράφονται πουθενά)"
    )
    a = ap.parse_args(argv)
    evrimata = vres(diavase(a.fakelos), a.onomata)
    for e in evrimata:
        print(f"{e.arxeio}:{e.grammi} {e.morfi}")
    return 1 if evrimata else 0


if __name__ == "__main__":
    sys.exit(main())
