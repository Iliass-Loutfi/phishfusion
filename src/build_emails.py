import email
import email.policy
import glob
import hashlib
import json
import mailbox
import os
import re

import pandas as pd
from bs4 import BeautifulSoup

RAW = "data/raw/"
OUT = "data/processed/emails.csv"

DOSSIERS = {
    "easy_ham": "legitime",
    "easy_ham_2": "legitime",
    "hard_ham": "legitime",
    "spam": "spam",
    "spam_2": "spam",
}

URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
MAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def partie_texte(part):
    try:
        contenu = part.get_content()
    except Exception:
        payload = part.get_payload(decode=True) or b""
        contenu = payload.decode("utf-8", errors="replace")
    return contenu if isinstance(contenu, str) else ""


def analyser(msg):
    """Retourne (sujet, corps, liste d'URL). Aucune URL n'est visitee."""
    sujet = str(msg.get("subject", "") or "")
    textes, urls = [], []
    for part in msg.walk():
        if part.is_multipart() or part.get_content_maintype() != "text":
            continue
        sous_type = part.get_content_subtype()
        brut = partie_texte(part)
        if sous_type == "html":
            soupe = BeautifulSoup(brut, "html.parser")
            urls += [a["href"] for a in soupe.find_all("a", href=True)
                     if a["href"].lower().startswith("http")]
            textes.append(soupe.get_text(" "))
        elif sous_type == "plain":
            textes.append(brut)
    corps = "\n".join(textes)
    urls += URL_RE.findall(corps)
    urls = list(dict.fromkeys(u.strip() for u in urls))
    return sujet, corps, urls


def nettoyer(texte):
    texte = URL_RE.sub(" <URL> ", texte)
    texte = MAIL_RE.sub(" <EMAIL> ", texte)
    texte = re.sub(r"\s+", " ", texte).strip()
    return texte[:5000]


def lignes():
    # SpamAssassin : un fichier par message
    for dossier, label in DOSSIERS.items():
        for chemin in glob.glob(os.path.join(RAW, dossier, "*")):
            if os.path.basename(chemin).startswith("cmds") or not os.path.isfile(chemin):
                continue
            try:
                with open(chemin, "rb") as f:
                    msg = email.message_from_binary_file(f, policy=email.policy.default)
                yield dossier, label, "", msg
            except Exception:
                continue
    # Nazario : un fichier mbox par annee
    for chemin in sorted(glob.glob(os.path.join(RAW, "phishing-20*"))):
        annee = os.path.basename(chemin).split("-")[1]
        for brut in mailbox.mbox(chemin):
            try:
                msg = email.message_from_bytes(brut.as_bytes(), policy=email.policy.default)
                yield "nazario", "phishing", annee, msg
            except Exception:
                continue


donnees = []
for source, label, annee, msg in lignes():
    try:
        sujet, corps, urls = analyser(msg)
    except Exception:
        continue
    corps_net, sujet_net = nettoyer(corps), nettoyer(sujet)
    if len(corps_net) < 20:
        continue
    cle = hashlib.md5((sujet_net + corps_net).lower().encode("utf-8", "ignore")).hexdigest()
    campagne = re.sub(r"\d+", "", sujet_net.lower())[:60]
    donnees.append({
        "id": cle, "source": source, "label": label, "annee": annee,
        "sujet": sujet_net, "corps": corps_net,
        "urls": json.dumps(urls), "n_urls": len(urls), "campagne": campagne,
    })

df = pd.DataFrame(donnees)
avant = len(df)
df = df.drop_duplicates("id").reset_index(drop=True)
print(f"Messages lus : {avant}, apres suppression des doublons : {len(df)}\n")
print(df.groupby(["label", "source"]).size(), "\n")
print("Part des messages avec au moins une URL, par classe :")
print(df.groupby("label")["n_urls"].apply(lambda s: round((s > 0).mean(), 3)), "\n")
print("Longueur mediane du corps (caracteres), par classe :")
print(df.groupby("label")["corps"].apply(lambda s: int(s.str.len().median())))
df.to_csv(OUT, index=False)
print("\nFichier ecrit :", OUT)
