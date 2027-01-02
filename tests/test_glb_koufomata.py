"""ΚΟΥΦ-GLB-02: ελαφρύ σχήμα στον όροφο, αναλυτικό σε χωριστό GLB. Όλα τα δεδομένα συνθετικά."""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import shapely

from pagonis_bim.cli import main
from pagonis_bim.fora.glb import _accessor, _diavase
from pagonis_bim.glb_koufomata import Parametroi, efarmose, silhoueta
from pagonis_bim.glb_koufomata.paketo import Apothiki
from pagonis_bim.glb_koufomata.silhoueta import elafry

JSON, BIN = 0x4E4F534A, 0x004E4942


def kasa(platos: float = 1.2, ypsos: float = 1.4, vathos: float = 0.07, aylakia: int = 12) -> tuple[Any, Any]:
    """Κάσα παραθύρου (x, y, πάχος z) με αυλάκια βάθους 4 χιλ. στην μπροστά όψη: πολλά τρίγωνα, απλή σιλουέτα."""
    prof = [(0.0, 0.0), (0.06, 0.0)]
    for i in range(aylakia):  # από μέσα προς τα έξω, πάνω στην όψη
        x = 0.06 - 0.06 * i / aylakia
        d = 0.06 / aylakia
        prof += [(x, vathos), (x - d / 2, vathos), (x - d / 2, vathos - 0.004), (x - d, vathos - 0.004)]
    prof += [(0.0, vathos)]
    pr = np.array(prof)
    n = len(pr)
    s = []
    for sx, sy, x0, y0 in ((1, 1, 0, 0), (-1, 1, platos, 0), (-1, -1, platos, ypsos), (1, -1, 0, ypsos)):
        s.append(np.column_stack([x0 + sx * pr[:, 0], y0 + sy * pr[:, 0], pr[:, 1]]))
    t = []
    for g in range(4):
        for i in range(n):
            a, b = g * n + i, g * n + (i + 1) % n
            c, d = ((g + 1) % 4) * n + i, ((g + 1) % 4) * n + (i + 1) % n
            t += [[a, b, d], [a, d, c]]
    return np.vstack(s), np.array(t)


def kyvos() -> tuple[Any, Any]:
    s = np.array([[x, y, z] for x in (0.0, 1.0) for y in (0.0, 1.0) for z in (0.0, 1.0)])
    t = [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4]]
    return s, np.array([*t, [1, 5, 7], [1, 7, 3]])


def glb(prims: list[tuple[int, Any, Any, Any]], features: list[dict[str, Any]], ylika: list[str]) -> bytes:
    """prims: (υλικό, θέσεις, στοιχείο ανά κορυφή, τρίγωνα)."""
    bn, bv, acc, pj = b"", [], [], []

    def vale(b: bytes, **a: Any) -> int:
        nonlocal bn
        bv.append({"buffer": 0, "byteOffset": len(bn), "byteLength": len(b)})
        bn += b + b"\0" * (-len(b) % 4)
        acc.append({"bufferView": len(bv) - 1, **a})
        return len(acc) - 1

    for y, s, f, t in prims:
        p = vale(s.astype("<f4").tobytes(), componentType=5126, count=len(s), type="VEC3")
        q = vale(f.astype("<u2").tobytes(), componentType=5123, count=len(f), type="SCALAR")
        i = vale(t.astype("<u4").tobytes(), componentType=5125, count=t.size, type="SCALAR")
        pj.append({"attributes": {"POSITION": p, "_FEATURE_ID_0": q}, "indices": i, "material": y})
    js = {
        "asset": {"version": "2.0"},
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "materials": [{"extras": {"layer": x, "yliko": f"Υ{k}"}} for k, x in enumerate(ylika)],
        "meshes": [{"primitives": pj, "extras": {"features": features}}],
        "accessors": acc,
        "bufferViews": bv,
        "buffers": [{"byteLength": len(bn)}],
    }
    j = json.dumps(js).encode()
    j += b" " * (-len(j) % 4)
    soma = struct.pack("<II", len(j), JSON) + j + struct.pack("<II", len(bn), BIN) + bn
    return struct.pack("<III", 0x46546C67, 2, 12 + len(soma)) + soma


def paketo(riza: Path) -> Path:
    """Ένας όροφος: τοίχος (0), δύο ίδια παράθυρα (1, 3), κούφωμα χωρίς gid (2), πόμολο στο υλικό 2 του παραθύρου 1."""
    s, t = kasa()
    k, tk = kyvos()
    n = len(s)
    kouf = np.vstack([s + np.array([dx, 0, 0]) for dx in (0, 3, 6)])
    fk = np.repeat([1, 2, 3], n)
    tt = np.vstack([t, t + n, t + 2 * n])
    ft = [{"n": f"Σ{i}", "gid": g, "arth": i} for i, g in enumerate(["g0", "g1", None, "g3"])]
    data = glb(
        [
            (0, k, np.zeros(8), tk),
            (1, kouf, fk, tt),
            (2, k * 0.05 + 0.5, np.ones(8), tk),
        ],
        ft,
        ["ΤΟΙΧΟΠΟΙΙΕΣ", "ΚΟΥΦΩΜΑΤΑ", "ΚΟΥΦΩΜΑΤΑ"],
    )
    d = riza / "in"
    d.mkdir()
    (d / "montelo_3d_1.glb").write_bytes(data)
    (d / "montelo_3d_1.js").write_text("παλιό", encoding="utf-8")
    (d / "allo.txt").write_text("μένει", encoding="utf-8")
    sha = hashlib.sha256(data).hexdigest()
    o = {"id": "1", "bytes": len(data), "sha256": sha, "trigwna": 24 + len(tt), "stoixeia": 4}
    (d / "montelo_3d_index.json").write_text(json.dumps({"orofoi": [o]}), encoding="utf-8")
    return d


def diavase(p: Path) -> tuple[dict[str, Any], list[tuple[Any, Any, Any]]]:
    js, bn = _diavase(p.read_bytes())
    prims = []
    for pr in js["meshes"][0]["primitives"]:
        t = _accessor(js, bn, pr["indices"]).astype(int).reshape(-1, 3)
        s = _accessor(js, bn, pr["attributes"]["POSITION"])
        prims.append((s, _accessor(js, bn, pr["attributes"]["_FEATURE_ID_0"]).astype(int), t))
    return js, prims


def test_kasa_ginetai_silhoueta_me_trypa() -> None:
    s, t = kasa()
    r = elafry(s, t)
    assert r.logos is None and r.simeia is not None and r.trigona is not None
    assert len(r.trigona) < len(t) / 10  # κάσα = 2 όψεις με τρύπα + 8 πλευρές
    assert np.allclose(r.simeia.min(0), s.min(0), atol=1e-3) and np.allclose(r.simeia.max(0), s.max(0), atol=1e-3)
    tri = r.simeia[r.trigona]
    ogkos = float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6)
    assert ogkos == pytest.approx((1.2 * 1.4 - 1.08 * 1.28) * 0.07, rel=0.01)  # θετικός = κάθετες προς τα έξω
    assert r.apoklisi_m <= Parametroi().apoklisi_m


def test_patima_menei_kai_kleisto_keno_gemizei() -> None:
    """Δύο κουτιά σε σκαλί: το πάτημα είναι 3 εκ., άρα μένει, και ο θάλαμος μέσα στο μεγάλο δεν φαίνεται."""
    k, tk = kyvos()
    megalo, mikro = k * [1.0, 1.0, 0.04], k * [0.5, 1.0, 0.03] + [0, 0, 0.04]
    thalamos = k * [0.8, 0.8, 0.02] + [0.1, 0.1, 0.01]
    s = np.vstack([megalo, mikro, thalamos])
    t = np.vstack([tk, tk + 8, tk[:, ::-1] + 16])
    r = elafry(s, t, Parametroi(elaxista_trigona=1))
    assert r.logos is None and r.simeia is not None and r.trigona is not None
    assert len(r.trigona) == 24 and sorted({round(float(z), 3) for z in r.simeia[:, 2]}) == [0.0, 0.04, 0.07]
    assert r.apoklisi_m < 1e-6


def test_strammeno_idio_koufoma_den_ksanaypologizetai() -> None:
    s, t = kasa()
    a = Apothiki(Parametroi())
    r = a.elafry(s, t)
    strofi = np.array([[0.0, 0, 1], [0, 1, 0], [-1, 0, 0]])
    q = a.elafry(s @ strofi + [7, 2, -3], t)
    assert a.typoi == 1 and r.simeia is not None and q.simeia is not None
    assert np.allclose(q.simeia, r.simeia @ strofi + [7, 2, -3], atol=1e-3)
    a.elafry(s * [-1, 1, 1], t[:, ::-1])
    a.elafry(s * [1.1, 1, 1], t)
    assert a.typoi == 3, "κατοπτρικό και άλλο μέγεθος: νέος τύπος"


def test_dyo_sximata_ston_orofo(tmp_path: Path) -> None:
    d = paketo(tmp_path)
    prin = {p.name: p.read_bytes() for p in d.iterdir()}
    e = tmp_path / "out"
    ana = efarmose(d, e)
    js0, p0 = diavase(d / "montelo_3d_1.glb")
    js1, p1 = diavase(e / "montelo_3d_1.glb")
    kjs, kp = diavase(e / "montelo_3d_konta_1.glb")
    n = len(kasa()[1])

    assert js1["meshes"][0]["extras"] == js0["meshes"][0]["extras"], "ίδια στοιχεία, ίδια σειρά"
    for a, b in zip(p0[0], p1[0], strict=True):
        assert np.array_equal(a, b)
    s, f, t = p1[1]
    ana_st = {k: int((f[t[:, 0]] == k).sum()) for k in (1, 2, 3)}
    assert ana_st[1] == ana_st[3] < n / 10 and ana_st[2] == n, "χωρίς gid μένει αναλυτικό"
    thesi1, thesi3 = s[f == 1], s[f == 3]
    assert np.allclose(thesi1 + np.array([6, 0, 0]), thesi3, atol=1e-4), "το ίδιο κούφωμα στη δική του θέση"

    assert [x["gid"] for x in kjs["meshes"][0]["extras"]["features"]] == ["g1", "g3"]
    assert [len(x[2]) for x in kp] == [2 * n, 12], "ολόκληρο το στοιχείο, και το μικρό του κομμάτι"
    assert set(kp[0][1]) == {0, 1} and set(kp[1][1]) == {0}
    assert len(kjs["materials"]) == 2

    o = json.loads((e / "montelo_3d_index.json").read_text(encoding="utf-8"))["orofoi"][0]
    for onoma, x in (("montelo_3d_1.glb", o), ("montelo_3d_konta_1.glb", o["koufomata_konta"])):
        b = (e / onoma).read_bytes()
        assert (x["bytes"], x["sha256"]) == (len(b), hashlib.sha256(b).hexdigest())
    assert o["trigwna"] == sum(len(x[2]) for x in p1) == ana["orofoi"]["1"]["trigona_meta"]
    assert o["sha256"] in (e / "montelo_3d_1.js").read_text(encoding="utf-8")
    assert (e / "allo.txt").read_text(encoding="utf-8") == "μένει"
    assert {p.name: p.read_bytes() for p in d.iterdir()} == prin, "η είσοδος δεν αλλάζει"


def test_aporripsi_menei_analytiko(tmp_path: Path) -> None:
    d, e = paketo(tmp_path), tmp_path / "out"
    ana = efarmose(d, e, p=Parametroi(apoklisi_px=0.01, vathos_m=0.0001))["orofoi"]["1"]
    assert ana["elafria"] == 0 and ana["logoi"] == {"απέχει από το αναλυτικό": 2}
    assert (e / "montelo_3d_1.glb").read_bytes() == (d / "montelo_3d_1.glb").read_bytes()
    assert not (e / "montelo_3d_konta_1.glb").exists()
    assert "koufomata_konta" not in (e / "montelo_3d_index.json").read_text(encoding="utf-8")


def test_entoli_kai_lathi(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    d, e = paketo(tmp_path), tmp_path / "out"
    assert main(["glb-koufomata", str(d), str(e)]) == 0
    assert "ελαφριά 2 από 2" in capsys.readouterr().out
    assert main(["glb-koufomata", str(d), str(e)]) == 2, "δεν γράφει πάνω σε έτοιμο"
    assert main(["glb-koufomata", str(e), str(tmp_path / "x")]) == 2, "ούτε δεύτερη φορά στο ίδιο πακέτο"
    assert main(["glb-koufomata", str(d), str(d / "mesa")]) == 2
    assert main(["glb-koufomata", str(d), str(tmp_path / "public" / "x")]) == 2


def test_sfalma_geometrias_menei_analytiko(monkeypatch: pytest.MonkeyPatch) -> None:
    """Σφάλμα της GEOS σε ένα κομμάτι: μένει αναλυτικό με τον λόγο του, δεν σταματά η εντολή."""

    def petaei(*_: object) -> None:
        raise shapely.errors.GEOSException("TopologyException: side location conflict at 0 0")

    monkeypatch.setattr(silhoueta, "_stroseis", petaei)
    simeia = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 0.1]], dtype=np.float64)
    r = silhoueta.elafry(simeia, np.array([[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]]))
    assert r.trigona is None and r.logos == "σφάλμα γεωμετρίας: TopologyException"


def test_polygona_poy_patoyn_meta_tin_aplopoiisi() -> None:
    """Δύο πολύγωνα που μετά την απλοποίηση τέμνονται δίνουν έγκυρα, χωριστά πολύγωνα."""
    a, b = shapely.box(0, 0, 1, 1), shapely.box(0.5, 0, 1.5, 1)
    meri = silhoueta._katharo(_Akyro(shapely.MultiPolygon([a, b])), silhoueta.Parametroi())
    assert all(m.is_valid for m in meri) and sum(m.area for m in meri) == pytest.approx(1.5)


class _Akyro:
    """Το σχήμα όπως βγαίνει από την απλοποίηση, ό,τι κι αν προηγήθηκε."""

    def __init__(self, g: object) -> None:
        self.g = g

    def buffer(self, *_: object, **__: object) -> _Akyro:
        return self

    def simplify(self, _: float) -> object:
        return self.g
