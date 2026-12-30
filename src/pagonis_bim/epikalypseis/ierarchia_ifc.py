"""Δήλωση των κοπών της ιεραρχίας φέροντα σε αντίγραφο του IFC (ADR-0038).

Μία `IfcRelInterferesElements` ανά κοπή. Οι νέες γραμμές μπαίνουν στο τέλος των δεδομένων και κάθε παλιό byte μένει
ίδιο, άρα δεν αλλάζει σχήμα, διατομή, στάθμη, θέση ή GlobalId. Κανένα στερεό δεν κόβεται.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.guid

from ..katastasi.sovara import apotypoma
from .elegxos import SXESI_CLASH, dilomenes_sxeseis
from .ierarchia import EKDOSI, ERGALEIO, _json

KLASI = "IfcRelInterferesElements"
ONOMA_SXESIS = "ADR-0038 ιεραρχία φέροντα"
TELOS = b"ENDSEC;"
ARITHMOS = re.compile(rb"#(\d+)\s*=")


def _step(x: str) -> str:
    """Κείμενο STEP (ISO 10303-21): ό,τι δεν είναι απλό ASCII γράφεται \\X2\\…\\X0\\."""

    def kodikas(m: re.Match[str]) -> str:
        return "\\X2\\" + m.group().encode("utf-16-be").hex().upper() + "\\X0\\"

    return "'" + re.sub(r"[^\x20-\x7e]+", kodikas, x.replace("\\", "\\\\").replace("'", "''")) + "'"


def guid_sxesis(kovetai: str, menei: str) -> str:
    """Σταθερό: η ίδια κοπή παίρνει τον ίδιο κωδικό σε κάθε έκδοση."""
    x = uuid.uuid5(uuid.NAMESPACE_URL, "/".join(("pagonis-bim/ierarchia-dilosi", kovetai, menei)))
    return str(ifcopenshell.guid.compress(x.hex))


def _diavase_kopes(p: Path, sha: str) -> list[dict[str, Any]]:
    d = _json(p)
    if not isinstance(d, dict) or d.get("ergaleio") != ERGALEIO:
        raise ValueError(f"{p.name}: δεν είναι αποτέλεσμα της ierarchia-feronta")
    if d.get("ekdosi") != EKDOSI:
        raise ValueError(f"{p.name}: παλιά έκδοση, ξανατρέξε την ierarchia-feronta")
    if d["ifc_sha256"] != sha:
        raise ValueError(f"{p.name}: είναι για άλλο IFC")
    ektos = {frozenset((x["kovei"]["global_id"], x["kovetai"]["global_id"])) for x in d["asymfonies"]}
    ektos |= {frozenset((x["a"]["global_id"], x["b"]["global_id"])) for x in d["den_krithikan"]}
    kopes: list[dict[str, Any]] = d["kopes"]
    idi = set()
    for x in kopes:
        z = frozenset((x["kovei"]["global_id"], x["kovetai"]["global_id"]))
        if z in ektos or z in idi or len(z) != 2 or x.get("kritiria"):
            raise ValueError(f"{p.name}: το ζεύγος {x['id']} δεν είναι καθαρή κοπή")
        idi.add(z)
    return kopes


def _pedia(f: Any) -> list[str]:
    """Τα πεδία της σχέσης με τη σειρά του σχήματος: το IFC4X3 έχει ένα περισσότερο από το IFC4."""
    try:
        d: Any = ifcopenshell.schema_by_name(f.schema_identifier).declaration_by_name(KLASI)
    except RuntimeError as e:
        raise ValueError(f"το σχήμα {f.schema_identifier} δεν έχει {KLASI}: θέλει IFC4 ή νεότερο") from e
    return [str(a.name()) for a in d.as_entity().all_attributes()]


def dilose(ifc: Path, kopes_json: Path, exodos: Path) -> dict[str, Any]:
    """Γράφει το `exodos` και επιστρέφει την αναφορά. Το `ifc` δεν αλλάζει ποτέ."""
    if exodos.exists():
        raise ValueError(f"το {exodos.name} υπάρχει ήδη: η δήλωση γράφεται μόνο σε νέο αρχείο")
    arxiko = ifc.read_bytes()
    sha = hashlib.sha256(arxiko).hexdigest()
    kopes = _diavase_kopes(kopes_json, sha)
    if not kopes:
        raise ValueError("καμία κοπή για δήλωση")
    f = ifcopenshell.open(str(ifc))
    pedia = _pedia(f)
    dilomena = dilomenes_sxeseis(f)
    guids = {str(e.GlobalId) for e in f.by_type("IfcRoot")}
    epomenos = max(int(m.group(1)) for m in ARITHMOS.finditer(arxiko)) + 1
    grammes, lista = [], []
    for i, x in enumerate(kopes):
        try:
            kovetai, menei = (f.by_guid(x[k]["global_id"]) for k in ("kovetai", "kovei"))
        except RuntimeError as e:
            raise ValueError(f"{x['id']}: λείπει στοιχείο από το IFC") from e
        idia = dilomena.get(frozenset((kovetai.id(), menei.id())))
        if idia not in (None, SXESI_CLASH):
            raise ValueError(f"{x['id']}: το IFC δηλώνει ήδη {idia} για το ζεύγος")
        gid = guid_sxesis(str(kovetai.GlobalId), str(menei.GlobalId))
        if gid in guids:
            raise ValueError(f"{x['id']}: ο κωδικός της σχέσης υπάρχει ήδη")
        perigrafi = (
            f"Κανόνας: {x['kanonas']}. Κόβεται το RelatingElement, μένει ακέραιο το RelatedElement. "
            f"Κοινός όγκος {x['ogkos_m3'] * 1e6:.0f} κ.εκ., βάθος {x['vathos_m'] * 100:.2f} εκ. "
            "Δηλώθηκε αυτόματα, το στερεό δεν κόπηκε."
        )
        times = {
            "GlobalId": f"'{gid}'",
            "Name": _step(ONOMA_SXESIS),
            "Description": _step(perigrafi),
            "RelatingElement": f"#{kovetai.id()}",
            "RelatedElement": f"#{menei.id()}",
            "ImpliedOrder": ".T.",
        }
        grammes.append(f"#{epomenos + i}={KLASI.upper()}({','.join(times.get(p, '$') for p in pedia)});")
        lista.append({"global_id": gid, "zevgos": x["id"], "kovetai": x["kovetai"], "menei": x["kovei"]})
    thesi = arxiko.rfind(TELOS)
    if thesi < 0 or b"END-ISO-10303-21;" not in arxiko[thesi:] or arxiko.count(b"\nDATA;") != 1:
        raise ValueError(f"{ifc.name}: δεν βρέθηκε ένα μόνο τμήμα DATA")
    allagi = "\r\n" if arxiko[:thesi].endswith(b"\r\n") else "\n"
    neo = arxiko[:thesi] + "".join(g + allagi for g in grammes).encode("ascii") + arxiko[thesi:]
    prosorino = exodos.with_name(exodos.name + ".tmp")
    exodos.parent.mkdir(parents=True, exist_ok=True)
    try:
        prosorino.write_bytes(neo)
        _epalithefse(prosorino, len(list(f)), lista)
        prosorino.rename(exodos)
    finally:
        prosorino.unlink(missing_ok=True)
    return {
        "ekdosi": 1,
        "ergaleio": "pagonis_bim.epikalypseis.ierarchia_ifc",
        "palio": {"ifc": ifc.name, "sha256": sha, "bytes": len(arxiko)},
        "neo": {"ifc": exodos.name, "sha256": apotypoma(exodos), "bytes": len(neo)},
        "kopes": {"arxeio": kopes_json.name, "sha256": apotypoma(kopes_json)},
        "sxeseis": lista,
    }


def _epalithefse(p: Path, plithos: int, lista: list[dict[str, Any]]) -> None:
    """Ξανανοίγει ό,τι γράφτηκε: τόσα στοιχεία όσα πριν και οι νέες σχέσεις, με τη σωστή φορά."""
    f = ifcopenshell.open(str(p))
    if len(list(f)) != plithos + len(lista):
        raise ValueError("το νέο αρχείο δεν διαβάζεται όπως γράφτηκε")
    for x in lista:
        r = f.by_guid(x["global_id"])
        fora = (r.RelatingElement.GlobalId, r.RelatedElement.GlobalId)
        if fora != (x["kovetai"]["global_id"], x["menei"]["global_id"]) or r.ImpliedOrder is not True:
            raise ValueError(f"{x['zevgos']}: η σχέση δεν γράφτηκε με τη σωστή φορά")


def keimeno(d: dict[str, Any]) -> str:
    g = [f"# Δήλωση κοπών · {d['neo']['ifc']}", ""]
    g += ["Προστέθηκαν μόνο σχέσεις (ADR-0038). Κανένα στερεό δεν κόπηκε και τα παλιά δεδομένα μένουν ίδια.", ""]
    g += ["| | Αρχείο | sha256 |", "|---|---|---|"]
    g += [f"| παλιό | {d['palio']['ifc']} | `{d['palio']['sha256']}` |"]
    g += [f"| νέο | {d['neo']['ifc']} | `{d['neo']['sha256']}` |", ""]
    g += [f"Σχέσεις {len(d['sxeseis'])}:", "", "| Ζεύγος | Κόβεται | Μένει ακέραιο | Σχέση |", "|---|---|---|---|"]
    for x in d["sxeseis"]:
        a, b = (f"{x[k]['onoma']} `{x[k]['global_id']}`".replace("|", "/") for k in ("kovetai", "menei"))
        g.append(f"| {x['zevgos']} | {a} | {b} | `{x['global_id']}` |")
    return "\n".join(g) + "\n"


def grapse_anafora(d: dict[str, Any], exodos: Path) -> list[Path]:
    pj, pm = (exodos.with_name(exodos.stem + k) for k in (".dilosi.json", ".dilosi.md"))
    pj.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    pm.write_text(keimeno(d), encoding="utf-8", newline="\n")
    return [pj, pm]
