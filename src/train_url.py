import json
import time

import pandas as pd
import xgboost as xgb

from metriques import afficher, choisir_seuil, evaluer
from url_features import matrice

D = "data/processed/"
t0 = time.time()
train = pd.read_csv(D + "urls_train.csv")
val = pd.read_csv(D + "urls_val.csv")
test = pd.read_csv(D + "urls_test.csv")

print("Extraction des caracteristiques...", flush=True)
X_train, X_val, X_test = (matrice(d["url_norm"]) for d in (train, val, test))
print(f"Fait en {time.time() - t0:.0f} s", flush=True)

modele = xgb.XGBClassifier(
    n_estimators=600, max_depth=8, learning_rate=0.1, subsample=0.8,
    colsample_bytree=0.8, tree_method="hist", eval_metric="aucpr",
    early_stopping_rounds=30, n_jobs=-1, random_state=42,
)
modele.fit(X_train, train["label"], eval_set=[(X_val, val["label"])], verbose=50)

p_val = modele.predict_proba(X_val)[:, 1]
p_test = modele.predict_proba(X_test)[:, 1]
seuil = choisir_seuil(val["label"], p_val)

res_val = evaluer(val["label"], p_val, seuil)
res_test = evaluer(test["label"], p_test, seuil)
afficher("URL / XGBoost : validation", res_val)
afficher("URL / XGBoost : test", res_test)

importance = pd.Series(modele.feature_importances_, index=X_train.columns).sort_values(ascending=False)
print("\nCaracteristiques les plus importantes :")
print(importance.head(10).round(3).to_string())

modele.save_model("models/url_xgb.json")
with open("docs/resultats_url_xgb.json", "w", encoding="utf-8") as f:
    json.dump({"validation": res_val, "test": res_test}, f, indent=2)
print("\nModele et resultats enregistres.")
