# `epipla`

έπιπλα και φρεάτια της προμελέτης (DXF) → νέο IFC, ένδειξη PROTASI (ΕΠΙΠ-01)

Πηγή: `src/pagonis_bim/entoles/epipla.py` (ΕΝΤ-01).

```text
usage: python -m pagonis_bim epipla [-h] [--orofos OROFOS]
                                    [--monada-dxf {mm,cm,m}]
                                    dxf ifc exodos

positional arguments:
  dxf                   η κάτοψη (.dxf, μόνο ανάγνωση)
  ifc                   το μοντέλο (.ifc, μόνο ανάγνωση)
  exodos                φάκελος εξόδου: <όνομα>_epipla.ifc + epipla.json (ποτέ
                        κάτω από public)

options:
  -h, --help            show this help message and exit
  --orofos OROFOS       όνομα ή GlobalId του ορόφου της κάτοψης (υποχρεωτικό
                        με > 1 ορόφους)
  --monada-dxf {mm,cm,m}
                        μονάδα του DXF, αν δεν τη λέει το $INSUNITS
```
