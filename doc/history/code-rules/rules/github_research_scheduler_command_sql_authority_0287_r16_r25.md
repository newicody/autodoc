# Règle r16-r25 — commande Scheduler typée et autorité PostgreSQL

1. Manipuler une `GitHubResearchSchedulerCommand` dans le code métier, jamais un
   dictionnaire comme autorité interne.
2. Réserver JSON aux frontières GitHub et aux rapports temporaires.
3. Persister chaque sous-contrat dans des tables relationnelles normalisées ;
   interdire les colonnes JSON d'autorité.
4. Réutiliser la connexion de `LovePostgreSqlAuthorityBinding` ; ne pas ouvrir un
   second runtime, Scheduler, bus ou service.
5. Insérer le graphe de commande dans une transaction unique et rollbacker toute
   insertion partielle.
6. Accepter un rejeu exact sans duplication et refuser toute collision immuable.
7. Initialiser la commande à l'état `pending` sans la réclamer ni l'exécuter.
8. Conserver le Dispatcher hors de cette frontière ; il ne devient jamais une
   autorité d'orchestration.
9. Réserver `initialize_schema()` à l'installation explicite
   `install_love_postgresql_schema()`. L'ouverture runtime vérifie le schéma
   existant et ne lance aucune création DDL.

9. Le chemin runtime `claim_or_resume_active()` ne reconstruit que la
   référence nécessaire à son appelant : une lecture de la commande active,
   ou cette lecture suivie du CTE atomique de claim. Il ne relit pas le payload
   et l'état complets si seul `command_ref` est retourné.
10. Conserver `claim_next_pending()` et `get_command()` pour les appelants qui
    demandent réellement une commande typée ; ne pas déplacer leur reconstruction
    vers une mémoire/cache partagé. Le claim garde son UPDATE conditionnel,
    `FOR UPDATE SKIP LOCKED` PostgreSQL et `RETURNING`.

11. Réhydrater une commande typée en trois lectures SQL bornées : une jointure
    des relations obligatoires à cardinalité un, puis les références de contexte
    et les preuves ordonnées. Toute relation obligatoire absente doit faire
    échouer la reconstruction ; le claim runtime par référence ne doit pas
    déclencher cette hydratation.
12. Le claim typé conserve une lecture distincte de l'état durable et la
    transition atomique de claim. Protéger par comptage les coûts de trois
    SELECT pour `get_command()` et cinq pour `claim_next_pending()`.

