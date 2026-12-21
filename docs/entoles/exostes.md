# `exostes`

εξώστες: φύλλα χωρίς πάχος, ανοιχτά σόκορα / στηθαία· διόρθωση (ΕΞΩ-ΓΕΩ-01)

Πηγή: `src/pagonis_bim/entoles/exostes.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim exostes [-h] [--anatheorisi ANATHEORISI] [--ola]
                                     [--elaxisto-paxos ΚΛΑΣΗ=μ]
                                     [--pigi-paxous PIGI_PAXOUS]
                                     [--diorthosi-paxos μ]
                                     [--exodos-ifc EXODOS_IFC]
                                     [--global-id GLOBAL_ID]
                                     ifc exodos

positional arguments:
  ifc                   το μοντέλο (.ifc, μόνο ανάγνωση)
  exodos                φάκελος αναφοράς (ποτέ κάτω από public)

options:
  -h, --help            show this help message and exit
  --anatheorisi ANATHEORISI
                        π.χ. P04 (γράφεται στο pigi_ifc)
  --ola                 όλα τα στοιχεία των κλάσεων, όχι μόνο όσα λέγονται
                        εξώστες
  --elaxisto-paxos ΚΛΑΣΗ=μ
                        π.χ. IfcSlab=0.12 (θέλει --pigi-paxous)
  --pigi-paxous PIGI_PAXOUS
                        παραπομπή για τα πάχη (σχέδιο / στατική μελέτη)
  --diorthosi-paxos μ   πάχος για τις πλάκες-φύλλα (διόρθωση)
  --exodos-ifc EXODOS_IFC
                        το ΝΕΟ IFC της διόρθωσης (ποτέ το ίδιο με την είσοδο)
  --global-id GLOBAL_ID
                        μόνο αυτά τα στοιχεία στη διόρθωση (επαναλαμβάνεται)
```
