# Roadmap de développement — parcours d'une requête GitHub jusqu'au retour Git

> **Plan directeur prioritaire :** [mise en service fonctionnelle et extension](architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md).
> Le développement suit deux phases : (1) finaliser rapidement un service
> minimum capable de traiter une requête complète basique ; (2) étendre
> progressivement les composants, spécialistes, laboratoires, modèles,
> statistiques et capacités. Les documents spécialisés ci-dessous restent
> les références techniques de leur domaine, mais ne définissent pas un ordre
> de livraison concurrent.


Cette roadmap est l'axe de développement de MissiPy. Elle décrit un seul parcours fonctionnel, depuis une nouvelle entrée sur un board GitHub jusqu'à la livraison finale dans Git. Les rapports opérationnels périodiques constituent un second flux Git permanent, distinct du livrable de la requête.

Les étapes peuvent nécessiter plusieurs patches intermédiaires. Une étape n'est déclarée terminée qu'après raccordement et validation du parcours concerné. Le manuel UNIX reste une seule page, mise à jour pour décrire le code réellement présent ; il ne raconte pas l'historique des patches.

## Priorité de développement — service minimum puis extension

Le plan directeur [FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md](architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md) organise désormais la livraison en deux phases. La première finalise un parcours vertical complet : entrée GitHub vérifiée, cadrage SDF avec LLM réel et multilingual-E5 réellement utilisé, sélection et admission Scheduler B, exécution d'un spécialiste dans un laboratoire avec un provider concret, durabilité/reprise minimale et restitution du livrable. Elle formalise les solutions architecturales déjà trouvées et leurs Code Rules/tests. Elle limite volontairement le service à un spécialiste, un laboratoire, un provider et les profils de modèles strictement nécessaires.

La seconde phase étend ce socle : plusieurs spécialistes et laboratoires, sérialisation des interventions et contextes, arbre hiérarchique et pondération des ressources des composants, statistiques des EventCells, nouveaux providers, mémoire sémantique enrichie et recherche multi-laboratoires/probabiliste. Les neuf laboratoires de domaine et le profil Gare restent des entrées de catalogue ; ils ne prouvent pas neuf capacités scientifiques prêtes à l'emploi.

Pour la mémoire sémantique, la première tranche rattache un `SpecialistMemorySpace`
personnel à un spécialiste et à ses profils E5 ; les vecteurs sont exécutés par
OpenVINO Runtime, indexés dans la projection Qdrant compatible et réhydratés
depuis PostgreSQL avant utilisation. La composition des enfants du spécialiste
est visible dans l'arbre de composants, tandis que leurs échanges traversent
EventBus/CELL_MESSAGE et DataHandle/memfd. Les portées communes de projet et
partagées, leurs membres et leurs politiques explicites, ainsi que la recherche
fédérée multi-profils, sont généralisées en phase 2. Le client
`PostgreSqlCellClient` dispose maintenant d'une écriture immuable et d'un
readback de l'espace personnel et de ses profils, fondés sur les objets et
révisions SQL génériques existants ; l'écriture vérifie que l'appelant appartient
à l'ascendance du spécialiste propriétaire. Le service Qdrant peut recevoir un
`PostgreSqlSpecialistMemoryScopeAuthorizer` qui vérifie la définition SQL et
l'ascendance du composant appelant dans le `ComponentHierarchy` ; il refuse
encore les portées projet/partagée et tout `owner_scientist_ref` sans binding
d'identité explicite et vérifié ; l'écriture SQL de cette première tranche est
elle aussi limitée aux espaces personnels. Ces primitives restent à valider sur le
PostgreSQL installé et à composer avec le binding Qdrant et l'arbre SDF dans
le service OpenRC avant toute déclaration de parcours opérationnel complet.
La règle de mise en œuvre est suivie dans
[0298 — persistance SQL et autorisation des mémoires spécialisées](history/code-rules/0298_specialist_semantic_memory_sql_authorization_rule.md).

L'audit SDF [SDF_SPECIALIST_WIRING_AUDIT_0297.md](history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md) et le [plan de développement SDF](architecture/SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md) restent les références techniques de ce spécialiste.

L'audit de protocole des deux exécutants Love indépendants est maintenu dans
[SDF_LOVE_EXECUTOR_ADAPTER_AUDIT_0304.md](history/architecture/SDF_LOVE_EXECUTOR_ADAPTER_AUDIT_0304.md).
Il distingue les schémas de commande, les blocs DataHandle, les enveloppes de
résultat et les contrats métier, et précise les conversions encore absentes
avant le dispatch post-admission par Scheduler B. Le graphe d'exécution vivant et son front en mémoire portent les objets enfants, les échanges et les résultats intermédiaires ; seuls les checkpoints cohérents nécessaires à la reprise sont persistés. Ces documents ne doivent pas retarder la première tranche par une généralisation préalable : l'audit et la validation portent d'abord sur le seul chemin retenu. Les adapters, contrats, checkpoints, modèles configurés et sondes ne prouvent pas à eux seuls un gateway, un modèle ou une composition de production actifs. L'échange Copilot existant reste consultatif et doit être préservé.

## Invariants d'architecture

### Configuration runtime verrouillée

Le runtime utilise ConfigObj et exactement cinq fichiers sous `config/`,
chargés une seule fois au point d'entrée Python par
`load_application_configuration()` :

- `components.ini` porte les neuf laboratoires de domaine et le profil Gare, ainsi que les configurations
  des autres composants et services applicatifs : GitHub artifact fetch,
  Project Push Frame, ProjectV2, workflow dispatch, Git Exchange, Copilot,
  observabilité et service Love secondaire.
- `love_installed_runtime.ini` porte exclusivement la configuration du
  runtime Love installé : identité des providers, références Scheduler/SQL/
  projection/embedding, PostgreSQL, Qdrant et preuves. Le mot de passe
  PostgreSQL reste vide dans le fichier versionné ; les secrets restent
  externes.
- `scheduler.ini` porte les paramètres et politiques du Scheduler B :
  cycle, admission, retry, fairness et inventaire de ressources.
- `language_models.ini` porte le catalogue des modèles. L'identité E5
  sélectionnée par `love_installed_runtime.ini
  [love_installed_runtime][embedding].model_ref` choisit l'entrée à transmettre
  au chargeur runtime manuel.
- `paths.ini` porte les racines et chemins physiques : dépôts, modèles,
  journaux, rapports, états, cgroups, exécutables et outils enfants.

`components.ini` reste bien le fichier canonique des composants et des
laboratoires ; il ne doit pas être renommé en `config.ini`. Le fichier
`love_installed_runtime.ini` est versionné dans `config/` et n'est plus
conservé sous `.var/config/`. Le chargeur expose séparément
`ApplicationConfiguration.components` et
`ApplicationConfiguration.love_installed_runtime`. Les paramètres runtime
Love et la factory sont construits depuis ce second mapping, tandis que le
service Love secondaire et ses fabriques restent dans `components.ini`.

Les cinq fichiers sont chargés une seule fois au point d'entrée Python puis
regroupés dans `ApplicationConfiguration`. Les composants et fabriques
reçoivent les mappings validés ; ils ne relisent pas d'INI. OpenRC ne charge
aucun fichier de configuration : il démarre, arrête et supervise le processus
Python.

### Consommation effective des modèles déclarés

La première famille raccordée à la compilation centrale est celle des
laboratoires configurés. Le Scheduler B transmet à leur factory les
`component_models` et `component_type_graphs` compilés par
`load_application_configuration()`. La factory construit les classes
spécialisées avec `ComponentMeta`, qui installe les descripteurs typés à
partir des spécifications INI ; les anciennes constantes Python miroir des
modèles laboratoire et Gare sont supprimées. Gare demeure une spécialisation
de laboratoire dans ce périmètre, sans identité de composant parent inventée
ni confusion entre cette classe runtime et l'appartenance fonctionnelle du SDF
à la Gare.

Le deuxième raccord déclare les modèles SDF et Poubelle dans
`components.ini`, avec leur graphe typé partagé et les contrats cellulaires
d'intake/invocation. Le SDF reste construit dans la composition Gare et
Poubelle demeure un composant standard indépendant ; leurs modèles compilés
sont liés à leurs classes existantes par `ComponentMeta`.

Le troisième raccord migre le modèle et le graphe propres à Git Exchange
depuis leurs constantes Python vers `components.ini`. Lorsque le dépôt est
configuré, le bootstrap Scheduler B transmet les modèles et graphes compilés
au binder. Celui-ci construit une sous-classe de la classe métier existante
avec `ComponentMeta`, associant à cette sous-classe les spécifications
compilées ; il ne crée ni instance, ni proxy, ni relation de dépendance entre
composants. Le Scheduler B instancie ensuite cette sous-classe. Le graphe
conserve les références versionnées du dépôt, de la branche et de la cadence ;
GitExchange transmet maintenant la requête d'intake typée à Poubelle ; Poubelle persiste et relit l'intake avant d'émettre l'invocation au SDF.

Ces migrations restent déclaratives : elles ne créent ni provider, ni capacité
d'exécution nouvelle, ni autorité. Elles ne terminent pas le parcours vertical
SDF, ne qualifient pas le backend LLM et ne prouvent ni admission Scheduler,
ni visite réelle de laboratoire. Les validations locales des tests ciblés de
cette tranche restent à effectuer.

La matrice qui relie chaque paramètre à son fichier, son chargeur, son
consommateur et ses tests est maintenue dans
[APPLICATION_CONFIGURATION_CONSUMER_MATRIX_0294.md](architecture/APPLICATION_CONFIGURATION_CONSUMER_MATRIX_0294.md).
L'audit des variables d'environnement, chemins résiduels et anciens lecteurs
est maintenu dans
[APPLICATION_SOURCE_VARIABLE_USAGE_AUDIT_0295.md](architecture/APPLICATION_SOURCE_VARIABLE_USAGE_AUDIT_0295.md).


Les paramètres fonctionnels ne sont pas transmis par variables
d'environnement. Les INI contiennent seulement les noms de variables de
secrets, via `token_env` et `api_key_env` ; les valeurs de jetons et clés
restent externes. Le champ PostgreSQL `password` est vide dans le dépôt et
n'est jamais sérialisé dans les mappings publics ou reçus. Les variables
AUTODOC_* d'OpenRC servent au bootstrap système et sont retirées avant le
lancement de Python. Les chemins opérationnels par défaut viennent de
`paths.ini`, avec des options CLI explicites pour les exécutions ponctuelles.

Un unique `requirements.txt` à la racine regroupe ConfigObj et les dépendances
Python actives. `pytest.ini` reste la configuration de tests indépendante.

- OpenRC charge et démarre uniquement le processus Python principal et son initialisation. Il ne supervise pas les composants ; leur cycle d'exécution relève du Scheduler et du runtime applicatif.
- Le Scheduler est l'unique autorité d'admission, de sélection, de priorité et d'orchestration des tâches.
- Le Scheduler B construit par `build_autonomous_scheduler()` est la base canonique retenue ; les capacités durables de l'ancien chemin externally-managed A doivent s'y adapter selon `doc/SCHEDULER_ADAPTABILITY_CONTRACT.md`, sans conserver sa construction parallèle.
- Le Scheduler ne possède pas une connaissance omnisciente ou automatiquement actualisée de tous les systèmes. Chaque composant est responsable de ses informations cellulaires (charge, nature de l'activité, état, capacités, besoins, interactions et fraîcheur) et peut les transmettre à la demande à un composant, à KernelTelemetry ou à tous les destinataires. Le contrat versionné `missipy.cell_state.v1` porte ces informations dans des champs descriptifs propres au producteur ; les valeurs inconnues restent absentes et ne sont pas assimilées à zéro.
- Les informations communicables comprennent la disponibilité, les capacités, les réservations, les compétences, les interfaces, l'état des communications et les statistiques d'utilisation.
- Les statistiques décrivent séparément l'utilisation des composants et l'évolution des recherches/cellules.
- Les mécanismes de sécurité et de politique prévus doivent encadrer les demandes, les communications, l'admission et les mutations. Ils sont réutilisés ; aucun système de sécurité parallèle n'est créé.
- PostgreSQL est l'autorité des données durables et validées. Qdrant est un index de rappel sémantique et une projection reconstructible, jamais une autorité. L'ordre SQL puis Qdrant concerne la projection durable des connaissances validées, pas les lectures : le Scheduler peut rechercher dans Qdrant avant de réhydrater les sources SQL. Les contenus provisoires éventuellement indexés restent explicitement isolés, qualifiés et bornés.
- Les laboratoires et spécialistes sont des capacités appelées par les handlers sous l'autorité du Scheduler. Ils ne possèdent pas de Scheduler, queue, bus, registre ou orchestrateur parallèle.
- Les laboratoires peuvent collaborer en échangeant des résultats et en lisant les données persistées dans PostgreSQL. Ces données peuvent être moins fraîches que l'état courant d'un autre laboratoire ; leur date, version et provenance doivent rester explicites.
- EventBus transporte les messages cellulaires adressés ou diffusés ainsi que les événements destinés à l'observation. Il ne décide ni de l'admission ni de l'exécution. Cell Lens, PassiveSupervisor et VisPy restent des mécanismes d'observation/représentation, sans autorité de décision. KernelTelemetry est un composant consommateur parmi les autres, jamais un passage obligatoire.
- La charge physique et la capacité logique du Scheduler restent distinctes. Une mesure CPU/GPU/RAM ne permet pas de déduire une capacité d'admission.
- La présence d'un module, d'un contrat ou d'un adaptateur ne prouve pas que le flux complet est raccordé ou exploitable.
- Les messages métier `CELL_MESSAGE` émis par les proxies utilisent une enveloppe JSON scellée transportée par memfd sur l'EventBus canonique. Les blocs de données métier volumineux restent des blocs memfd bruts séparés, référencés par `DataHandle` dans l'enveloppe ; ils ne sont ni encodés en Base64 ni recopiés dans le JSON. Les notifications compactes `CellState` adressées uniquement à `observer:cell-lens` sont l'exception d'observation sans FD et ne constituent pas un échange métier parallèle.
- Les primitives `AF_UNIX / SOCK_SEQPACKET`, `SCM_RIGHTS` et `SO_PEERCRED` existent ; elles ne sont pas imposées aux échanges internes du Scheduler et ne forment pas encore un transport interprocessus de bout en bout. Leur raccordement est conditionné à une frontière de processus réelle. Aucun nouveau bus ni canal gRPC général n'est introduit.
- Le cycle de vie des espaces mémoire (création, attachement, détachement, fermeture/libération et contrôle des accès ou « vannes ») relève des modules dédiés, distincts du Scheduler et du transport.

### Invariant transversal — tout est un composant

Toute fonctionnalité autonome du runtime MissiPy est portée par un composant conforme au contrat commun : identité, état cellulaire, capacités, cycle de vie coopératif et échanges via les mécanismes cellulaires. Cette règle s'applique notamment au Scheduler, aux composants de collecte et de contexte, aux intégrations Git Exchange, à PostgreSQL, à Qdrant, à OpenVINO/E5, aux laboratoires, aux spécialistes et aux outils scientifiques (SALOME, vidéo, solveurs, etc.). Aucun service métier parallèle, manager, registre, bus ou orchestrateur autonome ne doit être ajouté en dehors de cette architecture.

Un artefact (par exemple `server-context.json`), un contrat, une structure de données, une fonction pure ou un adaptateur interne ne devient pas pour autant un composant. En revanche, toute responsabilité autonome de collecte, de traitement, de conservation ou de fourniture d'une capacité doit être portée par un composant existant ou par un composant explicitement déclaré et composé dans le Scheduler B. Les outils externes restent des logiciels externes ; leur intégration MissiPy est un composant qui expose leurs capacités et leur cycle d'exécution.

Les composants ne s'appellent pas directement. Ils expriment leurs demandes selon les contrats cellulaires ; le Scheduler applique les politiques et l'admission, puis le chemin EventBus canonique assure la livraison/corrélation. Les échanges de données volumineuses réutilisent DataHandle et memfd. Le Scheduler ne collecte pas lui-même l'état interne des composants : il sollicite les composants propriétaires ou fait solliciter ces composants par le composant responsable de l'assemblage du contexte.

OpenVINO/E5 est une capacité portée par des profils sémantiques dédiés aux spécialistes : chaque spécialiste possède plusieurs profils E5 non mutualisés avec ceux des autres spécialistes. Les profils et leurs mémoires restent isolés ; la compatibilité mathématique de vecteurs n'est admise qu'à identité complète d'espace (modèle, poids, tokenizer, prétraitement, pooling, dimension et normalisation). Qdrant indexe par espace vectoriel compatible et versionné, avec des références de spécialiste et de profil pour filtrer les mémoires. Les composants communiquent par le réseau cellulaire canonique ; aucun registre ou manager E5 parallèle n'est créé. PostgreSQL reste l'autorité durable et Qdrant une projection reconstructible. La décision et les détails sont définis dans doc/architecture/SPECIALIST_SEMANTIC_MEMORY.md.


## Fondation des services de données — PostgreSQL, OpenVINO/E5, Qdrant et memfd

PostgreSQL est un composant autonome sollicité par les messages cellulaires. EventBus porte les commandes, corrélations et réponses légères ; les blocs de données sont transférés directement par memfd et référencés par DataHandle. Le composant conserve seul la connexion, les transactions et les opérations SQL autorisées. Les résultats lourds sont retournés par memfd. Les artefacts binaires restent dans leur stockage durable adressé par digest ; PostgreSQL conserve leurs descripteurs et références. OpenVINO/E5 assure la vectorisation avec un espace explicitement versionné. Qdrant reste une projection/rappel reconstructible, réconciliable depuis PostgreSQL. Le câblage complet du runtime, l'outbox durable, la reprise des projections, l'isolation logique et les tests bout-en-bout restent à terminer avant les laboratoires et spécialistes.

Le lanceur canonique construit maintenant le composant PostgreSQL à partir de la configuration installée protégée et l'enregistre dans le Scheduler B. Son initialisation ouvre la connexion psycopg réelle ; l'absence de configuration, un échec d'authentification ou un schéma non installé doit empêcher le démarrage du service. Ce raccordement ne remplace pas encore le contrôle OpenRC du service PostgreSQL ni la vérification des permissions système. Le stockage CAS des octets d'artefacts est maintenant raccordé aux blocs memfd par les opérations cellulaires `context.artifact.put` et `context.artifact.get` : le composant reçoit/émet les octets en blocs memfd, vérifie digest et taille, conserve le contenu dans le CAS et le descripteur dans PostgreSQL. Le test unitaire et le test proxy bout-en-bout couvrent ce chemin ; le test d'intégration PostgreSQL réel a maintenant validé l'aller-retour sur le service installé (1 passed).

### Priorité transversale — rafraîchissement continu des contextes de recherche

Le rafraîchissement pendant les calculs est désormais prioritaire dans le raccordement SQL / Qdrant / E5 / memfd et dans la mise en service des laboratoires/spécialistes. Les contrats de révision SQL, d'évaluation d'impact et d'exécution autorisée existent déjà ; ils ne sont pas encore reliés de bout en bout aux états réels des tâches, aux handlers actifs et aux checkpoints des solveurs. Il faut terminer ce raccordement avant de généraliser l'accès des laboratoires et spécialistes aux données.

Le cycle cible est : changement significatif signalé par un composant → référence/révision et corrélation sur EventBus → identification des tâches et tentatives affectées → évaluation d'impact → décision du Scheduler → intégration à une frontière sûre du calcul → poursuite, fork, reprise, redémarrage ou annulation. Le contexte d'un lot en cours reste immuable. Les calculs probabilistes et recherches adaptatives sont découpés en lots/checkpoints reproductibles ; les nouvelles observations peuvent influer sur les lots suivants sans contaminer statistiquement ceux déjà engagés. Les événements bruts et les échantillons ne sont pas diffusés individuellement : les composants publient des observations agrégées et utiles.

Ordre de réalisation : (1) raccorder les ports d'impact aux liaisons et états de tâches réellement persistés ; (2) relier les changements de révision au Scheduler/Dispatcher actif et aux notifications cellulaires ; (3) définir et tester l'échange checkpoint/reprise des solveurs ; (4) seulement ensuite, brancher l'assemblage du contexte des visites Love sur les références SQL, le rappel Qdrant réhydraté et les blocs memfd ; (5) démontrer un calcul long qui reçoit une nouvelle preuve, évalue son impact et reprend sur une révision cohérente. Aucune nouvelle queue, aucun gestionnaire de contexte et aucun orchestrateur ne sont introduits.


## 01. Échange GitHub Actions, Git Exchange et Copilot

L'Issue racine de `newicody/projects` est l'identité durable du projet de
recherche. Les Issues de réponse et de travail sont des enfants vérifiés de
cette racine ; elles ne créent pas de nouveaux projets. L'identité SQL reste
Issue-first (`repository + root_issue_ref`). ProjectV2 est une association
facultative de pilotage : ses colonnes peuvent évoluer manuellement ou
automatiquement selon les habitudes de l'opérateur, mais elles ne déclenchent
ni ne conditionnent l'initialisation d'une recherche.

Le parcours nominal est un échange asynchrone par artefacts Git, avec GitHub
Actions comme pont de traitement Copilot :

1. **Issue initiale.** L'opérateur crée l'Issue de recherche dans la hiérarchie
   GitHub. Le workflow `autodoc-controlled-research.yml` lit la demande et
   produit le premier artefact consultatif `copilot-initial.json`, publié dans
   le dépôt Git. Il ne lance aucun calcul.
2. **Collecte serveur périodique.** Le composant `component:git-exchange`,
   enregistré dans le Scheduler B, interroge périodiquement l'arbre Git. À la
   réception du nouvel artefact initial, il demande le contexte aux composants
   propriétaires par le contrat cellulaire existant. Il collecte les états,
   activités, disponibilités, capacités, interfaces, réservations, mesures,
   fraîcheurs et inconnues effectivement exposés ; il ne déduit pas une
   disponibilité d'une simple déclaration de capacité.
3. **Issue de réponse serveur.** MissiPy crée ou retrouve de manière idempotente
   une nouvelle Issue enfant directe de l'Issue racine. Cette Issue décrit
   l'état réel du serveur, son activité en cours, son architecture exposée,
   ses capacités et ses possibilités, en conservant les valeurs inconnues et
   les limites. Elle ne remplace jamais l'Issue initiale et ne se contente pas
   d'en modifier le corps. Le marqueur stable permet la reprise sans doublon.
4. **Artefact de contexte serveur.** MissiPy publie dans Git
   `server-context.json` (rôle v2 `server_context`) avec les références de
   l'Issue racine, de l'Issue source et de la nouvelle Issue de réponse. Le
   digest et la preuve de filiation lient l'artefact à cette hiérarchie. La
   publication Git déclenche le workflow
   `autodoc-copilot-orientation.yml`.
5. **Orientation Copilot affinée.** GitHub Actions récupère le contexte v2
   exact et relit l'Issue de réponse serveur. Copilot confronte la demande
   initiale à l'activité réelle du serveur et précise l'orientation : forme
   du problème, architecture, laboratoires candidats, rôles spécialistes,
   capacités nécessaires, livrables, critères, alternatives et inconnues.
   Les laboratoires et spécialistes sont des candidats proposés, pas des
   affectations ni des ressources réservées. Actions publie un candidat de
   transport non autoritatif dans `autodoc/exchange-candidates/`.
6. **Retour et intake serveur.** Au scan suivant, Git Exchange récupère ce
   candidat, vérifie son digest de contexte et la filiation GitHub réelle,
   puis publie l'artefact canonique append-only `copilot-orientation.json`
   (rôle v2 `copilot_orientation`). Un scan ultérieur relit cet artefact
   canonique et son prédécesseur exact, puis adresse à Poubelle une requête
   d'intake typée par `CELL_MESSAGE`. Poubelle vérifie l'Issue humaine et la
   filiation, persiste le snapshot et l'intake dans PostgreSQL avec readback,
   puis émet l'invocation durable `sdf.intake.invoke` au SDF. Le SDF démarre
   son analyse scientifique pré-admission ; aucun rapport séparé n'est
   transmis au Scheduler.

Le watcher Git est un lecteur périodique et un validateur de transport ; il
n'est ni un planificateur ni un arbitre. Les échanges ne reposent sur aucun
webhook entrant, endpoint HTTP, secret HMAC ou transition obligatoire de
statut ProjectV2. Les erreurs temporaires sont reprises au scan suivant. Les
artefacts restent append-only et leurs références, digests, cycles et
provenances sont conservés.

Les deux Issues ont des rôles distincts : l'Issue initiale porte la demande et
son intention opérateur ; l'Issue de réponse porte l'instantané du serveur
utilisé par Copilot. La réponse est rattachée directement à la racine, même
lorsque l'Issue source est elle-même une sous-Issue. La hiérarchie est vérifiée
par les interfaces GitHub de parenté ; un simple numéro, un titre ou une
appartenance au board ne constitue pas une preuve de filiation.

Les protocoles v1 `copilot-initial.json` → `server-response.json` →
`copilot-refined.json` et `copilot-server-plan.json` restent lisibles pour
les cycles historiques. Le parcours nominal nouveau utilise les rôles v2
`server_context` puis `copilot_orientation`, liés par digest. Les deux
protocoles ne doivent pas être mélangés ni faire dépendre l'identité durable
d'un ProjectV2.

**Résultat attendu :** Issue initiale → artefact Copilot initial → collecte
cellulaire → nouvelle Issue enfant de réponse serveur → artefact
`server_context` → GitHub Actions/Copilot → candidat d'orientation → artefact
canonique `copilot_orientation` → GitExchange → Poubelle (vérification,
persistance et readback) → invocation SDF → analyse scientifique pré-admission.

### Identité durable et compatibilité

Le contrat `GitHubIssueProjectLineage` et les snapshots v2/v3 utilisent
`repository + root_issue_ref` comme identité ; ProjectV2 reste facultatif.
Les cycles sont chaînés par révisions SQL. Les anciennes écritures v1 restent
lisibles sans être réécrites. Chaque artefact conserve séparément l'Issue
source et l'Issue résultat ; l'Issue résultat doit être un enfant direct de la
racine vérifiée.

Le snapshot durable conserve la demande initiale, le contexte de réponse, le
candidat Copilot, les digests, le commit source, le cycle, la proposition et
son état d'approbation. Une orientation reçue est toujours `proposed` ;
aucune réception Git, création d'Issue ou modification de colonne ne vaut
approbation.

### Composition runtime

La collecte et le retour Git Exchange sont portés par
`GitExchangeComponent`, enregistré dans la composition canonique
`build_autonomous_scheduler()`. Le composant utilise le `ContextRequestHandler`
et les interfaces cellulaires existantes ; il ne lit pas directement les
internes des composants et ne crée ni agrégateur, ni manager, ni Scheduler
parallèle. L'intake et la persistance réutilisent `PostgreSqlCellClient` par Poubelle
et l'autorité SQL existante ; GitExchange reste le transport des artefacts et
des requêtes d'intake. Les observations Cell Lens restent passives.

La suite de la recherche (plan détaillé, arbitrage serveur, qualification,
construction du contexte de tâche et admission des tâches) demeure séparée.
L'orientation Copilot donne une direction et des candidats ; le Scheduler B
vérifie les capacités déclarées, disponibilités, ressources, politiques et
autorisations avant toute exécution.

## 02. Communication à la demande et état propre des composants

Des contrats d'instantané et un agrégateur d'évaluation scientifique sont présents. Le contrat `missipy.cell_state.v1` et le pont EventBus → Cell Lens acceptent maintenant les publications cellulaires riches en plus des observations historiques `missipy.cell.v1`. Les messages ordinaires `CELL_MESSAGE` ne sont pas interprétés comme des états cellulaires. Cette première intégration ne prouve pas encore que les composants métiers publient effectivement leur état. Le modèle cible combine les réponses à la demande et les publications autonomes des composants. Chaque composant reste propriétaire de ses informations et peut les transmettre à un destinataire précis, à KernelTelemetry ou en diffusion générale. La collecte réelle et son intégration au traitement serveur restent à démontrer.

**Objectif :** permettre au Scheduler d'interroger les composants sans leur imposer un registre central omniscient.

Composants :
- Scheduler
- Composants interrogés
- Interfaces de communication
- ControlProxy, lorsque le transport l'exige
- Message Journal, lorsque la traçabilité du transport l'exige

Chaque composant peut publier de sa propre initiative ou répondre à une demande les informations qu'il détient sur son fonctionnement. Les destinataires possibles sont un composant précis, KernelTelemetry ou l'ensemble des abonnés concernés :

- disponibilité et état de préparation ;
- capacités et limites ;
- capacités déjà réservées ou engagées ;
- compétences et types de traitement supportés ;
- interfaces et modes de communication ;
- état des échanges, erreurs, délais et fraîcheur des informations ;
- statistiques d'utilisation et résultats opérationnels.

Le Scheduler ne suppose pas qu'une information est connue si le composant ne l'a pas fournie. Une information absente, inconnue ou périmée reste explicitement inconnue ou périmée.

Le serveur peut agréger les informations reçues pour ses rapports opérationnels et pour sa réponse unique de cohérence au cadrage initial Copilot, sans transformer cette agrégation en autorité concurrente du Scheduler. Cette réponse doit distinguer les capacités vérifiées, les limites, les données manquantes et les représentations scientifiques réalisables ; elle ne déclenche pas l'exécution.

Les échanges internes ne nécessitent pas un nouveau canal de contrôle par défaut. Le noyau possède déjà un chemin de requête/réponse corrélée ; les échanges de travail s'appuient sur les contrats de commandes et de routes, les trames en zones `/dev/shm`, ainsi que les notifications et mécanismes de drainage existants. Pour les gros volumes, la cible est `memfd`, à raccorder au cycle de vie des routes et aux modules qui contrôlent les accès. `AF_UNIX / SOCK_SEQPACKET` et `SCM_RIGHTS` ne seront ajoutés que si un transfert de descripteur entre processus l'exige explicitement. Voir [Communication locale et espaces mémoire partagés](architecture/LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md).

Le dépôt possède déjà le raccord ControlProxy génération-aware au Scheduler B : `SCHEDULER_ROUTE_REQUEST` passe par le handler dédié et l'unique `RouteRuntimeManager`, avec leases et références par génération. Le transport local des composants reste EventBus + `DataHandle`/`MemfdDataBlock`. Le transport interprocessus `SCM_RIGHTS` n'est pas encore raccordé à un endpoint/worker installé. Le démarrage OpenRC lance le processus Python principal ; il ne supervise pas les composants.

**Résultat attendu :** chaque composant expose une interface de réponse exploitable ; le Scheduler peut demander les informations nécessaires au moment où il en a besoin, et les données volumineuses disposent de points d'entrée/sortie partagés sous contrôle.



Le même réseau cellulaire sert aussi aux échanges applicatifs qui font évoluer
le travail : demande de capacité à un autre composant, proposition d'une
nouvelle tâche, transmission d'un résultat ou demande de continuation. Ces
messages peuvent être adressés à un composant précis ou diffusés aux
destinataires concernés. Ils doivent porter l'identité du projet, sa révision
de contexte et leur corrélation.

Un composant peut proposer du travail ; il ne crée pas lui-même une tâche
exécutable et ne lance pas un autre composant en contournant le Scheduler. Le
Scheduler reçoit la proposition, vérifie les politiques, les dépendances, les
capacités et les budgets, puis décide de créer ou non la tâche dans le graphe
canonique. EventBus transporte la conversation et les références ; il ne
devient ni un ordonnanceur ni une autorité durable.

## 03. Sécurité, politiques et autorisations

**Objectif :** intégrer les mécanismes de sécurité prévus au parcours réel.

Composants :
- Policy Engine
- Policy Engine Runtime
- Policy Contracts
- Admission Control
- Authorized Adapters
- Audit et Provenance

Les règles de sécurité encadrent les opérations selon les contrats et frontières déjà prévus : accès aux systèmes, opérations permises, admission, lecture, proposition, approbation et mutation externe.

Cette étape doit auditer et raccorder les mécanismes présents dans le dépôt. Elle ne doit pas inventer une seconde autorité de permissions ni permettre à Copilot, à un laboratoire ou à un handler de contourner le Scheduler et les contrôles d'accès.

**Résultat attendu :** chaque opération sensible passe par les contrôles prévus et laisse les traces nécessaires.

## 04. Admission et distribution par le Scheduler

**Objectif :** transformer la demande en tâches exécutables et les affecter sous l'autorité unique du Scheduler.

Composants :
- PostgreSQL
- Scheduler
- Task Admission
- Task Graph
- Handler Catalog
- Dispatcher
- Handler Factory

Le Scheduler :
1. reçoit une demande ou une tâche durable ;
2. applique les politiques et contrôles d'admission ;
3. interroge les composants concernés pour obtenir leurs informations utiles ;
4. compare les compétences requises aux capacités annoncées ;
5. tient compte des réservations et des statistiques disponibles ;
6. décide de l'admission, de la priorité et de l'affectation ;
7. distribue la tâche au handler choisi.

Les composants décrivent leur état ; le Scheduler prend les décisions d'orchestration. Aucun registre ou orchestrateur parallèle n'est introduit.

**État du raccordement READY — 20 décembre 2026 :** le cycle durable transmet maintenant toutes les tâches `READY` au sélecteur PostgreSQL cellulaire. Celui-ci reconstruit les candidats depuis le snapshot et les dix descripteurs handler, lit le budget et l'inventaire une seule fois, calcule fairness sur l'ensemble, puis transmet au runner au plus une admission et son plan sans recalcul. Si tous les candidats sont différés ou rejetés, le tick reste inactif. La limite `max_admissions_per_cycle = 1` est propagée explicitement depuis `scheduler.ini` jusqu'à `SchedulerCanonicalCycleBound`, séparément de `max_task_steps`.

Ce raccordement des mécanismes est testé, mais l'admission de production n'est pas activée : les délais timeout, politiques retry, exigences concrètes des neuf profils de ressources et charges de budget des dix handlers doivent encore être configurés à partir de valeurs réelles. La fabrique `github_research_love_service.factories.execution_components` reste vide et `handler_admission.enabled = false`. Aucun chiffre synthétique de test ne doit être repris comme valeur de production. Voir [l'audit du raccordement admission READY](history/architecture/GITHUB_RESEARCH_LOVE_ADMISSION_REHYDRATION_AUDIT_R16_R67.md).

**Résultat attendu :** une tâche admise et affectée à un handler compatible, avec une décision durable et traçable.

## 05. Exécution et communication entre composants

**Objectif :** exécuter les tâches, transmettre les demandes et récupérer les résultats ou les erreurs.

Composants :
- Dispatcher
- Handlers
- Handler Execution
- Step Runner
- Continuation Store
- Adaptateurs
- ControlProxy
- Runtime
- PostgreSQL

Flux attendu :

```text
Scheduler
    → Dispatcher
    → Handler
    → Adaptateur / interface
    → Système cible
    → Résultat ou erreur
    → Handler
    → PostgreSQL
    → Scheduler
```

Les échanges doivent rendre identifiables le destinataire, l'interface utilisée, l'état de transmission, le résultat, les erreurs, les délais et les possibilités de reprise. Dans le processus local, EventBus transporte les messages cellulaires courts adressés ou diffusés et les événements observables ; il ne remplace pas le Scheduler pour les décisions d'exécution. Les échanges entre processus et le transfert éventuel de descripteurs `memfd` doivent être raccordés au mécanisme IPC réellement requis par la composition. `AF_UNIX / SOCK_SEQPACKET` et `SCM_RIGHTS` restent conditionnels à un besoin explicite, et ne sont pas imposés à tous les échanges. Les espaces `memfd` servent de buffers de données et de points d'entrée/sortie ; les modules dédiés gèrent leur création, attachement, détachement, libération et contrôle des accès (« vannes »). ControlProxy et les modules de routes gèrent l'état désiré, la matérialisation, les leases et le cycle de vie des routes déjà autorisées ; ils ne constituent pas une autorité de décision ni un canal de communication général. Aucun canal gRPC général n'est prévu.

### Décision verrouillée pour la clôture du point 05 — 17 décembre 2026

L'indépendance fonctionnelle d'un mécanisme ou d'un composant ne signifie pas
qu'il faut supprimer son interface cellulaire. La frontière est fixée ainsi :

- `PolicyEngine` est une décision pure d'autorisation : aucune dépendance à
  EventBus ou memfd, aucune inbox, aucun FD.
- `PriorityQueue` est une primitive interne sans abonnement EventBus. Elle
  conserve néanmoins les duplicatas memfd admis jusqu'à
  `get_with_data()` ; elle est découplée du bus, pas du transport local des FD.
- `Dispatcher` est un mécanisme interne de remise, pas une cellule ni un
  destinataire. Il utilise l'EventBus canonique et transmet les blocs admis.
- `Scheduler` reste l'autorité unique. `Scheduler.emit()` suit
  PolicyEngine → PriorityQueue → Dispatcher → EventBus. Les requêtes de service
  `ComponentProxyBase.request_cell()` et `Scheduler.request_cell()` vérifient
  PolicyEngine puis publient directement par EventBus, sans queue ni
  Dispatcher ; elles ne constituent pas une seconde admission de tâche.
- OpenRC, cgroups v2, les processus OS et les services externes restent à leur
  frontière système. VisPy lit les journaux/projections et ne devient pas un
  destinataire cellulaire. Le bridge Cell Lens observe passivement EventBus ;
  il ne reçoit pas les blocs memfd comme une cellule.
- KernelTelemetry et LinuxHardwareCollector conservent et actualisent leurs
  observations localement sans publication spontanée ; leurs sélections sont
  consultables sur demande. Ils restent des composants cellulaires.
  LocalProcess possède ses sous-processus, timeouts, annulations et nettoyages ;
  son interface d'appel reste cellulaire, mais la vie du groupe de processus
  n'est pas pilotée par EventBus. Le service peut avoir plusieurs appelants
  autorisés ; son parent hiérarchique unique conserve le placement et
  l'enveloppe de ressources partagée, sans cgroup distinct par appelant.
- Le chemin proxy des messages métier `CELL_MESSAGE` transporte une enveloppe
  JSON memfd ; les blocs binaires restent séparés et référencés par DataHandle.
  Les notifications compactes `CellState` adressées uniquement à
  `observer:cell-lens` sont l'exception d'observation sans FD. L'accès direct
  aux blocs binaires reste une capacité opt-in du composant, pas une exigence
  universelle du contrat `Component`.

L'audit du code confirme le transfert local memfd : EventBus duplique les FD
pour chaque destinataire ; PriorityQueue conserve les blocs admis ;
ComponentProxyBase acquiert et libère les références selon leur propriété.
Les tests existants couvrent notamment les pièces jointes de la file, la
rétention du proxy, les requêtes/réponses dans les deux sens et le nettoyage
des références. Les primitives SCM_RIGHTS/SO_PEERCRED existent, mais leur
raccordement à un endpoint/worker interprocessus et au cycle de génération
des routes n'est pas achevé.

**Validation Gentoo du 17 décembre 2026 :** après récupération du commit
`1fa0291f`, `ruff check tests/rules/test_core_eventbus_memfd_boundary_rule.py`
passe sans diagnostic et les cinq suites ciblées
(`test_core_eventbus_memfd_boundary_rule.py`,
`test_priority_queue_memfd.py`, `test_policy_engine.py`,
`test_component_proxy.py`, `test_cell_message_memfd.py`) donnent
`39 passed` en 0,27 s. Cette validation confirme le verrouillage process-local
sur l'environnement Gentoo. Le contrôle `git diff --check` n'est pas inclus
dans le résultat rapporté ; la validation du raccordement des routes reste
séparée.

**Portée de la clôture :** la séparation des responsabilités et le transport
cellulaire memfd process-local sont verrouillés. Cela ne clôt pas à lui seul
l'étape 05 entière : le raccord Scheduler/ControlProxy/RouteRuntimeManager,
la liaison bail↔génération, le drainage/révocation et le traitement complet
des mises à jour/suppressions de routes restent des critères de clôture
runtime distincts. Aucune nouvelle queue, aucun bus, aucun PolicyEngine,
aucun proxy ni manager supplémentaire ne doit être ajouté pour les achever.

Références : [Noyau et Scheduler](architecture/KERNEL_AND_SCHEDULER.md),
[Transport cellulaire](architecture/CELLULAR_MESSAGE_TRANSPORT.md) et
[Communication locale et espaces mémoire](architecture/LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md).



Le dépôt contient déjà une chaîne historique de préparation des routes : état désiré ControlFS, tick explicite ControlProxyPump, matérialisation mmap, statut actif, leases et cycle de génération (`candidate → active → draining → closed → cleanup`). Cette chaîne historique de routes n'est pas encore raccordée au transport memfd process-local déjà disponible ni aux primitives SCM_RIGHTS interprocessus. Le reconciler RouteProxy reste un plan dry-run, le pump reporte les suppressions/mises à jour, et le démarrage OpenRC du processus Python principal ne démontre pas le raccordement de cette chaîne au Dispatcher/Scheduler (OpenRC ne supervise pas les composants). L'étape doit donc réutiliser ces modules, choisir un cycle de génération canonique et achever leur raccordement avant de considérer les ouvertures/fermetures comme opérationnelles. L'audit de composition montre que la fondation OpenRC construit un Dispatcher vide, que le bundle installé ne l'expose pas comme port et que le service n'enregistre pas `ControlProxySchedulerRouteRequestHandler`. Le handler du `RouteRuntimeManager` et le handshake historique restent deux chemins distincts ; ils ne sont pas raccordés en un parcours unique. Le raccordement doit enregistrer le handler dans le Dispatcher canonique, construire un seul manager de routes, puis faire déléguer le handler existant au cycle de générations et prouver le drainage/révocation avant nettoyage. Attention : `RouteRuntimeManager` ne pilote actuellement pas `RouteLease`, tandis que l'ancien handshake crée un bail rattaché à l'ancien statut actif. Le bail devra être rattaché à une génération précise avant de fusionner ces chemins ; le `lease.json` indexé uniquement par route ne prouve pas la libération des consommateurs d'une génération donnée. Voir [Communication locale et espaces mémoire partagés](architecture/LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md).

**Résultat attendu :** les tâches peuvent être exécutées, suivies, persistées et reprises sans perdre l'autorité du Scheduler.

### État du raccordement transactionnel PostgreSQL cellulaire — r16-r69

Le claim/reprise de commande, la lecture et la promotion de continuation, le
lancement et la clôture du handler utilisent maintenant le même
`PostgreSqlCellClient` sur le `CELL_MESSAGE` existant. Le composant PostgreSQL
conserve le binding, la connexion et les transactions ; aucun store SQL ou
gestionnaire transactionnel parallèle n'est transmis au runner. Le lancement
reste atomique avec ses réservations et budgets. La clôture persiste le résultat,
l'échec ou l'interruption dans une transaction unique. La réservation n'est
libérée dans ce commit que si le reçu confirme la fermeture effective du
handler. Si `close_succeeded=false`, l'issue métier est persistée mais la
réservation reste active et le compteur de ressource reste réservé ; le reçu
porte `released_at=''`. Un rejeu restitue le reçu initial sans nouvelle
insertion ni seconde libération.

**Validation du parcours nominal PostgreSQL :** sur `bareaux`, le
17 décembre 2026, `git diff --check`, Ruff et le test live
`AUTODOC_RUN_POSTGRESQL_INTEGRATION=1 pytest -q
tests/context/test_love_postgresql_live_scheduler_execution_0287.py` ont réussi
(`1 passed`). Ce test prouve le lancement cellulaire, l'exécution d'un handler
factice, le commit terminal, son rejeu et les états SQL du budget/de la
réservation. Il ne prouve pas une reprise après crash.

**Migration du schéma de lancement r16-r31-r2 :** l'ajout de `provider_ref` et `execution_boundary` est une migration additive exécutée par `install_love_postgresql_schema()`, pas par l'ouverture normale du binding. Le test live opt-in appelle explicitement cet installateur idempotent avant
d'ouvrir le binding afin de mettre à niveau une base déjà installée. Ce
parcours a été exécuté sur `bareaux` le 17 décembre 2026 et a réussi
(`1 passed`). L'ouverture normale du binding ne réalise aucun DDL.

**Évolution publiée r16-r31-r2 — identité du provider de tentative :** le
`SchedulerHandlerBinding` résolu fournit maintenant `provider_ref` et
`execution_boundary`. Ces valeurs entrent dans le digest de l'identité de la
tentative, traversent le `PostgreSqlCellClient` existant et sont contrôlées
puis persistées dans `scheduler_task_attempts` par le même commit atomique
que tâche, budget et réservation. Les frontières typées sont
`in_process`, `local_process` et `remote_service`. Les anciens enregistrements
sont migrés avec la valeur `unknown` : leur frontière n'est pas devinée.
Les handlers Love déclarent le provider natif collaboratif distinct du
laboratoire, et les dispatchs contrôlent l'identité présente dans le reçu.

Validation locale rapportée sur `bareaux` : les 55 tests ciblés ont réussi
(`55 passed`) et le test PostgreSQL live a réussi (`1 passed`) ; le tri final
de `__all__` a ensuite été validé par Ruff. La tranche présente ajoute un
garde-fou : lorsque la fermeture du handler n'est pas confirmée, le résultat
terminal est persisté sans libérer la réservation. Ses nouveaux tests restent
à exécuter après pull.

**Évolution r16-r69 — inventaire des tentatives RUNNING :** le composant
PostgreSQL expose maintenant `scheduler.handler_execution.recovery.scan`
sur le même `CELL_MESSAGE`, via `PostgreSqlCellClient.scan_running_attempts()`
et le contrat typé `SchedulerHandlerRecoveryCandidate`. La lecture est bornée
(1 à 256 éléments), limitée au Scheduler demandeur et sélectionne les tentatives
toujours `RUNNING` sans commit terminal. Le scan restitue également
l'identité Linux conservée dans le reçu de lancement lorsque la tentative est
`in_process`. Les anciens reçus, antérieurs à cette migration, et les
tentatives des frontières externes sans identité Scheduler restent sans preuve
exploitable ; elles demeurent inspectables mais inconnues. Le scan restitue aussi
l'état courant de la tâche, de la réservation et de la commande, afin de rendre
visibles les incohérences plutôt que de les masquer. Cette opération reste
strictement descriptive : elle ne modifie ni tentative, ni tâche, ni
réservation, ne demande pas au provider de s'arrêter et n'autorise aucune
relance.

La preuve de disparition d'une incarnation `in_process` est maintenant
raccordée dans le code : le reçu de lancement conserve le boot ID, le PID et le
`starttime` du processus Scheduler ; le scan les retourne dans sa jointure
existante. Après redémarrage, la primitive Linux partagée distingue l'ancienne
incarnation d'un PID réutilisé. Une incarnation toujours vivante donne
`active`, une observation ambiguë donne `unknown`, et seule une disparition
prouvée par les métadonnées noyau peut fournir `closed` au commit transactionnel.
Aucun timeout, aucune expiration de réservation et aucune annulation de
coroutine ne déclenchent seuls libération et relance.

La preuve reste ouverte pour les frontières externes réellement utilisées.
OpenRC possède le contrôle système de la session Scheduler : PID file protégé,
validation du processus et de sa ligne de commande, placement dans
`/missipy.autodoc/scheduler` et nettoyage cgroups v2 via `cgroup.kill`
puis attente de `populated=0`. LocalProcess possède le cycle borné du groupe
de processus et la collecte des flux. Il faut relier les preuves du propriétaire
LocalProcess et du provider distant à leurs tentatives avant leur commit
transactionnel. Aucun heartbeat, ProcessManager, seconde table de sessions ni
cgroup par tentative ne doit être créé pour refaire ces fonctions.

L'identité `in_process` est liée dans le digest du reçu de lancement et
conservée dans les colonnes additives `scheduler_process_boot_id`,
`scheduler_process_pid` et `scheduler_process_start_time_ticks` de la table
existante. L'ajout des colonnes se fait à l'initialisation/migration explicite
du schéma ; l'ouverture runtime ne réalise aucun DDL. Les champs historiques
vides/zéro restent inconnus et ne sont jamais reconstruits depuis le PID
courant. Les tests de cette tranche sont à exécuter après pull.

## 06. Recherche, contexte et collaboration des laboratoires

**Objectif :** faire travailler ensemble les capacités de recherche, le premier spécialiste SDF et les laboratoires, puis rendre le parcours de recherche durable et adaptatif.

Composants :
- Context Engine
- PostgreSQL
- E5
- OpenVINO
- Qdrant
- Research Tools
- Research Scientists et aptitudes portables
- SDF — spécialiste de cadrage scientifique initial
- Laboratory Framework et Laboratories
- SpecialistTaskPlan et SpecialistLaboratoryMessageV2
- Handler Catalog
- ResearchSpecialistSchedulerGraphProjection
- ResearchProbabilityAssessment et ResearchPortfolioPolicy

### 06.0 Espace de travail, sérialisation et reprise — décision d’architecture

Le modèle de référence reste : (1) espace de travail vivant en Python pour
les instances de spécialistes/composants, leurs objets enfants, données
intermédiaires et contexte de travail ; (2) PostgreSQL pour les autorités
Scheduler B, les checkpoints cohérents, les reçus d'effets externes et les
résultats/provenances durables ; (3) mémoire scientifique et contexte projet
pour les expériences/connaissances sélectionnées et les révisions validées.
Un objet Python n'est pas persisté du seul fait de son existence. Les objets
internes peuvent être inclus dans un snapshot racine ; les références SQL
individuelles sont réservées aux objets partageables, auditables ou
reprenables indépendamment.

Les contrats disposent déjà de plusieurs mappings et codecs :
`ResearchScientist`, ses enregistrements append-only,
`SpecialistTaskRequest`, `SpecialistTaskPlan`, les contrats SDF et les
checkpoints. Cela ne prouve pas la sérialisation de toutes les instances
runtime. Les instances de spécialistes en visite et les composants utilisés
doivent être réhydratables par les factories/compositions existantes ; les
gateways, proxies, EventBus, connexions, modèles, processus et handles natifs
sont réinjectés, jamais sérialisés comme objets Python bruts.

La mise en œuvre de cette décision est subordonnée au plan directeur
[FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md](architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md) :
en phase 1, auditer et sérialiser uniquement les éléments indispensables au
snapshot/reprise d'une requête complète basique ; en phase 2, généraliser aux
instances multiples, aux graphes multi-spécialistes et multi-laboratoires et
aux contextes étendus. Les enfants internes restent dans le snapshot racine
sauf besoin démontré de partage, audit, provenance ou reprise indépendante.
Cette priorité évite de faire de la sérialisation générique un préalable au
premier service fonctionnel.

### 06.1 Modèle commun des spécialistes et SDF

Le modèle commun repose sur ResearchScientist, ses aptitudes techniques et scientifiques, ses connaissances, ses expériences append-only, ses qualifications à la demande, LaboratoryVisitRequest, SpecialistTaskPlan et SpecialistLaboratoryMessageV2. L'identité du scientifique est portable et n'appartient à aucun laboratoire. Une visite rattache une mission à un laboratoire donné ; elle ne transfère ni l'identité ni l'expérience accumulée.

Le SDF est le premier spécialiste construit sur ce modèle. Il construit lui-même les laboratoires adaptés à chaque recherche : il assemble les capacités, composants exécutants standards, providers/logiciels réellement disponibles, contrats I/O, budgets, contraintes et dépendances utiles. La Gare ne construit pas ces laboratoires ; elle compose les spécialistes racines et les composants standard qu'ils possèdent. Le SDF examine l'objectif et les contraintes, consulte les capacités et avis réellement joignables, compare les évaluations et produit un plan scientifique consolidé. Cette composition reste pré-admission ; Scheduler B contrôle le cycle de vie des composants et tout lancement.

Le SDF peut construire plusieurs variantes, solliciter des critiques croisées, utiliser plusieurs modèles d'IA et outils scientifiques, et explorer récursivement les plans par recherche arborescente, simulations Monte-Carlo ou optimisation multiobjectif lorsque ces méthodes sont justifiées. Ces appels et itérations sont bornés par un budget, une profondeur/quantité d'exploration et des critères d'arrêt explicites. Les résultats conservent leurs dimensions de score séparées, leurs preuves, leur provenance, leur méthode d'évaluation, leur date, leur confiance et leurs incertitudes ; un score d'IA ne vaut pas une mesure ou une validation expérimentale.

Le résultat du SDF est une proposition structurée : variantes examinées, choix ou alternatives non dominées, laboratoires construits pour la recherche, association explicite de chaque plan à son `laboratory_ref`, capacités/components/providers et versions, contrats I/O, lots de travail, dépendances, spécialistes candidats, critères de réussite, livrables, budgets indicatifs, preuves, inconnues et justification. Il ne réserve aucune ressource, ne qualifie pas lui-même un spécialiste pour une visite et n'autorise aucun lancement.

Le SDF intervient au cadrage initial seulement. Il n'est pas le superviseur permanent des recherches et ne participe pas automatiquement à chaque boucle de résultats. Les autres spécialistes réutilisent le même modèle de coopération, consultation, évaluation et production de plans, avec des missions propres à leur domaine ; leur participation est déclenchée par les besoins des tâches et les décisions du Scheduler.

### État d'implémentation SDF

Le premier incrément de code ajoute les contrats SDF et un moteur d'exploration bornée avec évaluations multidimensionnelles, consultations sourcées et frontière de Pareto. `SDFResearchGateway` est uniquement le port interne injecté dans ce moteur pur ; il ne désigne aucun composant ou service runtime. Le composant racine SDF construit maintenant des blueprints de laboratoires pré-admission dans son graphe de travail vivant depuis les catalogues cellulaires, les contextes live de ses deux exécutants Love et son descripteur Gare. Cette tranche ne crée pas encore de `ResearchSpecialistPlanBinding` : le mapping HandlerCatalog (type Python de commande, capability et version), sa composition dans le Scheduler B canonique, les profils de ressources, le gateway réel, l'appel à `analyze()` et la persistance/readback de la recherche restent à démontrer. Le statut reste bloqué avant admission.

### 06.2 Autorité et séparation des deux boucles

La chaîne d'entrée est : proposition Copilot validée par Git Exchange → analyse initiale SDF et consultations → plan consolidé → contrôles de politique et d'autorisation → admission par Scheduler B. Copilot et SDF restent consultatifs. Une qualification scientifique, un score de faisabilité, une recommandation de laboratoire ou un plan spécialiste ne sont jamais une autorisation d'exécution.

Scheduler B, construit par build_autonomous_scheduler(), reste l'unique autorité pour l'admission, les priorités, le graphe exécutable, les réservations, le lancement, la continuation, la reprise et l'annulation. Le SDF ne possède ni Scheduler, ni queue, ni Dispatcher, ni registre, ni store ou orchestrateur parallèle.

Deux boucles ne doivent pas être confondues :
- **Exploration initiale SDF** : comparaison et amélioration récursive de variantes avant l'admission du processus.
- **Évolution de recherche** : évaluations probabilistes produites à partir des résultats réels, puis arbitrage par ResearchPortfolioPolicy et SchedulerTaskAdmissionPlanner pendant la recherche.

La seconde boucle reste active après le départ du SDF et n'est ni remplacée ni pilotée en permanence par lui.

### 06.3 Raccordements et ordre de réalisation

1. Finaliser le modèle commun, les contrats d'entrée/sortie, l'identité durable et le profil de mission du SDF.
2. Composer un composant E5 standard dédié au SDF, propriétaire de son identité, de sa configuration, de ses profils et de sa mémoire ; réutiliser le pipeline E5 existant. Les profils sont des contrats de données, pas des composants autonomes par rôle mémoire. Chaque autre spécialiste consommateur possédera sa propre instance E5.
3. Raccorder Qdrant comme composant de service global partagé dans OpenRC, avec binding qdrant-client réel et `PostgreSqlSpecialistMemoryScopeAuthorizer`. Étendre dans ce composant unique la sélection multi-espaces/collections compatibles ; conserver provenance et références SQL, séparer provisoire/validé et reconstruire depuis PostgreSQL. Une recherche vectorielle retrouve des candidats ; elle ne valide ni connaissance ni preuve.
4. Raccorder la capacité générative au chemin d'inférence existant (`InferenceRequest`, `InferenceAdapter`, `BackendRegistry`, `InferenceRequestHandler` et EventBus), avec un profil `generation` distinct du profil E5. Composer une instance `LLMAccessComponent` indépendante par modèle génératif activé, chacune avec son runtime, son `BackendRegistry` et son `InferenceAdapter`. La commande cellulaire confirme le `model_ref` servi par l'instance destinataire ; qualifier un backend/pipeline GenAI réellement installé. Ne créer ni second bus ni orchestrateur LLM parallèle.
5. Faire implémenter par le composant racine SDF le port interne `SDFResearchGateway` avec ses clients cellulaires : réception, contexte, rappel E5/Qdrant avec réhydratation SQL, consultations cellulaires, analyses LLM sourcées, évaluations multidimensionnelles, variantes bornées et plan consolidé. La composition initiale des blueprints de laboratoires est présente. Le binding Scheduler doit fournir pour chaque tâche le type Python de commande, la capability, la version positive et les contrats I/O exacts ; le `SchedulerHandlerCatalog` doit être réellement composé dans le Scheduler B canonique avant validation/projection. Les profils de ressources restent à résoudre. Une sortie LLM reste une proposition et ne vaut jamais résultat expérimental ni autorisation.
6. Raccorder le retour du SDF au chemin d'autorisation et de commande durable, sans transformer une proposition en commande autorisée implicitement.
7. Composer le `SchedulerHandlerCatalog` immuable et sa fabrique dans le Scheduler B canonique, avec un type de commande et un handler SDF dont le dispatch cellulaire vise les composants standards après admission ; ne pas réutiliser les bootstraps GitHub Research Love historiques. Ensuite, raccorder les plans validés au catalogue actif, projeter tous les plans dans un unique SchedulerTaskGraph et persister ce graphe via la continuation SQL canonique.
8. Raccorder les providers de laboratoires aux handlers admis, vérifier les logiciels réellement installés, et assurer le cycle de vie des processus externes, les checkpoints et l'annulation.
9. Raccorder les évaluations des laboratoires/spécialistes, leurs preuves et leur calibration à ResearchProbabilityAssessment et ResearchPortfolioPolicy.
10. Raccorder les révisions de contexte aux tâches/tentatives réelles et intégrer les changements aux frontières sûres des calculs.
11. Valider le parcours complet sur le Scheduler B installé, y compris disponibilité réelle des modèles, recherche/réhydratation, inférence, multi-laboratoires, provenance, persistance, reprise et évolution probabiliste.

Neuf composants génériques de laboratoire sont enregistrés dans Scheduler B : mécanique analytique, physique, dessin technique, mathématiques, production de rendu, dessin/illustration, vidéo, schémas et musique. Chaque instance reçoit depuis `ApplicationConfiguration.components` son profil déjà chargé dans `components.ini [laboratories]`, expose ses capacités et sonde les logiciels déclarés. Ces composants constituent un catalogue cellulaire dont le SDF se sert pour construire ses laboratoires de recherche ; ils ne sont pas eux-mêmes neuf providers prêts à exécuter. Ils restent derrière leur ComponentProxy et répondent par l'EventBus canonique. Les logiciels détectés ne sont pas automatiquement exécutés ; les providers de domaine doivent être raccordés aux handlers et aux tâches admises par Scheduler B.

Les laboratoires collaborent au moyen de leurs interfaces et contrats. Ils peuvent partager des résultats par PostgreSQL : un laboratoire peut donc lire une version persistée qui n'est pas le tout dernier état en mémoire ou en cours de production chez un autre laboratoire.

Les échanges doivent conserver :
- l'identité de la donnée ;
- sa date et sa version ;
- sa provenance ;
- son état de fraîcheur ;
- les références permettant de retrouver la donnée durable.

La fraîcheur requise dépend de la tâche. Une donnée persistée plus ancienne peut être acceptable pour une synthèse ou une collaboration asynchrone ; elle ne doit pas être présentée comme l'état instantané d'un autre laboratoire.

PostgreSQL demeure l'autorité des connaissances durables et validées. Qdrant fournit le rappel sémantique ; une recherche peut commencer par Qdrant et les éléments durables retenus sont réhydratés/vérifiés depuis SQL lorsque nécessaire. Pour les écritures, l'enregistrement SQL précède uniquement la projection durable des connaissances validées. Les entrées exploratoires provisoires doivent être isolées, explicitement qualifiées et bornées ; elles ne valent jamais validation. Le profil E5 canonique reste en 384 dimensions.

E5/OpenVINO est porté par un composant standard dédié à chaque spécialiste consommateur, et non par un service E5 global partagé. Chaque spécialiste possède ses profils E5 et sa mémoire propres ; les profils sont des contrats, pas des composants par rôle mémoire. Les composants non spécialistes ne reçoivent pas automatiquement une copie de ces mémoires. Une recherche inter-spécialistes ou collective est explicitement autorisée et interroge les profils concernés avec leurs encodeurs respectifs. Les composants de traitement non textuel conservent leurs formats et algorithmes natifs : E5 n'est pas un encodeur vidéo, géométrique ou numérique universel. Toute extraction textuelle ou descriptive préalable relève du composant spécialisé qui connaît le format.

Le dépôt possède déjà des briques à réutiliser : contrats `InferenceRequest`/`InferenceResult`, `InferenceAdapter`, `BackendRegistry`, `InferenceRequestHandler`, backend/runtime OpenVINO, pipeline E5, adaptateur asynchrone E5 et adaptateur de spécialiste LLM à exécuteur injecté. Leur présence ne prouve pas la composition active dans `build_autonomous_scheduler()` ni l'exécution d'une génération LLM réelle. L'étape 5 doit auditer puis compléter ces raccordements et leurs profils ; elle ne doit pas recréer ces contrats ou adapters en parallèle. Le runtime OpenVINO générique et l'adaptateur LLM injecté ne suffisent pas, à eux seuls, à prouver un pipeline de génération OpenVINO GenAI opérationnel.

La séparation des capacités IA est explicite :
- **OpenVINO Runtime** est le moteur local d'exécution des modèles compatibles ; **OpenVINO GenAI** fournit les pipelines génératifs. Ce sont des runtimes, pas des modèles ni des autorités métier.
- **E5** est le modèle d'embedding. Il transforme une requête ou un passage textuel en vecteur ; il ne rédige pas, ne raisonne pas et ne produit pas d'évaluation scientifique. Son profil est distinct et versionné.
- **Qdrant** indexe les vecteurs et leurs métadonnées/références. PostgreSQL conserve les objets, textes, versions, preuves et décisions faisant autorité. Les résultats Qdrant sont réhydratés et vérifiés à partir des références durables ; une projection peut être reconstruite.
- **Le LLM** est un modèle génératif sollicité pour interpréter le contexte, comparer des hypothèses, formuler des critiques, synthétiser des consultations et produire des plans candidats structurés. Il peut être choisi parmi plusieurs modèles configurés, mais chaque résultat doit identifier le modèle, sa version, les paramètres et le contexte utilisés.
- Les profils embedding et generation partagent éventuellement le runtime OpenVINO mais ne partagent ni leurs contrats métier ni leurs paramètres. Un modèle génératif absent ou indisponible ne doit jamais être simulé par E5 ni par une réponse de sonde de capacité.
- Les appels sont déclenchés et bornés sous l'autorité du Scheduler B. EventBus transporte les commandes/réponses/corrélations ; les contenus volumineux utilisent memfd/DataHandle. Le cycle de vie du modèle (chargement, disponibilité, concurrence, mémoire, délais, annulation et libération) est exposé par le composant propriétaire.
- Les prompts, références de contexte, versions de modèles, paramètres, budgets, sorties, erreurs et évaluations sont traçables. Les données durables et preuves sont écrites dans PostgreSQL ; Qdrant n'est mis à jour qu'en projection selon les règles de validation. Une génération IA n'est ni une mesure de laboratoire, ni une preuve expérimentale, ni une autorisation d'exécution.


**Résultat attendu :** un parcours initial Copilot → SDF → Scheduler B → laboratoires/spécialistes, puis une recherche durable, actualisable et adaptative, sans orchestrateur parallèle.
## 07. Résultats, preuves et synthèse

**Objectif :** consolider les résultats produits pendant la recherche.

Composants :
- Evidence Aggregation
- Provenance
- Digest Deduplication
- Contradiction Detection
- Liaison Synthesis
- PostgreSQL
- Qdrant

Les résultats des handlers et des laboratoires sont rassemblés, reliés à leur provenance, dédupliqués et confrontés. Les preuves et décisions durables sont conservées dans PostgreSQL ; Qdrant peut en fournir une projection de rappel.

Le périmètre exact du passage obligatoire par chacun de ces composants reste à confirmer par l'audit des parcours existants. La roadmap ne présume pas que toutes les requêtes nécessitent systématiquement toutes les formes d'agrégation.

**Résultat attendu :** des résultats traçables et une synthèse exploitable, avec les contradictions et incertitudes conservées au lieu d'être masquées.

## 08. Recherche adaptative pilotée par le Scheduler

**Objectif :** permettre au Scheduler de faire évoluer le graphe de recherche selon les observations et les résultats.

Composants :
- Scheduler
- Task Graph
- Context Engine
- Research Statistics
- Cell Statistics
- Component Usage Statistics
- Resource Reservations
- PostgreSQL

Le Scheduler exploite les retours des tâches pour :
- mesurer couverture, fréquence, nouveauté, rendement et incertitude des cellules ;
- repérer les cellules ou régions sous-représentées ;
- réévaluer l'intérêt des branches de recherche ;
- réviser les priorités ;
- abandonner explicitement une branche devenue peu intéressante ;
- préserver les tâches indépendantes ;
- réaffecter les travaux selon les capacités et réservations disponibles.

Deux familles de statistiques restent distinctes :
- **statistiques de recherche/cellules** : couverture, fréquence, nouveauté, résultats, incertitude et évolution des branches ;
- **statistiques d'utilisation des composants** : tâches traitées, durée, occupation, attente, succès, échecs, indisponibilités et erreurs de communication.

Les décisions, justifications, états et possibilités de reprise sont persistés dans PostgreSQL. La charge logique est calculée à partir des tâches, files, budgets et réservations du Scheduler, et non déduite des seules mesures matérielles.

**Résultat attendu :** un graphe de recherche évolutif dont le Scheduler reste l'unique autorité.

## 09. Observation, statistiques et rapport opérationnel périodique

**Objectif :** observer le fonctionnement réel des composants et publier régulièrement leur état d'utilisation dans Git.

Composants :
- EventBus
- EventBus Cell Lens Bridge
- Cell Observation Journal
- Cell Snapshot
- Cell Lens
- PassiveSupervisor
- VisPy
- Hardware Collector
- Hardware Contracts
- Component Usage Statistics
- Operational Report
- Git Publisher

Les composants publient leurs informations cellulaires selon leur activité et leur charge. Ils peuvent s'adresser directement à un composant, diffuser à tous ou transmettre à KernelTelemetry ; aucun destinataire n'est obligatoire. EventBus transporte ces messages et les événements observables sur une même infrastructure. Il ne commande ni le Scheduler ni les composants. Cell Lens, PassiveSupervisor et VisPy observent et représentent les informations sans décider.

Le rapport opérationnel doit notamment présenter :
- les composants actifs, prêts, occupés, indisponibles ou inconnus ;
- les capacités et réservations communiquées par les composants ;
- les statistiques d'utilisation et d'exécution ;
- les durées, attentes, succès, échecs et indisponibilités ;
- les erreurs et états de communication ;
- les observations matérielles, séparées de la charge logique du Scheduler ;
- les horodatages, la fraîcheur et les lacunes de collecte.

**Cadence cible :** le serveur pousse dans le dépôt Git un nouvel état de rapport toutes les 30 secondes. Ce flux périodique est indépendant des branches, commits et pull requests utilisés pour livrer le résultat d'une requête.

Les contrats HardwareSample et HardwareCell sont alimentés par LinuxHardwareCollector. KernelTelemetry et LinuxHardwareCollector produisent désormais chacun des états `missipy.cell_state.v1` et les publient en broadcast sur EventBus, sous leur propre identité. Le Scheduler ne fabrique pas ces états : il démarre et arrête les producteurs dans le cycle de vie du processus. LinuxHardwareCollector conserve son dernier échantillon ; le rapport opérationnel lit ce snapshot pour éviter une seconde collecte matérielle au même cycle. Les cellules CPU et mémoire gardent la capacité Scheduler explicitement inconnue.

**Résultat attendu :** un historique Git périodique du fonctionnement et de l'utilisation du serveur, sans transformer les outils d'observation en contrôleurs.

**État du code — première tranche raccordée, étape non clôturée :**

- Le Scheduler possède une tâche périodique distincte de son horloge ContextEngine, avec une cadence par défaut de 30 secondes.
- La collecte à la demande existante reste disponible pour obtenir un état ponctuel. Elle ne constitue pas le canal général de communication cellulaire : les composants peuvent aussi publier leurs propres informations via EventBus.
- La tâche périodique assemble les sources qui lui sont explicitement raccordées, relève les mesures matérielles disponibles et publie un événement d'observation `OPERATIONAL_REPORT`.
- `ComponentProxy` expose des compteurs propres à sa frontière de dispatch (opérations démarrées, réussies, échouées, en cours et durées). Ces mesures décrivent le proxy et ne remplacent pas les statistiques cellulaires que chaque composant doit produire lui-même.
- Le collecteur Linux lit `/proc/stat` et `/proc/meminfo`, puis produit des `HardwareSample` et `HardwareCell`. Les métriques CPU et mémoire physiques sont séparées de la capacité Scheduler, laissée explicitement inconnue. Le premier échantillon CPU reste partiel tant qu'une base de comparaison n'existe pas.
- Le rapport est assemblé sous le schéma `missipy.server.operational_report.v1`. Le publisher Git écrit un instantané JSON dans un worktree configuré, crée un commit limité à ce fichier et pousse la branche configurée. Il refuse un worktree sur une autre branche ou contenant déjà des changements indexés.

La composition installée tente de raccorder ces briques au Scheduler canonique ; ce raccordement doit échouer explicitement si le port de rapport n'est pas exposé, plutôt que d'être ignoré silencieusement. La publication Git reste inactive tant que `AUTODOC_OPERATIONAL_GIT_WORKTREE` et `AUTODOC_OPERATIONAL_GIT_BRANCH` ne sont pas tous deux configurés ; `AUTODOC_OPERATIONAL_GIT_REMOTE` et `AUTODOC_OPERATIONAL_GIT_PATH` sont facultatifs. Le chemin par défaut est `autodoc/operational/server-report.json`.

**Première tranche de producteurs cellulaires :** KernelTelemetry publie les compteurs queue/dispatch et LinuxHardwareCollector publie deux cellules matérielles (CPU et mémoire) via `CELL_MESSAGE`. Le pont Cell Lens existant reconnaît le contrat riche et peut conserver ces états dans le journal lorsqu'il est démarré ; son démarrage dans la composition installée reste à raccorder. Des tests ciblent la publication individuelle et le démarrage/arrêt par le Scheduler, mais ils n'ont pas encore été exécutés dans cette session.

**Limites restantes :** les contextes retournés ne sont pas encore normalisés systématiquement en `ServerComponentStateSnapshot` ; les capacités, réservations, états de communication et statistiques métier par composant dépendent toujours de ce que chaque composant expose. Le collecteur matériel couvre actuellement CPU et mémoire procfs, pas encore GPU, hwmon, stockage ou réseau. La chaîne n'a pas encore été exécutée dans la composition installée ni vérifiée par un push Git réel. Les tests ajoutés restent à exécuter. Cette tranche ne valide donc pas l'étape 09.

## 10. Copilot contextualisé par l'état du système

**Objectif :** permettre à Copilot de produire des propositions et artefacts en tenant compte du contexte opérationnel disponible.

Composants :
- GitHub ProjectV2
- Copilot
- Server Routing Context
- Scheduler
- Task Graph
- Laboratories
- Specialists
- Research Statistics
- Component Usage Statistics
- Operational Report

Pendant le cadrage initial de l'étape 01, le serveur fournit une seule réponse structurée, bornée, datée et traçable à l'artefact Copilot. Elle précise notamment les représentations scientifiques réalisables, les données et outils disponibles, les capacités et réservations communiquées, les contraintes, les incertitudes et les lacunes. Copilot reformule alors la demande et clôt ce cadrage : aucun nouvel échange de clarification automatique n'est engagé.

Après publication du rapport scientifique dans Git, Copilot peut consulter les résultats et proposer une nouvelle itération d'amélioration. Cette proposition est un nouveau cycle de la même recherche durable (ou une actualisation liée selon le modèle Projects), conserve les références et l'historique des cycles précédents et repasse par les contrôles d'admission du Scheduler. Il s'agit d'une réaction aux résultats publiés, pas de la reprise du dialogue initial.

Copilot reste consultatif. Il ne peut ni admettre une tâche, ni sélectionner un handler, ni modifier les priorités durables, ni lancer directement un laboratoire ou un processus. Le Scheduler conserve toutes les décisions d'exécution.

**Résultat attendu :** Copilot dispose d'un contexte réel et actualisé selon les informations disponibles, sans devenir une autorité d'orchestration.

## 11. Construction du livrable final

**Objectif :** assembler le résultat final de la requête à partir des résultats et preuves disponibles.

Composants :
- Evidence Aggregation
- Liaison Synthesis
- Final Deliverable
- Publication Evidence
- Publication Plan
- PostgreSQL

Le livrable conserve les références aux résultats, preuves, sources, versions et décisions qui le justifient. Il est préparé pour validation et publication.

**Résultat attendu :** un livrable durable, traçable et prêt à être soumis à la revue prévue.

## 12. Validation et retour final dans Git

**Objectif :** livrer le résultat de la requête dans le dépôt Git et reporter son état final sur le board.

Composants :
- Publication Plan
- Human Review
- Git Adapter
- Git Writer
- Git Branch
- Git Commit
- Pull Request
- GitHub ProjectV2
- PostgreSQL
- Scheduler

Flux attendu :

```text
Final Deliverable
    → Publication Plan
    → Human Review
    → Git Adapter
    → Git Writer
    → Branch / Commit / Pull Request
    → GitHub ProjectV2
    → État final durable
```

La validation humaine et les autorisations requises précèdent les mutations externes. Le retour dans GitHub ProjectV2 reflète l'état du travail ; PostgreSQL conserve l'état durable de la requête. Une proposition Copilot née de la consultation d'un résultat publié ouvre, si elle est retenue par l'opérateur, un nouveau cycle lié à la même recherche : elle ne contourne ni la transition opérateur requise ni l'admission du Scheduler.

Le Git Writer et le parcours complet de livraison doivent être démontrés de bout en bout. La présence d'un plan, d'un adaptateur ou d'un contrat de publication ne suffit pas à prouver que le résultat est effectivement livré.

**Résultat attendu :** le livrable est publié dans Git, et la requête dispose d'un état final traçable dans PostgreSQL et sur le board.

## Ordre de réalisation

1. Entrée Projects, cadrage Copilot en un échange, artefact précis, installation/réconciliation du mode Projects et définition du flux de rapport périodique.
2. Interfaces de communication à la demande et remontée des informations propres aux composants.
3. Raccordement des politiques, contrôles de sécurité et autorisations.
4. Admission, sélection et distribution des tâches par le Scheduler.
5. Exécution, communication, retours d'état et reprise durable.
6. Composition des laboratoires spécialisés, providers logiciels et collaboration avec fraîcheur explicite des données.
7. Consolidation des résultats et des preuves, après confirmation du périmètre réellement nécessaire.
8. Actualisation par révision, annulation coopérative, checkpoints et recherche adaptative sous autorité du Scheduler.
9. Observation, collecte, statistiques et Git Push du rapport toutes les 30 secondes.
10. Contexte serveur consultatif de Copilot.
11. Construction du livrable final.
12. Validation, publication et retour final dans Git.

## Règle de clôture d'une étape et manuel

Une étape est clôturée lorsque :
- ses composants producteurs et consommateurs sont identifiés ;
- les interfaces et échanges sont raccordés ;
- les autorités et contrôles de sécurité sont respectés ;
- les états, erreurs, fraîcheurs et reprises sont traités ;
- les données durables et les statistiques nécessaires sont traçables ;
- le parcours est validé par des preuves adaptées.

Une étape finale peut regrouper plusieurs patches. Les patches intermédiaires ne créent pas de chapitre prématuré. Une fois l'étape validée, son chapitre est ajouté au manuel organisé dans le même ordre que le parcours d'une requête.

Les noms de composants de cette roadmap désignent des responsabilités logiques. Ils ne certifient pas que chaque responsabilité est déjà implémentée ou raccordée. L'état réel est établi par audit du code courant et par les preuves d'exécution, pas par la seule présence des noms dans ce document.

## Priorité — Recherche scientifique parallèle et instrumentation

Le second artefact de cadrage Copilot définit la proposition de projet : objectif, hypothèses, variables, méthodes, portefeuille de solveurs, plan d'expériences, critères et budget. Le Scheduler transforme ensuite cette proposition en commande durable et graphe versionné après validation et admission.

La stratégie recherchée est le parallélisme comparatif : plusieurs solveurs, y compris redondants sur le même problème, peuvent être évalués simultanément pour mesurer qualité, convergence, robustesse et coût. Toutes les issues restent conservées, y compris les résultats non optimaux et les échecs.

Les statistiques d'échantillonnage, résultats, paramètres et checkpoints sont durables dans PostgreSQL. Qdrant fournit le rappel sémantique reconstructible ; OpenVINO/E5 encode les descriptions, pas les mesures brutes. VisPy consomme des instantanés et séries bornés exploitables. EventBus signale les découvertes et changements significatifs, sans publication par échantillon ; memfd transporte les blocs de données. Le Scheduler reste l'autorité de continuation, de réorientation et d'annulation sélective.

## Priorité — Boucle de recherche probabiliste reliée aux tâches Scheduler

**Objectif :** faire des projets portés par les laboratoires une boucle de recherche scientifique durable, probabiliste et adaptative, exécutée exclusivement au travers des tâches et tentatives existantes du Scheduler.

- Auditer les contrats canoniques de projet, révision, laboratoire, composant, hypothèse et communication ; relier leurs identifiants sans dupliquer les mécanismes.
- Transformer une proposition de projet/Copilot en graphe Scheduler : tâches par méthodes/solveurs, dépendances, barrières, branches et critères d'arrêt.
- Relier chaque tâche et tentative à son projet, révision, laboratoire, composant, hypothèse, expérience, solveur et profil de ressources.
- Persister les probabilités, intervalles crédibles, calibration, incertitude, nouveauté, diversité, utilité attendue et coût avec leurs évidences et résultats sources.
- Construire la politique Scheduler d'exploration/exploitation, comparaison redondante, plancher d'exploration, équité et reprise.
- Raccorder les contrats d'expérience/runs/lots/métriques aux résultats des tentatives et à la continuation PostgreSQL.
- Ensuite seulement, appliquer les budgets adaptatifs via cgroups v2 et projeter les états agrégés dans VisPy/EventBus.

**État :** contrats de liaison projet/tâche et d'observation probabiliste ajoutés ; raccordement au store de production, aux identifiants canoniques des laboratoires et à la politique d'admission reste à réaliser.


### Raccordement — Premier branchement probabiliste sur l'admission

Les contrats ResearchTaskBinding/ResearchProbabilityAssessment sont désormais accompagnés d'une ResearchPortfolioPolicy pure. Les recommandations peuvent être appliquées aux SchedulerTaskAdmissionCandidate existants ; SchedulerTaskAdmissionPlanner consomme les ajustements bornés après la priorité d'équité/échéance. La réservation d'un plancher réel de ressources exploratoires, la persistance dédiée des assessments et leur production/calibration par les laboratoires restent à faire.


### Raccordement — Plans spécialistes vers SchedulerTaskGraph

Une projection pure multi-plans convertit les SpecialistTaskPlan des laboratoires en SchedulerTaskGraph canonique, avec correspondance déterministe des tâches, dépendances inter-plans explicites et mapping obligatoire des types de tâche vers les capacités réelles du HandlerCatalog. Un adaptateur register_research_specialist_scheduler_graph transmet désormais ce graphe au port put_initial_graph du store PostgreSQL de continuation déjà injecté et vérifie le readback durable (commande, Scheduler, digest et révision initiale). Il ne crée pas de store, n'admet ni ne lance les tâches. La concurrence reste décidée par admission Scheduler, pas par requested_parallelism. Le port `put_initial_graph` est maintenant déclaré directement sur `SchedulerDurableContinuationStore`, au même titre que `load_snapshot` et `commit_promotion` ; l'adaptateur réutilise donc le contrat canonique au lieu de maintenir un protocole local concurrent. Cette consolidation du contrat ne vaut toujours pas raccordement à la composition installée. L'audit confirme qu'aucune source durable de plans spécialistes n'est injectée dans le runtime et qu'aucune persistance de projet/plan n'est présente dans le store de continuation. La réhydratation typée des plans spécialistes est maintenant disponible. La prochaine étape est la définition et la persistance du projet de recherche versionné, puis la construction de plans spécialistes validés à partir de la proposition Copilot et des capacités réellement disponibles. L'adaptateur sera raccordé seulement après cette frontière, avec vérification des capacités contre le HandlerCatalog actif et validation d'un parcours multi-laboratoires jusqu'aux tentatives et résultats.

### Projet de recherche durable — première tranche

Le contrat `ResearchProjectSnapshot` conserve désormais l'identité du dépôt,
de l'Issue parent, du ProjectV2 et du cycle, les références et digests des
artefacts initial et Copilot, la révision Git source, l'horodatage UTC, l'état
de validation et le contenu structuré de la proposition. La proposition reste
explicitement non exécutable.

La persistance réutilise `DbApiContextRevisionAuthorityStore` :
chaque instantané devient un `ContextAuthorityObject` immuable et chaque
transition une `ContextRevision` append-only, avec lecture de contrôle et
rejeu idempotent. Aucun store parallèle ni nouvelle table de projet n'est
introduit ; la connexion PostgreSQL reste celle de l'autorité partagée. Les
états proposés, approuvés et rejetés sont représentés par les états de
validation des révisions.

Cette première tranche fournit le contrat et le chemin de persistance générique.
La proposition est figée récursivement en mémoire afin qu'une mutation ultérieure
du mapping d'entrée ne puisse pas modifier le contenu persisté. Un constructeur
d'adaptateur réutilise le `LovePostgreSqlSharedAdapterPort` et son paramstyle
réel pour créer `DbApiContextRevisionAuthorityStore` sur la connexion déjà
détenue par la fondation ; aucune connexion supplémentaire n'est ouverte. Les
tests couvrent ce chemin via SQLite et la lecture de contrôle.

Le descripteur du handler Scheduler expose maintenant, lorsqu'ils sont déclarés,
les contrats d'entrée et de sortie exacts. La validation des plans spécialistes
exige une correspondance unique avec le catalogue actif (capacité et version),
puis l'égalité stricte des deux contrats. Elle échoue volontairement si un
handler ne déclare pas ces contrats ; les handlers historiques ne sont pas
réputés compatibles par défaut.

Le récepteur Copilot n'est pas encore raccordé à la création de l'instantané. Le contrat sait maintenant réhydrater un instantané depuis l'autorité SQL et revérifier son digest canonique. L'identité `research-project:` reste stable entre les cycles ; chaque cycle est un objet `research-project-snapshot:` distinct et une révision liée à la précédente. L'audit du flux réel précise le raccordement restant : le watcher vérifie l'artefact initial mais son callback serveur-plan ne transmet aujourd'hui que la réponse Copilot, sans l'artefact initial ni le SHA du commit observé ; le payload Copilot ne porte pas non plus le ProjectV2 ID ni l'item racine. Ces éléments doivent être fournis depuis la filiation ProjectV2 réellement vérifiée, pas reconstitués à partir d'une proposition non fiable.
\n\nLe premier intake de projet est maintenant implémenté dans `GitExchangeServerPlanProjectIntake`. Il consomme le contexte watcher (artefact initial, proposition Copilot et commit Git), exige un résultat `GitHubProjectV2CycleLineageResult` valide fourni par un résolveur branché sur une source ProjectV2 vérifiée, contrôle le dépôt, le cycle et l'Issue résultat, puis persiste un instantané `proposed` via l'autorité SQL existante avant de publier la demande au Scheduler par le receiver canonique. Le chemin n'ajoute ni table ni connexion. Les cycles ultérieurs échouent fermés sans résolveur explicite de révision parente ; la référence retournée est ensuite vérifiée dans l'autorité SQL, avec contrôle du projet, de l'objet snapshot, du digest et du cycle précédent. Le receiver enrichit les métadonnées de la demande Scheduler avec les références durables du projet, de l'instantané et de la révision, sans modifier le payload Copilot ni autoriser l'exécution.\n\nCette tranche fournit le consommateur et ses contrats, mais ne câble pas encore le résolveur ProjectV2 réel dans la fabrique de composants installée : aucune valeur de filiation n'est inventée et le callback ne doit pas être activé en production tant que cette source n'est pas injectée.\n\nLa proposition n'est pas encore convertie en `SpecialistTaskPlan`. Le validateur
de capacités est disponible avant projection, mais son raccordement au flux et
la déclaration des contrats par les handlers métier restent à réaliser avant
toute projection du graphe et toute soumission au Scheduler.


## Priorité — Allocation hiérarchique et adaptative des ressources

**Objectif :** borner les ressources à chaque niveau de recherche et les redistribuer selon la charge réelle et la valeur scientifique, sous autorité unique du Scheduler.

- Auditer le chemin d'exécution réel, les frontières de processus, l'annulation et le nettoyage des descendants.
- Définir les contrats de budget de référence, budget temporaire, plafond effectif hérité, consommation et marge disponible.
- Détecter cgroups v2, contrôleurs et délégation ; démarrer en observation seule, sans prétendre appliquer des limites non autorisées.
- Construire la hiérarchie MissiPy → composant parent → composant enfant ; attacher chaque cgroup à un composant, jamais à une tâche/tentative ou à chaque processus descendant.
- Calculer les budgets effectifs relativement au parent et vérifier la propagation : un parent à 50 % limite toute sa descendance à 50 % au plus ; un enfant à 10 % de ce parent reçoit 5 % de la référence.
- Définir les attributs de contexte/politique héritables et préserver l'identité, le cycle de vie et les mesures propres à chaque composant enfant.
- Auditer les composants existants et adapter ceux qui supposent une régulation par tentative, un processus externe non corrélé ou une rupture d'héritage.
- Vérifier les frontières OS réelles : la composition Scheduler B actuelle enregistre des ComponentProxy dans un registre plat au sein du processus Scheduler ; leur propre code Python ne peut donc pas recevoir de quotas indépendants. Prévoir des groupes parents pour les sous-arbres de composants et placer les processus externes possédés dans l'enveloppe du composant concerné ; une isolation du code Python lui-même exige une frontière de processus.
- Raccorder local_process comme composant d'exécution local réutilisable, potentiellement enfant du composant demandeur (premier cas : Git Exchange), avec demande autorisée/corrélée par Scheduler.
- Appliquer CPU, mémoire, I/O et limites de processus au niveau composant avec les sémantiques propres à chaque contrôleur.
- Ajouter l'adaptation exploitation/exploration, les réserves hôte/Scheduler, l'hystérésis et les protections anti-famine.
- Valider les limites, l'indisponibilité des contrôleurs, les permissions, l'héritage parent/enfant, le suivi PID/PPID, l'arrêt ciblé d'une opération et la conservation des résultats.

**État :** règle de hiérarchie des composants verrouillée le 2026-12-16 ; la conception précédente qui autorisait un cgroup par tentative est remplacée. L'intégration cgroups opérationnelle et la compatibilité des composants restent à auditer et à démontrer.

**Premier audit de compatibilité (2026-12-16) :** le contrat Component ne porte pas de relation parent/enfant et Registry conserve un registre plat de ComponentProxy. La composition OpenRC instancie les composants dans le processus Scheduler ; leur code Python co-localisé ne peut donc pas recevoir de quotas cgroup indépendants. GitExchange exécute encore des commandes externes via des fonctions run_process/subprocess injectées dans GitExchangeComponent, son watcher, son processor et le reconciler ProjectV2. Certaines lectures sont déplacées dans asyncio.to_thread, mais cela ne transfère ni la propriété de l'exécution ni son cycle de vie au Scheduler. La prochaine tranche doit définir le rattachement hiérarchique minimal des composants et raccorder un composant local_process réutilisable sous GitExchange, avec demandes cellulaires corrélées, héritage du budget parent, possession des processus, annulation et récolte. L'audit devra ensuite vérifier les autres composants et providers avant de les déclarer compatibles.




- Validation locale du 12 décembre 2026 : Ruff passe et les suites ciblées totalisent 135 tests réussis sur 137. Les deux écarts identifiés sont corrigés : le test SQLite initialise explicitement le schéma de l'autorité partagée (comme le fait le builder PostgreSQL de production) et le validateur spécialiste distingue désormais l'absence de contrats I/O d'une divergence de contrat. La validation complète doit être rejouée après récupération.


### Provenance du callback Copilot — première tranche

Le watcher Git peut désormais fournir au callback serveur-plan un contexte typé contenant l'artefact Copilot, l'artefact initial auquel son digest le lie et le SHA complet du commit de l'arbre Git observé (référence git-commit). Le callback historique reste disponible pour les consommateurs qui ne demandent que l'artefact ; les deux modes sont mutuellement exclusifs. Le test vérifie que le contexte conserve les deux artefacts et la révision Git observée.

Cette tranche ne fabrique pas la filiation ProjectV2 : le project_id, le cycle_ref, l'Issue racine et la révision précédente doivent encore provenir d'une lignée ProjectV2 réellement vérifiée. Le receiver n'est pas encore relié à l'autorité SQL dans la composition installée. La prochaine étape est de consommer ce contexte avec la lignée vérifiée, de persister l'instantané proposé dans l'autorité SQL partagée, puis de transmettre au Scheduler la référence durable et la proposition non exécutable.


Le premier retour de validation du contexte watcher a révélé un défaut du seul fixture de test : sa proposition ne contenait pas les huit champs exigés par le contrat Copilot. Le contrat strict est conservé ; le fixture est aligné sur le schéma déjà utilisé par le test du receiver.

### Projet porté par l'Issue racine et visibilité d'activité — première tranche

La direction est désormais clarifiée : l'identité durable d'un projet est le couple dépôt + Issue racine vérifiée. Le ProjectV2 n'est plus un composant de cette identité ; il devient un binding de pilotage facultatif, qui doit désigner explicitement le board, l'item et le champ Status contrôlant le projet. Un changement de statut d'un autre board ne doit pas déclencher le serveur. Les cycles ultérieurs exigent toujours une révision parente SQL ; la hiérarchie des Issues doit être vérifiée par lecture GitHub complète avant d'être acceptée.

Le contrat pur `GitHubIssueProjectLineage` pose l'identité Issue-first et vérifie que l'Issue racine, l'Issue source et l'Issue résultat appartiennent à la hiérarchie réelle. `project_id` reste une association ProjectV2 facultative ; les colonnes du board ne sont ni l'identité ni un déclencheur du processus.

Le snapshot durable v3 et l'intake cellulaire distinguent la racine, l'Issue source et l'Issue résultat. Le watcher récupère le candidat d'orientation Copilot, le processeur le vérifie et publie l'artefact canonique ; un scan suivant relit cet artefact et son contexte serveur, persiste le snapshot et sa révision via `PostgreSqlCellClient`, retrouve la révision du cycle précédent pour les cycles ultérieurs, puis transmet la proposition au Scheduler. L'admission et l'autorisation restent au Scheduler B.

L'Issue de réponse serveur est une nouvelle Issue enfant directe de la racine. Le corps de l'Issue racine n'est pas utilisé comme réponse au contexte serveur. Les vues de pilotage et les déplacements de colonnes restent une présentation facultative opérée manuellement ou automatiquement ; ils ne changent pas le flux d'artefacts.


### Pilotage Kanban — distinction avec le flux de recherche

Les anciens contrats de déclenchement racine/ProjectV2 et les modules
d'observation de statut sont conservés comme historique de conception, mais
ne sont pas composés dans le Git Exchange runtime. Le parcours nominal ne
dépend ni d'un webhook, ni d'une transition de colonne, ni d'une stratégie
statut → exécution. L'Issue initiale est traitée par GitHub Actions, puis
MissiPy découvre les artefacts par interrogation périodique du dépôt Git.

Le board ProjectV2 peut être configuré comme association de suivi et ses
colonnes peuvent être déplacées manuellement ou automatiquement selon les
préférences de l'opérateur. Une telle modification n'initialise pas le projet,
ne déclenche pas l'intake d'une proposition et ne confère aucune autorisation.
Le retour du serveur est une nouvelle Issue enfant de la racine, avec son
propre artefact de contexte ; une simple mise à jour du corps de l'Issue
racine ne constitue pas un retour serveur.


### Projet Issue-first — snapshot v3 et intake Git Exchange

Le snapshot durable v3 distingue désormais l'Issue racine (identité du projet),
l'Issue source (emplacement des artefacts Copilot) et l'Issue résultat
(réponse Copilot). Les références source/résultat sont validées dans le même
dépôt et les chemins d'artefacts sont contrôlés par rapport à l'Issue source.
Les snapshots v1 et v2 restent lisibles ; les anciennes identités v1 sont
vérifiées selon leur schéma d'origine, tandis que les snapshots v2 conservent
l'identité Issue-first introduite précédemment.

Le premier intake a été migré vers `GitHubIssueProjectLineage`. Il vérifie
l'Issue source, l'Issue résultat, le dépôt et le cycle contre la filiation
vérifiée ; il persiste les trois références distinctes et ne renseigne
ProjectV2 que si un binding de contrôle facultatif est présent. Les cycles
ultérieurs utilisent la révision parente portée par la filiation et vérifient
dans l'autorité SQL l'appartenance au même dépôt et à la même Issue racine,
ainsi que l'ordinal précédent. Cette vérification accepte un snapshot parent
historique v1 ou v2 après contrôle de ses propres références, afin de permettre
la continuité de la chaîne sans rétablir ProjectV2 comme identité canonique.

La persistance SQL précède toujours la publication vers le Scheduler. La
proposition reste consultative (`proposal_only`, sans autorisation
d'exécution ni admission effectuée). Le snapshot v3, le résolveur GraphQL et l'intake cellulaire sont composés dans `GitExchangeComponent`. Le watcher appelle cet intake pour chaque plan Copilot v2 ; l'autorité PostgreSQL est interrogée exclusivement via `PostgreSqlCellClient`. Pour les cycles ultérieurs, l'intake recherche dans `context.revision.list` le snapshot de l'ordinal précédent, le relit et le valide avant de poursuivre. Après persistance, la proposition est transmise au Scheduler et la projection d'activité de l'Issue racine est actualisée.


### Résolution GraphQL de la filiation Issue-first

Le résolveur `GitHubIssueProjectGraphQLLineageResolver` lit les relations
`Issue.parent` une par une, depuis l'Issue source et l'Issue résultat jusqu'à
leur racine. Il exige que l'Issue résultat soit réellement descendante de
l'Issue source (et pas simplement une Issue sœur du même projet). Il vérifie le
dépôt de chaque nœud, détecte les cycles de parentage,
borne la profondeur et refuse les Issues absentes ou les racines divergentes.
Les références vérifiées sont la réunion des deux chaînes ascendantes. Le
numéro de cycle reste issu de l'artefact validé ; pour les cycles suivants,
la révision précédente doit être retrouvée dans l'autorité SQL par le callback
de résolution durable. Aucun accès réseau, mutation GitHub ou appel Scheduler
n'est effectué par le résolveur lui-même.

Le transport CLI existant expose maintenant `query_issue_parent`, qui passe
l'en-tête GraphQL `GraphQL-Features: sub_issues` nécessaire à la lecture des
relations de parentage. Le transport reste réutilisé et injecté ; aucun second
client GitHub ni service d'orchestration n'est ajouté.

Le résolveur est injecté dans l'intake cellulaire et le watcher. Le transport
CLI `gh api graphql` utilise l'en-tête `GraphQL-Features: sub_issues` ; les
racines source/résultat sont vérifiées dans le même dépôt et le résultat doit
descendre de la source. Pour un cycle ultérieur, l'intake résout le snapshot
précédent via `context.revision.list` et le chargeur SQL cellulaire ; une
absence ou ambiguïté échoue fermée. La validation locale Ruff et pytest reste
à effectuer.

L'audit comparatif des constructions a conduit à une décision explicite : conserver le Scheduler B de `build_autonomous_scheduler()` et tous ses composants OpenRC comme base canonique, même si le Scheduler A de la fondation externally-managed présente une implémentation plus aboutie sur certains aspects. Il ne faut donc pas remplacer B par A.

Le contrat `doc/SCHEDULER_ADAPTABILITY_CONTRACT.md` fixe la migration : PostgreSQL, Qdrant et OpenVINO/E5 apportés par A doivent devenir des composants MissiPy ordinaires, adaptés aux contrats de composants B. PostgreSQL encapsule l'autorité durable et ses connexions ; Qdrant porte la projection/rappel ; OpenVINO/E5 porte l'encodage. Ils sont construits et raccordés dans la composition B via les mécanismes existants (ComponentProxy, cycle de vie, déclaration et autorisation applicables), sans fondation externe propriétaire des backends. Les handlers, transactions, continuation et runtime A rejoignent le chemin d'exécution B. KernelTelemetry, LinuxHardwareCollector, Cell Lens, le service OpenRC et le watcher Git Exchange de B sont conservés. Le watcher reste une tâche applicative sœur ; son intake doit recevoir le Scheduler B et les interfaces du composant PostgreSQL. Le callback `copilot_server_plan` manque encore dans le lanceur B.

Cet audit a identifié le constructeur local `_build_scheduler_stack()` et la seconde pile Love. La correction runtime du 16 décembre supprime maintenant ce constructeur : le lanceur Love reçoit une instance construite par `build_autonomous_scheduler()`, puis la fondation enregistre l'autorité PostgreSQL dans la Registry de cette instance. Le service Love reste néanmoins un chemin de cycle de vie applicatif distinct, avec sa boucle de ticks ; il ne doit pas être superposé au service OpenRC B dans un autre processus comme s'ils partageaient le même Scheduler. L'intégration de cette boucle dans le cycle d'événements B reste à terminer.

La migration de propriété du noyau est partiellement réalisée ; les validations locales sont encore attendues. Les travaux suivants restent progressifs, sans deuxième connexion PostgreSQL, sans double enregistrement de composants et sans nouveau manager/orchestrateur. Le transport `query_issue_parent` déjà ajouté reste réutilisé dans l'intake ; la recherche de révision précédente réutilise `get_revision`/`get_object` de l'autorité existante. La fermeture complète du chemin alternatif dépend encore du raccord des capacités restantes et des tests de composition et de reprise.


### Migration Scheduler B — composant PostgreSQL, première tranche

Le binding PostgreSQL existant est maintenant encapsulé par
`LovePostgreSqlAuthorityComponent`, un composant MissiPy ordinaire. Il ouvre
le binding pendant `initialize()`, conserve l'unique connexion et les stores
déjà construits, puis ferme cette ressource pendant `finalize()`. Son
`context()` expose uniquement l'état et les capacités liées, sans secret ni
connexion DB-API brute. Le composant ne crée ni Scheduler, ni EventBus, ni
registre, ni boucle de polling métier.

`build_autonomous_scheduler()` accepte désormais ce composant en option et
l'enregistre dans le Registry canonique à travers le `ComponentProxy`
existant. En son absence, le Scheduler B conserve son démarrage indépendant
de PostgreSQL, Qdrant et OpenVINO. Des tests ciblés couvrent la propriété du
binding, sa fermeture unique par le cycle de vie du proxy, son enregistrement
dans le constructeur B et l'absence d'obligation PostgreSQL au démarrage.

Cette tranche ne câble pas encore la fabrique des handlers, l'intake Git
Exchange ni la continuation vers les stores du composant ; elle ne charge pas
non plus la configuration PostgreSQL dans le lanceur OpenRC. La prochaine
étape est de raccorder les builders de handlers existants aux ports typés du
binding après l'initialisation du composant, puis d'injecter ce composant dans
la composition runtime B sans ouvrir une seconde connexion. Ruff et pytest
doivent encore être exécutés localement après récupération de ces commits.


### Audit du raccordement des handlers A vers le Scheduler B

L'audit du chemin d'exécution confirme une différence plus profonde qu'une
simple injection de dépendances :

- Le Scheduler B construit un `Dispatcher` dont les handlers sont des
  `EventType → Handler.handle(Event)`. Son `run()` démarre les
  `ComponentProxy` du Registry, puis dépile et distribue les événements.
- Le catalogue A (`SchedulerHandlerCatalog`) est une vue typée immuable ; il
  ne crée ni n'enregistre de handlers dans le Dispatcher B.
- La fabrique A (`ExplicitSchedulerHandlerFactory`) construit une instance
  depuis un `SchedulerHandlerBinding` et un ticket de lancement déjà commité.
  Le cycle de vie A crée et arme l'instance, puis l'exécuteur appelle
  `execute()`. La préparation du lancement et la clôture utilisent des
  transactions SQL distinctes et typées.
- Le bootstrap A actuellement présent ne constitue donc pas, à lui seul, un
  raccordement au Dispatcher B. Injecter uniquement les stores PostgreSQL
  dans ses builders ne rendrait pas ces handlers exécutables par B.

La prochaine tranche doit d'abord définir et tester le point d'entrée qui
relie une demande admise par le Scheduler B au pipeline A
(admission → ticket durable → création/armement → exécution contrôlée →
transaction de clôture), sans introduire un second Scheduler, un Dispatcher
parallèle ou une boucle de ticks. Le raccordement des ports PostgreSQL aux
builders vient ensuite, après démarrage du composant propriétaire.

Cet audit n'a pas modifié le chemin runtime et n'a pas exécuté Ruff ou pytest.



### Raccordement Scheduler B — audit du point d'entrée de route

L'inspection du code précise la portée réelle de `bind_route_request_handler()`.
Cette méthode ne remplace pas le handler `SCHEDULER_ROUTE_REQUEST` du
Scheduler : elle lie un délégué au handler possédé par B. Celui-ci mémorise
l'événement dans `received_route_requests`, puis transmet le même `Event`
au délégué ; sans délégué, il retourne seulement un accusé de réception.
C'est un point d'extension de dispatch, pas une API d'admission de tâche
durable.

Les adaptateurs `runtime.scheduler_route_adapter` et
`runtime.scheduler_route_handler_minimal` ne comblent pas cet écart :
ils traitent respectivement la préparation de routes/leases et l'écriture
de frames de transport. Ils ne consomment ni `SchedulerTaskAdmissionPlan`,
ni ticket de lancement A, et ne doivent pas être détournés pour ce rôle.

Le pipeline A conserve des frontières distinctes et déjà testables :
la décision pure d'admission (`scheduler_task_admission`), la préparation
transactionnelle du lancement et le ticket (`scheduler_task_launch_preparation`),
la création/armement depuis ce ticket (`scheduler_handler_instance_lifecycle`),
l'exécution contrôlée (`scheduler_handler_execution`) et le commit de clôture
(`scheduler_handler_execution_completion`). La fabrique exige un binding
exact du catalogue et un ticket dont le lancement est déjà commité.

**Conclusion d'intégration :** le slot de route peut transporter une demande
vers un adaptateur, mais il ne faut pas le présenter comme l'autorité
d'admission des tâches A. Le prochain changement de code doit identifier
l'événement métier déjà utilisé par B pour recevoir une commande de travail,
puis établir comment le traitement durable s'insère dans le dispatch B sans
contourner sa queue, sa politique ni son cycle de vie. Si aucun événement ou
contrat B existant ne porte cette sémantique, il faudra faire évoluer le
contrat Scheduler B lui-même plutôt que détourner `SCHEDULER_ROUTE_REQUEST`.
L'adaptateur devra ensuite orchestrer les frontières A dans l'ordre établi,
sous le Scheduler B unique, avec le binding PostgreSQL fourni après
initialisation du composant optionnel. Aucun branchement Git Exchange ni
ouverture PostgreSQL implicite n'est inclus dans cette étape.

Cet audit est documentaire : aucun chemin runtime n'a été modifié et Ruff
ainsi que pytest n'ont pas été exécutés.


### Demande Git Exchange et commande durable — raccordement réel à B

Le flux actuellement installé confirme que le watcher Git Exchange ne soumet
pas directement une commande exécutable. `GitExchangeServerPlanArtifactReceiver`
valide l'artefact Copilot puis émet un `SCHEDULER_ROUTE_REQUEST` portant
explicitement `proposal_only=True` et `execution_authorized=False`. En
l'absence de délégué spécialisé, le handler par défaut de B ne fait qu'accuser
réception. Il n'existe donc pas encore de conversion runtime de cette
proposition en commande autorisée, ni d'admission durable qui en découle.

Un chemin A distinct existe déjà pour les commandes typées : le contrat
`GitHubResearchSchedulerCommand` porte une autorisation explicite, un budget,
la corrélation GitHub et la requête de route ; le store SQL sait persister la
commande. Le composant de claim
`claim_next_for_running_canonical_scheduler()` exige que le Scheduler injecté
soit déjà actif avant de réclamer une commande SQL. Mais cette fonction est
un adaptateur synchrone de claim, pas un handler B, et le runtime
externally-managed qui l'utilise possède sa propre orchestration par ticks.
Le transposer tel quel dans le lanceur OpenRC B réintroduirait précisément
une boucle concurrente interdite.

La séparation à conserver est donc nette :
1. l'intake Git Exchange vérifie et persiste éventuellement le snapshot de
   proposition (facultatif), puis publie une demande consultative à B ;
2. une étape d'autorisation produit une commande typée autorisée ; une
   proposition Copilot seule ne peut jamais franchir cette frontière ;
3. le Scheduler B doit sélectionner et admettre cette commande dans son
   propre chemin d'exécution ;
4. seulement après admission, le pipeline A peut produire le ticket durable,
   construire le handler et exécuter/clôturer la tentative.

Le travail suivant porte sur l'étape 2 et son contrat existant (commande,
intake et politique d'autorisation), puis sur son raccordement au dispatch B.
Il ne faut ni promouvoir automatiquement l'artefact Copilot en commande, ni
faire du callback de route un scheduler SQL caché, ni importer la boucle
`run_tick` A dans le service OpenRC B.


## Validation du 12 décembre 2026 — première passe de correction

Le rapport complet est conservé dans `tmp/validation-20261212-235008.txt`.
Il décrit l'état testé avant les corrections ci-dessous : Ruff signalait six
diagnostics, Pyright signalait des erreurs de typage réparties dans le dépôt,
et Pytest terminait avec 9 échecs, 4 999 réussites et 1 test ignoré.
`git diff --check` était valide.

La première correction Ruff a été appliquée sur la branche canonique :
- réordonnancement des imports des composants Scheduler et PostgreSQL ;
- suppression de l'import `asyncio` inutilisé dans le test PostgreSQL ;
- assertion explicite du type de réponse dans le test matériel ;
- emploi de `TypeError` pour les payloads qui ont un type invalide dans
  l'advisory projection et la lecture du rapport opérateur.

Cette correction n'est pas déclarée validée tant que Ruff n'a pas été relancé
sur le checkout. Les échecs Pytest restants sont regroupés en quatre sujets :
- deux requêtes/réponses cellulaires sans réponse dans
  `test_cellular_producers.py` ;
- deux tests de transmission/acquittement des observations dans
  `test_component_correlation.py` ;
- deux règles de conformité qui attendent encore l'ancien schéma de
  `Scheduler.emit` et interdisent un import `runtime` ;
- une règle de bundle qui attend le manifeste `0295-git-artifact-exchange`
  alors que le manifeste publié est `0296-copilot-server-plan`.

Les deux règles architecturales doivent être réconciliées avec les contrats
réels avant toute modification : elles ne justifient pas de retirer le
transport memfd ni de déplacer l'autorité du Scheduler. Le décalage 0295/0296
doit être corrigé dans la règle ou le manifeste selon la version effectivement
déclarée, sans rétablir un identifiant obsolète. Les deux groupes de tests
cellulaires seront diagnostiqués sur leurs chemins EventBus/proxy réels.


La passe suivante a également corrigé deux attentes de tests devenues obsolètes :
- la règle de conformité ne traite plus toute dépendance `runtime` comme
  interdite au Scheduler, qui utilise désormais la primitive mémoire
  `runtime.memfd_data_block` ; l'interdiction des dépendances métier demeure ;
- le test du manifeste Projects attend maintenant la version réellement
  déclarée `0296-copilot-server-plan`, au lieu de l'identifiant 0295 retiré.

Ces changements sont des corrections de cohérence des tests, pas des preuves
d'exécution. Les échecs cellulaires et les diagnostics Pyright restent à
reproduire et corriger sur le checkout Gentoo avant de considérer la
validation terminée.


Retour de validation Gentoo après le pull de `895dc58e` :
- Ruff ciblé : tous les contrôles passent.
- Tests ciblés : 15 réussites, 1 échec.
- L'échec unique provenait d'une règle de test qui cherchait
  `subscribe_component()` dans `runtime/component.py`, alors que
  l'abonnement est implémenté dans la classe de base
  `runtime/component_proxy_base.py`.

La règle a été corrigée pour vérifier le fichier qui porte réellement le
contrat. Correction publiée dans le commit `eac1c132`. À confirmer par une
nouvelle exécution locale ; aucune validation finale n'est présumée.

Nouvelle validation Gentoo après le commit `7b1fa6a1` : Ruff ciblé passe,
mais Pytest donne encore 15 réussites et 1 échec dans
`test_component_contract_matches_scheduler_and_cellular_runtime`. La règle
vérifiait deux détails d'implémentation dans `runtime/component.py` alors que
ils appartiennent à `runtime/component_proxy_base.py` : l'émission Scheduler
avec les blocs memfd et le chemin de réponse EventBus de compatibilité pour
les appelants externes. Les assertions ont été déplacées vers le fichier qui
porte effectivement ces méthodes (commit `6ce7fbda`). Cette correction ne
change pas le runtime ; elle aligne le test architectural sur la séparation
Proxy / ProxyBase. Une nouvelle exécution locale reste nécessaire.

## Correction des échanges cellulaires et des observations — 13 décembre 2026

L'analyse des échecs d'observabilité a isolé deux défauts runtime distincts.

1. Les requêtes émises par un composant via son `ComponentProxy` doivent respecter
   l'enveloppe JSON/memfd de `CELL_MESSAGE`. Les deux tests de requête/réponse
   utilisaient encore des objets Python typés directement comme payloads :
   `KernelProcessSnapshotRequest` et `HardwareSnapshotRequest`. Ce format
   n'est pas transportable par le proxy, qui exige un objet JSON. Les tests
   utilisent maintenant les discriminants cellulaires
   `kernel.process.snapshot.request` et `hardware.snapshot.request`, et les
   handlers des composants reconstruisent leurs contrats typés à partir de
   ces mappings. Les appels EventBus historiques avec contrats typés restent
   pris en charge.
2. `transmit_execution_observations()` attendait directement le Future de
   réponse, sans décoder l'enveloppe JSON/memfd reçue. Le producteur comparait
   donc le marqueur d'enveloppe à la réponse métier `ok/accepted`, rejetait
   une transmission pourtant traitée par le destinataire et n'acquittait
   aucune observation. La réponse est maintenant décodée par le proxy
   destinataire avant validation et acquittement.

Modifications publiées sur `docs/unification-027x` :
- `c1512979` : lecture des requêtes JSON par KernelTelemetry ;
- `74d29fdf` puis `b8322e56` : lecture des requêtes JSON par
  LinuxHardwareCollector et correction du branchement correspondant ;
- `494a989c` : tests de requête composant alignés sur le transport JSON ;
- `acd815a5` : décodage des réponses memfd avant acquittement des
  observations Python.

Ces changements sont publiés mais ne sont pas encore validés localement.
Relancer Ruff et les deux suites d'observabilité sur le checkout Gentoo.

Validation Gentoo après le commit `8ea7144a` : Ruff ciblé passe sans diagnostic et les deux suites d'observabilité passent intégralement : `test_cellular_producers.py` (6 tests) et `test_component_correlation.py` (12 tests), soit 18 réussites en 0,27 s. Les corrections de format des requêtes cellulaires et de décodage des réponses memfd sont donc validées sur le checkout local. Le prochain travail reprend les diagnostics du rapport global, sans considérer les résultats historiques comme l'état actuel du dépôt.

Validation Gentoo après le pull de `8ea7144a` : Ruff ciblé passe sans diagnostic ; `tests/observability/test_cellular_producers.py` et `tests/observability/test_component_correlation.py` passent ensemble avec 18 tests réussis en 0,27 s. Les échanges cellulaires, les réponses, la transmission et l'acquittement des observations sont validés sur le checkout local. Le commit de suivi est `cb8c37cc`.

### Première tranche de correction Pyright — noyau d'exécution

À partir des diagnostics du rapport global (12 décembre, à revalider localement), quatre corrections de typage ont été appliquées sans suppression de règle :
- `EventBus.publish` conserve une référence locale au canal de réponse et la narrows avant `done()`/`set_result()` ;
- `ComponentCorrelation._new_correlation_refs` accepte explicitement les itérables de records, dont les `deque` conservées par le composant ;
- le payload candidat de `ComponentProxy` est initialisé avant la boucle de sélection, ce qui supprime le chemin potentiellement non lié ;
- `decode_cell_message` vérifie explicitement que l'unique bloc JSON acquis n'est pas `None` avant lecture.

Commits : `f8313f6f`, `ef5528ed`, `34bac6e9`, `d5ce7a84`. Ces changements sont publiés ; Ruff, Pyright et les tests ciblés restent à exécuter sur le checkout Gentoo avant de considérer cette tranche validée.

Validation Gentoo de la première tranche Pyright : Ruff ciblé passe sans diagnostic ; Pyright ciblé retourne `0 errors, 0 warnings, 0 informations` ; les suites `tests/observability/test_component_correlation.py` et `tests/runtime/test_route_generation_memfd.py` passent avec 54 tests réussis en 0,49 s. Les corrections des quatre fichiers du noyau d'exécution sont donc validées localement.


## Réduction des diagnostics Pyright globaux — 13 décembre 2026

Le contrôle complet `python -m pyright src` a été exécuté localement après le groupe noyau/runtime : 39 erreurs, zéro avertissement. Les diagnostics étaient concentrés dans six fichiers de contexte/contrats.

Première passe de corrections publiée :
- `context.engine` : rétrécissement du type du snapshot via une lecture locale de `components`.
- `event_bus_cell_lens_live_bridge` : explicitation du rétrécissement des références validées avant construction des cellules.
- `github_issue_project_graphql_lineage_resolver` : le callback de tableau de contrôle retourne désormais le contrat `ProjectV2ControlBinding | None`, et non un `object` générique.
- `love_study_contracts` : protocole commun typé pour les deux analyses spécialisées, utilisé par le gel et la sérialisation.
- `research_project_durable_snapshot` : validation typée des champs requis/optionnels et de l'entier de cycle à la frontière de réhydratation; résultat UTC intermédiaire conservé avant contrôle du décalage.
- `scheduler_handler_contract` : validation explicite des références de contrats optionnelles avant création du descripteur.

Ces changements corrigent les causes de typage à leurs frontières, sans désactivation de règle ni conversion générale par `cast`. Ils restent à vérifier localement par Ruff, Pyright global et les tests ciblés; aucun résultat de validation n'est présumé.


### Ajustements après le premier contrôle local Pyright — 13 décembre 2026

Le contrôle local de la première passe a révélé deux défauts introduits par les annotations : l'import de `ProjectV2ControlBinding` manquait dans le résolveur GraphQL (Ruff F821, Pyright et collecte pytest), et le protocole commun des analyses Love exposait des attributs mutables incompatibles avec les dataclasses gelées. Correction publiée : import explicite du contrat ProjectV2 et propriétés en lecture seule dans `_LoveAnalysisCommon`. La première exécution de `tests/context` s'était arrêtée à la collecte sur le premier défaut; aucune suite complète n'est donc déclarée validée. Les contrôles Ruff, Pyright global et tests context/kernel doivent être relancés après cette correction.


### Correction de l’import du binding ProjectV2 — 13 décembre 2026

La validation locale après le commit `04f40e7c` a confirmé que `ProjectV2ControlBinding` était utilisé dans l’alias `ControlBoardLookup` du résolveur GraphQL sans être importé. Cette référence non définie provoquait à la fois F821 (Ruff), reportUndefinedVariable (Pyright) et une erreur de collecte pytest. L’import explicite depuis `github_issue_project_lineage_0288` est ajouté. Le code métier du résolveur n’est pas modifié ; la validation locale après récupération de ce correctif reste à effectuer.


### Validation Gentoo — Pyright global et corrections des contrats de validation — 13 décembre 2026

Après récupération de `eea55c82`, Ruff sur les six fichiers de la première passe passe et Pyright global retourne `0 errors, 0 warnings, 0 informations`. La suite `tests/context` + `tests/kernel` donne `1604 passed, 3 failed`.

Les trois échecs identifiés ne remettent pas en cause le typage global, mais révèlent des contrats de validation/réhydratation :
- `_strict_string_tuple` avait changé de `ValueError` à `TypeError`, alors que le contrat testé de projection d'advisory attend `ValueError` pour une valeur qui n'est pas un tableau ; le type d'exception est rétabli.
- `cycle_ref` est un champ optionnel du snapshot Issue-first, comme `project_id` ; sa réhydratation utilise désormais le lecteur optionnel au lieu du lecteur requis.
- `read_operator_report` rétablit `ValueError` lorsque le JSON racine n'est pas un objet, conformément au contrat public testé.

Correctifs publiés : `0dd2ca9e`, `7897703a`, `5d60ea80`. Ces trois changements doivent être revérifiés localement ; le succès Pyright global reste le résultat local confirmé de la passe précédente.


### Validation Gentoo — suite context/kernel entièrement verte — 13 décembre 2026

Après récupération de `02170898`, la suite `tests/context` + `tests/kernel` passe avec `1607 passed` en 5,51 s et Pyright global reste à `0 errors, 0 warnings, 0 informations`. Ruff ciblé signale toutefois deux violations TRY004 : les deux frontières rejettent une valeur du mauvais type et doivent lever `TypeError`, conformément à la règle. Les implémentations conservent donc `TypeError`; les deux tests concernés sont alignés sur ce contrat (champ advisory non-tableau et rapport opérateur dont la racine JSON n'est pas un objet). Les corrections de tests sont publiées dans `fc8fbcf4` et `a8b2ca2c`. Une nouvelle exécution Ruff + tests ciblés est requise pour confirmer la clôture ; Pyright global avait déjà été confirmé à zéro dans cette validation.


### Alignement des exceptions de type — 13 décembre 2026

La validation locale après `e7447b53` a confirmé que les deux tests avaient été corrigés pour attendre `TypeError`, mais que les implémentations correspondantes levaient encore `ValueError`. Les deux fonctions de validation (`_strict_string_tuple` et `read_operator_report`) lèvent désormais `TypeError` pour une entrée du mauvais type, conformément à Ruff TRY004 et aux tests. Les résultats précédents restent : 1 607 tests passés avant cet alignement, avec ces deux tests alors en échec ; Ruff signalait les deux écarts. Une nouvelle exécution locale est nécessaire pour confirmer la correction.


### Mise à jour du contrat EventBus et de sa règle historique — 13 décembre 2026

Le rapport de validation initial conservait une règle `test_eventbus_dataplane_boundary_0106_rule` qui exigeait les anciens exemples directs `EventBus.request(source=A, dest=B)` et `EventBus.reply(request, source=B)`. Le contrat courant précise désormais que ces méthodes sont des API de compatibilité bas niveau, tandis que les échanges inter-composants passent par `Scheduler.emit()` et le proxy commun. La règle teste maintenant ce contrat courant sans réintroduire l'ancien chemin direct. Correction limitée au test de conformité ; aucun changement du runtime.


### Première tranche SCM_RIGHTS pour les blocs memfd — 13 décembre 2026

Le transport cellulaire existant conserve son rôle intra-processus : le
Scheduler admet les messages, l'EventBus remet les événements et duplique les
descripteurs pour les composants locaux. Pour franchir une frontière de
processus sans recopier les données, une première primitive dédiée a été
ajoutée dans `runtime.memfd_fd_transport`.

Cette primitive utilise directement les fonctions de la bibliothèque
standard Python `socket.send_fds()` et `socket.recv_fds()` sur une socket
Unix déjà connectée de type `SOCK_SEQPACKET`. Le paquet associe les
descripteurs aux `DataHandle` et à l'identité de l'événement. À la réception,
elle vérifie le schéma, la corrélation, le nombre de descripteurs, les
métadonnées, la taille et les seals du memfd ; elle prend possession des FD
uniquement après validation et ferme les ressources reçues en cas d'échec.
L'émetteur conserve ses propres FD.

Fichiers ajoutés :
- `src/runtime/memfd_fd_transport.py` : adaptateur SCM_RIGHTS basé sur la
  bibliothèque standard, sans implémenter manuellement les messages
  ancillary.
- `tests/runtime/test_memfd_fd_transport.py` : tests de transfert, de
  corrélation d'événement, de fermeture après rejet et de contrainte
  SOCK_SEQPACKET.
- `doc/architecture/CELLULAR_MESSAGE_TRANSPORT.md` : frontière entre
  EventBus local et transfert interprocessus.

Cette première tranche ne branche pas encore les processus externes dans
l'EventBus ou le Scheduler : elle fournit le transfert du plan de données sur
une connexion déjà établie. La création/gestion de la connexion, l'identité
du pair, l'autorisation, le raccordement au contrat de route/processus et le
cycle de vie du worker restent à intégrer à la frontière existante, sans
créer un second bus ou un nouvel orchestrateur.

Validation locale non encore effectuée : Ruff, Pyright et pytest doivent être
exécutés sur le checkout Gentoo avant de considérer cette primitive validée.


### Simplification Ruff de l'adaptateur SCM_RIGHTS — 13 décembre 2026

À la première validation locale de `runtime.memfd_fd_transport`, Ruff
signalait TRY203 : le bloc autour de `MemfdDataBlock.from_fd()` ne faisait
que relancer immédiatement les exceptions. Le `try/except` redondant et
l'import associé ont été supprimés. Le chemin de rollback global continue de
fermer les descripteurs bruts non transférés et les blocs déjà attachés si
une validation ultérieure échoue.

Résultats rapportés avant cette correction : Pyright sans diagnostic et
64 tests passés sur le groupe ciblé ; Ruff signalait uniquement TRY203.
La correction doit être revalidée localement.


### Liaison du transport SCM_RIGHTS au bail de route et à l'identité Unix — 13 décembre 2026

La première tranche de transfert FD est maintenant raccordée à un contrôle
explicite de la route existante, sans ajouter de service, bus, registre ou
orchestrateur. Le nouveau module `runtime.route_memfd_binding` vérifie,
avant envoi ou réception, que le bail ControlProxy fourni correspond à
`route_id`, `route_handle`, `lease_id`, `holder` et `scope`, qu'il
est actif et dans son TTL, et que les credentials PID/UID/GID lus depuis
`SO_PEERCRED` correspondent au processus attendu par la frontière de
confiance. Les wrappers `send_route_memfd_fds()` et
`recv_route_memfd_fds()` réutilisent ensuite `socket.send_fds()` et
`socket.recv_fds()`; la réception est liée à l'`event_id` attendu.

Le détenteur logique `holder` n'est pas assimilé à un identifiant système.
La décision d'autorisation reste celle du Scheduler ; l'attente de credentials
doit provenir du lanceur ou de la frontière de confiance, pas des données
envoyées par le pair. Le bail doit être relu juste avant chaque opération.
Cette validation ponctuelle ne rend pas atomiques le transfert et une
révocation concurrente : ce point reste une limite connue.

Fichiers ajoutés :
- `src/runtime/route_memfd_binding.py` : contrat de liaison route/bail/pair
  Unix et wrappers sécurisés d'envoi/réception.
- `tests/runtime/test_route_memfd_binding.py` : couverture du pair attendu,
  d'un pair divergent, d'un bail non actif, expiré et d'une identité de bail
  incohérente.
- `doc/architecture/CELLULAR_MESSAGE_TRANSPORT.md` : description du
  raccordement et de ses limites.

Validation locale de cette tranche encore à effectuer : Ruff, Pyright et
pytest sur le checkout Gentoo. Le contrôle `SO_PEERCRED` cible Linux, ce qui
correspond à l'environnement Gentoo du runtime.


### Alignement Ruff des dates UTC pour la liaison SCM_RIGHTS — 13 décembre 2026

La validation locale de la liaison route/pair a donné Pyright à zéro
diagnostic et 44 tests passés. Ruff signalait uniquement UP017 sur l'alias
UTC et FURB162 sur le remplacement manuel du suffixe `Z`. Le runtime et
les tests utilisent maintenant `datetime.UTC`, et l'analyse ISO 8601 passe
directement la valeur à `datetime.fromisoformat()` (qui prend en charge le
suffixe `Z` dans la version Python du projet). Aucun changement du contrat
de bail, de l'identité du pair ou du transport FD. Ruff doit être relancé
après récupération pour confirmer la clôture.

### Audit du point de raccordement des connexions SCM_RIGHTS — 13 décembre 2026

L'inspection du point d'entrée OpenRC B et du chemin ControlProxy confirme que
le transport FD et la validation route/pair sont encore des primitives appelables,
pas un transport interprocessus exploité par le Scheduler :

- `tools/run_autonomous_scheduler_openrc_0289.py` construit le Scheduler B,
  démarre son cycle de vie, Cell Lens et le watcher Git Exchange. Il ne crée
  ni socket Unix, ni endpoint d'écoute, ni connexion de worker.
- `build_autonomous_scheduler()` crée l'EventBus, le Dispatcher, le Registry
  et les composants canoniques. Cette composition n'enregistre pas de handler
  de connexion SCM_RIGHTS ni de composant de transport externe.
- `ControlProxyRouteRuntimeHandler` délègue une décision déjà prise au
  `RouteRuntimeManager`; il ne crée pas de connexion et ne reçoit pas de FD.
  Le manager matérialise les générations de route et gère leur cycle de vie,
  sans admission ni autorisation.
- `route_memfd_binding` vérifie les credentials du pair et le bail transmis
  par l'appelant, mais ne lit pas lui-même le bail ControlFS et ne construit
  pas l'attente de credentials. Ces deux éléments doivent être fournis par
  une frontière de confiance existante.
- `controlproxy_route_lease` écrit atomiquement les fichiers de bail, mais
  déclare explicitement ne pas implémenter de verrou interprocessus. Une
  validation suivie d'un transfert reste donc exposée à une transition
  concurrente du bail.

**Point de raccordement identifié :** la composition runtime du Scheduler B,
après qu'une demande de route a été admise et autorisée par le Scheduler et
que le ControlProxy a matérialisé/activé la route. C'est à cette frontière
qu'un endpoint de connexion appartenant au processus principal pourra recevoir
une connexion, lire `SO_PEERCRED`, retrouver le bail courant dans ControlFS,
construire la liaison de confiance et appeler les wrappers SCM_RIGHTS. Le
handler reste le point de dispatch de la demande ; il ne doit pas devenir un
serveur socket ni transférer l'autorité d'admission au ControlProxy.

**Limite avant implémentation :** aucun endpoint, protocole d'établissement
de connexion, source de credentials attendus côté lanceur, ni mécanisme
d'exclusion entre transfert et révocation n'est actuellement raccordé. Il
faut donc définir ces éléments dans le contrat de route/processus existant
avant d'ajouter un socket serveur. Ne pas prendre `holder`, un champ JSON
fourni par le pair ou le seul `policy_decision_id` comme preuve d'identité
OS. Ne pas ajouter de daemon, bus, registre ou orchestrateur parallèle.

Aucun changement runtime ni résultat de test n'est revendiqué par cet audit.

### Vérification du modèle réel d'exécution des handlers avant IPC — 13 décembre 2026

L'inspection de `src/kernel/scheduler_handler_instance_lifecycle.py`,
`src/kernel/scheduler_handler_execution.py` et
`src/kernel/scheduler_task_launch_preparation.py` établit que le chemin
canonique de lancement des tâches est actuellement intra-processus :

- le Scheduler prépare et commit un `SchedulerHandlerLaunchTicket` ;
- `SchedulerHandlerInstanceLifecycleService` construit directement une
  instance Python via une `SchedulerHandlerFactory` injectée et produit un
  `SchedulerHandlerExecutionLease` ;
- `SchedulerHandlerExecutionService` appelle directement
  `handler.execute(command, context)` dans une tâche `asyncio`, attend sa
  fin/annulation/expiration, puis ferme l'instance.

Ce chemin ne crée aucun processus worker et ne possède donc aucun PID de
worker à authentifier. Le lancement OpenRC démarre le processus principal du
Scheduler, pas un processus par handler.

**Décision d'intégration :** ne pas insérer de socket AF_UNIX/SCM_RIGHTS dans
ce cycle d'exécution intra-processus et ne pas convertir implicitement les
handlers existants en workers externes. Le transport SCM_RIGHTS reste une
primitive interprocessus disponible pour une future frontière de processus
explicitement déclarée.

La prochaine conception nécessaire, avant tout endpoint, est un contrat
optionnel de handler exécuté dans un processus distinct, dérivé du ticket
durable et de l'identité de tentative déjà connus du Scheduler. Ce contrat
devra préciser : qui crée le processus, comment le PID attendu est obtenu de
façon fiable par le parent après création, comment le canal socket est créé
et transmis, comment le bail de route est associé à la tentative, et comment
la terminaison/drainage synchronise les transferts FD. Le Scheduler conserve
l'admission, la priorité, le dispatch, l'annulation et la clôture ; aucun
nouveau Scheduler, bus ou daemon n'est introduit.

Aucun code runtime ni test n'a été modifié/validé dans cette étape : il s'agit
d'une décision d'architecture fondée sur le chemin d'exécution effectivement
présent.

### Décision — conserver le modèle commun des composants, sans workers implicites — 13 décembre 2026

La revue du modèle d'exécution conduit à ne pas créer de contrat générique
d'exécution des handlers dans des processus distincts. Le chemin actuel —
ticket durable préparé par le Scheduler, fabrique de handlers, cycle de vie
MissiPy et exécution sous contrôle du Scheduler — reste le modèle normal,
comme pour les autres composants.

Un composant n'a pas à devenir un processus externe pour utiliser les
interfaces MissiPy, publier/recevoir des messages cellulaires ou manipuler
des blocs de données. Le transport memfd local et les contrats existants
doivent être privilégiés lorsque cela suffit.

SCM_RIGHTS reste une capacité facultative de frontière système : il ne sera
utilisé que lorsqu'un composant doit réellement échanger des descripteurs
avec un processus indépendant (par exemple un logiciel externe ou un solveur
natif qui ne peut pas être intégré comme composant dans le processus courant).
Dans ce cas, l'adaptateur se place à la frontière de ce composant et réutilise
les contrats de route, les autorisations et le cycle de vie existants. Il ne
crée ni nouveau bus, ni registre, ni orchestrateur, ni mode worker imposé à
tous les handlers.

La proposition précédente d'un contrat générique de handler-processus est
donc écartée. Aucun worker, endpoint socket ou changement du chemin
d'exécution intra-processus n'est requis par cette décision.

### Raccordement process-local des blocs memfd aux composants existants — 13 décembre 2026

L'audit confirme que le raccordement commun existe déjà dans
`ComponentProxyBase` : un composant peut déclarer
`bind_data_blocks_access()` et reçoit alors une façade limitée à ses
propres blocs (`create/get/reference/read/duplicate/release`). Les composants
qui ne déclarent pas cette capacité ne reçoivent pas cette API. Le chemin
cellulaire reste le chemin canonique : proxy → Scheduler/politique/file →
Dispatcher → EventBus → proxy destinataire. Le Scheduler duplique les blocs
à l'admission, l'EventBus prépare une référence indépendante par destinataire,
et le destinataire acquiert ses propres descripteurs.

Le corps JSON des messages cellulaires est déjà encodé automatiquement dans
un memfd par le proxy commun ; les `DataHandle` binaires additionnels restent
des ressources explicites du composant. Aucun socket Unix ni worker n'est
nécessaire pour ce parcours local.

L'audit du cycle de vie a révélé que les blocs JSON créés uniquement pour
l'enveloppe d'un message restaient aussi référencés par le proxy émetteur
après duplication par le Scheduler, et que le destinataire conservait son
descripteur JSON après décodage. Ces deux références sont désormais
transitoires : l'émetteur ferme son exemplaire après le retour de
`Scheduler.emit()` (qui a déjà dupliqué les blocs admis), et le destinataire
ferme son exemplaire JSON après décodage. Les blocs binaires métier ne sont
pas concernés : ils restent détenus par le composant et doivent être libérés
explicitement après usage.

Fichiers modifiés :
- `src/runtime/component_proxy_base.py` : fermeture du bloc JSON reçu après
  décodage lorsqu'il appartient au destinataire ; conservation du bloc JSON
  émis, dont le handle est retourné au composant appelant.
- `tests/runtime/test_component_proxy.py` : assertions sur l'absence de
  corps JSON transitoires dans les ressources actives après un aller-retour
  composant-à-composant.

Les composants de collecte observabilité consultés ne déclarent pas encore
la capacité d'accès direct aux blocs binaires ; ils utilisent néanmoins déjà
le transport JSON memfd automatique pour leurs messages cellulaires. Il ne
faut pas leur ajouter la capacité binaire sans cas d'usage concret nécessitant
un tableau, un artefact ou un volume binaire distinct.

Validation locale non encore effectuée après ces modifications : Ruff,
Pyright et les tests runtime ciblés doivent être exécutés sur le checkout
Gentoo. Aucun résultat de test n'est présumé.


Correction après validation locale du 13 décembre 2026 :
- Ruff : toutes les vérifications ciblées passent.
- Pyright sur `component_proxy_base.py` : 0 erreur, 0 avertissement,
  0 information.
- Pytest ciblé : 60 tests passent et
  `test_component_proxy_transfers_json_cell_body_through_memfd` échoue,
  car le test vérifie que le `DataHandle` JSON retourné par `emit_event()`
  reste accessible au producteur. Ce comportement fait partie du contrat
  public ; la fermeture automatique côté émetteur a donc été annulée.
- Correctif publié : le producteur conserve le bloc et le libère
  explicitement ; le destinataire ferme uniquement sa copie JSON après
  décodage. Les tests doivent être relancés après ce correctif.


### Correction du cycle de vie des memfd dans le request/reply — 13 décembre 2026

Le contrôle local a révélé que le test request/reply attendait la disparition automatique du bloc JSON de la requête, alors que `emit_event()` retourne son handle au composant émetteur. Ce bloc reste donc une ressource du demandeur jusqu'à sa libération explicite. Le test capture désormais les handles retournés et les libère explicitement après réception et décodage de la réponse.

Une seconde fuite de durée de vie a été corrigée dans le chemin interne de réponse : `ComponentProxy._cell_message_loop()` ne transmet pas les handles de `reply_to()` à un appelant. Il libère donc les blocs JSON qu'il vient de créer une fois que `Scheduler.emit()` a effectué ses duplications pour la livraison. Le contrat public de `reply_to()` reste inchangé pour les appelants qui utilisent directement ses handles.

Fichiers modifiés : `src/runtime/component.py`, `tests/runtime/test_component_proxy.py`. Validation locale à refaire après récupération de ces commits ; aucun résultat de test n'est présumé.


### Audit des usages composants et cohérence documentaire memfd — 13 décembre 2026

L'audit du contrat de capacité confirme que `bind_data_blocks_access(access)` est une opt-in portée par `ComponentProxyBase`, et non une dépendance du contrat universel `Component`. La façade expose les opérations de création, lecture, duplication, référence et libération sur les ressources possédées par le proxy. Les tests couvrent l'absence de cette API sur un composant ordinaire ainsi que le cycle complet d'un bloc binaire entre deux composants opt-in.

Les composants de production examinés dans cet audit — notamment `LovePostgreSQLAuthorityComponent` et `KernelTelemetry` — n'exposent pas cette capacité. Ils n'ont donc pas à recevoir une API memfd directe sans besoin concret de données binaires. Le corps JSON des messages cellulaires est déjà pris en charge automatiquement par le proxy commun ; les blocs binaires restent une capacité explicite.

L'audit a également relevé des paragraphes documentaires périmés qui affirmaient que Scheduler/Dispatcher ne transportaient pas encore les objets memfd et que le transfert interprocessus n'avait aucune primitive. Ils ont été corrigés :
- le chemin composants memfd est intégré à Scheduler → PolicyEngine → PriorityQueue → Dispatcher → EventBus, avec duplication locale par destinataire ;
- `SCM_RIGHTS` et `SO_PEERCRED` existent comme primitives testées, mais ne sont pas raccordés à un endpoint ou worker interprocessus dans la composition Scheduler actuelle ;
- le descripteur JSON reçu est fermé après décodage ; les blocs binaires reçus restent détenus jusqu'à libération explicite ;
- le chemin de réponse interne libère les handles JSON qu'aucun appelant ne reçoit, après duplication par le Scheduler.

Fichiers documentaires mis à jour : `doc/architecture/LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md` et `doc/architecture/CELLULAR_MESSAGE_TRANSPORT.md`. Aucun changement de code runtime n'a été nécessaire dans cet audit. Les tests locaux déjà exécutés avant cette correction documentaire restent : Ruff réussi, Pyright 0 diagnostic, 61 tests ciblés réussis.

## Vérification du runtime Scheduler B et isolation de Git Exchange — 13 décembre 2026

L'audit du point d'entrée OpenRC confirme que `build_autonomous_scheduler()`
construit le Scheduler B canonique, son EventBus et son Dispatcher, puis
inscrit KernelTelemetry et LinuxHardwareCollector comme composants ordinaires
via ComponentProxy. PostgreSQL reste optionnel et n'est pas ouvert par défaut.
Cell Lens observe passivement le même EventBus ; le watcher Git Exchange est
une tâche applicative sœur, hors du cycle de vie du service Scheduler.

Le test d'intégration existant du service démarre réellement les composants,
interroge LinuxHardwareCollector par message cellulaire, vérifie un échantillon
CPU/mémoire et demande l'arrêt propre. Il complète les tests memfd et la suite
complète précédemment exécutée localement (5 016 réussis, 1 ignoré).

L'audit a révélé que Git Exchange appelait `subprocess.run()` pour les requêtes
`gh api` directement depuis sa coroutine. Comme le watcher partage la boucle
asyncio du Scheduler, ces appels synchrones pouvaient bloquer temporairement
le dispatch et les composants. Les lectures de l'arbre Git et des artefacts
sont désormais exécutées avec `asyncio.to_thread()` ; les callbacks métier
restent exécutés dans la boucle principale. Un test de battement vérifie que
la boucle continue de progresser pendant un appel GitHub lent.

Cette correction est publiée, mais doit encore être validée localement par
Ruff, Pyright et les tests du watcher/service avant d'être considérée comme
validée en runtime. Le démarrage effectif sous OpenRC, l'observation des
journaux et l'arrêt via signal restent à confirmer sur l'hôte Gentoo.



### Correction de la résolution du propriétaire ProjectV2 dans Git Exchange — 13 décembre 2026

Le contrôle du service OpenRC sur l'hôte Gentoo a confirmé que le processus
reste démarré, mais les journaux montrent que la publication du résultat
Git Exchange échoue lors de la résolution du projet `newicody/projects/3`.
La requête GraphQL combinait les champs `user(login:)` et
`organization(login:)` dans la même opération. GitHub renvoie une
erreur lorsque le login désigne un compte utilisateur et qu'il est interrogé
comme organisation ; cette erreur fait échouer toute la requête, même si le
champ utilisateur est valide.

La résolution interroge désormais séparément le propriétaire utilisateur,
puis l'organisation uniquement lorsque le type du compte ne correspond pas.
Les erreurs d'authentification, de permissions ou les autres erreurs GraphQL
ne sont pas absorbées par le mécanisme de repli. Des tests couvrent le compte
utilisateur `newicody` et le chemin organisation.

Le journal fourni confirme aussi que le watcher Git Exchange traite l'artefact
et arrive jusqu'à la publication de l'issue ; l'échec est donc localisé à la
résolution ProjectV2, après le traitement initial. La correction doit encore
être validée localement par Ruff, Pyright et les tests ciblés, puis par une
nouvelle tentative de publication réelle. Aucun résultat de validation
n'est présumé.


### Vérification ciblée de l'élément ProjectV2 après mutation — 13 décembre 2026

Le journal suivant la correction du type de propriétaire montre que la
mutation `addProjectV2ItemById` retourne un identifiant d'élément,
mais que la relecture immédiate de toute la connexion paginée du projet ne
retrouve pas systématiquement l'issue. La vérification précédente dépendait
donc d'une nouvelle énumération de la collection, alors que la mutation
fournit déjà l'identifiant précis de l'élément ajouté.

La vérification post-mutation interroge désormais directement ce nœud
`ProjectV2Item` par son identifiant et contrôle simultanément son
projet parent et l'identifiant GraphQL de l'issue. La recherche paginée reste
utilisée pour détecter/réutiliser un élément déjà présent avant mutation.
Des tests couvrent la confirmation exacte et les cas où le projet ou l'issue
ne correspondent pas.

Cette adaptation suit le contrat GraphQL documenté par GitHub : la mutation
retourne le nœud `ProjectV2Item` ajouté, et ce nœud expose son projet
et son contenu. La validation locale et une nouvelle observation du runtime
restent à effectuer ; aucun succès de publication n'est présumé.


## Progression — adoption du mode de livraison direct — 13 décembre 2026

Le mode de développement demandé par le mainteneur est désormais défini dans
les références normatives : commits directs et atomiques sur
`docs/unification-027x`, récupération et contrôles locaux par le mainteneur,
puis attente de son `go` avant l'étape suivante. Cette règle remplace le
parcours patch queue pour les nouvelles modifications conduites par l'assistant ;
elle ne supprime pas l'outillage ni les patchs historiques.

Première unité livrée : mise en cohérence de
`doc/history/code-rules/code_rule.md`, `doc/DEVELOPMENT_CONTRACT.md` et
`doc/ROADMAP.md`. Aucun changement runtime n'est inclus.

**État :** commit documentaire livré et validation locale confirmée par le
mainteneur : récupération fast-forward, `git show --check` et revue du
périmètre du commit.

**Prochaine unité proposée après validation et nouveau go :** poursuivre la
réconciliation de l'architecture Git Exchange/Copilot avec les décisions
actuelles (Issue racine/enfant, contexte serveur, orientation Copilot,
plan détaillé, arbitrage indépendant du serveur et admission finale Scheduler).
Cette étape reste documentaire et d'audit tant que les contrats et flux
existants n'ont pas été vérifiés précisément.


## Audit vérifié — identité Issue-first et chaîne Git Exchange/Copilot — 13 décembre 2026

L'audit du code sur `docs/unification-027x` confirme que l'identité durable
PostgreSQL a progressé au-delà de certaines descriptions historiques de cette
roadmap : `ResearchProjectSnapshot` utilise le schéma v3, rend ProjectV2
facultatif et calcule l'identité du projet depuis `repository +
root_issue_ref`. Il conserve séparément les références de l'Issue source et
de l'Issue résultat. Les anciens paragraphes qui décrivent encore un snapshot
exigeant un `project_id` ou une identité durable dépendante de ProjectV2 sont
historiques et ne décrivent plus le code actuel.

Le transport Git Exchange reste en revanche à migrer :

- L'enveloppe v1 porte un seul `issue_number` ; le chemin d'artefact et les
  références attendues par le snapshot sont calculés depuis l'Issue source.
  L'Issue racine n'est pas portée explicitement dans l'enveloppe.
- `GitHubIssueProjectLineage` expose racine, source, résultat et une liste
  d'Issues vérifiées, mais pas les relations parent-enfant qui prouvent leur
  filiation. L'intake vérifie les identités source/résultat et le cycle ; la
  preuve d'ascendance doit être rendue explicite dans le contrat de résolution.
- Le publisher historique crée/réutilise une Issue résultat sous l'Issue
  passée comme source. Si cette source est une enfant, la publication peut
  créer une hiérarchie imbriquée au lieu de rattacher le résultat directement
  à la racine.
- Le snapshot durable persiste les références et digests de l'artefact initial
  et du plan Copilot, mais ne référence pas encore les quatre artefacts cibles
  distincts (contexte, orientation, plan détaillé, arbitrage).

Le flux Copilot réellement présent reste monophasé : le script
`run_autodoc_copilot_server_plan.py` produit un `copilot_server_plan`
directement lié à l'artefact initial. Le validateur connaît quatre rôles
d'enveloppe, mais le validateur de chaîne historique ne valide que la chaîne
initiale / réponse serveur / affinage. Le workflow de template déclenche le
plan à l'ouverture de l'Issue résultat. Il n'y a pas encore de production
distincte d'orientation ni d'arbitrage serveur indépendant.

Le contexte réel est déjà collecté par le processeur depuis le Scheduler et
les composants via `ServerComponentStateSnapshot`, puis agrégé par
`ServerScientificFramingAssessment`. Il sert actuellement à composer
l'Issue résultat ; les snapshots sont des entrées temporaires du publisher,
pas un artefact Git `server-context.json` append-only.

L'intake actuel persiste le plan comme proposition et émet
`SCHEDULER_ROUTE_REQUEST` avec `proposal_only` et
`execution_authorized=false`. Le watcher reste un transporteur/validateur.
La future adjudication serveur devra précéder cet intake ; elle ne devra
jamais prendre la place de l'admission Scheduler.

**Ordre de migration proposé :**

1. Faire évoluer l'enveloppe et les références d'artefacts pour distinguer
   explicitement racine, source, résultat et cycle ; ancrer les nouveaux
   chemins sur la racine tout en lisant les anciens chemins source.
2. Rendre la filiation parent-enfant vérifiable par des relations explicites,
   puis corriger le publisher pour rattacher les Issues de travail et résultat
   à la racine canonique sans créer de hiérarchie accidentelle.
3. Ajouter les rôles et contrats append-only du contexte serveur, de
   l'orientation, du plan détaillé et de l'arbitrage, avec digests et liens de
   prédécesseur ; préserver la compatibilité des artefacts historiques.
4. Séparer les deux appels Copilot et ajouter l'arbitrage serveur indépendant,
   fondé sur les composants, versions, contrats et disponibilités réellement
   observés.
5. Faire accepter à l'intake Scheduler uniquement l'artefact arbitré, tout en
   conservant l'admission et l'orchestration comme autorités exclusives du
   Scheduler.

**État de cette étape :** audit documentaire et réconciliation des sources
de vérité ; aucun changement runtime inclus. Prochaine unité après validation
et nouveau `go` : définir précisément le contrat de filiation et le schéma
d'enveloppe racine/source/résultat, avant toute modification des producteurs,
du watcher ou de l'intake.

## Contrat normatif de filiation GitHub et enveloppe Git Exchange v2 — 13 décembre 2026

Cette tranche fixe la conception avant toute modification runtime. Elle
formalise le schéma cible
`missipy.github.git_artifact_exchange_envelope.v2` et la preuve de filiation
`missipy.github.issue_lineage_proof.v1`.

Décisions contractuelles :

- L'identité durable reste `repository + root_issue_ref`. L'enveloppe porte
  explicitement `root_issue_ref`, `source_issue_ref` et
  `result_issue_ref` (nullable avant création du résultat), avec
  `cycle_ordinal`. Le champ ambigu v1 `issue_number` disparaît de v2.
- La source peut être la racine ou une descendante ; sa filiation est prouvée
  par une chaîne ordonnée d'arêtes parent-enfant directes.
- L'Issue résultat doit être une enfant directe de la racine, même si la source
  est plus profondément imbriquée.
- La preuve repose sur l'API REST GitHub Sub-Issues
  (`GET .../issues/{issue_number}/parent`). Une liste d'Issues vérifiées,
  un lien connexe ou une appartenance ProjectV2 ne prouvent pas l'ascendance.
  Le serveur revérifie live les relations avant publication et intake.
- Les nouveaux chemins sont ancrés sur le numéro de l'Issue racine et
  distinguent les sources :
  `autodoc/exchanges/issues/<root>/cycles/<cycle>/sources/<source>/<artifact>.json`.
- Les chemins v1 source-based restent lisibles sans réécriture. Une lecture
  v1 exige une résolution de lignée indépendante ; toute nouvelle écriture
  utilise v2.
- Les conflits de contenu pour un même dépôt/racine/cycle/source/rôle sont
  rejetés ; les répétitions identiques restent idempotentes. Les digests et
  prédécesseurs conservent leur vérification append-only.
- Le watcher n'acquiert aucune responsabilité d'ascendance, d'admission ou
  d'exécution. Le serveur vérifie la filiation, l'intake vérifie la cohérence
  durable et le Scheduler reste l'autorité d'admission.

La définition s'appuie sur le point d'accès GitHub officiel « Get parent
issue » et sur la liste officielle des endpoints Sub-Issues. La relation
Sub-Issue est distincte des relations génériques entre Issues. Elle est
également compatible avec les Issues enfants cross-organization de GitHub,
mais cette première version du contrat MissiPy borne explicitement les trois
rôles au même dépôt ; l'extension multi-dépôt nécessitera une révision dédiée.

**Périmètre livré :** architecture et roadmap uniquement. Aucun producteur,
publisher, watcher, intake, snapshot PostgreSQL ou Scheduler n'a été modifié.
Aucun test runtime n'est revendiqué.

**Prochaine unité proposée après validation locale et nouveau `go` :**
traduire ce contrat en évolution compatible du contrat Python
`git_artifact_exchange` et de ses tests purs, en conservant la lecture v1 et
sans encore modifier le publisher, le watcher ou l'intake.


## Implémentation initiale du contrat Git Exchange v2 — 13 décembre 2026

Le contrat Python pur introduit une enveloppe v2 Issue-first en parallèle du
lecteur v1 historique. Les nouvelles écritures utilisent les références
explicites root_issue_ref, source_issue_ref et result_issue_ref, l'ordinal du
cycle, un chemin root-scoped séparant les sources, le digest du payload et
une preuve structurée de filiation.

Les rôles v2 forment la chaîne typée server_context, copilot_orientation,
copilot_detailed_plan et server_adjudication. Le contexte serveur est
l'artefact initial sans prédécesseur ; chaque rôle suivant référence le rôle
précédent et son digest. Les rôles v1 restent acceptés par le validateur v1
sans être proposés pour les nouvelles écritures v2.

Le validateur v2 vérifie syntaxiquement les références canoniques dans le
même dépôt, la cohérence racine/source/résultat, le chemin, le rôle et son
producteur, les digests, les prédécesseurs, les invariants de transport et la
structure de preuve. Il contrôle que la chaîne source est une ascendance
directe acyclique de la racine et que le résultat est enfant direct de la
racine. Cette validation pure ne contacte pas GitHub et ne certifie donc pas
la réalité des relations : le serveur doit toujours relire l'API Sub-Issues
live avant publication et intake.

**Périmètre livré :** contrat pur, tests unitaires de structure v2 et
compatibilité de lecture v1. Aucun publisher, watcher, intake, snapshot
PostgreSQL ou Scheduler n'a été modifié. Les tests doivent être exécutés
localement avant de considérer cette unité validée.

**Étape suivante après validation locale et nouveau go :** adapter le
publisher pour produire les enveloppes v2 et résoudre la racine ainsi que la
preuve parent-enfant avant toute mutation GitHub.


## Producteur Git Exchange server_context v2 — 13 décembre 2026

Le publisher serveur produit maintenant l'artefact server_context v2 à
partir des snapshots réels collectés par le Scheduler et de l'évaluation de
cadrage scientifique. Le chemin Git est root-scoped conformément au contrat.

Avant toute écriture Git, le publisher vérifie l'existence de l'Issue source,
puis remonte chaque relation parent-enfant directe via l'API REST GitHub
Sub-Issues. Il conserve les arêtes ordonnées de la racine vers la source,
détecte les cycles, refuse les parents incohérents et borne la profondeur à
32. Une erreur API autre que l'absence explicite de parent n'est pas assimilée
à une racine.

L'artefact porte result_issue_ref null et result_parent null. Aucune
Issue résultat n'est créée et aucune mutation ProjectV2 n'est réalisée. Le
transport Git commun valide les enveloppes v2, applique une politique
append-only, contrôle les collisions d'identité, de digest et de filiation,
et traite une reprise identique comme un no-op. La voie de publication v1
reste disponible.

Le processeur conserve la collecte de contexte par le Scheduler et transmet
explicitement la branche Git au publisher. Ses observations décrivent
désormais la publication de server_context.

Hors périmètre : watcher, intake, snapshot PostgreSQL, workflow Copilot,
Scheduler, orientation, plan détaillé et adjudication. Ces phases restent à
migrer séparément après validation de cette première tranche.

Validation locale : à effectuer par le mainteneur après récupération du
commit ; aucun résultat Ruff ou pytest n'est présumé.


### Correction de l'intégrité du commit publisher server_context v2 — 13 décembre 2026

La validation locale du commit `a010892d` a révélé une concaténation accidentelle dans le test du transport Git Exchange : une copie du début du fichier avait été insérée au milieu du dernier test de collision de filiation. Cette corruption empêchait la collecte pytest. Ruff a également signalé des imports non formatés, un retour `None` inutile et la perte du bit exécutable du publisher Git commun. Ces défauts sont corrigés dans le commit suivant ; la validation Ruff et pytest doit être rejouée par le mainteneur avant de considérer la tranche server_context v2 comme validée.


Le contrôle suivant a confirmé les 44 tests ciblés (`44 passed`) ; Ruff a isolé un dernier défaut de séparation entre imports tiers et imports du projet dans le test du publisher serveur. Cette correction de formatage clôt le nettoyage de validation de la tranche `server_context` v2 ; le mainteneur doit relancer Ruff avant de passer à la tranche `copilot_orientation` v2.

## Producteur Copilot copilot_orientation v2 — 13 décembre 2026

Le nouveau producteur `tools/run_autodoc_copilot_orientation.py` lit
l'enveloppe `server_context` v2, vérifie son schéma, son rôle et son
dépôt, puis demande à Copilot une orientation de recherche intermédiaire.
Le contrat de sortie distingue la formulation du problème, l'axe directeur,
la forme de solution, les éléments d'architecture, les responsabilités des
composants, leurs interactions, les livrables, les critères, les alternatives
et les questions ouvertes.

Le schéma interdit de confondre cette orientation avec le plan détaillé :
aucune séquence d'exécution, commande, invocation d'outil, affectation de
laboratoire, estimation budgétaire ou planification n'est demandée. Les
sections structurantes doivent être non vides ; alternatives et questions
ouvertes peuvent rester vides si le contexte ne permet pas de les établir.

Le producteur construit une enveloppe v2 `copilot_orientation` liée
au digest et à la référence exacts de `server_context`. Il conserve
l'identité racine/source/résultat, le cycle et la preuve de filiation. La
proposition porte `proposal_only=true`, `trusted=false` et
`execution_authorized=false`. Elle est écrite localement ; la
publication reste confiée au publisher Git commun append-only.

**Périmètre livré :** producteur Copilot et tests ciblés. Le workflow GitHub,
le plan détaillé, l'arbitrage serveur, l'intake et le Scheduler ne sont pas
modifiés. Aucun résultat Ruff ou pytest n'est présumé ; validation locale
requise avant la tranche suivante.


## Correction du contrat candidat Copilot et de la sélection server_context — 13 décembre 2026

La validation locale de l'intégration a révélé deux écarts entre le transport
du candidat et le contrat Git Exchange v2. Le digest canonique du payload est
une chaîne hexadécimale SHA-256 de 64 caractères, sans préfixe ; le contrat
du candidat applique désormais exactement ce format, sans modifier le format
des enveloppes v2.

La recherche du server_context est maintenant explicitement bornée par les
trois dimensions présentes dans le chemin canonique : Issue racine, cycle et
Issue source. Le workflow transmet le numéro racine extrait du chemin du push
au fetcher, qui refuse toujours une sélection absente ou ambiguë. Le modèle de workflow et le workflow actif du dépôt `newicody/projects`
sont mis à jour en cohérence.

La correction inclut également les imports signalés par Ruff et l'import
manquant de SimpleNamespace dans le test d'intake. La validation Ruff et les
tests ciblés doivent être rejoués localement ; aucun résultat n'est présumé.

## Correction — extraction de l'orientation Copilot depuis JSONL

Le producteur `tools/run_autodoc_copilot_orientation.py` doit interpréter `--output-format=json` comme un flux JSONL : chaque ligne est un événement indépendant. L'orientation est extraite du contenu d'un événement `assistant.message`, puis soumise sans assouplissement au contrat exact des dix champs et à la validation du candidat non autoritatif. Les événements d'outils, de progression ou de session ne sont pas des réponses d'orientation. Une absence de réponse conforme reste un échec explicite. La validation de cette correction comprend un test du format JSONL réellement documenté et un test négatif empêchant d'accepter un contenu provenant d'un événement non assistant.

État au 14 décembre 2026 : défaut identifié lors du premier essai réel de l'Issue #83 ; correction du parseur en cours de livraison, validation locale mainteneur en attente. Le fonctionnement de bout en bout ne sera déclaré opérationnel qu'après un nouveau run réussi, la création du candidat, sa réception par le serveur et la publication du second avis.

Correction complémentaire après validation locale du commit `067ef767c6c050df61d0dcffcfcb4f3414216f9d` : un flux JSONL reconnu comme flux d'événements ne doit jamais retomber sur l'analyse générique du document complet lorsque aucun événement assistant valide n'a été extrait. Cette reprise générique permettait à tort de trouver un objet d'orientation imbriqué dans un événement `tool.result`. Le parseur conserve désormais la distinction « flux d'événements reconnu » même lorsque celui-ci ne contient aucun événement assistant, et échoue explicitement dans ce cas. Le test négatif couvre plusieurs lignes JSONL. Validation locale du correctif en attente.


Correction du test négatif JSONL — 14 décembre 2026

La validation locale du commit `4cf05f483b338a63d37446ed7e8439b5bde5bf71` a montré que le test négatif utilisait le séparateur littéral `\\n` (deux caractères) au lieu du retour à la ligne `\n`. Le test ne construisait donc pas deux événements JSONL distincts et ne vérifiait pas le cas annoncé. Le séparateur est corrigé ; le parseur de production reste inchangé. La validation locale Ruff, pytest et `git show --check` de cette correction reste à effectuer.


## Idempotence de la reprise du contexte serveur v2 — 14 décembre 2026

Le chemin canonique d'un artefact `server_context` est unique par dépôt,
racine, cycle, source et rôle. Une reprise du watcher peut donc reconstruire
le même contexte initial avec des horodatages et des compteurs de snapshots
différents. Ces mesures dynamiques modifient le digest du payload sans
constituer une nouvelle contribution pour le même artefact initial.

Le publisher traite désormais cette situation comme un replay sans écriture
uniquement si l'identité v2 et la filiation parent-enfant sont identiques et
si `payload.request.initial_artifact_ref` ainsi que
`payload.request.initial_payload_digest` sont présents et identiques entre
les deux enveloppes. Une liaison absente ou différente reste une collision.
Pour tous les autres rôles v2, l'égalité du digest reste obligatoire. Cette
règle ne remplace pas l'append-only : une nouvelle observation substantielle
nécessite un nouveau cycle.

Les tests couvrent le replay avec snapshots dynamiques différents, le rejet
d'un contexte lié à un autre artefact initial et le maintien des contrôles de
collision de filiation. Validation Ruff et pytest ciblés à effectuer après
récupération du commit ; aucun résultat n'est présumé.


## Raccordement SQL des mutations de contexte — première tranche — 14 décembre 2026

La relecture des contrats, de l'architecture et des Code Rules confirme une séparation stricte entre runtime et mémoire durable :

- Le Scheduler garde l'état d'exécution vivant et les décisions de continuation.
- Le spécialiste conserve une expérience structurée et réutilisable à travers ses sorties, preuves, résultats, mesures, runs, lots, checkpoints et révisions de capacités autorisées. Cette expérience n'est pas une copie de son runtime.
- PostgreSQL conserve les identités, révisions, liaisons de contexte minimales et reçus transactionnels ; les connaissances durables validées sont projetées vers Qdrant après leur enregistrement SQL. Cette précédence ne bloque ni les recherches Qdrant en amont ni, sous statut et durée de vie explicites, les indexations exploratoires provisoires. OpenVINO/E5 encode les contenus textuels sélectionnés.
- Les LLM partagent les autorités de mémoire MissiPy. L'application compose leurs contextes, historiques et permissions ; les contenus produits gardent la provenance du modèle/version et des sources.

Première implémentation : `PostgreSQLSchedulerTaskMutationPort` persiste seulement les champs de liaison de révision et les reçus idempotents. Il reçoit un port d'état Scheduler vivant ; il ne stocke ni `TaskContextRuntimeState` complet, ni état de session LLM, ni environnement d'exécution spécialiste. Le contrôle de version de liaison est distinct de la version de cycle de vie de `scheduler_tasks`. Les mutations de liaison et le reçu sont atomiques ; la synchronisation du runtime intervient après commit et peut être réconciliée par replay exact.

Le fork crée également une liaison de contexte pour la tâche spécialiste dérivée, mais cette tranche ne prétend pas encore créer ni promouvoir un nouveau membre du graphe Scheduler. La liaison conserve explicitement la correspondance `specialist-task:` → `scheduler-task:` issue de la projection canonique ; elle reste nulle pour le fork tant que Scheduler n'a pas projeté/admis sa nouvelle tâche, puis peut être attachée par le port. Cette conséquence reste à raccorder par le mécanisme canonique de continuation/admission ; aucune création directe de Scheduler, graphe ou handler n'est autorisée dans le port SQL.

**Fichiers de cette tranche :** `src/context/scheduler_task_context_mutation_sql_authority_0287.py`, son test DB-API/SQLite, `doc/architecture/RESEARCH_AND_CONTEXT.md` et `doc/architecture/RESEARCH_EXPERIMENT_DATA_MODEL.md`.

**État :** implémentation préparée sur la branche unique ; Ruff et pytest ne sont pas exécutés ici. La composition effective dans Scheduler B, la réhydratation du runtime depuis les autorités existantes et l'intégration de la filiation des forks restent des étapes distinctes à valider.


## Doctrine de circulation PostgreSQL / Qdrant — précision du 14 décembre 2026

La règle de projection ne doit pas être interprétée comme un pipeline global imposant PostgreSQL avant toute interaction Qdrant.

- PostgreSQL est l'autorité transactionnelle des objets durables, identités, versions, relations, preuves et validations.
- Qdrant est une projection de rappel sémantique reconstructible. Le Scheduler et les spécialistes peuvent le consulter en premier, puis réhydrater les objets durables depuis PostgreSQL et vérifier leur version, digest, provenance, fraîcheur, statut et périmètre de sécurité.
- Pour une connaissance validée destinée à la mémoire durable, l'objet faisant autorité est enregistré dans PostgreSQL avant la projection Qdrant. La projection est asynchrone, idempotente et versionnée ; elle peut être retardée, rejouée ou reconstruite.
- Une hypothèse ou un artefact exploratoire peut être indexé avant promotion uniquement dans un périmètre provisoire explicitement isolé, avec statut, provenance, portée et expiration/nettoyage. Il ne peut être présenté comme preuve ou connaissance validée.
- Les embeddings E5/OpenVINO ne sont produits que pour les contenus textuels sélectionnés. Les mesures numériques brutes, lots Monte-Carlo et états runtime ne sont pas vectorisés en masse. Les dimensions et versions d'espaces vectoriels restent explicites et incompatibles entre elles sans transformation dédiée.
- La similarité Qdrant sert à retrouver des candidats, jamais à établir vérité, confiance, probabilité ou validité scientifique. La validation, la promotion et les arbitrages restent sous les contrats métier et l'autorité du Scheduler.

Cette précision ne change pas le runtime. Elle corrige la portée de l'ordre d'écriture, et sera appliquée lors du raccordement des composants PostgreSQL, Qdrant et OpenVINO/E5 dans Scheduler B.


## Exécution non bloquante des requêtes PostgreSQL cellulaires

Le composant PostgreSQL conserve les adaptateurs DB-API synchrones déjà
validés, mais leur exécution est déportée hors de la boucle asyncio avec
`asyncio.to_thread`. La boîte de réception cellulaire du proxy traite les
requêtes séquentiellement : cette sérialisation protège la connexion unique
du composant tandis que le reste du runtime coopératif continue de progresser.
Cette évolution ne crée ni pool de connexions ni worker/orchestrateur parallèle.
Un test vérifie qu'une opération SQL lente ne bloque pas la boucle événementielle.

## Nettoyage memfd après annulation d'une requête PostgreSQL — 15 décembre 2026

Une requête DB-API exécutée avec `asyncio.to_thread` ne s'arrête pas lorsque
la coroutine qui l'attend est annulée. Le composant PostgreSQL attend donc
désormais la fin effective du worker avant de propager l'annulation et de
libérer les blocs memfd entrants. La connexion détenue par le composant ne
peut ainsi pas être fermée pendant qu'un thread l'utilise encore au moment
de l'arrêt ordonné du composant.

Le test de régression bloque volontairement le worker, annule la requête,
vérifie que le bloc reste lisible et non libéré, puis autorise le worker à
terminer et vérifie le nettoyage. Cette correction ne crée ni contrat de
durée de vie autonome, ni gestionnaire de blocs, ni pool de connexions :
la fin effective de la tâche déclenche le nettoyage, sous réserve que tout
accès physique soit réellement terminé.

## Notifications de révision aux laboratoires par le transport cellulaire — 15 décembre 2026

L'exécution d'un impact de contexte adresse désormais ses notifications aux composants laboratoire avec le message cellulaire typé `laboratory.context.update`, et non avec un événement métier non adressé à leur boîte de réception. La notification conserve ses références de tâche, décision, plan et révision cible ; le laboratoire vérifie son schéma et son destinataire, puis conserve la dernière notification reçue par tâche dans son état de travail.

Cette première liaison rend le changement de révision visible au laboratoire sans lui transférer l'autorité de décision ni prétendre que le contexte de calcul du spécialiste est déjà reconstruit. Le prochain raccordement doit faire consommer ces références par l'assemblage du contexte et relier la mutation des tâches à l'autorité PostgreSQL autonome, via les opérations cellulaires existantes.


## Autorité SQL des mutations de contexte découplée du runtime — 15 décembre 2026

Le composant PostgreSQL possède maintenant un store dédié aux mutations de
liaison de contexte. Il reçoit une commande de mutation, un snapshot minimal
et versionné de l'état fourni par le Scheduler, ainsi que la référence de la
tâche Scheduler canonique. Il valide les invariants de mutation et la version
optimiste, puis enregistre atomiquement la liaison et le reçu idempotent.

Le store ne reçoit aucun port runtime, ne résout aucune tâche dans le graphe
Scheduler et ne modifie aucun état d'exécution. En cas de replay exact, il
retourne le reçu SQL existant ; c'est au Scheduler de réconcilier son propre
runtime. Les forks conservent une liaison spécialiste préparée, sans identité
Scheduler tant que la projection/admission canonique n'a pas eu lieu.

Le composant expose cette capacité par l'opération allowlistée
`scheduler.task_context.mutation.apply`, sur le contrat cellulaire PostgreSQL
existant. La connexion et la transaction restent détenues par le composant.
Cette tranche prépare la frontière SQL autonome ; le client cellulaire
Scheduler, l'application runtime après commit et la réconciliation du replay
restent à raccorder avant de déclarer l'exécution de bout en bout opérationnelle.
Validation locale Ruff et pytest ciblés requise après récupération du commit.


### Requêtes de service cellulaires du Scheduler par memfd

- Le Scheduler dispose désormais d'un chemin de requête interne corrélé vers un composant, autorisé par sa politique et transporté par l'EventBus avec enveloppe JSON memfd.
- Les réponses utilisent le même mécanisme : le canal Request est conservé jusqu'à la publication, la réponse est livrée par memfd au point d'entrée Scheduler, puis décodée et libérée.
- Le chemin direct de réponse EventBus est réservé à la réponse corrélée imbriquée afin d'éviter de bloquer la boucle de dispatch du Scheduler en attendant un événement qu'il devrait lui-même dépiler.
- Reste à connecter ce client au port de mutation des révisions, puis à appliquer et réconcilier l'état runtime Scheduler après le commit PostgreSQL.

## Client cellulaire générique et client PostgreSQL typé — 15 décembre 2026

Le proxy de composant expose maintenant une surface ComponentCellAccess distincte de l'accès aux blocs, injectée via le hook facultatif bind_cell_access. Son appel request_cell utilise l'identité de la cellule, l'EventBus canonique, la corrélation Request/réponse, le contrôle de politique et le même transport memfd que les autres messages cellulaires.

Le corps JSON de commande est un bloc memfd d'enveloppe. Les données volumineuses restent dans des blocs distincts référencés par DataHandle ; elles ne sont ni copiées en base64 dans le JSON ni sérialisées dans l'enveloppe. La réponse est corrélée et décodée par le proxy ; les blocs binaires reçus restent détenus par le proxy appelant jusqu'à leur consommation et leur libération explicite. Les délais dépassés, annulations, erreurs de publication, refus de politique et réponses invalides déclenchent le nettoyage des livraisons et des descripteurs concernés.

Un client PostgreSQL typé utilise ce chemin avec le contrat missipy.postgresql.command.v1, les opérations allowlistées et une enveloppe de résultat qui référence un bloc memfd vérifié (schéma, taille et digest). Il ne reçoit ni connexion PostgreSQL ni possibilité d'envoyer du SQL arbitraire.

**Périmètre livré :** primitive d'appel cellulaire pour les composants et client typé PostgreSQL. Ce lot ne prétend pas encore raccorder le client à l'exécution des mutations de contexte ni activer PostgreSQL dans la composition OpenRC. L'introspection du serveur, la vérification de disponibilité PostgreSQL par OpenRC, la configuration locale des identifiants et les tests intégrés restent à réaliser dans cet ordre. Les tests de développement seront ajoutés après l'implémentation fonctionnelle complète, conformément à la décision du mainteneur.


## 2026-12-15 — Client PostgreSQL compatible avec les deux frontières cellulaires

Le client PostgreSQL typé accepte maintenant les deux chemins cellulaires déjà présents, sans créer de transport parallèle :

- depuis un composant, `ComponentCellAccess.request_cell()` retourne l'événement corrélé ; le client vérifie l'enveloppe, le DataHandle, la taille et le digest, lit le bloc résultat puis libère tous les handles reçus ;
- depuis un handler du Scheduler, `Scheduler.request_cell()` retourne l'enveloppe et le résultat JSON déjà réhydraté après vérification des blocs memfd par le Scheduler ; le client valide à nouveau le type d'opération et la structure de résultat.

Le chemin Scheduler ne prend pas encore en charge les blocs d'entrée volumineux ; le client refuse explicitement de les transmettre par ce chemin au lieu de les ignorer. Les opérations de mutation du contexte restent petites et utilisent le mapping JSON typé.

Cette adaptation rend le client utilisable depuis un handler existant sans contourner le Scheduler. Elle ne câble pas encore l'exécution des impacts : le dépôt ne fournit pas actuellement de port runtime concret permettant de reconstruire `TaskContextRuntimeState` à partir des tâches Scheduler canoniques et de leur liaison explicite aux `specialist-task`. Le modèle `SchedulerTask` utilise `scheduler-task:`, tandis que les contrats d'impact utilisent `specialist-task:`; la projection métier existante doit fournir cette correspondance et les références laboratoire/spécialiste/conversation. Ne pas déduire ces champs de `context_refs` par heuristique ni réintroduire l'ancien adaptateur SQL injectant un runtime vivant.

Prochaine étape obligatoire avant le câblage de l'impact : identifier le propriétaire runtime réel des graphes/tâches et la projection canonique `specialist-task` → `scheduler-task`, puis fournir à l'exécution Scheduler un port d'état/mutation qui applique la transition au runtime après le reçu SQL, avec reprise idempotente si la synchronisation runtime échoue. Le composant PostgreSQL conserve uniquement les liaisons de contexte et les reçus durables. Les tests restent différés jusqu'à l'achèvement fonctionnel demandé par le mainteneur.

## Transport memfd incrémental pour les blocs volumineux — 15 décembre 2026

L'audit des wrappers confirme que le proxy de composant reste propriétaire des descripteurs memfd et expose l'accès aux composants via ses façades existantes. Le bloc immuable était toutefois créé uniquement depuis un objet bytes-like et lu en matérialisant l'intégralité de son contenu. Cela pouvait doubler la mémoire consommée lors des transferts volumineux.

Le runtime expose maintenant la création d'un bloc à partir d'une source de chunks et la lecture incrémentale avec vérification SHA-256 à l'épuisement du flux. La façade de blocs du proxy rend ces capacités disponibles sans exposer la gestion des descripteurs au composant métier. L'opération PostgreSQL d'enregistrement d'artefact vérifie désormais taille, schéma et digest sans construire une seconde copie complète en mémoire.

Le pilote installé est déjà psycopg v3, chargé paresseusement par le binding PostgreSQL. Son usage de COPY doit être réservé aux opérations tabulaires réellement adaptées ; les artefacts binaires ne doivent pas être transformés arbitrairement en lignes SQL. L'autorité SQL actuelle ne stocke que les descripteurs d'artefacts : le contenu doit être géré par le stockage désigné par storage_ref. Aucun backend de stockage durable des octets n'est actuellement établi par cette tranche. Il faut donc identifier le contrat et le backend de stockage réel avant d'implémenter une lecture/écriture d'artefact de bout en bout.

La connexion PostgreSQL actuelle exige encore un mot de passe provenant d'une variable d'environnement et la configuration manuelle impose un hôte loopback. Cela ne correspond pas encore à la phase d'installation sans authentification applicative demandée : l'introspection en lecture seule du serveur doit précéder la modification de la configuration, des rôles et des tables. Les contrôles OpenRC de disponibilité restent à raccorder ensuite.

Aucun test de développement n'a été ajouté ni exécuté, conformément à la décision de différer la suite de tests jusqu'à l'achèvement fonctionnel.

## Introspection PostgreSQL et préparation du raccordement OpenRC — 15 décembre 2026

L'audit du runtime confirme que `build_autonomous_scheduler()` accepte déjà un `LovePostgreSqlAuthorityComponent` optionnel, mais que `tools/run_autonomous_scheduler_openrc_0289.py` construit actuellement le Scheduler sans lui fournir de composant PostgreSQL. Aucun contrôle de disponibilité PostgreSQL n'est donc effectué par le lanceur. Le service OpenRC reste propriétaire du processus Scheduler ; l'ajout du composant devra se faire dans la composition process-local, avec une politique explicite de dépendance facultative/obligatoire et sans faire du Scheduler un intermédiaire SQL.

Le binding PostgreSQL charge déjà psycopg v3 à la demande. Il exige actuellement une variable d'environnement contenant un mot de passe, impose un hôte loopback dans la configuration manuelle et exécute `CREATE SCHEMA IF NOT EXISTS`, puis initialise plusieurs familles de tables au démarrage. Ces opérations de mutation du serveur doivent rester suspendues jusqu'à l'inventaire réel de l'installation et à la validation du schéma cible. L'accès local initial pourra utiliser le compte système PostgreSQL et l'authentification locale effectivement configurée, sans introduire une authentification applicative.

Le chemin `context.artifact.put` valide maintenant le bloc memfd par lecture incrémentale, puis enregistre uniquement `ContextArtifactDescriptor` dans SQL. Le contenu n'est pas persisté par cette opération ; `storage_ref` désigne un backend externe qui n'est pas encore implémenté dans cette chaîne. Les stockages de fichiers utilisés par les échanges GitHub et les rapports opérateur sont spécialisés et ne constituent pas encore un backend générique d'artefacts de recherche. Il faut définir/réutiliser un stockage durable adressé par digest, puis relier les opérations de dépôt et de réhydratation à ce stockage. Psycopg v3 pourra utiliser ses flux `COPY` pour les données tabulaires adaptées, sans transformer arbitrairement les artefacts binaires en lignes SQL.

Le script `tools/introspect_postgresql_readonly.sh` a été ajouté pour inventorier, depuis un shell root Gentoo/OpenRC, l'état du service, les paramètres actifs du serveur, les rôles sans lire leurs secrets, les bases, schémas, tables, colonnes, extensions, règles pg_hba parsées et connexions actives. Les requêtes SQL sont exécutées sous le compte système `postgres` et le script ne crée/modifie aucun rôle, base, schéma, table, fichier de configuration ou règle d'authentification. Il doit être exécuté et son résultat examiné avant d'activer le binding PostgreSQL ou de décider des migrations.

Aucun test de développement n'a été ajouté ni exécuté ; la suite de tests reste différée jusqu'à la fin de l'implémentation fonctionnelle.

## Mise en place PostgreSQL après inventaire réel — 15 décembre 2026

L'inventaire exécuté en root sur Gentoo confirme PostgreSQL 18.6 actif, le rôle de connexion `autodoc`, la base `autodoc`, une écoute locale sur 127.0.0.1:5432 et l'authentification SCRAM pour les connexions TCP. Le service OpenRC installé est versionné : `postgresql-18`. Le script d'inventaire accepte désormais `AUTODOC_POSTGRESQL_OPENRC_SERVICE` et utilise `postgresql-18` par défaut au lieu du nom générique inexistant `postgresql`.

La configuration manuelle PostgreSQL porte désormais directement le mot de passe de la base dans son fichier INI protégé. Le chargeur refuse un fichier accessible au groupe ou aux autres utilisateurs ; le secret n'est jamais inclus dans les mappings publics ni les reçus. Il s'agit uniquement de l'authentification PostgreSQL du rôle `autodoc`, pas d'une authentification applicative MissiPy.

Le démarrage du composant ne doit plus créer de schéma ni initialiser des tables. Il vérifie l'existence du schéma installé, configure le `search_path` de sa connexion puis utilise les stores déclarés. La nouvelle commande `tools/install_postgresql_schema_0287.py` est le point d'entrée explicite d'installation : elle crée le schéma et initialise idempotemment les tables déjà définies par les stores SQL, puis prépare la révision racine configurée. Elle doit être exécutée une fois après configuration du compte PostgreSQL et avant le démarrage du composant. Aucun changement de rôle, de base, de `pg_hba.conf` ou de service PostgreSQL n'est effectué par cette commande.

Le composant PostgreSQL est désormais activé dans la composition du lanceur OpenRC, avec chargement de la configuration installée et ouverture psycopg au démarrage. Le modèle OpenRC contrôle le statut du service PostgreSQL externe et les permissions du fichier de configuration ; il ne prend pas en charge le cycle de vie PostgreSQL. La validation sur l'hôte réel reste à effectuer.

Le stockage CAS générique des octets d'artefacts n'est pas encore implémenté. Le contrat retenu reste : fichiers binaires immuables adressés par `cas:sha256:<digest>`, transfert incrémental memfd, écriture temporaire puis renommage atomique, et métadonnées/provenance uniquement dans PostgreSQL. Il faut encore créer ce backend et raccorder `context.artifact.put/get` à son écriture/lecture réelle. Les tests de développement restent différés jusqu'à l'achèvement de l'implémentation fonctionnelle complète.


## Contrôle OpenRC PostgreSQL Gentoo — 15 décembre 2026

Le modèle OpenRC Autodoc ordonne son démarrage après le service PostgreSQL
versionné `postgresql-18` sans en prendre le cycle de vie en charge (nom surchargeable via
`AUTODOC_POSTGRESQL_SERVICE`). Le hook de préparation vérifie son statut
réel avec `rc-service ... status`, puis contrôle que le fichier de runtime
PostgreSQL existe, appartient à l'utilisateur applicatif et possède le mode
strict `0600`. Le chemin est configurable par
`AUTODOC_LOVE_INSTALLED_RUNTIME_CONFIG`.

OpenRC reste limité à la disponibilité du service externe et aux permissions
système. La connexion psycopg du composant Python réalise le contrôle
fonctionnel d'accès, d'authentification et de schéma. PostgreSQL conserve son
propre cycle de vie ; le script Autodoc ne le démarre ni ne l'arrête. Le guide
d'installation décrit désormais cette séparation et la préparation du fichier
de configuration protégé.

Le stockage CAS générique des artefacts et son raccordement aux opérations
cellulaires memfd `context.artifact.put/get` restent la prochaine tranche.


## Procédure contrôlée de réinitialisation PostgreSQL — 15 décembre 2026

Le runbook `doc/runbooks/POSTGRESQL_RESET_AND_REINSTALL.md` documente la
remise à zéro de la seule base applicative `autodoc` sur l'hôte Gentoo
inventorié. Il impose une sauvegarde vérifiée avant suppression, conserve le
rôle `autodoc` et les bases système PostgreSQL, recrée la base avec son
propriétaire et sa locale constatés, puis exécute explicitement
`tools/install_postgresql_schema_0287.py`. Cette opération reste manuelle,
hors du cycle OpenRC. La suppression du rôle n'est pas incluse par défaut.

Le runbook est référencé depuis `doc/INSTALLATION.md`. Il ne remplace pas
encore la validation fonctionnelle sur l'hôte.

**Prochaine tranche technique :** audit détaillé du contrat
`ContextArtifactDescriptor`, des DataHandle et des opérations cellulaires
`context.artifact.put/get`, puis implémentation du backend CAS streaming.
Le backend doit écrire les octets avant le pointeur SQL, vérifier digest et
taille, relire vers un bloc memfd, et traiter les blobs orphelins sans
supprimer un contenu encore référencé. Les tests restent différés jusqu'à
l'achèvement de l'implémentation fonctionnelle.


## Stockage CAS réel des artefacts et restitution memfd — 15 décembre 2026

Le composant PostgreSQL possède maintenant un adaptateur CAS local, créé avec
son binding et fermé avec le cycle de vie de ce composant. Les octets sont
adressés par `cas:sha256:<digest>`, écrits en flux dans un fichier temporaire
privé, vérifiés (taille et SHA-256), synchronisés puis publiés par renommage
atomique. Le contenu reste opaque : aucun Base64, JSON, BYTEA ou pickle n'est
utilisé pour le blob. PostgreSQL conserve uniquement le descripteur et sa
provenance.

`context.artifact.put` persiste désormais le contenu CAS avant d'insérer le
descripteur SQL. Si l'écriture SQL échoue, un blob orphelin peut subsister,
mais aucun descripteur durable ne pointe vers un contenu absent.
`context.artifact.get` relit et vérifie le blob en flux, puis crée un bloc
memfd brut. La réponse cellulaire transporte le résultat JSON et le bloc
d'artefact comme deux DataHandle distincts. Le client PostgreSQL valide leur
correspondance ; il conserve le bloc brut jusqu'à ce que l'appelant ait fini
de le consommer et appelle explicitement sa libération.

Le répertoire par défaut est `.var/state/artifacts`, voisin de la
configuration installée sous `.var/config`, avec des permissions privées.
Cette première tranche ne supprime pas automatiquement les blobs orphelins :
un nettoyage sûr devra d'abord comparer le CAS aux références SQL et ne jamais
supprimer un contenu encore référencé. Les tests intégrés et la validation sur
l'installation Gentoo restent à effectuer.


## Validation réelle du service PostgreSQL et du CAS — 15 décembre 2026

Le test `tests/context/test_love_postgresql_live_cell_integration_0287.py` a été exécuté avec `AUTODOC_RUN_POSTGRESQL_INTEGRATION=1` contre PostgreSQL 18.6 installé sur l'hôte. Ruff passe et le test réussit (`1 passed`). Le parcours réel par proxies cellulaires vérifie `context.revision.get`, `context.revision.bundle.read`, puis un aller-retour CAS `context.artifact.put/get`. Les octets sont transportés par memfd et ne sont pas stockés dans PostgreSQL.

La requête SQL indépendante confirme `artifact:postgresql-live-cas-integration-v1`, `byte_count=103`, le digest `sha256:b072d045c49669bcf142bf9d161ad44630f874ba3c9e87c050c9a6736b9f3896` et la référence CAS correspondante. Le fichier `.var/state/artifacts/b0/72d045c49669bcf142bf9d161ad44630f874ba3c9e87c050c9a6736b9f3896` existe en mode `0600` ; son SHA-256 calculé directement sur disque correspond au descripteur SQL.

L'audit initial des consommateurs est consigné ci-dessous. La migration commencera par le contrat `ImportedActionsRuntimePorts` et le flux de persistance des analyses ; l'outbox durable, la reprise des projections Qdrant et le rafraîchissement des contextes restent des chantiers distincts.


## Audit des consommateurs PostgreSQL — 15 décembre 2026

Le lanceur `tools/run_autonomous_scheduler_openrc_0289.py` charge la configuration installée, construit `LovePostgreSqlAuthorityComponent` et le transmet à `build_autonomous_scheduler()`. Le Scheduler B canonique l'enregistre via `ComponentProxy` ; le composant possède le binding, la connexion et les stores. Le test d'intégration live exerce ce composant par `PostgreSqlCellClient`.

L'audit des consommateurs révèle toutefois une frontière encore non migrée : `ImportedActionsRuntimePorts` exige actuellement `authority_store` et valide directement ses méthodes SQL. Les modules `github_research_love_sql_persistence_0287.py`, `github_research_love_final_deliverable_sql_0287.py` et `github_research_love_publication_evidence_sql_0287.py` consomment ce store directement pour lire/écrire objets, artefacts et révisions. Le composeur `love_tool_bounded_installed_runtime_composer_0287.py` transmet lui aussi `postgres_binding.authority_store` dans ces ports. Ce chemin ne doit pas être confondu avec le composant autonome du Scheduler B ; il conserve une dépendance directe à supprimer progressivement.

**Étape préparatoire livrée :** le composant PostgreSQL expose maintenant les opérations cellulaires typées
`context.artifact.descriptor.put/get`. Elles enregistrent et relisent un descripteur SQL
sans exiger de bloc CAS : ce chemin est nécessaire aux artefacts d'analyse dont le
contenu canonique est déjà porté par un objet SQL (`storage_ref=sql:...`). Il reste
distinct de `context.artifact.put/get`, qui transfère les octets bruts via memfd et
le stockage CAS. Les deux opérations refusent tout bloc d'entrée et n'acceptent
aucune instruction SQL fournie par l'appelant.

**Première tranche d'exécution cellulaire livrée :** le module de persistance expose maintenant les fonctions asynchrones `inspect_github_research_love_sql_persistence_cellular` et `execute_github_research_love_sql_persistence_cellular`. Elles utilisent exclusivement `PostgreSqlCellClient.execute()` pour lire la révision parente, inspecter les cinq entités immuables, écrire les deux objets puis les deux descripteurs, écrire la révision enfant en dernier et relire chaque entité. Les collisions bloquent les écritures ; le reçu conserve l'idempotence et n'est produit qu'après relecture exacte. Les anciennes fonctions synchrones restent présentes pendant la migration et ne sont pas déclarées retirées. Cette tranche ne prouve pas encore le raccordement du planificateur d'analyses au runtime B.

**Prochaine unité de migration :** faire évoluer le contrat des consommateurs
d'analyses pour recevoir le client cellulaire PostgreSQL adossé au Scheduler B
déjà en service, puis rendre le flux de persistance des analyses asynchrone :
lecture de la révision parente, inspection des collisions, écritures des objets
et des descripteurs, écriture de la révision enfant en dernier et relecture
intégrale. Le composeur tool-bounded reste une source historique pour comprendre
les anciens ports ; il ne doit pas être réutilisé ni développer un Scheduler
parallèle. Ne pas supprimer les autres consommateurs directs avant d'avoir
migré et validé ce premier flux.



## Séparation du plan de persistance et de l'autorité SQL — 15 décembre 2026

Le constructeur `build_github_research_love_sql_persistence_plan_pure()`
produit maintenant le plan immuable à partir des deux résultats de visite,
d'une représentation validée de la révision parente et d'un horodatage UTC.
Il ne reçoit ni `ImportedActionsRuntimePorts`, ni store, ni client SQL, et
n'effectue aucune lecture ou écriture. Les identifiants, corps canoniques,
digests, descripteurs et memberships restent déterministes.

L'ancien constructeur conserve temporairement sa signature comme adaptateur
de compatibilité : il lit la révision parente et les horodatages déjà persistés,
puis délègue au constructeur pur. Il préserve ainsi l'horodatage initial lors
d'une reprise idempotente, sans imposer cette dépendance SQL au calcul du plan.
Un test vérifie la reproductibilité du plan à entrées identiques.

**Suite immédiate :** préparer ce même plan depuis le client cellulaire
PostgreSQL du Scheduler B : lire la révision parente et les horodatages
immuables existants par opérations typées, puis appeler le constructeur pur.
Ensuite, remplacer progressivement les ports directs du flux d'analyses par
ce client cellulaire, sans réutiliser le composeur tool-bounded ni créer un
Scheduler parallèle.

La projection sémantique reste une étape distincte : après persistance SQL,
les contenus textuels sélectionnés devront alimenter une projection
asynchrone, idempotente et versionnée OpenVINO/E5 vers Qdrant. La présence
vectorielle ne validera jamais une connaissance ; la relecture SQL restera
l'autorité. Cette tranche de planification pure ne réalise encore aucune
inférence OpenVINO ni écriture Qdrant.


## Préparation du plan par le service PostgreSQL cellulaire — 15 décembre 2026

La fonction asynchrone
`prepare_github_research_love_sql_persistence_plan_cellular()` prépare
désormais les entrées du constructeur pur exclusivement via
`PostgreSqlCellClient.execute()` :

- lecture de la révision parente et validation de son statut par le
  constructeur pur ;
- calcul des références immuables à partir des deux résultats spécialistes ;
- lecture des deux descripteurs d'artefact et de la révision enfant éventuelle ;
- conservation de l'horodatage UTC déjà enregistré lors d'une reprise ;
- refus explicite si les entités existantes ne partagent pas le même
  `created_at` ou si une réponse SQL est mal formée.

Aucun store SQL, pilote, connexion ou SQL arbitraire n'est exposé à cette
fonction. Le client cellulaire peut être adossé au chemin
`Scheduler.request_cell()` existant du Scheduler B ou au proxy composant,
selon le contexte d'exécution. La fonction de préparation ne crée aucun
Scheduler et ne modifie aucune donnée SQL.

Les tests couvrent la préservation de l'horodatage, le conflit d'horodatages
et le refus d'une révision parente non acceptée. La prochaine migration devra
raccorder ce client au runtime réel des handlers d'analyses B, puis exécuter
inspection, écritures ordonnées et relecture via le même service cellulaire.
Les ports directs `authority_store` restent transitoires jusqu'à validation
du parcours complet.

La projection OpenVINO/E5 vers Qdrant reste une étape séparée après validation
du stockage SQL ; cette fonction n'effectue ni embedding ni écriture vectorielle.


## Use-case SQL cellulaire complet — 15 décembre 2026

`persist_github_research_love_analyses_cellular()` assemble désormais le
parcours complet sans `ImportedActionsRuntimePorts.authority_store` :
préparation via le client cellulaire, inspection des collisions, écritures
typées dans l'ordre (objets, descripteurs, révision enfant en dernier), puis
relecture et vérification exacte. Le résultat conserve les états
`persisted`, `not-ready` et `failed` du contrat de persistance existant.
La projection Qdrant n'est pas déclenchée par cette fonction.

Cette étape rend le cas d'usage SQL complet appelable par un handler, mais ne
prétend pas que le handler historique l'utilise déjà. L'audit du raccordement
a confirmé que le handler `GitHubResearchLovePersistProjectPairHandler`
appelle encore le chemin synchrone fondé sur `runtime_ports.authority_store`.
Le contrat `ImportedActionsRuntimePorts` exige toujours ce store. Par ailleurs,
le Scheduler B expose réellement `request_cell()`, mais cette méthode n'est
pas encore déclarée dans `SchedulerContract`; la composition OpenRC canonique
enregistre le composant PostgreSQL sans encore enregistrer le graphe de
recherche Love.

Prochaine intégration : faire évoluer le contrat de runtime et le fournisseur
d'entrées du handler pour injecter le `PostgreSqlCellClient` construit autour
de l'instance Scheduler B déjà existante, puis remplacer le chemin synchrone
du handler par ce use-case asynchrone. Conserver les ports Qdrant/OpenVINO
existants pour la projection après validation SQL. Ne créer ni Scheduler,
ni Dispatcher, ni EventBus parallèle.


## Handler de persistance raccordé au Scheduler cellulaire — 15 décembre 2026

Le handler `GitHubResearchLovePersistProjectPairHandler` utilise désormais
`PostgreSqlCellClient(inputs.runtime_ports.scheduler)` et appelle le use-case
asynchrone `persist_github_research_love_analyses_cellular()`. Il ne passe plus
par `ImportedActionsRuntimePorts.authority_store` pour écrire les deux analyses.
La révision parente, les collisions, les écritures typées ordonnées et les
readbacks sont traités par le composant PostgreSQL au travers de la requête
cellulaire imbriquée du Scheduler.

Le contrat canonique `SchedulerContract` déclare maintenant
`request_cell()` comme méthode obligatoire ; le runtime importé vérifie cette
capacité. L'implémentation concrète reste celle de `Scheduler` :
EventBus + CELL_MESSAGE + enveloppe memfd, avec décision de politique et
corrélation de réponse. Aucun Scheduler, EventBus ou transport parallèle n'est
créé par le handler.

Les ports `runtime_ports` sont conservés pour la projection existante
OpenVINO/E5 vers Qdrant et les références de recherche. Cette projection ne
démarre qu'après confirmation de la persistance SQL. L'ancien
`authority_store` reste présent dans le contrat historique et dans les autres
consommateurs non encore migrés ; sa suppression globale n'est pas déclarée
terminée. Le raccordement du graphe complet de recherche dans le processus
OpenRC Scheduler B reste à vérifier séparément : cette migration prouve le
chemin du handler lorsqu'il est exécuté avec le Scheduler B et son composant
PostgreSQL enregistrés, pas encore l'activation du graphe dans le launcher.


## Point d'étape — handler SQL cellulaire et projection sémantique — 15 décembre 2026

L'audit du code à la tête de branche `9eca7da0` confirme les frontières
suivantes.

**Réalisé dans le code :**
- `SchedulerContract` expose maintenant `request_cell()`, implémenté par le
  Scheduler canonique B. Le client `PostgreSqlCellClient` sait utiliser cette
  frontière imbriquée et valide les enveloppes/résultats du service.
- Le composant PostgreSQL est construit par le lanceur OpenRC et enregistré
  dans le Registry du Scheduler B. Le test d'intégration PostgreSQL réel a
  précédemment validé le transport cellulaire et l'aller-retour CAS/memfd.
- `GitHubResearchLovePersistProjectPairHandler` appelle désormais le
  use-case asynchrone `persist_github_research_love_analyses_cellular()`
  avec `PostgreSqlCellClient(inputs.runtime_ports.scheduler)`. La préparation
  du plan, l'inspection des collisions, les écritures ordonnées et les
  readbacks passent par les opérations typées du composant PostgreSQL.
- Après le reçu SQL vérifié, le handler appelle la projection des deux
  analyses. Le code de projection utilise le chemin OpenVINO/E5
  `multilingual-e5-small` en 384 dimensions et Qdrant, avec deux points
  distincts, lecture de contrôle et reçu sans vecteurs ni corps autoritatifs.
- La validation locale rapportée sur cette tranche est Ruff vert et
  **18 tests passés** sur les contrats runtime, le graphe groupé et la
  persistance cellulaire.

**Mise à jour de l'audit après lecture du bootstrap complet :** le catalogue complet expose maintenant dix handlers, et non quatre. Ce sont dix étapes métier du pipeline Love, pas dix composants. Leurs références exactes sont : `prepare-first-visit`, `execute-first-specialist`, `execute-second-specialist`, `persist-project-two-analyses`, `recall-two-analyses`, `synthesize-liaison`, `build-final-deliverable`, `prepare-publication`, `publish-remote` et `close-cycle`. Ils sont assemblés dans `build_github_research_love_full_grouped_scheduler_bootstrap()` via un `SchedulerHandlerCatalog` et une `ExplicitSchedulerHandlerFactory`. Ils ne sont pas enregistrés dans le Dispatcher de Scheduler B par ce bootstrap. Le `step_runner_builder` externe est chargé de les exécuter ; son raccordement au cycle canonique B n'est pas démontré.

Les quatre providers restent de simples ports de chargement des entrées métier :
- `first_visit_input_provider` : surface de première visite, work package et données d'intake/dispatch ;
- `grouped_input_provider` : commandes des deux visites et entrées de persistance/projection ;
- `downstream_input_provider` : commandes de rappel, synthèse et livrable ;
- `publication_input_provider` : plan, autorisation et preuve de clôture.

**Frontières directes constatées dans les dix handlers :**
- préparation de la première visite et synthèse de liaison : calculs locaux, à conserver comme tels ;
- exécution des deux spécialistes : les fonctions de dispatch enregistrent/réutilisent directement un handler dans le Dispatcher porté par les runtime ports, construisent un résolveur étude/tâche en mémoire et soumettent les visites au Scheduler de ces ports. Ce n'est pas encore le dispatch CELL_MESSAGE vers les composants spécialistes autonomes ; l'intake durable n'est pas encore le chemin source de ces résolveurs ;
- persistance des deux analyses : le write/readback SQL utilise déjà `PostgreSqlCellClient` et les opérations cellulaires. La projection qui suit appelle encore directement les ports d'autorité/projection historiques, avec E5 et Qdrant en ligne ;
- rappel des deux analyses : appelle directement les ports historiques embedder, executor Qdrant et authority_store ;
- livrable final et preuve de clôture : utilisent encore directement les méthodes de l'authority_store historique ;
- publication distante : le handler appelle les ports Issue et ProjectV2 fournis par son provider. La fabrique concrète doit encore être vérifiée pour déterminer si ces ports délèguent aux opérations LocalProcess cellulaires ou exécutent les appels directement.

Le détail des dix classes, des quatre providers et de leurs appels est consigné dans `doc/architecture/COMPONENT_MODEL_FACTORIZATION.md`.

**Code Rules réconciliées pour le noyau :** r16-r57/r16-r58 imposaient l'injection de B tandis que r16-r59 décrivait la construction locale. La règle r16-r59 a été corrigée avec le runtime : le lanceur appelle `build_autonomous_scheduler()`, puis injecte cette instance dans la fondation et la composition Love. Le constructeur parallèle a été supprimé. Les autres règles r16-r63 à r16-r65, relatives aux providers, transactions et continuation, restent à valider séparément.

**Suite ordonnée, sans empilement de couches :**
1. tester la composition injectée : identité Scheduler/Dispatcher/EventBus/Registry, composant PostgreSQL enregistré une seule fois, refus si Scheduler déjà lancé ou autorité déjà inscrite ;
2. intégrer le cycle borné existant au cycle d'événements B, sans boucle périodique applicative, seconde queue ou routeur ;
3. rendre claim, continuation, lancement et clôture accessibles par le composant PostgreSQL existant, en réutilisant son binding, son worker et PostgreSqlCellClient ;
4. fournir la fabrique r16-r63 des quatre providers et du fournisseur READY, puis migrer les deux dispatchs spécialistes vers les composants cellulaires existants ;
5. migrer uniquement les appels directs E5/Qdrant et vérifier les ports de publication Issue/ProjectV2 ; garder les calculs purs dans les handlers et ne pas créer un handler-composant par étape.

Les dix handlers métier et leurs providers sont conservés. Les tests de bootstrap ou de handlers isolés ne prouvent pas leur exécution dans Scheduler B ; la validation doit porter sur le vrai cycle canonique et ses composants enregistrés.


### Précision d'architecture — projection sémantique dans le réseau cellulaire

La projection sémantique ne constitue pas un second chemin de communication et
ne doit pas être conçue comme un appel direct handler → OpenVINO → Qdrant.
PostgreSQL, OpenVINO/E5, Qdrant, les handlers et les laboratoires sont des
composants du même réseau cellulaire : leurs échanges passent par l'EventBus.
Les enveloppes `CELL_MESSAGE` sont transportées par memfd ; les données
volumineuses sont référencées par `DataHandle` et transférées dans des blocs
memfd bruts. Il n'existe pas de canal applicatif parallèle réservé à la
projection sémantique.

Le Scheduler B reste l'autorité d'orchestration et d'admission des tâches.
Il n'est toutefois pas un proxy obligatoire pour chaque échange entre deux
composants : ceux-ci utilisent les mécanismes de publication/réception de
l'EventBus et les contrats cellulaires existants. Le client PostgreSQL utilise
la frontière `request_cell()` déjà exposée par le Scheduler pour ses
opérations SQL typées ; cela ne définit pas un modèle de communication
différent pour OpenVINO ou Qdrant.

Le handler Love actuel persiste les analyses par le client SQL cellulaire,
puis appelle encore la projection avec les ports runtime historiques. Ce
dernier appel est une étape transitoire, pas l'architecture cible. Il reste à
extraire/raccorder les opérations de projection dans les composants cellulaires
OpenVINO/E5 et Qdrant, à transmettre les contenus ou embeddings par
DataHandle/memfd lorsque leur taille le justifie, et à faire transiter les
résultats/reçus par EventBus. Les métadonnées et états durables de projection
restent sous autorité PostgreSQL, via son composant cellulaire.

La reprise durable de la projection devra être déclenchée par un état/outbox
SQL versionné et idempotent, puis exécutée par le Scheduler B selon ses
politiques. L'outbox ne devient pas un nouveau bus : elle conserve le travail
à reprendre après panne ; EventBus transporte les messages d'exécution.


## Modèle scientifique — tranche 1A : identités et filiation

Les contrats purs `ResearchCampaign`, `ResearchExperiment` et
`ResearchHierarchyRelation` sont ajoutés dans
`src/contracts/research_hierarchy.py`. Ils ferment la première partie de la
hiérarchie Projet → Campagne → Expérience : références parentes typées,
protocoles, budget référencé, état scientifique, digest de contexte,
hypothèses et preuves. Les deux seules relations hiérarchiques admises sont
Projet→Campagne et Campagne→Expérience.

La persistance cible réutilise `ContextAuthorityObject`,
`ContextRelation` et `ContextRevision` de l'autorité SQL existante. Aucun
schéma de table, gestionnaire ou Scheduler parallèle n'est ajouté. Le
`cycle_ref` GitHub/Copilot demeure un cycle d'échange et ne constitue jamais
une campagne scientifique. Les contrats ne sont pas encore persistés et ne
prouvent pas un parcours opérationnel.

Code Rules : revue effectuée (`code_rule_review: done`) ;
aucune mise à jour requise (`code_rule_update_required: false`) car le lot
respecte les conventions immuables, typées, stdlib-only et sans effets de bord.
La règle de séparation contrat/runtime est couverte par
`tests/rules/test_research_hierarchy_contract_rule.py`.

Suite : lot 1B, migration de la lecture/écriture des snapshots projet vers
`PostgreSqlCellClient`, création idempotente des objets/relations/révisions
via le composant PostgreSQL du Scheduler B, et test du câblage OpenRC.


### Lacune à combler — objet durable ResearchProject

L'identité du projet existe déjà : elle est calculée depuis le dépôt et
l'Issue racine vérifiée, sous la référence `research-project:<digest>`.
ProjectV2 reste une association facultative de pilotage ; le board n'est pas
l'identité du projet. Une Issue racine utilisée comme entrée de recherche
représente un projet. Les Issues enfants restent rattachées à ce projet et
portent les échanges, travaux ou résultats détaillés.

Il manque toutefois l'objet métier durable `ResearchProject` lui-même. Le
code persiste actuellement des objets `research_project_snapshot` par cycle
et place leur `project_ref` dans les métadonnées et dans
`ContextRevision.context_ref`. Cela établit l'identité et l'historique des
snapshots, mais ne crée pas l'objet racine `research_project`. Les campagnes
et expériences possèdent déjà leurs contrats et leurs écritures ; elles
référencent donc une identité de projet qui n'a pas encore son objet durable
de base.

La tranche à réaliser doit ajouter le contrat `ResearchProject` et son objet
SQL immuable de référence, créé idempotemment lors de l'intake de l'Issue
racine. Les snapshots de projet/cycle, les triggers ProjectV2, les campagnes,
les expériences et les tâches doivent ensuite référencer cet objet. La
persistance doit réutiliser l'autorité SQL de contexte existante
(`ContextAuthorityObject`, `ContextRelation`, `ContextRevision`) et ses
tables génériques ; aucune table dédiée ne sera ajoutée sans besoin démontré.
Le ProjectV2 ID, l'item et le champ Status restent des métadonnées de contrôle
facultatives, distinctes de l'identité métier.

## Tranche 1B — persistance cellulaire du snapshot projet

Premier lot livré sur `docs/unification-027x` : ajout des fonctions
asynchrones `persist_research_project_snapshot_cellular()` et
`load_research_project_snapshot_cellular()`. Elles passent par
`PostgreSqlCellClient` et les opérations allowlistées
`context.object.get/put` et `context.revision.get/put` du composant
PostgreSQL déjà enregistré dans Scheduler B.

La persistance préinspecte les collisions, écrit l'objet avant sa révision,
puis vérifie les deux relectures exactes. Le replay identique est idempotent.
Le chargement réutilise la validation et la réhydratation du snapshot existant.
Les API synchrones historiques restent présentes pour compatibilité.

Tests ajoutés : replay, ordre d'écriture, chargement cellulaire, collision
immuable et règles de frontière runtime/store. Aucune exécution locale de ces
nouveaux tests n'est revendiquée avant validation du mainteneur.

Code Rules : revue effectuée ; aucune mise à jour normative requise, car le lot
réutilise les frontières cellulaires existantes sans nouvelle technique,
dépendance ou exception.

État : snapshot projet cellulaire livré, validation locale en attente.
Suite après validation : persistance/relecture des objets Campaign et
Experiment, relations hiérarchiques et révisions parentes via les mêmes
opérations PostgreSQL cellulaires. Le raccordement OpenRC end-to-end restera
un contrôle distinct ; aucun second Scheduler n'est créé.


### Tranche 1B — deuxième lot : campagnes, expériences et relations

Ajout du module `research_hierarchy_durable_0287.py` pour persister et relire
les campagnes et expériences par le client PostgreSQL cellulaire. Chaque
écriture produit un objet immuable, une révision enfant liée à sa révision
parente et une relation hiérarchique attachée à la révision créée. Les
collisions, replays et readbacks sont contrôlés ; la relecture valide les
digests, les contrats, les relations et la filiation.

Code Rules relues : `code_rule_review: done`,
`code_rule_update_required: false`. Tests ajoutés pour le replay, la chaîne
Projet → Campagne → Expérience, les parents incorrects et les frontières
cellulaires. Validation locale confirmée : Ruff et 18 tests ciblés réussis.

Le contrôle d'intégration OpenRC est décrit dans la section suivante. Ne pas
créer de Scheduler ni d'EventBus supplémentaire.



## Tranche 1B — contrôle d'intégration Scheduler B / PostgreSQL

L'audit du câblage confirme que `tools/run_autonomous_scheduler_openrc_0289.py`
construit le Scheduler canonique avec `LovePostgreSqlAuthorityComponent`.
`build_autonomous_scheduler()` enregistre ce composant sous
`component:love-postgresql-authority` à travers un `ComponentProxy` rattaché
au même Scheduler et au même EventBus. Le service OpenRC pilote le cycle de vie
de ce Scheduler ; il ne crée ni bus ni Scheduler secondaire.

Le test de composant vérifie déjà l'enregistrement dans le builder. Le test
d'intégration live existant couvre les opérations PostgreSQL et le transport
CAS/memfd, mais utilisait un Scheduler assemblé séparément et ne parcourait pas
la hiérarchie scientifique.

Un second parcours live opt-in a donc été ajouté dans
`tests/context/test_love_postgresql_live_cell_integration_0287.py`. Il passe
par le builder et le service OpenRC canoniques, construit
`PostgreSqlCellClient(scheduler)`, puis persiste et relit le snapshot projet,
la campagne, l'expérience, leurs relations et leurs révisions parentes dans
PostgreSQL réel. Les identifiants sont déterministes afin que les replays
successifs restent idempotents. Le test n'est exécuté que lorsque
`AUTODOC_RUN_POSTGRESQL_INTEGRATION=1` est défini.

Le test de règle associé interdit la création d'un EventBus, Dispatcher,
Registry, Scheduler ou ComponentProxy supplémentaire dans ce parcours.
Le scénario attend explicitement l'état démarré du proxy PostgreSQL avant
le premier RPC : `Scheduler.running` seul ne garantit pas que les abonnements
cellulaires des composants sont déjà établis.
Revue Code Rules : `code_rule_review: done` ;
`code_rule_update_required: false`. Les frontières existantes sont réutilisées,
sans nouvelle infrastructure ni exception normative.

État : tranche 1B validée localement. Ruff et les tests ciblés passent ; le
parcours PostgreSQL live via Scheduler B/OpenRC a réussi (2 tests).


## Tranche 2 — lot 2A : contrats du scientifique portable

Le contrat pur `ResearchScientist` établit une identité durable
`research-scientist:` qui n'appartient à aucun laboratoire. Les contrats
complémentaires `ResearchScientistCapability`,
`ResearchScientistExperience` et `ResearchScientistKnowledge` séparent les
capacités et méthodes, l'expérience issue des travaux et les affirmations de
connaissance assorties de leur statut épistémique.

Une expérience peut conserver le laboratoire d'origine, le projet,
l'expérience scientifique, la tâche Scheduler, les méthodes et les preuves.
Cette provenance ne crée aucun lien de propriété : le même scientifique peut
contribuer dans plusieurs laboratoires et réutiliser son expérience dans un
autre contexte. Les échecs, résultats partiels et contradictions sont
conservés comme expériences, sans être transformés en connaissances validées.

Une capacité personnelle ou une évaluation de compétence ne vaut pas
qualification dans un laboratoire. La qualification à la demande reste le
périmètre du lot 2B/3 : elle devra être évaluée pour un laboratoire, une tâche,
une capacité requise et des preuves précises.

Les connaissances provisoires, validées, réfutées et remplacées sont
distinguées. Une connaissance déclarée validée exige une référence de
validation explicite ; ni l'expérience ni la présence dans une projection
vectorielle ne suffisent à la promouvoir.

Code Rules : revue effectuée (`code_rule_review: done`) ;
`code_rule_update_required: false`. Le lot reste stdlib-only, immuable,
typé et sans IO. Il n'ajoute ni store, ni table, ni Scheduler, ni EventBus,
ni dépendance externe. Les tests de contrat et de règle interdisent notamment
la propriété d'un scientifique par un laboratoire et la confusion entre
compétence portable et qualification locale.

État : contrats purs livrés ; persistance PostgreSQL cellulaire et
reconstruction de l'historique restent à réaliser dans le lot suivant.


### Correction — reçu de replay hiérarchique

Le reçu de persistance des campagnes et expériences ne déclare désormais un
replay idempotent que si l'objet, la révision et la relation ont tous trois
été retrouvés à l'identique. Une reprise qui complète une écriture partielle
reste une réussite, mais n'est pas présentée comme un replay intégral.
Un test couvre explicitement ce cas.


## Tranche 2 — lot 2B : persistance cellulaire de l'historique portable

Le module `src/context/research_scientist_durable_0287.py` persiste et relit
les cinq contrats du scientifique : identité, capacités, aptitudes techniques,
expériences et connaissances. Il réutilise exclusivement les opérations
PostgreSQL cellulaires existantes pour les objets, révisions et relations.

L'identité du scientifique forme la racine durable. Chaque capacité, aptitude,
expérience ou connaissance est un enregistrement immuable distinct, relié à
cette identité par une relation et une révision enfant. Les références de
laboratoire, projet, expérience, tâche, méthodes, preuves et validations sont
conservées comme provenance. Un laboratoire n'est jamais propriétaire du
scientifique. Les connaissances provisoires, validées, réfutées et remplacées
restent distinctes ; le statut de révision SQL reflète explicitement le statut
épistémique sans le déduire d'une expérience.

Les écritures sont préinspectées, protégées contre les collisions, ordonnées
objet → révision → relation, puis relues exactement. Les replays complets sont
idempotents ; une reprise partielle n'est pas déclarée comme un replay complet.
Les chargements vérifient digest, schéma, contrat, relation, preuves et filiation
jusqu'à la révision racine du scientifique. Les révisions enfants restent dans
le contexte du scientifique : `context.revision.list` et les bundles permettent
de reconstruire l'historique complet à partir de sa seule identité.

Le parcours d'intégration live étend le scénario du Scheduler B/OpenRC déjà
utilisé pour la hiérarchie projet-campagne-expérience. Il vérifie également
l'identité portable et une expérience issue d'un autre laboratoire via le
même `PostgreSqlCellClient(scheduler)`.

Code Rules : `code_rule_review: done` ;
`code_rule_update_required: false`. La tranche réutilise les dataclasses
immutables, les mappings explicites et la frontière asynchrone du client
cellulaire existant. Aucun pilote, paquet externe, store, table, EventBus ou
Scheduler supplémentaire n'est ajouté. Les tests de règles interdisent les
accès directs au store et toute infrastructure parallèle.

État : code et tests livrés ; validation locale Ruff, tests unitaires et test
PostgreSQL live en attente.

## Tranche 3 — lot 3A : contrats de qualification à la demande

Les contrats purs `ResearchScientistQualificationRequest` et
`ResearchScientistQualificationAssessment` définissent une évaluation
contextualisée par scientifique, laboratoire, tâche Scheduler, capacité
fonctionnelle, opérations requises, preuves, politique et révision/digests de
contexte. Le résultat conserve une décision explicite, l'évaluateur, les
preuves évaluées, la justification, l'horodatage, une éventuelle échéance et
le lien de supersession d'une évaluation antérieure.

Une qualification ne devient pas un attribut permanent du scientifique et
ne se transfère pas implicitement entre laboratoires, tâches ou révisions de
contexte. Elle ne constitue pas une autorisation d'exécution ; disponibilité,
droits, ressources et admission restent distincts.

Code Rules : `code_rule_review: done`,
`code_rule_update_required: false`. Aucun changement normatif, dépendance
externe, IO, store, EventBus ou Scheduler supplémentaire n'est introduit.

État : contrats purs livrés et validés (Ruff et 5 tests ciblés).
Suite : lot 3B, persistance/relecture cellulaire des demandes et évaluations
append-only via les objets, révisions et relations PostgreSQL existants, puis
contrôle d'intégration Scheduler B/OpenRC.


## Tranche 3 — lot 3B : persistance cellulaire des qualifications

Le module `research_scientist_qualification_durable_0287.py` persiste la demande comme racine immuable et chaque évaluation comme objet enfant. Les révisions d'évaluation ont pour parent la révision de la demande et partagent son `context_ref` ; la relation `qualification_has_assessment` relie explicitement chaque décision à sa demande. L'historique est reconstruit par `context.revision.list` et les bundles existants.

Les écritures vérifient les collisions, ordonnent objet → révision → relation, effectuent un readback exact et distinguent replay complet et réparation partielle. La relecture vérifie le digest, le mapping métier, les révisions, la relation et la filiation. Une référence de supersession doit désigner une évaluation existante de la même demande. Les évaluations précédentes ne sont jamais réécrites.

Le parcours d'intégration opt-in passe par le Scheduler B, le service OpenRC et le composant PostgreSQL déjà enregistrés. Aucun schéma de table, store, gestionnaire, EventBus ou Scheduler parallèle n'est ajouté.

Code Rules : revue effectuée (`code_rule_review: done`) ; `code_rule_update_required: false`. Aucun changement normatif n'est requis : la tranche réutilise les contrats immuables et la frontière PostgreSQL cellulaire existante.

État : code et tests livrés ; validation locale Ruff, tests unitaires et test PostgreSQL live en attente.

## Tranche 4A — manifeste du contexte de tâche scientifique

Le contrat pur `ResearchTaskContextManifest` et la fonction
`assemble_research_task_context()` définissent la sélection reproductible
des sources d'une tâche, sans copier leurs contenus ni persister un snapshot
runtime. Le manifeste référence les révisions et digests du scientifique
(portable, y compris capacités, aptitudes, expériences et connaissances),
du laboratoire (digest, date d'observation et disponibilité explicite), du projet,
de la campagne et de l'expérience, ainsi que la tâche/tentative, la capacité
fonctionnelle, les opérations et les preuves.

La qualification est facultative pour les contextes de préparation. Si une
demande et une évaluation sont fournies, leur correspondance avec le
scientifique, le laboratoire, la tâche, la capacité et les digests/révisions
est contrôlée ; une évaluation approuvée expirée est refusée. Les décisions
non approuvées restent représentées comme telles. Ni le manifeste ni une
qualification approuvée ne confèrent d'autorisation d'exécution. Une
disponibilité `unknown` ou `declared` n'est jamais promue en `ready`.

Le digest est canonique, indépendant de l'heure de construction et de
l'ordre des références. Il porte sur les références/digests sélectionnés,
pas sur une copie du contexte métier. Aucun nouveau store, table,
gestionnaire, EventBus ou Scheduler n'est introduit.

Code Rules : revue effectuée ; `code_rule_update_required: false`.
Le lot reste stdlib-only, immuable, sans IO ni orchestration.
La validation locale Ruff et pytest est à effectuer après récupération.

État : contrat et tests de frontière livrés et validés (Ruff et 10 tests).
La suite est l'adaptateur de résolution/validation des sources durables, puis
le raccordement au runtime Scheduler/handler existant. Ce lot ne revendique
pas encore le rafraîchissement effectif d'un contexte pendant un calcul.

## Tranche 4B — résolution cellulaire des sources durables

Le module `research_task_context_resolver_0287.py` assemble le manifeste 4A
à partir des chargeurs cellulaires existants : historique portable du
scientifique, snapshot projet, campagne, expérience et, si demandé, demande
et évaluation de qualification. Il vérifie la révision durable du snapshot
projet, la filiation projet → campagne → expérience, puis délègue les
contrôles croisés de tâche, laboratoire, capacité, contexte, opérations,
preuves et validité de qualification au contrat 4A.

Le digest du scientifique est calculé canoniquement à partir de son identité,
de ses enregistrements portables et de leurs révisions. Les preuves attachées
aux capacités, aptitudes, expériences, connaissances, campagne, expérience
scientifique et qualification sont réunies sans copier leurs contenus dans
le manifeste. Les références restent triées et le manifeste demeure
éphémère/reproductible.

Limite explicitement conservée : aucun contrat/chargeur durable de contexte
laboratoire ni chargeur de tâche Scheduler n'existe dans les sources
actuellement disponibles. Le resolver reçoit donc une observation laboratoire
explicite (référence, digest, date et disponibilité) et la référence de tâche
du contexte appelant ; il ne prétend ni les reconstituer ni les persister.
La révision et le digest de contexte de recherche sont ceux de l'expérience
chargée, et non une nouvelle autorité implicite.

Aucun store, table, gestionnaire, EventBus, Scheduler ou tâche asynchrone
parallèle n'est ajouté. Les lectures SQL passent par le client PostgreSQL
cellulaire et les chargeurs déjà responsables de la validation des sources.

Code Rules :
`code_rule_review: done`
`code_rule_update_required: false`
`code_rule_reason: le resolver réutilise les chargeurs et le client PostgreSQL
cellulaire existants ; aucune nouvelle frontière d'IO ni technique normative
n'est introduite.`

État : code livré et validé localement (Ruff et 15 tests ciblés). Le resolver
est raccordé au binding ready-task du Scheduler B par la tranche 4C.2.b.
Le rafraîchissement d'un contexte pendant un calcul reste une priorité
transversale distincte et n'est pas couvert par cette validation.
`live_path_status: integrated` — le manifeste est résolu avant lancement et
lié à la tentative réelle après commit du lancement.


## Tranche 4C.2.a — intégration du Git Exchange au Scheduler B

Le watcher Git, le processeur du contexte serveur et le récepteur des propositions
Copilot sont désormais composés dans `GitExchangeComponent`, enregistré sous
`component:git-exchange` dans le Scheduler B. Le lanceur OpenRC ne crée plus
de tâche watcher sœur : il configure le composant puis démarre uniquement le
cycle de vie du Scheduler canonique. Le scan Git est une boucle coopérative
du composant et s'arrête avec son proxy.

Le processeur récupère les contextes retournés par le
`ContextRequestHandler` existant ; il ne parcourt plus directement le
Registry ni les proxies. Le Registry reste la responsabilité du noyau, qui
fournit les réponses de contexte des composants propriétaires.

Le flux v2 reste inchangé : Issue résultat et artefact `server_context`
versionné, puis candidat d'orientation Copilot lié au digest. Les noms et
contrats historiques `server-response.json` / `copilot-refined.json`
restent pris en charge pour les cycles legacy ; ils ne sont pas substitués au
flux v2 actif.

Code Rules :
`code_rule_review: done`
`code_rule_update_required: false`
`code_rule_reason: le Git Exchange est intégré au contrat Component/ComponentProxy
existant ; aucune dépendance, frontière de transport ou règle normative nouvelle
n'est introduite.`

État : code livré et validé par l'utilisateur (Ruff et 25 tests ciblés).


## 4C.2.b — contexte scientifique sur le chemin canonique d'exécution

Le binding de tâche ready accepte les références scientifiques explicites
propagées dans `SchedulerTask.context_refs`. Lorsqu'elles sont présentes,
il interroge la cellule du laboratoire par la requête
`laboratory.context.request`, calcule le digest de l'observation complète,
puis appelle `resolve_research_task_context_cellular()` du lot 4B avec le
client PostgreSQL cellulaire existant. Les deux relations hiérarchiques sont
essayées dans les deux ordres ; les lecteurs durables valident leur sens et
leur filiation.

Le manifeste est assemblé avant le lancement, sans tentative anticipée. Après
le commit de lancement SQL, le runner le lie à la véritable
`SchedulerTaskAttempt.attempt_ref` et le transmet au handler dans
`SchedulerHandlerExecutionContext.research_task_context`. Aucun snapshot
runtime n'est persisté. Les tâches dépourvues de références scientifiques
restent compatibles ; une composition qui active
`require_research_context` échoue fermée si les références ou accès cellulaires
manquent.

Le Scheduler conserve seul la sélection, l'admission, les réservations et
l'autorisation d'exécution. La qualification éventuellement jointe au manifeste
reste une évaluation contextualisée, jamais un droit d'exécuter. Le résolveur
ne crée aucun service, store, table, EventBus, Dispatcher ou Scheduler.

Revue Code Rules : `code_rule_review: done` ;
`code_rule_update_required: false`. La règle r16-r67 et ses tests vérifient
la sélection préalable, l'usage des références typées, la collecte cellulaire,
la corrélation tâche/tentative et l'absence d'autorité parallèle.

État : code et documentation livrés et validés par l'utilisateur (Ruff et
34 tests ciblés). Le provider est raccordé au runner transactionnel canonique.
La composition OpenRC du catalogue Love et le pipeline Love complet dans
`build_autonomous_scheduler()` restent distincts de cette tranche.


## Tranche 4C.3 — aller-retour serveur et seconde orientation Copilot

Le workflow d'orientation récupère le commit exact qui a déclenché son
exécution, et non un HEAD mouvant de la branche. Il peut aussi être relancé
explicitement pour un cycle existant à partir des références racine/cycle/source.
Le candidat est immuable : le workflow refuse de remplacer un candidat déjà
publié. Le modèle de chemin est validé sur le SHA de l'événement et le workflow
déployé dans `newicody/projects` est synchronisé avec le template du dépôt.

Le cycle #90 possède une Issue de retour serveur distincte (#95), enfant de
l'Issue racine #90. Le contexte serveur v2 référence explicitement #90 comme
racine/source et #95 comme résultat ; la preuve de filiation et le marqueur de
l'Issue de réponse sont présents. Les corrections de diagnostic des artefacts
Copilot historiques invalides ont été livrées et validées (Ruff et 4 tests).
Les scans observés détectent 28 candidats et en distribuent 20 ; ce compteur
est agrégé et ne prouve pas, à lui seul, que le cycle #90 est celui qui a été
intégré.

Code Rules : revue effectuée ; le contrôle de filiation reste strict et les
messages de rejet exposent maintenant les références utiles sans assouplir le
contrat.

État : validation SQL indépendante effectuée sur le cycle #90. Deux
révisions de snapshot ont été relues dans `autodoc.context_revisions` ; elles
conservent le dépôt et la racine/source #90, l'Issue résultat #95, le cycle 1,
l'état `proposed` et `execution_authorized=false`. Les digests et références
des deux révisions ont été contrôlés. L'Issue de réponse #95 est une enfant
distincte de la racine #90. L'artefact reste consultatif : aucune autorisation
d'exécution n'est déduite de sa réception ou de sa persistance.

## Tranche 4C.4 — observations de statut ProjectV2

Le composant Git Exchange interroge périodiquement le tableau ProjectV2
configuré et son champ `Status`. Les changements sont enregistrés comme
observations SQL append-only, chaînées par révision pour chaque élément et
champ. Un statut inchangé ne crée pas de révision. L'historique est projeté
comme étapes d'activité dans le corps de l'Issue racine ; le tableau reste un
outil de gestion, et son statut enrichit le contexte sans déclencher
l'admission ou l'exécution du Scheduler.

La configuration installée utilise le ProjectV2 `PVT_kwHOA3ouXM4BdJZr` et
le champ `Status` `PVTSSF_lAHOA3ouXM4BdJZrzhXtB6Q`. Le service a été redémarré
avec ces deux valeurs. Aucun webhook entrant, endpoint HTTP ou transition de
statut obligatoire n'est introduit.

Code Rules : l'implémentation réutilise GitExchangeComponent, le client
PostgreSQL cellulaire, le Scheduler et le publisher d'activité existants ;
aucun composant de surveillance ou stockage parallèle n'est ajouté.

État : validation opérationnelle de bout en bout effectuée le
16 décembre 2026. La lecture SQL indépendante confirme 10 observations de
référence, puis 10 observations de transition, chacune conservant
`previous_status`, `current_status`, le ProjectV2, l'élément et le champ
Status. Les transitions comprennent notamment l'Issue de réponse #95
(`Cherche → Prod`), l'Issue #87 (`Cherche → Terminé`) et l'Issue #88
(`Cherche → Dev`). L'Issue racine #90 a été relue sur GitHub : sa projection
d'activité contient les deux transitions concernant #90 et #95 ainsi que
leurs états initiaux. Le test du réconciliateur couvre également le rejeu sans
nouvelle révision ni republication lorsque le statut est inchangé, la création
d'une seule révision lors d'un changement, et l'absence d'autorisation
d'exécution. Le changement de statut ne déclenche ni admission ni exécution
du Scheduler.

## Clôture de la tranche 4

Les lots 4A, 4B, 4C.1, 4C.2.a, 4C.2.b, 4C.3 et 4C.4 sont livrés.
Les preuves indépendantes SQL du cycle #90 et des transitions ProjectV2 sont
acquises ; la projection d'activité sur l'Issue racine a également été relue
sur GitHub. Les tests ciblés couvrent les contrats de persistance append-only,
l'idempotence, la détection des changements et l'absence d'admission ou
d'autorisation d'exécution. La tranche 4 est fonctionnellement close.
Le rafraîchissement du contexte pendant un calcul, les checkpoints/reprises
des solveurs et la composition complète des laboratoires/spécialistes restent
des axes ultérieurs distincts ; ils ne sont ni inclus ni déclarés terminés
dans cette tranche.

## Règle transversale — transport cellulaire des raccords E5/Qdrant

Tout raccord inter-composants, notamment spécialiste → PostgreSQL, spécialiste → profil E5, profil E5 → Qdrant et Qdrant → réhydratation SQL, doit passer par les mécanismes cellulaires existants. EventBus/CELL_MESSAGE porte le contrôle, les références et la corrélation ; memfd/DataHandle porte les corps de données et vecteurs. Les deux sont combinés lorsque nécessaire. Un transfert memfd hors EventBus reste possible uniquement via un canal autorisé et corrélé utilisant le transport de descripteurs existant.

Les appels directs de méthodes ou l'injection d'un exécuteur d'un composant dans un autre ne constituent pas un raccord runtime valide. En particulier, les bindings contrôlés Qdrant 0283 et les cas d'usage 0262/0263 réutilisent actuellement un exécuteur injecté localement : ils ne démontrent pas le chemin cellulaire. La prochaine étape doit auditer et adapter ces frontières au moyen de ComponentCellAccess, ComponentProxyBase et des contrats DataHandle/memfd existants, sans créer de bus, proxy, gestionnaire ou Scheduler supplémentaire.

Le cycle de vie des descripteurs (propriété, duplication, corrélation, ACK, libération, erreur et annulation) fait partie du contrat et des tests. Le Scheduler B reste l'unique autorité d'admission et d'exécution ; il ne remplace jamais le transport de données.

# Plan directeur de clôture du point 5 — intégration runtime complète

Ce plan regroupe tous les travaux restants en **cinq étapes au maximum**. Les sous-travaux et validations restent détaillés à l'intérieur de chaque étape, mais ne constituent pas des étapes supplémentaires. Une étape n'est close qu'après validation de ses critères.

L'objectif est de démontrer un parcours réel : demande GitHub → contexte durable → proposition scientifique → décision Scheduler B → spécialiste/laboratoire → résultats et preuves → mémoire E5/Qdrant → évaluation, actualisation et reprise.

## Cadre d'architecture verrouillé

### Autorité, composants et ressources

- Scheduler B (`build_autonomous_scheduler()` / OpenRC) est l'unique autorité d'admission, de réservation, de lancement, de continuation, d'annulation et de clôture. EventBus appartient au Scheduler ; CELL_MESSAGE est le protocole cellulaire, pas un bus ou un Scheduler parallèle.
- Les composants sont les unités d'identité, de cycle de vie, de placement et de contrôle des ressources. Les cgroups sont attachés aux composants, jamais aux tâches, tentatives, opérations ou PID. Les limites du parent bornent tous ses descendants ; Scheduler calcule les budgets relatifs et les cgroups hiérarchiques appliquent les limites.
- Les processus externes sont possédés par leur composant lanceur, rattachés à son cycle de vie et corrélés à l'opération d'origine. KernelTelemetry observe leur filiation OS. Les sorties stdout/stderr, codes de retour, signaux, états, métriques et résultats sont capturés dans des objets Python typés, bornés et corrélés, même lorsque le processus reste hors périmètre memfd.
- Une relation logique parent/enfant ne prouve pas une isolation OS. Un composant co-localisé dans le processus Python du Scheduler ne bénéficie pas d'un cgroup indépendant pour son propre code ; isoler son exécution Python exige une frontière de processus réelle.
- Les attributs héritables déclarés (projet, laboratoire, corrélation, priorité, politiques) peuvent être partagés sans fusionner identités, états, mesures ou cycles de vie.

### Contrôle cellulaire et données

- EventBus/CELL_MESSAGE transporte commandes, événements, destinataires, références, corrélations, métadonnées de contrôle et ACK. DataHandle/memfd transporte les contenus et blocs de données ; les enveloppes restent légères.
- **PostgreSQL, Qdrant et OpenVINO/E5 doivent être raccordés dans Scheduler B par ce chemin cellulaire** : Scheduler orchestre l'adressage et le cycle de vie, EventBus/CELL_MESSAGE porte contrôle et corrélation, DataHandle/memfd transporte les contenus, artefacts, vecteurs, payloads, entrées et sorties nécessaires. Leur caractère externe (service ou runtime) ne les sort pas de ce raccordement.
- Les autres composants utilisent memfd lorsque le volume, la fréquence, la latence ou la nature des données le justifie. SCM_RIGHTS et le transfert direct de FD sont facultatifs, pas une obligation universelle.
- Réutiliser ComponentCellAccess, ComponentProxyBase, ComponentDataBlockAccess, CellMessageMemfdConsumer et les mécanismes existants. Aucun bus, proxy, gestionnaire, registre, transport ou stockage parallèle.
- Chaque bloc définit propriété, duplication, corrélation, ACK, libération, erreur et annulation. Un adapter ou la disponibilité d'un mécanisme ne prouve pas que le raccord est actif : composition et transferts doivent être testés.

### Autorités et intelligence

- PostgreSQL est l'autorité durable des contenus, relations, versions, preuves, expériences, qualifications, décisions, états et reçus.
- Qdrant est un index de rappel et une projection reconstructible ; il ne valide aucune connaissance et ne remplace pas PostgreSQL.
- Les profils E5 sont indépendants par spécialiste et par rôle mémoire. Les espaces vectoriels incompatibles restent isolés, même si leur dimension est identique. OpenVINO Runtime porte les modèles compatibles ; OpenVINO GenAI porte les pipelines génératifs. E5 encode des embeddings, ce n'est pas un LLM.
- Un LLM ou le SDF peut analyser, classer et proposer ; il ne valide pas seul une preuve, n'admet pas une tâche et n'autorise jamais une exécution. Les spécialistes et laboratoires ne s'appellent jamais directement.
- Aucun backend, solveur, modèle ou runtime n'est déclaré opérationnel sur la seule base d'un contrat, d'un adapter, d'une configuration ou d'un probe.

## 5.1 — Modèles de composants et factorisation

**But :** réduire le nombre d'objets intermédiaires, les conversions et les sérialisations répétées, sans imposer un modèle universel.

L'inventaire initial est consigné dans `doc/architecture/COMPONENT_MODEL_FACTORIZATION.md`. Il confirme que le socle technique est déjà présent : `Component`, `ComponentProxyBase`, `ComponentProxy`, `ComponentCellAccess`, `ComponentDataBlockAccess`, `Event`, `CellMessageResponse` et `DataHandle`. La factorisation doit donc viser les modèles métier et les répétitions réellement observées, pas créer une nouvelle couche technique.

Familles observées, encore révisables :
1. intégrations/adaptateurs de systèmes externes (GitExchange, LocalProcess) ;
2. autorités de données/services d'infrastructure (PostgreSQL, puis Qdrant et OpenVINO/E5 une fois leur composition vérifiée) ;
3. spécialistes ;
4. laboratoires/exécuteurs scientifiques ;
5. collecteurs/observateurs.

Les ressemblances ne suffisent pas à fusionner les sémantiques : GitExchange garde protocole, filiation, digests et append-only ; LocalProcess garde propriété OS, allowlist, timeouts, annulation et capture ; PostgreSQL reste autorité transactionnelle, Qdrant index reconstructible et OpenVINO/E5 moteur d'inférence/embedding ; les spécialistes gardent missions et résultats scientifiques distincts ; les collecteurs gardent leur nature passive.

### Anticipation de 5.2 — contrats GitExchange / LocalProcess

La composition OpenRC de GitExchange ne reçoit plus de `run_process` et ne le transmet plus au processor, watcher ni reconciler. Les callbacks cellulaires vers LocalProcess couvrent les lectures GraphQL/REST, la mise à jour d'Issue et les publications v2. Les fallbacks de bas niveau restent réservés aux constructions isolées et exigent un runner explicitement fourni. `LocalProcessRequest` demeure un contrat discriminé par opération, appelé à évoluer avec les besoins métier ; il ne constitue pas un DTO universel de processus.

Les opérations v2 `server_context` et `copilot_orientation` sont maintenant dédiées et cellulaires. `server_context` inclut déjà la création/réutilisation idempotente de l'Issue résultat ; `server_response` reste un flux v1 historique consommé par un workflow externe. Il ne faut pas ajouter d'opération runtime pour ces rôles sans réactivation explicite du protocole. La 5.1 définit les invariants et les frontières ; la 5.2 fera évoluer les contrats de commande, résultat d'exécution et reçu métier avec les opérations effectivement migrées. Le résultat LocalProcess et le reçu GitExchange doivent rester deux sémantiques reliées par corrélation, pas un objet métier fusionné.

### Résultat de conception 5.1-b

La revue croisée des composants existants n'a pas trouvé deux composants cellulaires de même famille partageant déjà un invariant et une sémantique suffisants pour justifier une abstraction commune. Le proxy, l'accès cellulaire et l'accès DataHandle/memfd sont déjà factorisés. Les deux moteurs Love ont des règles d'évidence distinctes ; le laboratoire configuré est déclaratif et les deux collecteurs ont des modèles d'observation différents. **Aucune classe générique ni sérialisation commune supplémentaire ne sera créée sur cette seule base.**

Cette conclusion évite une factorisation artificielle. La première factorisation effective sera choisie dès qu'une seconde implémentation cellulaire comparable sera disponible, notamment avec le raccordement du second spécialiste en 5.3 ou après stabilisation des contrats GitExchange/LocalProcess en 5.2. La revue des nouveaux objets de 5.2 reste obligatoire avant de figer les modèles d'intégration.

### Réalisation

1. Terminer l'inventaire des composants, contrats, états, cycles de vie, entrées/sorties, capacités, dépendances, persistance et transport.
2. Choisir un candidat de factorisation partagé par au moins deux usages réels, avec même invariant et même sémantique ; mesurer le nombre d'objets, conversions, copies et sérialisations avant modification.
3. Définir un noyau commun minimal par famille seulement si le code le justifie. Garder commande, capacité, état, résultat métier, artefact et observation distincts.
4. Préférer un contrat canonique et des fonctions pures/helpers privés à une hiérarchie générique de composants. Garder une représentation canonique en mémoire et convertir seulement à la frontière requise.
5. Réutiliser les mécanismes existants ; aucune nouvelle base de composants, aucun manager, registre, bus, proxy, transport, queue ou couche de sérialisation.
6. Préserver schémas, provenance, corrélation, permissions, idempotence, validation et compatibilité utile. Les contenus lourds restent référencés par DataHandle/memfd.
7. Réaliser une première factorisation limitée, tests de contrat/non-régression et comparaison avant/après.
8. Faire une revue croisée avec les contrats réels issus de 5.2 avant de déclarer les modèles de famille stabilisés.

**Sortie attendue :** inventaire et familles documentés, frontières communes et variations explicites, première factorisation mesurable et compatible avec les nouveaux contrats de 5.2.

**Validation :** aucune abstraction universelle forcée ; aucune perte sémantique ; réduction démontrée des objets/conversions ou de la complexité ; tests ciblés ; revue explicite de compatibilité 5.2.

## 5.2 — GitExchange, LocalProcess et persistance durable

**But :** faire de l'échange GitHub une entrée durable, rejouable et entièrement exécutée par les composants propriétaires.

L'audit initial est consigné dans `doc/architecture/COMPONENT_MODEL_FACTORIZATION.md`. Les lectures GraphQL/REST, la mise à jour du corps d'Issue et les publishers `server_context` et `copilot_orientation` utilisent maintenant des opérations LocalProcess dédiées dans la composition GitExchange. Chaque publisher conserve ses validations métier, sa relecture GitHub, sa filiation et son append-only ; LocalProcess possède le processus, les limites et le répertoire temporaire. Les opérations sont distinctes et allowlistées : aucune commande générique d'exécution de script n'est introduite. Les validations locales et readbacks GitHub réels restent à acquérir.

1. Migrations `server_context` et `copilot_orientation` : contrats dédiés (`github.server_context.publish`, `github.copilot_orientation.publish`) et délégations cellulaires GitExchange → LocalProcess réalisées ; Ruff et les 66 tests ciblés passent. Les readbacks GitHub réels restent à acquérir. L'Issue de réponse n'est pas une opération restante distincte : sa création/réutilisation idempotente et la publication de l'artefact `server_context` sont déjà exécutées ensemble par `github.server_context.publish`, via `publish_git_exchange_server_issue.py`. Le rôle v1 `server_response` appartient au protocole historique : il est consommé par le workflow externe de refinement et n'est pas produit par le chemin runtime GitExchange v2 actuel. Ne pas ajouter d'opération LocalProcess pour ce rôle sans réactivation explicite du protocole historique.
2. GitExchange construit et valide les demandes métier ; LocalProcess n'exécute que des opérations typées, allowlistées, bornées et limitées au dépôt configuré. Pas de chemin de script, exécutable/argv, méthode HTTP, URL ou corps générique fourni par l'appelant.
3. Conserver les validations des publishers : schéma, provenance, digest, filiation Issue racine/source/résultat, append-only, marqueurs de rejeu, idempotence et vérification après écriture. Capturer stdout/stderr, code de retour et reçu dans des résultats Python typés.
4. Le retrait du runner direct de la composition runtime est réalisé ; les fallbacks de tests/constructions isolées exigent une injection explicite et échouent fermés sans runner.

**Audit des rôles de publication (16 décembre 2026) :** `server_issue` n'est pas un publisher runtime autonome : le script `publish_git_exchange_server_issue.py` est appelé à l'intérieur du publisher `publish_git_exchange_server_context` et son exécution est désormais possédée par LocalProcess. Le script `publish_git_exchange_server_response.py` construit le rôle v1 `server_response`, mais le protocole v1 `copilot_initial → server_response → copilot_refined` est explicitement conservé pour les cycles historiques. Le workflow `autodoc-copilot-refinement.yml` consomme cet artefact déjà présent, lance le refinement et publie `copilot_refined` depuis GitHub Actions ; ce n'est pas une publication déclenchée par le Scheduler B. Le watcher actuel v2 reçoit `copilot_initial`, `copilot_orientation` et `copilot_server_plan` ; il ne déclenche aucun publisher `server_response`. L'inventaire ne justifie donc aucune nouvelle opération LocalProcess pour `server_issue` ou `server_response` dans le chemin v2.

Le retrait de `run_process` de la composition runtime installée est réalisé : GitExchange ne reçoit ni ne transmet de runner ; les callbacks cellulaires vers LocalProcess sont les seuls chemins GitHub de la composition OpenRC. Les fallbacks des objets de bas niveau exigent un runner explicitement fourni et échouent fermés sans celui-ci. La suite de 5.2 porte sur la persistance/réhydratation durable des demandes, études et tâches spécialistes complètes dans l'autorité PostgreSQL existante, avec provenance et pièces jointes. Les readbacks GitHub réels des deux publications restent un critère de validation opérationnelle.

**Incrément d'intake durable (première primitive) :** `LoveStudyRequest.from_mapping()` et `specialist_task_request_from_mapping()` reconstruisent les contrats avec leurs validations métier et contrôlent les invariants d'autorité. Le nouveau `github_research_love_intake_persistence_0287.py` construit un bundle immuable réunissant demande, étude (sans recopier le texte source), tâche, visite et provenance GitHub ; le texte source reste un artefact CAS séparé. La persistance utilise exclusivement `PostgreSqlCellClient` : `context.artifact.put` transfère le DataHandle/memfd vers le CAS existant, puis `context.object.put` et `context.revision.put` écrivent l'objet et sa révision ; les collisions sont refusées et le readback vérifie les trois références ainsi que les octets CAS relus par flux (digest et taille), avec libération du handle. Le parent accepté est contrôlé et le bundle conserve `proposal_only=true` / `execution_authorized=false`. Un codec de restauration du `LoveStudyRequest` rattache le texte après récupération autorisée de l'artefact. **Cette primitive d'étude reste distincte du chemin GitExchange : le watcher conserve un snapshot de proposition et notifie maintenant Scheduler B par `SCHEDULER_RESEARCH_PROPOSAL`, avec références de projet/snapshot/révision SQL obligatoires. Il ne convertit pas une orientation Copilot arbitraire en `LoveStudyRequest` ou `SpecialistTaskRequest` ; le chargement de l'artefact via `context.artifact.get`, la reconstruction de la tâche/visite et le transfert CELL_MESSAGE vers le spécialiste restent à faire. La notification de proposition n'est ni une admission, ni une tâche, ni un déclenchement d'exécution. Le CAS préexistant est réutilisé sans nouvelle couche de stockage.
5. Persister les contrats complets de demande, étude et tâche spécialiste comme objets/révisions SQL immuables, en réutilisant ContextAuthorityObject, ContextRevision, les descripteurs d'artefacts et le CAS existants.
6. Relier chaque entrée à sa provenance GitHub : dépôt, Issues racine/source/résultat, commit source, cycle, digest du contenu, pièces et rôles d'artefacts. Stocker les contenus volumineux dans le CAS existant, pas dans les enveloppes JSON.
7. Vérifier après écriture schémas, digests, relations, versions et provenance. Rendre les écritures idempotentes : un rejeu identique retrouve la même révision ; un contenu divergent crée une nouvelle révision ou est refusé selon le contrat.
8. Fournir un demandeur autorisé qui réhydrate les mappings typés via PostgreSqlCellClient et ComponentCellAccess. Il transmet ensuite au spécialiste par CELL_MESSAGE l'enveloppe de commande et les références ; les contenus lourds passent par DataHandle/memfd. Le spécialiste ne reçoit ni connexion SQL ni exécuteur injecté.

**Sortie attendue :** une demande GitHub et ses pièces peuvent être arrêtées puis reprises sans perte de contrats, contenu, provenance ou filiation ; tous les publishers du chemin installé passent par LocalProcess.

**Validation :** tests de contrats et garde-fous, commandes exactes, tailles, idempotence/rejeu, erreurs/timeouts, readbacks GitHub réels, persistance/réhydratation PostgreSQL, tests LocalProcess/GitExchange et composition OpenRC.

**État consolidé des capacités déjà présentes et de la première correction de composition (16 décembre 2026) :** le dépôt contient toujours le runtime Love à cycle borné, les dix handlers, le store de continuation PostgreSQL, les quatre providers et les adaptateurs E5/Qdrant. Une première correction runtime supprime maintenant la seconde pile Scheduler : le lanceur Love construit B par `build_autonomous_scheduler()`, transmet cette instance à la fabrique installée, et la fondation réutilise son Dispatcher/EventBus/Registry. Elle enregistre l'autorité PostgreSQL comme composant via ComponentProxy avant le démarrage de B. La fondation ne construit donc plus de Scheduler, queue, Dispatcher, EventBus ni Registry parallèle. Cette correction ne termine pas le raccord : le cycle borné Love reste déclenché par la boucle du service externe-managed, et les ports transactionnels/continuation/claim sont encore injectés directement ; Qdrant et OpenVINO restent des adaptateurs ouverts par la fondation, pas des composants cellulaires enregistrés dans B. Les tests de projection/rappel/réhydratation ne prouvent pas à eux seuls leur transport par CELL_MESSAGE/memfd. La fabrique de providers READY demeure externe/configurable et sa variable reste vide dans l'exemple. Les spécialistes et solveurs ne sont donc pas encore démontrés dans le parcours réel B.

### Audit du point d'intégration Scheduler B — 16 décembre 2026

Le code expose déjà `Scheduler.bind_route_request_handler()` pour déléguer les événements `SCHEDULER_ROUTE_REQUEST` à un handler unique. Ce slot conserve la corrélation et réutilise le Dispatcher/ EventBus canoniques. Il ne réalise toutefois ni chargement de graphe, ni promotion, ni réservation, ni commit de tâche : ce n'est pas à lui seul l'intégration du cycle scientifique.

Le `SchedulerCanonicalBoundedCycle` actuel charge un snapshot durable, promeut les tâches, appelle un `SchedulerReadyTaskStepRunner`, puis vérifie la transition persistée. Il est invoqué par `GitHubResearchLoveExternallyManagedRuntime.run_tick()`, depuis le service OpenRC Love, et non par `Scheduler.run()`. Le catalogue des dix handlers et les quatre providers sont transmis au step runner ; ils ne sont pas enregistrés par ce catalogue dans le Dispatcher de Scheduler B.

La divergence historique de composition est désormais corrigée sur le noyau : le CLI Love construit Scheduler B par `build_autonomous_scheduler()`, le transmet à `build_github_research_love_externally_managed_installed_components()`, puis à la fondation. Celle-ci vérifie que le Scheduler est arrêté, que son Dispatcher partage son EventBus et qu'aucune autorité PostgreSQL du même nom n'est déjà inscrite ; elle enregistre ensuite le composant PostgreSQL sur la Registry de B. Le constructeur local `_build_scheduler_stack()` a été supprimé. La preuve porte sur l'identité du noyau ; elle ne signifie pas que le cycle borné Love, les transactions ou les adaptateurs E5/Qdrant sont déjà entièrement cellulaires dans B.

**Décision et état r16-r61 :** l'unique noyau reste celui de `build_autonomous_scheduler()`. Les dix handlers et les quatre providers restent des étapes métier/fournisseurs d'entrées ; ils ne sont pas convertis en composants. L'audit a établi que `SCHEDULER_ROUTE_REQUEST` ne déclenche pas les commandes Love : il prépare des transitions de routes ControlFS déjà autorisées. Le cycle borné est maintenant déclenché par le `EventType.TICK` existant, enregistré dans le Dispatcher B et émis par l'horloge interne du Scheduler. L'horloge attend la réponse corrélée ; le service OpenRC ne possède plus de boucle métier parallèle. Le claim et les transactions PostgreSQL restent néanmoins à rendre cellulaires.

**Code Rules :** r16-r57, r16-r58, r16-r59 et r16-r60 sont maintenant cohérentes sur la propriété du noyau : le lanceur construit B, la fondation reçoit ce Scheduler et ne crée aucun Dispatcher/EventBus/queue/Registry parallèle. r16-r63 à r16-r65 restent à appliquer à la fabrique des providers et à la frontière transactionnelle ; elles ne sont pas satisfaites par la seule injection du Scheduler.

La première tranche d'injection du Scheduler B est validée localement (Ruff propre et 27 tests ciblés passants avant r16-r61). Le raccordement du cycle au Dispatcher B a ensuite été ajouté ; sa validation locale reste en attente après pull. Les deux CLI restent des points d'entrée alternatifs et peuvent chacun démarrer leur propre processus Scheduler : ne pas les lancer simultanément pour un même travail.

**Complément de l'audit du noyau :** les primitives d'admission et d'exécution des handlers existent déjà : `SchedulerTaskAdmissionPlanner`, `SchedulerHandlerInstanceLifecycleService`, `SchedulerHandlerExecutionService`, ainsi que le claim SQL atomique `claim_next_for_running_canonical_scheduler()`. Le cycle borné et le continuation store existent également. Aucun nouvel orchestrateur ou service d'exécution n'est requis. La piste `SCHEDULER_ROUTE_REQUEST` a été écartée après lecture de ses producteurs : elle sert aux leases de routes ControlFS, pas aux commandes de recherche. Le déclenchement Love est raccordé au tick interne du Scheduler par `EventType.TICK` et son Dispatcher.

**Audit du binding et du runner installé :** la fabrique r16-r65 existe (`build_github_research_love_transactional_step_runner`) et réutilise le lancement canonique, le cycle de vie, l'exécution bornée et les transactions SQL r31/r33. Elle exige cependant un `GitHubResearchLoveReadyTaskExecutionInputProvider` qui n'est pas fourni par cette fabrique. La fabrique r16-r63 qui doit fournir les quatre providers métier est externe/configurable ; dans `config/github_research_love_externally_managed_durable_ports.example.env`, sa variable est vide, et aucune implémentation concrète n'a été trouvée dans le dépôt. La chaîne de réhydratation des tâches READY n'est donc pas configurée/démontrée.

Le binding r16-r60 reçoit désormais le Scheduler B depuis le lanceur Love. Celui-ci est construit par `build_autonomous_scheduler()` avant le chargement de la fabrique installée ; la fondation ouvre ses ressources puis y enregistre le composant PostgreSQL via ComponentProxy. Le noyau parallèle de la fondation a été supprimé. Les deux CLI restent deux lanceurs de processus alternatifs : il ne faut pas les démarrer simultanément en pensant qu'ils partagent un Scheduler.

**Décision et reliquat après r16-r61 :** le déclenchement du cycle borné est dans la file et le Dispatcher B ; le service OpenRC ne pilote plus de polling métier séparé. Il reste à migrer ensemble claim, lecture/commit de continuation, lancement et clôture derrière le composant PostgreSQL existant et son client cellulaire. La fabrique r16-r63 des quatre providers et de la réhydratation READY reste à fournir. Qdrant et OpenVINO devront être composés comme composants cellulaires ou réutiliser une composition générique existante démontrée. Aucun appel direct spécialiste → spécialiste, spécialiste → SQL ou handler → adapter E5/Qdrant ne doit être conservé comme chemin runtime.

**Frontière transactionnelle PostgreSQL vérifiée :** `LovePostgreSqlAuthorityComponent` expose les opérations cellulaires de contexte/CAS, mais pas les commits `SchedulerTaskLaunchTransaction.commit_launch()` et `SchedulerHandlerExecutionTransaction.commit_outcome()`. Le chemin r16-r64 injecte actuellement ces objets synchrones directement depuis la fondation Love au runner r16-r65. Le client PostgreSQL cellulaire existant est asynchrone : le remplacer directement ne respecte pas le contrat synchrone actuel du runner. Il faut donc résoudre cette frontière transactionnelle dans le contrat du composant et le cycle d'exécution, sans exposer la connexion DB-API ni ajouter un transport parallèle. Atomicité, corrélation, timeout/annulation et reprise doivent être testés. Cette découverte confirme que l'injection simple du Scheduler B ne suffirait pas.

### Hiérarchie de composants et budgets hérités — calcul intégré, intégration OpenRC ajoutée, validation machine restante

Le socle `ComponentHierarchy` / `Registry.hierarchy` existant porte
maintenant `ComponentResourceBudget`, avec des parts relatives CPU, mémoire,
I/O et PID validées dans (0, 1]. `effective_resource_budget_for()` multiplie
les parts de la racine MissiPy jusqu'au composant ; les tests vérifient
notamment parent 50 % × enfant 10 % = 5 %. Les composants dont les parts sont
absentes gardent la part complète 1.0. Ce contrat calcule les plafonds hérités,
mais ne prouve pas l'application par le noyau.

Le Scheduler expose maintenant `effective_component_resource_budget(component_ref)`, qui lit le budget hérité du registre canonique. Le test multi-niveau couvre racine → GitExchange → LocalProcess. Cette API rend le plafond calculé disponible au Scheduler ; elle ne l'applique pas encore à l'admission des tâches ni au noyau Linux.

La composition `build_autonomous_scheduler()` accepte maintenant une table
`component_resource_budgets` indexée par référence de composant. Elle permet
de fixer les parts relatives du parent GitExchange et de son enfant
LocalProcess ; le Scheduler calcule ensuite leur produit hérité. La même
composition expose `local_process_allowed_caller_component_refs` pour autoriser
plusieurs composants déjà enregistrés à appeler le LocalProcess partagé.
Cette ACL ne change pas son parent de placement : le budget OS éventuel reste
celui de cette branche unique. Les budgets plus stricts des appelants externes
à cette branche ne sont pas encore alloués par opération ; aucun quota cgroup
ni aucune limitation effective ne sont revendiqués.
Une référence inconnue est rejetée avec `KeyError` avant l'accès à `Registry.hierarchy`, qui conserve son invariant de hiérarchie non vide.

Le diagnostic en lecture seule `tools/audit_local_process_cgroup_v2.py` inspecte maintenant une topologie explicite : le processus Scheduler doit être dans `/missipy.autodoc/scheduler`, son parent doit être un domaine vide qui distribue les contrôleurs, et les fichiers `/missipy.autodoc/cgroup.procs` (ancêtre commun requis pour un déplacement entre feuilles) ainsi que `/missipy.autodoc/local-process/cgroup.procs` doivent être accessibles en écriture à l'utilisateur du Scheduler. Les répertoires, `cgroup.subtree_control`, le `cgroup.procs` de la feuille Scheduler et les contrôles de ressources restent non inscriptibles par lui. Le noyau permet les migrations à l'intérieur du sous-arbre délégué, mais interdit de franchir sa frontière ; les plafonds agrégés root-owned du parent doivent donc rester la borne globale, même si un processus change de feuille. Le rapport distingue placement exploitable et présence de valeurs finies pour les quatre contrôleurs, tant au parent qu'à la feuille LocalProcess. Il reste strictement en lecture seule.

**Résultat de l'inspection OpenRC 0.63.3 sur bareaux (17 décembre 2026) :** `openrc-run.sh` place le processus `openrc-run` dans `/sys/fs/cgroup/openrc.autodoc` à chaque invocation ; son nettoyage peut tuer ce groupe et ses descendants. Cette branche OpenRC ne sert donc pas de parent délégué. L'arbre MissiPy reste un frère indépendant : `/sys/fs/cgroup/missipy.autodoc`, avec les feuilles `scheduler` et `local-process`.

**État du dépôt après l'incrément du 17 décembre 2026 :** le script OpenRC crée et prépare l'arbre indépendant, distribue cpu/io/memory/pids aux deux feuilles, délègue en lecture/écriture seulement les deux fichiers `cgroup.procs` nécessaires, exige la lecture des listes PID dans l'audit, vérifie que le compte Scheduler est non-root et membre effectif du groupe délégué, place le wrapper Scheduler dans sa feuille avant le passage à l'identité `eric`, vérifie le placement côté lanceur Python et nettoie explicitement l'arbre MissiPy après arrêt. Le PID file OpenRC reste dans un répertoire root-owned ; les PID files symboliques, non réguliers ou à liens multiples sont refusés. Le trampoline LocalProcess place et vérifie chaque sous-processus avant son `exec`. L'audit de placement demeure strictement en lecture seule et doit être lancé sous l'identité réelle du Scheduler.

**Validation machine encore requise :** l'intégration du dépôt n'a pas encore été déployée sur `bareaux` ni exécutée contre le noyau. Il reste à installer la version root-owned du script OpenRC, redémarrer explicitement le service, vérifier le PID Scheduler dans `/missipy.autodoc/scheduler`, lancer l'audit sous `eric`, puis vérifier un vrai sous-processus dans `local-process` et le nettoyage à l'arrêt/redémarrage. Aucune écriture cgroup n'a été faite sur la machine pendant cette tranche.

Les proxies Python restent co-localisés dans le processus Scheduler et ne reçoivent pas de cgroup indépendant. Les sous-processus possédés par LocalProcess sont la frontière OS exploitable ; LocalProcess conserve son parent de placement unique et les autres appelants restent une ACL. Aucun cgroup par tâche, tentative ou PID n'est créé. Les parts héritées restent relatives et aucun quota absolu n'est inventé : `cpu.max`, `memory.max`, `io.max` et `pids.max` restent sans limite configurée jusqu'à définition d'une politique sûre.

Les parts CPU, mémoire, I/O et PID sont relatives : elles ne suffisent pas à
elles seules à déterminer des valeurs absolues sûres pour tous les fichiers
cgroup. En particulier, `io.max` requiert une limite par périphérique et
`pids.max` un plafond de tâches explicite. Aucun quota ne sera calculé à
partir d'une capacité inventée. La réduction budgétaire plus stricte d'un
appelant partagé doit être appliquée à l'admission/allocation Scheduler ; elle
ne doit pas être présentée comme un quota OS indépendant de cet appelant.

### Frontière transactionnelle Scheduler B — état après r16-r68

Les transactions SQL ne sont toujours pas recréées : open_love_postgresql_authority()
instancie DbApiSchedulerTaskLaunchTransaction et
DbApiSchedulerHandlerExecutionTransaction sur la connexion possédée par
LovePostgreSqlAuthorityBinding. Le composant PostgreSQL détient les stores et
transactions d'autorité de commandes, continuation, lancement et clôture via
son binding. La tranche r16-r68 ajoute uniquement les opérations allowlistées
qui manquaient dans LovePostgreSqlAuthorityComponent.

La persistance append-only des observations temporelles reste sur le store
DB-API existant construit depuis LovePostgreSqlSharedAdapterPort, avec la même
connexion possédée par la fondation. Elle ne contient aucune autorité de tâche,
commande, admission ou réservation ; le runtime ne fait qu'y flusher son buffer
de notices et aucun handler ne reçoit ce store. Elle n'est pas migrée vers
CELL_MESSAGE par r16-r68 et doit rester identifiée comme une frontière de
projection/télémétrie résiduelle, pas comme une transaction de cycle de vie.

Le client PostgreSQL cellulaire existant expose maintenant cinq opérations
compactes/versionnées : claim/resume d'une commande active, lecture du snapshot,
commit de promotion, commit du lancement et commit terminal. Elles utilisent
Scheduler.request_cell() et CELL_MESSAGE du Scheduler canonique. Les opérations
SQL synchrones réutilisent le worker déjà présent, protégé par
asyncio.to_thread/asyncio.shield et drainage effectif avant le nettoyage lors
d'une annulation. Aucun worker, connexion, client, manager, queue ou transport
supplémentaire n'est ajouté.

La connexion partagée ne reste pas en transaction de lecture après une
opération cellulaire : les lectures indépendantes de snapshot et les rejeux
acceptés de lancement/clôture ferment par commit ; les collisions et erreurs
rollbackent. La vérification de version précédant la promotion reste dans la
même transaction d'écriture via le helper de lecture privé, sans commit
intermédiaire.

Les contrats cellulaires ont des encodeurs/décodeurs explicites par modèle.
Aucun sérialiseur global de dataclasses ou de modèles n'est introduit. Le
lancement transmet le digest du plan, la décision, les preuves tâche/tentative,
la réservation, la mutation de budget et le handler_ref résolu ; il ne transmet
ni plan complet ni objet handler. La clôture transmet le bundle terminal typé
et les références du lancement/réservation ; elle ne transmet ni lease, ni
notices EventBus, ni résultat métier arbitraire.

Les ports du runtime, du cycle, du lancement et de la clôture acceptent
l'attente des réponses asynchrones. Le runner réutilise la préparation
d'admission et les services de cycle de vie existants. Les fabriques du runner
et des quatre fournisseurs métier ne reçoivent plus foundation ni les ports
SQL DB-API ; elles reçoivent le client cellulaire et les ports explicites des
autres composants dont elles ont besoin. Les transactions DB-API ne sont donc
plus injectées directement dans cette chaîne d'exécution.

Le claim reprend d'abord une commande déjà claimed/running appartenant au même
scheduler_ref ; il ne consomme pas une nouvelle commande à la suite d'une
réponse perdue. La clôture recherche un commit antérieur par attempt_ref,
compare les références et le digest sémantique de l'issue, l'état/version
terminale et la preuve de fermeture, puis retourne le reçu initial avec le
released_at déjà persisté. Le rejeu n'insère pas de seconde issue et ne libère
pas les ressources une seconde fois. Le lancement conserve son rejeu exact,
fondé sur le reçu calculé depuis la requête ; ce comportement ne constitue pas
une récupération d'une tâche déjà passée à RUNNING.

**Limite importante non résolue :** si le lancement a été commis mais que le
processus s'arrête avant le démarrage ou la clôture du handler, la tâche reste
durablement RUNNING. Le cycle actuel ne sélectionne que les tâches READY ; il
ne récupère donc pas cette tentative orpheline. Aucun redémarrage aveugle du
handler n'est autorisé. Il faut une unité spécifique pour définir sous
l'autorité du Scheduler l'expiration/récupération transactionnelle d'une
tentative orpheline, avec réservation, budget, versionnement et tests de crash.

**Incrément de reçu provider durable — clôture PostgreSQL (17 décembre 2026) :**
le contrat de commit terminal transporte maintenant le reçu typé complet de
`SchedulerHandlerCloseReceipt`. La transaction PostgreSQL conserve ses champs
dans `scheduler_handler_execution_closure_receipts`, dans la même transaction
que le résultat/échec/interruption, l'état de tentative et le commit Scheduler.
Le reçu lie provider, frontière, tentative, exécution, référence/digest de preuve
et détail de l'échec. Le digest du commit lie ces champs ; un rejeu relit et
compare le reçu complet avant de retourner le commit initial. Un reçu manquant
sur une ancienne transaction ne vaut jamais preuve et bloque le rejeu sans
mutation. Une fermeture non confirmée conserve le résultat terminal tout en
gardant la réservation active.

Le contrat cellulaire évolue vers
`missipy.scheduler.handler_execution_commit_request.v2` ; le client encode le
reçu et le composant PostgreSQL le décode avant l'appel SQL. Les tests unitaires
et le test live PostgreSQL sont étendus au readback du reçu, y compris au cas
d'une frontière `local_process`. **Validation de cette évolution à exécuter
après pull :** Ruff, tests SQL unitaires, tests du client/composant cellulaire
et test live PostgreSQL sur `bareaux`. Cette évolution ne réalise pas encore
la réconciliation d'un provider après crash, ni la récupération d'une tentative
`RUNNING` orpheline.

La description détaillée est
doc/history/architecture/GITHUB_RESEARCH_LOVE_POSTGRESQL_CELLULAR_SCHEDULER_TRANSACTIONS_0287_R16_R68.md ;
la règle est
doc/history/code-rules/0287_r16_r68_postgresql_cell_scheduler_transactions_rule.md.
Des tests unitaires ciblent le claim/resume, la requête client, le dispatch du
composant, les ports asynchrones et le rejeu de clôture avec un horodatage
ultérieur. Le 17 décembre 2026, sur `bareaux`, `git diff --check` et Ruff passent ;
le test live `AUTODOC_RUN_POSTGRESQL_INTEGRATION=1 pytest -q
tests/context/test_love_postgresql_live_scheduler_execution_0287.py` réussit
(`1 passed`). Ce readback confirme le lancement, l'exécution du handler factice,
la clôture, le rejeu et les états SQL du budget/de la réservation. Il ne valide
pas la récupération après crash d'une tentative laissée RUNNING ; aucun Pyright
n'est revendiqué.


### Historique du cycle Scheduler B — 16 décembre 2026, r16-r61

Le cycle Love borné est maintenant déclenché depuis le Scheduler B lui-même :
la composition installe le runtime Love comme handler du `EventType.TICK`
existant dans le Dispatcher canonique. L'horloge interne `Scheduler._clock()`
émet ce tick par `Scheduler.emit()`, donc par la politique, la queue et le
Dispatcher de B. Elle attend la réponse corrélée du handler avant de poursuivre ;
un cycle long ne provoque pas l'accumulation de ticks. Aucun nouveau Scheduler,
bus, Dispatcher, queue ou orchestrateur n'a été ajouté.

Le service OpenRC ne possède plus de boucle applicative de polling. Il démarre
les observateurs, lance `Scheduler.run()`, attend le signal d'arrêt, demande
`Scheduler.shutdown()` et rejoint la tâche du Scheduler avant la fermeture du
runtime. Le réglage historiquement appelé `poll_interval_seconds` configure
désormais l'intervalle de l'horloge Scheduler avant son démarrage.

L'audit a confirmé que `SCHEDULER_ROUTE_REQUEST` n'est pas le déclencheur des
commandes Love : il reste le point d'entrée de demandes de routes ControlFS
déjà autorisées. Le cycle Love utilise donc le TICK dédié de son horloge, pas le
slot de délégation des routes.

**État historique au r16-r61 (supplanté sur la frontière transactionnelle par r16-r68) :** le handler Love exécute encore le claim
PostgreSQL synchrone depuis le runtime, et le cycle continue d'utiliser
directement le store de continuation. Les transactions de lancement et de
clôture sont toujours injectées au step runner. Cette tranche déplace le
déclenchement dans la file canonique, mais ne rend pas ces opérations
cellulaires : claim, lecture/commit de continuation, `commit_launch` et
`commit_outcome` doivent être migrés ensemble derrière le composant
PostgreSQL existant, avec `PostgreSqlCellClient` et son worker SQL protégé
contre l'annulation. Le fonctionnement synchrone direct restant peut encore
bloquer la coroutine de dispatch.

La fondation conserve aussi les ressources E5 et Qdrant comme adaptateurs
ouverts, sans preuve qu'ils soient tous deux enregistrés comme composants
cellulaires de B. La fabrique READY externe et les fournisseurs métier ne sont
pas démontrés dans la composition réelle. Les composants autonomes des deux
spécialistes Love, le raccord SDF et l'exécution effective de solveurs restent
à faire. En conséquence, le point 5.3 et le point 5 dans son ensemble ne sont
pas terminés.

La règle de verrouillage est
`doc/history/code-rules/0287_r16_r61_scheduler_owned_love_cycle_rule.md` ;
la description d'architecture est
`doc/history/architecture/GITHUB_RESEARCH_LOVE_SCHEDULER_OWNED_TICK_0287_R16_R61.md`.
Les tests r16-r61 et Scheduler clock tick sont ajoutés, mais leur validation
locale reste à effectuer après pull. Les lanceurs autonome B et Love restent
deux entrées alternatives et ne doivent pas être démarrés simultanément pour
un même travail.


### Garde-fou de clôture — réservation après fermeture incertaine

La transaction `scheduler.handler_execution.commit` distingue désormais
l’issue métier de la libération physique des ressources. Quand
`close_succeeded=false`, elle persiste l’issue et l’état terminal de la tâche,
mais laisse la réservation active et son compteur d’inventaire inchangé ;
`released_at=''` exprime qu’aucune libération n’a eu lieu. Le rejeu restitue ce
reçu sans mutation supplémentaire. Aucun changement de schéma n’est nécessaire :
`close_succeeded` et `released_at` existent déjà dans
`scheduler_handler_execution_transactions`. La libération différée reste
interdite tant qu’une preuve adaptée au provider n’est pas disponible.


### Connexion PostgreSQL partagée — fermeture des transactions de lecture

L'inventaire exécuté sur `bareaux` le 17 décembre 2026 a relevé une session
`autodoc-love-runtime` en état `idle in transaction`. L'audit du chemin
cellulaire a trouvé des lectures publiques et rejeux idempotents qui ne
terminaient pas toujours la transaction sur la connexion persistante. Le
correctif committe les lectures/réjeux en mode `auto_commit=True` et rollbacke
les collisions/erreurs ; les bundles restent lus dans une transaction unique.
Il n'ajoute ni changement de schéma ni réglage serveur. Tests locaux à
exécuter après pull ; relancer ensuite l'inventaire de connexions pour vérifier
la disparition de l'état `idle in transaction` entre les messages.


### Correction de la cible de l'inventaire PostgreSQL

L'inventaire initial du 17 décembre 2026 se connectait à la base administrative
`postgres`. Ses sections de schémas, tables et colonnes décrivaient donc cette
base, et non `autodoc`. Le script
`tools/introspect_postgresql_readonly.sh` cible maintenant `autodoc` par
défaut via `AUTODOC_POSTGRESQL_DATABASE`, tout en conservant les lectures
globales de l'instance. Les résultats « 0 table » de l'inventaire précédent
ne permettent aucune conclusion sur le contenu de la base applicative.


### Incrément de l'étape 2 — contrat du reçu de fermeture provider

Le noyau d'exécution exige maintenant un reçu provider explicite pour les
frontières `local_process` et `remote_service`. Le reçu confirme l'identité
du provider et de la frontière, la tentative et l'exécution exactes, et porte
une référence de preuve durable avec son digest. Ces attributs sont liés au
digest de l'issue que la transaction Scheduler persiste déjà. Une clôture
externe sans reçu, un reçu non typé ou un reçu d'un autre provider laisse
`close_succeeded=false` : la réservation ne peut pas être libérée.

Cet incrément ferme le contrat noyau, pas encore l'implémentation des
fournisseurs. `LocalProcessComponent` reste le fils cellulaire de GitExchange,
conserve ses handles en mémoire et ne vérifie pas le placement cgroup. Il ne
doit donc pas être présenté comme un provider générique ni comme une preuve
durable de fermeture après crash. Il reste à réaliser le reçu OS exact
(processus/groupe et descendants ou isolation réellement vérifiée), la
réconciliation du provider distant et le readback idempotent de leurs preuves.
Le point 2 du plan reste ouvert jusqu'à ces implémentations concrètes.

### Incrément de 5.2 — fermeture bornée du groupe de processus LocalProcess (17 décembre 2026)

Le propriétaire `LocalProcessComponent` traite maintenant le cas où le leader
a quitté mais où un descendant conserve les pipes stdout/stderr. La fermeture
ne s'arrête plus à `process.returncode` : elle vérifie encore le groupe créé par
`start_new_session=True`, tente SIGTERM, applique SIGKILL si nécessaire et
refuse de réussir tant que le groupe n'a pas disparu. La lecture des deux pipes
a également une borne ; un descendant détaché qui conserve un descripteur ne
bloque plus indéfiniment la réponse. Une commande qui laisse des descendants
dans son groupe est signalée comme échec même si le leader a retourné zéro.

Le code et les tests ciblés sont ajoutés (commit `a6e84086ec3ddca40a790e8b9bbde4aaa7900a8a`).
La validation locale après pull reste à effectuer. Cette preuve est limitée au
groupe initial et à la durée du processus vivant : elle ne couvre pas un
descendant qui s'en détache et ne survit pas à un hard crash. Elle ne remplace
pas un reçu provider durable lié à l'exécution Scheduler. Le placement cgroup
reste non vérifié (`cgroup_placement_verified=false`) ; le point 5.2 demeure
ouvert jusqu'au raccord du provider, des budgets hérités et du parcours GitHub
→ PostgreSQL → réhydratation → admission Scheduler.


### Incrément de 5.2 — conservation de l'Issue humaine source dans le CAS (17 décembre 2026)

Le publisher `server_context` transporte désormais la référence de la demande
initiale `request_artifact_ref`. À réception de l'orientation v2, GitExchange
relit l'Issue source par l'opération REST de LocalProcess, valide son identité
et son URL, puis recalcule cette référence avec l'algorithme du constructeur
initial. Toute modification du titre, du corps ou de la révision depuis la
demande initiale fait échouer l'intake au lieu de substituer un contenu récent.

Le contenu source complet est persisté comme artefact CAS par le
`PostgreSqlCellClient` existant, via CELL_MESSAGE et DataHandle/memfd. Le
descripteur est relu depuis PostgreSQL et les octets du CAS sont relus en flux ;
digest et taille doivent correspondre. Le snapshot de projet lie ce contenu
dans `proposal.authoritative_source_issue`, sans recopier le corps dans le
message Scheduler. L'orientation Copilot reste un élément de proposition
séparé et non autoritatif.

Commits de code et tests ajoutés : `19b5c521`, `f26d63cd`,
`28635b7b`, `3dbf12ce`. La règle 0294 fixe la frontière. Les tests locaux
restent à exécuter après pull. Cet incrément ne transforme toujours pas la
proposition en `LoveStudyRequest`/`SpecialistTaskRequest`, ne crée pas de
tâche Scheduler et ne lance pas les spécialistes. L'approbation, la conversion
métier typée, l'admission et les readbacks GitHub réels restent requis pour
fermer 5.2.


### Incrément de 5.2 — création du paquet Love typé depuis l'Issue humaine (17 décembre 2026)

L'Issue source est désormais interprétée selon le formulaire GitHub réellement
déployé : objectif et résultat obligatoires, précisions facultatives, niveau
de contexte obligatoire. Seuls ces champs humains construisent le
`LoveStudyRequest` ; l'orientation Copilot demeure séparée. Le runtime
transmet à GitExchange la révision Love de base chargée depuis sa configuration
installée ; l'intake vérifie qu'elle est acceptée dans PostgreSQL.

Le chemin existant construit et persiste par
`GitHubResearchLoveIntakePersistence` le premier paquet comprenant étude,
tâche du spécialiste conceptuel et visite laboratoire, avec références stables,
corps source en CAS/memfd et readbacks PostgreSQL/CAS. Le receiver envoie à
Scheduler B les seules références durables dans `SCHEDULER_RESEARCH_PROPOSAL`.
La tâche requiert encore une soumission et une décision Scheduler : aucune
admission, réservation ou exécution n'est déclenchée. Le test de rejeu doit
confirmer qu'un même cycle retrouve les mêmes objets/révisions.

Code de raccord : commits `edd21946`, `4b799342`, `1b07eb51`.
Règle 0295 et tests de contrat ajoutés. Validation locale Ruff/pytest encore
requise. Restent ouverts : approbation humaine intégrée au protocole, admission
atomique Scheduler, readbacks GitHub réels, persistance du résultat spécialiste,
puis fermeture des étapes 5.3 à 5.5.


### Incrément cgroups v2 — amorçage des sous-processus LocalProcess (17 décembre 2026)

Le lancement LocalProcess possède maintenant un chemin optionnel
`local_process_cgroup_path`, transmis explicitement par
`build_autonomous_scheduler()` depuis `AUTODOC_CGROUP_PATH` dans le lanceur
OpenRC. Lorsqu'il est configuré, un trampoline dédié rejoint la feuille
`local-process`, relit `/proc/self/cgroup`, confirme la destination et
envoie un reçu via un descripteur hérité. La commande allowlistée n'est
`exec` qu'après cette vérification ; un défaut de placement ferme le lancement.
Le `start_new_session=True` existant reste appliqué au trampoline et son PID
est conservé après `exec`, de sorte que le mécanisme de corrélation et de
fermeture de groupe de LocalProcess reste le propriétaire du processus.

La configuration reste inactive par défaut : le service OpenRC n'a pas encore
créé l'arbre indépendant ni placé le Scheduler dans sa feuille. Le prochain
incrément doit raccorder la préparation/permissions du cgroup parent, le
démarrage du Scheduler dans `scheduler`, puis le nettoyage root-owned à l'arrêt
et au redémarrage. Les contrôles de ressources restent non configurés tant
qu'aucune base absolue sûre n'est validée.


### Incrément cgroups v2 — service OpenRC, Scheduler et LocalProcess intégrés au dépôt (17 décembre 2026)

Le service root-owned prépare un arbre dédié `/sys/fs/cgroup/missipy.autodoc`, frère du groupe OpenRC. Il vérifie la disponibilité des quatre contrôleurs et leur délégation à l'arbre, crée un parent domaine vide et ses deux feuilles. Seuls `missipy.autodoc/cgroup.procs` et `missipy.autodoc/local-process/cgroup.procs` sont rendus lisibles/inscriptibles au groupe Unix du Scheduler ; les répertoires, la feuille Scheduler, `cgroup.subtree_control` et les fichiers de contrôle restent protégés. L'audit refuse également les permissions de lecture manquantes sur les trois listes `cgroup.procs`.

Le lancement OpenRC utilise un wrapper root qui déplace son propre PID dans `scheduler` avant d'abandonner les privilèges avec `setpriv`. L'exécution Python conserve le PID et revérifie son appartenance via `/proc/self/cgroup` avant toute initialisation. Le mécanisme LocalProcess existant déplace ensuite chaque trampoline dans `local-process`, attend son reçu de placement et n'exécute la commande allowlistée qu'après vérification. Aucun `preexec_fn` ni gestionnaire de processus supplémentaire n'est introduit.

Le nettoyage OpenRC agit uniquement sur l'arbre réservé, vérifie son propriétaire et l'absence de descendants inconnus, utilise `cgroup.kill` si l'arbre reste peuplé, attend `populated=0`, puis retire les deux feuilles et le parent. Le PID file est conservé dans un répertoire root-owned, refusant les liens symboliques et durs afin que le compte Scheduler ne puisse pas contrôler la cible d'arrêt privilégiée. Un arbre inattendu ou impossible à vider bloque le nettoyage. Aucun quota absolu n'est configuré et aucun fichier `cpu.max`, `memory.max`, `io.max` ou `pids.max` n'est écrit.

**Clôture de cette tranche de code :** service, lanceur, permissions, cycle de vie et garde-fous sont raccordés dans le dépôt. **Clôture opérationnelle non encore acquise :** il faut déployer le script OpenRC root-owned sur `bareaux`, démarrer le service, exécuter l'audit sous `eric` et vérifier réellement le Scheduler, un enfant LocalProcess et le nettoyage. Les résultats Ruff/pytest de cette tranche doivent également être validés après pull. Cet incrément ne clôt pas le point 5 global ni les étapes 5.2 à 5.5 du plan directeur.

## Point 5 — état consolidé de clôture et reliquats vérifiables (17 décembre 2026)

Le point 5 reste **ouvert**. Les fondations présentes dans le dépôt
comprennent le cycle Love déclenché par le TICK du Scheduler B, les
transactions SQL cellulaires de claim/continuation/lancement/clôture, le port
typé de réhydratation READY, la fermeture bornée du groupe LocalProcess, les
budgets hiérarchiques relatifs et la préparation OpenRC/cgroups v2.

Le contrat de clôture provider est maintenant persisté atomiquement avec
l'issue terminale dans `scheduler_handler_execution_closure_receipts`.
Le rejeu vérifie le reçu complet et son digest ; l'absence de reçu historique
bloque le rejeu sans mutation. La réservation n'est libérée que lorsque la
fermeture est explicitement confirmée.

L'inventaire SQL `scan_running_attempts` est désormais une lecture bornée qui
joint le commit de lancement, la tentative, la tâche, la commande et la
réservation et exclut les tentatives déjà dotées d'un commit terminal. Il
préserve les frontières historiques `unknown` au lieu de les convertir en
frontières exécutables. Il ne décide pas qu'une tentative est orpheline, ne
modifie aucune ligne et ne libère aucune réservation.

**Validation sur `bareaux`, après pull de `a9cc66ec` (17 décembre 2026) :**
`git diff --check` réussit ; Ruff réussit sur les modules SQL/cellulaires et
les tests ciblés ; la suite de régression Scheduler/OpenRC/LocalProcess/budgets/
reçus/inventaire donne **93 passed** ; le test PostgreSQL live
`tests/context/test_love_postgresql_live_scheduler_execution_0287.py`
donne **1 passed** avec `AUTODOC_RUN_POSTGRESQL_INTEGRATION=1`. Cette
validation couvre l'inventaire en lecture seule, y compris son inclusion
pendant un lancement réel et son exclusion après le commit terminal. Elle ne
valide pas encore une récupération après crash.

Le service OpenRC conserve une seule instance : il vérifie le PID et son
appartenance à la feuille `scheduler`, refuse un second Scheduler actif, et,
lorsqu'aucune ancienne instance valide n'existe, vide l'arbre cgroup réservé
puis le recrée avant le lancement Python. Le Scheduler vérifie ensuite sa
propre appartenance ; LocalProcess vérifie le placement de ses processus. Ces
mécanismes sont des garde-fous de cycle de vie à l'échelle du service. Ils ne
produisent pas encore de reçu provider durable associé à chaque tentative SQL
et ne suffisent donc pas, seuls, à autoriser la récupération d'une ligne
`RUNNING`. Aucun identifiant de session supplémentaire, table de sessions,
heartbeat, cgroup par tentative ou gestionnaire de processus parallèle n'est
justifié à ce stade.

### Incrément du lecteur de commande READY — 17 décembre 2026

Le binding READY dispose maintenant d'un port de lecture de commande distinct
du store d'intake synchrone. L'opération `scheduler.command.get` réutilise le
composant PostgreSQL existant et son transport `CELL_MESSAGE` ; le client
cellulaire reconstitue la commande typée et vérifie à nouveau son digest. Le
binding accepte le résultat asynchrone du client sans recevoir le store DB-API.
Les lectures autonomes et les rejeux du store command ferment leur transaction
en mode `auto_commit`, tandis que le claim composé conserve un seul commit
après ses lectures internes.

Code, tests de codec/transport/transaction et règle r16-r66 mis à jour.
**Validation sur `bareaux`, après pull jusqu'au commit `424c7ef7` (17 décembre
2026) :** Ruff passe sur les huit fichiers ciblés (`All checks passed!`) et
les sept fichiers pytest ciblés donnent **44 passed**. Cette validation couvre
le codec/digest de commande, le transport cellulaire, les frontières de
transaction et le binding READY. Elle ne démontre ni l'admission métier ni
l'exécution d'une tâche READY dans le runtime installé.

Cet incrément ne fournit pas encore `GitHubResearchLoveReadyTaskAdmissionReader`
ni les quatre providers métier. L'audit confirme qu'aucun plan d'admission
`candidate + plan` n'est persisté avant le lancement : le planner reste pur
et le commit de lancement crée atomiquement la réservation, la charge de
budget et l'état RUNNING. Il ne faut donc pas prétendre relire un plan durable
inexistant, ni contourner ce manque par une nouvelle table. La frontière
admission → lancement doit être corrigée dans le pipeline Scheduler existant
avant la composition installée complète.

### Audit des sources d'admission READY — 17 décembre 2026

L'audit du chemin r16-r30/r16-r65 confirme que le planner d'admission est
purement fonctionnel et que le runner transactionnel exige son
`SchedulerTaskAdmissionCandidate` et son `SchedulerTaskAdmissionPlan` avant
d'appeler `SchedulerTaskLaunchPreparationService.apply_async()`. Le cycle
canonique choisit une tâche READY par le graphe, puis délègue au runner ; il ne
construit pas de candidat et n'appelle pas `SchedulerTaskAdmissionPlanner`.
Le reader r16-r66 ne fait que relire une admission déjà décidée.

**Incrément — photographie SQL des entrées d'admission READY :**
le composant PostgreSQL existant expose maintenant
`scheduler.task.admission.inputs.read` sur `CELL_MESSAGE`, via
`PostgreSqlCellClient.load_task_admission_inputs()`. Le contrat immuable
`SchedulerTaskAdmissionSqlSnapshot` relit, pour une commande claimée par le
Scheduler demandeur, les plafonds d'étapes/visites/durée, leur consommation
persistée, l'horodatage de claim/démarrage et l'inventaire réel
`scheduler_resource_inventory` (maximum 256 entrées). La lecture est
descriptive : elle ne crée aucun état de budget ni réservation et n'applique
aucune admission. Elle réutilise la connexion et le composant PostgreSQL
existants, sans nouvelle table ni connexion. Les tests ajoutés couvrent la
lecture avant/après lancement, le contrôle du propriétaire Scheduler, le
budget zéro visite, le bornage et le transport cellulaire ; leur validation
locale reste à exécuter après pull.

Cette photographie ferme le manque de lecture du budget global et de capacité
réelle, mais **ne suffit pas à construire le candidat**. Les sources présentes
ne suffisent toujours pas à assembler honnêtement ce candidat :

- La tâche SQL fournit `max_attempts`, `initial_priority`, `created_at` et
  son état ; la photographie SQL fournit les plafonds/consommations globales.
  La durée/limite propre à une tentative n'est pas résolue depuis le handler.
- Les dix handlers Love déclarent des références `timeout-policy:`,
  `retry-policy:` et `resource-profile:` dans `HandlerExecutionPolicy`,
  mais ce descripteur ne contient pas les valeurs de timeout, de backoff ou
  d'exigences de ressources, et aucun résolveur concret n'est injecté dans la
  composition installée.
- `scheduler_resource_inventory` est une autorité de capacité réelle ; elle
  ne donne pas les exigences `resource_ref/amount/exclusive` d'un profil.
- La politique d'équité doit aussi être explicite. `ResearchPortfolioPolicy`
  ne remplace pas cette politique : elle produit un ajustement probabiliste
  borné pour une candidature déjà construite.

Les valeurs de `tests/kernel/test_scheduler_task_admission_0287_r16_r30.py`
(timeout de 600 s, backoff 10/2/120, vieillissement 900 s/2 points et profils
CPU/PostgreSQL) sont des fixtures de test, pas une configuration installée.
Les reprendre comme valeurs par défaut ferait admettre des tâches selon une
politique qui n'a jamais été autorisée. La règle r16-r30 exige au contraire le
profil résolu depuis le descripteur du handler et des politiques explicites,
sans registre global implicite.

La prochaine tranche doit donc définir la source autoritative des valeurs
timeout/retry/équité et des exigences de profil dans les contrats/descripteurs
existants ou dans la configuration Scheduler déjà prévue, puis construire le
candidat et appeler le planner dans le cycle canonique existant. La photographie
SQL devient une entrée de ce fournisseur, pas une décision. Elle ne doit ni
ajouter un registre de profils parallèle, ni créer une table candidate/plan
artificielle, ni déduire les ressources de la charge physique seule, ni utiliser
les valeurs fixtures des tests comme valeurs runtime.

**Frontières effectivement déclarées par les dix handlers Love :** elles sont
toutes `in_process` (les deux handlers spécialistes précisent explicitement
cette valeur ; les autres utilisent la valeur par défaut du contrat). Les
protocoles de preuve `local_process` et `remote_service` ne sont donc pas
exercés par ce pipeline et doivent rester fail-closed tant qu'ils ne sont pas
implémentés. Cela ne clôt pas la récupération `in_process` : le nettoyage
OpenRC/cgroups peut établir la disparition du processus propriétaire après
redémarrage, mais aucune décision SQL CAS ne réconcilie encore les tentatives
`RUNNING` et leurs réservations.

### Audit du raccord ControlProxy génération-aware — 17 décembre 2026

La lecture du code et des règles confirme le chemin réellement exécuté :

`SCHEDULER_ROUTE_REQUEST` → `ControlProxySchedulerRouteRequestHandler` →
`controlproxy_scheduler_adapter` → `scheduler_route_adapter` →
`prepare_route_for_scheduler` → pump/materialisateur historique →
`RouteLease`. Le handler moderne `ControlProxyRouteRuntimeHandler` et
`RouteRuntimeManager` ne sont pas appelés par cet adaptateur.

Le chemin moderne est déjà implémenté et testé comme tranche isolée :
`RoutePrepareDecision` + enveloppe de dispatch → génération candidate →
activation → drainage → fermeture → nettoyage. Le scénario live-path
`test_controlproxy_route_runtime_live_path.py` pilote cependant lui-même les
transitions ; il ne valide pas leur raccordement au handshake Scheduler ni au
contrat de transfert historique.

Les deux états ne sont pas interchangeables :

- `RouteLease` porte l'identité du titulaire, la portée, le TTL et l'état
  vérifiés par `RouteMemfdBinding` avec les credentials du pair Unix.
- `RouteRuntimeManager` porte l'identité de génération et les consommateurs
  qui bloquent la fermeture. `RouteGenerationMemfdConsumer` ferme ses
  descripteurs dupliqués avant de libérer la référence de génération.

Un balayage des modules de production confirme toutefois que
`RouteGenerationMemfdConsumer` n'a aucun point d'instanciation hors de sa
définition (ses usages sont dans ses tests). De même, `RouteMemfdBinding`
n'est raccordé à aucun chemin Scheduler de production trouvé dans l'arbre.
Le consommateur moderne est donc encore une primitive isolée, pas un transfert
réellement intégré au runtime installé. Il possède des `MemfdDataBlock`
locaux ; le transfert SCM_RIGHTS remet des descripteurs dans un autre processus,
qui doit acquérir et libérer lui-même la référence de génération. Aucun
raccordement de ce cycle de vie distant n'existe actuellement.

La correspondance entre le lease actif et une génération précise n'est pas
encore garantie par le chemin Scheduler courant. L'adaptateur actuel calcule
déjà un dimensionnement `RoutePrepareDecision` pour le manifeste, mais délègue
ensuite au handshake historique ; il ne matérialise pas/active pas la génération
via le manager. L'adaptateur moderne ne peut donc pas simplement remplacer
l'ancien : ce serait perdre le contrôle d'accès/TTL utilisé par
`RouteMemfdBinding`. Il faut raccorder le lease existant à la génération
exacte, et faire respecter ce lien pendant le drainage et la fermeture, sans
perdre les références de consommateurs.

Les règles 0102, 0104, 0109 et r16-r43 imposent de réutiliser le handler,
l'adaptateur et le manager existants, sans second bus, handler, manager ou
orchestrateur. Aucune modification runtime n'est faite sur la base de cet audit :
il manque encore un invariant vérifiable entre lease, génération et références
de consommateurs. La prochaine modification doit l'établir dans les chemins
existants et couvrir le handshake, le transfert autorisé, le rejeu, la rotation
g1→g2, le drainage avec consommateur actif et le refus de fermeture prématurée.


### Précision du raccord génération/lease/SCM_RIGHTS — 17 décembre 2026

L'inspection des matérialisateurs avait confirmé un risque concret de
coexistence : le pump historique et le matérialisateur génération-aware
utilisent tous deux `runtime_root/routes/<route_id>@gN/ring.bin`. Le pump
appelait `materialize_active_route()` avec `replace=True`, ce qui pouvait
réinitialiser le fichier utilisé par une génération déjà matérialisée. Le
correctif de ce point passe maintenant `replace=False` depuis le pump. En cas
de réutilisation, `create_mmap_route_from_decision()` vérifie les dimensions
et l'identité de la décision conservée dans le status existant ; sinon il ferme
le mapping et échoue sans modifier le ring. En cas de correspondance, il
conserve aussi le `status.json` existant au lieu de réécrire celui de la
génération. Le test
`test_controlproxy_pump_refuses_to_replace_existing_ring_with_new_dimensions`
conserve une trame dans le ring et vérifie qu'elle reste lisible après ce refus.

Cette protection supprime l'écrasement destructif par le pump, mais elle ne
fusionne pas les deux chemins : le pump historique n'alloue toujours pas de
génération, ne consulte pas la table du manager et n'opère pas la rotation. Le
verrou de génération ne protège pas non plus une projection d'état actif que
le pump historique écrit séparément. Les deux chemins ne doivent donc toujours
pas être invoqués comme s'ils formaient un réconciliateur unique.

Le pump courant n'est pas encore génération-aware : lorsqu'il reconstruit une
décision depuis le manifeste désiré, `route_prepare_decision_from_manifest()`
utilise la génération 1 par défaut ; le plan `create` passe par le
matérialisateur historique et le plan `update` est explicitement ignoré.
La rotation g1→g2 n'est donc pas opérée par le chemin Scheduler actuellement
installé. Le raccord doit faire de la table de générations et du matérialisateur
verrouillé l'unique autorité de création/réutilisation du ring, puis maintenir
la projection d'état actif attendue par le handshake existant. Il ne faut ni
créer un second ring, ni laisser `replace=True` écraser une génération déjà
matérialisée.

La vérification du binding révèle également un invariant manquant. Le lease
historique porte déjà un `route_handle` tel que `route@gN`, et
`RouteMemfdBinding` compare ce handle, le `lease_id`, le titulaire, la portée,
l'état actif, le TTL et les credentials `SO_PEERCRED`. En revanche, il ne
relit pas la table `generation_state.json` et ne vérifie pas que le handle du
lease désigne toujours la génération active autorisée. Un lease valide dans sa
propre machine d'état peut donc ne pas être cohérent avec l'état courant du
gestionnaire de générations.

La machine `RouteLease` reste aujourd'hui un seul fichier
`active/routes/<route_id>/lease.json` par route, avec le cycle
`not_leased → leased → active → draining → closed`. Elle ne représente pas
deux leases de génération simultanés : pendant une rotation, g1 doit pouvoir
rester en drainage avec ses consommateurs tandis que g2 devient la génération
active. Il faut définir cette correspondance et le rejeu dans le contrat de
lease existant avant d'activer la rotation ; écraser le lease g1 ou autoriser
`closed → active` ne serait pas une solution sûre.

Le dépôt possède déjà un réconciliateur RouteProxy distinct :
`build_routeproxy_plan()` compare les manifestes ControlFS désirés et actifs
et produit un plan `create/delete/update/noop/error`. Le pump
`tick_controlproxy()` consomme ce plan. Dans son implémentation actuelle, il
matérialise les seules actions `create` via `materialize_active_route()` ;
les actions `update` et `delete` sont explicitement différées. Ce
réconciliateur est donc bien présent et appelé, mais il reste un planificateur
dry-run des manifestes ; il ne fait pas la réconciliation de la table des
générations, des leases ni des consommateurs du `RouteRuntimeManager`.

Le memfd est par ailleurs déjà câblé dans le transport cellulaire
**intra-processus**. `EventBus.publish(data_blocks=...)` valide les
`DataHandle`, duplique les descripteurs pour chaque destinataire inscrit et
conserve les livraisons en attente. `acquire_data_blocks()` les remet à
`CellMessageMemfdConsumer`, qui fournit au composant ses propres références.
`ComponentProxyBase` crée et détient les blocs, attache ses accès cellulaires,
retient les blocs binaires reçus après décodage de l'enveloppe JSON et les
libère explicitement ou à l'arrêt. Le chemin `Scheduler.emit()` conserve
également les duplications au travers de `PriorityQueue.get_with_data()` et
du dispatch avant leur fermeture. Les tests
`test_component_request_reply_uses_scheduler_and_memfd_in_both_directions`,
`test_component_proxy_retains_received_binary_memfd_until_explicit_release`
et `test_priority_queue_preserves_memfd_attachments_with_event` couvrent
ces raccords. Il ne faut donc pas requalifier le memfd cellulaire local de
primitive isolée.

Cette intégration locale reste distincte de SCM_RIGHTS. Le module
`memfd_fd_transport` fournit l'envoi/réception de descripteurs sur un socket
Unix `SOCK_SEQPACKET`, et `RouteMemfdBinding` ajoute la validation du pair
`SO_PEERCRED`, de l'identité du lease actif et de son TTL avant le transfert.
Les tests actuels vérifient le transport SCM_RIGHTS générique et la validation
du binding ; ils ne démontrent pas un point d'entrée de réception de production
qui raccorde ce transfert à la génération. `RouteGenerationMemfdConsumer`
est une primitive existante et testée de conservation d'une référence de
génération, mais son acquisition n'est pas appelée par le chemin EventBus
local ni par le raccord Scheduler ControlProxy actuellement observé. La
lacune porte donc sur la composition interprocessus
lease/génération/consommateur, pas sur le câblage memfd local.

### Incrément — réception SCM_RIGHTS liée à une génération — 17 décembre 2026

Le wrapper de route `route_memfd_binding.py` relie maintenant la réception
SCM_RIGHTS au cycle de vie génération-aware, sans modifier le transport bas
niveau ni copier les octets :

- `RouteMemfdBinding` porte la génération attendue, le `RouteRuntimeManager`
  et l'identité unique du consommateur (une référence active par identifiant).
  Le handle doit être exactement `<route_id>@gN`.
- `validate_route_memfd_binding()` vérifie, en plus du lease actif, de son
  identité, de son TTL et du pair `SO_PEERCRED`, que la table du manager désigne
  encore cette génération et ce handle comme actifs et que son `task_id`
  correspond à celui du lease.
- `recv_route_memfd_fds()` reçoit les descripteurs, revalide ensuite le
  snapshot de lease fourni (notamment son TTL), le pair Unix et la génération
  relue dans la table du manager. La réception peut attendre et le TTL expirer
  entre-temps. Il acquiert ensuite `RouteGenerationMemfdConsumer` sous le
  verrou de génération et ferme la livraison temporaire. Le helper ne recharge
  pas lui-même `lease.json` : l'appelant doit lui fournir un lease lu depuis
  ControlFS juste avant l'appel. Le consommateur retourné conserve ses propres
  duplicatas et sa référence logique jusqu'à `close()`.
- Si la revalidation échoue ou si le drainage gagne la course avant
  l'acquisition, la livraison reçue est fermée et aucun descripteur n'est
  retourné à l'appelant. Une génération ne peut pas être fermée tant que sa
  référence de consommateur subsiste.

Les tests ciblés ajoutés couvrent l'identité de génération et de tâche, le
refus d'une génération en drainage, l'état/TTL du lease, le pair Unix, le
maintien d'une référence pendant le drainage, la fermeture des FD en cas de
course avec le drainage et la revalidation négative après réception. Cette
intégration concerne le wrapper route-bound ; le transport
générique `recv_memfd_fds()` continue de retourner son `MemfdFdDelivery`.
La règle `tests/rules/test_route_memfd_generation_binding_rule.py` verrouille
l'identité de génération, l'acquisition/libération de la référence et les cas
de drainage/refus.

**Limite importante : ce raccord reste au niveau du protocole de réception.**
Le chemin Scheduler installé demeure
`SCHEDULER_ROUTE_REQUEST` → adaptateur historique → pump historique →
`ActiveRouteMaterializer` → `RouteLease`. Il ne construit pas encore ce
`RouteMemfdBinding`, n'appelle pas le handler génération-aware et ne passe pas
par `RouteRuntimeManager`. Le `RouteLease` persiste toujours un seul lease par
route ; il ne sait pas encore conserver simultanément le lease de g1 pendant
que g2 devient actif. La rotation g1→g2 et la réconciliation pump/manager ne
sont donc pas intégrées au parcours Scheduler/OpenRC. Aucun endpoint/worker
SCM_RIGHTS n'est raccordé à cette composition non plus.

**Ordre de raccordement restant, sans nouveau Scheduler, bus, handler,
adaptateur ou manager :**

1. Faire converger le pump et l'adaptateur Scheduler vers le matérialisateur
   génération-aware unique, protégé par le verrou déjà fourni. Le pump ne doit
   plus pouvoir réinitialiser un ring existant avec `replace=True`.
2. Définir le contrat de lease par génération et son rejeu, afin de conserver
   les références de g1 pendant l'activation puis le drainage de g2. Le binding
   Unix vérifie désormais la génération active, mais le stockage historique
   d'un lease par route n'est pas encore adapté à cette rotation.
3. Raccorder le wrapper de réception à un véritable point d'entrée/worker si la
   frontière interprocessus est retenue dans la composition installée ; le
   cycle acquiert et libère déjà la référence au niveau du helper.
4. Couvrir le parcours réel `SCHEDULER_ROUTE_REQUEST` de bout en bout :
   refus d'autorisation, matérialisation, lease, transfert autorisé, mauvais
   pair, expiration/incohérence, rejeu, rotation, consommateur actif pendant le
   drainage, libération, fermeture et nettoyage.

**Validation sur `bareaux` après pull de `5ea36d1` (17 décembre 2026) :**
`git diff --check` réussit ; Ruff réussit sur les sept modules/tests de cette
tranche ; les treize suites ciblées donnent **109 passed** en 1,01 s. Cette
validation confirme le binding SCM_RIGHTS generation-aware, la revalidation
après réception, la rétention de référence pendant le drainage, la fermeture
des FD en cas de refus et le refus non destructif du pump sur ring incompatible.
Elle ne démontre pas encore le branchement du wrapper à un worker installé, ni
la composition Scheduler/OpenRC et la rotation complète.

### Reliquats bloquants

1. **Composition et admission des tâches READY.** Le binding
   `GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider` ne choisit pas
   de tâche et ne décide pas d'admission : il attend ces décisions du Scheduler,
   puis relit la commande et l'admission. Le lecteur concret
   `GitHubResearchLoveReadyTaskAdmissionReader` et la fabrique des quatre
   providers métier ne sont pas fournis dans le dépôt. La clé
   `[github_research_love_service] [[factories]] execution_components` de
   `components.ini [github_research_love_service][factories][execution_components]` reste vide ; aucune variable d'environnement ne doit
   se substituer à cette configuration centrale. Le paquet Love persisté depuis
   l'Issue humaine ne vaut donc pas encore tâche admise et exécutée. Il faut
   fournir les implémentations typées à partir des autorités SQL existantes,
   sans reconstituer un plan à partir de champs incomplets et sans créer de
   routeur parallèle.

2. **Preuve de fermeture des providers externes.** Le contrat exige maintenant
   une preuve durable pour les frontières `local_process` et
   `remote_service`. Le reçu SQL la conserve, mais le dépôt ne fournit pas
   encore un protocole complet de preuve/réconciliation après crash pour ces
   providers. La fermeture bornée du groupe de processus LocalProcess pendant
   que son propriétaire fonctionne n'est pas une preuve de disparition après
   crash de Scheduler. Aucun résultat de commande, timeout ou code de retour
   isolé ne doit libérer une réservation sans preuve adaptée.

3. **Récupération des tentatives orphelines.** Après commit du lancement, un
   crash peut laisser une tentative et une tâche en `RUNNING`. Le cycle reprend
   actuellement les tâches `READY` ; aucune opération ne réconcilie une
   tentative orpheline, ne produit son reçu provider et ne décide
   transactionnellement de la reprise/annulation avec ses budgets et réservations.
   Cette récupération doit être définie par frontière d'exécution et validée
   par tests de crash ; pas de relance aveugle.

4. **Raccordement des routes ControlProxy — générations et fin de vie.**
   `build_autonomous_scheduler()` lie le slot
   `SCHEDULER_ROUTE_REQUEST` au `ControlProxySchedulerRouteRequestHandler`.
   Son adaptateur transmet la décision de sizing autorisée à l'unique
   `RouteRuntimeManager`. Le switch g1→g2 place l'ancienne génération en
   drainage et la nouvelle en actif sous le verrou de génération partagé ;
   les leases réutilisent le contrat `RouteLease` avec un fichier par
   génération sous `generations/gN/lease.json`.

   La libération du dernier consommateur est maintenant reliée à la fin de vie :
   `RouteGenerationMemfdConsumer.close()` ferme ses FD puis libère la référence.
   `RouteRuntimeManager` ferme alors le lease drainé, marque la génération
   `closed` et nettoie le répertoire runtime. Si l'ancienne génération n'a
   aucun consommateur, le switch la ferme immédiatement. Les requêtes suivantes
   réconcilient également les générations `draining` ou `closed` après une
   interruption, y compris un lease resté en retard.

   Les rotations successives et les replays concurrents sont durcis dans la
   tranche de validation dédiée : les replays identiques convergent vers la
   même génération/lease, les demandes différentes sont refusées lorsqu'une
   candidate est en attente, et les consommateurs des générations g1/g2 sont
   libérés indépendamment après g2 puis g3.

   **Reprise ControlFS — première tranche implémentée :** la table
   `generation_state.json` est le point de commit durable ; les fichiers
   `generations/gN/status.json` sont réparés depuis cette table sous le verrou
   existant avant une nouvelle requête Scheduler. Une allocation candidate
   interrompue avant le commit peut être nettoyée puis reconstruite uniquement
   pour le prochain numéro non enregistré ; les artefacts sans table canonique
   et les chemins ambigus échouent fermés.

   **Reprise après perte du ring tmpfs — première tranche implémentée :**
   `RouteGenerationMemfdConsumer` associe maintenant une référence de
   consommateur au boot ID, au PID et au `starttime` de
   `/proc/<pid>/stat`. Le `RouteRuntimeManager` ne retire que les références
   dont la disparition est démontrée par le noyau ; une entrée procfs absente
   doit également produire `ESRCH` via `kill(pid, 0)`, sinon la référence
   reste conservée. Les références historiques sans identité et les états
   inconnus restent également conservés. Le rejeu exact
   d'une génération dont le ring manque échoue toujours fermé. Une nouvelle
   requête Scheduler distincte peut allouer `gN+1` uniquement après
   réconciliation de toutes les références et preuve de disparition des
   détenteurs. Le drainage/fermeture de l'ancienne génération reste exécuté
   par le manager existant.

   **Reste à fermer :** tests de crash exhaustifs entre les écritures de table,
   lease et nettoyage ; raccordement du consommateur memfd au vrai parcours de
   données et de la réception `SCM_RIGHTS` à un endpoint/worker
   interprocessus ; puis validation opérationnelle complète Scheduler/OpenRC.
   Cette preuve de processus route ne clôt pas les reçus providers ni la
   récupération transactionnelle des tentatives Scheduler `RUNNING`.

5. **Validation installée.** Le script OpenRC root-owned et l'arbre cgroups
   dédié sont dans le dépôt, mais ne sont pas encore déployés et vérifiés sur
   `bareaux`. Il reste à démontrer le placement réel du Scheduler, le placement
   d'un enfant LocalProcess, son arrêt et le nettoyage du sous-arbre. Les
   readbacks GitHub réels de `server_context` et `copilot_orientation`
   restent également des preuves opérationnelles requises.

### État actualisé du point 5 — 18 décembre 2026

Le raccord ControlProxy décrit dans les audits historiques ci-dessus a depuis
été réalisé dans le code courant. Le chemin de production est désormais :

`SCHEDULER_ROUTE_REQUEST` → `ControlProxySchedulerRouteRequestHandler` →
`runtime.controlproxy_scheduler_adapter` → `RouteRuntimeManager` →
table canonique de générations et leases propres à chaque génération.

L'adaptateur courant ne passe plus par `scheduler_route_adapter`,
`prepare_route_for_scheduler()` ni `tick_controlproxy()`. Le pump historique
reste disponible pour compatibilité et diagnostics historiques ; il n'est pas
le chemin d'exécution du Scheduler B. Les mises à jour de capacité passent par
une candidate et une rotation de génération, jamais par un redimensionnement
du ring actif. Les suppressions et la fermeture suivent le drainage, les
références consommateurs et le lease de la génération concernée.

La tranche ControlProxy couvre maintenant les rotations successives,
les replays concurrents, les leases par génération, la libération du dernier
consommateur, la preuve Linux de fin de vie des consommateurs, le remplacement
contrôlé après perte du tmpfs, la reprise initiale des écritures ControlFS
interrompues et le refus fermé lorsqu'un ring commis manque. Le pump historique
0084 a ensuite été rendu strictement non-mutateur dans `ba1d3a19`, avec
alignement de sa règle dans `de4864de` : il ne crée plus de ring, ne projette
plus de statut actif, n'émet plus de lease et ne publie plus de bus fichier.
Les mutations restent sur le chemin Scheduler autorisé et le
`RouteRuntimeManager` unique.

**Validation locale rapportée par l'opérateur :** le commit `5c6db837` a
passé `git diff --check`, Ruff et 164 tests ciblés le 18 décembre. Les
commits ultérieurs `ba1d3a19` et `de4864de` modifient le pump, ses tests et
ses règles ; leur validation Ruff/pytest est encore à effectuer après pull.
Aucune validation par cette suite ciblée ne démontre à elle seule le
déploiement OpenRC ou la réception SCM_RIGHTS dans un endpoint réel.

### Readbacks GitHub réels — 16 décembre 2026

Les deux publications GitExchange v2 ont maintenant des preuves distantes
consultables dans `newicody/projects` :

- l'Issue source `#89` est ouverte ;
- l'Issue de réponse `#94` est ouverte et le endpoint GitHub
  `/repos/newicody/projects/issues/94/parent` renvoie bien l'Issue `#89` ;
- l'artefact `server_context` est présent dans
  `autodoc/exchanges/issues/89/cycles/1/sources/89/server-context.json`,
  publié par le commit
  `45f21b807cbf1f0fee8b5fc1e9edbdbcbfefacc8` ;
- l'artefact `copilot_orientation` est présent dans
  `autodoc/exchanges/issues/89/cycles/1/sources/89/copilot-orientation.json`,
  publié par le commit
  `944846e7385f02c36de32cdcd6e3c60ac74fbfe4`.

Ces lectures confirment les deux objets publiés et la filiation parent/enfant.
Elles ne démontrent pas encore la relecture exacte du champ ProjectV2 après
mutation, ni le parcours d'intake/admission/exécution installé. Le critère de
readback GitHub est donc **partiellement satisfait**, pas clôturé globalement.

**État restant pour le point 5 :**

1. **Admission READY et fabrique installée.** Le Scheduler B doit construire
   le candidat et le plan depuis les entrées SQL et les providers métier
   réellement installés, puis exécuter les handlers admis. La photographie SQL
   seule ne vaut pas admission.

   L'opération cellulaire `scheduler.task.admission.inputs.read` fournit
   maintenant les budgets durables de commande, leur consommation, le claim
   Scheduler et l'inventaire de ressources borné. Elle demeure read-only.
   **Configuration applicative centralisée :** l'état courant utilise exactement
cinq fichiers ConfigObj (`components.ini`, `love_installed_runtime.ini`,
`scheduler.ini`, `language_models.ini`, `paths.ini`), chargés par `main()` Python
via `load_application_configuration()` puis transmis dans `ApplicationConfiguration`.
Les laboratoires, les composants GitHub, ProjectV2, Git Exchange, Copilot,
observabilité et le service Love secondaire sont dans `components.ini` ; les
paramètres du runtime Love installé sont dans `love_installed_runtime.ini` ;
les chemins sont dans `paths.ini`.
Les composants ne relisent aucun INI. OpenRC ne lit aucun INI. Le seul fichier
de dépendances est `requirements.txt` à la racine. Le mot de passe PostgreSQL
est vide dans le dépôt et les secrets externes ne sont jamais copiés dans les INI.

   Le moteur `SchedulerResourceEngine` est maintenant
   appelé par le planner d'admission : il vérifie les exigences déclarées face
   à l'inventaire réel, sans score prédictif et sans inventer de capacité.
   Le backoff initial suit 2, 4, 8, 16 secondes puis croît jusqu'au plafond
   configuré ; `max_attempts` reste celui de chaque budget durable de tâche.

   **Remontée d'informations déjà disponible :** le sink d'observation du
   runtime tamponne les notices de cycle de vie des handlers, publie les
   `CELL_MESSAGE` d'observation sur l'EventBus existant et projette les
   observations temporelles dans PostgreSQL après le commit métier. Cette voie
   reste observation-only ; elle ne décide ni l'admission ni la reprise. La
   prochaine intégration doit la conserver et y raccorder les issues du cycle
   sans créer un second canal.

   **Reste à raccorder :** la fabrique installée doit consommer ces politiques,
   construire le lecteur concret d'admission READY et composer les providers
   métier déjà existants avec le runner transactionnel dans le runtime possédé
   par OpenRC. La photographie SQL reste read-only et ne vaut pas admission.
   Les descripteurs `HandlerExecutionPolicy` portent encore des références
   `timeout-policy:`, `retry-policy:` et `resource-profile:` ; leurs valeurs
   doivent être résolues explicitement par la configuration runtime. Aucune
   fixture de test n'est promue en politique de production.
2. **Preuve durable de fermeture provider.** La preuve d'incarnation
   `in_process` est maintenant raccordée dans le code : le reçu SQL de
   lancement conserve boot ID, PID et `starttime`, le scan les retourne sans
   SELECT supplémentaire et le binding vérifie la disparition de l'ancienne
   incarnation avec la primitive Linux partagée. Les identités historiques
   absentes restent `unknown` ; aucune identité n'est déduite du PID courant.
   Cette tranche doit encore passer Ruff/pytest après pull.

   Les dix handlers du pipeline Love déclarent actuellement `in_process`.
   Les frontières `local_process` et `remote_service` ne doivent pas être
   activées ni récupérées par hypothèse tant qu'un handler réellement installé
   ne les utilise pas. Le groupe de processus LocalProcess et un service
   distant exigent toujours une preuve durable propre à leur propriétaire,
   reliée à la tentative avant la libération SQL.
3. **Récupération transactionnelle RUNNING.** Réconcilier chaque tentative
   avec la preuve de disparition de son provider, puis décider sous l'autorité
   du Scheduler de la clôture, de la reprise ou de l'annulation, sans double
   exécution ni libération prématurée des réservations.
4. **Transport interprocessus de route.** Raccorder le wrapper
   `recv_route_memfd_fds()` et l'acquisition/libération de la référence de
   génération à un endpoint/worker déjà prévu par la composition, si un
   transfert interprocessus est effectivement utilisé. Les primitives
   `SCM_RIGHTS/SO_PEERCRED` et leurs tests ne prouvent pas à elles seules ce
   parcours installé.
5. **Validation installée.** Déployer et vérifier sur `bareaux` le processus
   Scheduler OpenRC, son placement cgroups v2, un enfant LocalProcess, son
   arrêt et la preuve `populated=0`. Exécuter également les readbacks GitHub
   réels requis par le parcours. La procédure exacte est consignée dans
   `doc/history/architecture/POINT5_OPENRC_CGROUP_VERIFICATION_0287.md`.
   L'audit `tools/audit_local_process_cgroup_v2.py` est strictement
   read-only et doit être lancé comme `eric`, avec le PID du Scheduler passé
   par `--pid` ; un lancement en root échoue volontairement.

Aucun de ces reliquats ne justifie un nouveau Scheduler, bus, worker manager,
registre, queue ou cgroup par tentative. Le travail doit réutiliser les
autorités SQL, OpenRC, LocalProcess, Scheduler B et le RouteRuntimeManager
existants. Le point 5 reste **ouvert** jusqu'à validation de tous ces critères.

### Conditions de clôture du point 5

Le point 5 ne sera déclaré terminé qu'après : (a) une fabrique installée non
vide qui réhydrate une tâche READY déjà admise et exécute les handlers via
Scheduler B ; (b) des reçus providers durables et réconciliables pour chaque
frontière réellement utilisée ; (c) une récupération testée des tentatives
orphelines sans double exécution ni libération prématurée ; (d) un seul chemin
ControlProxy raccordé au cycle de générations et à ses consommateurs ; (e) les
tests Ruff/pytest ciblés, le test PostgreSQL live, les readbacks GitHub et la
validation OpenRC/cgroups sur la machine. Aucune seconde queue, aucun second
Scheduler, EventBus, Registry ou manager ne doit être introduit pour atteindre
ces critères.

## Correction du pump historique — propriété unique des routes (18 décembre 2026)

L'audit initial du pump 0084 est désormais historique. Le parcours de
production de SCHEDULER_ROUTE_REQUEST passe par
ControlProxySchedulerRouteRequestHandler, controlproxy_scheduler_adapter
et l'unique RouteRuntimeManager. Le pump observe le plan RouteProxy et
diffère create/update/delete ; il ne crée plus de ring, n'écrit plus de
projection active, n'émet plus de lease et n'ajoute plus de bus fichier.
Les générations, leases par génération, consommateurs, drainage et
nettoyage restent dans le cycle du manager existant.

La perte d'un ring tmpfs est également traitée par identité de processus :
les références enregistrées avec boot ID, PID et starttime ne sont retirées
qu'après preuve noyau de disparition. Les références historiques ou les
preuves ambiguës restent conservées. Une nouvelle requête distincte ne peut
allouer gN+1 qu'après réconciliation complète ; le rejeu exact de l'ancienne
génération reste fail-closed.

Ce correctif ferme l'incohérence de propriété entre le pump historique et le
chemin Scheduler. Il ne clôt pas encore le raccord SCM_RIGHTS à un processus
consommateur réellement installé, ni l'admission READY, la récupération des
tentatives Scheduler RUNNING, ou les preuves opérationnelles OpenRC/GitHub.

### Décision d'architecture — transport des routes (18 décembre 2026)

L'audit du chemin courant confirme que l'EventBus du Scheduler B transporte
les `CELL_MESSAGE` locaux et leurs références `DataHandle`, tandis que
`MemfdDataBlock` fournit les octets et que l'EventBus gère les duplications
locales de descripteurs. L'EventBus est local au processus. Les primitives
`SCM_RIGHTS`/`SO_PEERCRED` et `route_memfd_binding` existent, mais aucun
endpoint worker intégré ne prouve encore le transfert interprocessus complet.

Le plan de contrôle reste constitué du handler Scheduler, de
`controlproxy_scheduler_adapter`, de l'unique `RouteRuntimeManager`, de la
table de générations, des leases, des références consommateurs, du verrou et
du cycle activation/drainage/fermeture. Il doit rester distinct du transport.

Le relevé du 18 décembre décrivait encore un couplage entre la table de
générations et `ring.bin`. La tranche publiée le 19 décembre l'a supprimé pour
les nouvelles générations : le commit de table ne crée plus de ring, les
champs mmap sont lus de façon rétrocompatible, le replay ne requiert plus leur
présence et les nouveaux manifestes utilisent `eventbus.memfd`. Les API mmap
historiques restent disponibles, sans être considérées comme le transport
cellulaire canonique. Le point 5 reste ouvert, car aucun endpoint/worker
interprocessus raccordé n'a encore démontré la réception SCM_RIGHTS de bout
en bout. Aucun second bus, Scheduler, daemon, manager ou worker service ne
sera ajouté.


### Audit d'usage du ring mmap — 18 décembre 2026

L'audit des modules runtime a identifié deux familles indépendantes : (1) les API historiques `MmapFixedSlotRoute` et `route_write_notify_drain` qui écrivent/lisent des `RouteMessage` dans un anneau mmap avec notification eventfd ; (2) le transport cellulaire Scheduler fondé sur EventBus/`CELL_MESSAGE` et `DataHandle`/`MemfdDataBlock`. Le binding memfd de génération valide une lease et un pair Unix, puis transfère les blocs ; il n'utilise pas le ring.

Le relevé du 18 décembre avait identifié le dernier couplage de production :
`RouteGenerationTable` créait `ring.bin`, persistait `ring_path` et
`mmap_status_path`, puis le replay Scheduler exigeait les fichiers. Cette
situation a été corrigée dans la tranche du 19 décembre. Les nouvelles
générations ne créent aucun ring ; les anciennes tables restent lisibles ; les
nouvelles réponses laissent les chemins mmap à `null`. Les manifestes
historiques `mmap.fixed_slot` équivalents sont mis à niveau vers
`eventbus.memfd`. Les APIs ring/eventfd historiques restent en place tant
que leurs consommateurs hors Scheduler ne sont pas exhaustivement vérifiés.

**Reste pour l'étape 05 :** intégrer un véritable endpoint/worker à une frontière
de processus déjà justifiée, raccorder la réception SCM_RIGHTS au binding de
génération et prouver l'acquisition/libération des références dans ce processus.
Le drainage, le lease, la table et l'autorité du Scheduler B restent inchangés.
Aucun deuxième bus, Scheduler, daemon, manager ou service n'est autorisé.


## Point d'entrée et journaux Cell Lens — 18 décembre 2026

Le point d'entrée Python `src/main.py` délègue maintenant au runner OpenRC du
Scheduler B (`tools/run_autonomous_scheduler_openrc_0289.py`). Il ne démarre
plus le `kernel.Launcher` historique et ne lit plus
`MISSIPY_CELL_LENS_JOURNAL`. Le Scheduler B reste l'unique autorité et
conserve son EventBus propre.

Les deux journaux Cell Lens — snapshots de cellules et événements de transport
— sont désormais configurés explicitement dans `config/paths.ini`. Le runner
résout leurs chemins relatifs depuis `repository_root` et les transmet au
pont passif ; celui-ci n'invente plus de nom de fichier secondaire par défaut.
La validation locale Ruff/pytest de cette tranche reste à réaliser après
récupération du commit par l'opérateur.


### Chemins ProjectV2 de dispatch — 18 décembre 2026

Les outils de dispatch 0275 utilisent désormais obligatoirement les chemins
déclarés dans `paths.ini` pour le répertoire des change sets, l'état durable,
le rapport du dispatcher et le rapport du runner one-shot. Les chemins relatifs
sont résolus depuis `repository_root`. Les valeurs de repli `.var/...` ont
été retirées de ces deux points d'entrée ; le chemin du rapport du runner est
distinct du rapport d'exécution du dispatcher.


### Détection locale des changements ProjectV2 — 18 décembre 2026

Le détecteur 0272 reçoit maintenant ses répertoires de snapshots et de change
sets ainsi que son rapport depuis `paths.ini`. Les chemins sont résolus depuis
`repository_root` ; les arguments CLI restent des substitutions explicites
pour les tests et les opérations ponctuelles. Le runner 0275 transmet également
son éventuel `--config-root` à cette étape.


### Synchronisation des groupes d'artefacts — 18 décembre 2026

Le synchroniseur dual 0281 ne définit plus d'outil de synchronisation ni de
répertoire de rapports par défaut dans le code. Il reprend `sync_tool` et
`dataset_root` dans `paths.ini`, et utilise le chemin explicite
`dual_sync_report_root` pour les rapports de groupes ; les chemins relatifs
sont résolus depuis `repository_root`.


Le point d'entrée de synchronisation 0167 résout aussi le `dataset_root`
relatif depuis `repository_root` avant de construire le contrat de dataset ;
son résultat ne dépend donc plus du répertoire courant du processus.


### Configuration PostgreSQL, Git Exchange et bootstrap OpenRC — 18 décembre 2026

Ce paragraphe du 18 décembre est un relevé historique, antérieur à la correction
du 19 décembre : le runtime Love installé est maintenant chargé depuis
`config/love_installed_runtime.ini`, Git Exchange est dans
`config/components.ini` et les chemins des modèles, journaux et répertoires
restent dans `config/paths.ini`. Le fichier Love fait partie du chargement
central à cinq INI.

Le fichier `contrib/openrc/conf.d/autodoc` reste limité au bootstrap système
nécessaire avant le démarrage Python : identité du service, checkout,
interpréteur, répertoire PID/runtime, service PostgreSQL et cgroup. Les chemins
Cell Lens ne sont plus des paramètres OpenRC : ils sont chargés depuis
`paths.ini`. Les identifiants Git Exchange ProjectV2 sont lus par Python dans
`components.ini`, non exportés par OpenRC.

Le mot de passe PostgreSQL livré dans le dépôt est vide. Le code courant ne
déclare pas encore de mécanisme de résolution d'un secret PostgreSQL externe ;
ce raccord reste à traiter avant de prétendre à un déploiement authentifié
avec un mot de passe non vide.


L'outil d'audit cgroup v2 lit maintenant `scheduler_cgroup_path` et
`proc_mount_point` depuis `paths.ini` ; il n'utilise plus
`AUTODOC_CGROUP_PATH` comme configuration applicative. Le chemin `/proc`
est une valeur de configuration du point de montage noyau et reste distinct
des répertoires d'état Autodoc.


### Audit des résolutions de chemins runtime — 18 décembre 2026

L'audit des points d'entrée GitHub et Scheduler a supprimé plusieurs dépendances
implicites au répertoire courant ou à la racine du dépôt utilisée au moment de
l'import. Les chemins relatifs du cycle de récupération d'artefacts, du
constructeur de configuration du scanner, du vérificateur Project Push Frame
et du snapshot ProjectV2 sont désormais ancrés à
`paths.repository_root`. Le processus enfant du cycle de récupération est
également lancé depuis cette racine, et les chemins de fixtures ProjectV2
suivent la même règle.

Le runner OpenRC du Scheduler construit le chemin de vérification
`/self/cgroup` depuis `paths.proc_mount_point`, au lieu de coder en dur
`/proc/self/cgroup`. La résolution de la racine et des journaux Cell Lens
utilise les mêmes fonctions dans le lanceur. Les chemins de bootstrap Python
(`src`, racine du dépôt et emplacement initial des cinq INI) restent
nécessairement déterminés avant le chargement de la configuration ; les chemins
du système OpenRC et les interfaces noyau restent séparés de la configuration
applicative.

Le runner de dispatch ProjectV2 lit également les chemins du snapshot, du
détecteur et du dispatcher depuis `paths.ini` au lieu de conserver les trois
emplacements dans son code.

Les tests couvrent maintenant une racine de dépôt temporaire distincte du
checkout afin de vérifier que les chemins relatifs ne retombent pas sur le
répertoire courant. Cette tranche reste à valider localement après récupération
du commit par l'opérateur.


Le synchroniseur historique 0167 ancre maintenant également son argument
`--artifact-dir` relatif à `paths.repository_root`. Le test d'intégration
lance volontairement le synchroniseur depuis le checkout avec un nom de
répertoire relatif qui n'existe que sous la racine configurée ; il vérifie ainsi
que le résultat ne dépend plus du répertoire courant.


Le chargeur commun des cinq INI ancre maintenant tout `config_root` relatif
à la racine du dépôt, avant d'ouvrir le moindre fichier. Ce choix couvre aussi
les appels qui fournissent explicitement `--config-root config` depuis un
autre répertoire ; il évite de reproduire ce bootstrap dans chaque application.

Le fetcher 0168 résout son dataset, son état, son staging, son script 0167 et
ses fixtures depuis `repository_root`, puis exécute le synchroniseur avec
cette racine comme répertoire courant. Le synchroniseur 0167 applique la même
règle à son argument `--artifact-dir` relatif. Le test d'intégration 0167
lance désormais le programme depuis le checkout avec un répertoire d'artefact
relatif qui n'existe que sous la racine temporaire configurée.

Les orchestrateurs du cycle Copilot, de publication Issue et de synchronisation
duale utilisent aussi `repository_root` pour leurs chemins et processus
enfants. Le rapport du dispatch ProjectV2 est placé sous cette racine et ses
trois exécutables (snapshot, détection et dispatch) proviennent de
`paths.ini`. Les tests associés emploient une racine temporaire indépendante
du checkout pour éviter de valider par accident le seul cas où le répertoire
courant coïncide avec la racine du dépôt.

### Configuration centrale du dataset GitHub 0167 — 18 décembre 2026

La configuration d'exécution du dataset GitHub 0167 ne repose plus sur
`config/github_artifact_server_fetch.example.ini`. Les paramètres fonctionnels
du fetch sont lus dans `config/components.ini`, section
`[github_artifact_server_fetch]`, et ses chemins dans
`config/paths.ini`, section `[[github_artifact_server_fetch]]`.
Le manifeste historique 0167 conserve la trace du fichier exemple livré à
l'origine ; il ne signifie pas que ce fichier doit être recréé ni chargé au
runtime. Les tests de présence portent désormais sur les deux fichiers INI
centraux et vérifient explicitement l'absence de configuration parallèle.

Le rapport 0165 conserve la structure du contrat JSON : le chemin fcron
canonique est `config.scan.fcron_table_path`, tandis que la cible éventuellement
remplacée par `--fcrontab-path` est rapportée séparément dans
`fcron.table_target`. Aucun alias de configuration aplati n'est ajouté au
rapport.

### Photographie ConfigObj du 18 décembre 2026 — historique supersédé

Le texte d'origine décrivait un état de migration intermédiaire à cinq INI,
avec un fichier monolithique `config/config.ini` et un mapping de composants
provisoire. Il ne décrit pas l'organisation actuelle. Depuis la correction du
19 décembre 2026, `components.ini` garde son nom et son rôle de configuration
des composants/laboratoires, et `love_installed_runtime.ini` est chargé
séparément depuis `config/`. La disposition courante comporte cinq fichiers :
`components.ini`, `love_installed_runtime.ini`, `scheduler.ini`,
`language_models.ini` et `paths.ini`.

Les exemples de `doc/examples/` et `pytest.ini` restent hors du chargement
applicatif. OpenRC ne lit aucun INI ; le bootstrap Python charge les cinq
fichiers avant la composition du Scheduler B.

### Régression d'import E5 — correction

La politique E5 par défaut est un contrat déclaratif sans chemin de modèle.
La validation de `model_dir` intervient uniquement lors de la construction
effective de la configuration du pipeline. Importer `inference` ou un
adaptateur LLM ne déclenche donc pas la validation d'un modèle E5 local ;
le point d'entrée CLI reste responsable du chargement de `paths.ini` et
exige toujours un chemin explicite avant exécution.


### Migration des consommateurs — état intermédiaire supersédé

La révision intermédiaire du 19 décembre avait renommé le mapping de composants
en `config.ini` et décrit quatre fichiers. Cette migration a été annulée dans
la correction de séparation publiée ensuite : `components.ini` reste le fichier
des composants et des laboratoires, et `love_installed_runtime.ini` a été
déplacé dans `config/`. Les consommateurs de configuration sont alignés sur
les deux mappings distincts de `ApplicationConfiguration`.

Les validateurs documentaires des phases 0241–0244 conservent leur lecture
ConfigObj de l'exemple historique sous `doc/examples/`. Ils ne participent pas
au démarrage du Scheduler B.

### Revalidation complémentaire ConfigObj — photographie historique supersédée

Cette revalidation avait été exécutée après la migration intermédiaire à
quatre INI et indiquait `config.ini` comme source des composants. Elle ne
décrit plus le dépôt courant. La correction de séparation publiée ensuite
conserve `components.ini` pour les composants/laboratoires et place le runtime
Love installé dans `love_installed_runtime.ini`, chargé avec `scheduler.ini`,
`language_models.ini` et `paths.ini`.


### Corrections de régression des consommateurs Love — 19 décembre 2026

La passe locale de régression qui suit la migration intermédiaire a mis en
évidence un mauvais traitement de `evidence.refs` : le chargeur de la fabrique
Love le faisait passer par un helper scalaire et convertissait la liste
ConfigObj en une chaîne unique. Le parseur conserve maintenant les listes
ConfigObj, accepte aussi la forme textuelle délimitée, élimine les doublons
sans changer l'ordre et refuse l'absence de références. Un test supplémentaire
passe par `load_application_configuration()` et vérifie les références du
fichier réel.

Le publisher du livrable Love a été corrigé pour lire
`ApplicationConfiguration.components`, et non l'attribut historique
`.config`. Le runner closed-loop échoue explicitement si la fabrique runtime
n'est pas configurée et valide les overrides ProjectV2 comme entiers positifs,
y compris le cas où l'opérateur fournit explicitement zéro. Les fixtures
associées utilisent désormais la structure `.components`.

La composition secondaire conserve volontairement
`github_research_love_service.factories.execution_components` vide tant que
les providers réels ne sont pas raccordés. Aucun fallback factice n'est ajouté.
Le mot de passe PostgreSQL versionné reste vide. Ces changements sont poussés
sur la branche. Après récupération de `f47abcf3`, la suite ciblée a
réussi avec **76 passed**. Ruff a ensuite détecté deux imports à réorganiser (`I001`) et deux
shebangs associés à des outils encore en mode Git `100644` (`EXE001`). Les
deux outils CLI sont maintenant enregistrés en mode `100755`. Le publisher
charge `ApplicationConfiguration` depuis `main()`, comme le runner voisin,
ce qui isole cet import du bloc d'import supérieur signalé par Ruff. Cette
dernière correction doit encore être validée par Ruff et pytest après pull.

Le contrôle Ruff suivant a montré que l'import localisé dans `main()` ne suffisait pas :
le bloc d'import du publisher reste nécessairement placé après l'ajout dynamique de
`src/` à `sys.path`. L'exception `I001` est donc explicitement limitée à ce bloc,
sans désactiver les autres contrôles Ruff. Cette annotation doit être confirmée
par la relance locale.

### Régression résiduelle détectée dans le publisher Copilot — 19 décembre 2026

La reprise ciblée des consommateurs après migration a retrouvé un accès oublié à
`ApplicationConfiguration.config` dans
`tools/publish_readable_copilot_advisory_v2_0287.py`. Le publisher utilisait
encore ce champ historique pour lire les autorisations ProjectV2 et le cycle de
publication. Il lit maintenant `.components`, et son diagnostic cite
`config.ini`. Une règle statique interdit le retour à l'ancien attribut.
La validation locale Ruff/pytest de ce correctif reste à effectuer après pull.

### Réparation des contrôles du publisher Copilot — 19 décembre 2026

La validation locale du publisher Copilot a révélé deux contrôles obsolètes :
une annotation Ruff `noqa: E402` désormais inutilisée et une règle statique
qui recherchait trois anciennes variables d'environnement d'autorisation.
Le publisher applique en réalité trois autorisations déclarées dans
`components.ini`, chacune combinée à son option CLI explicite. L'annotation
inutile a été retirée et la règle vérifie maintenant les trois clés de
configuration ainsi que les trois options CLI. Le contrôle de digest combiné
et la vérification de readback restent exigés. La nouvelle validation locale
Ruff/pytest est à effectuer après récupération de ces commits.

### Raccord scheduler.ini à la composition Love — 19 décembre 2026

La composition Love secondaire lisait encore l'ancien attribut
`ApplicationConfiguration.config` pour retrouver ses fabriques et ses
paramètres d'observabilité. Ces lectures utilisent maintenant
`ApplicationConfiguration.components`. La fabrique configurée accepte
`scheduler_settings`, conformément au runner. Le contrat transmet les
paramètres de `scheduler.ini` au cycle Love borné et à l'horloge du
Scheduler B déjà construit ; l'exécution effective du cycle reste toutefois
bloquée tant que `factories.execution_components` est vide.

Les valeurs `poll_interval_seconds` et `max_task_steps` ont été retirées
du groupe service de `components.ini` pour supprimer leur duplication.
Les identifiants de service et `startup_yield_limit` restent des paramètres
propres à ce service dans `components.ini`. Aucun second Scheduler n'est construit. Le chemin relatif
Cell Lens du composeur secondaire est résolu via `paths.repository_root`,
ancré au parent du `config_root` chargé, avec un test sur une racine temporaire.

La tranche n'active pas encore les politiques retry/fairness, le plafond
`max_admissions_per_cycle` ni l'inventaire de ressources sur le dispatch
générique EventBus. Ces paramètres restent identifiés comme chargés/validés,
non appliqués. La fabrique Love `execution_components` reste vide et le
parcours complet demeure bloqué tant que les providers réels ne sont pas
configurés.

### Migration des fabriques aval Love vers les mappings séparés — 19 décembre 2026

L'audit des consommateurs a retrouvé quatre fabriques aval qui lisaient encore
`ApplicationConfiguration.config` : `durable_ports`,
`durable_components`, `execution_components` et
`transactional_step_runner`. Elles lisent maintenant
`ApplicationConfiguration.components`. Les fixtures et règles de test
correspondantes ont été alignées sur les cinq fichiers ConfigObj.

Les diagnostics de la fondation PostgreSQL/Qdrant et du binding PostgreSQL
désignent maintenant `config/love_installed_runtime.ini`. Les diagnostics
GitHub et composants désignent `config/components.ini`.
La clé `execution_components` reste vide volontairement ; le composeur
échoue fermé et le parcours Love complet ne doit pas être déclaré opérationnel.

La passe a couvert les fabriques et modules Love/Scheduler sélectionnés. Elle
n'est pas un scan exhaustif des 317 modules de `src/context`, des outils et
des tests ; l'audit de tous les lecteurs résiduels continue.

### Publisher Issue Copilot — migration finale de la garde de publication — 19 décembre 2026

Le publisher direct de commentaire Issue lisait encore
`ApplicationConfiguration.config`. Il utilise maintenant
`ApplicationConfiguration.components`. Les deux autorisations de
publication restent désactivées dans la configuration versionnée et doivent
être activées dans une configuration locale dédiée ; leur utilisation exige
également les options CLI explicites `--allow-remote-mutation` et
`--allow-issue-publication`. Le test reproduit ce parcours sur une copie
temporaire des cinq INI et vérifie le refus sans les options CLI.

### Verrouillage de l'identité et audit des politiques Scheduler — 19 décembre 2026

L'identité configurée du Scheduler est maintenant cohérente avec l'architecture
réellement livrée. Une constante unique `CANONICAL_SCHEDULER_REF` vaut
`scheduler:main` ; le parseur de `scheduler.ini` rejette toute autre identité,
le chargeur central refuse une divergence avec
`love_installed_runtime.ini [love_installed_runtime][scheduler].scheduler_ref`, et le
noyau réutilise cette constante pour ses états cellulaires/provenances.

Le traçage de `scheduler.ini` confirme que `poll_interval_seconds` pilote
l'horloge du Scheduler B. `max_task_steps` borne le cycle durable Love via
`SchedulerCanonicalCycleBound`, mais ce parcours reste bloqué par
`factories.execution_components` vide et ne borne pas le dispatch EventBus.
Les politiques `retry`, `fairness`, `max_admissions_per_cycle` et
`resources` ne sont pas encore appliquées au cycle de tâches actif. Point de
vigilance bloquant pour retry : le graphe promeut actuellement `RETRY_WAIT`
dès que les dépendances sont satisfaites, sans échéance `retry_not_before`
persistée dans `SchedulerTask`. Le backoff configuré n'est donc pas garanti ;
le raccord doit enregistrer l'échéance en SQL et retarder la promotion jusqu'à
son expiration avant d'activer `factories.execution_components`.

Le module `SchedulerTaskAdmissionPlanner` reste un planificateur pur : il exige
des candidats enrichis de budgets et profils de ressources, un inventaire
courant, puis renvoie des décisions sans les persister ni les appliquer. Le
cycle durable Love utilise une continuation distincte et ne l'appelle pas.
L'intégration doit donc fournir une lecture SQL cohérente des tâches/budgets,
un inventaire issu des composants propriétaires, puis appliquer décisions et
réservations dans les transactions SQL existantes avant le step runner. Ne pas
confondre ce mécanisme d'admission des tâches métier avec l'admission des
événements du dispatch EventBus ; ne pas créer de Scheduler, queue ou bus
supplémentaire.

Les tests de verrouillage de l'identité et le contrôle de régression Ruff/pytest
restent à exécuter localement après récupération des commits.

### Audit complémentaire des chemins `paths.ini` — 19 décembre 2026

Le runner de récupération des pièces jointes résout maintenant les chemins
relatifs depuis `paths.repository_root` au lieu du parent de `config_root`.
Le test 0171 configure une racine de dépôt distincte du dossier des INI et
vérifie l'écriture du dataset sous cette racine. L'aide du runner reflète
également les cinq INI runtime.

Les clés racines `config_root`, `state_root` et `logs_root` ont été retirées
de `paths.ini` parce qu'aucun consommateur ne les utilisait : le bootstrap
choisit lui-même son dossier, `log_file` est le chemin effectif du journal,
et les outils possèdent des chemins d'état concrets. La matrice précise que
`copilot_executable` est utilisé par les trois runners Copilot et que les
chemins Cell Lens de démonstration sont consommés par les outils de démo,
hors du runner OpenRC canonique.

### Nettoyage ciblé de `components.ini` et barrières GitHub — 19 décembre 2026

Les champs non consommés `github_artifact_server_fetch.project.owner`,
`project.number` et `artifact_source.trigger_source`, ainsi que `project.kind`
dans Project Push Frame et ProjectV2 Query-only, ont été retirés. Les loaders
de fetch et Project Push Frame n'ignorent plus les valeurs de sécurité : ils
exigent les invariants read-only et refusent les autorisations de mutation ou
d'écriture si elles sont activées. Les booléens mal formés sont également
rejetés et ne sont jamais interprétés comme `false`. Le fetch expose désormais explicitement
`allow_workflow_dispatch=false` dans son rapport.

`pipeline.copilot_opinion_policy` est raccordé au modèle Project Push Frame,
sérialisé puis validé comme `advisory_only`. Le loader ProjectV2 Query-only
réutilise ces contrôles communs tout en conservant ses propres barrières
query-only. Les tests de régression couvrent les inversions de chaque garde
et le refus d'une politique Copilot autoritative.

### Source unique des paramètres E5 — 19 décembre 2026

`language_models.ini` est maintenant l'unique source des caractéristiques
d'inférence E5 : périphérique, dimension, préfixes query/passage, tokenizer,
pooling, normalisation et contrat de distance. Le groupe `[openvino]` et
`embedding.dimension` ont été retirés de `love_installed_runtime.ini` ; ce dernier conserve
uniquement l'identité du backend et la référence du modèle catalogue.
Le chargeur central sélectionne cette entrée et la transmet au runtime manuel ;
un test vérifie l'absence des doublons ainsi que la propagation de la valeur
du catalogue. Les valeurs par défaut conservées dans le helper manuel ne
forment pas un second bootstrap.

### Derniers alignements de l'audit des consommateurs — 19 décembre 2026

La fixture de `test_run_github_actions_artifact_scan_once_live_0272.py`
utilisait encore `SimpleNamespace.config` ; elle expose maintenant
`components`, conformément au runner et à ApplicationConfiguration.
La matrice des chemins a également été corrigée : `config_root`,
`state_root` et `logs_root` ne sont plus présents dans `paths.ini`, tandis
que les chemins Cell Lens de démonstration sont identifiés comme consommés
par les outils locaux, hors du cycle OpenRC.

### Application des limites des pièces jointes — 19 décembre 2026

Les paramètres `github_artifact_server_fetch.attachments` de `components.ini` pilotent maintenant
le parcours réel : `allowed_kinds` filtre les références avant téléchargement
et les éléments de la file de conversion ; `max_attachment_bytes` est vérifié
avant extraction ZIP, copie du dataset et lecture des références.
`conversion.skip_already_processed` contrôle le saut des artefacts déjà
synchronisés dans le runner 0168 ; sa désactivation autorise une resynchronisation
sans dupliquer la clé d'état. `queue_after_complete_sync` reste imposé à `true`.

Les loaders rejettent les booléens mal formés, les types inconnus et les
plafonds nuls/négatifs. Les tests 0167/0168 utilisent la configuration centrale
`components.ini` et les quatre autres fichiers ConfigObj actifs ; ils ne
dépendent plus du nom intermédiaire `components.ini`.
Le runner de références 0171 vérifie également `safety.allowed_repositories` contre le dépôt du manifeste avant d'écrire ou de télécharger des pièces jointes.

### Sécurisation du transport des pièces jointes — 19 décembre 2026

Le runner 0171 limite désormais les téléchargements réseau à HTTPS et à
une liste explicite d'hôtes de pièces jointes GitHub. Le bearer issu de
`token_env` est envoyé uniquement à `github.com` sur un chemin
d'attachement reconnu ; il n'est pas envoyé aux hôtes CDN ou S3.
Chaque redirection est revalidée ; les credentials ne sont conservés
que vers une URL du même origin `github.com` dont le chemin reste un chemin
d'attachement reconnu. Les en-têtes d'authentification, d'authentification
proxy et les cookies sont retirés vers toute autre destination, y compris une
page `github.com` ordinaire ou un CDN. Une redirection vers un hôte non
autorisé est refusée. Les URL
les chemins `file://` de manifeste ne sont jamais ouverts directement :
sans fixture, ce schéma est refusé (ou le réseau reste désactivé) ; avec
`--attachment-fixture-root`, seul le basename est résolu sous ce répertoire
explicite.

Les tests couvrent les URL initiales non autorisées, les redirections
interdites, l'absence de bearer vers le CDN, son retrait avant le stockage
S3 et le refus des chemins de fichier locaux fournis par un manifeste. Un test
réel de récupération d'une pièce jointe privée reste à effectuer sur le compte
GitHub autorisé ; la suite locale vérifie le contrat de sécurité sans dépendre
du réseau GitHub.

### Réduction de la transmission d'environnement GitHub — 19 décembre 2026

L'audit des processus enfants a confirmé que les runners Scheduler, cycle
GitHub et GitExchange examinés utilisent des whitelists explicites. Une
exception persistait dans `fetch_git_exchange_artifact.py` : les recherches
de chemins utilisaient le mapping limité, mais les lectures de blobs
transmettaient `os.environ` directement. Les deux modes d'artefacts
(historiques et `server_context` v2) réutilisent maintenant le même
environnement minimal. Les tests injectent un secret sans rapport avec GitHub
et vérifient qu'il n'est pas transmis.

Cette passe ne certifie pas encore tous les appels de sous-processus du dépôt ;
l'audit global des héritages implicites reste une vérification distincte.

### Garde explicite du preview Love — 19 décembre 2026

Le chemin `run_love_actions_closed_loop_0287.py` valide désormais
`allow_remote_mutation`, `allow_issue_publication` et
`allow_project_projection` comme trois invariants explicites `false`, avec
parsing booléen strict. Une activation ou une valeur mal formée fait échouer
la préparation avant acquisition des providers. Le chemin reste preview-only ;
aucune mutation distante n'est rendue configurable par ces clés.

### Clarification des autorisations backend Love — 19 décembre 2026

`qdrant_point_write_allowed`, `qdrant_search_allowed` et
`service_policy_decision_id` sont chargés avec validation stricte (booléens réels et référence `policy:`)
dans `InstalledRuntimeFactorySettings` et transmis aux fabriques de composition,
mais le provider manuel et le cœur
versionnés n'appliquent pas ces champs comme barrières d'opération. Ils ne
doivent pas être présentés comme des permissions actives tant qu'un consommateur
Qdrant concret et des tests d'autorisation/dénégation ne sont pas raccordés.


### Raccordement des runners E5/Qdrant 0261–0262 — 19 décembre 2026

Les runners ponctuels E5 0261 et Qdrant 0262 chargent maintenant la
configuration applicative centrale. Le modèle et le périphérique E5 viennent
respectivement de `paths.ini` et de l'entrée choisie dans
`language_models.ini`. Les valeurs par défaut Qdrant (endpoint, timeout,
port gRPC, nom de variable secrète, alias et dimension) viennent des paramètres
validés de `config.ini` ; les options CLI explicites restent des
overrides opérateur. La clé API elle-même demeure dans l'environnement.

Le runner 0262 utilise encore un contrat d'écriture mono-vecteur. Le profil
Qdrant installé déclare des vecteurs nommés dense/sparse : le runner refuse
donc par défaut l'alias/la collection physique de ce profil en mode live et
exige une collection mono-vecteur distincte explicitement choisie. Ce smoke
n'est pas la projection hybride canonique. Son store SQLite local reste un
outil de validation et ne remplace pas PostgreSQL.


### Extension du raccordement ConfigObj aux runners Qdrant/E5 — 19 décembre 2026

Les runners opérateur Qdrant/E5 identifiés par la chaîne de smoke sont désormais
alimentés par les réglages du runtime Python : outils 0261–0263, binding et
smoke fermé 0283, smokes vectoriels 0140/0141/0143, runner d'artefacts 0147 et
recall historique 0161. Les collections de smoke restent dédiées ; seules les
valeurs de connexion et les paramètres fonctionnels partagés (endpoint,
timeout, port gRPC, dimension, profil E5) viennent des INI.

Les runners mono-vecteur 0262/0263 refusent la collection alias/physique
configurée lorsqu'elle déclare `named_vectors_enabled`. Les outils 0283
conservent la cible legacy allow-listée `autodoc_context_embeddings` comme
défaut ; ils refusent toute collection physique/alias hybride explicitement
sélectionnée en mode live. Aucun de ces outils ne constitue une prise en charge
du stockage hybride dense/sparse. La projection hybride canonique doit garder
son propre contrat et sa vérification de schéma.

Le nom de la variable API key est configurable ; le secret reste externe,
lu uniquement au moment de l'appel, sans être stocké ni journalisé dans les
INI/rapports. La matrice et l'audit de variables distinguent maintenant les
paramètres du runtime, les fixtures de smoke et les secrets.

L'audit complet de toutes les variables du dépôt reste ouvert : les changements
de cette tranche concernent les chaînes Qdrant/E5 identifiées et ne valent pas
preuve exhaustive des consommateurs PostgreSQL, Scheduler et composants
secondaires.


### Vérification PostgreSQL et paramètres Scheduler — 19 décembre 2026

L'outil d'installation du schéma PostgreSQL est maintenant raccordé au chargeur
central ConfigObj : `install_postgresql_schema_0287.py --config-root` obtient
les paramètres à partir de `ApplicationConfiguration.manual_runtime_settings`.
Un test d'injection valide le transfert sans ouvrir de connexion réelle.
Le démarrage du service continue d'utiliser un seul chargement central et
l'injection explicite du binding PostgreSQL. Les outils de diagnostic/historique
0245 et `introspect_postgresql_readonly.sh` restent hors du chemin runtime.

Point à ne pas masquer : `scheduler.ini` est entièrement parsé et validé,
mais seule la valeur `poll_interval_seconds` est actuellement transmise au
constructeur du Scheduler B vérifié. Les budgets d'étapes/admissions, retry,
fairness et options ressources restent des paramètres préparatoires jusqu'à
ce que le véritable chemin d'admission du Scheduler les consomme. La prochaine
tranche doit examiner ce chemin existant et ses appels avant tout changement ;
ne pas créer un moteur d'admission parallèle pour consommer artificiellement
ces options.


## Correction de la configuration centrale — 19 décembre 2026

Cette décision intermédiaire est supersédée : `components.ini` n'a pas été
supprimé ni renommé. Le runtime Love installé utilise désormais
`config/love_installed_runtime.ini`, séparé de la configuration des composants.
La correction effective et les cinq fichiers sont décrits dans la section
« Correction de la séparation des configurations » à la fin de cette roadmap.


### Incrément du 19 décembre 2026 — générations indépendantes du ring mmap

La table ControlProxy n'appelle plus le matérialisateur mmap. Une nouvelle
génération persiste son identité, son état, ses tailles de capacité, sa
provenance et le chemin canonique réservé au nettoyage des répertoires
historiques ; elle n'écrit ni `ring_path` ni `mmap_status_path`. Les anciennes
tables portant les deux chemins restent lisibles et leur nettoyage reste
possible après fermeture. Le replay valide les chemins déclarés sans exiger
que les fichiers mmap historiques existent.

Les manifestes des nouvelles routes déclarent `eventbus.memfd`. Les anciens
manifestes `mmap.fixed_slot` sont migrés seulement quand toutes les autres
déclarations correspondent exactement ; une divergence de tâche, scope,
identité ou capacité suit les contrôles existants. Les références de
consommateurs non vérifiées ne sont jamais supprimées : elles maintiennent
l'ancienne génération en drainage même si une génération suivante peut être
préparée et activée.

Ce changement clôt uniquement le découplage du ring dans le cycle de vie des
générations. Il ne livre pas encore le transport interprocessus. Le prochain
travail de l'étape 05 reste l'intégration d'un endpoint/worker réellement
utilisé et autorisé, la validation `SO_PEERCRED`, le transfert des descripteurs
par `SCM_RIGHTS` et la libération de la référence de génération par le
consommateur. Les APIs mmap historiques ne sont pas supprimées avant leur
inventaire complet.


## Correction de la séparation des configurations — 19 décembre 2026

La migration précédente avait renommé `components.ini` en `config.ini` et
avait laissé le runtime Love installé dans sa configuration séparée. Cette
décision était incorrecte. Le fichier `components.ini` est restauré avec les
déclarations des laboratoires et les sections des composants/services ; il
n'existe plus de `config.ini` à la racine de `config/`. Le fichier
`love_installed_runtime.ini` est déplacé dans `config/` et devient le
cinquième fichier ConfigObj chargé par le bootstrap central.

`ApplicationConfiguration.components` ne contient que les composants et
services de `components.ini`. Le nouveau mapping
`ApplicationConfiguration.love_installed_runtime` contient
`[love_installed_runtime]` du fichier dédié. Le chargeur sélectionne le
modèle dans `language_models.ini` via `model_ref`, transmet le mapping Love
et les chemins de `paths.ini` au chargeur manuel, puis construit la factory
Love avec les références de service provenant séparément de
`components.ini`. Les deux digests sont cohérents avec cette séparation :
`components_digest` porte sur `components.ini` et
`configuration_digest` agrège les cinq INI.

Le fichier versionné `config/love_installed_runtime.ini` reprend la structure
de configuration runtime déjà déclarée dans le dépôt. Le mot de passe
PostgreSQL et `api_key_env` restent vides dans cette version publique ;
aucune valeur secrète provenant d'une configuration locale ignorée par Git
n'est introduite dans le dépôt. Les valeurs privées éventuelles doivent être
maintenues localement avec les permissions adaptées.

La régression de Ruff signalée après le commit `61a348ca` était un import
`shutil` inutilisé dans le test de l'adaptateur ControlProxy ; il est retiré.
Les quatre échecs du handshake historique proviennent du fait que son pump
est désormais read-only : les tests préparent explicitement une route active
héritée avant d'appeler le handshake, sans réintroduire de matérialisation
dans le pump. Les deux échecs de règles statiques ont été alignés sur le
contrat metadata-only des générations et sur l'instanciation réelle du handler
ControlProxy par `partial()`.

Cette correction ne déclare pas les tests passants : la revalidation Ruff et
pytest sur `bareaux` reste requise après récupération du commit.


## Format racine du fichier runtime Love — 19 décembre 2026

Le fichier `config/love_installed_runtime.ini` conserve le format ConfigObj
historique à sections racines : `[provider]`, `[runtime]`,
`[manual_runtime]`, `[scheduler]`, `[sql]`, `[projection]`,
`[embedding]`, `[postgresql]`, `[qdrant]` et `[evidence]`. Le nom
`love_installed_runtime` désigne le fichier et le champ du contexte applicatif ;
il ne constitue pas une section enveloppe obligatoire du fichier INI.

Le chargeur central accepte aussi l'enveloppe
`[love_installed_runtime]` publiée dans la version transitoire, mais normalise
les deux formes vers le même mapping transmis au chargeur manuel et à la
factory. Cette compatibilité évite de casser les installations qui ont
conservé le fichier local à sections racines. Le mot de passe PostgreSQL et
les clés API locaux ne sont ni remplacés ni copiés dans Git.

La valeur locale `provider.factory` peut rester vide : la constante
`DEFAULT_INSTALLED_RUNTIME_PROVIDER` fournit alors le provider installé
canonique. Une valeur explicite éventuelle doit désigner ce même provider.

Le chemin par défaut des laboratoires est désormais
`config/components.ini`. Les générations de routes restent metadata-only :
leurs chemins `runtime_route_dir` sont des identifiants de nettoyage hérités,
mais aucune arborescence mmap n'est créée pour une nouvelle génération.


### Compatibilité des configurations runtime Love locales — 19 décembre 2026

Le bloc `[manual_runtime]` ne porte que l'identifiant de schéma déjà défini
par le code. Il est donc facultatif dans le fichier local historique :
l'absence de `manual_runtime.schema` sélectionne
`MANUAL_RUNTIME_CONFIGURATION_SCHEMA`. Une valeur explicite reste contrôlée
par le contrat de `ManualInstalledRuntimeSettings` et une valeur inconnue est
rejetée. Cette compatibilité permet de conserver la configuration installée
existante sans imposer une réécriture locale ni modifier ses paramètres
PostgreSQL/Qdrant.

### Normalisation des paramètres E5 hérités et génération ProjectV2 — 19 décembre 2026

Le chargeur central normalise désormais les anciennes installations qui
conservent `embedding.dimension` et/ou une section `[openvino]` dans
`love_installed_runtime.ini` : la clé `dimension` est retirée de la section
`embedding` et le groupe `openvino` est écarté du mapping runtime exposé.
Les caractéristiques effectives continuent de provenir exclusivement de
l'entrée sélectionnée dans `language_models.ini`. Le fichier local historique
peut donc être conservé sans réintroduire une seconde source de vérité E5.

Le générateur du rapport GitHub Actions recopie explicitement
`pipeline.copilot_opinion_policy` depuis la configuration ProjectV2
query-only dans la configuration générée. La valeur `advisory_only` reste
validée par le contrat 0165 ; elle ne peut pas être omise entre le chargement
central et la validation finale.

### Revalidation croisée des consommateurs des cinq INI — 19 décembre 2026

La relecture ciblée des points d'entrée et des modules consommateurs confirme
la séparation en cinq fichiers : `components.ini`,
`love_installed_runtime.ini`, `scheduler.ini`, `language_models.ini` et
`paths.ini`. Un commentaire du runner OpenRC qui parlait encore de quatre
fichiers a été corrigé.

L'effet des paramètres Scheduler reste différencié :
`poll_interval_seconds` pilote le tick du Scheduler B ;
`max_task_steps` est transmis au cycle borné Love secondaire, dont la
composition reste bloquée tant que `execution_components` est vide ;
`max_admissions_per_cycle`, retry, fairness et inventaire de ressources
restent validés ou accessibles à des API pures, sans raccordement au cycle
durable actif. Aucun planificateur ou bus parallèle n'est ajouté pour
consommer artificiellement ces options.

Le catalogue `language_models.ini` pilote le modèle sélectionné, le device,
la dimension et les préfixes transmis au runtime manuel. Les valeurs de
tokenizer, pooling, normalisation et distance Qdrant sont vérifiées comme
invariants du profil E5 actuellement implémenté ; elles ne sont pas des
options dynamiques du pipeline.

Enfin, l'audit des variables est aligné sur l'organisation actuelle des
chemins : `AUTODOC_STATE_DIR` reste un répertoire de bootstrap OpenRC, sans
clé générique `state_root` dans `paths.ini`. Les consommateurs Python
reçoivent les chemins concrets du journal et du Cell Lens. La revalidation
des sources secondaires reste ciblée et ne vaut pas une certification
exhaustive de chaque fichier historique du dépôt.

### Détail des chemins consommés après la revalidation croisée — 19 décembre 2026

Le contrôle des chemins confirme que les groupes `github_actions_artifact_scan`,
`github_actions_artifact_fetch_cycle`, `github_artifact_server_fetch`,
`github_project_push_frame`, `github_project_v2_query_only`,
`github_projects_workflow_dispatch`, `github_actions_artifact_copilot_cycle`
et les deux groupes de publication ready-run sont lus par les runners/outils
correspondants. Les chemins `cell_lens_demo_root` et `cell_lens_demo_journal`
sont consommés par les outils de démonstration locale, hors du runner OpenRC.
`repository_root`, `proc_mount_point`, `log_file`, les deux journaux Cell Lens,
les chemins cgroup et `controlfs_root` sont consommés dans la composition
canonique ; `python_executable` et `copilot_executable` servent aux sous-outils.
Aucun besoin démontré ne justifie de réintroduire `config_root`, `state_root`
ou `logs_root` dans `paths.ini`.

La priorité Scheduler reste le raccordement des politiques d'admission au
cycle de tâches SQL existant : admissions, retry/backoff, fairness et inventaire
ne sont pas actifs dans le cycle durable courant. Le composeur Love secondaire
reste bloqué par `execution_components` vide. Cette étape devra utiliser les
composants et décisions existants, sans dupliquer Scheduler, EventBus ou
mécanisme d'admission.

### Sémantique du champ enabled des laboratoires — 19 décembre 2026

Le champ `laboratories.*.enabled` de `components.ini` est une métadonnée
de déclaration, pas une commande de retrait du Registry : le builder
construit toujours les neuf composants attendus. Le composant expose
`enabled=false` et `availability=disabled` dans son contexte, mais aucun
garde d'admission des visites n'est lié à ce booléen, et les providers
d'exécution de laboratoire restent `not_configured`. Un test de régression
verrouille cette sémantique pour éviter de présenter le champ comme une
barrière opérationnelle qu'il ne constitue pas encore.


### Alignement des chemins ControlFS du Scheduler B — 19 décembre 2026

Le constructeur `build_autonomous_scheduler()` résout maintenant un
`paths.controlfs_root` relatif depuis `paths.repository_root`, comme le
runner OpenRC résout les chemins relatifs de journaux et de Cell Lens.
L'ancien ancrage sur `config_root.parent` fonctionnait uniquement lorsque
le dossier de configuration se trouvait directement sous la racine du dépôt.
Un test utilise des racines distinctes pour le dépôt et la configuration afin
de verrouiller le comportement. Les chemins ControlFS absolus restent
inchangés ; aucun nouveau paramètre ni fichier INI n'est introduit.


### Résolution des chemins du modèle OpenVINO — 19 décembre 2026

Le chargeur runtime manuel résout maintenant `paths.love_installed_runtime.openvino_model_dir`
et `openvino_model_xml` depuis `paths.repository_root` lorsqu'ils sont
relatifs. Les chemins absolus restent inchangés. Cette normalisation évite que
le readiness dépende du répertoire courant du processus OpenRC ou d'un outil
appelant. Un test charge les cinq INI depuis une copie temporaire, utilise des
chemins de modèle relatifs et vérifie leur résolution sur une racine de dépôt
distincte du répertoire de configuration.


### Audit du véritable raccordement d'admission READY — 19 décembre 2026

Le contrat READY accepte maintenant un lecteur d'admission synchrone ou
asynchrone. Cette évolution est nécessaire car
`PostgreSqlCellClient.load_task_admission_inputs()` passe par l'accès
cellulaire PostgreSQL et retourne un résultat asynchrone. Elle ne fournit pas
encore le lecteur concret ni ne rend le cycle opérationnel.

L'audit a corrigé une hypothèse du document historique r16-r66 : le plan
d'admission complet n'est pas déjà stocké en SQL avant le lancement. La
photographie SQL expose le budget de commande et l'inventaire ; la transaction
de lancement conserve le digest du plan, le budget consommé, la réservation et
la tentative. L'état `READY` correspond à la satisfaction des dépendances et
barrières, pas à une admission de ressources déjà acquise.

Le cycle durable courant promeut les tâches prêtes, sélectionne la première
selon sa priorité persistée, puis appelle le runner. Il n'appelle pas
`SchedulerTaskAdmissionPlanner`. Les dix handlers portent des références
timeout/retry propres et neuf profils de ressources distincts, mais
`scheduler.ini` ne résout aujourd'hui qu'une politique retry globale et ne
décrit ni les valeurs timeout par handler ni les exigences de ces profils. Le
modèle durable ne porte pas non plus `retry_not_before`.

La suite doit donc d'abord définir les politiques manquantes et l'échéance
persistée de retry, puis raccorder l'admission au cycle Scheduler B lui-même :
évaluer les tâches READY candidates, appliquer fairness et
`max_admissions_per_cycle`, et ne transmettre au runner qu'une décision
admise. La transaction PostgreSQL existante reste l'arbitre atomique du
lancement. Le détail des tables, contrats et étapes est consigné dans
[audit d'admission READY r16-r67](history/architecture/GITHUB_RESEARCH_LOVE_ADMISSION_REHYDRATION_AUDIT_R16_R67.md).

La fabrique `github_research_love_service.factories.execution_components`
reste vide volontairement jusqu'à ce que les providers réels des dix handlers
et le lecteur READY soient composés et testés. Aucun fallback factice ni
Scheduler/EventBus parallèle n'est introduit.


### Backoff retry durable du Scheduler — 19 décembre 2026

Le runtime de tâche conserve maintenant `retry_not_before` dans le modèle
`SchedulerTask` et dans la table PostgreSQL `scheduler_tasks`. L'exécuteur
calcule l'échéance avec la `SchedulerRetryPolicy` portée par le ticket de
lancement, seulement lorsqu'un échec est retryable et que le budget de
tentatives n'est pas épuisé.

La promotion de graphe utilise l'horodatage du cycle : une tâche
`RETRY_WAIT` reste bloquée avant son échéance et peut devenir `READY` à
l'égalité ou après, si ses dépendances et barrières sont satisfaites. La
promotion efface alors l'échéance. Le champ n'est ajouté au digest de tâche
que lorsqu'il est non vide, afin de préserver les digests historiques ; la
migration SQL ajoute la colonne avec une valeur vide par défaut. Le runtime
vérifie le schéma sans le migrer : une installation existante doit recevoir
`python tools/install_postgresql_schema_0287.py` une fois après le pull, avant
le redémarrage du service. Les anciens
`RETRY_WAIT` sans échéance historique gardent leur sémantique antérieure :
aucun délai ne peut être reconstruit rétroactivement.

Cette correction ferme le backoff, pas l'admission complète. Le planner
d'admission, le plafond `max_admissions_per_cycle`, le calcul fairness et
les résolutions des politiques timeout/profils ressources ne sont toujours
pas raccordés au cycle B. La fabrique `execution_components` reste vide.
Le détail du contrat et des tests est dans
[SCHEDULER_DURABLE_RETRY_BACKOFF_0287.md](history/architecture/SCHEDULER_DURABLE_RETRY_BACKOFF_0287.md).


La garde est également appliquée à la mutation `SchedulerTask.mark_ready()` :
une tâche ne peut pas être promue directement avant son échéance. Une lecture
de readiness sans horloge échoue lorsque le graphe contient une tâche retry
avec échéance ; le cycle de promotion transmet toujours son instant de décision.
Les anciens digests de readiness restent compatibles lorsque le backoff est
inactif.

### Inventaire des politiques d'admission des dix handlers — 19 décembre 2026

L'inventaire direct des dix descripteurs du bootstrap Love confirme dix
références timeout, dix références retry et neuf profils de ressources. Les
références retry et timeout sont spécifiques à chaque handler ; seul le
profil d'analyse spécialiste est partagé entre deux handlers.

La politique globale `retry-policy:initial-exponential` actuellement
chargée par `scheduler.ini` ne correspond à aucune de ces dix références.
Les neuf laboratoires de `components.ini` ne sont pas les neuf
`SchedulerResourceProfile` : leurs exigences de capacité
(`resource_ref`, quantité, exclusivité) ne sont pas décrites. Il manque
également les délais par tentative et la règle de charge du budget selon la
catégorie de tâche. La photographie PostgreSQL ne fournit que le budget de
commande et l'inventaire.

Le chargeur lit `max_admissions_per_cycle`, mais le cycle durable ne le
transmet pas au planner. La compatibilité sync/async du protocole READY ne
constitue pas encore le lecteur cellulaire PostgreSQL concret. La fabrique
`execution_components` demeure volontairement vide.

La suite commence par un schéma ConfigObj exhaustif des politiques et charges,
sans valeurs par défaut implicites. L'inventaire exact des dix handlers et
l'ordre de raccordement sont consignés dans
[l'audit de politique d'admission](history/architecture/GITHUB_RESEARCH_LOVE_ADMISSION_REHYDRATION_AUDIT_R16_R67.md).


### Admission Scheduler B — barrière de sécurité

La configuration `scheduler.ini` porte désormais
`[handler_admission][enabled] = false`. Le chargeur exige ce flag explicite
et refuse son activation tant que les politiques timeout/retry des handlers,
les exigences des profils de ressources, les charges de budget et le lecteur
READY cellulaire PostgreSQL ne sont pas tous résolus et composés. Cette
barrière empêche l'activation prématurée ; elle ne prétend pas raccorder
l'admission au cycle durable. La résolution exhaustive des contrats puis
l'intégration de `SchedulerTaskAdmissionPlanner` restent à réaliser.

### Manifeste vérifiable des politiques handler — 19 décembre 2026

Un manifeste d'audit lit maintenant directement les dix descripteurs
`SchedulerHandler` Love. Il vérifie les dix références handler, timeout et
retry, ainsi que les neuf profils de ressources attendus ; les deux handlers
spécialistes partagent uniquement leur profil de ressources. Les tests
protègent cette cardinalité et empêchent de substituer la politique retry
globale aux références propres aux handlers. Ce manifeste ne définit aucune
valeur runtime et ne lève pas la barrière `handler_admission.enabled = false`.
La résolution des paramètres, les charges de budget, le lecteur PostgreSQL
READY concret et le raccordement au cycle Scheduler B restent nécessaires.


### Résolution stricte des politiques d'admission handler — 19 décembre 2026

Le résolveur pur est maintenant alimenté par le chargeur ConfigObj central.
Les sous-sections imbriquées `handler_admission.handlers` et
`handler_admission.resource_profiles` sont validées ensemble, puis les dix
politiques et neuf profils typés sont exposés par
`SchedulerRuntimeSettings.handler_admission_policies`. Une configuration
partielle, une référence différente de celle d'un descripteur, un paramètre
absent ou un champ inconnu provoque un refus. Le profil des deux spécialistes
est résolu une seule fois et partagé.

Aucune valeur opérationnelle n'est ajoutée à `scheduler.ini` : les nombres
présents dans les tests sont synthétiques. Le verrou reste désactivé et
l'activation est toujours refusée, même si les politiques sont fournies, car
le lecteur READY PostgreSQL et la composition des providers ne sont pas
terminés. Le résolveur ne connecte pas le planner au cycle Scheduler B et ne
déclenche aucune admission.

### Lecteur READY cellulaire PostgreSQL — 20 décembre 2026

Le lecteur concret d'admission READY relit le budget de commande et
l'inventaire via `PostgreSqlCellClient`, résout le binding exact dans le
catalogue de dix handlers, vérifie les références des politiques résolues et
construit les budgets/candidat typés avant d'appeler le
`SchedulerTaskAdmissionPlanner` existant. Il compare le budget SQL au budget
signé dans la commande. Il ne possède aucune connexion, n'écrit aucune donnée
et ne retourne une admission au runner que pour un résultat `ADMITTED`.
La transaction PostgreSQL existante reste l'unique autorité de réservation.

Le lecteur n'est pas encore composé dans `execution_components`. Le cycle
durable doit d'abord savoir traiter les décisions `DEFERRED` et `REJECTED`
sans bloquer sur le premier READY, ordonner l'ensemble des candidats par
fairness, appliquer `max_admissions_per_cycle` au tick et transmettre au
runner le plan choisi. La configuration reste verrouillée à
`handler_admission.enabled = false` ; aucune valeur opérationnelle n'a été
inventée et aucune migration SQL n'est nécessaire.


### Arbitrage READY du Scheduler B — admission unitaire

Le cycle canonique arbitre désormais l'ensemble des tâches READY à travers le
SchedulerTaskAdmissionPlanner existant. Le lecteur cellulaire lit une seule
fois le budget de commande et l'inventaire PostgreSQL, reconstruit les
candidats à partir des descripteurs handler et des politiques ConfigObj, puis
calcule un plan fairness/budget/ressources avec max_admissions=1.

Le candidat admis et le plan exact sont transmis au runner transactionnel ;
aucun recalcul d'admission n'a lieu dans le runner. Une décision sans candidat
admissible laisse le tick au repos, sans erreur ni répétition immédiate. Après
un lancement, le cycle relit PostgreSQL et termine l'invocation.

max_admissions_per_cycle est explicitement limité à 1 par la configuration,
le chargeur et le contrat du cycle. L'évaluation de plusieurs candidats n'est
pas une admission groupée : il n'existe ni exécution parallèle ni réservation
collective. La transaction PostgreSQL existante reste l'autorité atomique.
La composition des dix providers de production et l'ouverture du verrou
handler_admission.enabled restent des étapes séparées et non accomplies par
cette tranche.


### Évolution ultérieure — statistiques pondérées des composants EventCell

Un chantier ultérieur pourra agréger les observations représentatives déjà
émises par les composants EventCell afin de construire une vision statistique
pondérée de leur fonctionnement : disponibilité observée, utilisation,
latence, fiabilité, capacité effectivement tenue et résultats des activités.
Cette fonction servira à comparer les composants sur des observations
qualifiées, avec leur fraîcheur et leur provenance ; une valeur inconnue ne
sera jamais assimilée à zéro.

Ce moteur statistique n'est pas le moteur d'admission du Scheduler et ne
remplace ni EventBus, ni Scheduler B, ni les autorités de ressources. Il sera
étudié et implémenté ultérieurement comme capacité dédiée de statistiques des
composants EventCell, en réutilisant les contrats d'observation existants.
Aucune dépendance d'arbre pondéré, aucun nouveau stockage et aucune décision
automatique ne sont introduits dans la tranche actuelle.

### Réduction des accès PostgreSQL du chemin opérationnel Scheduler

Le graphe de tâches, ses états courants, les échéances de retry et les données
de travail nécessaires au cycle peuvent être conservés dans l'état mémoire du
Scheduler pendant la vie du processus. PostgreSQL reste l'autorité durable :
les changements significatifs et les décisions qui consomment un budget ou
réservent une ressource doivent toujours être validés transactionnellement.
La mémoire est un état opérationnel réhydratable, pas une seconde autorité.

Les huit premières réductions SQL sont livrées. La neuvième est en cours :
le chemin générique de scan, de réconciliation typée et de commit atomique
est raccordé, mais les preuves durables des providers réellement utilisés
(OpenRC/LocalProcess et service distant) restent à produire. La mesure
exhaustive des appels cellulaires et des SELECT par tick et par transition
constitue ensuite le dixième point.

Chaque point commence par tracer les appels cellulaires et les SELECT
effectivement exécutés. Une lecture ne sera regroupée ou supprimée que si son
besoin de cohérence est couvert par la même photographie ou par une transaction
existante. Les budgets, réservations, mutations concurrentes et changements
d'état durables restent revalidés dans PostgreSQL. Aucun second client SQL,
worker, connexion injectée dans les handlers, cache parallèle, nouvelle table
ou migration par défaut n'est introduit.

### Huitième réduction — clôture et libération groupée des ressources

La clôture du handler vérifie la réservation, ses exigences et l'inventaire des
ressources dans une seule lecture par jointures externes, quel que soit le
nombre de ressources réservées. Les contrôles de présence, d'état actif, de
quantité et de version restent explicites. Les UPDATE conditionnels de chaque
inventaire et le passage de la réservation à `released` restent dans la
transaction terminale unique ; aucun contrôle concurrent ni aucune preuve de
fermeture ne sont remplacés par la lecture groupée. Le test multi-ressources
vérifie un SELECT unique pour cette phase.

### Première réduction livrée — lectures groupées du graphe

Le store de continuation ne relit plus les dépendances, références de contexte
et preuves séparément pour chaque tâche. Il charge chaque famille de relations
en une requête groupée, de même que les membres des barrières et les règles des
portes de branche. Le résumé des transactions de promotion, lancement et
clôture est obtenu par une seule lecture agrégée. Le nombre de SELECT ne croît
donc plus avec le nombre de tâches, barrières ou portes : au plus neuf lectures
pour reconstruire un snapshot complet lorsque ces relations sont présentes.

Cette optimisation ne change ni les tables ni les opérations SQL durables.
Elle conserve la vérification transactionnelle du snapshot avant promotion,
les mises à jour conditionnelles par état/version/digest, l'écriture du reçu,
le commit et la relecture de contrôle après commit. La relecture du graphe
après l'exécution d'un handler reste également en place à ce stade. La
prochaine optimisation devra traiter ces relectures complètes avec un état
Scheduler versionné et des frontières de réconciliation explicites, sans
affaiblir la reprise ni la concurrence.

### Deuxième réduction livrée — réutilisation du snapshot entre les ticks

Le cycle canonique conserve un seul snapshot immuable, borné à la commande
active et au Scheduler propriétaire. Après un premier chargement ou une
relecture post-exécution réussie, le tick suivant réutilise ce snapshot au lieu
de relire immédiatement le même graphe complet. Une promotion commise remplace
également le snapshot par celui retourné par l'autorité SQL.

Le cache est invalidé quand la commande ou le Scheduler change, lorsque le
Scheduler n'est plus actif, ou si une promotion, un lancement/clôture ou une
relecture échoue. Après un redémarrage du processus, il est vide et la première
utilisation réhydrate PostgreSQL. L'admission relit toujours les budgets et
l'inventaire par son opération SQL groupée ; les transactions de lancement et
de clôture gardent leurs contrôles atomiques. La relecture complète après
exécution est volontairement conservée : elle établit la version durable et le
reçu de transaction exacts avant de mettre à jour le cache.


Cette réduction ne déplace pas les responsabilités SQL vers EventBus ou vers
une mémoire statistique. PostgreSQL conserve les opérations qui lui
appartiennent : claim/reprise des commandes, état durable du graphe et de ses
transitions, budgets consommés, réservations, tentatives, reçus de lancement
et de clôture, résultats et objets de projet/campagne/expérience. Le Scheduler
reste responsable du tick, de la priorité, de la sélection, de l'admission et
de l'orchestration ; PostgreSQL ne choisit pas la prochaine tâche.

La règle de cadence porte sur les lectures répétitives : ne pas recharger le
graphe complet plusieurs fois dans un tick, ni interroger PostgreSQL une fois
par composant, tâche candidate ou échange applicatif. Le Scheduler réutilise
l'état déjà hydraté pour son cycle courant et rafraîchit à une frontière
explicite (démarrage, reprise ou réconciliation nécessaire). Les opérations
d'écriture restent déclenchées par les transitions réelles et gardent leurs
transactions atomiques. Une photographie budget/ressources peut être lue pour
préparer l'admission d'un ensemble de candidats ; le commit de lancement
continue de vérifier durablement budget, version et réservation. Il s'agit
donc de réduire les allers-retours inutiles, pas de supprimer les responsabilités
de l'autorité SQL ni de faire de PostgreSQL le moteur de scheduling.

### Troisième réduction livrée — contexte de snapshot en une requête

L'enregistrement du graphe et le résumé des transactions de promotion,
lancement et clôture sont maintenant obtenus par une seule requête SQL.
Une CTE classe les événements selon le même ordre qu'auparavant :
horodatage décroissant, puis référence de transaction décroissante. Le nombre
d'événements, la référence source et son horodatage restent ainsi calculés
ensemble, sans seconde lecture de l'enregistrement.

Le budget maximal d'une reconstruction complète avec dépendances, contextes,
preuves, barrières et portes de branche passe de dix à neuf SELECT. Les tests
vérifient également le départage lorsque plusieurs transactions partagent le
même horodatage, ainsi que le coût de la promotion et de son rejeu.

Cette réduction ne supprime aucune frontière de réconciliation : la lecture
complète avant promotion conserve le contrôle de version/digest et la lecture
complète après commit vérifie le graphe réellement durable. Elle regroupe
uniquement deux lectures qui appartenaient à la même photographie.

### Quatrième réduction livrée — lecture groupée des entrées d'admission

L'arbitrage de toutes les tâches READY continue de ne faire qu'un seul appel
cellulaire PostgreSQL par tick, quel que soit le nombre de candidates. À
l'intérieur de cet appel, l'état de claim, le budget configuré et la
consommation durable sont maintenant lus par une seule jointure SQL. La
photographie d'inventaire demeure une seconde lecture bornée ; le coût de
l'opération passe ainsi de quatre à deux SELECT.

Le budget et l'inventaire ne sont pas mis en cache entre les ticks : leurs
valeurs reflètent les consommations et réservations qui peuvent évoluer. La
transaction atomique de lancement conserve ses propres vérifications et
revalide les budgets, versions et capacités avant d'enregistrer une tentative,
une réservation et le passage à RUNNING. Aucun contrôle transactionnel
n'est remplacé par la photographie d'admission.

### Cinquième réduction livrée — claim runtime par référence

Le runtime utilise le résultat du claim uniquement comme référence de commande.
Le chemin `claim_or_resume_active()` ne reconstruit donc plus les huit
relations du payload et l'état de la commande après le CTE atomique : il lit
la référence renvoyée par `RETURNING` et valide sa forme. Le premier claim
passe de onze à deux SELECT ; la reprise d'une commande active reste à un
SELECT. La méthode `claim_next_pending()` conserve son contrat de retour
typé pour les autres consommateurs.

L'ordre reste inchangé : recherche prioritaire d'une commande déjà active pour
ce Scheduler, puis claim atomique de la commande pending la plus prioritaire.
Le CTE conserve le tri par priorité/date/référence, le verrou PostgreSQL
`FOR UPDATE SKIP LOCKED`, la mise à jour conditionnelle de l'état et
`RETURNING`. La reprise après perte de réponse ou redémarrage ne consomme
donc pas une seconde commande. La reconstruction du payload n'est faite que
lorsqu'un consommateur appelle réellement `get_command()`.

### Sixième réduction livrée — réhydratation bornée de la commande typée

L'audit du chemin runtime confirme que `claim_or_resume_active()` ne
réhydrate pas la commande après le claim : il ne retourne que sa référence.
La reconstruction complète demeure disponible uniquement pour les appels
explicites à `get_command()` et pour le contrat de retour typé de
`claim_next_pending()`.

Le chargement de la commande passe de huit SELECT successifs à trois lectures
bornées : une jointure de la racine avec les cinq relations obligatoires à
cardinalité un, puis les références de contexte et les preuves en deux lectures
ordonnées. Le coût ne dépend pas du nombre de références. Les jointures
externes conservent le refus explicite d'une relation obligatoire manquante.

Le claim typé conserve le CTE atomique et la lecture d'état indépendante ; son
coût total passe de dix à cinq SELECT (un claim, trois lectures de commande,
une lecture d'état). Les tests protègent les coûts de `get_command()` et
`claim_next_pending()`, ainsi que le refus d'une relation manquante. Aucun
payload ni état n'est mis en cache et aucun contrat de reprise n'est modifié.

### Septième réduction livrée — commit de lancement à lectures bornées

Le commit d'un lancement inédit conserve sa transaction unique et réduit
maintenant ses SELECT à cinq, indépendamment du nombre de ressources du profil
(dans la borne des 256 ressources inventoriées). La limite du budget de
commande et sa consommation persistée sont lues en une jointure, au lieu de
deux lectures successives.

Les lignes de ressources nécessaires sont chargées ensemble, triées par
référence et verrouillées dans cet ordre avec `FOR UPDATE` sur PostgreSQL.
Les contrôles exclusifs/capacité et les UPDATE conditionnels par
capacité/réservation/version restent appliqués ressource par ressource. Le
reçu de réservation conserve l'ordre ordinal initial des exigences.

Un test avec quatre ressources protège le plafond de cinq SELECT ; les tests
de rollback, de ligne SQL mal formée, de capacité insuffisante, de claim
étranger et de rejeu exact continuent de couvrir l'atomicité. La photographie
d'admission garde ses deux lectures fraîches et n'est pas réutilisée comme
substitut aux contrôles transactionnels.



### Reprise après interruption — première tranche de réconciliation

L'inventaire SQL des tentatives RUNNING vérifie en une lecture groupée la
cohérence du lancement, de la tentative, de la tâche, de la réservation et
du claim de commande. Il refuse toute divergence entre états ou propriétaire.
La lecture reste bornée et strictement en lecture seule ; elle ne relance ni
ne clôt un handler.

Le binding dispose d'un contrat typé `active` / `closed` / `unknown`, corrélé
à la tentative, au provider et à la frontière d'exécution. Une fermeture
exige une preuve durable (référence et digest) ; l'absence de méthode de
réconciliation auprès du closer laisse le retour à `unknown`.

**Raccordement générique livré le 20 décembre 2026 :** le cycle Scheduler B
exécute le scan borné et filtré sur la commande active lors de la première
réhydratation du snapshot. L'inventaire reste en mémoire pendant le cycle
actif ; les candidates `active` et `unknown` sont reconsultées auprès du
closer sans SELECT supplémentaire à chaque tick. L'invalidation du snapshot
invalide aussi cet inventaire. Les frontières inconnues, les échéances et
les timeouts ne mutent aucun état et ne libèrent aucune réservation.

Lorsqu'un closer concret retourne `closed` avec une preuve durable corrélée
sur une frontière connue, la transaction SQL existante persiste la tentative
`interrupted`, la tâche `interrupted` non terminale, la transition et la
preuve, puis libère atomiquement la réservation. Aucun résultat ni échec
métier n'est inventé ; aucun identifiant d'exécution synthétique n'est créé.
La tâche interrompue n'est pas promouvable en `READY`.

Le scan filtré et le commit de reprise passent désormais par
le `PostgreSqlCellClient` et le `CELL_MESSAGE` existants ; le composant
PostgreSQL délègue à son unique transaction DB-API et retourne le reçu typé.
Aucune connexion ni voie de transport parallèle n'est créée.

Ce raccordement ne fabrique pas lui-même la preuve provider. Le closer
historique peut ne pas exposer `reconcile` ; dans ce cas, le binding retourne
`unknown` et la réservation reste active. Il reste à raccorder et tester la
preuve de fermeture propre au propriétaire LocalProcess/OpenRC (en réutilisant
l'identité PID/cgroup et le nettoyage déjà existants) ainsi que le protocole
du provider `remote_service`. Le point 9 ne sera complet qu'après cette
intégration concrète. Le point 10 reste la mesure exhaustive des appels
cellulaires et des SELECT.


### Runbook de validation installée du point 5 aligné — 20 décembre 2026

La procédure
`doc/history/architecture/POINT5_OPENRC_CGROUP_VERIFICATION_0287.md`
a été réalignée sur l'organisation applicative actuelle : cinq INI
(`components.ini`, `love_installed_runtime.ini`, `scheduler.ini`,
`language_models.ini`, `paths.ini`) et paramètres PostgreSQL dans la
section racine `[postgresql]` de `love_installed_runtime.ini`. Les
anciennes références à `config/config.ini` et à
`.var/config/love_installed_runtime.ini` ne sont plus présentées comme des
emplacements actifs.

La procédure vérifie explicitement les chemins cgroup déclarés, lance l'audit
read-only sous l'identité `eric` avec le PID Scheduler réel, exige
l'observation d'un vrai enfant LocalProcess et vérifie le nettoyage
`populated=0`. L'absence de quotas absolus reste attendue ; aucune limite
ni cgroup par tentative n'est ajouté.

Cette tranche corrige le runbook et verrouille ses invariants par une règle et
un test documentaire. Elle ne constitue pas une validation machine : le
déploiement root-owned, le démarrage/arrêt OpenRC, le placement du Scheduler,
l'observation d'un enfant réel et le nettoyage doivent encore être exécutés
sur `bareaux`. Le point 5 global reste ouvert jusqu'à la clôture de tous les
critères énumérés dans la section précédente.


### Preuve d'incarnation Linux pour les tentatives in_process — 20 décembre 2026

Le contrat commun `LinuxProcessIdentity` représente une incarnation par
`boot_id`, PID et `start_time_ticks` de procfs. Le runtime expose une capture
et une observation tri-état : vivant, disparu avec preuve noyau, ou inconnu.
Un PID absent de procfs n'est considéré disparu que si `kill(pid, 0)`
confirme `ESRCH` ; une restriction de permission reste inconnue. ControlProxy
réutilise maintenant la même primitive au lieu de conserver un parseur séparé.

Le runner transactionnel capture son identité une fois au démarrage. Après
résolution du binding, le service de lancement ne transmet cette identité qu'à
un handler `in_process`. Le reçu de lancement en conserve les valeurs et
inclut celles-ci dans son digest ; PostgreSQL les persiste dans la table
`scheduler_task_launch_transactions` existante. Le scan de reprise les ajoute
à sa jointure actuelle, sans seconde lecture.

À la reprise, une tentative `in_process` sans identité demeure `unknown`.
Pour une identité disponible, seule la preuve noyau de disparition de cette
incarnation produit une réconciliation `closed` corrélée à la tentative ; la
transaction SQL atomique existante persiste ensuite l'interruption et libère
la réservation. Les frontières `local_process` et `remote_service` ne
reçoivent jamais cette preuve Scheduler : leur réconciliation reste sous
l'autorité de leur propre provider.

La migration des trois colonnes est exécutée par l'installation explicite du
schéma. L'ouverture normale du binding ne réalise aucun DDL. Les tests ciblés
de cette tranche restent à valider après pull.


La compatibilité de rejeu des reçus antérieurs est conservée : lorsque
l'identité de processus est absente, le digest garde exactement l'ancien jeu de
champs et le `transaction_ref` ne change pas après migration. Les nouveaux
reçus ne lient boot ID/PID/`starttime` au digest que si le triplet complet est
présent. Les tests de migration et le vecteur de digest historique sont ajoutés
dans la tranche de validation en cours.


La migration de ces colonnes est exécutée par le point d'entrée explicite
`tools/install_postgresql_schema_0287.py`, qui appelle
`install_love_postgresql_schema()`. Le runbook du point 5 impose cette
commande avant le démarrage du nouveau runtime. L'ouverture normale du binding
continue de vérifier le schéma sans effectuer de DDL.


## État de reprise global — 20 décembre 2026

Le point de reprise validé après la tranche Linux Scheduler process identity
est : **123 tests ciblés passés** sur les suites runtime, contexte PostgreSQL,
runner transactionnel et règles associées. Ce résultat valide cette tranche,
pas le cycle global entrée/sortie en exploitation.

Les derniers raccordements d'entrée à prendre en compte sont les règles 0294
et 0295 : relecture autoritative de l'Issue humaine, validation du
`request_artifact_ref`, parsing du template de recherche, persistance du
paquet Love et du texte dans le CAS, puis proposition cellulaire non exécutable
au Scheduler. La proposition reste `proposed`, sans admission ni lancement ;
l'approbation explicite et la décision Scheduler demeurent requises.

Le plan directeur de câblage runtime remplace toute lecture fragmentaire de la roadmap par un ordre
de réalisation couvrant entrée, autorisation, graphe, admission, composition
des providers, exécution, persistance, projection, publication, readback,
reprise et validation OpenRC/cgroups. Les blocages d'admission restent
inchangés : `handler_admission.enabled=false`,
`max_admissions_per_cycle=1`, dix politiques timeout, dix politiques retry,
neuf profils de ressources, charges de budget et providers réels à résoudre.
`execution_components` reste vide tant que cette composition n'est pas
réelle et testée. Aucun chiffre métier ne doit être inventé.

La tranche suivante est documentaire et d'inventaire : relire la composition
serveur réelle, les dix handlers et leurs factories/providers, puis établir
la matrice des ports d'entrée/sortie et preuves. Aucun développement runtime
ne doit reprendre avant cette revue et la validation des valeurs métier
manquantes.


### Correction de périmètre et échange Copilot — 20 décembre 2026

La réalisation courante porte uniquement sur l'achèvement du spécialiste SDF. Les dix handlers du catalogue décrivent le pipeline cible ; ils ne constituent pas dix composants à créer maintenant. Les autres composants restent hors périmètre et aucune implémentation factice ne doit être ajoutée.

L'échange Copilot de contexte plateforme était déjà fonctionnel. Le cycle utilisé dans `newicody/projects` s'appuie sur `autodoc-controlled-research.yml`, `autodoc-copilot-orientation.yml`, l'artefact serveur `server-context.json`, l'artefact Copilot `copilot-orientation.json` et le polling/intake Git Exchange. Il ne faut pas substituer à ce flux les noms `server-response.json` et `copilot-refined.json`, qui ne sont pas les artefacts de ce cycle. L'incident concernant des artefacts historiques avec `result_issue_ref: null` était un problème de filiation/rejeu de ces artefacts, pas une preuve que l'échange n'existait pas ou ne fonctionnait pas. Les commits `8c14844` et `bdf9057` ont corrigé le traitement des artefacts invalides et des erreurs GitHub temporaires.

Le chemin `GitExchangeServerPlanProjectIntake` / `on_server_plan_context` doit être traité comme une voie distincte, et non comme le chaînon manquant du cycle d'orientation déjà opérationnel. La prochaine revue doit préserver l'échange fonctionnel et porter sur le spécialiste SDF et ses seules dépendances réelles. Scheduler B reste l'unique autorité ; aucune publication Git ne déclenche seule une admission ou une exécution.

### Audit détaillé du raccordement SDF — point de reprise du 20 décembre 2026

La lecture des sources précise le séquencement. `SDFSearchReport` décrit une exploration pré-admission ; le binding canonique READY n'accepte qu'une tâche déjà sélectionnée, admise et réservée. Le runner transactionnel existant ne déclenche donc pas le SDF. Aucun hook pré-admission correspondant n'a été identifié dans `build_autonomous_scheduler()` ou dans les bindings READY audités.

L'entrée SDF doit provenir d'une `GitHubResearchSchedulerCommand` typée et autorisée, reliée au work package, au contexte et aux preuves vérifiés. `SCHEDULER_RESEARCH_PROPOSAL` reste une proposition consultative conservée en mémoire ; elle ne crée ni tâche ni autorisation. Les bindings de visite laboratoire fondés sur `Scheduler.emit()`/Dispatcher ne sont pas le runner durable Scheduler B. `SpecialistLaboratoryMessageV2` fournit un contrat réutilisable, mais ne démontre pas à lui seul une route ou un destinataire opérationnel SDF.

Les primitives `context.object/relation/revision/artifact` du composant PostgreSQL et du `PostgreSqlCellClient` existants permettent d'envisager la persistance métier SDF sans nouvelle connexion ni nouveau store. Les objets et artefacts sont néanmoins écrits séparément ; la transaction de révision regroupe la révision, ses parents et memberships, sans rendre atomique tout le cycle SDF/CAS. La conception doit donc inclure un point de commit versionné, le readback, la détection des écritures partielles et le rejeu.

Enfin, le moteur SDF garde son front d'exploration en mémoire, sans checkpoint/reprise. Le bootstrap groupé de dix handlers conserve son cardinal invariant : SDF ne sera pas ajouté comme onzième handler pour masquer l'absence d'un point d'appel pré-admission. Aucun runtime n'a été modifié dans cet audit. Voir [l'audit détaillé du spécialiste SDF](history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md).

### Backend d'évaluation du SDF — distinction après inventaire IA du 20 décembre 2026

L'inventaire a trouvé `LLMSpecialistAdapter`, qui construit un prompt borné et délègue à un `LLMSpecialistExecutor` injecté. Il s'agit d'une membrane générique, pas d'un moteur SDF ; les tests reposent sur `FakeLLMExecutor`, et aucun exécuteur de production n'a été identifié. De son côté, `OpenVINOModelProfile` accepte une tâche `generation`, mais la configuration actuelle ne déclare que `multilingual-e5-small` en tâche `embedding`. `RealOpenVINORuntime` exécute des entrées OpenVINO brutes et ne fournit pas le pipeline de tokenisation/décodage textuel ni l'évaluation multidimensionnelle SDF. Ce point reste bloquant pour `assess()` et `propose_variants()` ; aucun fallback sur E5 ou sur Copilot advisory n'est autorisé.

### Suivi A1–A2 du câblage SDF — claim et graphe initial — 20 décembre 2026

Le runtime OpenRC revendique/reprend une commande via `PostgreSqlCellClient.claim_or_resume_active()`, puis entre dans `SchedulerCanonicalBoundedCycle.run()`, qui commence par charger un snapshot durable. Aucun hook SDF n'existe entre le claim et ce premier snapshot ; c'est la frontière d'invocation pré-admission à ajouter au tick/cycle canonique.

Les plans SDF sont déjà des `SpecialistTaskPlan` et le projecteur générique `project_specialist_plans_to_scheduler_graph()` ainsi que le registre `register_research_specialist_scheduler_graph()` existent. Mais aucun appel de production n'a été trouvé dans les sources/outils ciblés. Chaque plan exige un binding de laboratoire, une capability/version, et un handler actif avec contrats I/O exacts. Le choix parmi les candidats Pareto reste une décision Scheduler.

Le store DB-API sous-jacent possède `put_initial_graph()` sur la connexion partagée, mais le `PostgreSqlCellClient` déployé n'expose pas la méthode et le composant PostgreSQL n'a pas l'opération CELL_MESSAGE correspondante. Le correctif devra étendre cette même frontière cellulaire, sans store ni connexion parallèle. Voir [l'audit SDF 0297](history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md).

### Inventaire A3 des cibles de consultation SDF — 20 décembre 2026

Les neuf laboratoires de `components.ini` sont des composants cellulaires de métadonnées : contexte, capacités et probes logiciels, sans provider de visite (`load.status=not_connected`, `execution_backend=not_configured`). Les deux spécialistes exécutables sont des cellules Love avec contrats spécifiques et admission Scheduler obligatoire ; ils ne sont pas des consulteurs génériques pré-admission. Les contrats `SpecialistLaboratoryMessageV2` ne constituent pas une route opérationnelle. Aucune cible de production compatible avec `SDFResearchGateway.consult()` n'est actuellement prouvée. Les lectures de capacités peuvent alimenter le contexte SDF mais ne sont pas des consultations scientifiques.


### Première implémentation A4 du spécialiste SDF — codecs de contrats — 20 décembre 2026

Le module `src/contracts/sdf_specialist_codec.py` ajoute les codecs aller-retour des six contrats SDF et délègue les plans imbriqués au codec spécialiste existant. Les tests `tests/test_sdf_specialist_codec.py` vérifient l'égalité après réhydratation, la stabilité du mapping réémis, le schéma et le typage numérique. `SDFVariantBatch`, `SDFResearchResult`, le digest JSON canonique et l'identité idempotente du cycle ne sont pas encore couverts. Cette première tranche ne modifie pas le runtime.

### Audit A4–A5 du spécialiste SDF — contrats et reprise — 20 décembre 2026

L'audit complet confirme que les contrats SDF sont validés à la construction mais ne disposent pas de codec canonique complet. Les plans spécialistes imbriqués ont déjà `SpecialistTaskPlan.to_mapping()` et `specialist_task_plan_from_mapping()` ; ils doivent être réutilisés. Le rapport SDF actuel calcule sa référence à partir des timestamps et ne fournit donc pas une clé de rejeu stable liée à la commande Scheduler. Le budget rapporte les consommations, sans enregistrer le mapping/version du budget autorisé.

Les opérations cellulaires génériques d'objets, relations, révisions et artifacts suffisent à construire une persistance sans nouvelle connexion ni table. La révision SQL peut servir de manifeste append-only après écriture des objets/descripteurs, mais elle n'inclut pas les écritures CAS ou les relations séparées. Le readback doit comparer exactement les memberships et références attendus ; les octets artifacts repassent par DataHandle/memfd et sont vérifiés par digest, taille et schéma.

À la date de l'audit A4–A5, le moteur SDF gardait son front d'exploration en RAM et aucun checkpoint ni reprise runtime n'était présent. Le checkpoint à réaliser devait préserver l'ordre du front, l'ensemble des résultats traités, le budget et les consommations, les digests d'entrée et les reçus gateway. Les appels `consult()`, `assess()` et `propose_variants()` ne seront rejouables qu'avec une clé stable et un reçu dédupliqué par le destinataire ; un appel ambigu bloque la reprise. Voir les sections A4/A5 de [l'audit de câblage du spécialiste SDF](history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md).

**État à la clôture A4–A5 :** audit documenté ; aucun code runtime SDF n'avait alors été modifié. Le codec, le hook pré-admission, les destinataires cellulaires experts, le moteur d'évaluation/génération, le checkpoint et le readback final restaient à réaliser et valider. Le périmètre demeure le seul spécialiste SDF, sans création des neuf autres composants.


### Tranche A4 — codecs des résultats experts SDF

La roadmap distingue désormais les codecs des six contrats de `contracts.sdf_specialist` et ceux des valeurs d'exécution `SDFVariantBatch` / `SDFResearchResult`, définis dans `experts.sdf_research_specialist.py`. Un codec expert versionné compose les codecs contractuels et le mapping portable du scientifique. Les tests de round-trip et de rejet des schémas/identités non canoniques sont ajoutés. Cette étape ne vaut pas persistance, reprise, digest stable ou intégration runtime.

### A6 — première persistance SQL des checkpoints SDF — 20 décembre 2026

Le `PostgreSqlCellClient` existant expose maintenant `put_sdf_checkpoint()` et `get_sdf_checkpoint()`. La sauvegarde encode un checkpoint en JSON canonique, écrit un objet de contexte immuable, puis une révision SQL déterministe qui référence cet objet et la révision précédente. Cette révision sert de marqueur de commit. La méthode relit le bundle par `context.revision.bundle.read` et vérifie le contenu UTF-8 et les digests avant de confirmer l'écriture. La lecture recharge et réhydrate le contrat complet.

Le rejeu exact réutilise les mêmes références ; une référence occupée par un autre contenu reste une collision bloquante. La frontière utilise les opérations génériques du composant PostgreSQL déjà présent, sans nouvelle table, connexion, store ou worker. Deux tests ciblés couvrent le readback/idempotence et le rejet d'un corps altéré.

**État à la clôture A6 :** la primitive n'était pas encore appelée par `SDFResearchSpecialist.analyze()` ; le front restait en mémoire et le loader de reprise n'était pas raccordé. Les reçus gateway, rapports/artefacts finaux, les pannes entre écritures et le hook pré-snapshot Scheduler B restaient ouverts. La validation PostgreSQL installée via OpenRC/Scheduler B a depuis confirmé la persistance, le rejeu idempotent et le readback exact. Ne pas annoncer la reprise runtime comme acquise avant ces preuves.



### A7 — boucle SDF reprenable et réconciliation des reçus — 20 décembre 2026

Le moteur SDF accepte désormais une identité stable de run, un writer de checkpoint injecté et, en reprise, le checkpoint le plus récent relu par le client PostgreSQL. Il restaure la deque dans son ordre, les candidats et leurs filiations, le candidat actif, les évaluations, consultations, reçus et compteurs. Chaque frontière d'état et chaque étape d'appel gateway est checkpointée. Les opérations préparées ou ambiguës imposent un lookup durable par destinataire, clé d'idempotence et digest de requête ; les résultats retrouvés sont réappliqués une seule fois, et les répétitions utilisent la même clé.

Le client PostgreSQL expose get_latest_sdf_checkpoint() : il vérifie la chaîne de révisions et relit le bundle exact du dernier checkpoint. Les tests ajoutés couvrent la récupération d'une réponse perdue après effet provider, le retour d'un résultat terminé sans réexécution, et le rejet d'une chaîne SQL avec séquence manquante. Le test opt-in sur PostgreSQL installé via OpenRC/Scheduler B exerce aussi la sélection du dernier checkpoint.

**Limites actuelles :** le moteur reste un port injectable, pas un service SDF de production. Aucun gateway cellulaire SDF actif ni provider réel de consultation/LLM n'est encore démontré. Le hook pré-admission dans la composition Scheduler B, l'injection réelle du writer et du checkpoint lu à ce point d'entrée, ainsi que la persistance du livrable final restent à raccorder. Cette tranche ne déclenche aucune admission et ne ferme pas la porte d'acceptation de phase 1.

### A8 — provenance explicite du work package et readback de l'intake — 21 décembre 2026

Le work package corrélé v2 porte maintenant un `source_proposal_ref` stable, calculé à partir de la demande humaine autoritaire, de l'avis Copilot validé et de leurs digests, avec contrôle du dépôt, de l'Issue, de l'`origin_frame_id` et du `ticket_revision_id`. La frontière de confiance est vérifiée à la construction et à la relecture : Copilot demeure non fiable, consultatif et non autoritaire. Sans avis Copilot, la référence reste absente et le builder d'intake SDF refuse la persistance.

L'intake SQL v2 conserve cette référence dans le payload, l'objet d'autorité et la révision manifeste. Le texte de la demande reste en CAS et transite par DataHandle/memfd ; la construction exige l'égalité exacte avec le corps de la demande humaine, et le digest est recoupé entre objet SQL, révision et descripteur CAS. Le nouveau loader réhydrate la révision et l'objet, vérifie les memberships et digests, recalcule la référence source depuis le work package conservé et relit les octets CAS avant de produire un snapshot métier. Il exige un accès PostgreSQL de composant avec blocs memfd ; le client Scheduler partagé par le runtime n'offre pas ce plan de données et est refusé explicitement. Le test live utilise le proxy `component:git-exchange` existant comme appelant memfd pour solliciter PostgreSQL ; cette voie composant fonctionne en test, mais elle n'est pas encore invoquée depuis le hook pré-snapshot.

**État A8 :** le code et les tests ciblés sont ajoutés sur `docs/unification-027x`. Les validations locales Ruff/pytest et le test opt-in `test_live_sdf_intake_provenance_and_subject_readback_via_openrc_scheduler_b` — qui exerce le CAS par le proxy Git Exchange sur le Scheduler B/OpenRC — restent à exécuter. Cette tranche ne raccorde pas encore le loader à `run_tick()`, ne déclenche pas `SDFResearchSpecialist.analyze()` et ne fournit aucun gateway ou laboratoire réel. Le hook pré-snapshot et les providers restent les prochains verrous ; aucune admission n'est activée.

### Reprise du service minimum et handoff SDF pré-admission — 21 décembre 2026

> **Relevé historique :** les constats de cette section décrivent le code et
> les décisions du 21 décembre. Pour le processus SDF actif et le handoff
> Scheduler B, appliquer l'actualisation du 1er janvier 2027 ajoutée à la fin
> de cette roadmap ; elle remplace notamment le point d'entrée historique
> `run_tick()` par l'invocation cellulaire Poubelle → SDF de la règle 0300.

La reprise du code et des documents a relu le plan fonctionnel minimum, le plan
SDF 0297, l'audit de câblage, les règles 0295–0299, le runtime OpenRC, le claim
SQL, le cycle de continuation Scheduler B, l'intake A8 et le projecteur de
graphe spécialiste.

**Décisions d'autorité confirmées :**
- L'Issue humaine initiale peut rester la demande faisant autorité. Une nouvelle
  Issue/révision et une acceptation humaine explicite ne sont nécessaires que
  si l'humain choisit de remplacer cette demande par la reformulation Copilot.
- L'Issue de retour serveur (par exemple #95 pour la demande #90 dans
  `newicody/projects`) est une réponse serveur, pas une acceptation humaine.
- `accept_orientation()` valide et persiste une proposition Copilot
  `proposal_only`; ce nom ne désigne pas l'acceptation humaine.
- L'intake A8 valide la provenance et relit PostgreSQL/CAS ; il ne déclenche ni
  analyse SDF ni admission Scheduler.
- Scheduler B reste l'unique propriétaire du graphe, de l'admission, des
  réservations, de l'exécution et de la continuation.

**État source au 21 décembre :**
- `run_tick()` revendique/reprend une commande via
  `claim_or_resume_active()`, puis appelle `cycle.run()`. Le cycle commence
  par charger le snapshot durable. Le handoff pré-admission doit intervenir
  entre ces deux opérations.
- Le loader `load_github_research_love_intake_cellular()` existe et exige
  `ComponentCellAccess` avec flux DataHandle/memfd ; il n'est pas encore
  appelé par `run_tick()`. Le corps CAS ne passe pas par le client
  Scheduler JSON-only.
- Le moteur SDF A7 sait reprendre ses checkpoints et réconcilier les reçus,
  mais aucun gateway SDF de production ni destinataire cellulaire réel n'est
  encore démontré.
- Le projecteur
  `project_specialist_plans_to_scheduler_graph()` et le garde-fou Pareto
  existent. Le writer asynchrone du projecteur utilise maintenant
  `PostgreSqlCellClient.put_initial_graph()`, via l'opération
  `scheduler.continuation.graph.initial.put` du composant PostgreSQL.
  Le composant appelle son store DB-API privé et retourne le snapshot relu ;
  le runtime n'accède pas au store brut. Le hook SDF et l'appel de cette
  opération depuis `run_tick()` restent à raccorder.
- `require_unique_sdf_pareto_candidate()` a été ajouté pour refuser une
  sélection ambiguë et vérifier le rapport, la proposition source et le work
  package. Quatre tests couvrent le candidat unique, la frontière multiple,
  la provenance étrangère et le writer asynchrone.
- L'opération CELL_MESSAGE
  `scheduler.continuation.graph.initial.put` et
  `PostgreSqlCellClient.put_initial_graph()` sont ajoutés ; deux tests
  couvrent le client et le dispatch du composant. Le test de règle 0300 couvre
  la propriété du store PostgreSQL. Tous ces nouveaux tests restent à exécuter
  sur le checkout Gentoo.
- Le mapping plan → laboratoire et type de tâche → capability/version/provider
  doit être explicite et vérifié par le HandlerCatalog actif ; les déclarations
  des neuf laboratoires ne prouvent pas de provider de visite opérationnel.

**Validation déjà reçue :** après le pull de `c763ee15`, l'utilisateur a
confirmé 6 tests réussis sur le readback orientation/intake et la règle SDF
0297. Les commits ultérieurs du 21 décembre ajoutent le garde-fou Pareto,
l'API CELL_MESSAGE d'enregistrement du graphe initial, les tests de transport
et la règle 0300 ; ces nouveaux tests n'ont pas encore été exécutés sur le
checkout Gentoo.

La règle de la prochaine tranche est
[0300 — handoff SDF pré-admission et construction du graphe Scheduler B](history/code-rules/0300_sdf_preadmission_scheduler_graph_handoff_rule.md).
Les détails se trouvent dans le
[plan SDF 0297](architecture/SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md),
l'[audit actualisé](history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md)
et le
[plan de câblage end-to-end](architecture/AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md).

**Estimation indicative restante pour terminer la Phase 1 : 14 à 22 jours-personne.**
Cette fourchette couvre six tranches : handoff pré-admission et intake cellulaire
(2–3 j), gateway/LLM de production (3–5 j), E5/mémoire personnelle réellement
composés (2–4 j), bindings de plans et graphe durable (2–3 j), première visite
spécialiste/laboratoire avec livrable (3–5 j), puis validation complète et
reprise OpenRC (2–3 j). Le risque principal reste la qualification du LLM et
l'identification d'un provider laboratoire effectivement disponible ; l'effort
peut dépasser cette fourchette si un backend ou provider doit être réalisé.

La Phase 1 n'est close qu'après une même requête qui traverse réellement Git,
intake, SDF/LLM/E5, mémoire personnelle/Qdrant/PostgreSQL, Scheduler B,
spécialiste/provider laboratoire, livrable durable et publication autorisée,
avec les preuves de reprise et d'exploitation OpenRC.

## Décision verrouillée — SDF constructeur des laboratoires et topologie E5/Qdrant — 21 décembre 2026

Le SDF construit lui-même les laboratoires adaptés à chaque recherche. Il
assemble les capacités, composants exécutants standard, providers et logiciels
réellement disponibles, contrats I/O, budgets, contraintes et dépendances.
La Gare ne construit pas les laboratoires : elle compose seulement les
spécialistes racines et les composants standard qui leur appartiennent. Les
composants/providers sous-jacents conservent chacun leur identité et leur
ComponentProxy ; Scheduler B reste seul maître du cycle de vie, de l'admission,
des réservations et de l'exécution.

Le graphe de code existant fournit déjà `ResearchSpecialistPlanBinding`
(plan → `laboratory_ref`) et le projecteur qui valide la capability/version
et les contrats contre le HandlerCatalog. Le SDF vivant produit maintenant
des blueprints pré-admission depuis ses inventaires cellulaires et son
descripteur Gare. Les blueprints retiennent la proposition laboratoire,
l'exécuteur observé et les contrats de groupe corroborés ; ils ne créent pas
encore de bindings. La prochaine tranche est le mapping explicite de
`task_type_ref` vers `capability_ref`/version du HandlerCatalog actif et
la résolution des profils de ressources. Les neuf composants génériques
demeurent déclaratifs (`not_connected`,
`execution_backend=not_configured`) tant qu'aucun provider réel n'est
raccordé.

`SDFResearchGateway` est uniquement le port fonctionnel interne du moteur
pur ; le composant racine SDF doit l'implémenter avec ses clients cellulaires.
Aucun composant/service Gateway n'est créé. E5 est un composant standard
dédié à chaque spécialiste consommateur ; LLMAccess est un unique composant
global multi-modèle accessible aux spécialistes racines via CELL_MESSAGE ; Qdrant est un composant de service partagé
unique, à raccorder avec binding qdrant-client et authorizer PostgreSQL réels.

## État d'avancement SDF — catalogue cellulaire des laboratoires — 21 décembre 2026

Le SDF interroge maintenant les neuf catalogues laboratoire à travers le
chemin cellulaire canonique. Le snapshot d'inventaire conserve les capacités,
les sondes logicielles détaillées, les états, l'identité et la provenance
(digest) de chaque réponse ; les erreurs restent visibles. Il est stocké dans
le contexte de travail vivant du SDF pour l'invocation courante.

La découverte descriptive est maintenant suivie de blueprints métier
pré-admission. Le SDF lit les contextes live de ses deux exécutants Love et
vérifie l'identité, le propriétaire, le laboratoire, l'état du proxy, les
capacités et l'autorité Scheduler. Il combine ces réponses avec le catalogue
des neuf composants et le descripteur Gare. Les tâches et plans sources sont
conservés avec leurs dépendances et leur provenance ; les blueprints gardent
un statut bloqué et n'émettent aucune binding ni graphe.

Les neuf composants génériques restent `not_connected` /
`execution_backend=not_configured` tant qu'aucun provider n'est installé et
raccordé. La prochaine réalisation est la résolution vérifiable de
`task_type_ref`, `capability_ref`, version et contrats I/O contre le
HandlerCatalog actif, puis des profils de ressources Scheduler. Un mapping
absent ou un provider indisponible reste une limite explicite, jamais une
capacité inventée.


## Audit SDF — clé et composition réelle du SchedulerHandlerCatalog — 21 décembre 2026

La clé officielle d'un binding est
`command_type + capability_ref + contract_version`. Le contrat
`SpecialistTaskRequest` ne contient ni classe Python de commande ni version
de Handler ; ces valeurs doivent provenir d'un mapping explicite par
`task_type_ref`. Le validateur exige maintenant les trois éléments et les
contrats I/O exacts, tandis que le projecteur de graphe refuse toute version
implicite.

Le chemin runtime n'a toutefois pas encore de catalogue actif : le
`Scheduler.__init__()` et `build_autonomous_scheduler()` ne composent ni
n'injectent le `SchedulerHandlerCatalog`. Les dix handlers des bootstraps
historiques GitHub Research Love sont liés à leur commande/version et leurs
contrats propres ; ils ne sont pas des handlers SDF et ne sont pas réutilisés.
Il faut d'abord composer le catalogue et la fabrique adaptés dans le Scheduler
B canonique, ainsi qu'un handler SDF qui utilise le chemin cellulaire vers les
composants standards après admission. Aucun blueprint ne doit être débloqué
avant ce raccord, les profils de ressources et les providers vérifiés.


## Mise à jour SDF — injection du catalogue statique dans Scheduler B — 21 décembre 2026

Le bootstrap canonique construit maintenant explicitement
`SchedulerHandlerCatalog(HANDLER_TYPES)` depuis les dix handlers Love déclarés
et l'injecte dans `Scheduler.__init__()`. Le noyau expose
`resolve_handler_binding()` pour la clé exacte
`command_type + capability_ref + contract_version`. Les descripteurs sont
disponibles dans l'unique Scheduler B ; aucune instance de handler n'est
instanciée par ce catalogue.

Cette étape ne raccorde pas l'exécution : aucun
`ExplicitSchedulerHandlerFactory`, fournisseur d'instance ou pipeline READY /
lancement / résultat n'est composé dans l'OpenRC canonique. Les dix handlers
catalogués utilisent `GitHubResearchSchedulerCommand` v1 et leurs contrats
propres ; ils ne sont pas un mapping SDF. Le flag
`handler_admission.enabled=false` reste obligatoire et les blueprints SDF
demeurent bloqués jusqu'à l'existence d'un gateway réel, de tâches typées, d'un
handler de dispatch cellulaire, de providers confirmés et de profils de
ressources explicites.

## Go SDF — actualisation du périmètre et ordre de livraison — 22 décembre 2026

Le SDF est désormais traité comme le spécialiste qui développe la solution suggérée par Copilot, et non comme un simple évaluateur qui remet un rapport. Depuis l'intake humain vérifié, il exploite ses propres connaissances, capacités, outils et spécialistes pour approfondir l'orientation, développer les éléments proposés et construire des plans/blueprints métier. Ces propositions restent pré-admission ; Scheduler B garde toute autorité sur le graphe exécutable, l'admission, la réservation, le lancement et l'exécution.

### Décisions confirmées

- Relay, Kiosk et Metro Opera sont des composants standard indépendants, non instanciés ni possédés par le SDF. Celui-ci les utilise via leurs interfaces cellulaires selon ses besoins ; leurs identités et cycles de vie restent indépendants.
- Kiosk porte le catalogue immuable ; un composant validé enrichit le catalogue par une nouvelle version, sans mutation de l'historique.
- Metro Opera peut être utilisé par le SDF pour les services qu'il expose, sans être instancié ni possédé par lui.
- La Bibliothèque est un composant standard autonome, extérieur aux laboratoires, avec ses propres registres, recherche/scraping, entretien et conservation de connaissances volumineuses. Elle est interrogée par CELL_MESSAGE et peut influencer les contextes via les révisions/impacts existants.
- Les paramètres appris appartiennent à l'apprentissage/mémoire des spécialistes, pas aux INI. Les INI déclarent les composants validés et leurs fabriques/disponibilités ; ils ne sont pas une représentation complète de leur initialisation.
- Les paramètres d'un laboratoire peuvent influencer les représentations de solutions, les axes de recherche, les hypothèses et la manière dont le spécialiste utilise ses outils.

### État machine : réutiliser l'existant

Aucun nouveau composant d'agrégation machine ni contrat de snapshot n'est requis. `LinuxHardwareCollector` et `KernelTelemetry` restent des producteurs spécialisés ; chaque composant expose ses observations via son contexte cellulaire ; `GitExchangeServerProcessor` demande les contextes au Scheduler, assemble `ServerComponentStateSnapshot` et publie le `server_context` existant. Actualiser uniquement les producteurs et champs réellement insuffisants à l'installation actuelle. Le premier état Copilot ne diffuse toujours pas les contrats détaillés ni les contextes internes.

### Ordre « Go SDF »

1. **Raccorder l'utilisation des composants existants** : retrouver les références, contrats et clients cellulaires canoniques de Relay, Kiosk et Metro Opera dans leur composition indépendante. Ne pas les instancier depuis le SDF ni modifier leur cycle de vie.
2. **Terminer l'intelligence initiale SDF** : raccorder le LLM global par son client cellulaire, exploiter ses sorties structurées, et maintenir la qualification expérimentale tant que le modèle ne satisfait pas les tests métier.
3. **Raccorder la mémoire individuelle E5** : composant E5 propre au SDF, profils et mémoire personnelle ; rappel Qdrant avec contenus/provenance réhydratés depuis PostgreSQL.
4. **Raccorder le moteur SDF** : implémentation réelle de `SDFResearchGateway` à l'intérieur du composant racine, consultations cellulaires réellement disponibles, analyse, variantes, reçus, checkpoints et readback. Les catalogues de capacités ne deviennent pas des avis experts. Les enfants Love qui exigent admission/réservation restent hors consultations pré-admission.
5. **Développer la proposition Copilot** : le SDF confronte et complète les spécialistes, composants, outils, hypothèses, axes et plans proposés ; il conserve la filiation, les preuves, les inconnues et les limites.
6. **Remettre le plan à Scheduler B** : après mapping exact command/capability/version/I-O et profil de ressources vérifié, faire projeter et admettre le travail par l'unique Scheduler B.

La construction effective d'un laboratoire exécutable et de ses providers est volontairement reportée à une phase ultérieure. La Bibliothèque est un composant indépendant, extérieur aux laboratoires, dont le développement est également différé. Le SDF peut concevoir et préparer des blueprints avant cette phase, mais ne prétend pas qu'un provider déclaré est utilisable.

### Constat de source à résoudre pendant le raccordement

Au HEAD audité `0e27154420d3cd785b47f6fc0495e5521ec7528c`, `build_specialist_gare()` compose le SDF et ses deux enfants Love. Pour le premier parcours SDF, seule la Gare est requise ; Relay ne fournit que les outils initiaux explicitement référencés. Kiosk et Metro Opera sont hors périmètre de cette première tranche : aucune consultation, présence ou relation de dépendance envers eux n'est requise. Leur éventuel raccordement sera décidé plus tard selon les besoins scientifiques, sans les recréer ni les rattacher au SDF.

## Raccord déclaratif des contrats d'intake SDF/Poubelle — 1er janvier 2027

Les modèles de `component:sdf-research-specialist` et `component:poubelle` sont
maintenant déclarés dans `config/components.ini`, compilés par le chargement
central et liés à leurs implémentations existantes au moyen de `ComponentMeta`.
Le graphe historique `type-graph:missipy.poubelle.v2` conserve ses types et
schémas historiques ; les échanges actifs suivent maintenant ces directions :

- GitExchange → Poubelle : `missipy.poubelle.intake_request.v1` ;
- Poubelle → GitExchange : `missipy.poubelle.intake_result.v1` ;
- Poubelle → SDF : `missipy.research.sdf_intake_invocation_command.v2` ;
- SDF → Poubelle : `missipy.research.sdf_intake_invocation_ack.v1`.

Les enveloppes historiques GitExchange → SDF et SDF → GitExchange restent
reconnues comme définitions de compatibilité, mais ne sont plus des arêtes du
parcours actif. Le SDF ne sert plus de relais d'intake.

Les champs des enveloppes sont typés ; les artefacts Git, snapshots de contexte
et Issue autoritaires restent des objets JSON récursifs bornés et sont soumis
aux validations métier déjà portées par leurs producteurs/consommateurs.
Aucun nouveau contrat de transport, proxy, composant ou orchestrateur n'est
ajouté.

Le SDF reste construit comme spécialiste dans la composition métier Gare.
Poubelle reste un composant standard associé à cette composition et activé
conditionnellement au chemin Git Exchange. Scheduler B conserve l'unique
autorité runtime. Le modèle E5 demeure indépendant du modèle SDF.

Ce raccord déclaratif ne vaut ni validation d'un parcours scientifique complet,
ni preuve d'une consultation, d'une admission Scheduler, d'une visite de
laboratoire ou d'une exécution provider. Les tests Ruff/Pytest correspondants
doivent encore être exécutés sur le checkout mainteneur.

## État opérationnel du processus SDF et de son handoff — 1er janvier 2027

Le déclenchement actif est celui de la règle 0300, section 18 :
GitExchange adresse directement à Poubelle une requête d'intake typée ;
Poubelle valide la filiation, relit l'Issue humaine, persiste le snapshot et
l'invocation avec readback, retourne son reçu à GitExchange, puis transmet la
commande `CELL_MESSAGE` au SDF. Le SDF vérifie l'invocation et l'Issue humaine
avant de traiter scientifiquement la demande. Aucun message de rapport ou de
proposition séparé n'est adressé au Scheduler ; ce départ ne dépend ni d'un
claim de commande ni d'un tick du runtime externally-managed A.

Le code actif du composant SDF :
- reconstruit le plan/candidat racine depuis la tâche d'intake, en conservant
  les références de la tâche source et en attribuant explicitement le plan au
  spécialiste SDF ;
- traite le contenu Copilot comme un indice consultatif et l'Issue humaine
  comme objectif faisant autorité ;
- découvre les catalogues de laboratoires et les contextes live des exécutants
  indépendants via les accès cellulaires, puis conserve des blueprints
  pré-admission avec leurs bloqueurs ;
- utilise le client LLM cellulaire pour l'analyse initiale, avec provenance du
  backend/modèle et readback PostgreSQL ; le modèle configuré
  `model:qwen3-1.7b-int4-ov` est toujours qualifié d'expérimental dans
  `components.ini` et cette autorisation d'essai ne le rend pas qualifié pour
  la production ;
- appelle le moteur `SDFResearchSpecialist.analyze()` lorsque l'analyse
  initiale est valide et que le budget de recherche configuré est présent. Les
  consultations, évaluations, variantes, reçus idempotents et checkpoints
  s'appuient sur les clients cellulaires et les révisions d'objets PostgreSQL
  existantes. La mémoire personnelle E5 et le rappel Qdrant enrichissent le
  contexte ; les contenus rappelés sont réhydratés depuis SQL.

Cette analyse reste une proposition scientifique pré-admission. Les
neuf catalogues génériques restent descriptifs lorsqu'ils annoncent
`not_connected` / `execution_backend=not_configured`. Il faut distinguer ces
catalogues des deux exécutants natifs Love déjà composés comme composants
indépendants de la Gare : le SDF observe leurs identités, capacités et backends
via leurs contextes cellulaires ; le premier expose notamment
`love.evidence_extraction`, `love.concept_analysis`,
`love.affect_mapping` et `analysis.local_synthesis`, le second
`love.relational_dynamics` et `love.source_analysis_validation`. Ce sont des
composants fournisseurs réels pour ces capacités précises, pas des handlers
SDF génériques ni des laboratoires autonomes.

Ces composants n'exécutent une visite que sur une commande `CELL_MESSAGE`
émise par `scheduler:main`, après admission et réservation durables, avec les
références spécialiste/tâche/visite et le DataHandle conforme. Le snapshot de
contexte ne vaut donc ni visite ni autorisation d'exécution. Le blueprint SDF
peut déjà apparier une capacité de tâche aux alias exacts du descripteur Gare,
vérifier le laboratoire, le composant vivant et l'enveloppe I/O déclarée ; il
marque correctement le backend comme observé, mais pas l'exécution comme
prouvée.

Le blocage restant est précis : le mapping explicite
`task_type_ref` → `command_type + capability_ref + contract_version` vers un
handler réellement présent dans le HandlerCatalog B, ainsi que son profil de
ressources et son adaptateur d'entrée compatible avec `SpecialistTaskRequest`.
Les dix handlers du catalogue actuel appartiennent au pipeline GitHub Research
Love autour de `GitHubResearchSchedulerCommand` ; leur bootstrap/reader READY
est encore câblé au runtime externally-managed et ne constitue pas un binding
automatique des plans SDF. Le projecteur pur
`project_specialist_plans_to_scheduler_graph()` et l'opération
`PostgreSqlCellClient.put_initial_graph()` avec readback existent. La frontière
`register_research_specialist_scheduler_graph()` exige désormais, avant toute
écriture, la résolution de chaque tâche contre le HandlerCatalog réel et la
concordance exacte des plans sources, identités projetées, capabilities,
versions et contrats I/O. Elle refuse de persister un graphe si le validateur
est contourné ou si la projection ne correspond plus aux plans validés. Le
composant SDF ne les appelle pas encore et Scheduler B ne reçoit pas encore de
proposition de plan SDF reliée à un handler exécutable. Le réglage
`handler_admission.enabled=false` reste inchangé.

### Révision d'une demande pendant un calcul

Une nouvelle Issue ou preuve est une nouvelle révision append-only du contexte
du même projet ; elle ne remplace ni l'objectif initial, ni le snapshot d'un
lot engagé, ni le contexte d'une tentative active. L'identité de reprise du
run SDF courant reste liée à l'intake et à sa révision d'origine : une nouvelle
révision ne doit pas être injectée dans ce checkpoint existant. Les résultats,
reçus et checkpoints déjà valides sont conservés avec leur provenance.

Le SDF évalue scientifiquement l'effet de cette information et formule, le
cas échéant, une proposition de poursuite, d'approfondissement, de branche ou
de réorientation. Scheduler B conserve la décision d'exécution effective :
réutilisation, fork, reprise, redémarrage, pause ou annulation à une frontière
sûre, en préservant les tâches indépendantes qui restent valides. Le raccord
actuel entre les révisions d'impact et les véritables tâches/tentatives du
Scheduler B n'est pas encore complet ; il doit être réalisé dans l'ordre de la
priorité transversale de rafraîchissement des contextes, sans réintroduire le
modèle parallèle `specialist-task:` du port DB-API historique, un second
runtime de tick ou une nouvelle queue.

**Prochaine frontière fonctionnelle :** établir un couple tâche SDF /
commande-handler / provider / profil de ressources réellement compatible,
puis faire porter par Scheduler B la validation du plan, le graphe durable
(initial put + readback), l'admission et l'exécution READY. Le plan spécialiste
reste une proposition ; la projection est pure ; le client cellulaire
PostgreSQL réalise la persistance sous l'autorité du composant ; le Scheduler
B continue de décider. Tant que les correspondances concrètes ne sont pas
disponibles, le refus de débloquer le blueprint est le comportement correct.

## Audit SDF — incompatibilité exacte du catalogue Handler Scheduler B — 1er janvier 2027

L'audit des classes réellement composées confirme que le mapping plan SDF →
Handler B n'est pas encore implémentable avec le catalogue présent :

- Le catalogue B est construit depuis les dix types historiques de
  `HANDLER_TYPES`. Tous leurs descripteurs utilisent
  `GitHubResearchSchedulerCommand` en version 1, avec des capacités du
  namespace `capability:github-research.love.*`. Aucun des dix descripteurs
  ne déclare `input_contract_ref` ni `output_contract_ref`.
- Le validateur SDF exige les deux références I/O et la concordance stricte
  avec `SpecialistTaskRequest.input_contract_ref` et
  `expected_output_contract_ref`. Il refuse donc chacun des handlers actuels
  avant l'écriture du graphe, quelle que soit une association de noms ou de
  profils de ressources. Les profils présents restent ceux des étapes du
  pipeline GitHub Research Love.
- La requête spécialiste ne contient ni classe de commande Scheduler ni
  version de Handler. La clé du catalogue reste le triplet explicite
  `command_type + capability_ref + contract_version`.
- Les plans de recherche conservent l'identité `specialist:sdf`. Les
  exécutants Love sont des composants indépendants qui attendent, après
  admission/réservation Scheduler, leurs enveloppes
  `specialist.visit.execute` propres, un `DataHandle` conforme et une tâche
  enfant attribuée à l'identité du spécialiste exécutant. Une tâche du plan
  SDF ne peut donc pas être transmise telle quelle au provider enfant.
- Le helper générique `deep_analysis_task_type()` décrit le contrat
  `contract:missipy.specialist.deep_analysis_request.v1` ; il ne constitue
  pas à lui seul un mapping vers les contrats spécialisés Love.

La prochaine réalisation est un adaptateur de dispatch post-admission, avec
commande typée, traduction déterministe de la tâche SDF en tâche enfant
exécutant, contrats I/O exacts, DataHandle, handler et fabrique réellement
composés dans Scheduler B, et politiques timeout/retry/ressources vérifiées.
Il doit préserver la filiation de la tâche et les références Scheduler, sans
modifier les dix entrées de `HANDLER_TYPES` ni détourner les handlers
historiques. Scheduler B reste l'unique autorité de persistance du graphe,
admission, réservation et exécution. Le blueprint reste bloqué et
`handler_admission.enabled=false` tant que cette chaîne n'est pas prouvée.
