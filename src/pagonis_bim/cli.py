"""Γραμμή εντολών: `python -m pagonis_bim <εντολή>`.

roi      --ergo <ΕΡΓΟ> --dokimi [--riza <φάκελος έργων>] [--apotyxia-se <στάδιο>]   (Κ-094 Φ1, BLD-03)
kanones  [--pigi vendor/c4d_snapshot] [--md αναφορά.md] [--json αναφορά.json]     (BLD-04)
mitroo   metafora | paragogi | elegxos  ·  kanonas neos --prosxedio <πρόχειρο.json>     (ΣΥΜΠ-03)
dedomena3d <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P03]                       (ΣΥΓ-Δ)
ids      <μοντέλο.ifc> <κανόνες.ids> <φάκελος εξόδου> [--anatheorisi P03]           (ΣΥΓ-09)
emvada   <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P03]                          (ΕΜΒ-01)
koufomata <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P03]                         (ΣΧΕ-02)
koufomata-onomata <μοντέλο.ifc> <φάκελος εξόδου> | --diorthosi <νέο.ifc> [--force]     (ΚΟΥΦ-01)
fotistika <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P03]                         (ΦΩΤ-02)
fotismos <μοντέλο.ifc> <φάκελος εξόδου> [--fotometria φάκελος] [--katigoria 5.1.1] [--mf 0.8]  (ΦΩΤ-02 φ.2)
keluphos <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P04]                          (ΘΚΕ-01)
kagkela  <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P03] [--ola-ta-domika]  (ΚΑΓ-01)
kagkela-pinakas <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P03]                   (ΚΑΓ-01, πίνακας)
exostes  <μοντέλο.ifc> <φάκελος εξόδου> [--ola] [--elaxisto-paxos IfcSlab=μ --pigi-paxous "…"]
         [--diorthosi-paxos μ --pigi-paxous "…" --exodos-ifc <νέο.ifc> [--global-id …]]       (ΕΞΩ-ΓΕΩ-01)
plakes   <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P03]                          (ΠΛΑΚ-01)
kagkela-statiki <μοντέλο.ifc> <φάκελος εξόδου> [--katigoria A] [--anatheorisi P03]   (ΚΑΓ-01, στατικός)
kagkela-vivliothiki <μοντέλο.ifc> <νέο.ifc> [--typos ΚΑΓΚΕΛΟ=KAG_RAVDOI_PLAI …] [--force] | --lista (ΚΑΓ-01)
toixoi   <μοντέλο.ifc> <νέο.ifc>                                                     (ΤΟΙΧ-01, entoles/toixoi.py)
kagkela-keno <μοντέλο.ifc> <νέο.ifc> [--keno 0.04] [--force]           (ΚΑΓ-01 διόρθωση, γωνίες ΚΑΤ-01)
marmara-kommatia <μοντέλο.ifc> <νέο.ifc> [--megisto-mikos 1.50] [--armos 0.003]   (ΚΑΤ-01 σημ. 2)
ydrorroes <μοντέλο.ifc> <νέο.ifc> [--klisi 0.02] [--perithorio 0.01]                 (ΔΙΚ-01)
ydrorroes-elegxos <μοντέλο.ifc> <φάκελος εξόδου> [--klisi 0.02] [--anatheorisi P04]  (ΔΙΚ-01, μόνο έλεγχος)
sygkrisi <παλιό.ifc> <νέο.ifc> <φάκελος εξόδου>                                  (ΕΚΔ-01, entoles/sygkrisi.py)
limnasmata <μοντέλο.ifc> <φάκελος εξόδου> [--elaxisti-klisi %] [--anatheorisi P03] [--ektethimena …]  (ΛΙΜ-01)
epipla   <κάτοψη.dxf> <μοντέλο.ifc> <φάκελος εξόδου> [--orofos ΟΝΟΜΑ] [--monada-dxf mm|cm|m]          (ΕΠΙΠ-01)
tomi     <μοντέλο.ifc> (<ορισμός.json> | --axonas x|y --thesi μ --fora +|- --vathos μ) <φάκελος εξόδου>  (ΤΟΜ-02.1)
katalogos-kopis <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P04]                   (ΚΑΤ-01 σημ. 3)
fora     <μοντέλο.ifc|.glb> [--diorthosi <νέο.ifc> | --sterea] [--anafora <αναφορά.json>]  (ΦΟΡΑ-01)
tomi     <μοντέλο.ifc> (<ορισμός.json> | --axonas x|y --thesi μ --fora +|- --vathos μ) <φάκελος εξόδου>
         [--anatheorisi P01]                                                       (ΤΟΜ-02.1 / 02.2)
glb-klasi <φάκελος GLB> <μοντέλο.ifc> <φάκελος εξόδου> [--synoda <α.ifc> <β.ifc> …]     (ΚΛΑΣΗ-01, #581)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

import ifcopenshell

from .dedomena3d import INDEX, exagogi, grapse
from .emvada import exagogi as emvada_exagogi
from .emvada import grapse as emvada_grapse
from .entoles import prosthese as prosthese_entoles_mitroou
from .epipla import epipla as epipla_ektelesi
from .fora import elegxos as fora_elegxos
from .fora import elegxos_glb as fora_elegxos_glb
from .fora import elegxos_stereon as fora_elegxos_stereon
from .fotismos import EMPODIA as FOTISMOS_EMPODIA
from .fotismos import exagogi as fotismos_exagogi
from .fotismos import grapse as fotismos_grapse
from .fotistika import exagogi as fotistika_exagogi
from .fotistika import grapse as fotistika_grapse
from .glb_klasi import emploutise as glb_klasi_emploutise
from .ids import elegxos as ids_elegxos
from .ids import grapse as ids_grapse
from .kagkela import elegxos as kagkela_elegxos
from .kagkela import grapse as kagkela_grapse
from .kagkela.diorthosi import KENO_STOXOS_M
from .kagkela.diorthosi import arxeio_anaforas as kagkela_keno_anafora
from .kagkela.diorthosi import diorthosi as kagkela_diorthosi
from .kagkela.pinakas import grapse as kagkela_pinakas_grapse
from .kagkela.pinakas import pinakas as kagkela_pinakas
from .kagkela.statiki import KATIGORIA_PROEPILOGI, PINAKAS_6_12
from .kagkela.statiki import elegxos as kagkela_statiki_elegxos
from .kagkela.statiki import grapse as kagkela_statiki_grapse
from .kagkela.vivliothiki import arxeio_anaforas as kagkela_arxeio_anaforas
from .kagkela.vivliothiki import pinakas_md as kagkela_pinakas_typon
from .kagkela.vivliothiki import vivliothiki as kagkela_vivliothiki
from .katalogos import exagogi as katalogos_exagogi
from .katalogos import grapse as katalogos_grapse
from .keluphos import exagogi as keluphos_exagogi
from .keluphos import grapse as keluphos_grapse
from .koufomata import exagogi as koufomata_exagogi
from .koufomata import grapse as koufomata_grapse
from .koufomata import onomata as koufomata_onomata
from .limnasmata import ELAXISTI_KLISI_PCT as LIM_ELAXISTI_KLISI
from .limnasmata import PERGOLA_LEXEIS as LIM_PERGOLA
from .limnasmata import Plagia as LimPlagia
from .limnasmata import exagogi as limnasmata_exagogi
from .limnasmata import grapse as limnasmata_grapse
from .marmara import ARMOS_M as MARMARA_ARMOS
from .marmara import MEGISTO_MIKOS_M as MARMARA_MEGISTO
from .marmara import kommatia as marmara_kommatia
from .mitroo.apothiki import FAKELOS_PROEPILOGI as MITROO_PROEPILOGI
from .mitroo.entoles import prosthese_entoles
from .plakes import elegxos as plakes_elegxos
from .plakes import grapse as plakes_grapse
from .roi import Plaisio, grapse_anafora, trexe_roi
from .roi.ektelestis import ONOMA_ERGOU
from .roi.stadia_dokimis import SEIRA, stadia_dokimis
from .tomi import apo_arxeio as tomi_apo_arxeio
from .tomi import apo_parametrous as tomi_apo_parametrous
from .tomi import grapse as tomi_grapse
from .tomi import tome as tomi_tome
from .tomi.etiketes_koufomaton import APOSTASI_MM as ETIKETA_APOSTASI_MM
from .tomi.etiketes_koufomaton import THESEIS as ETIKETA_THESEIS
from .tomi.etiketes_koufomaton import YPSOS_MM as ETIKETA_YPSOS_MM
from .tomi.etiketes_koufomaton import Parametroi as ParametroiEtiketon
from .ydrorroes import diorthosi as ydrorroes_diorthosi
from .ydrorroes.elegxos import ARXEIO as YDR_ARXEIO
from .ydrorroes.elegxos import elegxos as ydrorroes_elegxos
from .ydrorroes.elegxos import grapse as ydrorroes_grapse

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


def _emvada(a: argparse.Namespace) -> int:
    try:
        apotelesma = emvada_exagogi(Path(a.ifc), a.anatheorisi)
        grammena = emvada_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ emvada: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    for ak in d["ana_akinito"]:
        for t in ak["emvada"]:
            print(
                f"ακίνητο {ak['akinito']}: {t['orismos']} = {t['synolo_m2']} m² (χωρίς τιμή: {t['xoroi_xoris_timi']})"
            )
    print(f"{grammena[0].name}: χώροι {len(d['xoroi'])} · sha256 {apotelesma.sha256} → {grammena[0].parent}")
    return 0


def _koufomata(a: argparse.Namespace) -> int:
    try:
        apotelesma = koufomata_exagogi(Path(a.ifc), a.anatheorisi)
        grammena = koufomata_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ koufomata: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    print(
        f"{grammena[0].name}: κουφώματα {len(d['koufomata'])} · αναφορές {len(d['anafores'])} · "
        f"sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def _koufomata_onomata(a: argparse.Namespace) -> int:
    try:
        if a.diorthosi:
            ap = koufomata_onomata.diorthosi(Path(a.ifc), Path(a.exodos), a.force)
            koufomata_onomata.arxeio_anaforas_diorthosis(Path(a.exodos)).write_bytes(ap.periexomeno)
            print(
                f"{Path(a.exodos).name}: μετονομασίες μερών {ap.anafora['synopsi']['metonomasies']} · "
                f"αναφορά {koufomata_onomata.arxeio_anaforas_diorthosis(Path(a.exodos)).name}"
            )
            return 0
        ap, grammena = koufomata_onomata.anafora(Path(a.ifc), Path(a.exodos), a.force)
    except (OSError, ValueError) as e:
        print(f"✗ koufomata-onomata: {e}", file=sys.stderr)
        return 2
    s = ap.anafora["synopsi"]
    print(
        f"{grammena[0].name}: κουφώματα {s['koufomata']} · μέρη {s['meri']} · προτάσεις {s['protaseis']} · "
        f"σφάλματα {s['sfalmata']} · προειδοποιήσεις {s['proeidopoiiseis']} → {grammena[0].parent}"
    )
    return 0


def _katalogos(a: argparse.Namespace) -> int:
    try:
        apotelesma = katalogos_exagogi(Path(a.ifc), a.anatheorisi)
        grammena = katalogos_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ katalogos-kopis: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    for o in d["orofoi"]:
        m, k = o["synopsi"]["marmaro"], o["synopsi"]["kagkelo"]
        print(f"{o['orofos']}: μάρμαρα {m['kommatia']} · κάγκελα {k['kommatia']} · γραμμές {len(o['grammes'])}")
    print(f"{grammena[0].name}: αναφορές {len(d['anafores'])} · sha256 {apotelesma.sha256} → {grammena[0].parent}")
    return 0


def _ydrorroes_elegxos(a: argparse.Namespace) -> int:
    try:
        fakelos = Path(a.exodos)
        # Έλεγχοι εξόδου ΠΡΙΝ από την ανάλυση (public, υπάρχουσα έξοδος, έξοδος πάνω στο IFC εισόδου).
        if "public" in {x.casefold() for x in fakelos.resolve().parts}:
            raise ValueError("η αναφορά δεν γράφεται σε φάκελο «public»")
        exodoi = [fakelos / n for n in (YDR_ARXEIO, "ydrorroes_elegxos.md", f"{YDR_ARXEIO}.sha256")]
        ifc = Path(a.ifc)
        if ifc.is_file() and any(e.exists() and e.samefile(ifc) for e in exodoi):
            raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {ifc} (ούτε με --force)")
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        apotelesma = ydrorroes_elegxos(ifc, klisi=a.klisi, anatheorisi=a.anatheorisi)
        grammena = ydrorroes_grapse(apotelesma, fakelos)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:  # όχι IFC ⇒ 2, όχι traceback
        print(f"✗ ydrorroes-elegxos: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synolo"]
    print(
        f"{grammena[0].name}: αποτέλεσμα {s['apotelesma']} · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · σχάρες {s['syndedemenes']}/{s['sxares']} συνδεδεμένες · "
        f"sha256 {hashlib.sha256(apotelesma.json_bytes).hexdigest()} → {grammena[0].parent}"
    )
    return 1 if s["sfalmata"] else 0


def _ydrorroes(a: argparse.Namespace) -> int:
    try:
        apotelesma = ydrorroes_diorthosi(Path(a.ifc), Path(a.exodos), klisi=a.klisi, perithorio=a.perithorio)
    except (OSError, ValueError) as e:
        print(f"✗ ydrorroes: {e}", file=sys.stderr)
        return 2
    anafora = apotelesma.arxeio.with_name(apotelesma.arxeio.name + ".ydrorroes.json")
    anafora.write_bytes(apotelesma.periexomeno)
    s = apotelesma.anafora["synolo"]
    print(
        f"{apotelesma.arxeio.name}: αλυσίδες {s['alysides']} · γωνίες {s['gonies']} · ανοίγματα {s['anoigmata']} · "
        f"νέα κομμάτια {s['nea_tmimata']} · θύρες {s['thyres']} · συνδέσεις {s['syndeseis']} · "
        f"σχάρες χωρίς σύνδεση {len(s['sxares_asyndetes'])} · παρακάμφθηκαν {s['parakampsi']} · αναφορά {anafora.name}"
    )
    return 0


def _kagkela_keno(a: argparse.Namespace) -> int:
    try:
        apotelesma = kagkela_diorthosi(Path(a.ifc), Path(a.exodos), a.keno, antikatastasi=a.force)
    except (OSError, ValueError) as e:
        print(f"✗ kagkela-keno: {e}", file=sys.stderr)
        return 2
    anafora = kagkela_keno_anafora(apotelesma.arxeio)
    anafora.write_bytes(apotelesma.periexomeno)
    d = apotelesma.anafora
    for g in d["kagkela"]:
        if g["energeia"] in ("diorthothike", "gonia"):
            print(
                f"{g['global_id']} {g['onoma']}: κενό {g['keno_prin_m']} → {g['keno_meta_m']} μ. · "
                f"Δz {g['dz_m']} · μέρη {len(g['meri'])}"
            )
    s = d["synopsi"]
    print(
        f"{apotelesma.arxeio.name}: κάγκελα {s['kagkela']} · διορθώθηκαν {s['diorthothikan']} · εντός {s['entos']} · "
        f"φάλτσες γωνίες {s['gonies']} · παράκαμψη {s['paraleipsi']} · αναφορά {anafora.name}"
    )
    return 0


def _marmara(a: argparse.Namespace) -> int:
    try:
        apotelesma = marmara_kommatia(Path(a.ifc), Path(a.exodos), a.megisto_mikos, a.armos)
    except (OSError, ValueError) as e:
        print(f"✗ marmara-kommatia: {e}", file=sys.stderr)
        return 2
    anafora = apotelesma.arxeio.with_name(apotelesma.arxeio.name + ".marmara_kommatia.json")
    anafora.write_bytes(apotelesma.periexomeno)
    d = apotelesma.anafora
    for g in d["marmara"]:
        if g["energeia"] == "kommatia":
            mikoi = ", ".join(f"{k['mikos_m']:.3f}" for k in g["kommatia"])
            print(
                f"{g['global_id']} {g['onoma']}: κομμάτια {len(g['kommatia'])} ({mikoi} μ.) · γωνίες {g['gonies_deg']}"
            )
    s = d["synopsi"]
    print(
        f"{apotelesma.arxeio.name}: μάρμαρα {s['marmara']} · κόπηκαν {s['kopikan']} · κομμάτια {s['kommatia']} · "
        f"παράκαμψη {s['paraleipsi']} · αναφορά {anafora.name}"
    )
    return 0


def _epipla(a: argparse.Namespace) -> int:
    try:
        apotelesma = epipla_ektelesi(Path(a.dxf), Path(a.ifc), Path(a.exodos), orofos=a.orofos, monada_dxf=a.monada_dxf)
    except (OSError, ValueError) as e:
        print(f"✗ epipla: {e}", file=sys.stderr)
        return 2
    anafora = apotelesma.arxeio.with_name("epipla.json")
    anafora.write_bytes(apotelesma.periexomeno)
    d = apotelesma.anafora
    for xoros, plithi in d["ana_xoro"].items():
        print(f"χώρος {xoros}: " + " · ".join(f"{k} {n}" for k, n in plithi.items()))
    agnosta = ", ".join(f"{a['block']} ×{a['plithos']}" for a in d["agnosta"]) or "κανένα"
    print(
        f"{apotelesma.arxeio.name}: έπιπλα {len(d['epipla'])} (χωρίς χώρο {len(d['xoris_xoro'])}) · "
        f"φρεάτια {len(d['freatia'])} · άγνωστα blocks: {agnosta} · αναφορά {anafora.name}"
    )
    return 0


def _kagkela_vivliothiki(a: argparse.Namespace) -> int:
    if a.lista:
        print(kagkela_pinakas_typon(), end="")
        return 0
    if a.ifc is None or a.exodos is None:
        print("✗ kagkela-vivliothiki: χρειάζονται <μοντέλο.ifc> και <νέο.ifc> (ή --lista)", file=sys.stderr)
        return 2
    anatheseis: dict[str, str] = {}
    for zevgos in a.typos:
        kagkelo, _, kodikos = zevgos.rpartition("=")
        if not kagkelo or not kodikos:
            print(f"✗ kagkela-vivliothiki: «{zevgos}»: γράψε ΚΑΓΚΕΛΟ=ΚΩΔΙΚΟΣ", file=sys.stderr)
            return 2
        anatheseis[kagkelo] = kodikos
    try:
        apotelesma = kagkela_vivliothiki(Path(a.ifc), Path(a.exodos), anatheseis, antikatastasi=a.force)
    except (OSError, ValueError) as e:
        print(f"✗ kagkela-vivliothiki: {e}", file=sys.stderr)
        return 2
    anafora = kagkela_arxeio_anaforas(apotelesma.arxeio)
    anafora.write_bytes(apotelesma.periexomeno)
    d = apotelesma.anafora
    for t in d["typoi"]:
        print(f"{t['kodikos']}: {t['energeia']} ({len(t['allages'])} αλλαγές)")
    for an in d["anatheseis"]:
        print(f"{an['kagkelo']} ({an['globalid']}): {an['apo'] or '—'} → {an['se']}")
    for p in d["proeidopoiiseis"]:
        print(f"⚠ {p}")
    print(f"{apotelesma.arxeio.name}: sha256 {d['exodos']['sha256']} · αναφορά {anafora.name}")
    return 0


def _fora_sterea(a: argparse.Namespace) -> int:
    montelo = Path(a.montelo)
    eksaireseis, prin = (Path(x) if x else None for x in (a.eksaireseis, a.eksaireseis_prin))
    apotelesma = fora_elegxos_stereon(montelo, eksaireseis, prin)
    d = apotelesma.anafora
    if a.anafora:
        Path(a.anafora).write_bytes(apotelesma.periexomeno)
    for st in d["stoixeia"]:
        if st["aitia_eksairesis"] is None:
            koufoma = f" κούφωμα {st['koufoma']}" if "koufoma" in st else ""
            print(f"{st['eidos']} {st['global_id']} {st['klasi']} {st['onoma']} {st['m2']} m2{koufoma}")
    for st in d["nees_eksaireseis"]:
        print(f"νέα εξαίρεση {st['global_id']} {st['eidos']}: δεν υπήρχε στην προηγούμενη λίστα")
    for st in d["eksaireseis_pou_lythikan"]:
        print(f"εξαίρεση για διαγραφή {st['global_id']} {st['eidos']}: δεν βρέθηκε πια")
    s = d["synopsi"]
    print(
        f"{montelo.name}: στερεά {s['sterea']} · ανοιχτά {s['anoixto']} · αναποδογυρισμένα {s['anapodo']} · "
        f"πάνω σε κούφωμα {s['skepazei']} · ΔΕΝ ΕΛΕΓΧΘΗΚΑΝ {s['den_elegxthikan']}"
    )
    print(
        f"δηλωμένες εξαιρέσεις {s['eksaireseis']} (λύθηκαν {s['eksaireseis_pou_lythikan']}, "
        f"νέες {s['nees_eksaireseis']}) · ευρήματα εκτός λίστας {s['ektos_listas']}"
    )
    if eksaireseis and not prin:
        print("χωρίς --eksaireseis-prin δεν ελέγχθηκε αν η λίστα μεγάλωσε")
    return 1 if apotelesma.lathos else 0


def _fora(a: argparse.Namespace) -> int:
    montelo = Path(a.montelo)
    diorthosi = Path(a.diorthosi) if a.diorthosi else None
    try:
        if a.sterea:
            if montelo.suffix.lower() == ".glb" or diorthosi is not None:
                raise ValueError("ο έλεγχος στερεών (--sterea) διαβάζει μόνο IFC και δεν διορθώνει")
            return _fora_sterea(a)
        if a.eksaireseis or a.eksaireseis_prin:
            raise ValueError("οι εξαιρέσεις ισχύουν μόνο με το --sterea")
        if montelo.suffix.lower() == ".glb":
            if diorthosi is not None:
                raise ValueError("το GLB μόνο ελέγχεται· η διόρθωση γίνεται στο IFC και το GLB ξαναβγαίνει")
            apotelesma = fora_elegxos_glb(montelo)
        else:
            apotelesma = fora_elegxos(montelo, diorthosi)
        if a.anafora:
            Path(a.anafora).write_bytes(apotelesma.periexomeno)
        elif apotelesma.arxeio is not None:
            apotelesma.arxeio.with_name(apotelesma.arxeio.name + ".fora.json").write_bytes(apotelesma.periexomeno)
    except (OSError, ValueError) as e:
        print(f"✗ fora: {e}", file=sys.stderr)
        return 2
    d = apotelesma.anafora
    for st in d["stoixeia"]:
        print(
            f"{st['global_id']} {st['onoma']}: τρίγωνα {st['trigona']} · αντιστροφές {st['antistrofes']} · "
            f"συγκρούσεις {st['sygkrouseis']} · ακμές >2 τριγώνων {st['pollaples_akmes']} · "
            f"όγκος {st['ogkos_prin']} → {st['ogkos_meta']}"
        )
    s = d["synopsi"]
    print(
        f"{montelo.name}: με πρόβλημα {s['me_provlima']} · αντιστροφές {s['antistrofes']} · μένουν {s['apomenoun']}"
        + (f" · νέο {apotelesma.arxeio.name}" if apotelesma.arxeio is not None else "")
    )
    return 1 if apotelesma.lathos else 0


def _kagkela(a: argparse.Namespace) -> int:
    try:
        apotelesma = kagkela_elegxos(Path(a.ifc), a.anatheorisi, ola_ta_domika=a.ola_ta_domika)
        grammena = kagkela_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ kagkela: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: κάγκελα {s['kagkela']} · με σφάλμα {s['me_sfalma']} · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def _plakes(a: argparse.Namespace) -> int:
    try:
        apotelesma = plakes_elegxos(Path(a.ifc), a.anatheorisi)
        grammena = plakes_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ plakes: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: φινιρίσματα {s['finirismata']} · χωρίς πλάκα {s['xoris_plaka']} "
        f"({s['emvadon_xoris_plaka_m2']} m²) · αδιευκρίνιστα {s['agnosta']} · sha256 {apotelesma.sha256} "
        f"→ {grammena[0].parent}"
    )
    return 0


def _kagkela_statiki(a: argparse.Namespace) -> int:
    try:
        apotelesma = kagkela_statiki_elegxos(Path(a.ifc), a.katigoria, a.anatheorisi)
        grammena = kagkela_statiki_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ kagkela-statiki: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: κάγκελα {s['kagkela']} · ναι {s['nai']} · όχι {s['oxi']} · "
        f"δεν ελέγχθηκαν {s['den_elegxthikan']} · σφάλματα {s['sfalmata']} · προειδοποιήσεις {s['proeidopoiiseis']} · "
        f"sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def _kagkela_pinakas(a: argparse.Namespace) -> int:
    try:
        apotelesma = kagkela_pinakas(Path(a.ifc), a.anatheorisi)
        grammena = kagkela_pinakas_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ kagkela-pinakas: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    s = d["synolo"]
    print(
        f"{grammena[0].name}: κάγκελα {s['plithos']} · ομάδες {len(d['omades'])} · μήκος {s['mikos_m']} μ. · "
        f"βάρος {s['varos_kg']} kg · αναφορές {len(d['anafores'])} · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def _keluphos(a: argparse.Namespace) -> int:
    try:
        apotelesma = keluphos_exagogi(Path(a.ifc), a.anatheorisi)
        grammena = keluphos_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ keluphos: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: στοιχεία {s['stoixeia']} · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def _fotistika(a: argparse.Namespace) -> int:
    try:
        apotelesma = fotistika_exagogi(Path(a.ifc), a.anatheorisi)
        grammena = fotistika_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ fotistika: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    print(
        f"{grammena[0].name}: φωτιστικά {len(d['fotistika'])} · αναφορές {len(d['anafores'])} · "
        f"sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def _fotismos(a: argparse.Namespace) -> int:
    try:
        fot = None if a.fotometria is None else Path(a.fotometria)
        empodia = () if a.xoris_skies else tuple(k.strip() for k in a.empodia.split(",") if k.strip())
        apotelesma = fotismos_exagogi(Path(a.ifc), a.anatheorisi, fot, a.katigoria, a.mf, empodia)
        grammena = fotismos_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ fotismos: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    apotyxia = sum(1 for e in d["epifaneies"] if not e["pernaei"])
    print(
        f"{grammena[0].name}: επιφάνειες {len(d['epifaneies'])} · κάτω από το EN 12464-2 {apotyxia} · "
        f"φωτιστικά {d['fotistika']} · αναφορές {len(d['anafores'])} · sha256 {apotelesma.sha256} → "
        f"{grammena[0].parent}"
    )
    return 0


def _limnasmata(a: argparse.Namespace) -> int:
    try:
        plagia = LimPlagia(
            energo=not a.xoris_plagia,
            ypsos_m=a.plagia_ypsos,
            apostasi_m=a.plagia_apostasi,
            kateythynseis=a.plagia_kateythynseis,
            vima_m=a.plagia_vima,
            pergola_lexeis=tuple(a.pergola) if a.pergola else LIM_PERGOLA,
        )
        apotelesma = limnasmata_exagogi(Path(a.ifc), a.anatheorisi, a.elaxisti_klisi, a.ektethimena, plagia)
        grammena = limnasmata_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ limnasmata: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    print(
        f"{grammena[0].name}: στοιχεία {d['elegxthikan']} · ευρήματα {len(d['evrimata'])} · "
        f"sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def _tomi(a: argparse.Namespace) -> int:
    t0 = time.perf_counter()
    try:
        if a.axonas is not None:
            if len(a.ipoloipa) != 1:
                raise ValueError("με --axonas δίνεται μόνο ο φάκελος εξόδου (χωρίς αρχείο ορισμού)")
            if a.thesi is None or a.fora is None or a.vathos is None:
                raise ValueError("με --axonas χρειάζονται και --thesi, --fora, --vathos")
            orismos = tomi_apo_parametrous(a.axonas, a.thesi, a.fora, a.vathos, a.onoma, a.klimaka or 100)
            pigi = None
            exodos = a.ipoloipa[0]
        else:
            if len(a.ipoloipa) != 2:
                raise ValueError("δώσε ορισμό τομής (.json) και φάκελο εξόδου, ή --axonas … και φάκελο εξόδου")
            orismos, pigi = tomi_apo_arxeio(Path(a.ipoloipa[0]), a.klimaka)
            exodos = a.ipoloipa[1]
        etiketes = ParametroiEtiketon(a.etiketa_thesi, a.etiketa_apostasi, a.etiketa_ypsos)
        apotelesma = tomi_tome(Path(a.ifc), orismos, pigi, a.anatheorisi, etiketes=etiketes)
        grammena = tomi_grapse(apotelesma, Path(exodos))
    except (OSError, ValueError) as e:  # λείπει IFC / ορισμός, χαλασμένα αρχεία, έξοδος σε public
        print(f"✗ tomi: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    for layer, c in d["layers"].items():
        print(f"{layer}: γραμμές {c['grammes']} · γεμίσματα {c['gemismata']} · κείμενα {c['keimena']}")
    for k, v in d["agnosta"].items():
        print(f"άγνωστο {k}: στο μοντέλο {v['sto_montelo']}, τομή {v['tememena']}")
    print(
        f"{grammena[0].name}: {len(d['stoixeia'])} στοιχεία · {len(d['staxmes'])} στάθμες · "
        f"{d['piso']['grammes']} γραμμές πίσω (βάθος {d['piso']['vathos_m']} μ.) · "
        f"{d['katastasi']['kodikos']}/{d['katastasi']['anatheorisi']} · "
        f"sha256 {apotelesma.sha256} · {time.perf_counter() - t0:.1f} s → {grammena[0].parent}"
    )
    return 0


def _glb_klasi(a: argparse.Namespace) -> int:
    try:
        geo = Path(a.ifc_geometrias) if a.ifc_geometrias else None
        synoda = [Path(s) for s in a.synoda]
        ap = glb_klasi_emploutise(Path(a.glb), Path(a.ifc), Path(a.exodos), ifc_geometrias=geo, synoda=synoda).anafora
    except (OSError, ValueError, RuntimeError) as e:  # λείπει φάκελος / IFC, χαλασμένο GLB / IFC, κακή έξοδος
        print(f"✗ glb-klasi: {e}", file=sys.stderr)
        return 2
    for g in ap["glb"]:
        print(
            f"{g['arxeio']}: {g['me_gid']}/{g['features']} features με gid · άγνωστα {len(g['agnosta_gid'])} · "
            f"γεωμετρία ίδια {'ναι' if g['alla_chunks_idia'] else 'ΟΧΙ'} · sha256 {g['sha256_meta']}"
        )
    s = ap["synolo"]
    print(
        f"σύνολο: {s['glb']} GLB · {s['me_gid']}/{s['features']} features · άγνωστα gid {s['agnosta_gid']} "
        f"(χωρίς τιμή {s['agnosta_kena']})"
    )
    for m in ap["proeidopoiiseis"]:
        print(f"⚠ {m}", file=sys.stderr)
    return 0 if s["alla_chunks_idia"] else 1


def kataskevi_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m pagonis_bim", description="Ροή BIM του γραφείου Παγώνη")
    sub = ap.add_subparsers(dest="entoli", required=True)
    r = sub.add_parser("roi", help="ροή Κ-094 Φ1: εξαγωγή → έλεγχοι → σύγκριση → πρόχειρο σελίδας")
    r.add_argument("--ergo", required=True, help="όνομα φακέλου του έργου (κεφαλαία λατινικά, ψηφία, _)")
    r.add_argument("--dokimi", action="store_true", help="με ψεύτικα στάδια (το μόνο διαθέσιμο ως τον πιλότο)")
    r.add_argument("--riza", default=str(RIZA_PROEPILOGI), help="φάκελος έργων (προεπιλογή %(default)s)")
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
    e = sub.add_parser(
        "emvada", help="εμβαδά από το IFC με ρητό ορισμό: ΝΟΚ · εμπορικό Κ-083 · καθαρό DIN 277 (ΕΜΒ-01)"
    )
    e.add_argument("ifc", help="το μοντέλο (.ifc)")
    e.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    e.add_argument("--anatheorisi", help="π.χ. P03 (γράφεται στο pigi_ifc)")
    e.set_defaults(synartisi=_emvada)
    k = sub.add_parser("koufomata", help="πίνακας κουφωμάτων από το IFC → JSON / CSV / DXF / SVG (ΣΧΕ-02)")
    k.add_argument("ifc", help="το μοντέλο (.ifc)")
    k.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    k.add_argument("--anatheorisi", help="π.χ. P03 (γράφεται στο pigi_ifc)")
    k.set_defaults(synartisi=_koufomata)
    kk = sub.add_parser("katalogos-kopis", help="κατάλογος κοπής ανά όροφο: μάρμαρα και κάγκελα → JSON / CSV / HTML")
    kk.add_argument("ifc", help="το μοντέλο (.ifc)")
    kk.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    kk.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    kk.set_defaults(synartisi=_katalogos)
    fo = sub.add_parser("fotistika", help="πίνακας φωτιστικών από το IFC → JSON / CSV / MD (ΦΩΤ-02)")
    fo.add_argument("ifc", help="το μοντέλο (.ifc)")
    fo.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    fo.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    fo.set_defaults(synartisi=_fotistika)
    fs = sub.add_parser("fotismos", help="φωτισμός εξωτερικών επιφανειών, σημείο προς σημείο (ΦΩΤ-02, EN 12464-2)")
    fs.add_argument("ifc", help="το μοντέλο (.ifc)")
    fs.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    fs.add_argument("--fotometria", help="φάκελος με τα .ldt / .ies που ονομάζει το IFC")
    fs.add_argument("--katigoria", default="5.1.1", help="γραμμή του EN 12464-2 Πίν. 5.1 (προεπιλογή 5.1.1)")
    fs.add_argument("--mf", type=float, default=0.8, help="συντελεστής συντήρησης (προεπιλογή 0,8)")
    fs.add_argument(
        "--empodia",
        default=",".join(FOTISMOS_EMPODIA),
        help="κλάσεις IFC που κόβουν το φως, με κόμμα (προεπιλογή: %(default)s)",
    )
    fs.add_argument("--xoris-skies", action="store_true", help="υπολογισμός χωρίς εμπόδια")
    fs.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    fs.set_defaults(synartisi=_fotismos)
    ke = sub.add_parser("keluphos", help="συνέχεια θερμομόνωσης στο κέλυφος: κενά, επικαλύψεις, z-fighting (ΘΚΕ-01)")
    ke.add_argument("ifc", help="το μοντέλο (.ifc)")
    ke.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    ke.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    ke.set_defaults(synartisi=_keluphos)
    ko_on = sub.add_parser(
        "koufomata-onomata", help="ονοματοδοσία μερών κουφώματος: αναφορά + πρόταση· διόρθωση σε νέο IFC (ΚΟΥΦ-01)"
    )
    ko_on.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    ko_on.add_argument("exodos", help="φάκελος αναφοράς (ποτέ κάτω από public)· με --diorthosi: το ΝΕΟ .ifc")
    ko_on.add_argument("--diorthosi", action="store_true", help="γράψε νέο IFC με τα ονόματα της πρότασης (έγκριση!)")
    ko_on.add_argument("--force", action="store_true", help="αντικατάσταση υπαρχόντων αρχείων εξόδου")
    ko_on.set_defaults(synartisi=_koufomata_onomata)
    kg = sub.add_parser("kagkela", help="έλεγχος κάγκελων από το IFC → JSON / MD (ΚΑΓ-01, Κ-060, Κ-056)")
    kg.add_argument("ifc", help="το μοντέλο (.ifc)")
    kg.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    kg.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    kg.add_argument(
        "--ola-ta-domika",
        action="store_true",
        help="τριγωνισμός όλων των δομικών (προεπιλογή: μόνο έως 0,60 μ. από τα κάγκελα, #118)",
    )
    kg.set_defaults(synartisi=_kagkela)
    kp = sub.add_parser("kagkela-pinakas", help="πίνακας κάγκελων για το συνεργείο → JSON / CSV / MD (ΚΑΓ-01)")
    kp.add_argument("ifc", help="το μοντέλο (.ifc)")
    kp.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    kp.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    kp.set_defaults(synartisi=_kagkela_pinakas)
    pl = sub.add_parser("plakes", help="δάπεδα-φινιρίσματα χωρίς φέρουσα πλάκα από κάτω (ΠΛΑΚ-01)")
    pl.add_argument("ifc", help="το μοντέλο (.ifc)")
    pl.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    pl.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    pl.set_defaults(synartisi=_plakes)
    ks = sub.add_parser("kagkela-statiki", help="στατικός έλεγχος κάγκελων: ορθοστάτης και αγκύρια (ΚΑΓ-01)")
    ks.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    ks.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    ks.add_argument(
        "--katigoria",
        choices=sorted(PINAKAS_6_12),
        default=KATIGORIA_PROEPILOGI,
        help="κατηγορία χρήσης EN 1991-1-1 Πίν. 6.12 όταν λείπει από το IFC (προεπιλογή A)",
    )
    ks.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    ks.set_defaults(synartisi=_kagkela_statiki)
    kv = sub.add_parser(
        "kagkela-vivliothiki", help="βιβλιοθήκη τύπων κάγκελου (IfcRailingType) και ανάθεση τύπου σε νέο IFC (ΚΑΓ-01)"
    )
    kv.add_argument("ifc", nargs="?", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    kv.add_argument("exodos", nargs="?", help="το νέο IFC (+ αναφορά <όνομα>.vivliothiki.json δίπλα)")
    kv.add_argument(
        "--typos",
        action="append",
        default=[],
        metavar="ΚΑΓΚΕΛΟ=ΚΩΔΙΚΟΣ",
        help="ανάθεση τύπου σε IfcRailing (GlobalId ή Name)· επαναλαμβάνεται",
    )
    kv.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    kv.add_argument("--lista", action="store_true", help="τύπωσε τον κατάλογο των τύπων (Markdown) και σταμάτα")
    kv.set_defaults(synartisi=_kagkela_vivliothiki)
    ep = sub.add_parser("epipla", help="έπιπλα και φρεάτια της προμελέτης (DXF) → νέο IFC, ένδειξη PROTASI (ΕΠΙΠ-01)")
    ep.add_argument("dxf", help="η κάτοψη (.dxf, μόνο ανάγνωση)")
    ep.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    ep.add_argument("exodos", help="φάκελος εξόδου: <όνομα>_epipla.ifc + epipla.json (ποτέ κάτω από public)")
    ep.add_argument("--orofos", help="όνομα ή GlobalId του ορόφου της κάτοψης (υποχρεωτικό με > 1 ορόφους)")
    ep.add_argument("--monada-dxf", choices=["mm", "cm", "m"], help="μονάδα του DXF, αν δεν τη λέει το $INSUNITS")
    ep.set_defaults(synartisi=_epipla)
    mk = sub.add_parser("marmara-kommatia", help="μάρμαρο ποδιάς σε κομμάτια κοπής με αρμούς και φάλτσα, σε νέο IFC")
    mk.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    mk.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.marmara_kommatia.json δίπλα)")
    mk.add_argument("--megisto-mikos", type=float, default=MARMARA_MEGISTO, help="μέγιστο μήκος κομματιού σε μ.")
    mk.add_argument("--armos", type=float, default=MARMARA_ARMOS, help="αρμός μεταξύ κομματιών σε μ.")
    mk.set_defaults(synartisi=_marmara)
    fr = sub.add_parser("fora", help="φορά τριγώνων / κάθετες προς τα έξω: έλεγχος IFC ή GLB, διόρθωση IFC (ΦΟΡΑ-01)")
    fr.add_argument("montelo", help="το μοντέλο (.ifc ή .glb, μόνο ανάγνωση)")
    fr.add_argument("--diorthosi", help="νέο IFC με διορθωμένη φορά (+ αναφορά <όνομα>.fora.json δίπλα)")
    fr.add_argument("--anafora", help="αναφορά JSON (προεπιλογή: δίπλα στο νέο IFC· στον έλεγχο, καμία)")
    fr.add_argument(
        "--sterea", action="store_true", help="πύλη έκδοσης: στερεά κλειστά, όχι ανάποδα, όχι πάνω σε κούφωμα (IFC)"
    )
    fr.add_argument("--eksaireseis", help="με --sterea: δηλωμένες εξαιρέσεις του έργου (JSON: global_id, eidos, aitia)")
    fr.add_argument("--eksaireseis-prin", help="η λίστα της προηγούμενης έκδοσης: κάθε νέα εξαίρεση σταματά")
    fr.set_defaults(synartisi=_fora)
    yd = sub.add_parser(
        "ydrorroes", help="υδρορροές: γωνίες, μούφες, θύρες, διέλευση πλάκας, κλίση σε νέο IFC (ΔΙΚ-01)"
    )
    yd.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    yd.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.ydrorroes.json δίπλα)")
    yd.add_argument(
        "--klisi", type=float, default=0.02, help="ελάχιστη κλίση οριζοντίων (προεπιλογή 0.02 = 2 %%, Κ-105)"
    )
    yd.add_argument("--perithorio", type=float, default=0.01, help="άνοιγμα πλάκας = διατομή + περιθώριο (μ)")
    yd.set_defaults(synartisi=_ydrorroes)
    ye = sub.add_parser("ydrorroes-elegxos", help="υδρορροές / σχάρες: μόνο έλεγχος και αναφορά (ΔΙΚ-01)")
    ye.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    ye.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    ye.add_argument(
        "--klisi", type=float, default=0.02, help="ελάχιστη κλίση οριζοντίων (προεπιλογή 0.02 = 2 %%, Κ-105)"
    )
    ye.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    ye.add_argument("--force", action="store_true", help="αντικατάσταση αρχείων που υπάρχουν ήδη στον φάκελο")
    ye.set_defaults(synartisi=_ydrorroes_elegxos)
    kk = sub.add_parser("kagkela-keno", help="κάτω ράβδος κάγκελου με κενό 2–3 εκ. από την ποδιά, σε νέο IFC (ΚΑΓ-01)")
    kk.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    kk.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.kagkela_keno.json δίπλα)")
    kk.add_argument("--keno", type=float, default=KENO_STOXOS_M, help="καθαρό κενό σε μέτρα (0.02–0.10)")
    kk.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    kk.set_defaults(synartisi=_kagkela_keno)
    li = sub.add_parser("limnasmata", help="κλίσεις και λιμνάσματα εκτεθειμένων επιφανειών από το IFC (ΛΙΜ-01)")
    li.add_argument("ifc", help="το μοντέλο (.ifc)")
    li.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    li.add_argument(
        "--elaxisti-klisi", type=float, default=LIM_ELAXISTI_KLISI, help="ελάχιστη κλίση σε %% (προεπιλογή 2, Κ-105)"
    )
    li.add_argument("--anatheorisi", help="π.χ. P03 (γράφεται στο pigi_ifc)")
    li.add_argument(
        "--ektethimena",
        choices=["auto", "isexternal", "ouranos"],
        default="auto",
        help="ποια ελέγχονται: IsExternal, πάνω τρίγωνα που βλέπουν τον ουρανό, ή auto (IsExternal αν υπάρχει)",
    )
    li.add_argument(
        "--xoris-plagia",
        action="store_true",
        help="χωρίς σκεπαστούς εξώστες: τα σκεπασμένα τρίγωνα δεν ελέγχονται (προεπιλογή: ελέγχονται αν βλέπουν έξω)",
    )
    li.add_argument(
        "--plagia-ypsos", type=float, default=LimPlagia.ypsos_m, help="ύψος ακτίνων πλάγιας βροχής σε μ. (1.2)"
    )
    li.add_argument(
        "--plagia-apostasi", type=float, default=LimPlagia.apostasi_m, help="μήκος ακτίνων πλάγιας βροχής σε μ. (20)"
    )
    li.add_argument(
        "--plagia-kateythynseis",
        type=int,
        default=LimPlagia.kateythynseis,
        help="πλήθος οριζόντιων ακτίνων πλάγιας βροχής ανά σημείο, ισοκατανεμημένες (8 = ανά 45°)",
    )
    li.add_argument(
        "--plagia-vima",
        type=float,
        default=LimPlagia.vima_m,
        help="μέγιστη ακμή υποδιαίρεσης των σκεπασμένων τριγώνων για την πλάγια βροχή σε μ. (0.5)",
    )
    li.add_argument(
        "--pergola", action="append", help="λέξη στο όνομα που σημαίνει πέργκολα (επαναλαμβάνεται· ΠΕΡΓΚΟΛ, PERGOL)"
    )
    li.set_defaults(synartisi=_limnasmata)
    t = sub.add_parser("tomi", help="κατακόρυφη τομή IFC → DXF / SVG / JSON, layers Κ-036 (ΤΟΜ-02.1 / 02.2)")
    t.add_argument("ifc", help="το μοντέλο (.ifc)")
    t.add_argument(
        "ipoloipa", nargs="+", help="[ορισμός.json (ορισμός τομής ή όψη ΤΟΜ-01)] φάκελος-εξόδου (ποτέ public)"
    )
    t.add_argument("--axonas", choices=["x", "y"], help="επίπεδο κάθετο στον άξονα x|y του IFC (αντί για ορισμό)")
    t.add_argument("--thesi", type=float, help="θέση του επιπέδου στον άξονα, σε μέτρα")
    t.add_argument("--fora", choices=["+", "-"], help="Direction: προς το μέρος που ΔΕΝ φαίνεται")
    t.add_argument("--vathos", type=float, help="βάθος σε μέτρα: ως πού σχεδιάζεται ό,τι φαίνεται πίσω (A-SECT-MBND)")
    t.add_argument("--onoma", default="A-A", help="όνομα τομής (προεπιλογή A-A)")
    t.add_argument("--klimaka", type=int, help="παρονομαστής κλίμακας (προεπιλογή 100)")
    t.add_argument("--anatheorisi", default="P01", help="αναθεώρηση P01 … P99 (κατάσταση S0, ISO 19650)")
    t.add_argument(
        "--etiketa-thesi",
        choices=ETIKETA_THESEIS,
        default=ETIKETA_THESEIS[0],
        help="θέση ετικέτας κουφώματος ως προς την τομή του (προεπιλογή pano)",
    )
    t.add_argument(
        "--etiketa-apostasi",
        type=float,
        default=ETIKETA_APOSTASI_MM,
        help=f"απόσταση ετικέτας από το κούφωμα, mm στο χαρτί (προεπιλογή {ETIKETA_APOSTASI_MM})",
    )
    t.add_argument(
        "--etiketa-ypsos",
        type=float,
        default=ETIKETA_YPSOS_MM,
        help=f"ύψος κειμένου ετικέτας, mm στο χαρτί (προεπιλογή {ETIKETA_YPSOS_MM})",
    )
    t.set_defaults(synartisi=_tomi)
    gk = sub.add_parser("glb-klasi", help="κλάση IFC, τύπος και γονέας στα features των GLB της σελίδας (ΚΛΑΣΗ-01)")
    gk.add_argument("glb", help="φάκελος με τα montelo_3d_*.glb (δεν αλλάζει)")
    gk.add_argument("ifc", help="το μοντέλο (.ifc) του εμπλουτισμού")
    gk.add_argument("exodos", help="νέος φάκελος εξόδου (όχι ο ίδιος, ποτέ public)")
    gk.add_argument(
        "--ifc-geometrias",
        help="το .ifc από το οποίο βγήκε η γεωμετρία των GLB, όταν το index δεν δηλώνει pigi.sha256 (GLB-SHA-02)",
    )
    gk.add_argument(
        "--synoda",
        action="extend",
        nargs="+",
        default=[],
        metavar="IFC",
        help="συνοδά .ifc (δίκτυα, εκσκαφές) για τα πακέτα που δεν βγήκαν από το κύριο· δίνεται και πολλές φορές",
    )
    gk.set_defaults(synartisi=_glb_klasi)
    prosthese_entoles(sub, MITROO_PROEPILOGI)
    prosthese_entoles_mitroou(sub)  # entoles/<onoma>.py (ΕΝΤ-01)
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
