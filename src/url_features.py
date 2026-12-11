import math
import re
from collections import Counter
from functools import lru_cache

import pandas as pd
import tldextract

_extract = tldextract.TLDExtract(suffix_list_urls=())  # hors ligne

MOTS_SUSPECTS = ("login", "signin", "secure", "account", "update", "verify", "confirm",
                 "bank", "paypal", "password", "webscr", "ebay", "support", "billing")
TLD_SUSPECTS = {"xyz", "top", "tk", "ml", "ga", "cf", "gq", "click", "link", "icu",
                "buzz", "online", "site", "live", "info", "work", "club"}
IP_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def normaliser(url):
    """Meme normalisation que prepare_urls.py : sans schema ni www."""
    url = re.sub(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", "", str(url).strip())
    return re.sub(r"^www\.", "", url)


def entropie(s):
    if not s:
        return 0.0
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values())


@lru_cache(maxsize=500000)
def _hote(hote):
    r = _extract(hote)
    tld = r.suffix
    domaine = getattr(r, "top_domain_under_public_suffix", None) or getattr(r, "registered_domain", "")
    sous = [s for s in r.subdomain.split(".") if s]
    return tld, domaine, len(sous)


def extraire(url_norm):
    u = url_norm.lower()
    hote_brut = re.split(r"[/?#]", u, maxsplit=1)[0]
    reste = u[len(hote_brut):]
    a_arobase = "@" in hote_brut
    hote = hote_brut.split("@")[-1]
    a_port = ":" in hote
    hote = hote.split(":")[0]
    chemin, _, requete = reste.partition("?")
    tld, domaine, n_sous = _hote(hote)
    segments = [s for s in re.split(r"[/?&=._-]", u) if s]
    n_chiffres = sum(c.isdigit() for c in u)
    return {
        "longueur_url": len(u),
        "longueur_hote": len(hote),
        "longueur_chemin": len(chemin),
        "longueur_requete": len(requete),
        "n_points_hote": hote.count("."),
        "n_tirets_hote": hote.count("-"),
        "n_chiffres_hote": sum(c.isdigit() for c in hote),
        "n_sous_domaines": n_sous,
        "longueur_domaine": len(domaine),
        "longueur_tld": len(tld),
        "tld_suspect": int(tld.split(".")[-1] in TLD_SUSPECTS),
        "hote_est_ip": int(bool(IP_RE.match(hote))),
        "a_arobase": int(a_arobase),
        "a_port": int(a_port),
        "n_slash": u.count("/"),
        "n_param": requete.count("=") if requete else 0,
        "n_pourcent": u.count("%"),
        "n_chiffres_url": n_chiffres,
        "ratio_chiffres": n_chiffres / max(len(u), 1),
        "entropie_hote": entropie(hote),
        "entropie_url": entropie(u),
        "mots_suspects_hote": sum(m in hote for m in MOTS_SUSPECTS),
        "mots_suspects_chemin": sum(m in reste for m in MOTS_SUSPECTS),
        "longueur_max_segment": max((len(s) for s in segments), default=0),
        "extension_exe_zip": int(bool(re.search(r"\.(exe|zip|scr|apk|rar)(\?|$)", u))),
    }


def matrice(urls):
    """Convertit une serie d'URL en tableau de caracteristiques."""
    return pd.DataFrame([extraire(normaliser(u)) for u in urls])
