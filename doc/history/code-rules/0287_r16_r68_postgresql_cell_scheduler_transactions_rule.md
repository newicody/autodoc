# Code Rule 0287 r16-r68 — transactions Scheduler par PostgreSQL cellulaire

- Conserver un Scheduler B unique, son Dispatcher, son EventBus et son transport CELL_MESSAGE existant.
- Le composant PostgreSQL est seul propriétaire des stores et transactions d'autorité Scheduler pour les commandes, la continuation, le lancement et la clôture ; il conserve la connexion DB-API. Le binding installé ne retourne jamais son store SQL brut : il retourne la même instance PostgreSqlCellClient comme port de claim et de continuation.
- Exception de périmètre explicitement conservée : le store append-only des observations temporelles utilise encore le LovePostgreSqlSharedAdapterPort sur la même connexion ; c'est une projection de télémétrie bufferisée, pas une autorité de cycle de vie et pas un port transmis au handler. Ne pas prétendre que r16-r68 a déplacé cette écriture vers CELL_MESSAGE.
- Exposer uniquement les opérations allowlistées : claim/resume, lecture snapshot, commit promotion, commit lancement, commit clôture, scan de récupération borné et commit de réconciliation provider.
- Utiliser des requêtes compactes, typées et versionnées ; refuser les blocs de données pour ces commandes de contrôle.
- Écrire des encodeurs/décodeurs explicites par contrat Scheduler. Ne pas introduire de sérialiseur générique de dataclasses ou de modèles.
- Garder plan complet, objets handler, lease, notices EventBus et résultat métier arbitraire hors des requêtes cellulaires.
- Réutiliser le binding, la connexion, les transactions et le worker SQL protégé contre l'annulation déjà possédés par le composant.
- Fermer explicitement chaque transaction DB-API de lecture sur la connexion partagée : commit après lecture/rejeu accepté, rollback sur collision ou erreur. Pour la promotion, garder la lecture de version dans la transaction d'écriture via le helper interne sans commit intermédiaire.
- Le runtime, la continuation, le lancement et la clôture attendent leurs ports cellulaires asynchrones ; les interfaces synchrones historiques peuvent rester utilisables là où elles sont encore nécessaires.
- Le port de continuation du cycle expose seulement load_snapshot et commit_promotion ; ne pas exiger put_initial_graph du client de runtime, car l'initialisation n'est pas un acte du cycle.
- Ne pas transmettre foundation, authority_store ou postgresql_adapter_port à la fabrique du runner.
- Ne pas transmettre foundation, postgresql_boundary, postgresql_execution_core ou postgresql_adapter_port à la fabrique des fournisseurs métier ; exposer le PostgreSqlCellClient et les ports explicites des autres composants nécessaires.
- Refuser tout port de continuation fourni qui n'est pas l'instance exacte de foundation.postgresql_client.
- Ne pas réintroduire AUTODOC_GITHUB_RESEARCH_POSTGRESQL_CONTINUATION_STORE_FACTORY : le binding construit déjà le store, aucune fabrique ni instance supplémentaire n'est requise.
- Le claim reprend une commande active du même Scheduler avant de réclamer une commande pending.
- La clôture recherche le reçu existant par tentative, valide l'identité et le digest sémantique, puis restitue le released_at durable ; aucun double insert ou double release au rejeu.
- Le lancement conserve son rejeu exact ; ne pas assimiler ce mécanisme à une reprise après arrêt d'une tâche RUNNING.
- Le binding résolu est la source de `provider_ref` et `execution_boundary` ; ces valeurs entrent dans l'identité immuable de la tentative et sont comparées puis persistées dans la même transaction SQL atomique que tâche, budget et réservation.
- Une référence de provider est distincte de la référence du laboratoire. Pour `local_process` et `remote_service`, elle est obligatoire ; un reçu métier doit confirmer l'identité déclarée avant acceptation.
- Les lignes historiques sans identité de provider sont migrées en `execution_boundary='unknown'`. Ne jamais les convertir arbitrairement en `in_process` ni s'en servir comme preuve de fermeture.
- Ne jamais relancer aveuglément une tentative RUNNING. La récupération des tentatives orphelines est une unité distincte, sous autorité du Scheduler et transaction PostgreSQL.
- Ne créer aucun Scheduler, bus, queue, orchestrateur, client/manager transactionnel, connexion, worker, thread ou processus supplémentaire.
- Mettre à jour roadmap, architecture et tests avec chaque évolution de cette frontière.


## Migration du schéma de lancement r16-r31-r2

L'ajout des colonnes `provider_ref` et `execution_boundary` à `scheduler_task_attempts` est appliqué par `DbApiSchedulerTaskLaunchTransaction.initialize_schema()`, appelé dans le parcours explicite `install_love_postgresql_schema()`. L'ouverture normale du binding ne doit pas effectuer de DDL. Tout test d'intégration live qui exerce ce schéma sur une base installée antérieurement doit appeler l'installateur idempotent avant `open_love_postgresql_authority()` ; ne pas contourner la migration par un SQL ad hoc dans le test.


## Durée des transactions sur la connexion partagée

- Chaque opération cellulaire DB-API doit terminer sa transaction avant que le composant rende la connexion partagée à la requête suivante.
- Une connexion applicative ne doit pas rester `idle in transaction` entre deux messages ; vérifier `pg_stat_activity` après le redémarrage normal du processus qui la possède.
- Avec `auto_commit=True`, toute lecture publique et tout rejeu idempotent terminent par commit ; toute collision ou erreur survenue après le début d'une lecture termine par rollback.
- Une lecture de bundle cohérente garde ses SELECT dans une seule transaction et committe à la sortie ; elle ne délègue pas à des méthodes publiques qui committent chacune séparément.
- Les chemins `auto_commit=False` conservent explicitement la propriété transactionnelle de leur appelant.
- Ne pas utiliser `idle_in_transaction_session_timeout` comme substitut au cycle transactionnel applicatif.

## Reçu durable de fermeture provider

- Le composant PostgreSQL conserve le reçu typé `SchedulerHandlerCloseReceipt` dans `scheduler_handler_execution_closure_receipts`, dans la même transaction que l'issue terminale et le commit Scheduler.
- Le reçu lie l'identité provider, la frontière d'exécution, la tentative, l'exécution, le résultat de fermeture et, pour une fermeture externe réussie, la référence et le digest de preuve provider.
- Le digest du commit lie tous les champs du reçu. Le readback/rejeu compare le reçu complet et vérifie son digest ; la seule valeur `close_succeeded` ne suffit pas.
- Une fermeture non confirmée persiste l'issue sans libérer la réservation ni le compteur de ressource ; le reçu d'échec est lui aussi conservé.
- Un ancien commit terminal sans ligne de reçu durable ne constitue pas une preuve de fermeture. Son rejeu est refusé sans mutation ; aucune preuve provider manquante n'est reconstruite ou inférée.
- Le client cellulaire transmet le reçu au composant PostgreSQL par le schéma versionné `missipy.scheduler.handler_execution_commit_request.v2`. La connexion DB-API et les objets SQL restent confinés au composant.


## Projet, propositions de tâches et cadence des accès

- L'identité durable d'un projet de recherche est le couple dépôt + Issue
  racine vérifiée, représenté par `research-project:<digest>`. Le ProjectV2
  reste une liaison facultative de pilotage, pas l'identité métier.
- Un `ResearchProject` durable doit exister distinctement de ses
  `ResearchProjectSnapshot`. Les snapshots décrivent les cycles/révisions ;
  ils ne remplacent pas l'objet projet racine.
- Réutiliser d'abord `ContextAuthorityObject`, `ContextRelation` et
  `ContextRevision` ainsi que les tables génériques déjà installées. Ne créer
  aucune table dédiée au projet sans besoin démontré.
- Les composants peuvent échanger des demandes, capacités, propositions de
  nouvelles tâches et résultats sur l'EventBus / `CELL_MESSAGE` existant.
  Les messages portent `project_ref`, la révision de contexte et les
  références de corrélation nécessaires.
- Un composant peut proposer une tâche, mais seul le Scheduler crée/admet la
  tâche dans le graphe canonique, choisit son ordre et son lancement. EventBus
  transporte les propositions ; il n'est ni le Scheduler ni l'autorité SQL.
- PostgreSQL conserve les commandes, graphes et transitions durables, budgets,
  réservations, tentatives, résultats, reçus et objets du modèle de recherche.
  Ne pas transférer ces responsabilités au bus ni au moteur de mémoire.
- Ne pas multiplier les lectures SQL dans un tick, ni faire un appel par
  composant ou candidat. Réutiliser le snapshot déjà hydraté pour le cycle ;
  rafraîchir uniquement au démarrage, à la reprise ou lors d'une réconciliation
  justifiée. Les commits significatifs restent transactionnels.
- Au lancement et à la clôture, conserver les vérifications atomiques SQL de
  budget, version de tâche, réservation et preuve de fermeture. La réduction
  du nombre de lectures ne doit jamais affaiblir concurrence, idempotence,
  durabilité ou reprise.

- Le scan de reprise est filtré sur la commande détenue et l'inventaire est réutilisé pendant le cycle actif ; son résultat reste une observation, jamais une preuve d'orphelinat.
- Le commit de réconciliation emprunte le même CELL_MESSAGE et la même transaction d'exécution. Il ne valide une fermeture que sur preuve provider durable et corrélée ; les implémentations de preuve LocalProcess/OpenRC et distante restent propres à leurs propriétaires.


## Transfert des contenus d'artefacts par la frontière Scheduler

- Le transport reste le CELL_MESSAGE/EventBus/memfd existant. `PostgreSqlCellClient` peut transmettre un bloc d'entrée à `Scheduler.request_cell()` avec un identifiant `block:`, un schéma de contenu et une zone explicites ; le Scheduler crée et possède ce memfd pendant l'échange. Ce n'est pas un second canal ni un bus métier.
- `context.artifact.put` accepte exactement un bloc de données séparé, dont l'identifiant, le schéma, la taille et le SHA-256 doivent correspondre au descripteur. Le CAS écrit et synchronise les octets avant que le composant PostgreSQL enregistre le descripteur SQL.
- `context.artifact.get` peut renvoyer le bloc JSON de résultat et un second bloc memfd de contenu, référencé explicitement par `bulk_result_handle_id`. Cette réponse à deux blocs est exclusivement permise pour cette opération ; le Scheduler compare les identifiants, schémas, tailles et digests déclarés au descripteur, vérifie également le SHA-256 des octets reçus et applique la limite de 8 Mio.
- `PostgreSqlCellClient` vérifie à nouveau le descripteur, le DataHandle et les octets rendus au Scheduler avant de retourner le résultat au code appelant. Les handles sont libérés par le cycle cellulaire existant.
- Les autres opérations de contrôle et de transaction conservent leurs enveloppes compactes et n'acceptent pas de blocs arbitraires. Ne pas faire transiter le payload d'un spécialiste dans les métadonnées JSON, le résultat Scheduler ou une transaction terminale.
- Cette extension ne crée aucun store, table, queue, worker, connexion, proxy ou transport supplémentaire. Le composant PostgreSQL reste seul propriétaire du CAS et de la connexion DB-API ; Scheduler B garde la propriété de la décision et du cycle de vie.
