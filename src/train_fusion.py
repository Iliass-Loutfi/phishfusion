"""Fusion texte + URL + regles, et ablation.
Usage : python src\\train_fusion.py [tfidf|emb] [iscx|mail]"""
import json
import sys

import joblib
import numpy as np
import pandas as pd
import scipy.sparse as sp
import xgboost as xgb
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_curve

from analyseur import caracteristiques_fusion, resume_regles
from metriques import afficher, choisir_seuil, evaluer
from regles import signaux
from text_clean import nettoyer_pour_modele
from url_features import matrice

TEXTE = sys.argv[1] if len(sys.argv) > 1 else "tfidf"
MODELE_URL = {"iscx": "models/url_xgb.json", "mail": "models/url_xgb_mail.json"}[sys.argv[2] if len(sys.argv) > 2 else "iscx"]
D = "data/processed/"

df = pd.concat([pd.read_csv(D + "emails.csv", keep_default_na=False),
                pd.read_csv(D + "emails_synth.csv", keep_default_na=False)], ignore_index=True)
df = df.drop_duplicates("id").merge(pd.read_csv(D + "emails_split_synth.csv"), on="id").reset_index(drop=True)
df["y"] = (df["label"] == "phishing").astype(int)
df["texte"] = (df["sujet"].astype(str) + " . " + df["corps"].astype(str)).map(nettoyer_pour_modele)
print("E-mails :", len(df), "| texte :", TEXTE, "| modele URL :", MODELE_URL)

# Score texte
if TEXTE == "tfidf":
    b = joblib.load("models/text_tfidf_lr_propre_synth.joblib")
    X = sp.hstack([b["mot"].transform(df["texte"]), b["car"].transform(df["texte"])]).tocsr()
else:
    b = joblib.load("models/text_emb_lr.joblib")
    z = np.load(D + "emb_cache.npz", allow_pickle=True)
    cache = dict(zip(z["ids"], z["X"]))
    X = np.vstack([cache[i] for i in df["id"]])
df["p_texte"] = b["modele"].predict_proba(X)[:, list(b["modele"].classes_).index("phishing")]

# Score URL (maximum sur les liens) et indices des regles
mu = xgb.XGBClassifier()
mu.load_model(MODELE_URL)
listes = df["urls"].map(lambda s: json.loads(s)[:20])
paires = [(i, u) for i, l in listes.items() for u in l]
p = mu.predict_proba(matrice([u for _, u in paires]))[:, 1] if paires else []
p_url = pd.Series(p, index=[i for i, _ in paires], dtype=float).groupby(level=0).max()
df["p_url"] = p_url.reindex(df.index)
df["a_url"] = df["p_url"].notna().astype(int)
df["p_url"] = df["p_url"].fillna(0.5)
rr = [resume_regles(signaux(df.at[i, "sujet"], df.at[i, "corps"], listes[i])) for i in df.index]
df["r_url"], df["r_txt"] = [r[0] for r in rr], [r[1] for r in rr]

va0 = df[df["split"] == "val"]
print("Validation :", len(va0), "| test :", int((df['split'] == 'test').sum()))
col = lambda d: caracteristiques_fusion(d["p_texte"], d["p_url"], d["a_url"], d["r_url"], d["r_txt"])


def ajuster(nom, colonnes):
    m = LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000).fit(col(va0)[:, colonnes], va0["y"])
    df[nom] = m.predict_proba(col(df)[:, colonnes])[:, 1]
    return m


ajuster("p_regles", [2, 3, 4])                 # regles seules
ajuster("p_fusion_sans_regles", [0, 1, 2])     # texte + URL
fus = ajuster("p_fusion", [0, 1, 2, 3, 4])     # texte + URL + regles
fus_bundle = LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000).fit(col(va0), va0["y"])
print("Coefficients [texte, url, a_url, regles_url, regles_texte] :", fus_bundle.coef_.round(3))
df["p_fusion"] = fus_bundle.predict_proba(col(df))[:, 1]

va, te = df[df["split"] == "val"], df[df["split"] == "test"]
seuil_haut = choisir_seuil(va["y"], va["p_fusion"])
prec, rap, seuils = precision_recall_curve(va["y"], va["p_fusion"])
ok = [t for t, r in zip(seuils, rap[:-1]) if r >= 0.995]
seuil_bas = float(min(max(ok), seuil_haut / 2)) if ok else float(seuil_haut / 3)   # zone de doute : "suspect"

lignes = [("texte seul", "p_texte"), ("URL seule (XGBoost)", "p_url"), ("regles seules", "p_regles"),
          ("texte + URL", "p_fusion_sans_regles"), ("fusion complete (texte+URL+regles)", "p_fusion")]
resultats = {}
sous = te[te["a_url"] == 1]
for nom, c in lignes:
    t = choisir_seuil(va["y"], va[c])
    resultats[nom] = {"tous": evaluer(te["y"], te[c], t), "avec_url": evaluer(sous["y"], sous[c], t)}
print("\nAblation (test, tous les e-mails) :")
print(pd.DataFrame({k: v["tous"] for k, v in resultats.items()}).T[
    ["macro_f1", "recall_phishing", "fpr", "pr_auc"]].to_string())
print("\nAblation (test, e-mails avec URL uniquement) :")
print(pd.DataFrame({k: v["avec_url"] for k, v in resultats.items()}).T[
    ["macro_f1", "recall_phishing", "fpr", "pr_auc"]].to_string())
print("\nFusion complete par origine des donnees :")
t = choisir_seuil(va["y"], va["p_fusion"])
for o in sorted(te["source"].unique()):
    m = te[te["source"] == o]
    if m["y"].sum() and (1 - m["y"]).sum():
        r = evaluer(m["y"], m["p_fusion"], t)
        print(f"  [{o:12s}] n={r['n']:5d} recall={r['recall_phishing']} fpr={r['fpr']} pr_auc={r['pr_auc']}")

joblib.dump({"modele": fus_bundle, "seuil_haut": float(seuil_haut), "seuil_bas": seuil_bas,
             "texte": TEXTE, "url_modele": MODELE_URL}, "models/fusion.joblib")
with open(f"docs/ablation_{TEXTE}_{sys.argv[2] if len(sys.argv) > 2 else 'iscx'}.json", "w", encoding="utf-8") as f:
    json.dump({"texte": TEXTE, "url_modele": MODELE_URL, "seuil_haut": seuil_haut,
               "seuil_bas": seuil_bas, "resultats": resultats}, f, indent=2)
print(f"\nSeuils de niveau : suspect >= {seuil_bas:.3f}, eleve >= {seuil_haut:.3f}")
print("Fusion enregistree.")
