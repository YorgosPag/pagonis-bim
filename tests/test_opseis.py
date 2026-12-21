"""3D-ΕΠΙΚ-01 (#107): πάχος στρώσης και συμπτωματικές όψεις σε συνθετική πλάκα + κέλυφος χρώματος 5 χιλ."""

from __future__ import annotations

import numpy as np
import pytest

from pagonis_bim.opseis import orio_aplopoiisis, paxos, sympiptouses

_OPSEIS = (  # δείκτες κορυφών κουτιού, φορά προς τα έξω
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
    (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
    (1, 2, 6), (1, 6, 5), (0, 4, 7), (0, 7, 3),
)  # fmt: skip


def _kouti(k: tuple[float, float, float], p: tuple[float, float, float]) -> np.ndarray:
    (x0, y0, z0), (x1, y1, z1) = k, p
    v = np.array(
        [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    )
    return np.asarray(v[np.array(_OPSEIS)], dtype=np.float64)


def _kelyfos() -> np.ndarray:
    """Χρώμα 5 χιλ. στο μέτωπο (x = 2,000–2,005) και στην άνω όψη (z = 0,200–0,205) πλάκας 2,0 × 1,0 × 0,2 μ."""
    return np.concatenate([_kouti((2.0, 0, 0), (2.005, 1, 0.2)), _kouti((0, 0, 0.2), (2.005, 1, 0.205))])


PLAKA = _kouti((0, 0, 0), (2.0, 1.0, 0.2))


def test_paxos_kelyfous_einai_5_xil_oxi_to_kouti() -> None:
    k = _kelyfos()
    assert float((k.reshape(-1, 3).max(0) - k.reshape(-1, 3).min(0)).min()) == pytest.approx(0.205)
    assert paxos(k) == pytest.approx(0.005, abs=1e-6)
    assert paxos(PLAKA) == pytest.approx(0.2, abs=1e-6)


def test_paxos_xoris_antikrystes_opseis() -> None:
    assert paxos(PLAKA[:2]) is None
    assert paxos(np.zeros((0, 3, 3))) is None


def test_orio_aplopoiisis() -> None:
    assert orio_aplopoiisis(_kelyfos(), 0.005) is None  # < 1 εκ.: καμία απλοποίηση
    assert orio_aplopoiisis(PLAKA, 0.005) == pytest.approx(0.005)
    assert orio_aplopoiisis(_kouti((0, 0, 0), (1, 1, 0.012)), 0.005) == pytest.approx(0.003)


def test_sosto_kelyfos_xoris_sympiptouses() -> None:
    """Εσωτερική όψη χρώματος πάνω στο μέτωπο της πλάκας: αντίθετες κάθετες = κανονική επαφή."""
    assert sympiptouses({"ΠΛΑΚΑ": PLAKA, "ΧΡΩΜΑ": _kelyfos()}) == []


def test_kleisimo_exoterikis_opsis_entopizetai() -> None:
    """Η απλοποίηση «κλείνει» την εξωτερική όψη (x = 2,005) πάνω στην εσωτερική (x = 2,000) ⇒ z-fighting."""
    k = _kelyfos()
    k[np.isclose(k[..., 0], 2.005)] = 2.0
    ap = sympiptouses({"ΧΡΩΜΑ": k, "ΠΛΑΚΑ": PLAKA})
    assert len(ap) == 1
    assert ap[0]["stoixeia"] == ["ΠΛΑΚΑ", "ΧΡΩΜΑ"]
    assert ap[0]["emvado_m2"] == pytest.approx(0.2, abs=0.01)
    assert sympiptouses({"ΧΡΩΜΑ": k, "ΠΛΑΚΑ": PLAKA}) == ap  # ίδια είσοδος ⇒ ίδιο αποτέλεσμα


def test_dipla_stoixeia() -> None:
    """Δύο ίδια στοιχεία (Duplicates): όλη η επιφάνεια συμπίπτει."""
    ap = sympiptouses({"Α": PLAKA, "Β": PLAKA.copy(), "Γ": np.zeros((0, 3, 3))})
    assert ap == [{"stoixeia": ["Α", "Β"], "emvado_m2": pytest.approx(2 * (2 + 0.4 + 0.2), abs=0.01)}]
