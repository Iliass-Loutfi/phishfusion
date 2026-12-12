"""Teste les modeles sur des e-mails modernes qui n'ont pas servi a l'entrainement."""
import glob
import os
import sys

import joblib
import pandas as pd
import xgboost as xgb

from parser_eml import lire_eml
from url_features import matrice

VARIANTE = sys.argv[1] if len(sys.argv) > 1 else "propre_synth"
print("Modele texte :", VARIANTE)
if VARIANTE == "emb":
    from embedding_utils import charger, embeddings
    txt = joblib.load("models/text_emb_lr.joblib")
    tok, mod = charger(txt["nom"])
else:
    txt = joblib.load(f"models/text_tfidf_lr_{VARIANTE}.joblib")
import scipy.sparse as sp
idx = list(txt["modele"].classes_).index("phishing")
url_model = xgb.XGBClassifier()
url_model.load_model("models/url_xgb.json")

lignes = []
for attendu in ("legitime", "phishing"):
    for chemin in sorted(glob.glob(f"data/stress/{attendu}/*.eml")):
        sujet, texte, urls = lire_eml(chemin)
        if VARIANTE == "emb":
            X = embeddings([texte], tok, mod)
        else:
            X = sp.hstack([txt["mot"].transform([texte]), txt["car"].transform([texte])]).tocsr()
        p_txt = float(txt["modele"].predict_proba(X)[0, idx])
        p_url = float(url_model.predict_proba(matrice(urls))[:, 1].max()) if urls else None
        lignes.append({"attendu": attendu, "sujet": sujet[:42], "p_texte": round(p_txt, 3),
                       "p_url": None if p_url is None else round(p_url, 3)})

df = pd.DataFrame(lignes)
pd.set_option("display.width", 200)
print(df.to_string(index=False))
seuil = txt["seuil"]
print(f"\nSeuil texte : {seuil:.3f}")
ph, lg = df[df.attendu == "phishing"], df[df.attendu == "legitime"]
print(f"Texte : phishing detectes {(ph.p_texte >= seuil).sum()}/{len(ph)}, "
      f"faux positifs {(lg.p_texte >= seuil).sum()}/{len(lg)}")
