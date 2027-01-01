# Code Rules — Référence normative consolidée

> **Référence active de programmation et d'architecture.** Ce document rassemble les règles générales du projet, le modèle génératif des composants outils, les contrats d'accès étendus et les règles d'exécution coopérative. Il est destiné à guider les modifications du code, les revues et les tests.
>
> Les règles consolidées de cette première partie prévalent sur toute formulation historique incompatible conservée dans les sections antérieures du corpus. Les addenda historiques restent utiles pour leur contexte et leurs contraintes spécialisées, mais ne rétablissent jamais une architecture explicitement remplacée ici.

## 0. Portée, vocabulaire et hiérarchie des autorités

### 0.1 Périmètre

Ces règles s'appliquent au code Python du projet Autodoc/MissiPy, aux contrats, composants outils/applicatifs, adaptateurs, tests et outils de développement.

Le **modèle génératif** concerne les composants outils/applicatifs. Il ne redéfinit pas les composants système du noyau, le Scheduler B, l'EventBus, le Registry, les proxies, le transport cellulaire, les mécanismes de ressources ni le cycle de vie runtime.

Les documents de référence qui ont alimenté cette consolidation sont :
- le modèle racine génératif des composants ;
- le contrat génératif universel ;
- l'inventaire des propriétés observées ;
- la factorisation actuelle des modèles de composants ;
- le contrat Python réel de `Component` et les règles historiques de programmation.

Leur contenu utile est désormais intégré dans ce document. Ils peuvent être conservés comme traces d'analyse, mais ne constituent pas des sources normatives concurrentes.

### 0.2 Termes à ne pas confondre

- **Modèle de composant** : définition déclarative versionnée, indépendante d'une instance.
- **Métacomposant** : famille de modèle partageant un contrat sémantique démontré.
- **Spécialisation** : modèle plus précis dérivé d'un métacomposant.
- **Classe concrète** : classe Python construite ou validée à partir d'une spécification.
- **Instance** : objet vivant possédant son identité et ses paramètres propres.
- **État runtime** : état mutable détenu par l'instance ou son environnement d'exécution.
- **Propriété calculée** : valeur dérivée à partir du modèle, de l'instance ou du runtime ; elle n'est pas automatiquement stockée.
- **Facette** : contrat déclaratif transversal composable sans imposer une nouvelle famille de métaclasses.
- **Capacité déclarée** : fonction que le modèle annonce pouvoir fournir.
- **Capacité configurée** : fonction activée pour une instance.
- **Disponibilité** : capacité effectivement prête et observable à un instant donné.
- **Permission** : autorisation de réaliser une opération.
- **Admission** : décision relevant du Scheduler B ; elle n'est jamais déduite d'une capacité ou d'un droit d'accès.

Ces termes ne sont pas interchangeables et doivent être représentés par des types distincts lorsque leur confusion pourrait modifier une décision.

### 0.3 Autorités

- Scheduler B est l'unique autorité d'orchestration, d'admission, de dispatch, de politique, de priorité, de réservation, de ressources et de cycle de vie runtime.
- L'EventBus canonique transporte les messages cellulaires et les observations ; il ne prend pas les décisions d'orchestration.
- Un ComponentProxy distinct encadre chaque instance Component.
- ComponentCellAccess est la façade d'accès cellulaire ; ComponentDataBlockAccess est la façade DataHandle/memfd.
- Registry et ComponentHierarchy conservent leurs responsabilités existantes de placement, d'identité runtime et de relations hiérarchiques.
- Les métaclasses décrivent et valident des modèles de classes. Elles ne deviennent aucune de ces autorités runtime.

Il est interdit d'introduire un Scheduler, EventBus, Registry, Dispatcher, proxy, gestionnaire de cycle de vie, queue, worker ou runtime parallèle pour satisfaire le modèle génératif.

## 1. Principes généraux de programmation

- Bibliothèque standard Python en premier ; toute dépendance externe doit être justifiée, localisée et testée.
- Python 3.14, annotations explicites et typage statique strict.
- Préférer les données immuables, notamment `dataclass(frozen=True, slots=True)`, pour les contrats, commandes, politiques, résultats et spécifications.
- Préférer composition et délégation explicites à l'héritage profond.
- Les politiques et comportements ayant un effet sur une décision doivent être nommés, typés, validés et testables.
- Pas de comportement important implicite dans un défaut, un import, un constructeur, un hook Python ou une relation d'héritage.
- Les effets de bord sont confinés aux composants et adaptateurs responsables.
- Les contrats génériques ne dépendent pas de clients concrets, de backends, de connexions, de secrets ou de processus.
- Aucun changement silencieux de sémantique, de type public, de format sérialisé ou de version de contrat.
- Une abstraction commune n'est justifiée que par une sémantique réellement identique, pas par une ressemblance de nom ou de forme.

## 2. Modèle génératif des composants

### 2.1 Architecture conceptuelle

Le modèle suit la chaîne logique :

```text
ComponentRootModel
  -> MetacomponentModel
    -> SpecializedComponentModel
      -> ConcreteComponentModel
        -> ComponentInstance
```

Cette chaîne décrit la génération et la validation des définitions, non la hiérarchie d'objets runtime.

Les niveaux conceptuels sont :
- **Niveau 0 — amorçage** : métaclasse/fabrique racine dérivée de `type`, responsable de créer ou configurer explicitement les métaclasses autorisées.
- **Niveau 1 — métaclasse universelle** : `ComponentMeta`, contrat commun des classes Component générées.
- **Niveau 2 — métacomposants** : familles sémantiques démontrées (par exemple Service, Specialist, Integration, Executor, Observer, Laboratory, Composition), à confirmer par la matrice et les tests.
- **Niveau 3 — spécialisations** : variantes déclaratives d'une famille. Leur nombre et leur découpage ne sont pas figés.
- **Niveau 4 — classes concrètes et instances** : classe validée puis instance créée selon son schéma.

Les noms et le nombre des métacomposants restent des hypothèses de conception tant que les propriétés et contrats communs n'ont pas été démontrés. Ne pas créer une métaclasse par composant, ni figer artificiellement la taxonomie.

### 2.2 Amorçage et récursion

La génération peut être récursive dans la description des modèles et des types, mais elle doit être finie, explicite et déterministe.

- Chaque niveau déclare ses parents, ses propriétés, ses facettes et ses règles de résolution.
- Les références récursives de types sont autorisées si elles sont nommées, versionnées et résolubles.
- Les graphes de génération doivent être validés contre les cycles interdits ; les cycles de références de types autorisés doivent être parcourus avec une détection des nœuds visités.
- L'ordre de génération doit être stable et indépendant de l'ordre fortuit des dictionnaires, imports ou fichiers.
- Une même spécification immuable et une même version de générateur doivent produire la même définition logique et le même digest.
- Aucune donnée externe ne peut être exécutée comme code. Pas de `eval`, `exec`, import dynamique arbitraire ou génération runtime depuis une entrée non approuvée.
- La génération ne crée pas une instance runtime, ne l'enregistre pas et ne lui confère aucune permission.

### 2.3 Travail exact des métaclasses

Les métaclasses réalisent uniquement un travail de définition, de validation et d'initialisation rapide :
- vérifier la cohérence des bases et des métaclasses ;
- construire ou valider les métadonnées immuables de modèle ;
- résoudre les propriétés déclarées et leurs politiques d'héritage ;
- installer les descripteurs déclaratifs requis ;
- vérifier les contrats de méthodes et signatures ;
- valider les facettes, capacités, opérations, schémas I/O et références de types ;
- produire une identité/version/digest de définition déterministe ;
- refuser immédiatement une combinaison incohérente.

Les métaclasses ne contiennent **aucune boucle de recherche**, boucle d'exploration, boucle d'ordonnancement, attente réseau, I/O métier, calcul scientifique prolongé, polling ou traitement d'application. Elles ne sont ni coroutine de travail, ni générateur applicatif, ni moteur de recherche.

Leur exécution doit être courte, bornée, synchrone et sans effet de bord métier. Les opérations coûteuses de validation de graphes doivent être bornées et réalisées sur des spécifications déclaratives déjà disponibles ; elles ne doivent pas déclencher des recherches de données externes.

### 2.4 Modèles immuables et provenance

Une spécification de modèle est une donnée déclarative immuable et versionnée. Elle porte au minimum :
- identifiant canonique du modèle, version et digest ;
- provenance de la spécification et version du générateur ;
- famille/métacomposant et spécialisation, si applicable ;
- finalité et rôle ;
- propriétés déclarées avec type, portée, défaut, mutabilité, visibilité, validation et transmission ;
- contrats d'entrée/sortie et versions ;
- capacités déclarées et préconditions ;
- profils de communication ;
- cycle de vie déclaré ;
- observabilité déclarée ;
- exigences/limites de ressources déclaratives ;
- règles de sécurité et compatibilité.

Elle ne contient pas les clients, bindings, connexions, handles, processus, tâches, état mutable, références de proxy, de Scheduler, d'EventBus ou de Registry. Ces objets appartiennent à l'instance, au déploiement ou au runtime.

#### Première représentation Python normative

Le premier socle Python expose :
- `ComponentMetaclassSpec` : identité, version, parent et finalité d'une métaclasse ;
- `ComponentMetaFactoryMeta` : amorçage des métaclasses Component ;
- `ComponentMeta` : racine compatible avec `ABCMeta`, avec dérivation explicite ;
- `ComponentModelSpec` : modèle immuable versionné, lié à une métaclasse et à un graphe de types nommé ;
- `ComponentPropertySpec` : déclaration immuable de chaque propriété, incluant son niveau d’observation de changement ;
- `ComponentIOContractSpec` : liaison typée d’un contrat d’entrée ou de sortie à un nœud du graphe ;
- `Component.__component_model_spec__` : emplacement de classe optionnel pour une déclaration explicite.

Le schéma courant est `missipy.component.model.v3`. Chaque modèle enfant déclare `parent_model_ref` et `parent_model_version` ensemble ; le lien vise exactement une version immuable du modèle parent. Si le parent est aussi une classe Python directe modélisée, `ComponentMeta` vérifie cette correspondance. Pour deux composants runtime indépendants, la classe enfant peut fournir explicitement `__component_model_parent_spec__` avec le `ComponentModelSpec` parent exact : cette filiation générative n'impose aucun héritage Python, partage d'instance ou placement runtime. `ComponentMeta` vérifie la référence et la version du parent dans les deux cas et expose le tuple déterministe `__resolved_component_properties__`. Cette filiation de classes reste distincte de `ComponentHierarchy` runtime. Une propriété déclare un `type_ref` versionné, une description, une portée, une mutabilité, une visibilité, des opérations structurelles d'accès, une politique d'héritage, un mode de transmission, un niveau d'observation de changement, des validateurs et une provenance. Un défaut est représenté en JSON canonique et exige une référence d'origine. Les références de type utilisent la forme `type:<identifiant>.vN` ; le graphe nommé utilise `type-graph:<identifiant>.vN`. Tout modèle qui déclare des propriétés ou des contrats I/O typés porte le `type_graph_ref` exact du graphe auquel ils se rapportent. Chaque contrat I/O associe un `contract_ref` à son `type_ref` dans ce graphe.

Les opérations READ/WRITE/DELETE décrivent les opérations exposées par la propriété ; elles ne constituent pas à elles seules une autorisation d'appelant. La décision d'autorisation reste liée au contrat de sécurité et au runtime. De même, la présence d'une capacité dans le modèle ne vaut pas disponibilité ou admission.

Le digest SHA-256 est calculé sur une représentation JSON déterministe, triée et indépendante de l'ordre de déclaration des propriétés et des références. Les collections déclaratives sont des tuples ou frozensets ; aucun objet mutable n'est incorporé au modèle. Aucune valeur d'instance ou dépendance de déploiement n'est ajoutée à `ComponentModelSpec`.

La métaclasse valide `__component_model_spec__` à la création de la classe lorsqu'elle est explicitement déclaré et vérifie que sa référence de métaclasse correspond à la métaclasse qui construit la classe. L'absence de spécification reste autorisée pendant la migration progressive des composants historiques.

Le graphe récursif de types est défini séparément par ComponentTypeGraphSpec. La liaison explicite vérifie le nom/version du graphe, les types des propriétés, les contrats I/O et les défauts déclarés. Le résolveur pur des propriétés héritées est implémenté dans `component_model.py` et invoqué par `ComponentMeta` sur les classes enfants déclarant leur parent versionné. `ComponentMeta` installe les descripteurs typés à partir de `__resolved_component_properties__` ; ils conservent le stockage des valeurs sur l'instance, valident chaque valeur par le `ComponentTypeGraphSpec` lié et préservent `ObservableObject`. Une classe possédant des propriétés génératives doit fournir `__component_type_graph__` avec la référence exacte du modèle.

## 3. Propriétés, portée et héritage

### 3.1 Portées canoniques

Toute propriété doit déclarer une portée explicite :
- **modèle** : invariant de définition, versionné ;
- **spécialisation** : invariant de famille ou variante ;
- **instance/configuration** : paramètre fourni à la construction ;
- **déploiement** : binding, factory, endpoint, secret ou ressource injectée ;
- **runtime** : état mutable, compteur, handle, processus, erreur ou reçu ;
- **calculée** : valeur dérivée, avec source et règle de calcul ;
- **placement** : relation hiérarchique, budget ou enveloppe gérés par le runtime.

Une valeur ne change pas de portée implicitement au fil de l'héritage. Les propriétés runtime et de déploiement ne sont jamais transformées en propriétés de classe.

### 3.2 Définition obligatoire d'une propriété

Chaque propriété générative doit spécifier :
- nom canonique et alias éventuels ;
- description sémantique ;
- type déclaré et version du contrat ;
- portée ;
- valeur par défaut et origine de cette valeur ;
- validateur et contraintes ;
- mutabilité ;
- visibilité et sensibilité ;
- droit de lecture, écriture, suppression et invocation ;
- règle de transmission/héritage ;
- comportement en cas de conflit ;
- valeur ou erreur de résolution ;
- provenance et modèles qui justifient sa présence.

Un nom identique ne suffit pas à établir une propriété commune. Par exemple, `interval_seconds` peut désigner une cadence de scan Git, d'échantillonnage matériel ou d'attente d'un worker : ces propriétés ne sont communes que si unité, événement déclencheur, sémantique, portée et effets sont réellement identiques.

### 3.3 Politiques d'héritage

Les seules politiques génériques initialement autorisées sont :
- `never` : aucune propagation ;
- `default` : valeur par défaut héritable, remplaçable explicitement ;
- `override` : redéfinition explicite et validée ;
- `intersect` : intersection de restrictions dont la sémantique est identique ;
- `multiply` : composition multiplicative de facteurs relatifs compatibles ;
- `minimum` : minimum de plafonds de même dimension et unité.

Aucune propagation implicite. Une politique doit être définie pour la propriété, pas choisie seulement parce qu'elle est commode.

La résolution suit un lien parent de modèle explicite et versionné, fourni à la fonction pure `resolve_component_model_properties`. Elle ne recherche pas de parent dans un catalogue global et ne consulte pas ComponentHierarchy. `never` omet la propriété. `default` hérite le défaut parent uniquement si l'enfant ne fournit pas le sien. `override` permet la redéfinition enfant sans changement de type/portée ni élargissement des permissions, visibilité, transmission ou détail d'observation. `intersect` attend des ensembles JSON finis de valeurs autorisées et calcule leur intersection. `multiply` attend des facteurs numériques positifs, et `minimum` des plafonds numériques non négatifs ; ces deux opérations exigent un type scalaire numérique, une unité déclarée identique et le graphe typé lié aux deux modèles. Les opérandes sont déclarés dans `inheritance_constraint_json`, séparément du défaut métier ; `inheritance_unit` est obligatoire pour `multiply` et `minimum`. Lorsque ces opérations nécessitent le graphe pour résoudre une classe, celui-ci est fourni par `__component_type_graph__` dans la classe ou hérité du parent si sa référence de graphe est identique. Une intersection vide, un conflit d'unité/type, une contrainte non typée ou un élargissement de sécurité fait échouer la résolution. Les alias et validateurs hérités sont conservés. Une propriété d'observation effectivement héritée impose également un `observability_profile_ref` explicite au modèle enfant ; ce profil n'est pas injecté implicitement depuis le parent. Le `ComponentTypeGraphSpec` valide les opérandes dès la validation du modèle : chaque valeur autorisée de `intersect` est contrôlée séparément contre le type de la propriété ; les opérandes de `multiply` et `minimum` sont contrôlés contre un type scalaire numérique.

Les permissions ne s'élargissent jamais par héritage. `intersect` ne s'applique qu'à des ensembles de restrictions dont le sens est démontré. Les secrets, connexions, factories, bindings, handles, états, processus, tâches, résultats et identités d'instance utilisent `never`.

L'héritage de classe ne reproduit jamais ComponentHierarchy. La relation parent/enfant runtime, les budgets relatifs et les placements sont résolus par les mécanismes existants du Scheduler/Registry.

### 3.4 Identité

Séparer obligatoirement :
- identité/version/digest du modèle ;
- identité de classe concrète ;
- `component_ref` et identité propre de l'instance ;
- nom lisible historique ;
- références métier (projet, spécialiste, laboratoire, dépôt) ;
- identifiants de déploiement et de runtime.

Aucun identifiant métier ne remplace l'identité runtime. Une relation hiérarchique n'implique ni propriété, ni délégation, ni autorisation.

## 4. Accès étendus, introspection et descripteurs

### 4.1 Contrat d'accès

Les accès étendus couvrent les accès au modèle, à la classe, à l'instance et aux propriétés calculées. Chaque opération doit identifier son sujet, sa portée, son droit requis et son résultat typé.

Le système doit distinguer :
- introspection des métadonnées de modèle ;
- résolution d'une propriété effective à travers les niveaux autorisés ;
- lecture d'une valeur d'instance ;
- écriture ou suppression d'une valeur mutable ;
- accès à une propriété calculée ;
- invocation d'une opération déclarée ;
- accès cellulaire à une autre instance.

Une lecture des métadonnées n'est pas une lecture de l'état runtime. Une résolution de capacité n'est pas une permission, une disponibilité ni une admission.

### 4.2 Protocoles Python concernés

Les protocoles Python peuvent être employés comme mécanismes d'accès, d'introspection et d'instrumentation :
- métaclasse : `__new__`, `__init__`, `__prepare__`, `__call__`, `__instancecheck__`, `__subclasscheck__` ;
- descripteur : `__set_name__`, `__get__`, `__set__`, `__delete__` ;
- instance : `__getattribute__`, `__getattr__`, `__setattr__`, `__delattr__`, `__dir__` ;
- protocoles d'itération et de contexte seulement lorsqu'ils font partie du contrat explicite de l'objet.

Ces hooks ne doivent pas dissimuler la logique métier, déclencher une recherche, bloquer, faire des appels réseau ou modifier le Scheduler. Ils appliquent validation, contrôle d'accès, résolution déclarée, instrumentation et délégation locale bornée.

Ne pas surcharger tous les hooks par principe. Chaque hook doit répondre à un besoin documenté et testé. Préserver la compatibilité avec `ABCMeta`, `ABC`, `ObservableObject` et les descripteurs d'observation existants.

### 4.3 Descripteurs et résolution

Un descripteur génératif doit connaître son nom, sa définition, son type, sa portée, sa mutabilité, ses droits et sa politique d'héritage. Il ne doit pas confondre valeur de classe, valeur par défaut, stockage d'instance et état runtime.

- `__set_name__` enregistre le nom déclaré de façon déterministe.
- `__get__` distingue accès par classe et accès par instance.
- `__set__` valide type, portée, mutabilité et permission avant mutation.
- `__delete__` refuse la suppression d'une propriété obligatoire ou immuable.
- L'introspection expose les métadonnées publiques sans révéler secrets, handles ou valeurs sensibles.
- Les erreurs d'accès sont explicites, stables et typées.

Le descripteur génératif `ComponentPropertyDescriptor` expose la spécification sur accès de classe et une valeur validée sur accès d'instance. Il applique les opérations READ/WRITE/DELETE déclarées, conserve les valeurs dans le dictionnaire de l'instance sous une clé privée unique et copie les valeurs JSON imbriquées à la lecture comme à l'écriture : une mutation imbriquée doit être réaffectée explicitement pour être persistée. Un défaut JSON est décodé en copie à chaque lecture. Une propriété INSTANCE ou DEPLOYMENT immuable sans défaut accepte une seule affectation d'initialisation si aucune valeur n'existe encore ; cette initialisation n'ajoute pas l'opération WRITE au contrat public.

Les propriétés COMPUTED doivent avoir un descripteur Python explicite dans la classe ou une base. `ComponentComputedPropertyDescriptor` délègue le calcul et valide le résultat avec le graphe typé ; aucune valeur par défaut ni écriture/suppression n'est admise. Les alias générés partagent le stockage canonique et ne peuvent masquer un attribut ou une méthode existante.

Les descripteurs ne remplacent pas `ObservableObject` : les hooks génériques `__getattribute__`, `__setattr__` et `__delattr__` restent chargés de l'instrumentation d'accès déclarée dans `__observed_attributes__`. Cette instrumentation décrit les accès/exécutions ; elle ne se substitue pas aux notifications de changement de valeur déclarées dans `ComponentPropertySpec.observation`. La remontée hiérarchique des notifications reste régie par la section 5.3 et doit utiliser les mécanismes de communication existants, sans bus ou collecteur parallèle.

### 4.4 Accès locaux et intercomposants

Un accès direct à une propriété de son propre objet peut être local et synchrone si le contrat le prévoit. Un appel de méthode locale n'est autorisé que dans le périmètre du composant, avec signature et permission déclarées.

Aucun composant ne prend une référence d'objet d'un autre composant pour invoquer directement ses méthodes métier. Toute interaction intercomposants passe par les contrats cellulaires et ComponentProxy, via les mécanismes canoniques EventBus/Scheduler. Les accès DataBlock réutilisent ComponentDataBlockAccess et DataHandle/memfd.

## 5. Typage fortement structuré, itératif et récursif

### 5.1 Types de contrats

Les propriétés, paramètres, commandes, événements, réponses, contextes et résultats publics doivent utiliser des types explicites. `Any` ne doit pas être le type par défaut d'un contrat public.

Un contrat de type peut décrire :
- types scalaires et contraintes ;
- unions discriminées ;
- tuples et collections homogènes ;
- mappings à clés/valeurs typées ;
- structures nommées et versionnées ;
- références à d'autres définitions ;
- types récursifs ;
- paramètres génériques et contraintes ;
- valeurs optionnelles distinctes des valeurs nulles métier.

Toute conversion depuis une représentation externe est validée à la frontière. Les types ne sont pas déduits d'un échantillon de données.

### 5.2 Parcours itératif et récursif

Les graphes de types peuvent être récursifs et composés. Leur validation utilise un parcours déterministe avec ensemble des nœuds visités, suivi de références et limites explicites de profondeur/nœuds lorsque nécessaire.

Le typage doit couvrir :
- validation des définitions et références ;
- compatibilité des versions ;
- validation des valeurs à l'entrée ;
- validation des arguments et réponses ;
- validation des valeurs de retour et événements ;
- validation de la sérialisation/désérialisation ;
- validation des messages cellulaires et DataHandles.

#### Première représentation Python normative du graphe

Le schéma courant du graphe est `missipy.component.type_graph.v2`. Le graphe peut être validé seul pour ses définitions et valeurs ; pour lier un modèle, il doit porter une référence `graph_ref` versionnée qui correspond exactement au `type_graph_ref` du modèle.

Le module src/contracts/component_types.py fournit :
- ComponentTypeSpec et ComponentTypeFieldSpec : nœuds nommés/versionnés et champs de structures ;
- ComponentTypeKind : scalar, enum, array, tuple, map, struct et union ;
- ComponentScalarType : string, integer, number, boolean et null ;
- ComponentTypeGraphSpec : tuple immuable des définitions, référence de graphe nommée/versionnée, digest déterministe, résolution des références et parcours itératif ;
- ComponentTypeGraphSpec.validate_model() : vérification de la correspondance exacte `type_graph_ref`, des types de propriétés et de contrats I/O et de la validité typée des défauts ;
- ComponentTypeGraphSpec.validate_value() : validation itérative d'une valeur selon un type racine.

Les références sont exactes et versionnées. Toutes les arêtes d'un graphe doivent aboutir à une définition présente ; une définition dupliquée ou une référence inconnue est refusée. Les cycles entre définitions sont autorisés et parcourus avec un ensemble de nœuds visités. Ils ne provoquent pas de récursion Python ni de génération d'objets imbriqués.

Les tableaux, tuples, mappings et structures vérifient leurs éléments/champs de façon itérative. Les unions essaient leurs alternatives dans l'ordre déclaré avec un budget partagé de nœuds. Les mappings contractuels utilisent des clés chaîne. Les structures refusent les champs inattendus sauf si un type additionnel est déclaré. Les enums portent des valeurs scalaires JSON canoniques. Les types scalaires peuvent déclarer des bornes numériques et des longueurs. Chaque type scalaire string déclare obligatoirement max_length, plafonné à 1 Mio ; les longueurs minimales/maximales sont également plafonnées à 1 Mio. Les entiers de contrat sont limités à 4096 bits. Aucun motif regex libre n'est exécuté par ce validateur : les contrôles métier complémentaires restent des validateurs explicitement déclarés.

Le graphe est immuable et borne le nombre de définitions (4096 au maximum) et d'arêtes (65536 au maximum). Les enums sont limitées à 256 valeurs et 256 caractères par valeur, ainsi qu'à 16384 valeurs et 4 Mio cumulés par graphe. La validation de valeurs est bornée par max_value_nodes (16384 par défaut, 65536 au maximum) et max_value_depth (128 par défaut, 256 au maximum). Le budget compte aussi les tâches créées par les alternatives d'union et les enfants des collections, avant leur mise en file. Une structure Python cyclique fournie comme valeur est refusée ; une valeur récursive finie est acceptée si elle satisfait le graphe.

La première représentation valide les valeurs JSON natives (dict/list/tuple et scalaires intégrés) à une frontière déclarée. Les unions sont non discriminées ; le graphe n'implémente pas encore les paramètres génériques, substitutions ou validateurs sémantiques personnalisés. Elle ne constitue ni une sérialisation universelle des objets Python, ni une autorisation, ni un moteur d'exécution, ni un registre runtime. Les références de propriétés et de contrats restent déclaratives ; leur résolution et la validation des défauts sont effectuées par `ComponentTypeGraphSpec.validate_model()` contre le graphe nommé et versionné.

Une référence récursive déclarée n'est pas une récursion d'exécution. La validation des types ne déclenche pas la recherche scientifique ou l'exécution applicative.

### 5.3 Observations déclaratives des changements de propriétés

`ComponentPropertySpec.observation` distingue trois politiques : `none`, `change_metadata` et `change_value`. Le niveau par défaut est `none`, afin que l'observation des valeurs soit explicitement déclarée et ne transforme pas chaque accès Python en journal métier.

- `change_metadata` publie le fait du changement avec les références du composant, du modèle, de la propriété et du type, sans sérialiser l'ancienne ou la nouvelle valeur. Il convient aussi aux propriétés sensibles.
- `change_value` ajoute les valeurs précédente et nouvelle, validées par le graphe de types. Il est réservé aux propriétés de visibilité `public` avec une transmission `event_metadata`.
- Une propriété `secret` ne produit aucune observation. Une propriété `sensitive` ne peut produire que des métadonnées ; aucune valeur sensible ou secrète ne doit être copiée dans une trace.
- Les propriétés observées doivent être mutables avec une opération `write` ou `delete`, sauf les propriétés `computed`, dont la valeur peut changer par recalcul. Tout modèle qui active une observation de propriété déclare un `observability_profile_ref`. Ce profil décrit les règles de collecte, de filtrage, de destination et de conservation ; il ne crée ni composant ni transport.

Une modification réelle produit une notification unique portant l'identité de son objet source, sa propriété, son type et son horodatage. La notification remonte **de proche en proche** dans la hiérarchie d'objets : l'objet qui détecte l'opération notifie son parent immédiat ; chaque parent relaie la notification à son propre parent ; le niveau supérieur de la hiérarchie la publie finalement sur l'EventBus canonique. Chaque relais conserve l'identité et la provenance de la source et ne présente jamais la modification comme une mutation propre du parent. La remontée ne crée pas une seconde observation à chaque niveau.

Cette remontée utilise les relations parentales et les mécanismes de notification du modèle d'objet existant ; elle n'introduit ni collecteur central intermédiaire, ni service d'observation, ni bus, queue, proxy ou runtime parallèle. Le niveau supérieur ne constitue pas un agrégateur obligatoire : il effectue le relais final vers l'EventBus et ne doit pas reconstruire ou retraiter inutilement les notifications.

L'EventBus reste le transport commun. Les notifications qui y sont publiées servent principalement au composant `Log`, mais elles peuvent également être consommées par les mécanismes d'infrastructure autorisés (observation, télémétrie, diagnostic ou projections). Leur destination et leur contenu restent soumis aux profils déclarés, aux permissions et aux règles de confidentialité. Une notification n'est pas une commande et sa publication ne confère aucune autorité au consommateur.

Les relations hiérarchiques ne restreignent pas les communications ordinaires : les objets et composants conservent la capacité d'échanger à tous les niveaux autorisés, en utilisant les interfaces de communication existantes. À l'intérieur d'une hiérarchie d'objets, la notification parentale suit le lien parent immédiat ; entre instances Component distinctes, les interactions continuent de passer par les contrats cellulaires, ComponentCellAccess, ComponentProxy, EventBus et Scheduler B. Il est interdit de contourner ces frontières par un appel direct de méthode métier sur une autre instance Component.

Ces observations de valeurs restent distinctes des traces d'accès/exécution de `ObservableObject` et `ExecutionRecorder`, qui décrivent les accès et appels sans lire ni sérialiser les valeurs, ainsi que des événements métier. La voie passive existante `ComponentCellAccess.publish_observation()` sera adaptée explicitement pour publier les notifications destinées à `Log` et aux consommateurs d'infrastructure autorisés ; son contrat, ses destinations et ses tests devront être étendus sans ajouter de second bus. Le futur composant `Log` reste un composant standard, sans autorité sur les objets observés et sans dépendance fonctionnelle de leur part. Les observations produites par `Log` lui-même ne doivent pas être réémises dans son propre flux.

Le relais doit être borné et non récursif : recevoir ou relayer une notification ne constitue pas une nouvelle mutation observable. La provenance de la source et le chemin de remontée sont conservés, les doublons sont évités, et aucune valeur sensible ou secrète ne peut être ajoutée par un parent au contenu reçu. Une valeur calculée ne produit une notification que lorsque sa valeur calculée change effectivement.

### 5.4 Typage des générateurs

Le contrat actuel de base est `Component.tick() -> AsyncGenerator[Event, Any]`. Cette annotation historique ne constitue pas le niveau de typage cible.

Le contrat cible doit typer séparément :
- le type d'événement émis par `yield` ;
- le type de réponse injectée par `asend()` ;
- le type de terminaison éventuel ;
- les événements/commandes autorisés par état de protocole.

La valeur reçue par `asend()` doit être validée selon le protocole de réponse attendu. Ne pas prétendre que le Scheduler ou les composants sont déjà conformes tant que l'API et les tests n'ont pas été migrés.

## 6. Générateurs applicatifs, recherche et coopération Scheduler B

### 6.1 Deux mécanismes générateurs distincts

Il faut distinguer sans ambiguïté :

1. **Génération métaclassique** : création/validation rapide des définitions de classes et de leurs métadonnées. Elle ne contient pas de boucle de recherche et n'utilise pas `yield` pour faire progresser le travail métier.
2. **Génération coopérative applicative** : production incrémentale d'intentions/événements par les composants runtime. Elle utilise `tick()` et `yield Event(...)` selon le contrat existant, sous le pilotage de Scheduler B.

Le terme « générateur » ne doit jamais laisser croire que les métaclasses exécutent les recherches ou que le générateur applicatif génère les classes.

### 6.2 Boucles de recherche

Les boucles de recherche, d'exploration, d'itération scientifique, de polling applicatif et de traitement long appartiennent au code applicatif du composant ou à ses collaborateurs explicitement contrôlés.

Elles doivent :
- être bornées par budgets, deadlines, concurrence et conditions d'arrêt ;
- exposer des points de coopération et d'annulation ;
- produire des résultats incrémentaux typés ;
- conserver corrélation, provenance, version et état de progression ;
- éviter les attentes bloquantes dans la boucle asyncio ;
- conserver les résultats et checkpoints valides selon les règles de persistance du domaine ;
- ne pas créer leur propre Scheduler, queue, bus ou boucle d'orchestration concurrente.

Le Scheduler B pilote les cycles et décisions d'exécution. Un composant peut contenir une boucle applicative interne si elle est coopérative, bornée et exécutée dans le cycle qui lui est confié ; elle ne devient pas un ordonnanceur autonome.

### 6.3 Rôle de yield

`yield Event(...)` exprime une intention ou un événement selon le protocole de composant. Le Scheduler décide de son traitement, de son dispatch, de la reprise et de l'annulation.

Le composant peut recevoir une réponse via `asend(response)` si le protocole le prévoit. Cette réponse doit être typée, corrélée et validée. Un événement émis ne garantit ni admission, ni exécution, ni succès.

Ne pas remplacer le transport canonique par un retour direct de fonction, un callback intercomposant ou une file privée. Ne pas publier automatiquement un résultat durable ou vider un buffer sans demande/acquittement explicite lorsque le contrat existant exige une récupération explicite.

### 6.4 Exécution locale d'application contrôlée

Une application locale peut être exécutée dans le composant qui en possède la responsabilité ou par un composant exécutant autorisé. Son contrat déclare :
- identifiant/version de l'application ou de la capacité ;
- signature d'entrée/sortie et schémas ;
- permissions et appelants autorisés ;
- préconditions, limites et deadline ;
- mode d'exécution et conditions d'annulation ;
- provenance et observabilité ;
- politique de conservation et de transfert du résultat.

Les appels locaux à une fonction interne du même composant restent distincts des appels intercomposants. Les applications externes, processus et solveurs passent par la frontière LocalProcess ou un provider explicitement autorisé. Aucun shell implicite, aucun lancement par nom global, aucun processus orphelin et aucune annulation déclarée réussie avant fermeture/récolte effective.

## 7. Capacités, sécurité, communication et ressources

### 7.1 Capacités et autorisations

Toujours distinguer capacité déclarée, capacité configurée, disponibilité runtime, permission et admission Scheduler.

Les autorisations sont explicites, minimales, vérifiées au point d'exécution et corrélées à l'identité de l'appelant. Une relation parent/enfant, une spécialisation ou une déclaration de capacité ne confère pas d'autorisation.

Aucune permission ne s'élargit par héritage. Les secrets et credentials sont fournis au déploiement et ne figurent pas dans les modèles publics, contextes ou journaux.

### 7.2 Communication

- Un composant ne commande pas directement un autre composant.
- Les messages cellulaires transitent par l'EventBus canonique et les façades cellulaires existantes.
- Le Scheduler garde l'autorité d'orchestration, d'admission, de dispatch et de cycle de vie.
- Les événements de contrôle portent des types, références, digests et corrélations.
- Les données métier volumineuses passent par DataHandle/memfd selon le contrat existant ; pas de payload volumineux arbitraire dans les événements.
- Le producteur conserve la propriété de ses résultats jusqu'à transfert/acquittement explicite.
- Aucun transport alternatif, bus privé ou publication automatique n'est introduit.

### 7.3 Ressources et cgroups

Les modèles peuvent déclarer des besoins, plafonds ou profils. Ils ne calculent pas et n'appliquent pas eux-mêmes les budgets effectifs.

Scheduler B/Registry/ComponentHierarchy restent autorités pour placement et budgets. Les règles de composition `multiply` et `minimum` ne sont valides que pour des dimensions et unités compatibles.

Un budget calculé ne prouve pas son application par le noyau. Les objets Python co-localisés dans le processus Scheduler ne bénéficient pas de quotas cgroup indépendants. Une isolation OS indépendante exige une frontière de processus réelle. Les composants et leurs descendants restent dans l'enveloppe hiérarchique assignée.

## 8. Familles et composants de référence

La taxonomie est un outil d'analyse ; elle ne préjuge pas du nombre final de métaclasses. Les familles candidates à confronter sont Service, Specialist, Integration, Executor, Observer, Laboratory et Composition. Une facette peut être préférable à une famille si elle décrit une capacité transversale sans identité sémantique autonome.

Le modèle doit couvrir les composants existants et les composants futurs explicitement décidés :

- **Git Exchange** : composant d'intégration dédié à la surveillance du dépôt d'échange, la vérification de provenance des artefacts, la collecte/publication du `server_context` et la transmission de candidats vérifiés au SDF.
- **Poubelle** : composant d'intégration GitHub distinct, dédié à l'intake des Issues, à la vérification de filiation, à la persistance/readback et à la réconciliation ProjectV2. Il conserve son modèle, son identité, son cycle de vie et son `ComponentProxy` propres. Des méthodes réellement communes peuvent être factorisées sans fusionner les deux composants.
- **SDF** : spécialiste scientifique. Il reçoit des intake validés et garde la décision scientifique. Il ne possède pas les composants standards qu'il sollicite.
- **LocalProcess** : composant standard d'exécution locale contrôlée, indépendant ; les appelants autorisés sont explicitement déclarés.
- **Services** : PostgreSQL, LLM, E5 et Qdrant restent des composants distincts avec leurs autorités et sémantiques propres.
- **Exécutants Love** : composants standards indépendants, de même famille générale, utilisés via interfaces cellulaires ; ils ne sont pas des sous-spécialistes SDF.
- **ConfiguredLaboratory** : composant de configuration/laboratoire selon son contrat réel ; ne pas lui attribuer le rôle d'un moteur de recherche complet sans implémentation.
- **Observers** : KernelTelemetry et LinuxHardwareCollector gardent leurs sources, unités et sémantiques distinctes.
- **Gare** : laboratoire de développement du SDF et du reste du projet, spécialisé à partir du modèle génératif commun des laboratoires. Son profil et son catalogue de logiciels sont déclarés dans `[laboratories][gare]` de `components.ini`. Le SDF reste indépendant : aucun rattachement permanent ni aucune liaison de modèle/propriétés au laboratoire. Les communications utilisent les contrats de visite et de messagerie existants.
- **Metro Opera** : composant indépendant qui expose ses propres services.
- **Bibliothèque** : composant autonome de connaissances, extérieur aux laboratoires, avec registres de connaissances/sources/provenances/versions.
- **Relay** : espace d'apprentissage (« cabane du SDF »), indépendant ; le SDF en est utilisateur/bénéficiaire, pas propriétaire.
- **Kiosk** : catalogue immuable/versionné des composants, capacités et disponibilités ; il ne remplace ni Registry ni Scheduler.

Ces composants futurs entrent dans le modèle conceptuel, sans prétendre qu'ils sont déjà implémentés. Ne pas inventer d'autres composants futurs sans décision ou source explicite.
- Relay, Metro Opera et Kiosk sont des ressources facultatives du SDF, jamais des dépendances de démarrage ou d'analyse. Le SDF les consulte seulement lorsqu'un composant correspondant est réellement composé et qu'un contrat cellulaire est disponible. Leur absence, indisponibilité, erreur ou réponse partielle réduit les informations disponibles et doit être tracée ; elle ne bloque pas la production d'une proposition scientifique. Aucun `component_ref`, service ou résultat n'est présumé ni inventé.

## 9. Laboratoires, consultations et hiérarchie runtime

La Gare est un laboratoire configuré comme les autres laboratoires du projet. Son modèle est une spécialisation versionnée du modèle génératif générique des laboratoires ; son profil et son catalogue logiciel proviennent de `config/components.ini` sous `[laboratories][gare]`. Le catalogue INI décrit les logiciels et sondes déclarés ; une sonde ne prouve ni l'exécution d'une visite ni la disponibilité d'un fournisseur runtime.

Le SDF est un spécialiste indépendant de Gare. Son modèle génératif et ses propriétés ne contiennent pas de référence permanente au laboratoire. Gare est son laboratoire de développement, mais son activation ou son catalogue de capacités ne conditionnent pas la construction du composant SDF ni son enregistrement dans Scheduler B.

Lorsqu'un spécialiste doit consulter un laboratoire, la relation est portée par la demande effective : `LaboratoryVisitRequest` ou `SpecialistLaboratoryMessageV2` identifie le spécialiste, le laboratoire d'origine/de destination, l'objectif, les contrats d'entrée/sortie, le contexte et la route de retour. Ces références décrivent l'échange et sa provenance ; elles ne créent ni appartenance durable, ni filiation de modèle, ni lien de propriétés.

Chaque composant SDF, exécutant, service ou laboratoire conserve sa propre identité et son propre `ComponentProxy`. Scheduler B reste l'autorité unique d'enregistrement runtime, d'admission, de placement, de dispatch et de cycle de vie. Les interactions intercomposants passent par les interfaces cellulaires canoniques ; aucune relation d'appartenance métier ne les remplace.

Le SDF sollicite les autres laboratoires selon leurs contrats, capacités et disponibilités. Il ne les instancie pas et ne prend pas autorité sur leur construction runtime, leur admission ou leur exécution.

LocalProcess peut être placé hiérarchiquement sous Poubelle dans la composition actuelle ; cette relation décrit hiérarchie et budgets, pas une permission implicite. Git Exchange reste un composant pair distinct et possède ses propres autorisations d'appel. Tout appelant additionnel doit être explicitement autorisé.

## 10. Tests de conformité obligatoires

Avant toute migration, créer des tests purs et déterministes pour :

1. amorçage et compatibilité des métaclasses avec `ABCMeta`, `Component` et `ObservableObject` ;
2. génération stable, digest, provenance et version ;
3. refus des bases/facettes/combinaisons incompatibles ;
4. résolution des propriétés et chacune des politiques d'héritage ;
5. séparation des portées modèle, instance, déploiement, runtime et calculée ;
6. descripteurs et hooks d'accès, mutabilité, suppression et permissions ;
7. graphes de types récursifs, cycles interdits, références manquantes et limites ;
8. validation des signatures, événements, réponses `asend()` et résultats ;
9. absence de boucle/I/O/recherche dans le chemin métaclassique ;
10. absence d'accès direct intercomposants ;
11. absence de création de Scheduler, bus, proxy ou runtime parallèle ;
12. stabilité de sérialisation et compatibilité/versionnement.

Les tests purs de métaclasses ne prouvent pas le fonctionnement runtime. Les tests d'intégration doivent conserver le vrai Scheduler B, le vrai ComponentProxy et les transports canoniques. Ne pas substituer un faux Scheduler lorsqu'un parcours réel est exigé.

La migration doit conserver des tests de chemin vivant pour les capacités déjà intégrées. Un backend dummy peut être utilisé pour les tests unitaires isolés, mais ne prouve pas un chemin d'intégration réel.

## 11. Règles de migration du code existant

- Auditer les implémentations avant de concevoir une abstraction : ne pas déduire le contrat d'un nom de classe.
- Construire la matrice propriété par propriété et conserver les preuves (classes, usages, tests).
- Ne créer une propriété commune que si nom, sémantique, type, portée, mutabilité, défaut, validation, visibilité, transmission et conflit sont compatibles.
- Ne pas déplacer la logique métier dans les métaclasses ou une superclasse universelle.
- Ne pas imposer un constructeur commun aux composants si leurs dépendances et cycles d'initialisation diffèrent.
- Préserver les frontières d'injection et les factories existantes ; les dépendances runtime ne sont pas des propriétés héritées.
- Introduire le générateur et les spécifications immuables d'abord, puis les métacomposants minimaux, puis un composant pilote, enfin migrer progressivement.
- Garder le runtime existant fonctionnel pendant chaque étape ; pas de big-bang ni de second framework.
- Git Exchange et Poubelle restent deux composants GitHub distincts, avec deux modèles et deux proxies. Une factorisation de fonctions internes ne fusionne pas leurs identités runtime.
- Les composants futurs sont modélisés sans simuler une implémentation absente.
- Tout écart constaté entre le modèle et le code est documenté comme écart, jamais masqué par une annotation ou un test artificiel.

## 12. Validation et livraison de chaque changement

Chaque phase doit annoncer :
```text
code_rule_review: done
code_rule_update_required: true|false
code_rule_reason: ...
live_path_status: green|red|transition|n/a
```

- `green` : chemin vivant attendu et testé ;
- `red` : chemin attendu cassé ;
- `transition` : capacité en cours d'intégration ;
- `n/a` : changement documentaire, audit ou contrat sans capacité exécutable.

Avant livraison : tests ciblés, Ruff, vérification des imports et types concernés, `git diff --check`, revue de sécurité et de compatibilité. Ne jamais déclarer une commande exécutée si elle ne l'a pas été. Séparer preuves locales fournies par le mainteneur, tests automatisés exécutés dans le dépôt et simple audit statique.

Un changement de contrat public doit être versionné et accompagné de tests de compatibilité/migration. Une modification documentaire ne prouve pas une implémentation.

## 13. Revue des règles et résolution des contradictions

À chaque phase :
- identifier les règles applicables ;
- vérifier les décisions récentes et les contrats réels ;
- relever toute formulation historique devenue obsolète ;
- modifier le code pour respecter les règles, et non les règles pour excuser une dérive ;
- compléter le présent document uniquement lorsqu'une technique ou frontière nouvelle mérite une règle durable ;
- ajouter des tests de règles lorsque l'invariant est automatisable.

Les décisions récentes suivantes prévalent sur les descriptions historiques contraires :
- Git Exchange et Poubelle restent deux composants d'intégration distincts, avec des responsabilités et des modèles propres ;
- Scheduler B et l'EventBus canoniques restent inchangés et seuls ;
- les métaclasses ne font pas de recherche et n'exécutent pas de boucle applicative ;
- `yield` relève du générateur coopératif de composant, piloté par Scheduler B ;
- les accès étendus et descripteurs ne contournent pas les frontières cellulaires ;
- Gare, Relay, Kiosk, Metro Opera et Bibliothèque sont des composants conceptuels indépendants selon leurs rôles déclarés ;
- le modèle génératif ne constitue pas une implémentation runtime tant que le code et les tests n'ont pas été migrés.

---

## Corpus antérieur conservé

Le contenu historique ci-dessous est conservé pour préserver les règles spécialisées déjà établies (CLI/E5, rapports atomiques, chemin vivant, Git, transport, memfd, processus locaux, expériences, PostgreSQL/Qdrant, configuration, hiérarchie, Gare et autres décisions de phases). Il reste applicable lorsqu'il ne contredit pas les règles normatives consolidées ci-dessus. En cas de divergence, la première partie de ce document prévaut.


## Corpus historique — philosophie initiale et addenda conservés
## Micro-Kernel Coopératif IA

### Vision

L'objectif de ce projet est de concevoir un micro-kernel coopératif destiné à l'orchestration d'une plateforme IA modulaire, observable et déterministe.

Le système s'inspire davantage de l'architecture d'un système d'exploitation que d'une application Python traditionnelle.

Chaque fonctionnalité est un composant indépendant.

Aucun composant n'appelle directement un autre composant.

Les demandes d'exécution transitent par des événements soumis au Scheduler central, qui applique les politiques, ordonne et dispatche. Les messages cellulaires entre composants transitent par l'EventBus canonique ; celui-ci assure leur livraison et leur observation sans prendre les décisions d'orchestration.

Le Scheduler constitue le cœur du système. Il ne contient aucune logique métier. Il orchestre uniquement l'exécution, les ressources, les priorités, les politiques de sécurité et le cycle de vie des composants.

## Principes fondamentaux

- Tout est un composant.
- Tout est piloté par événements.
- Tout composant est une coroutine coopérative.
- Toute décision est déterministe.
- Toute exécution est rejouable.
- Toute activité est observable.
- Toute fonctionnalité est extensible sans modification du noyau.

## Philosophie de développement

Le projet privilégie systématiquement :

- la bibliothèque standard Python avant toute dépendance externe ;
- Python 3.14 et les mécanismes modernes du langage ;
- le typage statique exhaustif ;
- les `dataclass(frozen=True)` pour les données immuables ;
- les générateurs (`yield`) plutôt que les appels bloquants ;
- les événements plutôt que les appels directs ;
- la composition plutôt que l'héritage profond ;
- le chargement paresseux (`Lazy Loading`) ;
- les politiques explicites plutôt que les comportements implicites ;
- des composants faiblement couplés ;
- des structures facilement testables et rejouables.

## Contrat d'un composant

Un composant ne commande pas directement un autre composant et ne lui délègue pas une capacité par appel direct.

Il exprime une demande d'exécution par une intention typée :

```python
yield Event(...)
```

Le Scheduler est le seul autorisé à interpréter cette intention.

Le contrat de base d'un composant expose les hooks `initialize()`, `tick()` et `context()`. `on_cell_message(event)` est un point d'entrée optionnel pour les messages cellulaires entrants ; il ne remplace ni le Scheduler ni les politiques d'exécution.

Le reste de son comportement est géré par le noyau.

## Instrumentation native

Les mécanismes d'introspection de Python sont utilisés comme infrastructure de contrôle et d'observabilité.

Les hooks tels que :

- `__new__`
- `__init__`
- `__getattribute__`
- `__getattr__`
- `__setattr__`
- `__call__`
- `__iter__`
- `__enter__`
- `__exit__`

ne contiennent aucune logique métier.

Ils servent exclusivement à :

- produire des événements ;
- mesurer les performances ;
- appliquer les politiques ;
- assurer le chargement paresseux ;
- alimenter la télémétrie ;
- tracer l'exécution ;
- garantir la reproductibilité.

Chaque composant est exposé au noyau à travers un `ComponentProxy`. Celui-ci encadre son initialisation, sa coroutine `tick()`, les événements soumis au Scheduler, sa boîte de réception cellulaire et l'exposition de son contexte. Il préserve ainsi l'isolation entre le noyau et le composant sans transformer les appels de messages en appels directs.

## Contexte global

Le Scheduler construit périodiquement une vision cohérente du système à l'aide de la primitive `GET_CONTEXT_ALL`.

Chaque composant publie son état sous forme de `ContextEvent`.

Le `ContextCollector` agrège ces informations dans un `GlobalContextSnapshot` immuable, qui est ensuite transformé en `InferenceContext` destiné aux moteurs de raisonnement, à OpenVINO, au MCTS ou à tout autre composant décisionnel.

Cette approche permet d'adapter dynamiquement les priorités, les ressources et les stratégies d'exécution sans rompre le déterminisme du noyau ni introduire de dépendances directes entre les composants.

## Décisions architecturales maintenues

- Le Context Engine est une brique fondamentale du noyau, et non un simple module.
- Le ComponentProxy est obligatoire et fait partie du contrat du kernel.
- Le Scheduler construit un `GlobalContext` qui influence les décisions d'exécution sans casser le déterminisme.
- La Queue est le chemin de commande déterministe.
- L'EventBus assure le transport cellulaire local canonique et l'observation ; il ne prend pas les décisions d'orchestration.

## État actuel du modèle après Phase 2.6

La philosophie initiale reste valide, mais le modèle s'est précisé.

Le Scheduler n'est plus décrit comme un interprète monolithique : il orchestre une chaîne explicite.

```text
Scheduler.emit()
-> PolicyEngine.decide()
-> PriorityQueue
-> Scheduler.run()
-> Dispatcher
-> Handler
```

L'`EventBus` ne prend pas les décisions d'orchestration et ne commande pas directement les composants. Il assure la livraison des messages cellulaires ainsi que leur observation pour la télémétrie, le recorder et le replay. Le Scheduler reste l'autorité unique pour l'admission, la politique, la queue, le dispatch et le cycle de vie.

Le chemin d'inférence ne dépend jamais directement d'un runtime concret :

```text
InferenceRequestHandler
-> InferenceAdapter
-> BackendRegistry
-> InferenceBackend
```

Tout backend réel doit être enregistré explicitement dans `BackendRegistry` et autorisé explicitement par `PolicyEngine`.

Aucun backend d'inférence ne doit être ajouté par défaut implicite.

Un runtime réel, comme OpenVINO, est autorisé uniquement comme adaptateur explicite, isolé, testable, et chargé à la frontière prévue. Il ne doit jamais devenir une dépendance implicite du Scheduler, du noyau, d'un contrat abstrait ou d'un composant métier.

## Addendum Phase 4.12-r2 — Application aux outils temporaires, E5 et futures phases

Cet addendum ne remplace pas les règles précédentes.

Il précise comment appliquer la philosophie du micro-kernel aux outils créés pendant les phases de développement, notamment les outils E5 de build, search, inspect et rebuild.

### 1. Les outils CLI ne sont pas une exception au style kernel

Un outil CLI est un adaptateur temporaire.

Il peut exister pour tester, diagnostiquer ou piloter une fonctionnalité pendant le développement, mais il ne constitue pas une zone spéciale où les règles du projet seraient affaiblies.

Même exposée par une CLI, une fonctionnalité doit être écrite comme un futur composant pilotable par événement.

La CLI peut :

- parser les arguments ;
- transformer les arguments en intention typée ;
- appeler un use-case local en attendant son intégration au Scheduler ;
- convertir le résultat en texte, JSON, fichier, code retour ou message d'erreur.

La CLI ne doit pas :

- contenir la logique métier principale ;
- propager `argparse.Namespace` hors de la couche d'adaptation ;
- charger implicitement un backend réel ;
- créer des politiques implicites ;
- contourner le modèle du noyau dans du code destiné à devenir composant.

### 2. Toute CLI doit produire une intention typée

Après parsing, une CLI doit produire une structure immuable représentant l'intention demandée.

Exemples attendus :

```python
@dataclass(frozen=True, slots=True)
class E5SearchCommand:
    index: Path
    query: str
    limit: int
    min_score: float | None
```

```python
@dataclass(frozen=True, slots=True)
class E5RebuildCommand:
    index: Path
    source_dirs: tuple[Path, ...]
    validation_queries: tuple[str, ...]
```

Le cœur d'exécution doit dépendre de ces commandes, pas de `argparse.Namespace`.

### 3. Toute règle de décision doit être une politique explicite

Les seuils, limites, filtres, gates, stratégies de promotion et règles d'écriture ne doivent pas rester dispersés dans la CLI.

Ils doivent être exprimés par des politiques typées, immuables et testables.

Exemples :

```python
@dataclass(frozen=True, slots=True)
class E5SearchPolicy:
    limit: int
    min_score: float | None
```

```python
@dataclass(frozen=True, slots=True)
class E5DiagnosticGatePolicy:
    min_chunks: int
    max_empty_texts: int
    max_missing_source_metadata: int
    max_dimension_mismatches: int
```

```python
@dataclass(frozen=True, slots=True)
class ReportWritePolicy:
    report_file: Path | None
    atomic: bool = True
```

Une politique doit être validée à la construction, puis transmise explicitement.

### 4. Tout résultat doit être immuable, observable et sérialisable

Un use-case doit produire un résultat stable.

Le résultat doit pouvoir être :

- testé directement ;
- transformé en texte ;
- transformé en JSON stable ;
- enregistré comme artefact d'audit ;
- rejoué ou comparé.

Les méthodes attendues sont typiquement :

```text
to_text()
to_json_dict()
```

La sérialisation ne doit pas remplacer le contrat : elle en est seulement une projection.

### 5. Les effets de bord restent en bordure

Les accès fichiers, `stdout`, `stderr`, `sys.exit`, le chargement d'un runtime externe et l'écriture de rapports sont des effets de bord.

Ils doivent rester dans les couches d'adaptation.

Un use-case testable ne doit pas dépendre directement de :

- `sys.argv` ;
- `sys.exit` ;
- `stdout` ou `stderr` ;
- `argparse.Namespace` ;
- chemins temporaires implicites ;
- backend réel chargé sans injection ;
- écriture JSON dupliquée.

Les écritures de rapports doivent être centralisées, atomiques et testées.

Le writer JSON partagé est porté par contracts.report_io : il crée un temporaire
unique dans le répertoire cible, ferme le fichier avant remplacement et nettoie
le temporaire même si la validation ou le remplacement échoue. inference.report_io
reste une façade de compatibilité. Les stores et adaptateurs qui ont un contrat
spécifique (encodage, création exclusive, fsync, validation avant remplacement,
append-only) peuvent conserver leur writer dédié, mais doivent garantir les mêmes
propriétés de collision, d'intégrité et de nettoyage adaptées à leur sémantique.

### 6. Réduction de surface CLI

Créer une nouvelle CLI est une dette potentielle.

Avant d'ajouter un nouveau script dans `tools/`, il faut justifier pourquoi une sous-commande d'un outil existant ne suffit pas.

La direction préférée est :

```text
un adaptateur CLI fin
-> sous-commandes
-> Command dataclass
-> Policy dataclass
-> use-case
-> Result dataclass
```

Les scripts existants peuvent rester comme wrappers de compatibilité, mais ils ne doivent pas devenir le lieu principal de la logique.

### 7. Application aux phases E5 4.2 à 4.11

Les phases E5 restent valides fonctionnellement, mais leur style doit converger vers le contrat ci-dessus.

Le réalignement attendu est :

```text
4.2 search local
-> intention typée de recherche, politique de limite, résultat stable

4.3 score guard
-> min_score devient une politique explicite

4.4 source hygiene
-> déjà proche du style attendu, conserver comme référence

4.5 source hygiene CLI
-> parsing CLI séparé de la politique de découverte

4.6 diagnostics
-> diagnostic comme use-case pur, CLI comme adaptateur

4.7 diagnostic gate
-> gate comme politique explicite

4.8 rebuild gate
-> rebuild comme orchestration déterministe de politiques nommées

4.9 validation set
-> validation comme use-case séparé, sans logique cachée dans la CLI

4.10 rebuild report file
-> écriture de rapport centralisée et atomique

4.11 search report file
-> même règle de rapport, sans duplication
```

### 8. Revue obligatoire de `code_rule.md` à chaque phase

Chaque phase doit indiquer explicitement si elle modifie ou non les règles de programmation du projet.

Le rapport de phase doit contenir :

```text
code_rule_review: done
code_rule_update_required: true|false
code_rule_reason: ...
```

Si une phase introduit une nouvelle technique de programmation, une nouvelle frontière d'IO, une nouvelle politique, un nouveau backend, une nouvelle forme d'adaptateur ou une nouvelle exception apparente, elle doit proposer un ajout minimal à `code_rule.md`.

La règle est :

```text
on n'adapte pas code_rule.md pour justifier une dérive ;
on adapte le code pour respecter code_rule.md ;
on ne complète code_rule.md que lorsqu'une nouvelle technique mérite d'être explicitée.
```

### 9. Tests de règles

Les règles importantes doivent devenir exécutables dans `tests/rules` dès qu'elles sont stabilisées.

Les tests doivent notamment empêcher :

- l'import direct d'un backend réel dans le noyau ;
- la modification implicite du Scheduler par une phase outillage ;
- l'utilisation de `argparse.Namespace` hors couche CLI ;
- la duplication d'écriture JSON atomique ;
- l'ajout non justifié de nouvelles CLI ;
- l'introduction de Qdrant avant la phase prévue ;
- la versionisation de fichiers générés comme les `.svg` ;
- le changement silencieux du format `missipy.e5.corpus.v1`.


### 10. Bibliothèques hors bibliothèque standard

La bibliothèque standard Python reste le choix par défaut.

Toute phase qui ajoute une bibliothèque externe doit l'annoncer explicitement dans la conversation et dans son rapport de phase.

Cette annonce doit préciser :

- le nom de la bibliothèque ;
- la raison technique ;
- pourquoi la bibliothèque standard ne suffit pas ;
- la frontière exacte où la dépendance est autorisée ;
- les tests qui empêchent cette dépendance de remonter vers le noyau.

Si aucune bibliothèque externe n'est ajoutée, le rapport de phase doit l'indiquer explicitement.

Une dépendance externe ne doit jamais devenir implicite dans le Scheduler, les contrats abstraits ou les structures de politique.

Addendum Phase 6-r1 — Squelette porteur, chemin vivant et intégration progressive du spécialiste

Cet addendum ne remplace pas les règles précédentes. Il ajoute une discipline d'intégration qui gouverne les phases à venir.

Il applique deux patrons connus du génie logiciel :

    le squelette porteur (walking skeleton, Cockburn) ;

    les balles traçantes (tracer bullets, Hunt & Thomas).

Une implémentation minuscule mais réelle, traversant progressivement l'architecture de bout en bout, doit rester vivante pendant qu'on l'étoffe.

Objectif : empêcher deux dérives symétriques :

    le spécialiste accumule des surfaces typées mais reste fictif ;

    le noyau devient vestigial parce qu'un produit se construit à côté du Scheduler.

La règle générale est :

le churn vit dans la feuille ;
la stabilité vit à la frontière de contrats.

Le spécialiste peut évoluer vite, mais il ne doit jamais contaminer le noyau.
1. Le spécialiste doit converger vers le chemin noyau

Toute capacité destinée à devenir un comportement du système doit converger vers le chemin noyau :

Command dataclass
-> Scheduler.emit()
-> PolicyEngine.decide()
-> PriorityQueue
-> Scheduler.run()
-> Dispatcher
-> Handler
-> Event observable

Une CLI de développement reste autorisée comme adaptateur opérateur, mais elle ne doit pas devenir le chemin réel principal d'une capacité durable.

La CLI peut encore exister pour :

    parser les arguments ;

    produire une commande typée ;

    afficher un résultat ;

    écrire un rapport ;

    faciliter le diagnostic manuel.

Mais une capacité destinée au système doit disposer d'un chemin Scheduler vivant au plus tard à la phase d'intégration correspondante.

Formulation pratique :

contrat pur -> use-case local court -> chemin Scheduler vivant -> CLI fine autour

Un use-case local non câblé est accepté comme transition courte. Il ne doit pas devenir une architecture parallèle.
2. Le chemin noyau est le chemin réel cible

Le chemin réel cible d'une capacité durable est :

Command dataclass
-> Scheduler
-> PolicyEngine
-> Queue
-> Dispatcher
-> Handler
-> backend réel déclaré
-> résultat observable

Aucun code destiné à devenir composant durable ne doit appeler directement :

    E5 ;

    une base de données ;

    Qdrant ;

    un backend LLM ;

    GitHub ;

    OpenVINO ;

    un store persistant ;

sans passer par une commande typée et une frontière d'adaptation déclarée.

Les appels directs restent autorisés uniquement dans :

    les adaptateurs explicitement nommés ;

    les tests ciblés de bas niveau ;

    les CLI transitoires pendant une phase d'intégration ;

    les scripts de diagnostic clairement séparés du noyau.

3. Définition d'un backend réel

Un backend réel est un backend non-dummy déclaré comme backend de validation pour l'environnement courant.

Exemples :

machine développeur avec modèle local :
OpenVINO E5 local peut être backend réel

CI légère :
un backend local déterministe non-dummy peut servir de chemin vivant minimal

tests unitaires isolés :
un backend dummy reste autorisé, mais ne prouve pas le chemin vivant

Le dummy est un outil de test et un mode dégradé. Il ne doit pas être présenté comme preuve que le chemin système fonctionne réellement.

La validation complète distingue donc :

test unitaire avec dummy        -> autorisé
test d'intégration chemin vivant -> backend réel déclaré requis
validation matérielle locale     -> backend OpenVINO ou équivalent réel

4. Invariant de chemin vivant

À partir de la phase où une capacité est déclarée intégrée, il doit exister au moins un test de chemin vivant qui traverse :

commande typée
-> Scheduler
-> Handler
-> backend réel déclaré
-> résultat observable

Ce test doit rester vert.

Pendant la phase de transition, le rapport de phase peut indiquer :

live_path_status: transition

Mais une phase ne doit pas se déclarer close en tant que capacité intégrée si son chemin vivant reste absent.

Les états autorisés sont :

live_path_status: green|red|transition|n/a

    green : chemin vivant testé et valide ;

    red : chemin vivant attendu mais cassé ;

    transition : capacité encore en cours de câblage ;

    n/a : phase documentaire, audit, contrat pur ou correction sans capacité exécutable.

5. Le spécialiste peut être impur derrière sa membrane

Le spécialiste peut utiliser des bibliothèques externes ou du code impur si cela est justifié :

    numpy ;

    OpenVINO ;

    Qdrant ;

    LibCST ;

    client GitHub ;

    backend LLM ;

    autre dépendance explicitement validée.

Mais cette impureté reste confinée derrière une frontière de module en liste blanche.

Le noyau, les contrats abstraits et les politiques générales restent stdlib-first.

Le Scheduler ne doit jamais dépendre implicitement d'un backend réel.

Le noyau ne voit que :

Command
Policy
Event
Result
Context

Il ne voit jamais directement :

OpenVINO
Qdrant
PostgreSQL
GitHub API
LLM runtime

6. Reformulation de contexte : fréquente autorisée, silencieuse interdite

Les reformulations fréquentes du contexte du spécialiste sont autorisées.

Toute reformulation qui change le contrat public doit être versionnée.

Exemple :

missipy.context.v1
missipy.context.v2

Le changement de version est requis si :

    un champ public disparaît ;

    un champ change de type ;

    une signification change ;

    un nouveau consommateur durable dépend d'une structure différente.

Le changement de version doit être testé.

Règle :

fréquent est permis ;
silencieux est interdit.

Le contexte du spécialiste peut commencer minimal et s'enrichir sous l'usage. On ne cherche pas à deviner trop tôt un contrat complet.
7. Les CLI restent des adaptateurs, pas des chemins parallèles

Les CLI existantes restent valides comme outils opérateur et diagnostic.

Cependant, quand une capacité devient durable, la CLI doit progressivement devenir :

argparse
-> Command dataclass
-> chemin Scheduler ou use-case explicitement transitoire
-> Result dataclass
-> rendu text/json/report

Une CLI ne doit pas :

    contenir la logique métier principale ;

    choisir implicitement un backend réel ;

    contourner les politiques ;

    devenir le seul chemin de validation durable ;

    faire évoluer un store ou un contexte sans contrat typé.

8. Effet sur la roadmap

Aucune phase fonctionnelle n'est annulée.

Mais les phases à venir doivent éviter d'ajouter seulement des surfaces typées sans comportement réel.

Formulation attendue :

mauvais :
ajouter un contrat de recherche, sans chemin réel

bon :
ajouter une commande de recherche bornée,
un handler,
un backend réel déclaré,
un événement observable,
un rapport testable

Une phase documentaire peut rester documentaire. Mais une phase qui prétend ajouter une capacité doit fournir un chemin d'exécution correspondant ou déclarer explicitement son état de transition.
9. Tests de règles ajoutés

La section tests/rules et les tests d'intégration doivent progressivement empêcher :

    l'absence de chemin vivant pour une capacité déclarée intégrée ;

    l'usage d'un backend dummy comme validation par défaut d'une capacité intégrée ;

    l'appel direct d'un backend réel depuis un module destiné à devenir composant ;

    le changement silencieux du contrat de contexte ;

    l'import direct d'une dépendance spécialiste dans le noyau ;

    la régression d'un chemin Scheduler vers un chemin CLI direct.

Ces tests peuvent être introduits progressivement.

Ils ne doivent pas invalider rétroactivement tout le code existant sans phase de migration.
10. Revue de phase — champs ajoutés

Le bloc obligatoire de revue de phase devient :

code_rule_review: done
code_rule_update_required: true|false
code_rule_reason: ...
live_path_status: green|red|transition|n/a
live_path_uses_real_backend: true|false|n/a
context_contract_version: missipy.context.vN|n/a
context_contract_changed: true|false
search_commands_bounded: true|false|n/a

Règles :

    live_path_status: n/a est autorisé pour une phase documentaire, un audit ou une correction sans nouvelle capacité ;

    live_path_status: transition est autorisé pour une capacité en cours de câblage ;

    live_path_status: green est requis pour clore une capacité déclarée intégrée ;

    live_path_uses_real_backend: false est autorisé pour les tests unitaires, mais pas comme preuve de validation complète ;

    context_contract_changed: true impose d'indiquer la nouvelle version du contrat ;

    search_commands_bounded: true est requis pour toute commande de recherche ou d'exploration.

11. Règle de clôture

on n'ajoute pas seulement une surface typée ;
on ajoute une capacité portée par le noyau ou on déclare explicitement la transition.

le squelette marche,
il reste petit,
il grandit sans cesser d'être testable.

Addendum Phase 6-r2 — Borne de ressources obligatoire pour la recherche

Cet addendum ajoute un invariant de frontière. Il ne décrit aucune heuristique de recherche.
1. Toute recherche porte un budget borné

Toute commande qui explore un espace de solutions doit porter un budget de ressources borné.

Cela concerne notamment :

    MCTS ;

    best-of-n ;

    recherche hybride ;

    exploration de plans ;

    reranking itératif ;

    génération multi-candidats ;

    toute boucle de recherche susceptible de croître.

Une recherche sans borne est interdite.

Le budget est un contrat typé, validé à la construction :

from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class SearchBudget:
    max_evaluations: int
    max_wall_time_s: float

    def __post_init__(self) -> None:
        if self.max_evaluations <= 0:
            raise ValueError("max_evaluations must be > 0")
        if self.max_wall_time_s <= 0:
            raise ValueError("max_wall_time_s must be > 0")

La recherche s'arrête dès qu'une borne est atteinte.
2. Pourquoi c'est une règle de frontière

Cette règle ne choisit pas la qualité de la recherche.

Elle garantit seulement que le spécialiste ne peut pas monopoliser les ressources et bloquer le système.

Elle ne définit pas :

    le barème de récompense ;

    le facteur de branchement ;

    le nombre de candidats ;

    la stratégie d'expansion ;

    le progressive widening ;

    la coupure précoce ;

    le choix entre recherche complète et best-of-n.

Ces décisions appartiennent au spécialiste.

Un mauvais réglage peut produire un spécialiste médiocre, mais proprement isolé. Il ne doit pas corrompre le noyau.
3. Application aux commandes

Toute commande de recherche doit porter explicitement :

SearchBudget

ou un contrat équivalent nommé et testé.

Exemples :

E5SearchCommand              -> limit/min_score suffisants pour recherche simple non exploratoire
MCTSSearchCommand            -> SearchBudget obligatoire
BestOfNCommand               -> SearchBudget obligatoire
PlanExplorationCommand       -> SearchBudget obligatoire
LLMMultiCandidateCommand     -> SearchBudget obligatoire
HybridRetrievalCommand       -> SearchBudget obligatoire si itératif

Une recherche simple bornée par limit peut être considérée comme bornée si :

    limit est validé ;

    aucune boucle exploratoire non bornée n'existe ;

    le rapport de phase indique search_commands_bounded: true.

4. Test de règle

tests/rules doit progressivement empêcher :

    l'acceptation d'une commande de recherche itérative sans budget ;

    l'acceptation d'un budget nul ou négatif ;

    l'ajout d'une boucle exploratoire sans borne explicite.

5. Revue de phase

Le champ suivant est obligatoire :

search_commands_bounded: true|false|n/a
true : une commande de recherche existe et elle est bornée ;
false : une commande de recherche existe mais n'est pas bornée ;
n/a : la phase n'ajoute aucune commande de recherche.

## Addendum Phase 6-r3 — Patch Queue, hygiène Git et documentation générée

Cet addendum formalise le nouveau mode de développement du dépôt. Les changements proposés par IA, outil externe ou session longue ne doivent plus être livrés comme scripts Python modifiant directement le dépôt. Le format normal est un patch Git standard, rangé dans un répertoire versionné.

### 1. Un patch = un répertoire versionné

Chaque patch doit être déposé sous la forme :

```text
patch/
  <patch-id>/
    patch.diff
    README.md
    metadata.json
```

Les patchs plats directement posés dans `patch/*.patch` ou `patch/*.diff` sont interdits. Le répertoire de patch est l’unité de revue, d’application, de test et de commit.

`README.md` décrit l’intention du patch, son scope et ses limites. `metadata.json` peut préciser le sujet de commit, les commandes de test attendues et les notes d’intégration. `patch.diff` reste le patch Git standard applicable par `git apply`.

### 2. `apply_patch_queue.py` est un outil de développement

`apply_patch_queue.py` est l’outil local autorisé pour appliquer les patchs versionnés. Il reste un outil de développement, pas une capacité métier du micro-kernel.

Son rôle est limité à :

```text
découvrir patch/<patch-id>/
-> vérifier patch.diff
-> nettoyer les artefacts générés
-> appliquer le patch Git
-> relancer les tests
-> proposer ou créer le commit
-> pousser optionnellement via Git SSH
```

Il ne doit pas contenir de logique métier Autodoc/MissiPy. Il ne remplace pas le Scheduler, le Dispatcher, le PolicyEngine ou les handlers métier.

### 3. SSH sans `ssh-agent`

L’outil peut effectuer des opérations Git réseau optionnelles sans dépendre de `ssh-agent`.

Les chemins vers clé privée, certificat SSH utilisateur et `known_hosts` doivent venir uniquement de :

```text
arguments CLI
variables d’environnement
.patchqueue.local.json
```

`.patchqueue.local.json` doit rester ignoré par Git.

Aucune clé privée, aucun certificat SSH utilisateur, aucun secret et aucun token ne doivent être versionnés.

L’outil peut construire temporairement `GIT_SSH_COMMAND` avec une configuration explicite :

```text
IdentityAgent=none
IdentitiesOnly=yes
IdentityFile=<clé privée hors dépôt>
CertificateFile=<certificat hors dépôt>
UserKnownHostsFile=<known_hosts hors dépôt>
StrictHostKeyChecking=yes|accept-new|no
```

Ce mécanisme est une frontière d’IO Git. Il ne doit pas devenir une dépendance implicite du noyau ni d’un composant métier.

### 4. README racine figé

Le README racine doit rester général, stable et orienté projet. Il ne doit plus être remplacé par un README de phase.

Les README de version, de phase ou de migration doivent vivre dans :

```text
doc/releases/
```

La documentation courante détaillée peut vivre dans :

```text
doc/README_CURRENT.md
```

Tout patch qui modifie le README racine doit justifier pourquoi une documentation de phase ne suffit pas.

### 5. DOT versionnés, SVG générés

Les sources d’architecture sont les fichiers `.dot`.

Les `.svg` sont des artefacts générés localement. Ils ne doivent pas être versionnés.

La règle locale est :

```bash
make -C doc
make -C doc clean
```

avant revue ou push lorsque les graphes sont générés.

Les `.svg`, `.pyo`, caches Python et sorties de build doivent rester absents de l’index Git.

### 6. Documentation obligatoire par phase

Chaque patch de phase doit maintenir à jour, selon le scope :

```text
doc/manifests/MANIFEST_CHANGED_FILES.md
doc/CHANGELOG_*.md
PHASE*_TEST_REPORT.md
doc/*CODE_RULE_ALIGNMENT*.md ou bloc code_rule équivalent
DOT d’architecture si un flux change
README de phase dans doc/releases/ si nécessaire
```

Le rapport de phase doit toujours contenir un bloc :

```text
code_rule_review: done
code_rule_update_required: true|false
code_rule_reason: ...
live_path_status: green|red|transition|n/a
live_path_uses_real_backend: true|false|n/a
external_dependencies_added: true|false
scheduler_modified: true|false
network_added: true|false
github_api_added: true|false
qdrant_added: true|false
llm_or_openvino_added: true|false
search_commands_bounded: true|false|n/a
```

### 7. Tests de règles

Les règles stabilisées doivent être rendues exécutables dans `tests/rules`.

Les tests doivent notamment empêcher :

```text
- l’ajout de patchs plats sous patch/*.patch ou patch/*.diff ;
- la versionisation de .svg ou .pyo ;
- la versionisation de .patchqueue.local.json ;
- le remplacement du README racine par un README de phase ;
- l’ajout de logique métier dans apply_patch_queue.py ;
- l’utilisation de Git réseau sans configuration SSH explicite et hors dépôt ;
- l’oubli de manifest, changelog ou rapport de test pour une phase structurante.
```

## Addendum — EventBus canonique et autorité d'orchestration du Scheduler

Cet addendum précise et remplace les formulations historiques qui réduisaient
l'EventBus à un canal d'observation. Il ne crée ni second Scheduler ni bus
supplémentaire.

### 1. Deux responsabilités complémentaires

L'EventBus existant est le bus cellulaire local canonique. Il assure à la fois :

- le transport des événements/messages cellulaires vers une cellule destinataire
  ou vers les cellules concernées par une diffusion ;
- la surface d'observation à laquelle les observateurs, la télémétrie,
  l'enregistrement, le replay et les projections peuvent s'abonner.

Les abonnements d'observation et les boîtes de réception cellulaires sont deux
surfaces distinctes du même EventBus. Une publication peut donc être observée
et, lorsqu'il s'agit d'un `CELL_MESSAGE`, remise à son destinataire sans
confondre observation et livraison.

### 2. Autorité du Scheduler inchangée

L'EventBus transporte et distribue ; il ne décide ni de l'admission, ni des
priorités, ni de la politique, ni de l'exécution d'une capacité.

Les commandes qui demandent une décision d'orchestration suivent toujours le
chemin contrôlé par le Scheduler :

```text
Scheduler.emit()
-> PolicyEngine.decide()
-> PriorityQueue
-> Scheduler.run()
-> Dispatcher
-> Handler
```

Le Scheduler demeure l'autorité unique d'orchestration et de cycle de vie.
L'EventBus ne devient pas un Scheduler parallèle et ne contourne pas les
politiques d'admission.

### 3. Communication cellulaire

Un composant ne doit pas appeler directement un autre composant pour lui
déléguer une capacité. Il publie une intention ou un message typé sur l'EventBus ;
la livraison ciblée, la diffusion, la corrélation request/reply et les
références de blocs de données suivent le contrat du bus.

La communication cellulaire ne confère pas au composant émetteur l'autorité
d'exécuter le travail du destinataire. Celui-ci reste responsable de son
traitement, dans les limites de ses contrats et des politiques applicables.

### 4. État et observation

Les publications d'état des composants sont des événements/cellules du flux
canonique ; elles ne constituent pas un second canal de télémétrie. Les
observateurs peuvent projeter ce flux vers Cell Lens, les journaux ou les
outils d'analyse, sans devenir propriétaires de l'état runtime ni de
l'orchestration.

Les instantanés, journaux et projections restent des vues dérivées. Ils ne
remplacent ni les messages cellulaires canoniques ni l'autorité du Scheduler.

### 5. Règle de lecture des formulations historiques

Les phrases antérieures présentant l'EventBus comme « uniquement » un canal
d'observation ou affirmant qu'il ne participe pas au transport cellulaire sont
supersédées par cet addendum. La distinction normative est désormais :

- EventBus : transport cellulaire canonique et surface d'observation ;
- Scheduler : admission, politique, ordonnancement, dispatch et cycle de vie ;
- observateurs : projections passives, sans autorité de commande.

Aucun nouveau bus, manager, orchestrateur ou registre n'est requis pour
appliquer cette distinction.

## Addendum — Stockage local des résultats et transmission explicite

Cet addendum complète les règles de communication cellulaire. Il s'applique
aux composants producteurs, collecteurs, observateurs et corrélateurs, sans
modifier l'autorité du Scheduler ni créer de gestionnaire central.

### 1. Propriété et stockage

- Chaque composant conserve ses résultats dans ses propres structures Python,
  en mémoire, sous sa responsabilité.
- Aucun stockage central des résultats n'est introduit.
- La persistance PostgreSQL, les projections Qdrant et les blocs memfd restent
  des mécanismes distincts ; ils ne remplacent pas le stockage de travail local.
- Les limites de capacité sont explicites. Une saturation doit être signalée
  et refuser le nouvel ajout ; elle ne doit ni évincer silencieusement les
  éléments anciens, ni écraser les données non acquittées.

### 2. Pas de publication automatique des résultats

- Un résultat nouvellement produit est d'abord stocké sur son composant.
- Aucun événement de résultat n'est publié à chaque observation, à chaque
  résultat, à intervalle périodique ou au seul franchissement d'un seuil de lot.
- La collecte et l'accumulation peuvent être continues ; la publication ne
  l'est pas.
- Les événements de cycle de vie du Scheduler et les messages d'intention
  nécessaires à l'exécution restent distincts des résultats accumulés.

### 3. Récupération non destructive

Les composants exposent une récupération ciblée, bornée et non destructive.
Les critères peuvent inclure :

- les résultats les plus récents ou les plus anciens ;
- les résultats encore en attente de transmission ;
- une référence/cursor de reprise ;
- une date monotone de départ ou une période ;
- une limite d'éléments et un budget maximal en octets.

Une sélection, une lecture ou une sérialisation ne constitue jamais un
acquittement et ne modifie pas l'état de transmission.

### 4. Acquittement et transmission

- L'acquittement est explicite et porte sur les références effectivement
  acceptées par le destinataire.
- Un timeout, un refus de politique, une erreur de transport ou une réponse
  négative ne doit pas acquitter les résultats.
- Les budgets d'éléments et d'octets sont contrôlés avant l'envoi ; aucun lot
  ne peut dépasser les limites demandées.
- Le reliquat reste dans le composant pour une récupération ou une transmission
  ultérieure.
- Un envoi en fin de traitement est possible uniquement lorsqu'il est
  explicitement configuré, ciblé et borné. Il est désactivé par défaut.

### 5. Transport et sécurité

- EventBus porte l'enveloppe cellulaire : type, source, destination,
  corrélation, métadonnées et références DataHandle.
- Tout contenu de données métier transmis entre composants est porté par un
  ou plusieurs blocs memfd, quelle que soit sa taille. Le contenu métier n'est
  jamais dupliqué dans Event.payload.
- Les corps structurés sont encodés en JSON UTF-8 dans un bloc memfd. Les gros
  objets peuvent utiliser un format binaire typé et versionné ; son descripteur
  annonce au minimum schéma, version, taille et, si applicable, dtype, shape
  et ordre mémoire. Pickle est interdit pour les échanges inter-composants.
- Les événements de cycle de vie et commandes de contrôle sans données métier
  restent des événements EventBus et ne sont pas artificiellement convertis
  en blocs de données.
- Un DataHandle décrit un bloc sans donner accès à son descripteur. Le
  producteur crée et scelle le bloc avant publication ; chaque destinataire
  reçoit une référence de FD indépendante. Lecture, sélection et attachement
  ne valent jamais acquittement.
- Les relations entre blocs sont des références logiques typées vers des
  DataHandle, jamais des pointeurs mémoire bruts. Elles restent dans les
  métadonnées/manifestes ; aucun registre mémoire central n'est ajouté.
- Toute transmission suit l'admission du Scheduler et son PolicyEngine.
  ControlProxy vérifie la route autorisée ; RouteProxy porte le plan de données.
  Aucun proxy composant ne décide seul de la politique.
- Les seals memfd garantissent l'immuabilité, pas l'autorisation. La possession
  du FD confère l'accès effectif ; permissions Unix et identité du processus
  complètent le contrôle sans remplacer PolicyEngine. dup() ne crée pas un FD
  lecture seule.
- Le chemin memfd actuel est intra-processus. SCM_RIGHTS et SO_PEERCRED ne
  seront déclarés opérationnels qu'après raccordement et tests d'une frontière
  interprocessus réelle.
- Réutiliser les mécanismes de sécurité existants. artifact_security.py reste
  spécifique aux artefacts ; ne pas créer un second moteur de sécurité ni un
  package utilitaire parallèle.

Aucune lecture, sélection ou transmission ne déclenche un vidage général du
stockage. Seules les références explicitement acquittées changent d'état de
transmission ; les données retenues ne sont pas supprimées implicitement.


## Addendum — Laboratoires spécialisés, processus externes et actualisation des recherches

Cet addendum précise l'application des règles existantes aux laboratoires scientifiques et aux logiciels qu'ils mobilisent. Il ne crée aucune autorité supplémentaire.

### 1. Autorité et unités de travail

- Le Scheduler canonique reste l'unique autorité d'admission, de priorité, de lancement, d'annulation et de continuation.
- Une recherche/commande durable, un graphe de tâches, une tâche, une tentative, une visite de laboratoire, un spécialiste et un logiciel externe sont des objets distincts.
- Un laboratoire est une composition de capacités et de providers spécialisés. Il ne crée ni Scheduler, ni queue, ni Dispatcher, ni EventBus, ni registre, ni ProcessManager.
- Les handlers ne choisissent ni la tâche suivante ni la politique de reprise. Ils rendent une issue typée au Scheduler.
- PostgreSQL reste l'autorité durable des commandes, révisions, tâches, transitions, tentatives et résultats. Qdrant reste une projection/rappel reconstructible.

### 2. Frontière des logiciels

- `LaboratoryDescriptor.execution_boundary` distingue `in_process`, `local_process` et `remote_service`. Cette déclaration ne prouve pas qu'un provider est installé ou raccordé.
- Les bibliothèques Python sont importées paresseusement dans l'adaptateur du laboratoire concerné ; elles ne remontent jamais dans le noyau ou les contrats génériques.
- Les applications natives et solveurs sont exécutés derrière un provider local explicitement injecté. Le processus créé est lié à une tentative Scheduler précise.
- Un service distant exige une configuration, une identité, une permission réseau, des quotas et des deadlines explicites. Aucun accès réseau implicite.
- L'initialisation vérifie les dépendances propres au laboratoire sans rendre le démarrage du Scheduler dépendant de tous les logiciels optionnels.

### 3. Propriété et fermeture des processus

- Le provider qui lance un processus possède son identifiant et son handle pendant toute la tentative ; aucun arrêt par nom de programme ou par recherche globale de PID n'est autorisé.
- Lancement sans shell implicite, arguments séparés, environnement filtré, répertoire de travail borné, sorties plafonnées et deadline explicite.
- Le closer du handler doit fermer et récolter le processus exact, y compris les descendants qu'il a créés selon le mécanisme d'isolation retenu. Une annulation de coroutine ne prouve pas la terminaison du processus externe.
- L'arrêt gracieux, le délai de grâce, l'arrêt forcé et le nettoyage doivent être déterministes, bornés, observables et testés. Un échec de nettoyage reste une erreur explicite et ne peut pas être présenté comme une annulation réussie.
- Aucun service OpenRC par logiciel scientifique : OpenRC supervise le processus principal ; le Scheduler contrôle les tentatives et les providers.

### 4. Actualisation et annulation

- Une actualisation significative crée une nouvelle révision immuable de la commande et un graphe corrélé. Elle ne modifie pas en place une commande ou une tentative en cours.
- Le Scheduler compare les révisions, digests, sources et hypothèses avant de promouvoir un résultat ou de poursuivre une branche.
- Les tâches invalidées reçoivent une demande d'annulation explicite et idempotente. Les tâches indépendantes qui restent valides peuvent continuer.
- L'annulation coopérative utilise le signal fourni au service d'exécution. Le handler ou son provider doit atteindre un point sûr, fermer les ressources et rendre une issue `cancelled` distincte d'un échec ou d'un timeout.
- Les résultats déjà terminés ne sont conservés comme réutilisables que si leurs références, digests, versions de source et paramètres restent compatibles avec la nouvelle révision.
- Toute recherche exploratoire reste bornée par les budgets de ressources, d'évaluations et de durée déjà exigés par l'Addendum Phase 6-r2.

### 5. Checkpoints et procédures interactives

- Les calculs longs sont découpés en unités/checkpoints bornés lorsque le domaine le permet ; paramètres, graines aléatoires, versions d'outils, entrées et sorties sont corrélés à la tentative.
- Une actualisation ne détruit pas les checkpoints valides ; elle invalide explicitement ceux dont les entrées ou hypothèses ont changé.
- Une attente humaine ne doit pas immobiliser indéfiniment un handler ou un processus. La demande de décision est typée et corrélée ; la suite reprend après une nouvelle entrée validée par le Scheduler.
- La présence de l'état `PAUSED` dans le modèle de tâche ne suffit pas à prouver qu'un parcours générique de pause/checkpoint/reprise est raccordé.

### 6. Transport et résultats

- EventBus transporte les commandes de contrôle, transitions, notifications, corrélations et références.
- Les données métier transférées utilisent les blocs memfd, indépendamment de leur taille ; le corps JSON métier est lui aussi porté par memfd. Les événements de cycle de vie sans données métier restent légers.
- Chaque producteur conserve ses résultats sous sa responsabilité jusqu'à acquittement explicite. Aucun flush automatique ou publication périodique n'est introduit.
- Les sorties de solveurs et artefacts sont référencés par contrat, digest, provenance et taille ; les contenus volumineux ne sont pas recopiés dans Event.payload.

### 7. Preuves obligatoires pour une capacité locale

Un test d'intégration d'un provider `local_process` doit vérifier au minimum : lancement de l'exécutable attendu, identité de tentative, limites de temps/sortie, annulation pendant l'exécution, arrêt et récolte du processus, nettoyage des fichiers temporaires, absence de processus orphelin et reprise idempotente après interruption du serveur.

Revue de règle obligatoire :

```text
code_rule_review: done
code_rule_update_required: true
code_rule_reason: ajout d'une règle explicite pour les providers local_process, la fermeture des processus externes et l'actualisation/annulation des tâches de recherche.
```

## Addendum — Portefeuilles de solveurs parallèles et conservation des résultats

- Une recherche peut comparer en parallèle plusieurs solveurs ou méthodes sur le même problème. Chaque exécution est une tâche/tentative Scheduler distincte, corrélée à un backend, une version, des paramètres, une graine, un jeu d'entrées et un budget.
- La redondance est justifiée pour comparer qualité, convergence, robustesse et coût ; elle reste soumise à l'admission et aux budgets. Ne pas lancer tous les logiciels sans filtrage de compatibilité et de ressources.
- Conserver les résultats optimaux et non optimaux, candidats dominés, infaisables, échecs et interruptions, avec statut et provenance. Ne jamais écraser l'historique par la seule meilleure solution.
- Les statistiques d'échantillonnage et d'exécution sont des données métier durables et versionnées. Elles distinguent valeurs nulles, inconnues et non applicables ; elles indiquent population, fenêtre, unité et méthode d'agrégation.
- PostgreSQL porte l'autorité durable des expériences, tentatives, mesures, résultats, checkpoints et transitions. Qdrant est une projection de rappel sémantique reconstructible, pas le stockage primaire des tableaux numériques. OpenVINO/E5 indexe les descriptions textuelles et ne décide pas de la validité scientifique.
- VisPy consomme des instantanés et séries agrégées bornés, plus des références vers les blocs complets. Il ne reçoit pas un événement par échantillon.
- EventBus signale uniquement les événements significatifs (candidat intéressant, amélioration, convergence, contradiction, checkpoint, invalidation) et transporte corrélations/métadonnées/références. Les blocs de données passent par memfd ; le producteur conserve jusqu'à acquittement explicite.
- Le Scheduler seul choisit continuation, branche, pause, augmentation/réduction de budget ou annulation. Une actualisation crée une nouvelle révision et invalide sélectivement les tâches ; elle ne modifie pas silencieusement le contexte d'une tentative.
- Toute capacité de parallélisme précise concurrence maximale, isolation, consommation, annulation et récolte des processus. Les tâches redondantes ne doivent pas saturer la machine ni affamer les autres laboratoires.

## Addendum — Contrats des observations d'expériences scientifiques

- Toute observation d'expérience est liée à une identité de projet/révision/expérience et, pour une exécution concrète, aux références `scheduler-task:` et `scheduler-attempt:` existantes. Une tentative de solveur parallèle possède sa propre identité, son backend/version, ses paramètres, ses digests d'entrée et de contexte ainsi que sa graine.
- Les lots d'échantillons sont bornés, indexés et adressés par référence de données et digest. Les mappings de contrat ne contiennent pas les tableaux bruts. Les compteurs distinguent demandé, généré, évalué, valide, rejeté et intéressant ; leurs invariants sont vérifiés à la construction.
- Les métriques indiquent valeur finie, unité, direction, agrégateur, population et provenance. Une absence n'est jamais transformée en zéro.
- Les issues non optimales, dominées, infaisables, échouées, interrompues, annulées et expirées sont conservées ; le meilleur résultat courant est une projection, pas une opération destructive.
- Les contrats purs restent indépendants de PostgreSQL, Qdrant, OpenVINO, VisPy et des solveurs. Les adaptateurs spécialisés effectuent les E/S ; le Scheduler garde l'admission et l'orchestration.
- Les tests vérifient les références, digests, valeurs finies, compteurs, immutabilité et conservation des issues.



## Addendum — Allocation hiérarchique par composants et cgroups v2 (règle verrouillée le 2026-12-16)

- Le Scheduler B est l'unique autorité qui réserve, modifie et libère les budgets de ressources. Aucun composant, laboratoire, proxy ou handler ne modifie directement les cgroups.
- Des objets composants/proxies co-localisés dans le même processus Scheduler ne peuvent pas recevoir des quotas indépendants pour leur propre code Python. Un composant sans processus propre peut porter un groupe parent contenant les groupes de ses composants enfants et les processus qu'ils exécutent. Les processus externes possédés par un composant sont placés dans son enveloppe cgroup ; isoler la consommation de son propre code exige une frontière de processus réelle. La composition Scheduler B actuelle est un registre plat de proxies et ne matérialise pas encore cette hiérarchie ; le binding/lancement doit être adapté sans créer de Scheduler ni de gestionnaire parallèle.
- **Le cgroup est attaché à un composant.** La hiérarchie de régulation est MissiPy → composant parent → composant enfant. Une tâche, une tentative, une opération ou un processus descendant n'est jamais un niveau d'attachement cgroup.
- Tous les processus descendants d'un composant héritent de son cgroup et contribuent à sa consommation. Un composant enfant peut avoir son propre cgroup enfant, sous le plafond du parent ; il ne peut pas échapper à la contrainte de son ascendant.
- Les budgets sont relatifs au parent et calculés explicitement par Scheduler. Un parent à 50 % borne toute sa descendance à 50 % au plus. Un enfant alloué à 10 % du budget effectif de ce parent reçoit 5 % de la référence initiale. Les cgroups imbriqués appliquent la contrainte hiérarchique ; ils ne calculent pas les fractions métier à la place du Scheduler.
- Les composants enfants peuvent hériter/partager explicitement des attributs fonctionnels (projet, laboratoire, corrélation, priorité, politiques et contraintes) sans fusionner leurs identités, états, mesures ou cycles de vie.
- Les tâches, tentatives, opérations et PID/PPID restent des unités d'observation et de corrélation. KernelTelemetry observe les événements de processus ; il ne contrôle pas les quotas et ne devient pas une autorité d'arrêt. Une action ciblée sur une opération passe par le composant propriétaire et son chemin d'exécution contrôlé.
- Un composant local_process est un composant d'exécution local réutilisable, éventuellement enfant du composant demandeur. Il ne faut ni créer un composant par commande, ni déplacer toutes les commandes vers un exécuteur générique qui perd le rattachement hiérarchique.
- Les opérations intercomposants passent par les contrats cellulaires/EventBus et le Scheduler ; DataHandle/memfd transporte les données. Aucun bus, manager, ProcessManager ou Scheduler parallèle n'est ajouté.
- Les allocations de référence, budgets temporaires, plafonds effectifs hérités, consommations et marges disponibles sont distincts et traçables. Les réserves hôte/Scheduler ne sont pas redistribuables.
- cpu.max exprime un plafond, cpu.weight une priorité relative ; les limites mémoire sont des octets (memory.high, memory.max) et les limites I/O dépendent du périphérique (io.max, io.weight). pids.max borne les processus. Toute capacité indisponible reste explicitement indisponible.
- L'adaptation tient compte de l'incertitude, de la nouveauté, de la diversité, du coût et du rendement. Hystérésis, délai minimal, limites de variation et plancher d'exploration préviennent oscillations et famine.
- En l'absence de délégation/contrôleur disponible, ne jamais prétendre appliquer un quota : rester en observation seule ou déclarer la capacité indisponible. Le ralentissement, la suspension et l'annulation ne détruisent ni résultats, ni statistiques, ni provenance, ni checkpoints.
- Tout composant qui suppose un cgroup par tentative, l'absence d'héritage, un processus externe détaché ou un budget global indépendant doit être adapté avant validation de compatibilité.

## Addendum — Projets probabilistes, laboratoires et tâches Scheduler

- Un projet de recherche appartient au périmètre d'un laboratoire et de ses composants spécialisés. Ces composants formulent hypothèses, méthodes, expériences et propositions, et communiquent via les contrats existants, EventBus et proxies ; ils ne deviennent pas des ordonnanceurs.
- Une proposition de projet (y compris le second artefact Copilot) n'est pas une autorisation d'exécution. Le Scheduler transforme une proposition validée en graphe de tâches, applique admission, compatibilité, budgets et réservations, puis crée et suit les tentatives.
- Chaque backend/solveur ou méthode d'un portefeuille comparable est représenté par une tâche et des tentatives Scheduler identifiées ; la redondance est intentionnelle lorsque la comparaison apporte une preuve scientifique.
- Les liens projet/révision/laboratoire/composant/hypothèse/expérience/solveur/tâche/tentative doivent être typés, immuables et vérifiables. Ne pas modifier le schéma SchedulerTask pour y ajouter des champs métier sans nécessité démontrée ; préférer un contrat de liaison explicite raccordé au store/continuation existants.
- Les estimations probabilistes conservent prior, posterior, intervalle crédible, couverture/calibration, méthode, volume et provenance des évidences, incertitude, nouveauté, diversité, utilité attendue et coût estimé. Une estimation n'est ni une priorité Scheduler ni une décision d'admission.
- Une probabilité faible ne signifie pas automatiquement faible intérêt : l'exploration tient compte de l'incertitude, de l'utilité potentielle, de la nouveauté, de la diversité et du coût. Maintenir un plancher d'exploration ; renforcer l'exploitation d'une piste prometteuse sans supprimer les branches indépendantes.
- Les contrats de runs, lots d'échantillons, métriques et issues restent attachés aux identités task_ref/attempt_ref existantes. Tous les résultats sont conservés avec leur provenance.
- PostgreSQL reste l'autorité durable des projets/révisions/tâches/tentatives/résultats/décisions ; Qdrant est une projection de rappel ; EventBus transporte les événements significatifs et références ; memfd transporte les données.
- Les budgets scientifiques et ressources logiques sont décidés par le Scheduler. cgroups v2 est un mécanisme d'application ultérieur, pas le moteur de recherche ni le modèle probabiliste.


### Addendum — Politique probabiliste branchée sur l'admission Scheduler

- La politique de portefeuille est une fonction pure : elle reçoit les assessments corrélés aux tâches d'un même work package/révision et la marge de ressources logiques calculée par Scheduler.
- Normaliser séparément exploitation et exploration avant de les combiner ; une utilité attendue est rapportée au coût, tandis que l'exploration prend en compte incertitude, nouveauté, diversité et nouveauté des hypothèses à faible probabilité.
- La faible probabilité seule ne donne aucun bonus automatique. Une piste rare mérite exploration si l'incertitude, la nouveauté, la diversité ou l'utilité potentielle le justifient.
- La politique produit des ajustements de priorité bornés et référencés par assessment ; elle ne crée pas de tâche, n'admet rien et ne réserve aucune ressource.
- Les recommandations sont appliquées aux candidats existants avant SchedulerTaskAdmissionPlanner ; aging, deadlines, compatibilité, budgets, réservations, capacité et décision finale restent sous contrôle Scheduler.
- Ne pas présenter un poids exploratoire comme une réservation garantie. Toute future garantie de fraction de ressources doit être calculée à partir des profils de ressources et validée dans le plan d'admission.


### Addendum — Projection des plans spécialistes vers le graphe Scheduler

- Un ou plusieurs SpecialistTaskPlan proposés par les spécialistes des laboratoires peuvent être projetés dans le SchedulerTaskGraph existant d'un work package.
- La projection conserve l'identité source specialist-task et la relie de manière déterministe à scheduler-task ; elle conserve work package, laboratoire, plan, spécialiste, conversation, contexte, preuves et artefacts dans les références déjà persistées par la SQL authority Scheduler.
- Les dépendances locales des plans sont traduites en dépendances Scheduler ; les liens entre laboratoires sont explicites et ne sont ajoutés qu'après corrélation des échanges/messages existants.
- Les correspondances specialist-task-type → capability Scheduler et contract_version sont obligatoires et résolues contre le HandlerCatalog réel. Ne jamais fabriquer une capacité ou un handler pour faire passer l'admission.
- requested_parallelism est une indication du spécialiste ; la concurrence réelle dépend de l'admission, des profils/réservations, des budgets et du Scheduler.
- La projection est pure : aucun lancement, admission, persistance, publication EventBus ou mutation du graphe durable. Le Scheduler et ses transactions restent propriétaires de ces opérations.


### Addendum — Comparabilité des évaluations probabilistes

- Chaque évaluation conserve une référence de calibration, un contrat d'utilité et une unité de coût.
- Un portefeuille ne compare que des évaluations partageant calibration, couverture d'intervalle, contrat d'utilité et unité de coût ; sinon le plan est refusé ou les évaluations doivent être normalisées par une étape explicite et traçable.
- La direction, l'unité et l'échelle de l'utilité attendue sont définies par le contrat référencé. Le coût estimé ne mélange jamais CPU-secondes, Gio-heures, énergie ou coûts financiers dans une même division.


- Chaque ajustement de priorité est attaché à un research_assessment_ref et à un research_portfolio_plan_ref ; les deux références sont conservées dans le digest de SchedulerTaskAdmissionDecision. Une recommandation isolée sans son plan source ne peut pas modifier un candidat d'admission.

- Une évaluation avec evidence_count > 0 doit référencer au moins un résultat source typé ; une probabilité postérieure sans provenance est invalide.


## Addendum Phase 6-r4 — Livraison directe par commits et validation incrémentale du mainteneur

Cet addendum, validé par le mainteneur le 13 décembre 2026, définit le mode de livraison courant. Il remplace, pour les travaux conduits par l'assistant sur la branche de travail, les prescriptions opérationnelles incompatibles de l'Addendum Phase 6-r3 concernant le dépôt de patchs et l'utilisation obligatoire de `apply_patch_queue.py`. Les autres règles de qualité, d'architecture, de sécurité, de traçabilité et de validation restent applicables.

### 1. Branche et unité de livraison

- Les modifications sont réalisées directement sur la branche existante `docs/unification-027x`. Ne pas créer de branche de travail supplémentaire.
- Une unité cohérente est livrée par un commit Git direct sur cette branche.
- Le commit regroupe les fichiers nécessaires à cette seule unité ; il ne mélange pas des changements fonctionnels indépendants.
- Le HEAD distant est relu avant chaque écriture. La mise à jour de la référence doit être fast-forward et conditionnée au SHA parent attendu ; en cas de divergence, arrêter et réexaminer l'état distant.
- Aucun script de modification local, répertoire de patch intermédiaire ou passage par `apply_patch_queue.py` n'est requis pour ce mode de travail.
- Les répertoires de patch historiques restent conservés pour leur provenance ; ils ne sont pas supprimés ni réinterprétés par cette décision.

### 2. Validation incrémentale par le mainteneur

Le déroulement de chaque unité est strictement séquentiel :

1. définir le périmètre et les critères d'acceptation ;
2. réaliser et committer uniquement cette unité sur la branche ;
3. communiquer le SHA, les fichiers modifiés et les commandes exactes de récupération et de validation locale ;
4. le mainteneur récupère le commit et exécute les contrôles indiqués dans son environnement ;
5. attendre le retour explicite du mainteneur et son `go` avant toute unité suivante.

Le commit distant précède donc volontairement la validation locale du mainteneur. Cette procédure remplace, pour ce mode de livraison, l'interdiction historique de committer avant validation. Elle ne signifie pas que le changement est validé : tant que les résultats locaux ne sont pas rapportés et examinés, son statut reste « livré, validation locale en attente ».

En cas d'échec, ne pas commencer l'étape suivante. Corriger le même périmètre dans un nouveau commit, fournir les commandes de revalidation et attendre à nouveau les résultats. Ne jamais annoncer un test comme réussi sans résultat d'exécution disponible.

### 3. Commandes et preuves

Chaque livraison indique au minimum :

- `git pull --ff-only origin docs/unification-027x` ;
- les contrôles Ruff et Pyright applicables aux fichiers touchés ;
- les tests pytest ciblés couvrant le comportement modifié ;
- les contrôles d'intégration ou de runtime nécessaires lorsque le changement touche ces frontières.

Pour une modification documentaire seule, fournir au minimum un contrôle de diff/espaces (`git diff --check`) et les vérifications documentaires pertinentes ; ne pas lancer artificiellement des tests runtime sans rapport avec le changement.

Les commandes sont adaptées au périmètre réel. Les résultats restent ceux rapportés par le mainteneur ou observés dans une exécution effective ; ils ne sont jamais présumés.

### 4. Documentation et continuité

Toute unité substantielle met à jour `doc/ROADMAP.md` et les documents d'architecture ou contrats concernés. Une correction documentaire limitée au présent mode de livraison met à jour les trois références suivantes lorsqu'elles portent la règle concernée :

- `doc/history/code-rules/code_rule.md` : source normative ;
- `doc/DEVELOPMENT_CONTRACT.md` : procédure opérationnelle ;
- `doc/ROADMAP.md` : état et progression du travail.

La progression indique le commit livré, les contrôles à exécuter, leur état réel et l'unique prochaine unité proposée. Aucune progression automatique n'est effectuée au-delà du gate explicite du mainteneur.


## Addendum — Autorité SQL et circulation sémantique PostgreSQL / Qdrant

PostgreSQL est l'autorité des faits, états et relations qui doivent être durables et transactionnels. Qdrant est un index de rappel sémantique et une projection reconstructible. Cette séparation de responsabilités ne prescrit pas un ordre universel de lecture ou de circulation.

- **Lecture et recherche :** le Scheduler, un composant ou un spécialiste peut interroger Qdrant en premier pour découvrir des éléments pertinents, puis réhydrater depuis PostgreSQL les objets durables nécessaires. La recherche vectorielle n'est ni une validation ni une preuve.
- **Connaissance durable validée :** l'enregistrement de l'objet faisant autorité et de sa provenance dans PostgreSQL précède sa projection durable dans Qdrant. La projection est asynchrone, idempotente, versionnée et reconstructible ; son retard ou son échec ne doit pas annuler la transaction métier déjà validée.
- **Exploration provisoire :** un contenu de travail peut être indexé avant sa promotion durable uniquement dans un périmètre explicitement provisoire et isolé des connaissances validées. Il porte son statut, son origine, sa portée et une politique de durée de vie/nettoyage ; il ne devient jamais une preuve ni une connaissance validée par sa seule présence dans Qdrant. Sa promotion exige la validation métier et l'enregistrement durable correspondant.
- **Sélection :** ne vectoriser que des descriptions, hypothèses, méthodes, interprétations, synthèses et résultats textuels sélectionnés. Les mesures brutes, lots Monte-Carlo, compteurs, événements cellulaires et états runtime volatils ne sont pas vectorisés en masse.
- **Réhydratation et classement :** les références SQL, versions, digests, provenance, validité, fraîcheur, portée de sécurité et statut sont vérifiés après le rappel. La similarité et le score du moteur vectoriel ne sont ni une confiance, ni une probabilité, ni une autorité de classement scientifique.
- **Espaces d'embedding :** chaque projection identifie explicitement le modèle, sa version, sa dimension et l'espace vectoriel. Des espaces incompatibles ne sont jamais comparés directement.
- **Décision :** le Scheduler choisit, selon la tâche et les permissions, s'il faut lire SQL, rechercher dans Qdrant, indexer un contenu provisoire, promouvoir une connaissance ou reconstruire une projection. Aucun passage systématique par PostgreSQL n'est exigé pour une simple recherche ; aucune écriture Qdrant ne peut remplacer la validation durable.

Cette règle ne crée ni second magasin d'autorité, ni orchestrateur, ni manager : elle précise le rôle des composants PostgreSQL, Qdrant et OpenVINO/E5 déjà prévus.


## Addendum — composant PostgreSQL autonome et transport cellulaire memfd

PostgreSQL est un composant de service autonome, pas un port injecté dans tous les handlers du Scheduler. Les autres composants l'adressent par un `CELL_MESSAGE` au moyen du contrat versionné `missipy.postgresql.command.v1`. Le Scheduler conserve l'admission et l'orchestration ; EventBus assure la livraison cellulaire et la corrélation, sans devenir une autorité SQL.

- Le composant PostgreSQL possède exclusivement son binding, sa connexion, ses transactions, ses stores et leur fermeture.
- Les commandes sont typées et limitées à une liste d'opérations métier explicitement autorisées. Le composant n'accepte jamais du SQL arbitraire, n'expose pas la connexion DB-API et ne devient pas un nouveau manager.
- Les métadonnées de commande, événements et réponses légères transitent par EventBus. Les données binaires et résultats structurés volumineux transitent par les blocs memfd existants, référencés par `DataHandle`.
- Une réponse memfd est publiée comme un `CellMessageResponse` : l'événement porte les métadonnées et les handles, tandis que le contenu reste dans les blocs. Le proxy destinataire acquiert une référence indépendante et la libère explicitement.
- Tout bloc entrant est validé par identité, schéma, taille et digest, puis libéré après traitement, y compris en cas d'erreur. Les blocs appartenant au proxy sont tous libérés à l'arrêt du composant, après son hook `finalize()`.
- Pour un artefact lourd, PostgreSQL conserve le descripteur, le digest et la référence vers le stockage durable externe ; le transfert memfd ne transforme pas PostgreSQL en stockage blob.
- Les transactions restent locales au composant PostgreSQL. Aucun verrou transactionnel ou transaction distribuée n'est transporté par EventBus ou memfd.

Les lectures Qdrant peuvent précéder la réhydratation SQL. Les connaissances durables validées sont enregistrées dans PostgreSQL avant leur projection Qdrant asynchrone, idempotente et versionnée. OpenVINO/E5 produit les vecteurs dans un espace explicitement identifié par modèle, version et dimension. La présence d'un vecteur ne valide jamais une connaissance.

## Règle — observation Python et traçage fin des objets (prévu, non activé)
## Règle — contrat de hiérarchie des composants

- La relation parent/enfant porte exclusivement sur des composants identifiés par des références typées component:. Chaque composant déclaré possède au plus un parent ; les parents doivent être présents dans la hiérarchie et les cycles sont interdits.
- Les attributs héritables sont des clés déclarées explicitement dans le contrat. Leur propagation ne fusionne ni identités, ni états, ni cycles de vie. Aucune valeur arbitraire ou environnement complet n'est hérité implicitement.
- La hiérarchie ne crée pas de cgroup par tâche, tentative, opération ou PID. Le cgroup reste attaché au composant et l'enveloppe effective du parent contraint tous ses descendants.
- Le contrat de placement est intégré au Registry canonique existant : ComponentProxy et placement sont enregistrés/validés ensemble. `Registry.hierarchy` est une vue contractuelle dérivée des placements, pas un second registre runtime. Scheduler B reste l'autorité d'admission et de cycle de vie.
- Toute exécution de processus externe doit être possédée par son composant d'exécution déclaré et corrélée à la demande d'origine. Une fonction injectable fondée sur subprocess.run n'est pas, à elle seule, une frontière d'exécution gérée.
- L'identité de l'appelant d'une requête cellulaire imbriquée doit provenir du scope d'exécution actif (`current_execution_frame()`), puis être vérifiée par Scheduler/Registry ; ne jamais faire confiance à un `requester_ref` librement fourni dans le payload. L'identité de scope n'est pas une autorisation d'exécution.
- Les requêtes `local_process` décrivent une opération métier allowlistée, jamais une commande, un shell, un argv, un répertoire ou un environnement arbitraire. Les lectures GitHub REST sont bornées au dépôt configuré ; toute opération d'écriture doit avoir son propre contrat et ses propres validations.


- La télémétrie eBPF/KernelTelemetry observe les processus et leur filiation OS ; elle ne décrit pas le graphe des objets Python.
- Le mécanisme Python de scopes/observations existant reste opt-in. Ne pas installer de hook global permanent (sys.settrace, sys.setprofile) et ne pas activer un traçage exhaustif des objets, références ou mutations dans le runtime courant.
- Le traçage fin des objets Python est une capacité future à concevoir : périmètre explicitement sélectionné, activation contrôlée par composant, coûts/budgets bornés, corrélation component_ref/execution_ref/task_ref/attempt_ref/process_ref, rétention limitée et publication cellulaire sélective.
- Aucune valeur métier, contenu d'objet, secret ou donnée personnelle ne doit être capturé implicitement. Les identifiants d'objets ne sont valides que dans leur processus et leur durée de vie ; ils ne sont pas des identités durables.
- Tant que cette capacité n'est pas spécifiée, implémentée et validée, elle reste inactive. Ne pas confondre ses futurs événements avec les événements eBPF ni avec les observations d'exécution déjà opt-in.



### Opérations LocalProcess GitHub

Les opérations GitHub exécutées par `component:local-process` doivent rester explicitement allowlistées et typées. Une écriture REST ne peut pas accepter une méthode, une URL, un chemin, un exécutable ou des arguments arbitraires : chaque mutation expose uniquement les champs métier nécessaires, vérifie le dépôt configuré, borne la taille des données et conserve les validations/idempotences du cas d'usage. Les composants appelants utilisent `CELL_MESSAGE` ; ils ne lancent pas eux-mêmes `gh` ni un script de publication.


## Addendum — périmètre memfd, processus externes et capture des sorties

- EventBus/CELL_MESSAGE porte le contrôle, les références et la corrélation entre composants. DataHandle/memfd transporte les contenus et blocs de données lorsque le raccord l'exige.
- PostgreSQL, Qdrant et OpenVINO disposent de raccordements memfd explicites dans l'architecture cible, même lorsqu'ils fonctionnent comme services ou runtimes externes.
- L'utilisation de memfd par les autres composants est décidée selon le besoin réel ; elle n'est pas obligatoire par principe. Les processus externes hors de ces raccordements peuvent rester hors périmètre memfd.
- Être hors périmètre memfd ne signifie jamais être hors observation ou hors contrôle : le composant propriétaire capture, lorsque disponibles, stdout/stderr, code de retour, signaux, états, métriques et résultats dans des objets Python typés et corrélés.
- Les sorties sont bornées et validées. Leur transport ultérieur utilise le contrat cellulaire du composant ; DataHandle/memfd est retenu lorsque le volume ou le raccord le justifie.
- SCM_RIGHTS et le transfert réel d'un FD entre processus sont facultatifs. Un raccord memfd ne suppose pas systématiquement le partage direct de FD ; copie bornée ou lecture par référence restent des options contrôlées.
- Ne pas présenter la disponibilité d'un mécanisme comme la preuve qu'il est activé dans la composition runtime. Toute affirmation de transfert interprocessus doit être couverte par un test ou une preuve opérationnelle.
- Les processus restent possédés par leur composant lanceur, rattachés à son cycle de vie, à ses budgets de ressources et à la corrélation d'origine. Les cgroups restent attachés aux composants, jamais aux tâches, tentatives ou PID.


## Règle — modèles de composants et sérialisation minimale

- Factoriser les composants par familles de comportement uniquement lorsque le code démontre un noyau commun réel. Les familles peuvent avoir des contrats et extensions différents ; aucune classe, enveloppe ou hiérarchie universelle n'est imposée.
- Réduire les objets intermédiaires, les conversions et les sérialisations répétées. Conserver un contrat canonique typé/versionné à la frontière cellulaire et transporter les gros contenus par références DataHandle/memfd lorsque le raccord le prévoit.
- Ne pas confondre commande, capacité, état, résultat métier, artefact et observation : conserver des types distincts lorsque leurs sémantiques diffèrent.
- Réutiliser Scheduler B, Registry, ComponentProxy, EventBus/CELL_MESSAGE, ComponentCellAccess et les accès DataHandle/memfd existants. Ne créer aucune couche parallèle pour factoriser le code.
- Toute factorisation doit préserver provenance, corrélation, permissions, cycle de vie, idempotence, validation de schéma et compatibilité des contrats versionnés. Mesurer le bénéfice en objets/conversions, copies, taille des enveloppes et complexité de maintenance.

## Règle — raccord obligatoire PostgreSQL, Qdrant et OpenVINO/E5

PostgreSQL, Qdrant et OpenVINO/E5 doivent être intégrés à Scheduler B par les interfaces cellulaires existantes. Scheduler B conserve l'orchestration et l'autorité d'admission ; EventBus/CELL_MESSAGE transporte commandes, événements, références, corrélations et ACK ; DataHandle/memfd transporte les données et blocs nécessaires (contenus SQL/artefacts, vecteurs et payloads Qdrant, entrées/sorties d'inférence OpenVINO/E5). Aucun accès direct parallèle depuis les composants consommateurs, aucun client injecté qui contourne le chemin cellulaire et aucune copie volumineuse dans l'enveloppe JSON. Le raccord réel doit être vérifié dans la composition Scheduler et par des tests de transfert, de propriété/libération des handles, d'erreur et d'annulation.


## Addendum — factorisation des modèles de composants (point 5.1)

- Conserver `Component` comme contrat minimal et `ComponentProxyBase` / `ComponentProxy` comme frontière technique commune existante. Ne pas créer de seconde base, proxy, manager, registre, bus, queue, transport ou couche de sérialisation.
- Factoriser par familles réelles et uniquement lorsque plusieurs composants partagent invariant, cycle de vie et sémantique. Une ressemblance de nom de champ ou de structure superficielle ne suffit pas.
- Ne pas imposer un objet universel : commandes, capacités, états, résultats métier, artefacts et observations restent des contrats distincts lorsqu'ils ont des significations différentes.
- Maintenir une représentation canonique en mémoire et sérialiser à la frontière nécessaire. Éviter les DTO/mappings intermédiaires et les copies équivalentes ; les contenus volumineux restent référencés par DataHandle/memfd.
- Préserver schémas versionnés, provenance, corrélation, permissions, idempotence, validation, compatibilité utile et propriété/libération des blocs.
- Conserver la distinction entre le résultat OS de LocalProcess et les reçus métier d'intégration GitHub. Git Exchange et Poubelle gardent des identités Component distinctes : le premier porte l'échange d'artefacts Git, le second l'intake et le suivi GitHub.
- Mesurer la factorisation : objets créés, conversions, copies, taille des enveloppes, allocations lorsque mesurables, duplication de logique, complexité des tests et compatibilité.
- Une factorisation n'est acceptée que si son gain est vérifiable et ne réduit ni la lisibilité ni les garanties du contrat.


## Règle — identité du provider et frontière d'une tentative Scheduler

- L'identité d'exécution est déterminée par le `SchedulerHandlerBinding`
  effectivement résolu par le Scheduler. Le provider (`provider:`) est distinct
  du laboratoire (`laboratory:`) et du handler (`handler:`).
- `HandlerExecutionPolicy` déclare `provider_ref` et la frontière parmi
  `in_process`, `local_process` et `remote_service`. Une frontière
  `local_process` ou `remote_service` exige toujours une référence provider
  non vide. Un handler purement interne peut laisser `provider_ref` vide si
  le handler lui-même est l'unique capacité exécutée.
- La préparation copie les attributs du binding résolu dans la tentative avant
  lancement. Provider et frontière participent au digest de `attempt_ref` ;
  ils ne sont ni inférés depuis le laboratoire ni recherchés après exécution.
- Le commit SQL du lancement compare ces attributs au binding présenté et à la
  tentative préparée, puis les écrit dans `scheduler_task_attempts` dans la
  même transaction atomique que les versions, budget, réservation, tâche et
  transition. La demande cellulaire utilise le `PostgreSqlCellClient` et le
  `CELL_MESSAGE` existants ; aucun store ou gestionnaire parallèle n'est créé.
- Un reçu métier doit confirmer le provider et sa frontière avant que le
  dispatch accepte le résultat. Cette vérification ne remplace pas un reçu de
  fermeture/récolte du processus possédé.
- Les anciennes lignes SQL reçoivent `execution_boundary='unknown'` lors de
  la migration additive. Ne jamais supposer que leur provider était
  `in_process`.
- Une échéance, un timeout, une annulation de coroutine ou une réservation
  expirée ne prouve pas la terminaison d'un processus ni la révocation d'un
  service distant. Aucune tentative RUNNING ne peut être relancée ou libérée
  avant que le propriétaire de la frontière fournisse une preuve adaptée.


## Règle — réservation conservée après échec de fermeture d’un handler Scheduler

- Le reçu de fermeture du handler est une preuve distincte de son résultat métier. Une issue métier réussie ou échouée ne prouve pas, à elle seule, que l’exécution et ses ressources sont fermées.
- Si `close_succeeded=false`, le commit peut persister l’issue terminale, la tâche, la tentative et leur transition, mais il ne libère pas la réservation.
- Le statut de réservation reste `active` et le compteur `reserved` de chaque ressource reste inchangé. Cela empêche une nouvelle admission de consommer une capacité dont la libération réelle demeure incertaine.
- Le reçu transactionnel enregistre `released_at=''` pour signifier qu’aucune libération n’a été faite. Le rejeu idempotent doit restituer ce reçu sans libération secondaire.
- Une libération ultérieure exige une preuve de fermeture/réconciliation provenant du propriétaire réel de la frontière d’exécution, puis une décision atomique du Scheduler. Ni timeout, ni échéance, ni annulation de coroutine ne remplacent cette preuve.
- Ne créer aucun nouveau manager ou store pour appliquer cette règle ; réutiliser le Scheduler B et l’autorité PostgreSQL cellulaire existante.


## Addendum — durée des transactions sur la connexion PostgreSQL partagée

- Un store DB-API utilisé par un composant sur connexion persistante ne laisse aucune transaction de lecture ouverte entre deux messages cellulaires.
- Avec `auto_commit=True`, les lectures publiques, les rejeux idempotents et les validations qui ne réalisent aucune écriture ferment leur transaction par commit ; les erreurs/collisions après un SELECT provoquent un rollback.
- Un bundle multi-table est lu dans une seule transaction, puis committé en une fois. Les lectures internes ne déclenchent pas de commit intermédiaire.
- Les chemins `auto_commit=False` restent sous contrôle transactionnel de leur appelant ; ne pas leur imposer un commit caché.
- Garder le réglage serveur `idle_in_transaction_session_timeout` comme politique de dernier recours, pas comme mécanisme normal de nettoyage.


## Configuration applicative centralisée — règle obligatoire

Les cinq fichiers ConfigObj canoniques sont config/components.ini,
config/scheduler.ini, config/language_models.ini, config/paths.ini et
config/config.ini. Le main() Python charge et valide ces fichiers une fois,
puis transmet le contexte applicatif aux fabriques et composants.

- Tout chemin, quel que soit le domaine (modèles, données, sockets, journaux,
  rapports, dépôts, runtime), appartient à paths.ini.
- Tout autre paramètre applicatif appartient à config.ini, sauf les paramètres
  dédiés aux composants, au Scheduler et au catalogue de modèles, qui restent
  dans leurs fichiers spécialisés.
- Les composants et fabriques ne lisent pas directement de fichier INI ou ENV.
  Ils reçoivent des mappings ou des settings typés depuis le contexte chargé.
- OpenRC ne lit aucun fichier de configuration et ne compose pas les paramètres.
- Les variables d'environnement sont réservées aux valeurs secrètes réelles
  (jetons et clés d'API), ou aux informations de runtime fournies par le système.
  Les noms des variables de secrets peuvent rester configurés dans config.ini.
- Le seul fichier de dépendances est requirements.txt à la racine.
- Une configuration d'exemple n'est supprimée qu'après migration de tous ses
  lecteurs et adaptation des tests qui la référencent.
- Une valeur secrète réelle ne doit jamais être inventée. Le mot de passe SQL
  peut être stocké en clair si le mainteneur le demande, mais un champ vide
  ne constitue pas une configuration de connexion opérationnelle.


### Addendum — point d'entrée Scheduler et journaux Cell Lens

- `src/main.py` délègue au runner canonique `tools/run_autonomous_scheduler_openrc_0289.py`. Il ne doit pas construire un Scheduler historique, un EventBus parallèle ou un second cycle OpenRC.
- Le journal des cellules et le journal de transport Cell Lens sont deux chemins opérationnels explicites de `config/paths.ini`. Le pont EventBus ne dérive ni ne crée implicitement le chemin du second journal.
- Un chemin Cell Lens ne transite pas par une variable d'environnement ; les paramètres de visualisation reçoivent le chemin du journal à ouvrir par leur argument CLI.


### Addendum — frontière entre chemins applicatifs et bootstrap OpenRC

- Les chemins applicatifs (données, modèles, journaux Cell Lens, rapports, états, outils enfants et sorties) sont déclarés dans `config/paths.ini` et consommés par Python depuis `ApplicationConfiguration`.
- OpenRC ne charge aucun INI. Son fichier `conf.d` peut uniquement porter les paramètres système nécessaires avant le démarrage de Python : utilisateur/groupe, HOME, racine du checkout et interpréteur permettant d'exécuter le point d'entrée, répertoire PID/runtime, service PostgreSQL à vérifier et paramètres cgroup nécessaires au placement du processus.
- Ces valeurs de bootstrap ne remplacent pas `paths.ini` et ne doivent pas être recopiées dans le contexte métier. Les chemins applicatifs optionnels (dont les journaux Cell Lens) ne doivent pas être exposés par des variables AUTODOC supplémentaires.
- La configuration PostgreSQL et les paramètres Git Exchange appartiennent aux sections correspondantes de `config/config.ini`. Aucun fichier privé `love_installed_runtime.ini` n'est chargé par le runtime central actuel.


- Les outils de diagnostic de la hiérarchie cgroup lisent `scheduler_cgroup_path` et `proc_mount_point` depuis `paths.ini`. Les chemins de montage noyau ne doivent pas être lus dans une variable AUTODOC.


## Règle — lecture des identifiants documentaires historiques

- Les suffixes `029x` présents dans les anciens noms de fichiers, règles, tests ou références sont des identifiants historiques ; ils ne constituent pas une nomenclature active des étapes de développement.
- Ne pas attribuer un suffixe `029x` à un nouveau document, une nouvelle étape ou une décision de roadmap.
- Lorsqu'une source historique doit être citée, conserver son chemin exact et la présenter comme une référence de l'existant ; ne pas propager son suffixe à de nouvelles sources ni à une séquence de travail actuelle.
- Les étapes actives utilisent leur intitulé fonctionnel et leur séquencement propre, sans amalgamer la notation historique et la roadmap courante.


## Règle — livraison d'un service minimum avant extension

- Construire d'abord une tranche verticale permettant une requête complète et vérifiable, de l'entrée autorisée au livrable restitué ; réduire le nombre de capacités activées plutôt que contourner les autorités ou les garanties.
- La première tranche active un seul chemin LLM/E5 réel, un spécialiste, un laboratoire et un provider d'exécution concret. Les providers fictifs restent limités aux tests.
- Un adapter, un profil configuré, un composant déclaré ou une sonde ne prouve pas une capacité opérationnelle : exiger une composition réelle, un appel, un résultat relu et une preuve de clôture.
- Distinguer LLM génératif et E5 d'embedding/rappel. Les scores de modèles ne valident pas seuls les preuves ; Copilot reste consultatif et n'autorise jamais une tâche.
- Réutiliser Scheduler B, EventBus/CELL_MESSAGE, DataHandle/memfd, Registry/ComponentProxy et l'autorité PostgreSQL cellulaire existante. Ne créer aucune autorité, connexion, queue, store ou couche parallèle pour la première tranche ou ses extensions.
- Étendre ensuite les spécialistes, composants et laboratoires un par un, chacun avec ses contrats, dépendances, cycle de vie, annulation, idempotence, clôture et tests réels.
- Distinguer la hiérarchie et les parts relatives de ressources des composants, les statistiques d'utilisation des EventCells et la pondération scientifique des évidences multi-laboratoires. Ces trois mécanismes ont des contrats, des sources et des autorités différents.
- Les parts relatives de `ComponentResourceBudget` ne prouvent pas une limite cgroup appliquée. Toute affirmation de contrôle OS requiert une preuve runtime et système.
- Les phases actives utilisent les intitulés fonctionnels du plan directeur ; ne pas réutiliser les suffixes historiques `029x` comme nomenclature des phases.


### Addendum — frontière d'initialisation du graphe SDF pré-admission

- Le handoff SDF du parcours Love intervient dans
  `GitHubResearchLoveExternallyManagedRuntime.run_tick()`, après le claim
  réussi et avant `SchedulerCanonicalBoundedCycle.run()`. Le claim ne vaut
  ni sélection READY ni admission.
- Le store DB-API du graphe initial reste privé au composant PostgreSQL.
  Le runtime n'obtient ni sa connexion, ni son store, ni un accès SQL direct.
  L'écriture initiale passe uniquement par le
  `PostgreSqlCellClient` et l'opération allowlistée
  `scheduler.continuation.graph.initial.put` du composant existant.
- Le cycle de continuation conserve son contrat distinct :
  `load_snapshot()` et `commit_promotion()`. Ne pas ajouter
  `put_initial_graph()` au cycle READY pour contourner la frontière du
  composant ; l'opération d'initialisation du graphe reste explicite.
- Une frontière Pareto multiple ne peut pas être réduite implicitement à un
  graphe. Tant qu'aucun contrat de sélection explicite et durable de Scheduler
  n'existe, le garde-fou refuse toute projection de plusieurs candidats.
- Le code normatif détaillé est la
  [règle 0300 — handoff SDF pré-admission et construction du graphe Scheduler B](0300_sdf_preadmission_scheduler_graph_handoff_rule.md).


## Règle — Gare comme laboratoire de développement du SDF

- La Gare est un laboratoire à part entière, au même niveau que les autres laboratoires configurés. Son profil, ses capacités et son catalogue de logiciels sont déclarés dans `config/components.ini`, section `[laboratories][gare]`.
- La Gare réutilise le modèle génératif commun des laboratoires et le spécialise par un lien de modèle explicite et versionné. Elle n'introduit pas une famille de composition dédiée.
- La Gare est le laboratoire de développement du SDF et du reste du projet. Le SDF ne lui appartient pas : aucun `SpecialistLaboratoryBinding` permanent vers `laboratory:gare` n'est déclaré dans sa configuration ou son descripteur.
- Les modèles, propriétés et variables du spécialiste sont indépendants de ceux du laboratoire. Les références au laboratoire apparaissent uniquement dans les demandes de visite, messages, contextes d'échange et provenances qui en ont besoin.
- Le composant racine SDF conserve sa propre identité et son propre `ComponentProxy`. Les exécutants Love, le composant E5 dédié au SDF, Poubelle et les autres services demeurent des composants indépendants enregistrés et pilotés par Scheduler B.
- Le catalogue logiciel INI décrit des références, des types de sondes, des cibles et leurs finalités. Les sondes vérifient la présence d'un exécutable ou d'un module ; elles ne lancent aucun logiciel et ne prouvent pas qu'un provider de visite est raccordé.
- `SpecialistGare` est une dataclass historique utilisée comme assemblage transitoire par la fabrique Scheduler ; elle ne représente pas le laboratoire Gare et ne possède aucune autorité runtime.
- Chaque invocation intercomposants passe par Scheduler B, `ComponentProxy`, EventBus/`CELL_MESSAGE` et DataHandle/memfd. La Gare n'ajoute aucun proxy, cycle de vie, Registry, bus, queue, worker, store ou Scheduler parallèle.
- Chaque spécialiste qui utilise E5 dispose d'un composant E5 standard dédié et indépendant. Son identité stable `component_ref` est déclarée dans `config/components.ini`, sous `[specialists][<specialist>].e5_component_ref`. L'objet Python et son proxy sont recréés au démarrage, mais conservent cette référence configurée.
- La fabrique commune `build_configured_specialist_e5_component()` lit l'entrée `[specialists][<clé>]` sans dépendre de l'identité SDF ; elle exige des références spécialiste/racine/E5 typées et refuse la réutilisation d'une identité E5 entre deux spécialistes. La fabrique Scheduler ne construit toutefois que les spécialistes effectivement implémentés et leurs E5 associés : une entrée INI future ne crée pas à elle seule un composant spécialiste ou un E5 orphelin.
- Toutes ces instances E5 utilisent le même `ComponentModelSpec` standard E5, indépendant des modèles de spécialistes. Elles ne partagent ni instance runtime, ni état, ni proxy. Aucun modèle `E5-SDF` et aucune filiation générative E5 → SDF ne sont créés.
- Les profils E5 restent des contrats appartenant à chaque spécialiste, et non des composants indépendants. Qdrant demeure le composant de service global partagé.

## Règle — Accès cellulaire aux modèles LLM

- Chaque modèle génératif activé possède son propre `LLMAccessComponent`, racine indépendante du Registry Scheduler B et raccordée à l'EventBus partagé par le dispatch géré par Scheduler B. Aucun composant ne possède son propre ComponentProxy.
- Chaque instance possède un seul runtime, un BackendRegistry et un InferenceAdapter limités à ce modèle. Le `model_ref` confirme l'identité du modèle servi ; il ne sélectionne pas un backend dans une instance multi-modèles.
- La fabrique Scheduler prépare l'allowlist des spécialistes déclarés et la transmet à chaque `LLMAccessComponent`. Le SDF adresse ces composants via CELL_MESSAGE/EventBus ; il ne possède ni leurs instances ni leur cycle de vie.
- Le spécialiste conserve un client cellulaire léger par modèle, associant `model_ref` et `component_ref`. Les prompts et résultats utilisent DataHandle/memfd.
- La qualification experimental ou qualified reste propre à chaque modèle et ne se déduit jamais du simple chargement.
- Ajouter un modèle ajoute une instance LLM indépendante. Le contrat normatif détaillé est la règle 0302 — accès cellulaire aux modèles LLM (0302_llm_access_component_rule.md).

## Addendum — SDF développeur pré-admission, équipement et apprentissage

- Le SDF ne se limite pas à instruire et rapporter une proposition : il étudie la demande humaine et l'orientation Copilot consultative, puis développe la solution proposée en enrichissant les spécialistes, capacités, outils, contextes et plans métier. Ses plans et blueprints restent pré-admission. Scheduler B conserve la création du graphe exécutable, l'admission, les réservations, le lancement, l'exécution, la reprise et l'annulation.
- Relay, Kiosk et Metro Opera sont trois composants standard indépendants, enregistrés séparément par Scheduler B lorsqu'ils sont effectivement implémentés et configurés. La Gare reste un laboratoire de développement ; elle ne compose pas ces composants et ne possède pas leurs proxies. Le SDF peut les solliciter par leurs interfaces cellulaires existantes : Relay pour les possibilités d'équipement et d'environnement d'apprentissage, Kiosk pour consulter le catalogue immuable des composants/capacités et Metro Opera pour les services qu'il expose. Ces consultations sont opportunistes et facultatives : leur absence, indisponibilité ou erreur n'interrompt pas l'analyse SDF. Le SDF ne les instancie ni ne les possède et ne présume aucune disponibilité sans réponse vérifiée.
- Une capacité validée peut enrichir Kiosk par une nouvelle version immuable, sans modifier les versions antérieures. Le SDF décide lui-même si chaque spécialiste descendant utilise Relay, Kiosk ou Metro Opera à sa naissance ; aucun héritage automatique n'est imposé.
- La Bibliothèque est un composant standard autonome, indépendant et extérieur aux laboratoires. Elle entretient ses propres registres, accepte de gros contenus et répond par CELL_MESSAGE/EventBus ; un laboratoire peut la consulter via son interface sans la posséder ni l'instancier. Les informations reçues peuvent influencer une inférence via les révisions/notifications d'impact existantes. Les lots déjà engagés conservent leur contexte ; les nouvelles informations sont appliquées à une frontière sûre ou à une branche.
- Les INI déclarent les composants validés, leurs fabriques/références et leur disponibilité ; ils ne décrivent pas entièrement leur initialisation et ne stockent pas les paramètres appris ni les méthodes acquises. Les acquis relèvent des espaces d'apprentissage et de mémoire du spécialiste, pas de la configuration de déploiement.
- Les informations reçues d'un laboratoire (capacités observées, contraintes, résultats et preuves) peuvent influencer les propositions du spécialiste via les contextes versionnés et contrats d'échange existants. Elles ne deviennent pas des propriétés ou variables permanentes du modèle spécialiste.
- L'état machine transmis à Copilot réutilise `ServerComponentStateSnapshot`, les contextes cellulaires propriétaires et `GitExchangeServerProcessor`. `LinuxHardwareCollector` collecte périodiquement les mesures physiques et expose ses snapshots/historiques par requête cellulaire ; `KernelTelemetry` observe les événements eBPF fork/exec/exit, expose ses capacités, interfaces et sa fraîcheur dans son contexte, puis retourne les événements détaillés sur sélection cellulaire bornée. `GitExchangeServerProcessor` demande les contextes au Scheduler par `CONTEXT_REQUEST`, les normalise et publie `server_context` ; il ne collecte pas lui-même les mesures et n'est pas un composant runtime autonome. Les événements eBPF détaillés ne sont pas inclus dans ce snapshot générique : ils restent disponibles via l'interface cellulaire de `KernelTelemetry`. Le SDF n'est pas dépendant de Git Exchange pour les lire. Ne pas créer un composant agrégateur d'état machine ou un nouveau contrat de snapshot.
- La première interprétation SDF utilise le composant LLM cellulaire configuré et produit un objet structuré pré-admission. L'intention d'appel, son digest de prompt, la qualification du modèle et la limite d'une seule tentative sont persistés avant l'inférence ; le résultat (ou l'issue indéterminée) est ensuite persisté et relu. Une intention sans résultat interdit un retry implicite. Cette première interprétation n'est ni la validation scientifique complète, ni le gateway de recherche, ni la publication finale Git.
- E5/mémoire, Qdrant, les catalogues des laboratoires et exécutants et les services optionnels enrichissent le contexte sans devenir des prérequis à la production de l'analyse LLM. Les erreurs et absences doivent rester visibles dans le reçu ; les capacités non vérifiées demeurent des inconnues.
- Toute sortie LLM reste une proposition. La validation de cette première tranche vérifie le contrat JSON et la provenance du modèle, pas encore la justesse scientifique du contenu. Une étape ultérieure confronte explicitement la proposition à l'intelligence propre du SDF, aux preuves et aux capacités réellement observées. Un modèle expérimental demeure explicitement expérimental ; aucun budget, timeout, coût ou retry n'est inventé.
- Le contrat détaillé de cette première interprétation est la règle 0307 — analyse initiale SDF par LLM cellulaire (`0307_sdf_initial_analysis_rule.md`).


## Règle — responsabilités séparées de Git Exchange et Poubelle

- Git Exchange possède la surveillance du dépôt d'échange, la lecture et la validation de provenance des artefacts Git, la collecte/publication du `server_context` et la transmission des candidats vérifiés au SDF.
- Poubelle possède l'intake GitHub : lectures REST/GraphQL d'Issues, vérification de filiation, persistance/readback des snapshots et révisions, et réconciliation ProjectV2.
- Les deux composants conservent leurs modèles, identités, états, configurations, cycles de vie et proxies séparés. Une méthode commune peut être factorisée si son invariant est réellement partagé ; cette factorisation ne fusionne jamais les composants.
- Le chemin actuellement raccordé (`GitExchange → SDF → Poubelle`) : Git Exchange remet le candidat au SDF par CELL_MESSAGE ; le SDF décide d'adresser une demande d'intake à Poubelle ; Poubelle retourne un reçu corrélé. Les contrats et provenances restent propres à chaque étape.
- Une proposition portant `approval_state=proposed` ne crée pas, à elle seule, un graphe exécutable ni une admission Scheduler. Toute approbation humaine requise reste explicite, authentifiée et liée à l'Issue, au cycle, à la révision et au digest concernés.
- LocalProcess demeure un composant standard indépendant qui exécute uniquement les opérations bornées et allowlistées. Son placement actuel sous Poubelle décrit hiérarchie et budgets, pas une permission implicite ; Git Exchange conserve ses propres autorisations d'appel.
- Scheduler B reste l'unique propriétaire de l'admission, de l'ordonnancement, du cycle de vie et des mécanismes runtime ; l'EventBus canonique transporte les messages cellulaires et observations. `request_cell()`, `emit_event()`, ComponentProxy et DataHandle/memfd sont réutilisés. Aucun runtime, bus, queue, worker, Registry ou proxy parallèle n'est ajouté.
- Le statut ProjectV2 reste une projection de suivi ; il ne constitue jamais, à lui seul, une approbation humaine ni une autorisation d'admission.


## Addendum — contrat génératif universel de Component

Le présent `code_rule.md` est la référence normative unique et l'axe de développement du modèle génératif. Les documents d'architecture produits pendant sa conception restent des traces d'analyse et peuvent aider à comprendre la provenance des décisions, mais ils ne constituent pas des contrats normatifs concurrents. En cas de divergence, le présent document prévaut. Cet addendum précise le modèle sans modifier les autorités runtime établies.

### 1. Deux générateurs distincts

- Component reste le contrat universel d'un composant runtime coopératif. Son tick() est un générateur asynchrone d'événements.
- La génération de métaclasses et de classes est une capacité métaprogrammatique fournie par la métaclasse de Component. Ces deux sens du mot générateur ne doivent pas être confondus.
- Component doit exposer le point d'entrée permettant à un modèle de produire une métaclasse spécialisée à partir de sa métaclasse courante. Une métaclasse produite doit pouvoir servir à son tour de parent à une nouvelle génération.
- La génération est une dérivation finie, déterministe, versionnée et fondée sur une spécification immuable. Elle ne génère ni code arbitraire depuis des données, ni runtime, ni instance automatiquement.
- L'amorçage repose sur une métaclasse de génération dérivée de type. ComponentMeta est la métaclasse universelle ; ses descendantes constituent une chaîne explicite de métaclasses spécialisées.

### 2. Niveaux métaclassiques connus

Les familles candidates sont Service, Specialist, Integration, Executor, Observer, Laboratory et Composition ; elles ne deviennent des métaclasses qu'après validation de propriétés et contrats réellement communs. Git Exchange et Poubelle restent deux modèles de composants d'intégration distincts, à confronter séparément à la matrice des propriétés et contrats. PostgreSQL, LLM, E5, Qdrant, SDF, LocalProcess, les exécutants Love, KernelTelemetry, LinuxHardwareCollector et ConfiguredLaboratoryComponent restent également des modèles de composants distincts à auditer. La famille et le nombre des métaclasses ne sont pas figés par cet inventaire.

Une métaclasse spécialisée ne doit être créée que si elle porte des propriétés, validations ou comportements communs vérifiables. Une ressemblance de nom ou de domaine ne suffit pas.

Chaque métaclasse possède un parent explicite unique. Les besoins transversaux sont composés par des facettes déclaratives déterministes, pas par un héritage multiple de métaclasses susceptible de produire des conflits.

### 3. Propriétés étendues et héritage contrôlé

- Les propriétés des modèles sont des descripteurs typés, versionnés et validés, regroupés par domaines : identité, contexte fonctionnel, capacités, communication, ressources, sécurité, observabilité et état runtime.
- Chaque propriété déclare explicitement sa politique d'héritage. Les politiques initiales sont never, default, override, intersect, multiply et minimum.
- L'identité et l'état runtime ne sont jamais hérités.
- Les autorisations ne peuvent jamais être élargies implicitement par héritage ; un descendant peut uniquement conserver ou restreindre le périmètre autorisé.
- Les capacités déclarées ne valent ni disponibilité, ni autorisation, ni admission.
- L'héritage de modèle de classe et la hiérarchie runtime ComponentHierarchy sont deux systèmes distincts et ne doivent jamais être confondus.

### 4. Socle runtime conservé

- Chaque instance conserve son ComponentProxy distinct, générique et non spécifique à la Gare.
- ComponentCellAccess, ComponentDataBlockAccess, EventBus et DataHandle/memfd restent les interfaces communes.
- request_cell() assure les requêtes de service cellulaires ; emit_event() soumet les événements gérés par Scheduler B ; publish_observation() reste réservé aux observations passives.
- Scheduler B reste l'autorité unique pour l'admission, le cycle de vie, les politiques et les budgets.
- Les modèles déclarent les profils de ressources ; Registry et Scheduler calculent les budgets effectifs. Un budget calculé ne prouve pas l'application cgroup.
- Une isolation OS indépendante exige une frontière de processus réelle. Aucun modèle ne doit prétendre attribuer un cgroup indépendant au code Python de deux instances co-localisées.

### 5. Gare et génération

La Gare est l'instance d'un laboratoire spécialisé à partir du modèle
génératif commun des laboratoires. Sa classe concrète déclarée,
`GareLaboratoryComponent`, réutilise les propriétés typées et le graphe du
modèle `ConfiguredLaboratoryComponent`. Son profil et son catalogue logiciel
sont chargés depuis `[laboratories][gare]` de `components.ini`.

Le SDF est développé dans l'environnement Gare, mais ne lui est pas
fonctionnellement rattaché par un `SpecialistLaboratoryBinding` permanent.
Il conserve son modèle, ses propriétés et ses variables indépendants. Les
communications avec Gare ou d'autres laboratoires utilisent les références
portées par les demandes de visite et messages cellulaires. Les composants
SDF, exécutants Love, E5, Git Exchange, Poubelle et services sont enregistrés
séparément, chacun avec son propre `ComponentProxy` et son cycle de vie
Scheduler B.

`SpecialistGare` reste provisoirement une dataclass de la fabrique Scheduler
pour assembler les racines spécialistes et les exécutants indépendants. Elle
n'est pas l'instance runtime du laboratoire Gare. Cette étape de migration ne
doit introduire aucun Scheduler, Registry, EventBus ou gestionnaire de cycle
de vie propre à la Gare.

### 6. Migration et preuve

La première implémentation doit tester l'amorçage, la dérivation récursive des métaclasses, les spécifications immuables et les règles d'héritage avant la migration des composants métier. Les migrations suivantes doivent conserver les tests de chemin vivant utilisant le Scheduler B et les véritables ComponentProxy.

La génération d'une classe ne constitue jamais une admission ou un enregistrement runtime. La création dynamique d'instances après démarrage demeure une capacité séparée à implémenter explicitement dans le Scheduler canonique si le besoin est confirmé.



### Association du spécialiste à son composant E5 dédié

Le SDF et son E5 dédié illustrent une association fonctionnelle/configuration entre deux composants runtime indépendants, pas une filiation de modèles. Le modèle standard `model:missipy.executor.specialist-e5@1` est indépendant de `model:missipy.specialist.sdf@1` et ne déclare aucun parent SDF. La référence stable du composant E5 est configurée par `[specialists][sdf].e5_component_ref` dans `components.ini`. Chaque spécialiste qui utilise E5 possède sa propre instance `SpecialistE5EmbeddingComponent`, sous sa propre référence et son propre proxy, tandis que toutes ces instances réutilisent le même `ComponentModelSpec` standard E5. L'objet et le proxy sont reconstruits au démarrage depuis la référence stable ; ils ne sont ni partagés entre spécialistes ni enfants runtime du spécialiste. Les opérations restent adressées au composant E5 par CELL_MESSAGE et Scheduler B enregistre chaque composant séparément.


## Décisions du mainteneur — alignement fonctionnel et déclaratif (2027-01-01)

Le présent addendum consigne les décisions récentes du mainteneur. Dans leur
périmètre précis, elles remplacent les formulations antérieures incompatibles
des sections 8, 9 et des règles historiques relatives à la configuration et
aux composants concernés. Les paragraphes historiques restent conservés pour
la provenance ; ils ne doivent pas être appliqués contre les décisions
ci-dessous.

### 1. SDF et Gare

- Le SDF est un spécialiste de la Gare et appartient fonctionnellement à son
  environnement de laboratoire. Il ne doit pas être décrit comme un spécialiste
  sans rattachement fonctionnel à la Gare.
- Cette appartenance ne fusionne pas leurs identités runtime : le SDF conserve
  son identité de spécialiste, son composant runtime/proxy propre et son
  périmètre de mémoire ; la Gare conserve son identité de laboratoire, son
  composant/proxy et ses responsabilités.
- Le SDF ne contourne pas la Gare pour accéder directement aux laboratoires
  membres de cet environnement. Les accès concernés passent par les contrats
  cellulaires et les mécanismes d'accès autorisés de la Gare. Cette règle
  n'autorise ni proxy enfant implicite, ni passerelle SDF dédiée, ni nouvelle
  autorité runtime.
- Scheduler B reste seul responsable de l'enregistrement, de l'admission, du
  placement, du dispatch et du cycle de vie. Aucune relation fonctionnelle
  Gare/SDF ne transfère ces responsabilités.

### 2. Rôles fonctionnels des composants associés

Les rôles à retenir sont les suivants ; ils ne doivent pas être remplacés par
les descriptions historiques incompatibles :

- **Relay** fournit l'équipement initial du SDF.
- **Kiosk** expose le catalogue immuable et versionné des composants et de
  leurs capacités. Ce catalogue ne remplace ni Registry, ni Scheduler, ni
  l'état opérationnel dynamique publié par Poubelle.
- **Metro Opera** est un composant autonome sollicité pour l'initialisation et
  l'apprentissage initial. Le SDF peut le consulter lorsque le service est
  composé et accessible, mais son absence, son indisponibilité, son erreur ou
  une réponse partielle ne bloque pas l'analyse et la proposition scientifique
  du SDF ; la limite est tracée.
- **Bibliothèque** est un composant permanent de recherche documentaire,
  collecte, scraping et conservation des connaissances. Elle conserve les
  sources, provenances, versions et références aux contenus. Elle ne doit pas
  être réduite au catalogue Kiosk ni confondue avec Relay ou Metro Opera.

Ces responsabilités ne prouvent pas que les composants disposent déjà de
toutes leurs capacités opérationnelles. Une capacité non implémentée ou non
composée reste indisponible/inconnue ; aucune capacité fictive n'est ajoutée.

### 3. Configuration déclarative des composants

- Exploiter au maximum les fichiers INI existants, en particulier
  `config/components.ini`, comme source déclarative des définitions et
  spécialisations de composants, graphes de types, modèles, propriétés,
  capacités, contrats, profils et compositions lorsque les contrats existants
  permettent de les exprimer.
- Le code générique charge, valide, résout et compile ces déclarations en
  réutilisant les spécifications et contrats typés existants. Les classes et
  composants métier migrent progressivement vers ces spécifications ; une
  déclaration INI qui n'est que comparée à une définition Python dupliquée
  n'est pas encore la source effective du modèle.
- Les INI ne contiennent ni code exécutable, ni import dynamique arbitraire,
  ni logique métier, ni secret réel, ni objet runtime, ni proxy, ni connexion,
  ni tâche Scheduler. Ils ne créent et n'enregistrent aucune instance.
- Les fabriques et composants continuent de recevoir les mappings ou settings
  validés depuis le contexte applicatif chargé au point d'entrée Python. Ils
  ne relisent pas directement les fichiers INI.
- La migration est incrémentale : préserver les sections et consommateurs
  opérationnels existants, auditer les implémentations avant toute abstraction,
  puis migrer un composant pilote et ses tests de chemin vivant. Ne pas créer
  un second framework de définition ou de composition.
- Les fichiers de configuration globaux et spécialisés conservent leurs noms
  et responsabilités déjà retenus par le mainteneur. En particulier,
  `config/components.ini` reste le fichier des composants ; ne pas le
  renommer en `config.ini`. Toute modification de la liste des fichiers
  canoniques doit être cohérente avec les lecteurs, la matrice des
  consommateurs, les tests et les décisions de configuration les plus récentes.

### 4. Ordre de preuve

Avant de considérer le modèle déclaratif comme finalisé, démontrer que :
1. les définitions INI sont compilées et leurs références/types/versions sont
   validés ;
2. les spécifications compilées sont effectivement utilisées par les classes
   et fabriques concernées, sans duplication normative en Python ;
3. les contrats de métaclasses, d'héritage, de descripteurs et de types
   prescrits plus haut restent respectés ;
4. les instances runtime sont créées et enregistrées uniquement par le chemin
   canonique Scheduler B ;
5. les tests purs de compilation sont complétés par les tests du chemin vivant
   lorsque le composant est migré.

Une compilation de configuration, une sonde logicielle, une déclaration de
capacité ou un test unitaire isolé ne constitue pas une preuve d'exécution
fonctionnelle.
