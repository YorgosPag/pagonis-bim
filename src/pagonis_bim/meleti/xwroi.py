"""Οι χώροι μιας σελίδας μελέτης και η αντιστοίχιση «στοιχείο → κωδικός χώρου» (#441, #444).

Τα στοιχεία της σελίδας (έπιπλα, ζώνες) γράφουν στο ``xwros`` είτε τον κωδικό (``id``) του χώρου είτε το όνομά
του (``name``). Δύο χώροι μπορεί να έχουν το ίδιο όνομα (π.χ. δύο «ΔΩΜΑΤΙΟ» ή «WC» από το IFC): τότε το στοιχείο
πάει στον χώρο που το καλύπτει περισσότερο (και, χωρίς επικάλυψη, στον πιο κοντινό). Όλα τα modules της μελέτης
(έλεγχοι, σύμβολα, μέτωπα, αναπτύγματα) χρησιμοποιούν αυτή την αντιστοίχιση· η μορφή της σελίδας δεν αλλάζει
(``xwros`` = όνομα στην έξοδο).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry


def polygono(p: Any) -> Polygon | None:
    """Πολύγωνο (καθαρισμένο με ``buffer(0)``) από λίστα σημείων· λιγότερα από 3 ή κενό → ``None``."""
    if not p or len(p) < 3:
        return None
    g = Polygon([(float(q[0]), float(q[1])) for q in p]).buffer(0)
    return g if isinstance(g, Polygon) and not g.is_empty else None


class Xwroi[G: BaseGeometry]:
    """Οι χώροι μιας σελίδας με κλειδί τον κωδικό τους (μοναδικό, ακόμη κι αν δύο χώροι έχουν ίδιο όνομα)."""

    def __init__(self, rooms: Iterable[Mapping[str, Any]], geometria: Callable[[Any], G | None]) -> None:
        self.q: dict[str, G] = {}
        self.onoma: dict[str, str] = {}
        self.room: dict[str, Mapping[str, Any]] = {}
        self._ana_onoma: dict[str, list[str]] = {}
        for r in rooms:
            g = geometria(r.get("p"))
            if g is None:
                continue
            onoma = str(r.get("name", r.get("id", "")))
            kl = base = str(r.get("id") or onoma)
            i = 1
            while kl in self.q:
                i += 1
                kl = f"{base}#{i}"
            self.q[kl] = g
            self.onoma[kl] = onoma
            self.room[kl] = r
            self._ana_onoma.setdefault(onoma, []).append(kl)

    def kleidi(self, xwros: Any, g: BaseGeometry | None = None) -> str:
        """Ο κωδικός του χώρου ενός στοιχείου: κατευθείαν (``id``) ή από το όνομα· με ίδιο όνομα σε πολλούς χώρους,
        εκείνος που καλύπτει το μεγαλύτερο μέρος του ``g`` (χωρίς επικάλυψη: ο πιο κοντινός). Άγνωστο → ως έχει."""
        x = str(xwros)
        ids = self._ana_onoma.get(x, [])
        if len(ids) > 1 and g is not None and not g.is_empty:
            # πριν από τον κωδικό: χώρος χωρίς ``id`` έχει κλειδί το όνομα, που το μοιράζεται με άλλους
            return max(ids, key=lambda i: (self.q[i].intersection(g).area, -self.q[i].distance(g)))
        if x in self.q:
            return x
        return ids[0] if ids else x

    def onoma_tou(self, kleidi: str) -> str:
        """Το όνομα του χώρου (για την έξοδο της σελίδας)· άγνωστος κωδικός → ως έχει."""
        return self.onoma.get(kleidi, kleidi)

    def ana_xwro(self, stoixeia: Iterable[Mapping[str, Any]]) -> dict[str, list[Mapping[str, Any]]]:
        """Τα στοιχεία (με ``xwros`` και ``p``) ομαδοποιημένα ανά κωδικό χώρου."""
        ap: dict[str, list[Mapping[str, Any]]] = {}
        for e in stoixeia:
            ap.setdefault(self.kleidi(e.get("xwros"), polygono(e.get("p"))), []).append(e)
        return ap
