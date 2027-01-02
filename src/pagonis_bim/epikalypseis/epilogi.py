"""Ποια στοιχεία πιάνει μία επιλογή του αρχείου έργου της πύλης (ADR-0029)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import ifcopenshell.util.element as uel

MORFES = ("onoma", "makry_onoma", "layer", "yliko", "typos")


@dataclass(frozen=True)
class Epilogi:
    """Όσα κλειδιά δίνονται πρέπει να ισχύουν όλα."""

    klasi: tuple[str, ...] = ()
    global_id: tuple[str, ...] = ()
    onoma: re.Pattern[str] | None = None
    makry_onoma: re.Pattern[str] | None = None  # το LongName, που έχουν οι χώροι
    layer: re.Pattern[str] | None = None
    yliko: re.Pattern[str] | None = None
    typos: re.Pattern[str] | None = None  # το PredefinedType, του στοιχείου ή του τύπου του
    ola: bool = False
    idiotites: dict[tuple[str, str], re.Pattern[str]] = field(default_factory=dict)  # (Pset, ιδιότητα) → μοτίβο

    def pianei(self, e: Any, layers: list[str]) -> bool:
        return self.ola or (
            (not self.klasi or any(e.is_a(k) for k in self.klasi))
            and (not self.global_id or str(e.GlobalId) in self.global_id)
            and (self.onoma is None or self.onoma.search(str(e.Name or "")) is not None)
            and (
                self.makry_onoma is None or self.makry_onoma.search(str(getattr(e, "LongName", None) or "")) is not None
            )
            and (self.layer is None or any(self.layer.search(x) for x in layers))
            and (self.yliko is None or any(self.yliko.search(x) for x in ylika(e)))
            and (self.typos is None or self.typos.search(str(uel.get_predefined_type(e) or "")) is not None)
            and all(
                (t := uel.get_pset(e, *k)) is not None and m.search(str(t)) is not None
                for k, m in self.idiotites.items()
            )
        )


def ylika(e: Any) -> list[str]:
    return sorted(str(getattr(y, "Name", None) or "") for y in uel.get_materials(e))


def _lista(x: Any) -> tuple[str, ...]:
    return (x,) if isinstance(x, str) else tuple(str(y) for y in x)


def diavase_epilogi(x: Any) -> Epilogi:
    if x == "ola":
        return Epilogi(ola=True)
    kleidia = {"klasi", "global_id", "idiotites", *MORFES}
    if not isinstance(x, dict) or not x or set(x) - kleidia or not all(x.values()):
        raise ValueError(f"κάθε επιλογή θέλει «ola» ή κάποιο από τα {', '.join(sorted(kleidia))}")
    onoma, makry, layer, yliko, typos = (re.compile(x[k]) if k in x else None for k in MORFES)
    idiotites = {}
    for k, v in dict(x.get("idiotites", {})).items():
        pset, _, idiotita = str(k).partition(".")
        if not pset or not idiotita or not isinstance(v, str) or not v:
            raise ValueError("idiotites = {«Pset.Ιδιότητα»: μοτίβο}")
        idiotites[pset, idiotita] = re.compile(v)
    klasi, gids = _lista(x.get("klasi", ())), _lista(x.get("global_id", ()))
    return Epilogi(klasi, gids, onoma, makry, layer, yliko, typos, idiotites=idiotites)
