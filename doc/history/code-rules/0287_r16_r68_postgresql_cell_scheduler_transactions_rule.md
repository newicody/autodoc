# Code Rule 0287 r16-r68 — transactions Scheduler par PostgreSQL cellulaire

- Conserver un Scheduler B unique, son Dispatcher, son EventBus et son transport CELL_MESSAGE existant.
- Le composant PostgreSQL est seul propriétaire des stores et transactions d'autorité Scheduler pour les commandes, la continuation, le lancement et la clôture ; il conserve la connexion DB-API. Le binding installé ne retourne jamais son store SQL brut : il retourne la même instance PostgreSqlCellClient comme port de claim et de continuation.
- Exception de périmètre explicitement conservée : le store append-only des observations temporelles utilise encore le LovePostgreSqlSharedAdapterPort sur la même connexion ; c'est une projection de télémétrie bufferisée, pas une autorité de cycle de vie et pas un port transmis au handler. Ne pas prétendre que r16-r68 a déplacé cette écriture vers CELL_MESSAGE.
- Exposer uniquement les opérations allowlistées : claim/resume, lecture snapshot, commit promotion, commit lancement et commit clôture.
- Utiliser des requêtes compactes, typées et versionnées ; refuser les blocs de données pour ces commandes de contrôle.
- Écrire des encodeurs/décodeurs explicites par contrat Scheduler. Ne pas introduire de sérialiseur générique de dataclasses ou de modèles.
- Garder plan complet, objets handler, lease, notices EventBus et résultat métier arbitraire hors des requêtes cellulaires.
- Réutiliser le binding, la connexion, les transactions et le worker SQL protégé contre l'annulation déjà possédés par le composant.
- Le runtime, la continuation, le lancement et la clôture attendent leurs ports cellulaires asynchrones ; les interfaces synchrones historiques peuvent rester utilisables là où elles sont encore nécessaires.
- Ne pas transmettre foundation, authority_store ou postgresql_adapter_port à la fabrique du runner.
- Refuser tout port de continuation fourni qui n'est pas l'instance exacte de foundation.postgresql_client.
- Ne pas réintroduire AUTODOC_GITHUB_RESEARCH_POSTGRESQL_CONTINUATION_STORE_FACTORY : le binding construit déjà le store, aucune fabrique ni instance supplémentaire n'est requise.
- Le claim reprend une commande active du même Scheduler avant de réclamer une commande pending.
- La clôture recherche le reçu existant par tentative, valide l'identité et le digest sémantique, puis restitue le released_at durable ; aucun double insert ou double release au rejeu.
- Le lancement conserve son rejeu exact ; ne pas assimiler ce mécanisme à une reprise après arrêt d'une tâche RUNNING.
- Ne jamais relancer aveuglément une tentative RUNNING. La récupération des tentatives orphelines est une unité distincte, sous autorité du Scheduler et transaction PostgreSQL.
- Ne créer aucun Scheduler, bus, queue, orchestrateur, client/manager transactionnel, connexion, worker, thread ou processus supplémentaire.
- Mettre à jour roadmap, architecture et tests avec chaque évolution de cette frontière.
