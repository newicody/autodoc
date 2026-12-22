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
remplacement atomique, puis synchronisation du répertoire parent. La génération ne matérialise plus de ring mmap. Seuls le statut de génération
ControlFS et la nouvelle table sont écrits durablement avant que le Scheduler
puisse publier la génération.

Les `generations/gN/status.json` sont des projections, pas une seconde
autorité. Une interruption après leur écriture mais avant le commit de la table
peut les laisser en avance. Avant de résoudre une nouvelle requête Scheduler,
le manager les compare à la table sous le verrou existant et les réécrit depuis
celle-ci si nécessaire.

La matérialisation crée d'abord une table vide durable lorsqu'il s'agit de la
première génération, puis le statut de génération et enfin le nouvel état de
table. La table est le point de commit : un statut orphelin du
`next_generation` peut être supprimé puis reconstruit sous le même verrou,
mais uniquement après validation complète des artefacts attendus. En
l'absence de table canonique, en présence d'un lien symbolique, d'un
lease/cleanup inattendu ou d'un fichier inconnu, la récupération échoue
fermée et ne supprime rien.

Depuis la tranche du 19 décembre 2026, une nouvelle génération est
métadonnée uniquement : aucun dossier runtime ni `ring.bin` n'est créé.
Les anciennes tables contenant `ring_path` et `mmap_status_path` restent
lisibles ; ces champs sont facultatifs pour les nouvelles entrées et, lorsqu'ils
existent dans une ancienne entrée, doivent rester appariés et canoniques.
Le rejeu valide l'identité et les chemins déclarés, mais ne requiert plus la
présence des fichiers mmap historiques. Le nettoyage d'une génération fermée
continue de retirer un ancien répertoire runtime s'il existe.

Cette écriture ControlFS demeure composée de plusieurs fichiers et n'est pas
une transaction multi-fichiers PostgreSQL. La preuve de vie des consommateurs
et leurs leases restent nécessaires pour le drainage ; leur absence de preuve
ne doit jamais effacer une référence. Le worker SCM_RIGHTS installé et les
tests d'interruption à chaque frontière lease/table restent à couvrir.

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

## Preuve de vie des consommateurs et réconciliation des générations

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

La présence ou l'absence d'un ancien ring mmap n'est plus un critère de
rejeu : les nouvelles générations n'en créent aucun et les anciennes entrées
restent lisibles sans exiger que leurs fichiers aient survécu à un redémarrage.
Une requête Scheduler distincte et autorisée peut créer une génération
suivante selon les règles de sizing, même si des consommateurs de la génération
précédente restent non vérifiés ; ces références sont conservées et l'ancienne
génération reste en drainage jusqu'à leur libération ou une preuve noyau de
leur disparition. La rotation et le nettoyage utilisent toujours le verrou
et le manager existants ; aucune référence non vérifiée n'est effacée.

Cette tranche sépare la preuve de liveness des consommateurs de la présence
d'un artefact mmap. Elle ne prouve pas encore la réception SCM_RIGHTS dans un
worker interprocessus installé : chaque processus distant devra acquérir et
libérer sa propre référence via le même contrat.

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

La tranche du 19 décembre 2026 a réalisé le premier découplage du transport
et du cycle de vie :

- `RouteGenerationTable` ne dépend plus de `MmapFixedSlotRoute` et n'appelle
  plus `create_mmap_route_from_decision()`. Elle persiste l'identité, l'état,
  les dimensions de capacité, les références consommateurs et les chemins de
  nettoyage, mais aucun chemin de ring pour une nouvelle génération.
- Les anciens champs `ring_path` et `mmap_status_path` sont facultatifs en
  lecture, doivent être présents ensemble lorsqu'ils existent, et sont conservés
  lors de la réécriture d'une ancienne table.
- Le replay Scheduler valide l'identité et le chemin runtime canonique, pas
  l'existence d'un fichier mmap. La réponse laisse les chemins mmap à `null`
  pour les nouvelles générations.
- Les nouveaux manifestes déclarent `eventbus.memfd`. Un manifeste historique
  `mmap.fixed_slot` équivalent est migré vers cette déclaration sans modifier
  l'identité ni la capacité déjà désirée.
- La table de générations, le verrou, les leases, les références consommateurs,
  l'activation, le drainage, la fermeture et le nettoyage sont conservés.
  L'API mmap historique reste disponible pour ses consommateurs éventuels et
  n'est pas supprimée par cette tranche.

Le transport local des messages reste EventBus + `CELL_MESSAGE` et les blocs
`DataHandle`/`MemfdDataBlock`. Le binding `route_memfd_binding` et les
primitives `SCM_RIGHTS` existent, mais aucun endpoint worker intégré à la
composition Scheduler ne prouve encore la réception interprocessus de bout en
bout. L'étape suivante doit raccorder un vrai processus consommateur déjà
justifié par la composition, sans transformer `LocalProcessComponent` en
lanceur générique et sans créer de worker manager, bus ou Scheduler parallèle.

Le retrait global des API mmap attend toujours un inventaire exhaustif des
consommateurs hors du chemin Scheduler ainsi que des tests de compatibilité
ControlFS installés.


## Inventaire des producteurs et consommateurs mmap — 18 décembre 2026

L'inspection des modules runtime confirme les surfaces techniques suivantes :

- `MmapFixedSlotRoute.write_message()/write_frame()` encode un `RouteMessage` et écrit les octets dans `ring.bin` ; `drain()` lit les slots et les décode. Le module se décrit explicitement comme un anneau mmap fichier mono-processus.
- `route_write_notify_drain.write_route_message_and_notify()` appelle `write_message()`, puis notifie via `RouteNotifier` (eventfd ou fallback). `drain_notified_route_messages()` effectue le parcours inverse.
- `InProcessFrameRouteRuntime` et `InProcessRouteRuntime` sont des registres mémoire locaux séparés ; ils stockent des `RouteMessage`, pas les inbox EventBus.
- `FakeLocalRouteTransport` et le journal JSONL sont des outils de simulation/observation, pas des transports de production.
- Dans l'implémentation auditée le 18 décembre, `RouteGenerationTable` était le seul raccord de production qui créait l'anneau et persistait ses chemins. Depuis la tranche du 19 décembre, le matérialisateur ne crée plus de ring et les nouvelles réponses Scheduler renvoient des chemins mmap nuls. Les champs historiques restent lisibles pour les générations déjà commitées.
- `route_memfd_binding` valide un lease et un pair Unix, puis transmet des blocs memfd ; il ne lit ni n'écrit de `RouteMessage` dans le ring.

Cet inventaire distingue donc les API de ring et leurs tests de leur raccordement au chemin cellulaire Scheduler. Il ne prouve pas qu'aucune intégration externe ou outil historique n'utilise ces API ; une suppression globale reste conditionnée à la vérification des scripts et usages installés.

**Résultat de la première tranche — 19 décembre 2026 :** les nouvelles générations
sont désormais métadonnées uniquement ; les anciens champs mmap sont optionnels
en lecture et leur présence n'est plus une condition du replay Scheduler.
La réponse ne fournit plus de chemin mmap pour une nouvelle génération.
Les API mmap historiques restent présentes jusqu'à l'inventaire exhaustif de
leurs consommateurs.


## État de la tranche de découplage — 19 décembre 2026

Le changement de code retire la matérialisation mmap obligatoire du commit
d'une génération, conserve la lecture des anciennes tables et fait migrer les
manifestes `mmap.fixed_slot` équivalents vers `eventbus.memfd`. Les tests
associés couvrent la création de générations sans fichier ring, le rejeu sans
artefact mmap, la lecture rétrocompatible des deux champs historiques, la
récupération d'un statut candidat interrompu, la conservation de références
consommateurs non vérifiées et le nettoyage d'un ancien répertoire runtime.

La génération et le lease restent un plan de contrôle. EventBus est le
transport cellulaire local ; les références `DataHandle` et les blocs memfd
portent les données. Le transport interprocessus réel n'est pas encore livré :
il faut encore identifier et intégrer un endpoint/worker approprié à la
composition existante, valider son identité Unix avant réception SCM_RIGHTS,
puis acquérir/libérer le lease de génération depuis ce pair. L'étape 05 reste
donc ouverte.
