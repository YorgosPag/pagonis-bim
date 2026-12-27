"""Όλα τα φύλλα ενός πακέτου σχεδίων σε DXF, και η λίστα τους (ΣΧΕΔ-02, ADR-0017).

Η λίστα (lista.json) λέει για κάθε φύλλο από ποιο SVG βγήκε (`svg_sha256_dxf`) και με ποιο ζωντανό ταιριάζει σήμερα
(`svg_sha256`). Στο επόμενο τρέξιμο ξαναβγαίνουν μόνο όσα άλλαξαν: άλλο αποτύπωμα σχεδίου (`apotypoma`), ή νέα έκδοση
του προγράμματος και δεν υπάρχει ακόμη DWG που πέρασε τον έλεγχο. Φύλλο χωρίς ημερολόγιο που να είναι του ίδιου SVG
μένει έξω, με την αιτία.
Ο φάκελος έχει μόνο ό,τι ισχύει: τα αρχεία φύλλου που άλλαξε ή έφυγε από το πακέτο σβήνονται, και το DWG μπαίνει σε
αυτόν μόνο αφού περάσει τον έλεγχο.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError

from . import idiotites
from .dxf import ftiaxe
from .elegxos import elegxos, simeioseis, synopsi
from .imerologio import LathosImerologiou, diavase
from .pigi import orato, tairiase

INDEX, LISTA = "sxedia_index.json", "lista.json"
EKDOSI = 2  # ανεβαίνει όταν αλλάζει ο τρόπος που γράφεται το DXF: ξαναβγαίνουν όσα δεν έχουν ελεγμένο DWG


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fylla(paketo: Path, eidi: Iterable[str]) -> list[dict[str, Any]]:
    """Τα σχεδιασμένα φύλλα του πακέτου. Κάθε SVG πρέπει να είναι αυτό που λέει το ευρετήριο."""
    eggrafes = json.loads((paketo / INDEX).read_text(encoding="utf-8"))
    F = [s for s in eggrafes["sxedia"] if s.get("arxeio") and s["eidos"] in set(eidi)]
    for s in F:
        if sha((paketo / s["arxeio"]).read_bytes()) != s["sha256"]:
            raise ValueError(f"το {s['arxeio']} δεν είναι αυτό που γράφει το ευρετήριο")
    onomata = [onoma(s) for s in F]
    if len(set(onomata)) != len(onomata):
        raise ValueError("δύο φύλλα έχουν τον ίδιο κωδικό και την ίδια αναθεώρηση")
    return F


def onoma(s: dict[str, Any]) -> str:
    return f"{s['kodikos']}_{s['anatheorisi']}"


def imerologio(svg: str, fakeloi: Iterable[Path], onomata: Iterable[str]) -> tuple[dict[str, Any] | None, str]:
    """(το ημερολόγιο αυτού του SVG, γιατί όχι). Ψάχνει με όποιο όνομα έχει το φύλλο και δέχεται μόνο ίδιο σχέδιο."""
    aitia, vrethike = "δεν υπάρχει ημερολόγιο", 0
    for f in fakeloi:
        for n in dict.fromkeys(onomata):
            p = f / f"{n}.json"
            if not p.exists():
                continue
            try:
                j, diafores = tairiase(diavase(p), svg)
            except (LathosImerologiou, json.JSONDecodeError) as e:
                j, diafores = {}, [str(e)]
            if not diafores:
                return j, ""
            vrethike += 1
            aitia = f"{vrethike} ημερολόγια, κανένα δεν είναι του ζωντανού SVG: {diafores[0]}"
    return None, aitia


def diavase_lista(fakelos: Path) -> dict[str, Any]:
    p = fakelos / LISTA
    lista: dict[str, Any] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"v": 1, "fylla": {}}
    return lista


def grapse_lista(fakelos: Path, lista: dict[str, Any]) -> None:
    p = fakelos / (LISTA + ".tmp")
    p.write_text(json.dumps(lista, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    p.replace(fakelos / LISTA)


def _vgale_palio(fakelos: Path, lista: dict[str, Any], kleidi: str) -> None:
    """Σβήνει από τη λίστα και από τον φάκελο το φύλλο που δεν ισχύει πια, μόνο τα δικά του αρχεία."""
    e = lista["fylla"].pop(kleidi, None)
    if e is None:
        return
    n = Path(e["dxf"]).stem
    for p in (Path("DXF") / f"{n}.dxf", Path("IMEROLOGIA") / f"{n}.json", Path("DWG") / f"{n}.dwg"):
        (fakelos / p).unlink(missing_ok=True)
    grapse_lista(fakelos, lista)


def apotypoma(j: dict[str, Any], s: dict[str, Any], svg: bytes, symvola: dict[str, Any]) -> str:
    """sha256 όσων κάνουν το σχέδιο: ημερολόγιο, στοιχεία πινακίδας, σύμβολα, και ό,τι ζωγραφίζει το SVG. Μένουν έξω
    μόνο το όνομα του αρχείου SVG και το sha256 του. Χωρίς στρογγύλεμα: στην αμφιβολία το σχέδιο είναι άλλο."""
    eikones = {q["arxeio"] for q in j["stoixeia"] if q["e"] == "eikona"}
    ola = {
        "imerologio": {k: v for k, v in j.items() if k != "svg"},
        "stoixeia": {k: v for k, v in idiotites(s, svg).items() if k != "SVG sha256"},
        "symvola": {a: symvola.get(a) for a in eikones},
        "svg": orato(svg.decode("utf-8")),
    }
    return sha(json.dumps(ola, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _idio_sxedio(
    e: dict[str, Any], s: dict[str, Any], svg: bytes, neo: dict[str, Any] | None, fakelos: Path, symvola: dict[str, Any]
) -> bool:
    """Το αρχείο της λίστας είναι του σημερινού φύλλου; `neo`: το ημερολόγιο του σημερινού SVG, αν αυτό άλλαξε. Χωρίς το
    ημερολόγιο από το οποίο βγήκε το αρχείο, η απάντηση είναι όχι."""
    try:
        palio = diavase(fakelos / "IMEROLOGIA" / f"{Path(e['dxf']).stem}.json")
    except (OSError, LathosImerologiou, json.JSONDecodeError):
        return False
    return all(apotypoma(j, s, svg, symvola) == e.get("apotypoma") for j in (palio, neo) if j is not None)


def _akeraio(e: dict[str, Any], fakelos: Path) -> bool:
    """Ισχύει μόνο ό,τι υπάρχει και στον φάκελο: λίστα που ήρθε χωρίς τα αρχεία της δεν είναι παράδοση."""
    arxeia = [(fakelos / "DXF" / e["dxf"], e["dxf_sha256"])]
    if e["dwg"]:
        arxeia.append((fakelos / "DWG" / e["dwg"]["arxeio"], e["dwg"]["sha256"]))
    elif e["ekdosi"] != EKDOSI:
        return False
    return all(p.exists() and sha(p.read_bytes()) == apo for p, apo in arxeia)


def vgale(
    paketo: Path,
    fakelos: Path,
    imerologia: list[Path],
    symvola: dict[str, Any],
    eidi: Iterable[str],
    pes: Callable[[str], None],
    mono: set[str] | None = None,
    ola: bool = False,
) -> tuple[list[str], dict[str, str]]:
    """(τα DXF που βγήκαν τώρα, φύλλο → γιατί έμεινε έξω). Κάθε DXF έχει περάσει τον έλεγχο πριν γραφτεί στη λίστα."""
    (fakelos / "DXF").mkdir(parents=True, exist_ok=True)
    (fakelos / "IMEROLOGIA").mkdir(exist_ok=True)
    lista = diavase_lista(fakelos)
    nea, exo = [], {}
    F = fylla(paketo, eidi)
    if mono is None:
        for kleidi in sorted(lista["fylla"].keys() - {s["id"] for s in F}):
            _vgale_palio(fakelos, lista, kleidi)
    for s in F:
        n = onoma(s)
        dxf = fakelos / "DXF" / f"{n}.dxf"
        if mono and s["id"] not in mono:
            continue
        svg, e = (paketo / s["arxeio"]).read_bytes(), lista["fylla"].get(s["id"])
        ypopsifio = e is not None and not ola and _akeraio(e, fakelos)
        if e and ypopsifio and e["svg_sha256"] == s["sha256"] and _idio_sxedio(e, s, svg, None, fakelos, symvola):
            continue
        j, aitia = imerologio(svg.decode("utf-8"), imerologia, (Path(s["arxeio"]).stem, s["id"], f"l-{s['kodikos']}"))
        if e and ypopsifio and j is not None and _idio_sxedio(e, s, svg, j, fakelos, symvola):
            e["svg_sha256"] = s["sha256"]
            grapse_lista(fakelos, lista)
            pes(f"= {n}: άλλο SVG, ίδιο σχέδιο, το αρχείο μένει")
            continue
        _vgale_palio(fakelos, lista, s["id"])
        if j is None:
            exo[n] = aitia
            pes(f"✗ {n}: {aitia}")
            continue
        try:
            d, _ = ftiaxe({**j, "kodikos": s["kodikos"]}, symvola, idiotites(s, svg))
            audit = d.audit()
            lathi = [m.message for m in [*audit.errors, *audit.fixes]] + elegxos(j, d, d)
        except (ValueError, KeyError) as x:
            lathi = [str(x)]
        if lathi:
            exo[n] = f"{len(lathi)} λάθη: {lathi[0]}"
            pes(f"✗ {n}: {' | '.join(lathi[:3])}")
            continue
        d.saveas(dxf)
        simeia = simeioseis(d)
        (fakelos / "IMEROLOGIA" / f"{n}.json").write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
        lista["fylla"][s["id"]] = {
            "kodikos": s["kodikos"],
            "anatheorisi": s["anatheorisi"],
            "onoma": s["onoma"],
            "svg_sha256": s["sha256"],
            "svg_sha256_dxf": s["sha256"],
            "apotypoma": apotypoma(j, s, svg, symvola),
            "ekdosi": EKDOSI,
            "dxf": dxf.name,
            "dxf_sha256": sha(dxf.read_bytes()),
            "simeioseis": simeia,
            "dwg": None,
        }
        grapse_lista(fakelos, lista)
        nea.append(n)
        pes(f"✓ {n}" + "".join(f"\n    · {t}" for t in simeia))
    return nea, exo


def elegxe_dwg(fakelos: Path, exodos: Path, pes: Callable[[str], None]) -> tuple[int, dict[str, str]]:
    """Για κάθε DXF της λίστας που πέρασε από το CAD: ο έλεγχος στο DXF που ξαναβγήκε από το DWG. Μόνο ό,τι περνά
    γράφεται στη λίστα ως DWG, με το αποτύπωμά του, και αντιγράφεται στο DWG/ του φακέλου."""
    lista = diavase_lista(fakelos)
    perasan, exo = 0, {}
    for e in lista["fylla"].values():
        n = Path(e["dxf"]).stem
        dwg, rt = exodos / "DWG" / f"{n}.dwg", exodos / "RT" / f"{n}.dxf"
        if not dwg.exists() or not rt.exists():
            continue
        periexomeno = dwg.read_bytes()
        apo, stoxos = sha(periexomeno), fakelos / "DWG" / dwg.name
        if e["dwg"] and e["dwg"]["sha256"] == apo and stoxos.exists():
            continue
        try:
            j = diavase(fakelos / "IMEROLOGIA" / f"{n}.json")
            d = readfile(rt)
            lathi = elegxos(j, readfile(fakelos / "DXF" / e["dxf"]), d)
        except (OSError, ValueError, DXFError) as x:
            lathi = [str(x)]
        if lathi:
            exo[n] = f"{len(lathi)} λάθη: {lathi[0]}"
            pes(f"✗ {n}: {' | '.join(lathi[:4])}")
            continue
        s = synopsi(j, d)
        stoxos.parent.mkdir(exist_ok=True)
        stoxos.write_bytes(periexomeno)
        e["dwg"] = {
            "arxeio": dwg.name,
            "sha256": apo,
            "bytes": len(periexomeno),
            "keimena": s["keimena"],
            "diastaseis": len(s["diastaseis"]),
        }
        grapse_lista(fakelos, lista)
        perasan += 1
        pes(f"✓ {n} · {s['keimena']} κείμενα · {len(s['diastaseis'])} διαστάσεις")
    return perasan, exo
