"""Τιμές του ΤΟΤΕΕ 2412/86 (όμβρια) με παραπομπή § και σελίδας, από το ``totee_2412_86.json``.

Μόνο ανάγνωση δεδομένων και απλοί τύποι· κανένας έλεγχος δεν συνδέεται ακόμη (ο πίνακας 19 μένει έξω ως τη
δεύτερη ανάγνωση σε μεγέθυνση). Καμία τιμή από μνήμη: κάθε εγγραφή έχει πεδίο ``pigi``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_PIN = Path(__file__).parent / "totee_2412_86.json"


def totee() -> dict[str, Any]:
    d: dict[str, Any] = json.loads(_PIN.read_text(encoding="utf-8"))
    return d


def psi(eidos: str) -> float:
    """Συντελεστής απορροής ψ (πίνακας 20)· ``KeyError`` αν το είδος δεν υπάρχει στον πίνακα."""
    return float(totee()["psi"]["timi"][eidos])


def vrochoptosi_l_s_ha(r: float | None = None) -> float:
    """Η βροχόπτωση σχεδιασμού: όχι κάτω από 300 l/s·ha (§6.2.8.1)· χωρίς όρισμα επιστρέφει το ελάχιστο."""
    elax = float(totee()["elaxisti_vrochoptosi_l_s_ha"]["timi"])
    if r is None:
        return elax
    if r < elax:
        raise ValueError(f"r = {r} l/s·ha κάτω από το ελάχιστο {elax} (ΤΟΤΕΕ 2412/86 §6.2.8.1)")
    return float(r)


def qr_l_s(psi_timi: float, f_m2: float, r_l_s_ha: float | None = None) -> float:
    """Qr = ψ·F·r/10000 (l/s) — ΤΟΤΕΕ 2412/86 §6.2.8.4."""
    if f_m2 < 0 or not 0 < psi_timi <= 1:
        raise ValueError("F ≥ 0 και 0 < ψ ≤ 1")
    return psi_timi * f_m2 * vrochoptosi_l_s_ha(r_l_s_ha) / 10000.0


def elaxisti_klisi_pct(dn_mm: int) -> float:
    """Ελάχιστη κλίση όμβριου μέσα σε κτίριο (πίνακας 6)· ``KeyError`` για DN έξω από 100/125/150."""
    return float(totee()["elaxisti_klisi_ombrion_mesa_kt"]["timi"][str(dn_mm)])


def elaxisti_ed_mm(qr: float, klisi: str) -> int:
    """Η μικρότερη ΕΔ του πίνακα 19 που αντέχει την Qr (l/s) για κλίση ``"1:50"``, ``"1:66.7"`` ή ``"1:100"``.

    ``ValueError`` όταν η Qr ξεπερνά τη μεγαλύτερη ΕΔ του πίνακα (300).
    """
    for ed, epitrepti in totee()["pinakas_19"]["timi"][klisi].items():
        if qr <= float(epitrepti) + 1e-9:
            return int(ed)
    raise ValueError(f"Qr = {qr} l/s ξεπερνά τον πίνακα 19 (ΤΟΤΕΕ 2412/86, σελ. 97)")
