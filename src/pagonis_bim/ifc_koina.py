"""Κοινά βοηθητικά για εντολές που γράφουν νέο IFC: sha256 αρχείου και ντετερμινιστικό GlobalId (uuid5)."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

import ifcopenshell.guid


def sha256_arxeiou(p: Path) -> str:
    """sha256 (hex) των bytes του αρχείου."""
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def guid_apo(ns: uuid.UUID, vasi: str, kleidi: str) -> str:
    """GlobalId IFC (22 χαρακτήρες) από uuid5(ns, «vasi/kleidi»): ίδια είσοδος → ίδιο GlobalId."""
    return str(ifcopenshell.guid.compress(uuid.uuid5(ns, f"{vasi}/{kleidi}").hex))
