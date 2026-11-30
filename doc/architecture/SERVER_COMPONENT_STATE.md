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

Le processeur appelle le publisher Git existant après la collecte et publie
une seule réponse corrélée à l'artefact initial. Le push de
`server-response.json` déclenche le workflow Copilot de reformulation si ce
workflow est installé et activé dans le dépôt cible.

Le watcher détecte ensuite `copilot-refined.json` lorsque les deux artefacts
précédents du même cycle sont présents. Le processeur de reformulation :

- relit les artefacts GitHub Actions et sélectionne le `ready_run` de la même
  Issue ;
- récupère et vérifie la chaîne Git initiale/réponse/reformulation, en
  comparant le digest détecté au digest relu ;
- réutilise l'assemblage, l'admissibilité, la politique et l'intake Scheduler ;
- construit une commande de recherche typée avec budget explicite ;
- persiste cette commande dans l'autorité relationnelle PostgreSQL.

Ce traitement ne lance pas lui-même l'analyse approfondie. Il ne crée pas de
tâche dans le graphe Scheduler, ne dispatch pas de handler et ne démarre pas de
laboratoire. L'exécution nécessite la composition effective du runtime de
recherche et de ses handlers dans le service canonique. Le Scheduler core-only
reste indépendant et ne consomme pas implicitement cette commande.

Le traitement raffiné est désactivé tant que les chemins de configuration
`AUTODOC_EXCHANGE_PROJECT_CONFIG`, `AUTODOC_EXCHANGE_FETCH_CONFIG` et
`AUTODOC_LOVE_INSTALLED_RUNTIME_CONFIG` ne sont pas fournis. Les exemples
versionnés ne sont pas utilisés par défaut car ils ciblent d'autres projets.

## Autorité

- L'avis initial et la reformulation Copilot restent non fiables et non
  autoritaires.
- La réponse serveur décrit cohérence, données, capacités, contraintes,
  provenance et fraîcheur ; elle n'autorise jamais l'exécution.
- L'admission et l'ordonnancement restent sous l'autorité du Scheduler
  canonique.
- EventBus transporte les messages et observations ; il ne décide pas.
- VisPy observe ; il n'ordonnance pas.
