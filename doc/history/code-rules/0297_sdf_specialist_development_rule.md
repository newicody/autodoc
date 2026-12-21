# Règle 0297 — Développement et raccordement du spécialiste SDF

1. Le périmètre courant est le spécialiste `research-scientist:sdf` / `specialist:sdf` uniquement. Les neuf autres handlers restent hors périmètre.
2. Préserver le cycle Copilot fonctionnel : `autodoc-controlled-research.yml`, `autodoc-copilot-orientation.yml`, `server-context.json`, `copilot-orientation.json` et polling Git Exchange. Ne pas le reconstruire ni renommer ses artefacts.
3. SDF instruit, consulte, compare et rapporte. Il ne crée pas de tâche exécutable, n'admet, ne lance et ne publie rien.
4. Scheduler B construit et possède l'unique autorité d'invocation, d'admission, de graphe, de priorité, de lancement et de clôture.
5. Le contrat `SDFResearchGateway` abstrait ne prouve pas l'existence d'une implémentation de production. Une passerelle concrète doit être identifiée et testée avant raccordement.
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

18. Le protocole `SDFResearchGateway` n'est pas une implémentation ; aucun gateway de production n'est déclaré tant qu'une classe concrète et ses routes cellulaires ne sont pas identifiées.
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
49. Toute future cible de `SDFResearchGateway.consult()` doit fournir un destinataire cellulaire actif, le contrat accepté, la corrélation/idempotence, les preuves, la provenance, la règle d'autorisation et le reçu de réponse ; aucun appel direct composant-à-composant.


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
68. Une clé d'idempotence gateway est liée au run, au candidat, à l'opération et au destinataire. Les états prepared, ambiguous et acknowledged restent distincts. Un appel prepared ou ambiguous doit être réconcilié par lecture durable du reçu avec la même clé et le même digest de requête avant toute répétition ; le provider doit dédupliquer cette clé. Un résultat acquitté n'est jamais appliqué ni comptabilisé une seconde fois.
69. Un checkpoint complet conserve la séquence, la révision précédente, la version d'algorithme, le budget/digest, l'ordre du front, les candidats, l'actif, les terminés, les consultations, évaluations, reçus et compteurs. Le front ne doit pas être trié ni reconstruit depuis le Pareto.
70. Les résultats d'un checkpoint doivent correspondre à des reçus gateway acknowledged ; tout candidat non racine doit être justifié par un reçu de variante avec parent et profondeur cohérents. Les compteurs doivent être exactement égaux aux consommations acquittées. Une référence stable de checkpoint réutilisée avec un autre payload est une collision immuable, pas une mise à jour.
71. Un checkpoint intermédiaire ne vaut ni rapport final, ni admission, ni création du graphe Scheduler. L'état `finished` exige un rapport final référencé et aucun candidat actif. Un arrêt sur budget peut conserver dans le front l'ordre des candidats non traités ; seuls `frontier_exhausted` et `depth_budget` exigent un front vide. Le rapport final couvre uniquement les candidats effectivement évalués.
72. Les codecs de récupération produisent des mappings réversibles, un JSON canonique UTF-8 et un digest SHA-256. La lecture réexécute les validations et rejette les mappings non canoniques. Cette couche contractuelle ne prouve pas une persistance ni un readback PostgreSQL.
73. La persistance SDF réutilise le même composant et le même `PostgreSqlCellClient`. `put_sdf_checkpoint()` écrit l'objet immuable, puis la révision-manifeste déterministe, puis relit le bundle exact ; `get_sdf_checkpoint()` revalide le digest et réhydrate le contrat. La révision est le marqueur de commit, pas une transaction atomique de tout le cycle. Aucun nouveau store, schéma SQL, worker, connexion ou Scheduler n'est autorisé.
74. SDFResearchSpecialist.analyze() reçoit désormais SDFRunIdentity, un checkpoint_writer injecté et, en reprise, le dernier checkpoint relu et vérifié par le client PostgreSQL. Il restaure l'ordre du front, l'actif, les terminés, les résultats, les reçus et les compteurs ; il écrit des checkpoints aux frontières d'état et avant/après les appels gateway. L'expert ne crée pas de dépendance SQL et ne charge pas lui-même le checkpoint.
75. Ne fixer aucune cadence de checkpoint, budget opérationnel, timeout, retry, ressource ou coût sans décision métier validée.

76. PostgreSqlCellClient.get_latest_sdf_checkpoint() utilise uniquement context.revision.list et get_sdf_checkpoint() du composant SQL existant. Il exige une chaîne complète de séquences et la relecture exacte du dernier bundle ; il ne choisit jamais simplement la révision la plus récente par date.

77. SDFGatewayOperationResult associe une référence de reçu durable, un digest de réponse recalculable depuis le résultat typé et les compteurs d'usage. SDFResearchGateway.find_receipt() doit rechercher par destinataire, clé d'idempotence et digest de requête. Une absence n'autorise l'appel que si le provider garantit la déduplication sur cette même clé.

78. Un checkpoint v2 conserve started_at et, à la clôture, finished_at. Le report_ref déterministe est lié au run, à la version d'algorithme, au digest du budget et aux contenus évalués. La lecture v1 reste possible ; elle n'autorise pas une reprise avec une autre version d'algorithme.

79. La reprise SDF reste pré-admission et ne confère aucune autorisation de tâche. Le gateway concret, ses destinataires cellulaires réels, la réconciliation des reçus côté provider et le hook d'invocation sous Scheduler B doivent être raccordés et validés avant qu'un parcours SDF de production soit déclaré fonctionnel.


80. Le premier checkpoint d'un run doit être reproductible à référence et entrée identiques. Son `started_at` est ancré dans le `created_at` immuable du candidat racine vérifié ; une nouvelle tentative ne doit pas introduire un timestamp différent sous la même référence de checkpoint.

81. `finished_at` doit être reproductible à état final et reçus identiques. Il est dérivé du dernier timestamp UTC déjà présent dans les candidats, consultations et évaluations acquittés ; ne pas utiliser une nouvelle lecture d'horloge qui rendrait un objet final impossible à rejouer après un commit de révision interrompu.

82. À la réhydratation, recalculer le digest de chaque reçu `acknowledged` depuis les valeurs métier typées présentes dans le checkpoint. Une divergence entre reçu, résultats et compteurs bloque la reprise avant toute opération gateway.

83. Un appel dont l'exécution/réponse est ambiguë doit être réconcilié avec le reçu durable correspondant, sa clé, son destinataire et son digest de requête. Si le checkpoint relu contient déjà un reçu `acknowledged`, ce reçu est l'autorité sur la requête exécutée : ne pas recalculer son digest avec les plafonds restants après consommation, ne pas réappliquer le résultat et ne pas recompter son usage. Pour les états `prepared` ou `ambiguous`, le digest doit rester identique avant tout lookup/réessai ; toute divergence bloque la reprise.
