"""ΣΥΓ-09: έλεγχος πληρότητας του IFC κατά buildingSMART IDS 1.0, με το ifctester του IfcOpenShell.

Έξοδος (ορίζεται ΜΙΑ φορά, στο σχήμα `sxhmata/ids_apotelesma.schema.json`):
  ids_apotelesma.json          πηγές (md5 / sha256 του IFC και του IDS), σύνοψη, προδιαγραφές με τις απαιτήσεις τους,
                               και αποτέλεσμα ανά GlobalId (κατάσταση + ελλείψεις) για τον χρωματισμό στο 3D
  ids_apotelesma.json.sha256   το sha256 του αρχείου (μορφή sha256sum)

Ίδια IFC + IDS ⇒ ίδια bytes ⇒ ίδιο sha256: καμία ώρα εκτέλεσης μέσα στο αρχείο, σταθερή σειρά κλειδιών και στοιχείων.
Το ίδιο το ifctester γράφει ώρα στο JSON του, γι' αυτό το αποτέλεσμα χτίζεται εδώ από τα αντικείμενα του ελέγχου.

Άδειες: ifctester LGPL-3.0-or-later· η εξάρτησή του bcf-client είναι GPL-3.0 (δεκτή από τον Γιώργο 18/12/2026 μόνο για
χρήση στο γραφείο). Στη σελίδα πηγαίνει μόνο το JSON του αποτελέσματος (δεδομένα), ποτέ το λογισμικό.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import cache
from importlib import metadata, resources
from pathlib import Path
from typing import Any

import ifcopenshell
from ifctester import ids as ifc_ids
from jsonschema import Draft202012Validator

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.ids 1.0"
PROTYPO = "buildingSMART IDS 1.0"
ADEIA_ERGALEIOU = "LGPL-3.0-or-later"
ARXEIO = "ids_apotelesma.json"
SXHMA = "ids_apotelesma.schema.json"
AITIA_APAGOREYSIS = "Το στοιχείο δεν επιτρέπεται κατά την προδιαγραφή (maxOccurs = 0)"
_APAGOREYMENOS_FAKELOS = "public"  # όπως στο ΣΥΓ-Δ: τα αποτελέσματα πηγαίνουν στη βάση, όχι στο public/

EPITYXIA = "epityxia"
APOTYXIA = "apotyxia"
DEN_EFARMOZETAI = "den_efarmozetai"


@dataclass(frozen=True)
class Apotelesma:
    """Τα δεδομένα του αποτελέσματος και τα bytes του αρχείου, έτοιμα για εγγραφή."""

    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


@cache
def sxhma() -> dict[str, Any]:
    """Το σχήμα (JSON Schema Draft 2020-12) του αποτελέσματος."""
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    """Τα ευρήματα του σχήματος (κενή λίστα = έγκυρο), ταξινομημένα."""
    elegktis = Draft202012Validator(sxhma())
    return sorted(f"{e.json_path}: {e.message}" for e in elegktis.iter_errors(dedomena))


def _se_bytes(dedomena: object) -> bytes:
    keimeno = json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False)
    return (keimeno + "\n").encode("utf-8")


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _pigi(arxeio: Path) -> dict[str, Any]:
    return {
        "arxeio": arxeio.name,
        "bytes": arxeio.stat().st_size,
        "md5": _md(arxeio, "md5"),
        "sha256": _md(arxeio, "sha256"),
    }


def _keimeno(x: object) -> str | None:
    """Κείμενο ή null (το ifctester δίνει κενό ή None για ό,τι λείπει)."""
    if x is None:
        return None
    s = str(x).strip()
    return s or None


def _kleidi(el: Any) -> str:
    """GlobalId· για οντότητα χωρίς GlobalId (π.χ. υλικό), «#<αριθμός γραμμής STEP>»."""
    gid = getattr(el, "GlobalId", None)
    return str(gid) if gid else f"#{el.id()}"


def _anoigma_ids(kanones: Path) -> Any:
    try:
        return ifc_ids.open(str(kanones), validate=True)
    except ifc_ids.IdsXmlValidationError as e:  # IDS εκτός του XSD του IDS 1.0
        raise ValueError(f"το IDS δεν είναι έγκυρο κατά το {PROTYPO}: {kanones} ({e.xml_error.reason})") from e
    except (SyntaxError, ValueError) as e:  # όχι XML
        raise ValueError(f"το IDS δεν διαβάζεται: {kanones} ({e})") from e


def _katastasi(spec: Any) -> str:
    if not spec.is_ifc_version:
        return DEN_EFARMOZETAI
    return EPITYXIA if spec.status else APOTYXIA


def _prodiagrafi(kodikos: str, spec: Any, stoixeia: dict[str, dict[str, Any]]) -> dict[str, Any]:
    efarmozetai = bool(spec.is_ifc_version)
    plithikotita = spec.get_usage()
    efarmosima = {_kleidi(e): e for e in spec.applicable_entities} if efarmozetai else {}
    elleipseis: dict[str, list[dict[str, Any]]] = {k: [] for k in efarmosima}
    apaitiseis = []
    for i, facet in enumerate(spec.requirements, start=1):
        kodikos_apaitisis = f"{kodikos}-A{i:02d}"
        apotyxies = facet.failures if efarmozetai else []
        for f in apotyxies:
            elleipseis[_kleidi(f["element"])].append(
                {"prodiagrafi": kodikos, "apaitisi": kodikos_apaitisis, "aitia": str(f["reason"])}
            )
        apaitiseis.append(
            {
                "kodikos": kodikos_apaitisis,
                "eidos": type(facet).__name__,
                "perigrafi": facet.to_string("requirement", spec, facet),
                "katastasi": (EPITYXIA if facet.status else APOTYXIA) if efarmozetai else DEN_EFARMOZETAI,
                "apotyxies": len({_kleidi(f["element"]) for f in apotyxies}),
            }
        )
    if plithikotita == "prohibited":
        for k in elleipseis:
            elleipseis[k].append({"prodiagrafi": kodikos, "apaitisi": None, "aitia": AITIA_APAGOREYSIS})
    for k, el in efarmosima.items():
        stoixeio = stoixeia.setdefault(
            k, {"klasi": el.is_a(), "onoma": _keimeno(getattr(el, "Name", None)), "prodiagrafes": [], "elleipseis": []}
        )
        stoixeio["prodiagrafes"].append(kodikos)
        stoixeio["elleipseis"].extend(sorted(elleipseis[k], key=lambda e: (e["apaitisi"] or "", e["aitia"])))
    apotyxies_stoixeion = sum(1 for v in elleipseis.values() if v)
    return {
        "kodikos": kodikos,
        "onoma": str(spec.name),
        "perigrafi": _keimeno(spec.description),
        "odigies": _keimeno(spec.instructions),
        "identifier": _keimeno(getattr(spec, "identifier", None)),
        "plithikotita": plithikotita,
        "ekdoseis_ifc": sorted(str(v) for v in spec.ifcVersion),
        "katastasi": _katastasi(spec),
        "efarmogi": [a.to_string("applicability") for a in spec.applicability],
        "efarmosima": len(efarmosima),
        "epityxeis": len(efarmosima) - apotyxies_stoixeion,
        "apotyxies": apotyxies_stoixeion,
        "apaitiseis": apaitiseis,
    }


def elegxos(ifc: Path, kanones: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Ελέγχει το IFC με το IDS και επιστρέφει το αποτέλεσμα (επικυρωμένο από το σχήμα· ValueError αν όχι)."""
    ifc, kanones = Path(ifc), Path(kanones)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    if not kanones.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IDS: {kanones}")
    kanonas = _anoigma_ids(kanones)
    try:
        f = ifcopenshell.open(str(ifc))
    except (RuntimeError, ifcopenshell.Error) as e:  # όχι STEP / άγνωστο σχήμα
        raise ValueError(f"το IFC δεν διαβάζεται: {ifc} ({e})") from e
    # IDS 1.0: προδιαγραφή για άλλη έκδοση IFC δεν εφαρμόζεται (καταγράφεται ως «den_efarmozetai»)
    kanonas.validate(f, should_filter_version=True)

    stoixeia: dict[str, dict[str, Any]] = {}
    prodiagrafes = [_prodiagrafi(f"S{i:03d}", spec, stoixeia) for i, spec in enumerate(kanonas.specifications, start=1)]
    for s in stoixeia.values():
        s["katastasi"] = APOTYXIA if s["elleipseis"] else EPITYXIA
    katastaseis = [p["katastasi"] for p in prodiagrafes]
    info = kanonas.info
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "protypo": PROTYPO,
        "ergaleio": {"onoma": "ifctester", "ekdosi": metadata.version("ifctester"), "adeia": ADEIA_ERGALEIOU},
        "pigi_ifc": {**_pigi(ifc), "anatheorisi": anatheorisi, "sxhma": str(f.schema_identifier)},
        "pigi_ids": {
            **_pigi(kanones),
            "titlos": _keimeno(info.get("title")),
            "ekdosi": _keimeno(info.get("version")),
            "imerominia": _keimeno(info.get("date")),
        },
        "synopsi": {
            "katastasi": APOTYXIA if APOTYXIA in katastaseis else EPITYXIA,
            "prodiagrafes": len(prodiagrafes),
            "epityxeis": katastaseis.count(EPITYXIA),
            "apotyxies": katastaseis.count(APOTYXIA),
            "den_efarmozontai": katastaseis.count(DEN_EFARMOZETAI),
            "stoixeia": len(stoixeia),
            "stoixeia_me_elleipseis": sum(1 for s in stoixeia.values() if s["elleipseis"]),
        },
        "prodiagrafes": prodiagrafes,
        "stoixeia": stoixeia,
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
