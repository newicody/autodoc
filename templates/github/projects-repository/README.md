# Bundle GitHub pour `newicody/projects`

Ce répertoire est la source versionnée des formulaires, workflows, scripts et
références ProjectV2 à installer dans le dépôt privé `newicody/projects`.
Il ne constitue pas un mode de gestion de projet actif dans Autodoc.

## Contenu

- `.github/ISSUE_TEMPLATE/` : formulaires de recherche, thème, actualisation
  et évolution de capacité spécialiste ;
- `.github/workflows/autodoc-controlled-research.yml` : cadrage initial à
  l'ouverture d'une Issue de recherche ;
- `.github/workflows/autodoc-copilot-refinement.yml` : reformulation unique
  après push d'une réponse serveur ;
- `scripts/` : construction des demandes, diagnostic, audit du bundle,
  publication consultative et réconciliation ProjectV2 ;
- `projectv2_views.json` : déclaration des champs et vues ;
- `projects_bundle_manifest.json` : chemins gérés et retirés ;
- les documents de contrat et d'installation.

## Parcours actuellement validé

L'ouverture d'une Issue de recherche dans `newicody/projects` déclenche le
workflow initial. Celui-ci construit la demande autoritative, demande un avis
Copilot v2, publie le premier artefact dans Git et publie un commentaire
consultatif. Le sous-parcours initial a été validé, y compris la restauration
et le rejeu idempotent sans écrasement.

L'avis décrit notamment les représentations scientifiques, les données,
analyses, visualisations, preuves et le plan de rapport attendus. Il ne prouve
pas que le serveur possède déjà ces données ou capacités.

## Échanges ultérieurs : présents dans le code, non validés en parcours vivant

Le publisher serveur `tools/publish_git_exchange_server_response.py` peut
publier une réponse structurée à partir d'une évaluation ou d'instantanés
fournis. Le workflow `autodoc-copilot-refinement.yml` peut réagir au push de
`server-response.json` et publier une reformulation unique.

Le fournisseur réel d'instantanés, l'appel vivant du publisher serveur et la
validation de bout en bout de la reformulation ne sont pas établis. La chaîne
complète A1 → A2 → A3 ne doit donc pas être présentée comme déjà opérationnelle.
Aucun de ces artefacts n'autorise l'exécution : la transition opérateur
ProjectV2 vers `En cours`, les politiques et le Scheduler restent les portes
d'entrée du travail.

## Installation et authentification

Le guide de référence est [INSTALLATION.md](INSTALLATION.md). Le script
`scripts/reconcile_projectv2_configuration.py` configure les champs et vues ;
il ne copie pas le bundle.

Un script autonome d'installation idempotente du bundle est prévu, mais n'est
pas encore livré. En attendant, suivre le guide, auditer les différences et ne
pas écraser les fichiers non gérés.

Les secrets Actions sont configurés dans le dépôt cible, sous
**Settings → Secrets and variables → Actions → Repository secrets** :

- `AUTODOC_EXCHANGE_GIT_TOKEN` : PAT limité à `newicody/projects`, Contents
  read/write, pour la publication Git ;
- `AUTODOC_ISSUE_COMMENT_TOKEN` : PAT limité à `newicody/projects`, Issues
  read/write, pour le commentaire consultatif.

Le jeton automatique `github.token` est fourni par Actions et borné par
`permissions`. Aucun secret n'est versionné. `GH_TOKEN` et
`GITHUB_TOKEN` sont des variables d'environnement, pas des secrets à créer.

## Validation

`scripts/check_projects_bundle_readiness.py` est un diagnostic en lecture
seule. Il ne déclenche pas de workflow. Un script distinct d'acceptation
fonctionnelle reste à créer ; il devra vérifier le déclenchement, l'artefact
Git, sa restauration/reprise et le commentaire, sans conserver dans la
documentation des numéros ponctuels d'Issue ou de run.

## Synchronisation vérifiée avec le dépôt cible

Lors du dernier contrôle de la branche `master` de `newicody/projects`,
les cinq formulaires, le workflow initial, les scripts de construction,
de readiness et de réconciliation, ainsi que `projectv2_views.json` étaient
identiques à leurs sources.

En revanche, le workflow `autodoc-copilot-refinement.yml` était absent du
dépôt cible. Plusieurs documents gérés et le manifeste étaient également en
dérive. Le parcours initial reste donc installé, mais le workflow de
reformulation n'est pas encore installé. Après synchronisation, relancer
l'audit `scripts/audit_projects_bundle_drift.py` ; ce relevé ponctuel doit
être remplacé par le résultat de chaque nouvel audit.
