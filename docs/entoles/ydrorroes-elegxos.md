# `ydrorroes-elegxos`

υδρορροές / σχάρες: μόνο έλεγχος και αναφορά (ΔΙΚ-01)

Πηγή: `src/pagonis_bim/entoles/ydrorroes_elegxos.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim ydrorroes-elegxos [-h] [--klisi KLISI]
                                               [--anatheorisi ANATHEORISI]
                                               ifc exodos

positional arguments:
  ifc                   το μοντέλο (.ifc, μόνο ανάγνωση)
  exodos                φάκελος εξόδου (ποτέ κάτω από public)

options:
  -h, --help            show this help message and exit
  --klisi KLISI         ελάχιστη κλίση οριζοντίων (προεπιλογή 0.02 = 2 %,
                        Κ-105)
  --anatheorisi ANATHEORISI
                        π.χ. P04 (γράφεται στο pigi_ifc)
```
