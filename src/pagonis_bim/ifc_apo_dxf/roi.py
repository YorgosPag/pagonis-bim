"""IFC από DXF, όταν υπάρχει το αρχικό IFC: αντίγραφό του όπου περνά μόνο ό,τι άλλαξε στο σχέδιο (ΡΟΗ-3D-07).

Το «τι άλλαξε» δεν βγαίνει από τα κρυφά στοιχεία του DXF. Το αρχικό IFC εξάγεται ξανά στη μνήμη και κάθε οντότητα του
σχεδίου συγκρίνεται με τη δική της. Στο τέλος εξάγεται και το νέο IFC και συγκρίνεται με το σχέδιο: αν κάτι διαφέρει
χωρίς να το λέει η αναφορά, δεν γράφεται αρχείο."""

from __future__ import annotations

import json
import uuid
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np
from ezdxf import units
from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError

from ..dxf3d import sxima as sx
from ..dxf3d.dxf import ftiaxe
from ..dxf3d.eisodos import LEIPEI, ROLOI, elegxe
from ..dxf3d.montelo import ANOIGMA, KOUFOMATA, diavase
from ..dxf3d.taftotita import ANTIGRAFO, NEO, Antikeimeno, taftotites
from ..dxf3d.theasi import arnisou_theasi
from ..dxf3d.xdata import stoixeia
from ..entoles_koina.feron import loadbearing
from ..ifc_koina import guid_apo
from ..katopseis.ifc import sha256
from .efarmogi import Efarmogi
from .geitonia import Oria, den_tairiazoun, ogkos_tomis
from .sxima import Apotypoma, Pinakas, akinito, apotypoma, diafora, idio_sxima, soma

ORIA = Oria()
NS = uuid.UUID("a7d3f0c2-5b18-4e6f-8c94-2f7b1d9e0652")  # ΡΟΗ-3D-07: χώρος ονομάτων για τα νέα GlobalId
FEROUSES = ("IfcBeam", "IfcColumn", "IfcSlab", "IfcFooting", "IfcPile", "IfcMember", "IfcStair", "IfcStairFlight")
KATO_APO_TI_STATHMI = 0.5  # m, όπως στο `dxf-elegxos`
KENTRA = ("efarmostikan", "epivevaiose", "den_efarmostikan", "statikos_elegxos")
TITLOI = {
    "den_efarmostikan": "Δεν εφαρμόστηκαν",
    "epivevaiose": "Επιβεβαίωσε",
    "statikos_elegxos": "Θέλουν στατικό έλεγχο",
    "efarmostikan": "Εφαρμόστηκαν",
}


class _Roi:
    def __init__(self, ifc: Path, sha: str, nimata: int | None, oria: Oria) -> None:
        self.oria = oria
        mo = diavase(ifc, nimata)
        self.f, self.sha, self.nimata = mo.f, sha, nimata
        d = ftiaxe(mo, sha, mo.stoixeia, defaultdict(list))
        self.palia = _ana_gid(d)
        if len(self.palia) != len(mo.stoixeia):
            raise ValueError("το IFC έχει στοιχεία με τον ίδιο GlobalId")
        self.s = {s.gid: s for s in mo.stoixeia}
        self.ef = Efarmogi(self.f)
        self.orofoi = sorted(
            ((float(self.ef.kosmos(o.ObjectPlacement)[2, 3]), o) for o in self.f.by_type("IfcBuildingStorey")),
            key=lambda x: x[0],
        )
        self.an: dict[str, list[dict[str, Any]]] = {k: [] for k in KENTRA}
        self.empodia: list[str] = []  # όσα κρατούν το IFC μη εγκρίσιμο
        self.kin: dict[str, Pinakas] = {g: np.eye(4) for g in self.palia}
        self.perimeno: dict[str, Any] = dict(self.palia)  # GlobalId → οντότητα που πρέπει να βγει από το νέο IFC
        self.vasi = dict(self.palia)  # αρχική οντότητα, και για αντίγραφα ανοιγμάτων που δεν είναι στο σχέδιο
        self.antigrafa_pou_akolouthoun: set[str] = set()
        self._ap: dict[int, Apotypoma | None] = {}

    # --- βοηθητικά ----------------------------------------------------------------------------------------------

    def ap(self, e: Any) -> Apotypoma | None:
        if id(e) not in self._ap:
            self._ap[id(e)] = apotypoma(e)
        return self._ap[id(e)]

    def grapse(self, kentro: str, gid: str, ti: str, *, empodio: bool = False) -> None:
        e = self.f.by_guid(gid)
        o = uel.get_container(e, ifc_class="IfcBuildingStorey") or uel.get_container(e)
        self.an[kentro].append(
            {
                "GlobalId": gid,
                "IfcClass": e.is_a(),
                "Name": e.Name,
                "Storey": self.s[gid].orofos if gid in self.s else o.Name if o is not None else None,
                "ti": ti,
            }
        )
        if empodio:
            self.empodia.append(f"{_titlos(e)}: {ti}")

    def orofos(self, z: float) -> Any:
        return next(
            (o for s, o in reversed(self.orofoi) if z >= s - KATO_APO_TI_STATHMI),
            self.orofoi[0][1] if self.orofoi else None,
        )

    def statikos(self, e: Any, ti: str) -> None:
        """Φέρον στοιχείο, ή άνοιγμα σε φέρον στοιχείο, που άλλαξε: πάντα στη λίστα έγκρισης."""
        x = e.VoidsElements[0].RelatingBuildingElement if e.is_a(ANOIGMA) and e.VoidsElements else e
        if (sim := simeiosi_statikou(x)) is not None:
            self.grapse("statikos_elegxos", e.GlobalId, f"{ti}, θέλει στατικό έλεγχο{sim}")

    # --- αλλαγές ------------------------------------------------------------------------------------------------

    def allages(self, sxedio: Mapping[str, Antikeimeno]) -> set[str]:
        """Θέσεις και σχήματα. Επιστρέφει όσα πήραν νέο σώμα, που γράφεται αφού μπουν όλα στη θέση τους."""
        neo_sxima = set()
        for g, a in sxedio.items():
            m = diafora(self.palia[g], a.ontotita)
            if a.layer != self.s[g].layer:
                self.grapse("epivevaiose", g, f"μπήκε στο layer «{a.layer}», στο IFC έμεινε «{self.s[g].layer}»")
            if m is None:
                logos = self.ef.logos_oxi_neo_soma(self.f.by_guid(g))
                if logos is None and soma(a.ontotita) is None:
                    logos = "το σχήμα στο σχέδιο δεν κλείνει, έχει καμπύλη ή δεν είναι όρθιο"
                if logos:
                    self.grapse("den_efarmostikan", g, f"άλλαξε σχήμα: {logos}", empodio=True)
                else:
                    neo_sxima.add(g)
                    self.perimeno[g] = a.ontotita
            elif not akinito(m):
                self.kin[g] = m
                self.perimeno[g] = a.ontotita
        return neo_sxima

    def anoigmata(self, akolouthei: set[str], neo_sxima: set[str]) -> None:
        """Άνοιγμα που έμεινε πίσω ενώ το κούφωμα ή ο τοίχος του μετακινήθηκε. Ακολουθεί μόνο αν το ζήτησαν."""
        xrisimopoiithikan = set()
        for o in self.f.by_type(ANOIGMA):
            g = o.GlobalId
            if g not in self.palia or not o.VoidsElements:
                continue
            forea = o.VoidsElements[0].RelatingBuildingElement.GlobalId
            koufomata = [r.RelatedBuildingElement.GlobalId for r in o.HasFillings]
            for x, ti in [*((k, "κούφωμα") for k in koufomata), (forea, "τοίχος ή πλάκα")]:
                if x not in self.kin or np.abs(self.kin[x] - self.kin[g]).max() <= 1e-4:
                    continue
                if ti != "κούφωμα" and (akinito(self.kin[x]) or not akinito(self.kin[g]) or koufomata):
                    continue  # το άνοιγμα μετακινήθηκε μόνο του ή μαζί με το κούφωμα: το κρίνει ο έλεγχος τομής
                if {g, x, *koufomata} & akolouthei:
                    xrisimopoiithikan |= {g, x, *koufomata} & akolouthei
                    if g in neo_sxima or not akinito(self.kin[g]):
                        self.grapse("epivevaiose", g, f"άλλαξε και το ίδιο, δεν ακολούθησε το {ti}", empodio=True)
                        break
                    self.kin[g] = self.kin[x]
                    self.perimeno[g] = self.kin[x]
                    self.grapse("efarmostikan", g, f"ακολούθησε: {_titlos(self.f.by_guid(x))}")
                    self.statikos(o, "άνοιγμα που μετακινήθηκε")
                else:
                    self.grapse(
                        "epivevaiose",
                        x,
                        f"μετακινήθηκε χωρίς το άνοιγμά του «{o.Name or g}». Πρόταση: να ακολουθήσει το άνοιγμα "
                        f"(--akolouthei {x})",
                        empodio=True,
                    )
                break
        if x_ := sorted(akolouthei - xrisimopoiithikan - self.antigrafa_pou_akolouthoun):
            raise ValueError(f"--akolouthei χωρίς άνοιγμα που έμεινε πίσω: {', '.join(x_)}")

    def kopsimo(self, meta: Mapping[str, Apotypoma]) -> None:
        """Κάθε άνοιγμα που άλλαξε, το ίδιο ή ο τοίχος του, πρέπει να κόβει όσο έκοβε."""
        for o in self.f.by_type(ANOIGMA):
            g = o.GlobalId
            if g not in self.palia or not o.VoidsElements or g not in meta:
                continue
            forea = o.VoidsElements[0].RelatingBuildingElement
            h = forea.GlobalId
            if h not in meta or (meta[g] is self.ap(self.palia[g]) and meta[h] is self.ap(self.palia[h])):
                continue
            a, b = self.ap(self.palia[g]), self.ap(self.palia[h])
            if a is None or b is None or (prin := ogkos_tomis(a, b)) <= 1e-9:
                continue
            tora = ogkos_tomis(meta[g], meta[h]) / max(prin / a_embado(a) * a_embado(meta[g]), 1e-9)
            if tora < self.oria.kopsimo:
                ti = "δεν κόβει πια" if tora < 0.01 else f"κόβει μόνο κατά {tora:.0%}"
                self.grapse("epivevaiose", g, f"{ti}: {_titlos(forea)}", empodio=True)

    # --- αντίγραφα και νέα --------------------------------------------------------------------------------------

    def antigrafa(self, lista: Sequence[Antikeimeno], akolouthei: set[str], meta: dict[str, Apotypoma]) -> None:
        nea: dict[str, tuple[str, Any]] = {}  # νέος GlobalId → (αρχικός, στοιχείο)
        for a in lista:
            assert a.gid is not None
            e = self.f.by_guid(a.gid)
            if e.is_a("IfcSpace"):
                self.grapse("den_efarmostikan", a.gid, "αντίγραφο χώρου: οι χώροι ορίζονται στο μοντέλο", empodio=True)
                continue
            m = diafora(self.palia[a.gid], a.ontotita)
            logos = self.ef.logos_oxi_neo_soma(e) if m is None else None
            if m is None and logos is None and soma(a.ontotita) is None:
                logos = "το σχήμα στο σχέδιο δεν κλείνει, έχει καμπύλη ή δεν είναι όρθιο"
            if logos:
                self.grapse("den_efarmostikan", a.gid, f"αντίγραφο με άλλο σχήμα: {logos}", empodio=True)
                continue
            n = self._antigrafo(e, a.handle, np.eye(4) if m is None else m)
            if m is None:
                s = soma(a.ontotita)
                assert s is not None
                self.ef.neo_soma(n, s)
            self.perimeno[n.GlobalId] = a.ontotita
            if (t := self.ap(a.ontotita)) is not None:
                meta[n.GlobalId] = t
            nea[n.GlobalId] = (a.gid, n)
            self.grapse("efarmostikan", n.GlobalId, f"αντίγραφο του {a.gid}, με νέο κωδικό")
            self.statikos(n, "νέο αντίγραφο")
        for g, (palio, n) in list(nea.items()):  # κούφωμα που αντιγράφηκε χωρίς το άνοιγμά του
            arx = self.f.by_guid(palio)
            if not getattr(arx, "FillsVoids", None):
                continue
            o = arx.FillsVoids[0].RelatingOpeningElement
            if self._pou_xoraei(meta.get(g), {x: v for x, v in nea.items() if v[1].is_a(ANOIGMA)}, meta):
                continue
            if g not in akolouthei:
                self.grapse(
                    "epivevaiose",
                    g,
                    f"αντίγραφο κουφώματος χωρίς άνοιγμα. Πρόταση: αντίγραφο και του ανοίγματος (--akolouthei {g})",
                    empodio=True,
                )
                continue
            self.antigrafa_pou_akolouthoun.add(g)
            m = self.ef.kosmos(n.ObjectPlacement) @ np.linalg.inv(self.ef.kosmos(arx.ObjectPlacement))
            q = self._antigrafo(o, g, m)
            if (p := self.ap(self.palia[o.GlobalId])) is not None and abs(m[2, 2] - 1) < 1e-9:
                meta[q.GlobalId] = _metakinise(p, m)
            self.perimeno[q.GlobalId] = m
            nea[q.GlobalId] = (o.GlobalId, q)
            self.vasi[q.GlobalId] = self.palia[o.GlobalId]
            self.grapse("efarmostikan", q.GlobalId, f"αντίγραφο ανοίγματος για το {g}")
        for g, (palio, n) in nea.items():
            if n.is_a(ANOIGMA):
                self._syndese_anoigma(g, palio, n, nea, meta)
            elif n_an := len(getattr(self.f.by_guid(palio), "HasOpenings", None) or ()):
                k = sum(
                    self.f.by_guid(x[0]).VoidsElements[0].RelatingBuildingElement.GlobalId == palio
                    for x in nea.values()
                    if x[1].is_a(ANOIGMA) and self.f.by_guid(x[0]).VoidsElements
                )
                if k < n_an:
                    self.grapse("epivevaiose", g, f"το αρχικό έχει {n_an} ανοίγματα, στο αντίγραφο ήρθαν {k}")

    def _antigrafo(self, e: Any, kleidi: str, m: Pinakas) -> Any:
        def neo(k: str) -> str:
            return guid_apo(NS, f"{self.sha}/{kleidi}", k)

        o = uel.get_container(e, ifc_class="IfcBuildingStorey")
        if e.is_a(ANOIGMA):
            n = self.ef.antigrafo(e, neo, m, self.orofoi[0][1])
            self.kin[n.GlobalId] = np.eye(4)  # είναι ήδη στη θέση του, δεν ακολουθεί τον τοίχο που θα κόψει
            return n
        z = float(self.ef.kosmos(e.ObjectPlacement)[2, 3])
        dz = float((m @ np.array([*self.ef.kosmos(e.ObjectPlacement)[:3, 3], 1.0]))[2]) - z
        o = self._neos_orofos(o, dz)
        if o is None:
            raise ValueError(f"{_titlos(e)}: το αντίγραφο δεν έχει όροφο")
        n = self.ef.antigrafo(e, neo, m, o)
        self.ef.ston_orofo(n, o, neo("orofos"))
        return n

    def _neos_orofos(self, o: Any, dz: float) -> Any:
        """Ο όροφος μετά από μετακίνηση καθ' ύψος: ό,τι ήταν στη στάθμη του πάει στη στάθμη όπου έφτασε."""
        if o is None or abs(dz) <= 1e-3:
            return o
        return self.orofos(next(z for z, x in self.orofoi if x == o) + dz)

    def _pou_xoraei(self, a: Apotypoma | None, nea: Mapping[str, Any], meta: Mapping[str, Apotypoma]) -> str | None:
        y = [(ogkos_tomis(a, meta[g]), g) for g in nea if g in meta] if a is not None else []
        v, g = max(y, default=(0.0, None))
        return g if v > 1e-6 else None

    def _syndese_anoigma(
        self, g: str, palio: str, n: Any, nea: Mapping[str, tuple[str, Any]], meta: Mapping[str, Apotypoma]
    ) -> None:
        arx = self.f.by_guid(palio)
        forea = arx.VoidsElements[0].RelatingBuildingElement if arx.VoidsElements else None
        # πρώτα το αντίγραφο του δικού του τοίχου, μετά ο ίδιος ο τοίχος, μετά όποιος ίδιας κλάσης
        seires = [
            [x for x, (p, _) in nea.items() if forea is not None and p == forea.GlobalId],
            [forea.GlobalId] if forea is not None else [],
            [e.GlobalId for e in self.f.by_type(forea.is_a())] if forea is not None else [],
        ]
        h = next((y for s in seires if (y := self._pou_xoraei(meta.get(g), dict.fromkeys(s), meta))), None)
        if h is None:
            self.grapse("epivevaiose", g, "άνοιγμα που δεν πέφτει πάνω σε τοίχο ή πλάκα, δεν κόβει", empodio=True)
        else:
            self.ef.kopse(self.f.by_guid(h), n, guid_apo(NS, f"{self.sha}/{g}", "kovei"))
            self.statikos(n, "νέο άνοιγμα")
        k = {x: v for x, v in nea.items() if any(v[1].is_a(c) for c in KOUFOMATA) and not v[1].FillsVoids}
        if (y := self._pou_xoraei(meta.get(g), k, meta)) is not None:
            self.ef.gemise(n, self.f.by_guid(y), guid_apo(NS, f"{self.sha}/{g}", "gemizei"))

    def nea(self, lista: Sequence[Antikeimeno], meta: dict[str, Apotypoma]) -> list[dict[str, str]]:
        """Όσα σχεδιάστηκαν από την αρχή. Στοιχείο γίνονται μόνο σε layer που λέει καθαρά τι είναι."""
        klaseis: dict[str, set[str]] = defaultdict(set)
        for x in self.s.values():
            klaseis[x.layer].add(x.klasi)
        soma_ctx = next(
            (
                r.ContextOfItems
                for r in self.f.by_type("IfcShapeRepresentation")
                if r.RepresentationIdentifier == "Body"
            ),
            None,
        )
        agnosta = []
        for a in lista:
            k = klaseis.get(a.layer) or ({a.layer} if klasi_stoixeiou(self.f.schema_identifier, a.layer) else set())
            s = soma(a.ontotita)
            logos = (
                "το layer δεν λέει ποιο είδος στοιχείου είναι"
                if len(k) != 1
                else "θέλει τύπο ή στοιχείο όπου ανήκει, και μπαίνει στο μοντέλο"
                if not klasi_stoixeiou(self.f.schema_identifier, klasi := next(iter(k)))
                or any(klasi == x for x in (*KOUFOMATA, ANOIGMA))
                else "το σχήμα δεν κλείνει, έχει καμπύλη ή δεν έχει ύψος"
                if s is None or soma_ctx is None or not self.orofoi
                else None
            )
            if logos:
                agnosta.append({"handle": a.handle, "layer": a.layer, "typos": a.ontotita.dxftype(), "ti": logos})
                continue
            assert s is not None
            t = self.ap(a.ontotita)
            assert t is not None
            gid = guid_apo(NS, f"{self.sha}/{a.handle}", "neo")
            o = self.orofos(t.z0)
            n = self.ef.neo_stoixeio(next(iter(k)), gid, s, o, soma_ctx)
            self.ef.ston_orofo(n, o, guid_apo(NS, gid, "orofos"))
            for y in self.f.by_type("IfcPresentationLayerAssignment"):
                if y.Name == a.layer:
                    y.AssignedItems = [*y.AssignedItems, n.Representation.Representations[0]]
                    break
            self.perimeno[gid], meta[gid] = a.ontotita, t
            self.grapse("efarmostikan", gid, f"νέο στοιχείο από το layer «{a.layer}»")
            self.grapse("epivevaiose", gid, "νέο στοιχείο χωρίς όνομα, υλικό και ιδιότητες")
            self.statikos(n, "νέο στοιχείο")
        return agnosta

    # --- σβησμένα -----------------------------------------------------------------------------------------------

    def diagrafes(self, leipoun: set[str], diagrafi: set[str]) -> dict[str, list[dict[str, Any]]]:
        if x := sorted(diagrafi - leipoun):
            raise ValueError(f"--diagrafi για στοιχείο που υπάρχει στο σχέδιο ή δεν υπάρχει στο IFC: {', '.join(x)}")
        r: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for g in sorted(leipoun):
            s, nai = self.s[g], g in diagrafi
            r[s.orofos or "χωρίς όροφο"].append(
                {"GlobalId": g, "IfcClass": s.klasi, "Name": s.onoma, "diagrafike": nai}
            )
            if nai:
                e = self.f.by_guid(g)
                an = [x.RelatedOpeningElement for x in getattr(e, "HasOpenings", None) or ()]
                if y := [o.GlobalId for o in an if o.GlobalId not in diagrafi]:
                    raise ValueError(f"{_titlos(e)}: έχει ανοίγματα που δεν ζητήθηκε να σβηστούν: {', '.join(y)}")
                self.statikos(e, "σβήστηκε")
        for g in sorted(diagrafi, key=lambda g: not self.f.by_guid(g).is_a(ANOIGMA)):  # πρώτα τα ανοίγματα
            self.ef.svise(self.f.by_guid(g))
            del self.perimeno[g]
        return dict(r)


def klasi_stoixeiou(sxima: str, k: str) -> bool:
    """Όνομα κλάσης του σχήματος IFC που γίνεται στοιχείο."""
    try:
        d = ifcopenshell.schema_by_name(sxima).declaration_by_name(k)
    except RuntimeError:
        return False
    y: Any = d.as_entity()
    if y is None or y.is_abstract():
        return False
    while y is not None and y.name() != "IfcElement":
        y = y.supertype()
    return y is not None


def simeiosi_statikou(e: Any) -> str | None:
    """None όταν δεν είναι φέρον. Αλλιώς κενό, ή σημείωση ότι το μοντέλο δεν το γράφει."""
    lb = loadbearing(e)
    if lb is False or not (lb or e.is_a("IfcWall") or any(e.is_a(k) for k in FEROUSES)):
        return None
    return "" if lb else ", το μοντέλο δεν γράφει αν είναι φέρον"


def a_embado(a: Apotypoma) -> float:
    return max(float(a.katopsi.area) * (a.z1 - a.z0), 1e-12)


def _metakinise(a: Apotypoma, m: Pinakas) -> Apotypoma:
    from shapely.affinity import affine_transform

    k = affine_transform(a.katopsi, [m[0, 0], m[0, 1], m[1, 0], m[1, 1], m[0, 3], m[1, 3]])
    return Apotypoma(k, a.z0 + float(m[2, 3]), a.z1 + float(m[2, 3]))


def _titlos(e: Any) -> str:
    return f"{e.is_a()} «{e.Name or ''}» {e.GlobalId}"


def _ana_gid(d: Any) -> dict[str, Any]:
    return {str(stoixeia(e)["GlobalId"]): e for e in d.modelspace()}


def _diavase_sxedio(dxf: Path, ifc: Path, sha: str, roloi: Mapping[str, Sequence[str]]) -> Any:
    try:
        d = readfile(dxf)
    except DXFError as e:
        raise ValueError(f"{dxf.name}: δεν διαβάστηκε: {e}") from e
    arnisou_theasi(d, dxf.name)
    if d.units != units.M:
        raise ValueError(f"{dxf.name}: η μονάδα σχεδίου είναι {units.decode(d.units)}, το `dxf-3d` γράφει m")
    pigi = dict(d.header.custom_vars.properties).get("IFC sha256")
    if pigi != sha:
        raise ValueError(f"{dxf.name}: δεν βγήκε από το {ifc.name} (sha256 σχεδίου {str(pigi)[:12]}, IFC {sha[:12]})")
    r = elegxe([dxf], ifc=ifc, roloi=roloi)
    leipei = [e for e in r["evrimata"] if e["eidos"] == LEIPEI and e["kodikos"] != "diplos_kodikos"]
    if leipei:
        t = "\n  ".join(
            f"{e['orofos'] or 'όλο το αρχείο'}: {e['keimeno']}"
            + (f" ({', '.join(e['stoixeia'][:8])})" if e["stoixeia"] else "")
            for e in leipei
        )
        raise ValueError(f"{dxf.name}: ο έλεγχος εισόδου βρήκε ότι λείπουν:\n  {t}")
    return d


def stise(
    dxf: Path,
    ifc: Path,
    exodos: Path,
    *,
    diagrafi: Sequence[str] = (),
    akolouthei: Sequence[str] = (),
    nimata: int | None = None,
    roloi: Mapping[str, Sequence[str]] = ROLOI,
    oria: Oria = ORIA,
) -> dict[str, Any]:
    """Γράφει το νέο IFC και δίπλα του την αναφορά (.json, .txt). Ποτέ πάνω σε αρχείο που υπάρχει."""
    exodoi = [exodos, *(exodos.with_name(f"{exodos.stem}_apo_dxf{x}") for x in (".json", ".txt"))]
    if exodos.suffix.lower() != ".ifc":
        raise ValueError(f"η έξοδος πρέπει να είναι .ifc, όχι «{exodos.name}»")
    if y := [p.name for p in exodoi if p.exists()]:
        raise ValueError(f"υπάρχουν ήδη: {', '.join(y)}. Δεν γράφω πάνω σε αρχείο που υπάρχει")
    sha = sha256(ifc)
    d = _diavase_sxedio(dxf, ifc, sha, roloi)
    r = _Roi(ifc, sha, nimata, oria)

    sxedio: dict[str, Antikeimeno] = {}
    antigrafa, nea = [], []
    for a in taftotites(d.modelspace()).ola:
        if a.katastasi == NEO:
            nea.append(a)
        elif a.gid not in r.palia:
            raise ValueError(f"το {a.gid} του σχεδίου δεν υπάρχει στο {ifc.name}")
        elif a.katastasi == ANTIGRAFO:
            antigrafa.append(a)
        else:
            sxedio[str(a.gid)] = a
    palia_gids = set(r.palia)

    neo_sxima = r.allages(sxedio)
    ak = set(akolouthei)
    meta: dict[str, Apotypoma] = {}
    for g in sxedio:
        e = r.perimeno[g]
        t = r.ap(r.palia[g] if e is r.palia[g] else e)
        if t is not None:
            meta[g] = t
    # τα αντίγραφα βγαίνουν από την αρχική θέση, πριν μετακινηθεί το πρωτότυπο
    r.antigrafa(antigrafa, ak, meta)
    r.anoigmata(ak, neo_sxima)
    for g in sxedio:
        if isinstance(r.perimeno[g], np.ndarray) and (p := r.ap(r.palia[g])) is not None:
            meta[g] = _metakinise(p, r.perimeno[g])
    r.ef.metakinise({g: m for g, m in r.kin.items()})
    for g, m in r.kin.items():
        if g not in sxedio or akinito(m) or isinstance(r.perimeno[g], np.ndarray):
            continue
        e = r.f.by_guid(g)
        r.grapse("efarmostikan", g, _perigrafi(m))
        o = uel.get_container(e, ifc_class="IfcBuildingStorey")
        n = r._neos_orofos(o, float(sxedio_z(sxedio[g].ontotita) - sxedio_z(r.palia[g])))
        if o is not None and n is not None and n != o and e.ContainedInStructure:
            r.ef.ston_orofo(e, n, guid_apo(NS, f"{sha}/{g}", "orofos"))
            r.grapse("epivevaiose", g, f"πέρασε από τον όροφο «{o.Name}» στον «{n.Name}»")
        r.statikos(e, "μετακινήθηκε")
    for g in sorted(neo_sxima):
        e, s = r.f.by_guid(g), soma(sxedio[g].ontotita)
        assert s is not None
        qto = r.ef.neo_soma(e, s)
        r.grapse(
            "efarmostikan",
            g,
            "νέο σχήμα από το σχέδιο" + (f", σβήστηκαν οι παλιές ποσότητες {', '.join(qto)}" if qto else ""),
        )
        _paxos(r, g, e, sxedio[g].ontotita)
        r.statikos(e, "άλλαξε σχήμα")
    r.kopsimo(meta)
    agnosta = r.nea(nea, meta)

    prin = {g: t for g in palia_gids if (t := r.ap(r.palia[g])) is not None}
    foreis = {
        g: (prin[g], meta[g]) for g in sxedio if g in prin and g in meta and _allaxe(r, g) and _einai_foreas(r, g)
    }
    alla = {g for g in meta if not r.f.by_guid(g).is_a(ANOIGMA) and not r.f.by_guid(g).is_a("IfcSpace")}
    gemismata = {
        (o.VoidsElements[0].RelatingBuildingElement.GlobalId, x.RelatedBuildingElement.GlobalId)
        for o in r.f.by_type(ANOIGMA)
        if o.VoidsElements
        for x in o.HasFillings
    }
    for g, h, ti in den_tairiazoun(foreis, prin, {x: meta[x] for x in alla}, oria):
        if (g, h) not in gemismata and not (h in foreis and h < g):
            r.grapse("epivevaiose", h, f"{ti}: {_titlos(r.f.by_guid(g))}")
    diagrammena = r.diagrafes(palia_gids - sxedio.keys(), set(diagrafi))

    exodos.parent.mkdir(parents=True, exist_ok=True)
    tmp = exodos.with_name(exodos.stem + ".tmp.ifc")
    try:
        r.f.write(str(tmp))
        elegxos_epistrofis(tmp, r.perimeno, r.vasi, r.nimata)
        an = {
            "ekdosi": 1,
            "dxf": {"arxeio": dxf.name, "sha256": sha256(dxf)},
            "arxiko_ifc": {"arxeio": ifc.name, "sha256": sha},
            "neo_ifc": {"arxeio": exodos.name, "sha256": sha256(tmp)},
            "oria": asdict(oria),  # δική μας επιλογή, χωρίς πηγή
            "egkrisimo": not r.empodia,
            "empodia": r.empodia,
            **r.an,
            "agnosta": agnosta,
            "diagrafikan_sto_sxedio": diagrammena,
        }
        tmp.rename(exodos)
    finally:
        tmp.unlink(missing_ok=True)
    exodoi[1].write_text(json.dumps(an, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    exodoi[2].write_text(keimeno(an), encoding="utf-8", newline="\n")
    return an


def sxedio_z(e: Any) -> float:
    a = apotypoma(e)
    return a.z0 if a is not None else 0.0


def _allaxe(r: _Roi, g: str) -> bool:
    return r.perimeno.get(g) is not r.palia[g]


def _einai_foreas(r: _Roi, g: str) -> bool:
    e = r.f.by_guid(g)
    return any(e.is_a(k) for k in ("IfcWall", "IfcSlab", "IfcColumn", "IfcBeam", "IfcRoof"))


def _perigrafi(m: Pinakas) -> str:
    if np.abs(m[:3, :3] - np.eye(3)).max() > 1e-9:
        return "στράφηκε και μετακινήθηκε"
    return "μετακινήθηκε κατά ({}) m".format(" , ".join(f"{x:.3f}".replace(".", ",") for x in m[:3, 3] + 0.0))


def _paxos(r: _Roi, g: str, e: Any, neo: Any) -> None:
    """Νέο πάχος με τις παλιές στρώσεις υλικού: το ποια στρώση άλλαξε το ξέρει μόνο ο αρχιτέκτονας."""
    m: Any = uel.get_material(e, should_skip_usage=True)
    s = soma(neo)
    if m is None or not m.is_a("IfcMaterialLayerSet") or s is None or len(s.prismata) != 1:
        return
    k, z0, z1 = s.prismata[0]
    tora, ylika = sx.paxos(k, z1 - z0), sum(float(x.LayerThickness) for x in m.MaterialLayers) * r.ef.k
    if abs(tora - ylika) > 1e-3:
        t = f"πάχος στο σχέδιο {tora:.3f} m, οι στρώσεις του υλικού δίνουν {ylika:.3f} m".replace(".", ",")
        r.grapse("epivevaiose", g, t)


def elegxos_epistrofis(tmp: Path, perimeno: Mapping[str, Any], vasi: Mapping[str, Any], nimata: int | None) -> None:
    """Το νέο IFC εξάγεται ξανά και κάθε στοιχείο συγκρίνεται με ό,τι έπρεπε να βγει."""
    mo = diavase(tmp, nimata)
    nea = _ana_gid(ftiaxe(mo, "", mo.stoixeia, defaultdict(list)))
    lathi = [f"λείπει το {g}" for g in perimeno.keys() - nea.keys()]
    lathi += [f"περισσεύει το {g}" for g in nea.keys() - perimeno.keys()]
    for g, p in perimeno.items():
        if g not in nea:
            continue
        if isinstance(p, np.ndarray):
            m = diafora(vasi[g], nea[g])
            ok = m is not None and np.abs(m - p).max() <= 1e-3
        else:
            ok = idio_sxima(p, nea[g])
        if not ok:
            lathi.append(f"άλλο σχήμα ή θέση από το σχέδιο: {_titlos(mo.f.by_guid(g))}")
    if lathi:
        t = "\n  ".join(sorted(lathi)[:20])
        raise ValueError(f"ο αυτοέλεγχος βρήκε {len(lathi)} διαφορές, δεν γράφτηκε IFC:\n  {t}")


def keimeno(an: Mapping[str, Any]) -> str:
    g = [
        f"IFC από DXF: {an['neo_ifc']['arxeio']}",
        f"από {an['dxf']['arxeio']} και {an['arxiko_ifc']['arxeio']}",
        "Εγκρίσιμο: " + ("ναι, μετά τις επιβεβαιώσεις" if an["egkrisimo"] else "ΟΧΙ, πριν απαντηθούν:"),
        *(f"  - {x}" for x in an["empodia"]),
    ]
    for k, titlos in TITLOI.items():
        if an[k]:
            g += ["", f"{titlos}: {len(an[k])}"]
            g += [
                f"  - {x['Storey'] or 'χωρίς όροφο'} · {x['IfcClass']} «{x['Name'] or ''}» {x['GlobalId']}: {x['ti']}"
                for x in an[k]
            ]
    if an["agnosta"]:
        g += ["", f"Νέα σχήματα που δεν έγιναν στοιχεία: {len(an['agnosta'])}"]
        n = Counter((x["layer"], x["ti"]) for x in an["agnosta"])
        g += [f"  - layer «{y}» × {k}: {ti}" for (y, ti), k in sorted(n.items())]
    if an["diagrafikan_sto_sxedio"]:
        n_ = sum(map(len, an["diagrafikan_sto_sxedio"].values()))
        g += ["", f"Διαγράφηκαν στο σχέδιο: {n_}. Μένουν στο IFC, εκτός αν ζητηθεί ένα ένα με --diagrafi"]
        for o, q in sorted(an["diagrafikan_sto_sxedio"].items()):
            g.append(f"  Όροφος {o}")
            g += [
                f"    - {x['IfcClass']} «{x['Name'] or ''}» {x['GlobalId']}"
                + (" · ΣΒΗΣΤΗΚΕ" if x["diagrafike"] else "")
                for x in q
            ]
    return "\n".join(g) + "\n"
