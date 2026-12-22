# Règle 0287 r16-r63 — composition durable OpenRC

> Règle historique r16-r63. L'injection de la fondation ou du port DB-API dans
> les fournisseurs métier est supplantée par la règle r16-r68 : même
> PostgreSqlCellClient, et ports Scheduler/Qdrant/OpenVINO explicitement
> sélectionnés.

- Réutiliser exactement la frontière PostgreSQL r16-r62.
- Exiger que le port partagé soit le même objet que celui de la fondation.
- Construire le store d'observation sur la connexion déjà possédée.
- Injecter ensemble continuation, step runner et quatre providers typés.
- Ne pas reproduire l'ancienne injection de la fondation, de la frontière ou du port SQL dans leur fabrique ; appliquer la frontière cellulaire r16-r68.
- Ne créer aucun Scheduler, Dispatcher, EventBus ou backend supplémentaire.
- Conserver PostgreSQL comme autorité durable et Qdrant comme projection/rappel.
- Interdire tout stockage interne JSON et toute file JSONL.
- Échouer fermé sans fabrique d'exécution explicitement configurée.
