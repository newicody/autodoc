# Règle r16-r33 — exécution contrôlée des handlers

1. Exécuter uniquement un `SchedulerHandlerExecutionLease` déjà armé.
2. Appeler exactement une fois `handler.execute()` par tentative non annulée et non expirée.
3. Borner l'appel par la deadline de tentative et un signal d'annulation injecté.
4. Convertir toute fin en objets typés `SchedulerTaskResult`, `SchedulerTaskFailure` ou `SchedulerTaskAttemptInterruption`.
5. Ne jamais laisser le handler décider du retry; injecter la classification de politique.
6. Exiger une projection explicite du résultat métier vers `result_type_ref` et `evidence_refs`.
7. Publier au mieux `SUCCEEDED`, `FAILED` ou `CANCELLED`, puis toujours `CLOSED`.
8. Toujours tenter la fermeture; une erreur de fermeture ne réécrit pas le résultat métier.
9. Une panne du canal informatif reste observation-only.
10. Ne persister aucune fin, ne libérer aucune ressource durable et ne choisir aucune tâche suivante dans cette unité.
11. Ne créer aucun Scheduler, Dispatcher, EventBus, laboratoire, file JSON ou JSONL.
12. VisPy reste observation-only et pourra conserver ou agréger les traces d'objets temporaires.


## Reçu de fermeture fourni par le propriétaire d'exécution

- Le closer reste le propriétaire de la fermeture et retourne un
  `SchedulerHandlerCloseReceipt` pour toute frontière externe.
- `None` ne vaut fermeture réussie que pour `in_process`, après drainage de
  la coroutine du handler et fermeture de son instance.
- Pour `local_process` et `remote_service`, exiger un reçu avec
  `provider_ref`, `execution_boundary`, `attempt_ref`, `execution_ref`,
  `provider_proof_ref` durable et `provider_proof_digest` SHA-256.
- Comparer provider, frontière, tentative et exécution au binding/lease exact
  résolu par le Scheduler. Toute absence ou divergence produit
  `close_succeeded=false`.
- Inclure l'identité et le digest du reçu provider dans le digest de l'issue
  Scheduler, déjà persisté par la transaction terminale existante.
- Le provider doit pouvoir relire son reçu de façon immuable et idempotente par
  tentative/exécution après redémarrage. Un reçu uniquement conservé en RAM ne
  satisfait pas ce contrat.
- Ne pas considérer le contrat comme une preuve OS ou distante tant que le
  provider concret n'a pas implémenté et testé sa fermeture/réconciliation.
- Ne pas créer de manager, registre, worker, store ou table SQL parallèle dans
  cette unité. L'étape suivante décidera, après preuve concrète, si des champs
  SQL supplémentaires sont nécessaires.

- La preuve durable du provider doit être conservée et relisible après le redémarrage du processus propriétaire.
- Les champs d'identité du reçu ne constituent pas une preuve après crash tant que le provider ne fournit pas effectivement cette preuve et sa réconciliation.
