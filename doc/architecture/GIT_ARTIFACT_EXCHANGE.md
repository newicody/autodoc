# Transport Git des artefacts Copilot–serveur

## Principe

Les échanges de cadrage sont asynchrones et passent par des artefacts versionnés
dans le dépôt de gestion `newicody/projects`. Aucun RPC ni canal direct de
messages Copilot–serveur n'est utilisé. Chaque producteur publie un nouvel
artefact par commit/push ; le consommateur le récupère depuis Git.

Git assure le transport et la traçabilité des artefacts. PostgreSQL reste
l'autorité durable de l'état métier. Les artefacts GitHub Actions sont des
supports temporaires du workflow et ne remplacent pas le dépôt Git.

## Chemins canoniques

Pour une Issue et un cycle :

- `autodoc/exchanges/issues/<issue>/cycles/<cycle>/copilot-initial.json`
- `autodoc/exchanges/issues/<issue>/cycles/<cycle>/server-response.json`
- `autodoc/exchanges/issues/<issue>/cycles/<cycle>/copilot-refined.json`

## Premier avis — producteur existant

Le workflow source
`templates/github/projects-repository/.github/workflows/autodoc-controlled-research.yml`
réagit à `issues.opened` dans `newicody/projects`. Pour une Issue de recherche,
il construit la demande autoritative, demande le premier avis Copilot v2,
publie l'artefact initial dans Git avec `AUTODOC_EXCHANGE_GIT_TOKEN`, puis
publie un commentaire consultatif.

Le sous-parcours initial a été validé historiquement : publication Git,
validation/restauration de l'enveloppe, rejeu identique sans écrasement et
commentaire. Cette validation ne prouve pas l'activation du bundle dans le
dépôt cible à l'instant présent.

## Détection et réponse serveur

Le service OpenRC `autodoc-scheduler-core` peut maintenant activer
`GitExchangeArtifactWatcher`. Il examine l'arbre Git de la branche cible
toutes les 30 secondes, repère les artefacts `copilot_initial` sans
`server_response` correspondant et ignore les cycles déjà répondus. Ce délai
ne s'applique qu'à l'index Git : aucune collecte matérielle ou interrogation
des composants n'est périodique.

À la détection d'un artefact initial, `GitExchangeServerProcessor` :

1. lit les compteurs du Scheduler ;
2. collecte une fois les mesures Linux disponibles et publie les
   `CellState` matérielles sur l'EventBus pour les observateurs ;
3. interroge chaque proxy présent dans le registre par
   `EventBus.request()` avec le message cellulaire existant
   `component.context.request` ;
4. agrège les états, en conservant les valeurs inconnues, partielles et leur
   provenance ;
5. appelle `tools/publish_git_exchange_server_response.py`, qui valide la
   corrélation initiale et publie `server-response.json` dans Git.

Aucun protocole de communication supplémentaire n'est introduit. Les
composants restent propriétaires de leurs réponses. Les mesures physiques
n'infèrent jamais la capacité logique du Scheduler.

**Limite actuelle de la composition OpenRC :** le Scheduler autonome est
construit avec un registre vide et ne charge pas les services gérés. En
l'absence de proxies enregistrés, le rapport ne contient donc que l'état du
Scheduler et les observations matérielles Linux. Les états OpenVINO, SALOME et
des autres logiciels n'apparaîtront qu'une fois leurs composants réellement
composés et enregistrés ; aucun état n'est inventé.

La veille utilise le dépôt privé `newicody/projects`, branche par défaut
`master`, et l'authentification GitHub CLI du compte de service. Si l'accès
GitHub échoue, l'artefact reste en attente et sera réessayé au prochain scan.

## Reformulation Copilot

Le workflow source
`templates/github/projects-repository/.github/workflows/autodoc-copilot-refinement.yml`
réagit au push de `server-response.json`, récupère l'avis initial et la
réponse serveur, demande une seule reformulation puis publie
`copilot-refined.json`. Le workflow source ne se relance pas sur son propre
artefact raffiné.

La présence du workflow dans le bundle source ne prouve pas qu'il est installé
et activé dans le dépôt cible ni que la chaîne serveur → Copilot est validée
en exploitation.

## Déclenchement de l'analyse approfondie — admission raccordée

Le watcher traite également `copilot_refined`, mais uniquement si les
artefacts initiaux et réponse serveur du même cycle existent. La même veille
Git de 30 secondes détecte les deux types d'artefacts ; elle ne sonde jamais
les composants en arrière-plan.

À la détection d'un artefact raffiné, `GitExchangeRefinedResearchProcessor` :

1. relance une lecture bornée des artefacts GitHub Actions ;
2. sélectionne exactement le `ready_run` dont la demande autoritative porte
   le même numéro d'Issue ;
3. récupère les trois artefacts Git du cycle ;
4. vérifie que l'artefact raffiné relu possède le même `artifact_ref` et le
   même digest que celui qui a déclenché le traitement ;
5. réutilise `assemble_ready_run_and_evaluate_research_admissibility`, qui
   valide la filiation initiale → réponse serveur → reformulation, puis
   construit et évalue le work package ;
6. réutilise la politique automatique explicite et l'adaptateur d'intake
   Scheduler existant ;
7. construit une commande GitHub Research typée avec un budget borné et la
   persiste dans les tables relationnelles PostgreSQL existantes.

La commande persistée est idempotente : un rejeu du même artefact reconstruit
la même identité/digest et PostgreSQL retourne l'état durable existant. Les
artefacts Copilot restent non fiables ; seul le résultat de validation et la
politique d'admission peuvent produire une commande autorisée.

**Limite d'exécution à ne pas masquer :** cette intégration s'arrête à la
persistance de la commande typée. Elle ne crée pas elle-même une tâche dans le
graphe durable, ne fait aucun dispatch et ne lance aucun laboratoire. Le
Scheduler autonome `autodoc-scheduler-core` reste volontairement core-only,
avec un registre vide et sans runtime de recherche. La consommation de cette
commande par le graphe durable et son exécution nécessitent la composition
effective du runtime de recherche PostgreSQL et de ses handlers dans le
service canonique `run_github_research_love_openrc_scheduler_0287.py`.
Aucune commande n'est considérée comme exécutée avant que ce service ne
confirme son admission et son état durable.

Les configurations d'accès Actions (`AUTODOC_EXCHANGE_PROJECT_CONFIG`,
`AUTODOC_EXCHANGE_FETCH_CONFIG`) et la configuration PostgreSQL
(`AUTODOC_LOVE_INSTALLED_RUNTIME_CONFIG`) sont des prérequis explicites.
Sans elles, le traitement de `copilot_refined` reste désactivé ; les
exemples de configuration du dépôt ne sont pas utilisés automatiquement car
ils ciblent d'autres projets/workflows.

## Intégrité et sécurité

Le contrat `missipy.github.git_artifact_exchange_envelope.v1` lie le dépôt,
l'Issue, le cycle, le rôle, le producteur, l'horodatage, le payload, son digest
SHA-256, le chemin canonique et les références/digests de l'artefact précédent.

- Même chemin et même digest : rejeu idempotent.
- Même chemin et contenu différent : collision, écrasement interdit.
- Correction : nouveau cycle/révision avec filiation explicite.

Les artefacts Copilot restent non fiables et non autoritatifs. Aucun artefact
n'autorise l'exécution.

## Authentification

Dans le dépôt cible `newicody/projects`, les workflows utilisent les secrets
`AUTODOC_EXCHANGE_GIT_TOKEN` (Contents read/write) et
`AUTODOC_ISSUE_COMMENT_TOKEN` (Issues read/write). Le service OpenRC local
utilise l'authentification GitHub CLI du compte de service ; aucun jeton n'est
versionné.

## Validation

Les tests unitaires du watcher et du processeur sont ajoutés. Ils n'ont pas
encore été exécutés dans l'environnement local de déploiement. La validation
d'exploitation doit couvrir la détection en 30 secondes, la réponse Git, le
rejeu après redémarrage, la réaction Copilot et le futur passage de l'artefact
raffiné vers l'admission Scheduler.
