# Règle 0302 — Gare des spécialistes dans le Scheduler canonique

1. La gare est un composant ordinaire `component:specialist-station` de
   l'unique Scheduler B. Elle n'est ni un Scheduler, ni un EventBus, ni une
   queue, ni un registre parallèle, ni une autorité d'admission.

2. Le `Registry` reste l'unique propriétaire des `ComponentProxy` et de
   `ComponentHierarchy`. Les spécialistes sont des composants enfants de la
   gare au moyen de `ComponentPlacement.parent_component_ref`. Leurs
   identités portables sont exposées par `specialist_ref` et leur rattachement
   par `station_component_ref`. Le roster de la gare est dérivé de cette
   hiérarchie ; ne pas maintenir une seconde liste de spécialistes.

3. Scheduler B initialise et arrête chaque proxy individuellement. La gare
   valide sa composition dans `initialize()`, observe les contextes de ses
   enfants par `ComponentCellAccess` et expose présence, état du proxy et
   disponibilité déclarée. Elle ne construit pas, ne démarre pas et n'arrête
   pas directement les instances spécialistes.

4. Les demandes transitent par une enveloppe immuable
   `SpecialistStationDispatchRequest`. Elle identifie une cible composant
   enfant et transporte sans le réécrire le contrat métier du destinataire.
   La gare refuse toute cible qui n'est pas un spécialiste enfant réel.

5. Le relais utilise exclusivement
   `ComponentCellAccess.request_cell()`. Il conserve les contrôles de
   politique, la corrélation, EventBus, CELL_MESSAGE et memfd du Scheduler.
   Aucun appel direct de méthode ou référence Python vers un spécialiste
   n'est permis.

6. Les producteurs doivent être autorisés explicitement. Dans cette première
   tranche, Git Exchange est le seul producteur autorisé pour le dispatch
   d'intake SDF. Le SDF valide que la requête lui parvient depuis la gare et
   que son origine métier est Git Exchange. Ne pas élargir implicitement
   cette allowlist.

7. La gare ne modifie pas les contrats métier des spécialistes. Le SDF
   conserve son identité d'invocation intake, sa persistance PostgreSQL/CAS,
   ses checkpoints et ses garde-fous pré-admission. Les spécialistes Love
   conservent leurs contrôles d'admission. La disponibilité du proxy ne vaut
   pas disponibilité d'un backend scientifique.

8. Le contexte de gare réutilise les réponses
   `component.context.request` déjà prises en charge par `ComponentProxy`.
   Il distingue l'état du proxy (`proxy_ready`) du contexte de capacité
   métier, qui reste fourni par le spécialiste. Une erreur ou un timeout de
   contexte d'un enfant est rapporté sur cet enfant et ne doit pas faire
   disparaître les autres membres du roster.

9. Les données volumineuses ne sont pas copiées dans l'enveloppe JSON.
   L'invocation SDF conserve les références intake et CAS ; le SDF relit les
   contenus via le composant PostgreSQL et les DataHandle/memfd déjà prévus.
   Si un futur dispatch doit transférer un corps binaire, il doit réutiliser
   explicitement les DataHandle et leur propriété proxy ; aucun nouveau
   transport n'est autorisé.

10. Tests requis : composition racine/enfants, initialisation par le Scheduler,
    découverte du roster depuis la hiérarchie, état/availability des membres,
    relais cellulaire corrélé, rejet d'une cible extérieure, refus d'un
    producteur non autorisé, et préservation de l'absence d'admission SDF.
    Les tests de station ne prouvent pas le gateway génératif ni les providers
    scientifiques réels.

Revue des règles :
- `code_rule_review: done`
- `code_rule_update_required: false`
- `code_rule_reason: les frontières et mécanismes nécessaires existent déjà ;
  cette règle fixe leur composition et interdit les doublons.`
- `live_path_status: transition`
- `live_path_uses_real_backend: n/a`
- `context_contract_version: missipy.specialist.station_context.v1`
- `context_contract_changed: true`
