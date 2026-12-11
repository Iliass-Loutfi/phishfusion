import numpy as np
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score,
                             precision_recall_curve)


def choisir_seuil(y, p):
    """Seuil qui maximise le F1 de la classe phishing (a calculer sur la validation)."""
    prec, rap, seuils = precision_recall_curve(y, p)
    f1 = 2 * prec[:-1] * rap[:-1] / np.clip(prec[:-1] + rap[:-1], 1e-12, None)
    return float(seuils[np.argmax(f1)])


def evaluer(y, p, seuil):
    y = np.asarray(y)
    p = np.asarray(p)
    pred = (p >= seuil).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "n": int(len(y)),
        "seuil": round(float(seuil), 4),
        "macro_f1": round(float(f1_score(y, pred, average="macro")), 4),
        "recall_phishing": round(float(tp / (tp + fn)) if tp + fn else 0.0, 4),
        "precision_phishing": round(float(tp / (tp + fp)) if tp + fp else 0.0, 4),
        "fpr": round(float(fp / (fp + tn)) if fp + tn else 0.0, 4),
        "pr_auc": round(float(average_precision_score(y, p)), 4),
    }


def afficher(nom, res):
    print(f"\n{nom}")
    for k, v in res.items():
        print(f"  {k:20s} {v}")
