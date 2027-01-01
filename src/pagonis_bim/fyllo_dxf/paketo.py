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
import re
import shutil
from collections import Counter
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
EIDI = ("leptomereia", "kataskevi")  # όσα είδη βγαίνουν όταν δεν ζητηθεί άλλο
EKDOSI = 4  # ανεβαίνει όταν αλλάζει ο τρόπος που γράφεται το DXF: ξαναβγαίνουν όσα δεν έχουν ελεγμένο DWG

YPOGRAFI_DWG = b"AC1032"  # AutoCAD 2018


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def euretirio(paketo: Path) -> list[dict[str, Any]]:
    """Όλες οι εγγραφές του ευρετηρίου. Άδειο ευρετήριο ή δύο εγγραφές με το ίδιο id δεν είναι πακέτο."""
    eggrafes: list[dict[str, Any]] = json.loads((paketo / INDEX).read_text(encoding="utf-8"))["sxedia"]
    if not eggrafes:
        raise ValueError(f"το {INDEX} δεν έχει κανένα σχέδιο")
    dipla = [i for i, n in Counter(s["id"] for s in eggrafes).items() if n > 1]
    if dipla:
        raise ValueError(f"το ευρετήριο έχει δύο φορές το id {dipla[0]}")
    return eggrafes


def fylla(paketo: Path, eidi: Iterable[str] | None = None) -> list[dict[str, Any]]:
    """Τα σχεδιασμένα φύλλα του πακέτου. Κάθε SVG πρέπει να είναι αυτό που λέει το ευρετήριο, και κάθε όνομα αρχείου να
    μένει μέσα στον φάκελο και να είναι ένα, και στα Windows που δεν ξεχωρίζουν πεζά από κεφαλαία."""
    eggrafes = euretirio(paketo)
    if eidi is not None:
        eidi = set(eidi)
        agnosta = eidi - {s["eidos"] for s in eggrafes}
        if agnosta or not eidi:
            raise ValueError(f"κανένα σχέδιο του ευρετηρίου δεν είναι είδους «{', '.join(sorted(agnosta))}»")
    F = [s for s in eggrafes if s.get("arxeio") and s["eidos"] in (eidi or EIDI)]
    for s in F:
        if not re.fullmatch(r"\w[\w.\-]*", onoma(s)) or ".." in onoma(s):
            raise ValueError(f"ο κωδικός με την αναθεώρηση «{onoma(s)}» δεν γίνεται όνομα αρχείου")
        if sha((paketo / s["arxeio"]).read_bytes()) != s["sha256"]:
            raise ValueError(f"το {s['arxeio']} δεν είναι αυτό που γράφει το ευρετήριο")
    onomata = [onoma(s).casefold() for s in F]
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


def _vgale_palio(fakelos: Path, lista: dict[str, Any], kleidi: str, pes: Callable[[str], None]) -> None:
    """Σβήνει από τη λίστα και από τον φάκελο το φύλλο που δεν ισχύει πια, μόνο τα δικά του αρχεία, και το λέει.
    Αν άλλο φύλλο της λίστας έχει το ίδιο όνομα, τα αρχεία είναι πια εκείνου και μένουν, εκτός από DWG που δεν έχει."""
    e = lista["fylla"].pop(kleidi, None)
    if e is None:
        return
    n = Path(e["dxf"]).stem
    idio_onoma = [q for q in lista["fylla"].values() if q["dxf"].casefold() == e["dxf"].casefold()]
    menei_dwg = any(q["dwg"] for q in idio_onoma)
    if idio_onoma:
        ti = "έφυγε από τη λίστα, τα αρχεία μένουν: τα έχει άλλο φύλλο με το ίδιο όνομα"
        ti += "· σβήστηκε μόνο το παλιό ελεγμένο DWG" if e["dwg"] and not menei_dwg else ""
    else:
        ti = "σβήστηκε" + (" μαζί με το ελεγμένο DWG" if e["dwg"] else "")
    pes(f"− {n}: δεν ισχύει πια, {ti}")
    if not idio_onoma:
        (fakelos / "DXF" / f"{n}.dxf").unlink(missing_ok=True)
        (fakelos / "IMEROLOGIA" / f"{n}.json").unlink(missing_ok=True)
    if not menei_dwg:
        (fakelos / "DWG" / f"{n}.dwg").unlink(missing_ok=True)
    grapse_lista(fakelos, lista)


def _efygan(
    lista: dict[str, Any], eggrafes: list[dict[str, Any]], eidi: set[str], pes: Callable[[str], None]
) -> list[str]:
    """Τα φύλλα της λίστας που αποσύρθηκαν: έφυγαν από το ευρετήριο, έμειναν χωρίς αρχείο, ή πήραν είδος που δεν
    παραδίδεται. Είδος έξω από τα `EIDI` παραδίδεται όταν ζητείται τώρα, ή όταν με αυτό βγήκε το φύλλο.
    Παλιά λίστα δεν γράφει με ποιο είδος βγήκε: τότε το φύλλο μένει, και το λέει."""
    menoun = set()
    for s in eggrafes:
        e = lista["fylla"].get(s["id"])
        if e is None or not s.get("arxeio"):
            continue
        if s["eidos"] in {*EIDI, *eidi, e.get("eidos")}:
            menoun.add(s["id"])
        elif "eidos" not in e:
            menoun.add(s["id"])
            pes(
                f"· {Path(e['dxf']).stem}: η λίστα δεν γράφει με ποιο είδος βγήκε, μένει όπως είναι. "
                f"Αν παραδίδεται ακόμη, ζήτησέ το με --eidi {s['eidos']}"
            )
    return sorted(lista["fylla"].keys() - menoun)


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


def _isxyei(
    e: dict[str, Any] | None,
    s: dict[str, Any],
    svg: bytes,
    neo: dict[str, Any] | None,
    fakelos: Path,
    symvola: dict[str, Any],
) -> bool:
    """Το αρχείο της λίστας είναι του σημερινού φύλλου; `neo`: το ημερολόγιο που δόθηκε τώρα. Χωρίς νέο, το παλιό αρκεί
    μόνο όσο το SVG είναι το ίδιο. Χωρίς το ημερολόγιο από το οποίο βγήκε το αρχείο, η απάντηση είναι όχι."""
    if e is None or not _akeraio(e, fakelos) or (neo is None and e["svg_sha256"] != s["sha256"]):
        return False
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


def _ftiaxe_ena(
    s: dict[str, Any], svg: bytes, j: dict[str, Any], symvola: dict[str, Any], proxeira: Path
) -> tuple[dict[str, Any] | None, str]:
    """(η εγγραφή του για τη λίστα, γιατί όχι). Τα αρχεία γράφονται σε πρόχειρο φάκελο, αφού περάσουν τον έλεγχο."""
    n, apo = onoma(s), apotypoma(j, s, svg, symvola)
    # η έκδοση και το αποτύπωμα μπαίνουν στο αρχείο: DWG από άλλο DXF δεν περνά για DWG αυτού
    idiot = {**idiotites(s, svg), "Apotypoma": f"{EKDOSI}:{apo}"}
    try:
        d, anafora = ftiaxe({**j, "kodikos": s["kodikos"]}, symvola, idiot)
        lathi = [f"λείπει το διανυσματικό σύμβολο για την εικόνα {t}" for t in anafora.eikones_pou_leipoun]
        if not lathi:
            audit = d.audit()
            lathi = [m.message for m in [*audit.errors, *audit.fixes]] + elegxos(j, d, d)
    except (ValueError, KeyError) as x:
        lathi = [str(x)]
    if lathi:
        return None, " | ".join([f"{len(lathi)} λάθη: {lathi[0]}", *lathi[1:3]])
    d.saveas(proxeira / f"{n}.dxf")
    (proxeira / f"{n}.json").write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    return {
        "kodikos": s["kodikos"],
        "anatheorisi": s["anatheorisi"],
        "onoma": s["onoma"],
        "eidos": s["eidos"],
        "svg_sha256": s["sha256"],
        "svg_sha256_dxf": s["sha256"],
        "apotypoma": apo,
        "ekdosi": EKDOSI,
        "dxf": f"{n}.dxf",
        "dxf_sha256": sha((proxeira / f"{n}.dxf").read_bytes()),
        "simeioseis": sorted([*simeioseis(d), *anafora.simeioseis_diataxis]),
        "dwg": None,
    }, ""


def vgale(
    paketo: Path,
    fakelos: Path,
    imerologia: list[Path],
    symvola: dict[str, Any],
    eidi: Iterable[str] | None,
    pes: Callable[[str], None],
    mono: set[str] | None = None,
    ola: bool = False,
) -> tuple[list[str], dict[str, str]]:
    """(τα DXF που βγήκαν τώρα, φύλλο → γιατί έμεινε έξω). Πρώτα βγαίνουν και ελέγχονται όλα τα νέα, μετά σβήνονται τα
    παλιά, και τελευταία μπαίνουν τα νέα: ό,τι ισχύει δεν χάνεται επειδή κάτι άλλο δεν βγήκε."""
    eidi = None if eidi is None else set(eidi)
    F = fylla(paketo, eidi)
    lista = diavase_lista(fakelos)
    proxeira = fakelos / "_PROXEIRA"
    shutil.rmtree(proxeira, ignore_errors=True)
    for f in (fakelos / "DXF", fakelos / "IMEROLOGIA", proxeira):
        f.mkdir(parents=True, exist_ok=True)
    nea: dict[str, dict[str, Any]] = {}
    exo: dict[str, str] = {}
    palia: list[str] = []
    if mono is None:
        palia = _efygan(lista, euretirio(paketo), set(eidi or ()), pes)
    for s in F:
        if mono and s["id"] not in mono:
            continue
        n, svg, e = onoma(s), (paketo / s["arxeio"]).read_bytes(), lista["fylla"].get(s["id"])
        onomata = (Path(s["arxeio"]).stem, s["id"], f"l-{s['kodikos']}")
        j, aitia = imerologio(svg.decode("utf-8"), imerologia, onomata)
        isxyei = _isxyei(e, s, svg, j, fakelos, symvola)
        if e is not None and isxyei and ("eidos" not in e or not {e["eidos"], s["eidos"]} <= set(EIDI)):
            e["eidos"] = s["eidos"]
        if isxyei and not ola:
            assert e is not None
            if e["svg_sha256"] != s["sha256"]:
                e["svg_sha256"] = s["sha256"]
                pes(f"= {n}: άλλο SVG, ίδιο σχέδιο, το αρχείο μένει")
            continue
        eggrafi = None
        if j is not None:
            eggrafi, aitia = _ftiaxe_ena(s, svg, j, symvola, proxeira)
        if eggrafi is not None:
            nea[s["id"]] = eggrafi
            palia.append(s["id"])
            continue
        exo[n] = aitia
        pes(f"✗ {n}: {aitia}" + (" (μένει ό,τι ίσχυε)" if isxyei else ""))
        if not isxyei:
            palia.append(s["id"])
    for kleidi in palia:
        _vgale_palio(fakelos, lista, kleidi, pes)
    for kleidi, eggrafi in nea.items():
        n = Path(eggrafi["dxf"]).stem
        (proxeira / f"{n}.dxf").replace(fakelos / "DXF" / f"{n}.dxf")
        (proxeira / f"{n}.json").replace(fakelos / "IMEROLOGIA" / f"{n}.json")
        lista["fylla"][kleidi] = eggrafi
        pes(f"✓ {n}" + "".join(f"\n    · {t}" for t in eggrafi["simeioseis"]))
    grapse_lista(fakelos, lista)
    shutil.rmtree(proxeira, ignore_errors=True)
    return [Path(q["dxf"]).stem for q in nea.values()], exo


def elegxe_dwg(fakelos: Path, exodos: Path, pes: Callable[[str], None]) -> tuple[int, dict[str, str]]:
    """Για κάθε DXF της λίστας που πέρασε από το CAD: ο έλεγχος στο DXF που ξαναβγήκε από το DWG. Μόνο ό,τι περνά
    γράφεται στη λίστα ως DWG, με το αποτύπωμά του, και αντιγράφεται στο DWG/ του φακέλου."""
    if not (exodos / "DWG").is_dir() or not (exodos / "RT").is_dir():
        raise ValueError(f"το {exodos} δεν έχει DWG/ και RT/")
    lista = diavase_lista(fakelos)
    perasan, exo = 0, {}
    for e in lista["fylla"].values():
        n = Path(e["dxf"]).stem
        dwg, rt = exodos / "DWG" / f"{n}.dwg", exodos / "RT" / f"{n}.dxf"
        if not dwg.exists() and not rt.exists():
            continue
        if not dwg.exists() or not rt.exists():
            exo[n] = f"λείπει το {'DWG' if rt.exists() else 'RT'}: η μετατροπή δεν τελείωσε"
            pes(f"✗ {n}: {exo[n]}")
            continue
        periexomeno = dwg.read_bytes()
        apo, stoxos = sha(periexomeno), fakelos / "DWG" / dwg.name
        if e["dwg"] and e["dwg"]["sha256"] == apo and stoxos.exists():
            continue
        try:
            j = diavase(fakelos / "IMEROLOGIA" / f"{n}.json")
            if not periexomeno.startswith(YPOGRAFI_DWG):
                raise ValueError("το DWG δεν είναι αρχείο AutoCAD 2018")
            if sha(rt.read_bytes()) == e["dxf_sha256"]:
                raise ValueError("το RT είναι το ίδιο το DXF που δόθηκε: δεν το έγραψε CAD")
            d = readfile(rt)
            lathi = elegxos(j, readfile(fakelos / "DXF" / e["dxf"]), d, apo_cad=True)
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
    menoun = [Path(e["dxf"]).stem for e in lista["fylla"].values() if not e["dwg"] and Path(e["dxf"]).stem not in exo]
    if menoun:
        pes(f"· χωρίς DWG ακόμη: {len(menoun)} ({', '.join(menoun[:5])}{' …' if len(menoun) > 5 else ''})")
    return perasan, exo
