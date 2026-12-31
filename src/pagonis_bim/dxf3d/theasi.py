"""Το αρχείο θέασης: το μοντέλο όπως είναι, σε κλειστά πλέγματα με κομμένα ανοίγματα. Δεν επιστρέφει στο μοντέλο.

Το αρχείο επεξεργασίας έχει κούφια περιγράμματα και ολόκληρους τοίχους, για να αλλάζει εύκολα. Εδώ κάθε στοιχείο και
κάθε μέρος του (φύλλο, τζάμι, στρώση) είναι δικό του πλέγμα, με το δικό του χρώμα και τον GlobalId του IFC.

Η απαγόρευση επιστροφής γράφεται στην κεφαλίδα και σε κάθε οντότητα: έτσι πιάνεται και κομμάτι που αντιγράφηκε από
εδώ σε αρχείο επεξεργασίας."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import ifcopenshell.util.element as uel
import numpy as np
from ezdxf import units
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.math import Matrix44
from numpy.typing import NDArray

from ..plegma import etoima_trigona, plegmata
from ..symfiliosi.geometria import Plegma
from .elafrynsi import aplo, idio_allou
from .emfanisi import FYLLARAKIA, OUDETERO, Emfanisi, Ylika, elegxos_oraton, ftiaxe_layers, ftiaxe_opsi
from .montelo import XORIS, Montelo, emfanisi, onoma_ylikou
from .sxima import kolla
from .xdata import APPID, grapse_xdata, stoixeia

KATALIXI = "_3D_ΘΕΑΣΗ_δεν_επιστρέφει.dxf"
EV_LEIPOUN = "λείπουν από τη θέαση, δεν βγήκε πλέγμα"
EV_APLA = "μικροεξάρτημα με πολλά τρίγωνα, πήρε απλό σχήμα μόνο στη θέαση"
EV_TZAMI = "τζάμι αδιαφανές στο IFC, έγινε διάφανο μόνο στη θέαση"
SIMA, THEASI = "Arxeio", "ΘΕΑΣΗ, δεν επιστρέφει"
MIN_TRIGONA_BLOCK = 100  # μικρότερο σχήμα γράφεται επί τόπου· επιλογή μας
EXARTIMA = "IfcDiscreteAccessory"
TRIGONA_EXARTIMATON = 200  # εξάρτημα με περισσότερα γράφεται με απλό σχήμα· επιλογή μας, χωρίς πηγή
# ObjectType με τα οποία το μοντέλο ονομάζει τα μέρη ενός κουφώματος
FYLLARAKI, TZAMI = "ΦΥΛΛΑΡΑΚΙ", "ΥΑΛΟΠΙΝΑΚΑΣ"
DIAFANEIA_TZAMION = 0.7  # τζάμι που στο IFC είναι αδιαφανές· επιλογή μας, χωρίς πηγή
MIN_ARNISIS = (
    "είναι αρχείο θέασης, ή έχει κομμάτια από αρχείο θέασης, και δεν επιστρέφει στο μοντέλο. "
    "Οι αλλαγές γίνονται στο αρχείο επεξεργασίας (_3D.dxf)"
)


def ftiaxe_theasi(
    mo: Montelo,
    sha: str,
    egkekrimena: Mapping[str, Emfanisi],
    nimata: int | None = None,
    diafaneia_tzamion: float = DIAFANEIA_TZAMION,
    trigona_exartimaton: int = TRIGONA_EXARTIMATON,
) -> tuple[Any, dict[str, list[str]]]:
    """(το σχέδιο, ευρήματα)."""
    if not 0 <= diafaneia_tzamion <= 1:
        raise ValueError(f"η διαφάνεια των τζαμιών είναι από 0 ως 1, όχι {diafaneia_tzamion}")
    f = mo.f
    lista = [
        e
        for e in f.by_type("IfcElement")
        if not any(e.is_a(k) for k in ("IfcFeatureElement", *XORIS)) and getattr(e, "Representation", None) is not None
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

    if trigona_exartimaton < 0:
        raise ValueError(f"το όριο τριγώνων είναι θετικό ή 0, όχι {trigona_exartimaton}")
    ylika, ola = Ylika(d), []
    ev: dict[str, list[str]] = {EV_LEIPOUN: [], EV_TZAMI: []}
    for e in sorted(lista, key=lambda e: str(e.GlobalId)):
        ti = _titlos(e)
        if e.id() not in pl or not len(pl[e.id()][1]):
            ev[EV_LEIPOUN].append(ti)
            continue
        g = _goneis(e)
        layer = next((layers[x.GlobalId] for x in g if x.GlobalId in layers), None) or e.is_a()
        c = next((c for x in g if (c := emfanisi(x, [], egkekrimena)) is not None), None) or Emfanisi(OUDETERO)
        if e.is_a("IfcShadingDevice") and e.ObjectType == FYLLARAKI:
            layer = FYLLARAKIA
        if e.ObjectType == TZAMI and not c.diafaneia and diafaneia_tzamion:
            c = replace(c, diafaneia=diafaneia_tzamion)
            ev[EV_TZAMI].append(ti)
        ola.append((e, layer, ylika.attribs(layer, next((y for x in g if (y := onoma_ylikou(x))), None), c)))
    ftiaxe_layers(d, ((layer, a) for _, layer, a in ola))
    ev[EV_APLA] = _grapse(d, ola, pl, trigona_exartimaton)
    if ola:
        akra = [pl[e.id()][0] for e, _, _ in ola]
        ftiaxe_opsi(d, np.min([v.min(0) for v in akra], axis=0), np.max([v.max(0) for v in akra], axis=0))
    elegxos_oraton(((FYLLARAKIA if y == FYLLARAKIA else e.is_a(), y) for e, y, _ in ola), d)
    return d, ev


def _grapse(
    d: Any, ola: list[tuple[Any, str, dict[str, Any]]], pl: dict[int, Plegma], trigona_exartimaton: int
) -> list[str]:
    """Σχήμα που επαναλαμβάνεται (χερούλι, φύλλο) γράφεται μία φορά ως block και τοποθετείται όσες φορές υπάρχει, όπου
    κι αν είναι γραμμένη η θέση του στο IFC. Επιστρέφει όσα πήραν απλό σχήμα."""

    def mesh(xoros: Any, p: Plegma, a: dict[str, Any]) -> Any:
        q = xoros.add_mesh(dxfattribs=a)
        with q.edit_data() as w:
            w.vertices, w.faces = p[0].tolist(), p[1].tolist()
        return q

    omades: dict[tuple[Any, ...], list[tuple[Plegma, list[tuple[Any, NDArray[np.float64]]]]]] = defaultdict(list)
    for e, _, a in ola:
        v, t = pl[e.id()]
        megalo = len(t) >= MIN_TRIGONA_BLOCK
        kleidi = (
            len(v),
            t.tobytes() if megalo else e.id(),
            e.is_a(EXARTIMA),
            tuple(sorted(a.items())),
        )
        for (w, _), meli in omades[kleidi]:
            if (m := idio_allou(w, v)) is not None:
                meli.append((e, m))
                break
        else:
            omades[kleidi].append(((v, t), [(e, np.eye(4))]))
    ms, n, apla = d.modelspace(), 0, []
    for (*_, exartima, attribs), q in omades.items():
        a = dict(attribs)
        for (v, t), meli in q:
            p = kolla((v, t))
            if exartima and trigona_exartimaton and len(t) > trigona_exartimaton and (x := aplo((v, t))) is not None:
                p = x
                apla += [_titlos(e) for e, _ in meli]
            block = None
            kentro = np.round(v.mean(0), 3)
            if len(meli) > 1:
                n += 1
                block = d.blocks.new(f"ΘΕΑΣΗ_{n}")
                topiko = (np.round(p[0] - kentro, 6) + 0.0, p[1])
                grapse_xdata(mesh(block, topiko, a), {SIMA: THEASI}, {})  # μένει και μετά από EXPLODE
            for e, m in meli:
                if block is None:
                    o = mesh(ms, p, a)
                else:
                    m = m.copy()
                    m[:3, 3] += m[:3, :3] @ kentro
                    o = ms.add_blockref(block.name, (0, 0, 0), dxfattribs=a)
                    o.transform(Matrix44(m.T.flatten()))
                grapse_xdata(o, {"GlobalId": e.GlobalId, "IfcClass": e.is_a(), "Name": e.Name, SIMA: THEASI}, {})
    return apla


def _titlos(e: Any) -> str:
    return f"{e.is_a()} «{e.Name or ''}» {e.GlobalId}"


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


__all__ = [
    "DIAFANEIA_TZAMION",
    "KATALIXI",
    "MIN_ARNISIS",
    "TRIGONA_EXARTIMATON",
    "arnisou_theasi",
    "einai_theasi",
    "ftiaxe_theasi",
]
