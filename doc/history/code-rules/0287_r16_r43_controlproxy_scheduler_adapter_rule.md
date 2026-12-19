# Règle 0287 r16 r43 — raccordement ControlProxy/Scheduler explicite

Une commande `SCHEDULER_ROUTE_REQUEST` déjà autorisée peut être raccordée au
ControlProxy uniquement par un adaptateur typé qui reçoit la commande du
Scheduler canonique unique. Cet adaptateur ne décide ni l'admission, ni la
sécurité, ni la priorité.

La racine ControlFS doit être explicite et absolue. La racine runtime historique `/dev/shm` reste fournie par l'adaptateur existant
pour les générations héritées et leur nettoyage ; une nouvelle génération ne
matérialise aucun anneau mmap. Un
manifeste déjà présent n'est réutilisé que si son identité de route, sa portée,
son TTL, son transport et son dimensionnement correspondent à la commande
autorisée. Le champ `created_at` conserve l'horodatage de la première
matérialisation et ne doit pas rendre invalide un replay ultérieur de la même
route. Toute autre collision échoue fermée.

Le JSON du manifeste ControlFS est une projection de frontière temporaire. Il
est interdit de l'utiliser comme stockage interne canonique, graphe durable,
file Scheduler, file JSONL ou journal JSONL. PostgreSQL reste l'autorité durable et les
objets métier internes restent typés.

Il est interdit à cette unité de construire ou démarrer un Scheduler,
Dispatcher, PriorityQueue, EventBus, thread, processus, daemon ou service
OpenRC. OpenRC reste uniquement l'autorité externe du futur processus Scheduler
`externally-managed`.


## Reprise après interruption du cycle de génération

`generation_state.json` est le point de commit du **seul état opérationnel
des générations de route**. Ce fichier ne devient pas une autorité métier,
une mémoire de projet ou un remplacement de PostgreSQL. Il permet de décider
si une génération ControlProxy candidate a été publiée.

Les fichiers `generations/gN/status.json` sont des projections réparables.
Leur contenu est réconcilié depuis la table canonique sous le verrou de route
existant ; ils ne peuvent pas rendre active une génération dont le commit
canonique est resté à l'état `candidate`.

Les écritures critiques synchronisent le fichier temporaire, effectuent le
remplacement atomique puis synchronisent le répertoire parent. Une nouvelle génération ne crée plus de ring mmap. La première allocation
publie d'abord une table vide durable, puis le statut de génération et enfin
la table contenant la candidate, afin de distinguer une tentative interrompue
d'un état canonique perdu.

La reprise ne nettoie que les artefacts connus du numéro
`next_generation`, absent de la table. Les chemins symboliques, leases,
reçus de nettoyage, fichiers ou sous-répertoires inconnus provoquent un refus
sans suppression partielle. Une génération présente dans la table n'est
jamais reconstruite par cette procédure.

Les références de consommateurs ne sont jamais effacées sur la seule base
d'un redémarrage du Scheduler : leur disparition exige une preuve adaptée de
fin de vie du processus détenteur. Les écritures table/lease/nettoyage ne
constituent pas une transaction multi-fichiers ; les replays doivent rester
idempotents et échouer fermés en cas d'incohérence.

Cette reprise reste dans `RouteRuntimeManager`, l'adaptateur Scheduler
existant et le verrou de génération existant. Elle n'ajoute ni Scheduler,
ni EventBus, ni daemon, ni worker de réconciliation concurrent.


Les tables ControlFS peuvent survivre à un redémarrage alors que les anciennes
routes mmap sous `/dev/shm` ont disparu. Depuis le découplage génération/transport,
l'absence de ces fichiers ne bloque plus le rejeu des métadonnées : les champs
historiques `ring_path` et `mmap_status_path` restent facultatifs et lisibles,
mais leur présence n'est jamais exigée. Une nouvelle génération ne crée pas
d'anneau. Les API mmap historiques restent séparées et ne sont pas supprimées
avant l'audit de leurs autres consommateurs.


## Preuve de vie des consommateurs et réconciliation des générations

Une référence de consommateur créée par
`RouteGenerationMemfdConsumer` est associée à une identité de processus Linux
immuable : identifiant du boot, PID et champ 22 (`starttime`) de
`/proc/<pid>/stat`. Le PID seul ne suffit pas, car il peut être réutilisé.

La réconciliation exécutée par le `RouteRuntimeManager` applique les règles
suivantes sous le verrou de génération existant :

- une identité dont le boot ID diffère prouve que le processus appartient à un
  ancien démarrage et que sa référence volatile a disparu ;
- un processus zombie/exité ou un PID réutilisé avec un autre
  `starttime` prouve que l'incarnation enregistrée n'est plus vivante ;
- une entrée procfs absente n'est une preuve que si `os.kill(pid, 0)`
  confirme `ESRCH` ; `EPERM`, `hidepid` et les erreurs ambiguës conservent
  la référence ;
- une identité encore présente est conservée ;
- une erreur ou une preuve procfs indisponible est « non vérifiée » et conserve
  la référence ;
- une référence historique sans identité de processus reste non vérifiée et
  n'est jamais purgée sur la seule base d'un redémarrage Scheduler.

L'absence d'un ancien ring mmap n'affecte plus le rejeu de la génération :
le contrôle porte sur l'identité, le lease, l'état et les références. Une
nouvelle requête Scheduler distincte, déjà autorisée, peut allouer une
successeure même si une référence historique reste non vérifiée ; cette
référence demeure attachée à l'ancienne génération en drainage et interdit son
nettoyage. Seules les références dont la disparition est démontrée par le
noyau peuvent être retirées. Lorsque toutes les références ont été libérées ou
réconciliées, le manager ferme puis nettoie l'ancienne génération. Aucune
référence vivante, inconnue ou non vérifiable n'est effacée.

Cette preuve concerne la durée de vie des consommateurs de routes. Elle ne
remplace pas les reçus durables de fermeture des providers de tâches ni la
récupération transactionnelle des tentatives Scheduler `RUNNING`.

## Propriété du pump historique

Le pump 0084 n'est qu'un observateur du plan RouteProxy. Il ne matérialise
aucun ring, n'écrit aucun statut actif, n'émet aucun lease et ne publie aucun
bus fichier. Les mutations create/update/delete passent exclusivement par le
chemin Scheduler autorisé et l'unique RouteRuntimeManager, sous le verrou de
génération existant. Cette règle interdit de réintroduire un second
matérialisateur ou un transport parallèle.

## Transport cellulaire canonique et séparation des plans

L'EventBus unique créé et possédé par Scheduler B est le transport cellulaire
canonique des composants locaux. Les proxies s'y abonnent avec
`subscribe_component()`, échangent des `CELL_MESSAGE` et utilisent les
requêtes/réponses corrélées. Les données binaires locales sont associées aux
messages par `DataHandle` et remises par les références `MemfdDataBlock`
gérées par l'EventBus. Le bus ne décide jamais de l'admission, de la priorité ou
de l'activation des routes.

L'EventBus actuel est local au processus. Un composant exécuté dans un processus
Linux distinct ne peut pas accéder directement aux objets Python, aux queues
asyncio ou aux inbox du Scheduler. Pour un tel pair, le message de contrôle
reste porté par le chemin cellulaire explicitement raccordé et le transfert des
FD memfd peut utiliser le socket Unix `SOCK_SEQPACKET`/`SCM_RIGHTS`, après
validation du pair, de la lease et de la génération. Les primitives seules ne
valent pas preuve d'un endpoint installé.

Le plan de contrôle des routes conserve le Scheduler B, le handler existant,
l'adaptateur, l'unique `RouteRuntimeManager`, la table canonique des générations,
les leases, le verrou et le cycle activation/drainage/fermeture. Ces éléments ne
sont pas un bus de données. Le ring `mmap` encore matérialisé par le code courant
est un couplage historique à découpler ; il ne doit pas être présenté comme le
transport cellulaire canonique.

Aucun retrait de `ring.bin`, des champs mmap de la table ou des mécanismes de
reprise n'est permis avant d'avoir identifié tous les producteurs et
consommateurs réels et migré leurs usages. La suppression doit préserver les
identités de génération, leases, références vivantes et règles fail-closed des
états ControlFS persistés. Ne pas ajouter de second bus, Scheduler, manager,
daemon ou worker service pour cette migration.


## Inventaire avant découplage du ring

Le module `MmapFixedSlotRoute` expose encore un transport historique `RouteMessage` via `write_message()/write_frame()/drain()`. Le helper `route_write_notify_drain` couple ces opérations à `RouteNotifier`. Ces API ne sont pas l'EventBus et ne doivent pas être présentées comme le transport cellulaire canonique.

Le chemin Scheduler génération-aware ne matérialise plus de ring depuis `RouteGenerationTable`. Les nouvelles entrées sont metadata-only et les anciennes tables restent lisibles même quand leurs fichiers mmap ont disparu. Le binding memfd de génération transporte des blocs de données et ne consomme pas le ring. Les API mmap restent disponibles pour leurs consommateurs historiques identifiés ; leur suppression globale attend l'audit des usages hors Scheduler. Ne pas supprimer les leases, générations, références consommateurs ou verrou.
