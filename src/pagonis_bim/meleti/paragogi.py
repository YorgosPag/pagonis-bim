# mypy: disallow-untyped-calls=False
"""ΜΕΛ-ΟΛΑ (pagonis-elegxoi#454), φάση 1: το JSON «Κάτοψη μελέτης» για κάθε ακίνητο, από το IFC (Κ-099).

Μόνο ανάγνωση του IFC. Το σχήμα είναι αυτό που διαβάζει η σελίδα `meleti.html` (ίδια κλειδιά με το χειροποίητο
A-DI-2.03.json). Χωρίς έπιπλα και Η/Μ: οι πίνακές τους μένουν κενοί, με σημείωση «χωρίς επίπλωση ακόμη».
Δεν επινοείται τίποτα: ό,τι δεν υπάρχει στο IFC καταγράφεται ανά ακίνητο στο `elleipsi`.

Από το IFC, ανά ακίνητο (IfcSpace χωρίς ObjectType) και ανά όροφό του (μεζονέτα: μία μελέτη ανά επίπεδο, ``epipeda``):

- **rooms**: τα IfcSpace «ΔΩΜΑΤΙΟ» με τον ίδιο `Κωδικός_ακινήτου` (αποτύπωμα, NetFloorArea, Height, Category).
- **walls / walls3d**: τομή τοίχων / κολονών στο ύψος τομής, κομμένη στο ακίνητο (+ περιθώριο). Υλικό σελίδας από
  το υλικό IFC, το πάχος και το τι υπάρχει από την άλλη πλευρά (άλλο ακίνητο, κοινόχρηστο, έξω).
- **etics, beams, lintels, balc, balc_p, parapets**: επενδύσεις ETICS, δοκοί, πρέκια, εξώστης, κιγκλιδώματα.
- **anoigmata / koufwmata**: τα κουφώματα (IfcDoor / IfcWindow ή τα μέρη τους) που ακουμπούν το ακίνητο ή δικό του
  IfcSpace· όχι όσα είναι πιο κοντά σε άλλο ακίνητο του ορόφου (π.χ. η εξώπορτα του γείτονα), `anikei_sto_akinito`.

Το ΕΡΓΟ, η θέση και ο βορράς έρχονται από το IFC (`stoixeia_ergou`). Η εταιρεία και τα υλικά σχεδίασης δεν μπαίνουν
στο repository: έρχονται από το αρχείο στοιχείων έργου (`protypo`), που ποτέ δεν είναι μελέτη διαμερίσματος.
"""

from __future__ import annotations

import copy
import hashlib
import itertools
import json
import math
import re
import zipfile
from collections.abc import Iterable, Mapping, Set
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
from jsonschema import Draft202012Validator
from shapely.affinity import translate
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from ..dedomena3d.exagogi import _moires, geoanafora_ifc, voras
from ..domatia.anagnosi import KLASEIS_TOIXON, Orofos, _orofos_tou, monades_koufomaton, orofoi_ifc
from ..domatia.katigoria import LOIPA
from ..domatia.katigoria import katigoria as katigoria_apo_onoma
from ..entoles_koina import bcf
from ..plegma import plegmata
from ..symfiliosi.geometria import Plegma, apotyposa, enosi, kommatia, orthogonio, tomi
from . import diktya as di
from . import dokos_toixos as dkt
from . import kanones as kn
from . import kouzina as kz
from . import skala as sk
from . import themata as thm
from .dilomenes import VLEPEI, prosthese
from .elegxoi import Evrima
from .epipeda import Epipedo, enose
from .prothema import (
    EIDH_YGIEINHS,
    enthetos,
    exei_pagko,
    kouti,
    lexeis,
    oikogeneia,
    oikogeneia_epiplou,
    oikogeneia_syskeyis,
    typos_onomatos,
)
from .topothetisi import xoris_koutia
from .xwroi import Xwroi, polygono

ARXEIO_PARAMETRON = "parametroi_meletis.json"
ARXEIO_ANAFORAS = "anafora_meletis.json"
ARXEIO_BCF = "elegxoi_epiplosis.bcf"
SXHMA_SELIDAS = "meleti_selida.schema.json"
TYPOS_PORTAS = "ΑΝΟΙΓΟΜΕΝΗ"  # όπως στη χειροποίητη A-DI-2.03 (χωρίς τόνο: η σελίδα / ο elegxoi ελέγχουν πρόθεμα)
TYPOS_SYROMENHS = "ΣΥΡΟΜΕΝΗ"  # χωρίς h / c / o: η σελίδα δεν σχεδιάζει φύλλο που ανοίγει
TYPOS_PARATHYROU = "ΠΑΡΑΘΥΡΟ"
KLASEIS_EPIPLON = ("IfcFurniture", "IfcSanitaryTerminal")  # έπιπλα και είδη υγιεινής
PSET_EPIPLOU = "Pagonis_Epiplo"  # #448: ιδιότητες επίπλου στο IFC (έλεγχος: ids/EPIPLA.ids)
PSET_MELETIS_AKINITOU = "Pagonis_MeletiAkinitou"  # #467: στοιχεία μελέτης στο IfcSpace του ακινήτου (ids/MELETI.ids)
PSET_MELETIS_ERGOU = "Pagonis_MeletiErgou"  # #467: στοιχεία μελέτης στο IfcProject
# (Pset, ιδιότητα) → κλειδί· ό,τι λείπει μένει κενό με γραμμή στο res, ποτέ σταθερά στον κώδικα
STOIXEIA_MELETIS = (
    (PSET_MELETIS_AKINITOU, "Parallagh", "parallagh"),
    (PSET_MELETIS_AKINITOU, "Apofaseis", "apofaseis"),
    (PSET_MELETIS_AKINITOU, "Ekdosi", "ekdosi"),
    (PSET_MELETIS_AKINITOU, "ElegxeEnekrine", "elegxe"),
    (PSET_MELETIS_ERGOU, "Meletitis", "meletitis"),
    (PSET_MELETIS_ERGOU, "Protypa", "protypa"),
)
KLEIDIA_PROTYPOU = ("etaireia", "mat")  # ό,τι δεν είναι δεδομένο κτιρίου (Κ-099)· τα υπόλοιπα μόνο από το IFC
EKTOS_SXEDIOU = -100000.0  # οικοδομική γραμμή που δεν υπάρχει στο IFC: εκτός σχεδίου
PINAKES_EPIPLOSIS = (
    "epipla",
    "zwnes",
    "diadromh",
    "portes_syskeywn",
    "fylla_ntoulapas",
    "ragues",
    "symvola",
    "krisimes",
    "metopes",
    "metopes_elegxos",
    "themata",
)
LATINIKA_KTIRIA = {"A": "Α", "B": "Β", "C": "Γ", "D": "Δ"}


# --------------------------------------------------------------------------------------------------------- παράμετροι


def parametroi(allages: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Οι τιμές των παραμέτρων (ΠΑΡ-01): προεπιλογές του πακέτου, με τις `allages` από πάνω (ίδια κλειδιά)."""
    keimeno = resources.files(__package__).joinpath(ARXEIO_PARAMETRON).read_text(encoding="utf-8")
    pl: dict[str, Any] = json.loads(keimeno)
    timi = {k: v["timi"] for k, v in pl.items() if not k.startswith("_")}
    for k, v in (allages or {}).items():
        if k.startswith("_"):
            continue
        if k not in timi:
            raise ValueError(f"άγνωστη παράμετρος μελέτης: {k}")
        timi[k] = v["timi"] if isinstance(v, dict) and "timi" in v else v
    return timi


def elegxos_protypou(protypo: Mapping[str, Any] | None) -> dict[str, Any]:
    """Το αρχείο στοιχείων έργου, μόνο με τα ``KLEIDIA_PROTYPOU`` (κλειδιά με ``_`` = σχόλια, αγνοούνται).

    Οποιοδήποτε άλλο κλειδί = σφάλμα και όχι σιωπηλό φίλτρο: μελέτη διαμερίσματος δεν γίνεται ποτέ πηγή στοιχείων.
    """
    pr = {k: v for k, v in (protypo or {}).items() if not k.startswith("_")}
    xena = sorted(set(pr) - set(KLEIDIA_PROTYPOU))
    if xena:
        deigma = ", ".join(xena[:5]) + (" …" if len(xena) > 5 else "")
        raise ValueError(
            f"το πρότυπο είναι αρχείο στοιχείων έργου, μόνο με {', '.join(KLEIDIA_PROTYPOU)}· δεν δέχεται μελέτη"
            f" διαμερίσματος ούτε δεδομένα κτιρίου (έργο, θέση και βορράς έρχονται από το IFC). Βρέθηκαν: {deigma}"
        )
    for k, v in pr.items():
        if not isinstance(v, Mapping):
            raise ValueError(f"πρότυπο: το {k} δεν είναι αντικείμενο JSON")
    return pr


def grammi_elegxou(d: dict[str, Any], kim: Mapping[str, Any], ekdosh_kanonon: str) -> list[str]:
    """Η γραμμή «Έλεγχος» των ``fields``, από τα πλήθη του ``summary`` (παράγωγο: δεν γράφεται στο IFC, #447).

    Ετικέτες και μορφή από τα ``keimena`` (ΠΑΡ-01)· αν η γραμμή υπάρχει ήδη, αντικαθίσταται (μία, όχι δύο).
    """
    s = d.get("summary") or {}
    grammi = [
        str(kim["elegxos_etiketa"]),
        str(kim["elegxos_morfi"]).format(sygkrouseis=int(s.get("SYGKROUSEIS", 0)), prosoxh=int(s.get("PROSOXH", 0))),
        str(kim["kanones_etiketa"]),
        ekdosh_kanonon,
    ]
    if s.get("DEN_ELEGXTHIKE"):
        grammi[1] += str(kim["elegxos_morfi_den"]).format(den=int(s["DEN_ELEGXTHIKE"]))
    fields = d.setdefault("fields", [])
    for i, f in enumerate(fields):
        if f and f[0] == grammi[0]:
            fields[i] = grammi
            break
    else:
        fields.append(grammi)
    return grammi


def elegxos_symvolaiou(d: Mapping[str, Any], anoxi_L_cm: float = 10.0) -> list[str]:
    """Τα σφάλματα της μελέτης ``d`` απέναντι στο συμβόλαιο της σελίδας (``sxhmata/meleti_selida.schema.json``).

    Εκτός από το σχήμα: το ``L`` είναι η έκταση x των δωματίων (εκ. σελίδας), με ανοχή ``anoxi_L_cm``
    (χωρίς πηγή· η χειροποίητη A-DI-2.03 γράφει 610 για έκταση 605).
    """
    sx = json.loads(resources.files(__package__).joinpath("sxhmata", SXHMA_SELIDAS).read_text(encoding="utf-8"))
    lathi = [
        f"{'/'.join(str(x) for x in e.absolute_path) or '(ρίζα)'}: {e.message}"
        for e in Draft202012Validator(sx).iter_errors(d)
    ]
    xs = [float(p[0]) for r in d.get("rooms") or [] for p in r.get("p") or [] if isinstance(p, list) and p]
    if xs and isinstance(d.get("L"), int | float) and abs(float(d["L"]) - (max(xs) - min(xs))) > anoxi_L_cm:
        lathi.append(f"L: {d['L']} ≠ έκταση x δωματίων {max(xs) - min(xs):.1f}")
    return lathi


def piges_parametron() -> dict[str, str]:
    keimeno = resources.files(__package__).joinpath(ARXEIO_PARAMETRON).read_text(encoding="utf-8")
    pl: dict[str, Any] = json.loads(keimeno)
    return {k: str(v["pigi"]) for k, v in pl.items() if not k.startswith("_")}


# ------------------------------------------------------------------------------------------------------ ανάγνωση IFC


@dataclass
class Xoros:
    e: Any
    kodikos: str | None  # το ακίνητο στο οποίο ανήκει (None = κοινόχρηστο)
    orofos: str | None
    kato: Any
    zmin: float | None = None  # η κάτω στάθμη του σώματος του χώρου


@dataclass
class Stoixeio:
    e: Any
    zmin: float
    zmax: float
    plegma: Plegma


@dataclass
class Montelo:
    orofoi: list[Orofos]
    akinita: list[Xoros]
    domatia: list[Xoros]
    alloi_xoroi: list[Xoros]  # ημιυπαίθριοι, σκάλες, κοινόχρηστοι τοίχοι κλιμακοστασίου
    toixoi: list[Stoixeio]
    etics: list[Stoixeio]
    dokoi: list[Stoixeio]
    plakes: list[Stoixeio]
    kagkela: list[Stoixeio]
    koufomata: list[tuple[Any, list[Stoixeio]]]
    f: Any = None  # κρατά ζωντανό το αρχείο όσο ζουν οι οντότητές του
    epipla: list[Stoixeio] = field(default_factory=list)  # KLASEIS_EPIPLON (#448)
    kolones: list[Stoixeio] = field(default_factory=list)
    plakes_oles: list[Stoixeio] = field(default_factory=list)  # και του ορόφου, όχι μόνο οι εξώστες
    skales: list[sk.SkalaIfc] = field(default_factory=list)  # ADR-0010
    diktya: di.Diktya | None = None  # είδη, κουτιά στηλών και παροχές από τα μοντέλα Η/Μ (ADR-0016)
    katataxi: di.Katataxi | None = None  # ποιο από αυτά πέφτει σε ποιο δωμάτιο (``katataxi_diktyon``)
    dapeda: list[tuple[float, Any]] = field(default_factory=list)  # τελικά δάπεδα: (πάνω στάθμη, κάτοψη), ADR-0022


def _ylika(e: Any) -> list[str]:
    return [str(m.Name or "") for m in uel.get_materials(e)]


def _exei(keimeno: str, motiva: Iterable[str]) -> bool:
    return any(m and m in keimeno for m in motiva)


# IfcDoorTypeOperationEnum (IFC 4.3) → (πλήθος φύλλων, μεντεσές): "L" / "R" όπως φαίνεται κοιτώντας προς τον +Y
# της πόρτας (προς τα εκεί ανοίγει)· "" = δίφυλλη, μεντεσέδες στα δύο άκρα. Ό,τι λείπει εδώ ⇒ σημερινός κανόνας.
FORES_PORTAS: dict[str, tuple[int, str]] = {
    "SINGLE_SWING_LEFT": (1, "L"),
    "SINGLE_SWING_RIGHT": (1, "R"),
    "DOUBLE_SWING_LEFT": (1, "L"),
    "DOUBLE_SWING_RIGHT": (1, "R"),
    "DOUBLE_DOOR_SINGLE_SWING": (2, ""),
    "DOUBLE_DOOR_DOUBLE_SWING": (2, ""),
}

# Οι συρόμενες του ίδιου enum → προς τα πού σύρεται το φύλλο ("L" / "R" κοιτώντας προς τον +Y)· "" = δίφυλλη, τα φύλλα
# μένουν μέσα στο άνοιγμα. Καμία δεν έχει τόξο.
FORES_SYROMENHS: dict[str, str] = {"SLIDING_TO_LEFT": "L", "SLIDING_TO_RIGHT": "R", "DOUBLE_DOOR_SLIDING": ""}


@dataclass
class Fora:
    """Η φορά μιας πόρτας από το IFC: ``operation`` (από τον IfcDoorType, αλλιώς από το IfcDoor) και οι άξονες
    X, Y της τοποθέτησής της στην κάτοψη (κόσμος). ``None`` στον άξονα = χωρίς τοποθέτηση."""

    operation: str | None
    x: tuple[float, float] | None
    y: tuple[float, float] | None


def fora_portas(e: Any) -> Fora:
    """Διαβάζει ``OperationType`` και ``ObjectPlacement``· δεν αλλάζει το αρχείο."""
    op = None
    typos = uel.get_type(e)
    for pigi in (typos, e):
        t = getattr(pigi, "OperationType", None) if pigi is not None else None
        if t and t not in ("NOTDEFINED", "USERDEFINED"):
            op = str(t)
            break
    if getattr(e, "ObjectPlacement", None) is None:
        return Fora(op, None, None)
    m = upl.get_local_placement(e.ObjectPlacement)
    return Fora(op, (float(m[0, 0]), float(m[1, 0])), (float(m[0, 1]), float(m[1, 1])))


def _kodikos_akinitou(e: Any) -> str | None:
    ps = uel.get_psets(e)
    for onoma in ("PGH_Δωμάτιο", "PGH_Χώρος_ακινήτου"):
        k = ps.get(onoma, {}).get("Κωδικός_ακινήτου")
        if k:
            return str(k)
    return None


def stoixeia_meletis(akinito: Any, f: Any) -> tuple[dict[str, str], list[str]]:
    """Στοιχεία μελέτης από το IFC (#467): ``Pagonis_MeletiAkinitou`` στο IfcSpace του ακινήτου,
    ``Pagonis_MeletiErgou`` στο IfcProject. Επιστρέφει (τιμές, ελλείψεις)· ό,τι λείπει = κενό + έλλειψη."""
    project = next(iter(f.by_type("IfcProject")), None) if f is not None else None
    pigi = {PSET_MELETIS_AKINITOU: akinito, PSET_MELETIS_ERGOU: project}
    times: dict[str, str] = {}
    elleipsi: list[str] = []
    for pset, idiotita, kleidi in STOIXEIA_MELETIS:
        e = pigi[pset]
        timi = (uel.get_pset(e, pset, idiotita) if e is not None else None) or ""
        # IfcPropertyListValue: μία τιμή ανά γραμμή του IFC, ενωμένες σε ένα κείμενο (όχι η μορφή λίστας της Python)
        lista = timi if isinstance(timi, (list, tuple)) else [timi]
        times[kleidi] = " · ".join(t for t in (str(x).strip() for x in lista if x is not None) if t)
        if not times[kleidi]:
            foreas = "IfcSpace του ακινήτου" if pset == PSET_MELETIS_AKINITOU else "IfcProject"
            elleipsi.append(f"στοιχεία μελέτης: λείπει {pset}.{idiotita} ({foreas})")
    return times, elleipsi


@dataclass(frozen=True)
class StoixeiaErgou:
    ergo: str  # κενό = λείπει
    vorras: dict[str, Any] | None  # {"moires", "pigi"}· None = λείπει
    geo: dict[str, float] | None  # το μπλοκ της σελίδας, μόνο πλήρες (lat, lon, vorras_deg)
    elleipsi: list[str]


def stoixeia_ergou(f: Any) -> StoixeiaErgou:
    """Όνομα έργου, βορράς και θέση από το IFC· ό,τι λείπει = έλλειψη, ποτέ προεπιλογή.

    ``vorras_deg`` = το αζιμούθιο του «πάνω» (+Y) της κάτοψης, δεξιόστροφα από τον βορρά = η γωνία του βορρά από τον +Y,
    αριστερόστροφα. Μισό ``geo`` δεν γράφεται: η σελίδα υπολογίζει τον ήλιο από το ``lat`` / ``lon`` χωρίς έλεγχο.

    Ο βορράς από ``IfcMapConversion`` είναι ο βορράς του κανάβου (στροφή, χωρίς σύγκλιση μεσημβρινών, Κ-071): γράφεται
    στις ελλείψεις, χωρίς να γίνει ``None`` (η οριστική λύση είναι το ``TrueNorth`` στο IFC, όχι διόρθωση εδώ). Θέση
    (0°, 0°) και στα δύο είναι η συνηθισμένη κενή τιμή εργαλείων, όχι πραγματική θέση· γράφεται ως έλλειψη «θέση».
    """
    elleipsi: list[str] = []
    project = next(iter(f.by_type("IfcProject")), None)
    onomata = (str(getattr(project, k, None) or "").strip() for k in ("LongName", "Name"))
    ergo = next((x for x in onomata if x), "")
    if not ergo:
        elleipsi.append("έργο: λείπει IfcProject.LongName / Name")
    v = voras(f, geoanafora_ifc(f))
    vorras = None if v["pigi"] == "axonas_Y" else {"moires": float(v["gonia_moires"]), "pigi": v["pigi"]}
    if vorras is None:
        elleipsi.append("βορράς: λείπει TrueNorth ή IfcMapConversion (χωρίς προσανατολισμό όψεων)")
    elif v["pigi"] == "MapConversion":
        elleipsi.append("βορράς κανάβου (IfcMapConversion): λείπει TrueNorth (χωρίς σύγκλιση μεσημβρινών, Κ-071)")
    theseis = ((_moires(s.RefLatitude), _moires(s.RefLongitude)) for s in f.by_type("IfcSite"))
    lat, lon = next((t for t in theseis if None not in t and t != (0.0, 0.0)), (None, None))
    if lat is None or lon is None:
        elleipsi.append("θέση: λείπει IfcSite.RefLatitude / RefLongitude (ο ήλιος της σελίδας δεν είναι του έργου)")
    geo = None
    if vorras is not None and lat is not None and lon is not None:
        geo = {"lat": lat, "lon": lon, "vorras_deg": vorras["moires"]}
    return StoixeiaErgou(ergo, vorras, geo, elleipsi)


def _meri_kagkelon(f: Any) -> list[Any]:
    """Τα στοιχεία με το σχήμα κάθε κιγκλιδώματος: το IfcRailing αν έχει γεωμετρία· αλλιώς τα μέρη του (aggregate,
    σε βάθος). IfcRailing που είναι μέρος άλλου IfcRailing μετρά μόνο μέσω του γονέα (όχι διπλομέτρηση)."""
    ap: list[Any] = []
    eida: set[int] = set()
    for e in f.by_type("IfcRailing"):
        goneas = uel.get_aggregate(e)
        if goneas is not None and goneas.is_a("IfcRailing"):
            continue
        meri = [e] if e.Representation is not None else sorted(uel.get_decomposition(e), key=lambda x: x.id())
        for m in meri:
            if m.Representation is not None and m.id() not in eida:
                eida.add(m.id())
                ap.append(m)
    return ap


def diavase(f: Any, par: Mapping[str, Any], *, nimata: int | None = None) -> Montelo:
    """Ό,τι χρειάζεται η γεννήτρια, σε μέτρα κόσμου. Δεν αλλάζει το αρχείο."""
    on = par["onomata"]
    xoroi = [s for s in f.by_type("IfcSpace") if s.Representation is not None]
    toixoi = [e for k in KLASEIS_TOIXON for e in f.by_type(k)]
    etics = [e for e in f.by_type("IfcCovering") if any(_exei(y, on["etics_ylika"]) for y in _ylika(e))]
    dokoi = list(f.by_type("IfcBeam"))
    plakes_oles = list(f.by_type("IfcSlab"))
    plakes = [e for e in plakes_oles if _exei(str(e.Name or ""), on["exostis"])]
    kolones = list(f.by_type("IfcColumn"))
    kagkela = _meri_kagkelon(f)
    monades = monades_koufomaton(f)
    mere = [m for _, ms in monades for m in ms]
    epipla = [e for k in KLASEIS_EPIPLON for e in f.by_type(k)]
    skales = sk.stoixeia_skalas(f, par)
    dapeda = [e for e in f.by_type("IfcCovering") if uel.get_predefined_type(e) == "FLOORING"]
    ola = xoroi + toixoi + etics + dokoi + plakes_oles + kolones + kagkela + mere + epipla
    ola += [e for e in dapeda if e not in etics]
    exei = {e.id() for e in ola}
    pl = plegmata(f, ola + [e for _, ms in skales for e in ms if e.id() not in exei], nimata=nimata)

    def st(es: list[Any]) -> list[Stoixeio]:
        ap = []
        for e in es:
            if e.id() in pl:
                p = pl[e.id()]
                ap.append(Stoixeio(e, float(p[0][:, 2].min()), float(p[0][:, 2].max()), p))
        return ap

    akinita, domatia, alloi = [], [], []
    for s in xoroi:
        if s.id() not in pl:
            continue
        kato = apotyposa(pl[s.id()])
        if kato.is_empty:
            continue
        x = Xoros(s, _kodikos_akinitou(s), _orofos_tou(s), kato, float(pl[s.id()][0][:, 2].min()))
        if s.ObjectType is None:
            x.kodikos = x.kodikos or str(s.Name)
            akinita.append(x)
        elif s.ObjectType == on["domatio_objecttype"]:
            domatia.append(x)
        else:
            alloi.append(x)
    koufomata = [(e, st(ms)) for e, ms in monades]
    return Montelo(
        orofoi_ifc(f),
        akinita,
        domatia,
        alloi,
        st(toixoi),
        st(etics),
        st(dokoi),
        st(plakes),
        st(kagkela),
        [(e, s) for e, s in koufomata if s],
        f,
        st(epipla),
        st(kolones),
        st(plakes_oles),
        [
            sk.SkalaIfc(
                e,
                sk.patimata(
                    [pl[x.id()] for x in ms if x.id() in pl],
                    float(par["skala_elaxisto_rixti_m"]),
                    float(par["skala_elaxisto_emvado_patimatos_m2"]),
                ),
            )
            for e, ms in skales
        ],
        dapeda=[x for t in st(dapeda) for x in _stathmes_dapedou(t, par)],
    )


def _stathmes_dapedou(t: Stoixeio, par: Mapping[str, Any]) -> list[tuple[float, Any]]:
    """Κάθε πάνω στάθμη του δαπέδου με τη δική της κάτοψη: ένα στοιχείο στρώνει και δωμάτιο και πιο ψηλό έρκερ."""
    vima, emvado = float(par["dapedo_vima_stathmis_m"]), float(par["elaxisto_kommati_m2"])
    return [(p.z, p.q) for p in sk.patimata([t.plegma], vima, emvado)] or [(t.zmax, apotyposa(t.plegma))]


def dapedo_domatiou(m: Montelo, d: Xoros, z: float, par: Mapping[str, Any]) -> float | None:
    """Πόσο πάνω από τη στάθμη ``z`` του ορόφου είναι το τελικό δάπεδο του δωματίου (m)· ``None`` = δεν υπάρχει.

    Η στάθμη που στρώνει το μεγαλύτερο μέρος του δωματίου, και τουλάχιστον το μισό του (ADR-0022).
    """
    ana: dict[float, float] = {}
    for zmax, q in m.dapeda:
        if z < zmax <= z + float(par["dapedo_megisto_paxos_m"]) and (emb := q.intersection(d.kato).area) > 0:
            ana[round(zmax - z, 3)] = ana.get(round(zmax - z, 3), 0.0) + emb
    pano, emb = max(ana.items(), key=lambda t: (t[1], t[0]), default=(0.0, 0.0))
    return pano if emb >= d.kato.area / 2 > 0 else None


# -------------------------------------------------------------------------------------------------------- γεωμετρία


class Plaisio:
    """Κόσμος (m) → σελίδα (εκ.): x = (X − x0)·k, z = (Y − y0)·k."""

    def __init__(self, timi: Mapping[str, float]) -> None:
        self.x0, self.y0, self.k = float(timi["x0"]), float(timi["y0"]), float(timi["ana_metro"])

    def simeio(self, x: float, y: float) -> list[float]:
        return [round((x - self.x0) * self.k, 1), round((y - self.y0) * self.k, 1)]

    def polygono(self, q: Any) -> list[list[float]]:
        c = list(q.exterior.coords)[:-1]
        ap: list[list[float]] = []
        for x, y in c:
            s = self.simeio(x, y)
            if not ap or s != ap[-1]:
                ap.append(s)
        if len(ap) > 1 and ap[0] == ap[-1]:
            ap.pop()
        return ap

    def orthogonio(self, g: Any) -> list[float]:
        x0, y0, x1, y1 = g.bounds
        return self.simeio(x0, y0) + self.simeio(x1, y1)


# ------------------------------------------------------------------------------------------------- δοκοί (ορθογώνια)

Orth = tuple[float, float, float, float]


def orthogonia_kommatiou(q: Any, anoxi_sximatos: float) -> list[Orth]:
    """Ορθογώνια (x0, y0, x1, y1, σε m) που καλύπτουν το πολύγωνο ``q``.

    Ορθογώνιο κομμάτι ⇒ το κουτί του. Αλλιώς (Γ, Τ, λοξό) ανάλυση σε κάναβο από τις κορυφές του, ώστε η σελίδα
    (που δέχεται μόνο [x0, z0, x1, z1]) να μη ζωγραφίζει το περιβάλλον κουτί όλου του σχήματος.
    """
    x0, y0, x1, y1 = q.bounds
    if q.area >= (1.0 - anoxi_sximatos) * (x1 - x0) * (y1 - y0):
        return [(x0, y0, x1, y1)]
    korifes = list(q.exterior.coords) + [c for r in q.interiors for c in r.coords]
    xs = sorted({round(float(c[0]), 4) for c in korifes})
    ys = sorted({round(float(c[1]), 4) for c in korifes})
    grammes: list[list[Orth]] = []
    for ya, yb in itertools.pairwise(ys):
        seira: list[Orth] = []
        for xa, xb in itertools.pairwise(xs):
            kelli = box(xa, ya, xb, yb)
            if q.intersection(kelli).area < 0.5 * kelli.area:
                continue
            if seira and abs(seira[-1][2] - xa) < 1e-9:
                seira[-1] = (seira[-1][0], ya, xb, yb)
            else:
                seira.append((xa, ya, xb, yb))
        grammes.append(seira)
    return [r for seira in grammes for r in seira]


def synenosi_orthogonion(orth: list[Orth], anoxi: float) -> list[Orth]:
    """Συγχώνευση: διαδοχικά τμήματα της ίδιας δοκού (ίδια ζώνη, κοινή ακμή) γίνονται ένα· όποιο ορθογώνιο
    περιέχεται σε άλλο φεύγει (διπλά / επικαλυπτόμενα κουτιά ⇒ z-fighting στη σελίδα)."""
    r = [tuple(map(float, o)) for o in orth]
    allagi = True
    while allagi:
        allagi = False
        for i in range(len(r)):
            for j in range(len(r)):
                if i == j:
                    continue
                a, b = r[i], r[j]
                mesa = a[0] >= b[0] - anoxi and a[1] >= b[1] - anoxi and a[2] <= b[2] + anoxi and a[3] <= b[3] + anoxi
                idia_y = abs(a[1] - b[1]) <= anoxi and abs(a[3] - b[3]) <= anoxi
                idia_x = abs(a[0] - b[0]) <= anoxi and abs(a[2] - b[2]) <= anoxi
                agigi_x = a[0] <= b[2] + anoxi and b[0] <= a[2] + anoxi
                agigi_y = a[1] <= b[3] + anoxi and b[1] <= a[3] + anoxi
                if mesa:
                    neo = b
                elif (idia_y and agigi_x) or (idia_x and agigi_y):
                    neo = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
                else:
                    continue
                r = [x for k, x in enumerate(r) if k not in (i, j)] + [neo]
                allagi = True
                break
            if allagi:
                break
    return sorted((o[0], o[1], o[2], o[3]) for o in r)


def _grammi_axona(q: Any) -> tuple[tuple[float, float], tuple[float, float]]:
    """Ο μακρύς άξονας του ορθογωνίου ελάχιστου εμβαδού (μέσα των κοντών πλευρών)."""
    r = q.minimum_rotated_rectangle
    if r.geom_type != "Polygon":
        x0, y0, x1, y1 = q.bounds
        return (x0, y0), (x1, y1)
    c = list(r.exterior.coords)[:4]
    a, b = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    if a >= b:
        p0 = ((c[1][0] + c[2][0]) / 2, (c[1][1] + c[2][1]) / 2)
        p1 = ((c[3][0] + c[0][0]) / 2, (c[3][1] + c[0][1]) / 2)
    else:
        p0 = ((c[0][0] + c[1][0]) / 2, (c[0][1] + c[1][1]) / 2)
        p1 = ((c[2][0] + c[3][0]) / 2, (c[2][1] + c[3][1]) / 2)
    return (p0, p1) if (p0[0], p0[1]) <= (p1[0], p1[1]) else (p1, p0)


def _monadiaio(line: list[float]) -> tuple[float, float]:
    x0, z0, x1, z1 = line
    mikos = math.hypot(x1 - x0, z1 - z0) or 1.0
    return (x1 - x0) / mikos, (z1 - z0) / mikos


def _r1(v: float) -> float:
    return round(float(v), 1)


def _emvado_simeiou(x: float, z: float, rooms: list[dict[str, Any]]) -> float:
    """Το εμβαδό του δωματίου (σε συντεταγμένες σελίδας) που περιέχει το σημείο· 0 = έξω από το ακίνητο."""
    s = Point(x, z)
    return max((Polygon(r["p"]).area for r in rooms if len(r["p"]) >= 3 and Polygon(r["p"]).covers(s)), default=0.0)


def _fylla_portas(
    line: list[float],
    rooms: list[dict[str, Any]],
    diplo: bool,
    por: Mapping[str, Any],
    fora: Fora | None = None,
) -> list[dict[str, Any]]:
    """Τα φύλλα μιας ανοιγόμενης πόρτας όπως τα θέλει η σελίδα: μεντεσές ``h``, κλειστό ``o``, ανοιχτό ``c``, ``sec``.

    Με ``fora`` γνωστού ``OperationType`` (``FORES_PORTAS``) η πόρτα ανοίγει προς τον +Y της τοποθέτησής της και ο
    μεντεσές μπαίνει στο άκρο LEFT / RIGHT (κοιτώντας προς τον +Y). Αλλιώς ανοίγει προς το μεγαλύτερο δωμάτιο
    (έξω = 0) και ο μεντεσές μένει στην αρχή της γραμμής. Η δίφυλλη χωρίζεται σε δύο φύλλα με μεντεσέδες στα άκρα.
    Η σελίδα έχει τους ίδιους άξονες με την κάτοψη του κόσμου (x → x, y → z, θετική κλίμακα).
    ``sec`` = [h, o, …τόξο…, c] όπως στο χειροποίητο A-DI-2.03.json.
    """
    x0, z0, x1, z1 = line
    mikos = math.hypot(x1 - x0, z1 - z0)
    if mikos <= 0:
        return [{"h": [_r1(x0), _r1(z0)], "o": [_r1(x0), _r1(z0)], "c": [_r1(x0), _r1(z0)], "sec": []}]
    ux, uz = (x1 - x0) / mikos, (z1 - z0) / mikos
    nx, nz = -uz, ux
    mx, mz = (x0 + x1) / 2, (z0 + z1) / 2
    d = float(por["dokimi_pleuras_cm"])
    apo_ifc = apo_ifc_portas(fora, (ux, uz))
    if apo_ifc is not None:
        plevra, fylla_ifc, aristera = apo_ifc
        diplo = fylla_ifc == 2
        if not diplo and aristera:
            (x0, z0), (x1, z1), ux, uz = (x1, z1), (x0, z0), -ux, -uz
    else:
        plevra = (
            1.0
            if _emvado_simeiou(mx + nx * d, mz + nz * d, rooms) >= _emvado_simeiou(mx - nx * d, mz - nz * d, rooms)
            else -1.0
        )
    nx, nz = nx * plevra, nz * plevra
    tm = int(por["tmimata_toxou"])
    fylla = [((x0, z0), (ux, uz), mikos / 2 if diplo else mikos)]
    if diplo:
        fylla.append(((x1, z1), (-ux, -uz), mikos / 2))
    ap = []
    for (hx, hz), (ax, az), w in fylla:
        toxo = [
            [_r1(hx + w * (math.cos(t) * ax + math.sin(t) * nx)), _r1(hz + w * (math.cos(t) * az + math.sin(t) * nz))]
            for t in (math.pi / 2 * i / tm for i in range(tm + 1))
        ]
        ap.append({"h": [_r1(hx), _r1(hz)], "o": toxo[0], "c": toxo[-1], "sec": [[_r1(hx), _r1(hz)], *toxo]})
    return ap


def apo_ifc_portas(fora: Fora | None, u: tuple[float, float]) -> tuple[float, int, bool] | None:
    """Από το IFC: (πλευρά ως προς την κάθετο (−u_z, u_x) της γραμμής, φύλλα, ο μεντεσές είναι στο τέλος της γραμμής).

    ``None`` ⇒ ισχύει ο κανόνας του μεγαλύτερου δωματίου: άγνωστο ``OperationType``, χωρίς τοποθέτηση ή +Y παράλληλος
    στη γραμμή (λάθος τοποθέτηση).
    """
    if fora is None or fora.operation not in FORES_PORTAS or fora.x is None or fora.y is None:
        return None
    ux, uz = u
    yx, yz = fora.y
    kath = -uz * yx + ux * yz
    if abs(kath) < 1e-6 * (math.hypot(yx, yz) or 1.0):
        return None
    plevra = 1.0 if kath > 0 else -1.0
    fylla, menteses = FORES_PORTAS[fora.operation]
    # LEFT κοιτώντας προς +Y = προς τον −X της πόρτας· ο μεντεσές είναι στο άκρο με τη μικρότερη προβολή στον X
    xx, xz = fora.x
    pros_x = ux * xx + uz * xz
    sto_telos = (menteses == "L" and pros_x < 0) or (menteses == "R" and pros_x > 0)
    return plevra, fylla, sto_telos


def thesi_syromenhs(q: Polygon, fora: Fora) -> Polygon:
    """Η κάτοψη του φύλλου μιας συρόμενης (μέτρα κόσμου): ανοιχτό, δίπλα στο άνοιγμα, στο επίπεδο της πόρτας.

    ``q`` = το αποτύπωμα της πόρτας στο άνοιγμα. Δίφυλλη, ή χωρίς τοποθέτηση κατά μήκος του: το ίδιο το ``q``.
    """
    menei = FORES_SYROMENHS.get(fora.operation or "", "")
    if not menei or fora.x is None:
        return q
    (x0, y0), (x1, y1) = _grammi_axona(q)
    mikos = math.hypot(x1 - x0, y1 - y0)
    if mikos <= 0:
        return q
    ux, uy = (x1 - x0) / mikos, (y1 - y0) / mikos
    pros_x = ux * fora.x[0] + uy * fora.x[1]
    if abs(pros_x) < 0.5:  # ο X της τοποθέτησης δεν είναι κατά μήκος του ανοίγματος
        return q
    s = mikos * (1.0 if pros_x > 0 else -1.0) * (1.0 if menei == "R" else -1.0)
    return translate(q, ux * s, uy * s)


def _diastaseis(rooms: list[dict[str, Any]], alla: list[list[float]], apostasi: float) -> list[dict[str, Any]]:
    """Οι συνολικές διαστάσεις (``symvola`` t="dim") του ακινήτου: πλάτος κάτω και βάθος αριστερά, έξω από όλα."""
    sim = [p for r in rooms for p in r["p"]]
    if not sim:
        return []
    xs, zs = [p[0] for p in sim], [p[1] for p in sim]
    xa, xb, za, zb = min(xs), max(xs), min(zs), max(zs)
    oxa = min([xa, *(p[0] for p in alla)])
    oza = min([za, *(p[1] for p in alla)])
    return [
        {"t": "dim", "x0": _r1(xa), "z0": _r1(za), "x1": _r1(xb), "z1": _r1(za), "off": round(oza - za - apostasi),
         "txt": str(round(xb - xa))},
        {"t": "dim", "x0": _r1(xa), "z0": _r1(za), "x1": _r1(xa), "z1": _r1(zb), "off": round(oxa - xa - apostasi),
         "txt": str(round(zb - za))},
    ]  # fmt: skip


def _dekadiko(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}".replace(".", ",")


# ----------------------------------------------------------------------------------------------------------- γεννήτρια


@dataclass
class Meleti:
    kodikos: str
    dedomena: dict[str, Any]
    elleipsi: list[str]
    leipoun_id: list[str]
    orofos: str = ""
    z: float = 0.0  # στάθμη του ορόφου στο IFC
    pano: list[Meleti] = field(default_factory=list)  # τα επόμενα επίπεδα (μεζονέτα), από κάτω προς τα πάνω
    epipla_montelou: int = 0  # πόσα έπιπλα (όχι είδη υγιεινής) έχει το ίδιο το αρχιτεκτονικό

    @property
    def epipeda(self) -> list[Meleti]:
        return [self, *self.pano]


def _orofos_info(orofoi: list[Orofos], onoma: str | None, ypsos_default: float) -> tuple[float, float]:
    for i, o in enumerate(orofoi):
        if o.onoma == onoma:
            epomenos = orofoi[i + 1].z if i + 1 < len(orofoi) else o.z + ypsos_default
            return o.z, epomenos
    raise ValueError(f"ο όροφος {onoma} δεν υπάρχει στο IFC")


def _lektiko_orofou(onoma: str) -> str:
    try:
        n = int(onoma)
    except ValueError:
        return onoma
    if n < 0:
        return "Υπόγειο" if n == -1 else f"{-n}ο υπόγειο"
    return "Ισόγειο" if n == 0 else f"{n}ος"


def _onoma_orofou(onoma: str, z: float) -> str:
    return f"{_lektiko_orofou(onoma)} · στάθμη IFC {z:+.2f}".replace(".", ",")


def _syntomo(longname: str | None, kodikos: str) -> str:
    m = re.search(r"[Α-ΩA-Z]\d+\.\d+", longname or "")
    return m.group(0) if m else kodikos


def _typos(kodikos: str, par: Mapping[str, Any]) -> str:
    meri = kodikos.split("-")
    typoi: dict[str, str] = par["typoi_akiniton"]
    return typoi.get(meri[1], meri[1]) if len(meri) > 2 else "Ακίνητο"


def _ktirio(kodikos: str) -> str:
    k = kodikos.split("-")[0]
    return LATINIKA_KTIRIA.get(k, k)


def _katigoria(xoros: Any, par: Mapping[str, Any]) -> tuple[str, str]:
    """(κατηγορία δωματίου, σημείωση). Όταν το όνομα του χώρου λέει άλλη χρήση από την ``Category``, ισχύει το όνομα.

    Η χρήση από το όνομα έχει μία πηγή, το λεξιλόγιο του ``domatia.katigoria`` (αυτό γράφει και την ``Category``).
    """
    katig = str(uel.get_pset(xoros, "Pset_SpaceCommon", "Category") or "ΛΟΙΠΑ")
    onoma = str(xoros.LongName or "")
    apo_onoma = katigoria_apo_onoma(onoma)[0]
    if apo_onoma in (LOIPA, katig) or katig in par["onoma_symvato_me_katigoria"].get(apo_onoma, []):
        return katig, ""
    return apo_onoma, f"δωμάτιο {xoros.Name}: Category «{katig}», όνομα «{onoma}»: ισχύει το όνομα"


def _domatia_selidas(
    domatia: list[Xoros], par: Mapping[str, Any], pl: Plaisio, dapeda: Mapping[str, float]
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """(δωμάτια, ids που ζητά η σελίδα και λείπουν, σημειώσεις για την κατηγορία)."""
    kat: dict[str, Any] = par["katigories"]
    eggrafes = []
    simeioseis = []
    for d in domatia:
        ps = uel.get_psets(d.e)
        katig, simeiosi = _katigoria(d.e, par)
        simeioseis += [simeiosi] if simeiosi else []
        qto = ps.get("Qto_SpaceBaseQuantities", {})
        emb = qto.get("NetFloorArea") or qto.get("GrossFloorArea") or d.kato.area
        ypsos = qto.get("Height")
        if ypsos:  # καθαρό ύψος: από το τελικό δάπεδο, όχι από την πλάκα όπου ξεκινά το σώμα του χώρου
            ypsos = float(ypsos) * (0.001 if float(ypsos) > 20 else 1.0)
            ypsos -= max(0.0, dapeda.get(str(d.e.GlobalId), -math.inf) - (d.zmin or 0.0))
        eggrafes.append((d, katig, round(float(emb), 2), ypsos))
    # το μεγαλύτερο δωμάτιο κάθε κατηγορίας παίρνει το id της σελίδας
    dothike: dict[str, str] = {}
    for d, katig, _emb, _ in sorted(eggrafes, key=lambda t: (-t[2], str(t[0].e.Name))):
        idd = (kat.get(katig) or {}).get("id")
        if idd and idd not in dothike.values():
            dothike[str(d.e.GlobalId)] = idd
    ap = []
    for d, katig, emb, ypsos in sorted(eggrafes, key=lambda t: str(t[0].e.Name)):
        k = kat.get(katig) or kat["ΛΟΙΠΑ"]
        q = max(kommatia(d.kato.simplify(0.002)), key=lambda x: x.area)
        lab = q.representative_point()
        hk = _dekadiko(ypsos) if ypsos else ""
        ap.append(
            {
                "id": dothike.get(str(d.e.GlobalId), str(d.e.Name)),
                "name": str(d.e.LongName or d.e.Name),
                "p": pl.polygono(q),
                "area": emb,
                "lab": [round(v) for v in pl.simeio(lab.x, lab.y)],
                "zwnh": k["zwnh"],
                "hk": hk,
                "hn": "",
                "fill": k["fill"],
                "kodikos": str(d.e.Name),
                "global_id": str(d.e.GlobalId),
                "katigoria": katig,
            }
        )
    leipoun = [i for i in par["apaitoumena_id"] if i not in {r["id"] for r in ap}]
    return ap, leipoun, simeioseis


def _yliko_toixou(
    t: Stoixeio,
    q: Any,
    kato: Any,
    alla_akinita: Any,
    koinoxrista: Any,
    ola: Any,
    par: Mapping[str, Any],
) -> str:
    on = par["onomata"]
    if t.e.is_a("IfcColumn") or any(_exei(y, on["skyrodema_ylika"]) for y in _ylika(t.e)):
        return "ΣΚΥΡΟΔΕΜΑ"
    if orthogonio(q)[1] <= par["orio_toixou_10_m"]:
        return "ΤΟΥΒΛΟ_10"
    elegxos = q.buffer(par["geitonia_m"])
    elaxisto = 0.01
    if elegxos.intersection(alla_akinita).area > elaxisto:
        return "ΜΕΣΟΤΟΙΧΙΑ"
    if elegxos.intersection(koinoxrista).area > elaxisto:
        return "ΚΟΙΝΟΧΡΗΣΤΟ"
    if elegxos.difference(ola).area > elaxisto:
        return "ΟΡΘΟBLOCK"
    return "ΕΣΩΤ_25"


def anikei_sto_akinito(q: Any, diko: Any, dika_domatia: Any, alla: Any) -> bool:
    """Ανήκει το άνοιγμα ``q`` (κάτοψη) στο ακίνητο; Όχι αν είναι πιο κοντά σε άλλο ακίνητο του ορόφου.

    Το άνοιγμα ανήκει στο ακίνητο όταν ακουμπά το περίγραμμά του ή δικό του IfcSpace. Αν απέχει λιγότερο
    από άλλο ακίνητο (π.χ. η εξώπορτα του γείτονα στον ίδιο διάδρομο), ανήκει σε εκείνο. Σε ισοπαλία
    αποφασίζει το εμβαδόν που πέφτει μέσα σε κάθε πλευρά· σε πλήρη ισοπαλία (κοινό άνοιγμα) μένει.
    """
    d_diko = min((q.distance(g) for g in (diko, dika_domatia) if not g.is_empty), default=math.inf)
    if alla.is_empty:
        return True
    d_alla = q.distance(alla)
    if d_diko != d_alla:
        return bool(d_diko < d_alla)
    return bool(q.intersection(diko).area >= q.intersection(alla).area)


def kleistoi_xoroi(m: Montelo, orofos: Any, ypaithrioi: Iterable[str]) -> Any:
    """Η ένωση των κλειστών χώρων του ορόφου· οι υπαίθριοι (εξώστης, ημιυπαίθριος, αυλή) δεν κλείνουν τίποτα."""
    return enosi(
        [x.kato for x in [*m.akinita, *m.domatia] if x.orofos == orofos]
        + [x.kato for x in m.alloi_xoroi if x.orofos == orofos and str(x.e.ObjectType or "") not in ypaithrioi]
    )


def plakes_akinitou(
    plakes: list[Any], diko: Any, alla: Any, perithorio: float, meridio: float, prosopsi: float
) -> list[Any]:
    """Οι πλάκες εξώστη (κάτοψη) που ακουμπούν στο ακίνητο ``diko`` και δεν είναι του γείτονα.

    Μένει όποια έχει στο ακίνητο πρόσοψη τουλάχιστον ``prosopsi`` ή τουλάχιστον ``meridio`` του εμβαδού που πέφτει
    στο περιθώριο των ακινήτων· αλλιώς είναι του άλλου ακινήτου και απλώς ακουμπά στη γωνία. Κοινή πλάκα μπροστά σε
    δύο ακίνητα μένει και στα δύο.
    """
    zona, zona_allon = (g.buffer(perithorio, join_style=2) for g in (diko, alla))
    ap = []
    for q in plakes:
        if not q.intersects(zona):
            continue
        tomi = q.intersection(zona)
        x0, y0, x1, y1 = tomi.bounds
        ksena = q.intersection(zona_allon).area
        if max(x1 - x0, y1 - y0) >= prosopsi or tomi.area >= meridio * (tomi.area + ksena):
            ap.append(q)
    return ap


def kleistos_xoros(xoroi: Any, toixoi: list[Any], perithorio: float, anoxi_m2: float) -> Any:
    """Κάτοψη του κλειστού χώρου ως την εξωτερική όψη των τοίχων (χωρίς την επένδυση).

    ``xoroi``: η ένωση των κλειστών χώρων του ορόφου. Από τα ``toixoi`` (τοίχοι, πρέκια) μπαίνει όποιο κομμάτι είναι
    ολόκληρο ως ``perithorio`` έξω από αυτούς· στηθαίο ή κολόνα πάνω στον εξώστη βγαίνει πιο έξω και δεν τον κόβει.
    """
    zona = xoroi.buffer(perithorio, join_style=2)
    return enosi([xoroi] + [q for g in toixoi for q in kommatia(g) if q.difference(zona).area < anoxi_m2])


def plakes_ektos(plakes: list[Any], kleisto: Any, elaxisto: float) -> list[Any]:
    """Τα κομμάτια των πλακών έξω από τον κλειστό χώρο· κομμάτι κάτω από ``elaxisto`` είναι θραύσμα και φεύγει."""
    return [q for p in plakes for q in kommatia(p.difference(kleisto)) if q.area >= elaxisto]


def mikos_epafis(a: Any, b: Any, anoxi: float) -> float:
    """Το μεγαλύτερο συνεχές μήκος που ακουμπούν δύο πλάκες με αρμό ως ``anoxi``· περίπου 0 αν είναι μόνο γωνία."""
    mikos = 0.0
    for q in kommatia(a.buffer(anoxi / 2, join_style=2).intersection(b.buffer(anoxi / 2, join_style=2))):
        ak = list(q.minimum_rotated_rectangle.exterior.coords)
        mikos = max(mikos, math.dist(ak[0], ak[1]) - anoxi, math.dist(ak[1], ak[2]) - anoxi)
    return mikos


def enosi_plakon(plakes: list[Any], anoxi: float, elaxisti_epafi: float, portes: Any = None) -> tuple[Any, list[Any]]:
    """Ο εξώστης ως ένα πολύγωνο και τα κομμάτια που μένουν χωριστά.

    Ενώνονται πλάκες με αρμό ως ``anoxi`` που ακουμπούν σε μήκος τουλάχιστον ``elaxisti_epafi``· επαφή ή μικρή
    επικάλυψη σε γωνία δεν ενώνει. Ο εξώστης είναι το κομμάτι που περιέχει τη μεγαλύτερη πλάκα· με ``portes`` (η ζώνη
    γύρω από τις μπαλκονόπορτες του ακινήτου) μόνο ανάμεσα σε όσα κομμάτια ανοίγει δική του πόρτα.
    """
    omades: list[list[Any]] = []
    for p in plakes:
        dikes = [o for o in omades if any(mikos_epafis(p, q, anoxi) >= elaxisti_epafi for q in o)]
        omades = [o for o in omades if not any(o is d for d in dikes)] + [[p, *(q for o in dikes for q in o)]]
    meri = [
        q.simplify(1e-6)
        for o in omades
        for q in kommatia(unary_union(o).buffer(anoxi / 2, join_style=2).buffer(-anoxi / 2, join_style=2))
    ]
    dika = [q for q in meri if portes is not None and q.intersects(portes)] or meri
    megalyteri = max(
        (p for p in plakes if any(q.intersection(p).area > p.area / 2 for q in dika)), key=lambda g: g.area
    )
    kyrio = max(dika, key=lambda q: q.intersection(megalyteri).area)
    return kyrio, [q for q in meri if q is not kyrio]


def _epipla_ifc(
    m: Montelo,
    dom: list[Xoros],
    rooms: list[dict[str, Any]],
    z: float,
    z_epomenou: float,
    pl: Plaisio,
    endeixi: str,
    dapeda: Mapping[str, float],
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """#448: τα IfcFurniture / IfcSanitaryTerminal των δωματίων (έπιπλα, ελλείψεις, ids των δωματίων τους).

    Ένα έπιπλο ανήκει σε δωμάτιο αν περιέχεται σε αυτό (IfcRelContainedInSpatialStructure) ή αν το κέντρο του
    αποτυπώματός του πέφτει στο δωμάτιο και η βάση του είναι στον όροφο. Ιδιότητες από το ``PSET_EPIPLOU``.
    """
    room_tou = {r["global_id"]: r for r in rooms}
    epipla: list[dict[str, Any]] = []
    elleipsi: list[str] = []
    dwmatia: list[str] = []
    for t in sorted(m.epipla, key=lambda t: str(t.e.GlobalId)):
        kato = apotyposa(t.plegma)
        if kato.is_empty:
            continue
        q = max(kommatia(kato), key=lambda x: x.area)
        cont = uel.get_container(t.e)
        d = next((d for d in dom if cont is not None and d.e.id() == cont.id()), None)
        if d is None and z - 0.05 <= t.zmin < z_epomenou:
            kentro = q.representative_point()
            d = next((d for d in dom if d.kato.contains(kentro)), None)
        if d is None or str(d.e.GlobalId) not in room_tou:
            continue
        r = room_tou[str(d.e.GlobalId)]
        ps = uel.get_psets(t.e)
        ep = ps.get(PSET_EPIPLOU, {})
        onoma = str(t.e.Name or "ΕΠΙΠΛΟ")
        kwdikos = str(ep.get("Kwdikos") or "")
        anoigma = str(ep.get("Anoigma") or "")
        fora = str(ep.get("Fora") or "")
        typos_ifc = str(uel.get_predefined_type(t.e) or "")
        zitoyntai = t.e.is_a("IfcFurniture")  # το ids/EPIPLA.ids ζητά το PSET_EPIPLOU μόνο από έπιπλα
        if zitoyntai and not kwdikos:
            elleipsi.append(f"έπιπλο {onoma} ({r['id']}): χωρίς Kwdikos ({PSET_EPIPLOU})")
        if zitoyntai and not anoigma:
            elleipsi.append(f"έπιπλο {kwdikos or onoma} ({r['id']}): χωρίς Anoigma ({PSET_EPIPLOU})")
        elif anoigma == "ΑΝΟΙΓΟΜΕΝΗ" and not fora:
            elleipsi.append(f"έπιπλο {kwdikos or onoma} ({r['id']}): ανοιγόμενο χωρίς Fora ({PSET_EPIPLOU})")
        y0, y1 = ep.get("Y0_cm"), ep.get("Y1_cm")
        if y0 is None or y1 is None:
            if zitoyntai:
                elleipsi.append(f"έπιπλο {kwdikos or onoma} ({r['id']}): χωρίς Y0_cm / Y1_cm, ύψη από τη γεωμετρία")
            zd = z + dapeda.get(str(d.e.GlobalId), 0.0)
            y0, y1 = round(max(t.zmin - zd, 0.0) * 100.0, 1), round((t.zmax - zd) * 100.0, 1)
        koino = ps.get("Pset_FurnitureTypeCommon", {})
        epipla.append(
            {
                "n": kwdikos or onoma,
                "kwd": str(t.e.Tag or ""),
                "perigrafh": str(t.e.Description or koino.get("Reference") or onoma),
                "syntomo": "",
                "xwros": r["name"],
                "p": pl.polygono(q),
                "y0": float(y0),
                "y1": float(y1),
                "kokkino": False,
                "tag": [],
                "protasi": endeixi,
                "anoigma": anoigma,
                "fora": fora,
                "typos_ifc": "" if typos_ifc == "NOTDEFINED" else typos_ifc,
                "global_id": str(t.e.GlobalId),
            }
        )
        if r["id"] not in dwmatia:
            dwmatia.append(r["id"])
    return epipla, elleipsi, dwmatia


def katataxi_diktyon(m: Montelo, par: Mapping[str, Any]) -> di.Katataxi:
    """Ποιο στοιχείο των Η/Μ πέφτει σε ποιο δωμάτιο: μία φορά για όλο το κτίριο, όποια ακίνητα κι αν ζητήθηκαν."""
    if m.katataxi is None:
        orofoi = {o.onoma for o in m.orofoi}
        theseis = [
            di.Thesi(
                str(d.e.GlobalId),
                d.kato,
                *_orofos_info(m.orofoi, d.orofos, par["ypsos_orofou_m"]),
                kouzina=_katigoria(d.e, par)[0] == "ΚΟΥΖΙΝΑ",
                akinito=str(d.e.Name or "").rpartition("-")[0],
            )
            for d in m.domatia
            if d.orofos in orofoi
        ]
        m.katataxi = di.katataxe(m.diktya or di.Diktya(), theseis, par["diktya"], float(par["elaxisto_kommati_m2"]))
    return m.katataxi


def _zeygi(palia: list[tuple[str, Any]], nea: list[di.Eidos]) -> dict[int, int]:
    """Αντιστοίχιση ένα προς ένα με το πιο κοντινό: ``{θέση στα nea: θέση στα palia}``· ό,τι περισσεύει λείπει."""
    zeygi: dict[int, int] = {}
    apostaseis = sorted(
        (round(q.centroid.distance(e.q.centroid), 4), i, j) for i, e in enumerate(nea) for j, (_, q) in enumerate(palia)
    )
    for _, i, j in apostaseis:
        if i not in zeygi and j not in zeygi.values():
            zeygi[i] = j
    return zeygi


def _monadikoi_kodikoi(eidi: list[dict[str, Any]], piasmenoi: Set[str]) -> None:
    """Δικός του κωδικός σε κάθε είδος των Η/Μ, με τη σειρά που δόθηκαν (ADR-0016, #606).

    Ο πρώτος κρατά το `Tag`, οι επόμενοι παίρνουν `.2`, `.3`, …· όσοι δεν έχουν `Tag` παίρνουν `ΗΜ01`, `ΗΜ02`, …
    Οι `piasmenoi` (αρχιτεκτονικό) μένουν εκεί. Κωδικός που είναι `Tag` άλλου είδους δεν δίνεται ως κατάληξη.
    """
    tags = {str(x["kwd"]) for x in eidi if x["kwd"]} | piasmenoi
    dothikan = set(piasmenoi)
    for x in eidi:
        if not (tag := str(x["kwd"])):
            continue
        if tag in dothikan:
            x["kwd"] = next(k for i in itertools.count(2) if (k := f"{tag}.{i}") not in dothikan | tags)
        dothikan.add(x["kwd"])
    kodikoi = (k for i in itertools.count(1) if (k := f"ΗΜ{i:02d}") not in dothikan)
    for x in eidi:
        x["kwd"] = x["kwd"] or next(kodikoi)


def _eidi_diktyon(
    m: Montelo,
    rooms: list[dict[str, Any]],
    z: float,
    z_epomenou: float,
    pl: Plaisio,
    epipla: list[dict[str, Any]],
    par: Mapping[str, Any],
    kan: Mapping[str, Any],
    dapeda: Mapping[str, float],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, list[list[float]]]], list[str]]:
    """Είδη και κουτιά των μοντέλων Η/Μ στα δωμάτια, οι παροχές συσκευών ανά δωμάτιο και όσα δεν συμφωνούν (ADR-0016).

    Μία πηγή ανά είδος: το αρχιτεκτονικό, μετά τα Η/Μ με τη σειρά που δόθηκαν. Μέσα στο ίδιο δωμάτιο (με το id του),
    είδη της ίδιας οικογένειας ταιριάζουν ένα προς ένα με το πιο κοντινό τους· όσα ταίριαξαν δεν σχεδιάζονται δεύτερη
    φορά και γράφεται η διαφορά θέσης, όσα περίσσεψαν σχεδιάζονται. Τα κουτιά κόβονται στο δωμάτιο.
    """
    if m.diktya is None:
        return [], {}, []
    dp, kt = par["diktya"], katataxi_diktyon(m, par)
    xwroi = Xwroi(rooms, polygono)
    apo_arx = {id(xwroi.room[k]): v for k, v in xwroi.ana_xwro(epipla).items() if k in xwroi.room}
    ap: list[tuple[str, dict[str, Any]]] = []
    # είδος που το δίκτυο το έχει αλλά η θέση του δεν έχει αποφασιστεί: δεν σχεδιάζεται και γράφεται
    ypo_meleti = sorted(set().union(*m.diktya.ypo_meleti.values()))
    elleipsi: list[str] = [str(dp["thesi_ypo_meleti"][n]) for n in ypo_meleti]
    paroxes: dict[str, dict[str, list[list[float]]]] = {}

    def grapse(r: Mapping[str, Any], e: di.Eidos, q: Any, n: str, perigrafh: str) -> None:
        zd = z + dapeda.get(str(r["global_id"]), 0.0)  # τελικό δάπεδο· κουτί που έρχεται από κάτω ξεκινά εκεί
        eggrafi = {
            "n": n,
            "kwd": e.kwd,
            "perigrafh": perigrafh,
            "syntomo": "",
            "xwros": r["name"],
            "p": pl.polygono(q),
            "y0": round(max(e.zmin - zd, 0.0) * 100.0, 1),
            "y1": round(max(min(e.zmax, z_epomenou) - zd, 0.0) * 100.0, 1),
            "kokkino": False,
            "tag": [],
            "protasi": str(par["keimena"]["apo_diktya"]).format(arxeio=e.arxeio),
            "anoigma": "",
            "fora": "",
            "typos_ifc": e.typos_ifc,
            "global_id": e.global_id,
        }
        ap.append((e.global_id, eggrafi))

    for r in rooms:
        kl = r["global_id"]
        elleipsi += kt.konta.get(kl, [])
        elleipsi += [
            f"άγνωστο είδος {e.onoma} ({r['id']}): το {e.arxeio} δεν του δίνει γνωστό PredefinedType"
            f" ({e.typos_ifc or '—'}), δεν σχεδιάζεται"
            for e in kt.agnosta.get(kl, [])
        ]
        # οικογένεια → (από πού, κάτοψη) όσων έχει ήδη το δωμάτιο
        exei: dict[str, list[tuple[str, Any]]] = {}
        for x in apo_arx.get(id(r), []):
            oik = oikogeneia_syskeyis(x["n"], kan, x["typos_ifc"])
            if typos_onomatos(lexeis(x["n"]), dp["foreis_eidon"]) is None or x["typos_ifc"] in EIDH_YGIEINHS:
                exei.setdefault(oik, []).append(("αρχιτεκτονικό", Polygon(_pisw(x["p"], pl))))
        for arxeio in [p["arxeio"] for p in m.diktya.piges]:
            ana_oik: dict[str, list[di.Eidos]] = {}
            for e in kt.eidi.get(kl, []):
                if e.arxeio == arxeio:
                    ana_oik.setdefault(oikogeneia_syskeyis(e.n, kan, e.typos_ifc), []).append(e)
            for oik, nea in ana_oik.items():
                palia = list(exei.get(oik, []))
                zeygi = _zeygi(palia, nea)
                for i, e in enumerate(nea):
                    if i in zeygi:
                        apo, q = palia[zeygi[i]]
                        if (apost := q.centroid.distance(e.q.centroid)) > dp["anoxi_idiou_eidous_m"]:
                            elleipsi.append(
                                f"{e.n} {e.onoma} ({r['id']}): το {arxeio} το έχει {round(apost * 100)} εκ. πιο πέρα"
                                f" από το {apo}· σχεδιάζεται του {apo}"
                            )
                        continue
                    if palia:
                        elleipsi.append(f"{e.n} {e.onoma} ({r['id']}): μόνο στο {arxeio}, το {palia[0][0]} δεν το έχει")
                    a, b = sorted((round(v * 100) for v in orthogonio(e.q)[:2]), reverse=True)
                    n = e.n if e.n in dp["xoris_diastaseis"] else f"{e.n}_{a}x{b}"
                    grapse(r, e, e.q, n, n.replace("_", " ").capitalize())
                    exei.setdefault(oik, []).append((arxeio, e.q))
        koutia: list[tuple[str, Any]] = []
        for e, q in kt.kalymmata.get(kl, []):
            idio = next((a for a, k in koutia if a != e.arxeio and k.intersection(q).area >= q.area / 2), None)
            if idio is not None:  # το ίδιο κουτί και στο άλλο μοντέλο
                continue
            koutia.append((e.arxeio, q))
            a, b = sorted((round(v * 100) for v in orthogonio(q)[:2]), reverse=True)
            grapse(r, e, q, e.n, f"{e.n.replace('_', ' ').capitalize()} {a}×{b}")
        for p in kt.paroxes.get(kl, []):
            theseis = paroxes.setdefault(r["id"], {}).setdefault(p.n, [])
            theseis.append(pl.simeio(p.x, p.y))
            if len(theseis) == 2:
                elleipsi.append(f"{p.n} ({r['id']}): δύο ή περισσότερες παροχές, μετρά η πιο κοντινή στη συσκευή")
    # σειρά που δεν εξαρτάται από τα δωμάτια ή τη σειρά ανάγνωσης: GlobalId, μετά θέση (κομμάτια του ίδιου στοιχείου)
    eidi = [x for _, x in sorted(ap, key=lambda t: (t[0], sorted(map(tuple, t[1]["p"])), t[1]["y0"]))]
    _monadikoi_kodikoi(eidi, {str(x["kwd"]) for x in epipla if x["kwd"]})
    return eidi, paroxes, elleipsi


def _syllektes_diktyon(
    m: Montelo,
    rooms: list[dict[str, Any]],
    z: float,
    pl: Plaisio,
    par: Mapping[str, Any],
    dapeda: Mapping[str, float],
) -> list[dict[str, Any]]:
    """Συλλέκτες και υποπίνακες των μοντέλων Η/Μ, σύμβολα «box» στη θέση τους· γειτονικοί ίδιοι γίνονται ένα κουτί."""
    if m.diktya is None:
        return []
    kt, ap = katataxi_diktyon(m, par), []
    for r in rooms:
        zd = z + dapeda.get(str(r["global_id"]), 0.0)
        ana: dict[str, list[di.Eidos]] = {}
        for e in kt.syllektes.get(str(r["global_id"]), []):
            ana.setdefault(e.n, []).append(e)
        for lab, es in sorted(ana.items()):
            omades = unary_union([e.q.buffer(par["diktya"]["anoxi_omadas_syllekton_m"] / 2) for e in es])
            for omada in kommatia(omades):
                dikoi = [e for e in es if e.q.intersects(omada)]
                x0, y0, x1, y1 = unary_union([e.q for e in dikoi]).bounds
                (sx0, sz0), (sx1, sz1) = pl.simeio(x0, y0), pl.simeio(x1, y1)
                ypsi = [min(e.zmin for e in dikoi) - zd, max(e.zmax for e in dikoi) - zd]
                ap.append(
                    {"t": "box", "x0": sx0, "z0": sz0, "x1": sx1, "z1": sz1, "lab": lab}
                    | {"y": [round(v * 100.0, 1) for v in ypsi], "xwros": r["name"], "apo": dikoi[0].onoma}
                    | {"protasi": str(par["keimena"]["apo_diktya"]).format(arxeio=dikoi[0].arxeio), "apo_montelo": True}
                )
    return ap


def _onomase_kouzina(
    epipla: list[dict[str, Any]],
    paroxes: Mapping[str, Mapping[str, Any]],
    rooms: list[dict[str, Any]],
    dp: Any,
    anoxi_paroxis: float,
) -> list[str]:
    """Κομμάτια κουζίνας χωρίς ρόλο στο αρχιτεκτονικό: ο ρόλος βγαίνει από τον νεροχύτη και τις παροχές (ADR-0016)."""
    elleipsi: list[str] = []
    agnosto = str(dp["agnosto_kommati"])
    xwroi = Xwroi(rooms, polygono)
    xoros_tou = {id(e): id(xwroi.room[k]) for k, v in xwroi.ana_xwro(epipla).items() if k in xwroi.room for e in v}
    for r in rooms:
        dika = [e for e in epipla if xoros_tou.get(id(e)) == id(r)]
        kom = {str(e["global_id"]): e for e in dika if str(e["n"]).startswith(agnosto)}
        ner = next((e for e in dika if e["typos_ifc"] == "SINK"), None)
        if not kom:
            continue
        if ner is None:
            elleipsi.append(f"κουζίνα ({r['id']}): {len(kom)} κομμάτια χωρίς ρόλο και χωρίς θέση νεροχύτη")
            continue
        par_dom = {n: [(float(p[0]), float(p[1])) for p in ps] for n, ps in paroxes.get(r["id"], {}).items()}
        roloi = kz.tautise(
            [(k, Polygon(e["p"])) for k, e in kom.items()],
            Polygon(ner["p"]),
            par_dom,
            dp["seira_agnoston"],
            anoxi_paroxis,
        )
        if not roloi:
            elleipsi.append(f"κουζίνα ({r['id']}): ο νεροχύτης δεν πέφτει μέσα σε κανένα κομμάτι του πάγκου")
        for k, rolos in roloi.items():
            e, psygeio = kom[k], rolos == dp["seira_agnoston"][-1]
            rolos = rolos or str(dp["seira_agnoston"][-2])
            e["n"] = rolos + str(e["n"])[len(agnosto) :]
            e["perigrafh"] = str(e["n"]).replace("_", " ").capitalize()
            e["protasi"] = f"{e['protasi']}· ο ρόλος από τον νεροχύτη και τις παροχές των Η/Μ"
            if psygeio and e["y1"] < dp["elaxisto_ypsos_psygeiou_cm"]:
                elleipsi.append(f"ψυγείο ({r['id']}): το κομμάτι του μοντέλου έχει ύψος {e['y1']:.0f} εκ.")
    return elleipsi


def _eleftheres_pleures(akmes: list[tuple[Any, Any]], diplana: BaseGeometry, anoxi: float) -> list[bool]:
    """Ποιες πλευρές δεν ακουμπούν (πάνω από το μισό τους μήκος) σε άλλο έπιπλο."""
    d = diplana.buffer(anoxi)
    return [LineString(a).intersection(d).length <= math.dist(*a) / 2 for a in akmes]


def _zwnh_mprosta(
    g: Polygon,
    q: Polygon,
    typos: Mapping[str, Any],
    ana_cm: float,
    anoxi: float,
    diplana: BaseGeometry | None = None,
    entheto: Polygon | None = None,
    vlepei: tuple[float, float] | None = None,
) -> tuple[Polygon, str, list[str]] | None:
    """Η ζώνη χρήσης ενός επίπλου (``zwnh`` του τύπου: πλάτος × βάθος ή μόνο βάθος), κεντραρισμένη μπροστά του,
    το όνομά της και όσα της κόβει ο χώρος (``_komena``).

    Πλάτη = η πλευρά που ακουμπά στον τοίχο (μέσο ως ``anoxi`` από το περίγραμμα· αλλιώς η πιο κοντινή), μπροστά =
    η απέναντι, όποιο μήκος κι αν έχει. Σε γωνία (δύο πλευρές στον τοίχο) διαλέγουν τα ``platos`` / ``vathos`` του
    τύπου· σε ισοπαλία, κλειδί από τη γεωμετρία (όχι από τη σειρά των κορυφών). Όπως το ``sto_toixo`` (#448).
    ``diplana``: τα άλλα έπιπλα του χώρου. Πλευρά που ακουμπά σε έπιπλο δεν είναι ούτε πλάτη ούτε μπροστινή (σειρά
    πάγκων: η ζώνη δεν πέφτει στο διπλανό ντουλάπι)· αν δεν μένει καμία, μετρούν όλες όπως χωρίς ``diplana``.
    ``vlepei``: η δηλωμένη διεύθυνση της μπροστινής πλευράς (ADR-0021)· αν δοθεί, καμία άλλη επιλογή δεν γίνεται.
    ``entheto``: είδος χωνεμένο στο ``g``· η ζώνη ξεκινά από το ``g``, στη θέση και στο πλάτος του χωνεμένου.
    """
    r = g.minimum_rotated_rectangle
    if not isinstance(r, Polygon):
        return None
    c = list(r.exterior.coords)[:4]
    akmes = [(c[i], c[(i + 1) % 4]) for i in range(4)]
    orio = q.exterior

    def meso(e: tuple[Any, Any]) -> Point:
        return Point((e[0][0] + e[1][0]) / 2, (e[0][1] + e[1][1]) / 2)

    apost = [float(orio.distance(meso(e))) for e in akmes]
    orio_epafis = max(anoxi, min(apost) + 1e-9)
    piso = [i for i in range(4) if apost[i] <= orio_epafis]
    if diplana is not None:
        elefth = _eleftheres_pleures(akmes, diplana, anoxi)
        zeygi = [i for i in range(4) if elefth[i] and elefth[(i + 2) % 4]]
        konta = [i for i in zeygi if i in piso]
        piso = konta or [i for i in zeygi if apost[i] <= min(apost[j] for j in zeygi) + 1e-9] or piso
    if vlepei is not None:
        k0 = r.centroid

        def pros_ta_ekei(i: int) -> float:
            m = meso(akmes[i])
            return float(((m.x - k0.x) * vlepei[0] + (m.y - k0.y) * vlepei[1]) / (m.distance(k0) or 1.0))

        piso = [min(range(4), key=pros_ta_ekei)]
    platos = float(typos.get("platos", 0)) * ana_cm
    vathos = float(typos.get("vathos", 0)) * ana_cm

    def kleidi(i: int) -> tuple[float, ...]:
        mhkos, vathos_akmis = math.dist(*akmes[i]), math.dist(*akmes[(i + 1) % 4])
        m = meso(akmes[i])
        return (
            round((abs(vathos_akmis - vathos) if vathos else 0.0) + (abs(mhkos - platos) if platos else 0.0), 6),
            round(-apost[(i + 2) % 4], 6),
            round(m.x, 6),
            round(m.y, 6),
        )

    pisw = min(piso, key=kleidi)
    a, b = akmes[(pisw + 2) % 4]
    mhkos = math.dist(a, b)
    if mhkos == 0:
        return None
    ux, uy = (b[0] - a[0]) / mhkos, (b[1] - a[1]) / mhkos
    kata_mhkos = [(x - a[0]) * ux + (y - a[1]) * uy for x, y in (entheto or r).exterior.coords]
    t0, t1 = min(kata_mhkos), max(kata_mhkos)
    z = typos.get("zwnh", 0)
    if isinstance(z, list):
        zw, zd, onoma = float(z[0]) * ana_cm, float(z[1]) * ana_cm, f"{z[0]}×{z[1]}"
    else:
        zw, zd, onoma = t1 - t0, float(z) * ana_cm, f"{z}"
    if zd <= 0 or zw <= 0:
        return None
    nx, ny = -uy, ux
    k = r.centroid
    if (k.x - a[0]) * nx + (k.y - a[1]) * ny > 0:
        nx, ny = -nx, -ny
    mx, my = a[0] + ux * (t0 + t1) / 2, a[1] + uy * (t0 + t1) / 2
    a0 = (mx - ux * zw / 2, my - uy * zw / 2)
    b0 = (mx + ux * zw / 2, my + uy * zw / 2)
    zwnh = Polygon([a0, b0, (b0[0] + nx * zd, b0[1] + ny * zd), (a0[0] + nx * zd, a0[1] + ny * zd)])
    # η τομή έχει και σκέτες γραμμές όταν ο τοίχος είναι στην ευθεία του επίπλου: μένει το κομμάτι που έχει εμβαδόν
    meri = [k for k in kommatia(zwnh.intersection(q)) if k.area > 0]
    if len(meri) != 1:
        return None
    ap = meri[0]
    return ap, onoma, _komena(zwnh, q, (a0, (ux, uy), (nx, ny)), (zw, zd), ana_cm, anoxi)


def _komena(
    zwnh: Polygon,
    q: Polygon,
    systhma: tuple[tuple[float, float], tuple[float, float], tuple[float, float]],
    zitei: tuple[float, float],
    ana_cm: float,
    anoxi: float,
) -> list[str]:
    """Τι κόβει ο χώρος ``q`` από μια ζώνη πλάτους × βάθους ``zitei``: σε βάθος (όλο ή μέρος του πλάτους), σε πλάτος.

    ``systhma``: αρχή της ζώνης δίπλα στο έπιπλο, διεύθυνση του πλάτους, διεύθυνση του βάθους.
    """
    (ax, ay), (ux, uy), (nx, ny) = systhma
    platos, vathos = zitei
    komena = [
        Polygon([((x - ax) * ux + (y - ay) * uy, (x - ax) * nx + (y - ay) * ny) for x, y in k.exterior.coords])
        for k in kommatia(zwnh.difference(q))
    ]
    oria = sorted({0.0, platos, *(min(max(t, 0.0), platos) for k in komena for t, _ in k.exterior.coords)})
    lorides = [  # πλάτος και βάθος που μένει σε κάθε λωρίδα της ζώνης, από τη μία πλευρά ως την άλλη
        (
            b - a,
            min(
                (k.bounds[1] for g in komena for k in kommatia(g.intersection(box(a, -1, b, vathos + 1)))),
                default=vathos,
            ),
        )
        for a, b in itertools.pairwise(oria)
        if b - a > anoxi / 100
    ]
    sto_plai = 0.0
    for akri in (0, -1):  # λωρίδες δίχως καθόλου βάθος στις δύο πλευρές: στενεύουν τη ζώνη
        while len(lorides) > 1 and lorides[akri][1] <= anoxi:
            sto_plai += lorides.pop(akri)[0]
    menei = min((v for fardos, v in lorides if fardos > anoxi), default=vathos)
    olo_to_platos = all(v < vathos - anoxi for _, v in lorides)
    out = []
    if menei < vathos - anoxi:
        pou = "" if olo_to_platos else " σε μέρος του πλάτους της ζώνης"
        out.append(
            f"μπροστά του μένουν {round(menei / ana_cm)} εκ. ως το όριο του χώρου{pou}, "
            f"η ζώνη θέλει {round(vathos / ana_cm)}"
        )
    if sto_plai > anoxi:
        elefthero = round((platos - sto_plai) / ana_cm)
        out.append(
            f"η ζώνη μπροστά του έχει πλάτος {elefthero} εκ. ως τα όρια του χώρου, θέλει {round(platos / ana_cm)}"
        )
    return out


def skelos(g: Polygon, eidos: BaseGeometry) -> Polygon:
    """Το σκέλος ενός πάγκου Γ ή Π (ένα πολύγωνο) που φέρει το ``eidos``: το μεγαλύτερο ορθογώνιο μέσα στο ``g``, με
    πλευρές στις κορυφές του, που καλύπτει το περισσότερο από το είδος. Ορθογώνιο ``g`` μένει ως έχει.
    """
    r = g.minimum_rotated_rectangle
    if not isinstance(r, Polygon) or g.area >= 0.99 * r.area:
        return g
    (ox, oy), (px, py) = r.exterior.coords[0], r.exterior.coords[1]
    mhkos = math.dist((ox, oy), (px, py))
    ux, uy = (px - ox) / mhkos, (py - oy) / mhkos
    topika = [((x - ox) * ux + (y - oy) * uy, (y - oy) * ux - (x - ox) * uy) for x, y in g.exterior.coords[:-1]]
    ss, ts = (sorted({round(k[i], 3) for k in topika}) for i in (0, 1))
    kalytero, vathmos = g, (0.0, 0.0)
    for s0, s1 in itertools.combinations(ss, 2):
        for t0, t1 in itertools.combinations(ts, 2):
            gonies = ((s0, t0), (s1, t0), (s1, t1), (s0, t1))
            o = Polygon([(ox + s * ux - t * uy, oy + s * uy + t * ux) for s, t in gonies])
            if o.difference(g).area > 0.01 * o.area:
                continue
            neos = (round(eidos.intersection(o).area, 3), o.area)
            if neos > vathmos:
                kalytero, vathmos = o, neos
    return kalytero


def typos_kanonon(n: str, typoi: Iterable[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """Ο τύπος των κανόνων για το ``n`` (κοινή ``typos_onomatos``: ``ΨΥΓΕΙΟ`` για ``ΨΥΓΕΙΟ_60x65``)."""
    typoi = list(typoi)
    o = typos_onomatos(n, (str(t["n"]) for t in typoi))
    return next(t for t in typoi if str(t["n"]) == o) if o is not None else None


def typos_oikogeneias(oik: str, kt: Mapping[str, Any], kan: Mapping[str, Any]) -> Mapping[str, Any] | None:
    """Έπιπλο του IFC χωρίς ακριβή τύπο (``ΝΤΟΥΛΑΠΑ_200``, ``ΚΟΥΖ_ΠΑΓΚΟΣ_50``): ο πρώτος τύπος της οικογένειας ``oik``
    στην κατηγορία του δωματίου, μόνο για τη ζώνη χρήσης. Πάγκος: η ελάχιστη ζώνη, όχι η άνετη. Μετρά και η
    οικογένεια που ``kalyptei`` ο τύπος (σκέτος νεροχύτης του IFC: η ζώνη του ντουλαπιού νεροχύτη)."""
    me_zwnh = [e for k in ("epipla", "stasi") for e in kt.get(k, []) if e.get("zwnh")]
    t = next((e for e in me_zwnh if oik in (oikogeneia(e["n"], kan), e.get("kalyptei"))), None)
    if t is None:
        return None
    ap = {"n": t["n"], "zwnh": t["zwnh"]}  # χωρίς platos / vathos: οι διαστάσεις είναι του IFC, όχι του τύπου
    if t.get("omada") == "pagkos" and "elaxisto_zwnh_pagkou" in kt:
        ap["zwnh"] = kt["elaxisto_zwnh_pagkou"]["timi"]
    return ap


def zwnes_epiplon_ifc(
    d: dict[str, Any], kanones: Mapping[str, Any], ana_metro: float, *, sketoi: bool = False
) -> list[dict[str, Any]]:
    """#448: ζώνες χρήσης για τα έπιπλα από το IFC, με τη ``zwnh`` του τύπου τους στους κανόνες.

    Τύπος = το έπιπλο ή η συσκευή (``typoi.*.epipla`` / ``typoi.*.stasi``) των κανόνων με το μακρύτερο όνομα που
    είναι πρόθεμα του Kwdikos (π.χ. ``ΝΤΟΥΛΑΠΑ_ΑΝΟΙΓΟΜΕΝΗ`` για ``ΝΤΟΥΛΑΠΑ_ΑΝΟΙΓΟΜΕΝΗ_55x140``). Ο χώρος βρίσκεται με
    την κοινή ``Xwroi`` (κωδικός ή, με ίδιο όνομα, επικάλυψη, #444). Έτσι οι κοινοί έλεγχοι βρίσκουν τη ζώνη του
    επίπλου (φύλλα ντουλάπας, πόρτες συσκευών). Ο τύπος αναζητείται πρώτα στην κατηγορία του δωματίου και, αν δεν
    βρεθεί εκεί, σε όλες (#461). Τύπος με ``zwnh`` που δεν δίνει ζώνη (π.χ. έπιπλο ανάμεσα σε δύο απέναντι τοίχους,
    χωρίς χώρο μπροστά) → γραμμή ΠΡΟΣΟΧΗ στο ``res``, όχι σιωπηλή απώλεια (#461).

    Νιπτήρας ή νεροχύτης χωνεμένος σε έπιπλο (``enthetos``) δεν μετρά ως διπλανό του. Μία ζώνη ανά έπιπλο: τη δίνει
    το έπιπλο και το χωνεμένο είδος δεν έχει δική του. Αν ο τύπος του επίπλου δεν έχει ζώνη (ή δεν τον ξέρουν οι
    κανόνες), τη δίνει κάθε χωνεμένο είδος με τον δικό του τύπο, μπροστά από το έπιπλο και στη δική του θέση.

    ``sketoi``: μόνο οι ζώνες των σκέτων νεροχυτών, που κανονικά δεν γράφονται επειδή ο πάγκος μπαίνει γύρω τους με
    δική του ζώνη (ADR-0016). Τις παίρνει η τοποθέτηση όταν ο πάγκος δεν χωρά γύρω τους.
    """
    ana_kat = {
        str(kat): [e for k in ("epipla", "stasi") for e in t.get(k, [])] for kat, t in kanones.get("typoi", {}).items()
    }
    typoi = [e for ta in ana_kat.values() for e in ta]
    genika = kanones.get("genika", {})
    anoxi_cm = genika["anoxi_epafis_toixou_cm"]["timi"]
    pisw_apo: Mapping[str, list[str]] = kanones["topothetisi"]["pisw_apo_epiplo"]["timi"]
    ana_cm = ana_metro / 100.0
    xwroi = Xwroi(d.get("rooms", []), polygono)
    ap: list[dict[str, Any]] = []
    epipla_xwrou = xwroi.ana_xwro(d.get("epipla", []))
    dapedo = {k: xoris_koutia(q, epipla_xwrou.get(k, []), kanones)[0] for k, q in xwroi.q.items()}

    def typos(e: Mapping[str, Any], katigoria: str) -> tuple[Mapping[str, Any] | None, str | None]:
        """Ο τύπος των κανόνων για το έπιπλο και, όταν βγήκε από την οικογένεια, το όνομα που θα πάρει η ζώνη."""
        t = typos_kanonon(str(e["n"]), ana_kat.get(katigoria, [])) or typos_kanonon(str(e["n"]), typoi)
        if t is None:
            oik = oikogeneia_epiplou(e, kanones)
            t = typos_oikogeneias(oik, kanones.get("typoi", {}).get(katigoria, {}), kanones)
            return t, str(e["n"])  # η ζώνη παίρνει το όνομα του ίδιου του επίπλου: ιδιοκτήτης της είναι αυτό
        return t, None

    def xwnemeno(a: Mapping[str, Any], b: Mapping[str, Any], q: Polygon) -> bool:
        ga, gb = polygono(a.get("p")), polygono(b.get("p"))
        if a is b or ga is None or gb is None:
            return False
        # ό,τι χώνεται στον σοβά δεν μετρά, όπως στον έλεγχο 2
        return enthetos(kouti(a, ga.intersection(q), genika), kouti(b, gb.intersection(q), genika), genika, ana_cm)

    for e in d.get("epipla", []):
        g = polygono(e.get("p"))
        kl = xwroi.kleidi(e.get("xwros", ""), g)
        if g is None or kl not in xwroi.q:
            continue
        katigoria = str(xwroi.room[kl].get("katigoria", ""))
        t, onoma = typos(e, katigoria)
        if t is None:
            continue
        oik = oikogeneia_epiplou(e, kanones)
        foreis = [o for o in epipla_xwrou.get(kl, []) if xwnemeno(e, o, xwroi.q[kl])]
        if any((tf := typos(o, katigoria)[0]) is not None and tf.get("zwnh") for o in foreis):
            continue
        kt = kanones.get("typoi", {}).get(katigoria, {})
        # σκέτος νεροχύτης: ο πάγκος μπαίνει γύρω του και η ζώνη είναι του πάγκου (ADR-0016)
        sketos = (
            not foreis
            and any(oik == x.get("kalyptei") for x in kt.get("stasi", []))
            and not exei_pagko(((o, polygono(o.get("p"))) for o in epipla_xwrou.get(kl, [])), kanones, ana_cm)
        )
        if sketos != sketoi:
            continue
        soma, entheto = (foreis[0], g) if foreis else (e, None)  # από πού ξεκινά η ζώνη
        if foreis:
            t = {"n": t["n"], "zwnh": t.get("zwnh", 0)}  # οι διαστάσεις του τύπου δεν αφορούν το έπιπλο που το φέρει
        pe = Polygon([tuple(p) for p in soma["p"]])
        if entheto is not None:
            pe = skelos(pe, entheto)  # πάγκος Γ: η ζώνη ξεκινά από το σκέλος που φέρει το είδος
        anoxi = float(anoxi_cm) * ana_cm
        # εξάρτημα πίσω του (καζανάκι) μετρά μαζί του: η πλάτη είναι η δική του πλευρά
        piso = [
            o
            for o in epipla_xwrou.get(kl, [])
            if oikogeneia_epiplou(o, kanones) in pisw_apo.get(oik, [])
            and (x := polygono(o.get("p"))) is not None
            and x.distance(pe) <= anoxi
        ]
        if piso:
            mazi = enosi([pe, *(Polygon([tuple(p) for p in o["p"]]) for o in piso)]).minimum_rotated_rectangle
            pe = mazi if isinstance(mazi, Polygon) else pe
        alla = [
            x
            for o in epipla_xwrou.get(kl, [])
            if o is not soma
            and o not in piso
            and not xwnemeno(o, soma, xwroi.q[kl])
            and float(o.get("y0", 0)) < float(soma.get("y1", 1e9))
            and float(soma.get("y0", 0)) < float(o.get("y1", 1e9))
            and (x := polygono(o.get("p"))) is not None
        ]
        r = pe.minimum_rotated_rectangle
        if onoma and alla and isinstance(r, Polygon):
            c = list(r.exterior.coords)
            el = _eleftheres_pleures([(c[i], c[i + 1]) for i in range(4)], enosi(alla), anoxi)
            if not (el[0] and el[2]) and not (el[1] and el[3]):
                d.setdefault("res", []).append(["INFO", f"{e['n']} ({kl}): γωνιακό, χωρίς δική του ζώνη χρήσης"])
                continue
        z = _zwnh_mprosta(
            pe, dapedo[kl], t, ana_cm, anoxi, enosi(alla) if alla else None, entheto, VLEPEI.get(e.get("vlepei", ""))
        )
        if z is None and t.get("zwnh"):
            d.setdefault("res", []).append(
                ["ΠΡΟΣΟΧΗ", f"{e['n']} ({kl}): χωρίς ζώνη χρήσης, δεν μένει χώρος μπροστά του μέσα στον χώρο"]
            )
            if "summary" in d:
                d["summary"]["PROSOXH"] = int(d["summary"].get("PROSOXH", 0)) + 1
        if z is not None:
            for komeno in z[2]:  # ο χώρος κόβει τη ζώνη: γράφεται, δεν κρύβεται
                d.setdefault("res", []).append(["ΠΡΟΣΟΧΗ", f"{e['n']} ({kl}): {komeno}"])
                if "summary" in d:
                    d["summary"]["PROSOXH"] = int(d["summary"].get("PROSOXH", 0)) + 1
            ap.append(
                {
                    "n": f"ΖΩΝΗ_{onoma or t['n']} {z[1]}",
                    "xwros": str(xwroi.room[kl].get("id") or kl),
                    "p": [list(p) for p in z[0].exterior.coords[:-1]],
                    "protasi": e.get("protasi", ""),
                }
            )
    return ap


def orofoi_akinitou(m: Montelo, kodikos: str, par: Mapping[str, Any]) -> list[str]:
    """Οι όροφοι του ακινήτου (IfcBuildingStorey), από κάτω προς τα πάνω· μεζονέτα: δύο ή περισσότεροι."""
    orofoi = {str(a.orofos) for a in m.akinita if a.kodikos == kodikos}
    if not orofoi:
        raise ValueError(f"το ακίνητο {kodikos} δεν υπάρχει στο IFC")
    return sorted(orofoi, key=lambda o: _orofos_info(m.orofoi, o, par["ypsos_orofou_m"])[0])


def _thesi_akinitou(
    m: Montelo, kodikos: str, par: Mapping[str, Any], orofos: str | None = None
) -> tuple[list[Xoros], str, float, float, Any]:
    """Οι χώροι του ακινήτου στον ``orofos`` (χωρίς όρισμα: στο κατώτερο επίπεδο), z δαπέδου / επόμενου, περίγραμμα."""
    orofoi = orofoi_akinitou(m, kodikos, par)
    if orofos is None:
        orofos = orofoi[0]
    elif orofos not in orofoi:
        raise ValueError(f"το ακίνητο {kodikos} δεν έχει επίπεδο στον όροφο {orofos}")
    xoroi = [a for a in m.akinita if a.kodikos == kodikos and str(a.orofos) == orofos]
    z, z_epomenou = _orofos_info(m.orofoi, orofos, par["ypsos_orofou_m"])
    return xoroi, orofos, z, z_epomenou, enosi([a.kato for a in xoroi])


def _skales_epipedou(
    m: Montelo,
    kodikos: str,
    orofos: str,
    orofoi: list[str],
    domatia: Any,
    par: Mapping[str, Any],
    pl: Plaisio,
    dapedo: float,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Οι εσωτερικές σκάλες του επιπέδου ``orofos`` (ADR-0010) και οι ελλείψεις· μονώροφο ακίνητο: τίποτα."""
    ap: list[dict[str, Any]] = []
    elleipsi: list[str] = []
    for apo, pros in itertools.pairwise(orofoi):
        if orofos not in (apo, pros):
            continue
        z0, z1 = (_orofos_info(m.orofoi, o, par["ypsos_orofou_m"])[0] for o in (apo, pros))
        kato = enosi([a.kato for a in m.akinita if a.kodikos == kodikos and str(a.orofos) == apo])
        dikes = [a for s in m.skales if (a := sk.anodos(s, z0, z1, kato, par)) is not None]
        rolos, z = (sk.AFETIRIA, z0) if orofos == apo else (sk.AFIXI, z1)
        if not dikes:
            elleipsi.append(
                f"εσωτερική σκάλα από τον όροφο {apo} στον {pros}: δεν βρέθηκε IfcStair με πατήματα μέσα στο ακίνητο"
            )
        for a in dikes:
            onoma = a.e.Name or a.e.GlobalId
            keno = sk.Keno(a.ixnos, sk.APO_IXNOS, ())
            if rolos == sk.AFIXI:
                keno = sk.keno_plakas(m.plakes_oles, m.dokoi, a, z, domatia, par)
                aities = list(keno.aities)
                if keno.pigi == sk.APO_IXNOS:
                    aities = aities or ["δεν υπάρχει IfcOpeningElement της πλάκας πάνω από τα σκαλιά"]
                    aities[-1] += " — γράφεται το ίχνος των σκαλιών"
                if aities:
                    elleipsi.append(f"κενό σκάλας {onoma}: όροφος {pros}: {'· '.join(aities)}")
            plat = sk.platyskalo(a, rolos, keno.q, domatia, par)
            if plat is None:
                elaxisto = round(float(par["skala_elaxisto_vathos_platyskalou_m"]) * 100)
                elleipsi.append(
                    f"σκάλα {onoma}: η {rolos} δεν ακουμπά σε δάπεδο δωματίου του ορόφου {orofos} με βάθος τουλάχιστον"
                    f" {elaxisto} εκ. (τοίχος ή κενό ανάμεσα)"
                )
            ap.append(sk.eggrafi(a, rolos, apo, pros, keno, plat, z + dapedo, par, pl.polygono, pl.simeio))
    return ap, elleipsi


def evrimata_dokou_toixou(m: Montelo, kodikos: str, par: Mapping[str, Any], orofos: str | None = None) -> list[Evrima]:
    """Κενά και σχισμές ανάμεσα σε έκκεντρη δοκό και τοίχο στον όροφο της σελίδας (``dokos_toixos``)."""
    _, _, z, z_epomenou, kato = _thesi_akinitou(m, kodikos, par, orofos)
    h = z + par["ypsos_tomis_m"]
    ektos = [*par["onomata"]["dokoi_ektos"], *par["onomata"]["dokides"]]
    dokoi = [t for t in m.dokoi if h < t.zmin < z_epomenou and not _exei(str(t.e.Name or ""), ektos)]
    pl = Plaisio(par["plaisio"])
    return [
        dkt.evrima(th, pl.orthogonio(th.g))
        for th in dkt.theseis(
            dokoi,
            m.toixoi,
            m.dokoi + m.kolones + m.etics,
            m.plakes_oles,
            kato.buffer(par["perithorio_akinitou_m"], join_style=2),
            par,
        )
    ]


def themata_apo_bcf(
    m: Montelo, meletes: list[Meleti], par: Mapping[str, Any], arxeio: Path, *, nimata: int | None = None
) -> dict[str, Any]:
    """Τα ανοιχτά θέματα του BCF στο ``themata`` κάθε σελίδας (#450)· ΠΡΟΣΟΧΗ για GlobalId που λείπει."""
    ola = bcf.diavase(arxeio)
    anoixta = thm.anoixta(ola, par["bcf_katastaseis_anoixtes"])
    akinita = []
    for ml in meletes:
        _, _, z, z_epomenou, kato = _thesi_akinitou(m, ml.kodikos, par, ml.orofos)
        akinita.append(
            thm.Akinito(
                ml.dedomena["arithmos"], kato, z, z_epomenou, float(ml.dedomena["paragogi"]["dapedo_cm"]) / 100.0
            )
        )  # ένα κλειδί ανά επίπεδο
    top = thm.topothetise(anoixta, m.f, akinita, Plaisio(par["plaisio"]), nimata=nimata)
    for ml in meletes:
        d = ml.dedomena
        d["themata"] = top.themata.get(d["arithmos"], [])
        prosoxes = top.prosoxes.get(d["arithmos"], [])
        d["res"].extend(["ΠΡΟΣΟΧΗ", t] for t in prosoxes)
        d["summary"]["PROSOXH"] = int(d["summary"].get("PROSOXH", 0)) + len(prosoxes)
    return {
        "arxeio": arxeio.name,
        "sha256": sha256_arxeiou(arxeio),
        "themata": len(ola),
        "anoixta": len(anoixta),
        "sti_selida": sum(len(v) for v in top.themata.values()),
        "ektos_akiniton": top.ektos,
        "prosoxi": top.xoris_thesi + [t for v in top.prosoxes.values() for t in v],
    }


def _tomes_toixon(m: Montelo, h: float, par: Mapping[str, Any]) -> list[tuple[Stoixeio, Any]]:
    """Η τομή των τοίχων στο ύψος ``h``, μαζί με όσους η τομή χάνει από λίγα εκατοστά.

    Τοίχος που υπάρχει λίγο κάτω και λίγο πάνω από το ``h`` (οριζόντιο κενό: σενάζ, αρμός) και στηθαίο που τελειώνει
    μόλις κάτω από την τομή σχεδιάζονται. Τα κουφώματα δεν γεμίζουν: η ποδιά τους δεν είναι τοίχος στην τομή.
    """
    tomes = [(t, tomi(t.plegma, h)) for t in m.toixoi if t.zmin < h < t.zmax]
    dz, dk = par["misi_zoni_kenou_tomis_m"], par["anoxi_koryfis_toixou_m"]
    kato, pano = ([t for t in m.toixoi if t.zmin < v < t.zmax] for v in (h - dz, h + dz))
    ypopsifioi = [t for t in kato if t.zmax < h + dk or any(t is s and g.is_empty for s, g in tomes)]
    if not ypopsifioi:
        return tomes
    anoigmata = enosi(
        [
            LineString(_grammi_axona(apotyposa(s.plegma).convex_hull)).buffer(par["perithorio_akinitou_m"], cap_style=2)
            for _, ms in m.koufomata
            for s in ms
            if s.zmin < h + dz and s.zmax > h
        ]
    )
    yparxei = enosi([g for _, g in tomes] + [anoigmata])
    apo_pano = enosi([tomi(t.plegma, h + dz) for t in pano])
    for t in ypopsifioi:
        if h - dk <= t.zmax <= h:
            g = tomi(t.plegma, t.zmax - dk / 2).difference(yparxei)
        else:
            g = tomi(t.plegma, h - dz).intersection(apo_pano).difference(yparxei)
        if not g.is_empty:
            tomes.append((t, g))
    return tomes


def _exodoi_portwn(m: Montelo, z: float, z_epomenou: float, anikei: Any, vathos: float) -> list[tuple[str, LineString]]:
    """Πού βγάζουν οι πόρτες του ακινήτου: (GlobalId, γραμμή ``vathos`` προς τις δύο πλευρές από τη μέση της)."""
    ap = []
    for e, mere in m.koufomata:
        if not e.is_a("IfcDoor"):
            continue
        q = [apotyposa(s.plegma) for s in mere if s.zmin < z + 0.5 and s.zmax > z + 0.5 and s.zmin < z_epomenou]
        g = unary_union(q).convex_hull
        if not isinstance(g, Polygon) or not anikei(g):
            continue
        (x0, y0), (x1, y1) = _grammi_axona(g)
        mikos = math.dist((x0, y0), (x1, y1)) or 1.0
        nx, ny = (y0 - y1) / mikos * vathos, (x1 - x0) / mikos * vathos
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        ap.append((str(e.GlobalId), LineString([(cx - nx, cy - ny), (cx + nx, cy + ny)])))
    return ap


def _portes_oriou(xoroi: Iterable[Xoros]) -> set[str]:
    """Τα GlobalId των πορτών που δηλώνουν οι χώροι ως όριό τους (IfcRelSpaceBoundary)."""
    return {
        str(o.RelatedBuildingElement.GlobalId)
        for x in xoroi
        for o in getattr(x.e, "BoundedBy", None) or ()
        if o.RelatedBuildingElement is not None and o.RelatedBuildingElement.is_a("IfcDoor")
    }


def _portes_exosti(q: Any, xoroi: list[Xoros], exodoi: list[tuple[str, LineString]], dikes: set[str]) -> list[str]:
    """Τα GlobalId των πορτών του ακινήτου που βγάζουν στον εξώστη ``q``.

    Προηγούνται τα όρια των χώρων του εξώστη, όταν δηλώνουν πόρτα· αλλιώς όποια πόρτα φτάνει ως αυτόν (``exodoi``).
    ``dikes``: οι πόρτες του ακινήτου· πόρτα του γείτονα στον ίδιο εξώστη δεν γράφεται.
    """
    oria = _portes_oriou(x for x in xoroi if x.kato.intersection(q).area > x.kato.area / 2)
    return sorted(oria & dikes if oria else {gid for gid, g in exodoi if g.intersects(q)})


def meleti_akinitou(
    m: Montelo,
    kodikos: str,
    par: Mapping[str, Any],
    *,
    protypo: Mapping[str, Any] | None = None,
    pigi: Mapping[str, str] | None = None,
    hmeromhnia: str = "",
    orofos: str | None = None,
    kanones: Mapping[str, Any] | None = None,
) -> Meleti:
    """Το JSON της σελίδας για ένα επίπεδο του ακινήτου· χωρίς ``orofos`` το κατώτερο (``meleti_epipedon``: όλα).

    ``kanones``: από εκεί έρχονται μόνο οι οικογένειες των επίπλων (τι είναι ίδιο είδος με τι)."""
    pl = Plaisio(par["plaisio"])
    por = par["portes"]
    on = par["onomata"]
    kim = par["keimena"]
    pr = elegxos_protypou(protypo)
    elleipsi: list[str] = []

    xoroi, orofos, z, z_epomenou, kato = _thesi_akinitou(m, kodikos, par, orofos)
    orofoi = orofoi_akinitou(m, kodikos, par)
    arithmos = f"{kodikos}-ΚΜ-{orofoi.index(orofos) + 1:02d}"  # ένα σχέδιο ανά επίπεδο
    h = z + par["ypsos_tomis_m"]

    # ---- δωμάτια
    dom = [d for d in m.domatia if d.kodikos == kodikos and d.orofos == orofos]
    # το όριο της κάτοψης: το ακίνητο μαζί με τα δωμάτιά του (έρκερ που εξέχει από τον χώρο του ακινήτου)
    zona = enosi([kato, *(d.kato for d in dom)]).buffer(par["perithorio_akinitou_m"], join_style=2)
    # όλα τα ύψη της σελίδας μετρούν από το τελικό δάπεδο (ADR-0022)
    ana_dom = {str(d.e.GlobalId): dapedo_domatiou(m, d, z, par) for d in dom}
    dapeda = {k: v for k, v in ana_dom.items() if v is not None}
    dapedo = dapeda[max(dapeda, key=lambda k: next(d.kato.area for d in dom if d.e.GlobalId == k))] if dapeda else 0.0
    if m.dapeda and (xoris := [str(d.e.Name) for d in dom if str(d.e.GlobalId) not in dapeda]):
        elleipsi.append(f"χωρίς τελικό δάπεδο στο μοντέλο: {', '.join(xoris)}, τα ύψη εκεί μετρούν από την πλάκα")
    elif not m.dapeda:
        elleipsi.append("κανένα τελικό δάπεδο (IfcCovering FLOORING) στο IFC: τα ύψη μετρούν από την πλάκα")
    rooms, leipoun_id, simeioseis_kat = _domatia_selidas(dom, par, pl, {k: z + v for k, v in dapeda.items()})
    for allos in orofoi if leipoun_id else []:  # λείπει μόνο ό,τι δεν υπάρχει σε κανένα επίπεδο του ακινήτου
        if allos != orofos:
            alla_dom = [d for d in m.domatia if d.kodikos == kodikos and d.orofos == allos]
            leipoun_id = [i for i in leipoun_id if i in _domatia_selidas(alla_dom, par, pl, {})[1]]
    if not rooms:
        elleipsi.append("κανένα δωμάτιο (IfcSpace «ΔΩΜΑΤΙΟ») στο IFC")
    elleipsi += simeioseis_kat
    for idd in leipoun_id:
        elleipsi.append(f"δωμάτιο {idd}: δεν υπάρχει στο IFC (η σελίδα το ζητά)")

    # ---- τοίχοι
    alla = enosi([a.kato for a in m.akinita if a.orofos == orofos and a.kodikos != kodikos])
    koin = enosi(
        [d.kato for d in m.domatia if d.orofos == orofos and d.kodikos is None]
        + [
            x.kato
            for x in m.alloi_xoroi
            if x.orofos == orofos and str(x.e.ObjectType or "") in on["koinoxrista_objecttype"]
        ]
    )
    tomes = _tomes_toixon(m, h, par)
    kleistoi = kleistoi_xoroi(m, orofos, on["ypaithrioi_objecttype"])
    ola = enosi([kleistoi, *(g for _, g in tomes)])
    walls: list[dict[str, Any]] = []
    for t, g in tomes:
        if g.is_empty or not g.intersects(zona):
            continue
        for q in kommatia(g.intersection(zona)):
            if q.area < par["elaxisto_kommati_m2"]:
                continue
            q = q.simplify(0.002)
            walls.append(
                {
                    "m": _yliko_toixou(t, q, kato, alla, koin, ola, par),
                    "p": pl.polygono(q),
                    "global_id": str(t.e.GlobalId),
                }
            )
    if not walls:
        elleipsi.append("κανένας τοίχος στην τομή του ορόφου")
    # τοίχοι κάτω από την τομή, ανάμεσα σε δύο δωμάτια (στηθαίο, ποδιά σερβιρίσματος): δεν είναι πέρασμα
    h_xamhla = z + par["ypsos_tomis_xamhlou_toixou_m"]
    tomi_h = enosi([g for _, g in tomes])
    toixoi_xamhloi: list[dict[str, Any]] = []
    for t in m.toixoi:
        if not t.zmin < h_xamhla < t.zmax:
            continue
        for q in kommatia(tomi(t.plegma, h_xamhla).difference(tomi_h.buffer(0.002)).intersection(zona)):
            geitones = sum(q.distance(d.kato) <= par["anoxi_xamhlou_toixou_m"] for d in dom)
            if q.area >= par["elaxisto_kommati_m2"] and geitones >= 2:
                toixoi_xamhloi.append({"p": pl.polygono(q.simplify(0.002)), "global_id": str(t.e.GlobalId)})
    walls3d = [{"m": w["m"], "p": w["p"], "y1": par["ypsos_toixon_3d_cm"]} for w in walls]

    # ---- ETICS
    etics = []
    for t in m.etics:
        if t.zmin < h < t.zmax:
            for q in kommatia(tomi(t.plegma, h).intersection(zona)):
                if q.area >= par["elaxisto_kommati_m2"]:
                    etics.append(pl.orthogonio(q))

    # ---- δοκοί και πρέκια (κάτω από την πλάκα του επόμενου ορόφου)
    beams, prekia = [], []
    orth_dokon: list[Orth] = []
    for t in m.dokoi:
        if not (h < t.zmin < z_epomenou):
            continue
        onoma = str(t.e.Name or "")
        g = apotyposa(t.plegma).intersection(zona)
        if g.is_empty or g.area < par["elaxisto_kommati_m2"]:
            continue
        if _exei(onoma, on["prekia"]):
            prekia.append((t, g))
        elif not _exei(onoma, on["dokoi_ektos"]):
            olo = apotyposa(t.plegma).area
            for q in kommatia(g):
                mr = q.minimum_rotated_rectangle
                ak = list(mr.exterior.coords)
                mikos = max(math.dist(ak[0], ak[1]), math.dist(ak[1], ak[2]))
                # κομμάτι δοκού του γείτονα που μπαίνει μόνο στο περιθώριο της ζώνης: όχι δικό μας ταβάνι
                if q.area < olo * (1.0 - 1e-3) and mikos < par["elaxisto_mikos_dokou_m"]:
                    continue
                orth_dokon.extend(orthogonia_kommatiou(q, par["anoxi_sximatos_dokou"]))
    for o in synenosi_orthogonion(orth_dokon, par["anoxi_synenosis_dokon_m"]):
        emv = (o[2] - o[0]) * (o[3] - o[1])
        if emv > par["megisto_emvado_dokou_m2"]:
            elleipsi.append(
                f"δοκός {emv:.2f} m² > όριο {par['megisto_emvado_dokou_m2']} m² (megisto_emvado_dokou_m2): έλεγχος IFC"
            )
        beams.append(pl.simeio(o[0], o[1]) + pl.simeio(o[2], o[3]))

    # ---- εξώστης και κιγκλιδώματα
    balc_g = None
    balc: list[float] | None = None
    balc_p: list[list[float]] = []
    exostes: list[Any] = []
    portes_exoston: list[list[str]] = []  # παράλληλα με το exostes
    # τα πρέκια κλείνουν τον τοίχο πάνω από τα ανοίγματα, που στην τομή είναι κενά
    toixoi_ektos = [g for _, g in tomes] + [
        apotyposa(t.plegma) for t in m.dokoi if h < t.zmin < z_epomenou and _exei(str(t.e.Name or ""), on["prekia"])
    ]
    kleisto = kleistos_xoros(kleistoi, toixoi_ektos, par["perithorio_akinitou_m"], par["elaxisto_kommati_m2"])
    dika_dom = enosi([d.kato for d in dom])
    exodoi = _exodoi_portwn(
        m,
        z,
        z_epomenou,
        lambda g: (
            min(g.distance(q) for q in (kato, dika_dom) if not q.is_empty) <= par["perithorio_akinitou_m"]
            and anikei_sto_akinito(g, kato, dika_dom, alla)
        ),
        par["apostasi_portas_exosti_m"],
    )
    # οι πόρτες που βγάζουν στο ύπαιθρο: η γραμμή τους βγαίνει από τον κλειστό χώρο (και από τον τοίχο της όψης)
    exo_apo = kleisto.buffer(par["anoxi_epafis_exosti_m"])
    portes_exo = [(gid, g) for gid, g in exodoi if g.difference(exo_apo).length > 0]
    dikes_portes = {gid for gid, _ in exodoi} | _portes_oriou(dom)
    # ADR-0023: πρώτα οι χώροι εξώστη του ίδιου του ακινήτου, αλλιώς οι πλάκες που ακουμπά ή όπου ανοίγει η πόρτα του
    xoroi_exosti = [
        x
        for x in m.alloi_xoroi
        if x.orofos == orofos and x.kodikos == kodikos and str(x.e.ObjectType or "") in on["xoroi_exosti_objecttype"]
    ]
    apo_xorous = [q for x in xoroi_exosti for q in kommatia(x.kato)]
    ypopsifies = apo_xorous
    logo_portas: list[Any] = []  # πλάκες κυρίως αλλού, όπου όμως βγάζει δική του πόρτα
    if not ypopsifies:
        ektos = plakes_ektos(
            [apotyposa(t.plegma) for t in m.plakes if z - 0.6 <= t.zmax <= z + 0.3],
            kleisto,
            par["elaxisto_kommati_exosti_m2"],
        )
        ypopsifies = plakes_akinitou(
            ektos,
            kato,
            alla,
            par["perithorio_akinitou_m"],
            par["elaxisto_meridio_exosti"],
            par["elaxisti_prosopsi_exosti_m"],
        )
        # όπου βγάζει δική του πόρτα είναι και δικός του εξώστης, όσο κι αν η πλάκα συνεχίζει στον γείτονα (#545)·
        # κύριος γίνεται μόνο όταν δεν υπάρχει καμία πλάκα του ίδιου του ακινήτου
        logo_portas = [
            q for q in ektos if not any(q is p for p in ypopsifies) and any(q.intersects(g) for _, g in portes_exo)
        ]
        if not ypopsifies:
            ypopsifies, logo_portas = logo_portas, []
    if ypopsifies:
        # balc: το κουτί της μεγαλύτερης πλάκας, για τη σελίδα που δέχεται μόνο ορθογώνιο· balc_p: όλος ο εξώστης
        grammes = unary_union([g for _, g in exodoi]) if exodoi else None
        balc_g, xorista = enosi_plakon(
            ypopsifies, par["anoxi_epafis_exosti_m"], par["elaxisti_epafi_exosti_m"], grammes
        )
        # ό,τι πέφτει πάνω στον κύριο εξώστη μετρά μία φορά, σε εκείνον
        prosthetes = [
            k
            for q in logo_portas
            for k in kommatia(q.difference(balc_g))
            if k.area >= par["elaxisto_kommati_exosti_m2"]
        ]
        if prosthetes:
            kommati, ypoloipa = enosi_plakon(
                [*xorista, *prosthetes], par["anoxi_epafis_exosti_m"], par["elaxisti_epafi_exosti_m"]
            )
            xorista = [kommati, *ypoloipa]
        alloi = [
            (q, _portes_exosti(q, xoroi_exosti, portes_exo, dikes_portes))
            for q in sorted(xorista, key=lambda q: -q.area)
        ]
        # χωριστό κομμάτι: ο χώρος λέει μόνος του ότι είναι του ακινήτου, η πλάκα μόνο με δική του πόρτα (#545)
        menoun = [(q, portes) for q, portes in alloi if portes or apo_xorous]
        exostes = [balc_g, *(q for q, _ in menoun)]
        portes_exoston = [_portes_exosti(balc_g, xoroi_exosti, portes_exo, dikes_portes), *(p for _, p in menoun)]
        dikes = [g for g in ypopsifies if g.intersection(balc_g).area > g.area / 2]
        balc = pl.orthogonio(max(dikes, key=lambda g: g.area))
        balc_p = pl.polygono(balc_g)
        meleti_m2, xoroi_m2 = sum(q.area for q in exostes), sum(q.area for q in apo_xorous)
        if apo_xorous and abs(meleti_m2 - xoroi_m2) > par["elaxisto_kommati_exosti_m2"]:
            elleipsi.append(
                f"εξώστης: η μελέτη μετρά {_dekadiko(round(meleti_m2, 2))} τ.μ., "
                f"οι χώροι του μοντέλου έχουν {_dekadiko(round(xoroi_m2, 2))}"
            )
        if xoris_porta := [q for q, portes in alloi if not portes]:
            emvada = ", ".join(_dekadiko(round(q.area, 2)) for q in xoris_porta)
            elleipsi.append(
                f"εξώστης: χώροι χωριστοί από τον κύριο εξώστη μετρούν, χωρίς πόρτα του ακινήτου ({emvada} τ.μ.)"
                if apo_xorous
                else "εξώστης: πλάκες που δεν ακουμπούν στον κύριο εξώστη και δεν έχουν πόρτα του ακινήτου "
                f"δεν μετρούν ({emvada} τ.μ.)"
            )
        zona_allon = alla.buffer(par["perithorio_akinitou_m"], join_style=2)
        if koinoi := [q for q, _ in menoun if q.intersects(zona_allon) and any(q.intersects(k) for k in prosthetes)]:
            emvada = ", ".join(_dekadiko(round(q.area, 2)) for q in koinoi)
            elleipsi.append(f"εξώστης: κοινός με άλλο ακίνητο, μετρά εδώ ολόκληρος λόγω πόρτας ({emvada} τ.μ.)")
        if any(Polygon(i).area >= par["elaxisti_trypa_exosti_m2"] for i in balc_g.interiors):
            elleipsi.append("εξώστης: το περίγραμμα έχει τρύπα, στη σελίδα γράφεται μόνο το εξωτερικό όριο")
    else:
        elleipsi.append("εξώστης: κανένας χώρος εξώστη του ακινήτου και καμία πλάκα εξώστη δίπλα του")
    if xoris_exosti := sum(
        not any(gid in portes or g.intersects(q) for q, portes in zip(exostes, portes_exoston, strict=True))
        for gid, g in portes_exo
    ):
        elleipsi.append(f"εξώστης: πόρτες του ακινήτου που βγάζουν έξω χωρίς εξώστη στο μοντέλο: {xoris_exosti}")
    parapets: list[list[float]] = []
    if balc_g is not None:
        gyro = enosi(exostes).buffer(par["perithorio_akinitou_m"])
        kontina = [g for t in m.kagkela if z - 0.3 <= t.zmin <= z + 1.5 and (g := apotyposa(t.plegma)).intersects(gyro)]
        # ένωση: γονέας / μέρη ή επικαλυπτόμενα μέρη δεν μετρούν δύο φορές· σχήμα Π ⇒ ορθογώνια, όχι το κουτί του
        orth_k = [
            o for q in kommatia(unary_union(kontina)) for o in orthogonia_kommatiou(q, par["anoxi_sximatos_kagkelou"])
        ]
        parapets = [
            pl.simeio(o[0], o[1]) + pl.simeio(o[2], o[3])
            for o in synenosi_orthogonion(orth_k, par["anoxi_synenosis_kagkelon_m"])
        ]
        if not parapets:
            elleipsi.append("κιγκλίδωμα εξώστη: δεν βρέθηκε IfcRailing")

    # ---- κουφώματα
    anoigmata: list[dict[str, Any]] = []
    koufwmata: list[list[str]] = []
    dika_domatia = enosi([d.kato for d in dom])
    # χώρος με δικές του πόρτες που δεν ανήκει στο εσωτερικό κανενός ακινήτου (αποθήκη υπογείου): όπως ο γείτονας
    alla_an = enosi(
        [alla]
        + [
            x.kato
            for x in m.alloi_xoroi
            if x.orofos == orofos and str(x.e.ObjectType or "") in on["xoroi_me_dikes_portes_objecttype"]
        ]
    )
    for e, mere in m.koufomata:
        mesa = [s for s in mere if s.zmin < z_epomenou and s.zmax > z]
        if not mesa:
            continue
        perivl = [MultiPoint([tuple(v) for v in s.plegma[0][:, :2]]).convex_hull for s in mesa]
        omades = kommatia(unary_union([p.buffer(0.05) for p in perivl]))
        for i, om in enumerate(sorted(omades, key=lambda q: (q.centroid.x, q.centroid.y))):
            if not om.intersects(zona):
                continue
            dika = [s for s, p in zip(mesa, perivl, strict=True) if p.intersects(om)]
            q = unary_union([p for p in perivl if p.intersects(om)]).convex_hull
            if not isinstance(q, Polygon):
                continue
            if not anikei_sto_akinito(q, kato, dika_domatia, alla_an):
                continue
            zmin, zmax = min(s.zmin for s in dika), max(s.zmax for s in dika)
            kod = str(e.Name or e.GlobalId) + (f"·{i + 1}" if len(omades) > 1 else "")
            (x0, y0), (x1, y1) = _grammi_axona(q)
            platos = round(orthogonio(q)[0] * 100)
            ypsos = round((zmax - zmin) * 100)
            domatio = min(rooms, key=lambda r: Polygon(_pisw(r["p"], pl)).distance(q), default=None)
            eidos = "Πόρτα" if e.is_a("IfcDoor") else "Παράθυρο"
            line = pl.simeio(x0, y0) + pl.simeio(x1, y1)
            koino: dict[str, Any] = {"code": kod, "hl": ypsos, "platos": platos, "global_id": str(e.GlobalId)}
            if e.is_a("IfcDoor"):
                # πορτάκι παταριού: το κάτω μέρος του πάνω από το τελικό δάπεδο, για να μην το κλείνει χαμηλό έπιπλο
                if (kato_cm := round((zmin - z - dapedo) * 100)) > 0:
                    koino["kato_cm"] = kato_cm
                onoma = str(e.Name or "")
                fora = fora_portas(e)
                syromenh = fora.operation in FORES_SYROMENHS
                if syromenh:
                    sy: dict[str, Any] = {"n": kod, "typos": TYPOS_SYROMENHS, "line": line, **koino}
                    fyllo = thesi_syromenhs(q, fora)
                    sy["sec"] = pl.polygono(fyllo)
                    if FORES_SYROMENHS.get(fora.operation or "") and fyllo is q:
                        elleipsi.append(
                            f"πόρτα {kod}: δεν φαίνεται προς ποια πλευρά σύρεται (ο άξονας X της τοποθέτησης δεν είναι"
                            " κατά μήκος του ανοίγματος), το ανοιχτό φύλλο δεν ελέγχεται"
                        )
                    if re.search(por["eisodos_onoma"], onoma):
                        sy["eisodos"] = True
                    anoigmata.append(sy)
                elif apo_ifc_portas(fora, _monadiaio(line)) is None:
                    elleipsi.append(
                        f"πόρτα {kod}: OperationType {fora.operation or 'λείπει'} — πρόταση: η φορά από τον κανόνα"
                        " (προς το μεγαλύτερο δωμάτιο), όχι από το IFC"
                    )
                diplo = bool(re.search(por["diplo_onoma"], onoma))
                fylla = [] if syromenh else _fylla_portas(line, rooms, diplo, por, fora)
                for j, fy in enumerate(fylla):
                    a: dict[str, Any] = {"n": kod if len(fylla) == 1 else f"{kod} φύλλο {j + 1}", "typos": TYPOS_PORTAS}
                    a |= {"sec": fy["sec"], "line": line if j == 0 else None, **koino}
                    a |= {"h": fy["h"], "c": fy["c"], "o": fy["o"]}
                    if re.search(por["eisodos_onoma"], onoma):
                        a["eisodos"] = True
                    anoigmata.append(a)
            else:
                sec = pl.polygono(q)
                anoigmata.append({"n": kod, "typos": TYPOS_PARATHYROU, "sec": sec, "line": line, **koino})
            koufwmata.append(
                [kod, domatio["name"] if domatio else "", f"{eidos} {e.Name or ''}".strip(), f"{platos} × {ypsos}", ""]
            )
    if not anoigmata:
        elleipsi.append("κανένα κούφωμα στο ακίνητο")
    lintels = []
    for t, g in prekia:
        ypsos_an = round((t.zmin - z - dapedo) * 100) if round((t.zmin - z) * 100) else par["ypsos_dokou_lintel_cm"]
        kontino = min(
            anoigmata,
            key=lambda a: Polygon(_pisw_grammi(a["line"], pl)).distance(g) if a["line"] else math.inf,
            default=None,
        )
        lintels.append([*pl.orthogonio(g), ypsos_an, kontino["code"] if kontino else str(t.e.Name)])

    # ---- εσωτερική σκάλα (μόνο ακίνητο με δύο ή περισσότερα επίπεδα)
    skales, elleipsi_skalas = _skales_epipedou(m, kodikos, orofos, orofoi, dika_domatia, par, pl, dapedo)
    elleipsi += elleipsi_skalas

    # ---- κείμενα
    synolo = round(sum(r["area"] for r in rooms), 2)
    balc_emb = _dekadiko(round(sum(q.area for q in exostes), 2))
    eidi_exosti = {str(x.e.ObjectType) for x in xoroi_exosti}
    if len(eidi_exosti) > 1:  # το εμβαδόν μετρά και τα δύο, το κείμενο το λέει
        balc_txt = f"εξώστες και ημιυπαίθριοι {balc_emb}"
    elif eidi_exosti == {"ΗΜΙΥΠΑΙΘΡΙΟΣ"}:
        balc_txt = f"ημιυπαίθριος {balc_emb}"
    else:
        balc_txt = f"εξώστες ({len(exostes)}) {balc_emb}" if len(exostes) > 1 else f"εξώστης {balc_emb}"
    akinito = xoroi[0]
    syntomo = _syntomo(akinito.e.LongName, kodikos)
    ok_x: dict[str, float] = par["oikodomikh_x_cm"]
    if kodikos in ok_x:
        oikodomikh = float(ok_x[kodikos])
    else:
        oikodomikh = EKTOS_SXEDIOU
        elleipsi.append("οικοδομική γραμμή: δεν υπάρχει στο IFC (εκτός σχεδίου)")
    se = stoixeia_ergou(m.f)
    elleipsi += se.elleipsi
    hier = [
        ["ΕΡΓΟ", se.ergo or "—"],
        ["ΚΤΙΡΙΟ", _ktirio(kodikos)],
        ["ΟΡΟΦΟΣ", _onoma_orofou(str(orofos), z)],
        ["ΑΚΙΝΗΤΟ", f"{kodikos} ({syntomo}) — {_typos(kodikos, par)}"],
        ["ΕΜΒΑΔΟΝ", f"{_dekadiko(synolo)} τ.μ. καθαρό · {balc_txt} τ.μ."],
    ]
    pigi = pigi or {}
    # τα στοιχεία της μελέτης είναι του ακινήτου, όχι του επιπέδου: μία πηγή, ο χώρος του κατώτερου επιπέδου
    st, elleipsi_st = stoixeia_meletis(_thesi_akinitou(m, kodikos, par)[0][0].e, m.f)
    elleipsi += elleipsi_st
    fields = [
        ["Αρ. σχεδίου", f"{arithmos} (προσωρινός)", "Έκδοση", f"{st['ekdosi']} · {hmeromhnia}".strip(" ·")],
        ["Κλίμακα", "γραφική (βλ. 1 μ.)", "Γλώσσα", "el"],
        ["Συνέταξε", st["meletitis"], "Έλεγξε / ενέκρινε", st["elegxe"]],
        ["Αποφάσεις", st["apofaseis"], "Πρότυπα", st["protypa"]],
        ["Πηγές", f"IFC {pigi.get('arxeio', '')} · sha256 {pigi.get('sha256', '')[:12]}", "", ""],
    ]
    epipla_ifc, elleipsi_epiplon, dwmatia_ifc = _epipla_ifc(
        m, dom, rooms, z, z_epomenou, pl, str(kim.get("epipla_apo_ifc", "από το IFC")), dapeda
    )
    elleipsi += elleipsi_epiplon
    kan = kanones if kanones is not None else kn.diavase()
    eidi, paroxes, elleipsi_diktyon = _eidi_diktyon(m, rooms, z, z_epomenou, pl, epipla_ifc, par, kan, dapeda)
    epipla_montelou = sum(e["typos_ifc"] not in EIDH_YGIEINHS for e in epipla_ifc)
    plithos_ifc, dwmatia_arx = len(epipla_ifc), list(dwmatia_ifc)
    epipla_ifc += eidi
    anoxi_paroxis = float(kn.timi(dict(kan), "topothetisi", "pagkos_gyro_apo_neroxyti")["anoxi_paroxis_cm"]) / 100
    elleipsi += elleipsi_diktyon + _onomase_kouzina(epipla_ifc, paroxes, rooms, par["diktya"], anoxi_paroxis * pl.k)
    xwroi_eidon = Xwroi(rooms, polygono).ana_xwro(eidi)
    dwmatia_ifc += [r["id"] for r in rooms if r["id"] in xwroi_eidon and r["id"] not in dwmatia_ifc]
    res: list[list[str]] = [["INFO", f"{r['id']} {_dekadiko(r['area'])} τ.μ."] for r in rooms]
    if plithos_ifc:
        res.append(
            [
                "INFO",
                f"έπιπλα: {kim.get('epipla_apo_ifc', 'από το IFC')} ({plithos_ifc} στοιχεία, {', '.join(dwmatia_arx)})",
            ]
        )
    for p in m.diktya.piges if m.diktya is not None else []:
        apo = str(kim["apo_diktya"]).format(arxeio=p["arxeio"])
        res.append(["INFO", f"είδη και κουτιά: {apo} ({sum(e['protasi'] == apo for e in eidi)} στοιχεία)"])
    if not epipla_ifc:
        res.append(["INFO", kim["xoris_epiplosi"]])
    res += [["ΠΡΟΣΟΧΗ", f"από το IFC: {x}"] for x in elleipsi]
    mat = copy.deepcopy(par["mat"])
    mat.update(copy.deepcopy(pr.get("mat", {})))
    for k, v in par["mat"].items():
        mat.setdefault(k, copy.deepcopy(v))

    xs_dom = [p[0] for r in rooms for p in r["p"]]
    lista_exoston = [
        {"p": pl.polygono(q), "area": round(q.area, 2), "portes": portes}
        for q, portes in zip(exostes, portes_exoston, strict=True)
    ]
    alla_simeia = [[float(p[0]), float(p[1])] for w in walls for p in w["p"]]
    alla_simeia += [[float(e[i]), float(e[i + 1])] for e in etics for i in (0, 2)]
    if balc_g is not None:
        alla_simeia += [s for q in exostes for s in pl.polygono(q)]
    d: dict[str, Any] = {
        "ekdosh": st["ekdosi"],
        "arithmos": arithmos,
        "hmeromhnia": hmeromhnia,
    }
    if "etaireia" in pr:
        d["etaireia"] = copy.deepcopy(pr["etaireia"])
    d |= {
        "parallagh": st["parallagh"],
        "summary": {"SYGKROUSEIS": 0, "PROSOXH": len(elleipsi)},
        "res": res,
        "hier": hier,
        "fields": fields,
        "L": round(max(xs_dom, default=0.0) - min(xs_dom, default=0.0)),
        "walls": walls,
        **({"toixoi_xamhloi": toixoi_xamhloi} if toixoi_xamhloi else {}),
        "etics": etics,
        "beams": beams,
        "balc": balc,
        **({"balc_p": balc_p} if balc_p else {}),
        **({"exostes": lista_exoston} if len(lista_exoston) > 1 else {}),
        "parapets": parapets,
        "oikodomikh_x": oikodomikh,
        "mat": mat,
        "rooms": rooms,
        **({"skales": skales} if skales else {}),
    }
    for k in PINAKES_EPIPLOSIS:
        d[k] = []
    d["epipla"] = epipla_ifc
    d["symvola"] = _diastaseis(rooms, alla_simeia, float(par["diastaseis"]["apostasi_cm"]))
    d["symvola"] += _syllektes_diktyon(m, rooms, z, pl, par, dapeda)
    d |= {
        "anoigmata": anoigmata,
        "lintels": lintels,
        "koufwmata": koufwmata,
        "apofash": [
            f"Παράγεται από το IFC ({pigi.get('arxeio', '')}, sha256 {pigi.get('sha256', '')}):"
            " καμία αλλαγή με το χέρι.",
            *([] if epipla_ifc else [kim["xoris_epiplosi"]]),
            *[f"Λείπει: {x}" for x in elleipsi],
        ],
        "walls3d": walls3d,
    }
    if se.geo is not None:
        d["geo"] = se.geo
    d["paragogi"] = {
        "apo": "pagonis_bim.meleti.paragogi",
        "ifc": pigi.get("arxeio", ""),
        "sha256_ifc": pigi.get("sha256", ""),
        "orofos": orofos,
        "global_id": str(akinito.e.GlobalId),
        "elleipsi": elleipsi,
        "dapedo_cm": round(dapedo * 100.0, 1),  # τελικό δάπεδο πάνω από τη στάθμη του ορόφου: το 0 των υψών
    }
    if se.vorras is not None:
        d["paragogi"]["vorras"] = se.vorras
    if dwmatia_ifc:
        d["paragogi"]["epipla_ifc"] = dwmatia_ifc
    if m.diktya is not None:
        d["paragogi"]["diktya"] = m.diktya.piges
        d["paragogi"]["paroxes"] = paroxes
    return Meleti(kodikos, d, elleipsi, leipoun_id, orofos, z, epipla_montelou=epipla_montelou)


def meleti_epipedon(m: Montelo, kodikos: str, par: Mapping[str, Any], **k: Any) -> Meleti:
    """Η μελέτη του ακινήτου με όλα τα επίπεδά του: το κατώτερο, με τα επόμενα στο ``pano`` (ADR-0009)."""
    proto, *pano = [meleti_akinitou(m, kodikos, par, orofos=o, **k) for o in orofoi_akinitou(m, kodikos, par)]
    proto.pano = pano
    if pano:
        for e, apo in zip(proto.epipeda, sk.afetiria_diadromis([e.dedomena for e in proto.epipeda]), strict=True):
            e.dedomena["diadromh_apo"] = apo
    return proto


def _pisw(p: list[list[float]], pl: Plaisio) -> list[tuple[float, float]]:
    return [(x / pl.k + pl.x0, y / pl.k + pl.y0) for x, y in p]


def _pisw_grammi(line: list[float], pl: Plaisio) -> list[tuple[float, float]]:
    (a, b), (c, e) = _pisw([line[:2], line[2:]], pl)
    return [(a, b), (c, e), (c + 1e-6, e + 1e-6)]


def kodikoi_akiniton(m: Montelo) -> list[str]:
    return sorted({a.kodikos for a in m.akinita if a.kodikos})


def sha256_arxeiou(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as r:
        for kom in iter(lambda: r.read(1 << 20), b""):
            h.update(kom)
    return h.hexdigest()


def se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, indent=1, allow_nan=False) + "\n").encode("utf-8")


# ------------------------------------------------------------------------------------------------------- εκτέλεση


@dataclass
class Apotelesma:
    meletes: list[Meleti]
    anafora: dict[str, Any]
    arxeia: list[Path]


def _synopsi_sygkrisis(xeir: Mapping[str, Any], parag: Mapping[str, Any]) -> dict[str, Any]:
    def domatia(d: Mapping[str, Any]) -> dict[str, float]:
        return {str(r.get("id")): float(r.get("area", 0)) for r in d.get("rooms", [])}

    return {
        "domatia_xeiropoiito": domatia(xeir),
        "domatia_ifc": domatia(parag),
        "plithi": {
            k: [len(xeir.get(k, [])), len(parag.get(k, []))]
            for k in ("rooms", "walls", "anoigmata", "koufwmata", "lintels", "etics", "beams", "parapets", "epipla")
        },
        "balc": [xeir.get("balc"), parag.get("balc")],
    }


def _grammi_anaforas(ml: Meleti) -> dict[str, Any]:
    """Τα πλήθη ενός επιπέδου για την αναφορά."""
    d = ml.dedomena
    from .elegxoi import DEN_ELEGXTHIKE

    den = sum(1 for e in d.get("evrimata", []) if e["k"] == DEN_ELEGXTHIKE)
    return {
        "kodikos": ml.kodikos,
        "orofos": ml.orofos,
        "domatia": len(d["rooms"]),
        "toixoi": len(d["walls"]),
        "anoigmata": len(d["anoigmata"]),
        "epipla": len(d["epipla"]),
        "symvola": sum(1 for s in d.get("symvola", []) if s.get("t") != "dim"),
        "sygkrouseis": sum(1 for e in d.get("evrimata", []) if e["k"] == "ΣΥΓΚΡΟΥΣΗ"),
        "prosoxi": sum(1 for e in d.get("evrimata", []) if e["k"] == "ΠΡΟΣΟΧΗ"),
        **({"den_elegxthikan": den} if den else {}),
        "elleipsi": ml.elleipsi,
    }


def grammes_diktyon(dk: Mapping[str, Any]) -> list[str]:
    """Μία γραμμή ανά μοντέλο Η/Μ: πόσα από τα στοιχεία του μπήκαν σε δωμάτιο."""
    onomata = {"eidi": "είδη", "kalymmata": "κουτιά", "paroxes": "παροχές"}
    return [
        f"{x['arxeio']}: " + ", ".join(f"{o} {x[k][0]} από {x[k][1]}" for k, o in onomata.items()) + " σε δωμάτια"
        for x in dk["logariasmos"]
    ]


def _md(anafora: Mapping[str, Any]) -> str:
    gr = [
        "# Κατόψεις μελέτης από το IFC — αναφορά (ΜΕΛ-ΟΛΑ, φάση 1)",
        "",
        f"- IFC: `{anafora['ifc']}` · sha256 `{anafora['sha256_ifc']}`",
        f"- Ακίνητα στο IFC: **{anafora['plithos']}** · αρχεία JSON: {len(anafora['akinita'])}",
        f"- {anafora['simeiosi_epiplosis']}",
        "",
        "| Ακίνητο | Όροφος | Δωμάτια | Τοίχοι | Ανοίγματα | Λείπει |",
        "|---|---|---|---|---|---|",
    ]
    for a in [g for ak in anafora["akinita"] for g in (ak, *ak.get("epipeda", []))]:
        leipei = "<br>".join(a["elleipsi"]) or "—"
        gr.append(f"| {a['kodikos']} | {a['orofos']} | {a['domatia']} | {a['toixoi']} | {a['anoigmata']} | {leipei} |")
    s = anafora.get("sygkrisi")
    if s:
        gr += ["", f"## Σύγκριση με το χειροποίητο ({s['kodikos']})", ""]
        gr.append(f"- Ίδια φύλλα: {s['idia_fylla']} · διαφορές: {s['diafores']}")
        gr.append("- Δωμάτια (τ.μ.), χειροποίητο → IFC:")
        x, i = s["synopsi"]["domatia_xeiropoiito"], s["synopsi"]["domatia_ifc"]
        for k in sorted(set(x) | set(i)):
            gr.append(f"  - {k}: {x.get(k, '—')} → {i.get(k, '—')}")
        gr.append("- Πλήθη (χειροποίητο / IFC):")
        for k, (a, b) in s["synopsi"]["plithi"].items():
            gr.append(f"  - {k}: {a} / {b}")
        gr.append(f"- Εξώστης: {s['synopsi']['balc'][0]} → {s['synopsi']['balc'][1]}")
    tb = anafora.get("themata_bcf")
    if tb:
        gr += ["", f"## Θέματα από BCF (`{tb['arxeio']}`)", ""]
        gr.append(
            f"- Θέματα: {tb['themata']} · ανοιχτά: {tb['anoixta']} · στις σελίδες: {tb['sti_selida']}"
            f" · σε άλλα ακίνητα: {tb['ektos_akiniton']}"
        )
        gr += [f"- ΠΡΟΣΟΧΗ: {x}" for x in tb["prosoxi"]]
    if dk := anafora.get("diktya"):
        gr += ["", "## Μοντέλα Η/Μ (`--diktya`)", ""]
        gr += [f"- {x}" for x in grammes_diktyon(dk)]
        gr += [f"- ΠΡΟΣΟΧΗ: {x}" for x in dk["prosoxi"]]
        gr += [f"- εκτός δωματίων: {x}" for x in dk["ektos"]]
    al = anafora.get("bcf", {}).get("allages_guid")
    if al:
        gr += ["", f"## Θέματα του προηγούμενου `{anafora['bcf']['arxeio']}` που άλλαξαν", ""]
        gr += [f"- νέο GUID: `{x['palio']}` → `{x['neo']}`" for x in al["antistoixia"]]
        gr += [f"- δεν βγαίνει πια: `{x['guid']}` ({x['katastasi']}) {x['titlos']}" for x in al["xoris_antistoixia"]]
    idia = anafora.get("bcf", {}).get("idia_kleidia")
    if idia:
        gr += ["", "## Ευρήματα που δεν ξεχωρίζουν στο BCF", ""]
        gr += [
            f"- ΠΡΟΣΟΧΗ: {x['arithmos']} · έλεγχος {x['elegxos']} · {', '.join(x['refs'])}: {x['plithos']} ευρήματα"
            " στο ίδιο κελί, το GUID τους δεν είναι σταθερό"
            for x in idia
        ]
    if anafora["ekkremotites_selidas"]:
        gr += ["", "## Εκκρεμότητες της σελίδας `meleti.html`", ""]
        gr += [f"- {x}" for x in anafora["ekkremotites_selidas"]]
    return "\n".join(gr) + "\n"


def ektelese(
    ifc: Path,
    fakelos: Path,
    *,
    par: Mapping[str, Any],
    protypo: Mapping[str, Any] | None = None,
    sygkrisi: Path | None = None,
    akinita: Iterable[str] | None = None,
    hmeromhnia: str = "",
    nimata: int | None = None,
    kanones: Mapping[str, Any] | None = None,
    thesi: Mapping[str, Any] | None = None,
    bcf_thematon: Path | None = None,
    diktya: Iterable[Path] = (),
    theseis: Mapping[str, Any] | None = None,
) -> Apotelesma:
    """Διαβάζει το IFC (μόνο ανάγνωση) και γράφει ένα JSON ανά ακίνητο + `anafora_meletis.json` + `ANAFORA.md`.

    Με ``kanones`` (``kanones.diavase()``) προστίθεται η αυτόματη επίπλωση (φάση 2β, ``topothetisi``)
    και τα σύμβολα Η/Μ, υδραυλικών και κλιματισμού (φάση 2γ, ``symvola``) και τους κοινούς
    ελέγχους με δομημένα ευρήματα (φάση 2δ, ``elegxoi``).
    Με ``thesi`` (``kleidi.diavase_thesi()``) κάθε JSON παίρνει το ``kleidi`` (σκαρίφημα θέσης) του ακινήτου.
    Με ``diktya`` (IFC των Η/Μ, μόνο ανάγνωση) τα είδη, τα κουτιά στηλών και οι παροχές έρχονται από εκεί (ADR-0016).
    Με ``theseis`` (``dilomenes.diavase()``) και ``kanones`` μπαίνουν οι δηλωμένες θέσεις που λείπουν από το μοντέλο.
    Με ``bcf_thematon`` (BCF του έργου, μόνο ανάγνωση) τα ανοιχτά θέματα μπαίνουν στο ``themata`` (#450).
    """
    import ifcopenshell

    protypo = elegxos_protypou(protypo)  # πριν ανοίξει το μοντέλο
    sha = sha256_arxeiou(ifc)
    f = ifcopenshell.open(str(ifc))
    m = diavase(f, par, nimata=nimata)
    if arxeia_diktyon := list(diktya):
        m.diktya = di.diavase_diktya(arxeia_diktyon, par["diktya"], nimata=nimata)
    kodikoi = kodikoi_akiniton(m)
    if akinita:
        zitoumena = list(akinita)
        agnosta = [k for k in zitoumena if k not in kodikoi]
        if agnosta:
            raise ValueError(f"δεν υπάρχουν στο IFC: {', '.join(agnosta)}")
        kodikoi = zitoumena
    if theseis is not None and not set(theseis["akinita"]) & set(
        kodikoi
    ):  # λάθος αρχείο: σιωπηλά δεν θα έμπαινε τίποτα
        raise ValueError("κανένα ακίνητο του αρχείου θέσεων δεν υπάρχει στο IFC")
    pigi = {"arxeio": ifc.name, "sha256": sha}
    if m.diktya is not None:
        katataxi_diktyon(m, par)  # πριν από κάθε μελέτη: μοντέλο που δεν ταιριάζει πουθενά σταματά εδώ
    meletes = [
        meleti_epipedon(m, k, par, protypo=protypo, pigi=pigi, hmeromhnia=hmeromhnia, kanones=kanones) for k in kodikoi
    ]
    fylla = [e for ml in meletes for e in ml.epipeda]  # μία μελέτη ανά επίπεδο: ίδιοι κανόνες και έλεγχοι σε όλες
    anafora_bcf = themata_apo_bcf(m, fylla, par, bcf_thematon, nimata=nimata) if bcf_thematon else None
    if kanones is not None:
        from . import anaptygmata, elegxoi, metopa, symvola
        from .topothetisi import efarmose

        xoris = par["keimena"]["xoris_epiplosi"]
        for ml in fylla:
            d = ml.dedomena
            d["res"] = [r for r in d["res"] if r[1] != xoris]
            d["apofash"] = [a for a in d["apofash"] if a != xoris]
            if theseis is not None:
                prosthese(d, theseis, Plaisio(par["plaisio"]), kanones, ml.kodikos, ml.orofos)
            apo_ifc = list(d["epipla"])
            if apo_ifc:
                zw = zwnes_epiplon_ifc(d, kanones, float(par["plaisio"]["ana_metro"]))
                xorista = {**d, "res": [], "summary": {}}  # οι γραμμές τους γράφονται μόνο αν χρειαστούν
                zs = zwnes_epiplon_ifc(xorista, kanones, float(par["plaisio"]["ana_metro"]), sketoi=True)
                efarmose(d, kanones, float(par["plaisio"]["ana_metro"]), yparxonta=(apo_ifc, zw), zwnes_sketon=zs)
                d["epipla"] = apo_ifc + d["epipla"]
                d["zwnes"] = zw + d["zwnes"]
            else:
                efarmose(d, kanones, float(par["plaisio"]["ana_metro"]))
            if d.get("parallagh") and d["paragogi"].get("epiplosi"):
                # χωρίς έπιπλα του αρχιτεκτονικού το κείμενο περιγράφει άλλη επίπλωση από την πρόταση που σχεδιάζεται
                if not ml.epipla_montelou:
                    d["parallagh"] = ""
                giati = "parallagh_symplirosi" if ml.epipla_montelou else "parallagh_xoris_isxy"
                d["res"].append(["INFO", str(par["keimena"][giati])])
            symvola.efarmose(d, kanones, float(par["plaisio"]["ana_metro"]))
            elegxoi.efarmose(d, kanones, float(par["plaisio"]["ana_metro"]))
            metopa.efarmose(d, kanones, float(par["plaisio"]["ana_metro"]))
            anaptygmata.efarmose(d, kanones, float(par["plaisio"]["ana_metro"]))
            dkt.grapse(d, evrimata_dokou_toixou(m, ml.kodikos, par, ml.orofos))
            grammi_elegxou(d, par["keimena"], str(kanones.get("ekdosh", "")))
    xoris_kleidi: list[str] = []
    if thesi is not None:
        from . import kleidi as kl

        kp = par["kleidi_thesis"]
        vorras = stoixeia_ergou(f).vorras
        info = kl.plirofories(thesi, kp, par["typoi_akiniton"], None if vorras is None else vorras["moires"])
        kti = kl.plirofories_ktirion(thesi, info)
        lista = [ml.kodikos for ml in meletes]
        for ml in fylla:
            k = kl.kleidi_akinitou(
                thesi,
                ml.kodikos,
                kp=kp,
                ypsos_orofou_m=float(par["ypsos_orofou_m"]),
                info=info,
                ktiria_info=kti,
                meletes=lista,
                orofos=ml.orofos,
            )
            if k is None:
                if ml.kodikos not in xoris_kleidi:
                    xoris_kleidi.append(ml.kodikos)
                continue
            if sfalmata := kl.elegxos(k):
                raise ValueError(f"kleidi του {ml.kodikos} εκτός σχήματος: {'; '.join(sfalmata[:3])}")
            ml.dedomena["kleidi"] = k
    fakelos.mkdir(parents=True, exist_ok=True)
    arxeia = []
    for ml in meletes:
        p = fakelos / f"{ml.kodikos}.json"
        epipeda = [Epipedo(e.orofos, _lektiko_orofou(e.orofos), e.z, e.dedomena) for e in ml.epipeda]
        p.write_bytes(se_bytes(enose(epipeda)))
        arxeia.append(p)
    leipoun = sorted({i for ml in fylla for i in ml.leipoun_id})
    anafora: dict[str, Any] = {
        "ifc": ifc.name,
        "sha256_ifc": sha,
        "plithos": len(meletes),
        "simeiosi_epiplosis": (
            str(kanones["genika"]["endeixi"]["timi"]) if kanones is not None else par["keimena"]["xoris_epiplosi"]
        ),
        "akinita": [
            _grammi_anaforas(ml) | ({"epipeda": [_grammi_anaforas(e) for e in ml.pano]} if ml.pano else {})
            for ml in meletes
        ],
        "ekkremotites_selidas": (
            [
                "η σελίδα ζητά δωμάτια με id "
                + ", ".join(leipoun)
                + " (RM στο ανώτερο επίπεδο του script): χωρίς αυτά σταματά· χρειάζεται `?.` στη σελίδα,"
                " όχι επινόηση δωματίου"
            ]
            if leipoun
            else []
        ),
    }
    if anafora_bcf is not None:
        anafora["themata_bcf"] = anafora_bcf
    if m.diktya is not None:
        kt = katataxi_diktyon(m, par)
        anafora["diktya"] = {
            "piges": m.diktya.piges,
            "prosoxi": m.diktya.prosoxi,
            "logariasmos": kt.logariasmos,
            "ektos": kt.ektos,
        }
    if thesi is not None:
        anafora["kleidi"] = {
            "pigi": thesi.get("pigi", ""),
            "arxeia": thesi.get("arxeia", {}),
            "me_kleidi": len(meletes) - len(xoris_kleidi),
            "xoris_kleidi": xoris_kleidi,
        }
    if sygkrisi is not None:
        xeir = json.loads(sygkrisi.read_text(encoding="utf-8"))
        kod = sygkrisi.stem
        parag = next((ml.dedomena for ml in meletes if ml.kodikos == kod), None)
        if parag is None:
            raise ValueError(f"το χειροποίητο {sygkrisi.name} δεν αντιστοιχεί σε ακίνητο που παράχθηκε")
        from .sygkrisi import sygkrise

        an = sygkrise(xeir, parag, par)
        anafora["sygkrisi"] = {
            "kodikos": kod,
            "idia_fylla": an.dedomena["idia_fylla"],
            "diafores": len(an.dedomena["diafores"]),
            "ana_pedio": an.dedomena["ana_pedio"],
            "synopsi": _synopsi_sygkrisis(xeir, parag),
        }
        p = fakelos / f"sygkrisi_{kod}.json"
        p.write_bytes(an.periexomeno)
        arxeia.append(p)
    if kanones is not None:
        from . import elegxoi

        vima = float(par["bcf_kannavos_thesis_cm"]) * float(par["plaisio"]["ana_metro"]) / 100.0  # μονάδες σελίδας
        p = fakelos / ARXEIO_BCF
        # τα ευρήματα κρατούν το GUID της προηγούμενης παραγωγής· όσα δεν το κρατούν γράφονται στην αναφορά
        try:
            yparxonta = bcf.diavase(p) if p.is_file() else []
            allages = elegxoi.allages_guid(yparxonta, [ml.dedomena for ml in fylla], vima)
            themata = [th for ml in fylla for th in elegxoi.themata_bcf(ml.dedomena, vima, prin=yparxonta)]
        except (zipfile.BadZipFile, ET.ParseError) as e:
            raise ValueError(f"το προηγούμενο {p} δεν διαβάζεται ως BCF ({e})· μετακινήστε το πρώτα") from e
        p.unlink(missing_ok=True)
        elegxoi.grapse_bcf(themata, p)
        anafora["bcf"] = {"arxeio": p.name, "themata": len(themata)}
        if allages:
            anafora["bcf"]["allages_guid"] = allages
        if idia := [x for ml in fylla for x in elegxoi.idia_kleidia(ml.dedomena, vima)]:
            anafora["bcf"]["idia_kleidia"] = idia
        arxeia.append(p)
    p = fakelos / ARXEIO_ANAFORAS
    p.write_bytes(se_bytes(anafora))
    arxeia.append(p)
    p = fakelos / "ANAFORA.md"
    p.write_text(_md(anafora), encoding="utf-8", newline="\n")
    arxeia.append(p)
    return Apotelesma(meletes, anafora, arxeia)
