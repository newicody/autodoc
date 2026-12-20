# Contrat d'adaptabilité — intégration des composants A au Scheduler canonique B

**Statut :** décision d'architecture validée ; intégration non encore réalisée.  
**Branche :** `docs/unification-027x`  
**Références normatives :** `doc/history/code-rules/code_rule.md`, `doc/DEVELOPMENT_CONTRACT.md`.  
**État du code examiné :** chemins OpenRC B et externally-managed A présents simultanément comme constructions distinctes.

## 1. Décision

Le Scheduler construit par `build_autonomous_scheduler()` dans
`src/context/autonomous_scheduler_openrc_service_0289.py` est conservé comme
Scheduler canonique de MissiPy. Sa pile et ses composants restent la base :

- Scheduler, PriorityQueue, Dispatcher, EventBus et Registry ;
- SchedulerTelemetry, KernelTelemetry et LinuxHardwareCollector ;
- service OpenRC, Cell Lens et watcher Git Exchange du chemin B.

Le Scheduler construit par la fondation A est abandonné après migration. En
revanche, **PostgreSQL, Qdrant et OpenVINO/E5 ne sont pas une fondation externe
au Scheduler** : ce sont des capacités à fournir sous forme de composants
MissiPy ordinaires, au même titre que les autres composants. A apporte leurs
implémentations, adaptateurs, handlers, garanties de persistance, continuation
et recherche ; ces éléments doivent être adaptés aux contrats de composants
et au chemin d'exécution de B.

La qualité et les garanties de A sont conservées lorsqu'elles respectent les
règles existantes. La migration ne consiste ni à importer le Scheduler A, ni à
faire de B un simple hôte de services externes. La composition B instancie et
raccorde les composants adaptés selon les contrats normatifs applicables.

## 2. Invariants non négociables

1. Un seul Scheduler est construit et actif dans le processus : B.
2. Le Scheduler B demeure l'unique autorité d'admission, de politique, de
   priorité, de lancement, de dispatch, de continuation et de cycle de vie.
3. Il n'existe qu'un seul EventBus, Dispatcher, Registry et PriorityQueue pour
   ce Scheduler. Aucune construction A ne les recrée.
4. Chaque composant respecte le contrat MissiPy : hooks et coroutine prévus,
   exposition au noyau via ComponentProxy, cycle de vie coopératif et
   communication inter-composants conforme aux contrats existants.
5. Les composants et backends réels sont déclarés et autorisés par les
   mécanismes prévus par les règles : notamment BackendRegistry et PolicyEngine
   lorsqu'il s'agit d'un backend réel. L'enregistrement dans le Registry du
   Scheduler ne doit pas être confondu avec l'enregistrement d'un backend ;
   chaque composant suit le mécanisme effectivement requis par son contrat.
6. EventBus transporte les messages cellulaires et événements observables ; il
   ne décide ni l'admission ni l'orchestration. Les demandes d'exécution sont
   soumises au Scheduler.
7. PostgreSQL conserve l'autorité des faits durables, budgets engagés,
   réservations confirmées et reçus transactionnels. Le composant PostgreSQL
   encapsule sa connexion, ses stores et ses transactions. Il ne sert pas à
   synchroniser les états opérationnels vivants entre composants. Ces états
   appartiennent à leurs producteurs et évoluent sur l'EventBus canonique ;
   le Scheduler en maintient une vue mémoire. Qdrant fournit une projection
   de recherche/rappel reconstructible. Le composant OpenVINO/E5 fournit
   l'encodage vectoriel explicite, notamment le profil E5 384 dimensions.
8. Aucun backend ne devient une dépendance implicite du Scheduler ou du noyau.
   Son accès passe par le composant, les adaptateurs et les contrats prévus.
9. Les composants possèdent et ferment leurs ressources selon leur cycle de
   vie. La composition B coordonne l'initialisation et l'arrêt via les
   mécanismes MissiPy existants ; aucune fondation de services parallèle ne
   possède globalement les composants.
10. Le watcher et les receivers restent des éléments de composition
    applicative. Ils soumettent des propositions au Scheduler B et ne
    décident ni admission, ni sélection, ni lancement.
11. Aucun nouveau manager, orchestrateur, registre, bus ou protocole n'est
    introduit pour réaliser cette migration.

## 3. Répartition des responsabilités

| Surface | Conservation / adaptation |
|---|---|
| `build_autonomous_scheduler()` | Conservé comme unique constructeur de la pile Scheduler B. |
| `AutonomousSchedulerOpenRcService` | Conservé pour le démarrage et l'arrêt du Scheduler B. |
| `KernelTelemetry`, `LinuxHardwareCollector` | Conservés comme composants B, sans double construction ni enregistrement. |
| Cell Lens | Conservée comme observateur passif raccordé à l'EventBus B. |
| `GitExchangeArtifactWatcher` | Conservé comme tâche applicative sœur du service ; ne possède aucun Scheduler. |
| PostgreSQL A | Adapté en composant MissiPy ; encapsule l'autorité durable et le cycle de vie de ses connexions. |
| Qdrant A | Adapté en composant MissiPy ; porte la projection et le rappel, sans devenir autorité durable. |
| OpenVINO/E5 A | Adapté en composant MissiPy ; porte l'encodage et l'accès explicite au backend d'inférence. |
| Handlers, transactions et continuation A | Adaptés aux contrats existants et exécutés dans le chemin Scheduler B. |
| Fondation externally-managed A | Sa construction de Scheduler et sa fonction de fondation globale disparaissent après migration ; ses capacités sont redistribuées dans les composants adaptés et leur composition B. |
| Binding et composition durable A | Réutilisés uniquement pour les assemblages et garanties compatibles ; ne construisent aucune pile Scheduler parallèle. |
| `GitHubResearchLoveOpenRcSchedulerService` | Service alternatif à auditer ; ses contrats utiles peuvent être réutilisés, mais pas sa boucle de ticks ni un second propriétaire du Scheduler. |

## 4. Contrat d'intégration des composants A

Les composants PostgreSQL, Qdrant et OpenVINO/E5 sont construits comme des
composants MissiPy. Ils ne sont pas remis à une fondation externe qui les
posséderait en dehors du modèle cellulaire.

Pour chacun d'eux, l'intégration doit :

- respecter les interfaces, hooks, propriétés et règles de construction des
  composants existants ;
- exposer le composant au noyau par ComponentProxy ;
- appliquer son cycle de vie coopératif (`initialize()`, `tick()`,
  `context()` et, si nécessaire, `on_cell_message(event)`) ;
- utiliser les mécanismes de déclaration, d'enregistrement et d'autorisation
  réellement prévus pour ce type de composant ou backend ;
- communiquer via les contrats existants, EventBus et proxies, sans appel
  direct d'un composant à un autre ;
- encapsuler les ressources propres au composant et les fermer lors de son
  arrêt, y compris après un échec d'initialisation ;
- ne créer ni Scheduler, ni Dispatcher, ni EventBus, ni Registry, ni manager
  parallèle.

Le composant PostgreSQL est seul propriétaire de la connexion DB-API,
des stores d'autorité et des transactions SQL. Ces objets internes ne sont
pas injectés dans les handlers, les spécialistes ou le runner. Les
consommateurs utilisent les contrats cellulaires typés exposés par
PostgreSqlCellClient, via CELL_MESSAGE, EventBus et memfd. La composition
ne transmet aucun accès SQL brut et ne crée aucune seconde connexion
concurrente.

Ce port cellulaire sert aux faits durables et aux frontières transactionnelles ;
il ne doit pas devenir un mécanisme de lecture répétée de l'état courant des
composants. La disponibilité, la charge, les capacités et l'évolution
opérationnelle sont publiées par les composants propriétaires et consommées
sur EventBus. Le Scheduler conserve une vue opérationnelle en mémoire. Les
budgets, réservations et transitions durables restent revérifiés dans les
transactions PostgreSQL au moment où ils sont engagés.

Le watcher Git Exchange et ses receivers restent indépendants de PostgreSQL :
aucune dépendance Git → PostgreSQL n'est implicite dans le Scheduler ou dans
le composant Git. Un adaptateur applicatif de projet peut utiliser séparément
une autorité durable si une fonctionnalité de persistance des propositions
Git est explicitement retenue ; ce choix ne fait pas partie du raccordement
des handlers.

Le composant Qdrant encapsule le client et les opérations de projection/rappel.
Les résultats nécessaires à l'autorité sont réhydratés depuis PostgreSQL.
Le composant OpenVINO/E5 encapsule le pipeline d'encodage et expose ses
capacités via les contrats existants. L'initialisation différée ou facultative
d'un backend doit suivre les politiques et mécanismes déjà prévus ; elle ne
doit pas être transformée en dépendance du noyau.

Les composants ne sont pas obligés de publier chaque opération sur EventBus :
ils conservent leurs résultats et ne publient que les messages cellulaires et
événements pertinents, conformément aux règles de communication et
d'observabilité.

## 5. Raccordement des capacités A dans B

1. **Composants durables :** adapter PostgreSQL, Qdrant et OpenVINO/E5 aux
   contrats MissiPy et les construire dans la composition B. Vérifier leurs
   déclarations, proxies, autorisations, ressources et cycles de vie.
2. **Autorité durable :** conserver connexion, stores et transactions
   exclusivement dans le composant PostgreSQL ; exposer aux consommateurs
   uniquement les opérations cellulaires typées de PostgreSqlCellClient.
   Les états opérationnels courants circulent séparément par EventBus.
3. **Handlers :** réutiliser le bootstrap et le catalogue typé A ; enregistrer
   les handlers dans le Dispatcher/HandlerCatalog réellement utilisé par B,
   avec les contrats, politiques, idempotence et cycles de vie existants.
4. **Continuation :** réutiliser `SchedulerDurableContinuationStore` et les
   transactions SQL existantes. La continuation reste une décision du
   Scheduler, pas une boucle concurrente.
5. **Recherche sémantique :** raccorder les composants OpenVINO/E5 et Qdrant
   derrière les ports existants ; PostgreSQL reste l'autorité des identités,
   révisions et résultats durables.
6. **Git Exchange :** conserver le watcher B et son intake consultatif
   indépendant. Le watcher valide les artefacts et soumet les propositions au
   Scheduler B ; il ne reçoit pas automatiquement de binding PostgreSQL.
   L'adaptateur `GitExchangeServerPlanProjectIntake`, qui sait persister un
   snapshot de projet avant de soumettre une proposition, est une intégration
   applicative distincte et facultative. Ne l'activer que si la persistance
   durable des propositions Git est explicitement requise et après validation
   de l'identité Issue-first ; elle ne doit pas être confondue avec
   l'intégration PostgreSQL des handlers.
7. **Observations :** raccorder les publications cellulaires au même EventBus
   B ; Cell Lens reste un observateur passif.
8. **Arrêt :** arrêter le watcher et les observateurs, arrêter le Scheduler B,
   puis laisser chaque composant fermer exactement une fois ses ressources
   selon son contrat, en préservant les erreurs primaires et secondaires.

Le `run_tick()` du runtime A et la boucle de tick de
`GitHubResearchLoveOpenRcSchedulerService` ne doivent pas être superposés à
`Scheduler.run()`. Leur travail doit rejoindre les tâches, handlers et
mécanismes de continuation exécutés par B. Toute exception doit être justifiée
par le code et les tests, sans créer une seconde autorité.

## 6. Ordre de migration

1. Vérifier les contrats normatifs des composants, proxies, backends, politiques
   et cycles de vie ; figer les tests du constructeur et du service B.
2. Adapter et intégrer un premier composant A dans B, en commençant par son
   contrat réel et ses dépendances.
3. Intégrer les autres composants A en réutilisant les mêmes mécanismes, sans
   construire de pile Scheduler parallèle ni dupliquer les ressources.
4. Raccorder le bootstrap des handlers et la continuation au chemin Scheduler B.
5. Raccorder l'intake Git Exchange et les observateurs aux mêmes instances.
6. Valider démarrage, exécution, arrêt et nettoyage après échec partiel.
7. Supprimer le constructeur Scheduler A, ses imports et chemins devenus
   inutiles, après preuve qu'aucun appelant ne les utilise.
8. Mettre à jour roadmap et diagrammes pour décrire le code effectivement
   raccordé.

Une étape n'est pas terminée sur la seule présence de classes ou contrats :
le chemin vivant doit être testé.

## 7. Preuves d'acceptation

Les tests doivent démontrer au minimum :

- un seul appel au constructeur B et aucune construction de Scheduler dans les
  composants ou compositions A adaptés ;
- identité stricte du Scheduler, Dispatcher, EventBus et Registry entre les
  surfaces B qui les utilisent ;
- composants PostgreSQL, Qdrant et OpenVINO/E5 déclarés, exposés et autorisés
  selon leurs contrats respectifs ;
- absence de double construction, double enregistrement ou double démarrage
  des composants B ;
- handlers réellement enregistrés dans le Dispatcher/HandlerCatalog B et
  exécutés par le chemin Scheduler ;
- une seule possession des ressources de chaque backend et fermeture correcte
  par le composant propriétaire ;
- si l'adaptateur applicatif de persistance Git est explicitement activé :
  persistance PostgreSQL avant soumission de la proposition, avec identité
  Issue-first et idempotence vérifiées ;
- absence de lancement direct depuis watcher, Copilot, laboratoires ou
  adaptateurs ;
- arrêt coopératif et nettoyage après arrêt normal comme après échec partiel ;
- absence de second Scheduler, bus, dispatcher, registre ou manager.

## 8. État de départ constaté

Le code examiné montre deux chemins distincts :

- B : `tools/run_autonomous_scheduler_openrc_0289.py` appelle
  `build_autonomous_scheduler()`. Ce constructeur crée EventBus, Dispatcher,
  Registry, PriorityQueue et Scheduler, puis enregistre KernelTelemetry et
  LinuxHardwareCollector. Le lanceur branche Cell Lens, le processor Git et
  le watcher sur cette instance.
- A : `build_love_externally_managed_installed_backend_foundation()` appelle
  `_build_scheduler_stack()`, qui crée un autre EventBus, Dispatcher, Registry,
  PriorityQueue et Scheduler, puis ouvre PostgreSQL, Qdrant et OpenVINO.
  Le binding durable construit cette fondation ; le runtime A reçoit ensuite
  le Scheduler de cette fondation.

La composition A réutilise bien sa fondation et sa connexion PostgreSQL dans
son propre chemin ; elle ne réutilise pas pour autant le Scheduler B. Le
lanceur B ne possède actuellement pas l'autorité PostgreSQL A et son watcher
ne configure pas encore le callback d'intake durable du plan Copilot. La
migration doit donc intégrer les capacités backend A comme composants
MissiPy dans B, et non conserver une fondation de ressources en dehors du
modèle de composants.

**État :** contrat corrigé ; migration non commencée. Aucune preuve actuelle
n'établit encore le runtime unifié.


## 9. Contexte opérationnel et état durable

Le contexte opérationnel est détenu par le composant qui connaît les faits :
état courant, activité, charge, disponibilité, capacités, besoins, tâches et
fraîcheur. Le producteur conserve ce contexte localement et publie les
changements significatifs au moyen des contrats cellulaires sur l'EventBus
existant. Les consommateurs maintiennent une vue mémoire versionnée et peuvent
demander un snapshot au propriétaire lors de leur démarrage ou d'une
réconciliation. Ils ne consultent pas PostgreSQL à chaque cycle pour
redécouvrir cet état.

Le Scheduler reste l'autorité d'admission et d'orchestration ; sa vue mémoire
ne lui transfère pas la propriété des faits internes. EventBus assure la
livraison/corrélation, sans devenir un journal durable ni une seconde autorité.
Un composant redémarré republie son snapshot courant ; un Scheduler redémarré
réhydrate le graphe et les budgets durables puis reconstruit sa vue vivante
auprès des producteurs.

PostgreSQL demeure indispensable pour les faits à reprendre après crash,
les résultats, les historiques validés, l'état durable des commandes, les
budgets consommés, les réservations et les transactions atomiques de
lancement/clôture. Les validations finales restent dans les transactions
SQL ; la vue EventBus peut guider une décision, mais ne peut pas autoriser à
elle seule une consommation budgétaire ou une réservation concurrente.

Le raccordement est progressif et n'est pas encore complet : CellState
existe, EventBus sait adresser ou diffuser CELL_MESSAGE, mais les
publications actuelles de certains producteurs restent à la demande et la
publication du Scheduler vers Cell Lens est une observation passive. Ne pas
présenter cette plomberie existante comme un mécanisme universel de
synchronisation tant que les producteurs, consommateurs, révisions et règles
de fraîcheur ne sont pas testés de bout en bout.

Voir doc/architecture/SCHEDULER_OPERATIONAL_CONTEXT_EVENTBUS_BOUNDARY.md.
