# Règle 0287 r16 r43 — raccordement ControlProxy/Scheduler explicite

Une commande `SCHEDULER_ROUTE_REQUEST` déjà autorisée peut être raccordée au
ControlProxy uniquement par un adaptateur typé qui reçoit la commande du
Scheduler canonique unique. Cet adaptateur ne décide ni l'admission, ni la
sécurité, ni la priorité.

La racine ControlFS doit être explicite et absolue. Le plan de données de route
doit utiliser l'adaptateur `/dev/shm` existant sans fallback implicite. Un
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
remplacement atomique puis synchronisent le répertoire parent. Le ring mmap
est flushé et synchronisé avant la publication de sa génération dans la table.
La première allocation publie d'abord une table vide durable afin de
distinguer une tentative interrompue d'un état canonique perdu.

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


Le runtime mmap est placé sous `/dev/shm` (tmpfs), qui est volatil lors d'un
redémarrage de l'hôte. Si ControlFS persiste et que la table contient toujours
une génération dont le ring ou le statut mmap a disparu, le handler doit
échouer fermé avant de répondre `ready`. Il ne recrée pas silencieusement un
ring sous une génération déjà commise et ne purge pas les références de
consommateurs. Le remplacement de génération après redémarrage exige un
protocole explicite qui prouve la fin de vie des anciens détenteurs.
