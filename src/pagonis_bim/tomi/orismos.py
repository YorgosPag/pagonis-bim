"""ΤΟΜ-02: ορισμός κατακόρυφης τομής — ΕΝΑΣ εσωτερικός ορισμός από τρεις εισόδους.

  1. αρχείο ορισμού (σχήμα `sxhmata/tomi_orismos.schema.json`)·
  2. αποθηκευμένη όψη ΤΟΜ-01 (`bcf.clipping_planes`, όνομα): διαβάζεται το κατακόρυφο επίπεδο·
  3. παράμετροι: άξονας x|y, θέση, φορά, βάθος, όνομα.

Επίπεδο σε άξονες IFC (Location + Direction όπως το BCF ClippingPlane):
το Direction δείχνει προς το μέρος που ΔΕΝ φαίνεται.
Συντεταγμένες τομής: x = οριζόντια πάνω στο επίπεδο, δεξιά του θεατή· y = Z του IFC (μέτρα).
Το βάθος καταγράφεται στον ορισμό· στη Φάση 1 δεν επηρεάζει την τομή (χρησιμοποιείται από τη Φάση 2).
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
SXHMA = "tomi_orismos.schema.json"
KLIMAKA_PROEPILOGI = 100
VATHOS_OPSIS = 10.0  # οι όψεις ΤΟΜ-01 δεν έχουν βάθος· καταγράφεται ως προεπιλογή (Φάση 1: δεν μετρά)
_EPSILON = 1e-6


@dataclass(frozen=True)
class Orismos:
    """Κατακόρυφη τομή: σημείο και κάθετο (προς το μέρος που ΔΕΝ φαίνεται)."""

    onoma: str
    location: tuple[float, float, float]
    direction: tuple[float, float, float]
    vathos: float = VATHOS_OPSIS
    klimaka: int = KLIMAKA_PROEPILOGI
    oria: tuple[float, float] | None = None

    def se_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
            "onoma": self.onoma,
            "epipedo": {
                "location": dict(zip("xyz", self.location, strict=True)),
                "direction": dict(zip("xyz", self.direction, strict=True)),
            },
            "vathos": self.vathos,
            "klimaka": self.klimaka,
        }
        if self.oria is not None:
            d["oria"] = {"min": self.oria[0], "max": self.oria[1]}
        return d

    def bytes(self) -> bytes:
        return se_bytes(self.se_dict())


def se_bytes(dedomena: object) -> bytes:
    keimeno = json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False)
    return (keimeno + "\n").encode("utf-8")


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    elegktis = Draft202012Validator(sxhma())
    return sorted(f"{e.json_path}: {e.message}" for e in elegktis.iter_errors(dedomena))


def pigi_bytes(periexomeno: bytes, onoma: str | None) -> dict[str, Any]:
    return {
        "arxeio": onoma,
        "bytes": len(periexomeno),
        "md5": hashlib.md5(periexomeno).hexdigest(),
        "sha256": hashlib.sha256(periexomeno).hexdigest(),
    }


def _kanonikopoiisi(location: tuple[float, float, float], direction: tuple[float, float, float]) -> tuple[Any, Any]:
    dx, dy, dz = direction
    if abs(dz) > _EPSILON:
        raise ValueError("η τομή πρέπει να είναι κατακόρυφη (το Direction να είναι οριζόντιο)")
    m = math.hypot(dx, dy)
    if m < _EPSILON:
        raise ValueError("το Direction του επιπέδου είναι μηδενικό")
    return location, (dx / m, dy / m, 0.0)


def _apo_dict(d: dict[str, Any]) -> Orismos:
    evrimata = epikyrosi(d)
    if evrimata:
        raise ValueError("ο ορισμός τομής δεν ταιριάζει στο σχήμα: " + "; ".join(evrimata[:5]))
    p = d["epipedo"]
    loc, dr = _kanonikopoiisi(
        (p["location"]["x"], p["location"]["y"], p["location"]["z"]),
        (p["direction"]["x"], p["direction"]["y"], p["direction"]["z"]),
    )
    oria = (float(d["oria"]["min"]), float(d["oria"]["max"])) if "oria" in d else None
    if oria is not None and oria[0] >= oria[1]:
        raise ValueError("τα όρια της τομής: min πρέπει να είναι μικρότερο από max")
    return Orismos(d["onoma"], loc, dr, float(d["vathos"]), int(d["klimaka"]), oria)


def apo_parametrous(
    axonas: str, thesi: float, fora: str, vathos: float, onoma: str, klimaka: int = KLIMAKA_PROEPILOGI
) -> Orismos:
    """Επίπεδο κάθετο στον άξονα X (ή Y) του IFC στη θέση `thesi`· `fora` = Direction (+ ή −)."""
    if axonas not in ("x", "y"):
        raise ValueError("ο άξονας πρέπει να είναι x ή y")
    if fora not in ("+", "-"):
        raise ValueError("η φορά πρέπει να είναι + ή -")
    p = 1.0 if fora == "+" else -1.0
    loc = (thesi, 0.0, 0.0) if axonas == "x" else (0.0, thesi, 0.0)
    dr = (p, 0.0, 0.0) if axonas == "x" else (0.0, p, 0.0)
    return _apo_dict(
        Orismos(onoma, loc, dr, vathos, klimaka).se_dict(),
    )


def apo_opsi(opsi: dict[str, Any], klimaka: int = KLIMAKA_PROEPILOGI) -> Orismos:
    """Αποθηκευμένη όψη ΤΟΜ-01: το κατακόρυφο επίπεδο από `bcf.clipping_planes`."""
    epipeda = (opsi.get("bcf") or {}).get("clipping_planes") or []
    katakoryfa = [
        e
        for e in epipeda
        if abs(float(e["direction"]["z"])) < _EPSILON
        and math.hypot(float(e["direction"]["x"]), float(e["direction"]["y"])) > _EPSILON
    ]
    if len(katakoryfa) != 1:
        raise ValueError(f"η όψη πρέπει να έχει ΕΝΑ κατακόρυφο επίπεδο τομής (βρέθηκαν {len(katakoryfa)})")
    e = katakoryfa[0]
    onoma = str(opsi.get("onoma") or "").strip() or "A-A"
    loc, dr = _kanonikopoiisi(
        tuple(float(e["location"][k]) for k in "xyz"),  # type: ignore[arg-type]
        tuple(float(e["direction"][k]) for k in "xyz"),  # type: ignore[arg-type]
    )
    return _apo_dict(Orismos(onoma[:80], loc, dr, VATHOS_OPSIS, klimaka).se_dict())


def apo_arxeio(diadromi: Path, klimaka: int | None = None) -> tuple[Orismos, dict[str, Any]]:
    """Αρχείο ορισμού ή αποθηκευμένη όψη (αναγνωρίζεται από το κλειδί `bcf`). Επιστρέφει και την πηγή."""
    diadromi = Path(diadromi)
    if not diadromi.is_file():
        raise FileNotFoundError(f"δεν υπάρχει ο ορισμός: {diadromi}")
    periexomeno = diadromi.read_bytes()
    try:
        d = json.loads(periexomeno.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"ο ορισμός δεν είναι JSON: {diadromi} ({e})") from e
    if not isinstance(d, dict):
        raise ValueError(f"ο ορισμός πρέπει να είναι αντικείμενο JSON: {diadromi}")
    orismos = apo_opsi(d, klimaka or KLIMAKA_PROEPILOGI) if "bcf" in d else _apo_dict(d)
    if klimaka is not None and "bcf" not in d:
        orismos = Orismos(**{**orismos.__dict__, "klimaka": klimaka})
    return orismos, pigi_bytes(periexomeno, diadromi.name)
