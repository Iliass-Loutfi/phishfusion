import time
print("Chargement de pandas...", flush=True)
import pandas as pd

print("Lecture du fichier...", flush=True)
t = time.time()
df = pd.read_csv("data/raw/malicious_phish.csv")
print(f"Fichier lu en {time.time() - t:.1f} s\n", flush=True)

print("Colonnes :", list(df.columns))
print("Lignes :", len(df))
print()
print("Repartition des classes :")
print(df["type"].value_counts())
print()

doublons_exacts = df.duplicated().sum()
urls_dupliquees = df.drop_duplicates()["url"].duplicated().sum()
print("Lignes strictement identiques (url + label) :", doublons_exacts)
print("URL presentes avec plusieurs labels differents :", urls_dupliquees)
print("URL commencant par http :", round(df["url"].str.startswith("http").mean(), 3))
print()
print("5 exemples de phishing :")
print(df[df["type"] == "phishing"]["url"].sample(5, random_state=1).to_string(index=False))
print()
print("5 exemples benign :")
print(df[df["type"] == "benign"]["url"].sample(5, random_state=1).to_string(index=False))
