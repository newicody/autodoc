# Cadrage scientifique initial Copilot–serveur

## But et séquence

Le cadrage initial est un échange unique, asynchrone, distinct de l'admission
et de l'exécution :

1. Copilot propose l'objectif, le résultat attendu et les représentations
   scientifiques nécessaires au rapport : données, mesures, analyses,
   visualisations, preuves et plan du rapport.
2. Le serveur examine une seule fois la cohérence au regard des données,
   capacités et contraintes qu'il a réellement vérifiées, puis publie une
   réponse structurée.
3. Copilot reformule une seule fois la demande en tenant compte de cette
   réponse et publie l'artefact précis.

Il n'existe pas de boucle automatique de clarification ni de RPC Copilot–serveur.
Les échanges passent par des artefacts Git versionnés. Une proposition
ultérieure après consultation des résultats est une nouvelle itération de la
recherche, liée à son historique et soumise à l'admission normale du Scheduler.

## Contrats

Le module `contracts.copilot_scientific_framing` définit trois contenus
corrélés :

- `missipy.github.copilot_advisory.v2` ;
- `missipy.github.server_scientific_framing_response.v1` ;
- `missipy.github.copilot_refined_research_request.v1`.

L'avis initial v2 contient notamment
`concrete_objective`, `expected_result`, `provided_constraints`,
`success_criteria`, `scientific_representations`, `data_requirements`,
`analysis_requirements`, `visualization_requirements`,
`evidence_requirements` et `report_outline`.

La réponse serveur distingue cohérence, représentations supportées/non
supportées, données disponibles/manquantes, capacités vérifiées, contraintes,
plan de rapport et provenance/fraîcheur. Elle n'autorise jamais l'exécution.
Chaque artefact référence les précédents et leurs digests. Les contenus
Copilot restent non fiables et non autoritatifs.

## Raccordements réellement présents

- Le workflow initial du bundle produit et publie le premier avis Copilot v2
  dans Git. Ce sous-parcours a été validé en exécution réelle, avec restauration
  et rejeu idempotent ainsi que commentaire consultatif.
- `tools/publish_git_exchange_server_response.py` valide une évaluation
  fournie ou des instantanés fournis, puis publie la réponse serveur. Il ne
  collecte pas lui-même l'état des composants.
- `autodoc-copilot-refinement.yml` est présent dans le bundle source et
  déclenche une reformulation unique sur le push de `server-response.json`.

## Limites

Le fournisseur concret d'instantanés des composants, son raccordement au
traitement serveur vivant et l'appel automatique du publisher restent à
démontrer. L'installation et la validation en exploitation de la reformulation
après réponse serveur ne sont pas établies par la validation du premier avis.
L'option de consommation de la chaîne complète par l'assembleur d'admissibilité
n'est pas démontrée comme activée dans le parcours vivant `En cours`.

La présence d'un contrat ou d'un workflow ne vaut pas preuve de raccordement.
La transition ProjectV2 vers `En cours`, les politiques et l'admission du
Scheduler restent les portes d'entrée vers l'exécution.
