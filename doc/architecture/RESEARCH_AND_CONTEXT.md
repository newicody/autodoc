# Recherche et contexte

`src/context/` regroupe les services qui construisent, enrichissent, stockent, réhydratent et projettent le contexte de recherche. `src/experts/` et `src/policy/` apportent des capacités spécialisées et décisions consommées par les compositions.

Les capacités présentes couvrent l'ingestion et la revue de sources, la mémoire/contexte, les références durables et la réhydratation, les laboratoires/spécialistes, l'agrégation et la provenance des évidences, ainsi que les intégrations GitHub/Projects/Copilot. Un contrat ou un adaptateur ne prouve pas que le provider externe est configuré ou disponible.

Les laboratoires sont des cadres d'exécution spécialisés, pas des orchestrateurs. Ils réutilisent le Scheduler canonique, les contrats de visite et de transfert, les handlers et les providers explicitement composés. Aucun laboratoire ne crée son propre Scheduler, queue, EventBus, Dispatcher ou registre. Voir [Laboratoires spécialisés et exécution des recherches](LABORATORIES_AND_RESEARCH_EXECUTION.md).

## Cadrage Copilot et itérations

Le flux courant est asynchrone et versionné dans le dépôt `newicody/projects` :

1. Copilot publie `copilot-initial.json` dans le cycle Git de l'Issue initiale.
2. Le serveur collecte les contextes via le Scheduler, puis publie son évaluation comme Issue enfant dans le ProjectV2 `newicody/projects` n° 3. Il ne publie pas `server-response.json`.
3. Le workflow Copilot lit l'Issue résultat et l'artefact initial, puis publie `copilot-server-plan.json` dans le même cycle.
4. Le watcher valide l'identité, le digest et la filiation, puis remet le plan à `GitExchangeServerPlanArtifactReceiver`.
5. Le récepteur soumet une demande consultative au Scheduler. Cela ne crée pas à lui seul une commande de recherche durable ni une exécution.

Le plan Copilot est une proposition non fiable. Le Scheduler reste l'autorité d'admission, de politique, de priorité, de lancement et de reprise. Le raccordement du callback du watcher et du handler métier qui transforme le plan en commande durable doit être vérifié dans la composition installée.

## Recherches durables et laboratoires

Une commande durable est décomposée en graphe de tâches typées. Le Scheduler vérifie les dépendances, budgets et ressources, crée les tentatives, instancie les handlers depuis les bindings explicites, exécute les capacités bornées puis persiste les issues dans PostgreSQL. Qdrant demeure une projection/rappel reconstructible. Les laboratoires exécutent les capacités métier derrière les handlers ; ils ne choisissent ni la tâche suivante ni les politiques de reprise.

Les contrats existants distinguent commande, tâche, tentative, visite de laboratoire, spécialiste portable, conversation et artefact d'évidence. Les échanges entre laboratoires conservent références, digests, provenance, corrélation et route de retour. Les détails de composition, de gestion des processus scientifiques, d'actualisation et d'annulation sont dans le document des laboratoires.

## Actualisation, annulation et fraîcheur

Une actualisation significative crée une nouvelle révision immuable de la recherche. Elle n'écrase pas une commande ni une tentative en cours. Le Scheduler peut demander l'annulation des tâches devenues obsolètes et conserver les résultats déjà terminés qui restent valides. Les tâches indépendantes non invalidées peuvent continuer.

Le modèle Scheduler connaît les états `PAUSED`, `CANCELLED` et `TIMED_OUT`, et le service d'exécution accepte un signal d'annulation coopératif. Cela n'établit pas encore l'arrêt effectif des processus externes : chaque provider local doit fermer et récolter les processus qu'il a lancés. Les recherches longues doivent exposer des checkpoints et budgets bornés pour permettre une interruption et une reprise sûres.

Les données d'autres laboratoires peuvent être moins fraîches que leur état courant. Chaque résultat conserve sa version, sa date d'observation, son digest et sa provenance. Une donnée périmée ou inconnue ne devient jamais une valeur nulle ou une capacité disponible par défaut.

## Autorité et persistance

- PostgreSQL est l'autorité durable des commandes, graphes, transitions, tentatives et résultats.
- Qdrant est une projection/rappel reconstructible, jamais l'autorité.
- EventBus transporte les messages cellulaires et les événements observables ; il ne décide pas.
- Les corps de données métier sont transférés par les blocs memfd selon le contrat commun ; les événements de contrôle restent légers.
- Les laboratoires et spécialistes ne possèdent aucune autorité de scheduler ou de sécurité.
- Copilot conseille ; l'opérateur exprime son intention ; le Scheduler décide.
