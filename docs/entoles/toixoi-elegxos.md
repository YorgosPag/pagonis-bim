# Εντολή `toixoi-elegxos` (ΤΟΙΧ-01, #108)

Έλεγχος του κριτηρίου του #108: κανένα `IfcWall` δεν περιέχει γεωμετρία από τοίχους που δεν ακουμπούν μεταξύ τους. Μόνο ανάγνωση.

```bash
python -m pagonis_bim toixoi-elegxos <μοντέλο.ifc>
```

- Τυπώνει JSON: `pigi_ifc` (όνομα, sha256), `ana_orofo` (τοίχοι και τοίχοι με ασύνδετα κομμάτια ανά όροφο) και `toixoi_me_asyndeta` (GlobalId, όνομα, όροφος, πλήθος κομματιών).
- Μετριούνται μόνο τοίχοι με τριγωνικό Body (`IfcTriangulatedFaceSet`), όπως στο `toixoi`.
- Πριν / μετά: τρέξε το στο αρχικό IFC και στο νέο του `toixoi`.
- Κωδικός εξόδου: 0 κανένας τοίχος με ασύνδετα κομμάτια · 1 βρέθηκαν · 2 σφάλμα εισόδου.
- Κώδικας: `src/pagonis_bim/entoles/toixoi_elegxos.py` (λογική στο `toixoi.synektikotita`).
