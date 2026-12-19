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

`SchedulerTask` expose `max_attempts`, mais ne porte ni
`retry_not_before` ni un timeout de tentative. Le schéma SQL des tâches ne
contient pas ces champs. `SchedulerTaskExecutionBudget` exige pourtant un
`timeout_seconds` pour construire une échéance de tentative.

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

Le planner pur sait calculer retry et fairness, mais le graphe durable ne
conserve pas d'échéance `retry_not_before`. Une tâche `RETRY_WAIT` peut donc
être promue dès que ses dépendances sont satisfaites. Le cycle utilise la
priorité persistée de la tâche ; il ne recalcule pas l'aging avant sa sélection.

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


## Correction r16-r68 — backoff retry désormais durable

Le constat historique ci-dessus selon lequel `SchedulerTask` ne portait pas
`retry_not_before` est supersédé par
[SCHEDULER_DURABLE_RETRY_BACKOFF_R16_R68.md](SCHEDULER_DURABLE_RETRY_BACKOFF_R16_R68.md).

L'échéance est maintenant calculée à partir de la politique retry attestée par
le ticket de lancement, persistée dans `scheduler_tasks`, transportée par le
client cellulaire, relue par le snapshot et prise en compte dans
`SchedulerTaskGraph.promote_ready(occurred_at=...)`. Les tâches en attente
ne sont promues qu'à l'échéance ou après ; une tâche promue perd son échéance.

Ce correctif ne résout pas le reste de l'admission : le planner pur n'est pas
encore raccordé au cycle durable B, les limites d'admission et fairness ne
sont pas appliquées, et les politiques timeout/profils ressources des handlers
ne sont pas encore toutes résolues. `execution_components` reste vide.
