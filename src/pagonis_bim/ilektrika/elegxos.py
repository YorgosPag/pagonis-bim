"""ΗΛΕ-01 φάση 1 (#373): έλεγχος ηλεκτρολογικών από το IFC. Μόνο ανάγνωση· κανένα νέο αρχείο δεδομένων (Κ-099).

Στοιχεία: ``IfcLightFixture``, ``IfcOutlet``, ``IfcSwitchingDevice``, ``IfcElectricDistributionBoard``,
``IfcCableSegment``, ``IfcCableCarrierSegment``, ``IfcElectricAppliance`` (και υποκλάσεις τους). Ο χώρος ενός
στοιχείου είναι το ``IfcSpace`` της χωρικής του ένταξης ή αναφοράς· το ακίνητο είναι η ``IfcZone`` του χώρου.

Ευρήματα:

* HLE-PINAKAS (σφάλμα): κανένας ``IfcElectricDistributionBoard`` στο κτίριο·
* HLE-ELLEIPSI: δωμάτιο (``IfcSpace`` «ΔΩΜΑΤΙΟ») με λιγότερα στοιχεία από το ελάχιστο ``elaxista_ana_domatio``·
  **προειδοποίηση** όσο το ελάχιστο είναι η προεπιλογή «χωρίς πηγή»· **σφάλμα** μόνο όταν ο μελετητής έχει δώσει ρητή
  τιμή για την κλάση (``--elaxisto`` / ``elaxista_me_pigi``)·
* HLE-DDR (προειδοποίηση): πίνακας (``IfcElectricDistributionBoard``) χωρίς ``IfcProtectiveDevice`` τύπου
  ``RESIDUALCURRENTCIRCUITBREAKER``, ``RESIDUALCURRENTSWITCH`` ή ``EARTHLEAKAGECIRCUITBREAKER`` στα συστατικά του
  (``IfcRelAggregates``) ή στα εμφωλευμένα του (``IfcRelNests``). Ο τύπος διαβάζεται και από το type object
  (``IfcProtectiveDeviceType``) και, για USERDEFINED, από το ``ObjectType``. Η ΥΑ ζητά διάταξη ανά εγκατάσταση, όχι
  ανά πίνακα, άρα είναι μόνο υπόδειξη να ελεγχθεί αν καλύπτεται από ανάντη διάταξη· πηγή:
  ΥΑ Φ.Α΄50/12081/642/2006 (ΦΕΚ Β΄1222/2006) άρθρο 1·
* HLE-PINAKAS-AKINITO (προειδοποίηση): ακίνητο (``IfcZone``) χωρίς πίνακα σε κανένα από τα δωμάτιά του·
* HLE-XOROS (προειδοποίηση): στοιχείο χωρίς ``IfcSpace`` (μόνο όροφο)· δεν αντιστοιχίζεται σε διαμέρισμα·
* HLE-SXESEIS (προειδοποίηση): κανένα στοιχείο δεν έχει χώρο· οι έλεγχοι ανά δωμάτιο δεν γίνονται (λείπει η χωρική
  ένταξη στο IFC, θέμα της γεννήτριας του μοντέλου)·
* HLE-KYKLOMA (προειδοποίηση): φωτιστικό, πρίζα ή διακόπτης σε κανένα ``IfcDistributionSystem`` / κύκλωμα.

Τα ελάχιστα ανά δωμάτιο είναι παράμετρος (ΠΑΡ-01) «χωρίς πηγή» ως προεπιλογή: το ΕΛΟΤ 60364 (ΥΑ 101195/2021) είναι
επί πληρωμής (μόνο παραπομπή, ΠΗΓ-01) και δεν υπάρχει δωρεάν ΦΕΚ / ΤΕΕ με αριθμητικά ελάχιστα· τα όρια τα ορίζει ο
συντονιστής ή ο μελετητής, οπότε γίνονται σφάλμα. Το HLE-DDR έχει δική του πηγή (ΦΕΚ, βλ. πάνω). Ίδιο IFC και ίδιες
παράμετροι ⇒ ίδιο αποτέλεσμα.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element

from ..xoroi_domation import einai_domatio, einai_zoni_domation

EKDOSI = 1
KLASEIS = (
    "IfcLightFixture",
    "IfcOutlet",
    "IfcSwitchingDevice",
    "IfcElectricDistributionBoard",
    "IfcCableSegment",
    "IfcCableCarrierSegment",
    "IfcElectricAppliance",
)
PIGI = "χωρίς πηγή (ελάχιστα ανά δωμάτιο: επιλογή γραφείου μέχρι να ορίσει ο μελετητής, ΗΛΕ-01 #373)"
PIGI_DDR = "ΥΑ Φ.Α΄50/12081/642/2006 (ΦΕΚ Β΄1222/2006) άρθρο 1"
SFALMATA = ("HLE-PINAKAS",)
DDR_PREDEFINEDTYPES = ("RESIDUALCURRENTCIRCUITBREAKER", "RESIDUALCURRENTSWITCH", "EARTHLEAKAGECIRCUITBREAKER")
SXIMATA = ("IFC4", "IFC4X3")


@dataclass(frozen=True)
class Parametroi:
    klaseis: tuple[str, ...] = KLASEIS
    elaxista_ana_domatio: dict[str, int] = field(default_factory=lambda: {"IfcLightFixture": 1, "IfcOutlet": 1})
    klaseis_kykloma: tuple[str, ...] = ("IfcLightFixture", "IfcOutlet", "IfcSwitchingDevice")
    elaxista_me_pigi: frozenset[str] = field(default_factory=frozenset)
    """Κλάσεις των οποίων το ελάχιστο έδωσε ρητά ο μελετητής (π.χ. ``--elaxisto``): HLE-ELLEIPSI ⇒ σφάλμα γι' αυτές,
    αλλιώς προειδοποίηση (η προεπιλογή είναι «χωρίς πηγή»)."""


def _xoros(el: Any) -> Any | None:
    """IfcSpace από χωρική ένταξη ή αναφορά (π.χ. εξώστης)."""
    for rel in [*(getattr(el, "ContainedInStructure", ()) or ()), *(getattr(el, "ReferencedInStructures", ()) or ())]:
        if rel.RelatingStructure.is_a("IfcSpace"):
            return rel.RelatingStructure
    return None


def _akinito(xoros: Any) -> str | None:
    for r in getattr(xoros, "HasAssignments", ()) or ():
        if r.is_a("IfcRelAssignsToGroup") and einai_zoni_domation(r.RelatingGroup):
            return str(r.RelatingGroup.Name)
    return None


def _se_kykloma(el: Any) -> bool:
    return any(
        r.is_a("IfcRelAssignsToGroup") and r.RelatingGroup.is_a("IfcDistributionSystem")
        for r in getattr(el, "HasAssignments", ()) or ()
    )


def _exei_ddr(pinakas: Any) -> bool:
    """True αν ο πίνακας έχει ως συστατικό (``IfcRelAggregates``) ή εμφωλευμένο (``IfcRelNests``) διάταξη
    διαφορικού ρεύματος. Ο τύπος από ``get_predefined_type``: πρώτα το type object, για USERDEFINED το
    ``ObjectType``."""
    rels = [*(getattr(pinakas, "IsDecomposedBy", ()) or ()), *(getattr(pinakas, "IsNestedBy", ()) or ())]
    for rel in rels:
        for sub in rel.RelatedObjects:
            if not sub.is_a("IfcProtectiveDevice"):
                continue
            typos = str(ifcopenshell.util.element.get_predefined_type(sub) or "").strip().upper()
            if typos in DDR_PREDEFINEDTYPES:
                return True
    return False


def _evrima(kodikos: str, el: Any | None, keimeno: str, *, varytita: str | None = None) -> dict[str, Any]:
    return {
        "kodikos": kodikos,
        "varytita": varytita or ("sfalma" if kodikos in SFALMATA else "proeidopoiisi"),
        "global_id": str(el.GlobalId) if el is not None else None,
        "keimeno": keimeno,
    }


def elegxos(f: Any, p: Parametroi | None = None) -> dict[str, Any]:
    p = p or Parametroi()
    stoixeia: dict[int, Any] = {}
    for k in p.klaseis:
        for e in f.by_type(k):
            stoixeia[e.id()] = e
    lista = sorted(stoixeia.values(), key=lambda e: str(e.GlobalId))
    ev: list[dict[str, Any]] = []
    metra_klasis: dict[str, int] = {}
    ana_domatio: dict[int, list[Any]] = {}
    ana_akinito_pinakes: dict[str, int] = {}
    me_xoro = 0
    for e in lista:
        metra_klasis[e.is_a()] = metra_klasis.get(e.is_a(), 0) + 1
        x = _xoros(e)
        if x is None:
            continue
        me_xoro += 1
        ana_domatio.setdefault(x.id(), []).append(e)
        if e.is_a("IfcElectricDistributionBoard"):
            ak = _akinito(x) or "(χωρίς ακίνητο)"
            ana_akinito_pinakes[ak] = ana_akinito_pinakes.get(ak, 0) + 1
    if not any(e.is_a("IfcElectricDistributionBoard") for e in lista):
        ev.append(_evrima("HLE-PINAKAS", None, "κανένας IfcElectricDistributionBoard στο κτίριο"))
    if lista and me_xoro == 0:
        ev.append(
            _evrima("HLE-SXESEIS", None, f"κανένα από τα {len(lista)} στοιχεία δεν έχει IfcSpace (χωρική ένταξη)")
        )
    else:
        for e in lista:
            if _xoros(e) is None:
                ev.append(_evrima("HLE-XOROS", e, f"{e.is_a()} «{e.Name}» χωρίς IfcSpace (μόνο όροφος)"))
    for e in lista:
        if any(e.is_a(k) for k in p.klaseis_kykloma) and not _se_kykloma(e):
            ev.append(_evrima("HLE-KYKLOMA", e, f"{e.is_a()} «{e.Name}» σε κανένα IfcDistributionSystem / κύκλωμα"))
    for e in lista:
        if e.is_a("IfcElectricDistributionBoard") and not _exei_ddr(e):
            ev.append(
                _evrima(
                    "HLE-DDR",
                    e,
                    f"πίνακας «{e.Name}» χωρίς διάταξη διαφορικού ρεύματος· "
                    f"ελέγξτε αν καλύπτεται από ανάντη διάταξη ({PIGI_DDR})",
                )
            )
    domatia = sorted((s for s in f.by_type("IfcSpace") if einai_domatio(s)), key=lambda s: str(s.GlobalId))
    domatia_anafora: list[dict[str, Any]] = []
    akinita: dict[str, dict[str, Any]] = {}
    for d in domatia:
        mesa = ana_domatio.get(d.id(), [])
        m: dict[str, int] = {}
        for e in mesa:
            m[e.is_a()] = m.get(e.is_a(), 0) + 1
        ak = _akinito(d) or "(χωρίς ακίνητο)"
        domatia_anafora.append(
            {"global_id": str(d.GlobalId), "onoma": str(d.Name), "akinito": ak, "metra": dict(sorted(m.items()))}
        )
        a = akinita.setdefault(ak, {"akinito": ak, "domatia": 0, "metra": {}, "pinakes": 0})
        a["domatia"] += 1
        for k, n in m.items():
            a["metra"][k] = a["metra"].get(k, 0) + n
        if me_xoro:
            for k, elax in sorted(p.elaxista_ana_domatio.items()):
                n = sum(1 for e in mesa if e.is_a(k))
                if n < elax:
                    varytita = "sfalma" if k in p.elaxista_me_pigi else "proeidopoiisi"
                    ev.append(
                        _evrima("HLE-ELLEIPSI", d, f"δωμάτιο «{d.Name}»: {n} × {k}, ελάχιστο {elax}", varytita=varytita)
                    )
    for ak, a in sorted(akinita.items()):
        a["pinakes"] = ana_akinito_pinakes.get(ak, 0)
        if ak != "(χωρίς ακίνητο)" and a["pinakes"] == 0 and me_xoro:
            ev.append(_evrima("HLE-PINAKAS-AKINITO", None, f"ακίνητο «{ak}»: κανένας πίνακας στα δωμάτιά του"))
    sf = sum(x["varytita"] == "sfalma" for x in ev)
    return {
        "stoixeia": dict(sorted(metra_klasis.items())),
        "domatia": domatia_anafora,
        "akinita": [akinita[k] for k in sorted(akinita)],
        "evrimata": ev,
        "sfalmata": sf,
        "proeidopoiiseis": len(ev) - sf,
    }


def elegxos_arxeiou(arxeio: Path, p: Parametroi | None = None) -> dict[str, Any]:
    """Ανοίγει το IFC μόνο για ανάγνωση· η αναφορά έχει sha256 της πηγής (Κ-099) και τις παραμέτρους."""
    try:
        f = ifcopenshell.open(str(arxeio))
    except (OSError, RuntimeError) as e:
        raise ValueError(f"δεν διαβάζεται το IFC {arxeio}: {e}") from e
    if not str(f.schema).upper().startswith(SXIMATA):
        raise ValueError(f"σχήμα {f.schema} δεν υποστηρίζεται (μόνο {' / '.join(SXIMATA)}): {arxeio}")
    p = p or Parametroi()
    return {
        "ekdosi": EKDOSI,
        "pigi_ifc": {"arxeio": str(arxeio), "sha256": hashlib.sha256(arxeio.read_bytes()).hexdigest()},
        "parametroi": {
            "klaseis": list(p.klaseis),
            "elaxista_ana_domatio": dict(sorted(p.elaxista_ana_domatio.items())),
            "elaxista_me_pigi": sorted(p.elaxista_me_pigi),
            "klaseis_kykloma": list(p.klaseis_kykloma),
            "pigi": PIGI,
            "pigi_ddr": PIGI_DDR,
        },
        **elegxos(f, p),
    }


_ELAXISTO = re.compile(r"^(Ifc\w+)=(\d+)$")


def elaxista(times: list[str]) -> dict[str, int]:
    """«IfcOutlet=2» → λεξικό ελαχίστων ανά δωμάτιο για τις ``Parametroi``."""
    ap: dict[str, int] = {}
    for t in times:
        m = _ELAXISTO.match(t.strip())
        if m is None:
            raise ValueError(f"δώσε ΚΛΑΣΗ=πλήθος, π.χ. IfcOutlet=2: {t}")
        ap[m[1]] = int(m[2])
    return ap
