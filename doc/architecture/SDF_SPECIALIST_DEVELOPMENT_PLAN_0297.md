> **Statut : document historique, non normatif pour la reprise en cours.** Les
> prescriptions de ce plan relatives à SDFResearchGateway, aux reçus
> Gateway et à l'implémentation d'un port propre au SDF sont supersédées par
> la règle 0297, point 117, et par
> `SDF_FIRST_JET_FINALIZATION_PLAN_0307.md`. Ne pas utiliser ce document
> pour concevoir ou raccorder une Gateway. Le code algorithmique qui conserve
> cette dépendance reste à refactoriser avant la reprise de l'analyse SDF.
# Plan de développement du spécialiste SDF — 0297

> **Ordre de livraison :** ce plan conserve les exigences techniques propres
> au SDF. La priorité de livraison est définie par
> [FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md](FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md) :
> finaliser un premier parcours fonctionnel complet avant d'étendre le SDF à
> plusieurs spécialistes et laboratoires.

## 1. Objet et périmètre

Ce plan transforme l'inventaire d'architecture 0296 en séquence de développement concrète pour terminer le premier spécialiste scientifique SDF, identifié par `research-scientist:sdf` et `specialist:sdf`.

Le périmètre courant est strictement limité à ce spécialiste et à ses raccordements nécessaires. Les neuf autres handlers du catalogue décrivent le pipeline cible ; ils ne sont pas à créer dans cette tranche. L'échange Copilot de contexte plateforme est déjà fonctionnel et doit être préservé, avec ses workflows et artefacts réels.

Le SDF instruit une proposition, explore et compare des plans, consulte des capacités existantes et remet un rapport scientifique traçable au Scheduler B. Il ne crée pas lui-même de tâches exécutables, n'admet rien, ne lance aucun travail de laboratoire et ne publie rien sur GitHub.

## 2. État de départ constaté dans les sources

L'audit source détaillé est maintenu dans [SDF_SPECIALIST_WIRING_AUDIT_0297.md](../history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md). Il confirme que le moteur et les contrats sont présents, mais qu'aucun gateway concret SDF n'est trouvé, que les laboratoires génériques restent déclaratifs et que Scheduler B ne compose pas SDF.

### 2.1 Déjà présent

- `src/contracts/sdf_specialist.py` définit les contrats immuables de candidats, scores multidimensionnels, évaluations, consultations, budgets de recherche et rapports.
- `src/experts/sdf_research_specialist.py` implémente la boucle d'exploration bornée, la validation des réponses de passerelle, les compteurs d'utilisation et la frontière de Pareto.
- Le spécialiste reçoit une identité durable `ResearchScientist` et impose `research-scientist:sdf`.
- Le spécialiste dépend du protocole `SDFResearchGateway`, injecté ; il ne possède ni transport, ni registre, ni Scheduler, ni persistance.
- `build_autonomous_scheduler()` construit Scheduler B, EventBus, Registry et les composants déclarés ; dans la composition relue, SDF n'est pas encore construit ni enregistré.
- `config/components.ini` déclare les laboratoires et leurs logiciels/probes. Une déclaration de capacité ou la présence d'un exécutable ne constitue pas un backend de laboratoire opérationnel.
- La composition OpenRC et le provider runtime existant réutilisent des ports déjà composés. Le provider manuel ne reconstruit pas un Scheduler ni des composants.
- La configuration conserve `execution_components =` vide. Cette valeur est volontaire tant que les providers métier réels ne sont pas identifiés et validés.
- Le transport Copilot existant utilise `autodoc-controlled-research.yml`, `autodoc-copilot-orientation.yml`, `server-context.json` et `copilot-orientation.json`. Git Exchange poll le dépôt Git, vérifie et persiste l'intake, puis pousse directement au SDF le payload de l'Issue humaine transformée par `CELL_MESSAGE`. Le SDF ne poll pas d'intake ; l'orientation Copilot reste consultative et ne vaut pas autorisation d'exécution.

### 2.2 Non démontré / bloquant

L'audit précis distingue les mécanismes génériques déjà disponibles des raccordements SDF absents. Les composants déclaratifs des laboratoires annoncent explicitement `load.status=not_connected` et `execution_backend=not_configured`. Les providers natifs identifiés sont spécialisés Love et ne satisfont pas le protocole SDF.

- Aucun `SDFResearchGateway` de production n'a été identifié dans les fichiers de composition inspectés ; le protocole abstrait seul ne permet pas de consulter les laboratoires ou modèles.
- Aucun raccord SDF n'apparaît dans le corps inspecté de `build_autonomous_scheduler()`.
- Le SDF reçoit désormais le payload Issue transformé dans son événement cellulaire ; il doit le recouper avec les références et digests de l'intake durable avant de construire le `SDFPlanCandidate`.
- Les opérations génériques `context.object`, `context.relation`, `context.revision` et `context.artifact` du composant/client PostgreSQL existants sont réutilisables. Les codecs SDF A4, les contrats d'identité/reçus/checkpoints A5 et les méthodes `put_sdf_checkpoint()` / `get_sdf_checkpoint()` A6 sont présents. Un test unitaire et un test opt-in dans la composition Scheduler B/PostgreSQL installée couvrent maintenant écriture, rejeu identique et readback ; ces tests restent à exécuter localement. Le moteur ne consomme toujours pas les checkpoints.
- Les modèles déclarés ne sont pas interchangeables : OpenVINO/E5 est l'embedder de recherche vectorielle, pas automatiquement le modèle génératif/évaluateur du SDF.
- Les laboratoires déclarés ne prouvent ni backend configuré, ni logiciel disponible, ni capacité de calcul réellement exécutable.
- Le mode d'invocation SDF dans la séquence d'autorisation doit être explicité : étape d'instruction pré-admission pilotée par Scheduler B ou tâche Scheduler explicitement admise. Aucune invocation autonome hors autorité Scheduler ne doit être introduite.
- Les valeurs métier des budgets SDF, délais, retry, ressources et charges ne doivent pas être inventées.

## 3. Architecture cible du seul chemin SDF

```text
Issue humaine GitHub (demande source)
  → premier avis Copilot hint-only
  → Git Exchange transmet et vérifie l'artefact
  → collecte Scheduler/composants et publication server-context.json
  → orientation Copilot liée au server-context exact
  → relecture technique et filiation GitHub
  → choix humain : conserver la demande initiale comme autorité
      OU créer/relire/accepter une Issue distincte issue de la reformulation
  → work package/intake de la demande humaine retenue, PostgreSQL + CAS + readback
  → Git Exchange transmet le payload Issue transformé au SDF par CELL_MESSAGE
  → décision d'invocation pré-admission pilotée par Scheduler B
  → adaptation vers SDFPlanCandidate + SDFSearchBudget
  → SDFResearchSpecialist
      ↔ SDFResearchGateway réel
          ↔ capacités spécialistes/laboratoires via proxies cellulaires
          ↔ modèle d'évaluation/variation réellement configuré
          ↔ recherche documentaire/vectorielle si justifiée
  → SDFSearchReport + candidats/évaluations/consultations sourcés
  → persistance et readback PostgreSQL par le composant/client cellulaire existant
  → résultat remis au Scheduler B
  → Scheduler B décide de la suite : qualification, graphe, admission
```

Le chemin de données volumineuses utilise les mécanismes existants `DataHandle`/memfd ; EventBus transporte le contrôle, les références, la corrélation et les accusés. PostgreSQL reste l'autorité durable. Qdrant est une projection/recherche reconstructible, jamais la source de vérité.

Il est interdit d'ajouter un Scheduler, EventBus, Dispatcher, queue, registry, manager, connexion PostgreSQL, store ou worker SQL parallèle. Les composants Go ne sont retenus que si une capacité Go existante et précisément identifiée apporte un port requis ; aucun sous-système Go hypothétique ne doit être créé.

## 4. Séquence de développement et critères de sortie

### Étape 0 — Réparer la validation documentaire 0296

- Aligner le token du test 0296 sur la formulation réellement présente dans le plan.
- Exécuter Ruff et le test 0296.
- Ne pas confondre cette correction documentaire avec une validation du runtime SDF.

**Sortie :** test documentaire 0296 vert chez l'utilisateur.

### Étape A — Audit complet du SDF et de ses dépendances

Sans modifier le runtime :

1. retrouver les tests SDF existants et établir leur couverture réelle ;
2. relire intégralement les contrats SDF, le moteur, les règles de code SDF et les contrats `ResearchScientist` / `SpecialistTaskPlan` ;
3. lire le chemin d'intake qui produit la proposition et les références Copilot réelles ;
4. suivre la composition OpenRC de bout en bout jusqu'à `build_autonomous_scheduler()`, au catalogue de handlers et aux ports enregistrés ;
5. inventorier les APIs cellulaires existantes pour appeler un composant, transmettre un DataHandle et corréler une réponse ;
6. inventorier les composants laboratoire et spécialistes réellement construits, leurs protocoles et leurs preuves de disponibilité ;
7. inventorier `LLMSpecialistAdapter`, `LLMSpecialistExecutor`, `OpenVINOModelProfile`, `RealOpenVINORuntime` et les exécuteurs réels ; distinguer génération, scoring, embedding E5 et recherche Qdrant ;
8. suivre les capacités SQL de persistance/relecture des objets de recherche et des scientifiques.

Livrable obligatoire : matrice `SDF → port → composant concret → protocole cellulaire → entrée/sortie → persistance → preuve → statut`. Chaque ligne est marquée présent, raccordé, testé ou ouvert.

**Sortie :** aucune hypothèse de provider ; toutes les dépendances SDF sont reliées à des sources et fichiers précis.

### Décision d'architecture issue de l'audit A — pré-admission

Le contrat `SDFSearchReport` décrit explicitement un résultat de recherche pré-admission. Le premier déclenchement est situé dans `GitExchangeServerPlanIntakePublisher.accept_orientation()`, après le commit et le readback de l'intake humain. Le payload Issue transformé est poussé directement par `CELL_MESSAGE` vers `component:sdf-research-specialist`, avec son invocation immuable enfant de la révision d'intake et ses preuves de provenance. Le Scheduler B n'a pas besoin d'une commande déjà claimée pour demander cette première analyse ; son autorité reste exclusive pour la projection du graphe, la promotion READY, l'admission et l'exécution.

Le work package `missipy.research.correlated_work_package.v2` fondé sur `github-advisory` et le work package `missipy.github.orientation_work_package.v1` fondé sur `copilot-orientation`/`server-context` ont des contrats distincts et des `source_proposal_ref` spécifiques. Le second persiste la demande humaine originale et l'orientation comme hint ; l'orientation n'est jamais copiée dans `authoritative_request.body`. Une reformulation ne devient une nouvelle demande qu'après une nouvelle Issue/révision GitHub et une acceptation humaine explicite, étape qui reste à automatiser.

La proposition `SCHEDULER_RESEARCH_PROPOSAL` reste non exécutable par le Scheduler et ne crée ni candidat SDF ni tâche. L'entrée de la première analyse est une `SDFIntakeInvocationRequest` construite depuis la demande humaine source relue et l'intake accepté. La référence et le digest du corps humain font autorité ; `source_proposal_ref` Copilot est une provenance/hint seulement. Aucun `GitHubResearchSchedulerCommand` ni `scheduler_command_ref` ne doit être fabriqué pour ce déclenchement pré-admission.

Les bindings `LABORATORY_VISIT_REQUEST` historiques empruntent `Scheduler.emit()` et Dispatcher avec un reçu `Request.reply` ; ils ne remplacent pas le runner durable Scheduler B. De même, `SpecialistLaboratoryMessageV2` est un contrat de message réutilisable, pas la preuve qu'une route ou un consommateur SDF existe.

Le bootstrap groupé du pipeline existant attend exactement dix handlers. Ne pas lui ajouter un onzième handler ni déformer cet invariant pour raccorder SDF : son invocation pré-admission doit être traitée comme une frontière distincte, sous l'autorité de Scheduler B.

### Étape B — Verrouiller le contrat d'entrée et la décision d'invocation

- Construire l'invocation initiale depuis la demande humaine relue, l'intake accepté, son work package, le digest du corps humain et les preuves. Le mapping initial vers `SDFPlanCandidate` / `SpecialistTaskPlan` reste une étape du gateway/analyse et doit préserver la proposition Copilot comme hint seulement.
- Définir le lien durable entre proposition, work package, scientifique SDF, candidat initial et cycle.
- Le premier dispatch intake → composant SDF est maintenant raccordé avant la proposition Scheduler. Le handoff aval du rapport SDF vers la projection du graphe doit rester pré-admission et passer par les ports cellulaires existants ; ne pas utiliser le runner READY comme point du premier appel, ni contourner `handler_admission.enabled=false`.
- Définir le refus explicite des propositions invalides, non filées, non approuvées ou sans contexte suffisant.
- Ne pas traiter une orientation Copilot comme une approbation.

**Sortie :** entrée typée reproductible et invocation sous contrôle exclusif de Scheduler B.

### Étape C — Implémenter la passerelle cellulaire SDF réelle

- Implémenter le protocole `SDFResearchGateway` à partir de consommateurs cellulaires réellement identifiés. Le contrat `SpecialistLaboratoryMessageV2` ne suffit pas sans route, destinataire et handler réels.
- `consult()` interroge uniquement les spécialistes/laboratoires disponibles et autorisés ; chaque réponse doit identifier sa source, sa méthode, ses contraintes et ses preuves.
- `assess()` utilise un moteur réel retenu et retourne des scores par dimension, direction, confiance, méthode et preuves. `LLMSpecialistAdapter` peut fournir un pattern de prompt borné, mais il attend un `LLMSpecialistExecutor` injecté : seul `FakeLLMExecutor` est fourni dans les tests audités.
- `propose_variants()` produit des candidats liés au parent et à la même proposition source.
- Respecter les budgets d'appels et les limites transmises ; interrompre en mode fermé en cas de dépassement, d'absence de backend ou de réponse non vérifiable.
- Utiliser EventBus pour le contrôle/corrélation/ACK et DataHandle/memfd pour les contenus volumineux ; aucun appel direct composant-à-composant.
- `OpenVINOModelProfile` permet de décrire `generation`, mais aucun profil de génération n'est configuré ; `RealOpenVINORuntime` exécute des tenseurs bruts et n'apporte pas de tokenizer/décodage de texte ni de scoring SDF. E5 reste un embedder, jamais un substitut à un modèle de raisonnement.

**Sortie :** une passerelle concrète, testable avec composants réels, sans faux backend ni réponse simulée en production.

### Étape D — Checkpoints, idempotence et reprise dans l'espace de travail

- Appliquer le modèle d’espace de travail et de durabilité : le graphe vivant des spécialistes, composants et enfants reste en mémoire ; un snapshot racine versionné capture uniquement l'état métier nécessaire à la reprise.
- Utiliser les codecs stricts SDF A4/A5 et les méthodes A6 `put_sdf_checkpoint()` / `get_sdf_checkpoint()` sur le même `PostgreSqlCellClient`. Le test unitaire et le test opt-in PostgreSQL réel sont ajoutés ; exécuter les deux avant de raccorder le moteur.
- Ne pas persister chaque candidat, consultation ou objet enfant dans une ligne SQL séparée par défaut. Les inclure dans le checkpoint ordonné ; créer des références autonomes uniquement si partage, audit, provenance ou reprise indépendante le justifie.
- Conserver les reçus d'effets externes et clés d'idempotence aux frontières où un crash pourrait rendre l'appel ambigu. Un appel ambigu doit être réconcilié avant tout rejeu.
- Les gros contenus passent par CAS/DataHandle/memfd et sont référencés par digest ; les ressources runtime ne sont jamais sérialisées comme objets Python.
- Vérifier l'écriture immuable, le readback exact, les collisions, l'interruption entre objet et révision, le bundle absent/incomplet et le rejeu identique.
- Sortie : snapshot racine cohérent, relisible et réhydratable, sans double effet externe. Le moteur SDF ne reprend pas tant que le loader et la restauration de boucle ne sont pas raccordés.


### Étape E — Raccordement à Scheduler B et au catalogue

- Déterminer depuis les sources si le SDF est un spécialiste invoqué par un handler existant ou s'il requiert un descriptor/handler dédié ; ne pas décider sur la seule base du nom.
- Enregistrer le raccord dans la composition canonique de `build_autonomous_scheduler()`, pas dans un Scheduler secondaire ni dans la composition tool-bounded.
- Fournir uniquement les ports nécessaires au SDF et réutiliser le Registry/HandlerCatalog existant.
- Le résultat SDF est un avis et un plan de travail ; Scheduler B garde la décision de créer le graphe, de promouvoir READY, d'admettre et de lancer.
- Aucun des neuf autres handlers ne devient un composant par effet de bord de ce raccordement.

**Sortie :** une invocation SDF traçable dans la composition canonique, avec autorité Scheduler inchangée.

### Étape F — Validation fonctionnelle et défaillances

Couvrir au minimum :

- proposition correcte, proposition refusée et filiation invalide ;
- budget épuisé à chaque dimension ;
- absence d'un laboratoire, d'un spécialiste ou du modèle ;
- réponse cellulaire tardive, dupliquée, mal corrélée ou mal formée ;
- candidats dupliqués, parent incorrect et source Copilot modifiée ;
- scores incompatibles, preuves absentes et frontière de Pareto ;
- interruption avant persistance, après persistance et avant readback ;
- rejeu idempotent sans double consultation ou double écriture ;
- reprise avec état SQL relu et ressources non libérées à tort.

**Sortie :** tests unitaires, contrats, cellules, PostgreSQL réel et test de cycle SDF intégrés. Les tests isolés ne valent pas preuve runtime installé.

### Étape G — Validation OpenRC installée

- Vérifier le service OpenRC réel sur `bareaux`, le PID Scheduler et son cgroup.
- Exécuter une demande SDF autorisée depuis l'entrée réelle jusqu'au rapport relu depuis PostgreSQL.
- Vérifier corrélation, reçus, preuves, budgets consommés, projections éventuelles et absence de publication implicite.
- Arrêter le service, vérifier la fermeture propre et rejouer le cycle pour démontrer l'idempotence.
- Conserver les preuves d'exploitation et actualiser la roadmap.

**Sortie :** un cycle SDF complet démontré sur le runtime installé. Le point 5 global ne sera clos que lorsque ses autres critères globaux seront également prouvés.

## 5. Matrice d'acceptation du spécialiste

| Frontière | Preuve exigée |
|---|---|
| Entrée | proposition relue, lignée/digest validés, contexte et candidat racine corrélés |
| Autorisation | décision Scheduler B explicite ; aucune autorisation Copilot implicite |
| Gateway | consultations et évaluations réelles, sources/méthodes/preuves traçables |
| Bornage | budgets candidats/profondeur/modèles/outils/consultations strictement respectés |
| Sortie | rapport, évaluations, consultations et frontière de Pareto cohérents |
| Durabilité | reçu SQL terminal, readback exact et rejeu idempotent |
| Composition | ports réels dans le Scheduler B canonique ; aucune autorité parallèle |
| Exploitation | cycle réel OpenRC, preuve PID/cgroup et reprise après interruption |

## 6. Fichiers et sources de référence

- `src/contracts/sdf_specialist.py`
- `src/experts/sdf_research_specialist.py`
- `src/context/autonomous_scheduler_openrc_service_0289.py`
- `src/context/configured_laboratory_component_0289.py`
- `src/context/love_installed_runtime_factory_0287.py`
- `src/context/love_manual_installed_runtime_provider_0287.py`
- `src/context/love_tool_bounded_installed_runtime_composer_0287.py`
- `src/context/postgresql_cell_client_0287.py`
- `config/components.ini`, `config/scheduler.ini`, `config/language_models.ini`
- `doc/architecture/KERNEL_AND_SCHEDULER.md`
- `doc/architecture/LABORATORIES_AND_RESEARCH_EXECUTION.md`
- `doc/architecture/AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md`
- `doc/history/code-rules/0296_end_to_end_runtime_wiring_rule.md`

## 7. Conditions de reprise du développement runtime

Le développement runtime ne reprend qu'après clôture de l'étape A et validation de la matrice des dépendances SDF. Aucun provider ne doit être écrit avant d'avoir identifié son composant cible, son protocole d'appel réel, le modèle utilisé, le chemin SQL de persistance et la preuve de clôture attendue.

Les valeurs métier manquantes sont demandées/validées explicitement. Les paramètres de test ne deviennent jamais des paramètres de production par copie. `handler_admission.enabled=false` reste inchangé tant que les critères globaux d'admission ne sont pas satisfaits.

## 8. Résultats complémentaires de l'audit des sources — 20 décembre 2026

- `GitHubResearchSchedulerCommand` est le candidat d'entrée autoritatif : il porte un objet `SchedulerAuthorization` approuvé, la corrélation GitHub, le paquet de recherche, le contexte et les preuves. L'intake initial reste proposal-only et ne confère pas d'autorisation d'exécution.
- `Scheduler._SchedulerResearchProposalHandler` valide et conserve une proposition, mais ne la transforme pas en tâche. La rétention de cette proposition dans le Scheduler est mémoire ; la commande typée et durable est une frontière différente.
- À la date de cet audit (20 décembre), `SDFSearchReport` était pré-admission et aucun appel SDF n'avait été retrouvé dans le hook pré-admission de Scheduler B. Ce constat est supersédé le 21 décembre par le déclenchement direct depuis l'intake, avant toute commande ou tick Scheduler.
- Les bindings de visite laboratoire par `Scheduler.emit()`/Dispatcher ne sont pas des substituts au lancement transactionnel B.
- `SpecialistLaboratoryMessageV2` et ses contrats de conversation sont réutilisables ; aucun consommateur cellulaire SDF opérationnel n'a été établi.
- Les primitives PostgreSQL génériques suffisent à envisager une persistance SDF sans nouvelle connexion ni nouvelle table : opérations `context.object`, `context.relation`, `context.revision`, `context.artifact`, CAS/memfd pour les contenus et `read_revision_bundle()` pour le readback d'un bundle. Elles ne forment toutefois pas une transaction atomique globale couvrant tous les objets, artefacts et le calcul SDF.
- `SDFResearchSpecialist.analyze()` garde son front d'exploration en mémoire. Aucun checkpoint durable n'est présent ; la reprise après interruption est donc un contrat à concevoir, pas une capacité existante.
- Le bootstrap groupé du pipeline reste strictement à dix handlers. Cette invariance est conservée : le premier déclenchement utilise désormais un composant SDF distinct, enregistré dans la composition Scheduler B lorsque Git Exchange est activé, et non un onzième handler.


### Complément A3 — inventaire des membranes de modèle

Le dépôt contient trois niveaux qu'il faut garder distincts :

- `LLMSpecialistAdapter` : membrane de prompt borné et validation de candidats, avec `LLMSpecialistExecutor` injecté. Elle consomme des `InferenceContextDraft` et fragments SQL, pas des contrats SDF directement.
- `OpenVINOBackend` / `OpenVINOBackendFactory` / `RealOpenVINORuntime` : moteur d'inférence OpenVINO réel à entrées brutes. Le runtime compilé ne construit pas le tokenizer, les prompts, le décodage de texte ni les scores multidimensionnels SDF.
- `OpenVINOModelProfile` : catalogue déclaratif qui accepte `embedding`, `generation` et `raw`, mais `language_models.ini` ne configure actuellement que `multilingual-e5-small` en tâche `embedding`.

Les tests de `LLMSpecialistAdapter` injectent `FakeLLMExecutor`. Aucune implémentation réelle de `LLMSpecialistExecutor` n'a été identifiée dans les sources parcourues. L'échange Copilot externe reste opérationnel et consultatif, avec ses contrats non fiables/non autoritaires ; il n'est pas assimilé à un exécuteur SDF local ni à une autorisation Scheduler.

## 9. Précisions A1–A2 après suivi du claim et du premier graphe — 20 décembre 2026

### 9.1 Entrée autorisée effectivement consommée

Le chemin confirmé est :

`ready_run` + artefacts request/advisory/manifest → assemblage du work package corrélé → admissibilité de recherche → `GitHubResearchSchedulerCommand` typée → persistance SQL en état `pending` → claim/resume par `PostgreSqlCellClient` dans le tick OpenRC.

La commande porte `work_package_ref`, `route_candidate_ref`, la corrélation Issue/run, les références de contexte et d'évidence ainsi que le digest d'admissibilité. Elle ne porte pas de `source_proposal_ref` SDF ni de référence explicite dédiée à l'avis Copilot. La source SDF exacte doit donc être extraite du work package durable et de sa provenance relue, sans déduire qu'un identifiant de route ou qu'une preuve unique joue ce rôle.

### 9.2 Hook pré-admission à créer

`GitHubResearchLoveExternallyManagedRuntime.run_tick()` revendique/reprend la commande, puis appelle `SchedulerCanonicalBoundedCycle.run()`. Le cycle commence par `load_snapshot()` et suppose donc que le graphe initial existe déjà.

Cette analyse du 20 décembre est supersédée par la décision fonctionnelle du 21 décembre : le premier appel SDF est déclenché directement dans `accept_orientation()`, après le readback intake et avant la proposition Scheduler. `run_tick()` n'est pas le hook du premier appel. Il reste dans le chemin aval éventuel de continuation Scheduler B ; la promotion READY, la sélection, la réservation et l'admission demeurent des décisions du cycle canonique.

### 9.3 Transformer les plans SDF en graphe

`SDFPlanCandidate.plans` contient déjà des `SpecialistTaskPlan`. Le projecteur `project_specialist_plans_to_scheduler_graph()` sait les transformer en DAG. `register_research_specialist_scheduler_graph()` délègue désormais l'inscription à un writer asynchrone, qui peut être le `PostgreSqlCellClient` du runtime ; le client utilise l'opération CELL_MESSAGE décrite à la section 16.1 et vérifie le readback exact.

Le raccord nécessite néanmoins, pour chaque plan, un `ResearchSpecialistPlanBinding` portant le `laboratory_ref`, une table explicite des capabilities et versions, et un `SchedulerHandlerCatalog` actif dont les contrats I/O correspondent exactement. Ces liaisons ne sont pas présentes sur le chemin SDF actuel. Le constructeur de 14 étapes `build_github_research_love_task_graph()` est propre au flux Love et ne doit pas servir de raccourci.

Le résultat SDF peut comporter plusieurs candidats de Pareto. Dans la tranche actuelle, `require_unique_sdf_pareto_candidate()` accepte seulement une frontière contenant exactement un candidat vérifié et corrélé au work package relu ; une frontière multiple bloque la projection. Une sélection multiple ou un ensemble de plans ne pourra être autorisé que par un contrat de décision explicite et durable, appartenant à Scheduler B (et, si requis par la politique, confirmé par l'opérateur). Le SDF ne choisit ni n'inscrit le graphe lui-même.

### 9.4 Exposer l'inscription initiale sur le même client cellulaire

La fondation OpenRC construit `DbApiGitHubResearchLovePostgreSqlContinuationStore`
par `LovePostgreSqlSharedAdapterPort.build_adapter()` sur la connexion
PostgreSQL déjà détenue et l'attache au binding du composant. Cette propriété
reste inchangée.

**Réalisation de la tranche du 21 décembre :** le composant PostgreSQL expose
maintenant l'opération allowlistée
`scheduler.continuation.graph.initial.put`, schéma
`missipy.scheduler.continuation_graph_initial_put.v1`. Le
`PostgreSqlCellClient.put_initial_graph()` encode le graphe, envoie
`CELL_MESSAGE`, puis décode le snapshot retourné. Le composant appelle
`put_initial_graph()` sur le store privé de son binding et retourne le
snapshot relu. Le projecteur `register_research_specialist_scheduler_graph()`
attend ce writer asynchrone et valide le digest, la commande, le Scheduler et
la révision initiale. Les tests ajoutés couvrent le client, le dispatch du
composant, le writer asynchrone et le readback du projecteur ; ils restent à
exécuter localement.

**État après le raccord du 21 décembre :** le loader A8 et la validation de
provenance sont maintenant exécutés par `component:sdf-research-specialist`
après le dispatch immédiat depuis `accept_orientation()`. Le composant construit
l'identité `SDFIntakeRunIdentity` et un candidat racine déterministe depuis le
`SpecialistTaskRequest` de l'intake. Il persiste actuellement l'état
`blocked` (`sdf_gateway_not_composed`) car aucun gateway génératif ni cible de
consultation pré-admission n'est disponible. Le projecteur/writer du graphe
reste une étape aval à raccorder après un vrai rapport SDF.

Le constructeur `build_github_research_love_task_graph()` produit un graphe fixe de **14 étapes Love** ; il reste strictement spécifique à ce pipeline et ne doit pas servir de graphe SDF.

## 10. Résultat A3 — inventaire des cibles de consultation

La composition B fournit neuf `ConfiguredLaboratoryComponent` qui répondent aux requêtes cellulaires `laboratory.context.request`, `laboratory.capabilities.request` et `laboratory.software.request`. Leurs capacités exactes sont déclarées dans `config/components.ini`, mais elles ne sont que des métadonnées : `load.status=not_connected`, `execution_backend=not_configured`, aucune visite ni file n'est active. SDF peut exploiter ces données comme inventaire de contexte, pas comme recommandations ou analyses scientifiques.

Deux exécutants cellulaires de capacités Love sont enregistrés : `component:specialist-love-concept-affect` et `component:specialist-love-relational-dynamics`. Ils restent des capacités du SDF, leurs commandes exigent une admission Scheduler et une réservation, et ils ne constituent pas des cibles de consultation pré-admission SDF.

`SpecialistLaboratoryMessageV2` décrit les enveloppes d'échange et leur provenance, mais le module est contract-only et le codec actuel ne réhydrate pas ces messages v2. Il n'y a pas de route générique ni de consommateur SDF identifié.

**Sortie A3 :** aucune cible de production compatible avec `SDFResearchGateway.consult()` n'est actuellement prouvée. Le futur gateway pourra réutiliser les lectures de métadonnées existantes ; les consultations expertes exigent d'abord un destinataire et un protocole réels. Aucun résultat de consultation ne sera simulé à partir d'une simple liste de capacités.

Une lecture de capacités n'est pas une `SDFConsultation` : cette dernière exige une source, une méthode, une recommandation, des contraintes et des références d'évidence provenant d'un consommateur cellulaire réellement exécuté et autorisé.


## 11. Résultat A4 — contrat de sérialisation et identité de recherche

Le constat initial A4 est maintenant clos pour la sérialisation des valeurs définies : `src/contracts/sdf_specialist_codec.py` couvre les six contrats métier SDF et réutilise `SpecialistTaskPlan.to_mapping()` / `specialist_task_plan_from_mapping()` ; `src/experts/sdf_research_specialist_codec.py` couvre séparément `SDFVariantBatch` et `SDFResearchResult`. Les schémas des enveloppes experts sont versionnés et les réhydratations reconstruisent les contrats imbriqués.

La couche `contracts.sdf_specialist_recovery_codec` ajoute ensuite un JSON canonique UTF-8, un digest SHA-256 et les mappings stricts des contrats d'identité, de reçu gateway et de checkpoint. Elle ne modifie pas les codecs métier existants ni le moteur d'exploration. Les règles détaillées et limites sont précisées à la section 13.

L'identité de recherche supporte désormais deux frontières : `SDFRunIdentity` pour les parcours historiques déjà liés à une commande Scheduler, et `SDFIntakeRunIdentity` pour le premier appel intake, avant toute commande. Ce dernier ancre le run sur l'intake, sa révision, la demande humaine et son digest, le work package, la filiation Copilot et le scientifique. Le moteur et les codecs de checkpoint acceptent les deux formes ; la persistance tire les preuves de `run_identity.evidence_refs`. La référence de proposition Copilot ne doit jamais être déduite d'une route, d'une conversation ou traitée comme autorité.

`SDFSearchBudget` ne borne que les nombres de candidats, profondeurs, appels modèle, consultations et appels outils. Les plafonds codés dans ses validations sont des maxima de contrat, pas des valeurs opérationnelles. Le rapport enregistre les consommations, mais pas la définition/version du budget qui les a autorisées. Les délais, retry, ressources, coûts et paramètres opérationnels restent donc des données à faire valider ; ils ne sont pas déductibles de ces classes.

**Sortie A4 :** les six contrats métier et les deux valeurs experts `SDFVariantBatch` / `SDFResearchResult` disposent maintenant de codecs distincts et versionnés. Les tests de round-trip, de stabilité de mapping et de rejet des schémas/identités incompatibles sont présents. L'encodage JSON canonique/digest et les contrats d'identité/reprise sont traités dans la tranche A5 décrite à la section 13.

## 12. Résultat A5 — contrat de reprise défini et A6 — première persistance SQL du checkpoint

L'autorité PostgreSQL expose déjà, à travers le composant et le même `PostgreSqlCellClient`, les opérations `context.object.put/get`, `context.relation.put/get`, `context.revision.put/get/list`, `context.revision.bundle.read` et `context.artifact.put/get`. Aucune nouvelle connexion, table ou instance de store n'est justifiée par l'inventaire actuel.

Les règles observées sont précises :

1. `context.object.put` et `context.relation.put` effectuent des insertions immuables et idempotentes : une référence déjà présente avec un mapping différent provoque une collision ; un mapping identique est un rejeu.
2. `context.artifact.put` reçoit un DataHandle/memfd, vérifie schéma, digest et taille, écrit d'abord les octets dans le CAS puis le descripteur dans PostgreSQL. Le CAS et le descripteur ne forment pas une transaction atomique commune ; un échec peut laisser un contenu CAS non référencé.
3. `context.revision.put` vérifie les parents et chaque membership avant d'insérer la révision, ses parents et ses memberships dans une même transaction SQL. Un `ContextRevisionMembership.object_ref` peut désigner un objet ou un descripteur d'artefact.
4. `context.revision.bundle.read` relit la révision et tous ses memberships objets/artifacts dans une transaction de lecture, puis retourne aussi les relations et projections rattachées. Pour le contenu lourd d'un artefact, `context.artifact.get` restitue le descripteur et le bloc memfd ; le consommateur doit encore vérifier le digest, la taille et le schéma du contenu.
5. `context.relation.put` est une écriture distincte. Lorsqu'une relation désigne `context_revision_ref`, la révision doit déjà exister. Les relations ne sont donc pas incluses dans la transaction qui crée le manifeste de révision.

Le contrat SDF doit traiter la révision comme un manifeste de commit append-only : les objets et descripteurs attendus sont d'abord écrits et relus, puis une révision déterministe les regroupe par memberships. Après écriture, le consommateur relit le bundle et compare exactement la révision, les références attendues, les digests, les relations exigées et les compteurs. Une révision présente mais un bundle incomplet ne vaut pas rapport terminal valide. Le rejeu doit compléter les étapes manquantes avec les mêmes références immuables ; une référence occupée par un autre contenu est une collision bloquante, jamais une mise à jour en place.

Le précédent `research_scientist_durable_0287.py` confirme ce pattern d'écritures immuables puis readback, mais son codec et sa sémantique métier restent propres aux enregistrements `ResearchScientist`. Il constitue un exemple de membrane, pas un store SDF à recopier tel quel.

### 12.1 Checkpoint du front d'exploration

`SDFResearchSpecialist.analyze()` conserve encore localement sa deque de candidats, ses dictionnaires, les compteurs et la décision d'arrêt. A6 ajoute maintenant une primitive explicite de sauvegarde/relecture d'un checkpoint via le `PostgreSqlCellClient` existant ; elle n'est pas encore appelée par le moteur et aucun loader ne restaure encore la boucle après interruption. Un rapport construit uniquement à la fin de `analyze()` ne permet donc toujours pas de reprendre une exploration interrompue.

Le contrat `SDFSearchCheckpoint` livré à la section 13 fige maintenant ces éléments : identité de commande/work package/provenance, version d'algorithme, budget et digest, séquence et révision précédente, front restant ordonné, candidats traités et actif, consultations, évaluations, reçus gateway et compteurs. Il distingue les étapes intermédiaires de l'état final et valide la cohérence des références, de la filiation et des consommations.

Le futur loader repartira du dernier checkpoint dont le bundle a été relu et validé. Il ne reconstruira pas le front depuis la seule frontière de Pareto et ne transformera jamais un checkpoint intermédiaire en rapport final. Les appels `consult()`, `assess()` et `propose_variants()` disposent maintenant d'une clé contractuelle stable par commande/candidat/opération/destinataire ; le destinataire réel doit encore savoir dédupliquer et restituer son reçu après une perte de réponse. Tant que ce reçu ne peut être relu, l'appel ambigu doit bloquer la reprise plutôt que d'être répété aveuglément ou de compter deux fois son coût.

Aucune cadence ou valeur de checkpoint, aucun timeout, retry ou coût n'est fixé ici : ils dépendent du budget métier validé et du contrat réel de la future passerelle.

**Sortie A5 — contrats :** identité stable, reçus idempotents, checkpoint complet et codecs canoniques sont validés. **Sortie A6 — première primitive SQL :** `PostgreSqlCellClient.put_sdf_checkpoint()` écrit un objet immuable puis une révision-manifeste déterministe, et relit le bundle pour comparer l'objet, son corps et son digest ; `get_sdf_checkpoint()` recharge et réhydrate le checkpoint depuis cette révision. L'objet écrit avant une interruption peut être réutilisé par un rejeu exact ; une collision de contenu est bloquante. Les tests de cette primitive sont ajoutés, mais restent à exécuter localement et sur PostgreSQL réel.


### Étape A4 — codecs des valeurs de résultat SDF

A4 est maintenant complète pour les valeurs actuellement définies : les six contrats du module `contracts.sdf_specialist` et les deux valeurs expertes `SDFVariantBatch` / `SDFResearchResult` disposent de mappings versionnés et de réhydratations testées. Le résultat réutilise le contrat portable `ResearchScientist` ; les plans imbriqués réutilisent le codec de `SpecialistTaskPlan`.

Les contrats A5 d'identité, de reçus et de checkpoint sont distincts de ces codecs de résultats. Ils ajoutent une canonicalisation JSON et un digest pour les mappings de récupération, mais pas de persistance. Le moteur reste un prototype à gateway injecté tant que ces contrats ne sont pas intégrés à sa boucle.


## 13. Contrats A5 — identité stable, reçus gateway et checkpoint complet

La tranche A4 est maintenant couverte par deux couches distinctes : les codecs versionnés des six contrats métier SDF (contracts.sdf_specialist_codec) et ceux de SDFVariantBatch / SDFResearchResult (experts.sdf_research_specialist_codec). La nouvelle couche contracts.sdf_specialist_recovery définit le cycle stable et l'état de reprise sans modifier le moteur ni le runtime.

### 13.1 Identité du run

SDFRunIdentity produit un run_ref déterministe à partir de la référence de commande Scheduler revendiquée, de la référence exacte du work package relu, de la référence source_proposal_ref réellement portée par ce work package et du digest SHA-256 de la racine de provenance, avec l'identité du scientifique. La fonction de construction exige ces valeurs explicitement ; elle ne fabrique pas la provenance depuis route_candidate_ref, une conversation, un avis Copilot ou une evidence ref arbitraire.

Une commande différente, un work package différent, une proposition source différente ou un digest racine différent produisent une autre identité. Le budget ne redéfinit pas l'identité du run : son mapping et son digest sont figés dans chaque checkpoint et une différence de budget ne peut donc pas être silencieusement absorbée dans le même état.

### 13.2 Opérations gateway et reçus

SDFGatewayOperationReceipt décrit une opération consult, assess ou propose_variants, avec une clé d'idempotence dérivée du run, du candidat, du type d'opération et du destinataire cellulaire. La requête et la réponse sont engagées par digest ; un reçu acquitté conserve la référence de reçu, les références de résultats et les consommations attribuées à l'appel.

Les états sont explicites :
- prepared : intention durable non encore déclarée comme envoyée ;
- ambiguous : l'appel a pu être envoyé, mais son résultat n'est pas encore prouvé ; il faut rechercher le reçu par la même clé et bloquer la reprise tant que la réponse ne peut pas être réconciliée ;
- acknowledged : reçu et digest de réponse présents ; les résultats et compteurs doivent correspondre à ce reçu.

Un appel ambigu n'est jamais rejoué aveuglément. Le code de cette tranche n'invoque toutefois aucun destinataire : la capacité réelle de lecture du reçu et l'idempotence de chaque provider restent à raccorder et à tester.

### 13.3 Checkpoint immuable

SDFSearchCheckpoint conserve :
- l'identité complète du run, la version d'algorithme, le budget et son digest ;
- la séquence de checkpoint, le checkpoint précédent et la révision SQL précédente ;
- l'ordre exact de frontier_candidate_refs, les candidats complets, le candidat actif et les candidats terminés ;
- les consultations, évaluations et reçus gateway, avec les compteurs cumulés ;
- la distinction entre étapes intermédiaires et état finished associé à un SDFSearchReport final.

Le checkpoint_ref est déterministe par run et séquence. La même référence avec un payload différent doit être traitée comme une collision immuable par l'autorité SQL existante, jamais comme une mise à jour en place. Les validations croisées imposent qu'un résultat conservé ait son reçu acquitté correspondant, que chaque candidat non racine provienne d'un reçu de génération acquitté avec son parent déjà traité, et que les compteurs égalent exactement les consommations de ces reçus. L'ordre du front n'est pas trié ni reconstruit. Un arrêt borné par budget peut conserver des candidats non traités dans le front du checkpoint final ; seuls les arrêts `frontier_exhausted` et `depth_budget` exigent un front vide. Les évaluations et consultations ne peuvent appartenir qu'aux candidats traités ou actifs. Le rapport final reste limité aux candidats effectivement évalués.

Le codec contracts.sdf_specialist_recovery_codec fournit les mappings stricts de l'identité, des reçus et des checkpoints, un encodage JSON canonique UTF-8 et le digest SHA-256 d'un mapping. Les réhydratations reconstruisent les contrats et réexécutent leurs validations. Le checkpoint distingue les états préparé, ambigu et acquitté ; requires_gateway_receipt_reconciliation signale un appel préparé ou ambigu qui doit être relu avant toute reprise.

**État figé à la clôture A6 :** les codecs A5 et la frontière SQL de checkpoint étaient présents dans le client cellulaire existant ; le moteur `analyze()` n'injectait pas encore l'identité ni le checkpoint. Cette primitive a depuis été validée localement et sur PostgreSQL installé via OpenRC/Scheduler B. La restauration de boucle et le reader de dernière séquence ont été livrés en A7 (§14). Le déclenchement initial par intake est raccordé ; le gateway/provider réel et le handoff du rapport vers le projecteur Scheduler B restent ouverts.

### 13.4 Suite de réalisation

A6 a livré une frontière SQL de checkpoint au `PostgreSqlCellClient` existant : objet immuable, révision manifeste, readback exact et réhydratation ; son round-trip a été validé sur PostgreSQL installé via OpenRC/Scheduler B. Le loader et la restauration de boucle ont été implémentés en A7. Le premier déclenchement intake et l'identité intake de reprise sont maintenant raccordés ; les appels de `analyze()` en production restent bloqués tant que le gateway cellulaire réel et ses destinataires ne sont pas composés.

## Mise à jour — premier moteur génératif local

La machine `bareaux` dispose maintenant d'OpenVINO GenAI 2026.2.1 et a
exécuté une génération réelle avec le modèle quantifié Qwen3-1.7B. Le chargement
CPU et la génération fonctionnent, mais les essais de dialogue ont exposé une
sortie de raisonnement `<think>` non souhaitée et une qualité insuffisante sur
une question technique française. Ce modèle ne peut donc pas être qualifié pour
le cadrage SDF sur cette seule preuve.

Le backend génératif est distinct de `RealOpenVINORuntime`, qui reste dédié
aux entrées tensorielles brutes du chemin embedding. Le nouveau raccord GenAI
est paresseux et lié à un profil explicite ; plusieurs profils passent par le
`BackendRegistry` existant, sans charger tous les modèles ni créer un registre
parallèle. Le backend restitue la sortie brute et des métadonnées de génération.
Il ne fabrique pas de candidat SDF, de preuve ou de confiance métier. Le
`LLMSpecialistAdapter` existant et ses validations restent la membrane métier
qui devra recevoir un parseur structuré et strict, testé contre les sorties
réelles.

Le backend génératif reste non qualifié pour le cadrage SDF et n'est pas encore
raccordé à son gateway. Le déclenchement pré-admission par intake est maintenant
raccordé, mais le gateway cellulaire réel, ses destinataires et l'usage des
capacités E5/Qdrant comme contexte/recall restent des travaux distincts ;
aucune admission n'est déléguée au LLM.


## 14. A7 — boucle d'exploration reprenable et reçus gateway

Le moteur SDFResearchSpecialist.analyze() accepte maintenant l'identité stable du run, un writer de checkpoint injecté et, lors d'une reprise, le dernier checkpoint SQL déjà relu et validé par le composant PostgreSQL existant. Il reconstruit la deque dans l'ordre conservé, les candidats, le candidat actif, les candidats terminés, les consultations, évaluations, reçus et compteurs. Les états runtime (deque et dictionnaires) sont recréés depuis le snapshot ; aucun objet Python vivant n'est sérialisé.

Le `started_at` initial est ancré dans `created_at` du candidat racine vérifié, afin qu'une répétition après écriture d'objet interrompue garde le même mapping. Le `finished_at` reprend le dernier timestamp UTC parmi les candidats et les résultats métier acquittés ; les deux bornes restent ainsi identiques lors du rejeu d'un objet final dont la révision n'a pas été commitée. Chaque transition cohérente écrit un checkpoint immuable dans PostgreSQL. Avant une opération gateway, le moteur persiste d'abord son intention prepared, puis son état ambiguous avant l'appel. Après retour, il vérifie le reçu, le digest du résultat typé et les compteurs, puis persiste l'état acknowledged avec les résultats. À chaque réhydratation, le moteur recalcule aussi les digests des reçus acquittés depuis les résultats typés présents dans le checkpoint ; toute divergence bloque la reprise avant un nouvel appel. Après interruption, les états préparé/ambigu imposent une lecture durable du reçu par destinataire, clé et digest de requête. Si le reçu est retrouvé, son résultat est réhydraté ; sinon, l'appel ne peut être répété qu'avec la même clé et une garantie de déduplication du provider. Aucun compteur n'est augmenté avant l'acquittement conservé.

PostgreSqlCellClient.get_latest_sdf_checkpoint() énumère les révisions du contexte dédié au run, contrôle les références et la continuité des séquences, puis relit le bundle du checkpoint terminal de la chaîne. Une séquence manquante, une lignée étrangère ou un bundle divergent bloque la reprise. Le moteur reste indépendant de PostgreSQL : le propriétaire de la composition injecte le paramètre checkpoint_writer et lui passe le checkpoint relu via resume_checkpoint. Le résultat final utilise un report_ref déterministe lié au run, à l'algorithme, au digest du budget et aux données scientifiques ; le checkpoint finished conserve les bornes temporelles du rapport. Les checkpoints v1 restent lisibles, sans rendre leurs versions d'algorithme implicitement compatibles avec v2.

Les tests couvrent le parcours de recherche, la répétition exacte du checkpoint initial et final après écriture d'objet sans révision, le refus d'un writer sans readback, la conservation de la file non traitée lors du rejeu d'un arrêt sur budget, l'interruption après commit provider mais avant réception, la réconciliation sans double effet, le rejet d'un digest de reçu incohérent avec les résultats sauvegardés, le retour d'un résultat déjà terminé et la sélection du dernier checkpoint seulement lorsque la chaîne est contiguë. Le test opt-in PostgreSQL installé via OpenRC/Scheduler B exerce également la nouvelle lecture du dernier checkpoint.

**Limites restantes :** le moteur reprenable et ses ports de persistance/réconciliation existent, et le premier déclenchement intake est maintenant enregistré et adressé par CELL_MESSAGE. Le composant SDF relit l'intake humain/CAS, construit un candidat racine et une identité intake déterministes, puis consigne `blocked` tant que le gateway de production n'existe pas. Aucun destinataire de consultation SDF actif ni provider réel de laboratoire/LLM n'a encore été démontré. L'appel de `analyze()`, le writer/readback des checkpoints depuis le composant, le rapport final et son stockage durable, puis le handoff du candidat retenu vers le projecteur de graphe restent à raccorder. Aucune admission n'est activée ; la Phase 1 n'est donc pas validée de bout en bout.

## 15. A8 — identité explicite de la proposition source et relecture de l'intake

Le work package corrélé v2 conserve le constructeur `build_copilot_source_proposal_ref()`. Le work package d'orientation post-contexte v1 utilise exclusivement `build_copilot_orientation_source_proposal_ref()` : les deux références sont calculées et vérifiées selon leurs contrats respectifs et ne sont pas interchangeables.

Le work package corrélé passe au schéma v2 et porte désormais `source_proposal_ref`. Cette référence typée `copilot-proposal:` est déterministe et liée aux références et digests de l'artefact de demande humaine autoritaire, de l'avis Copilot validé et de sa réponse, ainsi qu'au dépôt, à l'`origin_frame_id` et au `ticket_revision_id`. Elle identifie une source de cadrage ; elle ne confère ni confiance, ni autorisation d'exécution, ni admission.

La vérification recalcule la référence depuis le work package relu. Elle impose que la demande reste autoritaire et que le contenu Copilot reste non fiable, hint-only et non autoritaire. Elle recoupe les références d'artefacts, l'Issue, le dépôt, l'origine et la révision entre la demande, le manifeste et l'avis. Elle ne déduit jamais `source_proposal_ref` depuis `route_candidate_ref`, une conversation ou une evidence ref. Sans avis Copilot présent, le champ reste `None`, aucun run SDF fondé sur cette proposition ne peut être construit et le builder d'intake SDF refuse de persister un paquet sans proposition vérifiée.

`build_github_research_love_intake_bundle()` vérifie cette identité avant de former les objets durables. Le schéma de l'intake passe à v2 ; le `source_proposal_ref` est copié dans le payload JSON, les métadonnées de l'objet SQL et celles de la révision manifeste. Le suffixe des références immuables tient compte de cette version pour ne pas confondre l'ancien objet v1 avec le nouveau contenu. Le corps de la demande humaine reste séparé dans le CAS et transféré par `DataHandle`/memfd. À la construction, `study.subject_text` doit être strictement égal à `authoritative_request.body` ; son SHA-256 est conservé dans le payload, les métadonnées de l'objet SQL et de la révision. Au readback, les trois valeurs doivent correspondre au digest du descripteur CAS avant le transfert des octets.

`load_github_research_love_intake_cellular()` relit l'intake via le même `PostgreSqlCellClient`, mais exige explicitement son accès cellule de composant (`supports_artifact_streams=True`) afin de transférer les blocs memfd. Le client construit directement sur `Scheduler` ne possède pas ce plan de données et le loader le refuse avant toute requête. La fonction réhydrate et valide `ContextRevision`, exige ses deux memberships exacts (objet et descripteur CAS), reconstruit l'objet autoritaire, vérifie le JSON canonique et son digest, recalcule `source_proposal_ref` depuis le work package embarqué, puis appelle `context.artifact.get`. Le DataHandle, le schéma, la taille et le digest sont comparés au descripteur SQL ; les blocs memfd sont relus puis libérés et les octets sont vérifiés avant de restaurer le texte de la demande. Le résultat typé `GitHubResearchLoveIntakeSnapshot` rassemble le work package, le texte et les valeurs métier réhydratées. Aucun store, connexion, worker ou chemin SQL parallèle n'est ajouté.

**Limite de portée A8 — mise à jour du 21 décembre :** le loader n'est pas
appelé par `run_tick()` : il est maintenant exécuté par
`component:sdf-research-specialist`, qui possède son propre
`ComponentCellAccess` et relit le CAS par le client PostgreSQL cellulaire.
Le composant vérifie la demande humaine, son digest et la filiation Copilot
hint-only, construit `SDFIntakeRunIdentity` ainsi qu'un candidat racine typé,
puis conserve `blocked` tant que le gateway manque. Il n'invoque donc pas
encore `SDFResearchSpecialist.analyze()` et ne choisit aucun provider. Le modèle Qwen3-1.7B a été exécuté via OpenVINO GenAI sur `bareaux`, mais les essais de cadrage n'ont pas qualifié sa qualité ; ce test ne suffit pas à valider le modèle comme moteur SDF. Aucun destinataire cellulaire de consultation ou provider de laboratoire actif n'est encore démontré. Aucune admission n'est activée.

**Validation A8 :** les tests de work package, de construction/readback intake et de rejet des digests/provenances altérés sont ajoutés. Le test opt-in `test_live_sdf_intake_provenance_and_subject_readback_via_openrc_scheduler_b` exerce maintenant la persistance et la relecture CAS par le proxy Git Exchange existant, sur le PostgreSQL installé et le Scheduler B canonique. Ruff, pytest ciblés et ce test live restent à exécuter localement avant de marquer cette tranche validée.

## 16. Gare laboratoire de développement et bundle historique de fabrique

La **Gare** est un laboratoire configuré à part entière. Son modèle
`model:missipy.laboratory.gare`, son identité runtime, son profil et son
catalogue logiciel proviennent de `GareLaboratoryComponent` et de la section
`[laboratories][gare]` de `config/components.ini`. Elle constitue le
laboratoire de développement du SDF et du reste du projet ; elle ne représente
pas une composition runtime des spécialistes.

Le nom historique `build_specialist_gare()` désigne une fabrique qui retourne
une dataclass `SpecialistGare`. Ce bundle transitoire regroupe le composant
racine SDF et les composants standards indépendants qui exécutent certaines
capacités. Il ne représente ni l'instance du laboratoire Gare, ni une relation
de propriété ou d'appartenance. Le véritable composant Gare est construit
séparément par `build_configured_laboratory_components()` à partir de l'INI.

Le catalogue `build_specialist_gare_descriptors()` décrit les capacités du
spécialiste racine SDF. Le descripteur SDF ne déclare aucun
`SpecialistLaboratoryBinding` permanent vers `laboratory:gare`. Les références
à un laboratoire restent attachées aux demandes de visite, messages et
contextes d'échange qui en ont besoin ; elles ne deviennent pas des propriétés
ou variables du spécialiste.

Le bundle `SpecialistGare` regroupe le composant racine
`component:sdf-research-specialist`, puis les deux composants exécutants Love
existants `component:specialist-love-concept-affect` et
`component:specialist-love-relational-dynamics`. Ces deux derniers ne sont
pas des spécialistes autonomes et ne reçoivent aucun
`PortableSpecialistDescriptor`. Ils exposent
`capability_owner_ref=specialist:sdf`, les capacités réellement exécutées
et, pour les visites concernées, les références du laboratoire d'exécution.

Le descripteur SDF porte deux capacités d'accueil/persistance exécutées par le
composant racine, puis deux contrats de délégation, un par composant Love.
Chaque contrat regroupe dans `executor_capabilities` les capacités déjà
implémentées par son exécutant. Cela évite de publier huit sous-capacités
autonomes tout en conservant les capacités existantes et leurs contrats I/O.
Les références de spécialiste encore exigées par les anciens contrats métier
Love restent des identifiants internes historiques, non des identités
supplémentaires dans la Gare ou le Registry.

Les deux intakes successifs sont des étapes du parcours fonctionnel du SDF ;
ils ne sont pas distribués un par composant. Le SDF décide quand utiliser ses
deux exécutants et interprète leurs résultats. Ce déclencheur ne vaut pas
admission : Scheduler B conserve exclusivement la sélection, l'admission, la
réservation, le dispatch et la clôture des tâches.

Le bundle `SpecialistGare` retourne le composant racine et ses exécutants ;
Scheduler B les enregistre chacun derrière son `ComponentProxy` canonique.
Le composant laboratoire `GareLaboratoryComponent` est enregistré séparément
comme laboratoire configuré. Le SDF est initialisé au démarrage sans attendre
Git Exchange ou un intake ; il n'est pas rattaché au cycle de vie de Gare.
Aucun EventBus, DataBus/memfd, Registry, manager, cycle de vie ou Scheduler
parallèle n'est ajouté.

Les capacités Love ne constituent pas des destinataires de consultation
pré-admission du SDF et ne remplacent pas le gateway génératif. Leur backend
actuel demeure lexical stdlib ; `openvino_used=false`, E5 n'est pas un
générateur, et le gateway SDF reste `not_configured`. La déclaration de ces
capacités décrit leur propriété et leur contrat, pas une disponibilité
d'exécution ni une qualification scientifique.

La résolution live d'une capacité est opérée par Scheduler B : il lit le
descripteur du spécialiste, retrouve le contrat de délégation via le nom
opérationnel de `executor_capabilities`, vérifie ses contrats I/O,
`executor_component_ref`, puis exige que le proxy exécutant soit RUNNING et
qu'il confirme par CELL_MESSAGE son `capability_owner_ref`, toutes les
capacités regroupées et son laboratoire éventuel. Cette résolution ne donne
aucune admission et ne déclenche pas seule l'exécution.

Les anciens handlers groupés et le resolver collaboratif natif Love ne sont
pas l'orchestrateur du SDF. Leurs contrats internes peuvent être réutilisés
comme implémentation bornée d'un composant exécutant, mais pas comme chaîne
autonome « premier spécialiste Love → deuxième spécialiste Love ». Les
résultats qui doivent survivre restent persistés et relus via les autorités
PostgreSQL cellulaires existantes.

### 16.1 Du résultat SDF au graphe initial

Le projecteur générique existe déjà dans
`src/context/research_specialist_scheduler_graph_0287.py` :
`project_specialist_plans_to_scheduler_graph()` produit un
`SchedulerTaskGraph` depuis des plans spécialistes et
`register_research_specialist_scheduler_graph()` effectue un enregistrement
asynchrone par un writer cellulaire typé, puis vérifie son readback.
Le store DB-API sous-jacent possède `put_initial_graph()`, mais cette méthode
reste privée au composant PostgreSQL ; le client cellulaire ne l'exposait pas
dans le contrat R16-R68. Cette tranche ajoute
`PostgreSqlCellClient.put_initial_graph()`, qui utilise l'opération
allowlistée `scheduler.continuation.graph.initial.put` avec le schéma
`missipy.scheduler.continuation_graph_initial_put.v1`. Le composant exécute
son store privé sur sa connexion existante et retourne le snapshot relu.
Le runtime ne reçoit ni connexion ni store brut. Cette API n'est toutefois pas
encore appelée depuis le parcours SDF installé.

Un garde-fou source a été ajouté :
`require_unique_sdf_pareto_candidate()`. Il vérifie la correspondance exacte
des candidats du rapport, de la proposition source et du work package, puis
exige une frontière Pareto contenant un unique candidat. Une frontière multiple
ne doit être ni triée arbitrairement, ni fusionnée ; elle attend une sélection
explicite distincte. Quatre tests ajoutés au test du projecteur couvrent
le candidat unique, la frontière multiple, le work package divergent et
l'attente du writer asynchrone ; ils n'ont pas encore été exécutés sur le
checkout local.

Pour projeter le candidat retenu, chaque plan doit porter un binding explicite
vers un `laboratory_ref`, et chaque type de tâche un mapping vers capability,
version de contrat et provider réellement disponibles. Le catalogue actif
`SchedulerHandlerCatalog` vérifie le handler unique et ses contrats I/O exacts.
Un nom de tâche, une compatibilité de laboratoire ou un provider déclaré ne
constitue pas une preuve d'exécution. Ces bindings de production restent à
découvrir et à composer ; aucune valeur n'est à déduire par suffixe.

Après projection, appeler le writer asynchrone
`register_research_specialist_scheduler_graph()`, qui délègue à
`PostgreSqlCellClient.put_initial_graph()` par CELL_MESSAGE et exige le
readback exact. L'opération de composant
`scheduler.continuation.graph.initial.put` réutilise le store DB-API privé
déjà attaché au binding PostgreSQL ; elle ne permet aucune mutation SQL libre
et ne crée aucun store/connexion parallèle. Le raccord de ce writer à la sortie du rapport SDF reste à réaliser ; il ne constitue pas le point de déclenchement initial de l'analyse. La
continuation existante reste alors responsable de READY, de la décision
d'admission, de la réservation et du lancement. READY n'est pas ADMITTED.
Le SDF reste un spécialiste pré-admission et ne devient pas un onzième handler
du bootstrap groupé invariant à dix handlers.

### 16.2 Prochain ordre de livraison

1. Implémenter et composer le gateway cellulaire réel : générateur, destinataires
   de consultation autorisés, reçus idempotents et budgets opérationnels ;
   fournir un exécuteur LLM de production et qualifier ses sorties structurées.
2. Composer l'usage E5 et l'espace mémoire personnel SDF dans la hiérarchie
   réelle : encodage, rappel Qdrant par memfd, réhydratation SQL et contrôle
   d'autorisation par le composant existant.
3. Sélectionner le candidat Pareto non ambigu, lier les plans à un laboratoire,
   un provider et des handlers réellement disponibles, puis projeter,
   enregistrer et relire le graphe.
4. Exécuter un parcours métier simple avec un spécialiste et un provider
   laboratoire réel ; persister/réhydrater résultats, preuves et livrable.
5. Valider défaillances, reçus, reprise, PostgreSQL/Qdrant/E5 et cycle OpenRC
   complet ; publier seulement après autorisation explicite.

La règle normative de cette intégration est
[0300 — handoff SDF pré-admission et construction du graphe Scheduler B](../history/code-rules/0300_sdf_preadmission_scheduler_graph_handoff_rule.md).
Elle complète les règles 0295–0299 sans les remplacer.


## Mise à jour 25 — première frontière d'accès LLM cellulaire

La première tranche de priorité 1 ajoute une frontière d'accès cellulaire
réutilisable pour les modèles génératifs :

- Chaque modèle génératif activé est une instance LLMAccessComponent racine
  indépendante du Registry canonique de Scheduler B et raccordée à l'EventBus
  partagé. Chaque instance possède un seul runtime, un BackendRegistry
  et un InferenceAdapter limités à son modèle.
- La fabrique du Scheduler transmet à chaque `LLMAccessComponent` l'allowlist
  des spécialistes racines effectivement déclarés et composés. Tous les
  spécialistes autorisés peuvent l'adresser par CELL_MESSAGE/EventBus ; le
  SDF en est le premier consommateur, sans le posséder. Gare n'assure pas
  cette composition et ne possède pas les instances LLM.
- Le texte du prompt passe par DataHandle/memfd. Le résultat texte revient
  par un DataHandle distinct, avec digest, modèle servi, révision, backend et
  qualification. Aucune persistance métier n'est effectuée par ce composant.
- Chaque entrée de modèle porte sa propre component_ref dans
  language_models.ini. Le SDF garde un client cellulaire léger par modèle,
  associant model_ref et component_ref. Il ne possède aucun runtime et ne
  réalise aucun appel Python direct à un autre composant.

La méthode d'accès LLM est désormais disponible sur le composant SDF, mais
elle n'est pas encore appelée par un SDFResearchGateway de production.
L'étape suivante reste de construire le gateway concret qui transforme les
opérations du moteur pur SDFResearchSpecialist en consultations cellulaires,
appels LLM bornés et réponses typées avec preuves. Le statut
sdf_gateway_not_composed demeure donc exact jusqu'à ce raccord.

Références : src/contracts/llm_access.py,
src/context/llm_access_component_0302.py,
src/context/sdf_research_specialist_component_0301.py,
src/inference/openvino_genai_runtime.py et règle
0302 — accès cellulaire aux modèles LLM.

## Mise à jour 26 — SDF constructeur des laboratoires et frontières E5/Qdrant — 21 décembre 2026

La responsabilité de préparation scientifique est portée par le SDF : il
construit les blueprints de laboratoires adaptés à chaque work package en
rassemblant capacités, composants exécutants standards, providers/logiciels
disponibles, contrats I/O, budgets, contraintes et dépendances nécessaires.
Gare reste son laboratoire de développement configuré ; elle ne construit pas
les laboratoires de recherche, ne compose pas les composants du SDF et ne
possède pas ceux qu'il consulte. Le bundle historique `SpecialistGare` ne
constitue qu'un assemblage transitoire de la fabrique Scheduler. La composition
runtime réelle reste sous l'autorité du Scheduler B.

Le Scheduler B demeure l'unique propriétaire du cycle de vie des composants,
de la validation des bindings, de l'admission, des réservations, du lancement,
de l'annulation et de la continuation. Les composants sous-jacents à un
laboratoire restent des composants MissiPy distincts derrière leur propre
ComponentProxy. Le SDF demande leurs capacités par CELL_MESSAGE et transporte
les contenus par DataHandle/memfd ; aucun appel Python direct n'est admis.

Le dépôt possède déjà `ResearchSpecialistPlanBinding`, qui lie un
`SpecialistTaskPlan` à un `laboratory_ref`, et
`project_specialist_plans_to_scheduler_graph()`, qui vérifie les capabilities,
versions et contrats contre le HandlerCatalog actif. Le composant SDF ne
construit toutefois pas encore ses laboratoires ni ces bindings dans le chemin
vivant ; les `SDFPlanCandidate` ne portent pas encore de composition de
laboratoire exploitable par ce handoff. **La prochaine tranche de code est
donc la construction SDF des laboratoires de recherche et l'association
explicite plan/laboratoire/capability/contrat, suivies du handoff au projecteur
existant.** Les neuf composants configurés restent de simples catalogues
(`load.status=not_connected`, `execution_backend=not_configured`) tant
qu'aucun provider n'est actif.

La frontière `SDFResearchGateway` reste le protocole interne du moteur pur.
Le composant racine SDF doit en fournir l'implémentation à travers ses clients
cellulaires ; aucun composant ou service runtime distinct n'est créé.
L'implémentation réelle et l'appel à `SDFResearchSpecialist.analyze()`
restent à faire. Les deux composants Love sont des exécutants standards
indépendants enregistrés par Scheduler B, chacun avec son propre
`ComponentProxy` et son cycle de vie. Le bundle `SpecialistGare` peut les
rassembler dans la fabrique, mais le laboratoire Gare ne les possède pas.
Leurs visites requièrent admission et réservation Scheduler.

La cible d'inférence est corrigée : chaque spécialiste qui utilise E5 dispose
d'un composant E5 standard dédié, indépendant, avec ses profils/configuration/
mémoire et son propre cycle de vie. La fabrique Scheduler enregistre cette
instance comme composant pair ; Gare ne la compose ni ne la possède. Il n'y a
ni E5 global mutualisé ni composant par profil de mémoire. Tous les modèles génératifs passent par l'unique `LLMAccessComponent`
global, qui sélectionne chaque backend par `model_ref`. Qdrant est un composant
de service global partagé ; son
binding qdrant-client réel et son authorizer PostgreSQL doivent encore être
composés dans OpenRC. Le binding mono-espace actuel doit évoluer dans le même
composant partagé pour sélectionner les espaces vectoriels compatibles.

Réutiliser `MultilingualE5SmallPipelineFactory`,
`LoveOpenVinoE5AsyncQueryAdapter`,
`LoveQdrantHybridQueryAdapter`,
`LoveQdrantLiveAnalysisProjection` et
`QdrantClientProjectionExecutor`. Ne pas réutiliser le compositeur
tool-bounded complet qui construit un Scheduler secondaire. Aucune
validation Ruff/pytest n'est revendiquée pour cette mise à jour documentaire.

## Mise à jour 27 — lecture cellulaire du catalogue des laboratoires — 21 décembre 2026

La première étape de raccordement SDF/laboratoires est committée :
`SDFResearchSpecialistComponent.discover_laboratory_catalog()` interroge
les neuf `ConfiguredLaboratoryComponent` par `CELL_MESSAGE` et
`ComponentCellAccess`. Le nouveau contrat
`SDFLaboratoryCatalogSnapshot` agrège uniquement les réponses à l'identité
vérifiée, conserve les capacités déclarées et le détail des sondes
logicielles, calcule un digest, et expose les composants dont la réponse a
échoué. Les blocs binaires inattendus sont libérés et invalident l'entrée.

Cette étape ne construit pas encore les laboratoires de recherche. Le
snapshot est un inventaire cellulaire en mémoire ; la présence d'un logiciel
détecté ne prouve pas l'existence d'un provider exécutable. Le statut
`execution_eligibility=not_proven` reste explicite. Le candidat/intake SDF
reste bloqué tant que le port métier interne, les consultations expertes et
les bindings Scheduler ne sont pas reliés.

Prochaine tranche : construire des blueprints de laboratoires dans le graphe
de travail du SDF à partir des besoins de plans et de cet inventaire, puis
résoudre chaque capacité contre les types de tâches, capabilities/version et
contrats I/O réels du HandlerCatalog. Ne pas fabriquer de
`ResearchSpecialistPlanBinding` sans ce mapping, et laisser Scheduler B
seul contrôler la validation finale, le graphe, l'admission et le lancement.


## Mise à jour 28 — blueprints de laboratoires SDF pré-admission — 21 décembre 2026

Le SDF lit maintenant, via `ComponentCellAccess`, le contexte live des
deux composants Love indépendants enregistrés par Scheduler B au moyen de
`component.context.request`. Le snapshot valide l'identité de chaque
composant, son ComponentProxy `RUNNING`, son propriétaire de capacité
`specialist:sdf`, ses capacités et l'autorité Scheduler. Les références de
laboratoire sont vérifiées dans les demandes de visite concernées ; la lecture
du contexte ne crée aucune appartenance permanente et ne soumet aucune visite.

Le module `context.sdf_research_laboratory_blueprint` compose ensuite un
blueprint de recherche à partir du candidat, du catalogue des neuf laboratoires,
des contextes des composants exécutants et du descripteur du spécialiste SDF. Il garde les objets
`SpecialistTaskPlan` / `SpecialistTaskRequest` canoniques, donc leurs
dépendances, contrats, contraintes, critères, preuves, contexte, artefacts
d'entrée, idempotence et éventuel binding d'inférence déclaratif sont
préservés. Les rapprochements de capabilities utilisent des identifiants
exacts. Les neuf composants génériques restent des candidats de catalogue,
pas des providers. Les capacités Love regroupées ne sont rapprochées que si
le descripteur, l'enveloppe I/O et le contexte live concordent.

**État :** chaque blueprint reste bloqué. Le mapping explicite
`task_type_ref` vers `capability_ref` / version du HandlerCatalog actif et
le profil de ressources Scheduler restent à résoudre. Les plans couvrant
plusieurs laboratoires exigent une division explicite. Aucun
`ResearchSpecialistPlanBinding`, graphe, visite ou admission n'est créé.
La prochaine étape est l'introspection des bindings et contrats réellement
présents dans le HandlerCatalog, suivie d'un mapping explicite et testable ;
aucune correspondance ne sera déduite des noms ou des probes.


## Mise à jour 29 — audit du HandlerCatalog réel et clé de binding complète — 21 décembre 2026

L'introspection des sources a confirmé que la résolution d'un handler ne peut
pas être faite à partir d'une capability et d'une version seules. La clé
officielle de `SchedulerHandlerCatalog` est exactement
`command_type + capability_ref + contract_version`. Or
`SpecialistTaskRequest` ne transporte que son `task_type_ref`, sa capability
métier et ses références de contrats I/O : la classe Python de commande et la
version du Handler doivent être fournies par un mapping d'intégration explicite.

Le validateur `validate_specialist_handler_bindings()` a donc été durci : il
exige maintenant le mapping `command_type_by_task_type`, une
`capability_ref` et une version positive explicite pour chaque type de tâche,
puis appelle directement `SchedulerHandlerCatalog.resolve()` avec la clé
complète et vérifie les contrats I/O exacts. Le projecteur
`project_specialist_plans_to_scheduler_graph()` exige également la version
pour chaque tâche ; aucun `v1` implicite n'est retenu. Les tests ajoutés
couvrent deux handlers partageant la même capability/version mais ayant des
types de commande différents, le refus d'un type absent, l'absence de version
et le refus de contrats I/O absents ou divergents.

L'audit du chemin runtime a aussi établi une limite distincte : le
`Scheduler.__init__()` canonique ne reçoit pas de `SchedulerHandlerCatalog`
et `build_autonomous_scheduler()` ne le construit ni ne l'injecte encore.
Les bootstraps historiques GitHub Research Love composent leurs propres
catalogues, hors du chemin OpenRC canonique. Le manifeste de dix handlers
concerne ce pipeline historique : ils utilisent
`GitHubResearchSchedulerCommand` en version 1 et leurs descripteurs ne
déclarent pas les contrats I/O requis par le validateur SDF. Ils ne peuvent
donc pas servir de raccourci de binding SDF ni prouver un catalogue actif
dans Scheduler B.

**État :** aucune correspondance SDF réelle n'est encore disponible. Les
blueprints restent bloqués ; aucun `ResearchSpecialistPlanBinding`, graphe,
visite ou admission n'est produit. Le prochain travail doit d'abord définir le
type de commande et le handler SDF qui transmettent une demande cellulaire au
composant/provider standard, puis composer leur catalogue immuable et leur
fabrique dans le Scheduler B canonique en réutilisant le cycle d'admission,
de lancement et de persistance existant. Les appels aux exécutants Love
doivent rester derrière leurs ComponentProxy et après admission. Les profils
de ressources et l'autorité du provider restent à résoudre séparément.


## Mise à jour 30 — catalogue statique injecté dans Scheduler B — 21 décembre 2026

Le point d'intégration R27 est maintenant réalisé au niveau statique :
`build_autonomous_scheduler()` construit explicitement
`SchedulerHandlerCatalog(HANDLER_TYPES)` depuis les dix handlers Love
déclarés, puis l'injecte dans `Scheduler.__init__()`. Le noyau expose
`Scheduler.resolve_handler_binding()`, qui résout exactement
`command_type + capability_ref + contract_version`. Le catalogue reste
immuable et ne crée aucune instance de handler.

Cette avancée ne constitue pas un mapping SDF. Les dix types catalogués
utilisent `GitHubResearchSchedulerCommand` v1 et leurs propres contrats ;
ils ne correspondent pas automatiquement aux `SpecialistTaskRequest` du
SDF. Aucun `ExplicitSchedulerHandlerFactory`, fournisseur d'instance,
lecteur READY, transaction de lancement ou pipeline d'exécution n'est encore
composé dans l'OpenRC canonique. Le verrou
`handler_admission.enabled=false` reste donc inchangé.

**État :** la résolution statique est disponible dans Scheduler B, mais les
blueprints SDF restent bloqués. Il faut d'abord obtenir un plan SDF issu d'un
gateway et de destinataires cellulaires réels, puis définir pour ses tâches
les types de commande, capabilities, versions, contrats I/O, providers et
profils de ressources vérifiables. Seulement après cela pourront être composés
la fabrique explicite et le cycle READY/admission/lancement/exécution durable,
sans réutiliser artificiellement les dix handlers Love historiques.

## Mise à jour 31 — Go SDF : initialisation, développement et périmètre de la première livraison

Cette mise à jour prévaut sur les formulations plus anciennes de ce plan qui limitaient le SDF à un rôle de cadrage/rapport ou faisaient de la construction d'un laboratoire exécutant le préalable à toute analyse.

### Décisions de composition

- Relay, Kiosk et Metro Opera sont des composants standard indépendants ; le SDF ne les instancie ni ne les possède.
- Le SDF utilise leurs interfaces cellulaires selon ses besoins : Relay pour les capacités d'équipement, Kiosk pour consulter le catalogue immuable, Metro Opera pour les services qu'il expose. Leurs identités et cycles de vie restent indépendants.
- Une nouvelle capacité validée peut enrichir Kiosk par une nouvelle version immuable, sans modifier les versions antérieures.
- La Bibliothèque est un composant standard autonome, indépendant et extérieur aux laboratoires. Elle entretient ses propres registres et connaissances ; elle n'est pas instanciée par un laboratoire. Son développement est traité ultérieurement.
- Les paramètres appris restent propres à l'apprentissage et à la mémoire du spécialiste. Les INI déclarent les composants validés et leur disponibilité/fabrique ; ils ne représentent pas tous les paramètres d'initialisation et ne stockent pas les acquis.

### État machine et Copilot

Le flux existant est conservé, sans agrégateur runtime supplémentaire :

- `LinuxHardwareCollector` est une racine standard de la composition Scheduler B. Son `tick()` collecte en mémoire à intervalle de 30 secondes ; son contexte expose le dernier échantillon horodaté et sa capacité d'historique, tandis que les requêtes cellulaires `hardware.snapshot.request`, `hardware.metrics.request` et `hardware.history.request` exposent les données retenues. Les mesures présentes couvrent le nombre de CPU logiques, les moyennes de charge 1/5/15 minutes, la fréquence CPU si sysfs la fournit, la mémoire totale/libre/utilisée estimée et les températures exposées par thermal sysfs. L'échantillon porte son statut et ses erreurs ; `GitExchangeServerProcessor` recalcule sa fraîcheur à partir de `observed_at` et de l'intervalle de collecte (frais jusqu'à deux intervalles).
- `KernelTelemetry` est une autre racine standard indépendante. Il observe les tracepoints eBPF fork/exec/exit depuis son attachement, conserve un historique borné, et ne publie ni état ni lots automatiquement. Son contexte expose désormais disponibilité, fraîcheur, capacités, interfaces de requête et compteurs ; la sélection cellulaire fournit les événements détaillés, avec âge et score d'intérêt décroissant (demi-vie configurée), sans donner de contrôle sur les processus.
- `GitExchangeServerProcessor` demande au Scheduler les contextes de tous les composants enregistrés par `CONTEXT_REQUEST`, transforme les réponses en `ServerComponentStateSnapshot` et publie l'artefact Git `server_context`. Il ajoute séparément les compteurs de télémétrie du Scheduler. Pour `KernelTelemetry`, ce snapshot générique contient le contexte et les compteurs, pas le lot d'événements eBPF ; celui-ci reste accessible par la requête cellulaire dédiée. Git Exchange demeure une intégration facultative indépendante, hors du SDF.
- Le SDF dispose de sa frontière cellulaire générique, mais `SDFResearchSpecialistComponent` ne demande pas encore directement les snapshots matériels ni les sélections eBPF. Lorsqu'il en aura besoin pour son analyse, il adressera les producteurs indépendants par leurs interfaces cellulaires existantes ; il ne dépendra pas de l'artefact Git `server_context` et ne les possédera.

Le premier état Copilot reste une vue opérationnelle limitée : il ne transmet pas les contrats I/O détaillés, les paramètres privés ou les contextes internes des composants. Aucun nouveau composant d'état machine ni nouveau contrat de snapshot n'est nécessaire.

### Première cible fonctionnelle SDF

Le SDF reçoit la demande humaine vérifiée et l'orientation Copilot hint-only. Il utilise, via leurs interfaces cellulaires, les composants indépendants Relay, Kiosk et Metro Opera, ainsi que ses connaissances, son LLM, son E5 et sa mémoire, pour :

1. comprendre l'objectif et les propositions Copilot ;
2. confronter les spécialistes, composants et capacités proposés à ce qu'il peut réellement connaître ;
3. approfondir et développer la proposition, sans remplacer arbitrairement les éléments suggérés ;
4. produire un plan métier structuré, des hypothèses, critères, axes, dépendances, limites et blueprints pré-admission ;
5. conserver provenances, versions, évaluations et checkpoints par les mécanismes PostgreSQL existants.

Les plans restent des propositions jusqu'à leur validation par Scheduler B. Le SDF ne crée pas de graphe exécutable, ne réserve aucune ressource, ne lance aucune visite et ne contourne pas l'admission.

### Ordre de réalisation

1. Vérifier les références, contrats et clients cellulaires des composants indépendants Relay, Kiosk et Metro Opera dans la composition globale existante ; ne pas les réinstancier ni les rattacher au cycle de vie du SDF.
2. Actualiser le contexte machine par les producteurs existants si les champs publiés ne reflètent plus l'installation actuelle.
3. Raccorder l'appel génératif cellulaire déjà disponible au véritable traitement SDF ; qualifier explicitement le modèle et valider strictement ses sorties structurées.
4. Raccorder l'E5 individuel et la mémoire personnelle du SDF avec le PostgreSQL/Qdrant cellulaires existants ; le rappel sémantique fournit des références candidates, PostgreSQL réhydrate les contenus et preuves.
5. Implémenter le gateway interne concret dans le composant SDF, avec destinataires réels, corrélation, idempotence, reçus durables et checkpoints/relecture.
6. Faire passer le moteur `SDFResearchSpecialist.analyze()` du chemin bloqué au traitement réel de l'intake, sans inventer de consultation experte : les lectures de catalogues restent des lectures de contexte.
7. Produire et relire le rapport et les plans SDF. Le mapping vers les handlers et le graphe Scheduler B vient après la validation du plan.

### Hors périmètre de cette livraison

La réalisation d'un premier laboratoire exécutable, de ses fournisseurs logiciels et de ses handlers spécialisés est reportée à une phase ultérieure. La Bibliothèque est un composant indépendant, extérieur aux laboratoires ; son développement est également différé. Le SDF doit d'abord être capable d'analyser et de développer une proposition avec les composants disponibles ; l'absence actuelle d'un provider de laboratoire interdit l'exécution, pas l'analyse pré-admission.

### Écart de preuve de composition

Au HEAD audité `3d7ae072066ea30499a5f9f1520a68864f17ac4c`, le chemin canonique visible dans `build_autonomous_scheduler()`, le bundle de fabrique `build_specialist_gare()` et `config/components.ini` n'expose toujours pas les références de composition ni les routes cellulaires de Relay, Kiosk et Metro Opera. La composition Scheduler étudiée enregistre les producteurs matériels/eBPF, les racines spécialistes et les laboratoires configurés ; Gare apparaît comme laboratoire configuré indépendant, pas comme wrapper de composition. Aucune référence Relay/Kiosk/Metro Opera n'y apparaît. Leur emplacement réel reste donc à localiser avant de valider l'étape 1 ; ce constat n'autorise ni leur recréation ni leur rattachement au cycle de vie du SDF.


### Verrou préalable à la première interprétation LLM

L'audit [SDF_INITIAL_LLM_ANALYSIS_READINESS_0304.md](../history/architecture/SDF_INITIAL_LLM_ANALYSIS_READINESS_0304.md)
distingue le client cellulaire déjà disponible de son usage métier, encore
absent de `on_cell_message()`. Le premier appel ne sera activé qu'après
déclaration explicite du modèle, de son opt-in expérimental, du délai et du
budget d'appels, puis mise en place d'un contrat JSON strict et d'une
persistance append-only avec readback. Le composant LLM ne fournit pas encore
de reçu durable réconciliable : une génération commencée mais non persistée
doit rester ambiguë et ne pas être répétée automatiquement. Aucun timeout ni
budget n'est ajouté par défaut.


## Correction de composition — 22 décembre 2026

Les composants principaux d'intake sont indépendants du SDF. Ils collectent,
valident et persistent les demandes selon leurs contrats, puis transmettent au
SDF uniquement les intake validés par `CELL_MESSAGE`. Le SDF ne les instancie
pas, ne les possède pas et ne les poll pas ; il contrôle la provenance et la
cohérence durable de l'intake reçu avant son traitement scientifique.

Scheduler B enregistre ces producteurs comme composants indépendants de la
racine SDF. Le laboratoire Gare est un composant configuré distinct ; il ne
compose pas les producteurs et ne possède pas leurs proxies. Git Exchange,
actuellement producteur d'intake du flux décrit, est enregistré séparément de
la racine SDF. Les exécutants Love et tout autre composant standard mobilisable
par le SDF sont eux aussi enregistrés comme composants indépendants ; le SDF ne
possède aucun composant runtime. `capability_owner_ref` désigne le propriétaire
métier d'une capacité et ne crée pas de relation parent/enfant dans le Registry.

### État de la persistance des opérations de recherche SDF — 31 décembre 2026

Le module `src/context/sdf_search_operation_persistence_0308.py` persiste désormais les résultats typés des opérations `consult`, `assess` et `propose_variants` dans l'autorité SQL existante, avec clés d'idempotence, digests et readback vérifié. Cette brique est testée indépendamment ; sa présence ne signifie pas que le moteur `SDFResearchSpecialist.analyze()` est raccordé au traitement runtime. La composition métaclassique du SDF reste gouvernée par `COMPONENT_LABORATORY_SPECIALIST_MODEL.md` et la règle générale : aucune métaclasse métier `Specialist` ne sera créée avant démonstration de propriétés et contrats réellement communs.


## Mise à jour 32 — contexte matériel et télémétrie bornés dans l'analyse SDF — 1er janvier 2027

Le SDF interroge désormais, par son `ComponentCellAccess` et dans le Scheduler B
existant, les deux producteurs déjà composés :

- `component:linux-hardware-collector` avec
  `hardware.snapshot.request` pour le dernier échantillon physique ;
- `component:kernel-telemetry` avec
  `kernel.telemetry.status.request` pour le statut et les compteurs agrégés.

Les deux lectures sont ponctuelles et parallèles, liées à l'invocation. Le SDF
vérifie l'enveloppe cellulaire et la forme des données, conserve les références,
l'horodatage et un digest du contexte, puis ajoute ce résumé borné au prompt
d'analyse initiale. Les erreurs, échantillons absents et réponses invalides
restent des statuts explicites non bloquants.

Les mesures matérielles sont exclusivement physiques : elles ne constituent
aucune capacité logique Scheduler et ne permettent pas d'inférer une réservation
ou une admission. La requête de télémétrie ne récupère ni snapshot de processus,
ni événement brut, ni PID, ni ligne de commande ; seuls les compteurs agrégés
sont transmis au LLM. Cette tranche ne crée aucune boucle, aucun composant,
aucun store ni canal de transport.

Cette mise à jour ne valide pas encore la composition de Relay, Kiosk, Metro
Opera ou Bibliothèque, dont les références et contrats restent à localiser ;
elle ne les remplace pas et ne les réinstancie pas. Elle ne modifie pas les
handlers historiques ni les politiques d'admission. La règle dédiée est
`doc/history/code-rules/0310_sdf_machine_context_enrichment_rule.md`.


## Mise à jour 33 — remise durable du rapport au Scheduler B — 1er janvier 2027

Le résultat scientifique SDF est maintenant remis au Scheduler B canonique
après la persistance et la relecture du checkpoint terminal. Le SDF émet
`EventType.SDF_RESEARCH_REPORT` par sa façade d'événements liée au proxy,
avec une soumission de références corrélée à l'identité d'invocation, au run
intake, au work package, à la demande humaine, au rapport et à la révision du
checkpoint. Le contenu scientifique complet n'est pas recopié dans
l'événement.

Le Scheduler revalide l'identité source, relit le dernier checkpoint SQL et
reconstruit le résultat au moyen de
`sdf_research_result_from_finished_checkpoint()`, fonction pure sans appel
modèle/provider. Il relit aussi l'invocation immuable et compare la demande
humaine, son digest, l'intake, le work package, la filiation Copilot hint-only,
le scientifique et l'artefact sujet. Le payload transmis doit correspondre
exactement à la soumission reconstruite depuis les objets SQL.

Après cette vérification, Scheduler append un reçu de réception dans les
opérations génériques PostgreSQL `context.object` / `context.revision`.
La révision du reçu est enfant de celle du checkpoint terminal ; l'écriture
est relue en bundle et le rejeu identique retourne le même reçu. Le SDF attend
cet accusé avant de terminer l'invocation. Si la réponse est perdue, le
checkpoint terminé est réutilisé et la notification est rejouée sans répéter
les opérations scientifiques.

Ce reçu ne constitue qu'une prise en compte du rapport. Il ne sélectionne
aucun candidat, ne construit aucun `ResearchSpecialistPlanBinding`, graphe
ou tâche, ne promeut pas READY, n'admet aucun travail et ne lance aucun
spécialiste. Les dix handlers historiques restent inchangés et
`handler_admission.enabled=false` n'est pas modifié. La règle normative
dédiée est
[`0311_sdf_scheduler_report_handoff_rule.md`](../history/code-rules/0311_sdf_scheduler_report_handoff_rule.md).
