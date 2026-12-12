"""Analyse tous les .eml d'un dossier (sous-dossiers legitime/ et phishing/) et ecrit un rapport HTML par e-mail."""
import glob
import os
import sys

from analyseur import Analyseur
from parser_eml import lire_eml_complet
from rapport import rapport_html

racine = sys.argv[1] if len(sys.argv) > 1 else "data/stress"
os.makedirs("docs/rapports", exist_ok=True)
an = Analyseur()
lignes = []
for attendu in ("legitime", "phishing"):
    for chemin in sorted(glob.glob(os.path.join(racine, attendu, "*.eml"))):
        d = lire_eml_complet(chemin)
        res = an.analyser(d["sujet"], d["corps"], d["urls"], d["liens"], d["en_tetes"], d["pieces_jointes"])
        nom = f"docs/rapports/{attendu}_{os.path.splitext(os.path.basename(chemin))[0]}.html"
        with open(nom, "w", encoding="utf-8") as f:
            f.write(rapport_html(res, d["sujet"]))
        lignes.append((attendu, d["sujet"][:40], res["score_risque"], res["niveau"], len(res["signaux"])))

print(f"{'attendu':10s} {'sujet':40s} {'score':>5s}  {'niveau':8s} signaux")
for a, s, sc, n, k in lignes:
    print(f"{a:10s} {s:40s} {str(sc):>5s}  {n:8s} {k}")
ph = [l for l in lignes if l[0] == "phishing"]
lg = [l for l in lignes if l[0] == "legitime"]
if ph and lg:
    print(f"\nPhishing signale (suspect ou eleve) : {sum(l[3] != 'faible' for l in ph)}/{len(ph)}"
          f" | classe 'eleve' : {sum(l[3] == 'eleve' for l in ph)}/{len(ph)}")
    print(f"Legitimes signales (suspect ou eleve) : {sum(l[3] != 'faible' for l in lg)}/{len(lg)}"
          f" | classes 'eleve' : {sum(l[3] == 'eleve' for l in lg)}/{len(lg)}")
print("Rapports HTML dans docs/rapports")
