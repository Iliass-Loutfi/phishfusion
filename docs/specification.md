# PhishFusion AI : spécification (S1)

## Périmètre
Analyse d'e-mails en français, à partir d'un fichier .eml ou d'un texte accompagné d'URL. Les URL ne sont jamais visitées ni résolues.

## Labels des e-mails
| Label | Définition |
|---|---|
| legitime | Message attendu ou authentique, sans intention de tromper |
| spam | Message non sollicité, généralement publicitaire, sans tentative de vol d'informations ni de fraude |
| phishing | Message trompeur visant à obtenir des identifiants, des données, un paiement ou l'exécution d'un fichier |

En cas de doute, l'exemple est écarté du corpus. Les URL ont leurs propres labels, issus d'ISCX-URL2016 : seules les classes benign et phishing servent au modèle URL principal.

## Format d'une ligne du corpus
`id, sujet, corps, urls, label, source, langue, origine (réel, traduit, fictif), licence, campagne`

## Entrée de l'API
```json
{"sujet": "string", "texte": "string", "urls": ["string"]}
```
Un fichier .eml peut remplacer ce JSON.

## Sortie de l'API
```json
{
  "score_risque": 0,
  "niveau": "faible | suspect | eleve",
  "scores": {"texte": 0.0, "url": null},
  "signaux": [{"type": "url", "description": "string", "element": "hxxp://exemple[.]com"}],
  "explication": "string",
  "conseils": ["string"]
}
```
`score_risque` va de 0 à 100. En l'absence d'URL, `scores.url` vaut `null` et seul le score texte est utilisé.

## Seuils provisoires (à ajuster en S5 sur le jeu de validation)
Faible : 0 à 29. Suspect : 30 à 69. Élevé : 70 à 100.

## Évaluation
Macro-F1, recall phishing, taux de faux positifs, PR-AUC, ablation texte seul / URL seule / fusion.
