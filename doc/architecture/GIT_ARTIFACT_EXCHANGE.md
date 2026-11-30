# Transport Git des artefacts Copilot–serveur

## Principe

Les échanges de cadrage sont asynchrones et passent par des artefacts versionnés
dans le dépôt de gestion `newicody/projects`. Aucun RPC ni canal direct de
messages Copilot–serveur n'est utilisé. Chaque producteur publie un nouvel
artefact par commit/push ; le consommateur le récupère depuis Git.

Git assure le transport et la traçabilité. À l'étape actuelle, la réception de
`copilot_refined` ne crée aucun état métier durable : aucun stockage PostgreSQL,
aucune admission, aucune commande de recherche et aucune autorisation
d'exécution ne sont produits par ce flux.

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

## Détection et réponse serveur

Le watcher Git examine l'arbre de la branche cible toutes les 30 secondes.
Cette scrutation porte uniquement sur l'index Git : aucune collecte matérielle
ou interrogation des composants n'est périodique.

À la détection d'un artefact initial sans réponse correspondante,
`GitExchangeServerProcessor` :

1. lit les compteurs du Scheduler ;
2. collecte une fois les mesures Linux disponibles et publie les
   `CellState` matérielles sur l'EventBus pour les observateurs ;
3. interroge les proxies enregistrés par `EventBus.request()` avec le message
   cellulaire existant `component.context.request` ;
4. agrège les états, en conservant les valeurs inconnues, partielles et leur
   provenance ;
5. publie `server-response.json` dans Git après validation de sa corrélation.

Les composants restent propriétaires de leurs réponses. Les mesures physiques
n'infèrent jamais la capacité logique du Scheduler. Aucun protocole
supplémentaire n'est introduit.

## Reformulation Copilot et réception

Le workflow
`templates/github/projects-repository/.github/workflows/autodoc-copilot-refinement.yml`
réagit au push de `server-response.json`, récupère l'avis initial et la
réponse serveur, demande une reformulation puis publie
`copilot-refined.json`. Il ne se relance pas sur son propre artefact.

Le watcher ne transmet l'artefact raffiné au récepteur que lorsque les
artefacts initial et réponse serveur du même cycle sont présents. Le
`GitExchangeRefinedArtifactReceiver` valide l'enveloppe, le dépôt, le rôle,
l'horodatage UTC et le payload, puis émet un `EventType.SCHEDULER_ROUTE_REQUEST`
avec `Scheduler.emit()`. L'enveloppe complète est conservée comme payload,
avec l'identifiant d'artefact comme corrélation et l'Issue/le cycle en
métadonnées.

Le Scheduler applique sa politique normale, place l'événement dans sa file,
puis son handler de routage le conserve en mémoire dans
`Scheduler.received_route_requests`. Le rejeu d'un artefact déjà traité est
ignoré par le watcher pendant la durée de vie du processus.

Cette étape s'arrête volontairement à la réception. Elle ne relance pas le
fetch GitHub Actions, n'assemble pas de `ready_run`, n'évalue pas
l'admissibilité d'une recherche, ne construit pas de commande Scheduler, ne
fait aucune écriture PostgreSQL, n'appelle pas OpenVINO et ne dispatche aucun
laboratoire.

## Responsabilités de processus

OpenRC démarre et arrête le processus du Scheduler. La composition applicative
du point d'entrée lance séparément le watcher Git en parallèle du service
Scheduler ; le service de cycle de vie OpenRC ne connaît pas le watcher et ne
l'orchestre pas. La veille reste silencieuse entre deux scans Git.

Le Scheduler demeure l'unique autorité pour exploiter ultérieurement la
requête raffinée, notamment son traitement avec OpenVINO, l'évaluation selon
les cellules et le dispatch vers les laboratoires. À cette étape, le handler
de routage ne fait que conserver l'événement reçu en mémoire : aucun handler
métier de recherche n'est appelé.

## Intégrité et sécurité

Le contrat `missipy.github.git_artifact_exchange_envelope.v1` lie le dépôt,
l'Issue, le cycle, le rôle, le producteur, l'horodatage, le payload, son digest
SHA-256, le chemin canonique et les références/digests de l'artefact précédent.
Les artefacts Copilot restent non fiables et non autoritatifs. Aucun artefact
n'autorise l'exécution.

## Authentification

Dans le dépôt cible `newicody/projects`, les workflows utilisent les secrets
`AUTODOC_EXCHANGE_GIT_TOKEN` et `AUTODOC_ISSUE_COMMENT_TOKEN`. Le service
local utilise l'authentification GitHub CLI du compte de service ; aucun jeton
n'est versionné.
