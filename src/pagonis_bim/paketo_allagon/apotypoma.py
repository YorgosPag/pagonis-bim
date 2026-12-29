"""Γρήγορο αποτύπωμα κάθε στοιχείου ενός IFC, με κλειδί τον GlobalId (ADR-0026).

Διαβάζεται ό,τι γράφει το ίδιο το αρχείο, χωρίς υπολογισμό στερεών: τα τρίγωνα (IfcTriangulatedFaceSet) στη θέση τους
στον κόσμο, στρογγυλεμένα σε χιλιοστά, και κάθε άλλο σχήμα ως περιγραφή. Σειρά κορυφών, σειρά τριγώνων και αριθμοί
γραμμών του STEP δεν μετρούν. Αποτύπωμα που διαφέρει ενώ το σχήμα είναι ίδιο μεγαλώνει μόνο το πακέτο· το αντίθετο θα
έκρυβε αλλαγή.

Το αποτύπωμα του παλιού IFC κρατιέται σε αρχείο με όνομα το sha256 του IFC, ώστε να μη διαβάζεται ξανά.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray

from ..glb_arthroseis import arthroseis_ifc
from ..glb_arthroseis.arthroseis import PSET as PSET_ARTHROSIS

MORFI = 2  # αλλάζει όταν αλλάζει ο τρόπος που βγαίνει το αποτύπωμα: τα παλιά αρχεία της αποθήκης δεν ισχύουν πια
EIDI = ("geometria", "idiotites", "yliko")
# Αύξων αριθμός που γράφει κάθε εξαγωγή: αλλάζει χωρίς να έχει αλλάξει το στοιχείο.
AGNOOUNTAI: tuple[str, ...] = ("Αύξων_εξαγωγής",)
TELOS_STEP = b"END-ISO-10303-21;"
_TAYTOTITA = ("GlobalId", "OwnerHistory")
_GNORISMATA = ("Name", "ObjectType", "PredefinedType", "Tag", "Description")
_FILTRO = frozenset({"IfcProduct", "IfcElement", "IfcMember", "IfcShadingDevice", "IfcDoor", "IfcWindow", "IfcSpace"})
_KINOUMENA = ("IfcDoor", "IfcWindow", "IfcShadingDevice", "IfcMember")
_DEKADIKA_KINISIS = 4  # μέτρα και μοίρες στα πεδία κίνησης: 0,1 χιλ., ώστε ο θόρυβος της εξαγωγής να μη γράφεται αλλαγή


@dataclass(frozen=True)
class Apotypomata:
    """sha256 του IFC και, ανά GlobalId, `[γεωμετρία, ιδιότητες, υλικό, κλάση, όροφος, όνομα, διαδρομή, ρολό]`.
    Ρολό: το GlobalId του ρολού στο οποίο ανήκει το μέρος, ή None."""

    sha256: str
    stoixeia: dict[str, list[str | None]]


def sha_arxeiou(arxeio: Path) -> str:
    h = hashlib.sha256()
    with arxeio.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def diavase(arxeio: Path) -> Any:
    """Ανοίγει το IFC. Αρχείο που κόπηκε στη μέση (δεν τελειώνει όπως ορίζει το ISO 10303-21) είναι σφάλμα."""
    if not arxeio.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {arxeio}")
    with arxeio.open("rb") as f:
        f.seek(max(0, arxeio.stat().st_size - 256))
        if TELOS_STEP not in f.read():
            raise ValueError(f"το IFC είναι κομμένο, λείπει το τέλος του: {arxeio}")
    return ifcopenshell.open(str(arxeio))


def _h(*meri: bytes) -> str:
    h = hashlib.sha256()
    for m in meri:
        h.update(len(m).to_bytes(8, "little"))
        h.update(m)
    return h.hexdigest()[:32]


KENO_SXIMA = _h()  # γεωμετρία στοιχείου χωρίς σχήμα και χωρίς ανοίγματα


def plegma(korifes: NDArray[np.float64], trigona: NDArray[np.int64]) -> bytes:
    """Ίδιο πλέγμα → ίδια bytes, σε όποια σειρά κι αν γράφονται κορυφές και τρίγωνα. Η φορά κάθε τριγώνου μετρά."""
    k, antistoixia = np.unique(np.rint(korifes).astype(np.int64), axis=0, return_inverse=True)
    t = antistoixia.reshape(-1)[trigona]
    proto = t.argmin(axis=1)
    t = np.stack([t[np.arange(len(t)), (proto + i) % 3] for i in range(3)], axis=1)
    return k.tobytes() + t[np.lexsort((t[:, 2], t[:, 1], t[:, 0]))].tobytes()


class Ypomontelo:
    """Το ίδιο IFC, αλλά οι κατάλογοι στοιχείων δίνουν μόνο όσα ζητήθηκαν."""

    def __init__(self, f: Any, gids: Collection[str]) -> None:
        self._f, self._gids = f, gids

    def by_type(self, typos: str, *a: Any) -> list[Any]:
        r = self._f.by_type(typos, *a)
        return [e for e in r if e.GlobalId in self._gids] if typos in _FILTRO else list(r)

    def __getattr__(self, onoma: str) -> Any:
        return getattr(self._f, onoma)


def _stroggyla(v: Any) -> Any:
    if isinstance(v, float):
        return round(v, _DEKADIKA_KINISIS) + 0.0
    if isinstance(v, dict):
        return {k: _stroggyla(x) for k, x in v.items()}
    return [_stroggyla(x) for x in v] if isinstance(v, (list, tuple)) else v


def kinisi(f: Any) -> dict[str, str]:
    """GlobalId → τα πεδία κίνησης που θα έγραφε το 3D στο στοιχείο (`glb-arthroseis`), ως κείμενο.

    Ένα φυλλαράκι παίρνει την άρθρωση από την κουρτίνα του και τις διαστάσεις από τον τύπο του ρολού: αλλάζει η εικόνα
    του χωρίς να αλλάξει τίποτα γραμμένο στο ίδιο."""
    me_arthrosi = {
        x
        for p in f.by_type("IfcPropertySet")
        if p.Name == PSET_ARTHROSIS
        for x in (
            *(e for r in p.DefinesOccurrence or () for e in r.RelatedObjects),
            *(e for t in p.DefinesType or () for r in t.Types or () for e in r.RelatedObjects),
        )
    }
    ypopsifia = {e.GlobalId for k in _KINOUMENA for e in f.by_type(k)}
    ypopsifia |= {m.GlobalId for e in me_arthrosi for m in (e, *uel.get_decomposition(e))}
    return {
        g: json.dumps(_stroggyla(d), sort_keys=True, ensure_ascii=False)
        for g, d in arthroseis_ifc(Ypomontelo(f, ypopsifia)).items()
    }


def _rolo(e: Any) -> str | None:
    """Το ρολό του μέρους: ο πιο πάνω συνεχόμενος πρόγονος IfcShadingDevice. Η σελίδα το κινεί ως ένα σύνολο."""
    if not e.is_a("IfcShadingDevice"):
        return None
    x: Any = e
    while x is not None and x.is_a("IfcShadingDevice"):
        e, x = x, uel.get_aggregate(x)
    return str(e.GlobalId)


class _Anagnosi:
    """Αποτυπώματα οντοτήτων ενός IFC, με μνήμη ανά οντότητα: ίδιο υλικό ή ίδιος τύπος διαβάζεται μία φορά."""

    def __init__(self, f: Any, agnoountai: Iterable[str]) -> None:
        self.agnoountai = frozenset(agnoountai)
        self.mm = float(uun.calculate_unit_scale(f)) * 1000.0
        self.mnimi: dict[int, str] = {}
        self.theseis: dict[int, NDArray[np.float64]] = {}
        self.layers = {
            x.id(): str(a.Name) for a in f.by_type("IfcPresentationLayerAssignment") for x in a.AssignedItems
        }

    def ontotita(self, e: Any) -> str:
        """Ό,τι περιγράφει η οντότητα και όσα δείχνει, χωρίς GlobalId, ιστορικό και αριθμό γραμμής."""
        i = int(e.id())
        if i and i in self.mnimi:
            return self.mnimi[i]
        if e.is_a("IfcProperty") and e.Name in self.agnoountai:
            return ""
        meri = [
            self._timi(v, onoma == "HasProperties" or onoma == "Quantities")
            for onoma, v in ((e.attribute_name(n), e[n]) for n in range(len(e)))
            if onoma not in _TAYTOTITA
        ]
        s = _h(e.is_a().encode(), *(m.encode() for m in meri))
        if i:
            self.mnimi[i] = s
        return s

    def _timi(self, v: Any, xoris_seira: bool = False) -> str:
        if isinstance(v, ifcopenshell.entity_instance):
            return self.ontotita(v)
        if isinstance(v, (tuple, list)):
            meri = [self._timi(x) for x in v]
            return "(" + ",".join(sorted(meri) if xoris_seira else meri) + ")"
        return repr(round(v, 6) + 0.0) if isinstance(v, float) else repr(v)

    def thesi(self, p: Any) -> NDArray[np.float64]:
        """Ο πίνακας θέσης στον κόσμο. Όροφος και κτίριο υπολογίζονται μία φορά για όλα τα στοιχεία τους."""
        if p is None:
            return np.eye(4)
        if p.id() not in self.theseis:
            if p.is_a("IfcLocalPlacement"):
                topiki = np.asarray(upl.get_axis2placement(p.RelativePlacement), dtype=float)
                self.theseis[p.id()] = self.thesi(p.PlacementRelTo) @ topiki
            else:
                self.theseis[p.id()] = np.asarray(upl.get_local_placement(p), dtype=float)
        return self.theseis[p.id()]

    def geometria(self, e: Any) -> str:
        m = self.thesi(getattr(e, "ObjectPlacement", None))
        ana = getattr(e, "Representation", None)
        meri: list[bytes] = []
        for r in ana.Representations if ana else ():
            for it in r.Items:
                meri.append(self._sxima(it, m))
        for rel in getattr(e, "HasOpenings", None) or ():
            meri.append(self.geometria(rel.RelatedOpeningElement).encode())
        return _h(*sorted(meri))

    def _sxima(self, it: Any, m: NDArray[np.float64]) -> bytes:
        if it.is_a("IfcTriangulatedFaceSet"):
            k = np.asarray(it.Coordinates.CoordList, dtype=np.float64).reshape(-1, 3)
            t = np.asarray(it.CoordIndex, dtype=np.int64).reshape(-1, 3) - 1
            return plegma((k @ m[:3, :3].T + m[:3, 3]) * self.mm, t)
        return repr([round(float(x), 4) + 0.0 for x in m.reshape(-1)]).encode() + self.ontotita(it).encode()

    def idiotites(self, e: Any, kinisi: str = "") -> str:
        meri = [f"kinisi={kinisi}", *(f"{n}={getattr(e, n, None)!r}" for n in _GNORISMATA)]
        for rel in getattr(e, "IsDefinedBy", None) or ():
            if rel.is_a("IfcRelDefinesByProperties"):
                meri.append(self.ontotita(rel.RelatingPropertyDefinition))
        t = uel.get_type(e)
        if t is not None:
            meri.append(f"typos={t.Name!r}")
            meri += [self.ontotita(p) for p in t.HasPropertySets or ()]
        return _h(*(x.encode() for x in sorted(meri)))

    def yliko(self, e: Any) -> str:
        meri: list[str] = []
        y = uel.get_material(e, should_skip_usage=True)
        if y is not None:
            meri.append(self.ontotita(y))
            for x in uel.get_materials(e):
                meri += [
                    self.ontotita(r) for d in getattr(x, "HasRepresentation", None) or () for r in d.Representations
                ]
        ana = getattr(e, "Representation", None)
        for r in ana.Representations if ana else ():
            for x in (r, *r.Items):
                meri.append(self.layers.get(x.id(), ""))
            for it in r.Items:
                meri += [self.ontotita(s) for si in getattr(it, "StyledByItem", None) or () for s in si.Styles]
        return _h(*(x.encode() for x in sorted(meri)))


def _orofos(e: Any) -> str | None:
    x: Any = e
    while x is not None:
        if x.is_a("IfcBuildingStorey"):
            return str(x.Name) if x.Name else None
        x = uel.get_container(x, should_get_direct=True) or uel.get_aggregate(x)
    return None


def stoixeia(f: Any) -> list[Any]:
    """Τα στοιχεία που συγκρίνονται. Τα ανοίγματα όχι: η αλλαγή τους φαίνεται στον τοίχο που τρυπούν."""
    return [*(e for e in f.by_type("IfcElement") if not e.is_a("IfcFeatureElement")), *f.by_type("IfcSpace")]


def apotypomata(
    arxeio: Path, f: Any = None, *, apothiki: Path | None = None, agnoountai: Iterable[str] = AGNOOUNTAI
) -> Apotypomata:
    """Τα αποτυπώματα του IFC, από την αποθήκη αν υπάρχουν. `f`: το ίδιο αρχείο, όταν είναι ήδη ανοιχτό."""
    agnoountai, sha = tuple(sorted(agnoountai)), sha_arxeiou(arxeio)
    p = None if apothiki is None else Path(apothiki) / f"{sha}.json"
    if p is not None and p.is_file():
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("morfi") == MORFI and d.get("agnoountai") == list(agnoountai):
            return Apotypomata(sha, d["stoixeia"])
    f = diavase(arxeio) if f is None else f
    a, kin = _Anagnosi(f, agnoountai), kinisi(f)
    apo: dict[str, list[str | None]] = {}
    for e in stoixeia(f):
        gid = str(e.GlobalId)
        if gid in apo:
            raise ValueError(f"διπλός GlobalId στο {arxeio.name}: {gid}")
        diadromi = (uel.get_pset(e, "PGH_C4D") or {}).get("Διαδρομή_C4D")
        idiotites = a.idiotites(e, kin.get(gid, ""))
        apo[gid] = [a.geometria(e), idiotites, a.yliko(e), e.is_a(), _orofos(e), e.Name, diadromi, _rolo(e)]
    if p is not None:
        p.parent.mkdir(parents=True, exist_ok=True)
        prosorino = p.with_suffix(".tmp")
        d = {"morfi": MORFI, "agnoountai": list(agnoountai), "stoixeia": apo}
        prosorino.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
        prosorino.replace(p)
    return Apotypomata(sha, apo)
