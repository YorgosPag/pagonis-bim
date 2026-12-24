# mypy: disallow-untyped-calls=False
"""ΜΟΥΦ-05: επάρκεια σχαρών εξώστη με τον πίνακα 19 του ΤΟΤΕΕ 2412/86 — μόνο ανάγνωση και αναφορά (#249, #85).

Τα δεδομένα απορροής τα δίνει ο μελετητής στο ίδιο το IFC, σε δικό μας Pset στην ``IfcWasteTerminal``
(όπως στα Revit MEP / DDS-CAD· δεν βγαίνουν αυτόματα από τη γεωμετρία):

``Pagonis_Sxara`` (το πρόθεμα ``Pset_`` είναι δεσμευμένο για το buildingSMART)

* ``F_m2`` (``IfcReal``, > 0): η βρεχόμενη επιφάνεια που αποστραγγίζει η σχάρα, σε m².
* ``Psi`` (``IfcReal``, 0 < ψ ≤ 1): συντελεστής απορροής (πίνακας 20).
* ``Klisi`` (``IfcLabel``): ``1:50``, ``1:66,7`` ή ``1:100`` (οι κλίσεις του πίνακα 19).

Qr = ψ·F·r/10000 με r = 300 l/s·ha (ελάχιστη βροχόπτωση σχεδιασμού, §6.2.8.1). Η Qr συγκρίνεται με την επιτρεπόμενη
Qr του πίνακα 19 για την εσωτερική διάμετρο (ΕΔ) της κατακόρυφης υδρορροής στην οποία καταλήγει η σχάρα (αλυσίδα
θυρών του ``ydrorroes.elegxos``). ΕΔ διαβάζεται μόνο από το προφίλ: ``IfcCircleProfileDef`` (ΕΔ = 2·Radius) ή
``IfcCircleHollowProfileDef`` (ΕΔ = 2·(Radius − WallThickness), #379)· δεν υπάρχει άλλη πηγή ΕΔ στο IFC. Καταστάσεις
ανά σχάρα:

* ``ΕΝΤΑΞΕΙ``: Qr ≤ επιτρεπόμενη Qr.
* ``ΑΝΕΠΑΡΚΗΣ`` (σφάλμα): Qr > επιτρεπόμενη Qr (και όταν η Qr ξεπερνά κάθε τιμή του πίνακα).
* ``ΣΦΑΛΜΑ ΔΙΑΤΟΜΗΣ`` (σφάλμα): κοίλο προφίλ με ΕΔ ≤ 0 (πάχος τοιχώματος ≥ ακτίνα).
* ``ΧΩΡΙΣ ΔΕΔΟΜΕΝΑ``: λείπει ή δεν ισχύει F / ψ / κλίση, ή η σχάρα δεν καταλήγει σε υδρορροή· καμία τιμή δεν μαντεύεται.
* ``ΕΚΤΟΣ ΠΙΝΑΚΑ 19``: η υδρορροή δεν έχει κυκλικό προφίλ (π.χ. ορθογωνική b×h, που δεν μετατρέπεται σε «ισοδύναμη
  ΕΔ») ή η ΕΔ είναι μικρότερη από 50 mm· πάει για απόφαση του Γιώργου.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.unit

from ..moufes.totee import qr_l_s, totee, vrochoptosi_l_s_ha
from .diorthosi import kykliko_profil
from .elegxos import elegxos as _elegxos_ydrorroon

PROSARMOGEAS = "pagonis_bim.ydrorroes.eparkeia_sxaron 1.0"
ARXEIO = "sxares_eparkeia.json"
ARXEIO_MD = "sxares_eparkeia.md"
PSET = "Pagonis_Sxara"
KLISEIS = {"1:50": "1:50", "1:66,7": "1:66.7", "1:66.7": "1:66.7", "1:100": "1:100"}
ANEPARKHS = "ΑΝΕΠΑΡΚΗΣ"
SFALMA_DIATOMIS = "ΣΦΑΛΜΑ ΔΙΑΤΟΜΗΣ"
_APAGOREYMENOS_FAKELOS = "public"


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]

    @property
    def json_bytes(self) -> bytes:
        return (json.dumps(self.dedomena, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def _arithmos(x: Any) -> float | None:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _diametros_mm(f: Any, e: Any) -> float | None:
    """ΕΔ (mm) αν το στοιχείο είναι εξώθηση κυκλικού προφίλ, αλλιώς ``None`` (#379).

    ``IfcCircleProfileDef``: ΕΔ = 2·Radius. ``IfcCircleHollowProfileDef``: ΕΔ = 2·(Radius − WallThickness)·
    ``ValueError`` όταν ΕΔ ≤ 0."""
    profil = kykliko_profil(e)
    if profil is None:
        return None
    klimaka = float(ifcopenshell.util.unit.calculate_unit_scale(f)) * 1000.0
    aktina = float(profil.Radius)
    if profil.is_a("IfcCircleHollowProfileDef"):
        aktina -= float(profil.WallThickness)
    ed = round(2.0 * aktina * klimaka, 3)
    if ed <= 0:
        raise ValueError(
            f"ΕΔ {ed:g} mm ≤ 0: πάχος τοιχώματος {float(profil.WallThickness) * klimaka:g} mm ≥ ακτίνα "
            f"{float(profil.Radius) * klimaka:g} mm"
        )
    return ed


def _grammi(f: Any, s: Any, d: dict[str, Any], stoixeia: dict[str, Any]) -> dict[str, Any]:
    ps = ifcopenshell.util.element.get_psets(s).get(PSET, {})
    f_m2, psi_t = _arithmos(ps.get("F_m2")), _arithmos(ps.get("Psi"))
    klisi = KLISEIS.get(str(ps.get("Klisi", "")).replace(" ", ""))
    grammi: dict[str, Any] = {
        "global_id": d["global_id"],
        "onoma": d["onoma"],
        "orofos": d["orofos"],
        "F_m2": f_m2,
        "psi": psi_t,
        "klisi": klisi,
        "ydrorroi": None,
        "ed_mm": None,
        "ed_pinaka_mm": None,
        "qr_l_s": None,
        "epitrepti_qr_l_s": None,
        "katastasi": "ΧΩΡΙΣ ΔΕΔΟΜΕΝΑ",
        "aitia": "",
    }
    elleipsi = [
        n
        for n, ok in (
            (f"{PSET}.F_m2 (> 0)", f_m2 is not None and f_m2 > 0),
            (f"{PSET}.Psi (0 < ψ ≤ 1)", psi_t is not None and 0 < psi_t <= 1),
            (f"{PSET}.Klisi (1:50, 1:66,7 ή 1:100)", klisi is not None),
        )
        if not ok
    ]
    if elleipsi:
        grammi["aitia"] = "λείπει ή δεν ισχύει: " + ", ".join(elleipsi)
        return grammi
    assert f_m2 is not None and psi_t is not None and klisi is not None
    grammi["qr_l_s"] = round(qr_l_s(psi_t, f_m2), 3)
    if not d["syndedemeni"] or not d["diadromi"]:
        grammi["aitia"] = "η σχάρα δεν καταλήγει σε κατακόρυφη υδρορροή"
        return grammi
    gid = d["diadromi"][-1]
    grammi["ydrorroi"] = gid
    try:
        ed = _diametros_mm(f, stoixeia[gid])
    except ValueError as ex:
        grammi["katastasi"] = SFALMA_DIATOMIS
        grammi["aitia"] = f"κοίλο κυκλικό προφίλ χωρίς ΕΔ: {ex}"
        return grammi
    grammi["ed_mm"] = ed
    if ed is None:
        grammi["katastasi"] = "ΕΚΤΟΣ ΠΙΝΑΚΑ 19"
        grammi["aitia"] = "η υδρορροή δεν έχει κυκλικό προφίλ (ορθογωνική ή άγνωστη διατομή)· χωρίς μετατροπή σε ΕΔ"
        return grammi
    timi = {int(k): float(v) for k, v in totee()["pinakas_19"]["timi"][klisi].items()}
    xamiloteri = [k for k in timi if k <= ed + 1e-6]
    if not xamiloteri:
        grammi["katastasi"] = "ΕΚΤΟΣ ΠΙΝΑΚΑ 19"
        grammi["aitia"] = f"ΕΔ {ed:g} mm μικρότερη από την ελάχιστη του πίνακα ({min(timi)} mm)"
        return grammi
    epitrepti = timi[max(xamiloteri)]
    grammi["epitrepti_qr_l_s"] = epitrepti
    grammi["ed_pinaka_mm"] = max(xamiloteri)
    if grammi["qr_l_s"] <= epitrepti + 1e-9:
        grammi["katastasi"] = "ΕΝΤΑΞΕΙ"
    else:
        grammi["katastasi"] = ANEPARKHS
        grammi["aitia"] = f"Qr {grammi['qr_l_s']:g} l/s > {epitrepti:g} l/s (ΕΔ {max(xamiloteri)} mm, κλίση {klisi})"
    return grammi


def eparkeia(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Έλεγχος επάρκειας σχαρών· η είσοδος μόνο διαβάζεται."""
    f = ifcopenshell.open(str(ifc))
    yd = _elegxos_ydrorroon(ifc).dedomena
    stoixeia = {str(e.GlobalId): e for e in f.by_type("IfcPipeSegment")}
    sxares_ifc = {str(s.GlobalId): s for s in f.by_type("IfcWasteTerminal")}
    grammes = [_grammi(f, sxares_ifc[d["global_id"]], d, stoixeia) for d in yd["sxares"]]
    grammes.sort(key=lambda g: g["global_id"])
    ana: dict[str, int] = {}
    for g in grammes:
        ana[g["katastasi"]] = ana.get(g["katastasi"], 0) + 1
    raw = ifc.read_bytes()
    dedomena = {
        "ekdosi_sxhmatos": 1,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "anatheorisi": anatheorisi,
        },
        "parametroi": {
            "r_l_s_ha": {
                "timi": vrochoptosi_l_s_ha(),
                "pigi": totee()["elaxisti_vrochoptosi_l_s_ha"]["pigi"],
            },
            "pinakas_19": {"timi": "βλ. totee_2412_86.json", "pigi": totee()["pinakas_19"]["pigi"]},
            "pset": {"timi": PSET, "pigi": "απόφαση συντονιστή 22/12/2026 (ΜΟΥΦ-05, #249)"},
        },
        "sxares": grammes,
        "synolo": {
            "sxares": len(grammes),
            "ana_katastasi": dict(sorted(ana.items())),
            "aneparkeis": ana.get(ANEPARKHS, 0),
            "sfalmata": ana.get(SFALMA_DIATOMIS, 0),
            "ekkremoun": ana.get("ΧΩΡΙΣ ΔΕΔΟΜΕΝΑ", 0) + ana.get("ΕΚΤΟΣ ΠΙΝΑΚΑ 19", 0),
        },
    }
    return Apotelesma(dedomena)


def md_bytes(a: Apotelesma) -> bytes:
    d = a.dedomena
    s, p = d["synolo"], d["pigi_ifc"]
    gr = [
        "# Επάρκεια σχαρών εξώστη — πίνακας 19 ΤΟΤΕΕ 2412/86 (ΜΟΥΦ-05)",
        "",
        f"Πηγή: `{p['arxeio']}` · sha256 `{p['sha256']}` · αναθεώρηση {p['anatheorisi'] or '—'}",
        "",
        f"Σχάρες {s['sxares']} · ανεπαρκείς {s['aneparkeis']} · σφάλματα διατομής {s['sfalmata']} · "
        f"εκκρεμούν (χωρίς δεδομένα / εκτός πίνακα) {s['ekkremoun']}",
        "",
        "| Σχάρα | Όροφος | F m² | ψ | Κλίση | ΕΔ mm | Qr l/s | Επιτρ. Qr l/s | Κατάσταση | Αιτία |",
        "|---|---|---:|---:|---|---:|---:|---:|---|---|",
    ]

    def t(x: Any) -> str:
        return "—" if x is None else f"{x:g}" if isinstance(x, (int, float)) else str(x)

    for g in d["sxares"]:
        gr.append(
            f"| `{g['global_id']}` {g['onoma'] or ''} | {g['orofos']} | {t(g['F_m2'])} | {t(g['psi'])} | "
            f"{t(g['klisi'])} | {t(g['ed_mm'])} | {t(g['qr_l_s'])} | {t(g['epitrepti_qr_l_s'])} | "
            f"{g['katastasi']} | {g['aitia']} |"
        )
    gr += ["", "## Παράμετροι και πηγές", ""]
    gr += [f"- `{k}` = {v['timi']} — {v['pigi']}" for k, v in sorted(d["parametroi"].items())]
    return ("\n".join(gr) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, Markdown και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    if _APAGOREYMENOS_FAKELOS in {x.casefold() for x in fakelos.resolve().parts}:
        raise ValueError("η αναφορά δεν γράφεται σε φάκελο «public»")
    fakelos.mkdir(parents=True, exist_ok=True)
    ap = []
    for onoma, periexomeno in ((ARXEIO, a.json_bytes), (ARXEIO_MD, md_bytes(a))):
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        ap.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_text(f"{hashlib.sha256(a.json_bytes).hexdigest()}  {ARXEIO}\n", encoding="utf-8")
    ap.append(athroisma)
    return ap
