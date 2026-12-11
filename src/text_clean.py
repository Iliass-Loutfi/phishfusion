import re


def nettoyer_pour_modele(texte):
    """Retire les marqueurs de source et d'epoque : annees et nombres, destinataire
    du corpus Nazario (monkey, jose), et marqueurs <URL> / <EMAIL> (les URL sont
    traitees par le modele URL, pas par le modele texte)."""
    texte = str(texte).lower()
    texte = re.sub(r"<url>|<email>", " ", texte)
    texte = re.sub(r"monkey(\.org)?|jose", " ", texte)
    texte = re.sub(r"\d+", " ", texte)
    return re.sub(r"\s+", " ", texte).strip()
