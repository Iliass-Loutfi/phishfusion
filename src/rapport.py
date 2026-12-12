"""Rapport HTML d'une analyse (texte echappe, URL neutralisees)."""
import datetime
from html import escape

COULEURS = {"eleve": "#b3261e", "suspect": "#b26a00", "faible": "#1b7f3b", "indetermine": "#555"}
GRAVITE = {3: "forte", 2: "moyenne", 1: "faible"}


def rapport_html(res, sujet=""):
    c = COULEURS.get(res["niveau"], "#555")
    score = "n/a" if res["score_risque"] is None else f"{res['score_risque']}/100"
    lignes = "".join(
        f"<tr><td>{escape(x['type'])}</td><td>{GRAVITE[x['gravite']]}</td>"
        f"<td>{escape(x['description'])}</td><td><code>{escape(x['element'])}</code></td></tr>"
        for x in res["signaux"]) or "<tr><td colspan='4'>Aucun signal releve</td></tr>"
    conseils = "".join(f"<li>{escape(x)}</li>" for x in res["conseils"])
    urls = "".join(f"<li><code>{escape(u)}</code></li>" for u in res["urls"]) or "<li>Aucun lien</li>"
    s = res["scores"]
    fmt = lambda v: "n/a" if v is None else f"{round(100 * v)}/100"
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<title>Rapport PhishFusion AI</title>
<style>body{{font-family:Arial,sans-serif;max-width:860px;margin:30px auto;color:#222}}
.badge{{display:inline-block;padding:6px 14px;border-radius:6px;color:#fff;background:{c};font-weight:bold}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ccc;padding:6px;text-align:left}}
code{{background:#f2f2f2;padding:1px 4px}}small{{color:#666}}</style></head><body>
<h1>Rapport d'analyse PhishFusion AI</h1>
<p><small>{datetime.datetime.now().strftime('%d/%m/%Y %H:%M')} - Aucune URL n'a ete visitee.</small></p>
<p><b>Sujet :</b> {escape(sujet)}</p>
<p><span class="badge">{escape(res['verdict'])}</span> &nbsp; Score de risque : <b>{score}</b></p>
<h2>Scores par modalite</h2>
<ul><li>Texte : {fmt(s['texte'])}</li><li>URL : {fmt(s['url'])}</li><li>Fusion : {fmt(s['fusion'])}</li></ul>
<h2>Signaux detectes</h2>
<table><tr><th>Type</th><th>Gravite</th><th>Description</th><th>Element</th></tr>{lignes}</table>
<h2>Explication</h2><p>{escape(res['explication'])}</p>
<h2>Liens trouves (neutralises)</h2><ul>{urls}</ul>
<h2>Conseils de verification</h2><ul>{conseils}</ul>
<p><small>Analyse automatique : un score ne remplace pas la verification aupres de l'expediteur.</small></p>
</body></html>"""
