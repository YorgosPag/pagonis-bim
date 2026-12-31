"""Γράψιμο του τρισδιάστατου DXF και της αναφοράς του."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from ezdxf import units
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.lldxf.validator import is_valid_table_name

from ..katopseis.ifc import sha256
from . import sxima
from .emfanisi import KRYFA, OUDETERO, Emfanisi, Ylika, diavase_xromata, elegxos_oraton, ftiaxe_layers, ftiaxe_opsi
from .montelo import PSETS, Montelo, Stoixeio, diavase
from .taftotita import megethos
from .theasi import DIAFANEIA_TZAMION, KATALIXI, TRIGONA_EXARTIMATON, ftiaxe_theasi
from .xdata import APPID, APPID_PSET, grapse_xdata
from .xdata import stoixeia as stoixeia_xdata

MEGISTO_ONOMA = 255


def dekto_onoma(s: str) -> bool:
    """Όνομα που το CAD δέχεται ως όνομα layer ή block."""
    return (
        bool(s.strip())
        and s == s.strip()
        and len(s) <= MEGISTO_ONOMA
        and "|" not in s  # το ezdxf το αφήνει για τα layers των XREF (αρχείο|layer), δικό μας όνομα δεν γίνεται
        and is_valid_table_name(s)
        and s.isprintable()
    )


def _elegxos_layers(mo: Montelo) -> None:
    """Layer που δεν γράφεται όπως είναι σταματά την εξαγωγή: το όνομα διορθώνεται στο μοντέλο, όχι στο DXF."""
    onomata = sorted({s.layer for s in mo.stoixeia})
    kaka = [f"«{o}» δεν το δέχεται το DXF" for o in onomata if not dekto_onoma(o)]
    n = Counter(o.casefold() for o in onomata)
    kaka += [f"«{o}» διαφέρει από άλλο layer μόνο σε κεφαλαία ή πεζά" for o in onomata if n[o.casefold()] > 1]
    if kaka:
        raise ValueError("ονόματα layer που αλλάζουν μόνο στο μοντέλο:\n  " + "\n  ".join(kaka))


def _polygrammi(xoros: Any, r: Any, p: sxima.Prisma, g: dict[str, Any]) -> Any:
    e = xoros.add_lwpolyline([(x, y) for x, y in list(r.coords)[:-1]], close=True, dxfattribs=g)
    e.dxf.elevation, e.dxf.thickness = p.z, p.ypsos
    return e


def _ontotita(
    d: Any, s: Stoixeio, g: dict[str, Any], blocks: set[str], ev: dict[str, list[str]]
) -> tuple[Any, tuple[float, ...]]:
    """(η μία οντότητα του στοιχείου, η αρχική της θέση)."""
    m = d.modelspace()
    if not s.prismata:
        v, t = sxima.kolla(s.plegma)
        e = m.add_mesh(dxfattribs=g)
        with e.edit_data() as q:
            q.vertices, q.faces = v.tolist(), t.tolist()
        return e, tuple(v.min(0).tolist())
    kykloi = [(r, p) for p in s.prismata for r in sxima.kykloi(p)]
    arxi, proto = kykloi[0]
    thesi = (*arxi.coords[0][:2], proto.z)
    if len(kykloi) == 1:
        return _polygrammi(m, arxi, proto, g), thesi
    onoma = s.onoma or ""
    if not dekto_onoma(onoma) or onoma.startswith("*"):
        ev["όνομα που δεν δέχεται το DXF για block, μπήκε ο GlobalId"].append(f"{s.klasi} «{onoma}» {s.gid}")
        onoma = s.gid
    elif onoma.casefold() in blocks:
        ev["ίδιο όνομα σε δύο blocks, μπήκε ο GlobalId"].append(f"{s.klasi} «{onoma}» {s.gid}")
        onoma = s.gid
    blocks.add(onoma.casefold())
    b = d.blocks.new(onoma, base_point=thesi)
    for i, (r, p) in enumerate(kykloi, 1):  # ταυτότητα και στα κομμάτια: το EXPLODE αφήνει μόνο αυτά
        grapse_xdata(_polygrammi(b, r, p, g), {"GlobalId": s.gid, "Part": f"{i}/{len(kykloi)}"}, {})
    return m.add_blockref(onoma, thesi, dxfattribs=g), thesi


def ftiaxe(mo: Montelo, sha: str, stoixeia: list[Stoixeio], ev: dict[str, list[str]]) -> Any:
    d = neo_dxf("R2018")
    d.units = units.M
    d.header["$LUNITS"], d.header["$MEASUREMENT"] = 2, 1
    for k, v in (("IFC", mo.arxeio.name), ("IFC sha256", sha), ("IFC schema", mo.sxima_ifc), ("Monades", "m")):
        d.header.custom_vars.append(k, v)
    d.appids.new(APPID)
    d.appids.new(APPID_PSET)
    ylika, emf = Ylika(d), {}
    for s in stoixeia:
        if s.emfanisi is None and s.klasi not in KRYFA:
            ev["χωρίς χρώμα, μπήκε ουδέτερο γκρι"].append(f"{s.klasi} «{s.onoma or ''}» {s.gid}")
        e = s.emfanisi or (None if s.klasi in KRYFA else Emfanisi(OUDETERO))
        emf[s.gid] = ylika.attribs(s.layer, s.idio.get("Material"), e)
    ftiaxe_layers(d, ((s.layer, emf[s.gid]) for s in stoixeia))
    blocks: set[str] = set()
    for s in stoixeia:
        e, thesi = _ontotita(d, s, emf[s.gid], blocks, ev)
        arxi = {
            "OriginalPosition": " ".join(f"{x:.6f}" for x in thesi),
            "OriginalSize": " ".join(f"{x:.6f}" for x in megethos(e) or ()),
            "OriginalLayer": s.layer,
            "OriginalHandle": str(e.dxf.handle),
        }
        exo = grapse_xdata(e, s.idio | arxi, s.psets)
        if exo:
            ev["Pset που δεν χωρά στα XDATA"].append(f"{s.klasi} «{s.onoma or ''}» {s.gid}: {', '.join(exo)}")
    if stoixeia:
        a = np.vstack([s.plegma[0].min(0) for s in stoixeia]).min(0)
        b = np.vstack([s.plegma[0].max(0) for s in stoixeia]).max(0)
        ftiaxe_opsi(d, a, b)
    elegxos_oraton(((stoixeia_xdata(e).get("IfcClass"), e.dxf.layer) for e in d.modelspace()), d)
    return d


def exagage(
    ifc: Path,
    fakelos: Path,
    *,
    nimata: int | None = None,
    psets: Sequence[str] = PSETS,
    xromata: Path | None = None,
    diafaneia_tzamion: float = DIAFANEIA_TZAMION,
    trigona_exartimaton: int = TRIGONA_EXARTIMATON,
    force: bool = False,
) -> dict[str, Any]:
    """Γράφει `<ifc>_3D.dxf` για επεξεργασία, το αρχείο θέασης και `<ifc>_3D.json`. Επιστρέφει την αναφορά."""
    exodoi = [fakelos / f"{ifc.stem}{x}" for x in ("_3D.dxf", KATALIXI, "_3D.json")]
    if not force and (y := [p.name for p in exodoi if p.exists()]):
        raise ValueError(f"υπάρχουν ήδη: {', '.join(y)} (--force για αντικατάσταση)")
    sha = sha256(ifc)
    egk = diavase_xromata(xromata, sha) if xromata else {}
    mo = diavase(ifc, nimata, psets, egk)
    _elegxos_layers(mo)
    ev = mo.evrimata
    d = ftiaxe(mo, sha, mo.stoixeia, ev)
    th, ev_theasis = ftiaxe_theasi(mo, sha, egk, nimata, diafaneia_tzamion, trigona_exartimaton)
    ev |= ev_theasis
    morfes = Counter(
        ("πλέγμα", "περίγραμμα με ύψος", "block")[min(2, sum(len(sxima.kykloi(p)) for p in s.prismata))]
        for s in mo.stoixeia
    )
    anafora = {
        "ekdosi": 1,
        "ifc": {"arxeio": ifc.name, "sha256": sha, "sxima": mo.sxima_ifc},
        "monades": "m",
        "psets": list(psets),
        "layers": {
            "pigi": dict(Counter(s.layer_pigi for s in mo.stoixeia)),
            "plithos": dict(sorted(Counter(s.layer for s in mo.stoixeia).items())),
        },
        "xromata": {"arxeio": xromata.name, "sha256": sha256(xromata)} if xromata else None,
        "krymmena": sum(s.klasi in KRYFA for s in mo.stoixeia),
        "ontotites": len(mo.stoixeia),
        "morfes": dict(sorted(morfes.items())),
        "ana_orofo": dict(sorted(Counter(s.orofos or "χωρίς όροφο" for s in mo.stoixeia).items())),
        "meri_ston_gonea": mo.meri,
        "evrimata": {k: v for k, v in sorted(ev.items()) if v},
    }
    fakelos.mkdir(parents=True, exist_ok=True)
    prosorina = [p.with_name(p.name + ".tmp") for p in exodoi]
    for k, x, t, p in zip(("dxf", "theasi"), (d, th), prosorina, exodoi, strict=False):
        x.saveas(t)
        anafora[k] = {"arxeio": p.name, "sha256": sha256(t), "ontotites": len(x.modelspace())}
    prosorina[2].write_text(json.dumps(anafora, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for t, p in zip(prosorina, exodoi, strict=True):
        t.replace(p)
    return anafora
