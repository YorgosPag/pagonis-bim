"""ΜΕΛ-ΟΛΑ `meleti-akiniton`: κάτοψη μελέτης ανά ακίνητο από το IFC (μόνο συνθετικό IFC στο tmp_path)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.material
import ifcopenshell.api.pset
import pytest
from shapely.geometry import Polygon

from pagonis_bim.cli import main
from pagonis_bim.meleti.paragogi import (
    ARXEIO_ANAFORAS,
    PINAKES_EPIPLOSIS,
    Plaisio,
    _grammi_axona,
    _onoma_orofou,
    _typos,
    anikei_sto_akinito,
    diavase,
    ektelese,
    meleti_akinitou,
    orthogonia_kommatiou,
    parametroi,
    piges_parametron,
    synenosi_orthogonion,
)
from test_domatia import _xoros
from test_symfiliosi import Mont

OROFOI = [("01", 3.0), ("02", 6.0), ("03", 9.0)]
Z = 6.0
AK = "A-DI-2.01"
GEITONAS = "A-DI-2.02"
# κλειδιά που διαβάζει η σελίδα meleti.html (ίδια με τη χειροποίητη μελέτη)
KLEIDIA_SELIDAS = {
    "ekdosh", "arithmos", "hmeromhnia", "parallagh", "summary", "res", "hier", "fields", "walls", "etics",
    "beams", "balc", "parapets", "oikodomikh_x", "mat", "rooms", "epipla", "zwnes", "diadromh", "anoigmata",
    "portes_syskeywn", "fylla_ntoulapas", "ragues", "symvola", "krisimes", "lintels", "koufwmata", "apofash",
    "walls3d", "themata", "metopes", "metopes_elegxos",
}  # fmt: skip
ALLAGES = {"plaisio": {"x0": 0.0, "y0": 0.0, "ana_metro": 100.0}}


def _pset(m: Mont, e: Any, onoma: str, idiotites: dict[str, Any]) -> None:
    p = ifcopenshell.api.pset.add_pset(m.f, product=e, name=onoma)
    ifcopenshell.api.pset.edit_pset(m.f, pset=p, properties=idiotites)


def _qto(m: Mont, e: Any, idiotites: dict[str, Any]) -> None:
    q = ifcopenshell.api.pset.add_qto(m.f, product=e, name="Qto_SpaceBaseQuantities")
    ifcopenshell.api.pset.edit_qto(m.f, qto=q, properties=idiotites)


def _yliko(m: Mont, e: Any, onoma: str) -> None:
    y = ifcopenshell.api.material.add_material(m.f, name=onoma)
    ifcopenshell.api.material.assign_material(m.f, products=[e], type="IfcMaterial", material=y)


def _akinito(m: Mont, kod: str, k: tuple[float, float, float, float]) -> None:
    x0, y0, x1, y1 = k
    e = _xoros(m, kod, "02", (x0, y0, Z, x1, y1, Z + 2.85))
    e.LongName = f"Διαμέρισμα {kod}"
    _pset(m, e, "PGH_Χώρος_ακινήτου", {"Κωδικός_ακινήτου": kod})
    _qto(m, e, {"Height": 2.85})


def _domatio(m: Mont, onoma: str, kat: str, kod: str | None, k: tuple[float, float, float, float]) -> None:
    x0, y0, x1, y1 = k
    e = _xoros(m, onoma, "02", (x0, y0, Z, x1, y1, Z + 2.85), "ΔΩΜΑΤΙΟ")
    e.LongName = onoma
    _pset(m, e, "Pset_SpaceCommon", {"Category": kat})
    if kod:
        _pset(m, e, "PGH_Δωμάτιο", {"Κωδικός_ακινήτου": kod})
    _qto(m, e, {"NetFloorArea": round((x1 - x0) * (y1 - y0), 2), "Height": 2.85})


def _montelo(kagkelo: bool = True) -> Mont:
    """Όροφος 02 (z 6): ακίνητο 8 × 6 μ. με τρία δωμάτια, γείτονας ανατολικά, κοινόχρηστος βόρεια, εξώστης νότια."""
    m = Mont(OROFOI)
    _akinito(m, AK, (0, 0, 8, 6))
    _akinito(m, GEITONAS, (8.25, 0, 14, 6))
    _domatio(m, "ΣΑΛΟΝΙ – ΚΟΥΖΙΝΑ", "ΚΟΥΖΙΝΑ", AK, (0, 0, 5, 6))
    _domatio(m, "ΥΠΝΟΔΩΜΑΤΙΟ", "ΥΠΝΟΔΩΜΑΤΙΟ", AK, (5.1, 0, 8, 4))
    _domatio(m, "ΛΟΥΤΡΟ", "ΛΟΥΤΡΟ/WC", AK, (5.1, 4.1, 8, 6))
    _domatio(m, "Κοινόχρηστος", "ΛΟΙΠΑ", None, (0, 6.25, 8, 9))
    toixoi = {
        "ΕΞΩΤ_ΝΟΤΙΟΣ": (0, -0.25, 8, 0),
        "ΕΞΩΤ_ΔΥΤΙΚΟΣ": (-0.25, 0, 0, 6),
        "ΜΕΣΟΤΟΙΧΟΣ": (8, 0, 8.25, 6),
        "ΤΟΙΧΟΣ_ΚΛΙΜΑΚΑΣ": (0, 6, 8, 6.25),
        "ΕΣΩΤ_10": (5, 0, 5.1, 6),
    }
    for onoma, (x0, y0, x1, y1) in toixoi.items():
        m.stoixeio("IfcWall", onoma, "02", [(x0, y0, Z, x1, y1, Z + 3)])
    m.stoixeio("IfcColumn", "ΚΟΛΩΝΑ_1", "02", [(-0.3, -0.3, Z, 0, 0, Z + 3)])
    m.stoixeio("IfcDoor", "ΜΠΑΛΚΟΝΟΠΟΡΤΑ_1", "02", [(2, -0.2, Z, 3, -0.05, Z + 2.4)])
    # εξώπορτα του γείτονα: μέσα στο περιθώριο του ακινήτου, αλλά ανήκει στον γείτονα
    m.stoixeio("IfcDoor", "ΕΞΩΠΟΡΤΑ_ΓΕΙΤΟΝΑ", "02", [(8.27, 4.5, Z, 9.2, 4.6, Z + 2.1)])
    m.stoixeio("IfcBeam", "ΔΟΚΑΡΙ_1", "02", [(0, 2.9, Z + 2.5, 8, 3.1, Z + 3)])
    m.stoixeio("IfcBeam", "ΠΡΕΚΙ_1", "02", [(1.9, -0.25, Z + 2.4, 3.1, 0, Z + 2.6)])
    m.stoixeio("IfcBeam", "ΣΕΝΑΖ_1", "02", [(0, 5.9, Z + 2.5, 8, 6.1, Z + 3)])
    # δοκός σε σχήμα Γ (ένα στοιχείο, ένα κομμάτι) και δοκός δύο μακρινών κομματιών: όχι το κουτί τους
    m.stoixeio("IfcBeam", "ΕΣΩΤ_ΔΟΚΑΡΙΑ_Γ", "02", [(1, 1, Z + 2.5, 4, 1.2, Z + 3), (1, 1.2, Z + 2.5, 1.2, 2.5, Z + 3)])
    m.stoixeio(
        "IfcBeam", "ΕΣΩΤ_ΔΟΚΑΡΙΑ_ΔΥΟ", "02", [(6, 1, Z + 2.5, 7.5, 1.2, Z + 3), (6, 4.5, Z + 2.5, 7.5, 4.7, Z + 3)]
    )
    # δοκός του γείτονα: μπαίνει μόνο 0,05 μ. στο περιθώριο ⇒ θραύσμα, δεν σχεδιάζεται
    m.stoixeio("IfcBeam", "ΔΟΚΑΡΙ_ΓΕΙΤΟΝΑ", "02", [(8.25, 2, Z + 2.5, 12, 2.2, Z + 3)])
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_01", "02", [(0, -1.5, Z - 0.2, 4, -0.25, Z)])
    if kagkelo:
        m.stoixeio("IfcRailing", "ΤΖΑΜΙ_2_01", "02", [(0, -1.5, Z, 4, -1.45, Z + 1)])
    etics = m.stoixeio("IfcCovering", "ETICS_ΝΟΤΙΟ", "02", [(0, -0.35, Z, 8, -0.25, Z + 3)])
    _yliko(m, etics, "ΜΟΝ_ETICS_EPS_ΣΟΒΑΣ")
    kolona = m.f.by_type("IfcColumn")[0]
    _yliko(m, kolona, "ΦΕΡ_ΣΚΥΡΟΔΕΜΑ")
    return m


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _montelo().grapse(tmp_path_factory.mktemp("ifc") / "synthetiko.ifc")


@pytest.fixture(scope="module")
def dedomena(ifc: Path) -> dict[str, Any]:
    par = parametroi(ALLAGES)
    m = diavase(ifcopenshell.open(str(ifc)), par, nimata=1)
    return meleti_akinitou(m, AK, par, hmeromhnia="01/01/2026").dedomena


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------ παράμετροι


def test_parametroi_exoun_pigi_kai_allazoun() -> None:
    piges = piges_parametron()
    assert piges and all(v for v in piges.values())
    par = parametroi({"ypsos_toixon_3d_cm": {"timi": 300, "pigi": "δοκιμή"}, "perithorio_akinitou_m": 0.5})
    assert par["ypsos_toixon_3d_cm"] == 300
    assert par["perithorio_akinitou_m"] == 0.5
    assert parametroi({"_sxolio": "αγνοείται"})["perithorio_akinitou_m"] == parametroi()["perithorio_akinitou_m"]
    with pytest.raises(ValueError, match="άγνωστη παράμετρος"):
        parametroi({"den_yparxei": 1})


def test_voithitika() -> None:
    assert _typos("A-DI-2.01", parametroi()) == "Διαμέρισμα"
    assert _typos("A-ME-5.01", parametroi()) == "Μεζονέτα"
    assert _typos("X", parametroi()) == "Ακίνητο"
    assert _onoma_orofou("02", 6.0).startswith("2ος")
    assert _onoma_orofou("00", 0.0).startswith("Ισόγειο")
    assert _onoma_orofou("Δώμα", 18.0).startswith("Δώμα")
    pl = Plaisio({"x0": 1.0, "y0": 2.0, "ana_metro": 100.0})
    assert pl.simeio(2.0, 3.0) == [100.0, 100.0]
    from shapely.geometry import box

    (x0, y0), (x1, y1) = _grammi_axona(box(0, 0, 1, 0.2))
    assert (round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)) == (0.0, 0.1, 1.0, 0.1)
    (x0, y0), (x1, y1) = _grammi_axona(box(0, 0, 0.2, 1))
    assert round(x0, 3) == round(x1, 3) == 0.1


# ------------------------------------------------------------------ σχήμα σελίδας


def test_kleidia_selidas(dedomena: dict[str, Any]) -> None:
    assert set(dedomena) >= KLEIDIA_SELIDAS
    for k in PINAKES_EPIPLOSIS:
        if k == "symvola":  # μόνο οι συνολικές διαστάσεις από το IFC
            assert {s["t"] for s in dedomena[k]} == {"dim"}
        else:
            assert dedomena[k] == [], k
    assert dedomena["arithmos"] == f"{AK}-ΚΜ-01"
    assert dedomena["hmeromhnia"] == "01/01/2026"
    assert dict(dedomena["hier"])["ΕΡΓΟ"] not in ("", "—")  # IfcProject.Name
    assert dict(dedomena["hier"])["ΟΡΟΦΟΣ"].startswith("2ος")
    assert "χωρίς επίπλωση" in json.dumps(dedomena["res"], ensure_ascii=False)
    assert "etaireia" not in dedomena and "geo" not in dedomena
    json.dumps(dedomena, allow_nan=False)


def test_domatia(dedomena: dict[str, Any]) -> None:
    rooms = {r["id"]: r for r in dedomena["rooms"]}
    assert {"ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ", "ΥΠΝΟΔΩΜΑΤΙΟ", "ΛΟΥΤΡΟ"} <= set(rooms)
    sk = rooms["ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ"]
    assert sk["area"] == 30.0
    assert sk["zwnh"] == "ημέρας"
    assert sk["hk"] == "2,85"
    assert isinstance(sk["lab"][0], int)
    xs = [p[0] for p in sk["p"]]
    assert min(xs) == 0.0 and max(xs) == 500.0
    # κοινόχρηστο δωμάτιο (χωρίς κωδικό) δεν μπαίνει στο ακίνητο
    assert "Κοινόχρηστος" not in rooms
    # ο ΧΟΛ δεν υπάρχει στο IFC: δεν επινοείται, καταγράφεται
    assert "ΧΟΛ" not in rooms
    assert any("ΧΟΛ" in x for x in dedomena["paragogi"]["elleipsi"])
    assert dedomena["summary"]["PROSOXH"] == len(dedomena["paragogi"]["elleipsi"])


def test_toixoi_ylika(dedomena: dict[str, Any]) -> None:
    ylika = {w["m"] for w in dedomena["walls"]}
    assert {"ΣΚΥΡΟΔΕΜΑ", "ΟΡΘΟBLOCK", "ΜΕΣΟΤΟΙΧΙΑ", "ΚΟΙΝΟΧΡΗΣΤΟ", "ΤΟΥΒΛΟ_10"} <= ylika
    assert ylika <= set(dedomena["mat"])
    assert "ETICS" in dedomena["mat"]
    assert len(dedomena["walls3d"]) == len(dedomena["walls"])
    assert all(w["y1"] == 275 for w in dedomena["walls3d"])


def test_exostis_dokoi_koufomata(dedomena: dict[str, Any]) -> None:
    assert dedomena["balc"] == [0.0, -150.0, 400.0, -25.0]
    assert len(dedomena["parapets"]) == 1
    assert len(dedomena["etics"]) == 1
    # χωρίς ΣΕΝΑΖ και ΠΡΕΚΙ· Γ ⇒ δύο ορθογώνια· δύο κομμάτια ⇒ δύο ορθογώνια· χωρίς το θραύσμα του γείτονα
    assert dedomena["beams"] == [
        [0.0, 290.0, 800.0, 310.0],
        [100.0, 100.0, 400.0, 120.0],
        [100.0, 120.0, 120.0, 250.0],
        [600.0, 100.0, 750.0, 120.0],
        [600.0, 450.0, 750.0, 470.0],
    ]
    assert len(dedomena["anoigmata"]) == 1
    a = dedomena["anoigmata"][0]
    assert a["code"] == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ_1" and a["hl"] == 240
    assert len(a["line"]) == 4 and a["typos"] == "ΑΝΟΙΓΟΜΕΝΗ"
    # ανοίγει προς το δωμάτιο (βόρεια, z > 0), όχι προς τον εξώστη
    assert a["h"] == a["sec"][0] and a["o"] == a["sec"][1] and a["c"] == a["sec"][-1] and a["c"][1] > a["h"][1]
    assert dedomena["koufwmata"][0][3] == "100 × 240"
    assert dedomena["lintels"][0][5] == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ_1"
    assert dedomena["lintels"][0][4] == 240
    assert dedomena["oikodomikh_x"] == -100000.0


def test_exoporta_geitona_den_mpainei(dedomena: dict[str, Any]) -> None:
    """Η εξώπορτα του γείτονα πέφτει στο περιθώριο του ακινήτου, αλλά είναι πιο κοντά στον γείτονα."""
    kodikoi = {a["code"] for a in dedomena["anoigmata"]}
    assert "ΕΞΩΠΟΡΤΑ_ΓΕΙΤΟΝΑ" not in kodikoi
    assert all("ΕΞΩΠΟΡΤΑ_ΓΕΙΤΟΝΑ" not in k[2] for k in dedomena["koufwmata"])


def test_dokoi_orthogonia() -> None:
    g = Polygon([(0, 0), (3, 0), (3, 0.2), (0.2, 0.2), (0.2, 2), (0, 2)])
    r = orthogonia_kommatiou(g, 0.02)
    assert sum((b[2] - b[0]) * (b[3] - b[1]) for b in r) == pytest.approx(g.area)
    assert orthogonia_kommatiou(Polygon([(0, 0), (2, 0), (2, 1), (0, 1)]), 0.02) == [(0, 0, 2, 1)]
    # ίδια ζώνη, κοινή ακμή ⇒ ένα· ορθογώνιο μέσα σε άλλο ⇒ φεύγει
    assert synenosi_orthogonion([(0, 0, 1, 0.2), (1, 0, 3, 0.2), (0.5, 0.05, 0.8, 0.15)], 0.01) == [(0, 0, 3, 0.2)]


def test_kamia_dokos_pano_apo_orio(ifc: Path) -> None:
    """Καμία «δοκός» της σελίδας πάνω από το παραμετρικό όριο εμβαδού· με μικρότερο όριο ⇒ «Λείπει»."""
    par = parametroi()
    d = meleti_akinitou(diavase(ifcopenshell.open(str(ifc)), par), AK, par).dedomena
    orio = par["megisto_emvado_dokou_m2"] * 1e4
    assert all((b[2] - b[0]) * (b[3] - b[1]) <= orio for b in d["beams"])
    par2 = parametroi({"megisto_emvado_dokou_m2": 1.0})
    ml = meleti_akinitou(diavase(ifcopenshell.open(str(ifc)), par2), AK, par2)
    assert any("megisto_emvado_dokou_m2" in x for x in ml.elleipsi)


def test_anikei_sto_akinito() -> None:
    from shapely.geometry import Polygon, box

    diko, alla = box(0, 0, 8, 6), box(8.25, 0, 14, 6)
    dom = box(0.1, 0.1, 5, 5.9)
    # παράθυρο στην πρόσοψη του ακινήτου (μακριά από τον γείτονα)
    assert anikei_sto_akinito(box(2, -0.2, 3, 0), diko, dom, alla)
    # εσωτερική πόρτα, μέσα στο ακίνητο, ό,τι κι αν λέει το όνομά της
    assert anikei_sto_akinito(box(4.9, 2, 5.1, 3), diko, dom, alla)
    # εξώπορτα του γείτονα μέσα στο περιθώριο: πιο κοντά στον γείτονα
    assert not anikei_sto_akinito(box(8.27, 4.5, 9.2, 4.6), diko, dom, alla)
    # πόρτα στον μεσότοιχο: ισοπαλία αποστάσεων, αποφασίζει το εμβαδόν μέσα σε κάθε πλευρά
    assert anikei_sto_akinito(box(7.8, 2, 8.1, 3), diko, dom, alla)
    assert not anikei_sto_akinito(box(8.15, 2, 8.6, 3), diko, dom, alla)
    # δεν υπάρχει άλλο ακίνητο στον όροφο
    assert anikei_sto_akinito(box(2, -0.2, 3, 0), diko, dom, Polygon())
    # μόνο IfcSpace, χωρίς περίγραμμα ακινήτου
    assert anikei_sto_akinito(box(2, 0, 3, 0.1), Polygon(), dom, alla)


# ------------------------------------------------------------------ εκτέλεση και εντολή


def test_ektelese_kai_sygkrisi(ifc: Path, tmp_path: Path) -> None:
    prin = _sha(ifc)
    xeir_fak = tmp_path / "xeiropoiita"
    xeir_fak.mkdir()
    xeir = xeir_fak / f"{AK}.json"
    xeir.write_text(json.dumps({"rooms": [{"id": "ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ", "area": 29.5}], "balc": [0, 0, 1, 1]}), "utf-8")
    ap = ektelese(ifc, tmp_path / "exodos", par=parametroi(ALLAGES), sygkrisi=xeir, nimata=1)
    assert _sha(ifc) == prin
    assert ap.anafora["plithos"] == 2
    assert {x["kodikos"] for x in ap.anafora["akinita"]} == {AK, GEITONAS}
    geitonas = next(x for x in ap.anafora["akinita"] if x["kodikos"] == GEITONAS)
    assert any("κανένα δωμάτιο" in x for x in geitonas["elleipsi"])
    s = ap.anafora["sygkrisi"]
    assert s["kodikos"] == AK and s["diafores"] > 0
    assert s["synopsi"]["domatia_xeiropoiito"] == {"ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ": 29.5}
    assert ap.anafora["ekkremotites_selidas"]
    onomata = {p.name for p in ap.arxeia}
    assert {f"{AK}.json", f"{GEITONAS}.json", ARXEIO_ANAFORAS, "ANAFORA.md", f"sygkrisi_{AK}.json"} == onomata
    md = (tmp_path / "exodos" / "ANAFORA.md").read_text("utf-8")
    assert AK in md and "Σύγκριση" in md
    with pytest.raises(ValueError, match="δεν υπάρχουν"):
        ektelese(ifc, tmp_path / "x", par=parametroi(ALLAGES), akinita=["Z-9"], nimata=1)
    alla = xeir_fak / "Z-DI-1.01.json"
    alla.write_text("{}", "utf-8")
    with pytest.raises(ValueError, match="δεν αντιστοιχεί"):
        ektelese(ifc, tmp_path / "y", par=parametroi(ALLAGES), sygkrisi=alla, akinita=[AK], nimata=1)


def test_entoli(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    par = tmp_path / "par.json"
    par.write_text(json.dumps(ALLAGES), "utf-8")
    prot = tmp_path / "protypo.json"
    prot.write_text(json.dumps({"etaireia": {"onoma": "Δοκιμή"}}), "utf-8")
    exodos = tmp_path / "out"
    argv = ["meleti-akiniton", str(ifc), str(exodos), "--parametroi", str(par), "--protypo", str(prot)]
    assert main([*argv, "--akinito", AK, "--nimata", "1", "--hmeromhnia", "02/02/2026"]) == 0
    assert "1 ακίνητα" in capsys.readouterr().out
    d = json.loads((exodos / f"{AK}.json").read_text("utf-8"))
    assert d["etaireia"] == {"onoma": "Δοκιμή"}
    assert "kleidi" not in d
    assert d["hmeromhnia"] == "02/02/2026"
    # απορρίψεις
    assert main(["meleti-akiniton", str(tmp_path / "den.ifc"), str(exodos)]) == 2
    assert main(["meleti-akiniton", str(ifc), str(tmp_path / "public" / "x")]) == 2
    assert main(["meleti-akiniton", str(ifc), str(tmp_path), "--sygkrisi", str(par)]) == 2
    assert "✗" in capsys.readouterr().err


@pytest.mark.parametrize("leitourgia", ["DOUBLE_DOOR_SLIDING", "SLIDING_TO_LEFT", "SLIDING_TO_RIGHT"])
def test_syromenh_porta_xwris_toxa(tmp_path: Path, leitourgia: str) -> None:
    """#547: συρόμενο ``OperationType`` ⇒ μία «ΣΥΡΟΜΕΝΗ», χωρίς ``h`` / ``c`` / ``o`` και τόξο."""
    m = _montelo()
    m.f.by_type("IfcDoor")[0].OperationType = leitourgia
    par = parametroi(ALLAGES)
    mont = diavase(ifcopenshell.open(str(m.grapse(tmp_path / "syromeni.ifc"))), par, nimata=1)
    d = meleti_akinitou(mont, AK, par, hmeromhnia="01/01/2026").dedomena
    (a,) = d["anoigmata"]
    assert a["typos"] == "ΣΥΡΟΜΕΝΗ" and a["code"] == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ_1"
    assert not {"h", "c", "o"} & set(a) and len(a["line"]) == 4
    assert not any("OperationType" in r[1] for r in d["res"])
