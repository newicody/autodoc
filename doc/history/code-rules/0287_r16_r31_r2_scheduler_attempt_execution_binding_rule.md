# Code Rule — identité du provider et frontière des tentatives Scheduler — r16-r31-r2

1. La source d'identité est le `SchedulerHandlerBinding` effectivement résolu.
2. Distinguer strictement `provider:`, `handler:` et `laboratory:`.
3. Déclarer le provider concret et la frontière dans
   `HandlerExecutionPolicy` ; imposer une référence provider pour
   `local_process` et `remote_service`.
4. Copier ces attributs dans `SchedulerTaskAttempt` avant tout lancement et
   les inclure dans son digest/identité.
5. Les transmettre via l'encodeur explicite de `PostgreSqlCellClient` et le
   `CELL_MESSAGE` existant ; aucun sérialiseur générique.
6. Comparer les attributs du binding, de la requête cellulaire et de la
   tentative dans `DbApiSchedulerTaskLaunchTransaction`.
7. Persister les attributs dans `scheduler_task_attempts` au cours du même
   commit atomique que tâche, budget et réservation.
8. Migrer les lignes historiques sans identité avec
   `provider_ref=''` et `execution_boundary='unknown'` ; ne jamais déduire
   rétroactivement une frontière.
9. Vérifier le provider et la frontière depuis le reçu métier avant
   acceptation de la visite.
10. Ne pas assimiler identité persistée et preuve de fermeture du provider.
    Une récupération après crash exige une preuve fournie par le propriétaire
    local ou le service distant, puis une décision atomique du Scheduler.
11. Ne jamais relancer une tentative RUNNING sur la seule base d'un timeout,
    d'une expiration de réservation ou d'une annulation de coroutine.
12. Réutiliser Scheduler B, son Dispatcher/EventBus, le composant PostgreSQL,
    son binding et son client cellulaire. Ne créer aucune autorité parallèle.
