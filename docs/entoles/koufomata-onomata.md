# `koufomata-onomata`

ονοματοδοσία μερών κουφώματος: αναφορά + πρόταση· διόρθωση σε νέο IFC (ΚΟΥΦ-01)

Πηγή: `src/pagonis_bim/entoles/koufomata_onomata.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim koufomata-onomata [-h] [--diorthosi] [--force]
                                               ifc exodos

positional arguments:
  ifc          το μοντέλο (.ifc, μόνο ανάγνωση)
  exodos       φάκελος αναφοράς (ποτέ κάτω από public)· με --diorthosi: το ΝΕΟ
               .ifc

options:
  -h, --help   show this help message and exit
  --diorthosi  γράψε νέο IFC με τα ονόματα της πρότασης (έγκριση!)
  --force      αντικατάσταση υπαρχόντων αρχείων εξόδου
```
