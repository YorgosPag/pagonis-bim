"""ΠΗΓ-01 φάση 3: λήψη επίσημου εγγράφου → αντίγραφο εκτός git + στιγμιότυπο Wayback + εγγραφή τεκμηρίου.

Κατεβαίνουν **πάντα και τα δύο**: το κείμενο από τον φορέα και η πράξη ισχύος από το Εθνικό Τυπογραφείο (ή ρητά
«δεν δημοσιεύθηκε σε ΦΕΚ»). Η λήψη και το Save Page Now δίνονται ως συναρτήσεις: τα τεστ δεν χρειάζονται δίκτυο.
Το Wayback που αποτυγχάνει γράφεται ως `sfalma` στην εγγραφή και στα μηνύματα (ποτέ σιωπή). Υπάρχον αντίγραφο ή
εγγραφή δεν αντικαθίσταται ποτέ (ISO 15489-1, ISO 14721).
"""

from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

from .eggrafi import (
    EGKEKRIMENES_PIGES,
    PLIROFORIAKO,
    PLIROFORIAKOI_EKDOTES,
    arxeio,
    eidos,
    elegxos_url,
    epikyrosi,
    grapse,
)
from .elegxos import Lipsi

Wayback = Callable[[str], tuple[str | None, str | None]]
SPN = "https://web.archive.org/save/"
_STIGMIOTYPO = re.compile(r"^https://web\.archive\.org/web/[0-9]{14}/\S+$")
XRONOLIMIO_S = 120


def wayback_diktyou(url: str) -> tuple[str | None, str | None]:
    """Save Page Now (δωρεάν): (διεύθυνση στιγμιοτύπου, None) ή (None, αιτία αποτυχίας)."""
    try:
        with urllib.request.urlopen(SPN + url, timeout=XRONOLIMIO_S) as apantisi:
            telikos = str(apantisi.geturl())
            topothesia = apantisi.headers.get("Content-Location")
    except urllib.error.HTTPError as e:
        return None, f"Save Page Now: HTTP {e.code}"
    except (OSError, ValueError) as e:
        return None, f"Save Page Now: {type(e).__name__}"
    if _STIGMIOTYPO.match(telikos):
        return telikos, None
    if topothesia and _STIGMIOTYPO.match(f"https://web.archive.org{topothesia}"):
        return f"https://web.archive.org{topothesia}", None
    return None, "Save Page Now: δεν επέστρεψε διεύθυνση στιγμιοτύπου"


def _epektasi(url: str) -> str:
    kataliksi = PurePosixPath(urllib.parse.urlparse(url).path).suffix.lower()
    return kataliksi if re.fullmatch(r"\.[a-z0-9]{1,5}", kataliksi) else ".bin"


_APAGOREYMENOS_CLAUDE = "_claude"  # ο φάκελος _CLAUDE τον γράφει μόνο ο Claude (AGENTS.md)


def elegxos_claude(fakelos: Path, orisma: str) -> str | None:
    """None αν ο φάκελος δεν είναι κάτω από `_CLAUDE` (χωρίς διάκριση πεζών / κεφαλαίων)."""
    if any(meros.lower() == _APAGOREYMENOS_CLAUDE for meros in fakelos.resolve().parts):
        return f"{orisma} {fakelos}: όχι κάτω από «_CLAUDE» (τον γράφει μόνο ο Claude)"
    return None


def elegxos_fakelou_antigrafon(fakelos: Path) -> str | None:
    """None αν ο φάκελος αντιγράφων είναι εκτός κάθε repository git, εκτός «public» και εκτός «_CLAUDE» (τα
    αντίγραφα δεν μπαίνουν ποτέ στο git ούτε δημοσιεύονται)."""
    pliris = fakelos.resolve()
    if any(meros.lower() == "public" for meros in pliris.parts):
        return f"--antigrafa {fakelos}: όχι κάτω από «public»"
    if (aitia := elegxos_claude(fakelos, "--antigrafa")) is not None:
        return aitia
    repo = Path(__file__).resolve().parents[3]
    for goneas in (pliris, *pliris.parents):
        if goneas == repo or (goneas / ".git").exists():
            return f"--antigrafa {fakelos}: όχι μέσα σε repository ({goneas})· τα αντίγραφα μένουν εκτός git"
    return None


def _antigrafo(url: str, onoma: str, kwdikos: str) -> str:
    return f"piges/{kwdikos}/{onoma}{_epektasi(url)}"


def _proelegxos(
    meta: dict[str, Any], url_keimenou: str, praxi: dict[str, Any], fakelos_eggrafon: Path, fakelos_antigrafon: Path
) -> list[tuple[str, str]]:
    """Όλοι οι έλεγχοι που δεν χρειάζονται δίκτυο, ΠΡΙΝ από κάθε λήψη και Save Page Now.

    Η εγγραφή επικυρώνεται ολόκληρη με δοκιμαστικά αρχεία (σχήμα: μοτίβο kwdikos, πεδία ΦΕΚ· φορέας του κειμένου,
    Εθνικό Τυπογραφείο για την πράξη). Επιστρέφει [(url, σχετική διαδρομή αντιγράφου)] αφού ελέγξει ότι κανένας
    προορισμός (εγγραφή ή αντίγραφο) δεν υπάρχει ήδη.
    """
    if (aitia := elegxos_fakelou_antigrafon(fakelos_antigrafon)) is not None:
        raise ValueError(aitia)
    if (aitia := elegxos_claude(fakelos_eggrafon, "--fakelos")) is not None:
        raise ValueError(aitia)
    kwdikos = str(meta.get("kwdikos", ""))
    lipseis = [(url_keimenou, "keimeno")] + ([(str(praxi.get("url", "")), "fek")] if "fek" in praxi else [])
    # Πρώτο φίλτρο πριν από το δίκτυο· το ακριβές (ποιο host για ποιο είδος) το επιβάλλει η `epikyrosi` παρακάτω.
    epitreptoi = EGKEKRIMENES_PIGES | (PLIROFORIAKOI_EKDOTES if eidos(meta) == PLIROFORIAKO else frozenset())
    for url, _ in lipseis:
        if (aitia := elegxos_url(url, epitreptoi)) is not None:
            raise ValueError(aitia)
    dokimi = [arxeio(url, b"\0", _antigrafo(url, onoma, kwdikos), wayback_sfalma="-") for url, onoma in lipseis]
    if "fek" in praxi:
        praxi_isxyos: dict[str, Any] = {"fek": praxi["fek"], "arxeio": dokimi[1]}
    else:
        praxi_isxyos = {"den_fek": praxi.get("den_fek"), "pou_vrethike": praxi.get("pou_vrethike")}
    if sfalmata := epikyrosi({**meta, "keimeno": dokimi[0], "praxi_isxyos": praxi_isxyos, "elegxoi": []}):
        raise ValueError("μη έγκυρη εγγραφή:\n" + "\n".join(sfalmata))
    if (fakelos_eggrafon / f"{kwdikos}.json").exists():
        raise ValueError(f"{kwdikos}: η εγγραφή υπάρχει ήδη (νέα έκδοση = νέος κωδικός)")
    antigrafa = [(url, a["antigrafo"]) for (url, _), a in zip(lipseis, dokimi, strict=True)]
    if yparxoun := [s for _, s in antigrafa if (fakelos_antigrafon / s).exists()]:
        raise ValueError(f"το αντίγραφο υπάρχει ήδη: {fakelos_antigrafon / yparxoun[0]} (δεν αντικαθίσταται ποτέ)")
    return antigrafa


def _arxeio(
    url: str, antigrafo: str, lipsi: Lipsi, wayback: Wayback, pote: datetime | None
) -> tuple[dict[str, Any], bytes]:
    dedomena = lipsi(url)
    if dedomena is None:
        raise ValueError(f"{url}: η λήψη απέτυχε (ή ξεπερνά το όριο μεγέθους)")
    wb, sfalma = wayback(url)
    return arxeio(url, dedomena, antigrafo, pote, wayback=wb, wayback_sfalma=sfalma), dedomena


def lipsi_eggrafis(
    *,
    meta: dict[str, Any],
    url_keimenou: str,
    praxi: dict[str, Any],
    fakelos_eggrafon: Path,
    fakelos_antigrafon: Path,
    lipsi: Lipsi,
    wayback: Wayback,
    pote: datetime | None = None,
) -> tuple[Path, list[str]]:
    """Φτιάχνει εγγραφή + αντίγραφα. `meta`: kwdikos, titlos, foreas, ekdosi, egkrisi_lipsis [, eidos, simeiosi].

    `praxi`: ``{"fek": {arithmos, teuxos, imerominia}, "url": <et.gr>}`` ή ``{"den_fek": ..., "pou_vrethike": ...}``.
    Επιστρέφει (διαδρομή εγγραφής, μηνύματα για Wayback που απέτυχε). Σφάλμα ⇒ ValueError και τίποτα γραμμένο:
    οι έλεγχοι χωρίς δίκτυο γίνονται πριν από κάθε λήψη, κανένας προορισμός δεν πρέπει να υπάρχει, και αν αποτύχει
    η εγγραφή σβήνονται τα αντίγραφα που μόλις γράφτηκαν.
    """
    antigrafa = _proelegxos(meta, url_keimenou, praxi, fakelos_eggrafon, fakelos_antigrafon)
    arxeia: list[dict[str, Any]] = []
    dedomena: list[bytes] = []
    for url, sxetiko in antigrafa:
        a, d = _arxeio(url, sxetiko, lipsi, wayback, pote)
        arxeia.append(a)
        dedomena.append(d)
    if "fek" in praxi:
        praxi_isxyos: dict[str, Any] = {"fek": praxi["fek"], "arxeio": arxeia[1]}
    else:
        praxi_isxyos = {"den_fek": praxi["den_fek"], "pou_vrethike": praxi["pou_vrethike"]}
    eggrafi = {**meta, "keimeno": arxeia[0], "praxi_isxyos": praxi_isxyos, "elegxoi": []}
    if sfalmata := epikyrosi(eggrafi):
        raise ValueError("μη έγκυρη εγγραφή:\n" + "\n".join(sfalmata))
    grammena: list[Path] = []
    neoi_fakeloi: list[Path] = []  # όσοι φάκελοι φτιάχτηκαν τώρα (π.χ. piges/<kwdikos>/), από τον βαθύτερο
    try:
        for a, d in zip(arxeia, dedomena, strict=True):
            proorismos = fakelos_antigrafon / a["antigrafo"]
            neoi_fakeloi += [g for g in (proorismos.parent, *proorismos.parent.parents) if not g.exists()]
            proorismos.parent.mkdir(parents=True, exist_ok=True)
            with proorismos.open("xb") as f:  # υπάρχον αντίγραφο δεν αντικαθίσταται ποτέ
                grammena.append(proorismos)
                f.write(d)
        stoxos = grapse(eggrafi, fakelos_eggrafon)
    except BaseException:
        for g in grammena:  # σφάλμα ⇒ τίποτα γραμμένο
            g.unlink(missing_ok=True)
        for fakelos in sorted(set(neoi_fakeloi), key=lambda p: len(p.parts), reverse=True):
            if fakelos.is_dir() and not any(fakelos.iterdir()):  # μόνο άδειοι, μόνο όσοι φτιάχτηκαν τώρα
                fakelos.rmdir()
        raise
    minymata = [f"Wayback απέτυχε: {a['url']} · {a['wayback']['sfalma']}" for a in arxeia if "sfalma" in a["wayback"]]
    return stoxos, minymata
