# Recherche et contexte

`src/context/` regroupe les services qui construisent, enrichissent, stockent, réhydratent et projettent le contexte de recherche. `src/experts/` et `src/policy/` apportent des capacités spécialisées et décisions consommées par les compositions.

Les capacités présentes couvrent l'ingestion et la revue de sources, la mémoire/contexte, les références durables et la réhydratation, les laboratoires/spécialistes, l'agrégation et la provenance des évidences, ainsi que les intégrations GitHub/Projects/Copilot. Un contrat ou un adaptateur ne prouve pas que le provider externe est configuré ou disponible.

Les laboratoires sont des cadres d'exécution spécialisés, pas des orchestrateurs. Ils réutilisent le Scheduler canonique, les contrats de visite et de transfert, les handlers et les providers explicitement composés. Aucun laboratoire ne crée son propre Scheduler, queue, EventBus, Dispatcher ou registre. Voir [Laboratoires spécialisés et exécution des recherches](LABORATORIES_AND_RESEARCH_EXECUTION.md).

## Cadrage Copilot, SDF et itérations

Le flux d'entrée reste asynchrone et versionné dans le dépôt `newicody/projects` :

1. Copilot publie `copilot-initial.json` dans le cycle Git de l'Issue initiale.
2. Le serveur collecte les contextes via le Scheduler, puis publie son évaluation comme Issue enfant dans le ProjectV2 `newicody/projects` n° 3. Il ne publie pas `server-response.json`.
3. Le workflow Copilot lit l'Issue résultat et l'artefact initial, puis publie `copilot-server-plan.json` dans le même cycle.
4. Le watcher valide l'identité, le digest et la filiation, puis remet le plan à `GitExchangeServerPlanArtifactReceiver`.
5. Le récepteur soumet une demande consultative. Le plan Copilot reste une proposition non fiable ; sa réception ne crée pas à elle seule une commande durable ni une exécution.
6. Le SDF reçoit cette proposition et le contexte serveur au début du nouveau processus de recherche. Il consulte, si nécessaire, les laboratoires et spécialistes, recueille des évaluations et preuves, explore des variantes de façon récursive mais bornée, puis produit un plan consolidé.
7. Le résultat SDF retourne dans le chemin normal de contrôle de politique, d'autorisation et de commande durable. Scheduler B décide seul de l'admission et de l'exécution.

Le SDF est un ResearchScientist portable sans laboratoire propriétaire. Il ne devient pas un composant d'orchestration : ses consultations passent par les contrats cellulaires et les capacités existantes ; ses plans sont des propositions. Il n'est sollicité qu'au cadrage initial, pas à chaque itération de résultats.

Les évaluations du SDF conservent séparément leurs dimensions (faisabilité, validité scientifique, pertinence, ressources, coût/durée, risques, confiance), leurs méthodes, sources, dates, preuves et incertitudes. Les avis d'un modèle d'IA, d'un spécialiste qualifié et d'un laboratoire ayant exécuté une mesure ne sont pas interchangeables. Le SDF peut comparer plusieurs variantes sans réduire ces informations à un score opaque.

L'exploration récursive du SDF avant admission est distincte de la boucle probabiliste de recherche. Après le démarrage, les résultats et preuves alimentent ResearchProbabilityAssessment ; ResearchPortfolioPolicy propose des ajustements bornés et le SchedulerTaskAdmissionPlanner conserve l'autorité d'admission, de réservation et de lancement. Cette boucle de recherche adaptative ne dépend pas de la présence permanente du SDF.

Copilot et SDF conseillent ; les politiques contrôlent ; Scheduler B décide. Le raccordement runtime de la réception Copilot, de la consultation SDF et de la production de commande durable doit être validé dans la composition installée avant d'être considéré comme opérationnel.
## Recherches durables et laboratoires

Une commande durable est décomposée en graphe de tâches typées. Le Scheduler vérifie les dépendances, budgets et ressources, crée les tentatives, instancie les handlers depuis les bindings explicites, exécute les capacités bornées puis persiste les issues dans PostgreSQL. Qdrant demeure une projection/rappel reconstructible. Les laboratoires exécutent les capacités métier derrière les handlers ; ils ne choisissent ni la tâche suivante ni les politiques de reprise.

Les contrats existants distinguent commande, tâche, tentative, visite de laboratoire, spécialiste portable, conversation et artefact d'évidence. Les échanges entre laboratoires conservent références, digests, provenance, corrélation et route de retour. Les détails de composition, de gestion des processus scientifiques, d'actualisation et d'annulation sont dans le document des laboratoires.

## Actualisation, annulation et fraîcheur

Une actualisation significative crée une nouvelle révision immuable de la recherche. Elle n'écrase pas une commande ni une tentative en cours. Le Scheduler peut demander l'annulation des tâches devenues obsolètes et conserver les résultats déjà terminés qui restent valides. Les tâches indépendantes non invalidées peuvent continuer.

Le rafraîchissement du contexte est une fonction continue du cycle de recherche, notamment pour les calculs probabilistes et les solveurs de longue durée. Les changements significatifs (nouvelles observations, preuves, résultats, hypothèses, paramètres ou corrections) sont détectés et évalués pendant l'exécution, sans modifier silencieusement le contexte d'un lot en cours. Chaque tentative conserve sa révision active, les références/digests réellement consommés et les changements en attente. Aux frontières sûres — entre lots, checkpoints ou étapes de recherche — le Scheduler arbitre l'intégration, le rebase, le fork, le redémarrage, la notification ou l'ignorance selon les politiques existantes. Les résultats restent attachés à leur révision d'origine ; les lots probabilistes ne mélangent jamais implicitement des paramètres ou hypothèses incompatibles. Ce mécanisme réutilise les contrats de changement, d'impact et d'exécution de révision déjà présents ; il doit être raccordé au runtime réel, pas remplacé par un nouveau gestionnaire.


Le modèle Scheduler connaît les états `PAUSED`, `CANCELLED` et `TIMED_OUT`, et le service d'exécution accepte un signal d'annulation coopératif. Cela n'établit pas encore l'arrêt effectif des processus externes : chaque provider local doit fermer et récolter les processus qu'il a lancés. Les recherches longues doivent exposer des checkpoints et budgets bornés pour permettre une interruption et une reprise sûres.

Les données d'autres laboratoires peuvent être moins fraîches que leur état courant. Chaque résultat conserve sa version, sa date d'observation, son digest et sa provenance. Une donnée périmée ou inconnue ne devient jamais une valeur nulle ou une capacité disponible par défaut.

## Autorité et persistance

- PostgreSQL est l'autorité durable des commandes, graphes, transitions, tentatives, résultats et connaissances validées.
- Qdrant est un index de rappel sémantique et une projection reconstructible, jamais une autorité. Il peut être interrogé avant SQL ; les références durables utiles sont ensuite réhydratées et vérifiées depuis PostgreSQL.
- La projection durable d'une connaissance validée suit son enregistrement SQL par un mécanisme asynchrone, versionné et idempotent. Ce séquencement protège l'autorité, mais ne s'impose pas aux lectures ni aux explorations provisoires explicitement isolées et bornées.
- Un contenu provisoire rappelé ou indexé n'est jamais une preuve ni une connaissance validée. Son statut, sa provenance, sa portée et son expiration/nettoyage sont explicites ; sa promotion exige une validation métier et un enregistrement durable.
- EventBus transporte les messages cellulaires et les événements observables ; il ne décide pas.
- Les corps de données métier sont transférés par les blocs memfd selon le contrat commun ; les événements de contrôle restent légers.
- Les laboratoires et spécialistes ne possèdent aucune autorité de scheduler ou de sécurité.
- Copilot conseille ; l'opérateur exprime son intention ; le Scheduler décide.



## Composant PostgreSQL autonome et transport des données

PostgreSQL est exposé comme un composant MissiPy autonome, adressable par les messages cellulaires existants. Les requêtes utilisent un contrat typé `missipy.postgresql.command.v1` et une liste fermée d'opérations métier ; aucun SQL arbitraire ni connexion DB-API n'est exposé aux composants appelants. Les réponses de contrôle et de corrélation transitent par EventBus. Les résultats structurés ou volumineux sont matérialisés dans des blocs memfd et référencés par `DataHandle` dans la réponse. Les blocs entrants servant à enregistrer un artefact sont vérifiés par digest et taille ; PostgreSQL ne conserve que le descripteur et la référence vers le stockage durable externe, pas une copie des octets lourds. Le composant reste propriétaire de sa connexion et de ses transactions. Le Scheduler reste l'autorité d'orchestration et n'est pas un proxy SQL obligatoire.

OpenVINO/E5 fournit plusieurs profils dédiés à chaque spécialiste, avec identité explicite du modèle, des poids, du tokenizer, du prétraitement, du pooling, de la dimension, de la normalisation et de la version de l'espace. Les mémoires des spécialistes restent isolées. Qdrant est une projection sémantique reconstructible organisée par espace vectoriel strictement compatible et versionné, avec filtres par spécialiste/profil : pour une connaissance durable validée, PostgreSQL enregistre d'abord la source puis une projection asynchrone, idempotente et versionnée est alimentée ; un rappel Qdrant est réhydraté et vérifié depuis PostgreSQL. Les recherches fédérées interrogent chaque profil avec son propre E5 et ne comparent pas directement les scores bruts d'espaces incompatibles. Les données provisoires peuvent être indexées dans un espace logique isolé avec provenance, statut, portée et TTL. Les vecteurs ne deviennent jamais une autorité concurrente. Voir doc/architecture/SPECIALIST_SEMANTIC_MEMORY.md.

## Projets de laboratoire et recherche probabiliste reliée au Scheduler

Le projet entrant est matérialisé par CorrelatedResearchWorkPackage : work_package_ref, origin_frame_id, ticket_revision_id, source_candidate_ref, conversation, contexte, évidences et pièces jointes. Ce work package est l'identité de projet à réutiliser ; il ne faut pas inventer une seconde identité research-project indépendante. Les visites spécialisées réutilisent LaboratoryVisitRequest (laboratory_ref, visit_ref, specialist_ref, objective_ref, context_refs, evidence_refs). Les spécialistes formulent des SpecialistTaskPlan et communiquent avec SpecialistLaboratoryMessageV2 et les contrats de transfert/corrélation existants.

Le Scheduler demeure propriétaire du graphe exécutable. La projection research_specialist_scheduler_graph_0287.py convertit plusieurs plans spécialistes de laboratoires en un seul SchedulerTaskGraph, avec correspondance déterministe specialist-task → scheduler-task et dépendances inter-plans explicites. Le mapping specialist-task-type → capability Scheduler est fourni et validé par le HandlerCatalog ; requested_parallelism n'est qu'une indication, l'admission réelle reste celle du Scheduler. Les tâches conservent les références du work package, des laboratoires, des plans, spécialistes, contextes, preuves et artefacts dans context_refs/evidence_refs, que l'autorité SQL de lancement persiste déjà.

ResearchTaskBinding relie ensuite work package/révision/visite/laboratoire/spécialiste/hypothèse/expérience/solveur à task_ref et attempt_ref. ResearchProbabilityAssessment porte les probabilités et leur incertitude, calibration, nouveauté, diversité, utilité et coût, avec les preuves sources. ResearchPortfolioPolicy compare exploitation et exploration, tient compte de la marge logique disponible, puis transmet un ajustement de priorité borné à SchedulerTaskAdmissionCandidate ; SchedulerTaskAdmissionPlanner conserve l'autorité d'admission, de réservation et de lancement.

Les contrats d'expérience ResearchSolverRun/SampleBatch/Metric restent liés aux task_ref/attempt_ref existants. PostgreSQL demeure l'autorité durable, Qdrant l'index de rappel/projection sémantique, EventBus les échanges/événements significatifs et memfd le transfert de données. Le Scheduler peut consulter Qdrant avant SQL ; les objets durables rappelés sont ensuite réhydratés et vérifiés dans PostgreSQL. Seule la projection durable d'une connaissance validée suit l'enregistrement SQL ; les entrées provisoires sont explicitement isolées, étiquetées et bornées. Les cgroups v2 ne sont que l'étape ultérieure d'application des budgets hiérarchiques décidés par Scheduler.

La projection générale des plans et la politique probabiliste existent maintenant comme code, mais leur raccordement au point de composition durable qui reçoit les plans de spécialistes, la persistance dédiée des évaluations et la production/calibration de ces évaluations par les laboratoires restent à achever et à valider sur le runtime installé.

Les mutations de contexte distinguent l'identité `specialist-task:` portée par les plans de laboratoire de l'identité `scheduler-task:` réellement admise. La correspondance est fournie par `ResearchSpecialistSchedulerGraphProjection` et peut être vérifiée à partir des références de contexte de la tâche Scheduler. Le port SQL de mutation conserve ce lien sans dupliquer le graphe. Un fork prépare d'abord sa liaison de contexte ; sa correspondance Scheduler n'est attachée qu'après projection/admission de la nouvelle tâche par les mécanismes canoniques.
