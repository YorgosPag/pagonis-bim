"""Καφασωτό και χαμηλό τοιχάκι στους ημιυπαίθριους (ADR-0018). Μόνο φανταστικά σχήματα και συνθετικό IFC."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import ifcopenshell.api.pset
import pytest
from ezdxf.filemanagement import new as neo_dxf
from shapely.affinity import rotate
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from pagonis_bim.symfiliosi import nok, nok_grafeiou, petasma, sygkrisi

_spec = importlib.util.spec_from_file_location("_c4d", Path(__file__).with_name("test_nok_eisodoi_xoris_c4d.py"))
assert _spec is not None and _spec.loader is not None
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

A, B = box(0, 0, 3.5, 2), box(3.75, 0, 7.5, 2)
KOLONA = box(3.5, 1.5, 3.75, 2)


def test_anagnorisi_apo_idiotita_typo_layer_oxi_onoma(tmp_path: Path) -> None:
    m = _mod.Montelo()
    d = (2000.0, 40.0, 1200.0)
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ", 1, (0, 0, -200), (6000, 6000, 200))
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_0", 0, (0, 0, -200), (6000, 6000, 200))
    pset = m.stoixeio("IfcRailing", "Χ1", 1, (0, 0, 1300), d, layer="ΤΟΙΧΟΠΟΙΙΕΣ")
    ifcopenshell.api.pset.edit_pset(
        m.f, pset=ifcopenshell.api.pset.add_pset(m.f, product=pset, name="Pagonis_Kafasoto"), properties={"Paxos": 40.0}
    )
    typos = m.stoixeio("IfcRailing", "Χ2", 1, (0, 500, 1300), d, layer="ΤΟΙΧΟΠΟΙΙΕΣ")
    typos.ObjectType = "ΚΑΦΑΣΩΤΟ"
    m.stoixeio("IfcRailing", "Χ3", 1, (0, 1000, 1300), d, layer="ΚΑΦΑΣΩΤΑ")
    m.stoixeio("IfcWall", "ΚΑΦΑΣΩΤΟ_ΜΟΝΟ_ΟΝΟΜΑ", 1, (0, 1500, 0), (2000.0, 100.0, 2500.0))
    c4d = m.stoixeio("IfcRailing", "Χ4", 1, (0, 2000, 1300), d)
    c4d.ObjectType = "ΚΑΦΑΣΩΤΟ"
    ifcopenshell.api.pset.edit_pset(
        m.f,
        pset=ifcopenshell.api.pset.add_pset(m.f, product=c4d, name="PGH_C4D"),
        properties={"Διαδρομή_C4D": "ΟΡΟΦΟΣ_1/ΤΟΙΧΟΠΟΙΙΕΣ/Χ4", "Layer_C4D": "ΤΟΙΧΟΠΟΙΙΕΣ", "Τύπος_C4D": 5100},
    )
    mod = petasma.me_petasmata(nok_grafeiou._vendor_nok())
    _, E = mod.load(m.grapse(tmp_path / "m.ifc"))
    ly = {e["path"].split("/")[-1]: e["ly"] for e in E}
    assert [ly[x] for x in ("Χ1", "Χ2", "Χ3", "Χ4")] == [petasma.LAYER] * 4
    assert ly["ΚΑΦΑΣΩΤΟ_ΜΟΝΟ_ΟΝΟΜΑ"] == "ΤΟΙΧΟΠΟΙΙΕΣ"


def test_enosi() -> None:
    r = petasma.enosi_imiypaithrion([A, B], KOLONA, 0.26)
    assert len(r) == 1 and r[0][1] and r[0][0].area == pytest.approx(14.5 + 0.375, abs=0.02)
    assert len(petasma.enosi_imiypaithrion([A, B], box(3.5, 0, 3.75, 2), 0.26)) == 2  # ψηλός τοίχος
    assert len(petasma.enosi_imiypaithrion([A, box(4.5, 0, 7, 2)], Polygon(), 0.26)) == 2  # μακριά
    assert len(petasma.enosi_imiypaithrion([A, box(3.75, 2.2, 7, 4)], Polygon(), 0.26)) == 2  # μόνο γωνία
    tris = petasma.enosi_imiypaithrion([A, B, box(7.75, 0, 9, 2)], Polygon(), 0.26)
    assert len(tris) == 1 and tris[0][1]


@pytest.mark.parametrize(
    "psila",
    [
        box(3.735, 0, 3.75, 2),  # 1,5 εκ. κολλητά στον έναν χώρο
        box(3.74, 0, 3.75, 2),
        box(3.5, 0, 3.51, 2),
        box(3.73, 0, 3.74, 2),  # σχεδόν κολλητά
        box(3.62, 0, 3.63, 2),  # στη μέση
        box(3.74, 0.3, 3.75, 2),  # αφήνει ελεύθερα μόνο 0,30 μ.
    ],
)
def test_lepto_psilo_xorisma_xorizei(psila: Any) -> None:
    r = petasma.enosi_imiypaithrion([A, B], psila, 0.26)
    assert len(r) == 2 and not any(enomenos for _, enomenos in r)
    assert sum(q.area for q, _ in r) == pytest.approx(14.5)  # κανένας χώρος δεν χάνεται


def test_elaxisti_epafi_einai_parametros() -> None:
    def plithos(xamilo: float, **p: float) -> int:
        return len(petasma.enosi_imiypaithrion([A, B], box(3.5, xamilo, 3.75, 2), 0.26, **p))

    assert (plithos(0.40), plithos(0.60)) == (2, 1)
    assert plithos(0.40, elax_epafi=0.30) == 1 and plithos(0.60, elax_epafi=0.70) == 2


def test_akri_einai_parametros() -> None:
    """Ψηλοί ορθοστάτες κάθε 7 εκ. με άνοιγμα 5 εκ.: με την προεπιλογή χωρίζουν, με μικρότερη άκρη όχι."""
    orthostates = unary_union([box(3.5, 0.07 * k, 3.75, 0.07 * k + 0.02) for k in range(29)])
    assert len(petasma.enosi_imiypaithrion([A, B], orthostates, 0.26)) == 2
    assert len(petasma.enosi_imiypaithrion([A, B], orthostates, 0.26, akri=0.01)) == 1


def test_mikos_petasmatos() -> None:
    g = LineString([(0, 0), (5, 0)])
    assert petasma.mikos_petasmatos(g, box(1, 0.1, 3, 0.14)) == pytest.approx(2.0)
    assert petasma.mikos_petasmatos(g, box(1, 0.05, 1.04, 2)) == 0.0  # κάθετο στη γραμμή
    assert petasma.mikos_petasmatos(g, Polygon()) == 0.0
    makria = box(1, 0.2, 3, 0.24)
    assert petasma.mikos_petasmatos(g, makria) == pytest.approx(2.0)
    assert petasma.mikos_petasmatos(g, makria, zoni=0.10) == 0.0


def _katopsi_txt(p: Path, xorisma: float, kafasoto: bool) -> Path:
    """Κατοικία 7,75 × 5 και μπροστά της δύο ημιυπαίθριοι βάθους 2 με τοιχάκι `xorisma` (εκ. από την πλάκα) ανάμεσα.

    Αριστερά και δεξιά τοίχοι ως πάνω, η νότια γραμμή ανοιχτή."""
    stoixeia: list[tuple[str, float, float, str, Any]] = [
        ("ΔΑΠΕΔΑ", 0, 10, "ΔΑΠΕΔΑ/ΔΑΠΕΔΟ", box(0, 2.25, 7.5, 7)),
        ("ΔΑΠΕΔΑ", 0, 9, "ΔΑΠΕΔΑ/ΕΠΙΣΤΡΩΣΗ", box(0, 0, 7.5, 2)),
        ("ΦΕΡΩΝ", -18, 0, "ΠΛΑΚΕΣ/ΠΛΑΚΑ", box(-0.25, 0, 7.75, 7.25)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, 270, "ΤΟΙΧΟΠΟΙΙΕΣ/Τ1", box(-0.25, 2, 7.75, 2.25)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, 270, "ΤΟΙΧΟΠΟΙΙΕΣ/Τ2", box(-0.25, 7, 7.75, 7.25)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, 270, "ΤΟΙΧΟΠΟΙΙΕΣ/Τ3", box(-0.25, 0, 0, 7.25)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, 270, "ΤΟΙΧΟΠΟΙΙΕΣ/Τ4", box(7.5, 0, 7.75, 7.25)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, xorisma, "ΤΟΙΧΟΠΟΙΙΕΣ/ΤΟΙΧΑΚΙ", box(3.5, 0, 3.75, 2)),
    ]
    if kafasoto:
        stoixeia.append((petasma.LAYER, xorisma, 260, "ΠΕΤΑΣΜΑ/Χ", box(3.6, 0, 3.64, 2)))
    L = ["F 1 0.0"]
    for k, (ly, y0, y1, pth, q) in enumerate(stoixeia):
        L.append(f"O {k} 1 {ly} {y0} {y1} ΟΡΟΦΟΣ_1/{pth}")
        L.append(f"P {k} " + " ".join(f"{100 * x},{100 * y}" for x, y in list(q.exterior.coords)[:-1]))
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    return p


def _imiypaithrioi(t: Path, xorisma: float, kafasoto: bool = True, **params: Any) -> tuple[list[Any], Any]:
    d = neo_dxf("R2018")
    s = [(-0.25, 0), (7.75, 0), (7.75, 7.25), (-0.25, 7.25)]
    d.modelspace().add_lwpolyline(s, close=True, dxfattribs={"layer": "A-WALL"})
    d.saveas(t / "k.dxf")
    olo = box(-0.25, 0, 7.75, 7.25)
    with nok_grafeiou.parametroi(params):
        mp = nok_grafeiou.model_plan(_katopsi_txt(t / "k.txt", xorisma, kafasoto))
        mc = {1: {"facade": olo, "cover": olo, "floor": olo}}
        F = nok_grafeiou.analyse({1: nok_grafeiou.load_dwg(t / "k.dxf")}, {"Α": "model"}, mp, mc)
    return F[1]["AHX"], unary_union(F[1]["G"])


def test_xamilo_xorisma_me_kafasoto_enas_imiypaithrios(tmp_path: Path) -> None:
    ahx, G = _imiypaithrioi(tmp_path, 129)  # 1,19 πάνω από το τελικό δάπεδο
    assert len(ahx) == 1 and ahx[0]["eniaios"]
    assert ahx[0]["q"].area == pytest.approx(15.0, abs=0.1)
    assert ahx[0]["ratio"] == pytest.approx(7.5 / 19.0, abs=0.01)  # όλη η νότια πλευρά, και μπροστά στο τοιχάκι
    assert G.intersection(ahx[0]["q"]).area < 0.05  # το τοιχάκι δεν μένει και στα κλειστά


def test_psilo_xorisma_dyo_imiypaithrioi(tmp_path: Path) -> None:
    ahx, _ = _imiypaithrioi(tmp_path, 140)
    assert len(ahx) == 2 and not any(a["eniaios"] for a in ahx)
    ahx, _ = _imiypaithrioi(tmp_path, 140, YPSOS_XORISMATOS_M=1.30)  # παράμετρος, όχι σταθερά
    assert len(ahx) == 1


def test_akri_epafi_zoni_apo_tis_parametrous_toy_ergou(tmp_path: Path) -> None:
    """Οι τιμές του έργου φτάνουν ως τον υπολογισμό. Το τοιχάκι έχει μήκος 2,00 και πάχος 0,25."""
    assert len(_imiypaithrioi(tmp_path, 129, ELAX_EPAFI_M=2.5)[0]) == 2
    assert len(_imiypaithrioi(tmp_path, 129, AKRI_XORISMATOS_M=1.5)[0]) == 2  # λωρίδα πιο φαρδιά από το τοιχάκι
    assert _imiypaithrioi(tmp_path, 129)[0][0]["kafasoto"] == 0.0  # κάθετο στην ανοιχτή γραμμή
    # ζώνη πιο στενή από το πάχος του καφασωτού (4 εκ.): μετρά το πάχος του
    assert _imiypaithrioi(tmp_path, 129, ZONI_KAFASOTOU_M=0.02)[0][0]["kafasoto"] == pytest.approx(0.04, abs=0.005)


def test_ypsos_stithaiou_krinei_ti_pleyra(tmp_path: Path) -> None:
    def kleisto(ypsos: float, **p: Any) -> bool:
        with nok_grafeiou.parametroi(p):
            mp = nok_grafeiou.model_plan(_katopsi_txt(tmp_path / "s.txt", ypsos, True))
        return bool(mp[1]["SW"].intersection(box(3.5, 0, 3.75, 1.9)).area > 0.3)

    assert not kleisto(120)  # 1,10 από το τελικό δάπεδο: ανοιχτό, παρότι έχει καφασωτό από πάνω
    assert kleisto(129)
    assert not kleisto(129, YPSOS_STITHAIOU_M=1.20)


def test_anafora_leei_ermineia_mixanikou() -> None:
    s = sygkrisi._imiyp_keimeno(nok.Imiypaithrios(A, 10.0, 4.0, 1.5, True))
    assert "καφασωτό 1,50" in s.replace(".", ",") and "ενιαίος" in s and "ερμηνεία μηχανικού" in s
    assert "ερμηνεία" not in sygkrisi._imiyp_keimeno(nok.Imiypaithrios(A, 10.0, 4.0))


def test_xamilo_anamesa_se_kleista_menei_anoixto() -> None:
    """Τοιχάκι ανάμεσα σε κολόνα και τοίχο: ανοιχτό. Ποδιά με εσωτερικό δάπεδο από μέσα: κλειστή."""
    toixaki, psila = box(1, 0, 2, 0.25), unary_union([box(0, 0, 1, 0.25), box(2, 0, 3, 0.25)])
    assert petasma.xamila_anoixta(toixaki, psila, box(2, 0.25, 3, 2), 0.05).area == pytest.approx(0.25, abs=0.02)
    assert petasma.xamila_anoixta(toixaki, psila, box(0, 0.25, 3, 2), 0.05).is_empty


def test_koufoma_kleinei_mono_to_mikos_toy() -> None:
    """Λεπτό κούφωμα πάνω στο μισό τοιχάκι: κλειστό εκείνο το μισό σε όλο το πάχος, ανοιχτό το άλλο. Και λοξά."""
    toixaki, koufoma = box(0, 0, 4, 0.25), box(0, 0.09, 2, 0.16)
    for gonia in (0, 30):
        t, k = (rotate(x, gonia, origin=(0, 0)) for x in (toixaki, koufoma))
        a = petasma.xamila_anoixta(t, k, Polygon(), 0.05)
        assert a.area == pytest.approx(2.0 * 0.25, abs=0.03) and a.intersection(k).area < 1e-3


def _spiti(p: Path, eidos: str, apostasi: float) -> Path:
    """Σπίτι 8 × 6, τοίχος 0,25, νότιο παράθυρο 2 μ. με ποδιά 0,90 και δοκάρι στα 2,30 από πάνω."""
    t = 0.25
    a = t + apostasi
    stoixeia: list[tuple[str, float, float, str, Any]] = [
        ("ΔΑΠΕΔΑ", 0, 10, "ΔΑΠΕΔΑ/ΔΑΠΕΔΟ", box(a, a, 8 - a, 6 - a)),
        ("ΦΕΡΩΝ", -18, 0, "ΠΛΑΚΕΣ/ΠΛΑΚΑ", box(0, 0, 8, 6)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, 280, "ΤΟΙΧΟΠΟΙΙΕΣ/Ν1", box(0, 0, 3, t)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, 280, "ΤΟΙΧΟΠΟΙΙΕΣ/Ν2", box(5, 0, 8, t)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, 280, "ΤΟΙΧΟΠΟΙΙΕΣ/Β", box(0, 6 - t, 8, 6)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, 280, "ΤΟΙΧΟΠΟΙΙΕΣ/Δ", box(0, 0, t, 6)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, 280, "ΤΟΙΧΟΠΟΙΙΕΣ/Α", box(8 - t, 0, 8, 6)),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", 0, 90, "ΤΟΙΧΟΠΟΙΙΕΣ/ΠΟΔΙΑ", box(3, 0, 5, t)),
        ("ΦΕΡΩΝ", 230, 280, "ΔΟΚΑΡΙΑ/ΔΟΚΑΡΙ", box(3, 0, 5, t)),
    ]
    if eidos == "κούφωμα":
        stoixeia.append(("ΚΟΥΦΩΜΑΤΑ", 90, 230, "ΚΟΥΦΩΜΑΤΑ/Κ", box(3, 0.09, 5, 0.16)))
    if eidos == "πρέκι":
        stoixeia.append(("ΤΟΙΧΟΠΟΙΙΕΣ", 210, 230, "ΣΕΝΑΖ_ΠΡΕΚΙΑ/Π", box(3, 0, 5, t)))
    L = ["F 1 0.0"]
    for k, (ly, y0, y1, pth, q) in enumerate(stoixeia):
        L.append(f"O {k} 1 {ly} {y0} {y1} ΟΡΟΦΟΣ_1/{pth}")
        L.append(f"P {k} " + " ".join(f"{100 * x},{100 * y}" for x, y in list(q.exterior.coords)[:-1]))
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    return p


@pytest.mark.parametrize(
    ("eidos", "apostasi"),
    [("κούφωμα", 0.0), ("κούφωμα", 0.03), ("χωρίς κούφωμα", 0.02), ("χωρίς κούφωμα", 0.03), ("πρέκι", 0.0)],
)
def test_podia_kato_apo_dokari_menei_kleisti(tmp_path: Path, eidos: str, apostasi: float) -> None:
    with nok_grafeiou.parametroi({}):
        mp = nok_grafeiou.model_plan(_spiti(tmp_path / "s.txt", eidos, apostasi))
    assert unary_union(mp[1]["G"]).area == pytest.approx(48.0, abs=0.005)


def test_epafi_dapedoy_einai_parametros(tmp_path: Path) -> None:
    with nok_grafeiou.parametroi({"EPAFI_DAPEDOU_M": 0.01}):
        mp = nok_grafeiou.model_plan(_spiti(tmp_path / "s.txt", "χωρίς κούφωμα", 0.03))
    assert unary_union(mp[1]["G"]).area < 47.5
