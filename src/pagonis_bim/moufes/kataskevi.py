# mypy: disallow-untyped-calls=False
"""ΜΟΥΦ-01 κατασκευή: γωνίες, θύρες, οπές και μούφες διέλευσης σε ΝΕΟ IFC (#249, #85).

Η είσοδος μόνο διαβάζεται· το αποτέλεσμα γράφεται σε νέο αρχείο (ποτέ πάνω στην είσοδο). Ό,τι φτιάχνεται:

* ``IfcPipeFitting`` BEND (ή JUNCTION για διακλάδωση) σε κάθε αλλαγή διεύθυνσης δύο σωλήνων, με διατομή
  ``συντελεστής × διάμετρος`` (παράμετρος στο ``parametroi.json``).
* ``IfcDistributionPort`` + ``IfcRelConnectsPorts``: σωλήνας → γωνία → σωλήνας, σωλήνας → τερματικό (σχάρα / σιφώνι),
  όλα μέσα σε ``IfcDistributionSystem`` (STORMWATER αν δεν υπάρχει ήδη σύστημα).
* ``IfcOpeningElement`` + ``IfcRelVoidsElement`` και μούφα διέλευσης (``IfcPipeFitting``, Pset με σημείωση
  πυροφραγής: μόνο πληροφορία) σε κάθε διέλευση σωλήνα μέσα από πλάκα ή τοίχο που δεν έχει ήδη οπή.

Επαναλήψιμο: δεύτερο τρέξιμο στο αποτέλεσμα δεν προσθέτει τίποτα. Τα GlobalId των νέων στοιχείων προκύπτουν
από τα GlobalId των σωλήνων (ντετερμινιστικά).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.system
import ifcopenshell.guid
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.system
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray

from ..plegma import plegmata as plegmata_ifc
from .elegxos import (
    _KLASEIS_PLAKAS_TOIXOU,
    Solinas,
    _axonas,
    _kouti,
    _r,
    _systima,
    _tomi_solina,
    einai_moufa,
    parametroi_arxeiou,
)

PROSARMOGEAS = "pagonis_bim.moufes.kataskevi 1.0"
ARXEIO = "moufes_kataskevi.json"
_TRIGONA = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip
_KLASEIS_TERMATIKON = ("IfcFlowTerminal",)


def _gid(*klidi: str) -> str:
    return str(ifcopenshell.guid.compress(hashlib.md5("|".join(klidi).encode("utf-8")).hexdigest()))


def _kouti_apo_axona(
    a: NDArray[np.float64], b: NDArray[np.float64], w: NDArray[np.float64], n: NDArray[np.float64], h: float
) -> list[tuple[float, float, float]]:
    """8 κορυφές «κουτιού» γύρω από τον άξονα a→b με μισό πλάτος h."""
    pts: list[tuple[float, float, float]] = []
    for p in (a, b):
        for dw, dn in ((-h, -h), (h, -h), (h, h), (-h, h)):
            q = p + w * dw + n * dn
            pts.append((float(q[0]), float(q[1]), float(q[2])))
    return pts


class _Kataskeuastis:
    def __init__(self, f: Any) -> None:
        self.f = f
        self.klimaka = float(uun.calculate_unit_scale(f))
        self.soma = next(
            (
                c
                for c in f.by_type("IfcGeometricRepresentationSubContext")
                if c.ContextIdentifier == "Body" and c.TargetView == "MODEL_VIEW"
            ),
            None,
        )
        if self.soma is None:
            raise ValueError("το IFC δεν έχει περιεχόμενο γεωμετρίας Body / MODEL_VIEW")
        self.systima: Any | None = None

    def _p(self, x: NDArray[np.float64] | tuple[float, ...]) -> tuple[float, ...]:
        return tuple(float(c) / self.klimaka for c in x)

    def thyra(self, e: Any, thesi: NDArray[np.float64], dieythynsi: str, onoma: str, gid: str) -> Any:
        f = self.f
        th = f.create_entity(
            "IfcDistributionPort",
            GlobalId=gid,
            Name=onoma,
            FlowDirection=dieythynsi,
            ObjectPlacement=f.create_entity(
                "IfcLocalPlacement",
                RelativePlacement=f.create_entity(
                    "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=self._p(thesi))
                ),
            ),
        )
        ifcopenshell.api.system.assign_port(f, element=e, port=th)
        return th

    def yparxousa_thyra(self, e: Any, thesi: NDArray[np.float64], anoxi: float) -> Any | None:
        """Θύρα του στοιχείου που ήδη βρίσκεται (≤ ανοχή) στη θέση· για να μη διπλασιάζονται στο δεύτερο τρέξιμο."""
        for p in ifcopenshell.util.system.get_ports(e):
            if p.ObjectPlacement is None:
                continue
            z = np.asarray(ifcopenshell.util.placement.get_local_placement(p.ObjectPlacement)[:3, 3]) * self.klimaka
            if float(np.linalg.norm(z - thesi)) <= anoxi:
                return p
        return None

    def stoixeio(
        self, klasi: str, onoma: str, gid: str, koutia: list[list[tuple[float, float, float]]], orofos: Any, **kw: Any
    ) -> Any:
        f = self.f
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma, **kw)
        e.GlobalId = gid
        if orofos is not None and klasi != "IfcOpeningElement":
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=False)
        v: list[tuple[float, ...]] = []
        tri: list[tuple[int, int, int]] = []
        for k in koutia:
            b = len(v)
            v.extend(self._p(x) for x in k)
            tri.extend((b + x + 1, b + y + 1, b + z + 1) for x, y, z in _TRIGONA)
        fs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
            Closed=True,
            CoordIndex=tri,
        )
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=self.soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    def vale_se_systima(self, stoixeia: list[Any], onoma: str) -> None:
        if self.systima is None:
            self.systima = ifcopenshell.api.system.add_system(self.f, ifc_class="IfcDistributionSystem")
            self.systima.Name = onoma
            self.systima.GlobalId = _gid("systima", onoma)
            self.systima.PredefinedType = "STORMWATER"
        nea = [e for e in stoixeia if _systima(e) is None]
        if nea:
            ifcopenshell.api.system.assign_system(self.f, products=nea, system=self.systima)


def _akra(s: Solinas) -> list[tuple[str, NDArray[np.float64]]]:
    return [("a", s.a), ("b", s.b)]


def _syndedemeni(thyra: Any) -> bool:
    return bool(thyra.ConnectedTo or thyra.ConnectedFrom)


def _thyra_akrou(
    k: _Kataskeuastis, e: Any, akro: str, thesi: NDArray[np.float64], cache: dict[tuple[int, str], Any]
) -> Any:
    """Η θύρα του άκρου (a = άνω → SINK, b = κάτω → SOURCE)· φτιάχνεται αν λείπει."""
    kleidi = (e.id(), akro)
    if kleidi not in cache:
        yparxousa = k.yparxousa_thyra(e, thesi, 0.005)
        if yparxousa is not None:
            cache[kleidi] = yparxousa
            return yparxousa
        dieythynsi = "SINK" if akro == "a" else "SOURCE"
        cache[kleidi] = k.thyra(e, thesi, dieythynsi, dieythynsi, _gid("thyra", str(e.GlobalId), akro))
    return cache[kleidi]


def kataskeui(ifc_eisodos: Path, ifc_exodos: Path) -> dict[str, Any]:
    """Γράφει στο ``ifc_exodos`` το IFC με τα νέα στοιχεία· επιστρέφει την αναφορά (λεξικό)."""
    if ifc_exodos.exists() and ifc_exodos.samefile(ifc_eisodos):
        raise ValueError("η έξοδος θα έγραφε πάνω στο IFC εισόδου")
    par = parametroi_arxeiou()
    syntel = float(par["syntelestis_megalyteris_diatomis"]["timi"])
    anoxi_syn = float(par["anoxi_syndesis_m"]["timi"])
    elax_gonia = float(par["elaxisti_gonia_moires"]["timi"])
    diazoma = float(par["diazoma_opis_m"]["timi"])
    pachos = float(par["pachos_moufas_m"]["timi"])
    lexeis = [str(x) for x in par["lexeis_moufas"]["timi"]]
    anoxi_epafis = float(par["anoxi_epafis_m"]["timi"])

    f = ifcopenshell.open(str(ifc_eisodos))
    megisto_id = max((e.id() for e in f), default=0)
    k = _Kataskeuastis(f)
    gid = lambda e: str(e.GlobalId)  # noqa: E731
    sola: list[Any] = sorted(f.by_type("IfcPipeSegment"), key=gid)
    exartimata: list[Any] = sorted(f.by_type("IfcPipeFitting"), key=gid)
    termatika: list[Any] = sorted((e for c in _KLASEIS_TERMATIKON for e in f.by_type(c)), key=gid)
    gonoi: list[Any] = sorted((e for c in _KLASEIS_PLAKAS_TOIXOU for e in f.by_type(c)), key=gid)
    anoigmata: list[Any] = sorted(f.by_type("IfcOpeningElement"), key=gid)
    pl = plegmata_ifc(f, [*sola, *exartimata, *termatika, *gonoi, *anoigmata])

    solines: list[Solinas] = []
    for e in sola:
        s = _axonas(e, *pl[e.id()]) if e.id() in pl else None
        if s is not None:
            solines.append(s)
    systima = "Όμβρια"
    k.systima = next(
        (
            r.RelatingGroup
            for s in solines
            for r in (s.e.HasAssignments or [])
            if r.is_a("IfcRelAssignsToGroup") and r.RelatingGroup.is_a("IfcDistributionSystem")
        ),
        None,
    )
    orofos_apo = lambda e: ifcopenshell.util.element.get_container(e)  # noqa: E731
    thyres: dict[tuple[int, str], Any] = {}
    nea: list[Any] = []
    gonies: list[dict[str, Any]] = []
    syndeseis = 0
    termatika_syndedemena = 0

    # γωνίες / διακλαδώσεις και ευθείες συνδέσεις
    for i, sa in enumerate(solines):
        for sb in solines[i + 1 :]:
            for na, pa in _akra(sa):
                for nb, pb in _akra(sb):
                    apo = float(np.linalg.norm(pa - pb))
                    if apo > max(anoxi_syn, 0.0):
                        continue
                    ta = _thyra_akrou(k, sa.e, na, pa, thyres)
                    tb = _thyra_akrou(k, sb.e, nb, pb, thyres)
                    if _syndedemeni(ta) or _syndedemeni(tb):
                        continue
                    gonia = float(np.degrees(np.arccos(min(1.0, abs(float(sa.u @ sb.u))))))
                    if gonia < elax_gonia:
                        ifcopenshell.api.system.connect_port(f, port1=ta, port2=tb, direction="NOTDEFINED")
                        syndeseis += 1
                        continue
                    kentro = (pa + pb) / 2.0
                    d = max(sa.d, sb.d) * syntel
                    u = sa.u
                    w = np.cross(u, sb.u)
                    w = w / np.linalg.norm(w) if np.linalg.norm(w) > 1e-9 else sa.w
                    n = np.cross(u, w)
                    kleidi = f"{gid(sa.e)}|{gid(sb.e)}"
                    fit = k.stoixeio(
                        "IfcPipeFitting",
                        f"Γωνία {_r(gonia, 1)}°",
                        _gid("gonia", kleidi, na, nb),
                        [_kouti_apo_axona(kentro - u * d / 2, kentro + u * d / 2, w, n, d / 2)],
                        orofos_apo(sa.e),
                        predefined_type="BEND",
                    )
                    t1 = k.thyra(fit, kentro, "SINK", "SINK", _gid("thyra", gid(fit), "1"))
                    t2 = k.thyra(fit, kentro, "SOURCE", "SOURCE", _gid("thyra", gid(fit), "2"))
                    ifcopenshell.api.system.connect_port(f, port1=ta, port2=t1, direction="NOTDEFINED")
                    ifcopenshell.api.system.connect_port(f, port1=tb, port2=t2, direction="NOTDEFINED")
                    nea.append(fit)
                    gonies.append(
                        {
                            "global_id": gid(fit),
                            "solines": [gid(sa.e), gid(sb.e)],
                            "gonia_moires": _r(gonia, 1),
                            "diametros_m": _r(d),
                            "diametros_solina_m": _r(max(sa.d, sb.d)),
                        }
                    )

    # σωλήνας → τερματικό (σχάρα / σιφώνι)
    for t in termatika:
        if t.id() not in pl:
            continue
        kt = _kouti(pl[t.id()][0])
        for s in solines:
            for na, pa in _akra(s):
                if np.all(pa >= kt[0] - anoxi_syn) and np.all(pa <= kt[1] + anoxi_syn):
                    ts = _thyra_akrou(k, s.e, na, pa, thyres)
                    if _syndedemeni(ts):
                        continue
                    tt = k.yparxousa_thyra(t, pa, anoxi_syn) or k.thyra(
                        t, pa, "SOURCE" if na == "a" else "SINK", "Θύρα", _gid("thyra", gid(t), gid(s.e), na)
                    )
                    ifcopenshell.api.system.connect_port(f, port1=ts, port2=tt, direction="NOTDEFINED")
                    termatika_syndedemena += 1

    # οπές και μούφες διέλευσης
    kouta_anoigmaton = [_kouti(pl[o.id()][0]) for o in anoigmata if o.id() in pl]
    kouta_moufon = [_kouti(pl[m.id()][0]) for m in exartimata if einai_moufa(m, lexeis) and m.id() in pl]
    dielefseis: list[dict[str, Any]] = []
    for s in solines:
        # #315: πολυγωνικός σωλήνας ελέγχεται ανά πραγματικό σκέλος, όχι με την ευθεία άκρο-σε-άκρο
        skelh = [Solinas(s.e, x.a, x.b, x.w, x.n, x.d, s.korifes) for x in s.extra.get("skelh", [])] or [s]
        for i, sk in enumerate(skelh):
            for g in gonoi:
                if g.id() not in pl or not _tomi_solina(sk, *pl[g.id()]):
                    continue
                kg = _kouti(pl[g.id()][0])
                # τμήμα του άξονα μέσα στο κουτί του οικοδομικού στοιχείου
                ts, te = _tmima_mesa(sk.a, sk.b, kg)
                if ts is None or te is None:
                    continue
                p0, p1 = sk.a + (sk.b - sk.a) * ts, sk.a + (sk.b - sk.a) * te
                kentro = (p0 + p1) / 2
                if any(
                    np.all(kentro >= q[0] - anoxi_epafis) and np.all(kentro <= q[1] + anoxi_epafis)
                    for q in kouta_anoigmaton
                ):
                    continue
                h_opis = sk.d / 2 + pachos + diazoma
                h_moufas = sk.d / 2 + pachos
                # #358: το GlobalId μένει σταθερό στον ευθύ σωλήνα (ένα σκέλος)· το str(i)
                # μπαίνει μόνο όταν υπάρχουν πολλά σκέλη, για να μη χάνεται η σύνδεση με BCF/ευρήματα.
                skelos_id = (str(i),) if len(skelh) > 1 else ()
                opi = k.stoixeio(
                    "IfcOpeningElement",
                    f"Οπή διέλευσης {gid(s.e)[:8]}",
                    _gid("opi", gid(s.e), gid(g), *skelos_id),
                    [_kouti_apo_axona(p0, p1, sk.w, sk.n, h_opis)],
                    None,
                    predefined_type="OPENING",
                )
                ifcopenshell.api.feature.add_feature(f, feature=opi, element=g)
                moufa = k.stoixeio(
                    "IfcPipeFitting",
                    "Μούφα διέλευσης",
                    _gid("moufa", gid(s.e), gid(g), *skelos_id),
                    [_kouti_apo_axona(p0, p1, sk.w, sk.n, h_moufas)],
                    orofos_apo(s.e),
                    predefined_type="NOTDEFINED",
                )
                moufa.ObjectType = "Μούφα διέλευσης"
                pyr = _pyrasfaleia_ifc(g)
                pset = ifcopenshell.api.pset.add_pset(f, product=moufa, name="Pagonis_MoufaDielefsis")
                ifcopenshell.api.pset.edit_pset(
                    f,
                    pset=pset,
                    properties={
                        "DiametrosSolina_m": _r(sk.d),
                        "KenoOpis_m": _r(diazoma),
                        "Gonas": f"{g.is_a()} {g.Name or ''}".strip(),
                        "PyrasfaleiaSimeiosi": (
                            "πληροφορία μόνο· δεν ελέγχεται: "
                            + (
                                f"βαθμός πυραντίστασης οικοδομικού στοιχείου {pyr}"
                                if pyr
                                else "δεν έχει δηλωθεί βαθμός"
                            )
                        ),
                    },
                )
                nea.extend([opi, moufa])
                dielefseis.append(
                    {
                        "solinas": gid(s.e),
                        "gonas": gid(g),
                        "klasi_gonea": g.is_a(),
                        "opi": gid(opi),
                        "moufa": gid(moufa),
                        "mikos_dielefsis_m": _r(float(np.linalg.norm(p1 - p0))),
                    }
                )
                kouta_anoigmaton.append(_kouti(np.array(_kouti_apo_axona(p0, p1, sk.w, sk.n, h_opis))))
                kouta_moufon.append(_kouti(np.array(_kouti_apo_axona(p0, p1, sk.w, sk.n, h_moufas))))

    if nea or syndeseis or termatika_syndedemena:
        k.vale_se_systima([*(s.e for s in solines), *(e for e in nea if e.is_a("IfcPipeFitting")), *termatika], systima)
    for e in f:  # ντετερμινιστικά GlobalId και σταθερή χρονοσφραγίδα: ίδια bytes σε κάθε τρέξιμο
        if e.id() > megisto_id and hasattr(e, "GlobalId"):
            e.GlobalId = _gid(e.is_a(), str(e.id()))
    ifc_exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(ifc_exodos))
    return {
        "ekdosi_sxhmatos": 1,
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"onoma": ifc_eisodos.name, "sha256": _sha(ifc_eisodos)},
        "exodos": {"onoma": ifc_exodos.name, "sha256": _sha(ifc_exodos)},
        "synolo": {
            "gonies": len(gonies),
            "efthies_syndeseis": syndeseis,
            "termatika_syndedemena": termatika_syndedemena,
            "opes": len(dielefseis),
            "moufes": len(dielefseis),
        },
        "gonies": gonies,
        "dielefseis": dielefseis,
    }


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _pyrasfaleia_ifc(host: Any) -> str | None:
    for pset in ifcopenshell.util.element.get_psets(host).values():
        x = pset.get("FireRating")
        if x:
            return str(x)
    return None


def _tmima_mesa(
    a: NDArray[np.float64], b: NDArray[np.float64], kouti: tuple[NDArray[np.float64], NDArray[np.float64]]
) -> tuple[float | None, float | None]:
    """Παράμετροι t∈[0,1] του τμήματος a→b μέσα στο κουτί (slab method)."""
    d = b - a
    t0, t1 = 0.0, 1.0
    for i in range(3):
        if abs(float(d[i])) < 1e-12:
            if a[i] < kouti[0][i] or a[i] > kouti[1][i]:
                return None, None
            continue
        u0, u1 = (kouti[0][i] - a[i]) / d[i], (kouti[1][i] - a[i]) / d[i]
        t0, t1 = max(t0, min(u0, u1)), min(t1, max(u0, u1))
        if t0 > t1:
            return None, None
    return t0, t1


def grapse_anafora(anafora: dict[str, Any], fakelos: Path) -> Path:
    fakelos.mkdir(parents=True, exist_ok=True)
    q = fakelos / ARXEIO
    q.write_bytes((json.dumps(anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8"))
    return q
