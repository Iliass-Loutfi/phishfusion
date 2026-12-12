"""Modele URL entraine sur les liens des e-mails reels (meme distribution que l'usage final).
Etiquette d'une URL = etiquette de l'e-mail qui la contient (phishing = 1, legitime ou spam = 0)."""
import json
import sys

import pandas as pd
import xgboost as xgb

from metriques import afficher, choisir_seuil, evaluer
from url_features import matrice

D = "data/processed/"
df = pd.concat([pd.read_csv(D + "emails.csv", keep_default_na=False),
                pd.read_csv(D + "emails_synth.csv", keep_default_na=False)], ignore_index=True)
df = df.drop_duplicates("id").merge(pd.read_csv(D + "emails_split_synth.csv"), on="id")
df = df[df["source"] != "synthetique"]          # uniquement des liens d'e-mails reels
lignes = [(u, int(l == "phishing"), s) for l, s, js in zip(df["label"], df["split"], df["urls"])
          for u in json.loads(js)[:20]]
u = pd.DataFrame(lignes, columns=["url", "y", "split"]).drop_duplicates(["url", "y", "split"])
if u.empty or u["y"].nunique() < 2:
    sys.exit("Pas assez d'URL d'e-mails reels pour entrainer ce modele.")
print("URL par ensemble et classe :")
print(pd.crosstab(u["split"], u["y"]))

tr, va, te = (u[u["split"] == s] for s in ("train", "val", "test"))
Xtr, Xva, Xte = (matrice(d["url"]) for d in (tr, va, te))
m = xgb.XGBClassifier(n_estimators=500, max_depth=6, learning_rate=0.08, subsample=0.8,
                      colsample_bytree=0.8, tree_method="hist", eval_metric="aucpr",
                      early_stopping_rounds=30, n_jobs=-1, random_state=42)
m.fit(Xtr, tr["y"], eval_set=[(Xva, va["y"])], verbose=50)
seuil = choisir_seuil(va["y"], m.predict_proba(Xva)[:, 1])
res = evaluer(te["y"], m.predict_proba(Xte)[:, 1], seuil)
afficher("URL (entrainee sur les liens d'e-mails) : test, niveau URL", res)
m.save_model("models/url_xgb_mail.json")
with open("docs/resultats_url_xgb_mail.json", "w", encoding="utf-8") as f:
    json.dump({"test": res}, f, indent=2)
print("\nModele enregistre : models/url_xgb_mail.json")
