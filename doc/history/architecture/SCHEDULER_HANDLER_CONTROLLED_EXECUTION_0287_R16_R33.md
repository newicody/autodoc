# Exécution contrôlée des handlers Scheduler — 0287 r16-r33

Cette unité consomme un `SchedulerHandlerExecutionLease` déjà armé et appelle
exactement une fois `handler.execute()` sous l'autorité du Scheduler canonique.
Elle ne crée ni Scheduler, ni Dispatcher autonome, ni laboratoire parallèle.

```text
lease STARTED
→ contrôle de deadline et du signal d'annulation
→ un seul appel asynchrone à handler.execute()
→ résultat ou erreur typée
→ transition de tâche gouvernée par SchedulerTask
→ notice SUCCEEDED / FAILED / CANCELLED
→ fermeture toujours tentée
→ notice CLOSED
→ SchedulerHandlerExecutionOutcome
→ arrêt avant persistance SQL de fin
```

Les issues prises en charge sont `succeeded`, `failed`, `retry-wait`,
`cancelled` et `timed-out`. La décision de reprise ne vient jamais du handler :
elle est fournie par un classificateur de politique injecté, puis bornée par le
budget de tentatives déjà porté par `SchedulerTask`.

La projection du résultat métier est également injectée. Elle produit seulement
un `result_type_ref` et des références de preuve; le Scheduler conserve l'objet
résultat en mémoire jusqu'à la transaction durable suivante. PostgreSQL reste l'autorité durable et aucune file JSON ou JSONL n'est ajoutée.

La fermeture est explicitement injectée et toujours tentée. Une erreur de
fermeture est conservée dans `SchedulerHandlerCloseReceipt`, sans transformer
rétroactivement une réussite métier en échec. Le Scheduler décidera de la suite
après persistance de l'issue complète.

Les notices informatives sont observation-only. Un défaut du sink n'annule ni
la capacité, ni sa transition typée. PassiveSupervisor et VisPy pourront garder
une trace persistante ou agrégée des apparitions et disparitions des instances,
notamment `CREATED`, `STARTED`, la phase terminale et `CLOSED`; VisPy reste
observation-only et ne modifie jamais l'exécution.

Cette unité ne persiste pas l'issue, ne libère pas durablement les ressources,
ne choisit pas la tâche suivante et n'appelle ni EventBus, ni Qdrant, ni GitHub.
La transaction de fin appartient à r16-r33-r1.


## Reçu de fermeture possédé par le provider — incrément 5.3, étape 2

Le closer conserve la propriété de la fermeture. Son retour peut être
`None` uniquement pour `in_process`, lorsque la coroutine d'exécution a été
jointe (ou annulée et jointe) avant l'appel du closer et que la fermeture de
l'instance retourne normalement.

Pour `local_process` et `remote_service`, un retour normal du closer ne
suffit plus. Il doit rendre un `SchedulerHandlerCloseReceipt` contenant le
provider et la frontière exacts, les références `attempt_ref` et
`execution_ref`, ainsi qu'une référence de preuve durable
`provider_proof_ref` et son digest SHA-256. Le noyau compare ces identités au
binding résolu par Scheduler. Une absence de reçu, un type incorrect ou une
identité divergente donne `closed=false` ; la réservation reste donc protégée
par la transaction de clôture existante.

Le digest de l'issue Scheduler inclut désormais l'identité provider/frontière,
la tentative, l'exécution, la référence et le digest de preuve. Le provider
doit conserver sa preuve de façon immuable et pouvoir la retrouver idempotemment
par `attempt_ref` et `execution_ref` après redémarrage. Cette exigence définit
le contrat de reprise ; elle ne prétend pas qu'un provider concret la fournit
déjà.

`LocalProcessComponent` reste aujourd'hui un enfant de GitExchange, avec ses
handles de processus en mémoire et `cgroup_placement_verified=false`. Ce
contrat ne transforme pas ce composant en provider générique de tentatives et
ne constitue pas une preuve après crash. La preuve OS exacte (groupe et
descendants, ou mécanisme d'isolation réellement établi) et la réconciliation
distante restent à implémenter par les propriétaires concernés. Aucune
table SQL ni nouvelle couche de stockage n'est ajoutée à cet incrément ; la
transaction Scheduler conserve déjà le digest d'issue, tandis que l'étape 3
déterminera si la référence de preuve doit aussi être matérialisée en colonnes.
