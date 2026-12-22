"""Συμφιλίωση κατόψεων DWG (DXF) με το μοντέλο IFC και μητρώο διαφορών με καταστάσεις (ΣΥΜΦ-01, #251).

Μόνο ανάγνωση για DXF, IFC και μητρώο εισόδου· ό,τι γράφεται πάει στον φάκελο εξόδου:
`mitroo_diaforon.json` (νέο μητρώο), `symfiliosi_anafora.json` / `.md` (πριν / μετά) και `epikalypsi_<nn>.png`.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import jsonschema

from . import dxf as dxfmod
from . import ifc as ifcmod
from . import nok_grafeiou
from .eikona import epikalypsi
from .geometria import enosi, plaisio, stroggylo
from .mitroo import OIKOGENEIES_NOK, OIKOGENEIES_OLES, diavase_arxiki, enimerose, metra
from .sygkrisi import Orofos, onoma_orofou, sygkrine

ARXEIO_MITROOU = "mitroo_diaforon.json"
ARXEIO_ANAFORAS = "symfiliosi_anafora.json"
ARXEIO_MD = "symfiliosi_anafora.md"
PROTYPO_DXF = r"^A-FP(\d\d)"  # αρχιτεκτονική κάτοψη ανά όροφο (A-FPnn…)
SXHMA = Path(__file__).with_name("sxhmata") / "mitroo_diaforon.schema.json"


def elegxe_mitroo(d: Any) -> None:
    """Έλεγχος του μητρώου με το σχήμα JSON· ValueError με το πρώτο σφάλμα."""
    sx = json.loads(SXHMA.read_text(encoding="utf-8"))
    sfalmata = sorted(jsonschema.Draft202012Validator(sx).iter_errors(d), key=lambda e: list(e.absolute_path))
    if sfalmata:
        e = sfalmata[0]
        thesi = "/".join(str(x) for x in e.absolute_path) or "(ρίζα)"
        raise ValueError(f"μη έγκυρο μητρώο ({thesi}): {e.message}")


def vres_dxf(fakelos: Path, protypo: str = PROTYPO_DXF) -> dict[int, Path]:
    """{αριθμός ορόφου: DXF} από τα ονόματα αρχείων (μία ομάδα στο πρότυπο = ο αριθμός)."""
    r = re.compile(protypo)
    if r.groups != 1:
        raise ValueError(f"το πρότυπο DXF χρειάζεται ακριβώς μία ομάδα: {protypo}")
    res: dict[int, Path] = {}
    for p in sorted(Path(fakelos).glob("*.dxf")):
        m = r.search(p.name)
        if not m:
            continue
        n = int(m.group(1))
        if n in res:
            raise ValueError(f"δύο DXF για τον όροφο {n}: {res[n].name}, {p.name}")
        res[n] = p
    if not res:
        raise ValueError(f"κανένα DXF με πρότυπο {protypo} στο {fakelos}")
    return res


def _orofos_ifc(n: int, orofoi: dict[str, float]) -> str:
    for onoma in sorted(orofoi):
        if re.fullmatch(r"-?\d+", onoma.strip()) and int(onoma) == n:
            return onoma
    raise ValueError(f"δεν βρέθηκε όροφος IFC με όνομα αριθμό {n} (υπάρχουν: {', '.join(sorted(orofoi))})")


@dataclass
class Apotelesma:
    mitroo: dict[str, Any]
    anafora: dict[str, Any]
    eikones: list[Path]


def symfiliose(
    dxf_fakelos: Path,
    ifc: Path,
    mitroo_arxeio: Path,
    exodos: Path,
    orio: tuple[float, float, float, float] | None = None,
    protypo: str = PROTYPO_DXF,
    tre3imo_id: str | None = None,
    imerominia: str | None = None,
    nimata: int | None = None,
    nok: bool = True,
    nok_parametroi: Path | None = None,
) -> Apotelesma:
    """Τρέχει τη σύγκριση και γράφει νέο μητρώο, αναφορά και εικόνες στο `exodos`.

    `nok`: συγκρίνει και τις κατηγορίες του ΝΟΚ με τον αλγόριθμο του γραφείου (`nok_grafeiou.py`, ΣΥΜΦ-02)·
    χωρίς αυτό, τα θέματά τους μένουν ως έχουν. `nok_parametroi`: JSON με τις παραμέτρους του έργου (κτίρια, αρμός,
    στηθαία, μετατόπιση του μοντέλου)· χωρίς αυτό οι ουδέτερες προεπιλογές (ένα κτίριο)."""
    # ένα διάβασμα: το sha256 της αναφοράς είναι των ίδιων bytes που συγκρίθηκαν, ακόμη κι αν το αρχείο αλλάξει μετά
    mitroo_bytes = Path(mitroo_arxeio).read_bytes()
    mitroo = json.loads(mitroo_bytes.decode("utf-8"))
    elegxe_mitroo(mitroo)
    arxiki = diavase_arxiki(mitroo, Path(mitroo_arxeio).parent)
    imerominia = imerominia or datetime.now().strftime("%Y-%m-%d")
    tre3imo_id = tre3imo_id or "ΤΡΕΞ-" + datetime.now().strftime("%Y%m%d-%H%M%S")

    model = ifcmod.diavase(Path(ifc), nimata=nimata)
    arxeia = vres_dxf(Path(dxf_fakelos), protypo)
    z_ola = sorted(model.orofoi.values())
    orofoi = []
    for n, p in sorted(arxeia.items()):
        onoma = _orofos_ifc(n, model.orofoi)
        z = model.orofoi[onoma]
        epomeno = next((x for x in z_ola if x > z + 0.5), z + 3.0)
        orofoi.append(Orofos(n, onoma, z, epomeno, dxfmod.diavase(p)))
    params_bytes = Path(nok_parametroi).read_bytes() if nok_parametroi else None
    params = json.loads(params_bytes.decode("utf-8")) if params_bytes is not None else None
    if params is not None and not isinstance(params, dict):
        raise ValueError(f"οι παράμετροι ΝΟΚ πρέπει να είναι αντικείμενο JSON: {nok_parametroi}")
    nok_g = nok_grafeiou.nok_orofon(arxeia, Path(ifc), params, plaisio(orio)) if nok else None
    apot = sygkrine(model, orofoi, plaisio(orio), nok_energos=nok, nok_grafeiou=nok_g)
    evrimata = [d.dict() for d in apot.diafores]
    oikogeneies = OIKOGENEIES_OLES if nok else OIKOGENEIES_OLES - OIKOGENEIES_NOK

    piges = {
        "ifc": {"arxeio": model.arxeio.name, "sha256": model.sha256},
        "dwg": {onoma_orofou(o.n): {"arxeio": o.katopsi.arxeio.name, "sha256": o.katopsi.sha256} for o in orofoi},
        "mitroo": {"arxeio": Path(mitroo_arxeio).name, "sha256": hashlib.sha256(mitroo_bytes).hexdigest()},
    }
    if params_bytes is not None and nok_parametroi is not None:
        piges["nok_parametroi"] = {
            "arxeio": Path(nok_parametroi).name,
            "sha256": hashlib.sha256(params_bytes).hexdigest(),
        }
    synola: dict[str, int] = {"evrimata": len(evrimata)}
    tre3imo: dict[str, Any] = {
        "id": tre3imo_id,
        "imerominia": imerominia,
        "piges": piges,
        "orio": list(orio) if orio else None,
        "synola": synola,
        "nok": nok,
    }
    en = enimerose(mitroo, evrimata, arxiki, tre3imo, oikogeneies)
    synola.update(
        {
            "vrethikan": len(en.vrethikan),
            "nea": len(en.nea),
            "epalitheftikan": len(en.epalitheftikan),
            "exafanistikan_xoris_apofasi": len(en.exafanistikan),
            "ektos_elegxou": len(en.ektos_elegxou),
            "nok_amethikta": len(en.ektos_trexsimatos),
        }
    )
    elegxe_mitroo(en.mitroo)

    kodikoi = en.kodikoi

    exodos.mkdir(parents=True, exist_ok=True)
    eikones = []
    oria_ola = enosi([o.DW for o in apot.orofoi] + [o.MW for o in apot.orofoi] + [o.plaka_m for o in apot.orofoi])
    for o in apot.orofoi:
        etik = [(k, d.g) for k, d in zip(kodikoi, apot.diafores, strict=True) if o.n in d.orofoi_n]
        g = enosi([o.DW, o.MW, o.plaka_m])
        oria = (g if not g.is_empty else oria_ola).bounds if not (g.is_empty and oria_ola.is_empty) else (0, 0, 1, 1)
        eikones.append(
            epikalypsi(o.DW, o.MW, o.grammes_dwg, o.plaka_m, etik, oria, exodos / f"epikalypsi_{o.n:02d}.png")
        )

    anafora = {
        "titlos": "Συμφιλίωση DWG ↔ μοντέλου (ΣΥΜΦ-01)",
        "tre3imo": tre3imo,
        "prin": metra(mitroo.get("diafores", [])),
        "meta": metra(en.mitroo["diafores"]),
        "vrethikan": en.vrethikan,
        "nea": en.nea,
        "epalitheftikan": en.epalitheftikan,
        "exafanistikan_xoris_apofasi": en.exafanistikan,
        "ektos_elegxou": en.ektos_elegxou,
        "nok_amethikta": en.ektos_trexsimatos,
        "simaies": en.simaies,
        "evrimata": [{"id": k, **e} for k, e in zip(kodikoi, evrimata, strict=True)],
        "lepta_exoterika": apot.lepta_exoterika,
        "orofoi": [
            {
                "orofos": onoma_orofou(o.n),
                "nok_dwg": _nok_synola(o.nok_d),
                "nok_montelo": _nok_synola(o.nok_m),
            }
            for o in apot.orofoi
        ],
        "eikones": [p.name for p in eikones],
    }
    (exodos / ARXEIO_MITROOU).write_text(json.dumps(en.mitroo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (exodos / ARXEIO_ANAFORAS).write_text(json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (exodos / ARXEIO_MD).write_text(markdown(anafora), encoding="utf-8")
    return Apotelesma(en.mitroo, anafora, eikones)


def _nok_synola(n: Any) -> dict[str, Any]:
    return {
        "mikto": stroggylo(sum(g.area for g in n.mikto)),
        "exostes": stroggylo(n.exostes.area),
        "imiypaithrioi": [
            {"embado": stroggylo(s.q.area), "anoixto_pososto": stroggylo(100 * s.pososto, 1), "pernaei": s.pernaei}
            for s in n.imiypaithrioi
        ],
        "erker": [stroggylo(e.area) for e in n.erker],
        "klimakostasio": stroggylo(n.klimakostasio.area),
    }


def _pinakas(prin: dict[str, int], meta: dict[str, int], titlos: str) -> list[str]:
    grammes = [f"| {titlos} | πριν | μετά |", "|---|---:|---:|"]
    for k in list(dict.fromkeys([*prin, *meta])):
        grammes.append(f"| {k} | {prin.get(k, 0)} | {meta.get(k, 0)} |")
    return grammes


def _grammi_nok(nok: bool, amethikta: int) -> str:
    if nok:
        return "- Κατηγορίες ΝΟΚ: **συγκρίθηκαν** (αλγόριθμος ΝΟΚ του γραφείου)"
    return f"- Κατηγορίες ΝΟΚ: δεν συγκρίθηκαν (`--xoris-nok`)· τα θέματά τους μένουν ως έχουν: **{amethikta}**"


def markdown(a: dict[str, Any]) -> str:
    """Η αναφορά σε μορφή markdown (ίδια δεδομένα με το JSON)."""
    t = a["tre3imo"]
    s = t["synola"]
    g = [
        f"# {a['titlos']}",
        "",
        f"Τρέξιμο **{t['id']}** · {t['imerominia']}",
        "",
        f"- IFC: `{t['piges']['ifc']['arxeio']}` (sha256 `{t['piges']['ifc']['sha256'][:16]}…`)",
        *(f"- DWG {k}: `{v['arxeio']}` (sha256 `{v['sha256'][:16]}…`)" for k, v in t["piges"]["dwg"].items()),
        f"- Μητρώο εισόδου: `{t['piges']['mitroo']['arxeio']}` (δεν αλλάζει· νέο μητρώο: `{ARXEIO_MITROOU}`)",
        "",
        "## Σύνοψη",
        "",
        f"- Ευρήματα τρεξίματος: **{s['evrimata']}**",
        f"- Ξαναβρέθηκαν (υπάρχοντα θέματα): **{s['vrethikan']}**",
        f"- Νέα θέματα (ΕΚΚΡΕΜΕΙ): **{s['nea']}**",
        f"- Επαληθεύτηκαν (ΔΙΟΡΘΩΘΗΚΕ → ΕΠΑΛΗΘΕΥΤΗΚΕ): **{s['epalitheftikan']}**",
        f"- Εξαφανίστηκαν χωρίς απόφαση (σημαία, όχι κλείσιμο): **{s['exafanistikan_xoris_apofasi']}**",
        f"- Εκτός αυτόματου ελέγχου (μένουν όπως είναι): **{s['ektos_elegxou']}**",
        _grammi_nok(t.get("nok", False), s.get("nok_amethikta", 0)),
        "",
        "## Πριν / μετά",
        "",
        *_pinakas(a["prin"]["ana_katastasi"], a["meta"]["ana_katastasi"], "Κατάσταση"),
        "",
        *_pinakas(a["prin"]["ana_katigoria"], a["meta"]["ana_katigoria"], "Κατηγορία"),
        "",
    ]
    if a["simaies"]:
        g += ["## Σημαίες", "", *(f"- {k}: {v}" for k, v in sorted(a["simaies"].items())), ""]
    if a["epalitheftikan"]:
        g += ["## Επαληθεύτηκαν", "", ", ".join(a["epalitheftikan"]), ""]
    g += [
        "## Ευρήματα τρεξίματος",
        "",
        "| Κωδικός | Όροφοι | Κατηγορία | DWG | Μοντέλο | Μέγεθος |",
        "|---|---|---|---|---|---|",
    ]
    for e in a["evrimata"]:
        kat = f"{e['katigoria']} *({e['peiramatiko']})*" if e.get("peiramatiko") else e["katigoria"]
        g.append(f"| {e['id']} | {', '.join(e['orofoi'])} | {kat} | {e['dwg']} | {e['montelo']} | {e['megethos']} |")
    g += ["", "## Εικόνες", "", "DWG μαύρο (γέμισμα γκρι), μοντέλο κόκκινο, κωδικοί μπλε.", ""]
    g += [f"- `{x}`" for x in a["eikones"]]
    return "\n".join(g) + "\n"
