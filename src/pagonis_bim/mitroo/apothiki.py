"""Ανάγνωση / εγγραφή του φακέλου του μητρώου (`mitroo/` στη ρίζα του repository).

Αρχεία:
  K-nnn.json             ένας κανόνας (ονόματα αρχείων μόνο ASCII: λατινικό K· μέσα ο κωδικός με ελληνικό Κ)
  K-nnn.md               προαιρετικό: το σώμα της ενότητας του εγχειριδίου, αυτούσιο (αφήγηση, κατάσταση, πίνακες)
  _meta.json             _PERIGRAFH / _SXHMA / _KATASTASEIS / _METAVASI του `kanones_mitroo.json`
  _egxeiridio_arxi.md    η αρχή του εγχειριδίου, πριν από την §0
  _nk_plan.json          η σειρά του NK_PLAN: γραμμή κανόνα (από το K-nnn.json), ελεύθερη γραμμή ή σχόλιο
  _synexeia.json         η σειρά των «ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ» του ΣΥΝΕΧΕΙΑ: γραμμή κανόνα ή ελεύθερη γραμμή

Πεδία που αρχίζουν από «_» μέσα στο K-nnn.json ανήκουν στην παραγωγή (μορφή εγχειριδίου, γραμμή NK_PLAN, γραμμή
ΣΥΝΕΧΕΙΑ) και ΔΕΝ περνούν στο `kanones_mitroo.json`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

RIZA_REPO = Path(__file__).resolve().parents[3]
FAKELOS_PROEPILOGI = RIZA_REPO / "mitroo"
META = "_meta.json"
ARXI = "_egxeiridio_arxi.md"
NK_PLAN = "_nk_plan.json"
SYNEXEIA = "_synexeia.json"
RE_ARXEIO = re.compile(r"^K-(\d{3})\.json$")
RE_KWDIKOS = re.compile(r"^Κ-(\d{3})$")


@dataclass
class Kanonas:
    dedomena: dict[str, Any]
    soma: str | None = None  # K-nnn.md, αυτούσιο

    @property
    def kwdikos(self) -> str:
        return str(self.dedomena["kwdikos"])

    @property
    def arithmos(self) -> int:
        return arithmos(self.kwdikos)


@dataclass
class Mitroo:
    meta: dict[str, Any]
    arxi: str
    kanones: dict[str, Kanonas] = field(default_factory=dict)  # κωδικός → κανόνας, με αύξουσα σειρά
    nk_plan: list[dict[str, Any]] = field(default_factory=list)
    synexeia: list[dict[str, Any]] = field(default_factory=list)

    def taxinomisi(self) -> None:
        self.kanones = dict(sorted(self.kanones.items(), key=lambda kv: arithmos(kv[0])))


def arithmos(kwdikos: str) -> int:
    m = RE_KWDIKOS.match(kwdikos)
    if not m:
        raise ValueError(f"άκυρος κωδικός κανόνα «{kwdikos}» (μορφή Κ-nnn, ελληνικό Κ)")
    return int(m.group(1))


def onoma_arxeiou(kwdikos: str) -> str:
    return f"K-{arithmos(kwdikos):03d}"


def json_keimeno(dedomena: object) -> str:
    """Ίδια μορφή με τα αρχεία του `_CLAUDE\\scripts` (εσοχή 1, UTF-8 χωρίς διαφυγές, νέα γραμμή στο τέλος)."""
    return json.dumps(dedomena, ensure_ascii=False, indent=1) + "\n"


def _diavase_json(diadromi: Path) -> Any:
    try:
        return json.loads(diadromi.read_bytes().decode("utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"{diadromi.name}: άκυρο JSON — {e}") from e


def diavase(fakelos: Path = FAKELOS_PROEPILOGI) -> Mitroo:
    fakelos = Path(fakelos)
    m = Mitroo(
        meta=_diavase_json(fakelos / META),
        arxi=(fakelos / ARXI).read_bytes().decode("utf-8"),
        nk_plan=_diavase_json(fakelos / NK_PLAN),
        synexeia=_diavase_json(fakelos / SYNEXEIA),
    )
    for diadromi in sorted(fakelos.glob("K-*.json")):
        if not RE_ARXEIO.match(diadromi.name):
            raise ValueError(f"{diadromi.name}: όνομα αρχείου εκτός μορφής K-nnn.json")
        dedomena = _diavase_json(diadromi)
        md = diadromi.with_suffix(".md")
        k = Kanonas(dedomena, md.read_bytes().decode("utf-8") if md.is_file() else None)
        if onoma_arxeiou(k.kwdikos) != diadromi.stem:
            raise ValueError(f"{diadromi.name}: ο κωδικός μέσα είναι {k.kwdikos}")
        m.kanones[k.kwdikos] = k
    m.taxinomisi()
    return m


def _grapse(diadromi: Path, keimeno: str) -> Path:
    diadromi.write_bytes(keimeno.encode("utf-8"))  # bytes: καμία μετατροπή αλλαγής γραμμής στα Windows
    return diadromi


def grapse_kanona(k: Kanonas, fakelos: Path) -> list[Path]:
    fakelos = Path(fakelos)
    fakelos.mkdir(parents=True, exist_ok=True)
    vasi = fakelos / onoma_arxeiou(k.kwdikos)
    grammena = [_grapse(vasi.with_suffix(".json"), json_keimeno(k.dedomena))]
    if k.soma is not None:
        grammena.append(_grapse(vasi.with_suffix(".md"), k.soma))
    return grammena


def grapse(m: Mitroo, fakelos: Path = FAKELOS_PROEPILOGI) -> list[Path]:
    fakelos = Path(fakelos)
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena = [
        _grapse(fakelos / META, json_keimeno(m.meta)),
        _grapse(fakelos / ARXI, m.arxi),
        _grapse(fakelos / NK_PLAN, json_keimeno(m.nk_plan)),
        _grapse(fakelos / SYNEXEIA, json_keimeno(m.synexeia)),
    ]
    for k in m.kanones.values():
        grammena += grapse_kanona(k, fakelos)
    return grammena
