"""Εντολές γραμμής για το μητρώο (ΣΥΜΠ-03):

mitroo metafora  --claude <_CLAUDE> [--mitroo mitroo]                 μία φορά: σημερινά αρχεία → μητρώο
mitroo paragogi  --claude <_CLAUDE> --exodos <φάκελος> [--mitroo …]   τα παραγόμενα σε ΑΛΛΟ φάκελο + μέτρηση διαφορών
mitroo elegxos   [--mitroo mitroo]                                      σχήμα + διασταύρωση
kanonas neos     --prosxedio <πρόχειρο.json> [--claude … --exodos …] [--xoris-git]
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from . import apothiki, git_roi, kataxorisi, paragogi
from .metafora import Pigi, metafere

EGX = "ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ.md"
SYN = "ΣΥΝΕΧΕΙΑ_ΝΕΑ_ΣΥΝΕΔΡΙΑ.md"
MIT = "scripts/kanones_mitroo.json"
NK = "scripts/neo_ktirio.py"


def _diavase(fakelos: Path, onoma: str) -> str:
    return (fakelos / onoma).read_bytes().decode("utf-8")


def _pigi(claude: Path) -> Pigi:
    return Pigi(_diavase(claude, EGX), _diavase(claude, SYN), _diavase(claude, MIT), _diavase(claude, NK))


def paragoga(m: apothiki.Mitroo, p: Pigi) -> dict[str, str]:
    """Όνομα αρχείου → παραγόμενο κείμενο (με σημάνσεις)."""
    return {
        EGX: paragogi.egxeiridio(m),
        SYN: paragogi.synexeia(p.synexeia, m),
        Path(MIT).name: paragogi.mitroo_json(m),
        Path(NK).name: paragogi.neo_ktirio(p.neo_ktirio, m),
    }


def diafores(prin: str, meta: str) -> tuple[int, int]:
    """(γραμμές που φεύγουν, γραμμές που μπαίνουν)."""
    fevgoun = mpainoun = 0
    for g in difflib.unified_diff(prin.splitlines(), meta.splitlines(), lineterm="", n=0):
        if g.startswith("-") and not g.startswith("---"):
            fevgoun += 1
        elif g.startswith("+") and not g.startswith("+++"):
            mpainoun += 1
    return fevgoun, mpainoun


def _grapse_exodo(exodos: Path, claude: Path, arxeia: dict[str, str]) -> None:
    exodos.mkdir(parents=True, exist_ok=True)
    if exodos.resolve() in {claude.resolve(), (claude / "scripts").resolve()}:
        raise ValueError("ο φάκελος εξόδου δεν μπορεί να είναι ο φάκελος των πηγών")
    for onoma, keimeno in arxeia.items():
        (exodos / Path(onoma).name).write_bytes(keimeno.encode("utf-8"))


def _metafora(a: argparse.Namespace) -> int:
    ap = metafere(_pigi(Path(a.claude)))
    grammena = apothiki.grapse(ap.mitroo, Path(a.mitroo))
    print(
        f"μητρώο: {len(ap.mitroo.kanones)} κανόνες, {len(grammena)} αρχεία · δομημένοι: {len(ap.domimenoi)} · "
        f"με μητρώο αλλά αυτούσιο σώμα: {len(ap.aytousioi_me_mitroo)} · ευρήματα: {ap.eyrimata or 'κανένα'}"
    )
    return 0


def _paragogi(a: argparse.Namespace) -> int:
    claude, m = Path(a.claude), apothiki.diavase(Path(a.mitroo))
    p = _pigi(claude)
    arxeia = paragoga(m, p)
    _grapse_exodo(Path(a.exodos), claude, arxeia)
    prin = {EGX: p.egxeiridio, SYN: p.synexeia, Path(MIT).name: p.mitroo, Path(NK).name: p.neo_ktirio}
    for onoma, keimeno in arxeia.items():
        f, b = diafores(prin[onoma], keimeno)
        print(f"{onoma}: −{f} / +{b} γραμμές")
    return 0


def _elegxos(a: argparse.Namespace) -> int:
    ev = kataxorisi.epikyrosi(apothiki.diavase(Path(a.mitroo)))
    print("\n".join(ev) if ev else "μητρώο: 0 ευρήματα")
    return 0


def _neos(a: argparse.Namespace) -> int:
    xronoi: dict[str, float] = {}
    t = time.perf_counter()
    fakelos = Path(a.mitroo)
    if not a.xoris_git and not git_roi.katharo_dentro():
        print("✗ υπάρχουν αλλαγές χωρίς commit στο repository", file=sys.stderr)
        return 2
    m = apothiki.diavase(fakelos)
    k = kataxorisi.neos_kanonas(m, json.loads(Path(a.prosxedio).read_bytes().decode("utf-8")))
    kataxorisi.prosthese(m, k)
    lathi = kataxorisi.epikyrosi_kanona(k)
    if lathi:
        print("✗ " + "\n✗ ".join(lathi), file=sys.stderr)
        return 1
    xronoi["μητρώο + επικύρωση"] = time.perf_counter() - t
    arxeia = apothiki.grapse_kanona(k, fakelos)
    for onoma, lista in ((apothiki.NK_PLAN, m.nk_plan), (apothiki.SYNEXEIA, m.synexeia)):
        (fakelos / onoma).write_bytes(apothiki.json_keimeno(lista).encode("utf-8"))
        arxeia.append(fakelos / onoma)
    if a.claude and a.exodos:
        claude, exodos = Path(a.claude), Path(a.exodos)
        _grapse_exodo(exodos, claude, paragoga(m, _pigi(claude)))
        imera = datetime.now().strftime("%Y-%m-%d")
        hmer = claude.parents[3] / "_ΗΜΕΡΟΛΟΓΙΟ" / f"{imera[:7]}.md"
        keimeno_hmer = hmer.read_bytes().decode("utf-8") if hmer.is_file() else ""
        (exodos / "ISTORIKO_grammi.md").write_bytes(kataxorisi.istoriko_grammi(k).encode("utf-8"))
        (exodos / "HMEROLOGIO_eggrafi.md").write_bytes(
            kataxorisi.hmerologio_eggrafi(k, keimeno_hmer, imera).encode("utf-8")
        )
    xronoi["παραγωγή + ιστορικό"] = time.perf_counter() - t - sum(xronoi.values())
    if not a.xoris_git:
        sha = git_roi.klados_kai_commit(k, arxeia)
        xronoi["κλάδος + commit"] = time.perf_counter() - t - sum(xronoi.values())
        pr = git_roi.push_kai_pr(
            k, f"{k.dedomena['keimeno']}\n\nΝέος κανόνας από το μητρώο (ΣΥΜΠ-03) · commit {sha[:7]}"
        )
        xronoi["push + PR"] = time.perf_counter() - t - sum(xronoi.values())
        print(f"PR: {pr}")
    print(f"✓ {k.kwdikos} · {k.dedomena['egxeiridio']} · NK_PLAN {k.dedomena['nk_plan']}")
    for vima, s in xronoi.items():
        print(f"  {vima}: {s:.2f} s")
    print(f"  σύνολο: {time.perf_counter() - t:.2f} s")
    return 0


def prosthese_entoles(sub: argparse._SubParsersAction[argparse.ArgumentParser], mitroo_proepilogi: Path) -> None:
    mp = sub.add_parser("mitroo", help="μητρώο κανόνων ως μόνη πηγή (ΣΥΜΠ-03)")
    msub = mp.add_subparsers(dest="mitroo_entoli", required=True)
    for onoma, synartisi, voitheia in (
        ("metafora", _metafora, "σημερινά αρχεία του _CLAUDE → μητρώο (μία φορά)"),
        ("paragogi", _paragogi, "παραγόμενα σε άλλο φάκελο + μέτρηση διαφορών"),
        ("elegxos", _elegxos, "σχήμα + διασταύρωση του μητρώου"),
    ):
        p = msub.add_parser(onoma, help=voitheia)
        p.add_argument("--mitroo", default=str(mitroo_proepilogi))
        if onoma != "elegxos":
            p.add_argument("--claude", required=True, help="ο φάκελος _CLAUDE (μόνο ανάγνωση)")
        if onoma == "paragogi":
            p.add_argument("--exodos", required=True)
        p.set_defaults(synartisi=synartisi)
    kp = sub.add_parser("kanonas", help="νέος κανόνας με μία εντολή (ΣΥΜΠ-03)")
    ksub = kp.add_subparsers(dest="kanonas_entoli", required=True)
    n = ksub.add_parser("neos", help="μητρώο → επικύρωση → παραγωγή → ιστορικό → κλάδος + commit → PR")
    n.add_argument("--prosxedio", required=True, help="JSON: titlos, keimeno, simeia, entoli, vasi, pedio, json, …")
    n.add_argument("--mitroo", default=str(mitroo_proepilogi))
    n.add_argument("--claude", help="φάκελος _CLAUDE για την παραγωγή (μόνο ανάγνωση)")
    n.add_argument("--exodos", help="φάκελος για τα παραγόμενα (όχι ο _CLAUDE)")
    n.add_argument("--xoris-git", action="store_true", help="χωρίς κλάδο / commit / PR (δοκιμή)")
    n.set_defaults(synartisi=_neos)
