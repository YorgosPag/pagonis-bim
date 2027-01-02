"""Ένα φυλλαράκι ανά κουρτίνα στο GLB (ΡΟΛΟ-ΠΑΡ, ADR-0037).

Η σελίδα σβήνει τα φυλλαράκια των παραμετρικών ρολών και σχεδιάζει τη στοίβα από το `PAGONIS_Rolo` (`rolo_parametriko`
του pagonis-elegxoi). Από το μοντέλο χρειάζεται ένα, για τη θέση. Εδώ μένει ένα, με τα GlobalId όλων στο `gid` του, όπως
κάθε ενωμένο στοιχείο. Το IFC δεν αλλάζει.

Οι όροι είναι οι ίδιοι με της σελίδας. Ρολό που η σελίδα δεν θα σχεδίαζε κρατά όλα τα φυλλαράκια του, με γραμμένο λόγο:
αλλιώς θα φαινόταν με ένα.
"""

from __future__ import annotations

import json
import math
import tempfile
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell.util.element as uel
import numpy as np
from numpy.typing import NDArray

from ..fora.glb import _accessor, _theseis
from ..glb_klasi import emploutismos as _k
from ..glb_orofon import fortose_paragogo

PLITHOS = "fyllarakia"  # πεδίο του feature: πόσα φυλλαράκια του IFC δείχνει
# Ίδιες τιμές με το rolo_parametriko.js: με άλλες, η σελίδα θα απέρριπτε ρολό που εδώ έμεινε με ένα φυλλαράκι.
ANOXI = 0.001
ANOXI_ODIGOU = 0.005
ANOXI_GRAMMIS = 0.01
MEGISTO_PLITHOS = 2000
_MIKI = ("SlatHeight", "SlatThickness", "SlatPitch", "GuideWidth")
_BIN = 0x004E4942

Simeia = NDArray[np.float64]
Prim = tuple[int, NDArray[np.float32], NDArray[np.uint32], NDArray[np.uint16]]


class _Oxi(ValueError):
    """Ο λόγος που το ρολό κρατά όλα τα φυλλαράκια του."""


@dataclass(frozen=True)
class Kourtina:
    """Κόμβος κουρτίνας του IFC: το όνομά του και το ρολό στο οποίο ανήκει."""

    onoma: str
    rolo: str
    onoma_rolou: str


@dataclass
class Apotelesma:
    """`omades`: τα GlobalId κάθε κουρτίνας που έμεινε με ένα φυλλαράκι, πρώτο αυτό που σχεδιάζεται."""

    omades: list[list[str]] = field(default_factory=list)
    olokliro: list[dict[str, Any]] = field(default_factory=list)


def kourtines(model: Any) -> dict[str, Kourtina]:
    """GlobalId → κόμβος, για κάθε IfcShadingDevice που είναι μέρος άλλου IfcShadingDevice."""
    apo: dict[str, Kourtina] = {}
    for e in model.by_type("IfcShadingDevice"):
        x: Any = uel.get_aggregate(e)
        r: Any = None
        while x is not None and x.is_a("IfcShadingDevice"):
            r, x = x, uel.get_aggregate(x)
        if r is not None:
            apo[e.GlobalId] = Kourtina(str(e.Name or ""), r.GlobalId, str(r.Name or ""))
    return apo


def _arth(ft: dict[str, Any]) -> dict[str, Any]:
    a = ft.get("arth")
    return a[0] if isinstance(a, list) and a and isinstance(a[0], dict) else {}


def _einai_fyllaraki(ft: dict[str, Any], koyr: dict[str, Kourtina]) -> bool:
    return (
        isinstance(ft.get("gid"), str)
        and ft.get("goneas") in koyr
        and str(_arth(ft).get("JointType")).upper() == "ROLL"
    )


def _dianysma(v: Any, onoma: str) -> Simeia:
    try:
        a = np.array([float(x) for x in v], dtype=float)
    except (TypeError, ValueError):
        a = np.zeros(0)
    if a.shape != (3,) or not np.isfinite(a).all() or np.linalg.norm(a) < 1e-6:
        raise _Oxi(f"{onoma}: λείπει ή δεν είναι διάνυσμα")
    return a


def _ektasi(a: Simeia) -> tuple[float, float]:
    return float(a.min()), float(a.max())


def _axones(rolo: Any, arth: dict[str, Any]) -> tuple[Simeia, Simeia, Simeia]:
    """(πάνω, βάθος, πλάτος) του ρολού, αφού ελεγχθούν οι διαστάσεις του τύπου."""
    if not isinstance(rolo, dict):
        raise _Oxi("χωρίς PAGONIS_Rolo στον τύπο")
    for n in _MIKI:
        v = rolo.get(n)
        if not isinstance(v, int | float) or not math.isfinite(v) or v <= 0:
            raise _Oxi(f"{n}: λείπει ή δεν είναι θετικός αριθμός")
    d = np.array(rolo.get("SlatProfile") or [], dtype=float)
    if d.ndim != 2 or d.shape[0] < 3 or d.shape[1] != 2:
        raise _Oxi("SlatProfile: δεν είναι κλειστή διατομή")
    if (abs(np.ptp(d, axis=0) - (rolo["SlatThickness"], rolo["SlatHeight"])) > ANOXI).any():
        raise _Oxi("SlatProfile: άλλες διαστάσεις από SlatThickness × SlatHeight")
    pano = _dianysma(arth.get("AxisDirection"), "AxisDirection")
    pano /= np.linalg.norm(pano)
    vathos = _dianysma(rolo.get("DepthDirection"), "DepthDirection")
    vathos /= np.linalg.norm(vathos)
    if abs(vathos @ pano) > ANOXI_GRAMMIS:
        raise _Oxi("DepthDirection: δεν είναι κάθετο στη φορά τυλίγματος")
    vathos -= pano * (vathos @ pano)
    vathos /= np.linalg.norm(vathos)
    return pano, vathos, np.cross(vathos, pano)


def _idia_arthrosi(a: dict[str, Any], b: dict[str, Any], pano: Simeia) -> bool:
    def grammi(x: dict[str, Any]) -> float:
        return float(_dianysma(x.get("AxisLocation"), "AxisLocation") @ pano)

    if abs(grammi(a) - grammi(b)) >= ANOXI:
        return False
    xoris = [{k: v for k, v in x.items() if k != "AxisLocation"} for x in (a, b)]
    return xoris[0] == xoris[1]


def _omades(
    fts: list[dict[str, Any]], fylla: list[int], ypoloipa: list[int], simeia: dict[int, Simeia]
) -> list[tuple[int, list[int]]]:
    """Οι κουρτίνες ενός ρολού: (το φυλλαράκι που μένει, όλα). `_Oxi` αν η σελίδα δεν θα τις σχεδίαζε."""
    arth, rolo = _arth(fts[fylla[0]]), fts[fylla[0]].get("rolo")
    pano, vathos, platos = _axones(rolo, arth)
    assert isinstance(rolo, dict)
    if any(fts[i].get("rolo") != rolo for i in fylla):
        raise _Oxi("φυλλαράκια με διαφορετικές διαστάσεις τύπου")
    if not all(_idia_arthrosi(arth, _arth(fts[i]), pano) for i in fylla):
        raise _Oxi("φυλλαράκια με διαφορετική άρθρωση")
    diadromi = arth.get("UpperLimit")
    if not isinstance(diadromi, int | float) or not 0 < diadromi / rolo["SlatPitch"] <= MEGISTO_PLITHOS:
        raise _Oxi("η διαδρομή του ρολού δεν δίνει πλήθος φυλλαρακιών")
    if any(i not in simeia for i in fylla):
        raise _Oxi("φυλλαράκι χωρίς σχήμα στο GLB")
    grammi = float(_dianysma(arth.get("AxisLocation"), "AxisLocation") @ pano)
    # οδηγός = μέρος που κατεβαίνει κάτω από τη γραμμή τυλίγματος· το κουτί είναι ολόκληρο από πάνω
    odigoi = [
        _ektasi(simeia[i] @ platos)
        for i in ypoloipa
        if i in simeia and _ektasi(simeia[i] @ pano)[0] < grammi - ANOXI_GRAMMIS
    ]
    ana: dict[tuple[str, int, int], list[int]] = defaultdict(list)
    for i in fylla:
        a, b = _ektasi(simeia[i] @ platos)
        meso = (a + b) / 2
        prin = [n for n, o in enumerate(odigoi) if sum(o) / 2 < meso]
        meta = [n for n, o in enumerate(odigoi) if sum(o) / 2 >= meso]
        if not prin or not meta:
            raise _Oxi("χωρίς χωριστό οδηγό και στις δύο πλευρές")
        n0, n1 = max(prin, key=lambda n: sum(odigoi[n])), min(meta, key=lambda n: sum(odigoi[n]))
        ar, de = odigoi[n0], odigoi[n1]
        if a < ar[0] - ANOXI_ODIGOU or b > de[1] + ANOXI_ODIGOU or ar[1] > meso or de[0] < meso:
            raise _Oxi("φυλλαράκι που περνά πάνω από οδηγό")
        apo = max(ar[0] + rolo["GuideWidth"], *(odigoi[n][1] for n in prin))
        eos = min(de[1] - rolo["GuideWidth"], *(odigoi[n][0] for n in meta))
        if eos - apo < ANOXI:
            raise _Oxi("GuideWidth: δεν αφήνει πλάτος για φυλλαράκια")
        ana[str(fts[i]["goneas"]), n0, n1].append(i)
    apo_ola = []
    for ida in ana.values():
        # η σελίδα βάζει τη στοίβα στο μέσο του βάθους όλων: μένει ένα που έχει το ίδιο μέσο
        vathi = {i: _ektasi(simeia[i] @ vathos) for i in ida}
        kentro = (min(v[0] for v in vathi.values()) + max(v[1] for v in vathi.values())) / 2
        apostasi = {i: abs(sum(v) / 2 - kentro) for i, v in vathi.items()}
        kala = [i for i in ida if apostasi[i] < ANOXI / 10]
        if not kala:
            raise _Oxi("φυλλαράκια σε διαφορετικό βάθος")
        apo_ola.append((kala[len(kala) // 2], ida))
    return apo_ola


def _diavase_prims(js: dict[str, Any], bn: bytes) -> list[Prim]:
    apo: list[Prim] = []
    for p in js["meshes"][0]["primitives"]:
        a = p["attributes"]
        thesi = _theseis(js, bn, 0, a["POSITION"]).astype(np.float32)
        deiktes = _accessor(js, bn, p["indices"]).astype(np.uint32).reshape(-1, 3)
        apo.append((p["material"], thesi, deiktes, _accessor(js, bn, a["_FEATURE_ID_0"]).astype(np.uint16)))
    return apo


def _simeia(prims: list[Prim], ida: set[int]) -> dict[int, Simeia]:
    ana: dict[int, list[Simeia]] = defaultdict(list)
    for _, thesi, _, fid in prims:
        for i in ida & set(np.unique(fid).tolist()):
            ana[i].append(thesi[fid == i].astype(np.float64))
    return {i: np.concatenate(v) for i, v in ana.items()}


def _xoris(prims: list[Prim], fevgoun: set[int], plithos: int) -> list[Prim]:
    """Τα πλέγματα χωρίς τα στοιχεία `fevgoun`· τα υπόλοιπα παίρνουν τη νέα τους θέση στη λίστα των features."""
    menei = np.array([i not in fevgoun for i in range(plithos)])
    neo_id = np.cumsum(menei) - 1
    apo: list[Prim] = []
    for yliko, thesi, deiktes, fid in prims:
        m = menei[fid]
        if not m.any():
            continue
        neo = np.cumsum(m) - 1
        tri = deiktes[m[deiktes[:, 0]]]
        apo.append((yliko, thesi[m], neo[tri].astype(np.uint32), neo_id[fid[m]].astype(np.uint16)))
    return apo


def _grapse(js: dict[str, Any], prims: list[Prim], sympiesi: bool) -> tuple[dict[str, Any], bytes]:
    """Η νέα γεωμετρία με τον κωδικοποιητή του ίδιου του παραγωγού· ό,τι άλλο έχει το GLB μένει."""
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "x.glb"
        fortose_paragogo().write_glb(str(p), "", prims, [], [], {}, sympiesi=sympiesi)
        neo, chunks = _k.diavase_glb(p.read_bytes())
    mesh = {**js["meshes"][0], "primitives": neo["meshes"][0]["primitives"]}
    apo = {**js, "meshes": [mesh], **{k: neo[k] for k in ("buffers", "bufferViews", "accessors")}}
    # Οι νέες θέσεις είναι σε μέτρα: η κλίμακα της κβάντισης στον κόμβο θα εφαρμοζόταν δεύτερη φορά.
    if "KHR_mesh_quantization" in js.get("extensionsUsed", []):
        apo["nodes"] = [{k: v for k, v in n.items() if k not in ("translation", "scale")} for n in js["nodes"]]
        for kleidi in ("extensionsUsed", "extensionsRequired"):
            apo[kleidi] = [e for e in js.get(kleidi, []) if e != "KHR_mesh_quantization"]
    return apo, chunks[1][1]


def symptyxe(
    js: dict[str, Any], chunks: list[tuple[int, bytes]], koyr: dict[str, Kourtina]
) -> tuple[dict[str, Any], list[tuple[int, bytes]], Apotelesma]:
    """Κρατά ένα φυλλαράκι ανά κουρτίνα, όπου η σελίδα σχεδιάζει μόνη της τα υπόλοιπα. Χωρίς τέτοια κουρτίνα το GLB
    γυρίζει όπως ήρθε."""
    ap = Apotelesma()
    fts = _k._features(js)
    fylla: dict[str, list[int]] = defaultdict(list)
    for i, ft in enumerate(fts):
        if _einai_fyllaraki(ft, koyr):
            fylla[koyr[ft["goneas"]].rolo].append(i)
    fylla = {r: v for r, v in fylla.items() if len(v) > 1}
    if not fylla:
        return js, chunks, ap
    if len(js["meshes"]) != 1 or len(chunks) != 2 or chunks[1][0] != _BIN:
        raise ValueError("GLB με άλλη μορφή από του παραγωγού: δεν ενώνονται φυλλαράκια")
    prims = _diavase_prims(js, chunks[1][1])
    ypoloipa: dict[str, list[int]] = defaultdict(list)
    ola = {i for v in fylla.values() for i in v}
    for i, ft in enumerate(fts):
        g = ft.get("goneas")
        r = koyr[g].rolo if g in koyr else g
        if isinstance(r, str) and r in fylla and i not in ola:
            ypoloipa[r].append(i)
    simeia = _simeia(prims, ola | {i for v in ypoloipa.values() for i in v})
    fevgoun: set[int] = set()
    prin = sorted(g for ft in fts for g in _gids(ft))
    for r, ida in fylla.items():
        try:
            omades = _omades(fts, ida, ypoloipa[r], simeia)
        except _Oxi as e:
            onoma = koyr[fts[ida[0]]["goneas"]].onoma_rolou
            ap.olokliro.append({"gid": r, "onoma": onoma, PLITHOS: len(ida), "logos": str(e)})
            continue
        for menei, meli in omades:
            if len(meli) == 1:
                continue
            fevgoun |= {*meli} - {menei}
            ft, onoma = fts[menei], koyr[fts[menei]["goneas"]].onoma
            koutia = np.array([fts[i]["bb"] for i in meli], dtype=float)
            ft["gid"] = [ft["gid"], *(fts[i]["gid"] for i in meli if i != menei)]
            ft[PLITHOS] = len(meli)
            ft["bb"] = [*koutia[:, :3].min(0).tolist(), *koutia[:, 3:].max(0).tolist()]
            if onoma:
                ft["n"], ft["p"] = onoma, "/".join([*str(ft.get("p") or "").split("/")[:-1], onoma])
            ap.omades.append(ft["gid"])
    if not fevgoun:
        return js, chunks, ap
    menoun = [ft for i, ft in enumerate(fts) if i not in fevgoun]
    if sorted(g for ft in menoun for g in _gids(ft)) != prin:
        raise ValueError("χάθηκαν GlobalId στην ένωση των φυλλαρακιών")
    sympiesi = "EXT_meshopt_compression" in js.get("extensionsUsed", [])
    neo, bn = _grapse(js, _xoris(prims, fevgoun, len(fts)), sympiesi)
    mesh = neo["meshes"][0]
    neo["meshes"] = [{**mesh, "extras": {**mesh["extras"], "features": menoun}}]
    return neo, [chunks[0], (_BIN, bn)], ap


def metra(js: dict[str, Any]) -> dict[str, int]:
    """Πλήθη ενός ορόφου, όπως τα γράφει ο παραγωγός στο index."""
    deiktes = [js["accessors"][p["indices"]]["count"] for m in js["meshes"] for p in m["primitives"]]
    return {"stoixeia": len(_k._features(js)), "trigwna": sum(deiktes) // 3}


def _gids(ft: dict[str, Any]) -> list[str]:
    g = ft.get("gid")
    return [x for x in (g if isinstance(g, list) else [g]) if isinstance(x, str) and x]


def sygkentrotika(apotelesmata: list[Apotelesma]) -> dict[str, Any]:
    """Για την αναφορά: πόσα φυλλαράκια δείχνουν πόσες κουρτίνες, και ποια ρολά έμειναν με όλα, με τον λόγο."""
    omades = [o for a in apotelesmata for o in a.omades]
    return {
        "kourtines": len(omades),
        "fyllarakia": sum(map(len, omades)),
        "olokliro": [json.loads(json.dumps(x)) for a in apotelesmata for x in a.olokliro],
    }
