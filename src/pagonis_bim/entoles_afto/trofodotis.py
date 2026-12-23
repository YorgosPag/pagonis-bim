"""ΕΝΤ-ΑΥΤΟ-02: τροφοδότης του worker — θέματα-εντολές της σελίδας ελέγχων (Firebase) ⇒ `eiserxomena/`.

Η σελίδα γράφει κάθε θέμα 3D στη Realtime Database: `themata/<ergo>/<guid>` με πεδία `json` (το θέμα ως κείμενο JSON),
`katastasi`, `ypefthynos`, `stigmiotypo` (εικόνα· δεν διαβάζεται ποτέ). Ο τροφοδότης διαβάζει με το Firebase CLI και τη
σύνδεση του Γιώργου (όπως η γέφυρα θεμάτων του pagonis-elegxoi)· κανένα νέο κλειδί, μόνο ανάγνωση της βάσης.

Ανά γύρο:
1. λίστα των θεμάτων (`--shallow`, μόνο κλειδιά)·
2. για κάθε θέμα που δεν υπάρχει στο βιβλίο `trofodotis.json` (έως `trofodotis_orio_gyrou`): ανάγνωση του `json`·
3. θέμα-εντολή («Διαγραφή» / «Μετακίνηση») με κατάσταση στις `trofodotis_katastaseis` ⇒ `eiserxomena/<guid>.bcfzip`
   (BCF 3.0, Selection = τα στοιχεία της εντολής) και, για μετακίνηση, πρώτα `eiserxomena/<guid>.json` με τα αιτήματα
   (σχήμα `aitimataMetakinisis` της σελίδας)·
4. κάθε θέμα γράφεται στο βιβλίο ΜΙΑ φορά (εισαγωγή, όχι εντολή, παράλειψη): ιδεμπότητα με το guid του θέματος.

Ό,τι αποτύχει (δίκτυο, CLI) δεν γράφεται στο βιβλίο: ξαναδοκιμάζεται στον επόμενο γύρο.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..diagrafi import parametroi as diagrafi_parametroi
from ..entoles_koina import bcf
from ..metakinisi import parametroi as metakinisi_parametroi
from .ergatis import ID_RE, Riza, _grapse_json, _istoriko, _ora, parametroi

IFC_GUID_RE = re.compile(r"^[0-9A-Za-z_$]{22}$")
EKDOSI_THEMATOS = 1  # EKDOSI_THEMATOS της σελίδας (public/v3/themata_bcf.js)
BIVLIO = "trofodotis.json"

# (διαδρομή στη βάση, μόνο κλειδιά) ⇒ η τιμή JSON της διαδρομής (None αν δεν υπάρχει)
Anagnostis = Callable[[str, bool], Any]


def firebase_anagnostis(par: dict[str, Any] | None = None) -> Anagnostis:
    """Ανάγνωση με το Firebase CLI (`firebase database:get`), με τη σύνδεση του χρήστη των Windows."""
    p = par or parametroi()
    argv = [str(x) for x in p["trofodotis_firebase_entoli"]]
    exe = shutil.which(argv[0]) or argv[0]  # στα Windows: firebase.cmd
    ergo = str(p["trofodotis_firebase_ergo"])
    orio = float(p["trofodotis_orio_xronou_s"])

    def diavase(diadromi: str, mono_kleidia: bool = False) -> Any:
        cmd = [exe, *argv[1:], "database:get", diadromi, "--project", ergo]
        if mono_kleidia:
            cmd.append("--shallow")
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=orio, check=False)
        except subprocess.TimeoutExpired as e:
            raise OSError(f"firebase {diadromi}: πέρασε το όριο χρόνου {orio:g} s") from e
        if r.returncode != 0:
            lathos = r.stderr.decode("utf-8", "replace").strip().splitlines()[-3:]
            raise OSError(f"firebase {diadromi}: κωδικός {r.returncode} {' '.join(lathos)}")
        keimeno = r.stdout.decode("utf-8").strip()
        return json.loads(keimeno) if keimeno else None

    return diavase


def _bivlio(r: Riza) -> dict[str, dict[str, Any]]:
    p = r.riza / BIVLIO
    if not p.is_file():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    themata = d.get("themata", {}) if isinstance(d, dict) else {}
    return themata if isinstance(themata, dict) else {}


def _yparxei_eisodos(r: Riza, guid: str) -> bool:
    """Ασφάλεια αν χαθεί το βιβλίο: είσοδος με αυτό το id ήδη στα εισερχόμενα ή στα επεξεργασμένα."""
    if (r.eiserxomena / f"{guid}.bcfzip").is_file():
        return True
    return r.epexergasmena.is_dir() and any(r.epexergasmena.glob(f"{guid}*.bcfzip"))


def _arithmos(x: Any) -> float | None:
    if isinstance(x, bool) or not isinstance(x, int | float) or not math.isfinite(x):
        return None
    return float(x)


def _metatopisi(m: Any) -> dict[str, float] | None:
    if not isinstance(m, dict):
        return None
    v = {k: _arithmos(m.get(k)) for k in ("dx", "dy", "dz")}
    if any(x is None for x in v.values()):
        return None
    return {k: float(x) for k, x in v.items() if x is not None}


def taxinomisi(thema3d: Any, katastasi_eggrafis: Any, katastaseis: list[str]) -> tuple[str, str]:
    """(αποτέλεσμα, λόγος/είδος): ("diagrafi"|"metakinisi", "") για εισαγωγή, αλλιώς ("oxi_entoli"|"paralipsi", λόγος).

    Οι κανόνες της σελίδας (egkyriEntoli, aitimataMetakinisis): ίδια έκδοση θέματος, τύπος θέματος = ετικέτα της
    εντολής, στοιχεία με IFC GUID, για μετακίνηση αριθμητικά dx, dy, dz. Η κατάσταση της εγγραφής (αλλαγές της γέφυρας ή
    της σελίδας) υπερισχύει της κατάστασης μέσα στο `json`, όπως στο themaApoEggrafi.
    """
    if not isinstance(thema3d, dict) or not isinstance(thema3d.get("entoli"), dict):
        return "oxi_entoli", ""
    t, e = thema3d.get("thema"), thema3d["entoli"]
    eidos = e.get("entoli")
    etiketes = {
        "diagrafi": str(diagrafi_parametroi()["etiketa_diagrafis"]),
        "metakinisi": str(metakinisi_parametroi()["etiketa_metakinisis"]),
    }
    if eidos not in etiketes:
        return "paralipsi", f"άγνωστη εντολή {eidos!r}"
    if not isinstance(t, dict) or t.get("v") != EKDOSI_THEMATOS:
        return "paralipsi", "άγνωστη έκδοση θέματος"
    if t.get("typos") != etiketes[eidos]:
        return "paralipsi", f"τύπος θέματος {t.get('typos')!r} ≠ {etiketes[eidos]!r}"
    if not isinstance(t.get("guid"), str) or not ID_RE.match(t["guid"]):
        return "paralipsi", "μη έγκυρο guid θέματος"
    guids = e.get("guids")
    if not isinstance(guids, list) or not guids or not all(isinstance(g, str) and IFC_GUID_RE.match(g) for g in guids):
        return "paralipsi", "χωρίς έγκυρα στοιχεία (IFC GUID)"
    if eidos == "metakinisi" and _metatopisi(e.get("metatopisi")) is None:
        return "paralipsi", "μετακίνηση χωρίς αριθμητικά dx, dy, dz"
    katastasi = katastasi_eggrafis if isinstance(katastasi_eggrafis, str) and katastasi_eggrafis else t.get("katastasi")
    if katastasi not in katastaseis:
        return "paralipsi", f"κατάσταση {katastasi!r}"
    return str(eidos), ""


def aitimata_metakinisis(thema3d: dict[str, Any]) -> list[dict[str, Any]]:
    """Τα αιτήματα του ΜΕΤ-01 (σχήμα aitimataMetakinisis της σελίδας), ένα ανά στοιχείο.

    Η σελίδα γράφει την επιβεβαίωση ως `epivevaiothike`· το ΜΕΤ-01 διαβάζει `epivevaiosi`: μπαίνουν και τα δύο.
    """
    e, t = thema3d["entoli"], thema3d["thema"]
    m = _metatopisi(e["metatopisi"]) or {}
    epiv = {"epivevaiothike": True, "epivevaiosi": True} if e.get("epivevaiothike") is True else {}
    return [{"entoli": "metakinisi", "guid": g, "parametroi": {**m, **epiv}, "themaId": t["guid"]} for g in e["guids"]]


def _perigrafi(thema3d: dict[str, Any]) -> str:
    t, e = thema3d["thema"], thema3d["entoli"]
    grammes = [str(t.get("perigrafi") or "").strip()]
    onoma = " · ".join(str(e[k]) for k in ("klasi", "onoma", "orofos") if e.get(k))
    if onoma:
        grammes.append(f"Στοιχείο: {onoma}")
    if e.get("fero"):
        grammes.append("Φέρον στοιχείο.")
    if e.get("entoli") == "metakinisi":
        m = _metatopisi(e.get("metatopisi")) or {}
        grammes.append("Μετακίνηση (m): " + ", ".join(f"{k}={m.get(k, 0):g}" for k in ("dx", "dy", "dz")))
    grammes.append("Από τη σελίδα ελέγχων 3D (τροφοδότης ΕΝΤ-ΑΥΤΟ-02).")
    return "\n".join(g for g in grammes if g)


def grapse_eisodo(r: Riza, thema3d: dict[str, Any], eidos: str, par: dict[str, Any] | None = None) -> Path:
    """`eiserxomena/<guid>.bcfzip` (+ `<guid>.json` πρώτα, για μετακίνηση: ο worker ξεκινά από το .bcfzip)."""
    p = par or parametroi()
    t = thema3d["thema"]
    guid = str(t["guid"])
    if eidos == "metakinisi":
        _grapse_json(r.eiserxomena / f"{guid}.json", aitimata_metakinisis(thema3d))
    neo = bcf.NeoThema(
        guid=guid,
        titlos=str(t.get("titlos") or guid),
        tipos=str(t["typos"]),
        katastasi=str(p["trofodotis_katastaseis"][0]),
        perigrafi=_perigrafi(thema3d),
        guids_stoixeion=list(thema3d["entoli"]["guids"]),
    )
    syggrafeas = str(t.get("syggrafeas") or p["trofodotis_syggrafeas"])
    return bcf.neo_arxeio(r.eiserxomena / f"{guid}.bcfzip", [neo], syggrafeas)


def _json_thematos(timi: Any) -> Any:
    """Το πεδίο `json` είναι κείμενο JSON (η σελίδα το γράφει με JSON.stringify)."""
    if isinstance(timi, str):
        try:
            return json.loads(timi)
        except json.JSONDecodeError:
            return None
    return timi


def trofodosia(
    riza: Path,
    anagnostis: Anagnostis | None = None,
    ora: Callable[[], str] = _ora,
    orio: int | None = None,
) -> list[str]:
    """Ένας γύρος τροφοδότησης· επιστρέφει γραμμές αναφοράς (μία ανά θέμα που εξετάστηκε)."""
    r = Riza(Path(riza))
    par = parametroi()
    anag = anagnostis or firebase_anagnostis(par)
    ergo = str(par["trofodotis_ergo"])
    if not ID_RE.match(ergo):
        raise ValueError(f"μη έγκυρο έργο {ergo!r}")
    vasi = f"/themata/{ergo}"
    orio_ = int(par["trofodotis_orio_gyrou"]) if orio is None else orio
    katastaseis = [str(k) for k in par["trofodotis_katastaseis"]]

    lista = anag(vasi, True)
    kleidia = sorted(k for k in (lista or {}) if isinstance(k, str) and ID_RE.match(k))
    bivlio = _bivlio(r)
    nea = [k for k in kleidia if k not in bivlio]
    anafora: list[str] = []
    for guid in nea[: max(orio_, 0)]:
        try:
            if _yparxei_eisodos(r, guid):
                apot, logos = "eisagogi", "υπήρχε ήδη είσοδος"
            else:
                thema3d = _json_thematos(anag(f"{vasi}/{guid}/json", False))
                apot, logos = taxinomisi(thema3d, None, katastaseis)
                if apot in ("diagrafi", "metakinisi"):
                    # μόνο για εντολές: η κατάσταση της εγγραφής (π.χ. «Προς έλεγχο» από τη γέφυρα) υπερισχύει
                    apot, logos = taxinomisi(thema3d, anag(f"{vasi}/{guid}/katastasi", False), katastaseis)
                if apot in ("diagrafi", "metakinisi"):
                    if thema3d["thema"]["guid"] != guid:
                        apot, logos = "paralipsi", "το guid του θέματος διαφέρει από το κλειδί της εγγραφής"
                    else:
                        grapse_eisodo(r, thema3d, apot, par)
                        _istoriko(r, {"gegonos": "trofodosia", "id": guid, "entoli": apot}, ora)
                        apot, logos = "eisagogi", apot
        except (OSError, ValueError) as ex:
            anafora.append(f"✗ {guid}: {ex}")
            continue  # όχι στο βιβλίο: ξανά στον επόμενο γύρο
        bivlio[guid] = {"apotelesma": apot, **({"logos": logos} if logos else {}), "ora": ora()}
        _grapse_json(r.riza / BIVLIO, {"themata": bivlio})
        anafora.append(f"{guid}: {apot}{f' ({logos})' if logos else ''}")
    ypoloipa = len(nea) - min(len(nea), max(orio_, 0))
    if ypoloipa:
        anafora.append(f"… {ypoloipa} θέματα για τους επόμενους γύρους")
    return anafora
