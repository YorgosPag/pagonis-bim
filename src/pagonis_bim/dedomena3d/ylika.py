"""ΔΕΔ-02: υλικά, στρώσεις, ποσότητες (Qto) και ταξινόμηση ανά GlobalId, σε μονάδες SI.

Μία πηγή για τα πεδία `ylika`, `posotites`, `taxinomisi` των αρχείων ορόφου και για το `ylika_synolo.json`.
Ό,τι λείπει βγαίνει ως κενή λίστα ή null (ποτέ σφάλμα, ποτέ σιωπηλή εκτίμηση): κάθε ποσότητα έχει `pigi`
= `ifc` (υπάρχει στο μοντέλο) ή `ypologismos` (από τη γεωμετρία / τα χαρακτηριστικά, με το `methodos`).

Όγκος στρώσης = όγκος στοιχείου × πάχος στρώσης / άθροισμα πάχους (ακριβές για πρίσμα με ομοιόμορφες στρώσεις,
και λαμβάνει υπόψη τα ανοίγματα). Ο όγκος στοιχείου: `NetVolume` του IFC, αλλιώς όγκος γεωμετρίας.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.shape as ush
import ifcopenshell.util.unit as uun
import numpy as np

ANOCHI_PACHOUS_M = 0.002  # διαφορά πάχους στρώσεων / γεωμετρίας πάνω από 2 mm ⇒ γραμμή αναφοράς
SEMVER = "1.2.0"  # έκδοση σχήματος υλικών / ποσοτήτων (Κ-089): αλλαγή που σπάει αναγνώστες = νέα μείζων

# κλάση → τυπικό σύνολο ποσοτήτων του IFC 4.3
QTO_ANA_KLASI: dict[str, str] = {
    "IfcWall": "Qto_WallBaseQuantities",
    "IfcSlab": "Qto_SlabBaseQuantities",
    "IfcColumn": "Qto_ColumnBaseQuantities",
    "IfcBeam": "Qto_BeamBaseQuantities",
    "IfcDoor": "Qto_DoorBaseQuantities",
    "IfcWindow": "Qto_WindowBaseQuantities",
    "IfcCovering": "Qto_CoveringBaseQuantities",
    "IfcSpace": "Qto_SpaceBaseQuantities",
    "IfcStairFlight": "Qto_StairFlightBaseQuantities",
    "IfcRailing": "Qto_RailingBaseQuantities",
}
_MONADA_ANA_TYPO = {
    "IfcQuantityLength": "m",
    "IfcQuantityArea": "m2",
    "IfcQuantityVolume": "m3",
    "IfcQuantityWeight": "kg",
    "IfcQuantityCount": "count",
    "IfcQuantityTime": "s",
}
_ANA_MEGETHOS = {"m": "mikos", "m2": "emvado", "m3": "ogkos"}


def _str(x: float) -> float:
    return round(float(x), 6) + 0.0


def klimakes_apo_mikos(klimaka: float) -> dict[str, float]:
    """Κλίμακες SI όταν όλες οι μονάδες του αρχείου προκύπτουν από τη μονάδα μήκους (συνθετικές κλήσεις)."""
    return {"m": klimaka, "m2": klimaka**2, "m3": klimaka**3, "kg": 1.0, "s": 1.0}


def klimakes(f: Any) -> dict[str, float]:
    """Κλίμακα προς SI **ανά μέγεθος**: το IFC ορίζει ξεχωριστή μονάδα για μήκος, εμβαδό, όγκο και μάζα
    (π.χ. μήκος σε mm αλλά εμβαδό σε m² και όγκος σε m³)."""
    return {
        "m": float(uun.calculate_unit_scale(f, "LENGTHUNIT")),
        "m2": float(uun.calculate_unit_scale(f, "AREAUNIT")),
        "m3": float(uun.calculate_unit_scale(f, "VOLUMEUNIT")),
        "kg": float(uun.calculate_unit_scale(f, "MASSUNIT")),
        "s": float(uun.calculate_unit_scale(f, "TIMEUNIT")),
    }


def _si(timi: float, monada: str, kl: dict[str, float]) -> float:
    return _str(timi * kl.get(monada, 1.0))


def klasi_qto(el: Any) -> str | None:
    for klasi, qto in QTO_ANA_KLASI.items():
        if el.is_a(klasi):
            return qto
    return None


def _qto_apo_ifc(el: Any, onoma: str, kl: dict[str, float]) -> dict[str, dict[str, Any]]:
    """Οι ποσότητες του συνόλου `onoma` όπως υπάρχουν στο IFC (στοιχείο, αλλιώς τύπος), σε SI."""
    apotelesma: dict[str, dict[str, Any]] = {}
    typos = uel.get_type(el)
    for ontotita in (typos, el):  # ο τύπος πρώτα· το στοιχείο υπερισχύει
        if ontotita is None:
            continue
        omades = getattr(ontotita, "HasPropertySets", None) if ontotita is typos else None
        if ontotita is el:
            omades = [
                s.RelatingPropertyDefinition
                for s in getattr(el, "IsDefinedBy", ())
                if s.is_a("IfcRelDefinesByProperties")
            ]
        for omada in omades or ():
            if omada.is_a("IfcElementQuantity") and omada.Name == onoma:
                for p in omada.Quantities or ():
                    monada = _MONADA_ANA_TYPO.get(p.is_a(), "")
                    timi = getattr(p, p.is_a()[len("IfcQuantity") :] + "Value", None)
                    if timi is None:
                        continue
                    apotelesma[p.Name] = {
                        "timi": _si(float(timi), monada, kl) if monada in kl else float(timi),
                        "monada": monada,
                        "pigi": "ifc",
                        "methodos": None,
                    }
    return apotelesma


def _koryfes_topikes(el: Any, geometria: Any, klimaka: float) -> np.ndarray[Any, Any] | None:
    """Οι κορυφές (μέτρα, κόσμος) στο τοπικό σύστημα του στοιχείου."""
    if el.ObjectPlacement is None:
        return None
    pinakas = np.array(upl.get_local_placement(el.ObjectPlacement), dtype=float)
    pinakas[:3, 3] *= klimaka
    k = np.array(geometria.verts, dtype=float).reshape(-1, 3)
    if not len(k):
        return None
    return np.asarray((np.linalg.inv(pinakas) @ np.c_[k, np.ones(len(k))].T).T[:, :3])


def _ypologismos(el: Any, geometria: Any | None, klimaka: float, anafores: list[str]) -> dict[str, dict[str, Any]]:
    """Ό,τι ορίζεται καθαρά από τη γεωμετρία ή τα χαρακτηριστικά, με το `methodos` της κάθε τιμής."""
    ap: dict[str, dict[str, Any]] = {}

    def vale(onoma: str, timi: float, monada: str, methodos: str) -> None:
        ap[onoma] = {"timi": _str(timi), "monada": monada, "pigi": "ypologismos", "methodos": methodos}

    if el.is_a("IfcDoor") or el.is_a("IfcWindow"):
        platos, ypsos = getattr(el, "OverallWidth", None), getattr(el, "OverallHeight", None)
        if platos and ypsos:
            vale("Width", platos * klimaka, "m", "OverallWidth")
            vale("Height", ypsos * klimaka, "m", "OverallHeight")
            vale("Area", platos * ypsos * klimaka**2, "m2", "OverallWidth × OverallHeight")
        return ap
    if geometria is None:
        return ap
    g: Any = geometria
    ogkos = float(ush.get_volume(g))
    koryfes = np.array(g.verts, dtype=float).reshape(-1, 3)
    megisto = float(np.prod(koryfes.max(axis=0) - koryfes.min(axis=0))) if len(koryfes) else 0.0
    if (
        ogkos > megisto * 1.001 + 1e-9
    ):  # ο όγκος δεν μπορεί να ξεπερνά το περιβάλλον ορθογώνιο ⇒ ανοιχτό / μη κλειστό πλέγμα
        anafores.append(
            f"POSOTITA-OGKOS-ASYMFONOS {el.GlobalId}: όγκος γεωμετρίας {_str(ogkos)} m³ > περιβάλλον ορθογώνιο"
        )
    elif ogkos > 0:
        # NetVolume κατά Qto του IFC 4.3: με τα ανοίγματα αφαιρεμένα (το GrossVolume είναι χωρίς αφαίρεση)
        vale("NetVolume", ogkos, "m3", "όγκος γεωμετρίας (με τα ανοίγματα αφαιρεμένα)")
    if el.is_a("IfcWall") or el.is_a("IfcSlab") or el.is_a("IfcSpace"):
        vale("Height" if not el.is_a("IfcSlab") else "Width", float(ush.get_z(g)), "m", "έκταση γεωμετρίας κατά z")
    return ap


def _pachos_geometrias(el: Any, geometria: Any | None, klimaka: float, dieythynsi: str | None) -> float | None:
    """Πάχος στοιχείου από τη γεωμετρία κατά τη διεύθυνση του LayerSetUsage (AXIS2 → τοπικό y, AXIS3 → τοπικό z)."""
    if geometria is None or dieythynsi not in ("AXIS2", "AXIS3"):
        return None
    k = _koryfes_topikes(el, geometria, klimaka)
    if k is None:
        return None
    ax = 1 if dieythynsi == "AXIS2" else 2
    return _str(float(k[:, ax].max() - k[:, ax].min()))


def _yliko(m: Any) -> dict[str, Any]:
    idiotites = {}
    for onoma, omada in uel.get_psets(m).items():
        if onoma == "Pset_MaterialCommon":
            idiotites = {str(k): v for k, v in omada.items() if k != "id" and isinstance(v, (int, float, str, bool))}
    return {"onoma": m.Name, "kategoria": getattr(m, "Category", None), "idiotites": idiotites}


def _taxinomisi(entotita: Any) -> list[dict[str, Any]]:
    ap: list[dict[str, Any]] = []
    anaforas: list[Any] = []
    for sxesi in getattr(entotita, "HasAssociations", ()) or ():
        if sxesi.is_a("IfcRelAssociatesClassification"):
            anaforas.append(sxesi.RelatingClassification)
    # στα υλικά (IFC4 / 4.3) η ταξινόμηση δένεται με IfcExternalReferenceRelationship
    for sxesi in getattr(entotita, "HasExternalReferences", ()) or ():
        anaforas.append(sxesi.RelatingReference)
    for a in anaforas:
        if not a.is_a("IfcClassificationReference"):
            continue
        pigi = getattr(a, "ReferencedSource", None)
        while pigi is not None and not pigi.is_a("IfcClassification"):
            pigi = getattr(pigi, "ReferencedSource", None)
        ap.append(
            {
                "systima": None if pigi is None else pigi.Name,
                "ekdosi": None if pigi is None else getattr(pigi, "Edition", None),
                "kodikos": getattr(a, "Identification", None) or getattr(a, "ItemReference", None),
                "titlos": getattr(a, "Name", None),
            }
        )
    return sorted(ap, key=lambda x: (str(x["systima"]), str(x["kodikos"]), str(x["titlos"])))


def taxinomisi_stoixeiou(el: Any) -> list[dict[str, Any]]:
    """Ταξινομήσεις του στοιχείου, του τύπου του και των υλικών του· χωρίς διπλότυπα."""
    thesi: list[tuple[str, Any, Any]] = [("stoixeio", el, None)]
    typos = uel.get_type(el)
    if typos is not None:
        thesi.append(("typos", typos, None))
    yl = uel.get_material(el, should_skip_usage=False)
    if yl is not None:
        if yl.is_a("IfcMaterialLayerSetUsage"):
            yl = yl.ForLayerSet  # η ταξινόμηση δένεται στο σύνολο, όχι στο usage
        elif yl.is_a("IfcMaterialProfileSetUsage"):
            yl = yl.ForProfileSet
        if not yl.is_a("IfcMaterial"):
            thesi.append(("synolo_ylikon", yl, None))  # σύνολο υλικών: ο κωδικός αφορά όλο το στοιχείο
        thesi.extend(("yliko", m, m) for m in uel.get_materials(el))
    ap: list[dict[str, Any]] = []
    for apo, t, onoma_yl in thesi:
        for x in _taxinomisi(t):
            x = {
                **x,
                "apo": apo,
                "yliko": None if onoma_yl is None else onoma_yl.Name,
                "yliko_kategoria": None if onoma_yl is None else getattr(onoma_yl, "Category", None),
            }
            if x not in ap:
                ap.append(x)
    return sorted(
        ap,
        key=lambda x: (
            str(x["systima"]),
            str(x["kodikos"]),
            str(x["titlos"]),
            x["apo"],
            str(x["yliko"]),
            str(x["yliko_kategoria"]),
        ),
    )


def _sti(
    onoma: str | None,
    yliko: Any,
    pachos: float | None = None,
    eksaeromenos: bool | None = None,
    kmima: float | None = None,
) -> dict[str, Any]:
    return {
        "kmima": None if kmima is None else _str(kmima),
        "onoma": onoma,
        "yliko": None if yliko is None else _yliko(yliko),
        "pachos_m": pachos,
        "eksaeromenos": eksaeromenos,
    }


def _strosis_apo(yl: Any, klimaka: float) -> tuple[str | None, str | None, dict[str, Any] | None, list[dict[str, Any]]]:
    """(είδος, όνομα συνόλου, usage, στρώσεις / συστατικά) για κάθε μορφή υλικού του IFC."""
    if yl is None:
        return None, None, None, []
    usage = None
    if yl.is_a("IfcMaterialLayerSetUsage"):
        usage = {
            "dieythynsi": yl.LayerSetDirection,
            "foros": yl.DirectionSense,
            "metatopisi_m": _str(yl.OffsetFromReferenceLine * klimaka),
        }
        yl = yl.ForLayerSet
    if yl.is_a("IfcMaterialLayerSet"):
        strosis = [
            _sti(s.Name, s.Material, _str(s.LayerThickness * klimaka), _bool(getattr(s, "IsVentilated", None)))
            for s in yl.MaterialLayers or ()
        ]
        return ("layer_set_usage" if usage is not None else "layer_set"), yl.LayerSetName, usage, strosis
    if yl.is_a("IfcMaterialConstituentSet"):
        return (
            "constituent_set",
            yl.Name,
            None,
            [_sti(c.Name, c.Material, kmima=getattr(c, "Fraction", None)) for c in yl.MaterialConstituents or ()],
        )
    if yl.is_a("IfcMaterialProfileSetUsage"):
        yl = yl.ForProfileSet
    if yl.is_a("IfcMaterialProfileSet"):
        return "profile_set", yl.Name, None, [_sti(p.Name, p.Material) for p in yl.MaterialProfiles or ()]
    if yl.is_a("IfcMaterialList"):
        return "material_list", None, None, [_sti(None, m) for m in yl.Materials or ()]
    if yl.is_a("IfcMaterial"):
        return "material", yl.Name, None, [_sti(None, yl)]
    return None, None, None, []


def _bool(t: Any) -> bool | None:
    """Λογική τιμή IFC (σε IFC4X3 μπορεί να είναι IfcLogical / entity)· αλλιώς null."""
    return t if isinstance(t, bool) else None


def stoixeio(
    el: Any, geometria: Any | None, klimaka: float, klimakes: dict[str, float] | None = None
) -> tuple[dict[str, Any], dict[str, dict[str, dict[str, Any]]], list[dict[str, Any]], list[str]]:
    """(ylika, posotites, taxinomisi, anafores) ενός στοιχείου."""
    anafores: list[str] = []
    qto = klasi_qto(el)
    posotites: dict[str, dict[str, dict[str, Any]]] = {}
    pesa: dict[str, dict[str, Any]] = {}
    if qto is not None:
        pesa = _qto_apo_ifc(el, qto, klimakes or klimakes_apo_mikos(klimaka))
        for onoma, timi in _ypologismos(el, geometria, klimaka, anafores).items():
            pesa.setdefault(onoma, timi)
        posotites[qto] = dict(sorted(pesa.items()))

    eidos, onoma_synolou, usage, strosis = _strosis_apo(uel.get_material(el, should_skip_usage=False), klimaka)
    pachos_synolo = None
    pachos_geom = None
    diafora = None
    ogkos_el = None
    for k in ("NetVolume", "GrossVolume"):
        if k in pesa and pesa[k]["monada"] == "m3":
            ogkos_el = pesa[k]["timi"]
            break
    if eidos in ("layer_set", "layer_set_usage") and strosis:
        pachoi = [s["pachos_m"] for s in strosis]
        pachos_synolo = _str(sum(pachoi))
        dieyth = None if usage is None else usage["dieythynsi"]
        if "Width" in pesa and pesa["Width"]["monada"] == "m" and pesa["Width"]["pigi"] == "ifc":
            pachos_geom = pesa["Width"]["timi"]
        else:
            pachos_geom = _pachos_geometrias(el, geometria, klimaka, dieyth)
        if pachos_geom is not None:
            diafora = _str(pachos_synolo - pachos_geom)
            if abs(diafora) > ANOCHI_PACHOUS_M:
                anafores.append(
                    f"YLIKA-PACHOS-DIAFORA {el.GlobalId}: στρώσεις {pachos_synolo} m · γεωμετρία {pachos_geom} m"
                )
        for s in strosis:
            if ogkos_el is not None and pachos_synolo > 0:
                s["ogkos_m3"] = _str(ogkos_el * s["pachos_m"] / pachos_synolo)
                s["emvado_m2"] = _str(ogkos_el / pachos_synolo)
            else:
                s["ogkos_m3"] = None
                s["emvado_m2"] = None
    else:
        for s in strosis:
            # σκέτο υλικό ⇒ όλος ο όγκος του στοιχείου είναι αυτού του υλικού (δεν υπάρχει τίποτα να μοιραστεί)
            if eidos == "material":
                s["ogkos_m3"] = ogkos_el
            elif eidos == "constituent_set" and ogkos_el is not None and s.get("kmima") is not None:
                s["ogkos_m3"] = _str(ogkos_el * s["kmima"])  # IfcMaterialConstituent.Fraction
            else:
                s["ogkos_m3"] = None
            s["emvado_m2"] = None
    for i, s in enumerate(strosis, start=1):
        s["seira"] = i
    ylika = {
        "eidos": eidos,
        "onoma": onoma_synolou,
        "usage": usage,
        "strosis": strosis,
        "synolo_pachous_m": pachos_synolo,
        "pachos_geometrias_m": pachos_geom,
        "diafora_pachous_m": diafora,
    }
    return ylika, posotites, taxinomisi_stoixeiou(el), anafores


def geometries(f: Any, stoixeia: Iterable[Any]) -> dict[int, Any]:
    """Η γεωμετρία (κόσμος, μέτρα) όσων στοιχείων έχουν αναπαράσταση, ανά step id· όσα αποτυγχάνουν λείπουν."""
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    ap: dict[int, Any] = {}
    if not lista:
        return ap
    rythmiseis = ifcopenshell.geom.settings()
    rythmiseis.set("use-world-coords", True)
    it = ifcopenshell.geom.iterator(rythmiseis, f, 4, include=lista)
    if it.initialize():
        while True:
            forma = it.get()
            ap[forma.id] = forma.geometry
            if not it.next():
                break
    return ap


def synolo(stoixeia_ana_gid: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Το συγκεντρωτικό του κτιρίου: ανά υλικό, ανά κωδικό ταξινόμησης και ανά ποσότητα Qto, με τα GlobalId τους."""
    ana_yliko: dict[str, dict[str, Any]] = {}
    ana_kodiko: dict[str, dict[str, Any]] = {}
    ana_posotita: dict[str, dict[str, Any]] = {}
    for gid in sorted(stoixeia_ana_gid):
        s = stoixeia_ana_gid[gid]
        ogkos_stoixeiou = 0.0
        for st in s["ylika"]["strosis"]:
            if st["yliko"] is None or st["ogkos_m3"] is None:
                continue
            ogkos_stoixeiou += st["ogkos_m3"]
            onoma = st["yliko"]["onoma"] or ""
            e = ana_yliko.setdefault(
                f"{onoma}|{st['yliko']['kategoria'] or ''}",
                {
                    "yliko": onoma,
                    "kategoria": st["yliko"]["kategoria"],
                    "ogkos_m3": 0.0,
                    "emvado_m2": 0.0,
                    "stoixeia": [],
                },
            )
            e["ogkos_m3"] += st["ogkos_m3"]
            e["emvado_m2"] += st["emvado_m2"] or 0.0
            if gid not in e["stoixeia"]:
                e["stoixeia"].append(gid)
        ana_kleidi: dict[str, list[dict[str, Any]]] = {}
        for t in s["taxinomisi"]:
            ana_kleidi.setdefault(f"{t['systima']}|{t['ekdosi']}|{t['kodikos']}", []).append(t)
        for kleidi, eggrafes in ana_kleidi.items():
            t0 = eggrafes[0]
            e = ana_kodiko.setdefault(
                kleidi,
                {k: t0[k] for k in ("systima", "ekdosi", "kodikos", "titlos")} | {"ogkos_m3": 0.0, "stoixeia": []},
            )
            if any(t.get("apo") != "yliko" for t in eggrafes):
                e["ogkos_m3"] += ogkos_stoixeiou  # στοιχείο, τύπος ή σύνολο υλικών: μία φορά
            else:
                # μόνο σε υλικό(ά) ⇒ οι στρώσεις αυτών των (διαφορετικών) υλικών, κάθε στρώση μία φορά
                yl_kleidia = {(t.get("yliko"), t.get("yliko_kategoria")) for t in eggrafes}
                e["ogkos_m3"] += sum(
                    st["ogkos_m3"]
                    for st in s["ylika"]["strosis"]
                    if st["yliko"] is not None
                    and st["ogkos_m3"] is not None
                    and (st["yliko"]["onoma"], st["yliko"]["kategoria"]) in yl_kleidia
                )
            if gid not in e["stoixeia"]:
                e["stoixeia"].append(gid)
        for qto, posotites in s["posotites"].items():
            for onoma, p in posotites.items():
                if p["monada"] not in ("m", "m2", "m3", "kg", "count"):
                    continue
                kleidi = f"{s['klasi']}|{qto}|{onoma}|{p['monada']}"
                e = ana_posotita.setdefault(
                    kleidi,
                    {
                        "klasi": s["klasi"],
                        "qto": qto,
                        "posotita": onoma,
                        "monada": p["monada"],
                        "synolo": 0.0,
                        "stoixeia": [],
                    },
                )
                e["synolo"] += p["timi"]
                e["stoixeia"].append(gid)
    for lista in (ana_yliko, ana_kodiko):
        for e in lista.values():
            e["ogkos_m3"] = _str(e["ogkos_m3"])
    for e in ana_yliko.values():
        e["emvado_m2"] = _str(e["emvado_m2"])
    for e in ana_posotita.values():
        e["synolo"] = _str(e["synolo"])
    return {
        "ana_yliko": [ana_yliko[k] for k in sorted(ana_yliko)],
        "ana_taxinomisi": [ana_kodiko[k] for k in sorted(ana_kodiko)],
        "ana_posotita": [ana_posotita[k] for k in sorted(ana_posotita)],
    }
