# Règle 0311 — remise durable du rapport SDF à Scheduler B

## Périmètre

Le SDF remet son résultat scientifique pré-admission au Scheduler B après que
le checkpoint terminal a été committé et relu exactement depuis le composant
PostgreSQL existant. Cette remise ne crée aucune tâche ou graphe exécutable et
ne constitue aucune admission.

## Contrat de notification

1. Le composant racine `component:sdf-research-specialist` émet
   `EventType.SDF_RESEARCH_REPORT` via la façade d'événements du
   `ComponentCellAccess` déjà lié à son `ComponentProxy`. La destination est
   exclusivement `scheduler`, le destinataire est corrélé par
   `submission_ref`, et la réponse est attendue sur le `Request.reply`
   existant. Aucun appel Python direct au Scheduler ou à un autre composant
   n'est admis.
2. Le payload `missipy.scheduler.sdf_research_report_submission.v1` ne
   transporte que des références et identités immuables : invocation,
   run intake, intake/révision, work package, demande humaine et digest,
   proposition source, scientifique, rapport et checkpoint terminal.
   L'orientation Copilot reste une filiation/hint et ne confère aucune
   autorité. Le digest canonique et la corrélation sont vérifiés.
3. Les flags `proposal_only=true`, `execution_authorized=false` et
   `scheduler_admission_granted=false` sont obligatoires. Tout payload
   incomplet, inconnu, non canonique ou portant une autorisation est rejeté.

## Vérification par Scheduler B

4. Le handler appartient au Scheduler B canonique. Il exige l'identité source
   du composant SDF et vérifie que son ComponentProxy exact est enregistré
   dans le Registry canonique et à l'état `RUNNING`. Il relit ensuite par
   `PostgreSqlCellClient` le checkpoint le plus récent du run et contrôle sa
   séquence, sa référence et son état `finished`.
5. Le rapport est reconstruit par une fonction pure à partir du checkpoint
   SQL réhydraté. La fonction revérifie l'algorithme, le contenu, les
   références, la frontière de Pareto et le digest déterministe du rapport ;
   elle ne rappelle aucun LLM/provider et n'accède à aucun store.
6. Scheduler relit ensuite l'invocation SDF dans PostgreSQL et compare
   exactement intake, révision, work package, Issue humaine et digest,
   proposition source, scientifique, horodatage racine et artefact sujet.
   Le payload reçu doit être identique à la soumission reconstruite depuis ces
   données durables. Le SDF n'est pas cru sur parole.

## Reçu durable et rejeu

7. Après vérification, Scheduler écrit un reçu immuable dans l'autorité
   PostgreSQL existante avec les seules opérations génériques
   `context.object` et `context.revision`. La révision append-only est
   enfant de la révision du checkpoint terminal et conserve l'ensemble des
   références/preuves. Un bundle readback exact vérifie objet, digest,
   memberships et lignée.
8. Le même événement ou une réponse perdue doit retourner le même reçu avec
   statut `replay`. Toute collision de référence ou divergence de contenu
   échoue fermement. Une écriture partielle objet/révision est réconciliée
   par les mêmes références immuables ; aucun objet existant n'est modifié.
9. Le SDF n'enregistre le statut d'invocation `completed` qu'après réception
   de l'accusé Scheduler exact. Si la remise échoue après checkpoint terminal,
   le run scientifique est conservé ; le rejeu recharge le checkpoint terminé
   et renvoie la même soumission sans répéter les consultations ou appels LLM.

## Limites d'autorité

10. L'accusé signifie uniquement « rapport lu, vérifié et conservé ». Il ne
    sélectionne pas de candidat, ne crée aucun `ResearchSpecialistPlanBinding`,
    graphe ou tâche, ne promeut pas READY, ne réserve pas de ressource et ne
    lance aucun spécialiste. Ces décisions appartiennent exclusivement à
    Scheduler B dans les étapes ultérieures.
11. Ce handler d'événement Scheduler n'est pas un onzième handler du bootstrap
    groupé invariant à dix handlers. Ne pas modifier `HANDLER_TYPES`,
    `handler_admission.enabled=false`, le catalogue de commandes ni les
    politiques de ressources pour cette remise.
12. Réutiliser les ComponentProxy, EventBus, Event, Request, DataHandle,
    `PostgreSqlCellClient` et les opérations SQL cellulaires existants.
    Aucun Scheduler, EventBus, Dispatcher, queue, worker, manager, connexion,
    store ou boucle d'exécution parallèle n'est autorisé.

## Preuves attendues

Les tests doivent couvrir la reconstruction exacte depuis checkpoint terminé,
la correspondance avec l'invocation SQL, le rejet des flags d'autorisation,
la réception par le Dispatcher Scheduler B, le reçu PostgreSQL/readback,
le rejeu idempotent et l'absence explicite de graphe, admission ou exécution.
Les tests unitaires ne prouvent pas à eux seuls le déploiement OpenRC.
