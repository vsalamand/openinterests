"""**L4 — la couche canary.** Elle n'entre jamais dans L1, L2 ni L3.

`MACHINE-V2.md` §2quater.6 gèle L1–L3 **octet pour octet** pour toute la
séquence L4. Ce sous-paquet existe pour que la frontière soit un chemin de
fichiers, et pas une intention : rien ici n'est importé par la machine
gelée, et ce qui est importé DE la machine — `write_durably` en T1b — l'est
sans être recopié.

T1a ne porte que `intention.py` : la fiche, sans aucune E/S.
"""
