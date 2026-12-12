"""Lecture d'un .eml : sujet, corps et URL (aucune URL n'est visitee)."""
import email
import email.policy
import re

from bs4 import BeautifulSoup

from text_clean import nettoyer_pour_modele

URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
MAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _texte(part):
    try:
        contenu = part.get_content()
    except Exception:
        contenu = (part.get_payload(decode=True) or b"").decode("utf-8", errors="replace")
    return contenu if isinstance(contenu, str) else ""


def analyser(msg):
    sujet = str(msg.get("subject", "") or "")
    textes, urls = [], []
    for part in msg.walk():
        if part.is_multipart() or part.get_content_maintype() != "text":
            continue
        brut = _texte(part)
        if part.get_content_subtype() == "html":
            soupe = BeautifulSoup(brut, "html.parser")
            urls += [a["href"] for a in soupe.find_all("a", href=True)
                     if a["href"].lower().startswith("http")]
            textes.append(soupe.get_text(" "))
        elif part.get_content_subtype() == "plain":
            textes.append(brut)
    corps = "\n".join(textes)
    urls += URL_RE.findall(corps)
    return sujet, corps, list(dict.fromkeys(u.strip() for u in urls))


def nettoyer(texte):
    texte = URL_RE.sub(" <URL> ", texte)
    texte = MAIL_RE.sub(" <EMAIL> ", texte)
    return re.sub(r"\s+", " ", texte).strip()[:5000]


def lire_eml(chemin):
    """Retourne (sujet, texte_pour_le_modele, urls)."""
    with open(chemin, "rb") as f:
        msg = email.message_from_binary_file(f, policy=email.policy.default)
    sujet, corps, urls = analyser(msg)
    texte = nettoyer_pour_modele(nettoyer(sujet) + " . " + nettoyer(corps))
    return sujet, texte, urls


def _message(source):
    if isinstance(source, (bytes, bytearray)):
        return email.message_from_bytes(bytes(source), policy=email.policy.default)
    with open(source, "rb") as f:
        return email.message_from_binary_file(f, policy=email.policy.default)


def lire_eml_complet(source):
    """Lit un .eml (chemin ou octets) : sujet, corps, URL, liens HTML, en-tetes, pieces jointes.
    Rien n'est telecharge ni visite."""
    msg = _message(source)
    sujet, corps, urls = analyser(msg)
    liens = []
    for part in msg.walk():
        if not part.is_multipart() and part.get_content_type() == "text/html":
            soupe = BeautifulSoup(_texte(part), "html.parser")
            liens += [(a.get_text(" ").strip(), a["href"]) for a in soupe.find_all("a", href=True)
                      if a["href"].lower().startswith("http")]
    pieces = [p.get_filename() for p in msg.iter_attachments() if p.get_filename()]
    en_tetes = {
        "from": str(msg.get("from", "") or ""),
        "reply_to": str(msg.get("reply-to", "") or ""),
        "return_path": str(msg.get("return-path", "") or ""),
        "auth": str(msg.get("authentication-results", "") or ""),
    }
    return {"sujet": sujet, "corps": corps, "urls": urls, "liens": liens,
            "en_tetes": en_tetes, "pieces_jointes": pieces}
