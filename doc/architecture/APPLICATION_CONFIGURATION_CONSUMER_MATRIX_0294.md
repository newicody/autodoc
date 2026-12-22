# Matrice exhaustive des configurations applicatives

**Baseline initiale :** branche `docs/unification-027x`, code revalidé au commit `8e9287f88bee6fbccd2bb7300c9a27702dc3a94b`. Les sections de revalidation ajoutées en fin de document décrivent les migrations et vérifications postérieures, notamment la correction du 19 décembre 2026 vers cinq fichiers, avec séparation explicite de components.ini et love_installed_runtime.ini.  
**Périmètre :** les cinq INI runtime, toutes leurs clés, leurs chargeurs, les consommateurs actuellement identifiés et les tests associés. Cette matrice décrit le code présent à ce commit ; elle ne transforme pas une valeur chargée en fonctionnalité raccordée.

## 1. Lire les statuts correctement

| Statut | Signification |
|---|---|
| **UTILISÉ** | La valeur est transmise jusqu'à un consommateur opérationnel identifié. |
| **PARTIEL** | Une partie seulement du groupe est consommée, ou le consommateur n'est actif que dans un parcours secondaire. |
| **CHARGÉ / NON APPLIQUÉ** | Le chargeur lit et valide la valeur, mais le parcours runtime canonique ne l'applique pas. |
| **SANS CONSOMMATEUR IDENTIFIÉ** | La clé existe dans l'INI ; aucun lecteur effectif n'a été retrouvé dans l'audit. |
| **DUPLIQUÉ / DORMANT** | Une autre section porte déjà la configuration effectivement consommée, ou la section n'est pas lue par les parcours audités. |
| **BLOQUANT** | Le raccordement échoue explicitement ou une fabrique obligatoire est absente. |

Un test qui vérifie le chargement, la forme ou la validation d'un objet ne prouve pas à lui seul que sa valeur pilote un composant actif. La colonne « test » indique donc la preuve disponible, pas une certification implicite du parcours complet.

## 2. Parcours global de chargement

Le chemin du service principal est :

1. OpenRC prépare l'environnement minimal du processus et lance Python ; il ne lit aucun INI.
2. `tools/run_autonomous_scheduler_openrc_0289.py:main()` appelle `load_application_configuration()`.
3. `src/context/application_configuration_0293.py` charge les cinq fichiers et construit `ApplicationConfiguration`.
4. Le runner transmet les réglages PostgreSQL et les chemins nécessaires à `build_autonomous_scheduler()`.
5. `build_autonomous_scheduler()` construit un unique Scheduler B, son Dispatcher, son EventBus et son Registry ; il enregistre les composants explicitement composés.
6. Les outils GitHub autonomes appellent aussi le chargeur central, puis sélectionnent leurs groupes de configuration.

Références : [chargeur central](../../src/context/application_configuration_0293.py), [runner OpenRC canonique](../../tools/run_autonomous_scheduler_openrc_0289.py), [composition Scheduler B](../../src/context/autonomous_scheduler_openrc_service_0289.py).

### Limites du conteneur ApplicationConfiguration

| Champ | Source | Objet fourni | Utilisation constatée |
|---|---|---|---|
| `components` | components.ini / toutes les sections de composants et services | Mapping des composants et services configurés | Les neuf laboratoires sont construits depuis `[laboratories]`; GitHub, Git Exchange, Copilot, observabilité et le service Love secondaire sont fournis aux consommateurs spécialisés. |
| `scheduler` | scheduler.ini | SchedulerRuntimeSettings validé | Le cœur B utilise actuellement l'intervalle de tick ; les autres politiques ne sont pas raccordées dans son constructeur. |
| `love_installed_runtime` | love_installed_runtime.ini / [love_installed_runtime] | Mapping du runtime Love installé | PostgreSQL, Qdrant, identités SQL/projection/embedding, provider et références runtime sont transmis aux chargeurs Love manuel et factory. |
| `language_models` | language_models.ini / [models] | Mapping ConfigObj | L'entrée dont `ref` correspond à `love_installed_runtime.ini [love_installed_runtime][embedding].model_ref` est transmise au chargeur runtime manuel. |
| `paths` | paths.ini / [paths] | Mapping ConfigObj | De nombreux chemins sont consommés directement par les runners et outils. Plusieurs clés restent sans consommateur identifié. |

| `manual_runtime_settings` | love_installed_runtime.ini + paths.ini + language_models.ini | Paramètres PostgreSQL, Qdrant et OpenVINO | Le runner canonique utilise PostgreSQL ; readiness et ports Qdrant/OpenVINO appartiennent au chemin Love installé, pas au cœur minimal Scheduler B. |
| `runtime_factory_settings` | love_installed_runtime.ini + components.ini + runtime manuel | Attestation/fabrique Love typée | Utilisé par les commandes Love et la composition installée ; ce champ n'est pas consommé par le runner minimal du Scheduler B. |
| `components_digest`, `configuration_digest` | `components.ini` et les cinq fichiers | SHA-256 | `components_digest` couvre `components.ini` ; `configuration_digest` agrège le contenu et le nom des cinq INI. |

Point important : le fait qu'un fichier soit lu une fois ne garantit pas que toutes ses clés soient transmises à un composant.

## 3. components.ini — déclarations des laboratoires et composants

Fichier : [config/components.ini](../../config/components.ini).  
Chargeur : `load_application_configuration()`. La section `[laboratories]` décrit les neuf laboratoires ; les autres sections racines portent les configurations des composants et services opérationnels.  
Consommateur : `build_configured_laboratory_components()`, puis `ConfiguredLaboratoryComponent.initialize()`, puis Registry du Scheduler B.

| Clé | Application | Statut | Test |
|---|---|---|---|
| `laboratories` | Le constructeur exige exactement les neuf identifiants attendus. | UTILISÉ | `test_application_configuration_0293.py`, `test_configured_laboratory_component_0289.py` |
| `ref` | Identité typée du laboratoire. | UTILISÉ | `test_configured_laboratory_component_0289.py` |
| `display_name` | Nom publié dans le contexte cellulaire. | UTILISÉ | idem |
| `domain` | Domaine publié dans le contexte. | UTILISÉ | idem |
| `role` | Rôle déclaré du laboratoire. | UTILISÉ | idem |
| `enabled` | Copié dans le contexte cellulaire et transforme `availability` en `declared` ou `disabled`. `build_configured_laboratory_components()` construit néanmoins toujours les neuf composants ; ce booléen ne filtre pas leur enregistrement dans le Registry et ne constitue pas encore une barrière d'admission des visites. | MÉTADONNÉE D'ÉTAT — PAS UN INTERRUPTEUR D'ENREGISTREMENT/EXÉCUTION | idem |
| `capabilities` | Capacités normalisées puis publiées. | UTILISÉ | idem |
| `software.probes` | Détection de commandes et modules Python ; chaque entrée suit le format ref, type, cible, motif. | UTILISÉ | idem |

**Limite fonctionnelle :** ces paramètres produisent un catalogue de capacités déclarées et d'outils détectés. Le contexte du composant annonce encore `execution_backend=not_configured`, `load.status=not_connected` et aucun compteur d'exécution de visite. Cela ne constitue pas un fournisseur d'exécution scientifique. Les fournisseurs de visites doivent être raccordés au Scheduler B sans créer un autre Scheduler, bus, registre ou gestionnaire de laboratoires.

## 4. scheduler.ini — paramètres du Scheduler B

Fichier : [config/scheduler.ini](../../config/scheduler.ini).  
Chargeur/validation : [scheduler_runtime_configuration_0287.py](../../src/context/scheduler_runtime_configuration_0287.py).  
Objet : `SchedulerRuntimeSettings`, comprenant deux objets de politique typés.

| Section / clé | Objet ou effet attendu | Consommateur réellement identifié | Statut |
|---|---|---|---|
| scheduler.ref | Identité du Scheduler. | Le parseur impose `CANONICAL_SCHEDULER_REF` (`scheduler:main`) ; `load_application_configuration()` vérifie l'égalité avec `love_installed_runtime.ini [love_installed_runtime][scheduler].scheduler_ref`. Le noyau réutilise cette constante pour son identité cellulaire et ses provenances. | APPLIQUÉ / COHÉRENCE INTER-FICHIERS VERROUILLÉE |
| scheduler.poll_interval_seconds | Intervalle d'horloge/context tick. | `build_autonomous_scheduler()` le passe à `Scheduler(context_interval=...)`. Le composeur Love secondaire reprend la même valeur, mais son exécution reste bloquée par `factories.execution_components` vide. | UTILISÉ par le cœur B ; câblage Love secondaire non opérationnel |
| scheduler.max_task_steps | Nombre maximal d'étapes métier par tick Love. | `scheduler_settings` → `_service_settings()` → `OpenRcSchedulerServiceSettings.max_task_steps` → `SchedulerCanonicalCycleBound` → boucle `SchedulerCanonicalBoundedCycle.run()`. La fabrique `factories.execution_components` reste vide : ce parcours ne peut pas démarrer en production. Ce paramètre ne borne pas le dispatch EventBus générique. | TRANSMISSION ET BORNE IMPLÉMENTÉES / EXÉCUTION LOVE BLOQUÉE |
| scheduler.max_admissions_per_cycle | Nombre maximal de tâches candidates admises par cycle. | `SchedulerTaskAdmissionPlanner.plan(max_admissions=...)` applique ce plafond lorsqu'il est appelé ; aucune transmission depuis `SchedulerRuntimeSettings` ni invocation de ce planificateur dans le cycle durable Love ou dans le dispatch générique B n'est présente. | VALIDÉ / NON TRANSMIS / NON APPLIQUÉ |
| retry.policy_ref | Identité de politique retry. | Construite dans `SchedulerRetryPolicy`, mais aucun consommateur runtime actif ne reçoit cette politique depuis `ApplicationConfiguration.scheduler`. | VALIDÉ / NON TRANSMIS / NON APPLIQUÉ |
| retry.base_delay_seconds | Délai initial du backoff. | Méthode pure `SchedulerRetryPolicy.delay_seconds()` ; le planificateur candidat ne calcule pas lui-même `retry_not_before` et le cycle durable actif n'appelle pas cette méthode. Le graphe promeut aujourd'hui `RETRY_WAIT` dès que les dépendances sont satisfaites, sans échéance persistée. | VALIDÉ / BACKOFF NON APPLIQUÉ — RISQUE DE REPRISE IMMÉDIATE |
| retry.multiplier | Facteur d'augmentation. | Paramètre de `SchedulerRetryPolicy`, sans appel depuis le cycle durable actif. | VALIDÉ / NON APPLIQUÉ |
| retry.max_delay_seconds | Plafond du backoff. | Paramètre de `SchedulerRetryPolicy`, sans appel depuis le cycle durable actif. | VALIDÉ / NON APPLIQUÉ |
| fairness.policy_ref | Identité de politique d'équité. | L'objet est consommé par `SchedulerTaskAdmissionCandidate.effective_priority()` dans le planificateur pur ; aucune injection depuis la configuration centrale dans le cycle actif. | VALIDÉ / PLANIFICATEUR PUR SEULEMENT |
| fairness.aging_interval_seconds | Période de vieillissement. | Calculée par `SchedulerFairnessPolicy.effective_priority()` uniquement si `SchedulerTaskAdmissionPlanner` est appelé ; le cycle durable actuel trie les tâches sur leur `effective_priority` persistée. | VALIDÉ / NON APPLIQUÉ AU CYCLE ACTIF |
| fairness.aging_priority_points | Points d'ancienneté. | Même chemin du planificateur pur ; pas de recalcul périodique dans le cycle durable actif. | VALIDÉ / NON APPLIQUÉ AU CYCLE ACTIF |
| fairness.maximum_priority | Plafond de priorité. | Appliqué par `SchedulerFairnessPolicy` lors du calcul pur ; le dispatch EventBus conserve la priorité portée par l'événement. | VALIDÉ / NON APPLIQUÉ AU DISPATCH ACTIF |
| fairness.deadline_boost_window_seconds | Fenêtre d'anticipation d'échéance. | Utilisée seulement par le calcul pur de priorité ; le graphe durable ne transmet pas de deadline à ce calcul. | VALIDÉ / NON APPLIQUÉ AU CYCLE ACTIF |
| fairness.deadline_boost_points | Bonus d'échéance. | Utilisé seulement par `SchedulerFairnessPolicy.effective_priority()` ; aucun raccord avec le planificateur durable actif. | VALIDÉ / NON APPLIQUÉ AU CYCLE ACTIF |
| resources.mode | Mode d'admission des ressources. | Le parseur n'accepte que `capacity-only` ; `SchedulerResourceEngine` fournit l'évaluation pure de capacité appelée par le planificateur candidat, mais aucun branchement au cycle actif n'est fait par le builder B. | VALIDÉ / MOTEUR PUR NON RACCORDÉ |
| resources.require_inventory | Exige un inventaire de ressources. | Le parseur impose `true`, mais le builder ne fournit aucun producteur d'inventaire au planificateur. Les budgets hiérarchiques des composants ne sont pas un inventaire de capacité de tâches. | VALIDÉ / INVENTAIRE NON RACCORDÉ |

### Composition Love secondaire — contrat corrigé

La fabrique `build_github_research_love_openrc_service_bundle()` accepte maintenant
`scheduler_settings`, comme l'exige le runner
`tools/run_github_research_love_openrc_scheduler_0287.py`. Elle lit les groupes
du service et d'observabilité depuis `ApplicationConfiguration.components`,
et non depuis l'ancien attribut supprimé `.config`.

Les deux paramètres doublonnés `poll_interval_seconds` et `max_task_steps`
ont été retirés de `components.ini`. Le service Love réutilise maintenant
`scheduler.poll_interval_seconds` pour l'horloge du Scheduler B existant et
`scheduler.max_task_steps` pour la limite de son cycle borné. Les identifiants
du service et `startup_yield_limit` restent dans le groupe spécifique
`github_research_love_service.service`. Aucun deuxième Scheduler n'est créé.

Les politiques retry/fairness et les ressources sont implémentées à deux
niveaux distincts mais encore non intégrées au parcours actif. Le planificateur
`SchedulerTaskAdmissionPlanner` construit un plan pur à partir de candidats,
budgets de commande/tâche, politiques, échéances et inventaire fournis par son
appelant ; il ne persiste ni réservations ni transitions. Le cycle durable
Love utilise actuellement `SchedulerDurableContinuationPlanner` et
`SchedulerCanonicalBoundedCycle`, sans appeler ce planificateur de candidats.
En outre, `SchedulerTaskGraph` inclut `RETRY_WAIT` dans ses états promouvables :
aucune date `retry_not_before` n'est portée par `SchedulerTask` ou contrôlée par
`promote_ready()`. Avant d'activer `execution_components`, il faut persister
l'échéance calculée pour chaque échec réessayable et ne promouvoir la tâche
qu'après cette échéance, sous l'autorité SQL.
Le dispatch EventBus du cœur B traite les événements de la queue et ne constitue
pas le pipeline d'admission des tâches métier.

Le raccordement nécessite donc une photographie durable SQL des candidats,
budgets, tentatives et profils de ressources, un inventaire produit par les
composants propriétaires, puis l'application transactionnelle des décisions
et réservations avant l'exécution du handler. Jusqu'à cette tranche, ces clés
restent validées ou utilisables par des API pures seulement ; elles ne pilotent
pas le runtime actif.

Les tests ciblés couvrent maintenant la signature de la fabrique et vérifient
que la limite de cycle et l'intervalle sont dérivés de `SchedulerRuntimeSettings`.
Ils ne prouvent pas encore l'application des politiques de retry/fairness ou
d'admission des ressources au dispatch générique.

## 5. language_models.ini — catalogue des modèles

Fichier : [config/language_models.ini](../../config/language_models.ini).
Le chargeur central sélectionne dans `[models]` l'entrée dont `ref`
correspond à `love_installed_runtime.ini [love_installed_runtime][embedding].model_ref`,
puis la transmet à `load_manual_installed_runtime_settings()`.

| Clé du modèle multilingual-e5-small | Consommateur constaté | Statut |
|---|---|---|
| `ref` | `application_configuration_0293.py` sélectionne et vérifie l'entrée choisie par `model_ref`. | UTILISÉ |
| `backend` | `love_manual_runtime_configuration_0287.py` rejette toute valeur autre qu'OpenVINO pour cette composition. | VALIDÉ |
| `task` | L'identité de tâche est contrôlée comme invariant `embedding` du profil E5. | VALIDÉ |
| `tokenizer` | L'identité `transformers.multilingual-e5-small` est contrôlée contre le profil E5 installé. | VALIDÉ |
| `device` | Transmis aux `OpenVINORuntimeSettings` ; un test change CPU en GPU dans une copie temporaire. | UTILISÉ |
| `candidate_devices` | Vérifie que le périphérique choisi figure dans la liste déclarée ; ne prouve pas sa disponibilité matérielle. | VALIDÉ |
| `dimension` | Propagée aux paramètres OpenVINO, Qdrant et à la factory. | UTILISÉ |
| `normalized` | Contrôlé comme invariant vrai du profil E5 installé. | VALIDÉ |
| `pooling` | Contrôlé comme invariant `mean` ; une divergence est rejetée. | VALIDÉ |
| `qdrant_distance` | Contrôlé comme invariant `cosine` de la projection Qdrant. | VALIDÉ |
| `query_prefix` | Transmis aux paramètres OpenVINO du runtime manuel. | UTILISÉ |
| `passage_prefix` | Transmis aux paramètres OpenVINO du runtime manuel. | UTILISÉ |

Le chemin XML et le répertoire du modèle viennent de `paths.ini` /
`love_installed_runtime`. Les valeurs du catalogue ne sont pas toutes des
options dynamiques : tâche, tokenizer, normalisation, pooling et distance
Qdrant sont validés comme invariants de cette composition E5. Le profil Python
reste responsable de l'implémentation du pooling et de la normalisation ;
le chargeur refuse une déclaration qui ne correspondrait pas à ces invariants.

Tests : `tests/context/test_application_configuration_0293.py`,
`tests/context/test_love_manual_runtime_configuration_0287_r7_r15_r3_r2.py`,
`tests/context/test_love_manual_runtime_readiness_0287_r7_r15_r3_r2.py`,
`tests/context/test_love_manual_installed_runtime_provider_0287_r7_r15_r3_r2.py`
et tests de factory associés.

## 6. paths.ini — inventaire complet des chemins

Fichier : [config/paths.ini](../../config/paths.ini). Le chargeur central expose le mapping [paths] sans effectuer une validation exhaustive de chaque clé. Les groupes sont consommés par les runners opératoires concernés.

### 6.1 Clés de premier niveau

| Clé | Consommateur | Statut / remarque |
|---|---|---|
| repository_root | Base de résolution dans les runners OpenRC et GitHub. | UTILISÉ |
| proc_mount_point | Runner OpenRC pour former le chemin de lecture de /proc/self/cgroup. | UTILISÉ |
| config_root | Retiré de `paths.ini` : le bootstrap doit choisir ce dossier avant de pouvoir charger `paths.ini`. Le chemin effectif est le défaut du chargeur ou son argument explicite `--config-root`. | RETIRÉ — PAS UN PARAMÈTRE DE `paths.ini` |
| state_root | Retiré : les consommateurs déclarent leurs chemins d'état concrets dans les groupes concernés. | RETIRÉ — REDONDANT |
| logs_root | Retiré : `log_file` désigne directement le journal utilisé par le runner OpenRC. | RETIRÉ — REDONDANT |
| log_file | Runner OpenRC, création du répertoire parent et journalisation du processus. | UTILISÉ |
| cell_lens_journal | Cell Lens passif du Scheduler B. | UTILISÉ |
| cell_lens_transport_journal | Journal du transport du Cell Lens passif du Scheduler B. | UTILISÉ |
| cell_lens_demo_root | `tools/cell_lens_local_demo_bundle.py` écrit le bundle de démonstration dans ce dossier. | UTILISÉ PAR OUTIL DE DÉMO — HORS PARCOURS PRINCIPAL |
| cell_lens_demo_journal | `tools/cell_lens_local_launch_profiles.py` utilise ce journal pour produire les commandes de démonstration. | UTILISÉ PAR OUTIL DE DÉMO — HORS PARCOURS PRINCIPAL |
| cgroup_mount_point | Runner OpenRC, passé au composant LocalProcess. | UTILISÉ |
| scheduler_cgroup_path | Runner OpenRC, vérification du cgroup délégué et construction du cgroup LocalProcess enfant. | UTILISÉ |
| python_executable | Commandes fcron et outils opératoires enfants ; le processus principal est lancé par le wrapper OpenRC. | UTILISÉ |
| copilot_executable | `run_autodoc_copilot_orientation.py`, `run_autodoc_copilot_refinement.py` et `run_autodoc_copilot_server_plan.py` ; les options CLI peuvent remplacer la commande. | UTILISÉ |

### 6.2 Groupes opérationnels imbriqués

| Groupe / clés | Lecteurs et consommateurs | Statut / remarque |
|---|---|---|
| love_installed_runtime: openvino_model_dir, openvino_model_xml | `load_manual_installed_runtime_settings()` forme OpenVINORuntimeSettings ; les chemins relatifs sont ancrés sur `paths.repository_root`, les absolus restent inchangés ; readiness vérifie les artefacts du modèle installés. Le modèle sélectionné vient de `language_models.ini` via `embedding.model_ref`. | UTILISÉ dans le runtime manuel. |
| github_actions_artifact_scan: working_directory, scan_command, fetch_tool, config_output_path, report_path, state_path, inbox_dir, fcron_table_path | Builder de configuration du scanner et runner de cycle de récupération d'artefacts. | PARTIEL : les chemins réellement utilisés dépendent du sous-outil ; garder les entrées seulement lorsqu'un lecteur les réclame. |
| github_actions_artifact_fetch_cycle: report_root, lock_path | `run_github_actions_artifact_fetch_once_0287.py`. | UTILISÉ |
| github_artifact_server_fetch: dataset_root, raw_dir, index_dir, history_dir, conversion_queue_dir, converted_dir, vispy_events_dir, state_file, staging_root, sync_tool, dual_sync_report_root | Chargeur de layout, synchronisation des données, outil de fetch réseau et assemblage dual-artifact. | UTILISÉ ; certains chemins sont consommés par des outils distincts dans la même chaîne. |
| github_project_push_frame: working_directory, scan_command, state_path, inbox_dir, fcron_table_path, config_check_output_dir | Loader Project Push Frame et vérificateur de table fcron ; runner du scan réutilise la configuration. | UTILISÉ |
| github_project_v2_query_only: working_directory, scan_command, state_path, inbox_dir, fcron_table_path, output_dir, report_path, change_detection_report_path, workflow_path, workflow_template_path, builder_path, builder_template_path, snapshot_tool_path, change_detection_tool_path, report_dir, change_set_dir, handoff_dir, handoff_report_path, decision_dir | Snapshot query-only, détection des changements, handoffs, readiness de déploiement et wrapper dispatch. | UTILISÉ ; `handoff_report_path` alimente le rapport du builder de handoffs. |
| github_projects_workflow_dispatch: change_set_dir, state_path, report_path, runner_report_path, dispatch_tool_path | Dispatch ponctuel ProjectV2 et son wrapper d'exécution. | UTILISÉ |
| github_actions_artifact_copilot_cycle: dataset_root, publication_state_path, report_root, lock_path, scan_tool, publication_tool | `run_github_actions_artifact_copilot_cycle_once_0287.py`. | UTILISÉ |
| github_actions_ready_run_copilot_issue_publication: dataset_root, state_path, work_root, preview_builder, publisher_tool | Outil de publication consultative d'une Issue depuis un ready-run. | UTILISÉ |
| github_actions_ready_run_copilot_v2_projection: scan_report, dataset_root, projects_scripts_dir, project_config, workdir | Outil de projection ProjectV2 du ready-run. | UTILISÉ |

### 6.3 Précautions sur les chemins

- Le chargeur central conserve les valeurs de chemins sans les normaliser. Les runners doivent ancrer chaque chemin relatif depuis `paths.repository_root` ; les consommateurs identifiés ont été vérifiés individuellement.
- Les options CLI explicites peuvent remplacer certains chemins pour un test ou une exécution ponctuelle.
- `config_root` a été retiré de `paths.ini` : le dossier de configuration est choisi avant la lecture de ce fichier, via l'argument `--config-root` ou le défaut du chargeur.
- `state_root` et `logs_root` ont été retirés : aucun consommateur ne les utilisait ; `log_file` et les groupes de chemins concrets portent les emplacements effectifs.
- `cell_lens_demo_root` et `cell_lens_demo_journal` sont utilisés par les outils de démonstration locale, mais restent hors du parcours OpenRC de production.

Tests principaux : `tests/tools/test_run_autonomous_scheduler_openrc_0289.py`, `tests/context/test_application_configuration_0293.py`, `tests/tools/test_run_github_actions_artifact_scan_once_live_0272.py`, `tests/tools/test_github_project_push_frame_config_check_0165.py`, `tests/tools/test_run_github_project_v2_query_only_snapshot_0272.py`, `tests/tools/test_github_project_v2_en_cours_dispatch_tools_0275_r8.py`.

## 7. Configuration opérationnelle des composants et du runtime Love

Les sections `[love_installed_runtime]` sont dans [love_installed_runtime.ini](../../config/love_installed_runtime.ini) ; les sections des composants et services applicatifs sont dans [components.ini](../../config/components.ini). Le chargeur central lit chaque fichier dans son mapping propre, mais les lecteurs spécialisés consomment les sous-sections de manière sélective. Les clés listées comme « non lues » sont présentes, mais ne doivent pas être considérées comme des commandes effectives.

### 7.1 love_installed_runtime.ini — runtime Love installé.ini — runtime Love installé

Lecteurs : `load_manual_installed_runtime_settings()`, `load_installed_runtime_factory_settings()`, fournisseur manuel installé et readiness.

| Sous-section / clés | Consommation | Statut |
|---|---|---|
| provider.factory | Référence du fournisseur importé par la fabrique runtime (valeur par défaut connue si vide). | UTILISÉ |
| runtime.schema, runtime.runtime_ref | Identité et schéma de l'attestation runtime. | UTILISÉ |
| manual_runtime.schema | Schéma des paramètres manuels validés. | UTILISÉ |
| scheduler.scheduler_ref | Vérifié dans l'attestation des ports et comparé à la fondation. | UTILISÉ |
| scheduler.lifecycle | Vérifié comme externally-managed ou tool-bounded. | UTILISÉ |
| sql.authority_ref, sql.base_revision_ref | Autorité SQL et révision de base injectées/vérifiées. | UTILISÉ |
| projection.backend_ref | Identité de la projection vérifiée par attestation. | UTILISÉ |
| embedding.backend_ref, embedding.model_ref, embedding.model_revision | Identité du backend et sélection de l'entrée du catalogue `language_models.ini`. La dimension E5 est fournie par cette entrée, pas dupliquée ici. | UTILISÉ |
| postgresql.host, port, database, user, password, sslmode, schema, connect_timeout_seconds | Construit PostgreSqlRuntimeSettings ; le composant PostgreSQL utilise réellement cette configuration dans le runner principal. Le password du dépôt est vide. | UTILISÉ sous réserve de l'authentification locale |
| qdrant.backend_ref, url, grpc_port, api_key_env, collection, physical_collection, collection_alias, vector_name, dense_vector_name, sparse_vector_name, dimension, distance, timeout_seconds, named_vectors_enabled | Construit QdrantRuntimeSettings et alimente la fondation installée/readiness. api_key_env ne contient qu'un nom de variable ; sa valeur éventuelle reste externe. | UTILISÉ dans la composition Love installée, pas dans le cœur minimal Scheduler B |
| groupe `openvino` | Retiré de `love_installed_runtime.ini` ; le chargeur central écarte aussi ce groupe s'il subsiste dans un fichier local historique. `device`, `dimension`, `query_prefix` et `passage_prefix` proviennent uniquement de l'entrée sélectionnée dans `language_models.ini`. Le chargeur manuel conserve des valeurs par défaut de compatibilité pour les appels directs hors bootstrap central. | RETIRÉ — CATALOGUE E5 AUTORITATIF |
| evidence.refs | Références de preuve exigées par l'attestation runtime. | UTILISÉ |

**Attention secrets :** password PostgreSQL est actuellement vide dans le fichier versionné. Le démarrage réel dépend donc de la configuration locale d'authentification PostgreSQL ; cette matrice ne prétend pas que l'authentification fonctionnera sans vérifier pg_hba et le secret local. api_key_env Qdrant est vide, ce qui convient à une instance locale sans authentification mais ne fournit pas de secret si l'instance en exige un.

Le fournisseur manuel vérifie readiness PostgreSQL/Qdrant/OpenVINO puis retourne les ports déjà enregistrés. Il ne construit pas à lui seul un nouveau Scheduler ni les backends manquants.

### 7.2 love_actions_closed_loop

| Clés | Lecteurs | Statut / remarque |
|---|---|---|
| safety.allow_remote_mutation, allow_issue_publication, allow_project_projection | `_resolve_local_settings()` exige explicitement ces trois valeurs à `false` avec parsing booléen strict ; l'exécution construit aussi la commande de publication avec les trois options à false. Une valeur activée ou mal formée bloque le preview. | VALIDÉS / ÉCHEC FERMÉ — PREVIEW-ONLY |
| project.field_name, project.status_value | Paramètres de champ/statut pour la projection ProjectV2. | UTILISÉ |
| runtime.factory | Fabrique de runtime sélectionnée par les runners Love. | UTILISÉ |
| github.token_env | Nom de variable contenant le jeton GitHub, jamais la valeur du jeton. | UTILISÉ |

### 7.3 Ancienne section `github_actions_artifact_scan` — retirée de components.ini

La section historique `[github_actions_artifact_scan]` n'est pas présente
dans `components.ini`. Elle a été écartée de la migration,
car ses paramètres GitHub, projet, workflow, sécurité et pipeline étaient
redondants avec `github_project_push_frame`,
`github_project_v2_query_only` et `github_artifact_server_fetch`.

**Ne pas confondre cette section retirée avec**
`paths.ini [paths.github_actions_artifact_scan]`, qui reste active. Ce groupe
de chemins est lu par :

| Clés du groupe paths | Consommateur | Effet |
|---|---|---|
| working_directory, scan_command, fetch_tool | `build_github_actions_artifact_scan_config_0287.py`, `run_github_actions_artifact_scan_once_live_0272.py`, `run_github_actions_artifact_fetch_once_0287.py`. | Désigne le scanner, son outil de fetch et son répertoire de travail. |
| state_path, inbox_dir, fcron_table_path | Constructeur de configuration du scanner et contrat Project Push Frame. | Chemins du scan et de son entrée opératoire. |
| report_path | Runner du scan live. | Destination du rapport JSON du scan. |
| config_output_path | Constructeur de configuration du scanner. | Identité/chemin nominal de la configuration INI rendue dans le rapport ; le générateur retourne le contenu rendu mais ne crée pas de fichier INI (`local_config_write_performed=false`). |

Le générateur et le scanner réutilisent les paramètres fonctionnels des
sections actives de `components.ini`. Le groupe homonyme de `paths.ini`
n'est donc pas une copie dormante : il contient uniquement des chemins et
reste consommé par les outils concernés. Il ne constitue pas un cinquième
fichier runtime.

### 7.4 github_artifact_server_fetch

| Clés | Consommation | Statut / remarque |
|---|---|---|
| github.token_env, github.api_url | `token_env` alimente les appels GitHub ; le runner 0171 n'envoie le bearer que vers `github.com` sur un chemin d'attachement reconnu. Aucun bearer n'est envoyé aux hôtes CDN/S3. | UTILISÉ — SECRET À DESTINATION LIMITÉE |
| project.url | Inclus dans les paramètres de fetch. | UTILISÉ |
| project.owner, project.number | Supprimés de `components.ini` : seul `project.url` est transféré au `GitHubArtifactServerFetchConfig`. | RETIRÉS |
| artifact_source.repositories, workflow_name, artifact_name_prefix | Filtrage du dépôt, workflow et nom d'artefact. | UTILISÉ |
| artifact_source.trigger_source | Supprimé de cette section : il n'est pas consommé par le fetch d'artefacts ; la source de déclenchement reste configurée là où le pipeline Project Push Frame l'utilise. | RETIRÉ DE CETTE SECTION |
| attachments.allowed_kinds | Sync 0167 conserve les fichiers bruts mais ne met en file que les types autorisés ; fetch de références 0171 filtre le type avant tout téléchargement. | UTILISÉ — POLITIQUE DE CONVERSION / FETCH RÉFÉRENCE |
| attachments.max_attachment_bytes | Limite par fichier contrôlée avant extraction ZIP 0168, avant copie dataset 0167 et avant lecture/download des références 0171. | UTILISÉ — BORNE AVANT ÉCRITURE |
| Transport HTTP 0171 | HTTPS uniquement ; hôtes GitHub d'attachement explicitement autorisés ; URL `file://` refusées hors fixtures ; destinations de redirection revalidées ; credentials conservés uniquement vers le même origin sur un chemin d'attachement `github.com` reconnu, sinon `Authorization`, `Proxy-Authorization` et `Cookie` retirés. | UTILISÉ — POLITIQUE DE TRANSPORT / ANTI-FUITE DE JETON |
| conversion.queue_after_complete_sync | Le loader impose `true` ; le sync 0167 ne produit la file qu'après la copie complète des fichiers bruts. | VALIDÉ / UTILISÉ |
| conversion.skip_already_processed | Le runner de fetch 0168 saute les clés dépôt/run/artefact déjà synchronisées lorsque la valeur est vraie ; `false` autorise leur resynchronisation, sauf `--force` qui reste prioritaire. | UTILISÉ — POLITIQUE D'IDEMPOTENCE |
| safety.allowed_repositories | Allowlist vérifiée par les runners 0168 (fetch Actions), 0167 (sync dataset) et 0171 (fetch des références manifeste) avant téléchargement ou écriture. | UTILISÉ — CONTRÔLE AVANT I/O |
| safety.read_only_fetch, allow_workflow_dispatch, allow_remote_mutation, allow_sql_write, allow_qdrant_write | Le loader exige explicitement `true, false, false, false, false` respectivement et rejette toute divergence. Le JSON expose les mêmes barrières constantes. | VALIDÉS / ÉCHEC FERMÉ SI DIVERGENCE |

### 7.5 github_project_push_frame

| Clés | Consommation | Statut / remarque |
|---|---|---|
| github.token_env, github.api_url | Identifiants de transport non secret et API GitHub. | UTILISÉ |
| project.url, owner, number | Cible ProjectV2. | UTILISÉ |
| project.kind | Supprimé de `components.ini` : aucun champ correspondant dans le modèle `GithubArtifactScanConfig`. | RETIRÉ |
| artifact_source.repositories, workflow_name, artifact_name_prefix, trigger_source | Identité de la source d'artefacts et du workflow. | UTILISÉ |
| scan.mode, scan.interval_minutes | Configuration du scan/fcron. | UTILISÉ |
| safety.allowed_repositories | Liste des dépôts admis. | UTILISÉ |
| safety.read_only_scan, allow_workflow_dispatch, allow_remote_mutation, allow_sql_write, allow_qdrant_write | Le loader exige explicitement `true, false, false, false, false` respectivement et rejette toute divergence ; ces valeurs ne sont pas des bascules runtime. | VALIDÉS / ÉCHEC FERMÉ SI DIVERGENCE |
| pipeline.context_option_names, copilot_preliminary_opinion, copilot_opinion_policy, history_mode | Conservés dans `GithubArtifactScanConfig` et sérialisés ; le loader impose `copilot_opinion_policy = advisory_only` afin de préserver le caractère consultatif de l'avis Copilot. | UTILISÉS / POLITIQUE VALIDÉE |

### 7.6 github_project_v2_query_only

| Clés | Consommation | Statut / remarque |
|---|---|---|
| github.token_env, github.api_url | Authentification et endpoint API. | UTILISÉ |
| project.url, owner, number, id, view_number_hint, source_mode | Cible du snapshot ProjectV2 et identification de la vue/source. | UTILISÉ |
| project.kind | Supprimé de `components.ini` : le QueryConfig utilise `id`, `view_number_hint` et `source_mode`, pas `kind`. | RETIRÉ |
| artifact_source.repositories, workflow_name, artifact_name_prefix, trigger_source | Le loader commun reprend ces champs ; `trigger_source` est validé comme invariant de déclenchement, sans piloter le snapshot GraphQL one-shot. | VALIDÉS PAR LE LOADER COMMUN / SOURCE NON UTILISÉE PAR LE SNAPSHOT |
| scan.mode, scan.interval_minutes | Validés par le loader commun ; fcron utilise ces valeurs pour le scan récurrent, mais le snapshot GraphQL exécuté une fois ne programme rien. | UTILISÉS PAR LE SCAN RÉCURRENT / HORS SNAPSHOT ONE-SHOT |
| project_snapshot.graphql_url, page_size, max_items, max_pages | Endpoint GraphQL et bornes de pagination du snapshot. | UTILISÉ |
| safety.query_only, graphql_mutation_allowed, allow_remote_mutation, allow_sql_write, allow_qdrant_write | Convertis en booléens et fournis au contrat de commande. | UTILISÉ |
| safety.allowed_repositories, read_only_scan, allow_workflow_dispatch | Allowlist utilisée et les deux drapeaux read-only contrôlés par le loader commun ; le QueryConfig applique aussi `query_only`, `graphql_mutation_allowed`, `allow_remote_mutation`, `allow_sql_write` et `allow_qdrant_write`. | VALIDÉS / APPLIQUÉS DANS LE CONTRAT QUERY-ONLY |
| pipeline.context_option_names, copilot_preliminary_opinion, copilot_opinion_policy, history_mode | Le loader commun les conserve et valide `copilot_opinion_policy = advisory_only`; ils décrivent la pipeline Project Push Frame mais ne modifient pas la requête GraphQL du snapshot. | VALIDÉS / HORS LOGIQUE QUERY-ONLY |
| deployment_readiness.workflow_repository, workflow_name, require_actions_deployment | Consommés par le vérificateur de déploiement ProjectV2. | UTILISÉ |
| change_handoff.max_handoffs, include_removed, include_baseline | `tools/build_github_project_v2_change_handoffs_0272.py` lit ces clés via `ApplicationConfiguration.components`; le snapshot GraphQL n'en dépend pas. | UTILISÉ dans le sous-parcours handoff |

### 7.7 github_projects_workflow_dispatch

| Clés | Consommation | Statut |
|---|---|---|
| workflow_dispatch.repository, workflow_name, ref, token_env, api_url, target_status, max_dispatches, allow_workflow_dispatch, allow_remote_mutation | Loader de dispatch construit GitHubProjectV2EnCoursDispatchConfig ; le runner applique les deux barrières de mutation et le plafond. | UTILISÉ |

### 7.8 github_research_love_service

| Clés | Consommation | Statut / remarque |
|---|---|---|
| service.service_ref, actor_ref, cause_ref, startup_yield_limit | Identifiants du service et limite de tours de démarrage, lus depuis `components.ini`. | Câblés au service ; exécution effective bloquée par `factories.execution_components` vide |
| backends.qdrant_point_write_allowed, qdrant_search_allowed | Le loader valide strictement les deux booléens, les place dans `InstalledRuntimeFactorySettings` et transmet cet objet aux fabriques de composition. Le provider manuel par défaut ne les lit pas ; aucun garde d'opération Qdrant dans le chemin versionné audité n'est démontré. Un provider personnalisé reçoit l'objet et pourrait les consommer, mais cela n'est pas vérifié. Les tests prouvent le parsing, pas l'autorisation des opérations. | TRANSMIS AUX FABRIQUES / EFFET OPÉRATIONNEL NON PROUVÉ |
| backends.service_policy_decision_id | Le loader valide le préfixe `policy:` puis le place dans `InstalledRuntimeFactorySettings`, transmis comme objet aux fabriques ; aucun consommateur opérationnel concret ni sérialisation dans l'attestation n'a été identifié. | TRANSMIS AUX FABRIQUES / NON APPLIQUÉ PAR LE CŒUR |
| factories.service | Charge le bundle Love autour du Scheduler B et reçoit `scheduler_settings`. | CONTRAT DE SIGNATURE ALIGNÉ ; composition complète encore bloquée par `execution_components` vide |
| factories.components | Fabrique les composants installés autour des ressources existantes. | UTILISÉ si le parcours secondaire est démarré |
| factories.durable_ports | Fournit les ports métier durables à partir de la fondation existante. | UTILISÉ si configuré et démarré |
| factories.durable_components | Construit les composants durables. | UTILISÉ si les fabriques précédentes sont alignées |
| factories.transactional_step_runner | Construit le runner transactionnel de pas. | UTILISÉ par la composition durable |
| factories.execution_components | La valeur est vide ; le composeur durable l'exige et lève une erreur si elle manque. | BLOQUANT |
| factories.postgresql_adapter_boundary | Construit la frontière adaptateur PostgreSQL existante. | UTILISÉ |

Les fabriques `components`, `durable_ports`,
`durable_components`, `execution_components` et
`transactional_step_runner` lisent leurs références depuis
`ApplicationConfiguration.components`. Leurs erreurs d'absence identifient
maintenant `components.ini`. Les tests statiques couvrent ce contrat ;
`execution_components` reste vide et bloque toujours le composeur durable.

La présence des références de fabrique n'assure pas que les providers métier sont disponibles. En particulier, execution_components est vide dans le fichier versionné ; aucun chemin d'exécution complet ne doit être considéré prêt tant que la fabrique attendue n'existe pas, n'est pas configurée et ne fournit pas les ports exigés. Ne pas remplir cette clé avec une référence fictive. Les limites `poll_interval_seconds` et `max_task_steps` ne sont plus dupliquées ici : elles proviennent de `scheduler.ini`.

### 7.9 github_actions_artifact_copilot_cycle

| Clés | Consommation | Statut |
|---|---|---|
| limits.max_runs, max_artifacts, max_publications | Valeurs par défaut du cycle borné de scan/publication. | UTILISÉ |
| safety.allow_remote_mutation, allow_issue_publication, allow_project_projection | Le publisher Issue lit les deux premières autorisations et exige les options CLI correspondantes ; `run_github_actions_ready_run_copilot_v2_projection_0287.py` lit `allow_remote_mutation` et `allow_project_projection` et les transmet au contrat `CopilotFieldProjectionCommand`. | UTILISÉ — GARDES CONFIG + CLI POUR ISSUE, CONFIG + DIGEST POUR PROJECTV2 |

### 7.10 github_clean_research_cycle

| Clés | Consommation | Statut |
|---|---|---|
| settings.wait_seconds, poll_seconds | Bornes d'attente et intervalle de lecture du cycle de démarrage. | UTILISÉ |
| safety.allow_remote_mutation, allow_issue_creation, allow_project_projection | Barrières avant les mutations externes du cycle. | UTILISÉ |

### 7.11 git_exchange

| Clés | Consommation | Statut |
|---|---|---|
| scan.repository, branch, interval_seconds, project_v2_id, status_field_id | Le runner OpenRC transmet ces valeurs à GitExchangeComponent, qui est enregistré dans le Scheduler B ; la composition ajoute LocalProcess sous Git Exchange. | UTILISÉ |

Il s'agit du parcours principal actif de veille Git Exchange. Il réutilise Scheduler B, son EventBus et son Registry ; il ne constitue pas un planificateur indépendant.

### 7.12 observability

| Clé | Consommation | Statut |
|---|---|---|
| cell_lens.enabled | Active ou désactive le Cell Lens passif dans le runner canonique et la composition Love. | UTILISÉ |

## 8. Matrice des tests et limites de preuve

| Surface | Tests présents | Ce qu'ils prouvent | Ce qu'ils ne prouvent pas à eux seuls |
|---|---|---|---|
| Chargeur des cinq fichiers | `tests/context/test_application_configuration_0293.py` | Chargement des sections, quelques valeurs, racine relative, absence d'anciens fichiers d'exemple. | Que chaque clé est consommée par son véritable composant. |
| Laboratoires | `tests/context/test_configured_laboratory_component_0289.py`, `test_configured_laboratory_component_proxy_0289.py` | Parsing des déclarations, exposition du contexte cellulaire et vérification qu'un laboratoire `enabled=false` reste enregistré mais publie `availability=disabled`. | Exécution d'une visite scientifique via un provider réel ; blocage d'admission des visites par ce booléen. |
| Scheduler config | `tests/context/test_scheduler_runtime_configuration_0287.py` | Validation des politiques et des contraintes de valeurs. | Application de retry/fairness/max admissions/ressources au Scheduler B en production. |
| Runtime manuel et provider | `tests/context/test_application_configuration_0293.py`, tests love_manual_runtime_configuration, love_manual_runtime_readiness, love_manual_installed_runtime_provider et love_installed_runtime_factory. | Le chargeur central sélectionne le modèle par `model_ref`; les tests vérifient la propagation device/dimension/préfixes vers OpenVINO et la dimension Qdrant, ainsi que le rejet des invariants E5 divergents. | La disponibilité matérielle effective du device ; les appels directs au chargeur manuel sans catalogue conservent leur chemin de compatibilité. |
| GitHub artifact scan/fetch | `tests/context/test_github_actions_artifact_scan_once_live_0272.py`, `test_github_artifact_server_fetch_config.py`, tests/tools correspondants. | Cohérence des configurations de scan/fetch et exécution one-shot. | Que les options INI ignorées deviennent des contrôles effectifs. |
| Project Push Frame / ProjectV2 | `tests/context/test_github_project_push_frame_config_0165.py`, `test_github_project_v2_query_only_snapshot_0272.py`, `test_github_project_v2_en_cours_dispatch_0275_r8.py`, `tests/tools/test_build_github_project_v2_change_handoffs_0272.py` et règles associées. | Contrats de configuration, query-only, dispatch borné, handoff et chemins sur les cinq INI. | La consommation de toutes les clés décoratives ou non représentées dans les objets de configuration. |
| OpenRC / Scheduler B | `tests/tools/test_run_autonomous_scheduler_openrc_0289.py`, tests de la composition Love OpenRC. | Résolution du repository root, chemins /proc/cgroup, composition et lifecycle ciblés. | L'application de toutes les politiques de scheduler.ini ou le démarrage de la fabrique Love avec son contrat actuel. |

## 9. Écarts à traiter, dans l'ordre

1. **Raccordement des politiques d'admission du Scheduler.** `poll_interval_seconds` pilote le tick B et `max_task_steps` est transmis au cycle borné Love secondaire, mais ce dernier ne peut pas démarrer tant que `execution_components` reste vide. Les paramètres `max_admissions_per_cycle`, retry/backoff, fairness et inventaire de ressources sont validés ou utilisés par des APIs pures, sans application au cycle durable actif. La prochaine tranche doit repartir du chemin SQL/tâche existant et brancher ces politiques sur ses décisions et transitions, sans créer un autre Scheduler, un autre bus ni un deuxième moteur d'admission.
2. **Composition des providers Love.** Fournir les véritables providers attendus par `execution_components`, ou maintenir explicitement ce parcours bloqué. Ne pas inscrire un nom de module hypothétique ni annoncer le runtime Love secondaire comme opérationnel tant que la fabrique n'existe pas.
3. **Options de composants non consommées.** Pour chaque clé encore marquée dormante, transmise sans effet ou sans consommateur identifié, décider de la raccorder au lecteur existant, de la supprimer ou de la conserver explicitement comme future configuration documentée. Les permissions Qdrant transmises aux fabriques ne sont pas des gardes opérationnelles prouvées.
4. **Chemins de `paths.ini`.** Les clés supprimées `config_root`, `state_root` et `logs_root` ne sont plus des écarts ouverts. Vérifier les chemins restants au fil des runners et conserver la distinction entre le parcours OpenRC (journal, cgroup, Cell Lens) et les outils locaux de démonstration ; ne pas réintroduire de racine générique sans consommateur.
5. **Preuve par tests d'intégration de configuration.** Pour les politiques Scheduler lorsqu'elles seront raccordées, modifier les valeurs dans une configuration temporaire, exécuter le consommateur existant et vérifier le comportement ou la transition SQL. Les tests de parsing ne suffisent pas à prouver l'application runtime.

## 10. Règles à préserver pendant le raccordement

- Les cinq fichiers INI runtime restent la frontière de configuration ; pas de sixième fichier et pas de relecture d'INI par les composants.
- Python charge la configuration au point d'entrée ; OpenRC ne charge aucun INI.
- Les variables d'environnement restent réservées aux secrets externes et au bootstrap minimal du processus.
- Scheduler B reste l'unique autorité d'admission, de sélection et d'orchestration ; EventBus et Registry restent ceux du Scheduler.
- PostgreSQL reste l'autorité durable ; Qdrant est une projection/rappel reconstructible ; OpenVINO/E5 produit les vecteurs à identité de modèle explicite.
- Aucune fabrique vide, aucun provider fictif et aucune configuration seulement décorative ne sont présentés comme opérationnels.
- `config/love_installed_runtime.ini` est le fichier central du runtime Love installé, chargé avec les quatre autres fichiers INI.

## Complément — audit des variables dans les sources

La matrice des paramètres INI est complétée par
[APPLICATION_SOURCE_VARIABLE_USAGE_AUDIT_0295.md](APPLICATION_SOURCE_VARIABLE_USAGE_AUDIT_0295.md),
qui inspecte les accès aux variables d'environnement, les chemins codés en dur,
les héritages de sous-processus et les anciens lecteurs de configuration dans
les sources Python et les lanceurs OpenRC. Cet audit distingue les secrets et
le bootstrap système des paramètres fonctionnels qui doivent rejoindre les
cinq INI.

## 11. Sources de code de référence

- [ApplicationConfiguration et chargement des cinq INI](../../src/context/application_configuration_0293.py)
- [Validation des paramètres Scheduler](../../src/context/scheduler_runtime_configuration_0287.py)
- [Configuration manuelle PostgreSQL/Qdrant/OpenVINO](../../src/context/love_manual_runtime_configuration_0287.py)
- [Fabrique runtime installée](../../src/context/love_installed_runtime_factory_0287.py)
- [Composants de laboratoire ConfigObj](../../src/context/configured_laboratory_component_0289.py)
- [Composition canonique Scheduler B](../../src/context/autonomous_scheduler_openrc_service_0289.py)
- [Runner OpenRC canonique](../../tools/run_autonomous_scheduler_openrc_0289.py)
- [Runner Love OpenRC secondaire](../../tools/run_github_research_love_openrc_scheduler_0287.py)
- [Configuration Project Push Frame](../../src/context/github_project_push_frame_config.py)
- [Configuration de fetch des artefacts](../../src/context/github_artifact_server_fetch_config.py)
- [Composition durable Love — contrôle de execution_components](../../src/context/github_research_love_externally_managed_durable_component_composition_0287.py)


## Complément — changements de câblage et état après corrections

Cette matrice reste le relevé exhaustif initial du commit
`08c15070580169213284c3d0830f85edb966f6a5`. Les corrections ultérieures
ont changé plusieurs statuts :

| Sujet | État corrigé |
|---|---|
| Readiness PostgreSQL | Mot de passe issu de `love_installed_runtime.ini` ; le sous-processus `psql` ne reçoit `PGPASSWORD` que si le champ de config est rempli. L'environnement ambiant ne peut plus écraser la valeur centrale. |
| Outils Love/Qdrant/seed | Chargent ApplicationConfiguration et utilisent `manual_runtime_settings`, plus l'ancien fichier INI privé. |
| Fetch des pièces jointes | Charge paths et token_env depuis les cinq fichiers centraux. |
| ControlFS | `paths.controlfs_root` est injecté dans le handler du Scheduler B ; un chemin relatif est ancré sur `paths.repository_root`, comme les autres chemins du runner OpenRC ; pas de variable d'environnement runtime. |
| E5 | Le chemin modèle est obligatoire dans les objets de profil/runtime et injecté depuis paths.ini par les outils raccordés. |
| ProjectV2 installer | Les autorisations de mutation sont des options CLI explicites, le token reste un secret d'environnement. |
| Exécution Copilot orientation/refinement/plan | `paths.copilot_executable` configure l'exécutable et `github_copilot_cli.runtime.timeout_seconds` le délai ; options CLI explicites disponibles pour override. |

Ces corrections éliminent les variables non secrètes et les anciens lecteurs
cités dans la baseline, mais ne résolvent pas à elles seules les gaps de
composition documentés plus haut : politique retry/fairness/admission de
scheduler.ini encore partiellement non appliquée au Scheduler B, catalogue
language_models.ini non entièrement consommé par le runtime manuel, et
`github_research_love_service.factories.execution_components` toujours vide.


## Revalidation du 19 décembre 2026 — photographie historique supersédée

Cette revalidation décrivait le mapping intermédiaire `components.ini` absorbé
dans `config.ini`. Cette bascule a été annulée : les paramètres des composants
et laboratoires restent dans `components.ini`, le runtime Love installé est
dans `love_installed_runtime.ini`, et le chargeur central lit cinq fichiers.
Les références de cette ancienne photographie ne doivent pas guider de
nouveaux consommateurs ; la section 13 décrit l'organisation actuelle.

## Raccordement effectif du catalogue E5 — 19 décembre 2026

Le chargeur applicatif sélectionne désormais l'entrée de `language_models.ini [models]` dont le champ `ref` correspond à `love_installed_runtime.ini [love_installed_runtime][embedding].model_ref`. L'entrée sélectionnée est transmise à `load_manual_installed_runtime_settings()`.

Les champs actifs et les invariants de ce catalogue sont tous explicitement traités :

| Clé de `language_models.ini` | Traitement effectif |
|---|---|
| `ref` | Sélection de l'entrée par `application_configuration_0293.py` à partir de `model_ref`. |
| `backend` | Transmission/validation : OpenVINO est exigé pour cette composition installée. |
| `task`, `tokenizer` | Vérification des identités `embedding` et `transformers.multilingual-e5-small`. |
| `device` | Transmis aux `OpenVINORuntimeSettings`. |
| `candidate_devices` | Le device sélectionné doit appartenir à la liste déclarée ; disponibilité vérifiée ensuite par readiness. |
| `dimension` | Propagée aux paramètres OpenVINO, Qdrant et à la factory. |
| `normalized`, `pooling`, `qdrant_distance` | Validés comme invariants `true`, `mean` et `cosine` de cette composition E5 ; toute divergence est rejetée. |
| `query_prefix`, `passage_prefix` | Transmis aux paramètres OpenVINO du runtime manuel. |

Les tests vérifient la propagation du device et de la dimension, ainsi que le
rejet d'une valeur de pooling divergente. Les invariants ne sont pas présentés
comme des paramètres dynamiques du pipeline : le profil Python reste
responsable de leur implémentation effective.

### Validation des invariants du catalogue E5

Le runtime manuel valide maintenant explicitement les champs du catalogue qui décrivent le contrat fixe de cette installation :

- `task = embedding` ;
- `tokenizer = transformers.multilingual-e5-small` ;
- `normalized = true` ;
- `pooling = mean` ;
- `qdrant_distance = cosine`.

Ces valeurs ne sont pas des options libres de cette composition E5 : une valeur divergente est rejetée au chargement au lieu d'être silencieusement ignorée. `candidate_devices` est également contrôlé : le périphérique sélectionné doit appartenir à la liste déclarée. Cette vérification ne prouve pas que le périphérique est présent ou utilisable sur la machine ; cette disponibilité relève du readiness OpenVINO.

Le test de configuration remplace `pooling = mean` par `pooling = cls` dans une copie temporaire et vérifie le rejet. Le catalogue ne contient donc plus de paramètres restants qui seraient acceptés sans effet dans ce parcours E5 installé.


## Décision de migration publiée avant correction — historique supersédé

La révision intermédiaire du 19 décembre 2026 avait renommé
`components.ini` en `config.ini` et présenté quatre fichiers runtime. Cette
organisation était incorrecte et n'est plus celle du code courant. Le nom
`components.ini` reste réservé aux composants et laboratoires ; la configuration
Love installée est désormais fournie par `config/love_installed_runtime.ini`.
La disposition et les mappings actuels sont spécifiés en section 13.

## Revalidation des lecteurs après migration finale — 19 décembre 2026

La relecture ciblée des points d'entrée et des modules de configuration confirme
la séparation suivante :

| Source | Mode de lecture | Rôle / constat |
|---|---|---|
| `application_configuration_0293.py` | Charge ConfigObj pour `components.ini`, `love_installed_runtime.ini`, `language_models.ini` et `paths.ini` ; délègue `scheduler.ini` au parseur spécialisé avec son chemin explicite. | Seul point d'assemblage de `ApplicationConfiguration`; les cinq fichiers sont sélectionnés sous le même `config_root`. |
| `scheduler_runtime_configuration_0287.py` | Parse ConfigObj à partir du chemin reçu. | Parseur spécialisé appelé par le chargeur central ; son chemin par défaut sert uniquement aux appels autonomes/tests, pas à une seconde composition du Scheduler. |
| `configured_laboratory_component_0289.py` | Reçoit un mapping de laboratoire. | Le composant ne lit pas le fichier : le constructeur de composants reçoit la section déjà chargée par le main Python. |
| `github_artifact_server_fetch_config.py` | Reçoit deux mappings de configuration et de chemins. | Construit et valide le contrat ; aucun accès disque ni parseur INI dans ce module. |
| `github_project_push_frame_config.py` | Reçoit deux mappings de configuration et de chemins. | Construit et valide le contrat ; aucun accès disque ni parseur INI dans ce module. |
| Runners Scheduler, GitHub, ProjectV2, Love et E5 réinspectés | Appellent `load_application_configuration()`, puis lisent les groupes `components`, `scheduler`, `language_models` et `paths`. | Les chemins de fichiers ne sont pas reconstruits par ces consommateurs ; les sous-processus reçoivent le `config_root` explicite lorsqu'ils en ont besoin. |

Le runner OpenRC ne charge aucun INI : son point d'entrée Python charge les **cinq** fichiers globaux.

Le builder `build_github_project_v2_change_handoffs_0272.py` est également
raccordé : il appelle `load_application_configuration()`, lit
`components[github_project_v2_query_only][change_handoff]` et
`paths[github_project_v2_query_only]`, puis écrit son rapport au chemin
`handoff_report_path`. Il ne lit plus le fichier d'exemple
`config/github_project_v2_query_only.example.ini` et n'utilise plus
`ConfigParser`. Son test CLI copie les cinq INI dans un répertoire
temporaire et modifie uniquement les chemins nécessaires avec ConfigObj.

Le terme « ConfigObj-style » dans les contrats GitHub désigne la structure
des mappings imbriqués ; ces modules ne constituent pas des lecteurs
supplémentaires. Les exemples historiques sous `doc/examples/` et
`pytest.ini` ne sont pas des configurations runtime. Aucun consommateur du
fichier privé `.var/config/love_installed_runtime.ini` n'est réintroduit.

Cette revalidation porte sur les chargeurs et runners explicitement listés
ci-dessus ; elle ne transforme pas les clés déclaratives sans consommateur
signalées dans les matrices en paramètres runtime actifs.

### Consommateurs INI historiques des phases 0241–0244

Les outils `run_prod_server_ini_validation_0241.py`,
`run_prod_server_component_registry_0242.py`,
`run_prod_server_scheduler_eventbus_bootstrap_readiness_0243.py` et
`run_prod_server_openrc_launcher_surface_0244.py` opèrent encore sur
`doc/examples/autodoc_prod_server_initial_0241.ini`. Le lecteur centralisé
`prod_server_ini_validation_0241.load_ini()` ouvre cet exemple avec ConfigObj ;
les phases 0242–0244 réutilisent indirectement ce même parseur/registre.

Il s'agit d'une validation documentaire et historique de l'ancien contrat de
serveur, pas d'un consommateur des cinq INI runtime. Ces commandes ne sont
appelées ni par `load_application_configuration()` ni par le runner OpenRC
canonique. Leur option `--config` pointe explicitement vers l'exemple historique
et ne doit pas être redirigée vers `components.ini` : les schémas ne sont pas
équivalents. Le second exemple E5 sous `doc/examples/` est également
historique et n'est pas chargé au runtime.

## Contrôle complémentaire des consommateurs — photographie historique supersédée

Le contrôle de l'arbre effectué après la migration intermédiaire à quatre
fichiers décrivait `config.ini` comme fichier des composants. Cette photographie
n'est plus valable : le répertoire `config/` contient maintenant exactement
`components.ini`, `love_installed_runtime.ini`, `scheduler.ini`,
`language_models.ini` et `paths.ini`. Les composants et laboratoires ont
`components.ini` pour provenance ; le runtime Love installé a
`love_installed_runtime.ini`. Les exemples sous `doc/examples/` et
`pytest.ini` restent hors du chargement applicatif.


## Correction du binding Love après validation locale — 19 décembre 2026

La première exécution de la tranche de tests après migration a révélé deux
écarts complémentaires dans les consommateurs Love :

- `InstalledRuntimeFactorySettings` passait `evidence.refs` par le helper
  scalaire `_required()`, qui convertissait une liste ConfigObj en sa
  représentation textuelle. Le chargeur traite maintenant séparément les
  listes/tuples ConfigObj et les chaînes délimitées, déduplique en conservant
  l'ordre, et refuse une liste vide. Un test charge également les quatre
  fichiers réels et vérifie les quatre références de preuve.
- `publish_love_final_deliverable_0287.py` accédait encore à l'ancien champ
  `ApplicationConfiguration.config`. Le publisher lit maintenant
  `ApplicationConfiguration.components`, comme les autres outils de cette
  chaîne.

Le runner de closed-loop vérifie désormais la présence d'une fabrique runtime
avant les autres paramètres opératoires et convertit le numéro ProjectV2 en
entier strictement positif. Un override CLI nul ou négatif est rejeté ; il ne
retombe pas sur la valeur centrale. Les fixtures utilisent le champ
`components` réel de l'objet applicatif. La règle de composition vérifie
explicitement que `github_research_love_service.factories.execution_components`
reste vide : le parcours secondaire reste bloqué plutôt que de présenter un
provider hypothétique comme opérationnel.

Le test de contrat PostgreSQL vérifie que `love_installed_runtime.ini` porte une valeur
`password` strictement vide ; aucun secret n'est introduit dans le dépôt.
Après récupération de `f47abcf3`, la suite ciblée a réussi avec
**76 passed**. Ruff a ensuite signalé deux imports à réorganiser (`I001`)
et deux shebangs sur des outils dont le mode Git était `100644` (`EXE001`).
Les deux commandes CLI sont maintenant versionnées en mode `100755`. Pour
éviter que l'import central du publisher ne perturbe l'ordre du bloc supérieur,
`load_application_configuration` est maintenant importé dans `main()`, comme
dans le runner voisin. La validation Ruff/pytest de cette dernière correction
reste à effectuer après récupération.

Le bloc d'import supérieur du publisher est situé après l'ajout dynamique de
`src/` à `sys.path` pour rendre les modules `context` importables depuis le script.
Ruff `I001` est supprimé uniquement sur ce bloc, par annotation locale ; aucun
contrôle global d'import n'est désactivé. La relance locale doit confirmer ce choix.

## Régression résiduelle Copilot découverte lors du suivi des consommateurs — 19 décembre 2026

Le publisher `tools/publish_readable_copilot_advisory_v2_0287.py` conservait
un accès isolé à `application_configuration.config`, malgré la migration des
runners voisins. Cet accès a été remplacé par
`application_configuration.components` pour les groupes
`github_project_v2_query_only` et
`github_actions_artifact_copilot_cycle`. Le message de verrouillage fait
maintenant référence au fichier concerné : `components.ini` pour les composants. Une règle statique vérifie l'usage de
`.components` et interdit `.config`. La tranche de tests et Ruff doit encore
être exécutée localement.


## Raccordement complémentaire des runners E5/Qdrant 0261–0262 — 19 décembre 2026

Les deux outils de la chaîne de smoke « SQL local → E5 → Qdrant » utilisent
maintenant le chargeur central au démarrage :

| Runner | Valeurs fonctionnelles | Overrides opérateur | Limite conservée |
|---|---|---|---|
| `run_scheduler_managed_sql_ref_openvino_embedding_0261.py` | `paths.love_installed_runtime.openvino_model_dir` et le `device` de l'entrée sélectionnée dans `language_models.ini`. | `--model-dir`, `--device` et `--config-root`. | `--db-path` reste un chemin SQLite local propre à ce smoke, pas la base PostgreSQL d'autorité. |
| `run_scheduler_managed_embedding_qdrant_projection_0262.py` | URL, délai, port gRPC, nom `api_key_env`, alias de collection et dimension issus de `manual_runtime_settings.qdrant`. | Les options Qdrant existantes restent prioritaires lorsqu'elles sont fournies, et `--config-root` sélectionne les cinq INI. | Ce runner est un adaptateur historique mono-vecteur ; il refuse la collection physique/alias configurée lorsque le profil courant déclare des vecteurs nommés. Une collection mono-vecteur séparée doit être fournie explicitement pour son exécution live. |

La valeur de la clé API n'est jamais chargée depuis un INI : seul le nom de
variable `api_key_env` provient de `love_installed_runtime.ini`, puis le secret est lu
dans l'environnement au moment d'une exécution live. Cette lecture est une
frontière de secret, pas une seconde source de configuration.

Ces deux runners restent des outils bornés autour d'un store SQLite local ;
leur raccordement ConfigObj ne les transforme pas en composition du Scheduler B,
ni en preuve que le chemin Qdrant hybride dense/sparse est opérationnel.


## Extension du suivi aux runners Qdrant 0263, 0283 et vectoriels 0140–0161 — 19 décembre 2026

| Consommateur | Paramètres fournis par les INI | Paramètres conservés hors runtime |
|---|---|---|
| `run_scheduler_managed_qdrant_recall_sql_rehydrate_0263.py` | URL, timeout, port gRPC, nom de variable API key, alias de collection et dimension depuis `manual_runtime_settings.qdrant`. | SQLite de smoke et namespace local ; le mode live refuse la collection configurée à vecteurs nommés, car cet exécuteur legacy attend un vecteur non nommé. |
| `run_qdrant_real_binding_0283.py` | URL, timeout, port gRPC, nom API key, dimension et distance depuis le runtime ConfigObj. | La cible par défaut reste `autodoc_context_embeddings`, seule collection admise par sa politique partagée mono-vecteur ; `--collection` reste un override explicite. Une cible physique/alias named-vectors du runtime est refusée en live. Les budgets et plafonds restent des options CLI. |
| `run_qdrant_real_closed_loop_smoke_0283.py` | Endpoint/timeout/port/secret-name/dimension/distance Qdrant, plus répertoire modèle et périphérique OpenVINO. | La cible par défaut est `autodoc_context_embeddings`, autorisée par le contrat mono-vecteur 0283 ; les overrides CLI restent possibles, mais toute cible physique/alias named-vectors du runtime est refusée à l'exécution. |
| `run_scheduler_vector_indexing_smoke.py`, `run_local_vector_indexing_live_smoke.py`, `run_local_artifact_vector_indexing_runner.py` | Endpoint Qdrant et dimension ; le modèle E5 reste fourni par le chemin configuré. | Les collections de smoke `autodoc_smoke_e5_384`, le SQL ref, les références de route et les chemins d'artefacts restent des entrées/fixtures de l'opérateur. |
| `run_qdrant_projection_live_smoke.py` | Endpoint et dimension Qdrant chargés par Python depuis ConfigObj. | La collection dédiée au smoke reste explicite, et ce chemin REST historique n'est pas le consommateur de la collection nommée hybride. |
| `run_qdrant_live_recall_sql_rehydrate_smoke.py` (0161) | Endpoint, timeout et nom de variable API key depuis le runtime ConfigObj. Le secret réel est lu au moment de la requête via ce nom. | Collection de smoke `autodoc_smoke_e5_384`, vecteur et SQL local restent dédiés à l'exercice historique 0161. |

Le raccordement des valeurs par défaut ne transforme aucun de ces outils opérateur
en composant du Scheduler B. Les options CLI explicitement passées restent des
overrides ponctuels ; les collections de test ne sont pas remplacées par
l'alias de production. Les chemins live mono-vecteur refusent les collections
du profil named-vectors au lieu de déclarer compatible un schéma qu'ils ne
savent pas inspecter.

Le secret Qdrant suit une frontière commune : `api_key_env` est une donnée
de configuration ; la valeur du secret reste dans l'environnement externe,
n'est ni parsée depuis un INI, ni sérialisée dans les rapports.


## PostgreSQL et Scheduler B : provenance et effet réel des paramètres — 19 décembre 2026

### PostgreSQL

Le point d'entrée `run_autonomous_scheduler_openrc_0289.py` charge les cinq INI une seule fois. `ApplicationConfiguration.manual_runtime_settings.postgresql` construit ensuite le contrat PostgreSQL à partir de `love_installed_runtime.ini [love_installed_runtime][[postgresql]]` : hôte, port, base, utilisateur, mot de passe, mode SSL, schéma et délai de connexion. Le binding `open_love_postgresql_authority()` transmet ces champs au connecteur psycopg ; le mot de passe n'est pas inclus dans le reçu public.

L'outil `install_postgresql_schema_0287.py` appelait encore directement l'ancien constructeur de paramètres avec une seule option `--config`. Ce contrat était incompatible avec la nouvelle signature qui requiert les mappings ConfigObj `love_installed_runtime.ini` et `paths.ini`. Il passe maintenant par `load_application_configuration(--config-root)` et transmet `manual_runtime_settings` à l'installateur. Un test unitaire injecte le chargeur et l'installateur ; aucune connexion PostgreSQL réelle n'est ouverte par ce test.

`run_prod_server_postgresql_schema_readiness_0245.py` reste un outil historique de qualification d'exemples serveur avec deux fichiers INI dédiés ; il ne participe pas au démarrage du runtime installé. `introspect_postgresql_readonly.sh` est une sonde hôte en lecture seule : elle utilise l'état OpenRC et des variables de diagnostic shell avec valeurs par défaut, sans parser les INI applicatifs. OpenRC ne charge toujours aucun INI.

### Scheduler B : distinction entre paramètres chargés et paramètres actifs

`scheduler.ini` est chargé et validé par `load_scheduler_runtime_settings()`. Dans la composition actuellement vérifiée, `build_autonomous_scheduler()` transmet effectivement `poll_interval_seconds` à `Scheduler(context_interval=...)`. En revanche, la construction actuelle du Scheduler B ne reçoit pas `max_task_steps`, `max_admissions_per_cycle`, `retry_policy`, `fairness_policy`, `resource_mode` ni `require_resource_inventory` ; ces valeurs sont validées et exposées par `SchedulerRuntimeSettings`, mais leur effet dans la boucle/cycle d'admission n'est pas établi par le constructeur et les appels contrôlés. Elles ne doivent donc pas être présentées comme des contrôles actifs de production.

La prochaine tranche Scheduler doit d'abord tracer l'appelant réel du moteur d'admission et ses points de décision, puis relier uniquement les champs qu'il consomme déjà. Si aucun chemin d'exécution n'existe, ces champs resteront identifiés comme paramètres préparatoires plutôt que d'ajouter un nouveau moteur ou une couche parallèle.


## 12. Revalidation à quatre fichiers — état historique supersédé

Cette note décrivait l'organisation intermédiaire publiée avant la correction
du 19 décembre 2026. Elle n'est plus applicable : `config/config.ini` a été
supprimé, `components.ini` est conservé comme fichier des composants et
`love_installed_runtime.ini` est maintenant chargé séparément depuis
`config/`. La disposition courante et les mappings sont définis dans la
section 13 ci-dessous.

## 13. Correction de la séparation des cinq fichiers — 19 décembre 2026

La disposition actuelle comporte exactement cinq INI runtime sous `config/` :

| Fichier | Responsabilité | Mapping fourni |
|---|---|---|
| `components.ini` | Déclarations des neuf laboratoires et paramètres des composants/services GitHub, Git Exchange, Copilot, observabilité et service Love secondaire. | `ApplicationConfiguration.components` |
| `love_installed_runtime.ini` | Configuration du runtime Love installé : provider, runtime, scheduler, SQL, projection, embedding, PostgreSQL, Qdrant et références de preuve. | `ApplicationConfiguration.love_installed_runtime` |
| `scheduler.ini` | Paramètres et politiques du Scheduler B. | `ApplicationConfiguration.scheduler` |
| `language_models.ini` | Catalogue des modèles et invariants E5. | `ApplicationConfiguration.language_models` |
| `paths.ini` | Racines et chemins physiques. | `ApplicationConfiguration.paths` |

`config/config.ini` n'existe plus. Le fichier des composants n'a pas été
renommé : `components.ini` reste son nom stable. Le mapping Love n'est pas
fusionné dans `components` ; il est transmis séparément à
`load_manual_installed_runtime_settings()` et
`load_installed_runtime_factory_settings()`. La factory reçoit toujours le
mapping des services depuis `components.ini`, notamment
`[github_research_love_service]`, sans dupliquer cette section dans le fichier
runtime Love.

Le chargeur lit les cinq fichiers avec le même `config_root`. Le
`components_digest` est le SHA-256 de `components.ini` uniquement ;
`configuration_digest` agrège les cinq noms de fichiers et leurs octets.
Les tests de configuration copient les cinq fichiers dans leurs répertoires
temporaires. Les chemins de provenance des laboratoires et du service GitHub
artifact sont `components.ini`, tandis que les settings/factory Love portent
`love_installed_runtime.ini`.

Le mot de passe PostgreSQL et les valeurs de clé API restent vides dans le
fichier versionné. Ce fichier ne contient aucun secret actif ; les identifiants
réels restent fournis par les mécanismes locaux prévus. La configuration Love
n'est pas conservée sous `.var/config/` : sa place canonique est
`config/love_installed_runtime.ini`.


## 14. Format des sections du runtime Love — 19 décembre 2026

Le fichier `love_installed_runtime.ini` utilise directement ses sections
ConfigObj racines : `[provider]`, `[runtime]`, `[manual_runtime]`,
`[scheduler]`, `[sql]`, `[projection]`, `[embedding]`, `[postgresql]`,
`[qdrant]` et `[evidence]`. La propriété
`ApplicationConfiguration.love_installed_runtime` expose ce mapping sans
section enveloppe supplémentaire. Le chargeur continue d'accepter la forme
transitoire qui plaçait ces sections sous `[love_installed_runtime]`, puis
normalise les deux formats avant de transmettre le mapping aux consommateurs.

Le chemin par défaut de provenance des laboratoires est
`config/components.ini`. Les routes nouvellement allouées sont metadata-only ;
les tests de cycle de vie ne doivent donc plus exiger l'existence de répertoires
mmap pour les générations courantes.
