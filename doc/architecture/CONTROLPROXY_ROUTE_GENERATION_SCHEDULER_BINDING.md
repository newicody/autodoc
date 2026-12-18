# Raccord Scheduler B — routes ControlProxy génération-aware

## Statut

Le chemin de requête de route du Scheduler canonique B est désormais lié au
handler `ControlProxySchedulerRouteRequestHandler` dans
`build_autonomous_scheduler()`. Il ne passe plus, dans cette composition,
par le pump historique ni par `prepare_route_for_scheduler()`.

Le raccord conserve les composants, interfaces et autorités déjà présents.
`RouteRuntimeManager` reste une façade de runtime appelée par le handler ;
ce n'est ni un Scheduler supplémentaire, ni un composant autonome, ni un
orchestrateur concurrent.

## Parcours installé dans le code

```text
OpenRC
  -> build_autonomous_scheduler() — Scheduler B unique
  -> Scheduler.bind_route_request_handler(...)
  -> SCHEDULER_ROUTE_REQUEST
  -> ControlProxySchedulerRouteRequestHandler
  -> runtime.controlproxy_scheduler_adapter
      -> validation du payload déjà autorisé
      -> ControlFS explicite + racine /dev/shm existante
      -> manifeste désiré idempotent
      -> RoutePrepareDecision et politique de sizing existante
      -> RouteRuntimeManager
          -> materialize_generation()
          -> activate_generation() ou switch_generation()
      -> lease ControlProxy propre à la génération
  -> réponse Scheduler corrélée
```

Le payload reste déjà autorisé : cet adaptateur ne choisit pas les tâches et ne
prend aucune décision d'admission ou de politique. Le contrat
`SchedulerRouteRequest` conserve l'identité de la requête, la route, la
tâche, le holder, le scope et la référence de décision de politique.

## Verrou partagé des générations

Le verrou existant est `RouteGenerationFileLock` :
`fcntl.flock` sur
`active/routes/<route_id>/generation.lock`. Il est utilisé par le
matérialisateur génération-aware et par les opérations de cycle de vie :
activation, drainage, fermeture, acquisition/libération des références de
consommateurs et nettoyage.

Le nouveau switch effectue sous ce même verrou une seule mutation cohérente de
la table : la génération auparavant active devient `draining`, la
candidate devient `active` et `active_generation` pointe vers la
nouvelle génération. Les références de consommateurs de l'ancienne génération
sont conservées. Elle ne peut donc pas être fermée avant leur libération.

Ce verrou protège les mutations de l'état des générations. Il ne rend pas les
écritures de plusieurs fichiers indépendantes atomiques au sens d'une
transaction PostgreSQL ; le code doit continuer à échouer fermé si une
écriture intermédiaire échoue.

## Commit durable et reprise ControlFS

La table
`active/routes/<route_id>/generation_state.json` est le point de commit
canonique d'une génération. Les écritures d'état ControlFS utilisées par ce
parcours demandent une écriture durable : synchronisation du fichier temporaire,
remplacement atomique, puis synchronisation du répertoire parent. Le ring
nouvellement créé est également flushé/fsyncé, avec son entrée de répertoire,
avant que sa génération puisse être publiée dans la table.

Les `generations/gN/status.json` sont des projections, pas une seconde
autorité. Une interruption après leur écriture mais avant le commit de la table
peut les laisser en avance. Avant de résoudre une nouvelle requête Scheduler,
le manager les compare à la table sous le verrou existant et les réécrit depuis
celle-ci si nécessaire.

La matérialisation crée d'abord une table vide durable lorsqu'il s'agit de la
première génération, puis le ring, le statut de génération et enfin le nouvel
état de table. Si le processus s'interrompt avant ce dernier commit, la
prochaine tentative reprend sous le même verrou : seuls les artefacts du
`next_generation` non présent dans la table peuvent être supprimés puis
recréés. En l'absence de table canonique, en présence d'un lien symbolique,
d'un lease/cleanup inattendu ou d'un fichier inconnu, la récupération échoue
fermée et ne supprime rien.

Cette tranche répare les projections et les allocations candidates non
commitées ; elle ne transforme pas plusieurs fichiers ControlFS/lease en une
transaction multi-fichiers. Le ring reste placé sous `/dev/shm` (tmpfs) :
après un redémarrage hôte, une table ControlFS persistante peut donc référencer
un ring disparu. Le rejeu vérifie désormais les chemins et les fichiers du ring
et de son statut mmap avant de répondre ; une génération commise incomplète
échoue fermée, sans recréation silencieuse ni effacement des références.

La stratégie explicite de remplacement d'une génération après redémarrage,
la preuve de vie des consommateurs après un crash du Scheduler ou d'un worker,
les tests d'interruption à chaque frontière lease/table et le worker SCM_RIGHTS
installé restent à couvrir.

## Leases par génération

Le contrat `RouteLease` existant est réutilisé sans inventer un second
contrat. Le chemin génération-aware est désormais :

```text
active/routes/<route_id>/generations/g1/lease.json
active/routes/<route_id>/generations/g2/lease.json
...
```

Chaque génération conserve donc son identité, son holder, son scope, son TTL
et son état. Lors du switch, le lease de l'ancienne génération passe à
`draining` et le nouveau lease passe à `active`. L'ancien lease
n'est pas écrasé par le nouveau. Les helpers de lease génération-aware
réutilisent le même verrou de route pour leurs lectures/écritures protégées.

Les fonctions singleton `acquire_route_lease()` et
`transition_route_lease()` restent disponibles pour compatibilité, mais
elles ne sont plus utilisées par le handler de route du Scheduler B.

## Preuve de vie et remplacement contrôlé après perte tmpfs

`RouteGenerationMemfdConsumer.acquire()` enregistre désormais, avec sa
référence, l'identité de son processus propriétaire : boot ID Linux, PID et
heure de démarrage `/proc/<pid>/stat`. Cela distingue une incarnation de
processus d'un PID réutilisé.

Avant de résoudre une nouvelle requête de route, l'adaptateur demande au
`RouteRuntimeManager` de réconcilier les références. Seules les références
dont la disparition est démontrée par le noyau sont retirées. Une référence
vivante reste conservée. Une entrée procfs absente n'est considérée morte que
si `kill(pid, 0)` retourne `ESRCH` ; `EPERM`, `hidepid`, une erreur procfs
ou une preuve indisponible conservent la référence et sont rapportés comme
non vérifiés. Une référence historique sans identité reste également conservée.

Si un ring commis sous `/dev/shm` a disparu, son rejeu exact continue d'échouer
fermé. Une requête Scheduler distincte et autorisée peut matérialiser
`gN+1` uniquement après disparition prouvée de tous les consommateurs de
l'ancienne génération. La rotation et le nettoyage utilisent toujours le
verrou et le manager existants ; aucune référence non vérifiée n'est effacée.

Cette tranche ferme la preuve de liveness des consommateurs locaux identifiés
et le premier protocole de remplacement du ring après redémarrage hôte. Elle
ne prouve pas encore la réception SCM_RIGHTS dans un worker interprocessus
installé : chaque processus distant devra acquérir et libérer sa propre
référence via le même contrat.

## Limites encore ouvertes

- La fin de vie est maintenant raccordée à ces primitives :
  `RouteGenerationMemfdConsumer.close()` ferme d'abord les descripteurs puis
  appelle `RouteRuntimeManager.release_consumer()`. Si la génération est en
  drainage et qu'il ne reste aucune référence, le manager ferme le lease,
  marque la génération `closed` puis nettoie son répertoire runtime. Le switch
  ferme/nettoie immédiatement l'ancienne génération lorsqu'elle n'a aucun
  consommateur. Les demandes de route suivantes réconcilient aussi les états
  `draining` et `closed` laissés par une interruption. Le chemin memfd reste
  un adaptateur local : il ne prouve pas encore l'intégration à un worker
  interprocessus réel.
- Le manifeste désiré reste une projection unique par route. Un changement
  séquentiel de capacité est permis lorsqu'une génération active existe,
  qu'aucune candidate n'attend son activation et que l'identité, le scope et
  le TTL restent inchangés. Les rotations successives g1→g2→g3 préservent les
  références de consommateurs de chaque génération : la libération de g1 ne
  ferme pas g2, et inversement. Deux requêtes identiques concurrentes pour la
  même candidate convergent vers une génération et une lease uniques ; une
  requête différente pendant qu'une candidate attend son activation échoue
  fermée. Les interruptions entre écritures ControlFS restent à éprouver.
- `SCM_RIGHTS` et `SO_PEERCRED` restent des primitives testées.
  Aucun endpoint/worker n'est encore raccordé à la composition Scheduler pour
  la réception interprocessus de bout en bout.
- Le pump historique et le handshake singleton existent encore pour leurs
  usages/compatibilités historiques ; ils ne sont plus le chemin appelé par le
  handler canonique lié ici. Leur suppression n'est pas nécessaire pour que
  Scheduler B reste l'unique autorité.

La clôture exige encore des tests complets sur la composition OpenRC, des cas de
crash à chaque frontière d'écriture ControlFS, des replays concurrents pendant
une candidate, des rotations successives et le raccordement à un véritable
endpoint/worker interprocessus.


## Découplage du transport applicatif — décision du 18 décembre 2026

Le transport applicatif cellulaire canonique est l'EventBus appartenant au Scheduler B.
Les composants locaux utilisent leurs inbox via `subscribe_component()`, les
messages `CELL_MESSAGE`, les requêtes/réponses corrélées et les références
`DataHandle`. Les blocs binaires locaux sont remis par le même EventBus au
moyen de duplications de descripteurs `MemfdDataBlock`, puis attachés par
`acquire_data_blocks()`. L'EventBus ne prend aucune décision d'admission ou de
priorité : ces décisions restent au Scheduler.

Le transport de données interprocessus est distinct du transport cellulaire :
les messages de contrôle doivent emprunter le chemin cellulaire déjà établi ;
les descripteurs memfd peuvent être transmis au pair autorisé par
`SCM_RIGHTS` sur un socket Unix `SOCK_SEQPACKET`. Les primitives
`memfd_fd_transport` et `route_memfd_binding` existent, mais aucun endpoint
worker intégré à la composition Scheduler ne prouve encore ce parcours de bout
en bout. L'EventBus actuel reste local au processus ; il ne faut pas prétendre
qu'un processus Linux séparé peut s'y abonner directement.

Le code actuel couple encore la génération ControlProxy à un artefact mmap :
`RouteGenerationTable` persiste `ring_path` et `mmap_status_path`, le
matérialisateur crée `ring.bin`, et l'adaptateur refuse le replay si cet artefact
volatile manque. La décision cible est de conserver dans le plan de contrôle
l'identité des routes, les générations, les leases, les références consommateurs,
le verrou, l'activation, le drainage et la fermeture, sans utiliser le ring mmap
comme transport de messages ou de données applicatives.

La migration doit être progressive et prouvée :

1. inventorier tous les producteurs/consommateurs réels des API mmap et de
   `RouteMessage`, y compris les imports indirects et les tests d'intégration ;
2. séparer le contrat de génération (identité, état, sizing/politique si encore
   requis, consommateurs et leases) du contrat de matérialisation des octets ;
3. faire transiter les échanges locaux par EventBus + `DataHandle`/
   `MemfdDataBlock`, et ne raccorder `SCM_RIGHTS` qu'à un pair réellement lancé
   et autorisé ;
4. supprimer les chemins mmap et leurs champs persistés seulement après
   migration des consommateurs, reprise et nettoyage, et tests de compatibilité
   des états ControlFS déjà écrits ;
5. synchroniser sources, tests, code rules, architecture et roadmap dans chaque
   tranche. Aucun second bus, Scheduler, daemon, worker manager ou service ne
   doit être ajouté.

En attendant cette migration, le ring mmap reste un artefact technique de
l'implémentation actuelle, pas le transport applicatif canonique. Sa présence
ne constitue pas une preuve que les applications l'utilisent ; son retrait
n'est pas autorisé avant l'inventaire d'usage et la séparation du cycle de vie.


## Inventaire des producteurs et consommateurs mmap — 18 décembre 2026

L'inspection des modules runtime confirme les surfaces techniques suivantes :

- `MmapFixedSlotRoute.write_message()/write_frame()` encode un `RouteMessage` et écrit les octets dans `ring.bin` ; `drain()` lit les slots et les décode. Le module se décrit explicitement comme un anneau mmap fichier mono-processus.
- `route_write_notify_drain.write_route_message_and_notify()` appelle `write_message()`, puis notifie via `RouteNotifier` (eventfd ou fallback). `drain_notified_route_messages()` effectue le parcours inverse.
- `InProcessFrameRouteRuntime` et `InProcessRouteRuntime` sont des registres mémoire locaux séparés ; ils stockent des `RouteMessage`, pas les inbox EventBus.
- `FakeLocalRouteTransport` et le journal JSONL sont des outils de simulation/observation, pas des transports de production.
- `RouteGenerationTable` est le seul raccord de production identifié dans ce relevé : il crée l'anneau via `create_mmap_route_from_decision()` et persiste ses chemins. L'adaptateur Scheduler renvoie encore ces chemins, mais indique `bus_event_count=0` et `bus_context_count=0`.
- `route_memfd_binding` valide un lease et un pair Unix, puis transmet des blocs memfd ; il ne lit ni n'écrit de `RouteMessage` dans le ring.

Cet inventaire distingue donc les API de ring et leurs tests de leur raccordement au chemin cellulaire Scheduler. Il ne prouve pas qu'aucune intégration externe ou outil historique n'utilise ces API ; une suppression globale reste conditionnée à la vérification des scripts et usages installés.

**Conséquence de migration :** la première tranche de code doit supprimer la matérialisation obligatoire du ring du commit d'une génération, tout en conservant provisoirement la table, les leases, les références consommateurs et les transitions. Les champs mmap persistés nécessitent une lecture rétrocompatible : les anciennes tables doivent rester lisibles, mais les nouvelles générations ne doivent plus dépendre de l'existence de `ring.bin`. La réponse Scheduler ne doit plus présenter `ring_path` comme une capacité de transport. Les API mmap historiques ne seront supprimées qu'après cette migration et une recherche exhaustive de leurs consommateurs.
