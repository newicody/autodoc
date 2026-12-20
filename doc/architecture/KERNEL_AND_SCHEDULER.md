# Noyau et Scheduler

## Configuration runtime — décision verrouillée

La configuration applicative utilise ConfigObj et cinq fichiers, chargés par le main() Python avant la composition du Scheduler B :

- config/components.ini : profils, paramètres et contraintes des composants ;
- config/scheduler.ini : cadence, limites d'exécution, backoff, équité, admission et politique initiale de capacité ;
- config/language_models.ini : catalogue et paramètres d'inférence des modèles ;
- config/paths.ini : tous les chemins opérationnels, y compris les modèles OpenVINO, données, dépôts, journaux, sockets, runtime, rapports et fichiers d'état ;
- config/love_installed_runtime.ini : tous les autres paramètres de configuration, dont connexions PostgreSQL/Qdrant, identités de runtime, projets et workflows GitHub, autorisations, références de fabriques et paramètres de service.

Les cinq fichiers sont chargés une seule fois à l'entrée de l'application et rassemblés dans ApplicationConfiguration. Le contexte est transmis aux fabriques et composants concernés ; aucun composant ne relit son propre fichier de configuration. Les chemins des composants sont résolus depuis le contexte paths, pas depuis des variables d'environnement.

Le dépôt contient un unique requirements.txt racine, qui rassemble les dépendances Python nécessaires aux composants et à ConfigObj. OpenRC ne lit aucun INI, ne charge pas ConfigObj et ne distribue pas les paramètres : il démarre, arrête et supervise seulement le processus Python.

Les variables d'environnement ne sont pas un mécanisme général de configuration. Elles restent réservées aux valeurs réellement secrètes des services externes (jetons GitHub, clés d'API éventuelles) et aux informations que le système d'exploitation fournit au processus, comme le chemin cgroup délégué. Les noms de variables contenant les secrets peuvent être configurés dans love_installed_runtime.ini, mais les valeurs secrètes n'y sont pas copiées.

Le mot de passe PostgreSQL peut être stocké en clair dans config.ini, selon la décision explicite du mainteneur. Le champ livré est actuellement vide : la vraie valeur doit être renseignée localement avant une connexion SQL réelle. Les schémas et migrations SQL restent définis dans PostgreSQL, pas dans un sixième fichier de configuration.

Les anciens exemples applicatifs config/*.example.ini et *.example.env ont été retirés après migration de leurs lecteurs vers les mappings centraux. Les fichiers historiques sous doc/examples et les configurations de tests, notamment pytest.ini, ne sont pas des sources de configuration runtime.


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


Pour le parcours GitHub Projects, le cadrage Copilot initial (proposition de représentation scientifique, réponse de cohérence du serveur, reformulation Copilot) est consultatif et limité à un seul échange. Il ne crée pas une admission. Le dispatch d'exécution est déclenché séparément par la transition opérateur vers `En cours`. Une amélioration proposée après consultation des résultats Git constitue un nouveau cycle lié à la recherche d'origine et repasse par l'admission normale.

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

Les quatre fichiers globaux sont chargés au point d'entrée Python, dans le
`main()` de chaque lanceur applicatif :

- `config/components.ini` : profils et paramètres des composants/laboratoires ;
- `config/scheduler.ini` : cadence, limites de cycle, backoff, équité et
  politique initiale de capacité ;
- `config/language_models.ini` : catalogue des modèles et paramètres
  d'inférence ;
- `config/paths.ini` : chemins opérationnels non liés aux modèles.

`load_application_configuration()` rassemble ces données dans un contexte
applicatif unique. Ce contexte est transmis à `build_autonomous_scheduler()`
et, pour la fabrique de runtime GitHub Research, également transmis avec les
paramètres typés du Scheduler. La composition distribue les sections utiles
aux composants ; aucun composant ne relit son propre fichier INI.

Les chemins du modèle OpenVINO E5 restent pour le moment dans
`.var/config/love_installed_runtime.ini`. Ce fichier privé d'installation
conserve son emplacement, son contenu et son rôle actuels ; il n'est pas
fusionné dans les quatre fichiers globaux. `language_models.ini` décrit le
profil E5 (tokenizer, périphérique, dimension, pooling, normalisation,
distance et préfixes), sans dupliquer les chemins du modèle.

La première version de `paths.ini` ne reprend que les chemins opérationnels
déjà établis dans le code : racines dépôt/configuration/état, journal du
service et journal Cell Lens. Les chemins de données, sockets et autres
répertoires runtime ne seront ajoutés qu'après inventaire de leurs valeurs
canoniques ; aucune valeur n'est devinée. Les chemins de modèles ne relèvent
pas de `paths.ini`.

OpenRC reste strictement responsable du lancement, de l'arrêt et de la
supervision du processus. Il ne charge ni ConfigObj, ni fichiers INI, ni
paramètres métier.

Le chargement du catalogue `language_models.ini` ne signifie pas encore que
le registre d'inférence actif consomme ces profils : le branchement vers les
composants OpenVINO/tokenizer existants reste une étape distincte. À ce stade,
aucun modèle n'est chargé ni remplacé par le seul fait de lire ce fichier.
De même, les politiques Scheduler autres que l'intervalle de cycle sont
disponibles dans le contexte typé et transmises à la fabrique runtime ; leur
application effective à l'admission reste liée à la fermeture du point 5.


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
