# Règle 0300 — Déclenchement SDF à l'intake et handoff pré-admission vers Scheduler B

1. Le déclenchement scientifique initial suit strictement
   `GitExchange → Poubelle → SDF`, sans dépendre d'un tick Scheduler.
   GitExchange publie l'artefact canonique d'orientation, puis son watcher
   appelle `_request_poubelle_intake()` par `ComponentCellAccess.request_cell()`
   vers `component:poubelle`. Poubelle est propriétaire de la vérification
   d'Issue, de filiation, de persistance et de readback. Après readback exact,
   Poubelle émet l'invocation SDF par `CELL_MESSAGE`. Le SDF ne reçoit pas le
   candidat GitExchange et ne déclenche pas l'intake Poubelle. Aucun
   `run_tick()`, claim ou tick horloge n'est requis pour commencer l'analyse
   pré-admission.

2. L'intake produit une `SDFIntakeInvocationRequest` déterministe, ancrée sur
   `intake_ref`, `intake_revision_ref`, `work_package_ref`,
   `authoritative_request_ref`, `authoritative_request_digest` (digest SHA-256 du
   corps humain relu),
   `subject_artifact_ref` et le scientifique SDF. Le
   `source_proposal_ref` Copilot est conservé comme filiation seulement ;
   l'orientation reste `hint-only`, non fiable et non autoritaire. Vérifier
   les références, digests, lignée de l'Issue et filiation de l'artefact sans
   transformer un reçu `proposal_only` en commande ou autorisation.

3. La demande d'invocation est un objet immuable et une révision enfant de
   l'intake accepté, persistés avec les opérations génériques
   `context.object` / `context.revision` du composant PostgreSQL existant.
   L'objet et sa révision doivent être relus dans leur bundle et comparés
   exactement avant le dispatch. Le statut ultérieur est append-only dans ce
   même espace de révision ; ne pas modifier la révision d'intake, inventer une
   table, une queue, un worker, un store ou une connexion SQL :
   aucune connexion, table, queue, worker SQL ou store parallèle ne doit être
   ajouté.

4. Le message cellulaire adressé au SDF est émis par Poubelle après le readback
   exact de l'invocation durable. Il porte la commande `sdf.intake.invoke`,
   l'identité `invocation_ref`, les références d'intake/work package et le
   snapshot de l'Issue humaine fourni par le contrat d'invocation. Le SDF
   relit l'invocation et l'intake via le `PostgreSqlCellClient` existant,
   vérifie identité, références, filiation et digest du corps humain. Le
   candidat GitExchange n'est pas transmis directement au SDF ; les artefacts
   volumineux restent accessibles par références et DataHandle/memfd, sans
   créer de store parallèle.

5. Le composant `component:sdf-research-specialist` est un spécialiste
   pré-admission de l'unique Scheduler B. Il est enregistré dans
   `build_autonomous_scheduler()` et initialisé au démarrage ; cette
   initialisation ne lance aucune analyse. GitExchange est un producteur
   d'intake optionnel : sa façade cellulaire adresse Poubelle par
   `ComponentCellAccess.request_cell()`. Poubelle, après validation et
   readback, adresse l'invocation au SDF par le même chemin
   `CELL_MESSAGE`/Scheduler B. Aucun composant n'appelle directement une
   méthode Python d'un pair et aucun deuxième Scheduler, EventBus, registre
   ou store n'est créé. La demande SDF est corrélée par `invocation_ref`,
   `intake_ref` et `work_package_ref`. L'absence d'autorisation d'admission
   signifie que le SDF reste pré-admission ; elle ne signifie pas que le
   dispatch cellulaire contourne Scheduler B. Un timeout ou une réponse
   perdue est réconcilié par les références immuables avant tout rejeu.

6. Le moteur `SDFResearchSpecialist` reste pur derrière son gateway. L'identité
   de reprise de ce chemin est `SDFIntakeRunIdentity`, dérivée de l'intake,
   de sa révision, de la référence et du digest de la demande humaine, du work
   package, de la filiation de proposition et du scientifique. Ne pas fabriquer
   de `scheduler_command_ref` avant qu'une commande Scheduler existe.
   Les checkpoints réutilisent `get_latest_sdf_checkpoint()`,
   `put_sdf_checkpoint()` et le client PostgreSQL cellulaire existants ; leurs
   preuves sont extraites de `run_identity.evidence_refs`.

7. Tant que le gateway génératif et les destinataires de consultation de
   production ne sont pas réellement composés, le composant SDF valide et
   persiste l'invocation en état `blocked` avec une raison explicite telle que
   `sdf_gateway_not_composed`. Il ne doit pas prétendre avoir exécuté
   `analyze()`, créer de consultations simulées, dériver des recommandations
   des seules métadonnées de laboratoire, appeler les spécialistes Love qui
   exigent une admission, ou utiliser E5 comme générateur. L'embedding E5 et
   Qdrant peuvent être des capacités de contexte/recall, pas un substitut à la
   génération et à l'évaluation SDF.

8. Lorsque les capacités réelles seront raccordées, le SDF retournera un rapport
   pré-admission, ses candidats typés, évaluations, consultations et preuves.
   Il ne crée ni tâche Scheduler, ni graphe durable, ni réservation,
   admission ou exécution. Scheduler B conserve exclusivement ces décisions.
   L'adaptation du candidat racine vers `SDFPlanCandidate` doit encapsuler le
   `SpecialistTaskRequest` de l'intake dans un `SpecialistTaskPlan` explicite ;
   elle ne doit pas confondre cette graine de proposition avec une tâche admise.

9. La sélection Pareto ne doit jamais prendre arbitrairement le premier candidat,
   trier des scores incompatibles, agréger des plans concurrents ou confondre
   une frontière Pareto avec une décision d'opérateur. Avant projection, appeler
   `require_unique_sdf_pareto_candidate()`. Tant que la frontière ne contient
   pas exactement un candidat vérifié et corrélé au work package relu, aucun
   graphe n'est créé. Une frontière multiple exige un contrat de sélection
   explicite, distinct du présent garde-fou.

10. Chaque `SpecialistTaskPlan` retenu est associé explicitement à son
    `laboratory_ref`. Chaque `task_type_ref` doit avoir un mapping explicite
    vers le type Python `command_type`, la référence typée
    `capability_ref`, une `contract_version` positive et le provider réel.
    La résolution appelle la clé complète
    `command_type + capability_ref + contract_version` du
    `SchedulerHandlerCatalog`, puis compare exactement les contrats I/O du
    `HandlerDescriptor` aux contrats d'entrée/sortie de la tâche. Aucune
    version 1 par défaut, identité par suffixe ou convention de nommage n'est
    admise. Une déclaration de laboratoire ou de provider ne prouve pas sa
    disponibilité/exécution.

11. Réutiliser `project_specialist_plans_to_scheduler_graph()` et
    `register_research_specialist_scheduler_graph()`. Le
    `DbApiGitHubResearchLovePostgreSqlContinuationStore.put_initial_graph()`
    est privé au composant PostgreSQL et ne doit pas être appelé directement
    depuis le runtime. Exposer cette écriture initiale uniquement par l'opération
    allowlistée `scheduler.continuation.graph.initial.put`, schéma
    `missipy.scheduler.continuation_graph_initial_put.v1`, du même composant
    PostgreSQL et de son `PostgreSqlCellClient.put_initial_graph()`. Le composant
    exécute son store privé sur la connexion déjà possédée et retourne le snapshot
    relu. Le projecteur attend ce writer asynchrone et vérifie commande, Scheduler,
    digest et révision initiale. Ne transmettre ni store DB-API ni connexion au
    runtime ; ne créer aucune autorité parallèle.

12. Le graphe initial doit être durable et relu exactement via l'opération
    cellulaire décrite au point 11 avant que `cycle.run()` puisse le charger et
    effectuer la continuation READY. READY n'est pas ADMITTED ; le lecteur READY
    et le commit transactionnel existants restent les seuls mécanismes de
    sélection, de réservation et de lancement. Ce handoff aval ne remplace pas
    le déclenchement SDF immédiat par intake.

13. En cas de claim/intake incohérent, CAS absent, digest divergent, invocation
    non relue, checkpoint non réconcilié, gateway non disponible, résultat SDF
    mal formé, mapping handler/laboratoire ambigu, capability non cataloguée
    ou readback divergent, échouer fermé : ne pas créer de graphe et ne pas
    entrer dans l'admission. La demande SDF peut rester durablement bloquée et
    être réessayée par rejeu corrélé de son intake.

14. Le SDF pré-admission n'est pas un onzième handler du bootstrap groupé
    invariant à dix handlers. Ne pas modifier cet invariant, créer un Scheduler
    secondaire ou contourner `handler_admission.enabled=false`. L'admission
    reste désactivée tant que les providers réels et politiques timeout/retry/
    ressources/budgets requis ne sont pas explicitement validés.

15. Les tests doivent couvrir le déclenchement avant la proposition Scheduler,
    l'identité intake/humain sans commande inventée, le digest humain, le hint
    Copilot non autoritaire, la persistance/readback et le rejeu idempotent de
    l'invocation, la traçabilité du statut `blocked` lorsque le gateway manque,
    le refus d'une frontière Pareto multiple, les associations explicites
    plans/laboratoires/capacités, la résolution au catalogue et le readback du
    graphe sans admission. Les tests unitaires ne prouvent pas le raccord OpenRC,
    le gateway réel ou le provider laboratoire réel.


16. La composition des spécialistes est centralisée au point nommé Gare,
    `build_specialist_gare()` et `SpecialistGare.registered_components()`,
    dans le module de composition canonique
    `src/context/autonomous_scheduler_openrc_service_0289.py`. La Gare
    instancie les spécialistes racines et les composants standards indépendants
    qui participent à leur composition. Elle les expose comme pairs à
    `build_autonomous_scheduler()` ; aucun composant standard n'est enfant ou
    propriété runtime d'un spécialiste. La Gare n'est ni un composant runtime,
    ni un proxy, ni un constructeur de laboratoires.

    Les composants principaux d'intake sont indépendants du SDF. Ils collectent
    les demandes depuis leurs sources, effectuent leur validation et leur
    persistance initiales, puis transmettent au SDF uniquement les intake
    validés par `CELL_MESSAGE`. Le SDF ne les instancie pas, ne les possède
    pas, ne les poll pas et ne refait pas leur validation initiale. Il vérifie
    ensuite la cohérence du message reçu avec les références et preuves
    durables avant son traitement scientifique. Git Exchange est actuellement
    un producteur d'intake optionnel composé séparément dans
    `build_autonomous_scheduler()`, hors de la racine SDF.

    Le seul groupe spécialiste actuellement implémenté comprend la racine
    `component:sdf-research-specialist` et deux composants Love standards
    indépendants : `component:specialist-love-concept-affect` et
    `component:specialist-love-relational-dynamics`. La Gare les instancie
    séparément et les enregistre comme racines du Registry, chacun derrière
    son propre `ComponentProxy`. Le SDF conserve leurs références et leurs
    contrats de capacité ; il ne les instancie ni ne les possède. Tout autre
    composant standard utilisé par le SDF suit la même frontière. E5, lorsqu'il
    est composé pour un spécialiste, reste une instance standard dédiée à ce
    spécialiste, sans devenir un enfant runtime de celui-ci.

    Le catalogue `build_specialist_gare_descriptors()` contient un
    `PortableSpecialistDescriptor` par spécialiste racine actuellement
    implémenté. Le descripteur SDF déclare ses capacités d'intake et ses
    contrats regroupant les capacités existantes des exécutants Love, un
    contrat par composant. Les noms opérationnels détaillés restent exposés
    dans `executor_capabilities` et dans le contexte des exécutants. Chaque
    contrat de délégation porte explicitement
    `capability_owner_ref=specialist:sdf`,
    `executor_component_ref`, `dispatch_boundary=scheduler.cell_message`
    et, pour Love, le laboratoire d'exécution éventuel. Le SDF décide
    scientifiquement quels exécutants indépendants mobiliser.

    **Construction des laboratoires de recherche :** elle appartient au SDF,
    pas à la Gare. Pour chaque work package, le SDF construit une ou plusieurs
    compositions de laboratoire adaptées à la recherche en assemblant les
    capacités et composants standard réellement disponibles, les contrats
    I/O, les providers/logiciels vérifiés, les budgets, contraintes et
    dépendances. Le laboratoire ainsi construit est une composition métier
    propre à cette recherche ; il n'est pas un nouveau Scheduler, un Registry
    ou un composant proxy. Ses composants exécutants restent des composants
    distincts sous Scheduler B.


    La sortie SDF doit relier explicitement chaque plan spécialiste au
    `laboratory_ref` et aux capabilities/version/contracts nécessaires pour
    que Scheduler B puisse construire `ResearchSpecialistPlanBinding`,
    valider le tout contre le HandlerCatalog actif et projeter le graphe
    canonique. Cette association est une proposition pré-admission : elle ne
    réserve, n'admet et ne lance rien. Les neuf
    `ConfiguredLaboratoryComponent` actuels ne fournissent que le catalogue,
    les capacités déclarées et les probes logiciels ; avec
    `load.status=not_connected` et `execution_backend=not_configured`, ils
    ne prouvent aucun provider de visite opérationnel. Les deux composants
    Love exigent une admission et une réservation Scheduler pour leurs visites ;
    ils ne sont donc pas appelés comme visites pré-admission.

    Tous les composants restent enregistrés derrière le `ComponentProxy`
    canonique ; aucun manager, registre, bus ou cycle de vie parallèle n'est
    ajouté.

17. La résolution live d'une capacité de Gare reste une recherche ponctuelle
    opérée par Scheduler B dans son `Registry` canonique de `ComponentProxy`.
    Elle retrouve l'unique descripteur propriétaire du `specialist_ref`,
    vérifie le contrat de capacité et ses contrats I/O, lit son
    `executor_component_ref`, puis exige que le proxy exécutant soit
    `RUNNING` et confirme son identité, son propriétaire, ses capacités
    déclarées et son laboratoire éventuel par
    `component.context.request` via `Scheduler.request_cell()`. Pour une
    capacité regroupée, le nom opérationnel est recherché dans
    `executor_capabilities` ; le contexte du composant doit confirmer toutes
    les capacités regroupées. Une cible absente, arrêtée, ambiguë ou divergente
    échoue fermement ; l'ordre d'enregistrement n'est jamais un critère de
    choix.

    `availability=declared` dans le descripteur n'est pas une preuve de
    disponibilité runtime. Le proxy spécialiste et le proxy exécutant sont
    vérifiés dans la Registry canonique. La référence du composant résolue est
    éphémère et doit être recalculée au moment du dispatch ; elle ne remplace
    jamais l'identité stable du propriétaire ou de la capability dans les
    contrats durables.

    Cette résolution n'accorde aucune admission, ne crée aucune tâche ou graphe
    et ne déclenche aucune visite. Elle ne modifie ni le catalogue des handlers
    Scheduler ni le sélecteur de révisions spécialistes approuvées.

`SDFResearchGateway` est uniquement le protocole/port interne injecté
dans le moteur pur `SDFResearchSpecialist`. Il ne doit jamais être créé comme
composant ou service runtime. Le composant racine SDF implémente ce port au
moyen de ses clients cellulaires et de `ComponentCellAccess`. Tant que ces
clients, les destinataires, les reçus idempotents et le readback ne sont pas
raccordés, le statut reste bloqué (`sdf_gateway_not_composed`) et
`analyze()` ne doit pas être annoncé comme actif.

E5 est normalisé comme composant standard dédié à chaque spécialiste qui
l'utilise. Chaque instance a son identité, sa configuration, ses profils, sa
mémoire, ses autorisations et son cycle de vie propres ; les profils mémoire
restent des contrats de données, pas un composant par profil. Les poids
physiques peuvent éventuellement être identiques sur disque, sans mutualiser
les instances. Qdrant est au contraire un composant de service partagé unique
dans la composition Scheduler B, avec binding qdrant-client réel et
`PostgreSqlSpecialistMemoryScopeAuthorizer`. Le client cellulaire Qdrant
renvoie des références ; PostgreSQL réhydrate et vérifie le contenu. Aucun
accès Python direct E5/Qdrant/SQL n'est admis.

20. Le composant SDF lit les neuf catalogues génériques par
`laboratory.context.request` via son `ComponentCellAccess`. Le snapshot
conserve capacités déclarées, probes logiciels, états, identité et digest ;
les réponses partielles/incohérentes restent visibles et les blocs inattendus
sont libérés. Ces composants restent des catalogues, pas des providers de
visite.

21. Le SDF appelle
`SDFResearchSpecialistComponent.discover_executor_catalog()` pour lire
le contexte live de chacun de les composants exécutants indépendants composés par la Gare au moyen de
`component.context.request` sur le même chemin cellulaire. Le contrat
`SDFOwnedExecutorCatalogSnapshot` vérifie l'identité, le
`proxy_state=RUNNING`, le propriétaire `specialist:sdf`, le laboratoire,
les capacités et l'autorité Scheduler. Cette lecture de contexte n'est pas
une visite et ne contourne ni admission, ni réservation. Le snapshot des
exécutants reste distinct du catalogue des neuf laboratoires génériques.

22. `build_sdf_research_laboratory_blueprint_snapshot()` produit un
`SDFResearchLaboratoryBlueprintSnapshot` conservé dans le graphe de travail
vivant du SDF. Il compose des blueprints pré-admission à partir du candidat,
des deux snapshots et du descripteur racine Gare. Les objets
`SpecialistTaskPlan` et `SpecialistTaskRequest` canoniques sont conservés,
avec leurs dépendances, task_type_ref, capability, contrats I/O, contraintes,
critères, contexte, évidences, artefacts d'entrée, idempotence et binding
d'exécution déclaratif éventuel. Les associations utilisent uniquement les
identifiants de capability exacts : une étiquette de domaine, un nom de
logiciel ou une similarité textuelle ne crée jamais de correspondance.

23. Une capability Love regroupée n'est proposée que si le descripteur Gare,
son propriétaire/sa frontière cellulaire, le contexte live de l'enfant et
l'enveloppe I/O déclarée du groupe concordent exactement. Les neuf catalogues
génériques peuvent uniquement proposer un laboratoire candidat ; leur état
`not_connected`, leur backend `not_configured` et l'absence de contrats I/O
empêchent toute sélection de provider.

24. Chaque blueprint reste `blocked` tant que le mapping explicite
`task_type_ref` → `command_type` + `capability_ref` +
    `contract_version`, le HandlerCatalog réellement composé et le
profil de ressources Scheduler (blocage
`scheduler_resource_profile_not_resolved`) ne sont pas résolus. Un plan
couvrant plusieurs laboratoires requiert une séparation explicite en plans
distincts ; il n'est jamais fusionné dans un unique
`ResearchSpecialistPlanBinding`. Aucun `ResearchSpecialistPlanBinding`,
graphe Scheduler, visite ou admission n'est créé par cette tranche.
Scheduler B conserve seul ces autorités.


25. La clé de résolution officielle du `SchedulerHandlerCatalog` est le
    triplet `command_type + capability_ref + contract_version`. La requête
    `SpecialistTaskRequest` porte un `task_type_ref`, une capability métier
    et les références I/O, mais pas de classe Python de commande ni de version
    du Handler. Le validateur reçoit les mappings explicites
    `command_type_by_task_type` et `contract_version_by_task_type`, ainsi que
    `capability_ref_by_task_type`, puis appelle `catalog.resolve()` avec les
    trois valeurs. Le projecteur de graphe exige lui aussi une version
    explicite ; aucun chemin ne suppose implicitement `v1`.

    **État runtime constaté au 21 décembre 2026 :** le Scheduler B canonique
    reçoit maintenant un `SchedulerHandlerCatalog` immuable construit
    explicitement par `build_autonomous_scheduler()` depuis les dix types
    `HANDLER_TYPES` du manifeste Love. `Scheduler.__init__()` conserve ce
    catalogue et `Scheduler.resolve_handler_binding()` expose la résolution
    exacte du triplet sans instancier de handler. Cette composition satisfait
    la frontière statique R27 ; elle ne compose encore ni
    `ExplicitSchedulerHandlerFactory`, ni cycle READY/lancement/exécution.

    Ces dix descripteurs restent attachés à
    `GitHubResearchSchedulerCommand` en version 1 et à leurs contrats propres.
    Ils ne sont pas des handlers SDF et ne constituent pas le mapping des
    tâches proposées par le spécialiste. Le type de commande SDF, le handler
    de dispatch cellulaire, les contrats I/O propres aux tâches SDF, le
    provider vérifié, les profils de ressources et le pipeline durable READY
    restent absents du runtime canonique. `handler_admission.enabled=false`
    demeure obligatoire. Les blueprints SDF restent donc bloqués ; aucun
    `ResearchSpecialistPlanBinding`, graphe, visite ou admission ne doit être
    produit à partir de ces dix handlers historiques.


## 18. Déclenchement automatique pré-admission après orientation Copilot

Ce point précise les rôles du déclenchement automatique et supersède les
anciennes descriptions du transfert direct GitExchange → SDF et du relais
d'intake SDF → Poubelle. Le flux actif est strictement
**GitExchange → Poubelle → SDF**. Aucune approbation humaine explicite n'est
requise pour l'analyse scientifique initiale.

1. GitExchange surveille le dépôt, publie les artefacts d'échange et, après
   vérification du candidat Copilot v2 et de son prédécesseur exact
   `server_context`, transmet une requête d'intake typée à Poubelle par
   `ComponentCellAccess.request_cell()` / `CELL_MESSAGE`. Le contrat lie le
   type de candidat, l'artefact, son digest et le commit source à une référence
   de requête déterministe.

2. Poubelle (`component:poubelle`) est le propriétaire de l'intake. Elle
   vérifie la référence de requête, la racine, l'Issue humaine exacte, l'Issue
   de réponse et leur filiation GitHub ; relit le digest humain ; conserve le
   snapshot et les objets/révisions append-only par le composant PostgreSQL
   existant ; puis vérifie le readback exact. Elle retourne à GitExchange un
   reçu corrélé qui atteste uniquement l'intake durable. Ce reçu n'est ni un
   rapport SDF ni une demande d'admission Scheduler.

3. Pour `copilot_orientation`, GitExchange transmet les paramètres
   `approval_state=proposed`, `require_human_approval=false`,
   `analysis_enabled=true` et `scheduler_admission_enabled=false`. Aucune
   approbation humaine ne conditionne l'analyse initiale. L'orientation Copilot
   demande le cadrage scientifique mais ne remplace jamais l'Issue humaine,
   n'autorise pas l'admission Scheduler et ne lance pas d'exécution. Un
   `legacy_server_plan` reste compatible avec l'intake historique mais ne
   déclenche pas l'analyse initiale SDF.

4. Après le readback de l'intake accepté et du snapshot de projet, Poubelle
   construit une `SDFIntakeInvocationRequest` déterministe liée à la révision
   exacte de l'intake, à l'Issue humaine et à son digest, au work package, à
   l'orientation source et à l'artefact sujet. Poubelle persiste l'objet et sa
   révision enfant dans le PostgreSQL cellulaire existant, puis vérifie le
   readback exact.

5. Pour une orientation Copilot v2 seulement, Poubelle envoie ensuite au SDF
   une commande `CELL_MESSAGE` corrélée à `invocation_ref`, après le readback
   vérifié. Le SDF accepte uniquement Poubelle comme émetteur de cette
   invocation. Un rejeu conserve la même identité déterministe ; il ne crée
   pas une seconde invocation. Le SDF relit l'invocation, l'intake et l'Issue
   humaine avec leurs références et digests, puis lance l'analyse initiale
   pré-admission.

6. Le SDF ne reçoit jamais directement le candidat GitExchange et n'envoie
   aucune requête d'intake à Poubelle. Il ne possède ni le processor d'intake,
   ni le resolver d'Issues, ni le reconciler ProjectV2. Il ne doit pas créer
   d'appel direct entre composants. L'orientation Copilot reste un indice
   consultatif que le SDF peut retenir, nuancer ou contredire.

SDF et Poubelle sont deux composants standard indépendants, composés comme
pairs par la composition Gare. Chacun possède sa propre identité, instance et
ComponentProxy ; le SDF n'instancie pas Poubelle et ne contrôle pas son cycle
de vie. GitExchange reste le producteur d'artefacts et l'appelant d'intake ;
Poubelle conserve les responsabilités de lecture Issue, filiation, suivi
ProjectV2, persistance et readback.

Le snapshot de projet conserve `approval_state=proposed` pour représenter
l'état de proposition du projet et préserver le contrat de persistance. Cette
valeur n'est pas une attente d'approbation et ne bloque pas
`SDFIntakeInvocationRequest`. Aucun acteur, reçu ou formulaire d'approbation
humaine n'est exigé pour déclencher l'analyse initiale. Le statut ProjectV2
reste une projection de suivi uniquement.

La commande SDF autorise uniquement l'analyse pré-admission. Les métadonnées
et accusés maintiennent toujours
`scheduler_authorization_granted=false` et
`scheduler_admission_granted=false`. SDF ne crée ni graphe exécutable,
réservation, admission ou lancement. Scheduler B conserve exclusivement le
Registry, les proxies, l'EventBus, le cycle de vie, les réservations,
l'admission et l'exécution ; il applique ses propres politiques et capacités,
indépendamment du déclenchement de l'analyse.

LocalProcess reste un composant standard séparé. Dans la composition
d'intake, son parent hiérarchique est Poubelle ; GitExchange est un appelant
supplémentaire allowlisté. Les deux utilisent leur propre proxy et
`request_cell()`.

Les schémas de persistance et les références historiques Love restent
compatibles avec les données existantes ; ce point ne constitue pas une
migration de schéma. L'analyse SDF peut rester bloquée si le modèle LLM,
l'intention, les données requises ou une dépendance obligatoire ne sont pas
disponibles ; cette indisponibilité doit être persistée et signalée, sans
simuler de résultat ni autoriser Scheduler B.

## 26. Audit exact de compatibilité des handlers SDF — 1er janvier 2027

Le catalogue présent dans Scheduler B ne contient pas encore de binding
utilisable par les tâches SDF. Ce constat est vérifié sur les classes concrètes,
pas déduit de leur nom :

- `HANDLER_TYPES` conserve exactement dix handlers historiques. Les dix
  descripteurs utilisent `GitHubResearchSchedulerCommand`, version 1, et des
  références `capability:github-research.love.*`. Aucun ne déclare
  `INPUT_CONTRACT_REF` ni `OUTPUT_CONTRACT_REF` ; leurs descripteurs exposent
  donc `input_contract_ref=None` et `output_contract_ref=None`.
- `validate_specialist_handler_bindings()` refuse explicitement un handler
  sans les deux contrats I/O avant toute persistance. Aucun mapping vers l'un
  de ces dix handlers ne peut donc devenir valide en fournissant seulement
  `command_type`, `capability_ref` et `contract_version`. Leurs profils de
  ressources existants restent ceux de leurs étapes GitHub Research Love ;
  ils ne sont pas des profils SDF par simple réutilisation de référence.
- `SpecialistTaskRequest` ne porte ni classe Python de commande Scheduler ni
  version de contrat Handler. `SpecialistTaskPlan` exige que chaque tâche
  conserve le `specialist_ref` du plan ; le blueprint SDF exige que ce plan
  appartienne à `specialist:sdf`.
- Les composants Love ne reçoivent pas cette tâche SDF comme une commande
  générique. Le provider concept/affect vérifie que la tâche enfant correspond
  au spécialiste de la visite, et le composant relationnel exige
  `LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF`. Le dispatch attend en outre la
  commande `specialist.visit.execute` propre au composant, son schéma,
  les métadonnées d'admission/réservation Scheduler et le `DataHandle`
  d'entrée conforme. Un forwarding direct de la tâche SDF ne satisfait pas ces
  contrats.

Le raccord manquant est donc un adaptateur post-admission explicite entre la
tâche SDF et la visite de l'exécutant indépendant. Il doit préserver la
référence et la provenance de la tâche SDF, dériver une identité enfant
déterministe pour le spécialiste exécutant, construire la visite et son
enveloppe I/O exacte, adresser le composant par le chemin cellulaire Scheduler
B avec ses DataHandles, puis réconcilier le résultat avec la tâche Scheduler.
Son contrat Handler doit déclarer les deux références I/O, sa clé complète,
son provider, ses politiques timeout/retry et son profil de ressources réels ;
sa fabrique et son exécution doivent être composées dans l'unique Scheduler B.
Ce chemin d'exécution doit rester distinct des dix types historiques de
`HANDLER_TYPES` : ne pas détourner leurs commandes ni changer leur cardinalité.

Tant que cet adaptateur, ses contrats et sa politique de ressources ne sont pas
réellement composés et validés, le blueprint reste `blocked`,
`register_research_specialist_scheduler_graph()` échoue fermé et
`handler_admission.enabled=false` reste inchangé. La présence d'un composant
Love vivant, d'un alias de capability ou d'un profil historique ne prouve ni
un Handler compatible, ni une admission, ni une visite.


27. **Contrat réel des composants exécutants Love :** le catalogue live de
    Gare n'expose actuellement que les capacités, le backend et les identités
    des composants. Il ne constitue pas un contrat de dispatch par tâche.
    L'adaptateur SDF doit respecter les enveloppes effectivement vérifiées dans
    les composants :
    - le composant concept/affect exige une commande
      `specialist.visit.execute` avec son schéma dédié, une visite, une étude,
      une tâche enfant et exactement un `DataHandle` de texte UTF-8 portant
      `LOVE_STUDY_TEXT_SCHEMA`. Il retourne un bloc dont le
      `content_schema` est `LOVE_CONCEPT_AFFECT_RESULT_SCHEMA`, avec une
      enveloppe JSON `LOVE_SPECIALIST_RESULT_SCHEMA` ;
    - le composant relationnel exige son schéma de commande dédié et exactement
      un `DataHandle` JSON `LOVE_RELATIONAL_DYNAMICS_INPUT_DATA_SCHEMA`.
      Le JSON interne doit avoir le schéma
      `LOVE_RELATIONAL_DYNAMICS_INPUT_SCHEMA` et exactement les champs
      `schema`, `subject_text`, `first_visit_result`. Les métadonnées
      `study`, la visite et la tâche enfant restent dans la commande. Le
      résultat est un bloc `LOVE_RELATIONAL_DYNAMICS_RESULT_DATA_SCHEMA`
      contenant l'enveloppe `LOVE_RELATIONAL_DYNAMICS_OUTPUT_SCHEMA` ;
    - les deux composants exigent une source `scheduler:main`, le statut
      `scheduler_admission_status=admitted`, une réservation
      `scheduler-reservation:` et une tâche `scheduler-task:`. Ils ne
      confèrent jamais eux-mêmes l'admission et ne réalisent aucune écriture
      durable du résultat ; ils déclarent explicitement `durable_write_performed=false`.

    `SpecialistTaskRequest` ne porte qu'une référence de contrat d'entrée et
    une de sortie. Le chemin relationnel consomme pourtant un paquet de données
    combinant le texte sujet et le résultat de la visite précédente, tandis que
    les deux composants retournent des enveloppes de résultat en DataHandle.
    Le raccord doit donc spécifier explicitement l'encodage/décodage et la
    conversion entre contrat de tâche, visite enfant et résultat durable ;
    il ne peut pas assimiler les schémas de l'enveloppe, du bloc et du résultat
    métier. Le contrat générique de tâche profonde n'est pas cette conversion.

    Avant tout handler SDF, il faut un contrat d'adaptateur versionné qui fixe
    ces conversions, la filiation parent/enfant, les références de visite et
    de tentative, les limites de blocs, la validation des digests, la
    réconciliation idempotente et la persistance du résultat via les
    composants cellulaires existants. La fabrique, le handler, la politique
    timeout/retry et le profil de ressources doivent ensuite être réellement
    composés dans Scheduler B. Le backend observé reste
    `stdlib_lexical_v1` avec `openvino_used=false` ; il ne prouve pas un
    provider LLM ni une exécution E5. Aucun dispatch pré-admission n'est permis.
