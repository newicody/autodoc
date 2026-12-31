# Plan de finalisation du premier jet SDF — 0307

## Statut et portée

- Révision : 31 décembre 2026.
- Dépôt : `newicody/autodoc`.
- Branche : `docs/unification-027x`.
- Base de validation locale rapportée : HEAD `53bc671334b3b38dce69526a7c1f9e1ff4548443` (Ruff OK, 89 tests ciblés).
- La refactorisation courante du moteur `SDFResearchSpecialist` reste à valider localement.
- Référence métier : section « Go SDF » de `doc/ROADMAP.md` du 22 décembre 2026.
- Objectif : achever le premier parcours SDF utile, avec les composants et logiciels déjà présents, sans multiplier les runtimes ni préparer à l'avance tout l'écosystème logiciel.

Ce document confirme que le SDF est un composant standard MissiPy. Il ne doit posséder ni passerelle, ni port Gateway interne, ni boucle d'exécution particulière. Les formulations Gateway antérieures sont supersédées par la règle 0297, point 117.

## 1. Architecture à préserver impérativement

### Un seul runtime SDF, possédé par Scheduler B

Le runtime SDF est le composant racine existant `component:sdf-research-specialist`, construit par la fabrique Scheduler parmi les composants indépendants et enregistré par Scheduler B derrière son `ComponentProxy`. Le bundle historique `SpecialistGare` ne représente pas le laboratoire Gare ; le véritable `GareLaboratoryComponent` est configuré et enregistré séparément depuis `components.ini`.

- Scheduler B compose, initialise, ordonnance et arrête les composants. Il reste l'unique propriétaire du cycle de vie.
- Le composant SDF déjà enregistré traite les demandes qui lui sont adressées. On ne crée pas une seconde instance runtime du SDF, un nouveau moteur de service, un worker, un gestionnaire, une boucle, un thread ou un Scheduler.
- `SDFResearchSpecialist` dans `src/experts/sdf_research_specialist.py` est une classe métier pure déjà présente. Son `analyze()` est une méthode de traitement, pas un composant, un processus ou une boucle d'orchestration. Son raccord éventuel se fait dans le composant SDF existant et dans le traitement cellulaire déjà géré par Scheduler B.
- Les objets de recherche, candidats, plans, budgets, résultats et checkpoints restent dans le graphe de travail vivant du traitement. Seules les preuves durables nécessaires à la reprise et à la validation sont persistées.

Aucune modification opportuniste de `Scheduler.run()` n'est requise. Aucun `asyncio.run()`, `create_task()`, thread ou event loop supplémentaire ne doit être ajouté pour faire tourner SDF.

### Aucun Gateway propre au SDF

Le SDF ne possède aucun protocole, port ou adaptateur Gateway, même interne à
un moteur métier. Le composant SDF est un Component standard : il réalise le
traitement scientifique dans son propre contexte et utilise
ComponentCellAccess, les clients cellulaires LLM/E5/Qdrant/PostgreSQL déjà
existants et les contrats des composants indépendants.

Le protocole SDFResearchGateway présent dans
src/experts/sdf_research_specialist.py est une dépendance héritée et non
conforme. Il n'est pas utilisé par SDFResearchSpecialistComponent à l'état
audité et ne doit pas y être raccordé. L'algorithme devra être refactorisé
pour supprimer cette dépendance et faire passer les échanges par les
interfaces cellulaires communes. D'ici là, le statut correct est
sdf_analysis_not_connected ; aucun parcours SDF de production n'est
déclaré fonctionnel.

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
| E5 personnel | Provisionnement, embedding du passage `problems` et rappel initial via E5/Qdrant ; contenus réhydratés depuis PostgreSQL. |
| Qdrant | Projection et rappel cellulaire ; contenu réhydraté et validé par PostgreSQL. |
| Inventaire | Les neuf catalogues de laboratoires sont lus par CELL_MESSAGE ; ils restent descriptifs. |
| Blueprints | Le SDF construit déjà des blueprints pré-admission et conserve explicitement les bloqueurs. |
| Recherche SDF | Classe métier `SDFResearchSpecialist`, méthode `analyze()`, contrats, codecs, Pareto, reçus et checkpoint/reprise présents ; persistance durable des résultats d'opérations ajoutée mais pas encore raccordée au moteur. |
| Projection Scheduler | Garde-fou Pareto, projecteur, bindings et écriture/readback de graphe par le composant PostgreSQL existants. |
| LLM | Première interprétation effectivement appelée depuis le composant SDF via `LLMAccessCellClient`, avec contrat JSON strict, intention/résultat persistés et relus. Qwen3 reste expérimental. |
| État de proposition de projet | `ResearchProjectSnapshot` conserve `proposed/approved/rejected` pour compatibilité et traçabilité ; `proposed` ne bloque pas le déclenchement automatique de l’analyse initiale SDF. |

### Limites réellement constatées

1. Le composant SDF vérifie l'intake, reconstruit le candidat racine, prépare la mémoire, découvre les catalogues et blueprints, puis exécute la première interprétation LLM pré-admission. Cette réussite ne signifie pas que `SDFResearchSpecialist.analyze()` a terminé.
2. Le modèle Qwen3 reste expérimental et sa révision locale n'est pas épinglée. Les garde-fous de la règle 0302 restent obligatoires.
3. Le profil personnel `problems` est le premier profil réellement exploité ; le rappel initial est réhydraté depuis PostgreSQL. Les autres profils ne sont pas encore raccordés au raisonnement scientifique complet.
4. Aucun destinataire de consultation pré-admission ne doit être inféré depuis les neuf catalogues. Les deux composants Love exécutants exigent admission et réservation Scheduler ; ils ne sont pas des cibles de consultation pré-admission.
5. Le protocole `SDFResearchGateway` a été retiré du moteur pur. Celui-ci reçoit désormais des fonctions d'opération ; le composant SDF doit encore fournir ces opérations au moyen de son `ComponentCellAccess` et des composants réellement disponibles. Une première persistance des résultats cellulaires via les objets/révisions PostgreSQL et leur readback exact existe désormais dans `sdf_search_operation_persistence_0308.py`, mais elle n'est pas encore utilisée par le moteur.
6. Les blueprints restent bloqués par le mapping Handler/capability/version/contrats I/O, les profils de ressources et l'absence de provider de visite prouvé. Ne pas supprimer ces bloqueurs artificiellement.
7. Le catalogue Scheduler contient les dix handlers du pipeline GitHub Research Love. Ils ne sont pas des handlers SDF génériques. Ne pas ajouter un onzième handler à l'invariant Love et ne pas réutiliser un handler incompatible.
8. `handler_admission.enabled=false` reste actif. Aucun timeout, budget, retry, coût ou profil de ressources n'est inventé.
9. L'intake `PoubelleIntakeProcessor.accept_orientation()` conserve actuellement les schémas SQL/CAS historiques `github-research-intake` et les références de tâche Love pour compatibilité. Ces noms de payload ne font pas de Poubelle un composant Love : Poubelle est le composant standard propriétaire de l'intake GitHub, et le SDF reste le consommateur scientifique distinct.
10. LocalProcess reste un service GitHub allowlisté, pas un exécuteur général de commandes ou de logiciels.

Les validations locales communiquées par l'utilisateur au commit `53bc671334b3b38dce69526a7c1f9e1ff4548443` couvrent Ruff et 89 tests ciblés, dont l'intake, l'invocation automatique, la première interprétation LLM, sa persistance/readback et les échanges cellulaires. Elles ne prouvent pas encore le traitement complet par `SDFResearchSpecialist.analyze()`, les consultations scientifiques réelles, le dialogue humain multi-tours ni une admission/exécution de bout en bout. La refactorisation du moteur publiée après cette validation reste à vérifier localement.

## 4. Intake humain itératif et déclenchement automatique de l'analyse SDF

Le flux runtime reste réparti entre trois composants indépendants : GitExchange surveille les artefacts et transmet un candidat vérifié au SDF par CELL_MESSAGE ; le SDF décide de déclencher l'intake et envoie ses références et paramètres à Poubelle ; Poubelle possède les opérations GitHub REST/GraphQL, la filiation Issue, la collecte, la persistance et le readback de l'intake. Après le readback de l'intake et de l'invocation durable, Poubelle envoie au SDF la commande cellulaire corrélée qui lance l'analyse scientifique initiale. Aucune approbation humaine explicite ne précède cette analyse.

Le parcours GitHub reste essentiellement à un tour : issues.opened produit le cadrage initial, GitExchange crée une Issue de réponse et publie server_context, puis Copilot produit une orientation. Le workflow autodoc-controlled-research.yml ne traite que issues.opened et fixe le cycle à 1. Le workflow autodoc-copilot-orientation.yml traite un server_context à la fois. Le workflow autodoc-copilot-refinement.yml restant dans le dépôt est l'ancien chemin v1 server-response.json → copilot-refined.json, pas une boucle v2 actuelle. Aucun traitement des commentaires humains de réponse n'a été retrouvé dans l'intake actif.

Il faut permettre plusieurs allers-retours humains/Copilot en réutilisant Git Exchange et les contrats de projet existants. Chaque nouvelle demande humaine continue le même projet par une nouvelle Issue enfant et un nouveau cycle ; l'orientation Copilot vérifiée déclenche ensuite l'analyse initiale SDF de ce cycle. Les révisions sont append-only et ne remplacent jamais le texte humain faisant autorité.

### Modèle métier

1. Une Issue humaine initiale fixe la racine du projet et le premier texte faisant autorité.
2. Git Exchange et Copilot produisent le contexte et l'orientation non autoritaire ; MissiPy fournit une Issue de réponse liée à la racine.
3. L'humain peut répondre, corriger, ajouter des contraintes ou reformuler. Chaque tour est une nouvelle révision humaine identifiable, horodatée, digestée et liée à la révision précédente. Aucun contenu précédent n'est écrasé.
4. Copilot peut reprendre cette nouvelle version et proposer une orientation révisée. Cette orientation reste consultative et n'est jamais l'autorité.
5. MissiPy retourne une nouvelle réponse liée au même projet/racine. Le processus peut se répéter autant de fois que nécessaire, chaque cycle étant corrélé et idempotent.
6. Après validation de l'orientation, de la filiation GitHub, de l'Issue humaine et de l'intake par Poubelle, l'invocation SDF est créée et l'analyse initiale démarre automatiquement. Aucun bouton, champ ou reçu d'approbation humaine n'est requis.
7. Une nouvelle Issue humaine produit un nouveau cycle, un nouvel intake et une nouvelle invocation déterministe. Une invocation antérieure ne s'étend pas au contenu modifié ; aucune révision ou analyse précédente n'est écrasée.
8. L'analyse SDF reste pré-admission. Scheduler B décide indépendamment, selon ses propres politiques et capacités, si une proposition scientifique peut devenir un graphe admis puis être exécutée.

### Réutilisation des mécanismes déjà présents

- Garder les Issues racine/source/résultat distinctes et la résolution de parentage GitHub par GitHubIssueProjectGraphQLLineageResolver.
- Réutiliser cycle_ordinal, parent_revision_ref, _find_parent_revision() et les snapshots de projet append-only. Chaque cycle doit référencer la révision SQL précédente du même project_ref.
- Réutiliser le snapshot d'Issue humaine, request_artifact_ref, request_revision_timestamp, SHA-256, CAS/DataHandle/memfd et load_github_research_love_intake_cellular().
- Réutiliser les artefacts Git v2, leurs chemins root-scoped, les digests, les références de prédécesseur et le watcher Git Exchange existant.
- Conserver ResearchProjectSnapshot.approval_state et ses valeurs historiques pour compatibilité. proposed signifie que le projet est une proposition durable ; cette valeur n'attend pas une décision humaine et ne bloque pas l'invocation SDF. Aucun approval_ref ni approval_actor_ref n'est exigé pour l'analyse initiale.
- Réutiliser l'Issue de réponse serveur et les publishers GitHub déjà possédés par Git Exchange. Les réponses et plans doivent être associés au bon cycle et au digest de la demande à laquelle ils répondent.
- Étendre les workflows et scripts existants dans templates/github/projects-repository/ et leur déploiement dans newicody/projects. Aucun nouveau service, poller, worker, bot autonome ou bus n'est nécessaire.

### Mécanisme de réponse retenu pour le premier jet

Chaque réponse humaine qui fait évoluer la demande est une nouvelle Issue de continuation, liée par une véritable relation GitHub parent/enfant à l'Issue de réponse MissiPy du tour précédent. Toutes les Issues de cette conversation conservent la même Issue racine. Cela reprend le modèle Issue-first déjà existant : l'Issue de réponse serveur est déjà une enfant directe de la racine ; la nouvelle demande humaine devient une descendante de cette réponse.

Le formulaire research.yml reste le formulaire d'entrée. Son champ texte result_parent_ref ne prouve pas une relation de parentage : l'Issue doit réellement être rattachée comme sous-Issue dans GitHub. GitHubIssueProjectGraphQLLineageResolver vérifie ensuite cette relation native, le dépôt, la racine et toute la chaîne des parents. Une Issue sans parentage vérifiable ne poursuit pas le cycle.

Pour chaque tour :
1. le nouvel événement GitHub issues.opened est traité par le workflow contrôlé déjà déployé ;
2. le workflow résout l'Issue source, sa racine et le dernier cycle du projet, puis choisit le cycle suivant de manière monotone et corrélée ;
3. Copilot reçoit la demande humaine courante et le contexte serveur du cycle ; son orientation reste proposal_only, non fiable et non autoritaire ;
4. GitExchange vérifie les artefacts d'échange et transmet le candidat au SDF ; le SDF déclenche Poubelle, qui vérifie la parenté réelle et persiste le snapshot de cette nouvelle demande ainsi que sa révision enfant du dernier cycle ;
5. après readback vérifié de l'intake, Poubelle persiste et relit l'invocation SDF, puis envoie la commande CELL_MESSAGE corrélée au SDF ;
6. MissiPy publie/réutilise l'Issue de réponse du nouveau cycle ; l'humain peut créer une nouvelle Issue enfant pour répondre, préciser ou corriger ;
7. le processus recommence sans écraser les Issues, artefacts ou révisions antérieurs.

Le cycle suivant doit être calculé à partir de l'historique du projet, pas fixé à 1. L'artefact initial, le server_context, l'orientation et le snapshot SQL doivent porter le même cycle_ordinal. Le parent_revision_ref de la révision SQL doit être exactement celui du cycle précédent. Si l'allocation du cycle ou le parent SQL n'est pas unique, le traitement échoue fermé. Le workflow existant et le watcher Git Exchange sont étendus ; aucun poller supplémentaire n'est ajouté.

Les commentaires libres peuvent rester des échanges humains visibles, mais ne deviennent pas une demande faisant autorité dans le premier jet. Ils ne sont ni concaténés au corps source ni transmis à Copilot comme une instruction certifiée. Pour modifier la demande, l'humain ouvre une Issue de continuation avec son propre corps, auteur, horodatage, artefact et digest. Cette règle évite d'ajouter un second format d'entrée et une nouvelle autorité de commentaires.

### Déclenchement automatique et autorité des données

L'Issue humaine relue, son auteur, son corps et son digest restent l'autorité du besoin. L'orientation Copilot est une information consultative : elle peut être suivie, complétée ou contredite par le SDF, mais n'est jamais une autorisation ni une source d'objectif faisant autorité.

Dès que Poubelle a vérifié la filiation native GitHub, relu l'Issue humaine exacte, persisté l'intake accepté et confirmé son readback, elle crée une SDFIntakeInvocationRequest déterministe liée à la révision exacte de l'intake et au digest humain. Poubelle persiste/readback cette invocation puis l'adresse au SDF par CELL_MESSAGE. approval_state=proposed demeure la valeur de proposition du snapshot ; elle n'est pas consultée comme une barrière. Aucun acteur humain, formulaire, commentaire ou déplacement ProjectV2 ne doit être interprété comme une approbation préalable.

Une modification du texte humain, du cycle, de l'intake ou de l'orientation produit de nouvelles références et une nouvelle invocation déterministe. Les invocations précédentes restent immuables et ne s'appliquent pas au nouveau contenu. Les doublons exacts sont idempotents.

ProjectV2 reste une projection de suivi uniquement. Ses colonnes ne déclenchent ni n'autorisent l'analyse, l'admission ou l'exécution. La commande SDF permet uniquement l'analyse pré-admission ; Scheduler B applique ensuite ses propres politiques de handlers, capacités, budgets, réservations, admission et lancement, sans qu'une approbation humaine de l'analyse soit requise.

### Séparation entre dialogue, analyse et lancement

- Les cycles de clarification conservent les propositions, les inconnues, les questions et les réponses dans les révisions existantes. Après intake vérifié d'une orientation Copilot v2, ils créent une invocation SDF et lancent l'analyse initiale, mais aucun graphe exécutable.
- PoubelleIntakeProcessor.accept_orientation() conserve le snapshot proposed et le reçu d'intake ; après readback exact de l'intake accepté, il persiste l'invocation enfant et retourne la commande destinée au handoff cellulaire Poubelle → SDF.
- SDF vérifie l'invocation durable, l'Issue humaine et son digest, le work package et la provenance consultative Copilot, puis effectue l'analyse pré-admission. Aucun approval_state=approved, approval_ref ou approval_actor_ref n'est exigé.
- Le résultat SDF et son plan restent une proposition soumise aux contrôles de Scheduler B. Aucun graphe exécutable, réservation ou lancement ne précède la décision d'admission du Scheduler. Scheduler B peut refuser ou différer une proposition selon ses politiques propres.
- Une orientation Copilot révisée ne remplace jamais la demande humaine. Si l'humain adopte une reformulation, il crée une nouvelle Issue de continuation distincte ; le contenu humain demeure ainsi l'autorité.
- Le statut ProjectV2 est une projection de suivi uniquement ; il ne remplace ni la provenance humaine, ni l'autorité Scheduler.

## 5. Ordre de finalisation corrigé

### Étape 0 — Vérifier la composition des composants déjà décidés

Vérifier et réconcilier les vraies références, fabriques, contrats et enregistrements Scheduler B de Relay, Kiosk et Metro Opera. Ne pas les créer ni les instancier depuis le SDF. Leur capacité n'est disponible qu'après confirmation par le contexte cellulaire live.

**Acceptation :** Relay, Kiosk et Metro Opera sont retrouvés sans supposer leurs fabriques manquantes ; SDF et Poubelle sont deux composants pairs enregistrés par Scheduler B, chacun derrière son propre `ComponentProxy`, et le flux GitExchange → SDF → Poubelle fonctionne sur les contrats cellulaires réels.

### Étape 1 — Fermer l'intake humain multi-tours et le déclenchement automatique SDF

Adapter les workflows GitHub existants pour accepter plusieurs révisions humaines du même projet, calculer le prochain cycle, préserver la filiation et produire les snapshots Copilot/GitExchange append-only. Garantir qu'une orientation Copilot v2 vérifiée provoque automatiquement, après readback de l'intake accepté, la persistance/readback de l'invocation et le handoff CELL_MESSAGE au SDF. Ne créer aucun formulaire, champ, reçu ou store d'approbation humaine.

**Acceptation :** un test intégré montre au moins deux tours de clarification et deux cycles append-only reliés au même projet ; chaque orientation vérifiée déclenche une invocation SDF déterministe liée au digest humain exact. Aucun graphe ni lancement n'a lieu pendant la seule analyse pré-admission.

### Étape 2 — Première interprétation LLM et mémoire personnelle

Cette étape est déjà raccordée dans le composant SDF. Conserver `generate_with_llm()`, `LLMAccessCellClient`, `recall_specialist_memory_passages()` et les clients E5/Qdrant existants. Le résultat JSON strict, l'intention d'appel, le résultat, les digests et les readbacks sont conservés. Le modèle reste `experimental` tant qu'il n'est pas qualifié.

Le rappel utilise le rôle `query:`, les passages `passage:`, le profil personnel SDF et les contenus réhydratés depuis PostgreSQL. Une absence ou panne du rappel facultatif est tracée sans empêcher la première interprétation ; une similarité vectorielle n'est jamais une preuve.

**Acceptation déjà couverte :** appel cellulaire LLM, retour memfd vérifié, interprétation structurée, intention/résultat persistés et relus, rappel mémoire borné et provenance conservée.

### Étape 3 — Raccorder le traitement de recherche existant dans le composant SDF

Le protocole `SDFResearchGateway` a été retiré du moteur pur. Intégrer maintenant `SDFResearchSpecialist.analyze()` au composant SDF standard. Le composant fournit les opérations nécessaires directement depuis son `ComponentCellAccess`, en utilisant les clients et les composants cellulaires réels. Aucun port, protocole, objet Gateway ou adaptateur particulier ne doit être recréé. Le traitement utilise les budgets validés et les checkpoints PostgreSQL existants ; aucune boucle ou tâche de fond n'est ajoutée.

Les cibles de `consult()` doivent être des composants réellement composés et joignables, avec contrats, corrélation, idempotence, autorisation et reçu vérifiables. Les catalogues ne sont pas des consultations. Les exécutants Love qui exigent admission/réservation restent exclus des consultations pré-admission.

**Acceptation :** une demande issue d'un intake vérifié produit un rapport SDF typé, des reçus réconciliables et des checkpoints persistés/relus par PostgreSQL. Un rejeu identique ne répète pas un effet acquitté. Si la cible ou le reçu n'est pas prouvable, le traitement reste bloqué.

### Étape 4 — Raccorder les résultats scientifiques aux décisions de Scheduler B

Dans le même Scheduler B, réutiliser les candidats, plans, blueprints, garde-fou Pareto, `ResearchSpecialistPlanBinding`, `SchedulerHandlerCatalog`, projecteur de graphe et writer PostgreSQL déjà présents. Les mappings `task_type_ref → command_type + capability_ref + contract_version`, contrats I/O et profils de ressources doivent être exacts et résolus depuis le catalogue réel. Pas de valeur par défaut.

Le graphe initial est écrit par `PostgreSqlCellClient.put_initial_graph()` via le composant SQL existant puis relu exactement. Scheduler B reste seul autorisé à admettre et lancer. `handler_admission.enabled=false` ne change pas tant que les handlers réellement nécessaires et leurs politiques ne sont pas explicitement validés.

**Acceptation :** le graphe proposé est durable et relu exactement ; le Scheduler rend sa décision. Une ambiguïté ou un provider non prouvé bloque le lancement sans contournement.

### Étape 5 — Fermer le premier jet

Sur un même parcours, prouver :
1. le fil humain initial et ses tours successifs ;
2. les snapshots humains/CAS et leurs digests exacts ;
3. la filiation Copilot hint-only à chaque cycle ;
4. la création et le readback de l'invocation SDF pour chaque orientation vérifiée, sans approbation humaine ;
5. l'appel LLM existant avec sa qualification ;
6. l'utilisation réelle de la mémoire E5 personnelle et le rappel Qdrant → SQL ;
7. le traitement SDF existant avec reçus idempotents, checkpoints et readback ;
8. les blueprints sourcés, le candidat retenu et le graphe Scheduler B ;
9. la décision d'admission du Scheduler selon ses politiques et capacités propres ;
10. le rejeu sans doublon et l'observation du cycle de vie OpenRC.

## 6. Hors périmètre du premier jet

- Créer un deuxième moteur SDF, un port Gateway propre au SDF, un service ou un runtime LLM/E5 supplémentaire.
- Ajouter des Scheduler, EventBus, Dispatcher, Registry, Worker, queue, manager, boucle ou transport parallèles.
- Instancier Relay, Kiosk ou Metro Opera dans SDF.
- Réécrire les clients E5/Qdrant/SQL, les codecs ou le watcher GitExchange.
- Déployer les neuf environnements de laboratoire ou une grande collection de logiciels.
- Construire la Bibliothèque maintenant.
- Contourner `handler_admission.enabled=false`, utiliser les composants Love comme consultations pré-admission ou considérer une capacité déclarée comme un provider disponible.

Le premier exécutable pilote, un laboratoire et son unique provider réel ne seront choisis qu'après la clôture du premier jet SDF et la sélection d'un besoin concret. Le SDF identifiera le minimum nécessaire ; on n'intègre pas les logiciels « au cas où ».

## 7. Prochaine tranche de code

Une première brique est publiée : `sdf_search_operation_persistence_0308.py` enregistre chaque résultat typé dans un objet de contexte immuable, crée la révision-manifeste déterministe à partir de la clé SDF canonique, puis relit le bundle et revalide les codecs, digests, identités et compteurs. Elle réutilise le `PostgreSqlCellClient` et les opérations `context.object`/`context.revision` existants ; aucune table ni store dédié n'est ajouté. Ce reçu SDF prouve uniquement la persistance/readback de la réponse reçue. Si l'appel cellulaire a été exécuté mais que son résultat n'a pas été enregistré avant une interruption, la reprise reste bloquée et ne répète pas l'appel.

La suite raccorde les callbacks d'opération et `SDFResearchSpecialist.analyze()` au composant SDF existant. Elle adapte le candidat racine à la première interprétation LLM persistée et fournit l'évaluation/génération via les interfaces cellulaires réelles. La consultation reste absente tant qu'aucun destinataire réellement composé n'est disponible. Les checkpoints et le rapport restent dans PostgreSQL. L'activation exige des paramètres de recherche explicitement validés, dont les cinq plafonds du budget et le modèle/délai propres à cette phase ; aucune valeur n'est héritée de `initial_analysis` ni inventée.

Scheduler B reste le runtime commun pendant tout le traitement. Les résultats scientifiques deviennent progressivement exploitables par ses mécanismes de planification et ses décisions d'admission, sans créer un passage vers un second Scheduler ni contourner ses politiques.
