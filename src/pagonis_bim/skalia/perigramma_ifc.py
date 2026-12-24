"""Περίγραμμα σκάλας από το IFC (ΣΚΑΛ-01, φάση 9): το ίχνος σε κάτοψη μιας σκάλας του μοντέλου → `Perigramma`.

Μία πηγή αλήθειας (Κ-099): το περίγραμμα διαβάζεται από τη γεωμετρία της σκάλας στο IFC, όχι με το χέρι. Η σκάλα
βρίσκεται με `Name` ή `GlobalId` (π.χ. ΣΚΑΛΑ_ΜΕΖ_Α)· μετρούν και τα μέρη της (`IfcRelAggregates`: σκέλη, πλατύσκαλα).
Τα τρίγωνα προβάλλονται στο οριζόντιο επίπεδο και ενώνονται· το εξωτερικό όριο της ένωσης είναι το περίγραμμα.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import shapely
from shapely.geometry import Polygon

from ..plegma import plegmata
from .perigramma import Perigramma, apo_simeia

KLASEIS_SKALAS = ("IfcStair", "IfcStairFlight")
ANOXI_ENOSIS_M = 0.001  # κενό ως 1 χιλ. ανάμεσα σε μέρη (σκέλος ↔ πλατύσκαλο) λογίζεται επαφή· χωρίς πηγή
APLOPOIISI_M = 0.001  # ανοχή απλοποίησης του ορίου (συνευθειακές κορυφές του τριγωνισμού), m· χωρίς πηγή
_ELAXISTO_EMVADO_M2 = 1e-8  # τρίγωνα σχεδόν κατακόρυφα (μηδενικό ίχνος) δεν μετρούν


@dataclass(frozen=True)
class PerigrammaIfc:
    perigramma: Perigramma
    global_id: str
    onoma: str
    klasi: str
    meri: int  # πόσα στοιχεία με γεωμετρία ενώθηκαν (η σκάλα και τα μέρη της)
    z_elaxisto: float  # κάτω όριο της γεωμετρίας, m
    z_megisto: float  # πάνω όριο, m
    tripes: int  # οπές (φρεάτιο) στην ένωση· το περίγραμμα κρατά μόνο το εξωτερικό όριο
    kena_enosis: int = 0  # πόσα κομμάτια ενώθηκαν χάρη στην ανοχή ένωσης (μικρά κενά ανάμεσα στα μέρη)
    anoxi_enosis: float = ANOXI_ENOSIS_M  # η ανοχή που χρησιμοποιήθηκε, m (ΠΑΡ-01)


def _meri(e: Any) -> list[Any]:
    """Το στοιχείο και, αναδρομικά, ό,τι το απαρτίζει (`IsDecomposedBy`)."""
    ap, oura, eida = [], [e], set()
    while oura:
        x = oura.pop()
        if x.id() in eida:
            continue
        eida.add(x.id())
        ap.append(x)
        for rel in getattr(x, "IsDecomposedBy", None) or ():
            oura.extend(rel.RelatedObjects)
    return ap


def vres_skala(f: Any, skala: str, klaseis: tuple[str, ...] = KLASEIS_SKALAS) -> Any:
    """Η ΜΙΑ σκάλα με `GlobalId == skala` ή `Name == skala`. Καμία ή πολλές → ValueError."""
    ypopsifia = [e for k in klaseis for e in f.by_type(k)]
    vrethikan = [e for e in ypopsifia if e.GlobalId == skala] or [e for e in ypopsifia if (e.Name or "") == skala]
    if not vrethikan:
        onomata = sorted({e.Name or e.GlobalId for e in ypopsifia})
        raise ValueError(f"δεν βρέθηκε σκάλα {skala!r} ({', '.join(klaseis)}) στο IFC· υπάρχουν: {onomata}")
    if len(vrethikan) > 1:
        raise ValueError(f"βρέθηκαν {len(vrethikan)} σκάλες με όνομα {skala!r}· δώσε το GlobalId")
    return vrethikan[0]


def perigramma_skalas(
    f: Any, skala: str, aplopoiisi: float = APLOPOIISI_M, anoxi_enosis: float = ANOXI_ENOSIS_M
) -> PerigrammaIfc:
    """Ίχνος σε κάτοψη της σκάλας `skala` (Name ή GlobalId) του IFC `f`, σε m (για κάθε μονάδα αρχείου).

    Κενά ως `anoxi_enosis` ανάμεσα στα μέρη (π.χ. σκέλος και πλατύσκαλο που απέχουν 1 χιλ.) κλείνουν: η ένωση
    φουσκώνει κατά το μισό της ανοχής και ξεφουσκώνει ξανά (γωνίες mitre, τα ευθύγραμμα όρια δεν αλλάζουν)."""
    if aplopoiisi < 0:
        raise ValueError("η ανοχή απλοποίησης δεν μπορεί να είναι αρνητική")
    if anoxi_enosis < 0:
        raise ValueError("η ανοχή ένωσης δεν μπορεί να είναι αρνητική")
    e = vres_skala(f, skala)
    pl = plegmata(f, _meri(e), nimata=1)
    if not pl:
        raise ValueError(f"η σκάλα {skala!r} δεν έχει γεωμετρία στο IFC")
    trigona = []
    z0, z1 = float("inf"), float("-inf")
    for v, t in pl.values():  # ο iterator του `plegma` δίνει ήδη μέτρα, όποια κι αν είναι η μονάδα του αρχείου
        z0, z1 = min(z0, float(v[:, 2].min())), max(z1, float(v[:, 2].max()))
        for a, b, c in v[t][:, :, :2].tolist():
            p = Polygon((a, b, c))
            if p.area > _ELAXISTO_EMVADO_M2:
                trigona.append(p)
    if not trigona:
        raise ValueError(f"η σκάλα {skala!r} δεν έχει ίχνος σε κάτοψη (μόνο κατακόρυφες όψεις)")
    enosi = shapely.union_all(trigona)
    prin = len(getattr(enosi, "geoms", [enosi]))
    if anoxi_enosis > 0 and enosi.geom_type != "Polygon":
        r = anoxi_enosis / 2
        enosi = enosi.buffer(r, join_style="mitre").buffer(-r, join_style="mitre")
    if enosi.geom_type != "Polygon":
        raise ValueError(
            f"το ίχνος της σκάλας {skala!r} δεν είναι ενιαίο ({len(getattr(enosi, 'geoms', []))} κομμάτια)· "
            "χρειάζεται ένα συνεχές περίγραμμα"
        )
    orio = Polygon(enosi.exterior).simplify(aplopoiisi, preserve_topology=True)
    simeia = [(float(x), float(y)) for x, y in list(orio.exterior.coords)[:-1]]
    return PerigrammaIfc(
        apo_simeia(simeia),
        e.GlobalId,
        e.Name or "",
        e.is_a(),
        len(pl),
        z0,
        z1,
        len(enosi.interiors),
        prin - 1,
        anoxi_enosis,
    )


def diavase_perigramma_ifc(
    arxeio: Path, skala: str, aplopoiisi: float = APLOPOIISI_M, anoxi_enosis: float = ANOXI_ENOSIS_M
) -> PerigrammaIfc:
    """Ανοίγει το IFC μόνο για ανάγνωση και επιστρέφει το περίγραμμα της σκάλας `skala`."""
    try:
        f = ifcopenshell.open(str(arxeio))
    except (OSError, RuntimeError) as e:
        raise ValueError(f"δεν διαβάζεται το IFC {arxeio}: {e}") from e
    return perigramma_skalas(f, skala, aplopoiisi, anoxi_enosis)
