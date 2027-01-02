# mypy: disallow-untyped-calls=False
"""ΜΟΥΦ-06: σπάσιμο υδρορροών σε τεμάχια εμπορίου με μούφα σε κάθε ένωση, σε ΝΕΟ IFC (#249, #85).

Κάθε ``IfcPipeSegment`` μακρύτερο από το μήκος τεμαχίου (``mikos_temaxiou_m`` του προφίλ,
``profil_ylikon/*.json``) αντικαθίσταται από διαδοχικά ``IfcPipeSegment``· σε κάθε ένωση μπαίνει
``IfcPipeFitting`` CONNECTOR (διατομή ``συντελεστής × διάμετρος``, μήκος ``mikos_moufas_syndesis_m``).
Σωλήνας → μούφα → σωλήνας συνδέονται με ``IfcDistributionPort`` + ``IfcRelConnectsPorts`` και μπαίνουν στο ίδιο
``IfcDistributionSystem`` με τον αρχικό σωλήνα. Τα τεμάχια του ίδιου σωλήνα έχουν την ίδια διάμετρο· άρα CONNECTOR
(TRANSITION μόνο όταν ενώνονται σωλήνες διαφορετικής διαμέτρου, κάτι που δεν προκύπτει από σπάσιμο ενός σωλήνα).

* Καμία ένωση δεν μπαίνει μέσα στο πάχος πλάκας ή τοίχου (εκεί μένει η μούφα διέλευσης του ΜΟΥΦ-01)·
  η ένωση μετακινείται προς την αρχή του σωλήνα. Αν δεν γίνεται, καταγράφεται στα ``parakampsi``.
* Μούφες διαστολής (``Pset Pagonis_MoufaDiastolis``): μόνο όταν η ``apostasi_moufon_diastolis_m`` έχει τιμή
  στο προφίλ· ως τότε δεν μπαίνουν και η αναφορά το γράφει στις ``simeioseis`` (καμία επινοημένη τιμή).
* Τεμάχια και μούφες παίρνουν ``IfcMaterial`` και ``Pagonis_ProfilYdrorrois`` (όνομα προφίλ, τιμές). Σωλήνας που δεν
  χρειάζεται σπάσιμο παίρνει τα ίδια μόνο με προφίλ άλλο από το ``geniko`` (χωρίς προφίλ στο IFC εννοείται το
  ``geniko``). Σωλήνας που έχει ήδη άλλο προφίλ δεν αγγίζεται.
* Η είσοδος μόνο διαβάζεται· το αποτέλεσμα γράφεται σε νέο αρχείο. Δεύτερο τρέξιμο στο αποτέλεσμα δεν αλλάζει
  τίποτα (κανένα τεμάχιο δεν ξεπερνά το μήκος).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.system
import ifcopenshell.util.element
import numpy as np
from numpy.typing import NDArray

from ..plegma import plegmata as plegmata_ifc
from .elegxos import _KLASEIS_PLAKAS_TOIXOU, Solinas, _axonas, _kouti, _r, _systima, einai_moufa, parametroi_arxeiou
from .kataskevi import _gid, _Kataskeuastis, _kouti_apo_axona
from .profil import (
    DIASTASEIS,
    PROEPILOGI,
    PROS_EPIVEVAIOSI,
    PSET,
    PSET_KATASKEVASTI,
    fortose,
    idiotites,
    profil_stoixeiou,
)

PROSARMOGEAS = "pagonis_bim.moufes.spasimo 1.1"
ARXEIO = "moufes_spasimo.json"
_BIMA = 0.01  # βήμα μετακίνησης ένωσης έξω από πλάκα / τοίχο (μ)
_ELAXISTO_TEMAXIO = 0.05  # κανένα τεμάχιο κοντύτερο από 5 εκ. (μ)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _mesa(p: NDArray[np.float64], kouta: list[tuple[NDArray[np.float64], NDArray[np.float64]]]) -> bool:
    return any(bool(np.all(p >= k[0] - 1e-9) and np.all(p <= k[1] + 1e-9)) for k in kouta)


def _enoseis(
    s: Solinas, mikos_t: float, mikos_m: float, kouta: list[tuple[NDArray[np.float64], NDArray[np.float64]]]
) -> tuple[list[float], int]:
    """Θέσεις αρχής των ενώσεων (απόσταση από το ``a``) και πλήθος ενώσεων που δεν απέφυγαν πλάκα / τοίχο."""
    mikos = s.mikos
    u = s.u
    thesis: list[float] = []
    mesa = 0
    cur = 0.0
    while mikos - cur > mikos_t + 1e-9:
        e = cur + mikos_t
        if mikos - (e + mikos_m) < _ELAXISTO_TEMAXIO:
            e = mikos - mikos_m - _ELAXISTO_TEMAXIO
        e_arx = e
        while e > cur + _ELAXISTO_TEMAXIO and any(_mesa(s.a + u * x, kouta) for x in (e, e + mikos_m / 2, e + mikos_m)):
            e -= _BIMA
        if any(_mesa(s.a + u * x, kouta) for x in (e, e + mikos_m / 2, e + mikos_m)):
            mesa += 1
            e = e_arx
        thesis.append(e)
        cur = e + mikos_m
    return thesis, mesa


def _omada(e: Any) -> Any | None:
    for r in getattr(e, "HasAssignments", None) or []:
        if r.is_a("IfcRelAssignsToGroup") and r.RelatingGroup.is_a("IfcDistributionSystem"):
            return r.RelatingGroup
    return None


def _geitones(thyra: Any) -> list[Any]:
    return [r.RelatedPort for r in thyra.ConnectedTo or []] + [r.RelatingPort for r in thyra.ConnectedFrom or []]


def _tmima(
    k: _Kataskeuastis,
    f: Any,
    s: Solinas,
    gid0: str,
    orofos: Any,
    keimena: tuple[Any, ...],
    psets: dict[str, dict[str, Any]],
    i: int,
    x0: float,
    x1: float,
    n: int,
) -> Any:
    p0, p1 = s.a + s.u * x0, s.a + s.u * x1
    t = k.stoixeio(
        "IfcPipeSegment",
        f"{keimena[0]} τεμ. {i + 1}/{n}",
        _gid("temaxio", gid0, str(i)),
        [_kouti_apo_axona(p0, p1, s.w, s.n, s.d / 2)],
        orofos,
        predefined_type=keimena[4],
    )
    t.ObjectType, t.Description, t.Tag = keimena[1], keimena[2], keimena[3]
    for onoma, timi in psets.items():
        ps = ifcopenshell.api.pset.add_pset(f, product=t, name=onoma)
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties=timi)
    return t


def _yliko_tou(e: Any) -> Any | None:
    """Το υλικό του στοιχείου: δικό του ή του τύπου του (``IfcMaterial``, σύνολο προφίλ κ.λπ.), ή ``None``."""
    return ifcopenshell.util.element.get_material(e, should_skip_usage=True)


def _onoma_ylikou(y: Any) -> str:
    """Το όνομα για το ``Yliko`` του Pset· σε σύνολο (προφίλ, στρώσεις, συστατικά) τα ονόματα των υλικών του."""
    if y.is_a("IfcMaterial"):
        return str(y.Name)
    meri = (
        getattr(y, "MaterialProfiles", None)
        or getattr(y, "MaterialConstituents", None)
        or getattr(y, "MaterialLayers", None)
    )
    ylika = [m.Material for m in meri] if meri else list(getattr(y, "Materials", None) or [])
    onomata = dict.fromkeys(str(m.Name) for m in ylika if m is not None)
    return ", ".join(onomata) or str(getattr(y, "Name", None) or PROS_EPIVEVAIOSI)


def _vale_profil(f: Any, p: dict[str, Any], stoixeia: list[Any], ylika: dict[int, Any]) -> None:
    """Υλικό και Pset προφίλ. ``ylika``: υλικό ανά στοιχείο (id) που κρατιέται αντί για του προφίλ.

    Καλείται τελευταία: τα GlobalId των νέων οντοτήτων βγαίνουν από τον αύξοντα αριθμό τους και δεν πρέπει να αλλάξουν.
    """
    onoma = p["yliko"]["timi"] or PROS_EPIVEVAIOSI
    omades: dict[int, tuple[Any, list[Any]]] = {}
    koino: Any = None
    for e in stoixeia:
        if _yliko_tou(e) is not None:  # δεν αλλάζει υλικό που δηλώνει ήδη το IFC (και από τον τύπο)
            continue
        y = ylika.get(e.id())
        if y is None:
            if koino is None:
                koino = next((m for m in f.by_type("IfcMaterial") if m.Name == onoma), None)
                koino = koino or f.create_entity("IfcMaterial", Name=onoma)
            y = koino
        omades.setdefault(y.id(), (y, []))[1].append(e)
    for y, mel in omades.values():
        f.create_entity(
            "IfcRelAssociatesMaterial",
            GlobalId=_gid("yliko", p["onoma"], str(y.id())),
            RelatedObjects=mel,
            RelatingMaterial=y,
        )
    koines = idiotites(p)
    for e in stoixeia:
        y = _yliko_tou(e)
        # το ``Yliko`` λέει το υλικό που έχει τελικά το στοιχείο, όχι του προφίλ
        psets = [(PSET, koines if y is None else koines | {"Yliko": _onoma_ylikou(y)})]
        if p["kataskevastis"]["timi"] is not None:
            psets.append((PSET_KATASKEVASTI, {"Manufacturer": p["kataskevastis"]["timi"]}))
        yparxoun = ifcopenshell.util.element.get_psets(e, psets_only=True, should_inherit=False)
        for n, timi in psets:
            if n in yparxoun:
                continue
            ps = ifcopenshell.api.pset.add_pset(f, product=e, name=n)
            ifcopenshell.api.pset.edit_pset(f, pset=ps, properties=timi)


def spasimo(ifc_eisodos: Path, ifc_exodos: Path, profil: str = PROEPILOGI) -> dict[str, Any]:
    """Γράφει στο ``ifc_exodos`` το IFC με τα τεμάχια και τις μούφες· επιστρέφει την αναφορά (λεξικό)."""
    if ifc_exodos.exists() and ifc_exodos.samefile(ifc_eisodos):
        raise ValueError("η έξοδος θα έγραφε πάνω στο IFC εισόδου")
    par = parametroi_arxeiou()
    pr = fortose(profil)
    mikos_t = float(pr["mikos_temaxiou_m"]["timi"])
    mikos_m = float(pr["mikos_moufas_syndesis_m"]["timi"])
    syntel = float(par["syntelestis_megalyteris_diatomis"]["timi"])
    diastoli = pr["apostasi_moufon_diastolis_m"]["timi"]
    lexeis = [str(x) for x in par["lexeis_moufas"]["timi"]]
    if mikos_t <= mikos_m + _ELAXISTO_TEMAXIO:
        raise ValueError("το μήκος τεμαχίου πρέπει να είναι μεγαλύτερο από τη μούφα συν 5 εκ.")

    f = ifcopenshell.open(str(ifc_eisodos))
    megisto_id = max((e.id() for e in f), default=0)
    k = _Kataskeuastis(f)
    gid = lambda e: str(e.GlobalId)  # noqa: E731
    sola: list[Any] = sorted(f.by_type("IfcPipeSegment"), key=gid)
    moufes_dielefsis = [e for e in f.by_type("IfcPipeFitting") if einai_moufa(e, lexeis)]
    gonoi: list[Any] = sorted((e for c in _KLASEIS_PLAKAS_TOIXOU for e in f.by_type(c)), key=gid)
    pl = plegmata_ifc(f, [*sola, *gonoi, *moufes_dielefsis])
    kouta_gonon = [_kouti(pl[g.id()][0]) for g in gonoi if g.id() in pl]
    # οι μούφες διέλευσης (ΜΟΥΦ-01) είναι ήδη μέσα σε πλάκα / τοίχο: μετράνε ως «απαγορευμένη ζώνη» ένωσης
    kouta_gonon += [_kouti(pl[m.id()][0]) for m in moufes_dielefsis if m.id() in pl]

    temaxia: list[dict[str, Any]] = []
    parakampsi: list[dict[str, Any]] = []
    nea: list[Any] = []
    aspastoi: list[Any] = []  # δεν χρειάζονται σπάσιμο, αλλά ανήκουν στο προφίλ
    ylika: dict[int, Any] = {}  # υλικό που κρατιέται, ανά στοιχείο
    enoseis_synolo = 0
    for e in sola:
        s = _axonas(e, *pl[e.id()]) if e.id() in pl else None
        if s is None:
            continue
        palio = profil_stoixeiou(e)
        if palio is not None and palio != profil:
            parakampsi.append({"global_id": gid(e), "onoma": e.Name, "aitia": "ALLO-PROFIL", "profil": palio})
            continue
        # πολυγωνικός σωλήνας (λαιμός, μετατόπιση): κάθε ευθύγραμμο σκέλος σπάει χωριστά, με τη δική του διατομή
        skelh = [Solinas(e, x.a, x.b, x.w, x.n, x.d, s.korifes) for x in s.extra.get("skelh", [])] or [s]
        if len(skelh) == 1 and s.mikos <= mikos_t + 1e-9:
            if profil != PROEPILOGI and palio is None:
                aspastoi.append(e)
            continue
        thesis_skelon = [_enoseis(x, mikos_t, mikos_m, kouta_gonon) for x in skelh]
        mesa = sum(m for _, m in thesis_skelon)
        if mesa:
            parakampsi.append(
                {"global_id": gid(e), "onoma": e.Name, "aitia": "ENOSI-MESA-SE-PLAKA-TOIXO", "plithos": mesa}
            )
        gid0 = gid(e)
        orofos = ifcopenshell.util.element.get_container(e)
        omada = _omada(e)
        psets = {
            n: {a: b for a, b in v.items() if a != "id"}
            for n, v in ifcopenshell.util.element.get_psets(e, psets_only=True).items()
            if n != PSET and not (n == PSET_KATASKEVASTI and pr["kataskevastis"]["timi"] is not None)
        }
        # χωρίς υλικό στο προφίλ, τα τεμάχια κρατούν το υλικό που είχε ο σωλήνας
        palio_yliko = _yliko_tou(e) if pr["yliko"]["timi"] is None else None
        keimena = (e.Name or "Υδρορροή", e.ObjectType, e.Description, e.Tag, e.PredefinedType or "RIGIDSEGMENT")
        # ό,τι ήταν συνδεδεμένο στα άκρα του αρχικού σωλήνα περνά στο πρώτο / τελευταίο τεμάχιο
        geitones = {}
        for akro, thesi in (("a", skelh[0].a), ("b", skelh[-1].b)):
            th = k.yparxousa_thyra(e, thesi, 0.005)
            geitones[akro] = _geitones(th) if th is not None else []
        ifcopenshell.api.root.remove_product(f, product=e)

        zeugi_skelon: list[list[tuple[float, float]]] = []  # (αρχή, τέλος) κάθε τεμαχίου, ανά σκέλος
        for x, (thesis, _) in zip(skelh, thesis_skelon, strict=True):
            orioi = [0.0]
            for y in thesis:
                orioi += [y, y + mikos_m]
            orioi.append(x.mikos)
            zeugi_skelon.append([(orioi[2 * i], orioi[2 * i + 1]) for i in range(len(thesis) + 1)])
        n = sum(len(z) for z in zeugi_skelon)
        enoseis = sum(len(t) for t, _ in thesis_skelon)
        arithmos = 0  # αύξων τεμαχίου σε όλο τον σωλήνα
        j = 0  # αύξων ένωσης σε όλο τον σωλήνα
        apo_diastoli = 0.0
        proti_thyra: Any = None
        teleftaia_thyra: Any = None
        for x, (thesis, _), zeugi in zip(skelh, thesis_skelon, zeugi_skelon, strict=True):
            tm = [
                _tmima(k, f, x, gid0, orofos, keimena, psets, arithmos + i, x0, x1, n)
                for i, (x0, x1) in enumerate(zeugi)
            ]
            arithmos += len(tm)
            nea.extend(tm)
            if palio_yliko is not None:
                ylika.update({t.id(): palio_yliko for t in tm})
            thyres: list[tuple[Any, Any]] = []
            for i, (x0, x1) in enumerate(zeugi):
                ta = k.thyra(tm[i], x.a + x.u * x0, "SINK", "SINK", _gid("thyra", gid(tm[i]), "a"))
                tb = k.thyra(tm[i], x.a + x.u * x1, "SOURCE", "SOURCE", _gid("thyra", gid(tm[i]), "b"))
                thyres.append((ta, tb))
            if proti_thyra is None:
                proti_thyra = thyres[0][0]
            teleftaia_thyra = thyres[-1][1]
            # τα σκέλη μένουν ασύνδετα μεταξύ τους: τη γωνία (BEND) τη βάζει η ``moufes-kataskevi``
            for i, y in enumerate(thesis):
                apo_diastoli += zeugi[i][1] - zeugi[i][0] + mikos_m
                diast = diastoli is not None and apo_diastoli >= float(diastoli) - 1e-9
                onoma = f"{'Μούφα διαστολής' if diast else 'Μούφα σύνδεσης'} {keimena[0]} {j + 1}"
                p0, p1 = x.a + x.u * y, x.a + x.u * (y + mikos_m)
                m = k.stoixeio(
                    "IfcPipeFitting",
                    onoma,
                    _gid("moufa-syndesis", gid0, str(j)),
                    [_kouti_apo_axona(p0, p1, x.w, x.n, x.d * syntel / 2)],
                    orofos,
                    predefined_type="CONNECTOR",
                )
                ps = ifcopenshell.api.pset.add_pset(f, product=m, name="Pagonis_MoufaSyndesis")
                ifcopenshell.api.pset.edit_pset(
                    f,
                    pset=ps,
                    properties={
                        "Diametros_m": _r(x.d * syntel),
                        "Mikos_m": _r(mikos_m),
                        "PigiMikous": str(pr["mikos_moufas_syndesis_m"]["pigi"])[:120],
                    },
                )
                if diast:
                    apo_diastoli = 0.0
                    pd = ifcopenshell.api.pset.add_pset(f, product=m, name="Pagonis_MoufaDiastolis")
                    ifcopenshell.api.pset.edit_pset(
                        f,
                        pset=pd,
                        properties={
                            "StatheroStirigma": "απαιτείται σταθερό στήριγμα στη μούφα διαστολής",
                            "ApostasiMetaxySthateron_m": float(diastoli),
                        },
                    )
                nea.append(m)
                m1 = k.thyra(m, p0, "SINK", "SINK", _gid("thyra", gid(m), "1"))
                m2 = k.thyra(m, p1, "SOURCE", "SOURCE", _gid("thyra", gid(m), "2"))
                ifcopenshell.api.system.connect_port(f, port1=thyres[i][1], port2=m1, direction="NOTDEFINED")
                ifcopenshell.api.system.connect_port(f, port1=m2, port2=thyres[i + 1][0], direction="NOTDEFINED")
                enoseis_synolo += 1
                j += 1
            apo_diastoli += zeugi[-1][1] - zeugi[-1][0]
        for akro, thyra in (("a", proti_thyra), ("b", teleftaia_thyra)):
            for g in geitones[akro]:
                ifcopenshell.api.system.connect_port(f, port1=thyra, port2=g, direction="NOTDEFINED")
        if omada is not None:
            ifcopenshell.api.system.assign_system(f, products=[x for x in nea if _systima(x) is None], system=omada)
        grammi: dict[str, Any] = {
            "arxikos_solinas": gid0,
            "onoma": keimena[0],
            "mikos_m": _r(sum(x.mikos for x in skelh)),
            "diametros_m": _r(s.d),
            "temaxia": n,
            "enoseis": enoseis,
            "ypoloipo_teleftaiou_m": _r(zeugi_skelon[-1][-1][1] - zeugi_skelon[-1][-1][0]),
        }
        if len(skelh) > 1:
            grammi["skelh"] = [
                {"mikos_m": _r(x.mikos), "diametros_m": _r(x.d), "temaxia": len(z)}
                for x, z in zip(skelh, zeugi_skelon, strict=True)
            ]
        temaxia.append(grammi)
    if nea:
        k.vale_se_systima([x for x in nea if _systima(x) is None], "Όμβρια")
    for e in aspastoi:
        if _yliko_tou(e) is not None:
            parakampsi.append({"global_id": gid(e), "onoma": e.Name, "aitia": "EXEI-HDH-YLIKO"})
        nea.append(e)
    if nea:
        _vale_profil(f, pr, nea, ylika)
    for ent in f:  # ντετερμινιστικά GlobalId: ίδια bytes σε κάθε τρέξιμο
        if ent.id() > megisto_id and hasattr(ent, "GlobalId"):
            ent.GlobalId = _gid(ent.is_a(), str(ent.id()))
    for r in f.by_type("IfcRelContainedInSpatialStructure"):  # η σειρά των συνόλων της βιβλιοθήκης δεν είναι σταθερή
        r.RelatedElements = sorted(r.RelatedElements, key=lambda x: str(x.GlobalId))
    for r in f.by_type("IfcRelNests"):
        r.RelatedObjects = sorted(r.RelatedObjects, key=lambda x: str(x.GlobalId))
    for r in f.by_type("IfcRelAssignsToGroup"):
        r.RelatedObjects = sorted(r.RelatedObjects, key=lambda x: str(x.GlobalId))
    ifc_exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(ifc_exodos))
    return {
        "ekdosi_sxhmatos": 1,
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"onoma": ifc_eisodos.name, "sha256": _sha(ifc_eisodos)},
        "exodos": {"onoma": ifc_exodos.name, "sha256": _sha(ifc_exodos)},
        "profil": {"onoma": profil, "yliko": pr["yliko"], "kataskevastis": pr["kataskevastis"]},
        "parametroi": {x: pr[x] for x in DIASTASEIS},
        "simeioseis": []
        if diastoli is not None
        else [f"το προφίλ «{profil}» δεν έχει απόσταση μουφών διαστολής: δεν μπήκε καμία μούφα διαστολής"],
        "synolo": {
            "solines_pou_espasan": len(temaxia),
            "temaxia": sum(t["temaxia"] for t in temaxia),
            "enoseis": enoseis_synolo,
        },
        "solines": temaxia,
        "parakampsi": parakampsi,
    }


def grapse_anafora(anafora: dict[str, Any], fakelos: Path) -> Path:
    fakelos.mkdir(parents=True, exist_ok=True)
    q = fakelos / ARXEIO
    q.write_bytes((json.dumps(anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8"))
    return q
