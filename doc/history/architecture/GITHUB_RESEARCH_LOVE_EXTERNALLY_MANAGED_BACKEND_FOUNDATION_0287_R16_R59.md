# Fondation installée du runtime externally-managed — 0287 r16 r59

## But

Ouvrir une seule fois les ressources installées PostgreSQL, OpenVINO E5 et
Qdrant hybride autour du Scheduler B déjà construit par
build_autonomous_scheduler().

La fondation ne possède plus de constructeur de noyau. Elle reçoit le
Scheduler canonique et réutilise exactement son Dispatcher, son EventBus, sa
PriorityQueue et sa Registry. Elle n'ouvre aucune seconde pile Scheduler.

Cette unité ne prétend pas encore fournir les quatre fournisseurs de
réhydratation ni le store durable de continuation. Ceux-ci restent assemblés
dans les unités de composition durable suivantes.

## Autorités et cycle de vie

- OpenRC possède le processus.
- Scheduler B est le Scheduler canonique unique du processus et reste
  l'unique autorité d'orchestration.
- PostgreSQL reste l'autorité durable des commandes, graphes, analyses et preuves.
- Qdrant reste une projection et une surface de rappel par références.
- OpenVINO E5 fournit les embeddings réels en dimension 384.
- ControlFS et /dev/shm restent le plan de données rapide.

La fondation ouvre le binding PostgreSQL et ses transactions sur une seule
connexion. Elle enregistre ensuite LovePostgreSqlAuthorityComponent dans la
Registry du Scheduler injecté, via le ComponentProxy existant, avant le
démarrage de Scheduler.run(). Le composant reste propriétaire du binding et
le ferme à sa finalisation. Le callback de fermeture du bundle reste
idempotent pour couvrir aussi les échecs de composition avant démarrage.

La composition échoue si le Scheduler est déjà démarré, si l'identité du
Dispatcher/EventBus diverge ou si une autorité PostgreSQL est déjà enregistrée.
Le lanceur Love construit désormais Scheduler B par build_autonomous_scheduler()
et transmet cette instance à la fabrique de composition.

## Frontière d'effets

Les portes Qdrant restent explicites. Le processus possède une référence de
politique de service policy:* ; elle autorise les adaptateurs installés mais ne
remplace jamais les décisions typées attachées aux commandes métier.

Les adaptateurs Qdrant et OpenVINO sont toujours ouverts comme ressources
installées par cette fondation ; ils ne sont pas encore des composants
cellulaires autonomes enregistrés dans Scheduler B. Leur raccord CELL_MESSAGE
et DataHandle/memfd reste à terminer dans l'étape 5.4. Cette fondation ne doit
pas être présentée comme une preuve de ce raccordement.

## Sérialisation

Aucune file JSONL et aucun stockage interne JSON ne sont ajoutés. Les mappings
ne sont que des reçus de frontière. PostgreSQL conserve les objets métier et
les transitions durables sous forme relationnelle.

## Suite

L'unité suivante fournit les ports durables des dix handlers et la
réhydratation des tâches READY autour du même Scheduler B. Le tick borné reste
un cycle applicatif séparé de Scheduler.run() à intégrer ; cette tranche ne
déclare donc pas encore le runtime Love entièrement unifié. Le service OpenRC
reste non activé avant un --check réel réussi et les validations cellulaires
de bout en bout.
