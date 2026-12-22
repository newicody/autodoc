# Audit d'utilisation des variables dans les sources

**Référence de baseline historique :** `128234910fa49f8f7f0c3c83c35a34d9340b1bc3`, branche `docs/unification-027x`. Les sections 10 à 13 documentent les corrections et revalidations postérieures, dont la migration finale vers les cinq INI ConfigObj.  
**Périmètre statique initial :** 716 fichiers Python sous `src/` et `tools/` au commit de baseline `128234910fa49f8f7f0c3c83c35a34d9340b1bc3`. **Inventaire Git au commit `a056eda79302c6e765272825827fa35b14794f64` :** 717 fichiers Python sous ces deux répertoires. Les sections de revalidation postérieures documentent des contrôles ciblés des lecteurs concernés ; elles ne prétendent pas constituer une nouvelle relecture manuelle exhaustive des 717 fichiers. Les lanceurs OpenRC suivis dans `contrib/openrc/` et les modèles sous `templates/openrc/` font partie du périmètre historique.

Cet audit porte sur les variables de configuration, variables d'environnement, chemins et interrupteurs opératoires. Il ne prétend pas faire une analyse de vivacité de toutes les variables locales Python. Les chemins de test, prototypes historiques et outils de développement sont distingués du parcours runtime canonique.

## 1. Conclusion

À la baseline historique, l'usage des variables n'était pas conforme à la règle « les INI portent la configuration ; l'environnement ne transporte que les secrets et le bootstrap nécessaire ». Les corrections et leur statut revalidé sont décrits à partir de la section 10.

Le service canonique OpenRC est plutôt bien isolé : le script prépare le compte, le cgroup et le lancement, puis retire plusieurs variables `AUTODOC_*` avant d'exécuter Python. Le code Python lit alors les cinq INI. En revanche, des chemins, choix de modèle, autorisations et paramètres d'outils restent lus directement depuis l'environnement dans des sources secondaires.

Les principaux écarts constatés sont :

1. `AUTODOC_CONTROLFS_ROOT` est une configuration de chemin runtime lue directement par un adaptateur Python.
2. Les emplacements E5 ont plusieurs valeurs de repli codées en dur et une variable d'environnement legacy, alors que le chemin du modèle est déjà déclaré dans `paths.ini`.
3. Des commandes ponctuelles utilisent des variables d'environnement comme interrupteurs de mutation, en parallèle de permissions déclarées dans `components.ini`.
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
| `AUTODOC_STATE_DIR` | Aucun équivalent générique : `state_root` a été retiré de `paths.ini`. | Chemin bootstrap shell uniquement ; OpenRC crée `cell-lens/` et `logs/` avant le démarrage. Python utilise les chemins concrets `cell_lens_journal`, `cell_lens_transport_journal` et `log_file`. |

Ces recouvrements sont acceptables uniquement parce qu'OpenRC ne doit pas lire les INI et doit préparer le cgroup ainsi que les répertoires d'état avant le lancement de Python. `AUTODOC_STATE_DIR` reste un chemin de bootstrap shell : il n'existe volontairement plus de clé générique `state_root` dans `paths.ini`, où les chemins Python sont déclarés individuellement (`log_file`, `cell_lens_journal`, `cell_lens_transport_journal`). Les autres correspondances de la table forment le contrat de bootstrap strict, non une seconde configuration fonctionnelle.

**Point résiduel :** `GH_CONFIG_DIR` est transmis par OpenRC et conservé dans la whitelist de `LocalProcessComponent`. Il n'existe pas dans `paths.ini`. Il faut soit s'appuyer sur le chemin standard `$HOME/.config/gh`, soit déclarer ce chemin dans `paths.ini` et le transmettre explicitement au processus enfant. Ne pas ajouter un nouveau système de configuration.

Références : [init.d/autodoc](../../contrib/openrc/init.d/autodoc), [conf.d/autodoc](../../contrib/openrc/conf.d/autodoc), [whitelist LocalProcess](../../src/context/local_process_component_0289.py).

## 3. Variables d'environnement lues dans les sources Python

### 3.1 Secrets externes ou métadonnées fournies par GitHub

| Variable / mécanisme | Sources | Usage | État |
|---|---|---|---|
| `GITHUB_TOKEN` / `GH_TOKEN` | Outils GitHub, `LocalProcessComponent`, GitHub CLI. | Secret d'authentification ; les lecteurs du parcours central peuvent choisir le nom par `token_env` dans `components.ini`. | À conserver comme secret, mais le nom doit venir de la configuration centrale lorsque celle-ci existe. |
| `qdrant.api_key_env` | `love_manual_runtime_configuration_0287.py`, readiness Qdrant et fabriques. | Le nom est lu depuis `love_installed_runtime.ini`, la valeur du secret depuis l'environnement. | Correct comme frontière de secret ; la clé est actuellement vide dans le fichier versionné. |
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
`components.ini [github_copilot_cli][runtime]`. Ces réglages ne doivent pas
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
| Publication Copilot Issue / ProjectV2 | Les trois autorisations `components.ini [github_actions_artifact_copilot_cycle][safety]` doivent être actives et chacune est combinée à son option CLI `--allow-*` ; le digest du plan reste exigé. |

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
- `run_github_research_love_openrc_scheduler_0287.py` construit un environnement de fabrique à partir des variables de bootstrap autorisées et des seuls noms `token_env` / `api_key_env` présents dans `components.ini`.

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

À la baseline, trois outils étaient encore rattachés à `.var/config/love_installed_runtime.ini`. Ils ont depuis été basculés sur `load_application_configuration()` et utilisent `manual_runtime_settings` issu des cinq fichiers ConfigObj :

- `tools/control_love_qdrant_named_collection_0287.py`
- `tools/probe_love_live_qdrant_projection_0287.py`
- `tools/seed_love_live_projection_sql_0287.py`

Le chargeur manuel prend désormais les mappings `components`, `paths` et l'entrée sélectionnée du catalogue `language_models.ini`; aucun lecteur ne doit rouvrir un fichier runtime indépendant.

Les références à cet ancien fichier restent interdites ; ne pas le recréer.

### 6.2 Readiness PostgreSQL — contrat du mot de passe corrigé

`PostgreSqlRuntimeSettings` dans `src/context/love_manual_runtime_configuration_0287.py` possède le champ `password`. Il ne déclare pas de champ ni propriété `password_env`. Le chargeur remplit bien `password` depuis `love_installed_runtime.ini [love_installed_runtime][postgresql][password]`.

Cette incohérence historique a été corrigée : le readiness utilise `settings.postgresql.password`, retire tout `PGPASSWORD` ambiant et n'injecte que la valeur configurée, lorsqu'elle est non vide. Le mot de passe n'est jamais sérialisé dans les rapports.

### 6.3 Fetch des pièces jointes — lecteur ConfigParser historique migré

`tools/run_github_attachment_reference_fetch_once.py` impose `--config`, lit ce fichier avec `configparser.ConfigParser`, cherche `[server_dataset]` ou `[dataset]`, et utilise directement `GITHUB_TOKEN`. Il ne charge pas `ApplicationConfiguration`, `paths.ini` ni le `token_env` de `components.ini`.

Ce lecteur a été raccordé au chargeur central : il consomme le groupe `github_artifact_server_fetch` dans `ApplicationConfiguration.components`, les chemins de `paths.ini` et le nom du secret via `token_env`.

### 6.4 Templates OpenRC historiques

Les templates suivants ne correspondent pas tous au lanceur canonique :

- `templates/openrc/autodoc-github-research-scheduler` transmet `--config` à `run_github_research_love_openrc_scheduler_0287.py`, alors que son parseur ne reconnaît que `--factory`, `--check` et `--format`. Il référence aussi `.var/config/love_installed_runtime.ini`.
- `templates/openrc/conf.d/autodoc-github-research-scheduler` exporte `AUTODOC_RUNTIME_CONFIG`, `AUTODOC_CELL_LENS_JOURNAL_PATH`, `AUTODOC_QDRANT_POINT_WRITE_ALLOWED` et `AUTODOC_QDRANT_SEARCH_ALLOWED`. Plusieurs de ces valeurs ne sont pas lues par les sources correspondantes ; la variable de chemin runtime est utilisée via un argument CLI non accepté.
- `templates/openrc/autodoc-scheduler-core` et `templates/openrc/conf.d/autodoc-scheduler-core` forment une autre unité Scheduler. Le fichier conf.d expose `AUTODOC_EXCHANGE_GIT_REPOSITORY`, `AUTODOC_EXCHANGE_GIT_BRANCH`, `AUTODOC_EXCHANGE_SCAN_INTERVAL_SECONDS`, `AUTODOC_EXCHANGE_PROJECT_V2_ID` et `AUTODOC_EXCHANGE_PROJECT_V2_STATUS_FIELD_ID`, mais le runner actif lit `components.ini [git_exchange][scan]`, pas ces variables.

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
8. Les consommateurs restants du fichier monolithique ont été déplacés vers `components.ini` et testés au niveau du chargeur ; la validation locale Ruff/pytest doit encore être exécutée après le pull.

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
| Readiness lisait `password_env` absent du modèle PostgreSQL. | `inspect_postgresql_readiness()` utilise `settings.postgresql.password`, retire tout `PGPASSWORD` ambiant et n'injecte que le mot de passe déclaré dans `love_installed_runtime.ini` lorsqu'il est renseigné. Un mot de passe vide conserve les mécanismes locaux peer/trust/.pgpass. |
| Outils Love/Qdrant utilisaient l'ancien INI privé et l'ancienne signature du chargeur. | Les trois outils chargent les cinq INI via `load_application_configuration()` et utilisent `manual_runtime_settings`. |
| Fetch de pièces jointes utilisait ConfigParser et `GITHUB_TOKEN` direct. | Il charge `ApplicationConfiguration`, le groupe de chemins du dataset et le nom de secret `token_env` depuis `components.ini`. |
| ControlFS était lu par `os.environ`. | `paths.ini [paths].controlfs_root` est injecté au handler par la composition Scheduler B ; l'adaptateur n'accède plus à l'environnement. |
| Les E5 profiles et smokes avaient des replis absolus ou env. | La configuration du modèle est transmise depuis `paths.ini [paths.love_installed_runtime]` aux profiles et aux outils de smoke ; les chemins d'installation utilisateur codés en dur ont été supprimés des sources raccordées. |
| Les templates OpenRC donnaient l'impression qu'un second Scheduler ou l'ancien fichier INI devait être activé. | Les templates alternatifs sont maintenant explicitement retirés/désactivés ; `contrib/openrc/init.d/autodoc` reste le lanceur principal. |
| Plusieurs processus GitHub CLI héritaient de l'environnement complet. | Les producteurs Git Exchange concernés utilisent désormais une whitelist minimale avant d'ajouter `GH_TOKEN`; LocalProcess conserve sa whitelist dédiée. |
| L'installateur ProjectV2 relayait les autorisations via des variables d'environnement. | Le commit `faf640002b70df236a5e8a1b7893adf1e6100cb3` transmet maintenant les barrières par options CLI explicites ; le sous-processus reçoit seulement le token secret et les variables standard nécessaires. |
| Le runner Love transmettait `os.environ` entier à la fabrique. | Il passe désormais le bootstrap CLI et uniquement les valeurs des secrets dont le nom est déclaré par `token_env` ou `api_key_env` dans `components.ini` ; le test dédié vérifie l'absence de fuite de variables sans rapport. |

### Résidu fonctionnel corrigé dans la présente révision

Les trois commandes `run_autodoc_copilot_orientation.py`,
`run_autodoc_copilot_refinement.py` et
`run_autodoc_copilot_server_plan.py` ne lisent plus
`AUTODOC_COPILOT_COMMAND` ni `AUTODOC_COPILOT_TIMEOUT`. Elles chargent le
nom de commande depuis `paths.ini [paths].copilot_executable`, le délai depuis
`components.ini [github_copilot_cli][runtime].timeout_seconds`, et proposent des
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

- `src/context/application_configuration_0293.py` charge cinq fichiers ConfigObj depuis `config/` au point d'entrée Python. OpenRC ne charge pas les INI.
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


## 11. Migration à quatre fichiers — état historique supersédé

Cette section décrit l'état intermédiaire publié avant la correction du
19 décembre 2026 : le runtime Love installé était alors considéré, à tort,
comme absorbé dans le fichier de composants ou conservé sous
`.var/config/`. Cette organisation n'est plus la cible ni celle du chargeur
courant. Les lecteurs et composants n'utilisent plus `config/config.ini`.

## 12. Correction de l'organisation runtime Love — 19 décembre 2026

Le runtime installé Love dispose désormais de son fichier applicatif dédié
`config/love_installed_runtime.ini`. Il ne reste pas sous
`.var/config/love_installed_runtime.ini`. Les paramètres des neuf
laboratoires et des autres composants/services restent dans
`config/components.ini`. Le chargeur central lit les cinq fichiers
`components.ini`, `love_installed_runtime.ini`, `scheduler.ini`,
`language_models.ini` et `paths.ini`.

`ApplicationConfiguration.components` provient de `components.ini` ;
`ApplicationConfiguration.love_installed_runtime` provient de
`love_installed_runtime.ini`. Le chargeur manuel et la factory reçoivent le
mapping Love séparément, les chemins physiques depuis `paths.ini` et le
modèle sélectionné depuis `language_models.ini`. Les références de composition
`github_research_love_service` restent dans `components.ini` et sont passées
à la factory par le paramètre `service_configuration`.

La configuration versionnée conserve `postgresql.password =` vide et
`qdrant.api_key_env =` vide ; elle ne publie aucune valeur secrète locale.
Les outils d'installation/readiness et les diagnostics doivent désigner
`config/love_installed_runtime.ini`. Les composants et laboratoires portent
`config/components.ini` comme provenance. Les anciens diagnostics qui
présentaient le fichier Love comme une configuration privée sous `.var/config`
ou le groupe Love comme un sous-dictionnaire de `ApplicationConfiguration.components`
sont historiques et ne décrivent plus le contrat courant.


## 13. Format racine du runtime Love — 19 décembre 2026

Le mapping lu depuis `config/love_installed_runtime.ini` est constitué des
sections racines `provider`, `runtime`, `manual_runtime`, `scheduler`,
`sql`, `projection`, `embedding`, `postgresql`, `qdrant` et `evidence`.
Le chargeur supporte aussi l'enveloppe transitoire
`[love_installed_runtime]` et normalise les deux présentations dans
`ApplicationConfiguration.love_installed_runtime`. Les lecteurs manuels et
factory consomment le même mapping normalisé ; aucun lecteur n'a besoin d'une
section INI artificielle supplémentaire.

Le défaut de chemin des laboratoires pointe sur `config/components.ini`.
Les chemins de générations sont des métadonnées ; les tests ne doivent pas
supposer qu'une génération récente matérialise un répertoire mmap.
