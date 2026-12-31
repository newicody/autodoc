# Modèles de composants et factorisation par familles

## Objectif

Réduire le nombre d'objets intermédiaires, les conversions et les sérialisations répétées, afin de simplifier le développement de MissiPy. La factorisation se fait **par proximité réelle de responsabilités**, jamais en imposant une classe ou un objet universel à tous les composants.

Cette analyse est une photographie du code de la branche `docs/unification-027x`. Les familles proposées sont des regroupements de travail, pas une nouvelle hiérarchie d'héritage ni des composants supplémentaires.

## Frontières communes déjà présentes

Le socle partagé existe déjà :

- `contracts.Component` définit le contrat métier minimal : `initialize()`, `tick()`, `context()`, avec `finalize()` facultatif.
- `runtime.ComponentProxyBase` porte la frontière commune du noyau : identité, état, inbox CELL_MESSAGE, exécution, instrumentation et propriété des blocs reçus/émis.
- `runtime.ComponentProxy` complète cette frontière avec le cycle de vie, les événements, les réponses et l'observation. Il ne faut pas créer un second proxy ou déplacer la logique métier dans celui-ci.
- `ComponentCellAccess` et `ComponentDataBlockAccess` exposent aux composants les requêtes cellulaires corrélées, l'émission d'événements via le Scheduler et les opérations sur les blocs. L'observation passive est proposée séparément et de manière restreinte ; elle ne constitue jamais une voie de commande. Le binding est effectué par le proxy quand le composant expose les hooks correspondants.
- `Event`, `CellMessageResponse` et `DataHandle` définissent déjà l'enveloppe, la réponse et la référence aux données externes. Le corps JSON CELL_MESSAGE est transporté dans un bloc memfd ; les blocs métier sont séparés et référencés par DataHandle.

**Conséquence :** la factorisation prioritaire porte sur les contrats métier et les conventions répétées à l'intérieur des familles, pas sur une nouvelle couche de transport, de sérialisation ou de gestion du cycle de vie.

## Inventaire des familles observées

### 1. Intégrations et adaptateurs de systèmes externes

Exemples actuels : `GitExchangeComponent`, ses watcher/processor/reconciler, et `LocalProcessComponent`.

Traits observés :
- configuration d'un système externe et de ses périmètres ;
- boucle coopérative périodique pour l'intégration ;
- requêtes métier typées et allowlistées ;
- corrélation des opérations, reprise/idempotence et reçus ;
- capture bornée des résultats d'exécution externe.

Différences à préserver :
- GitExchange possède la surveillance du dépôt d'échange, les artefacts Git de contexte et les publishers `server_context`/orientation.
- Poubelle (`component:poubelle`) possède les opérations GitHub d'intake : résolution de filiation Issue, lectures REST/GraphQL, collecte/validation des demandes et intégration ProjectV2 de suivi, plus persistance/readback PostgreSQL/CAS.
- LocalProcess possède les processus OS, les limites de sortie, les timeouts, l'annulation et le nettoyage ; Poubelle et GitExchange l'appellent par CELL_MESSAGE et ne lancent pas eux-mêmes de processus.
- Le composant intégration ne devient pas un lanceur générique ; le composant processus ne devient pas un publisher Git métier.

### Composition métier de Gare et composants runtime du flux Git

Gare est le laboratoire auquel appartient le spécialiste SDF. Le SDF, Gare,
Poubelle et Git Exchange conservent néanmoins des identités runtime et des
responsabilités distinctes : lorsqu'ils sont déployés comme composants, chacun
est enregistré par Scheduler B derrière son propre `ComponentProxy`. Cette
séparation technique n'annule pas la relation métier SDF-spécialiste de Gare.
Aucun de ces composants ne crée, ne possède ou ne contrôle le cycle de vie
runtime d'un autre. La dataclass historique `SpecialistGare` regroupe
temporairement certaines instances dans la fabrique ; elle ne représente ni
le laboratoire Gare ni la relation de spécialisation métier du SDF.

Git Exchange surveille les artefacts du dépôt d'échange, vérifie leur provenance
et transmet un candidat au SDF. Le SDF décide de déclencher l'intake et adresse
à Poubelle une demande avec les références, digests et paramètres. Poubelle
porte les opérations GitHub d'intake et retourne un reçu corrélé. Le chemin
actuellement raccordé est `Git Exchange → SDF → Poubelle`, exclusivement via
`request_cell()`/CELL_MESSAGE sur l'EventBus canonique.

Une réponse Poubelle `approval_state=proposed` est un état de suivi de la proposition, jamais une barrière d'approbation. Après acceptation de l'intake et vérification des readbacks exacts, l'orientation Copilot v2 vérifiée déclenche automatiquement l'analyse scientifique initiale du SDF ; aucune approbation humaine explicite n'est requise à cette étape. Une orientation `legacy_server_plan` ne déclenche pas cette analyse. Cette analyse initiale ne réalise ni admission ni lancement de graphe : Scheduler B conserve l'autorité exclusive sur l'admission et l'exécution.

### 2. Autorités de données et services d'infrastructure

Exemple observé : `LovePostgreSqlAuthorityComponent`. Les adaptateurs Qdrant et OpenVINO/E5 existent aussi, mais leur présence ne prouve pas encore une composition cellulaire complète dans Scheduler B.

Traits communs possibles :
- opérations cellulaires allowlistées ;
- validation de l'enveloppe et des références ;
- accès à un service externe possédé par le composant ;
- retour de références/résultats typés, avec DataHandle pour les contenus lourds ;
- compteurs et état opérationnel.

Différences à préserver :
- PostgreSQL possède les transactions et l'autorité canonique.
- Qdrant exécute le rappel/projection vectoriels et reste reconstructible.
- OpenVINO/E5 exécute l'inférence/embedding avec des profils et espaces vectoriels versionnés.
Ces responsabilités ne sont pas interchangeables et ne doivent pas être fusionnées dans un composant « data service » générique.

### 3. Spécialistes

Le SDF est le spécialiste de Gare. Il porte une mission scientifique et une
identité propres au sein du laboratoire ; il ne constitue pas un laboratoire
supplémentaire ni un spécialiste extérieur à Gare. Son implémentation runtime
est un composant standard distinct de l'implémentation runtime du laboratoire,
avec son propre `ComponentProxy` lorsque les deux sont déployés comme
composants.

Traits du spécialiste SDF :
- identité et mission scientifiques propres, dans la composition métier de Gare ;
- réception de demandes typées par CELL_MESSAGE ;
- accès aux blocs de données via DataHandle ;
- raisonnement, orchestration des capacités et interprétation des résultats.

Les exécutants Love exposent leurs capacités et leur relation au spécialiste
SDF. Ils conservent leurs contrats d'entrée/sortie et leurs moteurs métier
internes ; ils ne définissent pas, par cette seule relation, une mission
scientifique autonome ni une stratégie propre.

La classe Python `SDFResearchSpecialist` porte l'algorithme métier d'analyse ;
`SDFResearchSpecialistComponent` porte l'intégration au runtime Component.
Aucune de ces deux classes n'est une métaclasse.

### 4. Laboratoires et exécuteurs scientifiques

Exemple observé : `ConfiguredLaboratoryComponent`.

Traits communs possibles :
- déclaration de capacités, versions, prérequis, limites et disponibilité ;
- distinction entre probe, backend configuré et exécution réelle ;
- commande cellulaire, résultat typé et artefacts référencés ;
- corrélation avec tâche/tentative et capture des sorties.

Différences à préserver : chaque laboratoire possède son backend, ses paramètres, ses contraintes, ses unités et ses critères scientifiques. Les sondes de disponibilité ne sont pas des résultats scientifiques.

### 5. Collecteurs et observateurs

Exemples observés : `KernelTelemetry`, `LinuxHardwareCollector`, composants d'observation et Cell Lens.

Traits communs possibles :
- collecte passive ou à la demande ;
- observations horodatées, provenance, source et fraîcheur ;
- agrégation et bornage avant publication ;
- aucune autorité d'admission ou d'exécution.

Différences à préserver : métriques matérielles, événements de cycle de vie OS, observations cellulaires et projections visuelles n'ont ni la même sémantique ni la même granularité.

## Constat sur les objets et sérialisations

Les contrats actuels utilisent plusieurs formes explicites : `CellState.to_json_dict()`, `DataHandle.to_mapping()`, `LocalProcessRequest.to_mapping()/from_mapping()`, enveloppes `Event` et réponses `CellMessageResponse`, ainsi que des mappings de reçus métier. Elles ne sont pas toutes redondantes : chacune protège une frontière ou une sémantique particulière.

Points à surveiller :
- certains composants reconstruisent des mappings de contexte et de reçus avec des champs qui leur sont propres ; ne pas les fusionner sans preuve de sémantique identique ;
- les enveloppes CELL_MESSAGE et DataHandle sont déjà sérialisées au niveau du proxy ; un composant ne doit pas sérialiser une seconde fois le corps JSON ou y recopier les octets ;
- les adaptateurs E5/Qdrant exposent des objets de résultat propres à leurs contrats ; conserver la séparation entre vecteur, référence SQL et résultat de rappel ;
- les contrats de demande GitHub et LocalProcess vont évoluer en 5.2. Leur forme actuelle ne doit donc pas servir de modèle définitif aux autres familles.

## Anticipation obligatoire de l'étape 5.2

Le code actuel montre une frontière encore en transition :

- `GitExchangeComponent` ne reçoit plus et ne transmet plus de `run_process`. La composition OpenRC fournit les callbacks cellulaires vers `component:local-process` ; watcher, processor et reconciler n'ont aucun runner implicite.
- Une requête cellulaire vers `LocalProcessComponent` existe déjà pour certaines opérations, avec contrôle du parent, métadonnées d'exécution, corrélation et timeout.
- `LocalProcessRequest` est un contrat unique discriminé par `operation`, mais contient actuellement des champs communs et des champs spécifiques (GraphQL, endpoint REST, numéro/body d'Issue), avec une forme de mapping qui expose aussi des champs nuls.
- `LocalProcessComponent` construit une commande autorisée, borne stdout/stderr, applique timeout/annulation et nettoie le processus. Le stderr est actuellement lu mais pas conservé dans le résultat métier ; les réponses sont des mappings plutôt qu'un contrat de résultat versionné dédié.
- Les opérations `github.server_context.publish` et `github.copilot_orientation.publish` sont maintenant dédiées et cellulaires. La première englobe déjà la création/réutilisation idempotente de l'Issue résultat et la publication de l'artefact `server_context` ; il ne faut pas créer une opération `server_issue` séparée.
- Le rôle v1 `server_response` relève du protocole historique `copilot_initial → server_response → copilot_refined`. Le workflow GitHub Actions de refinement le consomme depuis Git ; il ne constitue pas un publisher du chemin runtime Scheduler B v2.
- Les chemins de fallback des objets de bas niveau exigent maintenant un runner explicitement fourni ; ils échouent fermés s'il manque à la fois le callback cellulaire et ce runner. Ils restent utilisables par les tests/constructions isolées, mais ne sont pas activés par la composition OpenRC. La prochaine unité 5.2 traite la persistance/réhydratation SQL des demandes complètes.

En conséquence, **ne pas figer maintenant un contrat universel de processus ni factoriser les publishers GitExchange autour de l'ancien `LocalProcessRequest`**. La 5.1 fixe les frontières et les invariants. La 5.2 fera évoluer les contrats de commande/résultat au fil des opérations métier réellement migrées, puis la factorisation éventuelle sera revue sur cette forme stabilisée.

Candidats à examiner en 5.2, sans décision anticipée :
- un petit noyau commun pour corrélation, statut, code de retour, durées et limites de sortie, si les opérations partagent réellement ces champs ;
- des données spécifiques par opération, sans champs inutilisés ou nuls dans chaque sérialisation ;
- un reçu métier GitExchange distinct du résultat d'exécution LocalProcess, reliés par une corrélation ;
- compatibilité de lecture v1 si elle est encore nécessaire, sans maintenir une double représentation à chaque étape interne.

## Résultat de la revue 5.1-b — aucun noyau de composant supplémentaire justifié à ce stade

La comparaison du code réel confirme que les frontières techniques communes sont déjà centralisées dans `ComponentProxyBase`, `ComponentProxy`, `ComponentCellAccess` et `ComponentDataBlockAccess`. Les composants examinés implémentent ensuite des responsabilités suffisamment différentes pour que leur ajouter une classe mère par famille ne réduise pas réellement le nombre d'objets ou de conversions.

Constats vérifiés :

- Les composants Love concept/affect et dynamiques relationnelles sont des exécutants cellulaires de capacités appartenant au SDF ; ils ne constituent pas des spécialistes autonomes dans le Registry.
- Les deux moteurs Love partagent quelques utilitaires textuels, mais pas les invariants d'évidence : identifiants, normalisation, détection lexicale et références de findings diffèrent. Les fusionner sous une fonction commune sans stratégie explicite changerait les résultats scientifiques.
- `ConfiguredLaboratoryComponent` est un composant déclaratif de capacités/probes, pas un exécuteur. Le rapprocher d'un spécialiste ou d'un futur laboratoire exécuteur serait une confusion de responsabilités.
- `KernelTelemetry` et `LinuxHardwareCollector` sont tous deux des collecteurs, mais leurs événements, granularités, politiques de rétention, accusés de réception et demandes ne sont pas interchangeables.
- `LovePostgreSqlAuthorityComponent` possède une frontière d'autorité transactionnelle spécifique. Les adaptateurs Qdrant et OpenVINO/E5 ne justifient pas un composant d'infrastructure générique ; leur composition cellulaire réelle doit d'abord être vérifiée.

Décision : **ne pas créer de classe de base par famille, de DTO universel, ni de helper textuel commun sur la seule base de ces ressemblances.** La factorisation qui serait la plus visible aujourd'hui serait essentiellement cosmétique et risquerait de masquer les différences métier. Ce résultat négatif est une décision de conception, pas une étape de factorisation prétendument réalisée.

La prochaine preuve utile doit venir de la composition et du raccordement du second exécutant de capacité Love, ou d'un second composant d'autorité/exécution réellement raccordé. On pourra alors comparer les mêmes frontières de commande, résultat, état et transport et mesurer les objets/conversions évités. Les utilitaires textuels resteront spécifiques tant que leurs règles scientifiques diffèrent.

## Audit initial 5.2 — publishers encore directs et première tranche

L'inspection du code de la branche confirme les chemins suivants :

- `GitExchangeComponent` ne transmet aucun runner de processus. Les appels GitHub runtime utilisent les callbacks cellulaires ; les chemins isolés exigent un runner explicite.
- Les lectures GraphQL, les lectures REST et la mise à jour du corps d'une Issue utilisent déjà `ComponentCellAccess.request_cell()` vers `component:local-process` dans la composition GitExchange.
- Le watcher utilise le callback REST cellulaire dans cette composition ; son fallback `gh` direct reste utile aux constructions isolées/tests, mais ne doit pas être le chemin runtime composé.
- `GitExchangeServerProcessor._process_initial_artifact()` délègue `server_context` à `github.server_context.publish` par callback cellulaire ; son fallback direct exige un runner explicitement injecté dans une construction isolée.
- `GitExchangeServerProcessor.on_orientation_candidate()` délègue l'orientation à `github.copilot_orientation.publish` par callback cellulaire ; son fallback direct exige lui aussi un runner explicite.
- Le publisher server_context vérifie la filiation GitHub, crée ou retrouve idempotemment l'Issue résultat, vérifie son rattachement direct à la racine, construit la preuve de filiation et publie l'artefact v2 append-only. Ces règles restent métier GitExchange ; LocalProcess ne doit être que le propriétaire de l'exécution bornée.
- Le publisher orientation recharge le server_context exact, vérifie les références et la filiation puis publie l'orientation canonique. Il doit rester une opération distincte, après server_context.

### Première tranche 5.2 — server_context raccordé à LocalProcess

La commande `github.server_context.publish` est maintenant un contrat LocalProcess dédié. Elle transporte l'Issue, le cycle, la branche, l'enveloppe initiale et les instantanés ; elle ne permet pas de choisir un exécutable, un chemin ou des arguments arbitraires. Le composant LocalProcess écrit les deux entrées JSON dans un répertoire temporaire privé, lance le publisher existant avec l'interpréteur Python courant, borne les sorties et nettoie le répertoire à la fin du cycle du processus.

Dans la composition GitExchange, `GitExchangeServerProcessor` délègue désormais cette publication via le callback cellulaire vers `component:local-process`. Le publisher conserve la validation d'identité de l'artefact initial, la résolution de filiation, l'idempotence de l'Issue résultat, la preuve de parenté, la validation de l'artefact v2 et la publication append-only. GitExchange valide le reçu métier structuré avant de signaler la réussite. Le lancement direct reste uniquement comme fallback explicite de construction isolée ; il n'est pas choisi par la composition OpenRC, qui injecte le callback cellulaire et ne fournit aucun runner.

Le résultat du processus conserve désormais stdout/stderr bornés avec le reçu JSON, séparément des événements de cycle de vie GitExchange. Le contrat d'entrée est plafonné à 1 Mio ; ce plafond est une protection fail-closed, pas un remplacement du transport DataHandle/memfd pour les charges plus volumineuses. Les transferts de données de grande taille restent à traiter avec les mécanismes cellulaires existants.

Cette tranche a depuis été complétée par la migration de l'orientation Copilot. Les fallbacks isolés restent explicites ; les tests ciblés ont passé, mais une lecture réelle GitHub reste nécessaire.

### Deuxième tranche 5.2 — orientation Copilot raccordée à LocalProcess

La publication de l'orientation possède désormais sa propre opération allowlistée
`github.copilot_orientation.publish`. GitExchange transmet le candidat validé
et la branche configurée par CELL_MESSAGE à son composant enfant LocalProcess.
Celui-ci écrit le candidat dans un répertoire temporaire privé et lance le
publisher existant avec le dépôt configuré ; aucun chemin, exécutable ou argv
n'est fourni par l'appelant.

Le publisher conserve la vérification du digest et de l'identité du
`server_context` exact, la relecture GitHub, la preuve de filiation Issue et la
publication canonique append-only. Le reçu
`missipy.github.copilot_orientation_publication.v1` est vérifié par
GitExchange. Le résultat d'exécution LocalProcess reste distinct de ce reçu
métier. Le fallback direct demeure pour les constructions isolées/tests ; la
composition GitExchange utilise le callback cellulaire.

La tranche ne vaut pas encore validation réelle sur GitHub : restent les tests
locaux et le readback de publication. Les publishers v2 réellement utilisés
sont désormais identifiés et migrés ; le rôle v1 `server_response` reste
externe au runtime Scheduler B. Le contrat borne l'entrée à 1 Mio ; les données
plus volumineuses devront utiliser les DataHandle/memfd existants plutôt que
grossir l'enveloppe.

### Résultat de l'audit des rôles de publication — 16 décembre 2026

Le chemin v2 réellement composé ne contient pas trois publishers indépendants. `github.server_context.publish` exécute `publish_git_exchange_server_issue.py`, qui crée ou retrouve l'Issue résultat puis publie l'artefact `server_context` append-only ; les deux effets sont couverts par la même opération LocalProcess et par son reçu métier. `github.copilot_orientation.publish` vérifie le candidat externe et publie l'artefact canonique d'orientation.

`publish_git_exchange_server_response.py` construit un artefact v1 `server_response`. Ce rôle est conservé pour les anciens cycles. Le workflow `autodoc-copilot-refinement.yml` consomme cet artefact déjà publié, produit `copilot_refined` et le publie depuis GitHub Actions. Le watcher du runtime v2 n'appelle pas ce publisher. Aucune opération LocalProcess `server_response` ou `server_issue` supplémentaire n'est donc justifiée par le parcours courant.

Les deux opérations v2 ont passé Ruff et 66 tests ciblés ; cela ne constitue pas un readback réel sur le dépôt GitHub configuré. Le retrait de `run_process` de la composition installée est réalisé : les fallbacks sont explicites et échouent fermés sans runner. Le reliquat de 5.2 est la persistance/réhydratation SQL des demandes métier complètes et les readbacks GitHub réels.

### Ordre de migration retenu

1. **server_context** : ajouter une commande LocalProcess explicitement typée pour exécuter le publisher existant avec son entrée initiale et ses instantanés ; retourner son reçu JSON validé. GitExchange garde collecte, validation métier, événements de cycle de vie et interprétation du reçu. LocalProcess garde allowlist, lancement, timeout, annulation, limites stdout/stderr et nettoyage.
2. **orientation Copilot** : opération dédiée après stabilisation du premier chemin ; ne pas fusionner les deux publishers dans une commande générique « run script ».
3. Vérifier les readbacks GitHub réels des publications `server_context` et `copilot_orientation`, y compris l'idempotence et la filiation après écriture.
4. Persister et réhydrater les demandes, études et tâches spécialistes complètes par l'autorité PostgreSQL existante, avec provenance et pièces jointes.

La commande de publication doit porter uniquement les données métier validées nécessaires au publisher. Elle ne reçoit ni exécutable, ni chemin, ni argv, ni méthode HTTP, ni URL arbitraire du demandeur. Le résultat LocalProcess (code, sorties bornées, durée, timeout/annulation) reste distinct du reçu métier du publisher (Issue, artefact, digest, filiation et statut idempotent). Le stderr doit être conservé de façon bornée dans le résultat d'exécution plutôt que silencieusement écarté.

La publication `server_context` et l'orientation Copilot sont migrées ; le
runner direct a été retiré de la composition GitExchange installée. Le travail
de persistance des demandes a commencé par deux codecs de réhydratation
strictement validés : `LoveStudyRequest.from_mapping()` et
`specialist_task_request_from_mapping()`. Le second réutilise le validateur
canonique de plan, reconstruit les références d'artefacts et le binding
d'exécution, et refuse les indicateurs qui attribueraient une autorité de
planification au spécialiste. Ces codecs ne sont pas eux-mêmes une persistance. Une première primitive dédiée est maintenant présente dans `github_research_love_intake_persistence_0287.py` : elle construit un bundle immuable réunissant étude, tâche, visite et provenance, retire le corps source des métadonnées JSON, et référence ce corps par un artefact CAS séparé. La persistance passe par `PostgreSqlCellClient` et `context.artifact.put` avec DataHandle/memfd, puis `context.object.put` et `context.revision.put`; le parent accepté, les collisions et le readback sont contrôlés, y compris une relecture des octets CAS par flux avec vérification du digest et de la taille et libération du handle. Le codec de réhydratation réinjecte le texte source après récupération autorisée.

Le stockage des artefacts lourds est déjà disponible et raccordé :
`context.artifact.put` reçoit un bloc memfd, vérifie le schéma, le digest et la
taille, écrit les octets dans `ContextArtifactContentStore` (CAS local adressé
par digest), puis enregistre le `ContextArtifactDescriptor` dans PostgreSQL.
`context.artifact.get` relit le CAS et restitue les octets dans un second bloc
memfd ; `PostgreSqlCellClient` vérifie la cohérence du descripteur et du handle.
Le test d'intégration PostgreSQL réel de cette chaîne est documenté dans la
roadmap. Le travail d'intake doit donc réutiliser ce chemin, pas créer un
stockage parallèle : il reste à produire les handles d'entrée depuis le
composant demandeur autorisé, à persister les contrats et la provenance, puis à
réhydrater les contenus avant dispatch.

### Intake durable — première primitive cellulaire

Le module `github_research_love_intake_persistence_0287.py` ne possède ni connexion SQL ni stockage. Il consomme un `DataHandle` préparé par le composant demandeur autorisé et réutilise le client cellulaire PostgreSQL. L'ordre est volontaire : contrôle du parent et des collisions, transfert du corps par `context.artifact.put` (CAS existant), écriture de l'objet d'intake, écriture de la révision en dernier, puis readback des trois références. Les références sont déterministes à partir du work package ; un rejeu identique est accepté et un contenu divergent sous la même identité est refusé. L'intake porte explicitement `proposal_only=true` et `execution_authorized=false`.

Cette primitive est un incrément de contrat/persistance, pas encore un chemin runtime complet : le producteur GitExchange doit la construire avec un handle memfd réel, puis le demandeur doit relire l'objet et l'artefact (`context.artifact.get`), reconstruire les contrats et envoyer le message au spécialiste par CELL_MESSAGE. Les tests du module doivent être exécutés dans l'environnement local avant de considérer cette tranche validée.

### Revue des compositions déjà présentes

Le dépôt contient déjà une composition `externally-managed` avec dix handlers, un cycle Scheduler borné, un store de continuation PostgreSQL et les providers métier. La correction runtime du 16 décembre supprime le second noyau : le CLI Love construit Scheduler B par `build_autonomous_scheduler()` et le transmet à la fabrique ; la fondation réutilise ce Scheduler, son Dispatcher/EventBus et sa Registry, puis y enregistre l'autorité PostgreSQL à travers le ComponentProxy existant. `_build_scheduler_stack()` a été supprimé. La fondation échoue si B est déjà démarré ou si une autorité PostgreSQL du même nom est déjà enregistrée. Cette preuve concerne uniquement l'identité du noyau et l'enregistrement du composant PostgreSQL. Le cycle borné reste déclenché par la boucle du service Love, distincte de `Scheduler.run()` ; les transactions/continuation/claim restent des ports DB-API directement injectés. Les adaptateurs E5 et Qdrant et les tests de projection/rappel/réhydratation SQL existent, mais ne prouvent pas que ces opérations sont déjà des composants cellulaires enregistrés dans B. Aucun module de composant dédié identifiable par nom pour Qdrant ou OpenVINO/E5 n'a été vérifié ; ne pas en créer avant d'avoir examiné les compositions génériques et les contrats existants. La présence des handlers/adaptateurs ne prouve ni que la fabrique r16-r63 est configurée, ni que les spécialistes sont enregistrés comme composants autonomes, ni que les solveurs de laboratoire sont opérationnels.

### Cartographie réelle des dix handlers Love — audit du 16 décembre 2026

Les « dix handlers » sont les dix classes concrètes de `SchedulerHandler` assemblées par `build_github_research_love_full_grouped_scheduler_bootstrap()`. Ce sont des étapes métier du cycle Love, pas dix composants MissiPy ni dix spécialistes :

1. `prepare-first-visit` — `GitHubResearchLovePrepareFirstVisitHandler` : construit la surface typée de la première visite, sans la soumettre.
2. `execute-first-specialist` — `GitHubResearchLoveExecuteFirstSpecialistHandler` : délègue à `dispatch_first_love_visit_from_github_research()`.
3. `execute-second-specialist` — `GitHubResearchLoveExecuteSecondSpecialistHandler` : délègue à `dispatch_second_love_visit_from_first_analysis()`.
4. `persist-project-two-analyses` — `GitHubResearchLovePersistProjectPairHandler` : persiste les deux analyses puis demande leurs deux projections.
5. `recall-two-analyses` — `GitHubResearchLoveRecallTwoAnalysesHandler` : effectue le rappel hybride des deux analyses attendues.
6. `synthesize-liaison` — `GitHubResearchLoveSynthesizeLiaisonHandler` : calcule la synthèse locale des convergences, contradictions et incertitudes.
7. `build-final-deliverable` — `GitHubResearchLoveBuildFinalDeliverableHandler` : construit et persiste le livrable final local.
8. `prepare-publication` — `GitHubResearchLovePreparePublicationHandler` : construit le plan de publication, sans mutation distante.
9. `publish-remote` — `GitHubResearchLovePublishRemoteAndCloseHandler` : exécute la publication distante contrôlée puis demande la preuve SQL de clôture.
10. `close-cycle` — `GitHubResearchLoveVerifyClosedCycleHandler` : relit et vérifie la clôture durable.

Le bootstrap les enregistre dans un `SchedulerHandlerCatalog` et une `ExplicitSchedulerHandlerFactory`. Il ne les enregistre pas dans le `Dispatcher` du Scheduler B et ne les transforme pas en composants. La composition OpenRC les transmet à un `step_runner_builder` externe ; le point d'entrée qui les ferait exécuter par le cycle canonique B reste donc à démontrer.

Les quatre providers injectés sont des fournisseurs d'entrées métier, pas des composants ni des couches de transport :
- `first_visit_input_provider` : charge work package, intake, dispatch et runtime ports pour préparer la première visite ;
- `grouped_input_provider` : charge les commandes des deux visites et les entrées de persistance/projection ;
- `downstream_input_provider` : charge les commandes de rappel, synthèse et livrable final ;
- `publication_input_provider` : charge le plan de publication, l'autorisation et le résultat de clôture.

L'audit des corps de handlers révèle les frontières actuelles, à ne pas confondre avec la cible cellulaire :
- les deux handlers d'exécution spécialiste appellent des fonctions de dispatch qui enregistrent/réutilisent directement un handler de visite dans le `Dispatcher`, construisent un `GitHubResearchLoveRuntimeResolver` en mémoire et soumettent la visite au Scheduler porté par `ImportedActionsRuntimePorts`. Ce n'est pas encore un message CELL_MESSAGE adressé aux deux composants spécialistes autonomes ; la première visite conserve en outre l'injection transitoire des contrats étude/tâche en mémoire ;
- la persistance des deux analyses utilise bien `PostgreSqlCellClient` et `persist_github_research_love_analyses_cellular()`. En revanche, la projection qui suit appelle directement les ports historiques d'autorité/projection, lesquels exécutent E5 et Qdrant dans ce chemin ;
- le rappel hybride appelle directement `ports.embedder`, `ports.executor` et `ports.authority_store` ;
- la synthèse de liaison est un calcul local pur ;
- le livrable final et la preuve de clôture utilisent encore directement les méthodes de l'`authority_store` historique ;
- la publication distante reçoit encore des ports Issue et ProjectV2 et les appelle directement. Leur éventuelle délégation à LocalProcess doit être vérifiée dans la fabrique concrète, pas déduite du nom du handler.

Conclusion de cette tranche : conserver les dix handlers et les quatre providers comme logique métier existante, mais ne pas ajouter de couche de « raccordement » générique. Il faut remplacer uniquement les accès inter-composants directs identifiés par les contrats CELL_MESSAGE existants, réutiliser `PostgreSqlCellClient` pour SQL et les mécanismes `ComponentCellAccess`/`DataHandle`/memfd pour les données. Les calculs locaux purs restent dans les handlers. Aucun handler ne devient un composant par défaut.

### Règles de composition après correction r16-r57 à r16-r60

Le conflit historique entre r16-r58 et r16-r59 est maintenant résolu dans le code et les règles : le lanceur Love reçoit/build le Scheduler B via `build_autonomous_scheduler()`, puis l'injecte dans la fondation. La fondation vérifie l'identité du Dispatcher et de l'EventBus, puis enregistre PostgreSQL dans la Registry de B via le ComponentProxy existant. Elle ne construit plus de Scheduler, queue, Dispatcher, EventBus ni Registry. Cette correction règle seulement la propriété du noyau ; les ports DB-API directs et les adaptateurs E5/Qdrant restent à intégrer dans le chemin cellulaire.

## Décisions de factorisation réconciliées avec le modèle génératif

Le contrat cible est désormais défini dans
doc/architecture/GENERATIVE_COMPONENT_CONTRACT.md. Les décisions antérieures
ci-dessous sont remplacées pour la génération des modèles de classes :

1. Garder Component comme contrat universel runtime et ComponentProxyBase comme frontière technique commune.
2. Autoriser une hiérarchie métaclassique contrôlée : amorçage, ComponentMeta, archétypes, spécialisations et classes concrètes.
3. Créer une métaclasse spécialisée uniquement lorsqu'elle encode des invariants, des propriétés, des validations ou des comportements de classe réellement partagés.
4. Composer les préoccupations transversales par des facettes déclaratives ; ne pas introduire d'héritage multiple de métaclasses.
5. Garder séparés l'héritage des modèles de classes et le placement hiérarchique des instances runtime.
6. Déclarer les propriétés étendues par des descripteurs typés et des politiques d'héritage explicites ; ne jamais hériter implicitement identité, état runtime ou autorisations élargies.
7. Conserver ComponentCellAccess, ComponentDataBlockAccess, ComponentProxy, EventBus, DataHandle/memfd, Registry et Scheduler B comme socle runtime unique.
8. La génération de classes n'instancie aucun proxy, ne crée aucune admission et ne confère aucune permission.
9. Mesurer les objets, conversions, validations, duplications et lignes de logique évités par la génération ; ne factoriser aucune responsabilité métier de sémantique différente.
10. Conserver schémas, provenance, corrélation, permissions, idempotence, validation et compatibilité utile.

La recommandation antérieure de ne pas créer de familles génériques était fondée
sur l'audit de composants dont les invariants communs n'étaient pas encore
suffisamment établis. Elle ne s'applique plus à la hiérarchie de modèles
explicitement définie par le nouveau contrat. Elle continue de s'appliquer aux
classes de runtime purement cosmétiques ou aux abstractions fondées uniquement
sur une ressemblance de nom.


## Ordre de réalisation

- **5.1-a — Inventaire :** présent document et vérification des frontières communes.
- **5.1-b — Conception :** choisir un seul candidat de factorisation avec deux usages réels au minimum et mesurer son coût actuel.
- **5.1-c — Première factorisation :** modifier uniquement ce candidat, tests de contrat et de non-régression.
- **5.1-d — Revue croisée 5.2 :** confronter le modèle au futur contrat LocalProcess/GitExchange avant de déclarer le noyau stable.
- **5.2 :** migrer les publishers et faire évoluer commandes/résultats avec les besoins métier réels.

Aucun nouveau composant, manager, registre, queue, bus, proxy, transport, couche de sérialisation ou stockage n'est créé par cette factorisation.


## Audit d'intégration Scheduler B — point d'extension et limite du cycle borné

Relecture du code et des Code Rules de la branche, le 16 décembre 2026.

### Scheduler B possède déjà un emplacement de délégation

`src/kernel/scheduler.py` construit son handler interne `_SchedulerRouteRequestHandler` pour `EventType.SCHEDULER_ROUTE_REQUEST`. La méthode publique `Scheduler.bind_route_request_handler(handler)` permet de lui attacher un unique délégué. Le handler conserve l'événement corrélé dans `received_route_requests`, puis transmet l'événement au délégué. Cet emplacement réutilise donc le Dispatcher, l'EventBus et le Scheduler existants.

Cette extension est une frontière de réception/délégation d'événements. Elle ne constitue pas, à elle seule, un moteur de graphes : elle ne charge pas de snapshot SQL, ne promeut pas les tâches, ne réserve pas de tâche, ne crée pas de tentative et ne garantit pas la persistance d'une transition.

### Le cycle Love actuel est une boucle d'exécution distincte

`SchedulerCanonicalBoundedCycle.run()` (dans `src/kernel/scheduler_canonical_continuation.py`) :
- vérifie que le Scheduler fourni est déjà actif ;
- charge un snapshot de graphe via `SchedulerDurableContinuationStore` ;
- calcule la promotion des tâches prêtes ;
- commit cette promotion ;
- appelle `SchedulerReadyTaskStepRunner.run_ready_task()` pour la prochaine tâche ;
- recharge le graphe et vérifie que la tâche a durablement quitté l'état READY ;
- borne le nombre d'étapes par cycle.

Le runtime Love appelle ce cycle depuis `GitHubResearchLoveExternallyManagedRuntime.run_tick()`, après avoir revendiqué une commande dans le command store. Cette méthode est invoquée par le service OpenRC Love ; elle n'est pas appelée par la boucle `Scheduler.run()`. Le cycle est donc un exécuteur applicatif distinct, même s'il reçoit un Scheduler déjà actif. Il ne faut pas le présenter comme une fonctionnalité native déjà intégrée dans la boucle B.

### Divergence de composition corrigée — vérification du 16 décembre 2026

`build_autonomous_scheduler()` dans `autonomous_scheduler_openrc_service_0289.py` construit le Scheduler B canonique, son EventBus, son Dispatcher et son Registry, puis enregistre les composants.

Le lanceur Love appelle désormais `build_autonomous_scheduler()` avant sa fabrique de composants. La fondation reçoit cette même instance, reprend son Dispatcher/EventBus/Registry et enregistre le composant PostgreSQL dans cette Registry avant le démarrage du service. Le noyau parallèle a disparu. Le CLI autonome et le CLI Love restent deux lanceurs alternatifs de processus : ils ne doivent pas être exécutés simultanément en pensant partager un Scheduler.

Les dix handlers Love sont assemblés dans un catalogue et une fabrique explicites ; ils sont exécutés par le `step_runner_builder` fourni à `SchedulerCanonicalBoundedCycle`. Ils ne sont pas, par ce seul catalogue, enregistrés dans le Dispatcher de Scheduler B. Les quatre providers fournissent les entrées métier des étapes ; ils ne sont ni des composants ni des transports.

### Décision d'intégration — ne pas ajouter de couche

- Conserver le Scheduler B, son Dispatcher, son EventBus, son Registry, sa queue et son proxy comme seuls noyau et transport.
- La fondation Love reçoit désormais le Scheduler B injecté par le lanceur et réutilise ses objets ; `_build_scheduler_stack()` a été supprimé.
- Conserver les dix handlers et les quatre providers tant que leurs responsabilités métier restent utiles ; ne pas transformer chaque handler en composant.
- Évaluer l'usage de `bind_route_request_handler()` comme point de réception de commande, mais ne pas lui attribuer artificiellement les responsabilités de continuation, réservation et exécution durable.
- Avant tout changement runtime, définir précisément comment les transitions du graphe durable et les étapes des handlers sont déclenchées et suivies par Scheduler B, sans deuxième boucle d'ordonnancement ni deuxième queue.
- Réutiliser les transactions SQL, le continuation store, les contrats cellulaires et les composants existants. Aucun nouveau manager, registry, dispatcher, bus, proxy ou scheduler.

### Code Rules après réconciliation r16-r57 à r16-r60

Les règles r16-r57 à r16-r60 sont désormais alignées sur le Scheduler unique construit par `build_autonomous_scheduler()`. Le lanceur Love injecte ce noyau dans la fondation ; celle-ci réutilise son Dispatcher/EventBus/Registry et enregistre le composant PostgreSQL sur la Registry canonique. Les règles r16-r63 à r16-r65 restent à appliquer pour les providers READY, les ports PostgreSQL et le runner transactionnel. L'injection du noyau ne prouve pas que le cycle borné Love est déjà intégré à `Scheduler.run()` ni que ses accès SQL/E5/Qdrant sont cellulaires.


### Primitives Scheduler déjà présentes à réutiliser — audit complémentaire

La relecture du noyau révèle que l'exécution durable des handlers n'est pas à reconstruire. Les primitives suivantes existent déjà :

- `SchedulerCommandClaimStore` et `claim_next_for_running_canonical_scheduler()` réalisent la revendication atomique d'une commande SQL, uniquement lorsque le Scheduler injecté est actif.
- `SchedulerTaskAdmissionPlanner` calcule une décision d'admission à partir des budgets, priorités, ressources, disponibilités et contraintes.
- `SchedulerHandlerInstanceLifecycleService` crée l'instance de handler puis son lease d'exécution à partir d'un launch ticket ; il publie les phases de cycle de vie.
- `SchedulerHandlerExecutionService` exécute `handler.execute(command, context)` sous deadline/annulation, projette le résultat, classe les échecs, ferme le handler et produit un `SchedulerHandlerExecutionOutcome` typé.
- `SchedulerCanonicalBoundedCycle` et son store durable gèrent déjà promotion, bornage et relecture du graphe.

Le point à vérifier maintenant n'est donc pas « comment ajouter un moteur d'exécution », mais **si le step runner fourni par la fabrique Love compose déjà ces primitives, et s'il les utilise avec les transactions de lancement/fin PostgreSQL de la même fondation**. Il faut suivre sa fabrique concrète et ses tests avant de modifier le runtime.

La voie d'intégration la plus légère à évaluer est le délégué existant de `SCHEDULER_ROUTE_REQUEST` : une requête autorisée peut déclencher un tick borné dans le contexte du Scheduler B déjà actif, en réutilisant claim, admission, launch ticket, lifecycle, execution et continuation. Cela doit rester un seul chemin d'exécution ; aucun poller ou deuxième event loop n'est requis. Il reste à vérifier la politique d'admission, les effets de réentrance et les garanties de commit/reprise avant d'en faire la décision d'implémentation.

Ne pas créer de nouvelles classes qui doublonnent `SchedulerTaskAdmissionPlanner`, `SchedulerHandlerInstanceLifecycleService`, `SchedulerHandlerExecutionService`, le command claim ou le continuation store. Ne pas déplacer leur autorité dans le step runner : celui-ci doit seulement assembler les opérations existantes et fournir les handlers métier du catalogue.


### Audit final du binding installé et de la configuration du runner

La fabrique r16-r65 est identifiée : `context.github_research_love_transactional_step_runner_0287:build_github_research_love_transactional_step_runner`. Elle instancie `GitHubResearchLoveTransactionalStepRunner`, qui réutilise explicitement :
- `SchedulerTaskLaunchPreparationService` ;
- `SchedulerHandlerInstanceLifecycleService` ;
- `SchedulerHandlerExecutionService` ;
- les transactions SQL de lancement r31 et de clôture r33 injectées par la fondation ;
- le store de continuation et un fournisseur typé `GitHubResearchLoveReadyTaskExecutionInputProvider`.

Le runner vérifie que le snapshot appartient au Scheduler attendu, que la tâche est `READY`, que le candidat réhydraté correspond à la tâche durable, puis exécute lancement → création/armement → exécution bornée → commit terminal. Il ne choisit pas de tâche, de handler ou de plan d'admission. La règle r16-r66-r1 interdit explicitement d'ajouter un routeur à cette frontière.

**Le fournisseur d'entrée du runner n'est pas fourni par la fabrique r16-r65.** Il doit être fourni par la fabrique r16-r63 des composants d'exécution. Or `config/github_research_love_externally_managed_durable_ports.example.env` laisse `AUTODOC_GITHUB_RESEARCH_EXTERNALLY_MANAGED_EXECUTION_COMPONENT_FACTORY` vide et le commentaire indique que ce raccord reste à faire. Aucune fabrique concrète de ce contrat n'a été identifiée dans le dépôt. La fabrique de runner existe ; la chaîne complète de réhydratation des quatre providers et de la tâche READY n'est donc pas configurée/démontrée.

Le binding r16-r60 appelle toujours `build_love_externally_managed_installed_backend_foundation()` sans recevoir de Scheduler. La fondation construit elle-même un nouveau noyau par `_build_scheduler_stack()`, puis ouvre ses ressources PostgreSQL, OpenVINO et Qdrant. Le CLI Love démarre ensuite le service externe-managed sur ce Scheduler. En parallèle, le CLI autonome démarre le Scheduler B via `build_autonomous_scheduler()`. Ce sont deux compositions et deux processus de service distincts ; elles ne doivent pas être lancées ensemble comme si elles partageaient le même Scheduler.

La contradiction de propriété du noyau a été corrigée dans le code et les règles r16-r59/r16-r60 : la fondation reçoit désormais le Scheduler B et ne construit aucun objet du noyau. Les règles r16-r63/r64/r65 restent pertinentes pour les ressources et transactions possédées par la fondation ; elles ne démontrent pas encore leur passage par le composant PostgreSQL cellulaire.

### Décision avant changement runtime

La première partie de la correction est maintenant réalisée : le noyau B est injecté et partagé, et PostgreSQL est inscrit comme composant autonome. Cette injection seule ne suffit pas à achever le runtime : la fondation conserve encore ses adaptateurs OpenVINO/Qdrant directs, et les ports SQL de continuation, claim, lancement et clôture restent synchrones et directement injectés au runner. Le cycle borné reste déclenché hors de `Scheduler.run()`.

La suite doit réutiliser le binding PostgreSQL et le worker existant pour rendre les opérations du cycle accessibles par le composant cellulaire ; construire la fabrique r16-r63 des quatre providers et de la tâche READY ; puis intégrer le tick borné dans le cycle d'événements B sans nouvelle boucle, queue ou routeur. Qdrant et OpenVINO seront ensuite raccordés comme composants cellulaires via les contrats et mécanismes existants. Les dispatchs des spécialistes seront migrés vers CELL_MESSAGE après que la composition du noyau et les transactions soient testées.


### Frontière réelle des transactions PostgreSQL : point bloquant identifié

Le composant `LovePostgreSqlAuthorityComponent` transporte bien les opérations de contexte et les octets CAS par CELL_MESSAGE + DataHandle/memfd (`context.object.*`, `context.revision.*`, `context.artifact.*`, `context.vector_projection.*`). Il ne publie toutefois pas d'opérations cellulaires pour `SchedulerTaskLaunchTransaction.commit_launch()` ni `SchedulerHandlerExecutionTransaction.commit_outcome()`. Dans son dispatch `_execute_operation()`, l'opération Scheduler exposée est actuellement `scheduler.task_context.mutation.apply`, distincte des transactions de lancement et de clôture.

À l'inverse, la fondation Love ouvre `LovePostgreSqlAuthorityBinding` directement et injecte les deux transactions Python synchrones au runner r16-r65. Le runner les appelle synchroniquement. Le `PostgreSqlCellClient` existant expose un appel `request_cell()` asynchrone. Il ne suffit donc pas de remplacer les objets injectés par `PostgreSqlCellClient` : les contrats, le cycle d'exécution et la frontière transactionnelle doivent être examinés ensemble pour conserver l'atomicité et ne pas bloquer la boucle EventBus.

C'est une différence concrète entre deux chemins :
- chemin cellulaire du composant PostgreSQL : commandes allowlistées, enveloppes corrélées, DataHandle/memfd et CAS ;
- chemin r16-r64/r16-r65 : objets de transaction SQL directs issus de la fondation Love.

La migration vers un seul Scheduler B doit résoudre cette frontière au niveau du composant PostgreSQL et du runner, ou démontrer une autre frontière autorisée déjà existante. Ne pas injecter la connexion DB-API, les transactions directes ou le client SQL dans les handlers métier. Ne pas ajouter un deuxième client/manager/transport. Toute extension éventuelle doit être un contrat cellulaire transactionnel explicite, avec tests d'atomicité, corrélation, timeout/annulation, reprise et ownership des DataHandle, et doit préserver la séquence lancement → exécution → commit terminal.

Cette vérification explique pourquoi la simple injection du Scheduler B dans la fondation n'est pas une correction suffisante.


### Contrats de transport des transactions Scheduler : audit complémentaire

L'inspection des contrats confirme qu'aucun codec cellulaire générique n'existe aujourd'hui pour cette frontière : `SchedulerTask`, les objets d'admission, `SchedulerHandlerLaunchTicket`, `SchedulerHandlerExecutionOutcome` et les bundles terminaux n'exposent pas de `to_mapping()`/`from_mapping()`. Il ne faut donc ni sérialiser le graphe complet du lease/handler, ni ajouter ces méthodes partout par commodité.

La transaction de lancement SQL ne consomme réellement que les preuves nécessaires à son contrôle et à ses écritures : identité Scheduler/commande/tâche, état READY attendu, tâche RUNNING et tentative/transition construites par le Scheduler, décision admise et réservation, mutation de budget, référence/version du handler résolu, digest du plan et horodatage. Le SQL relit et verrouille l'état durable de commande, budget, inventaire et tâche, puis écrit réservation, tâche, tentative, transition et reçu dans une seule transaction. Le plan complet et l'objet Python du handler ne doivent pas traverser la frontière si leurs seules informations utiles sont respectivement son digest et la référence/version de binding.

La clôture SQL n'a pas besoin du handler, du résultat métier Python arbitraire, des notices EventBus ni du lease complet. Elle doit recevoir le bundle terminal typé (tâche après exécution, tentative, transition et exactement un résultat/échec/interruption), les identifiants de corrélation du lancement/réservation, l'état de fermeture et l'horodatage de libération. Le composant SQL vérifie que le lancement correspondant existe, applique les changements conditionnels de tâche/tentative, persiste le résultat terminal, libère la réservation et clôture la commande atomiquement. Le contenu métier arbitraire ne doit être transporté que s'il est explicitement requis par un contrat de résultat ; la persistance Scheduler actuelle conserve surtout les références, digests, critères typés et preuves.

Conséquence de conception : faire évoluer les deux ports transactionnels existants vers un appel asynchrone compatible avec `PostgreSqlCellClient`, puis leur faire accepter des requêtes transactionnelles typées, compactes et versionnées. Le composant PostgreSQL reconstruit/valide les objets de domaine nécessaires et exécute les transactions DB-API sur son worker existant ; il retourne les reçus typés existants. Le Scheduler reste propriétaire de l'admission, du lancement et de la décision terminale. Le client cellulaire ne devient ni autorité de décision ni transaction manager.

La conversion du service de préparation au lancement doit être awaitable jusqu'au runner ; la clôture doit également être awaitée. Ne pas synchroniser artificiellement l'appel cellulaire depuis la boucle asyncio, ne pas exposer de connexion DB-API, et ne pas déplacer les opérations SQL dans les handlers. Les opérations ajoutées doivent rester allowlistées dans `LovePostgreSqlAuthorityComponent` et utiliser l'enveloppe corrélée existante. Les payloads sont des métadonnées compactes : aucun nouveau transport ni DataHandle n'est justifié pour ces reçus. Les octets de résultat volumineux, s'ils deviennent nécessaires, réutiliseront le CAS/DataHandle/memfd déjà en place.

Avant implémentation, les tests doivent couvrir au minimum : rejeu idempotent du même identifiant/digest, collision immuable, tentative de commit concurrente/version obsolète, rollback complet de lancement et de clôture, absence de double libération, corrélation Scheduler/commande/tâche/tentative/réservation, timeout et annulation côté client sans abandon de la transaction DB en cours, puis reprise après réponse perdue par relecture du reçu durable. Le commit SQL est l'autorité ; une annulation du demandeur ne doit jamais laisser croire que la transaction a été annulée si le worker l'a déjà engagée.


### Précision après inspection du binding PostgreSQL

Le blocage précédent doit être formulé plus précisément : les transactions SQL ne sont pas absentes du composant ni à reconstruire. `open_love_postgresql_authority()` crée déjà `DbApiSchedulerTaskLaunchTransaction` et `DbApiSchedulerHandlerExecutionTransaction` sur la même connexion DB-API que l'autorité de contexte, puis les conserve dans `LovePostgreSqlAuthorityBinding`. `LovePostgreSqlAuthorityComponent.binding` possède donc déjà les deux objets transactionnels. Le dispatch `_execute_operation()` ne les expose simplement pas encore comme opérations CELL_MESSAGE. Le chemin installé les injecte actuellement directement depuis la fondation au runner.

Le composant exécute déjà ses opérations synchrones dans `asyncio.to_thread()`, sous `asyncio.shield()`, et attend la fin effective du worker après annulation avant de libérer les handles entrants. Les deux transactions Scheduler peuvent donc réutiliser exactement cette frontière de travail et la connexion déjà possédée. Il ne faut ni ouvrir une seconde connexion, ni créer un worker/transaction manager supplémentaire.

La modification requise est plus petite que la formulation initiale : ajouter deux opérations allowlistées au dispatch PostgreSQL, qui appellent les transactions déjà présentes dans le binding ; définir les deux requêtes typées et compactes nécessaires à leur reconstruction/validation ; puis rendre awaitable le port de lancement jusqu'au runner et awaiter la clôture. Le client `PostgreSqlCellClient` existant reste le seul client cellulaire. La logique SQL et l'atomicité restent dans les classes transactionnelles actuelles.

La requête de lancement ne doit pas transporter le plan d'admission complet ni le descripteur Python du handler : les informations consommées par SQL sont le digest du plan, les preuves tâche/tentative/transition, la réservation, la mutation de budget et l'identité/version du binding résolu. La requête de clôture ne doit pas transporter le lease, les notices de cycle de vie ou le résultat métier arbitraire : elle porte les données terminales typées et les références permettant à SQL de vérifier le lancement et de libérer la réservation. Les modèles et validations doivent être reconstruits uniquement pour les champs effectivement requis par les transactions existantes.

Aucun code runtime n'a été modifié dans cet audit complémentaire. Cette précision remplace toute interprétation selon laquelle les transactions SQL seraient à recréer ou leur connexion à déplacer : elles sont déjà liées au composant par le binding ; seul leur point d'invocation doit devenir cellulaire.


## Gare — composition des spécialistes et composants standards

La **Gare** est le laboratoire de développement du SDF et du reste du
projet. Son profil et son catalogue de logiciels sont déclarés dans
`config/components.ini`, et son modèle spécialisé est
`model:missipy.laboratory.gare`. Elle comprend le SDF comme son spécialiste
scientifique particulier, ainsi que les composants standards nécessaires à
son environnement. Cette composition métier ne crée pas une hiérarchie
d'héritage entre leurs modèles et ne confère pas à Gare la propriété de leurs
instances runtime.

À l'état du checkout audité, le spécialiste déclaré est
`specialist:sdf`, porté par `component:sdf-research-specialist`. Lorsqu'il
est déployé comme composant, le SDF conserve son propre `ComponentProxy`.
La Gare compose également les composants standard Love et le composant E5
dédié au SDF comme des composants runtime distincts. Les exécutants Love ne
sont pas des composants possédés par le SDF et ne sont pas instanciés à
l'intérieur de `SDFResearchSpecialistComponent`.

Un descripteur spécialiste peut déclarer les capacités nécessaires à sa
mission et leur correspondance vers un composant standard par
executor_component_ref. Le champ declaring_specialist_ref identifie le
descripteur déclarant ; il ne confère aucune propriété sur le composant
exécutant. Chaque composant exécutant publie son propre component_ref, ses
capacités et, si nécessaire, son laboratoire d'exécution.

Un spécialiste peut construire ou instancier des objets Component standards
pour ses besoins scientifiques lorsqu'une composition de laboratoire
l'exige. Cela ne lui confère pas le contrôle du proxy, du Registry, du cycle de
vie, du transport, de l'admission ou des ressources OS. Les composants qui
doivent entrer dans le runtime sont remis à la composition canonique Gare /
Scheduler B. Le Scheduler actuel n'offre pas de mécanisme de création
dynamique complet après démarrage ; il ne faut donc pas prétendre qu'un
spécialiste peut enregistrer seul un nouveau composant à chaud.

Scheduler B résout une capacité depuis le descripteur du spécialiste
demandeur, puis vérifie le contrat I/O, le executor_component_ref, l'état
RUNNING, l'identité du composant cible, ses capacités et son laboratoire
éventuel. Il ne requiert pas que le contexte du composant cible prétende être
possédé par le spécialiste demandeur. La résolution ne confère pas d'admission.

Les deux composants Love restent indépendants et n'affichent aucun
capability_owner_ref=specialist:sdf. Ils reçoivent uniquement des visites
admises par Scheduler B. Le SDF ne les utilise pas comme cibles de consultation
pré-admission.

Le runtime de tous les composants suit le même modèle : contrat
Component, un ComponentProxy par instance, ComponentCellAccess pour les
requêtes cellulaires, EventBus canonique, et DataHandle/memfd pour le
transport des données. LocalProcess est actuellement placé hiérarchiquement
sous Poubelle, qui est son appelant métier principal ; GitExchange est un
appelant additionnel explicitement autorisé. Le parent décrit la hiérarchie et
les budgets hérités, jamais une autorisation à lui seul. La Gare n'introduit
aucun proxy, Registry, bus, gestionnaire de cycle de vie ou Scheduler supplémentaire.

### Autorité des ressources et cgroups

Les placements et budgets relatifs sont conservés dans le Registry canonique
via ComponentHierarchy, ComponentPlacement et ComponentResourceBudget.
Scheduler B calcule le budget effectif hérité. Ce calcul ne prouve pas
l'application par le noyau : les cgroups v2 sont attachés aux composants et
ne peuvent isoler deux objets Python co-localisés dans le processus Scheduler.
Une limite indépendante suppose une véritable frontière de processus. Le
chemin cgroup actuellement vérifié concerne l'exécuteur LocalProcess ; il ne
prouve pas l'application de quotas OS indépendants pour tous les composants
de la Gare.
