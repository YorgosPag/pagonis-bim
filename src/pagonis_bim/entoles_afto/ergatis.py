"""ΕΝΤ-ΑΥΤΟ-01 (#311): αυτόματη εφαρμογή εντολών μοντέλου σε WIP· δημοσίευση μόνο μετά από «Εγκρίνω» (ISO 19650).

Ο worker τρέχει στο γραφείο κάθε 60″ (`tools/entoles_afto.ps1`, εγκατάσταση από τον Γιώργο). Όλα είναι αρχεία κάτω από
μία ρίζα· τίποτα δεν γράφεται πάνω σε υπάρχον μοντέλο και τίποτα δεν σβήνεται:

    SHARED/trexousa.json            η δημοσιευμένη αναθεώρηση (δείκτης) — {"anatheorisi": "P3", "ifc": "…"}
    SHARED/<όνομα>_P3.ifc           δημοσιευμένα μοντέλα (ποτέ αλλαγή)
    WIP/P4/                         νέα αναθεώρηση: model.ifc, themata.bcfzip, anafora.json, ids/, elegxoi.json
    eiserxomena/<id>.bcfzip         θέματα-εντολές «Ανοιχτό» (+ <id>.json με αιτήματα μετακίνησης)
    epexergasmena/                  οι είσοδοι μετά την επεξεργασία (μετακίνηση, όχι διαγραφή)
    anamoni/<id>.json               η ΜΙΑ εντολή που περιμένει «Εγκρίνω» / «Απόρριψη»
    apantiseis/<id>.json            η απόφαση {"apofasi": "egkrisi" | "aporripsi"} (bot εγκρίσεων ή CLI)
    exerxomena/telegram/<n>.json    μηνύματα για το Telegram (τα στέλνει το PowerShell· κλειδί μόνο εκεί, DPAPI)
    exerxomena/themata/<n>.json     αλλαγές θεμάτων για τη γέφυρα (κατάσταση, σοβαρότητα, υπεύθυνος, σχόλιο)
    istoriko.jsonl                  ιστορικό: ένα JSON ανά γεγονός, με χρόνους ανά βήμα

Μία εντολή τη φορά: όσο υπάρχει `anamoni/`, καμία νέα είσοδος δεν εφαρμόζεται.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
import time
import zipfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.validate

from ..diagrafi import efarmose as diagrafi_efarmose
from ..diagrafi import parametroi as diagrafi_parametroi
from ..entoles_koina import bcf
from ..entoles_koina.aitima import fortose_parametrous
from ..entoles_koina.anatheorisi import guids, sha256
from ..ids.elegxos import elegxos as ids_elegxos
from ..ids.elegxos import grapse as ids_grapse
from ..metakinisi import efarmose as metakinisi_efarmose
from ..metakinisi import parametroi as metakinisi_parametroi
from ..metakinisi.metakinisi import diavase_aitimata

ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
APOFASEIS = ("egkrisi", "aporripsi")
PROTHEMA_KOUMPIOU = "afto"  # callback_data «afto:<id>:egkrisi» (≤ 64 bytes, όριο του Telegram)
QTO = "Qto_SpaceBaseQuantities"


def parametroi() -> dict[str, Any]:
    return fortose_parametrous(Path(__file__).parent / "parametroi.json")


def _ora() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


@dataclass
class Riza:
    """Οι φάκελοι του worker κάτω από μία ρίζα."""

    riza: Path

    def __post_init__(self) -> None:
        self.riza = Path(self.riza)

    @property
    def shared(self) -> Path:
        return self.riza / "SHARED"

    @property
    def wip(self) -> Path:
        return self.riza / "WIP"

    @property
    def eiserxomena(self) -> Path:
        return self.riza / "eiserxomena"

    @property
    def epexergasmena(self) -> Path:
        return self.riza / "epexergasmena"

    @property
    def anamoni(self) -> Path:
        return self.riza / "anamoni"

    @property
    def apantiseis(self) -> Path:
        return self.riza / "apantiseis"

    @property
    def telegram(self) -> Path:
        return self.riza / "exerxomena" / "telegram"

    @property
    def themata(self) -> Path:
        return self.riza / "exerxomena" / "themata"

    @property
    def istoriko(self) -> Path:
        return self.riza / "istoriko.jsonl"

    @property
    def deiktis(self) -> Path:
        return self.shared / "trexousa.json"


@dataclass
class Xronometro:
    """Χρόνος ανά βήμα (s), για το ιστορικό (#311 σημ. 5)."""

    xronoi: dict[str, float] = field(default_factory=dict)

    @contextmanager
    def vima(self, onoma: str) -> Iterator[None]:
        t0 = time.perf_counter()
        try:
            yield
        finally:
            self.xronoi[onoma] = round(time.perf_counter() - t0, 3)


# ---------------------------------------------------------------- αρχεία


def _grapse_json(p: Path, d: Any) -> None:
    """Νέο JSON μέσω προσωρινού (ποτέ μισό αρχείο για τον αναγνώστη)."""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def _diavase_json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def _istoriko(r: Riza, gegonos: dict[str, Any], ora: Callable[[], str]) -> None:
    r.riza.mkdir(parents=True, exist_ok=True)
    with r.istoriko.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ora": ora(), **gegonos}, ensure_ascii=False) + "\n")


def diavase_istoriko(r: Riza) -> list[dict[str, Any]]:
    if not r.istoriko.is_file():
        return []
    return [json.loads(x) for x in r.istoriko.read_text(encoding="utf-8").splitlines() if x.strip()]


def _neo_exerxomeno(fakelos: Path, d: dict[str, Any]) -> Path:
    """Νέο αρχείο εξερχομένων με αύξοντα αριθμό (σειρά αποστολής)."""
    fakelos.mkdir(parents=True, exist_ok=True)
    n = 1 + max((int(p.stem) for p in fakelos.glob("*.json") if p.stem.isdigit()), default=0)
    p = fakelos / f"{n:06d}.json"
    _grapse_json(p, d)
    return p


def _telegram(r: Riza, keimeno: str, koumpia: list[dict[str, str]] | None = None) -> None:
    d: dict[str, Any] = {"text": keimeno}
    if koumpia:
        d["reply_markup"] = {"inline_keyboard": [koumpia]}
    _neo_exerxomeno(r.telegram, d)


def _thema(r: Riza, guid: str, **pedia: Any) -> None:
    _neo_exerxomeno(r.themata, {"guid": guid, **pedia})


# ---------------------------------------------------------------- αναθεωρήσεις


def trexousa(r: Riza) -> dict[str, Any]:
    if not r.deiktis.is_file():
        raise ValueError(f"δεν έχει γίνει αρχικοποίηση: λείπει το {r.deiktis}")
    d: dict[str, Any] = _diavase_json(r.deiktis)
    return d


def _arithmos(anatheorisi: str, prothema: str) -> int:
    m = re.fullmatch(re.escape(prothema) + r"(\d+)", anatheorisi)
    if not m:
        raise ValueError(f"η αναθεώρηση «{anatheorisi}» δεν έχει τη μορφή {prothema}<αριθμός>")
    return int(m.group(1))


def epomeni_anatheorisi(r: Riza, prothema: str) -> str:
    """Μετά από τη δημοσιευμένη ΚΑΙ από κάθε WIP (και απορριφθείσα): ποτέ δύο φάκελοι με το ίδιο όνομα."""
    n = _arithmos(str(trexousa(r)["anatheorisi"]), prothema)
    if r.wip.is_dir():
        for p in r.wip.iterdir():
            m = re.fullmatch(re.escape(prothema) + r"(\d+)", p.name)
            if m:
                n = max(n, int(m.group(1)))
    return f"{prothema}{n + 1}"


def arxikopoiisi(riza: Path, ifc: Path, anatheorisi: str, ora: Callable[[], str] = _ora) -> Path:
    """Αντίγραφο του μοντέλου στο SHARED ως πρώτη δημοσιευμένη αναθεώρηση (το πρωτότυπο δεν αγγίζεται)."""
    r = Riza(riza)
    par = parametroi()
    _arithmos(anatheorisi, str(par["prothema_anatheorisis"]))
    if r.deiktis.exists():
        raise ValueError(f"η ρίζα έχει ήδη αρχικοποιηθεί: {r.deiktis}")
    ifc = Path(ifc)
    if not ifc.is_file():
        raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
    r.shared.mkdir(parents=True, exist_ok=True)
    stoxos = r.shared / f"{ifc.stem}_{anatheorisi}.ifc"
    if stoxos.exists():
        raise ValueError(f"δεν γράφεται πάνω σε υπάρχον αρχείο: {stoxos}")
    shutil.copy2(ifc, stoxos)
    _grapse_json(r.deiktis, {"anatheorisi": anatheorisi, "ifc": stoxos.name, "sha256": sha256(stoxos)})
    _istoriko(r, {"gegonos": "arxikopoiisi", "anatheorisi": anatheorisi, "ifc": stoxos.name}, ora)
    return stoxos


def epistrofi(riza: Path, ora: Callable[[], str] = _ora) -> str:
    """Ο δείκτης γυρίζει στην προηγούμενη δημοσιευμένη αναθεώρηση (κανένα αρχείο δεν σβήνεται)."""
    r = Riza(riza)
    tr = trexousa(r)
    dimosieumenes = [g for g in diavase_istoriko(r) if g.get("gegonos") in ("arxikopoiisi", "dimosieusi", "epistrofi")]
    seira: list[dict[str, Any]] = []
    for g in dimosieumenes:  # η στοίβα των δημοσιεύσεων· η επιστροφή βγάζει την κορυφή
        if g["gegonos"] == "epistrofi":
            if seira:
                seira.pop()
        else:
            seira.append(g)
    if len(seira) < 2 or seira[-1]["anatheorisi"] != tr["anatheorisi"]:
        raise ValueError("δεν υπάρχει προηγούμενη δημοσιευμένη αναθεώρηση")
    prohg = seira[-2]
    ifc = r.shared / str(prohg["ifc"])
    _grapse_json(r.deiktis, {"anatheorisi": prohg["anatheorisi"], "ifc": ifc.name, "sha256": sha256(ifc)})
    _istoriko(r, {"gegonos": "epistrofi", "apo": tr["anatheorisi"], "anatheorisi": prohg["anatheorisi"]}, ora)
    _telegram(r, f"↩️ Επιστροφή του μοντέλου στην αναθεώρηση {prohg['anatheorisi']} (από {tr['anatheorisi']}).")
    return str(prohg["anatheorisi"])


# ---------------------------------------------------------------- έλεγχοι


def elegxos_validate(ifc: Path, express: bool) -> list[str]:
    val: Any = ifcopenshell.validate  # χωρίς τύπους στο ifcopenshell
    log = val.json_logger()
    val.validate(ifcopenshell.open(str(ifc)), log, express_rules=express)
    return [str(x.get("message", x)) for x in log.statements if x.get("level") == "ERROR"]


def emvada_xoron(ifc: Path) -> dict[str, dict[str, Any]]:
    """{GlobalId χώρου: {onoma, emvado}} από το Qto_SpaceBaseQuantities (NetFloorArea)· χωρίς Qto ⇒ δεν μετρά."""
    f = ifcopenshell.open(str(ifc))
    out: dict[str, dict[str, Any]] = {}
    xoroi: list[Any] = list(f.by_type("IfcSpace"))
    for sp in xoroi:
        q = uel.get_psets(sp, qtos_only=True).get(QTO, {})
        if "NetFloorArea" in q:
            out[str(sp.GlobalId)] = {"onoma": str(sp.LongName or sp.Name or ""), "emvado": float(q["NetFloorArea"])}
    return out


def diafores_emvadon(prin: dict[str, dict[str, Any]], meta: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for g in sorted(set(prin) | set(meta)):
        a, b = prin.get(g), meta.get(g)
        ea, eb = (a or {}).get("emvado"), (b or {}).get("emvado")
        if ea is None or eb is None or abs(float(ea) - float(eb)) > 1e-6:
            out.append({"globalid": g, "onoma": (b or a or {}).get("onoma", ""), "prin": ea, "meta": eb})
    return out


def _ids(ifc: Path, kanones: Path, fakelos: Path, anatheorisi: str) -> int:
    ap = ids_elegxos(ifc, kanones, anatheorisi)
    ids_grapse(ap, fakelos)
    return int(ap.dedomena["synopsi"]["stoixeia_me_elleipseis"])


# ---------------------------------------------------------------- εφαρμογή


@dataclass
class Eisodos:
    id: str
    bcf: Path
    aitimata: Path | None


def eisodoi(r: Riza) -> list[Eisodos]:
    """Οι είσοδοι κατά όνομα (σειρά άφιξης)· `<id>.bcfzip` + προαιρετικό `<id>.json`."""
    if not r.eiserxomena.is_dir():
        return []
    out = []
    for p in sorted(r.eiserxomena.glob("*.bcfzip")):
        js = p.with_suffix(".json")
        out.append(Eisodos(p.stem, p, js if js.is_file() else None))
    return out


def _eidos(e: Eisodos, themata: list[bcf.Thema]) -> str:
    et_d = str(diagrafi_parametroi()["etiketa_diagrafis"])
    et_m = str(metakinisi_parametroi()["etiketa_metakinisis"])
    eidi = {
        "diagrafi" if et_d in (th.tipos, *th.etiketes) else "metakinisi" if et_m in (th.tipos, *th.etiketes) else ""
        for th in themata
    } - {""}
    if len(eidi) != 1:
        raise ValueError(
            f"η είσοδος {e.id} πρέπει να έχει θέματα ΕΝΟΣ είδους εντολής (βρέθηκαν: {sorted(eidi) or '—'})"
        )
    eidos = eidi.pop()
    if eidos == "metakinisi" and e.aitimata is None:
        raise ValueError(f"η μετακίνηση {e.id} θέλει αιτήματα JSON (<id>.json) με dx, dy, dz")
    return eidos


def _logoi_apotyxias(anafora: dict[str, Any]) -> list[str]:
    """Φέρον / απόφαση / απόρριψη / ευρήματα της εντολής ⇒ δεν προχωρά (#311 σημ. 3). Ανοχή σε εκδόσεις του ΜΕΤ."""
    out = [
        f"θέλει απόφαση {x.get('globalid', '')}: {x.get('logos', '')}"
        for x in anafora.get("thelei_apofasi_giorgou_i_statikou", [])
    ]
    out += [f"απορρίφθηκε {x.get('globalid', '')}: {x.get('logos', '')}" for x in anafora.get("aporrifthikan", [])]
    out += [f"περιμένει επιβεβαίωση {x.get('globalid', '')}" for x in anafora.get("anamoni_epivevaiosis", [])]
    out += [str(x) for x in anafora.get("eurimata", [])]
    return out


def _diafores(prin: Path, meta: Path, anafora: dict[str, Any]) -> dict[str, Any]:
    gp, gm = guids(ifcopenshell.open(str(prin))), guids(ifcopenshell.open(str(meta)))
    return {
        "lipoun": sorted(gp - gm),
        "nea": sorted(gm - gp),
        "diagrafikan": [x["globalid"] for x in anafora.get("diagrafikan", [])],
        "metakinithikan": [x.get("globalid", "") for x in anafora.get("metakinithikan", [])],
    }


def _keimeno_egkrisis(id_: str, anatheorisi: str, eidos: str, diaf: dict[str, Any], elegxoi: dict[str, Any]) -> str:
    gr = [f"🛠 Εντολή {eidos} ({id_}) εφαρμόστηκε στη WIP {anatheorisi}", "", "Διαφορές:"]
    gr.append(f"· διαγράφηκαν {len(diaf['diagrafikan'])}, μετακινήθηκαν {len(diaf['metakinithikan'])}")
    gr.append(f"· GlobalId που λείπουν {len(diaf['lipoun'])}, νέα {len(diaf['nea'])}")
    gr.append("Εμβαδά χώρων:")
    if elegxoi["emvada"]:
        for x in elegxoi["emvada"][:10]:
            gr.append(f"· {x['onoma'] or x['globalid']}: {x['prin']} → {x['meta']} m²")
    else:
        gr.append("· καμία αλλαγή")
    gr.append("Έλεγχοι:")
    gr.append(f"· validate: {'εντάξει' if not elegxoi['validate'] else f'{len(elegxoi["validate"])} σφάλματα'}")
    gr.append(f"· IDS: {elegxoi['ids']}")
    gr.append("· διαφορές GlobalId: εντάξει")
    gr += ["", "Δημοσίευση (SHARED → σελίδα) μόνο με «Εγκρίνω»."]
    return "\n".join(gr)


def _apotyxia(
    r: Riza,
    e: Eisodos,
    themata: list[bcf.Thema],
    anatheorisi: str,
    logoi: list[str],
    xr: Xronometro,
    ora: Callable[[], str],
) -> str:
    par = parametroi()
    keimeno = f"Δεν εφαρμόστηκε αυτόματα (αναθεώρηση {anatheorisi}): " + "; ".join(logoi)
    for th in themata:
        _thema(
            r,
            th.guid,
            sovarotita=par["sovarotita_apotyxias"],
            ypefthynos=par["ypefthynos_apotyxias"],
            sxolio=keimeno,
        )
    _telegram(
        r,
        f"⛔ Εντολή {e.id}: δεν εφαρμόστηκε — {par['sovarotita_apotyxias']}, {par['ypefthynos_apotyxias']}\n"
        + "\n".join(f"· {x}" for x in logoi[:15]),
    )
    _metafora_eisodou(r, e)
    _istoriko(
        r, {"gegonos": "apotyxia", "id": e.id, "anatheorisi": anatheorisi, "logoi": logoi, "xronoi": xr.xronoi}, ora
    )
    return "apotyxia"


def _metafora_eisodou(r: Riza, e: Eisodos) -> None:
    r.epexergasmena.mkdir(parents=True, exist_ok=True)
    for p in (e.bcf, e.aitimata):
        if p is not None and p.exists():
            stoxos = r.epexergasmena / p.name
            n = 1
            while stoxos.exists():
                stoxos = r.epexergasmena / f"{p.stem}_{n}{p.suffix}"
                n += 1
            p.replace(stoxos)


def efarmogi(r: Riza, e: Eisodos, ora: Callable[[], str] = _ora) -> str:
    """Μία εντολή σε νέα WIP· «anamoni» (περιμένει έγκριση) ή «apotyxia» (Κρίσιμο, Στατική)."""
    par = parametroi()
    xr = Xronometro()
    anatheorisi = epomeni_anatheorisi(r, str(par["prothema_anatheorisis"]))
    themata: list[bcf.Thema] = []
    try:
        if not ID_RE.match(e.id):
            raise ValueError(f"μη έγκυρο όνομα εισόδου «{e.id}» (μόνο λατινικά, ψηφία, _ και -, ως 40)")
        with xr.vima("anagnosi"):
            themata = bcf.diavase(e.bcf)
            eidos = _eidos(e, themata)
        tr = trexousa(r)
        ifc_prin = r.shared / str(tr["ifc"])
        wip = r.wip / anatheorisi
        wip.mkdir(parents=True, exist_ok=False)
        ifc_meta, bcf_meta, anafora = wip / "model.ifc", wip / "themata.bcfzip", wip / "anafora.json"
        with xr.vima("efarmogi"):
            if eidos == "diagrafi":
                ap_d = diagrafi_efarmose(ifc_prin, e.bcf, ifc_meta, bcf_meta, anatheorisi, anafora)
                an = ap_d.anafora()
            else:
                assert e.aitimata is not None
                ap_m = metakinisi_efarmose(
                    ifc_prin, diavase_aitimata(e.aitimata), ifc_meta, anatheorisi, e.bcf, bcf_meta, anafora
                )
                an = ap_m.anafora()
        logoi = _logoi_apotyxias(an)
        if not logoi and not ifc_meta.is_file():
            logoi = ["η εντολή δεν άλλαξε τίποτα (δεν γράφτηκε νέο IFC)"]
        if logoi:
            return _apotyxia(r, e, themata, anatheorisi, logoi, xr, ora)
        elegxoi: dict[str, Any] = {}
        with xr.vima("validate"):
            elegxoi["validate"] = elegxos_validate(ifc_meta, bool(par["validate_kanones_express"]))
        with xr.vima("ids"):
            if par["ids_kanones"]:
                kanones = r.riza / str(par["ids_kanones"])
                n_prin = _ids(ifc_prin, kanones, wip / "ids_prin", str(tr["anatheorisi"]))
                n_meta = _ids(ifc_meta, kanones, wip / "ids", anatheorisi)
                elegxoi["ids"] = f"στοιχεία με ελλείψεις {n_prin} → {n_meta}"
                elegxoi["ids_xeiroterevei"] = n_meta > n_prin
            else:
                elegxoi["ids"] = "δεν ορίστηκε IDS (parametroi.ids_kanones)"
                elegxoi["ids_xeiroterevei"] = False
        with xr.vima("diafores"):
            diaf = _diafores(ifc_prin, ifc_meta, an)
            elegxoi["emvada"] = diafores_emvadon(emvada_xoron(ifc_prin), emvada_xoron(ifc_meta))
        _grapse_json(wip / "elegxoi.json", {"diafores": diaf, **elegxoi, "xronoi": xr.xronoi})
        logoi = [f"validate: {x}" for x in elegxoi["validate"][:10]]
        if elegxoi["ids_xeiroterevei"]:
            logoi.append(f"IDS: {elegxoi['ids']}")
        if logoi:
            return _apotyxia(r, e, themata, anatheorisi, logoi, xr, ora)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error, zipfile.BadZipFile) as ex:
        return _apotyxia(r, e, themata, anatheorisi, [f"σφάλμα: {ex}"], xr, ora)
    anamoni = {
        "id": e.id,
        "eidos": eidos,
        "anatheorisi": anatheorisi,
        "vasi": tr["anatheorisi"],
        "themata": [th.guid for th in themata],
        "ifc": str(ifc_meta.relative_to(r.riza)),
        "bcf": str(bcf_meta.relative_to(r.riza)),
        "sha256": sha256(ifc_meta),
        "diafores": diaf,
        "elegxoi": elegxoi,
        "xronoi": xr.xronoi,
        "ora": ora(),
    }
    _grapse_json(r.anamoni / f"{e.id}.json", anamoni)
    _telegram(
        r,
        _keimeno_egkrisis(e.id, anatheorisi, eidos, diaf, elegxoi),
        [
            {"text": "✅ Εγκρίνω", "callback_data": f"{PROTHEMA_KOUMPIOU}:{e.id}:egkrisi"},
            {"text": "❌ Απόρριψη", "callback_data": f"{PROTHEMA_KOUMPIOU}:{e.id}:aporripsi"},
        ],
    )
    _metafora_eisodou(r, e)
    _istoriko(
        r, {"gegonos": "efarmogi", "id": e.id, "eidos": eidos, "anatheorisi": anatheorisi, "xronoi": xr.xronoi}, ora
    )
    return "anamoni"


# ---------------------------------------------------------------- απόφαση και δημοσίευση


def grapse_apofasi(riza: Path, id_: str, apofasi: str, apo: str = "cli", ora: Callable[[], str] = _ora) -> Path:
    """Η απόφαση ως αρχείο (το ίδιο γράφει το bot των εγκρίσεων από το κουμπί)· μία φορά ανά εντολή."""
    r = Riza(riza)
    if not ID_RE.match(id_) or apofasi not in APOFASEIS:
        raise ValueError(f"μη έγκυρη απόφαση: {id_} / {apofasi}")
    if not (r.anamoni / f"{id_}.json").is_file():
        raise ValueError(f"καμία εντολή σε αναμονή με id {id_}")
    p = r.apantiseis / f"{id_}.json"
    if p.exists():
        raise ValueError(f"υπάρχει ήδη απόφαση για {id_}")
    _grapse_json(p, {"apofasi": apofasi, "apo": apo, "ora": ora()})
    return p


def _entoles_dimosieusis(par: dict[str, Any], ifc: Path, anatheorisi: str, fakelos: Path) -> list[str]:
    """Εξαγωγή 3D / ανέβασμα: εντολές από τις παραμέτρους· επιστρέφει τα σφάλματα (ποτέ shell)."""
    sfalmata = []
    for prot in par["entoles_dimosieusis"]:
        argv = [str(x).format(ifc=ifc, anatheorisi=anatheorisi, fakelos=fakelos) for x in prot]
        try:
            res = subprocess.run(argv, capture_output=True, text=True, timeout=float(par["orio_xronou_dimosieusis_s"]))
        except (OSError, subprocess.TimeoutExpired) as ex:
            sfalmata.append(f"{argv[0]}: {ex}")
            continue
        if res.returncode != 0:
            sfalmata.append(f"{argv[0]}: κωδικός {res.returncode}: {res.stderr.strip()[-300:]}")
    return sfalmata


def _dimosieusi(r: Riza, a: dict[str, Any], xr: Xronometro) -> tuple[Path, list[str]]:
    par = parametroi()
    tr = trexousa(r)
    wip_ifc = r.riza / str(a["ifc"])
    if sha256(wip_ifc) != a["sha256"]:
        raise ValueError(f"η WIP {a['anatheorisi']} άλλαξε μετά τους ελέγχους (sha256)· δεν δημοσιεύεται")
    if tr["anatheorisi"] != a["vasi"]:
        raise ValueError(f"η δημοσιευμένη αναθεώρηση άλλαξε ({a['vasi']} → {tr['anatheorisi']})· δεν δημοσιεύεται")
    vasi = re.sub(r"_" + re.escape(str(tr["anatheorisi"])) + r"$", "", Path(str(tr["ifc"])).stem)
    stoxos = r.shared / f"{vasi}_{a['anatheorisi']}.ifc"
    if stoxos.exists():
        raise ValueError(f"δεν γράφεται πάνω σε υπάρχον αρχείο: {stoxos}")
    with xr.vima("antigrafi_shared"):
        shutil.copy2(wip_ifc, stoxos)
        bcf_wip = r.riza / str(a["bcf"])
        if bcf_wip.is_file():
            shutil.copy2(bcf_wip, r.shared / f"{vasi}_{a['anatheorisi']}.bcfzip")
        _grapse_json(r.deiktis, {"anatheorisi": a["anatheorisi"], "ifc": stoxos.name, "sha256": a["sha256"]})
    with xr.vima("selida"):
        sfalmata = _entoles_dimosieusis(par, stoxos, str(a["anatheorisi"]), r.shared)
    return stoxos, sfalmata


def xeirismos_apofasis(r: Riza, a: dict[str, Any], ora: Callable[[], str] = _ora) -> str | None:
    """Αν υπάρχει απόφαση για την εντολή σε αναμονή: δημοσίευση ή απόρριψη. None ⇒ ακόμη αναμονή."""
    id_ = str(a["id"])
    pa = r.apantiseis / f"{id_}.json"
    if not pa.is_file():
        return None
    par = parametroi()
    apofasi = str(_diavase_json(pa).get("apofasi"))
    xr = Xronometro()
    an = str(a["anatheorisi"])
    if apofasi == "egkrisi":
        try:
            stoxos, sfalmata = _dimosieusi(r, a, xr)
        except (OSError, ValueError) as ex:
            _telegram(r, f"⛔ Η δημοσίευση της {an} ({id_}) απέτυχε: {ex}\nΗ WIP μένει· η εντολή παραμένει σε αναμονή.")
            _istoriko(r, {"gegonos": "sfalma_dimosieusis", "id": id_, "anatheorisi": an, "sfalma": str(ex)}, ora)
            pa.replace(pa.with_name(f"{id_}_sfalma_{int(time.time())}.json"))  # νέα απόφαση μπορεί να ξαναδοθεί
            return "sfalma"
        sxolio = str(par["keimeno_efarmogis"]).format(anatheorisi=an)
        for g in a["themata"]:
            _thema(r, g, katastasi=par["katastasi_meta_dimosieusi"], sxolio=sxolio)
        gr = [f"✅ Δημοσιεύτηκε η {an} ({id_}) στο SHARED: {stoxos.name}"]
        gr += [f"⚠️ σελίδα: {x}" for x in sfalmata]
        _telegram(r, "\n".join(gr))
        _istoriko(
            r,
            {
                "gegonos": "dimosieusi",
                "id": id_,
                "anatheorisi": an,
                "ifc": stoxos.name,
                "sfalmata_selidas": sfalmata,
                "xronoi": xr.xronoi,
            },
            ora,
        )
        apotelesma = "dimosieusi"
    else:
        for g in a["themata"]:
            _thema(r, g, katastasi=par["katastasi_aporripsis"], sxolio=f"Απορρίφθηκε η αναθεώρηση {an}· η WIP μένει.")
        _telegram(r, f"❌ Απορρίφθηκε η {an} ({id_}). Η WIP μένει, το θέμα ξανανοίγει.")
        _istoriko(r, {"gegonos": "aporripsi", "id": id_, "anatheorisi": an}, ora)
        apotelesma = "aporripsi"
    (r.anamoni / f"{id_}.json").replace(_neos_fakelos(r.epexergasmena) / f"{id_}_anamoni.json")
    return apotelesma


def _neos_fakelos(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p


def gyros(riza: Path, ora: Callable[[], str] = _ora) -> list[str]:
    """Ένας γύρος του worker: πρώτα οι αποφάσεις, μετά (αν δεν περιμένει τίποτα) ΜΙΑ νέα εντολή."""
    r = Riza(riza)
    trexousa(r)  # χωρίς αρχικοποίηση: σφάλμα, όχι σιωπή
    egine: list[str] = []
    for p in sorted(r.anamoni.glob("*.json")) if r.anamoni.is_dir() else []:
        x = xeirismos_apofasis(r, _diavase_json(p), ora)
        egine.append(f"{p.stem}: {x or 'αναμονή απόφασης'}")
    if r.anamoni.is_dir() and any(r.anamoni.glob("*.json")):
        return egine  # μία εντολή τη φορά
    for e in eisodoi(r)[:1]:
        egine.append(f"{e.id}: {efarmogi(r, e, ora)}")
    return egine
