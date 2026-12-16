"""Εκτελεστής της ροής Κ-094 Φ1: τρέχει τα στάδια με τη σειρά· σε αποτυχία ΣΤΟΠ, τίποτα δεν δημοσιεύεται.

«Δημοσίευση» είναι μόνο το τελευταίο στάδιο (πρόχειρο σελίδας): αν αποτύχει οτιδήποτε πριν, δεν τρέχει ποτέ.
Εξαίρεση μέσα σε στάδιο = αποτυχία του σταδίου (με το μήνυμα), όχι κατάρρευση του εκτελεστή.
Τελική αναφορά: JSON + md στο <έργο>\\LOGS\\.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Sequence
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from .stadio import Exodos, Plaisio, Stadio

ONOMA_ERGOU = re.compile(r"^[A-Z0-9_]{1,40}$")


def _trexe_ena(stadio: Stadio, eisodos: dict[str, Any], plaisio: Plaisio) -> tuple[Exodos, float]:
    arxi = time.perf_counter()
    try:
        # το Protocol δεν επιβάλλεται στον χρόνο εκτέλεσης: ένα πρόσθετο μπορεί να επιστρέψει οτιδήποτε
        apotelesma: object = stadio.trexe(eisodos, plaisio)
        if isinstance(apotelesma, Exodos) and apotelesma.katastasi in ("ok", "apotyxia"):
            exodos = apotelesma
        else:
            exodos = Exodos("apotyxia", f"μη έγκυρη έξοδος σταδίου: {apotelesma!r}")
    except Exception as e:  # κάθε σφάλμα σταδίου = αποτυχία σταδίου, με ίχνος στην αναφορά
        exodos = Exodos("apotyxia", f"{type(e).__name__}: {e}")
    return exodos, round(time.perf_counter() - arxi, 3)


def trexe_roi(stadia: Sequence[Stadio], plaisio: Plaisio) -> dict[str, Any]:
    """Τρέχει τα στάδια και επιστρέφει την αναφορά (χωρίς να τη γράψει)."""
    onomata = [s.onoma for s in stadia]
    if len(set(onomata)) != len(onomata):
        raise ValueError(f"διπλό όνομα σταδίου: {onomata}")
    plaisio.fakelos_ektelesis.mkdir(parents=True, exist_ok=True)
    apotelesmata: list[dict[str, Any]] = []
    eisodos: dict[str, Any] = {}
    for stadio in stadia:
        exodos, xronos = _trexe_ena(stadio, eisodos, plaisio)
        apotelesmata.append({"stadio": stadio.onoma, "xronos_s": xronos, **asdict(exodos)})
        if exodos.katastasi != "ok":
            break
        eisodos = exodos.dedomena
    ola_ok = len(apotelesmata) == len(stadia) and all(a["katastasi"] == "ok" for a in apotelesmata)
    return {
        "ergo": plaisio.ergo,
        "dokimi": plaisio.dokimi,
        "katastasi": "ok" if ola_ok else "apotyxia",
        "dimosieythike": ola_ok,
        "den_etrexan": onomata[len(apotelesmata) :],
        "stadia": apotelesmata,
        "xronos_s": round(sum(a["xronos_s"] for a in apotelesmata), 3),
    }


def _md(anafora: dict[str, Any]) -> str:
    simadi = {"ok": "✅", "apotyxia": "❌"}
    grammes = [
        f"# Ροή Κ-094 Φ1 — {anafora['ergo']}{' (δοκιμή)' if anafora['dokimi'] else ''}",
        "",
        f"**Αποτέλεσμα:** {simadi[anafora['katastasi']]} {anafora['katastasi']} · "
        f"**Δημοσιεύτηκε:** {'ναι' if anafora['dimosieythike'] else 'ΟΧΙ'} · **Χρόνος:** {anafora['xronos_s']} s",
        "",
        "| Στάδιο | Κατάσταση | Χρόνος (s) | Αρχεία | Μήνυμα |",
        "|---|---|---|---|---|",
    ]
    for a in anafora["stadia"]:
        grammes.append(
            f"| {a['stadio']} | {simadi[a['katastasi']]} {a['katastasi']} | {a['xronos_s']} | {len(a['arxeia'])} | "
            f"{a['minima'].replace('|', '/')} |"
        )
    grammes += [f"| {o} | — δεν έτρεξε | | | |" for o in anafora["den_etrexan"]]
    return "\n".join(grammes) + "\n"


def grapse_anafora(
    anafora: dict[str, Any], fakelos_logs: Path, xroniki_sfragida: str | None = None
) -> tuple[Path, Path]:
    """Γράφει roi_<έργο>_<χρόνος>.json + .md και επιστρέφει τις διαδρομές."""
    sfragida = xroniki_sfragida or datetime.now().strftime("%Y-%m-%d_%H%M%S")
    fakelos_logs.mkdir(parents=True, exist_ok=True)
    vasi = fakelos_logs / f"roi_{anafora['ergo']}_{sfragida}"
    p_json, p_md = vasi.with_suffix(".json"), vasi.with_suffix(".md")
    p_json.write_text(json.dumps(anafora, ensure_ascii=False, indent=2), encoding="utf-8")
    p_md.write_text(_md(anafora), encoding="utf-8")
    return p_json, p_md
