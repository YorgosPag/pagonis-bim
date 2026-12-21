"""ΣΧΕ-01: αναπτύγματα τοίχων — οι τέσσερις εσωτερικές όψεις (Α/Β/Γ/Δ) ενός IfcSpace.

Κάθε όψη είναι τομή ΤΟΜ-02 παράλληλη στον τοίχο, `vathos` μέσα σε αυτόν, με φορά προς τον τοίχο (ο θεατής στέκεται
στον χώρο) και όρια το μήκος της πλευράς. Πάνω της μπαίνουν (layer A-ANNO-DIMS) η αλυσίδα διαστάσεων των ανοιγμάτων
και η συνολική (ISO 129-1, εκατοστά), η κατακόρυφη αλυσίδα των υψών από το δάπεδο (ποδιά, πρέκι, ύψος χώρου) και,
μόνο αν υπάρχουν στο IFC, οι IfcOutlet / IfcSanitaryTerminal (layer A-ANNO-EQPM) με το ύψος τους από το δάπεδο.

Πλευρές: το ελάχιστο περιστραμμένο ορθογώνιο της κάτοψης του χώρου, αριστερόστροφα· Α = η πλευρά με το νοτιότερο
μέσο (μικρότερο y, μετά μικρότερο x). Χώρος που δεν είναι ορθογώνιος ⇒ αναφορά XOROS-OXI-ORTHOGONIOS.

Έξοδος (σχήμα `sxhmata/anaptygmata.schema.json`): anaptygma_<χώρος>_<A|B|G|D>.dxf · .svg ·
anaptygmata_<χώρος>.json · .json.sha256. Ίδιο IFC ⇒ ίδια bytes.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from importlib import resources
from itertools import pairwise
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import numpy as np
from jsonschema import Draft202012Validator
from shapely.geometry import LineString, MultiPoint, Polygon
from shapely.geometry.polygon import orient

from ..tomi import tome
from ..tomi.ekdosi import Zichnos
from ..tomi.geometria import dexia
from ..tomi.orismos import Orismos, pigi_bytes, se_bytes
from ..tomi.tomi import ANATHEORISI_PROEPILOGI, KATASTASI

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.anaptygmata 1.0"
SXHMA = "anaptygmata.schema.json"
KLIMAKA = 50
VATHOS = 0.05  # μ. μέσα στον τοίχο από την παρειά του χώρου
ZONI_EXOPLISMOU = 0.6  # μ. μπροστά από την παρειά: ως εκεί ο εξοπλισμός ανήκει στον τοίχο
OPSEIS = (("Α", "A"), ("Β", "B"), ("Γ", "G"), ("Δ", "D"))
EXOPLISMOS = ("IfcOutlet", "IfcSanitaryTerminal")
LAYER_DIASTASEON = "A-ANNO-DIMS"
LAYER_EXOPLISMOU = "A-ANNO-EQPM"
ANOXI_ORTHOGONIOU = 0.01  # σχετική διαφορά εμβαδού κυρτού περιβλήματος / ορθογωνίου
_APAGOREYMENOS_FAKELOS = "public"


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


@dataclass(frozen=True)
class Apotelesma:
    """Τα δεδομένα (JSON) και τα bytes των σχεδίων ανά όψη, έτοιμα για εγγραφή."""

    xoros: str
    dedomena: dict[str, Any]
    sxedia: dict[str, bytes]  # όνομα αρχείου → bytes

    @property
    def json(self) -> bytes:
        return se_bytes(self.dedomena)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.json).hexdigest()

    @property
    def basi(self) -> str:
        return f"anaptygmata_{self.xoros}"


def _ekatharisi(onoma: str) -> str:
    return "".join(c if c.isascii() and (c.isalnum() or c in "-_") else "_" for c in onoma) or "xoros"


def _cm(m: float) -> int:
    return round(m * 100)


def _koryfes(rythmiseis: Any, el: Any) -> np.ndarray[Any, Any] | None:
    geom: Any = ifcopenshell.geom
    try:
        s = geom.create_shape(rythmiseis, el)
    except RuntimeError:
        return None
    v = np.asarray(s.geometry.verts, dtype=np.float64).reshape(-1, 3)
    return v if len(v) else None


def vres_xoro(f: Any, xoros: str) -> Any:
    """IfcSpace με GlobalId ή Name (ή LongName) ίσο με `xoros`· ValueError αν λείπει ή είναι διφορούμενο."""
    xoroi = sorted(f.by_type("IfcSpace"), key=lambda x: x.GlobalId)
    for x in xoroi:
        if x.GlobalId == xoros:
            return x
    tairiazoun = [x for x in xoroi if xoros in (x.Name, x.LongName)]
    if not tairiazoun:
        diathesimoi = ", ".join(f"{x.Name} ({x.GlobalId})" for x in xoroi) or "κανένας"
        raise ValueError(f"δεν υπάρχει IfcSpace «{xoros}»· διαθέσιμοι: {diathesimoi}")
    if len(tairiazoun) > 1:
        raise ValueError(
            f"περισσότεροι από ένας IfcSpace «{xoros}»: "
            + ", ".join(x.GlobalId for x in tairiazoun)
            + " — δώσε GlobalId"
        )
    return tairiazoun[0]


def plevres(koryfes: np.ndarray[Any, Any]) -> tuple[list[tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]], bool]:
    """Οι 4 πλευρές (p0, p1) αριστερόστροφα από την Α, και αν ο χώρος είναι ορθογώνιος."""
    simeia = MultiPoint([tuple(p) for p in np.round(koryfes[:, :2], 6)])
    kyrto = simeia.convex_hull
    orth = simeia.minimum_rotated_rectangle
    if not isinstance(orth, Polygon) or orth.area <= 0:
        raise ValueError("ο χώρος δεν έχει κάτοψη με εμβαδό")
    orth = orient(orth, sign=1.0)
    gonies = [np.round(np.asarray(c, dtype=np.float64), 6) for c in list(orth.exterior.coords)[:-1]]
    zeygi = [(gonies[i], gonies[(i + 1) % len(gonies)]) for i in range(len(gonies))]
    arxi = min(range(len(zeygi)), key=lambda i: tuple(np.round((zeygi[i][0] + zeygi[i][1]) / 2, 3)[::-1]))
    orthogonios = abs(kyrto.area - orth.area) <= ANOXI_ORTHOGONIOU * orth.area
    return zeygi[arxi:] + zeygi[:arxi], orthogonios


@dataclass(frozen=True)
class _Plevra:
    onoma: str
    kodikos: str
    p0: np.ndarray[Any, Any]
    p1: np.ndarray[Any, Any]
    exo: np.ndarray[Any, Any]  # μοναδιαίο κάθετο προς τον τοίχο (έξω από τον χώρο)
    mikos: float

    def orismos(self, onoma: str, vathos: float, klimaka: int, z: float) -> Orismos:
        loc = self.p1 + self.exo * vathos
        n = (float(-self.exo[0]), float(-self.exo[1]), 0.0)  # προς τον χώρο: το μέρος που δεν φαίνεται
        return Orismos(onoma, (float(loc[0]), float(loc[1]), z), n, vathos, klimaka, (0.0, round(self.mikos, 6)))

    def x(self, koryfes: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
        """Οριζόντια θέση στην όψη (0 = αριστερά του θεατή, στη γωνία p1)."""
        r = np.asarray(dexia((-self.exo[0], -self.exo[1], 0.0)))[:2]
        return np.asarray((koryfes[:, :2] - self.p1) @ r)

    def apostasi(self, koryfes: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
        """Απόσταση από την παρειά προς τον τοίχο (+) ή προς τον χώρο (−)."""
        return np.asarray((koryfes[:, :2] - self.p1) @ self.exo)


def _plevra(i: int, p0: np.ndarray[Any, Any], p1: np.ndarray[Any, Any]) -> _Plevra:
    d = p1 - p0
    mikos = float(np.hypot(d[0], d[1]))
    exo = np.array([d[1], -d[0]]) / mikos
    return _Plevra(OPSEIS[i][0], OPSEIS[i][1], p0, p1, exo, mikos)


def _anoigmata(f: Any, rythmiseis: Any, pl: _Plevra, vathos: float, dapedo: float) -> list[dict[str, Any]]:
    lista = []
    for a in sorted(f.by_type("IfcOpeningElement"), key=lambda x: x.GlobalId):
        v = _koryfes(rythmiseis, a)
        if v is None:
            continue
        d = pl.apostasi(v)
        if not (d.min() <= vathos <= d.max()):
            continue
        x = pl.x(v)
        apo, eos = max(0.0, float(x.min())), min(pl.mikos, float(x.max()))
        if eos - apo < 0.005:
            continue
        plirosi = next((r.RelatedBuildingElement for r in a.HasFillings or []), None)
        lista.append(
            {
                "globalid": a.GlobalId,
                "plirosi": None if plirosi is None else {"klasi": plirosi.is_a(), "globalid": plirosi.GlobalId},
                "apo_cm": _cm(apo),
                "eos_cm": _cm(eos),
                "platos_cm": _cm(eos) - _cm(apo),
                "podia_cm": _cm(float(v[:, 2].min()) - dapedo),
                "anw_cm": _cm(float(v[:, 2].max()) - dapedo),
            }
        )
    return sorted(lista, key=lambda a: (a["apo_cm"], a["globalid"]))


def _exoplismos(f: Any, rythmiseis: Any, pl: _Plevra, vathos: float, dapedo: float) -> list[dict[str, Any]]:
    lista = []
    for klasi in EXOPLISMOS:
        for e in sorted(f.by_type(klasi), key=lambda x: x.GlobalId):
            v = _koryfes(rythmiseis, e)
            if v is None:
                continue
            d = pl.apostasi(v)
            if d.max() < -ZONI_EXOPLISMOU or d.min() > vathos:
                continue
            x = float(pl.x(v).mean())
            if not 0.0 <= x <= pl.mikos:
                continue
            z = float(v[:, 2].max()) if klasi == "IfcSanitaryTerminal" else float(v[:, 2].mean())
            lista.append(
                {
                    "globalid": e.GlobalId,
                    "klasi": e.is_a(),
                    "onoma": e.Name,
                    "x_cm": _cm(x),
                    "ypsos_cm": _cm(z - dapedo),
                }
            )
    return sorted(lista, key=lambda e: (e["x_cm"], e["globalid"]))


def _alysida(mikos: float, anoigmata: list[dict[str, Any]]) -> list[int]:
    simeia = sorted({0, _cm(mikos), *(a["apo_cm"] for a in anoigmata), *(a["eos_cm"] for a in anoigmata)})
    return [b - a for a, b in pairwise(simeia)]


def _diastasi(z: Zichnos, a: tuple[float, float], b: tuple[float, float], keimeno: str, katheti: bool) -> None:
    """Διάσταση ISO 129-1: γραμμή, λοξές απολήξεις 45°, κείμενο στη μέση."""
    t = 0.0012 * z.klimaka  # 1,2 mm στο χαρτί
    z.akmes.append((LAYER_DIASTASEON, LineString((a, b))))
    for p in (a, b):
        z.akmes.append((LAYER_DIASTASEON, LineString(((p[0] - t, p[1] - t), (p[0] + t, p[1] + t)))))
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    thesi = (mx + t, my) if katheti else (mx, my + t)
    z.keimena.append((LAYER_DIASTASEON, round(thesi[0], 6), round(thesi[1], 6), keimeno))


def _simeioseis(
    pl: _Plevra, dapedo: float, ypsos: float, anoigmata: list[dict[str, Any]], exo: list[dict[str, Any]]
) -> Callable[[Zichnos], None]:
    def zografise(z: Zichnos) -> None:
        apostasi = 0.008 * z.klimaka  # 8 mm στο χαρτί ανά σειρά διαστάσεων
        y1, y2 = dapedo - apostasi, dapedo - 2 * apostasi
        x = 0.0
        for d in _alysida(pl.mikos, anoigmata):
            _diastasi(z, (round(x, 6), y1), (round(x + d / 100, 6), y1), str(d), katheti=False)
            x += d / 100
        _diastasi(z, (0.0, y2), (round(_cm(pl.mikos) / 100, 6), y2), str(_cm(pl.mikos)), katheti=False)
        xk = round(pl.mikos + apostasi, 6)
        stathmes = sorted({0, _cm(ypsos), *(a["podia_cm"] for a in anoigmata), *(a["anw_cm"] for a in anoigmata)})
        stathmes = [s for s in stathmes if 0 <= s <= _cm(ypsos)]
        for a, b in pairwise(stathmes):
            _diastasi(z, (xk, round(dapedo + a / 100, 6)), (xk, round(dapedo + b / 100, 6)), str(b - a), katheti=True)
        plevra = 0.05
        for e in exo:
            ex, ey = e["x_cm"] / 100, dapedo + e["ypsos_cm"] / 100
            tetragono = [(ex - plevra, ey - plevra), (ex + plevra, ey - plevra), (ex + plevra, ey + plevra)]
            tetragono += [(ex - plevra, ey + plevra), (ex - plevra, ey - plevra)]
            z.akmes.append((LAYER_EXOPLISMOU, LineString([(round(p, 6), round(q, 6)) for p, q in tetragono])))
            z.keimena.append(
                (LAYER_EXOPLISMOU, round(ex + 2 * plevra, 6), round(ey, 6), f"{e['klasi'][3:]} h={e['ypsos_cm']}")
            )

    return zografise


def exagogi(
    ifc: Path,
    xoros: str,
    klimaka: int = KLIMAKA,
    vathos: float = VATHOS,
    anatheorisi: str = ANATHEORISI_PROEPILOGI,
) -> Apotelesma:
    """Τα τέσσερα αναπτύγματα του χώρου. FileNotFoundError / ValueError για λάθη εισόδου."""
    if not 0.0 < vathos <= 0.5:
        raise ValueError("το βάθος πρέπει να είναι > 0 και ≤ 0,5 μ.")
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    try:
        f = ifcopenshell.open(str(ifc))
    except (RuntimeError, ifcopenshell.Error) as ex:
        raise ValueError(f"το IFC δεν διαβάζεται: {ifc} ({ex})") from ex
    sp = vres_xoro(f, xoros)
    geom: Any = ifcopenshell.geom
    rythmiseis = geom.settings()
    rythmiseis.set("use-world-coords", True)
    koryfes = _koryfes(rythmiseis, sp)
    if koryfes is None:
        raise ValueError(f"ο χώρος {sp.GlobalId} δεν έχει γεωμετρία")
    dapedo, orofi = float(koryfes[:, 2].min()), float(koryfes[:, 2].max())
    zeygi, orthogonios = plevres(koryfes)
    onoma = _ekatharisi(sp.Name or sp.GlobalId)
    anafores: list[dict[str, Any]] = []
    if not orthogonios:
        anafores.append(
            {
                "kodikos": "XOROS-OXI-ORTHOGONIOS",
                "keimeno": "Η κάτοψη του χώρου δεν είναι ορθογώνια: οι όψεις Α–Δ ακολουθούν το ελάχιστο περιστραμμένο "
                "ορθογώνιο και δεν δείχνουν τις εσοχές.",
            }
        )
    opseis: list[dict[str, Any]] = []
    sxedia: dict[str, bytes] = {}
    for i, (p0, p1) in enumerate(zeygi):
        pl = _plevra(i, p0, p1)
        anoigmata = _anoigmata(f, rythmiseis, pl, vathos, dapedo)
        exo = _exoplismos(f, rythmiseis, pl, vathos, dapedo)
        orismos = pl.orismos(f"{onoma}_{pl.kodikos}", vathos, klimaka, dapedo)
        tom = tome(
            ifc, orismos, anatheorisi=anatheorisi, simeioseis=_simeioseis(pl, dapedo, orofi - dapedo, anoigmata, exo)
        )
        basi = f"anaptygma_{onoma}_{pl.kodikos}"
        arxeia = {}
        for kat, periexomeno in (("dxf", tom.dxf), ("svg", tom.svg)):
            sxedia[f"{basi}.{kat}"] = periexomeno
            arxeia[kat] = {
                "onoma": f"{basi}.{kat}",
                "bytes": len(periexomeno),
                "sha256": hashlib.sha256(periexomeno).hexdigest(),
            }
        opseis.append(
            {
                "onoma": pl.onoma,
                "kodikos": pl.kodikos,
                "mikos_cm": _cm(pl.mikos),
                "orismos": orismos.se_dict(),
                "arxeia": arxeia,
                "tomi_sha256": tom.sha256,
                "stoixeia": {k: tom.dedomena["stoixeia"][k]["layer"] for k in sorted(tom.dedomena["stoixeia"])},
                "alysida_cm": _alysida(pl.mikos, anoigmata),
                "anoigmata": anoigmata,
                "exoplismos": exo,
            }
        )
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": pigi_bytes(ifc.read_bytes(), ifc.name),
        "xoros": {
            "globalid": sp.GlobalId,
            "onoma": sp.Name,
            "dapedo_m": round(dapedo, 6),
            "ypsos_cm": _cm(orofi - dapedo),
            "orthogonios": orthogonios,
        },
        "katastasi": {"kodikos": KATASTASI, "anatheorisi": anatheorisi},
        "klimaka": klimaka,
        "vathos_m": vathos,
        "opseis": opseis,
        "anafores": anafores,
    }
    evrimata = epikyrosi(dedomena)
    if evrimata:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(evrimata[:5]))
    return Apotelesma(onoma, dedomena, sxedia)


def grapse(ap: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει τα DXF / SVG, το JSON και το .sha256 (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena = []
    for onoma in sorted(ap.sxedia):
        (fakelos / onoma).write_bytes(ap.sxedia[onoma])
        grammena.append(fakelos / onoma)
    arxeio_json = fakelos / f"{ap.basi}.json"
    arxeio_json.write_bytes(ap.json)
    sha = fakelos / f"{ap.basi}.json.sha256"
    sha.write_bytes(f"{ap.sha256}  {arxeio_json.name}\n".encode("ascii"))
    return [*grammena, arxeio_json, sha]
