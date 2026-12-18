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

Le Scheduler B utilise le composant Git Exchange configuré dans
`config/config.ini`, section `[git_exchange]` puis `[[scan]]`.
Le modèle suivi déclare :

- `repository = newicody/projects`
- `branch = master`
- `interval_seconds = 30`

Les identifiants `project_v2_id` et `status_field_id` sont à renseigner dans
cette même section pour activer la réconciliation ProjectV2. Ils désignent
respectivement le tableau et son champ simple sélection `Status`; ils sont
obligatoires ensemble. Ce sont des identifiants publics GraphQL, pas des
secrets. Les identifiants actuellement utilisés pour le tableau
`newicody/projects` sont déjà renseignés dans le modèle suivi. Pour un autre
tableau, les remplacer par les identifiants retournés par l'API GraphQL GitHub.
Ces paramètres ne sont pas transmis par des variables `AUTODOC_EXCHANGE_*` :
Python les lit depuis
la configuration centrale lors du chargement applicatif.

Après une modification de `config/config.ini`, redémarrer le service :

```sh
rc-service autodoc restart
```

Le script de service reste responsable du placement OpenRC et du lancement du
Scheduler B. Il ne charge aucun fichier INI.

### Dépendance PostgreSQL du service OpenRC

Sur l'installation Gentoo actuellement inventoriée, PostgreSQL est géré par
son propre service versionné `postgresql-18`. Le modèle
`contrib/openrc/init.d/autodoc` place le service dans l'ordre de démarrage et
vérifie explicitement `rc-service postgresql-18 status` avant de lancer
l'application. Il ne démarre, n'arrête ni ne configure PostgreSQL.

Les paramètres applicatifs PostgreSQL sont dans
`config/config.ini`, sous `[love_installed_runtime]` puis
`[[postgresql]]` : hôte, port, base, utilisateur, mot de passe, mode SSL,
schéma et délai de connexion. Le modèle versionné livre actuellement un champ
`password` vide ; dans cet état, la connexion est tentée avec un mot de passe
vide. Ne pas inscrire un vrai secret dans Git. Le mécanisme de fourniture locale
d'un secret PostgreSQL doit être défini avant un déploiement exigeant un mot de
passe : aucun fichier privé supplémentaire ni variable
`AUTODOC_LOVE_INSTALLED_RUNTIME_CONFIG` n'est lu par le runtime actuel.

Les cinq fichiers ConfigObj sont chargés par le point d'entrée Python.
OpenRC ne lit aucun INI. Les chemins des modèles OpenVINO sont définis dans
`config/paths.ini`, section `[paths]` puis `[[love_installed_runtime]]`.
Aucune configuration séparée `love_installed_runtime.ini` n'est requise ni
utilisée.

Si le nom du service PostgreSQL diffère sur une autre machine, adapter
`AUTODOC_POSTGRESQL_SERVICE` dans `/etc/conf.d/autodoc`. Les tables sont
créées par `tools/install_postgresql_schema_0287.py` pendant l'installation,
jamais au démarrage normal du Scheduler. OpenRC vérifie seulement que le
service PostgreSQL est actif ; la connexion psycopg du composant Python
effectue le contrôle fonctionnel de l'accès, de l'authentification et du
schéma installé.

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
décrit les deux installateurs, leurs entrées interactives et le contrat de
déploiement. Deux scripts interactifs indépendants sont présents :
`tools/install_github_projects_bundle.py` installe les fichiers gérés du
bundle ; `tools/install_github_projectv2.py` applique les champs et vues
ProjectV2. Le guide du bundle décrit leurs entrées, jetons et confirmations.

Le réconciliateur `scripts/reconcile_projectv2_configuration.py` configure
les champs et vues ProjectV2 ; il ne copie pas le bundle. Le diagnostic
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
