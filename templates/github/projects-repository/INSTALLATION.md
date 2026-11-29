# Installation du bundle `newicody/projects`

Ce guide décrit l'installation actuelle du bundle externe. Le dépôt Autodoc
reste la source ; `newicody/projects` reçoit les formulaires, workflows,
scripts et fichiers ProjectV2.

## 1. Préparer les dépôts

- Source : `/home/eric/projet/git/autodoc`
- Destination : `/home/eric/projet/git/projects`
- Dépôt cible : `newicody/projects`
- Source du bundle : `templates/github/projects-repository/`

Mettre à jour les deux clones avec une avance rapide, puis vérifier leur état
avant toute copie. Ne pas écraser des modifications locales non commitées.

## 2. Installer ou mettre à jour les fichiers

Le script autonome d'installation idempotente n'est pas encore présent.
Jusqu'à sa livraison, utiliser l'audit de dérive puis une copie contrôlée.

Depuis le dépôt Autodoc, définir les chemins :

```bash
AUTODOC=/home/eric/projet/git/autodoc
PROJECTS=/home/eric/projet/git/projects
SRC="$AUTODOC/templates/github/projects-repository"
DST="$PROJECTS"
```

Auditer d'abord les fichiers gérés :

```bash
python "$SRC/scripts/audit_projects_bundle_drift.py" \
  --source "$SRC" \
  --destination "$DST" \
  --manifest "$SRC/projects_bundle_manifest.json" \
  --format json
```

Examiner `copy_candidates`, `safe_delete_candidates`,
`unknown_extra_files` et les chemins modifiés. Ne supprimer que les chemins
explicitement retirés dans le manifeste, après revue. Ne jamais utiliser
`rsync --delete`.

Prévisualiser puis copier les fichiers gérés :

```bash
rsync -aivn --exclude README.md "$SRC"/ "$DST"/
```

Après revue du preview :

```bash
rsync -aiv --exclude README.md "$SRC"/ "$DST"/
cp "$SRC/README.md" "$DST/AUTODOC_PROJECTS_BUNDLE.md"
```

Contrôler le diff, puis committer et pousser uniquement les fichiers vérifiés.
Les fichiers non gérés du dépôt destination doivent être conservés.

## 3. Secrets Actions du dépôt cible

Configurer les secrets dans :

```text
newicody/projects
→ Settings
→ Secrets and variables
→ Actions
→ Repository secrets
```

| Nom exact | Type | Droits du PAT | Usage |
|---|---|---|---|
| `AUTODOC_EXCHANGE_GIT_TOKEN` | Repository secret | Fine-grained PAT limité à `newicody/projects`, Contents: read and write | Restaurer et publier les artefacts d'échange Git. |
| `AUTODOC_ISSUE_COMMENT_TOKEN` | Repository secret | Fine-grained PAT limité à `newicody/projects`, Issues: read and write | Publier le commentaire consultatif sur l'Issue. |

Les secrets sont distincts et ne doivent jamais être copiés dans le dépôt,
les artefacts ou les journaux.

Le jeton automatique `github.token` est fourni par GitHub Actions. Ses droits
sont déterminés par le bloc `permissions` du workflow. Les variables
d'environnement `GH_TOKEN` et `GITHUB_TOKEN` ne sont que des noms sous
lesquels un jeton est transmis à GitHub CLI ou Copilot ; elles ne demandent
pas la création de secrets supplémentaires.

Ne pas créer `AUTODOC_COPILOT_TOKEN` : ancien nom non utilisé par les
workflows actuels. `AUTODOC_COPILOT_ADVISORY_ENABLED` n'est pas un interrupteur
du workflow initial déclenché par `issues.opened`.

## 4. Authentification locale ProjectV2

Les scripts locaux de réconciliation et de diagnostic utilisent le compte
authentifié par GitHub CLI. Le réconciliateur et le diagnostic de readiness
attendent par défaut `AUTODOC_PROJECT_TOKEN`, puis transmettent cette valeur
à GitHub CLI sous `GH_TOKEN`.

Exemple de transmission dans le shell, sans afficher le jeton :

```bash
export AUTODOC_PROJECT_TOKEN="$(gh auth token -h github.com)"
export GH_TOKEN="$AUTODOC_PROJECT_TOKEN"
test -n "$AUTODOC_PROJECT_TOKEN"
```

Cette authentification locale est distincte des secrets Actions. Elle doit
disposer des droits ProjectV2 nécessaires sur le projet utilisateur. Ne pas
versionner la valeur et la supprimer du shell après usage.

## 5. Réconcilier ProjectV2

La configuration déclarative est `projectv2_views.json`. Le script
`scripts/reconcile_projectv2_configuration.py` prépare un plan en lecture
seule par défaut. Il peut créer les champs et vues manquants après contrôle du
plan, autorisations explicites et confirmation de son digest.

Ce réconciliateur ne copie pas les formulaires ou workflows et ne configure
pas les secrets ni les permissions Actions. Les réglages de présentation qui
ne sont pas exposés par l'API peuvent nécessiter une intervention manuelle.

## 6. Vérifier la préparation du bundle

`scripts/check_projects_bundle_readiness.py` vérifie la configuration
ProjectV2, le workflow et les permissions Actions en lecture seule. Il ne
crée pas d'Issue, ne lance pas de workflow et ne publie rien.

Le script d'acceptation fonctionnelle reste à créer. Après sa livraison, il
devra être explicitement lancé par l'opérateur et vérifier une Issue de test,
le run associé, l'artefact Git, sa restauration/reprise et le commentaire.
Les résultats de chaque exécution (Issue et run) seront rapportés à l'écran
et ne seront pas figés dans ce guide.

## 7. Périmètre fonctionnel

Le sous-parcours initial validé est :

```text
Issue de recherche ouverte
→ demande autoritative
→ premier avis Copilot v2
→ artefact initial publié dans Git
→ commentaire consultatif
```

Le publisher serveur et le workflow de reformulation après push de
`server-response.json` sont présents dans le code source. Le fournisseur
d'instantanés réels, l'appel vivant du publisher et la validation complète
A1 → A2 → A3 restent à raccorder. La transition ProjectV2 vers `En cours`
reste distincte et passe par les contrôles d'admission du Scheduler.

## 8. État de synchronisation observé

Le dernier contrôle du dépôt cible `newicody/projects` a confirmé que le
workflow initial `autodoc-controlled-research.yml`, les cinq formulaires,
les scripts de préparation/readiness/réconciliation et la configuration
`projectv2_views.json` correspondaient aux sources.

Le workflow `autodoc-copilot-refinement.yml` était absent du dépôt cible.
Le manifeste, le guide d'installation, le README de bundle, le modèle de board
et les deux documents Copilot présentaient également des différences. Le
workflow de reformulation n'est donc pas installé dans le dépôt cible au
moment de ce contrôle.

Ce relevé est un constat ponctuel, pas une garantie permanente. Après chaque
synchronisation, exécuter l'audit du bundle et vérifier les chemins gérés,
puis mettre à jour ce paragraphe si le résultat change.



Les fichiers attendus sont :

```text
.github/workflows/autodoc-controlled-research.yml
.github/workflows/autodoc-copilot-refinement.yml
```

Comparer leur contenu avec les fichiers source du bundle. Les Actions
référencées doivent être autorisées par la politique Actions du dépôt. Le
workflow initial utilise les secrets bornés documentés ci-dessus ; le workflow
de reformulation utilise le jeton automatique pour lire et Copilot, et le
secret Git dédié pour publier l'artefact reformulé.

Ne pas considérer la présence des fichiers source dans Autodoc comme une
preuve qu'ils sont installés dans le dépôt Projects.
