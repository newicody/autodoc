# Bundle GitHub Projects — source Autodoc

Ce répertoire est la source canonique du bundle destiné à une installation
explicite dans le dépôt GitHub Projects. Le dépôt cible est volontairement
hors périmètre des opérations actuelles : aucune synchronisation distante
n'est effectuée pendant le développement du bundle.

## Contenu

- `.github/ISSUE_TEMPLATE/` : formulaires de recherche, thème, actualisation
  et évolution de capacité spécialiste ;
- `.github/ISSUE_TEMPLATE/specialist-capability-growth.yml` : demande dédiée
d'évolution de capacité spécialiste, sans approbation ni autorisation d'exécution ;
- `.github/workflows/autodoc-controlled-research.yml` : cadrage initial à
  l'ouverture d'une Issue de recherche ;
- `.github/workflows/autodoc-copilot-server-plan.yml` : réponse Copilot à
  l'Issue résultat serveur, publiée comme nouvel artefact Git ;
- `.github/workflows/autodoc-copilot-refinement.yml` : workflow historique
  des cycles utilisant encore `server-response.json` ;
- `scripts/` : construction des demandes, diagnostic, audit du bundle,
  publication consultative et réconciliation ProjectV2 ;
- `projectv2_views.json` : déclaration des champs et vues ;
- `projects_bundle_manifest.json` : manifeste des chemins gérés et retirés ;
- `scripts/audit_projects_bundle_drift.py` : audit local de dérive, en lecture seule ;
- les documents de contrat et d'installation.

## Parcours et statut

Le workflow initial et les outils de publication/restauration ont déjà fait
l'objet d'une validation d'intégration ponctuelle. Cette validation ne vaut
pas installation permanente du bundle ni preuve que tous les composants
ultérieurs sont raccordés.

Le premier avis Copilot v2 décrit notamment les représentations scientifiques,
les données, analyses, visualisations, preuves et le plan de rapport attendus.
Il ne prouve pas que le serveur possède déjà ces données ou capacités.

Le serveur publie désormais l'évaluation opérationnelle dans une Issue enfant
du ProjectV2, puis le workflow `autodoc-copilot-server-plan.yml` répond à
l'ouverture de cette Issue. Il lit l'artefact initial, prend connaissance du
résultat serveur, demande à Copilot une proposition de recherche structurée
et publie `copilot-server-plan.json` dans le même cycle Git. Le serveur
récupère ce retour avec le watcher et le remet au Scheduler ; un handler métier
doit encore être lié à `SCHEDULER_ROUTE_REQUEST` pour transformer cette
proposition en travail de recherche durable. Le workflow historique de
raffinement après `server-response.json` reste uniquement pour compatibilité.

Aucun artefact n'autorise l'exécution : l'intention opérateur, les politiques
et l'admission du Scheduler restent les portes d'entrée du travail.

## Installation et portée

Le bundle est développé et vérifié dans Autodoc. Deux scripts indépendants
pilotent son déploiement explicite : `tools/install_github_projects_bundle.py`
copie les fichiers gérés, tandis que `tools/install_github_projectv2.py`
réconcilie les champs et vues déclarés. Leurs entrées sont interactives et
leurs périmètres ne se chevauchent pas. Voir [INSTALLATION.md](INSTALLATION.md).

Le réconciliateur `scripts/reconcile_projectv2_configuration.py` configure
les champs et vues ProjectV2 ; il ne copie pas le bundle. Le diagnostic
`scripts/check_projects_bundle_readiness.py` est en lecture seule et ne
déclenche pas de workflow.

Deux scripts indépendants couvrent séparément la copie du bundle et la
réconciliation des vues ProjectV2 ; ils ne déclenchent aucune synchronisation
distante pendant le développement.

Le guide [INSTALLATION.md](INSTALLATION.md) décrit les deux scripts, leurs
entrées interactives, les jetons requis et les confirmations. Aucun déploiement
n'est lancé automatiquement pendant le développement.

L'audit local de dérive et sa politique de suppression bornée sont décrits dans
[PROJECTS_BUNDLE_DRIFT_AUDIT.md](PROJECTS_BUNDLE_DRIFT_AUDIT.md).
