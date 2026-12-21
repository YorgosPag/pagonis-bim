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

from .eggrafi import arxeio, elegxos_url, epikyrosi, grapse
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


def _arxeio(
    url: str, onoma: str, kwdikos: str, lipsi: Lipsi, wayback: Wayback, pote: datetime | None
) -> tuple[dict[str, Any], bytes]:
    if (aitia := elegxos_url(url)) is not None:
        raise ValueError(aitia)
    dedomena = lipsi(url)
    if dedomena is None:
        raise ValueError(f"{url}: η λήψη απέτυχε (ή ξεπερνά το όριο μεγέθους)")
    wb, sfalma = wayback(url)
    antigrafo = f"piges/{kwdikos}/{onoma}{_epektasi(url)}"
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
    """Φτιάχνει εγγραφή + αντίγραφα. `meta`: kwdikos, titlos, foreas, ekdosi, egkrisi_lipsis.

    `praxi`: ``{"fek": {arithmos, teuxos, imerominia}, "url": <et.gr>}`` ή ``{"den_fek": ..., "pou_vrethike": ...}``.
    Επιστρέφει (διαδρομή εγγραφής, μηνύματα για Wayback που απέτυχε). ValueError χωρίς να γραφτεί τίποτα.
    """
    kwdikos = meta["kwdikos"]
    if (fakelos_eggrafon / f"{kwdikos}.json").exists():
        raise ValueError(f"{kwdikos}: η εγγραφή υπάρχει ήδη (νέα έκδοση = νέος κωδικός)")
    keimeno, dedomena_k = _arxeio(url_keimenou, "keimeno", kwdikos, lipsi, wayback, pote)
    antigrafa = [(keimeno["antigrafo"], dedomena_k)]
    arxeia = [keimeno]
    if "fek" in praxi:
        arx, dedomena_f = _arxeio(praxi["url"], "fek", kwdikos, lipsi, wayback, pote)
        praxi_isxyos: dict[str, Any] = {"fek": praxi["fek"], "arxeio": arx}
        antigrafa.append((arx["antigrafo"], dedomena_f))
        arxeia.append(arx)
    else:
        praxi_isxyos = {"den_fek": praxi["den_fek"], "pou_vrethike": praxi["pou_vrethike"]}
    eggrafi = {**meta, "keimeno": keimeno, "praxi_isxyos": praxi_isxyos, "elegxoi": []}
    if sfalmata := epikyrosi(eggrafi):
        raise ValueError("μη έγκυρη εγγραφή:\n" + "\n".join(sfalmata))
    for sxetiko, dedomena in antigrafa:
        proorismos = fakelos_antigrafon / sxetiko
        proorismos.parent.mkdir(parents=True, exist_ok=True)
        with proorismos.open("xb") as f:  # υπάρχον αντίγραφο δεν αντικαθίσταται ποτέ
            f.write(dedomena)
    minymata = [f"Wayback απέτυχε: {a['url']} · {a['wayback']['sfalma']}" for a in arxeia if "sfalma" in a["wayback"]]
    return grapse(eggrafi, fakelos_eggrafon), minymata
