"""GLB-ΚΛΑΣΗ-03 (#581, #585) και GLB-ΚΛΑΣΗ-02 (#579): συνοδά IFC και άγνωστα GlobalId — συνθετικά IFC και GLB."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.feature
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.api.unit
import pytest

from pagonis_bim.cli import main
from pagonis_bim.glb_arthroseis.arthroseis import efarmose
from pagonis_bim.glb_klasi import ANAFORA, diavase_glb, emploutise, grapse_glb
from pagonis_bim.glb_klasi.synoda import anoikse

XENO = "2222222222222222222222"  # GlobalId που δεν υπάρχει σε κανένα IFC
KENO = "3333333333333333333333"
BIN = bytes(range(64))
Stisimo = dict[str, Any]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _neo(orofos: str | None = None, onoma_orofou: str = "Όροφος") -> tuple[Any, Any]:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="Δ")
    ifcopenshell.api.unit.assign_unit(f)
    st = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma_orofou)
    if orofos:
        st.GlobalId = orofos
    return f, st


def _stoixeio(f: Any, klasi: str, onoma: str, **pedia: Any) -> Any:
    e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
    for k, v in pedia.items():
        setattr(e, k, v)
    return e


def _features(p: Path) -> list[dict[str, Any]]:
    return list(diavase_glb(p.read_bytes())[0]["meshes"][0]["extras"]["features"])


def _grapse_glb(p: Path, features: list[dict[str, Any]]) -> None:
    js = {"asset": {"version": "2.0"}, "meshes": [{"extras": {"features": features}}]}
    p.write_bytes(grapse_glb(js, [(0x4E4F534A, b""), (0x004E4942, BIN)]))


@pytest.fixture
def s(tmp_path: Path) -> Stisimo:
    """Κύριο: τοίχος. Δίκτυο: σωλήνας με τύπο, βάνα μέσα σε φρεάτιο. Όλα με τον ίδιο όροφο, άλλο όνομα στο καθένα."""
    kyrio, diktyo, glb = tmp_path / "kyrio.ifc", tmp_path / "diktyo.ifc", tmp_path / "glb"
    f, st = _neo(onoma_orofou="Κύριος")
    toixos = _stoixeio(f, "IfcWall", "Τ1", PredefinedType="STANDARD")
    f.write(str(kyrio))
    g, _ = _neo(st.GlobalId, "Συνοδός")
    solinas = _stoixeio(g, "IfcPipeSegment", "Σ1", PredefinedType="RIGIDSEGMENT")
    typos = _stoixeio(g, "IfcPipeSegmentType", "Σωλήνας 110")
    ifcopenshell.api.type.assign_type(g, related_objects=[solinas], relating_type=typos)
    freatio = _stoixeio(g, "IfcDistributionChamberElement", "Φ1")
    vana = _stoixeio(g, "IfcValve", "Β1", ObjectType="Βάνα")
    ifcopenshell.api.aggregate.assign_object(g, products=[vana], relating_object=freatio)
    g.write(str(diktyo))
    ids = {"toixos": toixos, "solinas": solinas, "freatio": freatio, "vana": vana, "orofos": st}
    gid = {k: v.GlobalId for k, v in ids.items()}
    glb.mkdir()
    _grapse_glb(glb / "montelo_3d_0.glb", [{"gid": gid["toixos"]}])
    _grapse_glb(glb / "montelo_3d_dik.glb", [{"gid": gid["solinas"]}, {"gid": [gid["vana"], gid["toixos"]]}])
    index = {
        "pigi": {"eggrafo": "kyrio.ifc", "sha256": _sha(kyrio)},
        "orofoi": [{"id": "0", "bytes": 1, "sha256": "x"}, {"id": "dik", "bytes": 1, "sha256": "x"}],
    }
    (glb / "montelo_3d_index.json").write_text(json.dumps(index), encoding="utf-8")
    return {"kyrio": kyrio, "diktyo": diktyo, "glb": glb, "gid": gid, "tmp": tmp_path}


def test_stoixeio_apo_to_diko_tou_arxeio(s: Stisimo) -> None:
    a = emploutise(s["glb"], s["kyrio"], s["tmp"] / "exo", synoda=[s["diktyo"]]).anafora
    gid = s["gid"]
    assert _features(s["tmp"] / "exo" / "montelo_3d_0.glb")[0]["ifc"] == "IfcWall.STANDARD"
    f = _features(s["tmp"] / "exo" / "montelo_3d_dik.glb")
    assert (f[0]["ifc"], f[0]["typos"], f[0]["goneas"]) == ("IfcPipeSegment.RIGIDSEGMENT", "Σωλήνας 110", None)
    assert f[1]["ifc"] == ["IfcValve", "IfcWall.STANDARD"]
    assert f[1]["goneas"] == [gid["freatio"], None]
    assert (a["synolo"]["agnosta_gid"], a["synolo"]["agnosta_kena"], a["synolo"]["alla_chunks_idia"]) == (0, 0, True)
    assert [(g["gid"], g["onoma"], g["meri"]) for g in a["goneis"]] == [(gid["freatio"], "Φ1", [gid["vana"]])]


def test_proelefsi_synodon_kai_meta_to_arthroseis(s: Stisimo) -> None:
    exo, exo2 = s["tmp"] / "exo", s["tmp"] / "exo2"
    a = emploutise(s["glb"], s["kyrio"], exo, synoda=[s["diktyo"]]).anafora
    synoda = [{"arxeio": "diktyo.ifc", "sha256": _sha(s["diktyo"])}]
    assert a["synoda"] == synoda
    assert a["pigi_ifc"] == {"arxeio": "kyrio.ifc", "sha256": _sha(s["kyrio"])}
    index = json.loads((exo / "montelo_3d_index.json").read_text(encoding="utf-8"))
    assert index["pigi_ifc"] == {**a["pigi_ifc"], "synoda": synoda}
    assert index["pigi"] == {"eggrafo": "kyrio.ifc", "sha256": _sha(s["kyrio"])}
    efarmose(exo, s["kyrio"], exo2)
    index = json.loads((exo2 / "montelo_3d_index.json").read_text(encoding="utf-8"))
    assert index["pigi_ifc"] == {**a["pigi_ifc"], "synoda": synoda}
    assert _features(exo2 / "montelo_3d_dik.glb")[0]["ifc"] == "IfcPipeSegment.RIGIDSEGMENT"


def test_xoris_synoda_kamia_allagi_stin_proelefsi(s: Stisimo) -> None:
    a = emploutise(s["glb"], s["kyrio"], s["tmp"] / "exo").anafora
    assert "synoda" not in a
    index = json.loads((s["tmp"] / "exo" / "montelo_3d_index.json").read_text(encoding="utf-8"))
    assert index["pigi_ifc"] == {"arxeio": "kyrio.ifc", "sha256": _sha(s["kyrio"])}
    assert a["synolo"]["agnosta_gid"] == a["synolo"]["agnosta_kena"] == 2


def test_koini_xoriki_domi_isxyei_to_kyrio(s: Stisimo) -> None:
    m = anoikse(s["kyrio"], [s["diktyo"]])
    assert m.by_guid(s["gid"]["orofos"]).Name == "Κύριος"
    assert m.by_guid(XENO) is None


def test_koini_xoriki_domi_sta_features_isxyei_to_kyrio(s: Stisimo) -> None:
    for k in ("kyrio", "diktyo"):
        f = ifcopenshell.open(str(s[k]))
        f.by_guid(s["gid"]["orofos"]).ObjectType = k
        f.write(str(s[k]))
    _grapse_glb(s["glb"] / "montelo_3d_dik.glb", [{"gid": s["gid"]["orofos"]}])
    emploutise(s["glb"], s["kyrio"], s["tmp"] / "exo", synoda=[s["diktyo"]])
    f0 = _features(s["tmp"] / "exo" / "montelo_3d_dik.glb")[0]
    assert (f0["ifc"], f0["typos"]) == ("IfcBuildingStorey", "kyrio")


def test_synoda_menoun_me_agnosti_pigi_geometrias(s: Stisimo) -> None:
    p = s["glb"] / "montelo_3d_index.json"
    index = json.loads(p.read_text(encoding="utf-8"))
    del index["pigi"]
    p.write_text(json.dumps(index), encoding="utf-8")
    exo, exo2 = s["tmp"] / "exo", s["tmp"] / "exo2"
    emploutise(s["glb"], s["kyrio"], exo, synoda=[s["diktyo"]])
    efarmose(exo, s["kyrio"], exo2)
    anamenomeno = {
        "arxeio": "kyrio.ifc",
        "sha256": None,
        "synoda": [{"arxeio": "diktyo.ifc", "sha256": _sha(s["diktyo"])}],
    }
    for d in (exo, exo2):
        assert json.loads((d / "montelo_3d_index.json").read_text(encoding="utf-8"))["pigi_ifc"] == anamenomeno


def test_koufoma_apo_synodo_me_opi_kai_toixo(s: Stisimo) -> None:
    f = ifcopenshell.open(str(s["diktyo"]))
    toixos, opi, porta = (_stoixeio(f, k, "Χ") for k in ("IfcWall", "IfcOpeningElement", "IfcDoor"))
    ifcopenshell.api.feature.add_feature(f, feature=opi, element=toixos)
    ifcopenshell.api.feature.add_filling(f, opening=opi, element=porta)
    f.write(str(s["diktyo"]))
    _grapse_glb(s["glb"] / "montelo_3d_dik.glb", [{"gid": porta.GlobalId}])
    emploutise(s["glb"], s["kyrio"], s["tmp"] / "exo", synoda=[s["diktyo"]])
    index = json.loads((s["tmp"] / "exo" / "montelo_3d_index.json").read_text(encoding="utf-8"))
    assert index["koufomata"] == [{"gid": porta.GlobalId, "opi": opi.GlobalId, "foreas": toixos.GlobalId}]


def _miso(b: bytes) -> bytes:
    return b[: len(b) // 2]


@pytest.mark.parametrize("poio", ["kyrio", "diktyo"])
@pytest.mark.parametrize(
    ("xalase", "minyma"),
    [
        (lambda b: b"", "δεν διαβάζεται"),
        (lambda b: "δεν είναι IFC".encode(), "δεν διαβάζεται"),
        (lambda b: b.replace(b"IFC4X3", b"IFC9X9"), "δεν διαβάζεται"),
        (_miso, "κομμένο"),
        (lambda b: b.rstrip()[:-1], "κομμένο"),
        (lambda b: b + bytes(8), "κομμένο"),  # αντιγραφή που σταμάτησε: η θέση του αρχείου γεμάτη μηδενικά
    ],
    ids=["adeio", "oxi_step", "agnosto_sxima", "miso", "xoris_telos", "midenika"],
)
def test_xalasmeno_ifc_kodikos_2_kai_onoma(
    s: Stisimo, capsys: pytest.CaptureFixture[str], poio: str, xalase: Callable[[bytes], bytes], minyma: str
) -> None:
    s[poio].write_bytes(xalase(s[poio].read_bytes()))
    exo = s["tmp"] / "exo"
    assert main(["glb-klasi", str(s["glb"]), str(s["kyrio"]), str(exo), "--synoda", str(s["diktyo"])]) == 2
    lathos = capsys.readouterr().err
    assert str(s[poio]) in lathos and minyma in lathos and not exo.exists()


def test_synoda_polles_fores_kratiountai_ola(s: Stisimo) -> None:
    f, _ = _neo()
    allo = s["tmp"] / "allo.ifc"
    f.write(str(allo))
    exo = s["tmp"] / "exo"
    entoli = ["glb-klasi", str(s["glb"]), str(s["kyrio"]), str(exo)]
    assert main([*entoli, "--synoda", str(s["diktyo"]), "--synoda", str(allo)]) == 0
    synoda = json.loads((exo / ANAFORA).read_text(encoding="utf-8"))["synoda"]
    assert [x["arxeio"] for x in synoda] == ["diktyo.ifc", "allo.ifc"]


def test_diplo_globalid_stamata_prin_grapsei(s: Stisimo, capsys: pytest.CaptureFixture[str]) -> None:
    f, _ = _neo()
    for i in range(4):
        _stoixeio(f, "IfcCableSegment", f"Κ{i}")
    f.by_type("IfcCableSegment")[0].GlobalId = s["gid"]["solinas"]
    allo = s["tmp"] / "allo.ifc"
    f.write(str(allo))
    exo = s["tmp"] / "exo"
    kodikos = main(["glb-klasi", str(s["glb"]), str(s["kyrio"]), str(exo), "--synoda", str(s["diktyo"]), str(allo)])
    lathos = capsys.readouterr().err
    assert kodikos == 2 and not exo.exists()
    assert f"{s['gid']['solinas']} (IfcCableSegment «Κ0») στα diktyo.ifc και allo.ifc" in lathos
    assert "και άλλα" not in lathos


def test_diplo_me_xoriko_stoixeio_kai_polla_dipla(s: Stisimo) -> None:
    """Στοιχείο με το GlobalId ενός ορόφου είναι λάθος· αρχεία με ίδιο όνομα γράφονται με τη διαδρομή τους."""
    ypofakelos = s["tmp"] / "b"
    ypofakelos.mkdir()
    f, _ = _neo()
    for i, k in enumerate(("orofos", "solinas", "freatio", "vana")):
        _stoixeio(f, "IfcValve", f"Β{i}", GlobalId=s["gid"][k])
    allo = ypofakelos / "diktyo.ifc"
    f.write(str(allo))
    with pytest.raises(ValueError, match="διπλό GlobalId") as e:
        anoikse(s["diktyo"], [allo])
    assert str(allo) in str(e.value) and str(s["diktyo"]) in str(e.value) and "και άλλα 1" in str(e.value)


def test_idio_arxeio_dyo_fores_kai_arxeio_pou_leipei(s: Stisimo) -> None:
    with pytest.raises(ValueError, match="δύο φορές"):
        anoikse(s["kyrio"], [s["glb"] / ".." / "kyrio.ifc"])
    with pytest.raises(OSError, match="leipei"):
        anoikse(s["kyrio"], [s["tmp"] / "leipei.ifc"])


def test_entoli_me_synoda(s: Stisimo, capsys: pytest.CaptureFixture[str]) -> None:
    exo = s["tmp"] / "exo"
    assert main(["glb-klasi", str(s["glb"]), str(s["kyrio"]), str(exo), "--synoda", str(s["diktyo"])]) == 0
    assert "άγνωστα gid 0 (χωρίς τιμή 0)" in capsys.readouterr().out
    assert json.loads((exo / ANAFORA).read_text(encoding="utf-8"))["synoda"][0]["arxeio"] == "diktyo.ifc"


def test_agnosto_globalid_krata_oti_eixe(s: Stisimo) -> None:
    """#579: άγνωστο με τιμή μένει, χωρίς τιμή γίνεται null, γνωστό το γράφει το IFC· το ίδιο ανά θέση σε λίστα."""
    toixos = s["gid"]["toixos"]
    features = [
        {"gid": XENO, "ifc": "IfcValve.CHECK", "typos": "Βάνα", "goneas": KENO},
        {"gid": KENO},
        {"gid": toixos, "ifc": "IfcSlab", "typos": "παλιό", "goneas": XENO},
        {
            "gid": [XENO, KENO, toixos],
            "ifc": ["IfcValve", None, "IfcSlab"],
            "typos": ["Βάνα", None, "παλιό"],
            "goneas": [None, None, XENO],
        },
        {"gid": [XENO, toixos], "ifc": ["IfcValve"]},
    ]
    _grapse_glb(s["glb"] / "montelo_3d_dik.glb", features)
    exo, exo2 = s["tmp"] / "exo", s["tmp"] / "exo2"
    a = emploutise(s["glb"], s["kyrio"], exo).anafora
    f = _features(exo / "montelo_3d_dik.glb")
    assert f[0] == features[0]
    assert f[1] == {"gid": KENO, "ifc": None, "typos": None, "goneas": None}
    assert (f[2]["ifc"], f[2]["typos"], f[2]["goneas"]) == ("IfcWall.STANDARD", "", None)
    assert (f[3]["ifc"], f[3]["typos"]) == (["IfcValve", None, "IfcWall.STANDARD"], ["Βάνα", None, ""])
    assert f[3]["goneas"] == [None, None, None]
    assert f[4]["ifc"] == [None, "IfcWall.STANDARD"]  # λίστα άλλου μήκους: δεν μαντεύεται η θέση
    r = next(g for g in a["glb"] if g["arxeio"] == "montelo_3d_dik.glb")
    assert (r["agnosta_gid"], r["agnosta_kena"]) == ([XENO, KENO], [XENO, KENO])
    assert a["goneis"] == [] and r["alla_chunks_idia"]
    emploutise(exo, s["kyrio"], exo2)
    assert (exo2 / "montelo_3d_dik.glb").read_bytes() == (exo / "montelo_3d_dik.glb").read_bytes()
