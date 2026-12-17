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
