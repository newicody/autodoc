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

Le cycle v2 est un aller-retour distinct par artefacts Git :
`copilot-initial.json` → `server-context.json` + Issue enfant de réponse
serveur → `copilot-orientation.json`. Le serveur collecte les états et
l'activité des composants avant que GitHub Actions relance Copilot. La seconde
contribution affine les laboratoires candidats, les rôles spécialistes et les
capacités nécessaires au regard des disponibilités réellement observées.

Git Exchange récupère le candidat, vérifie le digest du contexte et la filiation
de l'Issue de réponse, publie l'orientation canonique, puis la relit et la
persiste dans le snapshot durable SQL. Cette orientation reste consultative ;
elle ne constitue ni une affectation, ni une admission, ni une autorisation
d'exécution. Le Scheduler B conserve ces autorités.

Le protocole v1 `copilot-initial.json` → `server-response.json` →
`copilot-refined.json` reste pris en charge pour les cycles historiques. La
validation de bout en bout avec le dépôt Projects installé, les permissions
GitHub Actions, le compte GitHub du service et PostgreSQL en fonctionnement
doit être effectuée dans l'environnement d'exécution.
