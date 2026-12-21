# `ids`

έλεγχος πληρότητας κατά buildingSMART IDS 1.0 (ifctester), ανά GlobalId (ΣΥΓ-09)

Πηγή: `src/pagonis_bim/entoles/ids.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim ids [-h] [--anatheorisi ANATHEORISI]
                                 ifc kanones exodos

positional arguments:
  ifc                   το μοντέλο (.ifc)
  kanones               οι απαιτήσεις πληροφορίας (.ids, IDS 1.0)
  exodos                φάκελος εξόδου (ποτέ κάτω από public)

options:
  -h, --help            show this help message and exit
  --anatheorisi ANATHEORISI
                        π.χ. P03 (γράφεται στο pigi_ifc)
```
