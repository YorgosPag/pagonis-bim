# `tomi`

κατακόρυφη τομή IFC → DXF / SVG / JSON, layers Κ-036 (ΤΟΜ-02.1 / 02.2)

Πηγή: `src/pagonis_bim/entoles/tomi.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim tomi [-h] [--axonas {x,y}] [--thesi THESI]
                                  [--fora {+,-}] [--vathos VATHOS]
                                  [--onoma ONOMA] [--klimaka KLIMAKA]
                                  [--anatheorisi ANATHEORISI]
                                  ifc ipoloipa [ipoloipa ...]

positional arguments:
  ifc                   το μοντέλο (.ifc)
  ipoloipa              [ορισμός.json (ορισμός τομής ή όψη ΤΟΜ-01)] φάκελος-
                        εξόδου (ποτέ public)

options:
  -h, --help            show this help message and exit
  --axonas {x,y}        επίπεδο κάθετο στον άξονα x|y του IFC (αντί για
                        ορισμό)
  --thesi THESI         θέση του επιπέδου στον άξονα, σε μέτρα
  --fora {+,-}          Direction: προς το μέρος που ΔΕΝ φαίνεται
  --vathos VATHOS       βάθος σε μέτρα: ως πού σχεδιάζεται ό,τι φαίνεται πίσω
                        (A-SECT-MBND)
  --onoma ONOMA         όνομα τομής (προεπιλογή A-A)
  --klimaka KLIMAKA     παρονομαστής κλίμακας (προεπιλογή 100)
  --anatheorisi ANATHEORISI
                        αναθεώρηση P01 … P99 (κατάσταση S0, ISO 19650)
```
