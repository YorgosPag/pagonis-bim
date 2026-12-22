# mypy: disallow-untyped-calls=False
"""Δωμάτια ως IfcSpace από τοίχους και ετικέτες κάτοψης (ΔΩΜ-01, #262).

Ροή: IFC (μόνο ανάγνωση) → τομή τοίχων / κολονών / κουφωμάτων ανά όροφο → κλειστές περιοχές (με γέφυρες στα
ανοίγματα χωρίς κούφωμα) → ετικέτες της κάτοψης DXF (`A-AREA-IDEN`) → ακίνητο, αρίθμηση ΒΔ→ΝΑ, ύψη από τις πλάκες →
IfcSpace «ΔΩΜΑΤΙΟ» σε **υποψήφιο** IFC στον φάκελο εξόδου, με πίνακα, εικόνες και αναφορά. Το αρχικό IFC δεν
αλλάζει· το αποτύπωμα του ΝΟΚ ελέγχεται πριν και μετά (και στο υποψήφιο, ξανανοιγμένο από τον δίσκο).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell

from ..symfiliosi import vres_dxf
from ..symfiliosi.geometria import enosi
from .anagnosi import diavase_etiketes, diavase_ifc
from .exodoi import eikona, pinakas_csv, pinakas_md
from .grafi import apotyposma_nok, grapse
from .perioxes import Domatio, akinito, antistoixise, arithmise, kleistes, ypsi

ARXEIO_ANAFORAS = "domatia.json"
ARXEIO_CSV = "domatia.csv"
ARXEIO_MD = "domatia.md"
KATALIXI_YPOPSIFIOU = "_DOMATIA_ypopsifio.ifc"


@dataclass
class Apotelesma:
    domatia: list[Domatio]
    anafora: dict[str, Any]
    arxeia: list[Path] = field(default_factory=list)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as r:
        for k in iter(lambda: r.read(1 << 20), b""):
            h.update(k)
    return h.hexdigest()


def _arithmos_orofou(onoma: str) -> int | None:
    return int(onoma) if onoma.isdigit() else None


def vres_domatia(
    dedomena: Any, kat: dict[int, list[tuple[str, float, float]]]
) -> tuple[list[Domatio], list[dict[str, Any]], list[str], dict[str, tuple[Any, list[Any]]]]:
    """Τα δωμάτια όλων των ορόφων που έχουν κάτοψη στο `kat` (αριθμός ορόφου → ετικέτες).

    Επιστρέφει (δωμάτια, αναφορά ανά όροφο, όροφοι χωρίς κάτοψη, όροφος → (στερεά, γέφυρες))."""
    orofoi = sorted(dedomena.orofoi, key=lambda o: o.z)
    plakes = [(p.zmin, p.zmax, p.kato) for p in dedomena.plakes]
    ola: list[Domatio] = []
    ana_orofo: list[dict[str, Any]] = []
    xoris: list[str] = []
    geometria: dict[str, tuple[Any, list[Any]]] = {}
    for i, o in enumerate(orofoi):
        n = _arithmos_orofou(o.onoma)
        if n is None or n not in kat:
            xoris.append(o.onoma)
            continue
        sterea = dedomena.sterea.get(o.onoma)
        if sterea is None or sterea.is_empty:
            xoris.append(o.onoma)
            continue
        pr = kleistes(o.onoma, sterea, toixoi=dedomena.toixoi.get(o.onoma))
        akin = [(a.kodikos, a.kato) for a in dedomena.akinita if a.orofos == o.onoma]
        an = antistoixise(pr, kat[n], ktirio=enosi([g for _, g in akin]) if akin else None)
        z_ep = orofoi[i + 1].z if i + 1 < len(orofoi) else None
        for d in pr.domatia:
            d.akinito = akinito(d, akin)
            ypsi(d, o.z, z_ep, plakes)
        arithmise(pr.domatia)
        pr.domatia.sort(key=lambda d: d.arithmos)
        ola.extend(pr.domatia)
        geometria[o.onoma] = (sterea, pr.gefyres)
        ana_orofo.append(
            {
                "orofos": o.onoma,
                "stathmi": round(o.z, 3),
                "domatia": len(pr.domatia),
                "xoris_etiketa": sum(1 for d in pr.domatia if not d.etiketes),
                "gefyres": len(pr.gefyres),
                "mikres_perioxes": len(pr.mikra),
                "xoris_kleisimo": [{"keimeno": k, "x": x, "y": y} for k, x, y in an.xoris_kleisimo],
                "se_mikres": [{"keimeno": k, "x": x, "y": y} for k, x, y in an.se_mikra],
                "syxonevmena": [{"arithmos": d.arithmos, "etiketes": d.etiketes} for d in an.syxonevmena],
                "etiketes_ektos_ktiriou": an.ektos,
            }
        )
    return ola, ana_orofo, xoris, geometria


def _grapse_arxeio(p: Path, periexomeno: bytes | str, force: bool) -> Path:
    if p.exists() and not force:
        raise FileExistsError(f"υπάρχει ήδη: {p} (--force για αντικατάσταση)")
    if isinstance(periexomeno, str):
        p.write_text(periexomeno, encoding="utf-8", newline="\n")
    else:
        p.write_bytes(periexomeno)
    return p


def ektelese(
    ifc: Path, dxf_fakelos: Path, exodos: Path, *, nimata: int | None = None, force: bool = False
) -> Apotelesma:
    """Όλη η ροή. Το `ifc` μόνο διαβάζεται· ό,τι γράφεται πάει στον φάκελο `exodos`."""
    ifc, exodos = Path(ifc), Path(exodos)
    ypopsifio = exodos / f"{ifc.stem}{KATALIXI_YPOPSIFIOU}"
    if ypopsifio.resolve() == ifc.resolve():
        raise ValueError("το υποψήφιο δεν γράφεται πάνω στο αρχικό IFC")
    dxf = vres_dxf(dxf_fakelos)
    sha_prin = sha256(ifc)
    f = ifcopenshell.open(str(ifc))
    nok_prin = apotyposma_nok(f)
    dedomena = diavase_ifc(f, nimata=nimata)
    kat = {n: [(e.keimeno, e.x, e.y) for e in diavase_etiketes(p)] for n, p in dxf.items()}
    domatia, ana_orofo, xoris, geometria = vres_domatia(dedomena, kat)
    pigi = f"ΔΩΜ-01: {ifc.name} (sha256 {sha_prin}) + κατόψεις DXF {', '.join(p.name for p in dxf.values())}"
    grapse(f, domatia, sha_pigis=sha_prin, pigi=pigi, klimaka=dedomena.klimaka)
    nok_meta = apotyposma_nok(f)

    exodos.mkdir(parents=True, exist_ok=True)
    if ypopsifio.exists() and not force:
        raise FileExistsError(f"υπάρχει ήδη: {ypopsifio} (--force για αντικατάσταση)")
    f.write(str(ypopsifio))
    nok_ypopsifiou = apotyposma_nok(ifcopenshell.open(str(ypopsifio)))
    sha_meta = sha256(ifc)
    if sha_meta != sha_prin:
        raise RuntimeError("το αρχικό IFC άλλαξε κατά την εκτέλεση· το υποψήφιο δεν είναι αξιόπιστο")

    anafora: dict[str, Any] = {
        "ergasia": "ΔΩΜ-01 (#262)",
        "katastasi": "ΥΠΟΨΗΦΙΟ — όχι αναθεώρηση",
        "ifc": ifc.name,
        "sha256_ifc": sha_prin,
        "sha256_ifc_meta": sha_meta,
        "ypopsifio": ypopsifio.name,
        "sha256_ypopsifiou": sha256(ypopsifio),
        "dxf": {str(n): p.name for n, p in sorted(dxf.items())},
        "nok": {
            "prin": nok_prin[0],
            "meta": nok_meta[0],
            "ypopsifio": nok_ypopsifiou[0],
            "xoroi_nok": nok_prin[1],
            "zones_nok": nok_prin[2],
            "idio": nok_prin == nok_meta == nok_ypopsifiou,
        },
        "domatia": len(domatia),
        "xoris_etiketa": sum(1 for d in domatia if not d.etiketes),
        "orofoi": ana_orofo,
        "paraleiftikan": xoris,
        "anafores_anagnosis": dedomena.anafores,
    }
    arxeia = [ypopsifio]
    arxeia.append(_grapse_arxeio(exodos / ARXEIO_CSV, pinakas_csv(domatia), force))
    arxeia.append(_grapse_arxeio(exodos / ARXEIO_MD, pinakas_md(domatia, anafora), force))
    for on, (sterea, gf) in geometria.items():
        n = _arithmos_orofou(on)
        ets = kat[n] if n is not None else []
        dom = [d for d in domatia if d.orofos == on]
        arxeia.append(_grapse_arxeio(exodos / f"domatia_orofos_{on}.png", eikona(sterea, gf, dom, ets), force))
    anafora["arxeia"] = [p.name for p in arxeia]
    arxeia.append(
        _grapse_arxeio(exodos / ARXEIO_ANAFORAS, json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", force)
    )
    if not anafora["nok"]["idio"]:
        raise RuntimeError(f"το αποτύπωμα του ΝΟΚ άλλαξε ({nok_prin} → {nok_meta} / {nok_ypopsifiou}): δες {exodos}")
    return Apotelesma(domatia, anafora, arxeia)
