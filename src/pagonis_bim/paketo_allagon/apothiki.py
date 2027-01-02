"""Αποθήκη του πακέτου αλλαγών (ADR-0026): κτίριο που βγήκε μία φορά δεν ξαναβγαίνει, και διακοπή δεν χάνει δουλειά.

- `ktiria/<κλειδί>/`: το έτοιμο πακέτο ενός κτιρίου. Το κλειδί περιέχει ό,τι το καθορίζει: τα sha256 των δύο IFC, τις
  παραμέτρους και τον κώδικα που το βγάζει. Αλλάζει κάτι, αλλάζει το κλειδί· δεν υπάρχει ακύρωση που ξεχνιέται.
- `simeia/<κώδικας>/<κλειδί>.json`: η σύγκριση ενός στοιχείου. Το κλειδί είναι τα αποτυπώματα της γεωμετρίας του στο
  παλιό και στο νέο IFC και οι παράμετροι της σύγκρισης: διακοπή στη μέση κρατά όσα στοιχεία τελείωσαν, και νέο IFC
  ξανασυγκρίνει μόνο όσα άλλαξαν σχήμα.
- `plegmata/<κλειδί>.npy`: τα τρίγωνα ενός στοιχείου που έκοψε η OpenCascade, η πιο αργή πράξη.

Κάθε εγγραφή γράφεται ολόκληρη σε προσωρινό όνομα και μετά μετονομάζεται. Χαλασμένη εγγραφή αγνοείται."""

from __future__ import annotations

import ast
import contextlib
import functools
import hashlib
import json
import os
import shutil
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import ifcopenshell
import numpy as np
import shapely
from numpy.typing import NDArray

from . import apotypoma

KRATA_KTIRIA = 12  # πόσα έτοιμα κτίρια μένουν, τα πιο πρόσφατα. Σχεδιαστική τιμή: λίγα MB το καθένα
KRATA_EKDOSEIS = 2  # πόσες εκδόσεις του κώδικα κρατούν συγκρίσεις, μαζί με την τωρινή: δύο worktree στην ίδια αποθήκη
_EGGRAFI = "ktirio.json"
_RIZA = Path(__file__).resolve().parents[1]
_VENDOR = _RIZA.parents[1] / "vendor" / "claude_bim"
PARAGOGOI = tuple(_VENDOR / a for a in ("ifc_se_montelo3d.py", "montelo_3d_glb.py"))


def _h(*meri: bytes) -> str:
    h = hashlib.sha256()
    for m in meri:
        h.update(len(m).to_bytes(8, "little") + m)
    return h.hexdigest()


def _eisagoges(p: Path, riza: Path) -> set[Path]:
    """Τα αρχεία του ίδιου πακέτου Python που φορτώνει το `p`, και μέσα σε συναρτήσεις."""
    apo: set[Path] = set()
    for x in ast.walk(ast.parse(p.read_bytes())):
        if isinstance(x, ast.ImportFrom) and x.level:
            vasi = p.parents[x.level - 1].joinpath(*(x.module or "").split("."))
        elif isinstance(x, ast.ImportFrom) and (x.module or "").split(".")[0] == riza.name:
            vasi = riza.parent.joinpath(*(x.module or "").split("."))
        else:
            continue
        ypopsifia = [vasi, *(vasi / a.name for a in x.names)]
        # το `__init__` κάθε φακέλου της διαδρομής εκτελείται κι αυτό
        fakeloi = [f for y in ypopsifia for f in (y, *y.parents) if f == riza or riza in f.parents]
        apo |= {a for y in ypopsifia for a in (y.with_suffix(".py"),) if a.is_file()}
        apo |= {a for f in fakeloi if (a := f / "__init__.py").is_file()}
    return apo


def arxeia_kodika(arxi: Iterable[Path], riza: Path = _RIZA) -> list[Path]:
    """Τα αρχεία `arxi` και όσα φορτώνουν, άμεσα ή έμμεσα."""
    ola: set[Path] = set()
    menoun = set(arxi)
    while menoun:
        ola |= menoun
        menoun = {q for p in menoun for q in _eisagoges(p, riza)} - ola
    return sorted(ola)


@functools.cache
def ekdosi_kodika() -> str:
    """Αποτύπωμα του κώδικα που βγάζει το πακέτο. Αλλαγή σε άσχετη εντολή του pagonis_bim δεν το αλλάζει."""
    arxeia = [*arxeia_kodika(Path(__file__).parent.glob("*.py")), *PARAGOGOI]
    systima = f"{sys.version}|{ifcopenshell.version}|{np.__version__}|{shapely.__version__}|{shapely.geos_version}"
    return _h(systima.encode(), *(p.read_bytes().replace(b"\r\n", b"\n") for p in arxeia))


def kleidi(*meri: Any) -> str:
    return _h(ekdosi_kodika().encode(), json.dumps(meri, sort_keys=True, ensure_ascii=False).encode())


def _onoma_glb(onoma: str, orofos: dict[str, Any]) -> str:
    return f"{onoma}_{orofos['id']}.glb"


def pare_ktirio(apothiki: Path, k: str, onoma: str, exodos: Path) -> dict[str, Any] | None:
    """Το έτοιμο κτίριο: τα GLB του γράφονται στο `exodos` με το τωρινό όνομα. None αν λείπει ή χάλασε."""
    p = apothiki / "ktiria" / k
    try:
        eggrafi = json.loads((p / _EGGRAFI).read_bytes())
        d: dict[str, Any] = json.loads(eggrafi["ktirio"])
        if _h(eggrafi["ktirio"].encode()) != eggrafi["athroisma"]:
            return None
        glb = {o["id"]: (p / f"{o['id']}.glb").read_bytes() for o in d["orofoi"]}
        if any(hashlib.sha256(glb[o["id"]]).hexdigest() != o["sha256"] for o in d["orofoi"]):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    for o in d["orofoi"]:
        o["arxeio"] = _onoma_glb(onoma, o)
        (exodos / o["arxeio"]).write_bytes(glb[o["id"]])
    _xrisimopoiithike(p)
    return {**d, "ktirio": onoma}


def fylaxe_ktirio(apothiki: Path, k: str, d: dict[str, Any], exodos: Path) -> None:
    """Κρατά το κτίριο που μόλις βγήκε. Αποθήκη που δεν γράφεται δεν σταματά το πακέτο."""
    ktiria = apothiki / "ktiria"
    with contextlib.suppress(OSError):
        ktiria.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ktiria, prefix="_") as t:
            neo = Path(t) / "k"
            neo.mkdir()
            for o in d["orofoi"]:
                shutil.copyfile(exodos / o["arxeio"], neo / f"{o['id']}.glb")
            s = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
            (neo / _EGGRAFI).write_text(
                json.dumps({"athroisma": _h(s.encode()), "ktirio": s}, ensure_ascii=False), encoding="utf-8"
            )
            shutil.rmtree(ktiria / k, ignore_errors=True)
            neo.rename(ktiria / k)
        _katharise(ktiria)


def _xrisimopoiithike(p: Path) -> None:
    """Η ημερομηνία του φακέλου γίνεται η τελευταία χρήση του: με αυτή διαλέγεται ό,τι μένει."""
    with contextlib.suppress(OSError):
        os.utime(p)


def _katharise(ktiria: Path) -> None:
    ola = sorted((p for p in ktiria.iterdir() if not p.name.startswith("_")), key=lambda p: -p.stat().st_mtime)
    for p in ola[KRATA_KTIRIA:]:
        shutil.rmtree(p, ignore_errors=True)


def _athroismeno(d: Any) -> str:
    s = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    return json.dumps({"athroisma": _h(s.encode()), "d": s}, ensure_ascii=False)


def _fakelos_simeion(apothiki: Path) -> Path:
    return apothiki / "simeia" / ekdosi_kodika()[:16]


def pare_simeio(apothiki: Path | None, k: str) -> tuple[Any, bool, str | None] | None:
    """Η σύγκριση ενός στοιχείου: (σημείο, ίδιο σχήμα, γιατί δεν μετρήθηκε). None αν λείπει ή χάλασε."""
    if apothiki is None:
        return None
    try:
        eggrafi = json.loads((_fakelos_simeion(apothiki) / k[:2] / f"{k}.json").read_bytes())
        if _h(eggrafi["d"].encode()) != eggrafi["athroisma"]:
            return None
        simeio, idio, logos = json.loads(eggrafi["d"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    _xrisimopoiithike(_fakelos_simeion(apothiki))
    return simeio, bool(idio), logos


def fylaxe_simeio(apothiki: Path | None, k: str, simeio: Any, idio: bool, logos: str | None) -> None:
    """Κρατά τη σύγκριση ενός στοιχείου μόλις βγει: διακοπή μετά δεν τη χάνει."""
    if apothiki is None:
        return
    fakelos = _fakelos_simeion(apothiki)
    with contextlib.suppress(OSError):
        if not fakelos.is_dir():
            fakelos.mkdir(parents=True, exist_ok=True)
            _katharise_ekdoseis(fakelos)
            _katharise_plegmata(apothiki / "plegmata")
        _xrisimopoiithike(fakelos)
        (fakelos / k[:2]).mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=fakelos / k[:2], suffix=".tmp", delete=False) as x:
            x.write(_athroismeno([simeio, idio, logos]))
        Path(x.name).replace(fakelos / k[:2] / f"{k}.json")


def _katharise_ekdoseis(torini: Path) -> None:
    """Μένουν η τωρινή έκδοση του κώδικα και οι πιο πρόσφατες άλλες, ως `KRATA_EKDOSEIS` μαζί. Σκόρπια αρχεία σβήνονται.

    Τρέχει όταν ανοίγει ο φάκελος μιας έκδοσης. Ό,τι δεν σβήνεται μένει για την επόμενη φορά."""
    alles: list[tuple[float, Path]] = []
    with contextlib.suppress(OSError):
        for p in torini.parent.iterdir():
            with contextlib.suppress(OSError):
                if p == torini:
                    continue
                if p.is_dir():
                    alles.append((p.stat().st_mtime, p))
                else:
                    p.unlink()
    for _, p in sorted(alles, reverse=True)[max(KRATA_EKDOSEIS - 1, 0) :]:
        shutil.rmtree(p, ignore_errors=True)


def katalixi_plegmatos() -> str:
    """Τέλος του κλειδιού κάθε πλέγματος. Το `MORFI` μέσα: ίδιο αποτύπωμα άλλης μορφής μπορεί να σημαίνει άλλο σχήμα."""
    return f"_{apotypoma.MORFI}_{ifcopenshell.version}"


def _katharise_plegmata(plegmata: Path) -> None:
    """Πλέγματα άλλης μορφής ή άλλης έκδοσης ifcopenshell δεν διαβάζονται ποτέ ξανά: σβήνονται."""
    with contextlib.suppress(OSError):
        for p in plegmata.glob("*.npy"):
            if not p.stem.endswith(katalixi_plegmatos()):
                with contextlib.suppress(OSError):
                    p.unlink()


def pare_plegma(apothiki: Path | None, k: str) -> NDArray[np.float64] | None:
    if apothiki is None:
        return None
    try:
        t: NDArray[np.float64] = np.load(apothiki / "plegmata" / f"{k}.npy", allow_pickle=False)
    except (OSError, ValueError):
        return None
    return t if t.ndim == 3 and t.shape[1:] == (3, 3) else None


def fylaxe_plegma(apothiki: Path | None, k: str, t: NDArray[np.float64]) -> None:
    if apothiki is None:
        return
    p = apothiki / "plegmata" / f"{k}.npy"
    with contextlib.suppress(OSError):
        p.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=p.parent, suffix=".tmp", delete=False) as x:
            np.save(x, t, allow_pickle=False)
        Path(x.name).replace(p)
