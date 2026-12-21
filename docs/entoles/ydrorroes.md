# `ydrorroes`

υδρορροές: γωνίες, μούφες, θύρες, διέλευση πλάκας, κλίση σε νέο IFC (ΔΙΚ-01)

Πηγή: `src/pagonis_bim/entoles/ydrorroes.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim ydrorroes [-h] [--klisi KLISI]
                                       [--perithorio PERITHORIO]
                                       ifc exodos

positional arguments:
  ifc                   το μοντέλο (.ifc, μόνο ανάγνωση)
  exodos                το νέο IFC (+ αναφορά <όνομα>.ydrorroes.json δίπλα)

options:
  -h, --help            show this help message and exit
  --klisi KLISI         ελάχιστη κλίση οριζοντίων (προεπιλογή 0.02 = 2 %,
                        Κ-105)
  --perithorio PERITHORIO
                        άνοιγμα πλάκας = διατομή + περιθώριο (μ)
```
