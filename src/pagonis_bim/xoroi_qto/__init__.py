"""ΧΩΡ-01 φ.1 (#241): `Qto_SpaceBaseQuantities` από τη γεωμετρία κάθε IfcSpace (νέο IFC).

Ορισμός εμβαδού: ο ίδιος με το ΕΜΒ-01 (#63), καθαρό χώρου κατά DIN 277 (NRF) = εμβαδό της κάτω όψης του στερεού του
χώρου. Εδώ δεν ξαναορίζεται, και η γεωμετρία των χώρων δεν αλλάζει.
"""

from .ypologismos import QTO, Apotelesma, grapse, ypologise

__all__ = ["QTO", "Apotelesma", "grapse", "ypologise"]
