"""ΕΜΒ-01: πίνακας εμβαδών ανά χώρο και ακίνητο, από το IFC, όπου κάθε τιμή έχει ετικέτα ορισμού.

Κλειστή λίστα ορισμών (ένα πεδίο `orismos` σε κάθε τιμή):
  nok_domisi            οι ελέγχοι ΝΟΚ έχουν ήδη δική τους πηγή· εδώ δεν ξαναϋπολογίζεται (τιμή null + αναφορά)
  emporiko_k083         περίγραμμα τελειωμένου κελύφους (Κ-083)· ανά όροφο στο `ana_orofo` (ΕΜΒ-02α, `emporiko.py`)·
                        ανά χώρο / ακίνητο null + αναφορά μέχρι τη μοιρασιά ανά ακίνητο (ΕΜΒ-02β)
  katharo_xorou_din277  NRF: καθαρό εμβαδό δαπέδου χώρου· `Qto_SpaceBaseQuantities.NetFloorArea` του IfcSpace, αλλιώς
                        από την κάτω όψη της γεωμετρίας του IfcSpace

Το DIN 277 είναι ΕΣΩΤΕΡΙΚΗ μέθοδος μέτρησης του γραφείου· δεν αντικαθιστά τον ΝΟΚ.
Ακίνητο χώρου = το `IfcZone` ιδιοκτησίας: `ObjectType` ή `LongName` = `AKINITO_TYPOS` (όπως τα Area Schemes του Revit)·
οι άλλες ζώνες (πυροδιαμέρισμα, HVAC, θερμική) αγνοούνται. Δύο ή περισσότερες ζώνες ιδιοκτησίας ⇒ η πρώτη αλφαβητικά
και αναφορά `EMVADA-AKINITO-DIPLO`· ζώνες χωρίς καμία σημασμένη ⇒ `EMVADA-AKINITO-XORIS-SIMANSI`.
Ίδιο IFC ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης).
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun
import numpy as np
from jsonschema import Draft202012Validator

from ..xoroi_domation import xoroi_akiniton
from .emporiko import ana_orofo

EKDOSI_SXHMATOS = 2
EKDOSI_ORISMON = "1.1.0"
PROSARMOGEAS = "pagonis_bim.emvada 1.2"
ARXEIO = "emvada.json"
SXHMA = "emvada.schema.json"
_APAGOREYMENOS_FAKELOS = "public"
AKINITO_TYPOS = "AKINITO"
AKINITO_TYPOI = (AKINITO_TYPOS, "ΑΚΙΝΗΤΟ")  # και ελληνικά «ΑΚΙΝΗΤΟ» (το γράφει το vendor/claude_bim/ifc_allages.py)
ANOCHI_KATO_OPSI = 0.99  # |nz| από την οποία μια όψη θεωρείται οριζόντια

ORISMOI: tuple[dict[str, str], ...] = (
    {
        "orismos": "nok_domisi",
        "perigrafi": "Εμβαδά δόμησης κατά ΝΟΚ· τα υπολογίζουν οι ελέγχοι ΝΟΚ που υπάρχουν ήδη, εδώ μόνο αναφορά.",
        "pigi_orismou": "ΝΟΚ (ελέγχοι ΝΟΚ του γραφείου)",
    },
    {
        "orismos": "emporiko_k083",
        "perigrafi": "Εμπορικό εμβαδόν: περίγραμμα τελειωμένου κελύφους (τοίχος + θερμοπρόσοψη, πραγματικό πάχος).",
        "pigi_orismou": "Κ-083 · ISO 9836:2017 · IPMS 1",
    },
    {
        "orismos": "katharo_xorou_din277",
        "perigrafi": (
            "NRF: καθαρό εμβαδό δαπέδου του χώρου. Εσωτερική μέθοδος μέτρησης του γραφείου· δεν αντικαθιστά τον ΝΟΚ."
        ),
        "pigi_orismou": "DIN 277:2021 (NRF)",
    },
)
_SEIRA = [o["orismos"] for o in ORISMOI]


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    elegktis = Draft202012Validator(sxhma())
    return sorted(f"{e.json_path}: {e.message}" for e in elegktis.iter_errors(dedomena))


def _se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode("utf-8")


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _tm2(x: float) -> float:
    """Στο εκατοστό του τ.μ."""
    return round(float(x), 2) + 0.0


def _qto_timi(el: Any, onoma: str) -> float | None:
    ps = uel.get_psets(el, qtos_only=True).get("Qto_SpaceBaseQuantities", {})
    t = ps.get(onoma)
    return None if not isinstance(t, (int, float)) or isinstance(t, bool) else float(t)


def _kato_opsi_m2(geometria: Any) -> float | None:
    """Άθροισμα εμβαδού των τριγώνων που κοιτούν προς τα κάτω (κάτω όψη κλειστού χώρου), σε m² (μονάδες του κόσμου)."""
    k = np.array(geometria.verts, dtype=float).reshape(-1, 3)
    t = np.array(geometria.faces, dtype=int).reshape(-1, 3)
    if not len(t):
        return None
    a, b, c = k[t[:, 0]], k[t[:, 1]], k[t[:, 2]]
    n = np.cross(b - a, c - a)
    emv = np.linalg.norm(n, axis=1)
    kato = (n[:, 2] / np.where(emv > 0, emv, 1.0)) < -ANOCHI_KATO_OPSI
    synolo = float(emv[kato].sum() / 2.0)
    return synolo if synolo > 0 else None


def _geometries(f: Any, xoroi: list[Any]) -> dict[int, Any]:
    lista = [x for x in xoroi if getattr(x, "Representation", None) is not None]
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


def _kanonika(t: Any) -> str:
    """Κεφαλαία, χωρίς τόνους."""
    d = "".join(c for c in unicodedata.normalize("NFD", str(t or "").strip().upper()) if not unicodedata.combining(c))
    return d


def zoni_idioktisias(z: Any) -> bool:
    """IfcZone ιδιοκτησίας: `ObjectType` ή `LongName` ίσο με `AKINITO_TYPOS` (χωρίς διάκριση πεζών, κενά άκρων)."""
    return any(_kanonika(getattr(z, a, None)) in AKINITO_TYPOI for a in ("ObjectType", "LongName"))


def _akinito(x: Any, anafores: list[str]) -> str | None:
    onomata = sorted(
        {
            str(r.RelatingGroup.Name)
            for r in getattr(x, "HasAssignments", ()) or ()
            if r.is_a("IfcRelAssignsToGroup")
            and r.RelatingGroup.is_a("IfcZone")
            and r.RelatingGroup.Name
            and zoni_idioktisias(r.RelatingGroup)
        }
    )
    if len(onomata) > 1:
        anafores.append(
            f"EMVADA-AKINITO-DIPLO {x.GlobalId}: ο χώρος ανήκει σε {len(onomata)} ακίνητα ({', '.join(onomata)})"
        )
    return onomata[0] if onomata else None


def _orofos(x: Any) -> str | None:
    """Ο όροφος του χώρου: μέσω IfcRelAggregates (ο χώρος είναι χωρικό στοιχείο) ή περιέχοντος."""
    o: Any = x
    for _ in range(8):
        if o is None or o.is_a("IfcBuildingStorey"):
            break
        o = uel.get_aggregate(o) or (uel.get_container(o) if hasattr(o, "ContainedInStructure") else None)
    return None if o is None else (o.Name or None)


def _katharo(x: Any, geometria: Any | None, kl_emvadou: float, anafores: list[str]) -> dict[str, Any]:
    qto = _qto_timi(x, "NetFloorArea")
    if qto is not None:
        return {
            "orismos": "katharo_xorou_din277",
            "timi_m2": _tm2(qto * kl_emvadou),
            "pigi": "qto",
            "methodos": "Qto_SpaceBaseQuantities.NetFloorArea",
        }
    if geometria is not None:
        e = _kato_opsi_m2(geometria)
        if e is not None:
            return {
                "orismos": "katharo_xorou_din277",
                "timi_m2": _tm2(e),  # η γεωμετρία έρχεται ήδη σε μέτρα (use-world-coords + μονάδες IfcOpenShell)
                "pigi": "ypologismos",
                "methodos": "κάτω όψη της γεωμετρίας του IfcSpace",
            }
    anafores.append(f"EMVADA-KATHARO-LEIPEI {x.GlobalId}: ούτε NetFloorArea ούτε γεωμετρία με κάτω όψη")
    return {"orismos": "katharo_xorou_din277", "timi_m2": None, "pigi": "leipei", "methodos": None}


def exagogi(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει το αποτέλεσμα. Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    kl_emvadou = float(uun.calculate_unit_scale(f, "AREAUNIT"))
    # τα δωμάτια (ΔΩΜ-01 / ΔΩΜ-02) δεν είναι ακίνητα: μένουν έξω, αλλιώς το εμβαδό μετρά δύο φορές
    xoroi_ifc: list[Any] = sorted(xoroi_akiniton(f), key=lambda x: str(x.GlobalId))
    geometries = _geometries(f, [x for x in xoroi_ifc if _qto_timi(x, "NetFloorArea") is None])
    anafores: list[str] = []
    if not xoroi_ifc:
        anafores.append("EMVADA-XOROI-LEIPOUN: το IFC δεν έχει κανέναν IfcSpace· δεν υπάρχει τίποτα να υπολογιστεί")
    xoroi: list[dict[str, Any]] = []
    for sp in xoroi_ifc:
        katharo = _katharo(sp, geometries.get(sp.id()), kl_emvadou, anafores)
        xoroi.append(
            {
                "global_id": sp.GlobalId,
                "onoma": getattr(sp, "Name", None),
                "perigrafi": getattr(sp, "LongName", None),
                "orofos": _orofos(sp),
                "akinito": _akinito(sp, anafores),
                "emvada": [
                    {"orismos": "nok_domisi", "timi_m2": None, "pigi": "leipei", "methodos": None},
                    {"orismos": "emporiko_k083", "timi_m2": None, "pigi": "leipei", "methodos": None},
                    katharo,
                ],
            }
        )
    zones = f.by_type("IfcZone")
    if zones and not any(zoni_idioktisias(z) for z in zones):
        anafores.append(
            f"EMVADA-AKINITO-XORIS-SIMANSI: {len(zones)} IfcZone, καμία με ObjectType / LongName = {AKINITO_TYPOS}· "
            "κανένας χώρος δεν έχει ακίνητο"
        )
    if xoroi:
        anafores.append("EMVADA-NOK-ANAFORA: το nok_domisi δεν ξαναϋπολογίζεται εδώ· η τιμή είναι στους ελέγχους ΝΟΚ")
        anafores.append(
            "EMVADA-EMPORIKO-LEIPEI: το emporiko_k083 ανά χώρο / ακίνητο θέλει τη μοιρασιά ανά ακίνητο (ΕΜΒ-02β)· "
            "η τιμή ανά όροφο είναι στο ana_orofo"
        )
    omades: dict[str | None, list[dict[str, Any]]] = {}
    for xo in xoroi:
        omades.setdefault(xo["akinito"], []).append(xo)
    ana_akinito = []
    for akinito in sorted(omades, key=lambda k: (k is None, str(k))):
        lista = omades[akinito]
        emv = []
        for i, orismos in enumerate(_SEIRA):
            times = [xo["emvada"][i]["timi_m2"] for xo in lista if xo["emvada"][i]["timi_m2"] is not None]
            emv.append(
                {
                    "orismos": orismos,
                    "synolo_m2": _tm2(sum(times)) if times else None,
                    "xoroi_xoris_timi": len(lista) - len(times),
                }
            )
        ana_akinito.append({"akinito": akinito, "xoroi": len(lista), "emvada": emv})
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "ekdosi_orismon": EKDOSI_ORISMON,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "md5": _md(ifc, "md5"),
            "sha256": _md(ifc, "sha256"),
            "sxhma": str(f.schema_identifier),
            "anatheorisi": anatheorisi,
        },
        "orismoi": [dict(o) for o in ORISMOI],
        "xoroi": xoroi,
        "ana_akinito": ana_akinito,
        "ana_orofo": ana_orofo(f, anafores),
        "anafores": sorted(set(anafores)),
    }
    evrimata = epikyrosi(dedomena)
    if evrimata:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(evrimata[:5]))
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena))


def grapse(apotelesma: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει το αποτέλεσμα και το .sha256 του (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    arxeio = fakelos / ARXEIO
    arxeio.write_bytes(apotelesma.periexomeno)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{apotelesma.sha256}  {ARXEIO}\n".encode("ascii"))
    return [arxeio, athroisma]
