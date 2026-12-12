"""Tests des cas limites. Lancer depuis la racine :  python -m pytest tests -q"""
import socket
import sys

sys.path.insert(0, "src")

import pytest

from analyseur import Analyseur
from regles import defang


@pytest.fixture(scope="module")
def an():
    return Analyseur()


def test_sans_url(an):
    r = an.analyser("Reunion jeudi", "On se retrouve jeudi a 10h pour faire le point sur le projet.")
    assert r["scores"]["url"] is None and r["score_risque"] is not None


def test_message_vide(an):
    r = an.analyser("", "")
    assert r["niveau"] == "indetermine" and r["score_risque"] is None


def test_url_ip_detectee(an):
    r = an.analyser("Verification", "Confirmez votre compte ici : http://203.0.113.5/login.php",
                    ["http://203.0.113.5/login.php"])
    assert any("adresse IP" in s["description"] for s in r["signaux"])


def test_urls_neutralisees(an):
    r = an.analyser("Test", "Voir http://secure-login.example.net/verify.php?id=1 maintenant")
    assert all(u.startswith("hxxp") for u in r["urls"])
    assert "http://" not in " ".join(r["urls"])


def test_defang():
    assert defang("https://exemple.com/a") == "hxxps://exemple[.]com/a"


def test_aucun_acces_reseau(an, monkeypatch):
    def interdit(*a, **k):
        raise AssertionError("acces reseau interdit pendant l'analyse")
    monkeypatch.setattr(socket.socket, "connect", interdit)
    monkeypatch.setattr(socket, "getaddrinfo", interdit)
    r = an.analyser("Colis", "Payez les frais ici http://suivi-colis.paiement.example.net/pay", None)
    assert r["score_risque"] is not None


def test_lien_trompeur(an):
    eml = (b"From: a@example.com\nTo: b@example.com\nSubject: Facture\nMIME-Version: 1.0\n"
           b"Content-Type: text/html\n\n<html><body>Voir <a href='http://malicieux.example.net/x'>"
           b"www.banque-exemple.com</a></body></html>")
    r = an.analyser_eml(eml)
    assert any("trompeur" in s["description"] for s in r["signaux"])


def test_reply_to_different(an):
    eml = (b"From: Service <support@example.com>\nReply-To: gains@example.net\nTo: b@example.com\n"
           b"Subject: Action\nContent-Type: text/plain\n\nMerci de repondre a ce message rapidement.\n")
    r = an.analyser_eml(eml)
    assert any("Reply-To" in s["description"] for s in r["signaux"])


def test_encodage_etrange(an):
    r = an.analyser("Caf\u00e9 \u00e9t\u00e9 \u4e2d\u6587", "Texte avec caracteres sp\u00e9ciaux \u00e0 \u00e7 \u00f1 \u4e2d\u6587 et emoji \U0001F600")
    assert r["niveau"] in {"faible", "suspect", "eleve", "indetermine"}


def test_html_seul(an):
    eml = (b"From: a@example.com\nTo: b@example.com\nSubject: Promo\nMIME-Version: 1.0\n"
           b"Content-Type: text/html\n\n<html><body><p>Offre speciale ce weekend sur tout le site</p></body></html>")
    assert an.analyser_eml(eml)["score_risque"] is not None
