# `kagkela-keno`

κάτω ράβδος κάγκελου με κενό 2–3 εκ. από την ποδιά, σε νέο IFC (ΚΑΓ-01)

Πηγή: `src/pagonis_bim/entoles/kagkela_keno.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim kagkela-keno [-h] [--keno KENO] [--force]
                                          ifc exodos

positional arguments:
  ifc          το μοντέλο (.ifc, μόνο ανάγνωση)
  exodos       το νέο IFC (+ αναφορά <όνομα>.kagkela_keno.json δίπλα)

options:
  -h, --help   show this help message and exit
  --keno KENO  καθαρό κενό σε μέτρα (0.02–0.10)
  --force      αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη
```
