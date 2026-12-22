# Audit de câblage du spécialiste SDF — 0297

## 1. Périmètre et méthode

Audit statique des sources et contrats de la branche `docs/unification-027x`, poursuivi le 20 décembre 2026. Le plan de développement associé est [SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md](../../architecture/SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md). Aucun code runtime n'a été modifié dans cette passe et aucun test runtime n'est déclaré exécuté. L'audit distingue les mécanismes génériques déjà disponibles de leur raccordement effectif au spécialiste SDF.

Sources principales relues :
- `src/contracts/sdf_specialist.py`
- `src/experts/sdf_research_specialist.py`
- `tests/test_sdf_research_specialist.py`
- `src/context/autonomous_scheduler_openrc_service_0289.py`
- `src/context/github_research_scheduler_command_0287.py`
- `src/context/github_research_love_intake_persistence_0287.py`
- `src/context/github_research_love_canonical_ready_task_binding_0287.py`
- `src/context/github_research_love_transactional_step_runner_0287.py`
- `src/context/github_research_love_grouped_specialist_pipeline_0287.py`
- `src/context/github_research_love_grouped_publication_closure_0287.py`
- `src/context/configured_laboratory_component_0289.py`
- `src/context/scheduler_laboratory_visit_binding_0274.py`
- `src/context/specialist_laboratory_message_v2_0287.py`
- `src/context/specialist_laboratory_request_codec_0289.py`
- `src/context/native_love_laboratory_first_specialist_0287.py`
- `src/context/native_love_laboratory_second_specialist_0287.py`
- `src/context/native_love_laboratory_scheduler_binding_0287.py`
- `src/context/native_love_laboratory_collaboration_scheduler_binding_0287.py`
- `src/context/specialist_multitask_model_0287.py`
- `src/context/context_revision_sql_authority_0287.py`
- `src/context/love_postgresql_authority_component_0287.py`
- `src/context/love_postgresql_authority_binding_0287.py`
- `src/context/postgresql_cell_client_0287.py`
- `src/inference/llm_specialist_adapter.py`
- `src/inference/model_profile.py`
- `src/inference/openvino_backend.py`
- `src/inference/openvino_factory.py`
- `src/inference/openvino_runtime.py`
- `src/inference/registry.py`
- `tests/runtime/test_llm_specialist_adapter.py`
- `doc/history/architecture/LLM_SPECIALIST_ADAPTER_0120.md`
- `src/contracts/copilot_scientific_framing.py`
- `src/kernel/scheduler.py`
- `src/kernel/scheduler_handler_contract.py`
- `src/kernel/scheduler_handler_catalog.py`
- `src/kernel/scheduler_handler_instance_lifecycle.py`
- `src/kernel/scheduler_task_admission.py`
- `src/kernel/scheduler_handler_execution.py`
- `config/components.ini`
- `config/love_installed_runtime.ini`
- `config/scheduler.ini`
- `config/language_models.ini`

## 2. Conclusion synthétique

Le moteur SDF et ses contrats sont présents, mais aucun `SDFResearchGateway` de production ni aucune composition SDF n'ont été identifiés dans le chemin Scheduler B audité. Les fournisseurs de consultation, le moteur d'évaluation/génération, le point d'invocation pré-admission et la persistance métier SDF restent à raccorder.

Le dépôt possède déjà des briques réutilisables : commandes de recherche typées et autorisées, contrats de messages spécialistes, transport cellulaire, catalogue de handlers, runner transactionnel, client PostgreSQL cellulaire et primitives SQL génériques. Le travail restant est une adaptation SDF explicite et vérifiable. Il ne justifie ni un deuxième Scheduler, ni un bus, une queue, un store ou une connexion SQL parallèles.

Une correction importante de séquencement ressort de l'audit : `SDFSearchReport` est documenté comme le résultat d'une recherche **pré-admission**. Le runner transactionnel READY courant exige au contraire une tâche déjà sélectionnée, déjà admise et réservée. Ce runner ne constitue donc pas le point d'appel SDF. Il faut identifier un point d'invocation pré-admission appartenant à Scheduler B, sans contourner ses décisions.

## 3. Matrice source → port → preuve

| Frontière SDF | Code réellement présent | État observé | Manque précis |
|---|---|---|---|
| Contrats SDF | `SDFPlanCandidate`, `SDFMetricScore`, `SDFCandidateAssessment`, `SDFConsultation`, `SDFSearchBudget`, `SDFSearchReport` | Présents | Les dataclasses SDF n'exposent pas de sérialisation canonique complète `to_mapping/from_mapping` |
| Plans spécialistes imbriqués | `SpecialistTaskPlan`, `SpecialistTaskRequest`, dépendances et bindings | Contrats et `to_mapping()` présents | Il faut définir leur représentation canonique imbriquée dans les objets SDF |
| Moteur d'exploration | `SDFResearchSpecialist.analyze()`, budgets, validation des réponses, frontière de Pareto | Présent et testé unitairement | L'exploration conserve candidats, assessments et consultations dans des collections mémoire ; aucun checkpoint durable ni reprise SDF n'est fourni |
| Gateway | `SDFResearchGateway` avec `consult/assess/propose_variants` | Protocole seulement | Aucune implémentation concrète trouvée dans l'arbre source audité |
| Tests SDF | `tests/test_sdf_research_specialist.py` | Trois tests unitaires avec gateway privé de test | Aucun test d'adaptation cellulaire, de composition SDF, de persistance/readback ou de cycle réel |
| Entrée de recherche | `GitHubResearchSchedulerCommand` porte une autorisation typée, le `work_package_ref`, les refs de contexte et les trois refs de preuve de l'intake | Contrat et builder présents | Aucun adaptateur audité ne construit le `SDFPlanCandidate` racine à partir de cette commande et du paquet durable |
| Proposition Git Exchange | `SCHEDULER_RESEARCH_PROPOSAL` vérifie le rôle, la filiation, le digest et le statut proposal-only | Proposition consultative conservée par le handler du Scheduler | Ce handler conserve la proposition dans `Scheduler.received_research_proposals` en mémoire ; il ne crée ni commande autorisée, ni candidat SDF, ni tâche, ni admission |
| Point d'invocation | `SDFSearchReport` annonce une recherche pré-admission ; le binding READY exige une tâche `READY`, déjà `ADMITTED` et une réservation | Contrats de frontière identifiés | Aucun hook pré-admission SDF propre à Scheduler B n'a été trouvé ; le runner READY actuel est post-admission |
| Composition Scheduler B | `build_autonomous_scheduler()` construit Scheduler, EventBus, Dispatcher, Registry, les composants Love présents et les laboratoires configurés | Bootstrap canonique présent | Aucun SDF, gateway ou handler SDF n'y est composé |
| Catalogue groupé | Le bootstrap Love complet et le binding canonique attendent exactement dix handlers | Invariant explicite du pipeline existant | Ne pas ajouter un onzième handler ni modifier l'invariant pour faire entrer SDF par facilité ; le rôle SDF pré-admission doit être résolu séparément |
| Laboratoires déclarés | `ConfiguredLaboratoryComponent` expose contexte, capacités et probes logiciels | Métadonnées et sondes cellulaires présentes | Le composant reste `load.status=not_connected` et `execution_backend=not_configured` ; il ne réalise pas de visite métier |
| Visites historiques | Bindings laboratoire et Native Love via `Scheduler.emit()`, PolicyEngine, queue et Dispatcher | Chemin événementiel existant | Les reçus sont rendus via `Request.reply` ; ce n'est pas le lancement durable READY/SQL du runner B. Ces bindings ne sont pas un raccourci SDF |
| Messages spécialistes | `SpecialistLaboratoryMessageV2`, conversations, idempotency key, corrélation, route retour, artefacts et provenance | Contrats de messages présents | Le contrat n'est pas à lui seul une route active ; aucun adaptateur SDF ni couple cible/consommateur compatible avec les trois méthodes gateway n'a été identifié |
| Codec spécialiste | `specialist_laboratory_request_codec_0289.py` décode visites, résultats, études Love et tâches spécialistes | Codec de contrats existants | Pas de conversion SDF des opérations `consult`, `assess` et `propose_variants` |
| Fournisseurs natifs | Providers et handlers natifs Love première/deuxième spécialité | Implémentations concrètes pour Love | Ils sont liés aux contrats et au domaine Love ; ils ne sont pas des providers SDF génériques |
| Adaptateurs et runtime IA | `LLMSpecialistAdapter` construit un prompt borné depuis `InferenceContextDraft` et des fragments SQL, puis délègue à `LLMSpecialistExecutor` injecté ; `OpenVINOModelProfile` accepte `generation` ; `RealOpenVINORuntime` exécute des tenseurs bruts fournis dans `InferenceRequest` | Membranes et runtime OpenVINO générique présents | Aucun `LLMSpecialistExecutor` de production n'a été trouvé ; ses tests utilisent `FakeLLMExecutor`. `language_models.ini` ne déclare que E5/embedding. Le runtime OpenVINO brut ne fournit pas à lui seul tokenizer, décodage de génération textuelle ni contrat d'évaluation SDF |
| Persistance générique | `PostgreSqlCellClient.execute()` et les opérations `context.object`, `context.relation`, `context.revision`, `context.artifact` | Primitives SQL/cellulaires présentes sur l'autorité existante | Pas de sérialiseurs SDF, de fonctions métier persist/load/readback, de reçu SDF ou de politique de reprise SDF |
| Transaction de révision | `put_revision()` écrit la révision, ses parents et memberships dans une transaction ; `read_revision_bundle()` relit un bundle | Primitive de filiation/versionnement présente | Les objets/artifacts sont écrits séparément avant la révision ; le protocole SDF doit gérer les écritures partielles et publier sa révision finale comme point de commit vérifiable |
| Artefacts volumineux | `context.artifact.put/get`, CAS et DataHandle/memfd | Transport et stockage de contenu présents | Le SDF doit définir les schémas de contenu, digests, références et liens de provenance qui lui sont propres |
| Projection | E5/Qdrant disponibles pour d'autres flux | Infrastructure réutilisable en projection | Aucune projection SDF n'est requise pour la durabilité du rapport ; PostgreSQL reste l'autorité |
| Composition d'exécution | `GitHubResearchLoveTransactionalStepRunner`, catalogue, factory, lifecycle, executor et commits SQL | Chaîne post-admission présente | Elle consomme une tâche déjà décidée/admissible ; elle ne crée pas le point d'invocation pré-admission SDF |

## 4. Architecture à retenir pour le raccordement

Le trajet d'entrée SDF doit partir d'une commande de recherche typée et autorisée, construite depuis l'intake vérifié, et non de l'événement Copilot brut :

1. Git Exchange et l'intake existants valident la filiation Issue/artifacts, puis persistent le paquet et le corps via le composant PostgreSQL.
2. L'événement `SCHEDULER_RESEARCH_PROPOSAL` reste une proposition non exécutable. Il ne déclenche pas le SDF et ne donne aucun droit de créer une tâche.
3. Le candidat racine devra être dérivé de la `GitHubResearchSchedulerCommand` autorisée et relue, du `research.work_package_ref`, du contexte accepté et des références d'évidence. La corrélation entre proposition source, paquet et commande doit être vérifiée avant construction.
4. Scheduler B doit appeler le SDF dans une phase pré-admission explicitement définie. Le `GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider` ne convient pas : il exige une tâche déjà choisie, admise et réservée.
5. Les consultations devront employer les messages v2 et le transport cellulaire existants, mais seulement après identification de cibles actives et de consommateurs qui acceptent réellement les contrats SDF. Un objet message n'est pas la preuve qu'une route existe.
6. `assess()` et `propose_variants()` devront utiliser un moteur concret configuré et attesté. `LLMSpecialistAdapter` est une membrane réutilisable uniquement si un vrai `LLMSpecialistExecutor` est fourni et adapté aux contrats SDF ; l'exécuteur audité est un protocole, et le test utilise `FakeLLMExecutor`. `OpenVINOModelProfile` sait déclarer une tâche `generation`, mais aucun profil de ce type n'est configuré ; `RealOpenVINORuntime` n'exécute que des entrées brutes et ne constitue pas un pipeline de génération textuelle/évaluation SDF. À défaut de backend complet, le cycle échoue fermé. E5 reste réservé à l'embedding.
7. Le résultat SDF devra être sérialisé canoniquement et persisté comme objets/révisions/relations/artefacts via le même `PostgreSqlCellClient`. Les écritures d'objets et d'artefacts étant distinctes de la transaction de révision, la révision finale doit jouer le rôle de point de commit vérifiable ; un rejeu doit détecter les collisions et réparer ou signaler les écritures partielles sans inventer une atomicité globale.
8. Le readback SQL doit reconstruire le rapport, ses candidats, scores, consultations, plans et preuves ; seule cette relecture vérifiée permet de remettre le résultat au Scheduler B pour décider de la suite.

Aucun nouvel EventBus, Scheduler, Dispatcher, queue, registry, manager, worker SQL, store ou connexion PostgreSQL n'est acceptable.

## 5. Questions techniques encore ouvertes

1. **Adaptation de la commande :** quels champs du paquet de recherche et du contexte accepté construisent exactement le candidat racine, son plan initial, sa profondeur et son parent nul ? Définir les règles de conversion et leurs tests.
2. **Point d'appel pré-admission :** où, dans le cycle d'autorisation/claim de Scheduler B, le SDF est-il invoqué avant la création/admission des tâches ? Le handler de proposition mémoire et le runner READY post-admission ne répondent pas à cette question.
3. **Cibles de consultation :** quels composants réellement actifs acceptent une demande spécialiste v2, quelles capacités exposent-ils et comment leurs réponses sont-elles corrélées/relues ?
4. **Évaluation et variantes :** quel moteur concret produit les scores multidimensionnels et les variantes ? Le dépôt possède `LLMSpecialistAdapter`, un `OpenVINOBackend` et `RealOpenVINORuntime`, mais le premier délègue à un `LLMSpecialistExecutor` injecté non implémenté dans les sources auditées (seul `FakeLLMExecutor` est testé), le profil configuré reste E5/embedding et le runtime OpenVINO expose une inférence brute sans tokenizer/décodage SDF. Aucun backend de production SDF n'est donc établi.
5. **Budgets :** quelles valeurs validées couvrent candidats, profondeur, appels modèle, outils et consultations ? Les fixtures de tests ne sont pas des valeurs de production.
6. **Persistance/reprise :** définir identifiants déterministes, sérialisation, graphe de révisions, reçu, comportement sur écriture partielle et stratégie de reprise du front d'exploration après interruption.
7. **Composition :** confirmer comment la phase SDF pré-admission est composée dans la seule autorité Scheduler B, sans ajouter un onzième handler au bootstrap groupé ni détourner le runner READY.

## 6. Ordre de réalisation

- A1 — figer la commande source autorisée, la filiation et le mapping vers le candidat racine ;
- A2 — identifier le point d'appel pré-admission détenu par Scheduler B ;
- A3 — établir l'inventaire exact des cibles cellulaires et de leurs contrats d'entrée/sortie ;
- A4 — identifier/valider le moteur d'évaluation et de génération de variantes ;
- A5 — définir sérialisation, persist/load, filiation, checkpoint, reçu, readback et rejeu SQL ;
- A6 — écrire les tests de contrat du gateway avec ports cellulaires simulés au niveau test uniquement ;
- A7 — implémenter le gateway sur les composants réels identifiés, sans fallback fictif ;
- A8 — raccorder le seul spécialiste SDF à la phase pré-admission de Scheduler B ;
- A9 — démontrer un cycle bout en bout avec PostgreSQL réel, preuves de cellules et reprise.

Aucun patch runtime ne commence tant que A1 à A5 ne sont pas documentées et validées.

## 7. Statut

- Moteur et contrats SDF : **présents**.
- Test unitaire isolé : **présent** (trois tests dans la suite SDF auditée).
- Commande d'entrée avec autorisation typée : **présente** ; mapping vers candidat SDF : **ouvert**.
- Proposition Copilot : **fonctionnelle comme échange consultatif**, mais non exécutable et non suffisante pour construire seule le candidat.
- Hook d'invocation pré-admission SDF de Scheduler B : **non identifié**.
- Gateway de production et routes de consultation SDF : **absents de l'arbre source audité**.
- Membrane LLM et moteur OpenVINO brut : **présents** ; exécuteur LLM de production, profil de génération configuré et décodage adapté au SDF : **non identifiés**.
- Primitives PostgreSQL génériques : **présentes** ; sérialisation, checkpoint, reçu et readback métier SDF : **absents**.
- Composition et cycle SDF OpenRC : **non démontrés**.
- Échange Copilot de contexte plateforme : **fonctionnel et préservé**, hors reconstruction.

## 8. Suivi A1–A2 — commande, claim et premier graphe — 20 décembre 2026

### 8.1 Chaîne de commande constatée

Le chemin de commande vérifié dans les sources est le suivant :

1. `assemble_ready_run_and_evaluate_research_admissibility()` rassemble le `ready_run`, les trois artefacts request/advisory/manifest, l'assemblage dual-artifact existant et le `CorrelatedResearchWorkPackage`. L'avis Copilot reste explicitement un hint non autoritaire.
2. `build_authorized_scheduler_intake_for_admissible_research()` produit un résultat d'intake autorisé par la politique Scheduler et un `SchedulerRouteRequest`. Cette étape ne crée pas encore la commande SQL.
3. `build_typed_github_research_scheduler_command()` construit la `GitHubResearchSchedulerCommand` avec `SchedulerAuthorization`, repository/Issue/run, `work_package_ref`, `route_candidate_ref`, contexte, preuves, digest d'admissibilité et budgets.
4. `persist_typed_github_research_scheduler_command_0287.py --execute` écrit la commande et son état initial `pending`.
5. Au tick OpenRC, `GitHubResearchLoveExternallyManagedRuntime.run_tick()` appelle `PostgreSqlCellClient.claim_or_resume_active()`, puis transmet le `command_ref` à `SchedulerCanonicalBoundedCycle.run()`.

La commande porte `work_package_ref`, `route_candidate_ref`, la corrélation GitHub, `context_refs`, `evidence_refs` et le digest d'admissibilité. Elle ne contient pas de champ dédié `source_proposal_ref` ni de référence Copilot autonome et explicite. Le candidat racine SDF doit donc être alimenté par une relecture du work package durable et de son manifeste de provenance. Ne pas assimiler par défaut `route_candidate_ref`, `conversation_ref` ou un seul `evidence_ref` à la source SDF.

L'autorisation stockée dans la commande est le résultat typé de la politique d'admissibilité Scheduler. Elle ne provient pas de l'avis Copilot : l'avis reste hint-only, untrusted et non autoritaire.

### 8.2 Point exact du premier snapshot

`SchedulerCanonicalBoundedCycle.run()` charge le snapshot durable au début de son exécution. Il ne crée pas le graphe initial. Le tick runtime revendique/reprend d'abord la commande dans `run_tick()`, puis appelle le cycle.

La frontière d'invocation SDF est donc localisée : **après le claim SQL de la commande et avant l'appel à `SchedulerCanonicalBoundedCycle.run()` / son premier `load_snapshot()`**. Aucun hook ne réalise aujourd'hui cette étape. Il reste à décider si le hook est porté par le tick externe ou par une entrée pré-snapshot du cycle canonique, tout en restant sous la propriété du Scheduler B unique.

Le cycle ne peut pas être appelé avec un graphe absent ; l'insertion initiale doit être faite et relue avant de démarrer la planification/admission. Cela confirme que le runner READY post-admission n'est pas le point d'entrée SDF.

### 8.3 Constructeur de graphe et projecteur générique déjà présents

Deux briques différentes doivent être distinguées :

- `build_github_research_love_task_graph()` construit un graphe fixe de **14 étapes Love**. Il est propre à ce flux et ne constitue pas un graphe SDF générique.
- `project_specialist_plans_to_scheduler_graph()` transforme des `SpecialistTaskPlan` en DAG Scheduler. `SDFPlanCandidate.plans` contient déjà ces objets, de sorte que le type de plan est compatible avec le projecteur.

Le projecteur générique exige toutefois un `ResearchSpecialistPlanBinding` pour chaque plan avec son `laboratory_ref`, un mapping explicite `task_type_ref → capability_ref` et une version de contrat. `validate_specialist_handler_bindings()` doit ensuite trouver exactement un handler actif dans le catalogue et vérifier l'égalité des contrats I/O. Le modèle SDF ne porte pas directement l'association plan/laboratoire, et les providers/catalogues de capacités scientifiques utilisables ne sont pas établis dans le chemin OpenRC audité.

L'exploration SDF peut produire plusieurs candidats Pareto. Le choix du candidat ou de l'ensemble de plans à projeter appartient à Scheduler B. Le spécialiste SDF ne choisit pas à la place du Scheduler et ne déclenche pas l'inscription durable.

Le projecteur et `register_research_specialist_scheduler_graph()` existent et leurs tests couvrent la projection, la validation de catalogue et le readback via un store de test. Dans les 107 fichiers Python source/outils ciblés par la recherche d'appel, aucun appel de production au projecteur/registre n'a été identifié. Il s'agit donc d'une primitive testée, pas d'un raccordement OpenRC démontré.

### 8.4 Inscription initiale via l'autorité cellulaire existante

`DbApiGitHubResearchLovePostgreSqlContinuationStore.put_initial_graph()` existe. La fondation installée le construit à partir de `LovePostgreSqlSharedAdapterPort.build_adapter()` sur la connexion déjà détenue, puis l'attache à `LovePostgreSqlAuthorityBinding.scheduler_continuation_store`. Le composant PostgreSQL utilise cette instance DB-API sous-jacente pour les opérations de continuation.

En revanche, la composition OpenRC expose au runtime un unique `PostgreSqlCellClient` et exige que claim, continuation et transactions utilisent ce même client cellulaire. Celui-ci expose `load_snapshot()` et `commit_promotion()`, mais pas `put_initial_graph()`. `LovePostgreSqlAuthorityComponent` ne possède pas non plus d'opération CELL_MESSAGE correspondante.

Le raccord manquant n'est donc pas une nouvelle connexion ou un autre store : il faut exposer l'opération d'inscription du graphe initial dans le composant PostgreSQL existant, puis ajouter sa méthode typée à `PostgreSqlCellClient`. Le composant délègue à son store de continuation DB-API déjà construit sur la connexion partagée. Le reçu/readback doit vérifier command_ref, scheduler_ref, graphe, digest et revision initiale avant que le cycle canonique continue.

### 8.5 Matrice de sortie A1–A2

| Élément | État constaté | Suite |
|---|---|---|
| Intake authoritative request + Copilot hint | Présent et vérifié par la chaîne d'assemblage | Préserver le statut hint-only de Copilot |
| Commande typée + politique Scheduler | Présente, persistée en `pending`, puis claim/resume cellulaire | Relire commande et work package au hook pré-admission |
| Mapping vers `SDFPlanCandidate` | Absent | Définir la provenance exacte de `source_proposal_ref`, le plan initial et les preuves |
| Hook pré-admission | Emplacement localisé après claim et avant premier snapshot ; hook absent | L'ajouter dans le tick/cycle canonique, sans nouveau scheduler/handler |
| Projecteur plans → DAG | Présent et testé | Fournir lab bindings, capabilities, versions et catalogue actif |
| Choix Pareto | Résultat SDF peut exposer plusieurs candidats | Décision explicite de Scheduler B |
| Graphe initial SQL | Store DB-API et `put_initial_graph()` présents sur la connexion partagée | Exposer l'opération au même composant/client cellulaire |
| Appel de production au projecteur/registre | Non trouvé dans les sources/outils ciblés | Raccorder après validation de A1–A5 |

Aucun runtime n'a été modifié dans ce suivi. A1 et A2 sont précisés, mais non clôturés : mapping de provenance, hook de tick et opération CELL_MESSAGE de graphe initial restent à concevoir et tester.

## 9. Inventaire A3 — cibles cellulaires effectivement joignables — 20 décembre 2026

### 9.1 Neuf laboratoires configurés : lecture de métadonnées seulement

`build_autonomous_scheduler()` enregistre neuf `ConfiguredLaboratoryComponent` derrière les `ComponentProxy` canoniques :

| Laboratoire | Capacités déclarées |
|---|---|
| `laboratory:drawing` | `drawing.raster`, `drawing.vector`, `drawing.illustration`, `drawing.image-editing`, `drawing.asset-production` |
| `laboratory:mathematics` | `mathematics.symbolic`, `mathematics.numeric`, `mathematics.optimization`, `mathematics.statistics`, `mathematics.probability`, `mathematics.geometry`, `mathematics.solver-comparison` |
| `laboratory:mechanical-analytical` | `mechanics.analytical`, `mechanics.kinematics`, `mechanics.dynamics`, `mechanics.structural-analysis`, `mechanics.mesh-preparation` |
| `laboratory:music` | `music.audio-editing`, `music.daw`, `music.midi`, `music.synthesis`, `music.score-notation`, `music.mastering` |
| `laboratory:physics` | `physics.classical`, `physics.thermodynamics`, `physics.electromagnetism`, `physics.fluid-dynamics`, `physics.particle-transport`, `physics.multiphysics` |
| `laboratory:rendering-production` | `rendering.3d`, `rendering.physically-based`, `rendering.ray-tracing`, `rendering.scientific-visualization`, `rendering.batch-production` |
| `laboratory:schematics` | `schematics.electronic`, `schematics.block-diagram`, `schematics.architecture`, `schematics.graph`, `schematics.technical-documentation` |
| `laboratory:technical-drawing` | `drafting.2d`, `drafting.3d`, `drafting.dimensioning`, `drafting.technical-documentation`, `cad.exchange` |
| `laboratory:video` | `video.editing`, `video.encoding`, `video.transcoding`, `video.compositing`, `video.audio-processing` |

Ces listes sont les valeurs exactes de `config/components.ini`. Les neuf entrées sont déclarées `enabled=true`, mais `ConfiguredLaboratoryComponent` publie `load.status=not_connected`, `active_visits=null`, `queued_visits=null` et `execution_backend=not_configured`. Les probes `shutil.which` / `find_spec` signalent la présence éventuelle d'un exécutable ou module ; ils ne chargent pas un provider et ne lancent aucun logiciel.

Leurs seules requêtes cellulaires métier sont :
- `laboratory.context.request` ;
- `laboratory.capabilities.request` ;
- `laboratory.software.request` ;
- `laboratory.context.update`.

**Usage SDF possible :** lire via le Scheduler l'inventaire déclaré, les probes et la fraîcheur du contexte. **Usage non démontré :** faire exécuter une tâche, demander une recommandation scientifique, obtenir un score ou produire une `SDFConsultation`. Une réponse de métadonnées ne doit pas être convertie en avis expert.

### 9.2 Deux composants spécialistes Love réellement actifs

Les deux composants spécialistes présents dans la composition B sont :
- `component:specialist-love-concept-affect`, capacités de contexte `love.evidence_extraction`, `love.concept_analysis`, `love.affect_mapping`, `analysis.local_synthesis` ;
- `component:specialist-love-relational-dynamics`, capacités `love.relational_dynamics` et `love.source_analysis_validation`.

Ils possèdent de vrais handlers CELL_MESSAGE et exécutent leurs providers natifs Love. Cependant :
- leurs commandes acceptées sont spécifiques au domaine Love et à leurs schémas propres ;
- l'exécution exige `event.source == "scheduler:main"`, `scheduler_admission_status == "admitted"`, une référence de réservation et une référence de tâche Scheduler ;
- leur backend est `stdlib_lexical_v1`, avec `openvino_used=false` ;
- ils ne fournissent aucune opération générique `consult(candidate)` pour le SDF.

Ces composants sont donc des cellules spécialistes exécutables **après admission pour leurs contrats Love**, pas des cibles de consultation SDF pré-admission. Les appeler en contournant la réservation serait contraire à leur contrôle d'accès.

### 9.3 Message spécialiste v2 : contrat, pas transport

`SpecialistLaboratoryMessageV2` décrit les types `demand`, `analysis`, `context_request`, `specialist_request`, `laboratory_request`, `artifact_delivery`, `acknowledgement`, `completion` et `error`, avec conversation, séquence, corrélation, idempotence, route retour, digests, artefacts et provenance.

Le module précise explicitement qu'il est contract-only : il ne crée ni transport, ni route Scheduler, ni commande EventBus, ni écriture durable, ni appel d'inférence. Le codec `specialist_laboratory_request_codec_0289.py` réhydrate des `LaboratoryVisitRequest`, `LaboratoryVisitResult`, `LoveStudyRequest` et `SpecialistTaskRequest` ; il ne fournit pas de codec de message v2 ni d'adaptateur SDF.

### 9.4 Conclusion A3

| Cible | Cellule joignable | Opération constatée | Éligible à `SDFResearchGateway.consult()` aujourd'hui |
|---|---|---|---|
| Neuf laboratoires configurés | Oui | Contexte, capacités, probes, notification de contexte | Non : métadonnées seulement, aucun provider de visite |
| Deux spécialistes Love | Oui | Exécution d'une visite Love après admission Scheduler | Non : schémas Love et admission obligatoire |
| Message spécialiste v2 | Sans destinataire/route générique identifiée | Contrat de conversation et de provenance | Non : aucune infrastructure de transport ou de dispatch dans ce module |

**Conclusion : aucun destinataire cellulaire de production compatible avec `SDFResearchGateway.consult()` n'est identifié à ce jour.** Le SDF pourra lire les métadonnées de laboratoire par la voie cellulaire existante, mais il lui manque encore une capacité de consultation substantielle, avec contrat d'entrée/sortie, méthode, provenance, preuve et mode d'autorisation explicites. Aucun accès direct composant-à-composant et aucune consultation fictive ne sont acceptables.


## 10. Audit A4 — constat initial de sérialisation avant livraison des codecs

Les fichiers `src/contracts/sdf_specialist.py` et `src/experts/sdf_research_specialist.py` ont été relus intégralement. Le tableau ci-dessous restitue le constat initial avant la livraison des codecs A4 ; l'état courant figure dans le complément A4 et l'audit A5 §12.

| Type | Validation de construction | Mapping métier SDF | Lecture/réhydratation SDF |
|---|---|---|---|
| `SDFPlanCandidate` | Présente | Absent | Absente |
| `SDFMetricScore` | Présente | Absent | Absente |
| `SDFCandidateAssessment` | Présente | Absent | Absente |
| `SDFConsultation` | Présente | Absent | Absente |
| `SDFSearchBudget` | Présente | Absent | Absente |
| `SDFSearchReport` | Présente | Absent | Absente |
| `SDFVariantBatch` | Présente | Absent | Absente |
| `SDFResearchResult` | Dataclass de résultat en mémoire | Absent | Absente |

Les plans imbriqués ne doivent pas recevoir un second codec : `SpecialistTaskPlan.to_mapping()` et `specialist_task_plan_from_mapping()` sont disponibles dans `src/context/specialist_multitask_model_0287.py`. La réhydratation SDF devra appeler cette fonction pour chaque plan.

Le `report_ref` de `SDFResearchSpecialist.analyze()` est dérivé de la source, de `started_at` et de `finished_at`. Il identifie l'exécution chronométrée du rapport, pas une opération de rejeu stable. Le rapport n'enregistre pas directement la commande Scheduler, le work package, le digest de l'entrée racine, le budget autorisé ni le dernier checkpoint. Les candidats et réponses gateway fournissent plusieurs références ; le moteur vérifie leur unicité et leur filiation locale, mais ne calcule pas leurs identifiants déterministes.

Le budget porte cinq limites de compteurs. Les constantes maximales de validation des contrats ne représentent pas les valeurs de production. Le rapport persiste uniquement les compteurs consommés et le motif d'arrêt, pas le mapping/version du budget. Les politiques de temps, retry, ressources et coûts demeurent hors contrat et doivent être validées séparément.

**Conclusion A4 — état courant :** les six contrats métier ont leur codec dans `src/contracts/sdf_specialist_codec.py`, tandis que `SDFVariantBatch` et `SDFResearchResult` disposent de leur codec expert distinct dans `src/experts/sdf_research_specialist_codec.py`. Les valeurs imbriquées réutilisent les codecs de `SpecialistTaskPlan` et de `ResearchScientist`. La canonicalisation JSON et le digest des mappings de récupération, ainsi que l'identité et les checkpoints, sont décrits à l'audit A5 §12. Ces codecs ne prouvent pas la durabilité tant que la persistance et le readback ne sont pas raccordés.

## 11. Audit A5 — opérations SQL/CAS et limites de commit

La lecture de `src/context/love_postgresql_authority_component_0287.py`, `src/context/postgresql_cell_client_0287.py` et `src/context/context_revision_sql_authority_0287.py` confirme que toutes les primitives génériques passent déjà par le composant PostgreSQL existant et son client cellulaire.

| Opération | Sémantique vérifiée | Limite pertinente |
|---|---|---|
| `context.object.put/get` | Objet JSON immuable, insertion idempotente et collision sur payload différent | Commit séparé des autres références |
| `context.relation.put/get` | Relation immuable ; une relation liée à une révision exige que celle-ci existe | Écriture séparée après la révision |
| `context.revision.put/get/list` | La révision, ses parents et memberships sont insérés ensemble | N'inclut ni objets préexistants, ni CAS, ni écritures de relation |
| `context.revision.bundle.read` | Révision + membership objets/artifacts + relations et projections lus dans une transaction de lecture | L'exactitude de la cardinalité attendue appartient au consommateur |
| `context.artifact.put/get` | Digest/taille/schéma vérifiés ; octets CAS via memfd puis descripteur SQL | CAS et descripteur ne sont pas un commit atomique |

`ContextRevisionMembership.object_ref` peut référencer soit un objet d'autorité, soit un descripteur d'artefact : le store vérifie les deux possibilités à l'insertion et au readback. Le contenu d'un artefact n'est pas inclus dans le bundle SQL ; le client doit appeler `context.artifact.get`, recevoir le DataHandle et valider à nouveau digest, taille et schéma.

Le chemin `research_scientist_durable_0287.py` fournit un exemple de persistance séquentielle d'objet/révision/relation, de détection de collision immuable et de readback exact. Ce code est spécifique aux contrats scientifique/capabilité/expérience/connaissance ; il ne constitue pas un codec SDF ni une garantie transactionnelle globale.

### 11.1 Point de commit et écritures partielles

Le point de commit SDF doit être une révision append-only créée après que ses objets et descripteurs d'artefacts ont été écrits et vérifiés. Ses memberships énumèrent les références constitutives du checkpoint ou du rapport. La validation finale relit `context.revision.bundle.read` et compare exactement le digest de révision, les memberships et leur état, les objets/artifacts retrouvés, ainsi que les relations exigées par le mapping SDF.

Si un crash survient avant la révision, les objets/descripteurs isolés sont incomplets et ne valent pas rapport publiable. Si le crash survient après la révision mais avant une relation attendue ou la validation finale, le bundle reste incomplet au regard du contrat SDF ; le rejeu répare uniquement les références manquantes avec leurs identifiants déterministes puis refait le readback. Les contenus CAS sans descripteur SQL peuvent subsister comme objets non référencés : ils ne deviennent jamais une preuve de résultat durable.

### 11.2 Front d'exploration et rejeu des appels gateway

Dans `analyze()`, la deque de candidats, les dictionnaires de candidats/évaluations/consultations, les compteurs et le motif d'arrêt restent seulement en RAM. Les contrats et codecs de checkpoint, décrits dans l'audit A5 §12, sérialisent maintenant un front ordonné et des reçus typés ; ils ne sont toutefois pas intégrés à `analyze()`. Il n'existe toujours pas de loader de reprise ni de reçu durable effectivement relu auprès d'un provider pour les opérations `consult()`, `assess()` et `propose_variants()`.

Le contrat de checkpoint livré conserve l'ordre du front, les candidats traités/en attente, les consultations et évaluations, le budget/version, les consommations et les opérations gateway acquittées. Les requêtes gateway disposent maintenant d'une clé contractuelle stable dérivée du cycle de commande, du candidat, de l'opération et de son destinataire ; le consommateur réel doit encore dédupliquer et pouvoir relire le reçu après une perte de réponse. À défaut, l'état d'un appel interrompu est inconnu et ne peut pas être répété sans risque de double consultation ou de double consommation du budget.

Le dernier checkpoint relu constitue le seul point de reprise. Un rapport final doit être un état distinct, créé après épuisement/arrêt autorisé de l'exploration et après readback exact ; ni un checkpoint ni un simple objet `SDFSearchReport` en mémoire ne vaut clôture.

**Conclusion A5 — état courant :** les primitives génériques nécessaires sont disponibles sur le client cellulaire existant ; les contrats d'identité stable, de reçu/idempotence et de checkpoint ordonné/complet, avec canonicalisation et digest, sont maintenant implémentés au niveau contrat. La construction de l'identité reste alimentée par l'appelant : il doit fournir la commande revendiquée, le work package relu, sa référence source exacte et le digest de provenance. Aucun chemin SDF de persistance, manifeste, checkpoint PostgreSQL, readback ou reprise runtime n'est encore implémenté.


## Complément A4 — codecs des résultats experts

Le codec de contrats `src/contracts/sdf_specialist_codec.py` couvre les six dataclasses du module de contrats. Les deux valeurs de l'exécution, `SDFVariantBatch` et `SDFResearchResult`, sont définies dans `src/experts/sdf_research_specialist.py` et disposent maintenant d'un codec distinct : `src/experts/sdf_research_specialist_codec.py`. Les enveloppes sont versionnées (`missipy.research.sdf_variant_batch.v1` et `missipy.research.sdf_research_result.v1`). Le résultat réhydrate le scientifique par `ResearchScientist` et réutilise les codecs des candidats, évaluations, consultations et rapport.

À la clôture de cette tranche A4, avant la tranche A5 documentée ci-dessous, les tests protègent l'égalité après réhydratation, la stabilité du mapping réémis et le rejet d'un schéma ou d'une identité scientifique non canonique. Cette livraison A4 complète la sérialisation des valeurs métier/experts, mais ne fournit pas encore la canonicalisation JSON octet-à-octet, le digest, l'identité de cycle, les clés d'idempotence ou les contrats de checkpoint qui sont ajoutés dans la tranche A5 suivante. Aucun gateway cellulaire ni raccord Scheduler n'est livré.


## 12. Audit A5 — contrats de run et checkpoint ajoutés, persistance non raccordée

Les sources de récupération ajoutées dans cette tranche sont :

- src/contracts/sdf_specialist_recovery.py ;
- src/contracts/sdf_specialist_recovery_codec.py ;
- tests/test_sdf_specialist_codec.py.

### 12.1 Identité déterministe

SDFRunIdentity lie run_ref à scheduler_command_ref, work_package_ref, source_proposal_ref, provenance_root_digest et scientist_ref. Le digest est calculé sur un mapping JSON canonique UTF-8 ; le constructeur exige chaque valeur. Il n'effectue aucune lecture du work package et ne choisit pas lui-même la source : l'intégration devra fournir les champs issus de la commande revendiquée et du work package durable exactement relu. Cela empêche de substituer route_candidate_ref, conversation_ref ou une evidence ref à la proposition source.

Le budget est volontairement exclu de la clé de run, mais son mapping complet et son digest sont obligatoires dans chaque checkpoint. Une reprise avec budget différent ne peut pas se faire en modifiant silencieusement le checkpoint existant : l'identité de séquence reste la même et l'écriture immuable doit détecter la collision.

### 12.2 Reçus et ambiguïté des appels

SDFGatewayOperationReceipt couvre consult, assess et propose_variants. La clé est dérivée du run, du candidat, de l'opération et du destinataire ; la requête, le reçu, le digest de réponse, les résultats et les compteurs sont représentés séparément. Les états prepared, ambiguous et acknowledged distinguent l'intention, l'exécution possiblement envoyée et la réponse prouvée.

Un checkpoint avec un reçu ambiguous expose requires_gateway_receipt_reconciliation. Le runtime devra relire le reçu auprès du destinataire avec la même clé avant de continuer. Si le reçu ne peut être retrouvé ou si le destinataire ne garantit pas l'idempotence, la recherche demeure bloquée : aucun deuxième appel n'est lancé et aucun compteur n'est augmenté par supposition. Cette tranche ne crée encore aucun transport ni lecteur de reçu provider.

### 12.3 Exhaustivité et cohérence du checkpoint

SDFSearchCheckpoint fixe la séquence et la lignée précédente, le ref de révision précédent, la version d'algorithme, le budget/digest, l'étape, l'ordre du front, l'ensemble des candidats, le candidat actif, les candidats terminés, toutes les consultations/évaluations, les reçus et les compteurs. finished exige un rapport final référencé et aucun candidat actif. En cas d'arrêt sur budget, le front ordonné peut conserver des candidats non traités ; seuls les arrêts frontier_exhausted et depth_budget exigent un front vide. Les évaluations et consultations ne peuvent appartenir qu'aux candidats traités ou actifs. Le rapport final reste limité aux candidats effectivement évalués ; les états intermédiaires ne peuvent pas prétendre avoir un rapport final.

Les validations recoupent les quatre ensembles :
- chaque candidat appartient exactement à la file ordonnée, à l'état actif ou à l'ensemble terminé, et chaque variante descend d'un parent déjà traité ou actif ;
- les consultations et évaluations ne peuvent appartenir qu'aux candidats traités ou actifs, et chaque résultat présent possède un reçu gateway acknowledged correspondant ;
- chaque candidat non racine doit être justifié par un reçu acknowledged de propose_variants avec la filiation parent/profondeur exacte ;
- les compteurs enregistrés égalent les compteurs des reçus acknowledged, le nombre de consultations égale les consultations conservées, et les plafonds explicites du budget sont respectés.

Le ref du checkpoint est stable pour une paire run/sequence. Le digest du mapping complet reste calculable par le codec ; l'autorité SQL doit considérer le même ref avec un autre payload comme une collision immuable. Le codec vérifie les champs du niveau courant et l'égalité après réhydratation, et expose l'encodage JSON déterministe ainsi que le SHA-256 du mapping.

### 12.4 Limites et suites

Cette livraison est une tranche de contrats et codecs uniquement. Elle ne modifie pas SDFResearchSpecialist.analyze(), n'écrit aucun objet/révision/artefact, ne relit aucun bundle SQL, ne restaure aucune deque, ne prouve aucun provider gateway et ne touche pas au point d'invocation pré-snapshot du Scheduler B. Le report_ref actuel reste donc non stable entre tentatives jusqu'à l'injection effective de SDFRunIdentity dans le moteur.

La suite immédiate est la persistance/readback exacte de ces checkpoints via les opérations génériques du même composant PostgreSQL et du même PostgreSqlCellClient, y compris les pannes entre CAS, descripteur, objets, manifeste de révision, relations et readback. Le gateway concret et la lecture de reçu restent conditionnés par l'identification d'un destinataire cellulaire actif. Aucune valeur de budget, cadence, timeout, retry, ressource ou coût n'a été ajoutée.
## 13. Première livraison A6 — checkpoint par l'autorité PostgreSQL existante

Le suivi A1 à A6 distingue désormais l'entrée et le hook Scheduler (A1–A2), l'inventaire des destinataires (A3), les codecs métier (A4), les contrats de reprise (A5) et la première persistance SQL du checkpoint (A6).

Le `PostgreSqlCellClient` expose maintenant `put_sdf_checkpoint()` et `get_sdf_checkpoint()`. La sauvegarde encode le checkpoint en JSON canonique, écrit un `ContextAuthorityObject` immuable via `context.object.put`, puis écrit une `ContextRevision` déterministe via `context.revision.put`. Cette révision porte le membership de l'objet et la référence de sa révision précédente ; elle constitue le marqueur de commit du checkpoint. La méthode relit ensuite `context.revision.bundle.read` et compare la révision, l'objet, le corps UTF-8 et le digest avant de retourner un reçu de readback.

La reprise d'une écriture interrompue entre objet et révision peut rejouer exactement le même checkpoint : l'objet est adressé par run/séquence, et l'autorité SQL refuse un payload différent sous la même référence. La lecture revalide le digest brut et le digest canonique puis réhydrate `SDFSearchCheckpoint`, ce qui réexécute les invariants du contrat. Aucune nouvelle connexion, table, classe de store ou opération SQL dédiée n'est ajoutée ; le même composant et le même client cellulaires sont utilisés.

Limites explicites : cette primitive ne raccorde pas encore `SDFResearchSpecialist.analyze()`, ne restaure pas sa deque, ne persiste pas les reçus gateway dans une voie de déduplication provider, et ne prouve pas une transaction atomique globale. Les artefacts lourds, relations complémentaires, scénarios d'écriture partielle, tests PostgreSQL live et hook pré-snapshot restent à traiter. Les deux tests ciblés `test_sdf_checkpoint_persists_reads_back_and_replays_idempotently` et `test_sdf_checkpoint_read_rejects_tampered_sql_object_body` ont été exécutés localement ; la persistance, le rejeu idempotent et le readback exact ont également été confirmés sur PostgreSQL installé.


## 14. Réorientation — espace de travail Python et checkpoints

La décision transversale est désormais documentée dans [WORKSPACE_SERIALIZATION_AND_CONTEXT_FLOW.md](../../architecture/WORKSPACE_SERIALIZATION_AND_CONTEXT_FLOW.md). Le graphe vivant des spécialistes, composants et objets enfants reste en mémoire Python ; PostgreSQL conserve les autorités Scheduler B, les checkpoints cohérents, les reçus d'effets externes et les résultats/provenances durables. Les objets enfants internes peuvent être inclus dans un snapshot racine plutôt que persistés chacun séparément.

À la clôture A6, les codecs A4, les contrats A5 et les méthodes SQL de sauvegarde/relecture étaient présents, mais le moteur `analyze()` ne les consommait pas encore. La validation locale et le test PostgreSQL installé via OpenRC/Scheduler B ont ensuite réussi. A7 a depuis ajouté le reader du dernier checkpoint, la restauration du front et la réconciliation des reçus par ports injectés (§16). Le gateway cellulaire réel et le hook pré-admission Scheduler B restent à raccorder.

Le modèle général de sérialisation des spécialistes en visite et des composants utilisés n'est pas considéré comme présent simplement parce que plusieurs contrats ont `to_mapping()`. L’audit initial doit inventorier les aller-retours codec et les factories runtime ; les étapes suivantes définiront le snapshot racine, les identités d'instance d'intervention et la réinjection des dépendances runtime. Aucun sérialiseur générique d'objets Python ni nouvelle couche de persistance n'est autorisé.

## 15. A6 — contrôle opt-in sur PostgreSQL installé ajouté

Le test
`test_live_sdf_checkpoint_roundtrip_via_openrc_scheduler_b` est maintenant
ajouté à
`tests/context/test_love_postgresql_live_cell_integration_0287.py`.
Il construit la composition canonique par `build_autonomous_scheduler()`,
démarre le service OpenRC de test, utilise le composant PostgreSQL existant
et son `PostgreSqlCellClient`, puis :

1. construit une identité SDF stable ancrée dans une commande, un work package,
   une proposition source et un digest de provenance de test ;
2. construit un candidat racine et un checkpoint minimal, sans appeler de
   gateway ni déclencher d'admission ;
3. écrit le checkpoint par `put_sdf_checkpoint()`, répète exactement la même
   écriture et relit le checkpoint par `get_sdf_checkpoint()` ;
4. compare le reçu de readback et l'objet réhydraté au checkpoint d'origine.

Le test est protégé par le marqueur d'environnement
`AUTODOC_RUN_POSTGRESQL_INTEGRATION=1`, comme les autres tests PostgreSQL
installés. Il ne modifie aucun INI, ne crée aucune connexion SQL parallèle,
n'invoque pas `SDFResearchSpecialist.analyze()` et ne prouve pas encore la
reprise d'un moteur interrompu.



La révision-manifeste ne renseigne pas `producer_specialist_ref` à partir de `scientist_ref` : l'identité `research-scientist:` est distincte de l'identité `specialist:` et aucun binding vérifié n'est supposé. L'identité scientifique reste portée par le checkpoint ; le producteur spécialiste reste absent tant qu'un binding explicite n'est pas établi.
**Statut :** test exécuté localement avec Ruff et pytest, puis validé sur le PostgreSQL installé via OpenRC et Scheduler B. Le round-trip, le rejeu idempotent et le readback exact du checkpoint sont confirmés. A6 est validée pour cette primitive ; elle ne vaut pas encore reprise fonctionnelle du moteur. Le loader,
la restauration de la boucle, les reçus gateway réels, le gateway cellulaire
et le hook pré-admission Scheduler B restent ouverts.


## 16. A7 — moteur reprenable : audit d'implémentation et limite de raccordement

Le moteur SDF a été modifié pour exiger une SDFRunIdentity stable, un writer de checkpoint fourni par la composition et un checkpoint relu lorsqu'il reprend. L'expert ne dépend donc pas de PostgreSqlCellClient et ne crée aucune connexion ou autorité supplémentaire. Le client SQL possède désormais get_latest_sdf_checkpoint(run_ref), qui utilise l'opération existante context.revision.list, vérifie les séquences 1..N, les refs de révision/checkpoint, les parents et le contexte, puis appelle le readback exact de la dernière séquence.

Le `started_at` du premier checkpoint reprend le timestamp immuable du candidat racine vérifié afin de permettre le rejeu strict du mapping initial après interruption avant commit de la révision. Le `finished_at` est dérivé du dernier timestamp UTC déjà présent dans les candidats, consultations et évaluations acquittés ; il ne dépend pas de l'horloge du processus et reste stable si la révision finale doit être rejouée. La boucle conserve la deque ordonnée et les dictionnaires sous forme de collections runtime reconstruites depuis le checkpoint. Avant chaque opération consult, assess ou propose_variants, elle persiste l'intention et l'état pouvant avoir été envoyé. Après opération, elle vérifie le digest du résultat typé et les consommations puis écrit un reçu acquitté dans le checkpoint. À la reprise, les digests de tous les reçus acquittés sont recalculés depuis les résultats sauvegardés avant de reprendre la boucle. En reprise, le protocole impose un lookup du reçu par destinataire, clé stable et digest de requête ; un résultat déjà acquitté dans le checkpoint n'est pas réappliqué. Le provider doit confirmer son idempotence pour la répétition de la même clé après absence de reçu.

Les compteurs sont dérivés des reçus acquittés, et non avancés avant la persistance du reçu. Le plafond de candidats s'applique à l'ensemble des candidats conservés ; la file n'est pas ajoutée une seconde fois au décompte. Le checkpoint v2 fixe les timestamps du cycle ; le report_ref est calculé avec run, version d'algorithme, budget et contenus évalués. Le codec continue à lire les mappings v1, mais le moteur refuse une version d'algorithme différente.

Les nouveaux tests couvrent la répétition du checkpoint initial et final avant commit de révision, la conservation du front non traité lors du rejeu d'un arrêt sur budget, le refus d'un writer sans readback exact, les appels gateway idempotents, la perte de réponse après effet provider, le readback de reçu sans double appel, le rejet d'un digest de reçu incohérent, la reprise d'un checkpoint fini sans nouvel appel et le chargement du dernier checkpoint SQL contigu. Le test live OpenRC utilise une identité de run distincte afin de ne pas réutiliser l'objet immuable du test A6 v1.

**Limite de portée :** aucune implémentation concrète de SDFResearchGateway, destinataire cellulaire SDF, provider LLM/laboratoire ou hook pré-admission de production Scheduler B n'est présent dans cette tranche. analyze() est désormais reprenable quand ces ports sont fournis, mais aucun chemin de production ne l'invoque encore. Le raccordement au Scheduler B et la preuve sur un provider réel demeurent obligatoires pour fermer le service minimum.

## 17. A8 — identité de proposition et readback de l'intake durable

Le contrat `CorrelatedResearchWorkPackage` est maintenant versionné v2 et porte `source_proposal_ref`. La référence est construite comme `copilot-proposal:<sha256>` depuis le dépôt, l'origine et la révision GitHub, la référence et le digest de l'artefact de demande humaine, puis la référence, le digest de l'avis Copilot et son `response_digest`. Le calcul est déterministe et ne dépend ni de `route_candidate_ref`, ni de la conversation, ni des evidence refs. Si l'avis Copilot manque, la référence reste `None` et le builder d'intake SDF refuse de persister un paquet sans proposition vérifiée.

La vérification du work package recoupe le numéro d'Issue, le dépôt, `origin_frame_id` et `ticket_revision_id` à travers la demande, le manifeste et l'avis. Elle exige les marqueurs d'autorité déjà définis : demande humaine `authoritative`, avis Copilot `trusted=false`, `usable_as_hint=true`, `usable_as_authority=false`, manifeste `request_is_authority=true` et `advisory_is_authority=false`. La référence identifie une provenance de cadrage non autoritaire ; elle n'est pas une autorisation Scheduler. En l'absence d'avis Copilot, `source_proposal_ref` reste absent (`None`).

La persistance `github_research_love_intake_persistence_0287.py` écrit cette référence dans le payload de l'objet SQL, les métadonnées de l'objet et la révision. L'intake passe au schéma v2 et utilise des références déterministes distinctes de la version v1. Le texte humain reste dans le CAS ; ses octets transitent par DataHandle/memfd et ne sont pas copiés dans le JSON d'autorité. Le writer exige l'égalité stricte entre `authoritative_request.body` et `study.subject_text`, puis inscrit le digest du corps dans le payload, l'objet et la révision. Le loader vérifie ce digest contre le descripteur CAS, le DataHandle et les octets effectivement reçus.

Le nouveau `load_github_research_love_intake_cellular()` relit `context.revision.bundle.read` avec le même `PostgreSqlCellClient`, mais seulement quand celui-ci est construit sur un accès cellule de composant offrant `data_blocks` (`supports_artifact_streams=True`). Le client construit avec l'accès Scheduler ne transporte que les mappings JSON et ne peut pas restituer les blocs CAS ; le loader le refuse explicitement avant toute lecture. Avec l'accès composant, il reconstruit `ContextRevision`, vérifie sa référence, son état accepté, son parent et les deux memberships exacts ; il réhydrate `ContextAuthorityObject`, valide son mapping canonique et son digest, recalcule la référence de proposition depuis le work package conservé dans la provenance, puis relit l'artefact avec `context.artifact.get`. Il contrôle le descripteur SQL, le DataHandle, le schéma, la taille et le digest des octets CAS reçus par memfd avant de restituer le texte dans un snapshot métier typé.

**Frontière encore absente :** cette lecture n'est pas invoquée par `GitHubResearchLoveExternallyManagedRuntime.run_tick()`. Le `command_store`/`continuation_store` partagé par ce runtime reste le client de requête Scheduler et ne transporte pas les blocs memfd. Le test live A8 prouve que le proxy `component:git-exchange` existant, utilisé comme appelant composant, peut construire le `PostgreSqlCellClient` sur son `ComponentCellAccess` et solliciter le même composant PostgreSQL pour relire le CAS. Il reste à placer ce readback dans le chemin de cadrage SDF et à remettre le snapshot au hook pré-snapshot par une frontière CELL_MESSAGE ; le corps ne doit pas passer par le client Scheduler. Le run Scheduler B porte toujours son `work_package_ref` ; le hook devra charger ce snapshot, vérifier le binding/identité scientifique et construire SDFRunIdentity avec le `source_proposal_ref` relu. Aucun appel de `SDFResearchSpecialist.analyze()` ni aucun gateway réel n'est ajouté par A8. Le moteur Qwen3-1.7B a été testé via OpenVINO GenAI mais sa qualité de cadrage n'est pas validée ; aucun destinataire cellulaire de consultation ou provider de laboratoire actif n'est prouvé. Le service reste pré-admission et `handler_admission.enabled=false` demeure inchangé.

**État A8 :** sources, tests unitaires et test opt-in `test_live_sdf_intake_provenance_and_subject_readback_via_openrc_scheduler_b` ajoutés. Ce test utilise le Scheduler B construit par `build_autonomous_scheduler()`, le service OpenRC, le proxy Git Exchange existant comme appelant memfd et le composant PostgreSQL installé. Ruff/pytest et l'exécution effective du test live restent à confirmer sur `bareaux`. Ne pas annoncer le readback installé ni la clôture Phase 1 avant ces preuves.

## 18. Correction A8 — work package d'orientation post-contexte distinct

L'audit du chemin `GitExchangeServerPlanProjectCellularIntake.accept_orientation()`
a relevé que le constructeur d'intake A8 exige désormais un
`source_proposal_ref`, alors que ce chemin construisait encore un ancien mapping
minimal dépourvu de `authoritative_request`, `correlation_manifest` et
`copilot_advisory`. Il n'était donc pas compatible avec le contrat A8. La
correction ne convertit pas l'orientation v2 en avis initial `github-advisory`.

Deux contrats d'entrée sont maintenant vérifiés explicitement :

- `missipy.research.correlated_work_package.v2` conserve la filiation de l'avis
  initial `github-advisory`, avec `origin_frame_id` et `ticket_revision_id`.
  Son identité `source_proposal_ref` continue d'être calculée par
  `build_copilot_source_proposal_ref()`.
- `missipy.github.orientation_work_package.v1` représente le chemin post-
  contexte. Il conserve l'Issue humaine, son `request_artifact_ref` et le
  SHA-256 exact de son corps, la racine/source/Issue de retour et le cycle, les
  références/digests de `server-context` et de `copilot-orientation`, ainsi que
  leurs marqueurs de non-autorité. Son identité est calculée par
  `build_copilot_orientation_source_proposal_ref()`.

`verified_copilot_source_proposal_ref_from_work_package()` sélectionne le
vérificateur à partir du schéma exact. Il n'effectue aucune conversion entre
`github-advisory` et `copilot-orientation`. La relecture SQL/CAS réutilise le
même vérificateur : le corps est retiré du JSON de provenance, mais
`body_sha256`, les artefacts, les digests, les références et les marqueurs
d'autorité sont conservés et revérifiés. Le corps humain intégral demeure
uniquement dans le CAS et son DataHandle/memfd.

Le work package d'orientation est transmis au
`build_github_research_love_intake_bundle()` avec le texte humain original
comme `study.subject_text`. Le texte d'orientation reste séparé dans
`copilot_orientation.orientation`. Le `source_proposal_ref` vérifié est
également transmis dans l'événement `SCHEDULER_RESEARCH_PROPOSAL`, toujours
avec `proposal_only=true` et `execution_authorized=false`.

**Limite fonctionnelle verrouillée :** `copilot-orientation.json` est une
proposition, pas une nouvelle demande humaine. Pour transformer la
reformulation en nouvelle source faisant autorité, l'opérateur doit créer ou
approuver explicitement une nouvelle Issue/révision GitHub distincte avec sa
propre référence et son digest de demande. La demande source initiale reste
immuable ; le texte Copilot ne la remplace pas et ne peut pas produire lui-même
l'acceptation. Cette étape de demande reformulée acceptée n'est pas encore
automatisée. Le readback A8 et le raccord du snapshot au hook pré-snapshot SDF
restent distincts ; aucune invocation SDF ni admission n'est ajoutée par cette
correction.


## 19. Correction de la relecture — projection ProjectV2 sur l'Issue source

L'audit du flux réel a confirmé que `GitHubIssueProjectActivityPublisher`
ajoute au corps de l'Issue racine le bloc géré
`<!-- missipy:project-activity:v1 --> ... <!-- /missipy:project-activity -->`.
Cette publication modifie aussi `updated_at`. Or le producteur initial
`build_autodoc_authoritative_request.py` calcule `github-request:` à partir du
dépôt, du numéro d'Issue, de `updated_at`, du titre et du corps. Une lecture
ultérieure du corps brut et de son nouvel `updated_at` aurait donc rejeté sa
propre projection, ou produit une identité/snapshot différente après reprise.

Le producteur normalise maintenant le corps avec
`normalize_authoritative_issue_body()` avant de produire le payload/digest et
conserve le timestamp utilisé dans `request_revision_timestamp`. Ce champ est
transporté par l'avis Copilot initial puis par `server-context`. Le lecteur Git
Exchange retire uniquement le même bloc, vérifie les marqueurs et refuse tout
texte humain situé après ce bloc. Il utilise ce timestamp explicite pour les
nouveaux artefacts ; pour les anciens artefacts qui n'en disposent pas, il
essaie `created_at` puis `updated_at` et conserve exclusivement celui qui
reproduit exactement le `request_artifact_ref`. Le snapshot CAS conserve les
champs humains ainsi normalisés et l'horodatage de révision qui a effectivement
produit cette référence ; les labels et l'état courant mutable ne sont pas
inclus.

Le titre, le corps humain ou tout autre champ participant au digest ne sont
jamais réécrits ou remplacés. Une modification humaine tardive ne correspond
plus au `request_artifact_ref` initial et reste rejetée. Les tests couvrent
l'identité stable après projection et le rejet d'un corps modifié.


## 20. Readback de l'évidence source avant le handoff SDF

Le work package d'orientation conserve la référence et le digest de l'artefact
CAS de l'Issue source dans ses `evidence_refs`. Le loader A8 ne se limite plus
au texte de sujet : pour `orientation_work_package.v1`, il relit cet artefact
par `context.artifact.get` sur le client PostgreSQL cellulaire existant, vérifie
le descripteur SQL et le DataHandle, relit les octets via `iter_artifact_chunks`,
contrôle digest/taille, puis recalcule le `request_artifact_ref` à partir du
repository, du numéro d'Issue, du titre, du timestamp de révision et du corps.
Il compare aussi le dépôt, l'Issue, l'URL et le corps avec la demande et le CAS
sujet relu.

Cette relecture ne crée ni second store, ni connexion, ni appartenance parallèle.
L'artefact source demeure une preuve référencée par `ContextRevision.evidence_refs` ;
le snapshot intake et le sujet restent les membres exacts de la révision A8.
L'absence de la preuve, du descripteur ou des octets CAS maintient le loader fermé.


## 21. Séparation des espaces d'identifiants Issue

La correction A8 conserve dans le work package les références de filiation
`github-frame:<repo>/issues/<n>` retournées et vérifiées par GitHub. Le
`LoveStudyRequest` possède son propre champ `source_issue_ref` métier de forme
`github-issue:<repo>#<n>`. La construction ne réaffecte donc plus les variables
de filiation avant de sérialiser le work package. Un test vérifie les deux
formes en parallèle ; ni numéro ni suffixe identique ne vaut binding.

## 22. Acceptation humaine explicite avant le handoff SDF

L'acceptation humaine explicite est une frontière d'autorité distincte de la persistance et de la relecture de l'intake. `copilot-orientation.json` reste une proposition non autoritaire : ni sa production, ni son association au `server-context`, ni l'enregistrement `proposal_only` dans PostgreSQL/CAS, ni le readback par `load_github_research_love_intake_cellular()` ne constituent une acceptation. Une reformulation ne peut devenir une demande faisant autorité pour le cadrage SDF qu'après création ou approbation humaine explicite d'une Issue/révision GitHub distincte, portant son propre artefact de demande, son digest et sa filiation vérifiable. Copilot ne peut pas s'auto-approuver. Le loader vérifie la provenance et l'intégrité du snapshot ; il ne remplace pas cette décision humaine, n'invoque pas l'analyse SDF et n'admet aucune tâche Scheduler B.


## 23. Relecture du point d'intégration et du handoff graphe — 21 décembre 2026

### 23.1 Claim et frontière pré-admission constatés dans les sources

La lecture de `src/context/github_research_love_externally_managed_runtime_0287.py`
confirme le chemin suivant dans `run_tick()` :

1. vérifier que le Scheduler canonique est actif ;
2. appeler `command_store.claim_or_resume_active()` ;
3. retourner en état idle si aucune commande n'est revendiquée ;
4. appeler directement `cycle.run()` avec la référence revendiquée.

La lecture de `src/kernel/scheduler_canonical_continuation.py` confirme que
`SchedulerCanonicalBoundedCycle.run()` commence par relire le snapshot de
graphe durable, puis calcule la promotion et passe par le lecteur READY /
admission transactionnelle. Le point d'intégration SDF est donc identifié
précisément : après le claim réussi, avant l'appel à `cycle.run()`. Le claim
ne vaut ni choix de tâche ni admission.

La commande typed SQL est relisible par son `command_ref`, mais elle ne
contient pas le graphe Scheduler. La notification
`SCHEDULER_RESEARCH_PROPOSAL` reste enregistrée dans
`Scheduler.received_research_proposals` comme proposition consultative ; elle
ne doit pas être recyclée comme commande d'exécution ou comme hook SDF.

### 23.2 Handoff de l'intake et plan de données

`load_github_research_love_intake_cellular()` est présent dans
`src/context/github_research_love_intake_persistence_0287.py` et exige un
client construit sur un accès cellule de composant avec
`supports_artifact_streams=True`. Il vérifie la révision, les memberships,
l'objet JSON canonique, la proposition source, le descripteur CAS et les octets
relus par DataHandle/memfd. Le client Scheduler qui ne transporte que JSON ne
satisfait pas ce contrat.

Le composant Git Exchange a déjà son `ComponentCellAccess` pour écrire et
relire l'intake A8 ; cependant le loader n'est toujours pas appelé dans le
`run_tick()` installé. La tranche runtime doit faire porter le readback par
une cellule composant disposant de son accès de données, puis transmettre au
SDF les références vérifiées et le contexte nécessaire sans faire passer le
corps de la demande à travers le Scheduler. La commande/corrélation restent
dans `CELL_MESSAGE`, les contenus volumineux utilisent DataHandle/memfd.

### 23.3 Sortie SDF et graphe initial

Les sources réutilisables sont présentes :

- `src/experts/sdf_research_specialist.py` : moteur pur `analyze()`, identité
  stable, writer de checkpoint injecté, dernier checkpoint relu, reçus
  préparés/ambigus/acquittés et réconciliation avant rejeu ;
- `src/context/research_specialist_scheduler_graph_0287.py` :
  `project_specialist_plans_to_scheduler_graph()`,
  `validate_specialist_handler_bindings()` et
  `register_research_specialist_scheduler_graph()` ;
- `src/kernel/scheduler_canonical_continuation.py` :
  port `put_initial_graph()`, chargement du snapshot et continuation READY.

Aucun caller de production reliant ces éléments n'a été trouvé dans le
`run_tick()` ou la composition OpenRC. Le projecteur requiert un
`ResearchSpecialistPlanBinding` qui porte un `laboratory_ref` explicite.
`SpecialistTaskPlan` ne porte pas ce binding à lui seul. Il faut donc résoudre
explicitement plan → laboratoire et type de tâche → capability/version/
provider, puis vérifier les contrats entrée/sortie avec le
`SchedulerHandlerCatalog` actif. Les compatibilités déclarées et les noms de
spécialistes ne doivent pas être convertis en identités de laboratoire ou de
provider par convention.

Une frontière Pareto contenant plusieurs candidats ne donne pas une
sélection unique. Le projecteur ne doit pas trier des scores incompatibles,
prendre le premier candidat ou fusionner des plans alternatifs. Le nouveau
`require_unique_sdf_pareto_candidate()` dans le projecteur existant vérifie
les références candidates du rapport, leur proposition source, leur
`work_package_ref` et exige exactement un candidat Pareto. Quatre tests du
projecteur couvrent le candidat unique, le refus d'une frontière multiple,
le refus d'un work package divergent et l'attente du writer asynchrone.

Le store DB-API privé détenu par le composant PostgreSQL expose
`put_initial_graph()`, mais le contrat cellulaire R16-R68 ne l'exposait pas
au runtime : le port de continuation client ne comportait que
`load_snapshot()` et `commit_promotion()`. Un appel direct au store brut
depuis le runtime aurait donc contourné la frontière de propriété SQL et est
interdit.

La correction ajoute `PostgreSqlCellClient.put_initial_graph()`, qui envoie
`scheduler.continuation.graph.initial.put` avec le schéma
`missipy.scheduler.continuation_graph_initial_put.v1`. Le composant
`LovePostgreSqlAuthorityComponent` décode le graphe, appelle le store privé
de son binding et retourne `encode_scheduler_snapshot(snapshot)`. Le writer
asynchrone du projecteur attend ce résultat et vérifie commande, Scheduler,
digest et révision initiale. Deux tests de transport couvrent la demande client
et le dispatch du composant. Le test de règle 0300 vérifie aussi que le cycle
ne reçoit pas directement `put_initial_graph()` et que l'opération reste
dans le composant PostgreSQL. Ces tests restent à exécuter localement.

Cette opération ne crée ni deuxième store, ni connexion, ni voie d'accès DB-API
dans le runtime. Elle est ajoutée au même composant PostgreSQL et au même
`PostgreSqlCellClient` détenu par la composition installée. Aucun appel de
production dans `run_tick()` n'est encore raccordé ; le handoff doit toujours
intervenir après le claim et avant `cycle.run()`. La continuation reste seule
propriétaire de READY, de la décision d'admission, de la réservation et du
lancement. Aucun onzième handler n'est ajouté au bootstrap groupé des dix
handlers.

### 23.4 Statut actuel et risques

| Frontière | État au 21 décembre 2026 |
|---|---|
| Issue humaine / Copilot / server-context / orientation | Échange et filiation codés ; orientation consultative uniquement |
| Work package A8 et readback SQL/CAS | Loader codé ; test ciblé utilisateur vert après `c763ee15` ; invocation par le tick non raccordée |
| Moteur SDF / checkpoints A7 | Moteur pur reprenable ; pas de gateway cellulaire de production ni d'appel depuis Scheduler |
| Handoff pré-admission | Point de code identifié entre claim et `cycle.run()` ; absent de la composition |
| Pareto | Garde-fou source ajouté ; tests nouveaux non exécutés |
| Projection/registre du graphe | Projecteur pur, garde-fou Pareto, writer asynchrone et opération CELL_MESSAGE d'écriture du graphe initial ajoutés ; tests ajoutés non exécutés |
| LLM / E5 / Qdrant personnels | Primitives présentes, compositions et preuves de bout en bout SDF non démontrées |
| Spécialiste/laboratoire/provider | Aucun couple métier réel retenu et exécuté dans le cycle minimum |
| Livrable, publication, clôture | Pas de parcours unique de Phase 1 démontré sur OpenRC |

L'estimation de référence figure dans
[le plan fonctionnel minimum](../../architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md).
Le principal risque d'effort reste la qualification du modèle LLM réel et
l'identification d'un provider laboratoire effectivement exploitable ; les
déclarations de capacité ne suffisent pas.
La règle de mise en œuvre associée est
[0300 — handoff SDF pré-admission](../code-rules/0300_sdf_preadmission_scheduler_graph_handoff_rule.md).



## 24. Raccord Gare et validation des contextes cellulaires — 21 décembre 2026

### 24.1 Propriété et composition effectivement publiées

La Gare est désormais le réceptacle des instances de spécialistes racines.
Elle ne crée ni composant runtime ni proxy. Le spécialiste SDF instancie et
possède exactement les deux composants Love standard déjà présents :
`component:specialist-love-concept-affect` et
`component:specialist-love-relational-dynamics`. Ils restent deux composants
distincts de la même famille/type Love.

La Gare expose la racine et ses composants possédés à la composition
`build_autonomous_scheduler()`. Le Registry enregistre chacun avec son propre
`ComponentProxy`, sa cellule et son cycle de vie ; la hiérarchie rattache les
deux composants Love au SDF. Ce lien de propriété ne modifie ni leurs contrats
métier ni leurs références historiques.

### 24.2 État et capacités confirmés à l'exécution

`Scheduler.resolve_live_specialist_component()` part du descripteur porté par
la racine SDF, vérifie les contrats I/O et le contrat de délégation, puis
adresse le composant cible par `component.context.request` sur le chemin
cellulaire existant. Il vérifie l'état du proxy (`RUNNING`), la référence du
composant, le propriétaire `specialist:sdf`, l'ensemble des capacités
annoncées et le laboratoire déclaré. Une capacité manquante, un état arrêté,
un propriétaire divergent ou un laboratoire incompatible échoue fermé.

Le test
`test_scheduler_resolves_live_gare_specialist_capabilities_through_sdf`
vérifie maintenant les contextes vivants des deux composants : état proxy,
propriétaire et capacités réellement exposées. Il couvre aussi la résolution
des alias de capacités, le refus d'un contrat I/O ou laboratoire divergent et
le refus d'un exécutant arrêté.

### 24.3 Limite fonctionnelle restante

Cette validation confirme la disponibilité et les capacités annoncées des
composants ; elle ne constitue pas encore une visite métier. Les handlers Love
exigent toujours une admission Scheduler B et des références de réservation
valides. L'intake SDF reste pré-admission et ne doit pas invoquer ces handlers
comme s'il s'agissait déjà de tâches admises.

Le gateway cellulaire de production, le moteur d'analyse réellement composé,
la génération LLM qualifiée, le profil E5 effectivement utilisé et la
persistance/readback du résultat SDF restent à raccorder et à prouver. Le statut
`sdf_gateway_not_composed` demeure donc honnête : aucun résultat métier ou
handoff d'admission n'est simulé par la seule découverte des capacités.


## 25. Première composition d'accès cellulaire LLM — 21 décembre 2026

### 25.1 Position architecturale

Chaque modèle génératif activé est une instance LLMAccessComponent, racine
indépendante du Registry de Scheduler B et raccordée à l'EventBus partagé.
Scheduler B assure l'enregistrement et le dispatch cellulaire ; le composant ne
possède pas de proxy. Chaque instance possède un seul runtime, un BackendRegistry et un
InferenceAdapter limités à ce modèle. Aucun routeur multi-modèles n'est placé
dans une instance.

L'allowlist de chaque instance est dérivée des spécialistes racines réellement
composés dans la Gare. Le SDF en est le premier consommateur et construit un
client cellulaire léger par modèle depuis ComponentCellAccess ; les autres
spécialistes racines peuvent adresser chaque instance par EventBus. Le
`model_ref` de la commande confirme le modèle servi par le composant ciblé.
Le prompt UTF-8 est transporté par DataHandle/memfd et le résultat revient par
un DataHandle distinct. Les composants Love restent les seuls enfants runtime
du SDF ; chaque composant LLM demeure une racine indépendante de Scheduler B.

### 25.2 Premier modèle configuré et garde de qualification

Le premier modèle configuré est model:qwen3-1.7b-int4-ov, via OpenVINO GenAI,
chemin centralisé dans paths.ini, révision locale déclarée local-installation-unpinned, statut
experimental. Le SDF ne l'utilise pas par défaut : il faut une demande
explicite marquée comme usage expérimental. La présence du modèle local ou
une génération réussie ne valide pas la qualité scientifique du résultat.

### 25.3 Limites restantes

Cette tranche fournit le contrat, les composants LLM par modèle, le client SDF et le
raccord de composition OpenRC. Les tests de contrat, de traitement cellulaire,
d'allowlist, de nettoyage DataHandle et de composition ont été ajoutés ; ils
restent à exécuter localement. Aucune génération métier n'est encore appelée
par SDFResearchSpecialist.analyze(), et aucun SDFResearchGateway de
production n'est composé. Le SDF demeure donc bloqué avec
sdf_gateway_not_composed tant que le gateway scientifique, l'évaluation
structurée et les reçus durables ne sont pas raccordés.

La voie E5 cellulaire, la composition effective de la mémoire personnelle
Qdrant/PostgreSQL dans le SDF, puis le rappel/réhydratation réels restent
ouverts. Le composant Qdrant existant n'est pas remplacé ni réinstancié comme
enfant du spécialiste.


## 26. Injection du catalogue statique des handlers dans Scheduler B — 21 décembre 2026

Le point d'intégration statique R27 est désormais raccordé dans le chemin
canonique. `build_autonomous_scheduler()` construit
`SchedulerHandlerCatalog(HANDLER_TYPES)` à partir des dix handlers Love
déclarés, puis l'injecte au constructeur `Scheduler`. Le Scheduler conserve
ce catalogue immuable et expose `resolve_handler_binding()` pour la clé
exacte `command_type + capability_ref + contract_version`. La résolution
ne crée aucune instance et ne déclenche aucun effet.

Cette composition ne doit pas être confondue avec un runtime d'admission :
`ExplicitSchedulerHandlerFactory`, les fournisseurs d'instances, la lecture
READY, les transactions de lancement et le cycle d'exécution contrôlée ne sont
pas raccordés à l'OpenRC canonique par cette tranche. Les dix handlers restent
spécifiques à `GitHubResearchSchedulerCommand` v1 ; ils ne sont pas des
handlers SDF et ne satisfont pas automatiquement les contrats I/O des tâches
SDF. Le flag `handler_admission.enabled=false` reste obligatoire.

Le constat antérieur de cette note — absence de catalogue statique injecté —
est donc corrigé. Les autres limites fonctionnelles restent inchangées :
gateway scientifique SDF, destinataires cellulaires pré-admission, plans
métier avec contrats/providers prouvés, mapping task_type/command/capability/
version, profils de ressources, fabrique et continuation READY intégrée.

## 27. Décision Go SDF — équipement, état machine et première cible

Le périmètre fonctionnel a évolué : le SDF doit étudier l'intake humain et l'orientation Copilot hint-only, puis développer la solution proposée en s'appuyant sur son équipement, son apprentissage, ses composants et les spécialistes qu'il peut mobiliser. Il ne se limite donc pas à produire un rapport de cadrage. Ses plans restent pré-admission ; Scheduler B conserve exclusivement le graphe exécutable, l'admission, les ressources et le lancement.

Relay, Kiosk et Metro Opera sont trois composants standard indépendants, non instanciés ni possédés par le SDF. Celui-ci les utilise via leurs interfaces cellulaires lorsque nécessaire ; leurs identités, fabriques et cycles de vie restent propres. Kiosk porte le catalogue immuable évolutif par versions. La Bibliothèque est également un composant autonome indépendant, extérieur aux laboratoires. Les paramètres appris ne sont pas des INI : ils appartiennent à l'environnement d'apprentissage et de mémoire du spécialiste. Les INI déclarent les composants validés et leurs fabriques/disponibilités, pas l'ensemble de leur initialisation.

### 27.1 État machine existant — aucun nouveau composant agrégateur

Le flux actuel possède déjà les producteurs et le transport nécessaires : `LinuxHardwareCollector` expose les échantillons physiques, `KernelTelemetry` expose ses observations, chaque composant propriétaire expose son propre contexte, et `GitExchangeServerProcessor` demande les contextes via `CONTEXT_REQUEST`, transforme les réponses en `ServerComponentStateSnapshot` puis publie `server_context`. Le processor est une responsabilité de collecte/publication du chemin Git Exchange, pas un composant runtime autonome.

Le travail éventuel consiste à actualiser les contextes des producteurs et les champs collectés si la machine a évolué. Aucun composant central `MachineState`, aucun nouveau contrat de snapshot et aucune copie des contrats/contextes internes ne sont nécessaires.

### 27.2 Bibliothèque et laboratoires — livraison ultérieure

La Bibliothèque est un composant standard autonome, indépendant et extérieur aux laboratoires. Elle entretient ses propres registres, accepte des volumes importants de connaissances et répond aux requêtes par les messages cellulaires du BusEvent. Ses mises à jour peuvent nourrir ou influencer un contexte d'inférence via les mécanismes existants de révision et d'impact. Elle n'est ni un composant de Relay, Kiosk ou Metro Opera, ni une sous-partie d'un laboratoire. Aucun laboratoire exécutant ni provider logiciel n'est livré dans la tranche d'initialisation/analyse SDF.

### 27.3 Écart de preuve de composition

Dans le HEAD audité, `build_specialist_gare()` compose le SDF et expose les deux exécutants Love possédés par celui-ci. Les références canoniques des composants indépendants Relay, Kiosk et Metro Opera ne sont pas toutes visibles dans le chemin de composition étudié ni dans `config/components.ini`. Cette différence de traçabilité doit être résolue en documentant leur composition indépendante et leurs routes cellulaires ; elle ne justifie ni leur duplication, ni leur recréation, ni leur rattachement au SDF.

### 27.4 Première cible SDF

La priorité est désormais le vrai cycle pré-admission : intake durable relu → contexte/Kiosk et apprentissage initial → génération LLM réelle et qualifiée → exploitation de la mémoire E5 personnelle → analyse et développement structuré de l'orientation Copilot → plan SDF versionné, checkpointé et relu. Le gateway concret doit avoir des cibles réelles, des reçus idempotents et une voie de reprise vérifiable. Les lectures de catalogues ne sont pas des consultations expertes et les enfants Love qui exigent admission/réservation ne sont pas appelés avant admission.

La construction du laboratoire exécutant, des providers et des handlers d'exécution est reportée à l'étape suivante. La Bibliothèque reste un composant indépendant, extérieur aux laboratoires, et son développement est différé séparément. Cela n'empêche pas l'analyse et la conception métier du laboratoire par le SDF.


## 28. Correction de la frontière intake et composition indépendante — 22 décembre 2026

Les composants principaux d'intake ne relèvent pas de la propriété du SDF.
Ils sont des composants standard indépendants : chacun collecte depuis sa source,
valide et persiste l'intake selon son contrat, puis transmet au SDF l'intake
validé par `CELL_MESSAGE`. Le SDF n'en instancie aucun, ne les possède pas,
ne les interroge pas pour collecter des demandes et ne refait pas leur
validation initiale. Il vérifie la provenance et la cohérence avec les données
durables reçues, puis assume le traitement scientifique. Git Exchange est
composé séparément du SDF dans le bootstrap Scheduler B et conserve son rôle
de producteur d'intake.

La même règle de composition indépendante s'applique aux exécutants Love
déclarés dans le descripteur SDF : la Gare instancie les composants standards
et les expose comme racines indépendantes du Registry. Le SDF ne conserve que
leurs références de composants et leurs contrats de capacité. Aucun lien
parent/enfant de propriété runtime ne les rattache au SDF. Le champ
`capability_owner_ref=specialist:sdf` désigne le propriétaire métier de la
capacité, pas le parent du composant ni le propriétaire de son cycle de vie.

Le bootstrap enregistre donc la racine SDF, les exécutants Love et les
producteurs d'intake comme composants indépendants sous Scheduler B. Chaque
composant conserve son propre ComponentProxy géré par Scheduler B, son identité
et son cycle de vie. Le bus EventBus et le protocole `CELL_MESSAGE` existants
restent le seul chemin de communication ; aucun nouveau bus, proxy, manager,
dispatcher ou Scheduler n'est introduit.
