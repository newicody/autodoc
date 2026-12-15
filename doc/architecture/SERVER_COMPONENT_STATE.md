# État des composants et cadrage scientifique serveur

## Responsabilité et contrat

Chaque composant reste propriétaire de son état. Les informations sont obtenues par ses interfaces ; une liste de composants configurés ne prouve pas qu'ils sont disponibles ou interrogeables.

Le contrat `missipy.server.component_state_snapshot.v1` représente notamment la disponibilité, l'état de collecte, la fraîcheur, la communication, les capacités déclarées et vérifiées, les réservations, les interfaces, les statistiques d'utilisation, les données disponibles/manquantes, les représentations scientifiques, les contraintes, erreurs et provenance.

Les valeurs inconnues, indisponibles, partielles ou périmées restent explicites. Une information absente n'est jamais transformée en zéro. La capacité physique observée ne permet pas de déduire la capacité logique d'admission du Scheduler.

À l'initialisation, chaque composant vérifie lui-même les applications OpenRC, configurations, accès, répertoires et dépendances dont il a besoin. Un échec local rend cette capacité indisponible sans empêcher le Scheduler ni les composants indépendants de démarrer.

## Collecte pour l'Issue résultat

Le composant `component:git-exchange`, enregistré dans la composition canonique du Scheduler B, porte le watcher, le processeur de contexte et le récepteur des propositions Copilot. Son cycle coopératif effectue les scans Git ; il n'existe plus de tâche watcher sœur du Scheduler ni de callback injecté depuis le lanceur. À la détection de `copilot-initial.json`, le composant déclenche une collecte ponctuelle :

- compteurs du Scheduler issus de sa télémétrie ;
- contextes des composants enregistrés, demandés via `Scheduler.emit(EventType.CONTEXT_REQUEST)` et le `ContextRequestHandler` existant ;
- dernier échantillon matériel conservé par le composant collecteur, avec son horodatage, son intervalle et ses valeurs réellement observées.

Cette collecte ne lance pas une seconde mesure matérielle et ne fait pas d'appel direct aux composants. Elle distingue explicitement inconnu, non collecté, indisponible, partiel, périmé et disponible.

## Publication et réponse Copilot

Le composant Git Exchange construit le contenu de l'Issue résultat en mémoire, puis le publie dans `newicody/projects`, comme sous-issue de l'Issue initiale et élément du ProjectV2 n° 3. Le marqueur idempotent permet de retrouver une publication déjà créée et de vérifier à nouveau son rattachement. Le composant reste un producteur/transport : il ne décide ni de l'admission ni de l'exécution.

Le flux courant ne publie aucun fichier `server-response.json`. Le workflow Copilot `autodoc-copilot-server-plan.yml` lit l'Issue résultat et l'artefact initial, puis publie `copilot-server-plan.json`. Le watcher valide ce nouvel artefact et le remet à `GitExchangeServerPlanArtifactReceiver`, qui le soumet au Scheduler comme proposition non autoritative.

Le récepteur n'est pas, à lui seul, un moteur de recherche. Le handler métier lié à `Scheduler.bind_route_request_handler()` doit transformer la proposition en commande durable et la soumettre au parcours d'admission. Sans ce handler, la demande reste conservée dans la surface de réception du Scheduler et aucune recherche n'est lancée.

## Composition des logiciels spécialisés

Un logiciel tel que OpenVINO, SALOME, FreeCAD, KiCad ou un solveur n'est déclaré disponible que si le composant/laboratoire concerné a vérifié son exécutable ou son API, sa version, sa configuration et ses dépendances. Les capacités optionnelles ne sont pas chargées globalement au démarrage.

La composition actuelle et les limites des providers sont décrites dans [Laboratoires spécialisés et exécution des recherches](LABORATORIES_AND_RESEARCH_EXECUTION.md). Un catalogue de candidats ne vaut pas inventaire des logiciels installés.

## Autorité

- Copilot propose ; ses artefacts restent non fiables et non autoritatifs.
- L'Issue résultat décrit uniquement des observations réellement collectées.
- Le Scheduler décide de l'admission, de l'ordonnancement, du lancement et de la reprise.
- PostgreSQL porte l'état durable ; Qdrant est une projection/rappel reconstructible.
- EventBus transporte les messages et événements cellulaires ; il ne décide pas.
- Les laboratoires exécutent des capacités spécialisées derrière les handlers ; ils ne possèdent aucun Scheduler parallèle.
