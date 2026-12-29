"""`koufoma-parametriko` και `koufoma-diatomes` (ADR-0035): μόνο συνθετικά δεδομένα, κανένα στοιχείο έργου."""

from __future__ import annotations

import itertools
import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.guid
import ifcopenshell.util.element as uel
import numpy as np
import pytest
import shapely

from pagonis_bim.cli import main
from pagonis_bim.glb_arthroseis.arthroseis import PSET, arthroseis_ifc
from pagonis_bim.koufoma_parametriko import Rythmiseis, diatomes, efarmose
from pagonis_bim.koufoma_parametriko import kataskevi as kt
from pagonis_bim.koufoma_parametriko.elegxos import epikalypseis, epikalypseis_stereon
from pagonis_bim.koufoma_parametriko.geometria import kouti
from pagonis_bim.plegma import plegmata

ROLO = "rolo_183x213"
PERIPTOSEIS = [
    kt.Parametroi(700, 900, tzami_pachos=36),
    kt.Parametroi(700, 900, fora="pano", tzami_pachos=36),
    kt.Parametroi(600, 800, statero=True, tzami_pachos=24),
    kt.Parametroi(900, 1200, fora="dexia", tzami_pachos=36, rolo=ROLO),
    kt.Parametroi(1300, 1200, fylla=2, tzami_pachos=36, rolo=ROLO),
    kt.Parametroi(1900, 2000, fylla=2, seira="aluplast_multi_sliding_80", rolo=ROLO),
]
ONOMATA = {
    kt.KASA: ("IfcMember", "ΤΕΛΑΡΟ"),
    kt.FYLLO: ("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ"),
    kt.PICHAKI: ("IfcMember", "ΠΗΧΑΚΙ"),
    kt.YALOPINAKAS: ("IfcPlate", "ΣΥΣΤΗΜΑ_ΤΖΑΜΙΩΝ"),
    kt.MENTESES_KATO: ("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_ΚΑΤΩ"),
    kt.MENTESES_PANO: ("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_ΕΠΑΝΩ"),
    kt.XEROULI: ("IfcDiscreteAccessory", "ΧΕΡΟΥΛΙ"),
    kt.KOUTI: ("IfcShadingDevice", "ΚΟΥΤΙ_ΡΟΛΟΥ"),
    kt.AXONAS: ("IfcShadingDevice", "ΑΞΟΝΑΣ"),
    kt.TYLIGMENO: ("IfcShadingDevice", "ΡΟΛΟ"),
    kt.ODIGOS: ("IfcShadingDevice", "ΟΔΗΓΟΣ"),
}


class _Montelo:
    """Συνθετικό IFC σε μέτρα: κάθε κούφωμα με τα μέρη του, χωρίς τύπους και χωρίς κοινά σχήματα."""

    def __init__(self) -> None:
        self.f = f = ifcopenshell.api.project.create_file(version="IFC4X3")
        self.ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="ΔΟΚΙΜΗ")
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
        m = ifcopenshell.api.context.add_context(f, context_type="Model")
        self.soma = ifcopenshell.api.context.add_context(
            f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=m
        )

    def stoixeio(self, klasi: str, onoma: str, ypo: Any, stereo: tuple[Any, ...], M: Any, z: float = 0.0) -> Any:
        f = self.f
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        if ypo is not None:
            ifcopenshell.api.aggregate.assign_object(f, products=[e], relating_object=ypo)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=True)
        items = []
        for s in stereo:
            v = np.c_[np.add(s.koryfes, (0, 0, z)), np.ones(len(s.koryfes))] @ M.T
            items.append(
                f.create_entity(
                    "IfcTriangulatedFaceSet",
                    Coordinates=f.create_entity(
                        "IfcCartesianPointList3D", CoordList=np.round(v[:, :3] / 1000, 7).tolist()
                    ),
                    CoordIndex=[[i + 1 for i in t] for t in s.trigona()],
                )
            )
        if items:
            rep = f.create_entity("IfcShapeRepresentation", self.soma, "Body", "Tessellation", items)
            ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    def koufoma(self, onoma: str, p: kt.Parametroi, x: float, klasi: str = "IfcWindow") -> Any:
        k = kt.kataskevase(p)
        c, s = np.cos(0.4), np.sin(0.4)
        M = np.array([[c, -s, 0, x], [s, c, 0, 500.0], [0, 0, 1, 3000.0], [0, 0, 0, 1]])
        w = self.stoixeio(klasi, onoma, None, (), M)
        for (eidos, i), st in k.mere.items():
            if eidos in ONOMATA:
                kl, n = ONOMATA[eidos]
                self.stoixeio(kl, n if eidos == kt.TYLIGMENO else f"{n}_{i}", w, st, M)
        if p.rolo:
            rolo = self.stoixeio("IfcShadingDevice", "ΡΟΛΟ_ΣΥΝΟΛΟ", w, (), M)
            kourtina = self.stoixeio("IfcShadingDevice", "ΚΟΥΡΤΙΝΑ", rolo, (), M)
            for j, (eidos, z) in enumerate(k.fyllarakia):
                n = {kt.TYPIKO: f"τυπικό {j}", kt.PROTO: "πρώτο", kt.TERMATIKO: "τερματικό"}[eidos]
                self.stoixeio("IfcShadingDevice", f"Φυλλαράκι · {n}", kourtina, k.mere[(eidos, 0)], M, z)
        return w


@pytest.fixture(scope="module")
def zeygos(tmp_path_factory: pytest.TempPathFactory) -> tuple[Any, Any, dict[str, Any], Path]:
    d = tmp_path_factory.mktemp("kouf")
    m = _Montelo()
    m.koufoma("ΚΟΥΦΩΜΑ_1", PERIPTOSEIS[3], 0)
    m.koufoma("ΚΟΥΦΩΜΑ_2", PERIPTOSEIS[3], 4000)
    m.koufoma("ΚΟΥΦΩΜΑ_3", PERIPTOSEIS[4], 8000, "IfcDoor")
    m.koufoma("ΚΟΥΦΩΜΑ_4", PERIPTOSEIS[5], 12000, "IfcDoor")
    m.koufoma("ΚΟΥΦΩΜΑ_5", PERIPTOSEIS[0], 16000)
    kryfo = m.koufoma("ΚΟΥΦΩΜΑ_6", PERIPTOSEIS[2], 20000)
    ty = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcWindowType", name="κρυφό φύλλο")
    m.f.create_entity("IfcRelDefinesByType", GlobalId=ifcopenshell.guid.new(), RelatedObjects=[kryfo], RelatingType=ty)
    m.f.write(str(d / "a.ifc"))
    ap = efarmose(d / "a.ifc", d / "b.ifc", Rythmiseis(tzami_pachos=36, fyllaraki=None))
    return ifcopenshell.open(str(d / "a.ifc")), ifcopenshell.open(str(ap.arxeio)), ap.anafora, d


@pytest.mark.parametrize("p", PERIPTOSEIS, ids=lambda p: f"{p.platos:g}x{p.ypsos:g}-{p.fylla}-{p.seira[9:]}")
def test_kathe_kommati_kleisto_kai_kamia_epikalypsi(p: kt.Parametroi) -> None:
    k = kt.kataskevase(p)
    for kleidi, st in k.mere.items():
        for s in st:
            assert s.kleisto(), kleidi
            assert s.ogkos() > 0, kleidi
    assert epikalypseis(k) == []


def test_o_elegxos_piani_epikalypsi() -> None:
    a = kouti(0, 100, 0, 100, 0, 100, kt.PROFIL)
    assert epikalypseis_stereon([("a", a), ("b", a.metakinisi(100, 0, 0))]) == []
    assert epikalypseis_stereon([("a", a), ("b", a.metakinisi(97, 0, 0))]) == [("a", "b", 300.0)]


def test_yalopinakas_choris_pichaki_den_ftiaxnetai() -> None:
    with pytest.raises(ValueError, match="πηχάκι"):
        kt.kataskevase(kt.Parametroi(700, 900, tzami_pachos=30))
    with pytest.raises(ValueError, match="δεν έχει πηγή"):
        kt.kataskevase(replace(PERIPTOSEIS[5], tzami_pachos=36))


def test_diametros_tyligmenou_rolou() -> None:
    r = kt.fortose_katalogo(ROLO)
    mikro, megalo = kt.tyligma(1200, r), kt.tyligma(2400, r)
    assert mikro.diametros < megalo.diametros
    assert mikro.chora and not megalo.chora
    assert kt.tyligma(0, r).diametros == pytest.approx(r["axonas_diametros"])


def test_menoun_ta_idia_stoixeia(zeygos: tuple[Any, Any, dict[str, Any], Path]) -> None:
    a, b, anafora, _ = zeygos
    assert anafora["synopsi"]["koufomata"] == 5
    assert [x["Name"] for x in anafora["paraleipseis"]] == ["ΚΟΥΦΩΜΑ_6"]
    onomata = {e.GlobalId: (e.is_a(), e.Name) for e in a.by_type("IfcElement")}
    assert {e.GlobalId: (e.is_a(), e.Name) for e in b.by_type("IfcElement")} == onomata
    for e in a.by_type("IfcElement"):
        p, q = uel.get_aggregate(e), uel.get_aggregate(b.by_guid(e.GlobalId))
        assert (p and p.GlobalId) == (q and q.GlobalId)


def test_idia_oria_kai_kleista_koina_schimata(zeygos: tuple[Any, Any, dict[str, Any], Path]) -> None:
    a, b, _, _ = zeygos
    kryfo = {e.GlobalId for w in a.by_type("IfcWindow") if w.Name == "ΚΟΥΦΩΜΑ_6" for e in uel.get_decomposition(w)}

    def oria(f: Any) -> dict[str, Any]:
        es = [e for e in f.by_type("IfcElement") if e.Representation and e.GlobalId not in kryfo]
        return {f.by_id(i).GlobalId: np.r_[v.min(0), v.max(0)] for i, (v, _) in plegmata(f, es, nimata=1).items()}

    prin, meta = oria(a), oria(b)
    assert prin.keys() == meta.keys()
    for g, x in prin.items():
        assert np.abs(x - meta[g]).max() < 0.0006, a.by_guid(g).Name
    syromeno = next(w for w in a.by_type("IfcDoor") if w.Name == "ΚΟΥΦΩΜΑ_4")
    for g in prin.keys() - {e.GlobalId for e in uel.get_decomposition(syromeno)}:
        rep = b.by_guid(g).Representation.Representations[0]
        assert rep.RepresentationType == "MappedRepresentation"
        assert all(i.Closed for i in rep.Items[0].MappingSource.MappedRepresentation.Items)
    ena, dyo = (next(w for w in b.by_type("IfcWindow") if w.Name == n) for n in ("ΚΟΥΦΩΜΑ_1", "ΚΟΥΦΩΜΑ_2"))
    assert uel.get_type(ena) == uel.get_type(dyo)
    assert (ena.OverallWidth, ena.OverallHeight) == pytest.approx((0.9, 1.383))


def test_kathe_rolo_diavazetai_apo_ti_selida(zeygos: tuple[Any, Any, dict[str, Any], Path]) -> None:
    _, b, _, _ = zeygos
    provlimata: list[dict[str, Any]] = []
    arth = arthroseis_ifc(b, provlimata)
    assert provlimata == []
    kourtines = [e for e in b.by_type("IfcShadingDevice") if e.Name == "ΚΟΥΡΤΙΝΑ"]
    assert len(kourtines) == 4
    for e in kourtines:
        x = uel.get_pset(e, PSET)
        assert x["JointType"] == "ROLL"
        assert 0 <= x["DefaultValue"] <= 1
        assert arth[e.GlobalId]["rolo"]["SlatPitch"] == pytest.approx(0.05929, abs=1e-5)


def test_kourtina_sti_schismi_kai_kouti_mesa(zeygos: tuple[Any, Any, dict[str, Any], Path]) -> None:
    a, _, _, d = zeygos
    w = next(x for x in a.by_type("IfcWindow") if x.Name == "ΚΟΥΦΩΜΑ_1")
    r = Rythmiseis(tzami_pachos=36, kourtina_sti_schismi=True, kouti_mesa=((w.GlobalId, 12.0),), mono=(w.GlobalId,))
    x = efarmose(d / "a.ifc", d / "c.ifc", r).anafora["koufomata"][0]
    apo_exo = kt.fortose_katalogo(ROLO)["kourtina_apo_exo_koutiou"]
    assert x["y_kourtinas"] - x["parametroi"]["kouti_thesi"] == pytest.approx(apo_exo)
    assert x["y_kourtinas"] - x["y_kourtinas_prin"] == pytest.approx(12, abs=0.2)


def test_syromena_choris_seira_mono_rolo(zeygos: tuple[Any, Any, dict[str, Any], Path]) -> None:
    a, _, _, d = zeygos
    w = next(x for x in a.by_type("IfcDoor") if x.Name == "ΚΟΥΦΩΜΑ_4")

    def tropoi_me(r: Rythmiseis, onoma: str) -> dict[str, str]:
        b = ifcopenshell.open(str(efarmose(d / "a.ifc", d / onoma, r).arxeio))
        return {
            re.split(r"_\d", e.Name)[0]: e.Representation.Representations[0].RepresentationType
            for e in uel.get_decomposition(b.by_guid(w.GlobalId))
            if e.Representation
        }

    tropoi = tropoi_me(Rythmiseis(tzami_pachos=36, mono=(w.GlobalId,)), "s1.ifc")
    assert tropoi["ΤΕΛΑΡΟ"] == tropoi["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ"] == tropoi["ΣΥΣΤΗΜΑ_ΤΖΑΜΙΩΝ"] == "Tessellation"
    assert tropoi["ΚΟΥΤΙ_ΡΟΛΟΥ"] == "MappedRepresentation"
    rita = tropoi_me(Rythmiseis(seira_syromenou="aluplast_multi_sliding_80", mono=(w.GlobalId,)), "s2.ifc")
    assert set(rita.values()) == {"MappedRepresentation"}


def test_pachos_pou_den_pairnei_i_seira_einai_sfalma(
    zeygos: tuple[Any, Any, dict[str, Any], Path], capsys: pytest.CaptureFixture[str]
) -> None:
    d = zeygos[3]
    args = ["koufoma-parametriko", str(d / "a.ifc"), str(d / "x.ifc")]
    assert main([*args, "--tzami-pachos", "36", "--seira-syromenou", "aluplast_multi_sliding_80"]) == 2
    assert "άλλο πάχος δεν έχει πηγή" in capsys.readouterr().err
    assert main([*args, "--tzami-pachos", "30"]) == 2
    assert not (d / "x.ifc").exists()


def _statero(d: Path) -> str:
    """Φανταστικός κατάλογος «ένα σταθερό και ένα συρόμενο»: απλά ορθογώνια, κανένα πραγματικό προφίλ."""

    def k(y0: float, y1: float, z0: float, z1: float) -> list[list[float]]:
        return [[y0, z0], [y1, z0], [y1, z1], [y0, z1]]

    tmimata = {
        "kasa": k(0, 120, 0, 40),
        "prosarmogi": k(10, 60, 40, 50),
        "odigos_kato": k(100, 118, 40, 46),
        "odigos_pano": k(100, 118, 40, 48),
        "fyllo": k(0, 60, 48, 110),
        "kolonaki": k(0, 60, -30, 30),
        "pichaki": k(48, 58, 40, 50),
        "tzami_lasticho_exo": k(8, 10, 42, 48),
        "tzami_lasticho_mesa": k(46, 48, 42, 48),
    }
    kat = {
        "kodikos": "DOKIMI",
        "kataskevastis": "δοκιμή",
        "seira": "δοκιμή σταθερό και συρόμενο",
        "tropos": "syromeno_statero",
        "pigi": "φανταστικά στοιχεία",
        "profil": {"kasa": "K", "fyllo": "F"},
        "vathos_kasas": 120,
        "fyllo_vathos": 64,
        "fyllo_pichaki": 70,
        "fyllo_pano_katevasma": 2,
        "kolonaki_metatopisi": 10,
        "tzami_exo_opsi": 10,
        "tzami_akmi": 41,
        "tzami_pachos": 36,
        "pichakia": [{"tzami": [36, 36], "tmima": "pichaki", "kodikos": "P"}],
        "choris_pigi": ["όλα"],
        "tmimata": tmimata,
        "kleisimata": {n: [] for n in tmimata},
    }
    (d / "statero.json").write_text(json.dumps(kat, ensure_ascii=False), encoding="utf-8")
    return str(d / "statero.json")


@pytest.mark.parametrize("fora", ["aristera", "dexia"])
def test_statero_kai_syromeno(tmp_path: Path, fora: str) -> None:
    kat = _statero(tmp_path)
    p = kt.Parametroi(1900, 2000, fylla=2, fora=fora, seira=kat, tzami_pachos=36, y_kasas=-20, vythisi=30)
    k = kt.kataskevase(p)
    assert epikalypseis(k) == []
    ex = 0 if fora == "aristera" else 1
    v = np.vstack([s.koryfes for s in k.mere[(kt.KASA, 0)]])
    assert v.min(0).tolist() == [0, -20, -30] and v.max(0).tolist() == [1900, 100, 2000]
    # το συρόμενο στην πλευρά που δεν μένει σταθερή, και πιο μέσα από το κολονάκι
    syr = np.vstack([s.koryfes for s in k.mere[(kt.FYLLO, 1 - ex)]])
    kol = np.vstack([s.koryfes for s in k.mere[(kt.FYLLO, ex)]])
    assert (syr[:, 0].mean() < 950) == (ex == 1)
    assert syr[:, 1].min() > kol[:, 1].max()
    assert kt.eleythero(p, kt.fortose_katalogo(kat)) == (860, 1930)


@pytest.mark.parametrize("fora", ["aristera", "dexia"])
def test_isa_tzamia(tmp_path: Path, fora: str) -> None:
    onoma = _statero(tmp_path)
    kat = kt.fortose_katalogo(onoma)
    p = kt.Parametroi(1900, 2000, fylla=2, fora=fora, seira=onoma, tzami_pachos=36, diairesi="isa_tzamia")
    k = kt.kataskevase(p)
    assert epikalypseis(k) == []
    ex = 0 if fora == "aristera" else 1
    z = [max(h for _, h in kat["tmimata"][n]) for n in ("kasa", "fyllo")]
    orata = [b - a - 2 * (z[0] if i == ex else z[1]) for i, (a, b) in enumerate(k.fatnomata)]
    assert orata[0] == pytest.approx(orata[1])
    # το φύλλο που χτίστηκε έχει τα μέτρα που γράφονται, και ανοιχτό αφήνει το πέρασμα που γράφεται
    syr = np.vstack([s.koryfes for s in k.mere[(kt.FYLLO, 1 - ex)]])
    platos, ypsos = np.ptp(syr[:, 0]), np.ptp(syr[:, 2])
    assert kt.diastaseis_fyllou(p, kat) == (pytest.approx(platos), pytest.approx(ypsos))
    eleythero = kt.eleythero(p, kat)
    assert eleythero is not None and eleythero[0] == pytest.approx(1900 - 50 - (48 + platos))
    mesi = kt.eleythero(replace(p, diairesi="mesi"), kat)
    assert mesi is not None and mesi[0] == 860
    assert kt.ektos_orion(p, kat) == []
    minima = kt.ektos_orion(p, kat | {"oria": {"fyllo_megisto": [platos - 1, 3000], "koufoma_megisto": [1900, 2000]}})
    assert len(minima) == 1 and "συρόμενο φύλλο" in minima[0]
    logos = kt.ektos_orion(p, kat | {"oria": {"fyllo_logos_megistos": ypsos / platos - 0.01}})
    assert len(logos) == 1 and "ψηλόστενο" in logos[0]
    with pytest.raises(ValueError, match="διαίρεση"):
        kt.kataskevase(replace(p, diairesi="allo"))


def test_statero_sto_montelo(zeygos: tuple[Any, Any, dict[str, Any], Path], tmp_path: Path) -> None:
    a, _, _, d = zeygos
    w = next(x for x in a.by_type("IfcDoor") if x.Name == "ΚΟΥΦΩΜΑ_4")
    r = Rythmiseis(
        fyllaraki=None,
        seira_syromenou=_statero(tmp_path),
        syromeno_vythisi=30,
        syromeno_diairesi="isa_tzamia",
        syromeno_statero=((w.GlobalId, "aristera"),),
        mono=(w.GlobalId,),
    )
    ap = efarmose(d / "a.ifc", tmp_path / "s.ifc", r)
    b = ifcopenshell.open(str(ap.arxeio))
    n = b.by_guid(w.GlobalId)
    assert {e.GlobalId for e in uel.get_decomposition(n)} == {e.GlobalId for e in uel.get_decomposition(w)}
    ps = uel.get_psets(uel.get_type(n))["PAG_KoufomaParametriko"]
    assert ps["MullionFromFixedSide"] == pytest.approx(ps["FrameWidth"] / 2 - 0.07)
    assert ps["FixedPanel"] == "aristera" and ps["FrameRecess"] == pytest.approx(0.03)
    # η μέσα όψη της κάσας μένει στη θέση της, η διαφορά του βάθους πάει προς τα έξω
    k = ap.anafora["koufomata"][0]
    prin = kt.fortose_katalogo("aluplast_multi_sliding_80")["vathos_kasas"]
    assert k["parametroi"]["y_kasas"] == pytest.approx(prin - 120, abs=0.1)
    # μεγαλύτερο κενό ως τον οδηγό: η κάσα πάει πιο μέσα, και το λέει η αναφορά
    y0 = k["parametroi"]["y_kasas"]
    odigos = k["y_kourtinas"] + kt.fortose_katalogo(ROLO)["odigos_vathos"] / 2
    q = replace(r, syromeno_keno_odigou=y0 - odigos + 3)
    k3 = efarmose(d / "a.ifc", tmp_path / "k.ifc", q).anafora["koufomata"][0]
    assert k3["parametroi"]["y_kasas"] == pytest.approx(y0 + 3, abs=0.11)
    assert any("πιο μέσα από τη σημερινή" in x for x in k3["proeidopoiiseis"])
    with pytest.raises(ValueError, match="βυθισμένες"):
        efarmose(tmp_path / "s.ifc", tmp_path / "t.ifc", r)
    with pytest.raises(ValueError, match="aristera ή dexia"):
        efarmose(d / "a.ifc", tmp_path / "t.ifc", replace(r, syromeno_statero=((w.GlobalId, "mesa"),)))


FYLLARAKI = {
    "kodikos": "FANTASTIKO_40x9",
    "pigi": "φανταστικός πίνακας",
    "ypsos": 40,
    "pachos": 9,
    "axonas_diametros": 40,
    "diametroi": [[1000, 100], [1500, 130], [2000, 145], [2300, 155]],
    "ypsos_sto_kouti": 100,
    "platos_megisto": 1500,
    "emvado_megisto_m2": 3.0,
    "alles_piges": [
        {"pigi": "δεύτερη", "diametroi": [[1400, 130], [1900, 135], [2000, 150]], "choros_epipleon": 20},
    ],
}


@pytest.fixture
def fyllaraki(tmp_path: Path) -> str:
    x = tmp_path / "fyllaraki.json"
    x.write_text(json.dumps(FYLLARAKI), encoding="utf-8")
    return str(x)


@pytest.mark.parametrize(
    ("ypsos", "diametros", "krisi", "alli"),
    [
        (900, 100, kt.CHORA, kt.CHORA),  # ακριβώς στη γραμμή 1000
        (901, 130, kt.CHORA, kt.CHORA),
        (1700, 145, kt.CHORA, kt.CHORA),
        (1850, 145, kt.ORIAKA, kt.DEN_CHORA),
        (2150, 155, kt.ORIAKA, kt.EKTOS_PINAKA),  # μπαίνει, αλλά με λιγότερο αέρα
        (2201, None, kt.EKTOS_PINAKA, kt.EKTOS_PINAKA),
    ],
)
def test_diametros_apo_ton_pinaka(fyllaraki: str, ypsos: float, diametros: float, krisi: str, alli: str) -> None:
    t = kt.tyligma(ypsos, kt.katalogos_rolou(ROLO, fyllaraki))
    assert (t.ypsos, t.diametros, t.krisi, t.alles[0][3]) == (ypsos + 100, diametros, krisi, alli)


def test_fyllaraki_oria_kai_axonas(tmp_path: Path, fyllaraki: str) -> None:
    r = kt.katalogos_rolou(ROLO, fyllaraki)
    assert kt.ektos_orion_rolou(1500, 2000, r) == []
    assert [x.split(",")[0] for x in kt.ektos_orion_rolou(1600, 2000, r)] == [
        "ρολό: πλάτος 1600",
        "ρολό: εμβαδόν 3.20 m²",
    ]
    x = tmp_path / "allos_axonas.json"
    x.write_text(json.dumps(FYLLARAKI | {"axonas_diametros": 60}), encoding="utf-8")
    with pytest.raises(ValueError, match="άξονα 60"):
        kt.katalogos_rolou(ROLO, str(x))


def test_o_katalogos_fyllariou_grafei_piges() -> None:
    f = kt.fortose_katalogo(Rythmiseis().fyllaraki or "")
    for x in (f, *f["alles_piges"]):
        assert x["pigi"]
        ypsi, diametroi = zip(*x["diametroi"], strict=True)
        assert list(ypsi) == sorted(ypsi) and list(diametroi) == sorted(diametroi)
    assert f["ypsos_sto_kouti_pigi"]


def test_nea_fyllarakia_sto_montelo(
    zeygos: tuple[Any, Any, dict[str, Any], Path], tmp_path: Path, fyllaraki: str
) -> None:
    _, b, _, d = zeygos  # το b έχει ήδη τύπους ρολών: δύο ρολά μοιράζονται έναν
    ena, dyo = (next(w for w in b.by_type("IfcWindow") if w.Name == n) for n in ("ΚΟΥΦΩΜΑ_1", "ΚΟΥΦΩΜΑ_2"))
    r = Rythmiseis(tzami_pachos=36, fyllaraki=fyllaraki, mono=(ena.GlobalId,))
    ap = efarmose(d / "b.ifc", tmp_path / "f.ifc", r)
    c = ifcopenshell.open(str(ap.arxeio))
    x = ap.anafora["koufomata"][0]

    def fylla(f: Any, w: Any) -> list[Any]:
        es = uel.get_decomposition(f.by_guid(w.GlobalId))
        return [e for e in es if (e.Name or "").startswith("Φυλλαράκι")]

    palia, nea = fylla(b, ena), fylla(c, ena)
    assert x["fyllarakia"] == len(nea) == len(palia) + sum(ap.anafora["synopsi"]["nea_stoicheia"].values()) > len(palia)
    assert {e.GlobalId: e.Name for e in palia}.items() <= {e.GlobalId: e.Name for e in nea}.items()
    assert len({e.Name for e in nea}) == len(nea)
    assert len({uel.get_aggregate(e).GlobalId for e in nea}) == 1
    # συνεχόμενα από κάτω ως πάνω, χωρίς κενό και χωρίς επικάλυψη
    v = sorted((v[:, 2].min() * 1000, v[:, 2].max() * 1000) for v, _ in plegmata(c, nea, nimata=1).values())
    assert all(p[1] == pytest.approx(q[0], abs=0.01) for p, q in itertools.pairwise(v))
    assert {round(q - p) for p, q in v[1:]} == {40}
    assert v[-1][1] >= 3000 + x["parametroi"]["ypsos"]
    # το άλλο ρολό κρατά τον τύπο του και τα φυλλαράκια του
    rolo = {w.Name: next(e for e in uel.get_decomposition(w) if e.Name == "ΡΟΛΟ_ΣΥΝΟΛΟ") for w in (ena, dyo)}
    p = {n: uel.get_psets(uel.get_type(c.by_guid(e.GlobalId)))["PAGONIS_Rolo"] for n, e in rolo.items()}
    assert p["ΚΟΥΦΩΜΑ_1"]["SlatPitch"] == pytest.approx(0.04)
    assert p["ΚΟΥΦΩΜΑ_2"]["SlatPitch"] == pytest.approx(0.05929, abs=1e-5)
    assert len(fylla(c, dyo)) == len(fylla(b, dyo))
    # ίδια είσοδος, ίδιο αρχείο: και τα νέα GlobalId
    assert {e.GlobalId for e in nea} == {
        e.GlobalId for e in fylla(ifcopenshell.open(str(efarmose(d / "b.ifc", tmp_path / "g.ifc", r).arxeio)), ena)
    }


def test_enas_odigos_ginetai_dyo(zeygos: tuple[Any, Any, dict[str, Any], Path], tmp_path: Path) -> None:
    f = ifcopenshell.open(str(zeygos[3] / "a.ifc"))
    w = next(x for x in f.by_type("IfcWindow") if x.Name == "ΚΟΥΦΩΜΑ_1")
    od = sorted((e for e in uel.get_decomposition(w) if "ΟΔΗΓΟΣ" in e.Name), key=lambda e: str(e.Name))
    for e, n in zip(od, ("ΟΔΗΓΟΣ_1", "ΟΔΗΓΟΣ_2"), strict=True):
        e.Name = n
    prin = {i: v for i, (v, _) in plegmata(f, od, nimata=1).items()}
    thesi, menei = prin[od[0].id()].mean(0), od[1].GlobalId
    ifcopenshell.api.root.remove_product(f, product=od[0])
    f.write(str(tmp_path / "e.ifc"))
    r = Rythmiseis(tzami_pachos=36, fyllaraki=None, mono=(w.GlobalId,))
    ap = efarmose(tmp_path / "e.ifc", tmp_path / "f.ifc", r)
    assert len(ap.anafora["synopsi"]["nea_stoicheia"]) == 1
    c = ifcopenshell.open(str(ap.arxeio))
    nea = {e.Name: e for e in uel.get_decomposition(c.by_guid(w.GlobalId)) if "ΟΔΗΓΟΣ" in e.Name}
    assert sorted(nea) == ["ΟΔΗΓΟΣ_1", "ΟΔΗΓΟΣ_2"]
    assert nea["ΟΔΗΓΟΣ_2"].GlobalId == menei
    v = next(iter(plegmata(c, [nea["ΟΔΗΓΟΣ_1"]], nimata=1).values()))[0]
    assert np.abs(v.mean(0) - thesi).max() < 0.002


def test_proeidopoiisi_otan_to_rolo_den_chora(zeygos: tuple[Any, Any, dict[str, Any], Path]) -> None:
    koufomata = {x["Name"]: x for x in zeygos[2]["koufomata"]}
    assert any("δεν χωρά στο κουτί" in x and "με 5 χιλ. αέρα" in x for x in koufomata["ΚΟΥΦΩΜΑ_4"]["proeidopoiiseis"])
    assert koufomata["ΚΟΥΦΩΜΑ_1"]["proeidopoiiseis"] == []


PLIRES = {
    "pigi": "φανταστικό προφίλ",
    "tmimata": {
        "kasa": {  # 60×40 με θάλαμο και εγκοπή πλάτους 4 στην πάνω πλευρά
            "yliko": "pvc",
            "polygona": [
                [
                    [[0, 0], [60, 0], [60, 40], [32, 40], [32, 30], [28, 30], [28, 40], [0, 40]],
                    [[5, 5], [5, 25], [55, 25], [55, 5]],
                ]
            ],
        }
    },
}
KANONES = {"tmimata": {"kasa": {"apo": ["kasa"], "aktina": 2.6, "anoxi": 0.4}}}


def test_elafry_einai_to_perigramma_tou_plirous() -> None:
    d = diatomes.ftiaxe_elafry(PLIRES, KANONES)
    g, plires = shapely.Polygon(d["tmimata"]["kasa"]), diatomes.schima(PLIRES, "kasa")
    assert g.area == pytest.approx(2400, abs=1)
    assert len(d["kleisimata"]["kasa"]) == 1
    dil = shapely.box(*d["kleisimata"]["kasa"][0])
    assert diatomes.elegxos(plires, g, dil) == []
    assert diatomes.elegxos(plires, g), "η εγκοπή χωρίς δήλωση είναι διαφωνία"
    assert diatomes.elegxos(plires, shapely.box(0, 0, 60.7, 40), dil)
    assert diatomes.elegxos(plires, shapely.box(0, 0, 60, 39.3), dil)


def test_koufoma_diatomes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p, k, n = tmp_path / "plires.json", tmp_path / "k.json", tmp_path / "n.json"
    p.write_text(json.dumps(PLIRES), encoding="utf-8")
    k.write_text(json.dumps({"seira": "Χ", "kanones": KANONES}), encoding="utf-8")
    assert main(["koufoma-diatomes", str(p), str(k)]) == 1
    assert main(["koufoma-diatomes", str(p), str(k), "--exodos", str(n)]) == 0
    assert main(["koufoma-diatomes", str(p), str(n)]) == 0
    d = json.loads(n.read_text(encoding="utf-8"))
    d["tmimata"]["kasa"][0][0] += 0.3
    n.write_text(json.dumps(d), encoding="utf-8")
    capsys.readouterr()
    assert main(["koufoma-diatomes", str(p), str(n)]) == 1
    assert "διαφέρει" in capsys.readouterr().out


def test_entoli_grafei_anafora_kai_den_patei_exodo(zeygos: tuple[Any, Any, dict[str, Any], Path]) -> None:
    a, _, _, d = zeygos
    g = next(w.GlobalId for w in a.by_type("IfcWindow") if w.Name == "ΚΟΥΦΩΜΑ_5")
    args = ["koufoma-parametriko", str(d / "a.ifc"), str(d / "e.ifc"), "--tzami-pachos", "36", "--mono", g]
    assert main(args) == 0
    assert (d / "e.ifc.koufoma_parametriko.json").exists()
    assert main(args) == 2


@pytest.mark.parametrize("synthesi, pachos, tzamia", [("4-12-4-12-4", 36, 3), ("6-26-4", 36, 2), ("4-16-4", 24, 2)])
def test_tzamia_chorista(synthesi: str, pachos: float, tzamia: int) -> None:
    p = kt.Parametroi(900, 1200, tzami_pachos=pachos, tzami_synthesi=synthesi)
    k, eniaio = kt.kataskevase(p), kt.kataskevase(replace(p, tzami_synthesi=kt.ENIAIO))
    st = k.mere[(kt.YALOPINAKAS, 0)]
    gyali = [s for s in st if s.yliko == kt.TZAMI]
    apostates = [s for s in st if s.yliko == kt.APOSTATIS]
    assert (len(gyali), len(apostates)) == (tzamia, tzamia - 1)
    assert all(s.kleisto() for s in st) and epikalypseis(k) == []
    # έξω και μέσα όψη, περίγραμμα και ορατό εμβαδόν ίδια με το ένα σώμα
    ena = next(s for s in eniaio.mere[(kt.YALOPINAKAS, 0)] if s.yliko == kt.TZAMI)
    v = np.vstack([s.koryfes for s in gyali])
    assert (v.min(0).tolist(), v.max(0).tolist()) == tuple(list(x) for x in ena.oria())
    assert k.emvado_tzamiou_mm2 == eniaio.emvado_tzamiou_mm2
    # ο αποστάτης γεμίζει το κενό και κρύβεται πίσω από το φύλλο
    pachi = [float(x) for x in synthesi.split("-")]
    assert [s.oria()[1][1] - s.oria()[0][1] for s in apostates] == pytest.approx(pachi[1::2])
    fyllo = kt.fortose_katalogo(p.seira or "")["tmimata"]["fyllo"]
    r = kt.fortose_katalogo("yalopinakas")
    akmi = kt.fortose_katalogo(p.seira or "")["tzami_akmi"] + r["apostatis_apo_akmi"] + r["apostatis_ypsos"]
    assert akmi < max(h for _, h in fyllo)


@pytest.mark.parametrize("lathos", ["4-12-4", "4-12-4-12", "4-a-28", "0-36-0"])
def test_lathos_synthesi_stamata(lathos: str) -> None:
    with pytest.raises(ValueError, match="σύνθεση υαλοπίνακα"):
        kt.kataskevase(kt.Parametroi(900, 1200, tzami_pachos=36, tzami_synthesi=lathos))


def test_tzamia_sto_montelo(zeygos: tuple[Any, Any, dict[str, Any], Path], tmp_path: Path) -> None:
    a, b, _, d = zeygos
    w = next(x for x in b.by_type("IfcWindow") if x.Name == "ΚΟΥΦΩΜΑ_1")
    assert uel.get_psets(uel.get_type(w))["PAG_KoufomaParametriko"]["GlassComposition"] == "τριπλό, 4-12-4-12-4"
    e = next(x for x in uel.get_decomposition(w) if x.is_a("IfcPlate"))
    assert a.by_guid(e.GlobalId).Name == e.Name
    items = e.Representation.Representations[0].Items[0].MappingSource.MappedRepresentation.Items
    styles = [i.StyledByItem[0].Styles[0] for i in items if i.StyledByItem]
    gyali = [s for s in styles if s.Name == "ΚΟΥΦ_ΤΖΑΜΙ_3"]
    assert len(gyali) == 3 and sum(s.Name == "ΚΟΥΦ_ΑΠΟΣΤΑΤΗΣ" for s in styles) == 2
    onom = kt.fortose_katalogo("onomata")
    # τα τρία μαζί αφήνουν όσο φως αφήνει το ένα
    assert gyali[0].Styles[0].Transparency ** 3 == pytest.approx(onom["diafaneia_tzamiou"], abs=1e-3)
    assert [m.Name for m in uel.get_materials(e)] == [onom["yliko_tzamiou"], onom["yliko_apostati"]]
    t = uel.get_type(e)
    assert t.Name.endswith("_36_4-12-4-12-4") and "τριπλό" in t.Description
    assert uel.get_psets(e)["PAG_KoufomaParametriko"]["GlassPaneCount"] == 3
    q = uel.get_psets(t)["Qto_PlateBaseQuantities"]
    v = np.array(items[0].Coordinates.CoordList)
    assert q["Width"] == pytest.approx(0.036)
    assert q["NetArea"] == pytest.approx(np.ptp(v[:, 0]) * np.ptp(v[:, 2]), abs=1e-5)
    # τζάμι ασφαλείας: χωρίς πηγή για τη σύνθεση μένει ένα σώμα
    pa = next(x for x in a.by_type("IfcWindow") if x.Name == "ΚΟΥΦΩΜΑ_1")
    m = ifcopenshell.open(str(d / "a.ifc"))
    val = m.create_entity("IfcPropertySingleValue", "Τζάμι", None, m.create_entity("IfcLabel", "laminated"), None)
    ps = m.create_entity("IfcPropertySet", GlobalId=ifcopenshell.guid.new(), Name="X", HasProperties=(val,))
    m.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=(m.by_guid(pa.GlobalId),),
        RelatingPropertyDefinition=ps,
    )
    m.write(str(tmp_path / "l.ifc"))
    ap = efarmose(tmp_path / "l.ifc", tmp_path / "m.ifc", Rythmiseis(tzami_pachos=36, mono=(pa.GlobalId,)))
    assert any("ασφαλείας" in x for x in ap.anafora["koufomata"][0]["proeidopoiiseis"])
    with pytest.raises(ValueError, match="άθροισμα"):
        efarmose(d / "a.ifc", tmp_path / "n.ifc", Rythmiseis(tzami_pachos=36, tzami_synthesi="4-16-4"))
