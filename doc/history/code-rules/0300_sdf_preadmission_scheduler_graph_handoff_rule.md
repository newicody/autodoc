# Règle 0300 — Handoff SDF pré-admission et construction du graphe Scheduler B

1. Le SDF est invoqué après le claim SQL d'une commande de recherche autorisée
   et avant que le cycle canonique ne relise son graphe pour promotion READY,
   admission ou exécution. Le point d'intégration identifié est
   `GitHubResearchLoveExternallyManagedRuntime.run_tick()`, entre
   `claim_or_resume_active()` et `cycle.run()`. Le claim ne vaut pas admission.

2. L'entrée SDF est construite depuis la commande Scheduler typée relue, son
   work package durable et son snapshot d'intake vérifié. Contrôler la
   concordance du `command_ref`, du `work_package_ref`, du
   `source_proposal_ref`, des références de contexte/évidence et de leurs
   digests. Une orientation Copilot ou un reçu `proposal_only` n'est jamais
   une commande ni une autorisation.

3. Le corps humain et les artefacts CAS sont relus par un composant enregistré
   utilisant son `ComponentCellAccess` et le `PostgreSqlCellClient` existant,
   avec `supports_artifact_streams=True`. Le client Scheduler JSON-only ne
   doit pas servir à transporter ou reconstituer le contenu CAS. La commande
   et les références passent par `CELL_MESSAGE` ; les contenus volumineux
   passent par `DataHandle`/memfd.

4. Le composant SDF conserve la propriété de son graphe de travail vivant.
   Il reçoit/injecte `SDFRunIdentity`, le dernier checkpoint relu, le writer
   PostgreSQL cellulaire et le gateway réellement composé. Il réutilise
   `get_latest_sdf_checkpoint()`, `put_sdf_checkpoint()` et les reçus
   idempotents existants ; aucune connexion, table, queue, worker SQL ou store
   parallèle n'est ajouté.

5. Le SDF retourne un rapport pré-admission, ses candidats typés, évaluations,
   consultations et preuves. Il ne crée ni tâche Scheduler, ni graphe durable,
   ni réservation, ni admission, ni exécution. Scheduler B reste seul
   propriétaire de ces décisions.

6. La sélection Pareto ne doit jamais prendre arbitrairement le premier
   candidat, trier des scores incompatibles, agréger des plans concurrents ou
   confondre une frontière Pareto avec une décision d'opérateur. Avant
   projection, appeler `require_unique_sdf_pareto_candidate()`. Tant que la
   frontière ne contient pas exactement un candidat vérifié et corrélé au work
   package relu, aucun graphe n'est créé. Une frontière multiple exige un
   contrat de sélection explicite, distinct du présent garde-fou.

7. Chaque `SpecialistTaskPlan` retenu est associé explicitement à son
   `laboratory_ref`. Chaque `task_type_ref` est associé explicitement à la
   capacité Scheduler, à la version de contrat et au provider réel. Les
   associations sont vérifiées contre le `SchedulerHandlerCatalog` actif,
   y compris les contrats entrée/sortie. Ne déduire aucune identité par
   suffixe ou convention de nommage ; une déclaration de laboratoire ou de
   provider ne prouve pas sa disponibilité/exécution.

8. Réutiliser `project_specialist_plans_to_scheduler_graph()` et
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

9. Le graphe initial doit être durable et relu exactement via l'opération
   cellulaire décrite au point 8 avant que `cycle.run()` puisse le charger et
   effectuer la continuation READY. READY n'est pas ADMITTED ; le lecteur READY
   et le commit transactionnel existants restent les seuls mécanismes de
   sélection, de réservation et de lancement.

10. En cas de claim incohérent, intake/CAS absent, digest divergent, checkpoint
    non réconcilié, gateway non disponible, résultat SDF mal formé, mapping
    handler/laboratoire ambigu, capability non cataloguée ou readback divergent,
    échouer fermé : ne pas créer de graphe et ne pas entrer dans l'admission.

11. Le SDF pré-admission n'est pas un onzième handler du bootstrap groupé
    invariant à dix handlers. Ne pas modifier cet invariant, créer un Scheduler
    secondaire ou contourner `handler_admission.enabled=false`. L'admission
    reste désactivée tant que les providers réels et politiques timeout/retry/
    ressources/budgets requis ne sont pas explicitement validés.

12. Les tests doivent couvrir le refus d'une frontière Pareto multiple, la
    corrélation exacte commande/work package/proposition, les associations
    explicites plans/laboratoires/capacités, la résolution au catalogue et les
    contrats entrée/sortie, le readback du graphe et l'absence de promotion/
    admission lors d'un refus. Les tests unitaires ne prouvent pas le raccord
    OpenRC, le gateway réel ou le provider laboratoire réel.
