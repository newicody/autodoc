# Noyau et Scheduler

Le package `src/kernel/` contient le Scheduler, Dispatcher, EventBus, PriorityQueue et Registry. Le Scheduler coordonne la boucle, la politique d'admission, la file, le dispatch et le ContextEngine. Les contrats d'événement, Scheduler, politique et télémétrie sont dans `src/contracts/`.

Le Scheduler est l'autorité unique d'admission et d'orchestration. PolicyEngine évalue les autorisations ; Dispatcher distribue ; handlers exécutent des capacités bornées et rendent leurs résultats. Les labs/spécialistes réutilisent cette chaîne.

Pour le parcours GitHub Projects, le cadrage Copilot initial (proposition de représentation scientifique, réponse de cohérence du serveur, reformulation Copilot) est consultatif et limité à un seul échange. Il ne crée pas une admission. Le dispatch d'exécution est déclenché séparément par la transition opérateur vers `En cours`. Une amélioration proposée après consultation des résultats Git constitue un nouveau cycle lié à la recherche d'origine et repasse par l'admission normale.

EventBus transporte les messages cellulaires ciblés ou diffusés et expose les mêmes événements aux observateurs ; il n'admet ni ne priorise les tâches et ne constitue pas un ordonnanceur secondaire. Les composants peuvent échanger directement leurs états et réponses corrélées. Supervision et visualisation ne contrôlent pas le Scheduler.

## Entrées/sorties de données et communication locale

À l'intérieur d'un Scheduler, les échanges de contrôle réutilisent les interfaces typées et les requêtes/réponses corrélées du noyau ; les appels directs restent privilégiés lorsque les éléments partagent le même processus. EventBus demeure observation-only. Les gros volumes utilisent des blocs mémoire partagée `memfd`, mappés avec `mmap`, et référencés par des métadonnées compactes sur le canal de contrôle. Aucun TCP/IP, UDP ou socket réseau n'est introduit dans cette communication interne. Le transfert de descripteur entre processus ne sera ajouté que si la composition réelle l'exige ; il ne constitue pas un protocole interne général.

La création, l'attachement/montage, le détachement/démontage, la fermeture/libération et le contrôle des accès (« vannes ») sont confiés à des modules dédiés. Le Scheduler conserve l'autorité d'orchestration sans gérer lui-même ce cycle de vie. Aucun canal gRPC général n'est retenu dans ce périmètre ; les autres interfaces spécialisées ne sont pas à intégrer pour le moment. Cette orientation est une cible d'architecture et ne prouve pas que le transport est déjà implémenté. Voir [Communication locale et espaces mémoire partagés](LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md).

Les composants qui dépendent d'applications OpenRC, de configurations ou de répertoires vérifient ces dépendances dans leur propre hook `initialize()` avant leur activation. Un échec rend le composant concerné indisponible et interrogeable, sans interrompre le Scheduler ni ses autres composants. Le proxy assure uniquement le cycle de vie et le transport cellulaire ; il ne réalise pas à la place du spécialiste les vérifications propres à ses dépendances.

Le noyau actuel est un micro-kernel coopératif ; ne pas lui attribuer le futur moteur de recherche adaptatif. Évolutions : graphe durable des tâches de recherche, transitions explicites, rapports de résultats/états, mesure de couverture/intérêt, reprise/idempotence, et charge logique calculée à partir des tâches/files/budgets du Scheduler.


## Routes locales : état des briques historiques et raccordement restant

Le dépôt contient une chaîne historique de préparation des routes : `ControlFS` conserve les manifestes désirés, `ControlProxyPump` exécute un tick explicite, `ActiveRouteMaterializer` crée des fichiers mmap et les statuts actifs, `RouteLease` décrit l'ouverture logique, et `RouteGenerationLifecycle` gère les états `candidate → active → draining → closed → cleanup`. `RouteRuntimeManager` expose les opérations de génération. Ces modules ne sont pas un orchestrateur supplémentaire : ils matérialisent un état de route déjà autorisé par le Scheduler.

Cette chaîne reste partielle. `RouteProxyReconciler` produit un plan dry-run et ne surveille pas ControlFS ; le pump courant matérialise les routes manquantes mais reporte `update` et `delete` ; les leases sont des états persistés et ne démontrent pas à eux seuls une révocation effective des accès concurrents. Le transport mmap actuel est un prototype file-backed à slots fixes, single-process. Le chemin historique n'est pas démontré comme intégré à la composition OpenRC installée. Enfin, aucun `memfd_create`, `SCM_RIGHTS` ou socket `AF_UNIX / SOCK_SEQPACKET` n'a été retrouvé dans les chemins examinés.

Le développement futur doit raccorder les responsabilités existantes, sans créer un autre manager, watcher, bus ou ordonnanceur, puis remplacer/compléter le transport de données par les buffers `memfd` et leur transfert de descripteurs. Les modules système dédiés conservent le contrôle du cycle d'attachement/détachement et des « vannes » d'accès ; ce cycle ne doit pas être confondu avec les appels système `mount(2)` / `umount(2)` tant qu'un véritable montage de namespace ou de système de fichiers n'est pas spécifié. Voir [Communication locale et espaces mémoire partagés](LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md).