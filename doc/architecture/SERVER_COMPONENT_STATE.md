# État des composants et cadrage scientifique serveur

## Responsabilité

Chaque composant reste propriétaire de son état. Les informations sont
obtenues par ses interfaces ; une liste de composants configurés ne prouve
pas qu'ils sont disponibles ou interrogeables.

Le contrat `missipy.server.component_state_snapshot.v1` représente notamment :

- disponibilité et état de collecte ;
- fraîcheur et date d'observation ;
- état de communication ;
- capacités déclarées et vérifiées ;
- réservations et interfaces ;
- statistiques d'utilisation propres au composant ;
- données disponibles et manquantes ;
- représentations scientifiques supportées ou non ;
- contraintes, erreurs et provenance.

Les valeurs inconnues, indisponibles, partielles ou périmées restent explicites.
Une information absente n'est jamais transformée en zéro.

À l'initialisation, chaque composant vérifie lui-même les applications OpenRC,
configurations, accès et répertoires dont il dépend. Les résultats sont exposés
dans son contexte et ses états cellulaires. Un échec local ne doit pas empêcher
le Scheduler ni les composants indépendants de démarrer. Le hook
`Component.initialize()` fournit le point de cycle de vie pour ces contrôles ;
il ne définit pas un protocole de dépendances supplémentaire.

## Collecte déclenchée par artefact

`GitExchangeArtifactWatcher` surveille uniquement l'arbre Git du dépôt
d'échange toutes les 30 secondes. Lorsqu'un `copilot_initial` sans réponse
associée est découvert, `GitExchangeServerProcessor` déclenche une collecte
ponctuelle :

- compteurs internes du Scheduler ;
- échantillon matériel Linux et publication des `CellState` correspondants
  sur l'EventBus ;
- demandes de contexte aux proxies enregistrés, par
  `EventBus.request()` et le message cellulaire existant
  `component.context.request`.

Aucune mesure de composant n'est prise pendant les périodes d'inactivité.
Les requêtes cellulaires utilisent les boîtes de réception des
`ComponentProxy` déjà existants. Une absence de réponse ou de fraîcheur reste
visible dans le snapshot.

La composition autonome actuelle conserve volontairement un registre vide :
les services gérés ne sont pas chargés au démarrage du noyau. En conséquence,
le collecteur peut actuellement renseigner le Scheduler et le matériel Linux,
mais ne peut pas déclarer OpenVINO, SALOME ou un autre logiciel disponible
tant que leurs proxies ne sont pas composés et enregistrés.

## Agrégation

`build_server_scientific_framing_assessment` agrège uniquement les
instantanés qui lui sont fournis. Il ne consulte pas lui-même les backends et
n'invente aucune observation. Il conserve les références de source et les
dates, sépare les statistiques d'utilisation, et dégrade la cohérence globale
si un état est partiel, inconnu, périmé, indisponible ou en erreur.

L'agrégateur ne déduit jamais la capacité d'admission du Scheduler depuis les
mesures CPU/GPU/RAM. La capacité logique relève des données du Scheduler ;
la télémétrie matérielle reste une observation distincte.

## Publication et suite du cycle

Le processeur initial appelle le publisher Git après la collecte et publie une
réponse corrélée à l'artefact initial. Le push de `server-response.json`
déclenche le workflow Copilot de reformulation si ce workflow est installé et
activé dans le dépôt cible.

Dans le parcours Git décrit par
`GitExchangeArtifactWatcher` et
`GitExchangeRefinedArtifactReceiver`, le watcher transmet l'artefact raffiné
lorsque les trois artefacts du même cycle sont présents. Le récepteur valide
l'enveloppe, le dépôt, le rôle, l'horodatage UTC et le payload, puis émet un
`EventType.SCHEDULER_ROUTE_REQUEST` avec `Scheduler.emit()`.

Le handler natif du Scheduler place l'événement dans
`Scheduler.received_route_requests`, un dictionnaire en mémoire du processus.
En l'absence de délégué métier explicitement lié, le parcours s'arrête là :
aucune admissibilité de recherche, aucune création de commande SQL, aucune
persistance PostgreSQL et aucun dispatch de laboratoire ne découlent de ce
récepteur. Un redémarrage du processus perd cette conservation en mémoire.
La validation de l'enveloppe Git n'est pas une vérification cryptographique de
signature ; le raccordement du vérificateur défini par le contrat de sécurité
reste à faire.

### Parcours de recherche ready_run distinct

Le dépôt contient également un ensemble séparé de modules 0287 pour le
parcours GitHub Actions `ready_run` : scan/fetch du triplet d'artefacts,
assemblage et admissibilité, politique d'admission, construction d'une
commande Scheduler typée, persistance des commandes et états dans PostgreSQL,
puis runtime externe qui réclame les commandes et exécute des cycles bornés
sur le Scheduler canonique.

Ce second parcours n'est pas appelé automatiquement par
`GitExchangeRefinedArtifactReceiver`. Ses unités sont présentes et certaines
sont reliées dans des scénarios/acceptances dédiés, mais leur activation en
service dépend de la composition applicative et des configurations explicites
(`AUTODOC_EXCHANGE_PROJECT_CONFIG`,
`AUTODOC_EXCHANGE_FETCH_CONFIG`,
`AUTODOC_LOVE_INSTALLED_RUNTIME_CONFIG`). Les exemples versionnés ne sont pas
des configurations de production par défaut. Il faut donc distinguer
l'existence de ce pipeline du raccordement du flux Git initial/réponse/raffiné.

Ce traitement ne doit pas créer un Scheduler, un Dispatcher ou un orchestrateur
parallèle : le runtime externe coopère avec le Scheduler canonique déjà injecté.
PostgreSQL reste l'autorité durable des commandes et états ; Qdrant reste une
projection reconstructible.

## Autorité

- L'avis initial et la reformulation Copilot restent non fiables et non
  autoritaires.
- La réponse serveur décrit cohérence, données, capacités, contraintes,
  provenance et fraîcheur ; elle n'autorise jamais l'exécution.
- L'admission et l'ordonnancement restent sous l'autorité du Scheduler
  canonique.
- EventBus transporte les messages et observations ; il ne décide pas.
- VisPy observe ; il n'ordonnance pas.
