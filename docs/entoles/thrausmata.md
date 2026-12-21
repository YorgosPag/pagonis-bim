# Εντολή `thrausmata` (ΘΡΑΥ-01, #189)

Βρίσκει θραύσματα και μικρά κομμάτια στο IFC. Η εντολή μόνο διαβάζει: το IFC δεν αλλάζει.

```bash
python -m pagonis_bim thrausmata <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P04]
```

- `THRAY-THRAVSMA`: όγκος < 0,005 m³ ή μεγαλύτερη διάσταση < 0,15 m.
- `THRAY-MIKRO-KOMMATI`: εμβαδό κάτοψης < 0,05 m².
- Γράφει το `thrausmata.json` και το `.sha256` του. Αρνείται φάκελο εξόδου κάτω από `public`.
- Κωδικοί εξόδου:
  - 0: η αναφορά γράφτηκε·
  - 2: σφάλμα εισόδου ή εξόδου (και όταν το αρχείο δεν είναι IFC).
- Κώδικας: `src/pagonis_bim/entoles/thrausmata.py`. Η λογική είναι στο `src/pagonis_bim/thrausmata/anaphora.py`.
