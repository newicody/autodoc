# Installation future du bundle GitHub Projects

## Périmètre actuel

Le bundle est maintenu dans Autodoc, sous
`templates/github/projects-repository/`. Le dépôt GitHub cible est
volontairement ignoré pendant cette phase : ce guide ne demande ni clone,
ni copie, ni audit distant, ni modification de dépôt.

L'installation sera réalisée ultérieurement par un script autonome
développé et vérifié dans Autodoc. Ce script devra être idempotent, fonctionner
en prévisualisation par défaut, vérifier le manifeste, installer et mettre à
jour les seuls fichiers gérés, détecter les modifications locales inattendues,
préserver les fichiers non gérés et produire un compte rendu. Il ne devra
jamais copier de secrets ni modifier les permissions distantes.

Le script n'est pas encore présent. Les commandes de copie manuelle ne sont
donc volontairement pas proposées comme procédure d'exploitation.

## Sources du bundle

- `.github/ISSUE_TEMPLATE/` : formulaires GitHub ;
- `.github/workflows/` : workflows du cadrage initial et de reformulation ;
- `scripts/` : outils de construction, publication, diagnostic et
  réconciliation ProjectV2 ;
- `projectv2_views.json` : déclaration des champs et vues ;
- `projects_bundle_manifest.json` : inventaire des chemins gérés et retirés.

Le manifeste est la référence pour les fichiers gérés. Les fichiers hors
manifeste ne doivent pas être considérés comme installables automatiquement
sans décision explicite.

## Authentification prévue au déploiement

Les noms ci-dessous sont les noms exacts attendus par les workflows source.
Ils devront être configurés uniquement dans le dépôt cible, au moment de son
installation, sous **Settings → Secrets and variables → Actions → Repository
secrets**.

| Nom exact | Type | Droits attendus | Utilisation |
|---|---|---|---|
| `AUTODOC_EXCHANGE_GIT_TOKEN` | Repository secret | Fine-grained PAT limité au dépôt cible, Contents: read and write | Lecture/restauration et publication des artefacts d'échange Git. |
| `AUTODOC_ISSUE_COMMENT_TOKEN` | Repository secret | Fine-grained PAT limité au dépôt cible, Issues: read and write | Publication du commentaire consultatif. |

Le jeton automatique `github.token` est fourni par GitHub Actions et limité
par le bloc `permissions` de chaque workflow. Les variables d'environnement
`GH_TOKEN` et `GITHUB_TOKEN` sont des noms de réception utilisés par les
scripts et outils ; elles ne sont pas des secrets à créer.

Ne pas créer `AUTODOC_COPILOT_TOKEN` : le diagnostic de readiness le signale
comme ancien nom de secret. Le workflow initial utilise explicitement
`AUTODOC_EXCHANGE_GIT_TOKEN` et `AUTODOC_ISSUE_COMMENT_TOKEN`.

## Authentification locale ProjectV2

Les outils locaux suivants attendent par défaut la variable
`AUTODOC_PROJECT_TOKEN` :

- `scripts/reconcile_projectv2_configuration.py` ;
- `scripts/check_projects_bundle_readiness.py` (paramètre
  `--token-env`, valeur par défaut `AUTODOC_PROJECT_TOKEN`).

Le réconciliateur transmet cette valeur à GitHub CLI sous `GH_TOKEN`.
Cette authentification ne sera nécessaire qu'au moment du contrôle ou du
déploiement ProjectV2. Aucun jeton ne doit être écrit dans le dépôt ou les
journaux.

## Responsabilités des scripts existants

- `scripts/audit_projects_bundle_drift.py` : compare les fichiers source et
  destination à partir du manifeste ; il n'installe rien.
- `scripts/check_projects_bundle_readiness.py` : vérifie la préparation
  ProjectV2 et les prérequis Actions en lecture seule ; il ne crée pas
  d'Issue et ne déclenche pas de workflow.
- `scripts/reconcile_projectv2_configuration.py` : prépare un plan puis,
  après autorisation explicite et confirmation du digest, crée/réconcilie les
  ressources ProjectV2 déclarées ; il ne copie pas les formulaires ou workflows.

Le futur installateur du bundle devra rester distinct du réconciliateur
ProjectV2. Il ne devra pas devenir un gestionnaire de secrets ou de permissions.

## Validation prévue

Deux validations distinctes sont à prévoir :

1. **Installation du bundle** : vérifier le manifeste, le plan à blanc,
   l'idempotence, les mises à jour des fichiers gérés, la détection des
   collisions et la préservation des fichiers non gérés.
2. **Acceptation fonctionnelle** : après installation explicite, lancer un
   test contrôlé qui vérifie le déclenchement initial, l'artefact Git, sa
   restauration/reprise et le commentaire. Le parcours complet A1 → A2 → A3
   nécessitera en plus le raccordement vivant du fournisseur d'état serveur
   et la reformulation Copilot.

Les scripts d'acceptation restent à développer. Aucun identifiant d'Issue ou
de run de démonstration ne constitue une procédure reproductible.

## Autorité fonctionnelle

L'ouverture d'une Issue déclenche le cadrage initial. La transition
ProjectV2 vers `En cours` est une demande distincte d'exécution qui doit
passer par les contrôles de politique et l'admission du Scheduler. La
publication d'un artefact Copilot ne déclenche jamais une tâche.
