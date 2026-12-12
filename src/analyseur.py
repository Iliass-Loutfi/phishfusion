"""Analyse complete d'un e-mail : scores texte et URL, fusion, signaux, explication, conseils.
Aucune URL n'est visitee ni resolue."""
import re

import joblib
import numpy as np
import scipy.sparse as sp
import xgboost as xgb

from parser_eml import URL_RE, lire_eml_complet, nettoyer
from regles import defang, signaux
from text_clean import nettoyer_pour_modele
from url_features import matrice


def _logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def caracteristiques_fusion(p_texte, p_url, a_url, r_url=None, r_txt=None):
    """Memes colonnes a l'entrainement et a l'analyse (r_* : indices des regles)."""
    n = len(np.asarray(p_texte))
    r_url = np.zeros(n) if r_url is None else np.asarray(r_url, float)
    r_txt = np.zeros(n) if r_txt is None else np.asarray(r_txt, float)
    return np.column_stack([_logit(np.asarray(p_texte, float)),
                            np.where(np.asarray(a_url) == 1, _logit(np.asarray(p_url, float)), 0.0),
                            np.asarray(a_url, float), r_url, r_txt])


def resume_regles(signaux_liste):
    """Gravite maximale des signaux d'URL (0 a 3) et nombre de signaux de texte."""
    r_url = max([s["gravite"] for s in signaux_liste if s["type"] == "url"], default=0)
    r_txt = len([s for s in signaux_liste if s["type"] == "texte"])
    return r_url, r_txt


CONSEILS_BASE = [
    "Ne cliquez sur aucun lien et n'ouvrez aucune piece jointe tant que le message n'est pas verifie.",
    "Contactez l'expediteur par un autre canal (telephone, site officiel saisi a la main) pour confirmer.",
]
CONSEILS = {
    "identifiants": "Ne saisissez jamais de mot de passe ou de donnees bancaires depuis un lien recu par e-mail.",
    "url": "Comparez le nom de domaine du lien avec le site officiel : un domaine different est un signal d'alerte.",
    "en-tete": "Verifiez l'adresse reelle de l'expediteur (pas seulement son nom affiche).",
    "piece jointe": "N'ouvrez pas la piece jointe ; faites-la analyser par votre service informatique.",
    "urgence": "Une demande pressante est une technique classique : prenez le temps de verifier.",
}
APRES = "Si vous avez deja clique ou saisi des informations : changez votre mot de passe et signalez-le a votre service informatique."


class Analyseur:
    def __init__(self):
        self.fusion = joblib.load("models/fusion.joblib")
        self.tfidf = joblib.load("models/text_tfidf_lr_propre_synth.joblib")
        self.url = xgb.XGBClassifier()
        self.url.load_model(self.fusion.get("url_modele", "models/url_xgb.json"))
        self._emb = None
        if self.fusion["texte"] == "emb":
            from embedding_utils import charger
            self._emb = joblib.load("models/text_emb_lr.joblib")
            self._tok, self._mod = charger(self._emb["nom"])

    # --- scores -----------------------------------------------------------
    def _x_tfidf(self, texte):
        t = self.tfidf
        return sp.hstack([t["mot"].transform([texte]), t["car"].transform([texte])]).tocsr()

    def p_texte(self, texte):
        if self._emb is not None:
            from embedding_utils import embeddings
            m = self._emb["modele"]
            return float(m.predict_proba(embeddings([texte], self._tok, self._mod))[0, list(m.classes_).index("phishing")])
        m = self.tfidf["modele"]
        return float(m.predict_proba(self._x_tfidf(texte))[0, list(m.classes_).index("phishing")])

    def p_url(self, urls):
        return float(self.url.predict_proba(matrice(urls[:30]))[:, 1].max()) if urls else None

    def mots_indicatifs(self, texte, n=6):
        """Mots du message qui poussent le plus le modele TF-IDF vers 'phishing'."""
        t = self.tfidf
        m = t["modele"]
        idx = list(m.classes_).index("phishing")
        x = t["mot"].transform([texte])
        coef = m.coef_[idx][: x.shape[1]]
        contrib = x.multiply(coef).tocoo()
        noms = t["mot"].get_feature_names_out()
        paires = sorted(zip(contrib.data, contrib.col), reverse=True)
        mots = [noms[c] for v, c in paires if v > 0 and " " not in noms[c] and len(noms[c]) > 3]
        return mots[:n]

    # --- analyse ----------------------------------------------------------
    def analyser(self, sujet="", corps="", urls=None, liens=None, en_tetes=None, pieces_jointes=None):
        urls = list(dict.fromkeys((urls or []) + URL_RE.findall(corps or "")))
        texte = nettoyer_pour_modele(nettoyer(sujet or "") + " . " + nettoyer(corps or ""))
        sig = signaux(sujet or "", corps or "", urls, liens, en_tetes, pieces_jointes)

        if len(texte.split()) < 3 and not urls:
            return {"score_risque": None, "niveau": "indetermine",
                    "verdict": "Contenu insuffisant pour une analyse fiable.",
                    "scores": {"texte": None, "url": None, "fusion": None},
                    "signaux": sig, "mots_indicatifs": [], "urls": [defang(u) for u in urls],
                    "explication": "Le message est vide ou trop court : aucun verdict n'est donne.",
                    "conseils": CONSEILS_BASE}

        p_t, p_u = self.p_texte(texte), self.p_url(urls)
        a_url = int(p_u is not None)
        r_url, r_txt = resume_regles(sig)
        X = caracteristiques_fusion([p_t], [p_u if a_url else 0.5], [a_url], [r_url], [r_txt])
        p = float(self.fusion["modele"].predict_proba(X)[0, 1])
        niveau = "eleve" if p >= self.fusion["seuil_haut"] else "suspect" if p >= self.fusion["seuil_bas"] else "faible"
        mots = self.mots_indicatifs(texte)
        res = {
            "score_risque": int(round(100 * p)), "niveau": niveau,
            "verdict": {"eleve": "Forte probabilite de phishing",
                        "suspect": "E-mail suspect : a verifier avant toute action",
                        "faible": "Aucun indice fort de phishing detecte"}[niveau],
            "scores": {"texte": round(p_t, 3), "url": None if p_u is None else round(p_u, 3), "fusion": round(p, 3)},
            "signaux": sig, "mots_indicatifs": mots, "urls": [defang(u) for u in urls],
        }
        res["explication"] = self._explication(res, a_url)
        res["conseils"] = self._conseils(res)
        return res

    def analyser_eml(self, source):
        d = lire_eml_complet(source)
        return self.analyser(d["sujet"], d["corps"], d["urls"], d["liens"], d["en_tetes"], d["pieces_jointes"])

    # --- textes -----------------------------------------------------------
    def _explication(self, r, a_url):
        s = r["scores"]
        phrases = [f"Score de risque : {r['score_risque']}/100 ({r['niveau']}). "
                   f"Le contenu du message obtient {round(100 * s['texte'])}/100"
                   + (f" et les liens {round(100 * s['url'])}/100." if a_url else " ; le message ne contient aucun lien.")]
        if r["signaux"]:
            top = "; ".join(x["description"].lower() for x in r["signaux"][:3])
            phrases.append(f"Indices releves : {top}.")
        else:
            phrases.append("Aucun indice explicite (lien suspect, urgence, demande d'identifiants) n'a ete releve.")
        if r["mots_indicatifs"]:
            phrases.append("Mots du message les plus associes au phishing par le modele : "
                           + ", ".join(r["mots_indicatifs"]) + ".")
        if r["niveau"] != "faible" and not a_url:
            phrases.append("Sans lien, le verdict repose uniquement sur le texte : verifiez aupres de l'expediteur.")
        if r["niveau"] == "faible" and r["signaux"]:
            phrases.append("Le score reste bas malgre ces indices : ils ne suffisent pas a eux seuls a conclure.")
        return " ".join(phrases)

    def _conseils(self, r):
        types = {x["type"] for x in r["signaux"]}
        descr = " ".join(x["description"] for x in r["signaux"])
        c = list(CONSEILS_BASE) if r["niveau"] != "faible" else ["Restez attentif : en cas de doute, verifiez aupres de l'expediteur."]
        if "identifiants" in descr.lower():
            c.append(CONSEILS["identifiants"])
        for t in ("url", "en-tete", "piece jointe"):
            if t in types:
                c.append(CONSEILS[t])
        if "urgence" in descr.lower():
            c.append(CONSEILS["urgence"])
        if r["niveau"] != "faible":
            c.append(APRES)
        return c
