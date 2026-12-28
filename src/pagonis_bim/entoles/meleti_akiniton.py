"""Εντολή `meleti-akiniton`: το JSON «Κάτοψη μελέτης» για κάθε ακίνητο, από το IFC (ΜΕΛ-ΟΛΑ, pagonis-elegxoi#454)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import ifcopenshell

from ..meleti import dilomenes as dl
from ..meleti import kanones as kn
from ..meleti import kleidi as kl
from ..meleti.paragogi import (
    ARXEIO_ANAFORAS,
    KLEIDIA_PROTYPOU,
    ektelese,
    elegxos_protypou,
    grammes_diktyon,
    parametroi,
)
from .domatia import elegxos_exodou

ONOMA = "meleti-akiniton"
PERIGRAFI = (
    "κάτοψη μελέτης (JSON της σελίδας meleti.html) για κάθε ακίνητο του IFC, προαιρετικά με αυτόματη επίπλωση,"
    " με αναφορά ελλείψεων και σύγκριση με χειροποίητη μελέτη (ΜΕΛ-ΟΛΑ)· το IFC δεν αλλάζει"
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument(
        "exodos",
        help=f"φάκελος εξόδου (εκτός git, εκτός public / 10_SHARED): <ακίνητο>.json, {ARXEIO_ANAFORAS}, ANAFORA.md",
    )
    p.add_argument(
        "--protypo",
        default=None,
        help="JSON στοιχείων έργου, εκτός git, μόνο με " + ", ".join(KLEIDIA_PROTYPOU) + " (όχι μελέτη διαμερίσματος)",
    )
    p.add_argument("--parametroi", default=None, help="JSON με αλλαγές στις παραμέτρους (ΠΑΡ-01)")
    p.add_argument("--sygkrisi", default=None, help="χειροποίητη μελέτη <ακίνητο>.json για σύγκριση (μόνο ανάγνωση)")
    p.add_argument("--akinito", action="append", default=None, help="μόνο αυτό το ακίνητο (επαναλαμβάνεται)")
    p.add_argument("--hmeromhnia", default=None, help="ημερομηνία έκδοσης (προεπιλογή: σήμερα, ΗΗ/ΜΜ/ΕΕΕΕ)")
    p.add_argument(
        "--epiplosi",
        action="store_true",
        help="αυτόματη τοποθέτηση επίπλων ανά τύπο δωματίου (κανόνες kanones_domation.json)· «προς έλεγχο»",
    )
    p.add_argument(
        "--kanones", default=None, help="JSON με αλλαγές στους κανόνες δωματίων (ΠΑΡ-01)· μαζί με --epiplosi"
    )
    p.add_argument(
        "--kleidi",
        default=None,
        help="σκαρίφημα θέσης (kleidi) σε κάθε JSON: φάκελος με τα κύρια σχέδια A-FPnn_*.dxf"
        " ή το JSON θέσης τους (μόνο ανάγνωση)",
    )
    p.add_argument(
        "--bcf-thematon",
        default=None,
        help="BCF 3.0 του έργου (μόνο ανάγνωση): τα ανοιχτά θέματα μπαίνουν στο themata κάθε σελίδας",
    )
    p.add_argument(
        "--diktya",
        action="append",
        default=[],
        metavar="IFC",
        help="IFC των Η/Μ (αποχέτευση, ηλεκτρολογικά· μόνο ανάγνωση, επαναλαμβάνεται): είδη υγιεινής, κουτιά στηλών και"
        " παροχές συσκευών έρχονται από εκεί (ADR-0016)",
    )
    p.add_argument(
        "--theseis",
        default=None,
        help="JSON με δηλωμένες θέσεις επίπλων και συσκευών ανά ακίνητο (ADR-0021)· μαζί με --epiplosi."
        " Ό,τι έχει ήδη το μοντέλο μένει όπως είναι",
    )
    p.add_argument("--nimata", type=int, default=None, help="νήματα τριγωνισμού (προεπιλογή: όλοι οι πυρήνες)")
    return p


def _json(p: str) -> dict[str, Any]:
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        raise ValueError(f"το {p} δεν είναι αντικείμενο JSON")
    return d


def trexe(a: argparse.Namespace) -> int:
    try:
        ifc, fakelos = Path(a.ifc), Path(a.exodos)
        if not ifc.is_file():
            raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
        if leipoun := [p for p in a.diktya if not Path(p).is_file()]:
            raise ValueError(f"δεν βρέθηκαν τα μοντέλα Η/Μ: {', '.join(leipoun)}")
        elegxos_exodou(ifc, fakelos)
        if a.theseis and not a.epiplosi:
            raise ValueError("το --theseis θέλει --epiplosi")
        sygkrisi = Path(a.sygkrisi) if a.sygkrisi else None
        prot_path = Path(a.protypo) if a.protypo else None
        for pigi in (sygkrisi, prot_path):
            if pigi is not None and pigi.resolve().parent == fakelos.resolve():
                raise ValueError("η έξοδος δεν γράφεται στον φάκελο της χειροποίητης μελέτης")
        protypo = elegxos_protypou(_json(a.protypo) if a.protypo else None)
        par = parametroi(_json(a.parametroi) if a.parametroi else None)
        thesi = kl.diavase_thesi(Path(a.kleidi), par["kleidi_thesis"]) if a.kleidi else None
        hm = a.hmeromhnia or dt.date.today().strftime("%d/%m/%Y")
        ap = ektelese(
            ifc,
            fakelos,
            par=par,
            protypo=protypo,
            sygkrisi=sygkrisi,
            akinita=a.akinito,
            hmeromhnia=hm,
            nimata=a.nimata,
            kanones=kn.diavase(Path(a.kanones) if a.kanones else None) if a.epiplosi else None,
            thesi=thesi,
            bcf_thematon=Path(a.bcf_thematon) if a.bcf_thematon else None,
            diktya=[Path(p) for p in a.diktya],
            theseis=dl.diavase(Path(a.theseis)) if a.theseis else None,
        )
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error, zipfile.BadZipFile, ET.ParseError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    for x in ap.anafora["akinita"]:
        den = sum(int(e.get("den_elegxthikan", 0)) for e in (x, *x.get("epipeda", [])))  # σε όλα τα επίπεδα
        print(
            f"{x['kodikos']}: όροφος {x['orofos']}, {x['domatia']} δωμάτια, {x['toixoi']} τοίχοι,"
            f" {x['anoigmata']} ανοίγματα, {x['epipla']} έπιπλα, {x['symvola']} σύμβολα Η/Μ,"
            f" {x['sygkrouseis']} συγκρούσεις, {x['prosoxi']} προσοχή,"
            f"{f' {den} δεν ελέγχθηκαν,' if den else ''}"
            f" {len(x['elleipsi'])} ελλείψεις"
        )
    if dk := ap.anafora.get("diktya"):
        for g in grammes_diktyon(dk):
            print(f"Η/Μ {g}")
        for g in dk["prosoxi"]:
            print(f"ΠΡΟΣΟΧΗ Η/Μ {g}")
        if dk["ektos"]:
            print(f"Η/Μ εκτός δωματίων: {len(dk['ektos'])} στοιχεία, αναλυτικά στο ANAFORA.md")
    if "themata_bcf" in ap.anafora:
        tb = ap.anafora["themata_bcf"]
        print(
            f"θέματα BCF: {tb['anoixta']} ανοιχτά από {tb['themata']}, {tb['sti_selida']} στις σελίδες,"
            f" {len(tb['prosoxi'])} προσοχή"
        )
    if "kleidi" in ap.anafora:
        xk = ap.anafora["kleidi"]["xoris_kleidi"]
        print(
            f"σκαρίφημα θέσης: {ap.anafora['kleidi']['me_kleidi']} ακίνητα"
            + (f" · χωρίς: {', '.join(xk)}" if xk else "")
        )
    print(f"{ap.anafora['plithos']} ακίνητα → {fakelos}")
    return 0
