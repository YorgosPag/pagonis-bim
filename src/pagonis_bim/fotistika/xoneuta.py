"""ΦΩΤ-ΧΩΝ-01 βήμα 1: διάγνωση χωνευτών φωτιστικών (φορέας, εσοχή, θήκη, χώρος στο πάχος, IP / IK).

Για κάθε ``IfcLightFixture`` του IFC βρίσκει τον φορέα από πάνω του (``IfcSlab`` που ακουμπά στην κορυφή του
φωτιστικού: πλάκα εξώστη, στέγαστρο, οροφή) και ελέγχει όσα ήδη ζητούν οι κανόνες (Κ-063, Κ-090, Κ-091):

* ``XWNEYTO_XWRIS_ESOXH`` (σφάλμα): ο φορέας δεν έχει ``IfcRelVoidsElement`` (``IfcOpeningElement`` ή
  ``IfcVoidingFeature``) στη θέση του φωτιστικού· το φωτιστικό είναι «κολλημένο» στην πλάκα.
* ``XWNEYTO_XWRIS_THIKI`` (σφάλμα): καμία θήκη σκυροδέτησης (``IfcJunctionBox`` / ``IfcDiscreteAccessory``) με
  γεωμετρία μέσα στην πλάκα, πάνω από το φωτιστικό.
* ``TYPOS_STIRIKSIS_LEIPEI`` (προειδοποίηση): φωτιστικό κάτω από πλάκα χωρίς ``LightFixtureMountingType``·
  οι έλεγχοι οπής / θήκης γίνονται μόνο για ``RECESSED``. Ο φορέας (και από αυτόν ``eidos``, ``ektos``, IP / IK)
  βρίσκεται για κάθε τύπο στήριξης· ``katastasi`` = ``oxi_xoneuto`` (άλλος τύπος) ή ``xoris_typo`` (χωρίς τύπο).
* ``THIKI_DEN_XWRAEI`` (σφάλμα): η θήκη μπαίνει στην πλάκα βαθύτερα από πάχος − επικάλυψη άνω οπλισμού.
* ``THIKI_SYGKROUSI_DOKARI`` (σφάλμα, βήμα 9): η θήκη μπαίνει μέσα σε ``IfcBeam`` περισσότερο από την ανοχή σε κάθε
  άξονα (κοινή παρειά δεν μετρά)· τα δοκάρια στο πεδίο ``dokaria``.
* ``THYRES_ASYNDETES`` (σφάλμα, βήμα 5): ``IfcDistributionPort`` του φωτιστικού ή της θήκης χωρίς
  ``IfcRelConnectsPorts``· οι θύρες στο πεδίο ``asyndetes_thyres``. Στοιχείο χωρίς θύρες δεν ελέγχεται.
* ``IP_LEIPEI`` / ``IP_XAMHLO`` / ``IK_LEIPEI`` (προειδοποίηση): φωτιστικό εξωτερικού χώρου (φορέας εξώστης /
  στέγαστρο ή ``IsExternal``) χωρίς IP, με IP κάτω από IP44 (EN 60529) ή χωρίς IK (EN 62262).

Επικάλυψη: c_nom = c_min,dur + Δc_dev (EN 1992-1-1 §4.4.1)· προεπιλογή 30 + 10 mm για XC4 (εξωτερικός χώρος),
κατηγορία S4 (πίνακας 4.4N). Όρια: η θέση συγκρίνεται με ορθογώνια κουτιά (AABB) σε συντεταγμένες κόσμου, άρα
σε κεκλιμένη πλάκα το πάχος είναι το κατακόρυφο εύρος της. Η διόρθωση του μοντέλου είναι του Claude
(``vendor/claude_bim/``, BLD-05)· εδώ μόνο διάγνωση. Ίδιο IFC ⇒ ίδια bytes (Κ-099).
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import numpy as np
from jsonschema import Draft202012Validator
from numpy.typing import NDArray

from ..dedomena3d.stathmes import orofos_tou

EKDOSI_SXHMATOS = 2
PROSARMOGEAS = "pagonis_bim.fotistika.xoneuta 1.0"
ARXEIO = "xoneuta.json"
ARXEIO_MD = "xoneuta.md"
SXHMA = "xoneuta.schema.json"
_APAGOREYMENOS_FAKELOS = "public"
EPIKALYPSI_M = 0.040  # XC4, S4: c_min,dur 30 mm + Δc_dev 10 mm
PIGI_EPIKALYPSIS = "EN 1992-1-1 §4.4.1, πίνακας 4.4N: XC4, S4 (30 mm) + Δc_dev 10 mm"
ANOXI_Z_M = 0.02  # απόσταση κορυφής φωτιστικού από κάτω παρειά πλάκας που μετρά ως «ακουμπά»
ELAXISTO_IP = (4, 4)
# Επικάλυψη θήκης / δοκαριού κάτω από την οποία δεν μετρά ως σύγκρουση (ακρίβεια μοντέλου), χωρίς πηγή (ΠΑΡ-01)
ANOXI_SYGKROUSIS_M = 0.001
# Αριθμητική ανοχή στις συγκρίσεις στάθμης (όχι σχεδιαστική τιμή)
ANOXI_M = 1e-6
KODIKOI = (
    "XWNEYTO_XWRIS_ESOXH",
    "XWNEYTO_XWRIS_THIKI",
    "THIKI_DEN_XWRAEI",
    "THIKI_SYGKROUSI_DOKARI",
    "THYRES_ASYNDETES",
    "IP_LEIPEI",
    "IP_XAMHLO",
    "IK_LEIPEI",
    "TYPOS_STIRIKSIS_LEIPEI",
)
_SFALMATA = frozenset(KODIKOI[:5])
_THIKES = ("IfcJunctionBox", "IfcDiscreteAccessory")
_EIDOS = (("ΕΞΩΣΤ", "exostis"), ("ΣΤΕΓΑΣΤ", "stegastro"))
_IP = re.compile(r"IP\s*([0-6X])([0-9X])", re.IGNORECASE)

Kouti = tuple[NDArray[np.float64], NDArray[np.float64]]


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes
    md: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


def _koutia(f: Any, stoixeia: list[Any]) -> dict[int, Kouti]:
    """Ορθογώνιο κουτί (min, max) σε συντεταγμένες κόσμου για κάθε στοιχείο με γεωμετρία."""
    geom: Any = ifcopenshell.geom  # χωρίς τύπους στο ifcopenshell
    rythmiseis = geom.settings()
    rythmiseis.set("use-world-coords", True)
    ap: dict[int, Kouti] = {}
    for el in stoixeia:
        if el.Representation is None:
            continue
        try:
            forma: Any = geom.create_shape(rythmiseis, el)
        except RuntimeError:
            continue
        v = np.asarray(forma.geometry.verts, dtype=np.float64).reshape(-1, 3)
        if len(v):
            ap[el.id()] = (v.min(axis=0), v.max(axis=0))
    return ap


def _epikalypsi_xy(a: Kouti, b: Kouti) -> float:
    d = np.minimum(a[1][:2], b[1][:2]) - np.maximum(a[0][:2], b[0][:2])
    return float(d[0] * d[1]) if (d > 0).all() else 0.0


def _kanoniko(keimeno: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", keimeno.upper()) if unicodedata.category(c) != "Mn")


def eidos_forea(plaka: Any) -> str:
    """``exostis`` / ``stegastro`` από όνομα ή ObjectType, αλλιώς ``plaka``."""
    keimeno = _kanoniko(" ".join(str(x) for x in (plaka.Name, plaka.ObjectType) if x))
    return next((e for lexi, e in _EIDOS if lexi in keimeno), "plaka")


def vathmos_ip(kodikos: str | None) -> tuple[int, int] | None:
    """«IP65» → (6, 5)· «X» μετρά ως 0 (χωρίς δοκιμή)· άκυρο → None."""
    m = _IP.search(kodikos or "")
    if m is None:
        return None
    return tuple(0 if c.upper() == "X" else int(c) for c in m.groups())  # type: ignore[return-value]


def _ektos(el: Any) -> bool:
    return any(isinstance(ps, dict) and bool(ps.get("IsExternal")) for ps in uel.get_psets(el).values())


def _foreas(k: Kouti, plakes: list[tuple[Any, Kouti]]) -> tuple[Any, Kouti] | None:
    """Η πλάκα πάνω από το φωτιστικό: επικάλυψη σε κάτοψη, κορυφή φωτιστικού στην κάτω παρειά (ή μέσα της)."""
    kentro_z = (k[0][2] + k[1][2]) / 2
    ypopsifioi = [
        (abs(float(k[1][2] - pk[0][2])), str(p.GlobalId), p, pk)
        for p, pk in plakes
        if _epikalypsi_xy(k, pk) > 0 and k[1][2] >= pk[0][2] - ANOXI_Z_M and kentro_z < (pk[0][2] + pk[1][2]) / 2
    ]
    if not ypopsifioi:
        return None
    _, _, p, pk = min(ypopsifioi, key=lambda x: (x[0], x[1]))
    return p, pk


def _esoxi(k: Kouti, plaka: Any, koutia: dict[int, Kouti]) -> Any:
    """Το ``IfcOpeningElement`` / ``IfcVoidingFeature`` του φορέα που πέφτει στη θέση του φωτιστικού."""
    for rel in sorted(getattr(plaka, "HasOpenings", ()) or (), key=lambda r: str(r.RelatedOpeningElement.GlobalId)):
        op = rel.RelatedOpeningElement
        if op.id() in koutia and _epikalypsi_xy(k, koutia[op.id()]) > 0:
            return op
    return None


def _thiki(k: Kouti, pk: Kouti, thikes: list[tuple[Any, Kouti]]) -> tuple[Any, Kouti] | None:
    mesa = [
        (-_epikalypsi_xy(k, tk), str(t.GlobalId), t, tk)
        for t, tk in thikes
        if _epikalypsi_xy(k, tk) > 0 and tk[1][2] > pk[0][2] + ANOXI_M and tk[0][2] < pk[1][2]
    ]
    if not mesa:
        return None
    _, _, t, tk = min(mesa, key=lambda x: (x[0], x[1]))
    return t, tk


def _dokaria(tk: Kouti, dokaria: list[tuple[Any, Kouti]], anoxi_m: float) -> list[Any]:
    """Τα δοκάρια που η θήκη μπαίνει μέσα τους περισσότερο από ``anoxi_m`` σε κάθε άξονα (ταξινομημένα)."""
    return [d for d, dk in dokaria if (np.minimum(tk[1], dk[1]) - np.maximum(tk[0], dk[0]) > anoxi_m).all()]


def _asyndetes(*stoixeia: Any) -> list[str]:
    """Οι ``IfcDistributionPort`` (``IfcRelNests``) των στοιχείων χωρίς ``IfcRelConnectsPorts``, ταξινομημένες."""
    return sorted(
        str(t.GlobalId)
        for s in stoixeia
        if s is not None
        for r in getattr(s, "IsNestedBy", ()) or ()
        for t in r.RelatedObjects
        if t.is_a("IfcDistributionPort") and not (t.ConnectedTo or t.ConnectedFrom)
    )


def _m(x: float) -> float:
    return round(float(x), 4) + 0.0


def _onoma(el: Any) -> str | None:
    return str(el.Name) if el is not None and el.Name else None


def _grammi(
    fot: Any,
    k: Kouti | None,
    plakes: list[tuple[Any, Kouti]],
    thikes: list[tuple[Any, Kouti]],
    koutia: dict[int, Kouti],
    epikalypsi_m: float,
    dokaria: list[tuple[Any, Kouti]],
    anoxi_sygkrousis_m: float,
) -> tuple[dict[str, Any], list[tuple[str, str]]]:
    psets = uel.get_psets(fot)
    hl = psets.get("Pset_ElectricalDeviceCommon", {})
    ip = str(hl["IP_Code"]) if hl.get("IP_Code") else None
    ik = str(hl["IK_Code"]) if hl.get("IK_Code") else None
    typos = psets.get("Pset_LightFixtureTypeCommon", {}).get("LightFixtureMountingType")
    typos_k = str(typos).upper() if typos else None
    # ο φορέας βρίσκεται πάντα (μία φορά), όποιος κι αν είναι ο τύπος στήριξης: από αυτόν βγαίνουν eidos / foreas /
    # ektos (και τα IP / IK). Μόνο οι έλεγχοι οπής και θήκης γίνονται για RECESSED.
    f = None if k is None else _foreas(k, plakes)
    xoneuto = typos_k == "RECESSED"
    esoxi = thiki = None
    vathos = None
    sygkrouseis: list[Any] = []
    ev: list[tuple[str, str]] = []
    eidos = None if f is None else eidos_forea(f[0])
    if typos_k is None and f is not None:
        ev.append(
            (
                "TYPOS_STIRIKSIS_LEIPEI",
                "φωτιστικό κάτω από πλάκα χωρίς Pset_LightFixtureTypeCommon.LightFixtureMountingType: "
                "δεν ελέγχθηκε ως χωνευτό (να οριστεί RECESSED για έλεγχο οπής / θήκης)",
            )
        )
    if xoneuto and f is not None and k is not None:
        p, pk = f
        paxos = float(pk[1][2] - pk[0][2])
        esoxi = _esoxi(k, p, koutia)
        if esoxi is None:
            ev.append(("XWNEYTO_XWRIS_ESOXH", f"καμία οπή / εσοχή (IfcRelVoidsElement) στον φορέα {p.GlobalId}"))
        t = _thiki(k, pk, thikes)
        if t is None:
            ev.append(("XWNEYTO_XWRIS_THIKI", f"καμία θήκη σκυροδέτησης μέσα στον φορέα {p.GlobalId}"))
        else:
            thiki = t[0]
            vathos = float(t[1][1][2] - pk[0][2])
            if vathos > paxos - epikalypsi_m + ANOXI_M:
                ev.append(
                    (
                        "THIKI_DEN_XWRAEI",
                        f"θήκη {thiki.GlobalId} βάθους {vathos:.3f} m σε πλάκα {paxos:.3f} m "
                        f"(διαθέσιμο {paxos - epikalypsi_m:.3f} m με επικάλυψη {epikalypsi_m:.3f} m)",
                    )
                )
            sygkrouseis = _dokaria(t[1], dokaria, anoxi_sygkrousis_m)
            if sygkrouseis:
                ev.append(
                    (
                        "THIKI_SYGKROUSI_DOKARI",
                        f"θήκη {thiki.GlobalId} μέσα σε δοκάρι: " + ", ".join(str(d.GlobalId) for d in sygkrouseis),
                    )
                )
    asyndetes = _asyndetes(fot, thiki)
    if asyndetes:
        plithos = "1 ασύνδετη θύρα" if len(asyndetes) == 1 else f"{len(asyndetes)} ασύνδετες θύρες"
        ev.append(("THYRES_ASYNDETES", f"{plithos} (χωρίς IfcRelConnectsPorts): " + ", ".join(asyndetes)))
    ektos = eidos in ("exostis", "stegastro") or _ektos(fot)
    if ektos:
        vip = vathmos_ip(ip)
        if vip is None:
            ev.append(("IP_LEIPEI", "φωτιστικό εξωτερικού χώρου χωρίς βαθμό IP (EN 60529)"))
        elif vip[0] < ELAXISTO_IP[0] or vip[1] < ELAXISTO_IP[1]:
            ev.append(("IP_XAMHLO", f"{ip} κάτω από IP44 για εξωτερικό χώρο (EN 60529)"))
        if ik is None:
            ev.append(("IK_LEIPEI", "φωτιστικό εξωτερικού χώρου χωρίς βαθμό IK (EN 62262)"))
    if k is None:
        katastasi = "xoris_geometria"
    elif f is None:
        katastasi = "xoris_forea"
    elif typos_k is None:
        katastasi = "xoris_typo"  # κάτω από πλάκα, χωρίς LightFixtureMountingType: δεν ελέγχθηκε ως χωνευτό
    elif not xoneuto:
        katastasi = "oxi_xoneuto"  # SURFACE / SUSPENDED / …: οπή και θήκη δεν αφορούν
    elif esoxi is not None and thiki is not None:
        katastasi = "me_esoxi_kai_thiki"
    else:
        katastasi = "me_esoxi" if esoxi is not None else "xoris_esoxi"
    orofos = orofos_tou(fot)
    g = {
        "global_id": str(fot.GlobalId),
        "onoma": _onoma(fot),
        "orofos": _onoma(orofos),
        "foreas": None
        if f is None
        else {
            "global_id": str(f[0].GlobalId),
            "onoma": _onoma(f[0]),
            "eidos": eidos,
            "paxos_m": _m(f[1][1][2] - f[1][0][2]),
        },
        "esoxi": None if esoxi is None else str(esoxi.GlobalId),
        "esoxi_klasi": None if esoxi is None else esoxi.is_a(),
        "thiki": None if thiki is None else str(thiki.GlobalId),
        "vathos_thikis_m": None if vathos is None else _m(vathos),
        "dokaria": [str(d.GlobalId) for d in sygkrouseis],
        "asyndetes_thyres": asyndetes,
        "ektos": ektos,
        "ip": ip,
        "ik": ik,
        "katastasi": katastasi,
    }
    return g, ev


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def exagogi(
    ifc: Path,
    anatheorisi: str | None = None,
    epikalypsi_m: float = EPIKALYPSI_M,
    anoxi_sygkrousis_m: float = ANOXI_SYGKROUSIS_M,
) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει τη διάγνωση. Τίποτα δεν γράφεται εδώ."""
    if anoxi_sygkrousis_m < 0:
        raise ValueError(f"anoxi_sygkrousis_m < 0: {anoxi_sygkrousis_m}")
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    fotistika: list[Any] = sorted(f.by_type("IfcLightFixture"), key=lambda e: str(e.GlobalId))
    plakes_el: list[Any] = sorted(f.by_type("IfcSlab"), key=lambda e: str(e.GlobalId))
    thikes_el = sorted((e for k in _THIKES for e in f.by_type(k)), key=lambda e: str(e.GlobalId))
    dokaria_el: list[Any] = sorted(f.by_type("IfcBeam"), key=lambda e: str(e.GlobalId))
    anoigmata = [r.RelatedOpeningElement for p in plakes_el for r in getattr(p, "HasOpenings", ()) or ()]
    koutia = _koutia(f, [*fotistika, *plakes_el, *thikes_el, *anoigmata, *dokaria_el])
    plakes = [(p, koutia[p.id()]) for p in plakes_el if p.id() in koutia]
    thikes = [(t, koutia[t.id()]) for t in thikes_el if t.id() in koutia]
    dokaria = [(d, koutia[d.id()]) for d in dokaria_el if d.id() in koutia]
    anafores: list[str] = []
    if not fotistika:
        anafores.append("XWN-XWRIS: το IFC δεν έχει IfcLightFixture")
    xoris = sorted(str(op.GlobalId) for op in anoigmata if op.id() not in koutia)
    if xoris:
        anafores.append(f"XWN-OPI-XWRIS-SXHMA: {len(xoris)} οπές χωρίς γεωμετρία δεν ελέγχθηκαν")
    lista: list[dict[str, Any]] = []
    evrimata: list[dict[str, Any]] = []
    for fot in fotistika:
        g, ev = _grammi(fot, koutia.get(fot.id()), plakes, thikes, koutia, epikalypsi_m, dokaria, anoxi_sygkrousis_m)
        lista.append(g)
        evrimata.extend(
            {
                "kodikos": kod,
                "varytita": "sfalma" if kod in _SFALMATA else "proeidopoiisi",
                "global_id": g["global_id"],
                "onoma": g["onoma"],
                "orofos": g["orofos"],
                "perigrafi": perigrafi,
            }
            for kod, perigrafi in ev
        )
    lista.sort(key=lambda g: (str(g["orofos"]), str(g["onoma"]), g["global_id"]))
    evrimata.sort(key=lambda e: (KODIKOI.index(e["kodikos"]), str(e["orofos"]), str(e["onoma"]), e["global_id"]))
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "md5": _md(ifc, "md5"),
            "sha256": _md(ifc, "sha256"),
            "sxhma": str(f.schema_identifier),
            "anatheorisi": anatheorisi,
        },
        "parametroi": {
            "epikalypsi_m": epikalypsi_m,
            "pigi_epikalypsis": PIGI_EPIKALYPSIS,
            "anoxi_z_m": ANOXI_Z_M,
            "anoxi_sygkrousis_m": anoxi_sygkrousis_m,
            "elaxisto_ip": "IP{}{}".format(*ELAXISTO_IP),
        },
        "synopsi": {
            "fotistika": len(lista),
            "me_forea": sum(1 for g in lista if g["foreas"] is not None),
            "me_esoxi": sum(1 for g in lista if g["esoxi"] is not None),
            "me_thiki": sum(1 for g in lista if g["thiki"] is not None),
            "den_elegxthikan": sum(1 for g in lista if g["katastasi"] == "xoris_typo"),
            "ana_kodiko": {k: sum(1 for e in evrimata if e["kodikos"] == k) for k in KODIKOI},
        },
        "fotistika": lista,
        "evrimata": evrimata,
        "anafores": sorted(anafores),
    }
    lathi = epikyrosi(dedomena)
    if lathi:  # pragma: no cover - φύλακας: το σχήμα και ο κώδικας αλλάζουν μαζί
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:5]))
    periexomeno = (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode(
        "utf-8"
    )
    return Apotelesma(dedomena=dedomena, periexomeno=periexomeno, md=se_md(dedomena).encode("utf-8"))


def _keli(x: object) -> str:
    return ("—" if x is None or x == "" else str(x)).replace("|", "\\|").replace("\n", " ")


def den_elegxthikan(d: dict[str, Any]) -> str:
    """Η προειδοποίηση για όσα δεν ελέγχθηκαν (κοινή για MD και stdout)."""
    s = d["synopsi"]
    return (
        f"⚠ δεν ελέγχθηκε: {s['den_elegxthikan']}/{s['fotistika']} φωτιστικά κάτω από πλάκα χωρίς τύπο στήριξης "
        "(LightFixtureMountingType): δεν είναι γνωστό αν είναι χωνευτά· 0 σφάλματα δεν σημαίνει «εντάξει»"
    )


def se_md(d: dict[str, Any]) -> str:
    s = d["synopsi"]
    out = [
        "# Χωνευτά φωτιστικά: διάγνωση από το IFC (ΦΩΤ-ΧΩΝ-01)",
        "",
        *([den_elegxthikan(d), ""] if s["den_elegxthikan"] else []),
        f"Πηγή: `{d['pigi_ifc']['arxeio']}` · sha256 `{d['pigi_ifc']['sha256']}`"
        + (f" · αναθεώρηση {d['pigi_ifc']['anatheorisi']}" if d["pigi_ifc"]["anatheorisi"] else ""),
        "",
        f"Φωτιστικά {s['fotistika']} · με φορέα {s['me_forea']} · με εσοχή {s['me_esoxi']} · με θήκη {s['me_thiki']}"
        f" · επικάλυψη {d['parametroi']['epikalypsi_m']} m ({d['parametroi']['pigi_epikalypsis']})",
        "",
        "## Ευρήματα",
        "",
        "| Κωδικός | Βαρύτητα | Όροφος | Φωτιστικό | GlobalId | Περιγραφή |",
        "|---|---|---|---|---|---|",
    ]
    out += [
        f"| {e['kodikos']} | {e['varytita']} | {_keli(e['orofos'])} | {_keli(e['onoma'])} | {e['global_id']} | "
        f"{_keli(e['perigrafi'])} |"
        for e in d["evrimata"]
    ]
    out += [
        "",
        "## Φωτιστικά",
        "",
        "| Όροφος | Φωτιστικό | Φορέας | Είδος | Πάχος (m) | Εσοχή | Θήκη | Βάθος θήκης (m) | IP | IK | Κατάσταση |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for g in d["fotistika"]:
        fo = g["foreas"] or {}
        out.append(
            "| "
            + " | ".join(
                _keli(x)
                for x in (
                    g["orofos"],
                    g["onoma"],
                    fo.get("onoma") or fo.get("global_id"),
                    fo.get("eidos"),
                    fo.get("paxos_m"),
                    g["esoxi"],
                    g["thiki"],
                    g["vathos_thikis_m"],
                    g["ip"],
                    g["ik"],
                    g["katastasi"],
                )
            )
            + " |"
        )
    out += [""] + [f"- {x}" for x in d["anafores"]]
    return "\n".join(out) + "\n"


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, Markdown και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(a.periexomeno)
    md = fakelos / ARXEIO_MD
    md.write_bytes(a.md)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [p, md, athroisma]
