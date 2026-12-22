# Transactions Scheduler B via le composant PostgreSQL cellulaire — 0287 r16-r68

## Portée

Cette tranche termine le déplacement des opérations d'autorité du cycle Love qui
restaient synchrones dans le runtime ou directement injectées au runner. Elle
réutilise le composant PostgreSQL, son binding, sa connexion, son worker SQL et
les transactions déjà construites par open_love_postgresql_authority().

Les opérations exposées par l'allowlist de LovePostgreSqlAuthorityComponent
sont désormais :

- scheduler.command.claim_or_resume ;
- scheduler.command.get ;
- scheduler.continuation.snapshot.load ;
- scheduler.continuation.promotion.commit ;
- scheduler.task.launch.commit ;
- scheduler.handler_execution.commit ;
- scheduler.handler_execution.recovery.scan ;
- scheduler.handler_execution.recovery.commit.

Il ne s'agit pas de nouvelles autorités : ce sont les accès cellulaires
aux stores et transactions existants, conservés dans le même binding.

## Frontière et contrats

PostgreSqlCellClient adresse le composant existant via Scheduler.request_cell(),
donc via le transport CELL_MESSAGE du Scheduler canonique. Les demandes sont
compactes et versionnées. Les opérations SQL synchrones continuent d'être
exécutées par le worker déjà possédé par le composant, protégé par
asyncio.shield ; l'annulation attend la fin effective du worker avant le
nettoyage des handles.

Les modèles Scheduler ne sont pas sérialisés par introspection générique.
Chaque contrat traversant cette frontière a son encodeur et son décodeur
explicites dans le client : tâche, tentative, transition, graphe, snapshot,
promotion, décision d'admission, réservation, mutation de budget, résultat,
échec et reçus transactionnels. Les schémas des requêtes sont versionnés
(...v1). La requête ne transporte ni objet handler, ni plan d'admission
complet, ni lease, ni notice EventBus, ni corps de résultat métier arbitraire.

Le claim reprend d'abord une commande claimed ou running appartenant au même
scheduler_ref. À défaut, il réutilise le claim SQL atomique existant. Le runtime
ne reçoit qu'une référence de commande ; le store DB-API reste propriété du
composant.

La commande sélectionnée est relue par `scheduler.command.get` via ce même
composant. Le port consommé par le binding READY est un lecteur typé distinct
du store d'intake : l'implémentation DB-API reste confinée au composant et le
client expose une méthode asynchrone qui revalide le digest complet de la
commande après son transport. Cette lecture n'accorde aucun droit de mutation
et ne contourne pas CELL_MESSAGE. Les lectures publiques autonomes du
store de commandes (commande, état, inventaire pending) clôturent aussi leur
transaction en mode `auto_commit`. Les chemins composés d'écriture/claim
utilisent les helpers internes sans commit intermédiaire et clôturent une
seule fois après l'ensemble de la transaction, afin de ne pas fragmenter le
claim atomique.

Les lectures DB-API du store de continuation ferment explicitement leur
transaction : load_snapshot committe sa lecture ou rollbacke en erreur ;
commit_promotion utilise au contraire _load_snapshot dans sa transaction de
mise à jour conditionnelle, puis committe le rejeu accepté ou le commit réel.
Les chemins de rejeu des transactions de lancement et de clôture ferment
également leur transaction de lecture par commit ; toute collision ou preuve
invalide provoque un rollback avant retour d'erreur. Cela évite de laisser la
connexion partagée en transaction ouverte entre deux opérations cellulaires.

Le port de continuation du cycle n'expose que les deux opérations réellement
consommées : load_snapshot et commit_promotion. put_initial_graph reste une
opération du store PostgreSQL d'initialisation et n'est pas artificiellement
imposée au client cellulaire du runtime.

La fondation construit le store de continuation sur le port PostgreSQL partagé
et l'attache au binding du composant. La fabrique de binding installée conserve
le store SQL brut dans ce binding et retourne la même instance
PostgreSqlCellClient pour le claim et la continuation. Le port annoncé par la
fabrique doit être cette instance exacte ; une substitution est rejetée. La
révision durable et les comparaisons de digest/version restent contrôlées par
le store détenu par le composant.

La persistance append-only des observations temporelles reste, elle, sur
l'adaptateur DB-API existant construit via le même
LovePostgreSqlSharedAdapterPort. Elle écrit dans la même connexion possédée par
la fondation, après bufferisation des notices ; ce n'est pas une autorité de
tâches, de commandes, de réservations ou d'admission et ce store n'est jamais
transmis au handler. La tranche r16-r68 ne déplace pas cette télémétrie vers
CELL_MESSAGE. Ce périmètre résiduel est explicite et ne doit pas être confondu
avec les transactions de cycle de vie Scheduler déplacées ici.

Le lancement cellulaire transmet les preuves minimales consommées par
DbApiSchedulerTaskLaunchTransaction : digest du plan, décision, état de tâche
source, tentative de départ, mutation de budget, réservation, référence du
handler résolu et horodatage. L'allowlist appelle
commit_launch_cell_request(), qui réutilise la transaction atomique existante.
Le reçu conserve le contrôle optimiste des versions et le rollback intégral.
Le rejeu du lancement reste un rejeu exact du reçu calculé à partir de la même
requête ; il ne constitue pas un mécanisme de récupération d'une tâche déjà
passée à RUNNING.

La clôture transmet les références du lancement/réservation et le bundle
terminal typé : tâche et tentative avant/après, transition, résultat ou échec,
ou type d'interruption, statut et preuve de fermeture. La transaction existante
persiste l'issue et libère la réservation dans le même commit. Avant toute
nouvelle écriture, elle cherche un commit antérieur par attempt_ref, compare
les références et le digest sémantique de l'issue, l'état/version terminale et
la preuve de fermeture, puis retourne le reçu initial avec son released_at.
Une collision sémantique est rejetée. Un rejeu accepté ne réinsère pas le
résultat et ne libère pas une seconde fois les ressources.

## Chaîne asynchrone

- Le runtime attend le claim cellulaire.
- Le cycle canonique attend la lecture et la promotion asynchrones du snapshot.
- SchedulerTaskLaunchPreparationService.apply_async() réutilise exactement
  la préparation/admission existante puis attend le commit cellulaire.
- Le runner attend le commit terminal asynchrone.
- Les ports acceptent encore les implémentations synchrones historiques là où
  elles restent utiles aux tests et aux chemins déjà établis.

La fabrique des quatre fournisseurs métier reçoit les références explicites du
Scheduler, les ports Qdrant/OpenVINO dont elle a besoin et le même client
PostgreSqlCellClient pour ses besoins SQL. Elle ne reçoit pas foundation,
postgresql_boundary, postgresql_execution_core ou postgresql_adapter_port. La
fabrique du runner reçoit ensuite les ports cellulaires et les dépendances
métier nécessaires ; elle ne reçoit pas foundation, authority_store ou
postgresql_adapter_port. Ces deux frontières évitent de contourner le
composant pour atteindre l'autorité SQL. Le paramètre historique
AUTODOC_GITHUB_RESEARCH_POSTGRESQL_CONTINUATION_STORE_FACTORY a été retiré :
la fondation construit le store dans le binding, il n'y a pas de seconde fabrique
ni de seconde instance de store.


## Identité du provider et frontière d'exécution de la tentative — r16-r31-r2

Le lancement conserve maintenant dans l'objet immuable
`SchedulerTaskAttempt` les deux attributs du binding de handler effectivement
résolu :

- `provider_ref` identifie le provider concret (référence typée `provider:`) ;
- `execution_boundary` distingue `in_process`, `local_process` et
  `remote_service`.

La source est le même `SchedulerHandlerBinding` résolu par
`SchedulerTaskLaunchPreparationService`, pas le nom du laboratoire ni une
recherche effectuée après le lancement. Les deux valeurs font partie du
digest qui détermine `attempt_ref` : deux providers sélectionnés pour le même
handler ne produisent pas la même identité de tentative.

La chaîne de commit existante est réutilisée sans créer d'opération ni
d'autorité supplémentaire :

1. `HandlerExecutionPolicy` déclare le provider et la frontière. Les frontières
   autres que `in_process` exigent une référence `provider:` non vide ;
2. le service de préparation copie ces valeurs depuis le binding résolu vers
   `SchedulerTaskAttempt.start_attempt()` ;
3. `PostgreSqlCellClient` encode explicitement l'identité dans la demande
   `scheduler.task.launch.commit` ;
4. `LovePostgreSqlAuthorityComponent` transmet les attributs typés à la
   transaction détenue par son binding ;
5. `DbApiSchedulerTaskLaunchTransaction` compare le provider/la frontière de
   la requête aux attributs de la tentative, puis les écrit dans
   `scheduler_task_attempts` au sein du commit qui persiste également
   l'admission, la consommation de budget, la réservation, la tâche et la
   transition.

La migration du schéma est additive. Une ancienne table reçoit
`provider_ref=''` et `execution_boundary='unknown'` sans réécriture de
l'historique. `unknown` exprime une absence de preuve historique ; il n'est pas
une frontière d'exécution sélectionnable et n'autorise aucune récupération.

### Providers Love concrets

L'identité du laboratoire (`laboratory:love-studies`) est désormais distincte
de l'identité du provider. Le provider collaboratif effectivement réutilisé
par les handlers des deux visites porte
`provider:love-native-collaborative-v1` et déclare `in_process`. Son reçu
d'exécution expose ces attributs. Les dispatchs de première et seconde visite
refusent un reçu dont l'identité ou la frontière ne correspond pas au binding
attendu ; la seconde visite revérifie aussi le reçu durable de la première.

Le provider autonome historique du premier spécialiste conserve sa propre
identité `provider:love-native-first-specialist-v1`. Il ne faut pas confondre
son identité avec celle du provider collaboratif utilisé par le pipeline
groupé.

### Limite de la preuve

Cette évolution prouve **quel provider et quelle frontière ont été sélectionnés
et enregistrés au lancement**. Elle ne prouve ni que le provider a effectivement
atteint son point d'exécution, ni que ses ressources externes ont été fermées
après une panne. Le reçu métier Love permet de vérifier l'identité à la
frontière de dispatch, mais ne constitue pas un reçu universel de fermeture
OS ou de réconciliation d'un service distant.

La récupération des tentatives orphelines reste donc interdite sur la seule
base d'un timeout ou d'une échéance de réservation. Elle exige une preuve de
fermeture/récolte par le propriétaire pour `local_process`, ou une preuve de
réconciliation/idempotence côté service pour `remote_service`. Pour
`in_process`, elle doit encore établir que l'instance d'exécution précédente
n'est plus vivante. La transaction de récupération restera une décision du
Scheduler, commise avec CAS sur tâche, tentative, réservation et budget dans
le composant PostgreSQL existant.

## Invariants conservés

Un seul Scheduler B, son Dispatcher et son EventBus. Aucun second bus, queue,
orchestrateur, client SQL, transaction manager, thread ou processus. Aucune
nouvelle connexion PostgreSQL. PostgreSQL reste l'autorité durable ; Scheduler
reste l'autorité d'admission, de réservation, de lancement, de continuation et
de cycle de vie. Qdrant reste une projection/rappel reconstructible.

## Limite de reprise à ne pas masquer

Le claim peut retrouver une commande active et la clôture peut rejouer un commit
dont la réponse a été perdue. Cela ne suffit pas à reprendre une tentative dont
le lancement a été commis mais dont le processus s'est arrêté avant le démarrage
ou la fin du handler.

Le cycle actuel ne sélectionne que les tâches READY. Une tâche durablement
RUNNING après cet arrêt reste donc non reprise par cette tranche. Aucun
handler ne doit être relancé aveuglément : la prochaine unité doit définir une
politique Scheduler de récupération/expiration des tentatives orphelines,
atomique avec l'état de réservation et le budget, puis tester le redémarrage
réel. La tranche r16-r68 ne revendique donc pas la reprise complète après crash.


## Audit des préconditions de reprise après crash — 17 décembre 2026

La reprise des tentatives RUNNING reste une lacune fonctionnelle, mais
l'inspection du code précise désormais pourquoi elle ne peut pas être réduite
à une expiration SQL :

- `scheduler_task_attempts.deadline_at` borne l'exécution métier ; elle ne
  prouve pas que le handler ou son éventuel processus externe a cessé ;
- `scheduler_resource_reservations.expires_at` borne une réservation
  comptable ; elle ne prouve pas que la ressource OS est effectivement libérée ;
- `HandlerExecutionPolicy.idempotency` décrit le comportement de rejeu du
  handler, sans identifier à elle seule la frontière d'exécution réellement
  choisie ni prouver l'arrêt d'un provider ;
- `LocalProcessComponent` ne constitue pas encore le provider générique des
  tentatives de recherche : la composition B l'enregistre actuellement comme
  enfant de GitExchange. Ses handles de processus sont conservés dans
  `_active_processes` en mémoire ; `finalize()` termine les groupes exacts
  connus de l'instance vivante, mais ne laisse pas de reçu durable exploitable
  après la mort brutale de cette instance. Le composant démarre les processus
  dans une session distincte (`start_new_session=True`) et son contexte
  indique `cgroup_placement_verified=false`.
- `KernelTelemetry` suit les événements fork/exec/exit depuis son propre
  attachement et conserve ses processus en mémoire (`observed_since_attach`) ;
  ce n'est pas une preuve durable de l'extinction des descendants d'une
  tentative antérieure.

**Conséquence de sûreté :** aucune récupération ne peut libérer une
réservation, clôturer une tentative ou autoriser une nouvelle exécution en se
fondant uniquement sur un timeout, une échéance de réservation, un PID
historique ou une annulation de coroutine. Le provider propriétaire doit
pouvoir prouver la fermeture/récolte du processus exact et de ses descendants
selon son mécanisme d'isolation. Pour une frontière distante, il faut une
réconciliation/idempotence côté service. Le contrat d'idempotence du handler
reste nécessaire, mais ne remplace pas ces preuves.

Le raccordement générique de récupération est maintenant présent sur le
composant PostgreSQL existant. Le scan borné est filtré par `command_ref`
lors de la première hydratation du snapshot et son inventaire est conservé
pendant le cycle actif. Le runner réinterroge le closer sans SELECT répété.
Seul un retour `CLOSED` corrélé à la tentative, au provider et à une frontière
connue, portant une preuve durable, déclenche le commit atomique dans la
transaction SQL existante. Il persiste la tâche et la tentative à l'état
`interrupted`, la transition et le reçu de preuve, puis libère la réservation.
Aucun résultat métier n'est fabriqué et aucun identifiant d'exécution n'est
inventé. `ACTIVE`, `UNKNOWN`, timeout et échéance conservent l'état RUNNING
et les réservations.

Ce raccordement n'émet pas la preuve provider. L'association durable du
lancement à la session précise LocalProcess/OpenRC, la preuve PID/cgroup
corrélée à la tentative et le protocole de réconciliation `remote_service`
restent à intégrer. Tant qu'un closer concret n'expose pas `reconcile`, le
binding retourne `UNKNOWN`. La reprise réelle après redémarrage n'est donc
pas encore complète ; aucun arrêt de processus, timeout ou statut générique
ne peut être assimilé à une preuve d'orphelinat.

Cette unité ne doit créer ni second Scheduler, ni ProcessManager, ni watcher,
ni registre de processus parallèle. Elle doit d'abord réutiliser le propriétaire
et le cycle de vie des composants existants, puis ajouter uniquement la preuve
durable manquante si l'audit démontre qu'aucun mécanisme actuel ne la fournit.

## Validation

Après synchronisation de la branche, la validation locale transmise
confirme le passage de Ruff sur les fichiers concernés et **90 tests réussis**
sur les 14 modules de cette tranche. Ces résultats couvrent les contrats, le
dispatch cellulaire, les transactions DB-API, l'attente des ports asynchrones,
les rejeux et les règles d'architecture.

Cette validation ne comprend pas Pyright. Le 17 décembre 2026, le test live
opt-in `tests/context/test_love_postgresql_live_scheduler_execution_0287.py`
a été exécuté sur `bareaux` avec
`AUTODOC_RUN_POSTGRESQL_INTEGRATION=1` et réussit (`1 passed`). Ruff et
`git diff --check` passent également.

Avant d'ouvrir le binding, le test appelle `install_love_postgresql_schema(settings)` : cette étape exécute la migration additive du schéma de lancement sur les bases déjà installées. L'ouverture normale du binding ne réalise pas de DDL.

Le test prépare ensuite un command claim et une ressource de test, réalise le lancement
via `SchedulerTaskLaunchPreparationService.apply_async()` et
`PostgreSqlCellClient`, exécute un handler factice, puis réalise la clôture
et son rejeu via le même client. Il relit les états SQL de la tâche, de la
tentative, du reçu, du budget et de la réservation. Cette preuve couvre le
parcours normal de lancement/clôture sur le PostgreSQL installé ; elle ne
couvre pas le redémarrage du processus après un commit de lancement ni la
récupération d'une tentative orpheline RUNNING. Cette limite reste ouverte et
aucun redémarrage aveugle n'est autorisé.


## Transactions de lecture sur la connexion PostgreSQL partagée — 17 décembre 2026

L'inventaire de l'instance installée a révélé une session
`autodoc-love-runtime` en état `idle in transaction`. L'audit des chemins
cellulaires a identifié deux causes possibles et corrigées dans les stores
réutilisant la même connexion :

- `DbApiContextRevisionAuthorityStore` exécutait ses lectures publiques
  (`get_object`, `get_artifact`, `get_relation`, `get_revision`,
  `list_context_revisions`, `get_projection` et
  `read_revision_bundle`) sans terminer la transaction PostgreSQL. Le rejeu
  identique de `_immutable_insert` faisait de même après son SELECT.
- `PostgreSQLTaskContextMutationStore.apply()` restituait directement un reçu
  de rejeu après `_load_receipt()`, ou levait sur collision/validation, sans
  commit/rollback de cette lecture.

Les lectures publiques du store de révisions terminent maintenant leur
transaction lorsque `auto_commit=True`. Le bundle est lu dans une seule
transaction de lecture, sans commit intermédiaire. Les rejeux immuables
commitent leur lecture ; les collisions rollbackent. Le store de mutation
committe les rejeux et rollbacke les collisions/erreurs avant de rendre la
connexion au composant.

Aucun timeout de session PostgreSQL n'est ajouté pour masquer un défaut
applicatif. Aucun changement de schéma, nouvelle connexion, nouveau worker ou
nouveau store n'est requis. La vérification opérationnelle consiste à relancer
l'inventaire `pg_stat_activity` après synchronisation et à confirmer que le
composant ne laisse plus de session `idle in transaction` entre les messages.


## Addendum — enregistrement initial du graphe par CELL_MESSAGE — 21 décembre 2026

Le contrat R16-R68 ci-dessus reste exact pour la continuation des graphes déjà
enregistrés : le client cellulaire expose `load_snapshot` et
`commit_promotion`, tandis que `put_initial_graph` appartient au store DB-API
privé du composant. Le runtime ne doit pas recevoir ce store ni une connexion
SQL pour créer un graphe initial.

Une opération ciblée est maintenant ajoutée pour couvrir cette seule frontière
d'initialisation, sans ouvrir de mutation SQL générale :

- `PostgreSqlCellClient.put_initial_graph()` encode le
  `SchedulerTaskGraph` et envoie l'opération allowlistée
  `scheduler.continuation.graph.initial.put` avec le schéma
  `missipy.scheduler.continuation_graph_initial_put.v1` ;
- `LovePostgreSqlAuthorityComponent` décode le graphe, appelle
  `put_initial_graph()` sur le store de continuation déjà attaché à son
  binding, puis encode le `SchedulerDurableGraphSnapshot` retourné ;
- le store DB-API continue de posséder la connexion et la transaction, réalise
  son écriture idempotente et effectue son propre readback ;
- le client décode le snapshot ; le projecteur spécialiste vérifie commande,
  Scheduler, digest du graphe et révision initiale.

L'opération est appelée à travers le même composant PostgreSQL, le même
binding, la même connexion et le même `PostgreSqlCellClient` que le claim et
la continuation. Elle ne crée ni second store, ni worker, ni queue, ni
connexion. Elle n'ajoute pas `put_initial_graph` au port de continuation
générique utilisé à chaque tick : elle expose explicitement une opération
d'initialisation du graphe, séparée du chargement et de la promotion.

Les tests ajoutés couvrent l'encodage/requête client et le dispatch par le
composant vers son store déjà possédé. Ils ne prouvent pas encore le raccord
depuis `run_tick()`, la composition SDF réelle ni le cycle OpenRC. La règle
0300 fixe le point d'appel pré-admission et interdit tout accès direct au
store DB-API depuis le runtime.
