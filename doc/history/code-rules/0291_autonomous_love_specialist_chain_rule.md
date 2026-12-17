# Règle 0291 — Chaîne cellulaire des deux spécialistes Love

1. Les deux spécialistes Love sont des composants adressés distinctement dans la composition canonique `build_autonomous_scheduler`; ils utilisent les `ComponentProxy`, `CELL_MESSAGE`, EventBus et DataHandle/memfd existants.
2. Le premier composant exécute uniquement la première visite réhydratée par son appelant. Le second reçoit une continuation dont la tâche et la visite ont été préparées par le moteur métier, mais dont la soumission et l'admission relèvent du Scheduler.
3. En production, le résultat de première visite doit être relu/validé par le Scheduler depuis l'autorité durable avant d'être remis au second composant. Le composant de seconde visite recalcule l'analyse et l'artefact source déterministes, puis vérifie leurs références contre le contrat `SpecialistTaskRequest`. Un test du relais en mémoire ne constitue pas cette preuve SQL.
4. Le corps d'étude et le résultat source sont transportés comme bloc de données memfd distinct de l'enveloppe de contrôle. Taille, schéma, digest et identités de visite/tâche sont vérifiés avant traitement.
5. Les composants n'accèdent pas directement à PostgreSQL ou Qdrant, ne créent pas de tâche, n'admettent pas de budget, n'effectuent pas de persistance et ne lancent pas de synthèse globale.
6. Le resolver collaboratif en mémoire est limité à une invocation et reconstruit uniquement la vue nécessaire depuis les données fournies par le Scheduler. Il n'est ni autorité ni cache durable.
7. Le Scheduler reste responsable de l'admission atomique des deux visites, de la corrélation, de l'idempotence, de l'annulation, de la persistance SQL et de la remise du résultat réhydraté à la visite suivante.
8. Ne pas créer de bus, de proxy, de registry, de Scheduler, de resolver persistant ou de manager supplémentaires pour ce raccord.
9. Les tests doivent couvrir le parcours des deux composants par Scheduler B, le contrôle d'intégrité memfd, le rejeu/échec de continuation, et la séparation entre analyse spécialisée, admission et persistance.
