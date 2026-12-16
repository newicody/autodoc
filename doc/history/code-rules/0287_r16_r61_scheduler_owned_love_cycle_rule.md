# Règle 0287 r16 r61 — cycle Love possédé par Scheduler B

1. Scheduler B construit par `build_autonomous_scheduler()` reste l'unique
   noyau. Aucun Scheduler, Dispatcher, EventBus, queue, Registry, worker ou
   boucle de polling métier supplémentaire n'est créé.
2. Le cycle Love utilise le `EventType.TICK` existant et l'horloge interne de
   Scheduler. Il ne détourne pas `SCHEDULER_ROUTE_REQUEST`, qui reste dédié
   aux demandes de transition de routes ControlFS déjà autorisées.
3. La composition installe le runtime Love comme handler du Dispatcher B sur
   `EventType.TICK`, avant le démarrage du Scheduler. Un handler TICK déjà
   enregistré constitue un conflit de composition et doit être refusé.
4. Scheduler n'émet le tick applicatif que lorsqu'un consommateur TICK est
   explicitement enregistré. Il crée l'événement corrélé, l'admet par
   `Scheduler.emit()`, puis le fait traiter par sa queue et son Dispatcher
   canoniques.
5. L'horloge attend la réponse corrélée du handler avant de produire un autre
   tick. Un cycle lent ne crée donc pas une accumulation de ticks périmés et
   aucun appel métier n'est réentrant.
6. Le runtime Love n'accepte comme déclencheur métier que l'événement de
   l'horloge Scheduler portant le schéma versionné dédié. Les autres événements
   TICK génériques ne sont pas interprétés comme des claims de recherche.
   Un tick corrélé déjà annulé par l'arrêt du Scheduler est ignoré, même s'il
   reste dans la queue après le traitement prioritaire de SHUTDOWN.
7. Le handler conserve le `SchedulerCanonicalBoundedCycle` existant et sa
   limite explicite d'étapes. L'admission et l'autorisation restent celles de
   Scheduler ; un tick, une commande GitHub, Copilot ou SDF ne vaut jamais
   autorisation d'exécution.
8. Le service OpenRC ne possède que le processus, le démarrage, l'arrêt et le
   cycle de vie des observateurs du runtime. Il ne poll pas PostgreSQL, ne
   réclame aucune commande et n'appelle pas `run_tick()` en boucle.
9. À l'arrêt, OpenRC demande `Scheduler.shutdown()` et rejoint
   `Scheduler.run()` avant d'arrêter les observateurs et de fermer les
   ressources possédées par la composition.
10. Le claim SQL, le chargement/commit de continuation et les transactions de
    lancement/clôture encore injectés directement ne sont pas considérés
    cellulaires par cette règle. Leur migration devra réutiliser le composant
    PostgreSQL, `PostgreSqlCellClient` et le worker SQL existants ; aucune
    connexion, queue ou couche de transaction parallèle n'est admise.
11. Qdrant/OpenVINO ne sont pas déclarés cellulaires par le seul fait que B
    leur fournit un EventBus. Les spécialistes et le SDF ne sont pas déclarés
    raccordés sans composants autonomes et échanges CELL_MESSAGE démontrés.
12. Les deux CLI restent des points d'entrée de processus alternatifs. Ne pas
    démarrer le service autonome et le lanceur Love dans deux processus en
    supposant qu'ils partagent la même instance Scheduler.

code_rule_review: done
code_rule_update_required: true
code_rule_reason: le cycle borné Love est désormais déclenché par le Dispatcher et la queue du Scheduler B ; la boucle métier OpenRC est supprimée, mais les opérations PostgreSQL directes restent à migrer.
