"""ΣΚΑΛ-01 φάση 9 (#248): περίγραμμα σκάλας από το IFC, με συνθετικό IFC (το πραγματικό τρέχει στο γραφείο)."""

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
import pytest

from pagonis_bim.cli import main
from pagonis_bim.plegma import plegmata
from pagonis_bim.skalia import diavase_perigramma_ifc, lyse_gamma, perigramma_skalas

Kouti = tuple[float, float, float, float, float, float]
_OPSEIS = [(3, 2, 1, 0), (5, 6, 7, 4), (1, 5, 4, 0), (2, 6, 5, 1), (3, 7, 6, 2), (0, 4, 7, 3)]


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def _ifc(diadromi: Path, monada: str = "METERS") -> Path:
    """Σκάλα ευθεία 4,6 × 0,9· σκάλα Γ (IfcStair με δύο σκέλη) ίδια με το GAMMA των τεστ DXF· σκάλα σε δύο κομμάτια·
    σκάλα χωρίς γεωμετρία· δύο σκάλες με το ίδιο όνομα."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="SKAL")
    if monada == "METERS":
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    else:
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="05")
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)

    def stoixeio(klasi: str, onoma: str, kouties: list[Kouti]) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        if kouties:
            ifcopenshell.api.geometry.edit_object_placement(f, product=e)
            fa: list[Any] = [[list(q) for q in _OPSEIS] for _ in kouties]
            v = [_korifes(x) for x in kouties]  # το add_mesh_representation δέχεται μέτρα και τα μετατρέπει μόνο του
            rep = ifcopenshell.api.geometry.add_mesh_representation(f, context=soma, vertices=v, faces=fa)
            ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    # ευθεία: δύο κομμάτια που ακουμπούν (σκέλος και πλατύσκαλο άφιξης) ενώνονται σε ένα ορθογώνιο
    stoixeio("IfcStair", "ΣΚΑΛΑ_ΕΥΘΕΙΑ", [(0, 0, 0, 3.6, 0.9, 1.5), (3.6, 0, 1.5, 4.6, 0.9, 2.97)])
    gamma = stoixeio("IfcStair", "ΣΚΑΛΑ_ΜΕΖ_Γ", [])
    s1 = stoixeio("IfcStairFlight", "ΣΚΕΛΟΣ_1", [(10, 0, 0, 14, 0.9, 1.5)])
    s2 = stoixeio("IfcStairFlight", "ΣΚΕΛΟΣ_2", [(10, 0.9, 1.5, 10.9, 3, 2.97)])
    ifcopenshell.api.aggregate.assign_object(f, products=[s1, s2], relating_object=gamma)
    stoixeio("IfcStair", "ΣΚΑΛΑ_ΣΠΑΣΜΕΝΗ", [(20, 0, 0, 21, 1, 1), (23, 0, 0, 24, 1, 1)])
    # κενό 0,5 χιλ. ανάμεσα σε σκέλος και πλατύσκαλο (στρογγύλεμα του μοντέλου) → κλείνει με την ανοχή ένωσης
    stoixeio("IfcStair", "ΣΚΑΛΑ_ΚΕΝΟ", [(40, 0, 0, 43.6, 0.9, 1.5), (43.6005, 0, 1.5, 44.6, 0.9, 2.97)])
    stoixeio("IfcStair", "ΣΚΑΛΑ_ΚΕΝΗ", [])
    stoixeio("IfcStair", "ΔΙΠΛΗ", [(30, 0, 0, 31, 1, 1)])
    stoixeio("IfcStairFlight", "ΔΙΠΛΗ", [(32, 0, 0, 33, 1, 1)])
    p = diadromi / f"skales_{monada}.ifc"
    f.write(str(p))
    return p


def test_euthy_apo_ifc(tmp_path: Path) -> None:
    src = _ifc(tmp_path)
    r = diavase_perigramma_ifc(src, "ΣΚΑΛΑ_ΕΥΘΕΙΑ")
    p = r.perigramma
    assert (p.mikos, p.platos) == pytest.approx((4.6, 0.9)) and p.orthogonio and len(p.polygono) == 4
    assert r.klasi == "IfcStair" and r.meri == 1 and r.tripes == 0
    assert (r.z_elaxisto, r.z_megisto) == pytest.approx((0.0, 2.97))
    # ίδια αποτελέσματα με GlobalId και με μονάδα χιλιοστά στο IFC (η γεωμετρία έρχεται πάντα σε μέτρα)
    assert diavase_perigramma_ifc(src, r.global_id).perigramma == p
    mm = _ifc(tmp_path, "MILLIMETERS")
    pm = diavase_perigramma_ifc(mm, "ΣΚΑΛΑ_ΕΥΘΕΙΑ").perigramma
    assert (pm.mikos, pm.platos, pm.emvado) == pytest.approx((4.6, 0.9, 4.14))
    # φρουρός (#363): το αρχείο σε χιλιοστά είναι σκάλα 4,6 μ. (όχι 4.600 μ.) και το `plegmata` δίνει μέτρα
    for arxeio in (src, mm):
        fi = ifcopenshell.open(str(arxeio))
        (e,) = [x for x in fi.by_type("IfcStair") if x.Name == "ΣΚΑΛΑ_ΕΥΘΕΙΑ"]
        ((v, _),) = plegmata(fi, [e], nimata=1).values()
        assert float(v[:, 0].max()) == pytest.approx(4.6)
    fi = ifcopenshell.open(str(mm))
    assert max(abs(float(c)) for pt in fi.by_type("IfcCartesianPointList3D") for c in sum(pt.CoordList, ())) > 4000


def test_gamma_apo_ta_skeli(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(_ifc(tmp_path)))
    r = perigramma_skalas(f, "ΣΚΑΛΑ_ΜΕΖ_Γ")
    assert r.meri == 2 and len(r.perigramma.polygono) == 6 and not r.perigramma.orthogonio
    assert r.perigramma.emvado == pytest.approx(4 * 0.9 + 0.9 * 2.1)
    lysi = lyse_gamma(r.perigramma, 2.97)
    assert lysi.diataxi is not None and lysi.eidopoiisi is None


def test_anoxi_enosis(tmp_path: Path) -> None:
    """Σκέλος και πλατύσκαλο σε απόσταση 0,5 χιλ.: με την προεπιλογή (1 χιλ.) ένα ορθογώνιο, χωρίς ανοχή σφάλμα."""
    for monada in ("METERS", "MILLIMETERS"):
        f = ifcopenshell.open(str(_ifc(tmp_path, monada)))
        r = perigramma_skalas(f, "ΣΚΑΛΑ_ΚΕΝΟ")
        p = r.perigramma
        assert (p.mikos, p.platos) == pytest.approx((4.6, 0.9), abs=1e-6) and p.orthogonio and len(p.polygono) == 4
        assert r.kena_enosis == 1 and r.anoxi_enosis == pytest.approx(0.001)
        with pytest.raises(ValueError, match="ενιαίο"):
            perigramma_skalas(f, "ΣΚΑΛΑ_ΚΕΝΟ", anoxi_enosis=0)
        with pytest.raises(ValueError, match="ενιαίο"):
            perigramma_skalas(f, "ΣΚΑΛΑ_ΚΕΝΟ", anoxi_enosis=0.0004)  # μικρότερη από το κενό
    # σκάλα που ενώνεται ήδη: ίδιο περίγραμμα, κανένα κενό
    r = perigramma_skalas(f, "ΣΚΑΛΑ_ΕΥΘΕΙΑ")
    assert r.kena_enosis == 0 and r.perigramma == perigramma_skalas(f, "ΣΚΑΛΑ_ΕΥΘΕΙΑ", anoxi_enosis=0).perigramma
    with pytest.raises(ValueError, match="ανοχή ένωσης"):
        perigramma_skalas(f, "ΣΚΑΛΑ_ΕΥΘΕΙΑ", anoxi_enosis=-1)


def test_sfalmata(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(_ifc(tmp_path)))
    with pytest.raises(ValueError, match="δεν βρέθηκε"):
        perigramma_skalas(f, "ΑΓΝΩΣΤΗ")
    with pytest.raises(ValueError, match="GlobalId"):
        perigramma_skalas(f, "ΔΙΠΛΗ")
    with pytest.raises(ValueError, match="ενιαίο"):
        perigramma_skalas(f, "ΣΚΑΛΑ_ΣΠΑΣΜΕΝΗ")
    with pytest.raises(ValueError, match="γεωμετρία"):
        perigramma_skalas(f, "ΣΚΑΛΑ_ΚΕΝΗ")
    with pytest.raises(ValueError, match="αρνητική"):
        perigramma_skalas(f, "ΣΚΑΛΑ_ΕΥΘΕΙΑ", -1)
    with pytest.raises(ValueError, match="δεν διαβάζεται"):
        diavase_perigramma_ifc(tmp_path / "den_yparxei.ifc", "Χ")


def test_entoli_ifc(tmp_path: Path) -> None:
    src = _ifc(tmp_path)
    sha = src.read_bytes()
    an = tmp_path / "a.json"
    base = ["skalia-diataxi", "--ypsos", "2.97", "--ifc", str(src)]
    assert main([*base, "--skala", "ΣΚΑΛΑ_ΕΥΘΕΙΑ", "--anafora", str(an)]) == 0
    d = json.loads(an.read_text(encoding="utf-8"))
    assert d["eisodos"]["mikos"] == pytest.approx(4.6)
    assert d["perigramma"]["apo_ifc"]["onoma"] == "ΣΚΑΛΑ_ΕΥΘΕΙΑ" and d["perigramma"]["dxf"] is None
    assert d["perigramma"]["apo_ifc"]["sha256"] == hashlib.sha256(sha).hexdigest()
    out, an2 = tmp_path / "protasi.dxf", tmp_path / "g.json"
    g = [*base, "--skala", "ΣΚΑΛΑ_ΜΕΖ_Γ", "--schima", "gamma", "--dxf-protasi", str(out), "--anafora", str(an2)]
    assert main(g) == 0 and out.exists()
    assert json.loads(an2.read_text(encoding="utf-8"))["eisodos"]["apo_ifc"]["meri"] == 2
    assert src.read_bytes() == sha  # το IFC μόνο διαβάζεται
    assert main([*base, "--skala", "ΣΚΑΛΑ_ΕΥΘΕΙΑ", "--dxf-protasi", str(src), "--force"]) == 2
    assert src.read_bytes() == sha
    assert main([*base]) == 2  # χωρίς --skala
    assert main([*base, "--skala", "ΣΚΑΛΑ_ΕΥΘΕΙΑ", "--mikos", "4"]) == 2
    assert main(["skalia-diataxi", "--ypsos", "2.97", "--skala", "Χ", "--mikos", "4", "--platos", "1"]) == 2
    assert main([*base, "--skala", "ΑΓΝΩΣΤΗ"]) == 2
    # ανοχή ένωσης από το CLI (ΠΑΡ-01): γράφεται στην αναφορά
    an3 = tmp_path / "k.json"
    assert main([*base, "--skala", "ΣΚΑΛΑ_ΚΕΝΟ", "--anafora", str(an3)]) == 0
    apo = json.loads(an3.read_text(encoding="utf-8"))["perigramma"]["apo_ifc"]
    assert apo["anoxi_enosis_m"] == pytest.approx(0.001) and apo["kena_enosis"] == 1
    assert main([*base, "--skala", "ΣΚΑΛΑ_ΚΕΝΟ", "--anoxi-enosis", "0"]) == 2
