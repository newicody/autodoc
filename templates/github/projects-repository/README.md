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
- `.github/workflows/autodoc-copilot-orientation.yml` : orientation Copilot
  affinée à partir du contexte serveur v2 et de l'Issue de réponse ;
- `.github/workflows/autodoc-copilot-refinement.yml` : compatibilité des cycles
  historiques utilisant encore `server-response.json` ;
- `scripts/` : construction des demandes, diagnostic, audit du bundle,
  publication consultative et réconciliation ProjectV2 ;
- `projectv2_views.json` : déclaration des champs et vues ;
- `projects_bundle_manifest.json` : manifeste des chemins gérés et retirés ;
- `scripts/audit_projects_bundle_drift.py` : audit local de dérive, en lecture seule ;
- les documents de contrat et d'installation.

## Parcours et statut

Le workflow initial et les outils de publication/restauration ont déjà fait
l'objet d'une validation ponctuelle. Le parcours v2 contexte serveur → Issue
de réponse → orientation Copilot → relecture et persistance SQL est maintenant
composé dans Autodoc. La validation de bout en bout avec le bundle installé
dans `newicody/projects`, les permissions GitHub Actions, le compte GitHub du
service et PostgreSQL reste à effectuer dans l'environnement d'exécution.

Le premier avis Copilot v2 décrit notamment les représentations scientifiques,
les données, analyses, visualisations, preuves et le plan de rapport attendus.
Il ne prouve pas que le serveur possède déjà ces données ou capacités.

Le serveur récupère périodiquement les artefacts Git et réconcilie le statut
ProjectV2 lorsque `AUTODOC_EXCHANGE_PROJECT_V2_ID` est configuré. Il collecte
l'état des composants MissiPy et crée ou retrouve une nouvelle Issue enfant directe de
l'Issue racine. Cette Issue décrit les disponibilités, l'activité, l'architecture,
les capacités et les possibilités réellement observées ; elle ne remplace pas
l'Issue source et ne se réduit pas à une mise à jour de son corps. MissiPy
publie ensuite `server-context.json` (rôle v2 `server_context`) avec les
références de filiation et le digest correspondant.

Le workflow `autodoc-copilot-orientation.yml` est déclenché par la publication
Git du contexte serveur. Il relit le contexte exact et l'Issue de réponse,
puis demande à Copilot de préciser les laboratoires candidats, les rôles
spécialistes, les capacités et l'architecture au regard de l'activité réelle.
GitHub Actions publie un candidat non autoritatif. Git Exchange le récupère au
scan suivant, vérifie le contexte et la filiation, publie l'artefact canonique
`copilot-orientation.json`, puis le relit et le persiste dans le snapshot
durable SQL avant de transmettre une proposition au Scheduler B.

ProjectV2 est le tableau de gestion du projet. Les colonnes peuvent être gérées
manuellement ou automatiquement selon le processus de l'opérateur. Le composant
MissiPy interroge périodiquement le champ `Status`, conserve chaque transition
dans l'historique SQL et publie les étapes successives dans l'Issue racine. Cette
évolution actualise le contexte de travail, sans déclencher à elle seule une
admission ou une exécution Scheduler. La surveillance est activée dans la
configuration OpenRC par `AUTODOC_EXCHANGE_PROJECT_V2_ID` et
`AUTODOC_EXCHANGE_PROJECT_V2_STATUS_FIELD_ID` (node IDs exacts du tableau et du
champ single-select `Status`). Aucun webhook entrant ni secret HMAC n'est requis.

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
