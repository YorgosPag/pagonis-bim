"""Συμπλήρωση της εισόδου από το IFC (Κ-099): ό,τι υπάρχει στο μοντέλο δεν ξαναγράφεται με το χέρι.

Από κάθε `IfcZone` ακινήτου διαβάζονται κτίριο, όροφοι και εμβαδά των χώρων του. Κανόνες, χωρίς εξαίρεση:

- Τιμή και στο JSON και στο IFC που διαφέρουν → σφάλμα (δύο πηγές αλήθειας), ποτέ σιωπηλή επιλογή.
- Το `GrossFloorArea` δεχόμαστε ως μικτό μόνο με ρητή δήλωση στο `ifc.mikto_apo_gross`, γιατί κάποιες εντολές γράφουν
  εκεί το καθαρό. Όταν στον ίδιο χώρο δεν ξεπερνά το `Net` πάνω από την ανοχή `anochi_mikto_katharo`, δεν το δεχόμαστε
  ούτε με δήλωση. Εξαίρεση ο ανοιχτός χώρος, που δεν έχει τοίχους: ίσα δεκτά με τη δήλωση, με «Προσοχή».
  Όταν είναι μικρότερο, τα δεδομένα είναι αντιφατικά → σφάλμα.
- Όταν το IFC δεν δίνει το εμβαδόν της βάσης αλλά δίνει το άλλο (Net ή Gross), αυτό γίνεται όριο για την τιμή του JSON:
  έξω από το όριο → σφάλμα· ίση με το καθαρό, ενώ η βάση είναι μικτό (ή το αντίστροφο) → ελλιπές.
- Ό,τι πάρθηκε μόνο από το JSON ενώ δόθηκε IFC, και κάθε δήλωση που αλλάζει τι μετρά, φαίνεται στα ευρήματα.
- Εμβαδόν χώρου μηδενικό, αρνητικό ή μη πεπερασμένο → σφάλμα, ακόμη κι αν το άθροισμα του ορόφου βγαίνει θετικό.
- Χώρος που μετρά ανήκει σε ένα μόνο ακίνητο, σε όλα τα αρχεία μαζί → αλλιώς σφάλμα, γιατί θα μετρούσε δύο φορές.
- Χώρος με άγνωστο `ObjectType` ή όροφος χωρίς αριθμό → λείπει, δεν μαντεύεται.

Αποθήκες και θέσεις δεν διαβάζονται από το IFC: δεν υπάρχει ακόμη σύμβαση για τη σχέση τους με την κατοικία.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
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


def _evrima(eidos: str, antikeimeno: str, pedio: str, keimeno: str) -> dict[str, str]:
    return {"eidos": eidos, "antikeimeno": antikeimeno, "pedio": pedio, "keimeno": f"IFC: {keimeno}"}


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


@dataclass
class _Emvado:
    """Εμβαδόν ενός χώρου, ή άθροισμα χώρων ενός ορόφου ή είδους, με τα όρια που βάζει το IFC όταν η τιμή λείπει."""

    timi: Decimal | None = Decimal(0)
    kato: Decimal = Decimal(0)
    ano: Decimal | None = Decimal(0)  # None = χωρίς άνω όριο
    ypopto_kato: bool = False  # JSON ίσο με το κάτω όριο = καθαρό στη θέση του μικτού, ή χώρος που δεν μετρήθηκε
    ypopto_ano: bool = False  # JSON ίσο με το άνω όριο = μικτό στη θέση του καθαρού
    logoi: list[str] = field(default_factory=list)
    iso_me_katharo: bool = False  # ανοιχτός χώρος με δηλωμένο μικτό ίσο με το καθαρό: δεκτό, αλλά φαίνεται

    def prosthese(self, x: _Emvado) -> None:
        self.timi = None if self.timi is None or x.timi is None else self.timi + x.timi
        self.kato += x.kato
        self.ano = None if self.ano is None or x.ano is None else self.ano + x.ano
        self.ypopto_kato |= x.ypopto_kato
        self.ypopto_ano |= x.ypopto_ano
        self.logoi += x.logoi
        self.iso_me_katharo |= x.iso_me_katharo


def _emvado(x: Any, vasi: str, gross_dilomeno: bool, kl: float, anochi: Decimal, kleisto: bool) -> _Emvado:
    """Το εμβαδόν ενός χώρου στη βάση `vasi`. ValueError για άκυρη ποσότητα ή μικτό μικρότερο από το καθαρό."""
    q = uel.get_psets(x, qtos_only=True).get("Qto_SpaceBaseQuantities", {})
    net, gross = _m2(q, "NetFloorArea", kl), _m2(q, "GrossFloorArea", kl)
    if net is not None and gross is not None and gross < net - anochi:
        raise ValueError(f"GrossFloorArea {gross} τ.μ. μικρότερο από το NetFloorArea {net} τ.μ.")
    if vasi == "katharo":
        if net is not None:
            return _Emvado(net, net, net)
        # ανοιχτός χώρος χωρίς τοίχους: μικτό ίσο με το καθαρό είναι κανονικό
        ypopto = kleisto and gross_dilomeno and gross is not None
        return _Emvado(None, Decimal(0), gross, True, ypopto, ["λείπει το NetFloorArea"])
    xoristo = gross is not None and (net is None or gross > net + anochi)
    if gross is None:
        logos = "λείπει το GrossFloorArea"
    elif not gross_dilomeno:
        logos = "το GrossFloorArea δεν έχει δηλωθεί ως μικτό (ifc.mikto_apo_gross)"
    elif not xoristo and not kleisto:
        return _Emvado(gross, gross, gross, iso_me_katharo=True)
    elif not xoristo:
        logos = "GrossFloorArea ίσο με το NetFloorArea (με ανοχή): είναι το καθαρό, όχι μικτό"
    else:
        return _Emvado(gross, gross, gross)
    # και αδήλωτο, το Gross είναι μικτό ή καθαρό: το μικτό δεν πέφτει κάτω από αυτό
    kato = max(net or Decimal(0), gross or Decimal(0))
    return _Emvado(None, kato, None, not xoristo, False, [logos])


def _diavase(
    ifc: Path, d: dict[str, Any], anochi: Decimal, akinito_xorou: dict[str, str]
) -> tuple[dict[str, dict[str, Any]], list[dict[str, str]], list[str]]:
    """Κατοικίες του αρχείου με `ktirio`, `epipeda`, `hmiypaithrioi_m2`, `exostes_m2`· ευρήματα· λάθη.

    Τα εμβαδά είναι `_Emvado`: πρώτα η `_enose` τα συγκρίνει με το JSON και μετά γίνονται αριθμοί.

    `akinito_xorou`: GlobalId χώρου → ακίνητο που τον μέτρησε, κοινό για όλα τα αρχεία· συμπληρώνεται εδώ.
    """
    f = ifcopenshell.open(str(ifc))
    kl = float(uun.calculate_unit_scale(f, "AREAUNIT"))
    ktiria = {k.get("onoma_ifc", k["kodikos"]): k for k in d["ktiria"]}
    rythm = d.get("ifc", {})
    eidi = EIDI_XORON | rythm.get("eidi_xoron", {})
    ap: dict[str, dict[str, Any]] = {}
    sxolia: list[dict[str, str]] = []
    lathi: list[str] = []

    def leipei(kod: str, pedio: str, keimeno: str) -> None:
        sxolia.append(_evrima("leipei", kod, pedio, keimeno))

    for z in sorted((z for z in f.by_type("IfcZone") if zoni_idioktisias(z)), key=lambda z: str(z.Name)):
        kod = str(z.Name or "").strip()
        if not kod:
            lathi.append(f"{ifc.name}: IfcZone ακινήτου χωρίς όνομα ({z.GlobalId})")
            continue
        if kod in ap:
            lathi.append(f"{ifc.name}: δύο IfcZone ακινήτου με το ίδιο όνομα «{kod}»")
            continue
        xoroi = {o for r in z.IsGroupedBy for o in r.RelatedObjects if o.is_a("IfcSpace") and not einai_domatio(o)}
        epipeda: dict[int, _Emvado] = {}
        anoixta: dict[str, _Emvado] = {}
        den_metroun: set[str] = set()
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
                den_metroun.add(str(x.ObjectType or "").strip())
                continue
            allo = akinito_xorou.setdefault(str(x.GlobalId), kod)
            if allo != kod:
                lathi.append(f"{ifc.name}: {onoma} ανήκει σε δύο ακίνητα, «{allo}» και «{kod}»: θα μετρούσε δύο φορές")
                continue
            try:
                emvado = _emvado(x, d["vasi_emvadou"], "mikto_apo_gross" in rythm, kl, anochi, eidos == "kleisto")
            except ValueError as e:
                lathi.append(f"{ifc.name}: ακίνητο «{kod}», {onoma}: {e}")
                continue
            emvado.logoi = [f"{onoma}: {logos}" for logos in emvado.logoi]
            if eidos == "kleisto":
                onoma_orofou = None if orofos_ifc is None else orofos_ifc.Name
                orofos = ktirio.get("orofoi_ifc", {}).get(onoma_orofou)
                if orofos is None:
                    leipei(kod, "orofoi_ifc", f"{onoma}: ο όροφος «{onoma_orofou}» δεν έχει αριθμό στην είσοδο")
                    continue
                epipeda.setdefault(orofos, _Emvado()).prosthese(emvado)
            else:
                pedio = "hmiypaithrioi_m2" if eidos == "hmiypaithrios" else "exostes_m2"
                anoixta.setdefault(pedio, _Emvado()).prosthese(emvado)
        for eidos_xorou in sorted(den_metroun):
            sxolia.append(
                _evrima("proeidopoiisi", kod, "ifc.eidi_xoron", f"είδος «{eidos_xorou}» δεν μετρά, με δήλωση στο JSON")
            )
        if len(kodikoi_ktirion) > 1:
            lathi.append(f"{ifc.name}: το ακίνητο «{kod}» έχει χώρους σε {len(kodikoi_ktirion)} κτίρια")
        k: dict[str, Any] = {"kodikos": kod, **anoixta}
        if kodikoi_ktirion:
            k["ktirio"] = min(kodikoi_ktirion)
        if epipeda:
            k["epipeda"] = [{"orofos": o, "kleisto_m2": a} for o, a in sorted(epipeda.items())]
        ap[kod] = k
    return ap, sxolia, lathi


def _idia(a: Any, b: Any) -> bool:
    return abs(Decimal(str(a)) - Decimal(str(b))) <= ANOCHI_M2


def _symfonia(
    json_m2: Any, ifc: _Emvado, kod: str, pedio: str, pou: str, anochi: Decimal, lathi: list[str]
) -> tuple[Any, list[dict[str, str]]]:
    """Η τιμή που ισχύει για έναν όροφο ή ένα είδος ανοιχτού χώρου, και τα ευρήματα. Διαφωνία → λάθος."""
    prosoxi = []
    if ifc.timi is not None and ifc.iso_me_katharo:
        keimeno = f"{pou}: {ifc.timi} τ.μ. με GrossFloorArea ίσο με το NetFloorArea, δεκτό ως μικτό ανοιχτού χώρου"
        prosoxi.append(_evrima("proeidopoiisi", kod, pedio, f"{keimeno} με τη δήλωση mikto_apo_gross"))
    if json_m2 is None:
        return ifc.timi, prosoxi or [_evrima("leipei", kod, "emvado", x) for x in ifc.logoi]
    arxi = f"κατοικία «{kod}», {pou}: {json_m2} τ.μ. στο JSON"
    if ifc.timi is not None:
        if not _idia(json_m2, ifc.timi):
            lathi.append(f"{arxi}, {ifc.timi} στο IFC")
        return ifc.timi, prosoxi
    m2, logoi = Decimal(str(json_m2)), "; ".join(ifc.logoi)
    if m2 < ifc.kato - anochi:
        lathi.append(f"{arxi}, κάτω από τα {ifc.kato} των χώρων του IFC ({logoi})")
    elif ifc.ano is not None and m2 > ifc.ano + anochi:
        lathi.append(f"{arxi}, πάνω από το μικτό {ifc.ano} του IFC ({logoi})")
    elif ifc.ypopto_kato and m2 <= ifc.kato + anochi:
        keimeno = f"{pou}: {json_m2} τ.μ. στο JSON, όσο το καθαρό του IFC ή χωρίς τον χώρο που δεν έχει εμβαδόν"
        return json_m2, [_evrima("leipei", kod, pedio, f"{keimeno} ({logoi})")]
    elif ifc.ypopto_ano and ifc.ano is not None and m2 >= ifc.ano - anochi:
        return json_m2, [_evrima("leipei", kod, pedio, f"{pou}: {json_m2} τ.μ. στο JSON, όσο το μικτό ({logoi})")]
    keimeno = f"{pou}: {json_m2} τ.μ. μόνο από το JSON, το IFC δεν το επιβεβαιώνει ({logoi})"
    return json_m2, [_evrima("proeidopoiisi", kod, pedio, keimeno)]


def _enose(
    json_k: dict[str, Any], ifc_k: dict[str, Any], anochi: Decimal, lathi: list[str], *, nea: bool
) -> list[dict[str, str]]:
    """Γράφει στο `json_k` ό,τι έχει το IFC και επιστρέφει τα ευρήματα. Διαφορετική τιμή → λάθος.

    `nea`: η κατοικία υπάρχει μόνο στο IFC, άρα τίποτα δεν ήρθε από το JSON."""
    kod = json_k["kodikos"]
    sxolia: list[dict[str, str]] = []

    def mono_sto_json(pedio: str) -> None:
        if not nea and json_k.get(pedio):  # το ρητό 0 συμφωνεί με το IFC που δεν έχει τέτοιο χώρο
            keimeno = f"{pedio}: μόνο στο JSON, κανένας τέτοιος χώρος του ακινήτου στο IFC (Κ-099: να μπει στο μοντέλο)"
            sxolia.append(_evrima("proeidopoiisi", kod, pedio, keimeno))

    if ifc_k.get("ktirio") is not None:
        if json_k.get("ktirio") not in (None, ifc_k["ktirio"]):
            lathi.append(f"κατοικία «{kod}», ktirio: {json_k['ktirio']} στο JSON, {ifc_k['ktirio']} στο IFC")
        json_k["ktirio"] = ifc_k["ktirio"]
    for pedio in ("hmiypaithrioi_m2", "exostes_m2"):
        if pedio not in ifc_k:
            mono_sto_json(pedio)
            continue
        json_k[pedio], nea_sxolia = _symfonia(json_k.get(pedio), ifc_k[pedio], kod, pedio, pedio, anochi, lathi)
        sxolia += nea_sxolia
    if "epipeda" not in ifc_k:
        mono_sto_json("epipeda")
        return sxolia
    sto_ifc: dict[int, _Emvado] = {e["orofos"]: e["kleisto_m2"] for e in ifc_k["epipeda"]}
    if not json_k.get("epipeda"):
        json_k["epipeda"] = [{"orofos": o} for o in sto_ifc]
    if {e["orofos"] for e in json_k["epipeda"]} != set(sto_ifc):
        lathi.append(f"κατοικία «{kod}»: άλλοι όροφοι στο JSON και άλλοι στο IFC {sorted(sto_ifc)}")
        return sxolia
    for e in json_k["epipeda"]:
        pou = f"όροφος {e['orofos']}"
        e["kleisto_m2"], nea_sxolia = _symfonia(
            e.get("kleisto_m2"), sto_ifc[e["orofos"]], kod, "kleisto_m2", pou, anochi, lathi
        )
        sxolia += nea_sxolia
    return sxolia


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
        katoikies, s_arxeiou, l_arxeiou = _diavase(Path(arxeio), d, anochi, akinito_xorou)
        sxolia += s_arxeiou
        lathi += l_arxeiou
        for kod, k in katoikies.items():
            if kod in vrethikan:
                lathi.append(f"το ακίνητο «{kod}» υπάρχει σε δύο αρχεία IFC")
                continue
            vrethikan.add(kod)
            nea = kod not in ana_kodiko
            if nea:
                ana_kodiko[kod] = {"kodikos": kod}
                d["katoikies"].append(ana_kodiko[kod])
            sxolia += _enose(ana_kodiko[kod], k, anochi, lathi, nea=nea)
    if lathi:
        raise ValueError("; ".join(lathi))
    elegxe_sxhma(d, "η είσοδος, μετά τη συμπλήρωση από το IFC,")
    for eidos, metra in sorted(d.get("ifc", {}).get("eidi_xoron", {}).items()):
        if EIDI_XORON.get(eidos, metra) != metra and metra != "den_metra":  # το den_metra γράφεται ανά ακίνητο
            keimeno = f"είδος «{eidos}» μετρά ως {metra} αντί για {EIDI_XORON[eidos]}, με δήλωση στο JSON"
            sxolia.append(_evrima("proeidopoiisi", "είσοδος", "ifc.eidi_xoron", keimeno))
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
