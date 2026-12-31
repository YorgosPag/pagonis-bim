# mypy: disallow-untyped-calls=False
"""Τα παραμετρικά κουφώματα πάνω σε υπάρχον IFC: νέα γεωμετρία, ίδια στοιχεία (ADR-0035).

Κάθε κούφωμα μετριέται στο δικό του πλαίσιο (πλάτος και ύψος της κάσας, έξω πλευρά, φορά, θέση κουρτίνας, ύψος
χερουλιού), βγαίνουν οι παράμετροι και ο δημιουργός ξαναχτίζει κάθε μέρος. Τα στοιχεία μένουν τα ίδια: GlobalId,
όνομα, θέση, layer, υλικό, Pset, άρθρωση. Αλλάζει μόνο η αναπαράσταση «Body», που γίνεται ``IfcMappedItem`` ενός
κοινού ``IfcRepresentationMap``. Το αρχείο εισόδου μόνο διαβάζεται.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np

from .. import arthrosi_koina as ak
from ..glb_arthroseis.arthroseis import PSET as PSET_ARTHROSIS
from ..ifc_koina import guid_apo, sha256_arxeiou
from ..plegma import etoima_trigona, plegmata
from . import kataskevi as kt
from .elegxos import epikalypseis
from .geometria import Stereo

PSET = "PAG_KoufomaParametriko"
ERGALEIO = "koufoma-parametriko (ADR-0035)"
_NS = uuid.uuid5(uuid.NAMESPACE_URL, "pagonis-bim/koufoma-parametriko")
MERE_ROLOU = (kt.KOUTI, kt.AXONAS, kt.TYLIGMENO, kt.ODIGOS)
KLASI_TYPOU = {
    "IfcMember": "IfcMemberType",
    "IfcPlate": "IfcPlateType",
    "IfcShadingDevice": "IfcShadingDeviceType",
    "IfcDiscreteAccessory": "IfcDiscreteAccessoryType",
}


@dataclass
class Rythmiseis:
    seira: str = "aluplast_ideal_4000"
    seira_syromenou: str | None = None  # None = στα συρόμενα αλλάζει μόνο το ρολό: κάσα, φύλλα, υαλοπίνακες μένουν
    syromeno_vythisi: float = 0.0  # χιλ.: πόσο βυθίζεται στο δάπεδο η κάσα των συρόμενων
    syromeno_keno_odigou: float = 0.0  # χιλ.: ελάχιστο κενό κάσας συρόμενου και οδηγού ρολού
    syromeno_statero: tuple[tuple[str, str], ...] = ()  # (GlobalId, aristera | dexia): ποιο φύλλο μένει σταθερό
    syromeno_diairesi: str = "mesi"  # mesi | isa_tzamia: πού μπαίνει το κολονάκι στο σταθερό και συρόμενο
    rolo: str = "rolo_183x213"
    fyllaraki: str | None = "fyllaraki_alu_37_ax40"  # None = τα φυλλαράκια μένουν του μοντέλου
    onomata: str = "onomata"
    tzami_pachos: float | None = None
    tzami_synthesi: str | None = None  # π.χ. «4-12-4-12-4»· None = του καταλόγου για αυτό το πάχος
    vathos_koutiou: float | None = None  # None = του καταλόγου ρολού
    kourtina_sti_schismi: bool = False  # κουρτίνα και οδηγοί πάνε στη σχισμή του κουτιού· αλλιώς μένουν στη θέση τους
    kouti_mesa: tuple[tuple[str, float], ...] = ()  # (GlobalId, χιλ.): το κουτί αυτού του κουφώματος πιο μέσα
    mono: tuple[str, ...] = ()  # GlobalId κουφωμάτων· κενό = όλα
    stroggylema: float = 0.35  # μέτρηση που απέχει ως τόσο από ακέραιο χιλ. διαβάζεται ακέραια, αλλιώς στο μισό
    anoxi_onomastikou: float = 3.0  # δηλωμένο OverallWidth / Height που απέχει ως τόσο από το μετρημένο μένει


@dataclass
class Metrimeno:
    """Ένα κούφωμα του αρχείου με τις παραμέτρους του και το πλαίσιό του στον κόσμο (χιλ.)."""

    koufoma: Any
    p: kt.Parametroi
    M: Any  # 4×4, πλαίσιο κουφώματος → κόσμος
    y_kourtinas: float
    mere: dict[kt.Kleidi, list[Any]]
    fyllarakia: list[Any]  # από κάτω προς τα πάνω
    trigona_prin: int
    oikogeneia: str
    proeidopoiiseis: list[str] = field(default_factory=list)
    y_kourtinas_prin: float = 0.0


def _onomata(onoma: str) -> dict[str, Any]:
    if onoma.endswith(".json"):
        d: dict[str, Any] = json.loads(Path(onoma).read_text(encoding="utf-8"))
        return d
    return kt.fortose_katalogo(onoma)


def _plegmata(f: Any, stoixeia: list[Any]) -> dict[str, tuple[Any, Any]]:
    """GlobalId → (κορυφές στον κόσμο σε χιλ., τρίγωνα)."""
    etoima = etoima_trigona(f, stoixeia, xoris_anoigmata=True)
    alla = [e for e in stoixeia if e.id() not in etoima]
    ola = etoima | (plegmata(f, alla, nimata=1) if alla else {})
    return {f.by_id(i).GlobalId: (v * 1000.0, tr) for i, (v, tr) in ola.items() if len(v)}


def _dieuthynsi(v: Any) -> Any:
    """Η οριζόντια διεύθυνση του πλάτους: αυτή που δίνει το μικρότερο βάθος."""

    def vathos(th: float) -> float:
        d = v[:, 0] * -math.sin(th) + v[:, 1] * math.cos(th)
        return float(np.ptp(d))

    k = min((math.radians(i) for i in range(180)), key=vathos)
    for vima in (0.1, 0.01, 0.001):
        k = min((k + math.radians(j * vima) for j in range(-10, 11)), key=vathos)
    return np.array([math.cos(k), math.sin(k), 0.0])


def _oria(X: Any) -> tuple[Any, Any]:
    return X.min(0), X.max(0)


def metrise(
    w: Any, mere: list[tuple[str, Any]], pl: dict[str, tuple[Any, Any]], r: Rythmiseis
) -> tuple[Metrimeno | None, str]:
    """Παράμετροι ενός κουφώματος από τη σημερινή του γεωμετρία, ή ο λόγος που παραλείπεται."""
    ana: dict[str, list[Any]] = defaultdict(list)
    for eidos, e in mere:
        if e.GlobalId in pl:
            ana[eidos].append(e)
    if len(ana[kt.KASA]) != 1 or not 1 <= len(ana[kt.FYLLO]) <= 2:
        return None, f"κάσες {len(ana[kt.KASA])}, φύλλα {len(ana[kt.FYLLO])}"
    kasa, rolo = ana[kt.KASA][0], bool(ana[kt.KOUTI])
    v = pl[kasa.GlobalId][0]
    ux = _dieuthynsi(v)
    uy = np.array([-ux[1], ux[0], 0.0])

    def y_mesi(es: list[Any]) -> float:
        return float(np.mean([(pl[e.GlobalId][0] @ uy).mean() for e in es]))

    # έξω = η πλευρά του ρολού· χωρίς ρολό, η αντίθετη από το χερούλι, αλλιώς από το πηχάκι
    if ana[kt.TERMATIKO] or ana[kt.ODIGOS]:
        d = y_mesi([kasa]) - y_mesi(ana[kt.TERMATIKO] or ana[kt.ODIGOS])
    elif ana[kt.XEROULI] or ana[kt.PICHAKI]:
        d = y_mesi(ana[kt.XEROULI] or ana[kt.PICHAKI]) - y_mesi([kasa])
    else:
        return None, "δεν φαίνεται ποια πλευρά είναι έξω"
    if d < 0:
        ux, uy = -ux, -uy
    R = np.column_stack([ux, uy, [0.0, 0.0, 1.0]])
    lo, hi = _oria(v @ R)

    def topika(e: Any) -> tuple[Any, Any]:
        a, b = _oria(pl[e.GlobalId][0] @ R)
        return a - lo, b - lo

    def mm(x: float) -> float:
        return float(round(x)) if abs(x - round(x)) <= r.stroggylema else round(float(x) * 2) / 2

    W, H = mm(hi[0] - lo[0]), mm(hi[2] - lo[2])
    if rolo:
        H = mm(topika(ana[kt.KOUTI][0])[0][2])

    def kentro(e: Any) -> float:
        a, b = topika(e)
        return float(a[0] + b[0]) / 2

    fylla = sorted(ana[kt.FYLLO], key=kentro)
    n = len(fylla)
    syromeno = n == 2 and not ana[kt.MENTESES_KATO] and not ana[kt.MENTESES_PANO]
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = R @ lo
    proeid: list[str] = []
    res: dict[kt.Kleidi, list[Any]] = {(kt.KASA, 0): [kasa]}
    for eidos in (kt.FYLLO, kt.PICHAKI, kt.YALOPINAKAS, kt.XEROULI, kt.MENTESES_KATO, kt.MENTESES_PANO):
        es = sorted(ana[eidos], key=kentro)
        if len(es) not in (0, n):
            return None, f"{eidos}: {len(es)} κομμάτια σε {n} φύλλα"
        for i, e in enumerate(es):
            res[(eidos, i)] = [e]
    for eidos in (kt.KOUTI, kt.AXONAS, kt.TYLIGMENO):
        if ana[eidos]:
            res[(eidos, 0)] = ana[eidos][:1]
        if len(ana[eidos]) > 1:
            return None, f"{eidos}: {len(ana[eidos])} κομμάτια"
    if rolo:
        od = sorted(ana[kt.ODIGOS], key=kentro)
        if len(od) == 2:
            res[(kt.ODIGOS, 0)], res[(kt.ODIGOS, 1)] = [od[0]], [od[1]]
        elif len(od) == 1:
            res[(kt.ODIGOS, -1)] = od  # ένα στοιχείο: ο δεύτερος οδηγός γίνεται νέο
            a, b = topika(od[0])
            if b[0] - a[0] < W / 2:
                proeid.append("το μοντέλο είχε οδηγό μόνο στη μία πλευρά· ο δεύτερος είναι νέο στοιχείο")
        else:
            return None, f"οδηγοί: {len(od)}"
    fora = "aristera"
    if syromeno:
        y0, y1 = topika(fylla[0])[0][1], topika(fylla[1])[0][1]
        fora = "aristera" if y0 < y1 else "dexia"
    elif n == 1:
        if (kt.MENTESES_KATO, 0) in res:
            a, b = topika(res[(kt.MENTESES_KATO, 0)][0])
            orizontios = b[0] - a[0] > b[2] - a[2]
            if orizontios and a[2] < H / 2:
                return None, "μεντεσέδες στο κάτω προφίλ: δεν υποστηρίζεται"
            fora = "pano" if orizontios else ("aristera" if kentro(res[(kt.MENTESES_KATO, 0)][0]) < W / 2 else "dexia")
        elif (kt.XEROULI, 0) in res:
            fora = "aristera" if kentro(res[(kt.XEROULI, 0)][0]) > W / 2 else "dexia"
    xerouli = None
    if (kt.XEROULI, 0) in res and fora != "pano":
        # ο άξονας του χερουλιού: η λαβή κρέμεται, το πάνω άκρο της ροζέτας είναι 35 πάνω από αυτόν
        xerouli = mm(float(topika(res[(kt.XEROULI, 0)][0])[1][2]) - 35.0)
    yk, yk_prin, thesi, fyl, ypsi = 0.0, 0.0, None, [], None
    if rolo:
        fyl = sorted(ana[kt.TYPIKO] + ana[kt.PROTO] + ana[kt.TERMATIKO], key=lambda e: float(topika(e)[0][2]))
        if len(ana[kt.TERMATIKO]) != 1 or len(ana[kt.PROTO]) != 1 or fyl[0] != ana[kt.TERMATIKO][0]:
            return None, "κουρτίνα χωρίς ένα πρώτο και ένα τερματικό"
        a, b = topika(fyl[0])
        yk = round(float(a[1] + b[1]) / 2, 1)
        _ka, kb = topika(ana[kt.KOUTI][0])
        kr = kt.fortose_katalogo(r.rolo)
        D = float(kr["vathos"] if r.vathos_koutiou is None else r.vathos_koutiou)
        # η μέσα όψη του κουτιού μένει στη θέση της, εκτός αν δηλωθεί μετακίνηση
        thesi = round(float(kb[1]) - D + dict(r.kouti_mesa).get(w.GlobalId, 0.0), 1)
        zp = topika(fyl[-1])
        t0 = float(b[2] - a[2])
        vima = (float(zp[0][2]) - t0) / (len(fyl) - 2) if len(fyl) > 2 else float(zp[1][2] - zp[0][2])
        ypsi = (round(float(zp[1][2] - zp[0][2]), 3), round(vima, 3), round(t0, 3))
        if r.fyllaraki is not None:  # το τερματικό μένει του μοντέλου
            kf = kt.katalogos_rolou(r.rolo, r.fyllaraki)
            ypsi = (float(kf["proto_ypsos"]), float(kf["fyllaraki_ypsos"]), ypsi[2])
        yk_prin = yk
        if r.kourtina_sti_schismi:
            yk = round(thesi + float(kr["kourtina_apo_exo_koutiou"]), 1)
    y_kasas, vythisi, statero_seira = 0.0, 0.0, False
    if syromeno and r.seira_syromenou is not None:
        ks = kt.fortose_katalogo(r.seira_syromenou)
        # κάσα με άλλο βάθος: μένει στη θέση της η μέσα όψη, η διαφορά πάει προς τα έξω
        y_kasas = mm(hi[1] - lo[1]) - float(ks["vathos_kasas"])
        if rolo:
            # όπου δεν φτάνει το κενό ως τον οδηγό, όλη η κάσα πάει τόσο πιο μέσα
            odigos = yk + float(kt.fortose_katalogo(r.rolo)["odigos_vathos"]) / 2
            mesa = round(odigos + r.syromeno_keno_odigou - y_kasas, 1)
            if mesa > 0 and r.syromeno_keno_odigou > 0:
                y_kasas = round(y_kasas + mesa, 1)
                proeid.append(
                    f"κάσα {mesa:g} χιλ. πιο μέσα από τη σημερινή, για κενό {r.syromeno_keno_odigou:g} στον οδηγό"
                )
        vythisi = r.syromeno_vythisi
        statero_seira = ks["tropos"] == "syromeno_statero"
        statero = dict(r.syromeno_statero).get(w.GlobalId)
        if statero is not None:
            if ks["tropos"] != "syromeno_statero":
                return None, f"σταθερό φύλλο: η σειρά {ks['seira']} δεν έχει"
            fora = statero
    synthesi = r.tzami_synthesi
    dilosi = [str(v) for d in uel.get_psets(w).values() for v in d.values()]
    if any(re.search(_onomata(r.onomata)["eniaio_tzami"], v) for v in dilosi):
        synthesi = kt.ENIAIO
        proeid.append("τζάμι ασφαλείας: η σύνθεση δεν έχει πηγή, ο υαλοπίνακας μένει ένα σώμα")
    p = kt.Parametroi(
        platos=W,
        ypsos=H,
        fylla=n,
        fora=fora,
        statero=n == 1 and (kt.XEROULI, 0) not in res and (kt.MENTESES_KATO, 0) not in res,
        seira=r.seira_syromenou if syromeno else r.seira,
        tzami_pachos=None if syromeno and r.seira_syromenou is None else r.tzami_pachos,
        tzami_synthesi=synthesi,
        rolo=r.rolo if rolo else None,
        fyllaraki=r.fyllaraki if rolo else None,
        xerouli_ypsos=xerouli,
        vathos_koutiou=r.vathos_koutiou,
        kouti_thesi=thesi,
        fyllarakia_mm=ypsi,
        y_kasas=y_kasas,
        vythisi=vythisi,
        diairesi=r.syromeno_diairesi if statero_seira else "mesi",
    )
    if syromeno and r.seira_syromenou is not None:
        proeid += kt.ektos_orion(p, kt.fortose_katalogo(r.seira_syromenou))
    oik = ("συρόμενη δίφυλλη" if syromeno else ("σταθερό" if p.statero else ("μονόφυλλο", "δίφυλλο")[n - 1])) + (
        " με ρολό" if rolo else " χωρίς ρολό"
    )
    oik = ("μπαλκονόπορτα " if w.is_a("IfcDoor") else "παράθυρο ") + oik
    tr = sum(len(pl[e.GlobalId][1]) for es in ana.values() for e in es)
    return Metrimeno(w, p, M, yk, res, fyl, tr, oik, proeid, yk_prin), ""


class _Grafi:
    """Κοινά ``IfcRepresentationMap``, τύποι και στυλ, το καθένα μία φορά."""

    def __init__(self, f: Any, vasi: str, onom: dict[str, Any]) -> None:
        self.f, self.vasi, self.onom = f, vasi, onom
        self.mon = 1.0 / (uun.calculate_unit_scale(f) * 1000.0)  # χιλ. → μονάδα αρχείου
        self.maps: dict[Any, Any] = {}
        self.typoi: dict[Any, tuple[Any, list[Any]]] = {}
        self.ylika: dict[str, tuple[Any, Any]] = {}
        self.owner = next(iter(f.by_type("IfcOwnerHistory")), None) if f.schema == "IFC2X3" else None
        self.trigona_maps = 0

    def gid(self, kleidi: str) -> str:
        return guid_apo(_NS, self.vasi, kleidi)

    def style(self, onoma: str) -> tuple[Any, Any]:
        """Υλικό και στυλ υαλοπίνακα: του αρχείου αν υπάρχει, αλλιώς νέο διαφανές."""
        if onoma not in self.ylika:
            f = self.f
            apostatis = onoma == self.onom["yliko_apostati"]
            y = next((m for m in f.by_type("IfcMaterial") if m.Name == onoma), None)
            s = next((q for q in f.by_type("IfcSurfaceStyle") if q.Name == onoma), None)
            if y is None:
                y = f.create_entity("IfcMaterial", Name=onoma, Category="ΚΟΥΦ")
            if s is None:
                k = "diafaneia_thampou" if onoma == self.onom["yliko_thampo"] else "diafaneia_tzamiou"
                chroma = self.onom["chroma_apostati" if apostatis else "chroma_tzamiou"]
                rgb = f.create_entity("IfcColourRgb", None, *(float(x) for x in chroma))
                ren = f.create_entity(
                    "IfcSurfaceStyleRendering",
                    rgb,
                    0.0 if apostatis else float(self.onom[k]),
                    ReflectanceMethod="METAL" if apostatis else "GLASS",
                )
                s = f.create_entity("IfcSurfaceStyle", onoma, "BOTH", (ren,))
            self.ylika[onoma] = (y, s)
        return self.ylika[onoma]

    def yalopinakas(self, onoma: str, tzamia: int) -> tuple[Any, Any, Any]:
        """Υλικό του στοιχείου, στυλ κάθε τζαμιού, στυλ αποστάτη.

        ``tzamia`` διαφανή σώματα στη σειρά σκουραίνουν: το καθένα παίρνει τη ρίζα της διαφάνειας, ώστε όλα μαζί να
        δείχνουν όσο το ένα σώμα."""
        y, s = self.style(onoma)
        if tzamia < 2:
            return y, s, None
        ya, sa = self.style(self.onom["yliko_apostati"])
        kl = f"{onoma}_{tzamia}"
        if kl not in self.ylika:
            f = self.f
            styles = []
            for q in s.Styles:
                if q.is_a("IfcSurfaceStyleShading") and getattr(q, "Transparency", None):
                    times = [getattr(q, q.attribute_name(i)) for i in range(len(q))]
                    q = f.create_entity(q.is_a(), *times)
                    q.Transparency = round(float(q.Transparency) ** (1 / tzamia), 4)
                styles.append(q)
            if f.schema == "IFC2X3":
                yliko = f.create_entity("IfcMaterialList", (y, ya))
            else:
                mere = [f.create_entity("IfcMaterialConstituent", m.Name, None, m) for m in (y, ya)]
                yliko = f.create_entity("IfcMaterialConstituentSet", kl, None, mere)
            self.ylika[kl] = (yliko, f.create_entity("IfcSurfaceStyle", kl, s.Side, styles))
        return *self.ylika[kl], sa

    def map(self, stereo: tuple[Stereo, ...], styles: dict[str, Any], context: Any) -> tuple[Any, Any]:
        """Το κοινό σχήμα και η μετατόπιση (χιλ.) του στο πλαίσιο του κουφώματος."""
        a = np.min([s.oria()[0] for s in stereo], axis=0)
        kommatia = []
        for s in stereo:
            v = np.round((np.asarray(s.koryfes) - a) * self.mon, 7 if self.mon < 1 else 4) + 0.0
            kommatia.append((s.yliko, tuple(map(tuple, v.tolist())), tuple(s.trigona())))
        kl = (tuple(kommatia), tuple(sorted((k, v.id()) for k, v in styles.items() if v is not None)))
        if kl not in self.maps:
            f = self.f
            items = []
            for yl, v, tr in kommatia:
                it = f.create_entity(
                    "IfcTriangulatedFaceSet",
                    Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
                    Closed=True,
                    CoordIndex=[[i + 1 for i in t] for t in tr],
                )
                if styles.get(yl) is not None:
                    f.create_entity("IfcStyledItem", it, (styles[yl],), None)
                items.append(it)
                self.trigona_maps += len(tr)
            rep = f.create_entity("IfcShapeRepresentation", context, "Body", "Tessellation", items)
            o = f.create_entity(
                "IfcAxis2Placement3D", f.create_entity("IfcCartesianPoint", (0.0, 0.0, 0.0)), None, None
            )
            self.maps[kl] = f.create_entity("IfcRepresentationMap", o, rep)
        return self.maps[kl], a

    def item(self, rmap: Any, T: Any) -> Any:
        """``IfcMappedItem`` με τον πίνακα ``T`` (μετατόπιση σε χιλ.) στο πλαίσιο του στοιχείου."""
        f = self.f

        def d(x: Any) -> Any:
            return f.create_entity("IfcDirection", tuple(float(round(q, 9)) + 0.0 for q in x))

        t = tuple(float(round(q, 7 if self.mon < 1 else 4)) + 0.0 for q in T[:3, 3] * self.mon)
        op = f.create_entity(
            "IfcCartesianTransformationOperator3D",
            Axis1=d(T[:3, 0]),
            Axis2=d(T[:3, 1]),
            LocalOrigin=f.create_entity("IfcCartesianPoint", t),
            Scale=1.0,
            Axis3=d(T[:3, 2]),
        )
        return f.create_entity("IfcMappedItem", rmap, op)

    def typos(self, klasi: str, kleidi: str, onoma: str, **attrs: Any) -> tuple[Any, list[Any]]:
        if kleidi not in self.typoi:
            self.typoi[kleidi] = (
                self.f.create_entity(klasi, GlobalId=self.gid(kleidi), Name=onoma, **attrs),
                [],
            )
        return self.typoi[kleidi]

    def pset(self, kleidi: str, onoma: str, times: dict[str, Any]) -> Any:
        f = self.f
        props = []
        for k, v in times.items():
            if v is None:
                continue
            if isinstance(v, tuple):
                val = f.create_entity(v[0], v[1])
            elif isinstance(v, bool):
                val = f.create_entity("IfcBoolean", v)
            elif isinstance(v, int):
                val = f.create_entity("IfcInteger", v)
            elif isinstance(v, float):
                val = f.create_entity("IfcReal", v)
            else:
                val = f.create_entity("IfcLabel", str(v)[:255])
            props.append(f.create_entity("IfcPropertySingleValue", k, None, val, None))
        return f.create_entity("IfcPropertySet", GlobalId=self.gid(kleidi), Name=onoma, HasProperties=props)

    def syndese(self) -> None:
        for kleidi, (t, occ) in self.typoi.items():
            if occ:
                self.f.create_entity(
                    "IfcRelDefinesByType",
                    GlobalId=self.gid(f"rel/{kleidi}"),
                    RelatedObjects=occ,
                    RelatingType=t,
                )


def _style_apo(rep: Any) -> Any:
    for it in rep.Items:
        for s in getattr(it, "StyledByItem", None) or ():
            for q in s.Styles or ():
                return q
    return None


def _skoupise(f: Any, ids: list[int]) -> int:
    """Σβήνει οντότητες που δεν τις δείχνει πια κανείς, και ό,τι έμεινε ορφανό από κάτω τους."""
    n = 0
    stoiva = list(ids)
    while stoiva:
        i = stoiva.pop()
        try:
            e = f.by_id(i)
        except RuntimeError:
            continue
        if e.is_a("IfcRoot") or e.is_a("IfcMaterialDefinition") or e.is_a("IfcPresentationStyle"):
            continue
        if f.get_total_inverses(e) > 8:  # κοινή οντότητα (π.χ. διεύθυνση)· η λίστα των αναφορών της κοστίζει
            continue
        anafores = list(f.get_inverse(e))
        styled = [x for x in anafores if x.is_a("IfcStyledItem")]
        if len(styled) != len(anafores):
            continue
        for s in styled:
            f.remove(s)
            n += 1
        paidia = [x.id() for x in f.traverse(e, max_levels=1)[1:] if x.id()]
        f.remove(e)
        n += 1
        stoiva += paidia
    return n


def _ypsos_kleidi(p: kt.Parametroi, k: kt.Koufoma) -> str:
    return f"{p.platos:g}x{k.ypsos_synoliko:g}"


def _typos_koufomatos(g: _Grafi, m: Metrimeno, k: kt.Koufoma, kat: dict[str, Any]) -> tuple[Any, list[Any]]:
    p = m.p
    porta = m.koufoma.is_a("IfcDoor")
    syr = kat["tropos"] in kt.SYROMENA
    fora = (
        "" if (p.fylla == 2 and not syr) or p.statero else {"aristera": "_ΑΡ", "dexia": "_ΔΕ", "pano": "_ΠΑΝΩ"}[p.fora]
    )
    eidos = "ΜΠΑΛΚΟΝΟΠΟΡΤΑ" if porta else "ΠΑΡΑΘΥΡΟ"
    onoma_syr = "ΣΤΑΘΕΡΟ_ΚΑΙ_ΣΥΡΟΜΕΝΟ" if kat["tropos"] == "syromeno_statero" else "ΣΥΡΟΜΕΝΗ_ΔΙΦΥΛΛΗ"
    tropos = onoma_syr if syr else ("ΣΤΑΘΕΡΟ" if p.statero else ("ΜΟΝΟΦΥΛΛ", "ΔΙΦΥΛΛ")[p.fylla - 1])
    if tropos.endswith("ΦΥΛΛ"):
        tropos += "Η" if porta else "Ο"
    onoma = f"{eidos}_{tropos}{'_ΡΟΛΟ' if p.rolo else ''}_{kat['kodikos']}_{_ypsos_kleidi(p, k)}{fora}_V01"
    attrs: dict[str, Any]
    if porta:
        if syr:
            op = "DOUBLE_DOOR_SLIDING"
        elif p.fylla == 2:
            op = "DOUBLE_DOOR_SINGLE_SWING"
        else:
            op = {"aristera": "SINGLE_SWING_LEFT", "dexia": "SINGLE_SWING_RIGHT"}.get(p.fora, "NOTDEFINED")
        attrs = {"PredefinedType": "DOOR", "OperationType": op}
    else:
        attrs = {
            "PredefinedType": "WINDOW",
            "PartitioningType": "DOUBLE_PANEL_VERTICAL" if p.fylla == 2 else "SINGLE_PANEL",
        }
    neos = onoma not in g.typoi
    t, occ = g.typos("IfcDoorType" if porta else "IfcWindowType", onoma, onoma, **attrs)
    if neos:
        ps = [
            g.pset(f"{onoma}/{PSET}", PSET, _times(g, m, k, kat)),
            g.pset(
                f"{onoma}/common",
                "Pset_DoorCommon" if porta else "Pset_WindowCommon",
                {
                    "Reference": ("IfcIdentifier", onoma[:255]),
                    "IsExternal": True,
                    "GlazingAreaFraction": ("IfcPositiveRatioMeasure", _pososto(k)),
                },
            ),
        ]
        t.HasPropertySets = ps
    return t, occ


def _pososto(k: kt.Koufoma) -> float:
    return round(k.emvado_tzamiou_mm2 / (k.p.platos * k.ypsos_synoliko), 4)


def _times(g: _Grafi, m: Metrimeno, k: kt.Koufoma, kat: dict[str, Any]) -> dict[str, Any]:
    p = m.p

    def mikos(x: float | None) -> Any:
        return None if x is None else ("IfcLengthMeasure", round(x * g.mon, 7))

    t = kat["tzami_pachos"] if p.tzami_pachos is None else p.tzami_pachos
    synthesi = kt.synthesi_tzamiou(p, kat)
    yal = kt.fortose_katalogo("yalopinakas")["choris_pigi"] if synthesi else "σύνθεση του υαλοπίνακα"
    syr, anoigma, fyllo = kat["tropos"] in kt.SYROMENA, kt.eleythero(p, kat), kt.diastaseis_fyllou(p, kat)
    profil = dict(kat["profil"])
    if "pichakia" in kat:
        profil["pichaki"] = kt.pichaki_gia(kat, float(t))["kodikos"]
    d: dict[str, Any] = {
        "Family": m.oikogeneia,
        "Manufacturer": kat["kataskevastis"],
        "Series": kat["seira"],
        "Profiles": ", ".join(f"{a} {b}" for a, b in profil.items()),
        "Source": kat["pigi"],
        "Status": "ΣΕ ΕΛΕΓΧΟ",
        "FrameWidth": mikos(p.platos),
        "FrameHeight": mikos(p.ypsos + p.vythisi),
        "FrameRecess": mikos(p.vythisi) if p.vythisi else None,
        "FrameOffset": mikos(p.y_kasas) if p.y_kasas else None,
        "FrameDepth": mikos(float(kat["vathos_kasas"])),
        "PanelCount": p.fylla,
        "HingeSide": None if p.fylla == 2 or p.statero else p.fora,
        "OuterPanel": p.fora if syr else None,
        "FixedPanel": p.fora if anoigma else None,
        "SashWidth": mikos(fyllo[0]) if fyllo else None,
        "SashHeight": mikos(fyllo[1]) if fyllo else None,
        "MullionFromFixedSide": mikos(kt.apostasi_kolonakiou(p, kat)) if fyllo else None,
        "ClearOpeningWidth": mikos(anoigma[0]) if anoigma else None,
        "ClearOpeningHeight": mikos(anoigma[1]) if anoigma else None,
        "GlassThickness": mikos(float(t)),
        "GlassComposition": kt.perigrafi_synthesis(synthesi),
        "GlassPaneCount": len(synthesi) // 2 + 1 if synthesi else None,
        "GlassVisibleArea": ("IfcReal", round(k.emvado_tzamiou_mm2 / 1e6, 4)),
        "NoSource": ", ".join([yal, *kat["choris_pigi"]]),
        "Proposal": kat.get("protasi"),
        "Generator": ERGALEIO,
    }
    if p.rolo:
        r = kt.katalogos_rolou(p.rolo, p.fyllaraki)
        D = float(r["vathos"] if p.vathos_koutiou is None else p.vathos_koutiou)
        ty = kt.tyligma(p.ypsos, r)
        d |= {
            "ShutterBoxHeight": mikos(float(r["ypsos"])),
            "ShutterBoxDepth": mikos(D),
            "ShutterBoxSource": r["pigi"],
            "SlatCount": len(k.fyllarakia),
            "SlatSource": r["fyllaraki_pigi"],
            "SlatCatalogueDifference": r["fyllaraki_diafora"],
            "SlatHeight": mikos(float(k.p.fyllarakia_mm[1] if k.p.fyllarakia_mm else r["fyllaraki_ypsos"])),
            "SlatThickness": mikos(float(r["fyllaraki_pachos"])),
            "RollCurtainHeight": mikos(ty.ypsos),
            "RollDiameterOpen": None if ty.diametros is None else mikos(round(ty.diametros, 1)),
            "RollDiameterMax": mikos(ty.megisti),
            "RollFitsBox": ty.chora,
            "RollVerdict": ty.krisi,
            "RollOtherSources": "; ".join(_alles_piges(ty)) or None,
        }
    return d


def _psets_yalopinaka(
    g: _Grafi, kleidi: str, p: kt.Parametroi, kat: dict[str, Any], platos: float, ypsos: float
) -> list[Any]:
    """Σύνθεση και ποσότητες του υαλοπίνακα. Το εμβαδόν μετρά μία φορά, όσα τζάμια κι αν έχει."""
    f, d = g.f, kt.synthesi_tzamiou(p, kat)
    t = float(kat["tzami_pachos"] if p.tzami_pachos is None else p.tzami_pachos)
    ps = g.pset(
        f"{kleidi}/{PSET}",
        PSET,
        {
            "GlassComposition": kt.perigrafi_synthesis(d),
            "GlassPaneCount": len(d) // 2 + 1 if d else None,
            "GlassThickness": ("IfcLengthMeasure", round(t * g.mon, 7)),
            "SpacerSource": kt.fortose_katalogo("yalopinakas")["pigi"] if len(d) > 1 else None,
            "Generator": ERGALEIO,
        },
    )
    klimaka = uun.calculate_unit_scale(f, "AREAUNIT")
    q = f.create_entity(
        "IfcElementQuantity",
        GlobalId=g.gid(f"{kleidi}/qto"),
        Name="Qto_PlateBaseQuantities",
        Quantities=[
            f.create_entity("IfcQuantityLength", "Width", None, None, round(t * g.mon, 7)),
            f.create_entity("IfcQuantityArea", "NetArea", None, None, round(platos * ypsos / 1e6 / klimaka, 6)),
        ],
    )
    return [ps, q]


def _pset_rolou(k: kt.Koufoma, r: dict[str, Any]) -> tuple[dict[str, float], dict[str, tuple[float, float]]]:
    """Τα πεδία του ``PAGONIS_Rolo`` σε χιλ.: μήκη, και διατομές ως (πάχος, ύψος)."""
    assert k.p.fyllarakia_mm is not None
    hp, p1, ht = k.p.fyllarakia_mm
    b, bt = float(r["fyllaraki_pachos"]), float(r["termatiko_pachos"])
    mikos = {"SlatHeight": p1, "SlatPitch": p1, "SlatThickness": b, "FirstSlatHeight": hp, "BottomBarHeight": ht}
    return mikos, {"SlatProfile": (b, p1), "FirstSlatProfile": (b, hp), "BottomBarProfile": (bt, ht)}


def _topiko(e: Any, mon: float) -> Any:
    P = np.array(upl.get_local_placement(e.ObjectPlacement), dtype=float) if e.ObjectPlacement else np.eye(4)
    P[:3, 3] /= mon
    return np.linalg.inv(P)


def _lista(f: Any, onoma: str, typos: str, times: Any) -> Any:
    return f.create_entity(
        "IfcPropertyListValue", Name=onoma, ListValues=[f.create_entity(typos, float(x) + 0.0) for x in times]
    )


def _typos_rolou(g: _Grafi, rolo: Any, m: Metrimeno, k: kt.Koufoma, r: dict[str, Any], egine: set[int]) -> None:
    """Ο τύπος του ρολού (``PAGONIS_Rolo``) λέει τα ίδια φυλλαράκια με τη γεωμετρία. Αν λείπει, γράφεται."""
    f = g.f
    mikos, diat = _pset_rolou(k, r)
    if rolo.PredefinedType is None:
        rolo.PredefinedType = "SHUTTER"

    def me(x: float) -> float:
        return round(x * g.mon, 7)

    def simeia(n: str) -> list[float]:
        return [me(x) for s in kt.diatomi_fyllarakiou(*diat[n]) for x in s]

    t = uel.get_type(rolo)
    ps = next((q for q in (t.HasPropertySets or () if t else ()) if q.Name == "PAGONIS_Rolo"), None)
    if t is not None and ps is not None:
        if t.id() in egine:
            return
        egine.add(t.id())
        if m.p.fyllaraki is not None and t.Name:  # το όνομα του τύπου γράφει βήμα και ύψος φυλλαριού
            t.Name = re.sub(r"\bp[\d.]+ h[\d.]+", f"p{mikos['SlatPitch']:g} h{mikos['SlatHeight']:g}", t.Name)
        for q in ps.HasProperties:
            if q.Name in mikos and q.is_a("IfcPropertySingleValue"):
                q.NominalValue = f.create_entity("IfcLengthMeasure", me(mikos[q.Name]))
            elif q.Name in diat and q.is_a("IfcPropertyListValue"):
                q.ListValues = [f.create_entity("IfcLengthMeasure", x) for x in simeia(q.Name)]
        # το παλιό φυλλαράκι του τύπου (με επικάλυψη) δίνει τη θέση του στο νέο τυπικό
        if (kt.TYPIKO, 0) in k.mere and t.RepresentationMaps:
            rep = t.RepresentationMaps[0].MappedRepresentation
            rmap, _ = g.map(k.mere[(kt.TYPIKO, 0)], {kt.ROLO: _style_apo(rep)}, rep.ContextOfItems)
            palia = [x.id() for x in t.RepresentationMaps]
            t.RepresentationMaps = (rmap,)
            _skoupise(f, palia)
        return
    exo = np.round((_topiko(rolo, g.mon) @ m.M)[:3, :3] @ np.array([0.0, -1.0, 0.0]), 6) + 0.0
    kl = f"PAGONIS_Rolo/{json.dumps([mikos, diat, exo.tolist()], sort_keys=True)}"
    if t is not None:
        if t.id() in egine:
            return
        egine.add(t.id())
    elif kl not in g.typoi:
        t, _ = g.typos(
            "IfcShadingDeviceType", kl, f"ΡΟΛΟ_ΠΑΡΑΜΕΤΡΙΚΟ_p{mikos['SlatPitch']:g}_V01", PredefinedType="SHUTTER"
        )
    else:
        g.typoi[kl][1].append(rolo)
        return
    props = [ak.mia(f, n, me(x), "IfcLengthMeasure") for n, x in mikos.items()]
    props.append(ak.mia(f, "GuideWidth", me(float(r["odigos_kalypsi"])), "IfcLengthMeasure"))
    props += [_lista(f, n, "IfcLengthMeasure", simeia(n)) for n in diat]
    props.append(_lista(f, "DepthDirection", "IfcReal", exo))
    pset = f.create_entity(
        "IfcPropertySet", GlobalId=g.gid(f"{t.GlobalId}/PAGONIS_Rolo"), Name="PAGONIS_Rolo", HasProperties=props
    )
    t.HasPropertySets = (*(t.HasPropertySets or ()), pset)
    if kl in g.typoi:
        g.typoi[kl][1].append(rolo)


def _chorise_typous(g: _Grafi, rola: list[Any]) -> None:
    """Τύπος ρολού που τον έχουν και ρολά έξω από την εντολή: τα δικά μας παίρνουν αντίγραφο, ο παλιός δεν αλλάζει."""
    f, mas = g.f, {x.id() for x in rola}
    for t in {q.id(): q for q in map(uel.get_type, rola) if q is not None}.values():
        ola = uel.get_types(t)
        dika = [x for x in ola if x.id() in mas]
        if len(dika) == len(ola):
            continue
        times = {k: v for k, v in t.get_info(recursive=False).items() if k not in ("id", "type", "GlobalId")}
        psets = []
        for q in t.HasPropertySets or ():
            if q.is_a("IfcPropertySet"):
                props = []
                for x in q.HasProperties:
                    d = {k: v for k, v in x.get_info(recursive=False).items() if k not in ("id", "type")}
                    props.append(f.create_entity(x.is_a(), **d))
                q = f.create_entity(
                    "IfcPropertySet",
                    GlobalId=g.gid(f"{t.GlobalId}/antigrafo/{q.Name}"),
                    OwnerHistory=q.OwnerHistory,
                    Name=q.Name,
                    Description=q.Description,
                    HasProperties=props,
                )
            psets.append(q)
        neos = f.create_entity(t.is_a(), GlobalId=g.gid(f"{t.GlobalId}/antigrafo"), **times)
        neos.HasPropertySets = psets or None
        for rel in t.Types:
            rel.RelatedObjects = [x for x in rel.RelatedObjects if x.id() not in mas]
        f.create_entity(
            "IfcRelDefinesByType",
            GlobalId=g.gid(f"{t.GlobalId}/antigrafo/rel"),
            RelatedObjects=dika,
            RelatingType=neos,
        )


def _arthrosi_rolou(g: _Grafi, m: Metrimeno, r: dict[str, Any]) -> None:
    """``PAGONIS_Arthrosi`` ROLL στην κουρτίνα: γραμμή τυλίγματος = κάτω έδρα του κουτιού, διαδρομή = ύψος κάσας.

    Αν υπάρχει ήδη, ενημερώνονται μόνο η διαδρομή και η γραμμή· η αρχική θέση (``DefaultValue``) μένει η δική του."""
    f = g.f
    komvos: Any = uel.get_aggregate(m.fyllarakia[0])
    kouti = m.mere[(kt.KOUTI, 0)][0]
    H = m.p.ypsos
    D = float(r["vathos"] if m.p.vathos_koutiou is None else m.p.vathos_koutiou)
    assert m.p.kouti_thesi is not None
    T = _topiko(komvos, g.mon) @ m.M
    simeio = np.round((T @ np.array([m.p.platos / 2, m.p.kouti_thesi + D / 2, H, 1.0]))[:3] * g.mon, 6)
    pano = np.round(T[:3, 2], 9)
    thesi = round(min(1.0, max(0.0, 1.0 - float(r["katevasma"]) / H)), 6)
    ypar = next(
        (
            q.RelatingPropertyDefinition
            for q in komvos.IsDefinedBy
            if q.is_a("IfcRelDefinesByProperties") and q.RelatingPropertyDefinition.Name == PSET_ARTHROSIS
        ),
        None,
    )
    palia = {q.Name: q for q in ypar.HasProperties} if ypar else {}
    nea = [
        ak.mia(f, "JointType", "ROLL", "IfcLabel"),
        _lista(f, "AxisLocation", "IfcReal", simeio),
        _lista(f, "AxisDirection", "IfcReal", pano),
        ak.mia(f, "LowerLimit", 0.0, "IfcLengthMeasure"),
        ak.mia(f, "UpperLimit", round(H * g.mon, 6), "IfcLengthMeasure"),
        palia.get("DefaultValue") or ak.mia(f, "DefaultValue", thesi, "IfcNormalisedRatioMeasure"),
        palia.get("Mode") or ak.mia(f, "Mode", "TYLIGMA", "IfcLabel"),
        palia.get("ParentGlobalId") or ak.mia(f, "ParentGlobalId", kouti.GlobalId, "IfcIdentifier"),
    ]
    if ypar is None:
        ak.grapse_arthrosi(f, _NS, komvos, nea)
    else:
        ypar.HasProperties = nea
        for q in palia.values():
            if q not in nea and not f.get_total_inverses(q):
                f.remove(q)


def _antigrafo(g: _Grafi, protypo: Any, onoma: str) -> Any:
    """Νέο στοιχείο δίπλα στο πρότυπο, με σταθερό GlobalId. Τα Pset του προτύπου είναι δικά του, δεν αντιγράφονται."""
    f, pl = g.f, protypo.ObjectPlacement
    goneas: Any = uel.get_aggregate(protypo)
    rep = next(q for q in protypo.Representation.Representations if q.RepresentationIdentifier in ("Body", None))
    nrep = f.create_entity("IfcShapeRepresentation", rep.ContextOfItems, "Body", rep.RepresentationType, rep.Items)
    e = f.create_entity(
        protypo.is_a(),
        GlobalId=g.gid(f"{goneas.GlobalId}/{onoma}"),
        OwnerHistory=protypo.OwnerHistory,
        Name=onoma,
        Description=protypo.Description,
        ObjectType=protypo.ObjectType,
        ObjectPlacement=f.create_entity("IfcLocalPlacement", pl.PlacementRelTo, pl.RelativePlacement),
        Representation=f.create_entity("IfcProductDefinitionShape", None, None, (nrep,)),
    )
    if hasattr(protypo, "PredefinedType"):
        e.PredefinedType = protypo.PredefinedType
    return e


def _nea_fyllarakia(g: _Grafi, m: Metrimeno, plithos: int) -> list[tuple[Any, Any]]:
    """Όσα τυπικά λείπουν ως το ``plithos``, πάνω από τα υπάρχοντα: (νέο, πρότυπο). Τα παλιά κρατούν το GlobalId."""
    protypo = m.fyllarakia[-2]
    vasi = str(protypo.Name).rpartition(" ")[0]
    arithmos = max(int(e.Name.rpartition(" ")[2]) for e in m.fyllarakia[1:-1])
    nea = [_antigrafo(g, protypo, f"{vasi} {arithmos + i + 1}") for i in range(plithos - len(m.fyllarakia))]
    m.fyllarakia[-1:-1] = nea
    return [(e, protypo) for e in nea]


def _dyo_odigoi(g: _Grafi, m: Metrimeno) -> list[tuple[Any, Any]]:
    """Ένα στοιχείο για τους δύο οδηγούς: μένει ο ένας, ο άλλος γίνεται νέο. _1 = αριστερά όπως φαίνεται από έξω."""
    protypo = m.mere.pop((kt.ODIGOS, -1))[0]
    plevra = 1 if str(protypo.Name).endswith("_2") else 0
    neo = _antigrafo(g, protypo, re.sub(r"(_[12])?$", f"_{2 - plevra}", str(protypo.Name), count=1))
    m.mere[(kt.ODIGOS, plevra)], m.mere[(kt.ODIGOS, 1 - plevra)] = [protypo], [neo]
    return [(neo, protypo)]


def _syndese_nea(nea: list[tuple[Any, Any]]) -> None:
    """Τα νέα στοιχεία μπαίνουν στις σχέσεις και στα layers του προτύπου τους, κάθε σχέση γράφεται μία φορά."""
    pros: dict[int, tuple[Any, str, list[Any]]] = {}

    def vale(x: Any, pedio: str, e: Any) -> None:
        pros.setdefault(x.id(), (x, pedio, []))[2].append(e)

    for e, protypo in nea:
        for rel in protypo.Decomposes:
            vale(rel, "RelatedObjects", e)
        for rel in protypo.HasAssociations:
            vale(rel, "RelatedObjects", e)
        for rep, nrep in zip(protypo.Representation.Representations, e.Representation.Representations, strict=False):
            for la in rep.LayerAssignments:
                vale(la, "AssignedItems", nrep)
    for x, pedio, es in pros.values():
        setattr(x, pedio, (*getattr(x, pedio), *es))


def _minyma_rolou(t: kt.Tyligma, aeras: float) -> str:
    kourtina = f"κουρτίνα {t.ypsos:g} χιλ."
    if t.diametros is None:
        return f"το ρολό δεν χωρά στο κουτί: {kourtina}, πάνω από την τελευταία γραμμή του πίνακα διαμέτρων"
    s = f"Ø{t.diametros:.1f}, χωρά ως Ø{t.megisti:.0f} με {aeras:g} χιλ. αέρα και ως Ø{t.choros:.0f} χωρίς"
    s = f"το ρολό {'χωρά οριακά' if t.krisi == kt.ORIAKA else 'δεν χωρά'} στο κουτί: {kourtina}, {s}"
    return "; ".join([s, *_alles_piges(t)])


def _alles_piges(t: kt.Tyligma) -> list[str]:
    return [
        f"{pigi}: {krisi}" + ("" if d is None else f" (Ø{d:g} και {epipleon:g} επιπλέον χώρος, στα {t.choros:g})")
        for pigi, d, epipleon, krisi in t.alles
    ]


@dataclass
class Apotelesma:
    arxeio: Path
    anafora: dict[str, Any]

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def arxeio_anaforas(exodos: Path) -> Path:
    return exodos.with_name(exodos.name + ".koufoma_parametriko.json")


def efarmose(eisodos: Path, exodos: Path, r: Rythmiseis | None = None, *, antikatastasi: bool = False) -> Apotelesma:
    r = r or Rythmiseis()
    if exodos.resolve() == eisodos.resolve():
        raise ValueError("η έξοδος είναι το ίδιο αρχείο με την είσοδο")
    if exodos.exists() and not antikatastasi:
        raise ValueError(f"υπάρχει ήδη: {exodos.name} (--force για αντικατάσταση)")
    if r.tzami_pachos is not None:
        for seira in (r.seira, r.seira_syromenou):
            if seira is not None:
                kt.elegxos_tzamiou(kt.fortose_katalogo(seira), r.tzami_pachos)
    for seira in (r.seira, r.seira_syromenou):
        if seira is not None:
            p = kt.Parametroi(1, 1, seira=seira, tzami_pachos=r.tzami_pachos, tzami_synthesi=r.tzami_synthesi)
            kt.synthesi_tzamiou(p, kt.fortose_katalogo(seira))
    if r.syromeno_diairesi not in kt.DIAIRESEIS:
        raise ValueError(f"διαίρεση: {' ή '.join(kt.DIAIRESEIS)}")
    for gid, plevra in r.syromeno_statero:
        if plevra not in ("aristera", "dexia"):
            raise ValueError(f"σταθερό φύλλο {gid}: aristera ή dexia")
    f = ifcopenshell.open(str(eisodos))
    if r.syromeno_vythisi and any(q.Name == "FrameRecess" for q in f.by_type("IfcPropertySingleValue")):
        raise ValueError("το αρχείο έχει ήδη βυθισμένες κάσες: η εντολή τρέχει στο αρχικό μοντέλο")
    onom = _onomata(r.onomata)
    kanones = [(e, re.compile(p)) for e, p in onom["mere"]]
    rk, ektos = re.compile(onom["koufoma"]), re.compile(onom["ektos_typou"])
    ola: list[tuple[Any, list[tuple[str, Any]], Any]] = []
    for w in [*f.by_type("IfcWindow"), *f.by_type("IfcDoor")]:
        if not rk.search(w.Name or "") or (r.mono and w.GlobalId not in r.mono):
            continue
        mere, rolo = [], None
        for e in uel.get_decomposition(w):
            eidos = next((k for k, q in kanones if q.search(e.Name or "")), None)
            if eidos == kt.TERMATIKO:  # κούφωμα → ρολό → κουρτίνα → φυλλαράκια
                kourtina: Any = uel.get_aggregate(e)
                rolo = uel.get_aggregate(kourtina)
            if eidos and getattr(e, "Representation", None):
                mere.append((eidos, e))
        ola.append((w, mere, rolo))
    pl = _plegmata(f, [e for _, m, _ in ola for _, e in m])

    metrimena: list[tuple[Metrimeno, Any]] = []
    paraleipseis: list[dict[str, str]] = []
    for w, mere, rolo in ola:
        ty = uel.get_type(w)
        if ty is not None and ektos.search(f"{ty.Name or ''} {ty.Description or ''}"):
            logos = f"ο τύπος του «{ty.Name}» δηλώνει άλλο σύστημα ({ty.Description or ty.Name}): μένει όπως είναι"
            paraleipseis.append({"GlobalId": w.GlobalId, "Name": w.Name, "logos": logos})
            continue
        m, logos = metrise(w, mere, pl, r)
        if m is None:
            paraleipseis.append({"GlobalId": w.GlobalId, "Name": w.Name, "logos": logos})
        else:
            metrimena.append((m, rolo))
    g = _Grafi(f, "koufomata", onom)
    if r.fyllaraki is not None:
        _chorise_typous(g, [rolo for m, rolo in metrimena if m.p.rolo and rolo is not None and rolo != m.koufoma])
    egine: set[int] = set()
    cache: dict[Any, kt.Koufoma] = {}
    grammes: list[dict[str, Any]] = []
    palia: list[int] = []
    prosthetes: list[tuple[Any, Any]] = []
    chrisi = Counter(e.Representation.id() for m, _ in metrimena for es in m.mere.values() for e in es)
    for m, rolo in metrimena:
        kl = (m.p, m.y_kourtinas)
        try:
            if kl not in cache:
                cache[kl] = kt.kataskevase(m.p, m.y_kourtinas)
                zeygi = epikalypseis(cache[kl])
                if zeygi:
                    raise RuntimeError(f"{m.koufoma.GlobalId}: επικάλυψη μέσα στο κούφωμα {zeygi[:3]}")
            k = cache[kl]
        except ValueError as ex:
            paraleipseis.append({"GlobalId": m.koufoma.GlobalId, "Name": m.koufoma.Name, "logos": str(ex)})
            continue
        if m.p.fyllaraki is not None and len(m.fyllarakia) > 2:
            prosthetes += _nea_fyllarakia(g, m, len(k.fyllarakia))
        if m.p.rolo and len(k.fyllarakia) != len(m.fyllarakia):
            logos = f"φυλλαράκια: στο μοντέλο {len(m.fyllarakia)}, από το ύψος {len(k.fyllarakia)}"
            paraleipseis.append({"GlobalId": m.koufoma.GlobalId, "Name": m.koufoma.Name, "logos": logos})
            continue
        w = m.koufoma
        kat = kt.fortose_katalogo(m.p.seira) if m.p.seira else None  # None: αλλάζει μόνο το ρολό
        kat_r = kt.katalogos_rolou(m.p.rolo, m.p.fyllaraki) if m.p.rolo else {}
        if m.p.rolo:
            if rolo is None or rolo == w:
                logos = "η κουρτίνα δεν είναι μέσα σε ρολό (πρώτα η εντολή rola-domi)"
                paraleipseis.append({"GlobalId": w.GlobalId, "Name": w.Name, "logos": logos})
                continue
            _typos_rolou(g, rolo, m, k, kat_r, egine)
            _arthrosi_rolou(g, m, kat_r)
            if (kt.ODIGOS, -1) in m.mere:
                prosthetes += _dyo_odigoi(g, m)
        ergasies: list[tuple[Any, str, tuple[Stereo, ...], float]] = []
        for (eidos, i), es in m.mere.items():
            if kat is None and eidos not in MERE_ROLOU:
                continue
            st = k.mere[(eidos, i)]
            if eidos == kt.YALOPINAKAS and (kt.PICHAKI, i) not in m.mere and (kt.PICHAKI, i) in k.mere:
                st = st + k.mere[(kt.PICHAKI, i)]
            ergasies += [(e, eidos, st, 0.0) for e in es]
        ergasies += [
            (e, eidos, k.mere[(eidos, 0)], z) for e, (eidos, z) in zip(m.fyllarakia, k.fyllarakia, strict=True)
        ]
        thampo = bool(re.search(onom["thampo"], w.Name or "")) and not m.p.rolo
        n_tz = len(kt.synthesi_tzamiou(m.p, kat)) // 2 + 1 if kat else 1
        yl_tz, st_tz, st_ap = g.yalopinakas(onom["yliko_thampo" if thampo else "yliko_tzamiou"], n_tz)
        trig = 0
        for e, eidos, st, z in ergasies:
            rep = next(q for q in e.Representation.Representations if q.RepresentationIdentifier in ("Body", None))
            palio = _style_apo(rep)
            styles = {s.yliko: palio for s in st}
            if eidos == kt.YALOPINAKAS:
                styles[kt.TZAMI] = st_tz
                if kt.APOSTATIS in styles:
                    styles[kt.APOSTATIS] = st_ap
                if kt.PROFIL in styles:
                    kasa = m.mere[(kt.KASA, 0)][0].Representation.Representations[0]
                    styles[kt.PROFIL] = _style_apo(kasa) or styles[kt.PROFIL]
            rmap, a = g.map(st, styles, rep.ContextOfItems)
            T = np.eye(4)
            T[:3, 3] = a + np.array([0.0, 0.0, z])
            P = np.array(upl.get_local_placement(e.ObjectPlacement), dtype=float)
            P[:3, 3] /= g.mon
            item = g.item(rmap, np.linalg.inv(P) @ m.M @ T)
            trig += sum(len(s.trigona()) for s in st)
            pds = e.Representation
            if chrisi[pds.id()] > 1:
                rep = f.create_entity(
                    "IfcShapeRepresentation", rep.ContextOfItems, "Body", "MappedRepresentation", [item]
                )
                e.Representation = f.create_entity("IfcProductDefinitionShape", None, None, (rep,))
            else:
                palia += [x.id() for x in rep.Items]
                rep.Items = (item,)
                rep.RepresentationType = "MappedRepresentation"
            kt_typou = KLASI_TYPOU.get(e.is_a())
            if kt_typou and uel.get_type(e) is None:
                kl_t = f"{kt_typou}/{eidos}/{hashlib.sha256(_apotypoma(rmap).encode()).hexdigest()[:16]}"
                neos = kl_t not in g.typoi
                pre = getattr(e, "PredefinedType", None) or "NOTDEFINED"
                eidos_typou = getattr(e, "ObjectType", None) or eidos
                x, xx, xz = np.ptp(np.array(rmap.MappedRepresentation.Items[0].Coordinates.CoordList), axis=0) / g.mon
                t, occ = g.typos(
                    kt_typou, kl_t, f"{(e.Name or eidos).split(' · ')[-1].split('.')[0]}_{x:.0f}x{xx:.0f}x{xz:.0f}"
                    if eidos not in (kt.TYPIKO, kt.PROTO, kt.TERMATIKO) else f"{eidos_typou}_{eidos}_{x:.0f}x{xz:.1f}",
                    PredefinedType=pre, ElementType=eidos_typou,
                )  # fmt: skip
                if neos:
                    t.RepresentationMaps = (rmap,)
                    if eidos == kt.YALOPINAKAS and kat is not None:
                        synthesi = kt.perigrafi_synthesis(kt.synthesi_tzamiou(m.p, kat))
                        pachos = kat["tzami_pachos"] if m.p.tzami_pachos is None else m.p.tzami_pachos
                        t.Name = f"{(e.Name or eidos).split('.')[0]}_{x:.0f}x{xz:.0f}_{pachos:g}"
                        if synthesi:
                            t.Name += "_" + synthesi.split(", ")[1]
                            t.Description = f"υαλοπίνακας {synthesi}"
                        t.HasPropertySets = _psets_yalopinaka(g, kl_t, m.p, kat, x, xz)
                occ.append(e)
            if eidos == kt.YALOPINAKAS:
                _yliko(f, g, e, yl_tz)
        # μέτρα: πλάτος της κάσας, ύψος μαζί με το κουτί
        prin = [float(x or 0) / g.mon for x in (w.OverallWidth, w.OverallHeight)]
        nea = [
            a if abs(a - b) <= r.anoxi_onomastikou else b
            for a, b in zip(prin, (m.p.platos, k.ypsos_synoliko), strict=True)
        ]
        w.OverallWidth, w.OverallHeight = (round(x * g.mon, 7) for x in nea)
        ypar = uel.get_type(w)
        if kat is None:
            onoma_typou = ypar.Name if ypar else None
        elif ypar is None:
            t, occ = _typos_koufomatos(g, m, k, kat)
            occ.append(w)
            onoma_typou = t.Name
        else:
            onoma_typou = ypar.Name
            pset = g.pset(f"{w.GlobalId}/{PSET}", PSET, _times(g, m, k, kat))
            f.create_entity(
                "IfcRelDefinesByProperties",
                GlobalId=g.gid(f"{w.GlobalId}/rel/{PSET}"),
                RelatedObjects=(w,),
                RelatingPropertyDefinition=pset,
            )
        tyl = kt.tyligma(m.p.ypsos, kat_r) if m.p.rolo else None
        if tyl and tyl.krisi != kt.CHORA:
            m.proeidopoiiseis.append(_minyma_rolou(tyl, float(kat_r["aeras_rolou"])))
        if tyl:
            m.proeidopoiiseis += kt.ektos_orion_rolou(m.p.platos, tyl.ypsos, kat_r)
        grammes.append(
            {
                "GlobalId": w.GlobalId,
                "Name": w.Name,
                "oikogeneia": m.oikogeneia,
                "typos": onoma_typou,
                "mono_rolo": kat is None,
                "parametroi": asdict(m.p),
                "eleythero": kt.eleythero(m.p, kat) if kat else None,
                "fyllo_mm": kt.diastaseis_fyllou(m.p, kat) if kat else None,
                "y_kourtinas": m.y_kourtinas,
                "y_kourtinas_prin": m.y_kourtinas_prin,
                "overall_prin": [round(x, 1) for x in prin],
                "overall": [round(x, 1) for x in nea],
                "tzami_m2": round(k.emvado_tzamiou_mm2 / 1e6, 4) if kat else None,
                "trigona_prin": m.trigona_prin,
                "trigona": trig,
                "kommatia": len(ergasies),
                "plaisio": np.round(m.M, 4).tolist(),
                "rolo_ypsos_mm": round(tyl.ypsos, 1) if tyl else None,
                "rolo_grammi_mm": tyl.grammi if tyl else None,
                "rolo_anoichto_mm": round(tyl.diametros, 1) if tyl and tyl.diametros is not None else None,
                "rolo_chora": tyl.chora if tyl else None,
                "rolo_krisi": tyl.krisi if tyl else None,
                "rolo_alles_piges": _alles_piges(tyl) if tyl else None,
                "fyllarakia": len(k.fyllarakia),
                "proeidopoiiseis": m.proeidopoiiseis,
            }
        )
    _syndese_nea(prosthetes)
    g.syndese()
    svista = _skoupise(f, palia)
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    anafora = {
        "ergaleio": ERGALEIO,
        "eisodos": {"arxeio": eisodos.name, "sha256": sha256_arxeiou(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": sha256_arxeiou(exodos)},
        "rythmiseis": asdict(r),
        "synopsi": {
            "koufomata": len(grammes),
            "paraleipseis": len(paraleipseis),
            "nea_stoicheia": dict(Counter(str(p.ObjectType or p.is_a()) for _, p in prosthetes)),
            "rolo": dict(Counter(x["rolo_krisi"] for x in grammes if x["rolo_krisi"])),
            "oikogeneies": dict(Counter(x["oikogeneia"] for x in grammes)),
            "typoi_koufomaton": len({x["typos"] for x in grammes if x["typos"]}),
            "koina_schimata": len(g.maps),
            "trigona_prin": sum(x["trigona_prin"] for x in grammes),
            "trigona": sum(x["trigona"] for x in grammes),
            "trigona_sto_arxeio": g.trigona_maps,
            "ontotites_pou_efygan": svista,
        },
        "koufomata": grammes,
        "paraleipseis": paraleipseis,
    }
    return Apotelesma(exodos, anafora)


def _apotypoma(rmap: Any) -> str:
    return "|".join(str(i.Coordinates.CoordList) + str(i.CoordIndex) for i in rmap.MappedRepresentation.Items)


def _yliko(f: Any, g: _Grafi, e: Any, yliko: Any) -> None:
    """Ο υαλοπίνακας παίρνει δικό του υλικό· η παλιά σχέση μένει για τα άλλα της στοιχεία."""
    for rel in list(e.HasAssociations):
        if not rel.is_a("IfcRelAssociatesMaterial"):
            continue
        if rel.RelatingMaterial == yliko:
            return
        alla = [x for x in rel.RelatedObjects if x != e]
        if alla:
            rel.RelatedObjects = alla
        else:
            f.remove(rel)
    kl = f"yliko/{yliko.Name}"
    rel = next(
        (x for x in f.get_inverse(yliko) if x.is_a("IfcRelAssociatesMaterial") and x.GlobalId == g.gid(kl)), None
    )
    if rel is None:
        f.create_entity("IfcRelAssociatesMaterial", GlobalId=g.gid(kl), RelatedObjects=(e,), RelatingMaterial=yliko)
    else:
        rel.RelatedObjects = (*rel.RelatedObjects, e)
