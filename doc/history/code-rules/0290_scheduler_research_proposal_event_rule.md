# Règle 0290 — Séparer proposition de recherche et requête de route ControlProxy

1. `EventType.SCHEDULER_ROUTE_REQUEST` est réservé au handshake ControlProxy déjà autorisé. Son payload suit le contrat `SchedulerRouteRequest` ; il ne transporte jamais une enveloppe Copilot.
2. Une proposition GitExchange non autoritative est notifiée au Scheduler canonique par `EventType.SCHEDULER_RESEARCH_PROPOSAL`, après validation du lineage GitHub et persistance PostgreSQL du snapshot immuable.
3. Les références du projet, snapshot et révision PostgreSQL sont obligatoires et atomiques. Le contenu métier complet reste dans SQL ; l'événement ne transporte que les références, digests, identités Git et cycle.
4. Le payload exige `proposal_only=true`, `execution_authorized=false` et `approval_state=proposed`. Le handler Scheduler vérifie le schéma, le rôle/source, la corrélation, les références, la provenance et les flags.
5. Le handler enregistre un reçu en mémoire avec rejeu idempotent et rejet des conflits. Cette réception ne crée pas de tâche, n'admet aucune ressource, ne réserve aucun budget et ne lance aucun spécialiste.
6. La qualification, la décision d'admission, la création des tâches et leur exécution demeurent exclusivement sous l'autorité des mécanismes existants du Scheduler B.
7. Ne pas modifier `Scheduler.run()`, créer un second Scheduler, un Dispatcher, un bus ou un store parallèle pour réaliser cette séparation. Étendre uniquement le contrat EventType et le handler possédé par le Scheduler.
8. Les tests doivent couvrir le chemin EventBus/Dispatcher réel, le rejet des propositions sans références SQL, le rejeu, les collisions, et l'absence d'effet d'admission ou d'exécution.
