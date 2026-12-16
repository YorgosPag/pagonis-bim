"""Μέσα σε `blender -b` ΧΩΡΙΣ --factory-startup (BLD-07): καμία online πρόσβαση, καμία αυτόματη ενημέρωση.

- `system.use_online_access = False` (Preferences → System → Allow Online Access)
- κάθε αποθετήριο extensions με απομακρυσμένη διεύθυνση (π.χ. extensions.blender.org): απενεργοποιημένο και χωρίς
  συγχρονισμό στην εκκίνηση. Τα τοπικά (user_default, όπου ζει το Bonsai, και system) μένουν όπως είναι.
- αποθήκευση των ρυθμίσεων (φορητό: portable\\config\\userpref.blend).

Με `-- --elegxos`: ΜΟΝΟ ανάγνωση, τίποτα δεν αλλάζει (για τη δοκιμή). Τυπώνει μία γραμμή «XORIS_ONLINE {json}» και
επιστρέφει 0 μόνο αν όλα είναι κλειστά. Κλήση: `pagonis_bim.blender.runner.trexe_script(..., factory_startup=False)`.
"""

from __future__ import annotations

import json
import sys
from typing import Any

import bpy


def katastasi() -> dict[str, Any]:
    p = bpy.context.preferences
    return {
        "use_online_access": bool(p.system.use_online_access),
        "online_access": bool(bpy.app.online_access),
        "apothetiria": [
            {
                "onoma": r.name,
                "module": r.module,
                "energo": bool(r.enabled),
                "apomakrysmeno": bool(r.use_remote_url),
                "sygxronismos_ekkinisis": bool(r.use_sync_on_startup),
            }
            for r in p.extensions.repos
        ],
        "bonsai_energo": "bl_ext.user_default.bonsai" in {a.module for a in p.addons},
    }


def kleisto(k: dict[str, Any]) -> bool:
    """Όλα κλειστά: καμία online πρόσβαση, κανένα ενεργό ή συγχρονιζόμενο απομακρυσμένο αποθετήριο."""
    return (
        not k["use_online_access"]
        and not k["online_access"]
        and not any(a["apomakrysmeno"] and (a["energo"] or a["sygxronismos_ekkinisis"]) for a in k["apothetiria"])
    )


def kleise() -> None:
    p = bpy.context.preferences
    p.system.use_online_access = False
    for r in p.extensions.repos:
        if r.use_remote_url:
            r.use_sync_on_startup = False
            r.enabled = False
    bpy.ops.wm.save_userpref()


def main(argv: list[str]) -> int:
    orismata = argv[argv.index("--") + 1 :] if "--" in argv else []
    if "--elegxos" not in orismata:
        kleise()
    k = katastasi()
    print("XORIS_ONLINE " + json.dumps(k, ensure_ascii=False), flush=True)
    return 0 if kleisto(k) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
