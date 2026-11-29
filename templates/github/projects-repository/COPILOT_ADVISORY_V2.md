# Contrat du premier avis Copilot v2

Le premier avis Copilot est un cadrage consultatif destiné à préciser la forme
du rapport scientifique attendu. Le schéma public est
`missipy.github.copilot_advisory.v2`.

## Champs analytiques

| Champ | Rôle |
|---|---|
| `concrete_objective` | Objectif concret de la demande |
| `expected_result` | Résultat attendu |
| `provided_constraints` | Contraintes et éléments fournis |
| `success_criteria` | Conditions de réussite observables |
| `scientific_representations` | Représentations scientifiques nécessaires |
| `data_requirements` | Données et mesures attendues |
| `analysis_requirements` | Analyses nécessaires |
| `visualization_requirements` | Visualisations attendues |
| `evidence_requirements` | Preuves, références et provenance attendues |
| `report_outline` | Structure du rapport final |

Les exigences proposées ne signifient pas que les données, outils ou capacités
sont déjà présents sur le serveur. Le serveur doit les examiner au regard de
ses observations vérifiées avant toute demande d'exécution.

## Autorité

L'avis est consultatif et non autoritatif. Il ne modifie pas la demande
GitHub autoritative, n'admet aucune tâche et ne lance pas le Scheduler.
L'exécution reste soumise à l'intention opérateur, aux contrôles de politique
et à l'admission du Scheduler.

## Échange ultérieur

Le cadrage complet prévu est un échange unique par artefacts Git :
`copilot-initial.json` → `server-response.json` →
`copilot-refined.json`. Le premier avis et sa publication Git sont validés.
Le fournisseur d'état serveur et la reformulation après réponse ne sont pas
encore validés en parcours vivant. Voir
[`doc/architecture/COPILOT_SCIENTIFIC_FRAMING.md`](../../../doc/architecture/COPILOT_SCIENTIFIC_FRAMING.md).
