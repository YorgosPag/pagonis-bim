"""ΦΟΡΑ-01 στο GLB (μόνο έλεγχος): φορά τριγώνων ανά στοιχείο (``_FEATURE_ID_0``) στο 3D της σελίδας.

Το GLB βγαίνει από το IFC (``montelo_3d_glb``)· η διόρθωση γίνεται στο IFC (:mod:`pagonis_bim.fora.ifc`) και το GLB
ξαναβγαίνει. Εδώ μόνο διαβάζεται, για να φανεί ότι το πρόβλημα έφυγε και από ό,τι βλέπει ο χρήστης.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import struct
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from .ifc import KOLLIMA_M, PROSARMOGEAS, Apotelesma
from .plegma import prosanatolismos

_MAGIC, _JSON, _BIN = 0x46546C67, 0x4E4F534A, 0x004E4942
_TYPOS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_PLITHOS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def _diavase(data: bytes) -> tuple[dict[str, Any], bytes]:
    if len(data) < 12:
        raise ValueError("δεν είναι GLB (πολύ μικρό)")
    magic, _ekdosi, mikos = struct.unpack_from("<III", data, 0)
    if magic != _MAGIC:
        raise ValueError("δεν είναι GLB (λάθος υπογραφή)")
    thesi, js, bn = 12, None, b""
    while thesi + 8 <= min(mikos, len(data)):
        m, typos = struct.unpack_from("<II", data, thesi)
        kommati = data[thesi + 8 : thesi + 8 + m]
        if typos == _JSON:
            js = json.loads(kommati.decode("utf-8"))
        elif typos == _BIN and not bn:
            bn = kommati
        thesi += 8 + m
    if js is None:
        raise ValueError("δεν είναι GLB (λείπει το JSON)")
    return js, bn


def _meshopt(ext: dict[str, Any], bn: bytes) -> bytes:
    """bufferView με ``EXT_meshopt_compression`` (Khronos)· το συμπιεσμένο κομμάτι είναι στο BIN (buffer 0).

    Το γράφει έτσι το ``montelo_3d_glb`` από την 1.7 (#105, χωρίς απώλειες). Θέλει το meshoptimizer, που δεν είναι
    εξάρτηση του repository: χωρίς αυτό ο έλεγχος σταματά με σαφές μήνυμα αντί να διαβάσει λάθος δεδομένα."""
    if int(ext.get("buffer", 0)) != 0:
        raise ValueError("EXT_meshopt_compression: τα συμπιεσμένα δεδομένα δεν είναι στο BIN του GLB")
    try:
        mo = importlib.import_module("meshoptimizer")
    except ModuleNotFoundError as e:
        raise ValueError("το GLB είναι συμπιεσμένο (EXT_meshopt_compression)· χρειάζεται το meshoptimizer") from e
    arxi = int(ext.get("byteOffset", 0))
    kommati = bn[arxi : arxi + int(ext["byteLength"])]
    vima, plithos, eidos = int(ext["byteStride"]), int(ext["count"]), ext.get("mode", "ATTRIBUTES")
    if eidos == "ATTRIBUTES":
        return bytes(np.asarray(mo.decode_vertex_buffer(plithos, vima, kommati)).tobytes())
    if eidos == "TRIANGLES":
        # το meshoptimizer (Python) γράφει τους δείκτες με μέγεθος vima στην αρχή ενός πίνακα uint32
        return bytes(np.asarray(mo.decode_index_buffer(plithos, vima, kommati)).tobytes()[: plithos * vima])
    raise ValueError(f"EXT_meshopt_compression: δεν υποστηρίζεται mode {eidos}")


def _accessor(js: dict[str, Any], bn: bytes, i: int) -> np.ndarray[Any, Any]:
    acc = js["accessors"][i]
    bv = js["bufferViews"][acc["bufferView"]]
    ext = bv.get("extensions", {}).get("EXT_meshopt_compression")
    if ext is not None:  # 1.7 (#105): το bufferView αποσυμπιέζεται και διαβάζεται από την αρχή του
        bn, bv = _meshopt(ext, bn), {"byteStride": ext["byteStride"]}
    typos = np.dtype(_TYPOS[acc["componentType"]])
    plithos = _PLITHOS[acc["type"]]
    arxi = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    vima = int(bv.get("byteStride", 0)) or typos.itemsize * plithos
    n = int(acc["count"])
    if vima == typos.itemsize * plithos:
        a = np.frombuffer(bn, dtype=typos, count=n * plithos, offset=arxi)
    else:
        a = (
            np.lib.stride_tricks.as_strided(
                np.frombuffer(bn, dtype=np.uint8, offset=arxi), shape=(n, plithos * typos.itemsize), strides=(vima, 1)
            )
            .copy()
            .view(typos)
        )
    return a.reshape(n, plithos) if plithos > 1 else a.reshape(n)


def _theseis(js: dict[str, Any], bn: bytes, plegma: int, i: int) -> np.ndarray[Any, Any]:
    """Οι θέσεις του accessor `i` του πλέγματος `plegma`, ως δεκαδικοί σε μέτρα.

    Με ``KHR_mesh_quantization`` είναι ακέραιοι (κανονικοποιημένοι ή όχι, glTF 2.0) και η κλίμακα και η μετατόπιση του
    κόμβου τους γυρίζουν σε μέτρα. Οι ήδη δεκαδικές θέσεις γυρίζουν όπως είναι γραμμένες."""
    a = _accessor(js, bn, i)
    acc = js["accessors"][i]
    if a.dtype.kind == "f":
        return a
    p = a.astype(np.float64)
    if acc.get("normalized"):
        p = np.maximum(p / np.iinfo(a.dtype).max, -1.0)
    komvoi = [k for k in js.get("nodes", []) if k.get("mesh") == plegma]
    if len(komvoi) != 1 or {"matrix", "rotation"} & set(komvoi[0]):
        raise ValueError("KHR_mesh_quantization: θέλει έναν κόμβο ανά πλέγμα, μόνο με μετατόπιση και κλίμακα")
    klimaka = np.asarray(komvoi[0].get("scale", [1, 1, 1]))
    return np.asarray(p * klimaka + np.asarray(komvoi[0].get("translation", [0, 0, 0])))


def elegxos_glb(eisodos: Path) -> Apotelesma:
    """Διάγνωση ανά στοιχείο του GLB (κόλλημα κορυφών ανά στοιχείο, σε μέτρα)."""
    if not eisodos.is_file():
        raise ValueError(f"δεν υπάρχει το {eisodos}")
    data = eisodos.read_bytes()
    js, bn = _diavase(data)
    ana: dict[int, tuple[list[np.ndarray[Any, Any]], list[np.ndarray[Any, Any]]]] = defaultdict(lambda: ([], []))
    features: list[dict[str, Any]] = []
    for m, mesh in enumerate(js.get("meshes", [])):
        features = list((mesh.get("extras") or {}).get("features") or features)
        for prim in mesh.get("primitives", []):
            if prim.get("mode", 4) != 4 or "indices" not in prim:
                continue
            thesis = _theseis(js, bn, m, prim["attributes"]["POSITION"]).astype(np.float64)
            deiktes = _accessor(js, bn, prim["indices"]).astype(np.int64).reshape(-1, 3)
            fid_i = prim["attributes"].get("_FEATURE_ID_0")
            fid = _accessor(js, bn, fid_i).astype(np.int64) if fid_i is not None else np.full(len(thesis), -1, np.int64)
            ft = fid[deiktes[:, 0]]
            for k in np.unique(ft).tolist():
                simeia, tri = ana[int(k)]
                simeia.append(thesis)
                tri.append(deiktes[ft == k] + sum(len(s) for s in simeia[:-1]))
    stoixeia: list[dict[str, Any]] = []
    synolo = {"features": 0, "trigona": 0, "antistrofes": 0, "sygkrouseis": 0, "pollaples_akmes": 0}
    for k in sorted(ana):
        simeia, tri = ana[k]
        _nea, d = prosanatolismos(np.concatenate(simeia), np.concatenate(tri), KOLLIMA_M)
        synolo["features"] += 1
        synolo["trigona"] += d.trigona
        synolo["antistrofes"] += d.antistrofes
        synolo["sygkrouseis"] += d.sygkrouseis
        synolo["pollaples_akmes"] += d.pollaples_akmes
        if not d.lathos and not d.pollaples_akmes:
            continue
        info = features[k] if 0 <= k < len(features) else {}
        eggrafi: dict[str, Any] = {"feature": k, "onoma": info.get("n"), "global_id": info.get("gid")}
        for kl, v in d.__dict__.items():
            eggrafi[kl] = round(v, 6) if isinstance(v, float) else v
        stoixeia.append(eggrafi)
    apomenoun = sum(1 for e in stoixeia if e["antistrofes"] or e["sygkrouseis"])
    anafora: dict[str, Any] = {
        "ergaleio": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": hashlib.sha256(data).hexdigest()},
        "exodos": None,
        "kollima_m": KOLLIMA_M,
        "synopsi": {**synolo, "me_provlima": len(stoixeia), "apomenoun": apomenoun},
        "stoixeia": stoixeia,
    }
    return Apotelesma(anafora, None)
