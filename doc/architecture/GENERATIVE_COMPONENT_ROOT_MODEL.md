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
- **Propriétés et accès étendus** : nom canonique, type, portée, défaut,
  validation, mutabilité, visibilité, opérations d'accès autorisées et règle de
  transmission.
- **Contrats d'invocation** : méthodes exposées, signatures fortement typées,
  préconditions, résultats, erreurs, mode d'exécution (local, coroutine,
  générateur coopératif ou demande cellulaire) et permissions associées.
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
| Composition | membres, rôles, capacités exposées et relations | autres compositions si un contrat commun est démontré ; pas Gare |
| Catalogue | entrées immuables/versionnées, définitions et capacités | Kiosk |
| Espace d'apprentissage | ressources, expériences, progression et interfaces | Relay |
| Bibliothèque de connaissances | registres, sources, provenance, index et versions | Bibliothèque |

Cette taxonomie est une hypothèse. Certains éléments seront peut-être des
facettes plutôt que des métaclasses. Le nombre de métacomposants ne doit pas
être fixé d'avance : il résultera de la matrice des propriétés.

## 3. Séparation Git Exchange / Poubelle

Git Exchange et Poubelle sont **deux composants standard distincts**. Ils
conservent chacun leur identité, leur modèle génératif, leur configuration,
leur état, leur cycle de vie et leur propre frontière `ComponentProxy`. La
similarité de certaines opérations GitHub ne justifie ni leur fusion ni une
métaclasse commune créée uniquement pour regrouper leurs noms.

- **Git Exchange** surveille le dépôt d'échange, vérifie la provenance et
  l'intégrité des artefacts Git, collecte les contextes Scheduler requis,
  publie les artefacts d'échange et transmet les candidats vérifiés au SDF.
- **Poubelle** possède l'intake GitHub : lectures REST/GraphQL nécessaires,
  vérification de filiation des Issues, persistance/readback des révisions
  d'intake et réconciliation du statut ProjectV2.
- **SDF** est le spécialiste scientifique de Gare. Il conserve son identité
  runtime propre lorsqu'il est déployé comme composant. Dans le flux
  actuellement raccordé, Git Exchange lui transmet le candidat par
  `CELL_MESSAGE`, puis le SDF adresse à Poubelle une demande d'intake par le
  même chemin cellulaire canonique.
- **LocalProcess** reste un composant distinct chargé de l'exécution locale
  contrôlée. Les deux composants Git l'appellent par son interface cellulaire
  et ne lancent pas eux-mêmes de processus.

Les méthodes réellement communes peuvent être extraites en contrats ou
utilitaires neutres, ou placées dans le composant qui porte leur responsabilité
métier. Cette factorisation ne fusionne ni les identités Component ni les
modèles Git Exchange et Poubelle.

Les paramètres d'instance restent propres à chaque composant : dépôt/branche/
cadence pour Git Exchange ; dépôt, révision de base, association ProjectV2 et
cadence de réconciliation pour Poubelle. Les compteurs, scans, reçus, erreurs
et états de réconciliation restent runtime.

## 4. Composants à inclure dès la modélisation

### Gare

Gare est un laboratoire à part entière, au même niveau que les autres
laboratoires configurés. Son profil et son catalogue de logiciels sont
déclarés dans `config/components.ini`, sous
`[laboratories][gare]`. Elle relève du modèle génératif commun des
laboratoires et de sa spécialisation versionnée `model:missipy.laboratory.gare`.

Gare est le laboratoire de développement du SDF et du reste du projet.
Le SDF est le spécialiste de Gare : son appartenance au laboratoire est une
relation de composition métier explicite, et non une simple destination de
visite occasionnelle. Cette relation ne fusionne toutefois pas leurs modèles,
leurs propriétés, leurs variables, leurs configurations ou leurs identités.

Le SDF conserve son modèle de spécialiste et son identité runtime propres.
Lorsqu'il est déployé comme composant, il possède donc son instance
`Component` et son `ComponentProxy` ; Gare reste de son côté le composant
Laboratoire. Cette séparation runtime ne retire pas le SDF de Gare et ne
transforme pas le spécialiste en laboratoire autonome extérieur à Gare.
Les échanges avec Gare et les autres laboratoires utilisent les contrats de
visite et de messagerie existants.

La famille `Specialist` reste un métacomposant candidat tant que la matrice
des propriétés et contrats communs n'a pas démontré sa cohérence. Le modèle
SDF ne doit donc pas être rattaché à une métaclasse spécialisée inventée par
anticipation : il conserve la métaclasse explicitement déclarée aujourd'hui
jusqu'à validation d'une spécialisation réelle.

`SpecialistGare` désigne encore un assemblage de composants utilisé par la
fabrique Scheduler historique ; ce n'est pas le modèle ni l'instance runtime
du laboratoire Gare. Cette distinction doit rester explicite pendant la
migration.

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
├── extended_access_contract
├── recursive_type_schema
├── local_execution_contract
├── cooperative_yield_contract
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

## 7. Accès étendus, descripteurs et typage fortement structuré

Le système distingue l'accès au modèle de classe, l'accès à une propriété
d'instance et l'accès à l'état runtime. Une même propriété n'est pas
automatiquement exposée à ces trois niveaux.

### 7.1 Accès au modèle et résolution des propriétés

La métaclasse fournit des opérations d'introspection déterministes permettant
de consulter la définition immuable : énumérer les propriétés et opérations,
résoudre une propriété dans la chaîne explicite des modèles parents, consulter
sa portée, ses validateurs, ses facettes, ses contrats et la provenance de sa
définition. La résolution retourne la valeur ou la définition retenue avec
son origine et sa règle d'héritage ; elle ne masque pas un conflit.

L'accès étendu couvre explicitement les opérations suivantes, déclarées
séparément pour chaque propriété ou méthode :

- inspection et énumération ;
- lecture et résolution ;
- écriture ou suppression lorsque la portée et la mutabilité l'autorisent ;
- invocation d'une opération nommée ;
- parcours d'une collection ou d'un sous-modèle ;
- résolution paresseuse d'une référence déjà déclarée.

Le droit de lire n'accorde pas le droit d'écrire ou d'invoquer. La mutabilité
décrit ce que le modèle permet ; l'autorisation décrit ce que l'appelant peut
faire. Ces deux contrôles restent distincts. Les secrets, bindings, handles,
connexions et états internes ne sont pas exposés par une introspection
générique.

### 7.2 Descripteurs et protocoles d'accès Python

Les propriétés typées s'appuient sur les descripteurs Python : liaison du nom
au modèle, lecture, écriture et suppression contrôlées. Les hooks d'accès
tels que `__getattribute__`, `__getattr__`, `__setattr__`, `__delattr__`
et `__dir__` sont distingués selon leur propriétaire : sur la métaclasse,
ils contrôlent l'accès à l'objet classe ; sur Component, ils contrôlent
l'accès à l'instance. Les descripteurs `__set_name__`, `__get__`, `__set__`
et `__delete__` portent la liaison et l'accès aux propriétés typées.

Ces hooks restent des mécanismes techniques génériques. Ils ne contiennent
aucune logique métier, ne déclenchent pas une recherche externe, n'appellent
pas directement un autre composant et ne contournent pas ComponentProxy.
L'accès par défaut de Python est préservé lorsqu'aucune règle explicite du
modèle ne s'applique. Une propriété dynamique non déclarée n'est pas créée
implicitement.

Les protocoles d'invocation ou de parcours tels que `__call__` et
`__iter__`, ainsi que les protocoles de contexte lorsque nécessaires, sont
eux aussi déclarés, typés et contrôlés. Leur simple présence dans une classe
ne donne pas une permission générale d'exécuter ou de parcourir des ressources.

### 7.3 Typage itératif et récursif

Le typage porte sur des graphes de schémas versionnés, et non uniquement sur
des annotations superficielles. Une propriété peut référencer un autre modèle
ou un type composé ; les références récursives sont nommées, résolubles et
validées. Les collections, paramètres génériques, unions et résultats
d'opérations conservent leurs types à travers les niveaux racine,
métacomposant, spécialisation, classe et instance.

La résolution et la validation parcourent ces graphes de manière itérative
avec un ensemble de travail explicite, une détection des références déjà
visitées et des limites de profondeur ou de volume lorsque le domaine l'exige.
Les définitions récursives autorisées ne provoquent donc ni expansion infinie
ni récursion Python incontrôlée. Les références non résolues, incompatibles ou
ambiguës sont rejetées.

Le typage des messages, des arguments et des valeurs de retour s'applique
également aux méthodes locales et aux échanges cellulaires. Les frontières
ne doivent pas retomber sur Any sans contrat explicite. Le type de la valeur
renvoyée au générateur coopératif par asend() est lié au contrat de réponse de
l'événement correspondant.

La récursion du graphe de types, la dérivation finie des métaclasses et la
hiérarchie runtime ComponentHierarchy sont trois structures distinctes. Une
récursion de type ne crée ni métaclasse supplémentaire ni relation de
propriété entre instances.

## 8. Génération rapide et exécution coopérative

### 8.1 Travail exact des métaclasses

La génération métaclassique est une opération de définition : amorcer,
construire, typer et valider une métaclasse ou une classe concrète, lier ses
descripteurs et produire une définition immuable. Elle est synchrone,
déterministe, bornée et courte.

Une métaclasse ne possède pas de boucle de recherche, de polling, d'attente,
de planification ou d'exécution métier. Elle n'implémente pas tick(), ne
retourne pas de générateur runtime et n'utilise pas yield pour effectuer le
travail applicatif. Une validation peut parcourir la spécification finie qui
lui est fournie ; elle ne lance jamais une exploration continue du système.

### 8.2 Générateur coopératif yield et boucles de recherche

Le générateur yield appartient à l'exécution d'un composant, notamment à
Component.tick(), et non à la métaclasse. Le composant effectue une portion de
travail local bornée, puis émet une intention ou un événement typé par yield.
Le Scheduler B pilote les tours successifs, l'ordre, le dispatch, la reprise,
la réponse transmise au générateur et l'annulation selon ses politiques.

Les recherches itératives et récursives sont des traitements applicatifs.
Leur progression est découpée en étapes coopératives et replacée dans les
cycles que Scheduler B ordonnance. Le composant conserve son état métier
nécessaire entre les étapes ; le Scheduler ne reçoit pas pour autant la
logique scientifique ou la stratégie de recherche. Aucun composant ne crée
une boucle d'ordonnancement ou un Scheduler parallèle.

### 8.3 Exécution locale d'application contrôlée

Un composant peut exécuter localement ses propres méthodes ou une application
explicitement déclarée. Chaque point d'entrée décrit sa signature, ses types,
ses préconditions, ses permissions, ses ressources, son mode synchrone ou
asynchrone, son résultat et ses conditions d'annulation. La métaclasse valide
ce contrat ; elle n'exécute pas la méthode et ne lance pas l'application.

Un appel interne au même composant reste local. Une opération demandée par un
autre composant passe par le contrat cellulaire existant et ComponentProxy,
jamais par une référence Python directe. Le lancement d'un processus ou d'un
outil local distinct relève du composant standard autorisé, notamment
LocalProcess, avec sa liste d'opérations et ses contrôles. Les appels locaux
ne deviennent donc pas une voie de contournement des permissions ou du
Scheduler B.

## 9. Frontières non négociables

Le modèle génératif ne crée, ne configure et ne remplace jamais Scheduler B,
EventBus, Dispatcher, Registry, ComponentHierarchy, ComponentProxy,
ComponentCellAccess ou ComponentDataBlockAccess. Il ne crée aucune queue,
worker, tâche, boucle d'événements, processus ou mécanisme d'admission.

La métaclasse décrit et valide la forme du composant. La fabrique de
composition instancie et configure les composants. Scheduler B les enregistre
et pilote leur cycle de vie avec le proxy existant. Ces responsabilités
restent distinctes.

## 10. Ordre de travail

1. Stabiliser le vocabulaire et les champs du modèle racine.
2. Définir les contrats d'accès étendu, de descripteurs et de typage récursif.
3. Construire une matrice de propriétés transversales prouvées par les
   composants existants et futurs.
4. Déduire les métacomposants minimaux et leurs facettes.
5. Définir héritage, validation, conflits, version et compatibilité.
6. Modéliser des cas contrastés, dont le composant GitHub fusionné, un
   Service, un Executor, un Observer et Gare.
7. Ajouter Relay, Kiosk, Metro Opera et Bibliothèque au catalogue, en
   séparant propriétés connues et points à spécifier.
8. Valider le modèle abstrait et ses cas limites avant de concevoir l'API
   Python de génération.
9. Porter ensuite les composants existants progressivement.

Scheduler B reste inchangé pendant toute la séquence. Toute adaptation
ultérieure des composants doit demeurer compatible avec le proxy et les
mécanismes actuels ; aucune refonte du noyau ne peut être introduite sous
couvert de génération de composants.
