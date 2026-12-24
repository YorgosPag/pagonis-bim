"""Εντολή `anelkystiras-freatio`: μετρά το φρεάτιο από το IFC και κρατά τους τύπους που χωρούν (ΑΝΕΛ-01, #348)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..anelkystiras.epilogi import epilogi
from ..anelkystiras.freatio import metrisi
from ..anelkystiras.katalogos import fortose, parametroi, typoi

ONOMA = "anelkystiras-freatio"
PERIGRAFI = "Μέτρηση φρεατίου ανελκυστήρα από το IFC και τύποι του καταλόγου που χωρούν (ΑΝΕΛ-01, #348)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p = parametroi()
    g: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    g.add_argument("ifc", help="το IFC του έργου (μόνο διάβασμα)")
    g.add_argument("--katalogos", type=Path, help="κατάλογος τύπων (προεπιλογή: KLEEMANN του πακέτου)")
    g.add_argument("--taxytita", type=float, default=p["taxytita_ms"], help="ταχύτητα m/s")
    g.add_argument("--ypsos-thalamou", type=int, default=p["ypsos_thalamou_mm"], help="ύψος θαλάμου CH σε mm")
    g.add_argument("--typos-anaforas", default=p["typos_anaforas"], help="id τύπου αναφοράς")
    g.add_argument("--apolixi-max", type=float, default=p["apolixi_max_mm"], help="όριο απόληξης σε mm (ΝΟΚ)")
    g.add_argument("--prothema", nargs="+", default=p["prothemata_freatiou"], help="προθέματα στοιχείων φρεατίου")
    g.add_argument("--prothema-portas", default=p["prothema_portas"], help="πρόθεμα θυρών ορόφου")
    g.add_argument(
        "--klaseis", nargs="+", default=p["klaseis_empodion"], help="κλάσεις IFC που κλείνουν το φρεάτιο (εμπόδια)"
    )
    g.add_argument("--json", type=Path, help="αναφορά JSON (ίδιο IFC ⇒ ίδια bytes)")
    return g


def anafora(ifc: Path, a: argparse.Namespace) -> dict[str, Any]:
    import ifcopenshell

    f: Any = ifcopenshell.open(str(ifc))
    fr = metrisi(
        f,
        list(a.prothema),
        a.prothema_portas,
        float(parametroi()["ypsos_metrisis_pano_apo_porta_mm"]),
        tuple(a.klaseis),
    )
    kat = fortose(a.katalogos)
    ap = epilogi(fr, typoi(kat, a.taxytita, a.ypsos_thalamou), a.typos_anaforas, a.apolixi_max)
    return {
        "ifc_sha256": hashlib.sha256(ifc.read_bytes()).hexdigest(),
        "kataskevastis": kat["kataskevastis"],
        "taxytita_ms": a.taxytita,
        "ypsos_thalamou_mm": a.ypsos_thalamou,
        "apolixi_max_mm": a.apolixi_max,
        "freatio": fr.se_dict(),
        "epilogi": asdict(ap),
    }


def trexe(a: argparse.Namespace) -> int:
    try:
        d = anafora(Path(a.ifc), a)
    except (OSError, ValueError, RuntimeError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    fr, ep = d["freatio"], d["epilogi"]
    print(
        f"φρεάτιο W×D {fr['W_mm']:.0f}×{fr['D_mm']:.0f} mm · θύρα {fr['pleura_portas']} · "
        f"{len(fr['staseis'])} στάσεις · διαδρομή {fr['diadromi_mm']:.0f} · pit {fr['pit_mm']} · "
        f"headroom {fr['headroom_mm']} · απόληξη {fr['apolixi_mm']} ({fr['orofos_apolixis']})"
    )
    for s in fr["simeioseis"]:
        print(f"  σημ.: {s}")
    print(f"χωρούν {len(ep['xorane'])} τύποι· προεπιλογή: {ep['proepilogi'] or '—'}")
    for ev in ep["evrimata"]:
        print(f"  εύρημα: {ev}")
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0 if ep["proepilogi"] else 1
