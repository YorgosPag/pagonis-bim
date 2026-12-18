"""Γραμμή εντολών: `python -m pagonis_bim <εντολή>`.

roi      --ergo KOLEVO --dokimi [--riza C:\\PAGONIS_BIM] [--apotyxia-se <στάδιο>]   (Κ-094 Φ1, BLD-03)
kanones  [--pigi vendor/c4d_snapshot] [--md αναφορά.md] [--json αναφορά.json]     (BLD-04)
mitroo   metafora | paragogi | elegxos  ·  kanonas neos --prosxedio <πρόχειρο.json>     (ΣΥΜΠ-03)
dedomena3d <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P03]                       (ΣΥΓ-Δ)
ids      <μοντέλο.ifc> <κανόνες.ids> <φάκελος εξόδου> [--anatheorisi P03]           (ΣΥΓ-09)
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

from .dedomena3d import INDEX, exagogi, grapse
from .ids import elegxos as ids_elegxos
from .ids import grapse as ids_grapse
from .mitroo.apothiki import FAKELOS_PROEPILOGI as MITROO_PROEPILOGI
from .mitroo.entoles import prosthese_entoles
from .roi import Plaisio, grapse_anafora, trexe_roi
from .roi.ektelestis import ONOMA_ERGOU
from .roi.stadia_dokimis import SEIRA, stadia_dokimis

RIZA_PROEPILOGI = Path(r"C:\PAGONIS_BIM")
SNAPSHOT_PROEPILOGI = Path(__file__).resolve().parents[2] / "vendor" / "c4d_snapshot"


def _roi(a: argparse.Namespace) -> int:
    if not ONOMA_ERGOU.match(a.ergo):
        print(f"✗ όνομα έργου «{a.ergo}»: μόνο κεφαλαία λατινικά, ψηφία, _", file=sys.stderr)
        return 2
    if not a.dokimi:
        print(
            "✗ μόνο --dokimi προς το παρόν: τα πραγματικά στάδια συνδέονται μετά τον πιλότο (νέο εισιτήριο)",
            file=sys.stderr,
        )
        return 2
    fakelos_ergou = Path(a.riza) / a.ergo
    if not fakelos_ergou.is_dir():
        print(f"✗ δεν υπάρχει ο φάκελος του έργου: {fakelos_ergou}", file=sys.stderr)
        return 2
    sfragida = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    logs = fakelos_ergou / "LOGS"
    plaisio = Plaisio(a.ergo, fakelos_ergou, logs / f"roi_{a.ergo}_{sfragida}", dokimi=True)
    anafora = trexe_roi(stadia_dokimis(a.apotyxia_se), plaisio)
    p_json, p_md = grapse_anafora(anafora, logs, sfragida)
    print(
        f"{'✓' if anafora['katastasi'] == 'ok' else '✗'} ροή {a.ergo} (δοκιμή): {anafora['katastasi']}, "
        f"δημοσιεύτηκε: {'ναι' if anafora['dimosieythike'] else 'ΟΧΙ'}\n  {p_json}\n  {p_md}"
    )
    return 0 if anafora["katastasi"] == "ok" else 1


def _kanones(a: argparse.Namespace) -> int:
    from .kanones import anafora as an
    from .kanones.pigi import fortose
    from .kanones.sxhma import epikyrosi_fakelou

    try:
        pigi = fortose(Path(a.pigi))
        d = an.dedomena(pigi)
        d["sxhma"] = epikyrosi_fakelou(Path(a.pigi))  # JSON Schema (BLD-07): ευρήματα ανά αρχείο
    except (OSError, ValueError, SyntaxError) as e:  # λείπει / δεν διαβάζεται / άκυρο JSON ή Python
        print(f"✗ κανόνες: {e}", file=sys.stderr)
        return 2
    if a.json:
        Path(a.json).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.md:
        Path(a.md).write_text(an.markdown(pigi, datetime.now().strftime("%d/%m/%Y")), encoding="utf-8")
    sxhma = {k: len(v) for k, v in d["sxhma"].items()}
    print(f"κανόνες: {d['plithos']} · ευρήματα: {d['ana_kategoria'] or 'κανένα'} · σχήμα: {sxhma}")
    return 0


def _dedomena3d(a: argparse.Namespace) -> int:
    try:
        apotelesma = exagogi(Path(a.ifc), a.anatheorisi)
        grammena = grapse(apotelesma, Path(a.exodos))
    except (
        OSError,
        ValueError,
        RuntimeError,
    ) as e:  # λείπει / δεν διαβάζεται το IFC, έξοδος εκτός σχήματος ή σε public
        print(f"✗ dedomena3d: {e}", file=sys.stderr)
        return 2
    d = apotelesma.index
    for o in d["orofoi"]:
        print(f"{o['arxeio']}: {o['stoixeia']} στοιχεία · {o['bytes']} bytes · sha256 {o['sha256']}")
    print(
        f"{INDEX}: {len(d['orofoi'])} όροφοι · κάναβοι {len(d['kanavos'])} · έγγραφα {len(d['eggrafa'])} · "
        f"βορράς από {d['voras']['pigi']} ({d['voras']['gonia_moires']}°) → {grammena[-1].parent}"
    )
    return 0


def _ids(a: argparse.Namespace) -> int:
    try:
        apotelesma = ids_elegxos(Path(a.ifc), Path(a.kanones), a.anatheorisi)
        grammena = ids_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:  # λείπει / δεν διαβάζεται IFC ή IDS, IDS εκτός IDS 1.0, έξοδος σε public
        print(f"✗ ids: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    for p in d["prodiagrafes"]:
        print(
            f"{p['kodikos']} {p['katastasi']}: {p['onoma']} · εφαρμόσιμα {p['efarmosima']} · αποτυχίες {p['apotyxies']}"
        )
    s = d["synopsi"]
    print(
        f"{grammena[0].name}: {s['katastasi']} · προδιαγραφές {s['epityxeis']}/{s['prodiagrafes']} επιτυχείς · "
        f"στοιχεία με ελλείψεις {s['stoixeia_me_elleipseis']}/{s['stoixeia']} · sha256 {apotelesma.sha256} "
        f"→ {grammena[0].parent}"
    )
    return 0


def kataskevi_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m pagonis_bim", description="Ροή BIM του γραφείου Παγώνη")
    sub = ap.add_subparsers(dest="entoli", required=True)
    r = sub.add_parser("roi", help="ροή Κ-094 Φ1: εξαγωγή → έλεγχοι → σύγκριση → πρόχειρο σελίδας")
    r.add_argument("--ergo", required=True, help="π.χ. KOLEVO")
    r.add_argument("--dokimi", action="store_true", help="με ψεύτικα στάδια (το μόνο διαθέσιμο ως τον πιλότο)")
    r.add_argument("--riza", default=str(RIZA_PROEPILOGI), help=r"φάκελος έργων (προεπιλογή C:\PAGONIS_BIM)")
    r.add_argument("--apotyxia-se", choices=SEIRA, help="δοκιμή: το στάδιο αυτό αποτυγχάνει")
    r.set_defaults(synartisi=_roi)
    k = sub.add_parser("kanones", help="διασταύρωση μητρώου / NK_PLAN / json (BLD-04)")
    k.add_argument("--pigi", default=str(SNAPSHOT_PROEPILOGI), help="φάκελος με το αντίγραφο των τριών αρχείων")
    k.add_argument("--md", help="αναφορά markdown")
    k.add_argument("--json", help="αναφορά JSON")
    k.set_defaults(synartisi=_kanones)
    d = sub.add_parser("dedomena3d", help="δεδομένα IFC για το 3D: Pset / Qto, κάναβος, έγγραφα, βορράς (ΣΥΓ-Δ)")
    d.add_argument("ifc", help="το μοντέλο (.ifc)")
    d.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    d.add_argument("--anatheorisi", help="π.χ. P03 (γράφεται στο pigi_ifc, όπως στα GLB)")
    d.set_defaults(synartisi=_dedomena3d)
    i = sub.add_parser("ids", help="έλεγχος πληρότητας κατά buildingSMART IDS 1.0 (ifctester), ανά GlobalId (ΣΥΓ-09)")
    i.add_argument("ifc", help="το μοντέλο (.ifc)")
    i.add_argument("kanones", help="οι απαιτήσεις πληροφορίας (.ids, IDS 1.0)")
    i.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    i.add_argument("--anatheorisi", help="π.χ. P03 (γράφεται στο pigi_ifc)")
    i.set_defaults(synartisi=_ids)
    prosthese_entoles(sub, MITROO_PROEPILOGI)
    return ap


def _asfalis_konsola() -> None:
    """Κονσόλα Windows (cp1253): τα ελληνικά τυπώνονται, σύμβολα όπως ✓ → γίνονται «?» αντί για κατάρρευση."""
    for roi in (sys.stdout, sys.stderr):
        if hasattr(roi, "reconfigure"):
            roi.reconfigure(errors="replace")


def main(argv: Sequence[str] | None = None) -> int:
    _asfalis_konsola()
    a = kataskevi_parser().parse_args(argv)
    synartisi: Callable[[argparse.Namespace], int] = a.synartisi
    return synartisi(a)
