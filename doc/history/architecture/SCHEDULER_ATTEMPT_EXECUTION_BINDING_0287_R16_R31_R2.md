# Identité du provider sur les tentatives Scheduler — 0287 r16-r31-r2

## Portée

Cette tranche identifie durablement le provider et la frontière d'exécution
choisis par le Scheduler au moment du lancement. Elle prépare une reprise
fondée sur des preuves, mais **n'implémente pas la récupération des tentatives
orphelines**.

## Contrat et source d'autorité

`SchedulerHandlerBinding` est déjà le résultat de la résolution exacte
(command type, capacité, version du contrat). Son
`descriptor.execution_policy` fournit :

- `provider_ref` : identité typée du provider concret ;
- `execution_boundary` : `in_process`, `local_process` ou
  `remote_service`.

La référence du laboratoire et celle du provider ont des significations
différentes. Elles ne sont pas interchangeables. Les providers externes
(local process ou distant) doivent déclarer une référence `provider:`.
Pour un handler dont l'exécution est entièrement interne et qui ne délègue à
aucun provider distinct, `provider_ref` peut rester vide.

## Chemin de persistance

Le Scheduler prépare `SchedulerTaskAttempt` depuis le binding résolu. Les
attributs sont intégrés dans le digest de la tentative et donc dans
`attempt_ref`. Ils suivent ensuite le chemin existant :

```text
SchedulerHandlerBinding
  → HandlerExecutionPolicy
  → SchedulerTaskAttempt
  → PostgreSqlCellClient
  → CELL_MESSAGE
  → LovePostgreSqlAuthorityComponent
  → DbApiSchedulerTaskLaunchTransaction
  → scheduler_task_attempts
```

La transaction compare le provider et la frontière fournis aux valeurs de la
tentative. Elle persiste ensuite ces attributs en même temps que le lancement,
la tâche RUNNING, la transition, le budget et la réservation. Un désaccord
provoque un rejet et un rollback complet.

Aucun nouvel EventBus, Scheduler, store, connexion, worker, manager ou
gestionnaire de processus n'est ajouté. L'allowlist PostgreSQL et le client
cellulaire existants restent les seuls chemins d'accès à cette transaction.

## Migration historique

La migration est additive. Les bases existantes reçoivent les colonnes
`provider_ref` et `execution_boundary` si elles manquent. Les tentatives
historiques sont marquées `provider_ref=''` et
`execution_boundary='unknown'`. Elles ne sont pas rétroactivement attribuées
à un provider supposé.

## Application aux spécialistes Love

Le provider natif autonome du premier spécialiste a sa référence propre
`provider:love-native-first-specialist-v1`. Le provider collaboratif réellement
utilisé par les deux handlers du pipeline groupé porte
`provider:love-native-collaborative-v1`. Ce dernier déclare
`in_process` et l'inscrit dans son reçu métier. Les dispatchs de première et
seconde visite contrôlent provider et frontière avant d'accepter le reçu. La
seconde visite revalide également le reçu source de la première visite.

## Mécanismes système déjà présents à réutiliser

Le service OpenRC conserve un PID file root-owned, vérifie le PID et la ligne de
commande du lanceur, confirme l'appartenance du processus à
`/missipy.autodoc/scheduler`, et refuse un processus déjà actif hors du cgroup
attendu. Lorsqu'un ancien service n'est plus actif, le script nettoie l'arbre
cgroups v2 dédié avec `cgroup.kill`, attend `populated=0` et retire les deux
feuilles `scheduler` et `local-process` avant le nouveau démarrage.

LocalProcess possède déjà les leaders de processus, leurs groupes, la fermeture
bornée SIGTERM/SIGKILL et la collecte des flux. Ces mécanismes doivent être
réutilisés ; ils ne constituent toutefois pas encore un reçu durable après
crash, corrélé à un `attempt_ref`.

## Ce que cette tranche ne prouve pas

L'identité persistée ne prouve pas que le provider a fermé ses ressources
après une panne. Pour `local_process`, il faudra réutiliser le propriétaire LocalProcess et
l'arbre cgroups v2 déjà préparé par OpenRC, puis conserver un reçu corrélé qui
prouve la fermeture/récolte du processus exact et de ses descendants. Pour `remote_service`, il faudra une réconciliation ou un
protocole d'idempotence confirmé côté service. Pour `in_process`, la reprise
doit établir que l'instance précédente ne peut plus poursuivre son exécution.

Aucun `deadline_at`, `expires_at`, timeout ou `CancelledError` ne suffit.
L'état RUNNING et la réservation restent conservés quand la preuve manque.
Aucun heartbeat ou gestionnaire de processus parallèle n'est nécessaire :
l'identité de service et la fermeture OS doivent provenir du chemin OpenRC/cgroup
déjà présent, puis être matérialisées dans le contrat provider existant.
La future récupération reste une décision Scheduler et sera commitée avec
CAS sur tâche, tentative, réservation et budget dans le composant PostgreSQL
existant.

## Validation

Les tests unitaires couvrent l'identité dans le digest, l'obligation
d'identifiant pour les frontières externes, la migration des lignes historiques
en `unknown`, le reçu des providers Love et la règle de persistance SQL. Le
test PostgreSQL live relit également les deux nouvelles colonnes après un
lancement CELL_MESSAGE réel. La validation locale après synchronisation de la
branche reste à effectuer ; aucun résultat Ruff/pytest pour cette tranche
n'est revendiqué ici.
