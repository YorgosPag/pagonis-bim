"""ΚΑΓ-01 (#110): στατικός έλεγχος κάγκελων από το IFC → JSON + Markdown. Μόνο ανάγνωση.

Προκαταρκτικός έλεγχος· δεν αντικαθιστά τη στατική μελέτη του αρμόδιου μηχανικού.

Φορτίο: οριζόντιο γραμμικό φορτίο στην κουπαστή q_k = max(0,74 kN/μ, Πίνακας 6.12 της κατηγορίας χρήσης):
Κτιριοδομικός άρθρο 13 §5 (ΦΕΚ 3985/Β/22-6-2023, 75 kp/μ) και EN 1991-1-1 §6.4, Πίνακας 6.12 (ελληνικές τιμές,
ΦΕΚ 2692/Β/2008). Κατηγορία από ``PGH_Κάγκελο.ΚατηγορίαΧρήσης`` ή από την παράμετρο (προεπιλογή A, κατοικία).
Συντελεστής γQ = 1,5 (EN 1990). Ο ορθοστάτης είναι πρόβολος από τη βάση του, με μοχλοβραχίονα το πραγματικό ύψος
της κουπαστής από τη στάθμη στήριξης (συντηρητικά ως προς το όριο 1,10 μ του Κτιριοδομικού).

Μονάδες: τα μήκη του ``PGH_Κάγκελο`` γράφονται ως ``IfcLengthMeasure`` / ``IfcPositiveLengthMeasure``, οι δυνάμεις
ως ``IfcForceMeasure``, οι ροπές ανά μέτρο ως ``IfcLinearMomentMeasure``· ``IfcReal`` ή τιμή εκτός λογικών ορίων
(a, H, e) δίνει ``STAT-MONADA`` και «δεν ελέγχθηκε».

Ανά ``IfcRailing`` διαβάζονται (το στοιχείο υπερισχύει του τύπου ``IfcRailingType``):

* ``Pset_RailingCommon.Height`` = μοχλοβραχίονας του φορτίου (ή ``PGH_Κάγκελο.ΜοχλοβραχίοναςΦορτίου`` όταν η βάση
  είναι χαμηλότερα, π.χ. στήριξη στο πλάι της πλάκας)·
* ``PGH_Κάγκελο.ΤρόποςΣτήριξης``: PLAI (πλάι πλάκας) · PANW (από πάνω, πλάκα στήριξης) · TOIXIO (πάνω σε
  τοιχίο / στηθαίο) · GYALI_U (γυαλί σε προφίλ U) · PAKTOSI (πάκτωση σε φωλιά σκυροδέματος)·
* ``PGH_Κάγκελο.ΑπόστασηΟρθοστατών`` (ή ``ΑπόστασηΑγκυρίων`` στο GYALI_U) = πλάτος επιρροής a·
* ``PGH_Κάγκελο.ΜοχλοβραχίοναςΑγκυρίων`` e (απόσταση σειρών αγκυρίων, ή αγκυρίου–ακμής στο GYALI_U)·
* ``PGH_Κάγκελο.ΑντοχήΕφελκυσμούΑγκυρίου`` / ``ΑντοχήΔιάτμησηςΑγκυρίου`` (N_Rd, V_Rd σχεδιασμού από ETA)·
* ``PGH_Κάγκελο.ΡοπήΑντοχήςΠροφίλ`` (GYALI_U: ροπή αντοχής σχεδιασμού του προφίλ ανά μέτρο)·
* ``PGH_Κάγκελο.Θερμοδιακοπή`` (μόνο αναφορά· ο έλεγχος ETICS ανήκει στο #90).

Ορθοστάτες: μέρη ``IfcMember.POST`` (``IfcRelAggregates``, σε οποιοδήποτε βάθος). Διατομή από την
``IfcExtrudedAreaSolid`` του σώματος (ορθογωνική / κοίλη ορθογωνική / κυκλική / κοίλη κυκλική)· W_el = η μικρότερη
από τους δύο άξονες (ο προσανατολισμός δεν ελέγχεται, άρα συντηρητικά). Ποιότητα χάλυβα από
``Pset_MaterialSteel.YieldStress`` ή από το όνομα του υλικού (S235 / S275 / S355 …)· αλλιώς σφάλμα ``STAT-YLIKO``
και «δεν ελέγχθηκε» (π.χ. αλουμίνιο: δεν υποτίθεται χάλυβας).
Αγκύρια: ``IfcMechanicalFastener.ANCHORBOLT`` μέσα στο κάγκελο ή στους ορθοστάτες του.

Έλεγχοι (λόγος εκμετάλλευσης η = δράση / αντοχή, «ναι» όταν όλα η ≤ 1, περιθώριο = 1 − max η):

* ορθοστάτης: M_Ed = γQ·q·a·H ≤ M_Rd = W_el·fy/γM0 (ελαστικά, γM0 = 1,0)·
* αγκύρια (εκτός PAKTOSI): n = τα λιγότερα ανά ορθοστάτη, σε εφελκυσμό n_t = max(1, n // 2) (μία σειρά στο
  GYALI_U)· N_Ed = M_Ed / (e·n_t) (+ γQ·q·a / n στο PLAI, όπου το φορτίο τραβά αξονικά), V_Ed = γQ·q·a / n·
  αλληλεπίδραση (N/N_Rd)^1,5 + (V/V_Rd)^1,5 ≤ 1 (EN 1992-4 §7.2.3)·
* GYALI_U: προφίλ M_Ed = γQ·q·H ανά μέτρο ≤ ΡοπήΑντοχήςΠροφίλ· το γυαλί δεν ελέγχεται εδώ (EN 16612)·
* PAKTOSI: χωρίς αγκύρια· η πάκτωση ελέγχεται από τη στατική μελέτη (προειδοποίηση).

Ό,τι λείπει από το IFC δεν μαντεύεται: το κάγκελο μένει «δεν ελέγχθηκε» και το εύρημα λέει τι να μπει στο IFC.
Ίδιο IFC ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun
from jsonschema import Draft202012Validator

from ..dedomena3d.stathmes import orofos_tou

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.kagkela.statiki 1.0"
ARXEIO = "kagkela_statiki.json"
SXHMA = "kagkela_statiki.schema.json"
_APAGOREYMENOS_FAKELOS = "public"

PSET = "PGH_Κάγκελο"
FORTIO_KTIRIODOMIKOS_KN_M = 0.74  # Κτιριοδομικός άρθρο 13 §5: 75 kp/μ
# EN 1991-1-1 Πίνακας 6.12, ελληνικές τιμές (ΦΕΚ 2692/Β/2008)· E: ελάχιστο· F, G: Παράρτημα B (εκτός)
PINAKAS_6_12: dict[str, float] = {
    "A": 0.5,
    "B": 0.5,
    "C1": 0.5,
    "C2": 1.0,
    "C3": 1.0,
    "C4": 1.0,
    "D": 1.0,
    "C5": 3.0,
    "E": 2.0,
}
KATIGORIA_PROEPILOGI = "A"
PIGI_FORTIOU = (
    "q_k = max(Κτιριοδομικός άρθρο 13 §5, ΥΠΕΝ/ΔΑΟΚΑ/66006/2360/2023, ΦΕΚ 3985/Β/22-6-2023: 75 kp/μ ≈ 0,74 kN/μ · "
    "EN 1991-1-1 §6.4 Πίνακας 6.12 ανά κατηγορία χρήσης, ελληνικές τιμές ΦΕΚ 2692/Β/2008)"
)
SIMEIOSEIS = (
    "Ο έλεγχος είναι προκαταρκτικός· δεν αντικαθιστά τη στατική μελέτη του αρμόδιου μηχανικού.",
    "PANW: το ύψος μετριέται από το τελικό δάπεδο· ο μοχλοβραχίονας ως τη στήριξη υποεκτιμάται κατά 5–7 %.",
    "Οι ακτίνες των γωνιών της κοίλης διατομής αγνοούνται: η ροπή αδράνειας υπερεκτιμάται κατά 2–5 %.",
    "Δεν ελέγχονται η τάξη διατομής και το βέλος.",
    "Δεν λαμβάνεται υπόψη η μόχλευση (prying) της πλάκας βάσης στα αγκύρια.",
    "PLAI: το V_Ed = γQ·q·a / n κρατιέται συντηρητικά, αντί για το ίδιο βάρος που δεν μοντελοποιείται.",
)
GAMMA_Q = 1.5
GAMMA_M0 = 1.0
ORIA_ORTHOSTATES_M = (0.3, 3.0)
ORIA_AGKYRIA_GYALI_M = (0.05, 1.0)
ORIA_YPSOUS_M = (0.5, 1.6)
ORIA_E_M = (0.02, 0.5)
_DEKTOI_TYPOI: dict[str, tuple[str, ...]] = {
    "mikos": ("IfcLengthMeasure", "IfcPositiveLengthMeasure"),
    "dynami": ("IfcForceMeasure",),
    "ropi": ("IfcLinearMomentMeasure",),
}
TROPOI = ("PLAI", "PANW", "TOIXIO", "GYALI_U", "PAKTOSI")
_ME_AGKYRIA = ("PLAI", "PANW", "TOIXIO", "GYALI_U")
_POIOTITA = re.compile(r"\bS\s?(235|275|355|420|460)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


@dataclass(frozen=True)
class _Monades:
    mikos: float  # → m
    dynami: float  # → N
    piesi: float  # → Pa
    ropi_ana_m: float  # → N·m/m (N)


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


def _se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode("utf-8")


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _str(x: float | None, psifia: int = 3) -> float | None:
    return None if x is None else round(float(x), psifia) + 0.0


def _arithmos(x: Any) -> float | None:
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    return float(x) if math.isfinite(float(x)) else None


# ---------------------------------------------------------------- IFC


def _meri(el: Any) -> list[Any]:
    """Όλα τα μέρη (IfcRelAggregates) σε οποιοδήποτε βάθος, σε σταθερή σειρά."""
    ap: list[Any] = []
    oura = [el]
    while oura:
        e = oura.pop(0)
        paidia = sorted(
            (m for rel in getattr(e, "IsDecomposedBy", ()) or () for m in rel.RelatedObjects),
            key=lambda m: str(m.GlobalId),
        )
        ap.extend(paidia)
        oura.extend(paidia)
    return ap


def _profil(el: Any) -> Any | None:
    """Η διατομή της πρώτης IfcExtrudedAreaSolid του σώματος (και μέσα από IfcMappedItem)."""
    rep = getattr(el, "Representation", None)
    if rep is None:
        return None
    antikeimena = [i for r in rep.Representations for i in r.Items]
    while antikeimena:
        i = antikeimena.pop(0)
        if i.is_a("IfcExtrudedAreaSolid"):
            return i.SweptArea
        if i.is_a("IfcMappedItem"):
            antikeimena.extend(i.MappingSource.MappedRepresentation.Items)
        elif i.is_a("IfcBooleanResult"):
            antikeimena.append(i.FirstOperand)
    return None


def ropi_antistasis(profil: Any, kl_m: float) -> tuple[float, str] | None:
    """Ελαστική ροπή αντίστασης W_el (m³, η μικρότερη από τους δύο άξονες) και περιγραφή της διατομής."""
    if profil is None:
        return None
    if profil.is_a("IfcRectangleHollowProfileDef"):
        b, h, t = (float(x) * kl_m for x in (profil.XDim, profil.YDim, profil.WallThickness))
        if not 0 < 2 * t < min(b, h):
            return None
        ix = (b * h**3 - (b - 2 * t) * (h - 2 * t) ** 3) / 12
        iy = (h * b**3 - (h - 2 * t) * (b - 2 * t) ** 3) / 12
        return min(ix / (h / 2), iy / (b / 2)), f"κοίλη ορθογωνική {b * 1000:.0f}×{h * 1000:.0f}×{t * 1000:.1f}"
    if profil.is_a("IfcRectangleProfileDef"):
        b, h = float(profil.XDim) * kl_m, float(profil.YDim) * kl_m
        return min(b * h**2, h * b**2) / 6, f"ορθογωνική {b * 1000:.0f}×{h * 1000:.0f}"
    if profil.is_a("IfcCircleHollowProfileDef"):
        r, t = float(profil.Radius) * kl_m, float(profil.WallThickness) * kl_m
        if not 0 < t < r:
            return None
        return math.pi * (r**4 - (r - t) ** 4) / (4 * r), f"σωλήνας Ø{2 * r * 1000:.1f}×{t * 1000:.1f}"
    if profil.is_a("IfcCircleProfileDef"):
        r = float(profil.Radius) * kl_m
        return math.pi * r**3 / 4, f"συμπαγής Ø{2 * r * 1000:.1f}"
    return None


def _yliko(el: Any, m: _Monades) -> tuple[float | None, str | None]:
    """(fy σε MPa ή None, όνομα υλικού) από Pset_MaterialSteel.YieldStress ή από το όνομα του υλικού."""
    for yl in uel.get_materials(el):
        onoma = getattr(yl, "Name", None)
        fy = _arithmos(uel.get_psets(yl).get("Pset_MaterialSteel", {}).get("YieldStress"))
        if fy is not None and fy > 0:
            return fy * m.piesi / 1e6, onoma
        vrethike = _POIOTITA.search(str(onoma or ""))
        if vrethike:
            return float(vrethike.group(1)), onoma
    return None, None


def _idiotites(el: Any, onoma_pset: str) -> dict[str, Any]:
    """{όνομα: NominalValue} από το pset του τύπου και μετά του στοιχείου (το στοιχείο υπερισχύει)."""
    psets: list[Any] = []
    typos = uel.get_type(el)
    if typos is not None:
        psets.extend(ps for ps in (typos.HasPropertySets or ()) if ps.is_a("IfcPropertySet"))
    for rel in getattr(el, "IsDefinedBy", ()) or ():
        if rel.is_a("IfcRelDefinesByProperties") and rel.RelatingPropertyDefinition.is_a("IfcPropertySet"):
            psets.append(rel.RelatingPropertyDefinition)
    timi: dict[str, Any] = {}
    for ps in psets:
        if ps.Name != onoma_pset:
            continue
        for idiotita in ps.HasProperties or ():
            if idiotita.is_a("IfcPropertySingleValue") and idiotita.NominalValue is not None:
                timi[idiotita.Name] = idiotita.NominalValue
    return timi


def _evrima(evrimata: list[dict[str, str]], kodikos: str, varytita: str, keimeno: str) -> None:
    evrimata.append({"kodikos": kodikos, "varytita": varytita, "keimeno": keimeno})


def _eleg(onoma: str, drasi: float, antoxi: float, monada: str) -> dict[str, Any]:
    return {
        "elegxos": onoma,
        "drasi": _str(drasi),
        "antoxi": _str(antoxi),
        "monada": monada,
        "logos": _str(drasi / antoxi),
    }


def fortio(katigoria: str) -> tuple[float, str]:
    """(q_k kN/μ, ποια πηγή κυβερνά) = max(Κτιριοδομικός 0,74 · EN 1991-1-1 Πίνακας 6.12 της κατηγορίας)."""
    q_pinaka = PINAKAS_6_12[katigoria]
    if q_pinaka > FORTIO_KTIRIODOMIKOS_KN_M:
        return q_pinaka, f"EN 1991-1-1 Πίνακας 6.12, κατηγορία {katigoria} (ΦΕΚ 2692/Β/2008)"
    return FORTIO_KTIRIODOMIKOS_KN_M, "Κτιριοδομικός άρθρο 13 §5 (ΦΕΚ 3985/Β/22-6-2023)"


def _kagkelo(r: Any, katigoria_proepilogi: str, m: _Monades) -> dict[str, Any]:
    evrimata: list[dict[str, str]] = []
    psets = uel.get_psets(r)  # και του τύπου· το στοιχείο υπερισχύει
    pgh = psets.get(PSET, {})
    pgh_typoi = _idiotites(r, PSET)
    koina_typoi = _idiotites(r, "Pset_RailingCommon")
    typos = uel.get_type(r)
    orofos = orofos_tou(r)
    meri = _meri(r)
    orthostates = [e for e in meri if e.is_a("IfcMember") and uel.get_predefined_type(e) == "POST"]
    agkyria = [e for e in meri if e.is_a("IfcMechanicalFastener") and uel.get_predefined_type(e) == "ANCHORBOLT"]
    lathos_monadas: set[str] = set()

    def metro(onoma: str, eidos: str, oria: tuple[float, float] | None = None, pigi: str = PSET) -> float | None:
        """Τιμή με μονάδα (μήκος → m, δύναμη → kN, ροπή ανά μέτρο → kNm/m). IfcReal κ.λπ. → STAT-MONADA."""
        nominal = (koina_typoi if pigi == "Pset_RailingCommon" else pgh_typoi).get(onoma)
        if nominal is None:
            return None
        dektoi = _DEKTOI_TYPOI[eidos]
        if nominal.is_a() not in dektoi:
            lathos_monadas.add(onoma)
            _evrima(
                evrimata,
                "STAT-MONADA",
                "sfalma",
                f"{pigi}.{onoma}: {nominal.is_a()} χωρίς μονάδα· γράψε το ως {' / '.join(dektoi)}",
            )
            return None
        x = _arithmos(nominal.wrappedValue)
        if x is None or x <= 0:
            return None
        klimaka = {"mikos": m.mikos, "dynami": m.dynami / 1000, "ropi": m.ropi_ana_m / 1000}[eidos]
        x *= klimaka
        if oria is not None and not oria[0] <= x <= oria[1]:
            lathos_monadas.add(onoma)
            _evrima(
                evrimata,
                "STAT-MONADA",
                "sfalma",
                f"{pigi}.{onoma} = {x:.4g} m, εκτός λογικών ορίων {oria[0]:g}–{oria[1]:g} m: έλεγξε τις μονάδες",
            )
            return None
        return x

    def leipei(onoma: str, kodikos: str, keimeno: str) -> None:
        if onoma not in lathos_monadas:  # το STAT-MONADA το έχει ήδη πει
            _evrima(evrimata, kodikos, "sfalma", keimeno)

    tropos = pgh.get("ΤρόποςΣτήριξης")
    tropos = str(tropos).strip().upper() if tropos is not None else None
    katigoria_ifc = pgh.get("ΚατηγορίαΧρήσης")
    katigoria = str(katigoria_ifc).strip().upper() if katigoria_ifc is not None else katigoria_proepilogi
    thermodiakopi = pgh.get("Θερμοδιακοπή")
    g: dict[str, Any] = {
        "global_id": r.GlobalId,
        "onoma": r.Name,
        "orofos": None if orofos is None else (orofos.Name or orofos.GlobalId),
        "typos": None if typos is None else (typos.Name or typos.GlobalId),
        "tropos_stirixis": tropos,
        "thermodiakopi": thermodiakopi if isinstance(thermodiakopi, bool) else None,
        "katigoria": katigoria,
        "fortio_kn_m": None,
        "fortio_kyvernai": None,
        "moxlos_fortiou_m": None,
        "platos_epirrois_m": None,
        "orthostates": len(orthostates),
        "agkyria": len(agkyria),
        "diatomi": None,
        "fy_mpa": None,
        "m_ed_knm": None,
        "elegxoi": [],
        "max_logos": None,
        "perithorio": None,
        "apotelesma": "den_elegxthike",
        "evrimata": evrimata,
    }

    def telos() -> dict[str, Any]:
        evrimata.sort(key=lambda x: (x["kodikos"], x["keimeno"]))
        return g

    if uel.get_predefined_type(r) == "HANDRAIL":  # και από τον τύπο
        _evrima(evrimata, "STAT-KOUPASTI", "proeidopoiisi", "κουπαστή σκάλας (HANDRAIL): εκτός ελέγχου κάγκελου")
        return telos()
    if katigoria not in PINAKAS_6_12:
        _evrima(
            evrimata,
            "STAT-KATIGORIA",
            "sfalma",
            f"άγνωστη {PSET}.ΚατηγορίαΧρήσης ({katigoria}): μία από {', '.join(PINAKAS_6_12)} "
            "(F, G: EN 1991-1-1 Παράρτημα B, στατική μελέτη)",
        )
        return telos()
    q_k, kyvernai = fortio(katigoria)
    g["fortio_kn_m"] = _str(q_k)
    g["fortio_kyvernai"] = kyvernai
    if tropos not in TROPOI:
        _evrima(
            evrimata,
            "STAT-TROPOS",
            "sfalma",
            f"λείπει ή είναι άγνωστο το {PSET}.ΤρόποςΣτήριξης ({tropos}): "
            f"ένα από {', '.join(TROPOI)} στο IfcRailingType",
        )
        return telos()
    moxlos_plai = metro("ΜοχλοβραχίοναςΦορτίου", "mikos", ORIA_YPSOUS_M)
    moxlos = moxlos_plai or metro("Height", "mikos", ORIA_YPSOUS_M, pigi="Pset_RailingCommon")
    g["moxlos_fortiou_m"] = _str(moxlos)
    if moxlos is None:
        if not lathos_monadas & {"Height", "ΜοχλοβραχίοναςΦορτίου"}:
            _evrima(
                evrimata, "STAT-YPSOS", "sfalma", "λείπει το Pset_RailingCommon.Height (μοχλοβραχίονας του φορτίου)"
            )
        return telos()
    if tropos == "PLAI" and moxlos_plai is None:
        _evrima(
            evrimata,
            "STAT-MOXLOS-PLAI",
            "proeidopoiisi",
            f"στήριξη στο πλάι: ο μοχλοβραχίονας είναι το ύψος από το δάπεδο· δώσε {PSET}.ΜοχλοβραχίοναςΦορτίου "
            "ως την κάτω στήριξη",
        )
    gyali = tropos == "GYALI_U"
    onoma_a = "ΑπόστασηΑγκυρίων" if gyali else "ΑπόστασηΟρθοστατών"
    a = metro(onoma_a, "mikos", ORIA_AGKYRIA_GYALI_M if gyali else ORIA_ORTHOSTATES_M)
    if a is None:
        leipei(onoma_a, "STAT-APOSTASI", f"λείπει το {PSET}.{onoma_a} (πλάτος επιρροής)")
        return telos()
    g["platos_epirrois_m"] = _str(a)
    q = GAMMA_Q * q_k  # kN/m σχεδιασμού
    m_ed = q * a * moxlos  # kNm ανά ορθοστάτη / σταθμό αγκυρίων
    g["m_ed_knm"] = _str(m_ed)
    elegxoi: list[dict[str, Any]] = []
    ellipeis = False
    if gyali:
        _evrima(evrimata, "STAT-GYALI", "proeidopoiisi", "το γυαλί δεν ελέγχεται εδώ (EN 16612 / στατική μελέτη)")
        m_rd_profil = metro("ΡοπήΑντοχήςΠροφίλ", "ropi")
        if m_rd_profil is None:
            leipei(
                "ΡοπήΑντοχήςΠροφίλ",
                "STAT-PROFIL",
                f"λείπει το {PSET}.ΡοπήΑντοχήςΠροφίλ (ανά μέτρο, από τον κατασκευαστή)",
            )
            ellipeis = True
        else:
            elegxoi.append(_eleg("profil", q * moxlos, m_rd_profil, "kNm/m"))
    else:
        if not orthostates:
            _evrima(evrimata, "STAT-ORTHOSTATES", "sfalma", "χωρίς ορθοστάτες IfcMember.POST: δεν ελέγχεται η κάμψη")
            ellipeis = True
        else:
            diatomes = [(ropi_antistasis(_profil(p), m.mikos), p) for p in orthostates]
            xoris = sorted(str(p.Name or p.GlobalId) for w, p in diatomes if w is None)
            if xoris:
                _evrima(
                    evrimata,
                    "STAT-DIATOMI",
                    "sfalma",
                    "ορθοστάτες χωρίς διατομή IfcExtrudedAreaSolid (ορθογωνική / κοίλη / κυκλική): " + ", ".join(xoris),
                )
                ellipeis = True
            else:
                (w_el, perigrafi), asthenis = min(((w, p) for w, p in diatomes if w is not None), key=lambda x: x[0][0])
                fy, yliko = _yliko(asthenis, m)
                if fy is None:
                    fy, yliko = _yliko(r, m)
                g["diatomi"] = f"{perigrafi} (W_el {w_el * 1e6:.2f} cm³)" + (f" · {yliko}" if yliko else "")
                if fy is None:
                    _evrima(
                        evrimata,
                        "STAT-YLIKO",
                        "sfalma",
                        "χωρίς ποιότητα υλικού στον ορθοστάτη (π.χ. αλουμίνιο ή χάλυβας χωρίς ποιότητα): βάλε "
                        "Pset_MaterialSteel.YieldStress ή όνομα υλικού S235 / S275 / S355",
                    )
                    ellipeis = True
                else:
                    g["fy_mpa"] = _str(fy, 1)
                    elegxoi.append(_eleg("orthostatis_kampsi", m_ed, w_el * fy * 1e3 / GAMMA_M0, "kNm"))
    if tropos == "PAKTOSI":
        _evrima(
            evrimata,
            "STAT-PAKTOSI",
            "proeidopoiisi",
            "πάκτωση σε φωλιά: χωρίς αγκύρια· η πάκτωση και το σκυρόδεμα ελέγχονται από τη στατική μελέτη",
        )
    elif tropos in _ME_AGKYRIA and (gyali or orthostates):
        e = metro("ΜοχλοβραχίοναςΑγκυρίων", "mikos", ORIA_E_M)
        n_rd, v_rd = metro("ΑντοχήΕφελκυσμούΑγκυρίου", "dynami"), metro("ΑντοχήΔιάτμησηςΑγκυρίου", "dynami")
        if not agkyria:
            _evrima(
                evrimata,
                "STAT-AGKYRIA",
                "sfalma",
                "χωρίς αγκύρια IfcMechanicalFastener.ANCHORBOLT στο κάγκελο ή στους ορθοστάτες του",
            )
            ellipeis = True
        elif e is None or n_rd is None or v_rd is None:
            leipoun = [
                o
                for o, x in (
                    ("ΜοχλοβραχίοναςΑγκυρίων", e),
                    ("ΑντοχήΕφελκυσμούΑγκυρίου", n_rd),
                    ("ΑντοχήΔιάτμησηςΑγκυρίου", v_rd),
                )
                if x is None and o not in lathos_monadas
            ]
            if leipoun:
                _evrima(evrimata, "STAT-AGKYRIA-DEDOMENA", "sfalma", f"λείπουν από το {PSET}: " + ", ".join(leipoun))
            ellipeis = True
        else:
            n = 1 if gyali else _agkyria_ana_orthostati(orthostates, agkyria, evrimata)
            if n < 1:
                _evrima(
                    evrimata,
                    "STAT-AGKYRIA-PLITHOS",
                    "sfalma",
                    f"{len(agkyria)} αγκύρια για {len(orthostates)} ορθοστάτες: ορθοστάτης χωρίς αγκύριο",
                )
                ellipeis = True
            else:
                n_t = 1 if gyali else max(1, n // 2)
                n_ed = m_ed / (e * n_t)
                v_ed = q * a / n
                if tropos == "PLAI":  # το οριζόντιο φορτίο τραβά τα αγκύρια αξονικά από την παρειά της πλάκας
                    n_ed += q * a / n
                elegxoi.append(_eleg("agkyrio_efelkysmos", n_ed, n_rd, "kN"))
                elegxoi.append(_eleg("agkyrio_diatmisi", v_ed, v_rd, "kN"))
                alliles = (n_ed / n_rd) ** 1.5 + (v_ed / v_rd) ** 1.5
                elegxoi.append(_eleg("agkyrio_allilepidrasi", alliles, 1.0, "-"))
    if lathos_monadas:
        ellipeis = True
    g["elegxoi"] = elegxoi
    if elegxoi:
        max_logos = max(float(x["logos"]) for x in elegxoi)
        g["max_logos"] = _str(max_logos)
        g["perithorio"] = None if ellipeis else _str(1 - max_logos)
        if max_logos > 1 + 1e-9:
            xeiroteros = max(elegxoi, key=lambda x: float(x["logos"]))
            _evrima(
                evrimata,
                "STAT-ANEPARKES",
                "sfalma",
                f"{xeiroteros['elegxos']}: η = {xeiroteros['logos']:.2f} > 1 "
                f"({xeiroteros['drasi']} > {xeiroteros['antoxi']} {xeiroteros['monada']})",
            )
    if elegxoi and not ellipeis:
        g["apotelesma"] = "nai" if g["max_logos"] <= 1 else "oxi"
    elif elegxoi and g["max_logos"] > 1:
        g["apotelesma"] = "oxi"
    return telos()


def _agkyria_ana_orthostati(orthostates: list[Any], agkyria: list[Any], evrimata: list[dict[str, str]]) -> int:
    """Τα λιγότερα αγκύρια ανά ορθοστάτη (το V_Ed / N_Ed του πιο φορτωμένου, όχι ο μέσος όρος)."""
    ana = [sum(1 for x in _meri(p) if x in agkyria) for p in orthostates]
    ektos = len(agkyria) - sum(ana)
    if ektos:
        _evrima(
            evrimata,
            "STAT-AGKYRIA-ANISA",
            "proeidopoiisi",
            f"{ektos} αγκύρια δεν ανήκουν σε ορθοστάτη: υποτέθηκε ομοιόμορφη κατανομή "
            f"({len(agkyria)} // {len(orthostates)})· βάλ' τα ως μέρη (IfcRelAggregates) του ορθοστάτη τους",
        )
        return len(agkyria) // len(orthostates)
    if len(set(ana)) > 1:
        _evrima(
            evrimata,
            "STAT-AGKYRIA-ANISA",
            "proeidopoiisi",
            f"άνισα αγκύρια ανά ορθοστάτη ({min(ana)}–{max(ana)}): ο έλεγχος με τα λιγότερα ({min(ana)})",
        )
    return min(ana)


def elegxos(ifc: Path, katigoria: str = KATIGORIA_PROEPILOGI, anatheorisi: str | None = None) -> Apotelesma:
    """Διαβάζει το IFC και ελέγχει στατικά κάθε IfcRailing. Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    katigoria = katigoria.strip().upper()
    if katigoria not in PINAKAS_6_12:
        raise ValueError(f"άγνωστη κατηγορία χρήσης {katigoria}: μία από {', '.join(PINAKAS_6_12)}")
    f = ifcopenshell.open(str(ifc))
    monades = _Monades(
        mikos=float(uun.calculate_unit_scale(f, "LENGTHUNIT")),
        dynami=float(uun.calculate_unit_scale(f, "FORCEUNIT")),
        piesi=float(uun.calculate_unit_scale(f, "PRESSUREUNIT")),
        ropi_ana_m=float(uun.calculate_unit_scale(f, "LINEARMOMENTUNIT")),
    )
    kagkela = sorted(f.by_type("IfcRailing"), key=lambda e: str(e.GlobalId))
    anafores = [] if kagkela else ["STAT-XORIS: το IFC δεν έχει IfcRailing"]
    lista = [_kagkelo(r, katigoria, monades) for r in kagkela]
    lista.sort(key=lambda g: (str(g["orofos"]), str(g["onoma"]), g["global_id"]))
    synopsi = {
        "kagkela": len(lista),
        "nai": sum(1 for g in lista if g["apotelesma"] == "nai"),
        "oxi": sum(1 for g in lista if g["apotelesma"] == "oxi"),
        "den_elegxthikan": sum(1 for g in lista if g["apotelesma"] == "den_elegxthike"),
        "sfalmata": sum(1 for g in lista for e in g["evrimata"] if e["varytita"] == "sfalma"),
        "proeidopoiiseis": sum(1 for g in lista for e in g["evrimata"] if e["varytita"] == "proeidopoiisi"),
    }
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
        "paradoxes": {
            "katigoria_proepilogi": katigoria,
            "fortio_ktiriodomikos_kn_m": FORTIO_KTIRIODOMIKOS_KN_M,
            "pinakas_6_12_kn_m": dict(PINAKAS_6_12),
            "gamma_q": GAMMA_Q,
            "gamma_m0": GAMMA_M0,
            "pigi_fortiou": PIGI_FORTIOU,
            "simeioseis": list(SIMEIOSEIS),
        },
        "synopsi": synopsi,
        "kagkela": lista,
        "anafores": anafores,
    }
    lathi = epikyrosi(dedomena)
    if lathi:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:5]))
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena))


def _k(x: Any) -> str:
    return "—" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))


def _ekfr(s: Any) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


_APOTELESMA_MD = {"nai": "✓ ναι", "oxi": "✗ όχι", "den_elegxthike": "— δεν ελέγχθηκε"}


def md_bytes(a: Apotelesma) -> bytes:
    """Πίνακας ανά κάγκελο: τρόπος στήριξης, M_Ed, λόγοι, ναι/όχι με περιθώριο, ευρήματα."""
    d = a.dedomena
    s, p = d["synopsi"], d["paradoxes"]
    out = [
        "# Στατικός έλεγχος κάγκελων από το IFC (ΚΑΓ-01)",
        "",
        f"Πηγή: `{d['pigi_ifc']['arxeio']}` · sha256 `{d['pigi_ifc']['sha256']}`"
        + (f" · αναθεώρηση {d['pigi_ifc']['anatheorisi']}" if d["pigi_ifc"]["anatheorisi"] else ""),
        "",
        f"Φορτίο κουπαστής {p['pigi_fortiou']} · κατηγορία χρήσης (προεπιλογή) {p['katigoria_proepilogi']} · "
        f"γQ = {p['gamma_q']} · γM0 = {p['gamma_m0']}",
        "",
        f"Κάγκελα {s['kagkela']} · ναι {s['nai']} · όχι {s['oxi']} · δεν ελέγχθηκαν {s['den_elegxthikan']} · "
        f"σφάλματα {s['sfalmata']} · προειδοποιήσεις {s['proeidopoiiseis']}",
        "",
        "| Όνομα | Όροφος | Στήριξη | Κατ. | q_k (kN/μ) | H | a | M_Ed (kNm) | Λόγοι η | Αποτέλεσμα | Περιθώριο | "
        "Ευρήματα |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for g in d["kagkela"]:
        logoi = "<br>".join(f"{x['elegxos']} {x['logos']:.2f}" for x in g["elegxoi"]) or "—"
        perithorio = "—" if g["perithorio"] is None else f"{g['perithorio'] * 100:.0f} %"
        ev = "<br>".join(
            f"{'✗' if e['varytita'] == 'sfalma' else '⚠'} {e['kodikos']}: {_ekfr(e['keimeno'])}" for e in g["evrimata"]
        )
        out.append(
            f"| {_ekfr(g['onoma'] or g['global_id'])} | {_ekfr(g['orofos'] or '—')} | {g['tropos_stirixis'] or '—'} | "
            f"{_ekfr(g['katigoria'] or '—')} | {_k(g['fortio_kn_m'])} | {_k(g['moxlos_fortiou_m'])} | "
            f"{_k(g['platos_epirrois_m'])} | {_k(g['m_ed_knm'])} | {logoi} | "
            f"{_APOTELESMA_MD[g['apotelesma']]} | {perithorio} | {ev or '✓'} |"
        )
    for anafora in d["anafores"]:
        out.append(f"\n{anafora}")
    out.extend(["", "Σημειώσεις:", "", *(f"- {x}" for x in p["simeioseis"])])
    return ("\n".join(out) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, Markdown και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena = []
    for onoma, periexomeno in ((ARXEIO, a.periexomeno), ("kagkela_statiki.md", md_bytes(a))):
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        grammena.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [*grammena, athroisma]
