# `fora`

φορά τριγώνων / κάθετες προς τα έξω: έλεγχος IFC ή GLB, διόρθωση IFC (ΦΟΡΑ-01)

Πηγή: `src/pagonis_bim/entoles/fora.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim fora [-h] [--diorthosi DIORTHOSI]
                                  [--anafora ANAFORA]
                                  montelo

positional arguments:
  montelo               το μοντέλο (.ifc ή .glb, μόνο ανάγνωση)

options:
  -h, --help            show this help message and exit
  --diorthosi DIORTHOSI
                        νέο IFC με διορθωμένη φορά (+ αναφορά
                        <όνομα>.fora.json δίπλα)
  --anafora ANAFORA     αναφορά JSON (προεπιλογή: δίπλα στο νέο IFC· στον
                        έλεγχο, καμία)
```
