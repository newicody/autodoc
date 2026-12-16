# Règle 0287 r16 r59 — fondation backend externally-managed

1. Scheduler B est le Scheduler canonique unique du processus. La fondation
   le reçoit et le réutilise après sa construction par build_autonomous_scheduler ;
   elle ne construit aucun Scheduler.
2. Le Dispatcher, l'EventBus, la PriorityQueue et la Registry sont ceux du
   Scheduler injecté ; leur identité doit être vérifiée.
3. La fondation ouvre les ressources backend installées, puis enregistre
   l'autorité PostgreSQL dans la Registry canonique via ComponentProxy avant
   Scheduler.run().
4. Une autorité PostgreSQL déjà enregistrée provoque un échec fermé ; aucune
   seconde connexion/autorité n'est silencieusement ajoutée.
5. PostgreSQL reste l'autorité durable et fournit les transactions internes
   au binding possédé par son composant.
6. Qdrant reste une projection et un rappel par références, jamais une autorité.
7. OpenVINO E5 reste réel, local, explicite et dimensionné à 384.
8. Les effets Qdrant exigent des portes d'environnement explicites.
9. Aucun second Dispatcher, EventBus, queue, Registry, thread, daemon ou
   subprocess n'est créé.
10. Aucune file JSONL et aucun stockage interne JSON ne sont autorisés.
11. OpenRC possède uniquement le cycle de vie du processus et les fermetures.
12. Les fournisseurs des dix handlers restent une unité distincte et typée.

Qdrant et OpenVINO sont encore ouverts comme ressources/adaptateurs dans cette
fondation ; leur conversion en composants cellulaires et leur enregistrement
dans Scheduler B restent une étape ultérieure. Leur présence ici ne vaut pas
preuve de raccord CELL_MESSAGE/memfd.
