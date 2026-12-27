"""ΔΩΜ-02 `domatia`: γραμμές διαχωρισμού, προτάσεις ονομάτων, διπλές ετικέτες, και ότι όσα μετρούν τους χώρους
των ακινήτων αγνοούν τα δωμάτια (μόνο συνθετικά IFC / DXF στο tmp_path)."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import numpy as np
import pytest
from ezdxf.filemanagement import new as neo_dxf
from shapely.geometry import LineString, box

from pagonis_bim.domatia import ARXEIO_ANAFORAS, ARXEIO_CSV, ARXEIO_MD, KATALIXI_YPOPSIFIOU, ektelese
from pagonis_bim.domatia import perioxes as pe
from pagonis_bim.domatia.diaxorismos import GrammiDiaxorismou, diaxorise, xorise_dipla
from pagonis_bim.domatia.exodoi import STILES, diakekommeni, eikona, pinakas_csv, pinakas_md
from pagonis_bim.domatia.grafi import apotyposma_nok, grapse
from pagonis_bim.domatia.grammatoseira import grapse as grapse_keimeno
from pagonis_bim.domatia.grammatoseira import kanoniko, platos_keimenou
from pagonis_bim.domatia.grammes_dxf import diavase_grammes
from pagonis_bim.domatia.onomata import (
    PIGI_ENIAIO,
    PIGI_ENIAIO_APOFASI,
    PIGI_ETIKETA,
    PIGI_PROTASI,
    PIGI_XORISTIKE,
    onomase,
    pigi,
    protasi,
    syndese,
)
from pagonis_bim.symfiliosi.eikona import Kamvas
from pagonis_bim.symfiliosi.geometria import enosi
from pagonis_bim.xoroi_domation import (
    einai_domatio,
    einai_grammi_diaxorismou,
    einai_zoni_domation,
    xoris_domatia,
    xoroi_akiniton,
)
from test_domatia import ESOT_KATO, OROFOI, _montelo, _xoros
from test_symfiliosi import Mont, _perimetros

ANOIXTO = (5.0, 3.0), (5.0, 7.8)  # η γραμμή του DWG που κλείνει την ανοιχτή κουζίνα


def _toixoi_anoixtoi() -> list[Any]:
    """Κουτί 10 × 8 με εσωτερικό τοίχο μόνο ως y = 3: πάνω από εκεί ανοιχτό (4,8 μ.), καμία γέφυρα."""
    return [box(*t) for t in [*_perimetros(0, 0, 10, 8), ESOT_KATO]]


# ------------------------------------------------------------------ γραμμές διαχωρισμού


def test_anoixto_xoris_grammes_ena_domatio() -> None:
    t = _toixoi_anoixtoi()
    dx = diaxorise("01", enosi(t), toixoi=t, tmimata=[])
    assert len(dx.perigrammata.domatia) == 1 and dx.grammes == []


def test_grammi_diaxorismou_kleinei_to_anoixto() -> None:
    t = _toixoi_anoixtoi()
    skoupidia = [((20.0, 20.0), (21.0, 21.0)), ((2.0, 2.0), (2.5, 2.0))]  # έξω από το κτίριο / κρεμασμένο
    dx = diaxorise("01", enosi(t), toixoi=t, tmimata=[ANOIXTO, *skoupidia], ktirio=box(0, 0, 10, 8))
    assert len(dx.perigrammata.domatia) == 2
    assert len(dx.grammes) == 1
    g = dx.grammes[0]
    assert g.eidos == "άνοιγμα" and len(g.domatia) == 2
    assert 4.5 < g.geom.length < 4.9  # μόνο το ανοιχτό κομμάτι, όχι μέσα στους τοίχους
    assert all(abs(d.emvado - 4.75 * 7.6) < 1.0 for d in dx.perigrammata.domatia)


def test_xorise_dipla_me_grammi_kai_eniaio_xoris() -> None:
    t = [box(*q) for q in _perimetros(0, 0, 10, 8)]
    s = enosi(t)
    et = [("ΣΑΛΟΝΙ", 2.0, 4.0), ("ΚΟΥΖΙΝΑ", 8.0, 4.0)]
    dx = diaxorise("01", s, toixoi=t, tmimata=[])
    pe.antistoixise(dx.perigrammata, et)
    assert [len(d.etiketes) for d in dx.perigrammata.domatia] == [2]
    # χωρίς γραμμή που χωρίζει (μόνο μια μικρή στη γωνία): ίδιο αποτέλεσμα
    assert xorise_dipla(dx, toixoi=t, tmimata=[((0.2, 1.0), (1.0, 1.0))], etiketes=et) is dx
    assert xorise_dipla(dx, toixoi=t, tmimata=[], etiketes=et) is dx
    # δύο γραμμές πάγκου που χωρίζουν: κρατιέται η πιο κοντή
    nea = xorise_dipla(dx, toixoi=t, tmimata=[((6.0, 0.0), (6.0, 8.0)), ((6.0, 9.0), (6.0, -1.0))], etiketes=et)
    assert nea is not dx and len(nea.perigrammata.domatia) == 2
    assert [g.eidos for g in nea.grammes] == ["διπλό"]
    pe.antistoixise(nea.perigrammata, et)
    assert sorted(d.onoma for d in nea.perigrammata.domatia) == ["ΚΟΥΖΙΝΑ", "ΣΑΛΟΝΙ"]


def test_diavase_grammes(tmp_path: Path) -> None:
    d = neo_dxf("R2018")
    msp = d.modelspace()
    msp.add_line((0, 0), (1, 0), dxfattribs={"layer": "A-WALL"})
    msp.add_lwpolyline([(0, 0), (0, 2), (2, 2)], close=True, dxfattribs={"layer": "a-eqpm"})
    msp.add_line((0, 0), (5, 5), dxfattribs={"layer": "A-ANNO"})
    msp.add_line((3, 3), (3, 3), dxfattribs={"layer": "A-WALL"})  # μηδενικό μήκος
    p = tmp_path / "t.dxf"
    d.saveas(p)
    tm = diavase_grammes(p, ("A-WALL", "A-EQPM"), toixon=("A-WALL",)).tmimata
    assert [s for s, _ in tm].count("A-WALL") == 1
    assert sorted(len([1 for s, _ in tm if s == k]) for k in ("A-WALL", "a-eqpm")) == [1, 3]


# ------------------------------------------------------------------ πηγή και πρόταση ονόματος


def _d(orofos: str, g: Any, etiketes: list[str] | None = None, akinito: str | None = "Α1") -> pe.Domatio:
    return pe.Domatio(orofos, g, etiketes or [], akinito)


def test_pigi_onomatos() -> None:
    assert pigi(_d("01", box(0, 0, 1, 1)), {}) == PIGI_PROTASI
    assert pigi(_d("01", box(0, 0, 1, 1), ["Α", "Β"]), {}) == PIGI_ENIAIO
    assert pigi(_d("01", box(0, 0, 1, 1), ["Α"]), {}) == PIGI_ETIKETA
    assert pigi(_d("01", box(0, 0, 1, 1), ["Α"]), {"01": [box(0, 0, 2, 1)]}) == PIGI_XORISTIKE
    # ίδιο κείμενο ετικέτας αλλού στον όροφο: δεν μετρά ως «χωρίστηκε»
    assert pigi(_d("01", box(5, 5, 6, 6), ["Α"]), {"01": [box(0, 0, 2, 1)]}) == PIGI_ETIKETA
    assert pigi(_d("02", box(0, 0, 1, 1), ["Α"]), {"01": [box(0, 0, 2, 1)]}) == PIGI_ETIKETA


def test_protaseis() -> None:
    freatio = [_d(o, box(20, 20, 21, 21)) for o in ("01", "02", "03")]
    diadromos = _d("01", box(0, 0, 1.2, 6))
    mikro = _d("01", box(30, 30, 31, 31))
    loutro = _d("01", box(10, 0, 13, 3), ["ΛΟΥΤΡΟ"])
    wc = _d("01", box(13.2, 0, 15.2, 2))
    apothiki = _d("01", box(40, 0, 42, 2))
    xol = _d("01", box(50, 0, 54, 4))
    geitones = [_d("01", box(*b), ["Χ"]) for b in [(44, 0, 49.8, 4), (54.2, 0, 60, 4), (50, 4.2, 54, 9)]]
    koino = _d("01", box(70, 0, 74, 4), akinito=None)
    allo = _d("01", box(80, 0, 84, 4))
    ola = [*freatio, diadromos, mikro, loutro, wc, apothiki, xol, *geitones, koino, allo]
    assert protasi(freatio[0], ola)[0] == "Φρεάτιο" and "2 άλλους" in protasi(freatio[0], ola)[1]
    assert protasi(diadromos, ola)[0] == "Διάδρομος"
    assert protasi(mikro, ola) == ("Φρεάτιο", "1.00 m² (μικρό)")
    assert protasi(wc, ola) == ("WC", "4.00 m², δίπλα σε ΛΟΥΤΡΟ")
    assert protasi(apothiki, ola)[0] == "Αποθήκη"
    assert protasi(xol, ola)[0] == "Χωλ"
    assert protasi(koino, ola)[0] == "Κοινόχρηστος χώρος"
    assert protasi(allo, ola)[0] == "Βοηθητικός χώρος"
    onomase(ola, {})
    assert wc.pigi == PIGI_PROTASI and wc.onoma == "WC" and wc.aitiologia
    assert loutro.pigi == PIGI_ETIKETA and loutro.onoma == "ΛΟΥΤΡΟ"
    dipla = [_d("01", box(0, 0, 1, 1), ["Α", "Β"]), _d("01", box(0, 0, 1, 1), ["Γ"])]
    onomase(dipla, {"01": [box(0, 0, 2, 2)]})
    assert [d.pigi for d in dipla] == [PIGI_ENIAIO, PIGI_XORISTIKE] and all(d.aitiologia for d in dipla)


def test_apofasi_kouzina_saloni_eniaio() -> None:
    """ΔΩΜ-03: ΚΟΥΖΙΝΑ / ΣΑΛΟΝΙ χωρίς γραμμή = ένα δωμάτιο «ΚΟΥΖΙΝΑ – ΣΑΛΟΝΙ», εγκεκριμένο· τα άλλα διπλά μένουν."""
    ks = _d("01", box(0, 0, 6, 5), ["ΣΑΛΟΝΙ", "Κουζίνα "])
    ld = _d("05", box(0, 0, 3, 3), ["ΛΟΥΤΡΟ", "ΔΩΜΑΤΙΟ"])
    tria = _d("01", box(10, 0, 16, 5), ["ΚΟΥΖΙΝΑ", "ΣΑΛΟΝΙ", "ΔΩΜΑΤΙΟ"])
    onomase([ks, ld, tria], {})
    assert ks.pigi == PIGI_ENIAIO_APOFASI and ks.onoma == "ΚΟΥΖΙΝΑ – ΣΑΛΟΝΙ"
    assert ks.egkrisi == "ΝΑΙ (22/12, ενιαίο)" and "22/12/2026" in ks.aitiologia
    for d in (ld, tria):
        assert d.pigi == PIGI_ENIAIO and d.egkrisi == "" and d.onoma == " / ".join(d.etiketes)
    rows = list(csv.reader(io.StringIO(pinakas_csv([ks, ld]))))
    assert [r[-1] for r in rows[1:]] == ["ΝΑΙ (22/12, ενιαίο)", ""]
    assert rows[1][STILES.index("όνομα")] == "ΚΟΥΖΙΝΑ – ΣΑΛΟΝΙ"


# ------------------------------------------------------------------ γραμματοσειρά και εικόνα


def test_grammatoseira() -> None:
    assert kanoniko("Σαλόνι 12,5 m²") == "ΣΑΛΟΝΙ 12,5 M²"
    assert kanoniko("Κουζίνα – σαλόνι") == "ΚΟΥΖΙΝΑ - ΣΑΛΟΝΙ"
    assert platos_keimenou("ΑΒ", 1) > platos_keimenou("Α", 1) > 0
    k = Kamvas((0, 0, 10, 10), megisto=200)
    prin = k.img.copy()
    grapse_keimeno(k, 5, 5, "ΚΟΥΖΙΝΑ WC 3,5 ~", (0, 0, 0), klimaka=1)
    assert (k.img != prin).any()
    assert (k.img == 0).all(axis=2).any()  # μαύρα εικονοστοιχεία από τα γράμματα


def test_diakekommeni_grammi() -> None:
    k = Kamvas((0, 0, 10, 10), megisto=200)
    diakekommeni(k, LineString([(0, 5), (10, 5)]), (200, 0, 200))
    seira = k.img[:, :, 1] == 0
    y = int(np.argmax(seira.sum(axis=1)))
    tmimata = np.diff(seira[y].astype(int))
    assert (tmimata == 1).sum() >= 10  # πολλές παύλες, όχι μία συνεχής γραμμή
    prin = k.img.copy()
    diakekommeni(k, LineString(), (200, 0, 200))
    assert (k.img == prin).all()


def test_exodoi_dom02() -> None:
    a = _d("01", box(0.2, 0.2, 4.9, 7.8), ["ΣΑΛΟΝΙ"])
    b = _d("01", box(5.1, 0.2, 9.8, 7.8))
    a.arithmos, b.arithmos = "Α1-01", "Α1-02"
    onomase([a, b], {"01": [box(0, 0, 5, 8)]})
    rows = list(csv.reader(io.StringIO(pinakas_csv([a, b]))))
    assert rows[0][-1] == "Έγκριση" and tuple(rows[0]) == STILES
    i = STILES.index("πηγή")
    assert [r[i] for r in rows[1:]] == [PIGI_XORISTIKE, PIGI_PROTASI]
    assert all(r[-1] == "" for r in rows[1:])
    md = pinakas_md(
        [a, b], {"ifc": "m.ifc", "sha256_ifc": "0" * 64, "nok": {"prin": "a", "meta": "a", "idio": True}, "orofoi": []}
    )
    assert "ΤΕΛΙΚΟΣ ΠΙΝΑΚΑΣ ΓΙΑ ΕΓΚΡΙΣΗ" in md and "Ακόμη δεν κλείνουν" in md and "Έγκριση" in md
    png = eikona(enosi([box(0, 0, 10, 0.2)]), [], [a, b], [], grammes=[LineString([(5, 0), (5, 8)])])
    assert png[:4] == b"\x89PNG"


# ------------------------------------------------------------------ IFC: γραμμές, όρια χώρων, φίλτρα


def _grammes_senariou(dom: list[pe.Domatio]) -> list[GrammiDiaxorismou]:
    return [
        GrammiDiaxorismou("01", LineString([(5.0, 3.0), (5.0, 7.8)]), dom, "άνοιγμα"),
        GrammiDiaxorismou("01", LineString([(0.2, 0.2), (0.2, 1.0)]), dom[:1], "άνοιγμα"),
    ]


def _dom_senariou() -> list[pe.Domatio]:
    a = pe.Domatio("01", box(0.2, 0.2, 5.0, 7.8), ["ΣΑΛΟΝΙ"], "Α1", "Α1-01", 3.0, 5.8, "πλάκα")
    b = pe.Domatio("01", box(5.0, 0.2, 9.8, 7.8), [], "Α1", "Α1-02", 3.0, 5.8, "πλάκα")
    onomase([a, b], {})
    return [a, b]


def test_grapse_grammes_kai_oria_xoron(tmp_path: Path) -> None:
    f = _montelo().f
    prin = apotyposma_nok(f)
    dom = _dom_senariou()
    grapse(f, dom, sha_pigis="abc", pigi="δοκιμή", klimaka=1.0, grammes=_grammes_senariou(dom))
    assert apotyposma_nok(f) == prin
    ve = [v for v in f.by_type("IfcVirtualElement") if einai_grammi_diaxorismou(v)]
    assert len(ve) == 2
    assert all(getattr(v, "PredefinedType", "BOUNDARY") == "BOUNDARY" for v in ve)
    assert all(v.Representation.Representations[0].RepresentationIdentifier == "Axis" for v in ve)
    rsb = list(f.by_type("IfcRelSpaceBoundary"))
    assert len(rsb) == 3 and {r.PhysicalOrVirtualBoundary for r in rsb} == {"VIRTUAL"}
    assert {r.RelatedBuildingElement for r in rsb} <= set(ve)
    sp = next(s for s in f.by_type("IfcSpace") if einai_domatio(s) and s.Name == "Α1-02")
    ps = ifcopenshell.util.element.get_psets(sp)["PGH_Δωμάτιο"]
    assert ps["Πηγή_ονόματος"] == PIGI_PROTASI and ps["Πρόταση_ονόματος"] == sp.LongName
    # εμβαδά / κατόψεις: μόνο τα ακίνητα
    assert sorted(s.Name for s in xoroi_akiniton(f)) == ["Α1", "Η1"]
    # αντίγραφο χωρίς δωμάτια, για τον μετατροπέα της σελίδας 3D
    src = tmp_path / "me.ifc"
    f.write(str(src))
    sha = src.read_bytes()
    dst = tmp_path / "xoris" / "xoris.ifc"
    ap = xoris_domatia(src, dst)
    assert src.read_bytes() == sha
    assert ap["domatia"] == 2 and ap["zones"] == 1 and ap["grammes_diaxorismou"] == 2 and ap["sxeseis"] >= 3
    g = ifcopenshell.open(str(dst))
    assert not any(einai_domatio(s) for s in g.by_type("IfcSpace"))
    assert not any(einai_zoni_domation(z) for z in g.by_type("IfcZone"))
    assert not g.by_type("IfcVirtualElement") and not g.by_type("IfcRelSpaceBoundary")
    assert apotyposma_nok(g) == prin
    with pytest.raises(ValueError, match="αρχικό"):
        xoris_domatia(src, src)


# ------------------------------------------------------------------ όλη η ροή με γραμμή στο DWG


def test_ektelese_me_grammi_diaxorismou(tmp_path: Path) -> None:
    m = Mont(OROFOI)
    for i, (x0, y0, x1, y1) in enumerate([*_perimetros(0, 0, 10, 8), ESOT_KATO]):
        m.stoixeio("IfcWall", f"T01-{i}", "01", [(x0, y0, 3.0, x1, y1, 5.8)])
    m.stoixeio("IfcSlab", "S-orofi", "02", [(0, 0, 5.8, 10, 8, 6.0)])
    _xoros(m, "Α1", "01", (0, 0, 3.0, 10, 8, 5.8))
    (tmp_path / "ifc").mkdir()
    ifc = m.grapse(tmp_path / "ifc" / "m.ifc")
    d = neo_dxf("R2018")
    msp = d.modelspace()
    msp.add_text("ΣΑΛΟΝΙ", dxfattribs={"layer": "A-AREA-IDEN", "insert": (2, 4)})
    msp.add_text("ΚΟΥΖΙΝΑ", dxfattribs={"layer": "A-AREA-IDEN", "insert": (7, 4)})
    msp.add_line(*ANOIXTO, dxfattribs={"layer": "A-WALL"})
    (tmp_path / "dxf").mkdir()
    d.saveas(tmp_path / "dxf" / "A-FP01_m.dxf")
    out = tmp_path / "out"
    ap = ektelese(ifc, tmp_path / "dxf", out, nimata=1)
    assert sorted(x.onoma for x in ap.domatia) == ["ΚΟΥΖΙΝΑ", "ΣΑΛΟΝΙ"]
    an = json.loads((out / ARXEIO_ANAFORAS).read_text(encoding="utf-8"))
    assert an["nok"]["idio"] is True and an["grammes_diaxorismou"] == 1
    assert an["orofoi"][0]["grammes_diaxorismou"] == 1 and an["orofoi"][0]["mikos_grammon_m"] > 4
    assert (out / ARXEIO_CSV).is_file() and (out / ARXEIO_MD).is_file() and (out / "domatia_orofos_01.png").is_file()
    g = ifcopenshell.open(str(out / f"m{KATALIXI_YPOPSIFIOU}"))
    assert len([v for v in g.by_type("IfcVirtualElement") if einai_grammi_diaxorismou(v)]) == 1
    assert len(g.by_type("IfcRelSpaceBoundary")) == 2


def test_mikros_xoros_me_portes_einai_xol_oxi_freatio() -> None:
    """ΠΡΟΣΒ-01: διάδρομος 1.00 × 2.00 σε τρεις ορόφους με τρεις πόρτες → «Χωλ»· φρεάτιο χωρίς πόρτα μένει «Φρεάτιο»."""
    ola: list[pe.Domatio] = []
    xol: list[pe.Domatio] = []
    freatia: list[pe.Domatio] = []
    for o in ("01", "02", "03"):
        h = _d(o, box(0, 0, 1, 2))
        a = _d(o, box(-4.2, 0, -0.2, 4), ["ΥΠΝΟΔΩΜΑΤΙΟ"])
        b = _d(o, box(1.2, 0, 5.2, 4), ["ΛΟΥΤΡΟ"])
        c = _d(o, box(-1, 2.2, 2, 6), ["ΣΑΛΟΝΙ"])
        f = _d(o, box(20, 20, 21, 21))
        # τρεις πόρτες στους τοίχους του χωλ: προς Α (αριστερά), Β (δεξιά), Γ (πάνω)
        portes = [box(-0.2, 0.5, 0.0, 1.3), box(1.0, 0.5, 1.2, 1.3), box(0.1, 2.0, 0.9, 2.2)]
        orofou = [h, a, b, c, f]
        syndese(orofou, portes)
        ola += orofou
        xol.append(h)
        freatia.append(f)
    for h in xol:
        assert (h.portes, h.syndeseis) == (3, 3)
        onoma, aitia = protasi(h, ola)
        assert onoma == "Χωλ" and "πόρτες προς 3" in aitia
    for f in freatia:
        assert f.portes == 0
        assert protasi(f, ola)[0] == "Φρεάτιο"


def test_mia_porta_den_kanei_xol_alla_oute_freatio() -> None:
    """Μικρός χώρος με μία πόρτα (π.χ. ντουλάπα / αποθήκη): όχι «Χωλ», όχι «Φρεάτιο»."""
    x = _d("01", box(0, 0, 1, 1.5))
    s = _d("01", box(1.2, 0, 5, 4), ["ΣΑΛΟΝΙ"])
    syndese([x, s], [box(1.0, 0.3, 1.2, 1.1)])
    assert (x.portes, x.syndeseis) == (1, 1)
    assert protasi(x, [x, s])[0] not in ("Χωλ", "Φρεάτιο")


def test_adr_0008_epivoli() -> None:
    """Τα τεστ που ονομάζει η «Επιβολή» του ADR-0008 υπάρχουν στον φάκελο των τεστ."""
    import re

    riza = Path(__file__).resolve().parents[1]
    adr = (riza / "docs" / "adr" / "0008-portes-prosvasi-xol.md").read_text(encoding="utf-8")
    epivoli = adr.split("## Επιβολή", 1)[1].split("## ", 1)[0]
    onomata = set(re.findall(r"`(test_\w+)`", epivoli))
    assert onomata
    ola = "".join(p.read_text(encoding="utf-8") for p in (riza / "tests").glob("test_*.py"))
    assert {n for n in onomata if f"def {n}(" not in ola} == set()
