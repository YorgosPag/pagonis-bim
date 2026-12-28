"""Εντολή `glb-koufomata`: ελαφρύ σχήμα στα κουφώματα των ορόφων, αναλυτικό σε χωριστό GLB (ΚΟΥΦ-GLB-02)."""

from __future__ import annotations

import argparse
import sys
from dataclasses import fields
from pathlib import Path
from typing import Any

from ..glb_koufomata import ANAFORA, EPIPEDO, Parametroi, efarmose

ONOMA = "glb-koufomata"
PERIGRAFI = (
    "ελαφρύ σχήμα στα κουφώματα κάθε ορόφου και το αναλυτικό σε χωριστό GLB, πριν από την κβάντιση (ΚΟΥΦ-GLB-02)"
)
_VOITHEIA = {
    "elaxista_trigona": "κομμάτι με τόσα τρίγωνα ή λιγότερα μένει όπως είναι",
    "akriveia_m": "πλέγμα της ένωσης πολυγώνων, σε μέτρα",
    "kleisimo_m": "σχισμές και προεξοχές ως το διπλάσιο πλάτος φεύγουν, σε μέτρα",
    "aplopoiisi_m": "απόκλιση του περιγράμματος, σε μέτρα",
    "trypa_m2": "μικρότερη τρύπα κλείνει, σε τετραγωνικά μέτρα",
    "kouti_m": "μέγιστη διαφορά του κουτιού, σε μέτρα",
    "silhoueta": "μέγιστη διαφορά σιλουέτας, ως μέρος του εμβαδού της",
    "m_ana_px": "μέτρα ανά pixel όπου η σελίδα αλλάζει σε αναλυτικό",
    "apoklisi_px": "μέγιστη απόκλιση στο επίπεδο του κουφώματος, σε pixel εκεί που αλλάζουν",
    "vathos_m": "μέγιστη απόκλιση στο πάχος, σε μέτρα",
}


def parser(sub: Any) -> argparse.ArgumentParser:
    g: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    g.add_argument("eisodos", help="φάκελος με montelo_3d_*.glb και montelo_3d_index.json, θέσεις float32")
    g.add_argument("exodos", help="νέος φάκελος (έξω από την είσοδο, ποτέ κάτω από public)")
    g.add_argument("--epipedo", default=EPIPEDO, help=f"επίπεδο (layer) των κουφωμάτων· προεπιλογή {EPIPEDO}")
    for f in fields(Parametroi):
        typos = int if isinstance(f.default, int) else float
        voitheia = f"{_VOITHEIA[f.name]}· προεπιλογή {f.default}"
        g.add_argument("--" + f.name.replace("_", "-"), type=typos, default=f.default, help=voitheia)
    return g


def trexe(a: argparse.Namespace) -> int:
    p = Parametroi(**{f.name: getattr(a, f.name) for f in fields(Parametroi)})
    try:
        anafora = efarmose(Path(a.eisodos), Path(a.exodos), epipedo=a.epipedo, p=p)
    except (OSError, ValueError, KeyError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    for fk, m in anafora["orofoi"].items():
        print(
            f"{fk}: τρίγωνα {m['trigona_prin']} → {m['trigona_meta']}, αναλυτικά χωριστά {m['trigona_konta']}, "
            f"ελαφριά {m['elafria']} από {m['kommatia']} κομμάτια, "
            f"μέγιστη απόκλιση {m['megisti_apoklisi_m'] * 1000:.1f} χιλ."
        )
        for logos, n in m["logoi"].items():
            print(f"   μένουν αναλυτικά {n}: {logos}")
    print(f"✓ {Path(a.exodos) / ANAFORA}")
    return 0
