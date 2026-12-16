"""Φόρτωση των τριών πηγών κανόνων από ΑΝΤΙΓΡΑΦΟ (vendor/c4d_snapshot), ποτέ από το `_CLAUDE` επί τόπου.

- `kanones_mitroo.json`      — μητρώο Κ-xxx (εγχ. §78)
- `kanones_parametroi.json`  — παράμετροι, ένα κλειδί ανά κανόνα
- `neo_ktirio.py`            — NK_PLAN, NK_SETTINGS (και μέσα του KANONES_ERGOU), με στατική ανάγνωση

Τα JSON διαβάζονται με ανίχνευση ΔΙΠΛΩΝ κλειδιών: το `json.load` κρατά σιωπηλά το τελευταίο.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .py2_statiki import anatheseis

ARXEIA = ("kanones_mitroo.json", "kanones_parametroi.json", "neo_ktirio.py")
ONOMATA_PY = frozenset({"NK_PLAN", "NK_SETTINGS", "KANONES_ERGOU"})


@dataclass
class Pigi:
    mitroo: dict[str, Any]
    parametroi: dict[str, Any]
    nk_plan: list[tuple[Any, ...]]
    nk_settings: dict[str, Any]
    kanones_ergou: dict[str, Any]
    md5: dict[str, str]
    # «αρχείο: «κλειδί»» — κλειδί δύο φορές στο ίδιο αντικείμενο JSON
    diples_kleidia: list[str] = field(default_factory=list)
    diples_anatheseis: list[str] = field(default_factory=list)  # «ΟΝΟΜΑ: γραμμές …»


def _json_me_diples(diadromi: Path, diples: list[str]) -> Any:
    def zeygi(zeygi_kv: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in zeygi_kv:
            if k in d:
                diples.append(f"{diadromi.name}: «{k}»")
            d[k] = v
        return d

    try:
        return json.loads(diadromi.read_text(encoding="utf-8"), object_pairs_hook=zeygi)
    except json.JSONDecodeError as e:  # με το όνομα του αρχείου: δύο JSON διαβάζονται στη σειρά
        raise ValueError(f"{diadromi.name}: άκυρο JSON — {e}") from e


def md5_arxeiou(diadromi: Path) -> str:
    return hashlib.md5(Path(diadromi).read_bytes()).hexdigest()


def fortose(fakelos: Path) -> Pigi:
    fakelos = Path(fakelos)
    leipoun = [a for a in ARXEIA if not (fakelos / a).is_file()]
    if leipoun:
        raise FileNotFoundError(f"λείπουν από το {fakelos}: {', '.join(leipoun)}")
    diples: list[str] = []
    mitroo = _json_me_diples(fakelos / "kanones_mitroo.json", diples)
    parametroi = _json_me_diples(fakelos / "kanones_parametroi.json", diples)
    py = (fakelos / "neo_ktirio.py").read_bytes().decode("ascii")  # το αρχείο του C4D είναι μόνο ASCII
    ola = anatheseis(py, ONOMATA_PY)
    ana_onoma: dict[str, list[int]] = {}
    for a in ola:
        ana_onoma.setdefault(a.onoma, []).append(a.grammi)
    timi = {a.onoma: a.timi for a in ola}  # σε διπλή ανάθεση ισχύει η τελευταία (όπως στην εκτέλεση)
    nk_settings = timi.get("NK_SETTINGS", {})
    kanones_ergou = timi.get("KANONES_ERGOU") or nk_settings.get("KANONES_ERGOU", {})
    return Pigi(
        mitroo=mitroo,
        parametroi=parametroi,
        nk_plan=[tuple(x) for x in timi.get("NK_PLAN", [])],
        nk_settings=nk_settings,
        kanones_ergou=kanones_ergou,
        md5={a: md5_arxeiou(fakelos / a) for a in ARXEIA},
        diples_kleidia=diples,
        diples_anatheseis=[f"{o}: γραμμές {', '.join(map(str, g))}" for o, g in ana_onoma.items() if len(g) > 1],
    )
