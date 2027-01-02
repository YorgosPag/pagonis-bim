"""Πακέτο 3D με δύο σχήματα στα κουφώματα: ελαφρύ μέσα στο GLB του ορόφου, αναλυτικό σε χωριστό GLB.

Η σελίδα φορτώνει το ελαφρύ με τον όροφο και φέρνει το αναλυτικό μόνο όταν πλησιάσει η κάμερα. Τα δύο δένουν με το
GlobalId (Κ-099). Τρέχει πάνω στα GLB με θέσεις float32 (έξοδος των `glb-*`), πριν από κβάντιση και συμπίεση.
Βάση: ISO/IEC 12113:2022 (glTF 2.0) · EXT_meshopt_compression (Khronos).
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from ..fora.glb import _accessor
from ..glb_klasi.emploutismos import INDEX_JS, INDEX_JSON, _perityligma, diavase_glb, diavase_index, grapse_glb
from .silhoueta import Elafry, Parametroi, Simeia, Trigona, elafry

ANAFORA = "glb_koufomata.json"
EPIPEDO = "ΚΟΥΦΩΜΑΤΑ"
PROTHEMA = "konta_"  # όπως το ζητά η σελίδα: konta_<όροφος>
_BIN = 0x004E4942
_IDIOTITES = {"POSITION", "_FEATURE_ID_0"}
_OROFOS = re.compile(r"^[A-Za-z0-9_-]{1,34}$")
_MESHOPT = "EXT_meshopt_compression"
_KORYFES, _DEIKTES = 34962, 34963  # target του glTF
_U16, _U32, _F32 = 5123, 5125, 5126


@dataclass
class Metrisi:
    """Τι έγινε σε έναν όροφο."""

    trigona_prin: int = 0
    trigona_meta: int = 0
    trigona_konta: int = 0
    kommatia: int = 0
    elafria: int = 0
    megisti_silhoueta: float = 0.0
    megisti_apoklisi_m: float = 0.0
    analytika: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class _Plegma:
    """Ένα primitive: θέσεις, στοιχείο ανά κορυφή, τρίγωνα."""

    yliko: int
    simeia: Any
    stoixeio: Any
    trigona: Any


class Apothiki:
    """Υπολογισμός και έλεγχος μία φορά ανά τύπο: ίδιο κομμάτι αλλού, και στραμμένο, παίρνει το ίδιο σχήμα."""

    def __init__(self, p: Parametroi) -> None:
        self.p = p
        self.typoi = 0
        self._mnimi: dict[bytes, list[tuple[Simeia, Elafry]]] = {}

    def elafry(self, simeia: Simeia, trigona: Trigona) -> Elafry:
        """Ελαφρύ σχήμα σε τοπικές συντεταγμένες του πρώτου του τύπου, μεταφερμένο στη θέση αυτού."""
        idia = self._mnimi.setdefault(hashlib.sha256(trigona.tobytes()).digest(), [])
        kentro = simeia.mean(0)
        q = simeia - kentro
        for protos, tou_typou in idia:
            strofi = _strofi(protos, q)
            if protos.shape == q.shape and np.abs(protos @ strofi - q).max() <= 2 * self.p.akriveia_m:
                return self._sti_thesi(tou_typou, strofi, kentro)
        r = elafry(q, trigona, self.p)
        idia.append((q, r))
        self.typoi += 1
        return self._sti_thesi(r, np.eye(3), kentro)

    @staticmethod
    def _sti_thesi(r: Elafry, strofi: Any, kentro: Simeia) -> Elafry:
        if r.simeia is None:
            return r
        return Elafry(r.simeia @ strofi + kentro, r.trigona, None, r.silhoueta, r.apoklisi_m)


def _strofi(apo: Simeia, se: Simeia) -> Any:
    """Στροφή (χωρίς κατοπτρισμό) που φέρνει τα σημεία `apo` πιο κοντά στα `se` (Kabsch 1976)."""
    if apo.shape != se.shape:
        return np.eye(3)
    u, _, vt = np.linalg.svd(apo.T @ se)
    return u @ np.diag([1.0, 1.0, np.sign(np.linalg.det(u @ vt))]) @ vt


def _plegma(js: dict[str, Any], bn: bytes, pr: dict[str, Any], arxeio: str) -> _Plegma:
    if set(pr["attributes"]) != _IDIOTITES or pr.get("mode", 4) != 4 or "indices" not in pr:
        raise ValueError(f"{arxeio}: πλέγμα κουφωμάτων με άλλες ιδιότητες από {sorted(_IDIOTITES)}")
    if js["accessors"][pr["attributes"]["POSITION"]]["componentType"] != _F32:
        raise ValueError(f"{arxeio}: κβαντισμένες θέσεις. Η εντολή τρέχει πριν από την κβάντιση")
    s = np.asarray(_accessor(js, bn, pr["attributes"]["POSITION"]), dtype=np.float32)
    f = np.asarray(_accessor(js, bn, pr["attributes"]["_FEATURE_ID_0"])).astype(np.int64)
    t = np.asarray(_accessor(js, bn, pr["indices"])).astype(np.int64).reshape(-1, 3)
    if not (f[t] == f[t[:, :1]]).all():
        raise ValueError(f"{arxeio}: τρίγωνο που ανήκει σε δύο στοιχεία")
    return _Plegma(int(pr["material"]), s, f, t)


def _ypo(m: _Plegma, maska: Any) -> _Plegma:
    """Μόνο τα τρίγωνα της μάσκας και οι κορυφές τους, με την ίδια σειρά."""
    kor, nea = np.unique(m.trigona[maska], return_inverse=True)
    return _Plegma(m.yliko, m.simeia[kor], m.stoixeio[kor], nea.reshape(-1, 3))


def _enosi(meri: list[_Plegma]) -> _Plegma:
    arxes = np.cumsum([0, *(len(m.simeia) for m in meri[:-1])])
    return _Plegma(
        meri[0].yliko,
        np.vstack([m.simeia for m in meri]),
        np.concatenate([m.stoixeio for m in meri]),
        np.vstack([m.trigona + a for m, a in zip(meri, arxes, strict=True)]),
    )


class _Grafeas:
    """Νέο BIN: ό,τι δεν άλλαξε περνά ίδια bytes (και συμπιεσμένο), τα νέα πλέγματα ασυμπίεστα."""

    def __init__(self, js: dict[str, Any], bn: bytes) -> None:
        self.palio, self.bn_palio = js, bn
        self.bn = bytearray()
        self.efedriko = 0  # μέγεθος του εφεδρικού buffer του EXT_meshopt_compression
        self.opseis: list[dict[str, Any]] = []
        self.accessors: list[dict[str, Any]] = []

    def _bytes(self, b: bytes) -> int:
        self.bn += b"\0" * (-len(self.bn) % 4)
        self.bn += b
        return len(self.bn) - len(b)

    def idio(self, i: int) -> int:
        """Accessor που περνά όπως είναι."""
        acc = dict(self.palio["accessors"][i])
        bv = copy.deepcopy(self.palio["bufferViews"][acc["bufferView"]])
        ext = (bv.get("extensions") or {}).get(_MESHOPT)
        piso = bv if ext is None else ext
        apo = int(piso.get("byteOffset", 0))
        piso["buffer"], piso["byteOffset"] = 0, self._bytes(self.bn_palio[apo : apo + int(piso["byteLength"])])
        if ext is not None:
            bv["buffer"], bv["byteOffset"] = 1, self.efedriko
            self.efedriko += -(-int(bv["byteLength"]) // 4) * 4
        return self._vale(acc, bv)

    def _vale(self, acc: dict[str, Any], bv: dict[str, Any]) -> int:
        self.opseis.append(bv)
        self.accessors.append({**acc, "bufferView": len(self.opseis) - 1})
        return len(self.accessors) - 1

    def neo(self, b: bytes, stoxos: int, vima: int | None = None, **acc: Any) -> int:
        bv = {"buffer": 0, "byteOffset": self._bytes(b), "byteLength": len(b), "target": stoxos}
        return self._vale(acc, bv if vima is None else {**bv, "byteStride": vima})

    def plegma(self, m: _Plegma) -> dict[str, Any]:
        s, n = m.simeia.astype("<f4"), len(m.simeia)
        if int(m.stoixeio.max()) > 0xFFFF:
            raise ValueError("περισσότερα από 65536 στοιχεία σε έναν όροφο")
        oria: dict[str, Any] = {"min": [float(x) for x in s.min(0)], "max": [float(x) for x in s.max(0)]}
        thesi = self.neo(s.tobytes(), _KORYFES, componentType=_F32, count=n, type="VEC3", **oria)
        # uint16 με βήμα 4 byte: το glTF θέλει στοίχιση 4 στις ιδιότητες κορυφών
        f = np.zeros((n, 2), dtype="<u2")
        f[:, 0] = m.stoixeio
        stoixeio = self.neo(f.tobytes(), _KORYFES, 4, componentType=_U16, count=n, type="SCALAR")
        t = m.trigona.astype("<u4")
        deiktes = self.neo(t.tobytes(), _DEIKTES, componentType=_U32, count=t.size, type="SCALAR")
        return {
            "attributes": {"POSITION": thesi, "_FEATURE_ID_0": stoixeio},
            "indices": deiktes,
            "material": m.yliko,
            "mode": 4,
        }

    def glb(self, js: dict[str, Any]) -> bytes:
        self.bn += b"\0" * (-len(self.bn) % 4)
        neo = {**js, "accessors": self.accessors, "bufferViews": self.opseis, "buffers": [{"byteLength": len(self.bn)}]}
        if self.efedriko:
            neo["buffers"].append({"byteLength": self.efedriko, "extensions": {_MESHOPT: {"fallback": True}}})
        for k in ("extensionsUsed", "extensionsRequired"):
            v = [x for x in neo.pop(k, []) if x != _MESHOPT or self.efedriko]
            if v:
                neo[k] = v
        return grapse_glb(neo, [(0, b""), (_BIN, bytes(self.bn))])


def _elafryne(
    m: _Plegma, features: list[dict[str, Any]], yliko: Any, apothiki: Apothiki, metr: Metrisi
) -> tuple[_Plegma | None, set[int]]:
    """Ένα πλέγμα με ελαφρύ σχήμα όπου έγινε δεκτό (None αν πουθενά), και ποια στοιχεία άλλαξαν."""
    ana_trigono = m.stoixeio[m.trigona[:, 0]]
    krata, elafria, allaxan = np.ones(len(m.trigona), dtype=bool), [], set()
    for k, plithos in zip(*np.unique(ana_trigono, return_counts=True), strict=True):
        ft = features[int(k)]
        if plithos <= apothiki.p.elaxista_trigona or not isinstance(ft.get("gid"), str) or not ft["gid"]:
            continue  # μικρό, ή χωρίς ένα GlobalId: η σελίδα δεν μπορεί να δέσει τα δύο σχήματα
        metr.kommatia += 1
        maska = ana_trigono == k
        s = _ypo(m, maska)
        r = apothiki.elafry(s.simeia.astype(np.float64), s.trigona)
        if r.simeia is None or r.trigona is None:
            eggrafi = {"gid": ft["gid"], "onoma": ft.get("n"), "yliko": yliko, "trigona": int(plithos)}
            diafora = {"silhoueta": round(r.silhoueta, 4), "apoklisi_m": round(r.apoklisi_m, 4)}
            metr.analytika.append({**eggrafi, "logos": r.logos, **diafora})
            continue
        metr.elafria += 1
        metr.megisti_silhoueta = max(metr.megisti_silhoueta, r.silhoueta)
        metr.megisti_apoklisi_m = max(metr.megisti_apoklisi_m, r.apoklisi_m)
        krata &= ~maska
        allaxan.add(int(k))
        elafria.append(_Plegma(m.yliko, r.simeia, np.full(len(r.simeia), k, dtype=np.int64), r.trigona))
    if not elafria:
        return None, allaxan
    return _enosi(([_ypo(m, krata)] if krata.any() else []) + elafria), allaxan


def elafryne_glb(
    data: bytes, apothiki: Apothiki, *, epipedo: str = EPIPEDO, arxeio: str = "GLB"
) -> tuple[bytes, bytes | None, Metrisi]:
    """GLB ορόφου → (GLB με ελαφριά κουφώματα, GLB με τα αναλυτικά τους ή None, μέτρηση). Ίδια στοιχεία, ίδια σειρά."""
    js, chunks = diavase_glb(data)
    bn = next((d for t, d in chunks[1:] if t == _BIN), b"")
    if len(js.get("meshes", [])) != 1:
        raise ValueError(f"{arxeio}: αναμένεται ένα mesh ανά όροφο")
    mesh, metr = js["meshes"][0], Metrisi()
    features = mesh["extras"]["features"]
    ylika = [m.get("extras") or {} for m in js["materials"]]
    plegmata = {
        i: _plegma(js, bn, pr, arxeio)
        for i, pr in enumerate(mesh["primitives"])
        if ylika[pr["material"]].get("layer") == epipedo
    }
    nea: dict[int, _Plegma] = {}
    allaxan: set[int] = set()
    for i, m in plegmata.items():
        neo, poia = _elafryne(m, features, ylika[m.yliko].get("yliko"), apothiki, metr)
        allaxan |= poia
        if neo is not None:
            nea[i] = neo
    metr.trigona_prin = sum(int(js["accessors"][pr["indices"]]["count"]) // 3 for pr in mesh["primitives"])
    metr.trigona_meta = metr.trigona_prin + sum(len(m.trigona) - len(plegmata[i].trigona) for i, m in nea.items())
    if not nea:
        return data, None, metr
    g, prims = _Grafeas(js, bn), []
    for i, pr in enumerate(mesh["primitives"]):
        if i in nea:
            prims.append(g.plegma(nea[i]))
        else:
            idiotites = {a: g.idio(x) for a, x in pr["attributes"].items()}
            prims.append({**pr, "attributes": idiotites, "indices": g.idio(pr["indices"])})
    orofos = g.glb({**js, "meshes": [{**mesh, "primitives": prims}]})

    # αναλυτικό: ΟΛΟΚΛΗΡΟ κάθε στοιχείο που ελάφρυνε έστω και σε ένα υλικό του· η σελίδα αλλάζει ολόκληρο το στοιχείο
    seira = sorted(allaxan)
    nea_thesi = np.full(len(features), -1, dtype=np.int64)
    nea_thesi[seira] = np.arange(len(seira))
    ylika_konta: list[Any] = []
    k, prims = _Grafeas(js, bn), []
    for m in plegmata.values():
        maska = nea_thesi[m.stoixeio[m.trigona[:, 0]]] >= 0
        if maska.any():
            s = _ypo(m, maska)
            prims.append(k.plegma(_Plegma(len(ylika_konta), s.simeia, nea_thesi[s.stoixeio], s.trigona)))
            ylika_konta.append(js["materials"][m.yliko])
            metr.trigona_konta += len(s.trigona)
    kmesh = {**mesh, "primitives": prims, "extras": {"features": [features[i] for i in seira]}}
    return orofos, k.glb({**js, "materials": ylika_konta, "meshes": [kmesh]}), metr


def _elegxos_fakelon(eisodos: Path, exodos: Path) -> None:
    if not eisodos.is_dir():
        raise ValueError(f"δεν υπάρχει ο φάκελος GLB: {eisodos}")
    if exodos == eisodos or eisodos in exodos.parents:
        raise ValueError("η έξοδος πρέπει να είναι άλλος φάκελος, έξω από την είσοδο")
    if any(x.lower() == "public" for x in exodos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «public»: {exodos}")
    if exodos.exists() and any(exodos.iterdir()):
        raise ValueError(f"η έξοδος δεν είναι άδεια: {exodos}")


def efarmose(eisodos: Path, exodos: Path, *, epipedo: str = EPIPEDO, p: Parametroi | None = None) -> dict[str, Any]:
    """Αντιγράφει το πακέτο στο `exodos` με δύο σχήματα στα κουφώματα. Επιστρέφει την αναφορά που γράφτηκε."""
    eisodos, exodos, p = Path(eisodos).resolve(), Path(exodos).resolve(), p or Parametroi()
    _elegxos_fakelon(eisodos, exodos)
    index = diavase_index(eisodos)
    if index is None or not isinstance(index.get("orofoi"), list):
        raise ValueError(f"λείπει το {INDEX_JSON} από το {eisodos}")
    if any(o.get("koufomata_konta") for o in index["orofoi"]):
        raise ValueError("το πακέτο έχει ήδη δύο σχήματα στα κουφώματα")
    apothiki = Apothiki(p)
    grafontai: dict[str, bytes] = {}
    orofoi: dict[str, Any] = {}
    for o in index["orofoi"]:
        fk = str(o.get("id"))
        if not _OROFOS.match(fk):
            raise ValueError(f"όνομα ορόφου που δεν γίνεται δεκτό: {fk!r}")
        onoma, k_onoma = f"montelo_3d_{fk}.glb", f"montelo_3d_{PROTHEMA}{fk}.glb"
        orofos, konta, metr = elafryne_glb((eisodos / onoma).read_bytes(), apothiki, epipedo=epipedo, arxeio=onoma)
        orofoi[fk] = {**asdict(metr), "logoi": dict(Counter(x["logos"] for x in metr.analytika).most_common())}
        if konta is None:
            continue
        o["bytes"], o["sha256"] = len(orofos), hashlib.sha256(orofos).hexdigest()
        if "trigwna" in o:
            o["trigwna"] = metr.trigona_meta
        o["koufomata_konta"] = {"arxeio": k_onoma, "sha256": hashlib.sha256(konta).hexdigest(), "bytes": len(konta)}
        grafontai |= {onoma: orofos, k_onoma: konta}
        grafontai[f"montelo_3d_{fk}.js"] = _perityligma(fk, o["sha256"], orofos).encode("utf-8")
    anafora = {"epipedo": epipedo, "parametroi": asdict(p), "apoklisi_m": p.apoklisi_m, "typoi": apothiki.typoi}
    anafora["orofoi"] = orofoi
    grafontai[INDEX_JSON] = json.dumps(index, ensure_ascii=False, indent=1).encode("utf-8")
    grafontai[INDEX_JS] = ("ELEGXOI3D.index(" + json.dumps(index, ensure_ascii=False) + ");\n").encode("utf-8")
    grafontai[ANAFORA] = json.dumps(anafora, ensure_ascii=False, indent=1).encode("utf-8")
    exodos.mkdir(parents=True, exist_ok=True)
    for f in sorted(eisodos.iterdir()):
        if f.is_file() and f.name not in grafontai:
            shutil.copy2(f, exodos / f.name)
    for onoma, b in grafontai.items():
        (exodos / onoma).write_bytes(b)
    return anafora
