# `marmara-kommatia`

μάρμαρο ποδιάς σε κομμάτια κοπής με αρμούς και φάλτσα, σε νέο IFC

Πηγή: `src/pagonis_bim/entoles/marmara_kommatia.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim marmara-kommatia [-h]
                                              [--megisto-mikos MEGISTO_MIKOS]
                                              [--armos ARMOS]
                                              ifc exodos

positional arguments:
  ifc                   το μοντέλο (.ifc, μόνο ανάγνωση)
  exodos                το νέο IFC (+ αναφορά <όνομα>.marmara_kommatia.json
                        δίπλα)

options:
  -h, --help            show this help message and exit
  --megisto-mikos MEGISTO_MIKOS
                        μέγιστο μήκος κομματιού σε μ.
  --armos ARMOS         αρμός μεταξύ κομματιών σε μ.
```
