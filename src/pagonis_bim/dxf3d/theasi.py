"""Το αρχείο θέασης: το μοντέλο όπως είναι, σε κλειστά πλέγματα με κομμένα ανοίγματα. Δεν επιστρέφει στο μοντέλο.

Το αρχείο επεξεργασίας έχει κούφια περιγράμματα και ολόκληρους τοίχους, για να αλλάζει εύκολα. Εδώ κάθε στοιχείο και
κάθε μέρος του (φύλλο, τζάμι, στρώση) είναι δικό του πλέγμα, με το δικό του χρώμα και τον GlobalId του IFC.

Η απαγόρευση επιστροφής γράφεται στην κεφαλίδα και σε κάθε οντότητα: έτσι πιάνεται και κομμάτι που αντιγράφηκε από
εδώ σε αρχείο επεξεργασίας."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import ifcopenshell.util.element as uel
import numpy as np
from ezdxf import units
from ezdxf.filemanagement import new as neo_dxf

from ..plegma import etoima_trigona, plegmata
from . import sxima
from .emfanisi import OUDETERO, Emfanisi, Ylika, elegxos_oraton, ftiaxe_layers, ftiaxe_opsi
from .montelo import Montelo, emfanisi, onoma_ylikou
from .xdata import APPID, grapse_xdata, stoixeia

KATALIXI = "_3D_ΘΕΑΣΗ_δεν_επιστρέφει.dxf"
SIMA, THEASI = "Arxeio", "ΘΕΑΣΗ, δεν επιστρέφει"
MIN_ARNISIS = (
    "είναι αρχείο θέασης, ή έχει κομμάτια από αρχείο θέασης, και δεν επιστρέφει στο μοντέλο. "
    "Οι αλλαγές γίνονται στο αρχείο επεξεργασίας (_3D.dxf)"
)


def ftiaxe_theasi(
    mo: Montelo, sha: str, egkekrimena: Mapping[str, Emfanisi], nimata: int | None = None
) -> tuple[Any, list[str]]:
    """(το σχέδιο, όσα στοιχεία έχουν σχήμα στο IFC αλλά δεν βγήκε πλέγμα)."""
    f = mo.f
    lista = [
        e
        for e in f.by_type("IfcElement")
        if not e.is_a("IfcFeatureElement") and getattr(e, "Representation", None) is not None
    ]
    pl = etoima_trigona(f, lista)
    pl |= plegmata(f, [e for e in lista if e.id() not in pl], nimata=nimata)
    layers = {s.gid: s.layer for s in mo.stoixeia}

    d = neo_dxf("R2018")
    d.units = units.M
    d.header["$LUNITS"], d.header["$MEASUREMENT"] = 2, 1
    for k, v in ((SIMA, THEASI), ("IFC", mo.arxeio.name), ("IFC sha256", sha), ("Monades", "m")):
        d.header.custom_vars.append(k, v)
    d.appids.new(APPID)

    ylika, ola, leipoun = Ylika(d), [], []
    for e in sorted(lista, key=lambda e: str(e.GlobalId)):
        if e.id() not in pl or not len(pl[e.id()][1]):
            leipoun.append(f"{e.is_a()} «{e.Name or ''}» {e.GlobalId}")
            continue
        g = _goneis(e)
        layer = next((layers[x.GlobalId] for x in g if x.GlobalId in layers), None) or e.is_a()
        c = next((c for x in g if (c := emfanisi(x, [], egkekrimena)) is not None), None) or Emfanisi(OUDETERO)
        ola.append((e, layer, ylika.attribs(layer, next((y for x in g if (y := onoma_ylikou(x))), None), c)))
    ftiaxe_layers(d, ((layer, a) for _, layer, a in ola))
    m = d.modelspace()
    for e, _, a in ola:
        korifes, trigona = sxima.kolla(pl[e.id()])
        q = m.add_mesh(dxfattribs=a)
        with q.edit_data() as w:
            w.vertices, w.faces = korifes.tolist(), trigona.tolist()
        grapse_xdata(q, {"GlobalId": e.GlobalId, "IfcClass": e.is_a(), "Name": e.Name, SIMA: THEASI}, {})
    if ola:
        akra = [pl[e.id()][0] for e, _, _ in ola]
        ftiaxe_opsi(d, np.min([v.min(0) for v in akra], axis=0), np.max([v.max(0) for v in akra], axis=0))
    elegxos_oraton(((e.is_a(), layer) for e, layer, _ in ola), d)
    return d, leipoun


def _goneis(e: Any) -> list[Any]:
    """Το στοιχείο και όσα το περιέχουν, από μέσα προς τα έξω: ό,τι δεν γράφει το μέρος το παίρνει από τον γονέα."""
    r = [e]
    p: Any = uel.get_aggregate(e)
    while p is not None and p.is_a("IfcElement"):
        r.append(p)
        p = uel.get_aggregate(p)
    return r


def einai_theasi(d: Any) -> bool:
    if dict(d.header.custom_vars.properties).get(SIMA) == THEASI:
        return True
    eidame: set[str] = set()
    oura = [d.modelspace()]
    while oura:  # και μέσα στα blocks που χρησιμοποιούνται
        for e in oura.pop():
            if stoixeia(e).get(SIMA) == THEASI:
                return True
            if e.dxftype() == "INSERT" and e.dxf.name not in eidame and e.dxf.name in d.blocks:
                eidame.add(e.dxf.name)
                oura.append(d.blocks[e.dxf.name])
    return False


def arnisou_theasi(d: Any, onoma: str) -> None:
    """Κάθε εντολή που διαβάζει σχέδιο για επιστροφή στο μοντέλο περνά πρώτα από εδώ."""
    if einai_theasi(d):
        raise ValueError(f"{onoma}: {MIN_ARNISIS}")


__all__ = ["KATALIXI", "MIN_ARNISIS", "arnisou_theasi", "einai_theasi", "ftiaxe_theasi"]
