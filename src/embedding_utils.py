"""Embeddings de phrases (modele multilingue) : texte -> vecteur."""
import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

NOM_PAR_DEFAUT = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def charger(nom=NOM_PAR_DEFAUT):
    tok = AutoTokenizer.from_pretrained(nom)
    mod = AutoModel.from_pretrained(nom).eval()
    return tok, mod


def embeddings(textes, tok, mod, lot=32, max_len=256, verbeux=False):
    sorties = []
    with torch.no_grad():
        for i in range(0, len(textes), lot):
            b = tok(list(textes[i:i + lot]), padding=True, truncation=True,
                    max_length=max_len, return_tensors="pt")
            h = mod(**b).last_hidden_state
            m = b["attention_mask"].unsqueeze(-1).to(h.dtype)
            v = (h * m).sum(1) / m.sum(1).clamp(min=1)          # moyenne sur les mots
            v = torch.nn.functional.normalize(v, dim=1)
            sorties.append(v.cpu().numpy())
            if verbeux and (i // lot) % 20 == 0:
                print(f"  {i}/{len(textes)} textes", flush=True)
    return np.vstack(sorties)
