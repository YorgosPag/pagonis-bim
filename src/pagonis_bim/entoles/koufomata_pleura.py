"""Εντολή `koufomata-pleura`: το πηχάκι κάθε κουφώματος είναι στην πλευρά του κλειστού χώρου.

Λογική στο ``pagonis_bim.koufomata.pleura``. Τα IFC μόνο διαβάζονται.
Κωδικοί εξόδου: 0 καθαρό · 1 κούφωμα ανάποδα · 2 σφάλμα εισόδου / εξόδου.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import ifcopenshell

from ..ifc_koina import sha256_arxeiou
from ..koufomata.pleura import ANAPODA, APOSTASI, ASAFES, XORIS_XORO, elegxos

ONOMA = "koufomata-pleura"
PERIGRAFI = "κουφώματα ανάποδα: το πηχάκι δεν είναι στην πλευρά του κλειστού χώρου"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("exodos", help="αρχείο αναφοράς .json")
    p.add_argument("ifc", nargs="+", help="μοντέλα .ifc (μόνο ανάγνωση)")
    p.add_argument("--apostasi", type=float, default=APOSTASI, help="μ. από την κάσα ως το σημείο που ψάχνει χώρο")
    return p


def trexe(a: argparse.Namespace) -> int:
    exodos = Path(a.exodos)
    try:
        if exodos.suffix.lower() != ".json":
            raise ValueError("η αναφορά γράφεται σε αρχείο .json")
        d = []
        for t in map(Path, a.ifc):
            k = elegxos(ifcopenshell.open(str(t)), apostasi=a.apostasi)
            d.append({"arxeio": t.name, "sha256": sha256_arxeiou(t), "apostasi": a.apostasi, "koufomata": k})
        exodos.parent.mkdir(parents=True, exist_ok=True)
        exodos.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    except (OSError, ValueError, RuntimeError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    anapoda = 0
    for m in d:
        s = Counter(x["apotelesma"] for x in m["koufomata"])
        anapoda += s[ANAPODA]
        print(f"{ONOMA}: {m['arxeio']} · " + " · ".join(f"{k} {v}" for k, v in s.most_common()))
        for x in m["koufomata"]:
            if x["apotelesma"] == ANAPODA:
                print(f"  ✗ {x['onoma']} ({x['GlobalId']}): πηχάκι προς {x['pichaki'] or 'έξω'}, μέσα {x['apenanti']}")
            elif x["apotelesma"] in (XORIS_XORO, ASAFES):
                print(f"  ! {x['onoma']} ({x['GlobalId']}): {x['apotelesma']}")
    return 1 if anapoda else 0
