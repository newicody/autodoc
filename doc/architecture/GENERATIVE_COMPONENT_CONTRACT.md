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

Le mot générateur recouvre ici trois mécanismes distincts qui ne doivent pas être confondus :

- **Génération métaprogrammatique** : la métaclasse dérive rapidement des métaclasses et des modèles de classes à partir de spécifications immuables. Ce n'est pas un générateur Python yield et elle ne possède aucune boucle de recherche.
- **Générateur coopératif runtime** : la méthode tick() d'une instance Component émet des intentions/événements avec yield et reçoit les réponses prévues par le contrat.
- **Boucles applicatives de recherche** : leur progression itérative est découpée en étapes coopératives que Scheduler B ordonnance. Le Scheduler gère les tours d'exécution et le dispatch ; le composant conserve la logique métier de recherche.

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

Les spécialisations affinent un seul métacomposant parent. Elles ne sont
définies qu'après identification des propriétés et invariants réellement
communs. Le catalogue initial reste ouvert et ne constitue pas une liste de
métaclasses à implémenter immédiatement.

Le modèle de départ, la séparation Git Exchange/Poubelle et le périmètre élargi
(Gare, Relay, Kiosk, Metro Opera, Bibliothèque) sont désormais décrits dans
`GENERATIVE_COMPONENT_ROOT_MODEL.md`. Ce document est la référence pour
déduire les métacomposants et les modèles concrets avant tout portage.

À ce stade, les familles candidates sont Service, Specialist, Integration,
Executor, Observer, Laboratory et Composition. Catalogue, espace
d'apprentissage et bibliothèque de connaissances sont des responsabilités
candidates à représenter comme métacomposants ou facettes ; leur statut ne
doit pas être figé avant la comparaison de leurs propriétés.

**Séparation Git Exchange / Poubelle :** ce sont deux composants standard
distincts, avec des modèles, identités, configurations, états, cycles de vie et
frontières `ComponentProxy` propres. Git Exchange surveille et publie les
artefacts d'échange Git puis transmet les candidats vérifiés au SDF. Poubelle
porte l'intake GitHub, la filiation des Issues, la persistance et la projection
ProjectV2. Des méthodes réellement communes peuvent être factorisées sans
fusionner les composants ni leurs modèles.

**Gare :** elle est un laboratoire configuré, spécialisé à partir du modèle
génératif commun des laboratoires. C'est le laboratoire de développement du
SDF et du reste du projet ; elle possède ses propres identité, modèle,
configuration et `ComponentProxy`. Elle ne compose pas les composants pairs,
ne possède pas leurs proxies et ne leur impose pas de cycle de vie. La
`SpecialistGare` du code est une dataclass historique d'assemblage de fabrique,
pas le laboratoire Gare ni un composant runtime de composition.

**Composants futurs :** Relay, Kiosk, Metro Opera et Bibliothèque font partie
du périmètre de modélisation dès maintenant. Relay est un espace
d'apprentissage indépendant utilisé par le SDF ; Kiosk est un catalogue
immuable/versionné des composants et capacités ; Metro Opera expose ses
propres services ; Bibliothèque maintient des registres de connaissances et
reste indépendante des laboratoires.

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

La création et la validation d'une définition sont des opérations synchrones,
déterministes, bornées et courtes. Elles peuvent parcourir la spécification
finie qui leur est fournie, mais n'exécutent aucune boucle de recherche,
polling, attente, tâche métier ou yield. Une génération récursive signifie
qu'une définition produite peut servir de parent explicite à une génération
suivante ; elle ne signifie pas que la métaclasse entretient une récursion
continue à l'exécution.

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
- sa version ;
- ses opérations d'accès autorisées (inspection, lecture, écriture,
  suppression, résolution ou invocation) et leur portée ;
- ses règles de visibilité, d'exposition et de résolution paresseuse déclarée.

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

### 4.1 Accès étendus et descripteurs

Le contrat d'accès étendu distingue l'introspection du modèle, l'accès au
descripteur sur la classe, l'accès à la valeur d'une instance et l'accès à
l'état runtime. Ces niveaux ne sont jamais fusionnés par un simple getattr.

La métaclasse expose des opérations d'introspection pures : énumérer les
propriétés et méthodes déclarées, résoudre un descripteur dans la chaîne
explicite des modèles, consulter son type, sa portée, sa mutabilité, ses
validateurs, ses règles d'héritage et sa provenance. La résolution conserve
l'origine de la définition et rejette les conflits au lieu de choisir
silencieusement une valeur.

Les descripteurs appliquent les protocoles Python de liaison, lecture,
écriture et suppression (`__set_name__`, `__get__`, `__set__`,
`__delete__`). Les hooks d'accès (`__getattribute__`, `__getattr__`,
`__setattr__`, `__delattr__`, `__dir__`) sont distingués selon leur
propriétaire : sur la métaclasse, ils contrôlent l'accès à l'objet classe ;
sur Component, ils contrôlent l'accès à l'instance.

Ces hooks restent des mécanismes techniques génériques. Ils ne contiennent
aucune logique métier, ne déclenchent pas une recherche externe, n'appellent
pas directement un autre composant et ne contournent pas ComponentProxy.
L'accès par défaut de Python est préservé lorsqu'aucune règle explicite du
modèle ne s'applique. Une propriété dynamique non déclarée n'est pas créée
implicitement.

Chaque accès est autorisé opération par opération : lire n'accorde pas le
droit d'écrire, supprimer ou invoquer. La mutabilité d'une propriété et les
permissions de l'appelant sont deux contrôles distincts. Les secrets,
bindings, handles et états internes ne sont pas rendus accessibles par une
introspection générique.

Les protocoles d'invocation ou de parcours (`__call__`, `__iter__` et, si
requis, les protocoles de contexte) sont eux aussi déclarés, typés et soumis
à une politique explicite. Leur présence ne constitue pas une permission
générale d'exécuter ou de parcourir des ressources.

### 4.2 Typage fortement itératif et récursif

Les schémas de propriétés et de signatures forment un graphe versionné. Ils
peuvent référencer récursivement d'autres schémas, des paramètres génériques,
des unions et des collections, sans perdre les types à travers les niveaux
racine, métacomposant, spécialisation, classe et instance.

La résolution et la validation parcourent ce graphe de façon itérative, à
l'aide d'un ensemble de travail et d'un suivi des références déjà visitées.
Les définitions récursives sont autorisées lorsqu'elles sont explicitement
référencées et résolubles ; les références inconnues, les cycles de définition
non valides et les expansions sans borne sont rejetés. Les limites de
profondeur ou de volume sont déclarées lorsque le domaine l'exige. Le modèle
n'autorise pas de Any implicite sur les frontières publiques.

Les types s'appliquent aux arguments, valeurs de retour et réponses de
générateurs coopératifs. Le type transmis à tick() par asend() dépend du
contrat de réponse de l'événement ; la signature actuelle utilise encore Any
à cet endroit et ne constitue pas le niveau de typage cible.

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

## 7. Yield coopératif, boucles pilotées et exécution locale contrôlée

### 7.1 La métaclasse n'exécute pas la recherche

ComponentMetaFactoryMeta et ComponentMeta ne portent aucune boucle de
recherche, d'ordonnancement, de polling ou d'attente. Leur travail se limite à
l'amorçage, la construction, le typage, la validation et la liaison rapide des
descripteurs. Elles n'implémentent ni tick() ni générateur runtime, ne
retournent pas de yield et ne lancent aucun travail applicatif.

### 7.2 Le yield appartient au composant runtime

Le contrat Component expose tick() comme générateur asynchrone coopératif
d'événements. À chaque étape, le composant effectue un travail local borné,
émet une intention typée avec yield, puis peut recevoir le résultat
correspondant par asend(). Le composant ne décide pas lui-même du dispatch ni
de l'admission de cette intention.

Scheduler B pilote les tours successifs du générateur, l'ordre d'exécution,
le dispatch des événements, la reprise avec le résultat, la suspension et
l'annulation selon ses politiques. Les boucles applicatives de recherche
itèrent donc à travers des étapes coopératives ordonnancées par Scheduler B ;
la stratégie et l'état métier de la recherche restent dans le composant
applicatif. Le Scheduler n'absorbe pas la logique scientifique et aucun
Scheduler ou boucle de contrôle parallèle n'est créé.

Les portions de travail local entre deux yield doivent rester bornées afin
de préserver la coopération et les points d'annulation. Les signatures des
événements et des réponses sont versionnées et fortement typées. Le Any
actuellement utilisé comme type de réponse de asend() est un état du contrat
historique à réduire, pas une permission de perdre le typage.

### 7.3 Exécution locale d'application contrôlée

Un composant peut exécuter ses propres méthodes ou une application locale
déclarée. Le modèle décrit pour chaque point d'entrée la signature, les
préconditions, les types d'arguments et de résultat, les permissions, les
ressources, le mode synchrone/asynchrone ou générateur, l'annulation et les
effets observables. La métaclasse valide cette déclaration ; elle n'exécute
pas la méthode et ne lance pas l'application.

Les appels internes au même composant restent locaux. Toute opération
demandée par un autre composant passe par le contrat cellulaire et le
ComponentProxy existants ; aucune référence Python directe entre composants
n'est permise. Le lancement d'un processus ou outil distinct relève du
composant standard autorisé, notamment LocalProcess, avec ses opérations
allowlistées et ses contrôles. L'exécution locale ne contourne donc ni les
permissions ni l'autorité du Scheduler B.

## 8. Capacités, paramètres et cgroups

Les métaclasses définissent la forme des profils et les règles de résolution ; elles ne deviennent pas l'autorité d'exécution.

Les capacités sont déclarées au modèle, puis publiées par l'instance. Scheduler B vérifie les contrats, l'identité de l'exécutant, sa disponibilité et l'admission. La déclaration d'une capacité n'est pas la preuve que cette capacité est opérationnelle.

Les paramètres d'instance sont validés contre le modèle généré. Les valeurs apprises, l'état scientifique et les contextes évolutifs restent dans leurs espaces métier versionnés ; ils ne sont pas transformés en paramètres de déploiement.

Les ressources sont définies à deux niveaux :
- le profil du modèle indique les paramètres et les bornes applicables à ce type de composant ;
- le placement runtime fournit la part relative de l'instance dans sa hiérarchie.

Scheduler B demeure l'unique autorité qui calcule et réserve les budgets. Le calcul du budget effectif n'est pas une preuve d'application par le noyau Linux.

Un cgroup ne peut isoler le code Python d'une instance co-localisée dans le processus Scheduler. Une isolation propre exige une frontière de processus vérifiable. Les modèles peuvent déclarer qu'une capacité nécessite une telle frontière ; seuls le lanceur et le contrôle runtime existants peuvent en prouver l'application.

## 9. Laboratoire Gare et composition runtime

La génération des classes ne remplace pas la composition runtime.

Gare est un laboratoire configuré, doté de son modèle, de son identité et de
son propre `ComponentProxy`. Son rôle est de fournir au SDF et au projet un
environnement de développement et un catalogue logiciel déclaré. Elle ne
compose pas les instances spécialistes, ne possède pas leurs proxies et ne
leur impose pas de cycle de vie.

Le spécialiste conserve son modèle, ses propriétés et ses variables propres.
Aucun `laboratory_ref` permanent n'est requis dans son descripteur ou sa
configuration. Une communication avec un laboratoire est portée par le
contrat de visite ou de message concerné, avec les références de laboratoire,
spécialiste, objectif, contrats I/O, contexte et route de retour nécessaires.

La dataclass historique `SpecialistGare` reste un assemblage de fabrique ;
elle ne représente ni le laboratoire Gare ni un gestionnaire runtime. Scheduler
B reste l'unique autorité qui enregistre les composants indépendants derrière
leurs `ComponentProxy` respectifs.

La création d'une classe après le démarrage du Scheduler ne signifie pas que l'instance peut s'enregistrer à chaud. La création dynamique d'instances runtime nécessitera un chemin explicite autorisé par Scheduler B. Ce contrat ne prétend pas que ce chemin existe aujourd'hui.

## 10. Spécification immuable d'un modèle génératif

Toute génération est pilotée par une spécification de modèle immuable, versionnée et vérifiable. Elle décrit au minimum :

- model_ref, version et digest ;
- metaclass_ref et parent_metaclass_ref ;
- component_family et specialization_ref ;
- facettes activées ;
- propriétés et descripteurs ;
- contrat d'accès étendu et visibilité des propriétés ;
- graphe de types récursif et validateurs ;
- signatures et politiques d'invocation locale ;
- contrat de générateur coopératif et types de réponses yield/asend ;
- règles de validation et d'héritage ;
- hooks de cycle de vie exigés ;
- profil de communication ;
- capacités et contrats I/O déclarés ;
- profil de ressources et contraintes de frontière de processus ;
- provenance de la définition.

Les mêmes parent, version et spécification doivent produire la même définition logique. Une définition contradictoire portant la même référence et la même version est rejetée. Une évolution publique crée une nouvelle version.

Aucune configuration libre ne peut injecter une méthode Python, un descripteur arbitraire, une fonction de validation ou un import de module. Les implémentations exécutables proviennent du code revu ; la configuration ne choisit que des références et des valeurs admises par les contrats.

## 11. Tests de conformité obligatoires

Le générateur et les modèles générés doivent avoir des tests de règles qui vérifient :

- Component est la racine universelle et reste un composant abstrait coopératif ;
- une métaclasse enfant a un parent explicite unique ;
- une métaclasse spécialisée peut à son tour produire une spécialisation ;
- les cycles, bases incompatibles et versions contradictoires sont rejetés ;
- les propriétés générées sont typées, immuables au niveau du modèle et validées ;
- les descripteurs appliquent lecture, écriture et suppression selon les droits déclarés ;
- les hooks d'accès étendu préservent le comportement Python et ne déclenchent aucun accès métier caché ;
- les schémas récursifs et leur parcours itératif rejettent les références non résolues et les expansions sans borne ;
- les méthodes locales vérifient signatures, permissions, résultats et annulation ;
- la génération métaclassique reste synchrone, bornée et sans boucle de recherche ni yield ;
- tick() produit des intentions typées et Scheduler B pilote reprise, dispatch et annulation ;
- chaque politique d'héritage produit le résultat déterministe attendu ;
- l'identité et l'état runtime ne sont jamais hérités ;
- les autorisations sont conservées ou restreintes, jamais élargies implicitement ;
- les budgets relatifs sont multipliés selon la hiérarchie runtime, indépendamment de l'héritage de classe ;
- les profils de communication réutilisent ComponentCellAccess, ComponentDataBlockAccess, ComponentProxy et EventBus canoniques ;
- aucun modèle ne fabrique un Scheduler, un proxy ou un bus ;
- la génération n'exécute pas de code issu de données externes ;
- chaque instance générée est enregistrée par le chemin canonique du Scheduler B.

Les tests de métaclasses restent des tests de définition de classes. Les tests de communication et de ressources utilisent le véritable ComponentProxy et le Scheduler B canonique lorsqu'ils prétendent démontrer le chemin runtime.

## 12. Ordre de migration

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

## 13. État de conformité initial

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
| Contrats d'accès étendu et résolution des opérations | À formaliser / implémenter |
| Typage récursif et résolution itérative des graphes de types | À formaliser / implémenter |
| Résolution générique des propriétés héritées | À implémenter |
| Yield coopératif de Component.tick() | Présent ; typage strict des réponses asend() à renforcer |
| Génération métaclassique sans boucle de recherche | À implémenter |
| Gare runtime en tant que Component | À aligner |
| Application cgroup par composant Python co-localisé | Impossible sans frontière de processus |

La première étape d'implémentation doit porter sur le générateur et ses contrats purs, avant de migrer les classes métier. Le runtime existant reste le socle d'exécution ; il n'est pas remplacé par le système génératif.
