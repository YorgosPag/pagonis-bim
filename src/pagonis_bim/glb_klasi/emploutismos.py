"""ΚΛΑΣΗ-01 (#130): προσθήκη `ifc`, `typos`, `goneas` στα features των GLB της σελίδας, από το IFC (Κ-099).

Για κάθε feature με `gid`:
- `ifc`    = `Κλάση.PredefinedType` του στοιχείου, όπως τη γράφει ο παραγωγός των GLB
  (`vendor/claude_bim/ifc_se_montelo3d.py`): `IfcWall.STANDARD`, `IfcSlab.NOTDEFINED`, `IfcSpace.INTERNAL`· σκέτη
  κλάση (`IfcBuildingElementProxy`) μόνο όταν το PredefinedType λείπει ή είναι κενό·
- `typos`  = όνομα του IfcTypeObject (IfcRelDefinesByType), αλλιώς `ObjectType`, αλλιώς "" ·
- `goneas` = GlobalId του γονέα στο IfcRelAggregates (όλο ↔ μέρος), μόνο αν ο γονέας δεν είναι χωρικό στοιχείο
  (όροφος, κτίριο, …)· αλλιώς null.
Όταν το `gid` είναι λίστα (ένας όγκος από πολλά στοιχεία), και τα τρία είναι λίστες με την ίδια σειρά.
GlobalId που δεν υπάρχει στο IFC → καταγραφή στην αναφορά. Τα τρία πεδία μένουν όπως ήταν αν το feature είχε ήδη `ifc`
από τον παραγωγό του (πακέτα από άλλο IFC, #579)· αλλιώς null.

Συνοδά IFC (GLB-ΚΛΑΣΗ-03, #581): εκτός από το κύριο IFC δίνονται και άλλα (δίκτυα, εκσκαφές). Κάθε στοιχείο παίρνει τα
πεδία από το αρχείο που το έχει· διπλό GlobalId στοιχείου ανάμεσα σε αρχεία σταματά την εντολή (`synoda`).

Γονείς χωρίς γεωμετρία (ΚΟΥΦ-GLB-01): τα «σύνολα» του `c4d_se_ifc.py` (IfcWindow / IfcDoor / IfcStair που μαζεύουν
μέρη, χωρίς δικό τους Body) δεν βγαίνουν ως feature. Για κάθε γονέα που έχει μέρη σε κάποιο GLB, το index
(`montelo_3d_index.json` / `.js`, κλειδί `goneis`) και η αναφορά γράφουν `{gid, ifc, onoma, tag, operationType,
goneas, meri, glb}`: ο γονέας ως μονάδα, χωρίς γεωμετρία. `goneas` = ο δικός του γονέας στο IfcRelAggregates (μη
χωρικός, όπως στα features), αλλιώς null (#439): έτσι η σελίδα βλέπει όλη την αλυσίδα, π.χ. φυλλαράκι → κόμβος
κουρτίνας → ρολό. `operationType` = `OperationType` (IfcDoor) / `PartitioningType`
(IfcWindow) του γονέα ή του τύπου του, όπως είναι στο IFC, αλλιώς null· ίδιο όνομα με το `glb-arthroseis`
(ΚΙΝ-01-Α), που το γράφει μόνο στα features. Η ρίζα του GLB δεν αλλάζει.

Κούφωμα ↔ οπή (ΚΟΥΦ-ΟΠΗ-01, #357): για κάθε κούφωμα (IfcDoor / IfcWindow «σύνολο», βλ. `koufomata.opes`) που
υπάρχει σε κάποιο GLB, ως feature ή ως γονέας, το index και η αναφορά γράφουν `koufomata`: `{gid, opi, foreas}`·
`opi` = GlobalId της IfcOpeningElement (IfcRelFillsElement), `foreas` = GlobalId του τοίχου / πλάκας
(IfcRelVoidsElement)· null όπου λείπει.

Αλλάζει **μόνο** το JSON chunk κάθε GLB· τα υπόλοιπα chunks (BIN, γεωμετρία) μένουν ίδια byte προς byte.
Ξαναγράφονται το περιτύλιγμα `.js` και τα `bytes` / `sha256` του `montelo_3d_index.json` / `.js`.
Το IFC εμπλουτισμού γράφεται στο `pigi_ifc` του index, ποτέ στο `pigi.sha256` (πηγή γεωμετρίας, βλ. `proelefsi`).
Τα υπόλοιπα αρχεία του φακέλου αντιγράφονται όπως είναι. Η είσοδος δεν αλλάζει ποτέ. Ντετερμινιστικό.
Βάση: ISO/IEC 12113:2022 (glTF 2.0, δομή GLB) · ISO 16739-1:2024 (IFC 4.3: IfcRelDefinesByType, IfcRelAggregates).
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import struct
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell.util.element

from ..koufomata.opes import einai_koufoma, syndesi
from .proelefsi import Proelefsi, ypologise
from .synoda import Montela, anoikse, xoriko

ANAFORA = "glb_klasi.json"
INDEX_JSON = "montelo_3d_index.json"
INDEX_JS = "montelo_3d_index.js"
PEDIA = ("ifc", "typos", "goneas")
_APAGOREYMENOS_FAKELOS = "public"
_MAGIC = 0x46546C67
_JSON = 0x4E4F534A
_GLB = re.compile(r"^montelo_3d_(?P<fk>[A-Za-z0-9_-]+)\.glb$")

Pliroforia = tuple[str, str, str | None]
_KOUFOMATA = {"IfcDoor": "OperationType", "IfcWindow": "PartitioningType"}


@dataclass(frozen=True)
class Apotelesma:
    """Τι γράφτηκε: η αναφορά (dict) και τα αρχεία εξόδου με τη σειρά που γράφτηκαν."""

    anafora: dict[str, Any]
    arxeia: list[Path]


def diavase_glb(data: bytes) -> tuple[dict[str, Any], list[tuple[int, bytes]]]:
    """GLB → (JSON, όλα τα chunks με τη σειρά τους). Σφάλμα σε κάτι που δεν είναι GLB 2.0."""
    if len(data) < 12:
        raise ValueError("δεν είναι GLB: λιγότερα από 12 bytes")
    magic, ekdosi, synolo = struct.unpack_from("<III", data, 0)
    if magic != _MAGIC or ekdosi != 2 or synolo != len(data):
        raise ValueError("δεν είναι GLB 2.0 (magic / έκδοση / μήκος)")
    chunks: list[tuple[int, bytes]] = []
    off = 12
    while off < len(data):
        if off + 8 > len(data):
            raise ValueError("κομμένο chunk")
        mikos, eidos = struct.unpack_from("<II", data, off)
        if off + 8 + mikos > len(data):
            raise ValueError("κομμένο chunk")
        chunks.append((eidos, data[off + 8 : off + 8 + mikos]))
        off += 8 + mikos
    if not chunks or chunks[0][0] != _JSON:
        raise ValueError("το πρώτο chunk του GLB δεν είναι JSON")
    js = json.loads(chunks[0][1].decode("utf-8"))
    if not isinstance(js, dict):
        raise ValueError("το JSON του GLB δεν είναι αντικείμενο")
    return js, chunks


def grapse_glb(js: dict[str, Any], chunks: list[tuple[int, bytes]]) -> bytes:
    """Νέο GLB: το JSON (συμπαγές, γέμισμα με κενά ως το 4) στη θέση του πρώτου chunk, τα άλλα όπως είναι."""
    b = json.dumps(js, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    b += b" " * ((-len(b)) % 4)
    meri = [struct.pack("<II", len(b), _JSON), b]
    for eidos, dedomena in chunks[1:]:
        meri += [struct.pack("<II", len(dedomena), eidos), dedomena]
    soma = b"".join(meri)
    return struct.pack("<III", _MAGIC, 2, 12 + len(soma)) + soma


def _goneas(e: Any) -> str | None:
    """GlobalId του γονέα στο IfcRelAggregates, αν δεν είναι χωρικό στοιχείο· αλλιώς None."""
    g = ifcopenshell.util.element.get_aggregate(e)
    return g.GlobalId if g is not None and not xoriko(g) else None


def pliroforia(model: Any) -> dict[str, Pliroforia]:
    """GlobalId → (κλάση, τύπος, GlobalId γονέα ή None) για κάθε IfcProduct του μοντέλου."""
    apo: dict[str, Pliroforia] = {}
    for e in model.by_type("IfcProduct"):
        t = ifcopenshell.util.element.get_type(e)
        typos = (t.Name if t is not None else None) or getattr(e, "ObjectType", None) or ""
        goneas = _goneas(e)
        # ακριβώς όπως ο παραγωγός (vendor/claude_bim/ifc_se_montelo3d.py): και το NOTDEFINED γράφεται
        pre = getattr(e, "PredefinedType", None)
        klasi = e.is_a() + ("." + pre if pre else "")
        apo[e.GlobalId] = (klasi, str(typos), goneas)
    return apo


def leitourgia(e: Any) -> str | None:
    """OperationType (IfcDoor) / PartitioningType (IfcWindow) του στοιχείου, αλλιώς του τύπου του· None αν λείπει
    (ίδια ανάγνωση με το `koufomata/apografi.py`)."""
    pedio = next((v for k, v in _KOUFOMATA.items() if e.is_a(k)), None)
    if pedio is None:
        return None
    timi = getattr(e, pedio, None)
    if not timi:
        t = ifcopenshell.util.element.get_type(e)
        timi = getattr(t, pedio, None) if t is not None else None
    return str(timi) if timi else None


def _goneas_eggrafi(e: Any) -> dict[str, Any]:
    pre = getattr(e, "PredefinedType", None)
    return {
        "gid": e.GlobalId,
        "ifc": e.is_a() + ("." + pre if pre else ""),
        "onoma": getattr(e, "Name", None),
        "tag": getattr(e, "Tag", None),
        "operationType": leitourgia(e),
        "goneas": _goneas(e),
        "meri": [],
        "glb": [],
    }


def _palia(ft: dict[str, Any], n: int | None) -> list[Any]:
    """Οι τιμές (ifc, typos, goneas) που έχει ήδη το feature, ανά GlobalId· None όπου λείπει το `ifc`.
    `n` = μήκος της λίστας `gid`, ή None όταν το `gid` είναι ένα."""
    stiles = [ft.get(k) for k in PEDIA]
    if n is None:
        grammes = [tuple(stiles)]
    else:
        listes = [x if isinstance(x, list) and len(x) == n else [None] * n for x in stiles]
        grammes = list(zip(*listes, strict=True))
    return [g if isinstance(g[0], str) and g[0] else None for g in grammes]


def _emploutise_feature(ft: dict[str, Any], apo: dict[str, Pliroforia], agnosta: set[str], kena: set[str]) -> bool:
    """Γράφει ifc / typos / goneas στο feature. False αν δεν έχει gid.

    `agnosta`: GlobalId που δεν υπάρχουν στα IFC· `kena`: όσα από αυτά έμειναν και χωρίς τιμή."""
    gid = ft.get("gid")
    if not (isinstance(gid, str | list) and gid):
        return False
    lista = gid if isinstance(gid, list) else [gid]
    times: list[Any] = []
    for g, palio in zip(lista, _palia(ft, len(gid) if isinstance(gid, list) else None), strict=True):
        p: Any = apo.get(g) if isinstance(g, str) else None
        if p is None:
            agnosta.add(str(g))
            p = palio
        if p is None:
            kena.add(str(g))
        times.append(p or (None, None, None))
    for i, pedio in enumerate(PEDIA):
        ft[pedio] = [t[i] for t in times] if isinstance(gid, list) else times[0][i]
    return True


def _features(js: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        ft
        for m in js.get("meshes", [])
        for ft in ((m.get("extras") or {}).get("features") or [])
        if isinstance(ft, dict)
    ]


# Στρώσεις IfcSpace με δικό τους κλειδί στο index και δική τους κλήση στο .js (όπως ο παραγωγός,
# `montelo_3d_glb.py` 1.4: `ELEGXOI3D.<κλειδί>(sha,b64)`)· όλα τα άλλα GLB είναι όροφοι.
STROSEIS_XORON: tuple[str, ...] = ("xoroi", "domatia")


def _perityligma(fk: str, sha: str, data: bytes) -> str:
    b64 = base64.b64encode(data).decode("ascii")
    kefali = f"/* montelo_3d_{fk}: GLB (glTF 2.0) base64 - internal only, never on a public page */\n"
    if fk in STROSEIS_XORON:
        return kefali + f'ELEGXOI3D.{fk}({json.dumps(sha)},"{b64}");\n'
    return kefali + f'ELEGXOI3D.orofos({json.dumps(fk)},{json.dumps(sha)},"{b64}");\n'


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def emploutise(
    eisodos: Path, ifc: Path, exodos: Path, *, ifc_geometrias: Path | None = None, synoda: Sequence[Path] = ()
) -> Apotelesma:
    """Διαβάζει τα `montelo_3d_*.glb` του φακέλου `eisodos`, τα εμπλουτίζει από το `ifc`, γράφει στο `exodos`.

    `synoda`: τα IFC από τα οποία βγήκαν τα υπόλοιπα πακέτα του φακέλου (#581).
    `ifc_geometrias`: ρητή δήλωση του IFC από το οποίο βγήκε η γεωμετρία, όταν δεν το δηλώνει το index."""
    eisodos = Path(eisodos).resolve()
    exodos = Path(exodos).resolve()
    if not eisodos.is_dir():
        raise ValueError(f"δεν υπάρχει ο φάκελος GLB: {eisodos}")
    if exodos == eisodos or eisodos in exodos.parents:
        raise ValueError("η έξοδος πρέπει να είναι άλλος φάκελος, έξω από την είσοδο (η είσοδος δεν αλλάζει ποτέ)")
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in exodos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {exodos}")
    glb = sorted(p for p in eisodos.iterdir() if p.is_file() and _GLB.match(p.name))
    if not glb:
        raise ValueError(f"κανένα montelo_3d_*.glb στο {eisodos}")
    montela = anoikse(Path(ifc), synoda)
    sha_dilomeno = _sha(Path(ifc_geometrias).read_bytes()) if ifc_geometrias is not None else None
    proelefsi = ypologise(diavase_index(eisodos) or {}, Path(ifc).name, montela.kyrio.sha256, sha_dilomeno)
    if montela.synoda:
        proelefsi.pigi_ifc["synoda"] = montela.synoda
    apo: dict[str, Pliroforia] = {}
    for a in reversed(montela.arxeia):  # στην κοινή χωρική δομή ισχύει το πρώτο αρχείο
        apo.update(pliroforia(a.model))
    goneis: dict[str, dict[str, Any]] = {}
    orata: set[str] = set()  # GlobalId που υπάρχουν στα GLB, ως feature ή ως γονέας

    exodos.mkdir(parents=True, exist_ok=True)
    grammena: list[Path] = []
    nea: dict[str, tuple[int, str]] = {}  # όνομα GLB → (bytes, sha256)
    ana_glb: list[dict[str, Any]] = []
    for p in glb:
        fk = _GLB.match(p.name)["fk"]  # type: ignore[index]
        palio = p.read_bytes()
        js, chunks = diavase_glb(palio)
        agnosta: set[str] = set()
        kena: set[str] = set()
        fts = _features(js)
        me_gid = sum(_emploutise_feature(ft, apo, agnosta, kena) for ft in fts)
        _mazepse_goneis(fts, montela, p.name, goneis)
        orata |= _gid_features(fts)
        neo = grapse_glb(js, chunks)
        sha = _sha(neo)
        (exodos / p.name).write_bytes(neo)
        js_arxeio = exodos / f"montelo_3d_{fk}.js"
        js_arxeio.write_text(_perityligma(fk, sha, neo), encoding="ascii", newline="\n")
        grammena += [exodos / p.name, js_arxeio]
        nea[p.name] = (len(neo), sha)
        ana_glb.append(
            {
                "arxeio": p.name,
                "features": len(fts),
                "me_gid": me_gid,
                "xoris_gid": len(fts) - me_gid,
                "agnosta_gid": sorted(agnosta),
                "agnosta_kena": sorted(kena),
                "klaseis": _metrisi(fts),
                "sha256_prin": _sha(palio),
                "sha256_meta": sha,
                "bytes_prin": len(palio),
                "bytes_meta": len(neo),
                "alla_chunks_idia": diavase_glb(neo)[1][1:] == chunks[1:],
            }
        )

    lista_goneon = [goneis[k] for k in sorted(goneis)]
    koufomata = _koufomata(montela, orata)
    grammena += _index(eisodos, exodos, nea, proelefsi, lista_goneon, koufomata)
    paraleifthikan = {p.name for p in glb} | {f"montelo_3d_{_GLB.match(p.name)['fk']}.js" for p in glb}  # type: ignore[index]
    paraleifthikan |= {INDEX_JSON, INDEX_JS, ANAFORA}
    for p in sorted(eisodos.iterdir()):
        if p.is_file() and p.name not in paraleifthikan and not p.name.startswith("_raw_"):
            shutil.copyfile(p, exodos / p.name)
            grammena.append(exodos / p.name)

    agnosta_synolo, kena_synolo = (len({x for g in ana_glb for x in g[k]}) for k in ("agnosta_gid", "agnosta_kena"))
    anafora: dict[str, Any] = {
        "v": 1,
        "ergaleio": "pagonis_bim glb-klasi (ΚΛΑΣΗ-01, #130)",
        "pigi_ifc": montela.kyrio.proelefsi,
        **({"synoda": montela.synoda} if montela.synoda else {}),
        **proelefsi.anafora(Path(ifc).name, agnosta_synolo),
        "pedia": list(PEDIA),
        "glb": ana_glb,
        "synolo": {
            "glb": len(ana_glb),
            "features": sum(g["features"] for g in ana_glb),
            "me_gid": sum(g["me_gid"] for g in ana_glb),
            "agnosta_gid": agnosta_synolo,
            "agnosta_kena": kena_synolo,
            "alla_chunks_idia": all(g["alla_chunks_idia"] for g in ana_glb),
            "goneis": len(lista_goneon),
            "koufomata": len(koufomata),
            "koufomata_xoris_opi": sum(k["opi"] is None for k in koufomata),
        },
        "goneis": lista_goneon,
        "koufomata": koufomata,
    }
    p_ana = exodos / ANAFORA
    p_ana.write_text(json.dumps(anafora, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    grammena.append(p_ana)
    return Apotelesma(anafora, grammena)


def _mazepse_goneis(fts: list[dict[str, Any]], montela: Montela, glb: str, goneis: dict[str, dict[str, Any]]) -> None:
    """Γονείς (μη χωρικοί) των features του GLB, με τα μέρη τους που βρίσκονται σε GLB, σε σταθερή σειρά."""
    for ft in fts:
        gid, gon = ft.get("gid"), ft.get("goneas")
        zeygi = zip(gid, gon, strict=False) if isinstance(gid, list) and isinstance(gon, list) else [(gid, gon)]
        for meros, goneas in zeygi:
            if not isinstance(goneas, str) or not isinstance(meros, str):
                continue
            if goneas not in goneis:
                e = montela.by_guid(goneas)
                if e is None:  # γονέας που κράτησε το feature από IFC που δεν δόθηκε (#579)
                    continue
                goneis[goneas] = _goneas_eggrafi(e)
            g = goneis[goneas]
            if meros not in g["meri"]:
                g["meri"] = sorted([*g["meri"], meros])
            if glb not in g["glb"]:
                g["glb"] = sorted([*g["glb"], glb])


def _gid_features(fts: list[dict[str, Any]]) -> set[str]:
    """Όλα τα GlobalId των features (`gid`) και των γονέων τους (`goneas`), λίστες ή μονά."""
    ola: set[str] = set()
    for ft in fts:
        for k in ("gid", "goneas"):
            x = ft.get(k)
            ola |= {y for y in (x if isinstance(x, list) else [x]) if isinstance(y, str)}
    return ola


def _koufomata(montela: Montela, orata: set[str]) -> list[dict[str, Any]]:
    """Κουφώματα που υπάρχουν στα GLB με την οπή και τον φορέα τους (ΚΟΥΦ-ΟΠΗ-01), κατά GlobalId."""
    lista = []
    for gid in sorted(orata):
        e = montela.by_guid(gid)
        if e is not None and einai_koufoma(e):
            opi, foreas = syndesi(e)
            lista.append({"gid": gid, "opi": opi, "foreas": foreas})
    return lista


def _metrisi(fts: list[dict[str, Any]]) -> dict[str, int]:
    m: dict[str, int] = {}
    for ft in fts:
        k = ft.get("ifc")
        for x in k if isinstance(k, list) else [k]:
            if isinstance(x, str):
                m[x] = m.get(x, 0) + 1
    return dict(sorted(m.items()))


def diavase_index(fakelos: Path) -> dict[str, Any] | None:
    """Το `montelo_3d_index.json` του φακέλου· None αν λείπει."""
    p = fakelos / INDEX_JSON
    if not p.is_file():
        return None
    index = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(index, dict):
        raise ValueError(f"το {INDEX_JSON} δεν είναι αντικείμενο JSON")
    return index


def _index(
    eisodos: Path,
    exodos: Path,
    nea: dict[str, tuple[int, str]],
    proelefsi: Proelefsi,
    goneis: list[dict[str, Any]],
    koufomata: list[dict[str, Any]],
    *,
    pedia: list[str] | None = None,
    metra: dict[str, dict[str, int]] | None = None,
) -> list[Path]:
    """Νέα bytes / sha256 στο index (όροφοι, χώροι, δωμάτια), πηγή γεωμετρίας και IFC εμπλουτισμού (`proelefsi`),
    οι γονείς χωρίς γεωμετρία στο `goneis` (ΚΟΥΦ-GLB-01, #355) και κούφωμα ↔ οπή ↔ φορέας στο `koufomata` (#357)·
    με `pedia`, και τα πεδία των features στο `pedia` (#413)· με `metra`, νέα πλήθη ανά GLB."""
    index = diavase_index(eisodos)
    if index is None:
        return []
    index["pigi"], index["pigi_ifc"] = proelefsi.pigi, proelefsi.pigi_ifc
    for o in index.get("orofoi", []):
        onoma = f"montelo_3d_{o.get('id')}.glb"
        if onoma in nea:
            o["bytes"], o["sha256"] = nea[onoma]
            o.update((metra or {}).get(onoma, {}))
    for kleidi in STROSEIS_XORON:
        x = index.get(kleidi)
        if isinstance(x, dict) and x.get("arxeio") in nea:
            x["bytes"], x["sha256"] = nea[x["arxeio"]]
    index["goneis"] = goneis
    index["koufomata"] = koufomata
    if pedia is not None:  # πεδία των features (glb-arthroseis): ο viewer ξεχωρίζει νέο από παλιό GLB (#413)
        index["pedia"] = sorted({*(index.get("pedia") or []), *pedia})
    pj, ps = exodos / INDEX_JSON, exodos / INDEX_JS
    pj.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    ps.write_text("ELEGXOI3D.index(" + json.dumps(index, ensure_ascii=False) + ");\n", encoding="utf-8", newline="\n")
    return [pj, ps]
