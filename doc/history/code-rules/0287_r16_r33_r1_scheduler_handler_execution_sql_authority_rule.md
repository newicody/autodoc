# Règle r16-r33-r1

1. Persister l’issue du handler et l’état durable de la réservation dans une transaction atomique.
2. Comparer le lancement, les versions de tâche et tentative, le Scheduler propriétaire et les digests.
3. Enregistrer séparément résultat, échec ou interruption dans des tables relationnelles.
4. Rendre le rejeu exact idempotent et rollbacker toute divergence.
5. Ne pas choisir la tâche suivante avant le commit durable.
6. N’utiliser ni JSON/JSONL, ni Dispatcher, ni EventBus comme autorité.
7. VisPy reste observation-only.
8. Lorsque `close_succeeded=false`, persister l’issue terminale sans appeler la libération des ressources ; conserver la réservation active et le compteur d’inventaire inchangé.
9. Dans ce cas, le reçu porte `released_at=''` ; ce champ vide signifie qu’aucune libération n’a eu lieu. Le rejeu restitue ce même reçu et ne libère rien.
10. Ne libérer ultérieurement qu’après preuve de fermeture/réconciliation du provider propriétaire et décision atomique du Scheduler. Timeout, échéance ou annulation ne constituent pas cette preuve.

11. Charger en une lecture groupée la réservation, ses exigences et les lignes d'inventaire ; conserver la validation de chaque ligne et les UPDATE conditionnels atomiques.
12. Le nombre de SELECT de préparation de libération ne doit pas croître avec le nombre de ressources réservées.

13. Un candidat de reprise doit présenter simultanément une tentative RUNNING, une tâche RUNNING, une réservation active et une commande RUNNING revendiquée par le même Scheduler propriétaire ; toute divergence fait échouer l'inventaire.
14. L'inventaire des tentatives actives est borné, en lecture seule et groupé dans un SELECT indépendant du nombre de candidates. Il ne relance rien, ne clôt rien et ne libère aucune ressource.
15. Une frontière provider `unknown`, une échéance dépassée ou un timeout ne prouvent jamais que l'exécution externe est fermée.

16. Interroger le propriétaire d'une tentative retrouvée uniquement via le closer déjà injecté ; ne créer aucun registre ou canal parallèle.
17. Corréler tout retour à la tentative, au provider et à la frontière d'exécution SQL. Les états admis sont active, closed et unknown.
18. N'accepter closed que si le provider fournit une référence et un digest de preuve durable. Active, unknown, absence de méthode et échéance dépassée ne prouvent jamais la fermeture.
19. La réconciliation provider reste en lecture seule ; aucune tâche, tentative ou réservation ne change avant une décision et une transaction SQL atomique dédiées.

20. À la première réhydratation du snapshot, interroger les tentatives RUNNING de la seule commande active avant toute planification ; conserver ce scan borné en une lecture pour le cycle actif.
21. Seul un retour CLOSED corrélé à la tentative, au provider et à une frontière connue, muni d'une preuve durable, autorise le commit de réconciliation. ACTIVE, UNKNOWN, frontière unknown, échéance ou timeout ne libèrent rien.
22. Persister la reprise confirmée comme tentative terminale interrupted et tâche non terminale interrupted, sans résultat ni échec métier. Ne jamais promouvoir automatiquement cet état en READY.
23. Persister transition, preuve provider, reçu de clôture et libération de réservation dans la même transaction SQL ; ne fabriquer aucun execution_ref après redémarrage.
24. Le rejeu exact restitue le même reçu sans seconde libération. Après une ou plusieurs réconciliations commitée(s), recharger une seule fois le snapshot durable avant la planification.

25. Réutiliser l'inventaire SQL de reprise en mémoire pendant le cycle actif de la commande ; conserver les candidates ACTIVE/UNKNOWN pour interroger le provider sans SELECT répété. Invalider ensemble snapshot et inventaire à l'arrêt, à l'erreur ou au changement de commande.

26. Le scan filtré et le commit de reprise doivent traverser le PostgreSqlCellClient et le CELL_MESSAGE PostgreSQL existants ; le composant délègue à la transaction SQL unique. Ne jamais injecter une connexion DB-API au runner ni créer un worker, une connexion, un EventBus ou un store parallèle.

27. Pour une tentative `in_process`, persister dans le reçu de lancement SQL l'identité Linux du processus Scheduler (boot ID, PID, `starttime`) et l'inclure dans son digest immuable. Le scan joint ces valeurs sans lecture SQL supplémentaire.
28. Ne transmettre l'identité Scheduler qu'après résolution du binding et uniquement à la frontière `in_process`. Les frontières `local_process` et `remote_service` exigent une preuve de leur propriétaire ; l'identité du processus Scheduler ne prouve pas leur fermeture.
29. Après redémarrage, utiliser l'observation noyau partagée boot ID/PID/`starttime`. Seule une disparition certaine peut produire CLOSED ; une identité absente, une erreur procfs, une permission insuffisante ou une observation ambiguë restent UNKNOWN et ne libèrent rien.
30. Les migrations historiques ajoutent les colonnes avec valeurs vides/zéro. Ne jamais reconstituer une identité passée à partir du PID courant ; les tentatives historiques sans identité restent UNKNOWN.
31. Pour préserver le rejeu, un reçu sans identité conserve le digest et le `transaction_ref` historiques ; les trois champs de processus ne sont ajoutés au digest que lorsqu'une identité complète est présente.
