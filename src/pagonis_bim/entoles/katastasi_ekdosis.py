"""Εντολή `katastasi-ekdosis`: σε εργασία, κοινή, εγκεκριμένη, αρχείο, δεμένα με το sha256 κάθε IFC (ADR-0033)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from ..katastasi import KATASTASEIS, diavase_kanones, eikona, eisagogi, elegxos, keimeno, monon_prosthiki, prosthese
from .katopseis_dxf import _mesa_se_git

ONOMA = "katastasi-ekdosis"
PERIGRAFI = "κατάσταση κάθε έκδοσης IFC στο μητρώο μοντέλων, μόνο με προσθήκη γραμμών (ADR-0033)"
ARXEIO_EIKONAS = "katastasi_ekdoseon.json"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("mitroo", help="το μητρώο μοντέλων (JSON). Μόνο διαβάζεται")
    p.add_argument("exodos", help="φάκελος για την πρόταση νέου μητρώου, εκτός git")
    p.add_argument("--eisagogi", action="store_true", help="οι πρώτες γραμμές, από το ιστορικό του μητρώου")
    p.add_argument(
        "--arxeio",
        action="append",
        default=[],
        metavar="IFC",
        help="παλιό IFC χωρίς sha256 στο μητρώο, βρίσκεται με md5",
    )
    p.add_argument("--palio", metavar="JSON", help="προηγούμενο μητρώο: έλεγχος ότι δεν χάθηκε ή άλλαξε καμία γραμμή")
    p.add_argument("--katastasi", choices=KATASTASEIS, help="νέα γραμμή με αυτή την κατάσταση")
    p.add_argument("--montelo", help="ο κωδικός του μοντέλου στο μητρώο")
    p.add_argument("--ifc", help="το αρχείο της έκδοσης. Το sha256 μετριέται από αυτό, δεν δίνεται με το χέρι")
    p.add_argument("--anatheorisi", default="", help="π.χ. P13. Αν λείπει, κρατιέται η παλιά της ίδιας έκδοσης")
    p.add_argument("--apo", help="ποιος το αποφάσισε")
    p.add_argument("--pote", help="ΕΕΕΕ-ΜΜ-ΗΗTΩΩ:ΛΛ")
    p.add_argument("--logos", help="γιατί, ή τα λόγια της έγκρισης")
    p.add_argument("--kanones", metavar="JSON", help="ποιος εγκρίνει και ποια λάθη σταματούν. Μόνο στην έγκριση")
    p.add_argument("--sovara", metavar="JSON", help="ο έλεγχος σοβαρών λαθών αυτού του IFC. Μόνο στην έγκριση")
    p.add_argument(
        "--mazi",
        action="append",
        default=[],
        metavar="IFC",
        help="άλλο μοντέλο του ίδιου οικοπέδου που ισχύει τώρα. Μόνο στην έγκριση",
    )
    return p


def _json(p: str | Path) -> Any:
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"{Path(p).name}: άκυρο JSON ({e})") from e


def _apotypoma(p: Path, eidos: str = "sha256") -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, eidos).hexdigest()


def trexe(a: argparse.Namespace) -> int:
    try:
        arxeio, exodos = Path(a.mitroo), Path(a.exodos)
        if "public" in {x.casefold() for x in exodos.resolve().parts} or _mesa_se_git(exodos):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        if (exodos / arxeio.name).resolve() == arxeio.resolve():
            raise ValueError("η έξοδος θα έγραφε πάνω στο μητρώο: δώσε άλλον φάκελο")
        mitroo = _json(arxeio)
        elegxos(mitroo)
        if a.palio:
            monon_prosthiki(_json(a.palio), mitroo)
        if a.eisagogi and a.katastasi:
            raise ValueError("--eisagogi ή --katastasi, όχι και τα δύο")
        neo: Any = mitroo
        ektos: list[str] = []
        if a.eisagogi:
            neo, ektos = eisagogi(mitroo, {_apotypoma(Path(x), "md5"): _apotypoma(Path(x)) for x in a.arxeio})
        elif a.katastasi:
            leipoun = [f"--{k}" for k in ("montelo", "ifc", "apo", "pote", "logos") if not getattr(a, k)]
            if leipoun:
                raise ValueError(f"η νέα γραμμή θέλει και {', '.join(leipoun)}")
            if a.montelo not in {m["kodikos"] for m in mitroo["MONTELA"]}:
                raise ValueError(f"το μητρώο δεν έχει μοντέλο «{a.montelo}»")
            neo = prosthese(
                mitroo,
                montelo=a.montelo,
                sha256=_apotypoma(Path(a.ifc)),
                katastasi=a.katastasi,
                pote=a.pote,
                apo=a.apo,
                logos=a.logos,
                anatheorisi=a.anatheorisi,
                kanones=diavase_kanones(_json(a.kanones)) if a.kanones else None,
                sovara=_json(a.sovara) if a.sovara else None,
                mazi=[_apotypoma(Path(x)) for x in a.mazi],
            )
        e = eikona(neo)
        exodos.mkdir(parents=True, exist_ok=True)
        d = {"mitroo_sha256": _apotypoma(arxeio), "montela": e, "den_mpikan": ektos}
        grafontai = {ARXEIO_EIKONAS: d} | ({arxeio.name: neo} if neo is not mitroo else {})
        for onoma, x in grafontai.items():
            keim = json.dumps(x, ensure_ascii=False, indent=1) + "\n"
            (exodos / onoma).write_text(keim, encoding="utf-8", newline="\n")
    except (OSError, ValueError, KeyError, TypeError) as sfalma:
        ti = f"λείπει πεδίο {sfalma}" if isinstance(sfalma, KeyError) else sfalma
        print(f"✗ {ONOMA}: {ti}", file=sys.stderr)
        return 2
    print(keimeno(e), end="")
    for x in ektos:
        print(f"δεν μπήκε · {x}")
    return 0
