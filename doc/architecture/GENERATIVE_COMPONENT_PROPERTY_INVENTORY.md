# Inventaire des propriétés des composants outils

## Statut et portée

> **Révision de portée — 2026-12-29.** Cet inventaire est une annexe d'observation du code historique, et non le catalogue canonique des composants à modéliser. La conception commence par le modèle racine et ses métacomposants (voir `GENERATIVE_COMPONENT_ROOT_MODEL.md`). GitExchange et Poubelle sont regroupés dans un composant unifié d'échange/intake. Gare, Relay, Kiosk, Metro Opera et Bibliothèque sont inclus dans le périmètre conceptuel même s'ils ne sont pas encore matérialisés comme classes `Component`. Scheduler B et ses composants système restent explicitement hors périmètre.

Cet inventaire est une photographie architecturale du code présent à la révision
`fa8468f4352a13300a7052f6010c91093456005e`. Il prépare la génération des
modèles de composants et de leurs descripteurs ; il ne décrit pas une
implémentation déjà réalisée et ne modifie aucun comportement runtime.

Le périmètre comprend les composants applicatifs/outils concrets qui héritent
directement de `contracts.component.Component` :

- Integration / service d'échange-intake : `GitExchangeComponent` et `PoubelleComponent`, à fusionner dans un composant unique.
- Service : `LovePostgreSqlAuthorityComponent`,
  `LLMAccessComponent`, `SpecialistE5EmbeddingComponent`,
  `SpecialistMemoryQdrantComponent`.
- Specialist : `SDFResearchSpecialistComponent`.
- Executor : `LocalProcessComponent`,
  `LoveConceptAffectSpecialistComponent`,
  `LoveRelationalDynamicsSpecialistComponent`.
- Laboratory : `ConfiguredLaboratoryComponent`.
- Observer : `KernelTelemetry`, `LinuxHardwareCollector`.

Les composants d'observation sont inclus : ils sont des composants autonomes
avec leur identité, leur proxy et leurs interfaces cellulaires, et non des
mécanismes internes du Scheduler.

Sont exclus de cet inventaire et de la première migration générative :

- Scheduler B, EventBus, Dispatcher, Registry, ComponentHierarchy,
  ComponentResourceBudget, ComponentProxy/ComponentProxyBase,
  ComponentCellAccess et ComponentDataBlockAccess ;
- les fabriques de composition et le câblage de déploiement, notamment
  `build_autonomous_scheduler()` ;
- `SpecialistGare`, encore une dataclass de composition et non une classe
  `Component` concrète dans le code examiné ;
- les clients cellulaires, bindings, protocoles, processeurs, résolveurs,
  watchers et autres collaborateurs qui ne sont pas eux-mêmes des composants
  runtime ;
- les anciens moteurs algorithmiques purs, notamment
  `src/experts/sdf_research_specialist.py`, qui ne sont pas le composant
  runtime SDF.

Cette limite concerne l'inventaire et la migration des composants outils.
Elle ne change pas l'autorité du Scheduler B ni le contrat runtime commun.

## 1. Constat transversal sur l'implémentation actuelle

Les treize classes listées ci-dessus héritent directement de `Component` ;
aucune classe intermédiaire commune aux composants outils n'est actuellement
utilisée comme base Python.

`Component` hérite de `ObservableObject` et de `ABC`. Son contrat actuel
fournit les hooks `initialize()` et `finalize()`, un `tick()` asynchrone
abstrait et un `context()` asynchrone abstrait. Il ne possède pas de
constructeur commun, de modèle d'identité complet, de registre typé de
propriétés, de déclaration universelle de capacités ou de schéma partagé de
configuration. L'annotation `name: str` n'est pas à elle seule un contrat
d'identité validé.

La métaclasse actuellement obtenue par l'héritage ABC est `ABCMeta`. Il
n'existe pas encore de `ComponentMeta`, de fabrique de métaclasses ni de
génération métaprogrammatique dans ces classes.

`ObservableObject` observe les noms déclarés dans
`__observed_attributes__`. Son `__init_subclass__` valide la déclaration
locale, mais ne fusionne pas automatiquement les déclarations des classes
parentes. `ObservedDescriptor` enveloppe un descripteur pour observer ses
accès ; il ne constitue pas un système complet de propriétés typées, validées,
versionnées et héritables.

Les interfaces cellulaires sont actuellement raccordées par des méthodes de
liaison détectées dynamiquement. `bind_cell_access()`,
`bind_data_blocks_access()` et `on_cell_message()` ne constituent donc pas
encore un contrat de classe universel vérifié par la métaclasse. Les composants
n'implémentent pas tous les mêmes méthodes de liaison : les besoins dépendent
des opérations réellement effectuées.

Enfin, le contrat de `tick()` est un contrat de générateur coopératif
d'exécution. Il ne doit jamais être confondu avec le futur générateur
métaprogrammatique de classes et de métaclasses.

## 2. Catégories à ne pas confondre

Chaque valeur observée dans le code doit être classée avant de devenir un
descripteur. Le simple fait qu'un attribut soit affecté dans `__init__` ne
signifie pas qu'il s'agit d'une propriété de modèle.

| Catégorie | Signification | Destination générative |
|---|---|---|
| Propriété de modèle | Invariant de définition valable pour une famille ou une spécialisation | Spécification immuable de classe et descripteur typé |
| Configuration d'instance | Valeur choisie pour une instance concrète au déploiement | Paramètre d'instance validé contre le modèle |
| Liaison de déploiement | Fabrique, backend, autoriseur, client ou accès injecté par la composition | Dépendance d'initialisation, jamais héritage automatique |
| Topologie runtime | Parent, placement, budget et relations entre instances | `ComponentHierarchy` / `Registry` / Scheduler B |
| État runtime | Statut, compteurs, erreurs, tâches, processus, handles, résultats récents | État privé de l'instance, jamais hérité |
| Valeur calculée | Valeur dérivée d'une configuration, d'un backend ou de l'environnement | Propriété calculée en lecture seule ou observation |
| Contrat d'interface | Forme des messages, opérations, DataHandle et réponses | Contrat I/O versionné et vérifié |

Une propriété de modèle peut fournir un défaut de configuration ; elle ne doit
pas absorber les valeurs particulières des instances. Un descripteur d'état
runtime peut typer ou instrumenter une valeur, mais il ne doit jamais faire
circuler l'état d'une instance vers une autre.

## 3. Inventaire par composant

### 3.1 Ancien périmètre GitExchangeComponent — à fusionner avec Poubelle

- **Source :** `src/context/git_exchange_component_0289.py`.
- **Archétype cible :** Integration ; spécialisation candidate
  `RepositoryExchangeMeta`.
- **Identité :** nom de composant fixe sur la classe.
- **Configuration d'instance :** `repository`, `branch`,
  `interval_seconds` (strictement positif).
- **Collaborateurs possédés :** `GitExchangeServerProcessor`,
  `GitExchangeRefinedArtifactReceiver`, `GitExchangeArtifactWatcher`.
  Ces objets sont des collaborateurs métier, pas des composants runtime.
- **Communication :** reçoit la façade cellulaire du proxy par
  `bind_cell_access()`, puis la transmet à ses collaborateurs. Le composant
  émet des demandes cellulaires ; il n'expose pas actuellement de
  `on_cell_message()` propre.
- **Travail :** `tick()` exécute `watcher.scan_once()` à intervalle régulier
  et isole les erreurs transitoires de scan.
- **État runtime :** statut, nombre de scans, dernier scan, erreurs et erreurs
  d'observation du processeur.
- **Contexte :** schéma
  `missipy.git_exchange_component_context.v2`, dépôt, branche, cadence,
  compteurs et capacités Git déclarées.
- **À modéliser :** le périmètre d'échange externe et les contrats de
  publication/récupération d'artefacts peuvent appartenir à la spécialisation.
  Le dépôt, la branche et la cadence restent des paramètres d'instance.
  Le processeur et le watcher ne deviennent pas des propriétés héritées.

### 3.2 Ancien périmètre PoubelleComponent — à fusionner avec GitExchange

- **Source :** `src/context/poubelle_component_0308.py`.
- **Archétype cible :** Service ; spécialisation candidate
  `IntakeServiceMeta`.
- **Identité :** référence fixe `component:poubelle`.
- **Configuration d'instance :** `repository` au format
  `owner/name`, `base_revision_ref` au format
  `context-revision:`, `project_v2_id` et
  `project_v2_status_field_id` optionnels mais obligatoirement configurés
  ensemble, `interval_seconds` positif.
- **Collaborateurs :** résolveur de filiation Issue, réconciliateur ProjectV2
  optionnel et processeur d'intake.
- **Communication :** liaison cellulaire avec exigence de
  `request_cell()` et d'accès aux blocs de données. Le point d'entrée
  `on_cell_message()` valide la destination, l'origine SDF, le type
  d'opération et le schéma du payload.
- **Travail :** l'intake est commandé par message ; `tick()` ne fait que la
  réconciliation ProjectV2 facultative. Le statut ProjectV2 est une projection
  de suivi, pas une approbation ni une autorisation d'admission.
- **État runtime :** statut, nombre d'intakes, dernier reçu, dernière
  réconciliation et erreurs.
- **Contexte :** schéma
  `missipy.poubelle_component_context.v1`, configuration GitHub,
  association ProjectV2 et capacités d'intake.
- **À modéliser :** les contrats d'intake, de filiation et de persistance sont
  des invariants de spécialisation. Les identifiants de dépôt et de projet sont
  des paramètres d'instance. L'autorité d'approbation et l'admission ne doivent
  pas être ajoutées aux capacités du composant.

### 3.3 SDFResearchSpecialistComponent

- **Source :** `src/context/sdf_research_specialist_component_0301.py`.
- **Archétype cible :** Specialist ; spécialisation candidate
  `ResearchSpecialistMeta`.
- **Identité :** référence fixe `component:sdf` dans le modèle actuel.
- **Configuration d'instance :** `llm_access_bindings`, tuples
  `(model_ref, component_ref, qualification)` validés et uniques ;
  `executor_component_refs`, références de composants typées et uniques ;
  `qdrant_memory_enabled`, booléen.
- **Communication :** reçoit sa propre façade cellulaire et vérifie l'accès
  DataBlock requis. Il construit des clients cellulaires pour les modèles LLM,
  E5 et Qdrant à partir des références déclarées. Il ne reçoit pas de
  références Python vers les composants pairs.
- **Entrées :** GitExchange peut transmettre un candidat afin que le SDF décide
  de solliciter Poubelle ; Poubelle transmet ensuite les données d'intake
  autorisées au SDF. Les deux chemins ont des contrats distincts.
- **Travail :** `tick()` attend un signal et ne constitue pas un moteur
  périodique d'analyse. Les invocations sont déclenchées par les messages
  cellulaires prévus.
- **État runtime :** statut, compteurs de réception/refus, dernier reçu,
  références de run/candidat, catalogues et blueprints de laboratoires,
  références d'espace/profils mémoire et reçus de provisionnement.
- **Contexte :** schéma
  `missipy.sdf.specialist_component_context.v1`, capacités, références
  d'exécutants, état de liaison des clients et état mémoire.
- **À modéliser :** mission scientifique, capacités requises et contrats
  d'invocation. Les références des composants consommateurs, les modèles
  LLM activés et l'activation mémoire sont des choix d'instance/de composition,
  pas des valeurs globales héritées. Le SDF reste le spécialiste racine ; les
  exécutants Love et les services restent indépendants.

### 3.4 LocalProcessComponent

- **Source :** `src/context/local_process_component_0289.py`.
- **Archétype cible :** Executor ; spécialisation candidate
  `ProcessExecutorMeta`.
- **Identité :** référence fixe `component:local-process`.
- **Configuration/topologie :** `parent_component_ref` (par défaut
  `component:poubelle`), `allowed_caller_component_refs`,
  `repository` optionnel, `cgroup_path` optionnel et
  `cgroup_mount_point`.
- **Validation :** références de composants typées ; appelants uniques ; le
  parent est inclus dans la liste des appelants ; chemins cgroup normalisés ;
  point de montage absolu et existant.
- **Communication :** `on_cell_message()` contrôle à la fois
  `event.source`, les métadonnées de l'appelant, la référence d'exécution,
  l'identifiant de corrélation et le canal cancellable de requête/réponse.
- **Travail :** `initialize()` passe à l'état prêt ; `tick()` reste en
  attente ; chaque requête autorisée lance une opération locale bornée.
- **État runtime :** processus actifs, compteurs de placement cgroup,
  exécutions terminées, échouées ou annulées.
- **À modéliser :** type d'opérations exécutables, exigences de frontière de
  processus et contraintes de sécurité. Le parent hiérarchique n'est pas une
  permission ; l'allowlist est un contrat de sécurité explicite. La relation
  parent/enfant appartient au placement runtime, pas à l'héritage de classe.
  Le calcul d'un chemin cgroup ne prouve pas à lui seul l'application effective
  d'une isolation par le noyau.

### 3.5 ConfiguredLaboratoryComponent

- **Source :** `src/context/configured_laboratory_component_0289.py`.
- **Archétype cible :** Laboratory ; spécialisation candidate
  `DeclaredLaboratoryMeta`.
- **Identité :** `laboratory_id` normalisé ; le nom de composant et la
  référence laboratoire sont calculés à partir de cet identifiant.
- **Configuration d'instance :** `configuration` déjà chargée par
  `application main()`, `config_digest`, `config_path`.
- **Valeurs déclaratives :** référence, nom d'affichage, domaine, rôle,
  capacités, état activé, logiciels et sondes. Elles sont lues depuis la
  configuration et appliquées à l'initialisation.
- **Travail :** `initialize()` valide la configuration et les sondes logicielles.
  Le composant expose l'environnement et des informations de disponibilité ;
  il ne constitue pas un moteur général d'exécution scientifique.
- **État runtime :** disponibilité, erreurs de configuration, instant
  d'observation et mises à jour de contexte.
- **Communication :** point d'entrée cellulaire pour les messages prévus par
  le composant ; son schéma de contexte décrit le laboratoire déclaré.
- **À modéliser :** structure déclarative du laboratoire, types de capacités,
  prérequis et contrats de sondes. Les valeurs d'un laboratoire particulier
  sont des propriétés d'instance. La métaclasse ne doit ni charger un fichier
  arbitraire ni transformer une configuration en code exécutable.

### 3.6 LoveConceptAffectSpecialistComponent

- **Source :** `src/context/love_concept_affect_specialist_component_0289.py`.
- **Archétype cible :** Executor ; spécialisation candidate
  `CapabilityExecutorMeta`.
- **Identité :** référence fixe propre à l'exécutant Love concept/affect.
- **Configuration d'instance :** `idle_interval_seconds`, strictement
  positif.
- **Communication :** reçoit DataBlock access depuis son proxy. Le message
  d'exécution exige un émetteur Scheduler, un statut d'admission, une référence
  de réservation, une référence de tâche et un bloc de texte d'étude conforme
  au schéma attendu.
- **Travail :** `tick()` attend ; le travail est exécuté sur demande admise.
- **État runtime :** nombre de visites terminées et échouées.
- **Contexte :** capacités conceptuelles/affectives, laboratoire d'exécution,
  backend lexical standard et indication que ce chemin n'utilise pas OpenVINO.
- **À modéliser :** contrat d'entrée/sortie et capacité exécutée. Le contrôle
  d'admission reste celui du Scheduler ; le composant ne devient pas un
  spécialiste racine et n'acquiert pas de cycle de vie détenu par le SDF.

### 3.7 LoveRelationalDynamicsSpecialistComponent

- **Source :**
  `src/context/love_relational_dynamics_specialist_component_0290.py`.
- **Archétype cible :** Executor ; spécialisation candidate
  `CapabilityExecutorMeta`.
- **Identité :** référence fixe propre à l'exécutant Love de dynamique
  relationnelle.
- **Configuration d'instance :** `idle_interval_seconds`, strictement
  positif.
- **Communication :** même famille de frontière DataBlock et de contrôle
  d'admission que l'exécutant conceptuel/affectif ; le schéma de commande, le
  traitement et le résultat restent spécifiques.
- **Travail :** `tick()` attend ; le composant traite une continuation
  adressée et admise.
- **État runtime :** compteurs de visites terminées et échouées.
- **Contexte :** capacités de dynamique relationnelle et de validation
  d'analyse des sources, provider et backend déclarés.
- **À modéliser :** le socle commun réel de l'exécuteur Love peut être porté par
  `CapabilityExecutorMeta`, avec des contrats I/O spécialisés. Ne pas fusionner
  les deux algorithmes ni faire hériter l'un de l'autre.

### 3.8 LovePostgreSqlAuthorityComponent

- **Source :** `src/context/love_postgresql_authority_component_0287.py`.
- **Archétype cible :** Service ; spécialisation candidate
  `DataAuthorityMeta`.
- **Identité :** référence fixe `component:love-postgresql-authority`.
- **Configuration d'instance :** `binding_factory` et
  `idle_interval_seconds`.
- **Liaison :** `initialize()` crée et valide un unique
  `LovePostgreSqlAuthorityBinding`. La propriété `binding` expose le
  binding initialisé et refuse l'accès si celui-ci est fermé ou absent.
- **Communication :** accès DataBlock et façade cellulaire ; l'identité
  cellulaire et les relations de spécialiste servent notamment à autoriser les
  écritures mémoire. Les opérations arrivent par messages cellulaires typés.
- **Travail :** service à la demande ; `tick()` attend entre les requêtes.
- **État runtime :** connexion/binding, état de fermeture et ressources
  associées ; ces éléments ne sont pas des propriétés héritables.
- **À modéliser :** rôle d'autorité de données, opérations exposées,
  contrats transactionnels et politique d'autorisation. La fabrique de binding
  est une dépendance d'initialisation, jamais un attribut de classe partagé.

### 3.9 LLMAccessComponent

- **Source :** `src/context/llm_access_component_0302.py`.
- **Archétype cible :** Service ; spécialisation candidate
  `GenerativeModelAccessMeta`.
- **Identité :** `component_ref` fourni à l'instance ; un composant sert un
  seul modèle configuré.
- **Configuration d'instance :** `LLMAccessModelBinding` contenant
  `model_ref`, runtime, qualification (`experimental` ou `qualified`) et
  révision du modèle ; `allowed_caller_component_refs` explicite ;
  `max_prompt_chars` positif.
- **Composition locale :** un `BackendRegistry` et un
  `InferenceAdapter` dédiés au runtime de ce modèle.
- **Communication :** DataBlock read/create/release ; requêtes cellulaires
  authentifiées par appelant, modèle, référence de requête et métadonnées.
- **Travail :** `initialize()` évalue la disponibilité du modèle ;
  `finalize()` ferme le runtime ; `tick()` attend.
- **État runtime :** statut du composant et du modèle, nombre de générations,
  échecs et dernière référence de requête.
- **Valeur calculée :** `cell_binding` expose le triplet
  `(model_ref, component_ref, qualification)`.
- **À modéliser :** contrat d'accès génératif et limites de prompt. Le modèle,
  sa révision, sa qualification et sa liste d'appelants sont propres à
  l'instance. Une qualification `qualified` n'est pas déduite du simple
  chargement du runtime. Ajouter un modèle signifie ajouter une instance, pas
  élargir une instance multi-modèles.

### 3.10 SpecialistE5EmbeddingComponent

- **Source :** `src/context/specialist_e5_component.py`.
- **Archétype cible :** Service ; spécialisation candidate
  `EmbeddingServiceMeta`.
- **Identité :** `component_ref` et `specialist_ref` fournis à
  l'instance ; chaque spécialiste dispose de son composant E5 dédié.
- **Configuration d'instance :** `runtime_factory`,
  `scope_authorizer`, `memory_space_reader` optionnel et
  `max_text_bytes` positif.
- **Communication :** DataBlock create/read/release et façade cellulaire ;
  le scope authorizer peut être lié à cette façade. Un lecteur PostgreSQL
  cellulaire est construit si aucun lecteur n'est injecté.
- **Travail :** runtime E5 initialisé paresseusement et protégé par un verrou ;
  `tick()` reste en attente périodique. Les commandes cellulaires traitent
  l'embedding query/passage et l'identité du runtime.
- **État runtime :** runtime chargé ou non, erreur de chargement, statut,
  compteurs reçus/terminés/échoués, dernière requête et dernier rôle.
- **À modéliser :** service d'embedding, identité spécialiste, formats
  d'entrée/sortie, limites de données et contrat d'autorisation mémoire.
  L'identité et le scope ne doivent pas être hérités depuis un autre composant ;
  le runtime et son authorizer sont des dépendances d'instance.

### 3.11 SpecialistMemoryQdrantComponent

- **Source :** `src/context/specialist_memory_qdrant_component.py`.
- **Archétype cible :** Service ; spécialisation candidate
  `VectorMemoryServiceMeta`.
- **Identité :** référence fixe du service mémoire partagé.
- **Configuration d'instance :** `binding_factory`,
  `embedding_space_ref` optionnel, `scope_authorizer`,
  `idle_interval_seconds`.
- **Liaison :** le binding Qdrant est créé et validé à l'initialisation ;
  la propriété `binding` refuse l'accès avant initialisation. La façade
  DataBlock est requise et la façade cellulaire peut être transmise à
  l'authorizer.
- **Communication :** commandes cellulaires typées, avec DataHandle/memfd,
  opérations `recall` et `project`, validation du périmètre mémoire et
  réhydratation SQL requise.
- **Travail :** service à la demande ; `tick()` attend.
- **État runtime :** binding, configuration effective, cible de collection,
  dimensions, opérations demandées et état de transport.
- **À modéliser :** contrat de projection/rappel vectoriel et contraintes de
  scope. Qdrant est le service partagé, contrairement au composant E5 dédié
  par spécialiste. La fabrique et l'authorizer ne sont pas hérités.

### 3.12 KernelTelemetry

- **Source :** `src/observability/kernel_telemetry.py`.
- **Archétype cible :** Observer ; spécialisation candidate
  `KernelObserverMeta`.
- **Identité :** nom fixe sur la classe.
- **Configuration d'instance :** exécutable (par défaut `bpftrace`),
  `event_half_life_seconds` fini et positif, `max_history` positif.
- **Travail :** maintient le lecteur de flux bpftrace ; observe les événements
  de cycle de vie de processus fork/exec/exit et accumule les observations.
  Les lots détaillés sont sélectionnés explicitement par message cellulaire ;
  ils ne sont pas publiés automatiquement.
- **Communication :** requêtes de statut, snapshot de processus et sélection
  bornée d'événements ; accusés de réception explicites.
- **État runtime :** processus suivis, historique borné, événements acquittés,
  état du processus lecteur et erreurs.
- **Contexte :** disponibilité, fraîcheur, source bpftrace, événements et
  capacités observés.
- **À modéliser :** famille de source, événements observables, limites
  d'historique et interface de sélection. Les événements collectés et leur
  fraîcheur appartiennent à l'instance, jamais au modèle de classe.

### 3.13 LinuxHardwareCollector

- **Source :** `src/observability/linux_hardware_collector.py`.
- **Archétype cible :** Observer ; spécialisation candidate
  `HardwareObserverMeta`.
- **Identité :** référence hôte calculée à partir du nom de machine ; ce n'est
  pas une identité de classe à hériter.
- **Configuration d'instance :** `sys_root`, `interval_seconds` positif,
  `max_history` positif.
- **Travail :** `tick()` échantillonne périodiquement les informations
  accessibles sous sysfs. L'échantillonnage met à jour la mémoire Python ;
  la publication des snapshots et historiques est déclenchée par requête.
- **Communication :** demandes cellulaires de snapshot, métriques et
  historique, avec pagination/limites.
- **État runtime :** dernière mesure, cellules de ressources, historique
  borné, échantillons acquittés et erreurs.
- **Contexte :** hôte, source, cadence, état du dernier échantillon, compteurs
  de métriques, capacité d'historique.
- **À modéliser :** famille de mesures, provenance sysfs, unités, fraîcheur et
  contrat de sélection. `host_ref`, les mesures et la fraîcheur sont des
  valeurs calculées/runtime, pas des attributs de métaclasse.

## 4. Matrice transversale des propriétés candidates

| Domaine de propriété | Exemples réellement observés | Portée cible | Règle initiale |
|---|---|---|---|
| Référence de modèle et version | Référence/version de la définition générée | Modèle | Identité de définition, pas une valeur d'instance |
| Identité d'instance | `name`, `component_ref`, `host_ref` | Instance/calculée | `never` |
| Archétype et spécialisation | Service, Specialist, Integration, Executor, Observer, Laboratory | Modèle | Parent métaclassique unique |
| Capacités contractuelles | `capabilities`, opérations et formats I/O | Modèle + instance publiée | `default` ou `override` explicite ; aucune union implicite |
| Paramètres fonctionnels | Dépôt, branche, référence spécialiste, espace d'embedding | Instance | `never` par défaut ; un défaut de modèle peut utiliser `default` |
| Configuration technique | Cadence, taille maximale, exécutable, chemin sysfs/cgroup | Instance | `never` ; valeur par défaut typée seulement si prévue par le modèle |
| Dépendances d'initialisation | Binding/runtime factory, reader, authorizer, callbacks | Déploiement/instance | `never` |
| Autorisations | Appelants autorisés, scopes, opérations autorisées | Sécurité d'instance/runtime | `intersect` seulement pour une restriction explicitement hiérarchique ; jamais d'élargissement hérité |
| Relation parent/enfant | Parent LocalProcess, autres placements | Topologie runtime | `never` dans l'héritage de classe |
| Budget relatif | Parts CPU, mémoire, I/O, PID | Placement runtime | `multiply` dans l'ascendance, selon le contrat existant |
| Plafond de ressource | Limites maximales déclarées | Modèle/placement | `minimum` si la sémantique est bien un plafond |
| Observabilité | Attributs observés, compteurs publiés, événements | Modèle + état instance | Déclaration typée ; pas de fusion implicite des attributs observés actuels |
| Cycle de vie et activité | Mode périodique, à la demande, attente, backend lecteur | Contrat de modèle | Déclaration vérifiable ; l'exécution reste dans `ComponentProxy` |
| État opérationnel | Statut, erreurs, handles, processus, reçus, compteurs | Runtime | `never` |
| Résultat calculé | `cell_binding`, disponibilité, fraîcheur, snapshot | Calculée/runtime | Lecture seule ; `never` |

Les règles ci-dessus sont un premier classement, non une autorisation de
propagation automatique. En particulier, `intersect` ne doit s'appliquer qu'à
un ensemble dont la sémantique de restriction est démontrée. Une liste
d'appelants d'une instance n'est pas automatiquement une propriété héritée de
classe.

## 5. Contrats communs qui méritent une vérification par ComponentMeta

Les éléments suivants ont des répétitions concrètes suffisantes pour justifier
un contrat déclaratif ou une validation commune. Ils ne justifient pas de
déplacer la logique métier dans une superclasse runtime.

1. **Identité de définition et d'instance.** Distinguer une référence/version
   de modèle, l'identité propre de l'instance et les références calculées.
   Les noms fixes actuels et les identités fournies à l'initialisation montrent
   qu'une convention unique reste à préciser.
2. **Contrat de cycle de vie.** Vérifier les hooks réellement requis et la
   forme du générateur `tick()`. Le mode d'activité (polling, attente,
   traitement du flux) peut être déclaré ; il ne doit pas créer un scheduler
   interne.
3. **Profil de communication.** Déclarer les façades nécessaires :
   cellulaire, DataBlock/memfd, ou les deux. Vérifier la signature et le
   caractère obligatoire de `on_cell_message()` sans l'exiger des composants
   uniquement émetteurs, comme GitExchange.
4. **Contrat de commande et de résultat.** Déclarer les types de message,
   schémas, opérations, réponses et contraintes DataHandle. Le dispatch et
   l'autorisation runtime restent dans les composants, leurs façades et
   Scheduler B.
5. **Capacités déclarées.** Distinguer la déclaration du modèle, la capacité
   configurée de l'instance et la disponibilité effectivement observée. La
   déclaration ne vaut ni admission, ni permission, ni preuve opérationnelle.
6. **Observabilité.** Déclarer les propriétés exposées et leurs types sans
   transformer les compteurs ou historiques mutables en propriétés héritées.
7. **Profil de ressources et frontière de processus.** Déclarer des exigences
   ou limites de modèle ; conserver le calcul de placement et de budget au
   Registry/Scheduler B. Une déclaration cgroup ne prouve pas l'isolation OS.

## 6. Similarités réelles et frontières à préserver

### Similarités à exploiter

- Les deux exécutants Love partagent un contrat d'exécution admise, une entrée
  DataHandle, une façade DataBlock, un traitement à la demande et des compteurs
  de résultat. Ils peuvent partager `CapabilityExecutorMeta`, sans partager
  leurs commandes métier ou leurs algorithmes.
- Les deux Observers exposent des historiques bornés et des interfaces
  cellulaires de consultation. Ils peuvent partager des propriétés de
  capacité d'observation et de rétention, mais leurs sources, unités, notions
  de fraîcheur et formats d'échantillons restent spécifiques.
- Les services PostgreSQL, LLM, E5 et Qdrant utilisent des requêtes
  cellulaires et/ou DataHandle. Cette ressemblance de transport n'efface pas
  leurs différences d'autorité, de propriété du runtime, de sécurité et de
  cycle de vie.
- Les validateurs de références typées, les schémas d'opération et les
  contrats de réponses peuvent être décrits par des facettes déclaratives
  lorsqu'une règle identique est démontrée.

### Similarités trompeuses à ne pas fusionner

- **GitExchange et Poubelle :** tous deux touchent GitHub, mais GitExchange
  surveille/publie les artefacts d'échange tandis que Poubelle possède l'intake,
  la filiation Issue et la projection ProjectV2. Le chemin métier reste
  GitExchange → SDF → Poubelle.
- **Poubelle et LocalProcess :** Poubelle demande des opérations locales, mais
  LocalProcess est un composant autonome. Son parent hiérarchique ne remplace
  pas l'autorisation explicite de GitExchange comme appelant additionnel.
- **SDF et exécutants Love :** le SDF est le spécialiste racine ; les deux
  exécutants sont des composants standard indépendants. Le SDF ne possède ni
  leurs instances ni leurs proxies.
- **LLM, E5 et Qdrant :** LLM est une instance par modèle, E5 une instance
  dédiée par spécialiste et Qdrant un service mémoire partagé. Ne pas créer
  une classe ou une instance multi-rôles pour les uniformiser.
- **Laboratoire configuré et moteur de recherche :** le laboratoire actuel
  décrit une configuration et son environnement logiciel ; il ne réalise pas
  à lui seul l'exécution scientifique préparée par le SDF.
- **KernelTelemetry et LinuxHardwareCollector :** les deux observent la
  machine, mais l'un collecte des événements de processus via bpftrace et
  l'autre des mesures matérielles via sysfs. Leur modèle commun doit rester
  limité aux invariants d'observation démontrés.

## 7. Carte des tests existants

Les tests présents dans l'arbre audité couvrent les composants et certains
contrats associés :

| Composant | Tests directement associés ou pertinents |
|---|---|
| GitExchange | `tests/context/test_git_exchange_component_0289.py`, tests watcher/processor/artifact |
| Poubelle | `tests/context/test_poubelle_component_0308.py` |
| SDF | `tests/context/test_sdf_intake_invocation_0301.py`, tests catalogues/laboratoires/mémoire, `tests/test_sdf_research_specialist.py` (moteur pur, pas la classe runtime) |
| LocalProcess | `tests/context/test_local_process_component_0289.py`, `tests/context/test_local_process_cgroup_launcher.py` |
| ConfiguredLaboratory | `tests/context/test_configured_laboratory_component_0289.py`, `tests/context/test_configured_laboratory_component_proxy_0289.py` |
| LoveConceptAffect | `tests/context/test_love_concept_affect_specialist_component_0289.py` |
| LoveRelationalDynamics | `tests/context/test_love_relational_dynamics_specialist_component_0290.py` |
| PostgreSQL authority | `tests/context/test_love_postgresql_authority_component_0287.py` et tests du binding |
| LLMAccess | `tests/context/test_llm_access_component_0302.py` |
| E5 | `tests/context/test_specialist_e5_component.py` |
| Qdrant | `tests/context/test_specialist_memory_qdrant_component.py` et test du client cellulaire |
| KernelTelemetry | `tests/observability/test_kernel_telemetry.py` |
| LinuxHardwareCollector | `tests/observability/test_linux_hardware_collector.py` |

Les tests de `ComponentProxy`, de hiérarchie et de budgets restent des tests
du socle runtime partagé, pas des tests de propriétés des modèles outils.
Aucun test dédié à la génération récursive des métaclasses ou aux descripteurs
génératifs n'existe dans cet état du dépôt.

La dernière validation locale communiquée pour le parcours GitExchange →
SDF → Poubelle reste : Ruff propre et 5 tests passés dans
`tests/context/test_git_exchange_component_0289.py`. Elle valide ce parcours
cellulaire, pas le futur contrat génératif.

## 8. Décisions à prendre avant d'écrire les métaclasses

L'inventaire conduit aux décisions de conception suivantes. Elles doivent être
tranchées avant de déplacer les constructeurs ou de générer les classes.

1. **Amorçage Python :** établir la compatibilité explicite entre
   `ComponentMetaFactoryMeta`, `ComponentMeta`, `ABCMeta` et
   `ObservableObject`. Préserver l'abstraction de `Component` et les
   instruments d'exécution actuels.
2. **Identité :** définir séparément `model_ref`, version/digest de modèle,
   `component_ref` d'instance et attribut Python historique `name`.
   Décider comment les composants à identité fixe et ceux dont l'identité est
   fournie à l'initialisation satisfont le même contrat.
3. **Schéma d'instance :** séparer les paramètres validés de modèle des
   factories, readers, authorizers et bindings de déploiement. Ne pas imposer
   un constructeur universel ni injecter les dépendances dans la métaclasse.
4. **Interfaces cellulaires :** déclarer les besoins exacts par profil :
   émission seule, réception de commandes, accès DataBlock, accès d'identité
   cellulaire, ou combinaison. Les liaisons restent fournies par le proxy.
5. **Capacités et sécurité :** séparer capacité déclarée, disponibilité,
   permission, appelant autorisé et admission Scheduler. Aucune de ces notions
   ne doit être inférée d'une simple relation d'héritage.
6. **État et contexte :** définir les schémas de contexte sans faire des
   dictionnaires runtime hétérogènes des propriétés de classe. Les compteurs,
   handles, erreurs, connexions et résultats restent propres aux instances.
7. **Facettes :** n'en créer que pour un contrat transversal prouvé. Les
   besoins de communication, de DataHandle, d'observation ou de validation
   peuvent devenir des facettes ; ils ne justifient pas un héritage multiple de
   métaclasses.
8. **Migration :** commencer par des tests de conformité de la métaclasse et
   des descripteurs sans migrer toutes les classes. Migrer ensuite un composant
   pilote et garder les parcours réels Scheduler B/ComponentProxy comme
   régressions.

## 9. Ordre de travail recommandé

1. Finaliser le schéma commun d'identité, de propriété et de portée
   (modèle/instance/runtime/calculée).
2. Définir les contrats de communication et d'activité vérifiables.
3. Spécifier les propriétés partagées des deux exécutants Love, puis celles
   des Observers, en gardant leurs différences métier.
4. Spécifier les propriétés des spécialisations Service sans fusionner les
   quatre services.
5. Prendre SDF, GitExchange, Poubelle, LocalProcess et Laboratory comme
   modèles de contrats distincts, avec leurs facettes explicites.
6. Écrire les tests de génération récursive, de validation, d'héritage et de
   refus des combinaisons incompatibles.
7. Seulement après ces preuves, commencer la migration progressive des
   composants concrets.

Aucune étape de cet ordre n'autorise la création d'un Scheduler, EventBus,
Registry, proxy, bus, worker, queue ou runtime parallèle. Les composants
restent des instances autonomes composées et pilotées par Scheduler B.
