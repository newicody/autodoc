# Règle 0289 — LocalProcess comme service cellulaire partagé

1. `LocalProcessComponent` est un composant propriétaire des sous-processus locaux et peut être appelé par plusieurs composants via `ComponentCellAccess.request_cell()`.
2. `parent_component_ref` décrit le placement hiérarchique et le propriétaire du composant ; il ne constitue pas la liste des appelants autorisés.
3. Les appelants supplémentaires sont explicitement déclarés dans `allowed_caller_component_refs`. Le propriétaire hiérarchique reste autorisé afin de préserver le comportement historique.
4. Le proxy appelant doit être dans son contexte d'exécution et estampiller les références `caller_component_ref` et `caller_execution_ref`. Le composant cible vérifie que la source de l'événement correspond à l'identité déclarée et que cette identité est autorisée.
5. Les appels passent par le chemin cellulaire Scheduler/PolicyEngine/Dispatcher/EventBus existant ; aucune invocation directe d'un autre composant, aucun bus et aucun registre parallèles ne sont ajoutés.
6. L'accès multi-appelants ne permet jamais de fournir un exécutable, un shell, un répertoire de travail ou un `argv` arbitraire. Chaque opération reste décrite par `LocalProcessRequest` et explicitement allowlistée.
7. GitExchange reste un consommateur du service partagé, pas son unique appelant ni son propriétaire exclusif.
