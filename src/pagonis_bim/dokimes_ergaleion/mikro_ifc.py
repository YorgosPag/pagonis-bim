"""Μικρό IFC 4.3 για τη δοκιμή εγκατάστασης (BLD-02 γ): έργο, οικόπεδο, κτίριο, όροφος, ένας τοίχος.

Τρέχει ΧΩΡΙΣ αλλαγή και μέσα στο `blender -b` και στο `.venv` (εξαρτάται μόνο από το ifcopenshell), ώστε τα δύο
αποτελέσματα να συγκρίνονται byte προς byte:
  - GlobalId ντετερμινιστικά (uuid5 από σταθερό όνομα), όχι τυχαία·
  - σταθερή χρονοσφραγίδα στην κεφαλίδα.

Χρήση:
  python -m pagonis_bim.dokimes_ergaleion.mikro_ifc <έξοδος.ifc>
  blender.exe -b --factory-startup --python mikro_ifc.py -- <έξοδος.ifc>
"""

from __future__ import annotations

import hashlib
import json
import sys
import uuid
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.guid
import ifcopenshell.validate

SCHEMA = "IFC4X3_ADD2"
XRONOSFRAGIDA = "2026-12-16T00:00:00"
_NS = uuid.UUID("6f1c2a52-6b1e-4d0b-9a57-2f5f4b0c0001")  # σταθερός χώρος ονομάτων για τα GlobalId


def _guid(onoma: str) -> str:
    return ifcopenshell.guid.compress(uuid.uuid5(_NS, onoma).hex)


def ftiaxe(diadromi: Path) -> Path:
    """Γράφει το μικρό IFC 4.3 και επιστρέφει τη διαδρομή του."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="BLD-02 dokimi")
    monades = ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    # το api τις δίνει σε σειρά συνόλου (set), που αλλάζει από εκτέλεση σε εκτέλεση → σταθερή σειρά
    monades.Units = sorted(monades.Units, key=lambda u: u.id())
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    oikopedo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="Oikopedo")
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="Ktirio")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="Isogeio")
    ifcopenshell.api.aggregate.assign_object(f, products=[oikopedo], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=oikopedo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)

    toixos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", predefined_type="STANDARD", name="Toixos 01")
    ifcopenshell.api.spatial.assign_container(f, products=[toixos], relating_structure=orofos)
    ifcopenshell.api.geometry.edit_object_placement(f, product=toixos)
    # τιμές σε SI (m)· το api τις γράφει στη μονάδα του αρχείου (mm) → 5000 × 200 × 3000
    anaparastasi = ifcopenshell.api.geometry.add_wall_representation(
        f, context=soma, length=5.0, height=3.0, thickness=0.2
    )
    ifcopenshell.api.geometry.assign_representation(f, product=toixos, representation=anaparastasi)

    for inst in f.by_type("IfcRoot"):
        inst.GlobalId = _guid(f"{inst.is_a()}:{inst.Name or ''}:{inst.id()}")
    f.header.file_name.time_stamp = XRONOSFRAGIDA
    f.header.file_name.name = "mikro_ifc.ifc"

    diadromi = Path(diadromi)
    diadromi.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(diadromi))
    return diadromi


def elegxos(diadromi: Path) -> dict[str, Any]:
    """ifcopenshell.validate (σχήμα + κανόνες EXPRESS) και αποτύπωμα περιεχομένου."""
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(str(diadromi), logger, express_rules=True)
    f = ifcopenshell.open(str(diadromi))
    return {
        "arxeio": str(diadromi),
        "schema": f.schema_identifier,
        "sfalmata": logger.statements,
        "sha256": hashlib.sha256(Path(diadromi).read_bytes()).hexdigest(),
        "ontotites": len(list(f)),
        "toixoi": len(f.by_type("IfcWall")),
        "ifcopenshell": ifcopenshell.version,
        "python": sys.version.split()[0],
    }


def main(argv: list[str]) -> int:
    # μέσα στο Blender τα ορίσματα του script είναι ό,τι ακολουθεί το «--»
    argv = argv[argv.index("--") + 1 :] if "--" in argv else argv[1:]
    if len(argv) != 1:
        print("χρήση: mikro_ifc.py <έξοδος.ifc>", file=sys.stderr)
        return 2
    apotelesma = elegxos(ftiaxe(Path(argv[0])))
    print("MIKRO_IFC " + json.dumps(apotelesma, ensure_ascii=False))
    return 0 if not apotelesma["sfalmata"] else 1


if __name__ == "__main__":
    code = main(sys.argv)
    if "bpy" in sys.modules:  # στο blender -b το sys.exit δεν περνά τον κωδικό χωρίς --python-exit-code
        sys.stdout.flush()
    sys.exit(code)
