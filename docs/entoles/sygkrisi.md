# Εντολή `sygkrisi` (ΕΚΔ-01)

Συγκρίνει δύο εκδόσεις IFC κατά GlobalId και γράφει JSON με νέα / διαγραμμένα / αλλαγμένα / αναλλοίωτα στοιχεία (+ sha256 εισόδων).

```bash
python -m pagonis_bim sygkrisi <παλιό.ifc> <νέο.ifc> <φάκελος εξόδου>
```

- Μόνο ανάγνωση στα δύο IFC· ο φάκελος εξόδου ποτέ κάτω από `public`.
- Κωδικός εξόδου: 0 επιτυχία · 2 σφάλμα εισόδου / εξόδου.
- Κώδικας: `src/pagonis_bim/entoles/sygkrisi.py` (λογική στο `src/pagonis_bim/sygkrisi/`).
