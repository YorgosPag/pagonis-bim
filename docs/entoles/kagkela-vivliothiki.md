# `kagkela-vivliothiki`

βιβλιοθήκη τύπων κάγκελου (IfcRailingType) και ανάθεση τύπου σε νέο IFC (ΚΑΓ-01)

Πηγή: `src/pagonis_bim/entoles/kagkela_vivliothiki.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim kagkela-vivliothiki [-h]
                                                 [--typos ΚΑΓΚΕΛΟ=ΚΩΔΙΚΟΣ]
                                                 [--force] [--lista]
                                                 [ifc] [exodos]

positional arguments:
  ifc                   το μοντέλο (.ifc, μόνο ανάγνωση)
  exodos                το νέο IFC (+ αναφορά <όνομα>.vivliothiki.json δίπλα)

options:
  -h, --help            show this help message and exit
  --typos ΚΑΓΚΕΛΟ=ΚΩΔΙΚΟΣ
                        ανάθεση τύπου σε IfcRailing (GlobalId ή Name)·
                        επαναλαμβάνεται
  --force               αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη
  --lista               τύπωσε τον κατάλογο των τύπων (Markdown) και σταμάτα
```
