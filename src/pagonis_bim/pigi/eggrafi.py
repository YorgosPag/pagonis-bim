"""ΠΗΓ-01 φάση 1: εγγραφή τεκμηρίου επίσημου εγγράφου (σχήμα, εγκεκριμένες πηγές, sha256, έλεγχος ακεραιότητας).

Κάθε επίσημο έγγραφο (ΤΟΤΕΕ, εγκύκλιος, οδηγία) τεκμηριώνεται με ΔΥΟ αρχεία στην ίδια εγγραφή: το πλήρες κείμενο από
τον φορέα που το εκδίδει και την πράξη ισχύος από το Εθνικό Τυπογραφείο (ΦΕΚ), ή ρητά «δεν δημοσιεύθηκε σε ΦΕΚ».
Για κάθε αρχείο: URL, ώρα λήψης UTC, μέγεθος, sha256, αντίγραφο ΕΚΤΟΣ git και στιγμιότυπο Wayback ή η αιτία
αποτυχίας (ISO 15489-1:2016, ISO 14721 fixity).

Εδώ δεν γίνεται καμία λήψη: η λήψη, το Wayback και ο περιοδικός έλεγχος (φάση 2) δίνουν bytes σε αυτές τις
συναρτήσεις. Έτσι η λογική ελέγχεται χωρίς δίκτυο και κάθε αποτέλεσμα είναι ντετερμινιστικό.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from functools import cache
from importlib import resources
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator

# Επίσημες πηγές για έγγραφα κανονισμών, μόνο δωρεάν (έγκριση Γιώργου 19/12/2026 02:37, #87). Ακριβή ονόματα host:
# κάθε νέος φορέας μπαίνει εδώ με PR. Πρότυπα επί πληρωμή (EN / ΕΛΟΤ) δεν μπαίνουν ποτέ: πάνε στον Γιώργο.
EGKEKRIMENOI_FOREIS = frozenset({"tee.gr", "www.tee.gr", "web.tee.gr"})
# Εθνικό Τυπογραφείο: ο ιστότοπος και το αποθετήριο PDF των ΦΕΚ στο οποίο παραπέμπει το search.et.gr
# (έγκριση Γιώργου 22/12/2026: «τα αρχεία θα πρέπει να κατεβαίνουν από το Εθνικό Τυπογραφείο και από επίσημους φορείς»).
ETHNIKO_TYPOGRAFEIO = frozenset({"et.gr", "www.et.gr", "search.et.gr", "ia37rg02wpsa01.blob.core.windows.net"})
EGKEKRIMENES_PIGES = EGKEKRIMENOI_FOREIS | ETHNIKO_TYPOGRAFEIO

# Είδος εγγραφής, όπως οι «normative references» και η «bibliography» των προτύπων ISO / CEN (ISO/IEC Directives
# Part 2). `kanonistiko` (προεπιλογή): νόμος, ΦΕΚ, ΤΟΤΕΕ, εγκύκλιος — βάση κανόνα ελέγχου.
# `pliroforiako`: οδηγός του κλάδου, μόνο για ανάγνωση και τεκμηρίωση· ΠΟΤΕ βάση κανόνα ελέγχου (Κ-092 σημ. 9).
KANONISTIKO = "kanonistiko"
PLIROFORIAKO = "pliroforiako"
# Εκδότες πληροφοριακών οδηγών, μόνο ο επίσημος ιστότοπος του εκδότη (έγκριση Γιώργου 21/12/2026: European
# Application Guideline for ETICS της EAE). Ισχύουν ΜΟΝΟ για εγγραφή `pliroforiako`· κάθε νέος εκδότης με PR.
PLIROFORIAKOI_EKDOTES = frozenset({"www.ea-etics.com", "ea-etics.com"})


@cache
def _elegktis() -> Draft202012Validator:
    keimeno = resources.files(__package__).joinpath("sxhmata", "eggrafi.schema.json").read_text(encoding="utf-8")
    return Draft202012Validator(json.loads(keimeno))


def sxhma() -> dict[str, Any]:
    schema: dict[str, Any] = _elegktis().schema  # type: ignore[assignment]
    return schema


def eidos(eggrafi: dict[str, Any]) -> str:
    """Το είδος της εγγραφής· χωρίς πεδίο `eidos` = `kanonistiko` (όπως όλες οι εγγραφές πριν από το πεδίο)."""
    return str(eggrafi.get("eidos", KANONISTIKO))


def epitreptoi_keimenou(eidos_eggrafis: str) -> frozenset[str]:
    """Από πού επιτρέπεται το κείμενο: κανονιστικό μόνο από εγκεκριμένο φορέα, πληροφοριακό μόνο από εκδότη οδηγών."""
    return (
        PLIROFORIAKOI_EKDOTES if eidos_eggrafis == PLIROFORIAKO else EGKEKRIMENES_PIGES
    )  # ΦΕΚ ως κείμενο: πηγή το Εθνικό Τυπογραφείο


def host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def elegxos_url(url: str, epitreptoi: frozenset[str] = EGKEKRIMENES_PIGES) -> str | None:
    """None αν το URL επιτρέπεται· αλλιώς η αιτία. Μόνο https, μόνο ακριβές host της λίστας (όχι υποτομείς)."""
    meri = urlsplit(url)
    if meri.scheme != "https":
        return f"{url}: μόνο https"
    try:
        thyra = meri.port
    except ValueError:
        return f"{url}: μη έγκυρη θύρα"
    if meri.username or meri.password or thyra not in (None, 443):
        return f"{url}: χωρίς στοιχεία χρήστη ή άλλη θύρα"
    if host(url) not in epitreptoi:
        return f"{url}: το {host(url) or '—'} δεν είναι στις εγκεκριμένες πηγές"
    return None


def sha256(dedomena: bytes) -> str:
    return hashlib.sha256(dedomena).hexdigest()


def utc(pote: datetime | None = None) -> str:
    """Ώρα UTC με ακρίβεια δευτερολέπτου («2026-12-19T00:37:00Z»). Η ώρα χωρίς ζώνη απορρίπτεται."""
    pote = pote or datetime.now(UTC)
    if pote.tzinfo is None:
        raise ValueError("ώρα χωρίς ζώνη: δώσε UTC")
    return pote.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def arxeio(
    url: str,
    dedomena: bytes,
    antigrafo: str,
    pote: datetime | None = None,
    wayback: str | None = None,
    wayback_sfalma: str | None = None,
) -> dict[str, Any]:
    """Ένα αρχείο της εγγραφής από τα bytes που κατέβηκαν. Το Wayback: ή η διεύθυνση ή η αιτία αποτυχίας."""
    if (wayback is None) == (wayback_sfalma is None):
        raise ValueError("Wayback: δώσε ή τη διεύθυνση ή την αιτία αποτυχίας (ποτέ σιωπή)")
    if not dedomena:
        raise ValueError(f"{url}: κενό αρχείο")
    return {
        "url": url,
        "lifthike_utc": utc(pote),
        "megethos": len(dedomena),
        "sha256": sha256(dedomena),
        "antigrafo": antigrafo,
        "wayback": {"url": wayback} if wayback is not None else {"sfalma": wayback_sfalma},
    }


def elegxos_antigrafou(antigrafo: str) -> str | None:
    """None αν η διαδρομή είναι σχετική, χωρίς «..», «:» και «\\» (το αντίγραφο μένει εκτός repo)."""
    p = PurePosixPath(antigrafo)
    if p.is_absolute() or "\\" in antigrafo or ":" in antigrafo or ".." in p.parts:
        return f"antigrafo {antigrafo}: μόνο σχετική διαδρομή, χωρίς «..», «:» ή «\\»"
    return None


def epikyrosi(eggrafi: dict[str, Any]) -> list[str]:
    """Σχήμα + διασταύρωση: το κείμενο από εγκεκριμένο φορέα, η πράξη ισχύος από το Εθνικό Τυπογραφείο."""
    sfalmata = sorted(f"{e.json_path[2:] or '/'}: {e.message}" for e in _elegktis().iter_errors(eggrafi))
    if sfalmata:
        return sfalmata
    praxi_arxeio = [eggrafi["praxi_isxyos"]["arxeio"]] if "arxeio" in eggrafi["praxi_isxyos"] else []
    if antigrafa := [a for x in [eggrafi["keimeno"], *praxi_arxeio] if (a := elegxos_antigrafou(x["antigrafo"]))]:
        return antigrafa
    url = eggrafi["keimeno"]["url"]
    if (aitia := elegxos_url(url, epitreptoi_keimenou(eidos(eggrafi)))) is not None:
        sfalmata.append(f"keimeno: {aitia} ({eidos(eggrafi)})")
    praxi = eggrafi["praxi_isxyos"]
    if eidos(eggrafi) == PLIROFORIAKO and "arxeio" in praxi:
        sfalmata.append("praxi_isxyos: πληροφοριακός οδηγός δεν έχει ΦΕΚ — δώσε «δεν δημοσιεύθηκε σε ΦΕΚ»")
    if "arxeio" in praxi and (aitia := elegxos_url(praxi["arxeio"]["url"], ETHNIKO_TYPOGRAFEIO)) is not None:
        sfalmata.append(f"praxi_isxyos: {aitia}")
    return sfalmata


def pliroforiakoi_kwdikoi(fakelos: Path) -> set[str]:
    """Οι κωδικοί των εγγραφών `pliroforiako` του φακέλου εγγραφών (π.χ. mitroo/piges)."""
    kwdikoi: set[str] = set()
    for arxeio_eggrafis in sorted(fakelos.glob("*.json")) if fakelos.is_dir() else []:
        eggrafi = json.loads(arxeio_eggrafis.read_text(encoding="utf-8"))
        if isinstance(eggrafi, dict) and eidos(eggrafi) == PLIROFORIAKO:
            kwdikoi.add(str(eggrafi.get("kwdikos", "")))
    return kwdikoi - {""}


def elegxos_vasis_kanonon(kanones: list[dict[str, Any]], pliroforiakoi: set[str]) -> list[str]:
    """Κανένας κανόνας δεν στηρίζεται σε πληροφοριακή πηγή (Κ-092 σημ. 9): τα πεδία βάσης (`vasi`, `nomothesia`)
    δεν αναφέρουν κωδικό εγγραφής `pliroforiako` ούτε ιστότοπο εκδότη πληροφοριακών οδηγών. Επιστρέφει ευρήματα."""
    apagoreymena = sorted(pliroforiakoi | PLIROFORIAKOI_EKDOTES)
    eyrimata: list[str] = []
    for kanonas in kanones:
        for pedio in ("vasi", "nomothesia"):
            timi = json.dumps(kanonas.get(pedio, ""), ensure_ascii=False).lower()
            eyrimata += [
                f"{kanonas.get('kwdikos', '?')}: το «{pedio}» αναφέρει πληροφοριακή πηγή «{x}» (ποτέ βάση κανόνα)"
                for x in apagoreymena
                if x.lower() in timi
            ]
    return eyrimata


def elegxos_akeraiotitas(a: dict[str, Any], dedomena: bytes | None) -> str:
    """Σύγκριση με νέα λήψη από το ίδιο URL: «idio», «allaxe» ή «xathike» (None = δεν κατέβηκε)."""
    if dedomena is None:
        return "xathike"
    return "idio" if sha256(dedomena) == a["sha256"] else "allaxe"


def json_bytes(eggrafi: dict[str, Any]) -> bytes:
    """Ντετερμινιστικά bytes της εγγραφής (ίδια εγγραφή ⇒ ίδια bytes)."""
    return (json.dumps(eggrafi, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def grapse(eggrafi: dict[str, Any], fakelos: Path) -> Path:
    """Γράφει `<kwdikos>.json` μόνο αν περνά την επικύρωση. Υπάρχουσα εγγραφή δεν αντικαθίσταται ποτέ."""
    if sfalmata := epikyrosi(eggrafi):
        raise ValueError("μη έγκυρη εγγραφή:\n" + "\n".join(sfalmata))
    stoxos = fakelos / f"{eggrafi['kwdikos']}.json"
    fakelos.mkdir(parents=True, exist_ok=True)
    with stoxos.open("xb") as f:
        f.write(json_bytes(eggrafi))
    return stoxos
