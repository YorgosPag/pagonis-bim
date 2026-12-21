# `kagkela-statiki`

στατικός έλεγχος κάγκελων: ορθοστάτης και αγκύρια (ΚΑΓ-01)

Πηγή: `src/pagonis_bim/entoles/kagkela_statiki.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim kagkela-statiki [-h]
                                             [--katigoria {A,B,C1,C2,C3,C4,C5,D,E}]
                                             [--anatheorisi ANATHEORISI]
                                             ifc exodos

positional arguments:
  ifc                   το μοντέλο (.ifc, μόνο ανάγνωση)
  exodos                φάκελος εξόδου (ποτέ κάτω από public)

options:
  -h, --help            show this help message and exit
  --katigoria {A,B,C1,C2,C3,C4,C5,D,E}
                        κατηγορία χρήσης EN 1991-1-1 Πίν. 6.12 όταν λείπει από
                        το IFC (προεπιλογή A)
  --anatheorisi ANATHEORISI
                        π.χ. P04 (γράφεται στο pigi_ifc)
```
