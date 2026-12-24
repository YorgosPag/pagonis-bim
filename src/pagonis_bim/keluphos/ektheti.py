"""ΘΠ-01 (φάση 1): «εκτεθειμένη μόνωση», δηλαδή μόνωση χωρίς τελική στρώση από πάνω, από τη γεωμετρία του IFC.

Μητρώο (θερμοπρόσοψη / ETICS): πάνω από το EPS και τις ζώνες πετροβάμβακα μπαίνει **πάντα** η τελική στρώση
(βασικό κονίαμα με πλέγμα, αστάρι, τελικός σοβάς, 6 χιλ.), και στην κάτω πλευρά (οροφή εξώστη). EAD 040083-00-0404.

- Υλικό μόνωσης (`einai_ylikon_monosis`): IfcCovering.INSULATION ή λέξη υλικού (EPS, XPS, πετροβάμβακας,
  ορυκτοβάμβακας, πολυστερίνη, mineral / stone / rock wool, «μόνωση»). **Όχι** το IfcCovering CLADDING / FINISH
  και **όχι** οι λέξεις ETICS / ΘΕΡΜΟΠΡΟΣΟΨΗ: ονομάζουν όλο το σύστημα μαζί με τον σοβά (EAD 040083: «External
  Thermal Insulation Composite System»), άρα δεν είναι γυμνή μόνωση. Ο ΘΚΕ (`einai_monosi`) μένει ως έχει.
- THP-EKTHETI (σφάλμα): όψη υλικού μόνωσης που δεν ακουμπά άλλο στοιχείο (σημείο λίγο έξω από
  την όψη μέσα σε άλλο στερεό = επαφή ή αρμός με άλλη μόνωση) και δεν έχει στοιχείο που δεν είναι μόνωση σε
  απόσταση ≤ APOSTASI_M κατά την κάθετη προς τα έξω (σοβάς, σκυρόδεμα, πλακίδιο· μόνωση με διάκενο δεν καλύπτει).
  Δείγματα ανά VIMA_M· γυμνό εμβαδό > ANOXI_EMVADOU_M2 ανά συνεκτική περιοχή ⇒ εύρημα.
- Πίνακας εξωστών / προβόλων: κάθε IfcSlab με «ΕΞΩΣΤ» / «ΠΡΟΒΟΛ» στο όνομα ή IsExternal=True. Κάτω επιφάνεια,
  πόση έχει μόνωση από κάτω (≤ AKTINA_M) και πόση από αυτή τη μόνωση είναι εκτεθειμένη (καμία ⇒ τελική στρώση ναι).

Όρια φάσης 1: μόνο το IFC (το GLB ελέγχεται χωριστά, #84)· ο νεροσταλάκτης (ΛΙΜ-01, #88) δεν ελέγχεται ακόμη.
Ίδιο IFC ⇒ ίδια bytes.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np

from ..dedomena3d.stathmes import orofos_tou
from .elegxos import (
    AKTINA_M,
    ANOXI_EMVADOU_M2,
    VIMA_M,
    Pinakas,
    Stoixeio,
    _ektos,
    _kathetoi,
    _keli,
    _md,
    _perioxes,
    _se_bytes,
    _thesi,
    _trigona,
    aktina_xtypa,
    deigmata,
    mesa_se,
)

PROSARMOGEAS = "pagonis_bim.keluphos.ektheti 1.0"
ARXEIO = "ektheti_monosi.json"
ARXEIO_MD = "ektheti_monosi.md"
APOSTASI_M = 0.02  # τελική στρώση 6 χιλ. + ανοχή για μικρό διάκενο στο μοντέλο
_EPS = 1e-3
LEXEIS_EXOSTI = ("ΕΞΩΣΤ", "ΠΡΟΒΟΛ")
LEXEIS_YLIKOU = (
    "ΘΕΡΜΟΜΟΝΩΣ",
    "ΜΟΝΩΣ",
    "ΠΕΤΡΟΒΑΜΒΑΚ",
    "ΟΡΥΚΤΟΒΑΜΒΑΚ",
    "ΠΟΛΥΣΤΕΡΙΝ",
    "INSULATION",
    "MINERAL WOOL",
    "STONE WOOL",
    "ROCK WOOL",
    "EPS",
    "XPS",
)
_OLOKLIRES = ("EPS", "XPS")  # μόνο ως ολόκληρη λέξη (όχι «STEPS»)
_YLIKO = re.compile(
    "(?<![A-ZΑ-Ω0-9])(" + "|".join(x if x not in _OLOKLIRES else f"{x}(?![A-Z0-9])" for x in LEXEIS_YLIKOU) + ")"
)
OXI_MONOSI = ("CLADDING", "FINISH")  # τελική στρώση / επένδυση: ποτέ γυμνή μόνωση


def _xoris_tonous(keimeno: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", keimeno) if not unicodedata.combining(c)).upper()


def einai_ylikon_monosis(el: Any) -> bool:
    """Υλικό μόνωσης που θέλει τελική στρώση από πάνω (όχι ETICS / ΘΕΡΜΟΠΡΟΣΟΨΗ, όχι CLADDING / FINISH)."""
    if el.is_a("IfcCovering"):
        typos = getattr(el, "PredefinedType", None)
        if typos == "USERDEFINED":  # π.χ. FINISH, που δεν είναι τιμή του IfcCoveringTypeEnum
            typos = str(getattr(el, "ObjectType", None) or "").upper()
        if typos == "INSULATION":
            return True
        if typos in OXI_MONOSI:
            return False
    keimena = [getattr(el, "Name", None), getattr(el, "ObjectType", None)]
    keimena += [getattr(m, "Name", None) for m in uel.get_materials(el)]
    layer = uel.get_pset(el, "PGH_C4D", "Layer_C4D")
    keimena.append(layer if isinstance(layer, str) else None)
    return any(_YLIKO.search(_xoris_tonous(k)) is not None for k in keimena if k)


def _ektheta(mon: Stoixeio, ypoloipa: list[Stoixeio], tri_alla: Pinakas) -> tuple[Pinakas, Pinakas, Pinakas]:
    """(σημεία, βάρη, κάθετες) των γυμνών δειγμάτων στις όψεις ενός στοιχείου μόνωσης."""
    n, _ = _kathetoi(mon.tri)
    p, w, ti = deigmata(mon.tri, VIMA_M)
    nn = n[ti]
    o = p + nn * _EPS
    elefthero = mesa_se(o, ypoloipa) < 0
    o, p, w, nn = o[elefthero], p[elefthero], w[elefthero], nn[elefthero]
    gymno = ~aktina_xtypa(o, nn, tri_alla, APOSTASI_M)
    return p[gymno], w[gymno], nn[gymno]


def _exostis(s: Stoixeio, monoseis: list[Stoixeio], tri_mon: Pinakas, gymna: Pinakas, w_gymna: Pinakas) -> Any:
    n, _ = _kathetoi(s.tri)
    kato = s.tri[n[:, 2] < -0.5]
    p, w, _ = deigmata(kato, VIMA_M)
    o = p - np.array([0.0, 0.0, _EPS])
    katw = np.broadcast_to(np.array([0.0, 0.0, -1.0]), o.shape)
    me_monosi = (mesa_se(o, monoseis) >= 0) | aktina_xtypa(o, katw, tri_mon, AKTINA_M)
    ekth = 0.0
    if len(gymna) and len(kato):
        pano = np.broadcast_to(np.array([0.0, 0.0, 1.0]), gymna.shape)
        ekth = float(w_gymna[aktina_xtypa(gymna, pano, kato, AKTINA_M)].sum())
    return {
        "global_id": s.kleidi,
        "kato_m2": round(float(w.sum()), 3),
        "monosi_kato_m2": round(float(w[me_monosi].sum()), 3),
        "ektheti_monosi_m2": round(ekth, 3),
    }


def elegxos(st: list[Stoixeio], exostes: set[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Καθαρός έλεγχος πάνω σε τρίγωνα: (ευρήματα THP-EKTHETI, πίνακας εξωστών)."""
    st = sorted(st, key=lambda s: s.kleidi)
    monoseis = [s for s in st if s.monosi]
    alla = [s for s in st if not s.monosi]
    tri_alla = np.concatenate([s.tri for s in alla]) if alla else np.zeros((0, 3, 3))
    tri_mon = np.concatenate([s.tri for s in monoseis]) if monoseis else np.zeros((0, 3, 3))
    evrimata: list[dict[str, Any]] = []
    gymna_kato: list[Pinakas] = []
    w_kato: list[Pinakas] = []
    for mon in monoseis:
        p, w, nn = _ektheta(mon, [s for s in st if s is not mon], tri_alla)
        kato = nn[:, 2] < -0.5
        gymna_kato.append(p[kato] + nn[kato] * _EPS)
        w_kato.append(w[kato])
        for emv, kentro in _perioxes(p, w):
            if emv > ANOXI_EMVADOU_M2:
                evrimata.append(
                    {
                        "kodikos": "THP-EKTHETI",
                        "global_id": mon.kleidi,
                        "thesi_m": _thesi(kentro),
                        "emvado_m2": round(emv, 3),
                        "keimeno": f"γυμνή μόνωση {emv:.2f} m² χωρίς τελική στρώση σε απόσταση ≤ {APOSTASI_M:.3f} m",
                    }
                )
    gymna = np.concatenate(gymna_kato) if gymna_kato else np.zeros((0, 3))
    w_g = np.concatenate(w_kato) if w_kato else np.zeros(0)
    pinakas = [_exostis(s, monoseis, tri_mon, gymna, w_g) for s in st if s.kleidi in exostes]
    evrimata.sort(key=lambda e: (e["global_id"], e["thesi_m"]))
    return evrimata, pinakas


def einai_exostis(el: Any) -> bool:
    onoma = str(getattr(el, "Name", None) or "").upper()
    return el.is_a("IfcSlab") and (any(lx in onoma for lx in LEXEIS_EXOSTI) or _ektos(el))


def exagogi(ifc: Path, anatheorisi: str | None = None) -> tuple[dict[str, Any], bytes, bytes]:
    """(δεδομένα, JSON bytes, Markdown bytes). Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f: Any = ifcopenshell.open(str(ifc))
    lista = sorted(
        (
            e
            for e in f.by_type("IfcElement")
            if not e.is_a("IfcFeatureElement") and getattr(e, "GlobalId", None) and e.Representation is not None
        ),
        key=lambda e: str(e.GlobalId),
    )
    geometria = _trigona(f, lista)
    ana_kleidi = {str(e.GlobalId): e for e in lista if e.id() in geometria}
    st = [Stoixeio(kleidi=k, tri=geometria[e.id()], monosi=einai_ylikon_monosis(e)) for k, e in ana_kleidi.items()]
    raw, pinakas = elegxos(st, {k for k, e in ana_kleidi.items() if einai_exostis(e)})

    def pros(k: str) -> dict[str, Any]:
        el = ana_kleidi[k]
        orofos = orofos_tou(el)
        return {
            "onoma": str(el.Name) if el.Name else None,
            "orofos": str(orofos.Name) if orofos is not None and orofos.Name else None,
        }

    exostes = [
        {**x, **pros(x["global_id"]), "teliki_strosi": x["ektheti_monosi_m2"] <= ANOXI_EMVADOU_M2} for x in pinakas
    ]
    dedomena: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {"arxeio": ifc.name, "sha256": _md(ifc, "sha256"), "anatheorisi": anatheorisi},
        "parametroi": {"vima_m": VIMA_M, "apostasi_m": APOSTASI_M, "aktina_m": AKTINA_M, "anoxi_m2": ANOXI_EMVADOU_M2},
        "synopsi": {
            "stoixeia": len(st),
            "stoixeia_monosis": sum(1 for s in st if s.monosi),
            "ektheti": len(raw),
            "exostes": len(exostes),
        },
        "evrimata": [{**e, **pros(e["global_id"]), "varytita": "sfalma"} for e in raw],
        "exostes": exostes,
    }
    return dedomena, _se_bytes(dedomena), se_md(dedomena).encode("utf-8")


def se_md(d: dict[str, Any]) -> str:
    pigi, s = d["pigi_ifc"], d["synopsi"]
    gr = [
        "# Εκτεθειμένη μόνωση (ΘΠ-01, φάση 1)",
        "",
        f"Πηγή: `{pigi['arxeio']}` · αναθεώρηση {_keli(pigi['anatheorisi'])} · sha256 `{pigi['sha256']}`",
        "",
        f"Στοιχεία {s['stoixeia']} · μόνωση {s['stoixeia_monosis']} · περιοχές εκτεθειμένης μόνωσης {s['ektheti']}",
        "",
    ]
    if d["evrimata"]:
        gr += ["| # | Όροφος | Στοιχείο | GlobalId | Θέση (m) | Εμβαδό m² |", "|---|---|---|---|---|---|"]
        for i, e in enumerate(d["evrimata"], 1):
            gr.append(
                f"| {i} | {_keli(e['orofos'])} | {_keli(e['onoma'])} | {e['global_id']} | "
                f"{', '.join(f'{x:.3f}' for x in e['thesi_m'])} | {e['emvado_m2']} |"
            )
    else:
        gr.append("Καμία εκτεθειμένη μόνωση.")
    gr += ["", "## Εξώστες / πρόβολοι", ""]
    if d["exostes"]:
        gr += [
            "| Όροφος | Πλάκα | GlobalId | Κάτω m² | Μόνωση από κάτω m² | Γυμνή μόνωση m² | Τελική στρώση |",
            "|---|---|---|---|---|---|---|",
        ]
        for x in d["exostes"]:
            gr.append(
                f"| {_keli(x['orofos'])} | {_keli(x['onoma'])} | {x['global_id']} | {x['kato_m2']} | "
                f"{x['monosi_kato_m2']} | {x['ektheti_monosi_m2']} | {'ναι' if x['teliki_strosi'] else 'ΟΧΙ'} |"
            )
    else:
        gr.append("Κανένας εξώστης / πρόβολος.")
    return "\n".join(gr) + "\n"
