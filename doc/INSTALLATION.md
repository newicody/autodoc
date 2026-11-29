# Installation générale

## Périmètre

Autodoc/MissiPy est un dépôt de développement local-first. Il n'existe pas
encore d'installateur universel validé pour toutes les compositions et toutes
les intégrations optionnelles. L'installation dépend des services réellement
utilisés par la composition visée.

## Prérequis

- Linux pour les compositions locales documentées.
- Python selon les contraintes du runtime et des dépendances du sous-système.
- PostgreSQL pour les états métier durables.
- Qdrant pour les projections vectorielles et le rappel lorsqu'ils sont activés.
- OpenVINO et le modèle E5 configuré pour les chemins d'embedding locaux.
- Graphviz pour générer les graphes documentaires.
- Accès GitHub uniquement pour les intégrations explicitement activées.

Les versions exactes doivent être établies à partir des environnements déployés
et des fichiers de dépendances propres à chaque unité. Le dépôt ne fournit pas
un verrou global couvrant tous les extras.

## Configuration et cycle de vie

Les chemins ControlFS, paramètres SQL/Qdrant, modèles, sockets, espaces mémoire
et autorisations doivent être configurés explicitement. Les secrets ne sont
jamais enregistrés dans les fichiers versionnés, les graphes ou les artefacts
de diagnostic.

OpenRC ou le gestionnaire de services de l'OS contrôle la durée de vie des
processus. Le Scheduler ne remplace pas l'init système et ne doit pas démarrer
un second orchestrateur.

## Bundle GitHub Projects

La source du bundle destiné au dépôt privé `newicody/projects` se trouve dans
`templates/github/projects-repository/`. Le guide correspondant est
[`templates/github/projects-repository/INSTALLATION.md`](../templates/github/projects-repository/INSTALLATION.md).

Le réconciliateur
`scripts/reconcile_projectv2_configuration.py` configure les champs et vues
ProjectV2. Il ne copie pas le bundle et n'installe pas les formulaires,
workflows, permissions ou secrets. Le script autonome d'installation
idempotente du bundle est prévu mais n'est pas encore présent dans le dépôt.
Jusqu'à sa réalisation, suivre le guide de copie, comparer les fichiers gérés
et préserver les fichiers locaux non gérés.

Les secrets Actions utilisés par le bundle sont configurés dans le dépôt
`newicody/projects`, jamais dans Autodoc :
- `AUTODOC_EXCHANGE_GIT_TOKEN` : publication des artefacts Git, permission
  Contents en lecture/écriture sur le seul dépôt cible ;
- `AUTODOC_ISSUE_COMMENT_TOKEN` : commentaire consultatif, permission Issues
  en lecture/écriture sur le seul dépôt cible.

Les scripts locaux ProjectV2 utilisent l'authentification GitHub CLI et la
variable locale `AUTODOC_PROJECT_TOKEN`. Les variables `GH_TOKEN` et
`GITHUB_TOKEN` sont des noms d'environnement de réception, pas des secrets
supplémentaires à créer. Le jeton automatique `github.token` des workflows
est borné par le bloc `permissions` de chaque workflow.

## Validation

Distinguer :
- tests unitaires et contractuels ;
- contrôles de préparation en lecture seule ;
- tests d'intégration contre les services réels ;
- validation fonctionnelle du parcours GitHub.

Le script d'acceptation fonctionnelle du bundle, qui devra créer une Issue de
test explicitement demandée puis vérifier le workflow, l'artefact Git, la
restauration et le commentaire, reste à réaliser. Aucun numéro de run ou
d'Issue de démonstration ne remplace cette procédure reproductible.
