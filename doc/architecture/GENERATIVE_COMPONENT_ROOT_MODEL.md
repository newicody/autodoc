# Modèle racine génératif des composants outils

## Statut et portée

Ce document fixe la méthode de conception avant tout portage Python. Le
périmètre couvre les composants outils et applicatifs, présents ou à concevoir.
Scheduler B et ses composants système sont explicitement hors chantier. Le
Scheduler actuel reste le runtime de référence : son architecture, ses
proxies, son bus, son Registry, son cycle de vie et ses mécanismes de ressources
ne sont pas à modifier.

Aucun code runtime n'est modifié ici.

## 1. Partir d'un composant racine

On ne commence pas par inventer une métaclasse pour chaque classe Python.
On définit d'abord un modèle racine minimal, puis on déduit les métacomposants
à partir des propriétés communes et fusionnables observées dans les composants
réels et dans les composants futurs déjà identifiés.

Le modèle racine décrit tout composant outil :

- **Identité de modèle** : identifiant stable, version, digest et provenance.
- **Identité d'instance** : component_ref, nom d'instance et éventuelle
  référence métier, sans confondre ces identités.
- **Finalité** : rôle, responsabilité, description et statut de conception.
- **Propriétés** : nom canonique, type, portée, défaut, validation, mutabilité,
  visibilité et règle de transmission.
- **Contrats I/O** : messages, opérations, schémas, résultats et erreurs
  versionnés.
- **Capacités** : capacités déclarées, disponibilité observée et permissions
  d'appel distinctes.
- **Communication** : profils d'émission/réception et besoins DataBlock décrits
  comme contrats, sans réimplémenter le transport.
- **Cycle de vie** : initialisation, finalisation et mode d'activité déclaré
  (périodique, sur demande, flux, composition).
- **Observabilité** : propriétés exposées, provenance, compteurs et événements.
- **Ressources** : exigences et limites déclaratives, séparées du placement
  et du budget effectifs.
- **Sécurité** : identité d'appelant, scopes, confiance et contraintes de
  données.
- **Compatibilité** : versions de contrats et dépendances de modèle.

La racine ne contient aucun client métier, backend, binding, connexion,
processus, tâche ou état mutable d'instance. Elle ne contient aucune propriété
du Scheduler, du Registry, de l'EventBus ou du proxy.

## 2. Déduire les métacomposants

Un métacomposant regroupe des propriétés, validations et contrats dont le sens
est réellement commun. Deux attributs de même nom ne suffisent pas à établir
une propriété commune.

| Métacomposant candidat | Propriétés structurantes | Composants candidats |
|---|---|---|
| Service | API adressable, opérations, demande/réponse, autorité de service | PostgreSQL, LLM, E5, Qdrant, services Metro Opera |
| Spécialiste | mission, objectifs, contexte de recherche, capacités requises | SDF et spécialistes futurs |
| Intégration | systèmes externes, synchronisation, provenance, artefacts | composant unifié GitHub échange/intake |
| Exécutant | tâche bornée, entrées/sorties, annulation et résultat | LocalProcess, exécutants Love |
| Observateur | source, mesures/événements, unités, horodatage, fraîcheur, rétention | KernelTelemetry, LinuxHardwareCollector |
| Laboratoire | environnement, prérequis, équipements, logiciels, capacités | ConfiguredLaboratory et futurs laboratoires |
| Composition | membres, rôles, capacités exposées et relations | Gare |
| Catalogue | entrées immuables/versionnées, définitions et capacités | Kiosk |
| Espace d'apprentissage | ressources, expériences, progression et interfaces | Relay |
| Bibliothèque de connaissances | registres, sources, provenance, index et versions | Bibliothèque |

Cette taxonomie est une hypothèse. Certains éléments seront peut-être des
facettes plutôt que des métaclasses. Le nombre de métacomposants ne doit pas
être fixé d'avance : il résultera de la matrice des propriétés.

## 3. Fusion GitExchange / Poubelle

GitExchange et Poubelle doivent former **un seul composant** d'intégration
GitHub échange/intake, avec une identité, une configuration, un contrat
cellulaire, un cycle de vie et un état de service unifiés. Il n'y aura plus
de frontière ComponentProxy entre les deux anciennes classes.

Le modèle fusionné doit couvrir leurs fonctions actuelles :

- surveillance périodique du dépôt et détection de candidats/artefacts ;
- réception et validation des artefacts d'orientation ;
- résolution de filiation des Issues et des révisions de contexte ;
- gestion de l'intake et transmission au SDF des éléments validés ;
- publication et récupération des artefacts d'échange ;
- projection ProjectV2 facultative, sans en faire une autorité d'approbation ;
- demande d'opérations locales à LocalProcess selon son contrat et ses
  autorisations explicites.

La fusion ne requiert pas une méthode monolithique. Les responsabilités
internes peuvent rester réparties entre collaborateurs privés, contrats et
facettes, mais ceux-ci appartiennent à une seule instance composant et à une
seule frontière proxy.

Le dépôt, la branche, la cadence, les identifiants ProjectV2 et les limites
sont des paramètres d'instance. Les schémas d'intake, de filiation, d'échange
et les invariants de provenance relèvent du modèle/contrat. Les compteurs,
derniers scans, reçus, erreurs et états de réconciliation sont runtime.

Le composant unifié transmet les candidats au SDF. Le SDF reste le demandeur
fonctionnel des traitements qu'il initie et garde son autonomie. La fusion
n'absorbe ni le rôle scientifique du SDF ni l'autorité du Scheduler.

## 4. Composants à inclure dès la modélisation

### Gare

Gare est un composant standard de composition, avec identité et proxy propres.
Elle compose spécialistes racines et composants outils indépendants, mais ne
possède ni les proxies, ni les états, ni le cycle de vie de ses membres.
Scheduler B continue de piloter chaque instance. `SpecialistGare` est
actuellement une dataclass historique de composition, pas encore le modèle
runtime cible.

### Metro Opera

Metro Opera est un composant indépendant qui expose ses propres services.
Le SDF et les autres composants le consomment via ses contrats cellulaires ;
ils ne l'instancient pas et ne possèdent pas son cycle de vie. Le détail des
services doit être spécifié à partir des besoins déjà établis.

### Bibliothèque

La Bibliothèque est un composant autonome indépendant, extérieur aux
laboratoires. Elle entretient ses registres de connaissances, sources,
provenances et versions. Elle n'est ni une sous-partie de chaque laboratoire
ni une base implicitement possédée par le SDF.

### Relay

Relay est la « cabane du SDF », un espace d'apprentissage fondé sur un socle
logiciel de composants. Il reste indépendant, avec identité et cycle de vie
propres. Le SDF en est utilisateur/bénéficiaire, pas propriétaire technique.
Ses fonctions métier détaillées restent à spécifier.

### Kiosk

Kiosk est le catalogue immuable et versionné des composants, capacités et
disponibilités. Il fournit une vue consultable cohérente, mais ne remplace ni
le Registry ni Scheduler B et ne devient pas un registre d'instances runtime
concurrent.

Les composants déjà présents restent également dans le périmètre : SDF,
LocalProcess, exécutants Love, autorité PostgreSQL, LLM, E5, Qdrant,
Observers et laboratoires configurés. D'autres composants outils seront
ajoutés lorsqu'ils seront confirmés par les décisions d'architecture ou les
sources du dépôt. Les composants système du Scheduler restent exclus.

## 5. Règles pour décider qu'une propriété est commune

Pour chaque propriété candidate, documenter : nom canonique, définition,
type/domaine, portée (racine, métacomposant, spécialisation, instance ou
runtime), mutabilité, défaut et origine, validation, visibilité, règle
d'héritage, résolution de conflit et composants qui prouvent son usage.

Une propriété n'est commune que si son sens est identique. Par exemple,
`interval_seconds` peut être un paramètre de cadence, mais scan de dépôt,
échantillonnage matériel et attente d'un worker n'ont pas nécessairement la
même sémantique.

Les règles possibles restent `never`, `default`, `override`,
`intersect`, `multiply` et `minimum`. Aucune propagation n'est implicite.
Les dépendances injectées, secrets, connexions, handles et états runtime ne
s'héritent jamais. Les permissions ne s'élargissent pas par héritage.

## 6. Structure logique du modèle généré

```text
ComponentRootModel
├── identity_schema
├── property_schema
├── lifecycle_contract
├── communication_contract
├── capability_schema
├── resource_requirements
├── security_contract
├── observability_schema
└── compatibility

MetacomponentModel
├── parent (racine ou métacomposant unique)
├── declared_properties
├── facets
├── validators
└── contract_extensions

ConcreteComponentModel
├── parent (métacomposant/spécialisation)
├── purpose
├── instance_configuration_schema
├── input_output_contracts
├── capabilities
├── deployment_dependencies_schema
└── version / digest

ComponentInstance
├── model_ref / version
├── component_ref
├── validated_configuration
├── injected_bindings
└── private_runtime_state
```

Cette structure est conceptuelle ; elle ne prescrit pas encore les noms des
classes Python, l'API de génération ni les descripteurs.

## 7. Frontières non négociables

Le modèle génératif ne crée, ne configure et ne remplace jamais Scheduler B,
EventBus, Dispatcher, Registry, ComponentHierarchy, ComponentProxy,
ComponentCellAccess ou ComponentDataBlockAccess. Il ne crée aucune queue,
worker, tâche, boucle d'événements, processus ou mécanisme d'admission.

La métaclasse décrit et valide la forme du composant. La fabrique de
composition instancie et configure les composants. Scheduler B les enregistre
et pilote leur cycle de vie avec le proxy existant. Ces responsabilités
restent distinctes.

## 8. Ordre de travail

1. Stabiliser le vocabulaire et les champs du modèle racine.
2. Construire une matrice de propriétés transversales prouvées par les
   composants existants et futurs.
3. Déduire les métacomposants minimaux et leurs facettes.
4. Définir héritage, validation, conflits, version et compatibilité.
5. Modéliser des cas contrastés, dont le composant GitHub fusionné, un
   Service, un Executor, un Observer et Gare.
6. Ajouter Relay, Kiosk, Metro Opera et Bibliothèque au catalogue, en
   séparant propriétés connues et points à spécifier.
7. Valider le modèle abstrait et ses cas limites avant de concevoir l'API
   Python de génération.
8. Porter ensuite les composants existants progressivement.

Scheduler B reste inchangé pendant toute la séquence. Toute adaptation
ultérieure des composants doit demeurer compatible avec le proxy et les
mécanismes actuels ; aucune refonte du noyau ne peut être introduite sous
couvert de génération de composants.
