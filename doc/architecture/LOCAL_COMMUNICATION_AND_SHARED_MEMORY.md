# Communication locale et espaces mémoire partagés

## Statut et portée

Ce document décrit les mécanismes déjà définis dans le dépôt et distingue leur état d'implémentation. Il ne transforme pas une proposition de transport en décision obligatoire.

Les échanges internes au Scheduler et au noyau réutilisent les interfaces déjà prévues. Les messages métier `CELL_MESSAGE` émis par les proxies transportent leur enveloppe JSON dans un memfd scellé ; les blocs volumineux restent des memfd bruts séparés référencés par DataHandle. Les notifications compactes `CellState` adressées uniquement à `observer:cell-lens` peuvent être publiées directement sans pièce jointe : elles ne constituent pas un échange métier entre composants. Aucun socket ou canal de communication parallèle n'est ajouté pour le chemin local.

## Principe

L'architecture conserve un seul flux cellulaire et une seule topologie de cellules. À partir des mêmes événements, états et relations observés, Cell Lens extrait trois lectures sémantiques : les messages cellulaires, les références et usages de données (DataHandle/memfd), et les interactions avec les processus, logiciels, services et matériels externes. Ces lectures se recoupent : un même échange peut contribuer à plusieurs d'entre elles. Elles ne créent ni tunnels, ni réseaux, ni transports indépendants. Le Scheduler reste l'autorité d'admission et d'orchestration.

- **Messages cellulaires locaux :** EventBus transporte les messages `CELL_MESSAGE` en adressage composant ou en diffusion. Les requêtes de service via `ComponentProxyBase.request_cell()` sont admises par PolicyEngine puis publiées directement sur EventBus, sans PriorityQueue ni Dispatcher ; elles ne constituent pas une tâche Scheduler. Les événements à dispatcher utilisent `Scheduler.emit()` et la chaîne PolicyEngine → PriorityQueue → Dispatcher → EventBus. Chaque composant garde la propriété de ses résultats dans sa mémoire Python ; leur publication reste explicite, bornée et corrélée. EventBus ne décide ni de l'admission ni de l'exécution et n'applique pas lui-même les politiques d'autorisation.
- **Références de blocs dans les messages cellulaires :** `Event.data_handles` transporte des références typées `DataHandle` avec le message, y compris dans les demandes/réponses. Le contrat `missipy.shm.data_handle.v1` identifie le bloc, son stockage, son producteur, sa zone, son schéma de contenu, sa taille, son empreinte et sa date de création. Le message fournit en plus l'émetteur, le destinataire et la corrélation : Cell Lens peut donc relier la référence au trajet de contrôle observé sans assimiler le contenu du bloc au message EventBus.
- **Observation :** les abonnements `subscribe()` existants continuent de recevoir les événements publiés, y compris les messages cellulaires. Les observateurs, Cell Lens, PassiveSupervisor et VisPy ne prennent aucune décision. KernelTelemetry est un consommateur ordinaire, pas un collecteur exclusif ni un passage obligatoire.
- **État et résultats à la demande :** le Scheduler conserve le chemin de requête/réponse corrélée existant. `ContextRequestHandler` peut interroger les `ComponentProxy` actifs ou un composant ciblé ; `ContextCollector` rassemble les réponses et publie des copies `CONTEXT_REPLY`. Les résultats métier et d'observation suivent le même principe de sélection explicite, non destructive et bornée ; aucune publication autonome ou périodique de résultats n'est activée par défaut.
- **Échanges de travail par routes :** réutiliser les contrats de commandes, références et trames de routes sous `/dev/shm`, ainsi que les mécanismes existants de notification et de drainage.

  Le chemin de requête de route du Scheduler B utilise le handler
  `ControlProxySchedulerRouteRequestHandler` lié dans
  `build_autonomous_scheduler()`. L'adaptateur s'appuie sur le
  `RouteRuntimeManager` existant et sur la table de générations ControlFS.
  Le verrou par route `generation.lock` sérialise allocation, switch,
  transitions de cycle de vie et références de consommateurs. Un switch
  conserve l'ancienne génération en drainage jusqu'à la libération de ses
  consommateurs. Les leases réutilisent le contrat `RouteLease`, avec un
  fichier distinct par génération. Ce raccord ne transforme pas EventBus en
  transport interprocessus : `SCM_RIGHTS`/`SO_PEERCRED` restent des
  primitives sans endpoint/worker raccordé à la composition actuelle.
- **Blocs volumineux memfd :** `runtime.memfd_data_block` crée des blocs Linux `memfd` scellés. Le chemin `ComponentProxyBase.emit_event()` les fait transiter par Scheduler → PriorityQueue → Dispatcher → EventBus ; les requêtes de service `request_cell()` publient directement après décision PolicyEngine. Dans les deux cas, EventBus duplique les descripteurs pour chaque destinataire local. `runtime.route_generation_memfd` relie séparément des blocs aux baux logiques de génération et ferme les FD avant de libérer la référence de génération. Lorsque cette libération retire la dernière référence d'une génération en drainage, `RouteRuntimeManager` ferme son lease, marque la génération `closed` et nettoie son répertoire runtime ; un switch sans consommateur effectue la même finalisation immédiatement. Une génération active ou encore référencée n'est jamais nettoyée. Le `DataHandle` reste une métadonnée compacte et ne permet pas à lui seul de rouvrir un memfd. Le transfert interprocessus dispose désormais des primitives `SCM_RIGHTS` et `SO_PEERCRED`, mais elles ne sont pas raccordées à un worker ou à un endpoint de processus dans la composition Scheduler actuelle.

`AF_UNIX / SOCK_SEQPACKET` n'est pas une exigence générale des échanges internes du Scheduler. Les primitives `SCM_RIGHTS` et `SO_PEERCRED` existent et sont testées, mais elles ne constituent pas encore un chemin interprocessus de bout en bout : aucun endpoint/worker n'est raccordé à la composition Scheduler actuelle. Leur utilisation reste conditionnée à une frontière de processus réelle et ne doit pas remplacer les interfaces internes existantes.

EventBus est actuellement un transport local au processus fondé sur des queues asyncio ; cette évolution ne démontre pas un transport interprocessus ou réseau. Aucun canal gRPC général ni bus de communication parallèle n'est introduit par ce document.

## Trois lectures extraites du flux cellulaire unique

Cell Lens conserve une seule scène, une seule topologie de cellules et un seul flux de communication. Les trois lectures suivantes sont des projections sémantiques sur les mêmes faits, pas trois tunnels graphiques ou transports séparés :

1. **Messages cellulaires :** événements réellement publiés, `CELL_MESSAGE` ciblés ou diffusés, demandes/réponses et observations. Les extrémités proviennent des champs source/destination et des références de composants.
2. **Données :** références de blocs attachées aux mêmes événements, puis usages locaux dont les identités sont effectivement publiées. L'identifiant, le producteur, la zone, la taille et l'empreinte viennent du `DataHandle`. Le consommateur et la génération viennent du bail/du contexte lorsqu'ils sont observés. Une référence dans un message n'est pas la preuve d'un transfert de FD interprocessus.
3. **Interactions externes :** liens publiés par les composants entre leurs cellules et les processus, logiciels, services ou matériels. Une dépendance déclarée reste distincte d'une interaction réellement observée, mais demeure représentée dans la même topologie.

Les mêmes cellules et lignes de communication portent ces lectures. Les métadonnées DataHandle enrichissent l'échange correspondant ; elles ne génèrent pas une seconde ligne. Les interactions externes sont des faits/relations rattachés aux cellules concernées. Si le destinataire ou le lecteur n'est pas connu, l'interface ne l'invente pas. Les animations représentent uniquement les événements observés et restent immobiles en l'absence d'activité. Les contenus des blocs ne sont pas affichés par défaut.

### Sémantique des liens dans Cell Lens

La géométrie des liens suit maintenant une règle unique : une ligne animée provient d'un échange journalisé avec ses véritables extrémités source/destination. Les messages adressés à `observer:*` sont des notifications de télémétrie : l'observateur n'est pas dessiné comme un composant destinataire. Une diffusion sans destinataire unique reste un signal à la source ; elle ne produit pas de faisceau artificiel vers toutes les cellules.

Les échanges GitHub observés réutilisent ce même moteur de liens et la même topologie. Les issues/cycles restent des métadonnées d'historique et ne forment plus une voie graphique indépendante. Les références `DataHandle` restent attachées à l'événement concerné, sans ligne supplémentaire.

Les interactions `virtual-process-component-binding` peuvent former une relation contextuelle explicite entre un processus et un composant. En revanche, `host-resource-association`, `hardware-source` et `scheduler-dispatch-participant` décrivent respectivement une association de contexte, une provenance ou une participation à un dispatch : elles restent dans les détails de l'état et ne sont pas dessinées comme des tunnels de données. Les dépendances d'architecture déclarées et les routes ControlProxy optionnelles ne sont pas des communications observées ; elles ne sont donc pas tracées comme des liens actifs.

### Trois groupes dans une topologie commune

La scène organise maintenant les éléments observés en trois groupes spatiaux, sans créer de sous-réseaux :

1. **Processus et applications :** processus réellement collectés, logiciels, services et applications externes. Les cellules de processus sont visibles et sélectionnables dans cette zone ; leurs liens vers les composants internes restent des relations de la topologie commune.
2. **Composants du Scheduler :** Scheduler, Dispatcher, EventBus, files, Registry, ContextEngine, PolicyEngine, télémétrie, handlers et extensions ControlProxy/RouteProxy. Les éléments seulement déclarés restent distingués des instances confirmées par un état publié.
3. **Ressources matérielles :** ressources physiques publiées, par exemple CPU et mémoire, puis GPU et périphériques lorsqu'ils disposent de cellules observées. Le collecteur matériel est un composant logiciel interne ; les cellules qu'il publie pour les ressources physiques sont rangées dans ce troisième groupe. Les métriques physiques ne deviennent jamais une capacité logique du Scheduler.

Les trois groupes partagent les mêmes cellules, identifiants, relations et événements. Un message entre deux groupes reste un seul échange du flux cellulaire ; ses références DataHandle et ses interactions externes enrichissent cet échange sans ajouter de réseau ni de ligne parallèle.

## Rôle des espaces mémoire

Les espaces mémoire partagés sont des tampons d'échange et des points d'entrée/sortie de données pour le Scheduler :

1. un composant peut déposer un volume de données destiné au Scheduler ;
2. le Scheduler peut lire ce volume, le référencer dans le traitement et décider de son acheminement ;
3. le Scheduler peut mettre à disposition un volume que le composant destinataire pourra lire ;
4. les métadonnées et références nécessaires au suivi circulent sur le canal de contrôle, tandis que le contenu volumineux reste dans l'espace mémoire.

Le `Registry` mentionné ici est uniquement l'index mémoire déjà présent dans le noyau pour retrouver les `ComponentProxy` actifs. Il ne s'agit pas d'un nouveau service de découverte, d'un bus ou d'un composant OpenRC. OpenRC conserve son rôle minimal de démarrage, arrêt et statut des composants principaux.

Ces espaces ne sont ni un bus, ni une file de tâches, ni un registre, ni un ordonnanceur secondaire. Ils ne prennent aucune décision d'admission ou de distribution. Le Scheduler reste l'autorité d'orchestration et chaque composant reste responsable de l'état et de la validité des données qu'il produit.

Les métadonnées associées devront permettre d'identifier au minimum le producteur, le destinataire ou la destination logique, le format, la taille, l'identité/version de la donnée, la provenance et les informations de fraîcheur utiles. Les modalités précises de validation et de synchronisation seront définies avec les contrats concernés.

## Cycle de vie et contrôle des accès

La création, le montage/attachement, le démontage/détachement et la libération des espaces mémoire relèvent de modules dédiés. Ils ne doivent pas être confondus avec le Scheduler ni avec le transport lui-même.

Ces modules de cycle de vie gèrent les mécanismes d'ouverture et de fermeture des accès — les « vannes » — selon les états, autorisations et conditions d'utilisation définis par l'architecture. Le Scheduler exprime le besoin d'échange dans le cadre de sa tâche ; il ne remplace pas ces modules spécialisés et ne manipule pas directement leur politique interne.

Le détail des états de vanne, des transitions, des règles de concurrence, des quotas, du nettoyage après erreur ou arrêt de processus et des garanties d'isolation reste à spécifier avant l'implémentation. Il faudra notamment éviter qu'un descripteur ou un espace mémoire reste accessible au-delà de sa durée d'autorisation.

## Séparation des responsabilités

- **Scheduler :** décide de l'admission, de l'affectation et du moment où les données sont nécessaires ; expose les points d'entrée/sortie logiques du traitement.
- **Contrats et interfaces de communication existants :** transportent les demandes, réponses, commandes, références et métadonnées selon le chemin concerné.
- **Espaces mémoire partagés, cible `memfd` :** tamponnent les données volumineuses ; le mécanisme de remise du descripteur dépend du découpage réel des processus.
- **Modules de cycle de vie :** créent, attachent, détachent, ferment et libèrent les espaces ; contrôlent les vannes d'accès.
- **Composants producteurs/consommateurs :** restent propriétaires de leurs données, de leur format et de leur état de fraîcheur.
- **PostgreSQL :** conserve l'état métier durable et les références durables nécessaires ; un espace mémoire temporaire ne devient pas une autorité durable.

## Mécanisme de routes et cycle d'ouverture/fermeture déjà présent dans le dépôt

Les travaux historiques ont déjà posé le vocabulaire et plusieurs briques de ce mécanisme. Il faut les réutiliser et les raccorder, pas créer un second système.

### Surfaces et responsabilités retrouvées

- **ControlFS** (module 'runtime.controlfs_manifest') porte l'état déclaratif des routes souhaitées : manifestes sous 'desired/routes/<route_id>/'. Le Scheduler écrit cet état après autorisation ; ce n'est ni le canal de données ni la mémoire partagée elle-même.
- **ControlProxyPump** (fonction 'runtime.controlproxy_pump.tick_controlproxy') exécute un tick synchrone explicite. Il compare l'état désiré et l'état actif, puis matérialise les routes manquantes. Ce n'est pas un service résident : pas de watcher, d'inotify, de boucle permanente ou de daemon.
- **ActiveRouteMaterializer** (fonction 'runtime.controlproxy_active_routes.materialize_active_route') crée le fichier de route mmap et écrit le manifeste et le statut actifs dans ControlFS.
- **RouteDevShmRuntime** (module 'runtime.route_dev_shm_runtime') valide le point de placement explicite sous '/dev/shm', vérifie le tmpfs et prépare le répertoire runtime. Il refuse le fallback implicite.
- **RouteLease** (module 'runtime.controlproxy_route_lease') conserve l'état d'accès d'une route : 'not_leased → leased → active → draining → closed'. Il représente l'état de la réservation et de l'ouverture logique ; il ne constitue pas à lui seul une révocation au niveau du noyau.
- **RouteGenerationLifecycle** (module 'runtime.route_generation_lifecycle') formalise le cycle 'candidate → active → draining → closed → cleanup'. Le nettoyage supprime les fichiers d'une génération seulement après son état 'closed'.
- **RouteRuntimeManager** (module 'runtime.route_runtime_manager') expose ces opérations de génération derrière une façade runtime unique. Il ne décide ni de la politique ni de l'admission.
- **RouteProxyReconciler** (module 'runtime.routeproxy_reconciler') compare les routes souhaitées et actives et produit un plan 'create/delete/update/noop'. Il est explicitement en mode dry-run : il ne monte rien, ne démonte rien et ne surveille pas ControlFS.
- **RouteProxyFlowControlContract** (module 'context.route_proxy_flow_control_contract') décrit des baux, permissions d'écriture, états de zones, clôtures de génération et signaux de pression. Son constructeur de paquet est déclaratif et ne touche pas lui-même à '/dev/shm'.

### Ce que le runtime courant fait réellement

Le chemin Scheduler/ControlProxy historique actuellement présent passe par :

```text
demande de route déjà autorisée par Scheduler
  → ControlProxySchedulerAdapter
  → manifeste désiré ControlFS
  → SchedulerRouteAdapter / SchedulerRouteHandshake
  → ControlProxyPump (tick explicite)
  → ActiveRouteMaterializer
  → fichier mmap ring.bin sous le runtime root
  → manifeste + statut actifs ControlFS
  → acquisition / activation du RouteLease
```

Le retrait logique suit les transitions de bail et de génération, puis le nettoyage des fichiers d'une génération fermée. Le pump courant ne traite pas les actions 'update' et 'delete' : il les reporte explicitement au chemin de génération/drain/cleanup. Sur l'action 'create', il ne remplace plus un ring existant : le chemin de réutilisation vérifie les dimensions et l'identité de la décision conservée dans le status mmap ; une incompatibilité est refusée sans toucher au ring, et une correspondance conserve le status existant sans le réécrire.

### Écarts à ne pas masquer

Les éléments suivants ne sont pas démontrés comme achevés dans le runtime courant :

1. 'RouteProxyReconciler' n'est pas un daemon passif qui surveille ControlFS ; il ne fait qu'un plan à la demande.
2. Le pump matérialise des routes manquantes, mais ne réalise pas le cycle complet d'update/delete.
3. Les transitions 'RouteLease' écrivent un état JSON ; elles ne prouvent pas à elles seules que tous les accès concurrents sont bloqués ou révoqués au niveau du transport.
4. Le chemin Scheduler/ControlProxy historique utilise 'ActiveRouteMaterializer', tandis que 'RouteRuntimeManager' expose le cycle plus récent par générations. Le pump historique est désormais fail-closed sur le remplacement : il demande une réutilisation non destructive et refuse les dimensions du ring incompatibles. Cette protection ne lui fait toujours pas consulter la table des générations et ne réalise pas la rotation. Leur raccordement complet dans une seule composition runtime doit être vérifié ; leur coexistence dans le dépôt ne prouve pas qu'ils forment déjà un seul parcours.
5. Le transport mmap présent est un prototype de fichiers à slots fixes. Le module 'mmap_fixed_slot_route' le décrit comme file-backed et single-process, sans garantie de sûreté interprocessus.
6. Le chemin memfd local des messages métier est raccordé : `ComponentProxyBase.emit_event()` passe par Scheduler → PolicyEngine → PriorityQueue → Dispatcher → EventBus ; `ComponentProxyBase.request_cell()` et `Scheduler.request_cell()` passent par PolicyEngine puis EventBus directement. Chaque destinataire local reçoit son propre descripteur. Pour les transferts de route, `runtime.route_memfd_binding.recv_route_memfd_fds()` instancie maintenant `RouteGenerationMemfdConsumer` : il valide le lease, le pair Unix et la génération active avant réception, revalide après réception le snapshot de lease fourni (dont le TTL), le pair Unix et la table de générations relue ; le helper ne recharge pas lui-même `lease.json`, qui doit être lu depuis ControlFS par l'appelant avant l'appel. Il acquiert ensuite une référence puis ferme les descripteurs temporaires reçus. Ce raccord existe au niveau du helper, mais aucun endpoint/worker de la composition Scheduler/OpenRC ne l'appelle encore. Le transport mmap reste un prototype distinct.

Dans cette architecture, « ouvrir/fermer une vanne » désigne l'autorisation et le cycle de vie d'une route d'accès. Les opérations existantes de matérialisation et de nettoyage ne doivent pas être présentées comme des appels système Linux 'mount(2)' / 'umount(2)'. Si un montage de namespace ou de système de fichiers est réellement requis ultérieurement, il devra rester sous la responsabilité du module système spécialisé, distinct du Scheduler, de ControlFS et du transport.

### Suite de raccordement

La suite porte sur le raccordement des responsabilités de route déjà présentes : demande autorisée du Scheduler, état désiré ControlFS, matérialisation de génération, bail associé à une génération, drainage, fermeture et nettoyage. Le transport memfd local des composants existe déjà ; c'est son intégration au cycle de génération et, seulement si une frontière de processus l'exige, le transfert SCM_RIGHTS de bout en bout qui restent à achever. Réutiliser les modules existants sans créer un autre manager, watcher, bus ou ordonnanceur.
## Audit du raccordement à la composition OpenRC actuelle

L'audit de la branche `docs/unification-027x` distingue désormais les briques de route historiques de la composition réellement installée.

### Fondation OpenRC

- `LoveExternallyManagedInstalledBackendFoundation` construit un seul `Scheduler`, un seul `Dispatcher` et un seul `EventBus` dans `_build_scheduler_stack()`.
- Le `Dispatcher` est créé vide à cet endroit. La fondation conserve une référence vers lui, mais le bundle final `GitHubResearchLoveExternallyManagedInstalledComponents` ne porte pas de port `dispatcher` explicite.
- La composition finale transmet le Scheduler au service OpenRC et compose les dix handlers du cycle de recherche via `SchedulerCanonicalBoundedCycle` et `SchedulerReadyTaskStepRunner`. Ces dix handlers ne sont pas les handlers d'événements du `Dispatcher` historique.
- Le contrat `CanonicalSchedulerProcess` n'expose que `running`, `run()` et `shutdown()`. Le service OpenRC ne possède donc pas, par son contrat, de point d'enregistrement de handler.
- Les tests de la composition installée vérifient le Scheduler, le cycle durable et les dix handlers métier ; ils ne vérifient pas l'enregistrement de `ControlProxySchedulerRouteRequestHandler` ni un parcours de route depuis le Scheduler OpenRC.

En conséquence, la présence de `EventType.SCHEDULER_ROUTE_REQUEST`, du handler ControlProxy et de l'adaptateur dans le dépôt ne prouve pas qu'ils sont enregistrés dans le Dispatcher de la composition OpenRC installée.

### Deux chemins de route coexistent encore

1. **Chemin Scheduler/ControlProxy historique :** `ControlProxySchedulerRouteRequestHandler` résout `runtime.controlproxy_scheduler_adapter`, qui écrit le manifeste désiré puis appelle `scheduler_route_adapter.prepare_route_for_scheduler()`. Le handshake déclenche `ControlProxyPump`, matérialise l'ancienne route mmap à slots fixes, puis crée/active un `RouteLease`.
2. **Chemin de générations :** `RouteRuntimeManager` utilise `RouteGenerationTable`, le verrou interprocessus, `RouteGenerationLifecycle` et le materializer de génération. `ControlProxyRouteRuntimeHandler` sait déléguer une décision déjà préparée au manager, mais ce handler n'est pas raccordé à la composition OpenRC auditée.

Ces deux chemins ne doivent pas être considérés comme un parcours unique. Le handshake historique ne passe pas par `RouteRuntimeManager`; le handler du manager attend un payload contenant une enveloppe de dispatch et une `RoutePrepareDecision`. La composition doit choisir le chemin de générations comme cycle de vie canonique, puis raccorder l'entrée Scheduler à ce chemin. Il ne faut pas simplement ajouter un second appel au manager après le handshake historique.

### Ouverture, fermeture et « vannes »

Les états `leased`, `active`, `draining` et `closed` sont des états logiques persistés. Le cycle de génération autorise le nettoyage des fichiers après fermeture logique. Ils ne prouvent pas à eux seuls :

- la révocation d'un descripteur déjà transmis à un processus consommateur ;
- l'arrêt ou la synchronisation de tous les lecteurs/écrivains actifs ;
- la fermeture effective de chaque mapping détenu par les processus ;
- l'absence de course entre drainage, fermeture et nettoyage.

Le cycle des générations porte désormais des références explicites de consommateurs : l'acquisition n'est permise que sur une génération active ; le drainage interdit les nouvelles acquisitions mais autorise les libérations ; la fermeture est refusée tant qu'une référence de consommateur subsiste ; le nettoyage reste après fermeture. Ces références sont des baux logiques de génération, pas des descripteurs memfd et pas une preuve de révocation noyau. Le consommateur doit fermer ses propres duplicatas memfd avant de libérer sa référence de génération. `RouteGenerationMemfdConsumer` applique cet ordre ; le wrapper route-bound `recv_route_memfd_fds()` l'acquiert à la réception SCM_RIGHTS et retourne cet objet au code appelant, tandis que le transport bas niveau `recv_memfd_fds()` conserve son contrat `MemfdFdDelivery`. Le binding vérifie aussi que le lease désigne exactement le handle de la génération encore active dans `RouteRuntimeManager`. Ce raccord de protocole ne constitue pas encore un endpoint appelé par le Scheduler/OpenRC et ne traite pas la récupération des références après crash. Les `DataHandle` peuvent être joints aux messages cellulaires via `Event.data_handles`, tandis que la remise effective du descripteur reste une opération explicite.

Le terme montage/démontage ne doit pas être interprété comme un appel Linux `mount(2)` / `umount(2)` : le code examiné prépare un répertoire sous un `/dev/shm` déjà monté en tmpfs et crée/supprime des fichiers ou générations. Aucun montage de namespace ou de système de fichiers n'est démontré.

### Incompatibilité précise entre les deux cycles d'accès

Le `RouteRuntimeManager` actuel expose `materialize_generation`, `activate_generation`, `mark_draining`, `mark_closed` et `cleanup_closed`, mais il ne pilote pas `RouteLease`. À l'inverse, `prepare_route_for_scheduler()` crée ou réutilise un `RouteLease` à partir de `active_status_path` produit par l'ancien materializer. Les fichiers d'état, les références de route et les transitions ne sont donc pas interchangeables.

Le futur raccordement doit définir un contrat d'accès par génération (ou adapter explicitement le bail existant pour qu'il référence une génération déterminée). Une route logique peut avoir plusieurs générations ; un unique `lease.json` indexé seulement par `route_id` ne suffit pas à démontrer quels consommateurs détiennent encore quelle génération. Le drainage doit être associé à la génération exacte et empêcher les nouvelles acquisitions avant d'attendre la libération des accès existants.

Le handler `ControlProxyRouteRuntimeHandler` actuel reçoit une `RouteDispatchFilterEnvelope` et une `RoutePrepareDecision` déjà construites. Il ne convertit pas lui-même le `SchedulerRouteRequest` historique en ces contrats. Cette conversion, la décision de sizing et la validation de la génération doivent être définies comme une seule frontière d'adaptation, sans appeler l'ancien handshake qui matérialise déjà une autre route.

### Ordre de raccordement retenu

1. Exposer le point de raccordement au Dispatcher canonique déjà créé par la fondation OpenRC, sans créer un autre Dispatcher.
2. Construire une seule instance de `RouteRuntimeManager` à partir des racines ControlFS et `/dev/shm` explicites, sous contrôle des politiques existantes.
3. Adapter le handler ControlProxy existant pour transformer la demande Scheduler déjà autorisée en enveloppe et décision typées, puis déléguer au chemin de générations canonique.
4. Définir et raccorder les transitions de drainage/fermeture avec preuve qu'aucun consommateur n'utilise encore la route avant révocation et nettoyage.
5. Ajouter des tests de composition OpenRC couvrant l'enregistrement, l'ouverture, l'utilisation, le drainage, la fermeture, la reprise après erreur et le nettoyage.
6. Le wrapper route-bound `recv_route_memfd_fds()` raccorde maintenant la réception SCM_RIGHTS à `RouteGenerationMemfdConsumer` : il acquiert la référence du consommateur, ferme la livraison temporaire et retourne l'objet qui conserve les duplicatas jusqu'à sa fermeture. Il reste à raccorder ce wrapper à un véritable endpoint/worker de la composition Scheduler/OpenRC, si cette frontière de processus est effectivement retenue. Ne pas ajouter un autre transport, bus ou gestionnaire de cycle de vie.

Ce raccordement doit rester dans la composition process-local déjà existante. Il ne nécessite ni nouveau manager global, ni watcher permanent, ni boucle d'orchestration supplémentaire.
## Limites et points à valider avant implémentation

Le transport memfd process-local des messages métier et la duplication des FD par destinataire sont déjà implémentés. Le wrapper route-bound `recv_route_memfd_fds()` relie maintenant SCM_RIGHTS à une génération active : il vérifie le lease, le pair et la table de générations, puis acquiert une référence via `RouteGenerationMemfdConsumer` avant de rendre les blocs reçus. La fermeture de cette référence suit la fermeture des duplicatas ; le drainage empêche toute nouvelle acquisition et la fermeture de génération reste refusée tant qu'un consommateur est enregistré. Il reste à appeler ce wrapper depuis un endpoint/worker réellement intégré à la composition Scheduler/OpenRC, à raccorder le pump et l'adaptateur Scheduler au même matérialisateur génération-aware, et à définir le lease multi-génération nécessaire à la rotation g1→g2. Les primitives SCM_RIGHTS/SO_PEERCRED ne forment donc toujours pas un parcours interprocessus de bout en bout dans le runtime installé.

Les validations restantes portent donc sur :
- le raccord du consommateur memfd de génération à la composition existante ;
- la propriété, la durée de vie et la révocation des FD lors du drainage ;
- la synchronisation producteur/consommateur et le nettoyage après échec, timeout ou arrêt ;
- les limites, quotas, pression mémoire et contrôles d'accès ;
- des tests de composition démontrant ouverture, utilisation, drainage, fermeture, reprise et nettoyage.

Aucun gestionnaire global, socket anticipé, bus parallèle ou orchestrateur supplémentaire ne doit être introduit pour achever ce raccordement.


## Règle de stockage local et de transmission

Les composants conservent leurs résultats dans leurs propres structures Python
bornées. Il n'y a ni stockage central, ni vidage automatique, ni publication
automatique à chaque résultat, à intervalle régulier ou au seuil d'un tampon.
Les données sont récupérées par requête ciblée avec filtres (plus récents,
plus anciens, pending, curseur, depuis une date monotone ou période), limite
d'éléments et budget maximal en octets.

La sélection ne consomme pas les données. Un acquittement explicite marque
uniquement les références acceptées par le destinataire ; les erreurs, refus
et timeouts laissent les résultats en attente. Une capacité saturée refuse
explicitement le nouvel ajout au lieu d'évincer silencieusement les éléments
existants. Un envoi en fin de traitement reste possible sur configuration
explicite, avec destinataire et budgets, et demeure désactivé par défaut.

Le canal EventBus porte les demandes/réponses, les références et les résultats
structurés sélectionnés. Les gros blocs continuent d'utiliser DataHandle et
memfd. Les transmissions passent par le Scheduler et son PolicyEngine ; aucun
nouveau bus, gestionnaire de stockage ou système de sécurité parallèle n'est
introduit.


## Décision de transport unifié : EventBus + memfd

Le contrat métier implémenté conserve un seul transport cellulaire et un plan de données memfd associé.
EventBus n'est pas remplacé par memfd :

- **EventBus** reste le transport et l'autorité de distribution du flux cellulaire ; il ne décide pas de l'admission.
- **memfd** porte l'enveloppe JSON des messages métier `CELL_MESSAGE` émis par les proxies et les blocs de données métier dans des blocs distincts ; les références DataHandle identifient les blocs binaires. Les notifications compactes d'observation vers `observer:cell-lens` sont l'exception sans FD ; elles ne sont pas des échanges métier.
- **JSON UTF-8** est le format des corps de messages structurés et réside dans
  un bloc memfd comme les autres contenus.
- **Binaire typé et versionné** est réservé aux gros objets pour lesquels il
  évite une conversion JSON coûteuse. Le descripteur annonce schéma, version,
  taille et, selon le type, dtype, shape et ordre mémoire.
- Les événements non cellulaires restent soumis à leur contrat Event propre ; ils ne constituent pas une voie de communication `CELL_MESSAGE` parallèle.

Un DataHandle est une référence, pas un descripteur. Le producteur conserve
la propriété du bloc initial ; chaque destinataire reçoit une référence FD
indépendante et la ferme explicitement. Les blocs sont scellés avant
publication. Toute modification crée un nouveau bloc/version.

Les liens entre blocs sont des références logiques typées vers des DataHandle.
Ils peuvent décrire un ensemble cohérent (données, dimensions, métadonnées,
provenance) sans exposer de pointeur mémoire. Le producteur reste propriétaire
du manifeste et des blocs ; aucun registre ou gestionnaire mémoire central
n'est ajouté. Un contrat BlockLink/BlockSet dédié sera créé uniquement si
les usages réels démontrent un besoin de validation au-delà de DataHandle.

## Contrôle d'accès Unix

Les seals memfd garantissent l'immuabilité après publication, pas
l'autorisation d'accès. La possession du FD donne l'accès effectif au bloc.
Les permissions Unix et l'identité UID/GID complètent le contrôle, sans
remplacer l'admission du Scheduler ni la décision du PolicyEngine. Un simple
dup() conserve le mode d'accès du descripteur source et ne crée pas un FD
lecture seule. La remise d'un FD est donc précédée de l'admission, puis
contrôlée par les chemins ControlProxy/RouteProxy existants.

Le chemin des composants et de l'EventBus reste intra-processus. Les primitives `SCM_RIGHTS` et `SO_PEERCRED` sont implémentées et testées séparément, mais ne sont pas raccordées à une frontière interprocessus réelle ni à un cycle de vie de worker ; elles ne constituent donc pas encore un transport interprocessus de bout en bout.

## État de raccordement

Les enveloppes JSON memfd des messages métier émis par les proxies sont intégrées au runtime. `ComponentProxyBase.emit_event()` suit `Scheduler.emit()` → PolicyEngine → PriorityQueue → Dispatcher → EventBus ; `ComponentProxyBase.request_cell()` et `Scheduler.request_cell()` vérifient PolicyEngine puis publient directement par EventBus, sans passer par la file ni le Dispatcher. `EventBus.request/reply` utilise le même format JSON/memfd. Les blocs binaires bruts sont attachés séparément lorsqu'ils sont nécessaires. Les notifications d'observation compactes vers Cell Lens restent distinctes ; aucun chemin métier parallèle en clair n'est autorisé.


## Accès memfd par capacité de composant

Le proxy commun encode le corps JSON de chaque message métier `CELL_MESSAGE`
qu'il émet dans un bloc memfd scellé. L'enveloppe décodée contient les champs typés de
commande et les références `DataHandle` ; les blocs de données supplémentaires
restent bruts et séparés. Des blocs
supplémentaires (par exemple des données binaires) peuvent accompagner le
message lorsque le composant émetteur les possède et les fournit explicitement.
Le destinataire acquiert sa propre référence FD via son proxy. Les blocs associés
à une tâche sont libérés à sa fin ou à son annulation, après qu'aucun worker ne
les utilise encore ; les blocs appartenant au composant sont libérés à son arrêt.
La fermeture d'une référence ne ferme pas les duplicatas indépendants des autres
consommateurs.

L'accès direct aux opérations de blocs n'est pas ajouté au contrat universel
`Component`. Un composant ne reçoit la façade `data_blocks` que s'il expose
explicitement `bind_data_blocks_access(access)`. Cette façade passe par le
`ComponentProxyBase` du composant et donne accès à ses seules références
actives : création, lecture, duplication, consultation et libération. Les
composants qui ne déclarent pas cette capacité n'obtiennent pas d'API directe
de manipulation memfd.

Les messages métier émis par les proxies utilisent une enveloppe JSON memfd, que l'émission passe par `Scheduler.emit()` ou par le chemin direct PolicyEngine → EventBus d'une requête de service. La capacité memfd ne constitue ni une autorisation de routage ni un chemin de communication parallèle. Les paramètres simples restent lisibles dans l'enveloppe ; les données volumineuses sont des blocs bruts distincts. Les notifications compactes Cell Lens peuvent être publiées sans FD car elles sont exclusivement destinées à l'observation. Les autres types d'événements conservent leur contrat Event propre.

La capacité d'accès aux blocs reste opt-in par composant : seuls les composants
qui doivent lire ou produire des données binaires de tâche reçoivent la façade.
Le composant PostgreSQL l'utilise pour recevoir et restituer les artefacts CAS ;
les composants qui ne manipulent que des paramètres simples n'ont pas besoin
d'une API métier de manipulation des descripteurs.


## Service cellulaire de sous-processus local partagé

`LocalProcessComponent` est un composant de service réutilisable, appelé par
`ComponentCellAccess.request_cell()` via le Scheduler, PolicyEngine,
Dispatcher et EventBus existants. Poubelle en est le consommateur principal
pour les opérations GitHub d'intake ; GitExchange est un appelant additionnel
explicitement autorisé, pas le propriétaire de LocalProcess.

Son `parent_component_ref` décrit son placement et son propriétaire
hiérarchique ; ce lien ne définit pas à lui seul les droits d'appel. Les autres
appelants sont déclarés explicitement dans
`allowed_caller_component_refs`. Le proxy du composant appelant ajoute les
références `caller_component_ref` et `caller_execution_ref` depuis son
contexte d'exécution ; LocalProcess vérifie l'identité de source, la
correspondance des métadonnées et l'appartenance à la liste autorisée.

L'ouverture des appelants ne transforme pas le composant en shell distant :
les opérations restent typées et allowlistées dans `LocalProcessRequest`.
Aucun exécutable, fragment shell, répertoire de travail ou `argv` arbitraire
n'est fourni par le demandeur. Chaque nouvelle capacité de processus doit
ajouter un contrat d'opération borné et ses validations propres.

Chaque invocation démarre dans une session et un groupe de processus dédiés
(`start_new_session=True`). À la fin du leader, LocalProcess vérifie
encore l'existence du groupe : un leader terminé ne suffit pas à conclure que
ses descendants ont disparu. Si des membres restent, le propriétaire envoie
SIGTERM, attend dans une fenêtre bornée, puis SIGKILL et vérifie la disparition
du groupe. La collecte stdout/stderr est elle aussi bornée ; un flux qui reste
ouvert fait échouer la requête au lieu de bloquer indéfiniment. Cette vérification
ne couvre que le groupe initial : un descendant qui s'en détache n'est pas
prouvé mort. Elle ne constitue ni une preuve durable après crash ni un
placement cgroups v2. Ces deux frontières restent distinctes et non validées.
