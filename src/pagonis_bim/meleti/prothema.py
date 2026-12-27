"""Ο τύπος και η οικογένεια ενός επίπλου από το όνομά του (Kwdikos του IFC), κοινά για παραγωγή και ελέγχους (#448)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from typing import Any, NamedTuple

from shapely.geometry.base import BaseGeometry

from ..epipla import pinakas
from . import kanones as kn

# IFC 4.3 IfcSanitaryTerminalTypeEnum
EIDH_YGIEINHS = frozenset(
    ("BATH", "BIDET", "CISTERN", "SANITARYFOUNTAIN", "SHOWER", "SINK", "TOILETPAN", "URINAL", "WASHHANDBASIN", "WCSEAT")
)


class Kouti(NamedTuple):
    """Έπιπλο ή είδος υγιεινής: κάτοψη, ύψη, ``PredefinedType`` του IFC."""

    g: BaseGeometry
    y0: float
    y1: float
    typos_ifc: str


def enthetos(eidos: Kouti, epiplo: Kouti, typoi: Iterable[str], anoxi: float) -> bool:
    """Νιπτήρας ή νεροχύτης χωνεμένος σε έπιπλο: μέσα στην κάτοψή του (εμβαδόν έξω ως ``anoxi``), ως την πάνω πλευρά.

    Κοινό για τις ζώνες χρήσης και τον έλεγχο 2. ``typoi``: ``genika.enthetoi_typoi_ifc`` των κανόνων.
    """
    return (
        eidos.typos_ifc in typoi
        and epiplo.typos_ifc not in EIDH_YGIEINHS
        and eidos.g.difference(epiplo.g).area <= anoxi
        and eidos.y0 >= epiplo.y0
        and eidos.y1 >= epiplo.y1
    )


def typos_onomatos(n: str, onomata: Iterable[str]) -> str | None:
    """Το μακρύτερο όνομα τύπου που είναι ολόκληρο το ``n`` ή πρόθεμά του ως το ``_``.

    ``ΨΥΓΕΙΟ_60x65`` → ``ΨΥΓΕΙΟ``· ``ΨΥΓΕΙΟΘΗΚΗ_X`` όχι ``ΨΥΓΕΙΟ``· ``ΚΑΝΑΠΕΣ_210`` όχι ``ΚΑΝΑΠΕΣ_2``
    (η λέξη πρέπει να τελειώνει εκεί που τελειώνει το όνομα του τύπου).
    """
    return max((o for o in onomata if n == o or n.startswith(o + "_")), key=len, default=None)


def lexeis(n: object) -> str:
    """Κεφαλαία χωρίς τόνους, λέξεις με ``_`` ανάμεσα: ``Κρεβάτι διπλό`` → ``ΚΡΕΒΑΤΙ_ΔΙΠΛΟ``."""
    xoris = "".join(c for c in unicodedata.normalize("NFD", str(n)) if not unicodedata.combining(c))
    return "_".join(re.findall(r"[^\W_]+", xoris.upper()))


def gnosti_oikogeneia(n: object, kan: Mapping[str, Any], typos_ifc: str = "") -> str | None:
    """Η οικογένεια ενός επίπλου όπως την ξέρουν οι κανόνες, ή ``None``.

    Με σειρά: το όνομα (``topothetisi.isodynama_epiplwn``: ολόκληρες λέξεις, η μακρύτερη· αλλιώς η πρώτη λέξη, αν τη
    γράφει τύπος των κανόνων), το ``PredefinedType`` του IFC, ο πίνακας ονομάτων της εντολής ``epipla``
    (``topothetisi.oikogeneia_apo_typo_ifc``).
    """
    k = dict(kan)
    isodynama: Mapping[str, str] = kn.timi(k, "topothetisi", "isodynama_epiplwn")
    apo_typo: Mapping[str, str] = kn.timi(k, "topothetisi", "oikogeneia_apo_typo_ifc")
    onoma = lexeis(n)
    if (o := typos_onomatos(onoma, isodynama)) is not None:
        return isodynama[o]
    prwti = onoma.split("_")[0]
    onomata = [str(e["n"]) for t in kan.get("typoi", {}).values() for kl in ("epipla", "stasi") for e in t.get(kl, [])]
    if prwti in {t.split("_")[0] for t in onomata if typos_onomatos(t, isodynama) is None}:
        return prwti
    if typos_ifc in apo_typo:
        return apo_typo[typos_ifc]
    grammi = pinakas.vres(str(n))
    return apo_typo.get(grammi.object_type or grammi.typos) if grammi is not None else None


def oikogeneia(n: object, kan: Mapping[str, Any], typos_ifc: str = "") -> str:
    """Η οικογένεια ενός επίπλου· άγνωστη στους κανόνες → η πρώτη λέξη του ονόματός του."""
    return gnosti_oikogeneia(n, kan, typos_ifc) or lexeis(n).split("_")[0]


def oikogeneia_epiplou(e: Mapping[str, Any], kan: Mapping[str, Any]) -> str:
    """Η οικογένεια ενός επίπλου της σελίδας (``n`` και, από το IFC, ``typos_ifc``)."""
    return oikogeneia(e["n"], kan, str(e.get("typos_ifc") or ""))


def oikogeneia_syskeyis(n: object, kan: Mapping[str, Any], typos_ifc: str = "") -> str:
    """Η συσκευή πίσω από το όνομα, όπου κι αν είναι γραμμένη: ``ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ_60`` (κομμάτι του πάγκου) και
    ``ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ_60x60`` (συσκευή των Η/Μ) είναι το ίδιο πράγμα."""
    return oikogeneia(lexeis(n).removeprefix("ΚΟΥΖ_"), kan, typos_ifc)
