# Installation du bundle GitHub Projects

Version du guide : `0295-git-artifact-exchange`.

## Deux installations indépendantes

L'installation est séparée en deux opérations et deux scripts. Le dépôt cible
reste volontairement hors périmètre tant que l'opérateur ne lance pas
explicitement le script correspondant.

| Script | Responsabilité | Cible |
|---|---|---|
| `tools/install_github_projects_bundle.py` | Copie les fichiers gérés du bundle depuis Autodoc | Dépôt GitHub `newicody/projects` |
| `tools/install_github_projectv2.py` | Crée les champs et vues déclarés dans `projectv2_views.json` | ProjectV2 utilisateur `newicody`, projet n° 3 |

Le premier ne modifie pas ProjectV2. Le second ne copie aucun fichier et ne
modifie ni workflows, ni secrets, ni permissions Actions. Aucun des deux ne
configure les secrets GitHub Actions : ceux-ci restent une opération
distincte de configuration sécurisée.

## 1. Installer les fichiers du bundle

Depuis la racine du dépôt Autodoc, lancer :

```bash
python tools/install_github_projects_bundle.py
```

Le script demande le dépôt cible (par défaut celui du manifeste), puis le
jeton GitHub si la variable `AUTODOC_BUNDLE_INSTALL_TOKEN` n'est pas déjà
définie. Le jeton doit être un fine-grained PAT limité au dépôt cible avec
**Contents: read and write**. La saisie interactive du jeton est masquée.

Le script lit `projects_bundle_manifest.json`, vérifie tous les fichiers
source, récupère les fichiers distants et affiche un plan :

- fichier absent : création ;
- fichier identique : aucune action ;
- fichier différent : conflit, aucun écrasement par défaut.

Il ne supprime jamais les chemins retirés du manifeste et ne touche jamais
aux fichiers inconnus/non gérés. Les fichiers différents nécessitent une
relance avec `--replace-different`, puis une confirmation interactive
explicite. Chaque fichier modifié est publié par l'API Contents et produit
son commit Git.

Pour examiner uniquement le plan sans écrire :

```bash
python tools/install_github_projects_bundle.py --dry-run
```

La commande ne réalise aucun changement distant. Le jeton peut aussi être
fourni dans l'environnement sous le nom `AUTODOC_BUNDLE_INSTALL_TOKEN` ;
ne jamais le placer dans une ligne de commande, un fichier versionné ou un
journal.

## 2. Installer les champs et vues ProjectV2

Cette opération est séparée de la copie du bundle. Depuis la racine
d'Autodoc, lancer :

```bash
python tools/install_github_projectv2.py
```

Le script demande le jeton si `AUTODOC_PROJECT_TOKEN` n'est pas défini.
Ce fine-grained PAT doit disposer des droits nécessaires pour lire le
ProjectV2 utilisateur et créer les champs et vues du projet déclaré dans
`projectv2_views.json` (propriétaire `newicody`, projet n° 3). La saisie
interactive est masquée.

Le script appelle d'abord le réconciliateur existant en lecture seule,
affiche les champs/vues manquants et le digest du plan. Aucune mutation n'est
possible à cette étape. Pour appliquer, l'opérateur doit saisir exactement
`INSTALLER <digest>`. Le réconciliateur recalcule le plan et n'applique que
si le digest confirmé correspond encore. Les autorisations de mutation sont
activées uniquement par le wrapper pendant cette exécution confirmée.

Les vues dont certains réglages de présentation ne sont pas exposés par
l'API peuvent encore demander une finition manuelle dans GitHub.

## 3. Secrets des workflows (opération distincte)

Après installation du bundle, les secrets attendus par les workflows source
seront configurés dans le dépôt cible sous **Settings → Secrets and variables
→ Actions → Repository secrets** :

| Nom exact | Type | Droits attendus | Utilisation |
|---|---|---|---|
| `AUTODOC_EXCHANGE_GIT_TOKEN` | Repository secret | Fine-grained PAT limité au dépôt cible, Contents: read and write | Lecture/restauration et publication des artefacts d'échange Git. |
| `AUTODOC_ISSUE_COMMENT_TOKEN` | Repository secret | Fine-grained PAT limité au dépôt cible, Issues: read and write | Publication du commentaire consultatif. |

Ces secrets ne sont pas demandés par les deux installateurs et ne sont jamais
copiés depuis l'environnement local. Le jeton automatique `github.token` est
fourni par Actions et borné par les permissions de chaque workflow.
`GH_TOKEN` et `GITHUB_TOKEN` sont des noms d'environnement de réception,
pas des secrets supplémentaires.

Ne pas créer `AUTODOC_COPILOT_TOKEN` : c'est un ancien nom non utilisé.

## 4. Autres scripts du bundle

- `scripts/audit_projects_bundle_drift.py` compare le bundle et un clone local ;
  il est en lecture seule.
- `scripts/check_projects_bundle_readiness.py` contrôle les prérequis
  ProjectV2 et Actions en lecture seule ; il ne crée pas d'Issue et ne lance
  aucun workflow.
- `scripts/reconcile_projectv2_configuration.py` reste le moteur de plan et
  de mutation utilisé par l'installateur ProjectV2. Il ne copie pas le bundle.

## 5. Validation

Les tests unitaires des deux installateurs couvrent le plan, les conflits,
l'idempotence et les barrières de mutation. Ils ne remplacent pas une
validation contre un dépôt et un ProjectV2 réels.

L'acceptation fonctionnelle du workflow reste un test distinct : après
installation et configuration des secrets, un script dédié devra créer une
Issue de test à la demande de l'opérateur, puis vérifier le workflow,
l'artefact Git, sa restauration/reprise et le commentaire. Ce script
d'acceptation n'est pas encore livré.

## Autorité fonctionnelle

L'ouverture d'une Issue déclenche le cadrage initial. La transition ProjectV2
vers `En cours` est une demande distincte d'exécution qui passe par les
politiques et l'admission du Scheduler. L'installation du bundle ou des vues ne déclenche aucune tâche de recherche.

Le contrat consultatif v2 et ses limites sont décrits dans
[COPILOT_ADVISORY_V2.md](COPILOT_ADVISORY_V2.md). Ce document ne confère
aucune autorité d'exécution et ne remplace pas l'admission du Scheduler.


Version du guide : `0286-r3`.
Version du guide : `0284-r9`.
Version du guide : `0284-r1-r5`.

## 6. Évolution des capacités spécialistes (0286-r3 et 0286-r4)

Le bundle ajoute un formulaire dédié
`.github/ISSUE_TEMPLATE/specialist-capability-growth.yml`. Il collecte la
référence et la version de base du spécialiste, l'action demandée, la
capacité, la description, les preuves et les critères de validation. Ce
formulaire constitue une demande, jamais une approbation ni une autorisation
d'exécution. La décision opérateur reste locale dans Autodoc.

La configuration `projectv2_views.json` déclare les champs de revue :
`Spécialiste`, `Révision spécialiste`, `Capacité proposée`,
`Action capacité`, `Décision capacité`, `Statut révision`,
`Référence SQL`, `Digest décision` et `Laboratoire`. Elle déclare aussi
la vue tabulaire `Révisions spécialistes`.

Ces éléments sont installés par le bundle et le réconciliateur ProjectV2
déjà décrits ci-dessus. La vue peut nécessiter une finition manuelle si
l'API ProjectV2 ne permet pas de configurer certains réglages de présentation.
Les champs et vues restent une projection de revue : PostgreSQL conserve
l'autorité durable et le Scheduler reste l'unique autorité d'orchestration.


## 7. Compatibilité historique et chemins retirés

Le marqueur historique `AUTODOC_COPILOT_ADVISORY_ENABLED=false`
correspond au défaut d'installation défini en 0284-r1-r5. Il est conservé
pour la traçabilité cumulative ; **il n'est pas lu par les workflows actuels
de ce bundle** et ne constitue pas un commutateur de leur exécution.
Le workflow initial courant fixe explicitement
`AUTODOC_COPILOT_REQUIRED_RESOLVED: "true"`. Toute évolution de ce
comportement doit être faite dans le workflow et ses contrôles, pas en
ajoutant un secret ou une variable supposée active.

L'installateur suit exclusivement les chemins actifs du manifeste. Les
chemins retirés sont signalés pour revue, jamais supprimés automatiquement.
**Ne pas utiliser `--delete`** : cette option n'est pas une opération
prise en charge par l'installateur et aucune suppression distante n'est
nécessaire à l'installation cumulative.
