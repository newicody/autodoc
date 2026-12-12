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
6. publie ensuite `server-response.json`, artefact de transport qui déclenche
   le workflow existant de reformulation Copilot.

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

L'ordre est volontaire : l'Issue résultat et son rattachement sont confirmés
avant la publication de `server-response.json`. Le watcher considère cet
artefact comme le marqueur d'achèvement de cette phase ; une erreur de
publication de l'Issue ne doit donc jamais laisser cet artefact derrière elle.

Le `server-response.json` reste un artefact de transport corrélé pour le
workflow Copilot. Ce n'est pas le résultat métier final et il ne remplace pas
l'Issue dans l'arborescence du Project. Les mesures physiques n'infèrent jamais
la capacité logique d'admission du Scheduler. Aucun protocole supplémentaire
n'est introduit.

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
