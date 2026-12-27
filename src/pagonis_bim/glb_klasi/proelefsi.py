"""GLB-SHA-02: η πηγή της γεωμετρίας των GLB, χωριστά από το IFC του εμπλουτισμού.

Στο index (`montelo_3d_index.json` / `.js`):
- `pigi.sha256` = το IFC από το οποίο βγήκε η **γεωμετρία**. Το δηλώνει ο παραγωγός των GLB ή, ρητά, το
  `glb-klasi --ifc-geometrias`· ο εμπλουτισμός δεν γράφει ποτέ εκεί το δικό του IFC.
- `pigi_ifc` = `{arxeio, sha256}` του IFC **εμπλουτισμού**. Όταν η γεωμετρία είναι άγνωστη, το `sha256` του είναι null:
  ο αναγνώστης της σελίδας (`elegxosEkdosis`), όταν λείπει το `pigi.sha256`, διαβάζει το `pigi_ifc.sha256` ως πηγή
  γεωμετρίας, και θα επιβεβαίωνε έκδοση που κανείς δεν ξέρει. Το πραγματικό sha256 μένει στην αναφορά.
  Με συνοδά IFC (#581) έχει και `synoda`: `[{arxeio, sha256}]`. Το glb-arthroseis, που ακολουθεί, τα κρατά.

Index που εμπλουτίστηκε πριν από τον διαχωρισμό (έχει `goneis`, δεν έχει `pigi_ifc`) έχει στο `pigi.sha256` το IFC του
εμπλουτισμού: δεν είναι τεκμήριο γεωμετρίας, άρα αφαιρείται με προειδοποίηση.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

_SHA256 = re.compile(r"[0-9a-fA-F]{64}")


@dataclass(frozen=True)
class Proelefsi:
    """Ό,τι γράφεται στο index (`pigi`, `pigi_ifc`) και στην αναφορά για την προέλευση των GLB."""

    pigi: dict[str, Any]
    pigi_ifc: dict[str, Any]
    sha_geometrias: str | None
    idia: bool | None  # γεωμετρία και εμπλουτισμός από το ίδιο IFC· None = άγνωστη γεωμετρία
    proeidopoiiseis: list[str] = field(default_factory=list)

    def anafora(self, arxeio: str, agnosta: int) -> dict[str, Any]:
        """Τα πεδία της αναφοράς· `agnosta` = GlobalId των GLB που δεν υπάρχουν στο IFC εμπλουτισμού `arxeio`."""
        minymata = list(self.proeidopoiiseis)
        if self.idia is False:
            minymata.append(
                f"το IFC εμπλουτισμού ({arxeio}) δεν είναι το IFC της γεωμετρίας "
                f"({self.pigi.get('eggrafo') or 'χωρίς όνομα'})· GlobalId των GLB που λείπουν από αυτό: {agnosta}"
            )
        return {
            "pigi_geometrias": {"eggrafo": self.pigi.get("eggrafo"), "sha256": self.sha_geometrias},
            "idia_pigi": self.idia,
            "proeidopoiiseis": minymata,
        }


def _sha(timi: Any) -> str | None:
    return timi.lower() if isinstance(timi, str) and _SHA256.fullmatch(timi) else None


def ypologise(
    index: dict[str, Any], arxeio: str, sha_ifc: str, sha_dilomeno: str | None = None, *, symplirosi: bool = False
) -> Proelefsi:
    """Προέλευση από το `index` της εισόδου και το IFC εμπλουτισμού (`arxeio`, `sha_ifc`).

    `sha_dilomeno`: ρητή δήλωση του IFC γεωμετρίας· αντίφαση με έγκυρο `pigi.sha256` ⇒ ValueError.
    `symplirosi`: το βήμα προσθέτει πεδία σε ήδη εμπλουτισμένα GLB (glb-arthroseis). Αν ο προηγούμενος εμπλουτισμός
    έγινε από άλλο IFC από τη γεωμετρία, το `pigi_ifc` του μένει, ώστε η ασυμφωνία να μην κρυφτεί.
    """
    palio, prin = index.get("pigi"), index.get("pigi_ifc")
    pigi: dict[str, Any] = dict(palio) if isinstance(palio, dict) else {}
    synoda = {"synoda": prin["synoda"]} if symplirosi and isinstance(prin, dict) and "synoda" in prin else {}
    minymata: list[str] = []
    if "goneis" in index and not isinstance(prin, dict) and pigi.pop("sha256", None) is not None:
        minymata.append(
            "το pigi.sha256 του index γράφτηκε από παλιό εμπλουτισμό, όχι από τον παραγωγό της γεωμετρίας: αφαιρέθηκε"
        )
    geo = _sha(pigi.get("sha256"))
    if sha_dilomeno is not None:
        if geo is not None and geo != sha_dilomeno.lower():
            raise ValueError(
                f"το --ifc-geometrias (sha256 {sha_dilomeno}) δεν είναι η πηγή που δηλώνει το index ({geo})"
            )
        if geo is None:
            geo = pigi["sha256"] = sha_dilomeno.lower()
    if geo is None:
        minymata.append(
            "άγνωστη πηγή γεωμετρίας: το index δεν δηλώνει έγκυρο pigi.sha256· δήλωσέ την με glb-klasi --ifc-geometrias"
        )
        return Proelefsi(pigi, {"arxeio": arxeio, "sha256": None, **synoda}, None, None, minymata)
    pigi_ifc: dict[str, Any] = {"arxeio": arxeio, "sha256": sha_ifc, **synoda}
    sha_prin = _sha(prin.get("sha256")) if isinstance(prin, dict) else None
    if symplirosi and isinstance(prin, dict) and sha_prin not in (None, sha_ifc.lower()):
        minymata.append(f"ο προηγούμενος εμπλουτισμός έγινε από άλλο IFC ({prin.get('arxeio')})")
        if sha_prin != geo:
            pigi_ifc = dict(prin)
    return Proelefsi(pigi, pigi_ifc, geo, geo == sha_ifc.lower(), minymata)
