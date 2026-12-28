# Noyau et Scheduler

## Développement SDF — état du raccordement

Le premier déclenchement SDF est maintenant raccordé au chemin d'intake Git
Exchange : après persistance et readback vérifiés de l'intake humain
PostgreSQL/CAS, Git Exchange adresse le composant SDF par le chemin cellulaire
de Scheduler B. Le composant vérifie la provenance et persiste l'état de
l'invocation ; il ne lance pas encore `SDFResearchSpecialist.analyze()`.
Le raccordement de l'analyse scientifique au composant SDF standard, la
qualification du backend génératif, le raccordement des checkpoints au
traitement et le handoff du rapport vers le projecteur de graphe restent
ouverts. Aucun port Gateway spécifique au SDF n'est prévu. Les propositions Git Exchange
demeurent non exécutables et Scheduler B conserve l'autorité exclusive sur le
graphe, l'admission et le lancement. Le bootstrap groupé conserve exactement
dix handlers ; aucun onzième handler SDF n'est ajouté.

La résolution live d'un spécialiste Gare utilise le `Registry` canonique :
Scheduler B vérifie l'identité et les contrats I/O déclarés, l'état
`ComponentProxy.RUNNING`, puis la réponse au contexte cellulaire du composant.
Cette résolution retourne une référence runtime éphémère ; elle ne sélectionne
pas un handler Scheduler et ne fait aucune admission. Une association
`laboratory_ref` dans un descripteur reste déclarative et ne prouve pas qu'un
provider laboratoire est raccordé ou exécutable. Le plan de développement SDF
est dans [SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md](SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md) ;
les règles détaillées figurent dans
[la règle 0300](../history/code-rules/0300_sdf_preadmission_scheduler_graph_handoff_rule.md).

## Configuration runtime canonique

La configuration applicative utilise ConfigObj et exactement cinq fichiers
sous `config/`, chargés une seule fois par `load_application_configuration()`
avant la composition de Scheduler B :

- `config/components.ini` : composants, neuf laboratoires et services
  applicatifs ;
- `config/love_installed_runtime.ini` : runtime Love installé, identité des
  providers, références Scheduler/SQL/projection/embedding, PostgreSQL,
  Qdrant et preuves ; les secrets restent locaux et ne sont pas versionnés ;
- `config/scheduler.ini` : cadence, limites de cycle, admission, retry,
  fairness et inventaire de ressources ;
- `config/language_models.ini` : catalogue et paramètres des modèles ;
- `config/paths.ini` : racines et chemins opérationnels.

Il n'existe pas de sixième `config.ini` et le runtime n'utilise plus
`.var/config/` pour `love_installed_runtime.ini`. Les fichiers sont chargés
au point d'entrée Python puis regroupés dans `ApplicationConfiguration`.
Les composants et fabriques reçoivent les mappings validés ; ils ne relisent
pas les INI. OpenRC ne charge aucune configuration applicative : il démarre,
arrête et supervise le processus Python.

Les paramètres fonctionnels ne sont pas transmis par variables
d'environnement. Les INI peuvent désigner les noms de variables contenant les
secrets, mais les valeurs restent externes. Le champ PostgreSQL sensible du
fichier versionné reste vide. Les chemins viennent de `paths.ini`, pas de
variables d'environnement génériques.

Le dépôt conserve un unique `requirements.txt` racine. `pytest.ini` reste
une configuration de tests indépendante.

Le package `src/kernel/` contient le Scheduler, Dispatcher, EventBus, PriorityQueue et Registry. Le Scheduler coordonne la boucle, la politique d'admission, la file, le dispatch et le ContextEngine. Les contrats d'événement, Scheduler, politique et télémétrie sont dans `src/contracts/`.

Le Scheduler est l'autorité unique d'admission et d'orchestration. PolicyEngine évalue les autorisations ; Dispatcher distribue ; handlers exécutent des capacités bornées et rendent leurs résultats. Les labs/spécialistes réutilisent cette chaîne.

## Groupe architectural Core

Le groupe **Core** rassemble les composants et mécanismes sans lesquels
l'automate ne peut plus assurer son fonctionnement cellulaire commun :
admission, autorisation, communication, routage et transfert des données.
Un composant métier peut dépendre du Core sans appartenir lui-même à ce
groupe.

| Élément | Rôle dans le Core | Frontière EventBus / memfd |
|---|---|---|
| `Scheduler` | Autorité unique d'admission, d'orchestration et de dispatch | Compose les mécanismes. `emit()` suit PolicyEngine → PriorityQueue → Dispatcher ; les requêtes de service `request_cell()` utilisent l'admission PolicyEngine puis la publication EventBus directe. |
| `PolicyEngine` | Décision pure d'autorisation avant admission | Aucune dépendance à EventBus ou memfd ; ne reçoit pas de messages et ne manipule aucun FD. |
| `EventBus` | Transport cellulaire local canonique et surface d'observation | Distribue les messages et références ; duplique les FD lorsqu'ils sont fournis. Le chemin proxy des messages métier utilise l'enveloppe JSON memfd ; les notifications d'observation compactes vers un observateur peuvent rester sans FD. |
| `PriorityQueue` | File de priorité interne au Scheduler | Aucune dépendance à EventBus ; conserve les FD memfd admis jusqu'à `get_with_data()`. |
| `Dispatcher` | Mécanisme interne de publication et de remise aux handlers | N'est pas un destinataire cellulaire ; publie via l'EventBus et transmet les blocs admis. |
| `ComponentProxyBase` | Contrat commun des proxies : inbox, émission, réception et cycle de vie | Relie les composants à l'EventBus et encode/décode les enveloppes JSON memfd. |
| `ComponentProxy` | Adaptateur runtime concret d'un composant vers le contrat commun | Reçoit les messages cellulaires et conserve les blocs reçus selon leur propriété. |
| `ControlProxy` | Contrôle et coordination des routes autorisées | Responsabilité de route ; ne remplace ni le Scheduler ni le PolicyEngine. |
| `RouteProxy` | Plan de données et transport sur les routes | Utilise les mécanismes de blocs et de transport selon la route autorisée. |

Les primitives `MemfdDataBlock`, `CellMessageMemfdConsumer` et le contrat
`DataHandle` appartiennent à l'infrastructure du Core ; elles ne sont pas,
à elles seules, des composants autonomes. De même, `PriorityQueue`,
`Dispatcher`, `Registry` et `PolicyEngine` sont des mécanismes internes,
pas des cellules métier et pas des destinataires EventBus.

### Décision verrouillée — indépendance et frontières cellulaires

Le mot « indépendant » décrit la capacité à assurer sa responsabilité propre ;
il ne signifie pas automatiquement « exclu de l'EventBus ». La séparation
suivante est normative :

- **PolicyEngine** reste pur et indépendant d'EventBus et de memfd. Il évalue
  l'événement et ses métadonnées (source, destination, priorité, type et
  modèle d'inférence) avant admission. Il ne s'abonne pas, ne reçoit aucun
  message et ne lit ni ne conserve de descripteur.
- **PriorityQueue** reste une primitive interne, sans inbox ni dépendance à
  EventBus. Elle accepte les événements sans pièce jointe et conserve, lorsque
  l'admission en transporte, les références FD memfd jusqu'à leur remise au
  Dispatcher par `get_with_data()`. Elle est donc découplée du bus, mais pas
  du transfert local des blocs.
- **Dispatcher** reste un mécanisme interne, pas une cellule. Il connaît
  l'EventBus canonique parce qu'il lui remet les événements ; il ne possède
  aucune inbox cellulaire et ne prend aucune décision d'autorisation.
- **Scheduler** compose ces mécanismes et demeure l'autorité unique. Il ne
  délègue ni l'admission ni l'orchestration à EventBus.
- **OpenRC, les mécanismes cgroups v2 et les processus/services externes**
  restent à leur frontière système. Ils ne deviennent pas des destinataires
  cellulaires. Un adaptateur MissiPy peut en revanche exposer leur capacité
  par le proxy et les contrats cellulaires.
- **VisPy** reste hors du transport : il lit les journaux/projections Cell Lens.
  Le bridge Cell Lens est un observateur passif EventBus ; il n'est pas une
  cellule destinataire et ne consomme aucun FD métier.

Les composants autonomes ne sont pas exclus pour autant :

- **KernelTelemetry** continue d'observer eBPF et de retenir ses événements
  localement sans publication spontanée ; il expose des sélections sur demande.
- **LinuxHardwareCollector** continue ses mesures et sa rétention locale sans
  demande cellulaire ; les snapshots et historiques sont consultables sur
  demande.
- **LocalProcessComponent** possède le cycle de vie de ses sous-processus,
  les timeouts, l'annulation et le nettoyage. Son interface de demande reste
  cellulaire ; l'exécution et le nettoyage du groupe de processus ne sont pas
  pilotés par EventBus. Ses appelants autorisés peuvent être multiples, tandis
  que son parent hiérarchique unique fixe son placement et son enveloppe de
  ressources partagée.
- **Les services PostgreSQL, Qdrant et les backends d'inférence** continuent
  d'être des services/processus ou bibliothèques possédés à leur frontière.
  Leurs adaptateurs MissiPy ne sont pas exclus de la communication cellulaire
  lorsqu'une interface de composant est requise.

### Dépendance fonctionnelle à memfd

Il faut distinguer le contrat du transport générique et le chemin normal des
composants. `EventBus.publish()` sait aussi publier des événements sans
pièce jointe ; les notifications compactes `CellState` adressées à un
observateur, notamment celles du Scheduler vers Cell Lens, ne transportent
aucun corps métier ni FD. En revanche, les messages métier `CELL_MESSAGE`
émis par `ComponentProxyBase` utilisent l'enveloppe JSON scellée en memfd ;
les blocs métier volumineux sont des memfd séparés référencés par
`DataHandle`. Cette exception d'observation ne constitue pas un second
chemin de communication entre composants.

L'indisponibilité memfd doit empêcher l'admission des opérations métier qui
exigent l'enveloppe ou les blocs memfd. Il ne faut ni faire basculer
silencieusement les données métier dans `Event.payload`, ni déclarer
indisponible une collecte locale autonome qui n'a pas besoin de transférer
de bloc à cet instant. L'état opérationnel doit distinguer disponibilité du
composant, disponibilité du transport cellulaire et disponibilité de la
capacité memfd requise par l'opération.

Le périmètre Core reste la fondation commune. Les composants métier déclarent
les capacités de transport dont leurs opérations ont besoin ; ils ne sont
pas tous arrêtés du seul fait qu'une capacité memfd est indisponible.

**Statut des proxies de route :** ControlProxy et RouteProxy sont identifiés
comme responsabilités/modules du Core dans l'architecture. Leur présence
dans le dépôt ne suffit toutefois pas à prouver qu'ils sont déjà instanciés
et enregistrés comme composants autonomes auprès du Scheduler. Leur
composition et leur cycle de vie restent à raccorder et à vérifier.


Il faut distinguer deux échanges Copilot. Pour une demande de recherche GitHub Projects, le cadrage Copilot initial (proposition de représentation scientifique, réponse de cohérence du serveur, reformulation Copilot) reste consultatif et ne crée pas une admission ; le dispatch est déclenché séparément par la transition opérateur vers `En cours`. Une amélioration après consultation des résultats Git constitue un nouveau cycle lié à la recherche d'origine.

Pour la refactorisation de la plateforme, un autre cycle transmet à Copilot un état factuel de MissiPy (composants, laboratoires, capacités, ressources, interfaces, données, contraintes et disponibilités), puis reçoit une reformulation structurée avant toute décision Scheduler. Les artefacts attendus sont `server-response.json` puis `copilot-refined.json`, suivis du plan serveur et de sa remise à Scheduler B. Ce circuit est décrit dans [le plan de câblage 0296](AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md). Son raccordement complet n'est pas acquis : `server-context.json`/`copilot-orientation.json` ne prouvent pas à eux seuls le raffinement attendu ni l'ingestion d'un plan par le Scheduler. Aucun artefact Copilot ou dépôt Git ne peut autoriser l'exécution ; Scheduler B garde cette autorité.

EventBus transporte les messages cellulaires ciblés ou diffusés et expose les mêmes événements aux observateurs ; il n'admet ni ne priorise les tâches et ne constitue pas un ordonnanceur secondaire. Les composants peuvent échanger directement leurs états et réponses corrélées. Les événements peuvent porter des références `DataHandle` : leurs métadonnées permettent de relier le producteur, la zone et le destinataire logique au message, sans transporter le contenu memfd lui-même. Supervision et visualisation ne contrôlent pas le Scheduler.

## Entrées/sorties de données et communication locale

À l'intérieur d'un Scheduler, les mécanismes internes réutilisent les interfaces typées et les requêtes/réponses corrélées existantes. `PolicyEngine` reste indépendant du transport ; `PriorityQueue` garde les références memfd admises sans dépendre d'EventBus ; `Dispatcher` remet les événements et leurs blocs à l'EventBus canonique. Les messages métier émis par les proxies utilisent une enveloppe JSON memfd ; les notifications d'observation compactes destinées à un observateur peuvent être publiées directement sans pièce jointe. Les gros volumes restent des blocs Linux `memfd` scellés, référencés par des `DataHandle` compacts. Le transfert local du descripteur est implémenté ; le transfert interprocessus dispose des primitives `SCM_RIGHTS` et `SO_PEERCRED`, mais leur raccordement à un endpoint/worker et au cycle de vie des générations de routes n'est pas achevé. Le transport mmap historique sous `/dev/shm` est une brique de route distincte et partiellement raccordée. Aucun TCP/IP, UDP ou socket réseau général n'est introduit dans cette communication interne.

La création, l'attachement/montage, le détachement/démontage, la fermeture/libération et le contrôle des accès (« vannes ») sont confiés à des modules dédiés. Le Scheduler conserve l'autorité d'orchestration sans gérer lui-même ce cycle de vie. Aucun canal gRPC général n'est retenu dans ce périmètre ; les autres interfaces spécialisées ne sont pas à intégrer pour le moment. Cette orientation est une cible d'architecture et ne prouve pas que le transport est déjà implémenté. Voir [Communication locale et espaces mémoire partagés](LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md).

Les composants qui dépendent d'applications OpenRC, de configurations ou de répertoires vérifient ces dépendances dans leur propre hook `initialize()` avant leur activation. Un échec rend le composant concerné indisponible et interrogeable, sans interrompre le Scheduler ni ses autres composants. Le proxy assure uniquement le cycle de vie et le transport cellulaire ; il ne réalise pas à la place du spécialiste les vérifications propres à ses dépendances.

La hiérarchie des composants est conservée dans le `Registry` canonique. Le Scheduler expose `effective_component_resource_budget(component_ref)` pour résoudre les parts CPU, mémoire, I/O et PID héritées avant une décision de politique. Ce résultat est une enveloppe relative calculée, pas une mesure de capacité ni une preuve d'application par le noyau. Les proxies co-localisés dans le processus Scheduler ne reçoivent pas de cgroup indépendant ; l'application OS doit viser les frontières réelles de processus possédées par les composants et vérifier la délégation cgroups v2.

Le planificateur d'admission pur peut recevoir les `CellState` disponibles en entrée. Il exploite uniquement les cellules matérielles fraîches pour ajuster la priorité des tâches qui demandent la ressource concernée : la pression CPU agit sur les profils CPU, la pression mémoire sur les profils mémoire. Les observations absentes, périmées, futures ou invalides sont ignorées. Cette correction de priorité ne crée, ne retire et ne réserve aucune capacité physique ou logique ; les réservations restent déterminées exclusivement par l'inventaire logique fourni par le Scheduler. La règle actuelle applique une pénalité croissante au-dessus de 50 % d'utilisation, plafonnée à 20 points par ressource et 40 points au total. Le vieillissement et les échéances restent actifs pour éviter la famine.

Le noyau actuel est un micro-kernel coopératif ; ne pas lui attribuer le futur moteur de recherche adaptatif. Évolutions : graphe durable des tâches de recherche, transitions explicites, rapports de résultats/états, mesure de couverture/intérêt, reprise/idempotence, et charge logique calculée à partir des tâches/files/budgets du Scheduler.


## Routes locales : état des briques historiques et raccordement restant

Le dépôt contient une chaîne historique de préparation des routes : `ControlFS` conserve les manifestes désirés, `ControlProxyPump` exécute un tick explicite, `ActiveRouteMaterializer` crée des fichiers mmap et les statuts actifs, `RouteLease` décrit l'ouverture logique, et `RouteGenerationLifecycle` gère les états `candidate → active → draining → closed → cleanup`. `RouteRuntimeManager` expose les opérations de génération. Ces modules ne sont pas un orchestrateur supplémentaire : ils matérialisent un état de route déjà autorisé par le Scheduler.

Cette chaîne reste partielle. `RouteProxyReconciler` produit un plan dry-run et ne surveille pas ControlFS ; le pump courant matérialise les routes manquantes mais reporte `update` et `delete` ; les leases sont des états persistés et ne démontrent pas à eux seuls une révocation effective des accès concurrents. Le transport mmap actuel est un prototype file-backed à slots fixes, single-process. Le chemin historique n'est pas démontré comme intégré à la composition OpenRC installée. Enfin, aucun `memfd_create`, `SCM_RIGHTS` ou socket `AF_UNIX / SOCK_SEQPACKET` n'a été retrouvé dans les chemins examinés.

Le développement futur doit raccorder les responsabilités existantes, sans créer un autre manager, watcher, bus ou ordonnanceur, puis remplacer/compléter le transport de données par les buffers `memfd` et leur transfert de descripteurs. Les modules système dédiés conservent le contrôle du cycle d'attachement/détachement et des « vannes » d'accès ; ce cycle ne doit pas être confondu avec les appels système `mount(2)` / `umount(2)` tant qu'un véritable montage de namespace ou de système de fichiers n'est pas spécifié. Voir [Communication locale et espaces mémoire partagés](LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md).

## Exécution des laboratoires et cycle de vie des recherches

Le Scheduler canonique possède les commandes, graphes de tâches, admissions,
tentatives, lancements, deadlines et continuations durables. Un laboratoire
est une composition de capacités et de providers spécialisés derrière les
handlers existants ; il ne possède ni boucle d'orchestration ni queue.

Le modèle de tâche distingue notamment `planned`, `ready`, `running`,
`paused`, `retry-wait`, `completed`, `failed`, `cancelled` et
`timed-out`. `SchedulerHandlerExecutionService` accepte un
`SchedulerCancellationSignal`, borne l'exécution par la deadline, produit
une issue typée et tente systématiquement de fermer le handler. Ce mécanisme
annule la coroutine du handler ; il ne garantit pas, à lui seul, l'arrêt d'un
processus scientifique enfant. Le provider local doit posséder le processus
lancé pour la tentative et le fermer/récolter dans le closer.

### Résultat spécialiste intermédiaire et clôture Scheduler

Pour la première visite Love, un résultat de handler en mémoire n'est pas encore
une réussite durable. Le runner transactionnel de Scheduler B doit écrire le
`LaboratoryVisitResult` complet dans le CAS avec `context.artifact.put`, lier
son descripteur dans une `ContextRevision`, puis relire le bundle et les octets
CAS exacts avant d'appeler `commit_outcome`. La référence déterministe de
l'artefact est portée par les `evidence_refs` du `SchedulerTaskResult` ; son
payload reste hors du modèle de résultat Scheduler.

L'écriture passe par le `PostgreSqlCellClient` existant et le composant
PostgreSQL enregistré dans la Registry de B. Le contenu d'entrée est un bloc
memfd distinct de l'enveloppe CELL_MESSAGE. Au readback de
`context.artifact.get`, l'enveloppe JSON peut être accompagnée d'un second
bloc CAS ; Scheduler valide les références et les octets avant de les rendre
au client. Un échec de cette preuve empêche le commit terminal réussi. Le
second spécialiste doit relire l'artefact à partir des preuves du résultat
Scheduler précédent : un relais conservé uniquement en mémoire ne satisfait
pas la règle 0291.

Une actualisation significative d'une recherche produit une nouvelle révision
de commande et un graphe corrélé. Le Scheduler invalide sélectivement les
tâches obsolètes, demande leur annulation et conserve les résultats terminés
dont les références, digests et hypothèses restent valides. Une procédure
interactive suspend la tâche avec un checkpoint ; la réponse humaine revient
comme une entrée corrélée et le Scheduler décide de la reprise.

Le contrat `LaboratoryDescriptor` expose déjà les frontières
`in_process`, `local_process` et `remote_service`. Le contrat ne prouve
pas que le provider de processus locaux, le nettoyage des descendants, les
quotas OS ou le réseau distant sont raccordés. Aucun ProcessManager,
Scheduler secondaire ou service OpenRC par logiciel n'est ajouté. Les
capacités, le cycle d'exécution, l'actualisation et l'inventaire des logiciels
sont décrits dans
[Laboratoires spécialisés et exécution des recherches](LABORATORIES_AND_RESEARCH_EXECUTION.md).


## Hiérarchie des composants et propagation des ressources

La topologie canonique existe déjà dans `ComponentHierarchy` et dans
`Registry.hierarchy`. Chaque proxy enregistré possède au plus un parent
hiérarchique ; les enfants et les ancêtres sont validés contre les références
réellement présentes au registre. `ComponentPlacement` porte désormais un
`ComponentResourceBudget` avec des parts relatives CPU, mémoire, I/O et PID.
Le Scheduler peut calculer le plafond effectif par multiplication de chaque
part depuis la racine MissiPy jusqu'au composant demandé. Exemple vérifié :
parent à 50 % et enfant à 10 % du budget du parent donnent 5 % de la référence.

Ce calcul est une règle de budget, **pas encore une limitation OS appliquée**.
Les parts ne prouvent ni l'existence d'un contrôleur cgroups v2 délégué, ni le
droit d'écrire ses fichiers, ni le placement d'un processus. Aucun proxy Python
co-localisé dans le processus Scheduler ne peut recevoir un cgroup indépendant
pour son propre code : déplacer le PID déplacerait le Scheduler entier. Les
frontières OS effectives nécessitent un processus distinct.

LocalProcess reste un composant de service partagé dont le parent hiérarchique
unique détermine le placement et l'enveloppe globale ; ses autres appelants sont
autorisés séparément par `allowed_caller_component_refs`. Ses sous-processus
possédés sont la frontière OS actuellement exploitable pour un placement
cgroup. Une politique d'appelant plus restrictive doit être prise en compte
par l'admission et l'allocation Scheduler ; elle ne crée pas un quota OS
indépendant par appelant, tâche, tentative ou PID.

Le raccordement cgroups v2 du service OpenRC prépare maintenant un arbre
indépendant et root-owned `/sys/fs/cgroup/missipy.autodoc`, frère du groupe
`openrc.autodoc` (qu'OpenRC peut nettoyer). Le parent domaine reste vide ;
il distribue cpu/io/memory/pids aux feuilles `scheduler` et
`local-process`. Le wrapper root vérifie l'identité non-root et l'appartenance du compte au
groupe de délégation, place son PID dans `scheduler` avant `setpriv` et le
démarrage de Python ; le lanceur vérifie ensuite `/proc/self/cgroup`. Les sous-processus de LocalProcess passent par le
trampoline existant, qui vérifie leur placement avant `exec` de la commande
allowlistée. L'audit en lecture seule doit être exécuté sous l'identité réelle
du Scheduler pour valider la délégation.

Les seuls fichiers de délégation du Scheduler sont
`/missipy.autodoc/cgroup.procs` et
`/missipy.autodoc/local-process/cgroup.procs` ; le groupe Unix y dispose de
lecture et écriture pour déplacer et auditer les PID. Il ne peut ni modifier
l'arborescence, ni écrire dans `scheduler/cgroup.procs`, ni modifier
`cgroup.subtree_control` ou les fichiers de contrôle. Cette délégation est
opérationnelle, pas une frontière de sécurité entre processus de même
utilisateur. Le service root nettoie séparément cet arbre après arrêt et refuse
les descendants inconnus ou les répertoires qui ne lui appartiennent pas.

Le placement des processus est ainsi implémenté dans le dépôt, mais son
activation sur une machine nécessite encore le déploiement du script OpenRC
root-owned et la validation réelle de la topologie, des permissions, du PID
Scheduler et d'un sous-processus. Aucun plafond absolu n'est défini :
`cpu.max`, `memory.max`, `io.max` et `pids.max` ne sont pas modifiés tant
qu'une politique n'a pas donné des valeurs sûres pour CPU, mémoire, chaque
périphérique I/O et le nombre de tâches. Si un contrôleur, une permission ou
une preuve de placement manque, le lancement configuré échoue fermé.

Les tâches, tentatives, opérations et processus restent des unités
d'observation corrélées. KernelTelemetry observe les événements fork/exec/exit
et la filiation PID/PPID ; cette télémétrie ne crée pas de cgroup par tentative
et ne confère aucune autorité de régulation ou d'arrêt. Une annulation ciblée
passe par le composant qui possède le processus.

## Observation du runtime Python : capacité future, instrumentation inactive

L'observation eBPF de KernelTelemetry porte sur les processus, PID/PPID et
événements du noyau. Elle ne permet pas de reconstruire les objets Python,
leurs références ou leurs mutations.

Le dépôt contient déjà un mécanisme distinct et opt-in de scopes d'exécution
et d'observations Python (ExecutionRecorder, execution_scope,
ObservableObject et descripteurs observables). Il ne repose pas sur un hook
global permanent. Sa présence dans le code ne signifie pas que le traçage
général des objets est activé : seules les zones explicitement instrumentées
et exécutées dans un scope peuvent produire ces observations.

**Décision actuelle : ne pas étendre ni activer le traçage fin des objets.**
Il est prévu comme capacité future, après définition de son périmètre, de ses
budgets, de sa rétention et de ses règles de confidentialité. Il devra être
sélectif par composant et corrélé aux références d'exécution et, lorsque
disponibles, aux task/attempt/process refs. Les identifiants Python dérivés
d'une adresse mémoire ne seront jamais considérés comme des identifiants
durables. Aucune valeur d'objet ne sera capturée implicitement.

Ce mécanisme futur restera distinct de KernelTelemetry : l'eBPF observe la
filiation des processus ; l'instrumentation Python observe éventuellement des
événements applicatifs sélectionnés. Les deux pourront partager des
références de corrélation, sans fusionner leurs responsabilités ni publier
chaque événement brut sur EventBus.

## Configuration applicative centrale — ConfigObj

Les cinq fichiers canoniques sont chargés une seule fois au point d'entrée
Python par `load_application_configuration()` :

- `config/components.ini` : composants, laboratoires et services applicatifs ;
- `config/love_installed_runtime.ini` : paramètres du runtime Love installé,
  références de providers et paramètres privés d'installation ;
- `config/scheduler.ini` : cadence, limites de cycle, admission, retry,
  fairness et inventaire de ressources ;
- `config/language_models.ini` : catalogue des modèles et paramètres
  d'inférence ;
- `config/paths.ini` : chemins opérationnels.

Le contexte applicatif transmet les mappings validés à
`build_autonomous_scheduler()` et aux fabriques concernées. Aucun composant
ne relit son propre INI. Le secret PostgreSQL reste local et n'est pas publié
dans le dépôt ; les secrets de services externes restent référencés par nom de
variable et leur valeur demeure externe.

Il n'existe pas de sixième fichier `config.ini` et
`love_installed_runtime.ini` est versionné sous `config/`, pas sous
`.var/config/`. OpenRC ne charge aucun INI : il démarre, arrête et supervise
le processus Python. `language_models.ini` décrit les profils déclaratifs ;
leur consommation par un runtime d'inférence réel reste une preuve distincte.

## Référence actuelle — composition et câblage entrée/sortie

Les cinq fichiers canoniques sont `components.ini`,
`love_installed_runtime.ini`, `scheduler.ini`,
`language_models.ini` et `paths.ini`. Toute mention historique de
`config.ini` dans les anciens paragraphes de cette page est supersédée par
cette décision : aucun sixième INI et aucun retour à `.var/config/`.

Le plan de référence du parcours complet est
[Autodoc — plan de câblage runtime de bout en bout 0296](AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md).
Il distingue l'intake GitHub humain, la proposition cellulaire, l'approbation,
la création du graphe, l'admission, l'exécution, les sorties et la fermeture.
Il s'appuie sur le Scheduler B unique construit par
`build_autonomous_scheduler()`, EventBus comme transport cellulaire intégré,
et le composant PostgreSQL existant comme propriétaire unique de la connexion
et des transactions.

État d'admission : le lecteur READY, le calcul fairness sur l'ensemble des
candidats, la limite d'une admission et le commit transactionnel existent.
Ils ne rendent pas les tâches READY automatiquement exécutables. Tant que les
politiques timeout/retry, les neuf profils de ressources, les charges de budget
et les providers métiers ne sont pas complètement résolus, le flag
`handler_admission.enabled` reste faux et
`github_research_love_service.factories.execution_components` reste vide.

État du transport : EventBus/CELL_MESSAGE et DataHandle/memfd sont le chemin
cellulaire local. Les primitives SCM_RIGHTS ne constituent pas encore un
endpoint interprocessus de bout en bout ; leur raccordement dépend d'une
frontière de processus réellement utilisée. Ne pas ajouter de bus ou de
transport général parallèle.

La dernière validation utilisateur de la tranche d'identité Linux Scheduler
a exécuté 123 tests ciblés avec succès le 20 décembre 2026. Elle ne constitue
pas une preuve de cycle Love complet ni de validation OpenRC/cgroups en
exploitation.

### Backend IA du spécialiste SDF — statut vérifié

`LLMSpecialistAdapter` construit un prompt borné, mais délègue à un `LLMSpecialistExecutor` injecté absent des implémentations de production auditées ; les tests utilisent `FakeLLMExecutor`. `RealOpenVINORuntime` est réel pour l'inférence brute, pas un pipeline génératif textuel SDF. Le seul modèle catalogué dans `language_models.ini` est E5/embedding. Aucun évaluateur/générateur SDF n'est donc disponible sur la seule base de ces composants. Voir l'audit 0297 avant de choisir un backend.

### Frontière du premier graphe SDF

Le tick externe revendique la commande avant l'appel au cycle canonique, lequel lit un snapshot existant dès son entrée. Le hook SDF pré-admission devra donc être inséré après le claim et avant ce premier snapshot. Les projecteurs de plans spécialistes sont présents, mais aucun appel de production SDF n'est raccordé. L'inscription initiale doit être exposée à travers le même composant PostgreSQL et le même `PostgreSqlCellClient` ; le store DB-API sous-jacent est déjà construit sur la connexion partagée. Aucune connexion parallèle n'est nécessaire.

### Cibles de consultation du spécialiste SDF — état vérifié

Les neuf laboratoires déclarés ne répondent qu'aux demandes cellulaires de contexte, de capacités et de probes ; aucun provider de visite n'est configuré. Les deux spécialistes actifs sont les spécialistes Love, dont les commandes exigent une tâche déjà admise et une réservation Scheduler. Le contrat `SpecialistLaboratoryMessageV2` n'est pas un transport. Le composant SDF peut lire les métadonnées par les interfaces cellulaires existantes, mais aucune consultation experte de production n'est actuellement raccordée.


### Persistance et reprise du spécialiste SDF — audit A4–A5

Les dataclasses SDF n'ont pas encore de codec canonique complet. Les mappings des `SpecialistTaskPlan` doivent être réutilisés via `specialist_task_plan_from_mapping()`. Le `report_ref` dépend actuellement des timestamps ; il ne remplace pas une identité idempotente ancrée dans la commande Scheduler, le work package et le digest d'entrée.

La persistance doit passer par les opérations `context.object`, `context.relation`, `context.revision` et `context.artifact` du composant/client PostgreSQL existant. Une révision regroupe atomiquement ses parents et memberships après que les objets/artifacts existent ; elle n'englobe ni le CAS, ni les relations séparées. Le readback de bundle et la relecture des artifacts via memfd doivent vérifier exactement les références et digests attendus.

Le front d'exploration de `analyze()` est aujourd'hui uniquement en mémoire. La reprise exige un checkpoint SQL complet et des appels cellulaires dédupliqués par clés stables et reçus relisibles. Un état ambigu d'appel externe ne peut pas être rejoué à l'aveugle. Voir l'audit A4–A5 SDF 0297.
