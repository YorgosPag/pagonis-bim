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


def typos_eidous(n: object, typos_ifc: str, genika: Mapping[str, Any]) -> str:
    """Το ``PredefinedType``· αν λείπει, το είδος υγιεινής που λέει η ΠΡΩΤΗ λέξη του ονόματος.

    ``ΝΙΠΤΗΡΑΣ_50`` → ``WASHHANDBASIN``. ``ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60`` και ``ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ`` είναι έπιπλα και μένουν ως έχουν.
    Το ίδιο το ``ΝΕΡΟΧΥΤΟΥ ΝΤΟΥΛΑΠΙ``: έχει λέξη επίπλου (``genika.lexeis_epiplou``, ολόκληρες λέξεις, ώστε
    ``ΝΙΠΤΗΡΑΣ ΠΑΓΚΟΥ`` να μένει νιπτήρας).
    """
    if typos_ifc not in ("", "NOTDEFINED", "USERDEFINED"):
        return typos_ifc
    prwti, *alles = lexeis(n).split("_")
    if not set(genika["lexeis_epiplou"]["timi"]).isdisjoint(alles):
        return typos_ifc
    grammi = pinakas.vres(prwti)
    return grammi.typos if grammi is not None and grammi.typos in EIDH_YGIEINHS else typos_ifc


def enthetos(eidos: Kouti, epiplo: Kouti, genika: Mapping[str, Any], ana_cm: float) -> bool:
    """Νιπτήρας ή νεροχύτης χωνεμένος σε έπιπλο: μέσα στην κάτοψή του, με τον φορέα να φτάνει ως τη βάση του.

    Κοινό για τις ζώνες χρήσης, τον έλεγχο 2 και τα μέτωπα. ``genika``: το ``genika`` των κανόνων
    (``enthetoi_typoi_ifc``, ``enthetos_perithoria_cm``, ``anoxi_epikalypsis_cm2``). Το ``ypsos`` δέχεται είδος κάτω από
    την πλάκα του πάγκου (υποκαθήμενο), το ``proexoxi`` είδος που βγαίνει λίγο έξω από το έπιπλο. Χαλί ή βάθρο κάτω
    από κρεμαστό νιπτήρα δεν φτάνει ως τη βάση του, άρα δεν τον φέρει.
    """
    perithoria = genika["enthetos_perithoria_cm"]["timi"]
    ypsos = float(perithoria["ypsos"])
    if eidos.typos_ifc not in genika["enthetoi_typoi_ifc"]["timi"] or epiplo.typos_ifc in EIDH_YGIEINHS:
        return False
    if eidos.y0 < epiplo.y0 or eidos.y0 > epiplo.y1 + ypsos or eidos.y1 < epiplo.y1 - ypsos:
        return False
    foreas = epiplo.g.buffer(float(perithoria["proexoxi"]) * ana_cm, join_style="mitre")
    return bool(eidos.g.difference(foreas).area <= float(genika["anoxi_epikalypsis_cm2"]["timi"]) * ana_cm * ana_cm)


def kouti(e: Mapping[str, Any], g: BaseGeometry, genika: Mapping[str, Any]) -> Kouti:
    """Το ``Kouti`` ενός επίπλου της σελίδας με κάτοψη ``g``."""
    y0, y1 = float(e.get("y0", 0)), float(e.get("y1", 1e9))
    return Kouti(g, y0, y1, typos_eidous(e["n"], str(e.get("typos_ifc") or ""), genika))


def exei_pagko(
    epipla: Iterable[tuple[Mapping[str, Any], BaseGeometry | None]], kan: Mapping[str, Any], ana_cm: float
) -> bool:
    """Έχει ο χώρος πάγκο κουζίνας από το μοντέλο; Κομμάτι ``ΚΟΥΖ`` ή έπιπλο, με όποιο όνομα, που φέρει νεροχύτη."""
    ola = list(epipla)
    if any(oikogeneia_epiplou(e, kan) == "ΚΟΥΖ" for e, _ in ola):
        return True
    koutia = [kouti(e, g, kan["genika"]) for e, g in ola if g is not None]
    neroxytes = [k for k in koutia if k.typos_ifc == "SINK"]
    return any(enthetos(a, b, kan["genika"], ana_cm) for a in neroxytes for b in koutia if a is not b)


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
