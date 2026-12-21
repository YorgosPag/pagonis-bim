"""ΠΗΓ-01: τεκμηρίωση κάθε επίσημου εγγράφου που κατεβάζουμε (αντίγραφο, sha256, Wayback, πράξη ισχύος).

Είδος εγγραφής: `kanonistiko` (βάση κανόνα) ή `pliroforiako` (οδηγός κλάδου, ποτέ βάση κανόνα· Κ-092 σημ. 9).
"""

from .eggrafi import (
    EGKEKRIMENES_PIGES,
    EGKEKRIMENOI_FOREIS,
    ETHNIKO_TYPOGRAFEIO,
    KANONISTIKO,
    PLIROFORIAKO,
    PLIROFORIAKOI_EKDOTES,
    arxeio,
    eidos,
    elegxos_akeraiotitas,
    elegxos_antigrafou,
    elegxos_url,
    elegxos_vasis_kanonon,
    epikyrosi,
    epitreptoi_keimenou,
    grapse,
    json_bytes,
    pliroforiakoi_kwdikoi,
    sha256,
    sxhma,
    utc,
)

__all__ = [
    "EGKEKRIMENES_PIGES",
    "EGKEKRIMENOI_FOREIS",
    "ETHNIKO_TYPOGRAFEIO",
    "KANONISTIKO",
    "PLIROFORIAKO",
    "PLIROFORIAKOI_EKDOTES",
    "arxeio",
    "eidos",
    "elegxos_akeraiotitas",
    "elegxos_antigrafou",
    "elegxos_url",
    "elegxos_vasis_kanonon",
    "epikyrosi",
    "epitreptoi_keimenou",
    "grapse",
    "json_bytes",
    "pliroforiakoi_kwdikoi",
    "sha256",
    "sxhma",
    "utc",
]
