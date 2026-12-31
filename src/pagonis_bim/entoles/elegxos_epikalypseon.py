"""Εντολή `elegxos-epikalypseon`: διπλά, συνεπίπεδες όψεις, σκληρές συγκρούσεις· μόνο ανάγνωση (pagonis-elegxoi#454)."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..epikalypseis import ARXEIO, Parametroi, elegxos, grapse
from ..epikalypseis.elegxos import ARXEIO_BCF, ARXEIO_MD
from ..epikalypseis.pyli import (
    ARXEIO_PYLIS,
    ARXEIO_PYLIS_BCF,
    ARXEIO_PYLIS_MD,
    VATHMIDES,
    Kommatiasma,
    grapse_pyli,
    pyli,
)

ONOMA = "elegxos-epikalypseon"
PERIGRAFI = "έλεγχος επικαλύψεων (διπλά, z-fighting, συγκρούσεις, κουφώματα): αναφορά + JSON + BCF, μόνο ανάγνωση"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help=f"φάκελος εξόδου ({ARXEIO} + .sha256 + {ARXEIO_MD} + {ARXEIO_BCF})")
    p.add_argument("--anatheorisi", default=None, help="ετικέτα αναθεώρησης για την αναφορά (π.χ. P11)")
    p.add_argument("--parametroi", default=None, help="JSON με ανοχές που αλλάζουν τις προεπιλογές (ΠΑΡ-01)")
    p.add_argument("--nimata", type=int, default=None, help="νήματα του τριγωνισμού (προεπιλογή όλοι οι πυρήνες)")
    g = p.add_argument_group("αυστηρή πύλη (ADR-0029)")
    g.add_argument(
        "--pyli",
        choices=VATHMIDES,
        default=None,
        help="κάθε επικάλυψη θεμιτή ή λάθος: η επίσημη σταματά με ένα λάθος, η πρόχειρη μόνο σε νέο λάθος",
    )
    g.add_argument("--vasi", default=None, help="το μοντέλο βάσης της πρόχειρης βαθμίδας (.ifc)")
    g.add_argument(
        "--eksaireseis", default=None, help="JSON του έργου: όρια, εξαιρέσεις με λόγο και πηγή, συνέχεια όψης"
    )
    g.add_argument("--eksaireseis-prin", default=None, help="το εγκεκριμένο JSON: ό,τι νέο ή αλλαγμένο σταματά")
    g.add_argument("--apothiki", default=None, help="αποθήκη πλεγμάτων (.sqlite), ώστε να μετρά μόνο ό,τι άλλαξε")
    g.add_argument(
        "--apotelesmata",
        default=None,
        help="αποθήκη αποτελεσμάτων (.sqlite): ξαναμετρά μόνο ό,τι άλλαξε. Η έγκριση έκδοσης θέλει έλεγχο χωρίς αυτήν",
    )
    g.add_argument("--diergasies", type=int, default=1, help="διεργασίες για τη μέτρηση των ζευγών (προεπιλογή 1)")
    km = Kommatiasma()
    xoris = "δεν αλλάζει αποτέλεσμα, προεπιλογή"
    g.add_argument(
        "--kommati-m", type=float, default=km.kommati_m, help=f"πλευρά κομματιού, m ({xoris} {km.kommati_m})"
    )
    g.add_argument("--zevgi-partidas", type=int, default=km.zevgi, help=f"ζεύγη ανά παρτίδα ({xoris} {km.zevgi})")
    g.add_argument(
        "--trigona-partidas", type=int, default=km.trigona, help=f"τρίγωνα ανά παρτίδα ({xoris} {km.trigona})"
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας αναφοράς")
    return p


def _trexe_pyli(a: argparse.Namespace, ifc: Path, fakelos: Path) -> int:
    def d(x: str | None) -> Path | None:
        return Path(x) if x else None

    r = pyli(
        ifc,
        a.pyli,
        kanones=d(a.eksaireseis),
        kanones_prin=d(a.eksaireseis_prin),
        vasi=d(a.vasi),
        apothiki=d(a.apothiki),
        nimata=a.nimata,
        diergasies=a.diergasies,
        apotelesmata=d(a.apotelesmata),
        kommatiasma=Kommatiasma(a.kommati_m, a.zevgi_partidas, a.trigona_partidas),
    )
    grammena = grapse_pyli(r, fakelos)
    s = r.dedomena["synolo"]
    syn = r.dedomena["synexeia_opsis"]
    print(
        f"πύλη {a.pyli}: {'περνά' if r.perna else 'ΣΤΑΜΑΤΑ'} · λάθη {s['lathi']}, σταματούν {s['stamatoun']} · "
        f"θεμιτές από IFC {s['themites_ifc']}, από κανόνα {s['themites_kanona']} · "
        f"δηλωμένες αλλά βαθιές {s['dilomenes_vathies']} · "
        f"συνέχεια όψης {'δεν ελέγχθηκε' if syn is None else syn['lathi']} · "
        f"νέες εξαιρέσεις χωρίς έγκριση {len(r.dedomena['nees_eksaireseis'])} → {grammena[2]}"
    )
    return 0 if r.perna else 1


def trexe(a: argparse.Namespace) -> int:
    try:
        if not a.pyli and any((a.vasi, a.eksaireseis, a.eksaireseis_prin, a.apothiki, a.apotelesmata)):
            raise ValueError("--vasi, --eksaireseis, --eksaireseis-prin, --apothiki και --apotelesmata θέλουν --pyli")
        if a.pyli and a.parametroi:
            raise ValueError("--parametroi δεν αλλάζει την πύλη: τα όριά της γράφονται στο --eksaireseis")
        if a.eksaireseis_prin and not a.eksaireseis:
            raise ValueError("--eksaireseis-prin θέλει --eksaireseis")
        fakelos = Path(a.exodos)
        if "public" in {x.casefold() for x in fakelos.resolve().parts}:
            raise ValueError("η αναφορά δεν γράφεται σε φάκελο «public»")
        onomata = (ARXEIO_PYLIS, ARXEIO_PYLIS_MD, ARXEIO_PYLIS_BCF) if a.pyli else (ARXEIO, ARXEIO_MD, ARXEIO_BCF)
        exodoi = [fakelos / n for n in (*onomata, f"{onomata[0]}.sha256")]
        ifc = Path(a.ifc)
        if ifc.is_file() and any(e.exists() and e.samefile(ifc) for e in exodoi):
            raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {ifc}")
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        if a.pyli:
            return _trexe_pyli(a, ifc, fakelos)
        par = Parametroi.apo_arxeio(Path(a.parametroi) if a.parametroi else None)
        apotelesma = elegxos(ifc, anatheorisi=a.anatheorisi, par=par, nimata=a.nimata)
        grammena = grapse(apotelesma, fakelos)
    except (OSError, ValueError, TypeError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synolo"]
    print(
        f"{grammena[0].name}: στοιχεία {s['stoixeia']} · α διπλά {s['a']} · β συνεπίπεδες {s['b']} · "
        f"γ συγκρούσεις {s['g']} · κ κουφώματα {s['k']} · "
        f"εξαιρέθηκαν {s['dilomenes_sxeseis']} δηλωμένα + {s['nomimes_syndeseis']} νόμιμες · "
        f"sha256 {hashlib.sha256(apotelesma.json_bytes).hexdigest()} → {grammena[0].parent}"
    )
    return 1 if s["evrimata"] or s["k"] else 0
