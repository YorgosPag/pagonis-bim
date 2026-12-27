"""Συμπλήρωση της εισόδου από το IFC (Κ-099): ό,τι υπάρχει στο μοντέλο δεν ξαναγράφεται με το χέρι.

Από κάθε `IfcZone` ακινήτου διαβάζονται κτίριο, όροφοι και εμβαδά των χώρων του. Κανόνες, χωρίς εξαίρεση:

- Τιμή και στο JSON και στο IFC που διαφέρουν → σφάλμα (δύο πηγές αλήθειας), ποτέ σιωπηλή επιλογή.
- Το `GrossFloorArea` δεχόμαστε ως μικτό μόνο με ρητή δήλωση στο `ifc.mikto_apo_gross`, γιατί κάποιες εντολές γράφουν
  εκεί το καθαρό. Όταν στον ίδιο χώρο δεν ξεπερνά το `Net` πάνω από την ανοχή `anochi_mikto_katharo`, δεν το δεχόμαστε
  ούτε με δήλωση· όταν είναι μικρότερο, τα δεδομένα είναι αντιφατικά → σφάλμα.
- Εμβαδόν χώρου μηδενικό, αρνητικό ή μη πεπερασμένο → σφάλμα, ακόμη κι αν το άθροισμα του ορόφου βγαίνει θετικό.
- Χώρος που μετρά ανήκει σε ένα μόνο ακίνητο, σε όλα τα αρχεία μαζί → αλλιώς σφάλμα, γιατί θα μετρούσε δύο φορές.
- Χώρος με άγνωστο `ObjectType` ή όροφος χωρίς αριθμό → λείπει, δεν μαντεύεται.

Αποθήκες και θέσεις δεν διαβάζονται από το IFC: δεν υπάρχει ακόμη σύμβαση για τη σχέση τους με την κατοικία.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun

from ..emvada.exagogi import zoni_idioktisias
from ..xoroi_domation import einai_domatio
from .eisodos import elegxe_sxhma
from .parametroi import rythmiseis

ANOCHI_M2 = Decimal("0.01")  # διαφορά JSON – IFC που οφείλεται μόνο σε στρογγυλοποίηση· χωρίς πηγή
_PSIFIA_M2 = 4
EIDI_XORON = {"": "kleisto", "ΗΜΙΥΠΑΙΘΡΙΟΣ": "hmiypaithrios", "ΕΞΩΣΤΗΣ": "exostis"}


def _progonos(x: Any, klasi: str) -> Any:
    while x is not None and not x.is_a(klasi):
        x = uel.get_aggregate(x)
    return x


def _m2(q: dict[str, Any], onoma: str, kl: float) -> Decimal | None:
    """Η ποσότητα σε τ.μ., ή None αν λείπει. ValueError αν δεν είναι πεπερασμένη και θετική, στρογγυλεμένη."""
    if q.get(onoma) is None:
        return None
    timi = float(q[onoma]) * kl
    if not math.isfinite(timi) or round(timi, _PSIFIA_M2) <= 0:
        raise ValueError(f"{onoma} = {q[onoma]}: θέλει πεπερασμένο αριθμό > 0")
    return Decimal(str(round(timi, _PSIFIA_M2)))


def _emvado(x: Any, vasi: str, gross_dilomeno: bool, kl: float, anochi: Decimal) -> tuple[Decimal | None, str]:
    """(τ.μ., λόγος αν λείπει). ValueError για άκυρη ποσότητα ή μικτό μικρότερο από το καθαρό."""
    q = uel.get_psets(x, qtos_only=True).get("Qto_SpaceBaseQuantities", {})
    net, gross = _m2(q, "NetFloorArea", kl), _m2(q, "GrossFloorArea", kl)
    if net is not None and gross is not None and gross < net - anochi:
        raise ValueError(f"GrossFloorArea {gross} τ.μ. μικρότερο από το NetFloorArea {net} τ.μ.")
    if vasi == "katharo":
        timi, logos = net, "λείπει το NetFloorArea"
    elif gross is None:
        timi, logos = None, "λείπει το GrossFloorArea"
    elif not gross_dilomeno:
        timi, logos = None, "το GrossFloorArea δεν έχει δηλωθεί ως μικτό (ifc.mikto_apo_gross)"
    elif net is not None and gross <= net + anochi:
        timi, logos = None, "GrossFloorArea ίσο με το NetFloorArea (με ανοχή): είναι το καθαρό, όχι μικτό"
    else:
        timi, logos = gross, ""
    return (None, logos) if timi is None else (timi, "")


def _diavase(
    ifc: Path, d: dict[str, Any], anochi: Decimal, akinito_xorou: dict[str, str]
) -> tuple[dict[str, dict[str, Any]], list[dict[str, str]], list[str]]:
    """Κατοικίες του αρχείου με `ktirio`, `epipeda`, `hmiypaithrioi_m2`, `exostes_m2`· τι λείπει· λάθη.

    `akinito_xorou`: GlobalId χώρου → ακίνητο που τον μέτρησε, κοινό για όλα τα αρχεία· συμπληρώνεται εδώ.
    """
    f = ifcopenshell.open(str(ifc))
    kl = float(uun.calculate_unit_scale(f, "AREAUNIT"))
    ktiria = {k.get("onoma_ifc", k["kodikos"]): k for k in d["ktiria"]}
    rythm = d.get("ifc", {})
    eidi = EIDI_XORON | rythm.get("eidi_xoron", {})
    ap: dict[str, dict[str, Any]] = {}
    leipoun: list[dict[str, str]] = []
    lathi: list[str] = []

    def leipei(kod: str, pedio: str, keimeno: str) -> None:
        leipoun.append({"eidos": "leipei", "antikeimeno": kod, "pedio": pedio, "keimeno": f"IFC: {keimeno}"})

    for z in sorted((z for z in f.by_type("IfcZone") if zoni_idioktisias(z)), key=lambda z: str(z.Name)):
        kod = str(z.Name or "").strip()
        if not kod:
            lathi.append(f"{ifc.name}: IfcZone ακινήτου χωρίς όνομα ({z.GlobalId})")
            continue
        if kod in ap:
            lathi.append(f"{ifc.name}: δύο IfcZone ακινήτου με το ίδιο όνομα «{kod}»")
            continue
        xoroi = {o for r in z.IsGroupedBy for o in r.RelatedObjects if o.is_a("IfcSpace") and not einai_domatio(o)}
        epipeda: dict[int, Decimal | None] = {}
        anoixta: dict[str, Decimal | None] = {}
        kodikoi_ktirion = set()
        for x in sorted(xoroi, key=lambda x: str(x.GlobalId)):
            onoma = f"χώρος «{x.Name}» ({x.GlobalId})"
            orofos_ifc, ktirio_ifc = _progonos(x, "IfcBuildingStorey"), _progonos(x, "IfcBuilding")
            ktirio = ktiria.get(None if ktirio_ifc is None else ktirio_ifc.Name)
            if ktirio is None:
                lathi.append(f"{ifc.name}: {onoma}: το IfcBuilding του δεν αντιστοιχεί σε κτίριο της εισόδου")
                continue
            kodikoi_ktirion.add(ktirio["kodikos"])
            eidos = eidi.get(str(x.ObjectType or "").strip())
            if eidos is None:
                leipei(kod, "ifc.eidi_xoron", f"{onoma}: άγνωστο είδος «{x.ObjectType}», δεν ξέρω αν μετρά")
                continue
            if eidos == "den_metra":
                continue
            allo = akinito_xorou.setdefault(str(x.GlobalId), kod)
            if allo != kod:
                lathi.append(f"{ifc.name}: {onoma} ανήκει σε δύο ακίνητα, «{allo}» και «{kod}»: θα μετρούσε δύο φορές")
                continue
            try:
                timi, logos = _emvado(x, d["vasi_emvadou"], "mikto_apo_gross" in rythm, kl, anochi)
            except ValueError as e:
                lathi.append(f"{ifc.name}: ακίνητο «{kod}», {onoma}: {e}")
                continue
            if eidos == "kleisto":
                onoma_orofou = None if orofos_ifc is None else orofos_ifc.Name
                orofos = ktirio.get("orofoi_ifc", {}).get(onoma_orofou)
                if orofos is None:
                    leipei(kod, "orofoi_ifc", f"{onoma}: ο όροφος «{onoma_orofou}» δεν έχει αριθμό στην είσοδο")
                    continue
                pros = epipeda.get(orofos, Decimal(0))
                epipeda[orofos] = None if timi is None or pros is None else pros + timi
            else:
                pedio = "hmiypaithrioi_m2" if eidos == "hmiypaithrios" else "exostes_m2"
                pros = anoixta.get(pedio, Decimal(0))
                anoixta[pedio] = None if timi is None or pros is None else pros + timi
            if timi is None:
                leipei(kod, "emvado", f"{onoma}: {logos}")
        if len(kodikoi_ktirion) > 1:
            lathi.append(f"{ifc.name}: το ακίνητο «{kod}» έχει χώρους σε {len(kodikoi_ktirion)} κτίρια")
        k: dict[str, Any] = {"kodikos": kod, **anoixta}
        if kodikoi_ktirion:
            k["ktirio"] = min(kodikoi_ktirion)
        if epipeda:
            k["epipeda"] = [{"orofos": o, "kleisto_m2": a} for o, a in sorted(epipeda.items())]
        ap[kod] = k
    return ap, leipoun, lathi


def _idia(a: Any, b: Any) -> bool:
    if isinstance(a, str) or isinstance(b, str):
        return bool(a == b)
    return abs(Decimal(str(a)) - Decimal(str(b))) <= ANOCHI_M2


def _enose(json_k: dict[str, Any], ifc_k: dict[str, Any], lathi: list[str]) -> None:
    """Γράφει στο `json_k` ό,τι έχει το IFC. Διαφορετική τιμή → λάθος."""
    kod = json_k["kodikos"]
    for pedio in ("ktirio", "hmiypaithrioi_m2", "exostes_m2"):
        if ifc_k.get(pedio) is None:
            continue
        if json_k.get(pedio) is not None and not _idia(json_k[pedio], ifc_k[pedio]):
            lathi.append(f"κατοικία «{kod}», {pedio}: {json_k[pedio]} στο JSON, {ifc_k[pedio]} στο IFC")
        json_k[pedio] = ifc_k[pedio]
    if "epipeda" not in ifc_k:
        return
    if not json_k.get("epipeda"):
        json_k["epipeda"] = ifc_k["epipeda"]
        return
    sto_ifc = {e["orofos"]: e["kleisto_m2"] for e in ifc_k["epipeda"]}
    if {e["orofos"] for e in json_k["epipeda"]} != set(sto_ifc):
        lathi.append(f"κατοικία «{kod}»: άλλοι όροφοι στο JSON και άλλοι στο IFC {sorted(sto_ifc)}")
        return
    for e in json_k["epipeda"]:
        timi = sto_ifc[e["orofos"]]
        if timi is None:
            continue
        if e.get("kleisto_m2") is not None and not _idia(e["kleisto_m2"], timi):
            lathi.append(f"κατοικία «{kod}», όροφος {e['orofos']}: {e['kleisto_m2']} τ.μ. στο JSON, {timi} στο IFC")
        e["kleisto_m2"] = timi


def symplirose(d: dict[str, Any], arxeia: Sequence[Path]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Νέα είσοδος, συμπληρωμένη από τα IFC, και τι δεν μπόρεσε να διαβαστεί. ValueError αν JSON και IFC διαφωνούν
    ή αν τα δεδομένα του IFC είναι άκυρα ή αντιφατικά."""
    d = copy.deepcopy(d)
    anochi = Decimal(str(rythmiseis(d.get("parametroi", {}))["anochi_mikto_katharo"].timi))
    akinito_xorou: dict[str, str] = {}
    ana_kodiko = {k["kodikos"]: k for k in d["katoikies"]}
    vrethikan: set[str] = set()
    sxolia: list[dict[str, str]] = []
    lathi: list[str] = []
    for arxeio in arxeia:
        katoikies, leipoun, l_arxeiou = _diavase(Path(arxeio), d, anochi, akinito_xorou)
        sxolia += leipoun
        lathi += l_arxeiou
        for kod, k in katoikies.items():
            if kod in vrethikan:
                lathi.append(f"το ακίνητο «{kod}» υπάρχει σε δύο αρχεία IFC")
                continue
            vrethikan.add(kod)
            if kod in ana_kodiko:
                _enose(ana_kodiko[kod], k, lathi)
            else:
                d["katoikies"].append(k)
    if lathi:
        raise ValueError("; ".join(lathi))
    elegxe_sxhma(d, "η είσοδος, μετά τη συμπλήρωση από το IFC,")
    # Όσα συμπλήρωσε τελικά το JSON δεν λείπουν πια
    ana_kodiko = {k["kodikos"]: k for k in d["katoikies"]}
    sxolia = [s for s in sxolia if s["pedio"] != "emvado" or not _plires(ana_kodiko[s["antikeimeno"]])]
    for kod in sorted(set(ana_kodiko) - vrethikan):
        sxolia.append(
            {
                "eidos": "proeidopoiisi",
                "antikeimeno": kod,
                "pedio": "ifc",
                "keimeno": "η κατοικία υπάρχει μόνο στο JSON, όχι στα IFC που δόθηκαν (Κ-099: να μπει στο μοντέλο)",
            }
        )
    return d, sxolia


def _plires(k: dict[str, Any]) -> bool:
    return (
        bool(k.get("epipeda"))
        and all(e.get("kleisto_m2") is not None for e in k["epipeda"])
        and k.get("hmiypaithrioi_m2") is not None
        and k.get("exostes_m2") is not None
    )
