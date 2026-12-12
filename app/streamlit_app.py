"""Interface Streamlit. Lancer depuis la racine :  streamlit run app/streamlit_app.py"""
import sys

sys.path.insert(0, "src")

import streamlit as st

from analyseur import Analyseur
from parser_eml import lire_eml_complet
from rapport import rapport_html

st.set_page_config(page_title="PhishFusion AI", page_icon="🎣", layout="centered")


@st.cache_resource
def charger():
    return Analyseur()


an = charger()
st.title("PhishFusion AI")
st.caption("Analyse d'e-mails : texte + URL, verdict explique. Aucun lien n'est visite.")

mode = st.radio("Source", ["Fichier .eml", "Texte + URL"], horizontal=True)
res, sujet = None, ""
if mode == "Fichier .eml":
    f = st.file_uploader("Deposez un fichier .eml", type=["eml"])
    if f is not None:
        d = lire_eml_complet(f.getvalue())
        sujet = d["sujet"]
        res = an.analyser(d["sujet"], d["corps"], d["urls"], d["liens"], d["en_tetes"], d["pieces_jointes"])
else:
    sujet = st.text_input("Sujet")
    corps = st.text_area("Texte du message", height=180)
    urls = st.text_area("URL (une par ligne)", height=80)
    if st.button("Analyser"):
        res = an.analyser(sujet, corps, [u.strip() for u in urls.splitlines() if u.strip()])

if res:
    couleur = {"eleve": "red", "suspect": "orange", "faible": "green"}.get(res["niveau"], "gray")
    st.markdown(f"### :{couleur}[{res['verdict']}]")
    if res["score_risque"] is not None:
        st.progress(res["score_risque"] / 100, text=f"Score de risque : {res['score_risque']}/100")
        c1, c2, c3 = st.columns(3)
        fmt = lambda v: "n/a" if v is None else f"{round(100 * v)}/100"
        c1.metric("Texte", fmt(res["scores"]["texte"]))
        c2.metric("URL", fmt(res["scores"]["url"]))
        c3.metric("Fusion", fmt(res["scores"]["fusion"]))
    st.subheader("Signaux detectes")
    if res["signaux"]:
        st.table([{"Type": x["type"], "Gravite": {3: "forte", 2: "moyenne", 1: "faible"}[x["gravite"]],
                   "Description": x["description"], "Element": x["element"]} for x in res["signaux"]])
    else:
        st.write("Aucun signal releve.")
    st.subheader("Explication")
    st.write(res["explication"])
    st.subheader("Conseils de verification")
    for c in res["conseils"]:
        st.markdown(f"- {c}")
    st.download_button("Telecharger le rapport (HTML)", rapport_html(res, sujet).encode("utf-8"),
                       file_name="rapport_phishfusion.html", mime="text/html")
