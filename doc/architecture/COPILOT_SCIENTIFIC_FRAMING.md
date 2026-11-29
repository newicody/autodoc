# Cadrage scientifique initial Copilot–serveur

## Portée

Le cadrage initial est un échange borné, distinct de l'admission et de
l'exécution. Copilot propose l'objectif, le résultat attendu et les exigences scientifiques
nécessaires au rapport. L'avis initial v2 contient explicitement les
`scientific_representations`, `data_requirements`, `analysis_requirements`,
`visualization_requirements`, `evidence_requirements` et `report_outline`, en
plus des contraintes fournies et critères de réussite. Ces champs expriment les
besoins proposés, pas des données ou capacités réputées déjà disponibles. Le serveur examine cette
proposition à partir des informations réellement détenues par les composants
et renvoie une seule réponse de cohérence. Copilot reformule ensuite la demande
une seule fois à partir de cette réponse.

Il n'existe pas de boucle automatique de clarification. Une proposition
ultérieure après consultation des résultats Git est une nouvelle itération de
la recherche, avec filiation et admission normale par le Scheduler.

## Contrat initial 0293

Le contrat `contracts.copilot_scientific_framing` définit trois artefacts
corrélés :

1. l'avis initial existant `missipy.github.copilot_advisory.v2` ;
2. la réponse serveur `missipy.github.server_scientific_framing_response.v1` ;
3. la demande reformulée `missipy.github.copilot_refined_research_request.v1`.

La réponse serveur expose l'état de cohérence, les représentations prises en
charge ou non, les données disponibles/manquantes, les capacités vérifiées,
les contraintes, le plan de rapport et la provenance/fraîcheur des informations.
Elle ne prétend pas disposer d'informations absentes et n'autorise jamais
l'exécution.

Chaque artefact référence la demande initiale et l'empreinte de l'avis
précédent. La demande reformulée est liée au digest exact de la réponse serveur.
Les contenus Copilot restent non fiables et non autoritatifs.

## Frontières

- Ce contrat est une validation de données, pas un producteur de capacités ni
  un moteur d'évaluation de cohérence.
- Il ne crée ni manager, ni orchestrateur, ni queue, ni bus, ni registre.
- Il n'appelle pas Copilot, GitHub, PostgreSQL, Qdrant ou le Scheduler.
- La réponse serveur doit être produite par des lecteurs existants autorisés ;
  toute donnée inconnue ou périmée doit le rester explicitement.
- La transition ProjectV2 vers `En cours` demeure le déclencheur du cycle
  d'exécution. Le cadrage initial ne vaut pas admission.

## État de réalisation

0293 établit le contrat typé et ses validations. Le premier producteur Copilot
est maintenant étendu pour produire les exigences de représentation scientifique
et le contrat initial les valide. Le push Git initial existe dans le workflow
source 0295 ; son installation et son exécution réelle dans `newicody/projects`
restent à vérifier. Le producteur serveur et le second appel Copilot relèvent des
étapes ultérieures du même parcours, pas de la finalisation de cette première
requête.
