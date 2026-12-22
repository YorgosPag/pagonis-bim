"""ΜΟΥΦ-01 διελεύσεις ανά κομμάτι: οπές στη γεωμετρία, φέρων, σχάρες, φορά (συνθετικό IFC, μόνο ανάγνωση)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell.api.system
import ifcopenshell.util.system
import numpy as np

from pagonis_bim.cli import main
from pagonis_bim.moufes import dielefseis
from test_moufes_elegxos import KATAKORYFOS, OPI, Kouti, Mont, _pleyra, _thyres

# σωλήνας 12 × 6 εκ. μέσα σε οπή 14 × 8 εκ. (όπως οι υδρορροές του KOLEVO)
SOLINAS_12x6: Kouti = (-0.06, -0.03, -1.0, 0.06, 0.03, 1.0)
OPI_14x8: Kouti = (-0.07, -0.04, -0.2, 0.07, 0.04, 0.0)


def _kodikoi(a: Any) -> dict[str, int]:
    return dict(a.dedomena["synolo"]["ana_kodiko"])


def _plaka_geometrias(m: Mont, opi: Kouti, onoma: str = "Plaka") -> Any:
    """Πλάκα 4 × 4 μ. από 4 κουτιά γύρω από την οπή, ΧΩΡΙΣ IfcOpeningElement (η οπή μόνο στη γεωμετρία)."""
    x0, y0, z0, x1, y1, z1 = opi
    koutia = [
        (-2, -2, z0, x0, 2, z1), (x1, -2, z0, 2, 2, z1),
        (x0, -2, z0, x1, y0, z1), (x0, y1, z0, x1, 2, z1),
    ]  # fmt: skip
    return m.stoixeio("IfcSlab", onoma, koutia, predefined_type="FLOOR")


def _elegxos(m: Mont, p: Path, **kw: Any) -> dielefseis.Apotelesma:
    return dielefseis.elegxos(m.grapse(p), **kw)


def test_omades_korifon_koutia_kai_synistoses() -> None:
    m = Mont()
    s = m.stoixeio(
        "IfcPipeSegment",
        "S",
        [(0, 0, 0, 0.1, 0.1, 2), (0, 0, 0, 1, 0.1, 0.1)],
        predefined_type="RIGIDSEGMENT",
    )
    rep = s.Representation.Representations[0].Items[0]
    v = np.asarray(rep.Coordinates.CoordList, dtype=np.float64)
    tri = np.asarray(rep.CoordIndex, dtype=np.int64) - 1
    assert len(dielefseis.omades_korifon(v, tri)) == 2
    # ένα κουτί = μία ομάδα· τρίγωνα που δεν είναι πολλαπλάσιο του 12 → συνεκτικές συνιστώσες
    assert len(dielefseis.omades_korifon(v[:8], tri[:12])) == 1
    assert len(dielefseis.omades_korifon(v, tri[:-1])) == 1  # τα κουτιά ακουμπούν: μία συνιστώσα
    xoria = v.copy()
    xoria[8:, 0] += 5.0
    assert len(dielefseis.omades_korifon(xoria, tri[:-1])) == 2
    k = dielefseis.kommati_apo(s, 0, v[:8])
    assert k is not None and k.katakoryfo
    assert sorted([round(2 * k.hw, 3), round(2 * k.hn, 3)]) == [0.1, 0.1]
    assert k.a[2] > k.b[2]  # το a είναι το άνω άκρο


def test_solinas_12x6_se_opi_14x8_mono_geometria(tmp_path: Path) -> None:
    """Δεν βγαίνει σύγκρουση (το moufes-elegxos θα έβλεπε 12 × 12)· βγαίνει οπή μόνο στη γεωμετρία + χωρίς μούφα."""
    m = Mont()
    _plaka_geometrias(m, OPI_14x8)
    m.stoixeio("IfcPipeSegment", "Y1", [SOLINAS_12x6], predefined_type="RIGIDSEGMENT")
    a = _elegxos(m, tmp_path)
    k = _kodikoi(a)
    assert "ΜΟΥΦ-Ε01" not in k
    assert k["ΜΟΥΦ-Ε08"] == 1 and k["ΜΟΥΦ-Ε05"] == 1
    (d,) = a.dedomena["dielefseis"]
    assert d["eidos"] == "OPI_GEOMETRIA" and d["perithorio_m"] == 0.015 and d["orofos"] == "02"
    assert a.dedomena["synolo"]["ana_eidos"]["OPI_GEOMETRIA"] == 1


def test_sygkrousi_me_plaka_xoris_opi(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcSlab", "Plaka", [(-2, -2, -0.2, 2, 2, 0)], predefined_type="FLOOR")
    m.stoixeio("IfcPipeSegment", "Y1", [SOLINAS_12x6], predefined_type="RIGIDSEGMENT")
    a = _elegxos(m, tmp_path)
    assert _kodikoi(a)["ΜΟΥΦ-Ε01"] == 1
    assert a.dedomena["dielefseis"][0]["eidos"] == "XORIS_OPI"
    assert a.dedomena["synolo"]["apotelesma"] == "OXI"


def test_opi_ifc_kai_orfani_opi(tmp_path: Path) -> None:
    m = Mont()
    m.plaka_me_opi(OPI)
    m.plaka_me_opi((0.9, 0.9, -3.2, 1.1, 1.1, -3.0), onoma="Allh")  # πλάκα πιο κάτω, χωρίς σωλήνα
    m.stoixeio("IfcPipeSegment", "Y1", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    a = _elegxos(m, tmp_path)
    k = _kodikoi(a)
    eidi = {d["foreas_onoma"]: d["eidos"] for d in a.dedomena["dielefseis"]}
    assert eidi["Plaka"] == "OPI_IFC"
    assert "ΜΟΥΦ-Ε08" not in k and "ΜΟΥΦ-Ε01" not in k
    assert k["ΜΟΥΦ-Ε04"] == 1  # η οπή στην «Allh» δεν έχει σωλήνα
    orf = [x for x in a.dedomena["euremata"] if x["kodikos"] == "ΜΟΥΦ-Ε04"]
    assert orf[0]["aitia"] == "XORIS-SOLINA"


def test_moufa_kleinei_to_e05(tmp_path: Path) -> None:
    m = Mont()
    _plaka_geometrias(m, OPI_14x8)
    m.stoixeio("IfcPipeSegment", "Y1", [SOLINAS_12x6], predefined_type="RIGIDSEGMENT")
    mouf = m.stoixeio("IfcPipeFitting", "Mouf", [(-0.07, -0.04, -0.2, 0.07, 0.04, 0.0)], predefined_type="USERDEFINED")
    mouf.ObjectType = "SLEEVE"
    a = _elegxos(m, tmp_path)
    assert "ΜΟΥΦ-Ε05" not in _kodikoi(a)
    assert a.dedomena["dielefseis"][0]["moufa"] is not None


def test_ferousa_kolona_kai_akmi(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcColumn", "Kolona", [(-0.2, -0.2, -1.5, 0.2, 0.2, 1.5)])
    m.stoixeio("IfcPipeSegment", "Mesa", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    a = _elegxos(m, tmp_path)
    assert _kodikoi(a)["ΜΟΥΦ-Ε02"] == 1
    assert a.dedomena["dielefseis"][0]["eidos"] == "FEROUSA"

    m2 = Mont()
    _plaka_geometrias(m2, OPI_14x8)
    m2.stoixeio("IfcBeam", "Dokos", [(0.09, -1.0, -0.5, 0.4, 1.0, -0.2)])
    m2.stoixeio("IfcPipeSegment", "Y1", [SOLINAS_12x6], predefined_type="RIGIDSEGMENT")
    (tmp_path / "b").mkdir()
    a2 = _elegxos(m2, tmp_path / "b")
    k2 = _kodikoi(a2)
    assert "ΜΟΥΦ-Ε02" not in k2
    assert k2["ΜΟΥΦ-Ε03"] == 1
    (d,) = a2.dedomena["dielefseis"]
    assert d["apostasi_akmis_m"] == 0.03 and d["kontinoteri_ferousa"] is not None


def test_kampyli_mesa_sto_idio_stoixeio_kai_klisi(tmp_path: Path) -> None:
    """Υδρορροή «Σ1»: κατακόρυφο + οριζόντιο (μηδενική κλίση) + κατακόρυφο, σε ένα IfcPipeSegment."""
    m = Mont()
    koutia: list[Any] = [
        (-0.06, -0.03, 0.0, 0.06, 0.03, 3.0),
        (-0.06, -0.03, -0.12, 0.9, 0.03, 0.0),
        (0.78, -0.03, -2.0, 0.9, 0.03, -0.12),
    ]
    m.stoixeio("IfcPipeSegment", "S1", koutia, predefined_type="RIGIDSEGMENT")
    a = _elegxos(m, tmp_path)
    k = _kodikoi(a)
    assert a.dedomena["synolo"]["kommatia"] == 3
    assert k["ΜΟΥΦ-Ε07"] == 2
    assert all(x["aitia"] == "IDIO-STOIXEIO" for x in a.dedomena["euremata"] if x["kodikos"] == "ΜΟΥΦ-Ε07")
    assert k["ΜΟΥΦ-Ε-ΜΗΔΕΝ"] == 1
    assert [x["fora"] for x in a.dedomena["kommatia"] if not x["katakoryfo"]] == ["XORIS_KLISI"]
    assert k["ΜΟΥΦ-Ε06"] == 1  # χωρίς θύρες


def test_fora_pros_ydrorroi_kai_antirroi(tmp_path: Path) -> None:
    for onoma, z_konta, z_makria, antirroi in (("kalo", 0.5, 0.52, False), ("anapoda", 0.52, 0.5, True)):
        m = Mont()
        m.stoixeio("IfcPipeSegment", "Kath", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
        m.stoixeio("IfcPipeSegment", "Oriz", [_pleyra(0.05, 1.0, z_konta, z_makria)], predefined_type="RIGIDSEGMENT")
        (tmp_path / onoma).mkdir()
        a = _elegxos(m, tmp_path / onoma)
        oriz = next(x for x in a.dedomena["kommatia"] if not x["katakoryfo"])
        assert oriz["fora"] == ("ANTITHETI" if antirroi else "PROS_YDRORROI")
        assert ("ΜΟΥΦ-Ε-ΑΝΤΙΡΡΟΗ" in _kodikoi(a)) is antirroi
        assert oriz["klisi_pct"] > 2.0


def test_sxara_asyndeti_kai_syndedemeni(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcPipeSegment", "Kath", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    m.stoixeio(
        "IfcWasteTerminal",
        "Sifoni",
        [
            (0.95, -0.05, 0.0, 1.05, 0.05, 0.006),
            (1.06, -0.05, 0.0, 1.16, 0.05, 0.006),  # 2η λωρίδα της ίδιας σχάρας (1 εκ. κενό)
            (2.95, -0.05, 0.0, 3.05, 0.05, 0.006),
        ],
        predefined_type="ROOFDRAIN",
    )
    a = _elegxos(m, tmp_path)
    assert _kodikoi(a)["ΜΟΥΦ-Ε09"] == 2
    s0 = a.dedomena["sxares"][0]
    assert s0["apostasi_katopsi_m"] == 1.055 and s0["kontinoteri_ydrorroi_onoma"] == "Kath#0"
    assert not s0["syndedemeni"]

    m2 = Mont()
    sx = m2.stoixeio("IfcWasteTerminal", "Sifoni", [(0.95, -0.05, 0.0, 1.05, 0.05, 0.006)], predefined_type="ROOFDRAIN")
    s = m2.stoixeio("IfcPipeSegment", "Kath", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    _thyres(m2, sx, (1, 0, 0), (1, 0, 0))
    _thyres(m2, s, (0, 0, 1), (0, 0, -1))
    p_sx = next(p for p in ifcopenshell.util.system.get_ports(sx) if p.FlowDirection == "SOURCE")
    p_s = next(p for p in ifcopenshell.util.system.get_ports(s) if p.FlowDirection == "SINK")
    ifcopenshell.api.system.connect_port(m2.f, port1=p_sx, port2=p_s)
    (tmp_path / "b").mkdir()
    a2 = _elegxos(m2, tmp_path / "b")
    assert "ΜΟΥΦ-Ε09" not in _kodikoi(a2)
    assert a2.dedomena["synolo"]["sxares_syndedemenes"] == 1


def test_ntetermenistiko_png_kai_md(tmp_path: Path) -> None:
    m = Mont()
    m.f.by_type("IfcBuildingStorey")[0].Elevation = -0.5
    _plaka_geometrias(m, OPI_14x8)
    m.stoixeio("IfcPipeSegment", "Y1", [SOLINAS_12x6], predefined_type="RIGIDSEGMENT")
    q = m.grapse(tmp_path)
    a, b = dielefseis.elegxos(q), dielefseis.elegxos(q)
    assert a.json_bytes == b.json_bytes and a.eikones == b.eikones
    assert list(a.eikones) == ["mouf_orofos_02.png"]
    assert a.eikones["mouf_orofos_02.png"].startswith(b"\x89PNG")
    md = dielefseis.md_bytes(a).decode("utf-8")
    assert "Φάση 2" in md and "ΜΟΥΦ-Ε08" in md and "IfcDistributionSystem" in md
    dielefseis.epikyrosi(json.loads(a.json_bytes))
    grammena = dielefseis.grapse(a, tmp_path / "ex")
    assert {g.name for g in grammena} == {
        "moufes_dielefseis.json",
        "moufes_dielefseis.md",
        "mouf_orofos_02.png",
        "moufes_dielefseis.json.sha256",
    }
    sha = (tmp_path / "ex" / "moufes_dielefseis.json.sha256").read_text(encoding="utf-8").split()[0]
    assert sha == hashlib.sha256(a.json_bytes).hexdigest()
    assert a.dedomena["pigi_ifc"]["sha256"] == hashlib.sha256(q.read_bytes()).hexdigest()


def test_entoli(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcSlab", "Plaka", [(-2, -2, -0.2, 2, 2, 0)], predefined_type="FLOOR")
    m.stoixeio("IfcPipeSegment", "Y1", [SOLINAS_12x6], predefined_type="RIGIDSEGMENT")
    q = m.grapse(tmp_path)
    prin = hashlib.sha256(q.read_bytes()).hexdigest()
    assert main(["moufes-dielefseis", str(q), str(tmp_path / "ex"), "--anatheorisi", "P09"]) == 1
    assert hashlib.sha256(q.read_bytes()).hexdigest() == prin  # η είσοδος δεν αλλάζει
    assert (tmp_path / "ex" / "mouf_orofos_02.png").is_file()
    assert main(["moufes-dielefseis", str(q), str(tmp_path / "ex")]) == 2  # υπάρχει ήδη
    assert main(["moufes-dielefseis", str(q), str(tmp_path / "ex"), "--force", "--xoris-eikones"]) == 1
    assert main(["moufes-dielefseis", str(q), str(tmp_path / "public" / "x")]) == 2
    assert main(["moufes-dielefseis", str(tmp_path / "lathos.ifc"), str(tmp_path / "ex2")]) == 2
