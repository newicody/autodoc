# Règle 0297 — Développement et raccordement du spécialiste SDF

> **Correction architecturale 117 :** les formulations antérieures de cette
> règle qui prescrivaient SDFResearchGateway, un port Gateway, des appels
> gateway ou leurs reçus spécifiques sont supersédées. Le SDF est un composant
> standard. Il utilise directement les interfaces cellulaires communes via
> son ComponentCellAccess. Les anciens éléments algorithmiques qui portent
> encore ces noms restent à refactoriser et ne doivent pas être raccordés au
> runtime.

1. Le périmètre courant est le spécialiste `research-scientist:sdf` / `specialist:sdf` uniquement. Les neuf autres handlers restent hors périmètre.
2. Préserver le cycle Copilot fonctionnel : `autodoc-controlled-research.yml`, `autodoc-copilot-orientation.yml`, `server-context.json`, `copilot-orientation.json` et polling Git Exchange. Ne pas le reconstruire ni renommer ses artefacts.
3. Le SDF étudie la demande humaine et l'orientation Copilot hint-only, puis développe la solution proposée : il enrichit les rôles, spécialistes, capacités, outils, contextes et plans métier ; il peut construire les blueprints de ses laboratoires. Ces propositions restent pré-admission. Le SDF ne crée pas le graphe Scheduler exécutable, ne réserve, n'admet, ne lance et n'exécute aucune tâche, et ne publie rien sur GitHub.
4. Scheduler B construit et possède l'unique autorité d'invocation, d'admission, de graphe, de priorité, de lancement et de clôture.
5. Le SDF est un composant standard MissiPy. Aucun contrat, port, protocole,
   adaptateur ou runtime Gateway propre au SDF n'est autorisé. Ses échanges
   intercomposants utilisent les interfaces cellulaires communes et les clients
   cellulaires déjà disponibles dans sa composition.
6. Les consultations passent par les composants/proxies cellulaires existants. EventBus transporte contrôle/corrélation/ACK ; DataHandle/memfd transporte les contenus volumineux.
7. Ne pas créer de Scheduler, EventBus, Dispatcher, queue, registry, manager, worker SQL, connexion PostgreSQL, store ou transport parallèle.
8. PostgreSQL reste l'autorité durable et utilise le composant, le binding, la connexion et le `PostgreSqlCellClient` existants.
9. Avant tout nouveau schéma, rechercher les contrats et tables de recherche/scientifique existants. Toute persistance SDF doit être append-only, idempotente et relue depuis SQL.
10. OpenVINO/E5 sert à l'embedding ; il ne doit pas être présenté comme un modèle génératif ou évaluateur sans preuve d'un modèle distinct configuré.
11. Une déclaration de laboratoire, un probe logiciel ou un composant activé ne prouve pas un backend disponible ou raccordé.
12. Les budgets SDF, délais, retry, ressources et charges sont des valeurs métier à valider ; ne jamais les inventer ou recopier depuis les fixtures.
13. Le point exact d'invocation SDF doit être explicite et sous contrôle Scheduler B. Aucun contournement de `handler_admission.enabled=false`.
14. Un résultat n'est terminé qu'après persistance SQL, reçu terminal et readback exact ; le rejeu doit être idempotent.
15. Qdrant est une projection reconstructible, jamais l'autorité du résultat SDF.
16. Avant toute implémentation runtime, terminer l'inventaire des sources, ports, providers, modèles, persistance et preuves de clôture.
17. Distinguer présent, raccordé, testé et validé en exploitation. Aucun statut supérieur n'est inféré d'une classe, d'une configuration ou d'un test isolé.

18. L'ancien code algorithmique qui dépend de `SDFResearchGateway` est
    non conforme et ne doit pas être raccordé. Son remplacement doit intégrer
    les échanges au composant SDF standard avec `ComponentCellAccess`, sans
    créer de port ou de protocole spécialisé.
19. Les `ConfiguredLaboratoryComponent` ne sont que déclaratifs : `load.status=not_connected` et `execution_backend=not_configured` ne peuvent être présentés comme une capacité d'exécution.
20. Les providers natifs Love et le pipeline groupé Love ne sont pas des providers SDF ; ne pas les réutiliser hors de leurs contrats et domaines.
21. `language_models.ini` déclare E5 pour l'embedding ; E5 ne peut être considéré comme modèle d'évaluation ou de génération SDF. `LLMSpecialistAdapter` et `OpenVINOModelProfile(task=generation)` restent des membranes/profils tant qu'un exécuteur de production et le décodage requis ne sont pas raccordés.
22. Les objets SDF n'ont pas encore de sérialisation canonique ni de fonctions métier persist/load/readback ; les primitives génériques SQL ne suffisent pas à déclarer le rapport durable.
23. Le raccordement doit utiliser le Scheduler B et les composants/proxies cellulaires existants ; le runtime tool-bounded de `love_installed_runtime_factory` n'est pas un substitut à la composition OpenRC.
24. Aucun développement runtime SDF ne commence avant validation des entrées/provenances, cibles cellulaires, modèle d'évaluation/variation et contrat de persistance/rejeu.

25. Le contrat SDF est pré-admission. Le runner transactionnel READY ne peut être utilisé qu'après sélection, admission et réservation ; le point d'appel SDF doit être un hook pré-admission appartenant à Scheduler B.
26. `SCHEDULER_RESEARCH_PROPOSAL` reste une proposition non exécutable conservée par le Scheduler ; ne jamais en dériver directement un candidat ou une tâche. L'entrée SDF provient d'une commande `GitHubResearchSchedulerCommand` typée et autorisée, corrélée au work package, au contexte et aux preuves relus.
27. Les bindings historiques `LABORATORY_VISIT_REQUEST` via `Scheduler.emit()`/Dispatcher et `Request.reply` ne remplacent pas le runner transactionnel durable Scheduler B.
28. `SpecialistLaboratoryMessageV2` est un contrat de données ; aucune route SDF n'est considérée présente sans composant destinataire, consommateur réel, protocole accepté et preuve de réponse corrélée.
29. Réutiliser les opérations PostgreSQL génériques `context.object`, `context.relation`, `context.revision` et `context.artifact` avant tout nouveau schéma. Les objets/artefacts sont écrits séparément ; le commit de révision regroupe révision, parents et memberships, mais ne rend pas atomique l'ensemble du cycle SDF ni le CAS. Définir un readback et un rejeu qui détectent les écritures partielles.
30. Le bootstrap groupé existant exige exactement dix handlers. Ne pas y ajouter un onzième handler pour SDF ; respecter son rôle distinct de spécialiste pré-admission.
31. `SDFResearchSpecialist.analyze()` conserve ses candidats, consultations et évaluations en mémoire. Aucun checkpoint durable ni reprise persistante du front d'exploration n'est présent ; cette garantie doit être conçue et testée.
32. Les `SpecialistTaskPlan` et tâches spécialistes disposent déjà de mappings ; les dataclasses SDF ne disposent pas encore d'une sérialisation canonique complète. Ne pas confondre sérialisation imbriquée existante et persistance SDF.

33. `LLMSpecialistAdapter` est une membrane qui requiert un `LLMSpecialistExecutor` injecté ; les tests avec `FakeLLMExecutor` ne prouvent aucun backend de production. `RealOpenVINORuntime` accepte des entrées brutes et ne remplace ni tokenizer, ni décodage de génération textuelle, ni évaluateur SDF.

34. `GitHubResearchLoveExternallyManagedRuntime.run_tick()` revendique/reprend la commande avant d'appeler `SchedulerCanonicalBoundedCycle.run()`. Le cycle charge un snapshot dès son entrée : SDF doit être invoqué après le claim et avant ce premier chargement, sous Scheduler B.
35. La `GitHubResearchSchedulerCommand` ne contient pas de `source_proposal_ref` SDF dédié ni d'avis Copilot explicitement identifié. Déduire la provenance depuis le work package durable relu ; ne pas assimiler arbitrairement `route_candidate_ref`, conversation ou evidence ref à la source.
36. `project_specialist_plans_to_scheduler_graph()` et `register_research_specialist_scheduler_graph()` sont des primitives génériques présentes et testées, mais aucun appel de production n'a été trouvé dans les sources/outils ciblés. Ne pas déclarer leur raccordement OpenRC.
37. Le projecteur attend un `ResearchSpecialistPlanBinding` par plan, un `laboratory_ref`, un mapping explicite capability/version et un handler actif du catalogue avec contrats I/O exacts. Ne pas inventer ces liaisons.
38. Le SDF peut rendre plusieurs candidats Pareto ; seul Scheduler B choisit explicitement le candidat ou ensemble de plans qui sera projeté en graphe.
39. `build_github_research_love_task_graph()` construit 14 étapes spécifiques Love ; ce graphe ne constitue pas le plan SDF générique.
40. `DbApiGitHubResearchLovePostgreSqlContinuationStore.put_initial_graph()` existe sur le store DB-API déjà construit par le port d'adaptateur PostgreSQL partagé. Le `PostgreSqlCellClient` déployé n'expose pas cette opération et le composant PostgreSQL n'a pas d'opération CELL_MESSAGE correspondante.
41. L'inscription initiale doit être exposée par le composant/client PostgreSQL existant et déléguer au store DB-API déjà attaché au binding sur la même connexion ; aucune connexion, aucun store, aucun worker et aucun Scheduler parallèle.
42. Le readback du graphe initial doit vérifier `command_ref`, `scheduler_ref`, `graph_digest` et `durable_revision=1` avant que `SchedulerCanonicalBoundedCycle.run()` ne charge le snapshot et poursuive l'admission.

43. Les `ConfiguredLaboratoryComponent` ne répondent qu'aux demandes de contexte, capacités, probes logiciels et notifications de contexte. Une lecture de métadonnées n'est pas une visite, une recommandation scientifique ou une `SDFConsultation`.
44. Les neuf laboratoires de `config/components.ini` restent `load.status=not_connected` et `execution_backend=not_configured`. `enabled=true` et un probe logiciel positif ne prouvent aucun provider de production.
45. Les cellules `component:specialist-love-concept-affect` et `component:specialist-love-relational-dynamics` n'exécutent que leurs contrats Love ; elles exigent `scheduler_admission_status=admitted` et une réservation. Elles ne sont pas des cibles SDF pré-admission.
46. `SpecialistLaboratoryMessageV2` est contract-only : ne pas inférer transport, route Scheduler, handler ou écriture durable de ses classes de données.
47. `specialist_laboratory_request_codec_0289.py` réhydrate les contrats de visite/tâche existants, pas les messages v2 et pas les objets SDF.
48. SDF peut lire les métadonnées déclarées via `laboratory.context.request`, `laboratory.capabilities.request` et `laboratory.software.request` sur la voie cellulaire Scheduler. Ces lectures ne doivent pas être comptabilisées comme consultations expertes ni transformées en avis/scores inventés.
49. Toute opération intercomposant envisagée par le traitement SDF doit
    utiliser un destinataire de composant standard réellement enregistré, un
    contrat CELL_MESSAGE accepté, la corrélation/idempotence, les preuves,
    la provenance, la règle d'autorisation et un reçu de réponse ; aucun appel
    direct composant-à-composant. Les composants Love ne sont pas des cibles
    de consultation pré-admission.


50. `src/contracts/sdf_specialist_codec.py` fournit maintenant des fonctions `*_to_mapping()` et `*_from_mapping()` pour `SDFPlanCandidate`, `SDFMetricScore`, `SDFCandidateAssessment`, `SDFConsultation`, `SDFSearchBudget` et `SDFSearchReport`. Les fonctions de lecture reconstruisent les contrats et réexécutent leurs validations.
51. `SDFVariantBatch` et `SDFResearchResult` disposent maintenant d'un codec expert distinct et versionné dans `experts.sdf_research_specialist_codec`. Le codec des contrats métier reste séparé dans `contracts.sdf_specialist_codec`.
52. Réutiliser `SpecialistTaskPlan.to_mapping()` et `specialist_task_plan_from_mapping()` pour les plans imbriqués. Ne pas dupliquer le codec canonique des tâches spécialistes.
53. Les codecs A4 couvrent les six contrats métier et les deux valeurs expertes, avec réhydratation des types imbriqués. Le codec de récupération ajoute l'encodage JSON canonique UTF-8 et le digest SHA-256 des mappings d'identité/reçu/checkpoint ; cela ne prouve pas une persistance ou un readback SQL.
54. **État historique A4–A5 :** le premier `report_ref` dépendait des timestamps et n'était pas une clé de rejeu stable. Depuis A7, le `report_ref` est calculé à partir du run, de la version d'algorithme, du digest de budget, des résultats typés et des compteurs. `SDFRunIdentity` reste liée à la commande Scheduler revendiquée, au work package durable relu, à sa référence `source_proposal_ref` exacte, au digest racine de provenance et au scientifique ; l'appelant doit fournir cette provenance validée.
55. `SDFSearchBudget` ne définit que cinq plafonds de compteurs. Les constantes maximales des contrats ne sont pas des budgets opérationnels ; délais, retry, ressources, coûts et règles de facturation doivent être validés séparément.
56. Réutiliser les opérations cellulaires génériques `context.object`, `context.relation`, `context.revision`, `context.artifact` et `context.revision.bundle.read` via le même composant PostgreSQL et le même `PostgreSqlCellClient`. Aucun nouveau store, table, worker ou lien DB direct sans preuve d'un besoin non couvert.
57. Les objets et relations sont immuables et idempotents individuellement ; une référence identique avec payload différent est une collision bloquante. Les objets ne sont pas écrits dans la transaction de révision.
58. `context.artifact.put` écrit les octets CAS avant le descripteur SQL via DataHandle/memfd. CAS et PostgreSQL ne forment pas une transaction commune ; un CAS non référencé n'est jamais une preuve SDF.
59. `context.revision.put` insère la révision, ses parents et memberships dans une transaction, après vérification que chaque `ContextRevisionMembership.object_ref` référence un objet ou un descripteur d'artefact existant. Cette révision peut être le manifeste de commit, pas la preuve que les relations et le cycle complet sont atomiques.
60. `context.revision.bundle.read` doit être suivi d'une comparaison exacte des références, digests, memberships et relations attendus. Pour les artifacts, relire les octets via `context.artifact.get` et valider digest, taille et schéma.
61. Une relation liée à `context_revision_ref` est écrite après la révision. Si elle est requise, son absence rend le bundle incomplet ; le rejeu doit la compléter sans mutation d'un enregistrement existant.
62. Le checkpoint SDF doit préserver la commande/work package, la provenance/digest d'entrée, version de contrat/algorithme, budget et consommations, front ordonné, candidats traités, consultations/évaluations/variantes et opérations acquittées.
63. La reprise repart du dernier checkpoint dont le bundle a été relu exactement. Un checkpoint intermédiaire ne constitue jamais un rapport final ni une autorisation d'admission.
64. Les opérations `consult()`, `assess()` et `propose_variants()` doivent être idempotentes par clé stable et reçu réhydratable. Après interruption, les états prepared/ambiguous imposent un lookup durable par destinataire, clé et digest de requête ; un reçu retrouvé est réappliqué depuis son résultat typé, et une répétition n'est autorisée qu'avec la même clé et la déduplication provider garantie. Si l'issue ne peut pas être prouvée, la reprise reste bloquée ; ne jamais doubler une consultation ou compter deux fois son usage.
65. Aucune cadence de checkpoint, valeur de budget, timeout, retry ou coût n'est inventé dans le code ou la documentation ; les paramètres opérationnels viennent d'une décision métier validée.


66. Les mappings des six contrats du module `contracts.sdf_specialist` sont complétés par les codecs distincts des valeurs experts `SDFVariantBatch` et `SDFResearchResult` dans `experts.sdf_research_specialist_codec`. Les enveloppes de résultats sont versionnées et les valeurs imbriquées réutilisent leurs codecs canoniques existants, dont celui de `ResearchScientist`. Les tests doivent vérifier le round-trip, la stabilité des mappings réémis et le rejet des schémas/identités non canoniques. Cette sérialisation ne prouve ni digest de cycle, ni idempotence, ni checkpoint, ni persistance PostgreSQL, ni raccordement runtime ; ces étapes restent distinctes.


67. Le run SDF est identifié par la commande Scheduler revendiquée, le work package durable exactement relu, sa référence source_proposal_ref exacte, le digest SHA-256 de la racine de provenance et l'identité du scientifique. Ne jamais déduire source_proposal_ref depuis route_candidate_ref, conversation_ref, un avis Copilot ou une evidence ref arbitraire.
68. Une clé d'idempotence d'opération est liée au run, au candidat, à
    l'opération et au destinataire cellulaire. Les états prepared, ambiguous
    et acknowledged restent distincts. Un appel prepared ou ambiguous doit
    être réconcilié par lecture durable du reçu avec la même clé et le même
    digest de requête avant toute répétition ; le destinataire doit garantir
    la déduplication de cette clé. Un résultat acquitté n'est jamais appliqué
    ni comptabilisé une seconde fois.
69. Un checkpoint complet conserve la séquence, la révision précédente, la version d'algorithme, le budget/digest, l'ordre du front, les candidats, l'actif, les terminés, les consultations, évaluations, reçus et compteurs. Le front ne doit pas être trié ni reconstruit depuis le Pareto.
70. Les résultats d'un checkpoint doivent correspondre à des reçus
    acknowledged ; tout candidat non racine doit être justifié par un reçu
    d'opération de variante avec parent et profondeur cohérents. Les compteurs
    doivent être exactement égaux aux consommations acquittées. Une référence
    stable de checkpoint réutilisée avec un autre payload est une collision immuable, pas une mise à jour.
71. Un checkpoint intermédiaire ne vaut ni rapport final, ni admission, ni création du graphe Scheduler. L'état `finished` exige un rapport final référencé et aucun candidat actif. Un arrêt sur budget peut conserver dans le front l'ordre des candidats non traités ; seuls `frontier_exhausted` et `depth_budget` exigent un front vide. Le rapport final couvre uniquement les candidats effectivement évalués.
72. Les codecs de récupération produisent des mappings réversibles, un JSON canonique UTF-8 et un digest SHA-256. La lecture réexécute les validations et rejette les mappings non canoniques. Cette couche contractuelle ne prouve pas une persistance ni un readback PostgreSQL.
73. La persistance SDF réutilise le même composant et le même `PostgreSqlCellClient`. `put_sdf_checkpoint()` écrit l'objet immuable, puis la révision-manifeste déterministe, puis relit le bundle exact ; `get_sdf_checkpoint()` revalide le digest et réhydrate le contrat. La révision est le marqueur de commit, pas une transaction atomique de tout le cycle. Aucun nouveau store, schéma SQL, worker, connexion ou Scheduler n'est autorisé.
74. L'algorithme de recherche hérité reçoit SDFRunIdentity, un
    checkpoint_writer injecté et, en reprise, le dernier checkpoint relu et
    vérifié par le client PostgreSQL. Il restaure l'ordre du front, l'actif,
    les terminés, les résultats, les reçus et les compteurs ; il écrit des
    checkpoints aux frontières d'état et avant/après les opérations externes.
    Cette description est un état du code hérité, pas une autorisation de
    raccorder SDFResearchGateway au composant runtime.
75. Ne fixer aucune cadence de checkpoint, budget opérationnel, timeout, retry, ressource ou coût sans décision métier validée.

76. PostgreSqlCellClient.get_latest_sdf_checkpoint() utilise uniquement context.revision.list et get_sdf_checkpoint() du composant SQL existant. Il exige une chaîne complète de séquences et la relecture exacte du dernier bundle ; il ne choisit jamais simplement la révision la plus récente par date.

77. Les résultats d'opérations externes doivent associer une référence de
    reçu durable, un digest de réponse recalculable depuis le résultat typé
    et les compteurs d'usage. La lecture du reçu est effectuée via l'interface
    cellulaire du destinataire standard. Une absence n'autorise un nouvel appel
    que si le destinataire garantit la déduplication sur cette même clé.

78. Un checkpoint v2 conserve started_at et, à la clôture, finished_at. Le report_ref déterministe est lié au run, à la version d'algorithme, au digest du budget et aux contenus évalués. La lecture v1 reste possible ; elle n'autorise pas une reprise avec une autre version d'algorithme.

79. La reprise SDF reste pré-admission et ne confère aucune autorisation de
    tâche. Les opérations cellulaires envisagées, leurs destinataires standards,
    la réconciliation des reçus et le hook de traitement dans le composant SDF
    doivent être raccordés et validés avant qu'un parcours SDF de production
    soit déclaré fonctionnel.


80. Le premier checkpoint d'un run doit être reproductible à référence et entrée identiques. Son `started_at` est ancré dans le `created_at` immuable du candidat racine vérifié ; une nouvelle tentative ne doit pas introduire un timestamp différent sous la même référence de checkpoint.

81. `finished_at` doit être reproductible à état final et reçus identiques. Il est dérivé du dernier timestamp UTC déjà présent dans les candidats, consultations et évaluations acquittés ; ne pas utiliser une nouvelle lecture d'horloge qui rendrait un objet final impossible à rejouer après un commit de révision interrompu.

82. À la réhydratation, recalculer le digest de chaque reçu `acknowledged`
    depuis les valeurs métier typées présentes dans le checkpoint. Une
    divergence entre reçu, résultats et compteurs bloque la reprise avant
    toute opération externe.

83. Un appel dont l'exécution/réponse est ambiguë doit être réconcilié avec le reçu durable correspondant, sa clé, son destinataire et son digest de requête. Si le checkpoint relu contient déjà un reçu `acknowledged`, ce reçu est l'autorité sur la requête exécutée : ne pas recalculer son digest avec les plafonds restants après consommation, ne pas réappliquer le résultat et ne pas recompter son usage. Pour les états `prepared` ou `ambiguous`, le digest doit rester identique avant tout lookup/réessai ; toute divergence bloque la reprise.

84. `source_proposal_ref` du work package v2 est une identité de provenance, pas une autorité : la calculer uniquement depuis la demande humaine autoritaire (artefact + digest), l'avis Copilot validé (artefact + digest + response_digest), le dépôt, l'origin_frame_id et le ticket_revision_id exacts. Vérifier la concordance du numéro d'Issue et de ces identifiants dans la demande, le manifeste et l'avis. Exiger `trusted=false`, `usable_as_hint=true`, `usable_as_authority=false`, `request_is_authority=true` et `advisory_is_authority=false`. Ne jamais la dériver du route_candidate_ref, d'une conversation ou d'une evidence ref.
85. La persistance de l'intake copie le `source_proposal_ref` dans le même objet SQL immuable et sa révision manifeste. Le texte autoritaire reste en CAS/DataHandle/memfd. La relecture SDF doit utiliser `context.revision.bundle.read` et `context.artifact.get` via le même PostgreSqlCellClient construit sur un accès cellule de composant avec `supports_artifact_streams=True`. Le client Scheduler-only ne transporte que le JSON et doit être refusé avant lecture CAS. Valider le contrat de révision, les memberships exacts, l'objet JSON canonique, la provenance, le descripteur CAS, le DataHandle, les octets, la taille et le digest. Aucun nouveau store, worker, schéma SQL, connexion ou client n'est ajouté.
86. Un snapshot d'intake relu n'est ni une invocation SDF ni une admission.
    Tant que le hook pré-snapshot de `run_tick()` n'injecte pas le work
    context et les données de reprise vérifiées, et que les échanges
    cellulaires réellement nécessaires ne sont pas prouvés, l'algorithme
    hérité ne doit pas être appelé en production. L'avis Copilot reste
    consultatif et `handler_admission.enabled=false` reste inchangé.

87. Le corps archivé par l'intake SDF doit être exactement `authoritative_request.body` du work package vérifié ; `study.subject_text` ne peut pas substituer, tronquer ou enrichir la demande humaine. Conserver son SHA-256 dans le payload SQL, les métadonnées de l'objet et de la révision, puis le comparer au descripteur CAS et aux octets reçus par memfd. Le texte intégral reste dans le CAS, jamais dupliqué dans le JSON d'autorité.

88. Un intake destiné au cadrage SDF ne doit pas être persisté sans `source_proposal_ref` vérifié. Si l'avis Copilot manque, la référence reste `None` et la construction de l'intake échoue explicitement ; ne pas créer un snapshot durable que `SDFRunIdentity` ne pourrait pas ancrer.

La référence vérifiée est matérialisée sous la forme `copilot-proposal:<sha256>` par `build_copilot_source_proposal_ref()` pour le work package corrélé v2 et par `build_copilot_orientation_source_proposal_ref()` pour l'orientation post-contexte v1. Le préfixe commun n'autorise pas à confondre les contrats : chaque constructeur doit être appelé et vérifié avec les champs et digests propres à son schéma.
89. Le work package corrélé v2 fondé sur `github-advisory` et le work package d'orientation post-contexte v1 fondé sur `copilot-orientation` + `server-context` sont deux contrats distincts. Chaque `source_proposal_ref` est calculé et vérifié selon son schéma exact ; ne jamais convertir l'orientation en ancien avis, ni déduire une identité d'un `route_candidate_ref`, d'une conversation ou d'une evidence ref.

90. `copilot-orientation.json` est une proposition non autoritaire. Elle reste liée au `server-context` exact par références et digests, et ne remplace jamais le texte de l'Issue humaine. Une reformulation ne devient une nouvelle demande faisant autorité qu'après création ou approbation humaine explicite d'une Issue/révision GitHub distincte, avec son propre `request_artifact_ref`, son digest et sa filiation. L'original reste immuable ; Copilot ne peut pas s'auto-approuver.

91. Le work package d'orientation peut être persisté comme proposition `proposal_only` et transmis avec son `source_proposal_ref`, mais cela ne vaut ni acceptation de la reformulation, ni invocation SDF, ni création de graphe, ni admission. Le SDF doit recevoir une demande humaine acceptée et un snapshot PostgreSQL/CAS relu ; Scheduler B reste seul autorisé à admettre et lancer.
92. L'Issue source peut recevoir une projection d'activité ProjectV2 gérée par MissiPy. Le producteur `templates/github/scripts/build_autodoc_authoritative_request.py` via `normalize_authoritative_issue_body()` et le lecteur serveur doivent retirer de façon identique uniquement le bloc délimité `missipy:project-activity:v1`. Le producteur conserve le timestamp d'origine dans `request_revision_timestamp`, transporté par l'avis initial et `server-context`; le lecteur l'utilise comme timestamp de révision explicite. Pour les anciens artefacts sans ce champ, il essaie `created_at` puis `updated_at` et ne retient que la date qui reconstitue exactement le `request_artifact_ref` initial. Conserver cet horodatage dans le snapshot durable ; ne jamais remplacer le titre ou le corps, ni accepter une modification humaine qui ne correspond pas au digest. Les marqueurs ambigus ou un contenu humain après le bloc géré sont refusés. Les labels et l'état courant ne font pas partie de cette identité immuable.
93. Pour un `orientation_work_package.v1`, le loader d'intake doit relire l'artefact source Issue référencé dans `ContextRevision.evidence_refs` via le même composant PostgreSQL et le même chemin CAS/DataHandle/memfd. Il vérifie le descripteur SQL, le handle, le digest et la taille des octets, puis recalcule le `request_artifact_ref` à partir du dépôt, du numéro d'Issue, du titre, du corps humain normalisé et du `request_revision_timestamp`. Le snapshot doit correspondre à la demande et au corps du sujet relu. Une référence ou un digest conservé uniquement dans le JSON de provenance ne suffit pas pour le handoff SDF.
94. Le work package d'orientation conserve `root_issue_ref`, `source_issue_ref` et `result_issue_ref` dans l'espace de filiation `github-frame:<repo>/issues/<n>`. Le `LoveStudyRequest.source_issue_ref` utilise le contrat métier `github-issue:<repo>#<n>`. Ne jamais réaffecter un même identifiant de variable d'un espace à l'autre ni substituer l'une de ces références à l'autre ; aucune équivalence par suffixe ou numéro seul n'est une preuve de filiation.

95. Le point d'entrée de relecture durable est `load_github_research_love_intake_cellular()` : il reconstitue le work package depuis PostgreSQL et le CAS via le composant cellulaire, vérifie les memberships, les digests et la proposition source avant tout handoff. Il ne déclenche ni analyse SDF ni admission Scheduler B à lui seul.

96. L'acceptation humaine explicite est obligatoire avant qu'une reformulation Copilot devienne une demande faisant autorité pour le cadrage SDF. Elle doit être matérialisée par la création ou l'approbation humaine d'une Issue/révision GitHub distincte, avec son propre artefact, digest et lien de filiation. La persistance d'un work package `proposal_only`, sa relecture PostgreSQL/CAS ou l'avis Copilot ne valent jamais acceptation ; Copilot ne peut pas s'auto-approuver.

97. **Correction de responsabilité — construction des laboratoires :**
le SDF construit lui-même les laboratoires adaptés à chaque recherche. Il
assemble les capacités, composants exécutants standard, providers réellement
disponibles, contrats I/O, budgets, contraintes et dépendances nécessaires.
La Gare ne construit aucun laboratoire : elle compose uniquement les
spécialistes racines et les composants standard possédés par chacun. Cette
règle ne transforme pas le SDF en scheduler ni en autorité de lancement.

98. Un laboratoire construit par le SDF est une composition métier propre à
un work package. Ses composants/providers sous-jacents restent des composants
MissiPy distincts, chacun derrière son `ComponentProxy`, avec cycle de vie
sous Scheduler B. Le SDF ne crée aucun proxy, Registry, EventBus, queue,
worker, store ou Scheduler et n'appelle jamais directement une méthode d'un
autre composant. Toute requête emprunte `CELL_MESSAGE` et DataHandle/memfd.

99. Le résultat SDF doit associer sans ambiguïté chaque
`SpecialistTaskPlan` à un `laboratory_ref`, une capability/version, les
contrats I/O et les composants/providers concernés afin de construire le
`ResearchSpecialistPlanBinding` existant. Cette association est une
proposition pré-admission. Scheduler B contrôle le HandlerCatalog, projette
le graphe, décide et admet ; le SDF ne réserve ni ne lance une visite.

100. Les neuf `ConfiguredLaboratoryComponent` du catalogue actuel exposent
seulement contexte, capacités déclarées et probes logiciels ; avec
`load.status=not_connected` et `execution_backend=not_configured`, ils ne
sont pas des providers d'exécution. Une composition SDF peut les consulter
pour connaître le catalogue, mais ne doit pas présenter cette lecture comme
consultation experte, disponibilité prête ou résultat de laboratoire.

101. Le composant SDF ne possède aucun Gateway, y compris sous forme de
port ou de Protocol interne au moteur métier. Il utilise ses interfaces
cellulaires communes, ses clients standards déjà composés et les contrats
CELL_MESSAGE/DataHandle/memfd existants. L'ancien `SDFResearchGateway`
présent dans `src/experts/sdf_research_specialist.py` est non conforme et
doit être retiré lors de la refactorisation de l'algorithme ; il ne doit pas
être raccordé. Le statut du traitement reste
`sdf_analysis_not_connected` tant que cette refactorisation et son
intégration au composant SDF standard ne sont pas achevées.

102. Chaque spécialiste qui utilise E5 possède un composant E5 standard
dédié et ses propres profils/configuration/mémoire/cycle de vie. E5 n'est
pas un service global mutualisé ni un composant par type de mémoire. Chaque
modèle génératif activé possède sa propre instance `LLMAccessComponent`,
racine indépendante de Scheduler B, enregistrée sur l'EventBus partagé, avec
son runtime, son BackendRegistry et son InferenceAdapter dédiés. Aucun
composant ne possède son propre ComponentProxy. Tous les spécialistes racines de la Gare peuvent
l'adresser par CELL_MESSAGE/EventBus ; le SDF est le premier consommateur,
pas son propriétaire. Qdrant est un composant de service partagé, raccordé
par un binding réel et un authorizer PostgreSQL cellulaire ; il n'est pas
instancié par spécialiste.

103. Réutiliser les briques existantes
`MultilingualE5SmallPipelineFactory`,
`LoveOpenVinoE5AsyncQueryAdapter`,
`LoveQdrantHybridQueryAdapter`,
`LoveQdrantLiveAnalysisProjection` et
`QdrantClientProjectionExecutor`. Le compositeur historique
`love_tool_bounded_installed_runtime_composer_0287.py` ne doit pas être
réutilisé comme composition complète, car il crée un Scheduler distinct.
Les adapters doivent être récupérés derrière les composants cellulaires
canoniques, pas réécrits en parallèle.

104. Le composant Qdrant existant accepte actuellement un espace vectoriel
fixe par binding. La composition cible reste un seul composant Qdrant partagé
qui sait sélectionner les collections/espaces compatibles à partir de
l'identité E5 complète ; une dimension identique ne suffit pas. L'extension
multi-espace doit être étudiée dans le moteur existant et ne crée pas un
composant Qdrant par profil.

105. Le composant racine SDF découvre maintenant le catalogue des neuf
laboratoires par `ComponentCellAccess.request_cell()`, en adressant
`laboratory.context.request` à chaque composant standard. Le snapshot vérifie
l'identité source/destination, le schéma et les références composant/laboratoire,
l'autorité Scheduler, les capacités déclarées, les sondes logicielles, les
compteurs, l'état de configuration et le digest. Les réponses manquantes,
incohérentes ou contenant des blocs binaires inattendus sont marquées en échec ;
les blocs inattendus sont libérés.

106. Cette lecture est un inventaire cellulaire en mémoire, non la construction
d'un laboratoire, une consultation experte ou une autorisation d'exécution.
Chaque sonde reste descriptive et `execution_eligibility=not_proven`.
L'inventaire ne produit aucun `ResearchSpecialistPlanBinding` et n'active
aucun provider. Scheduler B conserve l'admission et l'autorité d'exécution.

107. La prochaine étape est de construire, dans le graphe métier du SDF, des
blueprints de laboratoire à partir des besoins des plans et de l'inventaire,
puis de relier leurs composants/capacités à des `task_type_ref`,
`capability_ref`, versions et contrats I/O réellement présents dans le
HandlerCatalog. Tant que ce mapping/provider n'existe pas, aucun binding
d'exécution n'est fabriqué et les tâches restent bloquées.

108. **Composants indépendants :** Relay, Kiosk et Metro Opera sont des composants standard indépendants. Aucun n'est instancié ni possédé par le SDF. Relay fournit des capacités d'équipement, Kiosk expose le catalogue immuable des composants/capacités disponibles et Metro Opera fournit ses services propres. Le SDF les utilise via leurs interfaces cellulaires lorsqu'ils sont nécessaires ; leurs identités, fabriques, cycles de vie et composition restent indépendants. Une nouvelle capacité validée peut produire une nouvelle version immuable du Kiosk sans altérer les versions précédentes.

109. **Utilisation de Metro Opera :** le SDF peut utiliser Metro Opera pour ses propres besoins d'initialisation, d'apprentissage ou de traitement, sans en devenir propriétaire. Il peut proposer son utilisation par un spécialiste descendant lorsque les contrats et autorisations le permettent ; cette utilisation n'est pas héritée implicitement.

110. **Bibliothèque indépendante :** c'est un composant standard autonome, extérieur aux laboratoires. Elle enrichit et entretient ses propres registres, accepte des connaissances volumineuses et répond aux requêtes des composants via le BusEvent/CELL_MESSAGE canonique. Elle n'est ni une sous-partie d'un laboratoire ni un élément de Relay, Kiosk ou Metro Opera. Une mise à jour pertinente peut influencer le contexte d'une inférence via les mécanismes existants de révision et d'impact ; elle ne modifie jamais silencieusement le lot déjà engagé et n'introduit aucun gestionnaire de contexte parallèle.

111. **INI et apprentissage sont séparés :** les INI déclarent les composants validés, leurs références de fabrique et leur disponibilité dans l'infrastructure. Ils ne décrivent pas à eux seuls leur initialisation et ne stockent pas les paramètres, méthodes ou préférences appris par un spécialiste. Les paramètres appris restent dans l'environnement d'apprentissage et de mémoire du spécialiste ; ils sont consommés par ses factories/clients lors des traitements selon les contrats existants.

112. Les paramètres d'un laboratoire peuvent influencer le contexte et les paramètres d'utilisation de son spécialiste, notamment la représentation des solutions, les axes de recherche, les hypothèses, les méthodes et la manière d'utiliser les outils. Cette influence est une composition de contextes versionnés ; elle ne modifie ni l'identité ni les capacités autorisées du spécialiste.

113. **État initial machine :** réutiliser le flux existant `ServerComponentStateSnapshot` → `GitExchangeServerProcessor` → `server_context`. Les composants propriétaires restent les sources de leurs observations, notamment `LinuxHardwareCollector` et `KernelTelemetry`. Il n'existe pas de nouvelle autorité d'état machine à introduire : actualiser les producteurs/contextes existants et la collecte Git Exchange. Ne pas transmettre les contrats détaillés ni les contextes internes dans le premier état destiné à Copilot.

114. **Périmètre du premier SDF fonctionnel :** utiliser les composants indépendants Relay, Kiosk et Metro Opera via leurs interfaces existantes, raccorder l'accès LLM et l'apprentissage/mémoire propres au SDF, puis faire traiter par le SDF la proposition Copilot et produire un plan métier structuré et traçable. La réalisation d'un laboratoire exécutable et de ses providers logiciels est une phase ultérieure ; la Bibliothèque est indépendante et son développement est également différé. Ne pas rendre ces réalisations artificiellement préalables à l'analyse initiale du SDF.

115. Le LLM est un outil d'analyse et de proposition, pas une autorité de preuve. Toute sortie structurée est validée contre les contrats, les références, les capacités et les provenances disponibles. Un modèle `experimental` doit rester explicitement expérimental. Les budgets, timeouts, coûts et politiques de reprise restent explicites et ne sont jamais inventés.

116. Le binding et `generate_with_llm()` ne prouvent pas que l'intake utilise le LLM : `on_cell_message()` doit rester sans appel génératif tant que le modèle SDF, l'opt-in expérimental, le délai et le budget d'appels ne sont pas explicitement configurés, et que le contrat de sortie structuré, la persistance SQL du résultat, le readback et le traitement des générations ambiguës ne sont pas implémentés. Ne jamais reprendre un timeout d'un autre composant, traiter une sortie LLM comme preuve ou relancer automatiquement une génération dont l'issue durable est inconnue.


## 117. Addendum correctif — suppression de l'exception Gateway SDF

Les points 5, 18, 49, 68, 70, 74, 77, 79, 82, 86 et 101, ainsi que toutes
les prescriptions antérieures de cette règle qui demandent ou autorisent
SDFResearchGateway comme port interne, sont **supersédés**. Le composant SDF est un composant MissiPy standard. Il ne
possède aucun protocole ou port Gateway propre au SDF, même si ce port est
présenté comme interne à un moteur métier.

Le traitement scientifique et les échanges intercomposants relèvent du
composant SDF existant. Celui-ci utilise son ComponentCellAccess fourni par
son ComponentProxy, ainsi que les clients cellulaires standards déjà
composés. Les échanges suivent les contrats CELL_MESSAGE existants, avec
corrélation et DataHandle/memfd pour les contenus. Aucun adapter/port
spécifique ne doit se substituer à ces interfaces.

Le protocole SDFResearchGateway et la dépendance correspondante de
SDFResearchSpecialist dans src/experts/sdf_research_specialist.py sont
une implémentation héritée non conforme à cette décision. Ils ne doivent pas
être raccordés au runtime SDF. Ils restent à retirer/remplacer lors de la
refactorisation de l'algorithme de recherche ; l'analyse SDF demeure
sdf_analysis_not_connected tant que ce travail et ses tests ne sont pas
terminés. Cette correction n'autorise ni nouvelle classe de passerelle, ni
nouveau runtime, ni nouvel objet de gestion.

Le composant SDF ne doit pas appeler les composants Love pour une consultation
pré-admission : leurs opérations d'exécution demeurent derrière l'admission et
la réservation de Scheduler B. La première analyse SDF doit se limiter aux
capacités existantes réellement disponibles et vérifiées, notamment les
interfaces cellulaires LLM, E5, mémoire et services indépendants prévus par
l'architecture.


## 118. Poubelle — composant indépendant d'intake GitHub et déclenchement SDF

Poubelle (`component:poubelle`) est un composant standard indépendant. La
Gare compose SDF et Poubelle comme deux composants pairs ; Scheduler B
enregistre chacun derrière son propre `ComponentProxy`. Le SDF ne crée pas
Poubelle, ne possède pas son instance et ne contrôle pas son cycle de vie.
Les deux composants communiquent exclusivement par leurs interfaces
cellulaires et l'EventBus commun du Scheduler B.

GitExchange conserve la surveillance des artefacts du dépôt et la publication
des contextes d'échange. Lorsqu'il détecte un artefact canonique, il adresse
au SDF un candidat corrélé par `ComponentCellAccess.request_cell()`.
GitExchange ne possède pas les opérations GitHub d'Issue intake, le resolver
GraphQL de filiation, le lecteur REST d'Issues ni le reconciler ProjectV2.

Le SDF décide quand déclencher l'intake et adresse alors à Poubelle une
commande `poubelle.intake.prepare` par `request_cell()`, avec les références,
digests, cycle et paramètres de collecte. Le flux est obligatoirement
`GitExchange → SDF → Poubelle`. Aucun appel direct d'une méthode Python
d'un composant pair n'est permis.

Poubelle possède et exécute les opérations GitHub nécessaires à l'intake :
lecture REST/GraphQL, vérification de la filiation native des Issues, contrôle
de la demande humaine et des artefacts, intégration ProjectV2 de suivi,
persistance append-only et readback PostgreSQL/CAS. Elle utilise LocalProcess
uniquement via son interface cellulaire pour les sous-processus GitHub
allowlistés ; elle ne lance pas elle-même de shell ou de processus.

Poubelle retourne au SDF un reçu corrélé qui identifie la proposition, son
Issue racine/source/résultat, son cycle, ses références de snapshot/révision,
ses digests et le readback vérifié. Un état `approval_state=proposed` reste une proposition durable pour le
suivi et la traçabilité ; il ne constitue pas une barrière d'approbation. Dès
que l'intake accepté et l'invocation déterministe ont été persistés puis relus
exactement, Poubelle transmet l'invocation au SDF par CELL_MESSAGE.
Aucune approbation humaine explicite ne précède cette première analyse. L'Issue
humaine relue, son corps et son digest restent l'autorité ; l'orientation
Copilot reste consultative. Si une reformulation Copilot doit devenir une
nouvelle demande faisant autorité, elle exige une nouvelle Issue ou révision
adoptée par l'humain, conformément au point 90.

LocalProcess reste un composant standard distinct. Son parent hiérarchique
actuel est Poubelle ; GitExchange est déclaré comme appelant additionnel
autorisé, conformément à la règle 0289. Le parent décrit la hiérarchie et
les ressources ; il ne remplace jamais l'allowlist des appelants.

Aucun nouvel EventBus, Registry, Scheduler, proxy, worker, queue ou runtime
n'est introduit. Scheduler B conserve la composition, le cycle de vie,
l'admission, les réservations et le lancement. Le contrat complet est défini
par les règles 0289 et 0297 et par
`doc/architecture/SDF_FIRST_JET_FINALIZATION_PLAN_0307.md`.


## 119. Persistance des résultats d'opérations de recherche SDF

Le composant SDF persiste un résultat d'opération typé dans un objet de contexte
immuable et une révision-manifeste déterministe du PostgreSQL existant, indexés
par la clé canonique liée au run, à l'opération, au candidat et au destinataire.
Il réutilise `context.object.put`, `context.revision.put` et
`context.revision.bundle.read` via le `PostgreSqlCellClient` existant. La
lecture revalide l'identité, le contenu JSON canonique, les digests, les
compteurs d'usage et les codecs contractuels/experts versionnés. Aucun store,
table, worker, connexion ou runtime supplémentaire n'est ajouté.

Ce reçu local prouve uniquement que le résultat reçu par SDF a été persisté
puis relu exactement ; il ne prétend pas prouver l'exécution d'un destinataire
externe lorsque le SDF s'interrompt avant cet enregistrement. L'intention
ambiguous reste dans le checkpoint précédant l'appel. Si aucun résultat SDF
durable n'est retrouvé à la reprise, l'opération reste bloquée : aucun nouvel
appel ni double comptage ne sont autorisés. Ce mécanisme de persistance ne
raccorde pas à lui seul les callbacks, ne fournit pas de destinataire de
consultation et ne valide aucun budget opérationnel.

## 120. Parcours de recherche SDF raccordé au composant

Après le readback réussi de l'analyse initiale, le composant SDF lance le
moteur de recherche métier via ses opérations internes et son
`ComponentCellAccess`. Les consultations utilisent le contrat
`laboratory.research.consult`, corrélé par run, candidat et laboratoire.
Chaque cellule configurée renvoie un résultat typé : les implémentations sans
provider scientifique répondent explicitement `partial` avec un résultat vide
et la raison `research_provider_not_configured`, ou `unavailable` si le
laboratoire est désactivé ou mal configuré. Un résultat `empty` n'est valide
que si une consultation scientifique a réellement été exécutée ; un résultat
`complete` exige des références d'évidence. Aucune de ces réponses ne
confère une autorisation d'exécution. Les spécialistes Love restent exclus de
cette phase pré-admission conformément au point 117.

L'évaluation et les variantes utilisent le LLM configuré et qualifié selon les
règles existantes. L'évaluation reprend strictement chaque critère de réussite
du candidat ; chaque score déclare sa direction `maximize` ou `minimize` et
ne peut citer que les références de l'Issue humaine, du sujet source et de
l'intake vérifié. L'analyse initiale et l'orientation Copilot restent des
propositions, jamais des preuves. Les variantes peuvent uniquement améliorer
les objectifs, contraintes et critères
des tâches existantes ; elles préservent les spécialistes, contrats, capacités,
dépendances, proposition source et filiation parent-enfant. Elles ne créent
aucune tâche exécutable.

Le lancement de `SDFResearchSpecialist.analyze()` exige les cinq valeurs
explicites de `SDFSearchBudget` : `max_candidates`, `max_depth`,
`max_model_calls`, `max_consultations` et `max_tool_calls`. Les valeurs par
défaut initiales sont déclarées dans `[specialists][sdf][research]` de
`config/components.ini` : respectivement `8`, `2`, `16`, `12` et `8`.
Ce sont des plafonds métier prudents pour la recherche pré-admission ; ils
sont configurables et ne constituent ni des budgets d'exécution Scheduler B,
ni des garanties de consommation. Une section absente laisse l'analyse
initiale disponible mais place la recherche en attente avec le statut
d'invocation `blocked` et la raison `sdf_search_budget_not_configured`.
Une section partielle ou une valeur non-positive est refusée. Aucun budget
n'est déduit des tests, des maxima contractuels ou d'un autre composant.

Les trois opérations utilisent les clés d'idempotence et la persistance SQL
existantes. Le checkpoint complet est écrit et relu avant la suite ; une
opération ambiguë sans reçu durable bloque la reprise au lieu d'être répétée.
Le rapport est reconstruit de manière déterministe depuis le checkpoint
terminal relu, qui conserve les candidats, consultations, évaluations,
frontière de Pareto et `report_ref`. L'accusé cellulaire vers Poubelle expose
ce rapport et sa révision de checkpoint. La fin de ce parcours ne crée ni
graphe exécutable ni admission : Scheduler B conserve cette autorité.



## 121. Premier provider de consultation scientifique réel — mathématiques

Le laboratoire `laboratory:mathematics` déclare explicitement
`consultation_provider = sympy-symbolic-v1` dans
`config/components.ini`. Ce provider utilise uniquement le module SymPy
détecté par la sonde logicielle déjà déclarée. Il est invoqué par le
`CELL_MESSAGE` de consultation existant, à l'intérieur du composant du
laboratoire ; il ne crée ni composant, ni proxy, ni worker, ni scheduler, ni
passerelle, ni store.

Le sous-contrat accepté pour `mathematics.symbolic` est une tâche dont
`objective` commence exactement par `sympy.simplify:`, suivi d'une
expression composée de nombres réels, symboles, parenthèses et opérateurs
`+`, `-`, `*`, `/`, `**`. L'expression est analysée comme AST et
reconstruite avec les primitives SymPy ; aucun `eval`, appel de fonction,
attribut, import ou sous-processus n'est permis.

Le provider exécute une simplification symbolique réelle et incorpore le
payload de calcul canonique à la consultation persistée. La référence
`laboratory-evidence:<sha256>` est le digest de ce payload. Le résultat
reste toujours `partial` : cette opération ne vérifie pas à elle seule tous
les critères de réussite de la tâche, ne constitue pas une preuve formelle et
ne confère aucune éligibilité d'exécution. Une expression absente ou hors
grammaire reste partielle sans analyse ni évidence ; SymPy absent ou
inchargeable produit `unavailable`. Les autres laboratoires gardent leur
réponse honnête `partial`/ `unavailable` tant qu'aucun provider propre à
leur domaine n'est réellement raccordé.


## 122. Sélection des consultations selon le catalogue réellement relu

Le SDF ne sollicite plus l'ensemble des laboratoires par ordre fixe. Après
lecture cellulaire et validation du snapshot courant, il associe chaque tâche
aux seules entrées dont la liste de capacités déclarées contient exactement
la capability demandée par cette tâche. La correspondance est stricte :
aucune correspondance par préfixe, nom de domaine, sonde logicielle ou
supposition sémantique n'est admise.

Les laboratoires sont parcourus dans l'ordre canonique
`SDF_LABORATORY_COMPONENT_REFS`, quelle que soit l'ordre des tâches ou des
réponses. Chaque laboratoire ne reçoit que les tâches correspondant à ses
capacités déclarées. Une entrée absente du snapshot (échec de lecture,
identité invalide ou contexte non vérifié) ne peut pas être sollicitée.
Une entrée désactivée mais encore identifiée par son catalogue peut être
consultée afin qu'elle retourne explicitement `unavailable`.

Le budget `max_consultations` s'applique après cette sélection et limite le
nombre de laboratoires effectivement contactés. Le composant expose
séparément la liste des références de laboratoires configurés et les cibles
effectivement consultées ; l'existence d'un profil ou d'une capability
déclarée ne constitue toujours ni un provider actif ni une éligibilité
d'exécution. Aucun binding Scheduler ou graphe de tâches n'est créé par
cette sélection.


## 123. Persistance des références d'évidence de consultation

La révision SQL d'une opération `consult` conserve l'union ordonnée sans
doublons des références d'évidence du candidat et des références d'évidence
retournées par chaque consultation typée. Le corps immuable de l'opération
conserve en parallèle les consultations complètes, leurs méthodes, statuts,
contraintes et résultats. Ainsi, les preuves produites par un provider
consultatif restent reliées à la révision SQL de l'opération, sans être
confondues avec les preuves humaines autorisées pour l'évaluation SDF.
