"""Κοινά των εντολών `*-arthrosi` (`rola-arthrosi`, `fylla-arthrosi`): έξοδος, αναφορά, ρυθμίσεις, Pset.

Ένα σημείο για ό,τι ήταν διπλό (#431): ο έλεγχος της εξόδου (ποτέ η είσοδος, ποτέ κάτω από `public`, άρνηση αν
υπάρχει ήδη, εκτός με `antikatastasi`), το όνομα της αναφοράς, η φόρτωση των ρυθμίσεων (προεπιλογές ← JSON ← CLI)
και η εγγραφή του `PAGONIS_Arthrosi` με ντετερμινιστικά GlobalId.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterable
from dataclasses import fields
from pathlib import Path
from typing import Any

from .glb_arthroseis.arthroseis import PSET
from .ifc_koina import guid_apo

APAGOREYMENOS_FAKELOS = "public"


def arxeio_anaforas(exodos: Path, epithema: str) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: `<όνομα>.<epithema>.json`."""
    return exodos.with_name(f"{exodos.name}.{epithema}.json")


def elegxos_exodou(eisodos: Path, exodos: Path, anafora: Path, antikatastasi: bool) -> None:
    """Η έξοδος είναι νέο αρχείο, εκτός `public`· δεν σβήνει υπάρχουσα έξοδο ή αναφορά χωρίς `antikatastasi`."""
    pliris = exodos.resolve()
    if any(meros.lower() == APAGOREYMENOS_FAKELOS for meros in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{APAGOREYMENOS_FAKELOS}»: {pliris}")
    if eisodos.resolve() == pliris or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    if not antikatastasi:
        for p in (exodos, anafora):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


def dedomena_rythmiseon(
    p: Path | None, klasi: type[Any], allages: dict[str, Any], *, epipleon: Iterable[str] = ()
) -> dict[str, Any]:
    """Προεπιλογές ← αρχείο ρυθμίσεων (JSON, προαιρετικό) ← ορίσματα CLI (όσα δεν είναι None).

    Άγνωστο κλειδί στο JSON ⇒ ValueError· `epipleon` = κλειδιά που γίνονται δεκτά χωρίς να είναι πεδία."""
    d: dict[str, Any] = {}
    if p is not None:
        d = dict(json.loads(Path(p).read_text(encoding="utf-8")))
        agnosta = set(d) - {f.name for f in fields(klasi)} - set(epipleon)
        if agnosta:
            raise ValueError(f"άγνωστα κλειδιά στις ρυθμίσεις: {sorted(agnosta)}")
    d.update({k: v for k, v in allages.items() if v is not None})
    return d


def mia(f: Any, onoma: str, v: Any, tp: str) -> Any:
    """IfcPropertySingleValue."""
    return f.create_entity("IfcPropertySingleValue", Name=onoma, NominalValue=f.create_entity(tp, v))


def grapse_arthrosi(f: Any, ns: uuid.UUID, stoixeio: Any, idiotites: list[Any]) -> Any:
    """`PAGONIS_Arthrosi` με τις `idiotites` στο `stoixeio`· GlobalId από (ns, GlobalId στοιχείου): ίδια είσοδος →
    ίδιο αποτέλεσμα. Επιστρέφει το IfcPropertySet."""
    pset = f.create_entity(
        "IfcPropertySet", GlobalId=guid_apo(ns, stoixeio.GlobalId, "pset"), Name=PSET, HasProperties=idiotites
    )
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=guid_apo(ns, stoixeio.GlobalId, "rel"),
        RelatedObjects=[stoixeio],
        RelatingPropertyDefinition=pset,
    )
    return pset
