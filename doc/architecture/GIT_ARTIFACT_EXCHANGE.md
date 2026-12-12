# Transport Git des artefacts Copilot–serveur

## Principe

Les échanges de cadrage sont asynchrones et passent par des artefacts versionnés
dans le dépôt de gestion `newicody/projects`. Aucun RPC ni canal direct de
messages Copilot–serveur n'est utilisé. Copilot publie ses artefacts par
commit/push ; le serveur les récupère depuis Git. Le serveur publie son premier
résultat comme une Issue enfant dans le ProjectV2, pas comme un artefact
`server-response.json`.

Git assure le transport et la traçabilité. À l'étape actuelle, la réception de
`copilot_refined` ne crée aucun état métier durable : aucun stockage PostgreSQL,
aucune admission, aucune commande de recherche et aucune autorisation
d'exécution ne sont produits par ce flux.

## Chemins canoniques

Pour une Issue et un cycle :

- `autodoc/exchanges/issues/<issue>/cycles/<cycle>/copilot-initial.json`
- `autodoc/exchanges/issues/<issue>/cycles/<cycle>/copilot-server-plan.json` (nouveau retour Copilot lié à l’Issue résultat)
- `autodoc/exchanges/issues/<issue>/cycles/<cycle>/copilot-refined.json` (cycles historiques)

## Premier avis — producteur existant

Le workflow source
`templates/github/projects-repository/.github/workflows/autodoc-controlled-research.yml`
réagit à `issues.opened` dans `newicody/projects`. Pour une Issue de recherche,
il construit la demande autoritative, demande le premier avis Copilot v2,
publie l'artefact initial dans Git avec `AUTODOC_EXCHANGE_GIT_TOKEN`, puis
publie un commentaire consultatif.

## Détection, collecte et publication de l’issue résultat

Le watcher Git examine l'arbre de la branche cible toutes les 30 secondes.
Cette scrutation porte uniquement sur l'index Git : aucune collecte matérielle
ou interrogation des composants n'est périodique.

À la détection d'un artefact initial sans réponse correspondante,
`GitExchangeServerProcessor` :

1. lit les compteurs du Scheduler ;
2. demande les contextes des composants par
   `Scheduler.emit(EventType.CONTEXT_REQUEST)` et le
   `ContextRequestHandler` déjà enregistré ;
3. agrège les états, en conservant les valeurs inconnues, partielles et leur
   provenance ;
4. construit en mémoire le contenu métier d'une nouvelle Issue à partir de
   l'évaluation et des observations collectées ;
5. publie cette Issue dans le dépôt `newicody/projects`, la rattache comme
   sous-issue de l'Issue initiale et l'ajoute au ProjectV2
   `newicody/projects` n° 3 ;
6. termine le cycle après confirmation de l'issue et de son rattachement au
   ProjectV2. Aucun artefact serveur intermédiaire n'est publié.

L'Issue résultat est le livrable métier : elle contient la disponibilité des
composants, les statistiques de charge observées, les données disponibles et
manquantes, les capacités vérifiées, les contraintes et leur provenance.
Elle est créée dans le dépôt du Project, jamais dans le dépôt de développement
`newicody/autodoc`.

La publication utilise un marqueur déterministe dérivé de l'artefact initial.
Une reprise retrouve l'Issue résultat existante, vérifie le rattachement au
parent et réutilise l'élément ProjectV2 au lieu de créer un doublon. Le
marqueur ne remplace pas la vérification de l'Issue parente ni la confirmation
de l'ajout au Project.

La publication de l'Issue résultat termine la collecte serveur, mais pas le
cycle de cadrage Copilot. Aucun `server-response.json` n'est écrit.

## Réponse Copilot et reprise de la recherche

Après création de l'Issue résultat, le workflow
`templates/github/projects-repository/.github/workflows/autodoc-copilot-server-plan.yml`
se déclenche sur `issues.opened` uniquement si le corps contient le marqueur
serveur. Il récupère l'artefact initial, lit l'Issue résultat, demande à Copilot
une proposition structurée et publie un nouvel artefact
`copilot-server-plan.json` dans le même répertoire Git du cycle initial. Cet
artefact doit contenir au minimum :

- `server_issue_number` et `server_issue_url` : l'Issue résultat enfant ;
- `server_issue_marker` : marqueur idempotent existant `autodoc:server-result:<24 hex>` ;
- `responds_to_issue_number` et `cycle_ordinal` : identité du cycle initial ;
- `initial_artifact_digest` : digest exact de `copilot-initial.json` ;
- `research_proposal` : objet strict contenant objectif, résultat attendu,
  besoins en ressources, composants candidats, sources, méthodes, étapes et
  critères de réussite ;
- `proposal_only: true` et `execution_authorized: false`.

Le contrat vérifie le dépôt, le rôle, le chemin, le digest du payload, le lien
vers l'artefact initial, l'identité parent/cycle, le schéma strict de la
proposition et les références de l'Issue résultat. Le watcher ne redispatche
pas l'artefact initial si ce retour est déjà présent ; il remet le nouvel
artefact à son callback dédié
`on_server_plan_artifact`. La composition du serveur doit injecter
`GitExchangeServerPlanArtifactReceiver` dans ce callback. Le récepteur le
soumet ensuite au Scheduler avec `SCHEDULER_ROUTE_REQUEST`, en conservant
l'artefact et ses références dans l'enveloppe.

Cette remise en file est une entrée de recherche consultative, pas une commande
d'exécution. Le gestionnaire Scheduler par défaut conserve la demande dans
`received_route_requests` ; un handler métier doit être lié via
`Scheduler.bind_route_request_handler()` pour la transformer en travail de
recherche durable. En l'absence de ce délégué, l'artefact est bien détecté,
validé et remis au Scheduler, mais aucune recherche n'est lancée ni persistée.
Le Scheduler et ses handlers restent responsables de l'admission, de
l'autorisation et du dispatch. Le plan Copilot ne peut pas modifier les
capacités observées dans l'Issue résultat, ni déclarer une ressource disponible
sans preuve, ni autoriser une exécution. Le digest et les liens d'Issue
assurent l'intégrité de la chaîne, mais ne remplacent pas la vérification
cryptographique de l'identité Copilot : cette dernière n'est pas encore
raccordée au watcher et reste une limite explicite.

Les mesures physiques n'infèrent jamais la capacité logique d'admission du
Scheduler. Aucun transport ou orchestrateur supplémentaire n'est introduit.

## Artefacts raffinés historiques

Le workflow historique
`templates/github/projects-repository/.github/workflows/autodoc-copilot-refinement.yml`
et le récepteur `GitExchangeRefinedArtifactReceiver` restent présents pour
les anciens cycles qui possèdent déjà leur chaîne complète d'artefacts.
Ils ne sont plus déclenchés par le flux serveur courant : celui-ci ne publie
pas de `server-response.json` et termine son travail sur l'Issue ProjectV2.
Aucun nouvel artefact `copilot-refined.json` n'est attendu dans ce flux.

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


## Identité cryptographique et permissions locales

Le transport Git reste inchangé et ne constitue pas une preuve d'identité. Chaque
artefact Copilot entrant doit porter une preuve de signature liée à une clé
publique. Le serveur vérifie cryptographiquement cette preuve avant toute
collecte de contexte, préparation de ressource ou admission.

Le modèle d'identité ne dépend pas d'OpenID Connect ni d'un fournisseur
d'identité central. Une empreinte de clé publique est associée localement à un
principal Autodoc (utilisateur ou compte technique), puis à zéro ou plusieurs
groupes. Les permissions sont attribuées aux groupes et peuvent être complétées
par des permissions directes du principal. L'absence d'association, une
association désactivée ou une permission absente entraîne un refus par défaut.

XKMS peut être utilisé comme mécanisme ouvert de publication, découverte ou
résolution de clés publiques. Il n'est ni l'autorité des permissions Autodoc,
ni une preuve de possession de la clé privée. La vérification de signature
reste obligatoire ; la clé publique déclarée dans un artefact n'est jamais
acceptée sur simple déclaration. Les clés et leurs sources de confiance sont
validées selon une politique locale, avec possibilité de cache, d'expiration et
de révocation. Une source XKMS distante ne doit pas être appelée sans limites
ni être considérée comme autorité de groupe.

L'identité cryptographique est stable entre l'artefact initial et l'artefact
raffiné. Le second artefact doit être signé à nouveau et rester lié au premier
par les références et digests de la chaîne. Le serveur vérifie à nouveau la
signature et réévalue les permissions sur l'action précise ; la continuité
d'identité ne vaut pas autorisation permanente.

Les permissions distinguent au minimum :
- la soumission d'un cadrage initial ;
- la consultation des capacités et ressources ;
- la préparation anticipée de ressources ;
- la soumission d'une demande raffinée ;
- l'autorisation de traitement/exécution.

La première authentification peut autoriser la collecte de contexte et une
préparation anticipée strictement bornée. Elle ne permet pas de lancer une
inférence de recherche ni de dispatcher un laboratoire. Le serveur peut
identifier des modèles, index Qdrant, données et composants candidats, vérifier
leur disponibilité et préparer des ressources réutilisables. Le Scheduler
reste seul décisionnaire de l'admission et de l'exécution après réception et
validation de la demande raffinée.

## Préparation anticipée et chemin de données

La préparation anticipée est opportuniste, bornée et non autoritative. Elle
peut réutiliser les contrats et adaptateurs existants :
- PostgreSQL reste l'autorité durable des données et références ;
- Qdrant reste une projection vectorielle de rappel, réhydratable depuis SQL ;
- OpenVINO exécute les modèles et produit notamment les embeddings E5 ;
- la RAM héberge les données de travail et les buffers réutilisables ;
- memfd/DataHandle transporte les références et blocs volumineux selon les
  mécanismes déjà présents ;
- NVMe sert au stockage durable et au préchargement asynchrone, pas au chemin
  critique de chaque échange.

La préparation peut charger ou compiler un modèle candidat, vérifier une
collection Qdrant, résoudre les références de données et préparer des buffers.
Elle doit respecter des limites de mémoire, de durée de vie, de concurrence et
de portée projet. Une ressource préparée n'est ni une admission ni une
autorisation d'exécution. À réception de l'artefact raffiné, le Scheduler
réévalue le besoin réel et décide de réutiliser, compléter ou libérer cette
préparation.

## Séquence d'autorité

1. Vérifier la signature et résoudre la clé vers un principal local.
2. Calculer les permissions effectives depuis les groupes et permissions
   directes, dans le périmètre du dépôt/projet.
3. Autoriser séparément la collecte et la préparation anticipée.
4. Publier la réponse serveur avec capacités, ressources, provenance et état
   de préparation, sans autoriser l'exécution.
5. Vérifier la signature du raffinement, son identité, sa chaîne et ses droits.
6. Transmettre la demande validée au Scheduler ; lui seul décide du traitement.

La vérification cryptographique, la résolution XKMS et la politique locale
d'accès sont des responsabilités séparées. Aucun de ces mécanismes ne devient
un nouvel orchestrateur, registre de composants ou Scheduler parallèle.


## État de raccordement dans le code actuel

Le modèle de signature et de permissions décrit ci-dessus est la cible
architecturale. Son état d'implémentation doit être lu séparément :

- `src/contracts/artifact_security.py` fournit les contrats de preuve,
  canonicalisation, empreinte de clé, protocole de vérification et politique
  locale principal/groupes/permissions ;
- aucune implémentation cryptographique concrète du protocole de vérification
  n'est raccordée au watcher ou au récepteur ;
- aucune résolution XKMS n'est intégrée ; XKMS reste une possibilité
  optionnelle de découverte/résolution de clés, jamais une autorité de droits ;
- le watcher et `GitExchangeServerProcessor` traitent actuellement les
  enveloppes Git sans exiger une preuve de signature ;
- `GitExchangeRefinedArtifactReceiver` valide l'enveloppe, le dépôt, le rôle,
  l'horodatage et le payload, puis émet `SCHEDULER_ROUTE_REQUEST` ;
- le handler natif conserve ensuite l'événement dans
  `Scheduler.received_route_requests`, en mémoire du processus. Sans délégué
  métier lié, ce chemin ne persiste pas la demande dans PostgreSQL et ne lance
  pas de recherche.

La vérification cryptographique avant collecte, la réévaluation des permissions
avant admission et la liaison des clés publiques aux principaux/groupes locaux
restent donc à raccorder. La présence des contrats et de la politique ne doit
pas être présentée comme une authentification déjà active.
