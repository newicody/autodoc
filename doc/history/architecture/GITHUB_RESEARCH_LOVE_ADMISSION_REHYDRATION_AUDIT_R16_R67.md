# Audit du raccordement admission READY — r16-r67

## Périmètre et conclusion

Audit du chemin existant Scheduler B → cycle durable Love → runner
transactionnel → autorité PostgreSQL, sur la branche
`docs/unification-027x`, après le commit `2c7d51d7`.

Le raccordement n'est pas prêt à recevoir une fabrique
`execution_components`. Les contrats de lecture, la photographie SQL et la
transaction de lancement existent, mais le contrat qui les relie suppose une
admission déjà décidée qui n'est pas stockée comme telle dans PostgreSQL.
Plusieurs données nécessaires à la construction du candidat ne sont pas
résolues par les cinq INI ni par les modèles durables actuels.

Il ne faut donc ni remplir `execution_components` avec une fabrique factice,
ni considérer une tâche `READY` comme déjà admise, ni inventer les politiques
de timeout, retry ou ressources.

## Chaîne réellement raccordée

```text
Scheduler B / EventBus canonique
  -> GitHubResearchLoveExternallyManagedRuntime
  -> SchedulerCanonicalBoundedCycle
  -> lecture du snapshot PostgreSQL
  -> SchedulerDurableContinuationPlanner
  -> promotion des tâches dont les dépendances/barrières sont satisfaites
  -> sélection de next_ready_task_ref selon effective_priority persistée
  -> GitHubResearchLoveTransactionalStepRunner
  -> GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider
  -> commande typée + GitHubResearchLoveReadyTaskAdmissionReader (protocole)
  -> SchedulerTaskLaunchPreparationService
  -> transaction SQL scheduler.task.launch.commit
  -> handler déjà résolu dans le catalogue des dix handlers
  -> commit SQL du résultat
```

Le cycle promeut les tâches prêtes, puis choisit une seule tâche par itération.
Il ne fait pas appel à `SchedulerTaskAdmissionPlanner`. La priorité de cette
sélection est `SchedulerTask.effective_priority`, déjà persistée ; le calcul
de vieillissement de `SchedulerFairnessPolicy` n'est pas exécuté à cette
frontière.

Le runner transactionnel ne choisit ni la tâche ni le handler. Le provider
canonique réhydrate les entrées et délègue le candidat/plan au lecteur
d'admission. Le lancement résout ensuite le binding dans le catalogue déjà
construit et passe par le commit SQL atomique.

## Ce que PostgreSQL conserve effectivement

`PostgreSqlCellClient.load_task_admission_inputs()` est asynchrone et lit via
la cellule PostgreSQL existante. Il retourne
`SchedulerTaskAdmissionSqlSnapshot`, qui contient :

- le budget de commande (maximum et consommation des étapes/visites) ;
- le plafond de temps de la commande et son horodatage de démarrage ;
- l'inventaire des ressources (`resource_ref`, capacité, réservations).

La photographie ne contient ni candidat, ni politique, ni plan d'admission.
Elle ne suffit donc pas à reconstruire seule
`SchedulerTaskAdmissionCandidate`.

Le schéma SQL de lancement conserve les tâches, tentatives, transitions,
inventaire, réservations et transactions de lancement. La table
`scheduler_task_launch_transactions` conserve notamment
`admission_plan_digest`, la mutation de budget et les références du lancement ;
les lignes de réservation conservent les exigences effectivement réservées.
Aucune table ne relit un objet complet `SchedulerTaskAdmissionPlan` avant ce
commit. La décision et ses effets deviennent durables dans la transaction de
lancement, pas dans la photographie en lecture seule.

La formulation de r16-r66 « candidat et plan déjà décidés et durables » est
donc inexacte pour l'état du dépôt. `READY` signifie que les dépendances et
barrières permettent la promotion ; ce n'est pas une preuve d'admission de
ressources ou de budget.

## Données de politique encore manquantes

### Tâche et budget

`SchedulerTask` expose `max_attempts` et, depuis la correction
du 19 décembre 2026, `retry_not_before` est également persisté dans la tâche
et la table SQL existante. En revanche, aucun timeout de tentative n'est
déduit du modèle : `SchedulerTaskExecutionBudget` exige toujours un
`timeout_seconds` explicite pour construire son échéance.

La charge `SchedulerBudgetCharge` (étapes Scheduler et visites spécialiste)
doit également être déterminée par une règle explicite. Elle ne doit pas être
devinée à partir d'un libellé de tâche.

### Politiques des handlers

Les dix handlers portent des références propres dans
`HandlerExecutionPolicy` :

- dix références `timeout-policy:` ;
- dix références `retry-policy:` ;
- neuf profils `resource-profile:` distincts (le profil d'analyse spécialiste
  est partagé par les deux handlers spécialistes).

Or `scheduler.ini` ne configure qu'une politique retry globale,
`retry-policy:initial-exponential`, ainsi qu'une politique fairness globale.
Il ne fournit pas de résolution des dix références timeout/retry ni des neuf
profils de ressources. La validation du lancement exige que le
`retry_policy.policy_ref` du candidat corresponde exactement à la référence
du handler ; réutiliser aveuglément la politique globale ne satisfait donc pas
le contrat des handlers.

Les exigences concrètes de chaque profil (ressource, quantité, exclusivité)
ne sont pas portées par `HandlerExecutionPolicy`. La photographie SQL ne
fournit que les capacités disponibles, pas les besoins du profil.

### Retry et fairness dans le graphe

Le planner pur sait calculer retry et fairness. Depuis le 19 décembre
2026, le graphe durable conserve `retry_not_before` et bloque la promotion
jusqu'à l'échéance. Le cycle utilise encore la priorité persistée de la tâche ;
il ne recalcule pas l'aging avant sa sélection.

Le paramètre `max_admissions_per_cycle` est chargé depuis `scheduler.ini`,
mais n'est pas transmis au cycle durable courant. `max_task_steps` borne le
nombre d'étapes du cycle ; ce n'est pas le même contrôle.

## Contrat sync/async

Le protocole r16-r66 déclarait
`load_ready_task_admission()` synchrone, alors que la lecture PostgreSQL
`load_task_admission_inputs()` est asynchrone. Le provider canonique est déjà
une coroutine et sait attendre les lectures asynchrones.

La tranche de compatibilité qui suit cet audit accepte désormais un lecteur
synchrone ou un lecteur retournant un `Awaitable`. Cela rend possible le
raccord cellulaire sans imposer une lecture SQL bloquante. Aucun lecteur
PostgreSQL concret n'est encore fourni par cette correction.

## Ordre de raccordement requis

1. Définir les résolutions explicites dans `scheduler.ini` pour les références
   timeout/retry et profils de ressources des handlers, ainsi que la charge
   de budget par catégorie de tâche. Refuser toute référence non résolue.
2. Définir et persister l'échéance de retry dans le modèle de tâche et dans
   l'autorité SQL existante ; retarder la promotion d'une tâche `RETRY_WAIT`
   jusqu'à cette échéance.
3. Raccorder le vrai chemin Scheduler B à l'admission : évaluer les tâches
   `READY` candidates dans l'ordre Scheduler, appliquer fairness et
   `max_admissions_per_cycle`, puis ne transmettre au runner qu'une décision
   admise. Une admission différée ne doit ni laisser le cycle planter, ni
   provoquer une boucle infinie sur la même tâche.
4. Réutiliser `load_task_admission_inputs()` pour le budget et l'inventaire,
   les profils configurés pour les besoins, et
   `SchedulerTaskAdmissionPlanner` pour le calcul pur. Le commit de lancement
   PostgreSQL existant reste l'arbitre atomique des budgets/réservations et
   conserve son digest de plan.
5. Composer les providers explicites des dix handlers avec le provider READY
   et le runner transactionnel ; seulement alors renseigner
   `github_research_love_service.factories.execution_components`.
6. Tester au minimum plusieurs tâches READY concurrentes, admission différée
   pour ressource indisponible, plafond d'admissions, priorité vieillie, retry
   avant/après échéance, conflit SQL, rejeu idempotent et reprise après crash.

Aucun Scheduler, EventBus, Dispatcher, registre, store ou connexion PostgreSQL
supplémentaire ne doit être introduit. Le Scheduler B garde l'autorité ; le
client PostgreSQL cellulaire et ses transactions restent l'unique autorité
durable.


## Correction du backoff retry durable — 19 décembre 2026

Le constat historique ci-dessus selon lequel `SchedulerTask` ne portait pas
`retry_not_before` est supersédé par
[SCHEDULER_DURABLE_RETRY_BACKOFF_0287.md](SCHEDULER_DURABLE_RETRY_BACKOFF_0287.md).

L'échéance est maintenant calculée à partir de la politique retry attestée par
le ticket de lancement, persistée dans `scheduler_tasks`, transportée par le
client cellulaire, relue par le snapshot et prise en compte dans
`SchedulerTaskGraph.promote_ready(occurred_at=...)`. Les tâches en attente
ne sont promues qu'à l'échéance ou après ; une tâche promue perd son échéance.

Ce correctif ne résout pas le reste de l'admission : le planner pur n'est pas
encore raccordé au cycle durable B, les limites d'admission et fairness ne
sont pas appliquées, et les politiques timeout/profils ressources des handlers
ne sont pas encore toutes résolues. `execution_components` reste vide.

## Inventaire exhaustif des politiques des dix handlers — 19 décembre 2026

Le tuple `GITHUB_RESEARCH_LOVE_FULL_GROUPED_HANDLER_TYPES` du module
`github_research_love_grouped_publication_closure_0287.py` catalogue
exactement les dix handlers ci-dessous. Leurs déclarations
`HandlerExecutionPolicy` sont réparties entre quatre modules :

| Handler | Référence timeout | Référence retry | Profil de ressources |
|---|---|---|---|
| `GitHubResearchLovePrepareFirstVisitHandler` | `timeout-policy:github-research-love-prepare-first-visit-v1` | `retry-policy:github-research-love-prepare-first-visit-v1` | `resource-profile:love-first-visit-preparation-v1` |
| `GitHubResearchLoveExecuteFirstSpecialistHandler` | `timeout-policy:github-love-first-specialist-v1` | `retry-policy:github-love-first-specialist-v1` | `resource-profile:love-specialist-analysis-v1` |
| `GitHubResearchLoveExecuteSecondSpecialistHandler` | `timeout-policy:github-love-second-specialist-v1` | `retry-policy:github-love-second-specialist-v1` | `resource-profile:love-specialist-analysis-v1` |
| `GitHubResearchLovePersistProjectPairHandler` | `timeout-policy:github-love-persist-project-pair-v1` | `retry-policy:github-love-persist-project-pair-v1` | `resource-profile:sql-openvino-qdrant-v1` |
| `GitHubResearchLoveRecallTwoAnalysesHandler` | `timeout-policy:github-love-recall-pair-v1` | `retry-policy:github-love-recall-pair-v1` | `resource-profile:sql-openvino-qdrant-read-v1` |
| `GitHubResearchLoveSynthesizeLiaisonHandler` | `timeout-policy:github-love-liaison-synthesis-v1` | `retry-policy:github-love-liaison-synthesis-v1` | `resource-profile:cpu-memory-synthesis-v1` |
| `GitHubResearchLoveBuildFinalDeliverableHandler` | `timeout-policy:github-love-final-deliverable-v1` | `retry-policy:github-love-final-deliverable-v1` | `resource-profile:sql-final-deliverable-v1` |
| `GitHubResearchLovePreparePublicationHandler` | `timeout-policy:github-love-publication-plan-v1` | `retry-policy:github-love-publication-plan-v1` | `resource-profile:sql-publication-plan-v1` |
| `GitHubResearchLovePublishRemoteAndCloseHandler` | `timeout-policy:github-love-publish-and-close-v1` | `retry-policy:github-love-publish-and-close-v1` | `resource-profile:github-sql-publication-v1` |
| `GitHubResearchLoveVerifyClosedCycleHandler` | `timeout-policy:github-love-verify-closure-v1` | `retry-policy:github-love-verify-closure-v1` | `resource-profile:sql-closure-read-v1` |

Le relevé compte dix références timeout distinctes, dix références retry
distinctes et neuf profils de ressources distincts. Le profil d'analyse
spécialiste est partagé par les deux handlers spécialistes.

### Résolution réellement fournie par les cinq INI

`scheduler.ini` déclare actuellement une seule politique retry globale,
`retry-policy:initial-exponential` (base 2 secondes, multiplicateur 2,
plafond 300 secondes), ainsi qu'une politique fairness globale. Cette
référence retry ne correspond à aucune des dix références détenues par les
handlers. La vérification du ticket de lancement exige une égalité exacte
entre la référence retry du candidat et celle du handler : la politique
globale ne peut donc pas servir de substitut implicite.

La même configuration charge `max_admissions_per_cycle`, mais le paramètre
n'est pas injecté dans `SchedulerCanonicalBoundedCycle` ni transmis à
`SchedulerTaskAdmissionPlanner`. Le cycle durable demeure borné par
`max_task_steps`, qui représente une autre limite.

`components.ini` décrit les neuf laboratoires et les composants/services.
Ces déclarations de laboratoire ne constituent pas des
`SchedulerResourceProfile` : elles ne définissent pas les exigences
`resource_ref`, `amount` et `exclusive` requises par le moteur de capacité.
La section `[resources]` de `scheduler.ini` impose seulement le mode
`capacity-only` et la présence d'un inventaire ; elle ne décrit aucun des
neuf profils de handler. Aucune durée `timeout_seconds` par handler ni règle
de `SchedulerBudgetCharge` par catégorie de tâche n'est fournie.

Pour construire un `SchedulerTaskAdmissionCandidate`, il faut pourtant
résoudre simultanément le budget de commande, le budget de tâche (incluant
`timeout_seconds`), la charge Scheduler/spécialiste, le profil de ressources
avec ses exigences, la fairness et la politique retry dont la référence
correspond exactement au handler. La photographie
`load_task_admission_inputs()` fournit seulement le budget de commande et
l'inventaire réel ; elle ne crée ni ne résout ces autres valeurs.

Le protocole `GitHubResearchLoveReadyTaskAdmissionReader` accepte désormais
un lecteur sync ou async, mais cette compatibilité de contrat n'est pas une
implémentation PostgreSQL concrète. `execution_components` reste donc vide.

### Ordre de réalisation sans valeurs inventées

1. Déclarer explicitement les dix délais de tentative, les dix politiques
   retry associées aux références ci-dessus, les neuf ensembles d'exigences
   de ressources et les charges de budget par catégorie de tâche dans les
   configurations canoniques.
2. Étendre le chargeur ConfigObj pour valider l'exhaustivité, l'absence de
   doublons et la correspondance stricte des références avec les descripteurs
   du catalogue. Aucune valeur par défaut ne doit masquer une référence
   manquante.
3. Construire les candidats depuis le snapshot PostgreSQL, le catalogue de
   handlers et ces politiques validées ; exécuter le planner pur une seule
   fois par fenêtre d'admission.
4. Appliquer fairness et `max_admissions_per_cycle` dans le cycle Scheduler B,
   distinguer `DEFERRED` de `REJECTED`, puis appeler le runner uniquement
   pour les décisions `ADMITTED`. Le cycle doit exclure les tâches différées
   de sa sélection courante afin d'éviter une boucle sur le même candidat.
5. Implémenter le lecteur READY cellulaire PostgreSQL et composer les dix
   providers réels ; seulement après cela renseigner
   `github_research_love_service.factories.execution_components`.

Aucun délai, montant de ressource ou coût de tâche n'est déduit des noms de
handlers, de fixtures de tests, des profils de laboratoire ou de la
configuration GitHub Copilot CLI. Le Scheduler B et l'autorité PostgreSQL
existants restent seuls responsables des décisions et des effets durables.


## Barrière de configuration fail-closed — 19 décembre 2026

`config/scheduler.ini` déclare maintenant explicitement
`[handler_admission] enabled = false`. Le chargeur ConfigObj exige cette
section et cette valeur booléenne explicite. Il expose l'état dans
`SchedulerRuntimeSettings.handler_admission_enabled` et refuse le démarrage
de configuration si la valeur est `true`, tant que le contrat complet n'est
pas résolu : dix politiques timeout/retry, neuf profils de ressources avec
exigences concrètes, charges de budget par catégorie et lecteur READY
cellulaire PostgreSQL composé.

Cette barrière ne simule pas une admission et ne modifie pas le cycle durable.
Elle rend l'état incomplet explicite et empêche qu'une simple modification INI
active prématurément un chemin non raccordé. La prochaine tranche devra
remplacer ce refus fixe par la résolution exhaustive et testée des contrats,
puis raccorder le planner au cycle B.

## Manifeste dérivé des descripteurs — 19 décembre 2026

Le module `context.scheduler_handler_admission_manifest_0287` expose les
références d'admission en lisant les dix `HandlerDescriptor` réels. Il vérifie
structurellement dix handlers, dix références timeout distinctes, dix
références retry distinctes et neuf profils de ressources distincts. Le profil
`resource-profile:love-specialist-analysis-v1` est partagé par les deux
handlers spécialistes ; leurs références timeout et retry restent distinctes.

Ce manifeste n'ajoute pas une seconde source d'autorité : les références
continuent d'être déclarées dans `HandlerExecutionPolicy` de chaque handler.
Il ne prétend pas résoudre les valeurs numériques timeout/retry, les exigences
concrètes des profils, les charges de budget ni le lecteur READY PostgreSQL.
Le flag reste donc désactivé et la barrière runtime inchangée.


## Résolution typée des politiques handler — 19 décembre 2026

Le module `context.scheduler_handler_admission_policy_resolver_0287` ajoute
une résolution pure à partir du manifeste des dix descripteurs réels. Son
entrée sépare les paramètres par `handler_ref` et les exigences par
`resource_profile_ref`. Il exige exactement les dix handlers et les neuf
profils attendus, vérifie que chaque référence timeout/retry/profil est
strictement identique au descripteur, refuse les clés inconnues ou absentes,
et retourne une correspondance immuable de politiques résolues.

Chaque entrée handler doit fournir explicitement `timeout_seconds`, les trois
paramètres de sa `SchedulerRetryPolicy`, sa référence de profil et les deux
composantes de `SchedulerBudgetCharge`. Chaque profil déclare ses exigences
par référence de ressource avec quantité et exclusivité explicites. Le profil
partagé par les deux handlers spécialistes est résolu une seule fois et
réutilisé par les deux entrées.

Le délai est transmis au contrat existant `SchedulerTaskExecutionBudget` ;
aucune nouvelle classe de timeout ni nouvelle autorité n'est introduite. Le
résolveur construit uniquement les types purs existants
`SchedulerRetryPolicy`, `SchedulerResourceProfile` et
`SchedulerBudgetCharge`. Il ne consulte pas PostgreSQL, n'appelle pas le
planner et ne modifie pas le cycle Scheduler B.

Le chargeur ConfigObj central accepte désormais les sous-sections imbriquées
`[handler_admission][[handlers]]` et
`[handler_admission][[resource_profiles]]`. Quand les deux sont présentes,
il appelle le résolveur et expose le mapping typé dans
`SchedulerRuntimeSettings.handler_admission_policies`. Quand aucune n'est
présente et que le verrou est désactivé, ce champ reste `None`. Une seule
sous-section ou une configuration incomplète est refusée.

Les tests utilisent des nombres synthétiques uniquement pour vérifier le
parsing strict et les invariants. Ils ne constituent pas une calibration ni
des valeurs de production. Aucune valeur n'est donc ajoutée à
`config/scheduler.ini` et `handler_admission.enabled` reste `false`.
Même avec des politiques correctement résolues, le chargeur refuse encore
l'activation : le lecteur READY PostgreSQL et la composition des providers
restent incomplets. La fabrique `execution_components` reste vide.

## Lecteur READY cellulaire PostgreSQL — 20 décembre 2026

Le module
`context.github_research_love_postgresql_ready_task_admission_reader_0287`
fournit maintenant une implémentation concrète du protocole READY. Il reçoit le
client cellulaire PostgreSQL existant, le catalogue des dix handlers, les dix
politiques et neuf profils déjà résolus, la politique fairness et l'horloge du
Scheduler. Il n'ouvre aucune connexion et n'ajoute aucune table.

Pour la tâche READY déjà sélectionnée par le Scheduler, le lecteur :
- vérifie le snapshot, la commande typée et leur corrélation avec la tâche ;
- résout la capacité et la version exactes dans le catalogue des handlers ;
- vérifie que les références timeout/retry/profil correspondent au descripteur ;
- appelle `PostgreSqlCellClient.load_task_admission_inputs()` pour lire le
  budget de commande durable et l'inventaire réel ;
- compare les maximums SQL au budget signé dans la commande ;
- dérive l'échéance globale à partir de `started_at` et
  `max_wall_time_seconds` ;
- construit `SchedulerCommandExecutionBudget`,
  `SchedulerTaskExecutionBudget` et
  `SchedulerTaskAdmissionCandidate`, puis utilise le
  `SchedulerTaskAdmissionPlanner` pur pour produire le plan d'une tâche ;
- retourne le contrat READY existant uniquement si la décision est
  `ADMITTED`.

Le candidat et le plan ne sont pas lus d'une table SQL préexistante : ils sont
reconstruits en mémoire depuis les faits SQL et le graphe déjà sélectionné. La
transaction de lancement PostgreSQL reste l'unique autorité qui applique le
budget, persiste la réservation et passe la tâche à `RUNNING`. Une décision
différée ou rejetée est refusée avant le runner et ne produit aucune mutation.

### Limite avant composition runtime

Cette tranche ne raccorde pas encore le lecteur au runtime actif. Le cycle
`SchedulerCanonicalBoundedCycle` sélectionne aujourd'hui une seule tâche
READY selon sa priorité persistée, puis appelle le runner. Il ne sait pas
encore recevoir une décision `DEFERRED`, exclure temporairement cette tâche
et essayer le candidat READY suivant. Il ne calcule pas non plus un ordre
fairness sur l'ensemble des candidats et n'applique pas
`max_admissions_per_cycle` sur la totalité du tick.

Le lecteur reconstruit donc le plan d'une seule tâche sélectionnée avec une
borne locale d'une admission. Une tâche non admise déclenche une erreur
explicite au lieu d'être exécutée. Cette conduite est fail-closed, mais ne
suffit pas au cycle opérationnel. Le lecteur ne doit pas être composé dans
`execution_components` avant l'évolution du cycle qui saura traiter les
décisions différées et rejetées, ordonner l'ensemble READY par fairness,
respecter le plafond d'admissions du tick et transmettre au runner le plan
retenu sans recalcul incohérent.

Aucune valeur opérationnelle de timeout, retry, ressource ou charge n'a été
ajoutée à `scheduler.ini`. Les nombres des tests sont synthétiques. Le flag
`handler_admission.enabled` reste `false`, il n'y a pas de migration SQL
et `execution_components` reste vide.


## Arbitrage READY canonique avec une seule admission — 20 décembre 2026

La limite identifiée à la livraison du lecteur READY est maintenant traitée
sans admission groupée. Le cycle transmet toutes ses références READY au
sélecteur injecté dans le runner transactionnel. Le lecteur PostgreSQL relit
une seule fois le budget de commande et l'inventaire, construit les candidats
typiquement résolus pour les bindings correspondants, puis appelle le planner
pur avec max_admissions=1.

La fairness du planner détermine le candidat retenu parmi les tâches
admissibles. Les tâches indisponibles, en backoff ou hors budget restent
différées/rejetées et ne sont pas exécutées. Le candidat choisi et le plan
complet (y compris les décisions des autres candidats) sont transmis au runner
sans recalcul. Une sélection ne contenant aucun candidat admis produit un tick
au repos, sans exception ni boucle immédiate.

Le cycle exécute au plus une tâche par invocation, même si max_task_steps
autorise une borne supérieure. max_admissions_per_cycle est strictement
verrouillé à 1 dans le chargeur ConfigObj et le contrat de borne ; une valeur
plus élevée est refusée. Le rapport du cycle contient le digest du plan
d'admission. Il n'y a ni lancement parallèle, ni réservation collective, ni
nouvelle autorité : PostgreSQL valide toujours atomiquement le lancement,
le budget et la réservation réelle.
