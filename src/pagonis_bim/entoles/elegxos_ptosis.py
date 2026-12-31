"""Εντολή `elegxos-ptosis`: πού μπορεί να πέσει κανείς από βατή στάθμη (ΚτΚ, ΦΕΚ Β΄ 3985/2023, άρθρο 13).

Λογική στο ``pagonis_bim.ptosi``. Τα IFC μόνο διαβάζονται.
Κωδικοί εξόδου: 0 καθαρό · 1 με σημείο πτώσης, οριακό ή στοιχείο που δεν διαβάστηκε · 2 σφάλμα εισόδου / εξόδου.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..ifc_koina import sha256_arxeiou
from ..ptosi.apo_ifc import ektelesi
from ..ptosi.parametroi import chorise, diavase

ONOMA = "elegxos-ptosis"
PERIGRAFI = "σημεία πτώσης: βατή στάθμη χωρίς προστασία, κενό ή χαμηλό στηθαίο (ΚτΚ άρθρο 13)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("exodos", help="αρχείο αναφοράς .json")
    p.add_argument("ifc", nargs="+", help="όλα τα κτίρια του έργου: μοντέλο.ifc ή ΟΝΟΜΑ=μοντέλο.ifc (μόνο ανάγνωση)")
    p.add_argument("--kanones", help="κανόνες έργου .json: παράμετροι με πηγή και δεκτά σημεία")
    p.add_argument("--apothiki", help="αρχείο .sqlite με έτοιμα πλέγματα (εκτός git): ξαναδιαβάζεται μόνο ό,τι άλλαξε")
    return p


def _montelo(t: str) -> tuple[str, Path]:
    onoma, _, arxeio = t.rpartition("=")
    p = Path(arxeio)
    return onoma or p.stem, p


def trexe(a: argparse.Namespace) -> int:
    exodos = Path(a.exodos)
    try:
        if exodos.suffix.lower() != ".json":
            raise ValueError("η αναφορά γράφεται σε αρχείο .json")
        montela = [_montelo(t) for t in a.ifc]
        if len({n for n, _ in montela}) != len(montela):
            raise ValueError("δύο μοντέλα με το ίδιο όνομα· δώσε ΟΝΟΜΑ=μοντέλο.ifc")
        par, dekta = diavase(Path(a.kanones) if a.kanones else None)
        piges = {n: {"arxeio": p.name, "sha256": sha256_arxeiou(p)} for n, p in montela}
        anoixta = [(n, ifcopenshell.open(str(p))) for n, p in montela]
        timi = {k: v["timi"] for k, v in par.items()}
        r = ektelesi(anoixta, timi, Path(a.apothiki) if a.apothiki else None)
        ok: list[Any] = []
        axrista = dekta
        for k in ("kena", "koufomata", "oriaka"):
            r[k], nea, xoris = chorise(r[k], dekta)
            ok += nea
            axrista = [x for x in axrista if x in xoris]
        d = {"piges": piges, "parametroi": par, **r, "dekta": ok, "dekta_xoris_simeio": axrista}
        exodos.parent.mkdir(parents=True, exist_ok=True)
        exodos.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    except (OSError, ValueError, RuntimeError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    leipoun = sum(len(v) for v in r["den_diavastikan"].values())
    print(
        f"{ONOMA}: σημεία πτώσης {len(r['kena'])} · μόνο με ανοιχτό κούφωμα {len(r['koufomata'])}"
        f" · οριακά {len(r['oriaka'])} · δεκτά {len(ok)} · δεν διαβάστηκαν {leipoun} · {exodos}"
    )
    for x in r["kena"]:
        print(f"  ✗ {x['ktirio']} {x['orofos']} {x['horos']}: {x['leipei']}, {x['platos']:.2f} μ. στο {x['apo']}")
    return 1 if r["kena"] or r["oriaka"] or leipoun else 0
