"""ΗΛΕ-02 (#373, φάση 2α): πρόταση ηλεκτρολογικών σημείων ΑΠΟ ΤΑ ΕΠΙΠΛΑ του IFC (μόνο ανάγνωση).

Ο πίνακας κανόνων (έπιπλο → σημεία) είναι ΠΑΡΑΜΕΤΡΟΣ (ΠΑΡ-01): προεπιλογή εδώ, αντικατάσταση με αρχείο JSON.
Οι προεπιλογές είναι «χωρίς πηγή» και προσχέδιο: τις επιβεβαιώνει αδειούχος ηλεκτρολόγος μελετητής.
Η πρόταση δεν γράφει στο IFC· η εφαρμογή (νέο IFC εξόδου, πριν/μετά, sha256) είναι επόμενο βήμα.

Ζώνες λουτρού: πρίζα (``IfcOutlet``) σε δωμάτιο με μπανιέρα ή ντουζιέρα (``IfcSanitaryTerminal``, τύπος
``BATH``/``SHOWER``) παίρνει πάντα τη σημείωση ``SHMEIOSI_LOUTROU`` (ΕΛΟΤ 60364-7-701) και ``telikh_thesi: False``·
δεν προτείνεται ποτέ ως τελική/τοποθετημένη θέση χωρίς τον έλεγχο ζωνών του μελετητή. Έπιπλο χωρίς ``IfcSpace``: κανένα
σημείο του δεν είναι τελική θέση (``SHMEIOSI_XORIS_XORO``), γιατί ο έλεγχος ζωνών είναι αδύνατος.

Ο τύπος (επίπλου ή είδους υγιεινής) διαβάζεται με ``ifcopenshell.util.element.get_predefined_type``: πρώτα το type
object (π.χ. ``IfcFurnitureType`` = BED), για USERDEFINED το ``ObjectType``. Οι συντεταγμένες σε μέτρα
(``calculate_unit_scale``).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.unit

from .elegxos import _xoros

PIGI = "χωρίς πηγή: προσχέδιο προς επιβεβαίωση από αδειούχο ηλεκτρολόγο μελετητή"
KLASEIS_EPIPLON = ("IfcFurniture", "IfcFurnishingElement", "IfcSanitaryTerminal")
EIDI = ("IfcOutlet", "IfcLightFixture", "IfcSwitchingDevice")
LOUTRO_PREDEFINEDTYPES = ("BATH", "SHOWER")
SHMEIOSI_LOUTROU = "έλεγχος ζωνών λουτρού, ΕΛΟΤ 60364-7-701, από τον μελετητή"
SHMEIOSI_XORIS_XORO = "χωρίς IfcSpace, έλεγχος ζωνών αδύνατος"


@dataclass(frozen=True)
class Simeio:
    klasi: str
    plithos: int
    ypsos_m: float
    sxolio: str = ""


# κλειδί: PredefinedType ή ObjectType του επίπλου (κεφαλαία)
KANONES_PROEPILOGIS: dict[str, tuple[Simeio, ...]] = {
    "BED": (Simeio("IfcOutlet", 2, 0.30, "δίπλα στο κρεβάτι, μία ανά πλευρά"), Simeio("IfcSwitchingDevice", 2, 0.90)),
    "SOFA": (Simeio("IfcOutlet", 2, 0.30, "δίπλα στον καναπέ"),),
    "TABLE": (Simeio("IfcLightFixture", 1, 2.30, "πάνω από το τραπέζι"),),
    "DESK": (Simeio("IfcOutlet", 3, 0.30, "θέση εργασίας"),),
    "ΚΟΥΖΙΝΑ": (Simeio("IfcOutlet", 4, 1.10, "πάγκος κουζίνας"), Simeio("IfcLightFixture", 1, 2.30)),
    "SINK": (Simeio("IfcOutlet", 1, 1.10, "κοντά στον νεροχύτη"),),
    "WASHHANDBASIN": (Simeio("IfcOutlet", 1, 1.10, "δίπλα στον νιπτήρα"), Simeio("IfcLightFixture", 1, 2.00)),
}


def kanones_apo_arxeio(arxeio: Path) -> dict[str, tuple[Simeio, ...]]:
    """JSON: {"BED": [{"klasi": "IfcOutlet", "plithos": 2, "ypsos_m": 0.3, "sxolio": ""}], …}"""
    raw = json.loads(arxeio.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("ο πίνακας κανόνων πρέπει να είναι αντικείμενο JSON")
    out: dict[str, tuple[Simeio, ...]] = {}
    for kleidi, lista in raw.items():
        if not isinstance(lista, list) or not all(isinstance(s, dict) for s in lista):
            raise ValueError(f"{kleidi}: περίμενα λίστα αντικειμένων {{klasi, plithos, ypsos_m}}")
        simeia = []
        for s in lista:
            if s.get("klasi") not in EIDI:
                raise ValueError(f"{kleidi}: άγνωστη κλάση {s.get('klasi')!r} (επιτρέπονται {', '.join(EIDI)})")
            try:
                plithos, ypsos = int(s["plithos"]), float(s["ypsos_m"])
            except (KeyError, TypeError, ValueError) as e:
                raise ValueError(f"{kleidi}: λείπει ή είναι λάθος το plithos / ypsos_m ({e})") from e
            if plithos < 0 or ypsos < 0:
                raise ValueError(f"{kleidi}: αρνητική τιμή")
            simeia.append(Simeio(s["klasi"], plithos, ypsos, str(s.get("sxolio", ""))))
        out[str(kleidi).upper()] = tuple(simeia)
    return out


def _typos(e: Any) -> str:
    """Τύπος στοιχείου: type object πρώτα, για USERDEFINED το ObjectType (κεφαλαία, χωρίς κενά άκρων)."""
    return str(ifcopenshell.util.element.get_predefined_type(e) or "").strip().upper()


def _exei_loutro(xoros: Any | None) -> bool:
    """True αν ο χώρος (``IfcSpace``) περιέχει ή αναφέρει μπανιέρα ή ντουζιέρα (``IfcSanitaryTerminal`` BATH/SHOWER)."""
    if xoros is None:
        return False
    for rel in [*(getattr(xoros, "ContainsElements", ()) or ()), *(getattr(xoros, "ReferencesElements", ()) or ())]:
        for el in rel.RelatedElements:
            if el.is_a("IfcSanitaryTerminal") and _typos(el) in LOUTRO_PREDEFINEDTYPES:
                return True
    return False


def _kleidi(e: Any, kanones: dict[str, tuple[Simeio, ...]]) -> str | None:
    for k in (_typos(e), str(getattr(e, "ObjectType", None) or "").strip().upper()):
        if k and k in kanones:
            return k
    return None


def protasi(
    f: Any, kanones: dict[str, tuple[Simeio, ...]] | None = None, *, pigi_kanonon: str | None = None
) -> dict[str, Any]:
    """``pigi_kanonon``: από πού ήρθαν οι κανόνες όταν δεν είναι οι προεπιλογές (π.χ. το αρχείο ``--kanones``)."""
    if kanones is None:
        kanones, pigi = KANONES_PROEPILOGIS, PIGI
    else:
        pigi = pigi_kanonon or "κανόνες του καλούντος (όχι οι προεπιλογές)"
    klimaka = float(ifcopenshell.util.unit.calculate_unit_scale(f))
    epipla: list[dict[str, Any]] = []
    xoris_kanona: dict[str, int] = {}
    synolo: dict[str, int] = {}
    for klasi in KLASEIS_EPIPLON:
        for e in f.by_type(klasi, include_subtypes=False):
            k = _kleidi(e, kanones)
            if k is None:
                tag = _typos(e) or klasi
                xoris_kanona[tag] = xoris_kanona.get(tag, 0) + 1
                continue
            m = ifcopenshell.util.placement.get_local_placement(e.ObjectPlacement) if e.ObjectPlacement else None
            xoros = _xoros(e)
            loutro = _exei_loutro(xoros)
            simeia = []
            for s in kanones[k]:
                telikh_thesi = True
                shmeioseis = [s.sxolio] if s.sxolio else []
                if xoros is None:
                    telikh_thesi = False
                    shmeioseis.append(SHMEIOSI_XORIS_XORO)
                elif s.klasi == "IfcOutlet" and loutro:
                    telikh_thesi = False
                    shmeioseis.append(SHMEIOSI_LOUTROU)
                sxolio = " · ".join(shmeioseis)
                simeia.append(
                    {
                        "klasi": s.klasi,
                        "plithos": s.plithos,
                        "ypsos_m": s.ypsos_m,
                        "sxolio": sxolio,
                        "telikh_thesi": telikh_thesi,
                    }
                )
            for s in kanones[k]:
                synolo[s.klasi] = synolo.get(s.klasi, 0) + s.plithos
            epipla.append(
                {
                    "global_id": e.GlobalId,
                    "onoma": e.Name,
                    "kanonas": k,
                    "xoros": xoros.Name if xoros is not None else None,
                    "x_m": round(float(m[0][3]) * klimaka, 3) if m is not None else None,
                    "y_m": round(float(m[1][3]) * klimaka, 3) if m is not None else None,
                    "simeia": simeia,
                }
            )
    epipla.sort(key=lambda x: str(x["global_id"]))
    return {
        "ekdosi_sxhmatos": 1,
        "pigi_timon": {k: pigi for k in sorted(kanones)},
        "epipla": epipla,
        "synolo_simeion": dict(sorted(synolo.items())),
        "epipla_xoris_kanona": dict(sorted(xoris_kanona.items())),
    }


def protasi_arxeiou(
    arxeio: Path, kanones: dict[str, tuple[Simeio, ...]] | None = None, *, pigi_kanonon: str | None = None
) -> dict[str, Any]:
    try:
        f = ifcopenshell.open(str(arxeio))
    except (OSError, RuntimeError) as e:
        raise ValueError(f"δεν διαβάζεται το IFC {arxeio}: {e}") from e
    d = protasi(f, kanones, pigi_kanonon=pigi_kanonon)
    d["pigi_ifc"] = {"arxeio": arxeio.name, "sha256": hashlib.sha256(arxeio.read_bytes()).hexdigest()}
    return d
