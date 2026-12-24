"""ΚΟΥΦ-ΟΠΗ-01 (#357): κούφωμα ↔ οπή ↔ φορέας από το IFC (Κ-099).

Κάθε κούφωμα (IfcDoor / IfcWindow) γεμίζει μία οπή (IfcRelFillsElement: κούφωμα → IfcOpeningElement) και η οπή
κόβει έναν φορέα (IfcRelVoidsElement: οπή → τοίχος / πλάκα). Έτσι το κάνουν Revit, ArchiCAD και ο κανόνας του Solibri
«Door/Window must fill an opening». Βάση: ISO 16739-1:2024 (IFC 4.3).

Ο έλεγχος αναφέρει:
- `koufoma_xoris_opi`: κούφωμα χωρίς IfcRelFillsElement·
- `opi_xoris_forea`: οπή χωρίς IfcRelVoidsElement·
- `opi_xoris_koufoma`: οπή που δεν τη γεμίζει τίποτα (πληροφορία: οι διελεύσεις σωλήνων είναι τέτοιες)·
- `ektos_orion`: κούφωμα που βγαίνει από το ορθογώνιο (AABB) της οπής του πάνω από την ανοχή.

Κούφωμα είναι το «σύνολο»: ένα IfcDoor / IfcWindow που μαζεύει μέρη (IfcRelAggregates) ελέγχεται ως ένα, με τη
γεωμετρία των μερών του· IfcDoor / IfcWindow που είναι μέρος άλλου κουφώματος δεν ελέγχεται χωριστά.
Το IFC μόνο διαβάζεται. Ντετερμινιστικό: σταθερή σειρά, καμία ώρα μέσα στο αποτέλεσμα.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element

ARXEIO = "koufomata_opes.json"
KLASEIS = ("IfcDoor", "IfcWindow")
# ΠΑΡ-01: ανοχή ορίων κουφώματος ↔ οπής. Πηγή: χωρίς πηγή (τιμή του εισιτηρίου #357, όπως οι ανοχές συγκρούσεων).
ANOXI_XIL = 5.0

KOUFOMA_XORIS_OPI = "koufoma_xoris_opi"
OPI_XORIS_FOREA = "opi_xoris_forea"
OPI_XORIS_KOUFOMA = "opi_xoris_koufoma"
EKTOS_ORION = "ektos_orion"

# τα stubs του ifcopenshell δεν δίνουν τύπους στις οντότητες: όπως στο `anaptygmata`, ως Any
_geom: Any = ifcopenshell.geom
_el: Any = ifcopenshell.util.element

Orio = tuple[tuple[float, float, float], tuple[float, float, float]]


def einai_koufoma(e: Any) -> bool:
    """IfcDoor / IfcWindow που δεν είναι μέρος άλλου IfcDoor / IfcWindow (το «σύνολο» μετρά ως ένα)."""
    if not any(e.is_a(k) for k in KLASEIS):
        return False
    goneas = _el.get_aggregate(e)
    return goneas is None or not any(goneas.is_a(k) for k in KLASEIS)


def syndesi(e: Any) -> tuple[str | None, str | None]:
    """(GlobalId οπής, GlobalId φορέα) του κουφώματος (IfcRelFillsElement, IfcRelVoidsElement)· None όπου λείπει."""
    opi = _el.get_filled_void(e)
    if opi is None:
        return None, None
    foreas = _el.get_voided_element(opi)
    return opi.GlobalId, (foreas.GlobalId if foreas is not None else None)


def _rythmiseis() -> Any:
    s = _geom.settings()
    s.set("use-world-coords", True)
    return s


def _orio_enos(rythm: Any, e: Any) -> Orio | None:
    if e.Representation is None:
        return None
    try:
        g = _geom.create_shape(rythm, e).geometry
    except RuntimeError:
        return None
    v = g.verts
    if not v:
        return None
    xs, ys, zs = v[0::3], v[1::3], v[2::3]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def orio(rythm: Any, e: Any) -> Orio | None:
    """AABB σε μ. (παγκόσμιες συντεταγμένες) του στοιχείου, ή της ένωσης των μερών του όταν δεν έχει δική του."""
    o = _orio_enos(rythm, e)
    if o is not None:
        return o
    ola = [x for m in _el.get_decomposition(e) if (x := _orio_enos(rythm, m)) is not None]
    if not ola:
        return None
    return (
        (min(a[0][0] for a in ola), min(a[0][1] for a in ola), min(a[0][2] for a in ola)),
        (max(a[1][0] for a in ola), max(a[1][1] for a in ola), max(a[1][2] for a in ola)),
    )


def yperbasi_xil(koufoma: Orio, opi: Orio) -> float:
    """Πόσο (χιλ.) βγαίνει το AABB του κουφώματος έξω από της οπής, στη χειρότερη πλευρά· 0 αν είναι μέσα."""
    d = 0.0
    for i in range(3):
        d = max(d, opi[0][i] - koufoma[0][i], koufoma[1][i] - opi[1][i])
    return round(d * 1000.0, 1)


def elegxos(ifc: Path, *, anoxi_xil: float = ANOXI_XIL) -> dict[str, Any]:
    """Ο έλεγχος σε ένα IFC· επιστρέφει το αποτέλεσμα (dict, έτοιμο για JSON)."""
    if anoxi_xil < 0:
        raise ValueError("η ανοχή πρέπει να είναι ≥ 0 χιλ.")
    data = Path(ifc).read_bytes()
    model: Any = ifcopenshell.open(str(ifc))
    rythm = _rythmiseis()

    koufomata: list[dict[str, Any]] = []
    for e in sorted((x for k in KLASEIS for x in model.by_type(k)), key=lambda x: x.GlobalId):
        if not einai_koufoma(e):
            continue
        opi_gid, foreas_gid = syndesi(e)
        provlimata: list[str] = []
        yperbasi: float | None = None
        if opi_gid is None:
            provlimata.append(KOUFOMA_XORIS_OPI)
        else:
            if foreas_gid is None:
                provlimata.append(OPI_XORIS_FOREA)
            ok, oo = orio(rythm, e), orio(rythm, model.by_guid(opi_gid))
            if ok is not None and oo is not None:
                yperbasi = yperbasi_xil(ok, oo)
                if yperbasi > anoxi_xil:
                    provlimata.append(EKTOS_ORION)
        koufomata.append(
            {
                "gid": e.GlobalId,
                "ifc": e.is_a(),
                "onoma": e.Name,
                "tag": getattr(e, "Tag", None),
                "opi": opi_gid,
                "foreas": foreas_gid,
                "yperbasi_xil": yperbasi,
                "provlimata": provlimata,
            }
        )

    opes: list[dict[str, Any]] = []
    for o in sorted(model.by_type("IfcOpeningElement"), key=lambda x: x.GlobalId):
        foreas = _el.get_voided_element(o)
        gemizei = sorted(r.RelatedBuildingElement.GlobalId for r in (o.HasFillings or []))
        provlimata = [] if foreas is not None else [OPI_XORIS_FOREA]
        if not gemizei:
            provlimata.append(OPI_XORIS_KOUFOMA)
        opes.append(
            {
                "gid": o.GlobalId,
                "onoma": o.Name,
                "foreas": foreas.GlobalId if foreas is not None else None,
                "foreas_ifc": foreas.is_a() if foreas is not None else None,
                "gemizei": gemizei,
                "provlimata": provlimata,
            }
        )

    def plithos(lista: list[dict[str, Any]], p: str) -> int:
        return sum(p in x["provlimata"] for x in lista)

    lathi = sum(bool(k["provlimata"]) for k in koufomata) + plithos(opes, OPI_XORIS_FOREA)
    return {
        "v": 1,
        "ergaleio": "pagonis_bim koufomata-opes (ΚΟΥΦ-ΟΠΗ-01, #357)",
        "protypo": "ISO 16739-1:2024 (IFC 4.3): IfcRelFillsElement, IfcRelVoidsElement",
        "pigi_ifc": {"arxeio": Path(ifc).name, "sha256": hashlib.sha256(data).hexdigest()},
        "parametroi": {"anoxi_xil": anoxi_xil, "pigi_anoxis": "χωρίς πηγή (εισιτήριο #357)"},
        "synolo": {
            "koufomata": len(koufomata),
            "me_opi": sum(k["opi"] is not None for k in koufomata),
            KOUFOMA_XORIS_OPI: plithos(koufomata, KOUFOMA_XORIS_OPI),
            EKTOS_ORION: plithos(koufomata, EKTOS_ORION),
            "opes": len(opes),
            OPI_XORIS_FOREA: plithos(opes, OPI_XORIS_FOREA),
            OPI_XORIS_KOUFOMA: plithos(opes, OPI_XORIS_KOUFOMA),
            "lathi": lathi,
        },
        "koufomata": koufomata,
        "opes": opes,
    }


def grapse(apotelesma: dict[str, Any], fakelos: Path) -> Path:
    """Γράφει το `koufomata_opes.json` (UTF-8, LF) στον φάκελο."""
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_text(json.dumps(apotelesma, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return p
