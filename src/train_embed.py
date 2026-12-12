"""Texte ameliore : embeddings multilingues + regression logistique."""
import json
import os
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score

from embedding_utils import NOM_PAR_DEFAUT, charger, embeddings
from metriques import afficher, choisir_seuil, evaluer
from text_clean import nettoyer_pour_modele

NOM = sys.argv[1] if len(sys.argv) > 1 else NOM_PAR_DEFAUT
D = "data/processed/"
CACHE = D + "emb_cache.npz"

df = pd.concat([pd.read_csv(D + "emails.csv", keep_default_na=False),
                pd.read_csv(D + "emails_synth.csv", keep_default_na=False)], ignore_index=True)
df = df.drop_duplicates("id").merge(pd.read_csv(D + "emails_split_synth.csv"), on="id").reset_index(drop=True)
df["texte"] = (df["sujet"].astype(str) + " . " + df["corps"].astype(str)).map(nettoyer_pour_modele)
print("E-mails :", len(df), "| modele d'embedding :", NOM)

# Calcul des embeddings (mis en cache : une seule fois)
cache = {}
if os.path.exists(CACHE):
    z = np.load(CACHE, allow_pickle=True)
    if str(z["nom"]) == NOM:
        cache = dict(zip(z["ids"], z["X"]))
manquants = [i for i in df.index if df.at[i, "id"] not in cache]
if manquants:
    print(f"Calcul de {len(manquants)} embeddings (quelques minutes sur CPU)...", flush=True)
    tok, mod = charger(NOM)
    X_new = embeddings(df.loc[manquants, "texte"].tolist(), tok, mod, verbeux=True)
    cache.update({df.at[i, "id"]: x for i, x in zip(manquants, X_new)})
    np.savez(CACHE, ids=np.array(list(cache.keys())), X=np.vstack(list(cache.values())), nom=NOM)
X = np.vstack([cache[i] for i in df["id"]])

tr, va, te = (df["split"] == s for s in ("train", "val", "test"))
meilleur = None
for C in (0.1, 1, 10, 100):
    m = LogisticRegression(C=C, max_iter=3000, class_weight="balanced")
    m.fit(X[tr], df.loc[tr, "label"])
    f1 = f1_score(df.loc[va, "label"], m.predict(X[va]), average="macro")
    print(f"C = {C:>5}  macro-F1 validation (3 classes) = {f1:.4f}")
    if meilleur is None or f1 > meilleur[0]:
        meilleur = (f1, C, m)
_, C, modele = meilleur
print("C retenu :", C)

idx = list(modele.classes_).index("phishing")
y = lambda mask: (df.loc[mask, "label"] == "phishing").astype(int).values
p_va = modele.predict_proba(X[va])[:, idx]
p_te = modele.predict_proba(X[te])[:, idx]
seuil = choisir_seuil(y(va), p_va)

print("\nRapport 3 classes (test) :")
print(classification_report(df.loc[te, "label"], modele.predict(X[te]), digits=3))
res = evaluer(y(te), p_te, seuil)
afficher("Texte / embeddings + regression logistique : phishing contre le reste (test)", res)

te_df = df[te]
for origine in sorted(te_df["source"].unique()):
    msk = (te_df["source"] == origine).values
    yy = y(te)[msk]
    if yy.sum() and (1 - yy).sum():
        r = evaluer(yy, p_te[msk], seuil)
        print(f"  [{origine:12s}] n={r['n']:5d} recall={r['recall_phishing']} fpr={r['fpr']} pr_auc={r['pr_auc']}")
for classe in ("legitime", "spam"):
    msk = (te_df["label"] == classe).values
    print(f"  FPR sur {classe:9s} {(p_te[msk] >= seuil).mean():.4f}")

joblib.dump({"modele": modele, "seuil": seuil, "nom": NOM}, "models/text_emb_lr.joblib")
with open("docs/resultats_text_emb_lr.json", "w", encoding="utf-8") as f:
    json.dump({"C": C, "nom": NOM, "test": res}, f, indent=2)
print("\nModele et resultats enregistres.")
