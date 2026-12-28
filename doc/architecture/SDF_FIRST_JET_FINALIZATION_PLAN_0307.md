# Plan de finalisation du premier jet SDF — 0307

## Statut et portée

- Révision : 28 décembre 2026.
- Dépôt : `newicody/autodoc`.
- Branche : `docs/unification-027x`.
- Base de l'audit : HEAD `9ee436af3979207bda9a6eabdcb379d1dac27ade`.
- Référence métier : section « Go SDF » de `doc/ROADMAP.md` du 22 décembre 2026.
- Objectif : achever le premier parcours SDF utile, avec les composants et logiciels déjà présents, sans multiplier les runtimes ni préparer à l'avance tout l'écosystème logiciel.

Ce document remplace les formulations antérieures de 0307 qui pouvaient laisser entendre qu'il fallait créer un nouveau moteur, un gateway séparé ou une boucle d'exécution SDF. Ce n'est pas le cas.

## 1. Architecture à préserver impérativement

### Un seul runtime SDF, possédé par Scheduler B

Le runtime SDF est le composant racine existant `component:sdf-research-specialist`, composé par la Gare et enregistré par Scheduler B derrière son `ComponentProxy`.

- Scheduler B compose, initialise, ordonnance et arrête les composants. Il reste l'unique propriétaire du cycle de vie.
- Le composant SDF déjà enregistré traite les demandes qui lui sont adressées. On ne crée pas une seconde instance runtime du SDF, un nouveau moteur de service, un worker, un gestionnaire, une boucle, un thread ou un Scheduler.
- `SDFResearchSpecialist` dans `src/experts/sdf_research_specialist.py` est une classe métier pure déjà présente. Son `analyze()` est une méthode de traitement, pas un composant, un processus ou une boucle d'orchestration. Son raccord éventuel se fait dans le composant SDF existant et dans le traitement cellulaire déjà géré par Scheduler B.
- Les objets de recherche, candidats, plans, budgets, résultats et checkpoints restent dans le graphe de travail vivant du traitement. Seules les preuves durables nécessaires à la reprise et à la validation sont persistées.

Aucune modification opportuniste de `Scheduler.run()` n'est requise. Aucun `asyncio.run()`, `create_task()`, thread ou event loop supplémentaire ne doit être ajouté pour faire tourner SDF.

### Aucun Gateway runtime ou classe passerelle séparée

La règle 0297, points 101 et suivants, fixe le sens de `SDFResearchGateway` :

- `SDFResearchGateway` est le port/protocole fonctionnel interne du moteur pur.
- Il ne doit pas devenir un composant, un service, un runtime, un gestionnaire ni une nouvelle classe de passerelle parallèle.
- Le composant SDF existant fournit les opérations de ce port avec les clients cellulaires qu'il possède déjà : `LLMAccessCellClient`, `SpecialistE5CellClient`, `SpecialistMemoryQdrantCellClient`, `PostgreSqlCellClient` et les requêtes vers les autres composants via `ComponentCellAccess`.
- Le code manquant est le raccordement des opérations au composant SDF existant, pas la création d'une nouvelle brique Gateway.

Le protocole pur expose déjà `recipient_ref()`, `find_receipt()`, `consult()`, `assess()` et `propose_variants()`. Les opérations réellement disponibles doivent être reliées aux frontières cellulaires existantes. Une opération sans destinataire, contrat, autorisation ou reçu prouvé reste bloquée ; aucun comportement simulé n'est ajouté pour remplir le protocole.

### Communication entre composants

Toutes les interactions entre composants suivent le chemin canonique :

`composant appelant → ComponentCellAccess.request_cell() → Scheduler B / EventBus → ComponentProxy destinataire → CELL_MESSAGE → réponse corrélée`.

- Ne pas appeler directement une méthode Python d'un autre composant.
- Ne pas publier des commandes métier par un nouvel EventBus ou par un chemin parallèle.
- Les enveloppes portent références, schémas, corrélation, identité et état.
- Les corps volumineux et résultats passent par les `DataHandle`/memfd existants ; les payloads JSON ne contiennent pas de corps ou vecteurs volumineux.
- EventBus/Cell Lens restent sur leurs contrats actuels. L'observation passive n'est pas une voie de commande.

### Composants existants : réutiliser, ne pas recréer

- **E5 SDF** : conserver le composant dédié `SpecialistE5EmbeddingComponent`, son client `SpecialistE5CellClient`, ses profils et la factory/pipeline déjà existants.
- **LLM** : conserver le `LLMAccessComponent` indépendant par modèle et son `LLMAccessCellClient`. Le modèle Qwen3 est actuellement `experimental` ; il ne devient pas qualifié par simple utilisation.
- **Qdrant** : conserver l'unique composant Qdrant partagé, son binding et l'authorizer PostgreSQL. SQL reste l'autorité ; Qdrant ne fournit que des références candidates et le contenu est réhydraté depuis PostgreSQL.
- **PostgreSQL/CAS** : conserver le composant SQL, le binding, `PostgreSqlCellClient`, les opérations génériques `context.object`, `context.revision`, `context.artifact` et leurs readbacks.
- **Git Exchange / LocalProcess** : conserver les composants, watcher, processeur, client cellulaire et opérations allowlistées déjà installés. Ne pas créer un second polling runtime ni utiliser LocalProcess comme lanceur générique de logiciels.
- **Codecs SDF** : réutiliser `contracts.sdf_specialist_codec`, `experts.sdf_research_specialist_codec` et les codecs de plans/tâches spécialistes existants.
- **Messagerie spécialiste v2** : `SpecialistLaboratoryMessageV2` est un contrat de données, pas une route active. Il ne prouve ni transport, ni destinataire, ni dispatch Scheduler. Ne l'utiliser qu'avec un raccord cellulaire réel et testé.

Les adaptations doivent être faites dans les composants, clients et fabriques existants, après l'audit 0132/0133. Une nouvelle classe n'est permise que si le contrat exige réellement un objet de données métier supplémentaire ; elle ne devient pas un nouveau runtime.

## 2. Relay, Kiosk et Metro Opera

La règle 0297, points 108–109, décrit trois composants standard indépendants :

- Relay expose les capacités d'équipement ;
- Kiosk expose le catalogue immuable des composants et capacités disponibles ;
- Metro Opera expose ses propres services, utilisables par SDF via leurs interfaces cellulaires.

Ils appartiennent à la composition indépendante de Scheduler B. Ils ne sont ni instanciés ni possédés par le SDF. Le SDF les découvre et les adresse via leurs références et contrats cellulaires ; il ne construit ni leurs instances ni leurs proxies. Une évolution du catalogue Kiosk crée une nouvelle version immuable.

**Écart du checkout audité :** dans `build_autonomous_scheduler()`, `build_specialist_gare()` et `config/components.ini`, les références, fabriques et enregistrements de Relay, Kiosk et Metro Opera ne sont pas actuellement retrouvés. Cela diverge de l'architecture décidée dans la règle 0297 et la roadmap. Il faut retrouver la composition/fabrique réellement prévue et la réconcilier avec le bootstrap Scheduler B. Cette absence dans le chemin audité n'autorise pas à recréer ces composants dans SDF ni à en inventer les contrats. Aucun appel SDF vers eux ne sera activé tant que leur identité et leur contexte live ne sont pas vérifiés.

La Bibliothèque reste un composant standard indépendant, hors des laboratoires ; son développement est différé comme le prévoit la roadmap.

## 3. État de départ constaté dans les sources

### Déjà présent

| Surface | État vérifié |
|---|---|
| Scheduler B et Gare | Composition canonique existante ; composants enregistrés derrière leurs proxies. |
| Composant racine SDF | Présent, cellulaire, avec découverte des catalogues, mémoire et clients LLM/E5/Qdrant. |
| Intake Git Exchange | Validation du contexte, de la filiation Issue, du corps humain, des digests et de la provenance Copilot. |
| Invocation SDF | Identité immuable, persistance SQL/CAS, statut append-only et readback. |
| E5 personnel | Provisionnement du profil et embedding réel du passage humain. |
| Qdrant | Projection et rappel cellulaire ; contenu réhydraté et validé par PostgreSQL. |
| Inventaire | Les neuf catalogues de laboratoires sont lus par CELL_MESSAGE ; ils restent descriptifs. |
| Blueprints | Le SDF construit déjà des blueprints pré-admission et conserve explicitement les bloqueurs. |
| Recherche SDF | Classe métier `SDFResearchSpecialist`, méthode `analyze()`, contrats, codecs, Pareto, reçus et checkpoint/reprise présents. |
| Projection Scheduler | Garde-fou Pareto, projecteur, bindings et écriture/readback de graphe par le composant PostgreSQL existants. |
| LLM | `LLMAccessComponent` et son client cellulaire sont composés. `generate_with_llm()` existe côté SDF mais n'est pas encore appelé par le traitement d'intake. |
| Approbation de projet | `ResearchProjectSnapshot` possède déjà `proposed/approved/rejected`, `approval_ref`, `approval_actor_ref` et la persistance append-only correspondante. |

### Limites réellement constatées

1. `SDFResearchSpecialistComponent.on_cell_message()` vérifie l'entrée, construit le candidat racine, prépare la mémoire, découvre les catalogues et construit les blueprints, puis écrit `blocked / sdf_gateway_not_composed`. Il ne raccorde pas encore les opérations du port SDF au traitement de recherche.
2. Le LLM est composé, mais le traitement d'intake ne l'appelle pas. Le modèle configuré est expérimental et sa révision locale n'est pas épinglée. Les garde-fous de la règle 0302 restent obligatoires.
3. Le passage mémoire E5 est produit et Qdrant peut le projeter/rappeler ; l'utilisation effective d'un rappel personnel dans le contexte du raisonnement SDF n'est pas encore démontrée.
4. Aucun destinataire de consultation pré-admission ne doit être inféré depuis les neuf catalogues. Les deux composants Love exécutants exigent admission et réservation Scheduler ; ils ne sont pas des cibles de consultation pré-admission.
5. Le protocole `SDFResearchGateway` est présent, mais ses opérations ne sont pas réellement reliées depuis le traitement du composant SDF. Cela signifie « port non raccordé », pas « besoin d'un composant Gateway ».
6. Les blueprints restent bloqués par le mapping Handler/capability/version/contrats I/O, les profils de ressources et l'absence de provider de visite prouvé. Ne pas supprimer ces bloqueurs artificiellement.
7. Le catalogue Scheduler contient les dix handlers du pipeline GitHub Research Love. Ils ne sont pas des handlers SDF génériques. Ne pas ajouter un onzième handler à l'invariant Love et ne pas réutiliser un handler incompatible.
8. `handler_admission.enabled=false` reste actif. Aucun timeout, budget, retry, coût ou profil de ressources n'est inventé.
9. L'intake `accept_orientation()` produit actuellement un paquet Love et une tâche `love.concept_analysis`. Cet adaptateur métier doit rester compatible avec le parcours Love ; il ne doit pas devenir par défaut le contrat de tout développement SDF.
10. LocalProcess reste un service GitHub allowlisté, pas un exécuteur général de commandes ou de logiciels.

Les validations communiquées par l'utilisateur sur le code antérieur couvrent l'intake, E5, la projection/récupération Qdrant et les règles ciblées. Elles ne prouvent pas encore l'analyse SDF active, l'utilisation du LLM, le cycle humain multi-tours ni une admission/exécution SDF.

## 4. Nouvelle fonctionnalité requise : intake humain itératif avant lancement

Le flux courant est essentiellement à un tour : `issues.opened` produit le cadrage initial ; Git Exchange crée une Issue de réponse et publie `server_context` ; Copilot produit une orientation ; Git Exchange valide et persiste l'intake. Le workflow `autodoc-controlled-research.yml` ne traite que `issues.opened` et fixe le cycle à 1. Le workflow `autodoc-copilot-orientation.yml` traite un `server_context` à la fois. Le workflow `autodoc-copilot-refinement.yml` restant dans le dépôt est l'ancien chemin v1 `server-response.json` → `copilot-refined.json`, pas une boucle v2 actuelle. Aucun traitement des commentaires humains de réponse n'a été retrouvé dans l'intake actif.

Il faut permettre plusieurs allers-retours humains/Copilot sans démarrer le travail exécutable trop tôt, en réutilisant Git Exchange et les contrats de projet existants.

### Modèle métier

1. Une Issue humaine initiale fixe la racine du projet et le premier texte faisant autorité.
2. Git Exchange et Copilot produisent le contexte et l'orientation non autoritaire ; MissiPy fournit une Issue de réponse liée à la racine.
3. L'humain peut répondre, corriger, ajouter des contraintes ou reformuler. Chaque tour est une nouvelle révision humaine identifiable, horodatée, digestée et liée à la révision précédente. Aucun contenu précédent n'est écrasé.
4. Copilot peut reprendre cette nouvelle version et proposer une orientation révisée. Cette orientation reste consultative et n'est jamais l'autorité.
5. MissiPy retourne une nouvelle réponse liée au même projet/racine. Le processus peut se répéter autant de fois que nécessaire, chaque cycle étant corrélé et idempotent.
6. L'humain valide explicitement la version courante. L'approbation porte sur une révision et un digest exacts, avec un acteur vérifié ; elle ne s'applique pas automatiquement à une révision ultérieure.
7. Après une modification humaine, l'approbation précédente ne vaut plus pour le nouveau contenu. Le nouveau cycle repasse en `proposed` et attend une validation explicite.
8. Après validation, Scheduler B reçoit l'intention courante. Cette approbation humaine ne vaut toujours pas admission : Scheduler B vérifie ses propres handlers, capacités, budgets, réservations et politiques avant toute exécution.

### Réutilisation des mécanismes déjà présents

- Garder les Issues racine/source/résultat distinctes et la résolution de parentage GitHub par `GitHubIssueProjectGraphQLLineageResolver`.
- Réutiliser `cycle_ordinal`, `parent_revision_ref`, `_find_parent_revision()` et les snapshots de projet append-only. Chaque cycle doit référencer la révision SQL précédente du même `project_ref`.
- Réutiliser le snapshot d'Issue humaine, `request_artifact_ref`, `request_revision_timestamp`, SHA-256, CAS/DataHandle/memfd et `load_github_research_love_intake_cellular()`.
- Réutiliser les artefacts Git v2, leurs chemins root-scoped, les digests, les références de prédécesseur et le watcher Git Exchange existant.
- Réutiliser `ResearchProjectSnapshot.approval_state` : `proposed`, `approved`, `rejected`. Les états approuvés/rejetés exigent déjà `approval_ref` et `approval_actor_ref`. Persister chaque décision dans une nouvelle révision append-only ; ne jamais muter l'objet ou la révision précédents.
- Réutiliser l'Issue de réponse serveur et les publishers GitHub déjà possédés par Git Exchange. Les réponses et plans doivent être associés au bon cycle et au digest de la demande à laquelle ils répondent.
- Étendre les workflows et scripts existants dans `templates/github/projects-repository/` et leur déploiement dans `newicody/projects`. Aucun nouveau service, poller, worker, bot autonome ou bus n'est nécessaire.

### Décision d'entrée humaine à garder explicite

La source actuelle du contenu autoritaire est le corps de l'Issue humaine relu via l'API GitHub, normalisé et persisté par CAS. L'intake actif ne consomme pas les commentaires comme des demandes. Le premier incrément doit conserver une seule voie faisant autorité : une nouvelle révision humaine formalisée dans la demande GitHub, puis relue et digestée par le chemin existant. Les commentaires peuvent servir à la discussion, mais ne doivent pas être fusionnés implicitement dans le corps autoritaire.

Si le parcours retenu permet de répondre par une nouvelle Issue, son parentage doit être une vraie relation GitHub vérifiée par GraphQL ; le champ texte `result_parent_ref` du formulaire ne constitue pas à lui seul une preuve de parentage. Si le parcours retient la modification de l'Issue source, le workflow doit écouter `issues.edited` en plus de `issues.opened` et créer un nouveau cycle seulement lorsqu'une révision du contenu humain est détectée. Dans les deux cas, le numéro de cycle est monotone, le parent SQL est explicite et les modifications automatiques de bloc d'activité sont retirées exactement comme l'exige la règle 0297, point 92.

L'implémentation ne doit pas activer simultanément plusieurs voies d'entrée approximatives. Le corps humain relu reste l'autorité ; les avis Copilot, les commentaires automatiques et le statut ProjectV2 ne sont jamais des approbations humaines.

### Séparation entre dialogue, analyse et lancement

- Les cycles de clarification enregistrent les propositions, les inconnues, les questions et les réponses dans les révisions existantes.
- Une analyse SDF pré-admission peut préparer un plan de travail courant à partir d'une demande humaine vérifiée, mais ne réserve ni ressource, ni composant, ni visite et ne lance aucun logiciel.
- Le traitement d'orientation actuel invoque immédiatement SDF après chaque `accept_orientation()`. Ce déclenchement doit être aligné sur l'état humain courant : il ne doit pas transformer une orientation Copilot proposée en demande approuvée, ni démarrer le graphe exécutable.
- La validation humaine doit être liée au digest exact et au cycle. Le Scheduler reste ensuite libre d'accepter, de différer ou de refuser l'admission.
- Une orientation Copilot révisée ne remplace jamais la demande humaine. Si l'humain choisit d'adopter une reformulation, il doit créer/approuver une nouvelle révision humaine distincte, conformément aux points 90 et 96 de la règle 0297.
- Le statut ProjectV2 est une projection de suivi uniquement ; il ne remplace ni `approval_state`, ni l'autorité Scheduler.

## 5. Ordre de finalisation corrigé

### Étape 0 — Vérifier la composition des composants déjà décidés

Vérifier et réconcilier les vraies références, fabriques, contrats et enregistrements Scheduler B de Relay, Kiosk et Metro Opera. Ne pas les créer ni les instancier depuis le SDF. Leur capacité n'est disponible qu'après confirmation par le contexte cellulaire live.

**Acceptation :** les composants indépendants sont trouvés dans la composition réelle de Scheduler B, chacun derrière son proxy canonique, et les clients SDF peuvent les adresser sur leurs contrats véritables.

### Étape 1 — Fermer l'intake humain multi-tours et l'approbation explicite

Adapter les workflows GitHub existants pour accepter plusieurs révisions humaines du même projet, calculer le prochain cycle, préserver la filiation et produire les snapshots Copilot/GitExchange append-only. Ajouter la décision humaine explicite sur la révision courante en réutilisant `ResearchProjectSnapshot` et ses champs d'approbation. Vérifier l'acteur autorisé, la référence d'approbation, le digest et l'absence d'une révision plus récente.

**Acceptation :** un test intégré montre au moins deux tours de clarification, deux cycles append-only reliés au même projet, l'invalidation de l'approbation précédente après modification et une approbation finale liée au dernier digest. Aucun lancement n'a lieu pendant les tours intermédiaires.

### Étape 2 — Raccorder le LLM et la mémoire existants au SDF

Réutiliser `generate_with_llm()`, `LLMAccessCellClient`, `recall_specialist_memory_passages()` et les clients E5/Qdrant existants. Définir/valider le contrat de sortie structurée et les paramètres explicites requis par la règle 0302 : opt-in expérimental, délai, plafond d'appels et gestion d'une génération ambiguë. Le modèle reste `experimental` tant qu'il n'a pas été qualifié.

Le rappel E5 doit utiliser le rôle `query:`, les passages `passage:`, le profil personnel SDF et les objets SQL réhydratés. La présence d'un vecteur ou d'un score Qdrant n'est jamais une preuve.

**Acceptation :** le test montre l'appel cellulaire LLM depuis le composant SDF, le retour memfd vérifié, l'interprétation structurée validée et l'inclusion effective d'un souvenir SDF relu depuis PostgreSQL dans le contexte de raisonnement.

### Étape 3 — Raccorder le traitement de recherche existant dans le composant SDF

Compléter les méthodes du composant racine SDF pour fournir le port `SDFResearchGateway` avec les clients cellulaires existants. Ne créer aucune classe/composant/service Gateway séparé. Appeler la méthode `analyze()` existante depuis le traitement SDF déjà reçu par CELL_MESSAGE, avec le budget validé et les callbacks de checkpoint existants. Ne pas créer de boucle ou de tâche de fond.

Les cibles de `consult()` doivent être des composants réellement composés et joignables, avec contrats, corrélation, idempotence, autorisation et reçu vérifiables. Les catalogues ne sont pas des consultations. Les exécutants Love qui exigent admission/réservation restent exclus des consultations pré-admission.

**Acceptation :** une demande humaine approuvée produit un rapport SDF typé, des reçus réconciliables et des checkpoints persistés/relus par PostgreSQL. Un rejeu identique ne répète pas un effet acquitté. Si la cible ou le reçu n'est pas prouvable, le traitement reste bloqué.

### Étape 4 — Remettre le plan au Scheduler B existant

Réutiliser les candidats, plans, blueprints, garde-fou Pareto, `ResearchSpecialistPlanBinding`, `SchedulerHandlerCatalog`, projecteur de graphe et writer PostgreSQL déjà présents. Les mappings `task_type_ref → command_type + capability_ref + contract_version`, contrats I/O et profils de ressources doivent être exacts et résolus depuis le catalogue réel. Pas de valeur par défaut.

Le graphe initial est écrit par `PostgreSqlCellClient.put_initial_graph()` via le composant SQL existant puis relu exactement. Scheduler B reste seul autorisé à admettre et lancer. `handler_admission.enabled=false` ne change pas tant que les handlers réellement nécessaires et leurs politiques ne sont pas explicitement validés.

**Acceptation :** le graphe proposé est durable et relu exactement ; le Scheduler rend sa décision. Une ambiguïté ou un provider non prouvé bloque le lancement sans contournement.

### Étape 5 — Fermer le premier jet

Sur un même parcours, prouver :
1. le fil humain initial et ses tours successifs ;
2. les snapshots humains/CAS et leurs digests exacts ;
3. la filiation Copilot hint-only à chaque cycle ;
4. l'approbation humaine explicite du cycle final et de son digest ;
5. l'appel LLM existant avec sa qualification ;
6. l'utilisation réelle de la mémoire E5 personnelle et le rappel Qdrant → SQL ;
7. le traitement SDF existant avec reçus idempotents, checkpoints et readback ;
8. les blueprints sourcés, le candidat retenu et le graphe Scheduler B ;
9. la décision d'admission du Scheduler, distincte de l'approbation humaine ;
10. le rejeu sans doublon et l'observation du cycle de vie OpenRC.

## 6. Hors périmètre du premier jet

- Créer un deuxième moteur SDF, un service Gateway, un runtime LLM ou E5 supplémentaire.
- Ajouter des Scheduler, EventBus, Dispatcher, Registry, Worker, queue, manager, boucle ou transport parallèles.
- Instancier Relay, Kiosk ou Metro Opera dans SDF.
- Réécrire les clients E5/Qdrant/SQL, les codecs ou le watcher GitExchange.
- Déployer les neuf environnements de laboratoire ou une grande collection de logiciels.
- Construire la Bibliothèque maintenant.
- Contourner `handler_admission.enabled=false`, utiliser les composants Love comme consultations pré-admission ou considérer une capacité déclarée comme un provider disponible.

Le premier exécutable pilote, un laboratoire et son unique provider réel ne seront choisis qu'après la clôture du premier jet SDF et l'approbation d'un besoin concret. Le SDF identifiera le minimum nécessaire ; on n'intègre pas les logiciels « au cas où ».

## 7. Prochaine tranche de code

La prochaine tranche n'ajoute pas de moteur ni de Gateway. Elle adapte le cycle d'intake GitHub existant pour plusieurs tours humains et une approbation explicite, tout en réutilisant les snapshots, révisions, digests, parentages, workflows et composants déjà présents. En parallèle, la composition de Relay/Kiosk/Metro Opera doit être retrouvée et réconciliée avec Scheduler B avant tout appel.

Une fois ces deux frontières prouvées, le même composant SDF existant raccorde les clients LLM/E5 et les opérations du port de recherche, puis remet son plan au Scheduler B. Chaque étape reste observable, rejouable et bloquée en cas de preuve manquante.
