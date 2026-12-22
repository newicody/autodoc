# Code Rule 0291 — projet Issue-first et propositions cellulaires de tâches

- Une Issue racine vérifiée, dans son dépôt, porte l'identité d'un projet de
  recherche : `research-project:<digest>` dérivé de
  `repository + root_issue_ref`.
- ProjectV2 est une association de pilotage facultative. Le board, son ID et
  ses colonnes ne remplacent pas l'identité métier du projet.
- Distinguer l'objet durable `ResearchProject` de
  `ResearchProjectSnapshot` : le projet est distinct du snapshot et reste stable ; ses snapshots et
  révisions sont immuables et versionnés. Un snapshot de cycle ne constitue
  pas à lui seul l'objet projet.
- Réutiliser l'autorité générique SQL existante :
  `ContextAuthorityObject`, `ContextRelation` et `ContextRevision`.
  Ne créer aucune table, connexion, worker ou store parallèle sans preuve
  d'une limite réelle de ces mécanismes.
- Les campagnes et expériences se rattachent à `project_ref`. Les tâches
  Scheduler conservent les références de projet et de révision de contexte
  dans les liaisons/preuves existantes.
- Les composants peuvent dialoguer par l'EventBus et `CELL_MESSAGE` pour
  solliciter une capacité, proposer une tâche, transmettre un résultat ou
  demander une continuation. Les messages sont corrélés au projet et à sa
  révision.
- Un composant ne crée ni n'admet seul une tâche exécutable. Seul Scheduler B
  transforme une proposition acceptée en tâche du graphe canonique, applique
  les politiques et décide de l'ordre et du lancement.
- PostgreSQL reste l'autorité durable des commandes, graphes, transitions,
  budgets consommés, réservations, tentatives, résultats et reçus
  transactionnels. PostgreSQL ne choisit pas le prochain travail et ne règle
  pas la cadence du Scheduler.
- Éviter les lectures PostgreSQL répétitives dans un tick et les requêtes par
  composant/candidat. Réutiliser l'état actif déjà hydraté ; ne réconcilier
  qu'à une frontière nécessaire. Ne pas remplacer les validations atomiques
  des commits de lancement/clôture par un état mémoire ou un message EventBus.
- Mettre à jour roadmap, contrat de modèle scientifique, règles et tests avec
  l'implémentation du contrat `ResearchProject` et des propositions de tâches.
