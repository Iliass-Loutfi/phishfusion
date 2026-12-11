import pandas as pd
import tldextract
from sklearn.model_selection import GroupShuffleSplit

RAW = "data/raw/malicious_phish.csv"
OUT = "data/processed/"

# tldextract hors ligne (liste de suffixes integree)
extract = tldextract.TLDExtract(suffix_list_urls=())

df = pd.read_csv(RAW)
df = df[df["type"].isin(["benign", "phishing"])].copy()
df["url"] = df["url"].astype(str).str.strip()
print("Lignes benign + phishing :", len(df))

# 1. Fuite de source : proportion d'URL avec schema, par classe
print("\nURL commencant par http, par classe :")
print(df.groupby("type")["url"].apply(lambda s: s.str.startswith("http").mean().round(3)))

# 2. Normalisation : retrait du schema et du www. (identique a l'inference)
df["url_norm"] = (
    df["url"]
    .str.replace(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", "", regex=True)
    .str.replace(r"^www\.", "", regex=True)
)
df = df[df["url_norm"].str.len() > 3]

# 3. Doublons et labels contradictoires
paires = df.drop_duplicates(["url_norm", "type"])
contradictoires = paires["url_norm"].duplicated(keep=False)
print("\nURL a labels contradictoires supprimees :", int(contradictoires.sum()))
df = paires[~contradictoires].copy()
df["label"] = (df["type"] == "phishing").astype(int)
print("Lignes apres nettoyage :", len(df))

# 4. Domaine enregistre (pour separer train / val / test par domaine)
df["host"] = df["url_norm"].str.split(r"[/?#]", n=1, regex=True).str[0].str.lower()
hotes = df["host"].unique()
def domaine(h):
    r = extract(h)
    d = getattr(r, "top_domain_under_public_suffix", None) or getattr(r, "registered_domain", "")
    return d or h

mapping = {h: domaine(h) for h in hotes}
df["domain"] = df["host"].map(mapping)
print("Domaines distincts :", df["domain"].nunique())

# 5. Decoupage 70 / 15 / 15 sans domaine commun entre les ensembles
gss = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=42)
i_train, i_tmp = next(gss.split(df, groups=df["domain"]))
train, tmp = df.iloc[i_train], df.iloc[i_tmp]
gss2 = GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=42)
i_val, i_test = next(gss2.split(tmp, groups=tmp["domain"]))
val, test = tmp.iloc[i_val], tmp.iloc[i_test]

cols = ["url_norm", "label", "domain"]
for nom, d in [("train", train), ("val", val), ("test", test)]:
    d[cols].to_csv(f"{OUT}urls_{nom}.csv", index=False)
    print(f"{nom}: {len(d)} lignes, phishing = {d['label'].mean():.3f}")

chevauchement = (set(train["domain"]) & set(val["domain"])) | \
                (set(train["domain"]) & set(test["domain"])) | \
                (set(val["domain"]) & set(test["domain"]))
print("Domaines communs entre ensembles :", len(chevauchement))
