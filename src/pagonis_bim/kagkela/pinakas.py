"""ΚΑΓ-01 (προσθήκη 19/12/2026, σημείο 3): πίνακας κάγκελων για το συνεργείο, ως όψη του IFC (Κ-099).

Ανά τύπο (``IfcRailingType``) και όροφο: μέτρα μήκους κουπαστής, ορθοστάτες, γωνίες, αγκύρια, επιφάνεια βαφής /
γαλβανίσματος και βάρος. Έξοδος JSON + CSV + Markdown με το sha256 της πηγής, όπως ο πίνακας κουφωμάτων (ΣΧΕ-02).

Πώς μετριέται κάθε στήλη (ό,τι δεν μετριέται μένει κενό και γράφεται στις αναφορές· τίποτα δεν μαντεύεται):

* **μήκος:** άθροισμα των οριζόντιων κομματιών στη στάθμη της κουπαστής (ίδια κατάταξη με τον έλεγχο ΚΑΓ-01)·
* **ορθοστάτες:** μέρη ``IfcMember.POST`` αν υπάρχουν, αλλιώς κατακόρυφα κομμάτια πλάτους ≥ 35 χιλ.·
* **γωνίες:** ζεύγη οριζόντιων κομματιών της κουπαστής με αλλαγή διεύθυνσης > 20° που ακουμπούν (≤ 2 εκ.)·
* **αγκύρια:** ``IfcMechanicalFastener.ANCHORBOLT`` στο δέντρο μερών του κάγκελου (``IfcRelAggregates`` /
  ``IfcRelNests``) ή συνδεδεμένα με ``IfcRelConnectsElements``· κανένα στο IFC ⇒ κενό (δεν έχουν μοντελοποιηθεί)·
* **επιφάνεια βαφής:** εμβαδόν τριγώνων των στοιχείων που δεν είναι γυαλί (εσωτερικές επαφές κομματιών μετρούν,
  άρα είναι άνω όριο)·
* **βάρος:** όγκος κλειστών κομματιών × πυκνότητα υλικού (``Pset_MaterialCommon.MassDensity``, αλλιώς από το
  όνομα: χάλυβας 7850, ανοξείδωτος 7900, αλουμίνιο 2700, γυαλί 2500 kg/m³)· άγνωστο υλικό ⇒ κενό.

Ίδιο IFC ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης). Το IFC δεν αλλάζει ποτέ.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np
from jsonschema import Draft202012Validator
from numpy.typing import NDArray

from ..dedomena3d.stathmes import orofos_tou
from ..plegma import plegmata as plegmata_ifc
from .elegxos import _ORTHOSTATIS_MIN, _SYGKOLLISI, _katataxi, _Kommati, _kommatia, _md, _meri

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.kagkela.pinakas 1.0"
ARXEIO = "kagkela_pinakas.json"
SXHMA = "kagkela_pinakas.schema.json"
_APAGOREYMENOS_FAKELOS = "public"
XORIS = "—"

STATHMI_KOUPASTIS_M = 0.02  # οριζόντια ως 2 εκ. κάτω από την ψηλότερη άνω παρειά = κουπαστή
GONIA_MOIRES = 20.0
GONIA_EPAFI_M = 0.02

# kg/m³· σειρά = προτεραιότητα (ο ανοξείδωτος πριν από τον χάλυβα)
PYKNOTITES: tuple[tuple[tuple[str, ...], float], ...] = (
    (("inox", "stainless", "ανοξ"), 7900.0),
    (("alumin", "αλουμ"), 2700.0),
    (("glass", "glaz", "γυαλ", "υαλ", "τζαμ"), 2500.0),
    (("steel", "s235", "s275", "s355", "χάλυβ", "χαλυβ", "σίδηρ", "σιδηρ", "σιδερ", "metal", "μεταλ"), 7850.0),
)
_GYALI = PYKNOTITES[2][0]

STILES = (
    "typos",
    "orofos",
    "plithos",
    "mikos_m",
    "orthostates",
    "gonies",
    "agkyria",
    "epifaneia_vafis_m2",
    "varos_kg",
)
_TITLOI = {
    "typos": "Τύπος",
    "orofos": "Όροφος",
    "plithos": "Κάγκελα",
    "mikos_m": "Μήκος (μ.)",
    "orthostates": "Ορθοστάτες",
    "gonies": "Γωνίες",
    "agkyria": "Αγκύρια",
    "epifaneia_vafis_m2": "Βαφή (μ²)",
    "varos_kg": "Βάρος (kg)",
}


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


def _r(x: float | None, psifia: int) -> float | None:
    return None if x is None else round(float(x), psifia) + 0.0


# ---------------------------------------------------------------- γεωμετρία


def emvado(v: NDArray[np.float64], t: NDArray[np.int64]) -> float:
    """Εμβαδόν τριγώνων (μ²)."""
    if not len(t):
        return 0.0
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    return float(0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum())


def ogkos(v: NDArray[np.float64], t: NDArray[np.int64]) -> float:
    """Όγκος (μ³): άθροισμα |προσημασμένου όγκου| ανά συνεκτικό κομμάτι (ανεξάρτητο από τη φορά του καθενός)."""
    if not len(t):
        return 0.0
    kleidia = np.round(v / _SYGKOLLISI).astype(np.int64)
    _, ant = np.unique(kleidia, axis=0, return_inverse=True)
    ant = ant.reshape(-1)
    goneas = list(range(int(ant.max()) + 1))

    def riza(i: int) -> int:
        while goneas[i] != i:
            goneas[i] = goneas[goneas[i]]
            i = goneas[i]
        return i

    for a, b, c in ant[t]:
        ra = riza(int(a))
        goneas[riza(int(b))] = ra
        goneas[riza(int(c))] = ra
    rizes = np.array([riza(int(ant[i])) for i in t[:, 0]])
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    ana_trigono = np.einsum("ij,ij->i", a, np.cross(b, c)) / 6.0
    synolo = 0.0
    for r in sorted(set(rizes.tolist())):
        synolo += abs(float(ana_trigono[rizes == r].sum()))
    return synolo


def _gonies(koupasti: list[_Kommati]) -> int:
    n = 0
    orio = math.cos(math.radians(GONIA_MOIRES))
    for i in range(len(koupasti)):
        for j in range(i + 1, len(koupasti)):
            a, b = koupasti[i], koupasti[j]
            if abs(a.axonas[0] * b.axonas[0] + a.axonas[1] * b.axonas[1]) > orio:
                continue
            if float(a.kalyma.distance(b.kalyma)) <= GONIA_EPAFI_M:
                n += 1
    return n


# ---------------------------------------------------------------- IFC


def _dentro(r: Any) -> list[Any]:
    """Όλα τα μέρη του κάγκελου, σε βάθος (IfcRelAggregates και IfcRelNests), χωρίς το ίδιο."""
    ap: list[Any] = []
    oura = [r]
    eidomena = {r.id()}
    while oura:
        el = oura.pop(0)
        paidia = [*_meri(el), *(m for rel in getattr(el, "IsNestedBy", ()) or () for m in rel.RelatedObjects)]
        for m in sorted(paidia, key=lambda e: str(e.GlobalId)):
            if m.id() not in eidomena:
                eidomena.add(m.id())
                ap.append(m)
                oura.append(m)
    return ap


def _syndedemena(el: Any) -> list[Any]:
    ap = [rel.RelatedElement for rel in getattr(el, "ConnectedTo", ()) or ()]
    ap += [rel.RelatingElement for rel in getattr(el, "ConnectedFrom", ()) or ()]
    return ap


def _einai_agkyrio(el: Any) -> bool:
    return bool(el.is_a("IfcMechanicalFastener") and getattr(el, "PredefinedType", None) == "ANCHORBOLT")


def _onoma_ylikou(m: Any) -> str:
    return f"{getattr(m, 'Name', '') or ''} {getattr(m, 'Category', '') or ''}".strip()


def _pyknotita_ylikou(m: Any) -> float | None:
    p = uel.get_psets(m).get("Pset_MaterialCommon", {}).get("MassDensity")
    if isinstance(p, int | float) and p > 0:
        return float(p)
    onoma = _onoma_ylikou(m).lower()
    for lexeis, rho in PYKNOTITES:
        if any(lx in onoma for lx in lexeis):
            return rho
    return None


def _ylika(el: Any, r: Any) -> list[Any]:
    """Υλικά του στοιχείου· χωρίς δικά του, του κάγκελου (και του τύπου του, μέσω get_materials)."""
    ylika = list(uel.get_materials(el))
    if not ylika and el is not r:
        ylika = list(uel.get_materials(r))
    return sorted(ylika, key=lambda m: (_onoma_ylikou(m), m.id()))


def _pyknotita(el: Any, r: Any) -> tuple[float | None, bool, str]:
    """(πυκνότητα, γυαλί;, περιγραφή υλικού). Πολλά υλικά με διαφορετική πυκνότητα ⇒ None."""
    ylika = _ylika(el, r)
    if not ylika:
        return None, False, XORIS
    onomata = " / ".join(sorted({_onoma_ylikou(m) or XORIS for m in ylika}))
    rho = {_pyknotita_ylikou(m) for m in ylika}
    gyali = all(any(lx in _onoma_ylikou(m).lower() for lx in _GYALI) for m in ylika)
    if len(rho) != 1 or None in rho:
        return None, gyali, onomata
    return rho.pop(), gyali, onomata


def _grammi(
    r: Any,
    plegmata: dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]],
    anafores: list[str],
) -> dict[str, Any]:
    orofos = orofos_tou(r)
    typos = uel.get_type(r)
    meri = _dentro(r)
    agkyria = {e.id(): e for e in [*meri, *_syndedemena(r)] if _einai_agkyrio(e)}
    for m in meri:
        agkyria.update({e.id(): e for e in _syndedemena(m) if _einai_agkyrio(e)})
    geometria = [el for el in (r, *meri) if not el.is_a("IfcFastener") and not el.is_a("IfcMechanicalFastener")]
    onoma = r.Name or r.GlobalId
    kommatia: list[_Kommati] = []
    vafi = 0.0
    varos: float | None = 0.0
    ylika: set[str] = set()
    for el in geometria:
        if el.id() not in plegmata:
            continue
        v, t = plegmata[el.id()]
        kommatia.extend(_katataxi(p) for p in _kommatia(v, t))
        rho, gyali, perigrafi = _pyknotita(el, r)
        ylika.add(perigrafi)
        if not gyali:
            vafi += emvado(v, t)
        if rho is None:
            if varos is not None:
                anafores.append(f"KAG-P-YLIKO: {onoma}: άγνωστη πυκνότητα για «{perigrafi}» ⇒ χωρίς βάρος")
            varos = None
        elif varos is not None:
            varos += ogkos(v, t) * rho
    oriz = [k for k in kommatia if k.eidos == "orizontio"]
    mikos: float | None = None
    gonies: int | None = None
    if oriz:
        panw = max(k.zmax for k in oriz)
        koupasti = [k for k in oriz if panw - k.zmax <= STATHMI_KOUPASTIS_M]
        mikos = sum(k.mikos for k in koupasti)
        gonies = _gonies(koupasti)
    elif kommatia:
        anafores.append(f"KAG-P-MIKOS: {onoma}: δεν ξεχωρίζει κουπαστή ⇒ χωρίς μήκος και γωνίες")
    posts = [m for m in meri if m.is_a("IfcMember") and getattr(m, "PredefinedType", None) == "POST"]
    if posts:
        orthostates: int | None = len(posts)
    elif kommatia:
        orthostates = sum(1 for k in kommatia if k.eidos == "katakoryfo" and k.platos >= _ORTHOSTATIS_MIN)
    else:
        orthostates = None
    if not kommatia:
        anafores.append(f"KAG-P-GEOMETRIA: {onoma}: χωρίς γεωμετρία ⇒ μόνο πλήθος και αγκύρια")
        vafi_ap: float | None = None
        varos = None
    else:
        vafi_ap = vafi
    if not agkyria:
        anafores.append(f"KAG-P-AGKYRIA: {onoma}: κανένα IfcMechanicalFastener.ANCHORBOLT στο IFC")
    return {
        "global_id": r.GlobalId,
        "onoma": r.Name,
        "typos": XORIS if typos is None else (typos.Name or typos.GlobalId),
        "orofos": XORIS if orofos is None else (orofos.Name or orofos.GlobalId),
        "ylika": sorted(ylika),
        "mikos_m": _r(mikos, 3),
        "orthostates": orthostates,
        "gonies": gonies,
        "agkyria": len(agkyria) or None,
        "epifaneia_vafis_m2": _r(vafi_ap, 3),
        "varos_kg": _r(varos, 1),
    }


def _athroisma(grammes: list[dict[str, Any]], kleidi: str, psifia: int | None) -> float | int | None:
    times = [g[kleidi] for g in grammes]
    if not times or any(x is None for x in times):
        return None
    s = sum(times)
    return s if psifia is None else _r(s, psifia)


def _omada(typos: str, orofos: str, grammes: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "typos": typos,
        "orofos": orofos,
        "plithos": len(grammes),
        "mikos_m": _athroisma(grammes, "mikos_m", 3),
        "orthostates": _athroisma(grammes, "orthostates", None),
        "gonies": _athroisma(grammes, "gonies", None),
        "agkyria": _athroisma(grammes, "agkyria", None),
        "epifaneia_vafis_m2": _athroisma(grammes, "epifaneia_vafis_m2", 3),
        "varos_kg": _athroisma(grammes, "varos_kg", 1),
    }


def pinakas(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Διαβάζει το IFC και βγάζει τον πίνακα κάγκελων. Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))  # η γεωμετρία βγαίνει ήδη σε μέτρα (ifcopenshell.geom)
    anafores: list[str] = []
    kagkela: list[Any] = sorted(f.by_type("IfcRailing"), key=lambda e: str(e.GlobalId))
    if not kagkela:
        anafores.append("KAG-XORIS: το IFC δεν έχει IfcRailing")
    stoixeia = {e.id(): e for r in kagkela for e in (r, *_dentro(r))}
    plegmata = plegmata_ifc(f, sorted(stoixeia.values(), key=lambda e: str(e.GlobalId)))
    grammes = [_grammi(r, plegmata, anafores) for r in kagkela]
    grammes.sort(key=lambda g: (g["typos"], g["orofos"], str(g["onoma"]), g["global_id"]))
    kleidia = sorted({(g["typos"], g["orofos"]) for g in grammes})
    omades = [_omada(t, o, [g for g in grammes if (g["typos"], g["orofos"]) == (t, o)]) for t, o in kleidia]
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
        "pyknotites_kg_m3": {lexeis[0]: rho for lexeis, rho in PYKNOTITES},
        "omades": omades,
        "synolo": _omada("Σύνολο", XORIS, grammes),
        "kagkela": grammes,
        "anafores": sorted(set(anafores)),
    }
    lathi = epikyrosi(dedomena)
    if lathi:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(lathi[:5]))
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena))


# ---------------------------------------------------------------- έξοδοι


def _keli(x: Any) -> str:
    return "" if x is None else (f"{x:.3f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x))


def _asfalis(keli: str) -> str:
    """OWASP CSV Injection: κελί που αρχίζει με = + - @ tab ή CR παίρνει μπροστά «'» (μόνο στο CSV)."""
    return "'" + keli if keli[:1] in ("=", "+", "-", "@", "\t", "\r") else keli


def csv_bytes(a: Apotelesma) -> bytes:
    """CSV UTF-8 με BOM (για το Excel): μία γραμμή ανά τύπο και όροφο, τελευταία το σύνολο. Κενό = δεν μετρήθηκε."""
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow([_TITLOI[k] for k in STILES])
    for g in [*a.dedomena["omades"], a.dedomena["synolo"]]:
        w.writerow([_asfalis(_keli(g[k])) if isinstance(g[k], str) else _keli(g[k]) for k in STILES])
    return b"\xef\xbb\xbf" + s.getvalue().encode("utf-8")


def _ekfr(s: Any) -> str:
    return XORIS if s is None else str(s).replace("|", "\\|").replace("\n", " ")


def _k(x: Any) -> str:
    return XORIS if x is None else _ekfr(_keli(x))


def md_bytes(a: Apotelesma) -> bytes:
    d = a.dedomena
    p = d["pigi_ifc"]
    out = [
        "# Πίνακας κάγκελων για το συνεργείο, από το IFC (ΚΑΓ-01)",
        "",
        f"Πηγή: `{p['arxeio']}` · sha256 `{p['sha256']}`"
        + (f" · αναθεώρηση {p['anatheorisi']}" if p["anatheorisi"] else ""),
        "",
        "Κενό (—) = δεν μετριέται από το IFC· η αιτία στις αναφορές. Βαφή: άνω όριο (μετρά και επαφές κομματιών).",
        "",
        "## Ανά τύπο και όροφο",
        "",
        "| " + " | ".join(_TITLOI[k] for k in STILES) + " |",
        "|" + "---|" * len(STILES),
    ]
    for g in [*d["omades"], d["synolo"]]:
        out.append("| " + " | ".join(_k(g[k]) for k in STILES) + " |")
    out += [
        "",
        "## Ανά κάγκελο",
        "",
        "| Όνομα | Τύπος | Όροφος | Υλικό | Μήκος | Ορθοστάτες | Γωνίες | Αγκύρια | Βαφή | Βάρος |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for g in d["kagkela"]:
        out.append(
            f"| {_ekfr(g['onoma'] or g['global_id'])} | {_ekfr(g['typos'])} | {_ekfr(g['orofos'])} | "
            f"{_ekfr(' / '.join(g['ylika']) or XORIS)} | {_k(g['mikos_m'])} | {_k(g['orthostates'])} | "
            f"{_k(g['gonies'])} | {_k(g['agkyria'])} | {_k(g['epifaneia_vafis_m2'])} | {_k(g['varos_kg'])} |"
        )
    if d["anafores"]:
        out += ["", "## Αναφορές", ""]
        out += [f"- {_ekfr(x)}" for x in d["anafores"]]
    return ("\n".join(out) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, CSV, Markdown και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena = []
    for onoma, periexomeno in (
        (ARXEIO, a.periexomeno),
        ("kagkela_pinakas.csv", csv_bytes(a)),
        ("kagkela_pinakas.md", md_bytes(a)),
    ):
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        grammena.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [*grammena, athroisma]
