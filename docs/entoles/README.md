# Μητρώο εντολών CLI (ΕΝΤ-01)

Κάθε εντολή = ένα αρχείο `src/pagonis_bim/entoles/<onoma>.py` με `ONOMA`, `PERIGRAFI`, `parser(sub)`, `trexe(a)`
+ ένα `docs/entoles/<onoma>.md` (το ελέγχει το `tests/test_entoles.py`). Το `cli.py` τα βρίσκει μόνο του
(`pkgutil.iter_modules`)· νέες εντολές δεν το αγγίζουν. Οι παλιές εντολές μεταφέρονται σταδιακά, μία ανά PR.
