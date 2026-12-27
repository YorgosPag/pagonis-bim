"""Είδη, συσκευές, κουτιά στηλών και παροχές από τα μοντέλα Η/Μ του έργου, για την κάτοψη μελέτης (ADR-0016).

Μία πηγή: ό,τι έχει θέση στο μοντέλο των δικτύων δεν ξανατοποθετείται από τους κανόνες της επίπλωσης. Τα μοντέλα
έχουν το ίδιο σύστημα συντεταγμένων με το αρχιτεκτονικό (μέτρα κόσμου). Μόνο ανάγνωση.

- ``IfcSanitaryTerminal`` / ``IfcElectricAppliance``: έπιπλα της σελίδας, με όνομα από το ``PredefinedType``.
- ``IfcCovering`` ``CLADDING``: κουτιά στηλών και προτοίχια. Κλείνουν δάπεδο: κανένα είδος πάνω τους.
- ``IfcOutlet``: από το όνομά τους βρίσκεται ποια συσκευή της κουζίνας εξυπηρετούν.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel

from ..plegma import plegmata
from ..symfiliosi.geometria import apotyposa, kommatia
from .prothema import lexeis

KLASEIS_EIDON = ("IfcSanitaryTerminal", "IfcElectricAppliance")


@dataclass(frozen=True)
class Eidos:
    """Στοιχείο με σώμα στον χώρο: είδος υγιεινής, συσκευή, κουτί στήλης ή προτοίχιο."""

    n: str
    typos_ifc: str
    global_id: str
    arxeio: str
    q: Any  # κάτοψη, μέτρα κόσμου
    zmin: float
    zmax: float


@dataclass(frozen=True)
class Paroxi:
    """Παροχή συσκευής: ποιο κομμάτι κουζίνας εξυπηρετεί και πού βρίσκεται (μέτρα κόσμου)."""

    n: str
    x: float
    y: float
    z: float
    global_id: str
    arxeio: str


@dataclass
class Diktya:
    eidi: list[Eidos] = field(default_factory=list)
    kalymmata: list[Eidos] = field(default_factory=list)
    paroxes: list[Paroxi] = field(default_factory=list)
    piges: list[dict[str, str]] = field(default_factory=list)
    prosoxi: list[str] = field(default_factory=list)


def paroxi_apo_onoma(onoma: object, lexeis_paroxon: Mapping[str, Iterable[str]]) -> str | None:
    """Ποιο κομμάτι εξυπηρετεί η παροχή, από λέξεις του ονόματός της· με πολλά, το πρώτο των κανόνων."""
    keimeno = lexeis(onoma)
    return next((n for n, ls in lexeis_paroxon.items() if any(lx in keimeno for lx in ls)), None)


def diavase_diktya(arxeia: Iterable[Path], par: Mapping[str, Any], *, nimata: int | None = None) -> Diktya:
    """Διαβάζει τα μοντέλα Η/Μ. ``par``: η παράμετρος ``diktya`` του ``parametroi_meletis.json``."""
    ap = Diktya()
    for p in arxeia:
        f: Any = ifcopenshell.open(str(p))
        ap.piges.append({"arxeio": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
        eidi = [e for k in KLASEIS_EIDON for e in f.by_type(k)]
        kalymmata = [e for e in f.by_type("IfcCovering") if uel.get_predefined_type(e) in par["typoi_kalymmaton"]]
        prizes = [(n, e) for e in f.by_type("IfcOutlet") if (n := paroxi_apo_onoma(e.Name, par["paroxes"])) is not None]
        pl = plegmata(f, eidi + kalymmata + [e for _, e in prizes], nimata=nimata)
        for e in eidi:
            typos = str(uel.get_predefined_type(e) or "")
            if e.id() not in pl:
                continue
            if typos not in par["onomata_eidon"]:
                ap.prosoxi.append(
                    f"{p.name}: είδος {e.Name or e.GlobalId} χωρίς γνωστό PredefinedType ({typos or '—'})"
                )
                continue
            ap.eidi.append(_eidos(e, pl[e.id()], str(par["onomata_eidon"][typos]), typos, p.name))
        for e in kalymmata:
            if e.id() in pl:
                v = pl[e.id()][0]
                psilo = float(v[:, 2].max() - v[:, 2].min()) >= float(par["elaxisto_ypsos_koutiou_stilis_m"])
                onoma = str(par["onoma_koutiou_stilis" if psilo else "onoma_protoixiou"])
                ap.kalymmata.append(_eidos(e, pl[e.id()], onoma, "", p.name))
        for n, e in prizes:
            if e.id() in pl:
                v = pl[e.id()][0]
                x, y, z = ((float(a) + float(b)) / 2 for a, b in zip(v.min(axis=0), v.max(axis=0), strict=True))
                ap.paroxes.append(Paroxi(n, x, y, z, str(e.GlobalId), p.name))
    return ap


def _eidos(e: Any, plegma: Any, n: str, typos: str, arxeio: str) -> Eidos:
    q = max(kommatia(apotyposa(plegma)), key=lambda g: g.area)
    v = plegma[0]
    return Eidos(n, typos, str(e.GlobalId), arxeio, q, float(v[:, 2].min()), float(v[:, 2].max()))
