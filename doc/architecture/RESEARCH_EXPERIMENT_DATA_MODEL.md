# Contrat de données des campagnes et expériences de recherche

## 1. Portée et statut

Ce document définit le modèle cible à implémenter pour relier le projet de recherche, le graphe Scheduler existant, les tentatives de solveurs, les échantillons, les métriques et les résultats conservés. Il ne prétend pas qu'un stockage universel d'expériences Monte-Carlo ou un moteur de portefeuille de solveurs soit déjà opérationnel.

Le modèle doit s'appuyer sur les contrats existants : `SchedulerTaskGraph`, `SchedulerTask`, `SchedulerTaskAttempt`, l'admission et le lancement SQL, les contrats de laboratoire/visite, l'agrégation multi-laboratoires et la révision SQL du contexte. Il ne crée ni scheduler secondaire, ni gestionnaire de campagnes.

## 1 bis. Identité GitHub et filiation des réponses

L'identité durable du projet est le couple `repository + root_issue_ref`,
où `root_issue_ref` désigne l'Issue racine vérifiée dans le dépôt. Le board
ProjectV2/Kanban est une association de pilotage facultative. L'opérateur peut
déplacer les Issues entre colonnes manuellement ou automatiser ces mouvements
selon son processus ; aucune colonne, transition de statut ou appartenance au
board ne déclenche ni ne conditionne l'initialisation d'une recherche.

Le binding ProjectV2 facultatif expose le champ `project_id`, identifiant de
nœud GitHub du board (préfixe `PVT_`). Il peut également porter `item_ref`,
`status_field_ref` et `status_option` pour désigner l'élément et le champ
Status associés. `project_id` identifie uniquement le board ; il est distinct
de `project_ref` et n'entre pas dans le calcul de l'identité métier du projet.

Les réponses serveur, orientations Copilot, rapports et résultats nécessitant
un suivi sont des Issues descendantes de cette racine, avec leurs propres
références de cycle, révision, artefact et provenance. L'Issue source qui
porte la demande et les artefacts Copilot et l'Issue de réponse serveur restent
distinctes. Leur parentage doit être vérifié par lecture GitHub ; une simple
proximité dans le même ProjectV2 ne prouve pas la filiation.

L'Issue racine conserve l'identité et l'objectif global du projet. Les Issues
enfants portent les échanges et travaux détaillés sans fragmenter cette
identité. La création d'une Issue de réponse serveur ne remplace jamais
l'Issue source et ne se réduit pas à une mise à jour de son corps.




## 1 ter. L'Issue racine comme objet ResearchProject durable

Le projet métier est identifié par le couple dépôt + Issue racine vérifiée.
La fonction `project_ref(repository, root_issue_ref)` calcule déjà sa
référence stable `research-project:<digest>`. Une Issue racine utilisée
comme entrée de recherche est donc le projet. Un ProjectV2 est le board de
pilotage facultatif qui peut contenir cette Issue ; son ID et son item ne
remplacent pas l'identité du projet. Les Issues enfants restent des éléments
de travail, de discussion ou de résultat rattachés au même projet.

L'état actuel de la persistance ne matérialise cependant pas encore l'objet
racine. `ResearchProjectSnapshot` crée un objet de type
`research_project_snapshot` pour chaque snapshot/cycle. Son
`project_ref` est conservé dans les métadonnées et devient le
`ContextRevision.context_ref`. Les observations de trigger ProjectV2
emploient elles aussi ce contexte. Il existe donc une identité et des
révisions de projet, mais aucun contrat `ResearchProject` ni objet de base
`object_kind=research_project` distinct du snapshot.

La correction attendue est de créer une entité `ResearchProject` stable,
indexée par `project_ref`, avec la référence du dépôt et de l'Issue racine,
et les métadonnées d'Issue nécessaires à l'intake. Sa première création est
idempotente. Les cycles deviennent des snapshots/révisions de cet objet ; les
campagnes et expériences s'y rattachent par les relations hiérarchiques
existantes ; les tâches Scheduler portent sa référence dans leur contexte et
leurs preuves.

Cette entité doit d'abord réutiliser les tables génériques existantes
`context_authority_objects`, `context_revisions` et
`context_relations`, via `ContextAuthorityObject`,
`ContextRevision` et `ContextRelation`. L'absence d'une table
`research_projects` dédiée ne justifie pas à elle seule une migration :
une table supplémentaire ne sera envisagée que si les besoins de recherche,
d'unicité ou de requête ne sont pas correctement couverts par l'autorité
générique existante.

## Composant PostgreSQL autonome et transport des données

PostgreSQL est exposé comme un composant MissiPy autonome, adressable par les messages cellulaires existants. Les requêtes utilisent un contrat typé `missipy.postgresql.command.v1` et une liste fermée d'opérations métier ; aucun SQL arbitraire ni connexion DB-API n'est exposé aux composants appelants. Les réponses de contrôle et de corrélation transitent par EventBus. Les résultats structurés ou volumineux sont matérialisés dans des blocs memfd et référencés par `DataHandle` dans la réponse. Les blocs entrants servant à enregistrer un artefact sont vérifiés par digest et taille ; PostgreSQL ne conserve que le descripteur et la référence vers le stockage durable externe, pas une copie des octets lourds. Le composant reste propriétaire de sa connexion et de ses transactions. Le Scheduler reste l'autorité d'orchestration et n'est pas un proxy SQL obligatoire.

OpenVINO/E5 reste un composant de vectorisation texte→vecteur, avec identité explicite du modèle, de sa version, de sa dimension et de son espace. Qdrant reste une projection sémantique reconstructible et un moteur de rappel : pour une connaissance durable validée, PostgreSQL enregistre d'abord la source puis une projection asynchrone, idempotente et versionnée est alimentée ; un rappel Qdrant est réhydraté et vérifié depuis PostgreSQL. Les données provisoires peuvent être indexées dans un espace logique isolé avec provenance, statut, portée et TTL. Les vecteurs ne deviennent jamais une autorité concurrente.

## 2. Hiérarchie des identités

| Entité | Identité | Sens |
|---|---|---|
| Projet | `research-work-package:` | Work package corrélé issu de la demande, des artefacts, de la révision de ticket et du contexte |
| Révision | `ticket_revision_id` + `origin_frame_id` | Révision du ticket et trame d'origine conservées par le work package |
| Campagne | `research-campaign:` | Ensemble d'expériences comparables, budget et protocole |
| Expérience | `research-experiment:` | Une question/instance expérimentale précise |
| Tâche | `scheduler-task:` | Travail admissible du graphe Scheduler |
| Tentative | `scheduler-attempt:` | Exécution réelle d'un handler ou solveur |
| Exécution solveur | `solver-run:` | Couple tentative/backend/paramètres/graine |
| Lot d'échantillons | `sample-batch:` | Plage contiguë ou partition d'échantillons |
| Mesure | `research-metric:` | Valeur typée, unité, population et provenance |
| Résultat | `research-result:` | Issue conservée, optimale ou non |
| Checkpoint | `research-checkpoint:` | État reprenable lié à une tentative et une version de contexte |
| Artefact | `data-handle:` / référence durable | Bloc binaire, document, modèle ou fichier adressé par digest |

Le CorrelatedResearchWorkPackage conserve work_package_ref, ticket_revision_id, origin_frame_id, source_candidate_ref, conversation, contexte et évidences. Une campagne référence exactement ce work package/révision et un protocole. Une expérience peut générer plusieurs tâches. Une tâche peut avoir plusieurs tentatives. Chaque solveur parallèle ou redondant est lié à une tâche et des tentatives Scheduler identifiées, jamais à une boucle interne cachée qui échappe au Scheduler.

## 3. Comparabilité et exécutions parallèles

Chaque définition de run doit enregistrer : backend/solveur, version et build, méthode/famille, version du modèle, paramètres normalisés, graine, digest des entrées, digest du contexte, ressources demandées, budget d'évaluations, deadline, environnement et contrat de sortie.

Les solveurs concurrents doivent partager une définition d'instance, un jeu d'entrées et des critères de comparaison explicites. Le portefeuille peut inclure plusieurs méthodes équivalentes afin de mesurer robustesse, temps, qualité et convergence. Les différences de tolérance, précision, versions, graines ou conditions initiales sont conservées et signalées ; elles ne doivent pas être masquées sous une comparaison artificiellement identique.

Le parallélisme est admis par le Scheduler selon ressources, limites de concurrence, priorités, licences, disponibilité et budget global. Un laboratoire propose des tâches et des résultats ; il ne s'auto-planifie pas.

## 4. Échantillons et statistiques

Un lot porte au minimum :
- son identité, expérience, tentative, solveur et révision de contexte ;
- la plage/partition d'indices et la graine ou stratégie de génération ;
- le nombre demandé, généré, évalué, valide, rejeté, intéressant et restant ;
- le format, dtype, dimensions, unités, nombre d'éléments et taille en octets ;
- le digest du contenu, la référence d'artefact/DataHandle et le producteur ;
- les bornes temporelles, le statut de complétude et la méthode d'agrégation.

Les compteurs sont des entiers non négatifs et doivent satisfaire les invariants de conservation du lot. Les catégories exclusives doivent totaliser les évaluations classées ; les compteurs qui se recouvrent (par exemple « intéressant » et « valide ») sont explicitement déclarés comme tels, jamais additionnés comme une partition.

Une métrique est typée : nom, valeur numérique ou référence de distribution, unité, dimension, direction (minimiser/maximiser/indicateur), agrégateur, population, intervalle/confiance éventuel, provenance et horodatage. Une absence n'est pas zéro ; une valeur non applicable n'est pas une valeur manquante.

Les statistiques cumulées comprennent selon le domaine : moyenne, variance, écart-type, quantiles, minimum/maximum, intervalles de confiance, taux de rejet, taux d'intérêt, débit, progression, convergence, résidu, gap, faisabilité, front de Pareto, sensibilité et incertitude. Chaque agrégat référence sa population, ses lots sources, sa méthode et sa version.



## 4 bis. Probabilités, incertitude et portefeuille de recherche

ResearchProbabilityAssessment est une observation versionnée attachée à un work package/révision, une hypothèse, une expérience, une tâche Scheduler et éventuellement une tentative. Elle conserve probabilité a priori/a posteriori, intervalle crédible et couverture annoncée, méthode d'inférence, calibration, nombre et références des évidences (obligatoires si evidence_count est positif), incertitude, nouveauté, contribution à la diversité, utilité attendue et son contrat d'échelle, coût estimé et son unité. Un portefeuille exige une calibration et une couverture d'intervalle communes, un contrat d'utilité commun et une unité de coût commune. La probabilité n'est jamais stockée seule sans sa méthode et ses sources.

ResearchPortfolioPolicy normalise séparément le signal d'exploitation (utilité attendue rapportée au coût) et celui d'exploration (incertitude, nouveauté, diversité et nouveauté des hypothèses à faible probabilité). La marge logique de ressources fournie par le Scheduler augmente l'influence de l'exploration. La politique émet une recommandation de priorité bornée, liée au digest du plan de portefeuille et à l'assessment source ; elle ne crée pas de tâche, n'admet pas et ne réserve pas de ressource. SchedulerTaskAdmissionPlanner applique l'ajustement avant le tri tout en conservant équité, échéances, budgets, compatibilité et réservations.

ResearchTaskBinding relie les identités canoniques CorrelatedResearchWorkPackage et LaboratoryVisitRequest aux références scheduler-task/scheduler-attempt. Ses références projet/laboratoire/visite/spécialiste/hypothèse/expérience/solveur/profil alimentent context_refs et evidence_refs des tâches existantes, persistés par la SQL authority de lancement. Les évaluations probabilistes et leurs références sources sont conservées comme preuves de tâche et doivent ensuite être persistées de façon durable et idempotente.

Le plancher exploratoire actuel est un poids minimal dans le classement, pas encore une réservation garantie d'une fraction de CPU/RAM/I/O. Une telle réservation exige une extension du plan d'admission fondée sur les exigences concrètes des SchedulerResourceProfile et leurs unités. Une probabilité faible seule ne suffit pas à justifier un bonus ; l'incertitude, la nouveauté, la diversité, l'utilité potentielle et le coût doivent être pris en compte.

## 5. Issues et conservation

Les issues normalisées doivent au minimum distinguer :
- `optimal` : optimalité établie selon le certificat/critère annoncé ;
- `feasible_nonoptimal` : solution faisable sans preuve d'optimalité ;
- `nonoptimal` : résultat exploitable mais non optimal ou arrêt avant convergence ;
- `dominated` : résultat dominé dans une comparaison multiobjectif ;
- `infeasible` : infaisabilité établie ;
- `failed` : échec technique ou exception ;
- `interrupted`, `cancelled`, `timed_out` : interruption, annulation ou échéance ;
- `unknown` : le backend ne permet pas de conclure.

Aucun résultat n'est écrasé par le meilleur résultat courant. Le classement « meilleur connu » est une projection recalculable. Les résultats dominés, infaisables, échoués ou interrompus restent consultables avec leur provenance, car ils décrivent les limites et l'espace exploré.

## 6. Persistance et circulation

PostgreSQL est l'autorité durable et transactionnelle des projets, révisions, campagnes, expériences, tentatives, lots, statistiques, issues, checkpoints, transitions et événements de décision. Les clés d'idempotence et digests empêchent les doubles écritures. Les résultats volumineux sont stockés comme artefacts binaires typés ; SQL conserve références, digests, dimensions, unités, provenance et statistiques.

Qdrant sert au rappel sémantique et aux projections reconstructibles de descriptions de problèmes, hypothèses, méthodes, rapports, interprétations et résumés de résultats. Il n'est pas la base primaire des échantillons numériques. Pour une connaissance destinée à devenir durable et validée, PostgreSQL enregistre d'abord l'objet faisant autorité et sa provenance ; la projection Qdrant suit de façon asynchrone, idempotente et versionnée. Cet ordre d'écriture ne s'applique pas aux lectures : une recherche peut commencer dans Qdrant, puis réhydrater et vérifier les références durables depuis SQL. Des contenus exploratoires peuvent être indexés avant promotion uniquement dans un périmètre provisoire isolé, avec statut, provenance, portée et durée de vie explicites ; leur présence vectorielle ne leur confère aucune validité. OpenVINO/E5 produit des embeddings de textes ; il n'établit ni vérité scientifique, ni faisabilité, ni décision de solveur.

Les blocs de données transférés entre composants utilisent le memfd existant, JSON compris. EventBus transporte les événements, corrélations, métadonnées et références, pas une seconde copie des données métier. Le producteur garde ses résultats jusqu'à acquittement explicite du destinataire.

### Séparation entre état runtime et expérience spécialiste

Le runtime courant d'une tâche reste sous l'autorité du Scheduler. PostgreSQL ne reçoit pas une sérialisation complète de `TaskContextRuntimeState`, de la session d'un LLM ou de l'environnement d'un spécialiste. Pour l'impact de contexte, il conserve uniquement les liaisons nécessaires à la traçabilité et à la reprise : tâche spécialiste, révision liée, révision en attente, révision rendant le résultat obsolète, checkpoint actif et version propre à cette liaison. Le reçu de mutation immuable conserve le digest, la décision, l'action, les versions et les références résultantes.

L'expérience d'un spécialiste est une suite de contributions durables et réutilisables : sorties validées, résultats, preuves, méthodes, mesures, runs de solveur, lots, checkpoints et révisions de capacités autorisées. Elle est liée aux références canoniques du spécialiste, de la visite, du work package, de la tâche et de la tentative. Les mécanismes existants de sortie SQL des spécialistes et d'historique append-only de croissance de capacité sont réutilisés ; aucune base privée ou copie intégrale du runtime n'est créée par spécialiste.

Les LLM partagent les autorités SQL et la projection Qdrant de MissiPy. L'application compose pour chaque appel une vue de contexte adaptée au modèle, au spécialiste, au projet et aux permissions. Les résultats conservés indiquent le modèle/version, les sources et leurs digests, ainsi que la validation éventuelle. E5/OpenVINO encode les descriptions, synthèses et connaissances textuelles sélectionnées ; les mesures brutes, lots Monte-Carlo et états volatils ne sont pas vectorisés en masse.

## 7. VisPy : projection de l'état de recherche

VisPy reçoit des instantanés bornés et décimés, pas un événement par échantillon. Une projection peut montrer le volume total et les sous-populations, la densité spatiale, les courbes et distributions, les fronts de Pareto, la progression par solveur, les zones explorées et les changements de contexte. Chaque point ou agrégat affiché doit pouvoir retrouver le lot ou l'artefact source. Les vues ne remplacent jamais les données brutes.

Le producteur conserve les échantillons et met à jour ses statistiques localement. Il ne publie pas automatiquement chaque résultat ni chaque seuil de tampon. Une transmission de lot ou d'instantané est explicitement demandée/configurée et acquittée.

## 8. Événements significatifs et décisions Scheduler

Événements candidats : candidat intéressant, nouvelle meilleure valeur, convergence, contradiction entre solveurs, changement de faisabilité, checkpoint prêt, lot terminé, contexte invalidé et capacité backend devenue indisponible. Les événements sont corrélés à projet/révision/campagne/expérience/tâche/tentative et portent des références, pas les gros contenus.

Scheduler seul décide de poursuivre, brancher, comparer, réallouer un budget, mettre en pause, reprendre ou annuler. Les seuils de notification sont des politiques explicites et testables. Pas de publication par échantillon.

## 9. Changement de contexte

Un changement de contexte crée une nouvelle révision immuable. Chaque tâche/tentative porte le digest de contexte sur lequel elle travaille et une politique d'impact : snapshot, notify_only, checkpoint_rebase, restart_on_material_change, fork_on_material_change ou ignore_noncritical.

Le plan d'impact existant détermine quelles tâches sont affectées. Le raccordement de production persiste uniquement les liaisons de révision et les reçus de mutation, avec version optimiste et idempotence ; il ne sérialise pas le runtime complet. Le Scheduler applique ensuite les conséquences d'exécution par ses mécanismes de continuation et le Dispatcher actif. Les branches indépendantes continuent ; les tâches invalidées sont annulées sélectivement ; les checkpoints ne sont repris que si le solveur et le nouveau contexte le permettent. Les résultats historiques demeurent liés à leur ancienne révision.

## 10. État de réalisation et séquence d'implémentation

La première tranche de contrats est maintenant présente dans
`src/contracts/research_experiment.py` : `ResearchSolverRun`,
`ResearchSampleBatch`, `ResearchMetric` et les énumérations d'issue et de
direction. Les objets sont immuables, valident les références Scheduler,
digests, compteurs, valeurs finies et provenance des lots. Les contenus binaires
restent référencés, non intégrés aux mappings JSON. Les tests ciblés sont dans
`tests/contracts/test_research_experiment.py`.

Cette tranche ne fournit pas encore les agrégats statistiques incrémentaux,
les contrats Campaign/Experiment/Result complets, le store SQL des mesures,
l'exécution de solveurs ni la projection VisPy. Elle ne doit donc pas être
présentée comme une campagne scientifique opérationnelle.

Séquence restante :

1. Compléter les identités Campaign/Experiment et le résultat scientifique agrégé, puis les statistiques cumulatives reproductibles.
2. Persistance SQL transactionnelle idempotente, reliée aux identifiants task/attempt existants.
3. Adaptateur de run local borné, avec capture de statut, métriques, checkpoints et arrêt/reap des descendants.
4. Publication des seuls événements significatifs via Scheduler/EventBus et transport explicite des lots memfd.
5. Agrégats statistiques et projections VisPy bornées.
6. Raccordement de l'actualisation de contexte au store SQL et au Dispatcher réellement actifs.
7. Campagne de référence avec plusieurs solveurs open source comparés sur une même instance, puis extension aux autres thèmes.

Chaque étape doit conserver un chemin vivant testable ; tant que le SQL de campagne et l'exécution solver ne sont pas raccordés, cette architecture reste un contrat cible et non une capacité déclarée opérationnelle.


## 11. Contrats d'identité Projet → Campagne → Expérience (tranche 1A)

Les identités scientifiques sont maintenant décrites par les contrats purs
`ResearchCampaign`, `ResearchExperiment` et
`ResearchHierarchyRelation` dans `src/contracts/research_hierarchy.py`.
Une campagne appartient à un seul `research-project:` et porte son objectif,
son protocole, son budget référencé et ses preuves. Une expérience appartient
à une seule `research-campaign:`, porte une question scientifique, un protocole,
un digest de contexte reproductible, ses hypothèses et ses preuves.

Les relations explicites autorisées sont `project_contains_campaign` et
`campaign_contains_experiment`. Leur direction et leurs types de références
sont validés à la construction. Elles sont destinées à être persistées comme
`ContextRelation` dans l'autorité SQL existante ; elles ne créent ni table,
ni store, ni gestionnaire supplémentaire. La filiation des révisions reste
portée par `ContextRevision.parent_revision_refs`, et non par une révision
mutuellement référencée depuis l'objet métier.

Ces contrats sont des identités/snapshots immuables, pas des tâches Scheduler,
des tentatives, des runs de solveur ou des résultats d'exécution. Les contrats
`ResearchSolverRun`, `ResearchSampleBatch` et `ResearchMetric` restent
complémentaires. Le `cycle_ref` GitHub/Copilot du snapshot projet n'est pas
une campagne scientifique et ne doit jamais être réinterprété comme telle.

Revue Code Rules : `code_rule_review: done` ;
`code_rule_update_required: false`. Le lot applique les conventions
existantes (stdlib-only, dataclasses immuables à slots, validation typée,
sérialisation explicite, absence d'IO et de dépendance runtime dans les
contrats). Aucun nouveau mécanisme de programmation ni aucune exception
architecturale ne sont introduits. Les tests de règles rendent ces frontières
exécutables.

État : contrats et tests de frontière présents ; persistance SQL, création des
révisions, vérification des relations au chargement et chemin vivant Scheduler
restent à réaliser dans les lots suivants.


## 12. Persistance cellulaire du snapshot projet — tranche 1B, premier lot

Le snapshot projet conserve ses contrats et sa construction pure. Deux nouvelles
frontières asynchrones, `load_research_project_snapshot_cellular()` et
`persist_research_project_snapshot_cellular()`, utilisent exclusivement le
`PostgreSqlCellClient` fourni par le runtime Scheduler B.

La persistance inspecte d'abord l'objet et la révision immuables. Toute collision
de contenu est refusée avant écriture. Elle écrit ensuite l'objet, puis la
révision (qui référence l'objet et vérifie ses parents dans l'autorité SQL),
et relit les deux mappings pour en vérifier l'égalité exacte. Une reprise
identique est idempotente. Le chargement cellulaire reconstitue le contrat
`ContextAuthorityObject`, vérifie son digest, son schéma, son identité et
réhydrate le snapshot avec les mêmes validations que le chemin historique.

Les anciennes fonctions synchrones sur `authority_store` restent disponibles
pour les consommateurs non migrés ; elles ne sont pas utilisées par les deux
nouvelles fonctions cellulaires. Aucun accès SQL direct, pilote, connexion,
table, EventBus ou Scheduler n'est créé dans ce module.

Ce premier lot 1B migre le snapshot projet. La persistance des campagnes,
expériences et relations hiérarchiques via les mêmes opérations cellulaires
reste dans le lot suivant ; aucun statut de hiérarchie complète opérationnelle
n'est revendiqué à ce stade.

Revue Code Rules : `code_rule_review: done` ;
`code_rule_update_required: false`. Le lot réutilise le client cellulaire
PostgreSQL, le protocole de requête/réponse et les opérations allowlistées déjà
existantes. Il n'introduit ni nouvelle dépendance ni nouvelle frontière
d'exécution. Les tests de règle vérifient l'absence de store direct et de
construction d'infrastructure dans les nouvelles fonctions.


## 13. Persistance cellulaire des campagnes et expériences — tranche 1B, deuxième lot

Le module `src/context/research_hierarchy_durable_0287.py` ajoute les use-cases
asynchrones de persistance et de relecture de `ResearchCampaign` et
`ResearchExperiment`. Ils utilisent exclusivement le `PostgreSqlCellClient`
fourni par le runtime existant et les opérations allowlistées
`context.object.get/put`, `context.revision.get/put` et
`context.relation.get/put`.

Chaque campagne doit référencer une révision dont le `context_ref` est son
projet ; chaque expérience doit référencer une révision dont le
`context_ref` est sa campagne. La révision enfant porte le parent dans
`parent_revision_refs` et son objet dans ses memberships. La relation
hiérarchique référence ensuite cette révision enfant. L'ordre d'écriture est
objet, révision, relation : l'autorité SQL refuse ainsi une relation qui
pointerait vers une révision inexistante.

Les trois entités immuables sont préinspectées avant écriture. Les collisions
sont refusées, les replays identiques sont idempotents et les readbacks sont
comparés exactement. La relecture valide le digest du corps, le contrat
métier, le sens de la relation, la membership de la révision et la filiation
jusqu'à la révision parente. Le lien relationnel conserve ses preuves et son
référencement de révision.

Le module ne crée ni table, ni store, ni connexion, ni EventBus, ni Scheduler.
Les contrats purs de `research_hierarchy.py` restent indépendants de toute
persistance. Aucun nouveau paquet externe n'est ajouté.

Code Rules : `code_rule_review: done` ;
`code_rule_update_required: false`. La tranche réutilise le client cellulaire
et les opérations typées existantes ; elle n'introduit pas de nouvelle
frontière d'IO ni d'exception aux règles. Les tests de règle interdisent les
accès directs au store et la création d'infrastructure runtime.

État : contrats et use-cases cellulaires de projet, campagne et expérience
présents ; validation locale du deuxième lot en attente. Le raccordement
end-to-end au launcher OpenRC reste un contrôle distinct.



## 14. Parcours d'intégration live de la hiérarchie dans Scheduler B

Le parcours d'intégration PostgreSQL de la hiérarchie scientifique utilise le
même builder et le même service que le lancement OpenRC :
`build_autonomous_scheduler(postgresql_component=...)`, puis
`AutonomousSchedulerOpenRcService`. Le composant PostgreSQL est inscrit dans
le Registry comme `ComponentProxy` du Scheduler canonique. Le test construit
`PostgreSqlCellClient(scheduler)` ; les opérations de métadonnées passent donc
par `Scheduler.request_cell()`, le routage EventBus et le protocole
`CELL_MESSAGE`/memfd déjà en place.

Le scénario live écrit puis relit successivement le snapshot projet, la
campagne et l'expérience. Chaque niveau transmet au suivant la référence de sa
révision persistée. Les relations projet-campagne et campagne-expérience sont
également relues et vérifiées. Les références et contenus de test déterministes
permettent de répéter le scénario sans créer de doublons.

Ce test est opt-in via `AUTODOC_RUN_POSTGRESQL_INTEGRATION=1`, car il utilise
la configuration PostgreSQL protégée de l'installation locale. Les tests
unitaires avec faux client restent complémentaires : ils ne remplacent pas ce
parcours live. Le test CAS/memfd existant conserve son requester de composant,
nécessaire à la manipulation de blocs binaires ; le nouveau test de hiérarchie
n'ajoute aucun composant, EventBus ou Scheduler.

Revue Code Rules : `code_rule_review: done` ;
`code_rule_update_required: false`. Aucun changement normatif n'est requis :
le test vérifie l'utilisation du câblage canonique et interdit une infrastructure
parallèle.


## 15. Identité portable et expérience durable du scientifique — tranche 2A

Le module `src/contracts/research_scientist.py` définit cinq contrats purs :

- `ResearchScientist` : identité portable, indépendante de tout laboratoire ;
- `ResearchScientistCapability` : domaine, capacité, méthodes référencées,
  preuves et éventuelle évaluation de compétence ;
- `ResearchScientistComponentAptitude` : aptitude portable à utiliser une
  capacité fonctionnelle stable d'un composant, indépendante d'une instance
  installée et d'une qualification locale ;
- `ResearchScientistExperience` : contribution historique, résultat,
  laboratoire d'origine facultatif, projet, expérience, tâche, méthodes et
  preuves ;
- `ResearchScientistKnowledge` : affirmation sourcée, portée explicite et
  état provisoire, validé, réfuté ou remplacé.

Les révisions des éléments d'historique partagent le `context_ref` du
scientifique et conservent la révision racine comme parent. L'opération
`context.revision.list`, suivie de `context.revision.bundle.read`, permet donc
de reconstruire l'historique complet depuis la seule identité portable, sans
ajouter de recherche de relations ni de registre.

Le laboratoire d'origine d'une expérience est une donnée de provenance et
n'est jamais un propriétaire du scientifique. Les références de méthodes,
d'expériences, de tâches et de preuves restent des références typées vers les
autorités correspondantes ; les contrats ne copient ni les contenus binaires
ni les contextes runtime.

Les résultats d'expérience `success`, `partial`, `failed`,
`contradicted` et `inconclusive` sont tous conservables. L'historique n'est
donc pas réduit aux succès. Une capacité portable n'est pas une qualification
locale. La qualification devra être établie à la demande dans le contexte
d'un laboratoire et d'une tâche, avec les preuves et l'évaluation propres à
cette demande.

Une connaissance au statut `validated` doit porter une référence de
validation explicite ; les sources sont obligatoires pour tout statut.
L'expérience d'un scientifique peut guider une recherche ultérieure, mais
elle ne devient pas automatiquement une connaissance générale. Les
validations et leur portée restent traçables.

Ces contrats ne réalisent aucune persistance, admission Scheduler, publication
EventBus, qualification ni projection Qdrant. Ils constituent la frontière
métier pure du lot 2A ; le lot suivant devra les persister de façon
append-only/idempotente via le client PostgreSQL cellulaire déjà existant.

Code Rules : `code_rule_review: done` ;
`code_rule_update_required: false`. Le lot respecte les conventions
existantes (stdlib-only, dataclasses immuables à slots, validation typée,
sérialisation explicite, absence d'effets de bord). Les tests de frontière
sont dans `tests/rules/test_research_scientist_contract_rule.py`.


## 16. Persistance cellulaire de l'historique portable du scientifique — tranche 2B

`research_scientist_durable_0287.py` persiste les contrats purs de
`research_scientist.py` dans l'autorité SQL existante. L'objet du scientifique
et sa révision sans parent forment la racine durable. Les capacités, aptitudes
techniques, expériences et connaissances sont des objets immuables distincts,
chacun avec sa révision enfant et une relation orientée depuis le scientifique.

La révision enfant référence la révision racine du scientifique. Les relations
ne sont pas des relations de propriété : elles expriment les catégories
d'historique (`scientist_has_capability`, `scientist_has_aptitude`,
`scientist_has_experience`, `scientist_has_knowledge`). L'expérience garde
son laboratoire d'origine, ses projet, expérience, tâche, méthodes et preuves
comme provenance. Le scientifique peut ainsi être réutilisé dans plusieurs
laboratoires sans duplication de son identité ou de son historique portable.

Les cinq contrats disposent de fonctions de persistance et de relecture
cellulaires. Les écritures vérifient les collisions avant insertion, écrivent
dans l'ordre objet → révision → relation et comparent les mappings relus.
Les chargements contrôlent le digest, le schéma métier, la relation, les preuves,
la membership et le parent. Les identifiants sont immuables : une évolution
significative produit un nouvel enregistrement historique plutôt que d'écraser
une expérience antérieure.

Le statut épistémique d'une connaissance est conservé dans son mapping métier
et reflété dans le statut de révision SQL : provisional → proposed,
validated → accepted, refuted → rejected, superseded → superseded. La
référence de validation est également incluse dans les preuves de révision.
Une expérience, même réussie, ne promeut jamais automatiquement une
connaissance.

Le parcours live utilise le même Scheduler B, le même EventBus et le même
composant PostgreSQL que le service OpenRC. Aucun store, table, gestionnaire,
canal de communication ou Scheduler parallèle n'est créé.

Code Rules : `code_rule_review: done` ;
`code_rule_update_required: false`. La persistance reprend les contrats
immuables et la frontière d'IO cellulaire déjà validée ; elle n'ajoute aucune
dépendance externe ni technique normative nouvelle.

## 17. Qualification scientifique contextualisée

La qualification est une évaluation à la demande, pas une propriété du
scientifique ni du laboratoire. La demande lie une identité scientifique
portable à un laboratoire, une tâche Scheduler, une capacité fonctionnelle
stable, les opérations exigées, les preuves disponibles, une politique
d'évaluation, une révision de contexte et les digests du contexte scientifique
et du contexte local du laboratoire.

Le résultat d'évaluation est un enregistrement distinct et immuable :
décision explicite (approved, rejected, conditional, inconclusive), évaluateur,
preuves réellement examinées, justification, date et éventuelle échéance.
Les réévaluations sont append-only et peuvent superséder une décision
antérieure. Une preuve d'expérience, une aptitude portable ou une qualification
antérieure dans un autre laboratoire ne valent pas approbation automatique.

La qualification ne confère pas d'autorisation d'exécution. La disponibilité
des outils, les accès, les ressources et l'admission de la tâche restent
indépendants ; le Scheduler B garde l'autorité d'admission et d'orchestration.

Le module `research_scientist_qualification_durable_0287.py` persiste la
demande comme racine immuable et chaque évaluation comme objet enfant, avec
révision parente et relation `qualification_has_assessment`. Les révisions
d'évaluation partagent le `context_ref` de la demande ; l'historique est donc
découvrable par `context.revision.list` et vérifiable par les bundles. Les
écritures contrôlent les collisions, l'ordre objet → révision → relation et le
readback exact. Les replays complets sont idempotents ; une référence de
supersession doit désigner une évaluation de la même demande. La relecture
vérifie digest, mapping métier, relation et filiation.

Les fonctions utilisent exclusivement `PostgreSqlCellClient` et les opérations
existantes sur les objets, révisions et relations. Aucun schéma de table, store,
gestionnaire, EventBus ou Scheduler supplémentaire n'est créé. Le test
opt-in passe par le Scheduler B et le service OpenRC canoniques.

Code Rules : revue effectuée (`code_rule_review: done`) ;
`code_rule_update_required: false`. La tranche réutilise les frontières
cellulaires et les contrats immuables existants.

## Manifeste reproductible du contexte de tâche — tranche 4A

Le contexte d'une tâche est assemblé à la demande à partir de références
durables et d'observations locales, et non enregistré comme une copie
complète de l'état runtime. `ResearchTaskContextManifest` sélectionne
explicitement les révisions du scientifique, du projet, de la campagne et de
l'expérience, ainsi que le digest et l'horodatage de l'observation du laboratoire,
la tâche/tentative,
la capacité fonctionnelle, les opérations et les preuves consommées.

L'historique portable du scientifique reste transversal aux laboratoires :
les expériences conservent leur laboratoire d'origine et les connaissances
gardent leur statut épistémique. Le laboratoire cible est une source locale
distincte, datée et assortie d'une disponibilité explicite (`ready`,
`declared`, `disabled`, `unavailable` ou `unknown`). La sélection du
contexte ne transforme jamais une déclaration en disponibilité réelle.

Une demande/évaluation de qualification peut être attachée au manifeste.
L'assemblage vérifie les identités et digests exacts, la filiation de
l'évaluation et son échéance. Une décision conditionnelle, rejetée ou
inconclusive est conservée comme telle ; elle ne vaut pas approbation. Même
une décision approuvée ne devient pas une autorisation d'exécution : le
Scheduler B garde l'admission, les permissions et l'orchestration.

Le digest canonique décrit les seules références/digests sélectionnés ; il
est indépendant de l'heure de construction et de l'ordre des références.
Le manifeste est une preuve de composition, pas un snapshot durable du
runtime, un gestionnaire de contexte ou une nouvelle autorité.

Code Rules : `code_rule_review: done` ;
`code_rule_update_required: false`. Aucun IO, dépendance externe,
infrastructure ou orchestration n'est ajouté.


## 18. Assemblage du contexte au lancement d'une tâche Scheduler B

Les références nécessaires à l'assemblage sont propagées dans le champ
`SchedulerTask.context_refs` déjà existant : identité scientifique, snapshot
projet, campagne, expérience, deux relations SQL, laboratoire et sa cellule,
capacité du composant, opérations requises et, facultativement, paire de
qualification/d'évaluation. Les références sont typées et explicites ; aucun
identifiant de source n'est déduit du contenu d'une autre référence.

Après sélection `ready` et relecture d'une admission `ADMITTED`, le provider
interroge la cellule laboratoire via `Scheduler.request_cell()`, puis réutilise
le résolveur 4B et `PostgreSqlCellClient` pour reconstruire les révisions et
l'historique portable du scientifique. L'observation locale du laboratoire est
digestée dans son intégralité et conserve sa fraîcheur et sa disponibilité
déclarée, sans les promouvoir en disponibilité effective.

Le manifeste est construit avant le lancement transactionnel. Lorsque le
Scheduler a commité la tentative, le runner lie le manifeste à l'identifiant
réel de cette tentative et le remet au handler via
`SchedulerHandlerExecutionContext.research_task_context`. Il reste un objet
runtime éphémère : PostgreSQL conserve les sources et révisions autoritatives,
pas une copie complète du contexte assemblé.

Les références de qualification et d'évaluation peuvent enrichir le manifeste,
mais ni leur présence ni une décision approved ne remplacent l'admission,
l'autorisation, les contrôles d'accès, les ressources ou la disponibilité que
le Scheduler doit vérifier. Les tâches sans références de contexte scientifique
restent compatibles ; les compositions scientifiques peuvent exiger leur
présence explicitement.


## 19. GitHub Project : échange serveur Issue-first par artefacts Git

Le composant `GitExchangeComponent` du Scheduler B possède le cycle de vie
de l'intégration GitHub. Il interroge périodiquement l'arbre Git, collecte les
contextes par les interfaces cellulaires existantes, crée ou retrouve l'Issue
de réponse serveur, publie le contexte v2, puis relit l'orientation canonique
Copilot. Aucun watcher, serveur HTTP, manager, Scheduler ou gestionnaire
autonome parallèle n'est ajouté.

Le parcours est le suivant :

1. L'Issue initiale est créée dans la hiérarchie GitHub. GitHub Actions produit
   le premier artefact consultatif `copilot-initial.json` et le publie dans
   Git.
2. Le watcher périodique de `GitExchangeComponent` détecte l'artefact. Le
   processeur demande les contextes aux composants propriétaires via le
   `ContextRequestHandler` existant et conserve disponibilité, activité,
   capacités, interfaces, réservations, mesures, fraîcheur et inconnues
   effectivement communiquées.
3. MissiPy crée ou retrouve idempotemment une nouvelle Issue enfant directe
   de l'Issue racine. Elle décrit l'état courant du serveur, son activité,
   l'architecture exposée, ses capacités et ses possibilités. Le marqueur
   stable empêche les doublons en cas de reprise. Le corps de l'Issue racine
   n'est pas utilisé comme substitut à cette réponse.
4. MissiPy publie `server-context.json` (rôle v2 `server_context`) dans Git.
   L'enveloppe conserve les références distinctes de la racine, de la source
   et de l'Issue de réponse, la preuve de parentage et le digest du contenu.
5. Le workflow GitHub Actions `autodoc-copilot-orientation.yml` récupère le
   contexte exact et relit l'Issue de réponse. Copilot affine l'orientation
   initiale en fonction de l'activité réelle du serveur : architecture,
   laboratoires candidats, rôles spécialistes, capacités nécessaires,
   livrables, critères, alternatives et inconnues. Il ne réserve ni n'affecte
   de ressources et n'autorise aucune exécution. Actions publie un candidat
   non autoritatif dans `autodoc/exchange-candidates/`.
6. Git Exchange récupère le candidat au scan suivant, vérifie le digest exact
   du contexte et la filiation GitHub en direct, puis publie
   `copilot-orientation.json` (rôle v2 `copilot_orientation`). Un scan
   ultérieur relit cet artefact canonique avec son prédécesseur. L'intake
   persiste le snapshot du projet dans l'autorité SQL existante avant de
   transmettre une proposition au Scheduler.

L'Issue de réponse est un enfant direct de la racine, même si l'Issue source
est elle-même une sous-Issue. Les cycles sont chaînés par révision SQL et
l'identité durable ne dépend jamais du board. ProjectV2 peut rester associé
au snapshot à titre de métadonnée, mais ses colonnes et ses webhooks ne
constituent pas un mécanisme d'admission.

Le parcours ne comporte aucun webhook entrant, endpoint HTTP, secret HMAC,
transition de statut ProjectV2 ou mise à jour du corps de l'Issue racine comme
réponse serveur. Les erreurs Git transitoires sont reprises au scan suivant.
Les artefacts sont append-only ; leurs références, digests, cycles, commits
sources et preuves de filiation sont conservés.

Le snapshot utilise `PostgreSqlCellClient` et l'autorité SQL existante. Il
conserve la demande initiale, les références du contexte serveur, l'artefact
Copilot, le commit source, le cycle, la proposition et son état
`proposed`. La réception de l'orientation n'est pas une approbation et ne
donne aucune autorisation d'exécution. Le Scheduler B reste l'unique autorité
d'admission, de priorité, de lancement et de continuation.
