# mypy: disallow-untyped-calls=False
"""Δωμάτια ως IfcSpace από τοίχους και ετικέτες κάτοψης (ΔΩΜ-01, #262· γραμμές διαχωρισμού και ονόματα ΔΩΜ-02, #264).

Ροή: IFC (μόνο ανάγνωση) → τομή τοίχων / κολονών / κουφωμάτων ανά όροφο → κλειστές περιοχές (με γέφυρες στα
ανοίγματα χωρίς κούφωμα) → ετικέτες της κάτοψης DXF (`A-AREA-IDEN`) → ακίνητο, αρίθμηση ΒΔ→ΝΑ, ύψη από τις πλάκες →
IfcSpace «ΔΩΜΑΤΙΟ» σε **υποψήφιο** IFC στον φάκελο εξόδου, με πίνακα, εικόνες και αναφορά. Το αρχικό IFC δεν
αλλάζει· το αποτύπωμα του ΝΟΚ ελέγχεται πριν και μετά (και στο υποψήφιο, ξανανοιγμένο από τον δίσκο).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell

from ..symfiliosi import vres_dxf
from ..symfiliosi.geometria import anoigma, enosi, kommatia
from .anagnosi import diavase_etiketes, diavase_ifc
from .diaxorismos import (
    STROSEIS_DIAXORISMOU,
    STROSEIS_XORISMATOS,
    GrammiDiaxorismou,
    diaxorise,
    xorise_dipla,
)
from .exodoi import eikona, pinakas_csv, pinakas_md
from .grafi import apotyposma_nok, arnisi_an_exei_domatia, grapse
from .grammes_dxf import Tmima, diavase_grammes
from .onomata import onomase, syndese
from .perasmata import PROEPILOGI, ParametroiPerasmaton, einai_perasmatos, grammes_toixon
from .perioxes import Domatio, akinito, antistoixise, arithmise, kleistes, ypsi
from .prosvasi import Exetasi, simeioseis_grammon, simeiosi_mikron
from .prosvasi import elegxe as elegxe_prosvasi
from .prosvasi import synopsi as synopsi_prosvasis
from .toixoi_katopsis import IxnosToixon, ixnos_toixon

ARXEIO_ANAFORAS = "domatia.json"
ARXEIO_CSV = "domatia.csv"
ARXEIO_MD = "domatia.md"
MISO_PLATOS_AKALYPTOU = 0.15  # m· στενότερη λωρίδα (έως 30 εκ.) δίπλα σε τοίχο δεν είναι ακάλυπτο τμήμα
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


@dataclass
class Evresi:
    """Το αποτέλεσμα της εύρεσης δωματίων όλων των ορόφων."""

    domatia: list[Domatio]
    ana_orofo: list[dict[str, Any]]
    xoris_katopsi: list[str]
    geometria: dict[str, tuple[Any, list[Any]]]  # όροφος → (στερεά, γέφυρες)
    grammes: list[GrammiDiaxorismou] = field(default_factory=list)
    portes: dict[str, list[Any]] = field(default_factory=dict)  # όροφος → περιβλήματα IfcDoor (ΠΡΟΣΒ-01)
    xamila: dict[str, Any] = field(default_factory=dict)  # όροφος → στερεά στο ύψος ποδιάς (ΠΡΟΣΒ-01)
    toixoi_dxf: dict[str, Any] = field(default_factory=dict)  # όροφος → γραμμές τοίχου της κάτοψης (ΠΡΟΣΒ-01)
    ixnos: dict[str, IxnosToixon] = field(default_factory=dict)  # όροφος → όσες δεν έχουν αντίστοιχο στο IFC


def vres_domatia(
    dedomena: Any,
    kat: dict[int, list[tuple[str, float, float]]],
    tmimata: dict[int, list[tuple[str, Tmima]]] | None = None,
    *,
    par: ParametroiPerasmaton = PROEPILOGI,
) -> Evresi:
    """Τα δωμάτια όλων των ορόφων που έχουν κάτοψη στο `kat` (αριθμός ορόφου → ετικέτες).

    `tmimata` (αριθμός ορόφου → (στρώση, τμήμα) της κάτοψης): πηγή των γραμμών διαχωρισμού (ΔΩΜ-02). Χωρίς αυτά,
    τα δωμάτια βγαίνουν μόνο από τα στερεά (όπως στο ΔΩΜ-01)."""
    tmimata = tmimata or {}
    diax_s = {s.casefold() for s in STROSEIS_DIAXORISMOU}
    xor_s = {s.casefold() for s in STROSEIS_XORISMATOS}
    orofoi = sorted(dedomena.orofoi, key=lambda o: o.z)
    plakes = [(p.zmin, p.zmax, p.kato) for p in dedomena.plakes]
    ev = Evresi([], [], [], {})
    syxonevmena: list[list[Any]] = []
    diplo_prin: dict[str, list[Any]] = {}
    for i, o in enumerate(orofoi):
        n = _arithmos_orofou(o.onoma)
        if n is None or n not in kat:
            ev.xoris_katopsi.append(o.onoma)
            continue
        sterea = dedomena.sterea.get(o.onoma)
        if sterea is None or sterea.is_empty:
            ev.xoris_katopsi.append(o.onoma)
            continue
        toixoi = dedomena.toixoi.get(o.onoma)
        akin = [(a.kodikos, a.kato) for a in dedomena.akinita if a.orofos == o.onoma]
        ktirio = enosi([g for _, g in akin]) if akin else None
        tm = tmimata.get(n, [])
        # χωρίς γραμμές διαχωρισμού (ΔΩΜ-01): για να φανεί ποια δωμάτια με δύο ετικέτες χωρίστηκαν
        an0 = antistoixise(kleistes(o.onoma, sterea, toixoi=toixoi), kat[n], ktirio=ktirio)
        diplo_prin[o.onoma] = [d.poly for d in an0.syxonevmena]
        dx = diaxorise(
            o.onoma,
            sterea,
            toixoi=toixoi,
            tmimata=[t for s, t in tm if s.casefold() in diax_s],
            stroseis=[s for s, _ in tm if s.casefold() in diax_s],
            ktirio=ktirio,
        )
        an = antistoixise(dx.perigrammata, kat[n], ktirio=ktirio)
        if an.syxonevmena:
            xor = [(s, t) for s, t in tm if s.casefold() in xor_s]
            dx2 = xorise_dipla(
                dx, toixoi=toixoi, tmimata=[t for _, t in xor], stroseis=[s for s, _ in xor], etiketes=kat[n]
            )
            if dx2 is not dx:
                dx = dx2
                an = antistoixise(dx.perigrammata, kat[n], ktirio=ktirio)
        pr = dx.perigrammata
        z_ep = orofoi[i + 1].z if i + 1 < len(orofoi) else None
        for d in pr.domatia:
            d.akinito = akinito(d, akin)
            ypsi(d, o.z, z_ep, plakes)
        ev.portes[o.onoma] = list(getattr(dedomena, "portes", {}).get(o.onoma, []))
        ev.xamila[o.onoma] = getattr(dedomena, "xamila", {}).get(o.onoma)
        ev.toixoi_dxf[o.onoma] = grammes_toixon([(s, t) for s, t in tm if s.casefold() in diax_s], par)
        ev.ixnos[o.onoma] = ixnos_toixon(
            [(s, t) for s, t in tm if s.casefold() in diax_s],
            sterea,
            toixoi=toixoi or [],
            portes=ev.portes[o.onoma],
            ktirio=enosi([pr.kelyfos, ktirio]),
            par=par,
        )
        syndese(
            pr.domatia,
            ev.portes[o.onoma],
            anoigmata=pr.gefyres,
            grammes=dx.grammes,
            xamila=ev.xamila[o.onoma],
            sterea=sterea,
            toixoi_dxf=ev.toixoi_dxf[o.onoma],
            par=par,
        )
        ev.domatia.extend(pr.domatia)
        syxonevmena.append(an.syxonevmena)
        ev.grammes.extend(dx.grammes)
        ev.geometria[o.onoma] = (sterea, pr.gefyres)
        ev.ana_orofo.append(
            {
                "orofos": o.onoma,
                "stathmi": round(o.z, 3),
                "domatia": len(pr.domatia),
                "xoris_etiketa": sum(1 for d in pr.domatia if not d.etiketes),
                "gefyres": len(pr.gefyres),
                "grammes_diaxorismou": len(dx.grammes),
                "mikos_grammon_m": round(sum(g.geom.length for g in dx.grammes), 2),
                "mikres_perioxes": len(pr.mikra),
                "xoris_kleisimo": [{"keimeno": k, "x": x, "y": y} for k, x, y in an.xoris_kleisimo],
                "se_mikres": [{"keimeno": k, "x": x, "y": y} for k, x, y in an.se_mikra],
                "syxonevmena": [],
                "etiketes_ektos_ktiriou": an.ektos,
                "ektos_etiketes": [{"keimeno": k, "x": x, "y": y} for k, x, y in an.ektos_etiketes],
            }
        )
    arithmise(ev.domatia)  # μία φορά για όλο το κτίριο: το «<ακίνητο>-NN» συνεχίζει από όροφο σε όροφο
    seira = {o.onoma: i for i, o in enumerate(orofoi)}
    ev.domatia.sort(key=lambda d: (seira[d.orofos], d.arithmos))
    for stoixeio, lista in zip(ev.ana_orofo, syxonevmena, strict=True):
        stoixeio["syxonevmena"] = [{"arithmos": d.arithmos, "etiketes": d.etiketes} for d in lista]
    onomase(ev.domatia, diplo_prin)
    return ev


def _anelegkta(ev: Evresi, dedomena: Any, kat: Iterable[int], par: ParametroiPerasmaton) -> list[str]:
    """Ό,τι δεν μπήκε στον έλεγχο πρόσβασης: όροφοι που παραλείφθηκαν ή έμειναν χωρίς χώρο, κατόψεις
    χωρίς όροφο, ακίνητα ή κομμάτια ακινήτων χωρίς χώρο, ετικέτες που δεν έπεσαν σε χώρο."""
    kat = set(kat)
    ap = []
    for on in ev.xoris_katopsi:
        aitia = "χωρίς τοίχους στο IFC" if _arithmos_orofou(on) in kat else "χωρίς κάτοψη DXF"
        ap.append(f"όροφος {on}: παραλείφθηκε, {aitia}")
    gnostoi = {_arithmos_orofou(o.onoma) for o in dedomena.orofoi}
    ap += [f"κάτοψη DXF ορόφου {n:02d}: δεν υπάρχει τέτοιος όροφος στο IFC" for n in sorted(kat - gnostoi)]
    me_domatia = {(d.akinito, d.orofos) for d in ev.domatia}
    for a in dedomena.akinita:
        if (a.kodikos, a.orofos) not in me_domatia:
            ap.append(f"ακίνητο {a.kodikos}, όροφος {a.orofos}: κανένα δωμάτιο (χωρίς κάτοψη ή χωρίς κλειστό χώρο)")
            continue
        sterea, gefyres = ev.geometria[a.orofos]
        gemato = enosi([sterea, *gefyres, *(d.poly for d in ev.domatia if d.orofos == a.orofos)])
        for q in kommatia(anoigma(a.kato.difference(gemato), MISO_PLATOS_AKALYPTOU)):
            if q.area >= par.elax_akalypto:
                s = q.representative_point()
                ap.append(
                    f"ακίνητο {a.kodikos}, όροφος {a.orofos}: {q.area:.2f} m² χωρίς χώρο, στο ({s.x:.2f}, {s.y:.2f})"
                )
    ap += [
        f"IfcSpace ακινήτου {kodikos}, όροφος {orofos or 'άγνωστος'}: χωρίς γεωμετρία στο IFC"
        for kodikos, orofos in getattr(dedomena, "xoris_geometria", [])
    ]
    for o in ev.ana_orofo:
        if not o["domatia"]:
            ap.append(f"όροφος {o['orofos']}: κανένας κλειστός χώρος")
        for e in [*o["xoris_kleisimo"], *o["se_mikres"]]:
            ap.append(f"όροφος {o['orofos']}: «{e['keimeno']}» χωρίς κλειστό χώρο")
        if o["ektos_etiketes"]:
            onomata = ", ".join(f"«{e['keimeno']}»" for e in o["ektos_etiketes"])
            ap.append(f"όροφος {o['orofos']}: ετικέτες έξω από κάθε περίγραμμα: {onomata}")
    return ap


def exetase_prosvasi(
    ev: Evresi,
    dedomena: Any,
    kat: Iterable[int],
    *,
    adiavastes: dict[int, dict[str, int]] | None = None,
    par: ParametroiPerasmaton = PROEPILOGI,
) -> tuple[Exetasi, dict[str, Any]]:
    """Ο έλεγχος πρόσβασης όλου του κτιρίου και η σύνοψή του (ΠΡΟΣΒ-01). `kat`: οι αριθμοί ορόφων με κάτοψη DXF·
    `adiavastes`: αριθμός ορόφου → οντότητες στρώσης τοίχου που δεν διαβάστηκαν (`GrammesDxf`)."""
    ap = elegxe_prosvasi(
        ev.domatia,
        ev.portes,
        ev.grammes,
        anoigmata={o: gf for o, (_, gf) in ev.geometria.items()},
        xamila=ev.xamila,
        sterea={o: st for o, (st, _) in ev.geometria.items()},
        toixoi_katopsis=ev.toixoi_dxf,
        xoris_ifc={o: x.esoterikoi for o, x in ev.ixnos.items()},
        par=par,
    )
    ap.eyrimata += [simeiosi_mikron(o["orofos"], o["mikres_perioxes"]) for o in ev.ana_orofo if o["mikres_perioxes"]]
    plithos = 0
    for on, x in ev.ixnos.items():
        alla = (adiavastes or {}).get(_arithmos_orofou(on) or 0, {})
        plithos += sum(alla.values())
        ap.eyrimata += simeioseis_grammon(on, x.ypoloipa, alla, par)
    return ap, synopsi_prosvasis(ap, _anelegkta(ev, dedomena, kat, par), par, adiavastes=plithos)


def _grapse_arxeio(p: Path, periexomeno: bytes | str, force: bool) -> Path:
    if p.exists() and not force:
        raise FileExistsError(f"υπάρχει ήδη: {p} (--force για αντικατάσταση)")
    if isinstance(periexomeno, str):
        p.write_text(periexomeno, encoding="utf-8", newline="\n")
    else:
        p.write_bytes(periexomeno)
    return p


def ektelese(
    ifc: Path,
    dxf_fakelos: Path,
    exodos: Path,
    *,
    nimata: int | None = None,
    force: bool = False,
    par: ParametroiPerasmaton = PROEPILOGI,
) -> Apotelesma:
    """Όλη η ροή. Το `ifc` μόνο διαβάζεται· ό,τι γράφεται πάει στον φάκελο `exodos`."""
    ifc, exodos = Path(ifc), Path(exodos)
    ypopsifio = exodos / f"{ifc.stem}{KATALIXI_YPOPSIFIOU}"
    if ypopsifio.resolve() == ifc.resolve():
        raise ValueError("το υποψήφιο δεν γράφεται πάνω στο αρχικό IFC")
    dxf = vres_dxf(dxf_fakelos)
    sha_prin = sha256(ifc)
    f = ifcopenshell.open(str(ifc))
    arnisi_an_exei_domatia(f)  # πριν από τα πλέγματα, που θέλουν λεπτά
    nok_prin = apotyposma_nok(f)
    dedomena = diavase_ifc(f, nimata=nimata)
    kat = {n: [(e.keimeno, e.x, e.y) for e in diavase_etiketes(p)] for n, p in dxf.items()}
    stroseis = (*STROSEIS_DIAXORISMOU, *STROSEIS_XORISMATOS)
    toixon = [s for s in STROSEIS_DIAXORISMOU if not einai_perasmatos(s, par)]
    grammes = {n: diavase_grammes(p, stroseis, toixon=toixon, anoxi=par.anoxi_kampylis) for n, p in dxf.items()}
    tmimata = {n: g.tmimata for n, g in grammes.items()}
    adiavastes = {n: g.adiavastes for n, g in grammes.items()}
    ev = vres_domatia(dedomena, kat, tmimata, par=par)
    prosvasi, synopsi = exetase_prosvasi(ev, dedomena, kat, adiavastes=adiavastes, par=par)
    domatia = ev.domatia
    pigi = f"ΔΩΜ-02: {ifc.name} (sha256 {sha_prin}) + κατόψεις DXF {', '.join(p.name for p in dxf.values())}"
    grapse(f, domatia, sha_pigis=sha_prin, pigi=pigi, klimaka=dedomena.klimaka, grammes=ev.grammes)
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
        "ergasia": "ΔΩΜ-02 (#264), πάνω στο ΔΩΜ-01 (#262)",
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
        "ana_pigi": {k: sum(1 for d in domatia if d.pigi == k) for k in sorted({d.pigi for d in domatia})},
        "grammes_diaxorismou": len(ev.grammes),
        "orofoi": ev.ana_orofo,
        "paraleiftikan": ev.xoris_katopsi,
        "anafores_anagnosis": dedomena.anafores,
        "prosvasi": [e.grammi() for e in prosvasi.eyrimata],
        "prosvasi_xoroi": [k.grammi() for k in prosvasi.katastaseis],
        "prosvasi_synopsi": synopsi,
    }
    arxeia = [ypopsifio]
    arxeia.append(_grapse_arxeio(exodos / ARXEIO_CSV, pinakas_csv(domatia), force))
    arxeia.append(_grapse_arxeio(exodos / ARXEIO_MD, pinakas_md(domatia, anafora), force))
    for on, (sterea, gf) in ev.geometria.items():
        n = _arithmos_orofou(on)
        ets = kat[n] if n is not None else []
        dom = [d for d in domatia if d.orofos == on]
        gr = [g.geom for g in ev.grammes if g.orofos == on]
        png = eikona(sterea, gf, dom, ets, grammes=gr)
        arxeia.append(_grapse_arxeio(exodos / f"domatia_orofos_{on}.png", png, force))
    anafora["arxeia"] = [p.name for p in arxeia]
    arxeia.append(
        _grapse_arxeio(exodos / ARXEIO_ANAFORAS, json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", force)
    )
    if not anafora["nok"]["idio"]:
        raise RuntimeError(f"το αποτύπωμα του ΝΟΚ άλλαξε ({nok_prin} → {nok_meta} / {nok_ypopsifiou}): δες {exodos}")
    return Apotelesma(domatia, anafora, arxeia)
