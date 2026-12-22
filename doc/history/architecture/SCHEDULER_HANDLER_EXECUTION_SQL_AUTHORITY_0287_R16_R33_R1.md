# Autorité SQL de fin d’exécution — 0287 r16-r33-r1

L’issue typée du handler est persistée avec la tentative terminale, la tâche,
la transition et le résultat/échec/interruption dans une transaction unique.
La réservation est libérée dans cette transaction **uniquement lorsque le reçu
de fermeture confirme `closed=true`**. PostgreSQL reste l’autorité durable.
Le Scheduler décide seulement après commit de la suite du graphe.

En cas d’échec de fermeture ou d’incertitude (`close_succeeded=false`),
l’issue métier peut être enregistrée, mais la réservation reste active, le
compteur `reserved` de l’inventaire n’est pas décrémenté et le reçu porte
`released_at=''`. Le rejeu restitue ce même reçu sans libération implicite.
Cette conservation bloque une réadmission concurrente sur des ressources dont
la libération physique n’est pas prouvée. Une libération ultérieure exige une
preuve de fermeture/réconciliation fournie par le propriétaire de la frontière,
puis une décision atomique du Scheduler ; une expiration ou un timeout ne suffit
pas.

Aucun JSON ou JSONL interne. Aucun Dispatcher, EventBus, laboratoire ou handler
supplémentaire. VisPy reste observation-only et projettera ultérieurement les
apparitions/disparitions persistantes.


## Réduction SQL — libération groupée des ressources

La clôture charge la réservation, toutes ses exigences et les lignes
correspondantes de l'inventaire par un SELECT avec jointures externes. Le coût
de lecture de la phase de libération est constant (un SELECT), y compris pour
une réservation sans exigence ou avec plusieurs ressources. Une exigence sans
ligne d'inventaire reste une incohérence bloquante. Les mises à jour
conditionnelles de chaque ressource et le changement d'état de la réservation
restent distincts et atomiques dans la transaction de clôture.


## Reprise après interruption — inventaire cohérent des tentatives actives

L'inventaire SQL des tentatives RUNNING est une photographie en lecture seule,
bornée et groupée : une seule requête joint le reçu de lancement, la tentative,
la tâche, la réservation et la commande. Il ne modifie aucun état et ne libère
aucune ressource.

Un candidat n'est exploitable pour la reprise que si les cinq identités
concordent : la tentative et la tâche sont toutes deux RUNNING, la réservation
est toujours active, la commande est RUNNING et son claim appartient au
Scheduler propriétaire. Toute divergence ferme l'inventaire au lieu de
masquer la ligne ou de proposer une relance. Les anciennes frontières
d'exécution `unknown` restent visibles pour permettre une réconciliation
explicite du provider ; elles ne constituent jamais une preuve de fermeture.

Le scan de plusieurs tentatives conserve un coût d'une lecture SQL, indépendant
du nombre de candidates dans la limite configurée. Cette étape ne décide ni
d'une reprise, ni d'une clôture, ni d'une libération : ces décisions nécessitent
encore le retour du provider propriétaire et l'autorité atomique du Scheduler.


## Contrat de retour du provider propriétaire

Le binding canonique expose une interrogation facultative du propriétaire via
le closer déjà injecté. Le retour est typé et corrélé à la référence de
tentative, au provider et à la frontière d'exécution. Les états possibles sont
`active`, `closed` et `unknown`. L'absence de capacité de réconciliation,
notamment pour les anciennes frontières `unknown`, produit `unknown` ; elle
n'est jamais interprétée comme une fermeture.

Un retour `closed` exige une référence et un digest de preuve durable du
provider. Les états `active` et `unknown` ne peuvent porter de preuve de
fermeture. Cette interrogation est strictement en lecture seule : elle ne
termine pas la tâche, ne modifie pas la tentative et ne libère aucune ressource.
Le raccordement générique est maintenant livré : une fermeture prouvée est
représentée par une tentative terminale et une tâche non terminale
`interrupted`, puis persistée avec la preuve et la libération dans la
transaction SQL atomique existante. Cela ne fabrique pas la preuve du
propriétaire. Tant que le closer concret n'expose pas `reconcile`, le binding
retourne `unknown` et garde la réservation active. Les preuves durables
spécifiques à OpenRC/LocalProcess et au provider distant restent à intégrer.


## Reprise après interruption — commit de réconciliation provider

Le cycle canonique lance maintenant le scan SQL borné et filtré sur la
commande active avant toute nouvelle planification. Pour chaque candidate
cohérente du snapshot, le runner interroge le propriétaire par le closer déjà
injecté. Les réponses `active` et `unknown`, l'absence de réponse exploitable
et une échéance dépassée ne modifient ni la tâche, ni la tentative, ni la
réservation. Une frontière historique `unknown` ne peut pas produire une
fermeture typée, même accompagnée d'une référence de preuve.

Seul un retour `closed` corrélé à la tentative, au provider et à une frontière
connue, portant une référence et un digest de preuve durable, autorise la
transaction SQL atomique. Celle-ci clôt la tentative à l'état
`interrupted`, fait passer la tâche à l'état `interrupted`, persiste la
transition et la preuve, puis libère la réservation dans la même transaction.
Aucun `SchedulerTaskResult` ni `SchedulerTaskFailure` n'est fabriqué.
L'identifiant d'exécution antérieur n'étant pas connu après redémarrage,
`close_execution_ref` reste vide ; il n'est pas remplacé par une référence
synthétique.

L'état de tâche `interrupted` n'est pas un état métier terminal et ne fait pas
partie des états source promouvables en `ready`. Il reste bloqué dans le graphe
jusqu'à une décision explicite ultérieure du Scheduler ; aucune relance
automatique n'est déduite de la preuve de fermeture physique. Le commit est
rejouable à l'identique et le snapshot n'est rechargé qu'après au moins une
réconciliation effectivement commitée.


### Conservation de l'inventaire pendant le cycle actif

Le résultat du scan initial est conservé dans le runner actif pour la commande
courante. Les providers encore `active` ou `unknown` peuvent être interrogés
aux ticks suivants sans refaire la lecture SQL. Une invalidation du snapshot
du cycle (arrêt, erreur ou changement de commande) invalide aussi cet
inventaire ; le prochain cycle réhydrate alors les candidates depuis
PostgreSQL. Le scan SQL ne devient donc pas une lecture périodique
supplémentaire par tick.


### Transport cellulaire du scan et du commit de reprise

Le runner de production utilise `PostgreSqlCellClient`, pas l'objet DB-API.
Le scan filtré par `command_ref` et le commit
`scheduler.handler_execution.recovery.commit` empruntent donc le
`CELL_MESSAGE` existant du composant PostgreSQL. Le composant décode les
contrats typés puis délègue à la même transaction SQL de fin d'exécution ;
le reçu repasse par la réponse cellulaire. Aucune connexion, session, file,
worker, EventBus ou autorité supplémentaire n'est introduit.


## Preuve d'incarnation du Scheduler pour les handlers in_process — 20 décembre 2026

Le runtime capture une seule fois l'identité Linux du processus Scheduler :
boot ID du noyau, PID et champ `starttime` de `/proc/<pid>/stat`. Cette
identité est transmise par `SchedulerTaskLaunchPreparationService` uniquement
lorsque le binding résolu porte la frontière `in_process`. Une frontière
`local_process` ou `remote_service` ne reçoit jamais cette identité comme
preuve de son exécution externe ; elle conserve son closer propriétaire.

La transaction `scheduler.task.launch.commit` persiste les trois valeurs dans
`scheduler_task_launch_transactions`, dans le même commit que la tentative,
le passage de tâche à RUNNING, le budget et la réservation. Le digest
immuable du reçu inclut les valeurs. La migration additive est réalisée par
l'initialisation explicite du schéma ; l'ouverture runtime du binding ne réalise
aucun DDL. Les lignes historiques reçoivent des champs vides/zéro et restent
sans preuve exploitable.

Le scan de récupération réutilise sa jointure existante et retourne ces trois
champs sans SELECT supplémentaire. Pour une tentative `in_process`, le
binding compare l'incarnation enregistrée aux informations du noyau au
redémarrage :
- la même incarnation encore vivante donne `active` ;
- une lecture impossible ou ambiguë donne `unknown` ;
- le changement de boot ID, la réutilisation du PID avec un autre
  `starttime`, un état zombie/sorti, ou une absence procfs confirmée par
  `ESRCH` donne une preuve `closed` corrélée à la tentative.

L'observation est faite par la primitive partagée
`runtime.linux_process_identity`, également utilisée par ControlProxy. Une
permission insuffisante ou une entrée procfs masquée ne prouve jamais la mort
du processus. Un ancien reçu sans identité reste `unknown`, sans libération
de réservation. Seul le commit transactionnel de reprise déjà existant peut
ensuite persister l'interruption et libérer les ressources.

Ce raccord ferme la preuve d'incarnation des tentatives `in_process` produites
avec le nouveau reçu. Il ne prouve pas l'arrêt des descendants possédés par
LocalProcess ni celui d'un service distant ; ces deux frontières nécessitent
toujours leurs propres preuves propriétaires avant activation/récupération.


### Compatibilité des reçus historiques

Le digest d'un reçu sans identité de processus conserve exactement la séquence
de champs de la version antérieure à cette évolution. Les valeurs vides/zéro
ajoutées par la migration ne sont donc pas injectées dans le digest et le
`transaction_ref` historique reste identique : le rejeu exact après migration
continue de retrouver le même reçu. Pour les nouveaux reçus portant une
identité complète, les trois champs boot ID/PID/`starttime` sont ajoutés au
digest immuable. Une identité partielle est refusée.
