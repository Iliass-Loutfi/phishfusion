"""API FastAPI. Lancer depuis la racine du projet :  uvicorn app.main:app --reload"""
import sys

sys.path.insert(0, "src")

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from analyseur import Analyseur
from parser_eml import lire_eml_complet
from rapport import rapport_html

app = FastAPI(title="PhishFusion AI", version="1.0")
analyseur = Analyseur()


class Entree(BaseModel):
    sujet: str = ""
    texte: str = ""
    urls: list[str] = []


@app.get("/")
def accueil():
    return {"service": "PhishFusion AI", "routes": ["/analyze", "/analyze_eml", "/report"]}


@app.post("/analyze")
def analyze(e: Entree):
    return analyseur.analyser(e.sujet, e.texte, e.urls)


@app.post("/analyze_eml")
async def analyze_eml(fichier: UploadFile = File(...)):
    contenu = await fichier.read()
    if not contenu or len(contenu) > 5_000_000:
        raise HTTPException(400, "Fichier vide ou trop volumineux (5 Mo maximum)")
    d = lire_eml_complet(contenu)
    return analyseur.analyser(d["sujet"], d["corps"], d["urls"], d["liens"], d["en_tetes"], d["pieces_jointes"])


@app.post("/report", response_class=HTMLResponse)
async def report(fichier: UploadFile = File(...)):
    contenu = await fichier.read()
    d = lire_eml_complet(contenu)
    res = analyseur.analyser(d["sujet"], d["corps"], d["urls"], d["liens"], d["en_tetes"], d["pieces_jointes"])
    return rapport_html(res, d["sujet"])
