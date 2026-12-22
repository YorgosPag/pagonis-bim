"""ΚΑΓ-01 διόρθωση: κάτω ράβδος με καθαρό κενό 2–10 εκ. (στόχος 4 εκ.), σε νέο IFC
(συνθετικό μοντέλο, mesh όπως από το C4D)."""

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
from pagonis_bim.kagkela import elegxos
from pagonis_bim.kagkela.diorthosi import diorthosi

Kouti = tuple[float, float, float, float, float, float]

_TRIGONA = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def kagkelo(*, z_kato: float = 0.03, z_panw: float = 1.08, endiamesi: float | None = None) -> list[Kouti]:
    """Κουπαστή 4×5 εκ., κάτω ράβδος 2×3 εκ. από z_kato, κάγκελα 12 χιλ. ανά 10 εκ. πάνω στην κάτω ράβδο."""
    y = 1.95
    koutia: list[Kouti] = [
        (0.0, y - 0.02, z_panw - 0.05, 3.0, y + 0.02, z_panw),
        (0.0, y - 0.01, z_kato, 3.0, y + 0.01, z_kato + 0.03),
    ]
    x = 0.05
    while x + 0.012 <= 2.96:
        koutia.append((x, y - 0.006, z_kato + 0.03, x + 0.012, y + 0.006, z_panw - 0.05))
        x += 0.10
    if endiamesi is not None:
        koutia.append((0.0, y - 0.01, endiamesi, 3.0, y + 0.01, endiamesi + 0.03))
    return koutia


def ftiaxe(
    diadromi: Path,
    kagkela: dict[str, list[Kouti]],
    *,
    eidos: str = "GUARDRAIL",
    marmaro: bool = True,
    mm: bool = False,
    thesi: tuple[float, float, float] = (0.0, 0.0, 0.0),
    gyrismeno: bool = False,
    marmara: list[Kouti] | None = None,
    onoma: str = "kagkela.ifc",
) -> Path:
    """Πλάκα, μάρμαρο ποδιάς (πάνω στο +0,03) και κάγκελα, το καθένα ένα IfcTriangulatedFaceSet."""
    kl = 1000.0 if mm else 1.0
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KAG")
    if mm:
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    else:
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for i, e in enumerate(f.by_type("IfcRoot")):
        e.GlobalId = ifcopenshell.guid.compress(f"{i:032x}")

    def stoixeio(klasi: str, onoma_: str, koutia: list[Kouti], arxi: tuple[float, float, float], **kw: Any) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma_, **kw)
        e.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma_.encode()).hexdigest())
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        m = np.eye(4)
        m[:3, 3] = np.asarray(arxi) * kl
        if gyrismeno and klasi == "IfcRailing":
            m[:3, :3] = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]  # τοπικός z οριζόντιος
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m, is_si=False)
        v: list[tuple[float, float, float]] = []
        tri: list[tuple[int, int, int]] = []
        for k in koutia:
            b = len(v)
            v.extend(tuple((c - a) * kl for c, a in zip(p, arxi, strict=True)) for p in _korifes(k))  # type: ignore[misc]
            tri.extend((b + x + 1, b + y + 1, b + z + 1) for x, y, z in _TRIGONA)
        fs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
            Closed=True,
            CoordIndex=tri,
        )
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    stoixeio("IfcSlab", "Plaka", [(-1.0, -1.0, -0.2, 5.0, 2.0, 0.0)], (0.0, 0.0, 0.0), predefined_type="FLOOR")
    if marmaro:
        mar = [(-1.0, 1.85, 0.0, 5.0, 2.0, 0.03), *(marmara or [])]
        stoixeio("IfcCovering", "Marmaro", mar, (0.0, 0.0, 0.0), predefined_type="COPING")
    for onoma_, koutia in kagkela.items():
        stoixeio("IfcRailing", onoma_, koutia, thesi, predefined_type=eidos)
    f.header.file_name.time_stamp = "2026-12-20T00:00:00"
    p = diadromi / onoma
    f.write(str(p))
    return p


def _ena(tmp_path: Path, koutia: list[Kouti], **kw: Any) -> tuple[dict[str, Any], Path]:
    eis = ftiaxe(tmp_path, {"K1": koutia}, **kw)
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    assert len(ap.anafora["kagkela"]) == 1
    g: dict[str, Any] = ap.anafora["kagkela"][0]
    return g, ap.arxeio


def test_kato_ravdos_sto_marmaro_anevainei_2_5_ek(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo()})
    prin = elegxos(eis).dedomena["kagkela"][0]
    assert prin["kato_keno_min_m"] == pytest.approx(0.0)
    sha_prin = hashlib.sha256(eis.read_bytes()).hexdigest()
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    assert hashlib.sha256(eis.read_bytes()).hexdigest() == sha_prin  # η είσοδος δεν αλλάζει
    g = ap.anafora["kagkela"][0]
    assert g["energeia"] == "diorthothike"
    assert g["keno_prin_m"] == pytest.approx(0.0)
    assert g["dz_m"] == pytest.approx(0.04)
    assert g["keno_meta_m"] == pytest.approx(0.04)
    assert g["kato_ravdos_z_meta_m"] == pytest.approx(0.07)
    meta = elegxos(ap.arxeio).dedomena["kagkela"][0]
    assert meta["kato_keno_min_m"] == pytest.approx(0.04)
    assert meta["ypsos_m"] == pytest.approx(prin["ypsos_m"])  # κουπαστή και ύψος ίδια (Κ-060)
    assert "KAG-KATO-AKOUMPA" not in {e["kodikos"] for e in meta["evrimata"]}
    # μέρη: κουπαστή, κάτω ράβδος, κάγκελα (κοντύτερα κατά 2,5 εκ.)
    eidi = [m["eidos"] for m in g["meri"]]
    assert eidi.count("HANDRAIL") == 1 and eidi.count("BOTTOMRAIL") == 1
    assert eidi.count("BALUSTER") == len(g["meri"]) - 2
    kagk = [m for m in g["meri"] if m["eidos"] == "BALUSTER"]
    assert all(m["allagi"] == "kato_akri" and m["ypsos_meta_m"] == pytest.approx(0.93) for m in kagk)
    f = ifcopenshell.open(str(ap.arxeio))
    r = f.by_type("IfcRailing")[0]
    assert r.GlobalId == g["global_id"] and r.Representation is None
    meri = r.IsDecomposedBy[0].RelatedObjects
    assert {m.GlobalId for m in meri} == {m["global_id"] for m in g["meri"]}
    assert all(m.is_a("IfcMember") for m in meri)
    assert ap.anafora["eisodos"]["sha256"] == sha_prin
    assert ap.anafora["exodos"]["sha256"] == hashlib.sha256(ap.arxeio.read_bytes()).hexdigest()


def test_ntetermistiko(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo(), "K2": kagkelo(z_kato=0.15)})
    a = diorthosi(eis, tmp_path / "a.ifc")
    b = diorthosi(eis, tmp_path / "b.ifc")
    assert (tmp_path / "a.ifc").read_bytes() == (tmp_path / "b.ifc").read_bytes()
    da, db = dict(a.anafora), dict(b.anafora)
    da.pop("exodos"), db.pop("exodos")
    assert da == db
    # ίδια GlobalId μερών και με άλλη τιμή κενού
    c = diorthosi(eis, tmp_path / "c.ifc", keno=0.02)
    ids = [[m["global_id"] for m in g["meri"]] for g in a.anafora["kagkela"]]
    assert ids == [[m["global_id"] for m in g["meri"]] for g in c.anafora["kagkela"]]
    # δεύτερο πέρασμα: τα κάγκελα είναι ήδη σε μέρη
    d = diorthosi(tmp_path / "a.ifc", tmp_path / "d.ifc")
    assert d.anafora["synopsi"]["paraleipsi"] == {"MERI": 2}


def test_megalo_keno_katevainei(tmp_path: Path) -> None:
    g, _ = _ena(tmp_path, kagkelo(z_kato=0.20))
    assert g["energeia"] == "diorthothike"
    assert g["keno_prin_m"] == pytest.approx(0.17)
    assert g["dz_m"] == pytest.approx(-0.13)
    assert g["keno_meta_m"] == pytest.approx(0.04)
    kagk = [m for m in g["meri"] if m["eidos"] == "BALUSTER"]
    assert all(m["ypsos_meta_m"] == pytest.approx(0.93) for m in kagk)


def test_entos_orion_xoris_allagi(tmp_path: Path) -> None:
    g, neo = _ena(tmp_path, kagkelo(z_kato=0.055))
    assert (g["energeia"], g["aitia"]) == ("entos", "ENTOS")
    assert g["meri"] == []
    assert ifcopenshell.open(str(neo)).by_type("IfcMember") == ()


@pytest.mark.parametrize(
    ("koutia", "kw", "aitia"),
    [
        (kagkelo(), {"eidos": "HANDRAIL"}, "KOUPASTI"),
        ([(0.0, 1.94, 0.03, 3.0, 1.96, 1.08)], {}, "ENIAIO"),
        (kagkelo(), {"marmaro": False, "thesi": (0.0, 0.0, 1.0)}, "XORIS-EPIFANEIA"),
        (kagkelo(endiamesi=0.075), {}, "SYGKROUSI"),
        (kagkelo(), {"gyrismeno": True}, "OXI-KATAKORYFO"),
    ],
)
def test_parakampsi(tmp_path: Path, koutia: list[Kouti], kw: dict[str, Any], aitia: str) -> None:
    if "thesi" in kw:  # κάγκελο ψηλά, χωρίς τίποτα από κάτω σε 0,50
        koutia = [(a, b, c + 1.0, d, e, z + 1.0) for a, b, c, d, e, z in koutia]
    g, neo = _ena(tmp_path, koutia, **kw)
    assert (g["energeia"], g["aitia"]) == ("paraleipsi", aitia)
    assert ifcopenshell.open(str(neo)).by_type("IfcMember") == ()


def test_xiliosta_kai_metakinimeni_thesi(tmp_path: Path) -> None:
    g, _ = _ena(tmp_path, kagkelo(), mm=True, thesi=(1.0, 1.95, 0.03))
    assert g["energeia"] == "diorthothike"
    assert g["keno_meta_m"] == pytest.approx(0.04)
    assert g["dz_m"] == pytest.approx(0.04)


def test_oxi_epikalypsi_eisodou_kai_oria(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo()})
    with pytest.raises(ValueError, match="νέο αρχείο"):
        diorthosi(eis, eis)
    with pytest.raises(ValueError, match="κενό"):
        diorthosi(eis, tmp_path / "neo.ifc", keno=0.15)
    with pytest.raises(FileNotFoundError):
        diorthosi(tmp_path / "den_yparxei.ifc", tmp_path / "neo.ifc")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo()})
    assert main(["kagkela-keno", str(eis), str(tmp_path / "neo.ifc")]) == 0
    anafora = json.loads((tmp_path / "neo.ifc.kagkela_keno.json").read_text(encoding="utf-8"))
    assert anafora["synopsi"]["diorthothikan"] == 1
    assert "διορθώθηκαν 1" in capsys.readouterr().out
    assert main(["kagkela-keno", str(eis), str(eis)]) == 2


def kagkelo_y(*, z_kato: float = 0.03, z_panw: float = 1.08, orthostatis: bool = True) -> list[Kouti]:
    """Δεύτερο κάγκελο κατά y (x = 2,98), που φτάνει ως το y = 1,97: τα πλαίσια επικαλύπτονται στη γωνία."""
    x = 2.98
    koutia: list[Kouti] = [
        (x - 0.02, 0.0, z_panw - 0.05, x + 0.02, 1.97, z_panw),
        (x - 0.01, 0.0, z_kato, x + 0.01, 1.97, z_kato + 0.03),
    ]
    y = 0.05
    while y + 0.012 <= 1.86:
        koutia.append((x - 0.006, y, z_kato + 0.03, x + 0.006, y + 0.012, z_panw - 0.05))
        y += 0.10
    if orthostatis:
        koutia.append(GONIAKOS)
    return koutia


GONIAKOS: Kouti = (2.962, 1.932, 0.06, 2.998, 1.968, 1.03)  # ορθοστάτης 3,6×3,6 εκ. στη γωνία
MARMARO_Y: list[Kouti] = [(2.9, -1.0, 0.0, 3.05, 1.85, 0.03)]


def _kouti_meta(f: Any, gid: str) -> Any:
    """Κάλυμμα κάτοψης (shapely) της γεωμετρίας ενός μέρους στο νέο αρχείο (συντεταγμένες κόσμου, μέτρα)."""
    from shapely.geometry import MultiPoint

    e = f.by_guid(gid)
    v, _ = elegxos_plegmata(f, [e])[e.id()]
    return MultiPoint([tuple(x) for x in np.round(v[:, :2], 6)]).convex_hull, float(v[:, 0].max())


def elegxos_plegmata(f: Any, stoixeia: list[Any]) -> Any:
    from pagonis_bim.plegma import plegmata as _plegmata

    return _plegmata(f, stoixeia)


def test_gonia_falt_kai_koinos_orthostatis(tmp_path: Path) -> None:
    """ΚΑΤ-01 #151: δύο κάγκελα σε Γ, με επικάλυψη στη γωνία → φάλτσα 45°, ένας ορθοστάτης, κενό 2,5 εκ."""
    k1 = [*kagkelo(), GONIAKOS]
    eis = ftiaxe(tmp_path, {"K1": k1, "K2": kagkelo_y()}, marmara=MARMARO_Y)
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    a = ap.anafora
    assert a["synopsi"]["gonies"] == 1 and a["synopsi"]["diorthothikan"] == 2
    gonia = a["gonies"][0]
    g1, g2 = sorted(a["kagkela"], key=lambda g: g["onoma"])
    assert gonia["kagkela"] == [g1["global_id"], g2["global_id"]] or gonia["kagkela"] == [
        g2["global_id"],
        g1["global_id"],
    ]
    assert gonia["energeia"] == "fali" and gonia["gonia_deg"] == pytest.approx(90.0)
    assert gonia["simeio_m"] == pytest.approx([2.98, 1.95])
    assert sorted((r["a"], r["b"]) for r in gonia["ravdoi"]) == [("BOTTOMRAIL", "BOTTOMRAIL"), ("HANDRAIL", "HANDRAIL")]
    assert all(r["skali_m"] == pytest.approx(0.0) for r in gonia["ravdoi"])
    assert gonia["koinoi_orthostates"] == ["POST"]
    # μόνο ένας ορθοστάτης στη γωνία, και των δύο το κενό 2,5 εκ.
    posts = [m for g in (g1, g2) for m in g["meri"] if m["eidos"] == "POST"]
    assert len(posts) == 1
    assert g1["keno_meta_m"] == pytest.approx(0.04) and g2["keno_meta_m"] == pytest.approx(0.04)
    # οι ράβδοι δεν επικαλύπτονται πια και κλείνουν τη γωνία (εξωτερική ακμή στο 3,00)
    f = ifcopenshell.open(str(ap.arxeio))
    for eidos in ("HANDRAIL", "BOTTOMRAIL"):
        (m1,) = [m for m in g1["meri"] if m["eidos"] == eidos]
        (m2,) = [m for m in g2["meri"] if m["eidos"] == eidos]
        assert "fali" in m1["allagi"] and "fali" in m2["allagi"]
        k1_, x1 = _kouti_meta(f, m1["global_id"])
        k2_, _ = _kouti_meta(f, m2["global_id"])
        assert k1_.intersection(k2_).area == pytest.approx(0.0, abs=1e-9)
        assert k1_.distance(k2_) == pytest.approx(0.0, abs=1e-9)
        assert x1 == pytest.approx(3.0 if eidos == "HANDRAIL" else 2.99)
        assert k1_.union(k2_).convex_hull.area >= k1_.area + k2_.area - 1e-9


def test_gonia_entos_orion_ginetai_meri(tmp_path: Path) -> None:
    """Κάγκελα με σωστό κενό: χωρίζονται σε μέρη μόνο για τη γωνία, χωρίς μετακίνηση."""
    eis = ftiaxe(
        tmp_path, {"K1": kagkelo(z_kato=0.055), "K2": kagkelo_y(z_kato=0.055, orthostatis=False)}, marmara=MARMARO_Y
    )
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    s = ap.anafora["synopsi"]
    assert s["gonies"] == 1 and s["mono_gonia"] == 2 and s["entos"] == 0 and s["diorthothikan"] == 0
    for g in ap.anafora["kagkela"]:
        if g["energeia"] == "gonia":
            assert g["dz_m"] == 0.0 and g["keno_meta_m"] == pytest.approx(0.025)
            assert g["kato_ravdos_z_meta_m"] == g["kato_ravdos_z_prin_m"]


def test_plirosi_einai_ifcplate(tmp_path: Path) -> None:
    """ΚΑΤ-01 #151: γυαλί / λαμαρίνα ανάμεσα στις ράβδους → IfcPlate μέσα στην ομάδα του IfcRailing."""
    y = 1.95
    koutia = [*kagkelo()[:2], (0.1, y - 0.005, 0.06, 2.0, y + 0.005, 1.03)]
    g, neo = _ena(tmp_path, koutia)
    assert g["energeia"] == "diorthothike"
    (pl,) = [m for m in g["meri"] if m["eidos"] == "INFILL"]
    assert pl["allagi"] == "kato_akri"
    f = ifcopenshell.open(str(neo))
    e = f.by_guid(pl["global_id"])
    assert e.is_a("IfcPlate") and e.PredefinedType == "USERDEFINED" and e.ObjectType == "INFILL"
    assert e.Decomposes[0].RelatingObject.is_a("IfcRailing")


@pytest.mark.parametrize("z_kato", [0.03, 0.20])
def test_meta_ti_diorthosi_o_elegxos_den_vgazei_kato_evrima(tmp_path: Path, z_kato: float) -> None:
    """Κοινές σταθερές κενού: ό,τι διορθώνεται δεν βγάζει πια εύρημα κάτω κενού στον έλεγχο."""
    g, neo = _ena(tmp_path, kagkelo(z_kato=z_kato))
    assert g["energeia"] == "diorthothike"
    meta = elegxos(neo).dedomena["kagkela"][0]
    assert not [e for e in meta["evrimata"] if e["kodikos"].startswith("KAG-KATO")]


def test_exodos_oxi_kato_apo_public(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo()})
    with pytest.raises(ValueError, match="public"):
        diorthosi(eis, tmp_path / "public" / "neo.ifc")
    with pytest.raises(ValueError, match="public"):
        diorthosi(eis, tmp_path / "Public" / "neo.ifc", antikatastasi=True)
    assert not (tmp_path / "public").exists()


def test_exodos_samefile_me_tin_eisodo(tmp_path: Path) -> None:
    """Άλλη διαδρομή προς το ίδιο αρχείο (hard link): το IFC εισόδου δεν γράφεται ποτέ, ούτε με --force."""
    eis = ftiaxe(tmp_path, {"K1": kagkelo()})
    sha_prin = hashlib.sha256(eis.read_bytes()).hexdigest()
    syndesmos = tmp_path / "allo_onoma.ifc"
    try:
        syndesmos.hardlink_to(eis)
    except OSError:  # pragma: no cover - σύστημα αρχείων χωρίς hard links
        pytest.skip("χωρίς hard links")
    with pytest.raises(ValueError, match="νέο αρχείο"):
        diorthosi(eis, syndesmos, antikatastasi=True)
    with pytest.raises(ValueError, match="νέο αρχείο"):
        diorthosi(eis, tmp_path / "." / eis.name, antikatastasi=True)
    assert hashlib.sha256(eis.read_bytes()).hexdigest() == sha_prin


def test_exodos_i_anafora_yparxei_idi_xoris_force(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo()})
    neo = tmp_path / "neo.ifc"
    neo.write_bytes(b"palio")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        diorthosi(eis, neo)
    assert neo.read_bytes() == b"palio"
    assert main(["kagkela-keno", str(eis), str(neo)]) == 2
    assert "--force" in capsys.readouterr().err
    assert neo.read_bytes() == b"palio"
    # μόνο η αναφορά υπάρχει
    neo2 = tmp_path / "neo2.ifc"
    (tmp_path / "neo2.ifc.kagkela_keno.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        diorthosi(eis, neo2)
    assert not neo2.exists()
    # με --force γράφονται και τα δύο
    assert main(["kagkela-keno", str(eis), str(neo), "--force"]) == 0
    assert neo.read_bytes() != b"palio"
    anafora = json.loads((tmp_path / "neo.ifc.kagkela_keno.json").read_text(encoding="utf-8"))
    assert anafora["synopsi"]["diorthothikan"] == 1


def test_meta_ti_diorthosi_kai_sti_gonia_kanena_kato_evrima(tmp_path: Path) -> None:
    """Και τα κάγκελα που διορθώθηκαν μαζί με φάλτσα γωνία δεν βγάζουν KAG-KATO-* στον έλεγχο."""
    eis = ftiaxe(tmp_path, {"K1": kagkelo(), "K2": kagkelo_y()})
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    assert ap.anafora["synopsi"]["gonies"] == 1
    assert {g["energeia"] for g in ap.anafora["kagkela"]} <= {"diorthothike", "gonia"}
    assert ap.anafora["synopsi"]["diorthothikan"] >= 1
    for g in elegxos(ap.arxeio).dedomena["kagkela"]:
        assert not [e for e in g["evrimata"] if e["kodikos"].startswith("KAG-KATO")], g["global_id"]


def test_ola_se_meri_xoris_gonia_kai_entos_orion(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo(z_kato=0.055)})
    ap = diorthosi(eis, tmp_path / "neo.ifc", ola_se_meri=True)
    g = ap.anafora["kagkela"][0]
    assert (g["energeia"], g["dz_m"]) == ("meri", 0.0)
    assert g["keno_meta_m"] == pytest.approx(0.025, abs=1e-3)
    assert ap.anafora["synopsi"]["mono_meri"] == 1
    f = ifcopenshell.open(str(ap.arxeio))
    r = f.by_type("IfcRailing")[0]
    assert r.Representation is None
    assert len(f.by_type("IfcMember")) >= 2
    rel = [x for x in f.by_type("IfcRelAggregates") if x.RelatingObject == r]
    assert len(rel) == 1
    assert len(rel[0].RelatedObjects) == len(f.by_type("IfcMember")) + len(f.by_type("IfcPlate"))


def test_kagkela_keno_xoris_simaia_den_allazei(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo(z_kato=0.055)})
    ap = diorthosi(eis, tmp_path / "a.ifc")
    assert ap.anafora["kagkela"][0]["energeia"] == "entos"
    assert "mono_meri" not in ap.anafora["synopsi"]
    assert ifcopenshell.open(str(ap.arxeio)).by_type("IfcMember") == ()
    b = diorthosi(eis, tmp_path / "b.ifc", ola_se_meri=False)
    assert b.anafora["kagkela"] == ap.anafora["kagkela"]


def test_ola_se_meri_diorthonei_kai_to_lathos_keno(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo()})
    g = diorthosi(eis, tmp_path / "neo.ifc", ola_se_meri=True).anafora["kagkela"][0]
    assert g["energeia"] == "diorthothike"


def test_ola_se_meri_ntetermistiko_kai_deftero_perasma(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo(z_kato=0.055)})
    a = diorthosi(eis, tmp_path / "a.ifc", ola_se_meri=True)
    b = diorthosi(eis, tmp_path / "b.ifc", ola_se_meri=True)
    ga = ifcopenshell.open(str(a.arxeio))
    gb = ifcopenshell.open(str(b.arxeio))
    assert sorted(m.GlobalId for m in ga.by_type("IfcMember")) == sorted(m.GlobalId for m in gb.by_type("IfcMember"))
    c = diorthosi(a.arxeio, tmp_path / "c.ifc", ola_se_meri=True)
    assert c.anafora["kagkela"][0]["energeia"] == "paraleipsi"
    assert c.anafora["kagkela"][0]["aitia"] == "MERI"


def test_cli_kagkela_meri(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo(z_kato=0.055)})
    assert main(["kagkela-meri", str(eis), str(tmp_path / "neo.ifc")]) == 0
    assert "σε μέρη χωρίς μετακίνηση 1" in capsys.readouterr().out
    anafora = json.loads((tmp_path / "neo.ifc.kagkela_keno.json").read_text(encoding="utf-8"))
    assert anafora["oria"]["ola_se_meri"] is True
    assert main(["kagkela-meri", str(eis), str(tmp_path / "neo.ifc")]) == 2
    assert main(["kagkela-meri", str(eis), str(eis)]) == 2
    assert main(["kagkela-meri", str(eis), str(tmp_path / "public" / "x.ifc")]) == 2


def kagkelo_gamma() -> list[Kouti]:
    """Κάγκελο με κάτω ράβδο σε σχήμα Γ (δύο σκέλη που ακουμπούν, μία κορυφή κοινή)."""
    k = kagkelo(z_kato=0.055)
    k[1] = (0.0, 1.94, 0.055, 2.0, 1.96, 0.085)
    k.append((2.0, 1.0, 0.055, 2.02, 1.96, 0.085))
    return k


def test_kampti_ravdos_G_kovetai_se_dyo_skeli(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo_gamma()})
    ap = diorthosi(eis, tmp_path / "neo.ifc", ola_se_meri=True)
    g = ap.anafora["kagkela"][0]
    assert "anafores" not in g  # κόπηκε: δεν μένει καμπτή ράβδος
    f = ifcopenshell.open(str(ap.arxeio))
    kato = [m for m in f.by_type("IfcMember") if m.ObjectType == "BOTTOMRAIL"]
    assert len(kato) == 2  # και τα δύο σκέλη είναι η κάτω ράβδος
    # ευθύ κάγκελο: κανένα κλειδί anafores
    eu = ftiaxe(tmp_path, {"K1": kagkelo(z_kato=0.055)}, onoma="eu.ifc")
    assert "anafores" not in diorthosi(eu, tmp_path / "eu_neo.ifc").anafora["kagkela"][0]


def _prisma(poly: Any, z0: float, z1: float) -> list[Kouti]:  # pragma: no cover - βοηθητικό
    raise NotImplementedError


def _kagkelo_polygramm(kor: list[tuple[float, float]], platos: float = 0.02, z: float = 0.055) -> Any:
    """Κάγκελο με κάτω ράβδο = πρίσμα από την κάτοψη της πολυγραμμής `kor` (μίτρα στις γωνίες)."""
    from shapely import LineString
    from shapely.geometry.polygon import orient

    return orient(LineString(kor).buffer(platos / 2, cap_style="flat", join_style="mitre", mitre_limit=10.0), 1.0), z


def _ftiaxe_prisma(tmp_path: Path, poly: Any, z: float, *, onoma: str = "prisma.ifc", eis_mm: bool = False) -> Path:
    """Όπως `ftiaxe`, αλλά η κάτω ράβδος είναι ένα κλειστό πρίσμα με τυχαία κάτοψη (όχι κουτί)."""
    p = ftiaxe(tmp_path, {"K1": kagkelo(z_kato=z)[:1] + kagkelo(z_kato=z)[2:]}, onoma=onoma)
    f = ifcopenshell.open(str(p))
    r = f.by_type("IfcRailing")[0]
    fs = r.Representation.Representations[0].Items[0]
    v = [tuple(c) for c in fs.Coordinates.CoordList]
    tri = [tuple(t) for t in fs.CoordIndex]
    pts = list(poly.exterior.coords)[:-1]
    m = len(pts)
    b = len(v)
    v += [(x, y, z) for x, y in pts] + [(x, y, z + 0.03) for x, y in pts]
    from shapely import constrained_delaunay_triangles

    idx = {(round(x, 9), round(y, 9)): i for i, (x, y) in enumerate(pts)}
    for t in constrained_delaunay_triangles(poly).geoms:
        a_, b_, c_ = (idx[(round(x, 9), round(y, 9))] for x, y in list(t.exterior.coords)[:3])
        tri.append((b + m + a_ + 1, b + m + b_ + 1, b + m + c_ + 1))
        tri.append((b + a_ + 1, b + c_ + 1, b + b_ + 1))
    for i in range(m):
        j = (i + 1) % m
        tri.append((b + i + 1, b + j + 1, b + m + j + 1))
        tri.append((b + i + 1, b + m + j + 1, b + m + i + 1))
    fs.Coordinates.CoordList = v
    fs.CoordIndex = tri
    q = tmp_path / ("_" + onoma)
    f.write(str(q))
    return q


@pytest.mark.parametrize("gonia_deg", [90, 120, 60])
def test_kampti_ravdos_G_kovetai_sti_dixotomo(tmp_path: Path, gonia_deg: int) -> None:
    # εσωτερική γωνία gonia_deg ανάμεσα στα σκέλη
    th = np.radians(180 - gonia_deg)
    kor = [(0.0, 1.95), (1.0, 1.95), (1.0 + 0.8 * np.cos(th), 1.95 - 0.8 * np.sin(th))]
    poly, z = _kagkelo_polygramm(kor)
    eis = _ftiaxe_prisma(tmp_path, poly, z)
    ap = diorthosi(eis, tmp_path / "neo.ifc", ola_se_meri=True)
    g = ap.anafora["kagkela"][0]
    assert "anafores" not in g, g
    f = ifcopenshell.open(str(ap.arxeio))
    kato = [m for m in f.by_type("IfcMember") if m.ObjectType == "BOTTOMRAIL"]
    assert len(kato) == 2
    ogkoi = []
    for mm in kato:
        fs = mm.Representation.Representations[0].Items[0]
        assert fs.Closed
        v = np.asarray(fs.Coordinates.CoordList)
        t = np.asarray(fs.CoordIndex) - 1
        pp = v[t]
        ogkoi.append(abs(float(np.einsum("ij,ij->i", pp[:, 0], np.cross(pp[:, 1], pp[:, 2])).sum()) / 6.0))
    assert sum(ogkoi) == pytest.approx(poly.area * 0.03, abs=1e-6)
    # κανένας από τους δύο δεν μπαίνει μέσα στον άλλον (κοινή πλευρά μόνο)
    from shapely import Polygon

    ka = [
        Polygon(np.asarray(m.Representation.Representations[0].Items[0].Coordinates.CoordList)[:, :2]).convex_hull
        for m in kato
    ]
    assert ka[0].intersection(ka[1]).area < 1e-6


def test_kampti_ravdos_P_dyo_gonies(tmp_path: Path) -> None:
    poly, z = _kagkelo_polygramm([(0.0, 1.5), (0.0, 1.95), (1.0, 1.95), (1.0, 1.5)])
    eis = _ftiaxe_prisma(tmp_path, poly, z)
    ap = diorthosi(eis, tmp_path / "neo.ifc", ola_se_meri=True)
    f = ifcopenshell.open(str(ap.arxeio))
    kato = [m for m in f.by_type("IfcMember") if m.ObjectType == "BOTTOMRAIL"]
    assert len(kato) == 3
    assert "anafores" not in ap.anafora["kagkela"][0]


def test_kampyli_ravdos_den_kovetai(tmp_path: Path) -> None:
    from shapely import Point

    arc = Point(0, 0).buffer(1.0, quad_segs=16).difference(Point(0, 0).buffer(0.98, quad_segs=16))
    poly = arc.intersection(__import__("shapely").box(0, 0, 2, 2))
    poly = __import__("shapely.affinity", fromlist=["x"]).translate(poly, 0.0, 1.0)
    eis = _ftiaxe_prisma(tmp_path, poly, 0.055)
    ap = diorthosi(eis, tmp_path / "neo.ifc", ola_se_meri=True)
    g = ap.anafora["kagkela"][0]
    assert [a.split(":")[0] for a in g["anafores"]] == ["KAG-RAVDOS-KAMPYLI"]
    f = ifcopenshell.open(str(ap.arxeio))
    assert len([m for m in f.by_type("IfcMember") if m.ObjectType == "BOTTOMRAIL"]) == 1  # άκοπη


def test_gonia_ektos_oriwn_den_kovetai(tmp_path: Path) -> None:
    th = np.radians(10)  # σχεδόν ευθεία (εσωτερική γωνία 170°): εκτός 30°–150°
    poly, z = _kagkelo_polygramm([(0.0, 1.95), (1.0, 1.95), (1.0 + 2.0 * np.cos(th), 1.95 - 2.0 * np.sin(th))])
    eis = _ftiaxe_prisma(tmp_path, poly, z)
    g = diorthosi(eis, tmp_path / "neo.ifc", ola_se_meri=True).anafora["kagkela"][0]
    assert [a.split(":")[0] for a in g["anafores"]] == ["KAG-GONIA-EKTOS"]


def test_kampti_ravdos_idempotent_deftero_perasma(tmp_path: Path) -> None:
    ap = diorthosi(ftiaxe(tmp_path, {"K1": kagkelo_gamma()}), tmp_path / "neo.ifc", ola_se_meri=True)
    ap2 = diorthosi(ap.arxeio, tmp_path / "neo2.ifc", ola_se_meri=True)
    assert ap2.anafora["kagkela"][0]["aitia"] == "MERI"
    b = diorthosi(ftiaxe(tmp_path, {"K1": kagkelo_gamma()}, onoma="b.ifc"), tmp_path / "b.ifc.neo", ola_se_meri=True)
    ga = [m["global_id"] for m in ap.anafora["kagkela"][0]["meri"]]
    assert ga == [m["global_id"] for m in b.anafora["kagkela"][0]["meri"]]


def test_qto_meri(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo(z_kato=0.055)})
    ap = diorthosi(eis, tmp_path / "neo.ifc", ola_se_meri=True)
    f = ifcopenshell.open(str(ap.arxeio))
    kato = next(m for m in f.by_type("IfcMember") if m.ObjectType == "BOTTOMRAIL")
    q = {
        x.Name: x
        for rel in kato.IsDefinedBy
        for x in rel.RelatingPropertyDefinition.Quantities
        if rel.RelatingPropertyDefinition.Name == "Qto_MemberBaseQuantities"
    }
    assert q["Length"].LengthValue == pytest.approx(3.0, abs=1e-3)
    assert q["GrossVolume"].VolumeValue == pytest.approx(3.0 * 0.02 * 0.03, abs=1e-6)
    # το ίδιο στην αναφορά, και ντετερμινιστικά
    b = diorthosi(eis, tmp_path / "b.ifc", ola_se_meri=True)
    assert b.anafora["kagkela"][0]["meri"] == ap.anafora["kagkela"][0]["meri"]
    assert all(m["posotites"] for m in ap.anafora["kagkela"][0]["meri"])


def test_qto_plirosi_ifcplate(tmp_path: Path) -> None:
    k = [*kagkelo(z_kato=0.055)[:2], (0.5, 1.946, 0.085, 2.5, 1.954, 1.03)]  # πλάκα 8 χιλ.
    eis = ftiaxe(tmp_path, {"K1": k})
    ap = diorthosi(eis, tmp_path / "neo.ifc", ola_se_meri=True)
    f = ifcopenshell.open(str(ap.arxeio))
    pl = f.by_type("IfcPlate")
    assert len(pl) == 1
    eq = pl[0].IsDefinedBy[0].RelatingPropertyDefinition
    assert eq.Name == "Qto_PlateBaseQuantities"
    q = {x.Name: x for x in eq.Quantities}
    assert q["Width"].LengthValue == pytest.approx(0.008, abs=1e-3)
    assert q["GrossArea"].AreaValue == pytest.approx(2.0 * 0.945, abs=1e-3)


def test_skeli_kampti_vgainoun_grammes_ston_katalogo(tmp_path: Path) -> None:
    from pagonis_bim.katalogos import exagogi

    neo = diorthosi(ftiaxe(tmp_path, {"K1": kagkelo_gamma()}), tmp_path / "neo.ifc", ola_se_meri=True).arxeio
    d = exagogi(neo).dedomena
    assert not any(a.startswith("KOPI-RAVDOS-KAMPTI") for a in d["anafores"])
    grammes = [g for o in d["orofoi"] for g in o["grammes"]]
    assert all(g["platos_mm"] <= 100 for g in grammes if g["katigoria"] == "kagkelo")
    assert sum(1 for g in grammes if g["katigoria"] == "kagkelo") >= 2


def test_qto_diafora_anafora(tmp_path: Path) -> None:
    import ifcopenshell

    from pagonis_bim.katalogos import exagogi

    neo = diorthosi(ftiaxe(tmp_path, {"K1": kagkelo()}), tmp_path / "neo.ifc", ola_se_meri=True).arxeio
    d0 = exagogi(neo).dedomena
    assert not any(a.startswith("KOPI-QTO-DIAFORA") for a in d0["anafores"])
    f = ifcopenshell.open(str(neo))
    q = next(q for q in f.by_type("IfcElementQuantity") if q.Name == "Qto_MemberBaseQuantities" for _ in [0])
    nxt = next(x for x in q.Quantities if x.Name == "Length")
    nxt.LengthValue = float(nxt.LengthValue) + 0.05  # 5 εκ. διαφορά
    allo = tmp_path / "allo.ifc"
    f.write(str(allo))
    d1 = exagogi(allo).dedomena
    assert sum(a.startswith("KOPI-QTO-DIAFORA") for a in d1["anafores"]) == 1
    # η γραμμή χρησιμοποιεί τη γεωμετρία: ίδιοι κατάλογοι
    assert d1["orofoi"] == d0["orofoi"]
    assert exagogi(allo).periexomeno == exagogi(allo).periexomeno
