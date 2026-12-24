"""Εντολή `skalia-diataxi`: διάταξη ευθέος σκέλους μέσα σε δοσμένο περίγραμμα, κατά Κτιριοδομικό 2023 (ΣΚΑΛ-01)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from ..skalia import (
    ANOXI_ENOSIS_M,
    KANONES,
    PIGI,
    PLATOS_STYLOU,
    YPSOS_KEIMENOU,
    Perigramma,
    diavase_perigramma,
    diavase_perigramma_ifc,
    grapse_dxf,
    kagkelo,
    kagkelo_lopa,
    lyse,
    lyse_gamma,
    lyse_gamma_lopa,
    prosthes_dxf,
    topothetise,
)

ONOMA = "skalia-diataxi"
PERIGRAFI = "διάταξη σκαλιών μέσα σε δοσμένο περίγραμμα σκάλας κατά Κτιριοδομικό 2023 (ΣΚΑΛ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("--ypsos", type=float, required=True, help="ύψος δαπέδου σε δάπεδο, m")
    p.add_argument("--mikos", type=float, help="μήκος περιγράμματος σκάλας, m")
    p.add_argument("--platos", type=float, help="πλάτος περιγράμματος σκάλας, m")
    p.add_argument("--dxf", help="αντί για --mikos/--platos: DXF με το περίγραμμα (μία κλειστή πολυγραμμή)")
    p.add_argument("--stroma", help="στρώμα του DXF με το περίγραμμα (μαζί με --dxf)")
    p.add_argument(
        "--ifc", help="αντί για --dxf: το περίγραμμα από τη γεωμετρία σκάλας του IFC (μόνο ανάγνωση· θέλει --skala)"
    )
    p.add_argument(
        "--anoxi-enosis",
        type=float,
        default=ANOXI_ENOSIS_M,
        help="με --ifc: κενό ως τόσα m ανάμεσα σε σκέλος και πλατύσκαλο λογίζεται επαφή (0.001· χωρίς πηγή)",
    )
    p.add_argument("--skala", help="Name ή GlobalId της σκάλας στο IFC (IfcStair / IfcStairFlight, μαζί με --ifc)")
    p.add_argument("--monada", choices=("m", "cm", "mm"), default="m", help="μονάδα του DXF (προεπιλογή m)")
    p.add_argument(
        "--schima",
        choices=("euthy", "gamma", "gamma-lopa"),
        default="euthy",
        help="euthy = ένα ευθύ σκέλος (προεπιλογή)· gamma = σκάλα Γ με πλατύσκαλο μέσα σε πολύγωνο Γ (θέλει --dxf)· "
        "gamma-lopa = σκάλα Γ με λοξά σκαλιά στη στροφή (θέλει --dxf)",
    )
    p.add_argument(
        "--lopa", type=int, help="πλήθος λοξών σκαλιών της στροφής (gamma-lopa)· αλλιώς δοκιμάζονται 3, 4, 2"
    )
    p.add_argument(
        "--kagkelo",
        choices=("aristera", "dexia", "kai-oi-dyo"),
        help="ορθοστάτες κάγκελου (Κ-107) στη σκάλα Γ: πλευρά ως προς τη φορά ανόδου (θέλει --dxf-protasi)",
    )
    p.add_argument(
        "--platos-stylou",
        type=float,
        default=PLATOS_STYLOU,
        help=f"πλάτος ορθοστάτη κάγκελου, m (προεπιλογή {PLATOS_STYLOU}· χωρίς πηγή)",
    )
    p.add_argument("--dxf-protasi", help="γράφει ΝΕΟ DXF πρότασης με τα πατήματα (θέλει --dxf· το αρχικό δεν αλλάζει)")
    p.add_argument(
        "--ypsos-keimenou",
        type=float,
        default=YPSOS_KEIMENOU,
        help=f"ύψος της αρίθμησης πατημάτων στο DXF πρότασης, m (προεπιλογή {YPSOS_KEIMENOU}· χωρίς πηγή)",
    )
    p.add_argument("--anafora", help="γράφει την αναφορά JSON σε αυτό το αρχείο")
    p.add_argument(
        "--dexou-ektos",
        action="store_true",
        help="ευθύ σκέλος: δέχεται πατήματα που βγαίνουν εκτός περιγράμματος (αλλιώς σφάλμα, κωδικός 1)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση αναφοράς που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    mikos, platos, perigramma = a.mikos, a.platos, None
    try:
        if a.ifc:
            if not a.skala or a.dxf or mikos is not None or platos is not None:
                raise ValueError("το --ifc θέλει --skala και δεν συνδυάζεται με --dxf ή --mikos/--platos")
            apo_ifc = diavase_perigramma_ifc(Path(a.ifc), a.skala, anoxi_enosis=a.anoxi_enosis)
            perigramma = apo_ifc.perigramma
            mikos, platos = perigramma.mikos, perigramma.platos
            a.ifc_stoixeia = {
                "ifc": a.ifc,
                "sha256": hashlib.sha256(Path(a.ifc).read_bytes()).hexdigest(),  # Κ-099: ίχνος της πηγής
                "skala": a.skala,
                "global_id": apo_ifc.global_id,
                "onoma": apo_ifc.onoma,
                "klasi": apo_ifc.klasi,
                "meri": apo_ifc.meri,
                "z_m": [round(apo_ifc.z_elaxisto, 4), round(apo_ifc.z_megisto, 4)],
                "tripes": apo_ifc.tripes,
                "anoxi_enosis_m": apo_ifc.anoxi_enosis,
                "kena_enosis": apo_ifc.kena_enosis,
            }
        elif a.skala:
            raise ValueError("το --skala θέλει --ifc")
        elif a.dxf:
            if not a.stroma or mikos is not None or platos is not None:
                raise ValueError("το --dxf θέλει --stroma και δεν συνδυάζεται με --mikos/--platos")
            perigramma = diavase_perigramma(Path(a.dxf), a.stroma, a.monada)
            mikos, platos = perigramma.mikos, perigramma.platos
        elif mikos is None or platos is None:
            raise ValueError("δώσε είτε --mikos και --platos είτε --dxf με --stroma είτε --ifc με --skala")
        if a.dxf_protasi and perigramma is None:
            raise ValueError("το --dxf-protasi θέλει --dxf και --stroma ή --ifc και --skala")
        if a.dxf_protasi and a.ifc and Path(a.dxf_protasi).resolve() == Path(a.ifc).resolve():
            raise ValueError("το --dxf-protasi πρέπει να είναι άλλο αρχείο από το --ifc (το IFC μόνο διαβάζεται)")
        if a.dxf_protasi and a.dxf and Path(a.dxf_protasi).resolve() == Path(a.dxf).resolve():
            raise ValueError(
                "το --dxf-protasi πρέπει να είναι άλλο αρχείο από το --dxf (το σχέδιο του μηχανικού δεν αλλάζει)"
            )
        if a.dxf_protasi and Path(a.dxf_protasi).exists() and not a.force:
            raise ValueError(f"το DXF πρότασης υπάρχει ήδη: {a.dxf_protasi} (--force για αντικατάσταση)")
        _elegxos_kagkelo(a)
        if a.schima == "gamma":
            if perigramma is None:
                raise ValueError("το --schima gamma θέλει --dxf και --stroma ή --ifc και --skala")
            return _trexe_gamma(a, perigramma)
        if a.schima == "gamma-lopa":
            if perigramma is None:
                raise ValueError("το --schima gamma-lopa θέλει --dxf και --stroma ή --ifc και --skala")
            return _trexe_gamma_lopa(a, perigramma)
        lysi = lyse(ypsos_orofou=a.ypsos, mikos=mikos, platos=platos)
    except ValueError as e:
        print(f"✗ skalia-diataxi: {e}", file=sys.stderr)
        return 2
    d = lysi.diataxi
    patimata = topothetise(perigramma, d) if perigramma is not None and d is not None else []
    anafora: dict[str, Any] = {
        "pigi": PIGI,
        "eisodos": {"ypsos": a.ypsos, "mikos": mikos, "platos": platos},
        "perigramma": None
        if perigramma is None
        else {
            "dxf": a.dxf,
            "stroma": a.stroma,
            "monada": a.monada,
            "emvado": round(perigramma.emvado, 4),
            "orthogonio": perigramma.orthogonio,
            **_ifc(a),
        },
        "kanones": {k: v for k, v in vars(KANONES).items()},
        "lysi": None
        if d is None
        else {
            "rixtia": d.rixtia,
            "ypsos": round(d.ypsos, 5),
            "patima": round(d.patima, 5),
            "mikos_skalas": round(d.mikos_skalas, 5),
            "dipli_synolo": round(2 * d.ypsos + d.patima, 5),
        },
        "patimata": [
            {
                "arithmos": p.arithmos,
                "gonies": [[round(x, 4), round(y, 4)] for x, y in p.gonies],
                "ektos_m2": round(p.ektos, 5),
            }
            for p in patimata
        ],
        "eidopoiisi": lysi.eidopoiisi,
    }
    if a.anafora:
        out = Path(a.anafora)
        if out.exists() and not a.force:
            print(f"✗ skalia-diataxi: η αναφορά υπάρχει ήδη: {out} (--force για αντικατάσταση)", file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if d is None:
        print(f"✗ {lysi.eidopoiisi}")
        return 1
    ektos = [p.arithmos for p in patimata if p.ektos > 0]
    if ektos and not a.dexou_ektos:
        # τα σκαλιά μπαίνουν πάντα μέσα στο περίγραμμα (#366): σφάλμα, εκτός αν ο μηχανικός το δεχτεί ρητά
        print(
            f"✗ τα πατήματα {ektos} βγαίνουν εκτός του περιγράμματος (μη ορθογώνιο)· δεν γράφεται πρόταση· "
            "--dexou-ektos μόνο με απόφαση του μηχανικού"
        )
        return 1
    if a.dxf_protasi and perigramma is not None:
        grapse_dxf(Path(a.dxf_protasi), perigramma, patimata, a.monada, ypsos_keimenou=a.ypsos_keimenou)
    if ektos:
        print(f"⚠ τα πατήματα {ektos} βγαίνουν εκτός του περιγράμματος· γίνεται δεκτό με --dexou-ektos")
    print(
        f"{d.rixtia} ρίχτια × {d.ypsos * 100:.2f} cm · πάτημα {d.patima * 100:.2f} cm · "
        f"2Υ+Π {(2 * d.ypsos + d.patima) * 100:.1f} cm · μήκος σκάλας {d.mikos_skalas:.3f} m ({PIGI})"
    )
    return 0


def _ifc(a: argparse.Namespace) -> dict[str, Any]:
    """Τα στοιχεία της σκάλας του IFC για την αναφορά (κενό όταν το περίγραμμα ήρθε από DXF)."""
    stoixeia: dict[str, Any] = getattr(a, "ifc_stoixeia", None) or {}
    return {"apo_ifc": stoixeia} if stoixeia else {}


def _elegxos_kagkelo(a: argparse.Namespace) -> None:
    if a.kagkelo and (a.schima not in ("gamma", "gamma-lopa") or not a.dxf_protasi):
        raise ValueError("το --kagkelo θέλει --schima gamma ή gamma-lopa και --dxf-protasi")


def _trexe_gamma(a: argparse.Namespace, perigramma: Perigramma) -> int:
    """Σκάλα Γ με πλατύσκαλο (φάση 5): ίδια αναφορά και DXF πρότασης με το ευθύ σκέλος, και για τα δύο σκέλη."""
    lysi = lyse_gamma(perigramma, a.ypsos)
    d = lysi.diataxi
    anafora: dict[str, Any] = {
        "pigi": PIGI,
        "schima": "gamma",
        "eisodos": {"ypsos": a.ypsos, "dxf": a.dxf, "stroma": a.stroma, "monada": a.monada, **_ifc(a)},
        "kanones": {k: v for k, v in vars(KANONES).items()},
        "lysi": None
        if d is None
        else {
            "rixtia": d.rixtia,
            "rixtia_skelos_1": d.k1,
            "rixtia_skelos_2": d.k2,
            "ypsos": round(d.ypsos, 5),
            "patima": round(d.patima, 5),
            "dipli_synolo": round(2 * d.ypsos + d.patima, 5),
            "platoskalo_m": [round(x, 4) for x in d.platoskalo],
        },
        "patimata": []
        if d is None
        else [
            {
                "arithmos": p.arithmos,
                "platoskalo": p.arithmos == d.k1,
                "gonies": [[round(x, 4), round(y, 4)] for x, y in p.gonies],
                "ektos_m2": round(p.ektos, 5),
            }
            for p in d.patimata
        ],
        "eidopoiisi": lysi.eidopoiisi,
    }
    if a.anafora:
        out = Path(a.anafora)
        if out.exists() and not a.force:
            print(f"✗ skalia-diataxi: η αναφορά υπάρχει ήδη: {out} (--force για αντικατάσταση)", file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if d is None:
        print(f"✗ {lysi.eidopoiisi}")
        return 1
    if a.dxf_protasi:
        grapse_dxf(Path(a.dxf_protasi), perigramma, list(d.patimata), a.monada, ypsos_keimenou=a.ypsos_keimenou)
    if a.kagkelo:
        pleures = ("aristera", "dexia") if a.kagkelo == "kai-oi-dyo" else (a.kagkelo,)
        stuloi = kagkelo(list(d.patimata), plateia={d.k1}, pleures=pleures, platos_stylou=a.platos_stylou)
        anafora["platos_stylou"] = a.platos_stylou
        anafora["kagkelo"] = [
            {"patima": s.patima, "pleura": s.pleura, "thesi": [round(c, 4) for c in s.thesi], "stirixi": s.stirixi}
            for s in stuloi
        ]
        if a.dxf_protasi:
            prosthes_dxf(Path(a.dxf_protasi), stuloi, a.platos_stylou, a.monada)
        if a.anafora:
            Path(a.anafora).write_text(json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"{d.rixtia} ρίχτια ({d.k1} + πλατύσκαλο + {d.k2}) × {d.ypsos * 100:.2f} cm · πάτημα {d.patima * 100:.2f} cm · "
        f"2Υ+Π {(2 * d.ypsos + d.patima) * 100:.1f} cm · "
        f"πλατύσκαλο {d.platoskalo[0]:.3f} × {d.platoskalo[1]:.3f} m ({PIGI})"
    )
    return 0


def _trexe_gamma_lopa(a: argparse.Namespace, perigramma: Perigramma) -> int:
    """Σκάλα Γ με λοξά σκαλιά στη στροφή (φάση 7): ίδια αναφορά και DXF πρότασης με τη σκάλα Γ."""
    lysi = lyse_gamma_lopa(perigramma, a.ypsos, a.lopa)
    d = lysi.diataxi
    anafora: dict[str, Any] = {
        "pigi": PIGI,
        "schima": "gamma-lopa",
        "eisodos": {"ypsos": a.ypsos, "dxf": a.dxf, "stroma": a.stroma, "monada": a.monada, **_ifc(a)},
        "kanones": {k: v for k, v in vars(KANONES).items()},
        "lysi": None
        if d is None
        else {
            "rixtia": d.rixtia,
            "eutha_skelos_1": d.a,
            "lopa": d.n_lopa,
            "eutha_skelos_2": d.b,
            "ypsos": round(d.ypsos, 5),
            "patima": round(d.patima, 5),
            "patima_lopon": round(d.patima_lopon, 5),
            "r_esoteriko": round(d.r_esoteriko, 5),
            "esoteriko_patima": round(d.skalia[d.a].esoteriko or 0.0, 5),
            "dipli_synolo": round(2 * d.ypsos + d.patima, 5),
        },
        "patimata": []
        if d is None
        else [
            {
                "arithmos": p.arithmos,
                "lopo": d.a < p.arithmos <= d.a + d.n_lopa,
                "gonies": [[round(x, 4), round(y, 4)] for x, y in p.gonies],
                "ektos_m2": round(p.ektos, 5),
            }
            for p in d.patimata
        ],
        "eidopoiisi": lysi.eidopoiisi,
    }
    if a.anafora:
        out = Path(a.anafora)
        if out.exists() and not a.force:
            print(f"✗ skalia-diataxi: η αναφορά υπάρχει ήδη: {out} (--force για αντικατάσταση)", file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if d is None:
        print(f"✗ {lysi.eidopoiisi}")
        return 1
    if a.dxf_protasi:
        grapse_dxf(Path(a.dxf_protasi), perigramma, list(d.patimata), a.monada, ypsos_keimenou=a.ypsos_keimenou)
    if a.kagkelo:
        pleures = ("aristera", "dexia") if a.kagkelo == "kai-oi-dyo" else (a.kagkelo,)
        stuloi = kagkelo_lopa(d, pleures=pleures, platos_stylou=a.platos_stylou)
        anafora["platos_stylou"] = a.platos_stylou
        anafora["kagkelo"] = [
            {"patima": s.patima, "pleura": s.pleura, "thesi": [round(c, 4) for c in s.thesi], "stirixi": s.stirixi}
            for s in stuloi
        ]
        prosthes_dxf(Path(a.dxf_protasi), stuloi, a.platos_stylou, a.monada)
        if a.anafora:
            Path(a.anafora).write_text(json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"{d.rixtia} ρίχτια ({d.a} + {d.n_lopa} λοξά + {d.b}) × {d.ypsos * 100:.2f} cm · "
        f"πάτημα {d.patima * 100:.2f} cm · λοξά {d.patima_lopon * 100:.2f} cm στα 0,60 · "
        f"2Υ+Π {(2 * d.ypsos + d.patima) * 100:.1f} cm ({PIGI})"
    )
    return 0
