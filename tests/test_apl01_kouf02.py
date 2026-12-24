"""3D-ΚΟΥΦ-02 (#105): κουφώματα χωρίς sloppy απλοποίηση και GLB με EXT_meshopt_compression χωρίς απώλειες.

Συνθετικό φύλλο 100 × 120 εκ. από τέσσερα στρογγυλά προφίλ Ø7 εκ. (καμπύλη επιφάνεια, όπως τα προφίλ αλουμινίου με
στρογγυλεμένες ακμές). Μετρά: πόσα τρίγωνα μένουν, τη μέγιστη απόκλιση Hausdorff (`pagonis_bim.apoklisi`) και ότι δεν
τρέχει πια το `simplify_sloppy`. Το GLB του `write_glb` με συμπίεση αποκωδικοποιείται byte προς byte ίδιο με την είσοδο.
Θέλει το πραγματικό meshoptimizer (δεν είναι εξάρτηση του repository): τρέχει στη χωριστή εργασία `apl01.yml`.
"""

from __future__ import annotations

import importlib.util
import json
import math
import struct
import types
from pathlib import Path
from typing import Any

import pytest

np = pytest.importorskip("numpy")
mo = pytest.importorskip("meshoptimizer")

from pagonis_bim.apoklisi.apoklisi import apoklisi_epifaneion  # noqa: E402
from pagonis_bim.fora import elegxos_glb  # noqa: E402

RIZA = Path(__file__).resolve().parents[1]
PLATOS_CM, YPSOS_CM, AKTINA_CM, TMIMATA, KOMMATIA = 100.0, 120.0, 3.5, 24, 2
EXT = "EXT_meshopt_compression"


def _fortose() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(
        "montelo_3d_glb", RIZA / "vendor" / "claude_bim" / "montelo_3d_glb.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GLB = _fortose()


def _profil(x0: float, y0: float, axonas: int, mikos: float) -> tuple[Any, Any]:
    """Κλειστός κύλινδρος (εκ.) κατά X (axonas 0) ή Y (1), με ενδιάμεσες τομές όπως τα πλέγματα του C4D."""
    P: list[list[float]] = []
    T: list[list[int]] = []
    for j in range(KOMMATIA + 1):
        t = mikos * j / KOMMATIA
        for i in range(TMIMATA):
            g = 2 * math.pi * i / TMIMATA
            a, b = AKTINA_CM * math.cos(g), AKTINA_CM * math.sin(g)
            P.append([x0 + t, y0 + a, b] if axonas == 0 else [x0 + a, y0 + t, b])
    for j in range(KOMMATIA):
        for i in range(TMIMATA):
            a, b = j * TMIMATA + i, j * TMIMATA + (i + 1) % TMIMATA
            T += [[a, b, a + TMIMATA], [b, b + TMIMATA, a + TMIMATA]]
    k0, k1 = len(P), len(P) + 1
    P += [[x0, y0, 0.0], [x0 + mikos, y0, 0.0] if axonas == 0 else [x0, y0 + mikos, 0.0]]
    n = KOMMATIA * TMIMATA
    for i in range(TMIMATA):
        T += [[k0, (i + 1) % TMIMATA, i], [k1, n + i, n + (i + 1) % TMIMATA]]
    return np.asarray(P, np.float32), np.asarray(T, np.uint32)


def _fyllo() -> tuple[Any, Any]:
    Ps, Ts, off = [], [], 0
    for x0, y0, ax, L in (
        (0, 0, 0, PLATOS_CM),
        (0, YPSOS_CM, 0, PLATOS_CM),
        (0, 0, 1, YPSOS_CM),
        (PLATOS_CM, 0, 1, YPSOS_CM),
    ):
        P, T = _profil(x0, y0, ax, L)
        Ps.append(P)
        Ts.append(T + off)
        off += len(P)
    return np.vstack(Ps), np.vstack(Ts)


def _m(P: Any, T: Any) -> Any:
    return np.asarray(P, dtype=np.float64)[np.asarray(T, dtype=np.int64)] / 100.0


def test_rythmiseis_kouf02() -> None:
    S = GLB.SETTINGS
    assert "ΚΟΥΦΩΜΑΤΑ" not in S["SLOPPY_LAYERS"]  # καμία sloppy στα κουφώματα
    assert "ΚΟΥΦΩΜΑΤΑ" in S["KOUF_LAYERS"]  # το όριο Hausdorff των κουφωμάτων μένει
    assert S["MESHOPT_SYMPIESI"] is True


def test_fyllo_xoris_sloppy_trigona_kai_apoklisi() -> None:
    """Όπως το καλεί το `main` για layer ΚΟΥΦΩΜΑΤΑ: τρίγωνα που μένουν και μέγιστη απόκλιση ≤ APOKLISI_KOUF_CM."""
    S = GLB.SETTINGS
    P, T = _fyllo()
    assert len(T) > S["SLOPPY_MIN_TRIS"]
    cnt: dict[str, Any] = {}
    orio = S["APOKLISI_KOUF_CM"]
    T2 = GLB.aplopoiisi(P, T, S, cnt, orio, True, "ΚΟΥΦΩΜΑΤΑ" in S["SLOPPY_LAYERS"])
    h = apoklisi_epifaneion(_m(P, T), _m(P, T2), vima=0.01)
    print(f"\nΚΟΥΦ-02: τρίγωνα {len(T)} -> {len(T2)} · απόκλιση {1000 * (h or 0):.2f} χιλ. · μετρητές {cnt}")
    assert "sloppy" not in cnt and "haus_sloppy" not in cnt
    assert h is not None and h * 100.0 <= orio + 1e-6
    assert len(T2) > S["SLOPPY_MIN_TRIS"]  # οι καμπύλες των προφίλ μένουν (όχι «κουτιά»)


def _glb(path: Path) -> tuple[dict[str, Any], bytes]:
    data = path.read_bytes()
    (mj,) = struct.unpack_from("<I", data, 12)
    js = json.loads(data[20 : 20 + mj])
    (mb,) = struct.unpack_from("<I", data, 20 + mj)
    return js, data[28 + mj : 28 + mj + mb]


def _kanoniko(T: Any) -> Any:
    """Τρίγωνα με την ίδια φορά, ξεκινώντας από τον μικρότερο δείκτη (ο κωδικοποιητής μπορεί να τα «περιστρέψει»)."""
    T = np.asarray(T, dtype=np.int64).reshape(-1, 3)
    r = np.argmin(T, axis=1)
    return np.stack([np.roll(t, -k) for t, k in zip(T, r, strict=True)])


@pytest.mark.parametrize("megalo", [False, True])
def test_glb_ext_meshopt_xoris_apoleies(tmp_path: Path, megalo: bool) -> None:
    P, T = _fyllo()
    if megalo:  # > 65535 κορυφές → δείκτες uint32
        P = np.vstack([P] + [P + np.float32(200.0 * (k + 1)) for k in range(234)])
        T = np.vstack([T + len(_fyllo()[0]) * k for k in range(235)]).astype(np.uint32)
    F = np.zeros(len(P), np.uint16)
    out = tmp_path / "fyllo.glb"
    GLB.write_glb(str(out), "1", [(0, P, T, F)], [{"name": "Α"}], [{"n": "ΦΥΛΛΟ"}], {}, sympiesi=True)
    js, bn = _glb(out)
    assert js["extensionsUsed"] == [EXT] and js["extensionsRequired"] == [EXT]
    assert js["buffers"][1]["extensions"][EXT] == {"fallback": True} and "uri" not in js["buffers"][1]
    assert len(bn) < P.nbytes + T.nbytes  # συμπίεση
    prim = js["meshes"][0]["primitives"][0]
    ev = js["bufferViews"][js["accessors"][prim["attributes"]["POSITION"]]["bufferView"]]["extensions"][EXT]
    assert ev["mode"] == "ATTRIBUTES" and ev["byteStride"] == 12 and ev["buffer"] == 0
    thesi = np.asarray(
        mo.decode_vertex_buffer(ev["count"], 12, bn[ev["byteOffset"] : ev["byteOffset"] + ev["byteLength"]])
    )
    assert thesi.tobytes() == P.astype(np.float32).tobytes()  # χωρίς κβάντιση: byte προς byte
    acc = js["accessors"][prim["indices"]]
    ei = js["bufferViews"][acc["bufferView"]]["extensions"][EXT]
    assert ei["mode"] == "TRIANGLES" and ei["byteStride"] == (4 if megalo else 2)
    assert acc["componentType"] == (5125 if megalo else 5123)
    d = mo.decode_index_buffer(ei["count"], 4, bn[ei["byteOffset"] : ei["byteOffset"] + ei["byteLength"]])
    assert (_kanoniko(d) == _kanoniko(T)).all()
    # ο αναγνώστης του repository (ΦΟΡΑ-01 στο GLB) διαβάζει το συμπιεσμένο GLB
    assert not elegxos_glb(out).lathos


def test_glb_xoris_sympiesi_opos_1_6(tmp_path: Path) -> None:
    P, T = _fyllo()
    out = tmp_path / "fyllo.glb"
    GLB.write_glb(str(out), "1", [(0, P, T, np.zeros(len(P), np.uint16))], [{"name": "Α"}], [{"n": "Φ"}], {})
    js, bn = _glb(out)
    assert "extensionsRequired" not in js and len(js["buffers"]) == 1
    assert bn[: P.nbytes] == P.astype(np.float32).tobytes()


def test_feature_id_sympiesmeno_byte_pros_byte(tmp_path: Path) -> None:
    """1.9 (#393 βήμα 2): _FEATURE_ID_0 συμπιεσμένο (ATTRIBUTES, uint16 + 2 μηδενικά, byteStride 4), χωρίς απώλεια."""
    from pagonis_bim.fora.glb import _accessor

    P, T = _fyllo()
    F = (np.arange(len(P)) * 37 % 65536).astype(np.uint16)
    F[-1] = 65535
    out = tmp_path / "fid.glb"
    GLB.write_glb(str(out), "1", [(0, P, T, F)], [{"name": "Α"}], [{"n": "Φ"}], {}, sympiesi=True)
    js, bn = _glb(out)
    acc_i = js["meshes"][0]["primitives"][0]["attributes"]["_FEATURE_ID_0"]
    acc = js["accessors"][acc_i]
    bv = js["bufferViews"][acc["bufferView"]]
    ev = bv["extensions"][EXT]
    assert acc["componentType"] == 5123 and acc["count"] == len(P)
    assert bv["byteStride"] == 4 and ev["byteStride"] == 4 and ev["mode"] == "ATTRIBUTES" and ev["buffer"] == 0
    d = np.asarray(mo.decode_vertex_buffer(ev["count"], 4, bn[ev["byteOffset"] : ev["byteOffset"] + ev["byteLength"]]))
    Fp = np.zeros((len(F), 2), np.uint16)
    Fp[:, 0] = F
    assert d.tobytes() == Fp.tobytes()
    assert _accessor(js, bn, acc_i).tobytes() == F.tobytes()  # ο αναγνώστης του repository: ίδιο byte προς byte
    assert not elegxos_glb(out).lathos


def test_feature_id_xoris_sympiesi_opos_1_8(tmp_path: Path) -> None:
    P, T = _fyllo()
    out = tmp_path / "fid0.glb"
    GLB.write_glb(str(out), "1", [(0, P, T, np.ones(len(P), np.uint16))], [{"name": "Α"}], [{"n": "Φ"}], {})
    js, _ = _glb(out)
    acc = js["accessors"][js["meshes"][0]["primitives"][0]["attributes"]["_FEATURE_ID_0"]]
    assert "byteStride" not in js["bufferViews"][acc["bufferView"]]
