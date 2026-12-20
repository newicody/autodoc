# Continuation durable et cycle borné du Scheduler — 0287 r16-r34/r16-r35

Cette unité regroupe deux étapes du chemin critique :

1. relire PostgreSQL après le commit terminal d’un handler, reconstruire le
   graphe typé et promouvoir durablement les dépendances devenues `ready` ;
2. exécuter un tick borné du Scheduler canonique déjà actif.

Le cycle ne crée aucun Scheduler, aucun Dispatcher autonome, aucun daemon et
aucune file JSON ou JSONL. PostgreSQL reste l’autorité durable. Le port
`SchedulerReadyTaskStepRunner` réutilise la chaîne déjà développée : admission,
transaction de lancement, création du handler, exécution contrôlée et
transaction de fin.

Chaque tick est limité par `max_task_steps`. Après chaque issue de handler, le
cycle relit PostgreSQL avant toute nouvelle décision. Il refuse de continuer si
la tâche exécutée est encore `ready` après la relecture durable.

Le Scheduler reste l’unique autorité pour choisir la prochaine tâche. Les
handlers ne créent pas leurs successeurs et le Dispatcher historique ne reçoit
aucune responsabilité applicative nouvelle.

L’EventBus, PassiveSupervisor et VisPy restent des surfaces d’observation.
VisPy reste observation-only ; sa future mémoire temporelle pourra conserver ou
agréger les apparitions et disparitions sans modifier la continuation.


## Arbitrage des tâches READY et admission unitaire — 20 décembre 2026

Le cycle canonique ne prend plus implicitement la première tâche de
ready_task_refs comme candidate à exécuter. Il transmet l'ensemble READY au
sélecteur d'admission injecté. Celui-ci réhydrate en une seule lecture
cellulaire le budget de commande et l'inventaire PostgreSQL, construit les
candidats correspondant aux bindings et politiques des handlers, puis appelle
le SchedulerTaskAdmissionPlanner existant.

Le planner classe les candidats selon leur priorité effective (fairness,
deadline et tie-breaks existants) et évalue budget, échéance retry et capacité.
Le plafond reste strictement égal à un : un seul candidat peut être admis pour
un tick. Les autres candidats sont différés ou rejetés par les règles du
planner ; ils ne sont pas lancés.

Le résultat porte le candidat retenu et le plan immuable exact. Le cycle le
transmet au runner transactionnel, qui réutilise ce plan sans refaire une
lecture d'admission ni recalculer les réservations proposées. La transaction
de lancement PostgreSQL reste l'arbitre atomique du budget et de la
réservation effectivement persistés. Après ce lancement et sa clôture, le
cycle relit PostgreSQL puis termine le tick : aucun deuxième lancement n'est
effectué dans la même invocation, même si max_task_steps est supérieur à un.

Si aucun candidat READY n'est admis (ressource indisponible, backoff actif,
budget épuisé ou autre refus), le sélecteur retourne un plan sans tâche
sélectionnée. Le cycle conserve son statut READY, n'appelle pas le runner,
enregistre le digest du plan et termine sans exception ni boucle de retry
immédiate. Le tick suivant pourra réévaluer les faits SQL et l'inventaire
actualisés.

max_admissions_per_cycle est verrouillé à 1 dans scheduler.ini, son
chargeur et SchedulerCanonicalCycleBound. Une configuration supérieure est
refusée au lieu de laisser croire que plusieurs admissions ou exécutions
concurrentes sont prises en charge. L'arbitrage de plusieurs candidats est
une comparaison pure en mémoire ; ce n'est pas une admission groupée, une
réservation collective ou un Scheduler secondaire.
