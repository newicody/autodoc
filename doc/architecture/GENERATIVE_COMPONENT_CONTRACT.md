# Contrat génératif universel des composants

## Statut et portée

Ce document définit le modèle cible de génération des composants MissiPy. Il réconcilie le contrat universel Component, les métaclasses, les propriétés étendues, les capacités, les échanges cellulaires, la hiérarchie des instances et les budgets de ressources.

Il s'agit d'un contrat architectural cible, pas de la description d'un mécanisme déjà implémenté. Le code actuel possède le contrat Component, l'instrumentation ObservableObject, ComponentProxyBase, ComponentProxy, ComponentCellAccess, ComponentDataBlockAccess, Registry, ComponentHierarchy et ComponentResourceBudget. Il ne possède pas encore le générateur récursif de métaclasses décrit ici.

Le présent contrat remplace, pour la génération des modèles de classes seulement, l'interprétation restrictive de « composition plutôt qu'héritage profond » et les décisions antérieures de factorisation qui interdisaient les familles génériques. Il ne change pas la composition runtime des composants indépendants, l'autorité du Scheduler B, ni les frontières de transport existantes.

## 1. Principe directeur

Component est le modèle universel de tout composant. Il doit fournir un point d'entrée de génération permettant de dériver :

1. des métaclasses spécialisées à partir de la métaclasse courante ;
2. des métaclasses spécialisées à partir de ces métaclasses ;
3. des modèles de classes Component créés par ces métaclasses ;
4. des modèles plus spécialisés à partir de modèles déjà générés.

La génération est hiérarchique, récursive et déterministe. Elle ne constitue pas un moteur d'exécution supplémentaire : elle produit des définitions de classes et leurs descripteurs de propriétés. Le cycle de vie des instances reste porté par ComponentProxy et Scheduler B.

La notion de générateur possède ici deux sens distincts qui ne doivent pas être confondus :

- le générateur coopératif de runtime : la méthode tick() d'une instance Component ;
- le générateur métaprogrammatique : la capacité de la métaclasse de Component à produire des métaclasses et des modèles de classes.

La génération métaprogrammatique agit sur les classes ; elle ne transforme pas une instance runtime en propriétaire de ses composants enfants.

## 2. Les cinq niveaux du modèle

### Niveau 0 — amorçage métaclassique

ComponentMetaFactoryMeta est la métaclasse d'amorçage. Elle dérive de type, le mécanisme natif de Python, et construit ComponentMeta ainsi que ses métaclasses descendantes.

Ce niveau est volontairement unique. Python doit nécessairement disposer d'une frontière d'amorçage ; il n'est pas nécessaire de créer une chaîne infinie de métaclasses qui se génèrent elles-mêmes sans règle.

ComponentMetaFactoryMeta sait :
- créer une métaclasse enfant depuis une métaclasse parente déclarée ;
- valider la spécification immuable de cette métaclasse ;
- enregistrer dans la définition créée sa référence, sa version, son parent et ses facettes ;
- refuser les bases incompatibles, les cycles et les redéfinitions ambiguës ;
- produire une définition stable à partir d'une même spécification.

### Niveau 1 — métaclasse universelle

ComponentMeta est la métaclasse commune de tous les modèles de classes Component.

Elle porte les invariants applicables à tout composant :
- identité et référence de modèle ;
- propriétés déclarées et descripteurs associés ;
- cycle de vie coopératif ;
- contrat de générateur tick() ;
- contrat context() ;
- interface cellulaire optionnelle ;
- profil de communication ;
- déclaration des capacités ;
- profil de ressources et règles d'héritage ;
- version et provenance du modèle.

La classe Component est la racine abstraite créée par ComponentMeta. Elle demeure le contrat métier commun ; la métaclasse n'est pas un remplacement de Component.

La capacité de génération est exposée depuis Component : l'appel de génération utilise la métaclasse courante de la classe modèle comme parent. Par conséquent, un modèle spécialisé peut à son tour dériver une métaclasse plus spécialisée. Chaque génération descend d'un parent explicite et conserve le contrat universel.

### Niveau 2 — métaclasses d'archétypes

Les métaclasses d'archétypes regroupent les invariants intrinsèques réellement partagés par plusieurs composants connus.

Les familles initiales sont :

| Métaclasse d'archétype | Invariant commun |
|---|---|
| ServiceComponentMeta | Fournir une capacité de service adressable, avec contrat de demande/réponse et autorité propre |
| SpecialistComponentMeta | Porter une mission autonome, un contexte de travail et des capacités scientifiques déclarées |
| IntegrationComponentMeta | Relier le système à une source ou un système externe, avec périmètre, synchronisation et provenance |
| ExecutorComponentMeta | Exécuter un travail borné, avec contrôle d'entrée, résultat, annulation et ressources |
| ObserverComponentMeta | Collecter ou exposer des observations horodatées, bornées et attribuées à leur source |
| LaboratoryComponentMeta | Déclarer un environnement, ses capacités, ses prérequis et, lorsqu'il existe, son exécuteur |
| CompositionComponentMeta | Décrire et exposer une composition de composants pairs sans posséder leurs proxies ni leur cycle de vie |

Ces archétypes sont des niveaux de modèle, pas des classes de runtime imposant une propriété parent/enfant. Un composant peut dépendre de plusieurs préoccupations ; celles qui ne constituent pas son axe d'héritage principal sont exprimées comme facettes.

### Niveau 3 — métaclasses de spécialisation

Les spécialisations affinent un seul archétype parent. Elles encodent des invariants techniques ou métier qui sont effectivement communs aux composants concernés.

La première cartographie connue du dépôt est :

| Métaclasse spécialisée cible | Archétype parent | Composant concerné |
|---|---|---|
| IntakeServiceMeta | ServiceComponentMeta | PoubelleComponent |
| DataAuthorityMeta | ServiceComponentMeta | LovePostgreSqlAuthorityComponent |
| GenerativeModelAccessMeta | ServiceComponentMeta | LLMAccessComponent |
| EmbeddingServiceMeta | ServiceComponentMeta | SpecialistE5EmbeddingComponent |
| VectorMemoryServiceMeta | ServiceComponentMeta | SpecialistMemoryQdrantComponent |
| RepositoryExchangeMeta | IntegrationComponentMeta | GitExchangeComponent |
| ResearchSpecialistMeta | SpecialistComponentMeta | SDFResearchSpecialistComponent |
| ProcessExecutorMeta | ExecutorComponentMeta | LocalProcessComponent |
| CapabilityExecutorMeta | ExecutorComponentMeta | LoveConceptAffectSpecialistComponent et LoveRelationalDynamicsSpecialistComponent |
| KernelObserverMeta | ObserverComponentMeta | KernelTelemetry |
| HardwareObserverMeta | ObserverComponentMeta | LinuxHardwareCollector |
| DeclaredLaboratoryMeta | LaboratoryComponentMeta | ConfiguredLaboratoryComponent |
| GareCompositionMeta | CompositionComponentMeta | composant runtime Gare à aligner |

Cette cartographie constitue le premier catalogue cible ; elle ne signifie pas que toutes ces métaclasses doivent être codées dans une seule phase. Une spécialisation ne sera générée que si elle porte des validations, des propriétés ou un comportement de classe partagés et testables.

Gare mérite un point explicite : dans l'implémentation actuelle, SpecialistGare est une dataclass de composition, pas une sous-classe runtime de Component. La décision architecturale retenue est que la Gare est elle-même un composant standard. Son modèle devra donc être généré et enregistré comme les autres, avec son propre ComponentProxy ; elle ne créera ni ne possédera les proxies des composants qu'elle compose.

Relay, Kiosk, Metro Opera et la Bibliothèque ne sont pas ajoutés à ce catalogue comme composants existants : leurs implémentations runtime doivent d'abord être retrouvées ou conçues selon leurs règles respectives.

### Niveau 4 — classes concrètes et instances

Une métaclasse spécialisée construit le modèle de classe concret. Le modèle fournit les méthodes et les propriétés déclarées propres au composant.

Le modèle de classe peut ensuite créer plusieurs instances configurées avec des identités distinctes. Chaque instance est un composant runtime indépendant.

Le chemin est :

Modèle universel Component
→ métaclasse universelle ComponentMeta
→ métaclasse d'archétype
→ métaclasse de spécialisation
→ classe concrète de composant
→ instance Component
→ ComponentProxy
→ Registry et Scheduler B

Une classe concrète n'est pas une métaclasse, et une instance n'est pas une classe. Les niveaux doivent rester typés et introspectables.

## 3. Génération récursive et règles de construction

La génération d'une métaclasse utilise toujours :
- un identifiant typé et stable ;
- une version explicite ;
- une seule métaclasse parente ;
- une spécification immuable ;
- un ensemble déclaré de facettes ;
- des propriétés et validations nommées ;
- un digest déterministe de la spécification.

Toute métaclasse générée reste elle-même une classe. Elle peut donc être fournie comme parent à une génération suivante. La génération récursive est une succession finie de dérivations explicites, et non une récursion automatique ou sans borne.

Le modèle privilégie une seule chaîne d'héritage métaclassique. Il n'utilise pas l'héritage multiple de métaclasses comme mécanisme de composition : celui-ci rendrait les conflits de métaclasses difficiles à prévoir et les méthodes de validation ambiguës.

Les préoccupations transversales sont composées sous forme de facettes déclaratives. Une métaclasse d'archétype peut ainsi compiler plusieurs facettes dans l'ordre déterministe défini par sa spécification, sans imposer plusieurs parents métaclassiques.

La génération :
- utilise les mécanismes Python de création de classes, pas eval() ou exec() sur du code construit depuis des données ;
- ne charge aucun module arbitraire depuis un payload ou une configuration ;
- ne lance aucune instance, aucun processus et aucun backend ;
- ne crée aucun proxy, Registry, Scheduler, EventBus ou cycle de vie ;
- n'accorde aucune permission et ne déclenche aucune admission ;
- échoue si les spécifications sont incompatibles ou incomplètes.

Les métaclasses et modèles produits sont immuables après construction du modèle, à l'exception des mécanismes Python indispensables à leur initialisation. Une modification de modèle produit une nouvelle version ; elle ne modifie pas silencieusement les classes déjà générées.

## 4. Propriétés étendues

Les propriétés d'un composant ne sont plus un ensemble libre d'attributs Python dispersés dans chaque constructeur. Elles sont déclarées au niveau du modèle par des descripteurs typés.

Chaque propriété décrit au minimum :
- son nom et sa référence ;
- son type et son schéma ;
- sa portée : modèle, configuration d'instance ou état runtime ;
- son caractère requis, optionnel ou doté d'une valeur par défaut ;
- sa mutabilité ;
- sa règle d'héritage ;
- sa validation ;
- sa version.

Les propriétés sont regroupées par domaines :

| Domaine | Exemples | Règle générale |
|---|---|---|
| Identité | component_ref, model_ref, version | Propre au modèle ou à l'instance ; jamais héritée comme valeur d'identité |
| Fonctionnel | project_ref, laboratory_ref, correlation_ref, priorité | Héritage explicite selon la politique de chaque propriété |
| Capacités | capacités déclarées, contrats I/O, dépendances | Déclaration versionnée ; résolution et admission restent au Scheduler |
| Communication | types de messages, destinations autorisées, profils DataHandle | Contrat commun, autorisations explicites et façade fournie par le proxy |
| Ressources | parts CPU, mémoire, I/O et PID, limites et frontières de processus | Héritage hiérarchique avec calcul explicite par Scheduler |
| Sécurité | appelants autorisés, périmètres, politiques | Aucune élévation par héritage ; l'enfant peut seulement conserver ou restreindre les droits |
| Observabilité | attributs observés, événements, compteurs exposés | Déclaration au modèle, instrumentation à la frontière existante |
| État runtime | état de cycle de vie, erreurs, tâches, handles, compteurs d'exécution | Propre à l'instance et jamais hérité d'un parent |

### Politiques d'héritage autorisées

Chaque propriété choisit explicitement une politique parmi un ensemble fermé :

- never : aucune propagation ;
- default : la valeur du parent fournit uniquement une valeur par défaut si l'enfant n'en déclare pas ;
- override : l'enfant remplace explicitement la valeur héritée lorsque le domaine l'autorise ;
- intersect : l'enfant ne peut que réduire un ensemble d'autorisations ou de périmètres ;
- multiply : multiplication des parts relatives de ressources dans l'ascendance ;
- minimum : le plafond effectif est le plus contraignant des plafonds déclarés.

Une union ou une fusion arbitraire n'est jamais implicite. Toute politique de fusion supplémentaire doit être nommée, typée, justifiée par une sémantique métier et testée.

Les valeurs héritées sont résolues dans un contexte effectif immuable. Le résultat indique la valeur retenue, son origine, la chaîne de parents et la politique appliquée. Une propriété qui ne possède pas de politique d'héritage explicite est locale à son propriétaire.

## 5. Héritage de classe et hiérarchie runtime : deux systèmes distincts

La hiérarchie des métaclasses organise les modèles de classes. La hiérarchie ComponentHierarchy organise les instances enregistrées dans le runtime.

Elles ne sont jamais confondues.

L'héritage de classe :
- partage des invariants de définition ;
- transmet des descripteurs et des validations ;
- définit des valeurs par défaut de modèle ;
- n'attribue aucune identité runtime ;
- ne crée pas de relation de propriété entre instances.

La hiérarchie runtime :
- relie des références component: ;
- définit les placements et les parents ;
- calcule les propriétés fonctionnelles explicitement héritables ;
- calcule les budgets effectifs ;
- ne change pas la classe d'une instance ;
- ne confère pas d'autorisation par le seul fait d'être parent.

ComponentPlacement, ComponentHierarchy et Registry restent les structures canoniques de la hiérarchie runtime. Leur extension doit servir le présent contrat ; aucun second registre ou second moteur d'héritage n'est autorisé.

## 6. Communication cellulaire universelle

Tout modèle généré respecte les mêmes frontières de communication.

Le ComponentProxy installe les façades nécessaires :
- ComponentCellAccess pour les requêtes cellulaires, l'émission d'événements et les observations passives ;
- ComponentDataBlockAccess pour les DataHandle et les blocs memfd.

Les règles sont :

1. Une demande de service vers un autre composant utilise request_cell() et CELL_MESSAGE/EventBus, avec corrélation, validation de politique et réponse.
2. Un événement exigeant admission, ordre ou dispatch utilise emit_event() vers le Scheduler B canonique.
3. Une observation passive utilise publish_observation() et ne devient pas une commande.
4. Les contenus binaires ou structurés lourds utilisent DataHandle/memfd.
5. Les composants ne détiennent jamais directement une référence Python vers un composant pair.
6. Aucun modèle généré ne crée son propre ComponentProxy, EventBus, Dispatcher ou Scheduler.

La métaclasse vérifie la déclaration du profil de communication et la conformité de l'interface. Elle ne livre pas elle-même les messages et ne décide pas des autorisations runtime.

## 7. Capacités, paramètres et cgroups

Les métaclasses définissent la forme des profils et les règles de résolution ; elles ne deviennent pas l'autorité d'exécution.

Les capacités sont déclarées au modèle, puis publiées par l'instance. Scheduler B vérifie les contrats, l'identité de l'exécutant, sa disponibilité et l'admission. La déclaration d'une capacité n'est pas la preuve que cette capacité est opérationnelle.

Les paramètres d'instance sont validés contre le modèle généré. Les valeurs apprises, l'état scientifique et les contextes évolutifs restent dans leurs espaces métier versionnés ; ils ne sont pas transformés en paramètres de déploiement.

Les ressources sont définies à deux niveaux :
- le profil du modèle indique les paramètres et les bornes applicables à ce type de composant ;
- le placement runtime fournit la part relative de l'instance dans sa hiérarchie.

Scheduler B demeure l'unique autorité qui calcule et réserve les budgets. Le calcul du budget effectif n'est pas une preuve d'application par le noyau Linux.

Un cgroup ne peut isoler le code Python d'une instance co-localisée dans le processus Scheduler. Une isolation propre exige une frontière de processus vérifiable. Les modèles peuvent déclarer qu'une capacité nécessite une telle frontière ; seuls le lanceur et le contrôle runtime existants peuvent en prouver l'application.

## 8. Composition et place de la Gare

La génération des classes ne remplace pas la composition.

La Gare est un composant standard doté de son propre modèle, de sa propre identité et de son propre ComponentProxy. Elle compose ou décrit les instances et les relations nécessaires à un ensemble de spécialistes et de composants standards.

Elle ne :
- crée pas de Scheduler ;
- possède pas les proxies des composants pairs ;
- héberge pas leur cycle de vie ;
- crée pas un EventBus ou un Registry secondaire ;
- ne contourne pas l'enregistrement canonique du Scheduler B.

Chaque composant généré reste autonome. Le Scheduler B crée ou reçoit un ComponentProxy par instance et inscrit ensemble le proxy et son placement dans le Registry canonique.

La création d'une classe après le démarrage du Scheduler ne signifie pas que l'instance peut s'enregistrer à chaud. La création dynamique d'instances runtime nécessitera un chemin explicite autorisé par Scheduler B. Ce contrat ne prétend pas que ce chemin existe aujourd'hui.

## 9. Spécification immuable d'un modèle génératif

Toute génération est pilotée par une spécification de modèle immuable, versionnée et vérifiable. Elle décrit au minimum :

- model_ref, version et digest ;
- metaclass_ref et parent_metaclass_ref ;
- component_family et specialization_ref ;
- facettes activées ;
- propriétés et descripteurs ;
- règles de validation et d'héritage ;
- hooks de cycle de vie exigés ;
- profil de communication ;
- capacités et contrats I/O déclarés ;
- profil de ressources et contraintes de frontière de processus ;
- provenance de la définition.

Les mêmes parent, version et spécification doivent produire la même définition logique. Une définition contradictoire portant la même référence et la même version est rejetée. Une évolution publique crée une nouvelle version.

Aucune configuration libre ne peut injecter une méthode Python, un descripteur arbitraire, une fonction de validation ou un import de module. Les implémentations exécutables proviennent du code revu ; la configuration ne choisit que des références et des valeurs admises par les contrats.

## 10. Tests de conformité obligatoires

Le générateur et les modèles générés doivent avoir des tests de règles qui vérifient :

- Component est la racine universelle et reste un composant abstrait coopératif ;
- une métaclasse enfant a un parent explicite unique ;
- une métaclasse spécialisée peut à son tour produire une spécialisation ;
- les cycles, bases incompatibles et versions contradictoires sont rejetés ;
- les propriétés générées sont typées, immuables au niveau du modèle et validées ;
- chaque politique d'héritage produit le résultat déterministe attendu ;
- l'identité et l'état runtime ne sont jamais hérités ;
- les autorisations sont conservées ou restreintes, jamais élargies implicitement ;
- les budgets relatifs sont multipliés selon la hiérarchie runtime, indépendamment de l'héritage de classe ;
- les profils de communication réutilisent ComponentCellAccess, ComponentDataBlockAccess, ComponentProxy et EventBus canoniques ;
- aucun modèle ne fabrique un Scheduler, un proxy ou un bus ;
- la génération n'exécute pas de code issu de données externes ;
- chaque instance générée est enregistrée par le chemin canonique du Scheduler B.

Les tests de métaclasses restent des tests de définition de classes. Les tests de communication et de ressources utilisent le véritable ComponentProxy et le Scheduler B canonique lorsqu'ils prétendent démontrer le chemin runtime.

## 11. Ordre de migration

La migration se fait progressivement, sans réécriture simultanée de tous les composants.

1. Implémenter et tester ComponentMetaFactoryMeta, ComponentMeta et la génération récursive de métaclasses.
2. Introduire les spécifications de modèle immuables, les descripteurs typés et les politiques d'héritage.
3. Générer les métaclasses d'archétypes et vérifier qu'elles ne créent aucun runtime parallèle.
4. Migrer un représentant réel de chaque famille, avec tests de non-régression.
5. Migrer les autres composants et retirer les paramètres/validations répétitifs seulement lorsque le modèle généré les remplace réellement.
6. Aligner la Gare comme composant standard derrière son propre ComponentProxy.
7. Étendre ComponentHierarchy et Registry pour résoudre les propriétés effectives des instances, en réutilisant les structures déjà présentes.
8. Étudier séparément la création runtime dynamique si elle devient nécessaire ; ne pas la déduire du générateur de classes.

L'ordre de migration doit préserver le flux vivant GitExchange → SDF → Poubelle, l'admission Scheduler B, les autorités de données et les preuves de fonctionnement déjà validées. Une migration documentaire ou métaprogrammatique ne doit jamais être présentée comme une capacité runtime raccordée.

## 12. État de conformité initial

Au moment de la rédaction :

| Élément | État |
|---|---|
| Contrat abstrait Component | Présent |
| Générateur coopératif tick() | Présent |
| Instrumentation ObservableObject / ObservedDescriptor | Présente, limitée à l'observabilité |
| ComponentProxyBase / ComponentProxy | Présents |
| ComponentCellAccess / ComponentDataBlockAccess | Présents |
| Registry et ComponentHierarchy | Présents |
| Budgets relatifs et calcul effectif Scheduler | Présents |
| ComponentMetaFactoryMeta | À implémenter |
| ComponentMeta générative | À implémenter |
| Métaclasses d'archétypes | À implémenter |
| Métaclasses spécialisées | À implémenter |
| Descripteurs de propriétés étendues | À implémenter |
| Résolution générique des propriétés héritées | À implémenter |
| Gare runtime en tant que Component | À aligner |
| Application cgroup par composant Python co-localisé | Impossible sans frontière de processus |

La première étape d'implémentation doit porter sur le générateur et ses contrats purs, avant de migrer les classes métier. Le runtime existant reste le socle d'exécution ; il n'est pas remplacé par le système génératif.
