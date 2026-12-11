"""Cree un jeu de test fictif (domaines reserves example.com / .net / .org)."""
import os
from email.message import EmailMessage

LEGIT = [
 ("Reinitialisation de votre mot de passe", "Bonjour Iliass,\n\nVous avez demande la reinitialisation de votre mot de passe. Cliquez sur le lien ci-dessous dans les 30 minutes pour en choisir un nouveau :\nhttps://app.example.com/reset?token=Ab12Cd34\n\nSi vous n'etes pas a l'origine de cette demande, ignorez ce message.\n\nL'equipe Exemple Cloud"),
 ("Confirmation de votre commande n. 48213", "Bonjour,\n\nNous avons bien recu votre commande n. 48213 d'un montant de 34,90 euros. Elle sera expediee sous 48 heures.\nSuivre ma commande : https://boutique.example.com/commandes/48213\n\nMerci de votre confiance,\nLa boutique Exemple"),
 ("Reunion d'equipe jeudi 10h", "Salut,\n\nOn se retrouve jeudi a 10h en salle B pour faire le point sur l'avancement du projet. Pense a apporter ton ordinateur. Ordre du jour : planning, tests, rapport.\n\nA jeudi,\nSara"),
 ("Calendrier des examens - session de janvier", "Chers etudiants,\n\nLe calendrier des examens de la session de janvier est disponible sur l'espace pedagogique : https://campus.example.org/examens\nMerci de verifier vos horaires et de signaler toute erreur au secretariat avant vendredi.\n\nLe service de la scolarite"),
 ("Votre facture de novembre est disponible", "Bonjour,\n\nVotre facture de novembre est disponible dans votre espace client : https://client.example.net/factures\nLe prelevement aura lieu le 5 du mois prochain.\n\nCordialement,\nService clients Exemple Telecom"),
 ("New comment on your pull request", "Hi,\n\nMaria commented on your pull request #128 \"Add URL feature extractor\":\n\"Looks good, could you add a test for IP-based hosts?\"\n\nView it here: https://code.example.com/org/phishfusion/pull/128\n\nYou are receiving this because you authored the thread."),
 ("Invitation: project review, Friday 2 pm", "Hello team,\n\nPlease join the project review on Friday at 2 pm. We will go through the dataset results and the demo plan. The agenda is attached in the shared folder.\n\nThanks,\nAlex"),
 ("Your receipt from Example Coffee", "Thank you for your purchase!\n\nOrder total: 7.50 EUR. Paid with card ending 4417 on December 9.\nDownload your receipt: https://receipts.example.com/r/90817\n\nSee you soon,\nExample Coffee"),
 ("New sign-in to your account", "Hi Iliass,\n\nWe noticed a new sign-in to your account from a Windows laptop in Casablanca. If this was you, no action is needed.\nIf not, you can review your recent activity here: https://accounts.example.com/security\n\nThe Example Accounts team"),
 ("Weekly digest: 5 articles on machine learning", "Hello,\n\nHere are this week's top reads: a guide to gradient boosting, notes on evaluating imbalanced classifiers, and a tutorial on text classification.\nRead online: https://news.example.org/digest/week-49\nUnsubscribe at any time from your settings.\n\nThe Example Digest"),
]
PHISH = [
 ("Urgent : votre compte bancaire sera suspendu", "Cher client,\n\nNous avons detecte une activite inhabituelle sur votre compte. Pour eviter sa suspension definitive, vous devez verifier vos informations dans les 24 heures :\nhttp://compte-securise.verification-banque.example.net/login.php?id=88123\n\nSans reponse de votre part, votre compte sera bloque.\n\nService de securite Banque Exemple"),
 ("Colis en attente : frais de livraison a regler", "Bonjour,\n\nVotre colis n'a pas pu etre livre. Des frais de 1,99 euro sont necessaires pour reprogrammer la livraison. Reglez-les maintenant :\nhttp://suivi-colis-livraison.paiement-securise.example.net/pay?ref=77x91\n\nPasse ce delai de 48 heures, votre colis sera retourne a l'expediteur."),
 ("Remboursement d'impots en attente", "Cher contribuable,\n\nApres le calcul de votre dossier, vous avez droit a un remboursement de 312,40 euros. Pour le recevoir, confirmez vos coordonnees bancaires sur le portail :\nhttp://remboursement-impots.portail-fiscal.example.org/verif\n\nCe lien expire aujourd'hui."),
 ("Votre mot de passe expire aujourd'hui", "Bonjour,\n\nLe mot de passe de votre messagerie expire aujourd'hui. Pour conserver l'acces a votre boite, cliquez ici et confirmez votre mot de passe actuel :\nhttp://webmail-update.example.net/confirm.php\n\nAdministrateur systeme"),
 ("Document partage : facture impayee", "Bonjour,\n\nUne facture impayee vous a ete partagee. Ouvrez le document et connectez-vous avec votre adresse e-mail pour le consulter :\nhttp://doc-partage.connexion-facture.example.com/open?d=5521\n\nMerci de regler rapidement."),
 ("Action required: your ExemplePay account is limited", "Dear customer,\n\nWe have limited your ExemplePay account because we could not verify your identity. Confirm your password and card details within 24 hours to restore full access:\nhttp://exemplepay-secure.account-verify.example.net/signin\n\nFailure to respond will result in permanent suspension."),
 ("Invoice attached - please review and pay", "Hello,\n\nPlease find the attached invoice for your recent order. To view the details, sign in with your email and password through the secure viewer:\nhttp://invoice-viewer.docs-login.example.org/view?id=2291\n\nPayment is due today."),
 ("Are you available?", "Hi,\n\nI am in a meeting and cannot take calls. I need you to handle an urgent and confidential task for me. Reply as soon as you see this message.\n\nThanks"),
 ("Your mailbox storage is full", "Dear user,\n\nYour mailbox has reached its storage limit and incoming messages will be rejected. Click below to upgrade your quota and validate your account password:\nhttp://mailbox-quota.upgrade-now.example.com/validate\n\nIT Helpdesk"),
 ("Verify your wallet to avoid losing funds", "Attention,\n\nA security update requires all wallet holders to verify their recovery phrase within 12 hours. Enter it on the verification page to protect your funds:\nhttp://wallet-verify.secure-update.example.net/recover\n\nSupport Team"),
]


def ecrire(dossier, liste):
    os.makedirs(dossier, exist_ok=True)
    for i, (sujet, corps) in enumerate(liste, 1):
        m = EmailMessage()
        m["Subject"], m["From"], m["To"] = sujet, "expediteur@example.com", "iliass@example.com"
        m.set_content(corps)
        with open(os.path.join(dossier, f"{i:02d}.eml"), "wb") as f:
            f.write(bytes(m))


ecrire("data/stress/legitime", LEGIT)
ecrire("data/stress/phishing", PHISH)
print("Jeu de test cree dans data/stress :", len(LEGIT), "legitimes,", len(PHISH), "phishing")
