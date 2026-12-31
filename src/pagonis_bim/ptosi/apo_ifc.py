"""Από τα IFC στον έλεγχο πτώσης. Όλα τα κτίρια μαζί, γιατί το ένα προστατεύει το άλλο στον αρμό. Μόνο ανάγνωση."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np

from ..plegma import etoima_trigona, plegmata
from ..plegma_apothiki import plegmata_me_apothiki
from .elegxos import ANOIGOUN, Pinakas, Stoixeio, elegxos

EKTOS = ("IfcFeatureElementSubtraction", "IfcVirtualElement", "IfcAnnotation", "IfcGrid", "IfcSpatialStructureElement")


def _goneas(e: Any) -> Any:
    """Κομμάτι πόρτας ή παραθύρου = το κούφωμα."""
    p = e
    while p is not None:
        if p.is_a() in ANOIGOUN:
            return p
        p = uel.get_aggregate(p)
    return e


def fortose(f: Any, ktirio: str, apothiki: Path | None = None) -> tuple[list[Pinakas], list[Stoixeio], list[str]]:
    """(τρίγωνα ανά στοιχείο σε μέτρα, στοιχεία, GlobalId όσων δεν διαβάστηκε η γεωμετρία)."""
    ola = [e for e in f.by_type("IfcProduct") if getattr(e, "Representation", None) is not None]
    ola = [e for e in ola if e.is_a("IfcSpace") or not any(e.is_a(k) for k in EKTOS)]
    pl = etoima_trigona(f, ola)
    loipa = [e for e in ola if e.id() not in pl]
    pl |= plegmata(f, loipa) if apothiki is None else plegmata_me_apothiki(f, loipa, apothiki)[0]
    V, M, leipoun = [], [], []
    for e in ola:
        if e.id() not in pl or not len(pl[e.id()][1]):
            leipoun.append(e.GlobalId)
            continue
        v, t = pl[e.id()]
        g = _goneas(e)
        V.append(v[t])
        M.append(
            {"g": e.GlobalId, "c": g.is_a(), "n": g.Name or "", "ln": getattr(e, "LongName", None) or "", "kt": ktirio}
        )
    return V, M, leipoun


def orofoi(f: Any) -> list[tuple[float, str]]:
    """(στάθμη σε μέτρα, όνομα) κάθε ορόφου, από κάτω προς τα πάνω."""
    kl = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    r = []
    for o in f.by_type("IfcBuildingStorey"):
        p = o.ObjectPlacement
        z = float(upl.get_local_placement(p)[2, 3]) if p is not None else float(o.Elevation or 0)
        r.append((z * kl, o.LongName or o.Name or ""))
    return sorted(r)


def _orofos(ol: list[tuple[float, str]], z: float) -> str:
    kato = [n for h, n in ol if h <= z + 0.2]
    return kato[-1] if kato else (ol[0][1] if ol else "")


def ektelesi(montela: list[tuple[str, Any]], P: dict[str, Any], apothiki: Path | None = None) -> dict[str, Any]:
    """`montela`: (όνομα κτιρίου, ανοιχτό IFC). `P`: τιμές παραμέτρων. Συντεταγμένες αναφοράς: κόσμος του IFC, μέτρα."""
    Vs: list[Pinakas] = []
    M: list[Stoixeio] = []
    leipoun: dict[str, list[str]] = {}
    ol: dict[str, list[tuple[float, str]]] = {}
    for kt, f in montela:
        v, m, le = fortose(f, kt, apothiki)
        Vs += v
        M += m
        ol[kt] = orofoi(f)
        if le:
            leipoun[kt] = le
    if not Vs:
        raise ValueError("κανένα στοιχείο με γεωμετρία")
    V: Pinakas = np.concatenate(Vs)
    E = np.repeat(np.arange(len(Vs)), [len(v) for v in Vs])
    n = np.concatenate([[0], np.cumsum([len(v) for v in Vs])])
    kentra = np.array([(v.reshape(-1, 3).min(0) + v.reshape(-1, 3).max(0)) / 2 for v in Vs])
    exo = np.abs(kentra - np.median(kentra, axis=0)).max(1) > P["MAKRIA"]
    if exo.any():
        lista = ", ".join(f"{M[i]['g']} {M[i]['n']}" for i in np.flatnonzero(exo)[:5])
        raise ValueError(f"{int(exo.sum())} στοιχεία πάνω από {P['MAKRIA']:g} μ. μακριά από το κτίριο: {lista}")
    # μικρές συντεταγμένες, παράλληλες στο κτίριο: αλλιώς οι γεωαναφερμένες χάνουν ακρίβεια στα 32 bit
    arxi = np.floor(V.reshape(-1, 3).min(0)) if np.abs(V).max() > 5000 else np.zeros(3)
    a = math.radians(P["STROFI"])
    st = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    V -= arxi
    V[..., :2] = V[..., :2] @ st
    V = V.astype(np.float32)
    for i, stoixeio in enumerate(M):
        q = V[n[i] : n[i + 1]].reshape(-1, 3)
        stoixeio["b"] = [*map(float, q.min(0)), *map(float, q.max(0))]
    if P["EDAFOS"] is not None:
        P = {**P, "EDAFOS": P["EDAFOS"] - float(arxi[2])}
    r: dict[str, Any] = elegxos(V, E, M, P)
    for x in (y for lista in r.values() for y in lista):
        for k in ("apo", "eos", "patima"):
            s = np.array(x[k])
            s[:2] = st @ s[:2]
            x[k] = [round(float(v), 3) for v in s + arxi[: len(s)]]
        del x["xeilos"]
        x["stathmes"] = [round(v + float(arxi[2]), 2) for v in x["stathmes"]]
        x["dapedo"] = round(x["dapedo"] + float(arxi[2]), 3)
        x["orofos"] = _orofos(ol[x["ktirio"]], x["dapedo"])
    return {**r, "den_diavastikan": leipoun}
