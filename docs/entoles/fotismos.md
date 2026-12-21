# `fotismos`

φωτισμός εξωτερικών επιφανειών, σημείο προς σημείο (ΦΩΤ-02, EN 12464-2)

Πηγή: `src/pagonis_bim/entoles/fotismos.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim fotismos [-h] [--fotometria FOTOMETRIA]
                                      [--katigoria KATIGORIA] [--mf MF]
                                      [--anatheorisi ANATHEORISI]
                                      ifc exodos

positional arguments:
  ifc                   το μοντέλο (.ifc)
  exodos                φάκελος εξόδου (ποτέ κάτω από public)

options:
  -h, --help            show this help message and exit
  --fotometria FOTOMETRIA
                        φάκελος με τα .ldt / .ies που ονομάζει το IFC
  --katigoria KATIGORIA
                        γραμμή του EN 12464-2 Πίν. 5.1 (προεπιλογή 5.1.1)
  --mf MF               συντελεστής συντήρησης (προεπιλογή 0,8)
  --anatheorisi ANATHEORISI
                        π.χ. P04 (γράφεται στο pigi_ifc)
```
