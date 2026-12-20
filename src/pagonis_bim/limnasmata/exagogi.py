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
Ίδιο IFC ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης).
"""

from __future__ import annotations

import hashlib
import json
import math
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

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.limnasmata 1.0"
ARXEIO = "limnasmata.json"
SXHMA = "limnasmata.schema.json"
ANOXI_KLISIS_PCT = 1e-6  # ανοχή κινητής υποδιαστολής: κλίση ακριβώς στο όριο (π.χ. 2,0 %) δεν είναι εύρημα
ELAXISTI_KLISI_PCT = 2.0  # Κ-105 σημ. 1: ρύσεις ≥ 2 % στη μελέτη (DIN 18531, Flachdachrichtlinie §2.2)
PIGI_KLISIS = "Κ-105 σημ. 1 · DIN 18531 / Flachdachrichtlinie §2.2 (μελέτη ≥ 2 %· έργο ≥ 1:80 κατά BS 6229 §4.4)"
ORIO_GONIAS = 45.0
_APAGOREYMENOS_FAKELOS = "public"
_ZEPS = 1e-7
# σχάρα / σιφώνι μετρά ως έξοδος μόνο στο ύψος της λίμνης: από APOLEIA_KATO κάτω ως APOLEIA_PANO πάνω (μέτρα),
# ώστε η σχάρα ενός ορόφου να μην «σβήνει» το λίμνασμα του εξώστη από πάνω
APOLEIA_KATO = 0.30
APOLEIA_PANO = 0.10
APOLEIA_APOSTASI = 0.15  # οριζόντια, από το πλησιέστερο τρίγωνο της λίμνης
_AKRIVEIA = 4  # δεκαδικά του μέτρου στο κλείδωμα κορυφών
Trigono = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]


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


def analysi_trigonon(
    trigona: list[Trigono], elaxisti_klisi_pct: float, apoleies: list[tuple[float, float, float]]
) -> dict[str, Any]:
    """Καθαρή ανάλυση πλέγματος: {'klisi': {...}|None, 'limnasmata': [{...}]}. Μήκη σε μέτρα."""
    cos_orio = math.cos(math.radians(ORIO_GONIAS))
    tr: list[Trigono] = [(_kleidi(t[0]), _kleidi(t[1]), _kleidi(t[2])) for t in trigona]
    pliroforia = [_kanonikos(t) for t in tr]
    pano = [i for i, (nz, e, _z) in enumerate(pliroforia) if e > 0 and nz >= cos_orio]
    if not pano:
        return {"klisi": None, "limnasmata": []}
    pano_set = set(pano)
    akmes: dict[tuple[Any, Any], list[int]] = defaultdict(list)
    for i, t in enumerate(tr):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            akmes[tuple(sorted((t[a], t[b])))].append(i)  # type: ignore[index]

    # κλίση
    xamili = [
        i
        for i in pano
        if math.sqrt(max(0.0, 1 - pliroforia[i][0] ** 2)) / pliroforia[i][0] * 100
        < elaxisti_klisi_pct - ANOXI_KLISIS_PCT
    ]
    klisi = None
    if xamili:
        emvado = sum(pliroforia[i][1] * 1.0 for i in xamili)
        mesi = (
            sum(
                math.sqrt(max(0.0, 1 - pliroforia[i][0] ** 2)) / pliroforia[i][0] * 100 * pliroforia[i][1]
                for i in xamili
            )
            / emvado
        )
        kentro = _kentro([tr[i] for i in xamili])
        klisi = {"klisi_pct": round(mesi, 3) + 0.0, "emvado_m2": round(emvado, 3), "thesi_m": kentro}

    # ροή: γειτονιά ανά τρίγωνο της πάνω επιφάνειας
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


def _konta(x: float, y: float, t: Trigono) -> bool:
    """Το σημείο (x, y) είναι μέσα στο τρίγωνο (κάτοψη) ή σε απόσταση ≤ APOLEIA_APOSTASI από αυτό."""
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
        if math.hypot(x - (px + k * ex), y - (py + k * ey)) <= APOLEIA_APOSTASI:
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


def _ektethimeno(el: Any) -> bool | None:
    for ps in uel.get_psets(el).values():
        if isinstance(ps, dict) and "IsExternal" in ps and ps["IsExternal"] is not None:
            return bool(ps["IsExternal"])
    return None


def _trigona(f: Any, stoixeia: list[Any]) -> dict[int, list[Trigono]]:
    ap: dict[int, list[Trigono]] = {}
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    if not lista:
        return ap
    rythmiseis = ifcopenshell.geom.settings()
    rythmiseis.set("use-world-coords", True)
    it = ifcopenshell.geom.iterator(rythmiseis, f, 1, include=lista)
    if it.initialize():
        while True:
            forma = it.get()
            g = forma.geometry
            v = [float(x) for x in g.verts]
            korifes = [(v[3 * i], v[3 * i + 1], v[3 * i + 2]) for i in range(len(v) // 3)]
            ap[forma.id] = [
                (korifes[g.faces[k]], korifes[g.faces[k + 1]], korifes[g.faces[k + 2]])
                for k in range(0, len(g.faces), 3)
            ]
            if not it.next():
                break
    return ap


def _apoleies(f: Any, kl_m: float) -> list[tuple[float, float, float]]:
    """(x, y, z) κάθε σχάρας σε μέτρα: x, y από τη θέση της, z = πάνω όριο της γεωμετρίας (αλλιώς η θέση)."""
    sxares = sorted(f.by_type("IfcWasteTerminal"), key=lambda x: str(x.GlobalId))
    geometria = _trigona(f, sxares)
    ap = []
    for e in sxares:
        if getattr(e, "ObjectPlacement", None) is not None:
            m = upl.get_local_placement(e.ObjectPlacement)
            z = float(m[2][3]) * kl_m
            tr = geometria.get(e.id())
            if tr:
                z = max(p[2] for t in tr for p in t)
            ap.append((float(m[0][3]) * kl_m, float(m[1][3]) * kl_m, z))
    return ap


def exagogi(ifc: Path, anatheorisi: str | None = None, elaxisti_klisi_pct: float = ELAXISTI_KLISI_PCT) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει το αποτέλεσμα. Τίποτα δεν γράφεται εδώ."""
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
    ektethimena = []
    xoris = 0
    for e in stoixeia:
        k = _ektethimeno(e)
        if k is None:
            xoris += 1
        elif k:
            ektethimena.append(e)
    if xoris:
        anafores.append(f"LIM-XORIS-ISEXTERNAL: {xoris} στοιχεία χωρίς IsExternal δεν ελέγχθηκαν")
    trig = _trigona(f, ektethimena)
    apoleies = _apoleies(f, kl_m)
    evrimata: list[dict[str, Any]] = []
    elegxthikan = 0
    for e in ektethimena:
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
            evrimata.append({**koina, "eidos": "klisi", "vathos_mm": None, **r["klisi"]})
        for lim in r["limnasmata"]:
            evrimata.append({**koina, "eidos": "limnasma", "klisi_pct": None, **lim})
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
        },
        "elegxthikan": elegxthikan,
        "evrimata": evrimata,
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
