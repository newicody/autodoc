# Contrat d'adaptabilité — intégration du runtime durable au Scheduler canonique B

**Statut :** décision d'architecture validée ; contrat de migration documentaire, intégration non encore réalisée.  
**Branche :** `docs/unification-027x`  
**Références normatives :** `doc/history/code-rules/code_rule.md`, `doc/DEVELOPMENT_CONTRACT.md`.  
**État du code examiné :** chemins OpenRC B et externally-managed A présents simultanément comme constructions distinctes.

## 1. Décision

Le Scheduler construit par `build_autonomous_scheduler()` dans
`src/context/autonomous_scheduler_openrc_service_0289.py` est conservé comme
Scheduler canonique de MissiPy. Ses composants et son environnement restent la
base du runtime :

- Scheduler, PriorityQueue, Dispatcher, EventBus et Registry ;
- SchedulerTelemetry ;
- KernelTelemetry et LinuxHardwareCollector, exposés au noyau via
  ComponentProxy ;
- service de cycle de vie OpenRC ;
- Cell Lens et watcher Git Exchange, composés dans
  `tools/run_autonomous_scheduler_openrc_0289.py`.

Le Scheduler construit dans
`love_externally_managed_installed_backend_foundation_0287.py` est supprimé
du chemin final. La fondation A ne conserve que la responsabilité de construire
et posséder les ressources durables et les adaptateurs : autorité PostgreSQL,
ports SQL, projection/rappel Qdrant, pipeline OpenVINO/E5, profils et callbacks
de fermeture.

Les implémentations de A sont réutilisées lorsqu'elles sont compatibles. Leurs
contrats, validations, adaptateurs et garanties ne doivent pas être dégradés
pour faciliter le raccordement. C'est leur composition qui s'adapte aux
contrats du Scheduler B.

## 2. Invariants non négociables

1. Un seul Scheduler est construit et actif dans le processus.
2. Le Scheduler B demeure l'unique autorité d'admission, de politique, de
   priorité, de lancement, de dispatch, de continuation et de cycle de vie.
3. Il n'existe qu'un seul EventBus, Dispatcher, Registry et PriorityQueue pour
   ce Scheduler. Aucune fondation, fabrique ou runtime adapté ne les recrée.
4. Les composants runtime sont exposés par les ComponentProxy et enregistrés
   dans le Registry B. Aucun composant n'est démarré par un gestionnaire
   parallèle.
5. EventBus transporte les messages cellulaires et les événements observables ;
   il ne prend aucune décision d'admission ou d'orchestration.
6. PostgreSQL reste l'autorité durable. Qdrant reste une projection de
   recherche/rappel reconstructible ; OpenVINO/E5 reste un adaptateur explicite
   chargé à sa frontière. Aucun de ces backends ne devient une dépendance du
   noyau ou du Scheduler.
7. Le watcher et les receivers restent des composants de composition
   applicative. Ils soumettent des propositions au Scheduler B ; ils
   n'admettent, ne sélectionnent et ne lancent jamais directement une tâche.
8. Cell Lens reste passif et observe l'EventBus B.
9. Les ressources ouvertes par A sont fermées par leurs propriétaires, y
   compris en cas d'échec partiel du bootstrap. Aucun second backend ou
   connexion SQL n'est ouvert pour contourner une ressource déjà possédée.
10. Aucun nouveau manager, orchestrateur, registre, bus ou protocole n'est
    introduit pour réaliser cette migration.

## 3. Répartition des responsabilités

| Surface | Conservation / adaptation |
|---|---|
| `build_autonomous_scheduler()` | Conservé comme unique constructeur du Scheduler et de sa pile B. |
| `AutonomousSchedulerOpenRcService` | Conservé comme propriétaire du démarrage/arrêt du Scheduler B. |
| `KernelTelemetry`, `LinuxHardwareCollector` | Conservés et enregistrés une seule fois dans le Registry B. |
| `AutonomousSchedulerCellLens0289` | Conservé ; reçoit le Scheduler/EventBus B. |
| `GitExchangeArtifactWatcher` | Conservé comme tâche applicative sœur du service ; ne possède aucun Scheduler. |
| `GitExchangeServerProcessor`, receivers et intake | Adaptés pour recevoir le Scheduler B et, pour l'intake durable, l'autorité PostgreSQL A. |
| Fondation externally-managed A | Devient une fondation de ressources/adaptateurs ; ne construit plus de Scheduler, Dispatcher, EventBus, Registry ou queue. |
| Binding et composition durable A | Réutilisés, mais reçoivent explicitement le Scheduler B et vérifient son identité au lieu de créer une pile parallèle. |
| Bootstrap des handlers A | Enregistre les handlers/capacités dans le Dispatcher/HandlerCatalog réellement utilisé par B, sans remplacer ses contrats. |
| Runtime durable A | Réutilise le Scheduler B et les stores/transactions A ; son travail doit entrer dans le chemin d'exécution Scheduler existant. |
| `GitHubResearchLoveOpenRcSchedulerService` | Service OpenRC alternatif existant à auditer ; ne doit pas devenir un second propriétaire du cycle de vie à côté de `AutonomousSchedulerOpenRcService`. Réutiliser ses contrats utiles, pas sa boucle concurrente sans preuve de nécessité. |

## 4. Contrat d'injection de la fondation

La fondation A reçoit le Scheduler déjà construit par B. Elle ne crée aucune
partie de sa pile d'orchestration.

Elle réutilise les objets appartenant au Scheduler injecté :

- `scheduler` : instance retournée par `build_autonomous_scheduler()` ;
- `scheduler.dispatcher` : Dispatcher canonique ;
- `scheduler.event_bus` : EventBus canonique ;
- `scheduler.registry` : Registry canonique.

Les ports PostgreSQL, Qdrant et OpenVINO sont construits indépendamment de la
pile du noyau, puis assemblés autour de ces objets. Les références
`scheduler_ref` et les attestations doivent être cohérentes avec l'instance
injectée. Une divergence d'identité ou de référence fait échouer la composition
fermée.

La fonction actuelle `_build_scheduler_stack()` dans la fondation A ne doit
plus être appelée dans le chemin migré. La fonction
`build_github_research_love_externally_managed_installed_components()` ne doit
plus déclencher indirectement une construction de Scheduler : elle reçoit la
pile B ou la fondation déjà construite et ne compose que les ports manquants.

## 5. Raccordement des capacités A dans B

Le raccordement suit les frontières déjà présentes :

1. **Autorité durable** : injecter l'`authority_store`, le
   `command_store`, les transactions de lancement et d'exécution issus de la
   connexion PostgreSQL A déjà ouverte.
2. **Handlers** : réutiliser le bootstrap et le catalogue typé A ; enregistrer
   les handlers dans le Dispatcher B, avec les contrats d'exécution, politiques,
   idempotence et cycle de vie existants. Une capacité absente du catalogue réel
   ne doit pas être inventée.
3. **Continuation** : réutiliser `SchedulerDurableContinuationStore` et les
   transactions SQL existantes. La continuation reste une décision Scheduler,
   pas une boucle d'exécution parallèle détenue par la fondation.
4. **Recherche sémantique** : raccorder les adaptateurs OpenVINO/E5 et Qdrant
   derrière les ports existants. PostgreSQL garde les identités, révisions et
   résultats durables ; Qdrant ne devient jamais l'autorité.
5. **Git Exchange** : conserver le watcher B. Brancher le callback
   `copilot_server_plan` vers l'intake de projet validé ; injecter le même
   Scheduler B et l'autorité PostgreSQL A. La persistance SQL précède la
   publication d'une proposition au Scheduler.
6. **Observations** : raccorder les observations durables et les publications
   cellulaires au même runtime et à l'EventBus B. Cell Lens reste un observateur
   passif.
7. **Fermeture** : arrêter le watcher et les observateurs, arrêter le Scheduler
   B, puis fermer exactement une fois les ressources PostgreSQL/Qdrant possédées
   par la fondation, en préservant les erreurs primaires et secondaires.

Le `run_tick()` du runtime A et la boucle de tick de
`GitHubResearchLoveOpenRcSchedulerService` ne doivent pas être simplement
superposés à `Scheduler.run()`. Leur rôle doit être ramené aux tâches,
handlers et mécanismes de continuation déjà exécutés par B. Toute exception
doit être justifiée par le code et les tests, sans créer une seconde autorité.

## 6. Ordre de migration

1. Caractériser les contrats B et figer les tests de son constructeur, de son
   service OpenRC, de ses composants, de Cell Lens et du watcher.
2. Extraire de la fondation A la construction des seules ressources durables ;
   injecter le Scheduler B et réutiliser son Dispatcher/EventBus/Registry.
3. Adapter le binding et la composition durable A à cette fondation injectée.
4. Raccorder le bootstrap des handlers et la continuation au chemin Scheduler B.
5. Raccorder l'intake Git Exchange et les observateurs au même ensemble
   d'instances.
6. Valider le démarrage, l'exécution, l'arrêt et le nettoyage en cas d'échec.
7. Supprimer le constructeur de Scheduler A, ses imports et ses chemins
   devenus inutiles, après preuve qu'aucun appelant ne les utilise.
8. Mettre à jour la roadmap et les diagrammes pour décrire le code effectivement
   raccordé.

Une étape ne doit pas être déclarée terminée sur la seule présence de ses
classes ou contrats : le chemin vivant doit être testé.

## 7. Preuves d'acceptation

Les tests doivent démontrer au minimum :

- un seul appel au constructeur B et aucune construction de Scheduler dans la
  fondation A ;
- identité objet stricte du Scheduler, Dispatcher, EventBus et Registry entre
  le lanceur, le service, la fondation, le runtime, Cell Lens, le watcher et
  l'intake, selon les surfaces qui les utilisent ;
- absence de double enregistrement ou de double démarrage de
  KernelTelemetry/LinuxHardwareCollector ;
- une seule connexion PostgreSQL et une seule instance du client Qdrant, avec
  fermeture correcte ;
- handlers réellement enregistrés dans le Dispatcher/HandlerCatalog B et
  exécutés par le chemin Scheduler ;
- persistance PostgreSQL avant soumission de la proposition Git Exchange ;
- absence de lancement direct depuis le watcher, Copilot, les laboratoires ou
  les adaptateurs ;
- arrêt coopératif et nettoyage après arrêt normal comme après échec partiel ;
- tests de règles vérifiant qu'aucun second Scheduler, bus, dispatcher ou
  registre n'est construit par les composants A adaptés.

## 8. État de départ constaté

Le code examiné montre deux chemins distincts :

- B : `tools/run_autonomous_scheduler_openrc_0289.py` appelle
  `build_autonomous_scheduler()`. Ce constructeur crée EventBus, Dispatcher,
  Registry, PriorityQueue et Scheduler, puis enregistre KernelTelemetry et
  LinuxHardwareCollector. Le lanceur branche Cell Lens, le processor Git et le
  watcher sur cette instance.
- A : `build_love_externally_managed_installed_backend_foundation()` appelle
  `_build_scheduler_stack()`, qui crée un autre EventBus, Dispatcher, Registry,
  PriorityQueue et Scheduler, puis ouvre PostgreSQL, Qdrant et OpenVINO.
  Le binding durable construit cette fondation puis compose ses ports autour
  d'elle. Le runtime A reçoit ensuite le Scheduler de cette fondation.

La composition durable A réutilise bien sa fondation et sa connexion PostgreSQL
à l'intérieur de son propre chemin ; elle ne réutilise pas pour autant le
Scheduler B. Le lanceur B ne possède actuellement pas l'autorité PostgreSQL
A et son watcher ne configure pas encore le callback d'intake durable du plan
Copilot. Les deux chemins ne sont donc pas encore réunifiés.

**État :** contrat validé ; migration non commencée. Aucune preuve actuelle
n'établit encore le runtime unifié.
