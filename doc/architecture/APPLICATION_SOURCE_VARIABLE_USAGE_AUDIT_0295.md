# Audit d'utilisation des variables dans les sources

**Référence de baseline historique :** `128234910fa49f8f7f0c3c83c35a34d9340b1bc3`, branche `docs/unification-027x`. Les sections 10 à 13 documentent les corrections et revalidations postérieures, dont la migration finale vers les quatre INI ConfigObj.  
**Périmètre statique :** les 716 fichiers Python sous `src/` et `tools/`, avec recherche des accès à l'environnement (`os.environ`, `os.getenv`, `environ[]`), des variables transmises aux processus enfants et des chemins absolus usuels. Les lanceurs OpenRC suivis dans `contrib/openrc/` et les modèles sous `templates/openrc/` ont également été inspectés.

Cet audit porte sur les variables de configuration, variables d'environnement, chemins et interrupteurs opératoires. Il ne prétend pas faire une analyse de vivacité de toutes les variables locales Python. Les chemins de test, prototypes historiques et outils de développement sont distingués du parcours runtime canonique.

## 1. Conclusion

L'usage des variables n'est pas encore conforme à la règle « les INI portent la configuration ; l'environnement ne transporte que les secrets et le bootstrap nécessaire ».

Le service canonique OpenRC est plutôt bien isolé : le script prépare le compte, le cgroup et le lancement, puis retire plusieurs variables `AUTODOC_*` avant d'exécuter Python. Le code Python lit alors les quatre INI. En revanche, des chemins, choix de modèle, autorisations et paramètres d'outils restent lus directement depuis l'environnement dans des sources secondaires.

Les principaux écarts constatés sont :

1. `AUTODOC_CONTROLFS_ROOT` est une configuration de chemin runtime lue directement par un adaptateur Python.
2. Les emplacements E5 ont plusieurs valeurs de repli codées en dur et une variable d'environnement legacy, alors que le chemin du modèle est déjà déclaré dans `paths.ini`.
3. Des commandes ponctuelles utilisent des variables d'environnement comme interrupteurs de mutation, en parallèle de permissions déclarées dans `config.ini`.
4. Plusieurs outils conservent une configuration INI historique indépendante ou ne savent plus appeler le chargeur manuel actuel.
5. Le nom de variable utilisé pour le mot de passe PostgreSQL par le readiness ne correspond pas au modèle de configuration actuel.
6. Certaines définitions d'environnement dans les templates OpenRC ne sont plus lues par les sources du Scheduler B.

**Aucune source applicative n'a été modifiée dans cet audit.** Les constats ci-dessous constituent la base des corrections ultérieures.

## 2. Variables du lanceur OpenRC canonique

Le couple de lancement de référence est :

- [contrib/openrc/conf.d/autodoc](../../contrib/openrc/conf.d/autodoc)
- [contrib/openrc/init.d/autodoc](../../contrib/openrc/init.d/autodoc)

Le premier fichier définit les valeurs système ; le second prépare les ressources sous privilèges root, place le processus dans le cgroup, puis exécute Python sous l'identité applicative.

| Variable | Utilisation shell | Arrive dans Python ? | Classe |
|---|---|---|---|
| `AUTODOC_USER`, `AUTODOC_GROUP` | Identité Unix et permissions du cgroup. | Non : supprimées avant `exec setpriv`. | Bootstrap système nécessaire. |
| `AUTODOC_HOME` | Définit `HOME`. | La valeur reste visible sous le nom standard `HOME`, pas sous `AUTODOC_HOME`. | Bootstrap système. |
| `AUTODOC_ROOT` | Répertoire du dépôt et chemin du runner Python. | Non : supprimée avant Python. | Bootstrap de lancement nécessaire. |
| `AUTODOC_PYTHON` | Interpréteur exécuté. | Non : supprimée avant Python. | Bootstrap de lancement nécessaire. |
| `AUTODOC_CGROUP_PATH` | Création, contrôle et placement du processus dans le cgroup v2. | Non : supprimée avant Python. | Bootstrap système nécessaire. |
| `AUTODOC_CGROUP_MOUNT_POINT` | Montage cgroup v2 utilisé par le script root. | Non : supprimée avant Python. | Bootstrap système nécessaire. |
| `AUTODOC_GH_CONFIG_DIR` | Prépare `GH_CONFIG_DIR`. | La variable standard `GH_CONFIG_DIR` reste visible. | Chemin de configuration GitHub CLI. |
| `AUTODOC_POSTGRESQL_SERVICE` | Dépendance et vérification `rc-service`. | Non exportée au runtime Python. | Paramètre OpenRC uniquement. |
| `AUTODOC_RUN_DIR` | PID file sous `/run/autodoc`. | Non exportée au runtime Python. | Paramètre OpenRC uniquement. |
| `AUTODOC_STATE_DIR` | Création et permissions des répertoires d'état avant démarrage. | Non exportée au runtime Python. | Paramètre OpenRC uniquement. |

Le processus Python conserve les variables standard `HOME`, `USER`, `LOGNAME`, `PATH` et `GH_CONFIG_DIR`. Ce sont des informations nécessaires à l'environnement Unix et à GitHub CLI, pas les paramètres fonctionnels des composants.

### Synchronisation obligatoire avec paths.ini

Les valeurs de bootstrap doivent rester cohérentes avec celles que Python relit :

| OpenRC | paths.ini | Motif |
|---|---|---|
| `AUTODOC_ROOT` | `repository_root` | Racine du dépôt côté shell et côté Python. |
| `AUTODOC_PYTHON` | `python_executable` | Interpréteur du service et des outils enfants. |
| `AUTODOC_CGROUP_MOUNT_POINT` | `cgroup_mount_point` | Contrôle du cgroup avant et après le lancement. |
| `AUTODOC_CGROUP_PATH` | `scheduler_cgroup_path` | Emplacement du Scheduler dans l'arbre cgroup v2. |
| `AUTODOC_STATE_DIR` | `state_root` | Création des répertoires avant que Python les utilise. |

Ces doublons sont acceptables uniquement parce qu'OpenRC ne doit pas lire les INI et doit préparer le cgroup avant le lancement de Python. Ils doivent être traités comme un contrat de bootstrap strict, non comme une seconde configuration fonctionnelle.

**Point résiduel :** `GH_CONFIG_DIR` est transmis par OpenRC et conservé dans la whitelist de `LocalProcessComponent`. Il n'existe pas dans `paths.ini`. Il faut soit s'appuyer sur le chemin standard `$HOME/.config/gh`, soit déclarer ce chemin dans `paths.ini` et le transmettre explicitement au processus enfant. Ne pas ajouter un nouveau système de configuration.

Références : [init.d/autodoc](../../contrib/openrc/init.d/autodoc), [conf.d/autodoc](../../contrib/openrc/conf.d/autodoc), [whitelist LocalProcess](../../src/context/local_process_component_0289.py).

## 3. Variables d'environnement lues dans les sources Python

### 3.1 Secrets externes ou métadonnées fournies par GitHub

| Variable / mécanisme | Sources | Usage | État |
|---|---|---|---|
| `GITHUB_TOKEN` / `GH_TOKEN` | Outils GitHub, `LocalProcessComponent`, GitHub CLI. | Secret d'authentification ; les lecteurs du parcours central peuvent choisir le nom par `token_env` dans `config.ini`. | À conserver comme secret, mais le nom doit venir de la configuration centrale lorsque celle-ci existe. |
| `qdrant.api_key_env` | `love_manual_runtime_configuration_0287.py`, readiness Qdrant et fabriques. | Le nom est lu depuis `config.ini`, la valeur du secret depuis l'environnement. | Correct comme frontière de secret ; la clé est actuellement vide dans le fichier versionné. |
| `GITHUB_EVENT_PATH`, `GITHUB_RUN_ID`, `GITHUB_RUN_ATTEMPT`, `GITHUB_EVENT_NAME`, `GITHUB_SHA` | `tools/build_github_action_ticket_artifact_from_event.py`. | Métadonnées que GitHub Actions injecte à l'exécution. | Variables système du workflow, pas des paramètres runtime MissiPy. |
| `GH_CONFIG_DIR`, `GH_HOST`, `GH_TOKEN`, `GITHUB_TOKEN` | `LocalProcessComponent._github_environment()`. | Whitelist limitée des variables nécessaires au processus `gh`. | Bonne pratique : liste blanche au lieu de transmettre tout l'environnement. |

Le token GitHub est pris dynamiquement à partir des valeurs `token_env` configurées dans les outils du parcours ProjectV2, artifact scan et récupération des pièces jointes : `run_github_actions_artifact_scan_once_live_0272.py`, `run_github_actions_artifact_fetch_once.py`, `run_github_attachment_reference_fetch_once.py`, `run_github_project_v2_query_only_snapshot_0272.py`, `dispatch_github_project_v2_en_cours_transitions_0275_r8.py`, `run_github_project_system_deployment_readiness_0272.py`, `run_github_actions_ready_run_copilot_v2_projection_0287.py`, `start_clean_github_research_cycle_0287.py`, `run_love_actions_closed_loop_0287.py` et `publish_readable_copilot_advisory_v2_0287.py`. Le runner 0171 limite en plus l'envoi du bearer à `github.com` sur les chemins d'attachement reconnus et le retire sur les redirections inter-origines.

**Exceptions restantes :**

- Les utilitaires d'installation `install_github_projects_bundle.py`, `install_github_projectv2.py` et `resolve_github_research_project_target_0287.py` conservent les noms par défaut `AUTODOC_BUNDLE_INSTALL_TOKEN` ou `AUTODOC_PROJECT_TOKEN`. Ce sont des commandes opérateur distinctes ; leurs noms de secrets doivent être documentés et leurs valeurs ne doivent jamais être déplacées dans les INI.

### 3.2 Variables qui portent encore des paramètres hors runtime principal

| Variable | Source | Paramètre réellement porté | Traitement |
|---|---|---|---|
| `AIDER_BIN` | `tools/roadmap_b_aider_orchestrator.py`. | Exécutable de l'orchestrateur de développement. | Override local de l'outil de développement ; pas une configuration du Scheduler ou d'un composant applicatif. |
| `CODEX_CMD` | `tools/roadmap_b_orchestrator.py`. | Commande Codex de l'orchestrateur de développement. | Override local de l'outil de développement ; pas une configuration du Scheduler ou d'un composant applicatif. |
| `AUTODOC_SQL_CONTEXT_DB` | `tools/run_sql_context_store_controlled_write_smoke.py`. | Chemin de base SQLite du smoke de contrôle d'écriture. | Usage test/smoke uniquement ; `--db-path` est prioritaire et cette base ne remplace jamais PostgreSQL. |

Les anciens lecteurs de `AUTODOC_CONTROLFS_ROOT`, `MISSIPY_E5_SMALL_DIR`,
`AUTODOC_E5_MODEL_DIR`, `AUTODOC_COPILOT_COMMAND` et
`AUTODOC_COPILOT_TIMEOUT` ne sont plus présents dans les sources examinées.
ControlFS est injecté depuis `paths.ini`, les paramètres du modèle E5 viennent
de `paths.ini` et `language_models.ini`, et les runners Copilot utilisent
`paths.copilot_executable` ainsi que le timeout de
`config.ini [github_copilot_cli][runtime]`. Ces réglages ne doivent pas
être réintroduits dans l'environnement.

### 3.3 Autorisations d'opération — pas de bascules d'environnement résiduelles

Les anciens noms d'autorisation ci-dessous ne sont plus lus par les parcours
opérationnels vérifiés : `AUTODOC_QDRANT_COLLECTION_MUTATION_ALLOWED`,
`AUTODOC_QDRANT_POINT_WRITE_ALLOWED`,
`AUTODOC_SQL_PROJECTION_SEED_WRITE_ALLOWED`,
`AUTODOC_REMOTE_MUTATION_ALLOWED`,
`AUTODOC_PROJECT_CONFIGURATION_ALLOWED`,
`AUTODOC_ISSUE_PUBLICATION_ALLOWED` et
`AUTODOC_PROJECT_PROJECTION_ALLOWED`. Les gardes effectives sont désormais
explicites et traçables :

| Opération | Barrières effectives constatées |
|---|---|
| Création de collection Qdrant | `--execute`, `--allow-create`, décision opérateur `approve` et digest de plan attendu. |
| Projection E5 vers Qdrant | `--execute`, `--allow-write`, décision opérateur `approve` et digest de plan attendu. |
| Seed SQL contrôlé | `--execute`, `--allow-write`, décision opérateur `approve` et digest de plan attendu. |
| Configuration ProjectV2 | Le wrapper de l'outil d'installation n'ajoute `--execute`, `--allow-remote-mutation`, `--allow-project-configuration` et le digest qu'après le plan de prévisualisation et la décision opérateur. |
| Publication Copilot Issue / ProjectV2 | Les trois autorisations `config.ini [github_actions_artifact_copilot_cycle][safety]` doivent être actives et chacune est combinée à son option CLI `--allow-*` ; le digest du plan reste exigé. |

Les clés `qdrant.api_key_env` et les différents `token_env` restent des
mécanismes de lecture de secrets, pas des autorisations d'opération. Les noms
de variables peuvent être déclarés dans les INI ; les valeurs secrètes
elles-mêmes restent hors des INI, dans l'environnement ou le mécanisme de
secrets du système.

### 3.4 Variables internes, de développement ou de test

| Variable | Usage | Traitement |
|---|---|---|
| `PGPASSWORD` | Variable standard injectée par readiness dans l'environnement du sous-processus `psql`. | Mécanisme local au processus enfant ; le secret source doit rester défini par le contrat PostgreSQL choisi. |
| `PYTHONPATH` | Injecté par `run_production_prototype_smoke_composition_0269.py` pour lancer les outils du dépôt. | Variable de sous-processus/dev, pas configuration du Scheduler. |
| `AUTODOC_BUNDLE_INSTALL_TOKEN`, `AUTODOC_PROJECT_TOKEN` | Jetons d'installation ou d'administration ; les outils proposent aussi une saisie interactive. | Secrets de commandes opérateur ; documenter les noms par défaut et accepter des overrides explicites. |
| `AUTODOC_VISPY_PROFILE`, `AUTODOC_VISPY_DEBUG_CLICKS` | Profilage et diagnostic de clics dans `visualize_cell_population_vispy.py`. | Variables de diagnostic locales ; ne pas les exporter dans le service Scheduler. |

Les chaînes `AUTODOC_EXCHANGE_GIT_TOKEN` et `AUTODOC_ISSUE_COMMENT_TOKEN` rencontrées dans les fichiers d'audit/règles correspondent à des listes de surfaces à interdire ; elles ne sont pas des lectures runtime de ces variables.

## 4. Transmission d'environnement aux processus enfants

La vérification ciblée des runners GitHub et Scheduler examinés montre plusieurs listes blanches explicites, et non une copie générale systématique de `os.environ` :

- `LocalProcessComponent._github_environment()` applique une liste blanche pour le processus `gh`.
- `tools/start_clean_github_research_cycle_0287.py` construit un environnement limité à PATH, HOME, répertoires/configuration GitHub CLI, locale, TMPDIR et variables d'authentification ; il injecte le secret sélectionné par `token_env` sous `GH_TOKEN`.
- `tools/run_love_actions_closed_loop_0287.py` utilise également une liste blanche pour ses appels GitHub CLI et injecte le secret configuré sous `GH_TOKEN`.
- Les runners `publish_git_exchange_artifact.py`, `publish_git_exchange_server_issue.py` et `publish_git_exchange_server_response.py`, ainsi que `fetch_git_exchange_artifact.py`, possèdent une fonction locale `_github_cli_environment()` limitée aux variables nécessaires à GitHub CLI.
- `run_github_research_love_openrc_scheduler_0287.py` construit un environnement de fabrique à partir des variables de bootstrap autorisées et des seuls noms `token_env` / `api_key_env` présents dans `config.ini`.

Un contournement réel a toutefois été détecté dans `fetch_git_exchange_artifact.py` : la recherche de chemin utilisait la liste blanche, mais les deux lectures de blob passaient directement `os.environ` à `_read_blob`. Les branches historiques et v2 transmettent maintenant le même mapping limité, calculé une seule fois. Un test paramétré vérifie les deux modes et démontre qu'une variable secrète étrangère à la whitelist n'est pas transmise au lecteur de blob.

Cette revalidation concerne les chemins nommés ci-dessus ; elle ne prétend pas certifier chaque appel `subprocess.run()` du dépôt. Les prochains audits devront poursuivre le recensement global des héritages implicites, sans remplacer les whitelists existantes par une nouvelle couche d'environnement.

## 5. Chemins codés en dur ou repliés hors de paths.ini

Le modèle OpenVINO est déjà défini par `paths.ini`, mais plusieurs sources ont encore leur propre chemin par défaut :

| Chemin codé en dur | Sources | Consommation actuelle / remarque |
|---|---|---|
| `/home/eric/model/openvino/multilingual-e5-small` | `src/inference/e5_profile.py`, `src/inference/openvino_embedding_adapter.py`, `src/context/scheduler_managed_embedding_qdrant_projection_usage_0262.py`, plusieurs smokes E5 locaux. | Valeur de repli du modèle qui peut diverger de `paths.ini`. |
| `/srv/autodoc/qdrant/storage`, `/srv/autodoc/qdrant/snapshots` | `src/inference/qdrant_projection_adapter.py`. | Valeurs par défaut du DTO de projection, non réconciliées avec un chemin central. |
| `/srv/autodoc/postgres/data` | `src/context/sql_context_store.py`. | Cible descriptive PostgreSQL ; chemin système non déclaré dans `paths.ini`. |
| `/proc/self/cgroup` | `src/context/local_process_cgroup_launcher.py`. | Valeur par défaut d'un helper ; le runner canonique utilise le point de montage de `paths.ini`. |
| `/sys/fs/cgroup` | Défauts du builder Scheduler et de `LocalProcessComponent`. | Le runner OpenRC actif injecte le chemin de `paths.ini`, mais les valeurs par défaut demeurent. |
| `/run/autodoc-local-runtime.pid` | `src/context/openrc_launcher_minimal_readiness_0268.py`. | Ancienne surface de readiness, non utilisée par le runner canonique. |
| `.var/server_datasets/github_artifacts` | `tools/run_github_attachment_reference_fetch_once.py`. | Repli d'un ancien lecteur INI ; doit venir de `paths.ini` s'il est conservé. |

Les chemins de démonstration `.var/smoke/`, les fichiers temporaires sous `/tmp` et les chemins d'exemples ne sont pas tous à centraliser : les options CLI explicites sont adaptées à un outil ponctuel. En revanche, une source runtime ou un outil opérationnel récurrent ne doit pas posséder un deuxième chemin d'installation concurrent.

## 6. Surfaces de contournement identifiées à la baseline (depuis migrées)

### 6.1 Outils Love/Qdrant — migration vers le chargeur central

À la baseline, trois outils étaient encore rattachés à `.var/config/love_installed_runtime.ini`. Ils ont depuis été basculés sur `load_application_configuration()` et utilisent `manual_runtime_settings` issu des quatre fichiers ConfigObj :

- `tools/control_love_qdrant_named_collection_0287.py`
- `tools/probe_love_live_qdrant_projection_0287.py`
- `tools/seed_love_live_projection_sql_0287.py`

Le chargeur manuel prend désormais les mappings `components`, `paths` et l'entrée sélectionnée du catalogue `language_models.ini`; aucun lecteur ne doit rouvrir un fichier runtime indépendant.

Les références à cet ancien fichier restent interdites ; ne pas le recréer.

### 6.2 Readiness PostgreSQL — contrat du mot de passe corrigé

`PostgreSqlRuntimeSettings` dans `src/context/love_manual_runtime_configuration_0287.py` possède le champ `password`. Il ne déclare pas de champ ni propriété `password_env`. Le chargeur remplit bien `password` depuis `config.ini [love_installed_runtime][postgresql][password]`.

Cette incohérence historique a été corrigée : le readiness utilise `settings.postgresql.password`, retire tout `PGPASSWORD` ambiant et n'injecte que la valeur configurée, lorsqu'elle est non vide. Le mot de passe n'est jamais sérialisé dans les rapports.

### 6.3 Fetch des pièces jointes — lecteur ConfigParser historique migré

`tools/run_github_attachment_reference_fetch_once.py` impose `--config`, lit ce fichier avec `configparser.ConfigParser`, cherche `[server_dataset]` ou `[dataset]`, et utilise directement `GITHUB_TOKEN`. Il ne charge pas `ApplicationConfiguration`, `paths.ini` ni le `token_env` de `config.ini`.

Ce lecteur a été raccordé au chargeur central : il consomme le groupe `github_artifact_server_fetch` dans `ApplicationConfiguration.components`, les chemins de `paths.ini` et le nom du secret via `token_env`.

### 6.4 Templates OpenRC historiques

Les templates suivants ne correspondent pas tous au lanceur canonique :

- `templates/openrc/autodoc-github-research-scheduler` transmet `--config` à `run_github_research_love_openrc_scheduler_0287.py`, alors que son parseur ne reconnaît que `--factory`, `--check` et `--format`. Il référence aussi `.var/config/love_installed_runtime.ini`.
- `templates/openrc/conf.d/autodoc-github-research-scheduler` exporte `AUTODOC_RUNTIME_CONFIG`, `AUTODOC_CELL_LENS_JOURNAL_PATH`, `AUTODOC_QDRANT_POINT_WRITE_ALLOWED` et `AUTODOC_QDRANT_SEARCH_ALLOWED`. Plusieurs de ces valeurs ne sont pas lues par les sources correspondantes ; la variable de chemin runtime est utilisée via un argument CLI non accepté.
- `templates/openrc/autodoc-scheduler-core` et `templates/openrc/conf.d/autodoc-scheduler-core` forment une autre unité Scheduler. Le fichier conf.d expose `AUTODOC_EXCHANGE_GIT_REPOSITORY`, `AUTODOC_EXCHANGE_GIT_BRANCH`, `AUTODOC_EXCHANGE_SCAN_INTERVAL_SECONDS`, `AUTODOC_EXCHANGE_PROJECT_V2_ID` et `AUTODOC_EXCHANGE_PROJECT_V2_STATUS_FIELD_ID`, mais le runner actif lit `config.ini [git_exchange][scan]`, pas ces variables.

Le lanceur maintenu pour le service principal est `contrib/openrc/init.d/autodoc` avec `contrib/openrc/conf.d/autodoc`. Les templates alternatifs doivent être mis à jour ou explicitement marqués historiques afin qu'ils ne donnent pas l'impression qu'un second Scheduler ou l'ancien fichier INI doit être installé.

## 7. Diagnostic synthétique à la baseline — état corrigé décrit en section 10

| Domaine | État |
|---|---|
| Bootstrap du service OpenRC | **Correct dans son principe** : les variables de lancement sont limitées et plusieurs `AUTODOC_*` sont retirées avant Python. |
| Secrets GitHub/Qdrant | **Partiellement cohérent** : les lecteurs centraux utilisent `token_env` / `api_key_env`, mais quelques outils fixent encore leur nom. |
| Paramètres fonctionnels via environnement | **Non conforme** : ControlFS, E5, permissions Qdrant/SQL/ProjectV2 et commandes Copilot utilisent encore des variables. |
| Transmission aux processus enfants | **Hétérogène** : whitelist correcte dans LocalProcess, mais copies/héritages complets dans plusieurs outils. |
| Chemins runtime | **Non conforme partout** : plusieurs defaults E5/Qdrant/PostgreSQL et anciens chemins de configuration subsistent. |
| Outils historiques Love/Qdrant | **Non raccordés** : ancien chemin INI et signature de chargeur incompatibles. |
| Readiness PostgreSQL | **Bloquant** : `password_env` lu alors que le modèle expose `password`. |
| Templates OpenRC | **À nettoyer** : références anciennes, options CLI invalides et variables sans lecteur actif. |

## 8. Corrections effectuées depuis la baseline et contrôles restants

1. Le contrat du mot de passe PostgreSQL a été réaligné sur le champ `password` et les tests readiness associés.
2. Les trois outils Love/Qdrant/seed utilisent le chargeur central et `manual_runtime_settings`.
3. Le fetch de pièces jointes utilise `ApplicationConfiguration.components`, `paths.ini` et `token_env`.
4. ControlFS et les chemins du modèle E5 proviennent de `paths.ini` ; le catalogue E5 est transmis et ses invariants sont rejetés explicitement s'ils divergent.
5. Les permissions one-shot restent des barrières dans les contrats existants ; elles ne sont pas remplacées par une permission implicite.
6. Les producteurs de processus concernés utilisent des listes blanches minimales ; les secrets restent dans l'environnement.
7. Les templates OpenRC alternatifs sont désactivés/retirés de la voie opératoire ; `contrib/openrc` reste le lanceur canonique.
8. Les consommateurs restants du fichier monolithique ont été déplacés vers `config.ini` et testés au niveau du chargeur ; la validation locale Ruff/pytest doit encore être exécutée après le pull.

## 9. Références principales

- [OpenRC canonique](../../contrib/openrc/init.d/autodoc)
- [Configuration OpenRC canonique](../../contrib/openrc/conf.d/autodoc)
- [Chargeur central](../../src/context/application_configuration_0293.py)
- [Configuration manuelle](../../src/context/love_manual_runtime_configuration_0287.py)
- [Readiness PostgreSQL/Qdrant/OpenVINO](../../src/context/love_manual_runtime_readiness_0287.py)
- [LocalProcess et whitelist GitHub CLI](../../src/context/local_process_component_0289.py)
- [Racine ControlFS lue depuis l'environnement](../../src/runtime/controlproxy_scheduler_adapter.py)
- [Profil E5 et variable de répertoire](../../src/inference/e5_profile.py)
- [Fetch des pièces jointes legacy](../../tools/run_github_attachment_reference_fetch_once.py)
- [Runner OpenRC Love secondaire](../../tools/run_github_research_love_openrc_scheduler_0287.py)
- [Template OpenRC Love historique](../../templates/openrc/autodoc-github-research-scheduler)
- [Template OpenRC dupliquant le Scheduler](../../templates/openrc/autodoc-scheduler-core)


## 10. Vérification après corrections — branche postérieure à la baseline

Les constats de sections précédentes sont un relevé de base au commit
`128234910fa49f8f7f0c3c83c35a34d9340b1bc3`. Les corrections suivantes ont
depuis été intégrées à la branche :

| Constat initial | Correction vérifiée dans les sources |
|---|---|
| Readiness lisait `password_env` absent du modèle PostgreSQL. | `inspect_postgresql_readiness()` utilise `settings.postgresql.password`, retire tout `PGPASSWORD` ambiant et n'injecte que le mot de passe déclaré dans `config.ini` lorsqu'il est renseigné. Un mot de passe vide conserve les mécanismes locaux peer/trust/.pgpass. |
| Outils Love/Qdrant utilisaient l'ancien INI privé et l'ancienne signature du chargeur. | Les trois outils chargent les quatre INI via `load_application_configuration()` et utilisent `manual_runtime_settings`. |
| Fetch de pièces jointes utilisait ConfigParser et `GITHUB_TOKEN` direct. | Il charge `ApplicationConfiguration`, le groupe de chemins du dataset et le nom de secret `token_env` depuis `config.ini`. |
| ControlFS était lu par `os.environ`. | `paths.ini [paths].controlfs_root` est injecté au handler par la composition Scheduler B ; l'adaptateur n'accède plus à l'environnement. |
| Les E5 profiles et smokes avaient des replis absolus ou env. | La configuration du modèle est transmise depuis `paths.ini [paths.love_installed_runtime]` aux profiles et aux outils de smoke ; les chemins d'installation utilisateur codés en dur ont été supprimés des sources raccordées. |
| Les templates OpenRC donnaient l'impression qu'un second Scheduler ou l'ancien fichier INI devait être activé. | Les templates alternatifs sont maintenant explicitement retirés/désactivés ; `contrib/openrc/init.d/autodoc` reste le lanceur principal. |
| Plusieurs processus GitHub CLI héritaient de l'environnement complet. | Les producteurs Git Exchange concernés utilisent désormais une whitelist minimale avant d'ajouter `GH_TOKEN`; LocalProcess conserve sa whitelist dédiée. |
| L'installateur ProjectV2 relayait les autorisations via des variables d'environnement. | Le commit `faf640002b70df236a5e8a1b7893adf1e6100cb3` transmet maintenant les barrières par options CLI explicites ; le sous-processus reçoit seulement le token secret et les variables standard nécessaires. |
| Le runner Love transmettait `os.environ` entier à la fabrique. | Il passe désormais le bootstrap CLI et uniquement les valeurs des secrets dont le nom est déclaré par `token_env` ou `api_key_env` dans `config.ini` ; le test dédié vérifie l'absence de fuite de variables sans rapport. |

### Résidu fonctionnel corrigé dans la présente révision

Les trois commandes `run_autodoc_copilot_orientation.py`,
`run_autodoc_copilot_refinement.py` et
`run_autodoc_copilot_server_plan.py` ne lisent plus
`AUTODOC_COPILOT_COMMAND` ni `AUTODOC_COPILOT_TIMEOUT`. Elles chargent le
nom de commande depuis `paths.ini [paths].copilot_executable`, le délai depuis
`config.ini [github_copilot_cli][runtime].timeout_seconds`, et proposent des
options CLI de remplacement explicites pour un run ponctuel.

### Variables conservées volontairement

- Les secrets GitHub (`GITHUB_TOKEN`, `GH_TOKEN` ou un nom configuré par
  `token_env`) et la clé Qdrant dont le nom est configuré par `api_key_env`
  restent dans l'environnement ; seules leurs valeurs sont des secrets.
- Les métadonnées GitHub Actions (`GITHUB_EVENT_PATH`, `GITHUB_RUN_ID`,
  `GITHUB_RUN_ATTEMPT`, `GITHUB_EVENT_NAME`, `GITHUB_SHA`) sont injectées
  par la plateforme.
- `HOME`, `PATH`, `GH_CONFIG_DIR` et l'identité Unix restent des
  paramètres de bootstrap nécessaires au processus et à GitHub CLI.
- `AIDER_BIN` et `CODEX_CMD` demeurent des overrides de l'orchestration de
  développement `roadmap_b_*`, hors du parcours runtime du Scheduler.
- `AUTODOC_SQL_CONTEXT_DB` demeure un override de base SQLite pour les
  smokes/anciennes surfaces, pas la base PostgreSQL d'autorité.
- `AUTODOC_VISPY_PROFILE` et `AUTODOC_VISPY_DEBUG_CLICKS` ne pilotent que
  le diagnostic et le profilage visuel.

Le shim d'environnement de compatibilité qui restait dans
`tests/runtime/test_controlproxy_scheduler_adapter_0287_r16_r43.py` a été
supprimé dans le commit `02ff4620c42d58a4b884a723d8ab1a7628410a93`.
Les tests injectent maintenant directement la racine ControlFS temporaire,
comme le fait la composition réelle du Scheduler B.


## Revalidation ciblée au commit e3ed70b — 19 décembre 2026

La baseline de cet audit est le commit `128234910fa49f8f7f0c3c83c35a34d9340b1bc3`. Les corrections résumées en section 10 ont été revérifiées sur la branche au commit `e3ed70b68beead47af689254162b140f0a63dc4a` pour les fichiers directement concernés ; elles ne constituent pas une nouvelle analyse exhaustive des 716 fichiers.

Vérifications directes :

- `src/context/application_configuration_0293.py` charge quatre fichiers ConfigObj depuis `config/` au point d'entrée Python. OpenRC ne charge pas les INI.
- `src/inference/e5_profile.py` ne consulte plus `os.environ` et impose un `model_dir` explicite. Le profil conserve toutefois des valeurs intrinsèques (dimension 384, pooling mean, normalisation et noms d'entrées/sorties) : ce sont des paramètres encore codés dans le contrat Python, pas une preuve que le catalogue `language_models.ini` les pilote.
- `config/paths.ini` fournit `openvino_model_dir` et `openvino_model_xml` sous `[paths][love_installed_runtime]`. Les outils raccordés doivent transmettre ces valeurs explicitement ; le profil E5 ne doit pas réintroduire un fallback local.
- `src/context/love_manual_runtime_configuration_0287.py` définit le mot de passe PostgreSQL dans le champ `password`, et non `password_env`. Le diagnostic historique de la section 6.2 est corrigé par le raccordement décrit en section 10.
- Le catalogue `language_models.ini` est chargé mais n'est pas passé au chargeur manuel du runtime. C'est un écart de consommation de configuration, pas une variable d'environnement.

**Limite de portée :** les autres constats historiques (outils ponctuels, scripts d'administration, héritage de sous-processus, templates OpenRC) restent à revalider individuellement avant de les déclarer tous clos. Pour chaque variable restante, conserver la distinction entre secret, métadonnée de plateforme, bootstrap Unix, override CLI ponctuel et paramètre fonctionnel. Ne jamais déplacer une valeur secrète dans un INI.


### Raccordement du catalogue de modèle après la baseline

Le chargement central transmet maintenant au chargeur du runtime manuel l'entrée de `language_models.ini` identifiée par `love_installed_runtime.embedding.model_ref`. Le backend, le device, la dimension et les préfixes E5 alimentent les paramètres runtime ; la dimension est également propagée aux paramètres Qdrant et à l'attestation de la factory. Un test de propagation change le device dans une copie temporaire du catalogue et vérifie le changement du paramètre runtime.

Cette correction concerne la consommation de configuration, pas les variables d'environnement. Elle ne clôt pas encore les champs du catalogue `task`, `tokenizer`, `candidate_devices`, `normalized`, `pooling` et `qdrant_distance`, qui doivent être raccordés au profil/pipeline réel ou retirés s'ils sont des constantes contractuelles. Aucune conclusion de validation Ruff/pytest n'est portée par ce commit GitHub : les commandes locales restent à exécuter après le pull.


### Revalidation du catalogue E5

Le runtime manuel rejette maintenant explicitement les valeurs du catalogue qui ne correspondent pas au contrat E5 installé : tâche embedding, tokenizer multilingual-e5-small, normalisation activée, pooling mean et distance Qdrant cosine. La liste `candidate_devices` est contrôlée pour garantir que le device sélectionné en fait partie. Cette validation ne détecte pas la disponibilité matérielle effective du device ; le readiness OpenVINO reste responsable de cette vérification.

Le test ajouté modifie le pooling dans une copie temporaire de `language_models.ini` et vérifie que le chargement échoue avec une erreur explicite. Ces champs sont donc validés comme invariants, et non présentés comme des réglages dynamiques du pipeline.


## 11. Configuration centrale restaurée — 19 décembre 2026

`config/config.ini` est restauré comme fichier canonique des laboratoires et
paramètres des composants/services opérationnels. Le contenu courant de
l'ancien `config/components.ini` a été repris sans revenir à une copie
ancienne du fichier monolithique. Le fichier `components.ini` est supprimé :
il n'existe pas deux fichiers concurrents.

Le chargeur `application_configuration_0293.py` ouvre exactement quatre
fichiers ConfigObj sous `config/` :

| Fichier | Responsabilité | Consommateur |
|---|---|---|
| `config.ini` | Laboratoires et paramètres des composants/services opérationnels (Love, PostgreSQL, Qdrant, GitHub, Git Exchange, Copilot, observabilité). | `ApplicationConfiguration.components`, puis runners et fabriques spécialisés. |
| `scheduler.ini` | Réglages du Scheduler B et politiques retry/fairness/admission/ressources. | `ApplicationConfiguration.scheduler`, validé au bootstrap Python. |
| `language_models.ini` | Catalogue des modèles ; identité E5 choisie par `model_ref`. | `ApplicationConfiguration.language_models`, consommé par le chargeur runtime manuel. |
| `paths.ini` | Racines, chemins d'installation, journaux, cgroups et chemins des outils. | `ApplicationConfiguration.paths`, transmis explicitement aux consommateurs. |

Les consommateurs conservent le mapping Python `ApplicationConfiguration.components`,
mais les chemins de provenance et les diagnostics pointent maintenant vers
`config/config.ini`. Le digest `components_digest` porte sur le fichier
central ; `configuration_digest` agrège les quatre fichiers. Les tests de
configuration doivent copier ces quatre fichiers, y compris `config.ini`.

Les deux exemples dans `doc/examples/` et `pytest.ini` ne sont pas des
fichiers runtime. La configuration privée
`.var/config/love_installed_runtime.ini` reste séparée, à son emplacement
et inchangée. Aucun secret n'a été transféré dans les INI du dépôt.

## 12. Revalidation des consommateurs INI historiques — 19 décembre 2026

Le runner `tools/build_github_project_v2_change_handoffs_0272.py` ne lit plus
son ancien fichier autonome `config/github_project_v2_query_only.example.ini`.
Il appelle `load_application_configuration()` et consomme les mappings
`ApplicationConfiguration.components` et `.paths` :

- `components[github_project_v2_query_only][change_handoff]` fournit
  `max_handoffs`, `include_removed` et `include_baseline` ;
- `paths[github_project_v2_query_only]` fournit `change_set_dir`,
  `handoff_dir` et `handoff_report_path` ;
- `--config-root` permet au test et aux exécutions contrôlées d'injecter une
  racine de configuration complète, composée des quatre fichiers ConfigObj.

Le test `tests/tools/test_build_github_project_v2_change_handoffs_0272.py`
copie ces quatre fichiers dans un répertoire temporaire puis modifie les
chemins avec ConfigObj. La règle statique associée interdit le retour à
`ConfigParser`, à `config.ini` ou à l'ancien fichier d'exemple.
`tests/rules/test_github_project_v2_0272_config_compatibility_0275_r8_r1_rule.py`
lit maintenant `config.ini` et `paths.ini` avec ConfigObj et utilise des
helpers explicites pour les booléens et les listes ; elle n'appelle plus
les méthodes propres à ConfigParser.

Le validateur historique `prod_server_ini_validation_0241.load_ini()`
utilise désormais ConfigObj pour lire uniquement
`doc/examples/autodoc_prod_server_initial_0241.ini`. Le registre 0242
consomme les mappings ConfigObj produits par ce lecteur ; les readiness
0243 et la validation de la surface OpenRC 0244 réutilisent ce registre.
Cette chaîne reste un outil de validation documentaire de l'ancienne
maquette serveur, hors chargement runtime et hors point d'entrée Scheduler B.

`github_artifact_server_fetch_config.py` et
`github_project_push_frame_config.py` ne sont pas des lecteurs de fichiers :
ils reçoivent des mappings déjà chargés par le main Python. De même,
`ConfiguredLaboratoryComponent` reçoit sa section `[laboratories]` ; son
contexte reçoit maintenant le chemin effectif de `config.ini` plutôt
qu'un chemin de repli codé en dur.

Cette passe complète l'audit ciblé des lecteurs historiques trouvés dans les
outils et modules de configuration examinés. Elle ne constitue pas un nouveau
scan exhaustif de chacun des 716 fichiers de la baseline des variables, et
ne transforme pas les exemples documentaires en configuration runtime.

## Révalidation des lecteurs et résidus de tests après migration — 19 décembre 2026

La migration finale du fichier monolithique est maintenant reflétée dans les
sources contrôlées : le répertoire applicatif `config/` ne contient que
`config.ini`, `scheduler.ini`, `language_models.ini` et
`paths.ini`. Le chargeur Python les ouvre au point d'entrée ; OpenRC ne
charge aucun INI. Les exemples de `doc/examples/` et `pytest.ini` restent
hors de ce chargement.

Les seuls lecteurs historiques encore conservés dans le périmètre de cette
vérification sont les validateurs des phases 0241–0244. Leur lecteur
`prod_server_ini_validation_0241.load_ini()` ouvre avec ConfigObj
`doc/examples/autodoc_prod_server_initial_0241.ini`, puis les phases 0242–0244
réutilisent ses mappings/son registre. Ce chemin vérifie un ancien contrat
documentaire et n'est appelé ni par le main Python ni par le Scheduler B.
L'exemple E5 n'est pas ouvert par le runtime.

Les modules de configuration spécialisés
`configured_laboratory_component_0289.py`,
`github_artifact_server_fetch_config.py` et
`github_project_push_frame_config.py` sont des adaptateurs de mappings :
ils ne lisent pas les fichiers. Le parseur Scheduler reçoit son chemin depuis
le chargeur central. Le builder de configuration du scan réutilise
`ApplicationConfiguration` et ne persiste pas le contenu INI qu'il rend.

La migration initiale avait déplacé les références de configuration de
`config/config.ini` vers `config/components.ini`, y compris dans les tests
et diagnostics. La restauration du nom canonique inverse ces références :
les chemins et messages opérationnels désignent maintenant
`config/config.ini`. Le composeur Love borné cite ce chemin dans ses
diagnostics. Les deux templates OpenRC alternatifs restent uniquement comme
fichiers `RETIRED TEMPLATE` : leurs unités refusent le démarrage et leurs
fichiers `conf.d` ne doivent pas être installés. Les commentaires indiquent
maintenant le nombre exact de quatre fichiers et la section Git Exchange
dans `config.ini`.

**Limite de portée :** cette révalidation porte sur l'inventaire des INI de
l'arbre Git, les points d'entrée et modules de configuration, les consommateurs
spécialisés répertoriés dans la matrice, ainsi que les règles et tests de
configuration ciblés. Elle ne constitue pas un nouveau scan de toutes les
variables locales ou de tous les accès indirects dans l'ensemble du dépôt.
Les constats de la baseline des sections précédentes restent historiques
lorsqu'une correction ultérieure est explicitement décrite ici ; ils ne doivent
pas être lus comme l'état actuel sans consulter cette révalidation.

## Nouvelle vérification ciblée après migration finale — 19 décembre 2026

La relecture du publisher Copilot consultatif a révélé un accès oublié à
`application_configuration.config` dans
`tools/publish_readable_copilot_advisory_v2_0287.py`. Ce consommateur utilise
maintenant `application_configuration.components` pour les groupes de
publication ProjectV2 et Copilot. Son message d'erreur cite `config.ini`.
La règle `test_readable_copilot_publication_wiring_0287_r7_r15_r2_r4_rule.py`
empêche la réintroduction de l'ancien attribut.

Cette découverte confirme qu'une migration réussie des points d'entrée et des
consommateurs principaux ne suffit pas à démontrer l'absence de tout accès
résiduel à l'ancien modèle. Le suivi restant doit continuer sur les outils
secondaires, les adaptateurs, les règles/tests et les appels indirects ; cette
passe ciblée ne constitue pas un scan exhaustif de tous les fichiers Python.

## Régression secondaire corrigée — composition Love et scheduler.ini — 19 décembre 2026

La poursuite de l'audit a trouvé trois accès résiduels à
`application_configuration.config` dans
`github_research_love_externally_managed_installed_composition_0287.py`.
Ils empêchaient le composeur secondaire de lire correctement les groupes
`github_research_love_service` et `observability` après suppression de
`config/config.ini`. Les lectures ont été migrées vers
`application_configuration.components`. Le chemin Cell Lens utilise
maintenant `paths.ini`, sans chemin de repli codé dans ce composeur.

Le runner secondaire exigeait déjà le paramètre `scheduler_settings`, mais
la fabrique configurée ne l'acceptait pas. La fabrique accepte maintenant
`SchedulerRuntimeSettings` et transmet les paramètres validés à
`OpenRcSchedulerServiceSettings`. Les deux doublons
`github_research_love_service.service.poll_interval_seconds` et
`max_task_steps` ont été retirés de `config.ini` :
l'intervalle réutilise celui du Scheduler B et la limite est transmise au
cycle Love borné depuis `scheduler.ini`. Cette transmission est câblée,
mais l'exécution du cycle reste bloquée tant que
`factories.execution_components` est vide. Les paramètres propres au
service (`service_ref`, `actor_ref`, `cause_ref`, `startup_yield_limit`)
restent dans `config.ini`.

Cette correction ne raccorde pas encore retry, fairness, plafond d'admissions
ou inventaire de ressources au dispatch générique EventBus. Ces clés restent
chargées et validées, mais leur effet runtime n'est pas démontré. La
composition secondaire conserve aussi le blocage explicite
`factories.execution_components` vide ; aucun provider fictif n'a été ajouté.

Le chemin relatif `cell_lens_journal` est ancré à
`paths.repository_root`. Lorsque cette racine est relative, elle est
résolue depuis le parent du `config_root` déjà chargé ; le composeur ne
déduit plus la racine applicative de l'emplacement de son propre fichier
source. Un test couvre ce cas avec une racine d'application temporaire.

## Audit aval des fabriques Love — consommateurs .config résiduels — 19 décembre 2026

La poursuite du suivi dans les fabriques du runtime Love a trouvé quatre
lecteurs supplémentaires de l'ancien attribut `ApplicationConfiguration.config` :

- `github_research_love_externally_managed_component_binding_0287.py`
  (`factories.durable_ports`) ;
- `github_research_love_externally_managed_durable_port_factory_0287.py`
  (`factories.durable_components`) ;
- `github_research_love_externally_managed_durable_component_composition_0287.py`
  (`factories.execution_components`) ;
- `github_research_love_externally_managed_postgresql_execution_core_0287.py`
  (`factories.transactional_step_runner`).

Ces consommateurs lisent maintenant `ApplicationConfiguration.components`.
Leurs diagnostics désignent `config.ini`, et les fixtures de tests
utilisent la même structure. Les règles statiques interdisent le retour à
l'ancien attribut. Le chemin `execution_components` reste volontairement
vide dans le fichier versionné : le composeur conserve son échec fermé ; aucun
provider ou nom de fabrique hypothétique n'a été ajouté.

Deux diagnostics supplémentaires, dans
`love_externally_managed_installed_backend_foundation_0287.py` et
`love_postgresql_authority_binding_0287.py`, mentionnaient encore
`config/config.ini`. Ils ont été corrigés pour désigner `config.ini`.

La vérification par lecture des sources a couvert les modules Love et Scheduler
sélectionnés (fabriques, fondation SQL/Qdrant, composants spécialistes,
runtime et contrats). Elle ne représente pas un scan exhaustif des 317 modules
de `src/context`, des outils ni de l'ensemble des tests. La recherche doit
continuer sur les autres surfaces du dépôt avant de déclarer l'absence globale
de tout lecteur ou diagnostic historique.

## Publisher Issue Copilot — dernier accès monolithique détecté dans tools — 19 décembre 2026

Le scan ciblé des outils a trouvé un autre accès runtime à
`ApplicationConfiguration.config` dans
`tools/publish_github_copilot_advisory_v2_issue_comment_0287.py`.
Le publisher lit maintenant `ApplicationConfiguration.components` et ses
diagnostics désignent `config.ini`.

Le publisher direct dispose désormais de deux options CLI explicites
(`--allow-remote-mutation`, `--allow-issue-publication`) en plus des
autorisations correspondantes de `config.ini). Le test de publication
copie les quatre INI dans un répertoire temporaire, ouvre les deux barrières
uniquement dans cette copie, vérifie le refus sans les options CLI, puis
exerce la publication simulée avec digest et readback. Il n'utilise plus des
variables d'environnement pour ces autorisations ; les valeurs versionnées
du dépôt restent désactivées par défaut.

## Identité et politiques de scheduler.ini — traçage du 19 décembre 2026

Le champ `scheduler.ref` est maintenant verrouillé sur l'identité réellement
implémentée par le noyau : `CANONICAL_SCHEDULER_REF = scheduler:main`. Le parseur
rejette une autre identité ; le chargeur central vérifie en plus que
`config.ini [love_installed_runtime][scheduler].scheduler_ref` désigne le
même Scheduler. Le noyau réutilise la constante pour l'identité cellulaire et
les provenances. Les tests couvrent un identifiant alternatif et une divergence
entre les deux fichiers.

Le reste de `scheduler.ini` a été tracé jusqu'aux consommateurs :

- `poll_interval_seconds` pilote l'horloge du Scheduler B par
  `build_autonomous_scheduler(context_interval=...)` ; le composeur Love
  secondaire réutilise cette même valeur.
- `max_task_steps` atteint réellement `SchedulerCanonicalCycleBound` puis la
  boucle `SchedulerCanonicalBoundedCycle.run()` du chemin Love ; cette
  composition reste toutefois non exécutable tant que
  `factories.execution_components` est vide. Ce plafond ne limite pas le
  dispatch EventBus générique.
- `max_admissions_per_cycle` n'est pas transmis au planificateur candidat.
  `SchedulerTaskAdmissionPlanner.plan(max_admissions=...)` respecte un plafond
  fourni par son appelant, mais aucun appel runtime ne le dérive de
  `SchedulerRuntimeSettings`.
- `retry_policy` et `fairness_policy` sont créées et validées. La fairness
  intervient dans le planificateur candidat pur si une politique lui est
  injectée ; elle n'est pas raccordée au cycle durable. Le retry reste plus
  incomplet : le candidat porte une politique mais le planificateur ne calcule
  pas son `retry_not_before` ; le cycle actif ne consomme pas la politique
  centrale. Le graphe durable inclut `RETRY_WAIT` dans ses états promouvables et
  `promote_ready()` le rend `READY` dès que ses dépendances sont satisfaites.
  `SchedulerTask` ne stocke aucune échéance de reprise. Une reprise peut donc
  survenir avant le backoff attendu si ce chemin est activé ; c'est un blocage
  fonctionnel à lever avant de configurer `execution_components`.
- `resources.mode` et `require_inventory` sont des invariants de validation.
  `SchedulerResourceEngine` vérifie la capacité d'un profil dans un inventaire
  fourni au planificateur pur, mais aucun composant producteur d'inventaire ni
  application transactionnelle des réservations n'est raccordé au runtime.

Le planificateur d'admission ne doit pas être ajouté directement au dispatch
EventBus. La prochaine intégration doit passer par les données durables SQL et
les composants propriétaires de l'inventaire, faire appliquer en transaction
les décisions/réservations au cycle de tâches existant, puis seulement appeler
le step runner. Aucun second Scheduler, bus, queue ou gestionnaire parallèle
n'est requis. Cette analyse reste ciblée sur les consommateurs Scheduler ;
elle ne constitue pas un scan exhaustif de tous les fichiers Python.

## Correction du résolveur de chemins du fetch de pièces jointes — 19 décembre 2026

`tools/run_github_attachment_reference_fetch_once.py` résolvait le dataset
relatif depuis `ApplicationConfiguration.config_root.parent` au lieu du
paramètre central `paths.repository_root`. Il utilise maintenant
`ApplicationConfiguration.paths[repository_root]`, avec la même convention
d'ancrage au dépôt que les autres runners, puis résout les chemins du
dataset depuis cette racine. Son aide CLI indiquait également cinq INI ;
elle décrit maintenant les quatre fichiers runtime.

Le test 0171 configure un `repository_root` absolu distinct du dossier
temporaire `config/`, conserve un `dataset_root` relatif et vérifie que
les pièces jointes et les fichiers de queue sont écrits sous la racine
configurée. Il couvre ainsi le consommateur réel et non le seul parseur.

La passe sur `paths.ini` a aussi identifié trois clés racines sans
consommateur : `config_root`, `state_root` et `logs_root`. Elles ont été
retirées. Le bootstrap de configuration choisit son dossier avant de lire
`paths.ini` ; le journal réel reste désigné par `log_file`, et les états
par leurs chemins concrets. `copilot_executable` est bien consommé par les
trois runners d'orientation Copilot et a été ajouté à la matrice. Les
chemins `cell_lens_demo_root` et `cell_lens_demo_journal` sont utilisés
par les outils locaux de démonstration, même s'ils ne sont pas utilisés
par le runner OpenRC canonique.

## Nettoyage des clés `config.ini` et application des barrières read-only — 19 décembre 2026

La comparaison des mappings déclarés aux modèles de configuration a révélé
des clés résiduelles et des barrières de sécurité qui étaient sérialisées comme
constantes sans validation de la valeur INI. Les corrections suivantes ont
été appliquées :

- `[github_artifact_server_fetch] project.owner`, `project.number` et
  `artifact_source.trigger_source` ont été retirés : le loader ne consomme
  que `project.url` et les identifiants de dépôt/workflow/nom d'artefact.
- `project.kind` a été retiré de `github_project_push_frame` et
  `github_project_v2_query_only` : aucun des modèles correspondants ne le
  représentait.
- Le loader du fetch exige maintenant `read_only_fetch=true` et les quatre
  autorisations `allow_workflow_dispatch`, `allow_remote_mutation`,
  `allow_sql_write`, `allow_qdrant_write` à `false`. Toute valeur manquante
  ou divergente bloque la configuration. Le JSON expose aussi explicitement
  `allow_workflow_dispatch=false`.
- Le loader Project Push Frame exige `read_only_scan=true` et les quatre
  autorisations de mutation/écriture à `false`. Le parsing des booléens
  est strict : une valeur inconnue n'est pas assimilée à `false`, mais rejetée.
  Il conserve et sérialise maintenant `pipeline.copilot_opinion_policy`, qui
  doit valoir exactement `advisory_only` ; une autre valeur est rejetée.
- Le loader Query-only réutilise le loader Project Push Frame : les gardes
  communes et la politique consultative sont donc également validées sur ce
  parcours, tandis que ses propres clés `query_only`, `graphql_mutation_allowed`,
  `allow_remote_mutation`, `allow_sql_write` et `allow_qdrant_write` restent
  transmises à son contrat dédié.

Les tests unitaires couvrent les divergences de chacune des cinq barrières
read-only dans chaque loader, ainsi que le rejet d'une politique Copilot
non consultative et la sérialisation des valeurs effectives. La règle
statique Project Push Frame protège la présence des validations.

## Suppression des doublons E5 dans `config.ini` — 19 décembre 2026

Le chargeur central sélectionne obligatoirement l'entrée E5 de
`language_models.ini` par `config.ini [love_installed_runtime][embedding].model_ref`
et la transmet à `load_manual_installed_runtime_settings()`. Dans ce chemin,
`device`, `dimension`, `query_prefix` et `passage_prefix` proviennent tous du
catalogue ; le groupe `[openvino]` de `config.ini` et
`embedding.dimension` ne sont pas lus. Ils ont été retirés afin de ne pas
exposer deux sources de vérité. `config.ini` garde l'identité du backend,
le `model_ref` et la révision déclarative ; `language_models.ini` porte les
caractéristiques du modèle. Le test du chargeur central vérifie l'absence
des paramètres doublonnés et la propagation de l'entrée catalogue.

Les valeurs de repli du chargeur manuel restent disponibles pour ses appels
directs isolés/tests, mais elles ne sont pas une deuxième configuration
runtime : le bootstrap applicatif passe toujours l'entrée sélectionnée.

## Fixture de test de scan live encore sur l'ancien attribut — 19 décembre 2026

`tests/tools/test_run_github_actions_artifact_scan_once_live_0272.py`
injectait encore un `SimpleNamespace.config` alors que le runner lit
`ApplicationConfiguration.components`. La fixture a été alignée sur
`components`. Les accès de production du runner étaient déjà migrés ;
ce défaut concernait le contrat du test et pouvait masquer une régression
sur la surface de configuration.

## Application réelle des limites du fetch d'artefacts et des références — 19 décembre 2026

La comparaison des objets `GitHubArtifactServerFetchConfig` avec leurs
consommateurs a montré que `max_attachment_bytes` était chargé mais non
appliqué, et que `skip_already_processed` n'influençait pas le runner 0168.
Le filtrage de `allowed_attachment_kinds` était jusque-là limité à la mise
en file par le sync 0167, alors que le fetch de références 0171 téléchargeait
et mettait en file tous les types.

Corrections :

- Le loader valide une limite strictement positive, une liste de types
  connue et une valeur booléenne valide pour `skip_already_processed`.
- Le fetcher 0168 vérifie les tailles `ZipInfo.file_size` des membres
  `attachments/` avant extraction ; un dépassement bloque l'extraction.
- Le sync 0167 pré-vérifie tous les fichiers d'attachement avant toute copie
  et refuse le lot si l'un dépasse le plafond. `allowed_kinds` continue de
  filtrer uniquement la file de conversion ; les octets bruts restent
  conservés pour les autres types conformément au contrat de synchronisation.
- Le fetch 0171 utilise maintenant le même loader ConfigObj, vérifie les
  barrières read-only communes et l'allowlist `safety.allowed_repositories`
  contre le dépôt du manifeste avant toute écriture. Il filtre les types avant
  le téléchargement ; les fixtures sont lues uniquement sous
  `--attachment-fixture-root`, et les téléchargements réseau sont limités à
  HTTPS sur les hôtes GitHub autorisés.
  Aucun accès direct au chemin d'une URL `file://` de manifeste n'est
  réalisé : sans fixture, le schéma est refusé (ou le réseau reste désactivé) ;
  avec `--attachment-fixture-root`, seul le basename est résolu sous ce
  répertoire explicite. Les pièces trop volumineuses ou de type non autorisé
  ne sont pas écrites et ne sont pas ajoutées à la file de conversion.
- Le runner 0168 lit `skip_already_processed` : `true` saute un artefact
  déjà synchronisé, `false` autorise une nouvelle synchronisation ;
  `--force` conserve sa priorité explicite. La clé d'état reste unique.

Les tests 0167, 0168 et 0171 couvrent les limites avant écriture, le filtrage
des types, l'allowlist des dépôts, les compteurs skipped/too-large/failed et
les deux valeurs de la politique de saut. Les fixtures de tests
0167/0168 ont aussi cessé de copier `config/config.ini`, cinquième fichier
runtime supprimé ; elles ne copient plus que les quatre ConfigObj officiels.

## Sécurisation du transport des pièces jointes GitHub — 19 décembre 2026

L'audit du runner 0171 a révélé que le bearer défini par `token_env` était
ajouté à toute URL HTTP(S) du manifeste. Le suivi automatique des redirections
pouvait ainsi transmettre le même en-tête à un hôte tiers. Ce comportement
n'est pas acceptable pour des manifests dont les URL sont des données externes,
même lorsque le dépôt source figure dans l'allowlist.

Le runner applique maintenant une politique de transport dédiée :

- seules les URL HTTPS sur les hôtes d'attachement GitHub connus sont admises ;
  les URL HTTP, les identifiants intégrés, les ports non standards et les hôtes
  non autorisés sont rejetés ;
- le bearer n'est ajouté qu'à une URL canonique `github.com` correspondant
  à un chemin d'attachement GitHub reconnu ; les URL CDN et S3 n'en reçoivent
  jamais ;
- les URL `file://` d'un manifeste sont refusées, et l'accès local est réservé
  au répertoire explicite `--attachment-fixture-root` ;
- chaque destination de redirection est validée avant d'être suivie ;
- les credentials ne sont conservés que si la redirection reste sur la
  même origine `github.com` et sur un chemin d'attachement reconnu ;
  les en-têtes `Authorization`, `Proxy-Authorization` et `Cookie` sont
  retirés dans tous les autres cas, y compris les redirections cross-origin
  et les redirections same-origin vers une page GitHub ordinaire ;
- une redirection vers un hôte extérieur à la liste autorisée échoue fermée.

Les tests 0171 vérifient l'absence de bearer sur les URL CDN et les chemins
GitHub non dédiés aux pièces jointes, le retrait du bearer sur une redirection
vers le stockage S3, ainsi que le rejet des URL initiales et redirections
non autorisées. Cette validation porte sur la politique de requête et de
redirection ; elle ne remplace pas un test de téléchargement d'une pièce
privée réelle sur GitHub.

## Garde preview-only du closed loop Love — 19 décembre 2026

Le groupe `[love_actions_closed_loop][safety]` n'était pas lu par
`_resolve_local_settings()` ; le flux construisait néanmoins la commande de
publication avec `remote_mutation_allowed`, `issue_publication_allowed` et
`project_projection_allowed` tous à `false`. Le loader opérationnel valide
maintenant explicitement les trois clés `allow_remote_mutation`,
`allow_issue_publication` et `allow_project_projection` : elles doivent être
présentes, booléennes et `false`. Une valeur vraie ou mal formée bloque le
parcours avant d'acquérir les providers. Le preview ne devient pas un mode
d'exécution distante configurable ; les mutations restent désactivées dans
le code. Des tests unitaires et une règle statique protègent cette frontière.

## Champs backend Love transmis mais non appliqués par le cœur — 19 décembre 2026

`github_research_love_service.backends.qdrant_point_write_allowed`,
`qdrant_search_allowed` et `service_policy_decision_id` sont lus par
`load_installed_runtime_factory_settings()` ; les autorisations sont
maintenant parsées en booléens stricts et l'identifiant doit commencer par
`policy:`. Les trois valeurs sont placées dans `InstalledRuntimeFactorySettings`. Cet objet est transmis aux fabriques
de composition (`components`, ports durables et composants durables) ;
les champs sont donc disponibles pour un provider configuré.

En revanche, le provider manuel livré ne lit que l'identité des backends,
les références SQL/Qdrant/OpenVINO et le profil E5. Aucun appel Qdrant
du provider manuel par défaut ni du chemin versionné audité ne consulte ces
champs comme garde d'opération ; un provider personnalisé les reçoit via
l'objet settings mais son comportement n'est pas présent ni prouvé ici ;
`to_mapping()` et l'attestation runtime ne les exposent pas non plus.
Le test de bootstrap vérifie leur parsing, pas leur effet sur les writes
ou searches. La matrice les classe désormais comme transmis aux fabriques
mais non appliqués/probants dans le chemin versionné. Ne pas les présenter
comme des barrières de permission effectives avant qu'un consommateur
opérationnel et des tests de refus/réussite ne soient raccordés.

## Règle statique Love alignée sur les quatre INI — 19 décembre 2026

La règle `test_love_actions_closed_loop_resolution_0287_r7_r15_r2_r1_rule.py`
référençait encore `config/love_actions_closed_loop.example.ini`, les chemins
privés `.var/config/*.ini` et l'ancien override `AUTODOC_LOVE_RUNTIME_FACTORY`.
Elle vérifie maintenant `config/config.ini` et la référence déclarée
dans `[love_actions_closed_loop][runtime][factory]`. Le contrat conserve
l'option CLI explicite `--runtime-factory` comme override ponctuel, sans
réintroduire une variable d'environnement runtime.


## Revalidation ciblée des runners E5/Qdrant 0261–0262 — 19 décembre 2026

La poursuite du traçage a trouvé deux runners ponctuels qui n'utilisaient pas
encore le bootstrap ConfigObj, bien que leurs paramètres recoupent les quatre
fichiers centraux :

- `run_scheduler_managed_sql_ref_openvino_embedding_0261.py` fixait le
  périphérique à CPU par défaut et laissait `model_dir` dépendre uniquement
  de la CLI. Il appelle maintenant `load_application_configuration()` ;
  le modèle est pris dans `paths.ini`, le périphérique dans l'entrée E5
  sélectionnée de `language_models.ini`, et les options CLI explicites
  restent prioritaires.
- `run_scheduler_managed_embedding_qdrant_projection_0262.py` fixait
  l'URL, le timeout, le port gRPC, le nom de variable de clé API, la collection
  et la dimension dans argparse. Ces valeurs par défaut viennent maintenant
  de `manual_runtime_settings.qdrant`; les options CLI explicites restent
  prioritaires. Le secret n'est lu que par le nom `api_key_env` fourni par
  la configuration.

Le runner 0262 passe par l'adaptateur générique mono-vecteur
`QdrantProjectionTarget`, alors que la configuration du runtime déclare
`named_vectors_enabled` et les vecteurs dense/sparse. Il refuse donc
maintenant d'utiliser par défaut la collection physique ou son alias configuré
en mode live. Une collection mono-vecteur distincte doit être explicitement
choisie ; ce garde-fou évite de confondre ce smoke legacy avec la projection
hybride active. Le chemin de smoke SQLite local reste explicite et ne remplace
pas PostgreSQL comme autorité SQL.

Cette revalidation est ciblée sur ces deux consommateurs et leurs tests. Elle
ne constitue toujours pas une nouvelle preuve exhaustive de vivacité de toutes
les variables locales et de tous les sous-processus parmi les 716 fichiers
Python du dépôt. Les exceptions documentées (secrets, métadonnées GitHub,
bootstrap Unix, outils de développement et options CLI ponctuelles) restent
à distinguer des paramètres runtime fonctionnels.


## Suivi complémentaire des consommateurs Qdrant et E5 — 19 décembre 2026

Le traçage par chaîne opérateur a identifié des valeurs locales répétées dans
les outils 0261–0263, 0283 et 0140–0161. Les runners suivants sont maintenant
raccordés aux paramètres validés par `load_application_configuration()` :

- E5 0261 : modèle via `paths.ini`, périphérique via l'entrée E5 sélectionnée
  de `language_models.ini`.
- Qdrant 0262 et 0263 : endpoint, timeout, port gRPC, nom de variable API key,
  alias de collection et dimension depuis `manual_runtime_settings.qdrant`.
- Binding et smoke fermé 0283 : endpoint, timeout, port gRPC, nom de variable
  API key, dimension et distance Qdrant ; le smoke fermé prend aussi le modèle
  et le périphérique E5. La cible par défaut reste `autodoc_context_embeddings`,
  autorisée par le contrat mono-vecteur 0283 ; le runtime alias named-vectors
  n'est pas injecté comme collection et reste refusé s'il est demandé en live.
- Smokes vectoriels 0140, 0141, 0143 et runner d'artefacts 0147 : endpoint et
  dimension Qdrant depuis le runtime ; modèle E5 depuis le runtime existant.
- Recall historique 0161 : endpoint, timeout et nom de variable API key depuis
  le runtime.

Les collections propres aux smokes restent séparées de l'alias de la
collection courante. Les runners legacy 0262, 0263 et 0283 utilisent des
contrats de vecteurs non nommés ; les chemins live concernés refusent désormais
les collections physique/alias du profil central lorsque
`named_vectors_enabled` est vrai. Il s'agit d'une barrière volontaire, pas
d'une prise en charge du schéma hybride dense/sparse. Le chemin hybride
canonique reste à traiter via son propre consommateur de vecteurs nommés.

Le secret n'est jamais transféré dans les INI : le runtime fournit seulement le
nom `api_key_env`, puis le runner lit la valeur depuis l'environnement au
moment de l'appel Qdrant. Le 0161 applique aussi le timeout issu de la
configuration. Les valeurs d'URL/dimension dans les rapports sont descriptives ;
les valeurs de secret elles-mêmes ne sont jamais sérialisées.

Cette tranche élargit l'audit par parcours des chaînes d'utilisation et
consommateurs identifiés. Elle ne constitue toujours pas une preuve
d'exécution exhaustive ni une inspection ligne par ligne des 716 fichiers
Python du dépôt. Les autres familles de paramètres, en particulier le
comportement effectif des budgets Scheduler, les chemins PostgreSQL et les
options des composants secondaires, restent soumises à des vérifications
source→appelant→constructeur→consommateur→test avant de conclure.


## Vérification de l'entrée PostgreSQL et du câblage Scheduler B — 19 décembre 2026

Le script `tools/install_postgresql_schema_0287.py` était un consommateur désynchronisé :
il passait `args.config` à `load_manual_installed_runtime_settings()`, alors
que cette fonction attend désormais les mappings centraux `components` et
`paths`. Il charge maintenant `ApplicationConfiguration` (option
`--config-root`) et transmet `manual_runtime_settings` à
`install_love_postgresql_schema()`. Un test injecte chargeur et installateur
pour prouver la transmission, sans accès PostgreSQL. Le démarrage du Scheduler
utilise déjà le même `ApplicationConfiguration` et injecte le contrat
`PostgreSqlRuntimeSettings` dans le binding psycopg. Les reçus publics
n'exposent pas le mot de passe.

La sonde SQL historique 0245 utilise encore explicitement deux fichiers
d'exemple `.ini` (configuration serveur et OpenVINO) : elle est distincte du
bootstrap installé actuel. Le script shell `introspect_postgresql_readonly.sh`
est une sonde d'hôte et de catalogue SQL en lecture seule, pas un consommateur
des INI applicatifs. OpenRC continue de contrôler uniquement l'état du service,
le compte et les prérequis de lancement ; il ne lit pas les INI.

Le traçage du Scheduler B distingue maintenant clairement les paramètres
chargés des effets réellement câblés. Le seul champ de `SchedulerRuntimeSettings`
dont la transmission au constructeur est établie est
`poll_interval_seconds`, passé à `Scheduler.context_interval`. Les valeurs
`max_task_steps`, `max_admissions_per_cycle`, `retry_policy`,
`fairness_policy`, `resource_mode` et
`require_resource_inventory` sont lues/validées, mais elles ne sont pas
transmises par `build_autonomous_scheduler()` au constructeur actuel du
Scheduler. Leur effet opérationnel doit être vérifié au niveau du véritable
chemin d'admission avant de les compter comme variables runtime effectives.


## Correction de chemin des consommateurs

Les diagnostics statiques, valeurs par défaut et fixtures de configuration
opérationnelle doivent désigner `config/config.ini`, et non un fichier
`config/components.ini`. Les consommateurs de configuration reçoivent
`ApplicationConfiguration.components` ; ceux qui construisent les settings
Love/factory et les composants de laboratoire portent également le chemin
`config/config.ini` comme provenance. Les trois fichiers complémentaires
`scheduler.ini`, `language_models.ini` et `paths.ini` restent chargés par
le même bootstrap. L'audit d'utilisation des paramètres reste ouvert jusqu'à
ce que chaque valeur soit reliée à une utilisation effective, et pas seulement
à un parse ou à une validation.
