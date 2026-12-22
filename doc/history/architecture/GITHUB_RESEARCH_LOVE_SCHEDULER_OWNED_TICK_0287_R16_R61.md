# Cycle borné Love déclenché par Scheduler B — 0287 r16 r61

## Décision

Le Scheduler B existant possède désormais le déclenchement périodique du cycle
Love. Le service OpenRC ne possède plus de boucle métier qui appelle
`GitHubResearchLoveExternallyManagedRuntime.run_tick()` à côté de
`Scheduler.run()`.

Aucun Scheduler, EventBus, Dispatcher, queue, Registry, worker ou transport
supplémentaire n'est créé. Le cycle durable existant
`SchedulerCanonicalBoundedCycle`, ses dix handlers et ses quatre providers
sont conservés.

## Pourquoi le chemin route n'était pas adapté

`SCHEDULER_ROUTE_REQUEST` n'est pas le signal d'arrivée d'une commande
`scheduler-command:`. Le handler par défaut de Scheduler conserve et délègue
des événements de route. Le chemin de transition de contexte l'utilise pour
préparer un bail ControlFS déjà autorisé, avec un identifiant de requête et des
références de route/tâche propres. Il ne réclame pas les commandes durables de
recherche GitHub.

Le slot `bind_route_request_handler()` ne charge pas de graphe, ne promeut pas
les tâches et ne commit ni lancement ni clôture. Il reste inchangé.

## Composition et déroulement

```text
OpenRC
  -> tools/run_github_research_love_openrc_scheduler_0287.py
  -> build_autonomous_scheduler()                         [Scheduler B]
  -> fabrique Love avec la même instance B
       -> fondation PostgreSQL / ressources E5 et Qdrant
       -> PostgreSqlAuthorityComponent via ComponentProxy
       -> runtime Love + SchedulerCanonicalBoundedCycle existant
       -> Dispatcher B : EventType.TICK -> runtime Love
  -> service OpenRC : runtime.start(), Scheduler.run()

Scheduler B
  -> son horloge interne _clock()
  -> ContextEngine existant
  -> si un handler TICK est enregistré :
       Event(source="scheduler:clock",
             type=EventType.TICK,
             schema="missipy.scheduler.clock_tick.v1")
       -> Scheduler.emit()
       -> politique et PriorityQueue existantes
       -> Scheduler.run() / Dispatcher.dispatch()
       -> publication EventBus pour observation
       -> GitHubResearchLoveExternallyManagedRuntime.handle()
       -> claim SQL existant
       -> SchedulerCanonicalBoundedCycle.run()
       -> réponse corrélée à l'horloge
  -> prochain intervalle
```

Le runtime est enregistré dans le Dispatcher B avant le démarrage du Scheduler.
La composition échoue si `EventType.TICK` possède déjà un autre handler. Le
Scheduler n'émet pas de tick applicatif lorsque personne n'a explicitement
enregistré ce consommateur.

Chaque tick utilise le chemin normal `Scheduler.emit() → PriorityQueue →
Dispatcher`. Il comporte une corrélation et un canal `Request.reply`.
L'horloge attend la fin du handler avant de poursuivre : aucun tick suivant
n'est produit pendant l'exécution du cycle borné. Les autres événements TICK
ne provenant pas de l'horloge Scheduler sont ignorés par le runtime Love ; un
événement émis sous l'identité de cette horloge mais mal formé est rejeté.

Le paramètre de service historiquement nommé
`poll_interval_seconds` configure l'intervalle de l'horloge Scheduler avant
son démarrage. Il ne déclenche plus de polling par le service OpenRC.

## Arrêt et propriété

Le service OpenRC démarre les observateurs du runtime puis la tâche
`Scheduler.run()`. Il attend le signal d'arrêt ou une terminaison inattendue
du Scheduler. Sur signal, il appelle `Scheduler.shutdown()`, rejoint la tâche
du Scheduler et arrête ensuite les observateurs. Il ne réclame pas les
commandes PostgreSQL, ne lance pas de tick métier et n'appelle plus
`runtime.run_tick()` dans une boucle distincte.

## Limites explicitement restantes

Cette tranche supprime la seconde boucle métier ; elle ne termine pas le
raccord cellulaire PostgreSQL :

- `run_tick()` appelle encore le store de claim SQL synchrone injecté ;
- le store de continuation reste injecté au cycle borné pour le chargement du
  snapshot et le commit de promotion ;
- les transactions SQL de lancement et de clôture restent injectées au step
  runner par la composition installée ;
- ces appels doivent être déplacés ensemble derrière les opérations
  allowlistées de `LovePostgreSqlAuthorityComponent`, au moyen du
  `PostgreSqlCellClient` existant et du worker SQL déjà protégé contre
  l'annulation. Le claim, la lecture/commit de continuation, `commit_launch`
  et `commit_outcome` doivent conserver leurs garanties d'idempotence,
  d'atomicité et de reprise. Aucune seconde connexion ou sérialisation des
  objets métier complets ne doit être introduite.

La fondation ouvre toujours les ressources E5 et Qdrant sans prouver leur
enregistrement comme composants cellulaires dans B. Le passage par EventBus
n'est pas démontré par la simple injection de leurs adaptateurs. La fabrique
concrète des providers READY reste externe/configurable et n'est pas incluse
dans l'exemple de configuration. Les composants autonomes des deux
spécialistes Love et le raccord du SDF restent à réaliser. Les laboratoires
configurés déclarent des capacités, mais cela ne démontre pas l'exécution de
solveurs scientifiques réels.

Les lanceurs autonome B et Love restent deux points d'entrée alternatifs qui
peuvent chacun construire un Scheduler dans leur propre processus. Ils ne
partagent pas une instance à travers deux processus ; il ne faut pas démarrer
les deux simultanément pour le même travail.

## Validation attendue

- le Scheduler n'émet aucun tick applicatif sans handler TICK enregistré ;
- le handler TICK s'exécute dans le Dispatcher canonique et reçoit l'événement
  de l'horloge avec son schéma et sa corrélation ;
- l'horloge attend le reçu du handler et ne génère pas de ticks concurrents ;
- le service OpenRC n'appelle aucun `run_tick()` en boucle et ne fait que
  gérer le cycle de vie ;
- l'arrêt coopératif rejoint le Scheduler avant la fermeture du runtime ;
- Ruff, les tests du Scheduler, les tests de composition et les règles de
  code passent localement.

La règle qui verrouille cette unité est
`doc/history/code-rules/0287_r16_r61_scheduler_owned_love_cycle_rule.md`.
