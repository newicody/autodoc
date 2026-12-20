# Code Rule 0287 r16-r69 — inventaire des tentatives RUNNING

- Conserver le Scheduler B unique, son Dispatcher, son EventBus et le transport CELL_MESSAGE existant.
- L'inventaire des tentatives RUNNING réutilise `DbApiSchedulerHandlerExecutionTransaction`, le binding PostgreSQL déjà possédé et le `PostgreSqlCellClient` existant.
- Exposer uniquement l'opération allowlistée `scheduler.handler_execution.recovery.scan`, avec le schéma versionné `missipy.scheduler.handler_execution_recovery_scan.v1`.
- Exiger `scheduler_ref` et borner `limit` à 1..256 ; ne pas proposer de parcours non borné.
- Le scan est une lecture seule des tentatives `RUNNING` issues d'un lancement durable et dépourvues de commit terminal. Il peut inclure une tentative encore active : `scheduler_ref` est une identité stable et ne distingue pas deux démarrages du processus Scheduler. Il retourne un snapshot typé comprenant l'identité de la tentative, du lancement, du provider, de la tâche, de la réservation et de la commande.
- Garder visibles les états divergents de tâche, réservation ou commande ; le filtre porte sur `attempt.state='running'`, pas sur une hypothèse de cohérence des autres lignes.
- Les lignes historiques `execution_boundary='unknown'` et les providers absents restent explicitement inconnus ; aucune frontière n'est inférée.
- Le scan termine sa transaction DB-API par commit après lecture réussie et rollback sur erreur. Il n'effectue aucun INSERT, UPDATE, DELETE, DDL, claim, release, transition ni mutation de budget.
- Un candidat n'est pas une preuve d'orphelinat, ni une preuve de fermeture, ni une autorisation de récupération. Ne pas relancer, annuler, clôturer ou libérer des ressources à partir du seul scan, d'un timeout ou d'une expiration.
- Avant toute récupération, le lancement devra pouvoir être rattaché à une session précise du processus Scheduler ; une tentative appartenant à une session active ne devra pas être traitée comme abandonnée. La récupération ultérieure devra ensuite exiger un reçu durable et vérifiable émis par le provider de la frontière concernée, puis effectuer la décision et la mutation atomique sous autorité du Scheduler.
- Ne créer aucun Scheduler, bus, queue, orchestrateur, client transactionnel, connexion, worker, thread ou processus supplémentaire.

- Le scan accepte un filtre exact `command_ref` pour la commande actuellement détenue ; le runner conserve le résultat pendant la vie du snapshot et le réhydrate seulement après invalidation.
- Le retour du scan traverse toujours le `PostgreSqlCellClient` et le `CELL_MESSAGE` PostgreSQL déjà installés. L'opération de commit de reprise utilise le même composant et la même transaction d'exécution ; aucun deuxième transport ou client n'est créé.
- Ce raccordement générique ne prouve pas l'orphelinat : l'association durable lancement/session et la preuve provider propre à LocalProcess/OpenRC ou `remote_service` restent obligatoires avant qu'un provider puisse retourner `CLOSED`.
