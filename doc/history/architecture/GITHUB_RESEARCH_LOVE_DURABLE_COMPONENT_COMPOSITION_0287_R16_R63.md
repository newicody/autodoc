# Composition durable des composants OpenRC — 0287 r16-r63

> Conception historique r16-r63. La fabrique de fournisseurs métier ne reçoit
> plus la fondation, la frontière PostgreSQL ou le noyau d'exécution. Depuis
> r16-r68, elle reçoit le même PostgreSqlCellClient que le runtime et les ports
> explicites Scheduler/Qdrant/OpenVINO. La règle actuelle est dans
> 0287_r16_r68_postgresql_cell_scheduler_transactions_rule.md.

Cette unité raccorde réellement le store d'observation PostgreSQL construit
par r16-r62 à la fabrique durable r16-r61. La même connexion possédée par la
fondation est réutilisée et aucune seconde autorité SQL n'est ouverte.

Les six composants d'exécution restants sont fournis ensemble : store de
continuation, step runner, première visite, pipeline groupé, étapes aval et
publication/clôture. Leur fabrique historique recevait la fondation, la frontière PostgreSQL et le
port partagé. Ce passage de ports bruts est désormais retiré et interdit par
r16-r68 : le client cellulaire et les ports de composants explicites sont les
seules dépendances SQL accessibles à cette fabrique.

Le Scheduler canonique unique reste l'orchestrateur. PostgreSQL reste
l'autorité durable, Qdrant reste projection et rappel, OpenVINO E5 conserve
la dimension 384 et OpenRC possède uniquement le processus.

Aucun stockage interne JSON et aucune file JSONL ne sont introduits. Le
service échoue fermé tant que la fabrique d'exécution concrète n'est pas
explicitement installée.
