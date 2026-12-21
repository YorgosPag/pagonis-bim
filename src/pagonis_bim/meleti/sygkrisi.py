"""ΜΕΛ-IFC.1α: σύγκριση πεδίο προς πεδίο του χειροποίητου αρχείου μελέτης με το παραγόμενο από το IFC.

Αρχή «strangler» (#72): ο νέος παραγωγός βγάζει το ίδιο σχήμα με το σημερινό χειροποίητο `<κωδικός>.json`, και η
πηγή αλλάζει μόνο όταν οι διαφορές είναι μηδέν ή εξηγημένες. Εδώ μόνο η σύγκριση· η σελίδα και τα αρχεία δεν
αλλάζουν.

Κανόνες:
  αριθμοί      ίσοι όταν |α − β| ≤ ανοχή (προεπιλογή 0,01: 1 εκ. στα μέτρα, 0,01 τ.μ. στα εμβαδά)· το bool δεν
               είναι αριθμός
  λίστες       ταίριασμα ανά κλειδί (`KLEIDIA`, το πρώτο που υπάρχει και είναι μοναδικό και στις δύο πλευρές),
               αλλιώς ανά θέση
  αντικείμενα  ανά όνομα πεδίου· πεδίο μόνο στη μία πλευρά = διαφορά
Είδη διαφοράς: `timi`, `typos`, `mono_xeiropoiito`, `mono_paragomeno`.
Ίδια είσοδος ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης). Τα αρχεία εισόδου μένουν μόνο για ανάγνωση.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.meleti 1.0"
ARXEIO = "meleti_sygkrisi.json"
SXHMA = "meleti_sygkrisi.schema.json"
ANOXI = 0.01
KLEIDIA = ("global_id", "GlobalId", "id", "kodikos", "name")
_APAGOREYMENOS_FAKELOS = "public"
_RIZA = "$"


@dataclass(frozen=True)
class Anafora:
    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()

    @property
    def idia(self) -> bool:
        return not self.dedomena["diafores"]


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


def _arithmos(x: object) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool)


def _typos(x: object) -> str:
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "boolean"
    if _arithmos(x):
        return "number"
    if isinstance(x, str):
        return "string"
    if isinstance(x, list):
        return "array"
    return "object"


def _kleidi_listas(a: list[Any], b: list[Any]) -> str | None:
    """Το πρώτο κλειδί που υπάρχει σε κάθε στοιχείο και των δύο λιστών, με μοναδικές τιμές κειμένου ή ακέραιου."""
    if not a or not b or not all(isinstance(s, dict) for s in a + b):
        return None
    for kleidi in KLEIDIA:
        for lista in (a, b):
            times = [s.get(kleidi) for s in lista]
            if not all(isinstance(t, str | int) and not isinstance(t, bool) for t in times):
                break
            if len(set(times)) != len(times):
                break
        else:
            return kleidi
    return None


def _diafora(
    diadromi: str, eidos: str, xeiropoiito: object, paragomeno: object, apoklisi: float | None = None
) -> dict[str, Any]:
    return {
        "diadromi": diadromi,
        "eidos": eidos,
        "xeiropoiito": xeiropoiito,
        "paragomeno": paragomeno,
        "apoklisi": apoklisi,
    }


def _sygkrine(a: object, b: object, diadromi: str, anoxi: float, exodos: list[dict[str, Any]]) -> int:
    """Γεμίζει τις διαφορές και επιστρέφει πόσα φύλλα (τιμές) βρέθηκαν ίδια."""
    if _arithmos(a) and _arithmos(b):
        assert isinstance(a, int | float) and isinstance(b, int | float)
        d = abs(float(a) - float(b))
        if not math.isfinite(d) or d > anoxi + 1e-9:
            exodos.append(_diafora(diadromi, "timi", a, b, round(d, 6) if math.isfinite(d) else None))
            return 0
        return 1
    if _typos(a) != _typos(b):
        exodos.append(_diafora(diadromi, "typos", _typos(a), _typos(b)))
        return 0
    if isinstance(a, dict) and isinstance(b, dict):
        idia = 0
        for k in sorted(set(a) | set(b)):
            ypo = f"{diadromi}.{k}"
            if k not in b:
                exodos.append(_diafora(ypo, "mono_xeiropoiito", _typos(a[k]), None))
            elif k not in a:
                exodos.append(_diafora(ypo, "mono_paragomeno", None, _typos(b[k])))
            else:
                idia += _sygkrine(a[k], b[k], ypo, anoxi, exodos)
        return idia
    if isinstance(a, list) and isinstance(b, list):
        return _sygkrine_listes(a, b, diadromi, anoxi, exodos)
    if a != b:
        exodos.append(_diafora(diadromi, "timi", a, b))
        return 0
    return 1


def _sygkrine_listes(a: list[Any], b: list[Any], diadromi: str, anoxi: float, exodos: list[dict[str, Any]]) -> int:
    kleidi = _kleidi_listas(a, b)
    if kleidi is None:
        zeygi_a = {str(i): s for i, s in enumerate(a)}
        zeygi_b = {str(i): s for i, s in enumerate(b)}
        seira = [str(i) for i in range(max(len(a), len(b)))]
        morfi = "{diadromi}[{k}]"
    else:
        zeygi_a = {str(s[kleidi]): s for s in a}
        zeygi_b = {str(s[kleidi]): s for s in b}
        seira = sorted(set(zeygi_a) | set(zeygi_b))
        morfi = "{diadromi}[" + kleidi + "={k}]"
    idia = 0
    for k in seira:
        ypo = morfi.format(diadromi=diadromi, k=k)
        if k not in zeygi_b:
            exodos.append(_diafora(ypo, "mono_xeiropoiito", _typos(zeygi_a[k]), None))
        elif k not in zeygi_a:
            exodos.append(_diafora(ypo, "mono_paragomeno", None, _typos(zeygi_b[k])))
        else:
            idia += _sygkrine(zeygi_a[k], zeygi_b[k], ypo, anoxi, exodos)
    return idia


def _pedio(diadromi: str) -> str:
    """Το πεδίο πρώτου επιπέδου μιας διαδρομής (π.χ. `$.rooms[id=Χ1].area` → `rooms`)."""
    ypoloipo = diadromi[len(_RIZA) + 1 :]
    for i, c in enumerate(ypoloipo):
        if c in ".[":
            return ypoloipo[:i]
    return ypoloipo or _RIZA


def _sha256(x: object) -> str:
    return hashlib.sha256(_se_bytes(x)).hexdigest()


def sygkrise(xeiropoiito: object, paragomeno: object, anoxi: float = ANOXI) -> Anafora:
    """Συγκρίνει δύο αρχεία μελέτης (ήδη φορτωμένα) και επιστρέφει επικυρωμένη αναφορά διαφορών."""
    if not math.isfinite(anoxi) or anoxi < 0:
        raise ValueError(f"η ανοχή πρέπει να είναι πεπερασμένη και ≥ 0: {anoxi}")
    diafores: list[dict[str, Any]] = []
    idia = _sygkrine(xeiropoiito, paragomeno, _RIZA, anoxi, diafores)
    diafores.sort(key=lambda d: (d["diadromi"], d["eidos"]))
    ana_pedio: dict[str, dict[str, int]] = {}
    for d in diafores:
        metrites = ana_pedio.setdefault(_pedio(d["diadromi"]), {})
        metrites[d["eidos"]] = metrites.get(d["eidos"], 0) + 1
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "anoxi": anoxi,
        "sha256_xeiropoiitou": _sha256(xeiropoiito),
        "sha256_paragomenou": _sha256(paragomeno),
        "idia_fylla": idia,
        "ana_pedio": ana_pedio,
        "diafores": diafores,
    }
    lathi = epikyrosi(dedomena)
    if lathi:
        raise ValueError("η αναφορά σύγκρισης δεν περνά το σχήμα: " + "; ".join(lathi))
    return Anafora(dedomena, _se_bytes(dedomena))


def sygkrise_arxeia(xeiropoiito: Path, paragomeno: Path, anoxi: float = ANOXI) -> Anafora:
    """Όπως η `sygkrise`, από αρχεία JSON (UTF-8)."""
    a = json.loads(Path(xeiropoiito).read_text(encoding="utf-8"))
    b = json.loads(Path(paragomeno).read_text(encoding="utf-8"))
    return sygkrise(a, b, anoxi)


def grapse(anafora: Anafora, fakelos: Path) -> list[Path]:
    """Γράφει την αναφορά και το .sha256 της (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    arxeio = fakelos / ARXEIO
    arxeio.write_bytes(anafora.periexomeno)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{anafora.sha256}  {ARXEIO}\n".encode("ascii"))
    return [arxeio, athroisma]
