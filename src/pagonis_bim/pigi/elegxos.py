"""ΠΗΓ-01 φάση 2: περιοδικός έλεγχος εγγραφών (ξανακατεβάζει από το ίδιο URL και συγκρίνει το sha256).

Αν το αρχείο άλλαξε ή χάθηκε ο έλεγχος το καταγράφει στο `elegxoi` της εγγραφής (μόνο προσθήκη, ποτέ σβήσιμο) και η
εντολή τελειώνει με κωδικό 1, ώστε η ωριαία εργασία του συντονιστή να ειδοποιήσει. Το αντίγραφο δεν αγγίζεται ποτέ·
νέα έκδοση = νέα εγγραφή (ISO 14721, fixity). Η λήψη δίνεται ως συνάρτηση: τα τεστ δεν χρειάζονται δίκτυο.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from .eggrafi import (
    EGKEKRIMENES_PIGES,
    PLIROFORIAKO,
    eidos,
    elegxos_akeraiotitas,
    elegxos_url,
    epikyrosi,
    json_bytes,
    sha256,
    utc,
)

Lipsi = Callable[[str], bytes | None]
ORIO_BYTES = 256 * 1024 * 1024
XRONOLIMIO_S = 60


class _MonoEgkekrimenes(urllib.request.HTTPRedirectHandler):
    """Μια ανακατεύθυνση σε host εκτός λίστας (ή όχι https) απορρίπτεται."""

    def __init__(self, epitreptoi: frozenset[str] = EGKEKRIMENES_PIGES) -> None:
        super().__init__()
        self.epitreptoi = epitreptoi

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        if (aitia := elegxos_url(newurl, self.epitreptoi)) is not None:
            raise urllib.error.URLError(f"ανακατεύθυνση απορρίφθηκε: {aitia}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def lipsi_diktyou(url: str, epitreptoi: frozenset[str] = EGKEKRIMENES_PIGES) -> bytes | None:
    """Κατεβάζει μόνο από εγκεκριμένη πηγή· None σε οποιοδήποτε σφάλμα ή αν ξεπερνά το όριο μεγέθους.

    `epitreptoi`: τα host που επιτρέπονται (και για ανακατεύθυνση)· προεπιλογή οι κανονιστικές πηγές. Για εγγραφή
    `pliroforiako` δίνεται η λίστα `PLIROFORIAKOI_EKDOTES`.
    """
    if elegxos_url(url, epitreptoi) is not None:
        return None
    anoigma = urllib.request.build_opener(_MonoEgkekrimenes(epitreptoi)).open
    try:
        with anoigma(url, timeout=XRONOLIMIO_S) as apantisi:
            dedomena: bytes = apantisi.read(ORIO_BYTES + 1)
    except (OSError, ValueError):
        return None
    return dedomena if 0 < len(dedomena) <= ORIO_BYTES else None


def arxeia_url(eggrafi: dict[str, Any]) -> list[str]:
    """Τα URL που ελέγχονται: το κείμενο και, αν υπάρχει ΦΕΚ, η πράξη ισχύος."""
    urls = [eggrafi["keimeno"]["url"]]
    if "arxeio" in eggrafi["praxi_isxyos"]:
        urls.append(eggrafi["praxi_isxyos"]["arxeio"]["url"])
    return urls


def elegxe(eggrafi: dict[str, Any], lipsi: Lipsi, pote: datetime | None = None) -> list[dict[str, Any]]:
    """Νέες γραμμές `elegxoi` (όχι ακόμη στην εγγραφή): μία ανά URL, με το sha256 που βρέθηκε."""
    stin = utc(pote)
    gia_url = {
        "keimeno": eggrafi["keimeno"],
        **({"praxi": eggrafi["praxi_isxyos"]["arxeio"]} if "arxeio" in eggrafi["praxi_isxyos"] else {}),
    }
    apotelesmata: list[dict[str, Any]] = []
    for a in gia_url.values():
        dedomena = lipsi(a["url"])
        apotelesma = elegxos_akeraiotitas(a, dedomena)
        gramm: dict[str, Any] = {"pote_utc": stin, "url": a["url"], "apotelesma": apotelesma}
        if dedomena is not None:
            gramm["sha256"] = sha256(dedomena)
        apotelesmata.append(gramm)
    return apotelesmata


def elegxe_fakelo(
    fakelos: Path, lipsi: Lipsi, pote: datetime | None = None, lipsi_pliroforiakon: Lipsi | None = None
) -> tuple[int, list[str]]:
    """Ελέγχει κάθε `*.json` του φακέλου· προσθέτει τις γραμμές στο `elegxoi` και επιστρέφει (κωδικός, μηνύματα).

    Κωδικός 0 = όλα ίδια · 1 = άλλαξε ή χάθηκε κάτι (ειδοποίηση). Άκυρη εγγραφή ⇒ ValueError (δεν αγγίζεται).
    Οι εγγραφές `pliroforiako` κατεβαίνουν με `lipsi_pliroforiakon` (αν δοθεί), αφού επικυρωθούν.
    """
    kodikos = 0
    minymata: list[str] = []
    for arxeio in sorted(fakelos.glob("*.json")):
        eggrafi = json.loads(arxeio.read_text(encoding="utf-8"))
        if sfalmata := epikyrosi(eggrafi):
            raise ValueError(f"{arxeio.name}: μη έγκυρη εγγραφή: {sfalmata[0]}")
        diki_tis = lipsi_pliroforiakon if eidos(eggrafi) == PLIROFORIAKO and lipsi_pliroforiakon else lipsi
        nees = elegxe(eggrafi, diki_tis, pote)
        eggrafi["elegxoi"] = [*eggrafi["elegxoi"], *nees]
        proswrino = arxeio.with_suffix(".json.tmp")
        proswrino.write_bytes(json_bytes(eggrafi))
        proswrino.replace(arxeio)
        for g in nees:
            minymata.append(f"{eggrafi['kwdikos']}: {g['apotelesma']} · {g['url']}")
            if g["apotelesma"] != "idio":
                kodikos = 1
    return kodikos, minymata
