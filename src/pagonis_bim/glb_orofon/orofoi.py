"""GLB-ΜΕΝΤ-01 (#341): GLB ορόφων από το `montelo_3d.json / .bin` του IFC, με τους μεντεσέδες ως features.

Ο παραγωγός είναι ο κώδικας του Claude `vendor/claude_bim/montelo_3d_glb.py` (BLD-05), που **δεν αλλάζει εδώ**. Εκείνος
πετά τα «μικροεξαρτήματα» της λίστας `SETTINGS['DROP']` (εγχ. §82.6: χερούλια, μεντεσέδες, πηχάκια, λάστιχα, βίδες
κάτω από 1:20)· γι' αυτό τα σημερινά GLB δεν έχουν κανένα `IfcDiscreteAccessory` `ΜΕΝΤΕΣΕΣ_ΕΠΑΝΩ` / `ΜΕΝΤΕΣΕΣ_ΚΑΤΩ`,
και το «Άνοιγμα φύλλων» της σελίδας (pagonis-elegxoi#511) δεν βρίσκει άξονα. Εδώ ο ίδιος παραγωγός φορτώνεται ως
module και τρέχει με `DROP` **χωρίς** τα προθέματα της παραμέτρου `kratise` (ΠΑΡ-01, προεπιλογή `ΜΕΝΤΕΣΕΣ`)· οι
ρυθμίσεις του module ξαναγίνονται όπως ήταν μετά την εκτέλεση. Γεωμετρία, όνομα (`n`), GlobalId (`gid`) και όροφος
βγαίνουν όπως σε κάθε άλλο στοιχείο· την κλάση IFC (`ifc`) τη γράφει μετά η `glb-klasi` (ΚΛΑΣΗ-01) από το IFC.

Πηγή (Κ-099): το `montelo_3d.json / .bin` που γράφει ο `vendor/claude_bim/ifc_se_montelo3d.py` από το IFC· η αναφορά
κρατά το sha256 των δύο αρχείων εισόδου. Η είσοδος δεν αλλάζει ποτέ· έξοδος κάτω από `public` απαγορεύεται.
Μόνιμη λύση: ο Claude να κάνει το `DROP` παράμετρο στην πηγή (`_CLAUDE\\scripts\\bim\\`) — πρόταση στο PR.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import struct
import sys
import tempfile
import types
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .apothiki import Metrisi, gemise, me_apothiki

VENDOR_GLB = Path(__file__).resolve().parents[3] / "vendor" / "claude_bim" / "montelo_3d_glb.py"
# ΠΑΡ-01: προθέματα ονομάτων που ΔΕΝ πετιούνται. Πηγή: απόφαση Γιώργου στο #341 (άξονας φύλλων για το
# pagonis-elegxoi#511)· χωρίς πηγή κανονισμού — το §82.6 αφορά σχέδια κάτω από 1:20, όχι το 3D της σελίδας.
KRATISE_PROEPILOGI: tuple[str, ...] = ("ΜΕΝΤΕΣΕΣ",)
ANAFORA = "glb_orofon.json"
EISODOI = ("montelo_3d.json", "montelo_3d.bin")
_APAGOREYMENOS_FAKELOS = "public"
_MAGIC, _JSON = 0x46546C67, 0x4E4F534A


@dataclass(frozen=True)
class Apotelesma:
    """Τι γράφτηκε: η αναφορά (dict) και η διαδρομή της."""

    anafora: dict[str, Any]
    arxeio: Path
    apothiki: Metrisi | None = None


def fortose_paragogo(diadromi: Path = VENDOR_GLB) -> types.ModuleType:
    """Φορτώνει τον παραγωγό GLB ως module (χωρίς να τρέξει το `main`). Θέλει numpy και meshoptimizer."""
    spec = importlib.util.spec_from_file_location("montelo_3d_glb", diadromi)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"δεν φορτώνεται ο παραγωγός GLB: {diadromi}")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except ModuleNotFoundError as e:  # meshoptimizer: δεν είναι εξάρτηση του repository (το αποφασίζει ο Γιώργος)
        raise RuntimeError(f"ο παραγωγός GLB θέλει το πακέτο «{e.name}» στο περιβάλλον που τρέχει") from e
    return mod


def drop_xoris(drop: Sequence[str], kratise: Sequence[str]) -> list[str]:
    """Η λίστα `DROP` χωρίς τα προθέματα `kratise`. ValueError για πρόθεμα που δεν υπάρχει (λάθος γραφή)."""
    agnosta = [k for k in kratise if k not in drop]
    if agnosta:
        raise ValueError(f"τα προθέματα {agnosta} δεν είναι στη λίστα DROP του παραγωγού {list(drop)}")
    return [d for d in drop if d not in kratise]


@contextlib.contextmanager
def _rythmiseis(mod: types.ModuleType, drop: list[str], argv: list[str]) -> Iterator[None]:
    palio_drop, palio_argv = mod.SETTINGS["DROP"], sys.argv
    mod.SETTINGS["DROP"] = drop
    sys.argv = argv
    try:
        yield
    finally:
        mod.SETTINGS["DROP"] = palio_drop
        sys.argv = palio_argv


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def features(data: bytes) -> list[dict[str, Any]]:
    """Τα features (extras του mesh) ενός GLB 2.0. Χωρίς ifcopenshell, για να τρέχει και στο περιβάλλον του meshopt."""
    magic, ekdosi, synolo = struct.unpack_from("<III", data, 0)
    mikos, eidos = struct.unpack_from("<II", data, 12)
    if magic != _MAGIC or ekdosi != 2 or synolo != len(data) or eidos != _JSON:
        raise ValueError("δεν είναι GLB 2.0 με JSON στο πρώτο chunk")
    js = json.loads(data[20 : 20 + mikos].decode("utf-8"))
    return [
        ft
        for m in js.get("meshes", [])
        for ft in ((m.get("extras") or {}).get("features") or [])
        if isinstance(ft, dict)
    ]


def metrisi(exodos: Path, kratise: Sequence[str]) -> list[dict[str, Any]]:
    """Ανά GLB ορόφου: features και πόσα αρχίζουν από κάθε πρόθεμα του `kratise` (με / χωρίς gid)."""
    ana: list[dict[str, Any]] = []
    for p in sorted(exodos.glob("montelo_3d_*.glb")):
        if p.name == "montelo_3d_xoroi.glb":
            continue
        fts = features(p.read_bytes())
        ana.append(
            {
                "arxeio": p.name,
                "features": len(fts),
                "kratithikan": {
                    k: {
                        "plithos": sum(str(ft.get("n", "")).startswith(k) for ft in fts),
                        "me_gid": sum(str(ft.get("n", "")).startswith(k) and bool(ft.get("gid")) for ft in fts),
                    }
                    for k in kratise
                },
            }
        )
    return ana


def paragogi(
    eisodos: Path,
    exodos: Path,
    kratise: Sequence[str] = KRATISE_PROEPILOGI,
    gltf_transform: str | None = None,
    paragogos: types.ModuleType | None = None,
    apothiki: Path | None = None,
    diergasies: int = 1,
) -> Apotelesma:
    """Τρέχει τον παραγωγό με `DROP` χωρίς τα `kratise` και γράφει την αναφορά `glb_orofon.json` στην έξοδο.

    `apothiki`: αρχείο με έτοιμα απλοποιημένα πλέγματα (GLB-ΑΠΟΘ-01)· αλλάζει μόνο ο χρόνος, ποτέ το αποτέλεσμα.
    `diergasies`: πόσα πλέγματα που λείπουν από την αποθήκη υπολογίζονται μαζί· θέλει `apothiki`."""
    eisodos = Path(eisodos).resolve()
    exodos = Path(exodos).resolve()
    for onoma in EISODOI:
        if not (eisodos / onoma).is_file():
            raise ValueError(f"λείπει το {onoma} στο {eisodos} (το γράφει ο ifc_se_montelo3d.py από το IFC)")
    if exodos == eisodos or eisodos in exodos.parents:
        raise ValueError("η έξοδος πρέπει να είναι άλλος φάκελος, έξω από την είσοδο (η είσοδος δεν αλλάζει ποτέ)")
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in exodos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {exodos}")
    if diergasies < 1 or (diergasies > 1 and apothiki is None):
        raise ValueError("οι διεργασίες είναι τουλάχιστον 1, και πάνω από 1 θέλουν αποθήκη πλεγμάτων")
    if apothiki is not None:
        apothiki = Path(apothiki).resolve()
        if eisodos in apothiki.parents or exodos in apothiki.parents:
            raise ValueError("η αποθήκη πλεγμάτων πρέπει να είναι έξω από την είσοδο και την έξοδο")
        if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in apothiki.parts):
            raise ValueError(f"η αποθήκη δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {apothiki}")
    mod = paragogos if paragogos is not None else fortose_paragogo()
    drop = drop_xoris(mod.SETTINGS["DROP"], kratise)
    sha_prin = {onoma: _sha(eisodos / onoma) for onoma in EISODOI}
    argv = ["montelo_3d_glb.py", str(eisodos), str(exodos)] + (
        ["--gltf-transform", gltf_transform] if gltf_transform else []
    )
    exodos.mkdir(parents=True, exist_ok=True)
    metritis: Metrisi | None = None
    with _rythmiseis(mod, drop, argv), contextlib.redirect_stdout(io.StringIO()):
        if apothiki is None:
            mod.main()
        else:
            paralila = 0
            if diergasies > 1:
                with tempfile.TemporaryDirectory(prefix="glb_orofon_") as prosorinos:
                    sys.argv = ["montelo_3d_glb.py", str(eisodos), prosorinos]
                    paralila = gemise(mod, apothiki, diergasies, mod.main)
                sys.argv = argv
            with me_apothiki(mod, apothiki) as metritis:
                mod.main()
            metritis.nea, metritis.etoima = metritis.nea + paralila, metritis.etoima - paralila
    sha_meta = {onoma: _sha(eisodos / onoma) for onoma in EISODOI}
    if sha_meta != sha_prin:
        raise RuntimeError("άλλαξε η είσοδος κατά την παραγωγή")
    anafora: dict[str, Any] = {
        "v": 1,
        "ergaleio": "pagonis_bim glb-orofon (GLB-ΜΕΝΤ-01, #341)",
        "paragogos": {"arxeio": VENDOR_GLB.name, "ekdosi": getattr(mod, "EKDOSI", None)},
        "eisodos": {onoma: {"sha256": sha} for onoma, sha in sha_prin.items()},
        "kratise": list(kratise),
        "drop": drop,
        "glb": metrisi(exodos, kratise),
    }
    p = exodos / ANAFORA
    p.write_text(json.dumps(anafora, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return Apotelesma(anafora, p, metritis)
