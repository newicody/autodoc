# Plan de finalisation d'un traitement scientifique complet — SDF 0307

## Statut et portée

- Révision : 31 décembre 2026.
- Dépôt : `newicody/autodoc`.
- Branche : `docs/unification-027x`.
- Base de l'état validé : HEAD `53bc671334b3b38dce69526a7c1f9e1ff4548443`.
- Référence métier : section « Go SDF » de `doc/ROADMAP.md` et règles 0297, 0300, 0302 et 0307.
- Objectif : terminer un traitement scientifique complet dans le modèle de composants existant, du dialogue humain et de l'interprétation LLM jusqu'au rapport scientifique, à la proposition de planification et à la décision Scheduler B. Les composants ou providers non développés reçoivent des implémentations minimales contractuelles permettant d'exercer le parcours avec des réponses complètes, partielles, vides ou indisponibles, sans simuler une capacité ou une preuve de production.

La validation de bout en bout doit distinguer le fonctionnement du traitement, la suffisance scientifique des informations reçues et l'autorisation réelle d'exécuter. Un scénario de test peut utiliser un fournisseur déterministe explicitement marqué `test_fixture` pour démontrer l'enchaînement ; ce résultat ne devient jamais une preuve scientifique de production ni un provider admissible. L'exécution réelle exige un provider réel, vérifié et admis par Scheduler B.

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
conforme. Il n'est pas utilisé par SDFResearchSpecialistComponent et ne doit
pas y être raccordé. Le premier appel LLM d'interprétation est maintenant
actif dans le composant SDF via les clients cellulaires existants. La suite du
travail consiste à refactoriser le moteur `SDFResearchSpecialist.analyze()`
pour supprimer cette dépendance historique et faire passer ses consultations
par les interfaces cellulaires communes. Le statut de réussite de la première
interprétation ne doit jamais être confondu avec l'achèvement de l'analyse
scientifique complète.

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

**Écart de composition à résoudre :** dans `build_autonomous_scheduler()`, `build_specialist_gare()` et `config/components.ini`, les références, fabriques et enregistrements de Relay, Kiosk et Metro Opera ne sont pas tous démontrés dans le parcours audité. Il faut d'abord retrouver les identités, contrats et décisions de composition déjà prévus. Si un composant est réellement absent ou incomplet, définir son plus petit composant standard indépendant et son contrat cellulaire utile, puis le composer sous Scheduler B avec son propre `ComponentProxy`. Ne pas inventer une capacité métier, une preuve ou une disponibilité. Le composant minimal doit pouvoir déclarer explicitement `not_implemented`, `unavailable`, `empty`, `partial` ou `complete` selon ce qu'il sait réellement fournir. Aucun appel métier ne sera activé avant vérification de son identité, de son contrat et de son contexte live.

La Bibliothèque reste un composant standard indépendant, hors des laboratoires ; son développement est différé comme le prévoit la roadmap.

## 3. État de départ constaté dans les sources

### Déjà présent

| Surface | État vérifié |
|---|---|
| Scheduler B et Gare | Composition canonique existante ; composants enregistrés derrière leurs proxies. |
| Composant racine SDF | Présent, cellulaire, avec découverte des catalogues, mémoire et clients LLM/E5/Qdrant. |
| Intake Git Exchange | Validation du contexte, de la filiation Issue, du corps humain, des digests et de la provenance Copilot. |
| Invocation SDF | Identité immuable, persistance SQL/CAS, statut append-only et readback. |
| E5 personnel | Provisionnement, embedding du passage `problems` et rappel initial via E5/Qdrant, avec réhydratation des contenus faisant autorité depuis PostgreSQL. L'extension aux autres profils mémoire reste à traiter selon les besoins du raisonnement. |
| Qdrant | Projection et rappel cellulaire ; contenu réhydraté et validé par PostgreSQL. |
| Inventaire | Les neuf catalogues de laboratoires sont lus par CELL_MESSAGE ; ils restent descriptifs. |
| Blueprints | Le SDF construit déjà des blueprints pré-admission et conserve explicitement les bloqueurs. |
| Recherche SDF | Classe métier `SDFResearchSpecialist`, méthode `analyze()`, contrats, codecs, Pareto, reçus et checkpoint/reprise présents ; le raccordement complet de `analyze()` au composant SDF et à ses services cellulaires reste à finaliser. |
| Planification Scheduler B | Garde-fou Pareto, projecteur, bindings, catalogue de handlers et écriture/readback du graphe par le composant PostgreSQL existants. Scheduler B est déjà le runtime et le transport communs pendant toutes les étapes ; le raccord du résultat scientifique aux décisions de graphe/admission reste à finaliser. |
| LLM | Première interprétation effectivement appelée depuis le composant SDF via `LLMAccessCellClient`, avec contrat JSON strict, intention et résultat persistés puis relus. Le modèle Qwen3 reste `experimental`. |
| État de proposition de projet | `ResearchProjectSnapshot` conserve `proposed/approved/rejected` pour compatibilité et traçabilité ; `proposed` ne bloque pas le déclenchement automatique de l’analyse initiale SDF. |

### Limites réellement constatées

1. L'intake vérifié déclenche maintenant automatiquement la première interprétation LLM. Cette opération est persistée et relue ; son succès signifie seulement que l'interprétation initiale est disponible, pas que `SDFResearchSpecialist.analyze()` a terminé.
2. Le modèle Qwen3 reste expérimental et sa révision locale n'est pas épinglée. Les garde-fous de la règle 0302 restent obligatoires ; l'utilisation du modèle ne le qualifie pas.
3. Le profil personnel `problems` est le premier profil réellement exploité. Les autres profils mémoire ne doivent être activés qu'avec des sources métier, contenus et règles de projection vérifiés.
4. Aucun destinataire de consultation pré-admission ne doit être inféré depuis les neuf catalogues. Les composants Love exécutants qui exigent admission et réservation Scheduler ne sont pas des cibles de consultation pré-admission.
5. L'algorithme historique conserve encore SDFResearchGateway, protocole désormais interdit. Il doit être supprimé du moteur et remplacé par les échanges cellulaires des composants indépendants.
6. Les blueprints peuvent être décrits pré-admission, mais les mappings Handler/capability/version/contrats I/O, profils de ressources et providers de visite restent à vérifier avant toute proposition exécutable. Ne pas supprimer ces bloqueurs artificiellement.
7. Le catalogue Scheduler contient les dix handlers du pipeline GitHub Research Love. Ils ne sont pas des handlers SDF génériques. Ne pas ajouter un onzième handler à l'invariant Love ni réutiliser un handler incompatible.
8. `handler_admission.enabled=false` reste actif tant que les handlers réellement nécessaires et leurs politiques ne sont pas explicitement validés. Aucun timeout, budget, retry, coût ou profil de ressources n'est inventé.
9. L'intake `PoubelleIntakeProcessor.accept_orientation()` conserve des schémas SQL/CAS historiques `github-research-intake` et des références de tâche Love pour compatibilité. Ces noms de payload ne font pas de Poubelle un composant Love.
10. Relay, Kiosk et Metro Opera ainsi que d'autres services requis doivent être retrouvés ou dotés de composants minimaux contractuels. Une absence d'implémentation ne doit jamais être transformée en résultat métier positif.
11. LocalProcess reste un service GitHub allowlisté, pas un exécuteur général de commandes ou de logiciels.
12. Le parcours GitHub est encore essentiellement à un tour ; l'enchaînement de plusieurs Issues humaines de continuation et cycles append-only reste à fermer.

Les validations locales communiquées par l'utilisateur au commit `53bc671334b3b38dce69526a7c1f9e1ff4548443` couvrent Ruff et 89 tests ciblés, dont l'intake, l'invocation automatique, la première interprétation LLM SDF, sa persistance/readback, E5/Qdrant, les échanges cellulaires et les règles pré-admission. Elles ne prouvent pas encore le traitement complet par `SDFResearchSpecialist.analyze()`, les consultations scientifiques réelles, le dialogue humain multi-tours, le rapport final, ni une admission/exécution de bout en bout.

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

## 5. Ordre de finalisation du traitement complet

Le Scheduler B n'est pas une étape située après le SDF : il compose et transporte déjà tout le traitement. Les étapes ci-dessous décrivent les capacités métier à finaliser dans ce runtime commun et le moment où les résultats deviennent exploitables pour ses décisions de planification.

### Étape 0 — Fermer l'inventaire et les composants cellulaires minimaux

Retrouver les identités, fabriques, contrats et enregistrements Scheduler B déjà décidés pour Relay, Kiosk, Metro Opera et les autres composants nécessaires. Lorsqu'un composant ou une opération n'existe pas encore, implémenter son plus petit contrat standard dans un composant indépendant, avec son propre `ComponentProxy`, son contexte et son échange `CELL_MESSAGE`. Ne pas créer de runtime, registre, bus ou transport parallèle.

Toute réponse de composant doit distinguer explicitement les états suivants :

- `complete` : réponse conforme au contrat, suffisante pour l'opération demandée et liée à ses sources/provenances ; cela ne prouve pas automatiquement sa justesse scientifique ni sa disponibilité pour exécution ;
- `partial` : réponse conforme mais incomplète, avec champs manquants, limites et incertitudes explicités ;
- `empty` : réponse conforme indiquant qu'aucun résultat n'a été trouvé ; ce n'est pas une erreur et ce n'est jamais une preuve d'absence universelle ;
- `unavailable` : composant ou provider absent, arrêté, non joignable ou dépendance non disponible, avec cause et possibilité de reprise lorsqu'elles sont connues ;
- `not_implemented` : identité/composant connu mais opération non développée ou non prise en charge ; ne pas maquiller cet état en réponse vide ou complète ;
- `invalid` : schéma, identité, corrélation, provenance ou readback incohérent ; rejeter la réponse et échouer fermé.

Le contrat commun doit au minimum préserver l'identité du composant et de l'opération, le schéma/version, la corrélation, le statut, les références/digests des sources, les données ou `DataHandle` retournés, les limites et l'erreur éventuelle. Les contrats métier ajoutent leurs champs propres.

Le SDF poursuit en mode dégradé lorsque l'information manquante est facultative et que ses conclusions restent justifiables. Il signale les lacunes dans le rapport. Si une information est nécessaire pour soutenir une conclusion, une consultation ou une étape, il conserve une conclusion indéterminée/bloquée au lieu de l'inventer. Un résultat `test_fixture` peut valider l'enchaînement technique mais reste explicitement non productif et ne peut fournir une preuve réelle ni un provider admissible.

**Acceptation :** chaque composant requis répond par un contrat réel ou expose clairement `unavailable`/`not_implemented`. Un test couvre chacune des réponses `complete`, `partial`, `empty`, `unavailable`, `not_implemented` et `invalid` ; aucun appel direct Python entre composants n'est utilisé.

### Étape 1 — Fermer le dialogue humain multi-tours

Adapter les workflows GitHub existants pour accepter plusieurs révisions humaines du même projet, calculer le prochain cycle, préserver la filiation et produire les snapshots Copilot/GitExchange append-only. Une orientation Copilot v2 vérifiée déclenche automatiquement, après readback de l'intake accepté, la persistance/readback de l'invocation et le handoff CELL_MESSAGE au SDF. Aucune approbation humaine supplémentaire n'est requise.

**Acceptation :** un test intégré montre au moins deux tours de clarification et deux cycles append-only reliés au même projet ; chaque orientation vérifiée déclenche une invocation SDF déterministe liée au digest humain exact.

### Étape 2 — Première interprétation LLM et mémoire personnelle

Cette étape est déjà implémentée dans la première tranche et validée localement avec les tests ciblés. Conserver `generate_with_llm()`, `LLMAccessCellClient`, `recall_specialist_memory_passages()` et les clients E5/Qdrant existants. La sortie JSON stricte, l'intention d'appel, le résultat, la qualification, les digests et les readbacks restent des prérequis. Le modèle Qwen3 reste `experimental` tant qu'il n'est pas qualifié.

Le rappel utilise le rôle `query:`, les passages `passage:`, le profil personnel SDF et les contenus réhydratés depuis PostgreSQL. Une absence ou panne facultative est tracée sans empêcher l'interprétation initiale ; la présence d'un vecteur ou d'un score Qdrant n'est jamais une preuve.

**Acceptation déjà couverte :** appel cellulaire LLM, retour memfd vérifié, interprétation structurée, intention/résultat persistés et relus, rappel mémoire borné et provenance conservée. La validation locale rapportée au commit `53bc671334b3b38dce69526a7c1f9e1ff4548443` couvre 89 tests ciblés et Ruff.

### Étape 3 — Confrontation et investigation scientifique SDF

Refactoriser l'algorithme historique pour supprimer SDFResearchGateway, puis intégrer `SDFResearchSpecialist.analyze()` dans le composant SDF standard avec ses clients cellulaires existants. Le SDF prend la première interprétation LLM comme proposition à confronter à ses connaissances, à sa mémoire, aux preuves et aux capacités effectivement observées. Il peut la compléter, la contredire ou la laisser indéterminée ; il ne la reprend jamais comme autorité.

Réaliser les consultations de composants réellement composés et joignables, avec contrats, corrélation, autorisation, idempotence et reçus vérifiables. Utiliser les réponses minimales définies à l'étape 0 : une réponse vide ou partielle est un résultat métier exploitable si la dépendance est facultative ; une cible obligatoire absente ou une réponse invalide bloque la conclusion concernée. Les catalogues restent des lectures de contexte, pas des consultations. Les exécutants Love qui exigent admission/réservation Scheduler restent exclus des consultations pré-admission.

**Acceptation :** une demande vérifiée produit un rapport SDF typé et argumenté, avec hypothèses, évaluations, preuves, limites, consultations, reçus réconciliables et checkpoints persistés/relus par PostgreSQL. Le rapport indique explicitement les services non développés, vides ou partiels. Un rejeu identique ne répète pas un effet acquitté.

### Étape 4 — Faire évoluer la proposition avec les décisions de planification Scheduler B

Dans le même Scheduler B, réutiliser les candidats, plans, blueprints, garde-fou Pareto, `ResearchSpecialistPlanBinding`, `SchedulerHandlerCatalog`, projecteur de graphe et writer PostgreSQL déjà présents. Relier chaque plan à son laboratoire, à ses capacités, à ses contrats I/O et à ses dépendances. Les mappings `task_type_ref → command_type + capability_ref + contract_version` et les profils de ressources doivent être exacts et résolus depuis le catalogue réel ; aucune valeur par défaut n'est permise.

Le graphe initial proposé est écrit par `PostgreSqlCellClient.put_initial_graph()` via le composant SQL existant puis relu exactement. Scheduler B rend sa décision selon ses politiques et capacités propres. `handler_admission.enabled=false` reste inchangé tant que les handlers réellement nécessaires et leurs politiques ne sont pas explicitement validés. Un provider `test_fixture`, déclaré, incomplet ou indisponible ne peut pas justifier une admission ou une exécution réelle.

**Acceptation :** le rapport et les plans sont reliés au graphe durable relu ; Scheduler B prend une décision traçable (admission, refus ou report) et aucune ambiguïté ni capacité non prouvée ne permet de contourner ses règles.

### Étape 5 — Fermer le premier jet

Sur le même runtime Scheduler B, prouver plusieurs variantes du parcours complet :
1. un fil humain multi-tours avec snapshots/CAS, digests et orientations Copilot hint-only ;
2. l'invocation SDF déterministe et son readback pour chaque orientation vérifiée, sans approbation humaine ;
3. l'appel LLM cellulaire qualifié par son statut réel, sans confondre usage et qualification du modèle ;
4. l'utilisation de la mémoire personnelle E5 et le rappel Qdrant → SQL avec provenance ;
5. une variante suffisante produisant une interprétation, un rapport SDF, des plans et un graphe proposé relus ;
6. une variante dégradée avec réponses `partial` et `empty`, qui produit un rapport limité mais honnête lorsque les dépendances sont facultatives ;
7. une variante `unavailable`/`not_implemented` sur une dépendance obligatoire, qui se bloque explicitement sans fabriquer de réponse ;
8. une variante invalide (identité, corrélation, digest, schéma ou preuve incohérents), rejetée fermement ;
9. la décision Scheduler B de poursuivre, différer ou refuser selon les capacités réellement vérifiées ;
10. le rejeu sans doublon, les checkpoints et l'observation du cycle de vie OpenRC.

Le scénario suffisant peut utiliser un fournisseur déterministe de test pour démontrer les interfaces et la continuité ; les sorties portent alors une provenance `test_fixture` et ne sont ni publiées comme preuves scientifiques de production ni admises comme ressources exécutables. Une démonstration d'exécution réelle exige au moins un provider opérationnel indépendant, vérifié et admis par Scheduler B.

## 6. Hors périmètre du premier jet

- Créer un deuxième moteur SDF, un port Gateway propre au SDF, un service ou un runtime LLM/E5 supplémentaire.
- Ajouter des Scheduler, EventBus, Dispatcher, Registry, Worker, queue, manager, boucle ou transport parallèles.
- Instancier Relay, Kiosk ou Metro Opera dans SDF.
- Réécrire les clients E5/Qdrant/SQL, les codecs ou le watcher GitExchange.
- Déployer les neuf environnements de laboratoire ou une grande collection de logiciels.
- Construire la Bibliothèque maintenant.
- Contourner `handler_admission.enabled=false`, utiliser les composants Love comme consultations pré-admission ou considérer une capacité déclarée comme un provider disponible.

Le premier laboratoire et son provider réel seront choisis à partir d'un besoin concret identifié par le SDF. Avant cela, les composants non développés reçoivent des implémentations minimales permettant de tester leurs contrats et les états de réponse. On n'intègre pas de logiciels « au cas où » et on ne transforme jamais un composant de test en provider de production.

## 7. Prochaine tranche de code

La prochaine tranche finalise le premier parcours scientifique dans Scheduler B :

1. auditer la composition réelle et retrouver les interfaces prévues de Relay, Kiosk, Metro Opera et des autres dépendances nécessaires ;
2. ajouter, là où elles manquent réellement, les plus petits composants cellulaires indépendants et leurs réponses contractuelles `complete`, `partial`, `empty`, `unavailable` ou `not_implemented` ;
3. raccorder la première interprétation LLM déjà validée au moteur `SDFResearchSpecialist.analyze()` dans le composant SDF existant, sans Gateway propre au SDF ;
4. intégrer les consultations réelles, les reçus idempotents, les checkpoints et la confrontation aux connaissances/mémoires/preuves du spécialiste ;
5. produire le rapport et les plans, puis relier leurs bindings et blueprints aux décisions de planification du Scheduler B existant ;
6. valider les parcours suffisant, dégradé, vide, indisponible et invalide, en séparant strictement les fixtures de test des capacités de production.

Chaque composant reste un composant standard sous son propre proxy Scheduler B. Le traitement doit rester observable, rejouable et capable d'aboutir à un résultat explicitement limité lorsque des services facultatifs manquent ; il doit se bloquer lorsque les informations obligatoires ou leurs preuves manquent. Aucune étape ne doit inventer une réponse, une capacité, une preuve, une admission ou une exécution.
