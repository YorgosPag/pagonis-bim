"""GLB-ΚΛΑΣΗ-03 (#581): κύριο IFC και συνοδά IFC ως ένα σύνολο, όπως τα συνδεδεμένα μοντέλα (Revit, Navisworks).

Κάθε ειδικότητα μένει στο δικό της αρχείο (ISO 19650: ομοσπονδία μοντέλων). Ένα στοιχείο ανήκει σε ένα μόνο αρχείο:
ίδιο GlobalId στοιχείου σε δύο αρχεία = ValueError, πριν γραφτεί οτιδήποτε. Η χωρική δομή (έργο, οικόπεδο, κτίριο,
όροφος, χώρος) επιτρέπεται να είναι κοινή, γιατί κάθε αρχείο την επαναλαμβάνει· ισχύει εκείνη του πρώτου αρχείου.
Αρχείο που δεν διαβάζεται, ή κομμένο αρχείο STEP (ISO 10303-21), σταματά την εντολή με το όνομά του (#585).
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell

XORIKA = ("IfcSpatialElement", "IfcSpatialStructureElement", "IfcContext")
_DEIGMATA = 3  # πόσα διπλά GlobalId γράφει το μήνυμα
_ARXI, _TELOS = b"ISO-10303-21", b"END-ISO-10303-21;"  # πρώτη και τελευταία γραμμή του STEP
_AKRO = 256  # bytes σε κάθε άκρη του αρχείου όπου ψάχνονται (χωράει BOM στην αρχή, κενές γραμμές στο τέλος)


def xoriko(e: Any) -> bool:
    """Στοιχείο της χωρικής δομής (όροφος, κτίριο, χώρος, …)."""
    return any(e.is_a(k) for k in XORIKA)


@dataclass(frozen=True)
class ArxeioIfc:
    """Ένα ανοιγμένο IFC με το αποτύπωμά του."""

    diadromi: Path
    sha256: str
    model: Any

    @property
    def proelefsi(self) -> dict[str, str]:
        return {"arxeio": self.diadromi.name, "sha256": self.sha256}


class Montela:
    """Το κύριο IFC (πρώτο) και τα συνοδά του. Αναζήτηση με GlobalId σε όλα, με τη σειρά τους."""

    def __init__(self, arxeia: Sequence[ArxeioIfc]) -> None:
        self.arxeia = tuple(arxeia)
        _elegxos_diplon(self.arxeia)

    @property
    def kyrio(self) -> ArxeioIfc:
        return self.arxeia[0]

    @property
    def synoda(self) -> list[dict[str, str]]:
        """`{arxeio, sha256}` κάθε συνοδού, με τη σειρά που δόθηκαν."""
        return [a.proelefsi for a in self.arxeia[1:]]

    def by_guid(self, gid: str) -> Any:
        """Το στοιχείο με αυτό το GlobalId από το πρώτο αρχείο που το έχει· None αν δεν υπάρχει πουθενά."""
        for a in self.arxeia:
            try:
                return a.model.by_guid(gid)
            except RuntimeError:
                continue
        return None


def anoikse(ifc: Path, synoda: Sequence[Path] = ()) -> Montela:
    """Ανοίγει το κύριο IFC και τα συνοδά. ValueError αν ένα αρχείο δόθηκε δύο φορές, είναι κομμένο ή δεν διαβάζεται,
    ή αν υπάρχει διπλό GlobalId."""
    diadromes = [Path(ifc), *(Path(s) for s in synoda)]
    idi: set[Path] = set()
    for p in diadromes:
        if p.resolve() in idi:
            raise ValueError(f"το ίδιο IFC δόθηκε δύο φορές: {p}")
        idi.add(p.resolve())
    # πρώτα η ανάγνωση των bytes: αρχείο που λείπει δίνει OSError με τη διαδρομή του
    shas = [_apotypoma(p) for p in diadromes]
    return Montela([ArxeioIfc(p, h, _diavase(p)) for p, h in zip(diadromes, shas, strict=True)])


def _apotypoma(p: Path) -> str:
    """sha256 του αρχείου· ValueError αν είναι κομμένο STEP, που το ifcopenshell το ανοίγει με όσα στοιχεία πρόλαβε."""
    data = p.read_bytes()
    if _ARXI in data[:_AKRO] and not data[-_AKRO:].rstrip().endswith(_TELOS):
        raise ValueError(f"το IFC είναι κομμένο, δεν τελειώνει σε {_TELOS.decode()}: {p}")
    return hashlib.sha256(data).hexdigest()


def _diavase(p: Path) -> Any:
    try:
        return ifcopenshell.open(str(p))
    except (OSError, RuntimeError, ifcopenshell.Error) as e:  # άδειο, όχι STEP, άγνωστο σχήμα
        raise ValueError(f"το IFC δεν διαβάζεται: {p} ({e})") from e


def _elegxos_diplon(arxeia: Sequence[ArxeioIfc]) -> None:
    if len(arxeia) < 2:
        return
    proto: dict[str, tuple[ArxeioIfc, bool]] = {}
    dipla: list[tuple[str, Any, ArxeioIfc, ArxeioIfc]] = []
    for a in arxeia:
        for e in a.model.by_type("IfcProduct"):
            x = xoriko(e)
            allo = proto.setdefault(e.GlobalId, (a, x))
            if allo[0] is not a and not (x and allo[1]):
                dipla.append((e.GlobalId, e, allo[0], a))
    if not dipla:
        return
    onomata = [a.diadromi.name for a in arxeia]

    def onoma(a: ArxeioIfc) -> str:
        return a.diadromi.name if onomata.count(a.diadromi.name) == 1 else str(a.diadromi)

    deigmata = " · ".join(
        f"{gid} ({e.is_a()} «{e.Name or ''}») στα {onoma(a)} και {onoma(b)}" for gid, e, a, b in dipla[:_DEIGMATA]
    )
    ypoloipa = f" · και άλλα {len(dipla) - _DEIGMATA}" if len(dipla) > _DEIGMATA else ""
    raise ValueError(f"διπλό GlobalId ανάμεσα στα IFC, κάθε στοιχείο ανήκει σε ένα αρχείο: {deigmata}{ypoloipa}")
