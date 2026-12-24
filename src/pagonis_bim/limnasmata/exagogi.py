"""ΛΙΜ-01: κλίση και λιμνάσματα στις εκτεθειμένες (IsExternal) επιφάνειες του IFC.

Για κάθε στοιχείο παίρνονται τα τρίγωνα της πάνω επιφάνειας (κλίση < 45°, κόσμος, μέτρα).
- «klisi»: τρίγωνα με κλίση μικρότερη από την ελάχιστη (εμβαδό και μέση κλίση).
- «limnasma»: ομάδα τριγώνων (ίδιο ύψος) απ' όπου το νερό δεν βρίσκει έξοδο: ούτε χαμηλότερο γειτονικό τρίγωνο,
  ούτε ελεύθερη ακμή (ακμή χωρίς γειτονικό τρίγωνο ή με επιφάνεια που πέφτει προς τα κάτω = στάξιμο),
  ούτε σχάρα / σιφώνι (IfcWasteTerminal) στο ύψος και πάνω στην ομάδα (όχι απλώς στην ίδια κάτοψη).
  Ακμή με επιφάνεια που ανεβαίνει (στηθαίο) είναι κλειστή.
Το «vathos_mm» είναι ΑΝΩ ΟΡΙΟ: από το χαμηλότερο τρίγωνο ως την κορυφή του χαμηλότερου στηθαίου.
Ύψος σχάρας: το πάνω όριο της γεωμετρίας της (κόσμος)· χωρίς γεωμετρία, η αρχή του ObjectPlacement.
Όριο: στηθαία που είναι ξεχωριστά στοιχεία δεν φαίνονται από το στοιχείο της πλάκας (ελεύθερη ακμή).
«Εκτεθειμένο» (σχήμα 3): `IsExternal = TRUE`, ή, όταν το μοντέλο δεν έχει καθόλου IsExternal (ή με «ouranos»),
τα πάνω τρίγωνα που βρέχονται έστω και εν μέρει (`ouranos.py`, δείγματα ≤ 0,25 μ.), μαζί με τα μη πάνω τρίγωνα
του στοιχείου. Σκεπασμένο τρίγωνο ανοιχτό προς τα έξω (σκεπαστός εξώστης) μένει (πλάγια βροχή, σχήμα 4)· η πέργκολα
δεν σκεπάζει (απόφαση 21/12/2026, #88). Η άκρη προς εντελώς σκεπασμένο και κλειστό τρίγωνο λογίζεται ελεύθερη· η σκίαση
ανά στοιχείο γράφεται στο «skiasi».
Ίδιο IFC ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης).
"""

from __future__ import annotations

import hashlib
import json
import math
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
from jsonschema import Draft202012Validator

from ..plegma import plegmata as plegmata_ifc
from ..plegma import trigona as trigona_ifc
from .ouranos import PLAGIA_APOSTASI_M, PLAGIA_KATEYTHYNSEIS, PLAGIA_VIMA_M, PLAGIA_YPSOS_M

EKDOSI_SXHMATOS = 4
PROSARMOGEAS = "pagonis_bim.limnasmata 4.0"
ARXEIO = "limnasmata.json"
SXHMA = "limnasmata.schema.json"
ANOXI_KLISIS_PCT = 1e-6  # ανοχή κινητής υποδιαστολής: κλίση ακριβώς στο όριο (π.χ. 2,0 %) δεν είναι εύρημα
ELAXISTI_KLISI_PCT = 2.0  # Κ-105 σημ. 1: ρύσεις ≥ 2 % στη μελέτη (DIN 18531, Flachdachrichtlinie §2.2)
PIGI_KLISIS = "Κ-105 σημ. 1 · DIN 18531 / Flachdachrichtlinie §2.2 (μελέτη ≥ 2 %· έργο ≥ 1:80 κατά BS 6229 §4.4)"
ORIO_GONIAS = 45.0
TROPOI_EKTETHIMENON = ("auto", "isexternal", "ouranos")
ELAXISTO_EKTETHIMENO_M2 = 0.01  # «ouranos»: στοιχείο με λιγότερη βρεγμένη πάνω επιφάνεια δεν ελέγχεται
_APAGOREYMENOS_FAKELOS = "public"
_ZEPS = 1e-7
# σχάρα / σιφώνι μετρά ως έξοδος μόνο στο ύψος της λίμνης: από APOLEIA_KATO κάτω ως APOLEIA_PANO πάνω (μέτρα),
# ώστε η σχάρα ενός ορόφου να μην «σβήνει» το λίμνασμα του εξώστη από πάνω
APOLEIA_KATO = 0.30
APOLEIA_PANO = 0.10
APOLEIA_APOSTASI = 0.15  # οριζόντια, από το πλησιέστερο τρίγωνο της λίμνης
_AKRIVEIA = 4  # δεκαδικά του μέτρου στο κλείδωμα κορυφών
# ΛΙΜ-01β (docs/limnasmata_apoxeteusi.md)
PIGI_APOXETEUSIS = (
    "DIN 1986-100 (Notentwässerung) · Flachdachrichtlinie (ZVDH): κλειστή επιφάνεια = 2 σημεία απορροής "
    "ή 1 + υπερχειλιστής· κλίση μακριά από το κτίριο· υπερχειλιστής κάτω από το κατώφλι"
)
TYPOI_YPERXEILISTI = frozenset({"OVERFLOW", "EMERGENCYOVERFLOW", "SCUPPER", "ΥΠΕΡΧΕΙΛΙΣΤΗΣ"})
YPERX_PANO = 0.50  # ο υπερχειλιστής είναι στο στηθαίο: ως 0,50 m πάνω από την επιφάνεια
YPERX_APOSTASI = 0.40  # και ως 0,40 m έξω από αυτήν σε κάτοψη (πάχος στηθαίου)
PORTA_APOSTASI = 0.30  # τρίγωνα ως 0,30 m από την πόρτα (κάτοψη) πρέπει να κατηφορίζουν μακριά της
PORTA_KATO = 0.05  # κατώφλι από 5 εκ. κάτω ως 30 εκ. πάνω από την επιφάνεια = η πόρτα βγαίνει σε αυτήν
PORTA_PANO = 0.30
# ΛΙΜ-01 (#88, απόφαση Γιώργου 21/12/2026): σκεπαστοί εξώστες αυτόματα από τη γεωμετρία (πλάγια βροχή, `ouranos.py`)·
# η πέργκολα είναι μερική κάλυψη: δεν σταματά τη βροχή, άρα δεν σκεπάζει. Αναγνώριση από Name / ObjectType / τύπο.
PERGOLA_LEXEIS = ("ΠΕΡΓΚΟΛ", "PERGOL")  # χωρίς πηγή: τμήμα λέξης, χωρίς τόνους, κεφαλαία
PIGI_PLAGIAS = (
    "Απόφαση Γιώργου 21/12/2026 (#88): σκεπαστοί εξώστες αυτόματα από τη γεωμετρία· πέργκολα = μερική κάλυψη· "
    "ύψος, απόσταση και κατευθύνσεις των ακτίνων χωρίς πηγή"
)
_KENA: dict[str, Any] = {"plithos_sxaron": None, "plithos_yperxeiliston": None, "porta": None, "ypsos_mm": None}
Trigono = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]


@dataclass(frozen=True)
class Porta:
    global_id: str
    z_katofli: float  # κάτω όριο της γεωμετρίας (m)
    orthogonio: tuple[float, float, float, float]  # κάτοψη: xmin, ymin, xmax, ymax (m)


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
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


def _se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode("utf-8")


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _kanonikos(t: Trigono) -> tuple[float, float, float]:
    """(nz, εμβαδό, zκέντρου) του τριγώνου· nz = z της μοναδιαίας καθέτου."""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    m = math.sqrt(nx * nx + ny * ny + nz * nz)
    if m < 1e-12:
        return 0.0, 0.0, (az + bz + cz) / 3
    return nz / m, m / 2, (az + bz + cz) / 3


def _kleidi(p: tuple[float, float, float]) -> tuple[float, float, float]:
    return (round(p[0], _AKRIVEIA) + 0.0, round(p[1], _AKRIVEIA) + 0.0, round(p[2], _AKRIVEIA) + 0.0)


@dataclass
class _Domi:
    """Το πλέγμα με κλειδωμένες κορυφές: πάνω τρίγωνα, ακμές, γειτονιές και τρίγωνα με ελεύθερη ακμή."""

    tr: list[Trigono]
    pliroforia: list[tuple[float, float, float]]
    pano: list[int]
    akmes: dict[tuple[Any, Any], list[int]]
    gitones: dict[int, set[int]]
    eleftheri: set[int]


def _domi(trigona: list[Trigono]) -> _Domi:
    cos_orio = math.cos(math.radians(ORIO_GONIAS))
    tr: list[Trigono] = [(_kleidi(t[0]), _kleidi(t[1]), _kleidi(t[2])) for t in trigona]
    pliroforia = [_kanonikos(t) for t in tr]
    pano = [i for i, (nz, e, _z) in enumerate(pliroforia) if e > 0 and nz >= cos_orio]
    pano_set = set(pano)
    akmes: dict[tuple[Any, Any], list[int]] = defaultdict(list)
    for i, t in enumerate(tr):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            akmes[tuple(sorted((t[a], t[b])))].append(i)  # type: ignore[index]
    gitones: dict[int, set[int]] = defaultdict(set)
    eleftheri: set[int] = set()
    for (p, q), lista in akmes.items():
        meso_z = (p[2] + q[2]) / 2
        for i in lista:
            if i not in pano_set:
                continue
            allo = [j for j in lista if j != i]
            if not allo:
                eleftheri.add(i)
                continue
            for j in allo:
                if j in pano_set:
                    gitones[i].add(j)
                elif pliroforia[j][2] < meso_z - _ZEPS:
                    eleftheri.add(i)  # η επιφάνεια δίπλα πέφτει προς τα κάτω = στάξιμο
    return _Domi(tr, pliroforia, pano, akmes, gitones, eleftheri)


def _klisi_pct(nz: float) -> float:
    return math.sqrt(max(0.0, 1 - nz**2)) / nz * 100


def analysi_trigonon(
    trigona: list[Trigono], elaxisti_klisi_pct: float, apoleies: list[tuple[float, float, float]]
) -> dict[str, Any]:
    """Καθαρή ανάλυση πλέγματος: {'klisi': {...}|None, 'limnasmata': [{...}]}. Μήκη σε μέτρα."""
    d = _domi(trigona)
    tr, pliroforia, pano, akmes, gitones, eleftheri = d.tr, d.pliroforia, d.pano, d.akmes, d.gitones, d.eleftheri
    if not pano:
        return {"klisi": None, "limnasmata": []}
    pano_set = set(pano)

    # κλίση
    xamili = [i for i in pano if _klisi_pct(pliroforia[i][0]) < elaxisti_klisi_pct - ANOXI_KLISIS_PCT]
    klisi = None
    if xamili:
        emvado = sum(pliroforia[i][1] * 1.0 for i in xamili)
        mesi = sum(_klisi_pct(pliroforia[i][0]) * pliroforia[i][1] for i in xamili) / emvado
        kentro = _kentro([tr[i] for i in xamili])
        klisi = {"klisi_pct": round(mesi, 3) + 0.0, "emvado_m2": round(emvado, 3), "thesi_m": kentro}

    # ομάδες ίδιου ύψους
    gonea = {i: i for i in pano}

    def riza(x: int) -> int:
        while gonea[x] != x:
            gonea[x] = gonea[gonea[x]]
            x = gonea[x]
        return x

    for i in pano:
        for j in gitones[i]:
            if abs(pliroforia[i][2] - pliroforia[j][2]) <= _ZEPS:
                gonea[riza(i)] = riza(j)
    omades: dict[int, list[int]] = defaultdict(list)
    for i in pano:
        omades[riza(i)].append(i)
    # ομάδες χωρίς έξοδο· όσες ακουμπούν σε κοινή κορυφή (λεκάνη κατά μήκος τοίχου) ενώνονται σε μία λίμνη
    kleistes: dict[int, list[int]] = {}
    for r in sorted(omades):
        mel = omades[r]
        z0 = pliroforia[mel[0]][2]
        exodos = any(i in eleftheri for i in mel) or any(
            pliroforia[j][2] < z0 - _ZEPS for i in mel for j in gitones[i] if riza(j) != r
        )
        if not exodos:
            kleistes[r] = mel
    lgonea = {r: r for r in kleistes}

    def lriza(x: int) -> int:
        while lgonea[x] != x:
            lgonea[x] = lgonea[lgonea[x]]
            x = lgonea[x]
        return x

    ana_korifi: dict[Any, int] = {}
    for r in sorted(kleistes):
        for i in kleistes[r]:
            for p in tr[i]:
                if p in ana_korifi:
                    lgonea[lriza(r)] = lriza(ana_korifi[p])
                else:
                    ana_korifi[p] = r
    limnes: dict[int, list[int]] = defaultdict(list)
    for r in sorted(kleistes):
        limnes[lriza(r)].extend(kleistes[r])
    limnasmata: list[dict[str, Any]] = []
    for r in sorted(limnes):
        mel = limnes[r]
        meloi = set(mel)
        z0 = min(pliroforia[i][2] for i in mel)
        zmax = max(p[2] for i in mel for p in tr[i])
        if any(
            z0 - APOLEIA_KATO <= z <= zmax + APOLEIA_PANO and any(_konta(x, y, tr[i]) for i in mel)
            for x, y, z in apoleies
        ):
            continue
        # βάθος = ανύψωση από το χαμηλότερο σημείο ως το χαμηλότερο χείλος (πάνω ακμή στηθαίου)·
        # αν δεν υπάρχει στηθαίο, ως το πλησιέστερο ψηλότερο τρίγωνο
        xeili = [
            max(c[2] for t in (tr[j],) for c in t)
            for (p, q), lista in akmes.items()
            if any(i in meloi for i in lista)
            for j in lista
            if j not in pano_set and pliroforia[j][2] > (p[2] + q[2]) / 2 + _ZEPS
        ]
        anodoi = [x - z0 for x in xeili] or [
            pliroforia[j][2] - z0 for i in mel for j in gitones[i] if j not in meloi and pliroforia[j][2] > z0
        ]
        limnasmata.append(
            {
                "emvado_m2": round(sum(pliroforia[i][1] for i in mel), 3),
                "vathos_mm": round(min(anodoi) * 1000, 1) + 0.0 if anodoi else None,
                "thesi_m": _kentro([tr[i] for i in mel]),
            }
        )
    limnasmata.sort(key=lambda d: (d["thesi_m"][2], d["thesi_m"][0], d["thesi_m"][1]))
    return {"klisi": klisi, "limnasmata": limnasmata}


def apoxeteusi_trigonon(
    trigona: list[Trigono],
    sxares: list[tuple[float, float, float]],
    yperxeilistes: list[tuple[float, float, float]],
    portes: list[Porta],
) -> list[dict[str, Any]]:
    """ΛΙΜ-01β (docs/limnasmata_apoxeteusi.md): ευρήματα «apoxeteusi», «pros_porta», «yperxeilistis_psila»."""
    d = _domi(trigona)
    tr, pl = d.tr, d.pliroforia
    gonea = {i: i for i in d.pano}

    def riza(x: int) -> int:
        while gonea[x] != x:
            gonea[x] = gonea[gonea[x]]
            x = gonea[x]
        return x

    for i in d.pano:
        for j in d.gitones[i]:
            gonea[riza(i)] = riza(j)
    synola: dict[int, list[int]] = defaultdict(list)
    for i in d.pano:
        synola[riza(i)].append(i)
    ap: list[dict[str, Any]] = []
    for r in sorted(synola):
        mel = synola[r]
        z0 = min(p[2] for i in mel for p in tr[i])
        z1 = max(p[2] for i in mel for p in tr[i])
        # οι πόρτες που βγαίνουν σε αυτή την επιφάνεια: κατώφλι στο ύψος της, τρίγωνα ως PORTA_APOSTASI σε κάτοψη
        pano_se: list[tuple[Porta, list[int]]] = []
        for po in portes:
            if z0 - PORTA_KATO <= po.z_katofli <= z1 + PORTA_PANO:
                kontina = [i for i in mel if _apostasi_trigonou(tr[i], po.orthogonio) <= PORTA_APOSTASI]
                if kontina:
                    pano_se.append((po, kontina))
        for po, kontina in pano_se:
            lathos = []
            for i in kontina:
                c = _kentro([tr[i]])
                ax, ay = _apo_orthogonio(c, po.orthogonio)
                m = math.hypot(ax, ay)
                if m < 1e-9:
                    continue
                nx, ny, nz = _kathetos(tr[i])  # (nx, ny) = φορά της κατηφόρας σε κάτοψη
                pros_ta_exo = (nx * ax + ny * ay) / m / nz * 100  # κλίση (%) κατά τη φορά «μακριά από την πόρτα»
                if pros_ta_exo <= ANOXI_KLISIS_PCT:
                    lathos.append((i, pros_ta_exo))
            if lathos:
                emv = sum(pl[i][1] for i, _ in lathos)
                ap.append(
                    _evrima(
                        "pros_porta",
                        emv,
                        _kentro([tr[i] for i, _ in lathos]),
                        klisi_pct=round(sum(k * pl[i][1] for i, k in lathos) / emv, 3) + 0.0,
                        porta=po.global_id,
                    )
                )
        if any(i in d.eleftheri for i in mel):
            continue  # ανοιχτή επιφάνεια: το νερό φεύγει και από την άκρη, ο κανόνας των δύο σημείων δεν ισχύει
        kentro = _kentro([tr[i] for i in mel])
        emvado = sum(pl[i][1] for i in mel)
        n_sx = sum(1 for x, y, z in sxares if z0 - APOLEIA_KATO <= z <= z1 + APOLEIA_PANO and _pano_se(x, y, mel, tr))
        dikoi = [
            (x, y, z)
            for x, y, z in yperxeilistes
            if z0 - APOLEIA_KATO <= z <= z1 + YPERX_PANO and any(_konta(x, y, tr[i], YPERX_APOSTASI) for i in mel)
        ]
        if n_sx < 2 and not (n_sx >= 1 and dikoi):
            ap.append(_evrima("apoxeteusi", emvado, kentro, plithos_sxaron=n_sx, plithos_yperxeiliston=len(dikoi)))
        for po, _ in pano_se:
            for x, y, z in dikoi:
                if z >= po.z_katofli - _ZEPS:
                    thesi = [round(x, 3) + 0.0, round(y, 3) + 0.0, round(z, 3) + 0.0]
                    ypsos = round((z - po.z_katofli) * 1000, 1) + 0.0
                    ap.append(_evrima("yperxeilistis_psila", 0.0, thesi, porta=po.global_id, ypsos_mm=ypsos))
    ap.sort(key=lambda e: (e["eidos"], e["thesi_m"], e["porta"] or ""))
    return ap


def _evrima(eidos: str, emvado: float, thesi: list[float], **alla: Any) -> dict[str, Any]:
    ev: dict[str, Any] = {"eidos": eidos, "klisi_pct": None, "emvado_m2": round(emvado, 3), "vathos_mm": None}
    ev.update({"thesi_m": thesi, **_KENA, **alla})
    return ev


def _pano_se(x: float, y: float, mel: list[int], tr: list[Trigono]) -> bool:
    return any(_konta(x, y, tr[i]) for i in mel)


def _kathetos(t: Trigono) -> tuple[float, float, float]:
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    m = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return nx / m, ny / m, nz / m


def _apo_orthogonio(c: list[float], o: tuple[float, float, float, float]) -> tuple[float, float]:
    """Διάνυσμα (κάτοψη) από το πλησιέστερο σημείο του ορθογωνίου (xmin, ymin, xmax, ymax) προς το c."""
    return c[0] - min(max(c[0], o[0]), o[2]), c[1] - min(max(c[1], o[1]), o[3])


def _apostasi_trigonou(t: Trigono, o: tuple[float, float, float, float]) -> float:
    return min(math.hypot(*_apo_orthogonio([p[0], p[1]], o)) for p in t)


def _konta(x: float, y: float, t: Trigono, orio: float = APOLEIA_APOSTASI) -> bool:
    """Το σημείο (x, y) είναι μέσα στο τρίγωνο (κάτοψη) ή σε απόσταση ≤ orio από αυτό."""
    (ax, ay, _), (bx, by, _), (cx, cy, _) = t
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(d) > 1e-12:
        u = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / d
        v = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
        if u >= 0 and v >= 0 and u + v <= 1:
            return True
    for (px, py), (qx, qy) in (((ax, ay), (bx, by)), ((bx, by), (cx, cy)), ((cx, cy), (ax, ay))):
        ex, ey = qx - px, qy - py
        m2 = ex * ex + ey * ey
        k = 0.0 if m2 == 0 else max(0.0, min(1.0, ((x - px) * ex + (y - py) * ey) / m2))
        if math.hypot(x - (px + k * ex), y - (py + k * ey)) <= orio:
            return True
    return False


def _kentro(lista: list[Any]) -> list[float]:
    n = 3 * len(lista)
    return [round(sum(p[k] for t in lista for p in t) / n, 3) + 0.0 for k in range(3)]


def _orofos(el: Any) -> str | None:
    o: Any = el
    for _ in range(8):
        if o is None:
            return None
        if o.is_a("IfcBuildingStorey"):
            return str(o.Name) if o.Name else None
        o = uel.get_container(o) or uel.get_aggregate(o)
    return None


def ektethimeno(el: Any) -> bool | None:
    for ps in uel.get_psets(el).values():
        if isinstance(ps, dict) and "IsExternal" in ps and ps["IsExternal"] is not None:
            return bool(ps["IsExternal"])
    return None


def trigona(f: Any, stoixeia: list[Any]) -> dict[int, list[Trigono]]:
    """Τρίγωνα κόσμου ανά step id (κοινός τριγωνισμός `pagonis_bim.plegma`)."""
    return trigona_ifc(f, stoixeia)


def _yperxeilistis(e: Any) -> bool:
    """Υπερχειλιστής = IfcWasteTerminal USERDEFINED με ObjectType OVERFLOW / EMERGENCYOVERFLOW / SCUPPER."""
    kefalaia = unicodedata.normalize("NFD", str(getattr(e, "ObjectType", None) or "").strip().upper())
    typos = "".join(c for c in kefalaia if not unicodedata.combining(c)).replace(" ", "").replace("_", "")
    return str(getattr(e, "PredefinedType", None)) == "USERDEFINED" and typos in TYPOI_YPERXEILISTI


def _apoleies(f: Any, kl_m: float) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]]]:
    """(σχάρες, υπερχειλιστές) ως (x, y, z) σε μέτρα: x, y από τη θέση.

    z σχάρας = πάνω όριο της γεωμετρίας της· z υπερχειλιστή = κάτω όριο (πυθμένας στομίου)· χωρίς γεωμετρία, η θέση.
    """
    stoixeia = sorted(f.by_type("IfcWasteTerminal"), key=lambda x: str(x.GlobalId))
    geometria = trigona(f, stoixeia)
    sxares: list[tuple[float, float, float]] = []
    yperx: list[tuple[float, float, float]] = []
    for e in stoixeia:
        if getattr(e, "ObjectPlacement", None) is not None:
            m = upl.get_local_placement(e.ObjectPlacement)
            z = float(m[2][3]) * kl_m
            yp = _yperxeilistis(e)
            tr = geometria.get(e.id())
            if tr:
                zz = [p[2] for t in tr for p in t]
                z = min(zz) if yp else max(zz)
            (yperx if yp else sxares).append((float(m[0][3]) * kl_m, float(m[1][3]) * kl_m, z))
    return sxares, yperx


def _portes(f: Any, anafores: list[str]) -> list[Porta]:
    portes = sorted(f.by_type("IfcDoor"), key=lambda x: str(x.GlobalId))
    geometria = trigona(f, portes)
    ap = []
    for e in portes:
        tr = geometria.get(e.id())
        if not tr:
            anafores.append(f"LIM-PORTA-XORIS-SXHMA {e.GlobalId}: η πόρτα δεν ελέγχθηκε")
            continue
        xs, ys, zs = ([p[k] for t in tr for p in t] for k in range(3))
        ap.append(Porta(str(e.GlobalId), min(zs), (min(xs), min(ys), max(xs), max(ys))))
    return ap


def _oxi_epifaneia(e: Any) -> bool:
    """Κάγκελα (και τα μέρη τους) και δίκτυα (υδρορροές, σωλήνες: ΔΙΚ-01) δεν είναι επιφάνειες του ΛΙΜ-01."""
    if e.is_a("IfcRailing") or e.is_a("IfcDistributionElement") or _oxi_empodio(e):
        return True
    goneas = uel.get_aggregate(e)
    return goneas is not None and goneas.is_a("IfcRailing")


def _oxi_empodio(e: Any) -> bool:
    """Έπιπλα και γεωγραφικά στοιχεία (δέντρα, έδαφος) ούτε ελέγχονται ούτε σκεπάζουν από τη βροχή."""
    return bool(e.is_a("IfcFurnishingElement") or e.is_a("IfcGeographicElement") or e.is_a("IfcVirtualElement"))


def _xoris_tonous(keimeno: str) -> str:
    kefalaia = unicodedata.normalize("NFD", keimeno.strip().upper())
    return "".join(c for c in kefalaia if not unicodedata.combining(c))


def einai_pergola(e: Any, lexeis: tuple[str, ...] = PERGOLA_LEXEIS) -> bool:
    """Πέργκολα: Name, ObjectType ή όνομα τύπου περιέχει μία από τις `lexeis` (χωρίς τόνους, κεφαλαία)."""
    typos = uel.get_type(e)
    keimena = [getattr(e, "Name", None), getattr(e, "ObjectType", None), getattr(typos, "Name", None)]
    oles = " ".join(_xoris_tonous(str(k)) for k in keimena if k)
    return any(_xoris_tonous(lx) in oles for lx in lexeis if lx.strip())


@dataclass(frozen=True)
class Plagia:
    """Παράμετροι για τους σκεπαστούς εξώστες (πλάγια βροχή) και την πέργκολα."""

    energo: bool = True
    ypsos_m: float = PLAGIA_YPSOS_M
    apostasi_m: float = PLAGIA_APOSTASI_M
    kateythynseis: int = PLAGIA_KATEYTHYNSEIS
    vima_m: float = PLAGIA_VIMA_M
    pergola_lexeis: tuple[str, ...] = PERGOLA_LEXEIS

    def parametroi(self) -> dict[str, Any]:
        return {
            "plagia": self.energo,
            "plagia_ypsos_m": self.ypsos_m,
            "plagia_apostasi_m": self.apostasi_m,
            "plagia_kateythynseis": self.kateythynseis,
            "plagia_vima_m": self.vima_m,
            "pergola_lexeis": list(self.pergola_lexeis),
            "pigi_plagias": PIGI_PLAGIAS,
        }


def _ouranos(
    f: Any, stoixeia: list[Any], plagia: Plagia | None = None, anafores: list[str] | None = None
) -> tuple[list[Any], dict[int, list[Trigono]], float, list[dict[str, Any]]]:
    """«ouranos»: (στοιχεία με βρεγμένη πάνω επιφάνεια, τρίγωνα προς ανάλυση ανά id, βρεγμένα m², σκίαση ανά στοιχείο).

    Σκιάζουν όλα εκτός από έπιπλα / γεωγραφικά (`_oxi_empodio`) και πέργκολες (μερική κάλυψη, #88)· ελέγχονται όλα
    εκτός από κάγκελα και δίκτυα (`_oxi_epifaneia`). Στην ανάλυση μένει κάθε πάνω τρίγωνο που βρέχεται έστω και εν
    μέρει, από πάνω ή (με `plagia.energo`) πλάγια όταν είναι σκεπασμένο αλλά ανοιχτό προς τα έξω (σκεπαστός εξώστης,
    ημιυπαίθριος)· τα εντελώς σκεπασμένα και κλειστά βγαίνουν, και η άκρη τους λογίζεται ελεύθερη (ερώτηση 4 στο
    #88)· γι' αυτό γράφεται η σκίαση ανά στοιχείο."""
    import numpy as np

    from .ouranos import etoimasia, plagio_klasma, vrexomeno_klasma

    plagia = plagia or Plagia()
    pl = plegmata_ifc(f, [e for e in stoixeia if not _oxi_empodio(e)])
    tri = {k: v[t] for k, (v, t) in pl.items()}
    pergoles = {e.id() for e in stoixeia if e.id() in tri and einai_pergola(e, plagia.pergola_lexeis)}
    empodia = {k: v for k, v in tri.items() if k not in pergoles}
    if pergoles and anafores is not None:
        anafores.append(f"LIM-PERGOLA: {len(pergoles)} στοιχεία πέργκολας δεν σκεπάζουν (μερική κάλυψη, #88)")
    cos_orio = math.cos(math.radians(ORIO_GONIAS))
    ypopsifia: dict[int, Any] = {}
    for e in stoixeia:
        k = e.id()
        if k not in tri or _oxi_epifaneia(e):
            continue
        t = tri[k]
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        m = np.linalg.norm(n, axis=1)
        pano = np.flatnonzero((m > 1e-12) & (n[:, 2] >= cos_orio * np.where(m > 1e-12, m, 1.0)))
        if len(pano):
            ypopsifia[k] = (t, pano)
    em = etoimasia(empodia)  # τα δέντρα των εμποδίων μία φορά για όλα τα στοιχεία (#362)
    klasmata = vrexomeno_klasma(em, ypopsifia)
    epilegmena: list[Any] = []
    analysi: dict[int, list[Trigono]] = {}
    skiasi: list[dict[str, Any]] = []
    synolo = 0.0
    for e in stoixeia:
        k = e.id()
        if k not in ypopsifia:
            continue
        t, pano = ypopsifia[k]
        kl = klasmata[k]
        emv = np.linalg.norm(np.cross(t[pano, 1] - t[pano, 0], t[pano, 2] - t[pano, 0]), axis=1) / 2
        vrexei = float((kl * emv).sum())
        skepasta = kl <= 0.0
        pk = np.zeros(len(pano))
        if plagia.energo and skepasta.any():
            pk[skepasta] = plagio_klasma(
                em, t[pano[skepasta]], plagia.ypsos_m, plagia.apostasi_m, plagia.kateythynseis, plagia.vima_m
            )
        plagio = float((pk * emv).sum())
        if vrexei + plagio < ELAXISTO_EKTETHIMENO_M2:
            continue
        synolo += vrexei + plagio
        krata = np.ones(len(t), dtype=bool)
        krata[pano[skepasta & (pk <= 0.0)]] = False
        epilegmena.append(e)
        analysi[k] = [tuple(tuple(float(c) for c in q) for q in tr) for tr in t[krata]]  # type: ignore[misc]
        skiasi.append(
            {
                "global_id": str(e.GlobalId),
                "onoma": str(e.Name) if getattr(e, "Name", None) else None,
                "orofos": _orofos(e),
                "vrexomeno_m2": round(vrexei, 3) + 0.0,
                "skiasmeno_m2": round(float(((1 - kl) * emv).sum()), 3) + 0.0,
                "trigona_pano": len(pano),
                "trigona_merikos": int(((kl > 0) & (kl < 1)).sum()),
                "trigona_skiasmena": int(skepasta.sum()),
                "plagia_m2": round(plagio, 3) + 0.0,
                "trigona_plagia": int((pk > 0).sum()),
            }
        )
    skiasi.sort(key=lambda x: x["global_id"])
    return epilegmena, analysi, synolo, skiasi


def exagogi(
    ifc: Path,
    anatheorisi: str | None = None,
    elaxisti_klisi_pct: float = ELAXISTI_KLISI_PCT,
    ektethimena: str = "auto",
    plagia: Plagia | None = None,
) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει το αποτέλεσμα. Τίποτα δεν γράφεται εδώ.

    `ektethimena`: «isexternal» (IsExternal = TRUE), «ouranos» (τρίγωνα που βλέπουν τον ουρανό) ή «auto»
    (IsExternal όταν το μοντέλο το έχει σε κάποιο στοιχείο, αλλιώς ουρανός). `plagia`: σκεπαστοί εξώστες
    (πλάγια βροχή) και πέργκολα στον «ouranos» (απόφαση 21/12/2026, #88)."""
    plagia = plagia or Plagia()
    if plagia.ypsos_m < 0 or plagia.apostasi_m <= 0 or plagia.kateythynseis < 1:
        raise ValueError("πλάγια βροχή: ύψος ≥ 0, απόσταση > 0, κατευθύνσεις ≥ 1")
    if ektethimena not in TROPOI_EKTETHIMENON:
        raise ValueError(f"άγνωστος τρόπος εκτεθειμένων: {ektethimena} (ένα από {', '.join(TROPOI_EKTETHIMENON)})")
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    if elaxisti_klisi_pct < 0:
        raise ValueError("η ελάχιστη κλίση δεν μπορεί να είναι αρνητική")
    f = ifcopenshell.open(str(ifc))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    anafores: list[str] = []
    stoixeia = sorted(
        (e for e in f.by_type("IfcElement") if not e.is_a("IfcOpeningElement") and getattr(e, "GlobalId", None)),
        key=lambda e: str(e.GlobalId),
    )
    epilegmena = []
    xoris = 0
    for e in stoixeia:
        k = ektethimeno(e)
        if k is None:
            xoris += 1
        elif k:
            epilegmena.append(e)
    tropos = ektethimena
    skiasi: list[dict[str, Any]] = []
    if tropos == "auto":
        tropos = "isexternal" if xoris < len(stoixeia) else "ouranos"
    if tropos == "ouranos":
        epilegmena, trig, vrexei, skiasi = _ouranos(f, stoixeia, plagia, anafores)
        anafores.append(
            f"LIM-OURANOS: εκτεθειμένα = πάνω τρίγωνα που βλέπουν τον ουρανό ({len(epilegmena)} στοιχεία, "
            f"{vrexei:.1f} m²)· το IsExternal δεν χρησιμοποιήθηκε"
        )
        plagia_m2 = sum(x["plagia_m2"] for x in skiasi)
        if plagia_m2 > 0:
            anafores.append(
                f"LIM-SKEPASTA: {sum(1 for x in skiasi if x['plagia_m2'] > 0)} στοιχεία με σκεπασμένη αλλά ανοιχτή "
                f"επιφάνεια ({plagia_m2:.1f} m², πλάγια βροχή) ελέγχονται κι αυτά"
            )
    else:
        if xoris:
            anafores.append(f"LIM-XORIS-ISEXTERNAL: {xoris} στοιχεία χωρίς IsExternal δεν ελέγχθηκαν")
        trig = trigona(f, epilegmena)
    apoleies, yperxeilistes = _apoleies(f, kl_m)
    portes = _portes(f, anafores)
    evrimata: list[dict[str, Any]] = []
    elegxthikan = 0
    for e in epilegmena:
        t = trig.get(e.id())
        if t is None:
            anafores.append(f"LIM-XORIS-SXHMA {e.GlobalId}: δεν υπολογίστηκε γεωμετρία")
            continue
        elegxthikan += 1
        r = analysi_trigonon(t, elaxisti_klisi_pct, apoleies)
        koina = {
            "global_id": str(e.GlobalId),
            "klasi": e.is_a(),
            "onoma": str(e.Name) if getattr(e, "Name", None) else None,
            "orofos": _orofos(e),
        }
        if r["klisi"] is not None:
            evrimata.append({**koina, "eidos": "klisi", "vathos_mm": None, **_KENA, **r["klisi"]})
        for lim in r["limnasmata"]:
            evrimata.append({**koina, "eidos": "limnasma", "klisi_pct": None, **_KENA, **lim})
        for ev in apoxeteusi_trigonon(t, apoleies, yperxeilistes, portes):
            evrimata.append({**koina, **ev})
    evrimata.sort(key=lambda d: (d["global_id"], d["eidos"], d["thesi_m"]))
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
            "elaxisti_klisi_pct": elaxisti_klisi_pct,
            "orio_gonias_moiron": ORIO_GONIAS,
            "pigi_klisis": PIGI_KLISIS,
            "pigi_apoxeteusis": PIGI_APOXETEUSIS,
            "porta_apostasi_m": PORTA_APOSTASI,
            "ektethimena": tropos,
            **plagia.parametroi(),
        },
        "elegxthikan": elegxthikan,
        "evrimata": evrimata,
        "skiasi": skiasi,
        "anafores": sorted(set(anafores)),
    }
    lathi = epikyrosi(dedomena)
    if lathi:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:5]))
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena))


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει το JSON και το .sha256 του (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(a.periexomeno)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [p, athroisma]
