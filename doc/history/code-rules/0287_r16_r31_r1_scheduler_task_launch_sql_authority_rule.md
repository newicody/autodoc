# Règle r16-r31-r1 — commit SQL d’un lancement Scheduler

1. Réutiliser la connexion DB-API possédée par le binding PostgreSQL local.
2. Refuser l’autocommit et ouvrir aucun pilote dans l’adaptateur.
3. Exiger une commande `claimed` ou déjà `running`, possédée par le même Scheduler.
4. Comparer les versions et digests avant toute mutation durable.
5. Enregistrer budget, ressources, tâche, tentative, transition et commande dans une transaction atomique.
6. Rollbacker toutes les écritures au moindre conflit.
7. Rendre le rejeu exact idempotent par le reçu transactionnel immuable.
8. Stocker les objets dans des tables relationnelles normalisées, sans JSON ni JSONL.
9. Ne pas instancier ou exécuter de handler.
10. Ne pas appeler le Dispatcher, l’EventBus, un laboratoire ou Qdrant.
11. Ne créer aucun Scheduler, manager, registre global ou boucle autonome.
12. VisPy reste observation-only ; les traces seront projetées dans une unité ultérieure.
13. Pour lire les entrées d'admission, regrouper l'état de claim de la commande,
    son budget configuré et sa consommation persistée dans une seule lecture SQL.
    Lire l'inventaire dans une lecture distincte et bornée, afin de ne pas
    multiplier les lignes de commande par le nombre de ressources.
14. Ne pas mettre en cache le budget consommé ni les réservations entre les ticks :
    le snapshot d'admission est une photographie fraîche. Le commit de lancement
    revalide toujours budget, versions et disponibilités dans sa transaction.

15. Dans le commit de lancement, lire les limites du budget et l'état consommé
    dans une seule jointure, sans perdre la création initiale à zéro ni la
    comparaison de version/consommation.
16. Charger les ressources de la réservation dans une seule lecture
    déterministe, ordonnée par `resource_ref` et verrouillée avec `FOR UPDATE`
    sur PostgreSQL. Conserver un UPDATE conditionnel et un contrôle de
    rowcount par ressource, ainsi que l'ordinal contractuel des exigences.
    Protéger par comptage le plafond de cinq SELECT pour un lancement inédit.

