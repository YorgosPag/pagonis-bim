"""ΕΛΕΓΧΟΣ-ΥΣΤΕΡΑ-02 (#366), ευρήματα 1–4: σκάλες και κάγκελα (συνθετικά δεδομένα)."""

from __future__ import annotations

import json
from pathlib import Path

import ezdxf
import pytest
from shapely.geometry import Point, Polygon

from pagonis_bim.cli import main
from pagonis_bim.skalia import apo_simeia, kagkelo, lyse_gamma
from pagonis_bim.skalia.kagkelo import Stylos
from pagonis_bim.skalia.kagkelo_lopa import kagkelo_lopa
from pagonis_bim.skalia.lopa_gamma import lyse_gamma_lopa
from pagonis_bim.skalia.perigramma import diavase_perigramma
from pagonis_bim.skalia.topothetisi import Patima

GAMMA = [(0.0, 0.0), (4.0, 0.0), (4.0, 0.9), (0.9, 0.9), (0.9, 3.0), (0.0, 3.0)]
GAMMA_K2_2 = [(0.0, 0.0), (4.5, 0.0), (4.5, 0.9), (0.9, 0.9), (0.9, 1.2), (0.0, 1.2)]  # λύση με k2 = 2
GAMMA_A_1 = [(0.0, 0.0), (1.4, 0.0), (1.4, 0.9), (0.9, 0.9), (0.9, 3.5), (0.0, 3.5)]  # 5 λοξά ⇒ a = 1
GAMMA_B_1 = [(0.0, 0.0), (3.5, 0.0), (3.5, 0.9), (0.9, 0.9), (0.9, 1.4), (0.0, 1.4)]  # 5 λοξά ⇒ b = 1


def _dxf(arxeio: Path, simeia: list[tuple[float, float, float]]) -> None:
    doc = ezdxf.new()
    doc.layers.add("SKALA")
    doc.modelspace().add_lwpolyline(simeia, format="xyb", close=True, dxfattribs={"layer": "SKALA"})
    doc.saveas(str(arxeio))


# 1. πατήματα εκτός περιγράμματος ⇒ σφάλμα, όχι μόνο ⚠ με κωδικό 0


def test_1_patimata_ektos_perigrammatos_einai_sfalma(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src, an, pr = tmp_path / "t.dxf", tmp_path / "a.json", tmp_path / "p.dxf"
    _dxf(src, [(0, 0, 0), (5.0, 0, 0), (5.0, 1.0, 0), (0, 1.3, 0)])  # τραπέζιο: μη ορθογώνιο
    base = ["skalia-diataxi", "--ypsos", "2.97", "--dxf", str(src), "--stroma", "SKALA"]
    assert main([*base, "--anafora", str(an), "--dxf-protasi", str(pr)]) == 1
    assert "εκτός του περιγράμματος" in capsys.readouterr().out
    assert any(p["ektos_m2"] > 0 for p in json.loads(an.read_text(encoding="utf-8"))["patimata"])
    assert not pr.exists()  # καμία πρόταση με σκαλιά έξω από το περίγραμμα
    assert main([*base, "--dexou-ektos", "--dxf-protasi", str(pr)]) == 0  # ρητή επιλογή του μηχανικού
    assert pr.exists()


# 2. περίγραμμα με τόξα (bulge) ⇒ ρητό σφάλμα, όχι σιωπηλά λάθος πολύγωνο


def test_2_perigramma_me_toxa_aporriptetai(tmp_path: Path) -> None:
    src = tmp_path / "t.dxf"
    _dxf(src, [(0, 0, 0), (4.0, 0, 0.4), (4.0, 1.0, 0), (0, 1.0, 0)])
    with pytest.raises(ValueError, match="τόξ"):
        diavase_perigramma(src, "SKALA")
    assert main(["skalia-diataxi", "--ypsos", "2.97", "--dxf", str(src), "--stroma", "SKALA"]) == 2


# 3. πλατύσκαλο: ορθοστάτες και για την έξοδο όταν k2 = 2, κανένας μέσα σε άνοιγμα


def _sta_anoigmata(st: list[Stylos], patimata: list[Patima], k1: int, platos: float = 0.05) -> list[Stylos]:
    """Ορθοστάτες του πλατύσκαλου που κάθονται μέσα στο άνοιγμα προς γειτονικό πάτημα (όχι στις άκρες του)."""
    pl = Polygon(patimata[k1 - 1].gonies)
    lathi = []
    for nb in (k1 - 2, k1):
        if not 0 <= nb < len(patimata):
            continue
        koini = pl.boundary.intersection(Polygon(patimata[nb].gonies).buffer(1e-6))
        for s in st:
            if s.patima != k1 or koini.length <= 0:
                continue
            t = koini.project(Point(s.thesi))
            if Point(s.thesi).distance(koini) < platos and platos / 2 <= t <= koini.length - platos / 2:
                lathi.append(s)
    return lathi


@pytest.mark.parametrize("simeia", [GAMMA, GAMMA_K2_2])
def test_3_platoskalo_kanenas_stulos_sto_anoigma(simeia: list[tuple[float, float]]) -> None:
    pg = apo_simeia(simeia)
    d = lyse_gamma(pg, 2.97).diataxi
    assert d is not None
    st = kagkelo(list(d.patimata), plateia={d.k1})
    assert _sta_anoigmata(st, list(d.patimata), d.k1) == []
    poly = Polygon(pg.polygono).buffer(1e-9)
    assert all(poly.contains(Point(s.thesi)) for s in st)
    assert len([s for s in st if s.patima == d.k1]) >= 2


def test_3_k2_2_exei_stulo_exodou() -> None:
    d = lyse_gamma(apo_simeia(GAMMA_K2_2), 2.97).diataxi
    assert d is not None and d.k2 == 2
    pl = [s for s in kagkelo(list(d.patimata), plateia={d.k1}) if s.patima == d.k1]
    # στύλος στον εξωτερικό τοίχο της εξόδου (x ≈ 0), όχι μόνο στον τοίχο της εισόδου (y ≈ 0)
    assert any(s.thesi[0] < 0.05 for s in pl) and any(s.thesi[1] < 0.05 for s in pl)


# 4. σκέλος με ένα μόνο πάτημα (a = 1 ή b = 1) στη σκάλα με λοξά


def test_4_skelos_me_ena_patima() -> None:
    pg = apo_simeia(GAMMA_A_1)
    d = lyse_gamma_lopa(pg, 2.97, 5).diataxi
    assert d is not None and d.a == 1
    proto = [s for s in kagkelo_lopa(d) if s.patima == 1]
    assert {s.pleura for s in proto} == {"aristera", "dexia"}
    gon = Polygon(d.patimata[0].gonies).buffer(1e-9)
    assert all(gon.contains(Point(s.thesi)) for s in proto if s.stirixi == "epano")


def test_4_teleftaio_skelos_me_ena_patima() -> None:
    """Έλεγχος του #380: το b = 1 (``fora_2``, φορά από τα λοξά προς το τελευταίο πάτημα) είχε μείνει χωρίς τεστ."""
    pg = apo_simeia(GAMMA_B_1)
    d = lyse_gamma_lopa(pg, 2.97, 5).diataxi
    assert d is not None
    teleftaio = d.patimata[-1]
    assert [p.arithmos for p in d.patimata if p.arithmos > d.a + d.n_lopa] == [teleftaio.arithmos]
    st = [s for s in kagkelo_lopa(d) if s.patima == teleftaio.arithmos]
    assert {s.pleura for s in st} == {"aristera", "dexia"}
    gon = Polygon(teleftaio.gonies).buffer(1e-9)
    assert all(gon.contains(Point(s.thesi)) for s in st if s.stirixi == "epano")


def test_4_ena_patima_me_rhti_fora() -> None:
    p = Patima(1, ((0, 0), (0.28, 0), (0.28, 0.9), (0, 0.9)), 0.0)
    st = kagkelo([p], fora=(1.0, 0.0))
    assert sorted(round(s.thesi[1], 3) for s in st) == [0.025, 0.875]
    with pytest.raises(ValueError, match="ένα μόνο πάτημα"):
        kagkelo([p])


_ME_O = """
import sys
from pagonis_bim.skalia import apo_simeia, kanonismos, lyse_gamma, lysi, lopa_gamma, platoskalo
from pagonis_bim.skalia.lopa_gamma import lyse_gamma_lopa
from pagonis_bim.skalia.lysi import lyse

def psevdis(skalia, kanones=None):
    return [kanonismos.Evrima(0, "ypsos", "ψεύτικη παράβαση")]

for m in (kanonismos, lysi, lopa_gamma, platoskalo):
    m.elegxos = psevdis
G = apo_simeia([(0.0, 0.0), (4.0, 0.0), (4.0, 0.9), (0.9, 0.9), (0.9, 3.0), (0.0, 3.0)])
G12 = apo_simeia([(0.0, 0.0), (4.0, 0.0), (4.0, 1.2), (1.2, 1.2), (1.2, 3.0), (0.0, 3.0)])
siopi = []
for onoma, f in (
    ("lyse", lambda: lyse(ypsos_orofou=2.97, mikos=5.0, platos=1.0)),
    ("lyse_gamma", lambda: lyse_gamma(G, 2.97)),
    ("lyse_gamma_lopa", lambda: lyse_gamma_lopa(G12, 2.97, 4)),
):
    try:
        f()
        siopi.append(onoma)
    except RuntimeError:
        pass
print(",".join(siopi))
sys.exit(1 if siopi else 0)
"""


def test_asynepeia_lysis_kai_me_python_O() -> None:
    """#366 εύρημα 9: ο έλεγχος «η λύση τηρεί τους κανόνες» δεν είναι `assert` (εξαφανίζεται με `python -O`)."""
    import subprocess
    import sys

    r = subprocess.run([sys.executable, "-O", "-c", _ME_O], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, f"σιωπηλά με -O: {r.stdout.strip()} {r.stderr[-500:]}"


def test_stoxos_2y_p_einai_parametros() -> None:
    """#366 ΠΑΡ-01: ο στόχος του 2Υ+Π (πρώην `_IDEAL_SYNOLO = 0.63` σε τρία αρχεία) είναι παράμετρος των κανόνων."""
    from pagonis_bim.skalia import apo_simeia, lyse_gamma, lyse_gamma_lopa
    from pagonis_bim.skalia.kanonismos import KANONES, Kanones
    from pagonis_bim.skalia.lysi import lyse

    assert KANONES.stoxos_synolo == pytest.approx(0.63)  # μέσο του 0,60–0,66
    with pytest.raises(ValueError, match="ideal_synolo"):
        Kanones(ideal_synolo=0.70)
    xamilo = Kanones(ideal_synolo=0.605)

    def synolo(s: object) -> float:
        return 2 * s.ypsos + s.patima  # type: ignore[attr-defined]

    d0 = lyse(ypsos_orofou=2.97, mikos=6.0, platos=1.0).diataxi
    d1 = lyse(ypsos_orofou=2.97, mikos=6.0, platos=1.0, kanones=xamilo).diataxi
    assert d0 is not None and d1 is not None
    assert synolo(d1.skalia[0]) < synolo(d0.skalia[0])
    g = apo_simeia([(0.0, 0.0), (4.0, 0.0), (4.0, 0.9), (0.9, 0.9), (0.9, 3.0), (0.0, 3.0)])
    g0, g1 = lyse_gamma(g, 2.97).diataxi, lyse_gamma(g, 2.97, xamilo).diataxi
    assert g0 is not None and g1 is not None
    assert synolo(g1.skalia[0]) < synolo(g0.skalia[0])
    g12 = apo_simeia([(0.0, 0.0), (4.0, 0.0), (4.0, 1.2), (1.2, 1.2), (1.2, 3.0), (0.0, 3.0)])
    l0, l1 = lyse_gamma_lopa(g12, 2.97, 4).diataxi, lyse_gamma_lopa(g12, 2.97, 4, xamilo).diataxi
    assert l0 is not None and l1 is not None
    assert synolo(l1.skalia[0]) < synolo(l0.skalia[0])


def test_tmimata_toxou_einai_parametros() -> None:
    """#366 ΠΑΡ-01: τα τμήματα του τόξου των λοξών πατημάτων (πρώην `_TMIMATA_TOXOU = 12`) είναι παράμετρος."""
    from pagonis_bim.skalia import apo_simeia, lyse_gamma_lopa

    g12 = apo_simeia([(0.0, 0.0), (4.0, 0.0), (4.0, 1.2), (1.2, 1.2), (1.2, 3.0), (0.0, 3.0)])
    d12 = lyse_gamma_lopa(g12, 2.97, 4).diataxi
    d4 = lyse_gamma_lopa(g12, 2.97, 4, tmimata_toxou=4).diataxi
    assert d12 is not None and d4 is not None
    lopo = d12.a + 1  # αριθμός του πρώτου λοξού πατήματος
    gon = {p.arithmos: len(p.gonies) for p in d12.patimata}
    gon4 = {p.arithmos: len(p.gonies) for p in d4.patimata}
    assert gon4[lopo] < gon[lopo]
    with pytest.raises(ValueError, match="tmimata_toxou"):
        lyse_gamma_lopa(g12, 2.97, 4, tmimata_toxou=0)


@pytest.mark.parametrize("schima", ["gamma", "gamma-lopa"])
def test_platos_stylou_apo_tin_entoli(tmp_path: Path, schima: str) -> None:
    """#366 ΠΑΡ-01: το πλάτος ορθοστάτη (ήταν 0.05 inline στην εντολή) περνά με --platos-stylou σε θέσεις και DXF."""
    doc = ezdxf.new()
    doc.layers.add("SKALA")
    pts = [(0.0, 0.0), (4.0, 0.0), (4.0, 1.2), (1.2, 1.2), (1.2, 3.0), (0.0, 3.0)]
    doc.modelspace().add_lwpolyline(pts, close=True, dxfattribs={"layer": "SKALA"})
    src = tmp_path / "g.dxf"
    doc.saveas(str(src))
    base = ["skalia-diataxi", "--ypsos", "2.97", "--dxf", str(src), "--stroma", "SKALA", "--schima", schima]
    if schima == "gamma-lopa":
        base += ["--lopa", "4"]
    aktines = {}
    for pl in (None, 0.08):
        out, an = tmp_path / f"p{pl}.dxf", tmp_path / f"a{pl}.json"
        extra = [] if pl is None else ["--platos-stylou", str(pl)]
        assert main([*base, *extra, "--kagkelo", "dexia", "--dxf-protasi", str(out), "--anafora", str(an)]) == 0
        kykloi = [e for e in ezdxf.readfile(str(out)).modelspace() if e.dxftype() == "CIRCLE"]
        aktines[pl] = {round(k.dxf.radius, 6) for k in kykloi}
        assert json.loads(an.read_text(encoding="utf-8"))["platos_stylou"] == (0.05 if pl is None else pl)
    assert aktines == {None: {0.025}, 0.08: {0.04}}


def test_ypsos_keimenou_apo_tin_entoli(tmp_path: Path) -> None:
    """#366 ΠΑΡ-01: το ύψος της αρίθμησης πατημάτων στο DXF (ήταν 0.08 στο topothetisi.py) περνά με --ypsos-keimenou."""
    doc = ezdxf.new()
    doc.layers.add("SKALA")
    doc.modelspace().add_lwpolyline([(0, 0), (500, 0), (500, 100), (0, 100)], close=True, dxfattribs={"layer": "SKALA"})
    src = tmp_path / "e.dxf"
    doc.saveas(str(src))
    base = ["skalia-diataxi", "--ypsos", "2.97", "--dxf", str(src), "--stroma", "SKALA", "--monada", "cm"]
    ypsi = {}
    for y in (None, 0.12):
        out = tmp_path / f"p{y}.dxf"
        extra = [] if y is None else ["--ypsos-keimenou", str(y)]
        assert main([*base, *extra, "--dxf-protasi", str(out)]) == 0
        ypsi[y] = {round(t.dxf.height, 6) for t in ezdxf.readfile(str(out)).modelspace() if t.dxftype() == "TEXT"}
    assert ypsi == {None: {8.0}, 0.12: {12.0}}  # σε cm
