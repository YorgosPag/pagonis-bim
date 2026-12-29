"""Τρίγωνα για όσα στοιχεία τα γράφει το IFC αλλιώς (εξώθηση, B-rep, αποκοπή), μόνο στη μνήμη (ADR-0026).

Ο `ifc_se_montelo3d.py` διαβάζει μόνο IfcTriangulatedFaceSet και προσπερνά τα υπόλοιπα χωρίς σφάλμα. Στην πλήρη παραγωγή
τα τριγωνίζει ένα προηγούμενο βήμα για ολόκληρο το αρχείο· εδώ γίνεται μόνο για τα στοιχεία του πακέτου."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Collection, Iterator
from typing import Any

import ifcopenshell.util.unit as uun
import numpy as np

from ..plegma import plegmata
from .theseis import Theseis

TRIGONA = "IfcTriangulatedFaceSet"


class XorisTrigona(ValueError):
    """Στοιχείο με σχήμα δεν βγήκε στο 3D: το πακέτο δεν βγαίνει, γιατί στη σελίδα θα έμενε κενό."""


def lista(f: Any, gids: Collection[str], orio: int = 10) -> str:
    """Τα στοιχεία για μήνυμα σφάλματος: κλάση, όνομα, GlobalId."""
    ola = [f.by_guid(g) for g in sorted(gids)]
    apo = ", ".join(f"{e.is_a()} «{e.Name}» {e.GlobalId}" for e in ola[:orio])
    return apo + (f" και άλλα {len(ola) - orio}" if len(ola) > orio else "")


def soma(e: Any) -> list[Any]:
    """Οι αναπαραστάσεις «Body» που έχουν σχήμα."""
    ana = getattr(e, "Representation", None)
    return [r for r in ana.Representations if r.RepresentationIdentifier == "Body" and r.Items] if ana else []


def _theli(e: Any) -> bool:
    return any(not it.is_a(TRIGONA) for r in soma(e) for it in r.Items)


@contextlib.contextmanager
def trigona_sti_mnimi(
    f: Any, gids: Collection[str], theseis: Theseis | None = None, etoimo: Callable[[Any], bool] = lambda _: False
) -> Iterator[None]:
    """Όσο διαρκεί, τα `gids` έχουν σώμα από τρίγωνα με κομμένες τις οπές. Μετά το `f` δείχνει ξανά ό,τι έδειχνε.

    `etoimo`: στοιχείο που ο παραγωγός το διαβάζει όπως είναι. Εδώ θα γινόταν ένα σώμα με ένα υλικό."""
    thesi = (theseis or Theseis()).get_local_placement
    stoixeia = [e for e in (f.by_guid(g) for g in sorted(gids)) if e.is_a("IfcElement") and _theli(e) and not etoimo(e)]
    if not stoixeia:
        yield
        return
    pl = plegmata(f, stoixeia)
    if keno := {e.GlobalId for e in stoixeia if e.id() not in pl}:
        raise XorisTrigona(f"{len(keno)} στοιχεία με σχήμα βγήκαν χωρίς τρίγωνα: {lista(f, keno)}")
    klimaka = float(uun.calculate_unit_scale(f))
    palia: list[tuple[Any, Any]] = []
    layers: dict[int, tuple[Any, tuple[Any, ...], list[Any]]] = {}
    opes = [rel for e in stoixeia for rel in getattr(e, "HasOpenings", None) or ()]
    foreis = [rel.RelatingBuildingElement for rel in opes]
    try:
        for e in stoixeia:
            v, t = pl[e.id()]
            m = np.linalg.inv(thesi(e.ObjectPlacement))
            topika = (np.c_[v / klimaka, np.ones(len(v))] @ m.T)[:, :3]
            s = f.create_entity(
                TRIGONA,
                f.create_entity("IfcCartesianPointList3D", topika.tolist()),
                CoordIndex=(t + 1).tolist(),
            )
            r0 = soma(e)[0]
            items = [it for r in soma(e) for it in r.Items]
            if styl := next((si.Styles for it in items for si in it.StyledByItem or ()), None):
                f.create_entity("IfcStyledItem", s, styl)
            r = f.create_entity("IfcShapeRepresentation", r0.ContextOfItems, "Body", "Tessellation", [s])
            for x in (*items, r0):  # πρώτα το layer του σχήματος, μετά της αναπαράστασης
                if la := next(
                    iter(getattr(x, "LayerAssignment", None) or getattr(x, "LayerAssignments", None) or ()), None
                ):
                    if la.id() not in layers:
                        layers[la.id()] = (la, la.AssignedItems, [])
                    layers[la.id()][2].append(s)
                    break
            palia.append((e, e.Representation))
            e.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[r])
        for la, palia_items, nea_items in layers.values():  # μία εγγραφή ανά layer: ένα layer έχει χιλιάδες στοιχεία
            la.AssignedItems = (*palia_items, *nea_items)
        if opes:  # οι οπές κόπηκαν ήδη· ο παραγωγός δεν πρέπει να τις ξανακόψει
            allos = f.create_entity("IfcBuildingElementProxy", "0" * 22)
            for rel in opes:
                rel.RelatingBuildingElement = allos
        yield
    finally:
        for e, rep in palia:
            e.Representation = rep
        for la, palia_items, _ in layers.values():
            la.AssignedItems = palia_items
        for rel, foreas in zip(opes, foreis, strict=True):
            rel.RelatingBuildingElement = foreas
