# mypy: disallow-untyped-calls=False
"""ΚΑΤ-01 σημ. 3: κατάλογος κοπής ανά όροφο (μάρμαρα και κάγκελα) ως όψη του IFC → JSON + CSV + HTML.

Τι μετράει (μόνο διάβασμα, η είσοδος δεν αλλάζει):
- **μάρμαρα**: κάθε `IfcCovering` με `PredefinedType = COPING` που έχει γεωμετρία και δεν χωρίζεται σε άλλα
  (δηλαδή τα κομμάτια κοπής του `marmara-kommatia`, ή ολόκληρο μάρμαρο που δεν κόπηκε ακόμα·
  το δεύτερο γράφεται και στις αναφορές `KOPI-MARMARO-AKOPO`).
- **κάγκελα**: τα μέρη (`IfcMember` / `IfcPlate`) κάθε `IfcRailing` μέσω `IfcRelAggregates`·
  κάγκελο χωρίς μέρη → αναφορά `KOPI-KAGKELO-ENIAIO` (ποτέ εικασία).

Διαστάσεις από τη γεωμετρία στον κόσμο (μέτρα): στην κάτοψη το ορθογώνιο ελάχιστου εμβαδού γύρω από το κυρτό
περίβλημα (rotating calipers), στο ύψος η έκταση z. Οι τρεις διαστάσεις σε φθίνουσα σειρά = μήκος × πλάτος × πάχος
(το μήκος είναι το μήκος του «τεμαχίου» πριν από τη φαλτσογωνία). Άκρα: όταν το μήκος είναι οριζόντιο, η γωνία
κάθε άκρου ως προς την κάθετη τομή (0° = ίσια, 45° = φάλτσο).

Ίδια κομμάτια (κατηγορία, τύπος, υλικό, διαστάσεις σε χιλιοστά, γωνίες άκρων) στον ίδιο όροφο ενώνονται σε μία
γραμμή με ποσότητα και τα GlobalId τους. Ίδιο IFC ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης).
"""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit
import numpy as np

from ..dedomena3d.stathmes import orofoi_kosmou, orofos_tou
from ..kagkela.kampti import KAMPTI_PLATOS_M
from ..plegma import plegmata as plegmata_ifc

PROSARMOGEAS = "pagonis_bim.katalogos.kopi 1.0"
ARXEIO = "katalogos_kopis.json"
_APAGOREYMENOS_FAKELOS = "public"
STILES: tuple[str, ...] = (
    "orofos",
    "kommati",
    "katigoria",
    "typos",
    "yliko",
    "mikos_mm",
    "platos_mm",
    "paxos_mm",
    "akra",
    "sxima_akron",
    "posotita",
    "global_ids",
)
EPIKEFALIDES: dict[str, str] = {
    "orofos": "Όροφος",
    "kommati": "Κομμάτι",
    "katigoria": "Κατηγορία",
    "typos": "Τύπος",
    "yliko": "Υλικό",
    "mikos_mm": "Μήκος (χιλ.)",
    "platos_mm": "Πλάτος (χιλ.)",
    "paxos_mm": "Πάχος (χιλ.)",
    "akra": "Άκρα",
    "sxima_akron": "Σχήμα άκρων",
    "posotita": "Ποσότητα",
    "global_ids": "GlobalId",
}
_KATIGORIES = {"marmaro": ("Μ", "Μάρμαρο"), "kagkelo": ("Κ", "Κάγκελο")}
_XORIS_OROFO = "(χωρίς όροφο)"
_PARALLILO_DEG = 1.0  # ακμή κάτοψης μέσα σε ±1° από τον άξονα = πλευρά, όχι άκρο
_ELAXISTI_AKMI_M = 0.001


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as r:
        for kommati in iter(lambda: r.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _cross(o: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
    return float((a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]))


def _kyrto(xy: np.ndarray) -> np.ndarray:
    """Κυρτό περίβλημα (monotone chain), αριστερόστροφο, χωρίς συνευθειακά σημεία."""
    p = np.unique(np.round(xy, 6), axis=0)
    if len(p) < 3:
        return p
    kato: list[np.ndarray] = []
    for q in p:
        while len(kato) >= 2 and _cross(kato[-2], kato[-1], q) <= 1e-12:
            kato.pop()
        kato.append(q)
    pano: list[np.ndarray] = []
    for q in p[::-1]:
        while len(pano) >= 2 and _cross(pano[-2], pano[-1], q) <= 1e-12:
            pano.pop()
        pano.append(q)
    return np.array(kato[:-1] + pano[:-1])


def _orthogonio(h: np.ndarray) -> tuple[float, float, np.ndarray]:
    """Ορθογώνιο ελάχιστου εμβαδού: (μακριά πλευρά, κοντή πλευρά, μοναδιαίο διάνυσμα της μακριάς)."""
    if len(h) < 2:
        return 0.0, 0.0, np.array([1.0, 0.0])
    if len(h) == 2:
        d = h[1] - h[0]
        mikos = float(np.hypot(*d))
        return mikos, 0.0, d / mikos
    kalytero: tuple[float, float, float, np.ndarray] | None = None
    for i in range(len(h)):
        d = h[(i + 1) % len(h)] - h[i]
        n = float(np.hypot(*d))
        if n < 1e-9:
            continue
        u = d / n
        v = np.array([-u[1], u[0]])
        a = float(np.ptp(h @ u))
        b = float(np.ptp(h @ v))
        emv = a * b
        if kalytero is None or emv < kalytero[0] - 1e-12:
            kalytero = (emv, a, b, u) if a >= b else (emv, b, a, v)
    assert kalytero is not None
    _, a, b, u = kalytero
    if u[0] < -1e-9 or (abs(u[0]) <= 1e-9 and u[1] < 0):  # σταθερή φορά του άξονα
        u = -u
    return a, b, u


def _akra(h: np.ndarray, u: np.ndarray) -> tuple[float, float]:
    """Γωνία (°) κάθε άκρου ως προς την κάθετη τομή, για άξονα u στην κάτοψη· μικρότερη πρώτα."""
    t = h @ u
    meso = (t.min() + t.max()) / 2
    gonies: dict[bool, tuple[float, float]] = {}  # άκρο → (μήκος ακμής, γωνία)
    for i in range(len(h)):
        a, b = h[i], h[(i + 1) % len(h)]
        d = b - a
        n = float(np.hypot(*d))
        if n < _ELAXISTI_AKMI_M:
            continue
        pros_axona = math.degrees(math.acos(min(1.0, abs(float(d @ u)) / n)))
        if pros_axona <= _PARALLILO_DEG:
            continue
        akro = float((a + b) @ u) / 2 > meso
        gonia = 90.0 - pros_axona
        if akro not in gonies or n > gonies[akro][0]:
            gonies[akro] = (n, gonia)
    g = sorted(round(gonies.get(k, (0.0, 0.0))[1] * 2) / 2 for k in (False, True))
    return g[0], g[1]


def _sxima(h: np.ndarray, u: np.ndarray) -> str:
    """ΚΑΤ-01 Κ4: σχήμα άκρων στην κάτοψη: isio (ορθή κοπή) · ena_falto · parallilogrammo · trapezio."""
    t = h @ u
    meso = (t.min() + t.max()) / 2
    v = np.array([-u[1], u[0]])
    akra: dict[bool, tuple[float, float, float]] = {}  # άκρο → (μήκος ακμής, γωνία, φορά κλίσης)
    for i in range(len(h)):
        d = h[(i + 1) % len(h)] - h[i]
        n = float(np.hypot(*d))
        if n < _ELAXISTI_AKMI_M:
            continue
        pros_axona = math.degrees(math.acos(min(1.0, abs(float(d @ u)) / n)))
        if pros_axona <= _PARALLILO_DEG:
            continue
        akro = float((h[i] + h[(i + 1) % len(h)]) @ u) / 2 > meso
        if akro not in akra or n > akra[akro][0]:
            akra[akro] = (n, round((90.0 - pros_axona) * 2) / 2, 1.0 if float(d @ u) * float(d @ v) > 0 else -1.0)
    kl = [akra.get(k, (0.0, 0.0, 0.0)) for k in (False, True)]
    for_gonies = [x for x in kl if x[1] > 0]
    if not for_gonies:
        return "isio"
    if len(for_gonies) == 1:
        return "ena_falto"
    (_, ga, sa), (_, gb, sb) = kl
    return "parallilogrammo" if sa == sb and ga == gb else "trapezio"


def _sxima_akron(v: np.ndarray) -> str:
    h = _kyrto(v[:, :2])
    a, _, u = _orthogonio(h)
    return _sxima(h, u) if a >= float(np.ptp(v[:, 2])) and len(h) >= 3 else "isio"


def _diastaseis(v: np.ndarray) -> tuple[int, int, int, tuple[float, float]]:
    """(μήκος, πλάτος, πάχος) σε χιλιοστά και γωνίες άκρων, από τις κορυφές στον κόσμο (μέτρα)."""
    h = _kyrto(v[:, :2])
    a, b, u = _orthogonio(h)
    ypsos = float(np.ptp(v[:, 2]))
    akra = _akra(h, u) if a >= ypsos and len(h) >= 3 else (0.0, 0.0)
    mikos, platos, paxos = sorted((a, b, ypsos), reverse=True)
    return round(mikos * 1000), round(platos * 1000), round(paxos * 1000), akra


def _kampti(v: np.ndarray) -> bool:
    """ΚΑΤ-01 Κ2α: οριζόντια ράβδος (μέλος) με πλάτος κάτοψης > 10 εκ. = καμπτή (Γ, Π, τόξο)."""
    a, b, _ = _orthogonio(_kyrto(v[:, :2]))
    return b > KAMPTI_PLATOS_M and a >= float(np.ptp(v[:, 2]))


def _qto_mikos(el: Any, kl_m: float) -> float | None:
    """`Qto_MemberBaseQuantities.Length` σε μέτρα (αν υπάρχει), με κλίμακα μονάδας μήκους του έργου."""
    q = uel.get_pset(el, "Qto_MemberBaseQuantities", qtos_only=True)
    x = q.get("Length") if q else None
    return None if x is None else float(x) * kl_m


def gonia_kopis_deg(gonia_gonias_deg: float) -> float:
    """Γωνία κοπής (ως προς την κάθετη τομή) για ράβδους που συναντιούνται σε γωνία θ: (180° − θ) / 2."""
    return (180.0 - gonia_gonias_deg) / 2.0


def _yliko(el: Any) -> str:
    m = uel.get_material(el, should_skip_usage=True)
    if m is None:
        gonios = uel.get_aggregate(el)
        m = uel.get_material(gonios, should_skip_usage=True) if gonios is not None else None
    if m is None:
        return ""
    if m.is_a("IfcMaterial"):
        return str(m.Name or "")
    onomata = sorted({str(x.Name) for x in uel.get_materials(el) if x.Name})
    return " + ".join(onomata)


def _typos(el: Any) -> str:
    pt = getattr(el, "PredefinedType", None)
    if pt == "USERDEFINED" and el.ObjectType:
        return str(el.ObjectType)
    return f"{el.is_a()}.{pt}" if pt and pt != "NOTDEFINED" else str(el.is_a())


def _epilogi(f: Any, anafores: list[str]) -> list[tuple[str, Any]]:
    lista: list[tuple[str, Any]] = []
    for c in f.by_type("IfcCovering"):
        if c.PredefinedType != "COPING" or c.Representation is None or uel.get_decomposition(c):
            continue
        lista.append(("marmaro", c))
        if not (c.Decomposes and c.Decomposes[0].RelatingObject.is_a("IfcCovering")):
            anafores.append(f"KOPI-MARMARO-AKOPO: {c.GlobalId} ({c.Name}) δεν έχει κοπεί σε κομμάτια")
    for r in f.by_type("IfcRailing"):
        meri = [m for m in uel.get_decomposition(r) if m.is_a("IfcMember") or m.is_a("IfcPlate")]
        if not meri:
            if r.Representation is not None:
                anafores.append(f"KOPI-KAGKELO-ENIAIO: {r.GlobalId} ({r.Name}) χωρίς ξεχωριστά μέρη")
            continue
        lista += [("kagkelo", m) for m in meri if m.Representation is not None]
    return sorted(lista, key=lambda t: str(t[1].GlobalId))


def _korifes(f: Any, stoixeia: list[Any]) -> dict[int, np.ndarray]:
    return {k: v for k, (v, _t) in plegmata_ifc(f, stoixeia, kai_kena=True).items() if len(v)}


def _akra_keimeno(akra: tuple[float, float]) -> str:
    return " / ".join(f"{g:g}°" for g in akra)


def exagogi(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει τον κατάλογο. Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    anafores: list[str] = []
    kl_m = float(ifcopenshell.util.unit.calculate_unit_scale(f))
    epilogi = _epilogi(f, anafores)
    korifes = _korifes(f, [e for _, e in epilogi])
    seira_orofon = {o.GlobalId: i for i, (o, _) in enumerate(orofoi_kosmou(f))}
    omades: dict[tuple[Any, ...], list[str]] = defaultdict(list)
    for katigoria, el in epilogi:
        v = korifes.get(el.id())
        if v is None:
            anafores.append(f"KOPI-XORIS-GEOMETRIA: {el.GlobalId} ({el.Name})")
            continue
        o = orofos_tou(el)
        thesi = (seira_orofon.get(o.GlobalId, len(seira_orofon)), str(o.Name or o.GlobalId)) if o else (1 << 30, "")
        if katigoria == "kagkelo" and el.is_a("IfcMember") and _kampti(v):
            anafores.append(f"KOPI-RAVDOS-KAMPTI: {el.GlobalId} ({el.Name}) καμπτή ράβδος, χωρίς γραμμή κοπής")
            continue
        mikos, platos, paxos, akra = _diastaseis(v)
        sxima = _sxima_akron(v)
        kleidi = (thesi, katigoria, _typos(el), _yliko(el), mikos, platos, paxos, akra, sxima)
        if katigoria == "kagkelo" and el.is_a("IfcMember"):
            l_qto = _qto_mikos(el, kl_m)
            if l_qto is not None and abs(l_qto * 1000 - mikos) > 1.0:
                anafores.append(
                    f"KOPI-QTO-DIAFORA: {el.GlobalId} ({el.Name}) Qto Length {l_qto * 1000:.0f} χιλ. "
                    f"≠ γεωμετρία {mikos} χιλ. (η γραμμή χρησιμοποιεί τη γεωμετρία)"
                )
        omades[kleidi].append(str(el.GlobalId))
    ana_orofo: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
    seira_kat = list(_KATIGORIES)  # μάρμαρα πρώτα
    for kleidi in sorted(
        omades, key=lambda k: (k[0], seira_kat.index(k[1]), k[2], k[3], -k[4], -k[5], -k[6], k[7], k[8])
    ):
        thesi, katigoria, typos, yliko, mikos, platos, paxos, akra, sxima = kleidi
        grammes = ana_orofo[thesi]
        arithmos = 1 + sum(1 for g in grammes if g["katigoria"] == katigoria)
        grammes.append(
            {
                "orofos": thesi[1] or _XORIS_OROFO,
                "kommati": f"{_KATIGORIES[katigoria][0]}-{arithmos:02d}",
                "katigoria": katigoria,
                "typos": typos,
                "yliko": yliko,
                "mikos_mm": mikos,
                "platos_mm": platos,
                "paxos_mm": paxos,
                "akra": _akra_keimeno(akra),
                "akra_deg": list(akra),
                "sxima_akron": sxima,
                "posotita": len(omades[kleidi]),
                "global_ids": sorted(omades[kleidi]),
            }
        )
    orofoi = []
    for thesi in sorted(ana_orofo):
        grammes = ana_orofo[thesi]
        synopsi = {
            k: {
                "kommatia": sum(g["posotita"] for g in grammes if g["katigoria"] == k),
                "synoliko_mikos_m": round(
                    sum(g["posotita"] * g["mikos_mm"] for g in grammes if g["katigoria"] == k) / 1000, 3
                ),
            }
            for k in _KATIGORIES
        }
        orofoi.append({"orofos": thesi[1] or _XORIS_OROFO, "synopsi": synopsi, "grammes": grammes})
    dedomena: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "sha256": _md(ifc, "sha256"),
            "sxhma": str(f.schema_identifier),
            "anatheorisi": anatheorisi,
        },
        "stiles": list(STILES),
        "orofoi": orofoi,
        "anafores": sorted(set(anafores)),
    }
    periexomeno = (json.dumps(dedomena, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    return Apotelesma(dedomena=dedomena, periexomeno=periexomeno)


def _keli(g: dict[str, Any], k: str) -> str:
    x = g[k]
    if k == "katigoria":
        return _KATIGORIES[x][1]
    if isinstance(x, list):
        return " ".join(x)
    return str(x)


def _asfalis(keli: str) -> str:
    """OWASP CSV Injection: κελί που αρχίζει με = + - @ tab ή CR παίρνει μπροστά «'»."""
    return "'" + keli if keli[:1] in ("=", "+", "-", "@", "\t", "\r") else keli


def csv_bytes(a: Apotelesma) -> bytes:
    """CSV UTF-8 με BOM (για το Excel), μία γραμμή ανά ομάδα ίδιων κομματιών."""
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow([EPIKEFALIDES[k] for k in STILES])
    for o in a.dedomena["orofoi"]:
        for g in o["grammes"]:
            w.writerow([_asfalis(_keli(g, k)) for k in STILES])
    return b"\xef\xbb\xbf" + s.getvalue().encode("utf-8")


_CSS = """
body{font-family:Arial,Helvetica,sans-serif;font-size:10pt;color:#000;background:#fff;margin:12mm}
h1{font-size:14pt;margin:0 0 2mm}h2{font-size:12pt;margin:6mm 0 2mm}
p.pigi{font-size:8pt;color:#444;margin:0 0 4mm;word-break:break-all}
table{border-collapse:collapse;width:100%}th,td{border:1px solid #888;padding:1mm 2mm;vertical-align:top}
th{background:#eee;text-align:left}td.n{text-align:right;white-space:nowrap}td.g{font-size:7pt;word-break:break-all}
section{page-break-after:always;break-after:page}section:last-of-type{page-break-after:auto;break-after:auto}
@media print{body{margin:0}@page{size:A4 landscape;margin:10mm}}
""".strip()
_ARITHMITIKES = {"mikos_mm", "platos_mm", "paxos_mm", "posotita"}


def html_bytes(a: Apotelesma) -> bytes:
    """Σελίδα για εκτύπωση (A4 οριζόντια): ένας πίνακας ανά όροφο, κάθε όροφος σε νέα σελίδα."""
    d = a.dedomena
    e = html.escape
    pigi = d["pigi_ifc"]
    kef = "".join(f"<th>{e(EPIKEFALIDES[k])}</th>" for k in STILES if k != "orofos")
    meri = [
        "<!doctype html>",
        '<html lang="el"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>Κατάλογος κοπής — {e(pigi['arxeio'])}</title>",
        f"<style>{_CSS}</style></head><body>",
    ]
    pigi_keimeno = f"Πηγή: {e(pigi['arxeio'])} · sha256 {e(pigi['sha256'])}"
    if pigi["anatheorisi"]:
        pigi_keimeno += f" · αναθεώρηση {e(pigi['anatheorisi'])}"
    if not d["orofoi"]:
        meri.append(f'<h1>Κατάλογος κοπής</h1><p class="pigi">{pigi_keimeno}</p><p>Κανένα κομμάτι.</p>')
    for o in d["orofoi"]:
        syn = " · ".join(
            f"{_KATIGORIES[k][1]}: {s['kommatia']} τεμ., {s['synoliko_mikos_m']:g} μ."
            for k, s in o["synopsi"].items()
            if s["kommatia"]
        )
        meri.append(f"<section><h1>Κατάλογος κοπής — όροφος {e(o['orofos'])}</h1>")
        meri.append(f'<p class="pigi">{pigi_keimeno}</p><p>{e(syn)}</p>')
        meri.append(f"<table><thead><tr>{kef}</tr></thead><tbody>")
        for g in o["grammes"]:
            kelia = []
            for k in STILES:
                if k == "orofos":
                    continue
                klasi = ' class="n"' if k in _ARITHMITIKES else ' class="g"' if k == "global_ids" else ""
                kelia.append(f"<td{klasi}>{e(_keli(g, k))}</td>")
            meri.append("<tr>" + "".join(kelia) + "</tr>")
        meri.append("</tbody></table></section>")
    if d["anafores"]:
        meri.append("<h2>Αναφορές</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in d["anafores"]) + "</ul>")
    meri.append("</body></html>")
    return ("\n".join(meri) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, CSV, HTML και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    arxeia = {
        ARXEIO: a.periexomeno,
        "katalogos_kopis.csv": csv_bytes(a),
        "katalogos_kopis.html": html_bytes(a),
    }
    grammena = []
    for onoma, periexomeno in arxeia.items():
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        grammena.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [*grammena, athroisma]
