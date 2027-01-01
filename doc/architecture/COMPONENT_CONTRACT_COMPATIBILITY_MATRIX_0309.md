# Matrice de compatibilité des composants, spécialistes et contrats — 0309

## Statut, périmètre et méthode

Cette matrice est un état de rapprochement documentaire et source pour guider
la composition et les déclarations INI. Elle ne constitue ni une nouvelle
architecture ni une généralisation automatique des modèles runtime.

Base de travail de cette actualisation : branche `docs/unification-027x`,
HEAD `029a1df54b8b1efa9da1813902102f4b4f8b02c9` (1er janvier 2027).

Sources principales examinées :

- `doc/DEVELOPMENT_CONTRACT.md` et `doc/history/code-rules/code_rule.md` ;
- `doc/ROADMAP.md` et `doc/architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md` ;
- `doc/architecture/COMPONENT_ARCHITECTURE_CONFORMANCE_AUDIT_0308.md` ;
- `doc/architecture/COMPONENT_LABORATORY_SPECIALIST_MODEL.md` ;
- `doc/architecture/GENERATIVE_COMPONENT_ROOT_MODEL.md` ;
- `doc/architecture/SDF_FIRST_JET_FINALIZATION_PLAN_0307.md` ;
- `doc/architecture/SPECIALIST_SEMANTIC_MEMORY.md` et
  `doc/history/architecture/SDF_E5_PASSAGE_SOURCE_MAPPING_0306.md` ;
- `src/context/autonomous_scheduler_openrc_service_0289.py`,
  `src/context/component_definition_compiler.py`,
  `src/runtime/component.py` et
  `src/contracts/component_hierarchy.py`.

Les états ci-dessous distinguent strictement :
- **présent** : contrat ou code source identifié ;
- **partiel** : mécanisme présent, mais composition ou usage effectif incomplet ;
- **absent du chemin audité** : aucune déclaration/composition retrouvée dans les
  surfaces examinées ; cela ne prouve pas l'absence de tout code historique ;
- **à décider** : la source ne permet pas de trancher sans inventer une identité,
  un contrat ou une relation.

Aucun test, contrôle Ruff/Pyright ou cycle OpenRC n'est déclaré exécuté par cet audit.

## 1. Invariants communs non négociables

| Sujet | Contrat canonique | Conséquence pour la matrice |
|---|---|---|
| Cycle de vie | `Component`, `ComponentProxyBase`, `ComponentProxy`, Registry et Scheduler B | Tout composant runtime est un Component standard exposé par son proxy. Le Scheduler B crée/enregistre/démarre/arrête les proxies. |
| Autorité | Scheduler B unique, construit par `build_autonomous_scheduler()` | Aucun spécialiste, laboratoire, composition ou composant ne possède admission, réservation, dispatch ou cycle de vie d'un autre composant. |
| Composition | Composition métier/fonctionnelle distincte du Registry et de la hiérarchie runtime | Une appartenance à une Gare ne doit pas être confondue automatiquement avec un parent `ComponentPlacement`. |
| Requête de service | `ComponentCellAccess.request_cell()` et `CELL_MESSAGE` via EventBus | Les appels inter-composants ne sont pas des appels Python directs et ne deviennent pas implicitement des tâches Scheduler. |
| Événement à dispatcher | `ComponentCellAccess.emit_event()` puis Scheduler/PolicyEngine/queue/Dispatcher/EventBus | Réserver ce chemin aux événements qui exigent admission, ordre, handler ou dispatch. |
| Observation | `publish_observation()` avec ses restrictions | Ne pas utiliser l'observation comme canal de commande ou de données. |
| Données | `DataHandle`, `ComponentDataBlockAccess`, memfd et propriété des blocs par les proxies | Les corps volumineux ne sont pas copiés dans les enveloppes JSON ni sérialisés une seconde fois. |
| Hiérarchie | `ComponentPlacement` et `ComponentHierarchy` | Un parent runtime doit être une référence `component:` existante, unique et acyclique. Le budget relatif ne prouve pas une limite cgroup appliquée. |
| Déclarations | INI chargé une fois par la configuration centrale, compilation en spécifications typées | Les INI décrivent ; ils ne contiennent ni logique exécutable, ni proxy, ni connexion, ni tâche Scheduler. |
| Mémoire | PostgreSQL autoritatif ; Qdrant projection reconstructible ; E5 embedding | Le rappel Qdrant ne fournit que des candidats. Le contenu et l'autorisation sont réhydratés/vérifiés via PostgreSQL. |
| Modèles | LLM génératif distinct d'E5 | Aucun profil d'embedding ne devient modèle génératif ou évaluateur par convention de nom. |

## 2. Matrice des identités et responsabilités

| Élément | Nature / identité | Contrat ou responsabilité métier | Runtime / composition observés | Mémoire et données | État / écart |
|---|---|---|---|---|---|
| Gare | Composition métier de spécialistes et composants standards ; ne pas lui attribuer une identité `component:` sans source | Cadre fonctionnel auquel appartiennent les spécialistes et services de laboratoire | `SpecialistGareComposition` regroupe spécialistes et composants standards ; `registered_components()` renvoie actuellement les entrées avec parent runtime `None` | Pas de magasin ni d'autorité propres | **Partiel** : composition métier identifiée, mais la relation à la hiérarchie runtime n'est pas matérialisée. Ne pas inventer un composant Gare parent. |
| SDF | Spécialiste métier `specialist:sdf`, composant runtime `component:sdf-research-specialist` | Cadrage scientifique pré-admission, interprétation initiale, propositions et plans ; ne décide pas admission/lancement | `SDFResearchSpecialistComponent` standard, proxy propre, construit dans la composition Gare ; modèle/graphes compilés depuis `components.ini` et liés par `ComponentMeta` dans le bootstrap Scheduler B | Espace mémoire personnel ; E5 dédié ; PostgreSQL autoritatif, Qdrant projection | **Partiel** : les contrats cellulaires d'intake/invocation et le modèle déclaratif sont raccordés ; le moteur de recherche complet, les consultations et le parcours final restent à achever. Appartenance fonctionnelle à Gare préservée sans parent runtime Gare artificiel. |
| E5 du SDF | Composant d'embedding dédié, référence configurée dans la section SDF | Embedding E5 multilingue et identité technique du profil/espace vectoriel | `SpecialistE5EmbeddingComponent` construit pour le spécialiste ; appel par interface cellulaire | Profils et espace vectoriel liés au spécialiste ; mémoire non mutualisée | **Partiel** : composant et première utilisation `problems` documentés ; ne pas fusionner avec le LLM ni mutualiser l'espace mémoire. |
| LLM génératif | Service/composant d'accès à l'inférence, distinct d'E5 | Génération d'une interprétation structurée, avec validation métier de la sortie | Composants d'accès LLM construits par le bootstrap ; appels cellulaires depuis le SDF | Ne possède pas la mémoire scientifique du spécialiste | **Partiel** : premier appel structuré existe ; le backend Qwen3 reste expérimental et non qualifié. |
| Relay | Composant standard indépendant | Fournir l'équipement et l'environnement initial du SDF | Non retrouvé dans le chemin de composition `build_autonomous_scheduler()` audité ni dans la section active examinée de `components.ini` | Pas de mémoire SDF à posséder | **Absent du chemin audité** : retrouver les contrats/factories existants avant raccord ; ne pas le reconstruire dans le SDF. |
| Kiosk | Composant standard indépendant | Catalogue immuable et versionné des composants/capacités | Non retrouvé dans le chemin de composition audité | Catalogue versionné, pas Registry runtime ni état dynamique de Poubelle | **Absent du chemin audité** : contrat documentaire à raccorder après localisation de l'implémentation existante. |
| Metro Opera | Composant standard autonome | Services consultables pour initialisation/apprentissage et autres besoins pertinents | Non retrouvé dans le chemin de composition audité | Conserver provenance des informations consultées | **Absent du chemin audité** : autonomie et caractère optionnel impératifs ; absence/erreur/retour partiel ne bloque pas SDF. |
| Bibliothèque | Composant standard permanent, distinct des laboratoires | Recherche documentaire, collecte, scraping et conservation de connaissances | Non retrouvé dans la composition runtime examinée ; le document de modèle la décrit comme indépendante et différée | Sources, provenance, versions et références de contenu | **Absent du chemin audité** : ne pas la fusionner avec Kiosk, Relay ou Metro Opera ; retrouver son contrat/factory avant intégration. |
| Poubelle | Composant standard `component:poubelle` | Intake GitHub, vérification native de filiation Issue, collecte, persistance/readback SQL/CAS | Construite conditionnellement au chemin Git Exchange ; composant standard associé à la composition Gare ; modèle et propriétés typées compilés depuis `components.ini` via `ComponentMeta` | PostgreSQL/CAS via client cellulaire | **Partiel** : elle reçoit l'intake GitExchange, valide et persiste avec readback, puis émet l'invocation SDF ; le parcours global d'admission/recherche reste distinct et incomplet. |
| Git Exchange | Composant standard `component:git-exchange` | Polling du dépôt et transport d'artefacts ; transmet une requête d'intake vérifiée à Poubelle | Construit par le bootstrap lorsque le dépôt/branch sont configurés ; modèle et graphe compilés depuis `components.ini` et liés par `ComponentMeta` | Artefacts Git, digests et filiation ; ne possède pas l'intake natif Poubelle | **Partiel** : modèle déclaratif et liaison runtime raccordés ; conserver la séparation Git Exchange/Poubelle et ne pas confondre ce raccord avec l'achèvement du parcours SDF. |
| LocalProcess | Composant standard d'exécution de processus | Opérations de processus explicitement allowlistées, capture bornée, annulation et nettoyage | Composé dans le chemin Git Exchange/Poubelle ; parent runtime configuré Poubelle | Pas d'autorité métier Git ou SQL | **Partiel** : parent hiérarchique et appelants autorisés sont deux contrôles différents. Ne pas en faire un exécuteur général. |
| PostgreSQL | Composant d'autorité durable | Transactions, objets/révisions, CAS, provenance et readbacks | Composant existant, connexion possédée par le composant ; accès cellulaire par clients | Source canonique durable | **Présent / raccords partiels** : ne pas injecter sa connexion ni son store DB-API dans les consommateurs. |
| Qdrant | Composant de projection/rappel | Projection et recherche vectorielle | Composant partagé appelé par CELL_MESSAGE/memfd | Projection reconstructible depuis PostgreSQL | **Partiel** : binding réel dépend de la composition/configuration ; aucun contenu Qdrant ne remplace la relecture SQL. |
| Spécialiste Love concept/affect | Composant spécialiste standard | Analyse Love et visite métier selon ses contrats | Composé par la Gare comme composant spécialiste ; ComponentProxy standard | Mémoire et résultats selon contrats Love | **Partiel** : composant cellulaire présent ; modèle versionné INI/ComponentModelSpec pas encore déclaré pour cette classe. |
| Spécialiste Love relationnel | Composant spécialiste standard | Analyse des dynamiques relationnelles selon ses contrats | Composé par la Gare comme composant spécialiste ; ComponentProxy standard | Mémoire et résultats selon contrats Love | **Partiel** : même constat ; ne pas attribuer la propriété de ces exécutants au SDF. |
| Laboratoires configurés | Composants standard `ConfiguredLaboratoryComponent` | Déclarer capacités, disponibilité et contrats de visite ; exécuter seulement avec provider réel | Factory alimentée par les modèles/graphes compilés ; classes et descripteurs construits par `ComponentMeta` depuis `components.ini` | Résultats/artefacts référencés selon contrat de visite | **Partiel** : le modèle runtime est effectif ; les déclarations et sondes ne prouvent ni provider réel ni visite exécutée. |
| Providers scientifiques | Objets métier/provider, pas nécessairement Components | Exécuter une capacité concrète avec entrées/sorties, idempotence, annulation et preuve de fin | Réutilisés par les composants spécialistes/laboratoires ; pas d'autorité Scheduler | Preuves et artefacts référencés | **À qualifier** : sélectionner un provider réel pour la tranche verticale ; ne pas créer un provider factice. |

## 3. Contrats et surfaces transverses à réutiliser

| Contrat / surface | Ce qu'il couvre déjà | Ce qu'il ne faut pas lui faire porter |
|---|---|---|
| `Component` | Hooks coopératifs `initialize()`, `tick()`, `context()`, `finalize()` facultatif | Métier de spécialiste, registre de capacités ou cycle de vie d'un autre composant |
| `ComponentMeta` et `ComponentModelSpec` | Validation du modèle racine, propriétés typées et descripteurs | Création d'un second système de modèles ou exécution de code depuis INI |
| `ComponentTypeGraphSpec` | Graphe de types et références de types | Runtime de composants, proxies ou composition Scheduler |
| `ComponentProxy` / `ComponentProxyBase` | Identité runtime, accès cellulaire, transport et propriété des DataHandles | Appels métier directs ou store persistant |
| `ComponentHierarchy` | Parent unique, références valides, acyclicité, attributs hérités et budgets relatifs | Appartenance fonctionnelle implicite ou quotas OS non observés |
| Contrats CELL_MESSAGE | Opérations allowlistées, corrélation, requêtes/réponses | Admission Scheduler implicite pour chaque requête de service |
| Contrats visite laboratoire | Demande/résultat typés, visite, corrélation et reçus | Déclarer une sonde comme exécution réelle |
| Contrats SDF | Intake, interprétation, candidats, plans, Pareto, preuves et checkpoints | Autorité d'admission ou de dispatch |
| Contrats E5 | Rôle query/passage, profil et identité d'espace vectoriel | Génération LLM, validation scientifique ou mémoire partagée implicite |
| Contrats PostgreSQL/CAS | Autorité SQL, révisions, contenu, provenance et readback | Connexion DB-API exposée aux autres composants |
| Contrats Qdrant | Projection, rappel et références candidates | Autorité de contenu, permission ou état métier canonique |
| Contrats Git Exchange/Copilot | Artefacts, digests, filiation, orientation consultative | Remplacement du texte de la demande humaine ou acceptation humaine implicite |

## 4. Écart spécifique : modèle INI et runtime

Le compilateur `src/context/component_definition_compiler.py` et le chargement
central exposent les graphes de types et modèles compilés dans
`ApplicationConfiguration`. Le premier raccord runtime est maintenant réalisé
pour la famille des laboratoires configurés : la factory reçoit les mappings
compilés, construit les classes spécialisées par `ComponentMeta`, puis les
descripteurs typés sont installés à partir des objets `ComponentModelSpec` et
`ComponentTypeGraphSpec` exacts issus de `components.ini`. Les constantes
Python miroirs des modèles laboratoire/Gare ont été retirées. La spécialisation
Gare reste une classe marqueur de l'implémentation ; ses propriétés et son
modèle proviennent de la déclaration INI héritée, sans création d'un parent
runtime `component:gare`.

Le second raccord, publié dans cette tranche, couvre maintenant les
modèles SDF et Poubelle ainsi que leurs frontières cellulaires réelles. Un
graphe typé partagé est déclaré dans `components.ini`, avec les six
structures de contrat versionnées conservées pour GitExchange, SDF et
Poubelle. Quatre échanges sont actifs : requête d'intake GitExchange→Poubelle,
reçu Poubelle→GitExchange, invocation Poubelle→SDF et accusé SDF→Poubelle.
Les types du candidat direct GitExchange→SDF et de son accusé historique
restent déclarés pour compatibilité, mais ne sont plus utilisés dans le flux
actif. Les objets d'artefact, de contexte et d'Issue sont bornés comme JSON
récursif ; leurs règles métier restent appliquées par les producteurs et
consommateurs, sans duplication dans le compilateur.

Le modèle SDF est injecté dans la classe spécialisée construite au sein de la
composition Gare existante. Le modèle Poubelle est lié à son implémentation
standard lorsqu'elle est activée dans le bootstrap. Leurs contrats cellulaires
restent distincts et ne changent pas avec leur déclaration de modèle.

Le troisième raccord migre le modèle et le graphe de Git Exchange depuis
`git_exchange_component_models_0289.py` vers `components.ini`. Le bootstrap
conditionnel du Scheduler B fournit les spécifications compilées au binder.
Celui-ci construit une sous-classe de la classe métier Git Exchange avec
`ComponentMeta` et y associe le `ComponentModelSpec` et le
`ComponentTypeGraphSpec` compilés ; il ne crée ni instance, ni proxy, ni
relation de dépendance entre composants. Le Scheduler B instancie ensuite
cette sous-classe. Les trois propriétés immuables `repository`, `branch` et
`interval_seconds`, leurs types versionnés, les capacités et la provenance
conservent les définitions observées dans le modèle Python d'origine. Le
graphe Git Exchange reste distinct du graphe JSON utilisé par SDF/Poubelle.

La frontière cellulaire active est désormais GitExchange→Poubelle→SDF :
GitExchange adresse à Poubelle la requête d'intake typée, Poubelle répond par
son reçu corrélé après readback et transmet ensuite l'invocation au SDF.
L'ancien candidat GitExchange→SDF et le relais SDF→Poubelle sont historiques,
pas des arêtes actives. Ce raccord ne crée ni composant ni autorité runtime.
Le modèle E5 reste indépendant.

Ces migrations ne prouvent pas le parcours scientifique SDF complet,
l'exécution de consultations, une admission Scheduler ou un provider de
laboratoire. Les validations ciblées restent à exécuter localement.

La suite s'appuie sur le raccord réalisé, sans second système de modèles :

1. Inventorier les modèles/types/propriétés/contrats restant présents dans les
   classes et contrats Python, sans créer de doublons INI.
2. Déclarer les références et spécialisations réellement stabilisées dans
   `components.ini`, en préservant ses consommateurs actuels.
3. Étendre le compilateur uniquement aux champs contractuels manquants et aux
   validations démontrées nécessaires.
4. Fournir les spécifications compilées aux classes/factories via la
   configuration centrale ; ce passage est raccordé aux laboratoires
   configurés, au SDF, à Poubelle et à Git Exchange, sans lecture d'INI par
   les composants.
5. Faire consommer ces spécifications par `ComponentMeta` et les descripteurs
   typés ; les modèles des laboratoires, du SDF, de Poubelle et de Git Exchange
   utilisent les objets compilés exacts. Continuer seulement pour une autre
   famille après inventaire de ses contrats.
6. Maintenir les tests positifs/négatifs du compilateur et les tests de chemin
   runtime ; leur validation locale reste en attente.

Ne pas placer dans INI de fonctions, imports, callbacks, objets Python,
instances, proxies, connexions, tâches Scheduler, secrets ou logique métier.
Les modèles déclaratifs décrivent les contrats ; ils ne fabriquent pas des
capacités qui n'existent pas dans le code.

## 5. Questions de conception fermées et points restant à prouver

| Point | État actuel | Règle de traitement |
|---|---|---|
| Gare comme parent runtime | Le regroupement `SpecialistGareComposition` existe, mais les entrées retournées ont un parent `None`. Aucune identité runtime canonique `component:gare` n'est établie par les sources examinées. | Conserver l'appartenance fonctionnelle SDF→Gare. Ne pas créer un parent `ComponentPlacement` fictif. Confirmer l'identité runtime Gare avant de modifier la hiérarchie. |
| E5 comme enfant du spécialiste | La référence E5 est configurée et liée au SDF ; l'arbre runtime complet et les placements sont à vérifier. | Conserver un composant E5 dédié par spécialiste et sa mémoire/profil isolés. N'inférer le parent hiérarchique que depuis une composition explicite. |
| Relay/Kiosk/Metro Opera/Bibliothèque | Leurs contrats/factories ne sont pas visibles dans les surfaces runtime auditées. | Retrouver les définitions historiques et l'état de code avant d'ajouter quoi que ce soit. |
| Catalogue des laboratoires | Déclarations disponibles ; exécution concrète non prouvée pour la première tranche. | Auditer providers, versions, E/S, prérequis, cycle de vie, idempotence et preuve de fin. |
| Déclarations INI | Compilation centrale présente ; modèles consommés par les laboratoires configurés, le SDF, Poubelle et Git Exchange via `ComponentMeta`. | Poursuivre l'inventaire et la migration des familles restantes séparément, sans deuxième système de modèles ni extrapolation de capacité. |
| Composition et admission | Composition Gare/SDF d'un côté, admission/dispatch Scheduler B de l'autre. | Ne pas confondre composition, enregistrement runtime, découverte, permission d'appel et admission de tâche. |

## 6. Ordre de travail résultant

1. **Fermer la cartographie source** des contrats/factories de Relay, Kiosk,
   Metro Opera et Bibliothèque ; aucune implémentation ne sera inventée si
   elles ne sont pas retrouvées.
2. **Formaliser la composition Gare** en distinguant explicitement
   l'appartenance métier du SDF, les pairs standards, les composants enfants
   dédiés (dont E5), les relations d'accès et les placements runtime.
3. **Compléter l'inventaire des modèles** pour E5, composants Love,
   PostgreSQL et Qdrant à partir des contrats réellement existants ; les modèles
   des laboratoires, du SDF, de Poubelle et de Git Exchange sont déclarés.
4. **Étendre le raccord des modèles compilés** à `ComponentMeta` et aux
   factories existantes, famille par famille, après inventaire de leurs contrats.
   Les quatre ensembles de modèles déjà raccordés restent soumis à la validation
   locale ciblée de cette tranche.
5. **Reprendre le parcours vertical SDF** : intake vérifié, cadrage LLM/E5,
   consultations réellement disponibles, plans et graphe projetés,
   admission Scheduler B, visite réelle, livrable durable et reprise.
6. Étendre les autres composants/laboratoires seulement après preuve du
   parcours minimum, conformément à la roadmap.

## 7. Critères d'acceptation de cette cartographie

- Chaque ligne identifie une nature (spécialiste, composant runtime, composition,
  provider, service d'autorité ou contrat) sans les confondre.
- Chaque capacité renvoie à un contrat et à un propriétaire identifiables.
- Aucune appartenance métier n'est transformée implicitement en parent runtime.
- Aucune déclaration INI n'est annoncée comme capacité exécutée.
- Aucun composant autonome, Gateway, Registry, EventBus, Scheduler, store ou
  manager parallèle n'est introduit.
- Les états « absent », « partiel » et « prouvé » restent distincts.
- Les tests et validations d'installation sont déclarés uniquement s'ils ont
  effectivement été exécutés.
