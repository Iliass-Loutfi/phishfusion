"""Genere un corpus synthetique d'e-mails modernes (FR/EN) : legitimes, spam, phishing.
Domaines reserves (example.*) et adresses IP de documentation (203.0.113.x) uniquement."""
import hashlib
import json
import random
import re

import pandas as pd

from parser_eml import nettoyer

random.seed(7)
NOMS = ["Iliass", "Sara", "Youssef", "Amina", "Karim", "Nadia", "Omar", "Salma", "Hamza", "Lina"]
ENT = ["Exemple Cloud", "Boutique Atlas", "Telecom Horizon", "Campus Numerique", "Studio Nova",
       "Maroc Market", "Atlas Assurances", "Poste Exemple", "Banque Exemple", "ExemplePay"]
VILLES = ["Casablanca", "Rabat", "Marrakech", "Paris", "Lyon", "Tanger"]
APPAREILS = ["un ordinateur Windows", "un telephone Android", "un iPhone", "un Mac"]
DEVICES = ["a Windows laptop", "an Android phone", "an iPhone", "a Mac"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
DOM = ["example.com", "example.org", "example.net"]
MOTS = ["secure", "login", "verify", "account", "update", "confirm", "support", "billing", "portal"]
MARQUES = ["banque-exemple", "exemplepay", "poste-exemple", "atlas-assur", "cloud-exemple", "telecom-horizon"]


def url_ok():
    sub = random.choice(["app", "client", "campus", "boutique", "suivi", "docs", "mon-compte"])
    chemin = random.choice(["commandes", "factures", "compte", "notifications", "documents", "reset"])
    return f"https://{sub}.{random.choice(DOM)}/{chemin}/{random.randint(1000, 99999)}"


def url_phish():
    a, b = random.sample(MOTS, 2)
    if random.random() < 0.15:
        return f"http://203.0.113.{random.randint(2, 250)}/{a}/{b}.php?id={random.randint(1000, 99999)}"
    hote = f"{random.choice(MARQUES)}-{a}.{b}-{random.choice(MOTS)}.{random.choice(DOM)}"
    return (f"{random.choice(['http', 'http', 'https'])}://{hote}/"
            f"{random.choice(['login', 'verify', 'signin', 'confirm'])}.php?id={random.randint(1000, 99999)}")


def url_spam():
    return (f"https://promo.{random.choice(DOM)}/offre?ref={random.randint(100, 9999)}"
            f"&utm_source=mail&utm_campaign={random.choice(['hiver', 'weekend', 'flash'])}")


OPEN = {"fr": ["Bonjour {nom},", "Bonjour,", "Cher client,", "Bonsoir,"],
        "en": ["Hello {nom},", "Hello,", "Dear customer,", "Hi,"]}
CLOSE = {"fr": ["Cordialement,\n{ent}", "Merci,\n{ent}", "L'equipe {ent}", "Service clients {ent}"],
         "en": ["Regards,\n{ent}", "Thanks,\n{ent}", "The {ent} team", "{ent} customer service"]}
URG = {"fr": ["Agissez dans les 24 heures.", "Sans reponse, votre acces sera bloque.", "Ce lien expire aujourd'hui.", ""],
       "en": ["Act within 24 hours.", "Without a reply, your access will be blocked.", "This link expires today.", ""]}
EXTRA_OK = {"fr": ["Merci de votre confiance.", "Cet e-mail est envoye automatiquement.", ""],
            "en": ["Thank you for your trust.", "This email was sent automatically.", ""]}

# (label, categorie, langue) -> (sujet, corps, a_une_url)
T = {
 ("legitime", "reset", "fr"): ("Reinitialisation de votre mot de passe {ent}", "{open}\n\nVous avez demande a reinitialiser votre mot de passe. Utilisez ce lien pour en choisir un nouveau : {url}\nCe lien est valable {n} minutes. Si vous n'etes pas a l'origine de cette demande, ignorez cet e-mail. {extra}\n\n{close}", 1),
 ("legitime", "commande", "fr"): ("Confirmation de votre commande n. {num}", "{open}\n\nNous avons bien recu votre commande n. {num} d'un montant de {montant} euros. Livraison prevue {jour}. Suivre votre commande : {url}\n{extra}\n\n{close}", 1),
 ("legitime", "reunion", "fr"): ("Reunion {jour} a {heure}h", "{open}\n\nOn se retrouve {jour} a {heure}h en salle {n} pour faire le point sur le projet : planning, tests et rapport. Pense a apporter ton ordinateur.\n\n{nom2}", 0),
 ("legitime", "facture", "fr"): ("Votre facture est disponible", "{open}\n\nVotre facture n. {num} est disponible dans votre espace client : {url}\nLe prelevement de {montant} euros aura lieu le 5 du mois prochain. {extra}\n\n{close}", 1),
 ("legitime", "alerte", "fr"): ("Nouvelle connexion a votre compte", "{open}\n\nUne connexion a votre compte a ete detectee depuis {appareil} a {ville}. Si c'etait vous, aucune action n'est necessaire. Sinon, consultez votre activite recente : {url}\n\n{close}", 1),
 ("legitime", "rappel", "fr"): ("Rappel : rendez-vous {jour} a {heure}h", "{open}\n\nNous vous rappelons votre rendez-vous {jour} a {heure}h a {ville}. Pour le deplacer, repondez simplement a ce message. {extra}\n\n{close}", 0),
 ("legitime", "newsletter", "fr"): ("Lettre d'information : {n} articles de la semaine", "{open}\n\nVoici les {n} articles de la semaine : un guide pratique, une analyse et un tutoriel. Lire en ligne : {url}\nVous pouvez vous desabonner a tout moment depuis vos parametres.\n\n{close}", 1),
 ("legitime", "scolaire", "fr"): ("Informations de la scolarite", "{open}\n\nLe calendrier de la prochaine session est disponible sur l'espace pedagogique : {url}\nMerci de verifier vos horaires et de signaler toute erreur au secretariat avant {jour}.\n\n{close}", 1),
 ("legitime", "reset", "en"): ("Reset your {ent} password", "{open}\n\nYou asked to reset your password. Use this link to choose a new one: {url}\nThe link is valid for {n} minutes. If you did not request this, you can ignore this email. {extra}\n\n{close}", 1),
 ("legitime", "commande", "en"): ("Your order {num} is confirmed", "{open}\n\nWe received your order {num} for {montant} EUR. Delivery is expected {jour}. Track your order: {url}\n{extra}\n\n{close}", 1),
 ("legitime", "reunion", "en"): ("Team meeting {jour} at {heure}", "{open}\n\nLet's meet {jour} at {heure} in room {n} to review progress: schedule, tests and the report. Please bring your laptop.\n\n{nom2}", 0),
 ("legitime", "facture", "en"): ("Your invoice is available", "{open}\n\nInvoice {num} is available in your customer area: {url}\nA payment of {montant} EUR will be collected on the 5th of next month. {extra}\n\n{close}", 1),
 ("legitime", "alerte", "en"): ("New sign-in to your account", "{open}\n\nWe noticed a sign-in to your account from {appareil} in {ville}. If this was you, no action is needed. If not, review your recent activity: {url}\n\n{close}", 1),
 ("legitime", "rappel", "en"): ("Reminder: appointment {jour} at {heure}", "{open}\n\nThis is a reminder of your appointment {jour} at {heure} in {ville}. To reschedule, simply reply to this message. {extra}\n\n{close}", 0),
 ("legitime", "newsletter", "en"): ("Weekly digest: {n} articles", "{open}\n\nHere are this week's {n} articles: a practical guide, an analysis and a tutorial. Read online: {url}\nYou can unsubscribe at any time from your settings.\n\n{close}", 1),
 ("legitime", "scolaire", "en"): ("Course information", "{open}\n\nThe schedule for the next session is available on the learning platform: {url}\nPlease check your timetable and report any error to the office before {jour}.\n\n{close}", 1),
 ("phishing", "banque", "fr"): ("Votre compte sera suspendu", "{open}\n\nNous avons detecte une activite inhabituelle sur votre compte. Pour eviter sa suspension, verifiez vos informations : {url}\n{urg}\n\n{close}", 1),
 ("phishing", "colis", "fr"): ("Frais de livraison en attente", "{open}\n\nVotre colis n'a pas pu etre livre. Des frais de {montant} euros sont necessaires pour reprogrammer la livraison : {url}\n{urg}\n\n{close}", 1),
 ("phishing", "impots", "fr"): ("Remboursement en attente", "{open}\n\nVous avez droit a un remboursement de {montant} euros. Confirmez vos coordonnees bancaires sur le portail : {url}\n{urg}\n\n{close}", 1),
 ("phishing", "mdp", "fr"): ("Votre mot de passe expire", "{open}\n\nLe mot de passe de votre messagerie expire aujourd'hui. Pour conserver l'acces a votre boite, confirmez votre mot de passe : {url}\n{urg}\n\n{close}", 1),
 ("phishing", "doc", "fr"): ("Document partage avec vous", "{open}\n\nUn document confidentiel a ete partage avec vous. Connectez-vous avec votre adresse e-mail et votre mot de passe pour l'ouvrir : {url}\n{urg}\n\n{close}", 1),
 ("phishing", "paiement", "fr"): ("Echec du paiement de votre abonnement", "{open}\n\nLe paiement de {montant} euros pour votre abonnement a echoue. Mettez a jour votre moyen de paiement : {url}\n{urg}\n\n{close}", 1),
 ("phishing", "connexion", "fr"): ("Activite de connexion inhabituelle", "{open}\n\nUne connexion suspecte a ete detectee depuis {appareil} a {ville}. Confirmez votre identite avec votre mot de passe pour proteger votre compte : {url}\n{urg}\n\n{close}", 1),
 ("phishing", "direction", "fr"): ("Etes-vous disponible ?", "{open}\n\nJe suis en reunion et je ne peux pas telephoner. J'ai besoin que vous traitiez une tache urgente et confidentielle pour moi. Repondez des que vous voyez ce message.\n\nMerci", 0),
 ("phishing", "banque", "en"): ("Your account will be suspended", "{open}\n\nWe detected unusual activity on your account. To avoid suspension, verify your information: {url}\n{urg}\n\n{close}", 1),
 ("phishing", "colis", "en"): ("Delivery fee pending", "{open}\n\nYour parcel could not be delivered. A fee of {montant} EUR is required to schedule a new delivery: {url}\n{urg}\n\n{close}", 1),
 ("phishing", "impots", "en"): ("Refund pending", "{open}\n\nYou are entitled to a refund of {montant} EUR. Confirm your bank details on the portal: {url}\n{urg}\n\n{close}", 1),
 ("phishing", "mdp", "en"): ("Your password expires today", "{open}\n\nYour mailbox password expires today. To keep access, confirm your current password: {url}\n{urg}\n\n{close}", 1),
 ("phishing", "doc", "en"): ("Document shared with you", "{open}\n\nA confidential document was shared with you. Sign in with your email and password to open it: {url}\n{urg}\n\n{close}", 1),
 ("phishing", "paiement", "en"): ("Subscription payment failed", "{open}\n\nYour payment of {montant} EUR for your subscription failed. Update your payment method: {url}\n{urg}\n\n{close}", 1),
 ("phishing", "connexion", "en"): ("Unusual sign-in activity", "{open}\n\nA suspicious sign-in was detected from {appareil} in {ville}. Confirm your identity with your password to protect your account: {url}\n{urg}\n\n{close}", 1),
 ("phishing", "direction", "en"): ("Are you available?", "{open}\n\nI am in a meeting and cannot take calls. I need you to handle an urgent and confidential task for me. Reply as soon as you see this message.\n\nThanks", 0),
 ("spam", "promo", "fr"): ("-{n}% ce week-end sur tout le site", "{open}\n\nProfitez de {n}% de reduction sur toute la boutique ce week-end seulement ! Decouvrez les offres : {url}\nPour ne plus recevoir nos offres, repondez STOP.\n\n{close}", 1),
 ("spam", "concours", "fr"): ("Vous avez ete selectionne pour gagner", "{open}\n\nFelicitations, vous participez a notre tirage au sort pour gagner un bon d'achat de {montant} euros. Tentez votre chance : {url}\n\n{close}", 1),
 ("spam", "pret", "fr"): ("Pret rapide sans justificatif", "{open}\n\nObtenez jusqu'a {montant} euros en 24 heures, sans justificatif et a taux reduit. Faites votre demande : {url}\n\n{close}", 1),
 ("spam", "promo", "en"): ("{n}% off this weekend only", "{open}\n\nEnjoy {n}% off everything in our store this weekend only! See the offers: {url}\nTo stop receiving our offers, reply STOP.\n\n{close}", 1),
 ("spam", "concours", "en"): ("You have been selected to win", "{open}\n\nCongratulations, you are entered in our draw to win a {montant} EUR gift voucher. Try your luck: {url}\n\n{close}", 1),
 ("spam", "pret", "en"): ("Fast loan, no documents needed", "{open}\n\nGet up to {montant} EUR within 24 hours, no documents needed and a low rate. Apply now: {url}\n\n{close}", 1),
}
NB = {"legitime": 25, "phishing": 19, "spam": 17}

lignes = []
for (label, cat, lang), (sujet_t, corps_t, a_url) in T.items():
    for _ in range(NB[label]):
        ent = random.choice(ENT)
        i = random.randrange(len(NOMS))
        champs = dict(
            nom=NOMS[i], nom2=random.choice(NOMS), ent=ent, ville=random.choice(VILLES),
            appareil=random.choice(APPAREILS if lang == "fr" else DEVICES),
            jour=random.choice(JOURS if lang == "fr" else DAYS), heure=random.randint(8, 17),
            n=random.choice([5, 10, 15, 20, 30, 40, 50]), num=random.randint(10000, 99999),
            montant=random.choice(["12,50", "34,90", "89", "120", "312,40", "1500"]) if lang == "fr"
            else random.choice(["12.50", "34.90", "89", "120", "312.40", "1500"]),
        )
        champs["open"] = random.choice(OPEN[lang]).format(**champs)
        champs["close"] = random.choice(CLOSE[lang]).format(**champs)
        champs["extra"] = random.choice(EXTRA_OK[lang])
        champs["urg"] = random.choice(URG[lang])
        if a_url:
            champs["url"] = {"legitime": url_ok, "phishing": url_phish, "spam": url_spam}[label]()
        sujet = sujet_t.format(**champs)
        corps = corps_t.format(**champs)
        urls = re.findall(r"https?://\S+", corps)
        sujet_n, corps_n = nettoyer(sujet), nettoyer(corps)
        lignes.append({
            "id": hashlib.md5((sujet_n + corps_n).lower().encode()).hexdigest(),
            "source": "synthetique", "label": label, "annee": "2026",
            "sujet": sujet_n, "corps": corps_n, "urls": json.dumps(urls), "n_urls": len(urls),
            "campagne": f"synth-{label}-{cat}-{lang}",
        })

df = pd.DataFrame(lignes).drop_duplicates("id")
df.to_csv("data/processed/emails_synth.csv", index=False)
print("Corpus synthetique :", len(df), "e-mails")
print(df.groupby(["label", df["campagne"].str[-2:]]).size())
