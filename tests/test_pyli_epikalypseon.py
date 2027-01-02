"""Αυστηρή πύλη επικαλύψεων (ADR-0029): μόνο συνθετικά δεδομένα."""

from __future__ import annotations

import json
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import numpy as np
import pytest

from pagonis_bim import plegma_apothiki
from pagonis_bim.cli import main
from pagonis_bim.epikalypseis import pyli as pyli_mod
from pagonis_bim.epikalypseis.anoixta import apostasi, metrise_anoixta, perielixi
from pagonis_bim.epikalypseis.elegxos import ypopsifia
from pagonis_bim.epikalypseis.metrisi import metrise
from pagonis_bim.epikalypseis.pyli import (
    ARXEIO_PYLIS,
    ARXEIO_PYLIS_BCF,
    ARXEIO_PYLIS_MD,
    Kanones,
    Kommatiasma,
    Montelo,
    Oria,
    _md,
    diavase_kanones,
    grapse_pyli,
    krine,
    metrise_zevgi,
    pyli,
)
from pagonis_bim.epikalypseis.somata import anoixto_mikos, tomi
from pagonis_bim.plegma import etoima_trigona
from pagonis_bim.plegma_apothiki import kleidia
from test_symfiliosi import Mont, _plegma

Kouti = tuple[float, float, float, float, float, float]


def _tr(koutia: list[Kouti], moires: float = 0.0) -> Any:
    v, t = _plegma(koutia)
    g = math.radians(moires)
    m = np.array([[math.cos(g), -math.sin(g), 0], [math.sin(g), math.cos(g), 0], [0, 0, 1]])
    return (np.asarray(v, dtype=float) @ m.T)[np.asarray(t, dtype=np.int64)]


def _metra(a: Any, b: Any) -> Any:
    k = np.concatenate(
        [np.maximum(a.min(axis=(0, 1)), b.min(axis=(0, 1))), np.minimum(a.max(axis=(0, 1)), b.max(axis=(0, 1)))]
    )
    return metrise(a, b, k)


# ---------------------------------------------------------------- μέτρηση


@pytest.mark.parametrize("moires", [0.0, 17.3, 90.0])
def test_lepti_epikalypsi_vgainei_akrivis(moires: float) -> None:
    # 2 χιλιοστά μέσα σε τοίχο 4 μ.: ο κάναβος των 5 εκ. μόνος του δεν τη βλέπει
    a = _tr([(0, 0, 0, 4, 0.2, 3)], moires)
    b = _tr([(1, 0.198, 0, 2, 0.5, 3)], moires)
    k = _metra(a, b)
    assert k.ogkos == pytest.approx(1 * 0.002 * 3, rel=1e-3)
    assert k.vathos == pytest.approx(0.002, abs=2e-5)
    assert k.akyro == 0
    g = math.radians(moires)
    x, y = 1.5, 0.199
    perimeno = (x * math.cos(g) - y * math.sin(g), x * math.sin(g) + y * math.cos(g), 1.5)
    assert k.kentro == pytest.approx(perimeno, abs=1e-3)


def test_agisi_den_einai_epikalypsi() -> None:
    assert _metra(_tr([(0, 0, 0, 1, 1, 1)]), _tr([(0.5, 0.5, 1, 2, 2, 2)])).ogkos == 0


@pytest.mark.parametrize("moires", [0.0, 17.3])
def test_agisi_me_thoryvo_den_einai_epikalypsi(moires: float) -> None:
    """Στερεά που ταιριάζουν ακριβώς, με θόρυβο στρογγύλευσης ως 1e-7 σε κάθε κορυφή: κανένας κοινός όγκος.

    Σωλήνας με 24 πλευρές μέσα στην τρύπα μιας πλάκας: το κοινό κουτί είναι όλος ο σωλήνας, και κάθε ακμή του πέφτει
    πάνω σε όψη του άλλου. Το ίδιο με κουτί σε τετράγωνη τρύπα, και με δύο κουτιά που αγγίζουν σε όψη."""
    zari = np.random.default_rng(7)

    def thoryvos(t: Any) -> Any:
        """Ίδια μετατόπιση σε κάθε τρίγωνο της ίδιας κορυφής, αλλιώς το σώμα ανοίγει."""
        k, pou = np.unique(t.reshape(-1, 3).round(9), axis=0, return_inverse=True)
        return (k + zari.uniform(-1e-7, 1e-7, k.shape))[pou.reshape(-1)].reshape(-1, 3, 3)

    def prisma(eksw: Any, mesa: Any, z0: float, z1: float) -> Any:
        """Δαχτυλίδι ανάμεσα σε δύο περιγράμματα με ίδιο πλήθος κορυφών, ή γεμάτο πρίσμα όταν `mesa` είναι σημείο."""
        r = []
        for i in range(len(eksw)):
            a, b, c, d = eksw[i - 1], eksw[i], mesa[i - 1], mesa[i]
            for p, q, s in ((a, b, d), (a, d, c)):
                if len({tuple(x) for x in (p, q, s)}) == 3:
                    r += [[(*p, z1), (*q, z1), (*s, z1)], [(*q, z0), (*p, z0), (*s, z0)]]
            for (p, q), fora in (((a, b), 1), ((c, d), -1)):
                if tuple(p) != tuple(q):
                    t = [[(*p, z0), (*q, z0), (*q, z1)], [(*p, z0), (*q, z1), (*p, z1)]]
                    r += t if fora == 1 else [x[::-1] for x in t]
        return np.array(r)

    g = math.radians(moires)
    strofi = np.array([[math.cos(g), -math.sin(g), 0], [math.sin(g), math.cos(g), 0], [0, 0, 1]])
    for plevres in (4, 24):
        f = 2 * np.pi * (np.arange(plevres) + 0.5) / plevres
        kyklos = np.stack([np.cos(f), np.sin(f)], axis=1)
        plaka = prisma(kyklos * 0.6, kyklos * 0.05, 0, 0.07) @ strofi.T + [12.3, -45.6, 3.0]
        solinas = prisma(kyklos * 0.05, kyklos * 0, -1, 1) @ strofi.T + [12.3, -45.6, 3.0]
        for _ in range(5):
            k = _metra(thoryvos(plaka), thoryvos(solinas))
            assert (k.akyro, k.vathos < 1e-6, k.ogkos < 1e-9) == (0, True, True)
        # και το αντίστροφο: σωλήνας 2 χιλ. πιο χοντρός από την τρύπα φαίνεται
        xontros = prisma(kyklos * 0.052, kyklos * 0, -1, 1) @ strofi.T + [12.3, -45.6, 3.0]
        assert _metra(thoryvos(plaka), thoryvos(xontros)).ogkos == pytest.approx(
            plevres / 2 * math.sin(2 * math.pi / plevres) * (0.052**2 - 0.05**2) * 0.07, rel=0.25
        )
    a, b = _tr([(0, 0, 0, 1, 1, 1)], moires), _tr([(1, 0.2, 0.2, 2, 0.8, 0.8)], moires)
    assert _metra(thoryvos(a), thoryvos(b)).ogkos < 1e-6


def test_loxo_sxima() -> None:
    # κουτί στραμμένο 30° μέσα σε μεγαλύτερο: κοινός όγκος ο δικός του
    b = _tr([(0, 0, 0.2, 0.5, 0.3, 0.8)], 30) + np.array([1.0, 1.0, 0.0])
    k = _metra(_tr([(0, 0, 0, 3, 3, 1)]), b)
    assert k.ogkos == pytest.approx(0.5 * 0.3 * 0.6, rel=0.02)


def test_vathos_se_lepti_gonia() -> None:
    # σώμα που τυλίγει γωνία και μπαίνει 3 χιλ. και στις δύο όψεις: βάθος 3 χιλ., όχι όσο το σκέλος
    gonia = _tr([(0.997, -1, 0, 1.5, 1.5, 1), (-1, 0.997, 0, 0.997, 1.5, 1)])
    k = _metra(_tr([(0, 0, 0, 1, 1, 1)]), gonia)
    assert k.vathos == pytest.approx(0.003, abs=2e-5)
    assert k.ogkos == pytest.approx(0.003 + 0.997 * 0.003, rel=1e-3)


def test_polles_korifes_den_xanoun_tin_epikalypsi() -> None:
    # 300 κομμάτια των 3 εκ. με κενά 7 χιλ.: περισσότερες κορυφές από τα κελιά, ένα μόνο μπαίνει 2 χιλ. στον τοίχο
    komm: list[Kouti] = [(i * 0.037, 0.198 if i == 217 else 0.2, 0, i * 0.037 + 0.03, 0.3, 1) for i in range(300)]
    k = _metra(_tr([(0, 0, 0, 12, 0.2, 1)]), _tr(komm))
    assert k.ogkos == pytest.approx(0.03 * 0.002, rel=1e-3)
    assert k.vathos == pytest.approx(0.002, abs=2e-5)
    assert k.kentro[0] == pytest.approx(217 * 0.037 + 0.015, abs=1e-3)


def test_epikalyptomena_somata_kai_anoixto_stereo() -> None:
    # δύο σώματα του ίδιου στοιχείου πατούν το ένα στο άλλο: ο κοινός όγκος δεν μετρά δύο φορές
    a = _tr([(0, 0, 0, 2, 1, 1), (1, 0, 0, 3, 1, 1)])
    b = _tr([(0.5, 0.2, 0.2, 2.5, 0.4, 0.4)])
    assert _metra(a, b).ogkos == pytest.approx(2 * 0.2 * 0.2, rel=1e-3)
    n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    xoris_kapaki = a[~((n[:, 2] > 0) & (a[:, :, 2].min(axis=1) > 0.9))]
    assert _metra(xoris_kapaki, b).akyro > 0.5


# ---------------------------------------------------------------- μοντέλο


def _montelo(p: Path, metatopisi: float = 0.0, epipleon: bool = False, dilosi: str | None = None) -> Path:
    m = Mont([("01", 0.0)])
    # τοίχος μέσα σε πλάκα 20 εκ.: η παλιά «νόμιμη σύνδεση» δεν ισχύει στην πύλη
    m.stoixeio("IfcWall", "TOIXOS_1", "01", [(0, 0, 0, 4, 0.2, 3)])
    m.stoixeio("IfcSlab", "PLAKA_1", "01", [(0, 0, 2.8, 4, 4, 3.0)])
    # σωλήνας 6 χιλ. μέσα σε στήριγμα
    sol = m.stoixeio("IfcPipeSegment", "SOLINAS_1", "01", [(10 + metatopisi, 0, 0, 10.1 + metatopisi, 0.1, 2)])
    st = m.stoixeio("IfcPipeFitting", "STIRIGMA_1", "01", [(9.9, 0, 1, 10.006, 0.1, 1.05)])
    # γονέας και μέρος του
    gon = m.stoixeio("IfcRailing", "KAGKELO", "01", [(20, 0, 0, 22, 0.1, 1)])
    mer = m.stoixeio("IfcMember", "KAGKELO_meros", "01", [(20, 0, 0, 21, 0.1, 1)])
    ifcopenshell.api.aggregate.assign_object(m.f, products=[mer], relating_object=gon)
    if epipleon:
        m.stoixeio("IfcFurniture", "NTOULAPI", "01", [(1, 0.1, 0, 2, 0.7, 2)])
    if dilosi is not None:
        m.f.create_entity(
            "IfcRelInterferesElements",
            GlobalId=ifcopenshell.guid.new(),
            RelatingElement=sol,
            RelatedElement=st,
            InterferenceType=dilosi or None,
            ImpliedOrder=False,
        )
    return m.grapse(p)


def _kanones(p: Path, vathos: float = 0.01, **alla: Any) -> Path:
    k = {
        "kodikos": "EX-1",
        "a": {"klasi": "IfcPipeFitting"},
        "b": {"onoma": "^SOLINAS"},
        "megisto_vathos_m": vathos,
        "logos": "το στήριγμα αγκαλιάζει τον σωλήνα",
        "pigi": "φανταστικό φύλλο προϊόντος",
    }
    p.write_text(json.dumps({"eksaireseis": [k | alla]}), encoding="utf-8")
    return p


def _onomata(d: dict[str, Any], kathestos: str = "lathos") -> dict[frozenset[str], str]:
    return {
        frozenset(x["onoma"] for x in (e["a"], e["b"]) if x): e["eidos"]
        for e in d["evrimata"]
        if e["kathestos"] == kathestos
    }


SOL = frozenset({"SOLINAS_1", "STIRIGMA_1"})
TP = frozenset({"TOIXOS_1", "PLAKA_1"})
KAG = frozenset({"KAGKELO", "KAGKELO_meros"})


def test_episimi_o_ti_den_dilothike_einai_lathos(tmp_path: Path) -> None:
    r = pyli(_montelo(tmp_path / "a.ifc"), "episimi", nimata=1)
    assert not r.perna
    assert _onomata(r.dedomena) == {SOL: "epikalypsi", TP: "epikalypsi"}
    assert _onomata(r.dedomena, "themiti") == {KAG: "ifc"}
    e = next(x for x in r.dedomena["evrimata"] if x["zevgos"] == "IfcSlab – IfcWall")
    assert (e["vathos_m"], e["ogkos_m3"]) == (0.2, pytest.approx(4 * 0.2 * 0.2))


def test_dilosi_ifc_kai_clash(tmp_path: Path) -> None:
    r = pyli(_montelo(tmp_path / "a.ifc", dilosi=""), "episimi", nimata=1)
    assert _onomata(r.dedomena, "themiti") == {KAG: "ifc", SOL: "ifc"}
    # το «Clash» του προτύπου είναι εύρημα ελέγχου, όχι άδεια
    r = pyli(_montelo(tmp_path / "b.ifc", dilosi="Clash"), "episimi", nimata=1)
    assert SOL in _onomata(r.dedomena)


def test_dilomeni_alla_vathia_vgainei_xorista(tmp_path: Path) -> None:
    ifc = _montelo(tmp_path / "a.ifc", dilosi="", metatopisi=-0.06)  # ο σωλήνας μπαίνει 66 χιλ., το στήριγμα έχει 50
    r = pyli(ifc, "episimi", nimata=1)
    assert _onomata(r.dedomena, "themiti") == {KAG: "ifc", SOL: "ifc"}  # 50 χιλ. ακριβώς: στο όριο
    k = tmp_path / "o.json"
    k.write_text(json.dumps({"oria": {"dilomeni_vathos_m": 0.03}}), encoding="utf-8")
    r = pyli(ifc, "episimi", kanones=k, nimata=1)
    assert _onomata(r.dedomena, "dilomeni_vathia") == {SOL: "ifc"}
    # ο γονέας με το μέρος του μένει θεμιτός όσο βαθιά κι αν είναι, και η λίστα δεν προσθέτει λάθος
    assert _onomata(r.dedomena, "themiti") == {KAG: "ifc"}
    assert (r.dedomena["synolo"]["dilomenes_vathies"], r.dedomena["synolo"]["stamatoun"]) == (1, 1)
    grapse_pyli(r, tmp_path / "ex")
    assert "IfcRelInterferesElements" in (tmp_path / "ex" / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")
    # κανόνας του έργου για αυτό το βάθος τη δέχεται
    kan = json.loads(_kanones(k, 0.06).read_text(encoding="utf-8")) | {"oria": {"dilomeni_vathos_m": 0.03}}
    k.write_text(json.dumps(kan), encoding="utf-8")
    assert _onomata(pyli(ifc, "episimi", kanones=k, nimata=1).dedomena, "themiti")[SOL] == "kanonas"


def test_kanonas_isxyei_os_to_vathos_tou(tmp_path: Path) -> None:
    ifc = _montelo(tmp_path / "a.ifc")
    r = pyli(ifc, "episimi", kanones=_kanones(tmp_path / "k.json"), nimata=1)
    assert _onomata(r.dedomena, "themiti")[SOL] == "kanonas"
    assert r.dedomena["eksaireseis"][0]["evrimata"] == 1
    r = pyli(ifc, "episimi", kanones=_kanones(tmp_path / "k.json", 0.004), nimata=1)
    assert _onomata(r.dedomena)[SOL] == "vathytera"


def test_diplo_den_eksaireitai_me_kanona(tmp_path: Path) -> None:
    m = Mont([("01", 0.0)])
    m.stoixeio("IfcPipeFitting", "A", "01", [(0, 0, 0, 1, 1, 0.005)])
    m.stoixeio("IfcPipeSegment", "SOLINAS", "01", [(0, 0, 0, 1, 1, 0.005)])
    r = pyli(m.grapse(tmp_path / "a.ifc"), "episimi", kanones=_kanones(tmp_path / "k.json"), nimata=1)
    assert list(_onomata(r.dedomena).values()) == ["diplo"]


@pytest.mark.parametrize(
    "alla",
    [
        {"logos": " "},
        {"pigi": ""},
        {"megisto_vathos_m": 0},
        {"megisto_vathos_m": None},
        {"a": {}},
        {"a": {"onoma": ""}},
        {"a": "ola", "b": "ola"},
        {"a": {"agnosto": "x"}},
        {"a": {"onoma": "("}},
        {"sxolio": "x"},
    ],
)
def test_xalaros_kanonas_einai_sfalma(tmp_path: Path, alla: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="EX-1"):
        diavase_kanones(_kanones(tmp_path / "k.json", **alla))


def test_nea_eksairesi_thelei_egkrisi(tmp_path: Path) -> None:
    m = Mont([("01", 0.0)])
    m.stoixeio("IfcWall", "T", "01", [(0, 0, 0, 1, 1, 1)])
    ifc = m.grapse(tmp_path / "a.ifc")
    prin, neo = _kanones(tmp_path / "p.json", 0.01), _kanones(tmp_path / "n.json", 0.02)
    assert pyli(ifc, "episimi", kanones=prin, kanones_prin=prin, nimata=1).perna
    r = pyli(ifc, "episimi", kanones=neo, kanones_prin=prin, nimata=1)
    assert (r.perna, r.dedomena["nees_eksaireseis"]) == (False, ["EX-1"])
    neo.write_text(json.dumps({"oria": {"ogkos_m3": 0.001}}), encoding="utf-8")
    assert pyli(ifc, "episimi", kanones=neo, kanones_prin=prin, nimata=1).dedomena["nees_eksaireseis"] == [
        "oria.ogkos_m3"
    ]


# ---------------------------------------------------------------- πρόχειρη βαθμίδα


def test_procheiri_mono_nea_lathi(tmp_path: Path) -> None:
    vasi = _montelo(tmp_path / "v.ifc")
    apo = tmp_path / "plegmata.sqlite"

    def trexe(ifc: Path) -> Any:
        return pyli(ifc, "procheiri", vasi=vasi, apothiki=apo, nimata=1)

    r = trexe(_montelo(tmp_path / "idio.ifc"))
    assert r.perna
    assert (r.dedomena["synolo"]["elegxomena"], r.dedomena["synolo"]["metrithikan"]) == (0, 0)

    r = trexe(_montelo(tmp_path / "neo.ifc", epipleon=True))
    assert not r.perna
    assert _onomata(r.dedomena) == {frozenset({"TOIXOS_1", "NTOULAPI"}): "epikalypsi"}

    # ο σωλήνας μπήκε βαθύτερα στο στήριγμα: μετρά· βγήκε πιο έξω: δεν μετρά
    r = trexe(_montelo(tmp_path / "m.ifc", metatopisi=-0.01))
    assert [e["neo"] for e in r.dedomena["evrimata"]] == ["μεγάλωσε"]
    r = trexe(_montelo(tmp_path / "l.ifc", metatopisi=0.003))
    assert r.perna
    assert (r.dedomena["synolo"]["lathi"], r.dedomena["synolo"]["stamatoun"]) == (1, 0)


def test_allagmena_apo_etoima_trigona(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """ADR-0036: έτοιμα τρίγωνα συγκρίνονται χωρίς τριγωνιστή, με την ίδια κρίση. Οπή ή αβέβαιο κλειδί: όπως πριν."""
    kouti = (0.0, 0.0, 0.0, 4.0, 0.2, 3.0)
    onomata = ("IDIOS", "STROGG", "PIO_PANO", "KAI_ALLO", "ME_OPI", "XORIS_KLEIDI", "ALLI_SEIRA")

    def montelo(p: Path, neo: bool) -> Path:
        m = Mont([("01", 0.0)])
        for i, n in enumerate(onomata):
            k = tuple(x + 10 * i * (j % 3 == 1) for j, x in enumerate(kouti))
            dz = {"STROGG": 1e-5, "PIO_PANO": 0.01, "ME_OPI": 0.01, "XORIS_KLEIDI": 0.01}.get(n, 0.0) * neo
            koutia = [(*k[:5], k[5] + dz)] + [(5.0, *k[1:3], 6.0, *k[4:])] * (neo and n == "KAI_ALLO")
            e = m.stoixeio("IfcWall", n, "01", koutia)
            if n == "ALLI_SEIRA" and neo:  # ίδιο σώμα: σημεία ανάποδα, και ένα μακρινό που δεν το πιάνει κανένα τρίγωνο
                (fs,) = e.Representation.Representations[0].Items
                p_ = fs.Coordinates.CoordList
                fs.Coordinates.CoordList = (*p_[::-1], (99.0, 99.0, 99.0))
                fs.CoordIndex = [[len(p_) + 1 - x for x in f] for f in fs.CoordIndex]
            if n == "ME_OPI":
                o = m.stoixeio("IfcOpeningElement", "OPI", "01", [(1, k[1] - 1, 1, 2, k[4] + 1, 2)])
                m.f.create_entity(
                    "IfcRelVoidsElement", ifcopenshell.guid.new(), RelatingBuildingElement=e, RelatedOpeningElement=o
                )
        return m.grapse(p)

    neo, vasi = montelo(tmp_path / "n.ifc", True), montelo(tmp_path / "v.ifc", False)
    kan = diavase_kanones(None)

    def trexe() -> tuple[set[str], set[str]]:
        """Ονόματα όσων βγήκαν αλλαγμένα, και όσων της βάσης πέρασαν από τον τριγωνιστή."""
        n, v = Montelo(neo, None, 1), Montelo(vasi, None, 1)
        for m in (n, v):
            m.kleidia()[next(e.id() for e in m.stoixeia.values() if e.Name == "XORIS_KLEIDI")] = None
        r = pyli_mod.allagmena(n, v, kan)[0]
        return {n.stoixeia[g].Name for g in r}, {v.stoixeia[g].Name for g in v.st}

    allaxan = {"PIO_PANO", "KAI_ALLO", "ME_OPI", "XORIS_KLEIDI"}
    # άλλο κουτί στα έτοιμα τρίγωνα: άλλαξε χωρίς τριγωνιστή· ίδιο κουτί με άλλη γραφή: κρίνει εκείνος
    assert trexe() == (allaxan, {"ME_OPI", "XORIS_KLEIDI", "ALLI_SEIRA"})
    monkeypatch.setattr(pyli_mod, "etoima_trigona", lambda *a, **k: {})
    palia, me_trigonisti = trexe()
    assert palia == allaxan and me_trigonisti >= set(onomata) - {"IDIOS"}


def _xalasmeno(p: Path, eidos: str, neo: bool) -> Path:
    """Ένας τοίχος με χαλασμένα τρίγωνα. Στη νέα έκδοση άλλο κλειδί."""
    m = Mont([("01", 0.0)])
    e = m.stoixeio("IfcWall", "TOIXOS", "01", [(0, 0, 0, 4, 0.2, 3)])
    (rep,) = e.Representation.Representations
    (fs,) = rep.Items
    simeia = list(fs.Coordinates.CoordList)
    seira = [list(f) for f in fs.CoordIndex]
    if neo and eidos != "midenika":
        seira = [[len(simeia) + 1 - x for x in f] for f in seira]
        simeia = simeia[::-1]
    if eidos == "deiktis" and neo:
        seira[0][0] = len(simeia) + 5
    if eidos == "midenika":
        simeia = [(x[0], 0.0, 0.0) for x in simeia]  # όλα πάνω σε μία ευθεία
    if eidos.startswith("pnindex"):
        pn = list(range(1, len(simeia) + 1))
        if neo and eidos == "pnindex_coord":
            seira[0][0] = 0
        elif neo:
            pn[seira[0][0] - 1] = 0
        fs.PnIndex = pn
    fs.Coordinates.CoordList, fs.CoordIndex = simeia, seira
    if eidos == "midenika" and not neo:
        fs.Closed = False  # αλλιώς οι δύο εκδόσεις βγαίνουν ίδιες και δεν συγκρίνονται
    if eidos == "metasximatismos":
        f = m.f
        shmeio = f.create_entity("IfcCartesianPoint", (0.0, 0.0, 0.0))
        pigi = f.create_entity("IfcRepresentationMap", f.create_entity("IfcAxis2Placement3D", shmeio), None)
        pigi.MappedRepresentation = f.create_entity(
            "IfcShapeRepresentation", rep.ContextOfItems, "Body", "Tessellation", [fs]
        )
        telestis = f.create_entity("IfcCartesianTransformationOperator2D", LocalOrigin=shmeio)
        rep.Items = [f.create_entity("IfcMappedItem", pigi, telestis)]
    return m.grapse(p)


@pytest.mark.parametrize("eidos", ["deiktis", "metasximatismos", "midenika", "pnindex_coord", "pnindex_pn"])
def test_allagmena_me_xalasmena_trigona(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, eidos: str) -> None:
    """#792: η εντολή τελειώνει και βγάζει την ίδια αναφορά με τον δρόμο του τριγωνιστή."""
    neo, vasi = _xalasmeno(tmp_path / "n.ifc", eidos, True), _xalasmeno(tmp_path / "v.ifc", eidos, False)

    def trexe() -> Any:
        d = pyli(neo, "procheiri", vasi=vasi, nimata=1).dedomena
        return d["synolo"], [(e["eidos"], e["a"]["onoma"]) for e in d["evrimata"]]

    klisis: list[list[str]] = []
    fortose = pyli_mod.Montelo.fortose

    def kataskopos(m: Any, gids: Any) -> None:
        lista = list(gids)
        klisis.append([m.stoixeia[g].Name for g in lista if g in m.stoixeia])
        fortose(m, lista)

    monkeypatch.setattr(pyli_mod.Montelo, "fortose", kataskopos)
    synolo, evrimata = trexe()
    # οι δύο πρώτες κλήσεις είναι του `allagmena` (νέα, βάση): το στοιχείο το κρίνει ο τριγωνιστής
    assert klisis[:2] == [["TOIXOS"], ["TOIXOS"]]
    monkeypatch.setattr(pyli_mod, "etoima_trigona", lambda *a, **k: {})
    assert (synolo, evrimata) == trexe()


@pytest.mark.parametrize("eidos", ["deiktis", "pnindex_coord", "pnindex_pn"])
def test_etoima_trigona_deiktis_ektos_orion(tmp_path: Path, eidos: str) -> None:
    """#792: δείκτης εκτός ορίων, και το 0, δεν διαβάζεται ως άλλο σημείο: το στοιχείο πάει στον τριγωνιστή."""
    for neo, diavazetai in ((False, True), (True, False)):
        f = ifcopenshell.open(str(_xalasmeno(tmp_path / f"{neo}.ifc", eidos, neo)))
        toixoi = f.by_type("IfcWall")
        assert bool(etoima_trigona(f, toixoi)) is diavazetai


def test_procheiri_dilosi_pou_xathike(tmp_path: Path) -> None:
    r = pyli(_montelo(tmp_path / "n.ifc"), "procheiri", vasi=_montelo(tmp_path / "v.ifc", dilosi=""), nimata=1)
    assert _onomata(r.dedomena) == {SOL: "epikalypsi"}
    assert not r.perna


def test_anelegkto_kai_xoris_plegma_stamatoun(tmp_path: Path) -> None:
    m = Mont([("01", 0.0)])
    a = m.stoixeio("IfcWall", "ANOIXTO", "01", [(0, 0, 0, 1, 1, 1)])
    fs = a.Representation.Representations[0].Items[0]
    k = np.array(fs.Coordinates.CoordList)
    fs.CoordIndex = [t for t in fs.CoordIndex if k[np.array(t) - 1][:, 2].min() < 0.5]
    fs.Closed = False
    m.stoixeio("IfcFurniture", "B", "01", [(0.2, 0.2, 0.7, 0.5, 0.5, 0.95)])  # κάτω από την όψη που λείπει
    kenos = m.stoixeio("IfcFurniture", "KENO", "01", [(5, 5, 5, 6, 6, 6)])
    kenos.Representation.Representations[0].Items[0].CoordIndex = [(1, 1, 1)]
    r = pyli(m.grapse(tmp_path / "a.ifc"), "episimi", nimata=1)
    assert _onomata(r.dedomena) == {
        frozenset({"ANOIXTO", "B"}): "anelegkto",
        frozenset({"ANOIXTO"}): "anoixto",
        frozenset({"KENO"}): "xoris_plegma",
    }


def _ktirio(p: Path, *epipleon: tuple[str, str, Kouti], anoigma: Kouti | None = None, plithos: int = 120) -> Path:
    """Συνθετικό κτίριο 12 × 10 × 3 m με μικρούς κύβους που δεν ακουμπούν, και όσα του προσθέσεις."""
    m = Mont([("01", 0.0)])
    for i in range(plithos):
        x, y = i % 12, i // 12
        z = 0 if (x + y) % 2 else 2.5
        st = m.stoixeio("IfcFurniture", f"K{i}", "01", [(x, y, z, x + 0.5, y + 0.5, z + 0.5)])
    for klasi, onoma, k in epipleon:
        m.stoixeio(klasi, onoma, "01", [k])
    if anoigma is not None:
        a = m.stoixeio("IfcOpeningElement", "ANOIGMA", "01", [anoigma])
        m.f.create_entity(
            "IfcRelVoidsElement",
            GlobalId=ifcopenshell.guid.new(),
            RelatingBuildingElement=st,
            RelatedOpeningElement=a,
        )
    return m.grapse(p)


DOKARI: Kouti = (3, 2.6, 1.5, 4.2, 2.7, 1.7)
XILIA: Kouti = tuple(1000 * x for x in DOKARI)  # type: ignore[assignment]


@pytest.mark.parametrize(
    ("dokari", "eidos"),
    [
        (DOKARI, None),
        (XILIA, "ektos_ktiriou"),
        ((-8, 2.6, 1.5, 22, 2.7, 1.7), "pio_megalo_apo_ktirio"),
        ((2.6, 2.6, 61, 2.8, 2.8, 61.2), None),
        ((2.6, 2.6, 63, 2.8, 2.8, 63.2), "ektos_ktiriou"),
    ],
)
def test_stoixeio_ekso_apo_to_ktirio(tmp_path: Path, dokari: Kouti, eidos: str | None) -> None:
    """Δοκάρι επί 1000 φεύγει χιλιόμετρα μακριά και δεν ακουμπά τίποτα: οι επικαλύψεις μόνες τους θα περνούσαν."""
    ifc = _ktirio(tmp_path / "a.ifc", ("IfcBeam", "DOKARI", dokari))
    r = pyli(ifc, "episimi", nimata=1)
    assert _onomata(r.dedomena) == ({} if eidos is None else {frozenset({"DOKARI"}): eidos})
    assert r.perna is (eidos is None)
    assert ("Έξω από το κτίριο ή μεγαλύτερα" in _md(r.dedomena)) is (eidos is not None)


def test_ena_lathos_den_metakinei_to_ktirio(tmp_path: Path) -> None:
    """Σε μικρό μοντέλο ένα στοιχείο χιλιόμετρα μακριά δεν βγάζει έξω τα σωστά."""
    r = pyli(_ktirio(tmp_path / "a.ifc", ("IfcBeam", "DOKARI", XILIA), plithos=12), "episimi", nimata=1)
    assert _onomata(r.dedomena) == {frozenset({"DOKARI"}): "ektos_ktiriou"}


def test_to_perithorio_einai_parametros(tmp_path: Path) -> None:
    ifc = _ktirio(tmp_path / "a.ifc", ("IfcBeam", "DOKARI", (2.6, 2.6, 63, 2.8, 2.8, 63.2)))
    kan = tmp_path / "k.json"
    kan.write_text(json.dumps({"oria": {"ktirio_perithorio_m": 80}}), encoding="utf-8")
    assert pyli(ifc, "episimi", kan, nimata=1).perna


def test_anoigma_ekso_apo_to_ktirio_kai_sto_proxeiro(tmp_path: Path) -> None:
    """Το άνοιγμα έφυγε, το σώμα του τοίχου έμεινε ίδιο: το πρόχειρο το βλέπει. Ό,τι υπήρχε ήδη δεν το σταματά."""
    kalo = _ktirio(tmp_path / "a.ifc", plithos=12)
    kako = _ktirio(tmp_path / "b.ifc", plithos=12, anoigma=XILIA)
    r = pyli(kako, "procheiri", vasi=kalo, nimata=1)
    assert not r.perna
    assert _onomata(r.dedomena) == {frozenset({"ANOIGMA"}): "ektos_ktiriou"}
    r = pyli(kako, "procheiri", vasi=kako, nimata=1)
    assert r.perna and r.dedomena["synolo"]["lathi"] == 1


@pytest.mark.parametrize(("orio", "plithos"), [(None, 1), (0.0011, 1), (0.0013, 2), (0.0001, 0)])
def test_poly_mikro_stoixeio_einai_proeidopoiisi(tmp_path: Path, orio: float | None, plithos: int) -> None:
    """Δοκάρι χίλιες φορές μικρότερο μένει κοντά στο κτίριο: γράφεται με το όνομά του και δεν σταματά."""
    mikro: Kouti = (0.7, 0.7, 0.7, 0.7009, 0.7001, 0.7001)
    ligo_pano: Kouti = (0.7, 0.8, 0.7, 0.7012, 0.8001, 0.7001)
    ifc = _ktirio(tmp_path / "a.ifc", ("IfcBeam", "MIKRO", mikro), ("IfcBeam", "ORIAKO", ligo_pano), plithos=12)
    kan = tmp_path / "k.json"
    kan.write_text(json.dumps({"oria": {} if orio is None else {"mikro_m": orio}}), encoding="utf-8")
    r = pyli(ifc, "episimi", kan, nimata=1)
    assert r.perna and [x["onoma"] for x in r.dedomena["poly_mikra"]] == ["MIKRO", "ORIAKO"][:plithos]
    assert ("«MIKRO» `" in _md(r.dedomena)) is (plithos > 0)


def test_mi_peperasmenes_syntetagmenes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    alithina = pyli_mod.plegmata

    def me_apeiro(f: Any, lista: list[Any], **kw: Any) -> Any:
        pl = alithina(f, lista, **kw)
        for e in lista:
            if e.Name in ("K3", "ANOIGMA"):
                pl[e.id()][0][0, 0] = np.inf
        return pl

    monkeypatch.setattr(pyli_mod, "plegmata", me_apeiro)
    r = pyli(_ktirio(tmp_path / "a.ifc", plithos=12, anoigma=(11, 0, 0, 11.2, 0.2, 0.2)), "episimi", nimata=1)
    assert _onomata(r.dedomena) == {frozenset({"K3"}): "xoris_plegma", frozenset({"ANOIGMA"}): "xoris_plegma"}
    assert not r.perna


def test_stoixeio_xoris_soma_grafetai(tmp_path: Path) -> None:
    """Στοιχείο χωρίς σώμα και χωρίς μέρη δεν σταματά, αλλά γράφεται ότι δεν ελέγχθηκε. Το σύνολο με μέρη όχι."""
    m = Mont([("01", 0.0)])
    meros = m.stoixeio("IfcFurniture", "MEROS", "01", [(0, 0, 0, 1, 1, 1)])
    kena = {n: m.stoixeio("IfcFurniture", n, "01", [(5, 5, 5, 6, 6, 6)]) for n in ("SYNOLO", "KENO")}
    for e in kena.values():
        e.Representation = None
    ifcopenshell.api.aggregate.assign_object(m.f, products=[meros], relating_object=kena["SYNOLO"])
    r = pyli(m.grapse(tmp_path / "a.ifc"), "episimi", nimata=1)
    assert [x["onoma"] for x in r.dedomena["xoris_soma"]] == ["KENO"] and r.perna
    assert "Δεν ελέγχθηκαν 1 στοιχεία που δεν έχουν ούτε σώμα ούτε μέρη** (IfcFurniture 1)" in _md(r.dedomena)


GEMATI: list[Kouti] = [(0, 0, 0, 3, 3, 0.1)]
ME_TRYPA: list[Kouti] = [(0, 0, 0, 1, 3, 0.1), (2, 0, 0, 3, 3, 0.1), (1, 0, 0, 2, 1, 0.1), (1, 2, 0, 2, 3, 0.1)]
OPI: Kouti = (1, 1, -0.1, 2, 2, 0.2)


def _plaka_me_opi(p: Path, plaka: list[Kouti], opi: Kouti) -> Path:
    m = Mont([("01", 0.0)])
    a = m.stoixeio("IfcSlab", "PLAKA", "01", plaka)
    b = m.stoixeio("IfcOpeningElement", "OPI", "01", [opi])
    m.stoixeio("IfcFurniture", "B", "01", [(0.2, 0.2, 0.05, 0.4, 0.4, 0.5)])
    m.f.create_entity(
        "IfcRelVoidsElement",
        GlobalId=ifcopenshell.guid.new(),
        RelatingBuildingElement=a,
        RelatedOpeningElement=b,
    )
    return m.grapse(p)


@pytest.mark.parametrize(
    ("plaka", "opi", "logos"),
    [
        (GEMATI, OPI, None),
        (ME_TRYPA, OPI, "το σώμα έχει ήδη τρύπα εκεί"),
        (GEMATI, (1, 1, 0.5, 2, 2, 0.8), "έξω από το σώμα"),
    ],
)
def test_anoigma_pou_den_kovei(tmp_path: Path, plaka: list[Kouti], opi: Kouti, logos: str | None) -> None:
    """Προειδοποίηση με όνομα, GlobalId και πλήθος. Δεν είναι λάθος όσο ο όγκος βγαίνει σωστός."""
    d = pyli(_plaka_me_opi(tmp_path / "a.ifc", plaka, opi), "episimi", nimata=1).dedomena
    assert not any(e["eidos"] == "opi_dyo_fores" for e in d["evrimata"])
    assert ("δεν κόβουν υλικό" in _md(d)) is (logos is not None)
    if logos is None:
        assert d["diples_opes"] == []
        return
    (x,) = d["diples_opes"]
    assert (x["stoixeio"]["onoma"], x["plithos"]) == ("PLAKA", 1)
    assert [(a["onoma"], len(a["global_id"]), a["logos"]) for a in x["anoigmata"]] == [("OPI", 22, logos)]
    assert x["ogkos_me_m3"] == pytest.approx(x["ogkos_xoris_m3"])


@pytest.mark.parametrize(("epipleon", "lathos"), [(0.0, False), (0.0004, False), (16.0, True), (-1.6, True)])
def test_lathos_ogkos_meta_to_kopsimo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, epipleon: float, lathos: bool
) -> None:
    """Ο τριγωνιστής έβγαλε λάθος σώμα: σταματά με την αιτία, και η επικάλυψη με τον γείτονα μένει και τη γράφει."""
    fortose = pyli_mod.Montelo.fortose

    def me_lathos(self: Any, gids: Any) -> None:  # ένα κουτί παραπάνω πιο πέρα, ανάποδο όταν ο όγκος αφαιρεί
        prin = set(self.st)
        fortose(self, gids)
        for x in (x for g, x in self.st.items() if g not in prin and x.e.Name == "PLAKA" and epipleon):
            a = abs(epipleon) ** (1 / 3)
            v, t = _plegma([(5, 5, 0, 5 + a, 5 + a, a)])
            x.t = np.concatenate([x.t, (t if epipleon > 0 else t[:, ::-1]) + len(x.v)])
            x.v = np.concatenate([x.v, v])

    monkeypatch.setattr(pyli_mod.Montelo, "fortose", me_lathos)
    ifc = _plaka_me_opi(tmp_path / "a.ifc", ME_TRYPA, OPI)
    d = pyli(ifc, "episimi", nimata=1).dedomena
    ev = {frozenset(_zevgos(e)): e for e in d["evrimata"]}
    zevgos = ev[frozenset({"PLAKA", "B"})]
    assert zevgos["kathestos"] == "lathos" and ("αιτία: ο όγκος του «PLAKA»" in zevgos["logos"]) is lathos
    assert (frozenset({"PLAKA"}) in ev) is lathos
    if lathos:
        x = ev[frozenset({"PLAKA"})]
        assert x["eidos"] == "opi_dyo_fores" and "0.8000 m³ χωρίς τα ανοίγματα" in x["logos"]


def _zevgos(e: dict[str, Any]) -> list[str]:
    return [x["onoma"] for x in (e["a"], e["b"]) if x]


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = str(_montelo(tmp_path / "a.ifc"))
    ex = tmp_path / "ex"
    ent = ["elegxos-epikalypseon", ifc, str(ex), "--nimata", "1"]
    assert main([*ent, "--pyli", "episimi", "--diergasies", "2", "--kommati-m", "0.5"]) == 1
    assert "ΣΤΑΜΑΤΑ" in capsys.readouterr().out
    assert json.loads((ex / ARXEIO_PYLIS).read_text(encoding="utf-8"))["perna"] is False
    assert "ΣΤΑΜΑΤΑ" in (ex / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")
    assert (ex / ARXEIO_PYLIS_BCF).is_file()
    assert main([*ent, "--pyli", "episimi"]) == 2
    assert main([*ent, "--pyli", "procheiri", "--vasi", ifc, "--force"]) == 0
    assert main([*ent, "--pyli", "procheiri", "--force"]) == 2
    assert main([*ent, "--pyli", "episimi", "--vasi", ifc, "--force"]) == 2
    assert main([*ent, "--vasi", ifc]) == 2
    par = tmp_path / "par.json"
    par.write_text(json.dumps({"exairoumenes_klaseis": ["IfcElement"]}), encoding="utf-8")
    assert main([*ent, "--pyli", "episimi", "--parametroi", str(par), "--force"]) == 2  # όχι χαλάρωση από το πλάι


def test_ypopsifia_vriskei_kai_to_periexomeno() -> None:
    class K:
        def __init__(self, *k: float) -> None:
            self.kouti = np.array(k)

    assert ypopsifia([K(0, 0, 0, 9, 9, 9), K(1, 1, 1, 2, 2, 2)], 0.0) == [(0, 1)]  # type: ignore[list-item]


# ---------------------------------------------------------------- σώμα ενός στοιχείου


def _ena(p: Path, klasi: str, dx: float = 0.0, platos: float = 0.1, ypsos: float = 3, anapoda: bool = False) -> Path:
    """Κουτί 10 × 10 εκ.· οι πάνω κορυφές μετακινούνται κατά dx και παίρνουν άλλο πλάτος."""
    m = Mont([("01", 0.0)])
    e = m.stoixeio(klasi, "SOLINAS", "01", [(0, 0, 0, 0.1, 0.1, ypsos)])
    fs = e.Representation.Representations[0].Items[0]
    fs.Coordinates.CoordList = [(x * platos / 0.1 + dx if z > 0 else x, y, z) for x, y, z in fs.Coordinates.CoordList]
    if anapoda:
        fs.CoordIndex = [t[::-1] for t in fs.CoordIndex]
    return m.grapse(p)


@pytest.mark.parametrize(
    ("klasi", "alla", "eidi"),
    [
        ("IfcPipeSegment", {}, []),
        ("IfcPipeSegment", {"dx": 0.1}, ["loxos"]),
        ("IfcPipeSegment", {"platos": 0.08}, ["loxos"]),
        ("IfcPipeSegment", {"dx": 0.1, "ypsos": 0.15}, []),  # κοντός: δεν είναι κατακόρυφος σωλήνας
        ("IfcMember", {"dx": 0.1}, []),
        ("IfcMember", {"anapoda": True}, ["anapodo"]),
    ],
)
def test_soma(tmp_path: Path, klasi: str, alla: dict[str, Any], eidi: list[str]) -> None:
    r = pyli(_ena(tmp_path / "a.ifc", klasi, **alla), "episimi", nimata=1)
    assert [e["eidos"] for e in r.dedomena["evrimata"]] == eidi
    assert r.perna is not bool(eidi)


def test_loxos_me_kanona_kai_afxisi(tmp_path: Path) -> None:
    k = tmp_path / "k.json"
    kan = {"kodikos": "S", "a": {"onoma": "SOL"}, "eidos": "loxos", "megisto_m": 0.02, "logos": "x", "pigi": "y"}
    k.write_text(json.dumps({"eksaireseis": [kan]}), encoding="utf-8")
    mikro, megalo = (_ena(tmp_path / f"{x}.ifc", "IfcPipeSegment", dx=x) for x in (0.015, 0.03))
    assert pyli(mikro, "episimi", kanones=k, nimata=1).perna
    assert not pyli(megalo, "episimi", kanones=k, nimata=1).perna
    # πρόχειρο χωρίς κανόνα: το παλιό εύρημα περνά όσο δεν μεγαλώνει
    assert pyli(mikro, "procheiri", vasi=megalo, nimata=1).perna
    r = pyli(megalo, "procheiri", vasi=mikro, nimata=1)
    assert [e["neo"] for e in r.dedomena["evrimata"]] == ["μεγάλωσε"]
    for lathos in ({"eidos": "anapodo"}, {"megisto_m": 0}, {"b": "ola"}, {"a": "ola"}):
        k.write_text(json.dumps({"eksaireseis": [kan | lathos]}), encoding="utf-8")
        with pytest.raises(ValueError, match="S"):
            diavase_kanones(k)


def test_mono_aksonas_kai_syndesi_se_thyres(tmp_path: Path) -> None:
    m = Mont([("01", 0.0)])
    e = m.stoixeio("IfcCovering", "AKSONAS", "01", [(5, 5, 0, 6, 6, 1)])
    e.Representation.Representations[0].Items = []
    e.Representation.Representations[0].RepresentationIdentifier = "Axis"
    thyres = []
    for i in range(2):
        s = m.stoixeio("IfcPipeSegment", f"S{i}", "01", [(0, 0, i * 0.98, 0.1, 0.1, i * 0.98 + 1)])
        thyres.append(m.f.create_entity("IfcDistributionPort", GlobalId=ifcopenshell.guid.new()))
        m.f.create_entity("IfcRelNests", GlobalId=ifcopenshell.guid.new(), RelatingObject=s, RelatedObjects=[thyres[i]])
    m.f.create_entity(
        "IfcRelConnectsPorts", GlobalId=ifcopenshell.guid.new(), RelatingPort=thyres[0], RelatedPort=thyres[1]
    )
    r = pyli(m.grapse(tmp_path / "a.ifc"), "episimi", nimata=1)
    assert _onomata(r.dedomena) == {frozenset({"AKSONAS"}): "xoris_plegma"}
    assert [e["logos"] for e in r.dedomena["evrimata"] if e["kathestos"] == "themiti"] == ["IfcRelConnectsPorts"]


def test_tomi_me_dyo_idia_somata_kai_kouti() -> None:
    from shapely.geometry import box

    v, t = _plegma([(0, 0, 0, 1, 1, 1), (0, 0, 0, 1, 1, 1)])
    p = np.asarray(v, dtype=float), np.asarray(t, dtype=np.int64)
    assert tomi(p, 0.5).area == pytest.approx(1.0)
    assert tomi(p, 0.5, box(0.25, 0.25, 0.5, 0.75)).area == pytest.approx(0.125)
    assert tomi(p, 5.0).is_empty


def _xoris_opsi(e: Any, z: float) -> None:
    """Βγάζει από το πλέγμα την οριζόντια όψη που είναι σε αυτό το ύψος."""
    fs = e.Representation.Representations[0].Items[0]
    k = np.array(fs.Coordinates.CoordList)
    fs.CoordIndex = [t for t in fs.CoordIndex if np.abs(k[np.array(t) - 1][:, 2] - z).max() > 1e-6]
    fs.Closed = False


def test_anoixto_plegma_den_dinei_arithmo(tmp_path: Path) -> None:
    m = Mont([("01", 0.0)])
    # δύο κουτιά χωρίς τις όψεις που κοιτάζονται: η κατακόρυφη ακτίνα τα βλέπει σαν ένα γεμάτο
    a = m.stoixeio("IfcWindow", "FYLLO", "01", [(0, 0, 0, 1, 1, 1), (0, 0, 2, 1, 1, 3), (5, 0, 0, 6, 1, 1)])
    _xoris_opsi(a, 2.0)
    fs = a.Representation.Representations[0].Items[0]
    k = np.array(fs.Coordinates.CoordList)
    fs.CoordIndex = [
        t for t in fs.CoordIndex if np.abs(k[np.array(t) - 1][:, 2] - 1).max() > 1e-6 or k[t[0] - 1][0] >= 5
    ]
    m.stoixeio("IfcPlate", "TZAMI", "01", [(0.2, 0.2, 1.2, 0.8, 0.8, 1.8)])  # στο κενό ανάμεσα
    m.stoixeio("IfcPlate", "ALLOU", "01", [(5.5, 0.2, 0.2, 7, 0.8, 0.8)])  # πάνω στο κουτί που κλείνει
    ifc = m.grapse(tmp_path / "a.ifc")
    kanones = _kanones(tmp_path / "k.json", 5.0, a={"klasi": "IfcWindow"}, b={"onoma": "TZAMI"})
    for k_ in (None, kanones):  # ούτε κανόνας του έργου το δέχεται
        r = pyli(ifc, "episimi", k_, nimata=1).dedomena
        ana = {x["b"]["onoma"] if x["a"]["onoma"] == "FYLLO" else x["a"]["onoma"]: x for x in r["evrimata"] if x["b"]}
        assert (ana["TZAMI"]["kathestos"], ana["TZAMI"]["eidos"]) == ("lathos", "anelegkto")
        assert ana["TZAMI"]["logos"] == "δεν μετρήθηκε, ανοιχτό πλέγμα: FYLLO"
        assert (ana["TZAMI"]["ogkos_m3"], ana["TZAMI"]["vathos_m"]) == (0, 0)
        assert ana["ALLOU"]["eidos"] == "epikalypsi"
        assert ana["ALLOU"]["ogkos_m3"] == pytest.approx(0.5 * 0.6 * 0.6)


def _anoixto_me(p: Path, kouti: tuple[float, ...], onoma: str = "SOMA", anoixto: bool = True) -> Path:
    """Λεπτή πλάκα χωρίς την πάνω στενή όψη της, και ένα κουτί κοντά της."""
    m = Mont([("01", 0.0)])
    a = m.stoixeio("IfcCovering", "MONOSI", "01", [(0, 0, 0, 2, 0.1, 3)])
    if anoixto:
        _xoris_opsi(a, 3.0)
    m.stoixeio("IfcPlate", onoma, "01", [kouti])
    return m.grapse(p)


@pytest.mark.parametrize(
    ("kouti", "eidos", "vathos"),
    [
        ((0.5, 0.09, 1, 1, 0.3, 1.5), "epikalypsi", 0.01),  # μπαίνει 1 εκ.
        ((0.5, 0.098, 1, 1, 0.3, 1.5), "epikalypsi", 0.002),  # μπαίνει 2 χιλ.
        ((0.5, 0.02, 1, 1, 0.08, 1.5), "epikalypsi", 0.06),  # ολόκληρο μέσα, κανένα πρόσωπο δεν τέμνεται
        ((0.5, 0.05, 1, 1, 0.1, 1.5), "epikalypsi", 0.05),  # μέσα, και ένα πρόσωπο συμπίπτει
        ((-1, 0, 1, 3, 0.1, 1.5), "epikalypsi", 0.1),  # τη διαπερνά, και οι δύο μεγάλες όψεις συμπίπτουν
        ((0.5, 0.1, 1, 1, 0.3, 1.5), None, 0),  # ακουμπά
        ((0.5, 0.0995, 1, 1, 0.3, 1.5), None, 0),  # μισό χιλιοστό, κάτω από το όριο
        ((0.5, 0.0992, 1, 1, 0.3, 1.5), None, 0),  # 0,8 χιλιοστά, κάτω από το όριο
        ((0.5, 0.3, 1, 1, 0.5, 1.5), None, 0),  # μακριά
        ((0.5, 0.02, 2.97, 1, 0.08, 3.2), "anelegkto", 0),  # στην τρύπα
    ],
)
def test_anoixto_soma_metrietai(tmp_path: Path, kouti: Any, eidos: str | None, vathos: float) -> None:
    r = pyli(_anoixto_me(tmp_path / "a.ifc", kouti), "episimi", nimata=1).dedomena
    e = [x for x in r["evrimata"] if x["b"]]
    assert [x["eidos"] for x in e] == ([eidos] if eidos else [])
    if vathos:  # το βάθος είναι κάτω όριο
        assert 0.5 * vathos < e[0]["vathos_m"] <= vathos + 1e-6
        assert "βάθος τουλάχιστον" in e[0]["logos"] and "MONOSI" in e[0]["logos"]
    # το ίδιο μοντέλο με κλειστό σώμα λέει το ίδιο, εκεί που δεν φταίει η τρύπα
    if eidos != "anelegkto":
        r = pyli(_anoixto_me(tmp_path / "k.ifc", kouti, anoixto=False), "episimi", nimata=1).dedomena
        assert [x["eidos"] for x in r["evrimata"]] == ([eidos] if eidos else [])


def test_procheiri_neo_soma_se_anoixto(tmp_path: Path) -> None:
    """Η παλιά κατάσταση δεν κρύβει ό,τι άλλαξε, και ό,τι δεν άλλαξε δεν σταματά το πρόχειρο."""

    def trexe(neo: tuple[float, ...], prin: tuple[float, ...]) -> Any:
        v, n = _anoixto_me(tmp_path / "v.ifc", prin), _anoixto_me(tmp_path / "n.ifc", neo)
        r = pyli(n, "procheiri", vasi=v, nimata=1)
        return r.perna, [(e["eidos"], e["neo"]) for e in r.dedomena["evrimata"] if e["b"]]

    trypa = (0.5, 0.02, 2.97, 1, 0.08, 3.2)
    assert trexe(trypa, trypa) == (True, [])
    assert trexe((0.5, 0.02, 2.96, 1, 0.08, 3.2), trypa) == (False, [("anelegkto", "άλλαξε και δεν μετρήθηκε")])
    mesa = (0.5, 0.08, 1, 1, 0.3, 1.5)
    assert trexe(mesa, (0.5, 0.1, 1, 1, 0.3, 1.5)) == (False, [("epikalypsi", "νέο")])
    assert trexe((0.5, 0.08, 1, 1, 0.31, 1.5), mesa) == (True, [("epikalypsi", None)])


@pytest.mark.parametrize(("y", "eidos"), [(0.102, None), (0.09, "epikalypsi")])
def test_plegma_pou_xalase_sto_kopsimo(tmp_path: Path, y: float, eidos: str | None) -> None:
    """Το IFC έχει κλειστό σώμα και το πλέγμα μετά το κόψιμο έχει τρύπα: κρίνει το σώμα χωρίς τα ανοίγματα."""
    f = Mont([("01", 0.0)])
    f.stoixeio("IfcCovering", "MONOSI", "01", [(0, 0, 0, 2, 0.1, 3), (0, 0.1, 0, 0.3, 1, 3)])  # γωνία
    f.stoixeio("IfcPlate", "SOMA", "01", [(0.5, y, 2.5, 1, 0.3, 2.99), (0.5, 0, 3.1, 1, 0.3, 3.2)])
    m = Montelo(f.grapse(tmp_path / "a.ifc"), None, 1)
    m.fortose(m.stoixeia)
    olo = {g: (x.v, x.t) for g, x in m.st.items()}
    m.akopa = lambda gids: {g: olo[g] for g in gids}  # type: ignore[method-assign]
    g = next(g for g, e in m.stoixeia.items() if e.Name == "MONOSI")
    v, t = olo[g]
    m.st[g] = replace(m.st[g], t=t[np.abs(v[t][:, :, 2] - 3).max(axis=1) > 1e-6])  # χωρίς την πάνω όψη
    a, b = sorted(m.st)
    k = metrise_zevgi(m.st, [(a, b)], Oria())[a, b]
    assert k.akyro > 0.1
    e = krine(m, a, b, k, Kanones())
    assert (e and e["eidos"]) == eidos


def test_loxes_ravdoi_vriskontai_apo_tis_tomes() -> None:
    """Δύο λοξές ράβδοι που διασταυρώνονται μακριά από τη μέση τους: τα πρόσωπα μόνα τους δεν δίνουν σημείο."""
    v = np.array([(x, y, z) for z in (0, 0.02) for y in (0, 0.02) for x in (0, 2)], float)
    k = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6)]
    tr = v[np.array([*k, (1, 3, 5), (3, 7, 5)])]

    def ravdos(gonia: float, thesi: tuple[float, float, float]) -> Any:
        c, s = np.cos(gonia), np.sin(gonia)
        return tr @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + np.array(thesi)

    def vathos(a: Any, b: Any) -> float:
        oria = [(x.min(axis=(0, 1)), x.max(axis=(0, 1))) for x in (a, b)]
        kouti = np.concatenate([np.maximum(oria[0][0], oria[1][0]), np.minimum(oria[0][1], oria[1][1])])
        r = metrise_anoixta(a, b, kouti, 0.001, 0.1, 0.9)
        assert not r.avevaio
        return r.vathos

    a = ravdos(0.7, (0, 0, 0))
    for z, koino in ((0.01, 0.01), (0.015, 0.005)):
        assert 0.001 < vathos(a, ravdos(-0.5, (0.1, 0.9, z))) <= koino + 1e-9
    # πλάι πλάι: το κοινό κουτί είναι μεγάλο, η επικάλυψη λεπτή
    n = np.array([-np.sin(0.7), np.cos(0.7)])
    assert vathos(a, ravdos(0.7, (*(0.0193 * n), 0))) == 0  # 0,7 χιλιοστά, κάτω από το όριο
    assert 0.001 < vathos(a, ravdos(0.7, (*(0.017 * n), 0))) <= 0.003 + 1e-9


def test_perielixi_kai_apostasi() -> None:
    v = np.array([(x, y, z) for z in (0, 1) for y in (0, 1) for x in (0, 1)], float)
    k = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6)]
    tr = v[np.array([*k, (1, 3, 5), (3, 7, 5)])]
    p = np.array([(0.5, 0.5, 0.5), (0.1, 0.2, 0.9), (1.5, 0.5, 0.5), (2, 2, 2)])
    assert perielixi(p, tr) == pytest.approx([1, 1, 0, 0], abs=1e-9)
    assert perielixi(p[:1], tr[:-2]) == pytest.approx([5 / 6])  # λείπει μία από τις έξι όψεις
    assert apostasi(p, tr) == pytest.approx([0.5, 0.1, 0.5, 3**0.5])
    # πολλά τρίγωνα: οι μακρινές ομάδες προσεγγίζονται, το μέσα και το έξω μένουν καθαρά
    for _ in range(4):
        a, b, c = tr[:, 0], tr[:, 1], tr[:, 2]
        d, e, f = (a + b) / 2, (b + c) / 2, (c + a) / 2
        tr = np.concatenate([np.stack(x, axis=1) for x in ((a, d, f), (d, b, e), (f, e, c), (d, e, f))])
    p = np.random.default_rng(1).uniform(-0.5, 1.5, (400, 3))
    mesa = ((p > 0) & (p < 1)).all(axis=1)
    ekso = np.linalg.norm(np.maximum(np.maximum(-p, p - 1), 0), axis=1)
    assert apostasi(p, tr) == pytest.approx(np.where(mesa, np.minimum(p, 1 - p).min(axis=1), ekso))
    assert len(tr) == 3072 and mesa.any() and perielixi(p, tr) == pytest.approx(mesa.astype(float), abs=0.02)


def test_anoixto_diplo_vriskete_akomi(tmp_path: Path) -> None:
    m = Mont([("01", 0.0)])
    for onoma in ("A1", "A2"):
        e = m.stoixeio("IfcPlate", onoma, "01", [(0, 0, 0, 1, 1, 1), (0, 0, 2, 1, 1, 3)])
        fs = e.Representation.Representations[0].Items[0]
        k = np.array(fs.Coordinates.CoordList)
        y = k[np.array(fs.CoordIndex) - 1][:, :, 1]
        fs.CoordIndex = [t for t, ok in zip(fs.CoordIndex, np.ptp(y, axis=1) > 0, strict=True) if ok]
        fs.Closed = False
    r = pyli(m.grapse(tmp_path / "a.ifc"), "episimi", nimata=1).dedomena
    assert _onomata(r)[frozenset({"A1", "A2"})] == "diplo"


def test_anoixto_mikos() -> None:
    v = np.array([(x, y, z) for z in (0, 1) for y in (0, 1) for x in (0, 1)], float)
    k = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6)]
    t = np.array([*k, (1, 3, 5), (3, 7, 5)])
    assert anoixto_mikos((v, t), 1e-4)[0] == 0
    mikos, kouti = anoixto_mikos((v, t[:-2]), 1e-4)
    assert mikos == pytest.approx(4) and kouti == [1, 0, 0, 1, 1, 1]
    # ακμή που από τη μία πλευρά χωρίζεται στα δύο: κλειστό στερεό
    v = np.vstack([v, (1, 0.5, 0)])
    t = np.array([*k, (3, 7, 5), (1, 8, 5), (8, 3, 5)])
    assert anoixto_mikos((v, t), 1e-4)[0] == 0


def _seira_kouton(n: int) -> dict[str, Any]:
    """Κουτιά στη σειρά, σε δύο ορόφους, που το καθένα μπαίνει 0,2 μ. στο επόμενο."""
    st = {}
    for i in range(n):
        x, z = 1.0 * (i % 10), 3.0 * (i // 10)
        tr = _tr([(x, 0.0, z, x + 1.2, 1.0 + 0.01 * i, z + 1.0)])
        v = tr.reshape(-1, 3)
        kouti = np.concatenate([v.min(0), v.max(0)])
        t = np.arange(len(v)).reshape(-1, 3)
        st[f"g{i}"] = pyli_mod.Stoixeio(None, v, t, kouti, 1.0, 1.0, "")
    return st


def _zevgi_seiras(n: int) -> list[tuple[str, str]]:
    # Ανακατεμένη σειρά: το αποτέλεσμα δεν πρέπει να εξαρτάται από το πώς μοιράστηκαν τα ζεύγη.
    z = [(f"g{i}", f"g{i + 1}") for i in range(n - 1) if i % 10 != 9]
    return z[::2] + z[1::2]


@pytest.mark.parametrize(("partida", "trigona", "pleura"), [(1, 500_000, 3.0), (3, 500_000, 0.7), (64, 30, 3.0)])
def test_ta_kommatia_den_allazoun_apotelesma(partida: int, trigona: int, pleura: float) -> None:
    """ADR-0040: όσο μικρά κι αν είναι τα κομμάτια, κάθε ζεύγος μετριέται μία φορά και βγαίνει ίδιο, στην ίδια σειρά."""
    st, zevgi, o = _seira_kouton(20), _zevgi_seiras(20), pyli_mod.Oria()
    olo = pyli_mod.metrise_zevgi(st, zevgi, o)
    assert list(olo) == zevgi
    for (a, b), k in olo.items():
        assert k == metrise(
            st[a].v[st[a].t], st[b].v[st[b].t], pyli_mod._koino_kouti(st[a], st[b]), o.vima_m, o.max_kelia
        )
    km = Kommatiasma(kommati_m=pleura, zevgi=partida, trigona=trigona)
    assert list(pyli_mod.metrise_zevgi(st, zevgi, o, km=km).items()) == list(olo.items())
    assert list(pyli_mod.metrise_zevgi(st, zevgi, o, 2, km=km).items()) == list(olo.items())


@pytest.mark.parametrize("pleura", [0.5, 1000.0], ids=["kentra_sto_orio", "ena_kommati"])
@pytest.mark.parametrize("arxi", [0.0, -7.5], ids=["thetika", "arnitika"])
def test_oria_kommation_kai_arnitikes_syntetagmenes(pleura: float, arxi: float) -> None:
    """Κέντρα ακριβώς πάνω στο όριο δύο κύβων, και στις δύο πλευρές του μηδενός."""
    st, lista = {}, []
    for i in range(6):
        tr = _tr([(arxi + i, arxi, arxi, arxi + i + 1.5, arxi + 1, arxi + 1)])
        v = tr.reshape(-1, 3)
        kouti = np.concatenate([v.min(0), v.max(0)])
        st[f"g{i}"] = pyli_mod.Stoixeio(None, v, np.arange(len(v)).reshape(-1, 3), kouti, 1.0, 1.0, "")
    zevgi = [(f"g{i}", f"g{i + 1}") for i in range(5)]
    lista = [(a, b, pyli_mod._koino_kouti(st[a], st[b])) for a, b in zevgi]
    assert all(((k[1] + k[4]) / 2 / 0.5).is_integer() for _, _, k in lista)
    km = Kommatiasma(kommati_m=pleura)
    kommatia = list(pyli_mod._kommatia(st, lista, km))
    assert sorted(i for x in kommatia for i in x) == list(range(5))
    olo = pyli_mod.metrise_zevgi(st, zevgi, pyli_mod.Oria(), km=km)
    assert list(olo) == zevgi
    assert all(k.ogkos == pytest.approx(0.5, rel=0.05) for k in olo.values())


def test_kommatiasma_xoris_zevgi_kai_lathos_times() -> None:
    assert pyli_mod.metrise_zevgi({}, [], pyli_mod.Oria(), 2) == {}
    assert list(pyli_mod._kommatia({}, [], Kommatiasma())) == []
    lathos: list[dict[str, Any]] = [{"kommati_m": 0.0}, {"kommati_m": float("nan")}, {"zevgi": 0}, {"trigona": 0}]
    for x in lathos:
        with pytest.raises(ValueError, match="θετικά"):
            Kommatiasma(**x)


@pytest.mark.parametrize("diergasies", [1, 2])
def test_sfalma_se_kommati_stamata_ton_elegxo(diergasies: int) -> None:
    """Ζεύγος που δεν μετρήθηκε δεν περνά σιωπηλά ως καθαρό."""
    st = _seira_kouton(20)
    st["g5"].v = st["g5"].v[:, :2]
    with pytest.raises((ValueError, IndexError)):
        pyli_mod.metrise_zevgi(st, _zevgi_seiras(20), pyli_mod.Oria(), diergasies, km=Kommatiasma(zevgi=2))


@pytest.mark.parametrize("vathmida", ["episimi", "procheiri"])
def test_idia_anafora_me_alla_kommatia(tmp_path: Path, vathmida: str) -> None:
    ifc = _montelo(tmp_path / "m.ifc", 0.002, epipleon=True)
    vasi = _montelo(tmp_path / "v.ifc") if vathmida == "procheiri" else None

    def anafora(diergasies: int, km: Kommatiasma | None) -> str:
        r = pyli(ifc, vathmida, vasi=vasi, diergasies=diergasies, kommatiasma=km)
        return json.dumps(r.dedomena, ensure_ascii=False)

    olo = anafora(1, None)
    assert json.loads(olo)["synolo"]
    mikra = Kommatiasma(kommati_m=0.5, zevgi=1)
    assert anafora(1, mikra) == olo
    assert anafora(2, mikra) == olo


def test_kathe_kommati_exei_geitonika_kai_orio_trigonon() -> None:
    st = _seira_kouton(20)
    lista = [(a, b, pyli_mod._koino_kouti(st[a], st[b])) for a, b in _zevgi_seiras(20)]
    kommatia = list(pyli_mod._kommatia(st, lista, Kommatiasma(trigona=60)))
    assert sorted(i for x in kommatia for i in x) == list(range(len(lista)))
    assert len(kommatia) > 1
    for x in kommatia:
        assert sum(len(st[g].t) for g in {g for i in x for g in lista[i][:2]}) <= 60


def test_oi_partides_etoimazontai_ligo_ligo() -> None:
    """Στη μνήμη μένουν το πολύ όσες παρτίδες επιτρέπονται, όσο μεγάλο κι αν είναι το κτίριο."""
    etoimes = 0
    plirothikan = 0
    megisto = 0

    def partides() -> Any:
        nonlocal etoimes, megisto
        for _ in range(12):
            etoimes += 1
            megisto = max(megisto, etoimes - plirothikan)
            yield {}, [], 0.01, 10

    with ThreadPoolExecutor(2) as ex:
        for _ in pyli_mod._me_seira(ex, partides(), 3):
            plirothikan += 1
    assert (etoimes, plirothikan) == (12, 12)
    assert megisto <= 3


@pytest.mark.parametrize("diergasies", [1, 2])
def test_etoimes_metriseis_zevgon_dinoun_idio_apotelesma(tmp_path: Path, diergasies: int) -> None:
    """ADR-0036: ζεύγος που δεν άλλαξε δεν ξαναμετριέται· αλλαγή στα τρίγωνα ή στα όρια αλλάζει το κλειδί."""
    st, zevgi, o = _seira_kouton(20), _zevgi_seiras(20), pyli_mod.Oria()
    olo = pyli_mod.metrise_zevgi(st, zevgi, o)
    db = tmp_path / "a.sqlite"

    def trexe(z: list[tuple[str, str]], oria: pyli_mod.Oria) -> tuple[dict[tuple[str, str], Any], int, int]:
        with pyli_mod.apotelesmata_zevgon(db) as apo:
            return pyli_mod.metrise_zevgi(st, z, oria, diergasies, apo, Kommatiasma(zevgi=3)), apo.m.etoima, apo.m.nea

    assert trexe(zevgi[:7], o)[1:] == (0, 7)
    r, etoima, nea = trexe(zevgi, o)
    assert list(r.items()) == list(olo.items()) and (etoima, nea) == (7, len(olo) - 7)
    r, etoima, nea = trexe(zevgi, o)
    assert list(r.items()) == list(olo.items()) and (etoima, nea) == (len(olo), 0)
    assert trexe(zevgi, replace(o, vima_m=o.vima_m * 2))[1:] == (0, len(olo))
    st["g0"].v[:, 1] *= 2
    assert trexe(zevgi, o)[1:] == (len(olo) - 1, 1)


def test_kleidia_mia_fora_ana_montelo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Η σύγκριση με τη βάση και η φόρτωση των πλεγμάτων μοιράζονται τα ίδια κλειδιά· το αποτέλεσμα δεν αλλάζει."""
    neo, vasi = _montelo(tmp_path / "n.ifc", epipleon=True), _montelo(tmp_path / "v.ifc")
    kliseis: list[int] = []
    for mod in (pyli_mod, plegma_apothiki):
        monkeypatch.setattr(mod, "kleidia", lambda f, x: kliseis.append(len(x)) or kleidia(f, x))
    xoris = pyli(neo, "procheiri", vasi=vasi, nimata=1)
    assert len(kliseis) == 2
    kliseis.clear()
    for _ in range(2):  # άδεια και γεμάτη αποθήκη
        r = pyli(neo, "procheiri", vasi=vasi, apothiki=tmp_path / "a.sqlite", nimata=1)
        assert r.dedomena["evrimata"] == xoris.dedomena["evrimata"]
    assert len(kliseis) == 4


def test_kleidia_etoima_mono_gia_idio_arxeio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """ADR-0036: ίδιο sha256 δίνει έτοιμα κλειδιά, ίδια με τα υπολογισμένα. Άλλα bytes ή άλλο περιβάλλον, όχι."""
    p, db = _montelo(tmp_path / "a.ifc"), tmp_path / "a.sqlite"
    kliseis: list[int] = []
    monkeypatch.setattr(pyli_mod, "kleidia", lambda f, x: kliseis.append(1) or kleidia(f, x))

    def trexe(apo: Path | None) -> tuple[dict[int, str | None], int]:
        kliseis.clear()
        return pyli_mod.Montelo(p, None, 1, apo).kleidia(), len(kliseis)

    olo = trexe(None)
    assert olo[1] == 1 and all(olo[0].values())
    assert trexe(db) == olo
    assert trexe(db) == (olo[0], 0)
    p.write_bytes(p.read_bytes() + b"\n")
    assert trexe(db) == olo
    monkeypatch.setattr(pyli_mod, "perivallon", lambda: "άλλη έκδοση")
    assert trexe(db) == olo
