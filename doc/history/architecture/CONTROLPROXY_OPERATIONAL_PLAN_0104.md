# ControlProxy operational plan — 0104

0104 remplace la direction risquée du coordinateur scheduler-like par un raccord mince :

```text
Dispatcher
-> ControlProxySchedulerRouteRequestHandler
-> build_controlproxy_route_runtime_request_handler(manager)
-> RouteRuntimeManager.handle_prepare_decision()
```

## Décision de plan

Le futur bloc principal reste `RouteRuntimeManager`, pas `ControlProxyRouteCoordinator`.

Le handler n'est pas le lieu de la logique route. Le handler doit seulement :

1. recevoir le payload porté par le Scheduler/Dispatcher ;
2. vérifier que l'enveloppe de filtrage dispatch est présente ;
3. extraire une `RoutePrepareDecision` ;
4. déléguer au `RouteRuntimeManager`.

## Compatibilité

Compatibility wrappers remain temporary adapters.

Les helpers issus des phases précédentes peuvent rester provisoirement :

```text
prepare_route_for_scheduler()
handle_scheduler_route_request()
ControlProxySchedulerRouteRequestHandler
```

Mais leur direction doit converger vers le binding 0104 puis vers le manager runtime.

## Invariants opérationnels

- Handler remains an adapter thin enough to call RouteRuntimeManager.
- RouteRuntimeManager owns route runtime work.
- Dispatcher remains EventType -> Handler only.
- No Scheduler.run() modification.
- No PriorityQueue, Dispatcher or PolicyEngine modification.
- ControlProxy does not manage global priorities.
- ControlProxy does not decide policy or zone authority.
- No EventBus creation and no bus duplication.
- Route mmap/eventfd is a data plane, not EventBus.
- Specialist branch owns business logic.

## Durcissement des rotations et replays

Avant la phase 0105, le chemin génération-aware doit garantir les propriétés suivantes sous le verrou ControlFS partagé :

- l'adaptateur Scheduler ne rappelle l'activation que pour une génération `candidate` ; la primitive de cycle de vie conserve son contrat strict et rejette toute activation hors de cet état ;
- la répétition du switch exact déjà appliqué (gN→gN+1) retourne l'état commité sans réappliquer la transition ;
- deux requêtes identiques concurrentes convergent vers une seule génération et une seule lease ; le perdant de l'allocation relit la table et ne réutilise que la génération portant exactement le même `source_request_id` et le même dimensionnement ;
- une requête différente pendant qu'une candidate attend son activation échoue fermée, sans consommer un numéro de génération ni réécrire le manifeste ;
- les rotations successives préservent les consommateurs des générations précédentes jusqu'à leur libération individuelle.

Cette tranche ne rend pas les écritures multi-fichiers ControlFS transactionnelles. Les interruptions entre écritures et les replays après crash restent couverts par des tests de reprise distincts.

## Reprise après interruption ControlFS

Le commit canonique reste
`active/routes/<route_id>/generation_state.json`. Les fichiers
`generations/gN/status.json` sont réparables depuis cette table sous le
verrou de route ; le manager effectue cette réconciliation avant de traiter
une nouvelle demande Scheduler. Les écritures d'état critiques utilisent
`fsync(fichier temporaire) → replace → fsync(répertoire parent)`, et le ring
mmap est synchronisé avant la publication de la génération.

Pour une allocation non commitée, la table vide est persistée avant la
matérialisation de la première génération. Une reprise ne supprime que les
artefacts du prochain numéro non présent dans la table, après validation des
chemins et du contenu attendu. Si la table canonique manque alors que des
artefacts existent, ou si un lease, un statut de nettoyage, un lien symbolique
ou un fichier inattendu est présent, le chemin échoue fermé. Aucune reprise ne
réinitialise une génération déjà référencée par la table.

Ce mécanisme couvre la projection de statut et le rollback d'une candidate
non commitée. Il ne garantit pas une transaction atomique commune entre la
table, les leases et les processus consommateurs. Le ring restant sous
`/dev/shm`, un redémarrage hôte peut le faire disparaître alors que la table
ControlFS persiste ; le handler refuse alors le rejeu de cette génération au
lieu d'annoncer un ring disponible. La stratégie de remplacement après
redémarrage, la liveness des références après crash et les tests exhaustifs à
chaque frontière restent ouverts.

## Prochaine phase

0105 doit clarifier priorités/admission : priorité numérique portée par l'événement, admission minimale par PolicyEngine, ordre déterministe par PriorityQueue. ControlProxy ne doit pas recalculer les priorités globales.
