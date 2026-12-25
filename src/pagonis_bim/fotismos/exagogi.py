"""ΦΩΤ-02 φάση 2: φωτισμός εξωτερικών επιφανειών από το IFC, σημείο προς σημείο (EN 12464-2), χωρίς οθόνη.

Επιφάνειες: τα ``IfcSlab`` με ``IsExternal = TRUE`` (εξώστες, στέγαστρα, δώματα)· σημεία υπολογισμού στα πάνω
τρίγωνα (κάθετη με z > 0,9) σε κάναβο με βήμα p = 0,2 × 5^log10(d) ≤ 10 m (d = μεγαλύτερη διάσταση, EN 12464-1
§5.2.3 / EN 12464-2), στο κέντρο κάθε κελιού. Αν δύο πάνω επιφάνειες έχουν το ίδιο σημείο σε κάτοψη, μετρά η ψηλότερη.

Φωτιστικά: ``IfcLightFixture`` με ``IfcLightSourceGoniometric`` (του στοιχείου ή του τύπου). Η φωτομετρία είναι
``IfcLightIntensityDistribution`` μέσα στο IFC, ή αρχείο ``.ldt`` / ``.ies`` που ονομάζει το
``LightDistributionDataSource`` (``IfcExternalReference.Location`` / ``Identification``) και βρίσκεται στον φάκελο
``--fotometria`` (με sha256 στην έξοδο). Θέση και προσανατολισμός: ``ObjectPlacement`` × ``Position`` της πηγής·
γ = 0 κατά το −Z της πηγής (ναδίρ), C = 0 κατά το +X, C = 90 κατά το +Y.

Οριζόντια ένταση φωτισμού: E = Σ I(C, γ) · cos θ / d², × συντελεστή συντήρησης (MF). Μόνο άμεσο φως, χωρίς
ανακλάσεις. Τα αδιαφανή στοιχεία κόβουν το φως (``skies.py``, ``--empodia``)· σημείο του κανάβου μέσα σε στερεό (κάτω
από τοίχο) δεν μετρά. Ēm, Emin, Emax, Uo = Emin / Ēm ανά επιφάνεια, έναντι του EN 12464-2 Πίν. 5.1.
Ό,τι λείπει γράφεται στις αναφορές· ποτέ εικασία (Κ-099). Ίδια είσοδος ⇒ ίδια bytes.
"""

from __future__ import annotations

import hashlib
import html
import json
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from jsonschema import Draft202012Validator

from ..dedomena3d.stathmes import orofos_tou
from ..fotistika.pinakas import phges_me_metasximatismo
from ..limnasmata.exagogi import ektethimeno, trigona
from .fotometria import Fotometria, diavase_arxeio
from .skies import ANYPSOSI_M, EMPODIA, Empodio, empodia_ifc, kovetai, mesa_se

EKDOSI_SXHMATOS = 2
PROSARMOGEAS = "pagonis_bim.fotismos 1.1"
ARXEIO = "fotismos.json"
SXHMA = "fotismos.schema.json"
SYNTELESTIS_SYNTIRISIS = 0.8  # παραδοχή για LED IP6x σε καθαρό περιβάλλον (CIE 154:2003)· ρυθμίζεται με --mf
KATIGORIA = "5.1.1"
ELAXISTO_NZ = 0.9  # πάνω επιφάνεια: κάθετη με z > 0,9 (κλίση < ~25°)
MEGISTO_VIMA_M = 10.0
_APAGOREYMENOS_FAKELOS = "public"


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes
    md: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


@cache
def apaitiseis() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("apaitiseis_en12464_2.json").read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


def _sha(periexomeno: bytes) -> str:
    return hashlib.sha256(periexomeno).hexdigest()


def _r(x: float, dekadika: int = 2) -> float:
    return round(float(x), dekadika) + 0.0


def vima_kanavou(d: float) -> float:
    """Βήμα κανάβου (m): p = 0,2 × 5^log10(d), το πολύ 10 m (EN 12464-1 §5.2.3)."""
    if d <= 0:
        raise ValueError("η διάσταση της επιφάνειας πρέπει να είναι θετική")
    return min(0.2 * 5 ** math.log10(d), MEGISTO_VIMA_M)


def simeia_epifaneias(trigona: list[Any]) -> tuple[np.ndarray, float]:
    """Σημεία υπολογισμού (N×3, μέτρα) στα πάνω τρίγωνα και το βήμα του κανάβου."""
    pano = []
    for t in trigona:
        a, b, c = (np.asarray(p, dtype=float) for p in t)
        n = np.cross(b - a, c - a)
        m = float(np.linalg.norm(n))
        if m > 1e-12 and n[2] / m > ELAXISTO_NZ:
            pano.append((a, b, c))
    if not pano:
        return np.zeros((0, 3)), 0.0
    ola = np.array([p for t in pano for p in t])
    xmin, ymin = ola[:, 0].min(), ola[:, 1].min()
    lx, ly = ola[:, 0].max() - xmin, ola[:, 1].max() - ymin
    vima = vima_kanavou(max(lx, ly, 1e-3))
    nx, ny = max(1, math.ceil(lx / vima - 1e-9)), max(1, math.ceil(ly / vima - 1e-9))
    xs = xmin + (np.arange(nx) + 0.5) * lx / nx
    ys = ymin + (np.arange(ny) + 0.5) * ly / ny
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    px, py = gx.ravel(), gy.ravel()
    z = np.full(px.shape, -np.inf)
    for a, b, c in pano:
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        l1 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / d
        l2 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / d
        l3 = 1 - l1 - l2
        mesa = (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9)
        zz = l1 * a[2] + l2 * b[2] + l3 * c[2]
        z = np.where(mesa & (zz > z), zz, z)
    kratise = np.isfinite(z)
    return np.column_stack([px[kratise], py[kratise], z[kratise]]), vima


@dataclass(frozen=True)
class Fotistiko:
    global_id: str
    thesi: np.ndarray  # (3,) μέτρα
    axones: np.ndarray  # 3×3, στήλες = τοπικοί άξονες X, Y, Z στον κόσμο
    fotometria: Fotometria
    mesa: frozenset[str] = frozenset()  # GlobalId εμποδίων που περιέχουν την πηγή· δεν την κόβουν


def fotismos_simeion(
    simeia: np.ndarray, fotistika: list[Fotistiko], empodia: Sequence[Empodio] = ()
) -> tuple[np.ndarray, np.ndarray]:
    """(αρχική οριζόντια ένταση σε lx, σκιάζεται από κάποια πηγή;) σε κάθε σημείο, μόνο άμεσο φως."""
    e = np.zeros(len(simeia))
    skia = np.zeros(len(simeia), dtype=bool)
    psila = simeia + np.array([0.0, 0.0, ANYPSOSI_M])
    for f in fotistika:
        v = simeia - f.thesi  # από το φωτιστικό προς το σημείο
        d2 = np.einsum("ij,ij->i", v, v)
        d = np.sqrt(d2)
        topika = v @ f.axones
        apo_pano = v[:, 2] < 0
        kommeno = np.zeros(len(simeia), dtype=bool)
        kommeno[apo_pano] = kovetai(f.thesi, psila[apo_pano], [x for x in empodia if x.global_id not in f.mesa])
        for i in range(len(simeia)):
            if d[i] < 1e-6:
                continue
            cos_th = -v[i, 2] / d[i]  # γωνία πρόσπτωσης σε οριζόντιο επίπεδο
            if cos_th <= 0:
                continue
            gamma = math.degrees(math.acos(max(-1.0, min(1.0, -topika[i, 2] / d[i]))))
            c = math.degrees(math.atan2(topika[i, 1], topika[i, 0])) % 360.0
            symvoli = f.fotometria.entasi(c, gamma) * cos_th / d2[i]
            if kommeno[i]:
                skia[i] |= symvoli > 0
            else:
                e[i] += symvoli
    return e, skia


def _fotometria_ifc(dianomi: Any, roi: float | None, moires_ana_monada: float) -> Fotometria:
    if str(dianomi.LightDistributionCurve).upper() != "TYPE_C":
        raise ValueError(f"καμπύλη {dianomi.LightDistributionCurve}: υποστηρίζεται μόνο η TYPE_C")
    if roi is None:
        raise ValueError("η πηγή δεν έχει LuminousFlux (χρειάζεται για cd/lm → cd)")
    dedomena = sorted(dianomi.DistributionData, key=lambda x: float(x.MainPlaneAngle))
    cs = tuple(_r(float(x.MainPlaneAngle) * moires_ana_monada, 6) for x in dedomena)
    gammes = tuple(_r(float(g) * moires_ana_monada, 6) for g in dedomena[0].SecondaryPlaneAngle)
    pinakas = []
    for x in dedomena:
        if [_r(float(g) * moires_ana_monada, 6) for g in x.SecondaryPlaneAngle] != list(gammes):
            raise ValueError("τα επίπεδα C έχουν διαφορετικές γωνίες γ")
        pinakas.append(tuple(float(i) * roi for i in x.LuminousIntensity))
    return Fotometria(cs, gammes, tuple(pinakas), roi)


def _onoma_arxeiou(pigi: Any) -> str | None:
    for pedio in ("Location", "Identification", "Name"):
        timi = getattr(pigi, pedio, None)
        if timi:
            return str(timi).replace("\\", "/").rsplit("/", 1)[-1]
    return None


def _fotistika(
    f: Any, kl_m: float, fakelos_fotometrias: Path | None, anafores: list[str], arxeia: dict[str, str]
) -> list[Fotistiko]:
    moires = float(uun.calculate_unit_scale(f, "PLANEANGLEUNIT")) * 180.0 / math.pi
    ap: list[Fotistiko] = []
    for el in sorted(f.by_type("IfcLightFixture"), key=lambda x: str(x.GlobalId)):
        pigies = phges_me_metasximatismo(el, anafores)
        if not pigies:
            anafores.append(f"FOT-XORIS-PIGI {el.GlobalId}: χωρίς IfcLightSourceGoniometric, δεν υπολογίστηκε")
            continue
        if getattr(el, "ObjectPlacement", None) is None:
            anafores.append(f"FOT-XORIS-THESI {el.GlobalId}: χωρίς ObjectPlacement")
            continue
        m_el = np.array(upl.get_local_placement(el.ObjectPlacement), dtype=float)
        for pigi, m_xartis in pigies:
            roi = None if pigi.LuminousFlux is None else float(pigi.LuminousFlux)
            dianomi = pigi.LightDistributionDataSource
            try:
                if dianomi is not None and dianomi.is_a("IfcLightIntensityDistribution"):
                    fm = _fotometria_ifc(dianomi, roi, moires)
                else:
                    onoma = None if dianomi is None else _onoma_arxeiou(dianomi)
                    if onoma is None:
                        raise ValueError("χωρίς LightDistributionDataSource")
                    if fakelos_fotometrias is None or not (fakelos_fotometrias / onoma).is_file():
                        raise ValueError(f"δεν βρέθηκε το αρχείο φωτομετρίας «{onoma}» (--fotometria)")
                    periexomeno = (fakelos_fotometrias / onoma).read_bytes()
                    arxeia[onoma] = _sha(periexomeno)
                    fm = diavase_arxeio(onoma, periexomeno)
                    if roi and fm.roi_lm and abs(roi - fm.roi_lm) > 0.05 * fm.roi_lm:
                        anafores.append(
                            f"FOT-ROI-DIAFORA {el.GlobalId}: ροή IFC {roi:g} lm, αρχείου {fm.roi_lm:g} lm "
                            "(ο υπολογισμός κρατά το αρχείο)"
                        )
            except ValueError as e:
                anafores.append(f"FOT-XORIS-FOTOMETRIA {el.GlobalId}: {e}")
                continue
            m_p = np.array(upl.get_axis2placement(pigi.Position), dtype=float)
            m = m_el @ m_xartis @ m_p
            ap.append(Fotistiko(str(el.GlobalId), m[:3, 3] * kl_m, m[:3, :3], fm))
    return ap


def _mesa_se_empodio(x: Fotistiko, empodia: list[Empodio], anafores: list[str]) -> Fotistiko:
    """Χωνευτό χωρίς οπή στο μοντέλο: το στερεό που περιέχει την πηγή δεν την κόβει, και γράφεται αναφορά."""
    mesa = frozenset(e.global_id for e in empodia if mesa_se(x.thesi[None, :], e)[0])
    for g in sorted(mesa):
        anafores.append(
            f"FOT-PIGI-MESA {x.global_id}: η πηγή είναι μέσα στο στερεό {g} (λείπει οπή), δεν σκιάζεται από αυτό"
        )
    return replace(x, mesa=mesa)


def exagogi(
    ifc: Path,
    anatheorisi: str | None = None,
    fotometria: Path | None = None,
    katigoria: str = KATIGORIA,
    mf: float = SYNTELESTIS_SYNTIRISIS,
    empodia: Sequence[str] = EMPODIA,
) -> Apotelesma:
    """Διαβάζει το IFC (και τα αρχεία φωτομετρίας) και υπολογίζει. Τίποτα δεν γράφεται εδώ.

    ``empodia``: κλάσεις IFC που κόβουν το φως· κενό ⇒ χωρίς σκιές.
    """
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    if not 0 < mf <= 1:
        raise ValueError("ο συντελεστής συντήρησης πρέπει να είναι στο (0, 1]")
    kat = apaitiseis()["katigories"]
    if katigoria not in kat:
        raise ValueError(f"άγνωστη κατηγορία EN 12464-2 «{katigoria}» (υπάρχουν: {', '.join(sorted(kat))})")
    f = ifcopenshell.open(str(ifc))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    anafores: list[str] = []
    arxeia: dict[str, str] = {}
    fotistika = _fotistika(f, kl_m, None if fotometria is None else Path(fotometria), anafores, arxeia)
    skiazoun = empodia_ifc(f, empodia, anafores)
    fotistika = [_mesa_se_empodio(x, skiazoun, anafores) for x in fotistika]
    plakes = sorted((e for e in f.by_type("IfcSlab") if ektethimeno(e) is True), key=lambda e: str(e.GlobalId))
    trig = trigona(f, plakes)
    apaitisi = kat[katigoria]
    epifaneies: list[dict[str, Any]] = []
    for pl in plakes:
        simeia, vima = simeia_epifaneias(trig.get(pl.id(), []))
        if len(simeia) == 0:
            anafores.append(f"FOT-XORIS-EPIFANEIA {pl.GlobalId}: χωρίς πάνω επιφάνεια")
            continue
        psila = simeia + np.array([0.0, 0.0, ANYPSOSI_M])
        kato_apo_stereo = np.zeros(len(simeia), dtype=bool)
        for x in skiazoun:
            kato_apo_stereo |= mesa_se(psila, x)
        simeia = simeia[~kato_apo_stereo]
        if len(simeia) == 0:
            anafores.append(f"FOT-KALYMMENI {pl.GlobalId}: όλα τα σημεία της πλάκας είναι μέσα σε άλλο στερεό")
            continue
        arxiki, skia = fotismos_simeion(simeia, fotistika, skiazoun)
        e = arxiki * mf
        if float(e.max()) <= 0:
            anafores.append(f"FOT-XORIS-FOS {pl.GlobalId}: εξωτερική πλάκα χωρίς φως από κανένα φωτιστικό")
            continue
        em = float(e.mean())
        uo = float(e.min()) / em
        orofos = orofos_tou(pl)
        epifaneies.append(
            {
                "global_id": str(pl.GlobalId),
                "onoma": str(pl.Name) if pl.Name else None,
                "orofos": None if orofos is None else str(orofos.Name or orofos.GlobalId),
                "simeia": len(simeia),
                "simeia_kato_apo_stereo": int(kato_apo_stereo.sum()),
                "simeia_me_skia": int(skia.sum()),
                "vima_m": _r(vima, 3),
                "em_lx": _r(em),
                "emin_lx": _r(float(e.min())),
                "emax_lx": _r(float(e.max())),
                "uo": _r(uo, 3),
                "pernaei": bool(em >= apaitisi["em_lx"] and uo >= apaitisi["uo"]),
            }
        )
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "sha256": _sha(ifc.read_bytes()),
            "sxhma": str(f.schema_identifier),
            "anatheorisi": anatheorisi,
        },
        "arxeia_fotometrias": [{"arxeio": k, "sha256": v} for k, v in sorted(arxeia.items())],
        "parametroi": {
            "katigoria": katigoria,
            "apaitisi": {"perigrafi": apaitisi["perigrafi"], "em_lx": apaitisi["em_lx"], "uo": apaitisi["uo"]},
            "pigi_apaitisis": apaitiseis()["_pigi"],
            "syntelestis_syntirisis": mf,
            "empodia": sorted(set(empodia)),
            "methodos": "σημείο προς σημείο, μόνο άμεσο φως, χωρίς ανακλάσεις, "
            + ("με σκιές από τα στοιχεία «empodia»" if empodia else "χωρίς σκιές"),
        },
        "fotistika": len(fotistika),
        "epifaneies": epifaneies,
        "anafores": sorted(set(anafores)),
    }
    lathi = epikyrosi(dedomena)
    if lathi:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:5]))
    periexomeno = (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode()
    return Apotelesma(dedomena, periexomeno, md_bytes(dedomena))


ORIO_LEPTOU = "Όριο σκιών: στοιχείο λεπτότερο από 3 χιλ. με πηγή πάνω στην όψη του μπορεί να μη σκιάζει πίσω."


def md_bytes(d: dict[str, Any]) -> bytes:
    p = d["parametroi"]
    a = p["apaitisi"]
    grammes = [
        "# Φωτισμός εξωτερικών επιφανειών (ΦΩΤ-02, EN 12464-2)",
        "",
        f"IFC `{d['pigi_ifc']['arxeio']}` · sha256 `{d['pigi_ifc']['sha256']}` · φωτιστικά {d['fotistika']} · "
        f"MF {p['syntelestis_syntirisis']:g}",
        "",
        f"Απαίτηση {p['katigoria']} ({a['perigrafi']}): Ēm ≥ {a['em_lx']:g} lx, Uo ≥ {a['uo']:g}. {p['methodos']}.",
        "",
        f"Πηγή της απαίτησης: {p['pigi_apaitisis']}",
        "",
        *([ORIO_LEPTOU, ""] if p["empodia"] else []),
        "| Επιφάνεια | Όροφος | Σημεία | Ēm (lx) | Emin (lx) | Emax (lx) | Uo | Σημεία με σκιά | Αποτέλεσμα |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for e in d["epifaneies"]:
        grammes.append(
            f"| {e['onoma'] or e['global_id']} | {e['orofos'] or '—'} | {e['simeia']} | {e['em_lx']:g} | "
            f"{e['emin_lx']:g} | {e['emax_lx']:g} | {e['uo']:g} | "
            f"{e['simeia_me_skia']} | {'✓' if e['pernaei'] else '✗'} |"
        )
    if not d["epifaneies"]:
        grammes.append("| — | — | — | — | — | — | — | — | καμία φωτισμένη επιφάνεια |")
    if d["anafores"]:
        grammes += ["", "## Αναφορές", "", *(f"- {x}" for x in d["anafores"])]
    return ("\n".join(grammes) + "\n").encode("utf-8")


_HTML_STYL = """@page { size: A4 landscape; margin: 12mm; }
body { font-family: Arial, "DejaVu Sans", sans-serif; font-size: 9pt; color: #000; }
h1 { font-size: 12pt; margin: 0 0 2mm; } h2 { font-size: 10pt; margin: 4mm 0 2mm; }
p { margin: 0 0 2mm; } table { border-collapse: collapse; width: 100%; }
th, td { border: 0.2mm solid #000; padding: 0.6mm 1mm; text-align: left; vertical-align: top; }
th { background: #e6e6e6; } td.n { text-align: right; }
thead { display: table-header-group; } tr { break-inside: avoid; }"""


def html_bytes(a: Apotelesma) -> bytes:
    """Σελίδα εκτύπωσης A4 οριζόντια για PDF (#109 «αναφορά lux + Uo»), μόνο με τη βιβλιοθήκη της Python.

    Ίδιο IFC και ίδια φωτομετρία ⇒ ίδια bytes. Το PDF βγαίνει χωρίς οθόνη με τον Edge (εντολή στο README).
    """
    d = a.dedomena
    p = d["parametroi"]
    ap = p["apaitisi"]
    titlos = "Φωτισμός εξωτερικών επιφανειών (ΦΩΤ-02, EN 12464-2)"
    kefalides = [
        "Επιφάνεια",
        "Όροφος",
        "Σημεία",
        "Ēm (lx)",
        "Emin (lx)",
        "Emax (lx)",
        "Uo",
        "Σημεία με σκιά",
        "Αποτέλεσμα",
    ]
    out = [
        "<!DOCTYPE html>",
        '<html lang="el">',
        '<head><meta charset="utf-8">',
        f"<title>{html.escape(titlos)}</title>",
        f"<style>\n{_HTML_STYL}\n</style></head>",
        "<body>",
        f"<h1>{html.escape(titlos)}</h1>",
        f"<p>IFC {html.escape(str(d['pigi_ifc']['arxeio']))} · sha256 {d['pigi_ifc']['sha256']} · "
        f"αναθεώρηση {html.escape(str(d['pigi_ifc'].get('anatheorisi') or '—'))} · "
        f"φωτιστικά {d['fotistika']} · MF {p['syntelestis_syntirisis']:g}</p>",
        f"<p>Απαίτηση {html.escape(str(p['katigoria']))} ({html.escape(str(ap['perigrafi']))}): "
        f"Ēm ≥ {ap['em_lx']:g} lx, Uo ≥ {ap['uo']:g}. {html.escape(str(p['methodos']))}.</p>",
        f"<p>Πηγή της απαίτησης: {html.escape(str(p['pigi_apaitisis']))}</p>",
        "<h2>Αρχεία φωτομετρίας</h2>",
        "<table>",
        "<thead><tr><th>Αρχείο</th><th>sha256</th></tr></thead>",
        "<tbody>",
        *(
            f"<tr><td>{html.escape(str(x['arxeio']))}</td><td>{html.escape(str(x['sha256']))}</td></tr>"
            for x in d["arxeia_fotometrias"]
        ),
        *(
            []
            if d["arxeia_fotometrias"]
            else ['<tr><td colspan="2">κανένα αρχείο· η φωτομετρία από IfcLightIntensityDistribution του IFC</td></tr>']
        ),
        "</tbody></table>",
        "<h2>Επιφάνειες</h2>",
        "<table>",
        "<thead><tr>" + "".join(f"<th>{k}</th>" for k in kefalides) + "</tr></thead>",
        "<tbody>",
    ]
    for e in d["epifaneies"]:
        ar = [e["simeia"], e["em_lx"], e["emin_lx"], e["emax_lx"], e["uo"], e["simeia_me_skia"]]
        out.append(
            f"<tr><td>{html.escape(str(e['onoma'] or e['global_id']))}</td>"
            f"<td>{html.escape(str(e['orofos'] or '—'))}</td>"
            + "".join(f'<td class="n">{x:g}</td>' for x in ar)
            + f"<td>{'✓' if e['pernaei'] else '✗'}</td></tr>"
        )
    if not d["epifaneies"]:
        out.append(f'<tr><td colspan="{len(kefalides)}">καμία φωτισμένη επιφάνεια</td></tr>')
    out += ["</tbody></table>"]
    if d["anafores"]:
        out += ["<h2>Αναφορές</h2>", "<ul>", *(f"<li>{html.escape(x)}</li>" for x in d["anafores"]), "</ul>"]
    out += ["</body>", "</html>"]
    return ("\n".join(out) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, Markdown, HTML (για PDF) και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(a.periexomeno)
    md = fakelos / "fotismos.md"
    md.write_bytes(a.md)
    selida = fakelos / "fotismos.html"
    selida.write_bytes(html_bytes(a))
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [p, md, selida, athroisma]
