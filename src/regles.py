"""Signaux de phishing lisibles (utilises pour expliquer le verdict). Aucun acces reseau."""
import re

import tldextract

from url_features import IP_RE, TLD_SUSPECTS

_extract = tldextract.TLDExtract(suffix_list_urls=())
RACCOURCISSEURS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "ow.ly", "buff.ly",
                   "cutt.ly", "rebrand.ly"}
EXT_DANGEREUSES = {"exe", "scr", "js", "vbs", "bat", "cmd", "iso", "lnk", "jar", "apk"}
EXT_SUSPECTES = {"html", "htm", "zip", "rar", "7z", "docm", "xlsm", "pptm"}

URGENCE = re.compile(
    r"urgent|imm[ée]diat|dans les \d+ ?(heures|h)\b|24 ?heures|expire|dernier avis|sans r[ée]ponse|"
    r"bloqu|suspen|r[ée]sili|within \d+ hours|immediately|act now|final notice|"
    r"will be (blocked|suspended|closed|limited)|expires? today|permanent suspension", re.I)
IDENTIFIANTS = re.compile(
    r"mot de passe|password|identifiants?\b|carte (bancaire|de cr[ée]dit)|credit card|card details|"
    r"coordonn[ée]es bancaires|bank details|\biban\b|\bcvv\b|code (de )?(s[ée]curit[ée]|sms)|"
    r"recovery phrase|phrase de r[ée]cup|v[ée]rifiez vos|verify your|confirmez vos|confirm your|"
    r"connectez-vous avec|sign in with", re.I)
CONFIDENTIEL = re.compile(
    r"confidenti|ne (m')?appelez pas|cannot take calls|ne peux pas t[ée]l[ée]phoner|"
    r"je suis en r[ée]union|i am in a meeting|carte cadeau|gift card", re.I)
MOTS_URL = ("login", "signin", "verify", "secure", "account", "update", "confirm", "billing", "webscr")


def hote_de(url):
    u = re.sub(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", "", str(url).strip())
    return re.split(r"[/?#]", u, maxsplit=1)[0].lower().split("@")[-1].split(":")[0]


def domaine_de(hote):
    r = _extract(hote)
    return (getattr(r, "top_domain_under_public_suffix", None)
            or getattr(r, "registered_domain", "") or hote)


def defang(url):
    """Neutralise une URL pour l'affichage : hxxp://exemple[.]com"""
    return re.sub(r"^http", "hxxp", str(url), flags=re.I).replace(".", "[.]")


def _domaine_adresse(adresse):
    m = re.search(r"@([\w.-]+)", adresse or "")
    return domaine_de(m.group(1).lower()) if m else ""


def signaux(sujet, corps, urls, liens=None, en_tetes=None, pieces_jointes=None):
    s = []

    def ajouter(type_, gravite, description, element=""):
        s.append({"type": type_, "gravite": gravite, "description": description, "element": element})

    for url in dict.fromkeys(urls):
        u = defang(url)[:90]
        hote = hote_de(url)
        sans_schema = re.sub(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", "", url)
        if IP_RE.match(hote):
            ajouter("url", 3, "Le lien pointe vers une adresse IP et non vers un nom de domaine", u)
        if "@" in re.split(r"[/?#]", sans_schema, maxsplit=1)[0]:
            ajouter("url", 3, "Le lien contient un @ qui masque la vraie destination", u)
        dom = domaine_de(hote)
        if dom in RACCOURCISSEURS:
            ajouter("url", 2, "Lien raccourci : la destination reelle est cachee", u)
        if "xn--" in hote:
            ajouter("url", 3, "Nom de domaine en punycode (peut imiter un autre site)", u)
        r = _extract(hote)
        n_sous = len([x for x in r.subdomain.split(".") if x])
        if n_sous >= 3 or hote.count("-") >= 3:
            ajouter("url", 2, "Nom de domaine inhabituel (nombreux sous-domaines ou tirets)", u)
        if r.suffix.split(".")[-1] in TLD_SUSPECTS:
            ajouter("url", 1, "Extension de domaine souvent utilisee pour des abus", u)
        if url.lower().startswith("http://") and any(m in url.lower() for m in MOTS_URL):
            ajouter("url", 2, "Page de connexion ou de verification sans chiffrement (http)", u)

    for texte_affiche, href in (liens or []):
        m = re.search(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", texte_affiche.lower())
        if m and domaine_de(m.group(0)) != domaine_de(hote_de(href)):
            ajouter("url", 3, "Lien trompeur : le texte affiche un autre site que la destination",
                    f"{texte_affiche[:40]} -> {defang(href)[:60]}")

    ent = en_tetes or {}
    dom_from = _domaine_adresse(ent.get("from", ""))
    for cle, nom in (("reply_to", "Reply-To"), ("return_path", "Return-Path")):
        dom = _domaine_adresse(ent.get(cle, ""))
        if dom and dom_from and dom != dom_from:
            ajouter("en-tete", 2, f"{nom} different de l'expediteur affiche", f"{dom_from} / {dom}")
    if re.search(r"(spf|dkim|dmarc)=(fail|softfail|none)", ent.get("auth", ""), re.I):
        ajouter("en-tete", 3, "Echec d'authentification de l'expediteur (SPF, DKIM ou DMARC)", "")

    for nom in (pieces_jointes or []):
        ext = nom.lower().rsplit(".", 1)[-1] if "." in nom else ""
        if ext in EXT_DANGEREUSES:
            ajouter("piece jointe", 3, "Piece jointe executable", nom)
        elif ext in EXT_SUSPECTES:
            ajouter("piece jointe", 2, "Type de piece jointe souvent utilise pour des attaques", nom)

    texte = f"{sujet} {corps}"
    if URGENCE.search(texte):
        ajouter("texte", 2, "Ton d'urgence ou menace de blocage", URGENCE.search(texte).group(0))
    if IDENTIFIANTS.search(texte):
        ajouter("texte", 2, "Demande d'identifiants ou de donnees sensibles", IDENTIFIANTS.search(texte).group(0))
    if CONFIDENTIEL.search(texte):
        ajouter("texte", 2, "Demande confidentielle ou pression typique d'une fraude au president",
                CONFIDENTIEL.search(texte).group(0))
    return sorted(s, key=lambda x: -x["gravite"])
