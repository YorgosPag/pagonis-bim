# Εντολή `kagkela-meri` (ΚΑΤ-01, #151)

Κάθε κάγκελο γίνεται **σύνολο + μέρη**: το `IfcRailing` μένει ως σύνολο και αποτελείται (`IfcRelAggregates`) από `IfcMember` (κουπαστή, ράβδοι, ορθοστάτες) και `IfcPlate` (πλήρωση). Έτσι οι ράβδοι έχουν δικές τους διαστάσεις για παραγγελία στον σιδερά (βλ. `katalogos-kopis`).

```bash
python -m pagonis_bim kagkela-meri <μοντέλο.ifc> <νέο.ifc> [--keno 0.04] [--force]
```

- Το πρωτότυπο δεν αλλάζει· η έξοδος είναι **νέο** IFC (όχι κάτω από `public`, όχι το ίδιο αρχείο· για αντικατάσταση `--force`). Δίπλα γράφεται αναφορά `<νέο.ifc>.kagkela_keno.json` με sha256 εισόδου και εξόδου.
- Είναι η `kagkela-keno` με `ola_se_meri=True`. Η διαφορά: κάγκελο με **σωστό κενό** (2–10 εκ.) και χωρίς γωνία γίνεται κι αυτό μέρη, **χωρίς μετακίνηση** (`energeia = "meri"`, `dz_m = 0`). Κάγκελο με λάθος κενό διορθώνεται όπως στην `kagkela-keno`· οι κοινές φαλτσογωνίες στις γωνίες μένουν ίδιες.
- Παρακάμψεις (όπως στην `kagkela-keno`): `KOUPASTI` (HANDRAIL), `MERI` (έχει ήδη μέρη), `OXI-FACESET`, `MAPPED`, `OXI-KATAKORYFO`, `ENIAIO`, `XORIS-EPIFANEIA`, `SYGKROUSI`.
- Δεύτερο πέρασμα στην έξοδο: όλα `MERI`, καμία αλλαγή.
- Κωδικός εξόδου: 0 επιτυχία · 2 σφάλμα εισόδου / εξόδου.
- Κώδικας: `src/pagonis_bim/entoles/kagkela_meri.py` (λογική στο `src/pagonis_bim/kagkela/diorthosi.py`).

Η `kagkela-keno` δεν αλλάζει συμπεριφορά.
