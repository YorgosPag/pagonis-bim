"""ΘΡΑΥ-01 (#189): λίστα θραυσμάτων (όγκος < 0,005 m³ ή μεγαλύτερη διάσταση < 0,15 m) και
μικρών κομματιών (εμβαδό κάτοψης < 0,05 m²). Το IFC δεν αλλάζει· γράφεται μόνο αναφορά."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import numpy as np

ARXEIO = "thrausmata.json"
OGKOS_THRAVSMATOS_M3 = 0.005
DIASTASI_THRAVSMATOS_M = 0.15
EMVADO_KOMMATIOU_M2 = 0.05
_APAGOREYMENOS = "public"


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


def _metra(verts: Any, faces: Any) -> tuple[float, float, float]:
    """(όγκος m³ από κλειστό πλέγμα, μεγαλύτερη διάσταση bb m, εμβαδό κάτοψης bb m²)."""
    v = np.asarray(verts, dtype=np.float64).reshape(-1, 3)
    t = v[np.asarray(faces, dtype=np.int64).reshape(-1, 3)]
    ogkos = abs(float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum()) / 6.0)
    d = v.max(axis=0) - v.min(axis=0)
    return ogkos, float(d.max()), float(d[0] * d[1])


def exagogi(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    r = ifcopenshell.geom.settings()
    r.set("use-world-coords", True)
    evrimata: list[dict[str, Any]] = []
    elegxthikan = 0
    it = ifcopenshell.geom.iterator(r, f, 1)
    if it.initialize():
        while True:
            forma = it.get()
            el: Any = f.by_id(forma.id)
            if getattr(el, "GlobalId", None) and len(forma.geometry.faces):
                elegxthikan += 1
                ogkos, megisti, kato = _metra(forma.geometry.verts, forma.geometry.faces)
                kodikoi = []
                if ogkos < OGKOS_THRAVSMATOS_M3 or megisti < DIASTASI_THRAVSMATOS_M:
                    kodikoi.append("THRAY-THRAVSMA")
                if kato < EMVADO_KOMMATIOU_M2:
                    kodikoi.append("THRAY-MIKRO-KOMMATI")
                for k in kodikoi:
                    evrimata.append(
                        {
                            "kodikos": k,
                            "global_id": str(el.GlobalId),
                            "klasi": el.is_a(),
                            "onoma": str(el.Name) if el.Name else None,
                            "ogkos_m3": round(ogkos, 6),
                            "megisti_diastasi_m": round(megisti, 4),
                            "emvado_kato_bb_m2": round(kato, 4),
                        }
                    )
            if not it.next():
                break
    evrimata.sort(key=lambda e: (e["kodikos"], e["klasi"], e["global_id"]))
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": 1,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "sha256": hashlib.sha256(ifc.read_bytes()).hexdigest(),
            "anatheorisi": anatheorisi,
        },
        "oria": {
            "ogkos_m3": OGKOS_THRAVSMATOS_M3,
            "diastasi_m": DIASTASI_THRAVSMATOS_M,
            "emvado_m2": EMVADO_KOMMATIOU_M2,
        },
        "synopsi": {
            "elegxthikan": elegxthikan,
            "ana_kodiko": {
                k: sum(1 for e in evrimata if e["kodikos"] == k) for k in ("THRAY-THRAVSMA", "THRAY-MIKRO-KOMMATI")
            },
        },
        "evrimata": evrimata,
    }
    return Apotelesma(
        dedomena, json.dumps(dedomena, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8") + b"\n"
    )


def grapse(a: Apotelesma, fakelos: Path) -> Path:
    fakelos = Path(fakelos)
    if _APAGOREYMENOS in (p.lower() for p in fakelos.resolve().parts):
        raise ValueError("η έξοδος δεν γράφεται κάτω από «public»")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(a.periexomeno)
    return p
