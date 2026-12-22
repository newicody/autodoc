# Règle r16-r67 — contexte scientifique à la frontière d'exécution

Le contexte scientifique d'une tâche est résolu uniquement après que le Scheduler
a sélectionné la tâche `ready` et que son admission durable a été relue comme
`ADMITTED`.

Les références sources voyagent dans `SchedulerTask.context_refs` avec les
préfixes explicites suivants :

- `research-scientist:`, `research-project-snapshot:`,
  `research-campaign:`, `research-experiment:` ;
- deux références `context-relation:` pour les relations campagne et
  expérience (leur rôle est vérifié par les lecteurs durables, pas par l'ordre
  du tuple) ;
- `laboratory:` et exactement une cellule `component:laboratory-...` ;
- `component-capability:` et au moins une `research-operation:` ;
- éventuellement une paire `scientist-qualification:` /
  `scientist-qualification-assessment:`.

Le laboratoire est interrogé par `Scheduler.request_cell()`. Les données
durables sont relues par le résolveur 4B et le client PostgreSQL cellulaire.
Toute source partielle, inconnue ou incohérente entraîne un échec fermé. Les
tâches sans références scientifiques explicites restent compatibles tant que
la composition ne déclare pas le contexte obligatoire.

Le manifeste est assemblé à la demande avant le commit de lancement, puis lié
à la référence de tentative réelle après le commit. Il est remis dans
`SchedulerHandlerExecutionContext.research_task_context`, sans être persisté
comme snapshot runtime. Une qualification reste une preuve d'évaluation et ne
devient jamais une autorisation d'exécution.

Cette frontière ne choisit ni tâche, ni capacité, ni handler, ne recalcule pas
l'admission et ne crée aucun Scheduler, EventBus, Dispatcher, manager ou store.
