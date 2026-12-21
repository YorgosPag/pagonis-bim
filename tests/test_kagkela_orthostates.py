"""ΚΑΓ-01 #180: ορθοστάτες κάγκελου (και «Γ») — διαπερατότητα πλάκας, ελεύθερη άκρη, απόσταση από την άκρη.
Συνθετικό μοντέλο: πλάκα δαπέδου, πλάκα οροφής, τοίχος, κάγκελα ως IfcTriangulatedFaceSet."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.kagkela.orthostates import arxeio_anaforas, arxeio_opsis, orthostates

Kouti = tuple[float, float, float, float, float, float]

_TRIGONA = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip

ORTHOS: list[Kouti] = [(1.0, 1.0, 0.0, 1.05, 1.05, 1.0)]
# «Γ»: κατακόρυφο σκέλος + οριζόντιο σκέλος που μοιράζεται τις πάνω κορυφές του (ένα συνεκτικό mesh)
GAMMA: list[Kouti] = [(1.0, 1.0, 0.0, 1.05, 1.05, 1.0), (1.05, 1.0, 0.95, 1.80, 1.05, 1.0)]
# τα τρία σφάλματα του #180 μαζί: στην άκρη της πλάκας (y 2,0), μέσα στην οροφή (3,0), σκέλος 20 εκ. από τον τοίχο
GAMMA_180: list[Kouti] = [
    (1.0, 1.95, 0.0, 1.05, 2.0, 1.05),
    (1.0, 1.95, 1.05, 1.05, 2.0, 3.05),
    (1.05, 1.95, 1.0, 1.80, 2.0, 1.05),
]


# ορθοστάτης ως την οροφή (3,08) με κουπαστή 1,00–1,05 κατά x στο ίδιο faceset (χωριστό κομμάτι, τον διαπερνά)
ME_KOUPASTI: list[Kouti] = [(1.0, 1.0, 0.0, 1.05, 1.05, 3.08), (0.0, 1.0, 1.0, 3.0, 1.05, 1.05)]


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def ftiaxe(
    diadromi: Path,
    kagkela: dict[str, list[Kouti]],
    *,
    orofi: bool = True,
    toixos: bool = False,
    mm: bool = False,
    mapped: bool = False,
    onoma: str = "m.ifc",
) -> Path:
    """Δάπεδο (z 0, x −1…5, y −1…2), οροφή (z 3,0–3,2), προαιρετικά τοίχος στο x 2,0–2,2, και κάγκελα."""
    kl = 1000.0 if mm else 1.0
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KAG")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS" if mm else "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="06")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for i, e in enumerate(f.by_type("IfcRoot")):
        e.GlobalId = ifcopenshell.guid.compress(f"{i:032x}")

    def stoixeio(klasi: str, onoma_: str, koutia: list[Kouti], **kw: Any) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma_, **kw)
        e.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma_.encode()).hexdigest())
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=False)
        v: list[tuple[float, float, float]] = []
        tri: list[tuple[int, int, int]] = []
        for k in koutia:
            b = len(v)
            v.extend(tuple(c * kl for c in p) for p in _korifes(k))  # type: ignore[misc]
            tri.extend((b + x + 1, b + y + 1, b + z + 1) for x, y, z in _TRIGONA)
        fs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
            Closed=True,
            CoordIndex=tri,
        )
        item: Any = fs
        typos = "Tessellation"
        if mapped and klasi == "IfcRailing":
            rep0 = f.create_entity(
                "IfcShapeRepresentation", ContextOfItems=soma, RepresentationIdentifier="Body", Items=[fs]
            )
            xartis = f.create_entity(
                "IfcRepresentationMap",
                MappingOrigin=f.create_entity(
                    "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
                ),
                MappedRepresentation=rep0,
            )
            item = f.create_entity(
                "IfcMappedItem",
                MappingSource=xartis,
                MappingTarget=f.create_entity(
                    "IfcCartesianTransformationOperator3D",
                    LocalOrigin=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)),
                ),
            )
            typos = "MappedRepresentation"
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=soma,
            RepresentationIdentifier="Body",
            RepresentationType=typos,
            Items=[item],
        )
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    stoixeio("IfcSlab", "Dapedo", [(-1.0, -1.0, -0.2, 5.0, 2.0, 0.0)], predefined_type="FLOOR")
    if orofi:
        stoixeio("IfcSlab", "Orofi", [(-1.0, -1.0, 3.0, 5.0, 2.0, 3.2)], predefined_type="FLOOR")
    if toixos:
        stoixeio("IfcWall", "Toixos", [(2.0, -1.0, 0.0, 2.2, 2.0, 3.0)])
    for onoma_, koutia in kagkela.items():
        stoixeio("IfcRailing", onoma_, koutia, predefined_type="GUARDRAIL")
    f.header.file_name.time_stamp = "2026-12-21T00:00:00"
    p = diadromi / onoma
    f.write(str(p))
    return p


def _ena(tmp_path: Path, koutia: list[Kouti], **kw: Any) -> tuple[dict[str, Any], Any]:
    eis = ftiaxe(tmp_path, {"K1": koutia}, **{k: v for k, v in kw.items() if k in ("orofi", "toixos", "mm")})
    ap = orthostates(eis, tmp_path / "neo.ifc", **{k: v for k, v in kw.items() if k not in ("orofi", "toixos", "mm")})
    assert len(ap.anafora["orthostates"]) == 1
    g: dict[str, Any] = ap.anafora["orthostates"][0]
    return g, ap


def _korifes_neou(p: Path) -> Any:
    f = ifcopenshell.open(str(p))
    r = next(e for e in f.by_type("IfcRailing") if e.Name == "K1")
    fs = r.Representation.Representations[0].Items[0]
    kl = 1.0 if f.by_type("IfcSIUnit")[0].Prefix is None else 0.001
    return np.asarray(fs.Coordinates.CoordList) * kl


def test_kanena_sfalma_kamia_allagi(tmp_path: Path) -> None:
    g, ap = _ena(tmp_path, ORTHOS)
    assert g["prin"]["evrimata"] == []
    assert g["energeia"] == "entos"
    assert g["meta"]["evrimata"] == []
    assert ap.anafora["synopsi"]["diorthothikan"] == 0
    assert g["orofos"] == "06"


def test_pano_akri_mesa_stin_orofi_kovetai_stin_koupasti(tmp_path: Path) -> None:
    """#180: ο ορθοστάτης που μπαίνει στην οροφή κόβεται στο ύψος της κουπαστής, όχι στην κάτω παρειά της πλάκας."""
    eis = ftiaxe(tmp_path, {"K1": ME_KOUPASTI})
    sha = hashlib.sha256(eis.read_bytes()).hexdigest()
    ap = orthostates(eis, tmp_path / "neo.ifc")
    assert hashlib.sha256(eis.read_bytes()).hexdigest() == sha  # η είσοδος δεν αλλάζει
    g = ap.anafora["orthostates"][0]
    assert g["prin"]["evrimata"] == ["KAG-ORTH-DIAPERASI"]
    assert g["prin"]["diaperasi_pano_m"] == pytest.approx(0.08)
    assert g["prin"]["koupasti_m"] == pytest.approx(1.05)
    assert g["energeia"] == "diorthothike"
    assert g["allages"] == {"kopsimo_m": pytest.approx(2.03), "kopsimo_sto": "koupasti"}
    assert g["meta"]["evrimata"] == []
    assert g["meta"]["diaperasi_pano_m"] == pytest.approx(0.0)
    assert g["meta"]["zmax_m"] == pytest.approx(1.05)
    assert _korifes_neou(ap.arxeio)[:, 2].max() == pytest.approx(1.05)
    assert ap.anafora["oria"]["kopsimo"] == "koupasti"
    assert ap.anafora["eisodos"]["sha256"] == sha
    assert ap.anafora["exodos"]["sha256"] == hashlib.sha256(ap.arxeio.read_bytes()).hexdigest()


def test_os_tin_plaka_mono_me_riti_epilogi(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": ME_KOUPASTI})
    ap = orthostates(eis, tmp_path / "neo.ifc", os_plaka=True)
    g = ap.anafora["orthostates"][0]
    assert g["allages"] == {"kopsimo_m": pytest.approx(0.08), "kopsimo_sto": "plaka"}
    assert g["meta"]["evrimata"] == []
    assert g["meta"]["zmax_m"] == pytest.approx(3.0)
    assert ap.anafora["oria"]["kopsimo"] == "plaka"


def test_diaperasi_xoris_koupasti_menei_me_aitia(tmp_path: Path) -> None:
    g, ap = _ena(tmp_path, [(1.0, 1.0, 0.0, 1.05, 1.05, 3.08)])
    assert g["prin"]["koupasti_m"] is None
    assert g["energeia"] == "paraleipsi"
    assert g["aities"] == ["DIAPERASI-XORIS-KOUPASTI"]
    assert g["meta"]["evrimata"] == ["KAG-ORTH-DIAPERASI"]
    assert _korifes_neou(ap.arxeio)[:, 2].max() == pytest.approx(3.08)


def test_kato_akri_mesa_sto_dapedo_mono_anafora(tmp_path: Path) -> None:
    g, _ = _ena(tmp_path, [(1.0, 1.0, -0.05, 1.05, 1.05, 1.0)])
    assert "KAG-ORTH-DIAPERASI-KATO" in g["prin"]["evrimata"]
    assert g["prin"]["diaperasi_kato_m"] == pytest.approx(0.05)
    assert g["energeia"] == "paraleipsi"
    assert "KAG-ORTH-DIAPERASI-KATO" in g["meta"]["evrimata"]


def test_gamma_eleythero_skelos_ftanei_ston_toixo(tmp_path: Path) -> None:
    g, ap = _ena(tmp_path, GAMMA, toixos=True)
    assert g["prin"]["evrimata"] == ["KAG-ORTH-ELEFTHERO"]
    assert g["prin"]["akra"][0]["keno_m"] == pytest.approx(0.20)
    assert g["allages"]["epektasi_m"] == [pytest.approx(0.20)]
    assert g["meta"]["evrimata"] == []
    assert g["meta"]["akra"][0]["keno_m"] == pytest.approx(0.0)
    assert _korifes_neou(ap.arxeio)[:, 0].max() == pytest.approx(2.0)
    svg = arxeio_opsis(ap.arxeio).read_text(encoding="utf-8")
    assert svg.startswith("<svg") and "πριν" in svg and "μετά" in svg
    assert ap.anafora["opsi"]["sha256"] == hashlib.sha256(arxeio_opsis(ap.arxeio).read_bytes()).hexdigest()


def test_gamma_xoris_toixo_menei_me_aitia(tmp_path: Path) -> None:
    g, _ = _ena(tmp_path, GAMMA)
    assert g["prin"]["akra"][0]["keno_m"] is None
    assert g["energeia"] == "paraleipsi"
    assert g["aities"] == ["ELEFTHERO-MAKRIA"]
    assert g["meta"]["evrimata"] == ["KAG-ORTH-ELEFTHERO"]


def test_skelos_pou_akoumpa_den_einai_eleythero(tmp_path: Path) -> None:
    gamma = [GAMMA[0], (1.05, 1.0, 0.95, 2.0, 1.05, 1.0)]
    (tmp_path / "a").mkdir()
    g, _ = _ena(tmp_path / "a", gamma, toixos=True)
    assert g["prin"]["evrimata"] == []
    gamma_mesa = [GAMMA[0], (1.05, 1.0, 0.95, 2.1, 1.05, 1.0)]  # μπαίνει στον τοίχο
    (tmp_path / "b").mkdir()
    g2, _ = _ena(tmp_path / "b", gamma_mesa, toixos=True)
    assert "KAG-ORTH-ELEFTHERO" not in g2["prin"]["evrimata"]


def test_vasi_konta_stin_akri_metakineitai(tmp_path: Path) -> None:
    g, ap = _ena(tmp_path, [(1.0, 1.93, 0.0, 1.05, 1.98, 1.0)])
    assert g["prin"]["evrimata"] == ["KAG-ORTH-AKRI"]
    assert g["prin"]["apostasi_akris_m"] == pytest.approx(0.02)
    dx, dy = g["allages"]["metakinisi_m"]
    assert dx == pytest.approx(0.0, abs=1e-3)
    assert dy == pytest.approx(-0.081, abs=2e-3)
    assert g["meta"]["evrimata"] == []
    assert g["meta"]["apostasi_akris_m"] >= 0.10
    assert _korifes_neou(ap.arxeio)[:, 1].max() == pytest.approx(1.899, abs=2e-3)


def test_vasi_konta_stin_akri_xoris_metakinisi(tmp_path: Path) -> None:
    g, _ = _ena(tmp_path, [(1.0, 1.93, 0.0, 1.05, 1.98, 1.0)], metakinisi=False)
    assert g["energeia"] == "paraleipsi"
    assert g["aities"] == ["AKRI-XORIS-METAKINISI"]


def test_metakinisi_pou_xorizei_apo_tin_koupasti_den_ginetai(tmp_path: Path) -> None:
    """Κουπαστή κατά x στην άκρη, στο ίδιο faceset: ο ορθοστάτης δεν φεύγει μόνος του προς τα μέσα (θα ξεκολλούσε)."""
    g, ap = _ena(tmp_path, [(1.0, 1.93, 0.0, 1.05, 1.98, 1.0), (0.0, 1.93, 1.0, 3.0, 1.98, 1.05)])
    assert g["prin"]["evrimata"] == ["KAG-ORTH-AKRI"]
    assert g["energeia"] == "paraleipsi"
    assert g["aities"] == ["AKRI-APOSYNDESI"]
    assert "metakinisi_m" not in g["allages"]
    assert _korifes_neou(ap.arxeio)[:, 1].max() == pytest.approx(1.98)
    # κουπαστή κάθετα στην άκρη (κατά y): μετά τη μετακίνηση ο ορθοστάτης μένει κάτω από αυτή → μετακινείται
    (tmp_path / "b").mkdir()
    g2, _ = _ena(tmp_path / "b", [(1.0, 1.93, 0.0, 1.05, 1.98, 1.0), (1.0, 0.0, 1.0, 1.05, 1.99, 1.05)])
    assert g2["aities"] == []
    assert g2["allages"]["metakinisi_m"][1] == pytest.approx(-0.081, abs=2e-3)
    assert g2["meta"]["evrimata"] == []


def test_vasi_poli_makria_den_metakineitai(tmp_path: Path) -> None:
    g, _ = _ena(tmp_path, [(1.0, 1.93, 0.0, 1.05, 1.98, 1.0)], akri=0.45)
    assert g["aities"] == ["AKRI-MAKRIA"]


def test_gamma_olokliro_sfalma_tou_180(tmp_path: Path) -> None:
    """Και τα τρία μαζί: η πάνω άκρη στην οροφή, ελεύθερο σκέλος, βάση στην άκρη — σε χιλιοστά."""
    # + κάτω ράβδος του ίδιου κάγκελου με κενό 5 εκ. από το δάπεδο, που δεν ακουμπά τον ορθοστάτη
    eis = ftiaxe(tmp_path, {"K1": [*GAMMA_180, (-0.9, 1.0, 0.05, 0.9, 1.04, 0.09)]}, toixos=True, mm=True)
    ap = orthostates(eis, tmp_path / "neo.ifc")
    g = ap.anafora["orthostates"][0]
    assert g["prin"]["evrimata"] == ["KAG-ORTH-DIAPERASI", "KAG-ORTH-ELEFTHERO", "KAG-ORTH-AKRI"]
    assert set(g["allages"]) == {"metakinisi_m", "kopsimo_m", "kopsimo_sto", "epektasi_m"}
    assert g["allages"]["kopsimo_sto"] == "koupasti"
    assert g["meta"]["evrimata"] == []
    assert g["meta"]["zmax_m"] == pytest.approx(1.05)  # πάνω παρειά του οριζόντιου σκέλους, όχι η οροφή (3,0)
    assert ap.anafora["elegxos_kag01"] and all(not e["meta"] for e in ap.anafora["elegxos_kag01"].values())
    assert ap.anafora["synopsi"] == {
        "orthostates": 1,
        "me_sfalma_prin": 1,
        "me_sfalma_meta": 0,
        "diorthothikan": 1,
        "aities": {},
        "parakampsi": 0,
    }


def test_global_id_kai_agnosto(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": [(1.0, 1.0, 0.0, 1.05, 1.05, 3.08)], "K2": [(3.0, 1.0, 0.0, 3.05, 1.05, 3.08)]})
    gid = ifcopenshell.guid.compress(hashlib.md5(b"K2").hexdigest())
    ap = orthostates(eis, tmp_path / "neo.ifc", global_ids=[gid])
    assert [g["global_id"] for g in ap.anafora["orthostates"]] == [gid]
    assert ap.anafora["global_ids"] == [gid]
    with pytest.raises(ValueError, match="δεν βρέθηκε"):
        orthostates(eis, tmp_path / "neo2.ifc", global_ids=["0000000000000000000000"])


def test_mapped_parakampsi(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": ORTHOS}, mapped=True)
    ap = orthostates(eis, tmp_path / "neo.ifc")
    assert ap.anafora["orthostates"] == []
    assert ap.anafora["parakampsi"][0]["aitia"] == "MAPPED"


def test_aitimata_exodou(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": ORTHOS})
    with pytest.raises(ValueError, match="ίδιο αρχείο"):
        orthostates(eis, eis)
    with pytest.raises(ValueError, match="public"):
        orthostates(eis, tmp_path / "public" / "neo.ifc")
    with pytest.raises(FileNotFoundError):
        orthostates(tmp_path / "den.ifc", tmp_path / "neo.ifc")
    with pytest.raises(ValueError, match="απόσταση"):
        orthostates(eis, tmp_path / "neo.ifc", akri=0.9)
    orthostates(eis, tmp_path / "neo.ifc")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        orthostates(eis, tmp_path / "neo.ifc")
    orthostates(eis, tmp_path / "neo.ifc", antikatastasi=True)


def test_kathorismeni_exodos(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": GAMMA_180}, toixos=True)
    a = orthostates(eis, tmp_path / "a.ifc")
    b = orthostates(eis, tmp_path / "b.ifc")
    assert (tmp_path / "a.ifc").read_bytes() == (tmp_path / "b.ifc").read_bytes()
    assert arxeio_opsis(tmp_path / "a.ifc").read_bytes() == arxeio_opsis(tmp_path / "b.ifc").read_bytes()
    a.anafora["exodos"]["arxeio"] = b.anafora["exodos"]["arxeio"]
    a.anafora["opsi"]["arxeio"] = b.anafora["opsi"]["arxeio"]
    assert a.periexomeno == b.periexomeno


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = ftiaxe(tmp_path, {"K1": ME_KOUPASTI})
    neo = tmp_path / "neo.ifc"
    assert main(["kagkela-orthostates", str(eis), str(neo)]) == 0
    anafora = json.loads(arxeio_anaforas(neo).read_text(encoding="utf-8"))
    assert anafora["synopsi"]["diorthothikan"] == 1
    out = capsys.readouterr().out
    assert "διορθώθηκαν: 1" in out
    assert main(["kagkela-orthostates", str(eis), str(neo)]) == 2
    assert main(["kagkela-orthostates", str(eis), str(neo), "--force", "--akri", "0.12", "--xoris-metakinisi"]) == 0
    assert main(["kagkela-orthostates", str(eis), str(neo), "--force", "--os-tin-plaka"]) == 0
    assert json.loads(arxeio_anaforas(neo).read_text(encoding="utf-8"))["oria"]["kopsimo"] == "plaka"
    oxi_ifc = tmp_path / "oxi.ifc"
    oxi_ifc.write_text("δεν είναι IFC", encoding="utf-8")
    capsys.readouterr()
    assert main(["kagkela-orthostates", str(oxi_ifc), str(tmp_path / "n2.ifc")]) == 2  # όχι traceback
    assert "✗ kagkela-orthostates" in capsys.readouterr().err
