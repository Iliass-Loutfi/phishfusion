import json
import os
import sys

import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import GroupShuffleSplit
import joblib

from metriques import afficher, choisir_seuil, evaluer
from text_clean import nettoyer_pour_modele

D = "data/processed/"
VARIANTE = sys.argv[1] if len(sys.argv) > 1 else "propre_synth"   # brut, propre ou propre_synth
print("Variante :", VARIANTE)

df = pd.read_csv(D + "emails.csv", keep_default_na=False)
if "synth" in VARIANTE:
    df = pd.concat([df, pd.read_csv(D + "emails_synth.csv", keep_default_na=False)], ignore_index=True)
    df = df.drop_duplicates("id").reset_index(drop=True)
df["texte"] = (df["sujet"].astype(str) + " . " + df["corps"].astype(str))
if VARIANTE.startswith("propre"):
    df["texte"] = df["texte"].map(nettoyer_pour_modele)

# Decoupage 70/15/15 par campagne (un meme sujet-type reste dans le meme ensemble)
SPLIT = D + f"emails_split_{'synth' if 'synth' in VARIANTE else 'reel'}.csv"
if os.path.exists(SPLIT):
    df = df.merge(pd.read_csv(SPLIT), on="id")
else:
    groupes = np.where(df["campagne"].str.len() < 5, df["id"], df["campagne"])
    gss = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=42)
    i_tr, i_tmp = next(gss.split(df, groups=groupes))
    tmp = df.iloc[i_tmp]
    gss2 = GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=42)
    i_va, i_te = next(gss2.split(tmp, groups=groupes[i_tmp]))
    df["split"] = "train"
    df.loc[tmp.index[i_va], "split"] = "val"
    df.loc[tmp.index[i_te], "split"] = "test"
    df[["id", "split"]].to_csv(SPLIT, index=False)

tr, va, te = (df[df["split"] == s] for s in ("train", "val", "test"))
print("Taille des ensembles :", len(tr), len(va), len(te))
print(pd.crosstab(df["split"], df["label"]), "\n")

mot = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=200000, sublinear_tf=True)
car = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=300000, sublinear_tf=True)
X_tr = sp.hstack([mot.fit_transform(tr["texte"]), car.fit_transform(tr["texte"])]).tocsr()
transformer = lambda d: sp.hstack([mot.transform(d["texte"]), car.transform(d["texte"])]).tocsr()
X_va, X_te = transformer(va), transformer(te)

# Choix de C sur la validation (macro-F1 a 3 classes)
meilleur = None
for C in (1, 10, 100):
    m = LogisticRegression(C=C, max_iter=2000, class_weight="balanced")
    m.fit(X_tr, tr["label"])
    f1 = f1_score(va["label"], m.predict(X_va), average="macro")
    print(f"C = {C:>3}  macro-F1 validation (3 classes) = {f1:.4f}")
    if meilleur is None or f1 > meilleur[0]:
        meilleur = (f1, C, m)
_, C, modele = meilleur
print("C retenu :", C)

idx = list(modele.classes_).index("phishing")
y = lambda d: (d["label"] == "phishing").astype(int).values
p_va = modele.predict_proba(X_va)[:, idx]
p_te = modele.predict_proba(X_te)[:, idx]
seuil = choisir_seuil(y(va), p_va)

print("\nRapport 3 classes (test) :")
print(classification_report(te["label"], modele.predict(X_te), digits=3))
print("Macro-F1 3 classes (test) :", round(f1_score(te["label"], modele.predict(X_te), average="macro"), 4))

res_test = evaluer(y(te), p_te, seuil)
afficher("Texte / TF-IDF + regression logistique : phishing contre le reste (test)", res_test)

# Resultats par origine des donnees
for origine in sorted(te["source"].unique()):
    m = (te["source"] == origine).values
    if m.sum() and y(te)[m].sum() and (1 - y(te)[m]).sum():
        r = evaluer(y(te)[m], p_te[m], seuil)
        print(f"  [{origine:12s}] n={r['n']:5d} recall={r['recall_phishing']} fpr={r['fpr']} pr_auc={r['pr_auc']}")

# FPR separe sur legitime et sur spam : le spam n'est pas du phishing
for classe in ("legitime", "spam"):
    mask = (te["label"] == classe).values
    print(f"  FPR sur {classe:9s} {(p_te[mask] >= seuil).mean():.4f}")

# Diagnostic de fuite : mots les plus associes au phishing
noms = np.concatenate([mot.get_feature_names_out(), car.get_feature_names_out()])
poids = modele.coef_[idx]
print("\nMots/segments les plus associes au phishing :")
print(", ".join(noms[np.argsort(poids)[-25:][::-1]]))
print("Mots/segments les plus associes au non-phishing :")
print(", ".join(noms[np.argsort(poids)[:25]]))

joblib.dump({"mot": mot, "car": car, "modele": modele, "seuil": seuil}, f"models/text_tfidf_lr_{VARIANTE}.joblib")
with open(f"docs/resultats_text_tfidf_lr_{VARIANTE}.json", "w", encoding="utf-8") as f:
    json.dump({"C": C, "test": res_test}, f, indent=2)
print("\nModele et resultats enregistres.")
