"""Εντολή `anelkystiras-porta`: παραμετρική πόρτα ορόφου ανελκυστήρα σε ΝΕΟ IFC (ΑΝΕΛ-ΠΟΡΤΑ-01, #508)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

import ifcopenshell

from .. import arthrosi_koina as ak
from ..anelkystiras import porta as P
from ..anelkystiras.katalogos import parametroi

ONOMA = "anelkystiras-porta"
PERIGRAFI = "Πόρτα ορόφου ανελκυστήρα: τύπος, φύλλα, φορά, έλεγχος χώρου στο φρεάτιο και ΝΕΟ IFC (ΑΝΕΛ-ΠΟΡΤΑ-01, #508)"

_DIASTASEIS = (
    ("pachos_fyllou_mm", "--pachos-fyllou", "πάχος φύλλου (mm)"),
    ("keno_epipedon_mm", "--keno-epipedon", "κενό ανάμεσα στα επίπεδα των φύλλων (mm)"),
    ("epikalypsi_mm", "--epikalypsi", "επικάλυψη φύλλων και παρειάς (mm)"),
    ("keno_plagio_mm", "--keno-plagio", "κενό ως τον πλάγιο τοίχο / το πλατύσκαλο (mm)"),
    ("elaxisti_pareia_mm", "--elaxisti-pareia", "ελάχιστη παρειά για τη μετατοπισμένη πόρτα (mm)"),
    ("gonia_deg", "--gonia", "γωνία ανοίγματος της ανοιγόμενης (μοίρες)"),
)


def parser(sub: Any) -> argparse.ArgumentParser:
    g: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    g.add_argument("ifc", type=Path, help="το IFC (μόνο ανάγνωση)")
    g.add_argument("exodos", type=Path, nargs="?", help="το νέο IFC· χωρίς αυτό: μόνο μέτρηση και πίνακας")
    g.add_argument("--typos", choices=sorted(P.TYPOI), help="τύπος (προεπιλογή: porta_typos)")
    g.add_argument("--fylla", type=int, help="αριθμός φύλλων (προεπιλογή: porta_fylla ή η πρώτη τιμή του τύπου)")
    g.add_argument("--fora", choices=sorted(P.FORES), help="φορά κοιτώντας από τον όροφο (όχι στην κεντρική)")
    g.add_argument(
        "--eksairesi",
        action="append",
        default=[],
        metavar="ΣΤΑΣΗ=τύπος[:φύλλα[:φορά]]",
        help="άλλη επιλογή για μία στάση (όροφος ή όνομα θύρας)· επαναλαμβάνεται",
    )
    g.add_argument("--anoigma", type=float, help="καθαρό άνοιγμα (mm) για όλες τις στάσεις (προεπιλογή: μέτρηση)")
    g.add_argument("--ypsos", type=float, help="καθαρό ύψος (mm) για όλες τις στάσεις (προεπιλογή: μέτρηση)")
    for _k, opt, voithia in _DIASTASEIS:
        g.add_argument(opt, type=float, help=voithia)
    g.add_argument("--prothema-portas", help="πρόθεμα ονόματος των θυρών ορόφου (προεπιλογή: prothema_portas)")
    g.add_argument("--json", type=Path, help="αναφορά JSON (με έξοδο: προεπιλογή <έξοδος>.porta.json)")
    g.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας εξόδου / αναφοράς")
    return g


def _epilogi(a: argparse.Namespace, par: dict[str, Any]) -> P.Epilogi:
    typos = a.typos or par["porta_typos"]
    if a.fylla is not None:
        n = a.fylla
    elif typos == par["porta_typos"]:
        n = int(par["porta_fylla"])
    else:
        n = P.TYPOI[typos][0]
    fora = None if typos == "kentriki" else (a.fora or par["porta_fora"])
    ep = P.Epilogi(typos, n, fora)
    lathi = ep.lathi()
    if lathi:
        raise ValueError("; ".join(lathi))
    return ep


def _grapse_json(p: Path, d: dict[str, Any]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def trexe(a: argparse.Namespace) -> int:
    ifc = Path(a.ifc)
    exodos = Path(a.exodos) if a.exodos is not None else None
    anafora = a.json if a.json is not None else (ak.arxeio_anaforas(exodos, "porta") if exodos else None)
    try:
        if exodos is not None and anafora is not None:
            ak.elegxos_exodou(ifc, exodos, anafora, a.force)
        par = parametroi()
        geniki = _epilogi(a, par)
        eksaireseis = dict(P.anagnosi_eksairesis(x, geniki) for x in a.eksairesi)
        d = P.me_allages(P.Diastaseis.apo(par), **{k: getattr(a, k_opt(opt)) for k, opt, _ in _DIASTASEIS})
        f = ifcopenshell.open(str(ifc))
        xoris_geometria: list[str] = []
        staseis = P.metrisi_portes(f, a.prothema_portas or par["prothema_portas"], d, xoris_geometria)
        agnostes = set(eksaireseis) - {s.orofos for s in staseis} - {s.porta for s in staseis}
        if agnostes:
            raise ValueError(f"εξαίρεση για άγνωστη στάση: {sorted(agnostes)}")
        epiloges = [(s, *P.epilogi_stasis(geniki, eksaireseis, s)) for s in staseis]
        pinakes = {
            s.orofos: P.pinakas(a.anoigma if a.anoigma is not None else s.anoigma_mm, s.xoros, d) for s in staseis
        }
        res = P.grapse_portes(f, epiloges, d, str(par["porta_arthrosi_leitourgia"]), a.anoigma, a.ypsos)
        res.evrimata = (
            xoris_geometria + res.evrimata + P.simfonia_thalamou(f, res.staseis, str(par["porta_leitourgia"]))
        )
    except (OSError, ValueError, RuntimeError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    for s in staseis:
        print(
            f"{s.orofos}: άνοιγμα {s.anoigma_mm:.0f} × {s.ypsos_mm:.0f} mm · αριστερά {s.xoros.aristera} · "
            f"δεξιά {s.xoros.dexia} · πλατύσκαλο {s.xoros.platyskalo}" + "".join(f" · {x}" for x in s.simeioseis)
        )
    if exodos is not None:
        exodos.parent.mkdir(parents=True, exist_ok=True)
        f.write(str(exodos))
        print(f"πόρτα {geniki.keimeno()} σε {len(staseis)} στάσεις → {exodos}")
    for ev in res.evrimata:
        print(f"  εύρημα: {ev}")
    for sm in res.simeioseis:
        print(f"  σημείωση: {sm}")
    if anafora is not None:
        _grapse_json(
            anafora,
            {
                "ifc_sha256": hashlib.sha256(ifc.read_bytes()).hexdigest(),
                "exodos_sha256": hashlib.sha256(exodos.read_bytes()).hexdigest() if exodos is not None else None,
                "epilogi": geniki.keimeno(),
                "diastaseis": asdict(d),
                "staseis": res.staseis,
                "pinakas": pinakes,
                "evrimata": res.evrimata,
                "simeioseis": res.simeioseis,
            },
        )
    return 1 if res.leipei_xoros or xoris_geometria else 0


def k_opt(opt: str) -> str:
    """«--pachos-fyllou» → «pachos_fyllou» (το όνομα του ορίσματος στο Namespace)."""
    return opt.lstrip("-").replace("-", "_")
