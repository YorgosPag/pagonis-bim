# `limnasmata`

κλίσεις και λιμνάσματα εκτεθειμένων επιφανειών από το IFC (ΛΙΜ-01)

Πηγή: `src/pagonis_bim/entoles/limnasmata.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim limnasmata [-h] [--elaxisti-klisi ELAXISTI_KLISI]
                                        [--anatheorisi ANATHEORISI]
                                        ifc exodos

positional arguments:
  ifc                   το μοντέλο (.ifc)
  exodos                φάκελος εξόδου (ποτέ κάτω από public)

options:
  -h, --help            show this help message and exit
  --elaxisti-klisi ELAXISTI_KLISI
                        ελάχιστη κλίση σε % (προεπιλογή 2, Κ-105)
  --anatheorisi ANATHEORISI
                        π.χ. P03 (γράφεται στο pigi_ifc)
```
