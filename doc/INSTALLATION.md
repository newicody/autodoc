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
processus. Pour l'installation OpenRC fournie, le script init.d est lancé par
root, mais le processus applicatif est explicitement démarré avec
`start-stop-daemon --chuid eric:eric`. Le serveur, le Scheduler, Cell Lens et
le watcher Git ne fonctionnent donc pas avec les privilèges root.

Les modèles sont fournis dans `contrib/openrc/init.d/autodoc` et
`contrib/openrc/conf.d/autodoc`. Installer le premier sous
`/etc/init.d/autodoc` et le second sous `/etc/conf.d/autodoc`, puis adapter
`AUTODOC_ROOT`, `AUTODOC_PYTHON`, l'utilisateur et le groupe à l'installation.
Le répertoire d'état et le répertoire d'exécution sont préparés avec
l'appartenance de l'utilisateur du service.

L'authentification GitHub CLI reste celle de l'utilisateur du service : exécuter `gh auth login`
sous cet utilisateur. Le service transmet `HOME=/home/eric` et
`GH_CONFIG_DIR=/home/eric/.config/gh` au processus après la réduction des
privilèges. Il n'est pas nécessaire de configurer une seconde identité gh pour
root ni de placer les identifiants dans `/root/.config`. Le répertoire de
configuration doit être privé à eric (mode 0700 ; les fichiers contenant un
token ne doivent pas être lisibles par les autres utilisateurs). Ne pas mettre
de token dans le fichier versionné `/etc/conf.d/autodoc`.

Installation des modèles, depuis la racine du dépôt :

```sh
install -o root -g root -m 0755 contrib/openrc/init.d/autodoc /etc/init.d/autodoc
install -o root -g root -m 0644 contrib/openrc/conf.d/autodoc /etc/conf.d/autodoc
```

Configurer ensuite l'authentification avec l'identité du service :

```sh
su - eric
gh auth login
gh auth status
```

Le script OpenRC passe explicitement `HOME=/home/eric` et
`GH_CONFIG_DIR=/home/eric/.config/gh`, puis utilise
`start-stop-daemon --chuid eric:eric`. Il ne faut donc pas lancer
`gh auth login` comme root. Après installation, adapter le fichier
`/etc/conf.d/autodoc` si les chemins ou le groupe diffèrent.

### Git Exchange et réconciliation des statuts ProjectV2

Le service OpenRC configure le composant Git Exchange du Scheduler B avec les
variables suivantes, déclarées dans `/etc/conf.d/autodoc` :

```sh
AUTODOC_EXCHANGE_GIT_REPOSITORY="newicody/projects"
AUTODOC_EXCHANGE_GIT_BRANCH="master"
AUTODOC_EXCHANGE_SCAN_INTERVAL_SECONDS="30"
AUTODOC_EXCHANGE_PROJECT_V2_ID="PVT_kwHOA3ouXM4BdJZr"
AUTODOC_EXCHANGE_PROJECT_V2_STATUS_FIELD_ID="PVTSSF_lAHOA3ouXM4BdJZrzhXtB6Q"
```

Les deux identifiants ProjectV2 sont des identifiants de nœuds GraphQL, pas
des secrets. Ils doivent désigner le même tableau et son champ simple sélection
`Status`. Ils sont obligatoires ensemble : laisser les deux valeurs vides
désactive la réconciliation des statuts, tandis qu'une seule valeur renseignée
constitue une configuration invalide. Pour un autre tableau, remplacer les
deux identifiants par ceux retournés par l'API GraphQL GitHub. Ne pas remplacer
le ProjectV2 ID par l'URL du tableau ni le Status field ID par son libellé.

Le modèle `contrib/openrc/init.d/autodoc` exporte explicitement ces deux
variables dans l'environnement du Scheduler. C'est nécessaire : les valeurs
présentes dans `/etc/conf.d/autodoc` ne sont pas automatiquement transmises
au processus applicatif. Après toute modification du fichier de configuration
ou du modèle init.d, redémarrer le service :

```sh
rc-service autodoc restart
```

Vérifier ensuite que les deux valeurs sont présentes dans l'environnement du
processus Scheduler (adapter le chemin Python/script si le lancement diffère) :

```sh
PID=$(pgrep -f '^/home/eric/python/bin/python /home/eric/projet/git/autodoc/tools/run_autonomous_scheduler_openrc_0289.py
### Dépendance PostgreSQL du service OpenRC

Sur l'installation Gentoo actuellement inventoriée, PostgreSQL est géré par
son propre service versionné `postgresql-18`. Le modèle
`contrib/openrc/init.d/autodoc` place le service dans l'ordre de démarrage avec `after` et
vérifie explicitement `rc-service postgresql-18 status` avant de lancer
l'application. Il ne démarre, n'arrête ni ne configure PostgreSQL.

Le fichier `/etc/conf.d/autodoc` définit
`AUTODOC_POSTGRESQL_SERVICE` et
`AUTODOC_LOVE_INSTALLED_RUNTIME_CONFIG`. Ce dernier pointe par défaut vers
`$AUTODOC_ROOT/.var/config/love_installed_runtime.ini`. Ce fichier contient
les paramètres PostgreSQL et le mot de passe du rôle de base de données
`autodoc` ; il doit appartenir à l'utilisateur applicatif et être en mode
`0600`. Le script OpenRC contrôle le statut du service et ces permissions
système. La connexion psycopg du composant Python reste le contrôle
fonctionnel : elle vérifie réellement l'accès, l'authentification et le
schéma installé.

Exemple de préparation du fichier, après l'avoir créé et renseigné :

```sh
chown eric:eric /home/eric/projet/git/autodoc/.var/config/love_installed_runtime.ini
chmod 0600 /home/eric/projet/git/autodoc/.var/config/love_installed_runtime.ini
```

Si le nom du service PostgreSQL diffère sur une autre machine, adapter
`AUTODOC_POSTGRESQL_SERVICE` dans `/etc/conf.d/autodoc`. Les tables sont
créées par `tools/install_postgresql_schema_0287.py` pendant l'installation,
jamais au démarrage normal du Scheduler.


### Réinitialisation PostgreSQL

Pour repartir d'une base applicative vierge, suivre le runbook
[Réinitialisation et réinstallation PostgreSQL](runbooks/POSTGRESQL_RESET_AND_REINSTALL.md).
Il sauvegarde d'abord la base existante, ne supprime que `autodoc`, conserve
le rôle applicatif et les bases système, puis recrée le schéma avec
`tools/install_postgresql_schema_0287.py`. Cette opération destructive est
manuelle et ne fait jamais partie du démarrage OpenRC.

## Bundle GitHub Projects

La source canonique du bundle est
`templates/github/projects-repository/`. Le dépôt GitHub cible est
volontairement hors périmètre de la phase actuelle : aucun clone, audit,
synchronisation ou déploiement distant n'est demandé.

Le guide
[`templates/github/projects-repository/INSTALLATION.md`](../templates/github/projects-repository/INSTALLATION.md)
décrit les deux installateurs, leurs entrées interactives et le contrat de déploiement.
Deux scripts interactifs indépendants sont présents :
`tools/install_github_projects_bundle.py` installe les fichiers gérés du bundle ;
`tools/install_github_projectv2.py` applique les champs et vues ProjectV2.
Le guide du bundle décrit leurs entrées, jetons et confirmations.

Le réconciliateur
`scripts/reconcile_projectv2_configuration.py` configure les champs et vues
ProjectV2 ; il ne copie pas le bundle. Le diagnostic
`scripts/check_projects_bundle_readiness.py` est en lecture seule. Les
secrets Actions et le jeton ProjectV2 ne seront configurés qu'au moment du
déploiement distant.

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
 | head -n 1)
test -n "$PID"
tr '\\0' '\\n' < "/proc/$PID/environ" | grep '^AUTODOC_EXCHANGE_PROJECT_V2_'
```

Le processus utilise l'authentification GitHub CLI de l'utilisateur du service
(`gh auth status`). Aucun token ne doit être ajouté à `/etc/conf.d/autodoc`.
À chaque cycle du composant Git Exchange, le Scheduler lit les éléments du
ProjectV2, compare le champ `Status` à la dernière observation durable,
enregistre les états initiaux et les transitions dans PostgreSQL via le
composant cellulaire, puis actualise la projection d'activité sur les Issues
racines. Ce suivi n'admet pas de recherche et n'autorise aucune exécution du
Scheduler.

Les fichiers suivis dans Git sont les modèles de référence. Lors d'une mise à
jour d'installation existante, fusionner leurs changements dans
`/etc/conf.d/autodoc` et `/etc/init.d/autodoc` sans écraser les autres
paramètres locaux (notamment ceux de PostgreSQL). Les deux modèles doivent
rester synchronisés avec les variables documentées ici.

Le Scheduler ne remplace pas l'init système et ne doit pas démarrer un second
orchestrateur.

### Dépendance PostgreSQL du service OpenRC

Sur l'installation Gentoo actuellement inventoriée, PostgreSQL est géré par
son propre service versionné `postgresql-18`. Le modèle
`contrib/openrc/init.d/autodoc` place le service dans l'ordre de démarrage avec `after` et
vérifie explicitement `rc-service postgresql-18 status` avant de lancer
l'application. Il ne démarre, n'arrête ni ne configure PostgreSQL.

Le fichier `/etc/conf.d/autodoc` définit
`AUTODOC_POSTGRESQL_SERVICE` et
`AUTODOC_LOVE_INSTALLED_RUNTIME_CONFIG`. Ce dernier pointe par défaut vers
`$AUTODOC_ROOT/.var/config/love_installed_runtime.ini`. Ce fichier contient
les paramètres PostgreSQL et le mot de passe du rôle de base de données
`autodoc` ; il doit appartenir à l'utilisateur applicatif et être en mode
`0600`. Le script OpenRC contrôle le statut du service et ces permissions
système. La connexion psycopg du composant Python reste le contrôle
fonctionnel : elle vérifie réellement l'accès, l'authentification et le
schéma installé.

Exemple de préparation du fichier, après l'avoir créé et renseigné :

```sh
chown eric:eric /home/eric/projet/git/autodoc/.var/config/love_installed_runtime.ini
chmod 0600 /home/eric/projet/git/autodoc/.var/config/love_installed_runtime.ini
```

Si le nom du service PostgreSQL diffère sur une autre machine, adapter
`AUTODOC_POSTGRESQL_SERVICE` dans `/etc/conf.d/autodoc`. Les tables sont
créées par `tools/install_postgresql_schema_0287.py` pendant l'installation,
jamais au démarrage normal du Scheduler.


### Réinitialisation PostgreSQL

Pour repartir d'une base applicative vierge, suivre le runbook
[Réinitialisation et réinstallation PostgreSQL](runbooks/POSTGRESQL_RESET_AND_REINSTALL.md).
Il sauvegarde d'abord la base existante, ne supprime que `autodoc`, conserve
le rôle applicatif et les bases système, puis recrée le schéma avec
`tools/install_postgresql_schema_0287.py`. Cette opération destructive est
manuelle et ne fait jamais partie du démarrage OpenRC.

## Bundle GitHub Projects

La source canonique du bundle est
`templates/github/projects-repository/`. Le dépôt GitHub cible est
volontairement hors périmètre de la phase actuelle : aucun clone, audit,
synchronisation ou déploiement distant n'est demandé.

Le guide
[`templates/github/projects-repository/INSTALLATION.md`](../templates/github/projects-repository/INSTALLATION.md)
décrit les deux installateurs, leurs entrées interactives et le contrat de déploiement.
Deux scripts interactifs indépendants sont présents :
`tools/install_github_projects_bundle.py` installe les fichiers gérés du bundle ;
`tools/install_github_projectv2.py` applique les champs et vues ProjectV2.
Le guide du bundle décrit leurs entrées, jetons et confirmations.

Le réconciliateur
`scripts/reconcile_projectv2_configuration.py` configure les champs et vues
ProjectV2 ; il ne copie pas le bundle. Le diagnostic
`scripts/check_projects_bundle_readiness.py` est en lecture seule. Les
secrets Actions et le jeton ProjectV2 ne seront configurés qu'au moment du
déploiement distant.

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
