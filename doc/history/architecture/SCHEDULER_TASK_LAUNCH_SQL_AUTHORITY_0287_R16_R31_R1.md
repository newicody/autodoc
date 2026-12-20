# Autorité SQL transactionnelle des lancements — 0287 r16-r31-r1

Cette unité implémente le port `SchedulerTaskLaunchTransaction` avec la connexion DB-API déjà possédée par le binding PostgreSQL local. Elle n’ouvre aucun pilote
et refuse une connexion en `autocommit`.

La transaction atomique vérifie puis enregistre ensemble :

```text
commande déjà claimed par le Scheduler canonique
+ version de tâche ready
+ consommation du budget de commande
+ disponibilité réelle des ressources
+ réservation durable
+ tâche running
+ tentative running
+ transition ready → running
+ reçu transactionnel immuable
```

Une divergence de version, une ressource devenue indisponible ou un propriétaire
de claim différent provoque un rollback complet. Un rejeu strictement identique
retourne le même reçu sans nouvelle consommation de budget ou de ressource.

PostgreSQL reste l’autorité durable. Le stockage est relationnel et normalisé :
aucune colonne JSON, aucune file JSONL et aucun fichier interne ne porte
l’autorité. Le Scheduler reste l’autorité d’orchestration ; aucun handler n’est
instancié ou exécuté. Le Dispatcher n’est pas appelé. EventBus,
PassiveSupervisor et VisPy restent observation-only.

L’inventaire SQL de ressources est une photographie autoritative utilisée pour
la comparaison transactionnelle. Le helper d’amorçage ne constitue ni un
ResourceManager ni une nouvelle boucle d’orchestration.

## Lecture bornée des entrées d'admission

L'arbitrage de l'ensemble des tâches READY utilise un seul échange cellulaire
`scheduler.task.admission.inputs.read` pour le tick. Dans cette opération,
l'état de claim de la commande, le budget configuré et le budget déjà consommé
sont chargés par une jointure SQL unique. L'inventaire des ressources est lu
dans une seconde requête bornée à 257 lignes (256 autorisées, une ligne
supplémentaire servant à détecter le dépassement).

Cette photographie reste volontairement fraîche à chaque arbitrage : les
consommations de budget et les réservations changent avec les lancements.
Aucun cache inter-ticks n'est appliqué à ces valeurs. Le commit de lancement
revalide leur état dans sa transaction atomique avant toute consommation ou
réservation durable.

