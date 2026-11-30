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

## Déclenchement de l'analyse approfondie — raccordement restant

Le watcher actuel traite `copilot_initial` pour produire la réponse serveur.
Il ne déclenche pas encore le traitement de `copilot_refined`.

Les briques existantes pour la suite sont :

- `tools/assemble_fetched_github_research_admissibility_0287.py`, qui sait
  valider les trois artefacts Git de cadrage avec les artefacts Actions du
  `ready_run` ;
- `github_ready_run_research_admissibility_0287`, qui valide la demande
  raffinée et construit le work package ;
- `github_research_scheduler_intake_0287`, qui applique la politique
  explicite et construit la requête de route Scheduler ;
- le service de recherche `run_github_research_love_openrc_scheduler_0287.py`
  et son runtime externe injecté.

L'enchaînement automatique entre le push `copilot-refined.json` et ces
briques n'est pas encore raccordé. Il doit réutiliser l'admission et le
Scheduler canoniques : un artefact Copilot reste une proposition non fiable,
jamais une autorisation d'exécution. Aucun dispatch ou laboratoire ne doit
être lancé directement par le watcher.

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
