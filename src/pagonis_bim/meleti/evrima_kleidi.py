"""Η ταυτότητα ενός ευρήματος μελέτης (``evrimata``), μία για όλους: θέματα BCF και σύγκριση μελετών.

Κλειδί = ``(elegxos, refs ταξινομημένα)``. Το κείμενο ``t`` δεν ανήκει στην ταυτότητα: άλλη διατύπωση είναι το ίδιο
εύρημα. Ευρήματα με ίδιο κλειδί ξεχωρίζουν από τη θέση τους: το κέντρο του ``bbox`` στρογγυλεμένο σε κάνναβο.
Όταν υπάρχει προηγούμενο BCF, η ταυτότητα έρχεται από εκεί (``diatirise``)· ο κάνναβος μένει για τα νέα.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Hashable, Mapping, Sequence
from typing import Any

Kleidi = tuple[str, tuple[str, ...]]
Keli = tuple[int, int]
Simeio = Sequence[float] | None  # κέντρο κουτιού· None = χωρίς κουτί


def kleidi(e: Mapping[str, Any]) -> Kleidi:
    """``(elegxos, refs ταξινομημένα)``· διπλό όνομα στα ``refs`` μένει διπλό (ζεύγος ίδιων επίπλων)."""
    return str(e["elegxos"]), tuple(sorted(str(r) for r in e.get("refs") or []))


def kentro(bbox: Sequence[float]) -> tuple[float, float]:
    x0, z0, x1, z1 = (float(v) for v in bbox)
    return (x0 + x1) / 2, (z0 + z1) / 2


def keli_simeiou(x: float, z: float, vima: float) -> Keli:
    """Το κελί του καννάβου (βήμα ``vima``) με το σημείο."""
    if vima <= 0:
        raise ValueError(f"το βήμα του καννάβου πρέπει να είναι θετικό: {vima}")
    return math.floor(x / vima + 0.5), math.floor(z / vima + 0.5)


def keli(bbox: Sequence[float] | None, vima: float) -> Keli | None:
    """Το κελί του καννάβου (βήμα ``vima``) με το κέντρο του ``bbox``· ``None`` χωρίς ``bbox``.

    Εξαρτάται μόνο από το ίδιο το εύρημα, ποτέ από τα υπόλοιπα της λίστας.
    """
    return keli_simeiou(*kentro(bbox), vima) if bbox else None


def omades_theseis(evrimata: Sequence[Mapping[str, Any]], vima: float) -> dict[tuple[Kleidi, Keli | None], list[int]]:
    """Θέσεις στη λίστα ανά (κλειδί, κελί). Ομάδα με > 1 = πανομοιότυπα που δεν ξεχωρίζουν· σειρά κατά ``bbox``."""
    out: dict[tuple[Kleidi, Keli | None], list[int]] = {}
    for i, e in enumerate(evrimata):
        out.setdefault((kleidi(e), keli(e.get("bbox"), vima)), []).append(i)
    for theseis in out.values():
        theseis.sort(key=lambda i: [float(v) for v in evrimata[i].get("bbox") or []])
    return out


def apostasi(a: Simeio, b: Simeio) -> float:
    """Απόσταση κέντρων· 0 όταν κανένα δεν έχει κουτί, άπειρη όταν λείπει μόνο από το ένα."""
    if a is None or b is None:
        return 0.0 if a is b else math.inf
    return round(math.dist(a, b), 6)  # χωρίς τον θόρυβο της μετατροπής μονάδων


def omalo_keimeno(t: str) -> str:
    """Κείμενο για σύγκριση με BCF: το XML γράφει κάθε αλλαγή γραμμής ως ``\\n``, και τα άκρα κόβονται."""
    return t.replace("\r\n", "\n").replace("\r", "\n").strip()


def diatirise(
    nea: Sequence[tuple[str, Hashable, str, Simeio]],
    prin: Mapping[str, tuple[Hashable | None, str, Simeio]],
    vima: float,
) -> list[str]:
    """Τα GUID των ``nea`` (GUID καννάβου, ταυτότητα, κείμενο, κέντρο) όταν υπάρχει προηγούμενο αρχείο ``prin``.

    Κάθε εύρημα κρατά το GUID του πλησιέστερου παλιού με την ίδια ταυτότητα, έως ένα βήμα καννάβου· πρώτα όσα έχουν
    και ίδιο κείμενο, κοντινότερα πρώτα, κάθε παλιό μία φορά. Τα υπόλοιπα παίρνουν το GUID του καννάβου, εκτός αν το
    έχει ήδη άλλο παλιό θέμα: τότε νέο, ώστε ένα GUID να μη δείχνει ποτέ δεύτερο εύρημα.

    Με άλλο κείμενο το GUID περνά μόνο ως αλλαγή διατύπωσης. Αν το κείμενο του ενός από τα δύο βρίσκεται και στο
    παλιό και στο νέο αρχείο πέρα από ένα βήμα, το εύρημα μετακινήθηκε και στη θέση του ήρθε άλλο: νέο GUID.

    ``None`` ταυτότητα στο ``prin`` = δεν διαβάζεται (την άλλαξε άνθρωπος): το θέμα κρατιέται μόνο από το GUID του.
    """
    out: dict[int, str] = {}
    piasmena: set[str] = set()
    metakinimena: set[tuple[Hashable, str]] = set()

    def allo(i: int, palio: str) -> bool:
        neo_kleidi, palio_kleidi = nea[i][1:3], prin[palio][:2]
        return neo_kleidi != palio_kleidi and not metakinimena.isdisjoint((neo_kleidi, palio_kleidi))

    ypopsifia = sorted(
        (keimeno != t, d, palio != g, palio, g, i)
        for palio, (taytotita, keimeno, p) in prin.items()
        for i, (g, ta, t, k) in enumerate(nea)
        if taytotita is not None and ta == taytotita and (d := apostasi(p, k)) <= vima
    )
    for idio in (True, False):
        for allaxe, _, _, palio, _, i in ypopsifia:
            if allaxe is not idio and i not in out and palio not in piasmena and not allo(i, palio):
                out[i] = palio
                piasmena.add(palio)
        if idio:
            # ίδιο κείμενο και στα δύο αρχεία χωρίς ζευγάρι: απέχουν πάνω από ένα βήμα
            metakinimena = {n[1:3] for i, n in enumerate(nea) if i not in out} & {
                (ta, t) for palio, (ta, t, _) in prin.items() if ta is not None and palio not in piasmena
            }
    for i, (g, _, _, k) in enumerate(nea):
        if i in out:
            continue
        if g in prin:
            d = apostasi(prin[g][2], k)
            # δύο κέντρα του ίδιου κελιού απέχουν έως μία διαγώνιο· άπειρη = το παλιό έχασε το κουτί του
            idio_keli = math.isinf(d) or d <= vima * math.sqrt(len(k or ()))
            if g in piasmena or not idio_keli or (prin[g][0] is not None and allo(i, g)):
                n = 2
                while (neo := str(uuid.uuid5(uuid.NAMESPACE_URL, f"{g}#{n}"))) in prin:
                    n += 1
                g = neo
        out[i] = g
    return [out[i] for i in range(len(nea))]
