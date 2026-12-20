# Code Rule 0291 — contexte opérationnel des composants par EventBus

- Un composant est propriétaire de son contexte opérationnel courant : état,
  activité, charge, disponibilité, capacités, besoins, tâches et fraîcheur.
- Le composant conserve ses faits vivants localement et publie les changements
  significatifs sur l'EventBus canonique. Il répond à une demande de snapshot
  au démarrage ou lors d'une réconciliation.
- Le Scheduler maintient une vue opérationnelle dérivée en mémoire. Il ne
  devient pas propriétaire de l'état interne des composants.
- Utiliser l'EventBus et les contrats cellulaires existants (CELL_MESSAGE,
  ComponentProxy, corrélation, inbox, DataHandle/memfd). Ne créer aucun second
  bus, queue, registre, manager, worker ou connexion.
- Les messages d'état doivent porter une identité de producteur, une révision
  monotone d'état, un horodatage, une fraîcheur et une provenance. Ne pas
  confondre la révision d'une instance avec la version du schéma.
- Les informations inconnues ou périmées restent explicitement inconnues ou
  périmées. Une absence de message n'est pas une preuve de disponibilité.
- Ne pas utiliser PostgreSQL pour découvrir à chaque tick l'état courant,
  l'activité, la charge ou la disponibilité des composants. Ces informations
  viennent du propriétaire par EventBus ou par demande cellulaire.
- PostgreSQL reste l'autorité des faits durables, résultats, budgets consommés,
  réservations confirmées et reçus. Toute consommation de budget, réservation
  ou transition durable nécessaire à la reprise garde sa validation atomique.
- Le Scheduler peut utiliser une photographie mémoire pour planifier, mais
  une mise à jour EventBus ne remplace jamais la validation SQL du lancement.
- Réduire les relectures complètes du graphe entre les cycles ; réhydrater au
  démarrage/reprise et réconcilier uniquement lorsqu'une incohérence est
  détectée ou qu'un contrat l'exige.
- Conserver les commits et protections de concurrence. Ne pas supprimer
  load_snapshot, commit_promotion, commit_launch ou commit_outcome avant
  d'avoir prouvé qu'une autre frontière garantit durabilité, idempotence,
  reprise et atomicité.
- scan_running_attempts reste un mécanisme de récupération explicite ; ne
  pas l'utiliser comme polling de l'état normal sans justification.
- Les messages d'observation à Cell Lens restent passifs ; ne pas les
  présenter comme un flux métier d'état entre composants.
- Distinguer strictement l'état constaté du raccordement cible : les producteurs
  qui répondent aujourd'hui à la demande ne doivent pas être décrits comme
  diffusant déjà automatiquement leurs états.
- Mettre à jour cette règle, le contrat d'adaptabilité, la roadmap et les tests
  lors de chaque tranche de raccordement.
